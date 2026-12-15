# Unicode Input and Choosing UTF-8 When Encoding Form Data (Java 10+)

## 1. The problem: Unicode cannot be sent as-is in an `application/x-www-form-urlencoded` string

When a form, HTTP query, or parameter contains usernames, Vietnamese text, Asian characters, or emojis, a Java application needs to turn **Unicode text data** into an encoded format suitable for the protocol. For the **`application/x-www-form-urlencoded`** format, the two standard methods are:

~~~java
URLEncoder.encode(String input, Charset charset);
URLDecoder.decode(String encoded, Charset charset);
~~~

These two overloads directly accepting a `Charset` have existed since **Java 10** and remain the standard API in modern Java. The readable approach that avoids machine-configuration dependence and is recommended for modern form data is:

~~~java
import java.net.URLEncoder;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;

// Example inside a method:
String original = "Café Việt";
String encoded = URLEncoder.encode(
        original, StandardCharsets.UTF_8);
String decoded = URLDecoder.decode(
        encoded, StandardCharsets.UTF_8);
~~~

With the data above:

~~~text
original: Café Việt
encoded : Caf%C3%A9+Vi%E1%BB%87t
decoded : Café Việt
~~~

**Key point to understand:** `URLEncoder` **does not convert one Unicode character into one `%XXXX` code by code point**. It first uses the **charset** to convert characters needing escaping into **bytes**, then represents **each byte** as `%HH` (two hexadecimal digits). With UTF-8, one Unicode character can produce **one to four bytes**.

Choosing UTF-8 consistently on both the **encoding side and decoding side** preserves Vietnamese and many other languages when the input Unicode data is valid.

## 2. What is form encoding?

The full name `application/x-www-form-urlencoded` is a format representing **name–value pairs** in a form. For Java's `URLEncoder`, the basic rules are:

| Input data | Result | Explanation |
| --- | --- | --- |
| ASCII letters `A–Z`, `a–z` | Unchanged | In the safe group |
| Digits `0–9` | Unchanged | In the safe group |
| `.`, `-`, `*`, `_` | Unchanged | Safe symbols according to `URLEncoder` |
| Regular space `" "` | `+` | Specific rule of the form format |
| Literal plus sign `+` | `%2B` | So it is not confused with a space when decoding |
| `&` sign | `%26` | Not confused with the parameter separator |
| `=` sign | `%3D` | Not confused with the name and value separator |
| Letter `é` in UTF-8 | `%C3%A9` | Two UTF-8 bytes: `C3 A9` |
| Letter `ệ` in UTF-8 | `%E1%BB%87` | Three UTF-8 bytes: `E1 BB 87` |
| Emoji 🙂 in UTF-8 | `%F0%9F%99%82` | Four UTF-8 bytes |

Bytes are represented in `%HH` form, where `HH` is the hex value. `URLEncoder` keeps the safe character group and turns unsafe characters into appropriate escape sequences.

**Not every character gets turned into an escape.** For instance, `a` and `1` are kept unchanged; space is changed to `+`; while `é` must go through UTF-8 encoding into two bytes before being written as two `%HH` sequences.

**Do not confuse with encoding an entire URL.** `URLEncoder` is designed for **form component values/names**, not as a tool to turn an entire `https://host/path?x=...` into a valid URL.

## 3. Java 10 API: passing a `Charset` object instead of a string name

Full signatures worth remembering:

~~~java
public static String encode(String s, Charset charset);
public static String decode(String s, Charset charset);
~~~

These are **signatures from the `java.net` library**, not methods you need to implement yourself.

Required imports:

~~~java
import java.net.URLEncoder;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
~~~

### Encoding Unicode into form data

~~~java
String name = "Café Việt";

String parameterValue =
        URLEncoder.encode(name, StandardCharsets.UTF_8);

System.out.println(parameterValue);
// Caf%C3%A9+Vi%E1%BB%87t
~~~

### Decoding properly with the same charset

~~~java
String recovered =
        URLDecoder.decode(parameterValue, StandardCharsets.UTF_8);

System.out.println(recovered.equals(name)); // true
~~~

**Why use `StandardCharsets.UTF_8`?**

1. The charset is explicitly stated right in the code.
2. Independent of the operating system/JVM default charset.
3. Full support for valid Unicode code points.
4. No need to type charset names manually and look up names every time.
5. The two `Charset` overloads **do not declare checked `UnsupportedEncodingException`**, unlike overloads accepting a `String` charset name.

### Comparing commonly seen APIs

| Call | Characteristics | Usage |
| --- | --- | --- |
| `URLEncoder.encode(s, StandardCharsets.UTF_8)` | Java 10+, explicit charset, no checked charset-name exception | **Prefer** |
| `URLDecoder.decode(s, StandardCharsets.UTF_8)` | Java 10+, decodes with the same charset | **Prefer** |
| `URLEncoder.encode(s, "UTF-8")` | Still valid API, uses `String` charset name; declares `UnsupportedEncodingException` | Use when legacy API compatibility is required |
| `URLEncoder.encode(s)` | Uses default charset, **deprecated** | **Do not choose for new code** |
| `URLDecoder.decode(s)` | Uses default charset, **deprecated** | **Do not choose for new code** |

The fact that the default charset is often UTF-8 in newer Java versions per JEP 400 **is not a reason to omit the charset parameter** when data requires an explicit exchange contract. Java code may run under many configurations, or need to communicate with systems standardized on UTF-8.

## 4. Step-by-step conversion of `"Café Việt"` to `Caf%C3%A9+Vi%E1%BB%87t`

Split the string character by character:

~~~text
C  a  f  é     V  i  ệ  t
~~~

The ASCII letters `C`, `a`, `f`, `V`, `i`, and `t` belong to `URLEncoder`'s safe set and are preserved. The space in the middle is converted to `+`.

The two accented letters must become bytes in UTF-8:

| Character | Unicode code point | UTF-8 bytes | Form representation |
| --- | --- | --- | --- |
| `é` | U+00E9 | `C3 A9` | `%C3%A9` |
| `ệ` | U+1EC7 | `E1 BB 87` | `%E1%BB%87` |

After concatenating in order:

~~~text
Caf%C3%A9+Vi%E1%BB%87t
~~~

When the receiver calls `URLDecoder.decode(..., UTF_8)`:

1. `+` is interpreted as a space.
2. `%C3%A9` returns to two bytes `C3 A9`, which UTF-8 decodes to `é`.
3. `%E1%BB%87` returns to three bytes `E1 BB 87`, which UTF-8 decodes to `ệ`.
4. Safe ASCII letters remain unchanged.

The result is **`"Café Việt"`**, without losing accents.

**Different counting units:**

~~~java
String name = "Caf\u00E9 Vi\u1EC7t";

System.out.println(name.length()); // 9 UTF-16 units
System.out.println(
        name.getBytes(StandardCharsets.UTF_8).length); // 12 bytes
~~~

The string has 9 UTF-16 `char` units yet 12 UTF-8 bytes. The character count in the form-encoded string differs again, because **each escaped byte occupies three ASCII characters** in the resulting string.

## 5. Emoji and supplementary Unicode characters: four UTF-8 bytes

Unicode characters outside the Basic Multilingual Plane (BMP) are represented by **two UTF-16 `char` units** in a Java `String`. For example, emoji 🙂 is U+1F642, UTF-8 encoded as **`F0 9F 99 82`**.

You can construct an emoji from its code point so Java source does not rely on editor symbol display:

~~~java
String smile = new String(Character.toChars(0x1F642));
String input = "A" + smile + "B";

String encoded =
        URLEncoder.encode(input, StandardCharsets.UTF_8);

System.out.println(encoded); // A%F0%9F%99%82B
~~~

Compare:

~~~java
System.out.println(input.length()); // 4 UTF-16 units

System.out.println(
        input.codePointCount(0, input.length())); // 3 code points

System.out.println(
        input.getBytes(StandardCharsets.UTF_8).length); // 6 bytes
~~~

`A` and `B` take two ASCII bytes; the emoji in the middle takes four UTF-8 bytes. Therefore the encoded data will contain **four `%HH` escapes** for the emoji, not a single `%1F642` escape.

**Do not loop over each `char` and encode individually** if you want valid Unicode conversion: a surrogate pair must be processed together as one code point. `URLEncoder.encode(String, UTF_8)` handles using the charset for you.

### What if the string contains invalid surrogates?

The current `URLEncoder.encode(String, Charset)` specification states that **malformed input** or characters unrepresentable by the selected charset will be replaced with the `Charset`'s replacement value. Thus, do not promise round-trip preservation for a string with **corrupt surrogates** or using a charset that does not support those characters.

UTF-8 supports valid Unicode much more broadly than single-byte encodings like ISO-8859-1, yet **UTF-8 does not fix Unicode data that was already corrupted before encoding**. If the application needs to reject malformed data instead of replacing it, build an intentional validation pipeline and error policy.

## 6. Spaces, plus signs, `&`, and `=` in form data

With input:

~~~java
String input = "a b+c&d=é";

String encoded =
        URLEncoder.encode(input, StandardCharsets.UTF_8);

System.out.println(encoded);
// a+b%2Bc%26d%3D%C3%A9
~~~

Breakdown:

| Original component | Encoded component |
| --- | --- |
| `a` | `a` |
| Space | `+` |
| `b` | `b` |
| Literal plus `+` | `%2B` |
| `c` | `c` |
| Ampersand `&` | `%26` |
| `d` | `d` |
| Equals `=` | `%3D` |
| `é` | `%C3%A9` |

When decoding with `URLDecoder` using the same UTF-8:

~~~java
String restored = URLDecoder.decode(
        "a+b%2Bc%26d%3D%C3%A9",
        StandardCharsets.UTF_8);

System.out.println(restored.equals(input)); // true
~~~

**Distinguishing the `+` sign:**

- In an **encoded** string, `+` is decoded into a **space**.
- If the user types a literal plus sign, `URLEncoder` encodes it as **`%2B`**, and `URLDecoder` restores `+`.
- Do not manually replace every `+` with a space **before encoding**; let the API handle it.

This rule differs from encoding URL paths. In paths, `+` does not generally mean a space the way `application/x-www-form-urlencoded` defines it.

## 7. Constructing query parameters or form bodies properly

A form string can consist of multiple `name=value` pairs joined by `&`. When concatenating manually, **encode each name and each value separately**, while structural separators `=` and `&` are inserted afterward.

~~~java
String search = "Café Việt";
String note = "a b+c&d=é";

String query = "q="
        + URLEncoder.encode(search, StandardCharsets.UTF_8)
        + "&note="
        + URLEncoder.encode(note, StandardCharsets.UTF_8);

System.out.println(query);
// q=Caf%C3%A9+Vi%E1%BB%87t&note=a+b%2Bc%26d%3D%C3%A9
~~~

Because `&` and `=` **inside `note`'s value** have been converted to `%26` and `%3D`, they are not mistaken for parameter pair separators.

### Encode parameter names too when names have special characters

For example, an application-defined field name `"tên"`:

~~~java
String key = URLEncoder.encode("tên", StandardCharsets.UTF_8);
String value = URLEncoder.encode("An", StandardCharsets.UTF_8);

String pair = key + "=" + value;
// key is t%C3%AAn
~~~

Parameter names can also contain Unicode; encoding rules apply just as with values. Simple ASCII keys like `"q"` or `"note"` are typically kept unchanged by `URLEncoder`.

### Do not encode an entire assembled query string

Wrong:

~~~java
String query = "q=Café Việt&note=a+b";
String wronglyEncodedWholeQuery =
        URLEncoder.encode(query, StandardCharsets.UTF_8);

// Structural = and & are escaped.
// The receiver may no longer get 2 name=value pairs.
~~~

Right: encode **each data component**, and only then join `=` and `&`. If using an HTTP library supporting query/form parameters, prefer that library's parameter management API to avoid manual string concatenation and accidental double encoding.

### Attach to a URL or send via POST?

- For **queries** in a URL, the properly encoded `q=...&note=...` string can be attached to the query portion of an appropriate URL.
- For **HTTP POST with `Content-Type: application/x-www-form-urlencoded`**, the body can carry a name–value pair string with the same representation.

**Do not treat `URLEncoder` as an API to encode `/users/...` paths, `#...` fragments, userinfo, or complete URL addresses.** Each URI component has its own rules; use URI/HTTP APIs suited to the context.

## 8. Encoding on both sides must match: Unicode and mojibake errors

Suppose the sender encodes `"Café Việt"` as:

~~~text
Caf%C3%A9+Vi%E1%BB%87t
~~~

The `%HH` sequences contain **UTF-8 bytes**. If the receiver attempts to decode that string using `ISO_8859_1` instead of UTF-8, individual bytes can be interpreted as different characters. The result no longer equals the original text (*mojibake*).

~~~java
String input = "Café Việt";

String encoded = URLEncoder.encode(
        input, StandardCharsets.UTF_8);

String wrong = URLDecoder.decode(
        encoded, StandardCharsets.ISO_8859_1);

System.out.println(wrong.equals(input)); // false
~~~

**It is not enough to get the charset right only on the sending side:** the receiver, server, or request-handling framework also needs the **same UTF-8 contract**. When using HTTP, check the framework/HTTP stack's parameter decoding configuration and the proper `Content-Type` for form bodies per environment specs. Do not blindly assume every server or library reads in your desired charset in every case.

If using a charset unable to represent a character, current `URLEncoder.encode` may use a charset replacement byte instead of reproducing that character. For instance, Vietnamese letters outside ISO-8859-1 cannot be fully represented in that encoding.

**Recommendation:** in new systems using Unicode, choose UTF-8 by contract at **every step** and verify encoding/decoding with tests containing Vietnamese text, supplementary characters, and special symbols.

## 9. Unicode normalization: two identical-looking strings still have different bytes

Unicode allows some visually equivalent content to be represented by **different code point sequences**.

Example of two ways to write `é`:

- **Precomposed:** code point `U+00E9`.
- **Decomposed:** letter `e` (`U+0065`) followed by combining acute accent `U+0301`.

~~~java
String composed = "\u00E9";
String decomposed = "e\u0301";

String encodedComposed =
        URLEncoder.encode(composed, StandardCharsets.UTF_8);

String encodedDecomposed =
        URLEncoder.encode(decomposed, StandardCharsets.UTF_8);

System.out.println(encodedComposed);   // %C3%A9
System.out.println(encodedDecomposed); // e%CC%81
~~~

Two representations may look identical on screen yet **differ in code point sequence**, so they produce different UTF-8 bytes and encoded strings. `URLEncoder` **does not automatically normalize Unicode**.

If the system needs equivalent strings under normalization rules to map to a common form, normalize **before encoding**:

~~~java
import java.text.Normalizer;

String normalized =
        Normalizer.normalize(decomposed, Normalizer.Form.NFC);

String encodedNormalized =
        URLEncoder.encode(normalized, StandardCharsets.UTF_8);

System.out.println(encodedNormalized); // %C3%A9
~~~

**Important:** normalization is a **business decision**, not a mandatory step in every form. For identifiers, digital signatures, user content requiring exact code point preservation, or protocols with dedicated canonicalization rules, follow the system specification. Do not alter input arbitrarily just to make strings "look the same" when unrequested.

## 10. Complete program: Unicode, UTF-8, round-trip, and common pitfalls

Save the following program as **`FormUnicodeDemo.java`**. The code uses the `URLEncoder.encode(String, Charset)`/`URLDecoder.decode(String, Charset)` APIs from Java 10 and runs on **JDK 17+**.

~~~java
import java.net.URLEncoder;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;

public class FormUnicodeDemo {
    public static void main(String[] args) {
        var utf8 = StandardCharsets.UTF_8;

        // Use Unicode escapes so the example does not depend on the editor.
        String name = "Caf\u00E9 Vi\u1EC7t";

        String encoded = URLEncoder.encode(name, utf8);
        System.out.println("nameEncoded=" + encoded);
        System.out.println("nameRoundTrip="
                + URLDecoder.decode(encoded, utf8).equals(name));

        System.out.println("nameUtf16=" + name.length());
        System.out.println("nameUtf8Bytes="
                + name.getBytes(utf8).length);

        // Character outside BMP: one code point, two UTF-16 units,
        // four UTF-8 bytes.
        String emoji =
                "A" + new String(Character.toChars(0x1F642)) + "B";

        System.out.println("emojiEncoded="
                + URLEncoder.encode(emoji, utf8));
        System.out.println("emojiUtf16=" + emoji.length());
        System.out.println("emojiCodePoints="
                + emoji.codePointCount(0, emoji.length()));
        System.out.println("emojiRoundTrip="
                + URLDecoder.decode(
                        URLEncoder.encode(emoji, utf8), utf8)
                        .equals(emoji));

        // +, &, and = are user DATA.
        String special = "a b+c&d=\u00E9";
        String encodedSpecial = URLEncoder.encode(special, utf8);

        System.out.println("specialEncoded=" + encodedSpecial);
        System.out.println("specialRoundTrip="
                + URLDecoder.decode(encodedSpecial, utf8)
                        .equals(special));

        String query = "q=" + encoded
                + "&note=" + encodedSpecial;
        System.out.println("query=" + query);

        // Reading UTF-8 bytes as ISO-8859-1 corrupts content.
        String wrong = URLDecoder.decode(
                encoded, StandardCharsets.ISO_8859_1);

        System.out.println("charsetMismatch="
                + !wrong.equals(name));

        // Two visually equivalent Unicode representations,
        // yet initially encoded byte sequences differ.
        String composed = "\u00E9";
        String decomposed = "e\u0301";

        System.out.println("precomposed="
                + URLEncoder.encode(composed, utf8));
        System.out.println("decomposed="
                + URLEncoder.encode(decomposed, utf8));

        String normalized = Normalizer.normalize(
                decomposed, Normalizer.Form.NFC);

        System.out.println("normalizedEqual="
                + URLEncoder.encode(composed, utf8)
                        .equals(URLEncoder.encode(normalized, utf8)));

        // Do not re-encode an already encoded component.
        String once = URLEncoder.encode("a b", utf8);
        String twice = URLEncoder.encode(once, utf8);

        System.out.println("once=" + once);
        System.out.println("twice=" + twice);
        System.out.println("twiceDecodedOnce="
                + URLDecoder.decode(twice, utf8));

        // Null input argument is invalid.
        try {
            URLEncoder.encode(null, utf8);
        } catch (NullPointerException ex) {
            System.out.println("nullInput=NPE");
        }

        // Invalid % escape.
        try {
            URLDecoder.decode("%G0", utf8);
        } catch (IllegalArgumentException ex) {
            System.out.println("invalidPercent=IAE");
        }
    }
}
~~~

Run from the terminal in the directory containing the file:

~~~bash
javac -encoding UTF-8 FormUnicodeDemo.java
java FormUnicodeDemo
~~~

**`stdout` tested on JDK 24:**

~~~text
nameEncoded=Caf%C3%A9+Vi%E1%BB%87t
nameRoundTrip=true
nameUtf16=9
nameUtf8Bytes=12
emojiEncoded=A%F0%9F%99%82B
emojiUtf16=4
emojiCodePoints=3
emojiRoundTrip=true
specialEncoded=a+b%2Bc%26d%3D%C3%A9
specialRoundTrip=true
query=q=Caf%C3%A9+Vi%E1%BB%87t&note=a+b%2Bc%26d%3D%C3%A9
charsetMismatch=true
precomposed=%C3%A9
decomposed=e%CC%81
normalizedEqual=true
once=a+b
twice=a%2Bb
twiceDecodedOnce=a+b
nullInput=NPE
invalidPercent=IAE
~~~

Output analysis:

1. **`nameEncoded`:** `é` becomes two escapes, `ệ` becomes three escapes, space becomes `+`.
2. **`nameRoundTrip=true`:** consistent UTF-8 on both sides preserves valid strings.
3. **`nameUtf16=9`, `nameUtf8Bytes=12`:** Java characters and UTF-8 bytes are not the same quantity.
4. **`emojiEncoded=A%F0%9F%99%82B`:** character outside the BMP becomes four UTF-8 bytes.
5. **`emojiUtf16=4`, `emojiCodePoints=3`:** two different ways of counting Unicode.
6. **`specialEncoded`:** `+`, `&`, `=` in data are escaped, avoiding confusion with form structure.
7. **`query`:** parameter pairs are joined **after** each value has been encoded.
8. **`charsetMismatch=true`:** same bytes yet decoding with a different charset corrupts the string.
9. **`precomposed` and `decomposed`:** visually equivalent data with different code point sequences has different `%HH` representations.
10. **`normalizedEqual=true`:** an intentional NFC normalization step brings them to the same encoded form.
11. **`once`, `twice`:** double encoding turns the first pass's `+` into `%2B`; decoding once yields the first-pass encoded string, not the original data.
12. **`nullInput=NPE` and `invalidPercent=IAE`:** two distinct kinds of invalid input.

Results are printed in ASCII/boolean form so they do not depend on the console's ability to display emojis and Vietnamese characters.

## 11. Avoiding double encoding and double decoding

Suppose the original data is `"a b"`:

~~~java
String once = URLEncoder.encode(
        "a b", StandardCharsets.UTF_8); // a+b

String twice = URLEncoder.encode(
        once, StandardCharsets.UTF_8); // a%2Bb
~~~

Decoding **once** from `"a%2Bb"`:

~~~java
System.out.println(
        URLDecoder.decode(twice, StandardCharsets.UTF_8));
// a+b
~~~

This is **not** `"a b"`. The `+` in the decoded result is a literal plus sign in the string after one layer; only if a second decoding layer runs does it become a space.

**System integration risk:** a framework layer may already encode parameters automatically, while application code calls `URLEncoder` beforehand, leading to double encoding. Conversely, decoding multiple times can cause separators or special characters to appear unexpectedly after the input validation layer.

Principles:

- Know clearly whether data is in **raw Unicode** or **percent-encoded** state.
- Designate **one place responsible for encoding**, and one place responsible for decoding during request parsing.
- When an HTTP library has an API to add query parameters/form fields, pass **raw values** per the library's contract rather than assuming you must encode beforehand.
- Do not call `URLDecoder.decode` on an entire URL or a string already decoded by the framework without knowing the structure and state of the data.

## 12. Using `URLDecoder` in the right context

`URLDecoder.decode` is an **`application/x-www-form-urlencoded`** decoding operation, not a parser that splits a URL into host, path, query, and fragment.

Example:

~~~java
String encodedValue = "a+b%2Bc%26d%3D%C3%A9";

String decoded = URLDecoder.decode(
        encodedValue, StandardCharsets.UTF_8);
// a b+c&d=é
~~~

If you have a query consisting of multiple pairs, you **must determine pair boundaries before decoding values** if writing a parser yourself. Reason: an `&` entered by the user inside a value is represented as `%26`; if you decode the whole query first, `%26` becomes `&` and can be mistaken for a pair separator.

Example query:

~~~text
q=Caf%C3%A9+Vi%E1%BB%87t&note=a+b%2Bc%26d%3D%C3%A9
~~~

Correct interpretation:

- Pair `q` has decoded value `"Café Việt"`.
- Pair `note` has decoded value `"a b+c&d=é"`.

If the application needs to handle real queries with repeated keys, empty values, extra `=` signs, size limits, and malformed errors, use a reliable HTTP framework parser rather than splitting strings manually with incomplete rules.

### Do not use `URLDecoder` for all parts of a URI

Specifically, in the path `/a+b`, the `+` sign is normally understood as a literal plus sign, whereas `URLDecoder.decode("a+b", UTF_8)` turns it into `"a b"`. That is an important reason not to arbitrarily decode **URI paths** with a form-dedicated tool.

## 13. Input errors: null, malformed escapes, and invalid byte data

### `null` arguments

The two Java 10 `Charset` overloads specify:

~~~java
// The calls below illustrate errors; do not run when expecting success:
URLEncoder.encode(null, StandardCharsets.UTF_8); // NPE
URLEncoder.encode("A", null);                     // NPE
URLDecoder.decode(null, StandardCharsets.UTF_8); // NPE
URLDecoder.decode("A", null);                     // NPE
~~~

All throw `NullPointerException` because input or charset is null. If retrieving a value from a form that may be missing, define how "missing" differs from **empty string `""`**. Do not automatically turn `null` into `""` if business logic treats them differently.

### Invalid `%` escapes

Valid `%xy` sequences must have two full hex digits. For example, `"%G0"` has `G` outside the hex set.

~~~java
try {
    URLDecoder.decode("%G0", StandardCharsets.UTF_8);
} catch (IllegalArgumentException ex) {
    System.out.println("Malformed escape");
}
~~~

According to the Javadoc, the decoder can throw `IllegalArgumentException` when encountering a malformed escape; the test program on JDK 24 confirms this case. **Do not test against the exception message text** because the exact message can vary.

### Percent escapes with bytes that are not valid UTF-8

Do not confuse escape syntax errors with byte decoding errors:

- `%G0` is a **hex-syntax-invalid** escape sequence.
- `%FF` is a **syntactically valid** byte escape, yet the standalone byte `FF` is not a valid UTF-8 sequence.

Current `URLDecoder.decode(String, Charset)` specifies that **erroneous bytes** are replaced with the charset's **replacement value** during decoding. Do not promise that every syntactically valid percent sequence yields valid original Unicode.

If a protocol requires **rejecting corrupted UTF-8 byte data** instead of replacing it, use an appropriate check at the bytes/decoder layer with `CodingErrorAction.REPORT` and well-defined parsing rules. Do not rely solely on `URLDecoder` returning a `String` to conclude the original input had no errors.

## 14. UTF-8 is an encoding choice, not the entire security problem

Form encoding solves **data representation during transmission**. It is **not synonymous** with:

- Sanitizing HTML to prevent XSS.
- Preparing safe SQL statements to prevent SQL injection.
- Validating length, format, or access permissions of a parameter.
- Protecting private data from network observers.

For example, if a user enters `"<script>..."`, `URLEncoder` can percent-encode `<`/`>` to pass through a query/form safely in terms of **transmission syntax**, yet **after decoding**, the content is still user-supplied HTML/JavaScript text. When inserting into an HTML page, use **output-context escaping** (or a template API with built-in protection), not URL encoding as a substitute.

Similarly, when building SQL queries, still use **parameterized queries**. A URL-encoded or URL-decoded value does not automatically become valid/safe data.

**Encoding does not provide confidentiality.** User data in URL queries can still appear in history, logs, or monitoring systems; use appropriate transport mechanisms and API designs to avoid placing sensitive data in queries.

## 15. How to choose UTF-8 in practice

When building a request with Unicode input:

1. **Understand the source contract:** is the data already a Java `String`, or undecoded bytes? If holding bytes, decode with the right charset at the byte boundary before processing.
2. **Keep raw Unicode data** inside business logic; do not encode too early before knowing where it will be used.
3. **Choose `StandardCharsets.UTF_8` explicitly** when converting to `application/x-www-form-urlencoded`.
4. **Encode each field name/value separately**; do not encode the whole URL or encode repeatedly.
5. **Concatenate or let the HTTP library manage the structure** of name–value pairs.
6. **The receiving side uses the same UTF-8 rules**; avoid decoding again when the framework already handled it.
7. **Evaluate Unicode normalization** if the application truly needs to compare equivalent forms, and standardize on one rule across the system.
8. **Test beyond ASCII:** add Vietnamese text, emojis, spaces, `+`, `&`, `=`, combining characters, and malformed data.

### Useful minimal test cases

A good test suite verifies:

| Case | Assertion to pass |
| --- | --- |
| `"hello"` | Safe ASCII unchanged |
| `"a b"` | Space becomes `+` |
| `"a+b"` | Literal plus becomes `%2B` |
| `"Café Việt"` | `Caf%C3%A9+Vi%E1%BB%87t` |
| `"A" + 🙂 + "B"` | `A%F0%9F%99%82B` |
| `"x&y=z"` | `x%26y%3Dz` |
| Valid Unicode strings | `decode(encode(s, UTF_8), UTF_8).equals(s)` |
| Two different forms of `é` | Different escapes before normalizing; same escape after NFC |
| Decode charset other than UTF-8 | Risk of data loss/corruption |
| `null`/malformed percent escape | Exception handled per contract |
| Double encoding | Detected via `%2B`/`%25` instead of silently accepted |

For Unicode characters with malformed surrogates, strict round-trip may not hold due to encoder replacement rules, so tests must clearly define which inputs are valid under the contract.

## 16. Common mistakes

| Misconception | Why it is wrong | How to fix |
| --- | --- | --- |
| "`URLEncoder` encodes each Unicode code point into one `%HH`." | UTF-8 can use multiple bytes for one code point. | Look at UTF-8 bytes before interpreting percent encoding. |
| "Accented letters just need `%` added before the Unicode code." | `%HH` represents a **byte**, not `U+XXXX`. | Use `URLEncoder.encode(input, UTF_8)`. |
| "Spaces must always become `%20`." | For `application/x-www-form-urlencoded`, Java converts spaces to `+`. | Use the proper form rules; do not equate with URI paths. |
| "User's `+` sign stays as-is too." | The decoder interprets `+` as a space. | Encode data plus signs as `%2B`. |
| "Encode the whole `?q=...&note=...` once." | Structural `=`/`&` signs also get escaped. | Encode each key/value separately and then join. |
| "Having UTF-8 on the sender guarantees the receiver reads it right." | The receiver may use a different charset. | Establish a two-sided charset contract. |
| "Java 10 needs a `String` charset name." | The `Charset` overload has existed since Java 10. | Prefer `StandardCharsets.UTF_8`. |
| "Two letters that look the same always give the same escape." | Unicode has different code point forms. | Define normalization policy if needed. |
| "Encoding twice causes no trouble." | `%` and `+` from the previous pass get encoded again. | Encode exactly once at the transmission boundary. |
| "URL encoding prevents XSS/SQL injection." | It is only a transport representation, not output or query security. | Escape/parameterize per context. |
| "`URLDecoder` works for whole URLs/paths." | It applies form rules, especially `+` → space. | Use URI/HTTP parsers by component. |

## 17. Self-check exercises

### Exercise 1 — Spaces and plus signs

~~~java
String value = "A B+C";
String encoded = URLEncoder.encode(
        value, StandardCharsets.UTF_8);

System.out.println(encoded);
~~~

**Answer:** `A+B%2BC`. Spaces become `+`, while literal plus signs become `%2B`.

### Exercise 2 — Accented letters

~~~java
String value = "\u00E9";
System.out.println(
        URLEncoder.encode(value, StandardCharsets.UTF_8));
~~~

**Answer:** `%C3%A9`. The letter `é` is Unicode U+00E9, UTF-8 encoded into two bytes `C3 A9`.

### Exercise 3 — Emoji outside the BMP

~~~java
String face = new String(Character.toChars(0x1F642));

System.out.println(
        URLEncoder.encode(face, StandardCharsets.UTF_8));
~~~

**Answer:** `%F0%9F%99%82`. Not `%1F642`.

### Exercise 4 — True/false on Charset

You encode a field with `URLEncoder.encode(value, StandardCharsets.UTF_8)`, yet the recipient decodes with `ISO_8859_1`. Is Vietnamese text guaranteed to stay intact?

**Answer:** No. `%HH` represents UTF-8 bytes, so the recipient must decode in UTF-8. Another encoding can corrupt accented letters.

### Exercise 5 — Form data and queries

The user enters `"a&b=c"`. Should you directly concatenate `"note=" + value` to form a query?

**Answer:** No. You must encode the value separately: `note=a%26b%3Dc`. Otherwise, `&` and `=` can be interpreted by the parser as structural symbols.

### Exercise 6 — Unicode normalization

Are `"\u00E9"` and `"e\u0301"` guaranteed to yield the same `URLEncoder.encode(..., UTF_8)` result?

**Answer:** No. The results are `%C3%A9` and `e%CC%81`, respectively. Only with a normalization step per required rules can both representations be converted to the same form before encoding.

### Exercise 7 — Repeated encoding

~~~java
String original = "a b";
String once = URLEncoder.encode(
        original, StandardCharsets.UTF_8);
String twice = URLEncoder.encode(
        once, StandardCharsets.UTF_8);
~~~

**Answer:** `once` is `a+b`, `twice` is `a%2Bb`. Decoding `twice` once only yields `a+b`, without restoring `"a b"`.

### Exercise 8 — Exceptions

What errors do `URLEncoder.encode(null, UTF_8)` and `URLDecoder.decode("%G0", UTF_8)` throw respectively?

**Answer:** `NullPointerException` for null input; on standard JDK when encountering `%G0`, `IllegalArgumentException` due to invalid escape.

## 18. Summary

- **`URLEncoder.encode(String, Charset)` and `URLDecoder.decode(String, Charset)` have existed since Java 10 and remain current.**
- **Explicitly choose `StandardCharsets.UTF_8`** for Unicode form data, and ensure the receiver uses the same charset.
- Unicode strings are encoded into **bytes per charset**, then unsafe bytes become **`%HH`**. An emoji can become four escapes because UTF-8 uses four bytes.
- For `application/x-www-form-urlencoded`, **space → `+`**, while **literal plus → `%2B`**; `&` and `=` inside data must also be escaped.
- **Encode each parameter's name/value separately**, not the whole URL or an already joined string.
- **Do not encode/decode repeatedly** and do not confuse a form decoder with a URI path decoder.
- **Unicode normalization is an optional step per business contract**, not default behavior of `URLEncoder`.
- **URL encoding does not replace data validation or protections for XSS, SQL injection, or transport security.**

### Official sources

- [Java SE 26 — `URLEncoder.encode(String, Charset)`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/URLEncoder.html): safe characters, spaces, UTF-8, byte/`%HH` rules, malformed handling, overload since Java 10.
- [Java SE 26 — `URLDecoder.decode(String, Charset)`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/URLDecoder.html): `+`/`%HH` decoding rules, charsets, exceptions, overload since Java 10.
- [Java SE 26 — `StandardCharsets.UTF_8`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/StandardCharsets.html): standard UTF-8 charset.
- [Java SE 26 — `Normalizer`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/Normalizer.html): Unicode normalization per NFC and other forms.
- [OpenJDK JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): default charset context; why an explicit charset should still be passed per protocol.
