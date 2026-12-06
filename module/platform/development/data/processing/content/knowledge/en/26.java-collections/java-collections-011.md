# Closing Resources of Data Sources Wrapped by Iterators

## 1. Problem: An Iterator Hides the Source Without Making It Self-Closing

In the **DATA_PROCESSING** module, pipelines routinely read from Java Collections, files, JDBC queries, or event streams, then normalize, filter, transform, group, join, and aggregate using Java Collections and the Stream API. To decouple processing logic from data sources, developers often wrap a reader, JDBC cursor, or paginated API inside `Iterator<T>`, `Iterable<T>`, `Spliterator<T>`, or `Stream<T>`.

Such wrappers make `hasNext()`, `next()`, or `forEach` convenient, yet **do not automatically transfer resource-closing obligations** from the source to the consumer. An `Iterator` over `BufferedReader` holds a file descriptor; a JDBC iterator holds `ResultSet`, `Statement`, `Connection`, a transaction, and a connection-pool slot; an HTTP pagination iterator holds response bodies, sockets, or active requests.

A loop can terminate via exhaustion, `break`, exceptions, timeouts, or cancellation. Without an explicit lifecycle policy, resources stay open even when nobody calls `next()` again.

**Core principle:** Separate *element-traversal interfaces* from *resource-ownership interfaces*. `Iterator` only defines how elements are pulled; designers must specify who opens, who closes, when closing happens, and how close failures are reported.

### 1.1. Learning Objectives

After this lesson, learners can:

1. Explain why `Iterator` and `Iterable` lack a default `close()` method.
2. Distinguish pure in-memory collection iterators from iterators holding files, sockets, JDBC cursors, or sessions.
3. Design **ownership** contracts with `AutoCloseable`/`Closeable` and `try-with-resources`.
4. Implement a `CloseableIterator<T>` adapter for `BufferedReader`, handling lazy reads, EOF, early exits, and exceptions.
5. Use `DirectoryStream`, `Files.lines`, `Files.walk`, and `Scanner` with proper lifecycles.
6. Convert resource-backed iterators into Java `Stream`s via `onClose`, without assuming terminal operations close streams.
7. Manage ownership of `Connection`, `PreparedStatement`, and `ResultSet` when wrapping JDBC.
8. Handle cancellation, interruption, idempotent closing, suppressed exceptions, and failures before/after opening.
9. Monitor and test resource leaks, backpressure, and retries/checkpoints in batch, streaming, and distributed systems.

### 1.2. Two Similar-Looking Examples with Different Contracts

~~~java
// Owns no external file/socket: traverses memory only.
java.util.Iterator<String> a =
    java.util.List.of("e1", "e2").iterator();

// Files.lines creates a Stream holding an I/O resource that needs close.
try (java.util.stream.Stream<String> lines =
        java.nio.file.Files.lines(path)) {
    lines.forEach(System.out::println);
}
~~~

The second snippet assumes `path` exists. `List.iterator()` allocates no external file handle to close. Conversely, `Files.lines(path)` returns a `Stream<String>` that must be closed to release the file handle. Same “iterate line by line” operation, different resource-management obligations.

## 2. Java Interfaces Differ in Lifecycle Semantics

| Interface or Type | Provides | Has `close()` Contract? | When Useful? |
| --- | --- | --- | --- |
| `Iterator<T>` | `hasNext()`, `next()`, optional `remove()` | **No** | One-way element traversal |
| `Iterable<T>` | `iterator()`, works with enhanced for | **No** | Supplies iterators for for-each |
| `Spliterator<T>` | `tryAdvance`, `trySplit`, characteristics | **No** | Stream traversal/splitting |
| `AutoCloseable` | `close()` may throw `Exception` | **Yes** | Resource owner inside try-with-resources |
| `Closeable` | `close()` throws `IOException` | **Yes** | I/O sources |
| `BaseStream<T,S>` | Stream operations, `onClose` | **Yes** (extends AutoCloseable) | Closeable streams, especially I/O-backed |
| `DirectoryStream<Path>` | `Iterable<Path>`, `Closeable` | **Yes** | Directory traversal holding an open handle |
| `Scanner` | `Iterator<String>`, `Closeable` | **Yes** | Tokenizing from potentially closeable sources |
| `ResultSet` | `next()`, getters, `close()` | **Yes** | JDBC cursor, often tied to Statement/Connection |

**Never assume an `Iterable` is also `AutoCloseable`.** Even when one object implements both, enhanced for calls only `iterator()`, `hasNext()`, and `next()`; `for (T x : obj)` **never calls `obj.close()`** after the loop.

### 2.1. Enhanced for and Early Breaks

~~~java
for (String row : closeableSource) {
    if (row.startsWith("STOP")) {
        break;
    }
}
~~~

This snippet illustrates `closeableSource` as an `Iterable<String>`. Even if it also implements `AutoCloseable`, `break` triggers no close call. Wrap in an outer scope:

~~~java
try (CloseableIterable<String> source = openSource()) {
    for (String row : source) {
        if (row.startsWith("STOP")) break;
    }
}
~~~

`CloseableIterable` and `openSource()` here are illustrative contracts; concrete implementations must specify **single vs. multiple iterators**, shared readers, and closing authority. Never let concurrent iterators read the same underlying cursor unless supported.

### 2.2. Resource Ownership Cannot Be Inferred from Return Type Alone

An `Iterator<Row>` might read an `ArrayList`, an open file, or a JDBC cursor. The return type alone tells callers nothing about what must be closed. APIs should pick one explicit contract:

- **Owner-returned:** factory returns `CloseableIterator<T>`; **callers must** use `try-with-resources`.
- **Callback-scoped:** `withRows(source, consumer)` opens, invokes the callback, and closes automatically even if the callback throws.
- **Stream-returned:** factory returns a `Stream<T>` with `onClose` wired to the source; callers must close the Stream.
- **Materialized:** factory reads everything, closes the source, and returns `List<T>`; suitable only for bounded sources within memory budgets.

These contracts trade off laziness, memory, cancellation, and open/close order. Avoid vague names like `getRows()` when a method actually returns a live cursor holding an open transaction.

## 3. Classify the Source Before Deciding Who Closes

| Source | Held Resource | When to Close? | Common Bug |
| --- | --- | --- | --- |
| `List.iterator()` | No external handle created by iterator | No iterator close needed | “Closing” a list makes no sense |
| `BufferedReader` wrapped in Iterator | File descriptor, decoder, buffer | When consumer finishes/cancels/fails | Breaking early, forgetting close |
| `Files.lines` | Reader/file descriptor | Close `Stream` in TWR | Calling terminal op without closing |
| `Files.walk/list/find` | Open directory handles during traversal | Close `Stream<Path>` | Creating stream, calling `limit`, dropping stream |
| `DirectoryStream` | Directory handle | Close object in TWR | Enhanced for does not auto-close |
| `Scanner` | Scanner + closeable source if applicable | Per scanner/source ownership | Closing scanner accidentally closes `System.in` |
| JDBC `ResultSet` | Server/client cursor | Before closing `Statement` and `Connection` | Returning Iterator and leaking connection |
| HTTP pagination wrapper | Response body, request, session | Close per client/provider API | Cancelling Future leaves socket open |
| Broker consumer wrapper | Consumer/session/subscription, offsets | Per task/partition ownership | Closing consumer while callbacks run or committing early |
| In-memory cached snapshot | Materialized objects only | Release references per lifetime | Attempting to close shared non-scoped resources |

### 3.1. `Scanner(System.in)` Is a Special Ownership Example

`Scanner.close()` closes its underlying source if that source implements `Closeable`. In console apps, `System.in` is typically an application-wide shared input, so a helper creating and closing its own scanner can permanently block keyboard input elsewhere. For shared resources, let the caller/app own lifetime or wrap without closing the underlying stream.

### 3.2. “No Close Needed” Does Not Mean “No Memory Management Needed”

An `ArrayList` iterator holds no file descriptor, yet the List may hold millions of records. Releasing references or trimming caches afterward is **memory lifecycle management**, not a `close()` API concern. Distinguish resource leaks (FDs/connections/threads) from memory retention (pinning rows).

## 4. Ownership Contracts: Borrowed, Owned, and Transferred

A resource is **owned** when the component bears ultimate responsibility for closing it. A resource is **borrowed** when a component may use it without authority to close it. Define this clearly at every API boundary.

~~~text
Caller
  |
  | opens FileInputStream (owner)
  v
InputStreamReader (wrapper may own underlying stream)
  |
  v
BufferedReader
  |
  v
CloseableIterator (exposes rows)
  |
  v
DATA_PROCESSING stage
~~~

If an iterator wraps a reader **owned by the caller**, the adapter may merely borrow the reader, so `iterator.close()` must not close the reader. If a factory **opens the reader on the caller's behalf**, the caller receives ownership via `CloseableIterator`, and `iterator.close()` must close the reader. Never write a helper whose closing behavior shifts silently by context.

### 4.1. Closing Order Usually Reverses Opening Order

When managing multiple resources:

~~~java
try (var input = openInput();
     var output = openOutput()) {
    transfer(input, output);
}
~~~

This is illustrative code: `openInput()`, `openOutput()`, and `transfer` must be defined by the application. Try-with-resources closes **output before input** (reverse declaration order). This helps flush/close sinks before releasing sources—yet **flushing/closing is not automatically a durable transaction commit**.

### 4.2. Ownership Transfers Must Be Explicit

An adapter can:

- **Exclusively own** the reader; `adapter.close` closes the reader.
- **Borrow** the reader; `adapter.close` clears only internal buffers; the caller closes the reader.
- **Share** a client/pool; the iterator closes only its dedicated cursor/request, never the whole client.
- **Transfer** the resource into a Stream; the caller must close the Stream without concurrently closing/consuming the iterator elsewhere.

Never let both an outer iterator and an inner wrapper independently close a resource that forbids double-closing. Even when idempotent closing is allowed, document any close side effects clearly.

## 5. Lifecycle State Machine of a Resource-Backed Iterator

A clean state machine:

~~~text
         open
CLOSED? ------> OPEN
                 |
                 +--- hasNext/next ---> OPEN
                 |
                 +--- reaches EOF ----> EXHAUSTED
                 |
                 +--- I/O exception --> FAILED
                 |
                 +--- cancel ---------> CANCELLING
                 |
                 +--- close ----------> CLOSED

EXHAUSTED / FAILED / CANCELLING --> close --> CLOSED
~~~

**EOF does not automatically mean “closed,”** unless the adapter explicitly adopts an auto-close policy. Callers must still use TWR along **every execution path**; auto-closing at EOF may serve as extra defense, yet cannot be relied on alone because `break`, exceptions, or `limit(1)` may never reach EOF.

### 5.1. All Three Exit Paths Must Close

1. **Full exhaustion:** `hasNext()` returns `false`; TWR scope ends and closes.
2. **Early exit:** target record found, `break`, or `return`; TWR still closes.
3. **Failure/cancel:** `next()` or downstream parser throws, or task interrupts; TWR still closes during stack unwinding.

Never rely on `finalize()`, GC, or Cleaners for timely resource closing; their timing is unguaranteed and they may never run before process crashes.

### 5.2. Closing Must Handle Errors Without Masking Primary Failures

When both the body and `close()` throw, Java try-with-resources preserves the **primary exception** and attaches the close failure to `getSuppressed()`. This prevents losing the original root cause of a pipeline failure.

## 6. Anti-Pattern: Returning an Iterator Out of try-with-resources

A subtle bug:

~~~java
// WRONG: reader closes before the caller touches the iterator.
static java.util.Iterator<String> wrong(java.nio.file.Path path)
        throws java.io.IOException {

    try (java.io.BufferedReader reader =
            java.nio.file.Files.newBufferedReader(path)) {

        return reader.lines().iterator();
    } // reader.close runs right here!
}
~~~

When the caller begins iterating, `reader` is already closed. Because `Iterator` reads **lazily**, failures surface late elsewhere and are hard to trace. Omitting TWR and just writing `return reader.lines().iterator()` avoids early close, yet **loses any close path** because `Iterator` exposes no `close()`.

### 6.1. Fix with Callback Scoping

~~~java
static <R> R withRows(
        java.nio.file.Path path,
        java.util.function.Function<
            java.util.stream.Stream<String>, R> work)
        throws java.io.IOException {

    try (java.util.stream.Stream<String> lines =
            java.nio.file.Files.lines(path)) {
        return work.apply(lines);
    }
}

// Example: finish computing inside the scope; return materialized result only.
long count = withRows(
    path, lines -> lines.filter(s -> !s.isBlank()).count());
~~~

These snippets assume `path` is valid and placed inside a Java class with imports or qualified names. Callers must **consume the Stream completely inside the callback**. Returning `lines.iterator()`, `lines`, or any lazy object still tied to the reader out of the callback reintroduces use-after-close bugs.

### 6.2. Fix with a Resource-Owning Factory

The factory opens the source and returns an object combining `Iterator<T>` + `AutoCloseable`, and callers wrap it in `try (var it = open...) { ... }`. A complete implementation appears in section 8.

## 7. Built-In I/O APIs to Use Directly When Possible

### 7.1. Files.lines

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

static long countValidLines(Path path) throws Exception {
    try (Stream<String> lines =
            Files.lines(path, StandardCharsets.UTF_8)) {

        return lines.filter(s -> !s.isBlank())
            .count();
    }
}
~~~

`Files.lines` returns a resource-backed `Stream` that must be closed. **Terminal operations like `count()`, `findFirst()`, and `toList()` do not automatically close streams**; TWR is essential. `findFirst` short-circuits early while leaving the reader open unless closed.

### 7.2. Files.walk, list, and find

~~~java
static long countRegularFiles(java.nio.file.Path dir)
        throws java.io.IOException {

    try (java.util.stream.Stream<java.nio.file.Path> files =
            java.nio.file.Files.walk(dir)) {

        return files
            .filter(java.nio.file.Files::isRegularFile)
            .count();
    }
}
~~~

`Files.walk/list/find` open directory streams during traversal; always close the returned Stream. For large or recursive traversals, watch symlink policies, filesystem races, permission errors, and avoid collecting every Path into RAM unnecessarily.

### 7.3. DirectoryStream Implements Iterable and Closeable

~~~java
try (java.nio.file.DirectoryStream<java.nio.file.Path> dir =
        java.nio.file.Files.newDirectoryStream(directory)) {
    for (java.nio.file.Path item : dir) {
        System.out.println(item);
        if (foundEnough(item)) break;
    }
}
~~~

This snippet assumes `directory` and `foundEnough` are defined. **TWR closes `DirectoryStream`**, not the for-each loop.

### 7.4. Scanner Is an Iterator That Implements Closeable

~~~java
try (java.util.Scanner tokens =
        new java.util.Scanner(sourceFile,
                              java.nio.charset.StandardCharsets.UTF_8)) {
    while (tokens.hasNext()) {
        String token = tokens.next();
        if (token.equals("STOP")) break;
    }
}
~~~

This assumes `sourceFile` is a `java.io.File`; Java 17 constructors accept charset arguments. Scanner manages sources opened within its scope. With externally owned inputs (like `System.in`), closing the scanner can close the underlying source, requiring clear ownership policies.

### 7.5. Not Every “Line-by-Line” Source Needs a Retained List

For large files, process `Files.lines(...)` incrementally inside the TWR scope instead of calling `readAllLines` or `toList`. Still, stateful operations like `sorted`, `distinct`, or `groupingBy` buffer internal state; closing files does not solve RAM limits. Budget both I/O lifecycle and memory.

## 8. Complete Java 17: CloseableIterator Wrapping BufferedReader

Design a `CloseableIterator<T>` adapter combining `Iterator<T>` and `AutoCloseable`. This lets callers use `try-with-resources` even with lazy reads. The example demonstrates:

- Factory opens `BufferedReader` and transfers ownership to the iterator.
- `hasNext()` prefetches at most one line; repeated calls never drop lines.
- `next()` returns the buffered item or throws `NoSuchElementException` at EOF.
- `IOException` from `readLine()` is wrapped in `UncheckedIOException` since `Iterator` declares no checked exceptions.
- `close()` closes the underlying reader once at the adapter layer; TWR closes properly on exhaustion, break, or exception.
- Streams built from the iterator wire `onClose` to propagate closing upstream.

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Spliterator;
import java.util.Spliterators;
import java.util.stream.Stream;
import java.util.stream.StreamSupport;

public class CloseableLineIteratorExample {

    interface CloseableIterator<T>
            extends Iterator<T>, AutoCloseable {
        @Override
        void close() throws IOException;
    }

    static final class LineIterator
            implements CloseableIterator<String> {

        private final BufferedReader reader;
        private String buffered;
        private boolean prefetched;
        private boolean eof;
        private boolean closed;

        private LineIterator(BufferedReader reader) {
            this.reader = reader;
        }

        private void ensureOpen() {
            if (closed) {
                throw new IllegalStateException(
                    "LineIterator already closed");
            }
        }

        @Override
        public boolean hasNext() {
            ensureOpen();
            if (eof) {
                return false;
            }
            if (prefetched) {
                return true;
            }

            try {
                buffered = reader.readLine();
                if (buffered == null) {
                    eof = true;
                    return false;
                }
                prefetched = true;
                return true;
            } catch (IOException ioFailure) {
                throw new UncheckedIOException(
                    "Unable to read next line",
                    ioFailure);
            }
        }

        @Override
        public String next() {
            if (!hasNext()) {
                throw new NoSuchElementException();
            }
            String result = buffered;
            buffered = null;
            prefetched = false;
            return result;
        }

        @Override
        public void close() throws IOException {
            if (!closed) {
                closed = true;
                reader.close();
            }
        }
    }

    static CloseableIterator<String> openLines(Path path)
            throws IOException {
        return new LineIterator(Files.newBufferedReader(
            path, StandardCharsets.UTF_8));
    }

    static <T> Stream<T> asSequentialStream(
            CloseableIterator<T> source) {

        Spliterator<T> spliterator =
            Spliterators.spliteratorUnknownSize(
                source, Spliterator.ORDERED | Spliterator.NONNULL);

        return StreamSupport.stream(spliterator, false)
            .onClose(() -> {
                try {
                    source.close();
                } catch (IOException failure) {
                    throw new UncheckedIOException(
                        "Cannot close source", failure);
                }
            });
    }

    public static void main(String[] args) throws Exception {
        Path path = Files.createTempFile(
            "dp-iterator-", ".txt");

        try {
            Files.write(path,
                List.of("e1,10.00", "e2,5.00", "e3,7.50"),
                StandardCharsets.UTF_8);

            // Early break: reader still closes.
            try (CloseableIterator<String> lines =
                    openLines(path)) {
                while (lines.hasNext()) {
                    String row = lines.next();
                    System.out.println(row);
                    if (row.startsWith("e2,")) {
                        break;
                    }
                }
            }

            // Stream limit/findFirst do not auto-close,
            // yet TWR invokes onClose.
            try (Stream<String> stream =
                    asSequentialStream(openLines(path))) {
                String first = stream.limit(1)
                    .findFirst().orElseThrow();
                System.out.println(first); // e1,10.00
            }

            // Exhaust completely: count is 3 lines.
            try (CloseableIterator<String> lines =
                    openLines(path)) {
                int count = 0;
                while (lines.hasNext()) {
                    lines.next();
                    count++;
                }
                System.out.println(count); // 3
            }

        } finally {
            // Delete demo temp file only after
            // all readers have closed.
            Files.deleteIfExists(path);
        }
    }
}
~~~

### 8.1. Why Must hasNext Remember the Read Line?

If `hasNext()` calls `readLine()` every time, two consecutive calls skip a line:

~~~text
hasNext() -> reads e1
hasNext() -> reads e2
next()    -> returns e2, loses e1
~~~

You must track `prefetched` and `buffered`:

~~~text
hasNext() -> buffers e1, true
hasNext() -> still e1, true
next()    -> returns e1
hasNext() -> buffers e2, true
next()    -> returns e2
~~~

`readLine()` returns null at EOF; an empty string `""` is still a real line if the source allows it. `next()` throws `NoSuchElementException` past EOF instead of returning a fake null record.

### 8.2. EOF Does Not Automatically Mean Closed

The adapter above sets `eof=true` while keeping the reader open until `close()`. This is an intentional contract: callers use TWR on **every path**. Auto-close-on-EOF can act as extra defense, yet cannot handle early breaks, `limit(1)`, parser errors, or cancellations before EOF.

### 8.3. Read Failures Differ from EOF

`Iterator.hasNext()` cannot throw checked `IOException`, so code wraps it in `UncheckedIOException`. **Never return false on read failures**, because pipelines may mistake that for clean EOF and publish incomplete reports. TWR still executes `close()`, and if closing also fails, that error is attached as suppressed to the primary failure.

### 8.4. Example Limitations

This program runs in one JVM over a finite file. It omits source checkpoints, sink transactions, replay management, distributed execution, memory quotas, or network cancellation. The lesson of the example is **the ownership and release path of the reader**.

## 9. Choosing Return APIs: Iterator, Iterable, Stream, or Callback

| API | Pros | Responsibilities to Document |
| --- | --- | --- |
| `Iterator<T>` over List | Easy, no external resources | No close; use only when none needed |
| `CloseableIterator<T>` | Lazy with explicit ownership | Caller must use TWR; single-use contract |
| `CloseableIterable<T>` | For-each inside a close scope | Must specify single/multiple iterators and shared owner |
| `Stream<T>` with onClose | Easy map/filter/limit | Caller must close Stream; terminal ops never auto-close |
| `withRows(callback)` | Provider manages open/close scope | Callback must consume all needed data inside scope |
| `List<T>` snapshot | Holds no open I/O after return | Materializes N records; RAM risk |
| `Flow.Publisher<T>` | Demand and cancellation signals | Dedicated subscription/resource lifecycle |

### 9.1. Never Assume Iterable Can Be Re-Traversed

`Iterable.iterator()` may be called multiple times. If a wrapper holds **one** `ResultSet` or `BufferedReader`, two iterators race on the same cursor. If the source is non-replayable, expose a single `CloseableIterator`. If the factory opens a fresh cursor per call, the owner must track and close **every cursor**.

An illustrative interface:

~~~java
interface CloseableIterable<T>
        extends Iterable<T>, AutoCloseable {
    @Override
    void close() throws Exception;
}
~~~

Implementing both interfaces alone is insufficient: still document how many iterators may stay alive, which object closes all of them, and concurrency rules. Enhanced for still never calls close automatically.

### 9.2. Return a List After Closing Only When Data Is Sufficiently Small

A factory can read a finite dataset into `List<Row>`, close the source inside TWR, and return the list. This prevents leaks while retaining N rows on the heap. For huge files, long cursors, or unbounded streams, return a resource-owning iterator/stream and process in bounded batches.

## 10. StreamSupport and onClose: Wire Lifecycle Before Transforming

`StreamSupport.stream(spliterator, false)` builds a stream from a spliterator, yet `Spliterator`/`Iterator` themselves carry no close contract. Creating a Stream from a closeable iterator without `onClose` means even calling `stream.close()` fails to close upstream.

~~~java
// Illustration only: rows is a CloseableIterator<Row>.
Stream<Row> items = StreamSupport.stream(
    Spliterators.spliteratorUnknownSize(
        rows, Spliterator.ORDERED),
    false
).onClose(() -> {
    try {
        rows.close();
    } catch (Exception ex) {
        throw new RuntimeException(
            "Cannot close cursor", ex);
    }
});

try (items) {
    items.limit(50).forEach(this::processRow);
}
~~~

`Row`, `rows`, and `processRow` belong to the application. TWR over an effectively-final variable `items` is supported in Java 17.

### 10.1. onClose Registers a Handler; Terminal Operations Never Trigger It

- `findFirst()`, `limit()`, `anyMatch()`, and `takeWhile()` can **short-circuit**.
- `count()`, `collect()`, and `forEach()` may exhaust the stream or throw.
- **No terminal operation calls `Stream.close()` by default** on an I/O Stream; callers must close it.

Therefore never write `Files.lines(path).findFirst()` leaving the Stream unclosed, even when reading just one line.

### 10.2. Streams Are Single-Use

A Stream is not a reusable collection. After a terminal operation, never reuse it; if two computations are needed, combine them in one pass or reopen the source / snapshot per contract. Never split ownership between a caller using the Iterator directly and a Stream adapter built from that exact Iterator.

### 10.3. Note on flatMap

`flatMap` closes mapped inner streams per Java Stream semantics, yet does not replace closing the **outer Stream** backed by I/O. If mapped streams are resource-backed with `onClose`, understand their scope rather than assuming outer terminal operations automatically close unregistered resources.

### 10.4. Never Parallelize a Single-Use Cursor

`Spliterators.spliteratorUnknownSize` does not make a JDBC cursor or `BufferedReader` safe for concurrent multi-threaded traversal. Passing `false` runs sequentially. To parallelize, split input into **independent partitioned sources** with dedicated ownership rather than having threads share `next()` on one cursor.

## 11. JDBC Cursors: Closing ResultSet, Statement, and Connection

A JDBC iterator can pin `ResultSet`, `PreparedStatement`, `Connection`, server-side cursors, network buffers, transactions, and pool slots. Returning an `Iterator<Row>` over a ResultSet without a close path can hold connections hostage long after callers stop reading.

### 11.1. Auditable Pattern: Traverse Inside try-with-resources

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import javax.sql.DataSource;

record Payment(String eventId, BigDecimal amount) {}

static long scanPayments(DataSource source) throws Exception {
    long count = 0L;

    try (Connection conn = source.getConnection();
         PreparedStatement statement =
            conn.prepareStatement(
                "SELECT event_id, amount " +
                "FROM payments_snapshot ORDER BY event_id")) {

        statement.setFetchSize(500); // Driver hint.

        try (ResultSet rs = statement.executeQuery()) {
            while (rs.next()) {
                Payment row = new Payment(
                    rs.getString("event_id"),
                    rs.getBigDecimal("amount"));

                validateAndProcess(row);
                count = Math.addExact(count, 1L);
            }
        }
    }
    return count;
}
~~~

This snippet assumes `validateAndProcess` exists in the same class. `ResultSet` closes before Statement and Connection via TWR; whether processing succeeds or throws, all closes are attempted in proper scope.

`setFetchSize(500)` is only a **hint**, guaranteeing neither that the driver streams 500 rows at a time nor that 500 rows committed at the sink. For consistent snapshots, also select suitable transaction isolation / source snapshots.

### 11.2. Bug: Returning a JDBC Iterator Out of Scope

~~~java
Iterator<Payment> broken(DataSource source)
        throws java.sql.SQLException {

    try (Connection c = source.getConnection();
         PreparedStatement s = c.prepareStatement(
             "SELECT event_id, amount FROM payments_snapshot");
         ResultSet rs = s.executeQuery()) {

        return new ResultSetBackedIterator(rs);
    }
}
~~~

`ResultSetBackedIterator` is an assumed type. Once the method returns, all resources have closed, so the very first `hasNext()` fails. Fix via **callback scoping** or a **resource-owning CloseableIterator**.

### 11.3. Required Contract When Building JdbcCloseableIterator

1. Factory opens Connection, then Statement, then ResultSet.
2. If any step fails, close already-opened handles in reverse order.
3. Transfer ownership only once the adapter object constructs cleanly.
4. `hasNext()` calls `rs.next()` via lookahead without skipping rows on repeated calls.
5. `next()` maps rows into independent `record`/POJO objects, never returning views coupled to the advancing cursor.
6. `close()` closes ResultSet → Statement → Connection, collecting suppressed errors.
7. Callers use TWR and never share the cursor across threads without a contract.
8. If the transaction wrote data, decide commit/rollback explicitly before closing, handling uncertain timeouts properly.

Notably, `Connection.close()` on a pooled connection normally returns it to the pool; never close the application-wide `DataSource` when a single cursor ends.

### 11.4. Transactions and Early Breaks

A query may hold transactions or locks depending on DB/driver. Even if reading only the first row and calling `break`, still close ResultSet. If code both writes and reads within the database, closing a cursor does not roll back committed writes, and a timed-out `commit()` can leave status `IN_DOUBT`. Use proper transactions and idempotency instead of equating close with commit/rollback.

## 12. Map/Filter Wrappers Must Forward Closing Authority

Pipelines often layer wrappers:

~~~text
BufferedReader
  -> CloseableIterator<String>
  -> map(parseCsv)
  -> filter(valid)
  -> map(normalize)
  -> aggregate/sink
~~~

If a `map` layer returns a plain `Iterator<Payment>` and drops `close`, the final caller loses the ability to release the reader. Wrappers must explicitly state source ownership.

### 12.1. Example: mapOwned

~~~java
// Uses CloseableIterator<T> defined in section 8.
static <A, B> CloseableIterator<B> mapOwned(
        CloseableIterator<A> source,
        java.util.function.Function<? super A, ? extends B>
            mapper) {

    return new CloseableIterator<>() {
        @Override
        public boolean hasNext() {
            return source.hasNext();
        }

        @Override
        public B next() {
            return mapper.apply(source.next());
        }

        @Override
        public void close() throws java.io.IOException {
            source.close();
        }
    };
}
~~~

Usage:

~~~java
try (CloseableIterator<Payment> rows =
        mapOwned(openLines(file), Parser::parsePayment)) {

    while (rows.hasNext()) {
        aggregate(rows.next());
    }
}
~~~

`Payment`, `Parser`, `aggregate`, and `file` are illustrative application types/symbols. `mapOwned` **transfers ownership** of `source` to the wrapper; do not use `source` concurrently from another scope.

If `mapper.apply` throws, TWR closes the wrapper, which closes the reader. If the wrapper fails to forward `close`, the source leaks even though the caller “closed” the wrapper.

### 12.2. Filtering Iterators Need Lookahead

A filtering iterator peeks ahead inside `hasNext()` until an element satisfies the predicate. It must retain the matched element so consecutive `hasNext()` calls never skip records. `next()` simply consumes the buffered element.

If a filter short-circuits after the first record, upstream close responsibility remains unchanged. Never rely solely on closing at EOF.

### 12.3. Owned vs. Borrowed

- `mapOwned(source, fn)`: wrapper owns closing upstream.
- `mapBorrowed(source, fn)`: wrapper only borrows source; the caller still owns closing.

Never let two independent owners close the same resource when the API forbids double-closing. Especially if closing triggers side effects, double-closing cannot be assumed harmless.

### 12.4. Joins with Two Sources

When joining a small materialized dimension `Map` with a JDBC fact source, only the fact cursor needs closing post-join. When both sides are streaming cursors, manage **both** resource lifetimes alongside memory/fan-out.

Put multiple resources in TWR so Java closes them in reverse opening order; never use a fact `finally` block to wipe shared dimension state still referenced by another stage.

### 12.5. External Effects Should Not Sit Inside Lazy Mappers

~~~java
items.stream().map(record -> {
    gateway.charge(record);  // Non-idempotent side effect.
    return normalize(record);
});
~~~

This snippet assumes `items/gateway/normalize` belong to the application. Without a terminal operation, the mapper never runs; with short-circuiting, it runs partially; on replays, it runs again. Separate pure transformations from sinks carrying explicit commit/idempotency contracts.

## 13. Exception Safety: Opening, Traversing, and Closing

| Failure Point | Example | Protection |
| --- | --- | --- |
| **Acquisition** | File opened, adapter constructor fails | Clean up opened resources before returning/throwing |
| **Iteration** | readLine, JDBC.next, parser, or sink fails | Never turn error into EOF; TWR closes |
| **Cleanup** | close/rollback throws | Keep primary error, attach suppressed details |
| **Process crash** | kill -9 / power loss | Never expect finally to run; use supervisor/GC |
| **Cancel** | early break / interrupt | Unwind scope and close within deadline |

### 13.1. Factory Exceptions After Opening a Resource

Wrong:

~~~java
BufferedReader reader = Files.newBufferedReader(path);
return buildAdapterThatMayThrow(reader);
~~~

If adapter construction fails, `reader` leaks. When the builder throws only runtime exceptions or Errors:

~~~java
BufferedReader reader = Files.newBufferedReader(path);
try {
    return buildOwnedAdapter(reader);
} catch (RuntimeException | Error failure) {
    try {
        reader.close();
    } catch (IOException closeFailure) {
        failure.addSuppressed(closeFailure);
    }
    throw failure;
}
~~~

`buildOwnedAdapter` is an assumed application function. If checked exceptions can also occur, cover them in the cleanup branch. Avoid `catch(Throwable)` followed by continuing business processing after severe errors.

### 13.2. Primary and Suppressed Exceptions

~~~java
try (CloseableIterator<String> source =
        openLines(path)) {
    while (source.hasNext()) {
        validateAndProcess(source.next());
    }
} catch (Exception failure) {
    log(failure);
    for (Throwable suppressed : failure.getSuppressed()) {
        log(suppressed);
    }
    throw failure;
}
~~~

`validateAndProcess`, `log`, and `path` belong to the application. When both the body and close fail, the body error stays primary while close failure appears in `getSuppressed()`. If the body succeeds and close fails, the close error propagates to the caller.

### 13.3. Never Return false When the Source Errors

~~~java
@Override
public boolean hasNext() {
    try {
        return readNextRecord();
    } catch (IOException sourceFailure) {
        return false; // WRONG: signals end-of-data despite read failure.
    }
}
~~~

If the pipeline treats this `false` as a reason to publish reports, records past the failure point silently disappear. Throw `UncheckedIOException` or a domain exception preserving cause, hold checkpoints before the failed record, and let supervisors decide retries.

### 13.4. Idempotent Closing Does Not Prove Release Succeeded

Setting `closed=true` before calling `reader.close` prevents double-closing, yet if `close()` throws, the underlying handle's state is uncertain. Emit metrics and log cleanup failures; never treat a second no-op close returning cleanly as proof the resource was safely released.

### 13.5. Closing Sources Differs from Business Transactions

`Iterator.close()` frees file cursors or connections; it does not undo HTTP requests, create idempotency keys, guard source checkpoints, or finalize output manifests. Source, state, and sink layers each need their own commit/recovery contracts.

## 14. Cancellation and Interruption When an Iterator Blocks on I/O

A resource-backed adapter may block inside `hasNext()` on `readLine()`, `ResultSet.next()`, or waiting for an HTTP page. When a job is cancelled, you must **stop admitting new inputs**, **cooperatively halt work**, **close scoped resources**, and **track status of already-emitted outputs**.

### 14.1. Interruption Does Not Force-Abort All I/O

~~~java
try (CloseableIterator<String> rows =
        openLines(path)) {
    while (rows.hasNext()) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException(
                "Cancelled before next row");
        }
        process(rows.next());
    }
}
~~~

`path` and `process` are application symbols. Java `Thread.interrupt()` sets a cooperative flag, yet blocking socket/JDBC operations depend on the driver and may not wake immediately. Combine read/query timeouts, driver cancellation APIs, controller-triggered closes where supported, and whole-task **deadlines**.

### 14.2. Handling InterruptedException Properly

~~~java
try {
    queue.take(); // BlockingQueue may be interrupted.
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    return;
}
~~~

`queue` is an assumed application variable. If not propagating the exception, restore the interrupt status rather than swallowing it and looping forever.

### 14.3. Closing from Another Thread and Deadlocks

If `hasNext()` acquires a lock and blocks in network I/O while a cancellation thread tries to acquire that exact lock to call `close()`, closing deadlocks. Review driver/reader thread-safety contracts, avoid holding application locks across blocking I/O, and rely on platform-supported timeouts/aborts.

### 14.4. Future.cancel Does Not Roll Back Requests

`CompletableFuture.cancel(true)` marks the future cancelled without guaranteeing the underlying request stopped or external transactions rolled back. If an iterator triggers side effects, cancelling the source releases only part of the pipeline; `COMMITTED/ABORTED/IN_DOUBT` effects must be tracked independently.

### 14.5. Shared Resources vs. Per-Task Resources

A task may own a dedicated JDBC cursor or subscription while merely **borrowing a shared client/pool**. Cancelling the task must never close a shared client/pool serving sibling tasks. Separate ownership across records, batches, partitions, workers, and jobs.

## 15. Bounded Batching and Early Termination

Iterators enable lazy reading instead of loading entire inputs into a `List`, yet **do not automatically guarantee bounded memory**. Downstream `toList()`, `groupingBy()`, `sorted()`, and unbounded queues can still materialize the whole dataset.

### 15.1. Processing Multiple Batches Within One Resource Scope

~~~java
static void processBatches(
        CloseableIterator<String> iterator,
        int maxBatchRecords) {

    if (maxBatchRecords <= 0) {
        throw new IllegalArgumentException(
            "maxBatchRecords must be positive");
    }

    while (iterator.hasNext()) {
        java.util.List<String> batch =
            new java.util.ArrayList<>(maxBatchRecords);

        while (batch.size() < maxBatchRecords
                && iterator.hasNext()) {
            batch.add(iterator.next());
        }

        persistBatch(batch);
    }
}
~~~

`persistBatch` belongs to the application; callers must place `iterator` inside TWR. If `persistBatch` throws after a partial write, TWR still closes the iterator, while **output retries** need idempotency, source checkpoints, and manifests/transactions.

### 15.2. Record Count Alone Is Insufficient for Memory Bounds

A 100-record batch where each record holds a 5 MiB JSON blob consumes hundreds of MiB. Cap `batchBytes`, group cardinality, in-flight requests, and queue depth as well. When aggregating by key, prefer `Map<Key,Summary>` over retaining unbounded `Map<Key,List<Record>>`.

### 15.3. Three Meanings of Early Termination

| Cause | Input Considered Complete? | Next Action |
| --- | --- | --- |
| Found first matching record per query | Yes, **for that query** | Close source, publish query result only |
| Job cancelled mid-dataset | No | Close/drain per policy, preserve progress/replay |
| I/O failure mid-input | No | Propagate error, never publish full snapshot |
| `limit(100)` during exploratory test | Not for full source | Close, explicitly record sampling scope |
| Genuine dataset EOF | Yes, if error-free | Close, reconcile outputs, and commit |

Calling `stream.limit(100).collect(...)` works for exploratory analysis, never as proof that the entire source was processed for revenue reporting.

### 15.4. Backpressure and Closing Sources

If a producer reads faster than a consumer writes to the DB, queues grow. Use bounded `BlockingQueue`s, `Flow.Subscription.request(n)`, or source pausing per contract. On cancellation:

1. Stop admitting/reading new input.
2. Resolve in-flight items.
3. Close task-owned cursors/subscriptions.
4. Commit source progress **only up to the safe boundary**.
5. Allow replays for records without durable commits.

**Closing a source is not committing a source offset.** A record pulled via `next()` whose sink commit never completed still requires a replay path.

## 16. Unbounded Streaming: Iterator Lifetimes Cannot Run Forever

Event streams can run for days. Wrapping one in an iterator that closes only at EOF means **EOF may never arrive**. Manage lifecycle per subscription/partition/task with cancellation, shutdown, and rebalance hooks.

### 16.1. Pull Iterators vs. Push Publishers Have Different Models

- Iterators are **pull-based**: callers invoke `hasNext()/next()` and may block waiting for data.
- `Flow.Publisher` is **push-with-demand**: subscribers receive `onNext` per demand and expose `Subscription.cancel()`.
- Cancelling a Subscription does not undo already-committed side effects; sink idempotency is still required.
- Adapting a Publisher to an Iterator via a queue requires **bounded capacity**, demand tracking, and explicit terminal/error signals.

Never use an unbounded queue to turn an infinite stream into an `Iterator` without backpressure; fast producers will OOM consumers.

### 16.2. Handle EOF, Errors, Idle Polls, and Cancellation Differently

For polling sources:

~~~text
poll timeout     -> no record yet, NOT EOF
source completed -> true EOF, may finalize snapshot
network error    -> failure needing retry/quarantine
task cancelled   -> stop processing, close resources
owner revoked    -> hand off state/offsets to new owner
~~~

If `hasNext()` returns `false` on every poll timeout, callers conclude the source ended and publish prematurely. If an iterator blocks indefinitely, shutdowns hang; define explicit timeouts and lifecycle states.

### 16.3. State and Checkpoints Outlive Individual Iterator Objects

Keyed/window state normally belongs to logical key-groups or partitions, not to a single iterator object's lifetime. When a worker stops due to rebalance, close local iterators while keeping **state snapshots, timers, dedup metadata, and source positions** recoverable for the new owner.

Never wipe shared checkpoint/window state merely because `CloseableIterator.close()` ran. Clean up based on watermarks, allowed lateness, state TTL, replay horizons, and retention.

### 16.4. Late Events and Corrections

An event with an older eventTime yet newer source offset can amend an already-published aggregate. `Iterator.close` at the end of a micro-batch does not mean windows may finalize. Window closure follows event-time/watermark/business policies, separate from I/O handle closing.

## 17. Distributed Processing: Each Partition Owns Its Resources

In multi-worker clusters, a file split, JDBC cursor, or source partition needs an explicit **identity and owner**. One worker must never arbitrarily close or deallocate resources owned by another worker.

### 17.1. Never Share One Live Iterator Across Nodes

An in-JVM Iterator cannot serialize its state, maintain distributed checkpoints, or transfer open sockets/connections over the network. To scale horizontally, create independent source partitions:

~~~text
Input snapshot
   -> partition 0 -> worker A -> owned reader/cursor 0
   -> partition 1 -> worker B -> owned reader/cursor 1
   -> partition 2 -> worker C -> owned reader/cursor 2
~~~

Each task holds its own TWR reader/cursor; the coordinator tracks partition manifests/ranges/offsets. Never try to copy an `Iterator` object to another worker expecting it to resume reading cleanly.

### 17.2. Retries Do Not Automatically Resume Cleanly Just Because You Closed the Source

A file reader cancelled at byte offset 12345 may not safely resume at that raw byte if CSV has quoted newlines or multibyte UTF-8 characters. You need **record boundaries**, source snapshots/checksums, and durable checkpoints. With JDBC, rerunning a query can see a changed dataset unless transactions/snapshots are pinned.

### 17.3. Rebalances and Stale Owners

When a key-group/source partition moves from worker A to B, A must stop reading/committing, close owned handles, and drop stale callbacks. B restores source progress/state from checkpoints. If A already sent a DB write before pausing, that write might land after B starts; enforce sink fencing/version guards where required.

### 17.4. Closing Must Never Delete Committed Outputs

A worker closing its file reader or scratch cursor after writing outputs must **preserve manifest/transaction-committed outputs**. Never put deletion of shared result directories, Kafka checkpoints, or dedup ledgers inside an iterator's `finally` block. Those belong to recovery or business state, not reader-owned scratch resources.

### 17.5. Reading and Publishing Are Two Separate Phases

~~~text
source partition / owned reader
   -> parse/filter/normalize
   -> group/aggregate
   -> staging output
   -> sink commit / manifest publication
   -> source progress checkpoint
   -> close source and scratch cleanup
~~~

This sequence is a conceptual diagram, **not a single end-to-end transaction**. Sources may close prior to downstream commits if data is staged durably and replays are safe. What is mandatory is zero lost data and zero duplicated effects per contract—not keeping readers open until the very end of every stage.

## 18. Observing and Testing Resource Lifecycles

A pipeline can emit right answers on 10 records while leaking file handles or DB connections every run. Therefore verify **resource state**, not output values alone.

### 18.1. Useful Metrics

| Metric | Observes | Why It Matters |
| --- | --- | --- |
| `open_readers_current` | Currently open readers | Catches leaks on early breaks/exceptions |
| `open_file_descriptors` | Process FDs | Can exhaust OS limits while heap looks fine |
| `jdbc_connections_in_use` | Borrowed connections | Pool exhaustion after cursor failures |
| `jdbc_open_cursors` | Open cursors/resultsets | Transaction/DB resource leaks |
| `source_close_total` | Close invocations requested | Insufficient alone to prove clean release |
| `source_close_failures_total` | Failures during close | Needs alerts/suppressed tracking |
| `source_early_stop_total` | Stops before EOF | Confirms TWR on short-circuit paths |
| `source_read_failures_total` | Mid-stream read errors | Must never be reported as EOF |
| `source_cancellation_total` | User/deadline cancellations | Monitors drain and resource cleanup |
| `source_inflight_requests` | Active HTTP/JDBC requests | Cancellation may not halt remote work |
| `consumer_queue_depth` | Records waiting downstream | Backpressure/bounded memory |
| `checkpoint_age_seconds` | Age of durable checkpoint | Crash replay distance |
| `uncommitted_source_records` | Read records awaiting sink commit | Prevents premature acking |
| `reconciliation_mismatch_total` | Source vs. output gaps | Catches dropped/duplicated results |

Attach resource lifetimes to **scopes** (task/partition/run), avoiding raw account IDs, event IDs, or PII in metric labels to prevent cardinality explosions and privacy leaks.

### 18.2. Testing Close on Break

A fake iterator can count close invocations:

~~~java
import java.util.Iterator;
import java.util.NoSuchElementException;

final class TrackingIterator
        implements Iterator<Integer>, AutoCloseable {

    int current = 0;
    int closes = 0;

    @Override
    public boolean hasNext() {
        return current < 3;
    }

    @Override
    public Integer next() {
        if (!hasNext()) throw new NoSuchElementException();
        return ++current;
    }

    @Override
    public void close() {
        closes++;
    }
}

static void testEarlyClose() throws Exception {
    TrackingIterator source = new TrackingIterator();

    try (source) {
        while (source.hasNext()) {
            if (source.next() == 1) {
                break;
            }
        }
    }

    if (source.closes != 1) {
        throw new AssertionError(
            "Resource must be closed exactly once");
    }
}
~~~

Place these declarations/methods in a Java 17 class; no JUnit required. It verifies only that **TWR calls close**, not that underlying files or sockets truly released; pair with real driver/FD checks and fault injection.

### 18.3. Testing with Fault-Injecting Sources

A fake `BufferedReader` throwing `IOException` on the second read verifies:

1. Adapter `hasNext` throws `UncheckedIOException` preserving the original cause.
2. TWR still invokes `close`.
3. Output is never marked clean EOF.
4. Checkpoints/progress do not advance past the failed record.
5. If `close` also throws, the close error appears in suppressed exceptions.
6. Retrying from the same snapshot does not duplicate sink effects due to idempotency.

### 18.4. Detecting Leaks Across Many Runs

Execute 1,000 open–partial-read–close cycles while monitoring FDs, pool usage, and tracked readers. If open resources climb continuously instead of returning to baseline, track down iterators lacking TWR, wrappers dropping close calls, or unfinished task cancellations.

Java heap post-GC need not return to an identical byte figure due to JIT/caches/pools, so monitor **actual external resources** and multi-run trends rather than single-run memory readings.

## 19. Common Design Mistakes

**Returning `reader.lines().iterator()` out of TWR.** Reader closes before the caller consumes the lazy iterator. Use callbacks or resource-owning factories.

**Returning plain `Iterator<T>` from a newly opened JDBC cursor.** Callers have no close path. Use `CloseableIterator` or consume within scope.

**Writing `for (Row x : iterable)` assuming for-each closes sources.** Enhanced for never calls close; wrap in `try (CloseableIterable<T> source=...)`.

**Calling `Files.lines(path).findFirst()` without TWR.** Terminal ops never close readers; `findFirst` short-circuits early.

**Building a Stream from a Spliterator and closing the Stream without `onClose`.** `Stream.close` knows nothing about the upstream reader; wire the close handler.

**Registering `onClose` yet forgetting to close the Stream.** `onClose` does not fire when terminal ops finish.

**Closing the reader inside `next()` on every item.** Subsequent reads fail; close on lifecycle/EOF policy, not per element.

**Auto-closing only at EOF.** `break`, `limit`, and validation errors never reach EOF and leak. TWR stays mandatory.

**Having `hasNext()` read a new record on every call.** Double `hasNext` calls drop records. Maintain a lookahead buffer.

**Returning null at EOF when element types allow null.** Ambiguous between real data and end-of-stream; `Iterator.next` must throw `NoSuchElementException`.

**Catching IOException and returning false.** Disguises read failures as clean EOF, risking truncated reports.

**Using manual `finally { close(); }` that swallows primary exceptions.** TWR handles suppressed errors automatically; manual cleanup must preserve the primary error.

**Adapter constructor fails after opening a reader without factory cleanup.** Leaks the reader when callers never received the object to close.

**Two owners independently closing one resource without clear contracts.** Clarify borrowed vs. owned; avoid double-close/use-after-close.

**Closing `Scanner(System.in)` inside a small helper.** Closes shared application stdin.

**Sharing one JDBC cursor across worker threads.** Cursors are normally not designed for concurrent `next`; create separate partitions/readers.

**Closing a JDBC Connection assuming it rolled back side effects.** Writes may already have committed before close; source checkpoints follow separate protocols.

**Calling `CompletableFuture.cancel(true)` assuming remote HTTP effects aborted.** Remote requests may still commit; track effect IDs and reconcile.

**Closing a worker-wide consumer/subscription when only one partition revokes.** Over-scoped close interrupts healthy sibling partitions.

**Using lazy readers yet calling `toList()` on the whole input.** Cleanly closed files still OOM; bound data and state.

**Calling `Stream.parallel()` on a single cursor.** Does not create thread-safe partitions; risks corrupted order/state.

**Closing readers as soon as records hit an in-RAM queue and acking the source.** Losing the queue before sink commit drops records.

**Deleting staging/outputs from `iterator.close()`.** Closing sources never grants permission to delete committed manifests/checkpoints/outputs.

**Testing only happy paths through EOF.** Test early breaks, short-circuits, exceptions, cancellations, timeouts, concurrent retries, and hard crashes.

## 20. Test Matrix for Closing Iterator-Wrapped Sources

| Test | Scenario | Expected Result |
| --- | --- | --- |
| T01 | Iterator from ArrayList | No external handle needing close |
| T02 | BufferedReader adapter opened | Clear owner and close path |
| T03 | Reader exhausted via TWR | Reader closes after EOF |
| T04 | Break after first record | Reader still closes |
| T05 | Early return from method | TWR still closes |
| T06 | Parser throws on second record | Reader closes, error propagates |
| T07 | Reader close also throws | Primary/suppressed preserved properly |
| T08 | Close called twice | Adapter never closes upstream twice |
| T09 | hasNext called three times before next | Still returns exact next record |
| T10 | next past EOF | NoSuchElementException |
| T11 | Blank lines in file | Not confused with EOF |
| T12 | readLine throws IOException | UncheckedIOException, never false |
| T13 | hasNext after close | Fails per contract |
| T14 | next after close | Fails per contract |
| T15 | Factory opens file then adapter constructor fails | File closed in failure branch |
| T16 | Factory opens JDBC Connection then prepare fails | Connection closed |
| T17 | Factory prepares Statement then executeQuery fails | Statement and Connection closed |
| T18 | ResultSet.next throws SQLException | Never treated as clean EOF |
| T19 | TWR with 3 resources | Closed in reverse opening order |
| T20 | Second resource's close fails | Remaining resource still gets closed |
| T21 | Returning BufferedReader.lines().iterator from TWR | Test catches use-after-close |
| T22 | Returning reader iterator with no close API | API flagged unsafe |
| T23 | Files.lines + count inside TWR | File handle closed |
| T24 | Files.lines + findFirst inside TWR | Handle closed despite short-circuit |
| T25 | Files.walk + limit inside TWR | Directory handles closed |
| T26 | DirectoryStream for-each with break | TWR closes directory stream |
| T27 | DirectoryStream for-each without TWR | Leak test flags design flaw |
| T28 | Scanner opening file via factory | Closes scanner-owned source properly |
| T29 | Scanner over shared System.in | Never closes shared stdin |
| T30 | StreamSupport over closeable iterator without onClose | Catches upstream leak |
| T31 | StreamSupport with onClose and TWR | Upstream closed |
| T32 | Registered onClose without closing Stream | Handler never executes |
| T33 | Stream.limit(1) + TWR | Reader closed |
| T34 | Stream.anyMatch short-circuit + TWR | Reader closed |
| T35 | Stream.collect throws | TWR closes and keeps primary failure |
| T36 | Owning mapped iterator | Wrapper.close delegates to source |
| T37 | Mapped iterator mapper throws | TWR closes source |
| T38 | Repeated Filter.hasNext calls | Zero dropped records |
| T39 | Closing borrowed wrapper | Never closes shared source |
| T40 | Single-use Iterable called iterator() twice | Rejects or opens independent cursor per contract |
| T41 | Two wrappers sharing one cursor | Ownership bug flagged |
| T42 | JDBC ResultSet mid-loop break | ResultSet/Statement/Connection closed |
| T43 | Changed JDBC fetchSize hint | Never treated as committed batch |
| T44 | Small JDBC Connection pool run repeatedly | No pool-slot leaks |
| T45 | JDBC commit timeout | Handled as IN_DOUBT, never assumed rolled back |
| T46 | Thread.interrupt mid-loop | Cooperative stop, reader closed |
| T47 | Task blocked on I/O during cancel | Timeout/cancel path enforced |
| T48 | Future.cancel after sending request | Never assumes remote effect rolled back |
| T49 | Source poll timeout with no record | Never confused with EOF |
| T50 | Infinite stream cancelled | Closes subscription/resources without EOF |
| T51 | Worker partition revoked | Closes owned readers, keeps shared state intact |
| T52 | Stale worker writes post-rebalance | Sink fencing/version guard blocks |
| T53 | Record read, sink uncommitted | Source not acked prematurely |
| T54 | Source checkpointed before side effect then crash | Test exposes lost-effect risk |
| T55 | Sink committed before checkpoint then crash | Idempotent replay |
| T56 | Batch CSV split cuts across record | Checkpoints align on record boundaries |
| T57 | Batch needs only 100 rows from huge file | Early close, bounded RAM |
| T58 | Stream.toList on infinite source | Test flags unbounded design |
| T59 | Map/groupBy cardinality near N | Budget/state controls enforced |
| T60 | Iterator.read failure after partial output | Never publishes full report |
| T61 | Resource.close after publication | Never deletes committed outputs |
| T62 | Old worker closes after handoff | Checkpoints remain available to new worker |
| T63 | Open reader + rollback connection failure | Logged/suppressed, recovery path |
| T64 | 1,000 open/early-break/close runs | FDs/pool usage stay flat |
| T65 | Close handler fires once | Per-owner close count accurate |
| T66 | Retried partial source read | Same snapshot and sink idempotency |
| T67 | Multiple source partitions | Independent checkpoints/owners per partition |
| T68 | Large dimension join with fact cursor | Memory-budgeted and both closed |
| T69 | HTTP iterator page request timeout | Never treated as EOF |
| T70 | Hard kill skipping finally | Independent supervisor/orphan cleanup exists |

### 20.1. Resource Invariant

Once a task finishes past its grace/close deadline:

\[
\text{OwnedResourcesOpened}
=
\text{OwnedResourcesClosedOrEscalated}.
\]

This formula classifies by **ownership and state**, rather than merely subtracting close calls from opens; a failing close must be marked **escalated/cleanup pending**, never treated as clean success.

When resource ownership is **transferred**, log the handoff so neither both sides claim ownership nor both disclaim responsibility.

### 20.2. Data Invariants Matter More Than `next()` Count

Calling `next()` N times does not prove N records landed at the sink. For a one-to-one snapshot without filtering or flatMap:

\[
N_{\mathrm{input}}
=
N_{\mathrm{committedUnique}}
+N_{\mathrm{pendingUnique}}
+N_{\mathrm{rejectedUnique}}
\]

only when identity sets are complete, mutually exclusive, and aligned with business policy. With source replays, **attempt** counts exceed logical records; reconcile by identity and sink commits rather than iterator advance counts.

### 20.3. Measure Outputs and Resources Together

A job with right monetary totals yet 100 leaked connections fails operationally; conversely, clean reader closing alongside premature source acks and missing transactions fails data integrity. Verification must jointly cover **data correctness, resource safety, and recovery semantics**.

## 21. Hands-On Exercise: Unified Iterator Across Files, JDBC, and Event APIs

A DATA_PROCESSING platform ingests payments from:

~~~text
CSV file snapshots
  -> BufferedReader -> CloseableIterator<String>

PostgreSQL payments
  -> Connection -> PreparedStatement -> ResultSet
  -> CloseableIterator<Payment>

REST API paginated events
  -> HTTP response/page cursor -> CloseableIterator<Event>

           | normalize / validate
           v
      dedup by eventId
           | group by customerId / currency / businessDate
           v
   count/sum + output staging + sink commit
           | checkpoint / manifest
~~~

Assumed parameters:

- CSV holds 2 million records with quoted newlines and UTF-8.
- PostgreSQL connects via a pool capped at 12 connections.
- A REST endpoint permits at most 20 in-flight requests and may time out.
- One branch finds the first record matching a predicate for audit; another scans the full snapshot.
- Sources may throw IOException/SQLException partway through reading.
- Workers may be cancelled mid-batch or have partitions revoked by the coordinator.
- A payment committed to the database before the source checkpoint persisted.
- Two workers process different source partitions; reports must remain accurate across replays.

**Requirements:**

1. Identify owners for readers, JDBC connections, HTTP clients, page responses, checkpoints, and published outputs.
2. Design `CloseableIterator<T>` APIs with clear close contracts per source.
3. For JDBC, write a factory cleaning up all opened resources if prepare/executeQuery fails.
4. For CSV, decide whether to return raw lines, parsed records, or callback-scoped processing; handle quoted newlines with a proper parser.
5. For REST pagination, never treat polling timeouts as EOF; include cancellation and retry horizons.
6. Write a loop reading 100 records then breaking; prove readers/cursors still close.
7. Write a Stream version with `onClose`; prove `limit(1)` and `findFirst` fail to run handlers without TWR.
8. Implement `FilteringIterator` with lookahead, proving repeated `hasNext()` calls never drop items.
9. Write `mapOwned` propagating close across parse/normalize layers.
10. Write a test where the primary error is a parser failure and close also fails; assert suppressed exceptions.
11. Design bounds for batch records **and** bytes/in-flight requests.
12. When a worker cancels inside `ResultSet.next()`, describe timeout/cancel APIs and handling uncertain transactions.
13. When a sink payment committed before source checkpointing, explain why closing/reopening the iterator does not prevent duplicates.
14. After rebalancing, ensure old owners close their resources without deleting checkpoints/state needed by new owners.
15. Build a dashboard tracking open handles, pool usage, close failures, early exits, source lag, and pending effects.
16. Test the 70 scenarios in section 20 or pick representative cases for every failure boundary.
17. Prove output reports stay accurate when re-reading the same snapshot after process crashes.
18. Compare memory cost of materializing 2 million records into a List against bounded stream processing.

### 21.1. Suggested API Structure

~~~java
// Contract for file-based sources:
interface CloseableIterator<T>
        extends java.util.Iterator<T>, AutoCloseable {
    @Override
    void close() throws java.io.IOException;
}

// Factory preserving clear ownership:
CloseableIterator<String> openFileRows(Path path)
        throws IOException;

// Stage borrowing without closing authority:
void aggregate(
    CloseableIterator<String> borrowedRows,
    SummarySink sink);

// Stage owning the full scope:
void runSnapshot(Path input, SummarySink sink)
        throws Exception {
    try (CloseableIterator<String> rows =
            openFileRows(input)) {
        aggregate(rows, sink);
    }
}
~~~

This is an **API sketch** to place in a class alongside `Path`, `IOException`, `SummarySink`, and implementations. Avoid having `aggregate` close a borrowed source; `runSnapshot` owns and closes it.

### 21.2. Result Verification Guide

For finite sources over stable snapshots, reconcile:

- Source occurrence count.
- Valid/invalid, duplicate, and conflict counts by business identity.
- Monetary totals per currency/customer/window when aggregating.
- Committed vs. pending outputs; never equate `next()` with sink commit.
- Open resource counts at start/end past grace deadlines.
- Close counts, close failures, and suppressed errors.
- Time/resource usage on early exits vs. full scans.
- Restart/replay accuracy after `kill -9` and idempotent output recognition.

### 21.3. Discussion Questions

**If an iterator returned `false`, is it guaranteed closed?** No. `Iterator` has no close contract; adapters may or may not auto-close on EOF. Callers still need explicit contracts and TWR for external resources.

**If a Stream ran `count()`, did the reader close?** Not automatically. With `Files.lines`, always close the Stream.

**Should `hasNext()` auto-close the reader at exhaustion?** Helpful as defense-in-depth, yet never replaces TWR due to early-exit paths. Auto-close must be idempotent and never mask read errors.

**Should we return `List<T>` instead of an iterator for simplicity?** When datasets are small and bounded, materializing and closing before returning makes sense. Large or unbounded sources need closeable iterators/streams and backpressure.

**Does closing a JDBC cursor roll back a transaction?** Never assume so. Transaction outcomes must be managed explicitly per JDBC/driver and business rules.

## 22. Implementation Checklist for Iterator-Wrapped Resource Sources

- [ ] Distinguished pure Collection iterators from iterators holding files, sockets, JDBC cursors, or subscriptions.
- [ ] API explicitly states whether sources are **owned**, **borrowed**, or **transferred**.
- [ ] Never return a lazy iterator out of a `try-with-resources` block that already closed the source.
- [ ] Never return a bare `Iterator<T>` if callers must close the source with no other close path.
- [ ] Resource-backed iterators provide documented `AutoCloseable`/factory/callback scopes.
- [ ] Task-owned readers/streams/cursors close inside TWR.
- [ ] `hasNext()` uses accurate lookahead without dropping records on repeated calls.
- [ ] `next()` throws `NoSuchElementException` past EOF, never returning fake nulls.
- [ ] I/O errors propagate instead of masquerading as clean EOF.
- [ ] Early breaks, returns, short-circuits, validation errors, and cancellations all trigger close paths.
- [ ] `close()` is idempotent where needed and explicitly reports close failures.
- [ ] Primary exceptions are never masked by cleanup failures; suppressed errors are preserved.
- [ ] Factory acquisition failures clean up partially opened resources.
- [ ] Map/filter/flat transform wrappers propagate ownership and closing cleanly.
- [ ] Never close shared clients/DataSources just because one iterator/task finished.
- [ ] `Files.lines`, `Files.walk/list/find`, and `DirectoryStream` are closed properly.
- [ ] `Scanner` closes scoped sources without accidentally closing shared `System.in`.
- [ ] `StreamSupport` adapters attach `onClose` when wrapping resource-owning sources.
- [ ] Callers actually call `Stream.close()` via TWR; never treat terminal ops as closes.
- [ ] Never share a single-use cursor across threads or nodes.
- [ ] JDBC manages ResultSet, Statement, and Connection order and explicit transactions.
- [ ] Fetch size is treated strictly as a hint, not a checkpoint or durable commit.
- [ ] Batches bound records, bytes, in-flight requests, and group cardinality.
- [ ] Cancellation enforces stop-intake, timeout/cancel APIs, and recovery paths for blocked I/O.
- [ ] Never treat Future.cancel/Thread.interrupt as rolling back remote side effects.
- [ ] Streaming never waits forever for EOF to close subscriptions upon job cancellation.
- [ ] Source offsets/checkpoints never advance before downstream durability per contract.
- [ ] Crash replays rely on idempotent sinks or matching protocols.
- [ ] On rebalances, local iterators close while shared checkpoints/window state stay intact for new owners.
- [ ] Closing source readers never deletes committed manifests/outputs.
- [ ] Tested EOF, early exits, repeated hasNext, read/close errors, cancellations, and pool exhaustion.
- [ ] Instrumented metrics for open handles, close failures, leaked cursors, and pending source records.
- [ ] Added fault injection for crashes after sink commit before source checkpoints.
- [ ] Reconciled counts, event IDs, and outputs when retrying from authoritative snapshots.

**Conclusion:** **Closing resources of data sources wrapped by iterators** is an **ownership and lifecycle** responsibility, never an automatic side effect of `Iterator.hasNext()`, `Iterable`, enhanced for, or Stream terminal operations. With Java 17, combine `try-with-resources`, `CloseableIterator`, `Files.lines`, `DirectoryStream`, JDBC resource scopes, and `Stream.onClose` to guarantee files/cursors release cleanly even on early exits or failures. In DATA_PROCESSING, sound design also separates **resource closing** from **checkpoints, transactions, and publication**: sources close promptly, uncommitted data remains replayable, committed outputs are never mistakenly deleted, and new workers recover state cleanly after crashes/rebalances. Measuring **data correctness, resource safety, and recovery behavior** together is what makes batch, streaming, and distributed pipelines reliable in operation.
