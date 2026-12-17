# Query Parameters, Repeated Values, Lists, and Missing Values

A seemingly simple query such as “find orders with multiple statuses, optionally having tags, and optionally filtered by keyword” raises a series of questions: should multiple statuses be sent as one parameter or by repeating the parameter name? Is an empty list the same as a missing parameter? How should spaces, plus signs, and commas be encoded? If client and server interpret these differently, a request can still receive HTTP status `200` yet return the wrong data.

This lesson belongs to the **URIs and Parameters** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module and focuses on designing reliable HTTP clients when sending query parameters. These rules apply in practice with **JDK `HttpClient`, Spring `RestClient`, and `WebClient`**, as well as in error handling, authentication, timeouts, retries, connection management, observability, and service integration testing.

## 1. Where Do Query Parameters Live in a URI?

An HTTP URI typically has the structure:

```text
https://api.partner.example/v1/orders?status=PAID&status=SHIPPED&page=1#details
|___scheme___| |____authority_____| |__path__| |________query_________| |_fragment_|
```

- The **query** component begins after `?` and ends before `#` (if present). In the example, the query string is `status=PAID&status=SHIPPED&page=1`.
- The **fragment** (e.g., `#details`) is a client-side URI component; it is **not sent in the HTTP request target** to the server.
- In practice, many APIs use `name=value` pairs separated by `&`. This is a **very common application convention** for representing parameters; generic URI syntax does not itself define business semantics for individual pairs.
- Queries are commonly used for searching, filtering, pagination, and sorting. Whether a parameter goes in the query or the body must follow the API contract; not every search operation must use `GET`.

Example:

```http
GET /v1/orders?status=PAID&status=SHIPPED&page=1 HTTP/1.1
Host: api.partner.example
Accept: application/json
```

Read according to this API's convention, the request queries page 1 and selects two statuses. However, **HTTP does not specify** that repeating `status` must be interpreted as an OR operator, the first value, the last value, or an error. That must be agreed upon by the contract between client and server.

## 2. A Parameter Name Can Appear Multiple Times

A query is not necessarily a `Map<String, String>`. Consider:

```text
?tag=java&tag=spring&tag=cloud
```

This structure contains **three name–value pairs**, all with the name `tag` in order of appearance. If stored in a `Map<String, String>`, one or two values could be overwritten. When you need to preserve multiple values and their order, use a list of pairs or a multivalued structure such as `MultiValueMap<String, String>`.

```mermaid
flowchart LR
    A["Raw query<br/>tag=java&tag=spring&tag=cloud"] --> B["List of pairs<br/>(tag, java)<br/>(tag, spring)<br/>(tag, cloud)"]
    B --> C["Multivalued map<br/>tag → [java, spring, cloud]"]
    B -. "Coerce to single-value Map" .-> D["May lose values<br/>or lose order"]
```

### Common List Representations

| Delivery style | Example | Conditions for proper use |
| --- | --- | --- |
| **Repeated name** | `?tag=java&tag=spring` | The API specifies each occurrence is an element; typically corresponds to OpenAPI `style: form, explode: true` |
| **Comma-separated** | `?tag=java,spring` | The API specifies how elements are split and how literal commas in values are handled; typically corresponds to OpenAPI `style: form, explode: false` |
| **Bracketed name** | `?tag%5B%5D=java&tag%5B%5D=spring` | The backend accepts the parameter name `tag[]`; this is a convention of some frameworks, **not a mandatory HTTP representation** |
| **JSON in a single value** | `?tag=%5B%22java%22%2C%22spring%22%5D` | The API requires a JSON string; the entire value must be encoded according to query rules |
| **Indexed parameters** | `?tag%5B0%5D=java&tag%5B1%5D=spring` | The API defines bracket syntax, indices, and element-count limits; the example percent-encodes the brackets in the name |

OpenAPI also supports serialization styles such as `spaceDelimited` and `pipeDelimited` for certain cases. Do not infer the serialization style solely from a `List<String>` DTO type. **Choose the transmission format based on the endpoint's schema/contract**, including `style`, `explode`, and empty-element handling.

**Practical example:** A product search API specifies that `color` is passed repeatedly:

```text
GET /products?color=red&color=blue
```

The API might interpret this as “red **or** blue”. Another API might interpret it as the intersection of the two conditions, pick only the first value, or reject duplicates. The client has no authority to assume OR or AND. For sorting parameters like `sort=price,asc&sort=createdAt,desc`, **order of appearance** can even determine sort priority.

### What About Duplicate Identical Values?

```text
?tag=java&tag=java
```

This represents **two occurrences of the same value**, which does not automatically collapse into a single element. Only deduplicate if the contract permits it. For some APIs, order and occurrence count are significant—for instance, sort criteria, processing steps, or request signing.

## 3. Missing, Empty, `null`, and Empty Lists Are Distinct Cases

This is the most common source of bugs when code converts `Optional`, `null`, lists, or forms into queries.

| Representation | State at the query-string level | Business meaning |
| --- | --- | --- |
| `/orders` | `tag` does not appear | Could mean “do not apply tag filter”, “use default”, or missing-parameter error |
| `/orders?tag` | `tag` name is present **without `=`** | May be treated as a presence flag or an empty string, depending on parser/API |
| `/orders?tag=` | `tag` present with **empty value** | Could mean search for empty tag, clear filter, or validation error |
| `/orders?tag=null` | `tag` present with the **four-character string `null`** | Not Java/JSON `null`; only has special meaning if specified by the API |
| `/orders?tag=%20` | `tag` present with an encoded space | Different from an empty string unless the server trims or normalizes |
| `/orders?tag=&tag=java` | Two elements: empty and `java` | Not inherently identical to sending only `tag=java` |

**Absence** is a property of the whole query: no pair carries that name. **Empty** means a pair exists whose value is a zero-length string. Programming-language `null` must be mapped to one of these representations according to the **contract**. HTTP has no universal query token meaning `null`.

### Optional Filters

Suppose an endpoint allows filtering by `keyword`:

- If the user **does not select a filter**, the application **omits** `keyword` completely from the query.
- If the user **enters an empty string**, the application must specify whether to send `keyword=` or treat it as unselected. Do not silently merge the two cases when the business logic distinguishes them.
- If the user enters the literal text `null`, send that string as normal data unless the API defines a special rule.

The same applies to lists:

| Application input | Example reasonable contract | Notes |
| --- | --- | --- |
| `Optional.empty()` | Omit parameter | No filter specified |
| `Optional.of("")` | `?keyword=` | Intentionally carries an empty value |
| `List.of("PAID", "SHIPPED")` | `?status=PAID&status=SHIPPED` | Contract uses repeated names |
| `List.of()` | Omit `status` **if the contract specifies** | You cannot infer from a Java type how an empty list must be encoded |
| `List.of("", "PAID")` | `?status=&status=PAID` | One empty element and one non-empty element |

**Important point:** for a filter, “not sending a filter” usually means **do not restrict results**; whereas “filter = empty set” mathematically can mean **no element matches**. If that distinction matters, the API must design an explicit representation or the client must handle the input before building the request. Do not mechanically apply “empty list → omit parameter”.

### Valueless Flags

`?debug` and `?debug=` may be mapped by some frameworks to the same empty string value; other frameworks distinguish presence from value. Document explicitly whether “name presence alone” or “`debug=true`” is required in the API contract, especially for security-sensitive or resource-intensive flags.

## 4. Encode Queries Correctly Before Sending

Input values may contain spaces, Unicode, `&`, `=`, `+`, `#`, `?`, commas, and `%`. With plain string concatenation, the client can easily **accidentally inject extra parameters** or corrupt data.

For example, a user searches for the text:

```text
C++ & Java
```

A safe query value using UTF-8 percent-encoding can be:

```text
?q=C%2B%2B%20%26%20Java
```

If you concatenate `?q=C++ & Java`, `&` can be parsed as a delimiter, and `+` can be decoded as a space in systems using form rules.

| Raw data | Example encoded form of a query **value** | Why it matters |
| --- | --- | --- |
| `a b` | `a%20b` | Space |
| `a+b` | `a%2Bb` | Plus sign as data |
| `a&b` | `a%26b` | `&` typically separates parameters |
| `x=y` | `x%3Dy` | `=` typically separates name and value |
| `a#b` | `a%23b` | `#` starts a URI fragment |
| `a%b` | `a%25b` | `%` starts a percent-encoded triplet |
| `cà phê` | `c%C3%A0%20ph%C3%AA` | UTF-8 for Unicode characters |

### RFC 3986 and `application/x-www-form-urlencoded` Are Not Identical

`java.net.URLEncoder` is designed for **form encoding** rules: it encodes spaces as `+`. In many form/query parsers, `+` is decoded back into a space. At the URI level under RFC 3986, `+` **does not inherently mean a space**. Therefore:

- `q=a%20b` represents a space via URI percent-encoding.
- `q=a+b` is typically interpreted by form-style parsers as `a b`, whereas pure URI parsers may treat `+` as a literal plus character.
- `q=a%2Bb` represents **a literal plus sign** under both common interpretations.

Do not claim the two encoding styles are interchangeable across all APIs. Check the server contract and use one consistent encoding method across the entire pipeline, especially when requests are HMAC-signed or pass through gateways/caching proxies.

**Practical rules:**

1. Keep data **unencoded** inside the application.
2. Use a URI builder or encoder dedicated to **individual names/values** at query-building time; never encode an entire URL as a single value string.
3. Never double-encode an already-encoded value: if `%2B` is encoded again it becomes `%252B`, which after one decode yields literal `%2B`.
4. Never build queries by concatenating input values onto `?name=...` or `&name=...`.
5. Test the actual emitted **raw query**, not just a DTO or a URL printed in decoded form.

## 5. JDK `HttpClient` Example: Preserving Repeated Values and Encoding Properly

JDK `HttpClient` sends requests to a `URI`; it does not provide a dedicated high-level DSL for building multivalued filters like higher-level REST clients. Below is a Java 11+ example using a **list of pairs** to preserve repeated values and order, then constructing an `HttpRequest`:

```java
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

public final class OrdersQueryExample {
    private static String encodeComponent(String value) {
        // URLEncoder is a form encoder; replace space '+' with '%20'
        // and keep '~' per RFC 3986's unreserved character set.
        return URLEncoder.encode(value, StandardCharsets.UTF_8)
            .replace("+", "%20")
            .replace("%7E", "~");
    }

    static URI createOrdersUri() {
        // List of pairs preserves both order and repeated parameter names.
        List<Map.Entry<String, String>> params = List.of(
            Map.entry("status", "PAID"),
            Map.entry("status", "SHIPPED"),
            Map.entry("q", "C++ & Java"),
            Map.entry("tag", ""), // Sends tag= (intentional empty value).
            Map.entry("page", "1")
        );

        String query = params.stream()
            .map(p -> encodeComponent(p.getKey())
                + "=" + encodeComponent(p.getValue()))
            .collect(Collectors.joining("&"));

        return URI.create(
            "https://api.partner.example/v1/orders?" + query);
    }

    public static void main(String[] args) {
        URI uri = createOrdersUri();
        String expected =
            "status=PAID&status=SHIPPED"
            + "&q=C%2B%2B%20%26%20Java&tag=&page=1";
        if (!expected.equals(uri.getRawQuery())) {
            throw new IllegalStateException("Unexpected query encoding");
        }

        HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .GET()
            .build();
        // The request can be sent using a reused HttpClient.
    }
}
```

**Example limitations:** this is a name/value encoder for building query pairs with URI percent-encoding, not a universal solution for every serialization style. If the partner requires `application/x-www-form-urlencoded` with `+` for spaces, or requires canonicalization for request signing, follow the partner's exact rules. `Map.entry` rejects `null`; that is a useful reminder to decide “absent”, “empty”, or “real value” **before building the list**, rather than letting `null` slip into the URI builder.

`URI.getRawQuery()` returns the query string still percent-encoded; `URI.getQuery()` returns the percent-decoded string. When testing wire format or computing signatures, choose the exact form specified by the contract; do not assume every server decodes `+` the same way Java's `URI` does.

## 6. Spring `RestClient` and `WebClient` Examples

In Spring, `UriBuilder` lets you add parameters and URI variables without manually concatenating `?`, `&`, or `=`. When user input is present, use **URI template variables** so data is encoded according to the `UriBuilderFactory` configuration.

### Spring `RestClient`

```java
import java.util.Map;
import org.springframework.web.client.RestClient;

// OrderPage is an application DTO; example uses Spring Framework 6.1+.
RestClient restClient = RestClient.builder()
    .baseUrl("https://api.partner.example")
    .build();

String userQuery = "C++ & Java";
OrderPage page = restClient.get()
    .uri(builder -> builder
        .path("/v1/orders")
        .queryParam("status", "PAID", "SHIPPED")
        .queryParam("q", "{keyword}")
        .queryParam("tag", "")
        .queryParam("page", 1)
        .build(Map.of("keyword", userQuery)))
    .retrieve()
    .body(OrderPage.class);
```

`queryParam("status", "PAID", "SHIPPED")` produces multiple values with the same name via the URI builder; `queryParam("tag", "")` intentionally represents an empty string value. Using `DefaultUriBuilderFactory` with the **modern default encoding mode `TEMPLATE_AND_VALUES`**, `{keyword}` is encoded as data when expanding the template. If the application customizes the encoding mode or uses a different builder, **test the actual URI**, especially with `+`, `&`, and `%`. Never manually encode `userQuery` and then pass it into a template that encodes it again.

### Spring `WebClient`

For the reactive client, query construction follows the same idea:

```java
import java.util.Map;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

WebClient webClient = WebClient.builder()
    .baseUrl("https://api.partner.example")
    .build();

Mono<OrderPage> result = webClient.get()
    .uri(builder -> builder
        .path("/v1/orders")
        .queryParam("status", "PAID", "SHIPPED")
        .queryParam("q", "{keyword}")
        .build(Map.of("keyword", "C++ & Java")))
    .retrieve()
    .bodyToMono(OrderPage.class);
```

`Mono<OrderPage>` describes the asynchronous call result; query encoding itself is **independent** of synchronous vs. reactive execution. When the request actually runs, error handling, and timeouts depend on how the reactive stream is subscribed to and the HTTP transport configuration.

### Only Add Parameters When Data Is Actually Present

When dealing with `Optional<String>` or optional lists, make the rules explicit right inside the adapter:

```java
// Illustrative code in the application's query builder:
// keyword: Optional<String>
// statuses: List<String>
//
// 1) keyword.isEmpty()  -> do not call queryParam("keyword", ...).
// 2) keyword.isPresent() -> call queryParam("keyword", "{keyword}")
//    then expand with the raw value, even if that value is "".
// 3) statuses == null or statuses.isEmpty():
//    handle per contract; do not assume it means "no filter".
// 4) statuses has elements -> add each value under the same "status" name
//    if the API specifies repeated query parameters.
```

Do not rely on `queryParam("x", null)` or pass `Optional` directly without verification: various builders can turn it into a parameter without `=`, literal text, or an unintended representation. **The “omitted parameter” branch should be written explicitly.**

## 7. Designing Query Contracts Between Systems

So neither side has to guess, each parameter should have a clear specification:

| Rule to document in the API contract | Example decision |
| --- | --- |
| Name and case sensitivity | Accept only `status`; do not treat `Status` as equivalent |
| Data type and format | `page` is a non-negative integer; `createdAfter` is an ISO 8601/RFC 3339 timestamp |
| List serialization style | `status=PAID&status=SHIPPED` (repeated; whether order is preserved) |
| Repeated names on single-valued parameters | Reject `page=1&page=2` instead of silently picking one value |
| Meaning of absent vs. empty | Absent `keyword` uses default; `keyword=` is an empty string or rejected |
| String `null` | Ordinary data value; not treated as null unless specified |
| Special characters and charset | UTF-8, percent-encoding for raw values, plus-sign rules |
| Limits | Max element count, max value length, URI length, and pagination |
| Invalid data handling | Return an appropriate client error (usually `400`) with a clear message |

Example OpenAPI schema in form/explode style for `status`, distinguishing repeated lists:

```yaml
parameters:
  - in: query
    name: status
    required: false
    description: >
      Repeat status to filter multiple statuses. Omitting status
      means no status filter is applied.
    schema:
      type: array
      items:
        type: string
        enum: [PAID, SHIPPED, CANCELLED]
    style: form
    explode: true
```

This example only describes **one possible contract choice**; it does not yet define empty lists, empty values, or duplicate identical values. Those edge cases must be further specified in endpoint documentation and contract tests. Do not expect every SDK generator or REST framework to serialize edge cases identically if the schema is underspecified.

### HTTP Parameter Pollution (HPP) Risk

Suppose a gateway inspects `role=user&role=admin` by taking the **first value**, while the backend takes the **last value**. Two layers can make different decisions for the same request. This is parameter parsing inconsistency, which can lead to security bugs or validation bypasses.

Design mitigations:

- Only allow **repeated values** on parameters declared multivalued; for single-valued parameters such as `accountId`, `page`, `limit`, tokens, or authorization control fields, define and enforce a consistent duplicate policy (typically **reject**).
- Ensure gateways, WAFs, frameworks, and backends apply the same percent-decoding, `+` handling, parameter naming, and value-selection logic.
- Never check duplicates using a structure already coerced into `Map<String, String>`, because information may already be lost.
- Write test cases with case-variant duplicate names, empty parameters, and percent-encoded values.

## 8. Connection to HTTP Client Reliability

### 8.1. Authentication and Sensitive Data

Query strings can appear in access logs, traces, browser history, metric labels, cache keys, or user-shared URLs. HTTPS protects paths/queries **in transit over TLS**, but does not prevent data leaks through places that record or share URLs. Avoid putting **Bearer tokens, API keys, passwords, and sensitive personal data** in queries if the protocol allows safer headers/bodies.

When logging for diagnostics, prefer:

```text
method=GET
route=/v1/orders
query_keys=[status, q, page]
status_count=2
http_status=200
elapsed_ms=143
trace_id=<redacted-or-generated-id>
```

Do not log full raw search query values if they may contain sensitive data. Avoid turning high-variety query strings into metric labels, which increases cardinality.

### 8.2. Caching, Signatures, and Parameter Order

For cached APIs, `?tag=java&tag=spring` and `?tag=spring&tag=java` might share the same business meaning yet still count as **two different cache keys**, depending on the proxy/CDN and normalization rules. Some APIs treat order as significant, especially sort-criteria lists. **Do not automatically sort or deduplicate parameters** before sending unless the contract guarantees it is valid.

With HMAC signatures or request signing mechanisms, the server may require a canonical query string exact down to order, encoding, spaces, hex casing, and repeated-name handling. Even a tiny change in a URI builder can invalidate a signature. Reuse **a single canonicalization function matching the provider's spec** across signing, testing, and retries.

### 8.3. Timeouts, Retries, and Request Consistency

If `GET /orders?status=PAID&status=SHIPPED` times out, retrying only helps when the client rebuilds **the exact intended URI and filters**. Never change order or drop a repeated value by converting to `Map<String, String>` between attempts. A timeout does not prove the server did not process the request; for HTTP methods with side effects, the retry policy must follow idempotency and the endpoint contract.

If a gateway returns `414 URI Too Long` due to a huge query list, the client must not retry the same URI endlessly. Cap element counts/lengths, paginate, or use a body-accepting search endpoint per the **API contract**. HTTP sets no single maximum URL length across all systems; practical limits come from clients, proxies, gateways, and servers.

## 9. Testing Edge Cases That Easily Go Wrong

Query testing means testing **the actual request sent to an HTTP server**, not just checking a function that returns a DTO. Use WireMock, MockWebServer, or a local HTTP server to capture the method, raw path, raw query, and headers. Also run tests against a real server or gateway in a test environment to uncover parser differences.

| Test case | Input data | What to verify |
| --- | --- | --- |
| Single value | `status=PAID` | Exact name and value |
| Repeated name | `status=PAID&status=SHIPPED` | Both pairs preserved, right serialization style |
| Duplicate identical values | `tag=java&tag=java` | Not unintentionally deduplicated |
| Significant order | `sort=price,asc&sort=time,desc` | Order preserved if required by contract |
| Missing value | `keyword` omitted | Key does not appear in query |
| Empty value | `keyword=` | `=` still present if contract distinguishes |
| Flag | `flag` vs `flag=` | Server handles per API convention |
| Literal `null` string | `keyword=null` | Not silently treated as missing/null |
| Delimiter characters | `q=a%26b%3Dc` | Server receives `a&b=c` as data, no extra pair |
| Plus sign | `q=C%2B%2B` | Server receives `C++`, not `C  ` |
| Unicode | `q=c%C3%A0%20ph%C3%AA` | Decodes UTF-8 properly |
| Already percent-encoded text | Raw input `%2B` | Neither accidentally pre-decoded nor double-encoded |
| Empty list | `List.of()` | “No filter” / “no results” behavior matches contract |
| Invalid repeated single param | `page=1&page=2` | Server enforces duplicate policy for single-valued params |
| Oversized data | Thousands of `id`s | Client/gateway has explicit limits; failure does not retry infinitely |
| Retry or gateway | Request with repeated keys and transient error | Attempts keep all parameters, no credential leaks |

### Simple Assertion Example for JDK `URI`

For `createOrdersUri()` above:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class OrdersQueryExampleTest {
    @Test
    void preservesRepeatedValuesAndEncodesRawData() {
        String raw = OrdersQueryExample.createOrdersUri()
            .getRawQuery();

        assertEquals(
            "status=PAID&status=SHIPPED"
            + "&q=C%2B%2B%20%26%20Java&tag=&page=1",
            raw
        );
    }
}
```

This test checks client-side URI construction; it **does not replace** integration tests verifying that the HTTP library actually sends the query properly and the backend interprets it properly. For `RestClient`/`WebClient`, use stubs to inspect raw request URIs on endpoints with URI template variables to catch encoding-mode or default changes during version upgrades.

### Practical Scenario

An application sends:

```text
GET /v1/products?category=book&category=electronics&q=C%2B%2B%20%26%20Java
```

The contract states `category` is a multivalued OR filter, `q` is the search string, and omitting `q` means no keyword search.

1. When no keyword is selected, what is the right request? **Omit `q` completely**, keeping `category` for the selected list.
2. If the user intentionally searches for an empty string, what can be sent? **`q=`** if the contract permits it and distinguishes empty string from absence.
3. If changed to `category=book,electronics`, is it equivalent? **Not guaranteed**; only equivalent if the API explicitly publishes comma-separated list support.
4. If the backend receives `q=C++%20%26%20Java`, what can happen? A form-style parser can turn `++` into two spaces; a literal plus must be encoded as `%2B`.
5. If code extracts only a `Map<String, String>`, what is the risk? **Losing a `category` value**, leading to wrong filter results even though HTTP status is `200`.

## 10. Checklist When Building Query Parameters in Integration Applications

- [ ] Read the API contract carefully for key names, data types, repetition, and list serialization.
- [ ] Distinguish absence, empty value, valueless flag without `=`, literal string `null`, and empty list.
- [ ] Use a structure capable of storing **multiple values under the same name**; do not coerce prematurely to `Map<String, String>`.
- [ ] Encode **each parameter once** in UTF-8 per API rules; test `+`, spaces, `&`, `=`, `#`, and Unicode.
- [ ] Use Spring's URI builder/template variables or an appropriate JDK encoder; never concatenate user data into queries with plain strings.
- [ ] Clarify element order, duplicate handling, count/length limits, and server/gateway validation policies.
- [ ] Do not put credentials or sensitive info in URLs; limit what goes into logs and metrics.
- [ ] Test the **raw request URI**, server parser behavior, caching/signatures (if any), and parameter preservation across retries.

**Remember:** Query parameters are part of the API contract, not just text after `?`. A reliable HTTP client must **preserve all repeated values**, **accurately represent absent/empty cases**, **encode data exactly once**, and **verify the actual URI sent** to prevent hard-to-detect integration bugs.
