# Basic, URL-Safe, and MIME Base64 in Java

## 1. Objectives and Context

In many protocols, data must traverse a channel that accepts only a restricted character set: JSON, headers, URL parameters, email, or text records. **Base64** is a way to represent **arbitrary bytes** using a defined set of ASCII characters. It takes **6-bit** groups to select one of 64 characters, turning binary data into a relatively transport-friendly string.

Since Java 8, **java.util.Base64** is the official API for encoding and decoding across three variants:

- **Basic**: standard Base64 alphabet per RFC 4648.
- **URL-safe**: replaces characters awkward in URLs/filenames with safer ones.
- **MIME**: Base64 lines up to 76 characters with CRLF and a lenient decoder for email bodies.

All three variants **remain maintained in modern JDKs**, so this lesson uses them without introducing legacy libraries or outdated guides. Standalone programs were tested with **javac --release 17** and run on Java 17+. The core concepts have existed since Java 8.

After this lesson, you will be able to:

1. Explain why Base64 is **data-representation encoding, not security encryption**.
2. Understand the **byte[] → Base64 String → byte[]** relationship, and the difference between bytes and Unicode characters.
3. Choose properly among `Base64.getEncoder`/`getDecoder`, `getUrlEncoder`/`getUrlDecoder`, and `getMimeEncoder`/`getMimeDecoder`.
4. Distinguish the **+/` and `-_** alphabets, padding **`=`**, and padded vs. unpadded data.
5. Know that Basic and URL-safe outputs have no line breaks, whereas MIME wraps after 76 characters using CRLF.
6. Use custom MIME encoders with `lineLength` and `lineSeparator`, including rounding line length down to a multiple of 4.
7. Recognize that the MIME decoder ignores non-alphabet characters and the security implications of overly permissive decoders.
8. Encode UTF-8 text, round-trip binary data, and process `InputStream`/`OutputStream`.
9. Distinguish accepting unpadded Base64 from accepting malformed padding.
10. Write `IllegalArgumentException` error handling, input size limits, and structural input validation.
11. Understand thread-safety of `Encoder`/`Decoder`, output sizing, and production considerations.

**Scope:** All examples use `java.util.Base64`. If a specific protocol mandates a different alphabet, line length, padding scheme, or canonicalization, always follow that protocol's specification rather than assuming one variant can substitute for another.

## 2. What Does Base64 Do at the Bit Level?

Three bytes equal 24 bits. The encoder splits 24 bits into **four 6-bit groups**; each group selects one character from a 64-entry table. Thus:

~~~text
3 bytes = 24 bits
        |
        v
6 bit | 6 bit | 6 bit | 6 bit
  |       |       |       |
  v       v       v       v
 1 char  1 char  1 char  1 char

3 input bytes -> 4 Base64 characters.
~~~

If 1 or 2 bytes remain at the end, the encoder uses the available bits and **pads with `=`** when required by the format. `=` marks the end of the group and is **not part of the 64 data characters**.

| Remaining Input Bytes | Final Base64 Data Characters | Standard Padding |
|---:|---:|---:|
| 3 | 4 | 0 |
| 2 | 3 | 1 `=` sign |
| 1 | 2 | 2 `==` signs |
| 0 | 0 | 0 |

ASCII examples:

~~~text
M     -> TQ==
Ma    -> TWE=
Man   -> TWFu
~~~

**Size:** For N bytes, padded Base64 requires exactly `4 × ceil(N / 3)` characters without MIME line breaks. Size growth is roughly 33.3% for large inputs; for very small inputs, the ratio can be much higher. MIME also adds CRLF, increasing transmitted byte count further. Base64 never shrinks data and is not compression.

### Base64 Does Not Hide Content

Because anyone can use the same public alphabet to decode, Base64 **provides no confidentiality, does not prevent tampering, and does not authenticate origin**. If confidentiality is needed, use vetted encryption; if integrity/authenticity is needed, use MACs/signatures with proper key management and protocol security.

A token that looks random because it is Base64-encoded is not inherently secure. Token security depends on entropy, generation source, validation checks, signature/MAC, and surrounding protocol—not on `+` vs. `-`.

## 3. Three Variants: Basic, URL-Safe, and MIME

| Criterion | Basic | URL-safe | MIME |
|---|---|---|---|
| Encoder factory | `Base64.getEncoder()` | `Base64.getUrlEncoder()` | `Base64.getMimeEncoder()` |
| Decoder factory | `Base64.getDecoder()` | `Base64.getUrlDecoder()` | `Base64.getMimeDecoder()` |
| Character at index 62 | + | - | + |
| Character at index 63 | / | _ | / |
| Default padding | = when needed | = when needed | = when needed |
| Encoder adds line breaks | No | No | Max 76 chars/line, CRLF |
| Decoder accepts non-alphabet chars | No | No | Ignores non-alphabet chars |
| Common uses | Strings/binary over protocols allowing +/ | URL components, filenames, Base64URL tokens | MIME/email bodies, multi-line long data |

**Note:** Basic and URL-safe decoders differ in alphabet, so both can decode a string that uses only shared characters `A-Z`, `a-z`, `0-9`. Once variant-specific characters `+/` or `-_` appear, **you cannot interchange decoders**.

### Choose the Variant by Protocol, Not by Inspecting a String

- An API specifying standard RFC 4648 Base64: use Basic.
- A protocol specifying unpadded Base64URL: use `Base64.getUrlEncoder().withoutPadding()`.
- A MIME email body: use MIME, handling lines and CRLF per spec.
- When data comes from external sources, **do not guess** by trying every decoder and accepting whichever succeeds; doing so creates input ambiguity and hides malformed characters.
- For security-critical data, validate format and canonical representation against the applicable standard.

## 4. Core API: Encoder and Decoder

~~~java
// Snippet: requires import java.util.Base64.
Base64.Encoder encoder = Base64.getEncoder();
Base64.Decoder decoder = Base64.getDecoder();

byte[] bytes = new byte[]{1, 2, 3};
String text = encoder.encodeToString(bytes);
byte[] restored = decoder.decode(text);
~~~

- `Base64.Encoder.encode(byte[])` returns a `byte[]` holding the Base64 characters as bytes.
- `Base64.Encoder.encodeToString(byte[])` returns a `String` using the scheme's ASCII character set.
- `Base64.Decoder.decode(String)` returns **restored `byte[]`**, without knowing whether it represents text, an image, or raw binary.
- Other overloads support `ByteBuffer`, preallocated output arrays, and `InputStream`/`OutputStream` wrappers.
- **`Base64.Encoder`/`Decoder` instances are safe to share across multiple threads** per JavaDoc. There is no need to allocate a new encoder per request to avoid races.

**Crucial charset note:** Base64 works on **bytes**, not directly on Unicode characters. When the source is a `String`, choose an explicit charset such as **`StandardCharsets.UTF_8`**; when restoring, use that exact same charset.

## 5. Complete Example 1 — Encoding and Decoding a UTF-8 String

Create the file **BasicUtf8Demo.java**:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Base64;

public class BasicUtf8Demo {
    public static void main(String[] args) {
        String original = "Xin chào Java!";
        byte[] bytes = original.getBytes(StandardCharsets.UTF_8);
        String encoded = Base64.getEncoder().encodeToString(bytes);
        String decoded = new String(
                Base64.getDecoder().decode(encoded), StandardCharsets.UTF_8);
        System.out.println("text=" + original);
        System.out.println("utf8Bytes=" + bytes.length);
        System.out.println("basic=" + encoded);
        System.out.println("decoded=" + decoded);
        System.out.println("emptyLength="
                + Base64.getEncoder().encodeToString(new byte[0]).length());
    }
}
~~~

Run:

~~~text
javac --release 17 BasicUtf8Demo.java
java BasicUtf8Demo
~~~

Exact stdout on Java 17:

~~~text
text=Xin chào Java!
utf8Bytes=15
basic=WGluIGNow6BvIEphdmEh
decoded=Xin chào Java!
emptyLength=0
~~~

**Step-by-step breakdown:**

1. The original String contains Unicode characters. UTF-8 represents it in **15 bytes**, not necessarily matching visible character count.
2. `getEncoder()` encodes those exact **15 UTF-8 bytes** into an ASCII Base64 string.
3. `getDecoder().decode(encoded)` recovers a `byte[]` identical to the original `byte[]`.
4. `new String(..., UTF_8)` uses the matching charset to restore accented Vietnamese text.
5. An empty byte array encodes to an empty string, never producing `=`.
6. Do not call `new String(rawBytes)` without a charset, as platform default charsets historically varied by environment and cannot be relied on as a stable cross-JDK contract.

**When should you NOT call `new String` after decoding?** If `byte[]` represents PNG, PDF, ZIP, a serialized protocol message, or arbitrary binary data, keep `byte[]` and pass it to the appropriate format handler. Forcing arbitrary bytes into a UTF-8 `String` can insert replacement characters and corrupt data if re-encoded.

### Encoding/Decoding a String Does Not Encode Text Automatically

~~~java
// Snippet.
byte[] utf8 = input.getBytes(StandardCharsets.UTF_8);
String base64 = Base64.getEncoder().encodeToString(utf8);
String output = new String(Base64.getDecoder().decode(base64),
                           StandardCharsets.UTF_8);
~~~

`input` is the application's source `String`. `Base64.Encoder` **has no** API taking a `String` and assuming UTF-8; you must convert the `String` into bytes yourself. This separation is vital when interacting with systems using different charsets.

## 6. Basic Base64: The Standard Alphabet

Basic uses 64 characters:

~~~text
ABCDEFGHIJKLMNOPQRSTUVWXYZ
abcdefghijklmnopqrstuvwxyz
0123456789+/
~~~

`+` and `/` are **valid parts of standard Base64 data**, not error characters. However, they are awkward in certain URL components:

- `+` in `form-urlencoded` encoding can be interpreted as a **space**.
- `/` is commonly a **path** separator.
- `=` is the padding character, sometimes inconvenient for protocols wanting unpadded tokens.

Therefore, do not drop Basic Base64 directly into a URL path segment or filename while ignoring URL/filesystem escaping rules. You can **percent-encode** a Basic value in URL context, or if the protocol specifies Base64URL, use the URL-safe variant directly.

### Why Is the Basic Decoder Strict?

`Base64.getDecoder()` rejects characters **outside the basic Base64 alphabet**, except valid trailing padding. For instance:

~~~text
"Zg=="  -> valid, byte of letter f
"Zg==\n" -> Basic decoder rejects due to extra newline
"Z!g==" -> Basic decoder rejects because ! is invalid
~~~

Do not "fix" errors by silently stripping punctuation before decoding, especially on user input or tokens. Doing so accepts off-spec data and masks transport errors.

## 7. Base64URL and the Difference Between +/ and -_

URL-safe Base64 uses the **same 6-bit-per-character idea** but substitutes:

~~~text
Basic      URL-safe
  +    ->     -
  /    ->     _
~~~

Only the last two characters differ. Letters `A-Z`/`a-z` and digits `0-9` stay identical. **`=` remains the default padding** of `Base64.getUrlEncoder()`; to omit it, call **`withoutPadding()`**.

### Matching Encoder/Decoder Pairs Are Required

~~~java
// Snippet.
String token = Base64.getUrlEncoder()
        .withoutPadding()
        .encodeToString(payloadBytes);
byte[] raw = Base64.getUrlDecoder().decode(token);
~~~

Do not use `Base64.getDecoder()` on a token containing `-` or `_`, because the Basic decoder does not recognize them as index 62/63 characters. Conversely, do not pass Basic data containing `+` or `/` to the URL-safe decoder.

**Note: URL-safe is not complete URL escaping.** It provides an alphabet avoiding `+` and `/` alongside alphanumeric characters; URL structure, query parameters, fragments, routing, and protocol requirements must still be handled properly. Above all, URL-safe Base64 **does not prove data is authenticated or signed**.

## 8. Complete Example 2 — Seeing Alphabet Differences Clearly

Create the file **AlphabetVariantsDemo.java**:

~~~java
import java.util.Arrays;
import java.util.Base64;

public class AlphabetVariantsDemo {
    public static void main(String[] args) {
        byte[] bytes = {(byte) 0xFB, (byte) 0xFF, (byte) 0xFE};
        String basic = Base64.getEncoder().encodeToString(bytes);
        String url = Base64.getUrlEncoder().encodeToString(bytes);
        System.out.println("basic=" + basic);
        System.out.println("url=" + url);
        System.out.println("urlHasPlus=" + url.contains("+"));
        System.out.println("sameDecoded="
                + Arrays.equals(Base64.getDecoder().decode(basic),
                                Base64.getUrlDecoder().decode(url)));
        try {
            Base64.getDecoder().decode(url);
        } catch (IllegalArgumentException expected) {
            System.out.println("wrongDecoder=IllegalArgumentException");
        }
    }
}
~~~

Run:

~~~text
javac --release 17 AlphabetVariantsDemo.java
java AlphabetVariantsDemo
~~~

Stdout:

~~~text
basic=+//+
url=-__-
urlHasPlus=false
sameDecoded=true
wrongDecoder=IllegalArgumentException
~~~

**Explanation:**

- The three bytes **FB FF FE** encode to `+//+` in the Basic alphabet.
- The exact same three bytes become `-__-` in the URL-safe alphabet.
- After decoding **with the matching decoder**, both byte arrays are identical.
- `getDecoder()` rejects `-_` as Basic Base64 characters and throws `IllegalArgumentException`.
- There are no leftover bytes, so no padding is needed; both outputs are 4 characters long.

**Important:** For data that happens not to trigger characters 62 or 63, both outputs can look identical. Seeing only letters and digits in a token **is not enough to conclude** whether it is Basic or URL-safe.

## 9. Padding `=`: When to Include It, When to Omit It?

Base64 represents 3 bytes with 4 characters. If the final group has fewer than 3 bytes, the standard encoder appends **`=`** to form a 4-character group.

~~~text
Remaining bytes      Padded Basic           Unpadded
1                    2 chars + ==           2 chars
2                    3 chars + =            3 chars
3                    4 chars                4 chars
~~~

Examples:

~~~text
M   -> TQ==  -> TQ
Ma  -> TWE=  -> TWE
Man -> TWFu  -> TWFu
~~~

**`=` is neither secret data nor an error.** It is simply a group-termination convention. Some protocols require padding; others, such as certain Base64URL profiles, use the unpadded form. Omit padding only when the target protocol allows or mandates it.

### Using withoutPadding() Properly

~~~java
// Snippet.
Base64.Encoder noPadding = Base64.getUrlEncoder().withoutPadding();
String text = noPadding.encodeToString(bytes);
~~~

`withoutPadding()` returns **an equivalent Encoder that omits trailing `=`**; it does not alter the alphabet, and does not turn Basic into URL-safe or MIME into Basic. For example, `Base64.getEncoder().withoutPadding()` still emits `+/` rather than `-_`.

If data length is divisible by 3, output needs no `=` anyway, so for inputs like `Man`, padded and unpadded strings are identical.

### Java Decoder Accepts Missing Trailing Padding

Per current JavaDoc, `Base64.Decoder` accepts padding but **does not require** it. When the final unit has two or three valid Base64 data characters without `=`, the decoder behaves as if the missing padding were properly supplied.

**This does not mean Java accepts any string without `=`.**

- A final group of 2 valid Base64 chars can represent 1 byte.
- A final group of 3 valid Base64 chars can represent 2 bytes.
- A **1-character** string lacks enough bits to decode any byte and is invalid.
- If **any `=` appears**, the padding count must be exact; extra or insufficient `=` characters are rejected.
- Basic and URL-safe decoders still reject characters outside their respective alphabets, even when unpadded.

### Do Not Strip All `=` Characters from Arbitrary Strings

Calling `string.replace("=", "")` can hide malformed input, especially if `=` appears mid-data or there are too many padding signs. Rather than patching strings, validate input against the **protocol's format**. When unpadded output is desired, generate it directly with **`withoutPadding()`** from the encoder.

## 10. Complete Example 3 — Padding, No Padding, and Data Errors

Create the file **PaddingValidationDemo.java**:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Base64;

public class PaddingValidationDemo {
    public static void main(String[] args) {
        for (String text : new String[]{"M", "Ma", "Man"}) {
            byte[] bytes = text.getBytes(StandardCharsets.US_ASCII);
            String padded = Base64.getEncoder().encodeToString(bytes);
            String unpadded =
                    Base64.getEncoder().withoutPadding().encodeToString(bytes);
            System.out.println(text + "=" + padded + "/" + unpadded);
        }
        System.out.println("decodeUnpadded="
                + new String(Base64.getDecoder().decode("TWE"),
                             StandardCharsets.US_ASCII));
        try {
            Base64.getDecoder().decode("TWE==");
        } catch (IllegalArgumentException expected) {
            System.out.println("badPadding=IllegalArgumentException");
        }
        try {
            Base64.getDecoder().decode("T");
        } catch (IllegalArgumentException expected) {
            System.out.println("oneCharacter=IllegalArgumentException");
        }
    }
}
~~~

Run:

~~~text
javac --release 17 PaddingValidationDemo.java
java PaddingValidationDemo
~~~

Stdout:

~~~text
M=TQ==/TQ
Ma=TWE=/TWE
Man=TWFu/TWFu
decodeUnpadded=Ma
badPadding=IllegalArgumentException
oneCharacter=IllegalArgumentException
~~~

**Explanation:**

- `M` is 1 byte, needing two `=` signs in padded form.
- `Ma` is 2 bytes, needing one `=` sign.
- `Man` is 3 bytes, needing no padding.
- `TWE` decodes to `Ma` despite missing trailing `=`; Java's Decoder permits properly formed unpadded ends.
- `TWE==` is invalid because the `=` count breaks the final-group rule.
- Single character `T` cannot reconstruct a byte, so it is invalid Base64.
- Exceptions are caught here merely to display outcomes; in real systems, errors must be logged or returned as proper client errors, not masked by returning empty strings.

### Canonical Form and Data Signatures

A decoder may accept both padded and unpadded variants, yet if a protocol mandates a **canonical representation** or computes a signature/HMAC over the encoded string, two textually different strings will produce **different signatures** even when their decoded bytes match.

Production rule: pin down the exact alphabet, padding policy, and whether alternate forms are allowed; when canonical form is required, **decode and re-encode with the standard encoder/policy, comparing against input** before accepting, alongside other protocol checks. Never treat decoder acceptance alone as proof of canonical input.

## 11. MIME Base64: Supporting Line-Wrapped Content

MIME stands for **Multipurpose Internet Mail Extensions**, a suite of standards for email content. In certain line-oriented transport environments, Base64 output must be line-wrapped.

**Base64.getMimeEncoder()** has these characteristics:

- Uses the same standard Base64 alphabet as Basic, with **`+/`** at positions 62/63.
- Output lines are at most **76 Base64 characters**.
- Line breaks use two characters: **CRLF (`\r\n`)**.
- **Does not append CRLF at the end of the output**.
- If output does not exceed 76 characters, no line breaks are inserted.
- Every full line is divided on 4-character boundaries, never splitting a Base64 group mid-way.

Hence **Basic and MIME can emit identical strings** for short inputs. The difference appears once data is long enough for MIME wrapping.

### MIME Decoder Is Intentionally Lenient

**Base64.getMimeDecoder()** ignores **characters outside the Base64 alphabet** while decoding. This handles CRLF and certain non-alphabet separators in MIME data, but also means it **can silently ignore garbage characters**, not only newlines.

Example:

~~~text
Z m 9 v (without spaces) = Zm9v -> foo
Z!m9v -> MIME decoder ignores ! and returns foo
Z!m9v -> Basic decoder rejects due to !
~~~

**Risk:** If a security API receives Base64 tokens and casually uses the MIME decoder, inputs containing garbage characters will be accepted; an attacker could craft multiple textual representations for the same bytes. Choose Basic or URL-safe decoders when contracts mandate a strict alphabet. Use MIME decoder only when **the protocol is truly MIME or a profile permitting it**.

### Configurable MIME Encoder

~~~java
// Snippet: max 12 chars per line, using LF separator.
Base64.Encoder encoder = Base64.getMimeEncoder(
        12, new byte[]{'\n'});
~~~

The API accepts **lineLength** and **lineSeparator**. Rules:

1. `lineLength` is rounded down to the **nearest multiple of 4**.
2. If the rounded result is non-positive, **no line breaks are inserted**.
3. `lineSeparator` must not contain any character from the standard Base64 alphabet; use a separator allowed by the protocol.
4. For standard MIME email, **CRLF** is specified by the standard; custom LF fits only when the receiver supports it—do not generate non-standard MIME emails arbitrarily.
5. No trailing separator is appended at the end of output, avoiding extra newlines when exact output is expected.

**Common mistake:** Passing `lineLength=10` and expecting 10 chars per line. Because 10 rounds down to 8, output wraps after at most 8 Base64 characters.

## 12. Complete Example 4 — 76-Char MIME, CRLF, and Lenient Decoder

Create the file **MimeLineDemo.java**:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.Base64;

public class MimeLineDemo {
    public static void main(String[] args) {
        byte[] sixty = new byte[60];
        Arrays.fill(sixty, (byte) 'A');
        String basic = Base64.getEncoder().encodeToString(sixty);
        String mime = Base64.getMimeEncoder().encodeToString(sixty);
        String[] lines = mime.split("\r\n", -1);
        System.out.println("basicLength=" + basic.length());
        System.out.println("mimeLength=" + mime.length());
        System.out.println("mimeLineCount=" + lines.length);
        System.out.println("mimeLineLengths="
                + lines[0].length() + "," + lines[1].length());
        System.out.println("trailingCRLF=" + mime.endsWith("\r\n"));
        System.out.println("roundTrip=" + Arrays.equals(sixty,
                Base64.getMimeDecoder().decode(mime)));

        byte[] twelve = new byte[12];
        Arrays.fill(twelve, (byte) 'A');
        String custom = Base64.getMimeEncoder(
                10, new byte[]{'\n'}).encodeToString(twelve);
        System.out.println("custom=" + custom.replace("\n", "|"));
        System.out.println("mimeLiberal="
                + new String(Base64.getMimeDecoder().decode("Z!m9v"),
                             StandardCharsets.US_ASCII));
    }
}
~~~

Run:

~~~text
javac --release 17 MimeLineDemo.java
java MimeLineDemo
~~~

Stdout:

~~~text
basicLength=80
mimeLength=82
mimeLineCount=2
mimeLineLengths=76,4
trailingCRLF=false
roundTrip=true
custom=QUFBQUFB|QUFBQUFB
mimeLiberal=foo
~~~

**Analysis:**

1. 60 bytes yield 80 Base64 characters: `60 / 3 × 4 = 80`.
2. Basic emits an 80-character string **with no line breaks**.
3. MIME inserts one CRLF between character 76 and the final 4-char group: String length is **80 + 2 = 82**.
4. MIME appends no trailing CRLF, so `trailingCRLF=false`.
5. MIME decoder skips CRLF and reconstructs the exact 60 original bytes.
6. Custom encoder with `lineLength=10` rounds down to 8; 12 bytes produce 16 Base64 chars, split **8|8** by LF (replaced with `|` when printing for readability).
7. MIME decoder skips `!` in `Z!m9v` and decodes to `foo`—helpful for MIME data yet too permissive for strict tokens.

**Output note:** The `custom` line displays `|` only because the program **replaced LF with `|` before printing**. Actual encoded data contains LF, not `|`. When a protocol needs CRLF, do not mistake this custom LF example for the default email MIME standard.

### When Can the Basic Decoder Not Read MIME Data?

A MIME string wrapped with CRLF contains newline characters **absent from the Basic alphabet**, so `Base64.getDecoder().decode(mime)` rejects it. Do not habitually strip all whitespace with regex and pass it to the Basic decoder; if the source is genuinely MIME, use the MIME decoder and validate envelope structure per protocol.

### MIME Decoder Is Not an Email Parser

`getMimeDecoder()` only decodes **the Base64 payload**. It does not parse email headers, multipart boundaries, content disposition, attachment filenames, or other MIME transfer encodings. When processing emails, use a modern MIME parser library and run the Base64 decoder only on the content part identified by the parser.

## 13. Base64 Is Always a Byte-to-Byte Mapping, Not a Charset Conversion

A byte array can hold any values from 0 to 255, including NUL, non-printable bytes, or byte sequences invalid as UTF-8. Base64 neither knows nor cares what those bytes represent.

~~~text
byte[] raw
   |             Encoder
   +-------------> Base64 String (ASCII)
                              |
                              v
                           Decoder
                              |
                              v
                         byte[] restored
~~~

When `byte[]` holds binary data, verify round-trips with **`Arrays.equals(raw,restored)`**, not by comparing two Strings constructed with an improper charset. That avoids corrupting `0x80`, `0xFF`, and `0x00` bytes through text conversion.

### Signed Java `byte` Data

In Java, `byte` is signed `[-128..127]`. Value `0xFF` prints as **`-1`** in `Arrays.toString`, yet its bit pattern is still `FF`. Base64 operates on raw bits, so `-1` in Java does not indicate corrupted data.

### Base64 Has No Checksum

If one Base64 character is altered to another character **still in the alphabet**, the decoder can output different bytes **without throwing an exception**. Thus successful decoding never proves intact content. For important files or messages, use hashes/checksums or authentication/integrity mechanisms matching required trust guarantees.

## 14. Complete Example 5 — Binary Data Round-Trip

Create the file **BinaryRoundTripDemo.java**:

~~~java
import java.util.Arrays;
import java.util.Base64;

public class BinaryRoundTripDemo {
    public static void main(String[] args) {
        byte[] raw = {0, 1, 2, 127, (byte) 128, (byte) 255};
        String encoded = Base64.getEncoder().encodeToString(raw);
        byte[] decoded = Base64.getDecoder().decode(encoded);
        System.out.println("base64=" + encoded);
        System.out.println("bytes=" + Arrays.toString(decoded));
        System.out.println("sameBytes=" + Arrays.equals(raw, decoded));
        System.out.println("byteCount=" + decoded.length);
    }
}
~~~

Run:

~~~text
javac --release 17 BinaryRoundTripDemo.java
java BinaryRoundTripDemo
~~~

Stdout:

~~~text
base64=AAECf4D/
bytes=[0, 1, 2, 127, -128, -1]
sameBytes=true
byteCount=6
~~~

**Explanation:**

- Data contains bytes 0, 1, 2, 127, 128, 255; Java prints the last two as signed decimals -128 and -1.
- `encoded` uses the Basic alphabet; `/` appears validly at the end.
- Decoder reconstructs the exact `byte[]`, and `Arrays.equals` returns true.
- Data length is 6 bytes; `encoded` is 8 characters, matching `4 × ceil(6/3)`.
- Do not convert binary data into a UTF-8 String since there is no reason to treat it as valid text.

### When Sending Files, Do Not Convert Binary to Text First

~~~java
// Snippet; input is a byte array read from a file/image.
String encoded = Base64.getEncoder().encodeToString(input);
byte[] restored = Base64.getDecoder().decode(encoded);
~~~

This fits when the protocol **requires embedding binary inside JSON text**, for example. If the transport channel supports binary directly (binary HTTP request body, multipart upload, protobuf, etc.), Base64 only inflates size and wastes CPU/memory.

## 15. Performance and Memory Costs

Suppose you have 30 MB of data. In standard Base64, text size is roughly 40 MB **before counting** String overhead, intermediate allocated arrays, objects, and JSON/HTTP envelopes. In Java, `encodeToString(byte[])` can allocate an output byte array and then construct a `String`; `decode(String)` generally allocates a restored byte array.

Options:

- **Byte array + `encodeToString`**: convenient for small/medium data when a `String` is needed.
- **`ByteBuffer`**: fits buffer-based pipelines; requires tracking `position`/`limit`.
- **`Encoder.wrap(OutputStream)` and `Decoder.wrap(InputStream)`**: sequential streaming so the entire payload need not reside in one giant `String`.
- **Do not manually concatenate individually Base64-encoded chunks** unless chunks align on 3-byte boundaries and the protocol permits such concatenation. Chunk boundaries affect padding; concatenating padded strings arbitrarily breaks decoding.
- **Cap input size** before decoding untrusted data; a huge Base64 string can allocate huge arrays and cause memory pressure or `OutOfMemoryError`.

**Prioritize protocol fit.** Do not switch to streaming for a few hundred bytes; conversely, avoid decoding giant attachments onto the heap when bounded memory is required.

## 16. Base64 Over InputStream and OutputStream

Java Base64 supports streaming via **`Encoder.wrap(OutputStream)`** and **`Decoder.wrap(InputStream)`**:

~~~java
// Snippet; streams are created by the enclosing program.
OutputStream encodedStream =
        Base64.getEncoder().wrap(destinationOutputStream);

InputStream decodedStream =
        Base64.getDecoder().wrap(encodedSourceInputStream);
~~~

- **`Encoder.wrap(OutputStream)`** creates an `OutputStream` accepting **raw source bytes** and writing Base64 characters to the destination stream.
- **`Decoder.wrap(InputStream)`** creates an `InputStream` reading **Base64 bytes** from the source stream and yielding decoded bytes to the consumer.
- `getMimeEncoder`/`getMimeDecoder` can be used to stream MIME, or `getUrlEncoder`/`getUrlDecoder` for Base64URL.
- This processes data incrementally, reducing the need to hold a massive Base64 `String` in memory.
- You still must enforce **maximum accepted data limits**: streaming does not automatically cap bytes read or decoded.

### Why Must the Encoder Wrapper Be Closed?

The encoder converts **3-byte input groups into 4-char output groups**. While streaming, 1 or 2 leftover bytes may remain ungrouped. Per JavaDoc, you must **close the encoder wrapper promptly** so it flushes remaining bytes, emits necessary padding, and closes the underlying stream.

Do not just call `flush()` and assume the Base64 message is complete; **`close()`** finalizes the wrapper. Use try-with-resources when you own the stream. Be careful that closing the wrapper **also closes the underlying stream**; if the underlying stream is framework-owned or must remain open, design ownership cleanly (non-closing wrapper or proper strategy) rather than accidentally closing connections/response streams prematurely.

### Decoder Streams and Data Errors

`Base64.Decoder.wrap(InputStream)` reads encoded data; upon encountering off-scheme content, **`read` methods can throw `IOException`** instead of the `IllegalArgumentException` typical of `decode(String)`/`decode(byte[])`. This is an important difference when building error handling. Closing the decoder wrapper also closes the underlying `InputStream`.

If network data is truncated mid-Base64-group, the decoder stream may fail at read time; merely creating the wrapper does not validate input. Consume the full stream and handle exceptions.

## 17. Complete Example 6 — Stream Encoding/Decoding

Create the file **StreamBase64Demo.java**:

~~~java
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.Base64;

public class StreamBase64Demo {
    public static void main(String[] args) throws IOException {
        String message = "Xin chào stream!";
        byte[] raw = message.getBytes(StandardCharsets.UTF_8);

        ByteArrayOutputStream encodedBuffer = new ByteArrayOutputStream();
        try (OutputStream encoded =
                     Base64.getEncoder().wrap(encodedBuffer)) {
            encoded.write(raw);
        }

        byte[] decoded;
        try (InputStream source = new ByteArrayInputStream(
                     encodedBuffer.toByteArray());
             InputStream decodedStream =
                     Base64.getDecoder().wrap(source)) {
            decoded = decodedStream.readAllBytes();
        }

        System.out.println("encoded=" + new String(
                encodedBuffer.toByteArray(), StandardCharsets.US_ASCII));
        System.out.println("decoded=" + new String(
                decoded, StandardCharsets.UTF_8));
        System.out.println("same=" +
                java.util.Arrays.equals(raw, decoded));
    }
}
~~~

Run:

~~~text
javac --release 17 StreamBase64Demo.java
java StreamBase64Demo
~~~

Stdout:

~~~text
encoded=WGluIGNow6BvIHN0cmVhbSE=
decoded=Xin chào stream!
same=true
~~~

**Explanation:**

1. The original message is UTF-8 encoded into `byte[]`.
2. The `OutputStream` returned by `Base64.getEncoder().wrap` receives raw bytes and writes Base64 bytes into `ByteArrayOutputStream`.
3. `try-with-resources` closes the wrapper; final bytes and padding are written properly.
4. `Decoder.wrap` wraps an `InputStream` holding **Base64 bytes** and yields the original bytes.
5. `readAllBytes()` is used in the demo for clean stdout verification; for very large files, copy in bounded buffers—**do not use `readAllBytes` when bounded memory is the goal**.
6. `encodedBuffer` is a `ByteArrayOutputStream` for convenience. In production, use file/socket streams or another pipeline, mindful of ownership/close and `IOException` handling.

### What If Writing in Multiple Chunks?

`Encoder.wrap` maintains internal state, so you can call **`encoded.write(chunk1)`**, **`encoded.write(chunk2)`**, etc. continuously on **the same wrapper**, then close once at the end. Do not create a fresh encoder per chunk and concatenate padded results; that places `=` signs mid-stream and causes decoders to stop or fail.

Similarly, when reading from `Base64.Decoder.wrap(InputStream)`, consumers receive `byte[]` across `read` calls; buffer boundaries need not align with 4-character Base64 group boundaries.

## 18. Base64URL in URLs, Tokens, and Filenames

The URL-safe variant replaces `+` with `-` and `/` with `_`. It contains no path or query separators by itself, making it convenient for embedding binary/UTF-8 tokens in URLs.

~~~java
// Snippet:
String text = Base64.getUrlEncoder()
        .withoutPadding()
        .encodeToString(payload.getBytes(StandardCharsets.UTF_8));
~~~

Some protocols mandate unpadded Base64URL. Tokens may carry Base64URL data segments, yet **having Base64URL format does not prove a token is signed, encrypted, or checked for expiration**.

### Do Not Use Base64URL as an Authorization Mechanism

Receiving an encoded string, decoding it into text like `uid=42&role=user`, and trusting that role directly is insecure. An attacker can trivially craft another encoded string representing `uid=42&role=admin` without any key. For sensitive claims, applications need **valid signatures/MACs**, authentication, and server-side authorization or a protocol-verified token.

### Base64URL vs. URL Encoding

| Mechanism | Purpose | Example |
|---|---|---|
| Basic Base64 | Represent bytes in ASCII, may include +/ | `getEncoder()` |
| Base64URL | Represent bytes using the -_ alphabet | `getUrlEncoder()` |
| URL percent-encoding | Escape characters within URL components | Depends on URI/URL component |
| Encryption | Keep data confidential | Keyed encryption algorithm |
| MAC / Signature | Detect tampering, authenticate origin | Agreed cryptographic mechanism |

Do not equate Base64URL with `URLEncoder.encode`. In Java, `java.net.URLEncoder` is designed for form encoding (`application/x-www-form-urlencoded`), where spaces become `+`. That rule is **completely different** from Base64URL binary encoding.

## 19. Complete Example 7 — Demonstrating Base64URL Does Not Authenticate Tokens

Create the file **UrlTokenDemo.java**:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Base64;

public class UrlTokenDemo {
    private static String encode(String text) {
        return Base64.getUrlEncoder().withoutPadding().encodeToString(
                text.getBytes(StandardCharsets.UTF_8));
    }
    private static String decode(String token) {
        return new String(Base64.getUrlDecoder().decode(token),
                StandardCharsets.UTF_8);
    }

    public static void main(String[] args) {
        String original = "uid=42&role=user";
        String token = encode(original);
        String forged = encode("uid=42&role=admin");
        System.out.println("token=" + token);
        System.out.println("hasPadding=" + token.contains("="));
        System.out.println("decoded=" + decode(token));
        System.out.println("forgedDecoded=" + decode(forged));
        System.out.println("differentTokens=" + !token.equals(forged));
    }
}
~~~

Run:

~~~text
javac --release 17 UrlTokenDemo.java
java UrlTokenDemo
~~~

Stdout:

~~~text
token=dWlkPTQyJnJvbGU9dXNlcg
hasPadding=false
decoded=uid=42&role=user
forgedDecoded=uid=42&role=admin
differentTokens=true
~~~

**Interpretation:**

1. The original payload is ASCII text, so UTF-8 keeps the corresponding bytes intact.
2. Unpadded Base64URL produces a string with characters safer for paths and filenames.
3. The decoder decodes the original payload without checking trustworthiness.
4. When the payload is changed to `role=admin` and re-encoded, a different string is trivially generated, and the decoder accepts it.
5. **Never feed client-controlled roles, permissions, or user IDs into authorization merely because they are Base64URL-encoded.** Enforce origin verification and authorization per security architecture.

### Base64URL Does Not Eliminate All Filename Risks

Even though the alphabet avoids `+` and `/`, filenames and paths still require handling length limits, collisions, case sensitivity, Unicode elsewhere, traversal in non-Base64URL inputs, and application path structure. Do not trust user-supplied filenames merely because they decode.

## 20. Less Common Overloads: ByteBuffer and Destination Arrays

Beyond `encodeToString`/`decode(String)`, the Base64 API supports avoiding intermediate `String` creation:

### ByteBuffer

~~~java
// Snippet; ByteBuffer src holds input bytes.
ByteBuffer encoded = Base64.getEncoder().encode(src);
ByteBuffer restored = Base64.getDecoder().decode(encoded);
~~~

Per JavaDoc, both methods process **remaining bytes of the source buffer**, allocate a new `ByteBuffer`, and advance **the source position to limit** upon success. Do not assume the source's position remains unchanged. If you need to reread the source, use `duplicate`/`slice` or reset `position` per policy.

When `decode(ByteBuffer)` throws `IllegalArgumentException`, JavaDoc notes the source buffer position is not advanced. However, do not extrapolate from that to assume destination-array APIs roll back partially written bytes.

### Writing Into a Preallocated Destination Byte Array

~~~java
// Snippet; dst must be large enough.
int encodedCount = Base64.getEncoder().encode(src, dst);
int decodedCount = Base64.getDecoder().decode(encodedBytes, restored);
~~~

Unlike `encode(byte[])` or `decode(byte[])`, which allocate new arrays, overloads taking `byte[] dst` require the caller to **preallocate sufficient capacity**. If the array is too small, `IllegalArgumentException` is thrown. For `Decoder.decode(src,dst)`, if input violates the scheme, JavaDoc warns **some bytes may already have been written to `dst` before the exception is thrown**. Hence never treat the destination buffer as validated data after a decode error.

### Capacity Calculation and Overflow

For standard padded Base64, output text length is `4 × ceil(n/3)`. The formula is simple for small `n`, yet if `n` is a large `int`, unchecked `int` arithmetic can overflow; use `long`/`Math.addExact` or cap input before allocating arrays. In real applications, prefer tested library APIs or streaming over manual array sizing on untrusted input.

### Shared Encoder/Decoder Usage

JavaDoc confirms **`Base64.Encoder`** and **`Base64.Decoder`** instances are thread-safe. You can hold `static final` instances when sharing a scheme/policy. Thread-safety of encoders/decoders **does not** make your `InputStream`/`OutputStream` or `byte[]` thread-safe; when multiple threads write to the same stream or buffer, you still need explicit synchronization and ownership.

## 21. Input Error Handling and Validation Policy

If input comes from an external request, determine these **before calling decode**:

1. Does the protocol specify **Basic, URL-safe, or MIME**?
2. Is padding required, forbidden, or are both accepted?
3. Are newlines or non-alphabet whitespace allowed?
4. Is canonical encoding, fixed length, prefix/header, or checksum required?
5. What are the limits on **encoded string length** and **decoded byte count**?
6. Must decoded data be **valid UTF-8**, valid JSON, within file size, and match MIME type or magic bytes?
7. Does data used for **identity, access control, or transactions** already have a separate signature/MAC, authentication, and authorization?

### Exception Classification

| Situation | Typical Exception | Handling |
|---|---|---|
| Invalid `Base64.decode(String/byte[])` | `IllegalArgumentException` | Return input error and log safely |
| Decoding into undersized `dst` | `IllegalArgumentException` | Allocate enough space or use returning overload |
| `Encoder.getMimeEncoder` with invalid `lineSeparator` | `IllegalArgumentException` | Fix separator configuration |
| `Decoder.wrap(InputStream).read` hits invalid Base64 | `IOException` | Handle stream read/format failure |
| Passing `null` to non-null API | `NullPointerException` | Enforce input contract rather than swallowing |
| Allocating array beyond JVM capacity | `OutOfMemoryError` | Cap input and prefer streaming |
| `byte[]` is not valid UTF-8 | May insert replacement chars under default String decode | Use `CharsetDecoder` with `REPORT` for strict UTF-8 |

**Never catch `OutOfMemoryError` and treat it as normal data handling.** It can leave the process unstable; enforce boundary limits and memory budgets upfront. When a protocol permits large attachments, cap bytes read and stream or store off-heap appropriately.

### Strict UTF-8 When Decoded Bytes Are Text

A subtle point: `new String(bytes, StandardCharsets.UTF_8)` can substitute replacement characters for invalid UTF-8 byte sequences rather than always throwing. If business rules require strictly valid UTF-8 **without replacements**, use `CharsetDecoder` with `CodingErrorAction.REPORT`. Never assume the Base64 Decoder validated UTF-8: it only checks **Base64 syntax** and restores bytes.

### MIME Permissiveness and Canonicalization

A message like `Z!m9v` decodes to the same bytes as `Zm9v` under the MIME decoder. If a system signs encoded text or uses the encoded string as a cache key, two inputs represent **different text strings** for identical decoded bytes. Hence for security-sensitive inputs, use the strict variant specified by the protocol, reject non-alphabet characters, and verify canonical form when needed.

**Do not turn the MIME decoder into a generic validator** for arbitrary Base64-like strings. It is designed for MIME, where ignoring non-alphabet characters is specified behavior.

## 22. Choosing the Variant for Common Scenarios

| Need | Recommended Choice | Notes |
|---|---|---|
| Compact `byte[]` as JSON String | Basic if spec requires standard | `+/ ` are valid inside JSON strings; does not URL-encode |
| Embed bytes in URL path/query per Base64URL | URL-safe, unpadded if spec requires | Provides no confidentiality or integrity |
| Base64 email attachment per MIME | MIME encoder/decoder | Standard MIME uses CRLF and line wrapping |
| Strictly decode Basic string | `getDecoder()` | Rejects whitespace and non-alphabet chars |
| Decode Base64URL | `getUrlDecoder()` | Must match protocol alphabet and padding policy |
| Decode MIME body with line breaks | `getMimeDecoder()` | Ignores many non-alphabet chars |
| Encode/Decode large files | `wrap(OutputStream/InputStream)` | Close properly, enforce size limits |
| UTF-8 text payload | `getBytes(UTF_8)`, decode then `new String(...,UTF_8)` | May need strict `CharsetDecoder` |
| Binary payload | Keep `byte[]` before and after decode | Do not force arbitrary bytes into String |
| Secret/token requiring authenticity | Base64URL is only a representation layer | Requires independent MAC/signature and authorization |

## 23. Common Mistakes

### 23.1. Treating Base64 as Encryption

Anyone with the encoded string can decode it. Never store passwords, secrets, or privileged tokens in Base64 and assume they are protected.

### 23.2. Forgetting the Charset When Encoding Strings

`String.getBytes()` without an explicit charset risks environment/JDK-dependent discrepancies; use `StandardCharsets.UTF_8` and decode with the same charset.

### 23.3. Converting Binary to String After Decoding

`byte[]` of images, archives, or binary payloads need not be valid UTF-8. `new String` can corrupt data if re-encoded.

### 23.4. Using Basic Encoder for URLs While Ignoring `+` and `/`

`+` can be treated specially in form encoding; `/` splits paths. Use URL-safe per protocol or percent-encode properly for the URL component.

### 23.5. Assuming URL-Safe Encoder Drops `=` Automatically

No. `Base64.getUrlEncoder()` includes padding by default; call `withoutPadding()` if the profile requires it.

### 23.6. Assuming Missing Padding Is Always Invalid Base64

Java's Decoder accepts 2- or 3-char unpadded final groups; it rejects 1-char groups and wrong padding counts.

### 23.7. Stripping All `=` Signs to Patch Input

Can mask malformed data or alter canonical form. Configure the encoder properly upfront and validate input per contract.

### 23.8. Using MIME Decoder as a Strict Validator

MIME ignores non-alphabet characters and can accept unwanted garbage. Use Basic/URL-safe when strictness is required.

### 23.9. Thinking MIME Encoder Inserts LF Only

Standard MIME uses CRLF, wraps at max 76 Base64 characters per line, and adds no trailing separator.

### 23.10. Expecting `lineLength=10` to Produce 10-Char Lines

Custom MIME rounds down to the nearest multiple of 4, so `length=10` yields 8-character lines.

### 23.11. Using Custom `getMimeEncoder` with a Separator Containing Base64 Characters

`lineSeparator` must not contain any Basic Base64 alphabet character; the factory throws `IllegalArgumentException`. Use standard MIME CRLF or a valid separator permitted by the profile.

### 23.12. Using Basic Decoder on Multi-Line MIME

Basic decoder rejects CRLF. Use `getMimeDecoder` when input is truly MIME; do not strip all non-alphabet chars blindly just to pass decoding.

### 23.13. Failing to Close the OutputStream Wrapper

A trailing partial group of 1–2 bytes may remain unwritten without padding. Close the wrapper timely while remembering that closing the wrapper closes the underlying stream.

### 23.14. Arbitrarily Concatenating Separately Encoded Base64 Strings

Each string may contain mid-stream padding. To stream chunks, write all chunks to one `Encoder.wrap(OutputStream)` and close once.

### 23.15. Decoding Unbounded Large Strings

`decode(String)` can allocate huge arrays. For untrusted input, cap sizes, enforce timeouts/quotas, and stream when needed.

### 23.16. Assuming Successful Decoding Proves Data Was Not Tampered With

Base64 has no checksum, signature, or authenticity check. A modified string can still be valid and decode to different bytes.

### 23.17. Forgetting to Validate UTF-8 After Base64 Decoding

Base64 decoder does not know if `byte[]` is valid UTF-8. For critical data, use `CharsetDecoder` with `REPORT` to reject malformed sequences.

### 23.18. Assuming Input Accepted by MIME Decoder Is Canonical

MIME decoder ignores non-alphabet characters, allowing multiple input strings to yield identical decoded bytes. When signing or keying caches, enforce canonicalization per policy.

### 23.19. Thinking a Base64URL Value Is Signed

Base64URL only chooses an alphabet; anyone can encode a forged payload. Authentication must verify a valid MAC/signature and enforce server-side authorization.

### 23.20. Forgetting Resource Cleanup or Confusing Exception Types

`decode(String)` throws `IllegalArgumentException`, while `Decoder.wrap(InputStream).read` can throw `IOException`. Never swallow exceptions and treat empty output as success.

### 23.21. Thinking Thread-Safe Encoder/Decoder Makes OutputStream Thread-Safe

Encoders/Decoders can be shared across threads; mutable streams or buffers provided by the application are not safe if written or repositioned concurrently.

### 23.22. Using Base64 to "Compress" Data

Base64 typically expands data by ~33%, before line breaks and envelopes. If a channel supports binary, send binary directly without Base64.

## 24. Production Readiness Checklist for Base64

- Has the protocol specified Basic, URL-safe, or MIME explicitly?
- Is padding behavior specified, and is unpadded output permitted?
- Are `getEncoder`/`getDecoder` or `getUrlEncoder`/`getUrlDecoder` matched in pairs?
- If using MIME, are CRLF and standard line length handled?
- Is a strict decoder or permissive MIME decoder chosen intentionally?
- Are length, allowed characters, and canonical form validated where needed?
- Is the source data UTF-8 `String` or binary `byte[]`?
- For critical text, is strict UTF-8 validation enforced?
- Are decoded byte limits, payload sizes, and stream resources bounded?
- Is `try-with-resources` used, with full awareness that closing the wrapper closes the underlying stream?
- If writing in chunks, is one shared encoder stream used instead of concatenating padded pieces?
- Have you avoided treating Base64 as encryption, a checksum, or authentication?
- Do tokens and privileges have independent MACs/signatures and authorization?
- Are decode exceptions, stream `IOException`s, and cleanup handled?
- Are empty input, 1/2/3 bytes, Unicode, binary `0x00`/`0xFF`, newlines, bad padding, and wrong alphabets tested?
- If using Base64 in URLs, are URL components and untrusted inputs handled properly?

## 25. Exercises and Review Questions

**Q1.** Is Base64 used for secret encryption or data representation?

*Answer:* Representing bytes as ASCII characters. Anyone can decode it; it provides no inherent security.

**Q2.** Why does `Man` become `TWFu` with no `=` signs?

*Answer:* `Man` is three bytes, filling one 24-bit group to form four Base64 characters.

**Q3.** Why does `M` need two `=` signs in padded form?

*Answer:* `M` is one byte, producing two Base64 data characters; two `=` signs pad out the four-character group.

**Q4.** On which characters do Basic and URL-safe differ?

*Answer:* Basic has `+` and `/`; URL-safe replaces them with `-` and `_`.

**Q5.** Does `getUrlEncoder()` omit padding by default?

*Answer:* No. To omit padding, call `getUrlEncoder().withoutPadding()` per protocol requirements.

**Q6.** Does Java's Decoder accept `TWE`?

*Answer:* Yes, decoding to `Ma` even without trailing `=`. However, `TWE==` has excess padding and is invalid.

**Q7.** Why cannot the single-character string `T` be decoded?

*Answer:* One Base64 character carries only 6 bits, not enough to form one data byte.

**Q8.** How does the MIME encoder differ from the Basic encoder?

*Answer:* Uses the same Basic alphabet, yet wraps lines at max 76 characters with CRLF; adds no trailing CRLF.

**Q9.** How many characters per line does custom `getMimeEncoder` with `lineLength=10` produce?

*Answer:* 8, due to rounding down to a multiple of 4.

**Q10.** Why can the MIME decoder decode `Z!m9v`?

*Answer:* It skips the non-alphabet `!` character and decodes the remaining characters to `foo`.

**Q11.** Should MIME decoder be used for tokens with strict format validation?

*Answer:* No, unless specified by the protocol. It can accept non-alphabet garbage that a strict decoder rejects.

**Q12.** Why is decoding `byte[]` alone insufficient to restore Unicode text?

*Answer:* You also need the original charset; for UTF-8 text use `new String(bytes, UTF_8)`.

**Q13.** Can byte `0xFF` print as `-1` in Java?

*Answer:* Yes, because `byte` is signed. Base64 still preserves the exact bit pattern across round-trips.

**Q14.** What problem occurs if you only `flush` without calling `close` after stream encoding?

*Answer:* The encoder may still buffer the final partial group; closing the wrapper flushes and finalizes remaining bytes per contract.

**Q15.** Why should you not concatenate Base64 strings encoded from arbitrary chunks?

*Answer:* Mid-stream padding can appear and 3-byte group boundaries break. Use a single encoder stream or split only on properly designed boundaries.

**Q16.** Can Base64URL safely grant `role=admin` to a client without a signature?

*Answer:* No. Clients can forge the payload and re-encode it. Tokens must be authenticated and authorization enforced server-side.

**Q17.** Which exception does `decode(String)` throw on error?

*Answer:* `IllegalArgumentException` on invalid Base64; stream decoders can throw `IOException` when reading malformed data.

**Q18.** Should you Base64-encode an image before upload if HTTP supports binary?

*Answer:* Not necessarily. Base64 adds size and overhead. Use it when the protocol requires text-encoded data.

**Q19.** Does a decoder accepting both padded and unpadded forms mean both are canonical?

*Answer:* No. A protocol may mandate one canonical form, requiring separate validation/normalization.

**Q20.** Can an Encoder/Decoder be shared across multiple threads?

*Answer:* Yes per JavaDoc, though mutable streams or buffers supplied by the caller still require separate concurrency management.

## 26. Maintained Official Documentation

- Oracle Java SE 25 — **java.util.Base64**, Basic/URL-safe/MIME: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Base64.html
- Oracle Java SE 25 — **Base64.Encoder**, encode/encodeToString/withoutPadding/wrap: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Base64.Encoder.html
- Oracle Java SE 25 — **Base64.Decoder**, decode, padding, and wrap: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Base64.Decoder.html
- IETF — **RFC 4648**, Base16/Base32/Base64, alphabets and padding: https://www.rfc-editor.org/rfc/rfc4648.html
- IETF — **RFC 2045**, MIME and Content-Transfer-Encoding: https://www.rfc-editor.org/rfc/rfc2045
- Oracle Java SE 25 — **StandardCharsets**, UTF-8 and US-ASCII charsets: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/StandardCharsets.html
- Oracle Java SE 25 — **CharsetDecoder**, charset error reporting: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/CharsetDecoder.html

**Conclusion:** Base64 in Java encodes **bytes** into ASCII characters without securing content. Use **Basic** for `+/` alphabet, **URL-safe** when `-_` is needed in URLs/filenames, and **MIME** for 76-character CRLF-wrapped content. Match padding to protocol rules; Java's Decoder accepts valid missing trailing padding yet rejects malformed inputs. When processing large binary payloads, use streams with proper lifecycle management; when handling untrusted tokens, validation, canonicalization, size limits, and authentication must be designed separately.
