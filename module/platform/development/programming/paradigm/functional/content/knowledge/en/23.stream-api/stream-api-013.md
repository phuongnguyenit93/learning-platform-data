# Limits on Reusing Streams and Managing Closeable Resource Sources

In Java, `Stream<T>` provides a way to express a data-transformation pipeline: selecting elements with `filter`, transforming values with `map`, bounding with `limit`, and collecting outcomes with `toList`, `collect`, or `reduce`. Yet a Stream **is not a collection you can traverse repeatedly at will**. It is designed as **a single-use processing pipeline**.

An even riskier misconception: many Streams backed by `List`s or arrays hold no resources needing closure, whereas Streams returned by `Files.lines`, `Files.list`, or `Files.walk` can hold **open files or directory handles**. Calling a terminal operation like `findFirst` or `count` **does not replace closing** those resources. If a method returns a Stream and closes the source too early, subsequent lazy traversal can fail. If nobody closes it, the application risks leaking file descriptors and exhausting resources.

This lesson belongs to the **Stream API** chapter of the **FUNCTIONAL_PROGRAMMING** module. Its content connects directly to *lazy evaluation*, function composition, immutable data, and controlling side effects at system boundaries. Afterward, you should be able to explain Stream lifecycles, distinguish **reusing a data source** from **reusing the Stream object itself**, place `try-with-resources` accurately, and design APIs with clear resource ownership.

> **Two core rules:** (1) A Stream instance should normally form **one pipeline and be consumed once**. (2) If a Stream holds closeable resources, **its owner must guarantee calling `close()`**, even when the pipeline stops early, throws an error, or is never consumed.

## 1. A Stream Is a Pipeline, Not a Collection

A `List<T>` is a data structure storing elements. A `Stream<T>` represents a pipeline processing elements coming from a source. It can operate over collections, arrays, files, generators, or other sources.

~~~java
import java.util.List;
import java.util.stream.Stream;

List<Integer> source = List.of(1, 2, 3, 4);

Stream<Integer> pipeline = source.stream()
        .filter(n -> n % 2 == 0)
        .map(n -> n * 10);

List<Integer> output = pipeline.toList();

System.out.println(output); // [20, 40]
~~~

Here:

- `source` is the **data source**. We can reuse this list across multiple computations.
- `pipeline` is **one Stream instance** with attached transformations.
- `toList()` is the **terminal operation**, requesting the result and ending that pipeline's use.

Intermediate operations like `map` are typically lazy: they describe processing without necessarily traversing every element when called. Still, the Stream object itself has a **usage lifecycle** and must not be treated as a recipe you can rerun indefinitely.

### Relationship Diagram

~~~text
                  Immutable List (reusable source)
                               |
                +--------------+--------------+
                |                             |
                v                             v
          source.stream()               source.stream()
                |                             |
           filter -> map                 filter -> count
                |                             |
                v                             v
            toList()                     count()
         [Stream consumed]             [Stream consumed]
~~~

What can be reused here is the **`List`**, not a Stream object that is being or has already been consumed.

## 2. Why Can't Two Terminal Operations Run on the Same Stream?

Consider:

~~~java
import java.util.List;
import java.util.stream.Stream;

Stream<String> names =
        List.of("An", "Bình", "Chi").stream();

long count = names.count(); // 3

// INVALID:
// var first = names.findFirst();
// Can throw IllegalStateException at runtime.
~~~

Calling `count()` consumed the Stream. `findFirst()` is not permitted to start a second traversal on the same instance.

Any other terminal operation likewise renders the Stream unusable afterward:

~~~java
Stream<Integer> values = Stream.of(2, 4, 6);
boolean allEven = values.allMatch(n -> n % 2 == 0);

// Do not continue with values.toList().
// Even though allMatch can short-circuit, the Stream has been consumed.
~~~

**Short-circuiting does not leave a Stream “partially usable”.** After `findFirst`, `anyMatch`, `limit(...).findFirst()`, or any terminal operation, never attempt to read remaining elements by calling another terminal operation on the same Stream.

### Restrictions Begin Right at Pipeline Chaining

In principle, the same Stream cannot be branched into two independent pipelines:

~~~java
Stream<Integer> base = Stream.of(1, 2, 3);

Stream<Integer> doubled = base.map(n -> n * 2);

// DO NOT DO THIS:
// Stream<Integer> tripled = base.map(n -> n * 3);
// base has already been bound to another pipeline.
~~~

Java may detect some forms of misuse **right when attaching an intermediate operation**, or only at consumption time. Never depend on exactly when `IllegalStateException` is thrown: the API rule remains **never reuse a Stream object that has been operated upon or closed**.

## 3. Logical Lifecycle: Create Source, Chain Stages, Consume, and Close

Picture two related yet distinct lifecycle axes:

~~~text
Pipeline processing axis
  Create Stream -> chain intermediate operations -> terminal operation
                                                           |
                                                           v
                                                        consumed

Resource axis
  Open source (if any) -> use source -> close()
                                          |
                                          v
                                  resources released
~~~

Not every Stream holds off-heap/external resources needing closure. When it does, **“consumed” and “closed” are two separate events**.

A brief example:

~~~java
Stream<Integer> s = Stream.of(1, 2, 3);

long numberOfItems = s.count(); // Consumes the Stream.
// s.close() is not required for count() to return.

// Do not call further terminal operations on s.
~~~

For this in-memory source, omitting `close()` does not leak external resources. For file-backed Streams, however, **a terminal operation does not guarantee closing the file**. That is why resource lifecycle must be designed when choosing the source.

### No `reset()` or `rewind()`

The Stream API provides no operation to reset a cursor back to the beginning and rerun. To compute another result, you must **create a fresh Stream from a re-iterable source**, or **save computed results into a reusable data structure**.

## 4. Reusing a Data Source by Creating Fresh Streams

An immutable list can back multiple independent pipelines:

~~~java
import java.util.List;

List<String> names =
        List.of("An", "Bình", "Chi", "Minh");

long count = names.stream().count();

List<String> longNames = names.stream()
        .filter(name -> name.length() >= 4)
        .toList();

boolean hasAn = names.stream()
        .anyMatch("An"::equals);

System.out.println(count);     // 4
System.out.println(longNames); // [Bình, Minh] when counting Java chars via String.length
System.out.println(hasAn);     // true
~~~

Each call to `names.stream()` creates a **new Stream object**. However, if the source is a mutable collection edited from multiple places, creating new Streams does not automatically make data immutable or concurrency-safe. To get repeatable, stable results, take an appropriate snapshot:

~~~java
import java.util.ArrayList;
import java.util.List;

List<String> mutable = new ArrayList<>();
mutable.add("An");
mutable.add("Bình");

// Snapshot list unmodifiable via API:
List<String> snapshot = List.copyOf(mutable);

long firstCount = snapshot.stream().count();
long secondCount = snapshot.stream().count();

System.out.println(firstCount == secondCount); // true
~~~

`List.copyOf` ensures the list cannot be modified through its interface and avoids directly holding an unsafe mutable list; if elements themselves are **mutable objects**, that snapshot is not deeply immutable. In this example, `String` is immutable so the case is simpler.

## 5. Using `Supplier<Stream<T>>` When a Fresh Pipeline Is Needed Each Time

If code needs to **rerun the same pipeline construction**, store a **Stream factory**, not an already-created Stream instance.

~~~java
import java.util.List;
import java.util.function.Supplier;
import java.util.stream.Stream;

List<Integer> numbers = List.of(1, 2, 3, 4, 5);

Supplier<Stream<Integer>> positiveSquares = () ->
        numbers.stream()
               .filter(n -> n > 0)
               .map(n -> n * n);

long count = positiveSquares.get().count();

List<Integer> values = positiveSquares.get().toList();

System.out.println(count);  // 5
System.out.println(values); // [1, 4, 9, 16, 25]
~~~

Each `get()` above creates a fresh Stream. Diagram:

~~~text
Supplier<Stream<T>>
      |
      +-- get() -> Stream #1 -> count()  -> end #1
      |
      '-- get() -> Stream #2 -> toList() -> end #2
~~~

**This is a factory contract**, not magic inside `Supplier` that refreshes a Stream. A broken implementation might return the same old instance:

~~~java
Stream<Integer> shared = Stream.of(1, 2, 3);

// Counterexample: both get() calls return the same Stream.
Supplier<Stream<Integer>> broken = () -> shared;

long size = broken.get().count();

// broken.get().toList(); // Invalid: the old Stream was already consumed.
~~~

Therefore, if an API needs re-openable streams, document clearly that **each factory call returns an unused Stream**, and if the Stream holds closeable resources, **who is responsible for closing each opened instance**.

### Factory Does Not Mean Memoization

A proper `Supplier<Stream<T>>` creates a fresh Stream; memoizing it into a single cached Stream **breaks the single-use requirement**. To cache, cache **materialized data** or a snapshot model—never cache a Stream object to run multiple terminal operations.

## 6. Materializing Results with `toList` for Repeated Reads

Sometimes a pipeline is expensive to compute and the result does not change. Instead of rerunning the source, materialize the result:

~~~java
import java.util.List;

List<Integer> calculated = List.of(1, 2, 3, 4).stream()
        .filter(n -> n % 2 == 0)
        .map(n -> n * n)
        .toList();

System.out.println(calculated.size());    // 2
System.out.println(calculated.get(0));   // 4

long sum = calculated.stream()
        .mapToLong(Integer::longValue)
        .sum();                          // 20
~~~

`Stream.toList()` arrived in Java 16 and returns an **unmodifiable list**. Data in `calculated` can be reused because it is a `List`, not a Stream.

Trade-offs:

| Approach | Benefit | Cost / limitation |
| --- | --- | --- |
| Create a fresh Stream from List each time | No intermediate result storage | Recomputes the pipeline |
| `Supplier<Stream<T>>` | Expresses how to open a fresh pipeline | Must ensure factory creates fresh Streams; I/O sources incur open cost |
| `toList()` then reuse List | Reuses results; easy to inspect | Holds entire result in memory |
| Keep one Stream to reread | Not supported | Violates single-use lifecycle |

For huge or infinite sources, `toList()` cannot be assumed safe: it can consume too much memory or never terminate if the source is infinite.

## 7. `BaseStream.close()` and Why Not Every Stream Needs Closing

Java Stream interfaces extend `BaseStream`, and `BaseStream` implements `AutoCloseable`. Hence every Stream has a `close()` method and can be placed in `try-with-resources`.

Yet **being closeable** does not mean **always needing to be closed**:

~~~java
import java.util.List;
import java.util.stream.Stream;

// For in-memory List sources, usually no external resource needs closing.
List<Integer> values = List.of(1, 2, 3).stream()
        .map(n -> n * 2)
        .toList();

System.out.println(values); // [2, 4, 6]
~~~

For Streams from `List`s or arrays, calling `close()` normally does nothing special unless close handlers were attached. Meanwhile, Streams backed by files or directories can hold OS handles.

**Practical rule:**

- In-memory sources without external resources: `try-with-resources` is generally unnecessary.
- File, directory, socket, or lifecycle-bound resource sources: **close the Stream or explicitly designate the resource owner**.
- You cannot infer safety solely from the type `Stream<T>`, because that signature **does not tell you whether the source needs closing**.

Therefore, an API returning a Stream should document **whether it must be closed and who owns closing responsibility**.

## 8. `Files.lines`: Opening the Source and Reading Lines Are Two Different Moments

`Files.lines(path)` returns a Stream reading lines from a file. The call may **open the file** immediately; lines are pulled lazily as the pipeline consumes them.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

static long countNonBlank(Path path) throws IOException {
    try (Stream<String> lines = Files.lines(path)) {
        return lines.filter(line -> !line.isBlank())
                .count();
    }
}
~~~

This function uses `try-with-resources` to close the source right when counting finishes or exits via an error. Sequence:

~~~text
Files.lines(path)
  |
  | Can open file -> IOException if open fails
  v
Stream<String>
  |
  | filter(...) only builds pipeline
  v
count()
  |
  | Reads lines; I/O errors during traversal may be wrapped
  v
Result or error
  |
  v
Exit try-with-resources -> close()
~~~

Two exception categories to distinguish:

1. **On open:** `Files.lines` can throw checked `IOException`.
2. **During consumption:** an I/O error while lazily reading lines can surface as `UncheckedIOException`.

Wrapping the source in `try-with-resources` **does not turn read errors into success**; it resolves resource-closing responsibility across both success and failure paths. The application still needs error reporting and handling outside this method.

### Even Taking a Few Lines Still Requires Closing the File

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

static List<String> firstUsefulLines(
        Path path,
        long maximum
) throws IOException {
    if (maximum < 0) {
        throw new IllegalArgumentException("maximum must be non-negative");
    }

    try (Stream<String> lines = Files.lines(path)) {
        return lines.filter(line -> !line.isBlank())
                .limit(maximum)
                .toList();
    }
}
~~~

`limit(maximum)` lets result collection stop after the requested number of lines, yet **does not call close**. Closing occurs via `try-with-resources`.

On very large files, taking only a few lines can avoid reading the whole file. Still, a pipeline with `sorted` or other stages buffering many elements may still read substantial data before returning.

## 9. Short-Circuiting Ends Traversal, Not Every Resource

Terminal operations such as `findFirst`, `findAny`, `anyMatch`, `noneMatch`, or `allMatch` can stop once enough information is found. That speaks only to **element demand**, not source-closing policy.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Optional;
import java.util.stream.Stream;

static Optional<String> firstErrorLine(
        Path path
) throws IOException {
    try (Stream<String> lines = Files.lines(path)) {
        return lines.filter(s -> s.startsWith("ERROR:"))
                .findFirst();
    }
}
~~~

Even if a matching line is found right away, the program exits the `try` block and calls `close()` to release resources.

Do not write:

~~~java
// Counterexample: missing resource management.
//
// static Optional<String> unsafe(Path path) throws IOException {
//     return Files.lines(path)
//             .filter(s -> s.startsWith("ERROR:"))
//             .findFirst();
// }
~~~

This counterexample can leave the file open longer than necessary. Never rely on the garbage collector or when the JVM finalizes objects to release resources with explicit lifecycles.

**Note:** if the pipeline has already triggered an external side effect, such as a database write or network call, stopping early **does not roll back** that side effect either. That is an effect-coordination concern, separate from closing a Stream.

## 10. Closing Too Early vs. Closing on Time: The Ownership Problem

The opposite mistake to forgetting to close is **closing the source before the consumer reads it**.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

// Wrong: lazy Stream returned after the try block already closed.
//
// static Stream<String> broken(Path path) throws IOException {
//     try (Stream<String> lines = Files.lines(path)) {
//         return lines.filter(s -> !s.isBlank());
//     }
// }
~~~

When returning an intermediate Stream, `filter` has not necessarily read the lines yet. The `try` block exits immediately afterward, closing the source. The caller later runs `toList()` or `count()` on a pipeline whose source is gone.

This is a **resource ownership** problem. We must answer three questions:

- **Who opens the source?** Which method calls `Files.lines`, `Files.list`, or an equivalent API?
- **Who is allowed to consume it?** Does the opener run the terminal operation itself, or hand the Stream to a caller?
- **Who is obligated to close it?** The opener, the caller, or a lifecycle-managing abstraction?

The consistent rule: **whoever owns the full scope of Stream usage must guarantee closing the source per contract**.

### Pattern A: Keep the Stream Inside the Function

~~~java
static List<String> loadUsefulLines(Path path) throws IOException {
    try (Stream<String> lines = Files.lines(path)) {
        return lines.filter(s -> !s.isBlank()).toList();
    }
}
~~~

The function opens the source, consumes the Stream, closes the source, and returns **materialized data**. Callers never worry about closing the file.

### Pattern B: Transfer Stream Ownership to the Caller

~~~java
static Stream<String> openLines(Path path) throws IOException {
    return Files.lines(path);
}

// Caller side:
try (Stream<String> lines = openLines(path)) {
    long count = lines.count();
    System.out.println(count);
}
~~~

This illustrates syntax inside a method that already has `path` and handles `IOException`. `openLines` **returns an open Stream**; API docs must require callers to close it. This contract works, provided callers obey it.

## 11. Writing APIs Accepting a Consumer Function to Scope Stream Lifetime

Another design **securing the resource region** does not return a Stream directly, instead accepting a function that uses the Stream and returns a **computed result**.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Function;
import java.util.stream.Stream;

static <R> R withLines(
        Path path,
        Function<Stream<String>, R> use
) throws IOException {
    try (Stream<String> lines = Files.lines(path)) {
        return use.apply(lines);
    }
}
~~~

A valid call:

~~~java
long count = withLines(
        path,
        lines -> lines.filter(s -> s.contains("ERROR")).count()
);
~~~

`withLines` manages open/close, while the callback defines the computation over lines. This resembles the *bracket* or *scoped resource* pattern in functional programming: **acquire → use → release**.

**Critical limitation:** Java's generic signature `Function<Stream<String>, R>` **does not prevent** the callback from returning the Stream itself, an Iterator, or an object retaining a reference to the Stream for later use. The following is **a lifecycle bug**:

~~~java
// Do not do this:
// Stream<String> leaked = withLines(path, lines -> lines);
// leaked.count(); // Source already closed when withLines returned.
~~~

Hence, when designing this API, explicitly specify that the callback **must return only a materialized result**, never a lazy computation still tied to the resource. If stronger guarantees are needed, choose specialized APIs returning `List`, `long`, `Result`, or domain values rather than a generic callback.

### When the Callback Can Also Throw Checked Exceptions

`Function.apply` declares no checked exceptions. If the callback needs to throw its own `IOException`, a `ThrowingFunction<T,R,E>` interface and explicit error-propagation policy can fit. Never catch every `Exception` and swallow it or return an empty string merely to “make the API convenient”.

## 12. Directory Sources: `Files.list`, `Files.walk`, and `Files.find`

`Files.lines` is not the only one needing closure. Filesystem traversal methods like `Files.list`, `Files.walk`, and `Files.find` also return Streams that can hold **open directory handles** during traversal.

### Listing Direct Children in a Directory

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

static List<Path> directChildren(Path folder) throws IOException {
    try (Stream<Path> entries = Files.list(folder)) {
        return entries.toList();
    }
}
~~~

Here `Files.list` lists only one level of direct entries. The Stream closes after `toList` finishes.

### Bounded Recursive Traversal

~~~java
static List<Path> regularFiles(
        Path root,
        int maxDepth
) throws IOException {
    if (maxDepth < 0) {
        throw new IllegalArgumentException("maxDepth must be non-negative");
    }

    try (Stream<Path> paths = Files.walk(root, maxDepth)) {
        return paths.filter(Files::isRegularFile)
                .toList();
    }
}
~~~

`Files.walk` reads directories on demand as the pipeline is consumed. Access errors occurring **during traversal** can be wrapped in `UncheckedIOException`. Moreover, the directory tree can change during traversal, so results must not be assumed to represent a consistent snapshot under concurrent edits.

### Comparison with `Files.readAllLines`

~~~java
List<String> lines = Files.readAllLines(path);
// Once the method returns normally, the result is List<String>.
// Callers do not need to keep a file-reading Stream open.
~~~

`Files.readAllLines` suits files small enough where all data is needed; it uses memory proportional to file size. Conversely, `Files.lines` enables line-by-line consumption and early stopping, in exchange for managing resource lifetimes during traversal.

**Laziness is not always better:** choose how to read based on size, processing needs, clarity, and closing obligations.

## 13. `BufferedReader.lines()`: Distinguish Who Owns the Reader

`BufferedReader.lines()` returns a Stream of lines from a `BufferedReader`. Remember: **the `BufferedReader` itself is the opened resource that must be closed**. Do not assume closing only the Stream from `reader.lines()` always replaces closing the Reader unless the API specifies that responsibility.

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

static List<String> readWithReader(Path path)
        throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(path)) {
        return reader.lines()
                .filter(s -> !s.isBlank())
                .limit(10)
                .toList();
    }
}
~~~

The `try` block directly manages `reader`, which actually owns the file handle in this example. The Stream created from `reader` is consumed strictly **while `reader` stays open**.

To manage both objects explicitly:

~~~java
try (BufferedReader reader = Files.newBufferedReader(path);
     Stream<String> lines = reader.lines()) {
    List<String> result = lines.limit(10).toList();
}
~~~

`reader` closes on block exit. Never return `reader.lines()` outside `try` once the Reader closes; that is the same lifecycle bug as Section 10.

## 14. `onClose`: Attaching Behavior When a Stream Closes

The Stream API lets you register close handlers via `onClose(Runnable)`. Handlers run **when `close()` is called**, not automatically upon terminal operation completion.

~~~java
import java.util.stream.Stream;

Stream<String> words = Stream.of("a", "b", "c")
        .onClose(() -> System.out.println("Closing Stream"));

long count = words.count();
System.out.println(count); // 3

// "Closing Stream" does not automatically print after count().

words.close(); // Invokes the close handler.
~~~

This is an essential distinction between **consuming** and **closing**.

### Using `try-with-resources` to Trigger Close Handlers

~~~java
try (Stream<Integer> stream = Stream.of(1, 2, 3)
        .onClose(() -> System.out.println("Closed"))) {

    System.out.println(stream.findFirst()); // Optional[1]
}

// Leaving try -> close handler runs.
~~~

With multiple close handlers, Java invokes them in **registration order**. Remaining handlers are still attempted even if one throws an exception; subsequent exceptions may be attached as *suppressed exceptions* per the Stream contract.

Ordering illustration:

~~~java
Stream<String> stream = Stream.of("x")
        .onClose(() -> System.out.println("A"))
        .onClose(() -> System.out.println("B"));

stream.close();
// Prints A then B.
~~~

**Never misuse `onClose` to send emails, charge payments, or mutate business state**. Close handlers belong strictly to resource cleanup and lifecycle observation. For effects requiring exactly-once business guarantees, use dedicated orchestration or transactions rather than relying on Stream closure.

### Exceptions Inside Close Handlers

If cleanup can fail, log/record errors without losing the primary failure cause. Java's `try-with-resources` handles *suppressed exceptions* when both the `try` body and `close` throw. Never write a `finally` block that throws a new exception masking the original error when `try-with-resources` can be used.

## 15. `flatMap`, Nested Sources, and Substream Lifecycles

In functional programming, `flatMap` lets one source element produce a Stream of child elements:

~~~java
import java.util.List;

var characters = List.of("ab", "cd").stream()
        .flatMap(word -> word.chars()
                .mapToObj(codePoint -> (char) codePoint))
        .toList();

System.out.println(characters); // [a, b, c, d]
~~~

If a `flatMap` callback returns resource-holding substreams, understand **the substream closing contract**. Java's `Stream.flatMap` closes each mapped substream after its contents have been fed into processing per the API contract. Even so:

- The substream-opening function can still hit checked exceptions when opening sources.
- Short-circuiting and parallel processing make exact execution timing harder to observe.
- If code creates/retains substreams outside `flatMap`, they must still be closed by their owners.
- An error opening a substream must be propagated or modeled explicitly, never swallowed.

When reading several small files where errors must be reported per file, sometimes **a loop with per-file `try-with-resources`** gives clearer control than a pipeline nesting multiple I/O sources.

Do not assume `map(path -> Files.lines(path))` automatically manages resources: `map` merely produces **substream objects** as values and carries no general responsibility to close them. Pick `flatMap` properly or design explicit lifecycles when opening multiple sources.

## 16. An Active Stream Must Not Be Shared Across Multiple Threads

`parallelStream()` lets the runtime split work across a single Stream using its designed parallel mechanism. That **differs** from storing a Stream object and letting two threads independently call terminal operations on that same instance.

~~~java
import java.util.List;
import java.util.stream.Stream;

Stream<Integer> shared = List.of(1, 2, 3).stream();

// Never design two concurrent tasks calling:
// taskA: shared.count()
// taskB: shared.toList()
//
// This misuses the single-use lifecycle contract.
~~~

A Stream is not a thread-safe queue letting multiple independent consumers reread the same elements. If two tasks must process the same data, each should open **its own Stream** from a suitable source or receive a properly created data snapshot.

Even with `parallel()`, callbacks should avoid mutating shared state:

~~~java
List<Integer> doubled = List.of(1, 2, 3, 4)
        .parallelStream()
        .map(n -> n * 2)
        .toList();

System.out.println(doubled); // [2, 4, 6, 8]
~~~

Pure `map` makes results independent of which thread processed which element. Yet safety still depends on the source and pipeline objects; `parallel()` does not make I/O or mutating callbacks thread-safe.

## 17. Managing Errors During Traversal and Closure

Two failure categories can occur with resource-backed Streams:

**Consumption errors:** reading corrupted files, permission changes, missing directories, callbacks throwing unchecked exceptions, etc.

**Close errors:** closing a Reader or close handler throws an exception.

`try-with-resources` guarantees attempting `close` even when the `try` body exits abnormally. If both body and close fail, Java preserves the primary exception and attaches close exceptions as suppressed.

~~~java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

static long countLines(Path path) throws IOException {
    try (Stream<String> lines = Files.lines(path)) {
        return lines.count();
    }
}
~~~

The `throws IOException` signature reflects open-time failures. It **does not statically cover** every `UncheckedIOException` that can occur during traversal. When APIs must return errors as data, convert expected failures at the boundary into `Result<Long, ReadError>`, preserving root causes without bypassing resource closure.

### Never Use Streams to Hide Resource Lifecycles Completely

A `Function<Path, Stream<String>>` may look tidy, yet returning a Stream directly forces callers to understand **open errors, traversal errors, and close duties**. When that is too error-prone, design higher-level APIs like `readMatchingLines(path)`, `countErrors(path)`, or `withLines(path, action)`.

## 18. Choosing Between Lazy Streams and Materialized Data

No single choice fits every situation.

| Question | Favor lazy Stream | Favor materialized data |
| --- | --- | --- |
| Very large data? | Can process incrementally, avoiding storing all | Requires careful memory control |
| Need only a few leading elements? | `limit`, `findFirst` help | Must load unnecessary data upfront |
| Result needs multiple reads? | Must recreate Stream and reread source | `List` or snapshot is usually simpler |
| Source may change between reads? | Two pipelines may see two different states | Snapshot provides stabler input |
| Closeable resources involved? | Needs `try-with-resources` and clear ownership | Resources can close before returning data |
| Output too large for RAM? | Incremental processing fits well | Unsuitable to hold everything |
| Need to cache a stable result? | Caching a Stream is wrong | Cache snapshot / value instead |
| Multiple effects must run once? | Intermediate Streams are poor orchestrators | Use an I/O workflow with its own contract |

**Subtle point:** using a lazy Stream does not guarantee `O(1)` memory. `sorted`, `distinct`, `toList`, and other stateful stages buffer data; evaluate the entire pipeline, not just the `Stream<T>` type.

## 19. Process for Designing Safe Stream APIs

When writing a method that returns or accepts a Stream, verify in order:

1. **Identify source type.** Is it a List, array, generator, file, directory, or infrastructure connection?
2. **Determine replayability.** Can `source.stream()` be called again? If it is a one-shot I/O source or stateful generator, would a second run match?
3. **Never reuse a Stream.** Each pipeline gets one terminal operation; to process further, create a fresh Stream or store results.
4. **Define who opens and closes.** If the source holds resources, document ownership. Prefer `try-with-resources` wrapping the full consumption phase.
5. **Check callback laziness.** Does the method return a Stream used after the resource block closes? Does any I/O run eagerly upon source creation?
6. **Never rely on terminals to close.** `findFirst`, `limit`, `count`, or `toList` do not replace cleanup.
7. **Handle errors at the right stage.** Open errors may be checked; traversal errors may be unchecked; close errors must preserve primary causes.
8. **Separate side effects from pure transformations.** Do not put mandatory business effects inside `peek` or skippable/reorderable callbacks.
9. **Consider returning materialized results.** When callers do not need laziness, `List`, `Optional`, `long`, or domain values offer simpler contracts.
10. **Test performance and ownership.** Measure CPU/memory, monitor file descriptors, and test failure and short-circuit paths.

## 20. Testing Lifecycle and Single Consumption

When testing a Stream-based API, do not check only the returned list. Verify **whether it closes on success, on error, and on early termination**.

You can attach a close handler to observe lifecycle in a small test:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Stream;

AtomicInteger closes = new AtomicInteger();

try (Stream<Integer> s = Stream.of(1, 2, 3)
        .onClose(() -> closes.incrementAndGet())) {

    System.out.println(s.findFirst()); // Optional[1]
    System.out.println(closes.get());   // 0: not yet out of try.
}

System.out.println(closes.get());       // 1: close was invoked.
~~~

This demonstrates how `try-with-resources` triggers a close handler on a test Stream. It **does not prove on its own** that every external source implementation properly closed its file or connection; for real sources, use integration tests and/or resource-monitoring checks.

### Scenarios to Verify

| Scenario | What to verify |
| --- | --- |
| Calling two terminal ops on one Stream | Rejected; never present in production logic |
| Creating two Streams from the same List | Each computes cleanly on its own fresh Stream |
| `findFirst` on a file-backed Stream | Stops early yet still closes on scope exit |
| Callback throws an exception | Cleanup still executes |
| Method returning Stream from closed `try` | Caught as a lifecycle bug |
| `Supplier<Stream<T>>` | Every `get()` yields a fresh Stream per contract |
| `onClose` | Runs on `close()`, not implicitly after terminal |
| `Files.walk` or `Files.list` | No leaked directory handles |
| Nested Reader/Stream sources | Actual owner closes properly |
| Parallel Stream | Never consumed concurrently from multiple places; no shared mutation |

If writing a test counting closes, distinguish **calling close** from **actually releasing the underlying resource**. Close handlers can also throw errors, so failure-path tests need matching assertions.

## 21. Common Design Mistakes

| Misconception | Accurate understanding |
| --- | --- |
| “A Stream is a re-iterable collection.” | A Stream represents a single-use pipeline; create a fresh Stream from the collection if needed. |
| “After calling `count()`, you can still call `findFirst()`.” | Not on the same Stream. |
| “`findFirst()` only read part of it, so a usable Stream remains.” | Despite short-circuiting, the pipeline is finished. |
| “Every Stream must be closed like a file.” | In-memory sources normally hold no external resources; I/O sources require close management. |
| “Terminal operations close files automatically.” | No general guarantee; use `try-with-resources`. |
| “Streams never touch files until the terminal runs.” | File opening can happen when creating the Stream source. |
| “Returning a Stream out of `try` lets callers read later.” | The source is closed; keep lifetime open until consumption finishes. |
| “`Supplier<Stream<T>>` automatically returns fresh Streams.” | Depends on factory implementation; a broken one can return the same old Stream. |
| “Memoizing a Stream saves compute time.” | Caching a Stream breaks single-use lifecycle; cache results or recreate the pipeline. |
| “`List.copyOf` and `toList()` guarantee deep immutability.” | They do not freeze mutable element objects. |
| “Closing a Stream cancels all started side effects.” | Close does not cancel background I/O or roll back transactions. |
| “With `onClose`, the handler runs automatically after `count()`.” | Runs only when `close()` is called. |
| “`parallelStream` lets multiple threads share one Stream.” | Parallel is an execution mode for one pipeline, not Stream reuse. |
| “Lazy Streams always save memory.” | Stateful operations and terminals can buffer large amounts of data. |

## 22. Practice Exercises

**Exercise 1 — One Stream, two terminal operations.** Create `Stream<Integer> s = List.of(1,2,3).stream()`. After `s.count()`, can you call `s.findFirst()`? Write two fixes: creating a fresh Stream from the List and materializing results into a reusable List.

**Exercise 2 — Good and bad factories.** Compare `Supplier<Stream<Integer>> good = () -> numbers.stream()` against `Supplier<Stream<Integer>> bad = () -> sharedStream`. Why can only one create multiple independent pipelines?

**Exercise 3 — File source.** Write a method counting lines containing `"ERROR"` from `Files.lines(path)`. Use `try-with-resources` and explain which exception can happen on open and which during consumption.

**Exercise 4 — Short-circuiting.** A method uses `Files.lines(path).filter(...).findFirst()`. Why does finding a match near the top of the file **not** excuse closing the Stream?

**Exercise 5 — Closing too early.** Analyze `try (Stream<String> s = Files.lines(path)) { return s.filter(...); }`. After returning, does the Stream still have a valid source to traverse? Propose two right design patterns.

**Exercise 6 — `onClose`.** Create an in-memory Stream with a close handler incrementing an `AtomicInteger`. Check its value before/after `count()`, then before/after `close()`. Deduce the difference between **consumption** and **closure**.

**Exercise 7 — Directory traversal.** Write a method listing regular files in a directory using `Files.list` or `Files.walk`. Why must the Stream be closed even though the final result is `List<Path>`?

**Exercise 8 — BufferedReader.** Use `BufferedReader.lines()` to read the first five lines. Which object actually owns the file handle? Why wrap `BufferedReader` in `try-with-resources`?

**Exercise 9 — One computation, many reads.** A CPU-heavy pipeline processes one million items, and the result is read ten times afterward. When should you recreate the Stream vs. store `toList()`? State memory and CPU trade-offs.

**Exercise 10 — Nested Streams.** Does `map(path -> Files.lines(path))` create substreams needing closure? Does `map` close them automatically? When does `flatMap` fit, and when is a `try-with-resources` loop clearer?

**Exercise 11 — API with ownership.** Design `withLines(Path, Function<Stream<String>,R>)`. Why shouldn't the callback return the Stream itself for use after `withLines` returns? Do Java generics stop such callbacks automatically?

**Exercise 12 — Concurrency.** Should you pass one `Stream<Integer>` to two threads, one calling `count()` and the other calling `toList()`? When two tasks need the same data, how should the source be safely shared?

**Exercise 13 — Lifecycle and errors.** A terminal operation throws an exception while the close handler also throws. How does `try-with-resources` handle both? Why shouldn't a `finally` block throw a new error masking the main one?

**Exercise 14 — Short-circuiting does not cancel I/O.** A `parallelStream` calls a payment service inside `map`, then `anyMatch` looks for a successful charge. Why can't you conclude only one charge was sent? Propose a more reliable orchestration boundary.

**Reference answers:** Ex 1: no; call `numbers.stream()` each time or materialize into a `List`. Ex 2: the good factory allocates fresh Streams; the bad one returns the consumed instance. Ex 3: checked `IOException` on open, `UncheckedIOException` possible during traversal; `try` closes the source. Ex 4: stopping traversal does not auto-close. Ex 5: source closes too early; return materialized data or transfer open-Stream ownership to caller. Ex 6: terminals do not trigger `onClose`; `close()` does. Ex 7: directory streams hold OS handles needing closure. Ex 8: Reader holds the resource; close Reader. Ex 9: materialize when size fits memory and reads repeat. Ex 10: `map` does not manage substreams; `flatMap` closes mapped streams yet open errors still need handling; loops clarify ownership. Ex 11: returning a lazy Stream escapes the resource scope; Java generics do not prevent it. Ex 12: never share one Stream across two terminals; create fresh Streams from a re-readable snapshot. Ex 13: close errors become suppressed. Ex 14: multiple tasks may already have launched; separate pure decisions from I/O steps using transactions/idempotency.

---

**Remember:** A Java `Stream<T>` instance **is not a re-iterable collection**: once bound into a pipeline or consumed by a terminal operation, it cannot be arbitrarily reused. To run again, create a **fresh Stream from an appropriate source** or **store results in a data structure**. For Streams backed by files, directories, or external resources, **finishing consumption does not mean closed**: use `try-with-resources`, respect resource scopes, and specify clearly who opens, who uses, and who closes. Laziness, short-circuiting, and parallelism make evaluation flexible, yet **do not automatically manage I/O or side-effect responsibilities**.
