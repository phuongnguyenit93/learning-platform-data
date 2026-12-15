# Distinguishing the Charsets of `System.in`, `System.out`, `System.err`, and the Default Charset When Working with Terminals

## 1. Why Must You Distinguish These Charsets?

A Java program can run in an interactive terminal, IDE, test runner, CI, container, background service, or a pipeline with redirected input/output. In those environments, bytes entering and leaving the process may be interpreted using different charsets.

Since **JDK 18**, under **JEP 400**, UTF-8 is the typical default charset for Java SE APIs that depend on the default charset. However, the three standard streams `System.in`, `System.out`, and `System.err` **do not use `Charset.defaultCharset()`**. They have their own encodings:

- `stdin.encoding` for `System.in`.
- `stdout.encoding` for `System.out`.
- `stderr.encoding` for `System.err`.

These values are set by the JDK based on the platform and user environment; they can differ from `file.encoding`, `native.encoding`, and `Charset.defaultCharset()`.

This lesson belongs to the **UTF-8 by Default** chapter of `JAVA_VERSION_JAVA18`. Its goal is to understand accurately how bytes are converted into characters on input, how characters are encoded into bytes on output, and how to make programs behave properly both with and without a terminal.

## 2. Four Concepts to Keep Separate

### 2.1. The JVM's Default Charset

`Charset.defaultCharset()` returns the default charset chosen by the JVM. In standard configurations on JDK 18 and later, the result is UTF-8.

Many APIs use this charset if the caller omits a charset, such as:

- `new String(bytes)`.
- `text.getBytes()`.
- `new InputStreamReader(inputStream)`.
- `new OutputStreamWriter(outputStream)`.
- Certain constructors of `FileReader`, `FileWriter`, `Scanner`, `Formatter`, and `PrintStream`.

This default charset serves regular byte–character APIs. It does not automatically govern the encoding of standard streams.

### 2.2. Charsets of Standard Streams

| Stream | API data type | Encoding property |
| --- | --- | --- |
| `System.in` | `InputStream` — input bytes | `stdin.encoding` |
| `System.out` | `PrintStream` — characters encoded to output bytes | `stdout.encoding` |
| `System.err` | `PrintStream` — characters encoded to error output bytes | `stderr.encoding` |

`System.in` is a byte stream. It has no `charset()` method and does not automatically turn bytes into `String`s. The application must wrap it with `InputStreamReader`, `Scanner`, or another character-reading API and choose the right charset.

`System.out` and `System.err` are `PrintStream`s. They accept strings/characters and encode them to bytes using the charset bound to each stream. Since Java 18, you can call `PrintStream.charset()` to inspect a `PrintStream`'s charset.

### 2.3. Charset of the Console

If the JVM has an interactive console, `System.console()` returns a `Console` object. Reading and writing through `Console` use two corresponding encodings:

- Read: `stdin.encoding`.
- Write: `stdout.encoding`.

`Console.charset()` returns the charset used for console write operations. This method has existed since **JDK 17**; it remains available on Java 18 and modern JDKs.

### 2.4. Data Flow Diagram

```mermaid
flowchart LR
    A["Keyboard / file / pipe"] --> B["System.in<br/>byte"]
    B -->|"decode: stdin.encoding"| C["Reader / Scanner<br/>String"]
    C --> D["Processing in Java"]
    D --> E["System.out<br/>PrintStream"]
    D --> F["System.err<br/>PrintStream"]
    E -->|"encode: stdout.encoding"| G["Terminal / file / pipe"]
    F -->|"encode: stderr.encoding"| H["Terminal / file / pipe"]
```

The diagram emphasizes that charsets are chosen at byte–character boundaries. Inside the application, data is already Java strings; when emitted through a stream, it is encoded back to bytes according to the destination stream's charset.

## 3. JEP 400 Does Not Change Standard Stream Charsets

JEP 400 standardizes the default charset of default-charset-dependent APIs to UTF-8 starting in JDK 18. Yet Java documentation clearly specifies that standard streams do not use the default charset.

For example, in one environment you might observe:

```text
Charset.defaultCharset() = UTF-8
stdin.encoding           = windows-1258
stdout.encoding          = windows-1258
stderr.encoding          = windows-1258
```

These values are illustrative only; actual values depend on the platform, terminal, and how the process was launched. The key takeaway is that a UTF-8 default charset does not imply the three standard streams also automatically use UTF-8.

This explains why:

- `new String(bytes)` may decode with UTF-8.
- `new InputStreamReader(System.in)` also uses the default charset if no charset is passed, which can **differ** from the actual encoding of standard input.
- `System.out.println(text)` uses `System.out`'s charset, not implicitly `Charset.defaultCharset()`.
- `System.err.println(text)` uses `System.err`'s charset, which can differ from both stdout and the default charset.

**Do not treat text displaying properly on a terminal as proof that all files or payloads in the application are UTF-8.** Each data boundary must follow its own encoding contract.

## 4. Checking the Charsets of Standard Streams

### 4.1. Reading System Properties

You can inspect the default charset and the three standard stream properties:

```java
import java.nio.charset.Charset;

public class StandardStreamCharsets {
    public static void main(String[] args) {
        System.out.println("default = "
                + Charset.defaultCharset().name());

        System.out.println("stdin.encoding = "
                + System.getProperty("stdin.encoding"));
        System.out.println("stdout.encoding = "
                + System.getProperty("stdout.encoding"));
        System.out.println("stderr.encoding = "
                + System.getProperty("stderr.encoding"));
    }
}
```

Standard stream properties are set by the JDK according to the platform and user environment. Do not hard-code a value like Windows-1258 or UTF-8 in logic merely because you observed it on a developer machine.

### 4.2. Directly Inspecting the Charset of Print Streams

Since Java 18, `PrintStream.charset()` returns the charset used by that `PrintStream` instance:

```java
import java.nio.charset.Charset;

System.out.println("default = "
        + Charset.defaultCharset().name());
System.out.println("System.out = "
        + System.out.charset().name());
System.err.println("System.err = "
        + System.err.charset().name());
```

`System.out.charset()` and `System.err.charset()` let you inspect the actual charset of the two print streams. Because this API was introduced in Java 18, it directly illustrates this release's topic.

`System.in` has no equivalent API because it is merely a byte stream. To decode input data, the application must choose a charset and create a corresponding reader or scanner.

### 4.3. Checking the Console Charset When a Console Exists

`System.console()` can return `null` if the process has no interactive console. When a console exists, `Console.charset()` returns the charset used for write operations:

```java
import java.io.Console;

Console console = System.console();

if (console != null) {
    System.out.println("Console output = "
            + console.charset().name());
} else {
    System.out.println("No interactive console");
}
```

`Console.charset()` was introduced in JDK 17 and on modern JDKs returns the charset used for write operations. Reading via `Console` uses `stdin.encoding`, while writing uses `stdout.encoding`. These two values usually match on interactive terminals, but must not be assumed always identical.

## 5. Reading `System.in` with the Right Charset

### 5.1. `System.in` Is a Byte Stream

`System.in` has type `InputStream`. When reading text, bytes must be converted to characters by a decoder.

Avoid writing:

```java
var reader = new java.io.InputStreamReader(System.in);
```

if you have not verified that the input source actually uses the default charset. That constructor uses `Charset.defaultCharset()`, whereas Java documentation recommends using the encoding specified by `stdin.encoding` for standard input.

Reading using standard input's charset:

```java
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.Charset;

String inputEncoding = System.getProperty("stdin.encoding");
if (inputEncoding == null) {
    throw new IllegalStateException(
            "Runtime does not provide stdin.encoding");
}

Charset inputCharset = Charset.forName(inputEncoding);
BufferedReader reader = new BufferedReader(
        new InputStreamReader(System.in, inputCharset));

String line = reader.readLine();
```

The example checks for `null` to avoid passing an empty or missing charset name to the constructor. In an application with its own input contract, pass the contract's charset instead of relying on standard input's property.

**Once `System.in` is wrapped, continue reading through that wrapper.** Do not mix reading from `reader` with reading directly from `System.in`; the wrapper may buffer bytes past the returned characters, causing undefined behavior on subsequent reads.

### 5.2. If the Input Contract Specifies UTF-8

When a program is designed to receive UTF-8 via a pipe or stdin, you can specify UTF-8 directly:

```java
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;

BufferedReader reader = new BufferedReader(
        new InputStreamReader(System.in, StandardCharsets.UTF_8));

String line = reader.readLine();
```

This code is correct when the input producer sends UTF-8. It is not automatically correct for every terminal or pipeline; the charset must match the actual bytes fed into the process.

### 5.3. Using `Scanner`

If you want to tokenize or read line by line, `Scanner` also has a constructor accepting a charset:

```java
import java.nio.charset.Charset;
import java.util.Scanner;

String inputEncoding = System.getProperty("stdin.encoding");
if (inputEncoding == null) {
    throw new IllegalStateException("Missing stdin.encoding");
}

try (Scanner scanner =
        new Scanner(System.in, Charset.forName(inputEncoding))) {
    while (scanner.hasNextLine()) {
        String line = scanner.nextLine();
        System.out.println("Received: " + line);
    }
}
```

This example is meant for a program that owns the entire stdin reading lifecycle. Closing the scanner also closes the underlying input stream; if other components still need `System.in`, manage the wrapper lifecycle at the application level and avoid closing prematurely.

## 6. Writing to `System.out` and `System.err`

### 6.1. Each Stream Uses Its Own Encoding

`System.out` and `System.err` are two independent `PrintStream`s. `System.out` is typically used for primary results; `System.err` is typically used for errors or diagnostic messages that must be tracked separately even when stdout is redirected.

```java
System.out.println("Kết quả: hoàn tất");
System.err.println("Cảnh báo: có bản ghi bị bỏ qua");
```

When the shell redirects:

```bash
java App > result.txt 2> error.txt
```

bytes written to `result.txt` are encoded using `System.out`'s charset; bytes written to `error.txt` are encoded using `System.err`'s charset. The program consuming those files must know their respective encodings. Do not assume both files are UTF-8 simply because the JVM's default charset is UTF-8.

If the shell merges both streams:

```bash
java App > all.log 2>&1
```

both stdout and stderr go to the redirected target. If the two streams are configured with different charsets, the resulting file can contain byte segments in two different encodings. When a unified log is needed, configure or use a logging system with a single well-defined encoding.

### 6.2. `System.out.println` Does Not Automatically Use the Default Charset

`PrintStream` already has its own charset assigned when initialized by the JVM. Since Java 18, you can inspect that charset:

```java
System.out.println("Output charset = "
        + System.out.charset().name());
System.err.println("Error charset = "
        + System.err.charset().name());
```

If you need to create a UTF-8 file, use a file API with an explicit charset instead of relying on `System.out` configured for the terminal environment:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Files.writeString(
        Path.of("report.txt"),
        "Báo cáo tiếng Việt",
        StandardCharsets.UTF_8);
```

### 6.3. Be Careful When Wrapping `System.out` Yourself

`new OutputStreamWriter(System.out)` does not automatically inspect `System.out`'s charset. The charset-less constructor uses the JVM's default charset, which can differ from the charset `System.out` uses.

If you have a reason to wrap an output stream, pass the charset matching the destination, such as the print stream's charset:

```java
import java.io.OutputStreamWriter;
import java.io.Writer;
import java.nio.charset.Charset;

Charset outputCharset = System.out.charset();
Writer writer = new OutputStreamWriter(System.out, outputCharset);

writer.write("Xin chào terminal");
writer.write(System.lineSeparator());
writer.flush();
```

Once using this writer, avoid interleaving writes with `System.out`, as the two classes have separate buffers and synchronization. For ordinary output, using `System.out.print/println` directly is usually simpler.

## 7. `Console` Charset and the No-Console Case

`System.console()` returns a `Console` if the JVM has an interactive console; otherwise, it returns `null`. The no-console case is common when running in an IDE, test runner, background service, CI, or when standard streams are redirected.

When a console exists:

- `console.readLine()` and `console.readPassword()` use the `stdin.encoding` input charset.
- `console.printf()`, `console.format()`, and `console.writer()` use the `stdout.encoding` output charset.
- `console.charset()` returns the charset used for write operations.

Example:

```java
import java.io.Console;

Console console = System.console();

if (console == null) {
    System.err.println("No interactive console.");
    return;
}

String name = console.readLine("Tên của bạn: ");
if (name != null) {
    console.printf("Xin chào, %s!%n", name);
}
```

Having no console **does not mean having no standard streams**. `System.in`, `System.out`, and `System.err` can still connect to files, pipes, or other sources/destinations. When `console` is `null`, the application must determine input/output charsets from those sources'/destinations' contracts.

For interactive passwords, use `Console.readPassword()` only when a console is available. Do not replace it with `Scanner(System.in)` if characters must be hidden during entry, because a regular scanner does not disable echo.

## 8. How Can Standard Stream Properties Be Configured?

Current Java documentation permits launching the JVM with standard stream properties set to UTF-8:

```bash
java -Dstdin.encoding=UTF-8 -Dstdout.encoding=UTF-8 -Dstderr.encoding=UTF-8 -jar app.jar
```

This is a single-line command usable in Windows Command Prompt, PowerShell, Linux, and macOS; if split across multiple lines, the line-continuation character depends on the shell.

Under Java's contract, the JVM can be launched with these properties set to `UTF-8`. Setting them to other values leads to unspecified behavior; do not use them as a portable mechanism to arbitrarily force Windows-1258, ISO-8859-1, or other charsets.

These properties must also be passed during JVM startup. Calling `System.setProperty("stdout.encoding", "UTF-8")` after streams have been initialized does not guarantee changing `System.out`'s charset.

If only a single file or protocol requires a specific encoding, pass the charset directly to the corresponding API instead of altering standard stream settings.

## 9. Quick Comparison of APIs and Charsets

| API | Charset used | Notes |
| --- | --- | --- |
| `Charset.defaultCharset()` | JVM default charset | Typically UTF-8 from JDK 18+ |
| `new InputStreamReader(System.in)` | Default charset | May not match `stdin.encoding` |
| `new InputStreamReader(System.in, Charset)` | Passed charset | Use `stdin.encoding` or the input contract's charset |
| `new Scanner(System.in)` | Default charset | Prefer passing an explicit charset for stdin |
| `System.out` | `stdout.encoding` | `PrintStream` has its own charset |
| `System.err` | `stderr.encoding` | May differ from stdout |
| `System.out.charset()` | Print stream's charset | Available since Java 18 |
| `System.err.charset()` | Print stream's charset | Available since Java 18 |
| `Console.charset()` | Console write charset | Available since Java 17; usually follows `stdout.encoding` |
| `Files.readString(path)` | Fixed UTF-8 by API contract | Independent of default charset or stream encodings |

## 10. Combined Example Inspecting All Three Streams

The following program displays the default charset, the charsets of the two output streams, and the input stream property. If a console is present, it also displays the console's write charset:

```java
import java.io.Console;
import java.nio.charset.Charset;

public class TerminalEncodingProbe {
    public static void main(String[] args) {
        System.out.println("default = "
                + Charset.defaultCharset().name());

        System.out.println("stdin.encoding = "
                + System.getProperty("stdin.encoding"));
        System.out.println("stdout.encoding = "
                + System.getProperty("stdout.encoding"));
        System.out.println("stderr.encoding = "
                + System.getProperty("stderr.encoding"));

        System.out.println("System.out.charset = "
                + System.out.charset().name());
        System.err.println("System.err.charset = "
                + System.err.charset().name());

        Console console = System.console();
        if (console != null) {
            System.out.println("Console.charset = "
                    + console.charset().name());
        } else {
            System.out.println("Console = unavailable");
        }
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 TerminalEncodingProbe.java
java TerminalEncodingProbe
```

Try running with redirection:

```bash
java TerminalEncodingProbe < input.txt > output.txt 2> error.txt
```

When reading the output, do not assume the output file is UTF-8. Check the `stdout.encoding` value and the receiving target's charset. If a pipeline contract specifies UTF-8, you can launch the JVM with `-Dstdout.encoding=UTF-8` or explicitly write UTF-8 payloads via separate file/stream APIs.

## 11. Common Mistakes

1. **Equating `Charset.defaultCharset()` with the terminal's encoding.** JEP 400 does not change standard stream charsets.
2. **Using `new InputStreamReader(System.in)` without checking `stdin.encoding`.** That constructor uses the default charset, not necessarily the input's charset.
3. **Assuming `System.in` returns strings on its own.** It is a byte stream; the application must decode bytes.
4. **Assuming stdout and stderr always share the same encoding.** The two streams have separate properties.
5. **Using `System.out.charset()` to decode input.** That is an output stream's charset; input uses `stdin.encoding`.
6. **Using `Console.charset()` as the read charset.** The method returns the charset for console write operations.
7. **Assuming `System.console() == null` means there is no stdin/stdout.** Standard streams can still connect to files or pipes.
8. **Creating a writer wrapping `System.out` without passing a charset.** `OutputStreamWriter` does not automatically pick up the underlying `PrintStream`'s charset.
9. **Calling `System.setProperty` after startup to change stream encodings.** The streams are already initialized; changing properties does not guarantee reconfiguring streams.
10. **Assuming redirection always produces UTF-8 files.** Bytes are written in the stream's encoding; consumers of the file must know the actual encoding.

## 12. Self-Check Exercises

**Exercise 1.** JDK 18+ has `Charset.defaultCharset()` as UTF-8. Does that mean `System.out` must also use UTF-8?

*Answer:* No. `System.out` uses `stdout.encoding`. This charset is configured separately by the platform and environment and may differ from the default charset.

**Exercise 2.** `System.in` has type `InputStream`. To read Vietnamese text, which charset should be used?

*Answer:* Use `stdin.encoding` per Java documentation for standard input, or the charset explicitly specified by the data source's contract. Do not blindly default to `Charset.defaultCharset()`.

**Exercise 3.** Must `System.out.charset()` and `System.err.charset()` necessarily be the same?

*Answer:* No. They are two separate print streams following `stdout.encoding` and `stderr.encoding` respectively.

**Exercise 4.** When `System.console()` returns `null`, can the program still write output?

*Answer:* Yes. `System.out` and `System.err` can still be connected to files, pipes, or host-provided targets. Only the `Console` API is unavailable.

**Exercise 5.** Why might `new OutputStreamWriter(System.out)` write corrupted Vietnamese text even though `System.out.println()` displays properly?

*Answer:* `OutputStreamWriter` without a charset uses the JVM's default charset; `System.out` uses `stdout.encoding`. If those two charsets differ, bytes produced by the writer may not match the receiving target.

**Exercise 6.** Can you set `-Dstdout.encoding=windows-1258` to force the output stream to use Windows-1258 across all JDKs?

*Answer:* No. Java documentation permits setting standard stream properties to UTF-8 at startup; other values lead to unspecified behavior. If Windows-1258 is needed for a file, create a separate writer or print stream with that charset.

## 13. Key Takeaways

`Charset.defaultCharset()` and standard stream charsets are two separate configuration groups. Since JDK 18, the typical default charset is UTF-8 under JEP 400. Meanwhile, `System.in`, `System.out`, and `System.err` use `stdin.encoding`, `stdout.encoding`, and `stderr.encoding` respectively.

`System.in` is a byte stream and must be decoded using the source's charset. `System.out` and `System.err` are print streams with their own charsets; since Java 18, they can be inspected with `PrintStream.charset()`. When a console exists, `Console` reads using stdin's charset and writes using stdout's charset; `Console.charset()` returns the write charset.

When working with terminals, IDEs, CI, containers, or redirected data, verify the actual stream encodings and adhere to data contracts. For files or protocols requiring UTF-8, specify UTF-8 explicitly at I/O points. This avoids environment dependencies and keeps Vietnamese text accurate on modern JDKs.

### Official References

- [OpenJDK — JEP 400: UTF-8 by Default](https://openjdk.org/jeps/400).
- [Oracle Java SE 26 — System: Standard input, output, error, and system properties](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/System.html).
- [Oracle Java SE 26 — PrintStream.charset()](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/PrintStream.html).
- [Oracle Java SE 26 — Console: charset and read/write operations](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/Console.html).
- [Oracle Java SE 27 — Supported Encodings: Standard stream charsets](https://docs.oracle.com/en/java/javase/27/intl/supported-encodings.html).
- [Oracle Java SE 27 — Migration Guide: Be Aware of the Default Charset](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html).
