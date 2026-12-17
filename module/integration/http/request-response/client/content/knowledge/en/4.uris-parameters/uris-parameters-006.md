# Handling Slashes, Relative URIs, and Path Joining

When calling HTTP services, a tiny mistake in how URIs are joined can route a request to the **wrong resource**, drop an API prefix, introduce extra `/` characters, or turn input data into an entirely different address. For instance, the exact same string `orders` joined onto a base URI with or without a trailing `/` can yield `/v1/orders` or `/orders`.

This lesson belongs to the **URIs and Parameters** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` module. The goal is to design reliable Java/Spring HTTP clients: understanding URI structure, distinguishing **relative URI resolution** from **joining path segments**, building URIs with JDK `HttpClient` and Spring `RestClient`/`WebClient`, controlling encoding, avoiding security bugs, and accurately testing the URI actually sent.

> Guiding principle: **A URI is structured data, not just a string**. Clarify whether you are *resolving a URI reference*, *appending a path segment*, or *setting a query parameter* before writing code.

## 1. Understanding URI Components and the Role of `/`

Consider the example URI:

```text
https://api.example:8443/v1/orders/42/items?locale=vi&expand=price#details
└─┬─┘  └──────┬──────┘└───────┬──────┘└───────┬───────┘└───┬──┘
scheme     authority         path             query         fragment
```

- **Scheme:** `https` specifies how to access the resource.
- **Authority:** `api.example:8443` contains host and port; it may include other subcomponents per URI syntax, but secrets should never be placed in userinfo.
- **Path:** `/v1/orders/42/items` consists of multiple **segments** separated by `/`.
- **Query:** `locale=vi&expand=price` passes search/filter or representation parameters according to the API contract.
- **Fragment:** `details` is a client-side identifier; it is not part of the request target sent by an HTTP client to the server.

When inspecting a path, distinguish:

| Expression | Syntactic meaning |
| --- | --- |
| `/v1/orders` | Path starting at the root of the authority (absolute path) |
| `v1/orders` | Relative path, requiring a base URI to determine the destination |
| `/v1/orders/` | Distinct from path `/v1/orders`; servers may handle or redirect differently |
| `/v1//orders` | Contains an **empty segment** between the two `/`s; do not assume it equals `/v1/orders` |
| `./orders` | Current-directory reference during resolution |
| `../orders` | Parent-level path reference during resolution |
| `//other.example/orders` | **Network-path reference:** sets a new authority, inheriting the scheme from base; not “two slashes in a path” |
| `?page=2` | Relative reference replacing only the query on the base URI |
| `#part` | Relative reference replacing the fragment; fragments are not sent over HTTP |

**A trailing `/` can be part of the resource contract.** URI RFCs do not require servers to treat `/orders` and `/orders/` as the same resource. A framework might redirect or map them identically, but clients should not rely on that assumption. Likewise, double `/`s may carry meaning or be normalized differently by proxies/servers; do not collapse every `//` to `/` with blind string replacement.

## 2. Resolving Relative URIs Differs from String Path Joining

RFC 3986 defines how to **resolve a URI reference against a base URI**. This covers choosing scheme, authority, path, query, and fragment—not merely concatenating two path strings.

Suppose the base is:

```text
https://api.example/v1/orders/
```

| Supplied reference | Resulting URI after resolve | Reason |
| --- | --- | --- |
| `42` | `https://api.example/v1/orders/42` | Relative segment appended to current directory |
| `../users/7` | `https://api.example/v1/users/7` | `..` moves up one level |
| `/health` | `https://api.example/health` | Leading `/` **replaces the path from the host root** |
| `//other.example/path` | `https://other.example/path` | Authority replaced with `other.example` |
| `?page=2` | `https://api.example/v1/orders/?page=2` | Path preserved, query replaced |
| `#section` | `https://api.example/v1/orders/#section` | Fragment changed, not sent to server |
| `https://other.example/v2` | `https://other.example/v2` | Absolute URI replaces base |

The most notorious trap lies in the **base URI's trailing slash**:

```text
Base: https://api.example/v1
Reference: orders
Result: https://api.example/orders

Base: https://api.example/v1/
Reference: orders
Result: https://api.example/v1/orders
```

Under URI resolution rules, `/v1` without a trailing `/` is treated as a **file-like final segment** to be replaced by `orders`; whereas `/v1/` is treated as a directory containing `orders`. This is standard URI resolution behavior, not a JDK bug.

### JDK `URI.resolve` Example

```java
import java.net.URI;

URI withoutSlash = URI.create("https://api.example/v1");
URI withSlash = URI.create("https://api.example/v1/");

System.out.println(withoutSlash.resolve("orders"));
// https://api.example/orders

System.out.println(withSlash.resolve("orders"));
// https://api.example/v1/orders

System.out.println(withSlash.resolve("/orders"));
// https://api.example/orders

System.out.println(withSlash.resolve("../health"));
// https://api.example/health

System.out.println(withSlash.resolve("//other.example/path"));
// https://other.example/path
```

When using `URI.resolve(...)`, ensure the base represents **the exact directory the reference should resolve against**, and distinguish developer-controlled references from untrusted user data. A relative reference starting with `/`, `..`, or `//host` can redirect the destination unexpectedly.

### Resolve Is Not Joining a Path Segment

Two intents can look similar yet produce different results:

1. **Resolve:** “From the current URI, follow the referenced resource per RFC 3986”, such as following a `../next?page=2` link from the current resource.
2. **Join path segment:** “Append one exact resource identifier after `/users/`”, where e.g. ID `sales/2026` is **a single segment**, so the `/` inside the ID must be encoded as `%2F` if the server supports IDs of that form.

Using string concatenation or `resolve` to insert user IDs often treats data as URI syntax by accident. For path segments, use a builder with `pathSegment(...)` and appropriate encoding.

## 3. Why Concatenating with `+` Easily Breaks

Suppose the base is `https://api.example/v1/` and the endpoint is stored as `/users`:

```java
String baseUrl = "https://api.example/v1/";
String endpoint = "/users";
String wrong = baseUrl + endpoint;

// https://api.example/v1//users
```

String concatenation cannot tell whether a `/` separates paths or is merely a character inside data. Common bugs include:

- **Double `/`:** `"/v1/" + "/users"` becomes `/v1//users`.
- **Missing `/`:** `"/v1" + "users"` becomes `/v1users`.
- **Dropped prefix with `resolve`:** `URI.create("https://api.example/v1/").resolve("/users")` becomes `/users`.
- **Dropped final directory:** `URI.create("https://api.example/v1").resolve("users")` also becomes `/users`.
- **Data alters structure:** ID `a/b` is parsed as two segments; data containing `?` or `#` shifts into query/fragment.
- **Missing encoding:** the name `Cà phê sáng` contains spaces invalid in pure ASCII URIs without encoding.
- **Double encoding:** a value already containing `%2F` gets encoded again so `%` becomes `%25`, resulting in `%252F`.

Trying to fix this with `replace("//", "/")` across the whole URL is even worse because it breaks `https://` into `https:/`, while deleting meaningful **empty segments** in paths. If the API has explicit rules for trailing slashes, define that rule in one place in the client and verify it with tests.

### When Is Direct String Construction Acceptable?

For **fixed literals** known in advance with no variables or queries, constructing a complete constant URI can be simple:

```java
URI healthUri = URI.create("https://api.example/v1/health");
```

However, `URI.create(...)` **does not automatically percent-encode** input data: it parses an already validly formatted URI string and throws `IllegalArgumentException` on syntax errors. Whenever path variables, query parameters, fragments, or dynamic URI references appear, use a structure-aware API.

## 4. Percent-Encoding and Component Boundaries

The `/` character is a **path segment delimiter**. To preserve `/` as data within one segment, the value must be encoded as `%2F` (uppercase/lowercase hex are syntactically equivalent). Yet servers/proxies may decode, reject, or normalize encoded slashes differently; verify the endpoint contract.

| Data to send | Wrong URI insertion | Structurally proper form |
| --- | --- | --- |
| Single-segment ID `team/a` | `/users/team/a` (two segments) | `/users/team%2Fa` |
| Single-segment ID `A?B` | `/users/A?B` (query starts at `?`) | `/users/A%3FB` |
| Single-segment ID `A#B` | `/users/A#B` (fragment) | `/users/A%23B` |
| Query value `café & tea` | `?q=café & tea` | `?q=caf%C3%A9%20%26%20tea` |
| Path segment `a b` | `/items/a b` | `/items/a%20b` |

**Do not use `java.net.URLEncoder` to encode entire URIs or paths.** `URLEncoder` produces data for `application/x-www-form-urlencoded` forms; for instance, spaces typically become `+`, while `/` in values becomes `%2F`. It fits when the contract specifically calls for form encoding, not as a substitute for URI path-segment encoding. In a path, `+` can be a literal plus character, not necessarily a space.

JDK `URI` distinguishes:

- `getRawPath()` returns the path with percent-escapes intact, e.g., `/users/team%2Fa`.
- `getPath()` returns the decoded path, e.g., `/users/team/a`.

If you call `getPath()` and use it directly to construct a new URI, you can turn one segment into two. When round-tripping URIs, do not casually switch back and forth between raw and decoded forms. Likewise, `getRawQuery()` and `getQuery()` differ in content when percent-encoding is present.

**Distinguish unencoded values from already-encoded values.** A builder may encode `%` again if data is passed as a plain value. Within an API client, establish the convention: “input parameters are always unencoded; the builder is responsible for encoding exactly once”. Use already-encoded URIs when the API requires them and explicitly test `%`, `/`, `?`, `#`, and Unicode cases.


## 5. Practicing JDK `URI` and `HttpClient`

JDK `URI.resolve(...)` is suitable when the client has a **trusted relative reference** and wants to apply RFC 3986 rules. It is not a specialized tool for inserting raw path segments safely.

### Using JDK When ID Format Is Strictly Constrained

Suppose the API contract specifies user IDs contain only ASCII letters, digits, underscores, and hyphens. The client can validate the ID before calling `resolve`:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class UserGateway {
    private static final URI USERS_BASE =
            URI.create("https://api.example/v1/users/");

    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

    private static URI userUri(String id) {
        if (id == null || !id.matches("[A-Za-z0-9_-]+")) {
            throw new IllegalArgumentException("Invalid user ID");
        }
        return USERS_BASE.resolve(id);
    }

    public String findUser(String id) throws Exception {
        HttpRequest request = HttpRequest.newBuilder()
                .uri(userUri(id))
                .timeout(Duration.ofSeconds(3))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() != 200) {
            throw new IllegalStateException(
                    "User API returned " + response.statusCode());
        }
        return response.body();
    }
}
```

`USERS_BASE` ends with `/`, while the regex eliminates `/`, `..`, `?`, `#`, and arbitrary schemes/authorities. This is **this ID's contract**, not a rule for every API. One `HttpClient` is shared across requests to leverage connection pooling.

If IDs may contain delimiters, Unicode, or special characters, do not loosen the regex and append the ID straight into the URI. Use a path-segment-aware builder or a dedicated encoder tested against the server contract.

### When Resolve Changes Intent

```java
URI base = URI.create("https://api.example/v1/users/");

System.out.println(base.resolve("sales/2026"));
// https://api.example/v1/users/sales/2026

System.out.println(base.resolve("//other.example/secret"));
// https://other.example/secret

System.out.println(base.resolve("/admin"));
// https://api.example/admin
```

If `sales/2026` is **one ID**, the URI `.../sales/2026` is not automatically equivalent to `.../sales%2F2026`. Even if the client encodes the slash, the server or proxy may reject or decode encoded slashes; align on the endpoint contract.

### `URI.normalize()` Is Not a Sanitizer for Every URI

```java
URI source = URI.create(
        "https://api.example/v1/orders/../users/7");

System.out.println(source.normalize());
// https://api.example/v1/users/7
```

`normalize()` resolves certain dot-segments in the path. It **does not** verify origins, validate business IDs, encode individual segments, or protect against differing decode behaviors across proxies and servers. Never rely on `normalize()` as the sole defense for untrusted URI data.

## 6. Joining Paths in Spring `RestClient` and `WebClient`

Spring provides `UriBuilder`/`UriComponentsBuilder` to build individual URI components. Distinguish:

- `path(String)` appends a path string; `/` inside the string still acts as a segment separator.
- `pathSegment(String...)` appends individual segments and manages `/` between segments.
- `replacePath(String)` replaces the entire path; use when you truly want to discard the prior path.
- `queryParam(String, Object...)` appends query parameters using the URI builder's build/encoding mechanism.

### Spring `RestClient`

Example with Spring Framework 6.1+:

```java
import java.util.Map;
import org.springframework.web.client.RestClient;

record UserResponse(String id, String displayName) {}

RestClient usersClient = RestClient.builder()
        .baseUrl("https://api.example")
        .build();

String userId = "team/a";

UserResponse response = usersClient.get()
        .uri(builder -> builder
                .pathSegment("v1", "users", "{userId}")
                .queryParam("include", "roles")
                .build(Map.of("userId", userId)))
        .retrieve()
        .body(UserResponse.class);
```

Under `DefaultUriBuilderFactory`'s default encoding mode in modern Spring versions, the variable value `team/a` is encoded so `/` is not treated as a path separator. Expected URI:

```text
https://api.example/v1/users/team%2Fa?include=roles
```

Exact encoding also depends on the `UriBuilderFactory` and `EncodingMode` configured by the application. If you change the factory or encoding mode, verify the final URI in unit/integration tests.

Calling `.uri(URI)` with a pre-built URI differs from `.uri(String, variables)` or the lambda `.uri(builder -> ...)`: an absolute URI already fixes the target, whereas strings/templates are processed through the factory configuration. **Do not assume all Spring methods behave identically to plain `java.net.URI.resolve`.**

### Spring `WebClient`

`WebClient` uses a reactive model, but path/query representation rules remain the same:

```java
import java.util.Map;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

record UserResponse(String id, String displayName) {}

WebClient usersClient = WebClient.builder()
        .baseUrl("https://api.example")
        .build();

Mono<UserResponse> userMono = usersClient.get()
        .uri(builder -> builder
                .pathSegment("v1", "users", "{userId}")
                .queryParam("include", "roles")
                .build(Map.of("userId", "team/a")))
        .retrieve()
        .bodyToMono(UserResponse.class);
```

`Mono` is typically lazy: the request executes upon subscription. Reactive clients still require timeouts, connection management, load limits, error mapping, and URI testing just like synchronous HTTP clients.

### Pre-Building URIs with `UriComponentsBuilder`

For complex URI construction logic, you can decouple URI creation from the HTTP call:

```java
import java.net.URI;
import java.util.Map;
import org.springframework.web.util.UriComponentsBuilder;

URI uri = UriComponentsBuilder
        .fromUriString("https://api.example")
        .pathSegment("v1", "users", "{userId}")
        .queryParam("q", "{search}")
        .encode()
        .buildAndExpand(Map.of(
                "userId", "team/a",
                "search", "Cà phê & trà"))
        .toUri();

System.out.println(uri.toASCIIString());
// https://api.example/v1/users/team%2Fa?q=C%C3%A0%20ph%C3%AA%20%26%20tr%C3%A0
```

Here, calling `encode()` before `buildAndExpand(...)` tells the URI builder to encode variable values as **data**, including characters with URI syntactic meaning. Never casually swap `build(true)`, `encode()`, and already percent-encoded values; each makes different assumptions about the input's encoded state. Once built accurately, the URI can be passed to JDK `HttpRequest.Builder.uri(...)` or Spring `uri(URI)`.

### Base URLs with a Prefix: Stick to One Convention

If the API lives under `https://api.example/platform/v1/`, there are two maintainable options:

1. **Base is origin only:** set `https://api.example`, then include `pathSegment("platform", "v1", ...)` in each URI builder.
2. **Base includes prefix:** store `https://api.example/platform/v1/` and use one tested relative URI convention so the prefix is never dropped.

Do not arbitrarily mix `"/users"`, `"users"`, and `pathSegment("users")` across libraries. Depending on the URI builder, a single `/` difference can alter the final URI.


## 7. Query Parameters and Fragments Are Not Path Segments

A query is not a free-form continuation of a path. `?` starts the query; under common API conventions, `&` separates key–value pairs and `=` separates names from values. Data may contain those exact characters, so it is unsafe to write:

```java
String unsafe = "https://api.example/search?q=" + userInput;
```

If `userInput = "coffee & tea"`, the server may read `&` as a query separator instead of search data. Use a query builder:

```java
URI searchUri = UriComponentsBuilder
        .fromUriString("https://api.example")
        .pathSegment("v1", "search")
        .queryParam("q", "{term}")
        .queryParam("tag", "new", "sale")
        .encode()
        .buildAndExpand(Map.of("term", "coffee & tea"))
        .toUri();

System.out.println(searchUri.toASCIIString());
// https://api.example/v1/search?q=coffee%20%26%20tea&tag=new&tag=sale
```

Two `tag` values are represented as `tag=new&tag=sale`; the server API determines whether multiple values under one name are supported. Similarly, an **absent** query parameter, an **empty** one like `?q=`, and a **valueless** one like `?flag` can have different semantics.

If a URI already has `?sort=name`, appending `?page=2` via string concatenation does not create two independent query parameters. Add it to the query structure via a builder or handle it according to the specific convention. Never parse queries with a naive `split("&")` when input can contain percent-encoding or repeated/complex parameters.

The **fragment** after `#` is interpreted client-side and is not part of the HTTP request target sent to the backend. If you want to send a value containing `#` in a path or query, encode it (`%23`) instead of placing it after `#` and expecting the server to receive it.

## 8. Security: Never Let Data Change the Origin or Escape the Prefix

A notable pitfall is receiving a relative reference from an untrusted source and calling `base.resolve(reference)`:

```java
URI base = URI.create("https://api.example/v1/");

System.out.println(base.resolve("//attacker.example/collect"));
// https://attacker.example/collect

System.out.println(base.resolve("/admin"));
// https://api.example/admin

System.out.println(base.resolve("../internal"));
// https://api.example/internal
```

Input can turn into a URL pointing to a different host or a path outside the business prefix. When a client calls endpoints driven by external data (webhooks, `Location` headers, dynamic configuration, user-entered paths), this bug can cause **SSRF**, bypass path restrictions, or leak sensitive data to unintended destinations.

Rules to apply based on actual requirements:

- **If only an ID is needed:** fix scheme, host, port, and prefix in the client; validate the ID and use `pathSegment` or a query builder. Never treat an ID as a relative URI.
- **If a relative reference must be accepted:** strictly restrict permitted forms. For example, allow only a single allowlisted segment; reject leading `/`, `..`, `//`, arbitrary schemes, and characters disallowed by the contract.
- **If a full URL is accepted:** parse the URI, check scheme/host/port against an allowlist, restrict redirects, and revalidate endpoints after redirects. For high-SSRF-risk workflows, also handle DNS, resolved IPs, and DNS rebinding; hostname comparison alone is insufficient.
- **If paths traverse multiple layers:** beware that proxies and backends may decode and normalize differently. A naive `startsWith("/v1/")` or `URI.normalize()` is not enough to stop all traversal or encoded-traversal variants.
- **If disallowed by the contract:** reject `.`, `..`, `\`, control characters, and ambiguous escapes before building the URI.

Redirect `Location` headers can also be relative references (e.g., `../login` or `//other.example/x`). When a client follows redirects, verify it does not automatically send credentials to unauthorized hosts or weaken connection security policies. Choose redirect policies and hop limits commensurate with the service's trust level.

Checks must run **before the request is sent**. Validate the scheme/authority of the final built URI while still validating input data against the business contract.

## 9. Testing the URI Actually Built and Sent

Do not look only at `baseUrl` in configuration. Inspect the **final URI after resolution, template expansion, and percent-encoding**; when necessary, capture the request-target at a test server to catch transport or redirect discrepancies.

### Unit Tests for JDK `URI.resolve`

Example using JUnit Jupiter (JUnit 5):

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.net.URI;
import org.junit.jupiter.api.Test;

class UriResolutionTest {
    @Test
    void trailingSlashChangesRelativeResolution() {
        URI fileLike = URI.create("https://api.example/v1");
        URI directory = URI.create("https://api.example/v1/");

        assertEquals("https://api.example/orders",
                fileLike.resolve("orders").toString());
        assertEquals("https://api.example/v1/orders",
                directory.resolve("orders").toString());
        assertEquals("https://api.example/orders",
                directory.resolve("/orders").toString());
    }

    @Test
    void slashSlashChangesAuthority() {
        URI base = URI.create("https://api.example/v1/");

        assertEquals("https://other.example/private",
                base.resolve("//other.example/private").toString());
        assertEquals("https://api.example/users/7",
                base.resolve("../users/7").toString());
    }
}
```

These assertions verify **URI resolution semantics** without network calls. In particular, keep trailing-slash tests as part of the client contract: editing a base URL in a config file can break endpoints if untested.

### Unit Tests for Spring URI Builders and Encoding

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.net.URI;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.web.util.UriComponentsBuilder;

class UriBuilderTest {
    @Test
    void pathVariableRemainsOneSegment() {
        URI result = UriComponentsBuilder
                .fromUriString("https://api.example")
                .pathSegment("v1", "users", "{id}")
                .queryParam("q", "{q}")
                .encode()
                .buildAndExpand(Map.of(
                        "id", "team/a",
                        "q", "black & white"))
                .toUri();

        assertEquals(
                "https://api.example/v1/users/team%2Fa"
                    + "?q=black%20%26%20white",
                result.toASCIIString());
    }
}
```

This test catches accidentally swapping `pathSegment` for `path` or double-encoding. For real Spring `RestClient`/`WebClient`, also test prefixed `baseUrl` values, special template variables, and custom-configured `UriBuilderFactory` instances.

### Essential Test Matrix

| Scenario | Illustrative value | What to verify |
| --- | --- | --- |
| Base with and without trailing slash | `/v1` vs `/v1/` | Final path does not lose its prefix |
| Endpoint starting with `/` | `/users` | Whether root-relative behavior is intended |
| Segment containing slash | `team/a` | Slash is data (`%2F`) or separator per contract |
| Segment with reserved characters | `a?b#c` | `?`/`#` do not turn into query/fragment |
| Unicode and spaces | `Cà phê sáng` | UTF-8 percent-encoded once |
| Query containing `&`, `=` | `black & white` | Does not create fake query parameters |
| Input already containing `%2F` | `team%2Fa` | No unintended double encoding |
| Dot-segments and path traversal | `..`, `../admin` | Does not escape prefix or is rejected per policy |
| Network-path reference | `//other.example/a` | Does not switch authority outside allowlist |
| Trailing and double slashes | `/orders/`, `/v1//orders` | Does not alter routes outside contract |
| Repeated/empty queries | `tag=a&tag=b`, `q=` | Server interprets count and values properly |

In integration tests, use WireMock, MockWebServer, or an HTTP test server to capture the URI sent by the real client. Verify method, raw path, query, host/port, and allowed redirects. Write dedicated tests for `4xx`, `3xx`, timeouts, invalid URLs, and edge-case data; they separate URI construction bugs from network or business errors.

When logging errors, log the URI template and error code rather than printing raw URLs containing tokens or sensitive queries. In metrics, use route templates like `/users/{id}` instead of concrete IDs to avoid high cardinality.


## 10. Applied Exercise: Order Details Client

A service needs to call a partner API with this contract:

- Configured base URL: `https://partner.example/platform/v2`.
- Fetch a single order: `GET /platform/v2/orders/{orderId}`.
- Optional parameters: `locale=vi-VN` and `include=items`.
- `orderId` may contain `/` because it is an external business identifier.
- Success response is `200` with JSON; the server does not guarantee `/orders` is equivalent to `/orders/`.

### Error-Prone Approaches

```java
String baseUrl = "https://partner.example/platform/v2";
String orderId = "INV/2026-42";

URI wrongA = URI.create(baseUrl).resolve("orders/" + orderId);
// https://partner.example/platform/orders/INV/2026-42

URI wrongB = URI.create(baseUrl + "/" + "orders/" + orderId);
// https://partner.example/platform/v2/orders/INV/2026-42
// Preserves prefix, but splits the ID into two segments.
```

`wrongA` replaces the `v2` segment because the base lacks a trailing `/`. `wrongB` preserves the prefix but splits the ID into two segments; if the server routes single-segment `/orders/{orderId}`, the result can be `404` or misrouted.

### Structured Approach

```java
import java.net.URI;
import java.util.Map;
import org.springframework.web.util.UriComponentsBuilder;

String orderId = "INV/2026-42";

URI target = UriComponentsBuilder
        .fromUriString("https://partner.example")
        .pathSegment("platform", "v2", "orders", "{orderId}")
        .queryParam("locale", "vi-VN")
        .queryParam("include", "items")
        .encode()
        .buildAndExpand(Map.of("orderId", orderId))
        .toUri();

System.out.println(target.toASCIIString());
// https://partner.example/platform/v2/orders/INV%2F2026-42
//     ?locale=vi-VN&include=items
```

The last two comment lines wrap for readability; the actual URI is **one continuous string**. Using `%2F` is valid only if the partner agrees to receive encoded slashes as part of the ID; if the backend decodes slashes as separators, agree on a different endpoint/identifier design.

Once `target` is built, pass it directly to `HttpRequest.newBuilder().uri(target)`, `RestClient.get().uri(target)`, or `WebClient.get().uri(target)`. Timeout control, authentication, retries, and error handling should be configured on the HTTP client; do not couple URI logic to those layers.

### Self-Check Questions

1. Why does `URI.create("https://api.example/v1").resolve("users")` not produce `/v1/users`?
2. Are `/users/team/a` and `/users/team%2Fa` always equivalent to a backend?
3. Why is `URI.resolve("//other.example/x")` dangerous if the reference comes from a user?
4. When should you use `path(...)` vs. `pathSegment(...)`?
5. Why can passing `URLEncoder.encode("A B", UTF_8)` into a path be wrong even though it produces an encoded string?
6. If tests only check for status `200` without inspecting raw path/query, what bugs can slip through?

**Suggested answers:** (1) `v1` is treated as the final segment to be replaced; add a trailing `/` to the base or use a path builder. (2) No, encoded slashes depend on the server/proxy. (3) Leading `//` changes the authority. (4) Use `path` when explicitly defining path syntax; `pathSegment` when adding individual data segments. (5) `URLEncoder` uses form encoding with `+` for spaces, which differs from path encoding. (6) Calling the wrong valid endpoint, dropping prefixes, corrupting queries, or unintended redirects.

## 11. Pre-Production Checklist for HTTP Clients

- Clearly distinguish **URI resolution**, **path joining**, and **query construction** in client design.
- Standardize base URL and trailing-slash conventions; never alter configuration without testing the final URI.
- Use component-aware builders for path variables, query parameters, and Unicode/reserved characters.
- Define whether inputs are **raw/unencoded** or **already encoded**; avoid double encoding and avoid `URLEncoder` for paths.
- Never collapse `//` or strip trailing `/` unless the endpoint contract confirms equivalence.
- Never treat user data as a relative URI reference unless validated against an allowlist.
- Verify scheme/authority/prefix and restrict redirects to mitigate SSRF and misdirected requests.
- Test leading/trailing `/`, `..`, `//host`, `?`, `#`, `%`, Unicode, and repeated queries.
- Capture actual emitted URIs in integration tests and log URI templates safely on errors.
- Reuse `HttpClient`, `RestClient`, or `WebClient` instances appropriately for connection management; proper URI building and connection management are complementary responsibilities.

### References

- [RFC 3986 — Uniform Resource Identifier: Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986) — URI structure, relative references, dot-segments, and resolution.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — HTTP targets, request semantics, and redirects.
- [JDK `java.net.URI`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html) — `resolve`, `normalize`, raw and decoded path/query.
- [JDK `java.net.http.HttpRequest`](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.html) — passing `URI` to HTTP requests.
- [Spring `UriComponentsBuilder`](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/util/UriComponentsBuilder.html) — path segments, queries, encoding, and template expansion.
- [Spring REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — URI templates and `RestClient`.
- [Spring WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — building request URIs in reactive clients.
