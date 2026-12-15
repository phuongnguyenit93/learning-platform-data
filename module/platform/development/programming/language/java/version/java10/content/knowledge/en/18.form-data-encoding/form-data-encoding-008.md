# Avoiding Repeated Encoding or Over-Decoding in Java Form Data

## Lesson objectives

When transmitting form data in the `application/x-www-form-urlencoded` format, an application needs to **encode** parameter names and values before sending, and **decode** them at the proper receiving boundary. Unintended **multiple encoding or decoding passes** can corrupt data, cause compatibility bugs, and create vulnerabilities when different system layers interpret data differently.

Since Java 10, the following two methods support passing a `Charset` directly:

~~~java
URLEncoder.encode(String s, Charset charset)
URLDecoder.decode(String s, Charset charset)
~~~

They remain supported in modern Java. This article uses **JDK 17+** and `StandardCharsets.UTF_8`, avoiding the deprecated no-charset overloads.

After this lesson, you will:

- Understand form encoding rules, especially `space` ↔ `+`, literal plus ↔ `%2B`, percent sign ↔ `%25`.
- Distinguish **raw values**, **encoded components**, and **values already decoded by a framework**.
- Recognize **double encoding** and **double decoding** bugs, even when data contains valid `%` signs.
- Design a pipeline where each layer knows its exact responsibility, without guessing to "try decoding again" or "encode if it doesn't look encoded".
- Know when `URLEncoder` is **not** appropriate, such as encoding an entire URL or a path.
- Write and run a Java 17+ example with deterministic stdout.

## 1. What format do `URLEncoder`/`URLDecoder` serve?

`java.net.URLEncoder` and `java.net.URLDecoder` handle **HTML form encoding**, namely `application/x-www-form-urlencoded`; the class names do not mean they are general-purpose processors for every type of URI.

With `URLEncoder.encode(s, StandardCharsets.UTF_8)`:

| Input character | Result in form component | Explanation |
| --- | --- | --- |
| ASCII letters, digits | Unchanged | Allowed character group |
| `.`, `-`, `*`, `_` | Unchanged | Safe character group in form encoding |
| ASCII space ` ` | `+` | Specific convention of form encoding |
| Literal plus `+` | `%2B` | Avoids confusing a data plus sign with a space |
| Percent `%` | `%25` | `%` introduces a percent-escape sequence |
| Equals `=` | `%3D` | Prevents being seen as a key–value separator |
| Ampersand `&` | `%26` | Prevents being seen as a parameter separator |
| Slash `/` | `%2F` | Protects data characters inside a component |
| Letter `à` in UTF-8 | `%C3%A0` | One character can consist of multiple UTF-8 bytes |

`URLDecoder.decode(s, StandardCharsets.UTF_8)` performs the reverse process: converting `+` to spaces, `%HH` to bytes, and using the charset to decode bytes into characters.

Example:

~~~java
import java.net.URLEncoder;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;

String raw = "A+B & C";
String encoded = URLEncoder.encode(raw, StandardCharsets.UTF_8);
// encoded = "A%2BB+%26+C"

String decoded = URLDecoder.decode(encoded, StandardCharsets.UTF_8);
// decoded = "A+B & C"
~~~

The snippet above is **illustrative code inside a method**, not a standalone program.

**Principle:** `URLEncoder` is used for **a single parameter name or value**, not for encoding an entire URL string that already contains `https://`, `?`, `&`, `=`, and other separators.

## 2. What does encoding once mean?

Suppose the user enters raw content:

~~~text
cà phê + 50%
~~~

This is an **unencoded** value. In UTF-8, the corresponding form-encoded form is:

~~~text
c%C3%A0+ph%C3%AA+%2B+50%25
~~~

When attaching the value to a `q` parameter:

~~~java
String raw = "cà phê + 50%";
String encodedValue = URLEncoder.encode(raw, StandardCharsets.UTF_8);

String query = "q=" + encodedValue;
// q=c%C3%A0+ph%C3%AA+%2B+50%25
~~~

Only the **value** passes through `URLEncoder` once; the `=` sign between key and value is a separator **intentionally added** by the program at the query-building layer.

On the receiving end, an appropriate form parser processes the encoded component and returns the original value. If the framework already does this, application code uses the **decoded value** without calling `URLDecoder` a second time.

### Three-state data model

| State | Example | Should an API be called? |
| --- | --- | --- |
| **Raw/plain value** — original data | `"A+B"` | `URLEncoder.encode` **once** when turning into a form component |
| **Encoded form component** — data in query/body | `"A%2BB"` | Transmit as-is; **do not re-encode** |
| **Decoded value** — data after parser | `"A+B"` | Business processing; **do not decode again** |

By tracking state at every boundary, you prevent two layers from both thinking they are responsible for encoding/decoding.

## 3. Double encoding: why does encoding twice corrupt data?

Example:

~~~java
String raw = "A+B";
String once = URLEncoder.encode(raw, StandardCharsets.UTF_8);
// once = "A%2BB"

String twice = URLEncoder.encode(once, StandardCharsets.UTF_8);
// twice = "A%252BB"
~~~

The first pass turns the data's plus sign into `%2B`. The second pass treats the `%` character **inside the encoded string** as a new data character, so it turns it into `%25`.

A receiver decoding **exactly once** will see:

~~~java
String received = URLDecoder.decode(twice, StandardCharsets.UTF_8);
// received = "A%2BB" instead of "A+B"
~~~

Data reaching the business layer still contains percent-escape syntax, even though the user originally entered a plus sign. This is a common cause of broken searches, request signatures, cache keys, or misstored values.

### Double encoding with spaces and Unicode

Example string `"cà phê + 50%"`:

| Stage | Content |
| --- | --- |
| Original | `cà phê + 50%` |
| Encoded once | `c%C3%A0+ph%C3%AA+%2B+50%25` |
| Encoded twice | `c%25C3%25A0%2Bph%25C3%25AA%2B%252B%2B50%2525` |
| Decoded once from double-encoded string | `c%C3%A0+ph%C3%AA+%2B+50%25` — still in encoded form |

**Do not fix this by always decoding twice.** Actual data may have been encoded properly once and **intentionally** contain an escape-like sequence such as `"%2B"`. Decoding again will change the meaning of that data.

## 4. Double decoding: a valid string can be distorted

Suppose the **actual content entered by the user** is these characters:

~~~text
%2B
~~~

This could easily be a product code, identifier, search pattern, or string the user wants preserved verbatim. To transmit this content accurately in a form:

~~~java
String raw = "%2B";
String encoded = URLEncoder.encode(raw, StandardCharsets.UTF_8);
// encoded = "%252B"
~~~

The receiver must decode **once**:

~~~java
String once = URLDecoder.decode("%252B", StandardCharsets.UTF_8);
// once = "%2B"  — matches original data

String twice = URLDecoder.decode(once, StandardCharsets.UTF_8);
// twice = "+"   — data has been altered!
~~~

Therefore **`URLDecoder.decode` is not idempotent**: in general `decode(decode(x))` **does not equal** `decode(x)`. A system cannot arbitrarily "decode until no `%` remains" and still preserve valid data.

Comparison table:

| String at boundary | Decoded 1 time | Decoded a 2nd time | Risk |
| --- | --- | --- | --- |
| `A%2BB` | `A+B` | `A B` | Literal plus sign turns into a space |
| `%252B` | `%2B` | `+` | Literal string `%2B` changes meaning |
| `%252F` | `%2F` | `/` | Can produce a path separator character |
| `%2526` | `%26` | `&` | Can produce a parameter separator if mishandled onward |
| `%2525` | `%25` | `%` | Strips an escape layer used to preserve literal data |

These are examples of text transformations, **not instructions to decode twice**. The "Decoded a 2nd time" column only shows the consequences when a processing layer repeats improperly.

## 5. Plus sign `+`: an error-prone case when mis-decoded

In `application/x-www-form-urlencoded`, `+` means **space**. Yet in original data, users can also enter a literal plus sign.

~~~java
String literalPlus = "A+B";
String encoded = URLEncoder.encode(literalPlus, StandardCharsets.UTF_8);
// encoded = "A%2BB"
~~~

On the receiving side:

~~~java
URLDecoder.decode("A%2BB", StandardCharsets.UTF_8); // "A+B"
URLDecoder.decode("A+B", StandardCharsets.UTF_8);   // "A B"
~~~

If a framework has already decoded `"A%2BB"` into `"A+B"`, and you call `URLDecoder.decode` one more time, the literal plus sign **will become a space**. This bug can occur even when the string after the first decode **contains no `%` signs at all**.

Thus the rule "only decode more when `%` remains" is **insufficient** and prone to corrupting data. The right approach is to track clearly whether data has been decoded at the API boundary.

## 6. Split parameter syntax first, decode components later

A form query has the structure:

~~~text
key1=value1&key2=value2
~~~

`&` separates parameters and the first `=` separates name from value (depending on parser contract). Yet original name/value data **can also contain** `&` or `=`. Those two characters must be encoded inside each component.

Example:

~~~java
String name = "filter&mode";
String value = "a=b & c";

String pair = URLEncoder.encode(name, StandardCharsets.UTF_8)
        + "="
        + URLEncoder.encode(value, StandardCharsets.UTF_8);

// pair = "filter%26mode=a%3Db+%26+c"
~~~

When **building** a query, encode **each name and each value separately**, and only then join `=` and `&` separators between encoded pairs.

When **parsing** a raw query string, the parser must identify structural separators accurately before decoding each component's content. If you decode the **entire raw query** before parsing `&`, `&` can be created from `%26` that was **data**, not a separator.

Example:

~~~text
Raw query:                q=a%26b
Correct split:            name "q", encoded value "a%26b"
After component decode:   name "q", value "a&b"
~~~

If you decode the whole `q=a%26b` into `q=a&b` and then split on `&`, you have manufactured a bogus parameter.

**In real web applications**, prefer a properly configured framework/HTTP library parser instead of hand-rolling a parser with `split("&")` that ignores repeated keys, `=` signs, empty data, charsets, and body encoding. If the framework already returns **decoded** parameters, do not decode again in controllers/services.

## 7. `URLEncoder` does not encode a complete URL

Do not use:

~~~java
String url = "https://example.test/search?q=java&lang=vi";
// Wrong purpose: URLEncoder.encode(url, StandardCharsets.UTF_8)
~~~

That approach also encodes `:`, `/`, `?`, `=`, and `&` serving **URI structure**, so the result is no longer an equivalent URL.

A simple way to build when the endpoint and parameter name are known:

~~~java
String endpoint = "https://example.test/search";
String userQuery = "Java + Spring";

String url = endpoint + "?q="
        + URLEncoder.encode(userQuery, StandardCharsets.UTF_8);

// https://example.test/search?q=Java+%2B+Spring
~~~

Only the **value of q** is form-encoded. If you need to build complex URIs with path segments, query parameters, fragments, or multiple encoding levels, use the **URI builder of an HTTP library/framework** and follow that builder's exact API contract. Some builders automatically encode parameters when receiving raw data; encoding beforehand and passing into such a builder can again cause **double encoding**.

**Do not use `URLDecoder` as a general path decoder.** In a URI path, a plus sign is normally a literal `+` character, not carrying form encoding's space convention. Percent encoding/decoding rules for each URI part must be handled by an API suited to that part.

## 8. Standalone runnable Java 17+ program

The program below creates and reads form data with `StandardCharsets.UTF_8`; testing repeated encoding, repeated decoding, `+` signs, `%` signs, parameter structure, and malformed percent-escape strings.

So the source can be copied regardless of terminal display charset differences, accented characters in `raw` are written using Java Unicode escapes. The program prints only ASCII encoded forms and test outcomes.

Save to file **FormOnceDemo.java**:

~~~java
import java.net.URLEncoder;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;

public class FormOnceDemo {
    private static String encode(String value) {
        return URLEncoder.encode(value, StandardCharsets.UTF_8);
    }

    private static String decode(String value) {
        return URLDecoder.decode(value, StandardCharsets.UTF_8);
    }

    public static void main(String[] args) {
        String raw = "c\u00E0 ph\u00EA + 50%";
        String encoded = encode(raw);
        String twice = encode(encoded);

        System.out.println("encoded: " + encoded);
        System.out.println("encoded twice: " + twice);
        System.out.println(
                "one roundtrip: " + raw.equals(decode(encoded))
        );
        System.out.println(
                "one decode of twice still encoded: "
                        + decode(twice).equals(encoded)
        );

        System.out.println("literal plus encoded: " + encode("A+B"));
        System.out.println("encoded plus decoded: " + decode("A%2BB"));
        System.out.println("unescaped plus decoded: " + decode("A+B"));

        System.out.println("percent once: " + decode("%252B"));
        System.out.println(
                "percent twice: " + decode(decode("%252B"))
        );

        System.out.println(
                "plain percent text roundtrip: "
                        + "%2B".equals(decode(encode("%2B")))
        );

        System.out.println(
                "encoded pair: " + encode("filter&mode")
                        + "=" + encode("a=b & c")
        );
        System.out.println(
                "split then decode: " + decode("a%26b")
        );

        try {
            decode("bad%2");
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "bad escape: IllegalArgumentException"
            );
        }
    }
}
~~~

Compile and run on JDK 17 or later:

~~~bash
javac FormOnceDemo.java
java FormOnceDemo
~~~

**Exact stdout:**

~~~text
encoded: c%C3%A0+ph%C3%AA+%2B+50%25
encoded twice: c%25C3%25A0%2Bph%25C3%25AA%2B%252B%2B50%2525
one roundtrip: true
one decode of twice still encoded: true
literal plus encoded: A%2BB
encoded plus decoded: A+B
unescaped plus decoded: A B
percent once: %2B
percent twice: +
plain percent text roundtrip: true
encoded pair: filter%26mode=a%3Db+%26+c
split then decode: a&b
bad escape: IllegalArgumentException
~~~

**Interpretation:**

1. `raw` contains `à`, `ê`, spaces, a plus sign, and a percent sign. UTF-8 encodes accented letters into two bytes, represented as `%HH` sequences.
2. Encoding twice turns `%C3` into `%25C3`, while `+` from form encoding is encoded to `%2B`. One decode of the double-encoded string remains in encoded state.
3. `decode(encode(raw))` returns the exact valid input string, so `one roundtrip` is `true`.
4. Literal plus `"A+B"` must be sent as `"A%2BB"`. Decoding `"A+B"` directly yields `"A B"`.
5. `"%252B"` decoded once becomes **the literal string `"%2B"`**, yet decoding again becomes a **plus sign**: a classic illustration of double-decoding bugs.
6. Assembling `filter%26mode=a%3Db+%26+c` shows `&` and `=` of the data were encoded, leaving parameter-splitting syntax unchanged.
7. `"bad%2"` contains a percent-escape missing two hex digits; the `URLDecoder` implementation on the demonstrated JDK throws `IllegalArgumentException`.

The program has no network or external library dependencies. The `true` results verify exact Unicode content without relying on the console's ability to render accented letters.

## 9. Processing boundaries: who is allowed to encode, who is allowed to decode?

In a web system, data can pass through multiple layers:

~~~text
Form or user data
      |
      v
Original value (raw/plain)
      |
      | Encode ONCE if building form body or query component manually
      v
Encoded form/query
      |
      | Send over HTTP
      v
HTTP server / framework form parser
      |
      | Decode ONCE per parser contract
      v
Original value for controller / service
      |
      | Validate, business logic, store
      v
Application data (do not re-decode)
~~~

If an HTTP client library automatically encodes parameters provided as plain text, leave encoding to the **client library** and do not call `URLEncoder` again in business code. Conversely, if an API requires you to supply an already **encoded form body**, encode each component exactly once before assembling the body.

On the receiving side, functions like `request.getParameter(...)` in many web frameworks/Servlet APIs typically return values **already parsed and decoded** per configuration. Do not write:

~~~java
// Avoid if the query was already decoded by the framework:
String rawValue = request.getParameter("q");
// String wronglyDecodedAgain = URLDecoder.decode(
//         rawValue, StandardCharsets.UTF_8);
~~~

The snippet above is illustrative **in a Servlet context**, not a standalone Java SE program. The exact contract of the request API, middleware order, and configured charset still must be confirmed in the framework used; **do not infer merely from variable names**.

### Designing state-explicit APIs

You can make data state explicit in types at boundaries:

~~~java
record PlainFormValue(String text) {}
record EncodedFormComponent(String text) {}

static EncodedFormComponent encodeForm(PlainFormValue plain) {
    return new EncodedFormComponent(
            URLEncoder.encode(plain.text(), StandardCharsets.UTF_8)
    );
}
~~~

This snippet is **illustrative code inside a class**, not a standalone file. These wrapper types carry **data state** meaning, helping prevent confusing an already encoded `String` with a raw `String`. When using wrappers, still enforce a policy at external data ingestion points, because Java's type system does not automatically verify that an arbitrary string is genuinely in valid form-encoded shape.

A simpler option is intentional variable and function names: `rawValue`, `encodedComponent`, `decodedParameter` instead of calling everything `String value`.

## 10. Why can't you "guess" whether a string is already encoded?

Some code tries to avoid duplicate encoding by checking:

~~~java
// Not a safe strategy:
// if (text.contains("%")) return text;
// return URLEncoder.encode(text, StandardCharsets.UTF_8);
~~~

The problem is that **valid original data can contain `%`**. The string `"50%"` is ordinary data that needs `%` encoded to `%25`. Conversely, an already encoded string may **contain no `%`** if it has only digits/letters. Similarly, the presence of `+` does not prove whether it is an encoded space or a malformed literal plus sign.

No simple string check reliably deduces "raw" vs. "encoded" for **all possible data**, because many strings are valid under both interpretations.

**Right direction:** decide based on **provenance** and the API contract:

- Function receiving plain user data → encode exactly once when creating the form/query.
- Function receiving an encoded component → use as-is per contract; do not re-encode.
- Function receiving a framework-parsed value → use as plain value; do not re-decode.
- Function receiving a raw HTTP request → use a parser with explicit charset and limits; do not decode repeatedly.

If a legacy system stores a mix of raw and encoded strings, perform a **controlled migration based on metadata/data provenance**, not a heuristic encode/decode loop.

## 11. Repeated encoding/decoding and security issues

Double decoding not only corrupts text; in an inconsistent pipeline, it also causes **security checks** and **data consumption steps** to see different values.

For example, an input string of the form:

~~~text
%252F
~~~

Decoding once gives `%2F` and decoding twice gives `/`. If a filter layer inspects the value after the first pass, while a downstream layer decodes again and treats `/` as a path separator, the validation decision may no longer hold for the data actually used.

Similarly, `%2526` can become `%26` and then `&`: risk arises when one layer has already parsed components yet another layer processes the generated `&` as new parameter syntax. This is why security references like OWASP emphasize the risks of **double encoding** and **mismatched decoding/canonicalization** across system layers.

Prevention principles:

1. Clearly define the **input format**: raw query, form body, path, or already-decoded application value.
2. Use a trusted HTTP library/framework parser; decode only according to the **number of times and order specified by the contract**.
3. **Separate syntax from data values at the right stage**, without arbitrarily decoding an entire URL.
4. Validate data in the **canonical representation that the final component will use**; avoid checking one form and silently decoding again before a sensitive operation.
5. Do not implement "decode until no `%` remains" as a general normalization approach.
6. If multiple proxies, gateways, routers, or middlewares participate, explicitly confirm **which layer decodes**, document it, and test strings containing `%`, `+`, `%2F`, `%26`.
7. For file or resource paths, do not treat `URLDecoder` as a traversal control tool; normalize and validate paths using appropriate OS/framework path APIs after establishing the proper input representation.

**Note:** "decode exactly once" here is the convention for **a single form-encoding layer**. A protocol that genuinely has multiple independent encoding layers (such as a form containing content encoded in a different format) may need multiple transformation steps, yet each step must correspond to a **well-defined format layer**, not repeatedly calling `URLDecoder` with the same semantics.

## 12. Charset and handling malformed input

The Java 10 pair to use:

~~~java
String encoded = URLEncoder.encode(raw, StandardCharsets.UTF_8);
String decoded = URLDecoder.decode(encoded, StandardCharsets.UTF_8);
~~~

Choose UTF-8 on both sides unless the protocol specifies another charset. Do not use the `URLEncoder.encode(String)` or `URLDecoder.decode(String)` overloads without a charset: they are **deprecated** because they depend on the default charset and are unsuitable for protocols requiring consistent output.

Do not mistake `URLDecoder` for a complete validator:

- On invalid percent-escape sequences such as `bad%2` or `%GG`, implementations may throw `IllegalArgumentException`; on current JDKs, the API documents throwing for invalid input.
- For escaped bytes forming invalid character sequences in the selected charset, replacement or error reporting behavior can depend on the decoder and relevant contract. Do not treat "decode threw no exception" as proof that input is business-valid or secure.
- `encode` or `decode` receiving a `null` string or charset throws `NullPointerException`.
- Percent-encoding only transforms transmission form; it is **not security encryption**, providing no confidentiality, signatures, or authentication.

If rejecting invalid UTF-8 byte sequences is required, consider a **`CharsetDecoder` configured to report errors**, or a parser/protocol with strict validation mode, instead of relying on `URLDecoder` to perform all checks.

## 13. Test at boundaries, not only on final output

A test suite for form encoding should distinguish **raw input** from **encoded input**. The following edge cases are high-value:

| Raw value | Form after 1 encode | After 1 decode |
| --- | --- | --- |
| `"hello world"` | `hello+world` | `"hello world"` |
| `"A+B"` | `A%2BB` | `"A+B"` |
| `"50%"` | `50%25` | `"50%"` |
| `"%2B"` | `%252B` | `"%2B"` |
| `"a&b"` | `a%26b` | `"a&b"` |
| `"x=y"` | `x%3Dy` | `"x=y"` |
| `"cà phê"` | `c%C3%A0+ph%C3%AA` | `"cà phê"` |
| `""` | `""` | `""` |

Contract tests should demonstrate:

- `decode(encode(raw))` returns `raw` for the defined valid Unicode dataset, using the same charset.
- Functions **building queries** encode each name/value only once.
- Functions **receiving parsed parameters** do not self-decode.
- Literal `+` and `%2B` values preserve their distinct meanings.
- The parser does not mistake `%26` or `%3D` for separators.
- Percent-escapes missing digits or with invalid hex are handled per API/framework contract.
- Across proxies/gateways/routers, data is not decoded again by another layer before validation or use as paths, resource keys, or filenames.

For form data containing Unicode, test non-ASCII characters, combining characters, and supplementary characters outside the BMP when needed. Do not infer safety of all inputs solely from ASCII letter tests.

## 14. Common mistakes and fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Encoding the same value in both service and HTTP client | `%` turns into `%25`; parameter arrives still encoded | Only one layer is responsible for encoding |
| Re-decoding a value retrieved from a form parser | Literal `+` turns into space; literal `%2B` changes meaning | Use the parsed value directly |
| Looping `URLDecoder.decode` until no `%` remains | Alters literal data, risk of validation mismatch | Decode only the form-encoding layer |
| Decoding entire query first then splitting `&` | `%26` in data turns into a separator | Parse structure first, then decode each component |
| Encoding entire URL with `URLEncoder` | Breaks `https://`, `?`, `&`, `=` | Encode query parameters separately; use URI builder when appropriate |
| Using `URLDecoder` to decode paths | `+` convention and path separators differ from forms | Use the framework's/URI API's URI path handling |
| Guessing "already encoded" merely by checking `%` | Valid raw can contain `%`, encoded might contain no `%` | Track data state through API/types |
| Using default charset | Unicode data may vary across environments | Choose `StandardCharsets.UTF_8` |
| Treating form encoding as data security | Provides no confidentiality or authenticity; anyone can decode | Use TLS, validation, and proper access control |
| Relying on `URLDecoder` to filter all malicious data | Decoding does not replace business validation | Validate once canonical representation is clear |
| Passing pre-encoded strings to a self-encoding API | Double encoding | Check the HTTP client/framework contract |

## 15. Self-check

### Exercise 1 — duplicate encoding

~~~java
String a = URLEncoder.encode("A+B", StandardCharsets.UTF_8);
String b = URLEncoder.encode(a, StandardCharsets.UTF_8);

// a = ?
// b = ?
// URLDecoder.decode(b, StandardCharsets.UTF_8) = ?
~~~

**Answer:** `a = "A%2BB"`; `b = "A%252BB"`; decoding `b` once returns `"A%2BB"`, **not** the original data.

### Exercise 2 — duplicate decoding

~~~java
String originalText = "%2F";
String sent = URLEncoder.encode(originalText, StandardCharsets.UTF_8);
String parsed = URLDecoder.decode(sent, StandardCharsets.UTF_8);

// sent = ?
// parsed = ?
// What happens if decode(parsed) is called one more time?
~~~

**Answer:** `sent = "%252F"`; `parsed = "%2F"` — matches original data. Decoding one more time produces `"/"`, altering the meaning of the data.

### Exercise 3 — framework already parsed

An HTTP framework receives query `q=A%2BB` and returns `request.getParameter("q") == "A+B"`. Should application code call `URLDecoder.decode` again?

**Answer:** **No**, if the framework contract already returns form-decoded values. Calling it again turns `"A+B"` into `"A B"`.

### Exercise 4 — separator characters

The user searches `a&b`. A valid query for parameter name `q` would be:

~~~text
q=a%26b
~~~

**Answer:** The parser must receive one parameter `q` with value `"a&b"`. If you decode the whole query first and then split on `&`, the content can be mistaken for two parts.

### Exercise 5 — architectural review

A service receives a **form-encoded** string from a client library and stores that raw encoded string in the database as a display name. When displaying it back, the service calls `URLDecoder` every time. What is wrong?

**Answer:** You must clearly define whether the service wants to store **raw data** or **wire representation**. If the field is a display name, normally store the original value after the parser decodes it once. Avoid storing an encoded string and decoding arbitrarily at multiple outputs; data state becomes hard to control and causes bugs when valid names contain `%` or `+`.

## 16. Takeaways and official references

- `URLEncoder.encode(String, Charset)` and `URLDecoder.decode(String, Charset)` have existed since **Java 10** and remain supported today.
- The format is **`application/x-www-form-urlencoded`**: space becomes `+`; literal plus becomes `%2B`; `%` becomes `%25`.
- **Encode once** when converting raw data into transmitted form names/values. **Decode once** at the parser layer of that same form-encoding layer. Do not encode/decode repeatedly based on guesswork.
- **`encode(encode(x))` and `decode(decode(x))` are not idempotent** in general; even a single extra decode can corrupt valid values.
- Do not re-decode values that a framework returned in plain text; do not re-encode parameters that an HTTP library already encodes.
- Do not use `URLEncoder` to encode an entire URL, and do not use `URLDecoder` as a general decoder for URI paths.
- When validating sensitive data, layers must agree on a **canonical representation** with no unexpected decoding steps after validation.
- Avoid the deprecated no-charset overloads; use `StandardCharsets.UTF_8` when the format requires UTF-8.

Applicable references:

- [Java SE 17 — `URLEncoder`, `application/x-www-form-urlencoded` rules](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/URLEncoder.html)
- [Java SE 17 — `URLDecoder`, `+` sign, percent-decoding, and exceptions](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/URLDecoder.html)
- [Java SE 17 — `StandardCharsets`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/charset/StandardCharsets.html)
- [OWASP — Double Encoding](https://owasp.org/www-community/Double_Encoding)

**Conclusion:** Repeated encoding/decoding bugs stem from **not distinguishing raw data from encoded data and not defining which layer owns the transformation**. Use `URLEncoder`/`URLDecoder` within proper form scope, explicitly choose UTF-8, process exactly one encoding layer at a boundary, and thoroughly test `+`, `%`, `&`, `=`, and separators that could change across multiple decodes.
