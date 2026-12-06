# Managing Formatter Destinations, Resources, and I/O Errors

## 1. Formatter is more than printf syntax

`java.util.Formatter` formats data according to a format string and writes the result to a destination. This class implements `Appendable`, `Closeable`, and `Flushable`, so it can work with:

- `StringBuilder` or `StringBuffer` to build strings in memory.
- `Writer` to write text with buffering, charset, and files.
- `File` or `OutputStream` through the corresponding constructors.
- `PrintStream`, including `System.out` and `System.err`.
- An `Appendable` implemented by the application itself.

The key point to understand clearly is that **formatting data and writing data are two separate operations**. A valid format string does not guarantee that data was successfully written to a file or terminal. Conversely, formatting errors such as missing arguments or type-incompatible conversions are not I/O errors.

This lesson focuses on choosing the destination, determining who owns resources, choosing charset and locale, closing/flushing at the right time, as well as detecting I/O errors recorded by `Formatter`.

## 2. Choosing a destination by purpose

| Destination | Suitable use case | Resource notes |
| --- | --- | --- |
| `StringBuilder` | Building a string to return, test, or assemble content before writing | No I/O; closing Formatter does not clear builder content |
| `Writer` | Writing text with an explicitly specified charset | If Writer implements Closeable, closing Formatter will close Writer |
| `BufferedWriter` | Writing files or text streams with buffering | Flush/close to push remaining buffered data |
| `File`/`Path` | Writing reports, file-exported logs, or text content | Explicitly choose charset and create, overwrite, or append policy |
| `OutputStream` | Writing through a byte stream | Formatter encodes characters to bytes using the chosen charset |
| `PrintStream` | Printing to console or a stream with System.out-like semantics | PrintStream stores errors internally; use checkError() |
| Custom `Appendable` | Writing to an application-controlled destination | May throw IOException; Formatter records error via ioException() |

Constructors without a destination use an internal string buffer:

```java
import java.util.Formatter;
import java.util.Locale;

Formatter formatter = new Formatter(Locale.ROOT);
formatter.format("id=%d, amount=%.2f%n", 17, 1250.5);
String text = formatter.toString();
formatter.close();
```

In this case, `toString()` returns the formatted content. There is no file or stream to flush. Still, after closing, do not continue calling format on that Formatter.

## 3. Distinguishing charset and locale

Charset and locale solve two independent problems:

- **Charset** determines how characters are encoded into bytes when writing to a file or stream.
- **Locale** determines how certain values are presented, such as decimal separators, grouping separators, month names, and some date/time forms.

For example, the same value `12345.67` can be presented differently by locale:

```java
import java.util.Formatter;
import java.util.Locale;

StringBuilder vietnamese = new StringBuilder();
try (Formatter formatter =
        new Formatter(vietnamese, Locale.forLanguageTag("vi-VN"))) {
    formatter.format("%,.2f", 12345.67);
}

StringBuilder stable = new StringBuilder();
try (Formatter formatter = new Formatter(stable, Locale.ROOT)) {
    formatter.format("%,.2f", 12345.67);
}
```

When creating files or machine-readable data, specify UTF-8 charset and a stable locale such as `Locale.ROOT` so results do not depend on the running machine's configuration. When displaying to users, choose a locale matching the language and regional conventions.

Locale does not replace charset. Choosing `Locale.forLanguageTag("vi-VN")` does not automatically make the file UTF-8; charset must still be configured on the Writer or OutputStream.

### 3.1. Choosing locale explicitly per format call

You can set locale when creating Formatter:

```java
Formatter formatter = new Formatter(destination, Locale.ROOT);
```

Or pass locale to a single format call:

```java
formatter.format(Locale.US, "%,.2f", 12345.67);
```

For machine-readable reports, fixed-format logs, or exchange data, avoid relying on the JVM's default locale. If a format string is used to generate data parsed by another program, decimal and grouping conventions must be stable.

## 4. Managing resource ownership and lifecycle

`Formatter.close()` closes the Formatter. If the destination implements `Closeable`, Formatter also calls close on that destination. Closing Formatter also flushes remaining content. If the destination is not Closeable, Formatter has no external resource to close.

`flush()` pushes buffered data down to the destination if the destination implements `Flushable`. Not every Appendable has flush or close.

| Operation | Effect |
| --- | --- |
| `format(...)` / `printf(...)` | Formats and appends content to destination |
| `flush()` | Requests destination to flush if supported |
| `close()` | Flushes, closes destination if Closeable, then closes Formatter |
| `out()` | Returns the Appendable receiving content |
| `ioException()` | Returns the most recent IOException thrown by destination and recorded by Formatter |

If Formatter is created over a Writer that another class still needs to use, do not close Formatter prematurely because doing so will close the Writer. Clearly identify a single resource owner and let that owner decide when to close.

After Formatter has been closed, subsequent formatting operations may throw `FormatterClosedException`. Calling close multiple times does not reopen Formatter.

## 5. Writing files with UTF-8 and checking I/O errors

When writing files, create a Writer using `Files.newBufferedWriter` to control charset and file open options. Then pass the Writer into Formatter.

Example of writing a text report:

```java
import java.io.IOException;
import java.io.Writer;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Formatter;
import java.util.List;
import java.util.Locale;

public final class ReportWriter {
    public static void write(Path path, List<ReportRow> rows)
            throws IOException {
        Writer writer = Files.newBufferedWriter(
                path,
                StandardCharsets.UTF_8,
                StandardOpenOption.CREATE,
                StandardOpenOption.TRUNCATE_EXISTING,
                StandardOpenOption.WRITE);

        Formatter formatter = new Formatter(writer, Locale.ROOT);
        try {
            formatter.format("BÁO CÁO%n");
            formatter.format("%-8s | %-24s | %12s%n",
                    "ID", "Tên", "Số tiền");
            formatter.format("%s%n", "------------------------------------------------");

            for (ReportRow row : rows) {
                formatter.format("%-8d | %-24s | %,12.2f%n",
                        row.getId(),
                        row.getName(),
                        row.getAmount());
            }
        } finally {
            // Đóng Formatter cũng đóng Writer bên dưới.
            formatter.close();
        }

        // Kiểm tra cả lỗi append trong lúc format và lỗi khi close/flush.
        IOException ioFailure = formatter.ioException();
        if (ioFailure != null) {
            throw ioFailure;
        }
    }
}
```

`ReportRow` in the example is an application data type with getters `getId()`, `getName()`, and `getAmount()`. `Files.newBufferedWriter` may throw IOException immediately when opening the file. I/O errors occurring while Formatter writes or closes the Writer are checked after closing via `ioException()`.

The example uses `TRUNCATE_EXISTING`, so old file content will be replaced. If appending content is needed, use `StandardOpenOption.CREATE`, `StandardOpenOption.APPEND`, and `StandardOpenOption.WRITE`; when appending, the application must explicitly define record separators and avoid two writers appending concurrently without protocol.

### 5.1. Why not just use try-with-resources and finish?

`Formatter` does not propagate IOException from the destination directly out of each `format()` call. It stores the error in `ioException()`. Therefore, if you only close Formatter in try-with-resources and ignore ioException, the application might not know the file write failed.

The pattern above retains the Formatter reference after closing to read ioException. If using try-with-resources is needed, you can declare the Formatter variable outside, close it in the resource management block, and check the error after the block exits. The key is checking after close to cover flush/close errors as well.

## 6. Understanding Formatter.ioException() properly

Formatter's formatting methods do not declare throwing IOException. When the destination Appendable throws IOException during append, Formatter records that error and lets the program query it with:

```java
IOException failure = formatter.ioException();
if (failure != null) {
    // Ghi nhận, truyền tiếp hoặc xử lý lỗi I/O.
}
```

`ioException()` returns the most recent recorded IOException, or null if no I/O error has been recorded. This is a post-operation inspection mechanism; it does not replace checking format errors.

This is the most recent error info, not an error counter or per-write acknowledgment mechanism. Reading `ioException()` does not clear the stored error. If the result is non-null, treat that write session as failed, halt or terminate the output flow per application policy, and handle the error; do not treat subsequent format calls as having recovered merely because they do not throw exceptions.

Points to remember:

- `format()` can keep returning the Formatter even after the destination has encountered an I/O error.
- Read `ioException()` after finishing writing and after flush/close.
- If the destination is a Writer, flush or close errors can also be recorded.
- If the destination is a StringBuilder, there are no normal I/O errors to query.
- If the destination is a PrintStream, check `PrintStream.checkError()` because PrintStream stores errors via its own mechanism and does not propagate IOException outward through append.

Do not treat `formatter.format(...)` returning normally as proof that the file was successfully written.

## 7. Distinguishing I/O errors and formatting errors

The two error groups need to be handled separately:

| Error type | Example | How to detect |
| --- | --- | --- |
| I/O | File system out of space, destination closed, device or stream error | `Formatter.ioException()`; for PrintStream use `checkError()` |
| Format | Missing argument, type-incompatible conversion, invalid format specifier | Unchecked exception under `IllegalFormatException` |
| Lifecycle | Calling format after Formatter is closed | `FormatterClosedException` |
| Destination init | Unable to open file or invalid charset in corresponding constructor | Exception from constructor or `Files.newBufferedWriter` |

Format error example:

```java
import java.util.Formatter;
import java.util.IllegalFormatException;
import java.util.Locale;

Formatter formatter = new Formatter(new StringBuilder(), Locale.ROOT);
try {
    formatter.format("count=%d", "not-a-number");
} catch (IllegalFormatException e) {
    // Format string không tương thích với kiểu đối số.
} finally {
    formatter.close();
}
```

Formatting errors are programming bugs or input data failing to meet the format contract. Do not check for them with ioException. Common subclasses include `IllegalFormatConversionException`, `MissingFormatArgumentException`, `UnknownFormatConversionException`, and `DuplicateFormatFlagsException`.

If a format string fails after partial content has been written, the destination may already contain partial output. For reports requiring all-or-nothing file replacement, format into a buffer first, verify success, write to a temporary file, and then replace the target file with an appropriate move operation.

## 8. Writing to console with printf and PrintStream.checkError()

`System.out.printf()` and `System.err.printf()` are convenient for console output:

```java
import java.util.Locale;

System.out.printf(Locale.ROOT,
        "processed=%d, rate=%.2f%n", 120, 98.75);
if (System.out.checkError()) {
    // Console/PrintStream đã ghi nhận lỗi output.
}
```

PrintStream's `printf()` returns the PrintStream itself so calls can be chained. However, PrintStream does not throw IOException the way Writer does; it records an internal error state. `checkError()` flushes the stream and returns true if the stream has encountered an error.

Therefore, when Formatter writes to a PrintStream, `formatter.ioException()` is not a reliable mechanism for detecting PrintStream errors. Check via `checkError()` on the original PrintStream.

Do not use System.out as the place to write machine-readable data if the application also prints logs or other messages to the same stream. Mixing diagnostic output with structured output makes it hard for consumers to parse.

## 9. Does flush need to be called after every format?

Normally there is no need to call `flush()` after every `format()`. With BufferedWriter, flushing too frequently reduces buffer efficiency and increases low-level write calls.

Flush when:

- Partial output needs to be read immediately by another process.
- Writing interactive logs/console output needing early visibility.
- Handing off the stream to another component according to an explicit protocol.
- Ending a long write phase while the resource remains open.

At the end of the lifecycle, `close()` already flushes before closing the destination. If the stream does not need to be shared and writing is finished, closing the resource at the right time is usually enough.

Do not confuse flush with guaranteeing data is durable on storage media. `flush()` pushes data out of the Writer/stream buffer per its contract; file-system-level durability requirements may need dedicated APIs like `FileChannel.force()` and corresponding storage design.

## 10. Appendable, Writer, and custom destinations

`Formatter` works with `Appendable`, an abstraction providing append methods. Writer, StringBuilder, and StringBuffer are familiar implementations.

A custom Appendable can write to a custom destination. If append throws IOException, Formatter stores the error for querying:

```java
import java.io.IOException;
import java.util.Formatter;
import java.util.Locale;

final class FailingAppendable implements Appendable {
    @Override
    public Appendable append(CharSequence value) throws IOException {
        throw new IOException("destination unavailable");
    }

    @Override
    public Appendable append(CharSequence value, int start, int end)
            throws IOException {
        throw new IOException("destination unavailable");
    }

    @Override
    public Appendable append(char value) throws IOException {
        throw new IOException("destination unavailable");
    }
}

Formatter formatter = new Formatter(new FailingAppendable(), Locale.ROOT);
formatter.format("status=%s", "ready");
IOException failure = formatter.ioException();
formatter.close();
```

This example illustrates the error-recording mechanism. In real code, check ioException after finishing and closing Formatter. If a custom destination holds closeable resources, have it also implement Closeable or Flushable when semantics match; Formatter only invokes lifecycle operations supported by the destination.

## 11. Is Formatter safe for multi-threaded use?

`Formatter` is not guaranteed to be thread-safe. Do not share the same instance across multiple threads and call format concurrently. Content can interleave, locale/format context may not behave as expected, and I/O error state becomes hard to attribute to individual tasks.

Safer options:

- Create a separate Formatter for each task or buffer.
- If multiple threads must write to the same destination, use a synchronization mechanism wrapping the entire record, not just individual format calls.
- Use a queue and a dedicated writer thread if high-volume output needs serialization.
- For application logging, prefer a logging framework managing concurrency, buffering, rotation, and error handling.

Example synchronizing a single record:

```java
private final Object outputLock = new Object();
private final Formatter formatter = new Formatter(sharedWriter, Locale.ROOT);

public void writeRecord(long id, String name) {
    synchronized (outputLock) {
        formatter.format("%d | %s%n", id, name);
        formatter.flush();
        IOException failure = formatter.ioException();
        if (failure != null) {
            reportWriteFailure(failure);
        }
    }
}
```

The example only illustrates protecting both the formatting operation and error checking. In real applications, establish a policy to close Formatter/Writer at the lifecycle owner; do not close a shared stream after every record.

## 12. Stable formatting for reports and machine-readable data

Format specifiers typically take the form:

```text
%[argument_index$][flags][width][.precision]conversion
```

Some common conversions:

| Specifier | Meaning |
| --- | --- |
| `%s` | String representation |
| `%d` | Decimal integer |
| `%f` | Floating-point number in decimal form |
| `%.2f` | Floating-point number with two digits after the decimal point |
| `%,d` | Integer with locale-specific grouping separator |
| `%tF` | ISO date format yyyy-MM-dd |
| `%tT` | Time format HH:mm:ss |
| `%n` | Platform-specific newline character |

`%n` is suitable for cross-platform text lines. If a data protocol requires specific newline bytes, specify them explicitly rather than relying on the operating system's line separator.

For machine-readable data:

- Use fixed format strings; never concatenate user data directly into format strings.
- Choose an explicit locale so decimal points and grouping do not vary by machine.
- Choose an explicit charset, usually UTF-8.
- Define escaping for delimiters, newlines, and control characters if producing CSV/TSV or exchange formats.
- Do not treat Formatter as a CSV/JSON encoder; those formats have their own escaping rules.

## 13. When to use Formatter, printf, or String.format?

| API | Use when | Characteristics |
| --- | --- | --- |
| `Formatter` | Need control over destination, locale, and lifecycle | Works with Appendable, supports flush/close and ioException |
| `PrintStream.printf` | Printing directly to console/PrintStream | Convenient, but check errors using checkError |
| `String.format` | Only need to produce a formatted string | Returns String, does not manage files or streams |
| `StringBuilder` + `Formatter` | Building content in memory then processing further | No I/O errors during the step of formatting into builder |

If you only need to create a string, `String.format(Locale.ROOT, ...)` is usually simple. If you need to write continuously to a Writer or file, Formatter allows reusing the destination and managing lifecycle. If console output is needed, printf is more readable but still requires error checking when output matters.

## 14. Common mistakes

| Mistake | Consequence | How to handle |
| --- | --- | --- |
| Not calling close() | Writer or file descriptor may remain open; buffers not flushed | Close Formatter at the resource owner |
| Forgetting to check ioException() | File write may fail yet application still reports success | Check after writing and closing |
| Using ioException() to check PrintStream | PrintStream keeps errors internally, does not necessarily propagate IOException to Formatter | Call PrintStream.checkError() |
| Confusing charset with locale | File may have wrong encoding or numbers display unstably | Choose UTF-8 and locale separately |
| Using default locale for machine-readable data | Decimal/grouping separators depend on environment | Use Locale.ROOT or protocol-stipulated locale |
| Sharing Formatter across multiple threads | Output may interleave, errors hard to trace | One Formatter per thread or synchronize whole record |
| Closing Formatter over a shared Writer | Other components can no longer write | Define ownership and only close at the lifecycle owner |
| Calling flush after every format | Increases I/O overhead and reduces buffer efficiency | Flush at boundaries where output must be observed |
| Thinking flush guarantees data durability on disk | Writer flush is not equivalent to forcing to storage | Use appropriate durability APIs if required |
| Using Formatter to build CSV/JSON directly | Does not auto-escape delimiters, quotes, or newlines | Use format-specific libraries/encoders |
| Taking format string directly from input | May have invalid specifiers or cause runtime errors | Keep format string fixed and pass input as argument |
| Overwriting a file unintentionally | Old content gets truncated | Explicitly choose APPEND or TRUNCATE_EXISTING |

## 15. Self-check exercises

### Exercise 1: Choosing a destination

A method only needs to return a formatted report string. Is it necessary to open a Writer and File?

**Answer:** No. Use String.format or Formatter over StringBuilder. Only open Writer/File when needing to write outside memory.

### Exercise 2: Charset and locale

Does setting Locale.ROOT guarantee the file is UTF-8 encoded?

**Answer:** No. Locale controls how values are presented; charset must be configured separately on the Writer or OutputStream.

### Exercise 3: Checking file errors

Why not just catch IOException around formatter.format()?

**Answer:** Formatter records IOException from Appendable into ioException() instead of declaring it directly on format. Check after writing and after close/flush.

### Exercise 4: PrintStream

Formatter writes to System.out. Should you check formatter.ioException() or System.out.checkError()?

**Answer:** Use System.out.checkError(). PrintStream stores internal error state instead of propagating IOException outward like Writer.

### Exercise 5: Ownership

A Formatter is created from a Writer that another component still uses. What can calling formatter.close() affect?

**Answer:** If Writer implements Closeable, Formatter will close the Writer. Agree on resource ownership and only close at the proper lifecycle owner.

### Exercise 6: Format exception

formatter.format("%d", "abc") fails. Should you check ioException() to find the cause?

**Answer:** No. This is an unchecked format error, belonging to IllegalFormatException, not an IOException from the destination.

### Exercise 7: Thread safety

Multiple workers need to write lines to the same Formatter. Is synchronizing only the format() call enough if another thread might close Formatter afterward?

**Answer:** No. Both ownership and lifecycle must be synchronized, guarding the entire per-record write operation and only closing when no writers remain in use.

### Exercise 8: Append or truncate

A report file needs to preserve old content and append new records. Which options should be used when creating the Writer?

**Answer:** Use CREATE, APPEND, and WRITE. If TRUNCATE_EXISTING is used, old file content will be erased upon opening.

## 16. Reference documentation

- [Java SE 25 API — Formatter](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Formatter.html): constructors, format, locale, close, flush, and ioException().
- [Java SE 25 API — Appendable](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Appendable.html): append contract and IOException.
- [Java SE 25 API — PrintStream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/PrintStream.html): printf and checkError().
- [Java SE 25 API — Files.newBufferedWriter](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html): creating a Writer with charset and open options.
- [Java SE 25 API — StandardCharsets](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/StandardCharsets.html): standard charsets such as UTF-8.
- [Java SE 25 API — IllegalFormatException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/IllegalFormatException.html): format string and argument error group.

**Takeaway:** Formatter writes to an Appendable and can flush/close the destination if supported. Choose charset and locale separately, clearly identify who owns the Writer, check ioException() after closing when writing files, and use PrintStream.checkError() when writing to console. Formatting errors belong to IllegalFormatException and must be handled separately from I/O errors.
