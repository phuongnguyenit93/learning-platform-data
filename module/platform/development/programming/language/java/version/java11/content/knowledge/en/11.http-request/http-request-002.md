# URIs, Paths, Queries, and Context-Aware Encoding When Building HTTP Requests (Java 11+)

## 1. Why Does the Same Character Require Different Encoding?

When constructing an HTTP request, programs often insert user data into an address: resource IDs into the **path**, search keywords into a **query parameter**, and sometimes Vietnamese characters, spaces, `/`, `+`, `&`, `=`, or `#`. If strings are concatenated directly without distinguishing context, data characters can be misinterpreted as **URI structural delimiters**, causing the request to hit the wrong route or send incorrect parameters.

Example intent to call a search API:

```text
Host:  api.example.com
Path:  /v1/search
Parameter name: q
Value of q:     C++ & Java
```

A string built by direct concatenation will not represent the intended value:

```java
// Illustrates incorrect concatenation: & is interpreted as a parameter delimiter
URI wrong = URI.create(
        "https://api.example.com/v1/search?q=C++ & Java");
// It also contains literal spaces, which are illegal in a URI, so URI.create throws an error.
```

With the **`application/x-www-form-urlencoded`** query convention, the value must be encoded separately:

```text
https://api.example.com/v1/search?q=C%2B%2B+%26+Java
```

Here, `%2B` represents a literal `+` **belonging to the data**, `%26` represents a literal `&` **belonging to the data**, while an unencoded `+` in a form query represents a **space**. The receiver interprets this correctly only when both sides agree on the form query convention; generic URI syntax does not require `+` to mean a space.

**Core principle:** Identify the **exact URI component** first, then encode **data belonging to that component** according to the API contract. There is no single "encode URL" function that works accurately for an entire URI, every path segment, and every query value.

## 2. Anatomy of an HTTP URI and the Role of Each Component

A hierarchical URI typically has the form:

```text
scheme://authority/path?query#fragment
```

Consider this example address:

```text
https://api.example.com:8443/v1/items/a%2Fb?q=C%2B%2B+%26+Java&page=2#details
|----|  |------------------| |-------------| |--------------------------| |-----|
scheme        authority            path                  query            fragment
```

| Component | In Example | Purpose |
| --- | --- | --- |
| `scheme` | `https` | Selects the access protocol |
| `authority` | `api.example.com:8443` | Identifies the host/port; syntactically authority may also contain user-info, though user-info should not be used as an HTTP authentication mechanism |
| `path` | `/v1/items/a%2Fb` | Points to the resource and route structure |
| `query` | `q=C%2B%2B+%26+Java&page=2` | Query data; `key=value&...` is a convention of many web applications, not a key-value pair structure parsed automatically by `java.net.URI` |
| `fragment` | `details` | Identifies a section/anchor in the client-side resource representation; not part of the HTTP/1.1 origin-form request-target sent to the server |

In standard HTTP/1.1, the request-target sent directly to the origin server looks like:

```http
GET /v1/items/a%2Fb?q=C%2B%2B+%26+Java&page=2 HTTP/1.1
Host: api.example.com:8443
```

This is an **illustration of an HTTP request line**; the address is not sent verbatim starting from `https://` in origin-form. Host/authority is handled according to HTTP rules, while `#details` is not sent as part of the request-target. Other request-target forms such as proxies and `CONNECT` have their own rules; this lesson focuses on standard HTTP requests.

In Java 11:

- `java.net.URI` represents and parses URIs at the syntactic level.
- `java.net.http.HttpRequest` takes a `URI` as the request target.
- `HttpClient` is the component that performs network I/O when `send`/`sendAsync` is called. Merely creating a `URI` or `HttpRequest` **does not send a request over the network**.

## 3. Path: Slashes Are Structural, Data Must Be Encoded Per Segment

A path typically consists of multiple **segments** separated by `/`:

```text
/v1/users/42/orders/2026
 |   |    |   |      |
   segments / hierarchy delimiters of the route
```

When a route expects `/v1/users/{id}`, the `id` value may come from a user. If `id = "team/42"` and it is concatenated directly:

```java
String id = "team/42";
String unsafePath = "/v1/users/" + id;
// Result: /v1/users/team/42
// The router may interpret this as two segments: "team" and "42".
```

If the protocol truly defines `id` as **a single segment**, encode the `/` character in the data as `%2F`:

```text
/v1/users/team%2F42
```

At the URI syntax level, `%2F` represents the byte of a slash **inside a segment**, distinct from a literal `/` used to separate segments.

However, some servers/proxies/routers reject or decode `%2F` before routing. Therefore, if the route contract forbids slashes in an ID, the safer approach is to **validate and reject IDs containing slashes**, rather than assuming every HTTP layer preserves segment boundaries after decoding. If the API must accept slashes in an ID, both sides must explicitly agree on routing and encoded-slash handling.

Characters that also have special structural meaning:

- `?` starts the query; when belonging to data inside a path segment, represent it as `%3F`.
- `#` starts the fragment; when belonging to data, represent it as `%23`.
- `%` introduces percent-encoding; to represent a literal percent sign in data, use `%25`.
- Spaces in a URI path are percent-encoded as `%20`; **do not use `+` from form rules**.
- Unicode characters like `á` are represented as **UTF-8 bytes** and then percent-encoded: `á` is `C3 A1` → `%C3%A1`.

Paths are **not** handled properly by `URLEncoder.encode(path, UTF_8)` because that method uses HTML form rules and turns structural slashes into `%2F`, turns spaces into `+`, and destroys the path structure the caller intended to build.

### Always Distinguish One Segment from the Entire Path

Correct:

```text
"/v1/users/"   + encodePathSegment(userId)
  structure         data of exactly one segment
```

Likely wrong:

```text
encodePathSegment("/v1/users/" + userId)
    also encodes the structural / characters into %2F
```

If an application receives an **entire path from an untrusted source**, encoding individual segments is not sufficient for access control. Allowed routes and how the server interprets the path must be controlled.

## 4. Query: Separating Structural `&` and `=` from Parameter Data

On many web APIs, queries use the form:

```text
?name=encodedValue&name2=encodedValue2
```

In this format:

- `?` begins the entire query.
- `&` separates parameter pairs according to application convention.
- The first `=` in each pair separates the name and value; equal signs **within values** must be encoded.
- Names/values may repeat, be empty, appear multiple times, or have a meaningful order depending on the API.

Suppose three parameters:

| Name | Logical Value | UTF-8 Form-Encoded Value |
| --- | --- | --- |
| `q` | `C++ & Java` | `C%2B%2B+%26+Java` |
| `page` | `2` | `2` |
| `filter` | `a=b&c` | `a%3Db%26c` |

Complete query:

```text
q=C%2B%2B+%26+Java&page=2&filter=a%3Db%26c
```

Join with `&` and `=` **after encoding each name/value**, rather than percent-encoding the whole `key=value&...` string as a single block; if you do that, the `&` delimiters separating pairs also get encoded as data and the receiver may see only one parameter.

### What Exactly Is `URLEncoder`?

In Java 11, `java.net.URLEncoder` is an encoder for the **`application/x-www-form-urlencoded`** format. Use the overload that explicitly specifies the charset:

```java
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;

String encoded = URLEncoder.encode(
        "C++ & Java", StandardCharsets.UTF_8);

System.out.println(encoded);
// C%2B%2B+%26+Java
```

Use `StandardCharsets.UTF_8` so the result does not depend on the machine's default charset. This overload is available in JDK 11.

Key rules:

| Data Value | Result of `URLEncoder.encode(value, UTF_8)` | Meaning |
| --- | --- | --- |
| `a b` | `a+b` | Space becomes `+` in form encoding |
| `a+b` | `a%2Bb` | Literal plus sign must be encoded so it is not read as a space |
| `a&b` | `a%26b` | `&` no longer separates parameters |
| `a=b` | `a%3Db` | `=` no longer splits key/value |
| `báo cáo` | `b%C3%A1o+c%C3%A1o` | Unicode is encoded as UTF-8 bytes |
| `a/b` | `a%2Fb` | Slash is part of a value's data |

**Important:** Queries in RFC 3986 allow literal `+`; only systems applying form conventions treat `+` as a space. For APIs requiring standard RFC 3986 percent-encoding that **do not** use form conventions, use an appropriate encoder that produces `%20` for spaces and preserves the receiver's rules. Do not assume `URLEncoder` applies to every service's query.

## 5. Percent-Encoding: Encode UTF-8 Bytes, Not Java Characters in Decimal

Under RFC 3986, a byte requiring escaping is represented by `%` followed by two hex digits. The set of *unreserved* characters that may remain as-is consists of:

```text
A-Z a-z 0-9 - . _ ~
```

Reserved characters such as `: / ? # [ ] @ ! $ & ' ( ) * + , ; =` can act as delimiters or data depending on position. A reserved character is percent-encoded when it belongs to data and could be misinterpreted as a delimiter of the corresponding component.

Unicode example:

```text
Logical value: "cà"
UTF-8:          63 C3 A0
URI octets:     c%C3%A0
```

Do not encode `à` as `%E0` based on its code point or a single byte from another encoding; in UTF-8, `à` consists of two bytes `C3 A0`. URI encoding is only accurate if both client and server agree on the charset and parsing contract.

**Encode once** at the data-to-URI boundary. If data is already an encoded string and is passed to an API that performs additional escaping, `%` becomes `%25`, leading to double-encoding bugs.

## 6. `java.net.URI`: When to Use Constructors vs. `URI.create`?

Java `URI` offers two useful creation approaches:

### 6.1. From an Already Assembled and Properly Escaped URI String

```java
URI uri = URI.create(
        "https://api.example.com/v1/search?q=C%2B%2B+%26+Java");
```

`URI.create` parses a string that **is already a URI**; it does not know `q` is a parameter whose value needs escaping, and it does not convert literal spaces into `%20`. Therefore:

```java
// Wrong: URI.create is not an encoder for illegal characters
// URI.create("https://api.example.com/search?q=coffee shop");
// -> IllegalArgumentException due to literal space in URI
```

Use `URI.create` when you already have a **context-appropriately encoded raw path/query**, or a complete controlled URI.

### 6.2. From Unencoded Components

```java
import java.net.URI;

URI uri = new URI(
        "https",                       // scheme
        null,                          // userInfo
        "api.example.com",             // host
        -1,                            // default port
        "/v1/search/b\u00E1o c\u00E1o", // structurally defined path
        "q=coffee shop",               // unencoded query
        null                           // fragment
);

System.out.println(uri.toASCIIString());
// https://api.example.com/v1/search/b%C3%A1o%20c%C3%A1o?q=coffee%20shop
```

The multi-argument constructors of `URI` quote illegal characters in **each component**; they also quote `%`. Therefore, the path/query passed to the constructor should be **unencoded component strings**. The constructor takes the **entire path** and the **entire query**, not a list of path segments or query parameter pairs. It does not automatically encode `/` characters already in the path as data, nor does it distinguish whether `&` in the query is data within a value or a delimiter.

Common double-encoding mistake:

```java
String encoded = URLEncoder.encode(
        "A+B & C", StandardCharsets.UTF_8);
// encoded = "A%2BB+%26+C"

// Wrong when passing already-encoded value to multi-argument URI constructor:
URI wrong = new URI(
        "https", "api.example.com", "/search",
        "q=" + encoded, null);

// wrong.toASCIIString():
// https://api.example.com/search?q=A%252BB+%2526+C

// Right when raw query has already been built:
URI right = URI.create(
        "https://api.example.com/search?q=" + encoded);

// right.toASCIIString():
// https://api.example.com/search?q=A%2BB+%26+C
```

This is **illustrative code inside a method that may throw `URISyntaxException`**, not a standalone Java file. The difference `%2B` → `%252B` occurs because the multi-argument constructor escapes `%` a second time. There is no universal rule "encode every component first and then pass them to `new URI(...)`" that works for all overloads.

### 6.3. Understanding `toString()` and `toASCIIString()`

`URI.toString()` may retain certain non-ASCII Unicode characters that Java permits inside a URI object. `toASCIIString()` returns an ASCII string with remaining Unicode characters escaped/encoded. To inspect a URI in logs when checking byte representation, `toASCIIString()` is usually easier to verify; however, avoid logging tokens, passwords, or sensitive data in queries.

## 7. How Do `getRawPath`/`getPath` and `getRawQuery`/`getQuery` Differ?

`java.net.URI` provides two sets of accessors:

| Method | Returns | When to Use |
| --- | --- | --- |
| `getRawPath()` | Path preserving `%HH` escapes | Inspect segment structure **before percent-decoding**; preserves `%2F` |
| `getPath()` | Path after percent-decoding (UTF-8) | Display/read logical values; do not blindly split segments after decoding |
| `getRawQuery()` | Query retaining `%HH` escapes | Split pairs on **raw** delimiters if the API uses `&`/`=` conventions |
| `getQuery()` | Query with `%HH` percent-decoded | Read percent-decoded content; not equivalent to a complete form-query parser |

Example:

```java
URI uri = URI.create(
        "https://example.com/r/a%2Fb?q=a%26b#section");

System.out.println(uri.getRawPath());  // /r/a%2Fb
System.out.println(uri.getPath());     // /r/a/b
System.out.println(uri.getRawQuery()); // q=a%26b
System.out.println(uri.getQuery());    // q=a&b
System.out.println(uri.getFragment()); // section
```

If you split `uri.getPath()` by `/`, `a%2Fb` after decoding becomes `a/b` and may be treated as two segments. Similarly, splitting `uri.getQuery()` by `&` will mistakenly split the value `a%26b`, which contains `&` **as data**.

**Correct order for a known form query:**

1. Get `getRawQuery()`.
2. Split pairs on literal `&` still intact in the raw query.
3. Within each pair, find the first `=` according to the API contract.
4. Only then call `URLDecoder.decode(key, UTF_8)` and `URLDecoder.decode(value, UTF_8)` on **each component**.

`URLDecoder` is a decoder for form encoding: besides `%HH`, it also converts `+` into a space. Consequently, `URI.getQuery()` is **not** equivalent to `URLDecoder.decode(uri.getRawQuery(), UTF_8)`: `getQuery()` does not apply the plus-as-space convention. Do not blindly use `URLDecoder` on paths, entire URIs, or queries that do not follow form conventions.

For queries with duplicate parameter names, parameters without `=`, empty values, or delimiters other than `&`, the parser must follow the **API contract**; the demo below uses a simple convention with three known `key=value` pairs.

## 8. Complete Java 11+ Program: Building an `HttpRequest` with Context-Aware Path and Query

This example uses Java 11's `java.net.URI`, `URLEncoder`, `URLDecoder`, and `java.net.http.HttpRequest`. To clearly illustrate the difference between path and query, it writes an encoder **for a single path segment**, keeping unreserved ASCII bytes and percent-encoding other bytes in UTF-8.

Save the file as **`UriPathQueryDemo.java`**:

```java
import java.net.URI;
import java.net.URLEncoder;
import java.net.URLDecoder;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;

public final class UriPathQueryDemo {
    private static final char[] HEX =
            "0123456789ABCDEF".toCharArray();

    // Use for ONE path segment, not for an entire URI.
    static String encodeSegment(String text) {
        if (text.equals(".") || text.equals("..")) {
            throw new IllegalArgumentException("Dot segment");
        }

        StringBuilder output = new StringBuilder();
        for (byte value : text.getBytes(StandardCharsets.UTF_8)) {
            int b = value & 0xFF;

            boolean unreserved =
                    (b >= 'a' && b <= 'z')
                    || (b >= 'A' && b <= 'Z')
                    || (b >= '0' && b <= '9')
                    || b == '-' || b == '.'
                    || b == '_' || b == '~';

            if (unreserved) {
                output.append((char) b);
            } else {
                output.append('%')
                        .append(HEX[b >>> 4])
                        .append(HEX[b & 15]);
            }
        }
        return output.toString();
    }

    static String formValue(String value) {
        return URLEncoder.encode(value, StandardCharsets.UTF_8);
    }

    public static void main(String[] args) throws Exception {
        // Host and route controlled by the application.
        String rawPath =
                "/v1/files/" + encodeSegment("reports/2026 #1");

        // Encode only names/values; place delimiters between pairs manually.
        String rawQuery =
                "q=" + formValue("C++ & Java")
                + "&page=" + formValue("2")
                + "&filter=" + formValue("a=b&c");

        // URI.create accepts an appropriately percent-encoded string.
        URI uri = URI.create(
                "https://api.example.com" + rawPath + "?" + rawQuery);

        // Build request; no network request is sent yet.
        HttpRequest request = HttpRequest.newBuilder(uri)
                .GET()
                .build();

        System.out.println("uri=" + request.uri().toASCIIString());
        System.out.println("rawPath=" + request.uri().getRawPath());
        System.out.println("path=" + request.uri().getPath());
        System.out.println("rawQuery=" + request.uri().getRawQuery());
        System.out.println("query=" + request.uri().getQuery());

        // Demo query is defined as key=value&key=value.
        for (String pair : uri.getRawQuery().split("&", -1)) {
            int equals = pair.indexOf('=');
            String key =
                    equals < 0 ? pair : pair.substring(0, equals);
            String val =
                    equals < 0 ? "" : pair.substring(equals + 1);

            System.out.println("pair=" +
                    URLDecoder.decode(key, StandardCharsets.UTF_8)
                    + " -> " +
                    URLDecoder.decode(val, StandardCharsets.UTF_8));
        }

        // Multi-argument constructor receives unencoded components.
        URI fromComponents = new URI(
                "https", null, "api.example.com", -1,
                "/v1/search/b\u00E1o c\u00E1o",
                "q=coffee shop", null);
        System.out.println("components=" +
                fromComponents.toASCIIString());

        System.out.println("formSpace=" + formValue("a b"));
        System.out.println("formPlus=" + formValue("a+b"));
        System.out.println("segmentSpace=" + encodeSegment("a b"));
        System.out.println("unicodeSegment=" +
                encodeSegment("b\u00E1o c\u00E1o"));

        System.out.println("resolve=" +
                URI.create("https://api.example.com/v1/users/")
                        .resolve("42"));
        System.out.println("normalized=" +
                URI.create("https://api.example.com/a/../b")
                        .normalize());
    }
}
```

Compile and run on JDK 11 or later:

```bash
javac --release 11 UriPathQueryDemo.java
java UriPathQueryDemo
```

Exact stdout of the program:

```text
uri=https://api.example.com/v1/files/reports%2F2026%20%231?q=C%2B%2B+%26+Java&page=2&filter=a%3Db%26c
rawPath=/v1/files/reports%2F2026%20%231
path=/v1/files/reports/2026 #1
rawQuery=q=C%2B%2B+%26+Java&page=2&filter=a%3Db%26c
query=q=C+++&+Java&page=2&filter=a=b&c
pair=q -> C++ & Java
pair=page -> 2
pair=filter -> a=b&c
components=https://api.example.com/v1/search/b%C3%A1o%20c%C3%A1o?q=coffee%20shop
formSpace=a+b
formPlus=a%2Bb
segmentSpace=a%20b
unicodeSegment=b%C3%A1o%20c%C3%A1o
resolve=https://api.example.com/v1/users/42
normalized=https://api.example.com/b
```

### Why Does the Output Have These Details?

- `reports%2F2026%20%231` is **one path segment** on the raw URI, because the data slash, spaces, and `#` have been escaped. The server/router must agree on how to handle encoded slashes; otherwise, use an ID format that does not contain slashes.
- `getPath()` decodes to `/v1/files/reports/2026 #1`. This is the **decoded** view, which no longer preserves enough information to tell which slashes were originally percent-encoded.
- `getRawQuery()` preserves `%26` and `%3D`, so splitting pairs on unencoded `&` is accurate for the chosen convention.
- `getQuery()` has percent-decoded to `q=C+++&+Java&page=2&filter=a=b&c`. This string **cannot be split by `&` to recover the right value pairs**, because `&` originally belonging to the data of `q` and `filter` has been decoded.
- The three `pair=...` lines prove that splitting on the raw query and then running `URLDecoder` on each key/value restores values containing `+`, `&`, and `=`.
- `formSpace=a+b` differs from `segmentSpace=a%20b`: the same logical space has different rules for form queries vs. path segments.
- `components=...` demonstrates that the multi-argument constructor can quote unencoded path/query parts.
- `resolve` and `normalized` illustrate API support for resolving relative URIs and removing dot segments during normalization—**not** an access-control mechanism.

The program only calls `HttpRequest.newBuilder(...).GET().build()`, so it runs **without Internet access** and does not depend on an existing API server.

## 9. Path Traversal, `URI.resolve`, and Special Dot Segments

In hierarchical URIs, segments equal to `.` or `..` can be processed to drop the current segment or move up to the parent level during resolution/normalization:

```java
URI base = URI.create(
        "https://api.example.com/v1/users/");

System.out.println(base.resolve("42"));
// https://api.example.com/v1/users/42

System.out.println(
        URI.create("https://api.example.com/a/../b").normalize());
// https://api.example.com/b
```

Additional notes:

- `URI.resolve` is not a "safe string concatenation" API for arbitrary input. If the argument is an absolute URI such as `https://other.example/path`, it can **replace the entire scheme/host** of the base. Do not treat untrusted user data as a URI reference and call `resolve` without verifying the result.
- A base path with a trailing slash behaves differently from one without: `https://example.com/a/b/` resolves `c` to `/a/b/c`, whereas `https://example.com/a/b` resolves `c` to `/a/c`.
- Dot-segments `.` and `..` have special meaning. The example encoder rejects inputs equal to either value when used as a segment.
- Different server/proxy layers may normalize or decode percent-encoding in different orders. Therefore, **encoding does not replace route checks, allowlists, identification, and authorization**.
- `URI.normalize()` only normalizes the path syntax it sees; it does not automatically resolve every encoded traversal variant or canonicalization mismatch between client and server.

For APIs taking externally supplied path IDs, define a contract: allowed character set, whether IDs may contain slashes/dot segments, whether percent-encoded slashes are permitted, and at which step the server/router parses them.

## 10. HTTP Request: Path and Query Differ from Body and Header

Java 11 provides the HTTP client in the `java.net.http` module. For a GET request, for example:

```java
HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://api.example.com/v1/search?q=Java"))
        .GET()
        .build();
```

`request.uri()` holds the target URI; `HttpClient.send(...)` or `sendAsync(...)` performs the actual HTTP exchange. You can build a POST request **without putting body data into the query**:

```java
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;

String body = "name=" +
        URLEncoder.encode("C++ & Java", StandardCharsets.UTF_8);

HttpRequest post = HttpRequest.newBuilder(
        URI.create("https://api.example.com/v1/forms"))
        .header("Content-Type",
                "application/x-www-form-urlencoded; charset=UTF-8")
        .POST(HttpRequest.BodyPublishers.ofString(
                body, StandardCharsets.UTF_8))
        .build();
```

This is an **in-method code snippet** illustrating an HTTP form body contract. The body uses form-encoding rules, which is distinct from constructing a URI path. Many JSON APIs use `Content-Type: application/json` and a schema-compliant JSON payload; do not use `URLEncoder` to process an entire JSON body or HTTP headers.

Avoid placing secrets, tokens, or sensitive information in the query if the protocol provides a better option, because URLs frequently appear in logs, access history, or observability systems. Authentication headers should follow the respective API and security mechanism; do not manually embed secrets in the URI's user-info.

## 11. Handling Hosts and User-Provided URIs

`URI.create(...)` only checks URI syntax; creating the object does not validate whether the host is trustworthy, does not check DNS, and does not authorize sending a network request. When an application lets users enter a URL to fetch a resource:

1. Allow only the required schemes, such as `https`, and hosts/ports on an allowlist.
2. Check `uri.isAbsolute()`, `uri.getHost()`, and cases where authority is not a standard host form; `parseServerAuthority()` can be used to require a valid server authority.
3. Do not assume `URI.normalize()`, `getPath()`, or percent-decoding makes a URL safe to connect to. For systems exposed to SSRF risk, DNS resolution, redirects, and connection targets must be controlled according to the application's network policy.
4. If internationalized hostnames (IDN) require special handling, use the appropriate host normalization utility, such as `java.net.IDN` per DNS requirements; **do not** apply `URLEncoder` to the host.
5. Fragments are not server parameters: `https://example.com/x#tab` and `https://example.com/x#other` share the same standard HTTP request-target `/x`; if the server needs a parameter, place it in the path/query/body per the API contract.

In the main demo code, scheme and host are application-controlled literals; only `fileId` data and query values are allowed to affect specific components.

## 12. Common Errors and How to Fix Them

| Symptom | Cause | How to Fix |
| --- | --- | --- |
| `URI.create` throws `IllegalArgumentException` on spaces | Passing an unescaped string into the URI parser | Encode the right component or use a `URI` constructor taking unencoded components |
| `/users/a+b` does not represent a space | `URLEncoder` produces `+` per form encoding, while `+` in a URI path is a literal plus | Use a path-segment encoder that emits `%20` for spaces |
| `q=a+b` is decoded by the server as `a b` | The server is applying form decoding | Encode literal plus signs in data as `%2B` |
| A single value `a&b` gets split into two query parameters | Concatenated an unencoded query value | Call `URLEncoder.encode(value, UTF_8)` before joining with `&` |
| Value `a=b` is parsed incorrectly | `=` in the data is treated as a delimiter | Encode `=` in values as `%3D` |
| `%2B` turns into `%252B` | Already percent-encoded data was passed to a constructor that escapes again | Encode **once**, clearly choosing either an encoded or decoded pipeline |
| `getPath()` reveals an extra `/` | `%2F` was percent-decoded | Use `getRawPath()` to preserve encoded-slash info before segmenting |
| `getQuery().split("&")` corrupts values | Percent-decoded before splitting the raw query | Split `getRawQuery()` first, then decode each key/value |
| Query breaks on Unicode characters | Inconsistent UTF-8 usage or character-based instead of byte-based encoding | Use `StandardCharsets.UTF_8` and percent-encode the octets |
| Resolving a relative URI produces an unexpected path | Trailing `/` presence/absence on base changes resolution | Check the base URI and use a fixed-structure path builder |
| `resolve` unexpectedly changes the host | Input was actually an absolute URI | Validate/restrict scheme and host before and after resolution |
| `#fragment` never reaches the server | Fragments are not included in a standard HTTP request-target | Put data needed by the server in query/path/body |
| API returns 404 when using `%2F` in an ID | Router/proxy has special rules for encoded slashes | Follow the server contract, reject slashes in IDs, or redesign the route |

## 13. Checklist When Designing a URI for a New Endpoint

- Determine the application-controlled scheme, host, port, and fixed route upfront.
- Clearly separate **API-defined delimiters** from **input data**.
- For dynamic path segments, percent-encode UTF-8 bytes according to URI path rules; validate dot segments/slashes as required by the backend.
- For query parameters using the form convention, call `URLEncoder.encode` on **each name and value** using UTF-8, then join with `=` and `&`.
- Do not form-encode an entire URI or an entire path. Do not re-encode already encoded data when using multi-argument constructors.
- When parsing a form query from a URI, split `getRawQuery()` before calling `URLDecoder.decode` on each part.
- Inspect `getRawPath()`/`getRawQuery()` and `toASCIIString()` in tests to catch misplaced reserved characters.
- Test with spaces, `+`, `&`, `=`, `#`, `/`, `%`, Unicode characters, and empty/repeated values per contract.
- If a URL can be supplied externally, validate origin/redirects and access policies before sending the request.
- Ensure the server/backend agrees on decoding and routing behavior, especially encoded slashes, plus-as-space, and path normalization.

## 14. Self-Check Questions with Answers

**1.** To send the query value `"A+B"` under `application/x-www-form-urlencoded`, which form should be used?

**Answer:** `A%2BB`. If you send `A+B`, the form decoder will interpret `+` as a space and produce `"A B"`.

**2.** In a path, should a space be `+` or `%20`?

**Answer:** `%20`. The `+` sign does not generally mean a space in a URI path.

**3.** Does `URI.create("https://example.com/a b")` automatically encode the space?

**Answer:** No. Because there is an illegal character in the literal URI string, the method throws `IllegalArgumentException`. Use a `URI` constructor for unencoded components or encode the path segment properly.

**4.** Why does `getRawPath()` return `/r/a%2Fb` while `getPath()` returns `/r/a/b`?

**Answer:** `getPath()` percent-decodes `%2F` into `/`. If you need to identify raw segment boundaries, do not split from the decoded path.

**5.** Can you use `uri.getQuery().split("&")` to parse arbitrary query pairs?

**Answer:** No. `getQuery()` has already decoded `%26` to `&`, which can cause a delimiter inside a **value** to be mistaken for a pair separator. Split on the raw query per the contract first, then decode each part.

**6.** When you already have `String encoded = URLEncoder.encode("a+b", UTF_8)`, should you pass `encoded` as the `query` parameter to `new URI(scheme, host, path, query, fragment)`?

**Answer:** Not in that flow, because the constructor escapes `%` a second time (`%2B` becomes `%252B`). Either pass an **unencoded** query to the constructor, or assemble the encoded raw query and parse with `URI.create`.

**7.** For the path segment data `"báo cáo"`, why does the result contain `%C3%A1`?

**Answer:** `á` is encoded into two UTF-8 bytes `C3 A1`. Each byte is represented as one `%HH`, not a single escape of the code point number.

**8.** Does `URI.resolve("https://evil.example/p")` on a trusted base keep the old host?

**Answer:** No. The argument URI is absolute and therefore can replace the base. Control the source of URI references and validate the resulting scheme/host.

**9.** Is `#fragment` sent as part of an HTTP/1.1 origin-form request-target?

**Answer:** No. Origin-form sends path and query; the fragment belongs to the client-side URI reference.

**10.** If a server rejects `%2F` in a path ID, should you try adding layers of encoding like `%252F` to bypass the parser?

**Answer:** No. That leads to double encoding and divergent interpretations across proxy/server layers. Change the route/ID contract or use a design that places the data in a location the server clearly supports.

## 15. Official References Still Applicable

- [Java SE 11 — `java.net.URI`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/net/URI.html): URI structure, constructors, `getRawPath`/`getPath`, `getRawQuery`/`getQuery`, `toASCIIString`, `resolve`, and `normalize`.
- [Java SE 11 — `java.net.URLEncoder`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/net/URLEncoder.html): `application/x-www-form-urlencoded` rules, encoding spaces as `+`, and `Charset` overloads.
- [Java SE 11 — `java.net.URLDecoder`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/net/URLDecoder.html): form decoding, including `+` to space.
- [Java SE 11 — `HttpRequest.Builder`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html): creating HTTP requests from `URI`, choosing methods, and request bodies.
- [RFC 3986 — Uniform Resource Identifier: Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986.html): definition of URI components, path segments, percent-encoding, reserved/unreserved characters, and relative URI resolution.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): `request-target` syntax, origin-form, and how HTTP uses paths and queries.

**Key takeaway:** URI syntax clearly marks what is **structure** and what is **data**. Keep the application-determined structural delimiters `/`, `?`, `&`, `=`; percent-encode data according to **the exact path segment or query value**, using the agreed charset and contract, and only then construct the `URI`/`HttpRequest`.