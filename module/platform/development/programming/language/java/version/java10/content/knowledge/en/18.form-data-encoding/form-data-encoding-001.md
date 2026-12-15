# `URLEncoder.encode(String, Charset)` — Form Data Encoding in Java 10+

## 1. The problem: form data is not an intact URL

When sending data in the **`application/x-www-form-urlencoded`** format, field names and field values must be represented so that spaces, accented characters, plus signs, `&`, `=`, and other special characters **are not mistaken for separator syntax**.

Since **Java 10**, Java provides an overload that directly accepts a `Charset`:

```java
String encoded = URLEncoder.encode(
        "Cà phê & trà",
        StandardCharsets.UTF_8);

// encoded: C%C3%A0+ph%C3%AA+%26+tr%C3%A0
```

This is illustrative code placed inside a method, requiring imports for `java.net.URLEncoder` and `java.nio.charset.StandardCharsets`.

**Meaning:**

- Spaces are represented by `+` according to **form encoding** rules.
- The `&` sign **is data** inside the value, so it is converted to `%26`.
- The characters `à` and `ê` become escape sequences based on **UTF-8 bytes**, not on an arbitrary decimal "Unicode code".
- The result is an **encoded string for a form field**, not a complete URL address.

The official class name is `java.net.URLEncoder`, but according to the Javadoc, this class is for **HTML form encoding**, not a general-purpose URI encoder for every position in a URL. This distinction is very important to avoid data errors.

## 2. Signature and introduction

Signature of the overload to learn:

```java
public static String encode(String s, Charset charset)
```

This is an **API signature**, not an application snippet to implement yourself. The Javadoc marks this overload **Since: 10**. It is still present in modern Java SE.

Parameters:

- `s`: the **unencoded** string to convert to `application/x-www-form-urlencoded` form.
- `charset`: the charset used to convert characters that need escaping into **bytes**; each byte is then represented as `%HH`.
- Return value: a `String` representing the form-encoded data portion.

Example:

```java
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;

String item = URLEncoder.encode(
        "A+B & C", StandardCharsets.UTF_8);
// A%2BB+%26+C
```

In this example, the original `+` is a **data character** and must be escaped to `%2B`; the spaces between `B` and `&` become new `+` signs. Therefore, you cannot simply replace all spaces with `+` while ignoring other special characters.

### Why pass a `Charset` instead of a String name?

Compare:

```java
String a = URLEncoder.encode(text, StandardCharsets.UTF_8);
String b = URLEncoder.encode(text, "UTF-8");
```

`text` is an existing illustrative String variable.

- `a` uses a predefined `Charset` object, is readable, is fully supported since Java 10, and **does not require handling `UnsupportedEncodingException` just because a name was passed**.
- `b` is an overload from earlier Java versions; it must look up the encoding name and can throw checked `UnsupportedEncodingException` when the name is unsupported.
- When you know for sure that the data uses UTF-8, writing with `StandardCharsets.UTF_8` expresses the contract more clearly.

**Do not choose the `URLEncoder.encode(String)` overload without a charset parameter.** This API has been marked deprecated because the result depends on the default charset and cannot express the data's encoding. This is something to avoid in current Java, not a syntax to keep learning for new usage.

## 3. Exact encoding rules

The `URLEncoder` Javadoc describes the conversion rules:

| Input data | Form-encoded result | Reason |
| --- | --- | --- |
| ASCII letters `A–Z`, `a–z`, digits `0–9` | Unchanged | Safe character group |
| `.`, `-`, `*`, `_` | Unchanged | Four unescaped special characters of form encoding |
| A space ` ` | `+` | Space representation rule of form encoding |
| Literal plus sign `+` | `%2B` | Avoid being interpreted as a space by the decoder |
| Percent `%` | `%25` | Avoid being interpreted as the prefix of an existing escape |
| Ampersand `&` | `%26` | Do not confuse with the key/value pair separator |
| Equals `=` | `%3D` | Do not confuse with the key and value separator |
| Slash `/` | `%2F` | Data requiring escaping in a form |
| Question mark `?` | `%3F` | Data requiring escaping in a form |
| Tilde `~` | `%7E` | Not in the set of four special characters kept unchanged per the form encoding Javadoc |
| Non-ASCII characters | `%HH` for each byte of the charset | For example, `à` in UTF-8 becomes `%C3%A0` |

The results above are the representations produced by `URLEncoder.encode(s, StandardCharsets.UTF_8)`. **Do not infer that this same escaped character set applies verbatim to URI paths, fragments, or every URL standard.**

Concrete examples:

```java
URLEncoder.encode("a b", StandardCharsets.UTF_8);   // a+b
URLEncoder.encode("a+b", StandardCharsets.UTF_8);   // a%2Bb
URLEncoder.encode("50%", StandardCharsets.UTF_8);   // 50%25
URLEncoder.encode("a&b=c", StandardCharsets.UTF_8); // a%26b%3Dc
URLEncoder.encode("Az09-._*", StandardCharsets.UTF_8); // Az09-._*
```

A very common mistake is **equating the `+` in the output with a literal plus sign**. You need to view it from the **decoding** perspective: the output `a+b` represents the string `a b`, while the output `a%2Bb` represents the string `a+b`.

## 4. UTF-8: one character may correspond to multiple `%HH` bytes

Unicode describes characters; the UTF-8 charset describes how to represent characters as bytes. For example:

- `à` has code point `U+00E0`, UTF-8 encoded as two bytes `C3 A0`, so the form-encoded string is `%C3%A0`.
- `ê` has code point `U+00EA`, UTF-8 bytes are `C3 AA`, so the result is `%C3%AA`.
- A character outside the BMP may require multiple UTF-8 bytes; `URLEncoder` represents **each byte** in `%HH` form rather than copying the character directly into the output.

Illustrative code:

```java
String text = "Cà phê & trà";

String encoded = URLEncoder.encode(
        text, StandardCharsets.UTF_8);

System.out.println(encoded);
// C%C3%A0+ph%C3%AA+%26+tr%C3%A0
```

Each byte after `%` is written as two hexadecimal characters. The space character ` ` is different: it is represented directly by `+` per form rules. The `&` sign becomes `%26`; otherwise, it could be interpreted by the form parser as starting a **new parameter pair**.

**Avoid mismatched charsets on both sides.** For example, `Café` encoded in ISO-8859-1 becomes `Caf%E9`, whereas UTF-8 produces `Caf%C3%A9`. If the client encodes in ISO-8859-1 but the server decodes in UTF-8, the result may be corrupted; this is an encoding agreement error and cannot be fixed by adjusting plus signs.

## 5. Encode both field name and value, then join form syntax

Suppose you want to construct data consisting of two fields:

- Field name `name` with value `"An Đức"`.
- Field name `note` with value `"A+B & C"`.

The right way is to **encode each name and each value**, then join with `=` and `&` created by the application itself:

```java
String body = "name="
        + URLEncoder.encode("An Đức", StandardCharsets.UTF_8)
        + "&note="
        + URLEncoder.encode("A+B & C", StandardCharsets.UTF_8);
```

When the field name is dynamic:

```java
static String pair(String name, String value) {
    return URLEncoder.encode(name, StandardCharsets.UTF_8)
            + "="
            + URLEncoder.encode(value, StandardCharsets.UTF_8);
}
```

This is an **illustrative method** in a class, requiring `URLEncoder`/`StandardCharsets` imports.

**Do not write:**

```java
String rawBody = "name=An Đức&note=A+B & C";
// WRONG if you want to keep = and & as syntax:
String wrong = URLEncoder.encode(
        rawBody, StandardCharsets.UTF_8);
```

The wrong approach escapes **all** `=` and `&` signs, causing the resulting string to no longer have the intended two-field-pair structure. **Syntactic** separators must be concatenated by application code *after* the data components have been encoded.

If a value contains `&` or `=`, they are escaped **inside the value**, rather than being allowed to create additional fields. This is a key reason to encode components separately.

## 6. Formatting when placed into a query string

`application/x-www-form-urlencoded` is also commonly used to represent **query parameter names and values**, depending on the server/framework contract:

```java
String query = "q="
        + URLEncoder.encode("a+b & c", StandardCharsets.UTF_8)
        + "&page="
        + URLEncoder.encode("2", StandardCharsets.UTF_8);

System.out.println(query);
// q=a%2Bb+%26+c&page=2
```

The snippet above is illustrative code inside a method. Each value is encoded separately; the `&` and `=` signs that form the structure **are not encoded**.

When concatenating to a URL:

```java
String url = "https://example.com/search?" + query;
```

This concatenation illustrates when a **fixed base URL is already valid** and parameters are properly form-encoded. In real applications, if the URL already has a query/fragment or dynamic components, you should use an appropriate URI/HTTP client builder tool and know whether that tool automatically encodes components to avoid double encoding.

**Do not use `URLEncoder` on the entire URL string**:

```java
// WRONG: also escapes :, /, ?, &, = that form the URL structure
URLEncoder.encode(
        "https://example.com/search?q=a b",
        StandardCharsets.UTF_8);
```

The result of the wrong call is **a form-encoded string** representing the entire URL as *a single data value*, rather than a URL with scheme, host, path, and query as originally intended.

## 7. Form encoding differs from general URI percent-encoding

According to RFC 3986 URI syntax, the position of a character determines whether it needs escaping. A character can be a **URI separator** in one component yet **data** in another.

Specifically:

- Form encoding uses `+` to represent a **space**.
- Standard URI percent-encoding represents a space as `%20`.
- A `+` sign **does not automatically mean a space in every kind of URI component**; converting `+` → space belongs to form decoding rules.
- `URLEncoder` escapes `/` to `%2F`. That is **inappropriate** if you want to keep `/` as a delimiter between path segments.
- `URLEncoder` also escapes `~`, even though `~` is in the unreserved set of RFC 3986.

Example distinguishing this using the `URI` constructor:

```java
URI uri = new URI(
        "https",
        "example.com",
        "/a b",
        "q=a b",
        null);

System.out.println(uri.toASCIIString());
// https://example.com/a%20b?q=a%20b
```

This snippet needs `import java.net.URI` and must declare or handle `URISyntaxException`. With the given input, the constructor builds **URI components** and space characters are percent-encoded as `%20`, not `+`.

**Caution:** the `URI` constructor does not automatically understand application form key/value pairs and does not replace encoding form data. Conversely, if you pass a value **that already contains `%HH`** into a constructor that treats it as an unencoded raw component, the `%` sign may be escaped again to `%25`. Decide at each layer whether data is **raw** or **encoded**.

The safe rule is to **identify the context before encoding**: form value, form-contract query field, path segment, full path, fragment, or a complete URI.

## 8. Decoding back with `URLDecoder.decode(String, Charset)`

Java 10 also has a `Charset`-based decoding overload:

```java
String raw = URLDecoder.decode(
        "C%C3%A0+ph%C3%AA+%26+tr%C3%A0",
        StandardCharsets.UTF_8);

System.out.println(raw);
// Cà phê & trà
```

Requires importing `java.net.URLDecoder` and `java.nio.charset.StandardCharsets`. This is an illustrative snippet inside a method.

The `URLDecoder` Javadoc specifies:

- `+` in a **form-encoded** string becomes a space.
- `%HH` is converted to a byte; consecutive escaped bytes are decoded according to the specified charset.
- Safe unescaped characters are preserved.
- Invalid escapes such as `%GG` can cause `IllegalArgumentException`.
- `s` or `charset` being `null` causes `NullPointerException`.

An example you must distinguish:

```java
URLDecoder.decode("a+b", StandardCharsets.UTF_8);   // "a b"
URLDecoder.decode("a%2Bb", StandardCharsets.UTF_8); // "a+b"
```

**Do not arbitrarily use `URLDecoder` for a URI path that does not carry form semantics.** If the path literally contains a `+` sign, decoding the path with a form decoder can turn it into a space, corrupting the content. If you need to process a URI, split the URI into appropriate components and use the right decoding tool for each component.

## 9. Round-trip only succeeds when both sides agree on charset and format

A useful check is:

```java
String original = "Cà phê & trà";
String encoded = URLEncoder.encode(
        original, StandardCharsets.UTF_8);
String decoded = URLDecoder.decode(
        encoded, StandardCharsets.UTF_8);

boolean same = original.equals(decoded); // true
```

When the input is a valid Java String, the charset can represent all necessary characters, and both sides use the same form encoding/decoding rules, the round-trip restores the content.

**Do not turn this statement into "every string is always preserved"**:

- A limited charset like US-ASCII or ISO-8859-1 cannot represent all Unicode characters.
- The `URLEncoder.encode(String,Charset)` Javadoc states explicitly: if the input is malformed or unmappable to a valid byte sequence in the charset, the erroneous data is replaced with the charset's replacement value.
- `URLDecoder` can also replace erroneous byte data according to the charset.
- Unicode has different representations that are visually/canonically equivalent, such as precomposed characters and combining diacritics; `URLEncoder` does not automatically normalize them into a single form.

If you need **strict encoding checks without silent replacement**, use `CharsetEncoder`/`CharsetDecoder` with `CodingErrorAction.REPORT` or appropriate validation before/after the encoding step. `URLEncoder` is convenient for form encoding, but it is not a strict Unicode validator for data requiring normalization or digital signatures.

## 10. Why does repeated encoding fail?

Suppose the original data is `"a b"`:

```java
String once = URLEncoder.encode(
        "a b", StandardCharsets.UTF_8);       // a+b

String twice = URLEncoder.encode(
        once, StandardCharsets.UTF_8);        // a%2Bb
```

The second time, `URLEncoder` sees `+` as a **literal plus sign in the new input string**, unaware that it previously represented a space, so it escapes it to `%2B`.

When decoded **once**:

```java
URLDecoder.decode("a%2Bb", StandardCharsets.UTF_8); // a+b
```

The result is **no longer** `"a b"`. If the server decodes it one more time it might become `"a b"`, but relying on multiple decoding steps like that is both fragile and prone to parsing discrepancies.

With an original string already containing `%20`:

```java
URLEncoder.encode("%20", StandardCharsets.UTF_8);
// %2520
```

`%` is escaped to `%25`. That is correct behavior for **raw data carrying a percent character**, but wrong when code accidentally treats an already encoded string as raw again.

**Principle:** at each data boundary, distinguish raw from encoded, encode **exactly once** before sending, and decode **exactly once** at the corresponding form parsing layer. Do not interleave manual escape concatenation and then call the encoder again.

## 11. Null, charset configuration, and exceptions

`URLEncoder.encode(String, Charset)` has a clear contract:

```java
// The calls below will throw NullPointerException at runtime:
URLEncoder.encode(null, StandardCharsets.UTF_8);
URLEncoder.encode("x", (Charset) null);
```

Requires importing `java.nio.charset.Charset`, `StandardCharsets`, and `java.net.URLEncoder`. If a field has a nullable value, decide the policy before encoding:

- **Value required:** check with `Objects.requireNonNull(value, "fieldName")` or a business validator.
- **Omit parameter when absent:** do not create that key/value pair.
- **Use empty string when absent:** use `""` only if the contract **truly** defines null as equivalent to an empty value.

Do not blindly use `String.valueOf(null)` to produce the string `"null"` unless that is genuinely the data you want to send.

Some errors during decoding:

```java
// URLDecoder.decode("%GG", StandardCharsets.UTF_8);
// IllegalArgumentException due to invalid escape
```

Unlike the `encode(String,String)` overload based on a charset name, the overload accepting `Charset` **has no checked `UnsupportedEncodingException` merely for name configuration**. With a charset coming from user input, `Charset.forName(name)` can throw a configuration exception before calling the encoder; validate against an allowed list of charsets.

## 12. Runnable Java 17+ example with deterministic output

Create the file `FormEncodingDemo.java`:

```java
import java.net.URI;
import java.net.URLEncoder;
import java.net.URLDecoder;
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;

public class FormEncodingDemo {

    static final Charset UTF8 = StandardCharsets.UTF_8;

    static String form(String s) {
        return URLEncoder.encode(s, UTF8);
    }

    static void check(String name, Runnable action) {
        try {
            action.run();
            System.out.println(name + "=none");
        } catch (NullPointerException | IllegalArgumentException ex) {
            System.out.println(name + "="
                    + ex.getClass().getSimpleName());
        }
    }

    public static void main(String[] args) throws Exception {
        // "Cà phê & trà", written with Unicode escapes for console-independent testing.
        String vietnamese = "C\u00E0 ph\u00EA & tr\u00E0";
        String encoded = form(vietnamese);

        System.out.println("utf8=" + encoded);
        System.out.println("roundTrip="
                + vietnamese.equals(
                        URLDecoder.decode(encoded, UTF8)));

        System.out.println("safe=" + form("Az09-._*"));
        System.out.println("space=" + form("a b"));
        System.out.println("plus=" + form("a+b"));
        System.out.println("percent=" + form("50%"));
        System.out.println("delimiters=" + form("a&b=c"));

        System.out.println("query=q="
                + form("a+b & c")
                + "&page=" + form("2"));

        System.out.println("decodePlus="
                + URLDecoder.decode("a+b", UTF8));
        System.out.println("decodeLiteralPlus="
                + URLDecoder.decode("a%2Bb", UTF8));

        String once = form("a b");
        System.out.println("double=" + form(once));

        String latin1 = URLEncoder.encode(
                "Caf\u00E9", StandardCharsets.ISO_8859_1);
        System.out.println("latin1=" + latin1);
        System.out.println("latin1RoundTrip="
                + "Caf\u00E9".equals(URLDecoder.decode(
                        latin1, StandardCharsets.ISO_8859_1)));
        System.out.println("wrongCharsetSame="
                + "Caf\u00E9".equals(
                        URLDecoder.decode(latin1, UTF8)));

        System.out.println("uri="
                + new URI("https", "example.com",
                        "/a b", "q=a b", null).toASCIIString());

        check("nullText", () -> URLEncoder.encode(
                (String) null, UTF8));
        check("nullCharset", () -> URLEncoder.encode(
                "x", (Charset) null));
        check("badEscape", () -> URLDecoder.decode(
                "%GG", UTF8));
    }
}
```

Run on JDK 17 or later:

```bash
javac FormEncodingDemo.java
java FormEncodingDemo
```

Output:

```text
utf8=C%C3%A0+ph%C3%AA+%26+tr%C3%A0
roundTrip=true
safe=Az09-._*
space=a+b
plus=a%2Bb
percent=50%25
delimiters=a%26b%3Dc
query=q=a%2Bb+%26+c&page=2
decodePlus=a b
decodeLiteralPlus=a+b
double=a%2Bb
latin1=Caf%E9
latin1RoundTrip=true
wrongCharsetSame=false
uri=https://example.com/a%20b?q=a%20b
nullText=NullPointerException
nullCharset=NullPointerException
badEscape=IllegalArgumentException
```

**Explanation of key results:**

1. `utf8=...` explicitly records the UTF-8 percent bytes for `à`, `ê`, `&`, and spaces.
2. `roundTrip=true`: encoding/decoding with the same UTF-8 restores the original string.
3. `safe=Az09-._*`: form safe characters remain unchanged.
4. `space=a+b` and `plus=a%2Bb`: a space and a plus sign have **two different meanings**.
5. `percent=50%25`, `delimiters=a%26b%3Dc`: escapes characters that could cause syntax confusion.
6. `query=...&page=2`: values are encoded separately; the separator between pairs remains syntax.
7. `decodePlus=a b` vs. `decodeLiteralPlus=a+b`: form decoding distinguishes `+` from `%2B`.
8. `double=a%2Bb`: a string already form-encoded should not be fed back into the encoder as raw.
9. `latin1=...` and `wrongCharsetSame=false`: encoding/decoding charsets must match; UTF-8 does not automatically read ISO-8859-1 bytes correctly.
10. `uri=...%20...`: URI component encoding can use `%20` for spaces instead of form's `+`.
11. The three error lines illustrate null arguments and an invalid escape; the `check` helper logs the **exception class name**, independent of JDK messages.

The program only manipulates Strings in memory: it sends no network requests, creates no extra files, and does not rely on the console's Vietnamese display encoding. Output can be verified via ASCII stdout.

## 13. What should tests cover?

When writing unit tests for form/query building logic, check both the **encoded value** and **decoded semantics**:

### Normal case

```java
String a = URLEncoder.encode("hello world",
        StandardCharsets.UTF_8);
// assertEquals("hello+world", a)
```

### Separators and plus signs

```java
String a = URLEncoder.encode("A+B & C",
        StandardCharsets.UTF_8);
// assertEquals("A%2BB+%26+C", a)
```

### Multi-byte Unicode

```java
String input = "C\u00E0 ph\u00EA";
String encoded = URLEncoder.encode(input,
        StandardCharsets.UTF_8);
// assertEquals("C%C3%A0+ph%C3%AA", encoded)
```

### Round-trip

```java
String restored = URLDecoder.decode(encoded,
        StandardCharsets.UTF_8);
// assertEquals(input, restored)
```

These are illustrative snippets; `assertEquals` is the common style in JUnit Jupiter when the project has configured a test library.

Additional tests:

- Empty string `""` → result `""`; not the same as null.
- ASCII-only string requiring no escaping → unchanged.
- Original `%` sign → `%25`; do not accidentally "decode first then re-encode".
- Raw containing `+` → `%2B`, decodes back to a plus sign.
- Data with multiple fields → `&` and `=` between **pairs** remain intact; inside values they must be encoded.
- `encode(null, UTF_8)`, `encode(value, null)` → `NullPointerException`.
- `decode("%GG", UTF_8)` → `IllegalArgumentException`.
- Strings with non-ASCII characters → shared encode/decode charset.
- Input with Unicode characters in two different normalization forms → if business logic needs canonical comparison, normalize separately before encoding.

Do not write tests relying on the environment's default charset if the data protocol explicitly defines UTF-8.

## 14. Putting data into an HTTP POST `application/x-www-form-urlencoded`

With the current Java HTTP Client (since Java 11), a request can use a form-encoded body. Example:

```java
String body = "name="
        + URLEncoder.encode("An Đức", StandardCharsets.UTF_8)
        + "&note="
        + URLEncoder.encode("A+B & C", StandardCharsets.UTF_8);

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://example.com/form"))
        .header("Content-Type",
                "application/x-www-form-urlencoded; charset=UTF-8")
        .POST(HttpRequest.BodyPublishers.ofString(
                body, StandardCharsets.UTF_8))
        .build();
```

This is an **illustrative request-building snippet**; it does not actually send the request. Requires importing `java.net.URI`, `java.net.URLEncoder`, `java.nio.charset.StandardCharsets`, and `java.net.http.HttpRequest`. `example.com` is just an example address, not a verified real API.

There are two encoding layers here:

1. `URLEncoder` creates **form syntax** for each name/value, containing ASCII sequences like `%C3%A0` and `+`.
2. `BodyPublishers.ofString(..., UTF_8)` converts the body string into **bytes sent over HTTP**; because the body is already ASCII after form encoding, the escape contents remain intact.

The `Content-Type` header describes the body format; the header does not automatically encode the fields. If using an HTTP framework, check whether the framework already builds/encodes form fields so you do not accidentally encode twice.

With a GET query, how data is passed also depends on whether the server interprets the query according to form semantics. Do not assume every system reads `+` as a space in every URI component; follow the endpoint contract.

## 15. Common mistakes when using `URLEncoder.encode(String, Charset)`

| Misconception / usage | Problem | Correct approach |
| --- | --- | --- |
| `URLEncoder.encode(fullUrl, UTF_8)` | Also encodes `:`, `/`, `?`, and separators, losing URI structure | Encode **each data field**, build URI by component |
| `URLEncoder.encode("a b", UTF_8)` expecting `a%20b` | Confusing form encoding with URI percent encoding | Form uses `a+b`; URI has separate rules |
| Putting raw `a+b` data into a form | Form decoder interprets `+` as a space | Encode the plus sign as `%2B` |
| Encoding `"a=1&b=2"` as a single block | Syntactic `=` and `&` get escaped | Encode key/value first, then join with `=` and `&` |
| Double-encoding `a b` | `a+b` becomes `a%2Bb`, wrong meaning if decoded once | Track raw/encoded and encode once |
| Using default `encode(String)` | This overload is deprecated and depends on the default charset | `encode(text, StandardCharsets.UTF_8)` |
| Encoding UTF-8, decoding ISO-8859-1 | Non-ASCII characters are corrupted | Both sides agree on the charset |
| Decoding an entire path with `URLDecoder` | May turn `+` in the path into a space | Use a URI parser/decoder appropriate for the component |
| Assuming the encoder is HTML escaping | May fail to protect when using text in HTML/JS | Apply context-specific escaping/encoding for the output |
| Assuming form encoding protects against SQL injection | Unrelated to SQL query mechanisms | Use prepared statements/parameterized queries |
| Thoughtlessly using `String.valueOf(null)` | Turns null into the literal string `"null"` | Explicit omit/reject/default policy |
| Expecting malformed Unicode input to always throw an exception | Javadoc permits replacement when unencodable | Validate/encode strictly with CharsetEncoder when needed |
| Treating `URI` and `URLEncoder` as the same API | URI manages component structure; form encoding manages field data | Choose the right tool for the context |

## 16. Self-check exercises

### Question 1: spaces and plus signs

```java
var a = URLEncoder.encode("x y", StandardCharsets.UTF_8);
var b = URLEncoder.encode("x+y", StandardCharsets.UTF_8);
```

What is the result?

**Answer:** `a` is `x+y`; `b` is `x%2By`. A form decoder reverses `+` to a space and `%2B` to a literal plus sign.

### Question 2: why not encode the entire query?

```java
URLEncoder.encode("q=java&lang=vi", StandardCharsets.UTF_8);
```

Is this suitable if you want two parameters `q` and `lang`?

**Answer:** No. `=` and `&` are escaped as data, so the structure can no longer be split into two pairs. Encode `q`, `java`, `lang`, `vi` separately and then join with delimiters.

### Question 3: UTF-8 data round-trip

```java
String value = "C\u00E0 ph\u00EA";
String encoded = URLEncoder.encode(value, StandardCharsets.UTF_8);
String restored = URLDecoder.decode(encoded, StandardCharsets.UTF_8);
```

Is `restored.equals(value)` true?

**Answer:** True for this sample string. With the same UTF-8 charset on both sides, a valid Unicode string is restored after one encode and one decode.

### Question 4: when the input is a complete URL

```java
String url = "https://example.com/a b?q=x+y";
```

Should you call `URLEncoder.encode(url, UTF_8)` to "fix the URL"?

**Answer:** No. This is a string with multiple URI components. You need to handle scheme/host/path/query according to their structure; the plus sign in the query must be understood according to the endpoint's contract. Do not apply the form encoder to the entire URL.

### Question 5: Unicode difficult to represent with another charset

Using ISO-8859-1 to form-encode a Vietnamese character that this charset cannot represent. Does the encoder always throw a checked exception?

**Answer:** No. The `encode(String,Charset)` Javadoc describes replacing malformed input or unencodable characters with the charset's replacement values. If detecting data errors is mandatory, check the charset/Unicode with a separate strict mechanism.

### Question 6: correctness of URL decoding

```java
URLDecoder.decode("a+b", StandardCharsets.UTF_8);
URLDecoder.decode("a%2Bb", StandardCharsets.UTF_8);
```

Are the two results the same?

**Answer:** No. The results are `"a b"` and `"a+b"`, respectively. The decoding step must match the form format and not be applied indiscriminately to every URI component.

## 17. Checklist for applying to form data

Before calling `URLEncoder.encode(String,Charset)`, confirm:

1. **Is this a form field name/value or another URI component?** Do not encode the entire URL.
2. **Is the input still raw or already encoded?** Avoid double encoding.
3. **What is the charset on both sides?** Prefer UTF-8 if the protocol/endpoint specifies it.
4. **Are there non-ASCII characters in tests?** Without them, charset bugs are hard to catch.
5. **Do values contain spaces, `+`, `%`, `&`, `=`?** Thoroughly test easily confused characters.
6. **Are field names dynamic?** Encode both names and values.
7. **Are there null values?** Decide to reject, omit, or default before encoding.
8. **After encoding, who joins the `&` and `=` delimiters?** Only the form-building layer should add delimiters.
9. **Does the framework/HTTP client already encode fields?** Do not encode further if already handled properly.
10. **Does the receiving side use a corresponding URLDecoder/form parser?** Do not arbitrarily interpret `+` as a space in a path.
11. **Is Unicode normalization or a byte-exact signature required?** Determine normalization and charset before encoding.
12. **Are input and output security checked according to context?** Form encoding does not replace validation, HTML escaping, or parameterized SQL.

## Conclusion

`URLEncoder.encode(String, Charset)` is a **Java 10+** API used to convert **a form data field** into `application/x-www-form-urlencoded` form with an explicit charset. Not every character in a URL is handled like a form: specifically **space → `+`**, **literal `+` → `%2B`**, special characters are escaped based on **charset bytes**, and Unicode data typically uses UTF-8.

Correct code needs to encode **each key/value**, join `=` and `&` as syntax, encode only **once**, and use `URLDecoder.decode(String,Charset)` where form data is received when needed. Do not use `URLEncoder` to encode an entire URL or URI path. This knowledge remains fully applicable in current Java.

## Official references

- [Java SE 26 — `URLEncoder`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/URLEncoder.html): `application/x-www-form-urlencoded` semantics, rules for `+`/`%HH`, `encode(String,Charset)` overload since Java 10, handling null and unencodable characters.
- [Java SE 26 — `URLDecoder`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/URLDecoder.html): decoding `+`/`%HH`, `decode(String,Charset)` overload since Java 10, malformed escape exceptions.
- [Java SE 26 — `StandardCharsets`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/StandardCharsets.html): `UTF_8` and `ISO_8859_1` constants.
- [Java SE 26 — `CharsetEncoder`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/CharsetEncoder.html): controlling handling of unencodable characters.
- [Java SE 26 — `java.net.URI`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/URI.html): representing and constructing URI components.
- [RFC 3986 — Uniform Resource Identifier: Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): URI rules and differences from form-url-encoding.
- [Java SE 26 — `HttpRequest.BodyPublishers`](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html): converting a body string to bytes by charset when sending HTTP.
