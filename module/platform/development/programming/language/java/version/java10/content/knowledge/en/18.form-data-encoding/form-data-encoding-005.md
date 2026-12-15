# Spaces, Plus Signs, and Percent Characters in Form Data Encoding (Java 10+)

## 1. Lesson objectives

When a browser or application submits form data in the **`application/x-www-form-urlencoded`** format, characters in field names and values **are not preserved completely verbatim**. The three most commonly confused characters are **space (` `)**, **plus sign (`+`)**, and **percent sign (`%`)**.

Core rules:

| Original data character | Representation after UTF-8 *form encoding* | Decoding per *form decoding* |
| --- | --- | --- |
| ASCII space ` ` | `+` | `+` in encoded data → space |
| Literal plus sign `+` | `%2B` | `%2B` → literal plus sign |
| Literal percent sign `%` | `%25` | `%25` → literal percent sign |

First example:

~~~java
String encoded = URLEncoder.encode("A+B 100%", StandardCharsets.UTF_8);
System.out.println(encoded); // A%2BB+100%25

String decoded = URLDecoder.decode(encoded, StandardCharsets.UTF_8);
System.out.println(decoded); // A+B 100%
~~~

This is an **illustrative code snippet** inside a method, requiring imports for `java.net.URLEncoder`, `java.net.URLDecoder`, and `java.nio.charset.StandardCharsets`. A complete program with `main` is in section 8.

After this lesson, you will:
1. Properly understand the roles of **`+`** and **`%HH`** in form encoding.
2. Distinguish an encoded space from a plus sign **originally present in the source data**.
3. Use `URLEncoder.encode(String, Charset)` and `URLDecoder.decode(String, Charset)` from **Java 10+** to avoid depending on the default charset.
4. Explain the UTF-8 encoding results for Vietnamese text and several special characters.
5. Join and read `key=value` pairs without breaking `&` or `=` located inside values.
6. Avoid **double encoding**, **double decoding**, misusing the API for URL paths, and syntactically invalid `%` handling.
7. Know when form encoding suits HTTP form bodies or query parameters with a form-style contract.

**Versions:** `URLEncoder`/`URLDecoder` have long existed in Java. The two overloads directly accepting a `Charset` object — `encode(String, Charset)` and `decode(String, Charset)` — were introduced in **Java 10** and remain supported in modern Java. Examples run on **JDK 17+** and do not use deprecated APIs.

## 2. Why don't forms preserve spaces as-is?

With form encoding, a data string must fit inside a format like:

~~~text
name=value&other=value2
~~~

In this format:
- **`=`** separates **field name** and **value**.
- **`&`** separates **field pairs**.
- Characters with special meaning in the original data must be encoded when located **inside a name or value**.
- ASCII space is defined by form encoding to become a **plus sign `+`**.

Example user input value:

~~~text
cà phê sữa
~~~

When encoded with UTF-8, spaces become `+`, while accented Vietnamese letters are converted into UTF-8 bytes and written in `%HH` form.

Each `%HH` is one **byte**, where `HH` consists of two hexadecimal digits. One Unicode character may require **multiple bytes**, so one accented character can produce multiple `%HH` groups. Do not confuse one `%HH` group with an independent Unicode character.

**This is form encoding, not every URL representation.** In other parts of a URI such as path or fragment, the syntax and meaning of `+` can differ. Therefore `URLEncoder`, despite having "URL" in its name, is described in Java documentation as a utility for the **`application/x-www-form-urlencoded`** format.

## 3. First rule: ASCII space becomes `+`

~~~java
System.out.println(URLEncoder.encode("a b", StandardCharsets.UTF_8));
// a+b

System.out.println(URLEncoder.encode("a  b", StandardCharsets.UTF_8));
// a++b

System.out.println(URLDecoder.decode("a+b", StandardCharsets.UTF_8));
// a b

System.out.println(URLDecoder.decode("a++b", StandardCharsets.UTF_8));
// a  b
~~~

This is an **illustrative snippet** inside a method with appropriate imports.

Points to note:
- One ASCII space `U+0020` becomes **one `+` sign**.
- Two consecutive spaces become **two `+` signs**.
- When using **`URLDecoder` for form-encoded text**, each `+` sign is interpreted as a **space**.
- Seeing a `+` sign in **encoded text** does not guarantee the user typed a plus sign.

### Can `%20` be used instead of `+`?

`URLDecoder` also understands the `%20` escape sequence as byte `0x20`, corresponding to an ASCII space in UTF-8:

~~~java
System.out.println(URLDecoder.decode("a%20b", StandardCharsets.UTF_8));
// a b
~~~

However, **Java's `URLEncoder.encode` for form encoding produces `+` for ASCII spaces**, rather than choosing `%20` the way some general URI encoders represent spaces.

**Beware of Unicode whitespace:** characters such as *non-breaking space* (`U+00A0`) or whitespace other than ASCII `U+0020` do not automatically turn into `+`. They go through character-to-byte encoding and then `%HH`. Do not strip or replace every kind of whitespace just because form encoding has a rule for ASCII space.

## 4. Second rule: literal plus sign `+` becomes `%2B`

This is a common logic bug: many people see a `+` sign in a data string and assume it can be kept as-is when submitting a form.

For example, the user enters a math expression:

~~~text
1+2
~~~

If sent directly as `value=1+2` and decoded on the receiving side per form encoding, `+` will become a space:

~~~java
System.out.println(URLDecoder.decode("1+2", StandardCharsets.UTF_8));
// 1 2
~~~

**Right way:** encode the **literal plus sign** as `%2B` before placing it into a form name/value:

~~~java
String encoded = URLEncoder.encode("1+2", StandardCharsets.UTF_8);
System.out.println(encoded); // 1%2B2

String decoded = URLDecoder.decode(encoded, StandardCharsets.UTF_8);
System.out.println(decoded); // 1+2
~~~

This yields a comparison table:

| Form-style transmitted string | Result of `URLDecoder.decode(..., UTF_8)` |
| --- | --- |
| `a+b` | `a b` |
| `a%2Bb` | `a+b` |
| `a%20b` | `a b` |
| `a%2Bb+c` | `a+b c` |
| `%2B` | `+` |
| `+` | One ASCII space |

**Do not manually replace `+` with spaces before decoding** and then continue using another decoder. Let `URLDecoder` handle both `+` and `%2B` in **a single decode**. `%2B` must remain untouched until decoding; once converted into a literal plus sign, it must not be decoded a second time.

### Does a plus sign in a general URI always mean a space?

**No.** The `+` → space rule is a rule of **`application/x-www-form-urlencoded`** (and how many systems handle form-style query parameters). In other URI components or with protocols that do not use form-style conventions, `+` can be a **literal plus character**.

Do not call `URLDecoder.decode` mechanically on an entire URL address. Choose the parser according to the **URI component** and **format contract** of the system.

## 5. Third rule: literal percent sign `%` becomes `%25`

In a form-encoded string, `%` signals **a byte written as a pair of hex digits**. Therefore, if the original data contains a percent sign itself, it must be escaped:

~~~java
System.out.println(URLEncoder.encode("100%", StandardCharsets.UTF_8));
// 100%25

System.out.println(URLDecoder.decode("100%25", StandardCharsets.UTF_8));
// 100%
~~~

Why `%25`?

- The `%` sign has ASCII (and UTF-8) byte code **0x25**.
- When writing that byte itself in form-encoded text, we represent it as **`%` + `25`**.
- `URLDecoder` reads `%25` and restores `%`.

### A `%` inside data is not the same as a `%` starting an escape

~~~text
Original data:   20% giảm giá
Form encoded:    20%25+gi%E1%BA%A3m+gi%C3%A1
Decoded:         20% giảm giá
~~~

The groups `%E1%BA%A3` and `%C3%A1` come from UTF-8 bytes of Vietnamese letters, while `%25` comes from the **literal percent sign**.

### Syntactically invalid `%` can cause an exception

~~~java
try {
    URLDecoder.decode("100%", StandardCharsets.UTF_8);
} catch (IllegalArgumentException ex) {
    System.out.println("invalid percent escape");
}
~~~

Result:

~~~text
invalid percent escape
~~~

The string `"100%"` is not valid form-encoded text to decode because `%` is not followed by **two hex digits**. Strings such as `"%2"` or `"%GG"` are also not valid byte escapes.

**Note on invalid bytes:** unlike a **syntactically invalid** escape, `%HH` sequences that have valid hex digits yet form **invalid UTF-8 bytes** can be replaced with a replacement character when `URLDecoder.decode(..., UTF_8)` decodes them. Do not treat the absence of an exception as proof that the input data has valid encoding. If strict UTF-8 validation is needed, add an appropriate verification step.

## 6. One `%HH` corresponds to one byte; Vietnamese needs UTF-8

Form encoding consists of **two consecutive steps**:
1. Convert characters outside the preserved group into **bytes according to `Charset`**, typically UTF-8.
2. Write each byte requiring escaping as `%HH`.

Example:

~~~java
String original = "cà phê";
String encoded = URLEncoder.encode(original, StandardCharsets.UTF_8);

System.out.println(encoded); // c%C3%A0+ph%C3%AA
System.out.println(URLDecoder.decode(encoded, StandardCharsets.UTF_8));
// cà phê
~~~

Explanation:
- `c`, `a`, `p`, `h` and ASCII Latin letters remain unchanged.
- `à` has UTF-8 bytes `C3 A0`, becoming `%C3%A0`.
- ASCII space becomes `+`.
- `ê` has UTF-8 bytes `C3 AA`, becoming `%C3%AA`.

If the sender encodes in UTF-8 while the receiver decodes with another charset, Vietnamese strings can become corrupted. Thus the charset must be consistent on both sides.

### Rules for characters preserved by `URLEncoder`

According to the Java API documentation, the characters kept unchanged are:
- `a`–`z`, `A`–`Z`, `0`–`9`;
- period `.`, hyphen `-`, asterisk `*`, and underscore `_`.

Some other common characters that must be escaped:

| Character in value | UTF-8 form encoding result |
| --- | --- |
| `/` | `%2F` |
| `?` | `%3F` |
| `&` | `%26` |
| `=` | `%3D` |
| `#` | `%23` |
| `+` | `%2B` |
| `%` | `%25` |
| `~` | `%7E` |
| ASCII space | `+` |

This is the rule set **of Java `URLEncoder` for HTML form encoding**, not the list of "characters to escape in every URL component" of RFC 3986.

## 7. Java 10: use the `Charset` overload

In modern Java, the recommended way to write form encoding is:

~~~java
import java.net.URLEncoder;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;

String encoded = URLEncoder.encode(value, StandardCharsets.UTF_8);
String decoded = URLDecoder.decode(encoded, StandardCharsets.UTF_8);
~~~

`StandardCharsets.UTF_8` is a predefined `Charset` object.

| Call | Status/meaning |
| --- | --- |
| `URLEncoder.encode(s, StandardCharsets.UTF_8)` | **Java 10+**, selects UTF-8 directly via `Charset` |
| `URLDecoder.decode(s, StandardCharsets.UTF_8)` | **Java 10+**, selects UTF-8 directly via `Charset` |
| `URLEncoder.encode(s, "UTF-8")` | Older overload with `String` charset name; still usable |
| `URLDecoder.decode(s, "UTF-8")` | Older overload with `String` charset name; still usable |
| `URLEncoder.encode(s)` | Overload without encoding is **deprecated**, depends on default charset |
| `URLDecoder.decode(s)` | Overload without encoding is **deprecated**, depends on default charset |

Advantages of the `Charset` overload:
- Eliminates typing charset names as strings manually.
- Independent of default charset configuration.
- Does not require handling checked `UnsupportedEncodingException` just to use standard UTF-8.
- Clearly expresses the **encoding contract** to both client and server.

**Warning:** Both methods accepting `Charset` throw `NullPointerException` if the input string or charset is `null`. `URLEncoder` is not a method that turns `null` into an empty string. Handle data absence according to the business contract before encoding.

## 8. Complete Java 17+ program

Create the file **FormSpacePlusPercentDemo.java**:

~~~java
import java.net.URLDecoder;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public class FormSpacePlusPercentDemo {

    static String encode(String value) {
        return URLEncoder.encode(value, StandardCharsets.UTF_8);
    }

    static String decode(String value) {
        return URLDecoder.decode(value, StandardCharsets.UTF_8);
    }

    // Encode name and value SEPARATELY, do not encode the = separator.
    static String pair(String key, String value) {
        return encode(key) + "=" + encode(value);
    }

    // Illustrative parser for simple form pairs.
    // Supports repeated field names, empty values, and = inside values.
    static Map<String, List<String>> parseForm(String form) {
        var result = new LinkedHashMap<String, List<String>>();

        if (form.isEmpty()) {
            return result;
        }

        // Split on UNDECODED & signs.
        for (String field : form.split("&", -1)) {
            int equals = field.indexOf('=');

            String rawKey = equals < 0
                    ? field
                    : field.substring(0, equals);

            String rawValue = equals < 0
                    ? ""
                    : field.substring(equals + 1);

            String key = decode(rawKey);
            String value = decode(rawValue);

            result.computeIfAbsent(key, ignored -> new ArrayList<>())
                    .add(value);
        }

        return result;
    }

    public static void main(String[] args) {
        // The three most easily confused rules.
        System.out.println("space encoded = " + encode("a b"));
        System.out.println("plus encoded = " + encode("a+b"));
        System.out.println("percent encoded = " + encode("a%b"));

        System.out.println("raw plus decoded = " + decode("a+b"));
        System.out.println("escaped plus decoded = " + decode("a%2Bb"));
        System.out.println("escaped percent decoded = " + decode("a%25b"));

        // Vietnamese text is encoded via UTF-8 bytes.
        System.out.println("unicode encoded = " + encode("cà phê"));
        System.out.println("unicode decoded = "
                + decode(encode("cà phê")));

        // Escape = and & if they are DATA.
        String specialField = pair("note", "x=y&z");
        System.out.println("encoded separators = " + specialField);
        System.out.println("decoded separators = "
                + parseForm(specialField).get("note").get(0));

        // Build form with literal +, %, repeated field name, and empty value.
        String form = pair("q", "a+b 100%")
                + "&" + pair("tag", "cà phê")
                + "&" + pair("tag", "trà")
                + "&" + pair("empty", "");

        Map<String, List<String>> parsed = parseForm(form);

        System.out.println("form q raw = "
                + form.substring(0, form.indexOf('&')));
        System.out.println("form q decoded = "
                + parsed.get("q").get(0));
        System.out.println("form tags = " + parsed.get("tag"));
        System.out.println("form empty value = "
                + parsed.get("empty").get(0).isEmpty());

        // Prove %25 must not be decoded a second time.
        System.out.println("encoded literal escape = " + encode("%2B"));
        System.out.println("decode once = " + decode("%252B"));

        // Standalone % is a syntactically invalid escape.
        try {
            decode("100%");
        } catch (IllegalArgumentException ex) {
            System.out.println("malformed percent = rejected");
        }
    }
}
~~~

Compile and run with **JDK 17 or later**:

~~~bash
javac FormSpacePlusPercentDemo.java
java FormSpacePlusPercentDemo
~~~

**Exact output:**

~~~text
space encoded = a+b
plus encoded = a%2Bb
percent encoded = a%25b
raw plus decoded = a b
escaped plus decoded = a+b
escaped percent decoded = a%b
unicode encoded = c%C3%A0+ph%C3%AA
unicode decoded = cà phê
encoded separators = note=x%3Dy%26z
decoded separators = x=y&z
form q raw = q=a%2Bb+100%25
form q decoded = a+b 100%
form tags = [cà phê, trà]
form empty value = true
encoded literal escape = %252B
decode once = %2B
malformed percent = rejected
~~~

### Explaining the output

1. `encode("a b")` produces `a+b`: ASCII space is represented by `+`.
2. `encode("a+b")` produces `a%2Bb`: the plus sign is original data and must be preserved as `%2B`.
3. `encode("a%b")` produces `a%25b`: a literal percent sign becomes `%25`.
4. `decode("a+b")` is `a b`, whereas `decode("a%2Bb")` is `a+b`. **These are two different encoded strings**.
5. `cà phê` is converted via UTF-8, where `à` becomes `%C3%A0` and `ê` becomes `%C3%AA`.
6. `pair("note","x=y&z")` encodes only **data**, so `=` and `&` inside the value become `%3D` and `%26`.
7. The parser splits pairs on **undecoded `&`**, then splits at the **first `=`**. Hence `x=y&z` is still accurately restored when parsed.
8. `tag` appears twice and is stored as a `List<String>`, avoiding losing values when a field has multiple elements.
9. The empty value in `empty=` is kept as an empty string, not dropped because `split(...,-1)` preserves empty parts.
10. The original string `%2B`, when encoded, becomes `%252B`, and decoding once returns `%2B` rather than turning into `+`.
11. `decode("100%")` throws `IllegalArgumentException` because the escape lacks two hex digits; the program catches the error and prints a deterministic message, independent of JDK exception text.

This is a **complete, compilable program** that makes no network requests. The `parseForm` structure is an illustrative parser for simple pairs; when handling real HTTP, prefer a framework's parser or a library supporting full protocol requirements and data limits.

## 9. Building form data: encode each key and value

Suppose a form has two fields:

~~~text
q = A+B 100%
note = x=y&z
~~~

If you concatenate raw data directly into:

~~~text
q=A+B 100%&note=x=y&z
~~~

there will be multiple errors:
- `+` in `A+B` may be decoded into a space.
- `%` in `100%` is an invalid escape.
- `&` inside `x=y&z` may be mistaken for starting a new field.
- `=` inside the value is not always preserved by buggy hand-rolled parsers.

**Right way:** encode the **name** and **value** of each field; only then join with `=` and `&` delimiters:

~~~java
String body = URLEncoder.encode("q", StandardCharsets.UTF_8)
        + "="
        + URLEncoder.encode("A+B 100%", StandardCharsets.UTF_8)
        + "&"
        + URLEncoder.encode("note", StandardCharsets.UTF_8)
        + "="
        + URLEncoder.encode("x=y&z", StandardCharsets.UTF_8);

System.out.println(body);
// q=A%2BB+100%25&note=x%3Dy%26z
~~~

This is an illustrative snippet inside a method. If you call `URLEncoder.encode` **on the entire assembled form string**, the structural `=`/`&` delimiters will also be escaped; the receiving side will no longer be able to split the fields as intended.

### `+` has two meanings depending on stage

Keep them distinct:

~~~text
Original value:   A+B C
Encoded value:    A%2BB+C
Placed in form:   q=A%2BB+C
Decoded value:    A+B C
~~~

- `%2B` is a `+` sign **belonging to the original data**.
- `+` after `B` is a **space** belonging to the original data.
- Do not conflate them when handling encoded data.

## 10. Parse in the right order: split form first, decode later

Suppose there is a form-encoded string:

~~~text
note=x%3Dy%26z&name=A%2BB+C
~~~

Correct processing sequence:
1. Split pairs on **undecoded** `&` signs.
2. Within each pair, find the first **undecoded** `=` sign as the key/value boundary.
3. Apply `URLDecoder.decode(..., UTF_8)` separately to **key** and **value**.
4. Perform business validation, handle repeated field names, and enforce input limits per schema.

Single-pair example:

~~~java
String encodedValue = "x%3Dy%26z";
System.out.println(URLDecoder.decode(
        encodedValue, StandardCharsets.UTF_8));
// x=y&z
~~~

**Wrong if you decode the entire form first and then split:** when `%26` turns into `&`, the parser may mistake `&` belonging to the **value's content** for a **structural delimiter**. When `%3D` becomes `=`, custom key/value splitting can also break.

**Using multiple values with the same name:** a form can contain `tag=java&tag=io`. If using `Map<String,String>` with only one value per key, you can accidentally overwrite a `tag`. Decide the contract explicitly: retain multiple values in `Map<String,List<String>>`, or accept only one value and report an error on duplicates.

**Note on the demo parser:** questions like pairs without `=`, extra `&` signs, duplicate parameter names, or empty `key=` strings must be defined by the system. The example in section 8 chooses an empty value for pairs missing `=`; do not claim every HTTP framework applies that exact policy.

## 11. Distinguishing form encoding from URI paths and other components

The class name `URLEncoder` can be misleading. **Do not use `URLEncoder.encode` to encode an entire URL**:

~~~java
String entireUrl = "https://example.com/a b?q=x+y";
// URLEncoder.encode(entireUrl, StandardCharsets.UTF_8)
// will also escape : / ? = & ... and is NOT a way to fix a whole URL.
~~~

This is an illustrative snippet.

### Form-encoded body

When sending an HTTP form body:

~~~text
Content-Type: application/x-www-form-urlencoded; charset=UTF-8

q=A%2BB+C&note=100%25
~~~

The `+` in `q` and `%` in `note` are interpreted according to form encoding.

With **Java 17+**, a request can be constructed **without sending**:

~~~java
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;

String body = "q=" + URLEncoder.encode(
        "A+B C", StandardCharsets.UTF_8);

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://example.invalid/submit"))
        .header("Content-Type",
                "application/x-www-form-urlencoded; charset=UTF-8")
        .POST(HttpRequest.BodyPublishers.ofString(
                body, StandardCharsets.UTF_8))
        .build();
~~~

This is an **illustrative snippet inside a method**; it does not call `send`. `example.invalid` is an example domain, not a real endpoint. `HttpClient` belongs to Java 11+, while the `URLEncoder.encode(String,Charset)` overload belongs to Java 10+.

### Form-style query parameters

Many systems use form encoding rules when passing query parameters:

~~~java
String queryValue = URLEncoder.encode(
        "A+B C", StandardCharsets.UTF_8);

String url = "https://example.invalid/search?q=" + queryValue;
// q=A%2BB+C
~~~

In this case, the `q` part is encoded accurately per the **form-style query parameter** contract. However, URI paths, fragments, and other components **have separate escaping rules**; do not apply `+` → space broadly across an entire URI.

When using `java.net.URI`, distinguish:
- `uri.getRawQuery()`: query form **with percent escapes undecoded**, better suited when you actually need to process query percent escapes in form-style.
- `uri.getQuery()`: query form with percent escapes processed per `URI` semantics. Avoid feeding this string into a form decoder without understanding the impact of **repeated decoding**.

**Prefer a trusted HTTP/framework library** to manage query parameters whenever possible, as they typically provide URI-building and parameter-parsing APIs tailored to context rather than manual string concatenation/decoding.

## 12. Double encoding and double decoding: why is it easy to lose `+`?

Suppose the original data is literally four characters:

~~~text
%2B
~~~

This data **is not a plus sign**; it is a character string containing a percent sign, digit 2, and letter B.

When encoding:

~~~java
System.out.println(URLEncoder.encode("%2B", StandardCharsets.UTF_8));
// %252B
~~~

If decoded **once**:

~~~java
System.out.println(URLDecoder.decode("%252B", StandardCharsets.UTF_8));
// %2B
~~~

If decoded a **second time**:

~~~java
System.out.println(URLDecoder.decode("%2B", StandardCharsets.UTF_8));
// +
~~~

At this point the original information has been altered: `%2B` (the data string) became `+` (a different character). If code decodes the newly created plus sign a third time, it can even turn into a **space**.

**Safe rule:** at every boundary, know whether the data is currently a **raw value** or an **encoded value**. Only encode when putting a raw value into a form component; only decode once per the source's contract. Do not stack multiple uncontrolled decoder layers.

This bug affects more than display: data can be mishandled in path validation, signatures, filters, product codes, or application inputs. If the application must process URLs from untrusted sources, use a well-defined parse/normalize/validate pipeline and test cases with multiple escape layers.

### Why is manual replacement with `String.replace` insufficient?

A dangerous approach:

~~~java
String encoded = raw.replace(" ", "+");
~~~

It **does not handle literal `+` signs**, `%`, `&`, `=`, or Unicode characters. Upon reaching the receiver, information can be misinterpreted.

Another wrong approach:

~~~java
String decoded = form.replace("+", " ");
~~~

This approach only handles plus signs and **does not decode `%2B`, `%25`, and UTF-8 `%HH` bytes**. Thus, do not use simple string replacement as a general-purpose form encoder/decoder.

**Use `URLEncoder`/`URLDecoder` properly for form fields**, and use specialized URI/HTTP parsers when data is in a more complex context.

## 13. Common mistakes

### Mistake 1 — Concatenating raw values containing `+` into a form

~~~text
Wrong: q=1+2
Right: q=1%2B2
~~~

If the receiver uses form decoding, the wrong form produces `1 2` instead of `1+2`.

### Mistake 2 — Sending raw percent signs

~~~text
Wrong: discount=20%
Right: discount=20%25
~~~

A raw `%` can cause the decoder to treat the remainder as an incomplete escape and throw `IllegalArgumentException`.

### Mistake 3 — Treating every `+` in a URL as a space

That rule belongs to the form format, and does not automatically apply to paths or all parts of a URI. Before decoding, know whether you are processing a **form body**, a **form-style query value**, or **another URI component**.

### Mistake 4 — Encoding the entire query string after joining delimiters

If you encode `q=a+b&tag=java` as a single value, the structural `=` and `&` signs get escaped, losing the multi-field structure. Encode each key/value separately first, and only then join pairs.

### Mistake 5 — Decoding the entire form before splitting

`%26` inside a value turns into `&` and can be split erroneously into a new field. Split raw first, decode components later.

### Mistake 6 — Decoding twice

`%252B` decodes once to `%2B`; decoding a second time turns it into `+`. The result no longer matches the original data.

### Mistake 7 — Using the overload without specifying a charset

`URLEncoder.encode(String)` and `URLDecoder.decode(String)` without an encoding are deprecated and depend on the default charset. In Java 10+, use the overload accepting `StandardCharsets.UTF_8` explicitly.

### Mistake 8 — Assuming `%HH` is always one Unicode character

One `%HH` represents **one byte**. The character `à` in UTF-8 requires `%C3%A0`, not a single escape.

### Mistake 9 — Expecting the decoder to block all malformed encoded data

The decoder can report errors on **syntactically invalid** escapes, yet syntactically valid `%HH` escapes can still form invalid byte sequences under the chosen charset and be replaced with a replacement character. Validate data after decoding or use a strict decoder when the system requires it.

### Mistake 10 — Not validating decoded data

Encoding is not a **validation** step. A value containing `&`, `/`, spaces, or emoji can be transmitted via form encoding validly, yet still needs validation against business format after decoding.

### Mistake 11 — Confusing an empty value with an absent field

`name=` denotes **the `name` field is present with an empty value** in many form protocols; a request without any `name` field is a different case. The parser and business logic must decide how to distinguish them. `URLDecoder.decode("")` returns an empty string, not `null`.

### Mistake 12 — Relying on ordering/formatting not guaranteed by the framework

Frameworks may normalize, decode, and return data through their own APIs. Do not re-decode strings already converted into raw values by the framework. If comparing signatures or byte-level logs, specify clearly whether the signed or logged data is the **encoded form** or **decoded value**.

## 14. Checklist for building safe form encoding

Before implementing, answer these in order:

1. **What is the data source?** A raw string from the application, or a string already encoded by a framework?
2. **Where will the data be placed?** HTTP form body, form-style query parameter, URI path, or other content?
3. **Is the charset agreed upon?** For ordinary text, use `StandardCharsets.UTF_8`.
4. **Are names and values encoded separately?** Only join `=` and `&` after encoding.
5. **Are spaces encoded as `+`?** And literal plus signs as `%2B`?
6. **Have `%` signs in raw data become `%25`?** Do not pass raw percent escapes if they are original data.
7. **Is the receiving side parsing at the right layer?** Split raw pairs before decoding each key/value.
8. **Is it decoded only once?** Avoid unintentionally turning `%252B` into `+`.
9. **Are repeated field names, empty values, and malformed data handled?** Do not silently drop records.
10. **Is business data validated after decoding?** Charsets and form decoders do not replace validation.
11. **Are appropriate size limits and filters in place?** Untrusted input can be very long or contain many escape sequences.
12. **Have Vietnamese text and the three special characters been tested?** Minimum cases: `"a b"`, `"a+b"`, `"100%"`, `"cà phê"`, `"x=y&z"`.

## 15. Self-check knowledge test

**Question 1.** Which string does `URLEncoder.encode("a b", UTF_8)` return?

**Answer:** `a+b`. ASCII space is encoded as `+` in form encoding.

**Question 2.** Which string does `URLEncoder.encode("a+b", UTF_8)` return?

**Answer:** `a%2Bb`. The plus sign is original data and must be encoded as `%2B`.

**Question 3.** What does `URLEncoder.encode("100%", UTF_8)` return?

**Answer:** `100%25`. A literal `%` must become `%25`.

**Question 4.** What result does `URLDecoder.decode("x+y", UTF_8)` give?

**Answer:** `x y`, because a plus sign in form-encoded text means an ASCII space.

**Question 5.** What result does `URLDecoder.decode("x%2By", UTF_8)` give?

**Answer:** `x+y`, because `%2B` is the byte for a literal plus sign.

**Question 6.** Why can `URLDecoder.decode("100%", UTF_8)` throw an exception?

**Answer:** `%` is not followed by two hex digits to form a `%HH` escape. This is a percent-encoding syntax error.

**Question 7.** What is the UTF-8 form encoding of `"cà phê"`?

**Answer:** `c%C3%A0+ph%C3%AA`. Accented letters are represented by UTF-8 bytes, and the space becomes `+`.

**Question 8.** Why not decode the entire string `note=x%3Dy%26z` before identifying fields?

**Answer:** `%26` will become `&` inside the value's data, which the parser can mistake for a field separator. Split pairs on raw text and then decode key/value.

**Question 9.** If the raw input is the string `%2B`, what must be returned after one encode and one decode pass?

**Answer:** Encode to `%252B`, then decode once back to **the string `%2B`**. It must not be decoded further into a plus sign.

**Question 10.** Which Java version does `URLEncoder.encode(String, Charset)` belong to?

**Answer:** Java 10+, same as `URLDecoder.decode(String, Charset)`.

**Question 11.** Should `URLEncoder` be used to encode the path `/users/A B` as a whole block?

**Answer:** No. `URLEncoder` is a form-encoding utility and will also encode the `/` characters. Use a URI-building API or an encoder for individual path segments per contract.

**Question 12.** If a framework has already handed code the string `A+B` **decoded** from `A%2BB`, should `URLDecoder.decode("A+B")` be called again?

**Answer:** No. A second decode pass will turn the literal plus sign into a space, corrupting the data.

## 16. Final takeaways

1. **Form encoding uses `+` for ASCII spaces**; do not confuse `+` in encoded text with a literal plus sign.
2. **Literal `+` must be encoded as `%2B`**; **literal `%` must be encoded as `%25`**.
3. **`%HH` represents one byte**, not necessarily one character. Use UTF-8 consistently to support Vietnamese and Unicode.
4. **`URLEncoder.encode(s, StandardCharsets.UTF_8)` and `URLDecoder.decode(s, StandardCharsets.UTF_8)` have existed since Java 10**, allowing the charset to be specified via object rather than the default charset.
5. **Encode each key/value separately**, and only then join `=` and `&`; when parsing, split on raw delimiters **first** and decode key/value **later**.
6. **Do not decode twice**, and do not use `URLDecoder` indiscriminately for an entire URL, path, or fragment.
7. `URLDecoder` detects many syntactically invalid percent escapes, yet **does not replace encoding validation and business data validation**.
8. Prefer HTTP/framework APIs tailored to the specific context, and test cases with spaces, `+`, `%`, Vietnamese diacritics, `&`/`=` characters, empty values, and repeated parameters.

**Applicable official references:**
- [Oracle Java SE 10 — `URLEncoder`, `encode(String, Charset)` overload](https://docs.oracle.com/javase/10/docs/api/java/net/URLEncoder.html).
- [Oracle Java SE 17 — `URLEncoder` and form encoding rules](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/URLEncoder.html).
- [Oracle Java SE 17 — `URLDecoder`, plus and percent escapes](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/URLDecoder.html).
- [Oracle Java SE 17 — `StandardCharsets`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/charset/StandardCharsets.html).
