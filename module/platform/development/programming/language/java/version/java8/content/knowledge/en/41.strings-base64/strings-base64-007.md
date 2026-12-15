# Encoder, Decoder, and Padding with java.util.Base64

**`java.util.Base64`** is Java's standard API introduced in **Java 8** and still supported in modern Java. It **encodes byte data into ASCII text** using the Base64 character set and **decodes back to bytes**. The three main variants are **Basic**, **URL/Filename-safe**, and **MIME**. One crucial detail to master is the **`=` padding character**, as it ties directly to the original byte count, whether an encoder appends `=`, and how Java's decoder handles missing or invalid padding.

Core concept: Base64 **is not security encryption**, creates no confidentiality, and proves no integrity. Anyone holding a valid Base64 string can decode it back into original bytes. It solely solves the problem of **representing binary data using characters safe for transport/storage in text-based channels**.

In this lesson under **Strings and Base64**, we study `Base64.Encoder`, `Base64.Decoder`, the 3-byte → 4-character grouping mechanism, `getEncoder`/`getDecoder`, `getUrlEncoder`/`getUrlDecoder`, `getMimeEncoder`/`getMimeDecoder`, `withoutPadding`, decoding rules without `=`, UTF-8 handling, `byte[]`, `ByteBuffer`, `InputStream`/`OutputStream`, input validation, and choosing variants in applications. There are **six standalone Java 17+ programs**, with tested outputs; all core Base64 APIs in this lesson apply back to Java 8.

## 1. Why Do We Need Encoder and Decoder?

Many protocols and data formats transmit **text**, whereas an image, PDF file, public key, hash digest, or binary message is an arbitrary sequence of bytes. Converting bytes directly to a `String` using an arbitrary charset can corrupt data, drop bytes, or produce invalid control characters.

**Encoder** converts bytes → Base64 text. **Decoder** converts Base64 text → bytes:

```text
Original bytes (binary)
      │
      ▼
Base64.Encoder
      │
      ▼
ASCII string (Base64)
      │
      ▼
Base64.Decoder
      │
      ▼
Original bytes (binary)
```

This pair of transformations is **reversible** if compatible Base64 variants are used and the encoded data is intact. There is no password, key, or nonce in Base64; anyone receiving encoded text can call `Decoder`.

Real-world scenarios include embedding small images in JSON when a contract requires a string, representing byte segments of a token, packaging data in MIME protocols, storing a fingerprint as text, or formatting random URL-safe tokens. Whether Base64 fits depends on the target format and size constraints; for large files, streaming or direct binary transfer is usually better than embedding a giant string in JSON.

## 2. Three Important Variants in Java

| Variant | Obtain Encoder | Obtain Decoder | Alphabet / Characteristics |
| --- | --- | --- | --- |
| **Basic** | `Base64.getEncoder()` | `Base64.getDecoder()` | RFC 4648, uses `+` and `/`, **does not** insert newlines |
| **URL and Filename safe** | `Base64.getUrlEncoder()` | `Base64.getUrlDecoder()` | RFC 4648 Base64URL, replaces `+` → `-` and `/` → `_`, **no** automatic line wrapping |
| **MIME** | `Base64.getMimeEncoder()` | `Base64.getMimeDecoder()` | RFC 2045, default encoder wraps at max **76 chars** with CRLF; decoder skips non-alphabet chars |

All three operate on **bytes**, without interpreting Unicode semantics or payload format. Always pick the **matching encoder/decoder pair** and standard required by the receiving system. Never manually substitute spaces, hyphens, or plus signs in encoded text without a clear protocol reason.

Example:

```java
import java.util.Base64;

Base64.Encoder encoder = Base64.getEncoder();
Base64.Decoder decoder = Base64.getDecoder();
```

These two declarations are a **method-body snippet** after importing, not a complete class file. Encoder/decoder instances hold no per-call content state; per JavaDoc, instances of both classes are safe for concurrent use by multiple threads. This **does not** automatically make wrapped external streams thread-safe.

## 3. Basic Base64 Alphabet and the 6-Bit Principle

The Basic Base64 table has **64 data characters**:

```text
A-Z  => 26 chars
a-z  => 26 chars
0-9  => 10 chars
+ /  =>  2 chars
--------------------
Total => 64 chars
```

64 = 2^6, so each data character represents **6 bits**. The algorithm groups **3 bytes = 24 bits**, splits them into **four 6-bit groups**, and looks up each in the table to produce 4 Base64 characters.

For example, ASCII `foo` has three bytes, encoded as:

```text
"foo"  → bytes 0x66 0x6f 0x6f
       → 01100110 01101111 01101111
       → 011001 100110 111101 101111
       → Z      m      9      v
       → "Zm9v"
```

The `=` sign **is not part of the 64-character data alphabet**; it is a **padding** character used when the final group lacks bytes. Do not confuse `=` with byte 0 or a data character at index 64.

Base64URL uses the same 6-bit mechanism, replacing the last two characters with `-` and `_`. Both variants can look identical if the output happens not to contain `+`, `/`, `-`, or `_`; hence you must **know the contract**, rather than guessing the variant from a few short samples.

## 4. What Is `=` Padding?

Each 3-byte group generates 4 characters. Yet the final group may have **1 or 2 bytes**, falling short of 24 bits. The encoder supplies zero-padding bits and `=` padding characters so the padded output length is divisible by 4.

| Remaining bytes in final group | Base64 data characters | Default padding | Example |
| --- | --- | --- | --- |
| 0 (full 3-byte group) | 4 | 0 `=` | `foo` → `Zm9v` |
| 1 byte | 2 | 2 `==` chars | `f` → `Zg==` |
| 2 bytes | 3 | 1 `=` char | `fo` → `Zm8=` |

For `n` source bytes, padded Base64 length (excluding line breaks) is:

```text
L = 4 × ceil(n / 3)

n = 0   → L = 0
n = 1   → L = 4
n = 2   → L = 4
n = 3   → L = 4
n = 4   → L = 8
n = 5   → L = 8
n = 6   → L = 8
```

Thus Base64 typically expands size by ~**33%** on large payloads, before MIME newlines, JSON escaping, headers, and metadata. For very small inputs, expansion ratio is much higher: 1 byte becomes 4 characters.

`withoutPadding()` simply omits trailing `=` characters; it **does not change the alphabet**, does not alter byte content, and does not turn Base64 into compression. Unpadded strings can still be decoded cleanly by Java's Decoder as long as the trailing character count is valid.

## 5. Frequently Used Encoder Methods

| API | Purpose |
| --- | --- |
| `Base64.getEncoder()` | Basic Encoder |
| `Base64.getUrlEncoder()` | Base64URL Encoder |
| `Base64.getMimeEncoder()` | MIME Encoder |
| `Base64.Encoder.encodeToString(byte[])` | Returns a `String` of Base64 characters |
| `Base64.Encoder.encode(byte[])` | Returns an ASCII Base64 byte array |
| `Base64.Encoder.encode(byte[], byte[])` | Encodes into a sufficiently sized destination array, returning bytes written |
| `Base64.Encoder.encode(ByteBuffer)` | Encodes remaining bytes in the buffer |
| `Base64.Encoder.wrap(OutputStream)` | Wraps an output stream to encode while writing |
| `Base64.Encoder.withoutPadding()` | Creates an equivalent encoder that omits `=` padding |

When starting from a `String`, choose a charset to convert it to `byte[]` **first**:

```java
byte[] source = "Xin chào".getBytes(
        java.nio.charset.StandardCharsets.UTF_8);

String encoded = java.util.Base64.getEncoder()
        .encodeToString(source);
```

This is a method-body snippet. **Do not** use `sourceString.getBytes()` without specifying a charset when a protocol expects consistent cross-platform bytes. `UTF-8` is standard for Unicode text, though raw source payloads may not be text; when the source is an image/PDF/gzip, encode the **raw bytes**, never converting through `String`.

`encodeToString` returns encoded text using only Base64 alphabet and padding characters; it **does not** turn raw bytes into "securely encrypted Unicode."

## 6. Complete Program: Basic, Padding, and UTF-8

Create `BasicPaddingDemo.java`:

```java
import java.util.Base64;
import java.nio.charset.StandardCharsets;

public class BasicPaddingDemo {
    public static void main(String[] args) {
        String[] samples = {
                "", "f", "fo", "foo",
                "foob", "fooba", "foobar"
        };

        Base64.Encoder padded = Base64.getEncoder();
        Base64.Encoder bare = padded.withoutPadding();
        Base64.Decoder decoder = Base64.getDecoder();

        for (String input : samples) {
            byte[] bytes =
                    input.getBytes(StandardCharsets.UTF_8);

            String a = padded.encodeToString(bytes);
            String b = bare.encodeToString(bytes);

            System.out.println(
                    "bytes=" + bytes.length +
                    " padded='" + a +
                    "' unpadded='" + b +
                    "' decoded='" +
                    new String(decoder.decode(b),
                            StandardCharsets.UTF_8) + "'");
        }

        String message = "cà phê";
        String encoded = padded.encodeToString(
                message.getBytes(StandardCharsets.UTF_8));

        System.out.println("utf8 encoded=" + encoded);
        System.out.println(
                "utf8 roundtrip=" +
                new String(decoder.decode(encoded),
                        StandardCharsets.UTF_8));
    }
}
```

Compile and run on JDK 17+:

```bash
javac -encoding UTF-8 BasicPaddingDemo.java
java BasicPaddingDemo
```

Verified output:

```text
bytes=0 padded='' unpadded='' decoded=''
bytes=1 padded='Zg==' unpadded='Zg' decoded='f'
bytes=2 padded='Zm8=' unpadded='Zm8' decoded='fo'
bytes=3 padded='Zm9v' unpadded='Zm9v' decoded='foo'
bytes=4 padded='Zm9vYg==' unpadded='Zm9vYg' decoded='foob'
bytes=5 padded='Zm9vYmE=' unpadded='Zm9vYmE' decoded='fooba'
bytes=6 padded='Zm9vYmFy' unpadded='Zm9vYmFy' decoded='foobar'
utf8 encoded=Y8OgIHBow6o=
utf8 roundtrip=cà phê
```

Three important patterns:
1. 1-byte input → 2 data chars and `==`; 2-byte input → 3 data chars and `=`; 3-byte input → 4 data chars with no padding.
2. `withoutPadding()` shortens `Zg==` to `Zg` and `Zm8=` to `Zm8`, yet **Java's Decoder still reads them**.
3. Vietnamese text `cà phê` must be converted to **UTF-8 bytes** before encoding; after decoding, reconstruct the `String` with UTF-8 as well. Base64 string `Y8OgIHBow6o=` represents those UTF-8 bytes, not a Vietnamese-specific encoding algorithm.

For `byte[0]`, the encoder returns an empty string and the decoder returns a 0-byte array. No padding is added for empty input.

## 7. How Does Decoder Handle Padding and Unpadded Strings?

`Base64.Decoder` accepts `byte[]`/`String`/`ByteBuffer` or wraps an `InputStream` for decoding. JavaDoc specifies clearly:

- The `=` padding character **is accepted** and signifies the end of data.
- **Padding is optional**: if the final unit has only **2 or 3 Base64 data characters**, Decoder can infer the missing padding accordingly.
- **If `=` appears**, the padding count must be exact. Missing one sign or having extra signs makes input invalid.
- A single trailing data character lacks enough bits to form one byte, so it is rejected.
- Basic/URL Decoders reject characters **outside the active variant's alphabet**. MIME Decoder differs by ignoring non-alphabet characters.

Concrete table for Basic Decoder:

| Base64 Input | Decodes To | Valid? |
| --- | --- | --- |
| `YQ==` | `a` | Yes, 2 signs correct |
| `YQ` | `a` | Yes, padding omitted |
| `YWI=` | `ab` | Yes, 1 sign correct |
| `YWI` | `ab` | Yes, padding omitted |
| `YWJj` | `abc` | Yes, full group |
| `Y` | — | No, final group has only 1 char |
| `YQ=` | — | No, padding present yet incomplete |
| `YQ===` | — | No, excess padding |
| `YQ==x` | — | No, trailing character after end |
| `Y Q==` | — | No, Basic does not skip spaces |

**Do not manually append `=` via string hacks before calling `Base64.getDecoder().decode(...)`** when a string simply omits valid trailing padding. If a protocol requires canonical padded form, that is a **separate protocol constraint**, not a requirement imposed by Java's Decoder.

## 8. Decoder API and Error Handling

Main methods:

```java
byte[] decoded = Base64.getDecoder().decode(base64Text);

byte[] decodedBytes = Base64.getDecoder()
        .decode(base64Text.getBytes(StandardCharsets.US_ASCII));

String original = new String(
        decoded, StandardCharsets.UTF_8);
```

These are method-body snippets importing `java.util.Base64` and `java.nio.charset.StandardCharsets`.

- `decode(String)` takes encoded text and returns `byte[]`; valid input must match the active variant's alphabet.
- `decode(byte[])` also returns original bytes from an encoded byte representation.
- `decode(byte[], byte[])` writes into a sufficiently large destination array and returns bytes written. If destination is too small, throws `IllegalArgumentException`.
- `decode(ByteBuffer)` reads remaining bytes in the buffer and returns a result buffer.
- `wrap(InputStream)` creates a stream reading decoded content.
- On invalid encoded input, direct `decode` methods throw `IllegalArgumentException`; when using a wrapped `InputStream`, decode errors can surface as `IOException` during reads.

Pattern for handling untrusted input:

```java
try {
    byte[] bytes = Base64.getDecoder().decode(payload);
    // Process bytes only after decoding succeeds.
} catch (IllegalArgumentException ex) {
    // Report invalid Base64 input to caller.
}
```

This is a method-body snippet with variable `payload`. **Do not** catch the error and silently return an empty `byte[]`, because an empty Base64 string is **actually valid**; conflating "invalid" with "empty data" hides critical errors.

## 9. Complete Program: What Does Decoder Accept and Reject?

Create `DecodeValidationDemo.java`:

```java
import java.util.Base64;
import java.nio.charset.StandardCharsets;

public class DecodeValidationDemo {
    static String decode(String source) {
        try {
            return "'" + new String(
                    Base64.getDecoder().decode(source),
                    StandardCharsets.UTF_8) + "'";
        } catch (IllegalArgumentException ex) {
            return "IllegalArgumentException";
        }
    }

    public static void main(String[] args) {
        for (String s : new String[] {
                "YQ==", "YQ", "YWI=", "YWI", "YWJj",
                "Y", "YQ=", "YQ===", "YQ==x", "Y Q==", "=abc"
        }) {
            System.out.println(
                    "'" + s + "' => " + decode(s));
        }

        System.out.println(
                "normalize YQ=" +
                Base64.getEncoder().encodeToString(
                        Base64.getDecoder().decode("YQ")));

        System.out.println(
                "empty bytes=" +
                Base64.getDecoder().decode("").length);
    }
}
```

```bash
javac -encoding UTF-8 DecodeValidationDemo.java
java DecodeValidationDemo
```

```text
'YQ==' => 'a'
'YQ' => 'a'
'YWI=' => 'ab'
'YWI' => 'ab'
'YWJj' => 'abc'
'Y' => IllegalArgumentException
'YQ=' => IllegalArgumentException
'YQ===' => IllegalArgumentException
'YQ==x' => IllegalArgumentException
'Y Q==' => IllegalArgumentException
'=abc' => IllegalArgumentException
normalize YQ=YQ==
empty bytes=0
```

Distinguish **a Decoder lenient about omitted padding** from **ignoring arbitrary malformed input**. Java accepts `YQ` as equivalent to `YQ==`, yet rejects `YQ=` because once `=` appears, the padding count is insufficient. `Y Q==` contains a space, so Basic rejects it.

`normalize YQ=YQ==` shows accepting an unpadded form and producing the standard padded form via **Java Encoder**. Still, **decoding cleanly does not verify signatures/MACs or canonical encoding mandated by another protocol**.

## 10. Base64URL: Differs from Basic in Two Characters

Basic uses `+` and `/` at positions 62 and 63. Base64URL substitutes them with:

```text
Basic:     A-Z a-z 0-9 + /
URL-safe:  A-Z a-z 0-9 - _
                         ^ ^
```

Both use the exact same bit mechanism. Thus Base64URL is not compression, not encryption, and does not change decoded bytes. It simply picks an alphabet friendlier to paths and many URL contexts.

Some protocols like **JWT** commonly use **unpadded** Base64URL for segments. However:
- Do not split an arbitrary Base64URL string and call it a valid JWT.
- Decoding a payload does not mean the signature is verified.
- When a trusted JWT/OIDC library is available, use it to verify claims, signatures, and policies.
- Base64URL reduces the need to escape `+`/`/`, yet **does not replace URL encoding for arbitrary query/path structures**.

**Use matching API pairs**: `getUrlEncoder()` ↔ `getUrlDecoder()`. Basic decoder is not guaranteed to accept `-`/`_`, and URL decoder rejects `+`/`/` substitutes.

## 11. Complete Program: Basic vs. URL-Safe

Create `UrlSafeDemo.java`:

```java
import java.util.Arrays;
import java.util.Base64;

public class UrlSafeDemo {
    public static void main(String[] args) {
        byte[] a = {
                (byte) 0xfb, (byte) 0xff, (byte) 0xff
        };

        String basic =
                Base64.getEncoder().encodeToString(a);
        String url =
                Base64.getUrlEncoder().encodeToString(a);

        System.out.println("basic=" + basic);
        System.out.println("url=" + url);

        byte[] b = {(byte) 0xfb, (byte) 0xff};
        String padded =
                Base64.getUrlEncoder().encodeToString(b);
        String unpadded = Base64.getUrlEncoder()
                .withoutPadding().encodeToString(b);

        System.out.println("URL padded=" + padded);
        System.out.println("URL unpadded=" + unpadded);
        System.out.println(
                "URL decoded same=" +
                Arrays.equals(
                        b,
                        Base64.getUrlDecoder()
                                .decode(unpadded)));

        try {
            Base64.getDecoder().decode(url);
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "basic rejects URL alphabet=true");
        }

        try {
            Base64.getUrlDecoder().decode(basic);
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "URL decoder rejects basic alphabet=true");
        }
    }
}
```

```bash
javac -encoding UTF-8 UrlSafeDemo.java
java UrlSafeDemo
```

```text
basic=+///
url=-___
URL padded=-_8=
URL unpadded=-_8
URL decoded same=true
basic rejects URL alphabet=true
URL decoder rejects basic alphabet=true
```

Input bytes `FB FF FF` were chosen deliberately to highlight distinct characters: Basic `+///`, URL-safe `-___`. Testing only with `hello` would yield identical outputs for both variants and hide the real difference.

`Base64.getUrlEncoder().withoutPadding()` is the standard Java 8 API for unpadded Base64URL output; **no need to strip padding manually with regex**. Java's URL decoder accepts properly formed unpadded ends like `-_8`.

## 12. MIME Base64: Line Wrapping and Non-Alphabet Skipping Decoder

Default MIME Encoder:
- Uses the Basic alphabet with `+` and `/`.
- Emits encoded text in lines of at most **76 characters**.
- Separates lines with **CRLF** (`\r\n`).
- **Does not** append a trailing CRLF at the end of output.
- Applies default `=` padding on incomplete final groups.

MIME Decoder:
- Accepts line separators.
- **Ignores all characters outside the Base64 table**, not just CRLF.
- Compatible with line-wrapped MIME payloads.
- **Unsuitable for strict validation of Base64 from untrusted inputs** when a protocol requires rejecting non-alphabet characters.

Example:

```java
byte[] value = Base64.getMimeDecoder()
        .decode("Z m9v \n#");
```

The result is the bytes of `foo`, because MIME Decoder skips spaces, newline, and `#`. Meanwhile, Basic Decoder **rejects** this input.

Important consequence: if a caller inserts punctuation, whitespace, or non-alphabet characters into MIME input, the decoder may **silently ignore them**. Never substitute that leniency for strict input validation and signature checks; in protocols needing canonical bytes/strings, enforce a dedicated validation rule.

## 13. Customizing MIME Line Length

API:

```java
Base64.getMimeEncoder(int lineLength,
                      byte[] lineSeparator)
```

`lineLength` is **rounded down to a multiple of 4**. If rounding produces a non-positive number, the encoder inserts no line breaks. For example, requesting 10 characters per line produces an actual line length of **8**.

`lineSeparator` must not contain any **Basic Base64 alphabet character**. If it does, `getMimeEncoder` throws `IllegalArgumentException`. You can pass `'\n'` for a specific protocol, yet **RFC 2045 standard MIME uses CRLF**; do not change the line separator arbitrarily when the receiver expects strict MIME.

Many modern systems pass Basic or URL-safe Base64 inside JSON/APIs without MIME wrapping. Pick MIME only when the **target format** genuinely requires MIME line wrapping or the receiver uses a matching decoder.

## 14. Complete Program: MIME and Line Separators

Create `MimeDemo.java`:

```java
import java.util.Arrays;
import java.util.Base64;
import java.nio.charset.StandardCharsets;

public class MimeDemo {
    public static void main(String[] args) {
        byte[] payload = new byte[60];
        Arrays.fill(payload, (byte) 'A');

        String mime = Base64.getMimeEncoder()
                .encodeToString(payload);

        System.out.println(
                "MIME line lengths=" +
                Arrays.stream(mime.split("\\r\\n", -1))
                        .map(String::length)
                        .toList());

        System.out.println(
                "MIME has CRLF=" +
                mime.contains("\r\n"));

        System.out.println(
                "MIME roundtrip=" +
                Arrays.equals(
                        payload,
                        Base64.getMimeDecoder().decode(mime)));

        try {
            Base64.getDecoder().decode(mime);
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "basic rejects MIME newline=true");
        }

        String noisy = "Z m9v \n#";

        System.out.println(
                "MIME noisy=" +
                new String(
                        Base64.getMimeDecoder().decode(noisy),
                        StandardCharsets.UTF_8));

        try {
            Base64.getDecoder().decode(noisy);
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "basic rejects noisy=true");
        }

        byte[] small = "123456789"
                .getBytes(StandardCharsets.US_ASCII);

        String custom = Base64.getMimeEncoder(
                10, new byte[] {'\n'})
                .encodeToString(small);

        System.out.println(
                "custom line lengths=" +
                Arrays.stream(custom.split("\n", -1))
                        .map(String::length).toList());

        try {
            Base64.getMimeEncoder(
                    8, new byte[] {'x'});
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "invalid MIME separator=true");
        }
    }
}
```

```bash
javac -encoding UTF-8 MimeDemo.java
java MimeDemo
```

```text
MIME line lengths=[76, 4]
MIME has CRLF=true
MIME roundtrip=true
basic rejects MIME newline=true
MIME noisy=foo
basic rejects noisy=true
custom line lengths=[8, 4]
invalid MIME separator=true
```

**60 input bytes** yield **80 Base64 data characters**. Default MIME splits them into a 76-character line and a 4-character final line, with no trailing CRLF. Basic Decoder forbids newlines; MIME Decoder handles CRLF.

`getMimeEncoder(10, new byte[]{'\n'})` creates lines of length **8**, not 10, because each full encoded group is 4 characters. Character `x` is in the Base64 alphabet and therefore invalid as a custom MIME line separator.

**Do not confuse the MIME decoder's tolerance of foreign characters with an ability to detect or repair arbitrary payload corruption.** Corruption that drops alphabet characters or breaks padding will still fail or change decoded bytes.

## 15. `withoutPadding()` Changes the Encoder, Not the Decoder

`Base64.Encoder.withoutPadding()` returns **an Encoder producing output without trailing `=` signs**. It **does not alter** byte content and **does not require** creating a separate "no-padding" Decoder. Java provides `getDecoder()`, `getUrlDecoder()`, and `getMimeDecoder()` by **alphabet variant**, and these decoders already accept valid omitted trailing padding as described.

Example:

```java
byte[] raw = "fo".getBytes(StandardCharsets.US_ASCII);

String padded = Base64.getEncoder()
        .encodeToString(raw); // "Zm8="

String bare = Base64.getEncoder()
        .withoutPadding()
        .encodeToString(raw); // "Zm8"

boolean same = Arrays.equals(
        Base64.getDecoder().decode(padded),
        Base64.getDecoder().decode(bare));
```

This is a method-body snippet with `import java.util.*;` and `java.nio.charset.StandardCharsets`. `same` will be `true`.

Unpadded Base64 is **not automatically valid in every protocol**, even though Java's Decoder reads it. For example, a receiving API may mandate RFC 4648 Basic **padded canonical form**, whereas JWT Base64URL is typically unpadded. Follow **the protocol contract** rather than assuming "if Java decodes it, any server must accept it."

Do not use `.replace("=", "")` on an unvalidated string to "normalize" it; encode directly with the right API and omit padding only when allowed by the protocol.

## 16. Distinguishing Byte Encoding from Text Encoding

Base64 operates on **bytes** and knows nothing about Unicode. Starting from a `String`:

```java
String message = "cà phê";

byte[] utf8 = message.getBytes(
        StandardCharsets.UTF_8);

String b64 = Base64.getEncoder()
        .encodeToString(utf8);

byte[] restoredBytes = Base64.getDecoder()
        .decode(b64);

String restoredText = new String(
        restoredBytes, StandardCharsets.UTF_8);
```

This is a method-body snippet; `restoredText` equals `message`.

Common mistakes:
- `message.getBytes()` relying on the default charset instead of specifying UTF-8 explicitly.
- `new String(binaryBytes)` on arbitrary non-text binary bytes.
- Thinking Base64 turns an image's `byte[]` into editable Unicode text.
- Decoding to `String` even though the payload is compressed bytes, a DER public key, encrypted ciphertext, or a binary file.
- Using UTF-16 during encoding and UTF-8 during decoding, breaking text round-trips.

When the payload is genuinely binary, after `decode` **keep the result as `byte[]`** and process it according to that binary format. Only construct a `String` if the contract defines the payload as text in a known charset.

## 17. `encodeToString` vs. `encode(byte[])`

Both methods perform the same encoding while returning different types:

```java
byte[] raw = {1, 2, 3};

String a = Base64.getEncoder()
        .encodeToString(raw);

byte[] b = Base64.getEncoder()
        .encode(raw);
```

`a` is a Java `String` holding Base64 characters; `b` is **encoded ASCII bytes**, not the source bytes. If embedding into a JSON String, `encodeToString` is clearer; if a protocol or `OutputStream` expects bytes, `encode(byte[])` avoids extra conversion.

Because encoded bytes are strictly US-ASCII, if conversion is needed, `new String(b, StandardCharsets.US_ASCII)` is sound. **Do not use `new String(raw, US_ASCII)` assuming arbitrary binary bytes are valid text.**

`decode(String)` goes from an encoded String back to raw bytes. `decode(byte[])` accepts encoded bytes—**not raw bytes**—and does not know whether the original content was UTF-8.

## 18. `ByteBuffer`, Position, and Limit

Encoder and Decoder provide `ByteBuffer` overloads. In Java NIO, a `ByteBuffer` has:
- `position()`: next byte to read/write.
- `limit()`: boundary of available data.
- `remaining()`: number of remaining bytes.
- `capacity()`: total capacity.

`Encoder.encode(ByteBuffer)` processes **remaining bytes** from `position` to `limit`, allowing `position`/`limit` to select a slice. The method returns a new buffer holding encoded bytes; the source buffer is consumed up to `limit`. `Decoder.decode(ByteBuffer)` behaves similarly when reading remaining encoded bytes.

When testing with `ByteBuffer`, **do not confuse a buffer whose position advanced with a buffer that lost its contents**. Use `duplicate` or `asReadOnlyBuffer` if you must preserve original position. Reading a `ByteBuffer` with `Charset.decode` also advances `position`, so design buffer lifecycles intentionally.

APIs like `encode(byte[], byte[])` and `decode(byte[], byte[])` require you to supply a sufficiently large destination array and return **the actual number of bytes written**. That differs from the `ByteBuffer` API's parameter convention.

## 19. Complete Program: ByteBuffer and Destination Arrays

Create `BufferDemo.java`:

```java
import java.util.Base64;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;

public class BufferDemo {
    public static void main(String[] args) {
        ByteBuffer src = ByteBuffer.wrap(
                new byte[] {'!', 'f', 'o', 'o', '?'});

        src.position(1);
        src.limit(4);

        ByteBuffer encoded =
                Base64.getEncoder().encode(src);

        System.out.println(
                "buffer encoded=" +
                StandardCharsets.US_ASCII
                        .decode(encoded).toString());

        System.out.println(
                "input consumed=" +
                (src.position() == src.limit()));

        ByteBuffer letters =
                StandardCharsets.US_ASCII.encode("Zm9v");

        ByteBuffer decoded =
                Base64.getDecoder().decode(letters);

        System.out.println(
                "buffer decoded=" +
                StandardCharsets.UTF_8
                        .decode(decoded).toString());

        System.out.println(
                "encoded input consumed=" +
                (letters.position() == letters.limit()));

        byte[] dest = new byte[8];
        int n = Base64.getEncoder().encode(
                new byte[] {'f', 'o', 'o'}, dest);

        System.out.println(
                "byte dest count=" + n +
                ", text=" +
                new String(
                        dest, 0, n, StandardCharsets.US_ASCII));

        byte[] out = new byte[3];
        int count = Base64.getDecoder().decode(
                "Zm9v".getBytes(StandardCharsets.US_ASCII),
                out);

        System.out.println(
                "decoded dest count=" + count +
                ", text=" +
                new String(
                        out, 0, count, StandardCharsets.UTF_8));

        try {
            Base64.getDecoder().decode(
                    "Zm9v".getBytes(StandardCharsets.US_ASCII),
                    new byte[2]);
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "small destination rejected=true");
        }
    }
}
```

```bash
javac -encoding UTF-8 BufferDemo.java
java BufferDemo
```

```text
buffer encoded=Zm9v
input consumed=true
buffer decoded=foo
encoded input consumed=true
byte dest count=4, text=Zm9v
decoded dest count=3, text=foo
small destination rejected=true
```

In the example, the backing array is `!foo?`, yet `position=1` and `limit=4` cause Encoder to read only `foo`. Both the raw source buffer and the encoded-text buffer are consumed up to `limit`. Thus tests should check **remaining bytes**, not entire capacity.

`byte[] dest` has length 8, yet only **4 valid bytes are written**; you must use the returned count `n` when constructing the `String`. Do not print all 8 bytes since trailing elements are untouched. When the destination array is too small, Java throws `IllegalArgumentException` rather than silently truncating.

## 20. Stream Encoding/Decoding for Large Data

When data streams over networks or files, allocating massive `byte[]` arrays and Base64 Strings wastes memory. `Base64.Encoder.wrap(OutputStream)` and `Base64.Decoder.wrap(InputStream)` enable streaming:

```java
try (OutputStream encoded =
        Base64.getEncoder().wrap(destination)) {
    encoded.write(sourceBytes);
}
```

This is a method-body snippet where `destination` is an `OutputStream` and `sourceBytes` is a `byte[]`, handling `IOException`.

`wrap(OutputStream)` creates **an output stream that encodes bytes before writing to the underlying stream**. **You must close the encoder wrapper** so it finalizes the last group and emits required padding. Do not mistake `flush()` for "finishing the final Base64 bytes" if bytes remain in an incomplete group.

For Decoder:

```java
try (InputStream decoded =
        Base64.getDecoder().wrap(encodedInput)) {
    // Read from decoded to obtain raw bytes.
}
```

`encodedInput` is a stream containing Base64-encoded bytes. On malformed input during reads, the wrapped decoder can throw `IOException`. Manage ownership carefully: **closing the wrapper closes the underlying stream**; if the underlying stream must stay open, design a clearer API/lifecycle.

Do not confuse `Stream<Path>` from `Files.walk` with Base64 streams: one traverses file paths, while the other transforms byte streams. Both are resource-backed workflows, yet have distinct ownership models.

## 21. Complete Program: Padding Finalizes Only on Stream Close

Create `StreamWrapDemo.java`:

```java
import java.io.*;
import java.util.Base64;
import java.nio.charset.StandardCharsets;

public class StreamWrapDemo {
    public static void main(String[] args) throws Exception {
        ByteArrayOutputStream sink =
                new ByteArrayOutputStream();

        try (OutputStream encoded =
                Base64.getEncoder().wrap(sink)) {

            encoded.write(
                    "fo".getBytes(StandardCharsets.UTF_8));

            System.out.println(
                    "before close='" +
                    sink.toString(StandardCharsets.US_ASCII) +
                    "'");
        }

        String data =
                sink.toString(StandardCharsets.US_ASCII);

        System.out.println(
                "after close='" + data + "'");

        try (InputStream decoded =
                Base64.getDecoder().wrap(
                        new ByteArrayInputStream(
                                sink.toByteArray()))) {

            System.out.println(
                    "decoded stream='" +
                    new String(
                            decoded.readAllBytes(),
                            StandardCharsets.UTF_8) +
                    "'");
        }

        ByteArrayOutputStream payload =
                new ByteArrayOutputStream();

        try (OutputStream encoded =
                Base64.getUrlEncoder()
                        .withoutPadding()
                        .wrap(payload)) {

            encoded.write(
                    "fo".getBytes(StandardCharsets.UTF_8));
        }

        System.out.println(
                "URL stream unpadded='" +
                payload.toString(StandardCharsets.US_ASCII) +
                "'");
    }
}
```

```bash
javac -encoding UTF-8 StreamWrapDemo.java
java StreamWrapDemo
```

```text
before close=''
after close='Zm8='
decoded stream='fo'
URL stream unpadded='Zm8'
```

**Explanation:** the two bytes `fo` do not yet form a complete 3-byte group. The encoder wrapper buffers the partial group; only after `close()` does it emit `Zm8=` with default padding. With `withoutPadding`, the URL encoder emits `Zm8` upon close.

Here `ByteArrayOutputStream` lets us inspect output before and after `close`. With real files or sockets, never skip closing the encoder wrapper, or trailing buffered bytes will be lost. Do not treat `flush()` as a replacement for `close()` to finish Base64 encoding.

**Version note:** `InputStream.readAllBytes()` and `ByteArrayOutputStream.toString(Charset)` are JDK utilities newer than Java 8; the example runs on Java 17+. `Base64.Encoder.wrap`/`Decoder.wrap` have existed since Java 8.

## 22. Thread Safety and Reusing Encoder/Decoder

Per JavaDoc, `Base64.Encoder` and `Base64.Decoder` instances **are safe for concurrent use by multiple threads**. You can share a single encoder:

```java
private static final Base64.Encoder ENCODER =
        Base64.getUrlEncoder().withoutPadding();
```

This is a class field snippet. Each thread can safely call `ENCODER.encodeToString(itsBytes)` on its own input.

This **does not** guarantee:
- An `OutputStream` from `wrap` can be written concurrently by multiple threads without synchronization.
- A shared input `ByteBuffer` whose position is modified concurrently is thread-safe.
- A destination `byte[]` written concurrently by multiple tasks is free of data races.
- A `String` decoded from bytes is valid if the wrong charset is used.
- Encoded data inherently possesses integrity or authentication.

Separate **stateless Encoder/Decoder instances** from **stateful input/output streams and buffers**, applying proper ownership and synchronization.

## 23. Size, Memory, and Performance

Padded Base64 is `4 * ceil(n/3)` characters for `n` bytes, excluding MIME line separators. Base64 typically occupies **about 1/3 more space** than the raw bytes for large `n`.

Consequences:
- A 12 MiB image encoded into a Base64 string produces roughly 16 MiB of **encoded ASCII characters**, before counting object overhead, copies, or JSON serialization.
- Holding source bytes, encoded `byte[]`, and encoded `String` simultaneously raises peak memory even further.
- `Base64.getMimeEncoder()` inserts CRLF, enlarging output further.
- If request bodies carry Base64, endpoints must enforce **input size limits** and decoded limits.
- `String` is immutable and cannot be wiped on demand; never log encoded secrets, tokens, or private keys thinking Base64 hides them.
- Sending large files as raw binary streams or multipart uploads can be far more efficient than Base64-in-JSON, depending on the contract.

`withoutPadding` saves at most **two characters** at the very end of an encoded segment, doing nothing to reduce the 33% expansion on large data. `Base64URL` only changes the alphabet and does not shorten strings noticeably.

Even when streaming, enforce total byte limits, deadlines, and access control. Streaming avoids keeping the whole payload in memory at once, yet does not replace backpressure or quotas.

## 24. Valid Input, Canonical Form, and Controlled Normalization

A Decoder may accept **multiple representations of the same bytes**:
- `YQ==` and `YQ` both decode to `a` in Java.
- A protocol requiring **padded Basic** may expect one canonical form.
- A protocol like Base64URL for tokens may require **unpadded URL-safe**.

A canonicalization flow when a strict contract exists:
1. Identify the expected variant: Basic, URL-safe, or MIME.
2. Decode input with the matching decoder; reject invalid input.
3. Re-encode bytes using the matching encoder and padding policy.
4. Compare the re-encoded string with input **if the protocol genuinely mandates canonical form**.
5. For signed/hashed data, verify integrity/authenticity with the protocol's cryptographic mechanism, not Base64 alone.

Example:

```java
String input = "YQ";
byte[] bytes = Base64.getDecoder().decode(input);
String canonicalPadded =
        Base64.getEncoder().encodeToString(bytes);
// canonicalPadded == "YQ=="
```

This is a method-body snippet. If the app permits unpadded Basic, `YQ` is valid. If canonical padded form is required, `YQ` **violates the format** even though Java's Decoder accepts it.

Do not default to `getMimeDecoder()` for every input "to fail less often": the MIME decoder skips non-alphabet characters, potentially hiding tampered data that the protocol ought to reject.

## 25. Security Risks That Must Be Distinguished

Base64 solves **encoding**, not **confidentiality, integrity, or authenticity**.

Examples:
- Base64-encoded username/password **do not become secret**. HTTP Basic Authorization requires TLS to protect credentials in transit.
- A JSON payload carrying Base64-encoded bytes is still caller-controlled input. Validate data type, size, and decoded contents.
- A JWT contains two Base64URL JSON segments, yet **decoding** does not prove validity. Verify signature, issuer, audience, expiration, and policy using a dedicated library.
- MIME decoder silently skips non-alphabet characters. That fits MIME formatting, not strict security validation.
- The `=` character is neither a MAC, checksum, nor data verification: it is purely padding.

For untrusted input, cap encoded length **before decoding** and cap decoded size per business policy. Avoid accepting a multi-hundred-MB String before attempting to decode, as that causes heavy memory allocation or DoS. Validate syntax/padding against the expected standard and avoid leaking secrets in logs or API errors.

If the protocol requires **canonical input**, never treat unpadded acceptance by the decoder as sufficient validation. If the protocol requires authentication, use proper signatures/MACs/AEAD, never Base64 itself as proof.

## 26. Choosing Variants by Application Scenario

| Scenario | Typical API Choice | Notes |
| --- | --- | --- |
| Binary in JSON String per RFC 4648 Basic | `getEncoder/getDecoder` | Contract should specify padding/format |
| Token for URL paths/filenames | `getUrlEncoder/getUrlDecoder` | May use `withoutPadding` if required |
| MIME email body with 76-char CRLF lines | `getMimeEncoder/getMimeDecoder` | MIME decoder ignores non-alphabet chars |
| Base64URL JWT segments | URL-safe, typically unpadded | Verify JWT using a dedicated library |
| Encoding small `byte[]` | `encodeToString` | Choose UTF-8 when source is `String` |
| Large payload I/O | `wrap(OutputStream)/wrap(InputStream)` | Close properly, enforce limits, stream ownership |
| Binary data in `ByteBuffer` | `encode/decode(ByteBuffer)` | Processes remaining bytes and advances position |
| Strict validation required | Basic/URL decoder matching alphabet | Add canonical checks if protocol requires |
| Unknown source format | Do not pick MIME just to "fix" errors | Consult or enforce schema/contract |
| Binary file already transportable directly | Base64 may be unnecessary | Avoid pointless 33% size bloat |

A protocol might label a field simply "base64" while still specifying alphabet, padding, newlines, and charset. **A field name does not replace a contract**; check the sender/receiver documentation.

## 27. Distinguishing Base64 from Other Conversion Tools

- **Hex**: represents each byte with 2 hex characters; ~2× original byte length, easy to read/debug yet larger than Base64.
- **URL percent-encoding**: escapes reserved characters in URLs, not 6-bit binary encoding like Base64.
- **UTF-8**: charset mapping Unicode text to bytes; Base64 maps bytes to ASCII text. Two distinct jobs.
- **Compression**: reduces size using redundancy/entropy models; Base64 usually **increases size**.
- **Hash (SHA-256, etc.)**: one-way digest; hash bytes can be Base64-encoded for display, yet Base64 is not a hash.
- **Encryption**: protects confidentiality with a key; ciphertext bytes can be Base64-encoded for JSON transport, yet Base64 adds no confidentiality.
- **Signature/MAC**: verifies authenticity/integrity; signature bytes can be Base64-encoded for representation, yet `Decoder` does not verify signatures.

Common correct pattern:
`String → UTF-8 bytes → Base64 encoded String`;
and back: `Base64 String → bytes → UTF-8 String`.
For binary files, skip `String` at both ends: `binary bytes → Base64 String → binary bytes`.

## 28. Common Mistakes

| Mistake | Why Is It Wrong? | Fix |
| --- | --- | --- |
| Treating Base64 as encryption | Anyone can decode it | Use encryption/TLS for confidentiality |
| Thinking `=` is data or checksum | Purely trailing padding | Understand 3-byte / 4-char groups |
| Manually appending `=` to all inputs | Java Decoder handles omitted padding; bad data can be masked | Use matching Decoder and policy |
| Thinking Java Decoder always requires padding | Java permits valid omitted padding | Read JavaDoc contract carefully |
| Thinking any missing padding is valid | If `=` appears with wrong count, it is rejected | Follow final-group rules |
| Treating `YQ=` as equivalent to `YQ` | Incomplete padding | `YQ==` or `YQ` |
| Using Basic Decoder for Base64URL with `-`/`_` | Wrong alphabet | `getUrlDecoder` |
| Using URL Decoder for Basic with `+`/`/` | Wrong alphabet | `getDecoder` |
| Using MIME decoder for strict input | MIME skips non-alphabet chars | Pick Basic/URL properly |
| Using `withoutPadding` to switch to URL-safe | It only drops `=` | Call `getUrlEncoder` first |
| Thinking unpadded avoids size growth | Still expands ~33% | Check size formula |
| Converting binary bytes to String first | Binary data can be corrupted | Encode `byte[]` directly |
| Omitting charset when encoding text | Text round-trips can break across environments | `StandardCharsets.UTF_8` |
| Decoding images/PDFs to String | Bytes are not text | Keep `byte[]` |
| Using stream wrapper without closing | Loses final group/padding | `try-with-resources` |
| Treating `flush` as "finish encoding" | Final bytes stay unwritten | Close wrapper at the right time |
| Leaving input size unbounded | Risks OOM/DoS | Enforce encoded + decoded size limits |
| Ignoring errors from `decode(String)` | Invalid input must be reported | Catch `IllegalArgumentException` |
| Returning whole `dest` array instead of written count | Includes unused trailing elements | Use returned count |
| Ignoring `ByteBuffer` position/limit | Encodes wrong slice | Check remaining |
| Sharing mutable buffers or streams across threads | Data races / interleaved data | Proper ownership/synchronization |
| Treating decoded JWT payload as verified token | Signature/claims unchecked | Use a dedicated JWT verifier |
| Logging Base64-encoded secrets | Still exposes secrets | Never log sensitive data |
| Using MIME for JSON "because it is Base64 too" | Newlines are rejected by Basic | Use Basic/URL per schema |
| Assuming RFC Base64 has one universal variant | Basic, URL-safe, and MIME differ | Agree on exact spec at both ends |

## 29. Code Review Checklist

1. **Is the real source `byte[]` or `String`?** If `String`, is the charset specified explicitly?
2. **Is the right alphabet chosen** (Basic, URL-safe, or MIME) per contract?
3. **Expected padding**: padded, unpadded, or both accepted?
4. Is it clear that 1 remaining byte needs `==` and 2 bytes need `=`?
5. Is `withoutPadding` used on the Encoder instead of ad-hoc string hacks?
6. Does the matching variant's Decoder handle `IllegalArgumentException` properly?
7. Is the MIME decoder accidentally used on an input path needing strict validation?
8. Is Base64 string length capped before decoding?
9. Are decoded byte arrays bounded in size and content-validated before processing?
10. Is `new String(bytes, UTF_8)` used appropriately when the payload is UTF-8?
11. Have you avoided converting arbitrary binary into `String`?
12. If using `ByteBuffer`, are `position`/`limit` handled properly?
13. If decoding into a destination array, is **the returned byte count** used?
14. If stream encoding, is the wrapper closed to finalize padding?
15. If stream decoding, is the lifecycle of the wrapper and underlying input clear?
16. Are Base64-encoded tokens, passwords, or secrets ever logged?
17. If integrity/authenticity is needed, is there a separate signature/MAC/AEAD?
18. If canonical form is needed, is input re-encoded and checked per protocol?
19. Are 0/1/2/3 bytes and bad padding tested?
20. Are `+ /` tested with Basic and `- _` with URL-safe?
21. Are line breaks and non-alphabet characters tested for MIME?
22. Are UTF-8 Unicode and binary round-trips tested?
23. Are memory overhead and large-payload handling evaluated?
24. Does the code run on the project's minimum supported JDK?

## 30. Self-Test Questions

**Q1.** Does Base64 secure content confidentiality?  
**Answer:** No; it is an ASCII representation of bytes and can be decoded publicly.

**Q2.** How many bytes form how many characters per group?  
**Answer:** 3 bytes (24 bits) → 4 Base64 data characters (4 × 6 bits).

**Q3.** How many `=` signs does 1 remaining byte need in padded form?  
**Answer:** Two, e.g., `f → Zg==`.

**Q4.** How many `=` signs do 2 remaining bytes need?  
**Answer:** One, e.g., `fo → Zm8=`.

**Q5.** Does `withoutPadding()` change the alphabet?  
**Answer:** No, it only omits trailing padding; choose Basic/URL/MIME encoder first.

**Q6.** Does Java's Basic Decoder accept `YQ`?  
**Answer:** Yes, it infers missing padding and decodes to `a`.

**Q7.** Does Java's Basic Decoder accept `YQ=`?  
**Answer:** No, because padding is present with the wrong count.

**Q8.** Is input `Y` valid?  
**Answer:** No, one data character cannot form one byte.

**Q9.** How do Basic and Base64URL differ in characters?  
**Answer:** Basic's `+`/`/` are replaced with `-`/`_`.

**Q10.** Which API creates an unpadded Base64URL token string?  
**Answer:** `Base64.getUrlEncoder().withoutPadding().encodeToString(bytes)`.

**Q11.** At how many characters does the default MIME Encoder wrap lines?  
**Answer:** At most 76 characters per line, separated by CRLF.

**Q12.** Does the MIME Decoder skip non-alphabet characters?  
**Answer:** Yes, including punctuation and spaces; therefore evaluate strict input policies carefully.

**Q13.** Why does `getMimeEncoder(10, separator)` use line length 8?  
**Answer:** Line length is rounded down to a multiple of 4.

**Q14.** When must UTF-8 be used?  
**Answer:** When source/destination is UTF-8 Unicode text; for raw binary, keep `byte[]`.

**Q15.** What type does `encodeToString` return?  
**Answer:** A `String` containing encoded ASCII characters.

**Q16.** What type does `decode(String)` return?  
**Answer:** Original `byte[]`.

**Q17.** Does `Encoder.encode(ByteBuffer)` process the entire capacity?  
**Answer:** No, only the remaining bytes between `position` and `limit`.

**Q18.** What must be observed when encoding into a destination array?  
**Answer:** The destination array must have sufficient capacity, and you must use the returned actual byte count written.

**Q19.** Why must `wrap(OutputStream)` be closed?  
**Answer:** To emit the incomplete final group and padding.

**Q20.** Can `Base64.getMimeDecoder()` replace integrity verification?  
**Answer:** No; it even ignores non-alphabet characters.

**Q21.** Is an arbitrary Base64URL string automatically a valid JWT?  
**Answer:** No; JWT requires specific structure plus signature and claim verification.

**Q22.** What is the typical Base64 size increase for large payloads?  
**Answer:** About 33%, plus MIME/JSON overhead if present.

**Q23.** Can Java Encoder/Decoder instances be shared across threads?  
**Answer:** Yes, instances are documented as thread-safe; that does not imply wrapped streams or mutable `ByteBuffer`s are thread-safe.

**Q24.** Why might a protocol still reject `YQ` even though Java decodes it?  
**Answer:** The protocol may require the canonical padded form `YQ==`.

## 31. Summary

- `Base64.Encoder` converts bytes to ASCII text; `Base64.Decoder` reverses it. Base64 **is not secure**.
- 3 bytes → 4 characters. Final groups of 1 byte produce `==`; 2 bytes produce `=` in padded form.
- `withoutPadding()` omits `=` when encoding; it **does not** change the alphabet or create a new Decoder type.
- Java's Decoder accepts **omitted** padding when 2 or 3 data chars end the input, yet if `=` appears its count must be exact; invalid input throws `IllegalArgumentException`.
- Basic uses `+` and `/`; URL-safe replaces them with `-` and `_`; pick matching encoders/decoders.
- MIME uses max 76-char lines and CRLF by default; MIME decoder **ignores non-alphabet characters**, making it unsuitable as a strict validator when protocols demand strictness.
- Use UTF-8 for **text**, keep raw binary bytes for images/files; never confuse Base64 with charsets or encryption.
- For large payloads, use `wrap(OutputStream)`/`wrap(InputStream)` with clear ownership, and **close the encoder wrapper** to finalize padding.
- `ByteBuffer` methods process **remaining bytes** only and update position; destination-array methods require enough capacity and return bytes written.
- Cap input sizes and verify signatures/integrity at the appropriate layer. Base64 decoding success **does not mean the data is trustworthy**.
- Java's `java.util.Base64` has been available since **Java 8** and remains the standard current choice; examples use Java 17+ for easy execution.

### Official Documentation

- [Oracle Java SE 26 — `java.util.Base64`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Base64.html): Basic, URL-safe, MIME variants and factories.
- [Oracle Java SE 26 — `Base64.Encoder`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Base64.Encoder.html): `withoutPadding`, `encodeToString`, `encode(ByteBuffer)`, `wrap(OutputStream)`.
- [Oracle Java SE 26 — `Base64.Decoder`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Base64.Decoder.html): optional padding, validation errors, buffers, and wrapped streams.
- [Oracle Java SE 8 — `Base64`](https://docs.oracle.com/javase/8/docs/api/java/util/Base64.html): confirms core Java 8 API.
- [RFC 4648 — Base16, Base32, and Base64 Data Encodings](https://www.rfc-editor.org/rfc/rfc4648): alphabets, padding, Base64URL.
- [RFC 2045 — MIME](https://www.rfc-editor.org/rfc/rfc2045): MIME Base64 format, line limits, and CRLF.
