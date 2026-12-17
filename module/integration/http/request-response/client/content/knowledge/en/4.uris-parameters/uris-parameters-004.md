# Unicode, Spaces, and Special Characters in Paths

## 1. Why Characters in URLs Can Break HTTP Calls

An HTTP client can call the right API yet still receive `404 Not Found`, access the wrong resource, or fail with `400 Bad Request` simply because path names were handled improperly. Names like `Báo cáo tháng 12.pdf`, `cà phê`, `a/b`, or `100% hoàn thành` are completely normal user data, yet **characters inside data** can carry **syntactic meaning** when placed in a URI.

For example, an application wants to fetch a document whose exact name is `hồ sơ/2026 #1?.pdf` via the API:

```text
GET https://files.example.com/v1/files/{filename}
```

If the name is concatenated straight into the path:

```text
https://files.example.com/v1/files/hồ sơ/2026 #1?.pdf
```

This URI contains unencoded spaces, a `/` interpreted as separating multiple path segments, `#` starting a fragment, and `?` which can start a query if it appears before a fragment. The client may reject the URI or send the server a request for a different resource than intended.

In the **URIs and Parameters** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` module, we learn how to **place Unicode, spaces, and special characters into HTTP paths properly**. This is foundational for designing reliable clients with JDK `HttpClient`, Spring `RestClient`, or `WebClient`; timeouts, retries, and connection management cannot fix a URI built wrong from the start.

After this lesson, you will be able to:

- Distinguish URL/URI, path, path segment, query, fragment, and the boundary between data and delimiters.
- Explain why Unicode characters are encoded via UTF-8 into `%HH` percent-encoded sequences.
- Properly encode spaces as `%20` and avoid confusing form-encoding `+` with path encoding.
- Handle `/`, `?`, `#`, `%`, `+`, `;`, Vietnamese diacritics, and emojis inside path segments.
- Build safe requests in Java/Spring while avoiding double encoding, Unicode normalization mismatches, and path interpretation discrepancies across proxies/servers.
- Build a URI test matrix covering error-prone edge cases at the client–server boundary.

## 2. URI Anatomy and the Meaning of Each Character

Consider the URI:

```text
https://api.example.com:443/v1/files/bao-cao.pdf?download=true#preview
\_____/\_____________/\_/ \_________________/ \____________/ \_____/
 scheme      host      port       path             query       fragment
```

| Component | Function | Example |
| --- | --- | --- |
| **Scheme** | Specifies how to access the resource | `https` |
| **Authority** | Typically contains host and port; may contain userinfo in URI syntax | `api.example.com:443` |
| **Path** | Locates the resource hierarchically | `/v1/files/bao-cao.pdf` |
| **Path segment** | A single section delimited by `/` inside the path | `v1`, `files`, `bao-cao.pdf` |
| **Query** | Parameter data after `?` | `download=true` |
| **Fragment** | Client-side reference to a sub-part after `#` | `preview` |

**Fragments are not sent as part of an HTTP request target.** For the URI above, HTTP/1.1 typically sends a request target consisting of path and query, such as `/v1/files/bao-cao.pdf?download=true`; HTTP/2 represents the corresponding information in the `:path` pseudo-header. The `#preview` section is not data the server receives to look up a filename.

Two `/` characters appearing in the same URL can play completely different roles:

- `/v1/files/abc`: the `/` characters are **segment-delimiters**.
- A filename containing `a/b`: the `/` is **data inside a single name**, which must be encoded as `%2F` if the API genuinely accepts this name as a single path segment.

Do not mix **path** and **query**. A search value containing spaces can go in a query parameter; a resource name acting as a route identifier belongs in the path. They follow different encoding and interpretation rules.

## 3. How Do Percent-Encoding and UTF-8 Work?

URIs under RFC 3986 syntax use ASCII characters. When placing Unicode into an HTTP path, standard practice is to **convert the Unicode string into a sequence of UTF-8 bytes, then represent bytes requiring escaping as `%HH`**, where `HH` is two hexadecimal digits.

Example for the character `à`:

1. Character `à` corresponds to Unicode code point `U+00E0`.
2. UTF-8 represents it with two bytes `C3 A0`.
3. Encoded in a URI as `%C3%A0`.

Similarly:

| Raw data | Relevant UTF-8 bytes | Representation when used as an encoded path segment |
| --- | --- | --- |
| `a` | `61` | `a` |
| Space | `20` | `%20` |
| `à` | `C3 A0` | `%C3%A0` |
| `đ` | `C4 91` | `%C4%91` |
| `📦` | `F0 9F 93 A6` | `%F0%9F%93%A6` |
| `cà phê` | Multiple UTF-8 bytes | `c%C3%A0%20ph%C3%AA` |

**Do not use `%uXXXX` or assume one Unicode code point always maps to one byte.** UTF-8 uses one to four bytes per code point. Emojis easily expose bugs when code converts strings per Java `char` unit without handling surrogate pairs.

### 3.1. Unreserved and Reserved Characters

Under RFC 3986, the **unreserved** group consists of:

```text
A-Z  a-z  0-9  -  .  _  ~
```

These characters may appear directly in a URI. **Reserved** character groups can carry syntactic meaning:

```text
Gen-delims:  : / ? # [ ] @
Sub-delims:  ! $ & ' ( ) * + , ; =
```

A reserved character does not always need percent-encoding in **every URI component**. What matters is **context**:

- A `/` separating segments must stay as is.
- A `/` inside *data of a single segment* must be encoded as `%2F`.
- A `?` starting a query must stay as is.
- A `?` inside a document name must be encoded as `%3F`.
- A `#` inside path data must be encoded as `%23`; left raw, it starts a fragment.

Percent-encoding usually uses uppercase hex letters for readability (`%2F`), though `%2f` expresses the same byte. This byte equivalence does not guarantee every proxy/router layer handles paths identically.

## 4. Space `%20` Differs from Plus `+`

**In a path, spaces must be percent-encoded as `%20`.** The `application/x-www-form-urlencoded` syntax for forms uses its own convention in which `+` represents a space. That convention **is not a general rule for path segments**.

For instance, an input like `bài viết` (or any name with spaces) must have spaces represented as `%20` when encoding the path. With simpler strings:

| Input | Encoded path segment | Meaning |
| --- | --- | --- |
| `hello world` | `hello%20world` | Actual space |
| `hello+world` | `hello%2Bworld` | Plus sign is data, explicitly encoded |
| `hello/world` | `hello%2Fworld` | Slash belongs to name, does not split route |
| `hello?world` | `hello%3Fworld` | Question mark belongs to name, does not open query |
| `hello#world` | `hello%23world` | Hash belongs to name, does not open fragment |
| `100%` | `100%25` | Percent sign is data |
| `%2F` | `%252F` | Input consisting of three literal characters `%`, `2`, `F` |

In Java, `URLEncoder.encode("hello world", UTF_8)` returns `hello+world` because `URLEncoder` performs **HTML form encoding**. Therefore **do not use `URLEncoder` as a general-purpose path segment encoder**. One backend may keep `+` literal in the path, while another layer may interpret it per form rules; this ambiguity makes client and server inconsistent.

For **queries**, likewise avoid arbitrary raw string concatenation. Many frameworks decode queries using form conventions and treat `+` as space; use your library's query-parameter builder and align on the contract with the server.

## 5. Encoding Data According to Component Boundaries

Scenario: an API takes a document name along route `/v1/files/{filename}`, and the actual name is `nhóm A/bản #1?.pdf`.

The right solution is:

1. Identify the **fixed route** part: `/v1/files/`.
2. Identify the **data** part: a single `filename` value, even if it contains `/` or `?`.
3. Percent-encode **only the single path segment value** in UTF-8.
4. Combine the fixed route with the once-encoded value, or let a reliable URI template builder expand the variable.
5. Use the resulting URI for the HTTP request; do not re-encode the entire URL as a data string.

Example valid partial URI:

```text
/v1/files/nh%C3%B3m%20A%2Fb%E1%BA%A3n%20%231%3F.pdf
```

When **the server decodes once in UTF-8** and the routing application preserves the single-segment structure, the recovered value is `nhóm A/bản #1?.pdf`. However, some proxies or servers **disallow encoded slashes `%2F` or decode them before routing**, causing structural mismatches. Therefore, test the specific route and gateway policy; if names containing slashes must be supported across heterogeneous layers, consider an alternative identifier or design the API so the full name is not placed in one path segment.

### 5.1. Do Not Encode the Entire URL at Once

Suppose you take `https://api.example.com/v1/files/a/b` and encode all reserved characters: the `:` and `/` belonging to URL syntax will also be escaped. The result is no longer the intended absolute URI. Use a **component-aware URI builder**, or keep the base URI/fixed path intact and encode only the inserted data.

### 5.2. Do Not Encode Twice

If the raw value is `a/b`, the first encoding produces `a%2Fb`. If you then pass `a%2Fb` into a builder that treats it as a **raw value**, `%` gets encoded again into `%25`, producing `a%252Fb`. After one decode, the server receives literal `a%2Fb`, not `a/b`.

Conversely, if **the raw value is genuinely the three-character string `%2F`**, the right encoded form is `%252F`. Hence you must clearly define **whether the adapter's input is raw data or already percent-encoded data**; you cannot decide by inspecting a string for `%` and guessing.

## 6. JDK `HttpClient` Example: Encoding a Path Segment

JDK `java.net.URI` manages URI syntax, but you should not use `URLEncoder` to insert a filename directly into a path. The example below implements a small helper that **UTF-8 encodes a single path segment**, leaving ASCII unreserved bytes untouched and percent-encoding all remaining bytes.

```java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Objects;

public final class FileRequestFactory {
    private static final char[] HEX = "0123456789ABCDEF".toCharArray();
    private static final String BASE_URL =
            "https://files.example.com/v1/files/";

    // Input is a segment that has NOT been percent-encoded yet.
    public static String encodePathSegment(String raw) {
        Objects.requireNonNull(raw, "raw");
        if (raw.equals(".") || raw.equals("..")) {
            throw new IllegalArgumentException("Invalid dot segment");
        }

        byte[] bytes = raw.getBytes(StandardCharsets.UTF_8);
        StringBuilder result = new StringBuilder(bytes.length * 3);

        for (byte b : bytes) {
            int value = b & 0xFF;
            if (isUnreserved(value)) {
                result.append((char) value);
            } else {
                result.append('%');
                result.append(HEX[value >>> 4]);
                result.append(HEX[value & 0x0F]);
            }
        }
        return result.toString();
    }

    private static boolean isUnreserved(int b) {
        return (b >= 'A' && b <= 'Z')
                || (b >= 'a' && b <= 'z')
                || (b >= '0' && b <= '9')
                || b == '-' || b == '.' || b == '_' || b == '~';
    }

    public static HttpRequest getFileRequest(String filename) {
        String segment = encodePathSegment(filename);
        URI uri = URI.create(BASE_URL + segment);

        return HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/octet-stream")
                .GET()
                .build();
    }

    public static void main(String[] args) {
        HttpRequest request =
                getFileRequest("nhóm A/bản #1?.pdf");
        System.out.println(request.uri().toASCIIString());
        // https://files.example.com/v1/files/
        // nh%C3%B3m%20A%2Fb%E1%BA%A3n%20%231%3F.pdf
        // (The two comment lines above form one continuous URI.)
    }
}
```

The class above only **builds the request**; the domain `files.example.com` is an illustrative address. In actual integration, create and reuse an `HttpClient`, configure connect timeouts, authentication, send the request, and handle status/body. Path encoding does not replace network error handling or retry control.

Implementation notes:

- The function encodes from **UTF-8 bytes**, not per `char`; thus emojis and valid non-BMP characters are encoded properly.
- `%` is always escaped in raw input; do not pass “already encoded” data into this function.
- The example rejects the two dot-segments `.` and `..` to avoid normalization as directory traversal; real applications also need rules for valid names, max lengths, invalid Unicode, and path policies per the target API.
- `BASE_URL` is a trusted configured value. **Never** take the full host/scheme from a filename or uncontrolled input parameter.
- If multiple segments are needed, encode **each segment value individually** and keep `/` route separators in their exact positions.

In practice, framework URI builders are usually more convenient than a custom encoder. The helper shown here demonstrates the mechanics and sets testing expectations rather than recommending building all URI handling by hand for production.

## 7. Spring `RestClient` and `WebClient`: URI Template Expansion

### 7.1. Passing URI Variables as Raw Data

In modern Spring, the standard approach is to pass **unencoded values** into a URI template and let the URI builder/factory perform encoding. Spring `RestClient` example:

```java
import org.springframework.web.client.RestClient;

RestClient client = RestClient.builder()
        .baseUrl("https://files.example.com")
        .build();

String filename = "nhóm A/bản #1?.pdf"; // raw data

byte[] bytes = client.get()
        .uri("/v1/files/{filename}", filename)
        .retrieve()
        .body(byte[].class);
```

And with Spring `WebClient`:

```java
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

WebClient client = WebClient.create("https://files.example.com");

String filename = "nhóm A/bản #1?.pdf"; // raw data

Mono<byte[]> result = client.get()
        .uri("/v1/files/{filename}", filename)
        .retrieve()
        .bodyToMono(byte[].class);
```

Both examples only illustrate building the URI and receiving data. **Spring `RestClient` and `WebClient` use the application's `UriBuilderFactory`/URI encoding mode configuration**, and not all versions or configurations behave identically. With `DefaultUriBuilderFactory` in the commonly used `TEMPLATE_AND_VALUES` mode, template variables are strictly encoded as data, including `/` inside values. If you switch modes, mark a URI as already encoded, or pass a pre-encoded `%2F` string, results can differ.

**Recommendation:** write tests verifying the actual URI contains `%20`, `%2F`, `%23`, and `%3F` per the API contract, especially when the application customizes `UriBuilderFactory`.

### 7.2. Choosing `pathSegment` or `path`?

URI builders typically distinguish:

- **`path(...)`:** appends a path portion that may contain actual `/` separators.
- **`pathSegment(...)`:** appends individual path segments, appropriate when a value is an identifier or resource name.

For example, if a route consists of three segments `v1`, `files`, and a single `filename`, `/` *inside `filename`* must be preserved as data. Do not allow the filename to be treated as **a raw path portion** that can create extra directory levels on its own.

With Spring, you can use a template variable in the path:

```java
client.get()
        .uri(builder -> builder
                .path("/v1/files/{filename}")
                .build(filename))
        .retrieve()
        .body(byte[].class);
```

This example likewise passes `filename` in raw form so variable expansion handles it. If the API does not support names containing slashes even when escaped, revisit the contract: use a safe ID in the path and store the user-facing name as data, or move search criteria to the query.

## 8. Do Query Parameters Follow the Same Rules as Paths?

No. Although both use percent-encoding, **queries** have their own delimiters and interpretation conventions. For example:

```text
GET /v1/files/search?name=nh%C3%B3m%20A%2Fb%E1%BA%A3n%20%231%3F.pdf
```

Here the document name is the **value of query parameter `name`**, not in the path. If you manually concatenate `?name=` + raw data, characters such as `&`, `=`, or `#` can split or truncate the query.

With Spring:

```java
String filename = "nhóm A/bản #1?.pdf";

String json = client.get()
        .uri(builder -> builder
                .path("/v1/files/search")
                .queryParam("name", "{filename}")
                .build(filename))
        .retrieve()
        .body(String.class);
```

**Special note on the plus sign:** in generic queries, `+` can be a literal plus sign, whereas many form decoders interpret it as a space. For parameters containing literal plus signs, encode them as `%2B` via explicit URI variable encoding and test against the actual server.

| Context | Input example | Design approach |
| --- | --- | --- |
| Single path segment | `a/b` | Encode `/` as `%2F` in the segment value if the route supports it |
| Single query value | `a&b=c` | Use a query-parameter builder; prevent `&` and `=` from splitting the value |
| Form body `application/x-www-form-urlencoded` | `a b` | Use a form encoder; `+` may represent a space per form convention |
| Complete URL | `https://api.example.com/v1/files/{id}` | Keep URI syntax intact; encode only component values |

## 9. Unicode Normalization: “Looking the Same” Is Not Always the Same Bytes

One displayed character can exist as multiple Unicode code point sequences. For example, **é** can be represented as:

- Precomposed form **U+00E9**, UTF-8 encoded as `%C3%A9`.
- Decomposed form **`e` + U+0301** (combining acute accent), UTF-8 encoded as `e%CC%81`.

Two strings can render identically yet have **different percent-encodings**, resulting in different URLs, different cache keys, different request signatures, or the server treating them as two distinct identifiers. For Vietnamese, tone marks and combining diacritics make this issue especially notable.

When an API contract mandates **Unicode NFC**, you can normalize *raw data values* before encoding:

```java
import java.text.Normalizer;

String normalized =
        Normalizer.normalize(filename, Normalizer.Form.NFC);
String encoded = FileRequestFactory.encodePathSegment(normalized);
```

**Do not normalize arbitrarily** if the API treats exact original bytes or code point sequences as the identifier (e.g., Unicode-form-sensitive filenames, object storage keys, URL signing, or integrity-checking systems). Client and server must agree on **when normalization happens—before or after validation/signing**—and how identifiers are compared.

## 10. Boundaries Between Client, Proxy, and Server

A syntactically properly encoded URI **does not guarantee** every intermediary system interprets it identically.

### 10.1. Encoded Slashes, Backslashes, and Route Matching

Some reverse proxies, servlet containers, or routers block `%2F`, decode it to `/` prematurely, or have different settings for encoded backslashes `%5C`. A resource name like `a/b` may turn into two segments, be rejected, or reach a different endpoint. Never work around this by double-encoding `%252F` to “bypass” the router; align the contract and configuration across authorized layers, then test end-to-end.

### 10.2. Dot-Segments and Path Traversal

The two segments `.` and `..` carry path normalization semantics. When resource names or parameters can influence actual file paths, the risk of escaping the intended directory rises, especially if layers **decode and normalize in different orders**.

Safety principles:

1. Define permitted path segment values based on business requirements.
2. Encode them exactly **once** at the URI-building boundary.
3. Have the server validate and map identifiers to resources using its own rules; never turn unvalidated URL data into filesystem paths.
4. Test variants including `..`, `%2E%2E`, `%252E%252E`, slashes/backslashes, and gateway behavior.

Changing hex case or encoding more deeply does not replace server-side access control.

### 10.3. Invalid Percent Sequences and Double Decoding

Strings like `%` or `%GG` are not valid percent-escapes. How clients and servers reject or preserve them depends on the API, but adapters should make clear that **input is a raw string** and let the builder encode `%` into `%25`. Do not mix some pre-encoded segments with some raw segments without an explicit rule.

If a gateway decodes `%252F` into `%2F`, and the backend decodes it again into `/`, the path meaning has changed. That is why full-path testing and avoiding **double decoding** configurations are essential.

### 10.4. URI Length and Compatibility

Long Unicode names can expand into many UTF-8 bytes, and each escaped byte produces three ASCII characters. Proxies, gateways, and servers may limit request-target or per-segment length. HTTP does not specify one universal “maximum URL length for all systems” that applications can blindly rely on; set reasonable business limits and test infrastructure constraints.

For large structured payloads, do not cram them into paths or queries simply because the client can encode them: use request bodies and appropriate API methods per the contract.

## 11. Combining Correct URIs with HTTP Client Reliability

| Concern | Relationship to Unicode paths and special characters |
| --- | --- |
| **HTTP method** | The path specifies the resource; GET/PUT/DELETE have different effects, so a wrong URI can read, modify, or delete the wrong resource |
| **Authentication and signing** | Request signing or canonical URLs require matching encoding, Unicode normalization, and query order with the server |
| **Timeouts and retries** | Retrying a malformed URI will not fix the error; distinguish URI/config errors from transient network errors |
| **HTTP status** | `400` may relate to an invalid URI; `404` may be due to routing/encoded slashes; do not guess from status alone while neglecting sanitized request-target logs |
| **Connection pooling** | Does not replace URI handling; a well-pooled client still calls the wrong path if escaping is wrong |
| **Observability** | Log route templates like `/v1/files/{filename}`; avoid using full filenames/URIs as metric labels due to sensitivity and high cardinality |
| **Testing** | Test request targets/encoded paths against a mock HTTP server, and run end-to-end tests through real proxies/gateways |

Especially with `PUT` or `DELETE`, input data containing `/` or `..` can cause the application to operate on **a resource other than the intended identifier**. Validate identifiers and permissions on the server; the client is responsible for expressing the URI accurately.

## 12. Essential Test Matrix

Suppose an adapter takes **a single raw filename value**, puts it into route `/v1/files/{filename}`, and UTF-8 encodes each path segment. Technical expectations:

| Raw filename | Expected encoded segment | What to verify |
| --- | --- | --- |
| `report.pdf` | `report.pdf` | Unreserved ASCII kept as is |
| `hello world` | `hello%20world` | Do not use `+` for spaces in paths |
| `cà phê` | `c%C3%A0%20ph%C3%AA` | Accurate UTF-8 for Vietnamese diacritics |
| `đ` | `%C4%91` | No lost diacritics or wrong encoding |
| `📦` | `%F0%9F%93%A6` | Emoji encoded in UTF-8 |
| `a/b` | `a%2Fb` | Does not spawn a new segment on the client |
| `a?b` | `a%3Fb` | Does not start a query |
| `a#b` | `a%23b` | Does not start a fragment |
| `a+b` | `a%2Bb` | Literal plus sign stays data |
| `100%` | `100%25` | Percent sign is escaped |
| `%2F` | `%252F` | Distinguishes raw data from already-encoded values |
| `a;b` | `a%3Bb` | Not interpreted as path-parameter syntax if infrastructure uses that convention |
| `..` | Rejected per example policy | Does not directly create a dot segment |

Beyond unit tests on the encoder/builder, verify against an **HTTP test server**:

- **Actual request target** received has the exact encoded path; the server recovers the exact filename after one decode.
- **Through gateway/proxy:** whether encoded slash `%2F`, percent `%25`, backslash `%5C`, and Unicode are rejected or rerouted.
- **Encoding mode misconfiguration:** whether the builder double-encodes `%` or leaves `/` raw inside variables.
- **Unicode normalization:** whether NFC and NFD strings are treated as identical or distinct per contract.
- **Length limits and security:** very long names, dot segments, double decoding, path traversal, and access control checks.
- **Observability and errors:** 400/404 statuses mapped properly, logs do not leak sensitive filenames or auth headers, metrics do not use filename values as labels.

Separate URI testing from retry testing: when a request fails due to invalid path encoding, **do not retry** under transient network error policies. For write APIs, add idempotency tests if timeouts can occur after the request has been sent.

## 13. Analyzing a Real-World Bug

A document management system has the API `GET /v1/files/{filename}`. A user uploads a file named `dự án A/đợt #2+.pdf`. A developer initially wrote:

```java
String url = "https://files.example.com/v1/files/" + filename;
HttpRequest request = HttpRequest.newBuilder(
        java.net.URI.create(url)).GET().build();
```

This can fail immediately when creating the URI because of spaces. Even without spaces, `/`, `#`, and `?` can alter request structure. Instead of stripping Vietnamese diacritics or manually replacing individual characters:

1. Keep the **raw filename value** per contract.
2. Convert the name into **a single encoded path segment** via an appropriate URI builder or tested encoding function.
3. Send the request to the resulting URI.
4. Confirm the server/gateway actually supports names containing encoded slashes; if not, update the API contract (for example, using an ID in the path).
5. Check cache keys, request signatures, and logs/tracing if intermediaries exist.

One critical rule: **never “fix” a URI-caused 404 by increasing timeouts or adding retries**. That only generates more bad requests and masks the root cause.

## 14. Summary

When using Unicode, spaces, and special characters in HTTP paths, **the boundary between URI syntax and user data determines how encoding works**. URIs use delimiters such as `/`, `?`, and `#`; values placed inside a path segment must be converted to UTF-8 bytes and bytes with special meaning must be percent-encoded. Spaces in paths are represented by `%20`; the `+` of form encoding is not a general equivalent.

With JDK `HttpClient`, build `URI`s from properly handled components or use a reliable segment encoder. With Spring `RestClient` and `WebClient`, prefer URI templates/builders and pass **raw values** under a tested encoding mode. At the same time, standardize Unicode normalization, control encoded slashes, avoid double encoding, and verify how gateways/servers decode. A reliable HTTP client not only sends syntactically valid requests, but also **targets the exact resource intended by the business logic**.
