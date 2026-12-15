# Managing Close, Flush, and Error Reporting Across Java I/O Layers When Handling Charsets

> **Java 10 Context — Charsets in I/O.** This document explains how to manage the lifecycle and error handling of `InputStream`, `OutputStream`, `InputStreamReader`, `OutputStreamWriter`, `BufferedReader`, `BufferedWriter`, `PrintWriter`, and `Files` APIs when converting **bytes ↔ characters**. These rules still apply on modern maintained JDKs; running on an obsolete Java 10 runtime is not required. The lesson clearly separates each layer's responsibilities to prevent data loss from missing flush/close, hidden errors, or wrong charsets.

## 1. After This Lesson, What Should You Be Able to Answer?

1. When I/O classes wrap one another, **which layer owns the resource, which decodes/encodes, which buffers, and which reports errors**?
2. What does `flush()` mean on **Writer/BufferedWriter/OutputStreamWriter**, and why does a successful flush not guarantee data is durably persisted?
3. What does `close()` do to outer wrappers and wrapped inner streams? Why should `try-with-resources` manage resources according to ownership?
4. Why can **charset** errors turn into replacement characters/bytes with standard constructors, and how do you enable **REPORT** mode to catch bad input?
5. Why can `PrintWriter` report errors via `checkError()` instead of throwing `IOException`?
6. Why can an exception during `write`, `flush`, or `close` leave output partially modified? When is staging before publishing needed?
7. How do you test these scenarios independently of OS, console encoding, log order, or system error messages?

## 2. Map of a Typical Charset Pipeline

In Java programs, byte streams and character streams are distinct abstractions:

```text
READ (bytes → chars)

File / Socket / ByteArrayInputStream
          │  byte[]
          ▼
InputStream                    [produces/reads bytes; closes source resource]
          │
          ▼
InputStreamReader              [CharsetDecoder: byte → char]
          │
          ▼
BufferedReader                 [buffers chars, readLine/read/lines]
          │
          ▼
Application                    [processes Unicode characters]


WRITE (chars → bytes)

Application                    [String / char[]]
          │
          ▼
BufferedWriter                 [buffers chars; flush/close]
          │
          ▼
OutputStreamWriter             [CharsetEncoder: char → byte]
          │
          ▼
OutputStream                   [receives bytes; may buffer below]
          │
          ▼
File / Socket / ByteArrayOutputStream
```

**Never mix layers:** `BufferedWriter` works with characters, `OutputStreamWriter` turns characters into bytes using a `Charset`, and `OutputStream` pushes bytes to a sink. An `IOException` at any layer can propagate upward, though some wrappers (notably `PrintWriter`) use a different error-reporting mechanism.

In real applications, you can simply use `Files.newBufferedReader(path, StandardCharsets.UTF_8)` and `Files.newBufferedWriter(path, StandardCharsets.UTF_8)` without assembling every layer manually. Understanding the pipeline still matters when handling errors, closing resources, or configuring custom decoders/encoders.

## 3. Roles of Each I/O Layer

| Class / API | Data Unit | Primary Responsibility | `flush`? | `close`? | Typical Error Reporting |
| --- | --- | --- | --- | --- | --- |
| `InputStream` | byte | Reads bytes from source | No `flush` | Yes, to release resources per implementation | `IOException` from `read/close` |
| `OutputStream` | byte | Writes bytes to destination | Has `flush`; exact effect depends on implementation and wrappers | Yes | `IOException` from `write/flush/close` |
| `InputStreamReader` | char | Decodes bytes to chars by Charset | No `flush` | Yes; closes reader and underlying byte source per contract | `IOException`, with decoding errors reported as IOException when strict |
| `OutputStreamWriter` | char → byte | Encodes chars to bytes by Charset | Yes; flushes encoder/buffer to stream | Yes; finishes Writer and closes underlying stream | `IOException`, including encoding errors if `REPORT` encoder is used |
| `BufferedReader` | char | Buffers reads, `readLine`, `read` | No `flush` | Yes; closes underlying Reader | `IOException` from read or close operations |
| `BufferedWriter` | char | Buffers writes in a char buffer, reducing lower-layer calls | Yes; pushes buffered chars to underlying Writer | Yes; closes and flushes per Writer contract | `IOException` on `write/flush/close` |
| `PrintWriter` | char / formatted | `print/println/printf`, optional auto-flush | Yes; adds conditional auto-flush | Yes | Primarily flag-checked via `checkError()`; write methods do not throw ordinary IOException |
| `Files.newBufferedReader/Writer` | path + Charset | Factory building I/O pipeline with explicit charset | Writer has it, Reader does not | Yes via returned object | `IOException` on open, read, write, or close |

This table describes **API contracts**, not claiming every implementation automatically fsyncs data or supports retries. A custom `OutputStream` might hold bytes purely in RAM without touching any hardware device.

### 3.1. Outer Layers Do Not Decide Charset Without a Suitable Bridge

`BufferedWriter` by itself knows nothing about UTF-8 or UTF-16. The charset is selected when wrapping an `OutputStreamWriter` or using a writer factory taking `Charset`:

```java
var writer = new java.io.BufferedWriter(
        new java.io.OutputStreamWriter(
                outputStream, java.nio.charset.StandardCharsets.UTF_8));
```

This is a **snippet inside a method with an already declared `outputStream`**. If `BufferedWriter` wraps another Writer, that underlying Writer may apply a different conversion mechanism. Never name a variable `utf8Writer` and assume the name sets the charset.

### 3.2. Readers Can Read Ahead Too

`InputStreamReader` can read **more bytes than needed to return the single character you just requested**, for decoding efficiency. `BufferedReader` can read even further ahead. Therefore, never read directly from the same `InputStream` alongside a `BufferedReader` wrapping it expecting both to share stream position cleanly.

An API receiving a Reader should not silently access the underlying InputStream via a lingering reference. Ownership and the actual object performing reads must be clearly established.

## 4. `write`, `flush`, and `close` Are Three Distinct Moments

### 4.1. `write` May Only Update a Buffer

When calling:

```java
var buffer = new java.io.ByteArrayOutputStream();
var writer = new java.io.BufferedWriter(
        new java.io.OutputStreamWriter(
                buffer, java.nio.charset.StandardCharsets.UTF_8), 32);

writer.write("Hello");
```

`BufferedWriter` may still hold all 5 characters, so `buffer.size()` at this point **is not guaranteed to be 5 bytes**. An encoding layer may also retain incomplete state. Never assume "it reached the file/socket" just because `write` returned normally.

In the lab program, a sufficiently large character buffer is chosen and output is measured directly to clearly illustrate `0 bytes before flush`.

### 4.2. `flush` Pushes Data Down to the Next Layer

```java
writer.flush();
```

`BufferedWriter.flush()` pushes buffered characters down to the underlying Writer and flushes that Writer. `OutputStreamWriter.flush()` attempts to push encoded bytes to the underlying OutputStream per contract. If a `BufferedOutputStream` sits underneath, flush must propagate through the layers as well to push byte buffers to the sink.

**Limitation:** a successful flush pushes data through properly implemented buffers; it **does not automatically prove data is durably saved to disk across power loss** or committed by a remote backend. Durability guarantees require specific mechanisms such as `FileChannel.force(...)`, filesystem policies, and receiver-side protocols.

### 4.3. `close` Ends the Lifecycle and Can Fail

For standard Writers, `close()` flushes remaining data before closing. `BufferedWriter.close()` closes the underlying Writer; `OutputStreamWriter.close()` closes the underlying OutputStream. For readers, closing the outer layer releases resources belonging to inner reading layers per contract.

**Do not report completion before `close` succeeds** if the destination requires a complete file. For example, `transferTo` or `write` calls may finish, yet `close` hits an error writing final bytes; the overall operation can still be a **failure**.

After closing, you generally cannot call `write/flush` on the Writer; treat that object as finished. Special objects like `ByteArrayOutputStream` have unique post-`close` behavior, but that is not the general stream contract.

### 4.4. When Is Manual `flush` Needed Before `close`?

If output must reach downstream **before you close** (such as interactive protocols, progress output, or sending a message and awaiting a reply), call `flush` at protocol boundaries. For write-once-then-close output, `try-with-resources` normally flushes through `close` without calling `flush` after every line.

Flushing after every character hurts buffering efficiency. Conversely, holding data in buffers too long when immediate response is expected can stall protocols. Choose based on **message units and transport contracts**, not "flush on every write".

## 5. Charset Must Be Specified and Checked at the Conversion Layer

### 5.1. Using `StandardCharsets` to Avoid Environment Config Dependence

Read:

```java
try (var in = java.nio.file.Files.newBufferedReader(
        path, java.nio.charset.StandardCharsets.UTF_8)) {
    String first = in.readLine();
}
```

Write:

```java
try (var out = java.nio.file.Files.newBufferedWriter(
        path, java.nio.charset.StandardCharsets.UTF_8)) {
    out.write("Xin chào");
}
```

These are **two illustrative snippets inside a method** with `path` of type `Path`. On modern JDKs, the default charset is largely standardized to UTF-8, yet **stating the charset explicitly remains the clearest way to express file/protocol contracts**. Where sources/targets mandate another charset, use that exact charset rather than labeling it UTF-8 simply because text is Unicode.

A UTF-8 file misread as ISO-8859-1 can **throw no error** while producing garbled accents. `readLine` returning text does not prove the charset was right. Use round-trip tests and non-ASCII text.

### 5.2. On Malformed/Unmappable Data, Standard Constructors May Replace Characters

A bridge created via `new InputStreamReader(input, StandardCharsets.UTF_8)` uses the JDK's default invalid-byte handling for that constructor; the `Charset` constructor normally substitutes decoding errors with a replacement character. Likewise, `new OutputStreamWriter(out, StandardCharsets.US_ASCII)` normally substitutes unencodable characters with a replacement byte instead of throwing.

This is why you must distinguish:
- **Device/I/O access failures:** e.g., unreadable file, dropped socket.
- **Charset-invalid data:** e.g., malformed UTF-8 byte sequences or Unicode characters unencodable in US-ASCII.
- **Encoding error-handling mode:** `REPLACE` / `REPORT` / `IGNORE` are options controlled on `CharsetDecoder` / `CharsetEncoder`. Not every configuration throws.

For data requiring full fidelity, use a decoder/encoder with **`CodingErrorAction.REPORT`** to catch problems. Never switch to `IGNORE` just to make a test pass, as it silently discards data.

### 5.3. Strict Decoder — Reporting Malformed UTF-8

```java
byte[] invalid = {(byte) 0xC3, (byte) 0x28};

var decoder = java.nio.charset.StandardCharsets.UTF_8
        .newDecoder()
        .onMalformedInput(java.nio.charset.CodingErrorAction.REPORT)
        .onUnmappableCharacter(java.nio.charset.CodingErrorAction.REPORT);

try (var reader = new java.io.InputStreamReader(
        new java.io.ByteArrayInputStream(invalid), decoder)) {
    reader.read(new char[8]);
}
```

This snippet **intentionally triggers an error**: `0xC3` requires a valid UTF-8 continuation byte, yet `0x28` is not one. The Reader reports `MalformedInputException` (a subtype of `CharacterCodingException` and `IOException`) when reading encounters the bad data.

For protocols receiving arbitrary bytes, define a policy: reject data, report offset, or replace—never leave string integrity to undocumented defaults.

### 5.4. Strict Encoder — Reporting Unencodable Characters

```java
var encoder = java.nio.charset.StandardCharsets.US_ASCII
        .newEncoder()
        .onMalformedInput(java.nio.charset.CodingErrorAction.REPORT)
        .onUnmappableCharacter(java.nio.charset.CodingErrorAction.REPORT);

try (var writer = new java.io.OutputStreamWriter(
        new java.io.ByteArrayOutputStream(), encoder)) {
    writer.write("\u00E9"); // é has no direct encoding in US-ASCII.
}
```

This snippet **intentionally causes `UnmappableCharacterException`**. Note that the error can surface at `write`, `flush`, or `close` depending on buffering/encoder state; manage the entire lifecycle with `try-with-resources` and verify the actual exception. The lab program uses an explicit `catch` to print a consistent line.

**Do not confuse** `MalformedInputException` (structurally invalid encoded input) with `UnmappableCharacterException` (valid character unrepresentable in the target charset). They are distinct errors, though both fall under `CharacterCodingException`.

## 6. `PrintWriter`: Print Calls May Not Throw `IOException`

`PrintWriter` is convenient for formatted text output:

```java
var printer = new java.io.PrintWriter(writer, true);
printer.println("hello");
```

However, remember:
- `PrintWriter`'s write/print methods **do not propagate `IOException` like ordinary Writers**. It stores an error state that can be checked.
- `checkError()` returns a boolean indicating whether an error occurred; checking it also flushes if the writer is still open, per `PrintWriter`'s contract.
- The **autoFlush** option on `PrintWriter` applies to `println`, `printf`, or `format`, **not every `write`** and not merely because a newline character sits inside a string.
- `PrintWriter.close()` does not turn it into an atomic transaction tool either.

If the program needs to know whether writing text failed:

```java
try (var printer = new java.io.PrintWriter(
        new java.io.OutputStreamWriter(
                outputStream, java.nio.charset.StandardCharsets.UTF_8),
        true)) {
    printer.println("ready");

    if (printer.checkError()) {
        throw new java.io.IOException(
                "PrintWriter reported an output error");
    }
}
```

This is an **illustrative snippet inside a method with an existing `outputStream`**. It does not replace close/publish error policies. In particular, if an application only catches `IOException` around `printer.println` without calling `checkError`, it can falsely report success.

When a direct `IOException`-based error path is desired, `BufferedWriter` or `OutputStreamWriter` makes control flow clearer. That is not because `PrintWriter` is obsolete; it remains useful, provided its **different error-reporting mechanism** is understood.

## 7. `try-with-resources`, Ownership, and Suppressed Exceptions

### 7.1. Close Only Resources That the Scope Truly Owns

One way to read/write a UTF-8 file:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class TextFileCopy {
    public static void copy(Path source, Path target)
            throws IOException {
        try (var in = Files.newBufferedReader(
                     source, StandardCharsets.UTF_8);
             var out = Files.newBufferedWriter(
                     target, StandardCharsets.UTF_8)) {
            in.transferTo(out);
        }
    }
}
```

This is a **standalone class** if saved as `TextFileCopy.java`. It demonstrates resource management, yet **does not guarantee safe replacement of the target file**: with `Files.newBufferedWriter`'s default options, the target can be created or truncated upon open. `Reader.transferTo` may copy partway and throw `IOException`; writer can also fail in `close`.

If an API **receives** a caller-provided `Reader` or `Writer` that the caller continues to use, do not close it unless the contract specifies the helper takes ownership. Close-time errors belong to the owning scope; ownership must be documented.

### 7.2. Closing Order of Multiple Resources Is **Reverse of Declaration Order**

```java
try (var input = openReader();
     var output = openWriter()) {
    // ...
}
```

This example is **illustrative pseudocode** with two undefined factory methods. Upon leaving `try`, Java attempts to close **`output` before `input`**. That is a language property of `try-with-resources`, independent of variable names.

With chained wrappers like `BufferedWriter(OutputStreamWriter(OutputStream))`, you normally only need to manage **the outermost owned wrapper**; closing it delegates downward. There is no need to declare every inner layer separately as its own resource and close redundantly. Double-closing may be harmless on some implementations, yet is no excuse for ambiguous ownership.

### 7.3. Primary Exceptions and Exceptions During Close

If the `try` body throws an error in `write` and `close` also throws, Java keeps **the body exception as the primary error**, while the close error becomes a **suppressed exception** accessible via `getSuppressed()`.

Simple example:

```java
try (var writer = new FailOnWriteAndCloseWriter()) {
    writer.write("X"); // IOException "write-failed"
} catch (IOException ex) {
    System.out.println(ex.getMessage());             // write-failed
    System.out.println(ex.getSuppressed().length);    // 1
    System.out.println(ex.getSuppressed()[0].getMessage()); // close-failed
}
```

This is an **illustrative snippet** referencing a custom Writer defined fully in the lab, not runnable by itself. In real projects, log both the primary exception and meaningful suppressed exceptions. Logging only `ex.getMessage()` can hide the secondary flush/close failure.

When **no body error occurs** yet `close` throws, the close exception becomes the primary error; never ignore it just because all earlier `write` calls returned normally.

### 7.4. Should You Always Call `flush` Before Closing?

You can call `flush` early to detect errors at a specific milestone (e.g., needing a complete message sent), yet **you must still handle errors in `close`**. Never treat a successful `flush` as a reason to ignore `close`; nor does it replace fsync/durability mechanisms.

Typical control order: **write → flush when protocol requires → close → validate/publish/commit if any → report success**. Publishing must happen only after close and any required verification succeed.

## 8. Complete Java Lab: 15 Output Lines, No Real Files Needed

The program below uses `ByteArrayOutputStream` to observe actual bytes reaching the stream layer, fault-injecting Writer/OutputStream implementations, and strict charset policies. It **writes nothing to disk**, making results reproducible across environments.

### 8.1. Preparation

Use a supported/maintained JDK, such as a **JDK 21 or 25 LTS** distribution receiving security updates:

```bash
java -version
javac -version
```

Save the following program to **`CharsetLayerLifecycleLab.java`**:

```java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.io.OutputStreamWriter;
import java.io.PrintWriter;
import java.io.Writer;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.MalformedInputException;
import java.nio.charset.StandardCharsets;
import java.nio.charset.UnmappableCharacterException;

public class CharsetLayerLifecycleLab {
    static final class TrackedBytes extends ByteArrayOutputStream {
        boolean closed;

        @Override
        public void close() throws IOException {
            closed = true;
            super.close();
        }
    }

    static final class BrokenWire extends OutputStream {
        @Override
        public void write(int b) throws IOException {
            throw new IOException("wire-failed");
        }
    }

    static final class WriteAndCloseFailWriter extends Writer {
        @Override
        public void write(char[] data, int off, int len)
                throws IOException {
            throw new IOException("write-failed");
        }

        @Override
        public void flush() { }

        @Override
        public void close() throws IOException {
            throw new IOException("close-failed");
        }
    }

    static final class CloseTrace implements AutoCloseable {
        private final String name;
        private final StringBuilder trace;

        CloseTrace(String name, StringBuilder trace) {
            this.name = name;
            this.trace = trace;
        }

        @Override
        public void close() {
            if (trace.length() > 0) {
                trace.append(">");
            }
            trace.append(name);
        }
    }

    public static void main(String[] args) throws Exception {
        // A non-BMP Unicode code point consists of two UTF-16 chars.
        String payload = "A\uD83D\uDCA1B";
        var sink = new TrackedBytes();

        // BufferedWriter -> OutputStreamWriter -> OutputStream.
        try (var writer = new BufferedWriter(
                new OutputStreamWriter(
                        sink, StandardCharsets.UTF_8), 32)) {
            writer.write(payload);
            System.out.println(
                    "buffered bytes before flush: " + sink.size());

            writer.flush();
            System.out.println(
                    "UTF-8 bytes after flush: " + sink.size());

            writer.write("!");
        }

        System.out.println("bytes after close: " + sink.size());
        System.out.println("underlying output closed: " + sink.closed);
        System.out.println("UTF-16 char units: " + payload.length());
        System.out.println("Unicode code points: "
                + payload.codePointCount(0, payload.length()));

        // Decode back from bytes using the matching charset.
        try (var input = new BufferedReader(
                new InputStreamReader(
                        new ByteArrayInputStream(sink.toByteArray()),
                        StandardCharsets.UTF_8))) {
            var decoded = input.readLine();
            System.out.println(
                    "roundtrip equal: " + decoded.equals(payload + "!"));
        }

        // Reading with the wrong charset can produce wrong text without throwing.
        byte[] utf8 = "caf\u00E9".getBytes(StandardCharsets.UTF_8);
        System.out.println("wrong charset equal: "
                + new String(
                        utf8, StandardCharsets.ISO_8859_1)
                        .equals("caf\u00E9"));

        // Strict decoder: malformed UTF-8 sequence.
        byte[] invalid = {(byte) 0xC3, (byte) 0x28};
        try (var reader = new InputStreamReader(
                new ByteArrayInputStream(invalid),
                StandardCharsets.UTF_8.newDecoder()
                        .onMalformedInput(CodingErrorAction.REPORT))) {
            reader.read(new char[4]);
        } catch (MalformedInputException ex) {
            System.out.println(
                    "strict decoder: MalformedInputException");
        }

        // Strict encoder: é cannot be encoded in US-ASCII.
        try (var writer = new OutputStreamWriter(
                new ByteArrayOutputStream(),
                StandardCharsets.US_ASCII.newEncoder()
                        .onUnmappableCharacter(CodingErrorAction.REPORT))) {
            writer.write("\u00E9");
        } catch (UnmappableCharacterException ex) {
            System.out.println(
                    "strict encoder: UnmappableCharacterException");
        }

        // PrintWriter records an error flag instead of propagating IOException.
        try (var printWriter = new PrintWriter(
                new OutputStreamWriter(
                        new BrokenWire(), StandardCharsets.UTF_8), true)) {
            printWriter.print("X");
            System.out.println(
                    "PrintWriter error flag: "
                            + printWriter.checkError());
        }

        // Errors in body and close: close error becomes suppressed.
        try (var writer = new WriteAndCloseFailWriter()) {
            writer.write("X");
        } catch (IOException ex) {
            System.out.println(
                    "primary error: " + ex.getMessage());
            System.out.println(
                    "suppressed count: " + ex.getSuppressed().length);
            System.out.println("suppressed error: "
                    + ex.getSuppressed()[0].getMessage());
        }

        // try-with-resources closes in reverse declaration order.
        var trace = new StringBuilder();
        try (var source = new CloseTrace("source", trace);
             var target = new CloseTrace("target", trace)) {
            // No operations needed in body.
        }
        System.out.println("resource close order: " + trace);
    }
}
```

Compile and run in the directory containing the file:

```bash
javac CharsetLayerLifecycleLab.java
java CharsetLayerLifecycleLab
```

### 8.2. Exact Stdout

```text
buffered bytes before flush: 0
UTF-8 bytes after flush: 6
bytes after close: 7
underlying output closed: true
UTF-16 char units: 4
Unicode code points: 3
roundtrip equal: true
wrong charset equal: false
strict decoder: MalformedInputException
strict encoder: UnmappableCharacterException
PrintWriter error flag: true
primary error: write-failed
suppressed count: 1
suppressed error: close-failed
resource close order: target>source
```

No output depends on console glyph rendering bytes, file names, or the operating system. The lab checks Unicode content via booleans. The messages `write-failed` and `close-failed` come from our own mock classes, not assumptions about OS I/O error strings.

### 8.3. Layer-by-Layer Result Explanation

**Layer 1 — characters in buffer.** `writer.write(payload)` puts 4 `char` units into a `BufferedWriter` with a 32-character buffer. In this lab, no bytes reach `sink` yet, so `0` is printed.

**Layer 2 — encoding and flush.** `writer.flush()` pushes characters to `OutputStreamWriter` and then to `TrackedBytes`; `"A💡B"` encodes in UTF-8 as `1+4+1=6` bytes. That byte count sits in the **RAM** sink, not confirmation that a file was fsynced.

**Layer 3 — close.** Writing `"!"` after flush and letting `try-with-resources` close `BufferedWriter` flushes/encodes the remaining character as 1 byte (total 7); `TrackedBytes.closed==true` shows closing the outer wrapper closed the underlying stream.

**Layer 4 — Unicode counting.** `String.length()==4` because `💡` comprises two UTF-16 `char` units; `codePointCount(...)=3` because there are three Unicode code points. Byte sizing must use the charset, not `length()`.

**Layer 5 — reading with the right charset.** `InputStreamReader` decodes with the same UTF-8 and `BufferedReader.readLine()` returns the original data plus `!`. With no newline in the payload, `readLine()` returns the entire string before EOF.

**Layer 6 — reading with the wrong charset.** UTF-8 bytes of `café` read as ISO-8859-1 yield a string not equal to `café`; `false` occurs without necessarily throwing an exception. This is a data-quality bug easily missed if you only verify that opening/reading succeeded.

**Layer 7 — strict decoder/encoder.** Malformed UTF-8 bytes trigger `MalformedInputException`. The character `é`, unencodable in US-ASCII, triggers `UnmappableCharacterException` with a `REPORT` encoder. Both are charset errors, yet with distinct causes.

**Layer 8 — PrintWriter error flag.** `BrokenWire.write` always throws `IOException`; `PrintWriter` does not propagate it out of `print`, while `checkError()` returns `true`. This is a vital error-reporting distinction.

**Layer 9 — try-with-resources.** `write` throws `IOException("write-failed")`, then `close` also throws `IOException("close-failed")`. Java keeps the first as primary and attaches the close error as a suppressed exception. `target>source` shows resources close in reverse declaration order.

## 9. Reporting Errors at the Right Layer Without Losing Root Causes

A pipeline has many failure points; not all should be collapsed into "encoding error".

| Failure Point | Example | Typical Exception / Symptom | Sensible Handling |
| --- | --- | --- | --- |
| Opening file | Permission denied / bad path | `IOException` and specialized subtypes | Check path, permissions, report with context |
| Reading bytes | Bad disk / dropped connection | `IOException` | Do not assume input remains readable |
| Decoding bytes | Malformed UTF-8 structure | `MalformedInputException` if `REPORT` decoder, or replacement char if `REPLACE` | Report data error, source encoding, and offset if measurable |
| Reading lines | BufferedReader holds data while stream fails | `IOException` | Close, clean up per ownership, never publish incomplete data |
| Encoding chars | Unicode unmappable to target charset | `UnmappableCharacterException` if `REPORT` encoder | Pick right charset or reject data |
| Writing bytes | Disk full / connection reset | `IOException` | Mark output as potentially partially written |
| Flush | Underlying writer/stream fails | `IOException` | Do not report success; close/cleanup and decide retry |
| Close | Writing final bytes or closing device fails | `IOException` or suppressed | Report completion failure; log primary + suppressed |
| PrintWriter | I/O error recorded as internal state | `checkError()==true` | Check flag before reporting success |
| Publish | Final move/commit fails | Filesystem / backend exception | Preserve old state or handle staging per policy |

### 9.1. Never Catch `Exception` and Discard the Cause

Pattern to avoid:

```java
try {
    writer.write(text);
} catch (Exception ignored) {
    System.out.println("OK");
}
```

This snippet is **intentionally wrong**, assuming existing `writer` and `text`. It hides write failures, risking corrupted output being published.

A proper handler propagates the cause to the layer responsible for retry/publish decisions while cleaning up in `finally` or `try-with-resources`. If catching and wrapping in a new exception, preserve the cause via `new IOException("...", cause)` and retain relevant suppressed exceptions.

### 9.2. Successful Close Is One Step, Not a Durability Guarantee

Even when all `write/flush/close` calls succeed, an application may still need to:
- Verify byte counts, checksums, or schemas for critical destinations.
- Rename/move a temporary file to the official target.
- Sync to hardware if durability contracts demand it.
- Receive an ACK/commit from a service, queue, or database.

Log `SUCCESS` only after meeting the level of completion required by **the business contract**. Never promote a `BufferedWriter`-layer return into a system-level transaction commit claim.

## 10. Safer File Writing: Staging Before Publishing

A common scenario is overwriting a UTF-8 config file. Opening `Files.newBufferedWriter(target, UTF_8)` directly can create or truncate `target` before writing finishes. Encoding failures, hardware errors, flush errors, or close errors can leave a **partially written** file.

Staging model:

```text
Text data
     │
     ▼
UTF-8 Writer opened on a separate temp file
     │
     ▼
write / flush / close complete
     │
     ▼
Validate content/checksum if needed
     │
     ▼
Files.move(temp, target, ATOMIC_MOVE) when provider supports it
     │
     ▼
Publish official target
```

### Illustrative Helper Method

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

public final class StagedUtf8Writer {
    public static void publish(Path destination, String content)
            throws IOException {
        Path target = destination.toAbsolutePath();
        Path temp = Files.createTempFile(
                target.getParent(), ".writing-", ".tmp");
        boolean published = false;

        try {
            try (var out = Files.newBufferedWriter(
                    temp, StandardCharsets.UTF_8)) {
                out.write(content);
            }

            // Execute only after close succeeds.
            Files.move(temp, target, StandardCopyOption.ATOMIC_MOVE);
            published = true;
        } finally {
            if (!published) {
                Files.deleteIfExists(temp);
            }
        }
    }
}
```

`StagedUtf8Writer` is an illustrative snippet separate from the lab; it compiles on modern JDKs, while **successful execution depends on the filesystem**, path, and permissions. `ATOMIC_MOVE` is not supported on every provider; if unsupported, Java throws `AtomicMoveNotSupportedException`. **Never silently fall back to a non-atomic move** if business requirements mandate atomicity.

If the target file already exists, how a provider handles `ATOMIC_MOVE` and target replacement can be implementation-dependent; clarify overwrite policies and writer concurrency races before production use. Nor does atomic move guarantee fsync, power-loss safety, backups, permissions, symlink safety, or multi-file atomicity.

If `Files.deleteIfExists(temp)` also fails during cleanup, preserve/log the original error; in critical systems, design cleanup so it never accidentally masks the root cause.

## 11. Common Design Scenarios

### 11.1. Reading a UTF-8 Text File Line by Line

Use `Files.newBufferedReader(path, UTF_8)`, managed by `try-with-resources`. `readLine()` **strips line terminators**, so if exact line endings must be preserved, do not read and re-emit via `readLine/println` by default. Use `Reader.transferTo` (since Java 10) when transferring remaining characters stream-to-stream without line-by-line edits.

### 11.2. Writing Text Logs

If formatting is needed and `PrintWriter`'s error model is acceptable, check `checkError` where error detection matters. For pipelines requiring `IOException` throws on failure, `BufferedWriter` or a logging framework with explicit error and flushing policies is more suitable. Never close `System.out` / `System.err` while other application components share them.

### 11.3. Writing Multi-Byte Text to a Socket

An application-layer Writer may flush cleanly before the peer commits the message. Design framing, charset, end-of-message markers, ACKs, and timeouts separately. After `IOException`, avoid blind retries on the same stream; the peer may have read partial data. Close and open a fresh session per policy, using idempotency keys when operations have side effects.

### 11.4. Files with Untrusted Data

For CSV/JSON or text protocols requiring data fidelity, use `REPORT` decoders/encoders instead of silently turning corrupt bytes into `` or `?`. Even after decoding, still validate syntax/schemas; "valid UTF-8" never guarantees "valid or safe JSON/CSV".

### 11.5. Saving Critical Files Atomically

Open a Writer on a temporary file in the appropriate storage area, close cleanly, verify, and publish per policy. Never open the official target in truncate mode when the requirement is "keep the old version if writing the new one fails".

### 11.6. Multiple Buffer Layers

`BufferedWriter(OutputStreamWriter(BufferedOutputStream(...)))` can have a char buffer, an encoder internal buffer, and a byte buffer. Flush **the outermost wrapper** so the flush signal cascades through properly implemented layers. Never flush only the inner `OutputStream` while `BufferedWriter` still holds unpushed characters.

## 12. Common Mistakes

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Thinking `BufferedWriter.write` immediately sends bytes out | Write may only update the char buffer | Flush when protocol needs it; close at the end |
| Thinking `flush` equals `fsync` | Flush does not guarantee hardware durability | Use explicit durability mechanisms when needed |
| Catching errors only on `write`, ignoring `close` | Final bytes/buffers can fail during close | Use `try-with-resources` and check exceptions |
| Omitting Charset | Risks data contract/format mismatches | `StandardCharsets.UTF_8` or protocol-specified charset |
| Thinking wrong-charset reads always throw | May decode into other valid characters | Round-trip tests; `REPORT` decoder when needed |
| Using default `CharsetDecoder` thinking it always REPLACES | `newDecoder` defaults to REPORT | Configure `CodingErrorAction` explicitly |
| Thinking `OutputStreamWriter` with `Charset` always throws on unencodable chars | Standard constructor can replace characters | Supply a `REPORT`-configured `CharsetEncoder` |
| Thinking `PrintWriter.print` throws `IOException` like `BufferedWriter.write` | `PrintWriter` records an internal error flag | Check `checkError()` |
| Setting `autoFlush=true` and thinking every `write` flushes | Auto-flush only runs on certain print/format methods | Call `flush()` explicitly when needed |
| Closing an inner stream before its outer wrapper | Wrapper may still hold unflushed buffers | Close the owning outer layer; use try-with-resources |
| Closing caller-provided resources without agreement | Caller may still need them, causing cross-component bugs | Document ownership |
| Logging only primary error, dropping suppressed ones | Loses cleanup/close failures | Inspect `getSuppressed()` |
| Reporting success after `IOException` | Output may be partially written | Stage/transact and report failure |
| Using `BufferedReader.readLine` to copy exact newlines | `readLine` strips line separators | Use character-preserving transfer APIs or preserve endings explicitly |
| Comparing `char` counts to UTF-8 byte counts | One code point can span 2 UTF-16 chars and multiple bytes | Measure in the unit required by business logic |

## 13. Self-Guided Exercises with Solutions

### Exercise 1 — Ordering I/O Layers

Describe the processing order when writing a `String` to a UTF-8 file using `BufferedWriter(OutputStreamWriter(FileOutputStream))`.

**Answer:** Application supplies characters → `BufferedWriter` may buffer characters → `OutputStreamWriter` encodes characters to UTF-8 bytes → `FileOutputStream` writes bytes. When the outer writer closes, buffered data must be pushed down per contract. Whether bytes reach durable disk storage depends on filesystem/durability policy.

### Exercise 2 — Has Data Reached the Destination Yet?

```java
var buffer = new java.io.ByteArrayOutputStream();
var out = new java.io.BufferedWriter(
        new java.io.OutputStreamWriter(
                buffer, java.nio.charset.StandardCharsets.UTF_8), 32);
out.write("A");
```

**Question:** Can you assert `buffer.size()==1` yet?

**Answer:** Not from `write` alone, because the character may sit in the buffer. In the lab with a large enough buffer, size is `0` before flush and increases after flush. Close `out` properly upon completion.

### Exercise 3 — UTF-16 and UTF-8

How many Java `char` units, code points, and UTF-8 bytes are in `"A💡B"`?

**Answer:** `4` `char` units, `3` code points, and `6` UTF-8 bytes. `String.length()` does not return byte length.

### Exercise 4 — Detecting Malformed UTF-8

Bytes `0xC3 0x28` are read through `InputStreamReader` with a `REPORT` UTF-8 decoder. What happens?

**Answer:** `MalformedInputException` is thrown during reading. With a `REPLACE` bridge, you would get a replacement character without throwing, so choose the policy matching your data contract.

### Exercise 5 — Encoder Cannot Represent a Character

Writing `"é"` using US-ASCII with `CharsetEncoder.onUnmappableCharacter(REPORT)`. Which error fits?

**Answer:** `UnmappableCharacterException`, a form of `CharacterCodingException`/`IOException`. If the application allows replacing with `?`, document that policy instead of assuming data stays intact.

### Exercise 6 — `PrintWriter` Not Reporting via Catch

An `OutputStream` always throws `IOException` in `write(int)`. `PrintWriter` wraps it, calls `print("X")`, and sees no direct `IOException`. Does that mean writing succeeded?

**Answer:** No. `PrintWriter` records an error flag requiring `checkError()`. When exceptions are required as the error-reporting mechanism, use a throwing Writer or explicitly wrap error status.

### Exercise 7 — Error in `close`

You call `BufferedWriter.write` with no exception, yet `close` throws `IOException`. Can you report "file saved successfully"?

**Answer:** Not yet. Contents may not have been completely flushed. `try-with-resources` propagates the close error; publish only after all required steps succeed.

### Exercise 8 — Suppressed Exception

`write` throws `IOException("write-failed")` and `close` throws `IOException("close-failed")` inside the same `try-with-resources`. Which exception is primary?

**Answer:** `write-failed` is primary; `close-failed` is inside `getSuppressed()`. Tests should verify **exception types and error relationships**, rather than relying on system I/O classes' message strings.

### Exercise 9 — Resource Close Order

```java
try (var a = openA(); var b = openB()) {
    // ...
}
```

**Answer:** Java closes `b` then `a` upon exiting `try`. This snippet is illustrative since the factories are undefined; the runnable lab uses `CloseTrace` and prints `target>source`.

### Exercise 10 — Multiple Buffers and Flush

With `BufferedWriter(OutputStreamWriter(BufferedOutputStream(...)))`, if you only call `flush` on the inner `BufferedOutputStream`, are characters newly written to BufferedWriter guaranteed to reach the destination?

**Answer:** No. The outer char buffer may not have pushed data down yet. Call `flush` on **the outermost wrapper** when the protocol needs all buffered data sent, while remembering flush itself is neither fsync nor a remote ACK.

### Exercise 11 — Transferring Reader to Writer and Closing

`reader.transferTo(writer)` returns a `long` with no error. Does it automatically `flush` or `close` the Writer? Does that mean the backend committed?

**Answer:** No. `Reader.transferTo` transfers characters and returns the character count on normal completion without flushing or closing. The owner must still close and execute commit/publish steps per contract.

### Exercise 12 — Safe Output Copy

An application must preserve the old configuration file if writing the new version fails. Is writing directly with `Files.newBufferedWriter(target, UTF_8)` appropriate?

**Answer:** Not if preserving the old file is mandatory. Default Writers can truncate the target file upon opening. Write to a temporary file, close cleanly, validate, and publish via an appropriate atomic/transactional mechanism, handling filesystems that lack support.

## 14. Checklist Before Completing an I/O Pipeline

- [ ] Know exactly which streams carry bytes, which carry characters, and which layer encodes/decodes.
- [ ] Have an explicit `Charset` for interchanged data; round-trip test with non-ASCII characters.
- [ ] Choose `REPLACE`/`REPORT`/`IGNORE` policy for malformed/unmappable data to prevent silent data loss.
- [ ] Understand `BufferedWriter.write` may not immediately push bytes to the sink.
- [ ] Call `flush` when protocols need it, without assuming flush equals fsync/commit.
- [ ] Ensure `close` runs and close-time errors are observed.
- [ ] Use `try-with-resources`; clearly define which resources the scope owns.
- [ ] Never close inner layers before outer layers while outer buffers remain unflushed.
- [ ] Check `PrintWriter.checkError` whenever `PrintWriter` is used on critical write paths.
- [ ] Never report success if an `IOException` occurs during read/write/flush/close/publish.
- [ ] Retain both primary and suppressed exceptions in logging/diagnostics.
- [ ] Never assume data arrived intact when an I/O error occurs mid-stream.
- [ ] For critical files, have staging or appropriate recovery policies.
- [ ] Never use `String.length()` as UTF-8 byte length.
- [ ] Run `CharsetLayerLifecycleLab.java` and verify all **15 stdout lines**.
- [ ] Ensure unit tests do not depend on console encoding or OS exception messages.

## 15. Conclusion

When managing charset-aware I/O, think in **layers**: byte streams handle bytes; `InputStreamReader/OutputStreamWriter` convert by charset; `BufferedReader/BufferedWriter` optimize with buffering; `PrintWriter` supports formatting yet reports errors via a flag; `try-with-resources` manages closing and suppressed exceptions. **`write`, `flush`, `close`, and `commit/publish` are not a single event**.

Define ownership, charset, malformed/unmappable data policies, and success criteria explicitly. Once every layer's responsibility is clear, you can write Java 10+ code that is clean, testable, and solid on today's supported JDKs.

## Official Documentation

- [Java SE 25 API — InputStreamReader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/InputStreamReader.html): byte → char bridge, charset, and read-ahead behavior.
- [Java SE 25 API — OutputStreamWriter](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/OutputStreamWriter.html): char → byte bridge, charset encoder, buffer, flush, and close.
- [Java SE 25 API — BufferedReader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/BufferedReader.html): buffered reading and `readLine`.
- [Java SE 25 API — BufferedWriter](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/BufferedWriter.html): character buffering, flush/close.
- [Java SE 25 API — Writer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/Writer.html) and [OutputStream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/OutputStream.html): `write`, `flush`, `close`.
- [Java SE 25 API — PrintWriter](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/PrintWriter.html): auto-flush, `checkError`, and internal error state.
- [Java SE 25 API — CharsetDecoder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/CharsetDecoder.html), [CharsetEncoder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/CharsetEncoder.html), and [CodingErrorAction](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/CodingErrorAction.html): `REPORT/REPLACE/IGNORE`.
- [Java SE 25 API — Files](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html): buffered Reader/Writer factories, file moves.
- [Java SE 25 API — Reader.transferTo](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/Reader.html#transferTo(java.io.Writer)): method added in Java 10, does not auto-close.
- [Java Language Specification §14.20.3 — try-with-resources](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.20.3): closing order and suppressed exceptions.
