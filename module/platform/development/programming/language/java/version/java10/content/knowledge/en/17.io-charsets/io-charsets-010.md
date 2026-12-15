# Distinguishing the `Charset` Parameter from a `String` Encoding Name in Java I/O

*Parent topic: Charsets in I/O (Java 10). This lesson explains the exact role of a `java.nio.charset.Charset` object versus a `String` encoding name when working with `Reader`, `Writer`, `Files`, and `String` ↔ byte conversions. Only APIs and principles still used in modern Java are covered; complete programs run on JDK 17 and above.*

## 1. Core Mental Model: An Encoding Name Is Not a Charset Object

When reading or writing **text as bytes**, Java needs to know the character encoding (charset) to convert:

```text
bytes -- CharsetDecoder --> Java char units
Java char units -- CharsetEncoder --> bytes
```

There are two common ways to **specify** a charset to an API:

1. **A `Charset` object**, such as `StandardCharsets.UTF_8` or the result of `Charset.forName("UTF-8")`. This is an object representing an encoding supported by the JVM, passed directly to APIs taking a `Charset` parameter.
2. **An encoding name as a `String`**, such as `"UTF-8"` or `"ISO-8859-1"`. This is merely text naming an encoding. Some Java constructors/methods accept that name and look up the corresponding charset internally; other APIs **only accept `Charset`**.

Side by side:

```java
// Both request UTF-8 decoding, yet differ in parameter type:
var reader1 = new java.io.InputStreamReader(
        input, java.nio.charset.StandardCharsets.UTF_8); // Charset

var reader2 = new java.io.InputStreamReader(
        input, "UTF-8");                                  // String charsetName
```

This is an **illustrative snippet** with an existing `input` `InputStream`. Never create both Readers on the same active input stream and interleave reads: buffering and stream position will corrupt reads. Each call above demonstrates **an independent option**.

The main difference lies in **parameter type, name-resolution step, and exception types to handle**, not that the two `"UTF-8"` forms use "different character tables". When both resolve to UTF-8, decoding follows the exact same encoding.

**Recommendation:** For charsets hardcoded in source, prefer `StandardCharsets.UTF_8` or the appropriate `StandardCharsets` constant. For names coming from configuration, resolve the name into a `Charset` via `Charset.forName(...)` at a clear boundary, handle configuration errors, and pass the `Charset` object to I/O APIs.

## 2. Learning Objectives

After this lesson, you will be able to:

1. Distinguish a `Charset` object from a `String` containing an encoding name, avoiding type mismatches when assigning or passing arguments.
2. Know which I/O APIs accept `Charset`, which still support `String`-name overloads, and when no `String` overload exists.
3. Use `StandardCharsets` for fixed charsets and `Charset.forName` when the charset name is dynamically supplied.
4. Understand **canonical** names, **aliases**, case-insensitivity, and how to check charset support.
5. Distinguish `UnsupportedEncodingException` (checked on certain `String` overloads) from `UnsupportedCharsetException` and `IllegalCharsetNameException` (unchecked when resolving `Charset`).
6. Write proper UTF-8 read/write code at both byte ↔ character boundaries, handling files via `Files.newBufferedReader`/`newBufferedWriter`.
7. Identify wrong-charset selection causing mojibake, invalid byte data errors, and the limits of charset-name validation.
8. Avoid inferring byte counts from `String.length()` or `Reader.transferTo`; test with accented text and emojis.
9. Avoid relying on the environment's default charset when a protocol/format specifies the encoding explicitly.

## 3. Related Types and Values

| Expression | Java Type | Role |
| --- | --- | --- |
| `"UTF-8"` | `String` | Encoding name, not a charset object yet |
| `StandardCharsets.UTF_8` | `Charset` | Standard UTF-8 object provided by Java SE |
| `Charset.forName("UTF-8")` | `Charset` | Resolves a supplied name into a Charset object |
| `Charset.defaultCharset()` | `Charset` | JVM's default charset for APIs using the default |
| `charset.name()` | `String` | Canonical name of the Charset object |
| `charset.aliases()` | `Set<String>` | Alternative names supported by the implementation |
| `Charset.isSupported(name)` | `boolean` | Checks whether a valid name has a supported charset |
| `String.getBytes(charset)` | `byte[]` | Encodes string content into bytes |
| `new String(bytes, charset)` | `String` | Decodes bytes into a string |

`Charset` belongs to `java.nio.charset`. `StandardCharsets` is a class containing predefined `Charset` objects; it is **not** a list of `String` names. Example:

```java
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;

Charset chosen = StandardCharsets.UTF_8;      // Valid
String name = chosen.name();                 // "UTF-8"
Charset dynamic = Charset.forName(name);     // Valid

// Charset invalid = "UTF-8";               // Does not compile
// String invalidName = StandardCharsets.UTF_8; // Does not compile
```

These are illustrative declarations inside a suitable class/method scope; no standalone program is needed just to see the types. **`Charset` is an object representing an encoding**, whereas `String` is a name string that must be resolved to the corresponding encoding where an API expects it.

### 3.1. A Charset Object Does Not Encode/Decode Upon Creation

`Charset.forName("UTF-8")` merely looks up a supported encoding object. It **does not** read files, decode bytes, or fix corrupted strings. Byte ↔ character conversion occurs when you invoke an encode/decode API, for example:

```java
var charset = java.nio.charset.Charset.forName("UTF-8");
var bytes = "Java".getBytes(charset);
var decoded = new String(bytes, charset);
```

A valid `charset` **never implies** that source byte data was actually encoded in UTF-8. Input and destination must have their own format contracts.

## 4. Standard Encodings: `StandardCharsets`

Java SE guarantees support for several common encodings; the `StandardCharsets` class provides constant objects:

| Constant | Encoding | Notes |
| --- | --- | --- |
| `StandardCharsets.UTF_8` | UTF-8 | Standard choice for modern text |
| `StandardCharsets.US_ASCII` | US-ASCII | Suitable for strictly ASCII data |
| `StandardCharsets.ISO_8859_1` | ISO-8859-1 | Only when required by source/target contract |
| `StandardCharsets.UTF_16` | UTF-16 | Has specific byte-order/BOM rules |
| `StandardCharsets.UTF_16LE` | UTF-16 little-endian | Contract differs from general UTF-16 |
| `StandardCharsets.UTF_16BE` | UTF-16 big-endian | Contract differs from general UTF-16 |

Recommended example:

```java
var bytes = text.getBytes(
        java.nio.charset.StandardCharsets.UTF_8);
var restored = new String(
        bytes, java.nio.charset.StandardCharsets.UTF_8);
```

This snippet assumes an existing `text` variable. `StandardCharsets.UTF_8` avoids runtime name parsing and frees callers from guarding against "UTF-8 not supported by JVM", since UTF-8 is a mandatory standard charset in Java SE.

**Do not choose UTF-8 merely because it is convenient if the source format mandates another encoding.** For a genuine ISO-8859-1 file, decode as ISO-8859-1; once you have proper Java characters, you can choose UTF-8 on the write side to transcode.

## 5. `Charset.forName(...)` When the Name Comes from Configuration

An application may receive an encoding name from a config file, command-line argument, or protocol metadata. Initially that name is a `String`:

```java
String charsetName = "UTF-8";            // Name, not yet resolved
java.nio.charset.Charset charset =
        java.nio.charset.Charset.forName(charsetName);
```

This approach helps because:

- You resolve the name **once** at the configuration boundary instead of passing raw strings across many layers.
- Data-processing classes use a clear `Charset` type and do not manage encoding names themselves.
- You have a single place to report errors if the name is malformed or unsupported by the JVM.
- Once resolved, the same `Charset` object can be passed to Readers, Writers, and String ↔ byte conversion APIs.

Modern helper example:

```java
// Illustrative snippet inside a class:
static java.nio.charset.Charset resolveCharset(String requestedName) {
    java.util.Objects.requireNonNull(
            requestedName, "requestedName");

    try {
        return java.nio.charset.Charset.forName(requestedName);
    } catch (java.nio.charset.IllegalCharsetNameException |
             java.nio.charset.UnsupportedCharsetException ex) {
        throw new IllegalArgumentException(
                "Invalid or unsupported charset configuration", ex);
    }
}
```

`resolveCharset` does not open any Reader/Writer itself. It merely converts a name to a `Charset` or reports a clear error at the config layer. When accepting user/remote input, consider an **allowlist** of charsets the system genuinely supports; just because the JVM supports an encoding does not mean your protocol or format permits all charsets.

### 5.1. Canonical Names, Aliases, and Case Sensitivity

Java accepts charset names in either canonical or alias form. Name lookup is **case-insensitive**:

```java
var charset = java.nio.charset.Charset.forName("uTf-8");
System.out.println(charset.name()); // UTF-8
```

`"uTf-8"` and `"UTF-8"` resolve to the same standard charset. `charset.name()` returns the canonical name; `charset.aliases()` returns supported aliases. Aliases can depend on the implementation/charset provider; **do not build application contracts around unguaranteed aliases**.

To check whether two charset values mean the same encoding, use `charset.equals(StandardCharsets.UTF_8)` instead of `==` or comparing input strings for matching casing. Nor should you assume `"utf-8".equals("UTF-8")` ignores case: those are plain `String` comparisons.

### 5.2. `Charset.isSupported` Does Not Decode Data

```java
var ok = java.nio.charset.Charset.isSupported("UTF-8");
```

`ok` is `true` in Java SE. However:

- `isSupported(name)` indicates whether the JVM supports a charset under that name.
- It **does not** guarantee existing bytes were encoded in that charset or are uncorrupted.
- For **syntactically invalid names**, `isSupported` can throw `IllegalCharsetNameException` instead of returning `false`. Do not replace full validation with `if (!Charset.isSupported(name))` while ignoring exceptions.
- If you intend to use the charset immediately, calling `Charset.forName(name)` directly in one error-handled place is clearer than checking first and looking up again.

### 5.3. Do Not Silently Fall Back on Invalid Names

If configuration states data is `"ISO-8859-1"` yet the name is unsupported or misspelled, silently falling back to UTF-8 can corrupt data. Decide per contract: fail configuration, reject input, or apply a fallback **only if the format explicitly specifies one**. Handling "non-existent name" is distinct from encountering invalid bytes during decoding.

## 6. Two Overload Groups and Exceptions: Key Differences

Some APIs offer both ways to specify a charset:

```java
// Constructor/method signatures for API reference only:
InputStreamReader(InputStream in, String charsetName)
        throws UnsupportedEncodingException;

InputStreamReader(InputStream in, Charset charset);

OutputStreamWriter(OutputStream out, String charsetName)
        throws UnsupportedEncodingException;

OutputStreamWriter(OutputStream out, Charset charset);
```

**Overloads taking `String charsetName` remain supported APIs in modern Java**, not removed syntax. However, once you know the charset or have resolved it, overloads taking a `Charset` object give type safety and usually simpler checked-exception handling.

| Call | When Name/Encoding Is Valid | When Charset Does Not Exist | Exception to Note |
| --- | --- | --- | --- |
| `new InputStreamReader(in, "UTF-8")` | Creates Reader | Can fail right during construction | `UnsupportedEncodingException` (checked) |
| `new InputStreamReader(in, StandardCharsets.UTF_8)` | Creates Reader | UTF-8 is always supported in Java SE | No `UnsupportedEncodingException` from name lookup |
| `new OutputStreamWriter(out, "UTF-8")` | Creates Writer | Name unsupported | `UnsupportedEncodingException` (checked) |
| `new OutputStreamWriter(out, charset)` | Creates Writer | `charset` already resolved | No `UnsupportedEncodingException` from name lookup |
| `Charset.forName(name)` | Returns `Charset` object | Valid name syntax, yet unsupported | `UnsupportedCharsetException` (unchecked) |
| `Charset.forName(illegalName)` | Does not create Charset | Invalid name syntax | `IllegalCharsetNameException` (unchecked) |

**Note:** using a `Charset` parameter does not guarantee all subsequent I/O operations succeed. During actual reading/writing, `IOException`, malformed/unmappable data errors, or close failures can still happen. The distinction emphasized here is **name resolution and exceptions arising from encoding selection**.

### 6.1. Checked vs. Unchecked Is an API Difference

`UnsupportedEncodingException` extends `IOException` and is a checked exception: code must declare or catch it when calling `String` overloads that require it.

`UnsupportedCharsetException` and `IllegalCharsetNameException` are unchecked exceptions related to `Charset` lookup. With `Charset.forName`, code can handle them at **the configuration boundary**, leaving all I/O-handling classes to accept a valid `Charset`.

Do not say "using Charset eliminates all exceptions"—that is false. We simply relocate encoding-name error handling to an intentional boundary rather than letting each Reader/Writer resolve string names itself.

## 7. Java 17+ Program: Same Charset, Two API Forms

Create file **`CharsetVsNameDemo.java`**:

```java
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;

public class CharsetVsNameDemo {
    public static void main(String[] args) throws Exception {
        // "Café 🌱" via Unicode escapes so the source file can remain ASCII.
        var text = "Caf\u00e9 \uD83C\uDF31";

        Charset expected = StandardCharsets.UTF_8;
        Charset fromName = Charset.forName("uTf-8");
        var bytes = text.getBytes(expected);

        System.out.println("canonical=" + fromName.name());
        System.out.println("sameCharset=" + expected.equals(fromName));
        System.out.println("supported="
                + Charset.isSupported("UTF-8"));
        System.out.println("sameText="
                + text.equals(new String(bytes, "UTF-8")));
        System.out.println("bytes=" + bytes.length);
        System.out.println("chars=" + text.length());
        System.out.println("codePoints="
                + text.codePointCount(0, text.length()));
    }
}
```

Run:

```bash
javac --release 17 CharsetVsNameDemo.java
java CharsetVsNameDemo
```

Exact stdout:

```text
canonical=UTF-8
sameCharset=true
supported=true
sameText=true
bytes=10
chars=7
codePoints=6
```

Explanation:

- `fromName` is a `Charset` object resolved from `String "uTf-8"`; its canonical name is `UTF-8`.
- `StandardCharsets.UTF_8` and the result of `Charset.forName(...)` represent the same encoding.
- `new String(bytes, "UTF-8")` selects the overload taking a **`String` name**, working because the name is valid and supported.
- In Java, the string `Café 🌱` has **7 UTF-16 `char` units** and **6 Unicode code points**; its UTF-8 form uses **10 bytes**.
- `main` has `throws Exception` because the example calls `new String(byte[], String charsetName)`, which has checked `UnsupportedEncodingException` in its signature. In applications, you can use `new String(bytes, StandardCharsets.UTF_8)` to avoid the checked exception of **the String-name overload**.

Do not rely on the console printing the emoji glyph itself to verify: the program compares Strings and prints ASCII numbers, staying independent of terminal fonts/encodings.

## 8. Java 17+ Program: Errors When Encoding Name Is Invalid

Create **`CharsetFailureDemo.java`**:

```java
import java.io.ByteArrayInputStream;
import java.io.InputStreamReader;
import java.io.UnsupportedEncodingException;
import java.nio.charset.Charset;
import java.nio.charset.IllegalCharsetNameException;
import java.nio.charset.UnsupportedCharsetException;

public class CharsetFailureDemo {
    public static void main(String[] args) throws Exception {
        var emptyBytes = new byte[0];

        try {
            new InputStreamReader(
                    new ByteArrayInputStream(emptyBytes),
                    "X-UNKNOWN-CHARSET");
        } catch (UnsupportedEncodingException ex) {
            System.out.println("string-overload="
                    + ex.getClass().getSimpleName());
        }

        try {
            Charset.forName("X-UNKNOWN-CHARSET");
        } catch (UnsupportedCharsetException ex) {
            System.out.println("object-lookup="
                    + ex.getClass().getSimpleName());
        }

        try {
            Charset.forName("BAD NAME!");
        } catch (IllegalCharsetNameException ex) {
            System.out.println("illegal-name="
                    + ex.getClass().getSimpleName());
        }
    }
}
```

Run:

```bash
javac --release 17 CharsetFailureDemo.java
java CharsetFailureDemo
```

Stdout:

```text
string-overload=UnsupportedEncodingException
object-lookup=UnsupportedCharsetException
illegal-name=IllegalCharsetNameException
```

Analysis:

1. `"X-UNKNOWN-CHARSET"` is syntactically valid as a name yet unsupported in the demo environment. `InputStreamReader`'s `String` constructor throws `UnsupportedEncodingException`.
2. For that same name, `Charset.forName` throws `UnsupportedCharsetException`.
3. `"BAD NAME!"` has a space and `!`, which are illegal in Charset name syntax; `Charset.forName` throws `IllegalCharsetNameException`.
4. The last two branches are unchecked exceptions; the first is checked. Do not lump them into the same exception type or catch every `Exception` and label it "wrong encoding".

The program demonstrates two **name-resolution modes**, without attempting to decode any byte data since input is an empty array. To test whether an encoding actually works for data, real read/write and byte/text tests are needed.

## 9. Choose `Charset` When Opening Reader/Writer, Not at `transferTo`

With byte streams:

```java
var charset = java.nio.charset.StandardCharsets.UTF_8;

try (var reader = new java.io.InputStreamReader(
             inputStream, charset);
     var writer = new java.io.OutputStreamWriter(
             outputStream, charset)) {
    long units = reader.transferTo(writer);
}
```

This is an **illustrative snippet inside a method** with existing `inputStream`, `outputStream`. `Reader.transferTo(Writer)` (Java 10+) only transfers Java character units; it **has no charset parameter**. Charsets are already configured on the two bridge classes: `InputStreamReader` reads bytes → chars and `OutputStreamWriter` writes chars → bytes.

Compare:

```java
// String encoding name, requiring caller to handle UnsupportedEncodingException:
new java.io.InputStreamReader(inputStream, "UTF-8");

// Charset object, requiring no name resolution in the constructor:
new java.io.InputStreamReader(
        inputStream, java.nio.charset.StandardCharsets.UTF_8);
```

The difference is not that `Reader.transferTo` with a String parameter copies bytes while Charset copies characters. **Both create a Reader operating on characters after decoding**. Given the same encoding, decoded character contents match per the charset contract.

### 9.1. Complete Example: byte ↔ char ↔ byte

Create **`StreamCharsetDemo.java`**:

```java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

public class StreamCharsetDemo {
    public static void main(String[] args) throws Exception {
        var text = "Caf\u00e9 \uD83C\uDF31";
        var source = text.getBytes(StandardCharsets.UTF_8);
        var output = new ByteArrayOutputStream();

        long charUnits;
        try (var reader = new InputStreamReader(
                     new ByteArrayInputStream(source),
                     StandardCharsets.UTF_8);
             var writer = new OutputStreamWriter(
                     output,
                     Charset.forName("UTF-8"))) {
            charUnits = reader.transferTo(writer);
        }

        System.out.println("charUnits=" + charUnits);
        System.out.println("outputBytes=" + output.size());
        System.out.println("equalText=" + text.equals(
                new String(output.toByteArray(),
                        StandardCharsets.UTF_8)));
        System.out.println("equalBytes="
                + Arrays.equals(source, output.toByteArray()));
    }
}
```

Run:

```bash
javac --release 17 StreamCharsetDemo.java
java StreamCharsetDemo
```

Stdout:

```text
charUnits=7
outputBytes=10
equalText=true
equalBytes=true
```

In this example, reader uses `StandardCharsets.UTF_8` while writer uses `Charset.forName("UTF-8")`. Both produce `Charset` objects describing UTF-8, so text content is preserved.

Why read `output.toByteArray()` **after** the try block: Writer has buffers/encoders; closing/flushing Writer ensures output bytes are finalized. `transferTo` does not close Reader/Writer itself.

**The returned character count is `7`, while UTF-8 byte count is `10`**; a charset does not map every character to one byte. For characters outside the BMP, one Unicode code point can be represented by two UTF-16 `char` units.

## 10. `Files.newBufferedReader`/`newBufferedWriter` Accept `Charset`, Not String Names

This is a very common compile error when switching from `InputStreamReader` constructors to NIO. Key overloads:

```java
// API reference signatures, not a standalone program:
Files.newBufferedReader(Path path, Charset cs);
Files.newBufferedWriter(Path path, Charset cs, OpenOption... options);
```

**There is no equivalent `Files.newBufferedReader(Path, String charsetName)`** or `Files.newBufferedWriter(Path, String charsetName)` overload. Therefore:

```java
// Assuming path is a Path:
// Files.newBufferedReader(path, "UTF-8"); // Compile error
Files.newBufferedReader(path, java.nio.charset.StandardCharsets.UTF_8);

// With String configuration:
var cs = java.nio.charset.Charset.forName("UTF-8");
Files.newBufferedReader(path, cs); // Correct
```

These lines are examples inside a method handling `IOException` and closing the Reader. In real code, put the Reader in `try-with-resources` rather than creating and discarding it as in the snippet.

**Key fact:** `Files.newBufferedReader(path)` and `Files.newBufferedWriter(path)` without a `Charset` parameter already use **UTF-8 per the Files API's own contract**. Thus, a Java 17 program calling those overloads already uses UTF-8; do not claim they always follow the platform default charset.

### 10.1. Complete File Program

Create **`FileCharsetDemo.java`**:

```java
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;

public class FileCharsetDemo {
    public static void main(String[] args) throws Exception {
        var dir = Files.createTempDirectory("charset-name-demo-");
        var source = dir.resolve("source.txt");
        var target = dir.resolve("target.txt");

        var text = "Caf\u00e9 \uD83C\uDF31";
        Charset charset = Charset.forName("UTF-8");

        try {
            Files.writeString(source, text, charset);

            long chars;
            try (var reader = Files.newBufferedReader(source, charset);
                 var writer = Files.newBufferedWriter(target, charset)) {
                chars = reader.transferTo(writer);
            }

            System.out.println("fileChars=" + chars);
            System.out.println("fileEqual=" + text.equals(
                    Files.readString(target, StandardCharsets.UTF_8)));
        } finally {
            Files.deleteIfExists(target);
            Files.deleteIfExists(source);
            Files.deleteIfExists(dir);
        }
    }
}
```

Run:

```bash
javac --release 17 FileCharsetDemo.java
java FileCharsetDemo
```

Stdout:

```text
fileChars=7
fileEqual=true
```

The example creates a temporary directory/files, copies UTF-8 text via Reader/Writer, and deletes them afterwards. `Files.writeString`, `newBufferedReader`, `newBufferedWriter`, and `readString` all accept a `Charset` object.

With real files, explicitly decide whether creation, overwriting, or appending is allowed. `Files.newBufferedWriter` has `OpenOption` arguments to control write behavior; that is **distinct** from choosing an encoding. A valid charset name does not mean your file-overwrite policy is right.

## 11. `String.getBytes` and `new String(byte[], ...)`: Also Have Two Overloads

Both ways of passing charset let you convert bytes ↔ characters in memory:

```java
// Illustrative snippet:
var text = "Caf\u00e9";

// Charset object: no checked UnsupportedEncodingException for name lookup.
var bytes = text.getBytes(
        java.nio.charset.StandardCharsets.UTF_8);
var decoded = new String(
        bytes, java.nio.charset.StandardCharsets.UTF_8);

// String charset name: separate overload, signature has checked exception.
var bytes2 = text.getBytes("UTF-8");
var decoded2 = new String(bytes2, "UTF-8");
```

The last two lines must be inside a method declaring `throws UnsupportedEncodingException` or an appropriate catch block. Do not confuse `String.getBytes(Charset)` with `String.getBytes(String charsetName)` just because both look like `"UTF-8"`.

**It is not true that passing a charset name as a String encodes the content wrongly.** When the name is supported and matches the contract, results can be completely accurate. The differences lie primarily in **parameter type, name-lookup step, and error-reporting behavior**.

### 11.1. `Charset` Is Not a `String` Holding UTF-8 Bytes

Distinguish three very different objects:

```java
var charsetName = "UTF-8";                         // String
var charset = java.nio.charset.StandardCharsets.UTF_8; // Charset
var encodedData = "Hello".getBytes(charset);        // byte[]
```

`charsetName` does not contain the encoded text; it is only a label. `charset` is not the encoded bytes; it is the encoding logic/definition. `encodedData` holds the actual bytes of `"Hello"` under the selected charset.

This mental slip easily happens when a variable named `encoding` is used ambiguously for names, objects, and byte arrays. Naming variables `charsetName`, `charset`, and `utf8Bytes` according to their roles keeps code clear.

## 12. Wrong Charset Choice: Syntactically Valid Names Can Still Yield Wrong Characters

`Charset.forName("ISO-8859-1")` is a **valid** call and returns a supported Charset. Yet if the source bytes are UTF-8, decoding with ISO-8859-1 produces **mojibake**—garbled characters without necessarily throwing an exception.

Create **`WrongCharsetDemo.java`**:

```java
import java.nio.charset.StandardCharsets;

public class WrongCharsetDemo {
    public static void main(String[] args) {
        var text = "Caf\u00e9";
        var bytes = text.getBytes(StandardCharsets.UTF_8);

        var correct = new String(bytes, StandardCharsets.UTF_8);
        var wrong = new String(bytes, StandardCharsets.ISO_8859_1);

        System.out.println("correct=" + correct.equals(text));
        System.out.println("wrong=" + wrong.equals(text));
        System.out.println("name=" + StandardCharsets.UTF_8.name());
    }
}
```

Run:

```bash
javac --release 17 WrongCharsetDemo.java
java WrongCharsetDemo
```

Stdout:

```text
correct=true
wrong=false
name=UTF-8
```

Here both `Charset` objects exist and have valid names. The difference arises because **the original bytes were encoded in UTF-8**; reading them as ISO-8859-1 does not restore the original String. Hence:

- **A valid name** does not prove the encoding **matches the data**.
- `Charset.isSupported(name) == true` does not mean source bytes are uncorrupted.
- Switching the writer to UTF-8 after already mis-decoding does not repair wrong characters.
- To test encoding, use accented text, emojis, or non-ASCII characters rather than only `"ABC"`.
- When preserving exact bytes (images, ZIPs, binary files), use byte-oriented APIs like `Files.copy` or `InputStream.transferTo(OutputStream)`, without wrapping in Reader/Writer to decode arbitrarily.

## 13. Charset and Encoding Names Differ from Character-Error Policies

Even when the right charset is selected, input may still contain **malformed bytes** for that charset, or output may contain characters **unrepresentable** in the target charset. Those are data/codec errors, **distinct** from "charset name does not exist".

Distinguish three layers:

| Layer | Error Example | Handling |
| --- | --- | --- |
| Encoding name syntax | `"BAD NAME!"` | `IllegalCharsetNameException` when calling `Charset.forName` |
| Valid name syntax, unsupported | `"X-UNKNOWN-CHARSET"` | `UnsupportedCharsetException` or `UnsupportedEncodingException` depending on API |
| Actual data mismatch | Malformed UTF-8 bytes, characters unrepresentable in ISO-8859-1 | `CharsetDecoder`/`CharsetEncoder` with `CodingErrorAction` per contract |

If the application needs to **report errors instead of replacing characters**, use `CharsetDecoder` or `CharsetEncoder` with `CodingErrorAction.REPORT` at the byte ↔ char conversion boundary:

```java
// Illustrative snippet:
var decoder = java.nio.charset.StandardCharsets.UTF_8
        .newDecoder()
        .onMalformedInput(
                java.nio.charset.CodingErrorAction.REPORT);

var reader = new java.io.InputStreamReader(inputStream, decoder);
```

`inputStream` is an existing variable and the Reader must be closed per resource ownership. Certain codec constructors replace erroneous sequences with replacement characters by default, depending on the API/configuration. **Do not treat String name resolution or a `Charset` object as guaranteeing all input data is valid.**

Likewise, an ISO-8859-1 encoder with `onUnmappableCharacter(CodingErrorAction.REPORT)` rejects emojis that have no representation in the target charset. For lossless transcoding, identify both source and target charsets, control malformed/unmappable input, and validate output data.

## 14. Default UTF-8 in Modern Java: Do Not Guess

A common source of confusion is "omitting the charset":

```java
// Both omit charset, yet have different contracts at the API layer:
new java.io.InputStreamReader(inputStream);

java.nio.file.Files.newBufferedReader(path);
```

- `InputStreamReader(InputStream)` uses the runtime's **default charset**. On **JDK 17 and earlier**, the default charset can depend on OS/locale; **since JDK 18**, JEP 400 establishes UTF-8 as the default charset for affected Java SE APIs (with documented compatibility options and exceptions).
- `Files.newBufferedReader(Path)` has its own contract: **UTF-8**. That was already true on JDK 17, independent of the JVM's runtime default charset.
- The `var` keyword does not choose a charset. It only infers the variable's type, such as `InputStreamReader`, `BufferedReader`, or `Charset`.
- If your file or protocol specifies an encoding, **choose it explicitly** rather than relying unnecessarily on defaults.

`Charset.defaultCharset()` returns a `Charset` object for the JVM default. It is useful when an application **genuinely intends to follow the JVM default per policy**, not when a format specifies UTF-8 or another concrete charset. In programs needing cross-environment consistency, stating the charset explicitly at I/O boundaries remains easiest to verify.

One note on the console: how a terminal renders Unicode also depends on stdin/stdout encoding, fonts, and the execution environment. It **does not necessarily** reflect the charset you used to read/write files. Hence the programs in this lesson check Strings/bytes and print boolean values.

## 15. Choosing `Charset` in Application Architecture

### 15.1. Format-Fixed Charset

If all files in a system are defined as UTF-8:

```java
private static final java.nio.charset.Charset DATA_CHARSET =
        java.nio.charset.StandardCharsets.UTF_8;
```

This is an example field inside a class. When reading and writing:

```java
// Inside a method with Path source and target:
try (var reader = java.nio.file.Files.newBufferedReader(
             source, DATA_CHARSET);
     var writer = java.nio.file.Files.newBufferedWriter(
             target, DATA_CHARSET)) {
    reader.transferTo(writer);
}
```

The advantage is a clear charset contract defined in one place, with APIs receiving the same object. `DATA_CHARSET` does not hold file bytes; it is a `Charset` configuration.

### 15.2. Charset Coming from Configuration

Suppose config contains `"UTF-8"`:

```java
var configuredName = "UTF-8";          // String
var configuredCharset =
        java.nio.charset.Charset.forName(configuredName); // Charset
```

Use `configuredCharset` across I/O layers. If configuration has a typo, fail at startup or configuration load. Avoid passing raw strings through many layers and letting separate constructors resolve and throw differing exceptions.

For untrusted input, check a protocol-approved charset allowlist before calling `Charset.forName`, preventing encodings that are valid in the JVM yet disallowed for your format.

### 15.3. Differing Source and Target Charsets

Input is ISO-8859-1 and output must be UTF-8:

```java
var sourceCharset =
        java.nio.charset.StandardCharsets.ISO_8859_1;
var targetCharset =
        java.nio.charset.StandardCharsets.UTF_8;

try (var reader = new java.io.InputStreamReader(
             inputStream, sourceCharset);
     var writer = new java.io.OutputStreamWriter(
             outputStream, targetCharset)) {
    reader.transferTo(writer);
}
```

This illustrates code inside a method with two existing streams. `Reader.transferTo` transfers characters; the outer reader/writer classes govern the charsets at both ends. Output byte count may differ from input byte count even when character content is preserved—provided all characters are representable and data is valid.

Do not pick a single `Charset` just to "avoid confusion" when the real contract specifies two different encodings. Clear variable names like `sourceCharset` and `targetCharset` express transcoding intent.

## 16. Should New APIs Take `String` or `Charset` Parameters?

In new code where you can choose:

- Prefer **`Charset`** when an API provides that overload; it gives strong typing and centralizes config resolution.
- Prefer **`StandardCharsets`** for fixed standard charsets.
- Use **`Charset.forName(name)`** when the name genuinely comes from configuration or a protocol; handle invalid/unsupported names at the right boundary.
- Use **`String charsetName`** overloads when an existing codebase or specific API requires it. It remains supported, though you must handle checked `UnsupportedEncodingException` per signature.
- With `Files.newBufferedReader`/`newBufferedWriter`, **you must pass `Charset`** when specifying an encoding argument; a `String` name does not match the parameter type.
- Never write dubious type casts. `(Charset) "UTF-8"` is invalid; choose a constant or resolve the name.

**There is no rule saying "String is always wrong, Charset always means valid data".** Both can select UTF-8 properly, yet encoding choice must follow the data contract, and `Charset` objects integrate more cleanly with modern APIs.

## 17. Debugging Charset Name and Encoding Errors Layer by Layer

If accented text turns into strange characters or exceptions occur, inspect in order:

1. **Check the API signature:** is the parameter `Charset` or `String charsetName`? A compile error on `Files.newBufferedReader(path, "UTF-8")` has nothing to do with corrupted bytes.
2. **Check whether the name was resolved:** `"UTF-8"` from config is a String; `Charset.forName(...)` produces the object.
3. **Identify the exception:** `UnsupportedEncodingException` on String overloads, `UnsupportedCharsetException` on `Charset.forName` for unsupported names, `IllegalCharsetNameException` for invalid syntax.
4. **Check the source byte contract:** is the file genuinely UTF-8, ISO-8859-1, or another encoding? Do not infer from `Charset.isSupported`.
5. **Confirm which charset the Reader uses:** misreading here creates mojibake before Writer even runs.
6. **Confirm which charset the Writer uses:** the target charset must support all characters written, or have a clear error-handling policy.
7. **Check buffers and lifecycles:** Writer may need flush/close to push all bytes out. `try-with-resources` fits when the method owns the streams.
8. **Distinguish chars/bytes:** `String.length()` and `Reader.transferTo` are not file byte sizes; measure bytes from byte arrays or `Files.size`.
9. **Are BOM, newlines, or Unicode normalization involved?** Those relate to format/decoder behavior and content transformations, not merely the `Charset` name.
10. **Test with non-ASCII data:** samples with only basic letters rarely reveal charset mismatches.
11. **Check the Java environment:** JDK 17 differs from Java 18+ on default charset for no-charset APIs in some setups; `Files` has its own UTF-8 contract.
12. **Separate format errors from encoding errors:** CSV, JSON, and XML have their own syntax rules; valid UTF-8 does not mean parser-valid data.
13. **Verify output by decoding with the matching charset**, rather than trusting console display alone.
14. **Do not try random charsets and pick whichever "looks right"** when reliable specification or metadata exists.

## 18. Common Confusions

| Confusion | Reality |
| --- | --- |
| "`"UTF-8"` is of type `Charset`." | It is a `String`; use `StandardCharsets.UTF_8` or `Charset.forName("UTF-8")` to get a `Charset` |
| "`Charset.forName` decodes the file immediately." | It only resolves the encoding; decoding happens in Reader/String decoders |
| "Every API accepts charset names as String." | No; `Files.newBufferedReader(path, cs)` requires `Charset` |
| "Every API only accepts Charset." | No; `InputStreamReader`/`OutputStreamWriter` still have `String charsetName` overloads |
| "Invalid names always throw the same exception." | String overloads throw `UnsupportedEncodingException`; `Charset.forName` throws `UnsupportedCharsetException`/`IllegalCharsetNameException` |
| "Using a Charset object makes `IOException` impossible." | I/O and data errors still occur when reading/writing |
| "The name `utf-8` differs from `UTF-8`, so they are two encodings." | Charset lookup is case-insensitive |
| "Every alias is identically supported on all JVMs." | Alias support depends on rules/implementations; use canonical names for clear contracts |
| "`Charset.isSupported(name)` validates byte data." | It only checks whether the JVM supports an encoding under that name |
| "Setting Writer to UTF-8 fixes input automatically." | Mis-decoding in Reader is not repaired by Writer |
| "Parameterless `String.getBytes()` is always UTF-8 on Java 17." | Default charset on JDK 17 can depend on the environment |
| "`Files.newBufferedReader(path)` always uses default locale." | No: the no-Charset overload of Files uses UTF-8 |
| "`Reader.transferTo` has a Charset parameter." | No: the wrapping Reader/Writer select encodings |
| "`transferTo` returns byte count." | It returns the number of `char` units transferred; bytes are counted at the byte I/O layer |
| "UTF-8 takes exactly 1 byte per character." | False for non-ASCII characters; emojis can take multiple bytes |
| "No exception means the charset was right." | Choosing the wrong charset can produce wrong characters while still decoding cleanly |
| "`Charset.defaultCharset()` must be used for every file." | Only use it when the contract truly specifies the JVM default |
| "Writing `var charset = "UTF-8"` automatically makes a Charset." | `var` infers String, performing no type conversion |

## 19. Exercises with Answers

### Exercise 1 — Identify Types

```java
var a = "UTF-8";
var b = java.nio.charset.StandardCharsets.UTF_8;
var c = java.nio.charset.Charset.forName(a);
```

**Answer:** `a` has type `String`; `b` and `c` both have type `Charset`. `var` does not convert `a` into a charset object.

### Exercise 2 — Why Doesn't This Compile?

```java
// Assuming path is java.nio.file.Path:
 // Files.newBufferedReader(path, "UTF-8");
```

**Answer:** `Files.newBufferedReader`'s overload expects `Charset`, not `String`, as its second parameter. Fix with `Files.newBufferedReader(path, StandardCharsets.UTF_8)` or `Files.newBufferedReader(path, Charset.forName("UTF-8"))`, while handling `IOException` and closing the Reader.

### Exercise 3 — Unsupported vs. Illegal Name

```java
java.nio.charset.Charset.forName("X-UNKNOWN-CHARSET");
java.nio.charset.Charset.forName("BAD NAME!");
```

**Answer:** the first name is syntactically valid yet has no matching charset, yielding `UnsupportedCharsetException` in environments like the demo. The second has invalid syntax due to the space and `!`, yielding `IllegalCharsetNameException`.

### Exercise 4 — Same Charset, Different Overloads

Two approaches:

```java
new InputStreamReader(input, "UTF-8");
new InputStreamReader(input, StandardCharsets.UTF_8);
```

**Answer:** both select UTF-8 when the name is supported and valid; they differ in parameter type and the `String` overload's checked `UnsupportedEncodingException`. These are independent snippets—never create two Readers interleaved on one open `InputStream`.

### Exercise 5 — Encoding from Configuration

You receive a `charsetName` string from configuration. What should you do before opening files?

**Answer:** validate against allowed charset policy, resolve `Charset charset = Charset.forName(charsetName)` at the configuration boundary, handle `IllegalCharsetNameException` and `UnsupportedCharsetException`, and pass `charset` to Reader/Writer. There is no need to pass the string name repeatedly across all I/O layers.

### Exercise 6 — Corrupted Accents

A byte array holds UTF-8 bytes of `"Café"`. Will reading it with ISO-8859-1 produce the original string?

**Answer:** no. ISO-8859-1 can decode the bytes into characters, yet the result does not match the original text. Only use the charset matching the source byte spec; picking any valid charset is insufficient.

### Exercise 7 — Using `Reader.transferTo`

```java
try (var reader = new InputStreamReader(input, StandardCharsets.UTF_8);
     var writer = new OutputStreamWriter(output, StandardCharsets.UTF_8)) {
    long count = reader.transferTo(writer);
}
```

**Answer:** Reader sets UTF-8 on input; Writer sets UTF-8 on output; `transferTo` transfers characters between them and returns the count of `char` units transferred, not bytes.

### Exercise 8 — Default vs. Specified Charset

Why can `InputStreamReader(input)` and `Files.newBufferedReader(path)` differ in charset contract on JDK 17?

**Answer:** `InputStreamReader` without a Charset parameter uses the JVM default (which can be environment-dependent on JDK 17). `Files.newBufferedReader(path)` uses UTF-8 per API contract. When the source specifies an encoding, passing Charset explicitly is much easier to verify.

### Exercise 9 — Non-ASCII Characters

How many Java `char` units and how many UTF-8 bytes are in `"Caf\u00e9 \uD83C\uDF31"`?

**Answer:** 7 `char` units, 6 Unicode code points, and 10 UTF-8 bytes. An encoding name or Charset object only specifies how encoding/decoding works; it does not make those three counts identical.

### Exercise 10 — Null and Fallback

If `charsetName` comes from configuration and is wrong, should you fall back to UTF-8 in all cases?

**Answer:** no. Only fall back if the protocol/format contract explicitly defines such a fallback. Otherwise, report a clear configuration error; switching to another charset can silently corrupt text.

### Exercise 11 — Which API to Read a File?

You have `Path path` and standard charset UTF-8. Write a modern, clear way to read it.

**Answer:**

```java
try (var reader = java.nio.file.Files.newBufferedReader(
        path, java.nio.charset.StandardCharsets.UTF_8)) {
    // Process characters here.
}
```

No need to turn `StandardCharsets.UTF_8` into the String `"UTF-8"` to pass to Files.

## 20. Pre-Production Checklist

1. **Is input bytes or characters?** Charset is only needed across a byte ↔ text boundary.
2. **What charset does the format/protocol specify?** Choose by contract, not habit.
3. **Have you distinguished an encoding name `String` from a `Charset` object?**
4. **Is there an appropriate `StandardCharsets` constant?** If fixed, prefer the constant over a String.
5. **Name comes from config?** Call `Charset.forName` and handle invalid/unsupported names once.
6. **Does the API have a `String` overload?** Do not pass a String blindly to `Files.newBufferedReader`.
7. **Does a String overload throw a checked exception?** Check the signature for `UnsupportedEncodingException`.
8. **Have you distinguished name errors from data charset errors?** A valid name does not guarantee valid bytes.
9. **Need strict handling of malformed/unmappable data?** Use a decoder/encoder with `CodingErrorAction.REPORT` if required by contract.
10. **Do source and target share the same charset?** If not, configure separate `sourceCharset`/`targetCharset`.
11. **Are you relying on the default charset?** JDK 17/18+ and individual APIs have important differences.
12. **Are Reader and Writer closed/flushed properly?** Charset does not manage resource ownership.
13. **Are you copying text or raw bytes?** For binary data, choose `Files.copy` or byte I/O.
14. **Have you tested non-ASCII text?** Include at least accented characters and non-BMP characters when supported by the domain.
15. **Thinking of using `Charset.isSupported` to validate data?** Don't: it only checks name support.
16. **Do variable names state their roles clearly?** `charsetName` differs from `charset`, `sourceBytes` differs from `decodedText`.
17. **Comparing charsets casually by name?** Use `Charset` objects, `name()`, and aliases per contract; avoid `==`.
18. **Handling runtime errors properly?** Distinguish bad names, codec failures, `IOException`, and invalid input.
19. **Relying on console stdout to verify data?** Prefer string/byte round-trips using explicit charsets.
20. **Documented fallback policy?** Never silently switch to UTF-8 on bad config names unless permitted.

## 21. Summary

In Java I/O, **`"UTF-8"` is a `String` naming an encoding**, while **`StandardCharsets.UTF_8` and `Charset.forName("UTF-8")` are `Charset` objects**. String-name overloads remain supported in Java, though they perform name lookup and some signatures use checked `UnsupportedEncodingException`. APIs accepting `Charset` objects provide clearer typing; `Charset.forName` is the tool for resolving configuration and has its own illegal/unsupported name exceptions.

A `Charset` object only represents an encoding. Actual decoding and encoding happen when `InputStreamReader`, `OutputStreamWriter`, `Files`, or byte/String conversion methods execute; `Reader.transferTo` only transfers character units and does not pick an encoding. **Choose encodings per source and target contracts, prefer `StandardCharsets` when fixed, use `Charset.forName` for dynamic configuration, and test real data** instead of assuming a valid name guarantees valid text.

### API Reference Documentation

- [Charset — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/charset/Charset.html)
- [StandardCharsets — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/charset/StandardCharsets.html)
- [InputStreamReader — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/InputStreamReader.html)
- [OutputStreamWriter — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/OutputStreamWriter.html)
- [Files — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html)
- [JEP 400: UTF-8 by Default](https://openjdk.org/jeps/400)
