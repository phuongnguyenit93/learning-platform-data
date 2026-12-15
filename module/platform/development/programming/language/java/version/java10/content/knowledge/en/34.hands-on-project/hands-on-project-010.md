# Java 10 — Hands-on Project: Testing Form Encoding with Vietnamese Data

## 1. Goal of This Hands-on Project

When users enter **"Nguyễn Văn An"**, **"cà phê sữa đá"**, **"Đà Nẵng"**, or strings with diacritics, emoji, spaces, and special characters into an HTML form, the data must be serialized into bytes using a **consistent encoding** for HTTP transport. A very common bug is the server receiving garbled characters in names, `+` turning into a space, or values containing `&` getting split into two parameters.

This lesson practices the exact **`application/x-www-form-urlencoded`** format with **UTF-8**, testing **encode → decode → result comparison** in Java, and then building an HTTP POST **running entirely over loopback `127.0.0.1`** to verify Vietnamese data is sent and received accurately.

This knowledge **remains applicable in modern Java**. The Java 10 connection comes from two overloads added in **Java 10**:

```java
URLEncoder.encode(String value, Charset charset);
URLDecoder.decode(String value, Charset charset);
```

These two lines are **illustrative API signatures**, not complete Java statements. In real code we call:

```java
URLEncoder.encode(text, StandardCharsets.UTF_8);
URLDecoder.decode(encoded, StandardCharsets.UTF_8);
```

Passing an explicit `Charset` avoids depending on the OS or JVM default charset. Even though newer Java versions move the default charset toward UTF-8, **passing `StandardCharsets.UTF_8` explicitly remains the safest way to keep protocols unambiguous and code easy to review**.

### After This Lesson, You Will Be Able To

1. Explain step by step how Vietnamese strings become UTF-8 bytes and `%HH` sequences.
2. Properly use `URLEncoder.encode(..., StandardCharsets.UTF_8)` and `URLDecoder.decode(..., StandardCharsets.UTF_8)`.
3. Distinguish `application/x-www-form-urlencoded` from URL paths, URIs, and general query syntax.
4. Test `space → +` and `literal + → %2B`.
5. Properly test `&`, `=`, `%`, non-breaking spaces, CRLF line breaks, and emoji.
6. Preserve **repeated field names**, parameter ordering, Vietnamese keys, and empty values.
7. Understand Unicode **NFC/NFD**, and why two visually identical strings may not share the same bytes.
8. Catch missing or invalid `%` escapes and distinguish them from **invalid UTF-8 byte sequences**.
9. Avoid double-decoding with `URI.getQuery()`.
10. Send a POST form via `HttpClient` and handle it with `HttpServer` in a Java 17+ test environment.
11. Write reliable assertions covering both positive and negative tests.
12. Organize form encoding in applications without weakening validation, logging, or security.

**Special Note:** examples use currently applicable APIs. The `URLEncoder` and `URLDecoder` overloads taking `Charset` arrived in Java 10; `java.net.http.HttpClient` was standardized in Java 11 and is used in the Java 17+ integration test—**do not mislabel `HttpClient` as a standard Java 10 API**.

## 2. What Exactly Is `application/x-www-form-urlencoded`?

It is a long-standing yet still ubiquitous format for HTML forms. A form consists of an **ordered list of name/value pairs**.

Logical data example:

| Field name | Value |
|---|---|
| `họ tên` | `Nguyễn Văn An` |
| `món` | `cà phê sữa đá` |
| `tag` | `Java` |
| `tag` | `Tiếng Việt` |

When represented in this format:
- **Field names** and **field values** are encoded **separately**;
- `=` separates the encoded name from the encoded value;
- `&` separates pairs;
- `+` represents ASCII space U+0020 in data;
- Bytes outside the allowed unescaped set become `%HH`;
- UTF-8 is the recommended/standard charset for interoperability.

Abstract form:

```text
encodedName1=encodedValue1&encodedName2=encodedValue2
```

An important detail from the **WHATWG URL Standard**: `application/x-www-form-urlencoded` is defined over a **list of name/value tuples**, so **repeated names must be preserved** when application semantics need them.

**Do not** parse forms straight into `Map<String, String>` when data can contain multiple values for the same key, such as checkbox groups or a list of `tag`s.

## 3. What's New in Java 10: Overloads Accepting `Charset`

Before the new overloads, Java applications could call:

```java
URLEncoder.encode(text, "UTF-8");
URLDecoder.decode(encoded, "UTF-8");
```

That overload pair still exists, yet its charset parameter is a **`String`**, and the methods declare `UnsupportedEncodingException`.

Java 10 added:

```java
URLEncoder.encode(text, StandardCharsets.UTF_8);
URLDecoder.decode(encoded, StandardCharsets.UTF_8);
```

Advantages:
- No string literals for charset names and no typos like `"UTF8-X"`;
- No checked exception handling just for a standard built-in charset;
- Easier to test and read;
- Keeps the **UTF-8** protocol intent explicit.

### 3.1. Do Not Use the Charset-Less Overload

Avoid:

```java
// Anti-pattern: environment-dependent default charset
URLEncoder.encode(text);
URLDecoder.decode(encoded);
```

The single-argument overloads are **deprecated** because they depend on default encoding, causing results to vary across environments and making them unsuitable for systems needing deterministic wire formats.

### 3.2. No Need for Custom Vietnamese Encodings

`StandardCharsets.UTF_8` supports all of Unicode, including:
- Vietnamese characters: `ă â ê ô ơ ư đ`;
- Combined diacritics: `ễ ắ ộ ỳ`;
- CJK characters within the same form;
- Emoji and supplementary characters outside the BMP, such as `🇻🇳`.

**Do not** strip Vietnamese accents to ASCII to "avoid encoding bugs," unless a business requirement explicitly calls for an accent-stripped search field.

## 4. Mechanism: UTF-8 → Percent Encoding `%HH`

`URLEncoder.encode(String, UTF_8)` first encodes characters requiring escaping into **UTF-8 bytes**, then writes each byte needing escaping as `%` followed by **two hexadecimal characters**.

Example `ễ` in `Nguyễn`:
- UTF-8 is three bytes `E1 BB 85`;
- Form-encoded representation is **`%E1%BB%85`**.

Similarly:
- `ă` → UTF-8 `C4 83` → `%C4%83`;
- Space U+0020 → `+` in form encoding;
- `+` in data → `%2B`.

Therefore:

```text
Input:    Nguyễn Văn An
Encoded:  Nguy%E1%BB%85n+V%C4%83n+An
Decoded:  Nguyễn Văn An
```

**This was verified experimentally on OpenJDK 24.0.2** and matches how form encoding uses UTF-8.

### 4.1. Each `%HH` Is One Byte, Not One Unicode Character

For instance, `ễ` encodes as **three `%HH` sequences** because of its three UTF-8 bytes. Never assume one Vietnamese character always becomes one `%XX`.

When decoding, `URLDecoder` collects consecutive percent-encoded bytes and applies `UTF_8` to reconstruct the Unicode string.

### 4.2. Encoding Expands Data Size

A 10-character Vietnamese string can take far more than 10 bytes in UTF-8, and become much longer in the form body after percent-encoding.

Do not limit a form by **display character count** assuming that bounds **HTTP bytes transmitted**. Consider:
- Java `String.length()` counts UTF-16 code units;
- UTF-8 counts bytes;
- A percent-encoded ASCII body can expand up to 3x per escaped byte;
- Emoji can use four UTF-8 bytes, becoming four `%HH` sequences.

In production, enforce limits on **request body bytes**, field counts, and individual value lengths per server policy.

## 5. Characters That Commonly Cause Bugs

| Input data | Form-encoded UTF-8 | Meaning |
|---|---|---|
| `a b` | `a+b` | Space U+0020 becomes `+` |
| `a+b` | `a%2Bb` | Literal plus must be escaped |
| `a&b` | `a%26b` | `&` must not split fields |
| `x=1` | `x%3D1` | `=` inside a value is data |
| `50%` | `50%25` | `%` must be escaped |
| `a/b` | `a%2Fb` | Slash in a form component |
| `a?b` | `a%3Fb` | Question mark is data |
| `a#b` | `a%23b` | Hash sign is data |
| `a@b` | `a%40b` | At sign |
| `a\rb` | `a%0Db` | CR when the actual value contains CR |
| `a\nb` | `a%0Ab` | LF when the actual value contains LF |
| `a\r\nb` | `a%0D%0Ab` | CRLF when the actual value contains CRLF |
| `*` | `*` | In the set preserved unescaped by `URLEncoder` |
| `~` | `%7E` | `URLEncoder` form-encodes `~` |
| `a b` (NBSP U+00A0) | `a%C2%A0b` | Not ASCII space U+0020 |

Note that `\n` and `\r` in the table are **escape notation**; actual Java code uses `"\n"` or `"\r\n"` to create control characters.

### 5.1. Space vs. Plus

This is the most important rule:

```text
Data "a b"  --> "a+b"   --> decode --> "a b"
Data "a+b"  --> "a%2Bb" --> decode --> "a+b"
```

If a developer sends a **raw `+`** intending a literal plus inside a value, a server applying form decoding interprets it as a **space**.

Do not call `replace("+", " ")` and hand-decode the rest non-standardly; call `URLDecoder.decode(..., UTF_8)` on **each properly split name/value**.

### 5.2. `&` and `=`

A value `"a+b & x=1%"` must encode into a string containing:

```text
a%2Bb+%26+x%3D1%25
```

If concatenated directly:

```text
note=a+b & x=1%
```

the form parser may:
- Turn `+` into a space;
- Treat `&` as a field delimiter;
- Treat `=` as the name/value separator of another field;
- Treat `%` without two hex digits as a malformed escape.

**Rule:** encode **name** and **value** individually first, and only then join them with `=` and `&` delimiters.

## 6. Complete Utility — `FormCodec.java`

For reuse and to avoid manual string-concatenation mistakes, build `FormCodec` with:
- `encode(String)` and `decode(String)` using UTF-8;
- `encodePairs(List<Pair>)` preserving pair order and duplicate names;
- `decodePairs(String)` splitting on `&` first, then splitting on only the **first** `=` in each pair;
- Preserving empty values;
- Rejecting invalid percent escapes via `URLDecoder`.

Save **`FormCodec.java`**:

```java
import java.net.URLDecoder;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.StringJoiner;

public final class FormCodec {
    private FormCodec() {}

    public record Pair(String name, String value) {}

    public static String encode(String value) {
        return URLEncoder.encode(
                Objects.requireNonNull(value),
                StandardCharsets.UTF_8);
    }

    public static String decode(String value) {
        return URLDecoder.decode(
                Objects.requireNonNull(value),
                StandardCharsets.UTF_8);
    }

    public static String encodePairs(List<Pair> fields) {
        StringJoiner joiner = new StringJoiner("&");
        for (Pair field : Objects.requireNonNull(fields)) {
            joiner.add(
                    encode(field.name()) + "=" +
                    encode(field.value()));
        }
        return joiner.toString();
    }

    public static List<Pair> decodePairs(String body) {
        List<Pair> fields = new ArrayList<>();
        for (String part :
                Objects.requireNonNull(body).split("&", -1)) {
            if (part.isEmpty()) {
                continue;
            }

            int separator = part.indexOf('=');
            String name = separator < 0
                    ? part
                    : part.substring(0, separator);
            String value = separator < 0
                    ? ""
                    : part.substring(separator + 1);

            fields.add(new Pair(
                    decode(name),
                    decode(value)));
        }
        return List.copyOf(fields);
    }
}
```

### 6.1. Why Use `record Pair`?

`record` provides value-based `equals`/`hashCode`. That allows direct assertions:

```java
decodedPairs.equals(originalPairs)
```

**`record` was standardized in Java 16**, not Java 10. This hands-on project targets Java 17+, so `record` is valid and idiomatic. If you need Java 10 source compatibility, replace the record with a class having a constructor, getters, and `equals`.

### 6.2. Why Return `List<Pair>` Instead of `Map<String,String>`?

Because HTML forms can contain multiple fields named `tag`:

```text
tag=Java&tag=Ti%E1%BA%BFng+Vi%E1%BB%87t
```

`List<Pair>` preserves both occurrences and their order. Storing into `Map<String,String>` via `put` would overwrite one value.

### 6.3. Parsing Rules

For an item:

```text
key=a%3Db
```

The function extracts:
- raw name = `key`;
- raw value = `a%3Db`;
- decoded value = `a=b`.

For:

```text
flag
```

The function treats it as:
- name = `flag`;
- value = empty string.

When consecutive `&` produce empty segments, the function **skips empty segments**, matching common form-parser practice. If an application needs to distinguish "no equals sign" from "empty after equals sign," store additional metadata instead of only `Pair`.

### 6.4. Security Limitations of the Sample `FormCodec`

The sample utility is for learning and testing; it **does not yet**:
- Bound total request size;
- Bound the number of form pairs;
- Bound name/value lengths;
- Verify request `Content-Type` / charset;
- Perform authentication or authorization;
- Enforce domain validation;
- Reject malformed UTF-8 byte sequences in strict mode.

In a real server, enforce size limits **before** reading the full body, use a battle-tested HTTP framework parser, and apply validation after decoding.

## 7. Test Program 1 — Vietnamese Data and Special Characters

Create **`VietnameseFormDemo.java`**:

```java
import java.net.URLDecoder;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import java.util.List;

public class VietnameseFormDemo {
    public static void main(String[] args) {
        String original = "Nguyễn Văn An";
        String encoded =
                URLEncoder.encode(
                        original, StandardCharsets.UTF_8);
        String decoded =
                URLDecoder.decode(
                        encoded, StandardCharsets.UTF_8);

        System.out.println("encodedName=" + encoded);
        System.out.println("decodedName=" + decoded);
        System.out.println("roundTrip=" + original.equals(decoded));

        List<FormCodec.Pair> originalFields = List.of(
                new FormCodec.Pair(
                        "họ tên", "Nguyễn Văn An"),
                new FormCodec.Pair(
                        "món", "cà phê sữa đá"),
                new FormCodec.Pair("tag", "Java"),
                new FormCodec.Pair("tag", "Tiếng Việt"),
                new FormCodec.Pair(
                        "ký tự", "a+b & x=1%"),
                new FormCodec.Pair("trống", ""),
                new FormCodec.Pair(
                        "dòng", "dòng 1\r\ndòng 2"),
                new FormCodec.Pair(
                        "emoji", "☕🇻🇳"));

        String body =
                FormCodec.encodePairs(originalFields);
        List<FormCodec.Pair> parsed =
                FormCodec.decodePairs(body);

        System.out.println("fields=" + parsed.size());
        System.out.println("pairsRoundTrip=" +
                parsed.equals(originalFields));
        System.out.println("repeatedTags=" +
                parsed.stream()
                        .filter(p -> p.name().equals("tag"))
                        .count());

        System.out.println("encodedPlus=" +
                body.contains("a%2Bb"));
        System.out.println("encodedAmpersand=" +
                body.contains("%26"));
        System.out.println("encodedEquals=" +
                body.contains("%3D"));
        System.out.println("encodedPercent=" +
                body.contains("%25"));
        System.out.println("encodedCRLF=" +
                body.contains("%0D%0A"));

        System.out.println("formSpaceIsPlus=" +
                URLEncoder.encode(
                        "a b", StandardCharsets.UTF_8)
                        .equals("a+b"));

        System.out.println("literalPlusIsEscaped=" +
                URLEncoder.encode(
                        "a+b", StandardCharsets.UTF_8)
                        .equals("a%2Bb"));

        System.out.println("plusDecodesToSpace=" +
                URLDecoder.decode(
                        "a+b", StandardCharsets.UTF_8)
                        .equals("a b"));

        System.out.println("emptyPreserved=" +
                parsed.contains(
                        new FormCodec.Pair("trống", "")));

        String composed = "\u1EBF";
        String decomposed = "e\u0302\u0301";

        System.out.println("looksSameAfterNfc=" +
                Normalizer.normalize(
                        composed, Normalizer.Form.NFC)
                        .equals(Normalizer.normalize(
                                decomposed,
                                Normalizer.Form.NFC)));

        System.out.println("rawBytesDifferent=" +
                !FormCodec.encode(composed)
                        .equals(FormCodec.encode(decomposed)));
    }
}
```

### 7.1. Compile

Place `FormCodec.java` and `VietnameseFormDemo.java` in the same folder:

```bash
javac --release 17 -encoding UTF-8 FormCodec.java VietnameseFormDemo.java
```

Run:

```bash
java VietnameseFormDemo
```

### 7.2. Exact Verified Stdout

On OpenJDK **24.0.2**, compiled with `javac --release 17`, the program prints:

```text
encodedName=Nguy%E1%BB%85n+V%C4%83n+An
decodedName=Nguyễn Văn An
roundTrip=true
fields=8
pairsRoundTrip=true
repeatedTags=2
encodedPlus=true
encodedAmpersand=true
encodedEquals=true
encodedPercent=true
encodedCRLF=true
formSpaceIsPlus=true
literalPlusIsEscaped=true
plusDecodesToSpace=true
emptyPreserved=true
looksSameAfterNfc=true
rawBytesDifferent=true
```

### 7.3. Meaning of Each Assertion Group

- `roundTrip=true`: encoding and decoding with the same UTF-8 preserves the Vietnamese name.
- `fields=8`: the list has eight form pairs.
- `pairsRoundTrip=true`: preserves **names, values, order, and repeated fields**.
- `repeatedTags=2`: two `tag` pairs exist.
- `encodedPlus/Ampersand/Equals/Percent` flags: syntax control characters do not break form structure.
- `encodedCRLF=true`: the field's CR+LF line break is encoded properly.
- `emptyPreserved=true`: an empty field is not dropped.
- `looksSameAfterNfc=true` and `rawBytesDifferent=true`: Unicode normalization is a separate concern from picking the right charset.

## 8. Vietnamese Unicode: NFC and NFD

**UTF-8 does not normalize Unicode automatically.**

Two strings can look identical on screen:
- Precomposed **`ế`** (U+1EBF);
- Sequence **`e` + combining circumflex U+0302 + combining acute U+0301**.

Both render like `ế`, yet are **two distinct code-point sequences**, so:
- Java `String.equals` returns `false`;
- UTF-8 bytes differ;
- `URLEncoder.encode(..., UTF_8)` produces different percent-encoded strings.

In the example:

```java
String composed = "\u1EBF";
String decomposed = "e\u0302\u0301";
```

When applying:

```java
Normalizer.normalize(text, Normalizer.Form.NFC)
```

canonically equivalent strings are normalized to identical NFC form.

### 8.1. Correct Encoding Does Not Solve All Search/Name Problems

If business requirements compare names entered from multiple sources, decide a **normalization policy**:
- Store original input or normalized form?
- Should search use accent-insensitive matching?
- Must display names retain original spelling?
- Is NFKC permitted, or could it alter meaning?
- Is an audit field of raw input required?

**Do not automatically strip Vietnamese diacritics** or apply `Normalizer.Form.NFKC` to every field without domain rules; normalization can alter how certain characters are represented.

### 8.2. What Does a Round-Trip Test Actually Verify?

`decode(encode(value, UTF_8), UTF_8).equals(value)` checks that form encoding loses no content of a Java string **containing valid Unicode** processed under the same charset.

It **does not** require two visually equivalent Unicode strings to share the same encoding. Canonical normalization is a **separate business step**.

### 8.3. Emoji and Surrogate Pairs

Java `String` stores text as UTF-16 code units. Characters outside the BMP use surrogate pairs, while UTF-8 uses its own multi-byte encoding. `"☕🇻🇳"` through `URLEncoder` and `URLDecoder` was verified to preserve value in `pairsRoundTrip=true`.

Never write a manual loop iterating over each `char` and percent-encoding each UTF-16 code unit as an independent Unicode character; let `URLEncoder` work with the charset.

## 9. Test Program 2 — Malformed Input, `=` Signs, and Value-Less Fields

A form decoder needs to detect **invalid escape sequences**.

Create **`MalformedFormDemo.java`**:

```java
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;

public class MalformedFormDemo {
    public static void main(String[] args) {
        for (String value :
                new String[] {"%", "%A", "%ZZ"}) {
            try {
                URLDecoder.decode(
                        value, StandardCharsets.UTF_8);
                System.out.println(
                        "unexpectedAccepted=" + value);
            } catch (IllegalArgumentException expected) {
                System.out.println("rejected=" + value);
            }
        }

        String invalidUtf8 = URLDecoder.decode(
                "%C3%28", StandardCharsets.UTF_8);
        System.out.println("invalidUtf8HasReplacement=" +
                invalidUtf8.contains("\uFFFD"));

        System.out.println("onlyFirstEqualsIsDelimiter=" +
                FormCodec.decodePairs("x=a%3Db").equals(
                    java.util.List.of(
                        new FormCodec.Pair("x", "a=b"))));

        System.out.println("nameOnlyHasEmptyValue=" +
                FormCodec.decodePairs("flag").equals(
                    java.util.List.of(
                        new FormCodec.Pair("flag", ""))));
    }
}
```

Compile and run together with `FormCodec.java`:

```bash
javac --release 17 -encoding UTF-8 FormCodec.java MalformedFormDemo.java
java MalformedFormDemo
```

**Exact verified stdout on OpenJDK 24.0.2:**

```text
rejected=%
rejected=%A
rejected=%ZZ
invalidUtf8HasReplacement=true
onlyFirstEqualsIsDelimiter=true
nameOnlyHasEmptyValue=true
```

### 9.1. Distinguishing Two Kinds of Errors

**Error 1 — invalid percent syntax:**

- `%`: missing two hex digits;
- `%A`: incomplete two-digit hex escape;
- `%ZZ`: non-hexadecimal characters.

In this overload, `URLDecoder` rejected all three with `IllegalArgumentException` on the tested JDK. Oracle docs also document `IllegalArgumentException` for malformed escapes.

**Error 2 — percent-encoded bytes do not form valid UTF-8:**

```text
%C3%28
```

This is syntactically valid percent encoding (`C3` and `28` are hex), yet the byte sequence is not valid UTF-8. Oracle `URLDecoder.decode(String, Charset)` documents replacing **erroneous bytes** with the charset's replacement character. In testing, the result contained **U+FFFD**, so `invalidUtf8HasReplacement=true`.

**Never assume `URLDecoder` always throws an exception for every UTF-8 encoding error.** If the application enforces strict UTF-8, validate **raw bytes** using a `CharsetDecoder` with `CodingErrorAction.REPORT` at the right stage, or use a form parser configured to reject malformed inputs.

### 9.2. Why Byte-Level Checking Matters

If security checks inspect raw bytes while another layer decodes with replacement semantics, **inconsistencies between layers** can arise. Decide explicitly:
- Accept replacement U+FFFD or reject the entire request?
- Log or audit malformed inputs?
- Restrict control characters?
- Apply Unicode normalization?

Never continue processing data with **ambiguous decoding behavior** in security-sensitive flows.

## 10. Do Not Decode an Entire URL as a Form Value

**`URLEncoder` is not a general URL path encoder.** The API name frequently misleads beginners.

`URLEncoder.encode` is specified for **`application/x-www-form-urlencoded`**. It encodes spaces as `+` and follows form-specific reserved/unescaped character rules.

Meanwhile, a URL has distinct components:

```text
scheme://host:port/path?name=value&tag=...
                  ^      ^             ^
                 path   query          form-like parameters (if server uses form rules)
```

Each component has its own encoding rules. Never pass a full URL `https://.../?q=...` through `URLEncoder.encode` expecting a usable URL; `:`, `/`, and `?` will be encoded and break the structure.

### 10.1. When Can `URLEncoder` Be Used for a Query?

When **each query parameter name/value** is interpreted by the server under form decoding rules, you can write:

```java
String q = URLEncoder.encode(
        "Nguyễn Văn An", StandardCharsets.UTF_8);
URI uri = URI.create(
        "https://example.invalid/search?q=" + q);
```

This is a **code snippet** inside a method importing `URI` and `URLEncoder`; `example.invalid` is an illustrative domain requiring no network connection.

However, **never** use form encoding as a default for **path segments** or fragments, because space/plus/percent-encoding semantics differ.

### 10.2. `getRawQuery()` Differs from `getQuery()`

`java.net.URI.getRawQuery()` preserves the percent-encoded query text. `URI.getQuery()` returns the query already decoded according to URI percent-escape rules.

If you call `URLDecoder` after `getQuery()`, you risk **double-decoding** and turning `+` into a space.

The next test program demonstrates this exact scenario.

## 11. Test Program 3 — URI and Form Decoding Boundary

Create **`UriFormBoundaryDemo.java`**:

```java
import java.net.URI;
import java.net.URLEncoder;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;

public class UriFormBoundaryDemo {
    public static void main(String[] args) {
        String original = "a+b";
        URI uri = URI.create(
                "https://example.invalid/search?q=" +
                URLEncoder.encode(
                        original, StandardCharsets.UTF_8));

        String rawQuery = uri.getRawQuery();
        String decodedUriQuery = uri.getQuery();

        System.out.println("rawQuery=" + rawQuery);
        System.out.println("uriQuery=" + decodedUriQuery);

        System.out.println("formDecodedCorrect=" +
                URLDecoder.decode(
                    rawQuery.substring(2),
                    StandardCharsets.UTF_8));

        System.out.println("doubleDecodedIncorrect=" +
                URLDecoder.decode(
                    decodedUriQuery.substring(2),
                    StandardCharsets.UTF_8));

        System.out.println("nbspAsPercent=" +
                URLEncoder.encode(
                        "a\u00A0b", StandardCharsets.UTF_8)
                        .equals("a%C2%A0b"));

        System.out.println("asteriskUnescaped=" +
                URLEncoder.encode(
                        "*", StandardCharsets.UTF_8)
                        .equals("*"));

        System.out.println("tildePercentEncoded=" +
                URLEncoder.encode(
                        "~", StandardCharsets.UTF_8)
                        .equals("%7E"));

        System.out.println("singleLF=" +
                URLEncoder.encode(
                        "a\nb", StandardCharsets.UTF_8)
                        .equals("a%0Ab"));

        System.out.println("crlf=" +
                URLEncoder.encode(
                        "a\r\nb", StandardCharsets.UTF_8)
                        .equals("a%0D%0Ab"));
    }
}
```

Compile:

```bash
javac --release 17 -encoding UTF-8 UriFormBoundaryDemo.java
java UriFormBoundaryDemo
```

**Exact verified stdout on OpenJDK 24.0.2:**

```text
rawQuery=q=a%2Bb
uriQuery=q=a+b
formDecodedCorrect=a+b
doubleDecodedIncorrect=a b
nbspAsPercent=true
asteriskUnescaped=true
tildePercentEncoded=true
singleLF=true
crlf=true
```

### 11.1. Explaining Double Decoding

`original = "a+b"`.

After form encoding:
- `a+b` → `a%2Bb`;
- URL query = `q=a%2Bb`.

`URI.getRawQuery()` keeps `q=a%2Bb`. Splitting off `q=` and calling `URLDecoder.decode(..., UTF_8)` yields **`a+b`**, which is exact.

`URI.getQuery()` already decoded `%2B` into a literal `+`. Passing that again to `URLDecoder` interprets `+` as a **space** → **`a b`**, corrupting the original data.

**Correct practice:** when manually parsing a form-like query, start from **`getRawQuery()`**, split `&`/`=`, and decode **exactly once** at the proper layer. Even better, use a trusted framework's URI/query parser and avoid mixing APIs with different decoding rules.

### 11.2. Characters That Look Like Spaces

NBSP U+00A0 is a **no-break space**, not ASCII U+0020, so:

```text
"a b"   --> "a+b"
"a b"   --> "a%C2%A0b"
```

If business logic needs to collapse multiple whitespace types into one, that is a **validation/normalization policy**, not `URLEncoder`'s default behavior.

### 11.3. `\n` and `\r\n`

Java's `URLEncoder` encodes the **exact string it receives**:
- `"a\nb"` → `a%0Ab`;
- `"a\r\nb"` → `a%0D%0Ab`.

When a browser submits an HTML form, HTML form-submission entry construction and line-break normalization can turn line breaks into **CRLF**. Never assume `URLEncoder` automatically converts LF to CRLF before encoding. Test both **raw inputs** and **actual serialized form bodies**.

## 12. HTML Form Format and Submission

An HTML form can be written as:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Kiểm thử biểu mẫu tiếng Việt</title>
</head>
<body>
  <form action="/submit"
        method="post"
        enctype="application/x-www-form-urlencoded"
        accept-charset="UTF-8">
    <label for="full-name">Họ tên</label>
    <input id="full-name" name="họ tên"
           value="Nguyễn Văn An">

    <label for="note">Ghi chú</label>
    <textarea id="note" name="ghi chú">cà phê &amp; bánh mì</textarea>

    <label for="tag">Thẻ</label>
    <select id="tag" name="tag">
      <option value="Tiếng Việt">Tiếng Việt</option>
      <option value="Java">Java</option>
    </select>

    <button type="submit">Gửi</button>
  </form>
</body>
</html>
```

This is an **illustrative HTML example**, not a page run in a browser by this lesson. Syntax:
- `method="post"`: form data goes in the HTTP request body;
- `enctype="application/x-www-form-urlencoded"`: selects pair serialization;
- `accept-charset="UTF-8"`: specifies intent to use UTF-8;
- `<meta charset="utf-8">`: tells the browser the HTML file's charset;
- Named fields: `name` is sent alongside `value`;
- `&amp;` in HTML source is an **HTML entity** rendered by the browser as `&`.

### 12.1. Do Not Treat Values in HTML Source as Already Form-Encoded

In the source:

```html
<textarea name="ghi chú">cà phê &amp; bánh mì</textarea>
```

The browser first parses the text as **`cà phê & bánh mì`**, and only then does the form serializer encode it into bytes/`%HH`. If a developer pre-percent-encodes the value in HTML and the browser form-encodes it again, **double encoding** occurs.

### 12.2. GET vs. POST

**GET forms** generally place form-encoded parameters in the query string:

```text
/search?h%E1%BB%8D+t%C3%AAn=Nguy%E1%BB%85n+V%C4%83n+An
```

**POST forms** place parameters in the body with media type `application/x-www-form-urlencoded`.

Both require consistent encode/decode rules. However:
- GET queries can be stored in browser history, proxy/CDN logs, server logs, analytics, and `Referer` headers depending on context.
- Never put passwords, tokens, OTPs, or sensitive data in query strings merely for convenience.
- A POST body is not automatically secure either; you still need HTTPS, auth, CSRF defenses where applicable, controlled logging, and input validation.

`Content-Type` describes the POST body, whereas the URL query is part of the request target URI; do not confuse the two.

## 13. HTTP `Content-Type` and Charset

For this kind of POST, the header typically looks like:

```http
Content-Type: application/x-www-form-urlencoded; charset=UTF-8
```

This is a **sample HTTP header line**, not a Java program.

In `HttpClient`:

```java
.header("Content-Type",
        "application/x-www-form-urlencoded; charset=UTF-8")
.POST(HttpRequest.BodyPublishers.ofString(
        formBody, StandardCharsets.UTF_8))
```

These two snippets are **parts of a builder chain** in the complete program below.

### 13.1. Why Must Charsets Match?

Encoding and decoding must use the same charset:

```text
Java String "Nguyễn"
      |
      v
UTF-8 bytes
      |
      v
Percent encoding
      |
      v
POST body / Query
      |
      v
Percent decoding
      |
      v
UTF-8 decode
      |
      v
Java String "Nguyễn"
```

If one side decodes UTF-8 bytes as Latin-1 or another charset, Vietnamese diacritics turn into mojibake such as `Nguyá»…n`. The root cause is **mis-decoding bytes**, not that Vietnamese diacritics are unsupported by URIs.

### 13.2. Java `HttpClient` Was Not a Standard API in Java 10

`java.net.http.HttpClient` and `HttpRequest` were standardized in **Java 11** (JEP 321). Since the Special Note asks for currently applicable knowledge, the integration example uses **JDK 17+**, while the form codec stays focused on the `Charset` overloads introduced in **Java 10**.

If a project is forced to run on a Java 10 runtime, the standard `HttpClient` example here **cannot compile with `--release 10`**. This is a version boundary noted explicitly, not a recommendation to run legacy Java 10 in production.

## 14. Test Program 4 — POSTing a Vietnamese Form Over Loopback

This example starts a local HTTP server and an HTTP client inside the same Java process:
- The server binds only to **`127.0.0.1`** on an **OS-assigned ephemeral port**;
- The client POSTs `application/x-www-form-urlencoded; charset=UTF-8`;
- The body includes `họ tên`, `ghi chú`, and two `tag` fields;
- The server reads bytes as UTF-8 and parses them via `FormCodec.decodePairs`;
- The server returns a Vietnamese `text/plain; charset=UTF-8` response;
- The client verifies status and response body.

No public network service is contacted, and no real user data is sent.

### 14.1. File `HttpFormLoopbackDemo.java`

```java
import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.List;

public class HttpFormLoopbackDemo {
    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/submit", exchange -> {
            try {
                String method = exchange.getRequestMethod();
                String contentType = exchange.getRequestHeaders()
                        .getFirst("Content-Type");

                if (!"POST".equals(method) ||
                        contentType == null ||
                        !contentType.toLowerCase(
                                java.util.Locale.ROOT)
                            .startsWith(
                                "application/x-www-form-urlencoded")) {
                    byte[] error =
                            "Unsupported form".getBytes(
                                    StandardCharsets.UTF_8);
                    exchange.sendResponseHeaders(
                            415, error.length);
                    exchange.getResponseBody().write(error);
                    return;
                }

                String formBody = new String(
                        exchange.getRequestBody().readAllBytes(),
                        StandardCharsets.UTF_8);

                List<FormCodec.Pair> fields =
                        FormCodec.decodePairs(formBody);

                String name = fields.stream()
                        .filter(p -> p.name().equals("họ tên"))
                        .findFirst().orElseThrow().value();

                String message =
                        "Đã nhận: " + name +
                        "; fields=" + fields.size();

                byte[] response =
                        message.getBytes(StandardCharsets.UTF_8);

                exchange.getResponseHeaders().set(
                        "Content-Type",
                        "text/plain; charset=UTF-8");
                exchange.sendResponseHeaders(
                        200, response.length);
                exchange.getResponseBody().write(response);
            } finally {
                exchange.close();
            }
        });

        server.start();
        try {
            String form = FormCodec.encodePairs(List.of(
                    new FormCodec.Pair(
                            "họ tên", "Nguyễn Văn An"),
                    new FormCodec.Pair(
                            "ghi chú", "cà phê & bánh mì"),
                    new FormCodec.Pair("tag", "Java"),
                    new FormCodec.Pair(
                            "tag", "Tiếng Việt")));

            HttpRequest request =
                    HttpRequest.newBuilder(
                        URI.create(
                            "http://127.0.0.1:" +
                            server.getAddress().getPort() +
                            "/submit"))
                    .header(
                        "Content-Type",
                        "application/x-www-form-urlencoded; charset=UTF-8")
                    .POST(
                        HttpRequest.BodyPublishers.ofString(
                            form, StandardCharsets.UTF_8))
                    .build();

            HttpResponse<String> response =
                    HttpClient.newHttpClient().send(
                        request,
                        HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8));

            System.out.println("status=" +
                    response.statusCode());
            System.out.println("reply=" +
                    response.body());
            System.out.println("containsVietnamese=" +
                    response.body().contains(
                            "Nguyễn Văn An"));
        } finally {
            server.stop(0);
        }
    }
}
```

### 14.2. Compiling with the JDK Server Module

`HttpServer` belongs to the **`jdk.httpserver`** module; it is intended for demos and lightweight tools, not as a production web server replacing a full framework.

Place `FormCodec.java` and `HttpFormLoopbackDemo.java` in the same folder:

```bash
javac --release 17 --add-modules jdk.httpserver -encoding UTF-8 FormCodec.java HttpFormLoopbackDemo.java
```

Run:

```bash
java --add-modules jdk.httpserver HttpFormLoopbackDemo
```

### 14.3. Exact Verified Stdout

OpenJDK **24.0.2**, `javac --release 17`:

```text
status=200
reply=Đã nhận: Nguyễn Văn An; fields=4
containsVietnamese=true
```

**This is a real HTTP POST test over loopback**, not a mocked return string. The server binds `127.0.0.1` on an OS-chosen port; the client connects to that port, sends bytes, and the server decodes and responds with Vietnamese text.

### 14.4. Why Is Local Integration Testing Valuable?

Pure `URLDecoder.decode(URLEncoder.encode(...))` tests verify only the **codec**. A loopback HTTP test can also catch:
- Forgotten `Content-Type` headers;
- Sending a request body encoded differently from the encoded string;
- Charset mismatches across client, server, and response;
- Incorrect splitting of query vs. body;
- Vietnamese data corrupted in the response.

Still, loopback does not test reverse proxies, TLS termination, production HTTP frameworks, or real browsers. Before shipping to production, run integration tests across those layers as well.

### 14.5. Limitations of the Demo Server

The demo server:
- Does not authenticate users;
- Has no CSRF protection;
- Uses `readAllBytes()` **without a body size limit**;
- Checks `Content-Type` only by a simple prefix;
- Does not bound field counts or validate a full schema;
- Has no friendly error handler if percent escapes in the body are malformed;
- Does not handle advanced HTTP/form variants or request timeouts.

**Do not copy this `HttpServer` handler verbatim as a public production API.** In real systems, use a proven web framework with body/header size limits, timeouts, auth, and validation.

## 15. Distinguishing Form Data, Queries, and Paths

| Context | Example | Approach |
|---|---|---|
| **Form POST body** | `name=Nguy%E1%BB%85n+V%C4%83n+An` | `URLEncoder` per name/value |
| **Form-like query** | `?q=Nguy%E1%BB%85n+V%C4%83n+An` | Use an appropriate query builder/parser; avoid double-decoding |
| **URL path segment** | `/users/Nguy%E1%BB%85n%20V%C4%83n` | Use a URI/path-segment encoder, **not** the form encoder |
| **URL fragment** | `#section-name` | Fragment rules; **never** pass the entire fragment to `URLEncoder` |
| **JSON body** | `{"name":"Nguyễn Văn An"}` | JSON serialization + UTF-8, not form encoding |
| **Multipart form** | `multipart/form-data` | Boundaries + per-part encoding, not `name=value&name2=value2` |

Never use `URLEncoder` as a substitute for a **JSON serializer** or to encode an **entire intact URL**. Different URL components have different reserved-character rules.

### 15.1. What If the URI Was Already Percent-Decoded?

Some APIs and frameworks hand you **already decoded values**. Calling `URLDecoder` a second time can:
- Turn `%25` into `%` and then decode subsequent escapes;
- Turn literal `+` into space;
- Introduce slash or dot segments after validation;
- Cause application and security parsers to interpret URLs inconsistently.

Document clearly at every boundary:
- Has the input already been decoded?
- Does form encoding or general percent-encoding apply?
- Is decoding performed exactly once?
- On which form (raw vs. decoded) did validation run?

## 16. Empty Values, Repeated Keys, Missing `=`, and Ordering

`application/x-www-form-urlencoded` is a list of **name/value pairs**, not a simple map.

Example:

```text
tag=Java&tag=Ti%E1%BA%BFng+Vi%E1%BB%87t&empty=&flag
```

Can be represented as:
- Pair `("tag", "Java")`;
- Pair `("tag", "Tiếng Việt")`;
- Pair `("empty", "")`;
- Pair `("flag", "")` if the parser treats a field without `=` as having an empty value.

### 16.1. Do Not Drop Duplicate Keys When the Domain Needs Them

Multi-selects, checkbox groups, or dynamic forms can submit multiple fields with the same `name`. If code writes:

```java
Map<String, String> map = new HashMap<>();
map.put("tag", "Java");
map.put("tag", "Tiếng Việt");
```

this **illustrative snippet** shows the second entry overwriting the first. Data is lost. To preserve duplicates, use `List<Pair>` or a `Map<String, List<String>>` properly parsed by your framework.

### 16.2. Empty String Differs from Missing/Null in the Domain

`name=` is a form field with an empty value. `name` without an equals sign is also treated by many parsers (and `FormCodec`) as having an empty value. Yet **omitting the `name` field from the request altogether** may carry a different meaning.

Decide explicitly:
- Is the field required?
- Does an omitted field have a default?
- Is an empty field valid?
- How are whitespace-only fields handled?
- Does normalization occur before or after validation?

`URLEncoder` handles only **byte representation**, not domain rules.

### 16.3. Field Ordering

WHATWG form serialization emits entries in tuple-list order. When order must be preserved (such as multi-value tags), keep `List<Pair>`. Never rely on `HashMap` to preserve insertion order; when using maps, pick an appropriate structure and semantics.

## 17. Line Breaks, Textareas, and Normalization

In Java strings:
- `"\n"` is Line Feed (LF);
- `"\r"` is Carriage Return (CR);
- `"\r\n"` is CRLF.

Encoded results:

```text
"a\nb"    -> a%0Ab
"a\r\nb"  -> a%0D%0Ab
```

Browsers submitting HTML forms per HTML form rules may normalize line breaks to CRLF during entry-list construction. Therefore:
- If input comes from a browser `<textarea>`, test the actual request body;
- If input is a manually constructed Java string, `URLEncoder` encodes **the exact characters present**;
- If the server or database expects a fixed newline style, normalize per policy after decoding;
- Never blindly replace all `\n` with `\r\n` if `\r\r\n` could result.

### 17.1. Control Characters and Header Injection

A decoded field may contain CR/LF characters. Never copy decoded user input straight into HTTP response headers, email headers, log lines, or CSV without context-appropriate encoding and validation.

Form encoding **is not safe output escaping for HTML, SQL, HTTP headers, or log sinks**.

## 18. Testing Charset Mismatches

Scenario:

```text
Unicode input     "Tiếng Việt"
Encode UTF-8      UTF-8 bytes
Percent-encode    ASCII %HH
Decode those bytes as ISO-8859-1
Result            mojibake, not original string
```

Do not introduce legacy charsets into new production code just for testing. Instead:
1. Require UTF-8 in the form protocol;
2. Verify client code uses `StandardCharsets.UTF_8`;
3. Verify the server parser is configured for UTF-8;
4. Verify response charset;
5. Verify database storage and logs also support Unicode;
6. Maintain regression tests with realistic Vietnamese diacritics.

**Do not "fix" mojibake by stripping diacritics from names or applying ad-hoc string replacements.** Locate where bytes were mis-decoded and fix it at that boundary.

### 18.1. Valid Characters Unrepresentable in Older Charsets

Some charsets support only limited character sets. When encoding encounters an unrepresentable character, an encoder may substitute it depending on its coding-error policy, breaking Unicode round-tripping.

With UTF-8, all valid Unicode scalar values are representable. However, a **Java `String` can contain unpaired surrogates**, which are not valid Unicode scalar values; add validation policies if input comes from untrusted layers.

### 18.2. Do Not Call `String.getBytes()` Without a Charset

Avoid:

```java
byte[] bytes = value.getBytes();
```

Whenever bytes are part of a protocol, write:

```java
byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
```

These two lines are **snippets** illustrating charset selection. Never assume the default charset across all JDKs, platforms, and OS deployments is identical.

## 19. Testing Levels: Unit, Property-Based, and Integration

| Test level | Example check | Bugs caught |
|---|---|---|
| **Unit — ASCII** | `a b` ↔ `a+b` | Space/plus rule |
| **Unit — Unicode** | `Nguyễn Văn An` round-trip | UTF-8 percent encoding |
| **Unit — delimiters** | `a+b & x=1%` | Encoding of `+`/`&`/`=`/`%` |
| **Unit — pairs** | Two `tag` fields, empty value | List parsing, duplicates |
| **Unit — Unicode normalization** | NFC vs. NFD | Canonical representation comparisons |
| **Negative — escape syntax** | `%`, `%A`, `%ZZ` | Rejecting malformed percent escapes |
| **Negative — UTF-8 bytes** | `%C3%28` | Replacement vs. strict rejection |
| **Unit — URI boundary** | `getRawQuery` vs. `getQuery` | Double-decode bugs |
| **Integration — HTTP loopback** | POST encoded form, server decode, UTF-8 response | Charset/content-type/body mismatch |
| **Integration — real framework** | Client → service → storage | Proxies, framework parser, DB encodings |
| **Security** | Large input, CRLF, duplicate keys, malformed input | Resource exhaustion, parser discrepancies |

### 19.1. Property-Based Tests

A useful invariant:

```text
decode(encode(s, UTF_8), UTF_8) == s
```

Applies across many valid Unicode text strings `s`. Generators can produce:
- Vietnamese syllables with `ă â ê ô ơ ư đ`;
- Mixed case `Đà Nẵng` and `đà nẵng`;
- Leading, trailing, and internal spaces;
- Tabs/newlines;
- Literal reserved characters;
- Emoji and non-BMP characters;
- Empty strings;
- NFC/NFD variants.

However, that single invariant **does not test**:
- Multi-pair parsing;
- Actual body size and content type;
- URL component mix-ups;
- Malformed UTF-8 rejection policies;
- Server-side validation.

Combine property-based tests with fixed golden examples verifying exact expected encodings.

### 19.2. Golden Tests Must Not Depend on Platform Default

Golden expectation:

```text
Nguyễn Văn An -> Nguy%E1%BB%85n+V%C4%83n+An
```

is deterministic when **Charset = UTF-8** and form encoding applies. Never generate golden outputs from a charset-less `URLEncoder.encode(value)` on a developer machine and treat that as a cross-platform contract.

## 20. Testing Forms with Modern Frameworks

Java web frameworks have their own form-parameter parsing mechanisms. The principles remain identical:
- Configure request encoding as UTF-8;
- Never re-decode values already decoded by the framework;
- Never collapse multi-valued parameters into a single string when the domain needs a list;
- Verify content type, body size, validation, and errors;
- Ensure response content type/charset matches;
- Prefer the framework's built-in parser in production instead of writing a custom `split("&")` parser.

`FormCodec` in this lesson helps **understand the algorithm and write unit tests**. When using a mature server framework, prefer its parser because it handles harder edge cases: streaming, limits, invalid bytes, content types, request bodies, charsets, and error responses.

### 20.1. Do Not Double-Decode Inside Controllers

A controller method receiving `String name` parsed by the framework already holds decoded Unicode text. Passing it through `URLDecoder.decode(name, UTF_8)` again can turn `a+b` into `a b` or corrupt remaining percent characters.

Always know **whether controller input is raw bytes, raw query, or decoded form values**.

### 20.2. Do Not Validate Before Knowing Charset/Decoder Semantics

A policy blocking `/` that runs only on raw `%2F` fails if a downstream layer decodes it to a slash afterward. Likewise, checking for `&` on raw bytes before delimiter splitting behaves differently. Place validation **after parsing and percent-decoding exactly once**, paired with input limits and explicit canonicalization rules.

## 21. Security: Encoding Is Not Sanitization

**Form encoding** serializes data for a protocol. It **does not** prevent:
- SQL injection;
- Cross-site scripting (XSS);
- HTTP header injection;
- Log forging;
- Path traversal;
- Authorization bypass;
- CSRF;
- Unicode confusables;
- Denial of service from oversized input.

Defend according to the **post-decode usage context**:
- SQL: prepared statements / parameterized queries;
- HTML: context-aware HTML output escaping;
- URL path: validate and encode each path segment with a URI-aware API;
- HTTP headers: framework APIs and control-character blocking;
- Logging: structured logging, redaction, and length limits;
- File paths: canonicalization and access checks, never treating raw form values as arbitrary paths;
- Authorization: verify identity and permissions for the action.

### 21.1. Do Not Log Sensitive Data in Queries or Logs

Vietnamese inputs can be real names or PII. Even while percent-encoded, they are **trivially decoded**. `Nguy%E1...` is not encryption.

- Avoid putting passwords, tokens, or sensitive IDs in query strings;
- Do not log full request bodies by default;
- Restrict log access and retention;
- Use TLS/HTTPS over untrusted networks;
- Never treat `%HH` percent-encoding as data obfuscation or secrecy.

### 21.2. Resource Limits

A sender could transmit:
- Hundreds of thousands of pairs;
- Extremely long keys;
- Endless repeated percent escapes;
- Multi-megabyte bodies;
- Syntactically valid strings that expand massively or overwhelm downstream handlers after decoding.

Production servers must enforce:
- Request body byte limits;
- Field count and per-field size limits;
- Timeouts and concurrency limits;
- Explicit error handling for malformed input;
- Data schema validation after decoding;
- Monitoring for abnormal traffic.

`readAllBytes()` in the demo server **is unsuitable as a production parser without size limits**.

### 21.3. Unicode Data Can Cause Validation Inconsistencies

Some characters look nearly identical while having different code points, such as Latin `a` and visually similar characters from another script. NFC normalization does not catch all **confusables**.

When inputs serve as account names, identifiers, lookup keys, or domain validations, enforce dedicated Unicode spoofing policies and character-category restrictions. Never treat proper form encoding as solving semantic identity problems.

## 22. Common Bugs and Fixes

| Bug | Cause | Fix |
|---|---|---|
| Names turn into `Nguy...` garbled accents | Client/server charset mismatch | Consistent UTF-8 on both sides |
| Spaces become `+` and are mistaken for a bug | Standard form encoding rule | Decode with `URLDecoder` at the right boundary |
| Literal `+` becomes space | Didn't encode plus as `%2B` or double-decoded | Encode each value; decode once |
| Values with `&` split into extra pairs | Concatenated raw value into body | Encode `&` as `%26` |
| Values with `=` get truncated | Parser splits on every `=` | Split only on the first `=` per pair |
| `%` throws an exception | Missing or non-hex percent escape | Validate input; return appropriate HTTP 400 |
| Invalid UTF-8 throws no exception | `URLDecoder` uses replacement semantics | Use strict decoder/parser if policy requires |
| Two `tag`s collapse into one | Stored in `Map<String,String>` | Use `List<Pair>` or a multimap |
| Empty values disappear | Filtered out fields with empty values | Define empty vs. absent clearly |
| Visually identical NFC/NFD names aren't equal | Different Unicode code points | Normalize per business policy |
| Emoji turn into `?` | Legacy charset or per-`char` manual encoding | UTF-8 API on valid Unicode |
| NBSP space doesn't become `+` | NBSP is not U+0020 | Handle per domain policy |
| GET query gets double-decoded | `URI.getQuery()` then `URLDecoder` | Use `getRawQuery()` and decode once |
| URL path gets wrong `+`/`%2F` | Misused form encoder for paths | Use URI/path-aware encoder |
| Newlines differ | Browser/textarea CRLF vs. Java string LF | Test actual submissions; unify policy |
| POST lacks content type | Client sent only body string | Set explicit form `Content-Type` |
| POST body does not use UTF-8 | Wrong charset in `BodyPublishers` | `BodyPublishers.ofString(body, UTF_8)` |
| Server returns garbled Vietnamese | Response body/header charset mismatch | UTF-8 for both bytes and `Content-Type` |
| Form encoding treated as security | `%HH` is trivially decoded | TLS, auth, output escaping, input validation |
| Running Java 11 `HttpClient` code with `--release 10` | Wrong API version | Java 17+ for integration; Java 10 for `Charset` overloads |
| Demo server OOM on large bodies | Unbounded `readAllBytes()` | Streaming and size limits in production |
| Joined name and value before encoding whole string | `=`/`&` delimiters get encoded too | Encode each component before joining |

## 23. Vietnamese Form Testing Checklist

- [ ] Code passes `StandardCharsets.UTF_8` explicitly to `URLEncoder` and `URLDecoder`?
- [ ] Avoided deprecated default-charset overloads?
- [ ] Golden test for `Nguyễn Văn An` produces `Nguy%E1%BB%85n+V%C4%83n+An`?
- [ ] Tests include `ă â ê ô ơ ư đ` and combined Vietnamese diacritics?
- [ ] Tested `a b` ↔ `a+b` and `a+b` ↔ `a%2Bb`?
- [ ] Tested `&`, `=`, `%`, `?`, `#` inside field values?
- [ ] Tested Unicode field names, not just values?
- [ ] Tested repeated fields and ordering?
- [ ] Tested empty values and fields without `=`?
- [ ] Tested CRLF, LF, and textarea-origin differences?
- [ ] Tested emoji/non-BMP and NBSP whitespace?
- [ ] Tested Unicode NFC/NFD per domain policy?
- [ ] Added negative tests for `%`, `%A`, `%ZZ`?
- [ ] Distinguished invalid UTF-8 replacement from invalid percent escapes?
- [ ] Bounded body size, field count, and value lengths?
- [ ] Parser decodes exactly once, without mixing `URI.getQuery()` and `URLDecoder`?
- [ ] Distinguished form body, query, path, multipart, and JSON?
- [ ] POST client sets `Content-Type` and body charset properly?
- [ ] Server parser accepts UTF-8 without relying on host defaults?
- [ ] Response body/header charsets match when returning Vietnamese text?
- [ ] Added an HTTP integration test via loopback or test server?
- [ ] Tested TLS and the real web framework before deployment?
- [ ] Protected auth, CSRF, logging, validation, and output escaping?
- [ ] Did not mistake percent-encoding for encryption or sanitization?
- [ ] Tested on the same Java/runtime and OS used in CI/CD?
- [ ] Properly documented version milestones for APIs newer than Java 10 in integration tests?

## 24. Review Questions and Answers

**1.** What did Java 10 add related to form encoding?

**Answer:** Two overloads `URLEncoder.encode(String, Charset)` and `URLDecoder.decode(String, Charset)`, enabling type-safe charset passing.

**2.** What charset is recommended for Vietnamese forms?

**Answer:** UTF-8, typically via `StandardCharsets.UTF_8`.

**3.** What does `URLEncoder.encode("a b", UTF_8)` return?

**Answer:** `a+b`.

**4.** What does `URLEncoder.encode("a+b", UTF_8)` return?

**Answer:** `a%2Bb`.

**5.** Why must `&` inside a value be escaped?

**Answer:** Because `&` is the delimiter separating form pairs.

**6.** Why must `=` inside a value be escaped?

**Answer:** Because `=` separates name from value.

**7.** What is the exact encoding of `Nguyễn Văn An`?

**Answer:** `Nguy%E1%BB%85n+V%C4%83n+An`.

**8.** Does UTF-8 automatically normalize NFC/NFD?

**Answer:** No. Charset encoding and Unicode normalization are two separate steps.

**9.** When is `List<Pair>` better than `Map<String,String>`?

**Answer:** When a form allows multiple fields with the same name and ordering or all values must be kept.

**10.** What does `URLDecoder.decode("%ZZ", UTF_8)` do?

**Answer:** Throws `IllegalArgumentException` for a malformed percent escape on the tested JDK.

**11.** Does `URLDecoder.decode("%C3%28", UTF_8)` necessarily throw an exception?

**Answer:** No. The `Charset` overload uses replacement semantics for erroneous UTF-8 bytes.

**12.** Should you decode a string from `URI.getQuery()` again with `URLDecoder`?

**Answer:** Not if the query was already percent-decoded; doing so risks turning literal pluses into spaces. Use `getRawQuery()` or a proper parser.

**13.** Can `URLEncoder` encode an entire `https://example.com/a?b=c` URL?

**Answer:** No. It is a form component encoder, not a whole-URL builder.

**14.** Why does a POST body need `Content-Type`?

**Answer:** So the server knows the media type and parsing rules for the request body.

**15.** Which Java version standardized `HttpClient`?

**Answer:** Java 11; the integration example uses JDK 17+.

**16.** Why use a loopback HTTP test in addition to unit tests?

**Answer:** It tests body serialization, headers, bytes, server parsing, and response decoding across a real HTTP exchange.

**17.** Can `readAllBytes()` in the demo be used directly in production?

**Answer:** Not without body size limits, timeouts, validation, and security controls.

**18.** Does form encoding prevent SQL injection?

**Answer:** No. Parameterized queries and validation are required.

**19.** When seeing garbled Vietnamese characters, should you strip accents or fix the charset?

**Answer:** Identify where bytes were mis-encoded or mis-decoded and standardize on UTF-8; never discard original data arbitrarily.

**20.** Which results confirm the programs in this lesson ran properly?

**Answer:** `VietnameseFormDemo` prints `roundTrip=true` and `pairsRoundTrip=true`; `MalformedFormDemo` rejects bad escapes; `UriFormBoundaryDemo` shows `formDecodedCorrect=a+b` vs. `doubleDecodedIncorrect=a b`; `HttpFormLoopbackDemo` prints `status=200`, `reply=Đã nhận: Nguyễn Văn An; fields=4`.

## 25. Extended Exercises

### Exercise 1 — Testing More Vietnamese Names

Add cases:
- `"Đặng Thị Hương"`;
- `"Bùi Quốc Anh"`;
- `"Thành phố Hồ Chí Minh"`;
- `"Tây Nguyên"`;
- `"điện thoại"`.

For each string, assert:

```java
String value = "Thành phố Hồ Chí Minh";
assert value.equals(
        URLDecoder.decode(
            URLEncoder.encode(
                value, StandardCharsets.UTF_8),
            StandardCharsets.UTF_8));
```

This is a **code snippet** run inside a method/test with Java assertions enabled (e.g., `java -ea`). Never use `assert` as production request validation.

### Exercise 2 — Repeated Checkbox Fields

Simulate:

```text
skill=Java&skill=SQL&skill=Ti%E1%BA%BFng+Vi%E1%BB%87t
```

Use `FormCodec.decodePairs`, count the pairs named `skill`, and verify all three values and their order.

### Exercise 3 — Unicode Normalization Policy

Take `"\u1EBF"` and `"e\u0302\u0301"`. Compare:
- Are the original values equal under `equals`?
- Are their form-encoded strings identical?
- Are they equal after `Normalizer.normalize(..., NFC)`?

Explain why a **full name** field should not automatically be stripped to accent-free ASCII.

### Exercise 4 — Negative Form Parser Tests

Test `"%"`, `"%A"`, and `"%ZZ"`. Add a test for body `"name=%C3%28"`, checking for U+FFFD replacement.

Propose a production policy: reject malformed UTF-8 instead of silently substituting characters. To enforce that, use **strict percent-byte decoding** rather than calling `URLDecoder` and searching for `U+FFFD` (since `U+FFFD` could be a valid character intentionally sent by a user).

### Exercise 5 — Testing Multipart and JSON (Distinct from Forms)

Add an endpoint accepting `application/json` with:

```json
{"họ tên":"Nguyễn Văn An","ghi chú":"cà phê & bánh mì"}
```

Compare the JSON body with `application/x-www-form-urlencoded`. Use a proper JSON serializer/parser; **never** apply `URLEncoder` to an entire JSON payload.

## 26. Official Documentation and Current Standards

- [Oracle Java SE 10 — `URLEncoder`](https://docs.oracle.com/javase/10/docs/api/java/net/URLEncoder.html): `encode(String, Charset)` explicitly marked **Since: 10**, `application/x-www-form-urlencoded`, and UTF-8.
- [Oracle Java SE 10 — `URLDecoder`](https://docs.oracle.com/javase/10/docs/api/java/net/URLDecoder.html): `decode(String, Charset)` **Since: 10** and handling of malformed percent escapes.
- [Oracle Java SE 25 — `URLEncoder`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/URLEncoder.html): current API, escaped character set, and deprecated legacy overloads.
- [Oracle Java SE 25 — `URLDecoder`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/URLDecoder.html): `decode(String,Charset)`, erroneous byte replacement, and `IllegalArgumentException` on malformed escapes.
- [WHATWG URL Living Standard — application/x-www-form-urlencoded](https://url.spec.whatwg.org/#application/x-www-form-urlencoded): serializing/parsing name/value pair lists, `+` as space, and percent-encoding.
- [WHATWG Encoding Living Standard](https://encoding.spec.whatwg.org/): UTF-8 for Unicode interchange between systems.
- [Oracle Java SE 25 — `URI`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/URI.html): `getQuery()` and `getRawQuery()`, distinguishing decoded URI components.
- [Oracle Java SE 25 — `Normalizer`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/Normalizer.html): `Form.NFC`, `Form.NFD`, and Unicode normalization.
- [Oracle Java SE 11 — `HttpRequest.BodyPublishers`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html): `ofString(String, Charset)` and text-to-body byte conversion rules.
- [OpenJDK JEP 321 — HTTP Client (Standard)](https://openjdk.org/jeps/321): standard Java HTTP Client introduced in Java 11.
- [Oracle Java SE 25 — `HttpServer`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): `jdk.httpserver` module providing a lightweight HTTP server for testing.
- [WHATWG HTML Living Standard — Form submission](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#form-submission-algorithm): constructing entries and submitting forms under browser semantics.

**Conclusion:** for forms carrying Vietnamese data, **encode each name and each value** with `URLEncoder.encode(value, StandardCharsets.UTF_8)`, join as `name=value&...`, and decode **once** with `URLDecoder.decode(value, StandardCharsets.UTF_8)` at the proper processing boundary. Tests must cover **Vietnamese diacritics, plus/space, `&`/`=`/`%`, duplicate field names, CRLF, emoji, NFC/NFD, and malformed escapes**, alongside an HTTP integration test verifying actual wire bytes. **Proper form encoding does not replace input validation, authorization, or output escaping.**
