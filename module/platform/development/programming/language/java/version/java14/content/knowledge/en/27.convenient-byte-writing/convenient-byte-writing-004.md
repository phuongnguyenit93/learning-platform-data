# Effect of `autoFlush` When Writing Byte Arrays with `PrintStream` (Java 14+)

> **Objective:** properly understand the `autoFlush` mechanism of `java.io.PrintStream` when writing `byte[]`: when `autoFlush=true`, **each byte array write operation is permitted to invoke `flush()` on the destination stream**, even when the bytes **do not** contain a newline character; when `autoFlush=false`, that operation does not automatically trigger a flush under `PrintStream`'s rules. This lesson distinguishes `writeBytes(byte[])` and the two overloads `write(byte[])`, `write(byte[],off,len)` from `write(int)`, explains binary data versus text encoding, buffer flushing, and how to detect I/O errors. The `PrintStream.writeBytes(byte[])` API and `PrintStream.write(byte[])` override were added in **Java 14** and remain applicable in current Java SE; the program runs on **JDK 17+**, verified on OpenJDK 24.

## 1. Context: How Does `PrintStream` Write Bytes and Text?

`PrintStream` is a stream wrapping an `OutputStream` to provide convenient `print`, `println`, `printf`, `format`, and data-writing operations. It is also the type of `System.out` / `System.err`. A `PrintStream` object can be constructed with an `autoFlush` flag alongside an explicit `Charset`:

```java
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;

PrintStream stream = new PrintStream(
    outputStream, true, StandardCharsets.UTF_8);
```

This is a **snippet** inside a method that has an `OutputStream outputStream` variable owned by the application. `true` is the `autoFlush` flag; `UTF_8` is used **when converting characters to bytes** by `print`/`println`, without altering the values of raw bytes sent via `writeBytes`.

There are two distinct write paths:

- **Writing raw bytes:** `writeBytes(byte[])`, `write(byte[])`, `write(byte[],int,int)`, `write(int)`. The bytes you pass are sent **with their exact values**, without automatic conversion via `Charset`.
- **Writing as text:** `print(String)`, `println(String)`, `printf(...)`, etc. Characters are encoded into bytes using the `PrintStream`'s charset; newline operations also have API-specific rules.

This lesson focuses on **the effect of `autoFlush` when writing byte arrays**, without conflating it with the behavior of all Java streams or the concept of text line endings.

## 2. Exactly When Does `PrintStream` Auto-Flush?

Java SE 17/25/26 Javadoc states: if automatic flushing is enabled, `PrintStream` invokes `flush` on the underlying stream **after a byte array is written**, when one of the `println` methods is invoked, or when a newline character or byte `'\n'` is written.

| Operation on `PrintStream` | With `autoFlush=true` | With `autoFlush=false` |
|---|---|---|
| `writeBytes(byte[])` | **Flushes after the array write operation**, even without `'\n'` | Does not auto-flush due to the array operation |
| `write(byte[])` | **Flushes after the array write operation** | Does not auto-flush due to the array operation |
| `write(byte[], off, len)` | **Flushes after the array write operation** | Does not auto-flush due to the array operation |
| `write(int b)` with `b == '\n'` | **Flushes** due to the newline byte | Does not auto-flush |
| `write(int b)` with `b != '\n'` | Does not auto-flush under `write(int)` rules | Does not auto-flush |
| `println(...)` | **Flushes** when calling `println` | Does not auto-flush due to `println` |
| `print(String)` / `printf(...)` | May flush due to newline rules or internal encoding paths; see `println` when clear line boundaries are needed | Do not rely on it as a guarantee of pushing data to the destination |
| Explicit `flush()` call | Flushes regardless of `autoFlush` | Flushes regardless of `autoFlush` |
| `close()` | Performs completion/closing operations on the destination stream | Performs completion/closing operations on the destination stream |

**Most common misconception:** `autoFlush=true` **does not mean "flush only when a newline is encountered"**. The byte array `{'A','B'}` contains no `'\n'`, yet `print.writeBytes(new byte[]{'A','B'})` still triggers a flush. This is a notable contract of `PrintStream`, differing from line-buffering intuition from some other libraries.

**Do not confuse `flush()` with physical synchronization:** calling `flush` on a destination `OutputStream` means requesting that bytes held in the destination stream's buffer layer be pushed down to the next layer. That **does not by itself guarantee** data has been fsynced to disk, transmitted completely to a network peer, or immediately visible to a user on a terminal.

## 3. Why Is `writeBytes(byte[])` Especially Suitable Since Java 14?

Starting in Java 14, `PrintStream` provides the convenient method:

```java
public void writeBytes(byte[] buf)
```

Meaning: writes **all** bytes in `buf`, equivalent to:

```java
stream.write(buf, 0, buf.length);
```

The documentation also defines `PrintStream.write(byte[])` to write the whole array with the same effect. The important difference for callers is **the checked exception in the signature**:

| API | Must handle `IOException` at compile time? | Flushes when `autoFlush=true`? |
|---|---|---|
| `PrintStream.writeBytes(byte[])` | **No** | Yes |
| `PrintStream.write(byte[],int,int)` | **No** | Yes |
| `PrintStream.write(byte[])` | **Yes**, because the signature declares `throws IOException` | Yes |
| `PrintStream.write(int)` | **No** | Only on newline byte |

Example inside a Java method:

```java
byte[] payload = {65, 66, 67};

stream.writeBytes(payload);             // Java 14+, no checked IOException
stream.write(payload, 0, payload.length); // Equivalent in data
stream.write(payload);                  // Signature has throws IOException
```

**Why does `write(byte[])` declare `IOException`?** It overrides `FilterOutputStream.write(byte[])` and must maintain a compatible signature. However, `PrintStream`'s Javadoc explicitly states this override **does not actually throw `IOException`**; I/O errors are recorded in the internal error flag like other `PrintStream` methods.

**Do not think the three calls above should be run sequentially to "write once"**: the snippet merely compares APIs. Executing all three would **write the payload three times**, and if `autoFlush=true`, each one may trigger a flush. In an application, pick **one** appropriate method.

### `writeBytes` Does Not Convert a `String` to Bytes

```java
byte[] utf8 = "Xin chào".getBytes(StandardCharsets.UTF_8);
stream.writeBytes(utf8);
```

The snippet above **explicitly** encodes a `String` as UTF-8 first and then writes the bytes. If you already have bytes from a protocol, file, or network, `writeBytes` **does not** turn them into text and does not generate newlines. Conversely:

```java
stream.println("Xin chào");
```

is a text operation: the `PrintStream`'s charset is used, followed by a line separator according to `println`'s rules.

**Note that `print(byte[])` has no dedicated overload** for pushing raw bytes. Therefore, do not use `print(bytes)` expecting to write each byte; a `byte[]` passed through `print(Object)` can print an object representation rather than the binary payload.

## 4. Control Case: `write(int)` and a Single Newline Byte

```java
PrintStream stream = new PrintStream(
    outputStream, true, StandardCharsets.UTF_8);

stream.write('A');   // No reason to auto-flush because this is not a newline.
stream.write('\n');  // Auto-flushes when autoFlush=true.
```

This is a snippet with a pre-existing `OutputStream outputStream`. Each `write(int)` sends only **the low 8 bits** of the integer; do not treat it as a method that encodes an arbitrary Unicode Java `char`. For `'\n'`, the byte value is `10` in ASCII/UTF-8, so newline behavior is clear.

Two questions should be separated:

- If passing a byte `10` **via `write(int)`**, when autoFlush is enabled it triggers a flush because it is a newline.
- If passing the array `{65,66}` **via `writeBytes`**, autoFlush still triggers a flush **without needing byte 10**.

Do not say "every `write` call flushes" to describe all overloads. More accurately, it depends **on the kind of operation**. `write(int)` on a non-newline character differs from `write(byte[])` in its flush condition.

### The Empty Array Case

Per the implementation requirements, `writeBytes(buf)` is equivalent to `write(buf,0,buf.length)`. With `new byte[0]`, there are no new data bytes, yet **the array write call still takes place**; on OpenJDK 24, with `autoFlush=true`, it **still invokes flush**.

This is easily overlooked when writing multiple chunks:

```java
stream.writeBytes(new byte[0]); // Adds no bytes, yet may still flush.
```

Do not use `writeBytes(new byte[0])` as an intentional "flush command": calling `stream.flush()` is much clearer. An empty array produces no data, and actual flushing details may depend on implementation specifics; prefer an explicit flush call when that is the code's intent.

## 5. How Does `autoFlush` Affect `BufferedOutputStream`?

`PrintStream` often wraps a `BufferedOutputStream` buffering layer:

```text
PrintStream (autoFlush=true / false)
            |
            v
BufferedOutputStream (buffer capacity)
            |
            v
FileOutputStream / Socket OutputStream / byte sink
```

Suppose you pass the 4 bytes `PING` to `PrintStream` via `writeBytes` while the underlying buffer is not yet full:

- With **`autoFlush=false`**, the data may remain inside `BufferedOutputStream`, not yet transferred to the final output stream. You may still observe data in various buffer layers, so do not assume the destination layer received it immediately.
- With **`autoFlush=true`**, after the array write, `PrintStream` requests a flush on the underlying layer; `BufferedOutputStream.flush()` pushes buffered bytes down to the next output stream.
- In both modes, calling `print.flush()` explicitly attempts to flush the wrapped layer and downstream layers per the API contract.

**Observation model using an in-memory buffer in Java (no network or disk):**

```java
ByteArrayOutputStream sink = new ByteArrayOutputStream();
try (PrintStream print = new PrintStream(
        new BufferedOutputStream(sink, 64),
        false, StandardCharsets.UTF_8)) {
    print.writeBytes("PING".getBytes(StandardCharsets.UTF_8));
    System.out.println(sink.size()); // 0 in this example: 4 bytes have not crossed the 64 B buffer.
    print.flush();
    System.out.println(sink.size()); // 4: pushed down to ByteArrayOutputStream.
}
```

This complete snippet requires the corresponding `java.io` imports and fits inside a method. The result does not describe **when bytes go out over the network**: the final sink here is an in-memory byte array, and `ByteArrayOutputStream.flush()` does not need to push data to any device.

**Performance impact:** if writing thousands of very small arrays with `autoFlush=true` through a `BufferedOutputStream`, each write can negate batching benefits and increase flush calls down to the I/O layer; depending on the filesystem/socket, this may raise overhead, reduce throughput, or increase small writes. Enable `autoFlush` when frequent updates or low latency are needed, and disable it to manage batch boundaries when throughput is prioritized — **measure with a real workload** before drawing speed conclusions.

## 6. Complete, Accurately Verified Java 17+ Program

Create the file **`PrintStreamAutoFlushArrayDemo.java`** below. The program uses three illustrative techniques:

1. `CountingOutputStream` records **the number of `flush()` calls received** from `PrintStream`. It is a subclass of `ByteArrayOutputStream`; counting flushes is separate from bytes already residing in the in-memory array.
2. `bufferVisibility` places a `BufferedOutputStream` in between to observe whether bytes reach the sink before a manual flush.
3. `FailingOutputStream` intentionally throws `IOException` to verify `PrintStream.checkError()`.

```java
import java.io.BufferedOutputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

public class PrintStreamAutoFlushArrayDemo {
    static final class CountingOutputStream extends ByteArrayOutputStream {
        private int flushCalls;

        @Override
        public void flush() throws IOException {
            super.flush();
            flushCalls++;
        }

        int flushCalls() {
            return flushCalls;
        }
    }

    static void measure(String label, boolean autoFlush) throws IOException {
        CountingOutputStream target = new CountingOutputStream();
        try (PrintStream print =
                 new PrintStream(target, autoFlush, StandardCharsets.UTF_8)) {
            System.out.println(label + ".start=" + target.flushCalls());

            print.writeBytes(new byte[] {'A', 'B'});
            System.out.println(label + ".writeBytes=" + target.flushCalls());

            print.write('C');
            System.out.println(label + ".writeC=" + target.flushCalls());

            print.write('\n');
            System.out.println(label + ".writeNewline=" + target.flushCalls());

            print.write(new byte[] {'D', 'E'}, 0, 2);
            System.out.println(label + ".writeSlice=" + target.flushCalls());

            print.writeBytes(new byte[0]);
            System.out.println(label + ".writeEmpty=" + target.flushCalls());

            print.write(new byte[] {'F', 'G'});
            System.out.println(label + ".writeArray=" + target.flushCalls());

            print.flush();
            System.out.println(label + ".manualFlush=" + target.flushCalls());
            System.out.println(label + ".bytes=" +
                Arrays.toString(target.toByteArray()));
        }
    }

    static void bufferVisibility(String label, boolean autoFlush) {
        ByteArrayOutputStream target = new ByteArrayOutputStream();
        try (PrintStream print = new PrintStream(
                new BufferedOutputStream(target, 64),
                autoFlush, StandardCharsets.UTF_8)) {
            print.writeBytes("PING".getBytes(StandardCharsets.UTF_8));
            System.out.println(label + ".beforeManual=" + target.size());
            print.flush();
            System.out.println(label + ".afterManual=" + target.size());
        }
    }

    static final class FailingOutputStream extends OutputStream {
        @Override
        public void write(int b) throws IOException {
            throw new IOException("simulated failure");
        }

        @Override
        public void write(byte[] bytes, int off, int len) throws IOException {
            throw new IOException("simulated failure");
        }
    }

    public static void main(String[] args) throws IOException {
        measure("on", true);
        measure("off", false);
        bufferVisibility("bufferOn", true);
        bufferVisibility("bufferOff", false);

        try (PrintStream print = new PrintStream(
                new FailingOutputStream(),
                true, StandardCharsets.UTF_8)) {
            print.writeBytes(new byte[] {42});
            System.out.println("failed.checkError=" + print.checkError());
        }
    }
}
```

Compile and run on JDK 17+:

```bash
javac -encoding UTF-8 PrintStreamAutoFlushArrayDemo.java
java PrintStreamAutoFlushArrayDemo
```

**Verified stdout when run on OpenJDK 24 Windows:**

```text
on.start=0
on.writeBytes=1
on.writeC=1
on.writeNewline=2
on.writeSlice=3
on.writeEmpty=4
on.writeArray=5
on.manualFlush=6
on.bytes=[65, 66, 67, 10, 68, 69, 70, 71]
off.start=0
off.writeBytes=0
off.writeC=0
off.writeNewline=0
off.writeSlice=0
off.writeEmpty=0
off.writeArray=0
off.manualFlush=1
off.bytes=[65, 66, 67, 10, 68, 69, 70, 71]
bufferOn.beforeManual=4
bufferOn.afterManual=4
bufferOff.beforeManual=0
bufferOff.afterManual=4
failed.checkError=true
```

### Breakdown Table of Output Groups

| Group | Observation | Meaning |
|---|---|---|
| `on.writeBytes=1` | Writing `{'A','B'}` increments flush to 1 | Array without newline still flushes when autoFlush is enabled |
| `on.writeC=1` | `write('C')` does not increment flush | Single non-newline byte differs from an array |
| `on.writeNewline=2` | `write('\n')` increments flush | Newline byte is a separate flush condition |
| `on.writeSlice=3` | `write(byte[],off,len)` increments flush | Selecting only part of an array still triggers it |
| `on.writeEmpty=4` | `writeBytes(new byte[0])` increments flush on the tested JDK | No new payload, yet a flush call still occurs |
| `on.writeArray=5` | `write(byte[])` also increments flush | All three array-write forms have consistent autoFlush behavior |
| `on.manualFlush=6` | Explicit `flush()` increments again | Effect does not depend on automatic triggers |
| All `off.write...=0` lines | Disabling autoFlush prevents writes from calling flush | Only `off.manualFlush=1` increments |
| `on.bytes` and `off.bytes` match | Final raw byte sequence is identical | The `autoFlush` flag **does not alter the payload** |
| `bufferOn.beforeManual=4` | Underlying sink already has 4 bytes | AutoFlush pushed the intermediate buffer layer |
| `bufferOff.beforeManual=0` | Sink has no bytes before flush | `BufferedOutputStream` holds bytes until flushed |
| `bufferOff.afterManual=4` | Manual flush pushes 4 bytes | Manual flush takes effect even when autoFlush is false |
| `failed.checkError=true` | `PrintStream` marks an I/O error | Not throwing `IOException` does not mean the write succeeded |

**Why not print the count after `try-with-resources`?** `close()` may flush/close the underlying stream and alter the flush count when leaving the block. The example captures snapshots **before closing**, so it counts only the operations being compared.

**Why not use `System.out` as the measured stream?** Explanatory lines are printed to `System.out` to avoid measurements causing side effects on `print`. `System.out` is also a `PrintStream`, but actual console flush counts depend on the environment; we should not infer its autoFlush configuration from this example.

## 7. Proper Error Checking: `checkError()` Has a Flush Side Effect

`PrintStream` follows a different convention from `FileOutputStream`/`BufferedOutputStream`: I/O errors occurring during write/flush **are typically not thrown as checked `IOException`s**; they cause the stream to set an **internal error flag**. You can query:

```java
boolean hasFailed = stream.checkError();
```

**Note:** per Javadoc, `checkError()` also **flushes the stream if it is not closed** before returning the status, so this is not a pure side-effect-free "flag read." When measuring flush counts, **do not call `checkError()` between measurements** unless you intentionally want to count its own flush call.

`FailingOutputStream` in the complete program throws `IOException("simulated failure")` directly inside `write`. `PrintStream.writeBytes` does not pass that exception directly to the caller; `print.checkError()` returns `true`. This explains why code must handle `checkError()` when output integrity matters.

Example of writing first and then checking once:

```java
try (PrintStream print = new PrintStream(
        target, true, StandardCharsets.UTF_8)) {
    print.writeBytes(payload);
    if (print.checkError()) {
        throw new java.io.UncheckedIOException(
            new java.io.IOException("Failed to write output bytes"));
    }
}
```

This is a **snippet** inside a method with `OutputStream target` and `byte[] payload`. The exception in the code is **created by the application** to report status; it cannot reconstruct the original cause if `PrintStream` does not expose the underlying exception. For systems needing **the exact `IOException`/cause**, it is usually better to use `OutputStream`/`BufferedOutputStream` directly, allowing `IOException` to propagate, rather than choosing `PrintStream`.

**Do not interpret `write(byte[]) throws IOException` as a checked Java exception that will always be thrown at runtime:** the signature declares it, but Javadoc states `PrintStream` does not throw `IOException` from its override. Do not use `catch(IOException)` as the mechanism for detecting array-write errors from `PrintStream`.

## 8. Comparing `PrintStream`, `PrintWriter`, and `BufferedOutputStream`

| Component | Target Data | When Does It Auto-Flush? | Best Fit |
|---|---|---|---|
| **`PrintStream`** with `autoFlush=true` | Raw bytes and encoded text | Byte arrays, `println`, newline | Console/output mixing text and bytes |
| **`PrintWriter`** with `autoFlush=true` | **Characters/text** | When calling `println`, `printf`, `format`; not merely because `'\n'` appears in `write` | Text output |
| **`BufferedOutputStream`** | **Raw bytes** | No `PrintStream`-style `autoFlush` parameter; flushes when buffer fills, on close, or on `flush` | Batched byte writing, `IOException` control |
| **`OutputStream`** in general | Raw bytes | Depends on each subclass's implementation; does not inherit `PrintStream` rules | Foundational byte stream API |

**Specifically for `PrintWriter`:** Javadoc states autoFlush occurs only when calling `println`/`printf`/`format`, not simply when a newline character passes through `write`. `PrintWriter` does not have `writeBytes(byte[])` for writing raw bytes. Do not copy `PrintStream`'s autoFlush behavior mentally onto `PrintWriter`.

**The underlying buffer layer also matters.** `BufferedOutputStream` can flush data on its own when full even when `PrintStream`'s `autoFlush` is false. Therefore, concluding "with `autoFlush=false`, bytes never reach the destination before manual flush" is **false**: the buffer may fill up or another operation may cause a flush. Our example intentionally uses a 64-byte buffer with a 4-byte payload to eliminate buffer-full flushes.

## 9. Distinguishing Flush, Stream Closing, and Durable Storage Commits

`flush` is a request to push data through an `OutputStream`'s buffer layer. It is not synonymous with:

- **`FileDescriptor.sync()` / `FileChannel.force(...)`:** requesting data synchronization to a storage device per the API contract.
- **Database transaction commit:** commit has database management semantics and cannot be replaced by flushing an arbitrary stream.
- **Network/peer ACK:** bytes written into a socket buffer do not mean the peer has processed the payload.
- **Message/record boundaries:** a single `writeBytes` call does not automatically add delimiters, length prefixes, checksums, or create an atomic transaction.

If writing files with strict durability requirements against power loss, evaluate file synchronization APIs and storage/filesystem properties. If transmitting over a network protocol, the application must define framing and acknowledgments. **Enabling `autoFlush=true` does not replace these mechanisms.**

### `close()` and Stream Ownership

`try-with-resources` is used when code **owns** the `PrintStream` and the underlying `OutputStream`. Closing a `PrintStream` closes the underlying stream and usually completes any remaining required flush operations. If an application is writing to shared `System.out` or `System.err`, **do not close them** just for the convenience of `try-with-resources`: it can affect the entire process. If you need to close a wrapper separately without closing a shared target, you must have an explicit lifecycle design.

Do not treat a successful `close()` as proof that no write errors occurred, because `PrintStream` uses an error-flag mechanism. When exact I/O guarantees are needed, inspect results/errors at the right API layer.

## 10. Use Cases and Performance Impact

### 10.1. Writing Many Small Arrays for Interactive Responsiveness

An application wants each message to go out promptly:

```java
PrintStream stream = new PrintStream(
    socketOutput, true, StandardCharsets.UTF_8);
stream.writeBytes("READY\n".getBytes(StandardCharsets.UTF_8));
```

This is a snippet in a method with `OutputStream socketOutput`. Early flushing can reduce time spent in Java buffers; **it does not guarantee the peer has read and responded**. Because a byte array already triggers a flush, having `'\n'` is merely **protocol data**, not a requirement for `autoFlush` to activate.

### 10.2. Writing Large Files/Batches and Controlling Flush Count

When throughput is prioritized, flushes can be managed in batches:

```java
try (PrintStream stream = new PrintStream(
        bufferedTarget, false, StandardCharsets.UTF_8)) {
    for (byte[] chunk : chunks) {
        stream.writeBytes(chunk);
    }
    stream.flush();
    if (stream.checkError()) {
        throw new IllegalStateException("Output stream error");
    }
}
```

The snippet above assumes `OutputStream bufferedTarget` and `Iterable<byte[]> chunks`. Multiple chunks can be batched before a single flush instead of flushing after every array; however, buffer size, transmission deadlines, error-handling needs, and chunk counts must be decided by the application.

**Be careful:** `stream.checkError()` also flushes again if still open; in the snippet it is used to check for errors **after** writing, not as a claim that only one flush occurs. If you want to avoid an extra flush caused by `checkError`, choose an API with an appropriate error-reporting mechanism or accept that effect.

### 10.3. Writing Binary Data Without Text APIs

If building a binary file or protocol where exact bytes matter, using `OutputStream`, `DataOutputStream`, or `FileChannel` may make more sense than `PrintStream`, because they surface `IOException` clearly and support proper layout/endianness control. `PrintStream` is convenient when text printing is also needed, but it is not a binary protocol framing library or transactional storage engine.

## 11. Common Pitfalls

| Misconception / Symptom | Explanation | How to Handle |
|---|---|---|
| "A `byte[]` without `'\n'` won't auto-flush" | `PrintStream` flushes after **array writes**, no newline needed | Use `writeBytes` knowing autoFlush triggers per operation |
| "Enabling autoFlush makes every `write(int)` flush" | `write(int)` only auto-flushes when the byte is newline | Distinguish single-byte from array overloads |
| "Writing `byte[]` writes text according to charset" | `writeBytes` writes raw bytes | Encode explicitly with `String.getBytes(Charset)` when needed |
| "`print(bytes)` writes the exact bytes" | `print` has no `byte[]` overload for raw data | Use `writeBytes(bytes)` |
| "`write(byte[])` differs in data from `writeBytes`" | Both write the full array per implementation requirements | Choose based on the checked-exception signature |
| "Disabling autoFlush means it never flushes until close" | Underlying buffer may fill, code may flush manually, or `checkError` triggers flush | Control the entire pipeline |
| "An empty array cannot trigger a flush" | Writing an empty array can still count as an array write; tested JDK still flushes | Call `flush()` explicitly when you only want to flush |
| "`flush()` guarantees disk sync or successful network delivery" | Java flush does not promise disk persistence or peer acknowledgment | Use APIs/guarantees at the proper layer |
| "Not throwing `IOException` means writes always succeed" | `PrintStream` sets an internal error flag | Check `checkError()` or use an API propagating `IOException` |
| "`checkError()` is a pure getter" | It flushes if not closed | Avoid calling while measuring flushes |
| "`PrintWriter` autoFlush works like `PrintStream`" | `PrintWriter` only auto-flushes on `println`/`printf`/`format` | Pick the right text/raw API |
| "`System.out` always has one fixed autoFlush setting in every runtime" | Settings/target can be altered by the environment | Test streams created by your own code |
| "Enabling autoFlush is always faster because it pushes data early" | Frequent flushes can destroy batching benefits | Benchmark with realistic workloads |

## 12. Checklist When Using `PrintStream` to Write Arrays

1. Decide whether you need **raw bytes** or text output. If raw bytes, use `writeBytes` or the proper `write` overload.
2. Choose `new PrintStream(output, autoFlush, charset)` and an explicit charset when printing text.
3. Remember `autoFlush=true` flushes **after writing an array** even when there is no newline.
4. Distinguish `write(int)` (newline-triggered) from `write(byte[])` and `writeBytes(byte[])` (array-triggered).
5. When streaming many small arrays continuously, decide between autoFlush and batch + manual flush based on latency/throughput.
6. Inspect the actual buffering layers, buffer fullness, and when data reaches the sink.
7. Avoid mixing raw bytes with text of a different charset without a clear protocol.
8. If I/O errors have business significance, use `checkError()` knowing it flushes; when you need the cause, use a stream API with checked `IOException`.
9. Do not treat `flush()` as evidence of fsync/ACK/transaction state.
10. Close a wrapper only if you own the destination stream; do not accidentally close shared `System.out`/`System.err`.
11. Test cases for arrays with/without newlines, empty arrays, multiple chunks, autoFlush on/off, and failing destination streams.
12. Apply current Java 14+ APIs, avoiding teaching old workarounds for `writeBytes`/`write(byte[])` or `PrintWriter` rules in place of `PrintStream`.

## Official Documentation

- Oracle Java SE 26 API — **PrintStream**: defines autoFlush, `writeBytes(byte[])`, `write(byte[])`, `write(byte[],off,len)`, `write(int)`, and `checkError()`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/PrintStream.html
- Oracle Java SE 25 API — **PrintStream** (behavior still applies in modern JDKs): https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/PrintStream.html
- Oracle Java SE 17 API — **PrintStream** (Java 17+ code samples): https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/PrintStream.html
- Oracle Java SE 25 API — **PrintWriter**, autoFlush rule only on `println`/`printf`/`format`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/PrintWriter.html
- Oracle Java SE 25 API — **BufferedOutputStream**, buffering and `flush`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/BufferedOutputStream.html
- Oracle Java SE 25 API — **OutputStream**, `flush` and `close`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/OutputStream.html
