# Impact of Terminals, IDEs, Redirection, and Pipes on the Path of Text Data

## 1. Which Layers Does a String Pass Through?

A line of Vietnamese text visible in a terminal has passed through multiple components. On input, data usually starts from the keyboard, is converted into bytes by the terminal or runtime environment, enters the Java process via standard input, and is decoded into characters. On output, Java converts characters into bytes via standard output or standard error; the terminal, file, pipe, or IDE receives those bytes and decides how to display or forward them.

```mermaid
flowchart LR
    A["Keyboard / file / pipe / IDE"] --> B["Standard input<br/>System.in: byte"]
    B -->|"decode with source charset"| C["Reader / Console / Scanner"]
    C --> D["String in Java"]
    D -->|"encode with target charset"| E["System.out<br/>stdout.encoding"]
    D -->|"encode with target charset"| F["System.err<br/>stderr.encoding"]
    E --> G["Terminal / IDE / file / pipe"]
    F --> H["Terminal / IDE / file / pipe"]
```

Three layers must be kept separate:

1. **Data inside Java:** once decoded, the program works with `String`, `char`, and text APIs.
2. **Bytes at the process boundary:** `System.in`, `System.out`, `System.err`, files, and pipes transport bytes.
3. **Display or forwarding environment:** the terminal emulator, IDE, shell, and receiving program may decode, format, or rewrite bytes according to their own rules.

A correct `String` inside the JVM does not guarantee that redirected files or IDE windows display it correctly. Conversely, a terminal displaying a line properly does not prove that every file and protocol produced by the application uses UTF-8.

This lesson belongs to the **UTF-8 by Default** chapter of the `JAVA_VERSION_JAVA18` module. Since JDK 18, JEP 400 standardizes the typical default charset to UTF-8. However, terminals, IDEs, redirection, and pipes create distinct data paths; charsets must be determined at each boundary according to the source and destination contracts.

## 2. Distinguishing the Default Charset from Standard Streams on JDK 24

### 2.1. The Default Charset Is Not Every Stream's Encoding

`Charset.defaultCharset()` returns the default charset selected by the JVM. Since JDK 18, the typical default is UTF-8 under JEP 400. Many APIs use this charset if no `Charset` is passed, such as `new String(bytes)`, `text.getBytes()`, `new FileReader(file)`, or `new InputStreamReader(stream)`.

The three standard streams have their own contracts:

| Stream | Java type | Charset/encoding per Java SE 24 documentation |
| --- | --- | --- |
| `System.in` | `InputStream` | Byte stream; if wrapped with `InputStreamReader`, docs recommend using `Console.charset()` or using `Console.reader()` |
| `System.out` | `PrintStream` | `stdout.encoding` |
| `System.err` | `PrintStream` | `stderr.encoding` |

JDK 24 does not treat `System.out` and `System.err` as APIs that use the default charset. Therefore, even when `Charset.defaultCharset()` is UTF-8, you cannot deduce that stdout and stderr are definitely UTF-8 as well.

### 2.2. `stdout.encoding` and `stderr.encoding`

These two properties describe two separate streams:

- `stdout.encoding` corresponds to how `System.out` converts characters to bytes.
- `stderr.encoding` corresponds to how `System.err` converts characters to bytes.

Default values depend on the platform and environment. When the platform does not provide console streams, Java SE 24 documentation states that their default values follow `native.encoding`.

On JDK 24, the runtime can be started with `stdout.encoding=UTF-8` and `stderr.encoding=UTF-8`. `System` documentation warns that starting with values other than UTF-8 leads to unspecified behavior. Do not use these properties as a portable way to force an arbitrary legacy code page.

Example configuring both output streams at launch:

```bash
java -Dstdout.encoding=UTF-8 -Dstderr.encoding=UTF-8 -jar app.jar
```

`file.encoding` remains the default charset for default-charset-dependent APIs. `stdout.encoding` and `stderr.encoding` govern the encodings of the two standard output streams. `native.encoding` provides host environment encoding info; it does not replace file or protocol contracts.

### 2.3. Reading `System.in` According to the Data Source

`System.in` is an `InputStream`, i.e., a byte stream. On Java SE 24, documentation for the `System.in` field advises using `Console.charset()` if wrapping this stream with `InputStreamReader`, or considering `Console.reader()`.

When an interactive console is available:

```java
import java.io.Console;
import java.io.Reader;

Console console = System.console();

if (console != null) {
    Reader reader = console.reader();
    // Read characters from the console via the appropriately configured Reader.
}
```

When reading data redirected from a file or pipe, use the charset committed to by the data producer. For example, if the pipe contract specifies UTF-8:

```java
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;

BufferedReader input = new BufferedReader(
        new InputStreamReader(System.in, StandardCharsets.UTF_8));

String line = input.readLine();
```

Do not use `Charset.defaultCharset()` merely because it is the JVM's default. The decoder must match the bytes sent by the source.

**Version-accurate note:** Java SE 24's system properties table documents `stdout.encoding` and `stderr.encoding`; the `System.in` section advises using `Console.charset()` or `Console.reader()`. Do not take a property name from another JDK's documentation and assume it is the standard contract of Java SE 24.

## 3. When Running in an Interactive Terminal

### 3.1. A Terminal Is More Than Just a Display Window

A terminal emulator typically handles several tasks:

- Capturing keystrokes and turning them into process input data.
- Rendering bytes emitted by the program onto the screen.
- Interpreting bytes according to the terminal's encoding setting.
- Handling cursor control, colors, line breaks, and control sequences.
- Selecting fonts or font fallbacks to draw glyphs.

Java sends bytes to standard output. The terminal must interpret those bytes using an encoding compatible with the one `System.out` used. If the two sides disagree, text can become mojibake—for example, `Tiếng Việt` turning into garbled characters.

Another case is when bytes and characters are both correct, yet the font lacks the corresponding glyph. The terminal may then display tofu boxes or replacement symbols. That is a font/rendering issue, not necessarily a charset bug.

### 3.2. Checking Whether a Console and Terminal Exist

`System.console()` returns a `Console` if the JVM is attached to a console device; otherwise, it returns `null`. Java SE 24 documentation notes that when the JVM is launched from an interactive command line without redirecting standard input and output, a console generally exists. A background job or scheduler may have no console.

Since JDK 22, `Console.isTerminal()` reports whether the console device is a terminal:

```java
import java.io.Console;

Console console = System.console();

if (console == null) {
    System.out.println("JVM has no Console");
} else if (console.isTerminal()) {
    System.out.println("Interactive terminal present");
} else {
    System.out.println("Console present, but device is not a terminal");
}
```

These two checks answer different questions: `console != null` indicates whether a Console object exists; `isTerminal()` indicates whether that device is a terminal. `isTerminal()` has existed since JDK 22, so it is available on JDK 24.

### 3.3. Using the Console's Charset

`Console.charset()` has existed since JDK 17. On Java SE 24, this charset corresponds to the console's input/output source and destination provided by the environment; by default it is based on `stdout.encoding`. It may differ from `Charset.defaultCharset()`.

```java
import java.io.Console;
import java.nio.charset.Charset;

Console console = System.console();

if (console != null) {
    Charset consoleCharset = console.charset();
    System.out.println("Console charset = "
            + consoleCharset.name());
    System.out.println("Default charset = "
            + Charset.defaultCharset().name());
}
```

When a console is available, `console.readLine()` is convenient for line-based input; `console.printf()` or `console.writer()` suits interactive output. If manually wrapping `System.in`, `System.in`'s documentation recommends `Console.charset()` or `Console.reader()`.

Flush prompts before waiting for input so users see the prompt immediately:

```java
System.out.print("Tên của bạn: ");
System.out.flush();

// Read input afterward.
```

Buffering can prevent a prompt from appearing if the program has not flushed. That is a data-transmission timing issue, distinct from encoding.

## 4. When Running in an IDE

### 4.1. The Run Window Is Not Necessarily a JVM Console

IDEs typically capture a process's stdout and stderr and display them in a Run, Debug, or Test window. That window is an IDE UI panel; it is not necessarily a console device attached to the JVM.

Therefore, the following situation can happen:

- The application writes `System.out.println(...)` and the IDE displays the output.
- `System.console()` still returns `null`.
- `Console.readLine()` or `Console.readPassword()` is unavailable.
- Input must be supplied via Run configurations, test input, files, or pipes.

Some IDEs have an option to run in a terminal or pseudo-terminal. When enabled, `System.console()` and `Console.isTerminal()` can yield different results. Check the project's actual run configuration rather than assuming an IDE always provides a console.

### 4.2. The IDE May Have Its Own Decoding Step

Java's output streams contain bytes generated by `System.out` and `System.err`. The IDE receives them and renders them as text. If the IDE decodes with a charset different from the one Java used, the Run window can display corrupted characters even when the string inside the JVM is completely valid.

When diagnosing:

1. Check `System.out.charset()` and `System.err.charset()` on JDK 18+.
2. Check `stdout.encoding` and `stderr.encoding`.
3. Check the IDE's encoding settings and integrated terminal configuration, if applicable.
4. Compare bytes written to a file using a byte-preserving redirection method.
5. Check fonts if only certain glyphs fail to render.

Do not change `file.encoding` just to fix how an IDE renders output. First determine the bytes Java sent and how the IDE decodes those bytes.

### 4.3. Source Code Encoding Is a Separate Step

`.java` source files are read by the IDE or `javac` before the program runs. Source file encoding is a build/editor configuration, not `System.out`'s charset.

If source files are saved in UTF-8, declare it explicitly when compiling:

```bash
javac -encoding UTF-8 Main.java
```

JDK 18+ using UTF-8 as the runtime default charset does not automatically ensure every IDE, build plugin, or legacy source file is read as UTF-8. Keep repository and build encoding settings consistent.

## 5. When Redirecting Stdout and Stderr to Files

### 5.1. Redirection Changes the Byte Destination

In a POSIX-style shell or `cmd.exe`, you can run:

```bash
java -Dstdout.encoding=UTF-8 -Dstderr.encoding=UTF-8 App 1> output.txt 2> error.txt
```

Meaning:

- `1>` redirects standard output to `output.txt`.
- `2>` redirects standard error to `error.txt`.
- Java still produces bytes using each `PrintStream`'s charset.
- The shell forwards bytes to the target files; redirection at the file-descriptor level itself is not a text decode-and-reencode operation.

Therefore, `output.txt` must be read using `stdout.encoding`; `error.txt` must be read using `stderr.encoding`.

`.txt` or `.log` extensions do not reveal encoding. If you do not know which charset produced the bytes, do not guess from the filename.

### 5.2. Merging Stdout and Stderr

The command:

```bash
java App > combined.log 2>&1
```

sends stderr to the same destination as stdout per shell evaluation order. If the two streams use different charsets, the resulting file can contain byte segments in two encodings. A log reader using a single charset may misdecode one of the two parts.

If a readable unified log is needed, ensure both streams use the same encoding via a supported runtime setting, or use a logging pipeline with a unified charset. Do not rely on stream merging to convert encodings automatically.

### 5.3. Redirection Does Not Automatically Add or Strip a BOM

A BOM is part of a file's byte contents. Byte-level shell redirection does not automatically prepend a UTF-8 BOM or remove an existing BOM. If an intermediate tool processes output as text, it may apply its own BOM policy.

When an output file is read by another system, the contract must explicitly state whether a BOM is present. Do not infer a BOM merely because a file is UTF-8.

## 6. PowerShell on Windows: Version Matters

PowerShell has its own pipeline and redirection semantics; not every `>` command is equivalent to byte redirection in `cmd.exe` or a POSIX shell.

### 6.1. Windows PowerShell 5.1

Windows PowerShell 5.1 invokes `Out-File` when using the `>` or `>>` operators. Per Microsoft documentation, `Out-File` and these two operators create UTF-16LE files by default. When running Java in PowerShell 5.1:

```powershell
java App > output.txt
```

`output.txt` does not necessarily contain the raw bytes Java wrote to stdout. PowerShell processes native output as text data and rewrites it using `Out-File`'s encoding. To inspect Java's raw bytes, use `cmd.exe` redirection:

```powershell
cmd.exe /c "java -Dstdout.encoding=UTF-8 -Dstderr.encoding=UTF-8 App 1>output.bin 2>error.bin"
Format-Hex .\output.bin
Format-Hex .\error.bin
```

`cmd.exe` redirects the process handles directly; it does not use `Out-File` to rewrite output as UTF-16LE.

The current workspace runs Windows PowerShell 5.1.26100.9818, so keep this difference in mind when inspecting files redirected from Java.

### 6.2. PowerShell 7.4 and Later

PowerShell 7.4 changed stdout redirection behavior for native programs: byte streams are preserved as-is when redirecting stdout to a file or piping a byte stream to another native program's stdin.

Example:

```powershell
java -Dstdout.encoding=UTF-8 App > output.bin
Format-Hex .\output.bin
```

This byte-preservation feature applies to native command stdout. When merging stderr into stdout with `2>&1`, PowerShell processes the combined stream as string data; do not rely on that mode to preserve a mixed byte stream.

For output from PowerShell cmdlets or scripts, `>` still processes output through PowerShell's stream/object model and `Out-File` encoding. PowerShell 7 defaults to UTF-8 without BOM for text output, though that is PowerShell's rule, not Java's charset.

### 6.3. When PowerShell Sends Strings into a Java Program

If a pipeline starts from a PowerShell string:

```powershell
"Xin chào Việt Nam" | java Consumer
```

PowerShell must encode the string into bytes to feed into Java's stdin. The `$OutputEncoding` variable determines the encoding PowerShell uses when sending data to native programs. It does not control the encoding Java uses for stdout or the file encoding created by `>`.

If the Java program's contract specifies UTF-8 stdin, configure `$OutputEncoding` accordingly:

```powershell
$OutputEncoding = [System.Text.UTF8Encoding]::new($false)
"Xin chào Việt Nam" | java Consumer
```

The Java side must also decode stdin as UTF-8 under the same contract. Check `$OutputEncoding` in the actual session; do not assume all PowerShell versions share the same default.

## 7. When Piping Between Processes

### 7.1. Pipes Transport Bytes; Both Programs Must Agree on the Charset

Example in a POSIX shell or `cmd.exe`:

```bash
java -Dstdout.encoding=UTF-8 Producer | java Consumer
```

Data path:

1. `Producer` creates a `String`.
2. `System.out` encodes the string into UTF-8 bytes per `stdout.encoding`.
3. The pipe transports bytes to `Consumer`'s `System.in`.
4. `Consumer` decodes bytes as UTF-8.
5. `Consumer` processes the Java string.

Example consumer reading UTF-8:

```java
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;

public class Consumer {
    public static void main(String[] args) throws Exception {
        try (var reader = new BufferedReader(
                new InputStreamReader(
                        System.in, StandardCharsets.UTF_8))) {
            String line;
            while ((line = reader.readLine()) != null) {
                System.out.println("Received: " + line);
            }
        }
    }
}
```

If `Producer` emits Windows-1258 while `Consumer` decodes UTF-8, data will be corrupted. Pipes do not automatically detect or transcode charsets.

### 7.2. A PowerShell Pipeline Is Not Always a Byte Pipe

There are two distinct cases:

- **Native command → native command:** in PowerShell 7.4+, a native command's byte stream is preserved when piped from stdout to another native command's stdin.
- **PowerShell string/object → native command:** PowerShell converts objects or strings into bytes via its pipeline mechanism and `$OutputEncoding`.

In Windows PowerShell 5.1, do not assume a native-to-native pipeline is a raw byte-preserving pipe like a POSIX shell. When exact byte testing is needed, use `cmd.exe /c` for process-level piping or use a byte-aware tool.

### 7.3. Merging Streams in a Pipeline

A standard pipeline forwards only the preceding program's stdout to the next program's stdin. Stderr remains a separate stream and typically continues to the process's error target.

Example:

```bash
java Producer | java Consumer
```

If you want to send stderr into the pipeline as well:

```bash
java Producer 2>&1 | java Consumer
```

understand that stderr now becomes part of the consumer's input data. If stdout and stderr have different contents or charsets, the consumer may receive error logs mixed into primary data. For machine-readable data pipelines, reserve stdout for payloads and stderr for diagnostics.

## 8. Data Paths in Common Environments

| Environment | `System.console()` | Input | Output | What to verify |
| --- | --- | --- | --- | --- |
| Interactive terminal | Usually non-`null` | Keyboard/console | Terminal emulator | `Console.charset()`, `Console.isTerminal()`, terminal charset |
| IDE Run/Debug | May be `null` | Run configuration or IDE-supplied stream | IDE captures stdout/stderr | IDE decoding charset, integrated terminal config |
| CI or background service | Usually `null` | File, pipe, config, or no input | Log collector or file | Contract charset of each source/destination |
| Redirection to file | May be `null` | File via stdin or file API | File via stdout/stderr | Stream charset and whether shell converts text |
| Pipe between two processes | Usually `null` if no terminal | Bytes from producer | Bytes to consumer | Producer charset and consumer decoder must match |
| Container with TTY | May be non-`null` | Terminal or pipe | Terminal or log collector | Whether container allocates TTY, runtime config |

Having no console does not mean the process has no standard streams. `System.in`, `System.out`, and `System.err` can still connect to files, pipes, or other host components.

## 9. Practical Byte-Verification Example

### 9.1. Program Emitting Stdout and Stderr

Save the source file in UTF-8:

```java
public class StreamProbe {
    public static void main(String[] args) {
        System.out.print("OUT:Cà 🙂");
        System.out.flush();

        System.err.print("ERR:Cà 🙂");
        System.err.flush();
    }
}
```

Compile:

```bash
javac -encoding UTF-8 StreamProbe.java
```

The program omits newlines so output bytes are easy to compare. In UTF-8, the substring `Cà 🙂` has bytes:

```text
43 C3 A0 20 F0 9F 99 82
```

Full expected stdout payload:

```text
4F 55 54 3A 43 C3 A0 20 F0 9F 99 82
```

Stderr starts with `ERR:` and therefore has payload:

```text
45 52 52 3A 43 C3 A0 20 F0 9F 99 82
```

### 9.2. Capturing Raw Bytes to Files

On Linux/macOS:

```bash
java -Dstdout.encoding=UTF-8 -Dstderr.encoding=UTF-8 StreamProbe 1>out.bin 2>err.bin
od -An -tx1 -c out.bin
od -An -tx1 -c err.bin
```

In Windows PowerShell 5.1, use `cmd.exe` to perform process-level byte redirection:

```powershell
cmd.exe /c "java -Dstdout.encoding=UTF-8 -Dstderr.encoding=UTF-8 StreamProbe 1>out.bin 2>err.bin"
Format-Hex .\out.bin
Format-Hex .\err.bin
```

In PowerShell 7.4 and later, redirecting native command stdout preserves bytes:

```powershell
java -Dstdout.encoding=UTF-8 StreamProbe > out.bin
Format-Hex .\out.bin
```

The last example redirects only stdout. To capture stderr as independent raw bytes, verify the exact behavior of your PowerShell version or use `cmd.exe`/a shell with process-handle redirection.

### 9.3. Comparing Bytes with Decoded Content

After verifying the bytes are correct, read the file using the corresponding charset:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

String text = Files.readString(
        Path.of("out.bin"), StandardCharsets.UTF_8);

System.out.println(text);
```

You can split verification into two steps:

- `Format-Hex` or `od` verifies the bytes written.
- `Files.readString(..., UTF_8)` verifies how those bytes decode into text.

If the bytes are already right yet the IDE or terminal still displays them incorrectly, inspect the display/font layer rather than altering the source data's encoding.

## 10. Secondary Issues That Can Make a Pipeline Look Like an Encoding Bug

### 10.1. Buffering and Flushing

Output may still be sitting in a buffer rather than having reached the terminal or pipe. When a program prints a prompt and waits for input, flush explicitly:

```java
System.out.print("Nhập lệnh: ");
System.out.flush();
```

If a producer writes data to a pipe, the consumer may block until it receives a newline, enough data, or EOF. Design framing and flushing per the protocol instead of waiting for the terminal to flush automatically.

### 10.2. Line Endings

`println()` ends lines with the system line separator; `System.lineSeparator()` can be `\n` on Unix or `\r\n` on Windows. When writing to a file or pipe, newline bytes are also part of the payload.

If a protocol requires fixed LF, specify and write LF explicitly. If the consumer uses `BufferedReader.readLine()`, line terminators are stripped when returning the string, so that read method cannot be used when exact original newline bytes must be preserved.

### 10.3. Fonts and Glyphs

If UTF-8 bytes are right and the Java string is right yet the terminal shows boxes, inspect the font and glyph coverage. Encoding determines how bytes are decoded; the font determines whether decoded characters can be drawn.

### 10.4. Mixing Data and Logs

In a pipeline, stdout should be reserved for data read by the downstream program. Writing diagnostic messages to stderr prevents mixing logs into the payload:

```java
System.out.println("42"); // Data for the next program
System.err.println("Finished processing one record"); // Diagnostics
```

When the shell redirects the two streams separately, logs can be stored independently without feeding diagnostic messages to the consumer.

## 11. End-to-End Diagnostic Workflow

When Vietnamese text displays incorrectly or redirected files are unreadable, check in order:

1. **Confirm the JDK:** run `java -version` and identify the exact JDK used by the IDE/service.
2. **Check the default charset:** print `Charset.defaultCharset()`; since JDK 18, the typical default is UTF-8.
3. **Check output streams:** on JDK 18+, print `System.out.charset()` and `System.err.charset()`; cross-check `stdout.encoding` and `stderr.encoding`.
4. **Check the console:** check whether `System.console()` is `null`; if present, inspect `console.isTerminal()` and `console.charset()`.
5. **Identify the input contract:** if reading from a console, use `Console.reader()` or `Console.charset()`; if reading from a pipe/file, use the charset committed to by the producer/format.
6. **Identify the shell:** distinguish POSIX/`cmd.exe` from Windows PowerShell 5.1 and PowerShell 7.4+.
7. **Separate stdout and stderr:** redirect them separately to inspect each stream; avoid merging when the two charsets might differ.
8. **Inspect raw bytes:** use `Format-Hex` or `od`; do not rely solely on viewing the file in an editor.
9. **Check decoder and font:** if bytes are right, inspect the reader/viewer and font.
10. **State the contract explicitly:** choose UTF-8 or the defined charset for each file, pipe, and protocol.

### Common Misleading Assumptions

| Assumption | Reality |
| --- | --- |
| JDK 18+ defaults to UTF-8 so the terminal is definitely UTF-8 | Terminals and standard streams have their own encodings |
| `System.console() == null` means there is no stdin/stdout | Standard streams can still connect to files or pipes |
| The IDE has a Console window so `System.console()` is always non-`null` | An IDE Run window is not necessarily a JVM console device |
| `>` always writes raw Java bytes to a file | Windows PowerShell 5.1 writes via `Out-File`; PowerShell 7.4+ has byte-preserving behavior specifically for native stdout |
| A pipe automatically converts producer output to the consumer's charset | Producer and consumer must agree on the encoding |
| `2>&1` merely combines two files without changing data | Shells have their own rules; PowerShell may process the combined stream as strings |
| Text showing boxes is definitely a UTF-8 bug | It may be a font missing glyphs |
| `stdout.encoding` and `stderr.encoding` are always identical | They are two separate properties and must be checked independently |

## 12. Self-Check Exercises

**Exercise 1.** On JDK 24, `Charset.defaultCharset()` returns UTF-8, yet the terminal displays `Cà` as garbled characters. Which layers need to be checked?

*Answer:* Check `System.out.charset()` and `stdout.encoding`, the encoding the terminal uses to decode bytes, and then inspect the actual bytes. If the UTF-8 bytes are correct yet characters still do not render, check the font/glyphs.

**Exercise 2.** `System.console()` returns `null` when running in an IDE. Does that mean the program cannot read input?

*Answer:* No. `System.in` can still be wired by the IDE to input, a file, or a pipe. Only the `Console` API is unavailable; determine the input source's charset and use an appropriate reader.

**Exercise 3.** A Java program writes UTF-8 to stdout. When running `java App > output.txt` in Windows PowerShell 5.1, why might the file no longer contain the original UTF-8 bytes?

*Answer:* PowerShell 5.1 redirects through `Out-File`, which defaults to UTF-16LE. It processes output as text and rewrites the file without preserving Java's raw bytes. Use `cmd.exe` redirection when inspecting raw bytes.

**Exercise 4.** A producer emits UTF-8 into a pipe, and a consumer decodes with Windows-1258. Will the shell fix the encoding automatically so the consumer receives the right text?

*Answer:* No. Pipes transport bytes; the consumer must decode using UTF-8 per the contract used by the producer.

**Exercise 5.** Can stdout and stderr be merged into the same log if the two streams have different encodings?

*Answer:* They can be merged at the shell level, but the resulting file can contain byte segments in two different encodings. To read it with a single charset, configure both streams with the same encoding in a runtime-supported way or use a unified logging pipeline.

**Exercise 6.** In PowerShell, does `$OutputEncoding` control the encoding of a file created by `>`?

*Answer:* No. `$OutputEncoding` controls how PowerShell encodes strings sent into native programs. File encoding is handled by redirection/`Out-File`; native command stdout redirection preserves bytes starting in PowerShell 7.4.

## 13. Key Takeaways

The path of text through terminals, IDEs, file redirection, and pipes always crosses at least one byte–character boundary. UTF-8 by default since JDK 18 applies only to APIs relying on the default charset; standard streams and `Console` have their own encoding contracts. Under Java SE 24, `System.out` uses `stdout.encoding`, `System.err` uses `stderr.encoding`, and when wrapping `System.in` to read a console, use `Console.charset()` or `Console.reader()`.

Terminal emulators, IDEs, shells, and receiving programs may interpret or rewrite data using their own rules. Especially on Windows, distinguish `cmd.exe`, Windows PowerShell 5.1, and PowerShell 7.4+ when redirecting or piping native output. The reliable diagnostic approach is checking actual charsets, separating stdout/stderr, inspecting bytes with a hex tool, and matching the consumer's charset to the producer's contract.

### Official References

- [OpenJDK — JEP 400: UTF-8 by Default](https://openjdk.org/jeps/400).
- [Oracle Java SE 24 — System: standard input, output, error, and system properties](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/System.html).
- [Oracle Java SE 24 — Console: charset, terminal, and reader/writer](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/io/Console.html).
- [Oracle Java SE 24 — PrintStream: charset()](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/io/PrintStream.html).
- [Oracle Java SE 24 — Supported Encodings: default charset and standard streams](https://docs.oracle.com/en/java/javase/24/intl/supported-encodings.html).
- [Microsoft Learn — about_Redirection](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_redirection).
- [Microsoft Learn — about_Character_Encoding](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_character_encoding).
- [Microsoft Learn — about_Preference_Variables: $OutputEncoding](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_preference_variables).
