# Character Sets in Java: Avoiding Dependence on the Environment's Default Charset

## 1. Problem: Why Can Text Display Wrong Characters in the Same Program?

Java applications frequently convert between **Unicode characters** in `String` and **byte sequences** when reading/writing files, communicating over networks, receiving data from other systems, or persisting storage. To perform that conversion, the program needs to know the **character encoding (charset)**.

If the source code does not specify a charset, some APIs use the **JVM's default charset**. The same program, given the same input bytes, may produce a different string when run in another environment or after a JDK upgrade; conversely, the same `String` may be written out as different bytes.

Example of environment-dependent code:

```java
byte[] bytes = message.getBytes();
String decoded = new String(bytes);
```

Both methods above use the **default charset**. They do not tell the reader whether the data is UTF-8, ISO-8859-1, or another charset.

Clear code suitable for UTF-8 data exchange:

```java
import java.nio.charset.StandardCharsets;

byte[] bytes = message.getBytes(StandardCharsets.UTF_8);
String decoded = new String(bytes, StandardCharsets.UTF_8);
```

This is an **illustrative snippet inside a method**, with `message` as an already-defined `String` variable. `StandardCharsets.UTF_8` is a `Charset` constant, independent of the operating system language.

**Practical rule:** Specify the charset **at the byte ↔ character boundary** according to the data contract. For new systems that choose their own text format, UTF-8 is usually the right choice. If an external system **defines another charset**, you must use that exact charset; do not blindly force every file to UTF-8 simply because UTF-8 is popular.

This lesson uses knowledge and APIs still supported in modern Java (Java 17+), while accurately explaining the default charset change since JDK 18.

## 2. Distinguishing Unicode, `String`, Bytes, and `Charset`

### 2.1. `String` Is Not a Byte Array with a Fixed Charset

A Java `String` represents a sequence of characters under the **Unicode** model, and `char`/`length()` operations use UTF-16 code units (*UTF-16 code units*). How data is optimized or stored internally by the JVM is an implementation detail; **do not infer a file's encoding from internal storage structure**.

A string:

```java
String name = "Cà phê";
```

does not declare itself “stored as UTF-8” whenever you write it to a file. The **encoding** call `name.getBytes(charset)` is what determines the byte sequence produced.

In the reverse direction:

```java
String name = new String(bytes, charset);
```

is the **decoding** operation. If `charset` is wrong, Java may turn bytes into unintended characters (*mojibake*) or replace invalid byte sequences with a replacement character.

### 2.2. Three Layers to Distinguish

| Component | Example | What is it responsible for? |
| --- | --- | --- |
| Unicode content | `"Cà phê ☕"` | Characters to represent |
| Charset | `StandardCharsets.UTF_8` | Rules converting characters to bytes and vice versa |
| Byte sequence | `43 C3 A0 20 70 68 C3 AA 20 E2 98 95` | Actual data on file/network |

The example above was generated using UTF-8. The string `"Cà phê ☕"` has **8 UTF-16 code units** and when UTF-8 encoded has **12 bytes**. The byte count does not have to equal `String.length()`.

Why do they differ?

- `C`, space, `p`, `h` are ASCII, each taking 1 byte in UTF-8.
- `à` and `ê` take 2 bytes each in UTF-8.
- `☕` takes 3 bytes in UTF-8.
- Other Unicode characters such as many non-BMP emojis can require 4 UTF-8 bytes and 2 UTF-16 code units.

**Do not use `String.length()` as the UTF-8 payload length**, and do not slice bytes in the middle of a multi-byte sequence when splitting messages. If a protocol limits the number of **bytes**, encode with the right charset and measure `bytes.length`, or use a bounded encoder.

### 2.3. Encoding Is Not Synonymous with Locale or Normalization

- **Locale** (e.g., `Locale.forLanguageTag("vi-VN")`) relates to language rules, number/date formatting, and locale-sensitive comparisons. Locale **does not alter the charset** passed to `new String(bytes, charset)`.
- **Unicode normalization** (NFC, NFD, …) defines how linguistically equivalent character sequences are represented. Two visually identical `String`s can contain different code points and thus produce different UTF-8 bytes.
- **Charset** handles character ↔ byte conversion. It does not guarantee normalization, does not choose newlines, and does not repair a file whose data is already corrupted.

Therefore, when designing a durable format, explicitly specify both the charset and other important data properties.

## 3. `Charset.defaultCharset()` and the Change Since Java 18

### 3.1. Java 17 and Earlier

In JDK 17 and earlier releases, the **default charset typically depended on the environment** at JVM startup: operating system settings, locale, code page, and implementation choices.

Therefore, APIs using the default could produce different bytes when running on:

- A Windows machine with a non-UTF-8 code page.
- A Linux machine with a UTF-8 locale.
- A container or test environment with locale settings different from the development machine.

The diagnostic snippet:

```java
import java.nio.charset.Charset;

System.out.println(Charset.defaultCharset().name());
```

reports the **actual default charset of the running JVM**. Do not hardcode the result in documentation as if every Java 17 environment returns the same value.

### 3.2. Java 18 and Later: JEP 400 — UTF-8 by Default

Since **JDK 18**, JEP 400 standardized **UTF-8 as the default charset** for Java SE APIs that use the default charset (with JDK-supported compatibility configuration options). This reduces common OS differences and helps many applications run more consistently.

**However, concluding “since Java 18, specifying a charset is never needed” is wrong**, because:

1. Applications may still need to run on **JDK 17** or differently configured compatibility environments.
2. Source data may be ISO-8859-1, UTF-16LE, or another charset specified by the **file/protocol contract**; default UTF-8 will **decode it wrongly**.
3. Some specialized APIs have their **own fixed charset** or console/standard stream rules and do not simply follow `Charset.defaultCharset()`.
4. When upgrading from JDK 17 to 18+, the behavior of legacy code relying on the default charset can change even without code edits. Explicit specification avoids this dependency.
5. The default charset is a **runtime configuration**, not automatic metadata embedded in data. A file written in charset A cannot be decoded properly with charset B simply because a newer JVM defaults to B.

JDK 18+ provides the compatibility option `-Dfile.encoding=COMPAT` per JDK documentation to inspect legacy environment-dependent behavior. This is a **migration/diagnostic tool**, not a solution to rely on when designing new protocols. On Java 17, do not assume `file.encoding` is UTF-8 on every machine.

**Important:** `System.out`/`System.err` and consoles may follow their own encoding rules, not necessarily matching the file APIs' default charset. Do not treat whether a terminal displays Vietnamese correctly or wrongly as sole proof of which charset a file uses.

### 3.3. Do Not Mutate `file.encoding` Mid-Program to “Rescue” Code

The following pattern is **not a design to use**:

```java
System.setProperty("file.encoding", "UTF-8");
byte[] bytes = text.getBytes(); // still not explicit per the data contract
```

Changing a system property after the program has started is not a reliable way to update encoders/decoders or the default charset already resolved/cached by the runtime and other components. Pass the `Charset` object **directly at the API**:

```java
byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
```

If you need to adjust legacy defaults during a migration, check the official documentation and configure it at **JVM startup**, rather than assuming modifying a property at an arbitrary time takes effect.

## 4. `StandardCharsets`: Avoiding Manual String Name Lookups

`java.nio.charset.StandardCharsets` provides standard charsets guaranteed by Java:

| Constant | Meaning | When to use |
| --- | --- | --- |
| `StandardCharsets.UTF_8` | UTF-8 | New text/JSON/files under a UTF-8 contract |
| `StandardCharsets.US_ASCII` | US-ASCII | When the protocol truly restricts to 7-bit ASCII |
| `StandardCharsets.ISO_8859_1` | ISO-8859-1 (Latin-1) | When data is explicitly defined under this charset |
| `StandardCharsets.UTF_16` | UTF-16 with corresponding BOM/byte-order rules | Only when the format specifies UTF-16 |
| `StandardCharsets.UTF_16BE` | Big-endian UTF-16 | When byte order is specified as BE |
| `StandardCharsets.UTF_16LE` | Little-endian UTF-16 | When byte order is specified as LE |

These constants have existed since Java 7 and remain current.

Advantages:

- Avoids typos like `"UTF8"`, inconsistent casing like `"utf-8"`, or nonexistent encoding names.
- No need to handle lookup support checks on every call.
- Clearly expresses **intent** during code review.
- Works cleanly with APIs accepting a `Charset`.

If an integration partner requires a supported charset outside the standard list, you can use:

```java
Charset cs = Charset.forName("windows-1252");
```

This is an **illustration** with `import java.nio.charset.Charset`; choose that charset name only if the **data contract truly requires it** and the runtime supports it. Do not pick a charset by guessing region codes or display fonts.

**Prefer overloads taking `Charset`** over overloads taking `String charsetName` when both exist. `Charset` objects are easier to control and validate when passed across layers.

## 5. `String` ↔ `byte[]`: Where Bugs Happen Most Often

### 5.1. Avoiding Default Charset Dependence

```java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

String text = "Cà phê";
byte[] bytes = text.getBytes(StandardCharsets.UTF_8);

String restored = new String(bytes, StandardCharsets.UTF_8);
System.out.println(text.equals(restored)); // true
```

This is an **illustrative snippet inside a method**, not a standalone program. `Arrays` is unnecessary in this snippet and that import can be omitted.

Input and output are clearly explained:

- `getBytes(StandardCharsets.UTF_8)` encodes Unicode into UTF-8.
- `new String(bytes, StandardCharsets.UTF_8)` decodes UTF-8 back to Unicode.
- For an accurate round-trip, the byte data must actually be valid UTF-8 and remain unaltered during transit/storage.

### 5.2. APIs Introducing Environment Dependence When Charset Is Omitted

```java
byte[] encoded = text.getBytes();  // default charset
String decoded = new String(bytes);// default charset
```

Calls without a charset are **real, valid API calls**, yet they do not express the contract. If upstream creates UTF-8 bytes while downstream reads with another default charset, bugs may stay hidden on ASCII-only text and surface only on Vietnamese text, special characters, or emojis.

**Common pitfall:** Testing with `"hello"` in a UTF-8 environment and concluding the code handles Unicode properly. Many charsets encode basic ASCII identically, so such tests fail to catch charset mismatches.

### 5.3. Do Not Pass Bytes Through `String` When Data Is Truly Binary

For images, ZIP files, digital signature bytes, compressed bytes, or encrypted payloads, **do not** do this:

```java
String intermediate = new String(binaryData, StandardCharsets.UTF_8);
byte[] reconstructed = intermediate.getBytes(StandardCharsets.UTF_8);
```

If `binaryData` is not valid UTF-8 text, decoding can replace invalid bytes with replacement characters, causing binary data to **lose integrity**.

Keep `byte[]` or `ByteBuffer` when the API is binary. If binary data must travel over a text-only channel, use an encoding **designed for binary data** such as Base64 per the contract, rather than treating arbitrary bytes as UTF-8:

```java
String base64 = java.util.Base64.getEncoder().encodeToString(binaryData);
byte[] exactBytes = java.util.Base64.getDecoder().decode(base64);
```

Base64 is a way to represent bytes in a character string, **not** a charset for decoding text. These are two distinct encoding layers and should not be confused.

## 6. Stream Reading/Writing: Pass `Charset` Right at `Reader`/`Writer`

### 6.1. `InputStreamReader`

`InputStream` supplies bytes; `Reader` supplies Unicode characters. `InputStreamReader` is the bridge.

Implicit:

```java
Reader reader = new InputStreamReader(inputStream);
```

Explicit:

```java
Reader reader = new InputStreamReader(
        inputStream, StandardCharsets.UTF_8);
```

Both snippets are **illustrations**, with `inputStream` of type `InputStream`. If the stream contains UTF-8, only the second clearly expresses intent without depending on the JVM default charset.

Use `try-with-resources` when **the method actually owns the stream** and needs to close it:

```java
try (InputStream input = Files.newInputStream(path);
     Reader reader = new InputStreamReader(input, StandardCharsets.UTF_8)) {
    // Read characters from reader.
}
```

This is an **illustration** with `java.io`, `java.nio.file`, and `java.nio.charset` imports. Some wrappers also close the underlying stream; when designing ownership, clarify who is responsible for closing to avoid unintended double-closing or premature closing. When the `Reader` fully owns the `InputStream`, registering just the `Reader` in `try-with-resources` follows the wrapper's contract.

### 6.2. `OutputStreamWriter`

`OutputStream` accepts bytes; `Writer` accepts characters.

Implicit:

```java
Writer writer = new OutputStreamWriter(outputStream);
```

Explicit:

```java
Writer writer = new OutputStreamWriter(
        outputStream, StandardCharsets.UTF_8);
```

If the writer is buffered (*buffered writer*), flushing/closing per contract is required before expecting all data in the underlying target. However, **do not close a stream owned by the caller** if the API is only allowed to borrow the stream; in that case, design ownership or wrappers appropriately rather than putting every stream into `try-with-resources` by default.

### 6.3. `Scanner` and Other Parsing APIs

Some `Scanner` constructors accepting `InputStream` without a charset can also use the default charset:

```java
Scanner scanner = new Scanner(inputStream, StandardCharsets.UTF_8);
```

This is a **Java 17+ illustration**, requiring `import java.util.Scanner`. Choose the overload with a charset when byte content has a known encoding. Also note that closing `Scanner` may close its underlying source if it implements `Closeable`; respect caller ownership.

Not every text-processing API uses the default charset when the parameter is omitted. Check the documentation of the **specific** overload; the next section highlights an especially important example with `java.nio.file.Files`.

## 7. `Files`: Some Overloads Omit `Charset` Yet Fix UTF-8

### 7.1. `Files.readString(Path)` / `Files.writeString(Path, ...)`

Since Java 11, the following APIs use **UTF-8 per documentation**, **independent of** `Charset.defaultCharset()`:

```java
Files.writeString(path, "Cà phê");
String text = Files.readString(path);
```

This is illustrative code requiring imports for `java.nio.file.Files`, `java.nio.file.Path`, and corresponding exceptions. Even though no charset parameter is passed, this is **not** a hazard like `new String(bytes)`.

Still, in code where the file contract should be obvious right at the call site, you can and often should write:

```java
Files.writeString(path, "Cà phê", StandardCharsets.UTF_8);
String text = Files.readString(path, StandardCharsets.UTF_8);
```

When a partner file specifies another charset, use the overload taking that `Charset`. Not every API omitting a charset parameter uses the default charset.

### 7.2. `Files.newBufferedReader` / `newBufferedWriter`

The overloads:

```java
BufferedReader reader = Files.newBufferedReader(
        path, StandardCharsets.UTF_8);

BufferedWriter writer = Files.newBufferedWriter(
        path, StandardCharsets.UTF_8);
```

state the charset explicitly. For the single-argument overloads `newBufferedReader(path)` and `newBufferedWriter(path)`, **the standard API also specifies UTF-8** rather than relying on the default charset.

This shows you cannot simply search for parentheses without a `Charset` and conclude an API is environment-dependent. You must distinguish **`java.io` constructors using the default** from **many `Files` convenience APIs fixed to UTF-8**.

### 7.3. `Files.readAllBytes` / `Files.write(byte[])`

```java
byte[] bytes = Files.readAllBytes(path);
Files.write(otherPath, bytes);
```

These two APIs operate **directly on bytes**, performing no character conversion. You only need to care about the charset when code **decodes those bytes into a `String`** or **encodes a `String` into bytes**.

Do not force a charset onto purely binary APIs that do not need it; manage charsets at text boundaries.

### 7.4. Do Not Confuse Charset with File Overwriting

Character encoding must be right, and file mode must also be right: `Files.writeString` creates the file if needed and overwrites existing content by default unless other `OpenOption`s are provided per the API. When appending, use `StandardOpenOption.APPEND` with appropriate options; **do not change charsets across appends** to the same file unless the format permits it.

This is part of the durable data contract, separate from choosing UTF-8.

## 8. Reading External Data: Get the Charset from the Contract, Do Not Guess

### 8.1. Charset Must Be Part of the Interface Specification

When receiving data from files, HTTP, message queues, or other systems, ask:

- Is the data **text or binary**?
- If text, **which charset** is specified by the contract?
- Is the charset declared in metadata, such as an HTTP `Content-Type` or file format specification?
- Does the charset come with BOM/byte-order rules, and which layer handles them?
- If invalid bytes appear, should the system **report an error** or **replace** to continue?
- Must the exact raw bytes be preserved for verification or digital signatures?

For modern text formats under your own control, standardizing on UTF-8 and **documenting that convention in the contract** reduces dependencies. For existing data, changing the charset without properly transcoding the content corrupts data.

### 8.2. Example of Two Different Charsets for the Same Content

For the string `"café"`:

```text
UTF-8:       63 61 66 C3 A9
ISO-8859-1:  63 61 66 E9
```

If you receive bytes `63 61 66 E9` belonging to ISO-8859-1 yet decode them as UTF-8:

```java
byte[] latin1Bytes = {(byte) 0x63, (byte) 0x61,
                      (byte) 0x66, (byte) 0xE9};

String wrong = new String(
        latin1Bytes, StandardCharsets.UTF_8);
```

`wrong` does not equal `"café"`, because byte `E9` on its own is not a valid UTF-8 sequence. A UTF-8 decoder using **replace** may insert the replacement character `U+FFFD` into the string.

**Do not use “trying a few charsets until it looks right” as an official encoding-detection mechanism.** Charset-detection heuristics can help when importing metadata-free inputs, but they require verification, error policies, and source tracking; the best approach remains having a **contract**.

### 8.3. Avoid Double Encoding and Double Decoding

A common bug is taking UTF-8 bytes, decoding them with the wrong charset, and then re-encoding the resulting wrong string as UTF-8 for storage:

```text
Valid UTF-8 bytes
   ↓ decode with wrong charset
String with wrong characters
   ↓ encode as UTF-8
UTF-8 bytes representing that very wrong content
```

The resulting file may be completely **valid UTF-8**, yet the text remains corrupted. Ending up with valid UTF-8 does not prove prior steps used the right charset.

Track clearly at each boundary: “do we currently have bytes in charset X” or “do we currently have a Unicode String”. When a bug appears, inspect the **actual source bytes** before blindly re-converting.

## 9. Invalid Data: `String` Can Replace Characters Without Throwing

### 9.1. When Tolerant Decoding Is Desired

`new String(bytes, StandardCharsets.UTF_8)` is convenient, yet under Java's API, when data contains malformed/unmappable byte sequences, the `Charset`-accepting constructor **replaces** them with the corresponding replacement character.

Example:

```java
byte[] invalid = {(byte) 0xC3, (byte) 0x28};
String text = new String(invalid, StandardCharsets.UTF_8);

System.out.println(text.indexOf('\uFFFD') >= 0); // true
```

The two bytes `C3 28` do not form a valid UTF-8 sequence. `U+FFFD` is the **replacement character**, which can appear when decoding under a replacement policy.

This may be acceptable when displaying untrusted text under a clear policy, but is unsuitable when you must **preserve exact data** or **reject malformed input**.

### 9.2. When Strict Decoding Is Desired: `CharsetDecoder` and `REPORT`

For data requiring strict checking:

```java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static String decodeUtf8Strict(byte[] bytes)
        throws CharacterCodingException {
    return StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .decode(ByteBuffer.wrap(bytes))
            .toString();
}
```

This is an **illustrative method**. When the input has an invalid byte sequence, the decoder can throw `MalformedInputException`, a subtype of `CharacterCodingException`. The caller must handle or propagate the exception per contract. `REPORT` does not alter bytes; it rejects invalid decoding.

Even when bytes are valid under the charset, content may still **violate application format** (such as invalid JSON syntax). Encoding checks **do not replace** syntax and business validation.

### 9.3. Strict Encoding with `CharsetEncoder`

In the `String → byte[]` direction, `text.getBytes(charset)` also replaces characters unrepresentable in the target charset. This is critical for `US_ASCII`, `ISO_8859_1`, or restricted charsets.

If the application **must not allow character loss**, use `CharsetEncoder` with `CodingErrorAction.REPORT`:

```java
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.Charset;

static ByteBuffer encodeStrict(String text, Charset charset)
        throws CharacterCodingException {
    return charset.newEncoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .encode(CharBuffer.wrap(text));
}
```

The result is a `ByteBuffer` holding encoded bytes, ready to read from `position` to `limit` per buffer usage; extract a byte array if the API requires it. If an unencodable character is encountered, the method throws an error instead of inserting `?` or another replacement.

**Rule:** Choose the right charset first; then choose the invalid-data policy (reject/replace) according to system strictness. These two decisions are independent.

## 10. Standalone Java 17+ Example Independent of the Default Charset

The following program uses **a string with Vietnamese diacritics and a Unicode symbol**, yet prints only ASCII diagnostics and verification values so stdout does not depend on the terminal's Unicode display support.

It verifies:

1. `String.getBytes(UTF_8)` produces the expected byte sequence.
2. `new String(bytes, UTF_8)` restores the content.
3. `Files.writeString`/`Files.readString` with an explicit charset.
4. `Files.readString(path)` defaults to **UTF-8 per API** (unlike `new String(bytes)` which uses the default charset).
5. `OutputStreamWriter` and `InputStreamReader` explicitly using UTF-8.
6. ISO-8859-1 data decoded wrongly as UTF-8 produces a different result.
7. Strict `CharsetDecoder` rejects invalid UTF-8 bytes, whereas the `String` constructor with `Charset` replaces characters.

File **`ExplicitCharsetDemo.java`**:

```java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.io.Reader;
import java.io.Writer;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.HexFormat;

public final class ExplicitCharsetDemo {

    static void check(boolean condition, String label) {
        if (!condition) {
            throw new AssertionError(label);
        }
    }

    public static void main(String[] args) throws Exception {
        String message = "C\u00E0 ph\u00EA \u2615";

        byte[] utf8 = message.getBytes(StandardCharsets.UTF_8);
        String decoded = new String(utf8, StandardCharsets.UTF_8);
        check(message.equals(decoded), "UTF-8 round trip");

        System.out.println("utf8.hex="
                + HexFormat.of().withUpperCase().formatHex(utf8));
        System.out.println("utf8.bytes=" + utf8.length);
        System.out.println("chars=" + message.length());
        System.out.println("roundTrip=" + message.equals(decoded));

        Path temp = Files.createTempFile("encoding-demo-", ".txt");

        try {
            Files.writeString(temp, message, StandardCharsets.UTF_8);
            System.out.println("file.explicit=" + message.equals(
                    Files.readString(temp, StandardCharsets.UTF_8)));
            System.out.println("file.noArgUtf8="
                    + message.equals(Files.readString(temp)));
            System.out.println("file.bytesMatch=" + Arrays.equals(
                    utf8, Files.readAllBytes(temp)));
        } finally {
            Files.deleteIfExists(temp);
        }

        ByteArrayOutputStream out = new ByteArrayOutputStream();

        try (Writer writer = new OutputStreamWriter(
                out, StandardCharsets.UTF_8)) {
            writer.write(message);
        }

        StringBuilder text = new StringBuilder();

        try (Reader reader = new InputStreamReader(
                new ByteArrayInputStream(out.toByteArray()),
                StandardCharsets.UTF_8)) {
            char[] buf = new char[3];
            int n;
            while ((n = reader.read(buf)) != -1) {
                text.append(buf, 0, n);
            }
        }

        System.out.println("stream.roundTrip="
                + message.contentEquals(text));

        String latinText = "caf\u00E9";
        byte[] latin1 = latinText.getBytes(
                StandardCharsets.ISO_8859_1);
        System.out.println("latin1.hex="
                + HexFormat.of().withUpperCase().formatHex(latin1));
        System.out.println("wrongCharset.equal="
                + latinText.equals(new String(
                    latin1, StandardCharsets.UTF_8)));

        byte[] malformedUtf8 = {(byte) 0xC3, (byte) 0x28};

        try {
            StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(malformedUtf8));
            throw new AssertionError("malformed input should fail");
        } catch (CharacterCodingException expected) {
            System.out.println("invalidUtf8=REJECTED");
        }

        System.out.println("replacementCharacter="
                + (new String(malformedUtf8, StandardCharsets.UTF_8)
                    .indexOf('\uFFFD') >= 0));

        System.out.println("checks=PASS");
    }
}
```

Use JDK 17 or newer:

```bash
javac -encoding UTF-8 ExplicitCharsetDemo.java
java ExplicitCharsetDemo
```

**Compiled and verified stdout:**

```text
utf8.hex=43C3A0207068C3AA20E29895
utf8.bytes=12
chars=8
roundTrip=true
file.explicit=true
file.noArgUtf8=true
file.bytesMatch=true
stream.roundTrip=true
latin1.hex=636166E9
wrongCharset.equal=false
invalidUtf8=REJECTED
replacementCharacter=true
checks=PASS
```

### 10.1. Why Does the Example Use Unicode Escapes in Some Strings?

In Java source, `\u00E0`, `\u00EA`, and `\u2615` represent `à`, `ê`, and `☕` respectively. Java processes Unicode escapes at the language level when reading source. Writing this way keeps the example intact even if learners copy it through editors or terminals with different display settings.

**Do not confuse source-code encoding with runtime data encoding.** The `javac -encoding UTF-8` flag tells the compiler to read the **source code file** as UTF-8; it does not change the charset used by no-arg `String.getBytes()` or `InputStreamReader(InputStream)` inside the program.

### 10.2. Why Print Hex Instead of Printing Vietnamese Directly?

Terminal output depends on console and data-pipeline settings. Printing the hex string of the **encoded `byte[]`** confirms stable byte content without relying on the shell's glyph-rendering ability.

The `roundTrip=true` and `stream.roundTrip=true` assertions verify Unicode content integrity; `file.bytesMatch=true` verifies the **exact bytes** written to disk.

### 10.3. `Files.readString(path)` Is Not a Default-Charset Dependency Bug

`file.noArgUtf8=true` does not mean the current JVM merely happened to default to UTF-8. `Files.readString(Path)` **is specified by the Java API to use UTF-8**, so the result is accurate even when another API defaults to a different charset.

By contrast, replacing that decoding line with `new String(Files.readAllBytes(temp))` makes the code depend on the JVM's default charset again. For the exact same file, **API choice** determines whether there is environment dependence.

### 10.4. Explaining Latin-1 Data and Strict Errors

`latin1.hex=636166E9` is the ISO-8859-1 sequence of `"café"`. Because `E9` cannot stand validly on its own in UTF-8, decoding as UTF-8 does not return the original string.

`invalidUtf8=REJECTED` confirms that a decoder with `REPORT` throws a checked exception; `replacementCharacter=true` shows that the convenience `String` constructor uses replacement. In systems requiring data never to be silently altered, use the appropriate strict decoder.

`HexFormat` has existed since Java 17, so targeting JDK 17+ for this standalone program is deliberate. Foundational charset APIs such as `StandardCharsets.UTF_8` have existed since Java 7.

## 11. Migration and Cross-Environment Testing Checklist

To find places prone to charset dependence, inspect **text ↔ bytes boundaries** in your project's code:

- `new String(byte[])` or `new String(byte[], offset, length)` without a `Charset`.
- No-argument `String.getBytes()`.
- `new InputStreamReader(input)`, `new OutputStreamWriter(output)` missing a charset.
- `new FileReader(...)`/`new FileWriter(...)` forms without a specified charset.
- `Scanner`/`Formatter`/`PrintStream`/`PrintWriter` constructors that may use the default charset depending on overload and version.
- `ByteArrayOutputStream.toString()` without a charset (decodes bytes into text using the default charset).
- Libraries or helpers that may hide text ↔ bytes conversion internally.

**Do not mechanically rewrite every call that omits a charset.** `Files.readString(Path)`, `Files.writeString(Path,...)`, and several `Files` overloads already fix UTF-8. Purely binary APIs like `Files.readAllBytes` perform no character conversion. Classify each method properly before changing it.

### 11.1. Valuable Testing Strategies

1. **Exact byte tests:** compare `Arrays.equals(expectedUtf8, actualBytes)` or fixed hex representations.
2. **Round-trip tests:** decode with the same charset; verify `String.equals`.
3. **Non-ASCII data tests:** accented Vietnamese, currency symbols, emojis, mixed strings.
4. **Non-UTF-8 input tests:** if the contract permits, pick known inputs and verify the corresponding decoder.
5. **Malformed byte tests:** verify reject or replace policy works as expected.
6. **File/stream tests:** verify byte content outside convenience `String` paths.
7. **JDK migration tests:** compare behavior on JDK 17 and 18+ if the product supports both, especially constructors using the default charset.
8. **Cross-service communication tests:** when service A produces UTF-8 text, service B must read UTF-8 per headers/contract.
9. **Missing-metadata tests:** decide whether to report an error, apply a documented fallback policy, or require the user to specify an encoding.
10. **Newline and BOM tests if constrained by format:** these are separate from charset and byte order.

**Avoid making tests depend on environment defaults:** do not write `assertEquals("UTF-8", Charset.defaultCharset().name())` if the goal is merely to prove a file-reading function works. Good tests normally **assert content or bytes**, not that the host machine happens to have a specific default charset.

### 11.2. Diagnostic Command to Inspect the Environment

You can run:

```bash
java -XshowSettings:properties -version
```

and inspect encoding-related properties depending on the JDK. Querying `Charset.defaultCharset()` directly in code provides more accurate information when investigating runtime behavior. On Java 18+, the migration flag `-Dfile.encoding=COMPAT` exists per JEP 400 documentation, yet **do not use it as a substitute** for fixing code with implicit default charsets.

Do not conclude “same machine means same charset”: containers, service launchers, locales, JDK versions, and startup options can make JVM environments differ.

## 12. API Design Conventions for Reading/Writing Text

### 12.1. Two Clean Ways to Separate Responsibilities

**Approach A — API accepting/returning `String`:** If a component operates at the content level, exchange `String` and convert bytes only at the I/O layer. Charset is the **communication adapter's** responsibility:

```java
static void writeUtf8(Path path, String text) throws IOException {
    Files.writeString(path, text, StandardCharsets.UTF_8);
}

static String readUtf8(Path path) throws IOException {
    return Files.readString(path, StandardCharsets.UTF_8);
}
```

**Approach B — API accepting bytes:** If a component passes binary data or proxies payloads, keep `byte[]`/`ByteBuffer`, without converting bytes to text and back just to “simplify” code:

```java
static void copyBytes(Path source, Path target) throws IOException {
    Files.write(target, Files.readAllBytes(source));
}
```

The snippets above are **illustrative methods inside a class** with imports for `java.nio.file.Files`, `java.nio.file.Path`, `java.nio.charset.StandardCharsets`, and `java.io.IOException`. For very large data, instead of loading the entire file into RAM, use appropriate streaming/copy APIs; that is not specific to charsets.

### 12.2. When Multiple Charsets Must Be Supported

If an import feature allows users to pick a character encoding, pass `Charset` as an explicit parameter:

```java
static String readText(Path path, Charset charset)
        throws IOException {
    return Files.readString(
            path, java.util.Objects.requireNonNull(charset, "charset"));
}
```

At the call site, pass `StandardCharsets.UTF_8` or the charset determined from configuration/metadata; do not use `Charset.defaultCharset()` as an undocumented fallback if data correctness depends on that choice.

Agree on a policy for files missing charset metadata: without metadata, **there is no universal guaranteed way** to accurately guess the encoding of arbitrary byte sequences. If a fallback exists, document the decision and warn users when necessary.

### 12.3. Notes on BOM, Newlines, and Source Files

- **BOM** (*byte order mark*) can appear at the start of some Unicode formats. Presence/absence of a BOM must follow the file contract. Do not assume every Java API strips BOMs the way you want.
- **Newlines** can be `LF`, `CRLF`, or another sequence depending on the source. Choosing UTF-8 does not imply choosing a line-ending style; line methods like `readLine()` may strip line terminators.
- **Encoding of `.java` files** differs from encoding of data files. Specifying `javac -encoding UTF-8` when compiling UTF-8 source makes the build process explicit, yet does not replace runtime charset arguments.
- **JSON, CSV, HTTP, XML** have their own byte/charset rules per format and standard in use. You cannot assume every API named `readText` has an arbitrary default without checking the format's conventions.

## 13. Common Mistakes and How to Fix Them

| Mistake | Impact | Right approach |
| --- | --- | --- |
| `text.getBytes()` when sending a UTF-8 protocol | Bytes depend on default charset | `text.getBytes(StandardCharsets.UTF_8)` |
| `new String(bytes)` when receiving UTF-8 | Wrong decode when default is not UTF-8 | `new String(bytes, StandardCharsets.UTF_8)` |
| `new InputStreamReader(input)` | Implicitly uses default charset | Pass `StandardCharsets.UTF_8` or contract charset |
| `new OutputStreamWriter(output)` | Implicitly uses default charset | Pass `Charset` |
| Assuming Java 17 default is always UTF-8 | False across many JDK 17 environments | Verify runtime and fix code with explicit charset |
| Assuming Java 18+ makes charset parameters unnecessary | Other-charset data and compatibility still exist | Specify charset by format, not by host machine |
| Assuming `Files.readString(path)` uses the default charset | API specifies UTF-8 | Rely on spec; may pass UTF-8 explicitly |
| Testing only ASCII | Misses most encoding bugs | Test Vietnamese, emojis, byte fixtures |
| Using `text.length()` as UTF-8 byte count | Wrong when multi-byte characters exist | Measure `text.getBytes(UTF_8).length` |
| Treating binary data as UTF-8 text | Can lose/corrupt bytes | Keep bytes or Base64 per contract |
| Using replacing `String` constructor on strict input | Can mask invalid data | `CharsetDecoder` with `REPORT` |
| Encoding as Latin-1 when text has unrepresentable characters | Can cause replacement | `CharsetEncoder` with `REPORT` or change contract |
| Mutating `file.encoding` mid-runtime | Not a reliable conversion mechanism | Pass `Charset` right at the API |
| Using `ByteArrayOutputStream.toString()` when data is UTF-8 | Can decode using default charset | `toString(StandardCharsets.UTF_8)` |
| Assuming garbled terminal font means file encoding is wrong | Console charset is a separate issue | Inspect actual bytes and readers, separating I/O from display |
| Converting all files to UTF-8 without knowing the original charset | Can destroy data | Identify source before transcoding |

## 14. Self-Check Questions

**Q1.** Why can `new String(data)` work on a developer machine yet fail on another machine?  
**Answer:** It uses the JVM's default charset. The input is bytes, yet the source code does not specify decoding rules; other environments or older JDKs may use a different charset.

**Q2.** Does `StandardCharsets.UTF_8` depend on Windows/Linux locale?  
**Answer:** No. It is a fixed standard charset used for UTF-8 text/byte conversion.

**Q3.** On Java 18+, now that JEP 400 exists, should `StandardCharsets.UTF_8` be removed from all APIs?  
**Answer:** No. Data may use another charset per contract, the app may run on another JDK, and explicit specification helps readers see the format.

**Q4.** Does `Files.readString(path)` without a `Charset` use the default charset?  
**Answer:** No. The `Files.readString(Path)` API is defined to use UTF-8; unlike `new String(byte[])`.

**Q5.** Why does an all-ASCII file often fail to expose charset bugs?  
**Answer:** Many charsets represent basic ASCII using the exact same byte values, so a wrong charset may stay hidden until non-ASCII characters appear.

**Q6.** What happens if ISO-8859-1 bytes `63 61 66 E9` are read as UTF-8?  
**Answer:** They do not decode properly as `"café"`; byte `E9` standing alone is invalid in UTF-8. Pick the right charset or reject the input per policy.

**Q7.** Does `new String(bytes, UTF_8)` always throw an exception on malformed UTF-8 bytes?  
**Answer:** No. The constructor taking a `Charset` uses replacement for invalid data. To reject it, use `CharsetDecoder` with `CodingErrorAction.REPORT`.

**Q8.** When preserving the exact content of a binary file, should you pass through `new String(bytes, UTF_8)` to copy it?  
**Answer:** No. Arbitrary bytes may not be valid UTF-8 text and will be altered. Use binary APIs.

**Q9.** Does `javac -encoding UTF-8` automatically make every `new InputStreamReader(input)` at runtime use UTF-8?  
**Answer:** No. That compiler flag only handles **source file encoding**. Runtime I/O still follows the passed charset or the API's default.

**Q10.** Does `String.length()` equal the number of UTF-8 bytes that need to be sent?  
**Answer:** Not necessarily. For `"Cà phê ☕"`, `length()==8`, whereas UTF-8 has `12` bytes.

## 15. Summary and Active Official Documentation

**Key takeaways:**

- **Unicode text does not inherently carry a file's charset**; charset is a decision at the `String` ↔ `byte[]` conversion boundary.
- **Use `StandardCharsets.UTF_8` when the contract specifies UTF-8** instead of relying on the environment's default charset.
- **Do not treat all overloads omitting `Charset` as identical:** `String.getBytes()` and `new String(bytes)` depend on the default, whereas `Files.readString(Path)` and `Files.writeString(Path, ...)` are specified by Java as UTF-8.
- **JDK 17 and earlier can have environment-dependent default charsets; JDK 18+ defaults to UTF-8 under JEP 400**, yet data must still be read using the source's actual encoding.
- **Handle malformed input intentionally:** replacement works for certain tolerant displays; `CharsetDecoder/CharsetEncoder` with `REPORT` works when silent data loss is unacceptable.
- **Test with bytes and non-ASCII Unicode**, not just by looking at terminal stdout.

Oracle/OpenJDK documentation:

- [Java SE 17 — `java.nio.charset.StandardCharsets`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/charset/StandardCharsets.html): standard charset constants.
- [Java SE 17 — `java.nio.charset.Charset` and `defaultCharset()`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/charset/Charset.html): charset used by the JVM when an API genuinely picks the default.
- [Java SE 17 — `java.lang.String`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/String.html): `getBytes(Charset)` and decoding constructors with/without charset.
- [Java SE 17 — `java.nio.file.Files`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): `readString`, `writeString`, `newBufferedReader`, and UTF-8 overloads.
- [OpenJDK — JEP 400: UTF-8 by Default](https://openjdk.org/jeps/400): change in JDK 18 and compatibility configuration.
- [Java SE 17 — `CharsetDecoder`, `CharsetEncoder`, and `CodingErrorAction`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/charset/package-summary.html): controlling rejection/replacement of wrongly encoded data.