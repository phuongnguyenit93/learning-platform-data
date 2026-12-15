# Java 10 — Distinguishing Form Field Encoding from Whole-URI Encoding

## 1. Purpose and scope

Java 10 added two overloads that directly accept a `Charset` object:

- `URLEncoder.encode(String, Charset)`;
- `URLDecoder.decode(String, Charset)`.

The class name `URLEncoder` can easily mislead learners into thinking it is a **general-purpose URL/URI encoder**. In reality, this class's contract is to encode data in the **`application/x-www-form-urlencoded`** format, used for **form field names and values**. `URLDecoder` performs the reverse for **that form format**. It is not a parser or decoder for an entire URI.

This lesson clarifies the differences between:

1. **Encoding a form field**: a field name or value before assembling a `key=value` pair.
2. **Assembling form/query content**: combining encoded pairs using `=` and `&`, according to the data contract.
3. **Constructing a URI**: preserving the `scheme://authority/path?query#fragment` structure, where `/`, `?`, `&`, `=`, and `#` play different roles depending on the component.
4. **Encoding URI components**: path, path segment, query, fragment, and user-info have **different valid character sets and separator meanings**.
5. **Form decoding** vs. **URI percent-encoding decoding**: especially differing on the `+` character.

After this lesson, you will be able to safely build form bodies and query parameters, avoid double-encoding, use `URI` in its proper role, test with Vietnamese text and special characters, and recognize risks when decoding URLs at the wrong layer.

**Version scope:** `URLEncoder`, `URLDecoder`, and `URI` are not new classes in Java 10. The notable addition is the **`String, Charset`** overload of the two form encoding/decoding utilities; they continue to work in Java 17, 21, and modern JDKs. Complete examples are compiled with `javac --release 10` and also run on newer Java versions.

## 2. A URI has structure; a field value is data

URI example:

```text
https://example.org/search?q=C%2B%2B+%26+Java&page=2#results
|___|   |_________| |_____| |_______________________| |_____|
scheme   authority    path             query             fragment
```

In the string above:

- `https` is the scheme.
- `example.org` is the host in the authority part.
- `/search` is the path.
- `q=C%2B%2B+%26+Java&page=2` is the **raw query**. In the **form-style query convention** of the example, `&` separates pairs and `=` separates name–value.
- `#results` is the fragment, not part of the query.

A form field has name `q` and actual value `C++ & Java`. When properly encoding **only the value**, we get `C%2B%2B+%26+Java`. This result is **data inside the query**, not a full URI.

Core principle:

> **Encode each component's data according to that component's rules, and only then assemble the structure. Do not encode an entire URL with `URLEncoder` and do not decode an entire URL with `URLDecoder`.**

Why? Because if `:`, `/`, `?`, `#` of a URL are treated as "data characters needing escaping", they lose their separator roles. Conversely, if data is decoded too early, `&`, `=`, or `/` located **inside values** can be mistaken for structural separators.

### 2.1. Same character, different roles depending on position

| Character | Inside a form field value | Inside a URI |
|---|---|---|
| Space | `+` per form-url-encoding | Typically percent-encoded as `%20` when used in a URI |
| Literal `+` | `%2B` to avoid being interpreted as a space | Can be a valid `+` character in some components; URI percent-decoding **does not** automatically turn `+` into a space |
| `/` | `%2F` if it is field data | Separates path segments; a slash inside a **segment name** has a distinct meaning |
| `?` | `%3F` if it is field data | Starts the query when in the proper syntactic position |
| `#` | `%23` if it is field data | Starts the fragment |
| `&` | `%26` if it is field data | Usually joins pairs in a **form-style** query, not a mandatory semantic rule of every URI query |
| `=` | `%3D` if it is field data | Usually separates name and value in a form-style query |
| `%` | `%25` if it is a literal percent in a field | Introduces a `%HH` escape in a URI |
| Vietnamese characters | Converted to UTF-8 bytes then percent-encoded | May be percent-encoded per component rules; a URI is not always an HTML form |

**Distinction needed:** `?`, `&`, and `=` can appear legitimately in certain URI components; how an application interprets a query into pairs is not enforced by the `URI` class itself. An API may use a query syntax different from form encoding. Only choose `URLEncoder` when the partner **actually expects `application/x-www-form-urlencoded` syntax** for that data.

## 3. Java 10: what does `URLEncoder.encode(String, Charset)` do?

Signature:

```java
public static String encode(String s, Charset charset)
```

This is an API signature for reference, not a method to define yourself.

According to the Javadoc, `URLEncoder` uses form-url-encoding rules:

- ASCII letters `A-Z`, `a-z`, and digits `0-9` remain unchanged.
- Period `.`, hyphen `-`, asterisk `*`, and underscore `_` remain unchanged.
- ASCII space is encoded as `+`.
- Remaining characters requiring encoding are converted into bytes using the provided `Charset`; each byte becomes a `%HH` escape.
- The charset should be specified explicitly. `StandardCharsets.UTF_8` is the common choice and is supported by Java.

Example:

```java
var utf8 = StandardCharsets.UTF_8;

String a = URLEncoder.encode("C++", utf8);    // C%2B%2B
String b = URLEncoder.encode("C C", utf8);    // C+C
String c = URLEncoder.encode("a/b", utf8);    // a%2Fb
String d = URLEncoder.encode("a&b=c", utf8);  // a%26b%3Dc
```

This is a snippet inside a method, requiring imports for `java.net.URLEncoder` and `java.nio.charset.StandardCharsets`.

### 3.1. The `+` sign has two meanings to keep separate

Suppose:

```text
Original value   Form encoded
C++              C%2B%2B
C C              C+C
C+C              C%2BC
```

In `application/x-www-form-urlencoded`:
- `+` in an **encoded** string represents a **space**.
- `%2B` represents a **literal** plus sign.

If you concatenate `"C++"` directly into a form-style query **without encoding**, a receiver using `URLDecoder` can interpret `C++` as `C  `, i.e., two spaces. That is a real data transmission bug, not merely a formatting issue.

### 3.2. Why are `*` and `~` also worth noting?

`URLEncoder` preserves `*` yet percent-encodes `~`. In RFC 3986 URI syntax, `~` is one of the unreserved characters, while `*` belongs to reserved/sub-delims. This is another sign that **form-url-encoding is not identical to a percent-encoder for all URI components**.

Do not assume every "URL encode" tool across all frameworks produces byte-identical output. Follow the **contract of the format in use**, and test the relevant special characters.

### 3.3. Do not use the overload without a charset parameter

`URLEncoder.encode(String)` is an older overload marked **deprecated** because it depends on the platform/JVM default charset and can yield different results across environments. Do not use it in new code.

```java
// Preferred:
String encoded = URLEncoder.encode(value, StandardCharsets.UTF_8);

// Do not pick the charset-less overload just to save a few characters:
// URLEncoder.encode(value);
```

This is a code snippet where `value` is assumed to be a String. `encode(String, String charsetName)` remains a valid API if an encoding name is needed, but Java 10's `encode(String, Charset)` overload is clearer when `StandardCharsets.UTF_8` is available and avoids looking up an encoding name at runtime.

Even though JDK 18+ uses UTF-8 as the default charset in many APIs under JEP 400, that does **not** make relying on defaults good practice for exchanged data; declare the charset per the contract between both ends.

## 4. The reverse: `URLDecoder.decode(String, Charset)`

Signature:

```java
public static String decode(String s, Charset charset)
```

`URLDecoder` is intended to **decode strings produced according to `application/x-www-form-urlencoded`**, specifically:

- `+` reverts to a space character;
- `%HH` escapes are interpreted as bytes, then into characters per the given charset;
- characters not needing decoding remain unchanged;
- malformed `%` escape sequences can throw `IllegalArgumentException`, and should not be treated as validated data.

Example:

```java
String keyword = URLDecoder.decode(
        "C%2B%2B+%26+Java", StandardCharsets.UTF_8);
// keyword = "C++ & Java"

String wrong = URLDecoder.decode("C++", StandardCharsets.UTF_8);
// wrong = "C  " (two spaces after C)
```

This is a snippet inside a method, requiring imports for `URLDecoder` and `StandardCharsets`.

**Very important:** `URLDecoder` is **not** "decode any URI". If a URI has a literal `+` in a path or query that does not apply form semantics, calling `URLDecoder` can alter the data incorrectly.

### 4.1. Escape errors and data quality

Example:

```java
URLDecoder.decode("%G1", StandardCharsets.UTF_8);
// IllegalArgumentException: % sequence lacks two valid hex digits
```

This is a snippet intentionally triggering an exception. `URLDecoder` does not replace a **full URI parser** or a **data validator**. A syntactically valid percent-escape is not guaranteed to correspond to valid UTF-8 bytes; in some cases invalid bytes may be replaced with the charset's replacement character. If data must be strict valid UTF-8 with no errors, establish an appropriate validation pipeline (for example, a decoder configured with `CodingErrorAction.REPORT`) at the right layer.

### 4.2. Encode/decode pairs need the same charset

```java
String raw = "Xin chào";
String encoded = URLEncoder.encode(raw, StandardCharsets.UTF_8);
String restored = URLDecoder.decode(encoded, StandardCharsets.UTF_8);

boolean same = raw.equals(restored); // true
```

This is a snippet inside a method. If the writer uses UTF-8 while the reader uses a different charset, non-ASCII characters can become garbled even if the `%` escapes are syntactically valid.

## 5. The right way to construct `application/x-www-form-urlencoded`

A form body typically has the structure:

```text
encodedName1=encodedValue1&encodedName2=encodedValue2
```

**Encode only the field names and values**; the `=` and `&` signs used to join the structure **are added after encoding**.

Assembly rules:

1. Take the raw field name.
2. `URLEncoder.encode(name, utf8)`.
3. Take the raw field value.
4. `URLEncoder.encode(value, utf8)`.
5. Join `nameEncoded + "=" + valueEncoded`.
6. Join pairs with `&`.
7. The receiver splits on **raw** `&` and `=` signs; only then does it decode each name/value separately per form semantics.

**Why encode the field name too?** Field names can also contain spaces, `&`, `=`, or Unicode. If left unencoded, the parser can mistake part of the name for a separator.

### 5.1. Wrong and right

Suppose:
- name = `"full name"`;
- value = `"An & Bình + 50%"`.

Direct concatenation is wrong:

```text
full name=An & Bình + 50%
```

The `&` in the value can be interpreted as starting a second pair, `+` as a space, and `%` does not form a valid escape. The spaces also violate form rules.

Correctly encoded:

```text
full+name=An+%26+B%C3%ACnh+%2B+50%25
```

In the result:
- `full name` → `full+name`;
- spaces in value → `+`;
- `&` is **data** → `%26`;
- `ì` in `Bình` is UTF-8 converted to `%C3%AC`;
- literal `+` → `%2B`;
- literal `%` → `%25`.

If the original string contains `=`, it must also be encoded to `%3D` **inside the value**, so it is not confused with the separator between name and value.

## 6. Complete program 1: encoding individual form fields

File **`FormFieldDemo.java`**:

```java
import java.net.URLEncoder;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;

public class FormFieldDemo {
    public static void main(String[] args) {
        var utf8 = StandardCharsets.UTF_8;
        String name = "full name";
        String value = "An & Bình + 50%";

        String body = URLEncoder.encode(name, utf8)
                + "=" + URLEncoder.encode(value, utf8);
        String[] parts = body.split("=", 2);

        System.out.println("body=" + body);
        System.out.println("decodedName="
                + URLDecoder.decode(parts[0], utf8));
        System.out.println("decodedValue="
                + URLDecoder.decode(parts[1], utf8));
        System.out.println("plusEncoded="
                + URLEncoder.encode("C++", utf8));
        System.out.println("spaceEncoded="
                + URLEncoder.encode("C C", utf8));

        try {
            URLDecoder.decode("%G1", utf8);
        } catch (IllegalArgumentException ex) {
            System.out.println("badPercentRejected=true");
        }
    }
}
```

Compile/run commands:

```bash
javac --release 10 -encoding UTF-8 FormFieldDemo.java
java FormFieldDemo
```

**Exact stdout:**

```text
body=full+name=An+%26+B%C3%ACnh+%2B+50%25
decodedName=full name
decodedValue=An & Bình + 50%
plusEncoded=C%2B%2B
spaceEncoded=C+C
badPercentRejected=true
```

**Explanation:**

- `body` is a form-encoded string consisting of **one pair**. The `=` sits between two **already encoded** parts, so it can be split at the first equals sign.
- `String.split("=", 2)` limits to at most two parts in the demo; a system with multiple fields must split pairs on `&` first.
- Both name and value are decoded **separately** after splitting.
- The `C++` test confirms literal plus signs must become `%2B`; `C C` confirms spaces become `+`.
- `URLDecoder.decode("%G1", utf8)` intentionally supplies an invalid escape, and the program checks only the exception type, not depending on the default message.

**Note:** this example builds **a single pair** manually to clarify the rule. It is not a complete HTTP parser library; in applications with multiple values for the same name, or needing control over duplicate keys, field order, empty fields, field count, and size limits, use a parser/form framework with an appropriate contract or write dedicated handling logic with full tests.

## 7. Query parameters can use form-style encoding, while an entire URI cannot

Many HTTP services interpret the query part according to name–value pair conventions similar to form encoding:

```text
https://example.org/search?q=C%2B%2B+%26+Java&page=2
                           |______________|
                           encoded value of q
```

In this example:
- `https://example.org/search?` is **URI structure**.
- `q=` and `&page=2` are **intentionally added separators**.
- `URLEncoder.encode("C++ & Java", utf8)` applies only to the **value of `q`**.
- The receiver splits each pair, then uses form decoding on the **names/values**.

If an API uses a different query grammar, do not assume every `+` in a query means a space. `java.net.URI` only supports representing/splitting URIs; it does not mandate that every query follow `key=value` pairs.

### 7.1. `URI.create` accepts a URI string that already has proper escapes

When the query is already properly encoded and assembled:

```java
String encodedTerm = URLEncoder.encode(
        "C++ & Java", StandardCharsets.UTF_8);
URI uri = URI.create(
        "https://example.org/search?q=" + encodedTerm + "&page=2");
```

This snippet needs `URI`, `URLEncoder`, `StandardCharsets` imports. `URI.create(String)` parses **a syntactically prepared URI string**. `%2B` and `%26` remain escapes in the raw URI, rather than turning into `%252B`.

**Do not concatenate user input arbitrarily into scheme, host, or path.** This pattern uses a code-controlled base URL and only appends an **encoded query value**. For hosts or other input-driven components, use a URI builder library with APIs distinguishing each component type and appropriate validation/allowlist rules.

## 8. How does `URI.getRawQuery()` differ from `URI.getQuery()`?

`java.net.URI` provides two methods:

- `getRawQuery()`: the query part **preserving `%HH` escapes**.
- `getQuery()`: returns the query after **percent-decoding** escapes per URI rules; **does not** apply the form `+` → space rule.

This is a critical difference when the query contains `%26` (a literal `&` as data) or `%3D` (a literal `=` as data).

Example:

```text
Raw query:
q=C%2B%2B+%26+Java&page=2

URI.getQuery():
q=C+++&+Java&page=2

Value of q after splitting raw query and form-decoding:
C++ & Java
```

If you take `getQuery()` and then split on `&`, `%26` (which was data) has already been decoded into `&`, making the parser think there is a new parameter. The **split first, decode later** order is essential.

### 8.1. Rules for parsing form-style queries

For a raw query known to use form-style encoding:

1. Take `uri.getRawQuery()`, **not** `getQuery()`.
2. Split pairs by raw `&` signs.
3. Within each pair, split at the **first** `=` sign. Literal `=` inside values must be encoded as `%3D` when building the form.
4. `URLDecoder.decode(rawName, utf8)` and `URLDecoder.decode(rawValue, utf8)`.
5. Define policies for duplicate keys, empty parameters, pairs without `=`, and escape errors.
6. Control input count/length if data comes from outside.

**Apply the steps above only to a query specified by the protocol as form-style.** A URI can contain a non-key-value query; `URI.getRawQuery()` cannot guess the application's grammar.

## 9. Complete program 2: query, path, and double-encoding

File **`QueryUriDemo.java`**:

```java
import java.net.URI;
import java.net.URLEncoder;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.Map;

public class QueryUriDemo {
    static Map<String, String> parseFormQuery(String rawQuery) {
        var values = new LinkedHashMap<String, String>();

        for (String part : rawQuery.split("&", -1)) {
            int equalIndex = part.indexOf('=');
            if (equalIndex < 0) {
                throw new IllegalArgumentException("Missing equals sign");
            }

            String key = URLDecoder.decode(
                    part.substring(0, equalIndex),
                    StandardCharsets.UTF_8);

            String value = URLDecoder.decode(
                    part.substring(equalIndex + 1),
                    StandardCharsets.UTF_8);

            if (values.putIfAbsent(key, value) != null) {
                throw new IllegalArgumentException("Duplicate query key");
            }
        }
        return values;
    }

    public static void main(String[] args) throws Exception {
        String term = "C++ & Java";
        String query = "q=" + URLEncoder.encode(
                term, StandardCharsets.UTF_8) + "&page=2";

        URI uri = URI.create("https://example.org/search?" + query);

        System.out.println("uri=" + uri.toASCIIString());
        System.out.println("rawQuery=" + uri.getRawQuery());
        System.out.println("uriQueryDecoded=" + uri.getQuery());

        var parsed = parseFormQuery(uri.getRawQuery());
        System.out.println("termRoundTrip="
                + term.equals(parsed.get("q")));
        System.out.println("page=" + parsed.get("page"));

        URI path = new URI(
                "https", "example.org", "/docs/a b", null);
        System.out.println("pathUri=" + path.toASCIIString());

        System.out.println("formEncodedPath="
                + URLEncoder.encode(
                    "/docs/a b", StandardCharsets.UTF_8));

        URI doubleQuoted = new URI(
                "https", "example.org", "/search",
                "q=" + URLEncoder.encode(
                    "C++", StandardCharsets.UTF_8),
                null);
        System.out.println("doubleQuoted="
                + doubleQuoted.toASCIIString());
    }
}
```

Compile and run:

```bash
javac --release 10 -encoding UTF-8 QueryUriDemo.java
java QueryUriDemo
```

**Exact stdout:**

```text
uri=https://example.org/search?q=C%2B%2B+%26+Java&page=2
rawQuery=q=C%2B%2B+%26+Java&page=2
uriQueryDecoded=q=C+++&+Java&page=2
termRoundTrip=true
page=2
pathUri=https://example.org/docs/a%20b
formEncodedPath=%2Fdocs%2Fa+b
doubleQuoted=https://example.org/search?q=C%252B%252B
```

### 9.1. What is proven?

**A — Correct form parameter:**
- `q` has original value `C++ & Java`.
- Encode the **value** to `C%2B%2B+%26+Java`.
- Concatenate `q=...&page=2` onto a known URL.
- `getRawQuery()` preserves escapes to split pairs accurately and decode each part.
- `termRoundTrip=true` confirms recovering the exact original string.

**B — `URI.getQuery()` is not a form decoder:**
- The result `q=C+++&+Java&page=2` has percent-decoded `%26` into `&`.
- The `+` signs remain `+` because URI decoding does not apply form's space convention.
- If code uses `getQuery()` and splits on `&`, `q`'s data can be split incorrectly.

**C — URI paths follow different rules:**
- The constructor `new URI("https", "example.org", "/docs/a b", null)` accepts an unescaped path and quotes the space character to `%20`.
- `URLEncoder.encode("/docs/a b", utf8)` yields `%2Fdocs%2Fa+b`: the slashes are escaped, and the space becomes `+`.
- Therefore `URLEncoder` cannot be used as a general-purpose "encode whole path" function.

**D — Double encoding:**
- The `new URI(scheme, authority, path, query, fragment)` constructor with unescaped components handles quoting for the components.
- If you pass into the `query` parameter a string already containing `%2B` escapes from `URLEncoder`, the `%` sign gets quoted again to `%25`.
- The result `C%252B%252B` is a **double-encoded URI** relative to the intended query value.

**API usage convention:** either supply **unescaped components** to a URI constructor with a self-quoting contract, or build **a properly escaped URI string** to pass to `URI.create(...)`. Do not mix the two stages and expect the constructor to detect which parts are already encoded.

### 9.2. The demo parser has clear limits

`parseFormQuery` in the example is written to illustrate a policy: requiring each pair to have `=` and **rejecting duplicate keys** with `IllegalArgumentException`. It is not a full HTTP parser:
- Does not handle a `null` raw query;
- Does not allow pairs without `=`, though some servers/frameworks have conventions for that;
- Does not store multiple values per key;
- Does not limit field count/data size;
- Does not perform extra validation on keys or malformed charsets.

Real applications should use framework-supported parsers or extend properly per partner contract, testing duplicate keys, empty fields, oversized inputs, and bad escapes. **Do not copy a minimal parser and advertise it as a security library.**

## 10. Path, path segment, query, and fragment do not share one common encoder

`URI` has components with different semantics. Encoding must follow the **data's exact position**.

### 10.1. Path and slashes

Example:

```text
https://example.org/files/a/b
                         ^ slash separating segments
```

If a filename or identifier is the **single string** `"a/b"`, the slash **is data of one segment**, not a boundary between two segments. A path builder accepting only a `String path` may treat that slash as a separator.

Therefore:
- **Encoding the entire path with `URLEncoder`:** wrong because structural slashes become `%2F` and spaces become `+`.
- **Directly concatenating an unencoded segment into a path:** wrong because a slash inside the segment becomes a separator.
- **Using a path-segment encoder/builder with a dedicated contract:** the appropriate choice when you truly need to pass a segment with special characters.

Do not assume `new URI(..., path, ...)` always protects a slash **inside segment data**. It takes the **entire path component**, so slashes can remain valid separators. Frameworks with APIs like `pathSegment(...)`, `addPathSegment(...)`, or equivalent names help distinguish segment data from structural path strings; read framework documentation and watch how servers handle `%2F`.

### 10.2. Query

In a form-style query, each field's data is encoded individually with `URLEncoder`; `&` and `=` between fields are kept as **structure**. However, not every query protocol uses `application/x-www-form-urlencoded`. If the query is defined by another syntax, use the encoder/builder for that protocol.

### 10.3. Fragment

`#` marks the fragment part. If a form field contains `#`, it must be encoded as `%23` **inside the value**. Yet a URI's fragment is not automatically a form field; it has different rules and is also not sent in the HTTP request-target in the normal sense.

### 10.4. Scheme and host

Do not use `URLEncoder.encode("https://example.org", utf8)` to construct a scheme or host. Schemes are defined by URI characters and syntax; hosts have separate DNS/IDN/IP rules. If the host comes from untrusted input, validate/allowlist it as a security concern rather than just calling a string encoding function.

**In short:** a query value, a path segment, an authority, and a fragment cannot be handled by "URL-encoding once for everything".

## 11. Complete program 3: seeing errors when encoding/decoding a whole URI

File **`UriPitfallDemo.java`**:

```java
import java.net.URI;
import java.net.URLEncoder;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;

public class UriPitfallDemo {
    public static void main(String[] args) throws Exception {
        URI uri = URI.create(
                "https://example.org/api/a%2Fb?q=a%2Bb+c");

        System.out.println("rawPath=" + uri.getRawPath());
        System.out.println("decodedPath=" + uri.getPath());
        System.out.println("rawQuery=" + uri.getRawQuery());
        System.out.println("uriDecodedQuery=" + uri.getQuery());

        System.out.println("formValue="
                + URLDecoder.decode(
                    uri.getRawQuery().substring(2),
                    StandardCharsets.UTF_8));

        System.out.println("wholeFormEncoded="
                + URLEncoder.encode(
                    uri.toASCIIString(),
                    StandardCharsets.UTF_8));

        System.out.println("wholeFormDecoded="
                + URLDecoder.decode(
                    uri.toASCIIString(),
                    StandardCharsets.UTF_8));

        System.out.println("literalPlusValue="
                + URLDecoder.decode(
                    "C%2B%2B", StandardCharsets.UTF_8));

        System.out.println("plusMeansSpace="
                + URLDecoder.decode(
                    "C++", StandardCharsets.UTF_8));
    }
}
```

```bash
javac --release 10 -encoding UTF-8 UriPitfallDemo.java
java UriPitfallDemo
```

**Exact stdout** (two trailing spaces in the final line are shown by the string below):

```text
rawPath=/api/a%2Fb
decodedPath=/api/a/b
rawQuery=q=a%2Bb+c
uriDecodedQuery=q=a+b+c
formValue=a+b c
wholeFormEncoded=https%3A%2F%2Fexample.org%2Fapi%2Fa%252Fb%3Fq%3Da%252Bb%2Bc
wholeFormDecoded=https://example.org/api/a/b?q=a+b c
literalPlusValue=C++
plusMeansSpace=C  
```

### 11.1. `getRawPath()` and `getPath()` can differ on slashes

`getRawPath()` is `/api/a%2Fb`, while `getPath()` is `/api/a/b`. Percent-decoding converted `%2F` into a literal slash and lost the information that the slash between `a` and `b` originally came from an escaped byte.

If routing, authorization, or validation relies on path segment boundaries, decide whether to operate on raw or decoded paths per framework/server contract, and avoid multiple decoding passes. There is no universal rule that all servers accept or preserve `%2F` in paths.

### 11.2. `getQuery()` does not convert `+` to space

With raw query `q=a%2Bb+c`:
- `URI.getQuery()` returns `q=a+b+c`: it percent-decodes `%2B`, while the plus signs stay as plus signs.
- If you know this value follows **form-style semantics**, you must take `getRawQuery()`, strip `q=`, and then apply `URLDecoder` on the value part; the result is `a+b c`.

`URI.getQuery()` is **not** an equivalent replacement for `URLDecoder.decode(...)`.

### 11.3. Encoding the whole URI distorts structure

The line:

```java
URLEncoder.encode(uri.toASCIIString(), StandardCharsets.UTF_8)
```

produces `https%3A%2F%2F...`, in which structural `:`, `/`, and `?` are percent-encoded as **form data**. That is no longer a complete URI with the same structure for browsers or HTTP clients to use as intended.

### 11.4. Decoding the whole URI also corrupts data

The line:

```java
URLDecoder.decode(uri.toASCIIString(), StandardCharsets.UTF_8)
```

turns `%2F` in the path into `/`, `%2B` in the query into `+`, and literal `+` into space. The result `https://example.org/api/a/b?q=a+b c` both loses data boundaries and contains an invalid space if passed raw as an unescaped URI.

**Conclusion:** decode only **parts identified as form-encoded**, at the proper parsing layer. Do not "decode the URL to make it readable" and then reuse that string for routing or request signing.

## 12. Two layers of percent-encoding and double-encoding

### 12.1. `%` is a critical character

In URI/form encoded data, the escape `%2B` represents `+`. If the string `%2B` is treated as **raw data** and encoded again, `%` becomes `%25` and the result is `%252B`.

```text
Raw value:                C++
1st form encode:          C%2B%2B
2nd re-encode:            C%252B%252B
Decode once:              C%2B%2B
Decode twice:             C++
```

Not all of these steps should happen. Double encoding causes a receiver decoding once to get the wrong data string; double decoding can turn original data containing `%xx` into syntactically meaningful characters.

**Convention:** each layer must clearly know whether **its input is raw text or already encoded**, and whether the builder automatically quotes. Do not let two layers both perform form encoding on the same value.

### 12.2. Multi-component URI constructors are not a place for pre-made escapes

Two patterns to distinguish:

```java
// Pass a query with already escaped %2B to URI.create as a URI string:
URI good = URI.create(
    "https://example.org/search?q=" +
    URLEncoder.encode("C++", StandardCharsets.UTF_8));

// Pass an already escaped query to a URI constructor that quotes components:
URI doubleEncoded = new URI(
    "https", "example.org", "/search",
    "q=" + URLEncoder.encode("C++", StandardCharsets.UTF_8), null);
```

This snippet needs imports for `URI`, `URLEncoder`, and `StandardCharsets`, placed in a method declaring/handling `URISyntaxException` for the second constructor.

`good.toASCIIString()` is `https://example.org/search?q=C%2B%2B`; `doubleEncoded.toASCIIString()` is `https://example.org/search?q=C%252B%252B`.

A framework's URI builder may offer options like "already encoded", "encode values", or encode path segments separately; API names and behaviors vary. Do not copy an escaped string into a builder without checking whether it expects a **raw value** or an **encoded value**.

## 13. Encoding a form body is not the same as building a URI

An HTTP POST request sending an `application/x-www-form-urlencoded` form body may contain:

```text
POST /submit HTTP/1.1
Host: example.org
Content-Type: application/x-www-form-urlencoded; charset=UTF-8

full+name=An+%26+B%C3%ACnh+%2B+50%25
```

This is a **descriptive request format example**, not Java code opening a socket itself. The body is encoded form data; the target URI is `/submit`, **not** `URLEncoder.encode("https://example.org/submit", ...)`.

A `?q=...` query and a form body can use the same name/value encoding rules if the API specifies so, yet they are in **different places** in the request:
- The query belongs to the request URI.
- The body is the request content part.
- The `Content-Type` header applies to the media type of the **body**; it does not automatically turn a query into a form body.
- The server/backend may have different parsing rules, size limits, duplicate values, and charsets between query and body.

Do not move all form data into the query just for convenience building a URL, especially with sensitive data: queries often appear in browser history, proxy logs, or monitoring tools. Data protection also depends on TLS, endpoint design, and logging policy; form encoding **is not a security encryption mechanism**.

### 13.1. Java 11+ example: creating a form POST request with the standard HTTP Client

Java 11 introduced `java.net.http.HttpClient` and `HttpRequest` as standard APIs. The example below is a **Java 11+ snippet**, not a Java 10 feature:

```java
String body = URLEncoder.encode("full name", StandardCharsets.UTF_8)
        + "="
        + URLEncoder.encode("An & Bình", StandardCharsets.UTF_8);

var request = java.net.http.HttpRequest.newBuilder(
        URI.create("https://example.org/submit"))
    .header("Content-Type",
            "application/x-www-form-urlencoded; charset=UTF-8")
    .POST(java.net.http.HttpRequest.BodyPublishers.ofString(
            body, StandardCharsets.UTF_8))
    .build();
```

The snippet needs imports for `URI`, `URLEncoder`, `StandardCharsets` and sits inside a method. It **only builds** the request, without sending it. Sending requires `HttpClient` and handling connections, timeouts, network errors, and HTTP responses per application needs.

Key point: `URLEncoder` only handles the two fields `"full name"` and `"An & Bình"`. The URI `https://example.org/submit` is created separately; the whole URI is not passed to `URLEncoder`.

## 14. Why can't every URI be handled with URLDecoder?

### 14.1. `+` in a query can be a literal character

In URI grammar, `+` can appear as an allowed character in certain components. `URLDecoder` specifies `+` as a space because that is the **form** rule. Therefore:

```java
String formResult =
        URLDecoder.decode("a+b", StandardCharsets.UTF_8);
// "a b"
```

This is only valid when the input **follows form encoding**. If an API defines a token `a+b` with a literal plus sign, you will corrupt the token if you call `URLDecoder`.

### 14.2. Separators can reside inside encoded data

For example, `q=x%26y%3Dz` is **one form value** whose content is `x&y=z`. If you decode the whole query first and then split, you get `q=x&y=z` and easily mistake it for two parameters.

**The safe order for form queries is split raw → decode each component.** Do not reverse the order.

### 14.3. Raw URI and decoded URI serve different purposes

`URI.getRawPath()`/`getRawQuery()`/`getRawFragment()` preserve escapes; `getPath()`/`getQuery()`/`getFragment()` return the percent-decoded parts. The decoded accessors are useful when application logic needs character form, yet conversion can lose raw structural information.

When performing validation/canonicalization or routing, the choice of raw/decoded must follow the system contract. In particular, do not **both decode at the web server layer and decode a second time yourself** if that allows structural characters to emerge after the second decoding layer.

### 14.4. URL encoding is not escaping for HTML, JSON, or SQL

`URLEncoder` does not protect HTML pages from XSS, does not escape JSON strings, and does not replace prepared statements in SQL. Every place data is used has **its own encoding rule set**. Use form encoding in the proper URL/body position, and then use HTML escaping/JSON serialization/SQL parameters in the subsequent context.

## 15. Unicode, charset, and normalization issues

### 15.1. UTF-8 converts characters to bytes before creating `%HH`

A non-ASCII character can be represented by multiple UTF-8 bytes. For example, the letter `ì` in `"Bình"` converts to two bytes `C3 AC`, so the form-encoded text contains `%C3%AC`. That is not "two characters" in the original text.

Consequently, `String.length()` is **not** the UTF-8 byte count, and the number of `%` signs in the encoded result does not equal the number of Unicode characters. If the system has byte-based query/body length limits, check the length **after encoding** according to the exact server rules and contract.

### 15.2. Unicode normalization is not automatically solved by `URLEncoder`

Two visually identical strings can have different code point sequences (for example, precomposed accented characters vs. base character plus combining mark). `URLEncoder` converts the characters of the **existing input** into bytes; it does not guarantee automatically normalizing every string into a single Unicode normalization form.

If the application uses Unicode keys to detect duplicates or sign content, define a normalization policy (e.g., NFC if appropriate) **before encoding** and apply it consistently on both ends. However, do not arbitrarily normalize identifiers that have their own byte-preservation rules.

### 15.3. Corrupted input and malformed percent sequences

`URLDecoder` can throw `IllegalArgumentException` on syntactically invalid escape sequences like `%G1` or `%` with insufficient hex digits. Additionally, syntactically valid escapes containing invalid bytes for the charset still need a handling policy if data comes from untrusted sources.

Do not treat `decode` as an "all-purpose data validation filter". Enforce length limits, formats, allowed field names, key occurrence counts, and value contents **after the appropriate parse/normalize step**.

### 15.4. Do not use environment-dependent default charsets

`StandardCharsets.UTF_8` is an understandable and stable constant. The Java 10 `Charset` overload avoids the deprecated `URLEncoder.encode(String)` overload that depends on the default charset. Charset choice must be agreed upon between client and server; JDK 18+ defaulting to UTF-8 does not replace protocol agreement.

## 16. Repeated data and duplicate field names

A request can contain repeated pairs:

```text
tag=java&tag=backend&tag=api
```

This is not necessarily an error: some HTML forms or APIs allow one field name to have multiple values. A `Map<String, String>` **cannot store all three** if it only stores one value per key. Choose an explicit policy:

- `Map<String, List<String>>` when needing to keep all values in received order.
- Reject duplicate keys if the contract says each key appears only once.
- Intentionally pick first/last **only when the contract permits**, instead of silently overwriting data.
- Handle empty fields (`name=`), empty names (`=value`), pairs without `=`, or consecutive `&` signs according to the format the server actually supports.

The demo parser in section 9 **rejects duplicate keys**; that is an illustrative choice, not a universal rule for all forms/queries. In real applications with multi-value parameters, do not use this single-value parser because it can lose data.

If a value contains literal `&` or `=`, each value must be encoded so pair splitting does not break structure:

```text
Original value:       a&b=c
Form-encoded value:   a%26b%3Dc
Complete pair:        note=a%26b%3Dc
```

Split raw at the pair's `=` sign, then decode `a%26b%3Dc` to restore `a&b=c`.

## 17. Code review checklist for form/query/URI

When reviewing a change involving `URLEncoder` or `URLDecoder`:

- [ ] Is the input to `URLEncoder` **a field name/field value**, not an entire URI, full path, or host?
- [ ] If building a form-style query, are names/values encoded **separately before joining** `=` and `&`?
- [ ] Does the receiving API actually require `application/x-www-form-urlencoded` or a different query format?
- [ ] Should spaces be `+` (form) or `%20` (URI path)?
- [ ] Are literal `+` signs preserved as `%2B` in form data?
- [ ] Are `&`, `=`, `#`, `/` appearing inside **data** handled properly per component?
- [ ] Do all steps consistently specify `StandardCharsets.UTF_8` or the contracted charset?
- [ ] Is anything using `URI.getQuery()` and then `split("&")` when values contain `%26`?
- [ ] Is an entire URL or entire raw query decoded before splitting into components?
- [ ] Is an already escaped `%XX` value passed to a constructor/builder that auto-quotes, resulting in `%25XX`?
- [ ] Do paths need separate **path segment** encoding rather than encoding the entire path?
- [ ] Are policies defined for duplicate query keys, empty fields, malformed escapes, and oversized inputs?
- [ ] Is the raw URI preserved where needed for routing, validation, or request signing?
- [ ] Is form encoding confused with security encryption or HTML/JSON/SQL escaping?
- [ ] Do tests include Vietnamese text, plus signs, spaces, `&`, `=`, `%`, and `/`?

A well-founded review comment:

> "The `url` variable already contains `https://...?...`. Calling `URLEncoder.encode(url, UTF_8)` will encode `:`, `/`, and `?` of the URI as form data. Encode `q` and the query values separately and then attach them to the base URI per the rules."

An unfounded review comment:

> "Just URL-encode the whole string one more time to be safe."

Encoding at the wrong layer can cause data errors and double-encoding, rather than making the URL safer.

## 18. Self-check exercises and answers

**1.** What does `URLEncoder.encode("C++", StandardCharsets.UTF_8)` return?

**Answer:** `C%2B%2B`. Both literal plus signs must be escaped so they are not interpreted as spaces during form decoding.

**2.** What does `URLEncoder.encode("C C", StandardCharsets.UTF_8)` return?

**Answer:** `C+C`. Spaces in form-urlencoded are converted to `+`.

**3.** Does encoding `https://example.org/search?q=a b` with `URLEncoder` produce a complete URI as intended?

**Answer:** No. `:`, `/`, `?`, `=` will be encoded as data. Encode only the form/query names/values and then assemble the URI structure.

**4.** Does `URI.getQuery()` automatically convert `+` to a space per form rules?

**Answer:** No. It percent-decodes URI escapes, whereas form `+` → space is `URLDecoder` logic.

**5.** Why is `URI.getRawQuery()` more appropriate than `getQuery()` before splitting a form-style query?

**Answer:** `getRawQuery()` preserves `%26`/`%3D` inside values, preventing them from turning into `&`/`=` delimiters before parsing.

**6.** How must the value `"a&b=c"` be placed into a form?

**Answer:** `a%26b%3Dc`, then joined as `note=a%26b%3Dc`. Do not concatenate raw values first and encode the whole form body.

**7.** How can `new URI("https","example.org","/docs/a b",null)` format the path space?

**Answer:** `/docs/a%20b` in the ASCII URI. Different from `URLEncoder.encode("/docs/a b",utf8)` which yields `%2Fdocs%2Fa+b`.

**8.** Why can `new URI(..., "q="+URLEncoder.encode("C++",utf8), ...)` produce `%252B`?

**Answer:** The constructor accepts components that need quoting. The already encoded `%2B` has its `%` sign quoted again to `%25` → double-encoding.

**9.** What does `URLDecoder.decode("a+b", UTF_8)` return?

**Answer:** `"a b"` when treating the input as form-encoded. If `+` is a literal character under another grammar, do not apply this decoder.

**10.** `URI.getRawPath()` is `/api/a%2Fb`; what is `getPath()`?

**Answer:** `/api/a/b`. Percent-decoding can lose the information that the second slash originally came from escaped data.

**11.** When an API receives multiple values `tag=java&tag=backend`, should you store them in `Map<String,String>` and overwrite the `tag` key?

**Answer:** Only if the contract explicitly permits selecting one value. If all are needed, use `Map<String,List<String>>` or a framework parser supporting multi-value parameters.

**12.** What can `URLDecoder.decode("%G1", UTF_8)` throw?

**Answer:** `IllegalArgumentException` due to syntactically invalid percent-escape.

**13.** Since which Java version have `URLEncoder.encode(String, Charset)` and `URLDecoder.decode(String, Charset)` existed?

**Answer:** Java 10. Both classes and other overloads existed earlier.

**14.** If you want to encode a path segment containing a slash as data, can you use `URLEncoder` for the whole URI?

**Answer:** No. You must use a builder/encoder **per path segment** with the proper contract and check how the server handles escaped slashes.

**15.** Is HTTPS plus `URLEncoder` enough to prevent XSS or SQL injection?

**Answer:** No. HTTPS protects transport per configuration and form encoding handles field structure; HTML escaping, JSON serialization, and SQL prepared statements must still be used in their proper places.

## 19. Official references

- [Oracle JDK 10 — `URLEncoder`](https://docs.oracle.com/javase/10/docs/api/java/net/URLEncoder.html): defines **HTML form encoding**, space-to-`+` rule, unsafe characters to `%HH`, and `encode(String, Charset)` overload marked `Since: 10`.
- [Oracle JDK 10 — `URLDecoder`](https://docs.oracle.com/javase/10/docs/api/java/net/URLDecoder.html): decodes `application/x-www-form-urlencoded`, handles `+` and `%HH`, `decode(String, Charset)` overload marked `Since: 10`.
- [Oracle Java SE 21 — `URLEncoder`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URLEncoder.html): contract still applicable on modern Java.
- [Oracle Java SE 21 — `URLDecoder`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URLDecoder.html): modern contract of the form decoder, handling bad escapes and charsets.
- [Oracle Java SE 21 — `URI`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html): scheme, authority, path, query, fragment; differences between raw/decoded accessors and component quoting mechanism.
- [Oracle Java SE 21 — `StandardCharsets`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/charset/StandardCharsets.html): standard charsets, especially `UTF_8`.
- [RFC 3986 — Uniform Resource Identifier: Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): URI components, reserved/unreserved characters, and percent-encoding.
- [WHATWG URL Standard — application/x-www-form-urlencoded](https://url.spec.whatwg.org/#application/x-www-form-urlencoded): form-style percent-encode rules and query/form interpretation in web contexts.
- [OpenJDK JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): context of default charset since JDK 18; does not replace choosing a contracted charset.
- [Oracle Java SE 21 — `HttpRequest`](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.html): Java 11+ extended example on creating an HTTP request with a form body.

**Key takeaway:** `URLEncoder`/`URLDecoder` in Java 10 handle **names and values under `application/x-www-form-urlencoded`**, not encoding or decoding **an entire URI**. For form-style queries, **encode each field, join delimiters, parse the raw query first, and decode each field afterward**. Use `URI` or a properly contracted URI builder for scheme/host/path/fragment, and watch out for `+`, `%2F`, `%26`, and `%25` double-encoding.
