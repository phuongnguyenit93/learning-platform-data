# Transferring Characters from `Reader` to `Writer` Using `transferTo` (Java 10+)

## 1. The Problem and the Idea of `Reader.transferTo`

In Java, text data is typically read through `java.io.Reader` and written through `java.io.Writer`. Before the new convenience method existed, to copy all remaining content from a Reader to a Writer, programmers usually had to allocate a `char[]` array themselves, read block by block, and write block by block.

**Since Java 10**, `java.io.Reader` provides the method:

```java
public long transferTo(Writer out) throws IOException
```

This method reads **all remaining characters** from the Reader's current position, writes the characters to the Writer **in the exact order read**, and returns the **number of character units transferred** as a `long`.

```java
var reader = new java.io.StringReader("Java 10");
var writer = new java.io.StringWriter();

long copied = reader.transferTo(writer);

System.out.println(copied);            // 7
System.out.println(writer.toString()); // Java 10
```

This is an illustrative snippet inside a method that has `throws IOException` or exception handling. `transferTo` expresses the intent clearly: **transfer the remaining characters from source to destination**.

Important points right from the start:

- Reads **from the current position** until the end of stream (EOF).
- Transfers data at the **Java `char` character** level, **not** bytes.
- Returns a `long` representing the number of characters transferred, **not** the number of lines or Unicode code points.
- Upon success, the Reader is at EOF.
- **Does not automatically close** either the Reader or the Writer; it does not replace resource management.
- Does not guarantee that `flush()` is automatically called on the destination.
- A `null` Writer causes `NullPointerException`; I/O errors can cause `IOException`.
- Does not automatically normalize characters, convert `\r\n` to `\n`, or select a charset.

This is a standard API still applicable in modern Java, not a technique that has become legacy. This topic belongs to the Java 10 module because `Reader.transferTo(Writer)` was added in that release.

## 2. Learning Objectives and Core Concepts

After this lesson, you will be able to:

1. Call `reader.transferTo(writer)` in the right direction.
2. Understand that `Reader` abstracts a **character** source, while `Writer` abstracts a **character** destination.
3. Predict the `long` count and Reader state when transferring everything, from an empty source, or after partial reading.
4. Distinguish between UTF-16 **`char`** count, Unicode code points, and UTF-8 bytes.
5. Use `StringReader/StringWriter` for experimentation, and `Files.newBufferedReader/newBufferedWriter` for copying text in files.
6. Understand why `transferTo` does not replace `try-with-resources` or `flush` handling.
7. Properly handle `IOException` and the risk of partially written output.
8. Distinguish `Reader.transferTo(Writer)` from `InputStream.transferTo(OutputStream)` and `Files.copy`.
9. Preserve line endings when copying verbatim as a character sequence.
10. Write tests with stdout independent of default charset and the filesystem.

**Three concepts to keep separate:**

- **Java character:** a 16-bit `char` unit under Java's UTF-16 model.
- **Unicode code point:** an abstract Unicode character, which may be represented by 1 or 2 `char`s.
- **Byte:** the data unit of `InputStream/OutputStream`. The byte size after encoding depends on the charset.

`transferTo` in `Reader` counts the first unit, not the other two.

## 3. Syntax, Transfer Direction, and Return Value

Correct invocation:

```java
long charactersTransferred = reader.transferTo(writer);
```

| Component | Role |
| --- | --- |
| `reader` | Character source extending `Reader`, e.g., `StringReader`, `BufferedReader`, `InputStreamReader` |
| `writer` | Character destination extending `Writer`, e.g., `StringWriter`, `BufferedWriter`, `OutputStreamWriter` |
| `transferTo(writer)` | Reads all remaining characters and writes them to the Writer |
| Returned `long` | Number of `char`s successfully transferred |
| `IOException` | May be thrown when an error occurs during reading or writing |
| `NullPointerException` | Occurs if the passed Writer is `null` |

```java
reader.transferTo(writer); // Correct
// writer.transferTo(reader); // Wrong: Writer does not define this API
```

Logical diagram:

```text
Reader (current position)
          |
          | read chars until EOF
          v
   transferTo(writer)
          |
          | write chars in the order read
          v
Writer (character destination)

Result: long = number of chars transferred
After success: Reader is at EOF
No auto close/flush: caller handles resource lifecycle
```

This is an **API behavior** model. You should not rely on buffer size, number of `read`/`write` calls, execution schedule, or optimization strategies of a specific implementation.

There is no offset or `maxChars` parameter in `Reader.transferTo`. If you need to transfer an exact slice with a size limit, you need a bounded Reader or a copy loop with a quota.

## 4. Why Does the New API Replace the Usual Copy Loop?

Old pattern (still valid, but longer):

```java
char[] buffer = new char[8192];
int n;
long copied = 0L;

while ((n = reader.read(buffer)) != -1) {
    writer.write(buffer, 0, n);
    copied += n;
}
```

This snippet illustrates the logic inside a method that already has `reader` and `writer`. It needs to:

- Allocate a buffer.
- Read at most one block of characters per iteration.
- Write the exact `n` valid characters.
- Accumulate the count.
- Stop when `read` returns `-1`.

With Java 10+:

```java
long copied = reader.transferTo(writer);
```

The method makes the intent **transfer all remaining content** clear and reduces mistakes with buffer sizes or offsets. You still need to write a manual loop when you must transform data chunk by chunk, report progress, stop on a quota, or stream under a custom policy.

**Do not conclude** that every `Reader.transferTo` always uses an 8192-character buffer; that is one choice in the manual example, not a guarantee of the public API.

## 5. In-Memory Example: `StringReader` → `StringWriter`

For a small string, using an in-memory Reader/Writer lets you test without depending on files or the default charset.

```java
try (var reader = new java.io.StringReader("Xin\nJava!");
     var writer = new java.io.StringWriter()) {

    long copied = reader.transferTo(writer);

    System.out.println(copied); // 9
    System.out.println(
            "Xin\nJava!".equals(writer.toString())); // true
}
```

`"Xin\nJava!"` has:

- `Xin`: 3 `char`s.
- Newline character `\n`: 1 `char`.
- `Java!`: 5 `char`s.
- Total: **9 `char`s**.

The call **does not automatically add** a newline character; it writes the exact character sequence provided by the Reader.

`StringWriter` accumulates the entire result in memory, which is suitable for tests and small data. When reading large files, if you do not need to create a `String` holding the entire content, you should write directly through a Writer targeting a file rather than putting everything into a `StringWriter`.

## 6. Transfers from the Current Position; Reader Is at EOF After Success

A Reader maintains a read-position state. If it has already been partially read:

```java
var reader = new java.io.StringReader("abcdef");
int first = reader.read(); // 'a'

var target = new java.io.StringWriter();
long copied = reader.transferTo(target);

System.out.println((char) first); // a
System.out.println(copied);       // 5
System.out.println(target);       // bcdef
```

`transferTo` does not rewind to the beginning and **does not re-transfer `a`**.

When the source is already exhausted:

```java
var reader = new java.io.StringReader("OK");

long firstTime = reader.transferTo(new java.io.StringWriter());
long secondTime = reader.transferTo(new java.io.StringWriter());

System.out.println(firstTime);  // 2
System.out.println(secondTime); // 0
```

The second call returns 0 because the reader is at EOF; it is not an exception. If you need to copy the entire content again, create a new Reader or use `reset()` **only when the source supports it and has been validly marked according to contract**. Do not assume every `Reader` can seek.

### Empty source

```java
var reader = new java.io.StringReader("");
var output = new java.io.StringWriter();

System.out.println(reader.transferTo(output)); // 0
System.out.println(output.toString().isEmpty()); // true
```

No characters are transferred: 0 is a valid result.

## 7. Writer Already Has Content: Return Value Only Counts Newly Transferred Characters

```java
var writer = new java.io.StringWriter();
writer.write("prefix:");

long copied = new java.io.StringReader("OK").transferTo(writer);

System.out.println(copied);            // 2
System.out.println(writer.toString()); // prefix:OK
```

With `StringWriter`, the new part is appended to the already accumulated data. `copied` only counts `"OK"`, not the character count of `prefix:`.

**Do not generalize** `StringWriter`'s append behavior to every file Writer. A Writer may be opened in create-new, overwrite, or append mode; how the destination file is opened determines whether writing appends or replaces, not `transferTo`.

## 8. Returned Character Count Differs from Unicode Code Point Count and Byte Count

Consider a string containing an emoji:

```java
var text = "A🙂B";
System.out.println(text.length()); // 4
System.out.println(
        text.codePointCount(0, text.length())); // 3

var writer = new java.io.StringWriter();
long copied = new java.io.StringReader(text).transferTo(writer);

System.out.println(copied); // 4
System.out.println(
        text.getBytes(java.nio.charset.StandardCharsets.UTF_8).length); // 6
```

Numbers:

| Component | UTF-16 `char`s | Unicode code points | UTF-8 bytes |
| --- | ---: | ---: | ---: |
| `A` | 1 | 1 | 1 |
| `🙂` | 2 | 1 | 4 |
| `B` | 1 | 1 | 1 |
| **Total** | **4** | **3** | **6** |

An emoji outside the BMP uses a **surrogate pair** consisting of 2 `char` units, yet is only 1 Unicode code point. Therefore `Reader.transferTo` returns **4**, different from the code point count **3** and UTF-8 size **6** bytes.

### With Vietnamese characters

Accented characters may be precomposed code points or a sequence of code points consisting of a base character and combining marks. Reader transfers the `char`s read; it **does not perform Unicode normalization automatically**. Therefore you must not treat the return value as the number of "visible letters" according to human intuition.

**Remember:** the `long` value returned by `Reader.transferTo` is the number of `char`s transferred, and should not be used directly to predict file size on disk.

## 9. Preserving Line Ending Character Sequences

`transferTo` copies the character sequence provided by the Reader, including `\r` and `\n` characters. It **does not** split the string into lines and recreate line endings.

```java
var text = "a\r\nb\nc";
var writer = new java.io.StringWriter();

long copied = new java.io.StringReader(text).transferTo(writer);
System.out.println(copied);                        // 6
System.out.println(text.equals(writer.toString())); // true
```

The `char` units are `a`, `\r`, `\n`, `b`, `\n`, `c`.

Do not use a `BufferedReader.readLine()` plus `Writer.write(line)` loop if your goal is to preserve line endings, because `readLine` strips line terminators. If you write `System.lineSeparator()` yourself, you may also replace the original CRLF with a different convention.

When you need **line-by-line transformation**, `readLine` or `lines` may be appropriate, but you must explicitly define the line-ending policy and not call it verbatim character copying.

## 10. Transferring Text File Contents with an Explicit Charset

Example copying a UTF-8 file using character streams:

```java
import java.io.Reader;
import java.io.Writer;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path inputPath = Path.of("input.txt");
Path outputPath = Path.of("output.txt");

try (Reader reader = Files.newBufferedReader(
             inputPath, StandardCharsets.UTF_8);
     Writer writer = Files.newBufferedWriter(
             outputPath, StandardCharsets.UTF_8)) {

    long copied = reader.transferTo(writer);
    System.out.println("Chars copied: " + copied);
}
```

This is an **illustrative snippet** inside a method that handles or throws `IOException`, requiring `input.txt` to exist and be readable. When no open option is passed, `Files.newBufferedWriter` uses the default open mode to create or truncate the destination file, not append by default.

### Why must you know the charset?

At the file layer, data consists of bytes:

1. `newBufferedReader(inputPath, UTF_8)` **decodes** UTF-8 bytes into characters.
2. `Reader.transferTo(Writer)` transfers the characters.
3. `newBufferedWriter(outputPath, UTF_8)` **encodes** characters into UTF-8 bytes.

Thus `transferTo` operates at the **text** layer, not the byte layer. If the read charset is wrong, the characters are already corrupted before transfer. If written with a different charset, the bytes in the destination file can differ even if the logical characters are the same.

### Why use `try-with-resources`?

- Ensures Reader and Writer are closed at the end of the block via `AutoCloseable`.
- Supports cleanup when an exception occurs.
- A Writer may be buffering data; closing completes the write lifecycle per the Writer contract.
- Does not rely on `transferTo` closing resources automatically.

If the Writer is owned by another caller (for example, a Writer passed from a framework), do not close it yourself if the ownership contract does not allow it. Resource management must be based on who has responsibility for creating/closing.

## 11. Close and Flush: Two Responsibilities `transferTo` Does Not Take On

The Javadoc of `Reader.transferTo` specifies: after returning normally, the Reader is at EOF, but it **does not close the Reader or the Writer**.

```java
var reader = new java.io.StringReader("abc");
var writer = new java.io.StringWriter();

reader.transferTo(writer);

// If this code itself owns both resources:
reader.close();
writer.close();
```

For files and other critical resources, prefer `try-with-resources` over two manual `close` calls.

### Is the Writer flushed automatically?

`transferTo` **does not promise to call `writer.flush()`**. If the Writer is buffered and the program needs data forwarded **while the Writer remains open**, call `flush()` at the appropriate point.

```java
try (var reader = new java.io.StringReader("Hello");
     var writer = new java.io.BufferedWriter(
             new java.io.OutputStreamWriter(
                 outputStream,
                 java.nio.charset.StandardCharsets.UTF_8))) {
    reader.transferTo(writer);
    writer.flush();
}
```

The snippet above illustrates an existing `outputStream`. **When closing a Writer wrapping an OutputStream, the underlying OutputStream is usually also closed**; therefore only use this example when your code is allowed to own/close that stream. `flush` does not replace `close` for resource release, and `close` does not replace completeness/atomicity control of a business workflow.

### No atomicity guarantee

A Reader may have read many characters, a Writer may have written a portion, and then an I/O error occurs. Do not treat `transferTo` as an "all-or-nothing" operation.

## 12. Exceptions: Null, I/O Errors, and Partial Writes

### `null` Writer

```java
var reader = new java.io.StringReader("A");
// reader.transferTo(null); // Throws NullPointerException
```

The Writer must be non-null. In practice, validate inputs before the operation rather than using exceptions as a routine control-flow branch.

### Read/write error `IOException`

If the source fails or the destination cannot be written, `transferTo` may throw `IOException` **after partially transferring some data**. The Javadoc does not guarantee that the Reader is at EOF or that the Writer contains no characters at the time of failure.

What to do:

- Do not report the copy as complete if an exception occurs.
- Promptly close Reader/Writer; `try-with-resources` helps with this.
- Decide how to handle a destination file that may have been partially written.
- Do not immediately retry on the old Reader/Writer without a recovery plan; there is a risk of duplication, missing data, or corruption.
- If an intact output is required, consider writing to a temporary file, completing and verifying before moving to the destination file; atomic move is only available if the filesystem and options support it.

```java
try (Reader reader = Files.newBufferedReader(
             inputPath, StandardCharsets.UTF_8);
     Writer writer = Files.newBufferedWriter(
             outputPath, StandardCharsets.UTF_8)) {

    long copied = reader.transferTo(writer);
    System.out.println("Copied " + copied + " characters");

} catch (IOException ex) {
    // Log and report failure; do not mark destination file as complete.
    throw ex;
}
```

This is an illustration inside a method that has `inputPath`, `outputPath`, required imports, and `throws IOException`. Do not use this example as proof that the Writer has not written any data when an error occurs.

### Long or non-terminating sources

`transferTo` attempts to read until EOF and can block on a slow source or destination. If the data source is untrusted or requires a quota, limit characters at the Reader layer or use a loop with a counter; the API has no argument to stop after N characters.

## 13. Comparison with `InputStream.transferTo(OutputStream)`

There are two methods with the same name that are **not equivalent in data unit**:

| API | Added in | Transfers what? | `long` result |
| --- | --- | --- | --- |
| `Reader.transferTo(Writer)` | **Java 10** | Java `char` characters | Number of `char`s transferred |
| `InputStream.transferTo(OutputStream)` | **Java 9** | Bytes | Number of bytes transferred |

```java
String text = "A🙂B";
byte[] utf8 = text.getBytes(
        java.nio.charset.StandardCharsets.UTF_8);

var bytesIn = new java.io.ByteArrayInputStream(utf8);
var bytesOut = new java.io.ByteArrayOutputStream();

long bytes = bytesIn.transferTo(bytesOut);
System.out.println(bytes); // 6

var charsOut = new java.io.StringWriter();
long chars = new java.io.StringReader(text).transferTo(charsOut);
System.out.println(chars); // 4
```

Choose according to your requirements:

- Copying text, changing charset, already have Reader/Writer → **`Reader.transferTo`**.
- Preserving exact bytes, reading binary files or byte streams → **`InputStream.transferTo`**.
- Copying a file verbatim → **`Files.copy`** may be more appropriate.
- Need line/chunk transformation or early stop → custom processing, not just calling `transferTo`.

Do not use Reader/Writer to copy images, ZIP files, binary PDFs, or arbitrary byte data and assume the byte content is guaranteed unchanged.

## 14. Performance, Memory, and Scope of Use

`Reader.transferTo` is convenient and clear, though not automatically best for every application:

- With a Writer pointing directly to a file, it can transfer in a streaming manner without storing the entire output as a `String`.
- With `StringWriter`, the Writer itself **accumulates the entire output in RAM**. Do not use it for large files unnecessarily.
- Reading/writing can block; overly large data or non-terminating sources need limiting mechanisms if required by the business logic.
- The API does not publish a fixed buffer size for programs to rely on.
- When using buffered Reader/Writer, actual cost depends on I/O, charset, buffer, filesystem, and JVM.
- `transferTo` reduces boilerplate, but carries no guarantee of always being faster than every hand-written loop.
- If you need per-chunk progress reporting or content inspection during transfer, a loop with your own buffer remains reasonable.
- If the Writer has side effects such as sending data over a network, timeouts, retries, and partial delivery must be handled at the application layer.

In particular, text file Reader/Writers **do not automatically resolve decoding/encoding errors under every policy**. If there are invalid bytes or characters unrepresentable in the target charset, behavior also depends on the specific decoder/encoder and configuration.

## 15. Standalone Java 17+ Example (No Input Files Needed)

Create file **`ReaderTransferToDemo.java`**:

```java
import java.io.BufferedReader;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.StringReader;
import java.io.StringWriter;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

public class ReaderTransferToDemo {
    static final class ObservedReader extends StringReader {
        boolean closeCalled;

        ObservedReader(String text) {
            super(text);
        }

        @Override
        public void close() {
            closeCalled = true;
            super.close();
        }
    }

    static final class ObservedWriter extends StringWriter {
        boolean closeCalled;
        boolean flushCalled;

        @Override
        public void close() {
            closeCalled = true;
        }

        @Override
        public void flush() {
            flushCalled = true;
        }
    }

    static String visible(String text) {
        return text.replace("\r", "\\r").replace("\n", "\\n");
    }

    public static void main(String[] args) throws IOException {
        var reader = new StringReader("Xin\nJava!");
        var writer = new StringWriter();

        System.out.println("basicCount=" + reader.transferTo(writer));
        System.out.println("basicText=" + visible(writer.toString()));
        System.out.println("basicEOF=" + (reader.read() == -1));
        System.out.println("secondCount="
                + reader.transferTo(new StringWriter()));

        var partialReader = new StringReader("abcdef");
        System.out.println("firstChar=" + (char) partialReader.read());
        var partialWriter = new StringWriter();
        System.out.println("remainingCount="
                + partialReader.transferTo(partialWriter));
        System.out.println("remainingText=" + partialWriter);

        var prefixed = new StringWriter();
        prefixed.write("prefix:");
        System.out.println("prefixedCount="
                + new StringReader("OK").transferTo(prefixed));
        System.out.println("prefixedText=" + prefixed);

        var emptyTarget = new StringWriter();
        emptyTarget.write("keep");
        System.out.println("emptyCount="
                + new StringReader("").transferTo(emptyTarget));
        System.out.println("emptyText=" + emptyTarget);

        var emojiText = "A🙂B";
        var emojiTarget = new StringWriter();
        long emojiCopied = new StringReader(emojiText)
                .transferTo(emojiTarget);
        System.out.println("unicodeChars=" + emojiText.length());
        System.out.println("unicodeCodePoints="
                + emojiText.codePointCount(0, emojiText.length()));
        System.out.println("unicodeUtf8Bytes="
                + emojiText.getBytes(StandardCharsets.UTF_8).length);
        System.out.println("unicodeCopied=" + emojiCopied);
        System.out.println("unicodeSame="
                + emojiText.equals(emojiTarget.toString()));

        var lineEndings = "a\r\nb\nc";
        var lineTarget = new StringWriter();
        System.out.println("lineEndingsCount="
                + new StringReader(lineEndings).transferTo(lineTarget));
        System.out.println("lineEndingsSame="
                + lineEndings.equals(lineTarget.toString()));

        try (var buffered = new BufferedReader(
                    new StringReader("line1\nline2"));
             var bufferedWriter = new StringWriter()) {
            System.out.println("bufferedCount="
                    + buffered.transferTo(bufferedWriter));
            System.out.println("bufferedText="
                    + visible(bufferedWriter.toString()));
        }

        var observedReader = new ObservedReader("hi");
        var observedWriter = new ObservedWriter();
        System.out.println("trackedCount="
                + observedReader.transferTo(observedWriter));
        System.out.println("readerStillOpen="
                + !observedReader.closeCalled);
        System.out.println("writerStillOpen="
                + !observedWriter.closeCalled);
        System.out.println("writerNotFlushed="
                + !observedWriter.flushCalled);
        observedReader.close();
        observedWriter.close();
        System.out.println("callerClosedBoth="
                + (observedReader.closeCalled
                        && observedWriter.closeCalled));

        try {
            new StringReader("x").transferTo(null);
        } catch (NullPointerException expected) {
            System.out.println("nullRejected=true");
        }

        byte[] sourceBytes = emojiText.getBytes(StandardCharsets.UTF_8);
        try (var in = new ByteArrayInputStream(sourceBytes);
             var out = new ByteArrayOutputStream()) {
            long bytesCopied = in.transferTo(out);
            System.out.println("bytesCopied=" + bytesCopied);
            System.out.println("bytesSame="
                    + Arrays.equals(sourceBytes, out.toByteArray()));
        }
    }
}
```

Compile and run:

```bash
javac --release 17 -encoding UTF-8 ReaderTransferToDemo.java
java ReaderTransferToDemo
```

**Exact stdout:**

```text
basicCount=9
basicText=Xin\nJava!
basicEOF=true
secondCount=0
firstChar=a
remainingCount=5
remainingText=bcdef
prefixedCount=2
prefixedText=prefix:OK
emptyCount=0
emptyText=keep
unicodeChars=4
unicodeCodePoints=3
unicodeUtf8Bytes=6
unicodeCopied=4
unicodeSame=true
lineEndingsCount=6
lineEndingsSame=true
bufferedCount=11
bufferedText=line1\nline2
trackedCount=2
readerStillOpen=true
writerStillOpen=true
writerNotFlushed=true
callerClosedBoth=true
nullRejected=true
bytesCopied=6
bytesSame=true
```

### Explanation of the Groups to Observe

1. The basic string has 9 `char` units; reusing the Reader after EOF yields 0.
2. Reading `a` beforehand results in transferring only the 5 characters `bcdef`.
3. With `StringWriter` already containing `prefix:`, the result is appended; return value 2 counts only `OK`.
4. The string `A🙂B` has 4 `char`s, 3 code points, and 6 UTF-8 bytes.
5. Input containing `\r\n` and `\n` preserves the character sequence; `BufferedReader` can also use `transferTo`.
6. Calling `transferTo` on the tracking classes does not automatically invoke `close` or `flush`. The caller closes both resources afterward.
7. A `null` Writer is rejected with `NullPointerException`.
8. `InputStream.transferTo` yields a byte count of 6, different from the char count of 4.

There are no dependencies on file paths, default charset, Set/Map iteration order, or concurrent scheduling. The program uses an emoji literal in source code and compiles with `-encoding UTF-8`.

## 16. Common Errors and How to Fix Them

### Error A: Wrong call direction

```java
// writer.transferTo(reader); // Writer does not have this API
reader.transferTo(writer); // Correct
```

### Error B: Measuring byte size using the returned `char` count

```java
var text = "A🙂B";
long chars = new StringReader(text).transferTo(new StringWriter()); // 4
int bytes = text.getBytes(StandardCharsets.UTF_8).length;         // 6
```

If you need byte size, measure at the byte layer after the appropriate encoding.

### Error C: Unaware the Reader has already been consumed

```java
var reader = new StringReader("ABC");
reader.read();
// transferTo now transfers only "BC"
```

Create a new Reader or perform a controlled reset when the source supports it.

### Error D: Expecting a second transfer to copy again

After succeeding at EOF, there is no new data left to transfer; `transferTo` does not rewind automatically.

### Error E: Forgetting to close resources

`transferTo` does not close the Reader/Writer; use `try-with-resources` according to the ownership contract.

### Error F: Forgetting to flush when needed

A buffered Writer may not have pushed all data to the destination yet. `transferTo` does not promise automatic flushing; call `flush` when data is needed before the Writer is closed.

### Error G: Using `readLine` and expecting line endings to be preserved

`readLine` does not keep line-ending characters, so the reconstructed string can differ from the input; `transferTo` keeps characters as provided by the Reader.

### Error H: Using Reader/Writer for binary files

Decoding bytes to characters and re-encoding does not guarantee identical bytes; use `Files.copy` or `InputStream.transferTo`.

### Error I: Using an incorrect default charset

If a file is UTF-8 and the reader decodes with the wrong charset, the content is already corrupted before transfer. Use a known charset, e.g., `StandardCharsets.UTF_8`.

### Error J: Believing `IOException` means nothing was written

Some characters may have been written before the failure. You must define a recovery and cleanup policy, not report success from an incomplete destination file.

### Error K: Not bounding long or untrusted sources

`transferTo` transfers until EOF and can block. If you need a quota or cancellation, use a bounded Reader or a controlled loop.

## 17. Practical Checklist

Before calling `reader.transferTo(writer)`:

1. Is the source truly **text**?
2. Is the Reader at the beginning or has it already been partially read/skipped?
3. Do you want to transfer **all remaining content** or only N characters?
4. With which file open mode was the Writer created?
5. Are Input/Output configured with the right charset?
6. Do you need to know the byte count, Unicode code point count, or `char` count?
7. Does the source contain Unicode supplementary characters or combining marks?
8. Must `\r\n` and `\n` be preserved?
9. Who has authority to close the Reader and Writer?
10. Is `try-with-resources` used when owning the resources?
11. Is a flush needed while the Writer remains open?
12. On partial failure, is a temporary file deleted or failure marked appropriately?
13. Is the source extremely large or unknown when EOF will occur?
14. Is there a need for content transformation or size limiting?
15. Have tests checked empty Reader, partially read Reader, UTF-16, and null Writer?

## 18. Exercises and Answers

**Question 1.** What does `new StringReader("Java").transferTo(writer)` return?

**Question 2.** `var r = new StringReader("ABCDE"); r.read(); r.read();` then `r.transferTo(writer)` — how many characters remain to be transferred?

**Question 3.** After `transferTo` completes normally, where is the Reader? Are Reader/Writer closed automatically?

**Question 4.** How many `char`s, code points, and UTF-8 bytes does `"A🙂B"` have? What is the return value of `Reader.transferTo`?

**Question 5.** `StringWriter` already contains `prefix:`; transferring from `"OK"` results in what inside the Writer and what return value?

**Question 6.** If the Reader is already empty, does `transferTo` return 0 or throw an error?

**Question 7.** Why should you not choose Reader/Writer to copy images or ZIP files byte-for-byte?

**Question 8.** What is the difference between `Reader.transferTo` and `InputStream.transferTo`?

**Question 9.** If the Writer is kept open after transfer, when do you need to care about `flush()`?

**Question 10.** Why might `BufferedReader.readLine()` followed by writing back not preserve original line endings?

**Question 11.** Does `IOException` mean no characters have been written?

**Question 12.** If you only want to transfer the first 100 characters, does calling `transferTo` directly on the full source Reader achieve that goal?

**Answers:**

1. `4` `char` units.
2. `3`, only `CDE` remains.
3. At EOF; `transferTo` does not automatically close either resource.
4. 4 `char`s, 3 code points, 6 UTF-8 bytes; returns 4.
5. `prefix:OK`, returns 2.
6. Returns 0; an empty source is a normal case.
7. Reader/Writer decode and encode text, which can alter bytes; use byte APIs or `Files.copy`.
8. Reader/Writer transfer characters since Java 10; InputStream/OutputStream transfer bytes since Java 9.
9. When the Writer needs to push buffered data to the destination before closing, per the specific Writer's contract.
10. `readLine` strips line endings, and reconstructing them can alter original CRLF.
11. No. Errors can occur after a partial transfer.
12. No. `transferTo` consumes all remaining content; you need a bounded source or a read loop with a quota.

## 19. Summary and Authoritative Official Sources

- `Reader.transferTo(Writer)` has existed since **Java 10** and continues to be the standard API on `java.io.Reader`.
- Reads until EOF from the Reader's current position, writes characters in the order read, and returns the number of **`char` units as a `long`**.
- Does not automatically reset the Reader, close the Reader/Writer, normalize characters, or convert line endings.
- Does not promise to flush the Writer, and does not guarantee atomic writes on error.
- `IOException` can occur after partial output; a cleanup policy is required.
- `Reader.transferTo` differs from `InputStream.transferTo` in transferring characters rather than bytes.
- Choose Reader/Writer with an explicit charset when working with text files; use `try-with-resources` according to resource ownership.
- Use a buffered loop when you need a quota, progress reporting, or chunk-by-chunk character processing.

Official Java sources:

1. [Java SE 26 — `java.io.Reader.transferTo(Writer)`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/Reader.html#transferTo(java.io.Writer)): contract for reading to EOF, not closing automatically, character count, null, and IOException.
2. [Java SE 26 — `java.io.Writer`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/Writer.html): `write`, `flush`, and `close`.
3. [Java SE 26 — `InputStream.transferTo(OutputStream)`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/InputStream.html#transferTo(java.io.OutputStream)): byte transfer API.
4. [Java SE 26 — `Files.newBufferedReader`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html#newBufferedReader(java.nio.file.Path,java.nio.charset.Charset)) and [`Files.newBufferedWriter`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html#newBufferedWriter(java.nio.file.Path,java.nio.charset.Charset,java.nio.file.OpenOption...)): text file APIs with charset.
5. [Java SE 26 — `StandardCharsets.UTF_8`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/StandardCharsets.html#UTF_8): standard UTF-8 charset.
