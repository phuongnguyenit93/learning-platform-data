# Building URIs and Context-Aware Path and Query Encoding

## 1. A single `/` or `&` can change a request's meaning

A Java client calls:

~~~http
GET /api/v1/files/{fileId}?q={searchTerm}&tag={tag} HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
~~~

Data: `fileId="ACME/2026"`, `searchTerm="C++ & Hà Nội"`, `tag="c#java"`. Concatenating `baseUrl + "/files/" + fileId + "?q=" + searchTerm` turns the slash into a **path separator**, the ampersand into a **query separator**, and `#` into a **fragment**; spaces and Unicode also remain unencoded. This can target the wrong resource, apply the wrong filter, break signatures, or even cross security boundaries.

In the **Java Clients** chapter of the **INTEGRATION_API_REST** module, this lesson teaches how to distinguish **path segments/query values**, UTF-8 percent-encoding, and how to use Java `URI`, Spring `UriComponentsBuilder`, and `RestClient`/`WebClient`, connecting to resources/URIs, HTTP, caching, idempotency, OpenAPI, authorization, and testing.

**Expected outcomes:** construct structurally sound URIs, encode data exactly once, protect base hosts/credentials, and test `/+&#=%` characters and Unicode.

> **Rule:** Build the **URI structure first**, pass user data into **template variables**, and strict-encode by context. Never concatenate an already-encoded string from one component into another.

## 2. URI structure and percent-encoding

Per **RFC 3986**:

~~~text
https://api.example.test:8443/api/files/123?q=java&tag=rest#section
|___|   |________________| |____________| |____________| |_____|
scheme       authority          path          query      fragment
~~~

**Path** has segments separated by `/`; **query** conventionally uses `name=value` separated by `&`; **fragment** after `#` is not sent to the HTTP origin. Scheme/authority determine the **call target** and must not be user-controlled when a client is designed for a fixed service.

**Unreserved:** `A-Z a-z 0-9 - . _ ~`. **Reserved:** `:/?#[]@!$&'()*+,;=`. Reserved characters can act as **syntax** or **data** depending on position. Percent-encoding uses `%HH` per byte, with **UTF-8** for Unicode:

~~~text
"Hà"       → H%C3%A0
"A/B"      → A%2FB (if a single path segment)
"C++"      → C%2B%2B (query value)
"a&b"      → a%26b
"c#java"   → c%23java
"100%"     → 100%25
~~~

Do not apply a "encode every `/` across the whole URI" rule: **structural slashes must remain**, while a slash **inside an ID** must be represented as data.

## 3. Path segments, encoded slashes, and traversal

~~~text
/api/files/ACME/2026       # Two path segments: ACME and 2026
/api/files/ACME%2F2026     # One segment containing data "ACME/2026"
~~~

With the template `/api/files/{fileId}`, `fileId` is an **opaque value**, not an arbitrary path string. Encoding a slash as `%2F` is right on the URI builder side, **but servers/proxies/Servlet containers/Spring Security firewalls may block or decode encoded slashes**, so never assume this works end-to-end. Better yet: use **UUID, ULID, or unpadded base64url** IDs, or revise contracts whose business IDs contain slashes.

Dot segments `.`, `..`, encoded dots `%2e`, slashes `%2f`, backslashes (U+005C), and double decoding can be interpreted differently by gateways vs. backends. **Encoding does not replace validation, canonicalization, or authorization**; servers accessing a filesystem must block path traversal after decoding and verify the real path.

## 4. Query values, the `+` sign, and `URLEncoder`

To pass `q="C++ & Hà Nội"`:

~~~http
GET /api/search?q=C%2B%2B%20%26%20H%C3%A0%20N%E1%BB%99i HTTP/1.1
Host: api.example.test
~~~

`?` starts the query and `#` starts the fragment; many frameworks use `&` and `=` to split query parameters. **The plus sign `+` is not synonymous with a space in URIs generally**, but in **HTML forms** and many query parsers, `+` is interpreted as a space. Therefore a literal plus in a query value should become **`%2B`**.

~~~java
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
String s = URLEncoder.encode("C++ & Hà Nội", StandardCharsets.UTF_8);
// "C%2B%2B+%26+H%C3%A0+N%E1%BB%99i"
~~~

`URLEncoder` is designed for **`application/x-www-form-urlencoded`**, where space becomes **`+`**; it has no concept of path segment boundaries. Comparison:

| Raw value | Strict URI variable | HTML form |
|---|---|---|
| `a b` | `a%20b` | `a+b` |
| `a+b` | `a%2Bb` | `a%2Bb` |
| `a/b` in segment | `a%2Fb` | `a%2Fb` but lacks routing context |
| `a&b` | `a%26b` | `a%26b` |

Query parameters can repeat: `?tag=java&tag=spring`; `?q=` (**present with empty value**) differs from **omitting `q`**. `?filter=a%3Db%26c` carries a single value `a=b&c`. The contract determines ordering, duplicate names, and when fields are optional. `URI.getQuery()` percent-decodes without applying `URLDecoder` form semantics to `+`.

## 5. Spring `UriComponentsBuilder`: context-aware variable encoding

A safe pattern for URIs with a fixed base is to **place placeholders**, then call **`encode()` on the builder before `buildAndExpand`**:

~~~java
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import org.springframework.web.util.UriComponentsBuilder;

String base = "https://api.example.test";
String fileId = "ACME/2026";
String searchTerm = "C++ & Hà Nội";

URI uri = UriComponentsBuilder.fromUriString(base)
    .pathSegment("api", "v1", "files", "{fileId}")
    .queryParam("q", "{query}")
    .queryParam("tag", "{tag1}", "{tag2}")
    .encode(StandardCharsets.UTF_8)
    .buildAndExpand(Map.of(
        "fileId", fileId,
        "query", searchTerm,
        "tag1", "a+b",
        "tag2", "c#java"))
    .toUri();

System.out.println(uri.toASCIIString());
~~~

Expected output:

~~~text
https://api.example.test/api/v1/files/ACME%2F2026?q=C%2B%2B%20%26%20H%C3%A0%20N%E1%BB%99i&tag=a%2Bb&tag=c%23java
~~~

`pathSegment` expresses **segment boundaries**; `queryParam` expresses **names and values**; placeholders `{...}` indicate where **data requires strict-encoding**. Calling `encode(StandardCharsets.UTF_8)` before `buildAndExpand` ensures URI variables containing reserved characters (`/`, `+`, `&`, `#`, etc.) are encoded as data rather than retaining syntactic meaning.

### Why does the order of `encode()` matter?

Do not assume these two expressions are equivalent:

~~~java
// Recommended when variable values may contain reserved characters:
builder.encode().buildAndExpand(values).toUri();

// Caution: encoding after expansion may treat reserved chars differently
// once variables have become part of URI components:
builder.buildAndExpand(values).encode().toUri();
~~~

In Spring's URI builder, `UriComponentsBuilder.encode()` encodes the template first and **strict-encodes URI variables during expansion**; by contrast, `UriComponents.encode()` on already-expanded components follows separate rules and **may preserve certain reserved characters**. The second form can easily allow `/` inside a value to be treated syntactically if used in the wrong context.

**Avoid mixing raw and pre-encoded input.** If a client passes `fileId = "ACME%2F2026"` into a **raw** variable, `%` gets encoded again into `%25`: the URI becomes `ACME%252F2026`. That is **double encoding** when the original intent was to pass ID `ACME/2026`. Define a clear boundary: the application passes **decoded/raw values**, and the builder encodes **once**.

## 6. `path()`, `pathSegment()`, and `URI.resolve()`

`path("/api/v1/orders/{id}")` describes a **path template with intentional separators**; `pathSegment("api","v1","orders","{id}")` specifies each segment explicitly. Never pass `"api/v1/orders"` as **a single segment** or interpolate a raw ID containing slashes into `path(...)` as URI structure.

`java.net.URI.resolve` follows relative-reference resolution, **not general path joining**:

~~~java
import java.net.URI;
URI a = URI.create("https://api.example.test/api/v1");
URI b = URI.create("https://api.example.test/api/v1/");
a.resolve("orders");  // https://api.example.test/api/orders
b.resolve("orders");  // https://api.example.test/api/v1/orders
b.resolve("/orders"); // https://api.example.test/orders
~~~

A base without a trailing `/` treats the final segment as a filename to replace; a reference starting with `/` replaces the entire path. Never `resolve(userInput)` arbitrarily: an absolute URI input can change the host, and `../` can alter the path.

## 7. Java `URI`: raw/decoded accessors and constructors

~~~java
import java.net.URI;
URI u = URI.create(
    "https://api.example.test/files/ACME%2F2026?q=C%2B%2B");
u.getRawPath();   // "/files/ACME%2F2026"
u.getPath();      // "/files/ACME/2026" (percent-decoded)
u.getRawQuery();  // "q=C%2B%2B"
u.getQuery();     // "q=C++"
u.getFragment();  // null
~~~

**`getPath()` does not preserve segment boundaries after percent-decoding.** When signing HMAC over the request-target, use the raw representation and contract-defined canonicalization. `URI.create("https://api.example.test/search?q=a b")` throws `IllegalArgumentException`: it does not fix spaces. Multi-component constructors may encode components, **but cannot tell whether a slash in a path is data or a separator**:

~~~java
new URI("https", "api.example.test",
    "/files/ACME/2026", "q=a+b", null);
// The slash in the ID remains a path separator.
~~~

If you already have a trusted, properly encoded `URI`, pass it directly to the HTTP client. With `UriComponentsBuilder.fromUri(existing)`, use `build(true)` only when components are **already encoded**; never mix raw variables and encoded text across boundaries.

## 8. Configuring Spring `DefaultUriBuilderFactory` for HTTP clients

`RestClient` and `WebClient` use `UriBuilderFactory` to construct URIs from templates. When encoding rules matter, configure it explicitly:

~~~java
import java.net.URI;
import java.util.Map;
import org.springframework.web.util.DefaultUriBuilderFactory;

DefaultUriBuilderFactory factory =
    new DefaultUriBuilderFactory("https://api.example.test");
factory.setEncodingMode(
    DefaultUriBuilderFactory.EncodingMode.TEMPLATE_AND_VALUES);

URI uri = factory.uriString("/api/v1/files/{fileId}")
    .queryParam("q", "{query}")
    .build(Map.of("fileId", "ACME/2026",
                  "query", "C++ & Hà Nội"));
~~~

`TEMPLATE_AND_VALUES` encodes the template and **strict-encodes variable values**, aligning with the principle that "data must not become syntax". Other modes like `VALUES_ONLY`, `URI_COMPONENT`, and `NONE` behave differently; do not change modes arbitrarily in multi-client systems, as the URI for the same input can change.

**Version note:** Spring Framework/Spring Boot defaults have changed in certain releases; for critical code, **configure the mode explicitly and back it with tests** rather than relying on defaults or examples from another version.

### `RestClient` (synchronous)

~~~java
import java.net.URI;
import java.util.Map;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;
import org.springframework.web.util.DefaultUriBuilderFactory;

record FileView(String id, String name) {}

DefaultUriBuilderFactory factory =
    new DefaultUriBuilderFactory("https://api.example.test");
factory.setEncodingMode(
    DefaultUriBuilderFactory.EncodingMode.TEMPLATE_AND_VALUES);

RestClient client = RestClient.builder()
    .uriBuilderFactory(factory)
    .build();

FileView body = client.get()
    .uri(builder -> builder
        .pathSegment("api", "v1", "files", "{id}")
        .queryParam("q", "{q}")
        .build(Map.of("id", "ACME/2026",
                      "q", "C++ & Hà Nội")))
    .accept(MediaType.APPLICATION_JSON)
    .retrieve()
    .body(FileView.class);
~~~

`RestClient` is available in **Spring Framework 6.1+** and commonly used with Spring Boot 3.2+ (depending on version/dependencies). `retrieve()` handles HTTP errors; production code needs timeouts, authentication, a retry budget, and Problem Details mapping per contract. The example makes no network calls in this lesson and does not assume the server accepts `%2F` in the path.

### `WebClient` (reactive)

~~~java
import reactor.core.publisher.Mono;
import org.springframework.web.reactive.function.client.WebClient;

WebClient webClient = WebClient.builder()
    .uriBuilderFactory(factory)
    .build();

Mono<FileView> result = webClient.get()
    .uri(builder -> builder
        .path("/api/v1/files/{id}")
        .queryParam("q", "{q}")
        .build(Map.of("id", "ACME/2026",
                      "q", "C++ & Hà Nội")))
    .retrieve()
    .bodyToMono(FileView.class);
~~~

`WebClient` does not automatically "make URLs safer" just because it is reactive; the URI factory still governs encoding. When using `path(...)` with template variables, test the URI output just like `pathSegment(...)`. Avoid calling `.block()` on the event loop in reactive apps; do not rely on URI construction to govern concurrency, retries, or authorization.

## 9. Java 11+ `HttpClient`: transport does not alter URI semantics

~~~java
import java.net.URI;
import java.net.http.*;
import java.time.Duration;

HttpClient transport = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(2))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();

URI uri = URI.create("https://api.example.test/api/v1/files/123");
// In practice, replace the sample URI with a URI built/validated as in section 5.
HttpRequest request = HttpRequest.newBuilder(uri)
    .timeout(Duration.ofSeconds(5))
    .header("Accept", "application/json")
    .GET().build();
HttpResponse<String> response = transport.send(
    request, HttpResponse.BodyHandlers.ofString());
~~~

The transport sends the URI created by the application and **does not rewrite segment/query semantics**. Timeouts, TLS, auth, redirects, and status/error mapping are independent policies. `Redirect.NEVER` helps prevent accidentally forwarding credentials or changing method/host on untrusted redirects.

## 10. Double encoding, double decoding, and normalization

| Input value passed to strict encoder | Segment result | Explanation |
|---|---|---|
| Raw `"ACME/2026"` | `ACME%2F2026` | Slash is data |
| Already-encoded `"ACME%2F2026"` | `ACME%252F2026` | **Wrong** if intent was `ACME/2026` |
| Raw literal `"ACME%2F2026"` | `ACME%252F2026` | **Right** if the real ID contains `%` |

**Double decoding is dangerous:** `%252F` decodes first to `%2F`, and on the second decode to `/`. If a gateway authorizes on the first decode while a backend routes on the second, they may identify **different resources**.

Never patch this with `String.replace(" ", "%20")`, never apply `URLDecoder` form semantics to a URI path, and never treat `URI.normalize()` as a permission/SSRF check. When signing HMAC, agree on raw URI canonicalization and decode count. **Encode only once at a structurally defined boundary.**

## 11. Security when building URIs in a Java client

**Correct encoding does not mean a URI is safe.** Separate two types of input:

1. **Service base URI:** supplied by trusted configuration, e.g., `https://api.partner.example.test`.
2. **URI variables/query values:** application or user data, permitted only in designated slots.

Never let a client submit a full `url` and pass it straight to `RestClient.get().uri(url)` in a service meant to call a single backend. That creates an **SSRF risk**: internal hosts, cloud metadata endpoints, DNS rebinding, or open redirects can divert the request to an unintended target.

### Defensive measures

- **Scheme/host allowlist:** HTTPS, permitted host/port; reject userinfo, fragments, and unexpected schemes; never take `Host` from an incoming client request as the outbound target.
- **Network egress policy:** control access to private/link-local/metadata IPs at the network/proxy layer; a hostname allowlist alone does not defeat DNS rebinding.
- **Redirect policy:** disable redirects or manually inspect scheme/host per hop; never forward bearer tokens/API keys to another authority.
- **Path ID whitelist:** UUID/ULID/base64url, length, allowed characters; never mix raw file paths into URI templates.
- **Query policy:** cap parameter count, lengths, sort/filter fields, and page sizes; prevent oversized payloads causing 414 or bloated logs.
- **Credentials/PII:** avoid placing tokens, passwords, email addresses, or sensitive data in queries whenever possible; URLs appear in logs, browser history, analytics, and cache keys.
- **Observability:** log route templates and error categories; if real URIs must be logged, **redact** sensitive parts and restrict access.
- **TLS/timeouts:** verify certificates, set connection/read deadlines, manage auth; percent-encoding does not solve these.

Example host check as a **secondary defense** after building, not a replacement for egress policy:

~~~java
import java.net.URI;

static URI requireTrustedApi(URI uri) {
    if (!"https".equalsIgnoreCase(uri.getScheme())
            || !"api.example.test".equalsIgnoreCase(uri.getHost())
            || uri.getPort() != -1
            || uri.getRawUserInfo() != null
            || uri.getRawFragment() != null) {
        throw new IllegalArgumentException("Untrusted API target");
    }
    return uri;
}
~~~

In this example, `getPort() == -1` accepts only **no explicit port specified**; if the application needs HTTPS on port 443 or another port, document and allowlist it explicitly. Avoid checks like "host contains `example.test`" because `api.example.test.evil.test` bypasses naive substring checks.

## 12. HTTP semantics, caching, pagination, and idempotency

URI encoding directly affects resources/URIs and REST contracts:

| Topic | Consequence of malformed URIs |
|---|---|
| **GET collection** | `?status=PAID&sort=...` can split/misparse, returning unfiltered data |
| **Pagination** | Cursors containing `+`, `/`, `=` decode differently; next page breaks or token invalidates |
| **Caching/ETag** | Cache keys vary by URI; inconsistent encoding/canonicalization causes misses or cache poisoning if layers interpret the same URI differently |
| **HMAC/request signing** | Both sides sign different raw request-target bytes (`%20` vs `+`, `%2F` vs `/`), breaking signatures |
| **POST/idempotency** | Wrong URI/tenant/resource can direct side effects to another object; URI encoding does not guarantee idempotency |
| **OpenAPI contract** | Client sends array queries differently from `style/explode` or path variable splits segments |

### Cursors and repeated query parameters

If `after` is an **opaque cursor**, build it as:

~~~java
URI next = UriComponentsBuilder
    .fromUriString("https://api.example.test")
    .path("/api/orders")
    .queryParam("limit", "{limit}")
    .queryParam("after", "{cursor}")
    .encode(StandardCharsets.UTF_8)
    .buildAndExpand(Map.of(
        "limit", 20,
        "cursor", "eyJ2IjoxLC4rLz0="))
    .toUri();
~~~

Cursor `eyJ2IjoxLC4rLz0=` contains characters that can affect query parsing; strict encoding represents the data safely. **Never call `URLDecoder.decode(cursor)` twice.** The server must still verify signature/scope/expiry and resource permissions; base64url only makes the token URI-friendly, not secure.

A **query array** can be represented as:

~~~text
?tag=java&tag=spring
~~~

In OpenAPI 3.1, `style: form` and `explode: true` for array query parameters typically serialize as repeated pairs with the same name. If the API chooses `?tag=java,spring`, contract serialization differs. **Both sides must match reality**, never guess from parameter names.

### Limiting long URLs

There is no uniform URI length limit across all HTTP gateways, browsers, and servers. Very long requests can hit **414 URI Too Long**, or be rejected earlier by a proxy. For large, complex queries, consider **POSTing a search/job resource** per contract (when meaningful and without abusing GET bodies) or simplifying filters instead of stuffing thousands of conditions into the query string.

## 13. Testing URIs before making network calls

A URI builder is **pure logic** and can be tested quickly without a running server. **JUnit 5** example:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.web.util.UriComponentsBuilder;

class UriEncodingTest {
    @Test
    void pathAndQueryVariablesAreEncodedByContext() {
        URI uri = UriComponentsBuilder
            .fromUriString("https://api.example.test")
            .pathSegment("api", "v1", "files", "{id}")
            .queryParam("q", "{q}")
            .queryParam("tag", "{t1}", "{t2}")
            .encode(StandardCharsets.UTF_8)
            .buildAndExpand(Map.of(
                "id", "ACME/2026",
                "q", "C++ & Hà Nội",
                "t1", "a+b",
                "t2", "c#java"))
            .toUri();

        assertEquals("/api/v1/files/ACME%2F2026", uri.getRawPath());
        assertEquals(
            "q=C%2B%2B%20%26%20H%C3%A0%20N%E1%BB%99i"
            + "&tag=a%2Bb&tag=c%23java",
            uri.getRawQuery());
        assertNull(uri.getRawFragment());
        assertEquals("https", uri.getScheme());
        assertEquals("api.example.test", uri.getHost());
    }

    @Test
    void rawPercentIsEncodedExactlyOnceAsData() {
        URI uri = UriComponentsBuilder
            .fromUriString("https://api.example.test")
            .pathSegment("files", "{id}")
            .encode()
            .buildAndExpand(Map.of("id", "ACME%2F2026"))
            .toUri();

        // Input is a raw literal "%" so it produces "%25".
        assertEquals("/files/ACME%252F2026", uri.getRawPath());
    }

    @Test
    void urlEncoderUsesFormSemanticsNotPathSemantics() {
        assertEquals("a+b", java.net.URLEncoder.encode(
            "a b", StandardCharsets.UTF_8));
        assertEquals("a%2Bb", java.net.URLEncoder.encode(
            "a+b", StandardCharsets.UTF_8));
    }
}
~~~

These tests verify **URI serialization**, not that the server/proxy accepts encoded slashes or repeated query parameters. Add **integration tests through the actual proxy/gateway** to verify routing and parsing work as intended.

### Boundary test matrix

| Input/scenario | Expectation |
|---|---|
| ID `a/b` in **one segment** | `a%2Fb` or rejected by policy before calling |
| ID containing literal `%2F` | `%252F`; not auto-decoded |
| Query `C++ & Hà Nội` | `C%2B%2B%20%26%20H%C3%A0%20N%E1%BB%99i` |
| Query `c#java` | `c%23java`, fragment remains null |
| Query `a=b&c` | `a%3Db%26c`, does not split into two params |
| Query containing `a b` | URI variable produces `a%20b` per encoding policy |
| Repeated `tag` | Backend receives exact count and order of values per contract |
| Missing vs empty query | Both cases represented/distinguished properly |
| Multi-byte Unicode/emoji | UTF-8 percent-encoded, round-trips accurately |
| `../`, `%2e%2e`, `%2f`, `%5c` | Client ID policy and gateway traversal checks cannot be bypassed |
| User supplies full absolute URL | Host/scheme/port allowlist blocks SSRF |
| HTTP redirect to another host | Does not forward bearer token |
| Oversized query/bad cursor | Rejected per policy, no unbounded request sent |
| V1/v2 paths and HMAC signatures | Canonical URI/signature unchanged on client upgrades |

### Testing transport with Spring

With `RestClient`, Spring Test's **`MockRestServiceServer`** can assert the exact URL, method, and headers actually sent without network calls. With `WebClient`, use a mock `ExchangeFunction` or an appropriate mock HTTP server. Every test should inspect the **final URI produced by the HTTP client**, not merely the output of a helper builder in a separate code path.

Separate testing layers:

- **Unit:** builder/encoder per RFC, boundary characters.
- **Contract:** URIs per OpenAPI `style/explode`, query arrays, paths/templates, and error statuses.
- **Integration:** real gateway, encoded slash policies, authentication, redirects, cache, 400/414/429/503.
- **Security:** DNS/host restrictions, forged redirects, ID validation, no secret logging, encoded traversal/double decoding.

## 14. OpenAPI 3.1: publishing serialization for Java clients

Example describing a resource with a path ID and repeatable query:

~~~yaml
openapi: 3.1.0
info: {title: Files API, version: 1.0.0}
servers:
  - url: https://api.example.test
paths:
  /api/v1/files/{fileId}:
    get:
      summary: Look up a document by ID and filters
      security:
        - BearerAuth: []
      parameters:
        - name: fileId
          in: path
          required: true
          description: >
            Opaque ID; unreserved characters recommended,
            raw slashes are not accepted on the production gateway.
          schema: {type: string, minLength: 1}
        - name: q
          in: query
          required: false
          style: form
          explode: true
          schema: {type: string}
        - name: tag
          in: query
          required: false
          style: form
          explode: true
          description: Repeatable tag=java&tag=spring
          schema:
            type: array
            items: {type: string}
      responses:
        '200':
          description: Matching document
          content:
            application/json:
              schema:
                type: object
                required: [id, name]
                properties:
                  id: {type: string}
                  name: {type: string}
        '400': {description: Invalid URI/query}
        '401': {description: Authentication required}
        '403': {description: Forbidden}
        '404': {description: Resource not found}
        '414': {description: Request target too long}
components:
  securitySchemes:
    BearerAuth: {type: http, scheme: bearer, bearerFormat: JWT}
~~~

**Contract limitation:** OpenAPI describes parameter serialization and schemas, but **does not guarantee that URI builders or gateways handle encoded slashes consistently**. If real IDs can contain slashes, examine the proxy/Servlet/Firewall path; choosing a URL-safe ID format is far better than letting clients guess.

## 15. Exercise: order search and file download client

A Java service calls:

~~~text
GET https://orders.example.test/api/v2/orders/{orderId}?q={q}&tag={tag}&tag={tag}
~~~

Given:

- `orderId = "VN/2026/009"` (a single business code, not three segments).
- `q = "đơn hàng C++ & Java"`.
- `tag1 = "đã trả"`, `tag2 = "a=b#c"`.
- An endpoint `POST /api/v2/orders/{orderId}/retry` requiring Bearer authentication.
- Along the path is a gateway that blocks encoded slashes by default; a partner suggests replacing it with `URLEncoder.encode(orderId)` and concatenating the URL string.

**Tasks:**

1. Explain why raw URL string concatenation fails for each value.
2. Use Spring's URI builder to construct the URI with two `tag` params; explain single-pass encoding.
3. Since the gateway blocks `%2F`, propose a contract change instead of bypassing the firewall.
4. State the difference between `URLEncoder` and strict encoding of query/path components.
5. Design at least five tests and measures to protect tokens on redirects.
6. For POST retry, explain why correct URI encoding is still insufficient to ensure idempotency.

### Suggested solution

**1.** `/` in the ID splits segments; spaces/Unicode need UTF-8; `+` must become `%2B`; `&` in `q` becomes a separator if concatenated directly; `#` in `tag` becomes a fragment; `=` in `tag` can be misparsed.

**2.** Example:

~~~java
URI uri = UriComponentsBuilder
    .fromUriString("https://orders.example.test")
    .pathSegment("api", "v2", "orders", "{id}")
    .queryParam("q", "{q}")
    .queryParam("tag", "{t1}", "{t2}")
    .encode(StandardCharsets.UTF_8)
    .buildAndExpand(Map.of(
        "id", "VN/2026/009",
        "q", "đơn hàng C++ & Java",
        "t1", "đã trả",
        "t2", "a=b#c"))
    .toUri();
~~~

**3.** Do not weaken firewall rules just to allow encoded slashes without security design. Use a **URL-safe opaque ID** to represent the business code, or search via a properly encoded `businessCode` query parameter with authorization and its own URI/contract.

**4.** `URLEncoder` uses form encoding (`space → +`) and does not distinguish a path segment from a query value. A template builder strict-encodes reserved characters of **variable values** based on position and builds the correct URI structure.

**5.** Test raw ID `/`, queries `&/=# +`, Unicode, repeated tags, raw percent/double encoding, gateway encoded slashes, host allowlists, and redirects. Never auto-follow to another host with a Bearer token; enforce authority and egress policies.

**6.** POST retry has side effects; it must use an **Idempotency-Key** per scope/contract, check prior attempt outcomes, enforce a retry budget, and deduplicate on the server. URI encoding does not stop two POSTs with the same intent from creating two effects.

## 16. Production Java client checklist

- [ ] Use a trusted base URL; never accept arbitrary absolute URLs/hosts from requests.
- [ ] Define URI templates intentionally with `pathSegment` or `path`; pass all IDs/query values through URI variables.
- [ ] Strict-encode variables **before expansion** (`UriComponentsBuilder.encode().buildAndExpand` or `TEMPLATE_AND_VALUES`).
- [ ] Never use `URLEncoder` for paths or assume `+` always means space across every URI component.
- [ ] Never pass already-encoded values through a raw encoder twice; keep clear boundaries and inspect `getRawPath/getRawQuery`.
- [ ] Match query arrays, empty/missing params, and cursor serialization to OpenAPI.
- [ ] Do not assume encoded slashes are accepted by every proxy/Servlet/Firewall; prefer URL-safe opaque IDs.
- [ ] Control path traversal/encoded dots/backslashes with validation and authorization, not percent-encoding alone.
- [ ] Protect credentials, redirects, SSRF/egress, query length, and logging of sensitive data.
- [ ] Verify method/status/retry, idempotency, paging, caching, and signing against the actual URI sent.
- [ ] Unit-test URI builders, HTTP client requests, OpenAPI serialization, and gateway integration with Unicode/reserved characters.

**Conclusion:** A correct URI is not "replacing spaces with `%20`". It is the result of **a sound structural tree**—scheme, authority, path segments, query names/values—followed by **strict-encoding data in its exact slot**. With Java/Spring, the sustainable practice is URI templates + variables, explicit encoding configuration, single-pass encoding, and testing across both client and gateway. This forms the foundation for REST APIs to handle resources, filters, security, caching, and retries correctly.

### Background references

- **RFC 3986 — URI Generic Syntax:** components, reserved/unreserved, percent-encoding, and resolution.
- **RFC 3987 — Internationalized Resource Identifiers:** Unicode/IRI and URI representation when needed.
- **RFC 9110 — HTTP Semantics:** request target, methods, 414, redirects, and related HTTP caching.
- **RFC 8288 — Web Linking; OpenAPI 3.1:** query arrays, path parameters, serialization.
- **Java SE API:** `java.net.URI`, `URLEncoder`, `URLDecoder`, `java.net.http.HttpClient`.
- **Spring Framework Reference:** `UriComponentsBuilder`, `DefaultUriBuilderFactory`, `RestClient`, `WebClient`, and HTTP client testing.
