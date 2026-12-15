# Java 10 – Reader.transferTo: Choosing Direct Transfer vs. Partial Transformation Processing

> **Scope:** Java 10 → **Reader.transferTo** → **Choosing direct transfer vs. partial transformation processing**. This content uses only rules and APIs still suitable on Java 17+ and modern JDKs. `Reader.transferTo(Writer)` was introduced in **Java 10**; `InputStream.transferTo(OutputStream)` appeared in Java 9. Examples run with `javac --release 17`.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the exact contract of `Reader.transferTo(Writer)`: read **remaining characters** from `Reader`, write in order to `Writer`, return `long` transferred character count, and bring Reader to EOF on success.
2. Choose **direct transfer** when merely copying a character stream without needing to interpret or change content.
3. Choose **line-by-line**, **`char[]` chunk-by-chunk**, or stateful parser processing when filtering, normalizing, limiting, redacting data, or changing representation is needed.
4. Distinguish `Reader`/`Writer` (character data) from `InputStream`/`OutputStream` (byte data) so neither is misused when a binary copy is needed.
5. Understand why `transferTo` returns the count of **UTF-16 `char` units**, not necessarily equal to Unicode code points or bytes on disk.
6. Manage charsets, line endings, memory, flush/close, EOF, IOException, timeouts, and partial output responsibly.
7. Identify chunk-transformation pitfalls: tokens spanning buffer boundaries, surrogate pairs, combining characters, case-insensitive handling, and newlines.
8. Run a Java 17+ program comparing direct transfer, line-by-line processing, and chunked ASCII ROT13, with verifiable stdout.

**Principle:** `transferTo` fits when **preserving `char`s and read order intact**. When output requires a **transformation policy**, choose a meaningful processing unit (line, record, Unicode character, or stateful chunk) and control the read/write loop yourself. You can pair `transferTo` with a **decorating Writer containing transformation logic**, yet in that case **transformation lives in the Writer**, not in `transferTo` itself.

## 2. Contract of `Reader.transferTo(Writer)` Since Java 10

Method on `java.io.Reader`:

~~~java
public long transferTo(Writer out) throws IOException
~~~

Commitments to remember:

- **Reads all remaining characters** from Reader and writes them to Writer **in the order read**.
- Upon normal completion, Reader is at **end of stream** (EOF); subsequent `read()` calls normally return `-1`.
- Returns a `long` value indicating **number of characters transferred**. Do not assume it is the UTF-8 byte count.
- **Does not auto-close** Reader or Writer. Caller must still manage resources.
- Writer must be non-`null`; if `out == null`, throws `NullPointerException`.
- May throw `IOException` during reading or writing.
- Process may **wait indefinitely** on read/write if source or destination is unready; this is not a timeout mechanism or cancellation/truncation protocol.
- If I/O fails mid-way, some characters may have been read or written; there is no guarantee Reader reached EOF or output remains consistent. Documentation recommends closing both streams promptly after failure.

### 2.1. Nature of `transferTo`: transferring character content

~~~java
import java.io.StringReader;
import java.io.StringWriter;

class DirectExample {
    static void run() throws java.io.IOException {
        var source = new StringReader("Java 10\nReader.transferTo");
        var target = new StringWriter();

        long count = source.transferTo(target);

        System.out.println(count);             // 25
        System.out.println(target.toString()); // two lines of verbatim content
    }
}
~~~

This is an **illustrative snippet inside a class**, not a standalone file with `main`. In the complete section below there is a compiled program with full verified stdout.

`transferTo` does not require data to already sit in memory. Reader may read files, sockets, decoders, or other data sources; Writer may write files, buffers, log sinks, or other character streams. However, **blocking characteristics and I/O errors** depend on the actual two objects.

### 2.2. `transferTo` does not restart from the beginning of Reader

~~~java
var reader = new java.io.StringReader("ABCDE");
reader.read();  // consume 'A'
var writer = new java.io.StringWriter();

long transferred = reader.transferTo(writer);
System.out.println(transferred);        // 4
System.out.println(writer.toString());  // BCDE
~~~

Only the **remaining portion** is transferred. If Reader is already at EOF, `transferTo` succeeds transferring `0` characters; if Reader was already closed, read behavior follows the specific Reader class's contract and may throw `IOException`.

Do not reuse a Reader transferred to end of stream expecting all content to be there again. Some Readers support `mark/reset`, yet not all do; to re-read, usually open a fresh source.

## 3. Decision Table: Verbatim Transfer vs. Partial Processing

| Goal | Use | Why |
| --- | --- | --- |
| Copy all **text** from Reader to Writer, keeping `char` order | `reader.transferTo(writer)` | Concise, no manual loop needed |
| Transfer text between two files with explicit UTF-8 | `Files.newBufferedReader` + `Files.newBufferedWriter` + `transferTo` | Explicitly defines decoding/encoding and resource management |
| Copy **binary or byte-exact** file | `Files.copy` or byte streams | Reader/Writer perform text decoding/encoding |
| Remove blank lines, trim, change case per **line** | `BufferedReader.readLine()` + `Writer` | Need to inspect and decide per line |
| Replace/count every N chars, filter ASCII chars | `Reader.read(char[])` + `Writer.write(...)` | Chunk-level control, avoids holding whole file in memory |
| Need to stop after N chars or N records | **Bounded** read loop | `transferTo` reads to EOF by default |
| Process only valid records, drop invalid records | Per-record parser/reader, separate validation | Cannot be done with verbatim copy |
| Want to transfer and transform while still calling `transferTo` | Transforming Writer decorator/FilterWriter | Delegate transformation responsibility to Writer |
| Continuous network transfer / source without EOF | Framed protocol, cancellation/timeouts | `transferTo` may wait forever |
| Complex Unicode transform, tokens spanning chunks | Stateful parser/processor or dedicated library | Transforming isolated `char`s breaks easily |
| Need to edit many characters across whole small file | `readAll`/`readString` when truly fitting memory limits | Easy to write, yet avoid on unbounded/large inputs |

**No option is "fastest in every case."** Each option optimizes for a different **output contract**. Always decide beforehand: must the result match input down to the `char` level, down to the **byte** level, or may content be modified?

## 4. When to Use Direct Transfer

### 4.1. Only transferring characters from source to destination

~~~java
try (var reader = new java.io.StringReader("hello\nworld");
     var writer = new java.io.StringWriter()) {
    long chars = reader.transferTo(writer);
    System.out.println(chars);              // 11
    System.out.println(writer.toString());  // hello and world on two lines
}
~~~

Direct transfer is a good choice when:

- Not filtering or normalizing content.
- No need to inspect/limit record counts while reading.
- Only needing a count of transferred characters.
- Data is confirmed **text**, not a binary file.
- Caller already controls Reader/Writer lifecycle and error handling.

### 4.2. Reading and writing text files with an explicit charset

~~~java
import java.io.Reader;
import java.io.Writer;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

class TextFileTransfer {
    static long copyText(Path source, Path target)
            throws java.io.IOException {
        try (Reader in = Files.newBufferedReader(
                     source, StandardCharsets.UTF_8);
             Writer out = Files.newBufferedWriter(
                     target, StandardCharsets.UTF_8)) {
            return in.transferTo(out);
        }
    }
}
~~~

This is an **example method**, not a standalone `main` application. It creates/overwrites the destination text file per `newBufferedWriter` defaults, so ensure source/target are **two valid distinct paths**, not accidentally reading and truncating the same file.

**Why specify charset?** Reader reads **decoded characters** from bytes; Writer writes **characters and re-encodes them to bytes**. Even though `transferTo` does not intentionally modify characters, output **is not promised byte-for-byte identical to input** when charsets, BOM, encoding error policies, or Writer types differ. For binary files, use `Files.copy(source, target, ...)` or `InputStream`/`OutputStream` instead of Reader/Writer.

### 4.3. Direct transfer does not necessarily load entire content into a String

Using `Reader.transferTo` with file streams usually avoids creating a single huge String holding the entire file. This helps when content is large. However, actual implementations still use **buffers**; do not call it "zero-copy" or promise zero allocation. Performance depends on Reader/Writer, charset, filesystem, and environment.

If the destination is `StringWriter` as in learning examples, it **must hold the entire output in memory**. Never deduce that merely replacing a loop with `transferTo` makes `StringWriter`'s memory constant.

## 5. How Are `char`s Counted? UTF-16, Code Points, and Bytes

Java `Reader` and `Writer` handle **`char` units**. One `char` represents one UTF-16 code unit; Unicode characters outside the BMP (such as emojis) normally require **two `char`s**, called a surrogate pair.

~~~java
String sample = "A\uD83D\uDE00Z"; // A + emoji + Z
System.out.println(sample.length());                 // 4
System.out.println(sample.codePointCount(0, 4));     // 3
~~~

With `StringReader(sample).transferTo(writer)`, the count is **4 Java `char` characters**, not 3 Unicode code points. When UTF-8 encoded, byte count differs yet again.

In the main example, input has:

~~~java
String content = "  Java 10\r\ncaf\u00E9\nA\uD83D\uDE00Z  ";
~~~

- Contains `\r\n`, `\n`, and one surrogate pair.
- Total `String.length()` is **22** `char` units.
- Total `String.codePointCount(...)` is **21** code points.
- `Reader.transferTo` from the start of StringReader returns **22**.
- A direct Writer writes the same `char`s, preserving both `\r\n` and `\n` if the Writer does not convert them.

**Warning:** "Character count" in the Reader API does not automatically mean visible grapheme clusters on screen; a letter perceived by a reader can consist of multiple Unicode code points, such as base letter + combining mark.

## 6. When **Line-by-Line** Transformation Is Needed: BufferedReader.readLine()

Business tasks like simple line-oriented CSV imports (without quoted multi-line fields), removing blank lines, trimming leading/trailing spaces on each line, or converting case may need to inspect **each line's content**.

~~~java
static int normalizeLines(Reader source, Writer target)
        throws IOException {
    var lines = new BufferedReader(source);
    int written = 0;

    for (String line; (line = lines.readLine()) != null; ) {
        var cleaned = line.strip();
        if (cleaned.isEmpty()) {
            continue;
        }
        if (written > 0) {
            target.write("\n");
        }
        target.write(cleaned.toUpperCase(Locale.ROOT));
        written++;
    }
    return written;
}
~~~

This is an example method inside a class importing `java.io.*` and `java.util.Locale`. It does not auto-close Reader/Writer because the **caller owns the resources**; use try-with-resources at the caller when sources are files/sockets.

### 6.1. Intentional transformations performed

- `readLine()` retrieves the string **excluding** line-ending characters. It recognizes `\n`, `\r`, `\r\n`, and EOF.
- `strip()` removes leading/trailing whitespace per Java 11+ Unicode rules, without preserving indentation.
- Lines empty after stripping are dropped.
- `toUpperCase(Locale.ROOT)` converts to uppercase with a fixed locale; use `Locale.ROOT` when processed data requires rules independent of UI/user language.
- Writer inserts `\n` between retained lines; **does not preserve CRLF**, **does not preserve trailing newline**. That outcome is correct because the chosen policy alters formatting.

Do not call this method a "verbatim copy." It is a **data transformation**; if the input is a document requiring exact line-ending preservation or signature/hash matching, this is the wrong choice.

### 6.2. `readLine()` forgets the original newline after returning String

After `readLine()`, you no longer know whether that line ended with `\r`, `\n`, or `\r\n`. If you must keep original byte/char terminators while also editing line content, build a character-level parser or reader that retains delimiters. Calling `writer.newLine()` on `BufferedWriter` picks the platform line separator, **not** restoring the original newline.

### 6.3. When to use `BufferedReader.lines()`?

~~~java
try (var in = new BufferedReader(new StringReader(" A \n B "))) {
    var lines = in.lines()
            .map(String::strip)
            .filter(line -> !line.isEmpty())
            .toList(); // Java 16+
    System.out.println(lines); // [A, B]
}
~~~

`lines()` is a **lazy `Stream<String>`**. The Stream does not auto-close the source BufferedReader; try-with-resources is still required to manage the Reader. `IOException` during reads in the stream pipeline gets wrapped into `UncheckedIOException` per API. Also do not interleave direct read calls on the same BufferedReader while a terminal operation on `lines()` is running.

For pipelines writing to a Writer where explicit `IOException` handling is needed, a `readLine` loop with `throws IOException` is often easier to control than `lines().forEach(...)`, because lambdas inside `forEach` cannot directly declare checked IOException. Do not abuse `PrintWriter` to "dodge" IOException: PrintWriter has its own error handling and requires checking `checkError()` if used.

### 6.4. Do not treat every "line" as a record in all formats

CSV has quotes and newlines inside fields; JSON can span many lines; network protocols have custom framing. For such formats, simple `readLine()` is insufficient to parse records properly. Use a format parser/decoder or a state machine with an appropriate contract.

## 7. When **Chunk-by-Chunk `char[]`** Transformation Is Needed

For large data, you need not create a String holding all content. You can use `Reader.read(char[])` and write chunks to Writer:

~~~java
static long rot13Ascii(Reader source, Writer target)
        throws IOException {
    var buffer = new char[3]; // small size solely to illustrate chunk splitting
    long total = 0;

    for (int count; (count = source.read(buffer)) != -1; ) {
        for (int i = 0; i < count; i++) {
            char ch = buffer[i];
            if (ch >= 'a' && ch <= 'z') {
                buffer[i] = (char) ('a' + (ch - 'a' + 13) % 26);
            } else if (ch >= 'A' && ch <= 'Z') {
                buffer[i] = (char) ('A' + (ch - 'A' + 13) % 26);
            }
        }
        target.write(buffer, 0, count);
        total += count;
    }
    return total;
}
~~~

ROT13 replaces only ASCII letters A–Z and a–z; other `char`s (Vietnamese diacritics, emoji surrogate units, newline characters) remain untouched. With `StringWriter` in the full example, output preserves non-ASCII Unicode sequences; this is a choice **intentionally scoping transformation** so splitting into tiny chunks is safe.

**Note:** Buffer size `3` serves solely to demonstrate chunk boundaries. For real I/O, choose practical buffer sizes based on workload/profiling; there is no single optimal number for every system.

### 7.1. Use only the `count` valid elements

`Reader.read(buffer)` returns the number of `char`s actually read or `-1` at EOF. The buffer may still hold leftover data from the prior read at positions **beyond `count`**; therefore process/write only:

~~~java
target.write(buffer, 0, count);
~~~

Never write the entire `buffer.length` on every iteration if the read received only `count` characters. Do not assume `read` always fills the buffer, especially near EOF or on streaming sources.

### 7.2. Why must you not modify individual `char`s arbitrarily in every transformation?

ASCII ROT13 is safe with non-ASCII input **only because the code leaves those `char`s alone**. Yet general operations like Unicode case folding, text normalization, word tokenization, or multi-character replacements can depend on:

- Surrogate pairs **split across two chunks**.
- A base character and combining marks falling in two different chunks.
- Keywords spanning chunk boundaries, e.g., `"pass"` at the end of one chunk and `"word"` at the start of the next.
- Case conversion potentially turning **one character into multiple characters**; transforming per `char` with `Character.toUpperCase(char)` is not always equivalent to `String.toUpperCase(Locale)`.
- Language/localization rules such as Turkish or special Unicode letters.

If a transformation depends on context, maintain **state across chunk boundaries** or use an appropriate Unicode library/parser. Never assume calling `toUpperCase` per `char` and writing back the same length works for all Unicode text.

## 8. Can `transferTo` Be Used With a Self-Transforming Writer?

**Yes**, if the Writer is designed to transform characters upon receiving `write(...)`. Then `Reader.transferTo` remains responsible for reading and sending `char`s in order; **the Writer handles altering output**.

Example decorating Writer transforming only ASCII characters:

~~~java
import java.io.FilterWriter;
import java.io.IOException;
import java.io.Writer;

final class AsciiUpperWriter extends FilterWriter {
    AsciiUpperWriter(Writer target) {
        super(target);
    }

    @Override
    public void write(char[] chars, int off, int len) throws IOException {
        var converted = java.util.Arrays.copyOfRange(chars, off, off + len);
        for (int i = 0; i < converted.length; i++) {
            if (converted[i] >= 'a' && converted[i] <= 'z') {
                converted[i] = (char) (converted[i] - 'a' + 'A');
            }
        }
        out.write(converted, 0, converted.length);
    }
}
~~~

This is a **standalone illustrative class**; to use it, create a destination Writer and wrap it via `new AsciiUpperWriter(target)`. Only `write(char[],off,len)` is overridden to illustrate the call path matching default `transferTo`; for a **general-purpose transforming Writer** used by multiple callers, you must inspect and cover `write(int)`, `write(String,...)` overloads, flush/close policies, and stateful transformations so no write path bypasses transformation.

~~~java
// Inside a method with throws IOException:
var target = new java.io.StringWriter();
var convertingWriter = new AsciiUpperWriter(target);
new java.io.StringReader("Java").transferTo(convertingWriter);
System.out.println(target); // JAVA
~~~

**Advantage:** Callers can still use `transferTo` in pipelines. **Trade-off:** transformation logic moves into the Writer, becoming more complex when tokens span chunks or when stopping early after N records is required. For simple tasks, an explicit read/write loop is often easier to maintain. If you already have a Writer decorator/codec library with a clear contract, this combination is very useful.

## 9. What If You Only Want to Transfer **Part** of a Reader?

`transferTo` means "transfer to EOF"; it has no `maxChars` or `maxLines` argument. A read method with a quota must stop itself:

~~~java
static long copyAtMost(Reader in, Writer out, long maxChars)
        throws IOException {
    if (maxChars < 0) {
        throw new IllegalArgumentException("maxChars < 0");
    }
    var buffer = new char[4096];
    long remaining = maxChars;
    long copied = 0;

    while (remaining > 0) {
        int chunk = (int) Math.min(remaining, buffer.length);
        int n = in.read(buffer, 0, chunk);
        if (n == -1) break;
        out.write(buffer, 0, n);
        copied += n;
        remaining -= n;
    }
    return copied;
}
~~~

This is an **example method** placed in a class with `import java.io.Reader; import java.io.Writer; import java.io.IOException;`. It stops when hitting EOF or the char quota; this is neither a UTF-8 byte quota nor a Unicode codepoint quota. If cut right inside a surrogate pair, a text output encoder may be unable to represent a valid Unicode pair — when truncating visible characters is required, use a code-point/segment parser rather than a raw `char` quota.

When only N **lines** are needed, use `readLine` with a line counter; when N **records** are needed, use a parser/framing suited to the source format. Do not expect `transferTo` to stop on its own just because the Writer received enough content, unless the Writer deliberately throws an exception to abort (in which case I/O may be partial and error handling is needed).

## 10. How Do Reader/Writer Differ from InputStream/OutputStream?

| Aspect | `Reader.transferTo(Writer)` | `InputStream.transferTo(OutputStream)` |
| --- | --- | --- |
| Since | **Java 10** | Java 9 |
| Processing unit | UTF-16 `char` (Java character) | byte |
| Count result | `long` number of `char`s transferred | `long` number of bytes transferred |
| Used for | **Decoded text** streams | Byte/binary data |
| Encoding | Performed via corresponding Reader/Writer | Does not decode text automatically |
| Content modification | Method itself sets no transformation policy | Method itself does not decode/convert |
| Byte-exact preservation | Not a general contract | Better suited for byte copying with matching streams |

When you just need to copy any file without altering bytes:

~~~java
java.nio.file.Files.copy(
        sourcePath,
        targetPath,
        java.nio.file.StandardCopyOption.REPLACE_EXISTING);
~~~

This is an **illustrative snippet** with `Path` variables `sourcePath`/`targetPath` and an intentional overwrite policy. Do not use Reader for ZIP files, images, PDFs, encrypted files, or byte protocols.

**For text:** Charset must be specified when creating Reader/Writer as in `Files.newBufferedReader(..., UTF_8)` and `Files.newBufferedWriter(..., UTF_8)`. `Reader.transferTo` does not choose UTF-8/UTF-16/Windows-1258; the layer converting between bytes and chars decides.

### 10.1. Changing charset can keep characters while changing bytes

Transferring from a Reader decoding UTF-8 to a Writer encoding UTF-16 is **transcoding**. `transferTo` moves `char`s without actively editing text content, yet destination bytes will differ from source bytes per charset.

There are also scenarios with characters unrepresentable in the destination charset, malformed input, BOM, or encoding replacement. Choose the right charset and error policy, and never advertise `transferTo` as a **byte-exact** copy method merely because text output looks similar.

## 11. Resource Management and Flush/Close

### 11.1. Use try-with-resources when owning streams

~~~java
try (var in = java.nio.file.Files.newBufferedReader(
             sourcePath, java.nio.charset.StandardCharsets.UTF_8);
     var out = java.nio.file.Files.newBufferedWriter(
             targetPath, java.nio.charset.StandardCharsets.UTF_8)) {
    long copiedChars = in.transferTo(out);
    // Record metrics/logs if needed.
}
~~~

This is an **illustrative snippet** inside a method with `throws IOException` and `Path` variables `sourcePath`/`targetPath`. Try-with-resources invokes `close` even on exception, in reverse declaration order.

`Reader.transferTo` **closes neither** stream. It is also **not a promise to flush every Writer buffer before returning**. Depending on ownership policy:

- When the caller owns a file Writer, `close` on the Writer in try-with-resources normally handles flushing/finalizing data before releasing resources.
- For a shared Writer remaining in use, the caller can explicitly call `flush()` when pushing content to the destination is required by the Writer's contract.
- Do not `close()` a Writer owned by another caller if your API only receives the Writer to append output.
- If using `StringWriter` for demos, there is no real file/network destination; I/O resource rules can be simpler.

**In the `ProbeWriter` example**, the default Reader does not call flush/close and counters stay 0, yet treat this as illustrating **experimental behavior of that class pair**, rather than generalizing into a guarantee that "every `transferTo` subclass never flushes." The essential contract is **not auto-closing Reader and Writer**.

### 11.2. IOException can occur when output has been partially written

When reading or writing fails, `transferTo` may have consumed partial input and written partial output. There is no rollback. JavaDoc recommends closing both streams promptly on I/O error; try-with-resources is a suitable way.

If producing an **important result file** and you do not want to leave a half-written target file, consider:

1. Writing to a new temporary file on the appropriate filesystem/destination.
2. Only after transfer, flush/close, and validation succeed, moving the temp file to the target path.
3. If supported by the environment, use `Files.move` with `ATOMIC_MOVE` appropriately; **do not** assume every filesystem supports atomic rename.
4. Handle temp file cleanup on failure, along with overwrite/permission/backup policies.
5. If byte integrity is the criterion, choose byte-copy and byte-level checksums instead of relying solely on `char` count.

**Important:** `transferTo` is not an atomic file write or data-store transaction.

### 11.3. Waiting for EOF and limits of long-lived sources

A `Reader` reading from a socket, pipe, or continuously producing source may **have no EOF yet**. `transferTo` can wait forever; it has no timeout parameter, and interrupt/async-close behavior depends on the Reader/Writer per documentation. For network protocols, framing and timeouts/cancellation belong at the appropriate layer; do not call `transferTo` expecting "it will read one request and stop by itself."

## 12. Performance, Buffering, and Memory

**Pragmatic guidance:**

- When **no transformation is needed**, `transferTo` usually makes code shorter than a manual read/write loop and gives implementations an opportunity to transfer efficiently.
- `BufferedReader`/`BufferedWriter` help when doing many small-character operations; avoid pointlessly stacking redundant buffers without measuring.
- A `read(char[])` loop fits block-level processing, allowing progress/quota tracking and memory-footprint control; pick buffer size based on workload and profiling.
- Line-by-line processing creates a String per line; it does not mean holding the **whole file** in RAM. However, a **single extremely long line** can still spike memory, so enforce input limits on untrusted sources.
- `StringWriter` accumulates output in memory; to stream to a file, pick a file/sink-targeted Writer.
- `Reader.transferTo` is not **byte-level zero-copy**; when the source is a text file, decoding/encoding still incurs cost.
- Never confidently claim `transferTo` is always faster than every manual loop across all Readers/Writers. Different subclasses optimize differently, data sizes vary, and buffering has major impact.

### 12.1. Optimizing based on output requirements

Before picking a buffer size, determine:

1. Must output **preserve `char`s verbatim** or transform them?
2. Is per-record statistics or validation required while reading?
3. Could the input lack an EOF?
4. Does output have size limits and early-stop policies?
5. Must CRLF, whitespace, charset, and content hashes be preserved?
6. What are the call frequency, data size, heap/GC profile, and network/disk latencies?

Do not compromise Unicode correctness or skip validation merely for a shorter copy loop. Output contracts must come before micro-optimization.

## 13. Complete, Tested Standalone Java 17+ Program

The code below demonstrates **all three options** on the same content while checking EOF, transferring only the remainder, null Writer, Unicode, and stream ownership.

Save file **`ReaderTransferStrategyDemo.java`**:

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.Reader;
import java.io.StringReader;
import java.io.StringWriter;
import java.io.Writer;
import java.util.Locale;

public class ReaderTransferStrategyDemo {
    static final class ProbeWriter extends Writer {
        private final StringBuilder content = new StringBuilder();
        int flushCount;
        int closeCount;

        @Override
        public void write(char[] chars, int offset, int length) {
            content.append(chars, offset, length);
        }

        @Override
        public void flush() {
            flushCount++;
        }

        @Override
        public void close() {
            closeCount++;
        }

        String text() {
            return content.toString();
        }
    }

    static long rot13Ascii(Reader source, Writer target) throws IOException {
        var buffer = new char[3];
        long total = 0;

        for (int count; (count = source.read(buffer)) != -1; ) {
            for (int i = 0; i < count; i++) {
                char ch = buffer[i];
                if (ch >= 'a' && ch <= 'z') {
                    buffer[i] = (char) ('a' + (ch - 'a' + 13) % 26);
                } else if (ch >= 'A' && ch <= 'Z') {
                    buffer[i] = (char) ('A' + (ch - 'A' + 13) % 26);
                }
            }
            target.write(buffer, 0, count);
            total += count;
        }
        return total;
    }

    static int normalizeLines(Reader source, Writer target)
            throws IOException {
        var lines = new BufferedReader(source);
        int written = 0;
        for (String line; (line = lines.readLine()) != null; ) {
            var cleaned = line.strip();
            if (cleaned.isEmpty()) {
                continue;
            }
            if (written > 0) {
                target.write("\n");
            }
            target.write(cleaned.toUpperCase(Locale.ROOT));
            written++;
        }
        return written;
    }

    public static void main(String[] args) throws IOException {
        String content = "  Java 10\r\ncaf\u00E9\nA\uD83D\uDE00Z  ";

        try (var in = new StringReader(content);
             var out = new StringWriter()) {
            long transferred = in.transferTo(out);
            System.out.println("direct-count=" + transferred);
            System.out.println("direct-equal=" + content.equals(out.toString()));
            System.out.println("direct-crlf=" + out.toString().contains("\r\n"));
            System.out.println("code-points=" +
                    content.codePointCount(0, content.length()));
            System.out.println("reader-after-eof=" + in.read());
        }

        var partlyRead = new StringReader(content);
        partlyRead.read();
        var remainder = new StringWriter();
        System.out.println("remaining-count=" + partlyRead.transferTo(remainder));
        System.out.println("remaining-is-suffix=" +
                remainder.toString().equals(content.substring(1)));

        var probe = new ProbeWriter();
        long probeCount = new StringReader("abc").transferTo(probe);
        System.out.println("probe-count=" + probeCount);
        System.out.println("probe-text=" + probe.text());
        System.out.println("probe-flush=" + probe.flushCount);
        System.out.println("probe-close=" + probe.closeCount);

        var transformedLines = new StringWriter();
        int keptLines = normalizeLines(new StringReader(content), transformedLines);
        System.out.println("line-count=" + keptLines);
        System.out.println("line-normalizes-crlf=" +
                !transformedLines.toString().contains("\r"));
        System.out.println("line-uppercase=" +
                transformedLines.toString().startsWith("JAVA 10\n"));
        System.out.println("line-no-final-newline=" +
                !transformedLines.toString().endsWith("\n"));

        var transformedChunks = new StringWriter();
        long transformedCount = rot13Ascii(
                new StringReader(content), transformedChunks);
        System.out.println("chunk-count=" + transformedCount);
        System.out.println("chunk-preserves-crlf=" +
                transformedChunks.toString().contains("\r\n"));
        System.out.println("chunk-rot13=" +
                transformedChunks.toString().startsWith("  Wnin 10\r\n"));
        System.out.println("chunk-emoji=" +
                transformedChunks.toString().contains("\uD83D\uDE00"));

        try {
            new StringReader("x").transferTo(null);
        } catch (NullPointerException expected) {
            System.out.println("null-writer=rejected");
        }
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 -encoding UTF-8 ReaderTransferStrategyDemo.java
java ReaderTransferStrategyDemo
~~~

**Exact stdout** (compiled and executed):

~~~text
direct-count=22
direct-equal=true
direct-crlf=true
code-points=21
reader-after-eof=-1
remaining-count=21
remaining-is-suffix=true
probe-count=3
probe-text=abc
probe-flush=0
probe-close=0
line-count=3
line-normalizes-crlf=true
line-uppercase=true
line-no-final-newline=true
chunk-count=22
chunk-preserves-crlf=true
chunk-rot13=true
chunk-emoji=true
null-writer=rejected
~~~

### 13.1. Output Analysis by Approach

**Direct transfer:**

- `direct-count=22` is the `char` unit count. `code-points=21` because the emoji needs two `char`s.
- `direct-equal=true` proves the `char`s received in StringWriter match input content.
- `direct-crlf=true` shows `\r\n` is preserved when copying directly to StringWriter.
- `reader-after-eof=-1` demonstrates the Reader reached the end after transferring successfully.

**Partially pre-read Reader:**

- `remaining-count=21` because the leading space was consumed by `read()`.
- `remaining-is-suffix=true` proves `transferTo` takes only the remainder from the current position.

**Flush/close:**

- `probe-count=3`, `probe-text=abc`: Reader transferred all three characters.
- `probe-flush=0`, `probe-close=0`: with this program's `StringReader` and `ProbeWriter` pair, transferring did not call flush/close. That is no reason to omit Writer resource management in real apps.

**Line-by-line transformation:**

- `line-count=3`: there are three non-empty lines after cleaning.
- `line-normalizes-crlf=true`: original `\r` markers are not kept, because readLine strips terminators and the code intentionally inserts `\n`.
- `line-uppercase=true`: data was uppercased and leading spaces removed.
- `line-no-final-newline=true`: the program does not append a newline after the final line.

**Chunk-by-chunk transformation:**

- `chunk-count=22`: input `char` count remains 22; ROT13 preserves length.
- `chunk-preserves-crlf=true`: the code does not touch line-ending characters.
- `chunk-rot13=true`: `Java` becomes `Wnin` under ASCII ROT13.
- `chunk-emoji=true`: the emoji surrogate pair is preserved even though the buffer is only 3 `char`s long.

**Invalid input:**

- `null-writer=rejected`: `transferTo(null)` throws `NullPointerException` per API.

### 13.2. Example limitations

The program uses `StringReader`/`StringWriter` for deterministic output with no filesystem side effects. It does not measure performance or blocking limits of network sources; nor does it prove every Unicode transformation can be processed per `char`. With real files, explicit charset/try-with-resources and destination file policies are required.

## 14. Common Mistakes and Fixes

| Error | Why it is wrong | Fix |
| --- | --- | --- |
| Using `Reader.transferTo` for ZIP/PDF/images | Text decoding/encoding is not byte-exact copy | `Files.copy` or byte streams |
| Assuming `transferTo` edits/normalizes content | It transfers `char`s in order; no built-in transformation | Use readLine/read(char[])/decorator |
| Calling `transferTo` and expecting content still left to read | Reader is at EOF on success | Open a new Reader or conditionally use mark/reset |
| Treating count as UTF-8 bytes | UTF-16 `char` differs from bytes/code points | Pick byte APIs when counting bytes |
| Forgetting to manage Writer/Reader | Method does not auto-close | try-with-resources/ownership contract |
| Assuming method auto-flushes in time | No guarantee every buffer flushes per caller need | flush/close per lifecycle |
| Using `readLine` and demanding CRLF preservation | Terminators are stripped by readLine | Delimiter-preserving parser or verbatim transfer |
| Calling `write(buffer)` instead of `write(buffer,0,n)` | Writes stale/leftover characters from prior read | Always use `n` returned by read |
| Transforming Unicode per independent `char` | Surrogates/combining/tokens can cross chunk boundaries | Stateful/codepoint-aware processing |
| Using `transferTo` on sources without EOF | Can block indefinitely | Framing/timeout/cancellation |
| Treating `transferTo` as a transaction | IOException can leave partial output | Write temp + validate + move when suitable |
| Assuming buffers automatically bound memory infinitely | StringWriter still holds all output | Use Writer to a streaming sink |
| Using `BufferedReader.lines()` and forgetting to close Reader | Lazy stream does not own source to auto-close | try-with-resources Reader |
| Transforming text without specifying charset | Output bytes may differ or fail to encode | Define UTF-8/encoding policy explicitly |
| Wrapping every Reader/Writer in multiple buffers | Adds complexity without guaranteed speedup | Benchmark under real workload |
| Processing unbounded extremely long lines from untrusted input | readLine can hold one huge line | Enforce quota/line-length policy |
| Thinking flush/close are done by transferTo | Should not rely on guesswork | Close and handle errors in caller |
| Assuming a Writer decorator automatically covers all overloads | Other write overloads can take different paths | Design complete wrapper, test all write paths |

## 15. Exercises with Answers

**Exercise 1.** With `StringReader("ABCDE")`, after calling `read()` once and then `transferTo(writer)`, how many `char`s are transferred?

**Answer:** `4`; Writer receives `"BCDE"` because Reader already consumed `A`.

**Exercise 2.** Why does `Reader.transferTo` return `long` yet should not be interpreted as byte count?

**Answer:** The API transfers Java/UTF-16 `char` units. Byte count depends on charset and how Writer encodes; it can differ from `char` count.

**Exercise 3.** How many `char` units and Unicode codepoints does `StringReader("A\uD83D\uDE00Z")` have?

**Answer:** `4` `char`s and `3` codepoints. Non-BMP emojis are represented by a surrogate pair.

**Exercise 4.** When copying text content to `StringWriter` with no changes needed, what should be chosen?

**Answer:** `reader.transferTo(writer)` because it transfers in order to EOF, is readable, and direct.

**Exercise 5.** If blank lines must be dropped and all remaining lines uppercased, is direct `transferTo` sufficient?

**Answer:** No. A line/chunk processing pipeline or a Writer decorator with transformation logic is needed; `BufferedReader.readLine` is a suitable choice for line-oriented policies.

**Exercise 6.** Why can `BufferedReader.readLine` lose CRLF?

**Answer:** It returns a String **without the terminator**. When the Writer inserts `\n`, CRLF gets normalized per policy.

**Exercise 7.** The data is a PNG image and the user needs an identical byte copy. Use Reader or byte streams?

**Answer:** Byte streams or `Files.copy`. Reader/Writer are text APIs and do not promise byte-exact preservation.

**Exercise 8.** Does `transferTo` auto-close source and destination?

**Answer:** No. The caller owns the lifecycle, usually using try-with-resources.

**Exercise 9.** If a buffered Writer has not been flushed when `transferTo` returns, can you assume content is synced to disk/network?

**Answer:** No. Flush/close per Writer contract and durability needs; even flush does not mean fsync or transaction.

**Exercise 10.** `read(buffer)` returns `n = 2` with a 4096-length buffer. How much should be written?

**Answer:** `writer.write(buffer,0,2)`; only the first two elements are valid newly read data.

**Exercise 11.** Why might searching for `"password"` fail if inspecting each chunk String individually?

**Answer:** The token can span a chunk boundary; you need to retain the tail of the prior chunk, use a parser/state machine, or context-aware filtering.

**Exercise 12.** If you must stop right after 1000 `char`s leaving the rest of the Reader unread, should you use `transferTo`?

**Answer:** No. Use a read loop with a quota. If the quota must count Unicode codepoints, additional surrogate-pair/Unicode handling is needed rather than merely counting `char`s.

**Exercise 13.** Why should you not claim `transferTo` is definitely faster than every copy loop?

**Answer:** Performance depends on Reader/Writer types, buffering, charset, data size, and environment. Choose by output requirements and measure in practice.

**Exercise 14.** Does `BufferedReader.lines()` auto-close the BufferedReader?

**Answer:** No. The Reader must still be managed by the caller, e.g., try-with-resources. I/O errors inside the Stream may be wrapped as `UncheckedIOException`.

**Exercise 15.** When `IOException` occurs mid-transfer, is it certain the Writer wrote nothing?

**Answer:** No. Partial data may have been written/read. Close streams and handle temp files/rollback at the application layer if intact output is required.

**Exercise 16.** Can `Reader.transferTo(customWriter)` both transfer and transform?

**Answer:** Yes. In that case transformation resides in **customWriter**. You must ensure the Writer handles every write overload used by callers, state across chunks, and errors/lifecycle.

**Exercise 17.** If a Reader reads from a socket that never reaches EOF, does `transferTo` automatically return after one request?

**Answer:** No guarantee; the method can wait indefinitely. Protocol framing, limits, and timeouts/cancellation are needed.

**Exercise 18.** Can converting from UTF-8 to UTF-16 via Reader/Writer preserve Unicode content without preserving identical bytes?

**Answer:** Yes. `transferTo` transfers `char`s; the Writer uses its own charset to encode into bytes.

## 16. Checklist for Choosing an API in Projects

Before implementing a text-processing stream, answer:

1. **Is the source text or binary?** If binary/byte-exact, use byte APIs.
2. **Must output stay verbatim by `char` or may it transform?** If verbatim, `transferTo` is a strong candidate.
3. **If transforming, what is the semantic unit?** Line, record, token, codepoint, or independent char?
4. **Must `\r\n`/`\n`, whitespace, and trailing newline be preserved?**
5. **Do you need early stop, character/record limits, input filtering, or progress events?**
6. **Can Reader/Writer block indefinitely?** Where are timeouts, cancellation, and protocol framing?
7. **Which Reader/Writer does the caller own?** Who must flush, close, and handle exceptions?
8. **If mid-way failure occurs, is partial output acceptable?** Is temp file + atomic move needed?
9. **Are charsets specified explicitly where Reader/Writer open?** Is malformed input handled?
10. **Are there surrogate pairs, combining marks, or tokens spanning chunk boundaries?**
11. **Have you avoided buffering the whole file?** Do `StringWriter`/`readAllLines` fit the data volume?
12. **Do tests verify char count, EOF, content equality, CRLF, and transformations accurately?**
13. **Are empty data, null Writer, IOException, and partially pre-read sources tested?**
14. **Have you measured performance with real Reader/Writer rather than extrapolating from StringReader demos?**

## 17. Applicable Official Documentation

1. [Java SE 17 – `Reader.transferTo(Writer)`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/Reader.html#transferTo(java.io.Writer)): contract since Java 10, returns character count, EOF, no auto-close, IOException/NullPointerException, and potential blocking.
2. [Java SE 17 – `BufferedReader.readLine()`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/BufferedReader.html#readLine()): line-ending handling and omitting terminators from returned String.
3. [Java SE 17 – `BufferedReader.lines()`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/BufferedReader.html#lines()): lazy stream, Reader ownership, and UncheckedIOException.
4. [Java SE 17 – `Writer`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/Writer.html): write overloads, flush, close, character output behavior.
5. [Java SE 17 – `Files.newBufferedReader` and `newBufferedWriter`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): creating Reader/Writer with an explicit Charset.
6. [Java SE 17 – `InputStream.transferTo(OutputStream)`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/InputStream.html#transferTo(java.io.OutputStream)): transfers bytes, distinct from Reader.transferTo.
7. [Java SE 17 – `String.codePointCount`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/String.html#codePointCount(int,int)): distinguishing UTF-16 `char`s from Unicode codepoints.
8. [Java SE 17 – `StandardCharsets`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/charset/StandardCharsets.html): UTF-8/UTF-16 and standard charsets.
9. [OpenJDK – JEP 286](https://openjdk.org/jeps/286): `var` since Java 10, used for local variable declarations in examples.
10. [Java SE 17 – `Files.copy`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html#copy(java.nio.file.Path,java.nio.file.Path,java.nio.file.CopyOption...)): byte/file copying instead of text interpretation.

**Summary:** `Reader.transferTo(Writer)` is a clean way to **directly transfer remaining characters until EOF** when no transformation is needed, yet it **does not close streams and guarantees neither atomic writes nor byte-exact copies**. When business logic requires line filtering, normalization, per-record/token processing, throughput limits, or Unicode control, choose `BufferedReader.readLine()`, a stateful `read(char[])` loop, or an appropriate Writer decorator. Most importantly, **define the output contract and I/O lifecycle explicitly** instead of picking an API solely for concise syntax.
