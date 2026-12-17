# Rules for Default Values and Parameter Validation Before Sending

In the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, a reliable HTTP client must construct the right URI, method, headers, and body before worrying about timeouts, retries, or connection pools. An invalid parameter can cause the downstream to return `400`, filter the wrong dataset, paginate excessively, or perform an unintended action. Arbitrarily applied defaults can also silently change a request's meaning.

This lesson belongs to the **URIs and Parameters** chapter and focuses on two things that happen **before sending an HTTP request**: defining default values per the API contract and validating/normalizing all parameters allowed into the request. Examples apply to Java, JDK `HttpClient`, Spring `RestClient`, and `WebClient`.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish required parameters, optional parameters, parameters with defaults, and parameters where empty values are valid.
2. Build clear value-precedence rules consistent with the remote service's contract.
3. Validate types, value domains, lengths, parameter combinations, and cross-field relationships **before building the URI**.
4. Distinguish **input data validation** from **URI encoding**; avoid faulty manual encoding or double encoding.
5. Share a single validated parameter object across multiple HTTP clients without duplicating rules.
6. Design tests proving invalid requests are never sent and valid requests emit the exact path/query/headers.

## 2. Why Validate on the Client Side?

Suppose an integration application calls an order lookup API:

~~~http
GET /v1/tenants/acme_01/orders?page=1&size=20&sort=createdAt%3Adesc HTTP/1.1
Host: api.partner.example
Accept: application/json
~~~

The API may accept `page`, `size`, `sort`, `status`, `keyword`, and a date range `from`/`to`. Without explicit rules:

- What does omitting `page` mean: use the first page or raise an error?
- Is `size=0` valid or must it fail?
- Is `status=` equivalent to omitting `status`?
- Is `keyword=a&b` a single value containing `&`, or split into parameter `b`?
- If `from` is present without `to`, up to which date should it filter?
- Should `sort=drop_table` be allowed to reach the downstream?
- Is a `tenantId` containing `/` still a safe single path segment?

If these questions go unanswered, syntactically valid HTTP calls can still be semantically wrong.

**Foundational rule:** the client should verify that parameters conform to the contract it knows. The server still **must independently validate** all received data; client-side validation catches errors early, produces clearer error messages, and avoids wasted requests, yet never replaces server-side protection.

## 3. Classify Parameters Before Applying Defaults

| Parameter kind | Example | When missing | When invalid value provided |
| --- | --- | --- | --- |
| **Required** | `tenantId` in path | Fail before sending | Fail; never synthesize a fallback ID |
| **Optional, no default** | `status`, `keyword` | Omit parameter from URI | Fail or intentionally normalize per contract |
| **Optional, with default** | `page=1`, `size=20` | Use published default value | Fail; never silently replace bad values with defaults |
| **Restricted value domain** | `sort` ∈ allowed set | Use default if contract permits | Reject values outside the set |
| **Mutually dependent** | `from` and `to` | Both absent together is valid | Fail if only one is present or `from > to` |
| **System-managed** | API base URL, bearer token, auth tenant | Read from trusted config/credential provider | Never accept arbitrary values from user queries |

A default rule is only valid when **the API contract permits it**. For instance, the backend might define missing `size` as 50 while the client assigns 20. In that case, the same request carries two different interpretations depending on who constructs it. Align on one contract and, when needed, emit defaults explicitly for observability.

### 3.1. Missing, Null, Empty String, and Zero Are Distinct

Distinguish at least four states:

| Input | Possible meaning | Handling in this lesson's order API |
| --- | --- | --- |
| `size` not provided / `size == null` | Page size unspecified | Apply `size = 20` |
| `size = 0` | Caller explicitly specified 0 | **Fail** because valid domain is 1–100 |
| `keyword` not provided / `keyword == null` | No keyword filter | **Omit** query parameter `keyword` completely |
| `keyword = ""` or whitespace-only | Caller supplied a value with no content | **Fail** under the example contract |
| `status = "PAID"` | Fetch only paid orders | Send `status=PAID` |
| `status = ""` | `status` parameter present with blank value | **Fail**; do not infer “all statuses” |

In Java APIs, values are modeled with `null` or `Optional` depending on design. Yet **on the wire**, distinguish `?keyword`, `?keyword=`, and completely omitting `keyword`: servers, proxies, and frameworks may interpret them differently. Do not merge them unless the contract explicitly states equivalence.

In JSON bodies, an **absent field**, `"field": null`, and `"field": ""` can also differ, especially in partial-update (`PATCH`) APIs. This lesson focuses on URIs/queries, though the same distinction applies to bodies.

### 3.2. Booleans: `false` Is Not “Not Provided”

Suppose an API supports optional `includeArchived` defaulting to `false`. Using Java `Boolean` distinguishes `null` (unspecified), `false`, and `true`. Using primitive `boolean` defaults to `false`, losing whether the caller explicitly specified `false`.

Likewise, `if (page == 0) page = 1` is dangerous if `0` ought to be rejected. Defaults should apply only to the “not provided” state, never to invalid data.

## 4. Rules for Choosing Default Values

For each parameter, document five points in the contract: **value source, when considered absent, default value, valid domain, and HTTP wire representation**.

For `GET /v1/tenants/{tenantId}/orders`, consider the following contract (illustrative only, not a universal standard for all APIs):

| Parameter | Location | Required? | Default if absent | Valid domain |
| --- | --- | --- | --- | --- |
| `tenantId` | Path segment | Yes | None | 1–40 ASCII characters: letters, digits, `_`, `-` |
| `page` | Query | No | `1` | Integer ≥ 1 |
| `size` | Query | No | `20` | Integer 1–100 |
| `sort` | Query | No | `createdAt:desc` | `createdAt:desc`, `createdAt:asc`, `amount:desc` |
| `status` | Query | No | Omit parameter | `NEW`, `PAID`, `CANCELLED` |
| `keyword` | Query | No | Omit parameter | 1–80 characters after trimming outer whitespace; no control characters |
| `from`, `to` | Query | Optional pair | Omit both if not filtering by time | ISO date, both present, `from ≤ to`, at most 31 calendar days inclusive |

Further specify:

- **Fixed format:** dates in ISO-8601 `yyyy-MM-dd`. If accepting timestamps, agree on timezone/offset; never let the runtime machine's default timezone silently shift filter ranges.
- **Identifiers and enums:** `tenantId` is an identifier, so do not silently `trim()` it and treat it as the same ID; `status` in this example allows `trim()` and uppercasing with `Locale.ROOT` before checking.
- **Pagination:** if a partner API uses 0-based indexing instead of 1-based, do not reuse `page = 1` above. Identical parameter names do not guarantee identical semantics.
- **Bounds:** enforce the maximum `size = 100` even when the client applies default 20. Never let `size = 1_000_000` travel downstream waiting for the server to reject it.
- **Configuration sources:** a default may come from the application, service configuration, or caller context; precedence order must stay deterministic. For example: *valid explicit value → application default*; never allow a config/header to silently overwrite a caller's intentional choice.

### 4.1. Emit Defaults on the Wire or Let the Server Apply Them?

Both strategies are valid depending on the contract:

1. **Apply on client and send explicitly**, e.g., `page=1&size=20`. Pros: requests are easier to read, log, and reproduce with less reliance on implicit server defaults. Cons: the client must stay in sync when contract defaults change.
2. **Omit absent parameters and let the server apply defaults**. Pros: tracks server policy closely and avoids duplicating default rules. Cons: responses may shift if the server changes defaults while wire requests look identical.

This lesson uses strategy 1 for `page`, `size`, and `sort`, and strategy 2 (omit completely) for unspecified filters. **Do not mix both strategies inconsistently** for the same parameter.

## 5. Pre-Send Processing Pipeline

Separating steps makes testing easier and prevents bugs from leaking across layers:

~~~mermaid
flowchart TD
    A["Input from business logic / API / config"] --> B["Distinguish absent vs. explicitly supplied values"]
    B --> C["Apply defaults to eligible fields"]
    C --> D["Intentional normalization: enum, keyword, date"]
    D --> E["Per-field validation: type, domain, length, allowlist"]
    E --> F["Cross-field validation: from/to, permissions, dependencies"]
    F --> G{"Valid?"}
    G -- "No" --> H["Return data error to caller; do not send HTTP"]
    G -- "Yes" --> I["Create immutable validated parameter object"]
    I --> J["Use URI builder to encode path/query"]
    J --> K["Attach method, headers, auth, and timeouts"]
    K --> L["Send via JDK HttpClient / RestClient / WebClient"]
~~~

### 5.1. Validation by Level

**Data types:** If initial input arrives as JSON/HTTP strings, parse into integers, dates, or enums **before** building the request. `size="20abc"` must trigger a parse/validation error. Never let an unclassified `NumberFormatException` leak into a retry pipeline.

**Value domains:** `page >= 1`, `1 <= size <= 100`, allowed `sort`/`status` sets. Defaults are not a mechanism to “heal” bad inputs: `size=0` must not silently become 20.

**Length and content:** `keyword` is capped in length and stripped of control characters to prevent abnormal payloads, log injection, or overly long URLs. Specify what unit measures length (Java `String.length()` counts UTF-16 code units; Unicode code points can differ). The example below uses `codePointCount`.

**Cross-field relationships:** `from` and `to` must appear together or be absent together, in proper order, within the allowed window. Single-field checks miss these bugs.

**Authorization/business constraints:** Data can be syntactically valid yet the user lacks permission for that tenant. Authorization checks must rely on request authentication and still be confirmed by the server; a valid tenant ID regex never proves tenant access rights.

## 6. Java Example: Normalizing and Validating into an Immutable Type

This example uses Java 17+ and records. `RawOrderFilter` holds caller input; `OrderFilter` represents only data that passed the validator below. Use a factory method to create `OrderFilter`; in a large codebase, restrict or control any direct construction paths for validated types.

~~~java
import java.time.LocalDate;
import java.time.temporal.ChronoUnit;
import java.util.Locale;
import java.util.Objects;
import java.util.Set;
import java.util.regex.Pattern;

public final class OrderFilters {
    private OrderFilters() {}

    private static final Pattern TENANT_ID =
            Pattern.compile("[A-Za-z0-9_-]{1,40}");

    private static final Set<String> SORTS = Set.of(
            "createdAt:desc", "createdAt:asc", "amount:desc");

    private static final Set<String> STATUSES =
            Set.of("NEW", "PAID", "CANCELLED");

    public record RawOrderFilter(
            String tenantId,
            Integer page,
            Integer size,
            String sort,
            String status,
            String keyword,
            LocalDate from,
            LocalDate to
    ) {}

    public record OrderFilter(
            String tenantId,
            int page,
            int size,
            String sort,
            String status,
            String keyword,
            LocalDate from,
            LocalDate to
    ) {}

    public static OrderFilter normalizeAndValidate(RawOrderFilter raw) {
        Objects.requireNonNull(raw, "raw filter");

        // ID is an identifier; do not silently trim spaces or fix bad chars.
        if (raw.tenantId() == null
                || !TENANT_ID.matcher(raw.tenantId()).matches()) {
            throw new IllegalArgumentException(
                    "tenantId: accepts only 1-40 alphanumeric/_/- chars");
        }

        // Null = not supplied; 0 or negative = invalid value.
        int page = raw.page() == null ? 1 : raw.page();
        int size = raw.size() == null ? 20 : raw.size();
        if (page < 1) {
            throw new IllegalArgumentException("page must be >= 1");
        }
        if (size < 1 || size > 100) {
            throw new IllegalArgumentException("size must be between 1 and 100");
        }

        String sort = raw.sort() == null
                ? "createdAt:desc" : raw.sort();
        if (!SORTS.contains(sort)) {
            throw new IllegalArgumentException("unsupported sort");
        }

        String status = raw.status() == null
                ? null
                : raw.status().strip().toUpperCase(Locale.ROOT);
        if (status != null && !STATUSES.contains(status)) {
            throw new IllegalArgumentException("invalid status");
        }

        String keyword = raw.keyword() == null
                ? null : raw.keyword().strip();
        if (keyword != null) {
            int count = keyword.codePointCount(0, keyword.length());
            if (keyword.isEmpty() || count > 80
                    || keyword.codePoints()
                              .anyMatch(Character::isISOControl)) {
                throw new IllegalArgumentException(
                        "keyword is empty, too long, or contains control characters");
            }
        }

        LocalDate from = raw.from();
        LocalDate to = raw.to();
        if ((from == null) != (to == null)) {
            throw new IllegalArgumentException(
                    "from and to must be provided together");
        }
        if (from != null) {
            if (from.isAfter(to)
                    || ChronoUnit.DAYS.between(from, to) >= 31) {
                throw new IllegalArgumentException(
                        "Date range must be ascending and at most 31 days");
            }
        }

        return new OrderFilter(
                raw.tenantId(), page, size, sort,
                status, keyword, from, to);
    }
}
~~~

**Notable details in the example:**

- Only `null` triggers defaults for `page`, `size`, and `sort`. `0` or empty strings are still caught as errors.
- `tenantId` is accepted solely according to the allowed pattern; there is no stripping of `/`, `..`, or truncation before continuing as a valid request.
- For `status`, allowing *lowercase and outer whitespace* is an explicit choice of this client; a case-sensitive API may require otherwise.
- For `keyword`, normalization via `strip()` is intentional. If keywords must match whitespace verbatim, remove this step and adjust the contract.
- `ChronoUnit.DAYS.between(from, to) >= 31` enforces **at most 31 days inclusive**: day 1 and day 31 are 30 days apart. Another rule (such as 30 × 24 hours) requires a different check.
- `IllegalArgumentException` suffices to illustrate a local validator. In real applications, use a stable exception or validation result with specific error codes so the API layer returns `400` with accurate messages for callers.

Records in the example expose public constructors; to guarantee **every** `OrderFilter` instance is valid, keep the record/constructor within controlled scope or enforce invariants in a compact constructor. Never treat a type name like “Validated” as sufficient proof if other code can construct invalid values directly.

## 7. Building the URI After Validation

**Parameter validation** and **URI encoding** solve two distinct problems:

- Validation answers **is this value allowed by business rules?**
- Encoding answers **how do we represent this value as a syntactically safe URI path/query?**

For example, the keyword `sữa & bánh` can be valid, yet `&` in a query built by string concatenation can easily be parsed as a parameter separator. Conversely, encoding `%2F` does not make a tenant ID containing `/` valid if the contract permits only letters, digits, `_`, and `-`.

### 7.1. Using a URI Builder with URI Template Variables

With Spring Framework 6.x, `UriComponentsBuilder` lets you construct URIs from components and encode variable values contextually:

~~~java
import java.net.URI;
import java.util.HashMap;
import java.util.Map;
import org.springframework.web.util.UriComponentsBuilder;

public final class OrderUris {
    private OrderUris() {}

    public static URI buildOrdersUri(OrderFilters.OrderFilter filter) {
        UriComponentsBuilder builder = UriComponentsBuilder
                .fromUriString("https://api.partner.example")
                .path("/v1/tenants/{tenantId}/orders")
                .queryParam("page", "{page}")
                .queryParam("size", "{size}")
                .queryParam("sort", "{sort}");

        Map<String, Object> vars = new HashMap<>();
        vars.put("tenantId", filter.tenantId());
        vars.put("page", filter.page());
        vars.put("size", filter.size());
        vars.put("sort", filter.sort());

        if (filter.status() != null) {
            builder.queryParam("status", "{status}");
            vars.put("status", filter.status());
        }
        if (filter.keyword() != null) {
            builder.queryParam("keyword", "{keyword}");
            vars.put("keyword", filter.keyword());
        }
        if (filter.from() != null) {
            builder.queryParam("from", "{from}");
            builder.queryParam("to", "{to}");
            vars.put("from", filter.from().toString());
            vars.put("to", filter.to().toString());
        }

        // Encode template and especially URI variable values.
        return builder.encode().buildAndExpand(vars).toUri();
    }
}
~~~

Call `buildOrdersUri()` only after `normalizeAndValidate()` succeeds. Absent optional parameters are **omitted completely**; never emit unintended `status=null`, `status=`, or `keyword=`.

**Why use template variables?** Calling Spring `UriComponentsBuilder.encode()` before expanding encodes variable values more strictly, including reserved characters that could alter URI structure. This preserves `keyword` values containing `&`, `+`, `%`, spaces, or Unicode characters. Still, always test wire URIs on your actual Spring version; builders and encoding configs can differ across APIs and versions.

**Never pre-encode and then pass to the builder to encode again.** If the caller converts spaces to `%20` beforehand, the builder may encode `%` to `%25`, causing the server to receive `%20` instead of a space. Encode **once**, in the URI-building layer responsible for path and query.

**Do not concatenate strings manually:** Avoid code like:

~~~java
// Avoid: values containing '&', '#', '+', or '%' can break semantics.
String url = "https://api.partner.example/orders?keyword="
        + rawKeyword + "&size=" + size;
~~~

For complex queries, `URI.create(base + "?q=" + value)` only checks syntax to a limited extent and does not properly handle arbitrary user values.

### 7.2. Illustrating Input and Resulting URI

Caller supplies:

~~~text
tenantId = "acme_01"
page     = null
size     = null
sort     = null
status   = " paid "
keyword  = "  sữa & bánh  "
from     = null
to       = null
~~~

After normalization/validation:

~~~text
tenantId = "acme_01"
page     = 1
size     = 20
sort     = "createdAt:desc"
status   = "PAID"
keyword  = "sữa & bánh"
from/to  = absent
~~~

And the request URI takes an equivalent form (query parameter order is not significant by default):

~~~text
https://api.partner.example/v1/tenants/acme_01/orders
    ?page=1
    &size=20
    &sort=createdAt%3Adesc
    &status=PAID
    &keyword=s%E1%BB%AFa%20%26%20b%C3%A1nh
~~~

This is **wrapped across lines for readability**; the actual URI must be a single line without spaces or newlines. Encoding `:` as `%3A` is a valid representation choice; some builders keep `:` literal in queries while remaining syntactically valid. The contract and server decoding determine what is expected.

### 7.3. Repeated Queries and Parameter Order

Many APIs accept `tag=java&tag=spring`; others require `tag=java,spring` or `tag[]=java&tag[]=spring`. Never assume a single universal representation. Specify:

- On empty list: omit parameter, send empty key, or fail?
- Are duplicate elements permitted? Is order significant?
- Are there limits on element count and per-element length?
- When the server receives multiple values for a single-valued parameter (`size=20&size=1000`), what is the server's rule?

In systems using HMAC request signing or URI-based cache keys, order and encoding must even be **canonicalized to match the signing specification**. Never sort parameters just to look “tidy” if the spec requires preserving order or signing a different literal representation.

## 8. Sending the Validated URI with JDK and Spring

Using **the same URI constructed from validated data** prevents default and validation policies from diverging across HTTP clients.

### 8.1. JDK HttpClient

~~~java
OrderFilters.RawOrderFilter raw = new OrderFilters.RawOrderFilter(
        "acme_01", null, 50, null, "paid",
        "sữa & bánh", null, null);

OrderFilters.OrderFilter valid =
        OrderFilters.normalizeAndValidate(raw);
URI uri = OrderUris.buildOrdersUri(valid);

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(5))
        .header("Accept", "application/json")
        .GET()
        .build();

HttpResponse<String> response =
        client.send(request, HttpResponse.BodyHandlers.ofString());

// HTTP 4xx/5xx still returns an HttpResponse: handle status explicitly.
if (response.statusCode() >= 400) {
    throw new IllegalStateException(
            "Partner returned HTTP " + response.statusCode());
}
~~~

The snippet assumes imports for `java.net.URI`, `java.net.http.*`, and `java.time.Duration`, inside a method handling `InterruptedException` and `IOException`. The example uses an illustrative endpoint; replace it with a real endpoint before running. Reuse `HttpClient` across requests instead of creating a new one per call.

### 8.2. Spring RestClient

~~~java
OrderFilters.OrderFilter valid =
        OrderFilters.normalizeAndValidate(raw);
URI uri = OrderUris.buildOrdersUri(valid);

String body = restClient.get()
        .uri(uri)
        .accept(MediaType.APPLICATION_JSON)
        .retrieve()
        .body(String.class);
~~~

### 8.3. Spring WebClient

~~~java
OrderFilters.OrderFilter valid =
        OrderFilters.normalizeAndValidate(raw);
URI uri = OrderUris.buildOrdersUri(valid);

Mono<String> body = webClient.get()
        .uri(uri)
        .accept(MediaType.APPLICATION_JSON)
        .retrieve()
        .bodyToMono(String.class);
~~~

In all three examples, `raw` is validated **before sending**. With `WebClient`, passing a request into a reactive pipeline requires clear boundaries: do not defer validation until subscription if errors should return synchronously to the caller. If validation runs inside the reactive pipeline, ensure errors still surface **before any I/O operation**.

**Note on error-handling differences:** JDK `send()` returns an `HttpResponse` on 400/500 responses; Spring `RestClient.retrieve()` and `WebClient.retrieve()` map 4xx/5xx to exceptions by default. Regardless of the API, **invalid input known to the client** should be rejected before hitting the network rather than relying on partner responses to catch it.

## 9. Parameters Outside Queries Also Need Rules

### 9.1. Path Variables

Paths typically identify resources: `/tenants/{tenantId}/orders/{orderId}`. Required IDs must never fall back to `default-id`. Validate domain, length, character set, UUID format (if required by contract), and ensure the URI builder treats each **path segment** as data. Be especially careful with `/`, `..`, pre-percent-encoded characters, or proxy layers that decode differently.

### 9.2. Headers

`Accept: application/json` can be a valid default when the client supports only JSON. `Content-Type` should reflect the **body actually sent**, not be defaulted to `Content-Type: application/json` on bodyless GETs. Auth headers come from a trusted credential provider and appropriate scope; never use a “default token” to mask missing credentials.

User-controlled headers require validation of names, values, lengths, and newline characters; HTTP libraries usually reject CRLF, yet business allowlists are still needed. For `Idempotency-Key` headers on writes, the contract must define generation, scope of reuse across retries, and validity window.

### 9.3. Request Body

Applying defaults to bodies can alter `POST`, `PUT`, or `PATCH` semantics. For instance, in PATCH, an omitted field may mean “leave unchanged” while a `null` field means “clear value”. Do not apply defaults and serialize every field if the contract relies on this distinction.

### 9.4. Configuration and Network Access

**Base URLs are not free-form parameters**: they must come from controlled configuration, validated for scheme and allowlisted hosts matching integration needs. Letting callers specify arbitrary endpoints creates **SSRF** risk (HTTP requests targeting internal networks or metadata endpoints). Query validation and percent-encoding do not solve SSRF.

When upstreams must remain fixed, never take hostnames, ports, or full URLs from `tenantId` or query parameters. Also review HTTP client redirect policies: an allowed initial URL can still redirect to a disallowed destination without extra checks.

## 10. Fail Fast, Retries, Logging, and Observability

A parameter error such as `size=-1` is **deterministic** and **cannot be fixed by retrying**. It differs from network timeouts, TLS handshake failures, or transient HTTP 503 responses.

| Event | Appropriate client reaction |
| --- | --- |
| `tenantId` missing/invalid | Return validation error; **do not send request**, do not retry |
| `size=200` when max is 100 | Return validation error; **do not silently clamp to 100** unless contract specifies clamping |
| `from > to` | Return cross-field error before I/O |
| Valid request, server returns 400 | Review contract, request mapping, and encoding; do not blindly retry |
| Valid request, server returns 429 or 503 | Consider `Retry-After`, backoff, jitter, deadline, and idempotency |
| Connect/response timeout | Distinguish network error from operation semantics; request may have reached server |

For observability, count `client_validation_rejected_total` by **error code and parameter name**; never attach raw user values as metric labels. DEBUG logs may record **URI template**, failing field name, and correlation ID; avoid logging queries with emails, tokens, sensitive keywords, or bearer credentials. Never place access tokens/API keys in query strings when proper header mechanisms exist.

Capping `size` is also resource control: a request trying to fetch millions of records spikes latency, bandwidth, and memory, impacting pools and retries. Validation works alongside **timeouts, max in-flight requests, retry budgets, and connection management** to protect both the integrating app and partner service.

## 11. Testing Pre-Send Rules

Separate **pure unit tests for normalize/validate** from **integration tests observing the sent URI**. Invalid-parameter tests must prove **the transport is never invoked**, in addition to asserting the exception.

| Input | Expected outcome | What to verify |
| --- | --- | --- |
| `page=null, size=null, sort=null` | Valid | URI has `page=1`, `size=20`, and default `sort` |
| `page=0` or `page=-2` | Rejected | No HTTP request emitted |
| `size=1`, `size=100` | Valid | Boundary values preserved |
| `size=0`, `size=101` | Rejected | Not silently replaced with defaults |
| `status=null` | Valid | Key `status` omitted |
| `status=" paid "` | Valid | `status=PAID` |
| `status=""`, `sort="random"` | Rejected | No HTTP request emitted |
| `keyword="a&b + c"` | Valid | After decode, server receives **one** exact keyword value |
| `keyword` whitespace-only | Rejected | Not turned into an empty query parameter |
| `tenantId="a/b"` or `".."` | Rejected | User cannot alter path structure |
| `from` present without `to` | Rejected | No implicit timestamp invented |
| `from=2026-01-01, to=2026-01-31` | Valid | 31-day inclusive window |
| `from=2026-01-01, to=2026-02-01` | Rejected | Exceeds 31 inclusive days |
| `keyword` with control chars or > 80 code points | Rejected | Not sent or leaked to logs |

### 11.1. Network-Free Unit Tests

JUnit 5 example:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class OrderFiltersTest {
    @Test
    void defaultsApplyOnlyToMissingValues() {
        var raw = new OrderFilters.RawOrderFilter(
                "acme_01", null, null, null, null, null, null, null);

        var value = OrderFilters.normalizeAndValidate(raw);
        assertEquals(1, value.page());
        assertEquals(20, value.size());
        assertEquals("createdAt:desc", value.sort());
        assertNull(value.status());
    }

    @Test
    void invalidPageFailsBeforeHttp() {
        var raw = new OrderFilters.RawOrderFilter(
                "acme_01", 0, null, null, null, null, null, null);

        assertThrows(IllegalArgumentException.class,
                () -> OrderFilters.normalizeAndValidate(raw));
    }
}
~~~

### 11.2. Integration Tests with a Controlled HTTP Server

Use WireMock, MockWebServer, or a local test server to capture actual requests, then verify:

1. Path contains the exact tenant ID without splitting into extra segments.
2. Query contains the exact keys/values, omitting `status`/`keyword` when absent.
3. `keyword="a&b"` decodes on the server as a single value `a&b`.
4. Zero requests occur when validation throws.
5. The same validated data produces equivalent requests across JDK HttpClient, RestClient, and WebClient.

When testing URIs, distinguish **the encoded URI on the wire** from **the decoded values on the server**. Do not assert raw query strings rigidly if query order is outside the contract; conversely, for signed APIs compare the exact canonical representation required by the spec.

## 12. Common Mistakes

**“Missing and empty mean the same thing.”** True only if the contract states so; in many APIs, `?status=` means something different from omitting `status`.

**“If the user passes a bad value, just use the default.”** Silently turning `size=1000` into 20 hides caller bugs and produces surprising results. Defaults apply to **unsupplied** values.

**“Once encoded, no validation is needed.”** Encoding ensures valid URI syntax, not that the caller is authorized for a tenant or that `size` is within bounds.

**“Calling `URLEncoder.encode()` on each URL piece is enough.”** `URLEncoder` applies `application/x-www-form-urlencoded` rules (spaces become `+`), not general encoding for whole paths, URIs, or query templates. Use context-appropriate URI builders and verify actual output.

**“The client already validated, so the server doesn't need to.”** Any client can have bugs or be bypassed. Servers must independently verify bounds, permissions, types, and domains.

**“Testing happy-path responses is enough.”** Even a seemingly successful request can emit a malformed URI if encoding is wrong. Inspect the actual outgoing request, plus verify **no request is sent** when input is invalid.

## 13. Practical Exercise

You must implement a partner order-lookup request following the contract in Section 4.

1. Implement `normalizeAndValidate()` following the pattern, adding a `Boolean` filter `includeArchived` with default `false`; decide whether it is always sent in the query or emitted only when specified by the caller.
2. Use `UriComponentsBuilder` to build a safe URI supporting keyword `"cà phê + trà & bánh"` so the server decodes it intact.
3. Block all requests with `tenantId="a/b"`, `page=0`, `size=101`, or `from` alone.
4. Call the same URI using JDK `HttpClient` and Spring `RestClient`; handle statuses and exceptions without altering input rules.
5. Write tests verifying defaults, boundaries, `from/to` relationship, encoding, and actual request counts on validation failures.

**Self-check questions:**

- **Question 1:** Caller passes `size=0`, default is 20. Should `size=20` be sent? **Answer:** No; under the example contract it must fail because `0` was explicitly supplied and is invalid.
- **Question 2:** `keyword` is not provided. Should `keyword=` be sent or omitted completely? **Answer:** Omit completely under the example contract; the two forms are not implicitly equivalent.
- **Question 3:** Why must `from <= to` be checked after validating each date? **Answer:** Two dates may be individually valid yet form an inverted or oversized range when combined.
- **Question 4:** Why avoid concatenating `"?keyword=" + input`? **Answer:** URI-significant characters such as `&`, `+`, `#`, and `%` can corrupt structure or values; use a component-aware builder instead.

> **Remember:** Apply defaults only when permitted by the contract and **no value was provided** by the caller. Validate individual parameters and cross-field relationships, then use a URI builder to encode before sending HTTP. Clients validate early to produce predictable requests; servers must still validate independently.
