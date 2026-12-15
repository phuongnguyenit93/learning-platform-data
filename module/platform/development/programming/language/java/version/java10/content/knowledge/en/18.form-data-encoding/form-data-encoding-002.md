# `URLDecoder.decode(String, Charset)` — Explicit Form Data Decoding Since Java 10

## 1. Purpose and context

In web applications, HTML form data or query parameters sent under the **`application/x-www-form-urlencoded`** convention often contain characters like `+` and sequences starting with `%`. To convert the encoded data back into meaningful text, Java provides the method:

```java
String decoded = java.net.URLDecoder.decode(
        encoded, java.nio.charset.StandardCharsets.UTF_8);
```

The **`URLDecoder.decode(String, Charset)` overload was added in Java 10** and remains supported in current Java. It takes a `String` encoded according to the **form URL encoding** convention and a `Charset` object, and returns the decoded `String`.

Example:

```java
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;

String text = URLDecoder.decode(
        "ten=Nguy%E1%BB%85n+An", StandardCharsets.UTF_8);
System.out.println(text); // ten=Nguyễn An
```

The illustrative snippet above consists of statements inside a method with appropriate imports; the full runnable file is in section 9.

There are three things to remember right from the start:

1. **`+` is decoded as a space** in `application/x-www-form-urlencoded`. To represent a literal plus sign, the source must usually use `%2B`.
2. **`%HH` represents one byte**, where `HH` is two hex digits. Consecutive multi-byte sequences are decoded using the passed `Charset`, such as UTF-8 for Vietnamese characters.
3. **`URLDecoder` is a decoder for form data, not a general-purpose decoder for an entire URI**. Do not apply it indiscriminately to paths or complete URLs, do not decode before splitting name–value pairs, and do not automatically decode a second time.

## 2. API signature, version, and exact contract

Standard signature:

```java
public static String decode(String s, Charset charset)
```

Where:

| Component | Meaning |
| --- | --- |
| `String s` | A string encoded according to `application/x-www-form-urlencoded`. |
| `Charset charset` | The charset used to convert **bytes represented by `%HH`** into characters. |
| Return type `String` | Text after decoding escapes and converting `+` to spaces. |
| `NullPointerException` | Thrown if `s` or `charset` is `null`. |
| `IllegalArgumentException` | May occur if an invalid escape is encountered; handling of malformed strings is partly implementation-dependent. |

Java 10 has three notable overloads:

```java
// Should not be used for data exchange protocols:
URLDecoder.decode(String s)

// Available since Java 1.4, accepts charset name:
URLDecoder.decode(String s, String enc)

// Available since Java 10, directly accepts a Charset object:
URLDecoder.decode(String s, Charset charset)
```

The lines above represent **signatures and overload selection**, not Java statements that can be compiled verbatim because actual arguments are missing.

### Why prefer the `Charset` overload?

```java
String value = URLDecoder.decode(
        "caf%C3%A9", StandardCharsets.UTF_8);
```

- `StandardCharsets.UTF_8` is a standard predefined `Charset` object, requiring no lookup of the name string `"UTF-8"`.
- The `decode(String, Charset)` overload **does not declare the checked exception `UnsupportedEncodingException`**. Thus the code is easier to use and avoids `throws`/`catch` just to handle looking up a known charset.
- The charset is explicitly chosen by the caller, so the handling of escaped bytes does not depend on the **default charset**.
- When the parameter is already a `Charset` from valid configuration, it can be passed directly; when only a charset name is available, convert/validate the name beforehand using `Charset.forName` if appropriate.

Compare:

```java
String one = URLDecoder.decode(
        "caf%C3%A9", StandardCharsets.UTF_8);

// The overload accepting a String charset name can still be used,
// but has checked UnsupportedEncodingException:
String two = URLDecoder.decode("caf%C3%A9", "UTF-8");
```

Do not confuse `UnsupportedEncodingException` with `IllegalArgumentException` caused by malformed escapes: they relate to **two different kinds of errors**. With the `Charset` overload, the charset object is already provided, yet the form string can still be invalid.

## 3. Decoding mechanism by character group

`URLDecoder` does the reverse of `URLEncoder` within the scope of `application/x-www-form-urlencoded`.

### 3.1. Ordinary characters are preserved

Alphanumeric characters `a-z`, `A-Z`, `0-9` along with `.`, `-`, `*`, `_` do not need to be escaped in standard form encoding rules:

```java
System.out.println(URLDecoder.decode(
        "Java_10.File-1", StandardCharsets.UTF_8));
// Java_10.File-1
```

Do not infer from that example that any special character can be placed directly in any position of a URL. **URL/URI rules and form rules are two different contexts**.

### 3.2. Plus sign `+` means space

```java
System.out.println(URLDecoder.decode(
        "Java+10", StandardCharsets.UTF_8));
// Java 10
```

For a text value that actually contains a plus sign `a+b`, form data needs to encode the plus sign as `%2B`:

```java
System.out.println(URLDecoder.decode(
        "a%2Bb", StandardCharsets.UTF_8));
// a+b
```

Important table:

| Input form string | Decoded result |
| --- | --- |
| `a+b` | `a b` |
| `a%20b` | `a b` |
| `a%2Bb` | `a+b` |
| `%2B` | `+` |
| `%25` | `%` |
| `x%3Dy` | `x=y` |
| `a%26b` | `a&b` |

**Do not equate `+` and `%2B`**. An unescaped plus sign means *space* in form encoding; `%2B` is a byte `2B` representing a literal plus sign.

### 3.3. `%HH` escapes are bytes, not direct Unicode codes

Each `%HH` represents one byte (8 bits) with hex value `HH`. Example:

```text
caf%C3%A9
   ^^  ^^
   C3  A9 — two UTF-8 bytes encoding the letter é
```

`URLDecoder.decode("caf%C3%A9", StandardCharsets.UTF_8)` yields `"café"`.

Specifically:

- Consecutive escapes like `%C3%A9` are interpreted as **a byte sequence**, then decoded together with the charset.
- Do not interpret each escape as **a separate Java character** when it belongs to a multi-byte UTF-8 character.
- Use UTF-8 for data actually encoded in UTF-8. If the source bytes were encoded in Latin-1, they must be decoded with the actual charset.
- Hex digits can be lowercase or uppercase; for example, `%2b` and `%2B` are both valid escapes for byte `2B`.

### 3.4. UTF-8 for Vietnamese text

Example:

```java
String name = URLDecoder.decode(
        "Nguy%E1%BB%85n+An", StandardCharsets.UTF_8);

System.out.println(name); // Nguyễn An
```

The sequence `%E1%BB%85` corresponds to the three UTF-8 bytes encoding `ễ`; the `+` acts as a space. Similarly, form data for `café` is typically produced in UTF-8 as `caf%C3%A9`.

## 4. Distinguishing form decoding from general URI/URL decoding

The class name **`URLDecoder` is very misleading**. The Javadoc describes it as a utility for **HTML form decoding**, not a standard function to decode every component of a URL.

### 4.1. Do not use for the entire URL

**Wrong approach:**

```java
String url = "https://example.test/search?q=a%2Bb";
// Do not do this:
String decodedUrl = URLDecoder.decode(url, StandardCharsets.UTF_8);
```

The call above treats the entire URL as form data. If the URL has a valid `+` sign with its own meaning in a path or query that does not follow form conventions, it can be converted into a space, altering the URI's content.

**Right approach:** use `java.net.URI` to identify each component, and then use `URLDecoder` only for **values that actually follow the form encoding convention**.

### 4.2. `URI.getRawQuery()` and `URI.getQuery()` are different

```java
URI uri = URI.create(
        "https://example.test/search?q=a%2Bb");

System.out.println(uri.getRawQuery()); // q=a%2Bb
System.out.println(uri.getQuery());    // q=a+b
```

These two calls work with the **query component**:

- `getRawQuery()` preserves `%HH` escapes; this is usually the appropriate input if the application needs to split and decode **form parameters** itself.
- `getQuery()` has already decoded escaped octets according to `URI` rules. It **does not turn `+` into a space per form encoding**; in the example, the result has a literal plus sign.
- **Do not arbitrarily pass `uri.getQuery()` into `URLDecoder.decode(...)`**. Doing so can decode a **second time**, and a plus sign already restored from `%2B` will be converted into a space.

If the query does not use form encoding rules and is instead a URI component with its own convention, do not default to applying `+` → space.

### 4.3. Do not use on path segments

For a path, `+` can be a valid literal character rather than meaning a space. If:

```text
/files/a+b
```

is passed into `URLDecoder.decode(...)`, then `a+b` becomes `a b`, changing the path name. For a percent-encoded path, use **an appropriate URI path handling API**, clearly distinguishing when to keep raw form and when to decode.

Similarly, `%2F` can become `/` when decoded; if you decode **before splitting path segments**, the newly created slash can alter the structure. This is why you do not use a form decoder as a substitute for a URI parser.

## 5. When `&` and `=` are present: split pairs first, decode later

A form query typically has the structure:

```text
name=value&name2=value2
```

**Unescaped** `&` and `=` signs act as separators when the application convention applies. Conversely, `%26` and `%3D` are escaped data characters.

Example:

```text
q=caf%C3%A9+%26+th%C3%A9&tag=a%2Bb&tag=c%20d
```

After proper parsing, we want:

```text
q   = ["café & thé"]
tag = ["a+b", "c d"]
```

**Wrong approach:**

```java
String allDecoded = URLDecoder.decode(rawForm, StandardCharsets.UTF_8);
// After decoding, %26 becomes '&' so there is an extra '&' that was data.
// If we proceed to split on '&', we will split the value of q by mistake.
```

**Correct process for the common form case:**

1. Ensure the input is the **raw form/query** part, not an already decoded URL.
2. Split into pairs on **raw `&` signs**.
3. For each pair, split at the **first `=` sign** to separate name and value; subsequent `=` signs belong to the value's data if accepted by the application.
4. **Decode name and value separately** using `URLDecoder.decode(..., StandardCharsets.UTF_8)`.
5. Keep an appropriate data structure, such as `Map<String, List<String>>` if a name can have multiple values.

Do not use `Map<String,String>` with simple `put` if you must retain **multiple values for the same key**: a later pair will overwrite an earlier one. In the example above, `tag` appears twice so both `"a+b"` and `"c d"` must be stored.

### Illustrative parser snippet

```java
static Map<String, List<String>> parseForm(String rawForm) {
    Map<String, List<String>> result = new LinkedHashMap<>();

    if (rawForm.isEmpty()) {
        return result;
    }

    for (String pair : rawForm.split("&", -1)) {
        int separator = pair.indexOf('=');

        String rawKey = separator >= 0
                ? pair.substring(0, separator)
                : pair;
        String rawValue = separator >= 0
                ? pair.substring(separator + 1)
                : "";

        String key = URLDecoder.decode(
                rawKey, StandardCharsets.UTF_8);
        String value = URLDecoder.decode(
                rawValue, StandardCharsets.UTF_8);

        result.computeIfAbsent(
                key, k -> new ArrayList<>()).add(value);
    }
    return result;
}
```

This is a **method placed inside a class** with imports for `java.net.URLDecoder`, `java.nio.charset.StandardCharsets`, and the required `java.util` classes. The complete runnable program is in section 9.

**Intentional limitations:** this is an educational parser, not a complete web framework. It preserves empty names and empty pairs according to the code's rules; policies for handling `;`, request byte streams, Content-Type, maximum size, maximum parameter count, repeated names, escape errors, and special cases must be explicitly defined according to the actual protocol/framework. For production web applications, prefer the framework's proven built-in parser when appropriate.

## 6. Using `URLEncoder.encode(String, Charset)` to produce matching data

`URLDecoder` performs decoding. When you need to **create** `application/x-www-form-urlencoded` data, the symmetric API is:

```java
String encoded = java.net.URLEncoder.encode(
        value, StandardCharsets.UTF_8);
```

The `Charset`-accepting overload of `URLEncoder.encode` was also added in **Java 10**.

Example:

```java
String value = "A+B & café";

String encoded = URLEncoder.encode(
        value, StandardCharsets.UTF_8);

System.out.println(encoded);
// A%2BB+%26+caf%C3%A9

String restored = URLDecoder.decode(
        encoded, StandardCharsets.UTF_8);

System.out.println(value.equals(restored)); // true
```

Analysis:

| Character in original value | After `URLEncoder.encode` with UTF-8 | Upon `URLDecoder.decode` |
| --- | --- | --- |
| Space | `+` | Space |
| Literal plus `+` | `%2B` | Plus sign |
| Ampersand `&` | `%26` | Ampersand `&` |
| Letter `é` | `%C3%A9` | `é` |
| Letter `A` | `A` | `A` |

### Encode each key and value separately

If you need to build a form query manually:

```java
String rawKey = "search term";
String rawValue = "A+B & café";

String query = URLEncoder.encode(
        rawKey, StandardCharsets.UTF_8)
        + "="
        + URLEncoder.encode(
                rawValue, StandardCharsets.UTF_8);
```

This ensures `&` and `=` **inside the value** are escaped per form rules before concatenating the separator. **Do not use `URLEncoder.encode` to encode an entire complete URL**: it will also encode structural characters such as `:`, `/`, `?`, `&` depending on the input string context, causing the URL to lose its original structure.

When the system has its own API for constructing URIs or request/form structures, prefer that API to avoid string concatenation errors.

## 7. Charset scenarios: UTF-8, Latin-1, and malformed data

### 7.1. The charset must match the source

The data `"café"` can be encoded differently:

```text
UTF-8:       caf%C3%A9
ISO-8859-1:  caf%E9
```

Decoding correctly:

```java
String fromUtf8 = URLDecoder.decode(
        "caf%C3%A9", StandardCharsets.UTF_8);

String fromLatin1 = URLDecoder.decode(
        "caf%E9", StandardCharsets.ISO_8859_1);

System.out.println(fromUtf8.equals(fromLatin1)); // true
```

Choosing the wrong charset can corrupt text or introduce replacement characters. **Specifying UTF-8 cannot automatically fix bytes that were actually generated in another charset.**

### 7.2. Invalid bytes and replacement characters

Current Javadoc states that when bytes represented by `%HH` are invalid for the selected charset, the decoder uses the **Charset's replacement value**. For example, `%E9` is a valid Latin-1 byte for `é`, but on its own it does not form a valid UTF-8 sequence.

```java
String mistaken = URLDecoder.decode(
        "caf%E9", StandardCharsets.UTF_8);

boolean replacementSeen = mistaken.contains(
        String.valueOf((char) 0xFFFD));
```

In the example tested with the JDK, `replacementSeen` is `true` because the string contains the Unicode replacement character `U+FFFD`.

**Important:** this is different from a form string with malformed escape syntax such as `%GG` or `%2`. One is **syntactically valid escapes whose bytes do not decode into valid characters under the charset**, while the other is **syntactically invalid escapes**. The handling policies for these two cases are not the same.

If the system must not accept silently replaced bytes (for example, digitally signed data or identifiers required to remain intact), do not treat `URLDecoder.decode` as a strict UTF-8 validator. Apply strict byte/decoder validation at the trust boundary or use a library/framework with an explicit validation policy.

### 7.3. Malformed `%` data may lead to `IllegalArgumentException`

Examples of incomplete or non-hex escapes:

```text
%
%2
%GG
```

The `URLDecoder` Javadoc indicates that **an implementation may** handle illegal strings by leaving them unchanged or throwing `IllegalArgumentException`. On the JDK/OpenJDK tested in this lesson, all three strings above **throw `IllegalArgumentException`**.

```java
try {
    URLDecoder.decode("%GG", StandardCharsets.UTF_8);
} catch (IllegalArgumentException ex) {
    System.out.println("Malformed form escape");
}
```

**Do not interpret `%GG` as an ordinary character**, and do not build contracts relying on a fixed exception message string. For external input, the parser must have a clear policy: reject, log safely, and return an appropriate error; if strict compatibility across implementations is needed, validate escape syntax format before decoding.

### 7.4. `null` does not mean "empty string"

```java
String empty = URLDecoder.decode("", StandardCharsets.UTF_8);
// empty.equals("") == true
```

But:

```java
// URLDecoder.decode(null, StandardCharsets.UTF_8); // NullPointerException
// URLDecoder.decode("x", (Charset) null);           // NullPointerException
```

An empty `String` is a valid argument; a **`null` reference is invalid**. If data may be absent, handle the missing input **before calling** the decoder, instead of assuming it returns an empty string.

## 8. Security and logic bugs directly related to decoding

### 8.1. Do not decode twice

```java
String once = URLDecoder.decode(
        "a%252Bb", StandardCharsets.UTF_8);
// once = "a%2Bb"

String twice = URLDecoder.decode(
        once, StandardCharsets.UTF_8);
// twice = "a+b"
```

The `%25` is decoded to `%` on the first pass; the new sequence `%2B` becomes a valid escape on the second pass. Therefore the result **changes** when decoded twice.

A request can pass through multiple framework layers, proxies, or application code. If one layer has already decoded and a later layer decodes again, data can bypass validation checks or be interpreted as unintended separators. **Define exactly which layer is responsible for decoding once, then validate the normalized data**.

### 8.2. Do not validate an unencoded/undecoded string and assume it still holds after decoding

For instance, if a check only forbids the `/` character in a filename without checking `%2F`, a slash can appear after decoding. This illustrates a **wrong-timing validation** error, not evidence that `URLDecoder` is suitable for paths.

Safe policy:

- Clearly identify whether the context is handling **form value, query component, or path**.
- Perform decoding/normalization according to that exact rule **once**.
- Validate **the final value that is used**, not merely the raw input string.
- Do not concatenate decoded results directly into SQL, HTML, shell commands, or file paths assuming percent decoding ensures safety. Use appropriate parameterized/escaping APIs and access control rules.

### 8.3. Do not treat a form decoder as an HTML decoder

`URLDecoder` does not process HTML entities like `&amp;` in the sense of HTML escaping. Nor does it replace JSON validation, Unicode normalization, or Content-Type checks.

For example, `%26` is turned into `&` by percent decoding, whereas **`&amp;` is a sequence under different HTML rules**, not a `%HH` escape of form encoding.

### 8.4. Limit input size and parameter count

For requests sent by others, bound the byte length, number of field pairs, key/value lengths, and number of duplicate-key values according to application/framework policy. `URLDecoder.decode(String, Charset)` takes a `String`; it does not act as a resource manager, HTTP body limiter, or denial-of-service guard for an entire parser.

A small educational parser example should not be used verbatim on a production server without these controls.

## 9. Complete, tested Java 17+ program

Save the file with the exact name **`FormDecoderDemo.java`**:

```java
import java.net.URI;
import java.net.URLDecoder;
import java.net.URLEncoder;
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public class FormDecoderDemo {
    static Map<String, List<String>> parseForm(String rawForm) {
        Map<String, List<String>> result = new LinkedHashMap<>();
        if (rawForm.isEmpty()) {
            return result;
        }
        for (String pair : rawForm.split("&", -1)) {
            int separator = pair.indexOf('=');
            String rawKey = separator >= 0
                    ? pair.substring(0, separator)
                    : pair;
            String rawValue = separator >= 0
                    ? pair.substring(separator + 1)
                    : "";

            String key = URLDecoder.decode(
                    rawKey, StandardCharsets.UTF_8);
            String value = URLDecoder.decode(
                    rawValue, StandardCharsets.UTF_8);

            result.computeIfAbsent(
                    key, k -> new ArrayList<>()).add(value);
        }
        return result;
    }

    public static void main(String[] args) {
        System.out.println("plusAsSpace=" +
                URLDecoder.decode("a+b", StandardCharsets.UTF_8));
        System.out.println("encodedPlus=" +
                URLDecoder.decode("a%2Bb", StandardCharsets.UTF_8));
        System.out.println("percentSpace=" +
                URLDecoder.decode("a%20b", StandardCharsets.UTF_8));
        System.out.println("percentUtf8=" +
                URLDecoder.decode("caf%C3%A9", StandardCharsets.UTF_8));

        String raw = "q=caf%C3%A9+%26+th%C3%A9&tag=a%2Bb&tag=c%20d";
        Map<String, List<String>> params = parseForm(raw);
        System.out.println("formQuery=" + params);

        String value = "A+B & café";
        String encoded = URLEncoder.encode(
                value, StandardCharsets.UTF_8);
        System.out.println("encoded=" + encoded);
        System.out.println("roundTripOk=" + value.equals(
                URLDecoder.decode(encoded, StandardCharsets.UTF_8)));

        String latin1 = URLDecoder.decode(
                "caf%E9", StandardCharsets.ISO_8859_1);
        String mistaken = URLDecoder.decode(
                "caf%E9", StandardCharsets.UTF_8);
        System.out.println("latin1=" + latin1);
        System.out.println("wrongCharsetHasReplacement=" +
                mistaken.contains(String.valueOf((char) 0xFFFD)));

        int rejected = 0;
        for (String broken : List.of("%", "%2", "%GG")) {
            try {
                URLDecoder.decode(broken, StandardCharsets.UTF_8);
            } catch (IllegalArgumentException expected) {
                rejected++;
            }
        }
        System.out.println("malformedRejected=" + rejected);

        try {
            URLDecoder.decode(null, StandardCharsets.UTF_8);
        } catch (NullPointerException expected) {
            System.out.println("nullInputRejected=true");
        }

        try {
            URLDecoder.decode("x", (Charset) null);
        } catch (NullPointerException expected) {
            System.out.println("nullCharsetRejected=true");
        }

        URI uri = URI.create(
                "https://example.test/search?q=a%2Bb");
        System.out.println("rawQuery=" + uri.getRawQuery());
        System.out.println("uriDecodedQuery=" + uri.getQuery());

        String once = URLDecoder.decode(
                "a%252Bb", StandardCharsets.UTF_8);
        System.out.println("decodeOnce=" + once);
        System.out.println("decodeTwice=" +
                URLDecoder.decode(once, StandardCharsets.UTF_8));
    }
}
```

Compile and run:

```bash
javac --release 17 -encoding UTF-8 FormDecoderDemo.java
java FormDecoderDemo
```

**Stdout verified with the JDK running in the test environment:**

```text
plusAsSpace=a b
encodedPlus=a+b
percentSpace=a b
percentUtf8=café
formQuery={q=[café & thé], tag=[a+b, c d]}
encoded=A%2BB+%26+caf%C3%A9
roundTripOk=true
latin1=café
wrongCharsetHasReplacement=true
malformedRejected=3
nullInputRejected=true
nullCharsetRejected=true
rawQuery=q=a%2Bb
uriDecodedQuery=q=a+b
decodeOnce=a%2Bb
decodeTwice=a+b
```

**How to read the output:**

1. `plusAsSpace` differs from `encodedPlus`: raw `+` becomes a space; `%2B` becomes a literal plus sign.
2. `percentSpace` and `percentUtf8` confirm percent-decoding and UTF-8 for escaped bytes.
3. `formQuery` demonstrates **splitting pairs first and then decoding each key/value**, keeping the data `&` character in `q` and retaining **both `tag` values**. `LinkedHashMap` preserves key insertion order in the demo.
4. `encoded` and `roundTripOk` show that `URLEncoder.encode` + `URLDecoder.decode` using the same UTF-8 can round-trip a valid form value.
5. `latin1=café` while `wrongCharsetHasReplacement=true` illustrates that choosing the wrong charset can introduce replacement characters.
6. `malformedRejected=3` reflects the **behavior of the tested JDK** for the three malformed escape strings; the API docs allow handling of invalid strings to be implementation-dependent, so do not treat `3` as a universal guarantee across all implementations.
7. The two `null...Rejected` lines reflect the `NullPointerException` contract when `s` or `charset` is `null`.
8. `rawQuery` and `uriDecodedQuery` show that **getRawQuery** preserves percent escapes while **getQuery** decodes them.
9. `decodeOnce` and `decodeTwice` prove why re-decoding an already processed string can alter its meaning.

The program uses stable features, compiles with `--release 17`, and runs on JDK 17 or later; **the `URLDecoder.decode(String, Charset)` overload itself has existed since Java 10**.

## 10. Comparison with commonly confused alternatives

| Situation | What to use? | What not to do |
| --- | --- | --- |
| Decode a UTF-8 `application/x-www-form-urlencoded` field | `URLDecoder.decode(field, StandardCharsets.UTF_8)` | Use the overload without charset |
| Encode a UTF-8 form field | `URLEncoder.encode(value, StandardCharsets.UTF_8)` | Encode the entire complete URL |
| Parse a full URL | `URI` or an appropriate URL/request parser | Pass the entire URL into `URLDecoder` |
| Parse a raw form query `a=1&b=2` | Split raw pairs/`=` first, then decode each component | Decode the entire query before splitting |
| Keep multiple values of the same key | `Map<String, List<String>>` or a framework multimap API | `Map.put` overwriting repeated keys |
| Handle URL paths | Context-appropriate URI/path handling API | Use form decoding that loses the meaning of `+` |
| Strictly validate UTF-8 bytes | Decoder/validator with explicit error policy | Rely on `URLDecoder` replacement to certify valid data |
| Untrusted requests | Limit size, parse per contract, validate after decoding | Decode repeatedly and concatenate directly into commands/paths |

### Is the overload without charset still appropriate?

`URLDecoder.decode(String)` still exists but is marked **deprecated** because its result can depend on the default charset. For Java 10–17, the default charset can vary by environment; JDK 18+ has JEP 400 making UTF-8 the default for many APIs, but that **does not replace specifying the charset by contract** for exchanged data.

Since the topic is the `decode(String, Charset)` overload, prefer writing:

```java
URLDecoder.decode(rawField, StandardCharsets.UTF_8);
```

When arguments are non-`null` and percent encoding matches the source charset, the code is clear and less affected by system settings.

## 11. Common mistakes and how to avoid them

**Mistake 1 — Confusing `+` with a literal plus sign.**  
In form encoding, `+` is a space. A literal plus sign must be escaped as `%2B`.

**Mistake 2 — Decoding the query first and then splitting on `&`.**  
`%26` can become `&` inside **value data**; splitting after decoding will break pairs incorrectly. Split raw first, decode key/value later.

**Mistake 3 — Using `URLDecoder` with a path or complete URL.**  
This function follows form rules, not all URI rules. For paths containing `+` or `%2F`, using it carelessly can alter the meaning.

**Mistake 4 — Using `uri.getQuery()` and then calling `URLDecoder.decode`.**  
`getQuery()` has already percent-decoded; decoding again risks turning `+` into a space as well as processing newly created escapes. Prefer raw query when genuinely needing to parse a form.

**Mistake 5 — Using an environment-dependent charset.**  
Do not let `decode(String)` decide the charset unintentionally. Pass `StandardCharsets.UTF_8` or the charset specified by the format.

**Mistake 6 — Assuming `%HH` is an independent Unicode character.**  
It is one **byte**. Multi-byte UTF-8 like `%C3%A9` must be decoded into one `é` character, not processed byte by byte into separate characters.

**Mistake 7 — Assuming invalid UTF-8 bytes always throw `IllegalArgumentException`.**  
Current Javadoc describes a **replacement** policy for invalid bytes in `%HH` sequences. Malformed escape syntax and invalid bytes are two different categories.

**Mistake 8 — Treating `IllegalArgumentException` for all malformed strings as strictly guaranteed on every JDK.**  
Javadoc states that handling of invalid escape strings can be implementation-dependent. Check/validate per application contract if strictness is required.

**Mistake 9 — Parsing duplicate keys using `Map<String,String>`.**  
A `tag=a&tag=b` pair should not silently drop the first value if the use case requires multivalue; choose a data type that preserves all values.

**Mistake 10 — Treating decoding as sufficient security.**  
Percent decoding does not replace input validation, HTML output encoding, parameterized SQL, path validation, or trust boundaries. Security rules must be applied after normalizing data.

## 12. Self-check questions

**Question 1.** What does `URLDecoder.decode("a+b", UTF_8)` return?  
**Answer:** `"a b"` because raw `+` in form encoding means a space.

**Question 2.** To receive `"a+b"`, what must the form source contain?  
**Answer:** `"a%2Bb"` — `%2B` is decoded into a literal plus sign.

**Question 3.** Why does `decode("caf%C3%A9", UTF_8)` give `"café"`?  
**Answer:** The two bytes `C3 A9` in consecutive escapes form the UTF-8 byte sequence for the letter `é`.

**Question 4.** Why shouldn't you decode the entire string `q=x%26y&tag=z` before splitting the query?  
**Answer:** `%26` in the value becomes `&`, easily mistaken for a parameter pair separator. Split raw pairs first and then decode each component.

**Question 5.** Do `decode("caf%E9", UTF_8)` and `decode("caf%E9", ISO_8859_1)` always produce the same text?  
**Answer:** No. Byte `E9` alone is valid in Latin-1 for `é` but is not a complete UTF-8 sequence. Choose the charset matching the source bytes.

**Question 6.** Does `URLDecoder.decode(null, UTF_8)` return an empty string?  
**Answer:** No. The Javadoc specifies `NullPointerException` when input or charset is `null`.

**Question 7.** How do `URI.getRawQuery()` and `URI.getQuery()` differ?  
**Answer:** `getRawQuery()` preserves percent escapes; `getQuery()` decodes escaped octets. Therefore, do not mechanically pass `getQuery()` through a form decoder.

**Question 8.** Why does `decode("a%252Bb", UTF_8)` twice give a different result from once?  
**Answer:** First `%25` becomes `%`, producing `a%2Bb`; second `%2B` becomes a plus sign. This is a double-decoding risk.

## 13. Key takeaways

1. `URLDecoder.decode(String, Charset)` is an API **since Java 10**, used for **`application/x-www-form-urlencoded`**, and remains supported.
2. It converts `+` to a **space**, `%2B` to a **literal plus sign**, and decodes consecutive **`%HH` byte** sequences using the passed `Charset`.
3. Prefer `StandardCharsets.UTF_8` when form data is UTF-8 encoded. The `Charset` overload avoids the checked `UnsupportedEncodingException` of the charset-name overload.
4. **URI parsing and form parsing are two separate tasks**. Do not decode an entire URL or path; when parsing a raw form query, split raw pairs first and decode each key/value afterward.
5. Wrong-charset bytes may be replaced with replacement characters; malformed escape syntax may result in `IllegalArgumentException` depending on implementation. A `null` input or charset throws `NullPointerException`.
6. Do not decode twice, and do not rely on a simple parser as a complete security control; validate and limit data **after a context-appropriate decoding step**.
7. When needing to construct form values, use `URLEncoder.encode(value, Charset)` and join encoded components with proper separators rather than encoding the whole URL.

## Official and applicable references

- Java SE 26 API — `URLDecoder.decode(String, Charset)`, *Since 10*, `+` character, percent escapes, and errors: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/URLDecoder.html
- Java SE 26 API — `URLEncoder.encode(String, Charset)`, *Since 10*: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/URLEncoder.html
- Java SE 10 API — `URLDecoder` and the milestone adding the `Charset` overload: https://docs.oracle.com/javase/10/docs/api/java/net/URLDecoder.html
- Java SE 26 API — `URI.getRawQuery()` and `URI.getQuery()`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/URI.html
- Java SE 26 API — `StandardCharsets.UTF_8`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/StandardCharsets.html
- OpenJDK JEP 400 — UTF-8 by Default, explaining the default charset change in JDK 18: https://openjdk.org/jeps/400
- OWASP — Double Encoding, risks of multi-layer decoding: https://owasp.org/www-community/Double_Encoding
