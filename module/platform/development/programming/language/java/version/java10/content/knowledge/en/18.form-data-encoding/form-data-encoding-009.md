# Invalid Escape Sequences and `IllegalArgumentException` When Decoding Form Data

*Context: Java 10 — Form Data Encoding. This lesson uses `java.net.URLDecoder` and `URLEncoder` with the `Charset`-accepting overloads added in Java 10; behavior is cross-checked against current Java documentation and runnable Java 17+ examples. Focus: **when a `%HH` sequence is syntactically invalid**, when `IllegalArgumentException` occurs, and why invalid UTF-8 bytes are a different case.*

## 1. Quick summary

HTML form data in `application/x-www-form-urlencoded` format uses a specific escape rule:

- `+` represents **space** U+0020.
- `%HH` represents **one byte**, where `H` is an **ASCII hexadecimal digit** from `0–9`, `A–F`, or `a–f`.
- One or more consecutive percent-encoded bytes can form a Unicode character according to the specified charset, typically **UTF-8**.
- A literal percent sign appearing as normal data must be encoded as `%25`.
- A literal plus sign appearing inside a value must be encoded as `%2B`.

Example:

~~~java
String value = URLDecoder.decode("name=Lan+Anh%26Co", StandardCharsets.UTF_8);
// Result: "name=Lan Anh&Co"
~~~

On current OpenJDK implementations, syntactically invalid escapes like `"%"`, `"%A"`, `"%GG"` typically cause `URLDecoder.decode(...)` to throw **`IllegalArgumentException`**. The general Javadoc still notes that handling of illegal escape strings may be implementation-dependent: an implementation might leave an illegal string unchanged or throw an exception. Therefore, **do not claim every Java implementation is guaranteed to throw the exact same error for every invalid string**.

A very important distinction:

- `"%GG"`: **percent-escape syntax error**, because `G` is not a hex digit → on standard OpenJDK throws `IllegalArgumentException`.
- `"%C3%28"`: **valid percent-escape syntax** because `C3` and `28` are both valid hex, yet those bytes **do not form a valid UTF-8 sequence** → `URLDecoder.decode(..., UTF_8)` can return the replacement character `U+FFFD`, **not necessarily throwing `IllegalArgumentException`**.

This directly affects validation, security, HTTP 400 error handling, and testing.

## 2. Right context: form encoding, not every kind of URL

`URLDecoder` is an **HTML form** decoder; it is not a general decoder for all URI components. Full names in Java:

~~~java
java.net.URLDecoder
java.net.URLEncoder
~~~

These APIs support `application/x-www-form-urlencoded`, commonly seen in POST form bodies or query strings handled under form conventions. The semantics of the `+` character is a memorable difference:

~~~java
URLDecoder.decode("a+b", StandardCharsets.UTF_8);   // "a b"
URLDecoder.decode("a%2Bb", StandardCharsets.UTF_8); // "a+b"
~~~

In an ordinary URL path, `+` does not default to meaning a space according to `URLDecoder`'s rules. Passing a whole path, fragment, or full URL into `URLDecoder` can cause **unintended data changes**. Use the URI/framework API matching the URI component being processed; use the form decoder only for **values actually form-encoded**.

**Specifically:** a URL query string is a structure consisting of **parameter names and values**, usually with `&` and `=` as delimiters. `URLDecoder` only decodes **a string per form rules**, and does not automatically determine what is a parameter name, a value, or an actual separator.

## 3. `%HH` rules: `%` is not ordinary data

Valid forms:

~~~text
%20  -> byte 0x20  -> space in UTF-8
%2B  -> byte 0x2B  -> plus sign +
%25  -> byte 0x25  -> percent sign %
%26  -> byte 0x26  -> ampersand &
%3D  -> byte 0x3D  -> equals sign =
%C3%A9 -> bytes C3 A9 -> letter é in UTF-8
~~~

Both positions after `%` **must exist** and must be valid hex digits. Hence:

~~~text
%          Missing both hex digits
%2         Missing the second hex digit
%A         Missing the second hex digit
%GG        G is not a hex digit
%2Z        Z is not a hex digit
%Z2        Z is not a hex digit
%u0041     Not %HH syntax; %u is invalid in form encoding
~~~

**There is no `%uXXXX` escape in HTML form encoding rules.** This is easy to confuse with escapes in some programming languages or historical non-standard form handling syntaxes. To encode Unicode, convert characters into **bytes per charset**, then percent-encode each byte requiring escaping.

Example for `é` in UTF-8:

~~~text
é  -> UTF-8: C3 A9  -> %C3%A9
~~~

Do not encode as `%u00E9` and expect `URLDecoder` to understand it like a JavaScript Unicode escape.

### 3.1. Uppercase and lowercase hex

Both `%2B` and `%2b` are valid: hex digits `A–F` and `a–f` represent the same nibble value. In a system wanting canonical encoding, formatting can be standardized, yet **uppercase hex is not a requirement for valid decoding**.

### 3.2. Percent signs in data must be encoded

~~~java
var raw = "discount=20%";
var encoded = URLEncoder.encode(raw, StandardCharsets.UTF_8);
// "discount%3D20%25"
~~~

If you send `"discount=20%"` directly as a form-encoded component to decode, the trailing `%` can be seen as introducing an incomplete escape. Do not use `" " -> "+"` string replacement as an encoder: it fails to handle percent signs, plus signs, and other characters.

## 4. `URLDecoder.decode(String, Charset)` — the still-applicable Java 10 overload

With Java 10 or later, you can specify the charset explicitly with a `Charset` object:

~~~java
String decoded = URLDecoder.decode(encoded, StandardCharsets.UTF_8);
~~~

Signature:

~~~java
public static String decode(String s, Charset charset)
~~~

It is in `java.net.URLDecoder` and **declares no checked exceptions**. When an escape string is syntactically invalid and the implementation chooses to reject it, the caller can receive `IllegalArgumentException`.

Other cases:

- `s == null` → `NullPointerException`.
- `charset == null` → `NullPointerException`.
- `s` is syntactically valid yet contains bytes that do not decode validly under the charset → the method's **invalid-character replacement policy**; not identical to a percent-escape error.
- `s` is empty → result is an empty string.
- An unescaped `+` sign is still converted to a space during form decoding.

Compared to the older overload:

~~~java
URLDecoder.decode(encoded, "UTF-8");
~~~

The form accepting `String enc` still exists and can throw checked `UnsupportedEncodingException` when the encoding name is unsupported. The `Charset` form has the advantage of using compiler-recognized constants, such as `StandardCharsets.UTF_8`, and avoids looking up charset names by string.

The overload without a charset:

~~~java
URLDecoder.decode(encoded);
~~~

is **deprecated**, because results can depend on the default charset. Modern lessons should prefer the `Charset` overload, especially for protocols with a defined encoding. Do not confuse `IllegalArgumentException` from invalid percent escapes with `UnsupportedEncodingException` from the charset-name overload.

## 5. Distinguishing three issues commonly lumped together

| Scenario | Example | Meaning | Handling |
| --- | --- | --- | --- |
| **Syntactically invalid escape** | `"%GG"` | Cannot be parsed into a hex byte | On OpenJDK throws `IllegalArgumentException`; validate grammar if implementation-independent rules are needed |
| **Escape missing digits** | `"abc%"`, `"abc%4"` | A `%` is not followed by two nibbles | On OpenJDK throws `IllegalArgumentException` |
| **Valid escape, invalid charset bytes** | `"%C3%28"` using UTF-8 | Both triplets are valid, yet the byte sequence is not valid UTF-8 | `URLDecoder` may replace with `U+FFFD`; use a strict `CharsetDecoder` if rejection is required |
| **Valid escape, control byte** | `"%00"` | NUL byte is a valid percent value | Decoding can produce a control character; business validation must decide acceptance |
| **Data decoded twice** | `"%252B"` | 1st pass yields `"%2B"`, 2nd pass yields `"+"` | Decode exactly once at the form boundary; avoid double decoding |
| **Used in wrong context** | `"a+b"` as a path literal | `URLDecoder` turns `+` into a space | Do not use the form decoder for general URL paths |
| **Charset differs from source** | `"%E9"` yet using UTF-8 instead of ISO-8859-1 | Valid percent byte yet inappropriate for the given encoding | Determine charset by contract, do not guess randomly |

From the table above, `IllegalArgumentException` is not a tool for detecting **all** malformed text, nor is it a sanitizer. It handles a subset of syntax errors depending on implementation. For important input data, layered validation is required.

### 5.1. Do not treat `%00` as a malformed escape

~~~java
String value = URLDecoder.decode("%00", StandardCharsets.UTF_8);
// value contains U+0000, not an empty string.
~~~

Byte `00` is valid hexadecimal. If the application forbids control characters in filenames, tokens, product codes, or login data, it must **check after decoding**, not rely on a URLDecoder exception. The same applies to several other separator/control characters that are validly percent-encoded.

### 5.2. Do not rely on exception message contents

`IllegalArgumentException` is a useful exception type for detecting errors, yet the **error message** can differ across JDK versions/implementations. Do not write:

~~~java
if (e.getMessage().contains("hex")) {
    // Critical business decision based on the message.
}
~~~

Instead, catch the appropriate exception type, record an internal error code per policy, and return a safe message to the sender. When needing to distinguish "missing two digits" from "non-hex", use a **dedicated validator** with stable error codes.

## 6. Why isn't `%C3%28` the same as `%GG`?

Consider two inputs:

~~~text
%GG
%C3%28
~~~

With `%GG`, `GG` cannot be converted into a byte — this is an error at the **percent-escape parsing** step.

With `%C3%28`:

- `%C3` → byte `C3`.
- `%28` → byte `28` (character `(` in ASCII).
- These two bytes are not a valid UTF-8 sequence because byte `C3` requires a valid continuation byte, yet `28` is not a continuation byte.

Current Java documentation for `URLDecoder.decode(String,Charset)` states that **erroneous bytes are replaced with the Charset's replacement value**. Example:

~~~java
var decoded = URLDecoder.decode("%C3%28", StandardCharsets.UTF_8);
System.out.println(decoded.equals("\uFFFD(")); // true on the tested JDK
~~~

The character `\uFFFD` is the **Unicode Replacement Character**. The presence of this character does not always prove the input bytes were invalid: a client could send the **valid character U+FFFD itself** as `%EF%BF%BD`. Therefore, do not build a strict UTF-8 parser merely by checking `result.contains("\uFFFD")`; that approach can reject valid data.

To distinguish a corrupted UTF-8 byte sequence from a validly sent Unicode U+FFFD sequence, check the **bytes themselves** with a `CharsetDecoder` using `CodingErrorAction.REPORT`, rather than only inspecting the String result after the replacement mechanism.

## 7. Handling exceptions with `try/catch` and returning sensible input errors

A very common example at the request-receiving layer:

~~~java
static String decodeFormField(String encoded) {
    try {
        return URLDecoder.decode(encoded, StandardCharsets.UTF_8);
    } catch (IllegalArgumentException malformedEscape) {
        throw new BadRequestException("Malformed form encoding", malformedEscape);
    }
}
~~~

This is **integration pseudocode**: `BadRequestException` must be an exception defined by the framework/application to return HTTP 400; it is **not a built-in class in Java SE**. The complete standalone example below uses `IllegalArgumentException` to avoid framework dependencies.

The handling policy should include:

1. **Decode only a field that properly belongs to a form-encoding context.**
2. **Specify the Charset explicitly**, usually UTF-8.
3. **Catch `IllegalArgumentException` for invalid escapes** if the implementation throws it; do not catch broad `RuntimeException` and mask unrelated programming bugs.
4. **Validate length limits and business format**: null/blank, character range, separators, product codes, emails, etc.
5. **Decide the malformed UTF-8 policy**: accept replacement or reject. If rejection is required, use an appropriate strict decoder.
6. **Ensure no second decode** occurs after middleware/framework already decoded for you.
7. **Do not expose sensitive information in logs**; a form input may contain tokens, passwords, or personal data. Log error codes, non-sensitive locations, or masked information per policy.

For web APIs, the appropriate response is usually a client input error such as **400 Bad Request**. However, the application/framework may already parse forms and return errors before your code runs; you do not necessarily have to call URLDecoder manually in a controller.

## 8. Writing a strict validator for percent-escapes and UTF-8

When business requirements demand **rejecting** both invalid percent escapes and invalid UTF-8 bytes (instead of allowing replacement characters), two checks can be implemented:

- **Percent-escape grammar**: a `%` must be followed by exactly two **ASCII hex** digits.
- **Strict byte decoding**: use `CharsetDecoder` with `onMalformedInput(REPORT)` and `onUnmappableCharacter(REPORT)`.

The sample below illustrates a **decoder for a single form value already separated from query structure**, not replacing an entire HTTP parser or framework, and not handling charsets other than UTF-8. It preserves `+` as space and treats consecutive `%HH` groups as a UTF-8 byte sequence:

~~~java
static int asciiHex(char c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    return -1;
}

static String decodeStrictUtf8Form(String formValue) {
    if (formValue == null) {
        throw new NullPointerException("formValue");
    }
    StringBuilder text = new StringBuilder();
    for (int i = 0; i < formValue.length();) {
        char c = formValue.charAt(i);
        if (c == '+') {
            text.append(' ');
            i++;
            continue;
        }
        if (c != '%') {
            text.append(c);
            i++;
            continue;
        }

        var bytes = new ByteArrayOutputStream();
        while (i < formValue.length() && formValue.charAt(i) == '%') {
            if (i + 2 >= formValue.length()) {
                throw new IllegalArgumentException("Incomplete %HH escape");
            }
            int hi = asciiHex(formValue.charAt(i + 1));
            int lo = asciiHex(formValue.charAt(i + 2));
            if (hi < 0 || lo < 0) {
                throw new IllegalArgumentException("Non-hexadecimal %HH escape");
            }
            bytes.write((hi << 4) | lo);
            i += 3;
        }

        var decoder = StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT);
        try {
            text.append(decoder.decode(ByteBuffer.wrap(bytes.toByteArray())));
        } catch (CharacterCodingException failure) {
            throw new IllegalArgumentException("Invalid UTF-8 escape bytes", failure);
        }
    }
    return text.toString();
}
~~~

These are **two methods inside a class**, requiring imports for `ByteArrayOutputStream`, `ByteBuffer`, `StandardCharsets`, `CodingErrorAction`, `CharacterCodingException`. The runnable program in section 9 uses this exact implementation.

**Why use `asciiHex` instead of casually using `Character.digit(c,16)`?** Some methods recognize non-ASCII Unicode digits, whereas form percent-escape syntax must use **ASCII** hex digits. `asciiHex` avoids accidentally accepting hex-like characters outside percent grammar.

**Limitations of the example:** This method takes **an existing String** and demonstrates checking escape sequences; it does not parse `a=b&c=d` delimiters and does not enforce all application limits (length, control characters, canonical encoding, etc.). It preserves unescaped characters in the source String; when designing a parser receiving raw HTTP bytes, you must also properly define rules for converting raw bytes to text. If the framework already supplies pre-decoded form values, **do not decode again**.

### 8.1. Why does the decoder process consecutive escapes as one group?

One Unicode character can be represented by multiple UTF-8 bytes. Example:

~~~text
%C3%A9 -> bytes C3 A9 -> é
%E2%82%AC -> bytes E2 82 AC -> € character
%F0%9F%98%80 -> bytes F0 9F 98 80 -> a Unicode emoji
~~~

If you decode each `%HH` individually into a UTF-8 String and concatenate, leading bytes and continuation bytes will be split apart — causing errors. Therefore, consecutive escapes must be collected into one `byte[]` and decoded **once for the whole sequence**.

In production parsers, another implementation approach is receiving raw bytes directly per framework/protocol form rules and decoding the whole thing with the specified charset; this example only illustrates the principle in Java SE.

### 8.2. Do you need to write a custom decoder in every application?

**No.** With modern web frameworks, prefer the framework's standard form parser rather than assembling percent rules manually. Only write/customize a strict decoder when genuinely required, and test thoroughly (malformed input, null, invalid UTF-8, valid Unicode, length, delimiters, normalization). Avoid duplicating standard parsers with custom ones.

## 9. Complete, tested Java 17+ program

The following uses both `URLEncoder` and `URLDecoder`, illustrating valid/invalid escapes, the difference between malformed percent and malformed UTF-8, a strict decoder, double decoding, query splitting boundaries, and null inputs.

~~~java
// File: InvalidFormEscapeDemo.java
import java.io.ByteArrayOutputStream;
import java.net.URLDecoder;
import java.net.URLEncoder;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

public class InvalidFormEscapeDemo {

    static int asciiHex(char c) {
        if (c >= '0' && c <= '9') return c - '0';
        if (c >= 'A' && c <= 'F') return c - 'A' + 10;
        if (c >= 'a' && c <= 'f') return c - 'a' + 10;
        return -1;
    }

    static String decodeStrictUtf8Form(String formValue) {
        if (formValue == null) {
            throw new NullPointerException("formValue");
        }
        StringBuilder text = new StringBuilder();

        for (int i = 0; i < formValue.length();) {
            char c = formValue.charAt(i);
            if (c == '+') {
                text.append(' ');
                i++;
                continue;
            }
            if (c != '%') {
                text.append(c);
                i++;
                continue;
            }
            var encodedBytes = new ByteArrayOutputStream();
            while (i < formValue.length() && formValue.charAt(i) == '%') {
                if (i + 2 >= formValue.length()) {
                    throw new IllegalArgumentException("Incomplete %HH escape");
                }
                int high = asciiHex(formValue.charAt(i + 1));
                int low = asciiHex(formValue.charAt(i + 2));
                if (high < 0 || low < 0) {
                    throw new IllegalArgumentException("Non-hexadecimal %HH escape");
                }
                encodedBytes.write((high << 4) | low);
                i += 3;
            }

            var decoder = StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT);
            try {
                text.append(decoder.decode(ByteBuffer.wrap(
                        encodedBytes.toByteArray())));
            } catch (CharacterCodingException malformedUtf8) {
                throw new IllegalArgumentException(
                        "Invalid UTF-8 escape bytes", malformedUtf8);
            }
        }
        return text.toString();
    }

    static void checkMalformedPercent(String raw) {
        try {
            URLDecoder.decode(raw, StandardCharsets.UTF_8);
            System.out.println(raw + " -> accepted");
        } catch (IllegalArgumentException expected) {
            System.out.println(raw + " -> IllegalArgumentException");
        }
    }

    public static void main(String[] args) {
        String original = "a+b c&x=%";
        String encoded = URLEncoder.encode(original, StandardCharsets.UTF_8);
        System.out.println("encoded = " + encoded);
        System.out.println("round trip = " +
                original.equals(URLDecoder.decode(encoded, StandardCharsets.UTF_8)));
        System.out.println("form plus = " +
                URLDecoder.decode("a+b", StandardCharsets.UTF_8));
        System.out.println("escaped plus = " +
                URLDecoder.decode("a%2Bb", StandardCharsets.UTF_8));
        System.out.println("escaped percent = " +
                URLDecoder.decode("%25", StandardCharsets.UTF_8));

        for (String malformed :
                new String[] {"%", "%2", "%GG", "%2Z", "a%u0041"}) {
            checkMalformedPercent(malformed);
        }

        String invalidUtf8 = URLDecoder.decode("%C3%28", StandardCharsets.UTF_8);
        System.out.println("malformed UTF8 replaced = " +
                invalidUtf8.equals("\uFFFD("));
        System.out.println("valid replacement code point = " +
                URLDecoder.decode("%EF%BF%BD", StandardCharsets.UTF_8)
                        .equals("\uFFFD"));

        try {
            decodeStrictUtf8Form("%C3%28");
            System.out.println("strict UTF8 rejected = false");
        } catch (IllegalArgumentException expected) {
            System.out.println("strict UTF8 rejected = true");
        }
        System.out.println("strict valid = " +
                decodeStrictUtf8Form("name=Lan+Anh%26Co")
                        .equals("name=Lan Anh&Co"));

        String once = URLDecoder.decode("%253Ctag%253E", StandardCharsets.UTF_8);
        String twice = URLDecoder.decode(once, StandardCharsets.UTF_8);
        System.out.println("first decode = " + once);
        System.out.println("second decode = " + twice);

        String rawQuery = "tag=Java%26Kotlin&x=1";
        System.out.println("raw query = " + rawQuery);
        System.out.println("decoded entire query = " +
                URLDecoder.decode(rawQuery, StandardCharsets.UTF_8));

        try {
            URLDecoder.decode(null, StandardCharsets.UTF_8);
            System.out.println("null input rejected = false");
        } catch (NullPointerException expected) {
            System.out.println("null input rejected = true");
        }
    }
}
~~~

Save as `InvalidFormEscapeDemo.java` and compile with JDK 17+:

~~~bash
javac --release 17 InvalidFormEscapeDemo.java
java InvalidFormEscapeDemo
~~~

**Stdout verified when run on OpenJDK/JDK 24 (Java 17 target):**

~~~text
encoded = a%2Bb+c%26x%3D%25
round trip = true
form plus = a b
escaped plus = a+b
escaped percent = %
% -> IllegalArgumentException
%2 -> IllegalArgumentException
%GG -> IllegalArgumentException
%2Z -> IllegalArgumentException
a%u0041 -> IllegalArgumentException
malformed UTF8 replaced = true
valid replacement code point = true
strict UTF8 rejected = true
strict valid = true
first decode = %3Ctag%3E
second decode = <tag>
raw query = tag=Java%26Kotlin&x=1
decoded entire query = tag=Java&Kotlin&x=1
null input rejected = true
~~~

### 9.1. Output analysis

1. `URLEncoder.encode` converts literal plus to `%2B`, space to `+`, `&` to `%26`, `=` to `%3D`, and `%` to `%25`. Decoding with the same UTF-8 returns the exact original string.
2. `"a+b"` in a form is `"a b"`; `"a%2Bb"` returns a literal `+` sign.
3. All five strings `%`, `%2`, `%GG`, `%2Z`, and `a%u0041` cause OpenJDK to throw `IllegalArgumentException` due to percent-escapes violating grammar.
4. `%C3%28` has two valid escapes yet invalid UTF-8 bytes. The JDK decodes it to `U+FFFD` followed by `(`, so `malformed UTF8 replaced` is `true`.
5. `%EF%BF%BD` validly encodes the character `U+FFFD` itself. Thus you cannot judge malformed data merely by seeing `U+FFFD` after decoding.
6. `decodeStrictUtf8Form` uses `CodingErrorAction.REPORT` so it rejects the invalid UTF-8 byte sequence. The valid string `name=Lan+Anh%26Co` still decodes accurately.
7. Data `%253Ctag%253E` decoded once becomes `%3Ctag%3E`, decoded twice becomes `<tag>`. This illustrates why **double decoding changes data meaning**, rather than being a safe default operation.
8. Decoding **the entire** `tag=Java%26Kotlin&x=1` turns `%26` into a new `&` character, which can cause a naive downstream parser to misread parameter structure.
9. Passing `null` as input to the `Charset` overload throws `NullPointerException`, not `IllegalArgumentException`.

The `"accepted"` print branch in `checkMalformedPercent` exists to illustrate that the Javadoc leaves implementation behavior open. On the tested JDK, all malformed examples in the array print `IllegalArgumentException`; do not generalize this into an absolute guarantee for every implementation.

## 10. Query parsing principle: split structure first, decode each component

Consider raw query:

~~~text
tag=Java%26Kotlin&x=1
~~~

A correct parser must understand it as:

~~~text
Parameter name: tag
Encoded value: Java%26Kotlin
Decoded value: Java&Kotlin

Parameter name: x
Encoded value: 1
Decoded value: 1
~~~

If you decode the whole query first:

~~~java
String wrong = URLDecoder.decode(
        "tag=Java%26Kotlin&x=1",
        StandardCharsets.UTF_8
);
// "tag=Java&Kotlin&x=1"
~~~

Then splitting `wrong` on `&` will mistake the `&` belonging to the **value** for a delimiter. This is a parsing bug that can corrupt parameter count and contents.

When forced to parse a simple query manually, the principles are:

1. Use the **undecoded raw query string**.
2. Identify `&` boundaries per protocol rules; `%26` is treated as part of the encoded value, **not** a raw separator.
3. Within each parameter pair, split at the **first** separating `=` sign; remaining `=` signs inside values must be handled per contract.
4. Decode **name and value** separately in UTF-8, each **once**.
5. Define policies for duplicate parameter names, empty values, missing `=`, length, and parameter count limits.

**Do not use this example to build a production HTTP parser from scratch.** When a Web framework is available, let the framework's proven parser handle `application/x-www-form-urlencoded` and receive the decoded parameters. Different frameworks may apply different policies for malformed values; clarify the boundary and do not decode repeatedly.

## 11. Double decoding: valid input decoded multiple times changes meaning

`URLDecoder.decode` is not an idempotent function. **Idempotent** means applying it multiple times still yields the same result; the form decoder lacks that property.

~~~java
var once = URLDecoder.decode("%253Ctag%253E", StandardCharsets.UTF_8);
// "%3Ctag%3E"

var twice = URLDecoder.decode(once, StandardCharsets.UTF_8);
// "<tag>"
~~~

`%25` in the input data is an encoded percent sign itself. After the first decode, it becomes `%` in the **actual** value, which does not mean we should interpret that actual value as a new encoded string.

### 11.1. Why is this a security issue?

A system might validate input at one layer and then decode it again at a later layer, causing the initially checked input to differ from the finally used input. Special characters like `<`, `>`, `/`, `&`, `=`, or control characters can change how downstream parsers interpret the data.

Mitigations:

- Define **exactly one decoding boundary**.
- Validate based on **the value decoded exactly once**.
- Avoid passing an already decoded String to a function expecting encoded input.
- When outputting data into HTML, SQL, shell, or file paths, apply **target-context escaping/parameterization**, rather than expecting URL decoding to make data "safe".

`IllegalArgumentException` for malformed strings does not prevent double decoding because `%253C...` is completely grammatically valid. These two bugs belong to two different layers.

## 12. Charset correctness and Unicode data

A percent-escaped byte can only be interpreted as a character when the encoding is known. For modern forms, UTF-8 is typically the right choice; however, you must follow the specific contract of the communicating system.

Example:

~~~text
%C3%A9 -> bytes C3 A9 -> é (UTF-8)
%E2%82%AC -> bytes E2 82 AC -> € (UTF-8)
%F0%9F%98%80 -> bytes F0 9F 98 80 -> emoji (UTF-8)
~~~

In UTF-8, one Unicode character may need multiple bytes. Thus, having hex-valid `%HH` escapes does not guarantee the decoded result is valid Unicode. If bytes are truncated or scrambled out of order, a strict decoder can report an error.

### 12.1. Do not arbitrarily switch charsets to "make errors disappear"

If source bytes are defined as UTF-8 yet contain invalid bytes, an application should not try every charset until it gets readable-looking text and accept it. Doing so creates interpretation discrepancies between services and corrupts data.

Rather:

- Define and document the charset at the data-receiving interface.
- Require senders to comply.
- For malformed byte sequences, deliberately choose **reject** or **replace**; stay consistent across layers.
- If interoperating with a legacy source using a different charset, design an explicit conversion step with tests.

### 12.2. `null` is a different kind of error

~~~java
URLDecoder.decode(null, StandardCharsets.UTF_8); // NullPointerException
URLDecoder.decode("%20", null);                   // NullPointerException
~~~

Do not catch every `NullPointerException` and say "invalid percent escape": that can mask programming bugs passing null arguments. In request-receiving APIs, check whether required fields are present, empty, or null; only then decode/validate content.

## 13. `URLEncoder` helps avoid creating bad escapes in the first place

To convert a **raw value** into form-encoded form, use:

~~~java
String encoded = URLEncoder.encode(rawValue, StandardCharsets.UTF_8);
~~~

Do not build an encoder manually using string replacement:

~~~java
// Wrong approach, illustrating a misconception only:
String encoded = rawValue.replace(" ", "+");
~~~

The wrong approach misses at least:

- Literal plus signs `+` will be interpreted by `URLDecoder` as spaces.
- Literal percent signs `%` can create incomplete escapes.
- `&`/`=` signs can make the parser confuse names and values.
- Unicode characters must be encoded into bytes per charset and percent-encoded properly.

Right example:

~~~java
String rawValue = "a+b c&x=%";
String encoded = URLEncoder.encode(rawValue, StandardCharsets.UTF_8);
// "a%2Bb+c%26x%3D%25"

String decoded = URLDecoder.decode(encoded, StandardCharsets.UTF_8);
// "a+b c&x=%"
~~~

**Do not encode the entire query string `a=1&b=2` as a single value** when you want to preserve `&` and `=` as parameter separators. Encode names and values separately, then join pairs per format rules, or use the framework's URI/form builder.

## 14. Returning HTTP 400, system errors, and logging

When an application server receives invalid form-encoded data, three error categories must be distinguished:

| Classification | Example | Appropriate action |
| --- | --- | --- |
| Client sends malformed escape | `"user=%GG"` | Reject request or field, usually with a client error code like HTTP 400 |
| Client sends bytes in wrong encoding | `"%C3%28"` under strict UTF-8 contract | Reject when policy requires valid UTF-8, instead of silently altering data |
| Server programming/config bug | Passing `null` charset or accidental double decoding | Fix code/config; do not blame every error on bad client data |

Do not send Java stack traces out over the API to clients. Return a neutral message:

~~~text
Invalid form encoding
~~~

On the server side, log so issues can be investigated without exposing secret data. For example, avoid logging an entire string containing an access token or password just to see where the percent escape failed. When details are needed, log the categorized grammar error, request ID, and non-sensitive context.

### 14.1. "Replace" policy can hide data errors

If URLDecoder replaces malformed UTF-8 with `U+FFFD`, the request might not be rejected even though the value has been corrupted. This may be acceptable in some free-text UIs, yet unsuitable for many identifiers, authorization keys, or data requiring exact matching.

For fields requiring exactness, you should:

1. Parse percent syntax explicitly.
2. Perform strict UTF-8 decoding at the byte boundary.
3. Validate decoded data.
4. Match/store data according to a unified policy.

### 14.2. Limit data size before processing

Long encoded strings can consume excessive CPU/memory even when syntactically valid. Enforce limits at the server/framework layer: request length, field count, length of each name/value, and duplicate parameter count. This is **resource safety**, which is not solved by `IllegalArgumentException`.

## 15. Common mistakes and fixes

| Misconception | Correct understanding |
| --- | --- |
| "Any string with `%` is valid." | `%` in forms introduces `%HH`; it must have two hex digits. |
| "`%u0041` is a Unicode escape for URLDecoder." | No; form encoding uses `%HH` bytes. |
| "`%GG` is a charset error." | No; it is a syntax error before charset decoding. |
| "`%C3%28` always throws IllegalArgumentException." | No; valid percent syntax with invalid UTF-8 bytes can be replaced with U+FFFD. |
| "Seeing U+FFFD proves the input bytes were invalid." | No; U+FFFD itself can be a validly encoded Unicode character. |
| "`decode(String, Charset)` throws UnsupportedEncodingException." | No; this is the Charset overload and does not declare that checked exception. |
| "`+` in every URL is a space." | No; that is a form-decoding rule, not a general rule for URI paths. |
| "`URLDecoder` knows how many parameters a query has." | No; it decodes a String per form rules. |
| "Decoding the entire query before splitting on & is safe." | Can turn `%26` inside a value into a fake delimiter. |
| "Decoding twice always gives the same result." | Wrong; `%253C` becomes `%3C` and then `<`. |
| "Catching IllegalArgumentException is enough to protect all data." | No; post-decode validation, invalid charset bytes, control characters, and business rules still remain. |
| "`%00` is a malformed escape." | No; it is a valid hex byte that decodes to NUL. |
| "Java implementations must emit the exact same message for bad escapes." | No such guarantee; even handling of illegal strings has implementation-specific scope. |
| "You can encode yourself by replacing spaces with +." | No; `%`, `+`, `&`, `=`, and Unicode remain unhandled. |
| "Even when a framework parses it, you should call URLDecoder again." | No; easily causes double decoding. |
| "The default charset is always consistent across all JDKs." | Specify the charset explicitly per protocol; the no-charset overload is deprecated. |
| "Throwing no exception means the string is safe for SQL/HTML." | Wrong; use target-context escaping/parameterization, independent of URLDecoder. |

## 16. Practice questions and answers

### Exercise 1 — Standalone percent sign

~~~java
URLDecoder.decode("a%", StandardCharsets.UTF_8);
~~~

**Question:** On current OpenJDK, what happens?

**Answer:** Throws `IllegalArgumentException` because `%` lacks two hex digits. The general Javadoc leaves handling of malformed escapes to the implementation; do not depend on specific message text.

### Exercise 2 — Incomplete hex

~~~java
URLDecoder.decode("%2", StandardCharsets.UTF_8);
~~~

**Answer:** `IllegalArgumentException` on standard OpenJDK due to missing the second hex digit.

### Exercise 3 — Invalid hex

~~~java
URLDecoder.decode("x=%GG", StandardCharsets.UTF_8);
~~~

**Answer:** Percent syntax error because `G` is not hex. On standard OpenJDK throws `IllegalArgumentException`, not `UnsupportedEncodingException`.

### Exercise 4 — Plus sign in forms

~~~java
URLDecoder.decode("first+last", StandardCharsets.UTF_8);
URLDecoder.decode("first%2Blast", StandardCharsets.UTF_8);
~~~

**Answer:** `"first last"` and `"first+last"`, respectively. A literal plus sign must be escaped when using form encoding.

### Exercise 5 — Literal percent sign

~~~java
URLDecoder.decode("rate%25", StandardCharsets.UTF_8);
~~~

**Answer:** `"rate%"`. `%25` is byte `0x25` corresponding to `%`.

### Exercise 6 — Bad bytes yet valid percent syntax

~~~java
URLDecoder.decode("%C3%28", StandardCharsets.UTF_8);
~~~

**Answer:** Both escapes `%C3` and `%28` follow valid grammar, yet the bytes do not form valid UTF-8. The method may replace them with a replacement character. If rejection is mandatory, a strict `CharsetDecoder` is needed to process the bytes; merely catching `IllegalArgumentException` from URLDecoder is insufficient.

### Exercise 7 — Encoding a raw string

~~~java
String raw = "a+b c&x=%";
String encoded = URLEncoder.encode(raw, StandardCharsets.UTF_8);
~~~

**Answer:** `"a%2Bb+c%26x%3D%25"`; decoding once with UTF-8 returns the original raw string.

### Exercise 8 — Decoding a second time

~~~java
var once = URLDecoder.decode("%252B", StandardCharsets.UTF_8);
var twice = URLDecoder.decode(once, StandardCharsets.UTF_8);
~~~

**Answer:** `once` is `"%2B"`; `twice` is `"+"`. Two decode passes can alter the value, so do not do this when input has already been decoded by the framework.

### Exercise 9 — Escaped separator

Raw query is:

~~~text
k=a%26b&c=d
~~~

**Answer:** This has two pairs: `k` has value `a&b`, `c` has value `d`. If you decode the whole string before splitting, `%26` can be mistaken for a real delimiter.

### Exercise 10 — Null vs. malformed escape

~~~java
URLDecoder.decode(null, StandardCharsets.UTF_8);
~~~

**Answer:** `NullPointerException`, not `IllegalArgumentException`. Catching only `IllegalArgumentException` to handle malformed percent escapes does not mean null parameters are checked.

### Exercise 11 — Escape with control byte

~~~java
var value = URLDecoder.decode("%00", StandardCharsets.UTF_8);
~~~

**Answer:** `%00` has valid percent syntax and can decode into a NUL character. If the data field must not contain control characters, validation after decoding is required.

### Exercise 12 — Implementation constraints

**Question:** Should you write a portability test requiring **every Java implementation** to throw `IllegalArgumentException` for `"%GG"`?

**Answer:** No. The Javadoc allows differences in handling illegal strings; if you need the exact same rejection policy across all environments, write a dedicated percent grammar validator or use a parser with an explicit strict contract.

### Exercise 13 — Valid replacement character

~~~java
URLDecoder.decode("%EF%BF%BD", StandardCharsets.UTF_8);
~~~

**Answer:** It decodes to `U+FFFD` from a **valid** UTF-8 byte sequence. You cannot treat every String containing the replacement character as definitive proof of invalid input.

### Exercise 14 — Wrong context

A path actually contains a plus sign `/docs/C++`. Should you call URLDecoder on the whole path?

**Answer:** No. Plus is a literal character in paths under appropriate URI rules; `URLDecoder` belongs to form encoding and converts `+` to a space. Use a URI/path parser or framework API handling the proper component.

### Exercise 15 — Charset

A system specifies all forms are UTF-8 encoded, yet a client sends an invalid byte sequence. Should you try ISO-8859-1 and accept it if it looks like letters?

**Answer:** No. Adhere to the agreed charset and defined strict/replacement policy. Guessing charsets causes interpretation discrepancies and can corrupt identifiers.

## 17. Checklist for reviewing form decoding code

- [ ] Does the input **actually** use `application/x-www-form-urlencoded`?
- [ ] Have you identified which point in the framework/transport **already decoded** to avoid double decoding?
- [ ] Is the `decode(String, Charset)` overload used and the charset explicitly specified?
- [ ] Are malformed `%HH` distinguished from malformed charset bytes?
- [ ] Is there percent syntax validation requiring two **ASCII hex** digits when business rules need portable rejection?
- [ ] If input must be valid UTF-8, is strict decoding used instead of default replacement?
- [ ] Are `+`, `%2B`, `%20`, and `%25` tested properly?
- [ ] Are cases `%`, `%2`, `%GG`, `%2Z`, `%u0041` tested?
- [ ] Is multi-byte Unicode like `%C3%A9`, `%E2%82%AC`, `%F0%9F%98%80` tested?
- [ ] Is validly encoded `U+FFFD` tested, without confusing it with malformed UTF-8?
- [ ] Are `null`, empty strings, and field length requirements handled?
- [ ] Are query names and values split properly **before decoding each component**?
- [ ] Are duplicate parameter names, empty values, or missing `=` defined?
- [ ] Are control characters or invalid business separators rejected after decoding?
- [ ] Are appropriate client errors returned instead of turning every bad input into a 500 system error?
- [ ] Is logging sensitive form data avoided?
- [ ] Is URL/HTML/SQL/path escaping used per **target context** after parsing?
- [ ] Are request length, parameter count, and resources used for decoding bounded?
- [ ] Is depending on `IllegalArgumentException` messages or specific internal error orderings avoided?
- [ ] Are boundaries between **URI path**, **raw query**, and **form body** established?

## 18. Applicable official documentation

- [Java SE API — `URLDecoder`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/URLDecoder.html): `+` and `%HH` rules, `decode(String, Charset)` overload (Since: 10), `IllegalArgumentException` for malformed escapes when detected by the implementation, and invalid-byte replacement policy.
- [Java SE API — `URLEncoder`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/URLEncoder.html): `encode(String, Charset)` (Since: 10), how to convert raw data to `application/x-www-form-urlencoded`.
- [Java SE 10 API — `URLDecoder`](https://docs.oracle.com/javase/10/docs/api/java/net/URLDecoder.html): confirms the Charset-accepting API appeared in Java 10.
- [Java SE API — `CharsetDecoder`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/CharsetDecoder.html): strict byte decoding and policies for handling malformed input/unmappable characters.
- [Java SE API — `CodingErrorAction`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/CodingErrorAction.html): `REPORT`, `REPLACE`, and `IGNORE`.
- [Java SE API — `StandardCharsets`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/StandardCharsets.html): `UTF_8` charset constant and standard options.
- [Java SE API — `URI`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/URI.html): distinguishing URI components and working with raw/decoded components; not identical to a form decoder.
- [Java SE API — `IllegalArgumentException`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/IllegalArgumentException.html): unchecked exception type used to report invalid arguments, distinct from `NullPointerException`.
- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): modern default charset context; nevertheless still specify charset explicitly at form/protocol boundaries.

**Final takeaway:** In form data, `%` only introduces a `%HH` escape with two hex digits; escapes missing or having invalid digits can cause `URLDecoder` to throw `IllegalArgumentException` on OpenJDK. However, **grammatically valid** percent-encoded bytes can still form invalid UTF-8 and get replaced with `U+FFFD`. Decode exactly once, at the proper form boundary, with an explicit charset; if the application needs a strict policy, validate **both percent grammar and charset bytes** and then validate business data after decoding.
