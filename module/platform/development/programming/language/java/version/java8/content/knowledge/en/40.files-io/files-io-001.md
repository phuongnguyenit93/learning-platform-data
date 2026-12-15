# BufferedReader.lines() and Lazy Data Sources in Java 8+

## 1. Problem: Processing a File Line by Line Without Loading the Entire Content Upfront

An application receives logs, configuration files, simple CSVs, or data exported from another system. We want to filter valid lines, transform their contents, and aggregate the results. If the file is very large, reading the entire file with **Files.readAllLines(...)** can consume a lot of memory because every line is stored in a collection before processing.

Since Java 8, **BufferedReader.lines()** returns a **Stream<String>**, allowing you to build a line-by-line processing pipeline:

~~~java
try (BufferedReader reader =
             Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    long nonEmptyLines = reader.lines()
            .map(String::trim)
            .filter(line -> !line.isEmpty())
            .count();
    System.out.println(nonEmptyLines);
}
~~~

This is an illustrative snippet **inside a method** that has a variable `path` of type `Path` and imports `java.io.*`, `java.nio.file.*`, `java.nio.charset.*`, `java.util.stream.*`; it is not a standalone program.

**Key takeaway: A Stream only describes the steps before a terminal operation runs.** Calling `reader.lines()` and intermediate steps like `map`/`filter` does not read the entire file on its own. Fetching each line happens when a terminal operation such as `count`, `collect`, `forEach`, `findFirst`, or `anyMatch` consumes the pipeline.

This lesson focuses on the **lazy nature of the data source**, when I/O occurs, the `BufferedReader` lifecycle, read exceptions, single-use `Stream` semantics, differences from `Files.lines`, and common pitfalls. All foundational APIs here have been available since Java 8 and **remain supported in current Java SE**; newer Java features are clearly marked.

## 2. What Does BufferedReader.lines() Actually Return?

In **java.io.BufferedReader**, the signature is:

~~~java
public Stream<String> lines()
~~~

The result is a **Stream<String>** where each element is a line of text from the `BufferedReader`. This method has existed since **Java 8 (since 1.8)**.

A line is interpreted according to the reading rules of `BufferedReader.readLine()`: the line terminator **is not included in the returned String**. A blank line can still become an empty `String`. The last line **does not need a newline character** to be read.

For example, a source consisting of three lines:

~~~text
alpha

beta
~~~

When traversed, the stream can sequentially provide the elements:

~~~text
"alpha"
""
"beta"
~~~

When the source is exhausted, `readLine()` returns `null`, and the `Stream` ends. **This does not mean the Stream is allowed to contain null as a final data line**: `null` here is an end-of-stream signal from the reader, not a business element.

**Reading by line** does not mean splitting text with a simple expression that only recognizes LF. `BufferedReader` understands the line terminators defined by the API. If you need to preserve bytes, preserve original line endings, or distinguish LF/CRLF precisely, processing with **BufferedReader.lines()** may lose that information; you must choose an appropriate character-level or byte-level reading approach.

## 3. Lazy Source, Intermediate Operations, and Terminal Operations

A pipeline:

~~~java
Stream<String> pipeline = reader.lines()
        .map(String::trim)
        .filter(s -> !s.isEmpty());
~~~

Only creates a **description of the work**; there is no terminal operation yet. Calling **map**, **filter**, **limit**, **distinct**, or **sorted** to build the pipeline does not mean all data has already been read.

When calling:

~~~java
long count = pipeline.count();
~~~

The `Stream` starts pulling data from `BufferedReader` on demand, runs the transformation/filtering steps, and returns a final result.

| Component | Example | Role |
| --- | --- | --- |
| Source | `reader.lines()` | Creates a `Stream<String>` lazily populated from the reader |
| Intermediate | `map`, `filter`, `limit` | Describes how to transform/select lines |
| Terminal | `count`, `collect`, `forEach` | Triggers source consumption and produces a result/side effect |

**Lazy does not mean every terminal operation reads little data.** `count` usually needs to read through to the end of the source. `collect(toList())` also consumes all data passed through the pipeline. Conversely, `findFirst`, `anyMatch`, or `limit` can **short-circuit**, meaning they stop early once enough data is available for the result.

Streams may also use buffers or read ahead at lower I/O layers; therefore **the number of line-read calls is not the number of physical bytes read from disk**. Laziness is a contract about how **elements are consumed**, not an exact promise about each OS access.

## 4. Common Misconception: Building a Pipeline Does Not Pull the File into Memory

An example:

~~~java
Stream<String> names = reader.lines()
        .map(String::trim)
        .filter(s -> !s.isEmpty())
        .map(String::toUpperCase);
~~~

If you stop here, the `Stream` has not been consumed yet. Nor is there a **List** holding all lines, because there is no `collect` step.

Then:

~~~java
List<String> firstTwo = names.limit(2)
        .collect(Collectors.toList());
~~~

Only now do the read operations necessary to find the first two non-empty lines, transform them to uppercase, and store the two values into the `List` take place.

**Do not misunderstand that `limit(2)` always reads exactly two raw lines.** If there are lines discarded by `filter`, the pipeline needs to read more to find two valid lines. Additionally, `BufferedReader` has an internal buffer; it can pre-read multiple characters from the underlying source.

In the runnable example in section 14, the data is **alpha**, a blank line, **beta**, **gamma**; the `limit(2)` result is **[ALPHA, BETA]**, because the blank line is filtered out.

## 5. Short-Circuiting: findFirst, anyMatch, limit

Terminal or intermediate operations that can help stop early:

- **findFirst()**: takes the first line in encounter order, if present.
- **findAny()**: takes any element, not intended for the "first line" requirement.
- **anyMatch(predicate)**: can stop when a matching line is encountered.
- **allMatch(predicate)**: can stop when a non-matching line is encountered.
- **noneMatch(predicate)**: can stop when a matching line is encountered.
- **limit(n)**: limits the number of elements emitted after the preceding steps.

For example, to check whether a file contains a comment line:

~~~java
boolean hasComment = reader.lines()
        .anyMatch(line -> line.startsWith("#"));
~~~

Once a matching line is found, the pipeline does not need to continue traversing the entire content to return `true`. However, **do not claim an exact number of source bytes read** because the `BufferedReader` layer may read ahead.

If you need the first valid line:

~~~java
Optional<String> firstNonEmpty = reader.lines()
        .map(String::trim)
        .filter(s -> !s.isEmpty())
        .findFirst();
~~~

`Optional.empty()` here means there is no matching line in the consumed stream data, not an `IOException`.

**Important limitation:** after calling a terminal operation, that `Stream` has been consumed and cannot be reused to call another terminal operation.

## 6. Lazy Does Not Mean Every Computation Uses Little Memory

The `BufferedReader.lines()` source can be traversed line by line, but **the downstream pipeline** can cause memory usage to grow large:

~~~java
List<String> all = reader.lines()
        .collect(Collectors.toList());
~~~

This snippet keeps all collected lines in a `List`; it should not be advertised as an O(1) memory solution just because the source is lazy.

**Stateful** operations like `sorted` or certain `distinct` configurations may also need to buffer many intermediate elements. For example:

~~~java
Optional<String> smallest = reader.lines()
        .sorted()
        .findFirst();
~~~

To know the smallest element according to the sort order, this pipeline needs to inspect the relevant data of the entire source. If you only need the minimum value, using **min(comparator)** can avoid sorting the whole set when structured appropriately, though it still must traverse the source to determine the result.

**Evaluate the memory of the entire pipeline**, not just the source:

| Approach | Memory risk |
| --- | --- |
| `filter` → `count` | Does not retain all lines; usually lightweight |
| `filter` → `findFirst` | Can stop early |
| `limit(10)` → `collect(toList)` | The `List` holds at most 10 results |
| `collect(toList)` without `limit` | Retains every selected element |
| `sorted` → `collect(toList)` | May retain/sort many elements |
| `groupingBy` key | Retains state proportional to number of groups and collector |
| `forEach` writing to a sink | Does not require retaining all lines, though the sink/side effect has its own cost |

**Do not assume every grouping or reduction operation uses fixed memory.** If the number of unique keys can grow with the number of lines, the resulting map can also become as large as the data.

## 7. BufferedReader Is a Resource; the Stream Depends on an Open Reader

**BufferedReader** wraps a `Reader` and may indirectly hold a file descriptor, socket, or I/O resource. Lines are read **after the terminal operation starts**, so the reader must remain open **throughout the entire pipeline consumption**.

Correct pattern:

~~~java
try (BufferedReader reader =
             Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    List<String> results = reader.lines()
            .filter(s -> !s.isEmpty())
            .limit(100)
            .collect(Collectors.toList());
    // Terminal operation finishes while reader is still open.
}
// Here reader is closed by try-with-resources.
~~~

**Do not create a Stream inside a try block and return it outside to be consumed after the reader has closed:**

~~~java
Stream<String> unsafe(Path path) throws IOException {
    try (BufferedReader reader =
                 Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
        return reader.lines(); // Wrong: reader closes before caller reads.
    }
}
~~~

The above is an illustrative anti-pattern that should not be used. When the caller invokes `count`/`findFirst`, I/O occurring after the reader has closed may throw `UncheckedIOException`.

**Ownership:** the code that creates and holds the `BufferedReader` is typically responsible for closing it. Use try-with-resources for **BufferedReader**, rather than relying on the terminal operation to close the resource automatically.

## 8. stream.close() and reader.close() Are Not the Same Thing

**Stream** has a `close()` method, but **BufferedReader.lines() has no contract stating that closing the Stream will automatically close the BufferedReader**. In the test program in section 14, closing the `Stream` with try-with-resources does not automatically call `close()` on the underlying reader.

Preferred pattern:

~~~java
try (BufferedReader reader =
             Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    reader.lines()
            .filter(line -> !line.startsWith("#"))
            .forEach(System.out::println);
}
~~~

If you want to close the `Stream` separately, you must still manage the reader:

~~~java
try (BufferedReader reader =
             Files.newBufferedReader(path, StandardCharsets.UTF_8);
     Stream<String> lines = reader.lines()) {
    lines.forEach(System.out::println);
}
~~~

Resource ordering in try-with-resources causes **lines.close()** to run first, then **reader.close()**. However, holding both resources here is usually unnecessary for a simple pipeline from `BufferedReader.lines`; what is mandatory is that the reader is closed.

**Do not confuse this with `Files.lines(path)`**: that API **returns a Stream that holds an open file and specifies that closing the Stream closes the file**. A later section clearly compares the two approaches.

## 9. A Stream Can Only Be Consumed Once

The following code is invalid with respect to the Stream lifecycle:

~~~java
Stream<String> lines = reader.lines();
long count = lines.count();

// Cannot re-consume the same Stream:
// Optional<String> first = lines.findFirst();
~~~

Once a terminal operation completes, the stream cannot be reused. Attempting to reuse it typically throws **IllegalStateException**, as tested in the Java 8 example.

**Do not treat calling `reader.lines()` again on the same `BufferedReader` as a way to "rewind the file".** Oracle explicitly states that after a terminal operation on a stream obtained from `BufferedReader.lines`, **there is no guarantee that the reader is at any specific position** to read the next character/line.

If you need to traverse a file from the beginning again, **open a new BufferedReader**, or use a source capable of creating an independent new stream with an appropriate contract:

~~~java
try (BufferedReader first =
             Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    long total = first.lines().count();
}

try (BufferedReader second =
             Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    Optional<String> head = second.lines().findFirst();
}
~~~

These are two independent reads of the same path, not reusing a `Stream` or relying on any guarantee about the old reader's position.

## 10. Do Not Operate Directly on the Reader While a Terminal Operation Is Running

This is a constraint **explicitly documented in the `BufferedReader.lines()` specification**:

While a terminal operation is executing on the `Stream`, **you must not operate directly on the `BufferedReader` itself**. If you do, the result of the terminal operation is **undefined** according to the API contract.

Example to avoid:

~~~java
try (BufferedReader reader =
             new BufferedReader(new StringReader("a\nb\nc\n"))) {
    reader.lines().forEach(line -> {
        // Semantically wrong: directly interfering with the same reader.
        // reader.readLine();  // IOException and undefined stream state.
    });
}
~~~

This is an illustrative snippet with `import java.io.*;` and the erroneous call intentionally commented out.

The constraint also applies when another thread tries to read from the same reader while the `Stream` is being consumed. **Do not share the same `BufferedReader` for multiple pipelines or threads to operate on arbitrarily**.

A `Stream` does not turn `BufferedReader` into an asynchronous source or a multi-consumer queue. If fan-out is needed, read lines in a single I/O-managing component and pass data to a queue or an abstraction with its own synchronization mechanism.

## 11. IOException During Stream Reading Becomes UncheckedIOException

A potentially surprising point: **BufferedReader.readLine()** is an I/O API with a checked exception, whereas lambda/Stream terminal operations do not declare `throws IOException` from that source.

Therefore, according to Oracle, when an **IOException occurs while `BufferedReader.lines()` continues reading**, it is **wrapped in a `java.io.UncheckedIOException`**, thrown by the Stream operation that caused the read.

Handling example:

~~~java
try (BufferedReader reader =
             Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    long count = reader.lines().count();
    System.out.println(count);
} catch (UncheckedIOException ex) {
    System.err.println("Error reading line: " + ex.getCause());
} catch (IOException ex) {
    System.err.println("Error opening or closing reader: " + ex);
}
~~~

This is an illustrative snippet inside a method with `path` and appropriate imports.

**Distinguish exception timing and types:**

- **Files.newBufferedReader(...)** may throw **IOException** when opening the file.
- **Reader.close()** may throw **IOException** when closing.
- **BufferedReader.lines()** creates the `Stream` before actual reading; a subsequent read error may surface from **count, collect, findFirst, forEach** as an **UncheckedIOException**.
- **Exceptions from application lambdas** such as `NumberFormatException` or `IllegalArgumentException` are business logic/parsing errors; they **do not automatically turn into `UncheckedIOException`** just by being inside the pipeline.

**Avoid catching `Exception` and returning fake data as if it succeeded.** If the pipeline is parsing critical data, mid-stream I/O failures must be recorded per contract rather than silently using partial results.

## 12. Creating a Stream from an Already-Closed Reader May Not Fail Immediately

According to the Javadoc, **BufferedReader.lines() may still return a Stream even if the BufferedReader has already been closed**. Only when a terminal operation requests a read does it encounter the I/O error wrapped in `UncheckedIOException`.

Example:

~~~java
BufferedReader reader =
        new BufferedReader(new StringReader("data\n"));
Stream<String> late = reader.lines();
reader.close();

try {
    late.findFirst(); // Only now is reading needed.
} catch (UncheckedIOException ex) {
    System.out.println("Reader closed before consumption");
}
~~~

This is an illustrative snippet inside a method declaring `throws IOException` or handling the checked exception of `close`. The program in section 14 tests this case.

**Do not assume that a successful `reader.lines()` call proves the reader is open and the file is readable.** A lazy source defers both **I/O work** and **certain I/O errors** until the terminal operation runs.

Therefore, if a method returns a `Stream` from an open source, it must **make ownership/lifetime explicit**. The simplest design is to run the terminal operation inside the reader's try-with-resources scope.

## 13. Comparing BufferedReader.lines, Files.lines, and Files.readAllLines

| API | What does it create? | Laziness | Who is responsible for closing? | Typical memory |
| --- | --- | --- | --- | --- |
| **BufferedReader.lines()** | `Stream<String>` over an existing reader | Yes | **Close the `BufferedReader`** in the scope that owns it | Depends on pipeline |
| **Files.lines(path, charset)** | `Stream<String>` tied to an open file | Yes | **Close the `Stream` itself**, usually try-with-resources | Depends on pipeline |
| **Files.readAllLines(path, charset)** | `List<String>` | Reads all lines before returning the `List` | File is managed by the API within the call | Holds all lines in the `List` |
| **BufferedReader.readLine()** | One `String` per call | Caller actively pulls each line | **Close the `BufferedReader`** | Can be lightweight if processed line by line |

**All three line-reading APIs and the overloads with explicit charsets remain supported.** `Files.lines` and `BufferedReader.lines` have existed since Java 8.

Using **Files.lines**:

~~~java
try (Stream<String> lines =
             Files.lines(path, StandardCharsets.UTF_8)) {
    long count = lines.filter(s -> !s.isEmpty()).count();
    System.out.println(count);
}
~~~

With **Files.lines**, the stream holds an open file, so **Stream.close() closes the file**. This is an essential difference from a `Stream` created by the caller via `BufferedReader.lines()`.

**Note:** some modern JDKs optimize parallel splitting for `Files.lines` with favorable charsets, but do not deduce that every parallel pipeline is always faster. `BufferedReader.lines` is tied to a single reader and is not suitable for arbitrarily requesting parallel traversal.

## 14. Standalone Java 17 Program: Laziness, Closing, Errors, and Aggregation

The following program includes a full class, filename, and imports, and requires no external libraries. It creates temporary data, deletes the file in `finally`, and does not depend on any pre-existing file on the machine. **`record Item`** is official syntax since Java 16; use JDK 17+ to compile.

Create file **BufferedReaderLazyDemo.java**:

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.StringReader;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class BufferedReaderLazyDemo {
    static final class CountingReader extends BufferedReader {
        int readLineCalls;
        CountingReader(String content) {
            super(new StringReader(content));
        }
        @Override
        public String readLine() throws IOException {
            readLineCalls++;
            return super.readLine();
        }
    }

    static final class TrackingReader extends BufferedReader {
        boolean closed;
        TrackingReader(String content) {
            super(new StringReader(content));
        }
        @Override
        public void close() throws IOException {
            closed = true;
            super.close();
        }
    }

    static final class FailingReader extends BufferedReader {
        FailingReader() {
            super(new StringReader("unused"));
        }
        @Override
        public String readLine() throws IOException {
            throw new IOException("forced-read-error");
        }
    }

    record Item(String name, int amount) { }

    static Item parse(String line) {
        String[] parts = line.split(",", -1);
        if (parts.length != 2 || parts[0].isEmpty()) {
            throw new IllegalArgumentException("bad row: " + line);
        }
        return new Item(parts[0], Integer.parseInt(parts[1]));
    }

    public static void main(String[] args) throws Exception {
        try (CountingReader reader =
                     new CountingReader("alpha\n\nbeta\ngamma\n")) {
            Stream<String> pipeline = reader.lines()
                    .filter(s -> !s.isEmpty())
                    .map(String::toUpperCase);
            System.out.println("readLine calls before terminal: "
                    + reader.readLineCalls);
            List<String> firstTwo = pipeline.limit(2)
                    .collect(Collectors.toList());
            System.out.println("first two: " + firstTwo);
            System.out.println("readLine calls after terminal: "
                    + reader.readLineCalls);
        }

        try (FailingReader reader = new FailingReader()) {
            Stream<String> pipeline = reader.lines();
            System.out.println("I/O error deferred: stream created");
            try {
                pipeline.findFirst();
            } catch (UncheckedIOException ex) {
                System.out.println("wrapped cause: "
                        + ex.getCause().getMessage());
            }
        }

        TrackingReader tracking = new TrackingReader("hello\n");
        try (Stream<String> lines = tracking.lines()) {
            System.out.println("tracked line: "
                    + lines.findFirst().orElse("missing"));
        }
        System.out.println("stream close closed reader: "
                + tracking.closed);
        tracking.close();
        System.out.println("explicit reader close: " + tracking.closed);

        BufferedReader earlyClosed =
                new BufferedReader(new StringReader("data\n"));
        Stream<String> delayed = earlyClosed.lines();
        earlyClosed.close();
        try {
            delayed.findFirst();
        } catch (UncheckedIOException ex) {
            System.out.println("consume after close fails: true");
        }

        Path file = Files.createTempFile("reader-lines-", ".txt");
        try {
            Files.writeString(file,
                    "#demo\nred,2\nblue,5\nred,3\ngreen,4\n\n",
                    StandardCharsets.UTF_8);
            try (BufferedReader reader =
                         Files.newBufferedReader(file, StandardCharsets.UTF_8)) {
                Map<String, Integer> totals = reader.lines()
                        .map(String::trim)
                        .filter(s -> !s.isEmpty() && !s.startsWith("#"))
                        .map(BufferedReaderLazyDemo::parse)
                        .collect(Collectors.toMap(
                                Item::name,
                                Item::amount,
                                Integer::sum,
                                TreeMap::new));
                System.out.println("aggregated: " + totals);
            }
            try (Stream<String> lines =
                         Files.lines(file, StandardCharsets.UTF_8)) {
                System.out.println("Files.lines count: " + lines.count());
            }
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
~~~

Compile and run:

~~~bash
javac BufferedReaderLazyDemo.java
java BufferedReaderLazyDemo
~~~

**Actual stdout verified when running on the test JDK:**

~~~text
readLine calls before terminal: 0
first two: [ALPHA, BETA]
readLine calls after terminal: 3
I/O error deferred: stream created
wrapped cause: forced-read-error
tracked line: hello
stream close closed reader: false
explicit reader close: true
consume after close fails: true
aggregated: {blue=5, green=4, red=5}
Files.lines count: 6
~~~

**How to read the output properly:**

- **before terminal: 0** illustrates that `reader.lines` + intermediate operations have not triggered reading yet.
- **first two** selects only the first two non-empty lines.
- **readLine calls after terminal: 3** is the count observed in this demo run. Do not treat the number 3 as an API guarantee for all implementations, optimizations, or physical byte reads. What is certain is that **the terminal operation triggers data reading**.
- **wrapped cause** comes from `FailingReader` throwing `IOException`; the error appears when `findFirst` consumes, as an `UncheckedIOException`.
- **stream close closed reader: false** demonstrates that in this demo there is no automatic closing of `BufferedReader` solely from `Stream.close`.
- **consume after close fails** illustrates closing the reader before the terminal operation.
- **aggregated** is the result of reading lines, trimming, skipping comments/blank lines, parsing data, and summing by key; `TreeMap` ensures key ordering in the output.
- **Files.lines count: 6** includes the comment, data lines, and one blank line. A trailing newline at the end of the file does not create an extra blank line.
- The temporary file is deleted in `finally`, while `BufferedReader` and the `Files.lines` `Stream` are closed with try-with-resources.

**Example limitation:** the data `"red,2"` is a simple two-column format. **String.split(",") is not a full CSV parser** for quoted fields, commas inside fields, multiline fields, or escaping. Real CSV data needs a proper parser or a strict dedicated contract.

## 15. Standalone Java 8 Program: Lazy Pipeline and Single-Use Stream

Create file **BufferedReaderLinesJava8Demo.java**. This code uses Java 8 APIs exclusively and has been compiled with **javac --release 8**, without using `record`, `Files.writeString`, or `String.isBlank` from later versions.

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.StringReader;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class BufferedReaderLinesJava8Demo {
    static final class CounterReader extends BufferedReader {
        int calls;
        CounterReader(String text) {
            super(new StringReader(text));
        }
        @Override
        public String readLine() throws IOException {
            calls++;
            return super.readLine();
        }
    }

    public static void main(String[] args) throws Exception {
        String data = " Java \n\n python \n JAVA \n unused\n";
        try (CounterReader reader = new CounterReader(data)) {
            Stream<String> stream = reader.lines()
                    .map(String::trim)
                    .filter(s -> !s.isEmpty())
                    .map(s -> s.toLowerCase(Locale.ROOT));
            System.out.println("before terminal: " + reader.calls);
            List<String> found = stream.limit(3)
                    .collect(Collectors.toList());
            System.out.println("selected: " + found);
            System.out.println("read calls: " + reader.calls);
            Map<String, Long> counts = found.stream()
                    .collect(Collectors.groupingBy(
                            s -> s,
                            TreeMap::new,
                            Collectors.counting()));
            System.out.println("counts: " + counts);
        }

        try (BufferedReader reader =
                     new BufferedReader(new StringReader("a\nb\n"))) {
            Stream<String> lines = reader.lines();
            System.out.println("line count: " + lines.count());
            boolean reused = false;
            try {
                lines.findFirst();
            } catch (IllegalStateException expected) {
                reused = true;
            }
            System.out.println("second terminal rejected: " + reused);
        }

        try (BufferedReader reader =
                     new BufferedReader(new StringReader("one\ntwo\n"))) {
            System.out.println("first line: " +
                    reader.lines().findFirst().orElse("missing"));
        }
    }
}
~~~

Run commands:

~~~bash
javac BufferedReaderLinesJava8Demo.java
java BufferedReaderLinesJava8Demo
~~~

**Verified stdout:**

~~~text
before terminal: 0
selected: [java, python, java]
read calls: 4
counts: {java=2, python=1}
line count: 2
second terminal rejected: true
first line: one
~~~

**Explanation:**

- The original string has a blank line and leading/trailing spaces. `map(trim)` then `filter` removes blank lines, and `limit(3)` picks the first three valid lines.
- **read calls: 4** is the number of `readLine` calls observed in this Java 8 demo; it illustrates an implementation detail, not an API guarantee across all Streams/JDKs.
- The resulting `Map` is sorted by key using `TreeMap`, independent of the group encounter order during reading.
- The `lines` `Stream` is already consumed after `count`, so calling `findFirst` again is rejected.
- The final part uses a new `BufferedReader` for the `findFirst` task; it does not try to rewind a consumed reader.

## 16. Line Formatting: Newlines, Whitespace, Blank Lines

**BufferedReader.lines()** splits lines according to `BufferedReader` reading rules and **does not retain line terminator characters** in `String` elements.

Cases worth testing:

| Source content | Lines the stream can provide |
| --- | --- |
| `"a\nb"` | `"a"`, `"b"` |
| `"a\nb\n"` | `"a"`, `"b"` |
| `"a\n\nb"` | `"a"`, `""`, `"b"` |
| `"\n"` | One empty line |
| Empty string | No lines |

**Do not call `trim()` by default for every source.** If leading/trailing whitespace is meaningful data (config files, fixed-width records), trimming can alter the payload. If you decide to normalize, document the contract clearly.

**Blank lines** can also carry sectioning meaning; `filter(!isEmpty)` should only be used when the source specification allows dropping them. For logs, dropping blank lines can lose formatting information.

**Do not treat the line count from a filtered pipeline as the physical line number in the file.** If you need the original line number, design a counter tied to the line-reading operation or an explicit loop; the order of `filter`/`map` determines which data continues through the pipeline.

## 17. Charset and Vietnamese Text: Specify UTF-8 Explicitly

A file is a **sequence of bytes**, and `BufferedReader` reads **characters** through a decoder. Choosing the wrong charset can corrupt Vietnamese text and international characters or cause decoding errors.

Recommended way to open:

~~~java
try (BufferedReader reader =
             Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    reader.lines().forEach(System.out::println);
}
~~~

**Files.newBufferedReader(path, StandardCharsets.UTF_8)** expresses the file's encoding explicitly. Do not rely on the platform default charset if the application's exchange format specifies UTF-8.

**Files.lines(path, StandardCharsets.UTF_8)** also accepts an explicit charset; the `Files.lines(path)` overload uses UTF-8 per current documentation.

**Unicode note:** case-insensitive comparison, trimming, and normalization can follow different locale/Unicode rules. Java 8's `String.trim` removes certain basic whitespace characters, not a comprehensive set of Unicode whitespace. If the contract requires handling broader Unicode whitespace, choose version-appropriate logic and test thoroughly.

**BOM:** do not assume every `Reader` source automatically strips any BOM for your format. If the system receives files with a BOM, specify the handling behavior clearly and test the start of the first line.

## 18. Parsing and Data Errors: Do Not Confuse Them with I/O Errors

Suppose each line must have the format **key,integer**. A pipeline might look like:

~~~java
Map<String, Integer> totals = reader.lines()
        .map(String::trim)
        .filter(s -> !s.isEmpty() && !s.startsWith("#"))
        .map(MyParser::parseLine)
        .collect(Collectors.toMap(
                Item::key,
                Item::count,
                Integer::sum));
~~~

**This is illustrative code**, not standalone runnable: it needs classes `MyParser` and `Item` with matching methods and invalid-data handling rules. Section 14 provides a simple runnable example with parsing.

**Distinguishing errors:**

- **IOException/UncheckedIOException:** source read error, missing file, decoder failure, or other I/O error.
- **IllegalArgumentException/NumberFormatException:** a line's data violates the parser's contract.
- **NullPointerException:** data-processing logic bug, e.g. a callback does not support `null` yet receives `null` from another component.
- **Exceptions when writing results:** may come from the sink, database, or network, not necessarily from `BufferedReader`.

**Fail explicitly by default** if a malformed line is encountered in a pipeline requiring integrity. If the requirement is to skip bad lines, codify that policy: record error counts and locations, and test that information is not swallowed unintentionally.

**Do not wrap the whole pipeline in `catch(Exception)` and return a partial result Map as if it were complete**, unless the API defines a partial-result state and dedicated handling.

## 19. Reader.lines() Does Not Turn Blocking I/O into Asynchronous I/O

Elements are pulled **lazily**, but calling `BufferedReader.readLine` on a file/socket remains synchronous I/O per the `Reader` contract.

- If data is not yet available or the device is slow, the terminal operation can **block the calling thread**.
- Using a `Stream` does not create worker threads or a nonblocking event loop.
- Placing the pipeline inside **CompletableFuture.supplyAsync** only moves blocking work onto an executor; it does not make the read operation nonblocking.
- Under high concurrency, consider executor sizing, work limits, timeouts, cancellation, and resource closing.

**Do not arbitrarily call `parallel()` on `BufferedReader.lines()`.** The source is backed by a single reader and must not be operated on concurrently at will. Parallel streams can introduce splitting overhead, unexpected processing order, or difficulty keeping I/O and side effects correct; there is no guarantee of speedup.

**Files.lines** with certain charsets may have a better spliterator in modern JDKs, but that is not a blanket recommendation to use `parallel` for all files. Performance must be measured while preserving the processing contract.

## 20. Ordering, forEach, and Side Effects

A file has a line order. When processed sequentially, `reader.lines().map(...).forEach(...)` normally reflects the source traversal order, whereas when switching to parallel processing, **forEach does not promise the invocation order of side effects**.

If output must strictly follow encounter order in a `Stream` with an encounter order, **forEachOrdered** is the clearer API:

~~~java
reader.lines().forEachOrdered(System.out::println);
~~~

Even so, **forEachOrdered does not replace resource management**. The reader still needs to remain open while the terminal operation runs and must be closed upon completion.

**Do not attach critical side effects to `peek`** as mandatory business logic: `Stream` is allowed to optimize away steps in certain pipelines, and `peek` is primarily an observation/debugging aid. Transformations and terminal operations should express business logic clearly.

**If transactions are needed:** for example, each line inserts a database record, updating the database inside `forEach` can leave partial data if line N fails. You need dedicated batching/transactions/idempotency and a rollback policy. Streams are not transactional by themselves.

## 21. API Design When Returning Results from a File

A service method can **read and process completely within the reader's ownership scope**, then return a finished result:

~~~java
List<String> firstMatches(Path path) throws IOException {
    try (BufferedReader reader =
                 Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
        return reader.lines()
                .filter(line -> line.startsWith("INFO"))
                .limit(50)
                .collect(Collectors.toList());
    }
}
~~~

This is an illustrative method requiring imports for the related types. The `List` holds at most 50 matching lines; the file itself is not loaded entirely into the `List`.

If an API truly needs to **return a Stream for the caller to consume**, it needs a clear ownership contract: **the caller must close the Stream/file promptly**, and the reader must stay alive until the terminal operation finishes. When reading a file by path, **Files.lines(path, charset)** is often more convenient because the `Stream` owns the file under its close contract:

~~~java
Stream<String> openLines(Path path) throws IOException {
    return Files.lines(path, StandardCharsets.UTF_8);
}
~~~

The caller must use:

~~~java
try (Stream<String> lines = openLines(path)) {
    lines.forEach(System.out::println);
}
~~~

These two snippets are an illustrative method and call site in the same scope with appropriate imports and exception handling.

**Do not make the caller guess who closes the reader.** Avoid methods that open a `BufferedReader` in a `try` block and return `reader.lines()` after the reader is closed.

## 22. Common Mistakes When Using Lazy Data Sources

1. **Returning a `BufferedReader` Stream outside try-with-resources:** the reader closes before the caller consumes it.
2. **Assuming `reader.lines()` has already read everything:** I/O only occurs when the terminal operation demands it.
3. **Assuming a large file automatically uses little memory:** `collect(toList)`, `sorted`, or `groupingBy` can still retain large amounts of data.
4. **Forgetting to close `BufferedReader`:** can leak file/socket resources.
5. **Thinking `Stream.close` always closes `BufferedReader`:** with `BufferedReader.lines`, manage the `Reader` separately; do not confuse with `Files.lines`.
6. **Calling `reader.readLine` directly while a Stream terminal operation is running:** result is undefined per the API.
7. **Assuming the reader is at a specific position after a terminal operation:** Oracle makes no position guarantee.
8. **Reusing the same Stream for a second terminal operation:** Streams are single-use and typically throw `IllegalStateException`.
9. **Closing the reader before the terminal operation:** read errors may only surface when the Stream is consumed.
10. **Catching only `IOException` from `Files.newBufferedReader`:** I/O during traversal can throw `UncheckedIOException`.
11. **Swallowing `NumberFormatException` as `IOException`:** those are different error categories requiring separate policies.
12. **Filtering out blank lines without checking source data:** blank lines may be meaningful.
13. **Calling `trim` unconditionally:** can strip valid whitespace.
14. **Omitting charset for interchange files:** easily breaks Vietnamese text or international data.
15. **Assuming `limit(n)` always reads exactly `n` physical lines:** filtering and buffering can require more.
16. **Calling `parallel()` arbitrarily:** no guarantee of faster speed or safe side effects.
17. **Writing per-line side effects without transactions:** a mid-stream failure can leave partial results.
18. **Treating a trailing newline at EOF as a new blank line:** the final line terminator does not add an extra empty element.
19. **Using `split(",")` as a general CSV parser:** lacks proper support for quoting/escaping/multiline.
20. **Testing only on small valid files:** missing tests for I/O errors, empty files, malformed lines, and lifecycle.

## 23. Testing and Operations Checklist

| Test area | What to verify |
| --- | --- |
| Laziness | No data read while merely building the pipeline; terminal triggers reading |
| Short-circuiting | `limit`/`findFirst` stop once enough results are found per semantics; do not rely on byte count |
| Blank lines | Blank lines can be `""` elements; filter only when the contract allows |
| Empty file | Stream has 0 lines |
| Last line without newline | Last line is still read |
| Unicode | UTF-8, Vietnamese text, special characters work properly |
| Closing reader | Reader closes after terminal operation, not before |
| Closing Stream | Do not confuse `BufferedReader.lines` ownership with `Files.lines` |
| Reading after close | Error is detected when the terminal operation requests a read |
| I/O failure | `UncheckedIOException` wraps the underlying `IOException` from reading |
| Parser failure | `NumberFormatException`/`IllegalArgumentException` are distinct from I/O errors |
| Single-use | Do not reuse a Stream after a terminal operation |
| Reader interference | Do not read directly from the same reader during consumption |
| Memory | Pipeline avoids unbounded `collect`/`sorted` for large workloads |
| Concurrency | Do not use `parallel` or share a `Reader` arbitrarily |
| Cleanup | Try-with-resources and `finally` release temp files/executors if any |

**Write deterministic tests:** use `StringReader` or temporary files with fixed content. For I/O errors, use a `BufferedReader` subclass that intentionally throws `IOException` in `readLine`. Do not rely on `Thread.sleep` to guess when data is read.

**Do not measure only elapsed time:** a slow pipeline can stem from I/O, parsing, charset, output sink, GC, buffering, or retained objects. Measure the actual bottleneck and memory profile before optimizing.

## 24. Exercises with Answers

**Exercise 1.** After `reader.lines().map(String::trim).filter(...)`, has the file been read yet?

**Answer:** Not yet; there is no terminal operation. The stream describes a lazy pipeline and I/O does not have to complete yet. Reading happens when a terminal operation consumes it.

**Exercise 2.** A file has `"a"`, a blank line, `"b"`. How many raw lines might `filter(!isEmpty).limit(2)` pull?

**Answer:** It may need to pull three logical lines to find two non-empty lines. Do not conclude it reads exactly two physical lines.

**Exercise 3.** Is `return reader.lines()` inside try-with-resources safe?

**Answer:** No. The reader closes when exiting `try`, before the Stream is consumed. The caller may hit `UncheckedIOException`.

**Exercise 4.** Does closing the Stream from `BufferedReader.lines` guarantee closing the reader?

**Answer:** There is no such contract; the code owning the reader must close the `BufferedReader`. `Files.lines` is different: closing the Stream closes the file.

**Exercise 5.** Can you call `count()` then `findFirst()` on the same Stream?

**Answer:** No. The Stream has already been consumed. To read the file from the start again, open a new reader/stream under the appropriate contract.

**Exercise 6.** If `readLine` hits an I/O error during `collect`, what exception type can occur?

**Answer:** `UncheckedIOException` wrapping `IOException`. Do not confuse it with `IOException` when opening/closing the reader or parse errors in lambdas.

**Exercise 7.** If the reader is already closed and `reader.lines()` does not throw immediately, does that mean data is readable?

**Answer:** No. A lazy Stream may only throw `UncheckedIOException` when a terminal operation requests a read.

**Exercise 8.** What is the key difference between `Files.readAllLines` and `Files.lines`?

**Answer:** `readAllLines` returns a `List` already containing all lines. `Files.lines` provides a lazily populated `Stream`, and you must close the `Stream` to close the file.

**Exercise 9.** Does `lines().collect(toList())` on a huge file guarantee low memory usage?

**Answer:** No, the `List` retains every collected line; source laziness does not eliminate the memory used by a terminal collector.

**Exercise 10.** Can you call `reader.readLine` inside a `forEach` callback of `reader.lines()`?

**Answer:** No. Oracle states that operating on the reader while a terminal operation is executing makes the result undefined.

**Exercise 11.** Can you call `parallel()` by default to read a file twice as fast?

**Answer:** No. `BufferedReader.lines` is tied to a single reader, and source splitting plus side effects have specific costs/semantics; you must benchmark performance and preserve the contract.

**Exercise 12.** Are a blank line and an empty file the same?

**Answer:** No. An empty file has 0 lines; a file containing one newline can yield one empty `String` line.

**Exercise 13.** Is the line `"red,2"` read by the Stream already an `Item`?

**Answer:** Not yet. `BufferedReader.lines` returns `String`; a separate parser must interpret the schema, validate, and convert it into an `Item`. If the real schema is CSV with quotes/escapes, simple splitting is insufficient.

**Exercise 14.** Why does code need `StandardCharsets.UTF_8`?

**Answer:** To specify how the decoder converts bytes into characters, preserving Vietnamese text and file format correctly instead of relying on the environment's default charset.

## 25. Summary and Current Official Java Documentation

**Most important principles:**

1. **BufferedReader.lines() returns a lazy Stream<String>**, reading lines as the terminal operation demands them.
2. **map/filter only build the pipeline**; `count`/`collect`/`forEach`/`findFirst` trigger consumption.
3. **limit/findFirst can stop early**, though filtering and buffering make actual lines/bytes read differ.
4. **A lazy source does not guarantee low memory for the whole pipeline**: `collect(toList)`, `sorted`, and grouping can retain large datasets.
5. **Keep BufferedReader open while the Stream is consuming** and close it with try-with-resources.
6. **Do not confuse `stream.close` with `reader.close`** on `BufferedReader.lines`; with **Files.lines**, closing the Stream closes the file.
7. **Do not operate directly on the same reader during a terminal operation** and do not assume the reader stays at any specific position after the terminal operation ends.
8. **Streams are single-use**; there is no second terminal operation on the same Stream.
9. **I/O errors during traversal** can appear as **UncheckedIOException**, distinct from checked `IOException` on open/close and from parse errors.
10. **Specify a charset**, handle blank lines/whitespace per contract, and do not use simple splitting in place of a complex CSV parser.
11. **This is synchronous I/O**; a Stream does not make it nonblocking or parallel by itself.
12. **Testing resource errors and short-circuiting** is just as important as testing valid content.

**Supported Oracle Java SE 25 References:**

- **BufferedReader.lines()** — laziness, reader interference, state after terminal operation, and `UncheckedIOException`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/BufferedReader.html
- **Files.lines/Files.newBufferedReader/Files.readAllLines** — ownership, lazy file reading, and charset: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html
- **Stream** — terminal/intermediate operations, single-use, `onClose`, encounter order: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html
- **UncheckedIOException** — wrapper for checked `IOException` in Streams: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/UncheckedIOException.html
- **StandardCharsets** — UTF-8: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/StandardCharsets.html
- **Collectors** — `toList`, `toMap`, `groupingBy`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html

**Version note:** `BufferedReader.lines`, `Stream`, `Files.lines`, and `Collectors` have existed since Java 8 and continue to be supported. The first program requires Java 17+ for `record` and `Files.writeString` (Java 11+); the second program compiles cleanly targeting Java 8. Do not use legacy APIs as the primary solution.

**Practical conclusion:** lazy data sources let you begin processing without loading an entire file upfront, but require you to **manage when reading happens and the Reader lifecycle**. Only consume the Stream while the Reader is open, expect that I/O errors can surface late, and design the pipeline according to actual memory, ordering, and reliability requirements.
