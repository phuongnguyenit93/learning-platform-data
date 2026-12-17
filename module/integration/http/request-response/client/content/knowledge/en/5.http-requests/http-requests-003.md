# Default Headers, Per-Request Headers, and Multi-Value Fields

## 1. Context and Learning Objectives

When an application calls an HTTP API, the URI and method specify **which resource and operation are being requested**, while **HTTP headers** provide additional information for both sides to understand and process the call: data format, preferred language, authentication details, correlation IDs, update preconditions, or caching policies.

In the **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`** module, an HTTP client is designed for reliable service integration—from URIs, methods, headers, and responses to authentication, timeouts, retries, connection management, observability, and testing abnormal network scenarios. This lesson belongs to the **HTTP Requests** chapter and focuses on three decisions that frequently cause implementation bugs:

1. Which headers should be configured as **client defaults**?
2. Which headers must be set **per request**, and when should a value override an earlier one?
3. If a header has **multiple values**, should you send multiple field lines or a comma-separated string, and when must you never merge them?

After this lesson, you will be able to distinguish default headers from per-request headers; understand **append** versus **replace** operations accurately; construct headers with JDK `HttpClient`, Spring `RestClient`, and `WebClient`; handle multi-value responses; prevent token leakage across calls; and design tests at the HTTP boundary.

## 2. How Are HTTP Headers Represented?

Example HTTP/1.1 inventory query request:

```http
GET /v1/stocks/SKU-42 HTTP/1.1
Host: inventory.example.com
Accept: application/json
Accept-Language: vi-VN, en-US;q=0.7
Authorization: Bearer <access-token>
X-Client-Name: order-service
X-Request-ID: req-8fa3

```

Each **field line** in HTTP/1.1 has a header name, a colon, and a value. Many libraries provide a data model similar to `Map<String, List<String>>` because a name can appear multiple times. However, **having multiple entries in a map does not mean every header has list semantics**.

Key characteristics:

- **Header names are case-insensitive:** `Accept`, `accept`, and `ACCEPT` refer to the same field. Do not build two separate handling paths just because of casing differences.
- **Values have field-specific syntax:** `Accept-Language` is a list of choices; `Authorization` expresses authentication credentials, typically a single value; `Set-Cookie` in responses has special rules.
- **Order of multiple values can carry meaning:** for instance, in some list-based headers, ordering and weights can affect content negotiation.
- **Headers do not replace the body:** `Content-Type: application/json` only describes the format of the content being sent; the JSON still resides in the body, not in a header.
- **Headers exist in both requests and responses:** the same field mechanism serves different purposes and constraints; for example, `Authorization` is a request field whereas `Set-Cookie` is commonly a response field.

In HTTP/2 and HTTP/3, wire encoding differs from HTTP/1.1, but applications still work with named fields and values. HTTP/2 requires regular field names to be lowercase on the wire; the library handles the conversion. Pseudo-headers such as `:method`, `:scheme`, `:authority`, and `:path` are part of the protocol syntax and **are not arbitrary headers for applications to add via regular APIs**.

## 3. Distinguishing Three Header Configuration Scopes

| Scope | Appropriate Content | Examples | Risk If Placed Wrong |
| --- | --- | --- | --- |
| **Client default** | Stable values shared across requests to a given API | `Accept: application/json`, `X-Client-Name: order-service` | Overly broad defaults cause other APIs to receive unintended headers or shadow endpoint requirements |
| **Per-request** | Values tied to a user, transaction, endpoint, or invocation time | `Authorization`, `X-Request-ID`, `If-Match`, `Idempotency-Key` | Accidentally reusing another request's token, correlation ID, or precondition |
| **Transport-managed** | Fields reflecting the connection, actual payload, or HTTP version | `Host`/`:authority`, `Content-Length`, certain connection-related fields | Setting them manually with wrong values causes invalid requests or rejection by proxies/servers |

**Default headers** avoid repeating configuration across dozens of calls to the same API. **Per-request headers** ensure each request carries its exact identity, context, and policy. Exact precedence when two sources set the same header name depends on the **API and configuration of the library in use**.

Example of an Order service calling an Inventory API:

- Every call expects JSON → configure `Accept: application/json` as a default.
- Every call has its own request ID for tracing → set `X-Request-ID` per request.
- Each user or token issuance has a different Bearer value → attach `Authorization` at send time via the credential provider.
- An update endpoint uses ETags → attach `If-Match` only to the corresponding update request.

Do not treat default configuration as "global for every server." A client dedicated to the Inventory API may reasonably have different defaults from a client dedicated to the Payment API.

## 4. Add a Value or Replace a Value?

Imagine a request builder already has:

```http
Accept-Language: vi-VN
```

The application performs two kinds of operations:

| Operation | Meaning | Logical Result |
| --- | --- | --- |
| **Add / append** | Adds a value to an existing header name | `Accept-Language` has two values: `vi-VN` and `en-US;q=0.7` |
| **Set / replace** | Resets the header name to a new value or new list | Only the new value remains for `Accept-Language` |

Some libraries distinguish these clearly by API name: in JDK `HttpRequest.Builder`, `header(name, value)` **adds** a value whereas `setHeader(name, value)` **replaces** existing values for that name on the builder. In Spring `HttpHeaders`, `add(name, value)` appends a value, while `set(name, value)` replaces the value.

**Do not assume "calling `header()` a second time overwrites."** Behavior must be verified in the respective API documentation. When exactly one value is needed for `Authorization` or `X-Request-ID`, **set/replace** communicates intent more clearly than add.

### 4.1. Do Requests Override Default Headers?

In Spring `RestClient.Builder.defaultHeader(...)` and `WebClient.Builder.defaultHeader(...)`, defaults are applied **when the request does not already contain a header of the same name**. If the request has set that header, the request's value takes precedence under the builder's default behavior.

Example:

```text
Client default: Accept = application/json
Request A:      does not set Accept
  => A uses default application/json

Request B:      Accept = application/problem+json
  => B uses its per-request Accept
```

If you write a custom interceptor/filter to add "default headers," ordering and override behavior may differ. Therefore, choose **a single owner for the policy**, avoiding setting the same header both in the builder and redundantly in an interceptor or filter where they can conflict.

## 5. Multi-Value Headers Do Not Mean Always Joining with Commas

Under HTTP semantics, some fields are defined with **list syntax**. When needed, multiple field lines with the same name can be combined according to that field's syntax, typically with commas **preserving the order of values**.

For example, `Accept-Language` allows multiple choices:

```http
Accept-Language: vi-VN
Accept-Language: en-US;q=0.7
```

In terms of list content, an equivalent representation is typically:

```http
Accept-Language: vi-VN, en-US;q=0.7
```

In this example, `q=0.7` is a lower preference weight than the default for `vi-VN`. However, **do not apply the comma rule to arbitrary fields**. Always check the syntax defined by the HTTP specification or API contract for that field name.

| Header | Can It Have Multiple Values? | Correct Interpretation |
| --- | --- | --- |
| `Accept` | Yes, via list syntax | Multiple media ranges; can be expressed on one field line separated by commas |
| `Accept-Language` | Yes, via list syntax | Multiple language tags and weights |
| `Cache-Control` | Can have multiple directives | Can be expressed as a comma-separated list of directives per field syntax |
| `Authorization` | Should not supply multiple independent credentials on the same request | Pick one scheme/value per contract; do not join tokens with commas |
| `Content-Type` | Normally a single media type describing the body | Do not turn two different data types into an arbitrary list |
| `Set-Cookie` (response) | Can appear as multiple field lines | **Keep each field line separate; do not merge into a single comma-separated string** |
| `Cookie` (request) | Dedicated syntax for cookie pairs | Cookie-pairs are normally semicolon-separated; do not use commas yourself |
| Custom header `X-...` | Depends on API contract | Must define what sending one line, multiple lines, or a list means |

**Why is `Set-Cookie` special?** Each field line carries one cookie with its attributes; an `Expires` value can contain a comma inside the date. If `Set-Cookie` fields are naively joined with `,`, the client can break cookie parsing.

Response example:

```http
HTTP/1.1 200 OK
Set-Cookie: sid=abc; Path=/; Secure; HttpOnly
Set-Cookie: theme=dark; Path=/; SameSite=Lax
```

These are **two `Set-Cookie` field lines**, not an invitation to concatenate them into `Set-Cookie: sid=abc; ..., theme=dark; ...`. Use a cookie jar or dedicated cookie manager if the application truly needs to store and resend cookies.

### 5.1. A Comma-Containing String Is Not Necessarily a Simple List

Even for list-based fields, a value can contain quoted strings or other syntactic constructs. Therefore, **do not parse every header using `value.split(",")`**. Use a parser appropriate to the field type when interpreting semantics. Also, a library's `getFirst(...)` or `firstValue(...)` typically returns **the first field line's value**, not necessarily the first parsed list item.

## 6. JDK `HttpClient`: Headers Live on Each `HttpRequest`

Since Java 11, `java.net.http.HttpClient` is created and reused to manage connections, connect timeouts, and dispatch behavior. **JDK `HttpClient.Builder` has no `defaultHeader(...)` API equivalent to Spring's**. Headers are normally configured on each `HttpRequest.Builder`; if multiple requests share values, the application creates a factory/helper to apply headers consistently.

Java 11+ example:

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.List;

public final class InventoryHttpGateway {
    private static final HttpClient CLIENT = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

    private static HttpRequest.Builder newRequest(URI uri) {
        // Simulates default headers for this adapter.
        return HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .header("X-Client-Name", "order-service");
    }

    public static HttpRequest createRequest(String token, String requestId) {
        return newRequest(URI.create(
                "https://inventory.example.com/v1/stocks/SKU-42"))
                .GET()
                .header("Accept-Language", "vi-VN")
                .header("Accept-Language", "en-US;q=0.7")
                .setHeader("Authorization", "Bearer " + token)
                .setHeader("X-Request-ID", requestId)
                .build();
    }

    public static void main(String[] args)
            throws IOException, InterruptedException {
        // Token/request ID are illustrative values only.
        HttpRequest request = createRequest("demo-token", "req-8fa3");
        List<String> languages =
                request.headers().allValues("Accept-Language");
        System.out.println("Language field values: " + languages);

        // Send only when a real endpoint is configured.
        // HttpResponse<String> response = CLIENT.send(
        //         request, HttpResponse.BodyHandlers.ofString());
    }
}
```

`inventory.example.com` is an illustrative host. Points to observe:

- `newRequest(...)` represents an **adapter-level default convention**, not a built-in default mechanism on the JDK client.
- Calling `header("Accept-Language", ...)` twice **appends two values** under the same name in the builder.
- Calling `setHeader("Authorization", ...)` and `setHeader("X-Request-ID", ...)` **replaces any prior values** with the same name if already set.
- `HttpRequest.headers().allValues(...)` returns the values attached to a header name on the request; **it is not a semantic parser for list elements**.
- To replace the factory's default `Accept` for a special endpoint, call `setHeader("Accept", "application/problem+json")` on the builder before `build()`.

When calling a real API, configure URIs/timeouts, and inspect response statuses and network errors separately. **Do not print all of `request.headers()` in logs** because it may contain tokens.

## 7. Spring `RestClient`: Defaults on the Builder, Details on the Request

In synchronous Spring MVC applications, `RestClient` (Spring Framework 6.1+) supports configuring default headers via `RestClient.Builder.defaultHeader(...)`. When calling an endpoint, you continue setting request-specific values using `header(...)` or customizing `HttpHeaders` via `headers(...)`.

Example:

```java
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public final class StockClient {
    private final RestClient client = RestClient.builder()
            .baseUrl("https://inventory.example.com")
            .defaultHeader(HttpHeaders.ACCEPT,
                    MediaType.APPLICATION_JSON_VALUE)
            .defaultHeader("X-Client-Name", "order-service")
            .build();

    public Stock fetch(String token, String requestId) {
        return client.get()
                .uri("/v1/stocks/{sku}", "SKU-42")
                .headers(headers -> {
                    // Per-request: dedicated token and request ID.
                    headers.setBearerAuth(token);
                    headers.set("X-Request-ID", requestId);

                    // A list-style field with multiple values.
                    headers.add(HttpHeaders.ACCEPT_LANGUAGE, "vi-VN");
                    headers.add(HttpHeaders.ACCEPT_LANGUAGE, "en-US;q=0.7");
                })
                .retrieve()
                .body(Stock.class);
    }

    public record Stock(String sku, int available) {}
}
```

The `RestClient` instance is reused, while per-request headers are applied when building the call. Spring can convert JSON into `Stock` via an appropriate message converter. `retrieve()` by default treats 4xx/5xx statuses as errors under Spring's mechanism; that is a separate concern from how headers are constructed.

Inside `headers(headers -> ...)`, Spring's `HttpHeaders` offers these operations:

| Operation | Effect | Example |
| --- | --- | --- |
| `headers.add(name, value)` | Appends a value to an existing name | Two `Accept-Language` options |
| `headers.set(name, value)` | Replaces with a new value | `X-Request-ID` |
| `headers.setBearerAuth(token)` | Sets `Authorization: Bearer ...` | Current call's token |
| `headers.get(name)` | Returns the stored list of string values | Inspecting header data |
| `headers.getFirst(name)` | Returns the first string value if present | Single-value header per contract |

If only this endpoint expects a different accepted content type, use `.accept(MediaType.APPLICATION_XML)` on the request to set a specific `Accept`. Because the request already has `Accept`, the builder's default value is not added via the `defaultHeader` mechanism. Each endpoint must specify the exact representation the server supports.

## 8. Spring `WebClient`: Applying the Same Principles in a Reactive Pipeline

`WebClient` fits Spring WebFlux codebases and composing responses with `Mono`/`Flux`. It also provides `WebClient.Builder.defaultHeader(...)` and allows customizing headers per request.

```java
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class ReactiveStockClient {
    private final WebClient client = WebClient.builder()
            .baseUrl("https://inventory.example.com")
            .defaultHeader(HttpHeaders.ACCEPT,
                    MediaType.APPLICATION_JSON_VALUE)
            .defaultHeader("X-Client-Name", "order-service")
            .build();

    public Mono<Stock> fetch(String token, String requestId) {
        return client.get()
                .uri("/v1/stocks/{sku}", "SKU-42")
                .headers(headers -> {
                    headers.setBearerAuth(token);
                    headers.set("X-Request-ID", requestId);
                    headers.add(HttpHeaders.ACCEPT_LANGUAGE, "vi-VN");
                    headers.add(HttpHeaders.ACCEPT_LANGUAGE, "en-US;q=0.7");
                })
                .retrieve()
                .bodyToMono(Stock.class);
    }

    public record Stock(String sku, int available) {}
}
```

Passing the token into `fetch(...)` shows that the token belongs to the **request context**, not frozen when building the client. If tokens are fetched asynchronously, design an appropriate filter or pipeline; do not block the event loop just to obtain a token. Also do not manually call `subscribe()` inside a service to fire a request and sever its lifecycle from the caller: normally return `Mono<Stock>` for the caller/framework to orchestrate.

As with `RestClient`, default headers are only applied when the request has not set that name. In systems using an `ExchangeFilterFunction` to attach authentication/tracing, align on **a single responsible owner** and filter ordering to avoid accidentally overwriting headers supplied by the caller.

## 9. When to Use `header(...)` vs `set(...)`?

A useful rule of thumb is to **check the semantics of the header name before choosing the API**:

- For **single-value fields per contract**, use the appropriate set/replace operation so values do not accumulate across layers. Common examples are `Authorization`, `X-Request-ID`, `Idempotency-Key`, and `If-Match`.
- For **list-based fields**, append items when allowed by the contract; consider building a clearly formatted list string or multiple values through the library API. Do not depend on the network preserving separate lines vs merging them when the field's semantics allow both.
- For **headers managed by the library/transport**, avoid setting them manually. For instance, forcing a `Content-Length` that disagrees with the actual body causes transmission errors; manipulating `Host`/`:authority` also carries specific rules.
- For **middleware-generated headers**, define one clear policy: if the caller already passes a valid correlation ID, does the system preserve it or regenerate it? Avoid adding it both in a controller and in an interceptor, which creates duplicate IDs.

### 9.1. Example: Distinguishing `Accept` from `Content-Type`

`Accept` states the **response format the client expects**. `Content-Type` states the **format of the body being sent**.

```http
POST /v1/orders HTTP/1.1
Host: orders.example.com
Accept: application/json
Content-Type: application/json

{"sku":"SKU-42","quantity":2}
```

On a `GET` call without a body, setting `Content-Type: application/json` is normally unnecessary; it can mislead readers or some integration components about the request's intent. `Accept`, on the other hand, is useful for negotiating responses on both `GET` and `POST`.

In Spring, `contentType(MediaType.APPLICATION_JSON)` should be set when sending an appropriate JSON body, whereas `accept(MediaType.APPLICATION_JSON)` selects the response format. JDK `HttpClient` requires constructing the body and setting headers as needed by the server; the library handles framing and length headers automatically.

### 9.2. `Idempotency-Key` Is Not a Default Value

If a payment API supports `Idempotency-Key`, the key is bound to **one specific business operation**. When retrying *that same operation*, the same key must be reused per the server contract; a new payment operation needs a different key. Setting one shared key as a default header for every request is wrong even when the HTTP client succeeds in sending it.

Similarly, `If-Match` must use the ETag of the resource being updated; never share one ETag across different resources.

## 10. Which Headers Should Be Left to the Transport?

Certain headers depend directly on how the client transmits content and the HTTP version; applications should prefer high-level APIs and let the transport generate the corresponding fields.

| Field | Reason for Caution |
| --- | --- |
| `Host` / `:authority` | Expresses the request target; derived from the URI, subject to HTTP version and proxy rules |
| `Content-Length` | Must match the exact body byte count on the wire; libraries usually determine framing |
| `Transfer-Encoding` | Tied to HTTP/1.1 transfer rules; must not be used arbitrarily in HTTP/2 |
| `Connection`, `Keep-Alive`, `Upgrade` | Connection/hop-by-hop related; HTTP/2 and HTTP/3 forbid connection-specific fields as used in HTTP/1.1 |
| `Accept-Encoding` | Relates to response compression; verify whether the client/connector automatically decompresses and manages the header |
| `Cookie` / `Set-Cookie` | Governed by dedicated cookie rules; manage via a cookie store when needed rather than manual string concatenation |

Many libraries reject or restrict certain **restricted headers**. For instance, JDK `HttpRequest.Builder` can throw `IllegalArgumentException` if an application tries to set a disallowed field. Do not attempt to bypass these checks unless truly resolving a thoroughly evaluated compatibility requirement.

With HTTP/2 and HTTP/3, wire header field names follow specific rules and pseudo-headers must not be treated like regular headers. The application's job is to supply accurate **HTTP semantics**, while the library and connector handle protocol-level representation.

## 11. Security: Tokens, Input Validation, and Cross-Request Leakage

Headers can carry highly sensitive information:

- `Authorization: Bearer ...` or Basic Authentication credentials;
- `Cookie`, `Set-Cookie`, `Proxy-Authorization`;
- API keys placed in custom headers;
- Certain identity headers, user attributes, or trace baggage containing personal data.

**Never log the entire set of headers.** When diagnostics are needed, log only an allowlisted set of fields and mask sensitive values completely or partially according to policy. Metrics should record **normalized API route names**, statuses, and durations; never use tokens or request IDs as unbounded-cardinality metric labels.

### 11.1. Never Store User Tokens in Shared Mutable Default Headers

Reusing a single client across many requests is good practice for connection management. However, **never mutate a shared header map whenever a new user arrives**:

```text
Request A: sets Authorization = token-A
Request B: sets Authorization = token-B on the same mutable map
Request A: dispatches later and accidentally carries token-B
```

Instead, keep the client or factory **stably configured** and build new requests with each call's own token and request ID. If the system uses machine tokens issued to the application that require refresh, use a safe just-in-time token provider rather than assuming tokens stay valid forever.

### 11.2. Preventing Control-Character Injection in Headers

If a header includes user-supplied data, never concatenate strings containing `\r` or `\n` into HTTP lines. **CRLF/header injection** vulnerabilities can alter field boundaries in unsafe clients or proxies. Modern builders generally check for invalid characters; applications must still constrain content, length, and allowed values for fields such as request IDs or tenant names.

For example, an `X-Request-ID` generated by the client in a defined format is safer and more consistent than accepting arbitrary strings from untrusted sources. If forwarding an external ID, validate it before use.

### 11.3. Redirects and Credential Forwarding

If an HTTP client follows a redirect to a different host, the policy for forwarding `Authorization` and cookies must be reviewed carefully. Never design an interceptor that blindly attaches API A's token to **every** redirected URL. Credentials must be scoped to authorized targets; libraries may have built-in filtering, but that is no reason to skip testing redirect flows.

## 12. Headers for Observability and Tracing

In multi-service integrations, headers carry the context of a single transaction:

```mermaid
sequenceDiagram
    participant Client as Order Application
    participant API as Inventory API
    participant Logger as Log / Trace
    Client->>API: GET /v1/stocks/SKU-42
    Note over Client,API: X-Request-ID: req-8fa3
    API-->>Client: 200 OK
    Client->>Logger: Record status, latency, request ID
```

Systems may use `X-Request-ID` per internal contract, or **W3C Trace Context** headers such as `traceparent` and `tracestate` when compatible tracing tools are present. The `baggage` header can also be propagated per related standards, provided size and sensitive data are controlled.

Let a single instrumentation/tracing component generate and propagate context rather than having both business code and filters inject the same header. On retries, decide whether the correlation ID stays constant for the logical operation while adding per-attempt IDs for full observability; **never reuse a global request ID across unrelated calls**.

Observability headers do not replace timeouts or retries. They only answer: where did the request go, what status did it return, how long did it take, and was it retried?

## 13. Reading Multiple Values from a Response

When receiving an HTTP response, an application may need to read repeated fields. With the JDK:

```java
HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());

List<String> cacheControls =
        response.headers().allValues("Cache-Control");
List<String> setCookies =
        response.headers().allValues("Set-Cookie");

// Do not join setCookies with commas.
```

This snippet assumes `client` and `request` were already created. `allValues(...)` returns the list of string values per stored field line. If a server sends `Cache-Control: private, max-age=60` on **one** line, the list may contain **a single string** with a comma; it is not two pre-parsed strings. For `Set-Cookie`, keep values separate or use a dedicated cookie handler.

In Spring, `HttpHeaders.get(name)` can return a list of strings, whereas `getFirst(name)` only takes the first value. When handling a header with its own syntax, **do not treat `getFirst` as a complete parser**. Proxy layers can merge list-style fields, so tests should check semantic meaning rather than tying assertions to one wire representation when the specification permits several.

## 14. Testing Headers at the HTTP Boundary

Pure unit tests asserting that `headers.add(...)` was called are not enough to prove the actual request is right. Use a **local HTTP test server** capable of recording the method, URI, headers, and body of the request, and returning explicitly configured responses. Important scenarios:

| Scenario | Setup | Expectation |
| --- | --- | --- |
| Default header applied | Client defaults `Accept: application/json`, request omits `Accept` | Server receives the right `Accept` |
| Request header overrides default | Request sets `Accept: application/xml` | Server sees the request-specific value, not improperly merged with the default |
| Single-value header | Two layers both attempt to set `X-Request-ID` | Only one final ID per policy |
| Multi-value header | `Accept-Language` with `vi-VN` and `en-US;q=0.7` | Server interprets both choices and weights accurately |
| Tokens do not mix across requests | Send sequential or concurrent requests A/B with different tokens | Each request carries only its own credential |
| Response with multiple `Set-Cookie` lines | Test server returns two field lines | Client does not merge them into one broken cookie |
| Body handling | JSON POST, bodyless GET | Appropriate `Content-Type` on POST; GET has no unnecessary body/content type |
| Invalid header | Request ID contains CR/LF or exceeds limit | Rejected/sanitized per policy, does not inject extra fields |
| Redirect | API redirects to another host | Token is not leaked to an unauthorized target |
| Tracing and logging | Logging/tracing enabled | Correlation ID and timing present; tokens and sensitive data absent from logs |

Details to verify:

1. **Case-insensitive header names:** intentionally read `accept-language` when the sender used `Accept-Language` to confirm library APIs behave properly.
2. **Do not hardcode wire line count for list-style fields:** proxies or transports may validly merge them; verify semantics and the values the server receives.
3. **Check for conflicting configuration bugs:** test with an interceptor/filter that also sets `Authorization` or `X-Request-ID` to catch duplicate headers before production.
4. **Test abnormal network paths** combined with timeouts/retries: each attempt must carry up-to-date headers and must not generate a new idempotency key for the same retried operation.
5. **Do not use live external APIs as basic unit tests:** test servers ensure accuracy and repeatability; integration tests with partners validate contracts against real environments.

## 15. Example Adapter Design with Clear Responsibilities

An HTTP adapter can divide responsibilities as follows:

```mermaid
flowchart LR
    S["Business service"] --> F["Request factory / adapter"]
    F --> C["Reused HTTP client"]
    C --> A["Partner API"]
    P["Default headers: Accept, X-Client-Name"] --> F
    R["Per-request: Authorization, Request-ID, ETag"] --> F
    A --> X["Response: status, headers, body"]
    X --> S
```

In this design:

- The **request factory** holds common rules while accepting per-call parameters.
- The **HTTP client** is reused to manage connections and transport settings, avoiding repeated recreation.
- **Authentication/tracing** has a single responsible owner; per-request data is never stored in a shared map that can be overwritten across threads.
- The **response mapper** interprets statuses, bodies, and key headers per contract; for example, reading `Retry-After` on `429`/`503` or reading `ETag` for conditional updates.

A realistic scenario: the Order service calls Inventory via `GET` and receives `200` along with an ETag. To update that resource, the application constructs a `PUT` request with `If-Match` equal to **that specific resource's** ETag. `If-Match` is a per-request header, not a default header. If the server returns `412 Precondition Failed`, the application handles the version conflict; blindly adding retries or reusing another ETag can corrupt data correctness.

## 16. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Headers with different casing are two different headers." | HTTP field names are case-insensitive. |
| "A second `header()` call always overwrites the first." | Depends on the API; in JDK `HttpRequest.Builder`, `header` appends while `setHeader` replaces. |
| "All multi-value headers can be joined with commas." | Only combine when field syntax permits; `Set-Cookie` must stay separate. |
| "`getFirst` reads every item in a list header." | It retrieves the first stored value; list parsing must be handled separately. |
| "Tokens make good default headers on a shared client." | Tokens varying by user/context must be attached safely per request. |
| "A GET receiving JSON needs `Content-Type: application/json`." | `Accept` describes the desired response; `Content-Type` describes the request body being sent. |
| "Setting `Content-Length` manually makes the client more accurate." | The transport must compute framing from the actual body, especially for streaming and HTTP/2. |
| "Logging all headers is helpful and harmless." | It can expose Bearer tokens, cookies, API keys, and sensitive data. |
| "Retrying just means resending the request with any headers." | Credentials, tracing, and idempotency keys must follow the policy of the specific operation. |

## 17. Summary

**Default headers** belong to stable policies for a client/API; **per-request headers** carry identity, transaction context, and call-specific preconditions; and **multi-value headers** must be constructed and read according to each field's syntax. Header names are case-insensitive, yet value semantics cannot be inferred by counting lines or splitting every string on commas.

With **JDK `HttpClient`**, create an `HttpRequest.Builder` and use `header` to append and `setHeader` to replace; build a request factory if you want default headers. With **Spring `RestClient` and `WebClient`**, set shared configuration via `defaultHeader`, set call-specific values per request, and use `HttpHeaders.add/set` appropriately. For a reliable integration client, you must also control credentials, tracing, transport-managed headers, retries, load limits, and test results against an HTTP test server.
