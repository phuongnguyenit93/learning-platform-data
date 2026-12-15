# Reader.nullReader and Writer.nullWriter (Java 11+)

## 1. Context: Empty Character Sources and Non-Storing Character Sinks

When building a text-processing pipeline, an application sometimes needs to pass a `Reader` object even when there is no data to read, or a `Writer` object when the output intentionally does not need to be saved. Starting in **Java 11**, Java SE directly provides two static factory methods:

```java
Reader.nullReader()
Writer.nullWriter()
```

They live in package `java.io` and remain appropriate APIs in modern Java:

- **`Reader.nullReader()`** returns a `Reader` **containing no characters**. Every valid read while open encounters *end of stream* (EOF) immediately.
- **`Writer.nullWriter()`** returns a `Writer` **that discards all written characters**. While open, valid write, append, and flush calls retain no content.
- Although their names contain the word `null`, both **return a real object, distinct from a `null` reference**. They can be passed to APIs expecting `Reader`/`Writer` and have a `close()` lifecycle.

Important note regarding the **byte stream** context: `Reader`/`Writer` operate on **characters** (UTF-16 `char` values), whereas `InputStream`/`OutputStream` operate on **bytes**. Java 11 also provides `InputStream.nullInputStream()` and `OutputStream.nullOutputStream()` for byte streams. Do not interchange the two families when API parameter types differ.

Lesson goal: accurately understand the EOF and discarded-output contracts, pick appropriate use cases, manage stream closing, and run an illustrative program with deterministic output.

## 2. `Reader.nullReader()`: An Always-Exhausted Character Source

Method signature:

```java
public static Reader nullReader()
```

The returned object is in the **open** state. It behaves as a source that has no characters from the very beginning—not a source returning `'\0'`, the string `"null"`, or a Java `null` object.

### 2.1. Return Values of Read Operations

| Method when Reader is open | Result or meaning |
| --- | --- |
| `read()` | Returns `-1`: at EOF, no character to read. |
| `read(char[] buffer)` with buffer length > 0 | Returns `-1`: no characters read due to EOF. |
| `read(buffer, off, len)` with valid `len > 0` | Returns `-1`. |
| `read(buffer, off, 0)` with valid arguments | Returns `0` because **0** characters were requested. |
| `read(CharBuffer)` with remaining space | Signals EOF, typically returning `-1`. |
| `ready()` | Returns `false`. |
| `skip(n)` with `n >= 0` | Returns `0`: no characters to skip. |
| `transferTo(Writer)` | Returns `0L`: no characters transferred. |
| `markSupported()` | Returns `false`. |

This is the behavior of the **specialized reader** created by `nullReader()`. Never generalize that `ready() == false` on any `Reader` equals EOF; on other readers, `ready()` only tells whether the next read is guaranteed not to wait for data.

To distinguish EOF from a valid character when reading one character at a time:

```java
try (Reader source = Reader.nullReader()) {
    int value = source.read();
    if (value == -1) {
        System.out.println("No characters");
    }
}
```

This is an illustrative snippet requiring `import java.io.Reader` and placed inside a method declaring/handling `IOException`. `read()` returns `int` so it can represent both valid character values and the special `-1` EOF marker.

### 2.2. EOF Does Not Mean Java Returns `null`

Two common misunderstandings:

```java
Reader source = Reader.nullReader(); // source != null
int code = source.read();             // code == -1, NOT 0 or null
```

The variable `source` is non-`null`. This avoids null checks when an API expects an open/closeable object adhering to the `Reader` contract. However, if business logic **requires input data**, silently substituting a missing source with `nullReader` can mask errors; report an explicit error instead.

### 2.3. `mark` and `reset` Are Unsupported

`Reader.nullReader()` reports `markSupported() == false`. Calling `mark(int)` or `reset()` throws `IOException`; you cannot mark a position or rewind because this source contains no data. Do not pick `nullReader` for code that requires `mark/reset` support.

## 3. `Writer.nullWriter()`: Writing Characters and Intentionally Discarding Data

Signature:

```java
public static Writer nullWriter()
```

The returned `Writer` is in the **open** state. Valid operations such as `write(...)`, `append(...)`, and `flush()` **do not write content to any file, buffer, or device**:

```java
try (Writer sink = Writer.nullWriter()) {
    sink.write("Xin chào");
    sink.write(new char[] {'A', 'B'}, 0, 2);
    sink.append('!').append(" OK");
    sink.flush();
}
```

This is a valid `Writer` object for a pipeline needing a write destination whose result is **intentionally discarded**. `flush()` cannot push data outward because no data is stored.

Do not confuse it with:
- `StringWriter`: writes characters into memory so `toString()` can retrieve the text later.
- `BufferedWriter`: buffers and forwards characters to another writer.
- `FileWriter` or `Files.newBufferedWriter`: writes to a real file.
- `PrintWriter`: a wrapper providing `print/println/format` methods over another writer/stream; error-handling behavior differs from basic `Writer`.

`nullWriter()` provides no `toString()` to retrieve written content. When you need to inspect output text in tests, `StringWriter` is usually the right choice.

### 3.1. Where to Use It

- **An optional output branch:** the application has an interface expecting a `Writer`, yet the user opted to disable the export channel.
- **Benchmarking part of a pipeline:** runs character-generation logic while omitting file or output-buffer storage cost; benchmark results are meaningful only when you know which part is measured.
- **Simple control-flow and exception-handling tests:** code receives a valid writer and calls `write` without creating files.
- **Adapting code taking `Reader`/`Writer`:** avoids `null` when you intentionally want empty input or discarded output.

A practical warning: **writing successfully to `Writer.nullWriter()` does not prove content was saved**. Never use it for mandatory persisted data such as audit logs, business results, recovery data, or user-exported documents. If a required channel is missing, handle the error rather than silently discarding data.

## 4. Lifecycle: Open, `close()`, and `try-with-resources`

Both factories create objects in the **open** state. They implement `Closeable`/`AutoCloseable` via `Reader` and `Writer`, so they work with `try-with-resources`:

```java
try (Reader input = Reader.nullReader();
     Writer output = Writer.nullWriter()) {
    // Both objects are valid inside the try block.
}
```

Upon exiting the `try` block, Java automatically calls `close()` in reverse order. Calling `close()` a second or multiple times has no extra effect (*idempotent close*).

Once a `nullReader` is closed, calls like `read()`, `ready()`, `skip()`, and `transferTo()` throw `IOException`. Once `nullWriter` is closed, write methods, `append`, and `flush()` throw `IOException`. **Do not assume "no real data" means open/closed state does not matter.**

```java
Reader source = Reader.nullReader();
source.close();
// source.read(); // IOException: source is closed.

Writer sink = Writer.nullWriter();
sink.close();
// sink.write("x"); // IOException: sink is closed.
```

The two comments illustrate **calls that compile yet fail at runtime** if uncommented with exception handling/declaration. That is not a Java syntax error. For single-use code, `try-with-resources` is readable and prevents forgetting to close streams.

## 5. Runnable Java 11+ Example: Empty Read, Discard Write, Copy

Create the file **`NullCharacterStreamsDemo.java`**:

```java
import java.io.IOException;
import java.io.Reader;
import java.io.StringReader;
import java.io.StringWriter;
import java.io.Writer;

public class NullCharacterStreamsDemo {
    private static long copy(Reader source, Writer destination)
            throws IOException {
        char[] buf = new char[256];
        long total = 0;
        int n;
        while ((n = source.read(buf)) != -1) {
            destination.write(buf, 0, n);
            total += n;
        }
        destination.flush();
        return total;
    }

    public static void main(String[] args) throws IOException {
        try (Reader empty = Reader.nullReader()) {
            char[] four = new char[4];
            System.out.println("single=" + empty.read());
            System.out.println("array=" + empty.read(four, 0, four.length));
            System.out.println("zeroLength=" + empty.read(four, 0, 0));
            System.out.println("ready=" + empty.ready());
            System.out.println("skip=" + empty.skip(10));
            System.out.println("markSupported=" + empty.markSupported());
            try (StringWriter capture = new StringWriter()) {
                System.out.println("emptyTransfer=" + empty.transferTo(capture));
                System.out.println("capturedLength=" + capture.toString().length());
            }
        }

        try (Writer sink = Writer.nullWriter()) {
            sink.write("Java");
            sink.write(new char[] {'1', '1'}, 0, 2);
            sink.append('!').append(" OK");
            sink.flush();
            System.out.println("discardWrite=ok");
        }

        try (Reader source = new StringReader("Hi!\n");
             Writer sink = Writer.nullWriter()) {
            System.out.println("discardCount=" + copy(source, sink));
        }

        try (Reader source = Reader.nullReader();
             StringWriter output = new StringWriter()) {
            System.out.println("emptyCopy=" + copy(source, output));
            System.out.println("emptyOutput=" + output.toString().length());
        }

        Reader closedReader = Reader.nullReader();
        closedReader.close();
        closedReader.close();
        try {
            closedReader.read();
        } catch (IOException ex) {
            System.out.println("readerAfterClose=" + ex.getClass().getSimpleName());
        }

        Writer closedWriter = Writer.nullWriter();
        closedWriter.close();
        closedWriter.close();
        try {
            closedWriter.write('x');
        } catch (IOException ex) {
            System.out.println("writerAfterClose=" + ex.getClass().getSimpleName());
        }
        try {
            closedWriter.flush();
        } catch (IOException ex) {
            System.out.println("flushAfterClose=" + ex.getClass().getSimpleName());
        }
    }
}
```

Compile with a compiler supporting Java 11; the filename must match the `public class` name:

```bash
javac -encoding UTF-8 --release 11 NullCharacterStreamsDemo.java
java NullCharacterStreamsDemo
```

**Output verified on JDK 24 with `javac --release 11`:**

```text
single=-1
array=-1
zeroLength=0
ready=false
skip=0
markSupported=false
emptyTransfer=0
capturedLength=0
discardWrite=ok
discardCount=4
emptyCopy=0
emptyOutput=0
readerAfterClose=IOException
writerAfterClose=IOException
flushAfterClose=IOException
```

Explanation of output in order:

1. `single=-1` and `array=-1` confirm the source is immediately at EOF. `zeroLength=0` is a **call requesting 0 elements**, not a contradiction of EOF. Read loops should check `-1` and process data only when actual characters are read.
2. `ready=false`, `skip=0`, `markSupported=false` are properties of this empty reader. `transferTo` moves zero characters so `emptyTransfer=0`, `capturedLength=0`.
3. `discardWrite=ok` only confirms the calls on the open writer executed; **no output was stored**.
4. In `copy`, the string `"Hi!\n"` has **4 `char` units**: `H`, `i`, `!`, and newline `\n`. `discardCount=4` is the number of characters the pipeline passed to the sink; it does not mean the writer saved 4 characters.
5. When the source is `Reader.nullReader()`, `copy` stops immediately on EOF: `emptyCopy=0`, `emptyOutput=0`.
6. After `close()`, both reading and writing/flushing throw `IOException`. Calling `close()` multiple times does not change the result.

The `copy` method is a simple general example: read into `char[]` chunks, write the exact number of characters actually read, accumulate, and flush. In real projects, to simply copy character content, Java already offers `Reader.transferTo(Writer)`, also available since Java 10; with `nullReader`, it returns `0`. `transferTo` **does not close** source or destination, so the caller manages their lifecycles.

## 6. Using in APIs That Accept `Reader`/`Writer`

Suppose there is a text-analysis function accepting a `Reader`:

```java
static long countCharacters(Reader in) throws IOException {
    long count = 0;
    char[] buffer = new char[1024];
    int n;
    while ((n = in.read(buffer)) != -1) {
        count += n;
    }
    return count;
}
```

When **business logic explicitly defines "no content" as valid input**, the caller can use:

```java
try (Reader in = Reader.nullReader()) {
    System.out.println(countCharacters(in)); // 0
}
```

Both are **illustrative snippets inside a class**, needing `import java.io.Reader` and `java.io.IOException`. The function counts **UTF-16 code units** read, not Unicode code points or displayed characters. For counting code points or grapheme clusters, process at the appropriate abstraction level.

For optional output:

```java
static void writeReport(Writer out) throws IOException {
    out.write("report: ready\n");
    out.flush();
}

// Only when business requirements explicitly specify "discard output".
try (Writer out = Writer.nullWriter()) {
    writeReport(out);
}
```

These snippets are also **illustrative code** inside a class and not a standalone complete program. A `Writer.nullWriter()` does not help verify that output content is right. When you need to check text in unit tests, switch to:

```java
try (StringWriter output = new StringWriter()) {
    writeReport(output);
    System.out.println(output.toString()); // report: ready
}
```

Depending on the scenario, you can also use `new StringReader("content")` to simulate character-bearing input instead of an EOF source.

## 7. Comparison with Byte Streams and Related Classes

Because this lesson sits in the byte-stream context, distinguish the **unit of processing** when picking a sink/source:

| API | Data unit | Behavior | Available since |
| --- | --- | --- | --- |
| `Reader.nullReader()` | Character (`char`) | Immediate EOF. | Java 11 |
| `Writer.nullWriter()` | Character (`char`) | Discards every character written. | Java 11 |
| `InputStream.nullInputStream()` | Byte | Immediate EOF for byte streams. | Java 11 |
| `OutputStream.nullOutputStream()` | Byte | Discards every byte written. | Java 11 |
| `StringReader(String)` | Character (`char`) | Reads from the supplied string content. | Current Java API |
| `StringWriter` | Character (`char`) | Accumulates output in memory for later inspection. | Current Java API |

Java example when the API requires byte streams:

```java
import java.io.InputStream;
import java.io.OutputStream;

try (InputStream in = InputStream.nullInputStream();
     OutputStream out = OutputStream.nullOutputStream()) {
    System.out.println(in.read()); // -1
    out.write(65);                  // Discards byte 65
}
```

This is an **illustrative snippet** and must be placed inside a method handling `IOException`. Never pass a `Reader` where an `InputStream` is expected; the compiler will report a type mismatch. When actually converting bytes to characters or vice versa, choose bridge classes like `InputStreamReader`/`OutputStreamWriter` with an **explicit charset** (commonly `StandardCharsets.UTF_8`). Neither null factory encodes or decodes text itself.

In particular, a Unicode character outside the BMP may be represented by **two UTF-16 `char`s**, while in UTF-8 it may take multiple bytes. The character count `copy` returns is neither bytes on disk nor *user-perceived characters*. `Reader`/`Writer` remain inherently **character streams**.

## 8. Limitations and Safe Usage Conditions

### 8.1. Do Not Infer Data Was Saved

`sink.write("abc")` finishing without error does not mean `"abc"` was written to a file or buffer. `Writer.nullWriter` is an **intentional data-discarding sink**. If an API returns "report exported successfully" after using a null writer when the business needs a real file, that is a business-design bug, not a Java bug.

Similarly, `Reader.nullReader` represents an **empty input stream**, not a way to read a missing file while preserving business semantics. If a file must exist, use real I/O and handle failure to open.

### 8.2. Processing Costs Before Writing Still Occur

Even though the sink drops data, expressions preparing the content may still be evaluated:

```java
String expensive = buildText(); // Builds data before calling writer
sink.write(expensive);          // Sink discards content, yet buildText still ran
```

This is **illustrative code** with application-provided `buildText` and `sink`. Do not treat `nullWriter` as a switch disabling all CPU work, formatting, database queries, or logging. To skip generating data when output is disabled, put conditional logic in the calling layer.

### 8.3. Do Not Use Streams After Closing

When sharing a `Reader`/`Writer` across classes, define **who owns closing responsibility**. If a function receives a caller-created writer and closes it itself, the caller may hit `IOException` when continuing to write. Stream-closing rules apply to null streams as well, since they maintain open/closed state per contract.

### 8.4. Do Not Assume Singletons or Buffers

Each factory is documented to return a new stream. Do not use `==` to mean "two empty sources are the same", do not look for written data via `getBuffer()`/`toString()`, and do not rely on internal details, concrete class names, or the `lock` object returned. Rely solely on the API contract.

### 8.5. Do Not Confuse `Reader.nullReader()` with `StringReader("")`

Both can yield EOF when reading an empty source, yet their intent and supporting APIs differ:
- `Reader.nullReader()` explicitly expresses **no input** and does not support `mark/reset`.
- `new StringReader("")` is a reader over an empty string, with its own behaviors (for instance, `mark/reset` is supported).
- Use `StringReader("sample")` when you need **specific test data**; use `Reader.nullReader()` when you want **contractually empty input**.

## 9. Common Errors and Fixes

| Error | Why it is wrong | Right usage |
| --- | --- | --- |
| `Reader in = null; in.read();` | Calling a method on `null` reference causes `NullPointerException`. | If an empty source is valid, use `Reader.nullReader()`. |
| Expecting `nullReader.read()` to return `0` for single-char read | `read()` uses `-1` for EOF. | Check `-1`; only 0-char read requests can return `0`. |
| Using `ready()==false` as EOF rule for all readers | `ready` is not a general EOF check. | Rely on `read()==-1` or read count `-1`. |
| Calling `mark/reset` on `nullReader` | This reader does not support marking. | Check `markSupported` or pick a reader that supports it. |
| Assuming `nullWriter.write(...)` saves content | It intentionally drops characters. | Use `StringWriter` to inspect output, or a real writer to persist. |
| Calling `flush` or `write` after `close` | Null writer still tracks closed state. | Use writer only while open, preferring `try-with-resources`. |
| Using `nullWriter` when file output is mandatory | Silently loses business data. | Use a real writer and handle I/O errors properly. |
| Passing `Reader` instead of `InputStream` | Different types and data units. | Pick the right API family or byte/char bridge with a charset. |
| Using `char` count as byte or Unicode code point count | `char` is a UTF-16 code unit. | Identify the quantity to count before choosing an algorithm. |
| Thinking discarding output skips all work before `write` | Data preparation still executes. | Guard the data-generation layer when avoiding that work. |

## 10. Self-Assessment Exercises

**Question 1.** Does the snippet below throw `NullPointerException`?

```java
Reader r = Reader.nullReader();
System.out.println(r.read());
```

**Answer:** No, if placed in a context with imports and `IOException` handling. `r` is a valid object. `read()` returns `-1`.

**Question 2.** Given open `Writer w = Writer.nullWriter();`, does calling `w.write("Hello"); w.flush();` create a file `Hello` or an in-memory buffer?

**Answer:** No. The characters are discarded. To save strings for testing, use `StringWriter`; to create a file, use a file writer or `Files`.

**Question 3.** Why can `Reader.nullReader().read(new char[10], 0, 0)` return `0` while a positive-length buffer read returns `-1`?

**Answer:** The first requests reading exactly **0** characters, so it succeeds without reading. The second tries to read data and immediately hits EOF.

**Question 4.** What does `Reader.nullReader().transferTo(Writer.nullWriter())` return when both streams are open?

**Answer:** `0L`, because the source has no characters to transfer. In real code, manage closing both streams according to ownership.

**Question 5.** Can `Writer.nullWriter()` be used as a pipeline output channel when the user chooses "do not export file"?

**Answer:** Yes, **if discarding output is an intentionally accepted and explicitly modeled business state**. If output is mandatory or involves critical persistence, never silently replace a real writer with a null writer.

**Question 6.** To discard 100 bytes when writing binary data, use `Writer.nullWriter()` or `OutputStream.nullOutputStream()`?

**Answer:** `OutputStream.nullOutputStream()` because it is a byte stream. `Writer.nullWriter()` is for characters; different data unit.

**Question 7.** After `Reader r = Reader.nullReader(); r.close();`, does calling `r.read()` still return `-1`?

**Answer:** No. Once closed, `read()` throws `IOException`. EOF is the result while the reader is **still open**.

## 11. Takeaways and Standard References

- The two factories `Reader.nullReader()` and `Writer.nullWriter()` were added in **Java 11** and remain usable in modern Java.
- `nullReader`: valid empty character source; while open, reads hit EOF, `read() == -1`; `markSupported() == false`.
- `nullWriter`: valid character write destination that **retains no data**; write/append/flush while open produce no output.
- Both track open/closed state: `close()` can be called repeatedly; using after closing causes `IOException` on I/O operations.
- `Reader`/`Writer` handle **UTF-16 characters**; `InputStream`/`OutputStream` handle **bytes**. Pick the API family matching the data type.
- Use them when empty input or discarded output is **intentional**. When verifying content, choose `StringReader`/`StringWriter` or an appropriate real stream.

Official API documentation:
- [Java SE 11 — Reader.nullReader()](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/io/Reader.html#nullReader()).
- [Java SE 11 — Writer.nullWriter()](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/io/Writer.html#nullWriter()).
- [Java SE 11 — InputStream.nullInputStream()](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/io/InputStream.html#nullInputStream()).
- [Java SE 11 — OutputStream.nullOutputStream()](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/io/OutputStream.html#nullOutputStream()).
- [Java SE 11 — Reader.transferTo(Writer)](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/io/Reader.html#transferTo(java.io.Writer)).
