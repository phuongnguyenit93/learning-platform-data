# OutputStream.nullOutputStream and Discard Sinks (Java 11+)

**Topic: Byte stream.** `OutputStream` is the abstract class for byte destinations in Java: memory, files, network connections, or a special destination. Since Java 11, `OutputStream.nullOutputStream()` creates a **destination that accepts and discards all bytes written to it**, suitable when an API requires an `OutputStream` but the program does not need to store the result. This is an official JDK API and still exists in modern Java.

This lesson focuses on the byte stream contract, `write/flush/close` behavior, usage with `InputStream.transferTo`, comparison with storage destinations, buffer handling, practical scenarios, and testing. The standalone programs below are compatible with Java 11 and later.

## 1. The Concept of a "Discard Sink"

Consider a method:

```java
void exportData(OutputStream destination) throws IOException
```

This is an **illustrative signature**. The `exportData` method can write bytes without knowing whether the destination is a file, memory, or a receiver that does not retain data. If you only need to run the export process while discarding the output, pass:

```java
try (OutputStream sink = OutputStream.nullOutputStream()) {
    exportData(sink);
}
```

The snippet assumes `exportData` exists and `java.io.OutputStream` is imported.

This destination is often called a **null sink** or **discard sink**. Distinguish clearly:

- `OutputStream.nullOutputStream()` returns **a real `OutputStream` object**, on which `write(...)` may be called while open.
- `OutputStream destination = null;` is just a **`null` reference**; calling `destination.write(...)` throws `NullPointerException`.
- A null sink **does not store bytes for reading back**, has no method like `toByteArray()`, and creates no destination file or record.
- Operations **upstream of the sink** still execute: reading the source, computing, encoding, buffering, logging, calculating digests. Discarding bytes at the end of a pipeline does not eliminate the work of producing those bytes.

Each call to `OutputStream.nullOutputStream()` creates a new stream. Therefore, closing one stream does not automatically close another stream created from an independent call.

## 2. API, Lifecycle, and Exact Rules

Signature added in Java 11:

```java
public static OutputStream nullOutputStream()
```

No external library is required; only `java.io.OutputStream`. The returned stream is **initially open**.

| Method | While stream is open | After `close()` |
| --- | --- | --- |
| `write(int b)` | Accepts and discards one byte | Throws `IOException` |
| `write(byte[] b)` | Accepts and discards bytes in the array | Throws `IOException` |
| `write(byte[] b, int off, int len)` | Accepts and discards the selected byte slice | Throws `IOException` |
| `flush()` | Does nothing | **Still does nothing** |
| `close()` | Closes stream | Subsequent calls have no effect |

The `IOException` rule in the table applies to **`write` calls with valid arguments**. Do not use the table to guess exception precedence when simultaneously passing a null array or invalid index range to an already-closed stream.

`write(byte[])` accepts a byte array; `write(b, off, len)` accepts a slice starting at index `off` with length `len`. Under the `OutputStream` contract, a `null` array is an invalid argument and out-of-bounds `off/len` ranges are errors; the sink discarding bytes **does not turn invalid arguments into valid data**.

**Special detail to remember:** The Javadoc for `OutputStream.nullOutputStream()` specifies that `flush()` does nothing even after the stream is closed. This is the contract of the **null sink**, not a conclusion for every `OutputStream` or wrapper.

## 3. Basic Example: The `write` Overloads

File **`NullSinkBasics.java`**:

```java
import java.io.IOException;
import java.io.OutputStream;

public class NullSinkBasics {
    public static void main(String[] args) throws IOException {
        byte[] payload = {10, 20, 30, 40};

        try (OutputStream sink = OutputStream.nullOutputStream()) {
            sink.write(65);
            sink.write(payload);
            sink.write(payload, 1, 2);
            sink.flush();
            System.out.println("Writes completed");
        }

        System.out.println("No output bytes retained");
    }
}
```

Compile and run with JDK 11 or later:

```bash
javac --release 11 -encoding UTF-8 NullSinkBasics.java
java NullSinkBasics
```

Stdout:

```text
Writes completed
No output bytes retained
```

`write(65)` supplies a byte with value 65; `write(payload)` supplies four bytes; `write(payload, 1, 2)` supplies bytes 20 and 30. Every byte is discarded upon reaching `sink`. The two stdout lines appear because `System.out` is a separate stream pointing to the console, **not** because the null sink retained or printed the payload.

Under the general `OutputStream.write(int)` contract, only the low eight bits of the `int` argument are used as the output byte. With a null sink, that byte is not stored, so there is no way to read it back or verify it from output data.

## 4. Comparison with Data-Storing `OutputStream`s

| Destination type | Is data retained? | Suitable scenario |
| --- | --- | --- |
| `OutputStream.nullOutputStream()` | No | Running a write path while discarding the result |
| `ByteArrayOutputStream` | Yes, in memory | Needing to inspect or retrieve bytes for further processing |
| `FileOutputStream` | Yes, at a file destination | Needing to create/update a file per contract |

`ByteArrayOutputStream` may allocate/resize memory to store the payload. If you only want to throw away the payload, using it and discarding `toByteArray()` causes unnecessary memory usage.

### One Export Function, Two Destinations

File **`SinkComparison.java`**:

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;

public class SinkComparison {
    static void export(OutputStream out) throws IOException {
        out.write("Java 11".getBytes(StandardCharsets.UTF_8));
    }

    public static void main(String[] args) throws IOException {
        ByteArrayOutputStream memory = new ByteArrayOutputStream();
        export(memory);

        try (OutputStream discard = OutputStream.nullOutputStream()) {
            export(discard);
        }

        System.out.println("retained: "
                + new String(memory.toByteArray(), StandardCharsets.UTF_8));
        System.out.println("retained byte count: " + memory.size());
        System.out.println("discarded: no stored bytes");
    }
}
```

```bash
javac --release 11 -encoding UTF-8 SinkComparison.java
java SinkComparison
```

```text
retained: Java 11
retained byte count: 7
discarded: no stored bytes
```

`export` does not need to know what kind of stream it was given. With `memory`, seven UTF-8 bytes are stored and can be read back; with `discard`, they are dropped. The `"discarded"` line is a message describing the sink contract, not the result of an inspection method on the null sink.

**Testing contents:** If the goal is proving a serializer produces JSON, CSV, or a binary payload **byte-for-byte**, use `ByteArrayOutputStream` and compare the output. Successfully writing to a null sink **does not prove** the generated bytes are correct.

## 5. Draining a Source and Discarding Bytes with `InputStream.transferTo`

`InputStream.transferTo(OutputStream)` exists since Java 9 and still applies in Java 11+. It reads bytes from the source until the end and transfers the read bytes to the `OutputStream`. If all operations succeed, the return value is the **number of bytes transferred**, even if the sink retains nothing.

Illustrative snippet inside a method having an `InputStream` variable `source`:

```java
long numberOfBytes = source.transferTo(OutputStream.nullOutputStream());
```

Use `try-with-resources` if the method owns the source/destination. Do not confuse the number of transferred bytes with the number of Unicode characters.

### Standalone Runnable Example: TransferToDiscard.java

```java
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;

public class TransferToDiscard {
    public static void main(String[] args) throws IOException {
        String text = "A\u00E9B";
        byte[] encoded = text.getBytes(StandardCharsets.UTF_8);

        try (InputStream source = new ByteArrayInputStream(encoded);
             OutputStream sink = OutputStream.nullOutputStream()) {
            long transferred = source.transferTo(sink);

            System.out.println("UTF-16 units: " + text.length());
            System.out.println("UTF-8 bytes: " + encoded.length);
            System.out.println("transferred: " + transferred);
            System.out.println("remaining: " + source.available());
        }
    }
}
```

```bash
javac --release 11 -encoding UTF-8 TransferToDiscard.java
java TransferToDiscard
```

```text
UTF-16 units: 3
UTF-8 bytes: 4
transferred: 4
remaining: 0
```

The letter `é` (U+00E9) takes 2 UTF-8 bytes, while `A` and `B` take 1 byte each: 4 bytes total. `transferTo` reflects the **actual bytes transferred**, not character count. `source.available() == 0` holds here because the source is an exhausted `ByteArrayInputStream`; for an arbitrary `InputStream`, `available() == 0` does not necessarily prove EOF.

**What still happens:** the system still reads the source, allocates buffers (depending on implementation), and can encounter `IOException` on the source. The null sink only drops bytes at the **destination**; it does not make reading free.

If you already have `byte[] data` and only want its length, `data.length` is simpler and more direct than wrapping it in `ByteArrayInputStream` and passing it to a null sink.

## 6. Using as the Final Sink of a Byte-Processing Pipeline

In a pipeline, data can be processed in a **wrapper** before reaching the null sink. For example, `DigestOutputStream` updates a `MessageDigest` from the bytes written, then forwards those bytes to the underlying destination.

File **`DigestWithoutStorage.java`**:

```java
import java.io.IOException;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.security.DigestOutputStream;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

public class DigestWithoutStorage {
    public static void main(String[] args)
            throws IOException, NoSuchAlgorithmException {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");

        try (OutputStream out = new DigestOutputStream(
                OutputStream.nullOutputStream(), digest)) {
            out.write("Java".getBytes(StandardCharsets.UTF_8));
        }

        byte[] hash = digest.digest();
        System.out.println("SHA-256 bytes: " + hash.length);
        System.out.println("Output stored in null sink: false");
    }
}
```

```bash
javac --release 11 -encoding UTF-8 DigestWithoutStorage.java
java DigestWithoutStorage
```

```text
SHA-256 bytes: 32
Output stored in null sink: false
```

`SHA-256` has a 32-byte digest, and the wrapper computes it as bytes flow through. The null sink does not compute checksums itself; its role is solely to discard bytes after the wrapper. If data is already in a byte array, calling `digest.update(bytes)` directly is usually simpler. The stream approach is more useful when the data-producing code only accepts an `OutputStream`.

If a `BufferedOutputStream` is placed in front of a null sink, that wrapper can still buffer bytes temporarily in memory. Thus "a null sink stores no data" is a fact **about the final destination**, not a guarantee that the whole pipeline uses no buffers or allocates no memory.

## 7. Lifecycle: `close` and `IOException`

A null sink is open upon creation. `close()` closes it; calling `close()` again has no effect. After closing, **`write` calls with valid arguments throw `IOException`**. `flush()` alone still does nothing even when closed.

File **`NullSinkLifecycle.java`**:

```java
import java.io.IOException;
import java.io.OutputStream;

public class NullSinkLifecycle {
    public static void main(String[] args) throws IOException {
        OutputStream sink = OutputStream.nullOutputStream();

        sink.write(1);
        sink.write(new byte[] {2, 3});
        sink.flush();

        sink.close();
        sink.close();
        sink.flush();

        try {
            sink.write(4);
            System.out.println("unexpected");
        } catch (IOException expected) {
            System.out.println("write(int) after close: IOException");
        }

        try {
            sink.write(new byte[] {5, 6});
            System.out.println("unexpected");
        } catch (IOException expected) {
            System.out.println("write(byte[]) after close: IOException");
        }

        try {
            sink.write(new byte[] {7, 8}, 0, 2);
            System.out.println("unexpected");
        } catch (IOException expected) {
            System.out.println("write(range) after close: IOException");
        }

        System.out.println("repeated close and flush: OK");
    }
}
```

```bash
javac --release 11 -encoding UTF-8 NullSinkLifecycle.java
java NullSinkLifecycle
```

```text
write(int) after close: IOException
write(byte[]) after close: IOException
write(range) after close: IOException
repeated close and flush: OK
```

Prefer `try-with-resources` when creating streams within a scope, even though a null sink opens no file resource. If a wrapper sits above the sink, the **wrapper's** closing behavior must be evaluated according to the wrapper's contract; do not generalize the null sink's `flush()` rule to all streams.

A function passed an `OutputStream` from outside normally does not close the stream itself unless the resource ownership contract requires it. Conversely, the code that creates the stream should generally be responsible for closing it.

## 8. Invalid Arguments: Discarding Bytes Does Not Mean Ignoring Errors

`write(byte[] b)` and `write(byte[] b, int off, int len)` require valid arguments. Under the general contract:

- `b == null` is a `NullPointerException` error.
- `off < 0`, `len < 0`, or an `off/len` slice outside the array is an `IndexOutOfBoundsException` error.
- `len == 0` is a valid empty slice if `off` is within valid bounds.
- After `close()`, a **valid-argument** write to a null sink must throw `IOException`.

When multiple error conditions hold simultaneously (such as a closed stream and a null array), **do not write logic depending on which error is reported first** without a specific contract. The clearest testing strategy is separating invalid-input cases from closed-state cases.

`OutputStream.nullOutputStream()` is a real object. Passing a `null` reference into an API expecting an `OutputStream` may throw an NPE per its contract; that is completely different from passing a valid null sink.

## 9. When to Use, When Not to Use?

**Use a null sink when:**

1. A byte-producing API requires an `OutputStream`, and you only want to run the code **without keeping the output**.
2. You want to drain data from an `InputStream` via `transferTo` while having no need to store the destination bytes.
3. A wrapper produces a useful side effect, such as computing a digest/checksum, while the final output payload is unneeded.
4. You want to inject a destination based on environment or runtime mode into the same export function.

**Do not use a null sink to:**

- Verify the **correctness of an emitted payload**: use `ByteArrayOutputStream` or a sink capable of observing bytes.
- Write data users will need to retrieve later: a null sink has no file or byte array to recover from.
- Benchmark disk or network write speed: a null sink lacks the I/O cost of a real destination.
- Assume upstream errors vanish: serializers, read sources, encoders, checksums, or wrappers can still fail.
- Claim sensitive data never appears in memory/logs: discarding payload at the sink does not erase copies already created upstream.

Avoid globally swapping `System.out` with `PrintStream(OutputStream.nullOutputStream())` just to "hide logs" in a general application: this can suppress diagnostic information from other components. Use dependency injection or pass the sink only to the specific function whose output should be discarded.

### Differences from Similarly Named APIs

- `InputStream.nullInputStream()`, also since Java 11, is an **empty read source** (hits EOF), not a byte-receiving sink.
- `Writer.nullWriter()` is a **character-discarding destination** at the `Writer` layer, whereas `OutputStream.nullOutputStream()` discards **bytes**. When converting strings to bytes, choose an explicit charset such as `StandardCharsets.UTF_8`.
- `ByteArrayOutputStream` stores bytes; `FileOutputStream` writes files. There is no `read()` API on a write-only `OutputStream`.

## 10. Executable Regression Test Suite

We should test the **open path**, **closed path**, **invalid arguments**, and **`InputStream.transferTo`**. Do not test merely that "no file appeared": that does not prove closing rules or exception behavior.

The example below uses `AssertionError` directly. Reason: Java's `assert` statement may not run if the JVM is launched without `-ea`.

File **`NullOutputStreamRegression.java`**:

```java
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;

public class NullOutputStreamRegression {
    private static int checks = 0;

    private static void check(String name, boolean condition) {
        checks++;
        if (!condition) {
            throw new AssertionError(name);
        }
    }

    @FunctionalInterface
    interface IoAction {
        void run() throws IOException;
    }

    private static void expectIOException(String name, IoAction action) {
        boolean thrown = false;
        try {
            action.run();
        } catch (IOException expected) {
            thrown = true;
        }
        check(name, thrown);
    }

    public static void main(String[] args) throws IOException {
        OutputStream sink = OutputStream.nullOutputStream();
        byte[] input = {1, 2, 3, 4};

        sink.write(255);
        sink.write(input);
        sink.write(input, 1, 2);
        sink.write(input, input.length, 0);
        sink.flush();
        check("writes while open", true);

        boolean nullRejected = false;
        try {
            sink.write((byte[]) null);
        } catch (NullPointerException expected) {
            nullRejected = true;
        }
        check("null array rejected", nullRejected);

        boolean rangeRejected = false;
        try {
            sink.write(input, 3, 2);
        } catch (IndexOutOfBoundsException expected) {
            rangeRejected = true;
        }
        check("invalid range rejected", rangeRejected);

        sink.close();
        sink.close();
        sink.flush();
        check("close and flush", true);

        expectIOException("closed write(int)", () -> sink.write(1));
        expectIOException("closed write(byte[])", () -> sink.write(input));
        expectIOException("closed write(range)", () -> sink.write(input, 0, 2));

        byte[] bytes = "Java".getBytes(StandardCharsets.UTF_8);
        try (ByteArrayInputStream source = new ByteArrayInputStream(bytes);
             OutputStream discard = OutputStream.nullOutputStream()) {
            long amount = source.transferTo(discard);
            check("transferred count", amount == bytes.length);
            check("source consumed", source.available() == 0);
        }

        System.out.println("PASS: " + checks + " checks");
    }
}
```

```bash
javac --release 11 -encoding UTF-8 NullOutputStreamRegression.java
java NullOutputStreamRegression
```

```text
PASS: 9 checks
```

Check count: one open-writes group, one null array, one invalid range, one close/flush, three writes after close, and two transfer checks = **9**. On failure, the program throws `AssertionError` with the condition name. In real projects, you can translate these cases into JUnit tests, adding failing I/O sources and application-specific wrappers.

| Case | Expectation |
| --- | --- |
| `write(int)`, `write(byte[])`, `write(range)` while open | Accepts bytes, stores no result |
| `write(byte[])` with null array while open | `NullPointerException` |
| `write(range)` with invalid offset/length while open | `IndexOutOfBoundsException` |
| Multiple `close()` calls | No error |
| `flush()` after `close()` | Does nothing |
| Valid `write` calls after closing | `IOException` |
| `transferTo` from `ByteArrayInputStream` | Accurate byte count, source fully drained |

## 11. Reinforcement Questions

**1.** Does `OutputStream.nullOutputStream().write(65)` print `A` to the console?

**2.** After `sink.close()`, do `sink.flush()` and `sink.write(1)` produce the same outcome?

**3.** Given a `ByteArrayInputStream` containing 100 bytes, does `source.transferTo(OutputStream.nullOutputStream())` always return 0 just because the sink discards data?

**4.** To test whether a serializer outputs the exact expected bytes, what kind of sink should you use?

**5.** Is `OutputStream.nullOutputStream()` the same as a `null` reference?

**6.** Does wrapping a null sink in `BufferedOutputStream` guarantee the entire pipeline uses no buffer memory?

**Answers:** 1. No, the byte is discarded and the console is a different stream. 2. No: `flush()` is a no-op, whereas `write` after closing throws `IOException`. 3. No: if the whole source transfers successfully, it returns 100 because it counts bytes transferred. 4. `ByteArrayOutputStream` or a test sink that allows comparing bytes. 5. No: a null sink is a valid `OutputStream` object. 6. No: the wrapper can still allocate buffers even though the final destination discards data.

## Official References

- [Java 11 — OutputStream.nullOutputStream, write, flush, close](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/io/OutputStream.html).
- [Java 25 — OutputStream.nullOutputStream (API still exists)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/OutputStream.html).
- [Java 11 — InputStream.transferTo and nullInputStream](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/io/InputStream.html).
- [Java 11 — ByteArrayOutputStream](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/io/ByteArrayOutputStream.html).
- [Java 11 — DigestOutputStream](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/security/DigestOutputStream.html).
- [Java 11 — Writer.nullWriter](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/io/Writer.html).
