# `Reader.of(CharSequence)` and Choosing a Character Input Source

## 1. What's New in Java 24: Bringing `CharSequence` into Character Streams

Text-parsing libraries often accept a `java.io.Reader` to read data incrementally: JSON/XML/CSV parsers, syntax analyzers, template engines, converters, filters, or configuration-reading APIs. Meanwhile, data already in memory is sometimes a `String`, `StringBuilder`, `StringBuffer`, or `CharBuffer` — all of which are implementations of `CharSequence`.

Starting in **Java 24**, `java.io.Reader` adds the factory method:

```java
public static Reader of(CharSequence cs)
```

It creates a `Reader` that starts reading from the first character of the given `CharSequence`. Instead of having to convert a `StringBuilder` to a `String` and then create a `StringReader`, an application can use:

```java
StringBuilder text = new StringBuilder("Hello Java");
try (Reader source = Reader.of(text)) {
    // Pass source to a parser that accepts java.io.Reader
}
```

This is the lesson **"`Reader.of(CharSequence)` and Choosing a Character Input Source"** in the **Standard Library Additions** chapter of the **JAVA_VERSION_JAVA24** module. The focus is not only on the new syntax, but on deciding **whether the data source is currently characters or bytes, whether it is mutable or not, who closes the Reader, and whether buffering/decoding is needed**.

> **Current Status (2026-11-29):** `Reader.of(CharSequence)` is a **standard API since Java 24**, under change **JDK-8341566**; it continues to be supported in **JDK 25, 26, and 27**. No `--enable-preview` or separate `--add-modules` is needed because `java.io` is in `java.base`. On **JDK 25+**, `Reader` also has `readAllAsString()` and `readAllLines()`; **those two methods do not exist on Java 24**. This lesson uses Java 24–compatible operations and only mentions newer APIs when helpful for upgrade decisions.

**Expected outcomes:** know when to use `Reader.of`, `StringReader`, `CharArrayReader`, `Files.newBufferedReader`, `InputStreamReader`, or `Reader.nullReader`; understand `mark/reset`, EOF, character encoding, `CharSequence` mutability, and how to use `try-with-resources`.

Verification sources: [Oracle JDK 24 — Reader](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/io/Reader.html), [JDK 24 Release Notes — JDK-8341566](https://www.oracle.com/java/technologies/javase/24all-relnotes.html), [Oracle JDK 27 — Reader](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/Reader.html).

## 2. Distinguishing a **Character** Source from a **Byte** Source

`CharSequence` defines a sequence of `char` values (**UTF-16 code units**) already residing in JVM memory. `Reader.of` does **not** accept `byte[]`, does not open files, and **does not decode UTF-8**.

```mermaid
flowchart TD
    A{What form is the data currently in?}
    A -->|CharSequence: String / StringBuilder / CharBuffer| B[Reader.of]
    A -->|char array| C[CharArrayReader]
    A -->|Text file| D[Files.newBufferedReader UTF-8]
    A -->|InputStream / socket / byte array| E[InputStreamReader + Charset]
    A -->|String and legacy API requiring StringReader| F[StringReader]
    A -->|Intentionally empty character source| G[Reader.nullReader]
    B --> H[Reader consumer / parser]
    C --> H
    D --> H
    E --> H
    F --> H
    G --> H
```

**An important rule:** converting from bytes to characters requires **charset decoding**, such as UTF-8. Converting from a `CharSequence` to a `Reader` only changes **how data that is already characters is accessed**. If you receive UTF-8 bytes from the network or a file and pass them straight into `Reader.of(new String(bytes))`, you have decoded using the **default charset**, which may differ from the protocol requirement; you should specify the charset explicitly.

| Actual Data Source | Recommended API | Does it decode bytes to characters? |
| --- | --- | --- |
| Existing `String` | `Reader.of(string)` | **No**, because the source is already characters |
| `StringBuilder` / `StringBuffer` not modified while reading | `Reader.of(builder)` | No; no need to call `toString()` at reader creation |
| `CharBuffer` kept stable | `Reader.of(charBuffer)` | No; reads the `CharSequence` slice represented by the buffer |
| `char[]` array or subarray slice | `new CharArrayReader(array, offset, length)` | No; reads existing characters directly |
| Text file with a clear charset | `Files.newBufferedReader(path, UTF_8)` | **Yes**, decodes file data |
| `InputStream` from socket/HTTP/file/`byte[]` | `new InputStreamReader(stream, UTF_8)` | **Yes**, converts bytes into characters |
| `String` source for legacy code or JDK pre-24 compatibility | `new StringReader(string)` | No |
| Intention to test with an empty source | `Reader.nullReader()` | No; immediate EOF from the start |

## 3. API Contract of `Reader.of`: What to Remember Before Using It

The **Java 24** Oracle Javadoc clearly specifies:

1. **Parameter:** `Reader.of(cs)` accepts a non-`null` `CharSequence`; if `cs == null`, it throws **`NullPointerException`**.
2. **Initial position:** the reader is positioned at the **beginning** of the character sequence corresponding to `cs` when reading starts.
3. **`mark` and `reset`:** the created reader **supports both operations**, so `markSupported()` returns `true`.
4. **Reading to the end:** `read()`/`read(char[])` follows the `Reader` contract, reporting `-1` when no characters remain (except when reading into a zero-length array, which returns `0`).
5. **Closing the reader:** `close()` ends usage; subsequent `read` calls after closing are rejected with **`IOException`** per the `Reader` contract.
6. **Not thread-safe:** the returned reader is **not safe for concurrent operations by multiple threads**; if sharing is unavoidable, the caller must provide appropriate synchronization.
7. **Do not mutate the source while the reader is open:** if the `CharSequence` changes (such as increasing/decreasing `length()`), **the behavior is undefined**. Do not rely on the reader "seeing" newly appended data.

Points 6 and 7 are **two distinct issues**:

- **Same reader across multiple threads**: read position/mark/reset state can race, even if the source is an immutable `String`.
- **Mutable source modified while the reader is open**: the result is unspecified **even with only a single thread**, if that thread's code appends to or replaces the builder before reading finishes.

Therefore, **the safest pattern** is **one reader for one read pass**, backed by an unchanged `CharSequence` throughout the reader's entire lifecycle. For data that must be snapshotted, create an independent `String` **before** calling `Reader.of`.

### 3.1. `Reader.of` Is Not an Alias for `Reader.nullReader`

```java
Reader.of("");                  // Reader reading 0 characters, supports mark/reset
Reader.nullReader();            // Empty reader, does NOT support mark/reset
Reader.of(null);                // Throws NullPointerException
```

Do not automatically replace a `null` request field with `Reader.nullReader()`: `null` may represent **missing required data**, whereas an empty string represents **valid data with zero characters**. The two states have different business meanings.

## 4. Java 24 Hands-On: Reading `StringBuilder` with `mark/reset` and `transferTo`

This example runs on **JDK 24** without needing preview features, demonstrating that the factory reads directly from a `StringBuilder`, can mark a position and reset back to it, and copies **the remaining characters** to a `Writer`.

Create the file `ReaderOfBasics24.java`:

```java
import java.io.IOException;
import java.io.Reader;
import java.io.StringWriter;

public class ReaderOfBasics24 {
    public static void main(String[] args) throws IOException {
        StringBuilder generated = new StringBuilder("Ada\nLinh\n");

        // Do not modify generated while the reader is open.
        try (Reader source = Reader.of(generated)) {
            System.out.println("markSupported=" + source.markSupported());
            source.mark(100);

            char[] first = new char[3];
            int count = source.read(first, 0, first.length);
            System.out.println("first=" + new String(first, 0, count));

            source.reset(); // Return to the initially marked position.
            StringWriter sink = new StringWriter();
            long chars = source.transferTo(sink);

            System.out.println("chars=" + chars);
            System.out.println("text=" + sink.toString().replace("\n", "|"));
        }

        Reader closed = Reader.of("x");
        closed.close();
        try {
            closed.read();
            throw new AssertionError("Expected IOException after close");
        } catch (IOException expected) {
            System.out.println("closed=IOException");
        }
    }
}
```

Compile and run:

```bash
java --version
javac --version
javac --release 24 ReaderOfBasics24.java
java ReaderOfBasics24
```

Expected output:

```text
markSupported=true
first=Ada
chars=9
text=Ada|Linh|
closed=IOException
```

**Why is `chars == 9`?** The source has 3 characters `Ada` + 1 newline + 4 characters `Linh` + 1 newline. `reset()` moves the reader back to the beginning before calling `transferTo`. If `reset` were omitted, the first 3 characters already read would not be copied again by `transferTo`, because `transferTo` reads from the **current position** to EOF.

**Resource ownership:** `Reader.of` reads from memory and has no file descriptor to release like `Files.newBufferedReader`. However, `Reader` is still `Closeable` and should follow the lifecycle contract; `try-with-resources` keeps the code independent of whether the source is in-memory or file-backed when refactoring.

## 5. Choosing `Reader.of` or `StringReader`?

`StringReader` remains a **valid and supported** API class. Java 24 **does not deprecate** or remove it. Key differences:

| Aspect | `Reader.of(CharSequence)` | `new StringReader(String)` |
| --- | --- | --- |
| Available since JDK | **24** | **1.1**, still works fine on newer JDKs |
| Input | Any suitable `CharSequence` | `String` only |
| If the source is `StringBuilder` | Call `Reader.of(builder)` directly | Must create a `String` first: `new StringReader(builder.toString())` |
| Snapshot of mutable source | **Must not be assumed**; must stay fixed or be snapshotted beforehand | The `String` created by `builder.toString()` is a value snapshot |
| `mark/reset` | Yes | Yes |
| Thread-safety | Javadoc **explicitly states not thread-safe** | Implementation synchronizes operations; sharing one reader still shares position/mark |
| Performance | May avoid conversion/synchronization in **some cases** | May incur extra cost when the input is not yet a `String` |
| JDK 17/21–compatible code | **No** | **Yes** |

The Oracle JDK 24 release notes state that `Reader.of` **can be more efficient than `StringReader` in some cases**, by avoiding conversion to `String` and synchronization overhead. That is **not a guarantee** of being faster for every `CharSequence` or every parser. When the source is already a `String`, the difference may be negligible; to optimize, benchmark on a real workload and JDK.

### 5.1. A Clear Choice Regarding Mutable Input

```java
StringBuilder builder = new StringBuilder("order:42");

// Valid: builder does not change until the reader is closed.
try (Reader reader = Reader.of(builder)) {
    // parser(reader)
}

// Valid: take a snapshot before passing to a component with its own lifecycle.
String snapshot = builder.toString();
try (Reader reader = Reader.of(snapshot)) {
    // parser(reader)
}

// Also valid: legacy interface that only accepts String.
try (Reader reader = new java.io.StringReader(snapshot)) {
    // parser(reader)
}
```

**Do not do this**:

```java
StringBuilder builder = new StringBuilder("abc");
Reader reader = Reader.of(builder);
builder.append("def"); // CharSequence mutated while reader is open: undefined!
// Do not rely on the reader reading "abcdef" under any rule.
reader.close();
```

Here, **undefined** means Java **guarantees no behavior** when the source is mutated, not "the system will definitely throw an exception." A test that happens to pass on one JVM build does not turn it into a long-term contract.

## 6. `CharBuffer`: Special Notes on `position` and `limit`

`CharBuffer` also implements `CharSequence`; however, how `charAt(int)` and `length()` behave **depends on the range from `position()` to `limit()`**. Therefore, with `Reader.of(buffer)`, you must understand the **buffer's current view** before reading.

Runnable Java 24 example:

```java
import java.io.Reader;
import java.io.StringWriter;
import java.nio.CharBuffer;

public class CharBufferWindow24 {
    public static void main(String[] args) throws Exception {
        CharBuffer buffer = CharBuffer.wrap("prefix:payload");
        buffer.position(7); // After "prefix:".

        try (Reader source = Reader.of(buffer)) {
            StringWriter out = new StringWriter();
            source.transferTo(out);
            System.out.println(out); // payload
        }
    }
}
```

```bash
javac --release 24 CharBufferWindow24.java
java CharBufferWindow24
```

Do not call `buffer.clear()`, `buffer.flip()`, `buffer.position(...)`, or `buffer.limit(...)` **while the reader is open**; those changes alter the `CharSequence` seen through the buffer. For a `CharBuffer` whose contents might be modified by another thread, take a `buffer.toString()` snapshot before passing it to `Reader.of`.

**One nuance:** `buffer.asReadOnlyBuffer()` prevents writing data through that view, but its `position/limit` can still be adjusted and the underlying shared storage can still be modified through another object. Do not confuse a **read-only view** with an **immutable snapshot**.

## 7. `CharArrayReader`: When the Source Is Already `char[]`

When a parser already has an array of `char` values or needs to read a **specific slice** of an array, `CharArrayReader` is the direct way to express it:

```java
char[] chars = "prefix:answer".toCharArray();
try (Reader source = new java.io.CharArrayReader(chars, 7, chars.length - 7)) {
    // source only reads the part after "prefix:".
}
```

According to the [JDK 24 CharArrayReader Javadoc](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/io/CharArrayReader.html), the constructor accepts **the array without copying**, and can specify `offset` and `length`. It also supports `mark/reset`. Do not use `Reader.of(new String(chars))` if you only need to wrap an existing array, because creating an intermediate `String` is unnecessary.

**Avoid modifying an array currently in use by a reader**, especially when multiple threads are involved. If a stable snapshot is needed, make a copy first; if you need to read **bytes**, do not use `CharArrayReader` because bytes and chars are not the same data type.

## 8. From Bytes and Files to Characters: Explicit Charset Required

A UTF-8 file contains data in **bytes**. `Reader.of` does not open files and does not decode. Two common approaches on Java 24 are:

```java
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

// Case 1: file with a path; buffered and UTF-8 decoded.
try (Reader source =
        Files.newBufferedReader(Path.of("config.txt"), StandardCharsets.UTF_8)) {
    // parser(source)
}

// Case 2: already have an InputStream (HTTP body, socket, resource...).
try (InputStream bytes = Files.newInputStream(Path.of("config.txt"));
     Reader source = new InputStreamReader(bytes, StandardCharsets.UTF_8)) {
    // parser(source)
}
```

**These two examples require a real `config.txt` file**; this is an illustrative snippet for API selection, not a program that will succeed if the file does not exist. In the second case, you can wrap it with `BufferedReader` if reading many times or line by line.

The difference between **characters** and **bytes** is very clear in Vietnamese text:

```java
import java.io.ByteArrayInputStream;
import java.io.InputStreamReader;
import java.io.Reader;
import java.nio.charset.StandardCharsets;

String value = "Tiếng Việt";
byte[] utf8 = value.getBytes(StandardCharsets.UTF_8);

try (Reader fromChars = Reader.of(value);
     Reader fromBytes = new InputStreamReader(
             new ByteArrayInputStream(utf8), StandardCharsets.UTF_8)) {
    // Both readers produce equivalent character content,
    // but only fromBytes performs UTF-8 decoding.
}
```

Choose `StandardCharsets.UTF_8` or the charset defined by the protocol/file format. **Do not** use `new String(bytes)` without specifying a charset in data-interchange code and then assume `Reader.of` will fix character corruption.

## 9. Example Pipeline Sharing One Parser Across Memory, Bytes, and File

An architectural benefit of `Reader` is that **the parser does not need to know the origin of the data**. The method below only needs a `Reader` and closes that reader after processing; in-memory sources, byte streams, and files all use the same method.

Create the file `ReaderSources24.java`:

```java
import java.io.BufferedReader;
import java.io.ByteArrayInputStream;
import java.io.CharArrayReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class ReaderSources24 {
    // Ownership contract: this method TAKES ownership to close the passed Reader.
    static long countNonBlankLines(Reader source) throws IOException {
        try (BufferedReader lines = new BufferedReader(source)) {
            long count = 0;
            String line;
            while ((line = lines.readLine()) != null) {
                if (!line.isBlank()) {
                    count++;
                }
            }
            return count;
        }
    }

    public static void main(String[] args) throws IOException {
        StringBuilder built = new StringBuilder("alpha\n\nbeta\n");
        System.out.println("memory=" +
                countNonBlankLines(Reader.of(built)));

        byte[] data = "gamma\n\ndelta\n"
                .getBytes(StandardCharsets.UTF_8);
        System.out.println("bytes=" +
                countNonBlankLines(new InputStreamReader(
                        new ByteArrayInputStream(data),
                        StandardCharsets.UTF_8)));

        char[] chars = "one\n\ntwo\n".toCharArray();
        System.out.println("array=" +
                countNonBlankLines(new CharArrayReader(chars)));

        if (args.length > 0) {
            System.out.println("file=" +
                    countNonBlankLines(Files.newBufferedReader(
                            Path.of(args[0]), StandardCharsets.UTF_8)));
        }
    }
}
```

On Java 24:

```bash
javac --release 24 ReaderSources24.java
java ReaderSources24
```

Output when **no file path is passed**:

```text
memory=2
bytes=2
array=2
```

To test with an actual file, run `java ReaderSources24 /path/to/config.txt` with an existing UTF-8 file. The example does not create or modify files on its own to avoid side effects.

**Clear API design:** `countNonBlankLines` **closes** the reader passed by the caller; that is fine if the public contract states "ownership is transferred to the method." Another API might choose **not to close a caller-owned reader**; in that case the caller must manage `try-with-resources` outside. Do not build a surprising library that sometimes closes and sometimes does not depending on the source type.

**Buffering:** `new BufferedReader(source)` enables line-by-line reading and reduces overhead for file/network sources. For small inputs already in a `String`, adding a buffer may not improve performance. Measure in practice if the read path is on a hot path.

## 10. `Reader` Operations Worth Understanding Well

| API | Meaning | Common Pitfall |
| --- | --- | --- |
| `read()` | Reads one `char` unit; returns `0..65535` or `-1` on EOF | Casting to `char` before checking `-1`, losing the EOF signal |
| `read(char[], off, len)` | Reads up to `len` characters into the array | Assuming a single call always fills the array; must handle the actual count read |
| `mark(int)` / `reset()` | Marks a position and returns to it; supported by `Reader.of` | Calling on any reader type without checking `markSupported()` |
| `skip(n)` | Skips a number of remaining characters | Assuming it always skips exactly `n` without checking the return value |
| `transferTo(Writer)` | Copies **the remaining characters** from the current position to the writer | Assuming the method automatically closes both reader and writer |
| `close()` | Ends the reader's lifecycle | Continuing to read after close, ignoring `IOException` |
| `ready()` | Indicates whether the next read is guaranteed not to block for input | Using `ready()==false` as an EOF signal; that is **incorrect** |
| `BufferedReader.readLine()` | Reads a line, excluding line terminators | Forgetting line endings when exact content must be preserved |

With `Reader.of`, `mark/reset` is especially convenient if a parser needs to **look ahead at a segment and then re-read**. However, in a streaming parser for large data, supporting mark/reset **does not mean** you should read everything into memory or call `reset` with unbounded read-ahead. If you wrap it in a `BufferedReader`, you must also obey the **wrapper's mark/read-ahead contract**.

### 10.1. EOF Differs from the NUL Character

`read()` returns **`int`**, not `char`, because it needs to represent `-1`:

```java
try (Reader source = Reader.of("A")) {
    int first = source.read();  // 65, corresponding to 'A'
    int end = source.read();    // -1, EOF
    System.out.println(first + "," + end);
}
```

A valid `'\u0000'` character has the value **0**, which is **different** from `-1`. Do not use `while ((char) reader.read() != 0)` to read until EOF.

### 10.2. Number of `char`s Does Not Always Equal Perceived Unicode Characters

`CharSequence` is indexed by **UTF-16 code units**. A code point outside the Basic Multilingual Plane, such as certain emoji, is represented by **two `char`s (a surrogate pair)**.

```java
String value = "A😀B";
System.out.println(value.length());  // 4 UTF-16 code units
System.out.println(value.codePointCount(0, value.length())); // 3 code points
```

If you use `Reader.of(value)` and count `read()` calls, the result will be **4 `char` units**, not 3 Unicode code points or 3 grapheme clusters. Unicode parsers need to handle surrogate pairs and normalization/grapheme boundaries appropriately. The `Reader.of` API **does not convert** UTF-16 to UTF-8 bytes and does not segment grapheme clusters.

## 11. Concurrency, Data Mutability, and Lifecycle

### 11.1. Do Not Share a `Reader.of` Instance Across Requests

A `Reader` holds **read-cursor state**. Allowing two requests to call `read`/`reset` on the same reader without synchronization can interleave reads, corrupt results, or scramble marks. The `Reader.of` Javadoc explicitly states it is **not thread-safe**.

**Typical choice:** one request → one `Reader.of(immutableText)` → one parser. If multiple consumers need to read the same immutable `String`, **create a separate reader for each consumer**:

```java
String text = "stable input";
try (Reader first = Reader.of(text);
     Reader second = Reader.of(text)) {
    // first and second have separate read state;
    // do not share the same Reader.
}
```

**Especially with virtual threads:** a thread being a virtual thread does not make `Reader.of` thread-safe. Avoid holding a reader as a singleton in dependency injection and reusing it across thousands of requests.

### 11.2. `StringBuffer` Has Synchronized Methods, Yet the Source Is Still Mutable

Even though `StringBuffer` methods are internally synchronized, **modifying its value or length while `Reader.of` is open** still falls outside the contract guaranteed by the Javadoc. The presence of a lock in the source **does not turn a `Reader.of` result into a consistent snapshot**. Take a `buffer.toString()` snapshot if the data is still being modified by another thread; capturing that snapshot requires proper synchronization with the writer so the result reflects a completed state.

### 11.3. An In-Memory Reader Must Not Be Held Indefinitely

`Reader.of(cs)` accepts `cs` and uses it throughout the reader's lifecycle; therefore the reader can keep a large `StringBuilder`/`CharBuffer` or backing storage alive in memory. Do not keep a reader longer than parsing takes, do not cache every used reader, and do not log entire sensitive contents just for debugging.

`Reader.of` also imposes no input length limit. If a parser processes user-supplied data, **enforce length/byte limits, line counts, nesting depth, and processing time limits** at the protocol/parser layer. Data in `CharSequence` form can still cause DoS if it is too large or processed unboundedly by a parser.

## 12. Choosing APIs in Java 24, Java 25, and Current JDKs

| Need | Use in Java 24 | Available in JDK 25–27 |
| --- | --- | --- |
| Create a reader from a `CharSequence` | **`Reader.of(cs)`** | **Unchanged**, still the standard choice |
| Read all remaining content as `String` | `StringWriter out = new StringWriter(); reader.transferTo(out); out.toString();` | `reader.readAllAsString()` (**since Java 25**) |
| Read all lines as `List<String>` | `new BufferedReader(reader).lines().toList()`, minding reader management and exception streaming | `reader.readAllLines()` (**since Java 25**, returns an unmodifiable list) |
| Read line by line without holding everything | `new BufferedReader(reader).readLine()` in a loop | **Still recommended** for large inputs |
| Read a file as lines/chars | `Files.newBufferedReader(path, UTF_8)` | **Unchanged** |
| Data is `byte[]` | `new InputStreamReader(new ByteArrayInputStream(bytes), UTF_8)` | **Unchanged** |

**Important update per `SPECIAL_NOTE`:** The Java 24 APIs in the table **still apply**. You should not present `Reader.readAllAsString` and `readAllLines` as APIs already present in Java 24, nor do you need to keep the `transferTo` workaround if your project has standardized on JDK 25+ and genuinely wants to read small inputs completely. However, reading all content into memory **is unsuitable for large or untrusted-size sources**, even though the newer APIs have shorter syntax.

Example on **JDK 25+**:

```java
try (Reader reader = Reader.of("red\ngreen\n")) {
    System.out.println(reader.readAllLines()); // [red, green]
}

try (Reader reader = Reader.of("Hello")) {
    System.out.println(reader.readAllAsString()); // Hello
}
```

**Do not** compile the snippet above with `javac --release 24`, because `Reader.readAllLines` and `readAllAsString` were added **after Java 24**. The Java 24 code in earlier sections does not need these APIs.

## 13. Performance: What Should Be Benchmarked?

The goal of `Reader.of` is not to optimize every character stream, but to **provide a direct path from `CharSequence` to `Reader`**. The Oracle JDK 24 release notes note the potential to avoid two costs of `StringReader` in some situations: **converting `StringBuilder` to `String`** and the **synchronization** overhead of the older reader class.

A meaningful benchmark should distinguish:

1. **Source is `String`:** `Reader.of(str)` vs `new StringReader(str)` — no `StringBuilder.toString()` conversion on either side.
2. **Source is `StringBuilder`:** `Reader.of(builder)` vs `new StringReader(builder.toString())` — clearly measures the **`String` snapshot cost** and mutable data ownership.
3. **Source is `CharBuffer`:** compare direct view usage against `buffer.toString()`; note that a view has `position/limit`, whereas a snapshot keeps contents stable.
4. **Input size:** many very small strings, long strings, complex parsers; a microbenchmark of the factory alone may not predict total parser time.
5. **Concurrency:** each request uses its own reader; **do not benchmark sharing one reader across multiple threads** if that pattern is unsupported by the API.

Measure with **JMH** or a tool with warmup, controlling JVM/GC, measuring **throughput, allocation bytes/op, and p95 if appropriate**, and verify that the read results are actually identical. Do not insist that `Reader.of` is always faster by a fixed percentage; the benefit may be small or completely overshadowed by the parser/network.

**A legitimate trade-off:** If data might be modified after being passed to an async parser, calling `toString()` to take a snapshot has a cost but buys **correctness**. Do not remove the snapshot just to reduce allocations in violation of the `Reader.of` contract.

## 14. Common Troubleshooting Table

| Symptom | Common Cause | How to Fix |
| --- | --- | --- |
| `cannot find symbol: Reader.of` | Compiling with `--release 21` or a JDK before 24 | Use JDK/toolchain 24+ or `StringReader` when compatibility must be preserved |
| `Reader.of(null)` throws `NullPointerException` | The factory does not accept `null` | Validate input; clearly distinguish "missing" vs "empty" |
| Reading from `StringBuilder` loses or adds strange characters | `CharSequence` was mutated while the reader was open | Do not mutate, or take a `String` snapshot beforehand |
| `Reader.of(CharBuffer)` reads an unexpected slice | `CharBuffer.position/limit` differs from expectation | Check the view before opening; do not mutate it while reading |
| Two threads read the same reader and get interleaved results | The returned reader is not thread-safe | Create separate readers or synchronize properly |
| `IOException: Stream closed` | `read` was called after `close` | Manage ownership/`try-with-resources` |
| Reading into a zero-length array returns `0` and hangs the loop | Confusing `0` with EOF; `-1` is EOF | Use a positive-sized buffer and check the return value |
| `transferTo` copies only the tail | Part of the reader was already read | Call `reset` when valid per contract, or create a new reader |
| UTF-8 file turns into garbled characters | Bytes were decoded with the wrong charset | `Files.newBufferedReader(path, UTF_8)` or `InputStreamReader(stream, UTF_8)` |
| `Reader.of(byte[])` does not compile | `byte[]` does **not** implement `CharSequence` | Use `ByteArrayInputStream` + `InputStreamReader` with a charset |
| `readAllAsString()` or `readAllLines()` does not compile on Java 24 | **Those APIs were added in JDK 25** | On Java 24 use `transferTo(StringWriter)` or `BufferedReader.readLine` |
| `read()` returns two units for an emoji | The reader reads UTF-16 code units | Combine surrogate pairs or use code-point-aware processing |
| Parser uses `ready()==false` to stop | `ready` is not an EOF indicator | Read until `read()==-1` |
| Large data causes OOM when using `readAllAsString` | Reading an unbounded source completely into memory | Stream, set size limits and parser limits |
| Switching `StringReader` to `Reader.of` yields no performance gain | The bottleneck is in the parser/GC/IO or the source was already a `String` | Benchmark the actual workload; do not change code just because an API is newer |

## 15. Decision Checklist Before Production Use

1. **Verify JDK:** `Reader.of` is available since **JDK 24**, stable through JDK 27, no preview needed.
2. **Classify the source:** `CharSequence` → `Reader.of`; `char[]` → `CharArrayReader`; file → `Files.newBufferedReader`; bytes → `InputStreamReader` with charset.
3. **Keep mutable sources stable:** do not modify `StringBuilder/StringBuffer/CharBuffer` while the reader is open; snapshot to `String` if the producer keeps writing.
4. **Do not share readers unsafely:** each consumer/thread gets its own reader; understand the lifecycle when running virtual threads.
5. **Control ownership:** who creates, who closes; use `try-with-resources` or an explicit contract in the parser.
6. **Understand the contracts:** `mark/reset` is supported, `-1` is EOF, `transferTo` reads from the current position; do not use `ready()` as EOF.
7. **Understand Unicode:** `read()` returns a **UTF-16 code unit**, not necessarily a full Unicode code point or grapheme cluster.
8. **Do not omit charset:** `Reader.of` does not convert from bytes; explicitly choose UTF-8 or the protocol's charset.
9. **Distinguish APIs by version:** `readAllAsString/readAllLines` are from **Java 25**, do not use them in examples requiring `--release 24`.
10. **Protect resources:** limit input size when coming from users, avoid holding readers/references to large buffers too long.
11. **Choose by need rather than "newest":** `StringReader` has not been removed and remains suitable when the source is already a `String` or targeting older JDKs.
12. **Benchmark before changing hot paths:** compare allocation/throughput of the actual workload; do not assume `Reader.of` always wins.

## 16. Official Documentation and Updated References

1. [Oracle Java 24 — `java.io.Reader` Javadoc](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/io/Reader.html): `of(CharSequence)` since Java 24, `mark/reset`, null input, concurrent and mutable sequence warnings.
2. [Oracle JDK 24 Consolidated Release Notes — New Reader.of(CharSequence) Method, JDK-8341566](https://www.oracle.com/java/technologies/javase/24all-relnotes.html): adds the factory method and notes performance compared to `StringReader` in some cases.
3. [Oracle Java 27 — `Reader` Javadoc](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/Reader.html): verifies `Reader.of` remains applicable, `readAllAsString/readAllLines` have `Since: 25`.
4. [Oracle Java 24 — `StringReader` Javadoc](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/io/StringReader.html): `StringReader` continues to be supported and includes a note about `Reader.of`.
5. [Oracle Java 24 — `CharArrayReader` Javadoc](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/io/CharArrayReader.html): reads `char[]` arrays, constructor with offset/length, does not copy the buffer.
6. [Oracle Java 24 — `CharBuffer` Javadoc](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/nio/CharBuffer.html): `CharSequence` view computed from `position/limit`, distinct from a `String` snapshot.
7. [Oracle Java 24 — `InputStreamReader` Javadoc](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/io/InputStreamReader.html): decodes bytes into characters with a specified charset.
8. [Oracle Java 24 — `Files.newBufferedReader`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/nio/file/Files.html): reads a file using `BufferedReader` and a charset, defaulting to UTF-8 when no charset is specified.
9. [Oracle Java 24 — `BufferedReader` Javadoc](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/io/BufferedReader.html): line-by-line reading, mark/reset/read-ahead, and buffer sizing.
10. [Oracle Java 24 — `CharSequence` Javadoc](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/CharSequence.html): `char`/UTF-16 sequence semantics and implementations.
