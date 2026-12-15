# Encode Each Key and Value Before Joining a Query

## 1. Why must each component be encoded?

When building a *query string* or form body in the `application/x-www-form-urlencoded` format, data is typically represented as pairs:

~~~text
key1=value1&key2=value2&key3=value3
~~~

In this format, `&` is used to separate pairs; `=` separates a key from its value. If the actual data contains `&`, `=`, spaces, plus signs `+`, percent signs `%`, or Unicode letters, **you must not concatenate raw data directly** into the structure above.

For example, the user enters:

~~~text
Key:   q
Value: Hà Nội & Java+?
~~~

**Wrong approach:**

~~~java
// Incorrect data example; do not use in real applications:
String query = "q=" + "Hà Nội & Java+?";
~~~

The result contains an unencoded `&`. A form-style parameter processor may mistakenly interpret `& Java+?` as the next part of the query instead of belonging to the **value** of key `q`. Plus signs can also easily be interpreted as spaces.

**Right approach:** encode **each key and each value**, and only then join the structurally meaningful separators.

~~~java
// Java 10+; illustrative code inside a method.
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;

String key = "q";
String value = "Hà Nội & Java+?";

String query = URLEncoder.encode(key, StandardCharsets.UTF_8)
        + "="
        + URLEncoder.encode(value, StandardCharsets.UTF_8);

System.out.println(query);
// q=H%C3%A0+N%E1%BB%99i+%26+Java%2B%3F
~~~

The two `import` lines in the block above **illustrate the required imports**; when writing a real Java file, place imports at the top of the file, not inside a method. Section 9 has a complete runnable program.

**Formula to remember:**

~~~text
encode(key1) + "=" + encode(value1)
       + "&" +
encode(key2) + "=" + encode(value2)
       + "&" + ...
~~~

Do not use `encode(key1 + "=" + value1 + "&" + ...)`: when encoding the entire assembled string, the `=` and `&` signs serving as **structure** are also encoded, preventing the receiving parser from splitting pairs properly.

## 2. Standard API since Java 10: URLEncoder.encode(String, Charset)

`java.net.URLEncoder` is a utility class for **HTML form data encoding** in the `application/x-www-form-urlencoded` format, not a general-purpose encoder for all parts of a URL.

Java 10 added the overload:

~~~java
// API signature, not a method to declare yourself:
public static String encode(String s, Charset charset)
~~~

Java 17+ example:

~~~java
String encoded = URLEncoder.encode(
        "a&b=c + 100%",
        StandardCharsets.UTF_8
);

System.out.println(encoded); // a%26b%3Dc+%2B+100%25
~~~

According to form encoding rules:

| Raw data | Encoded with `URLEncoder` / UTF-8 | Explanation |
| --- | --- | --- |
| `a b` | `a+b` | Space becomes `+` |
| `a+b` | `a%2Bb` | Literal plus sign must be encoded as `%2B` |
| `a&b` | `a%26b` | `&` is data, not a pair separator |
| `a=b` | `a%3Db` | `=` is data, not a key–value separator |
| `100%` | `100%25` | `%` is encoded to avoid confusion with `%HH` sequences |
| `a/b` | `a%2Fb` | `/` is encoded per form rules |
| `a?b#c` | `a%3Fb%23c` | `?` and `#` become data |
| `Hà Nội` | `H%C3%A0+N%E1%BB%99i` | Unicode characters via UTF-8 bytes then percent-encoding |

In form encoding, ASCII letters/digits and the characters `. - * _` remain unchanged. Most other characters are converted to bytes of the charset, then represented by `%` and two hex digits per byte. Thus, multi-byte Unicode characters typically produce multiple `%HH` sequences.

### Why use StandardCharsets.UTF_8?

~~~java
URLEncoder.encode(value, StandardCharsets.UTF_8);
~~~

- `StandardCharsets.UTF_8` is a standard constant, readily available across modern JDKs.
- UTF-8 suits Unicode text, Vietnamese, and web form handling conventions.
- Specifying the charset makes results deterministic across Java 10, Java 17, and newer JDKs.
- The `Charset` overload **does not require** handling `UnsupportedEncodingException` like the overload taking a charset name as a `String`.
- `URLEncoder.encode(String, Charset)` throws `NullPointerException` if the string to encode or the `Charset` object is `null`; establish a data policy before calling.

The older `URLEncoder.encode(String)` overload **should not be used**: it is marked deprecated because it depends on the default charset. The overload accepting `String encodingName` still exists, yet can require handling `UnsupportedEncodingException` and is more prone to typos in charset names. Use `StandardCharsets.UTF_8` when the protocol specifies UTF-8.

## 3. Correct order of operations: encode data first, join separators later

Given a list of key–value pairs `(kᵢ, vᵢ)`, the standard process has three steps:

1. Obtain keys and values in **original, unencoded form**.
2. Call `URLEncoder.encode(kᵢ, UTF_8)` and `URLEncoder.encode(vᵢ, UTF_8)` **separately**.
3. Join each pair with an unencoded `=`, then join pairs with an unencoded `&`.

Example:

~~~java
// Inside a method, with URLEncoder and StandardCharsets imported.
String name = URLEncoder.encode("full name", StandardCharsets.UTF_8);
String value = URLEncoder.encode("An & Bình", StandardCharsets.UTF_8);
String tag = URLEncoder.encode("tag", StandardCharsets.UTF_8);
String tagValue = URLEncoder.encode("a+b", StandardCharsets.UTF_8);

String query = name + "=" + value + "&" + tag + "=" + tagValue;
System.out.println(query);
// full+name=An+%26+B%C3%ACnh&tag=a%2Bb
~~~

`full+name`, `An+%26+B%C3%ACnh`, `tag`, and `a%2Bb` have each been encoded separately. The `&` sitting between **the two pairs** is an intentional separator; the `&` inside the value `An & Bình` is preserved as `%26`.

### Why must keys be encoded too?

Keys often have simple forms like `q` or `page`, but there is no guarantee every system uses only alphanumeric characters:

~~~java
String key = "filter[a&b]";
String value = "x=y";

String pair = URLEncoder.encode(key, StandardCharsets.UTF_8)
        + "="
        + URLEncoder.encode(value, StandardCharsets.UTF_8);

System.out.println(pair);
// filter%5Ba%26b%5D=x%3Dy
~~~

If you encode **only the value**, a key containing `&` or `=` can still break the structure. Some frameworks support keys like `filter[name]` or arrays using square brackets; encoding the key still conforms to form encoding. The server needs to decode before applying the application's key naming rules.

### Do not encode twice

~~~java
// Already encoded:
String once = URLEncoder.encode("a&b", StandardCharsets.UTF_8);
System.out.println(once); // a%26b

// Encoding AGAIN turns % into %25:
String twice = URLEncoder.encode(once, StandardCharsets.UTF_8);
System.out.println(twice); // a%2526b
~~~

If the receiver only decodes once, `a%2526b` becomes `a%26b` instead of `a&b`. Do not pass an already encoded value back into the encoding function. Maintain a clear boundary: **raw data → encode exactly once → assemble form**.

## 4. Do not confuse form encoding with encoding an entire URL

`URLEncoder` is often called a "URL encoder", yet the Javadoc states its exact purpose is **HTML form encoding**. It uses the `space → +` rule, differing from many ways of percent-encoding URI components under RFC 3986.

**Do not use:**

~~~java
String baseUrl = "https://example.com/search";
String entireUrl = baseUrl + "?q=Java & Kotlin";

// Wrong: turns scheme, :, /, ?, &, = into form data as well.
String wrong = URLEncoder.encode(
        entireUrl, StandardCharsets.UTF_8);
~~~

The result `wrong` will no longer be a URL with the original `https://.../search?q=...` structure.

**Right approach:** keep the known trusted URL portion intact, and form-encode only the keys/values:

~~~java
String baseUrl = "https://example.com/search"; // No query/fragment yet.
String query = URLEncoder.encode("q", StandardCharsets.UTF_8)
        + "="
        + URLEncoder.encode("Java & Kotlin", StandardCharsets.UTF_8);

java.net.URI uri = java.net.URI.create(baseUrl + "?" + query);
System.out.println(uri.getRawQuery().equals(query)); // true
~~~

Here `baseUrl` is predefined and **contains no query or fragment**. `URI.create(...)` accepts a complete URI string in which the query part is validly percent-encoded. `getRawQuery()` returns the encoded query without decoding `%HH`.

### If the original URL already has a query or fragment

Do not blindly append `"?" + query`:

- A URL that already has `?a=1` needs the rule of joining additional parameters with `&`.
- For a URL with a `#section` fragment, the query must sit **before the `#` sign**, not after it.
- Parameters in the old query may already be encoded; re-encoding the entire `getRawQuery()` will turn `%` signs into `%25`.
- Some `URI` construction methods take **unencoded components** and may auto-escape `%`; do not blindly pass an **already encoded** query into an API and let it encode a second time.

In real applications, prefer a URI/query builder that properly understands **raw versus decoded components** and the form encoding used by the framework. If building manually, separate scheme/authority/path/query/fragment, choose rules for existing queries, and write tests for cases containing `?`, `&`, `%`, and `#`.

### Do not use URLEncoder for URL paths

~~~text
https://example.com/products/a/b?filter=x
                    ^^^^^ path     ^ query
~~~

`/` signs in a path normally serve to separate segments. `URLEncoder.encode("a/b", UTF_8)` produces `a%2Fb`, yet the form rule `space → +` **is not** a general rule for path segments. Path/URI builder methods have their own percent-encoding contracts; choose the API matching the **URI component** being built.

Specifically, when user data is a path segment, do not concatenate `/`, `?`, `#`, or `..` directly into the path without proper parsing/validation rules.

## 5. Creating multiple pairs: use a structure that preserves repeated keys

In forms, the same key may appear multiple times:

~~~text
tag=java&tag=unicode&tag=form
~~~

For example, a filter for multiple tags or a form with multiple values for the same field name. A regular `Map<String,String>` **cannot store multiple entries with the same key**. Calling `put("tag", ...)` multiple times will overwrite older values.

To preserve **order and number of occurrences**, use a list of pairs:

~~~java
// Java 17+: simple record for unencoded data.
record Pair(String key, String value) {}

var pairs = List.of(
        new Pair("tag", "Java 10"),
        new Pair("tag", "UTF-8"),
        new Pair("sort", "newest")
);
~~~

`record Pair` is an illustrative type declaration. It can be a nested record inside the class containing the handling method, as in the runnable program in section 9.

### Using StringJoiner to join

~~~java
// Inside a method having List<Pair> pairs from the example above.
var joiner = new java.util.StringJoiner("&");

for (Pair pair : pairs) {
    String k = URLEncoder.encode(
            pair.key(), StandardCharsets.UTF_8);
    String v = URLEncoder.encode(
            pair.value(), StandardCharsets.UTF_8);
    joiner.add(k + "=" + v);
}

System.out.println(joiner.toString());
// tag=Java+10&tag=UTF-8&sort=newest
~~~

`StringJoiner("&")` only adds `&` **between** pairs, without adding a leading/trailing `&`. Value data is not inserted raw. Using `List<Pair>` lets the caller control pair order and keep repeated names; whether a server/framework accepts repeated names as a list or picks a single value must be verified on the receiving side.

**There is no Java rule guaranteeing whether the first or last value of a repeated key is kept by the server:** that is the policy of the request decoder or framework.

### Empty values and absent values

~~~java
String emptyValue = URLEncoder.encode("", StandardCharsets.UTF_8);
System.out.println("empty=" + emptyValue); // empty=
~~~

`"empty="` represents a pair with key `empty` and an **empty string value**. It can differ from not sending the `empty` parameter at all, and depending on the parser can differ from a bare `"empty"` element without an `=` sign.

Therefore, if the API needs to distinguish these states:

- **Absent parameter:** do not add a pair.
- **Empty string value:** add `encode(key) + "="`.
- **Null value:** requires an explicit policy; `URLEncoder.encode(null, UTF_8)` throws `NullPointerException`. Do not arbitrarily turn null into `""` if business logic treats it as a distinct state.

## 6. Decoding on the receiving side: split pairs first, URLDecoder later

`java.net.URLDecoder.decode(String, Charset)` (also added in **Java 10**) performs the inverse of `URLEncoder` for `application/x-www-form-urlencoded` data:

- `+` in encoded data → space.
- `%HH` → byte, then decoded according to the Charset.
- `%2B` → literal plus sign.
- `%26` → `&` inside key/value, not a pair-splitting character.

~~~java
// Inside a method with import java.net.URLDecoder.
String encodedValue = "H%C3%A0+N%E1%BB%99i+%26+Java%2B%3F";

String decoded = URLDecoder.decode(
        encodedValue, StandardCharsets.UTF_8);

System.out.println(decoded); // Hà Nội & Java+?
~~~

### Decoding order matters

**Wrong:** decode the entire raw query, and only then split on `&`:

~~~java
// Anti-pattern:
String query = "q=a%26b&tag=x+y";
String prematurelyDecoded = URLDecoder.decode(
        query, StandardCharsets.UTF_8);
// prematurelyDecoded = "q=a&b&tag=x y"
// If split("&") is called here, the value "a&b" will be split wrongly.
~~~

**Right:** split the raw query on `&`, find the **first `=` sign** in each pair, and then decode key and value separately:

~~~java
// Inside a method, illustrating one pair:
String rawPair = "q=a%26b";
int equals = rawPair.indexOf('=');

String key = URLDecoder.decode(
        rawPair.substring(0, equals), StandardCharsets.UTF_8);
String value = URLDecoder.decode(
        rawPair.substring(equals + 1), StandardCharsets.UTF_8);

System.out.println(key);   // q
System.out.println(value); // a&b
~~~

`indexOf('=')` splits at the **first** structural equals sign. `=` signs belonging to data were encoded as `%3D` so they do not conflict. If a parser accepts raw `=` signs in values, an appropriate policy must also be chosen; the example code in section 9 requires each pair to have an `=` character.

### Decode exactly once

~~~java
String encoded = "q=100%25";

String value = URLDecoder.decode(
        encoded.substring(encoded.indexOf('=') + 1),
        StandardCharsets.UTF_8);

System.out.println(value); // 100%
~~~

Do not automatically call `URLDecoder.decode` a second time on `"100%"`: the `%` here is **literal data**, no longer a valid escape to decode further. Double decoding can alter control characters and break validation.

### Invalid escapes must be handled

~~~java
try {
    URLDecoder.decode("x%ZZ", StandardCharsets.UTF_8);
} catch (IllegalArgumentException expected) {
    System.out.println("invalid escape");
}
// invalid escape
~~~

A `%` sequence not accompanied by two valid hex digits can cause `URLDecoder` to throw `IllegalArgumentException`. When receiving data from HTTP requests, handle parsing errors explicitly instead of ignoring them and treating the parameter as absent.

## 7. POST form bodies and GET query strings: same structure, different transport locations

**GET query string:**

~~~text
GET /search?q=Java+10&tag=UTF-8 HTTP/1.1
~~~

The part after `?` in the URI carries query pairs. If the server uses form conventions, it decodes `+` to space and `%HH` to corresponding bytes. Do not automatically apply form decoding rules to **every URI query of every protocol**: RFC 3986 does not define `+` as meaning space for all queries in general.

**POST form body:**

~~~http
POST /submit HTTP/1.1
Content-Type: application/x-www-form-urlencoded; charset=UTF-8

name=An+%26+B%C3%ACnh&tag=Java+10
~~~

The `Content-Type` header indicates the body is in `application/x-www-form-urlencoded` format. The body uses the same pair-joining syntax as a form query, yet has **no** `?` or `#...` fragment; it is the request body content. HTTP libraries/frameworks may auto-encode forms when you pass structured data to an API; do not encode manually a second time if the library already does so.

### Java 17 HttpClient: sending a form body properly when needed

~~~java
// Illustrative snippet; NO network request is executed here.
String formBody = "name=An+%26+B%C3%ACnh&tag=Java+10";

var request = java.net.http.HttpRequest.newBuilder(
        java.net.URI.create("https://example.com/submit"))
        .header("Content-Type",
                "application/x-www-form-urlencoded; charset=UTF-8")
        .POST(java.net.http.HttpRequest.BodyPublishers.ofString(
                formBody, StandardCharsets.UTF_8))
        .build();
~~~

`BodyPublishers.ofString(..., UTF_8)` converts the **already form-encoded string** into UTF-8 bytes for sending. It does not convert raw data into `key=value` pairs by itself. Therefore, encode only once when constructing the form body. This example **only builds the HttpRequest**, without calling `HttpClient.send`.

### URL queries are unsuitable for sensitive data

Data in a URL can appear in browser history, server logs, analytics systems, diagnostic output, and URL-sharing contexts. Do not put passwords, secret tokens, or sensitive personal data into query strings simply because they are percent-encoded. **Encoding is not security encryption** and does not replace HTTPS, authentication, authorization, or log retention policies.

## 8. Common mistakes with plus signs, percent signs, and Unicode characters

### Spaces differ from literal plus signs

~~~java
String space = URLEncoder.encode("a b", StandardCharsets.UTF_8);
String plus = URLEncoder.encode("a+b", StandardCharsets.UTF_8);

System.out.println(space); // a+b
System.out.println(plus);  // a%2Bb
~~~

If you build a form string by directly concatenating `"a+b"` as a value, a standard parser will decode `+` into a **space**, resulting in `"a b"`. To preserve a literal plus sign, send `%2B`.

### Percent signs must be encoded

~~~java
System.out.println(
        URLEncoder.encode("100%", StandardCharsets.UTF_8)
); // 100%25
~~~

When `%25` is decoded **once**, it becomes `%`. Do not decode twice or treat `"100%"` as a value that is still encoded.

### Unicode encodes as UTF-8 bytes

~~~java
System.out.println(
        URLEncoder.encode("Hà Nội", StandardCharsets.UTF_8)
); // H%C3%A0+N%E1%BB%99i
~~~

`à` has two UTF-8 bytes (`C3 A0`), and `ộ` has three bytes (`E1 BB 99`); hence they are represented by multiple `%HH` groups. The space between the two words is form-encoded as `+`.

If the receiving side uses a different charset, data recovery can fail. Choosing the same charset on both sides is a prerequisite for round-trip. For inputs containing invalid Unicode (such as malformed surrogates), separate validation/encoding rules are needed; do not assume every broken UTF-16 string round-trips cleanly.

### Characters with URL meaning must be data after encoding

~~~java
var special = "x=y&z+%#?";
var encoded = URLEncoder.encode(
        special, StandardCharsets.UTF_8);

System.out.println(encoded); // x%3Dy%26z%2B%25%23%3F
~~~

Every `=`, `&`, `+`, `%`, `#`, `?` here belongs to the actual value, so each was encoded. After joining into a query, only the `=` and `&` **added by the builder** serve as separators.

## 9. Complete Java 17+ program: encoding, joining, and decoding

This program constructs multiple key–value pairs, including:
- Repeated key `tag`.
- A key containing `%`.
- Values containing `&`, `=`, spaces, plus signs, `/`, and Vietnamese text.
- An empty string value.
- Checking `URI`'s raw query.
- Decoding each pair properly in order.
- Testing the decoder with plus signs and invalid escapes.

Save the file **`FormQueryPairsDemo.java`** as UTF-8:

~~~java
import java.net.URI;
import java.net.URLDecoder;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.StringJoiner;

public class FormQueryPairsDemo {

    record Param(String key, String value) {}

    static String encodePairs(List<Param> params) {
        Objects.requireNonNull(params, "params");
        var joiner = new StringJoiner("&");

        for (Param param : params) {
            Objects.requireNonNull(param, "param");
            String key = URLEncoder.encode(
                    Objects.requireNonNull(param.key(), "key"),
                    StandardCharsets.UTF_8);
            String value = URLEncoder.encode(
                    Objects.requireNonNull(param.value(), "value"),
                    StandardCharsets.UTF_8);

            joiner.add(key + "=" + value);
        }

        return joiner.toString();
    }

    static List<Param> decodePairs(String rawQuery) {
        Objects.requireNonNull(rawQuery, "rawQuery");
        if (rawQuery.isEmpty()) {
            return List.of();
        }

        var result = new ArrayList<Param>();

        for (String part : rawQuery.split("&", -1)) {
            int pos = part.indexOf('=');
            if (pos < 0) {
                throw new IllegalArgumentException(
                        "Missing '=' in query pair");
            }

            String key = URLDecoder.decode(
                    part.substring(0, pos),
                    StandardCharsets.UTF_8);
            String value = URLDecoder.decode(
                    part.substring(pos + 1),
                    StandardCharsets.UTF_8);
            result.add(new Param(key, value));
        }

        return List.copyOf(result);
    }

    public static void main(String[] args) {
        var params = List.of(
                new Param("q", "Hà Nội & Java+?"),
                new Param("tag", "a&b=c"),
                new Param("tag", "x y"),
                new Param("empty", ""),
                new Param("100%", "5/10")
        );

        String query = encodePairs(params);
        System.out.println("query=" + query);

        List<Param> restored = decodePairs(query);
        System.out.println("roundTrip=" + params.equals(restored));
        System.out.println("pairCount=" + restored.size());
        System.out.println("firstTag=" + restored.get(1).value());
        System.out.println("secondTag=" + restored.get(2).value());
        System.out.println("emptyValue="
                + restored.get(3).value().isEmpty());

        URI target = URI.create(
                "https://example.com/search?" + query);
        System.out.println("rawQueryMatch="
                + query.equals(target.getRawQuery()));

        System.out.println("space="
                + URLEncoder.encode("a b", StandardCharsets.UTF_8));
        System.out.println("literalPlus="
                + URLEncoder.encode("a+b", StandardCharsets.UTF_8));
        System.out.println("literalPercent="
                + URLEncoder.encode("100%", StandardCharsets.UTF_8));
        System.out.println("unicode="
                + URLEncoder.encode("Hà Nội", StandardCharsets.UTF_8));

        System.out.println("decodeSpace="
                + URLDecoder.decode("a+b", StandardCharsets.UTF_8));
        System.out.println("decodePlus="
                + URLDecoder.decode("a%2Bb", StandardCharsets.UTF_8));

        try {
            URLDecoder.decode("bad%ZZ", StandardCharsets.UTF_8);
        } catch (IllegalArgumentException expected) {
            System.out.println("malformedRejected=true");
        }

        try {
            encodePairs(List.of(new Param("x", null)));
        } catch (NullPointerException expected) {
            System.out.println("nullRejected=true");
        }

        System.out.println("noPairs=" + encodePairs(List.of()).isEmpty());
    }
}
~~~

Compile and run with JDK 17+:

~~~bash
javac -encoding UTF-8 --release 17 FormQueryPairsDemo.java
java FormQueryPairsDemo
~~~

**Exact stdout:**

~~~text
query=q=H%C3%A0+N%E1%BB%99i+%26+Java%2B%3F&tag=a%26b%3Dc&tag=x+y&empty=&100%25=5%2F10
roundTrip=true
pairCount=5
firstTag=a&b=c
secondTag=x y
emptyValue=true
rawQueryMatch=true
space=a+b
literalPlus=a%2Bb
literalPercent=100%25
unicode=H%C3%A0+N%E1%BB%99i
decodeSpace=a b
decodePlus=a+b
malformedRejected=true
nullRejected=true
noPairs=true
~~~

### Output analysis

1. `query=...` uses `&` solely to **separate five pairs**, and each pair has only one separating `=` sign. `&`, `=`, and `+` belonging to input values were percent-encoded individually.
2. Vietnamese `"Hà Nội"` is UTF-8 encoded. Form space becomes `+`, literal plus in `"Java+?"` becomes `%2B`, question mark becomes `%3F`.
3. Both `tag` pairs are preserved in order by `List<Param>`. The decoder does not overwrite the first value like a simple `Map<String,String>`.
4. `empty=` preserves the empty string value state. `decodePairs` requires each pair to have an equals sign, so it does not equate bare `empty` without an equals sign with `empty=`.
5. `roundTrip=true` verifies that after encoding, joining, splitting, and decoding, the record list matches the original data identically (via `record.equals`).
6. `target.getRawQuery()` keeps the raw query. The program does not use `getQuery()` to try parsing pairs, avoiding prematurely decoding `%26` into `&` and misreading separators.
7. `decodeSpace` proves a raw form plus sign is interpreted as a space; `decodePlus` proves `%2B` yields a literal plus sign.
8. The escape `%ZZ` lacks valid hex digits, so `URLDecoder` throws `IllegalArgumentException`.
9. `URLEncoder.encode` rejects a null value, which `encodePairs` checks explicitly via `Objects.requireNonNull`. It does not silently convert null into `"null"` or an empty value.
10. With an empty pair list, `StringJoiner` returns an empty string. When integrating into a URI, add `?` only when parameters actually exist and the protocol calls for it.

The program only constructs a local URI in memory and sends no HTTP requests. ASCII output in percent-encoded places is deterministic under the standard encoder; the program does not depend on time, network, or hash map iteration order.

## 10. Workflow for reading and writing queries in real applications

### 10.1. Request-building side

1. Store keys/values as raw data with clear types; do not mix partially encoded keys with unencoded values.
2. Validate data semantics: ID formats, value ranges, lengths, parameter count, and null policy.
3. Use `URLEncoder.encode(key, StandardCharsets.UTF_8)` and `URLEncoder.encode(value, StandardCharsets.UTF_8)` for each pair **per form encoding conventions**.
4. Join `=` between key/value, `&` between pairs, preserving order or repeated keys when business logic requires it.
5. Place the assembled string in the proper location: URI query or `application/x-www-form-urlencoded` body.
6. Use the same charset/format standard as the receiver. Avoid redundant encoding by frameworks or URI builders.

### 10.2. Request-receiving side

1. Identify the real input: raw query in the URI vs. form body; do not mix them together unless the API requires it.
2. For form-convention raw queries, split pairs on `&` **before** decoding.
3. For each pair, split key/value at the first `=`, applying policies for pairs missing an equals sign or empty pairs.
4. Call `URLDecoder.decode(key, UTF_8)` and `URLDecoder.decode(value, UTF_8)` **separately**.
5. Keep repeated keys using a list or multi-value map if needed, instead of silently keeping only the first/last value.
6. Validate **decoded values**: encoding does not make input safe for use in SQL, HTML, shell commands, file paths, or access checks.
7. Enforce limits on pair count, total length, and value sizes to prevent the parser from having to process oversized data.

**Important regarding frameworks:** an HTTP framework usually already parses the query/body and returns **decoded** values. Do not automatically call `URLDecoder` again on values returned by the framework; double decoding is a common cause of `%` or separator handling bugs.

## 11. Common errors and fixes

| Wrong approach | Harm | Right approach |
| --- | --- | --- |
| Concatenating `"q=" + rawValue` | `&`, `=`, `+`, `#` from value can be misinterpreted | `URLEncoder.encode(rawValue, UTF_8)` then concatenate |
| Encoding the whole `"q=...&tag=..."` | Structural separators become `%3D`/`%26` | Encode key and value separately, leave `&`/`=` between pairs |
| Encoding only value, not key | Keys with special characters can still break the query | Encode each key and each value |
| Using `URLEncoder.encode(String)` without charset | Deprecated overload, output depends on default charset | Use `(String, Charset)` overload with UTF-8 |
| Using `URLEncoder` for an entire URL/path | Scheme/path/query delimiters turn into data | Form-encode only form key/value components |
| Sending raw plus signs in values | `+` is interpreted by URLDecoder as a space | Encode `+` as `%2B` |
| Re-encoding an already encoded value | `%26` becomes `%2526`; decoding once fails to restore | Encode exactly once |
| Decoding the entire raw query before splitting | `%26` turns into `&` and splits into wrong pairs | Split raw query first, decode each component separately |
| Decoding twice after parsing | Alters `%` and delimiter meaning; can break validation | Decode only the single encoding layer |
| Using `Map<String,String>` for duplicate parameters | Drops older values on put/parse | Use `List<Pair>` or multi-value map |
| Taking `null` and defaulting to `""` | Mixes null, empty, and missing states | Set an explicit policy for each case |
| Appending `?` to a URL already having `?` or `#` | Breaks URI query/fragment boundaries | Use a properly contracted URI builder or process components |
| Believing URL encoding blocks all injections | Encoding only protects form syntax | Validate, use prepared statements, escape for output context |
| Putting secret tokens in queries | URLs easily appear in logs/history | Choose appropriate transport; keep secrets out of URLs |
| Not verifying the receiver's charset | Unicode gets decoded incorrectly | Agree on UTF-8/charset between both ends |

## 12. Checklist and self-check exercises

### Code review checklist

- [ ] Are each key and value encoded separately before joining `=` / `&`?
- [ ] Is the charset explicitly specified via `StandardCharsets.UTF_8` or per contract?
- [ ] Are input variables raw text, never encoded before?
- [ ] Are spaces, `+`, `&`, `=`, `%`, and Unicode handled properly?
- [ ] Are repeated keys preserved when needed? Are empty values distinguished from missing/null?
- [ ] Does the base URL already have a query/fragment? Is there a risk of double encoding by a URI builder?
- [ ] Does the receiver split raw query before decoding, and decode exactly once?
- [ ] Does the HTTP client/framework auto-form-encode or decode already?
- [ ] Are validation, size limits, and malformed escape handling present?
- [ ] Is sensitive data accidentally placed into queries or logs?
- [ ] Are there round-trip tests with Vietnamese text, separators, and repeated keys?

### Question 1

What does `URLEncoder.encode("a b", StandardCharsets.UTF_8)` return?

**Answer:** `a+b`. This is a **form encoding** rule: spaces become plus signs.

### Question 2

To store a literal plus sign in the value `"a+b"`, what must the encoded string contain?

**Answer:** `a%2Bb`. If written raw as `a+b`, `URLDecoder` will decode it into `a b`.

### Question 3

Should you call `URLEncoder.encode("a=1&b=2", UTF_8)` to build a query for two parameters?

**Answer:** No. It encodes both `=` and `&` as data, losing the two-pair structure. Encode `a`, `1`, `b`, `2` individually and then add explicit separators.

### Question 4

How are key `"x&y"` and value `"a=b"` joined?

**Answer:** `x%26y=a%3Db`. `&` inside the key and `=` inside the value both belong to literal data.

### Question 5

Why shouldn't you decode the entire raw query before `split("&")`?

**Answer:** Because `%26` inside a value will become `&`, which can be mistaken for a pair separator.

### Question 6

What does `URLEncoder.encode("100%", UTF_8)` return and how many times should it be decoded?

**Answer:** `100%25`; decode **exactly once** to get `"100%"`.

### Question 7

Why is `Map<String,String>` unsuitable for `tag=java&tag=form` if both must be kept?

**Answer:** A Map holds only one value per key; writing repeated keys can drop one value. Use a list of pairs or a multi-value map.

### Question 8

Can `URLEncoder` be used to encode an entire `https://example.com/a/b?q=x`?

**Answer:** No. It is a form encoder, not a whole-URL encoder. Structural `:`, `/`, `?`, `=` of the URL will be encoded improperly.

### Question 9

Should secrets/tokens be sent in a query after percent-encoding?

**Answer:** Not merely because they are encoded. Percent-encoding is reversible and **does not** protect confidentiality; consider appropriate transport and logging mechanisms.

### Question 10

When do you use `URLDecoder.decode(String, Charset)` instead of an HTTP framework's parser?

**Answer:** When processing **raw data** in `application/x-www-form-urlencoded` format and handling parsing directly. If the framework already decoded it, do not decode again.

## 13. Applicable official references

- [Oracle Java SE 17 — `URLEncoder`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/URLEncoder.html): `application/x-www-form-urlencoded` contract, space to `+`, `%HH` escapes, `encode(String, Charset)` overload since Java 10, and null handling.
- [Oracle Java SE 26 — `URLEncoder`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/URLEncoder.html): confirms the API remains supported, recommends specifying UTF-8, and distinguishes the deprecated no-charset overload.
- [Oracle Java SE 17 — `URLDecoder`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/URLDecoder.html): decoding plus signs, `%HH` sequences, handling invalid escapes; `decode(String, Charset)` overload available since Java 10.
- [Oracle Java SE 17 — `StandardCharsets`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/charset/StandardCharsets.html): UTF-8 constant always available.
- [Oracle Java SE 17 — `URI`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/URI.html): distinguishing scheme, path, query, fragment, and raw query.
- [Oracle Java SE 17 — `HttpRequest.BodyPublishers`](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html): `ofString(String, Charset)` used to convert a body string to bytes when sending HTTP.
- [RFC 3986 — URI Generic Syntax, sections 2 and 3](https://www.rfc-editor.org/rfc/rfc3986): percent-encoding rules, reserved characters, and separating queries from other URI components.
- [WHATWG HTML Standard — Form submission](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#url-encoded-form-data): `application/x-www-form-urlencoded` format in web form contexts.

**Key takeaway:** **Encode each key and each value with `URLEncoder.encode(..., StandardCharsets.UTF_8)` first; only then join `key=value` with `&` between pairs.** When reading a form-style raw query, do the reverse: **split pairs first, decode each component afterward**, and decode exactly once. This protects data boundaries containing `&`, `=`, `+`, `%`, and Unicode, though it does not replace validation or other security mechanisms.
