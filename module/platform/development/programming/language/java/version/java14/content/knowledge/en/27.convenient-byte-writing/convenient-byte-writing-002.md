# Distinguishing Raw Byte Writing from Character Printing in Java 14+ (`PrintStream.writeBytes`)

## 1. Problem: Both "Write to a Stream," Yet the Data Can Be Completely Different

In Java, an output stream can receive **pre-existing bytes** or receive **characters/values** that need to be converted into a text representation. These two needs are often confused when using `System.out` or a `PrintStream`:

- **Writing raw bytes:** the application already has a `byte[]` array and wants those byte values sent to the output stream **without being re-encoded as characters**. Choose `PrintStream.writeBytes(byte[])` or the corresponding byte-writing method of `OutputStream`.
- **Printing characters or values:** the application has a `String`, `char`, `int`, `boolean`, etc., and wants a **human-readable text form**. Choose `print(...)`, `println(...)`, or a text-oriented API; `PrintStream` converts the characters to bytes using its **charset**.
- **Converting text to bytes in a specified format:** the application must proactively choose a charset such as UTF-8, e.g., `text.getBytes(StandardCharsets.UTF_8)`, before writing the encoded bytes if required by the protocol/file.

All data delivered to the system at the lowest level ultimately consists of **bytes**, but *the point of conversion from characters to bytes* and *the resulting byte content* are different. Therefore, the following two statements **do not mean the same thing**:

```java
out.writeBytes(payload);   // Sends the exact bytes currently in payload.
out.print(payload);        // Prints the Object representation of the byte array, NOT each byte.
```

In the example, `out` is a `PrintStream` and `payload` is a `byte[]`. `print(payload)` selects the overload that prints an object and typically produces a string like `[B@...`, not the binary contents. This is a very common bug when moving from working with strings to binary files or protocols.

**Java 14 relevance:** `java.io.PrintStream.writeBytes(byte[])` was added in **Java 14** and remains part of the Java SE API. This lesson uses knowledge still applicable in Java 17/21+; no preview mechanisms or removed APIs are used.

## 2. Three Data Layers: Characters, Bytes, and Display

A **Unicode character** is not synonymous with a single byte. For example, the character `é`:

```text
Text:                 "é"
UTF-8 bytes:          C3 A9
UTF-16 code unit:     00E9
Single byte E9:       NOT a valid UTF-8 representation of "é"
```

You must distinguish:

1. **`String`/`char` in Java:** represents textual content; `String` is a sequence of UTF-16 code units, not natively a UTF-8 byte array.
2. **Charset encoder:** converts text into a byte sequence according to rules, such as UTF-8.
3. **`OutputStream`/`PrintStream`:** transfers bytes to a destination such as a file, socket, memory buffer, or stdout. With `print`, the encoding step lives **inside** `PrintStream`; with `writeBytes`, the application must already hold the bytes to write.

An arbitrary sequence of bytes may be **binary data**, not necessarily valid text. An array containing `00 FF 41`, for instance, has the byte `FF`, which is invalid on its own in UTF-8. If we try to **decode it as text**, we may see a replacement character or control characters; that does not mean `writeBytes` altered the bytes.

**Rule of thumb:** to verify raw byte writing, compare **`byte[]` or hex representations**, rather than relying on characters appearing on a terminal screen.

## 3. Core API: `PrintStream.writeBytes(byte[])`

Method signature:

```java
public void writeBytes(byte[] buf)
```

This is an instance method of `java.io.PrintStream`. It:

- Writes **all bytes** in `buf`, in order, without automatically adding a BOM, newline, space, delimiter, or metadata.
- Sends bytes **as-is** to the destination stream; it **does not** call `toString()` on the array, does not perform UTF-8 encoding, and does not print the decimal value of each byte.
- Is equivalent in write behavior to `this.write(buf, 0, buf.length)`.
- If the `PrintStream` was created with `autoFlush = true`, writing the entire byte array triggers a flush per the `PrintStream` contract.
- Does not declare `throws IOException`, because `PrintStream` records I/O errors in internal state for callers to inspect via `checkError()`.
- Does not turn the program into a durable on-disk transaction, nor does it coordinate multi-sender protocols.

Example of a `PrintStream` writing to a memory buffer:

```java
byte[] payload = {0x00, (byte) 0xFF, 0x41};
java.io.ByteArrayOutputStream sink =
        new java.io.ByteArrayOutputStream();

try (java.io.PrintStream out = new java.io.PrintStream(
        sink, true, java.nio.charset.StandardCharsets.UTF_8)) {
    out.writeBytes(payload);
}

byte[] result = sink.toByteArray();
// result contains the exact 3 bytes: 00 FF 41.
```

This is a code snippet **inside a method**; class names are fully qualified for easy identification. Even though the `PrintStream` is created with the UTF-8 charset, **`writeBytes` does not re-encode the `payload` array**. The charset only affects **character-printing** operations.

### Why Cast `(byte) 0xFF`?

In Java, `byte` is signed and has a range from `-128` to `127`. A byte value with bits `11111111` can be written in code as `(byte) 0xFF`, and when read as a `byte` it has the numeric value `-1`.

**The bits written** are still `FF`. If you want to display the byte in the unsigned range `0..255`, use `b & 0xFF` or `Byte.toUnsignedInt(b)`. Do not assume that seeing the Java value `-1` means the stream will automatically produce a minus sign and the digit `1`.

## 4. `print` and `println`: Converting Values to Text

`PrintStream` has many overloads of `print` and `println` to produce **character representations** of values:

```java
out.print("Aé");     // Prints characters using the PrintStream's charset.
out.print(255);      // Prints the three digits '2', '5', '5'.
out.print('A');      // Prints the encoded character 'A'.
out.println("OK");   // Prints "OK" and then appends the line separator.
```

These are illustrative calls; `out` must be an open `PrintStream`. When `out` uses UTF-8:

- `print("Aé")` produces three bytes `41 C3 A9`: `A` takes one byte, `é` takes two bytes.
- `print(255)` produces the three ASCII/UTF-8 bytes `32 35 35` for the text `255`.
- `print('A')` produces the byte `41`.
- `println("OK")` produces the bytes for `OK` followed by the **environment's line separator**, typically `0A` on Unix-like systems or `0D 0A` on Windows. Do not assume `println` always appends only a single `0A` byte.

**Charset impact:** if no charset is specified at construction, `PrintStream` uses the default/appropriate charset based on the constructor/runtime. Java's default charset has a history of depending on version and environment configuration; for consistent file/protocol results, **specify `StandardCharsets.UTF_8` or the charset required by the protocol**.

An explicit approach:

```java
PrintStream out = new PrintStream(
        outputStream, true, StandardCharsets.UTF_8);
out.print("Hà Nội");
```

In the example, `outputStream` must be an `OutputStream` and both class names imported. Do not use `Charset.defaultCharset()` to infer protocol file bytes if the target specification mandates UTF-8.

## 5. Comparison Table of Key Methods

| Call on `PrintStream out` | Input | Output Data | Converts Content to Text? |
| --- | --- | --- | --- |
| `out.writeBytes(bytes)` | `byte[]` | The exact bytes of the array | **No** |
| `out.write(bytes, off, len)` | A range of `byte[]` | The exact bytes in that range | **No** |
| `out.write(bytes)` | `byte[]` | The exact bytes of the array | **No**; declares checked `IOException` in signature |
| `out.write(intValue)` | An `int` | **Low eight bits** of `intValue` as **one byte** | **No** |
| `out.print("text")` | `String` | Text-encoded bytes per charset | **Yes** |
| `out.print('é')` | `char` | Character-encoded bytes per charset | **Yes** |
| `out.print(255)` | `int` | Characters of decimal `255`, then encoded | **Yes** |
| `out.print(bytes)` | `byte[]` | Object representation of array like `[B@...` | **Yes**, but **not** byte contents |
| `out.println("text")` | `String` | Text-encoded bytes and line separator | **Yes**, plus line terminator |
| `out.printf(...)` | Format string and arguments | Formatted and encoded text | **Yes** |

**Note on `write(byte[])`:** starting in Java 14, `PrintStream` has an override that writes the whole byte array, yet its signature still declares `throws IOException`. On a variable typed as `PrintStream`, calling `out.write(bytes)` may require handling the checked exception at the compile site; `out.writeBytes(bytes)` is a more convenient choice when you want to **write the entire array without declaring checked `IOException`**. Actual error behavior of `PrintStream` is reported via `checkError()`.

Do not confuse `PrintStream.writeBytes(byte[])` with `DataOutputStream.writeBytes(String)`: the `DataOutputStream` method accepts a **`String`** and writes the **low byte** of each character, not a standard UTF-8 encoding. The two APIs share a similar name but have different meanings; never use them interchangeably to store Unicode text.

## 6. An Easily Confused Case: `print(255)` vs. `write(255)`

```java
out.print(255); // Writes the text "255".
out.write(255); // Writes a single byte 0xFF.
```

Represented in hex on a UTF-8 `PrintStream`:

```text
print(255) => 32 35 35
write(255) => FF
```

The numeric value `255` appears in both lines of code, but the intent is completely different. With `write(int)`, Java takes the **low eight bits** of the input integer. Therefore:

```java
out.write(0xFF);   // FF
out.write(0x1FF);  // FF: the low eight bits are also FF
```

These are two separate **writes**, each writing one byte. `write(int)` does not throw an overflow error when given values larger than `255`; if a protocol requires bytes `0..255`, the application should validate the range beforehand rather than silently truncating upper bits.

If you want to produce **four bytes of an integer**, do not use `print(int)` and do not use a single `write(int)`. Choose a binary format (such as big-endian/little-endian) and APIs like `DataOutputStream.writeInt` or `ByteBuffer.putInt`, and clearly document the format for the receiver.

## 7. Unicode Shows the Difference Between Raw Bytes and Text

Consider the string:

```java
String text = "Aé";
byte[] utf8 = text.getBytes(StandardCharsets.UTF_8);
```

When using a `PrintStream` configured with UTF-8:

```java
out.print(text);
```

and:

```java
out.writeBytes(utf8);
```

**can produce the same byte sequence** `41 C3 A9`. Yet the distinction remains important:

- With `print(text)`, **`PrintStream` performs the text encoding** into bytes using its charset.
- With `writeBytes(utf8)`, **the application already performed the encoding** via `getBytes(UTF_8)`; the stream just writes those bytes.
- The two approaches match only when **the charset and encoding** align. If text is pre-encoded in UTF-8 while `PrintStream` is configured for UTF-16 or another charset, they do not produce the same byte sequence.
- If the input is already a **binary payload**, do not decode it to a `String` and re-encode it just to call `print`. Bytes invalid for the charset may be replaced, causing **data loss**.

For example, a byte `FF` in binary data is not valid UTF-8 text. Passing it through `new String(..., UTF_8)` and then `getBytes(UTF_8)` can produce different bytes due to the replacement character. Therefore, **binary data should flow from `byte[]` to the output stream**, without detouring through `String`.

### Character Length Differs from Byte Length

```java
String text = "é";
System.out.println(text.length()); // 1
System.out.println(text.getBytes(StandardCharsets.UTF_8).length); // 2
```

This is a snippet placed inside a method. `String.length()` counts **UTF-16 code units**, not UTF-8 bytes; for some Unicode characters outside the Basic Multilingual Plane, the number of code units also differs from the number of Unicode code points.

For binary protocols with a length field **in bytes**, use `encoded.length` after encoding, not `text.length()`, to compute the payload length.

## 8. Complete Java Program: Observing Differences via Hex

To avoid terminal dependencies, the example writes all variants into `ByteArrayOutputStream` and converts the results to **hex**. The results are therefore independent of terminal fonts and avoid sending unusual binary bytes directly to `System.out`.

Save the entire code in **`Main.java`**:

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.function.Consumer;

public class Main {
    static byte[] capture(Consumer<PrintStream> operation) {
        ByteArrayOutputStream sink = new ByteArrayOutputStream();
        try (PrintStream out =
                new PrintStream(sink, true, StandardCharsets.UTF_8)) {
            operation.accept(out);
            if (out.checkError()) {
                throw new IllegalStateException("Output error");
            }
        }
        return sink.toByteArray();
    }

    static String hex(byte[] bytes) {
        StringBuilder result = new StringBuilder();
        for (byte b : bytes) {
            result.append(String.format("%02X", b & 0xFF));
        }
        return result.toString();
    }

    static class FailingOutputStream extends OutputStream {
        @Override
        public void write(int b) throws IOException {
            throw new IOException("simulated failure");
        }
    }

    public static void main(String[] args) {
        byte[] payload = {0x00, (byte) 0xFF, 0x41};
        byte[] raw = capture(out -> out.writeBytes(payload));
        byte[] text = capture(out -> out.print("Aé"));
        byte[] encoded = capture(out ->
                out.writeBytes("Aé".getBytes(StandardCharsets.UTF_8)));
        byte[] numericPrint = capture(out -> out.print(255));
        byte[] numericWrite = capture(out -> out.write(255));
        byte[] numericWriteHigh = capture(out -> out.write(0x1FF));
        byte[] arrayText = capture(out -> out.print(payload));
        byte[] line = capture(out -> out.println("A"));
        byte[] ranged = capture(out ->
                out.write(payload, 0, payload.length));

        boolean error;
        try (PrintStream out = new PrintStream(
                new FailingOutputStream(), false, StandardCharsets.UTF_8)) {
            out.writeBytes(new byte[] {1});
            error = out.checkError();
        }

        System.out.println("RAW_HEX=" + hex(raw));
        System.out.println("RAW_LENGTH=" + raw.length);
        System.out.println("TEXT_UTF8_HEX=" + hex(text));
        System.out.println("ENCODED_EQUALS_PRINT=" +
                Arrays.equals(text, encoded));
        System.out.println("PRINT_255_HEX=" + hex(numericPrint));
        System.out.println("WRITE_255_HEX=" + hex(numericWrite));
        System.out.println("WRITE_LOW8_BITS=" +
                Arrays.equals(numericWrite, numericWriteHigh));
        System.out.println("PRINT_ARRAY_OBJECT=" +
                new String(arrayText, StandardCharsets.UTF_8)
                        .startsWith("[B@"));
        System.out.println("PRINTLN_SEPARATOR_MATCHES=" + Arrays.equals(
                line,
                ("A" + System.lineSeparator())
                        .getBytes(StandardCharsets.UTF_8)));
        System.out.println("RANGE_EQUALS_WRITE_BYTES=" +
                Arrays.equals(raw, ranged));
        System.out.println("CHECK_ERROR_ON_FAILURE=" + error);
    }
}
```

Compile and run:

```bash
javac --release 17 -encoding UTF-8 Main.java
java Main
```

**Exact verified stdout:**

```text
RAW_HEX=00FF41
RAW_LENGTH=3
TEXT_UTF8_HEX=41C3A9
ENCODED_EQUALS_PRINT=true
PRINT_255_HEX=323535
WRITE_255_HEX=FF
WRITE_LOW8_BITS=true
PRINT_ARRAY_OBJECT=true
PRINTLN_SEPARATOR_MATCHES=true
RANGE_EQUALS_WRITE_BYTES=true
CHECK_ERROR_ON_FAILURE=true
```

**Version check:** the program also compiled successfully with `javac --release 14`, because all APIs it uses, including `PrintStream.writeBytes(byte[])`, exist in Java 14. The code uses standard Java style suitable for current Java 17+, without needing preview features.

## 9. Line-by-Line Result Analysis

1. **`RAW_HEX=00FF41`:** `writeBytes(payload)` preserves the exact three original bytes, including `00` and `FF`, which are not suitable to treat as ordinary text.
2. **`RAW_LENGTH=3`:** no newline, separator, header, or encoding is added.
3. **`TEXT_UTF8_HEX=41C3A9`:** `print("Aé")` encodes the characters in UTF-8, with `A` as one byte and `é` as two bytes.
4. **`ENCODED_EQUALS_PRINT=true`:** with the same UTF-8 charset, pre-encoding with `getBytes` and calling `writeBytes` produces the same bytes as letting `print` encode; this **does not** turn `writeBytes` into a text-encoding method.
5. **`PRINT_255_HEX=323535`:** `print(255)` prints three decimal digit characters.
6. **`WRITE_255_HEX=FF`:** `write(255)` writes one byte with bits `FF`.
7. **`WRITE_LOW8_BITS=true`:** `write(0x1FF)` and `write(0xFF)` produce the same low byte `FF`, because `write(int)` does not print numerically.
8. **`PRINT_ARRAY_OBJECT=true`:** passing a `byte[]` to `print` does not write its contents; the code checks the object representation prefix `[B@` instead of comparing the entire string whose hash can vary across runs.
9. **`PRINTLN_SEPARATOR_MATCHES=true`:** `println("A")` appends the line separator matching `System.lineSeparator()`; the check works on both Windows and Linux/macOS rather than hardcoding `\n`.
10. **`RANGE_EQUALS_WRITE_BYTES=true`:** `write(bytes, 0, bytes.length)` and `writeBytes(bytes)` write the same contents.
11. **`CHECK_ERROR_ON_FAILURE=true`:** an `OutputStream` that intentionally throws `IOException` causes `PrintStream` to set its error state; the caller inspects it with `checkError()`.

The test intentionally **does not print raw byte sequences to the terminal**, preventing control characters or out-of-encoding bytes from garbling output. This is a more reliable verification approach for binary files and protocol payloads.

## 10. Why Isn't `print(byte[])` the Same as `writeBytes(byte[])`?

Java selects the overload of `print` based on the parameter type at compile time. There are overloads for `String`, `char[]`, `Object`, etc., but **there is no `print(byte[])` overload dedicated to printing byte contents**.

Because `byte[]` is a Java object and does not match `char[]`, the call:

```java
byte[] bytes = {65, 66};
out.print(bytes);
```

is resolved to the `Object` overload. It applies `String.valueOf(...)`/`toString()` and produces a string such as:

```text
[B@1a2b3c4d
```

**The line above only illustrates the string format**; the address/hash portion has no stable value and **must not be tested with exact string equality**. It **does not** print `AB`, nor does it produce `41 42`.

If the goal is to **inspect byte values** while debugging:

```java
System.out.println(java.util.Arrays.toString(bytes)); // [65, 66]
```

If the goal is to **convert bytes already known to be valid text** into text output:

```java
String decoded = new String(bytes, StandardCharsets.UTF_8);
out.print(decoded);
```

If the goal is to **send the exact two bytes `0x41`, `0x42`**:

```java
out.writeBytes(bytes);
```

Those are three different requirements; do not choose `print(byte[])` just because the word "print" sounds like "output to screen".

## 11. `writeBytes`, `write`, and the Checked `IOException` Issue

Java 14 has two convenient ways on `PrintStream` when you want to write **an entire byte array**:

```java
out.writeBytes(bytes);
out.write(bytes, 0, bytes.length);
```

Both approaches do not force the caller to declare checked `IOException`, and by contract they produce the same byte output. Meanwhile, the signature:

```java
out.write(bytes);
```

on `PrintStream` **still declares `throws IOException`**. Java checks checked exceptions by the **API signature** at compile time, even though the documentation notes that the `PrintStream` implementation does not actually throw `IOException` from this operation and instead uses an **error flag**. This is why `writeBytes` is useful when you want to write the whole array without writing `try/catch` solely for the method signature.

### Do Not Confuse "Does Not Throw Checked `IOException`" with "Cannot Fail to Write"

By design, `PrintStream` typically **does not throw `IOException` while writing**: a write error on the destination stream alters the **error state**, read via:

```java
out.writeBytes(bytes);
if (out.checkError()) {
    throw new IllegalStateException("Writing bytes failed");
}
```

This snippet **does not catch every error that can happen**. For example, a `null` argument or invalid operation can still throw an unchecked exception; errors when **creating/opening** the stream can also differ from write errors.

If an application requires handling **explicit checked `IOException`** to report file/socket write failures, consider using `OutputStream` or `Files` directly rather than `PrintStream`. `PrintStream` is very convenient for text/logging, but error-flag semantics are not always suitable for critical binary data.

## 12. `autoFlush` Is Not a Durable Data Commit

A `PrintStream` can be constructed as:

```java
new PrintStream(outputStream, true, StandardCharsets.UTF_8)
```

Passing `true` enables `autoFlush` under the documented conditions, including when **writing a byte array** with `writeBytes` and when `println` ends a line. This can help push data **through the stream's buffer**, but:

- It does not mean all bytes have been processed by the socket receiver.
- It does not create a transaction spanning multiple write calls.
- It does not replace filesystem/storage-specific sync/durability mechanisms needed to protect against power loss.
- It does not necessarily force a `print("text")` call without a newline to flush at the exact moment you expect.

`out.flush()` and `out.checkError()` each have their own role. `checkError()` also flushes when appropriate and then returns the error state. When closing a `PrintStream`, the destination stream is also closed as part of its lifecycle.

**Note:** do not arbitrarily close `System.out` in a library or shared utility function; `System.out` is a process-wide shared stream. Close only those `PrintStream` instances that the application **created and owns**.

## 13. Which API Should You Use for Binary Data?

`PrintStream.writeBytes` is a valid utility, but if the primary goal is **storing bytes for a file or protocol**, byte-oriented APIs with clearer error contracts are often a better fit.

### Saving a Binary File

```java
import java.nio.file.Files;
import java.nio.file.Path;

Path path = Path.of("payload.bin");
byte[] payload = {0x00, (byte) 0xFF, 0x41};

Files.write(path, payload);
byte[] restored = Files.readAllBytes(path);
System.out.println(java.util.Arrays.equals(payload, restored)); // true
```

This is a snippet **inside a method that declares `throws IOException` or handles `IOException`**. It writes the file in the current working directory; in real applications, choose an appropriate data path and check write permissions. `Files.write` here does not create a power-loss-safe transaction or guarantee atomic file updates.

### Writing to an `OutputStream`

```java
try (java.io.OutputStream out = java.nio.file.Files.newOutputStream(path)) {
    out.write(payload);
}
```

This is code placed in a method where `path` and `payload` are already declared. `OutputStream.write(byte[])` sends bytes as-is and typically declares `IOException`, which is convenient when you need to react directly to write failures. There is no need to wrap it in `PrintStream` if there is no text-printing requirement at all.

### Saving Text with an Explicit Charset

```java
java.nio.file.Files.writeString(
        java.nio.file.Path.of("message.txt"),
        "Xin chào",
        java.nio.charset.StandardCharsets.UTF_8);
```

This snippet uses `Files.writeString` to write **text**. It is the clear choice when the goal is a UTF-8 text file rather than sending a prepared protocol byte array.

### Encoding Manually and Then Sending Bytes

```java
String message = "Xin chào";
byte[] utf8 = message.getBytes(StandardCharsets.UTF_8);
out.writeBytes(utf8);
```

This is also valid **if `out` is a `PrintStream`** and you deliberately control the encoder externally. Do not encode **twice** or convert a binary byte sequence into text with an unclear charset just to use `print`.

## 14. Protocols Mixing Text and Binary: Define Boundaries Explicitly

A file-transfer protocol might have a text header and a binary payload. In that case, you cannot simply call `println(header)` followed by `writeBytes(data)` arbitrarily without defining:

- **Charset** of the header (e.g., ASCII or UTF-8).
- **Line separator** on the protocol (e.g., mandatory CRLF, not the OS default).
- **Payload length** measured in **bytes**, not in character count.
- How to distinguish the end of the header from the start of the payload.
- How the receiver verifies all bytes arrived and handles errors/disconnects.
- Synchronization rules if multiple threads write to the same stream.

For example, a UTF-8 header containing `"length=3\n"` must be **explicitly specified** in the protocol. If the protocol requires LF, do not use `println` with an OS-dependent line separator and assume it is always LF. You can build the bytes explicitly:

```java
byte[] header = "length=3\n".getBytes(StandardCharsets.UTF_8);
byte[] body = {0x00, (byte) 0xFF, 0x41};

out.writeBytes(header);
out.writeBytes(body);
```

This is a minimal example of **framing**, not a full production protocol. The receiver must know in advance the header's character convention, how to read the exact three payload bytes, and how to handle errors. Making two `writeBytes` calls **does not** turn two writes into atomic delivery.

**Separation of concerns:** the codec decides how to turn text/numbers into bytes; the transport decides how to send bytes; the application protocol defines message structure. `writeBytes` only performs the part of **sending the supplied bytes**.

## 15. Do Not Use the Console to Verify Binary Payload Correctness

If you write:

```java
System.out.writeBytes(new byte[] {0, (byte) 0xFF, 65});
```

the system receives **the three bytes as-is**; however, the terminal may hide `00`, display a replacement character for `FF`, or interpret special control bytes. You cannot look at the screen and deduce how many bytes were actually output.

**Better verification practices:**

1. Write to a `ByteArrayOutputStream` or a test file.
2. Compare using `Arrays.equals(expected, actual)`.
3. If logging is needed, display hex or a properly escaped representation; do not log binary strings as if they were always valid UTF-8.
4. Test bytes `0x00`, `0x7F`, `0x80`, `0xFF`; test long inputs and empty arrays if the application can send them.
5. Test error paths with a mock failing `OutputStream` like `FailingOutputStream` in the runnable program.
6. If the data is text, test a fixed charset and the difference between `print`, `println`, and `writeBytes(text.getBytes(charset))`.

A matching result using only ASCII characters like `"ABC"` is **not enough** to catch encoding mix-ups, because ASCII shares identical bytes across many common charsets. Include multi-byte characters like `é`, `ắ`, or emoji when testing Unicode text.

## 16. Common Mistakes and Misconceptions

| Mistake / Misconception | Why It Is Wrong | How to Fix |
| --- | --- | --- |
| "`print(byte[])` writes the byte contents" | Prints `Object.toString()` of the array | `writeBytes(byte[])` or `OutputStream.write(byte[])` |
| "`writeBytes` converts a `String` to UTF-8" | It accepts **`byte[]`** and does not encode | `text.getBytes(UTF_8)` before writing |
| "`print(255)` and `write(255)` are the same" | One prints the digits `255`; the other writes byte `FF` | Choose according to the required output format |
| "Byte `FF` is a UTF-8 character" | A standalone `FF` byte is invalid in UTF-8 | Do not decode arbitrary binary data as text |
| "`write(0x1FF)` writes two bytes" | `write(int)` writes only the low eight bits | Use a multi-byte write API with explicit encoding and byte order |
| "`println` always appends a single `\n` byte" | Uses the platform's line separator | Use explicit newline bytes per the protocol |
| "`byte[]` is signed so it cannot represent `FF`" | `(byte)0xFF` holds the exact eight bits `FF` | Convert to unsigned for display using `& 0xFF` |
| "If the array already has UTF-8, `print(array)` preserves UTF-8" | `print(byte[])` does not treat the array as text | `writeBytes`, or decode explicitly if text output is intended |
| "`autoFlush` means data is durably written to disk" | Flushing a stream is not a transaction/storage sync | Use an appropriate storage mechanism |
| "`PrintStream` doesn't throw `IOException`, so writes always succeed" | Errors may be stored in the error flag | `checkError()`; consider `OutputStream` for binary |
| "`String.length()` equals the UTF-8 byte count" | `String` counts UTF-16 units | Use `getBytes(UTF_8).length` |
| "`DataOutputStream.writeBytes(String)` is like `PrintStream.writeBytes(byte[])`" | One accepts `String` and takes the low byte of each `char`; the other takes `byte[]` as-is | Distinguish class, signature, and format |
| "Writing binary to the console and seeing it look right finishes testing" | Terminals may interpret/hide/control bytes | Compare byte arrays or files in hex |
| "Writing text and binary back-to-back automatically keeps boundaries" | A stream is just a sequence of bytes | Define framing, charset, and length explicitly |

## 17. Quick Self-Check

**Q1.** Which two calls below write the exact three-byte sequence `00 FF 41`?

```java
byte[] payload = {0x00, (byte) 0xFF, 0x41};
// A: out.writeBytes(payload);
// B: out.write(payload, 0, payload.length);
// C: out.print(payload);
```

**Answer:** A and B. C prints the `Object` representation of the array.

**Q2.** With a UTF-8 `PrintStream`, what bytes does `print("é")` produce? Is `write(0xE9)` the same?

**Answer:** `print("é")` produces **`C3 A9`**, whereas `write(0xE9)` produces **a single byte `E9`**. They are not the same.

**Q3.** When you need to send a single byte with unsigned value 255, is `print(255)` correct?

**Answer:** No. `print(255)` prints the digit string `255`. Use `write(255)` or `writeBytes(new byte[]{(byte)0xFF})` depending on your code structure.

**Q4.** Are two `println("OK")` calls running on Windows and Linux guaranteed to produce the same bytes?

**Answer:** No. The line separator may differ. If the protocol requires exact bytes, encode the terminator yourself according to the protocol.

**Q5.** You called `PrintStream.writeBytes` and saw no checked `IOException`. Are you sure the write succeeded?

**Answer:** No. `PrintStream` typically stores I/O errors in internal state; inspect `checkError()` or use an `OutputStream` suited to the application's error contract.

**Q6.** Why is `"é".length() == 1` while `"é".getBytes(UTF_8).length == 2`?

**Answer:** `String.length()` counts UTF-16 units; UTF-8 uses two bytes to encode the character `é`.

**Q7.** If a protocol requires an exact payload length, should you compute the length before or after converting text to bytes?

**Answer:** **After encoding** using the protocol's charset, and then pass `byte[].length`; do not use character count as the byte length.

**Takeaway:** `PrintStream.writeBytes(byte[])` was added in Java 14 to **conveniently write a whole byte array** without catching checked `IOException` per the API signature. `print` and `println`, by contrast, turn **characters/values into text** and encode them with the stream's charset. Choose the operation based on **what the receiving system needs: an exact byte sequence or readable text form**. Binary data should be verified via bytes/hex; text data needs an explicit charset.

### Official Documentation

- [Oracle Java SE 14 — PrintStream, `writeBytes(byte[])` (Since: 14)](https://docs.oracle.com/en/java/javase/14/docs/api/java.base/java/io/PrintStream.html).
- [Oracle Java SE 21 — PrintStream (`writeBytes`, `print`, `println`, `write`, `checkError`)](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/io/PrintStream.html).
- [Oracle Java SE 21 — OutputStream](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/io/OutputStream.html).
- [Oracle Java SE 21 — `Files.write` / `writeString`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Files.html).
- [Oracle Java SE 21 — StandardCharsets](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/charset/StandardCharsets.html).
- [Oracle Java SE 21 — ByteArrayOutputStream](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/io/ByteArrayOutputStream.html).
