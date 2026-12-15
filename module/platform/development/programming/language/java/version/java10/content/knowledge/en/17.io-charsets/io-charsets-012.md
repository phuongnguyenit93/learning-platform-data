# Behavior with Invalid Byte Sequences Across Java I/O APIs

## 1. Why Can the Same Byte Sequence Be Handled Differently?

In Java, **bytes** and **characters** are not the same concept. `byte[]` is merely binary data; to turn it into a `String` or characters read from a `Reader`, you must **decode** it according to a `Charset` such as `StandardCharsets.UTF_8`.

Problems arise when a byte sequence **is not a valid text representation in the chosen charset**. For example, in UTF-8, the leading byte of a multi-byte character may be followed by an invalid byte. Java APIs **do not necessarily handle that error the same way**:

- One group of APIs **replaces the erroneous segment** with a replacement character and still returns text.
- Another group **reports an error** via an exception instead of silently producing lossy text.
- `CharsetDecoder` lets applications choose **REPORT**, **REPLACE**, or **IGNORE**.
- APIs that only read/write **raw bytes** perform no decoding step, so they never detect "invalid UTF-8" merely because data is invalid as UTF-8.

A point directly tied to **Java 10** is `ByteArrayOutputStream.toString(Charset)`, the `Charset`-taking overload added in Java 10. It follows a **replacement policy for invalid byte sequences**, differing from strict text-file reading APIs such as `Files.readString` or `Files.newBufferedReader`.

This lesson explains **"Behavior with Invalid Byte Sequences Across APIs"**, under the **Charsets in I/O** topic. The content prioritizes API contracts **still applicable in modern Java**, without relying on non-standard converters or obsolete behavior.

### Objectives After This Lesson

- Distinguish **malformed input**, **unmappable character**, **wrong charset**, and **undecoded raw bytes**.
- Predict which APIs replace invalid data, which throw exceptions, and **at what moment** the error occurs.
- Use `StandardCharsets.UTF_8` explicitly, avoiding environment default charsets.
- Understand `CodingErrorAction.REPORT`, `REPLACE`, `IGNORE`, along with `MalformedInputException` and `UnmappableCharacterException`.
- Choose byte reading, "lenient" text reading, or "reject-on-error" text reading suited to data integrity needs.
- Write a Java 17+ program comparing APIs on **the same malformed byte array**, with verified stdout.

## 2. Invalid Bytes Must Be Understood in a Charset Context

### 2.1. The Same Byte Can Mean Different Things Across Charsets

A byte array does not "self-declare" whether it is UTF-8, UTF-16, or another encoding. Decoding is only right when **the chosen charset matches how the data was created**. Bytes valid under one charset may be invalid under another; even without syntax errors, decoding with the wrong charset still produces wrong text (*mojibake*).

Example:

~~~java
var bytes = "Tiếng Việt".getBytes(java.nio.charset.StandardCharsets.UTF_8);
var text = new String(bytes, java.nio.charset.StandardCharsets.UTF_8);
System.out.println(text); // Tiếng Việt
~~~

When encoder and decoder both use UTF-8, the text is restored. Switching the decoding charset to another encoding can make Java return a wrong string **without throwing any error** if the bytes happen to be valid under the selected charset.

**Conclusion:** the decoder throwing no exception **never proves** you chose the source's true encoding.

### 2.2. Malformed Input: A Byte Sequence Violating Encoding Structure

Consider two bytes:

~~~java
byte[] invalidUtf8 = {(byte) 0xC3, (byte) 0x28};
~~~

In UTF-8, `0xC3` starts a two-byte sequence and requires a continuation byte of form `10xxxxxx`. However, `0x28` is the ASCII byte for `(`, not a continuation byte. Thus `C3 28` contains a **malformed UTF-8 sequence**.

A replacing decoder can produce:

~~~text
U+FFFD U+0028
~~~

- `U+FFFD`: **REPLACEMENT CHARACTER**, often displayed as ``.
- `U+0028`: character `(` validly decoded from byte `0x28`.

This is a concrete UTF-8 example verified on the JDK. **Do not generalize** that every corrupt byte sequence yields exactly one `U+FFFD`: the number of error spans, how erroneous bytes are grouped, and the replacement string depend on the encoding and decoder.

### 2.3. Truncated Input: Data Cut Mid-Character

A byte sequence may simply be waiting for more bytes during chunked reads, yet turn into an error **when reaching the end of input**:

~~~java
byte[] truncated = {(byte) 0xE2, (byte) 0x82};
~~~

This is the prefix of a three-byte UTF-8 sequence with only two bytes present. If more bytes arrive in the next buffer, the decoder must combine the parts. If **the stream ends** with no remaining byte, this becomes malformed input.

**Never** decode each chunk independently with `new String(chunk, UTF_8)` when a character can straddle a chunk boundary. That can generate spurious `U+FFFD` characters even when the full byte stream is completely valid. Use a stateful decoder/reader across reads.

### 2.4. Unmappable Character Differs from Malformed Input

According to `CharsetDecoder`, there are two types of decoding errors:

| Type | Meaning | Conceptual Example |
| --- | --- | --- |
| **Malformed input** | Bytes are not a valid encoded sequence under the active charset. | `C3 28` in UTF-8. |
| **Unmappable character** | Byte sequence is structurally valid for the encoding, yet cannot map to a Unicode character. | Possible in certain specialized charsets/mapping tables. |

Both can be handled under three policies—**REPORT**, **REPLACE**, and **IGNORE**—configured separately via `onMalformedInput` and `onUnmappableCharacter`.

For standard UTF-8, `C3 28` is **malformed**; do not force it into the unmappable category. When testing a real API, rely on the charset definition and the actual exception thrown.

## 3. Three Decoding Policies: REPORT, REPLACE, IGNORE

`CharsetDecoder` lets applications select error-handling behavior:

| Policy | When Encountering Bad Byte Sequences | Appropriate When |
| --- | --- | --- |
| `CodingErrorAction.REPORT` | Reports an error to the caller; via decoder convenience methods, can throw `MalformedInputException` or `UnmappableCharacterException`. | Data must conform to the charset; errors must be caught without silent data loss. |
| `CodingErrorAction.REPLACE` | Replaces the bad segment with the decoder's replacement string, typically `U+FFFD` by default. | Display-oriented data with an explicit policy accepting partial loss. |
| `CodingErrorAction.IGNORE` | Drops the invalid input segment. | Only when business logic **allows silent unflagged data loss**; generally should not be the default. |

**A newly created `CharsetDecoder` from `charset.newDecoder()` defaults to `REPORT`** for both malformed and unmappable errors. Yet that **does not mean every API taking a `Charset` uses REPORT**. Some APIs build a decoder with REPLACE, while certain text-file reading APIs choose strict error reporting.

You can configure explicitly:

~~~java
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

var decoder = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPLACE)
        .onUnmappableCharacter(CodingErrorAction.REPLACE);
~~~

When strictness is required:

~~~java
var strictDecoder = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);
~~~

Setting both actions makes the contract explicit even though the current default is also REPORT. `CharsetDecoder` holds **processing state**, so never casually share the same actively decoding instance across threads.

## 4. Comparison Table of Behavior Across APIs

This table focuses on **overloads using an explicit charset**, avoiding confusion with overloads relying on the default charset:

| API | Input / Output | Behavior on Invalid Decoding Bytes | Version Note |
| --- | --- | --- | --- |
| `new String(bytes, charset)` | `byte[] → String` | **REPLACE** with the charset's replacement string. | Supported API. |
| `ByteArrayOutputStream.toString(charset)` | Bytes written to buffer → `String` | **REPLACE**. | **Added in Java 10**. |
| `charset.decode(ByteBuffer)` | ByteBuffer → CharBuffer | **REPLACE** (convenience method). | Still supported. |
| `charset.newDecoder().decode(ByteBuffer)` | ByteBuffer → CharBuffer | Defaults to **REPORT**, throws appropriate `CharacterCodingException`. | Still supported. |
| Decoder with `REPLACE` | ByteBuffer → CharBuffer | Replaces invalid parts. | Configurable. |
| Decoder with `IGNORE` | ByteBuffer → CharBuffer | Drops invalid bytes. | Risks data loss. |
| `new InputStreamReader(in, charset)` | InputStream → Reader | Typically **REPLACE** by default for the `Charset` constructor. | Still supported. |
| `new InputStreamReader(in, charsetDecoder)` | InputStream → Reader | Follows **the passed decoder**'s policy; new decoders default to REPORT. | Still supported. |
| `Files.readString(path, charset)` | File → String | **Throws IOException** on malformed/unmappable input. | **Java 11+**. |
| `Files.readAllLines(path, charset)` | File → List<String> | **Throws IOException** when reading bad bytes. | Still supported. |
| `Files.newBufferedReader(path, charset)` | File → BufferedReader | **Read calls** throw IOException on bad bytes. | Still supported. |
| `Files.lines(path, charset)` | File → Stream<String> | May throw **UncheckedIOException** when consuming the Stream if a decoding error occurs after opening. | Still supported. |
| `Files.readAllBytes(path)` | File → byte[] | **Does not decode**, so does not judge UTF-8 validity. | Still supported. |
| `InputStream.read(...)` | InputStream → byte[] | **Does not decode**, only reads raw bytes. | Still supported. |

**Wording note:** `Files` APIs report failures under an `IOException` contract; the concrete subtype in the UTF-8 example is `MalformedInputException`. Do not assume every file-read error is charset-related: missing files, permission denials, or disk failures also produce IOException.

## 5. `new String(byte[], Charset)`: Replaces Invalid Data

Example:

~~~java
import java.nio.charset.StandardCharsets;

byte[] invalid = {(byte) 0xC3, (byte) 0x28};
String text = new String(invalid, StandardCharsets.UTF_8);

System.out.println(text); // (
~~~

Per JavaDoc, the constructor **always replaces malformed-input and unmappable-character sequences** with the charset's default replacement string. In the UTF-8 example, `` represents `U+FFFD`.

Notable implications:

1. Callers **receive no decoding exception** merely because the byte sequence is invalid.
2. `text` is still constructed and may carry **replacement markers**.
3. Part of the original byte information **has been lost** during conversion to a string.
4. Seeing `U+FFFD` in a `String` **does not conclusively prove** a decode error occurred: `U+FFFD` could also have existed validly in the source.

When bytes must be guaranteed valid UTF-8, **never rely on this constructor alone as validation**. Use a strict decoder or a strict file-reading API and handle exceptions explicitly.

### 5.1. Why Specify the Charset Explicitly?

~~~java
var text = new String(bytes, StandardCharsets.UTF_8);
~~~

is clearer than:

~~~java
// Avoid if the data format already specifies a concrete encoding:
var text = new String(bytes);
~~~

The no-charset overload depends on runtime default-charset rules and has documented differences regarding invalid data. Even though modern JDKs standardize the default charset more broadly, **interchanged data should still be decoded with the charset specified in the protocol or file format**, not guessed from the environment.

### 5.2. Replacement Happens Before You Inspect the String

Once you call `new String(bytes, UTF_8)` and get a substituted string, you generally cannot reconstruct **the exact bad bytes** from `text.getBytes(UTF_8)`. Code point `U+FFFD` encodes into valid UTF-8 bytes for the replacement character, not the damaged `0xC3` byte.

If you need raw evidence for log forensics or data recovery, **retain the original `byte[]`**, at least until validation completes.

## 6. `ByteArrayOutputStream.toString(Charset)`: Notable Java 10 Behavior

`ByteArrayOutputStream` holds data in memory as bytes. Since **Java 10**, the method:

~~~java
public String toString(Charset charset)
~~~

lets you decode accumulated bytes using a specific `Charset`.

Example:

~~~java
import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;

byte[] invalid = {(byte) 0xC3, (byte) 0x28};

var buffer = new ByteArrayOutputStream();
buffer.write(invalid, 0, invalid.length);

var decoded = buffer.toString(StandardCharsets.UTF_8);
System.out.println(decoded); // (
~~~

**Contract:** `toString(Charset)` **REPLACES** malformed and unmappable sequences, behaving like `new String(bytes, charset)` in this situation. It **does not throw `MalformedInputException`** to report decoding errors.

### 6.1. Reading Raw Bytes Is Not Decoding

These two calls serve different purposes:

~~~java
byte[] exactBytes = buffer.toByteArray(); // raw bytes, preserving C3 28
String displayText = buffer.toString(StandardCharsets.UTF_8); // text with errors replaced
~~~

- `toByteArray()` returns a copy of the buffer's byte data, **without decoding**.
- `toString(Charset)` decodes and can replace invalid data.
- Creating the string **does not alter the bytes stored in the buffer**.

If data might not be text, keep handling `byte[]` as bytes until the exact format and charset are known.

### 6.2. Do Not Confuse Overloads With and Without Charset

Parameterless `ByteArrayOutputStream.toString()` uses the default charset; `toString(Charset)` states the encoding explicitly; overloads taking a `String` charset name also exist. For data with a defined format, prefer `toString(StandardCharsets.UTF_8)` rather than omitting the charset.

**Do not use the deprecated `toString(int hibyte)` overload.** It does not convert bytes to characters via a proper charset and has no place in modern Java.

### 6.3. When Strict Reading from ByteArrayOutputStream Is Needed

If bytes in the buffer must be valid UTF-8:

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;

var text = StandardCharsets.UTF_8
        .newDecoder()                  // defaults to REPORT
        .decode(ByteBuffer.wrap(buffer.toByteArray()))
        .toString();                    // may throw CharacterCodingException
~~~

Place this inside a method handling or declaring `CharacterCodingException`/`IOException` appropriately. **You cannot switch `ByteArrayOutputStream.toString(Charset)` from REPLACE to REPORT via another parameter**; you must use a decoder with your desired policy.

## 7. `Charset.decode(ByteBuffer)` Differs from `CharsetDecoder.decode(ByteBuffer)`

Two very similar-looking calls have different contracts:

~~~java
var utf8 = java.nio.charset.StandardCharsets.UTF_8;

// Convenience API: uses REPLACE policy
var lenient = utf8.decode(java.nio.ByteBuffer.wrap(invalid));

// Newly created decoder: defaults to REPORT
var strict = utf8.newDecoder().decode(
        java.nio.ByteBuffer.wrap(invalid));
~~~

For bytes `C3 28`:

- `utf8.decode(...)` returns a `CharBuffer` containing the replacement character followed by `(`.
- `utf8.newDecoder().decode(...)` **throws `MalformedInputException`** in the illustrated case.

The `Charset.decode` JavaDoc describes this convenience method as roughly equivalent to creating a decoder with `onMalformedInput(REPLACE)` and `onUnmappableCharacter(REPLACE)`. **Never assume every method named `decode` is strict.**

### 7.1. Using `CharsetDecoder` with Explicit Configuration

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

var utf8 = StandardCharsets.UTF_8;

// Strict: report on error.
var report = utf8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

// Lenient: replace on error.
var replace = utf8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPLACE)
        .onUnmappableCharacter(CodingErrorAction.REPLACE);

// Lossy: drop on error.
var ignore = utf8.newDecoder()
        .onMalformedInput(CodingErrorAction.IGNORE)
        .onUnmappableCharacter(CodingErrorAction.IGNORE);
~~~

**Example results for `C3 28`:**

| Decoder | Result |
| --- | --- |
| `report.decode(ByteBuffer.wrap(invalid))` | `MalformedInputException` |
| `replace.decode(ByteBuffer.wrap(invalid))` | `U+FFFD U+0028` |
| `ignore.decode(ByteBuffer.wrap(invalid))` | `U+0028`, dropping bad bytes |

Never choose `IGNORE` just to "make the file readable": it can drop delimiters, important values, or text segments the application needs for integrity.

### 7.2. `CodingErrorAction.REPLACE` Can Use a Different Replacement String

`CharsetDecoder.replaceWith(String)` lets you set a custom replacement string if valid for the decoder; the default for standard decoders is usually `U+FFFD`.

~~~java
var decoder = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPLACE)
        .onUnmappableCharacter(CodingErrorAction.REPLACE)
        .replaceWith("?");
~~~

When displaying corrupted data, a custom replacement can be helpful. Yet replacing with `?` makes it harder to distinguish real question marks from bad data, so choose per requirements.

### 7.3. Never Share an Active Decoder Across Threads

A `CharsetDecoder` is stateful with its own `reset/decode/flush` lifecycle. Use **a fresh decoder per independent decode operation** or manage its lifecycle strictly. An active decoding instance is not a stateless service to share concurrently.

When decoding across multiple buffers, understand `CoderResult.UNDERFLOW`, `OVERFLOW`, `endOfInput`, and `flush()`. Unless very low-level byte control is needed, **`InputStreamReader` with a properly configured decoder** is usually easier to maintain.

## 8. `InputStreamReader`: Pass Charset or Pass CharsetDecoder?

`InputStreamReader` bridges `InputStream` (bytes) to `Reader` (characters). Two constructors deserve distinction.

### 8.1. `InputStreamReader(InputStream, Charset)`: Replaces Invalid Data

~~~java
import java.io.ByteArrayInputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;

byte[] invalid = {(byte) 0xC3, (byte) 0x28};

try (var reader = new InputStreamReader(
        new ByteArrayInputStream(invalid),
        StandardCharsets.UTF_8)) {
    // reader.read(...) returns characters including U+FFFD for invalid bytes
}
~~~

With the **`Charset`** constructor, Java 17+/modern JDKs yield `U+FFFD` and `(` on `C3 28`. It is **not strictly equivalent by default** to `Files.newBufferedReader(path, UTF_8)`.

### 8.2. `InputStreamReader(InputStream, CharsetDecoder)`: Follows the Passed Decoder

~~~java
import java.io.ByteArrayInputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;

var decoder = StandardCharsets.UTF_8.newDecoder(); // defaults to REPORT

try (var reader = new InputStreamReader(
        new ByteArrayInputStream(invalid),
        decoder)) {
    reader.read(); // may throw MalformedInputException
}
~~~

**The distinguishing detail is the second argument**:

- `StandardCharsets.UTF_8` has type **`Charset`**.
- `StandardCharsets.UTF_8.newDecoder()` has type **`CharsetDecoder`**.

If the decoder was configured with `REPLACE` or `IGNORE`, `InputStreamReader` uses that policy.

### 8.3. Errors May Surface When Calling `read()`, Not When Opening the Reader

`InputStreamReader` creates a Reader object before reading starts. Corrupted bytes are normally detected only **when reading actually reaches and decodes them**.

If you must validate that **the entire** document is valid UTF-8, you must actually **read to the end** through a strict decoder. Merely constructing the Reader, checking `ready()`, or reading the first few characters does not prove the rest of the file is valid.

### 8.4. Chunked Reads Must Not Split Multi-Byte Characters Independently

`InputStreamReader` maintains byte and character state across `read()` calls; a UTF-8 character split across two reads will not be treated as malformed as long as the stream supplies the remaining bytes.

Contrast with the anti-pattern:

~~~java
// ANTI-PATTERN if any chunk can end mid-UTF-8 character:
// while ((n = in.read(bytes)) != -1) {
//     text.append(new String(bytes, 0, n, StandardCharsets.UTF_8));
// }
~~~

In the anti-pattern, `new String` decodes each slice independently and can insert `U+FFFD` right inside a valid character. **Solution:** use a single Reader/CharsetDecoder across the entire stream and handle end-of-input properly.

## 9. `Files` Text Reading: Error-Reporting Policy

Text-reading APIs in `java.nio.file.Files` follow a different contract from `new String(bytes, charset)`. When detecting malformed or unmappable byte sequences, they **report `IOException`** instead of silently substituting and returning a string like the String constructor.

### 9.1. `Files.readString(path, charset)` — Java 11+

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path path = Path.of("data.txt");

String text = Files.readString(path, StandardCharsets.UTF_8);
~~~

If bytes in the file are invalid UTF-8, the call can throw `MalformedInputException` (a subclass of `IOException`) or another matching decode error. **Unlike** `new String(Files.readAllBytes(path), UTF_8)`, which uses REPLACE.

Default usage:

~~~java
var text = Files.readString(path); // equivalent to using UTF-8
~~~

`readString(path)` and `readString(path, UTF_8)` both report errors on invalid UTF-8 bytes. `Files.readString` was introduced in **Java 11**, so this is a modern API example running on Java 17+, **not an API introduced in Java 10**.

This method reads the entire file into a String, suiting small/medium files; do not mechanically use it to load huge text files.

### 9.2. `Files.readAllLines(path, charset)`

~~~java
var lines = Files.readAllLines(path, StandardCharsets.UTF_8);
~~~

Likewise, if malformed/unmappable bytes appear while reading lines, the method reports `IOException`. It **does not guarantee returning the valid initial lines and skipping the error**. If the operation fails to complete, the caller receives the error.

### 9.3. `Files.newBufferedReader(path, charset)`

~~~java
try (var reader = Files.newBufferedReader(
        path, StandardCharsets.UTF_8)) {
    String line;
    while ((line = reader.readLine()) != null) {
        // use valid lines
    }
}
~~~

JavaDoc states **Reader methods reading the file throw `IOException` if a malformed or unmappable byte sequence is encountered**.

An easily missed difference:

~~~java
// Can replace bad bytes:
new java.io.BufferedReader(new java.io.InputStreamReader(
        Files.newInputStream(path), StandardCharsets.UTF_8));

// Reports errors on wrong-charset bytes:
Files.newBufferedReader(path, StandardCharsets.UTF_8);
~~~

**Both return `BufferedReader`, yet they do not necessarily share the same error policy.** Never infer decoding behavior from the return type alone; inspect the factory/constructor creating the Reader and its internal decoder.

### 9.4. `Files.lines(path, charset)`: Errors Can Surface When the Stream Is Consumed

~~~java
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;

try (var lines = Files.lines(path, StandardCharsets.UTF_8)) {
    lines.forEach(System.out::println);
} catch (UncheckedIOException ex) {
    System.err.println("Error while reading stream: " + ex.getCause());
}
~~~

`Files.lines` returns a **lazy** Stream of lines, holding the file open until closed. If opening the file fails, `Files.lines` itself can throw **checked `IOException`**. If bad bytes are encountered **after the Stream was returned**, JavaDoc specifies that the `IOException` is wrapped in **`UncheckedIOException`** during the Stream operation triggering reading, such as `forEach` or `toList`.

**Watch the code carefully:** the snippet above sits inside a method already declaring `throws IOException` or an outer `catch (IOException)`. Catching `UncheckedIOException` does not replace handling the checked error when opening the file.

A pattern handling both:

~~~java
try (var lines = Files.lines(path, StandardCharsets.UTF_8)) {
    var selected = lines.filter(s -> !s.isBlank()).toList();
    System.out.println(selected.size());
} catch (UncheckedIOException ex) {
    // Read/decode error after the Stream was opened.
    throw new java.io.IOException("Invalid text while streaming", ex.getCause());
} catch (java.io.IOException ex) {
    // File-open failure or other I/O error.
    throw ex;
}
~~~

This snippet assumes the enclosing method **declares `throws IOException`**. Converting `UncheckedIOException` back into checked `IOException` is an application error-design choice, not mandatory.

**Important boundary:** merely creating the `Stream` does not mean the whole file was validated. If the pipeline short-circuits via `findFirst` or `limit`, it may **never reach corrupt bytes near the end of the file**.

## 10. `Files.readAllBytes` and InputStream: Do Not Check Encoding

~~~java
byte[] raw = Files.readAllBytes(path);
~~~

This method only reads **raw bytes**, having no idea whether they are JPEG, ZIP, UTF-8, or a custom protocol. If a file contains `C3 28`, `Files.readAllBytes` returns those two bytes with no charset error.

Similarly:

~~~java
try (var in = Files.newInputStream(path)) {
    byte[] raw = in.readAllBytes(); // reads bytes only, no decoding
}
~~~

**I/O errors can still occur**, such as a missing file or read failure. Yet that is not an "invalid UTF-8" error detected by a decoder.

Benefits of retaining raw bytes:

- You can validate using a strict decoder once the charset is known.
- You can record hashes or preserve bad byte samples for troubleshooting.
- You can pick a REPLACE/IGNORE decoder once data policies are clear.
- You can pass untouched bytes to the component responsible for protocol-specific decoding.

**Anti-pattern:** calling `Files.readAllBytes` and silently trusting the data is valid text just because reading threw no exception.

## 11. When Are Errors Detected?

| API | When Can Decode Errors Be Detected? | Result / Error Type |
| --- | --- | --- |
| `new String(bytes, UTF_8)` | Immediately on String construction, yet handled via REPLACE. | String with replacement characters. |
| `ByteArrayOutputStream.toString(UTF_8)` | When converting buffer to String, yet REPLACE. | String with replacement characters. |
| `UTF_8.decode(buffer)` | While decoding whole buffer, yet REPLACE. | `CharBuffer` with replacement characters. |
| `UTF_8.newDecoder().decode(buffer)` | Inside the decode call. | Checked `CharacterCodingException` on failure. |
| `InputStreamReader(in, UTF_8.newDecoder())` | When `read` decodes up to bad bytes. | `IOException`/`MalformedInputException`. |
| `Files.readString` | During the file-reading call. | Checked `IOException`. |
| `Files.readAllLines` | During the file-reading call. | Checked `IOException`. |
| `Files.newBufferedReader` | When using Reader to read up to the error. | Checked `IOException` on read operations. |
| `Files.lines` | Either on file open or when a terminal operation consumes the Stream. | `IOException` on open; `UncheckedIOException` after Stream is returned. |
| `Files.readAllBytes` | No decoding step to detect charset errors. | Raw bytes or non-decoding I/O errors. |

If your app inspects exception types, remember `MalformedInputException` and `UnmappableCharacterException` are concrete subclasses of `CharacterCodingException`, which itself extends `IOException`. `UncheckedIOException` is a runtime wrapper holding a **cause `IOException`**.

**Never treat specific exception message text as an API contract.** JDKs can report differing byte/index details; rely on exception types and application-recorded context.

## 12. Complete Java 17+ Example: Same Bad Bytes, Different API Behaviors

Create **`CharsetInvalidBytesDemo.java`**:

~~~java
import java.io.*;
import java.nio.ByteBuffer;
import java.nio.charset.*;
import java.nio.file.*;
import java.util.Locale;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class CharsetInvalidBytesDemo {
    static String points(String s) {
        return s.codePoints()
                .mapToObj(code -> String.format(Locale.ROOT, "U+%04X", code))
                .collect(Collectors.joining(" "));
    }

    static String readAll(Reader reader) throws IOException {
        StringBuilder result = new StringBuilder();
        char[] buffer = new char[16];
        int count;
        while ((count = reader.read(buffer)) != -1) {
            result.append(buffer, 0, count);
        }
        return result.toString();
    }

    public static void main(String[] args) throws IOException {
        byte[] invalid = {(byte) 0xC3, (byte) 0x28};
        Charset utf8 = StandardCharsets.UTF_8;

        System.out.println("String=" + points(new String(invalid, utf8)));

        ByteArrayOutputStream bytesOut = new ByteArrayOutputStream();
        bytesOut.write(invalid);
        System.out.println("ByteArrayOutputStream=" +
                points(bytesOut.toString(utf8)));

        System.out.println("Charset.decode=" +
                points(utf8.decode(ByteBuffer.wrap(invalid)).toString()));

        try (Reader reader = new InputStreamReader(
                new ByteArrayInputStream(invalid), utf8)) {
            System.out.println("InputStreamReader(Charset)=" +
                    points(readAll(reader)));
        }

        CharsetDecoder strict = utf8.newDecoder();
        try {
            strict.decode(ByteBuffer.wrap(invalid));
        } catch (MalformedInputException ex) {
            System.out.println("Decoder REPORT=" +
                    ex.getClass().getSimpleName());
        }

        CharsetDecoder replace = utf8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPLACE);
        System.out.println("Decoder REPLACE=" +
                points(replace.decode(ByteBuffer.wrap(invalid)).toString()));

        CharsetDecoder ignore = utf8.newDecoder()
                .onMalformedInput(CodingErrorAction.IGNORE);
        System.out.println("Decoder IGNORE=" +
                points(ignore.decode(ByteBuffer.wrap(invalid)).toString()));

        try (Reader reader = new InputStreamReader(
                new ByteArrayInputStream(invalid), utf8.newDecoder())) {
            readAll(reader);
        } catch (MalformedInputException ex) {
            System.out.println("InputStreamReader(Decoder)=" +
                    ex.getClass().getSimpleName());
        }

        Path file = Files.createTempFile("charset-invalid-demo-", ".bin");
        try {
            Files.write(file, invalid);
            System.out.println("Files.readAllBytes=" +
                    (Files.readAllBytes(file).length));

            try {
                Files.readString(file, utf8);
            } catch (MalformedInputException ex) {
                System.out.println("Files.readString=" +
                        ex.getClass().getSimpleName());
            }

            try {
                Files.readAllLines(file, utf8);
            } catch (MalformedInputException ex) {
                System.out.println("Files.readAllLines=" +
                        ex.getClass().getSimpleName());
            }

            try (BufferedReader reader =
                         Files.newBufferedReader(file, utf8)) {
                readAll(reader);
            } catch (MalformedInputException ex) {
                System.out.println("Files.newBufferedReader=" +
                        ex.getClass().getSimpleName());
            }

            try (Stream<String> lines = Files.lines(file, utf8)) {
                lines.toList();
            } catch (UncheckedIOException ex) {
                System.out.println("Files.lines=" +
                        ex.getClass().getSimpleName() + "(" +
                        ex.getCause().getClass().getSimpleName() + ")");
            }
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
~~~

Run with JDK 17 or later:

~~~bash
javac -encoding UTF-8 CharsetInvalidBytesDemo.java
java CharsetInvalidBytesDemo
~~~

**Stdout verified on JDK 24:**

~~~text
String=U+FFFD U+0028
ByteArrayOutputStream=U+FFFD U+0028
Charset.decode=U+FFFD U+0028
InputStreamReader(Charset)=U+FFFD U+0028
Decoder REPORT=MalformedInputException
Decoder REPLACE=U+FFFD U+0028
Decoder IGNORE=U+0028
InputStreamReader(Decoder)=MalformedInputException
Files.readAllBytes=2
Files.readString=MalformedInputException
Files.readAllLines=MalformedInputException
Files.newBufferedReader=MalformedInputException
Files.lines=UncheckedIOException(MalformedInputException)
~~~

### 12.1. Why Print Unicode Code Points Instead of the Corrupted Character?

`points` turns each code point into a `U+XXXX` string. That way stdout **does not depend on terminal fonts or ability to render ``**. The `C3 28` sequence under UTF-8 clearly shows `U+FFFD U+0028` when using REPLACE.

This is useful when writing tests or debugging encoding issues: rendering a glyph alone may fail to distinguish bad bytes, genuine replacement characters, and font glitches.

### 12.2. Why Does `Files.lines` Appear as `UncheckedIOException`?

Unlike `readString`, which reads eagerly, `Files.lines` returns a Stream and defers reading. The decode error occurs when `lines.toList()` consumes data. Because reading happens **after `Files.lines` returned**, the API wraps the IOException inside `UncheckedIOException`.

For file-opening errors, `Files.lines` still declares `throws IOException`. `main throws IOException` lets that checked branch propagate, while the deferred decode failure is caught as `UncheckedIOException`.

### 12.3. Why Do `InputStreamReader(Charset)` and `InputStreamReader(Decoder)` Differ?

- The `Charset` constructor uses the replacement policy in this example.
- The `CharsetDecoder` constructor follows the passed decoder, which **defaults to REPORT**.

The decisive factor is the **decoder initialization contract**, not "both have Reader in their names".

### 12.4. Why Doesn't This Demo Use an Existing Project File?

The program creates a **temporary file** containing the exact two bytes `C3 28`, reads it with different APIs, and deletes it in `finally`. All tests use the identical byte payload and UTF-8 charset, avoiding dependence on user files or terminal encoding.

The code closes Readers/Streams properly with `try-with-resources`, aligning with modern I/O practice.

## 13. When Invalid Bytes Appear at the End of a File or Across Buffers

Errors do not always sit at the first byte.

Suppose a file contains:

~~~text
48 65 6C 6C 6F 0A E2 82
~~~

The leading bytes are `Hello` and a newline; `E2 82` is an incomplete prefix of a three-byte UTF-8 character.

- `new String(bytes, UTF_8)` may return `Hello` with a trailing replacement character under REPLACE.
- `Files.readString(path, UTF_8)` detects the error upon reading to the end and failing to return a complete valid String.
- `Files.newBufferedReader` may read initial characters/lines and throw when reaching the trailing bytes.
- `Files.lines` may yield the first line and throw `UncheckedIOException` when a terminal operation reaches the bad section.
- If reading stops **before reaching the bad bytes**, you have not proven the entire file is valid.

**Do not use short-circuiting as whole-file validation:**

~~~java
// Only checks data the pipeline actually reads:
try (var lines = Files.lines(path, StandardCharsets.UTF_8)) {
    var first = lines.findFirst();
}
~~~

If the bad bytes sit at the end of the file, calling `findFirst` alone may never reach that offset. To validate all bytes, decode the entire file under `REPORT`.

## 14. When Are Charset Mistakes Undetected Despite Wrong Output?

One of the hardest bugs to debug is **mojibake**: bytes are completely valid under the decoding charset, yet **it is not the source charset**.

For example, if a file was encoded in charset A while the app reads it in charset B and the bytes are valid under B, even a strict decoder returns a wrong string **without throwing `MalformedInputException`**.

This differs from genuinely malformed UTF-8 sequences:

| Scenario | Will a Strict Decoder Reliably Catch It? |
| --- | --- |
| Byte sequence invalid in the selected charset | Yes, once decoding actually passes the bad segment. |
| Valid byte sequence, yet chosen charset mismatches source | **Not necessarily**; can produce wrong text. |
| Text data with valid encoding, yet invalid business content | No; requires separate business validation. |
| Non-text data forced through UTF-8 reading | May fail or produce gibberish depending on bytes. |

**Good workflow:** determine the charset from protocol standards, metadata, system contracts, or file formats; decode strictly when integrity matters; then validate text semantics in the application. Never use `Charset.defaultCharset()` as an auto-detection scheme for external data.

## 15. Data Loss Under REPLACE/IGNORE and Round-Trip Capability

Suppose original data is:

~~~text
C3 28
~~~

Calling `new String(bytes, UTF_8)` builds a string with `U+FFFD U+0028`. Encoding this string back to UTF-8 encodes `U+FFFD` into valid UTF-8 bytes **different from the original `C3` byte**. Thus, you cannot expect:

~~~java
byte[] original = {(byte) 0xC3, (byte) 0x28};
String decoded = new String(original, StandardCharsets.UTF_8);
byte[] encodedAgain = decoded.getBytes(StandardCharsets.UTF_8);

// You cannot claim original and encodedAgain are equal.
~~~

**REPLACE** leaves a marker that data failed to decode, yet **does not preserve original bytes**. **IGNORE** erases even the marker of the erroneous span.

For digital signatures, hashes, legal records, financial transactions, auditable data, or any input **that must never be silently altered**, preserve source bytes and choose strict/error-reporting decoding.

If only displaying error logs or loss-tolerant user content, REPLACE can be the right choice, provided the policy is explicit in the design.

## 16. Distinguishing Decoding Direction from Encoding Direction

This lesson focuses on **bytes → characters** (*decode*). The reverse is **characters → bytes** (*encode*), which also has error policies using different APIs:

| Direction | Convenience API | Fine-Grained Control API |
| --- | --- | --- |
| Decode `byte[] → String` | `new String(bytes, charset)`, `charset.decode(buffer)` | `CharsetDecoder` with REPORT/REPLACE/IGNORE |
| Encode `String → byte[]` | `string.getBytes(charset)` | `CharsetEncoder` with REPORT/REPLACE/IGNORE |

Example:

~~~java
var text = "Tiếng Việt";

// Encoding as UTF-8:
byte[] encoded = text.getBytes(StandardCharsets.UTF_8);

// Decoding as UTF-8:
String decoded = new String(encoded, StandardCharsets.UTF_8);
~~~

For `String.getBytes(Charset)`, JavaDoc specifies a **replacement** policy for malformed/unmappable character sequences when encoding; to catch errors, use `CharsetEncoder`. For instance, a charset supporting a narrow character set cannot represent certain Unicode letters; that is an **encode/unmappable** error, distinct from malformed UTF-8 bytes during decoding.

`Files.writeString(path, text, charset)` uses a text-writing contract and can throw `IOException` if content cannot be encoded with the selected charset. Therefore, do not assume every path from String to bytes handles errors identically.

## 17. Choosing APIs by Business Requirement

### 17.1. Data Must Be Strictly Valid: Report Errors

When receiving a `byte[]` from a network or message broker under a UTF-8 contract, use a strict decoder:

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.StandardCharsets;

static String decodeUtf8Strict(byte[] bytes) throws CharacterCodingException {
    return StandardCharsets.UTF_8.newDecoder()
            .decode(ByteBuffer.wrap(bytes))
            .toString();
}
~~~

If data is malformed, the caller gets a checked exception and can:

1. Reject the request/message per contract.
2. Log details about the source, file name, record address, and byte count.
3. Preserve bad byte samples (where permitted and properly secured).
4. Avoid replacing bad bytes with `` and treating it as valid data.

You can explicitly set `onMalformedInput(REPORT)` and `onUnmappableCharacter(REPORT)` for readability.

### 17.2. Display-Only Data: Accept REPLACE

If input is text purely for display and the app chooses to tolerate corrupted parts:

~~~java
static String decodeUtf8ForDisplay(byte[] bytes) {
    return new String(bytes, StandardCharsets.UTF_8);
}
~~~

Understand that callers cannot tell how many decode errors were replaced from the returned string alone. When monitoring data quality, perform **separate validation** or count errors at a strict read layer beforehand, rather than guessing from `U+FFFD` occurrences.

### 17.3. Text Files: Prefer Explicit File-Reading APIs

For small/moderate text files:

~~~java
String contents = Files.readString(path, StandardCharsets.UTF_8);
~~~

This call reports errors on malformed/unmappable bytes. It fits well when the application wants to **reject** wrong-charset files.

If the file is large or line-by-line processing is preferred:

~~~java
try (var reader = Files.newBufferedReader(
        path, StandardCharsets.UTF_8)) {
    // Read and process line by line, handling IOException on invalid data.
}
~~~

If streaming lines:

~~~java
try (var lines = Files.lines(path, StandardCharsets.UTF_8)) {
    // Run terminal operation; watch for UncheckedIOException while reading.
}
~~~

If you want **default error replacement** rather than reporting, explicitly build `InputStreamReader` with a charset or a `REPLACE`-configured decoder, rather than assuming `Files.newBufferedReader` uses the same policy.

### 17.4. Binary Data: Never Decode

If the file is an image, ZIP, PDF, audio, encrypted payload, or binary format:

~~~java
byte[] bytes = Files.readAllBytes(path);
~~~

Never call `new String(bytes, UTF_8)` just to "read the file" if the file **is not text**. Replacing binary bytes with characters destroys data integrity.

### 17.5. Byte-Accumulating Buffers: Know Java 10's Policy

For a `ByteArrayOutputStream` receiving a network payload:

~~~java
var payload = new java.io.ByteArrayOutputStream();
// ... write bytes into payload

String display = payload.toString(StandardCharsets.UTF_8); // REPLACE
byte[] raw = payload.toByteArray();                         // undecoded
~~~

If the API requires **valid UTF-8**, decode `raw` with a `REPORT` `CharsetDecoder` rather than treating `toString(Charset)` as validation.

## 18. Exceptions and Layer-Appropriate Handling

Clean code organization:

~~~java
try {
    var text = Files.readString(path, StandardCharsets.UTF_8);
    // Process successfully decoded text.
} catch (java.nio.charset.MalformedInputException ex) {
    // File contains malformed byte sequences in the selected charset.
} catch (java.nio.charset.UnmappableCharacterException ex) {
    // Structurally valid sequence cannot map to a character.
} catch (java.io.IOException ex) {
    // Other I/O errors: missing file, permissions, disk read error...
}
~~~

This snippet must sit in a method with `path` of type `Path` and suitable imports. The first two catches are **subclasses of IOException**, so they must appear **before `catch(IOException)`**.

With `CharsetDecoder.decode(ByteBuffer)`:

~~~java
try {
    var text = StandardCharsets.UTF_8.newDecoder()
            .decode(ByteBuffer.wrap(raw))
            .toString();
} catch (java.nio.charset.CharacterCodingException ex) {
    // Coding error under REPORT policy.
}
~~~

With `Files.lines`, deferred decode errors appear via `UncheckedIOException`; inspect `ex.getCause()` to distinguish causes when needed. Never catch `RuntimeException` broadly and treat everything as a charset error.

In batch processing, if a file is corrupted and skipped, **record which file, which charset, and the cause** before continuing. If required data cannot be missing, abort or propagate the failure upward instead of continuing silently.

## 19. Common Misconceptions

| Misconception | Why It Is Wrong | Correct Practice |
| --- | --- | --- |
| "With the same UTF-8, every API throws the same error." | `String` and `ByteArrayOutputStream.toString(Charset)` REPLACE; `Files.readString` reports errors. | Read the contract of each specific API. |
| "`charset.decode(buffer)` and `charset.newDecoder().decode(buffer)` are identical." | Convenience `Charset.decode` REPLACES; new decoders REPORT by default. | Pick the API matching your desired policy. |
| "`new String(bytes,UTF_8)` is a UTF-8 validator." | Constructor replaces bad bytes and still returns a String. | Use a `REPORT` decoder to validate. |
| "Java 10's `ByteArrayOutputStream.toString(Charset)` throws MalformedInputException." | It uses REPLACE per JavaDoc. | Call `toByteArray()` and use a strict decoder if needed. |
| "`InputStreamReader(in, UTF_8)` behaves like `Files.newBufferedReader(path,UTF_8)`." | Invalid-byte handling policies differ. | Pass an explicit decoder to Reader or use Files per contract. |
| "`Files.lines` errors always throw immediately when opening the Stream." | Stream is lazy; decode errors can occur during terminal operations. | Catch `UncheckedIOException` during consumption; close Stream. |
| "`Files.readAllBytes` succeeding proves the file is valid UTF-8." | The API performs no decoding. | Validate with a strict decoder if text is expected. |
| "Seeing `` definitely means the decoder added it." | It could also be a valid character present in the original source. | Keep raw bytes / validate when evidence is needed. |
| "REPLACE lets you recover bad bytes via `getBytes`." | Original bytes were overwritten by another character. | Store raw bytes if exact round-trip is needed. |
| "IGNORE causes negligible data loss." | Invalid bytes vanish without a trace. | Use only if the contract permits dropping data. |
| "If the first line reads cleanly, the whole file is valid." | Errors can sit at the end; short-circuiting skips reading the rest. | Decode the full input to validate. |
| "Error-free UTF-8 means the text content is guaranteed right." | Source charset may differ while bytes remain valid. | Confirm encoding from protocol/metadata. |
| "Splitting a file into chunks and calling `new String` per chunk is safe." | Can slice right through a multi-byte character. | Use a stateful decoder/Reader. |
| "Every `IOException` is a charset error." | I/O also fails due to files, permissions, and devices. | Classify exceptions and context properly. |
| "All APIs mentioned here started in Java 10." | `ByteArrayOutputStream.toString(Charset)` is Java 10; `Files.readString` is Java 11; many others predated 10. | Keep version history straight while using modern APIs. |

## 20. Test Exercises and Answers

### Exercise 1 — String Constructor

Given:

~~~java
byte[] bad = {(byte) 0xC3, (byte) 0x28};
var s = new String(bad, StandardCharsets.UTF_8);
~~~

Will `s` be created successfully, and what is inside it?

**Answer:** Yes. `String(byte[], Charset)` uses REPLACE; in this UTF-8 example, the result contains `U+FFFD` and the `(` character (`U+0028`).

### Exercise 2 — Java 10 ByteArrayOutputStream

Write bytes `C3 28` to a `ByteArrayOutputStream` and call `toString(StandardCharsets.UTF_8)`. Does it throw `MalformedInputException`?

**Answer:** No. Java 10's `toString(Charset)` overload **replaces the invalid sequence** without throwing a decode exception. For strictness, extract bytes via `toByteArray()` and use a `REPORT` `CharsetDecoder`.

### Exercise 3 — Two Similar-Looking Calls

~~~java
var a = StandardCharsets.UTF_8.decode(ByteBuffer.wrap(bad));
var b = StandardCharsets.UTF_8.newDecoder().decode(ByteBuffer.wrap(bad));
~~~

What is the difference?

**Answer:** `a` uses `Charset`'s convenience method with REPLACE, whereas `b` uses a decoder defaulting to REPORT and thus throws `MalformedInputException` in this example. Calling `b` also requires handling/declaring a checked exception.

### Exercise 4 — Files.readString

A file contains bytes `C3 28`; what happens when calling `Files.readString(path, UTF_8)`?

**Answer:** The API reports `IOException` due to invalid bytes. On JDK 24 in this example, that is `MalformedInputException`. You do not silently receive a String containing `U+FFFD` as with `new String(Files.readAllBytes(path), UTF_8)`.

### Exercise 5 — Line Stream

Why can `Files.lines(path, UTF_8)` return a Stream successfully yet `stream.toList()` throws `UncheckedIOException`?

**Answer:** Data is read lazily. The error occurs **after** the API creates the Stream, during the terminal operation, so IOException is wrapped inside `UncheckedIOException`. Still ensure the Stream is closed properly with try-with-resources.

### Exercise 6 — InputStreamReader

~~~java
new InputStreamReader(in, StandardCharsets.UTF_8);
new InputStreamReader(in, StandardCharsets.UTF_8.newDecoder());
~~~

How do the two constructors differ?

**Answer:** The first accepts a `Charset` and applies its replacement error policy; the second accepts a `CharsetDecoder` and uses that decoder's actions, which default to REPORT when newly created. On malformed input, the second can throw `MalformedInputException` during reads.

### Exercise 7 — Bad Data After the First Line

A file has a valid line 1 and corrupt UTF-8 on line 1000. If `Files.lines(path).findFirst()` succeeds and returns line 1, can you conclude the whole file is valid?

**Answer:** No. The terminal operation can stop before reaching the error. To validate an entire file, decode all of it through a strict path.

### Exercise 8 — REPLACE or IGNORE?

A record entering a payment system contains malformed UTF-8 bytes. Should `IGNORE` be used to "force importing it"?

**Answer:** Never when data integrity is mandatory. IGNORE drops bad bytes and can alter critical content silently. Use REPORT, reject the input, or route it to a controlled remediation workflow.

### Exercise 9 — Mojibake

A file was saved in another encoding, yet `Files.readString(path, UTF_8)` succeeds and accented letters display wrongly. Why?

**Answer:** The bytes can still be structurally valid UTF-8 even though UTF-8 is not the original encoding. A strict decoder only validates structure against the selected charset; it cannot identify the source's true encoding on its own. Metadata/data contracts are needed.

### Exercise 10 — Chunk Boundary

A three-byte UTF-8 character is split with two bytes in chunk 1 and one byte in chunk 2. Should you run `new String(chunk, UTF_8)` on each chunk?

**Answer:** No. Each chunk alone looks like an invalid sequence and may undergo false replacement. Use a single `InputStreamReader` or `CharsetDecoder` properly across chunks.

### Exercise 11 — Reverse Encoding Direction

A Unicode string has a character unrepresentable in the destination charset. Do `String.getBytes(charset)` and a default `CharsetEncoder` share the same policy?

**Answer:** No. `String.getBytes(Charset)` replaces unencodable characters, while a newly created `CharsetEncoder` defaults to REPORT. This is the **characters → bytes** problem, separate from decoding malformed bytes.

### Exercise 12 — Preserving Original Bytes

You receive a payload requiring checksum verification over the exact original bytes. Should you use `Files.readAllBytes` or `Files.readString` followed by `getBytes`?

**Answer:** Use **raw bytes** (`Files.readAllBytes` or an InputStream), without decoding and re-encoding. Text conversion can alter bytes on bad data or wrong charsets, breaking checksums/signatures.

## 21. Practical Application Checklist

- [ ] I know whether data is text or binary; I never force binary data into a String.
- [ ] I identify the charset from the contract, preferring `StandardCharsets.UTF_8` when source standards specify UTF-8.
- [ ] I understand "invalid bytes" is always evaluated **relative to a specific charset**.
- [ ] I distinguish malformed from unmappable, and decode from encode.
- [ ] I choose **REPORT** for data that must be valid, or deliberately accept **REPLACE** for display.
- [ ] I never use `IGNORE` when data integrity matters.
- [ ] I know `String(byte[],Charset)` and `ByteArrayOutputStream.toString(Charset)` use REPLACE.
- [ ] I remember `ByteArrayOutputStream.toString(Charset)` is a Java 10 overload still used today.
- [ ] I distinguish `Charset.decode` (REPLACE) from a new `CharsetDecoder.decode` (REPORT).
- [ ] I distinguish `InputStreamReader(InputStream,Charset)` from `InputStreamReader(InputStream,CharsetDecoder)`.
- [ ] I know `Files.readString`/`readAllLines`/`newBufferedReader` report decoding errors.
- [ ] I know `Files.lines` can hit errors during terminal operations and throw `UncheckedIOException`.
- [ ] I never mistake `Files.readAllBytes` for an encoding validator.
- [ ] I never treat successfully reading the start of a file as validating the whole file.
- [ ] I read chunks through a stateful decoder, never splitting independently across multi-byte characters.
- [ ] I retain original bytes when needed for debugging, hashes, signatures, audits, or exact round-trips.
- [ ] I do not rely on a specific terminal's message text or glyph display of replacement characters.
- [ ] I distinguish charset errors from other I/O errors and handle them at the proper business boundary.

## 22. Official Documentation Still Supported

- [Java SE 25 — `ByteArrayOutputStream`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/ByteArrayOutputStream.html): `toString(Charset)` **Since 10**, and its policy of always replacing malformed/unmappable sequences.
- [Java SE 25 — `String`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html): `String(byte[], Charset)` constructor using REPLACE, `getBytes(Charset)`, and other overloads.
- [Java SE 26 — `Charset.decode(ByteBuffer)`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/Charset.html#decode(java.nio.ByteBuffer)): convenience decode using REPLACE.
- [Java SE 25 — `CharsetDecoder`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/CharsetDecoder.html): defaults to REPORT, `onMalformedInput`, `onUnmappableCharacter`, `replaceWith`, and stateful decoding.
- [Java SE 25 — `CodingErrorAction`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/CodingErrorAction.html): `REPORT`, `REPLACE`, `IGNORE`.
- [Java SE 25 — `InputStreamReader`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/InputStreamReader.html): bridge from byte stream to char stream, constructors taking `Charset` and `CharsetDecoder`.
- [Java SE 25 — `Files`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html): `readString`, `readAllLines`, `newBufferedReader`, `lines`, `readAllBytes`, decode exceptions, and laziness of line Streams.
- [Java SE 25 — `MalformedInputException`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/MalformedInputException.html) and [`UnmappableCharacterException`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/UnmappableCharacterException.html): character coding error classification.
- [Java SE 25 — `CharsetEncoder`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/CharsetEncoder.html): encoding policy in the character-to-byte direction.
- [Java SE 25 — `UncheckedIOException`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/UncheckedIOException.html): wrapper for I/O exceptions thrown from Stream-based APIs.

**Conclusion:** There is no single "bad-byte" policy applied across all Java APIs. In **Java 10's `ByteArrayOutputStream.toString(Charset)`**, malformed/unmappable data is **replaced**; in **REPORT-configured `CharsetDecoder`** and strict text-reading **`Files`** APIs, errors are **reported**; and raw byte APIs **perform no decoding**. Pick APIs based on **data integrity** requirements, when errors must be caught, and whether information loss is acceptable.
