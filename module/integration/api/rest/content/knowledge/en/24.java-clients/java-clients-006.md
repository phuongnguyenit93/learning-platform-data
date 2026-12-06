# Reading Status, Headers, Empty Content, and Problem Details

## 1. A REST client must not read only JSON

`DELETE` returns **204 No Content** with no JSON; `GET` with `If-None-Match` returns **304 Not Modified** requiring cache; `POST` returns **409 Conflict** with `application/problem+json` describing a business error. All three responses demand different handling.

Always calling `parseJson(response.body())` breaks empty-body handling and drops `ETag`/`Location`/`Retry-After`.

This lesson belongs to the **Java Clients** chapter of **INTEGRATION_API_REST**: applying resources/URIs, HTTP statuses, data contracts, caching, idempotency, OpenAPI, security, and Java/Spring testing to **read responses according to their semantics**.

You will learn to read **status → headers → body**, distinguish 0 bytes/`null`/`{}`, handle Problem Details (RFC 9457), and write tests for Java `HttpClient` and Spring `RestClient`/`WebClient`.

## 2. Three parts of a response: status → headers → content

Example of a typical response:

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/o-103
ETag: "order-v1"
Content-Type: application/json
Cache-Control: private, no-store

{"id":"o-103","status":"CREATED"}
~~~

The client should process it in order:

~~~mermaid
flowchart TD
    R["Receive HTTP response"] --> S["Read original status"]
    S --> H["Read relevant headers"]
    H --> D{"Can have a body per HTTP semantics?"}
    D -->|No: HEAD/1xx/204/304...| N["Do not deserialize JSON"]
    D -->|Possible| L{"Does body actually have bytes?"}
    L -->|No| E["Handle empty per contract"]
    L -->|Yes| T{"What is Content-Type?"}
    T -->|application/problem+json| P["Parse Problem Details"]
    T -->|application/json| J["Parse DTO when status permits"]
    T -->|Other/invalid| F["Protocol error or safe fallback"]
~~~

**Status determines semantics**, headers provide metadata, and the body is read only per status/contract. `Content-Length` may be absent or affected by transfer/content encoding; a JSON `status` field never overrides the HTTP status line.

### 2.1. Responses that carry no content

Per HTTP Semantics (RFC 9110), **1xx, 204, and 304 have no response content**; responses to **HEAD also have no content**. `205 Reset Content` likewise must not generate content per that status code's definition.

| Scenario | What the client should understand | What not to do |
|---|---|---|
| `HEAD /files/f-9` → **200** | Headers describe the corresponding representation, **no body** | Deserialize `FileDto` |
| `DELETE /orders/o-42` → **204** | Operation succeeded, **no body** | Treat empty JSON as a broken server |
| `PUT` → **205** | Succeeded and asks client to reset form/input state | Expect success JSON |
| `GET` with `If-None-Match` → **304** | No new representation; may reuse a valid cached entry | Return `null` as if resource is missing |
| `GET` → **200**, **0-byte** body | Valid HTTP, but **breaks contract** if a JSON object is required | Fabricate a default DTO |
| `GET` → **200**, body `null` | **Four JSON characters**, a valid JSON value | Equate with 0 bytes |
| `GET` → **200**, body `{}` | Empty JSON object, distinct from `null` | Treat as no content |

On **204**, the server may return metadata headers like `ETag` after an update; preserve those headers. On **304**, use a cached representation **only if stored by the client and verified for the exact cache key/variant**; if the client lacks a matching cache entry, perform an unconditional GET per policy.

### 2.2. Classifying statuses without losing business meaning

| Status | What the client should do |
|---|---|
| **200 OK** | Read representation by media type; for JSON GET, expect object/array matching schema |
| **201 Created** | Read `Location` for the new resource URI; body may be present or empty per contract |
| **202 Accepted** | Follow the job/operation URI; **do not conclude business work is complete** |
| **204 No Content** | Succeeded with no body; return a `Completed`/`void`-like result |
| **206 Partial Content** | Handle `Content-Range`/multipart per download contract, **never treat as complete JSON** |
| **301/302/303/307/308** | Evaluate redirect policy; never auto-forward tokens to unfamiliar hosts |
| **304 Not Modified** | Update cache metadata and reuse valid cached representation |
| **400/422** | Invalid input/validation; inspect Problem Details if present |
| **401 Unauthorized** | Missing/expired/invalid credentials; check `WWW-Authenticate`, refresh per policy |
| **403 Forbidden** | Authenticated but lacks permission; do not retry in a loop with the same credentials |
| **404/410** | Not found or resource permanently deleted per contract |
| **409 Conflict** | State/idempotency conflict requiring business handling |
| **412/428** | HTTP precondition failed or missing; refresh `ETag`/conditions |
| **429/503** | May retry with bounds if operation is retry-safe; check `Retry-After` |
| **500/502/504** | Infrastructure/transport error; retry only when safety conditions hold |

**Do not treat every 2xx as having a DTO**: UI/workers must know when to poll a job, reload cache, re-enter data, or stop due to missing permissions.

## 3. Important headers: read selectively

Header names are **case-insensitive**; values may repeat and must be parsed according to each header's semantics.

| Header | When needed | Interpretation |
|---|---|---|
| `Content-Type` | Before deserializing content | Distinguish `application/json`, `application/problem+json`, binary, and `charset` parameters |
| `Location` | `201`, `202`, redirects | Resource URI or monitor URL; may be a relative reference |
| `ETag` | GET/HEAD/PUT, 204/304 | Validator of the selected representation; send `If-None-Match`/`If-Match` when appropriate |
| `Last-Modified` | Conditional GET | HTTP-date with coarser precision than ETag; never treat as a unique version |
| `Cache-Control`, `Vary` | Caching content | Never mix responses across tenants, bearer tokens, languages, or representations |
| `Retry-After` | 429/503, sometimes 202/redirects | Number of seconds or HTTP-date; bound practical wait time |
| `WWW-Authenticate` | 401, challenge | Authentication scheme details, not a token |
| `Content-Range` | 206/416 | Byte range; must match the `Range` request |
| `Link` | Pagination/hypermedia | URI and relation; parse per RFC, never split blindly on commas |
| `X-Request-Id`/trace ID | Error diagnostics | Correlation metadata only, never identity or authorization proof |

### 3.1. Location must be verified before making the next call

~~~http
HTTP/1.1 202 Accepted
Location: /v1/jobs/job-701
Retry-After: 3
Content-Type: application/json

{"id":"job-701","status":"QUEUED"}
~~~

`Location` may be relative; resolve it, then check **scheme/host/port** and an allowlist—never send bearer tokens or cookies to unfamiliar hosts. For **301/302/303/307/308** redirects, method/body policies differ; configure explicitly before allowing auto-follow.

### 3.2. Retry-After is not a command to retry forever

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 7
Content-Type: application/problem+json

{"type":"https://api.example.com/problems/rate-limit",
 "title":"Rate limit exceeded","status":429}
~~~

`Retry-After` is a **non-negative integer of seconds** or an **HTTP-date**. Handle clock skew, malformed values, deadlines, retry budgets, and jitter. **Never auto-retry a POST lacking guaranteed idempotency.**

### 3.3. ETag is not a JSON field

~~~http
GET /v1/orders/o-42 HTTP/1.1
If-None-Match: "order-v7"

HTTP/1.1 304 Not Modified
ETag: "order-v7"
Cache-Control: private, max-age=30
~~~

The client returns the cached JSON `order-v7` if the key and permissions are still valid, while updating metadata per cache rules. `ETag` may be a weak validator (`W/"..."`); **`If-Match` uses strong comparison**, so never use a weak ETag for optimistic write preconditions. Never assume every ETag is a content hash; generation logic belongs to the origin.

## 4. Problem Details (RFC 9457): machine-readable errors

**Problem Details** is a standardized error description format, typically sent with `Content-Type: application/problem+json`. It does not replace HTTP status. A response might look like:

~~~http
PATCH /v1/orders/o-42 HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
If-Match: "order-v7"

{"note":"Giao giờ hành chính"}

HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req-912

{
  "type":"https://api.example.com/problems/order-already-closed",
  "title":"Order cannot be changed",
  "status":409,
  "detail":"Đơn đã đóng và không thể sửa ghi chú.",
  "instance":"/v1/problems/occurrences/evt-92",
  "code":"ORDER_ALREADY_CLOSED",
  "requestId":"req-912"
}
~~~

| Field | Meaning | How the client uses it |
|---|---|---|
| `type` | **Primary identifier** of the problem type as a URI reference; defaults to `about:blank` if absent | Branch on stable ID, not descriptive text |
| `title` | Human-readable summary | Display with care; may be localized |
| `status` | Recorded HTTP code, **advisory only** | Prefer actual response status for protocol decisions |
| `detail` | Explanation for this specific occurrence | May be displayed, **never parse strings to drive logic** |
| `instance` | URI reference identifying this occurrence | Use for support/audit if policy allows |
| `code`, `invalidParams` | API-defined **extensions** | Parse only when the contract specifies exact types/structures |

`type` is the standard identifier; `code` is an extension. When the body says `"status":400` while HTTP returns `503`, **trust 503** and log contract drift. Never automatically fetch the `type` URL (risk of SSRF/data leakage).

### 4.1. Identifying the right media type and empty body

Parse Problem Details only when:

1. The response actually has body bytes.
2. `Content-Type` matches `application/problem+json`, possibly with parameters (e.g., `; charset=utf-8`), using case-insensitive media type comparison.
3. The body is a structurally valid JSON object; if fields are absent, apply RFC defaults and retain the HTTP status.

A `500` may carry gateway HTML; a `401` may have no body but include `WWW-Authenticate`. Preserve status/headers when parsing fails; `application/json` or an arbitrary `+json` media type **does not automatically prove** a payload is Problem Details.

### 4.2. Multi-field validation errors

A `422 application/problem+json` response may carry `code=VALIDATION_FAILED` and an extension `"invalidParams":[{"name":"quantity","reason":"must be at least 1"}]`. `invalidParams` is **not a standard RFC field**, so validate its structure against the API contract. `detail`/`reason` may be translated and must not be used as machine codes; avoid logging extensions containing PII.

### 4.3. Modeling outcomes by business meaning

Good client design clearly distinguishes:

~~~text
Found<Order>              // 200 + valid DTO
Created<Order>            // 201 + new URI + optional body
Accepted<Operation>       // 202 + tracking location, not yet complete
Completed                 // 204, no body
NotModified               // 304, requires matching cached representation
RemoteFailure             // non-2xx + status, headers, optional Problem Details
TransportFailure          // DNS, TLS, timeout, connection reset: NO HTTP status yet
ProtocolFailure           // status/media type/schema/body violates contract
~~~

**A transport failure does not mean the server did not process the request.** For instance, a client POST that times out after the server commits may already have created the resource. Retries must rely on idempotency keys, operation status, or reconciliation queries—never assume a network exception means "not created".

## 5. Java 17+ HttpClient: handle responses by status first

`java.net.http.HttpClient` is built into the JDK (Java 11+). The example below uses Java 17, Jackson `ObjectMapper`, and illustrative DTOs. It is a **contract-focused HTTP adapter skeleton**: imports, repository logic, retries, and wire integration are separated.

### 5.1. Result model that preserves status

~~~java
record OrderView(String id, String status, long totalAmount) {}

record RemoteProblem(
    String type, String title, String detail, String code
) {}

record ClientReply<T>(
    int status,
    Optional<T> value,
    Optional<RemoteProblem> problem,
    Optional<String> etag,
    Optional<URI> location
) {}
~~~

`ClientReply` retains metadata but allows invalid combinations (both `value` and `problem`). Production code should use **sealed outcome types**/factories enforcing invariants; this example focuses on reading HTTP.

### 5.2. Performing GET, checking headers and body

~~~java
class OrderHttpClient {
    private final HttpClient http = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
    private final ObjectMapper mapper = new ObjectMapper();

    ClientReply<OrderView> getOrder(URI uri, String bearer)
            throws IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(8))
            .header("Accept",
                "application/json, application/problem+json")
            .header("Authorization", "Bearer " + bearer)
            .GET()
            .build();

        HttpResponse<byte[]> response =
            http.send(request, HttpResponse.BodyHandlers.ofByteArray());
        int status = response.statusCode();
        byte[] bytes = response.body();
        HttpHeaders headers = response.headers();
        String type = headers.firstValue("Content-Type").orElse("");
        Optional<String> etag = headers.firstValue("ETag");
        Optional<URI> location = headers.firstValue("Location")
            .flatMap(v -> safeLocation(uri, v));

        // Do not parse responses that must carry no content.
        if (status == 204 || status == 304) {
            return new ClientReply<>(status, Optional.empty(),
                Optional.empty(), etag, location);
        }
        if (status == 200) {
            if (bytes.length == 0 || !isMediaType(type, "application/json")) {
                throw new InvalidRemoteResponseException(
                    "200 GET phải có JSON theo hợp đồng");
            }
            OrderView value;
            try {
                value = mapper.readValue(bytes, OrderView.class);
            } catch (IOException badJson) {
                throw new InvalidRemoteResponseException(
                    "HTTP 200: JSON không đúng schema OrderView");
            }
            if (value == null) {
                throw new InvalidRemoteResponseException(
                    "JSON null không phải OrderView");
            }
            return new ClientReply<>(status, Optional.of(value),
                Optional.empty(), etag, location);
        }

        Optional<RemoteProblem> problem = Optional.empty();
        if (bytes.length > 0
                && isMediaType(type, "application/problem+json")) {
            try {
                JsonNode p = mapper.readTree(bytes);
                if (p != null && p.isObject()) {
                    problem = Optional.of(new RemoteProblem(
                        p.path("type").asText("about:blank"),
                        p.path("title").asText(""),
                        p.path("detail").asText(""),
                        p.path("code").asText("")
                    ));
                }
            } catch (IOException malformed) {
                // Record controlled protocol anomaly; preserve status.
            }
        }
        return new ClientReply<>(status, Optional.empty(),
            problem, etag, location);
    }

    private static boolean isMediaType(String raw, String expected) {
        return raw.split(";", 2)[0].trim().equalsIgnoreCase(expected);
    }

    private static Optional<URI> safeLocation(URI base, String raw) {
        try {
            URI absolute = base.resolve(URI.create(raw));
            // Only keep Location on same scheme/host/port per example policy.
            if (!Objects.equals(base.getScheme(), absolute.getScheme())
                    || !Objects.equals(base.getHost(), absolute.getHost())
                    || base.getPort() != absolute.getPort()) {
                return Optional.empty();
            }
            return Optional.of(absolute);
        } catch (IllegalArgumentException e) {
            return Optional.empty();
        }
    }
}
~~~

The code uses `java.net.URI`, `java.net.http.*`, `java.io.IOException`, `java.time.Duration`, `java.util.*`, Jackson `ObjectMapper/JsonNode`, and an illustrative exception `InvalidRemoteResponseException`. Obtain tokens from a credential provider; never log them or place them in URIs.

**Constraints:** `ofByteArray()` buffers the entire body; use it only for small responses with transport size limits. Large files require `ofFile`/`ofInputStream`, capped readers, and cleanup. Separate network `IOException` from JSON errors; never turn every `IOException` into "400".

### 5.3. 304 and 204 must be handled per operation

`304` returns only metadata; the caller must have a cache entry with matching key/variant. `204` is valid for many write operations but can **violate a GET Order contract** if GET must always return an object. Branch by **method + endpoint + status**.

`sendAsync` returns `CompletableFuture<HttpResponse<T>>`; timeouts may be wrapped in `CompletionException` and do not make retries automatically safe.

## 6. Spring RestClient and WebClient: choosing explicit handling paths

Spring provides synchronous **`RestClient`** (Framework 6.1+, Boot 3.2+) and reactive **`WebClient`**:

- `RestClient.retrieve()` handles 4xx/5xx via exceptions by default; `exchange(...)` lets you inspect status/body explicitly.
- `WebClient.retrieve()` emits an error signal for 4xx/5xx by default; `exchangeToMono(...)` gives explicit control.
- `ResponseEntity<T>` exposes status/headers, whereas `T=null` **does not distinguish** 204, 304, and an empty 200.

### 6.1. RestClient: keeping status and body in one place

~~~java
record RawReply(int status, String contentType,
                String etag, byte[] bytes) {}

RestClient client = RestClient.builder()
    .baseUrl("https://api.example.com")
    .build();

RawReply reply = client.delete()
    .uri("/v1/orders/{id}", "o-42")
    .header("Authorization", "Bearer " + token)
    .exchange((request, response) -> {
        int status = response.getStatusCode().value();
        String type = response.getHeaders().getFirst("Content-Type");
        String etag = response.getHeaders().getETag();
        // Illustrative for small responses only; production must cap bytes.
        byte[] data = response.getBody().readAllBytes();
        return new RawReply(status, type, etag, data);
    });

if (reply.status() == 204) {
    // Deleted successfully, do not parse JSON.
} else if (reply.status() == 409) {
    // If content type is application/problem+json, parse problem.
} else {
    // Branch separately for other statuses.
}
~~~

`exchange` **does not apply `retrieve`'s status handlers**. The client checks 409/204 itself and avoids parsing empty bodies. `readAllBytes` is only for small responses; large files require bounded reading/streaming.

Simple GETs can use `retrieve().body(OrderView.class)`; operations with 201/202/204/304 need a branching adapter.

### 6.2. WebClient: avoiding lost errors in a reactive chain

~~~java
record RawReactiveReply(
    int status, String contentType, String etag, String body) {}

WebClient client = WebClient.builder()
    .baseUrl("https://api.example.com")
    .build();

Mono<RawReactiveReply> reply = client.get()
    .uri("/v1/orders/{id}", "o-42")
    .headers(h -> h.setBearerAuth(token))
    .exchangeToMono(response -> {
        int status = response.statusCode().value();
        String type = response.headers().contentType()
            .map(MediaType::toString).orElse("");
        String etag = response.headers().asHttpHeaders().getETag();

        if (status == 204 || status == 304) {
            return Mono.just(new RawReactiveReply(status, type, etag, ""));
        }
        return response.bodyToMono(String.class)
            .defaultIfEmpty("")
            .map(body -> new RawReactiveReply(status, type, etag, body));
    });
~~~

The caller maps `RawReactiveReply` by status and parses Problem Details only for the matching media type. `exchangeToMono` releases unread bodies once the publisher completes; long streams require streaming APIs and cancellation.

**Never call `block()` on the Netty event loop.** `bodyToMono(String.class)` buffers content: cap size and timeout. `onErrorResume` must distinguish network/decoder errors rather than swallowing everything into `Mono.empty()`.

### 6.3. Choosing a handling path by goal

| Need | Suitable choice |
|---|---|
| Plain Java, JDK 17+, minimal dependencies | `java.net.http.HttpClient` |
| Synchronous Spring MVC | `RestClient` with `exchange` or explicit status handlers |
| Spring WebFlux or streaming | `WebClient` with `exchangeToMono`/`exchangeToFlux` |
| Client SDK needing stable domain errors | Dedicated adapter returning typed outcomes without leaking library exceptions everywhere |

Choose based on stack, but **interpret the same response contract consistently** across every client.

## 7. Common implementation mistakes

| Anti-pattern | Consequence | Fix |
|---|---|---|
| `mapper.readValue(response.body(), OrderView.class)` for all responses | 204/304 fail JSON parsing; 409 parses wrong DTO | Branch on method/status before deserializing |
| Trusting `problem.status` over HTTP status | 503 with body saying 400 gets mishandled | Keep actual status; log contract inconsistency |
| `onErrorResume(ex -> Mono.empty())` for every exception | 401/429/503 look like "resource missing" | Separate remote/transport/protocol failures |
| Returning only `OrderView` | Loses `ETag`, `Location`, `Retry-After` | Return typed results carrying needed metadata |
| Treating JSON `null` as empty body | Misses schema drift | Check schema and raw body length separately |

Specifically, when a gateway returns HTML `502`, never force-parse it as Problem Details; when no cached representation exists, never use `304` to reconstruct a DTO.

## 8. Security and reliability on the client side

The HTTP client is a **trust boundary**: remote servers, gateways, and proxies can send off-contract headers/bodies, even accidentally. Key safeguards:

- **HTTPS/TLS:** use trusted certificates and hostname verification; never disable validation to "fix tests". Restrict target hosts and never accept arbitrary URLs from users if SSRF could result.
- **Bearer tokens:** obtain from a trusted credential provider with scoped audience/permissions. Never log `Authorization`, cookies, raw Problem Details containing PII, or signed URLs. On `401`, refresh tokens only per policy; avoid refresh loops.
- **Redirects/Location:** refuse forwarding credentials to other hosts by default. When polling `Location` or following `Link`, validate URI origin/scheme and path conventions; never automatically GET arbitrary URIs inside error `type`/`instance` fields.
- **Multi-tenant caching:** keys must include resource, user/tenant, content negotiation, and `Vary` dimensions; respect `Cache-Control: private/no-store`, never using 304 to expose another principal's cached entry.
- **Resource bounds:** connect/response timeouts, limits on response bytes, JSON nesting depth, and decompression ratio where appropriate; enforce retry deadlines and circuit breakers/bulkheads where needed.
- **Safe retries:** distinguish transport timeouts from HTTP 503; retry only idempotent requests or POSTs with **server-enforced** idempotency keys. Never generate a new key when retrying the same intent.

`403` cannot be fixed by retrying with the same token; `409` is retried only if the conflict `type`/`code` and contract allow it.

## 9. Testing status/headers/body with simulated responses

### 9.1. Minimum matrix

| Case | Simulated response | Expectation |
|---|---|---|
| C01 | `200 application/json` with valid DTO | Fields parsed accurately |
| C02 | `200` empty body when contract requires DTO | **Protocol failure**, no default DTO fabricated |
| C03 | `200` body is JSON `null` | Distinguished from 0-byte body |
| C04 | `201` + relative `Location` | URI resolved within allowed origin |
| C05 | `202` + `Location`/`Retry-After` | Job accepted, not marked completed |
| C06 | `204` + `ETag`, empty body | Succeeded, ETag preserved, no JSON parsed |
| C07 | `304` + `ETag` with valid cache | Cached representation used with matching key |
| C08 | `304` with no cache | Unconditional GET or cache miss reported |
| C09 | Valid `409 application/problem+json` | Status, type/code preserved; not parsed as DTO |
| C10 | `503` HTML body or `401` empty body | Status/headers preserved, safe fallback |
| C11 | `429 Retry-After` as seconds or HTTP-date | Parsed, retries capped within limits |
| C12 | Response has `Location` to foreign host | No token sent to other host |
| C13 | HTTP 503 yet `problem.status=400` | Decided by **503**, contract inconsistency logged |
| C14 | Connection lost after POST | Not treated as "uncommitted"; reconciled/idempotent |

### 9.2. MockRestServiceServer: proving 304 has no DTO

Spring Framework 6.1+ integrates `MockRestServiceServer` with `RestClient.Builder`. A unit/integration-style client test:

~~~java
@Test
void notModifiedKeepsEtagWithoutParsingJson() throws Exception {
    RestClient.Builder builder = RestClient.builder()
        .baseUrl("https://api.example.test");
    MockRestServiceServer server =
        MockRestServiceServer.bindTo(builder).build();
    RestClient restClient = builder.build();

    server.expect(requestTo(
            "https://api.example.test/v1/orders/o-42"))
        .andExpect(method(HttpMethod.GET))
        .andRespond(withStatus(HttpStatus.NOT_MODIFIED)
            .header("ETag", "\"order-v7\""));

    record Snapshot(int status, String etag, int bodySize) {}
    Snapshot observed = restClient.get()
        .uri("/v1/orders/{id}", "o-42")
        .exchange((request, response) -> new Snapshot(
            response.getStatusCode().value(),
            response.getHeaders().getETag(),
            response.getBody().readAllBytes().length));

    assertEquals(304, observed.status());
    assertEquals("\"order-v7\"", observed.etag());
    assertEquals(0, observed.bodySize());
    server.verify();
}
~~~

Imports omitted; test cache keys, `Vary`, and tenants separately to prevent data leaks.

### 9.3. Testing Problem Details and 204

Using the same mock server, simulate:

~~~java
server.expect(requestTo("https://api.example.test/v1/orders/o-42"))
    .andRespond(withStatus(HttpStatus.CONFLICT)
        .contentType(MediaType.parseMediaType("application/problem+json"))
        .body("""
            {"type":"https://api.example.test/problems/order-closed",
             "title":"Conflict","status":409,
             "code":"ORDER_ALREADY_CLOSED"}
            """));
~~~

An adapter using `exchange` must return `status=409`, `problem.type`, and `code`, **without throwing a Jackson parse exception from attempting to read OrderView**. Test `204` separately with a 0-byte body and `ETag` after DELETE, verifying no JSON parsing occurs; a 0-byte `200` must raise a contract error if the endpoint requires a DTO. With `WebClient`, use a mock HTTP server (e.g., WireMock/MockWebServer) or test `ExchangeFunction` at the proper layer while ensuring unbounded buffering is avoided.

## 10. Practical exercise and solution

**Exercise:** A Java client calls a report-generation API. Determine the next action when receiving:

1. `POST /v1/reports` returns **202**, `Location: /v1/jobs/j-9`, `Retry-After: 5`, body `{"status":"QUEUED"}`.
2. `GET /v1/jobs/j-9` returns **200**, JSON `{"status":"SUCCEEDED","result":"/v1/reports/r-7"}`.
3. `DELETE /v1/reports/r-7` returns **204**, `ETag: "report-v8"`, no body.
4. `PATCH /v1/reports/r-7` returns **409**, `application/problem+json` with `type=.../report-locked`.
5. `GET` with `If-None-Match` returns **304**, but the client already cleared its local cache.

**Solution:** (1) store accepted state, validate `Location` belongs to an allowed origin, poll with deadline/backoff (never treat 202 as completed); (2) once the job SUCCEEDED, fetch the result URI per policy and permissions; (3) treat as successful deletion, retain needed metadata, do not parse JSON; (4) preserve status/type/code, surface business error or remediation, do not retry infinitely; (5) never fabricate data from 304—issue an unconditional GET or report a cache miss to restore the representation.

**Bonus question:** If POST times out right after the server saves the report but before the 202 response, should you resend with a new idempotency key? **No.** Keep the same key if the server supports it, or query status via business reference/operation ID to avoid creating duplicate reports.

## 11. Pre-release checklist for Java clients

- [ ] Every operation has a supported status table; distinguish **200/201/202/204/304**.
- [ ] Do not deserialize bodies of HEAD, 1xx, 204, 205, 304; distinguish **0 bytes / `null` / `{}`**.
- [ ] Read `Content-Type` accurately before choosing DTO/Problem Details; include fallback for empty/HTML error bodies.
- [ ] Preserve **actual HTTP status** even if `problem.status` diverges; branch on published `type`/`code`.
- [ ] Validate `Location`, `ETag`, `Retry-After`, `WWW-Authenticate` when parsing; never send bearer tokens across untrusted origins.
- [ ] Never use 304 if cache is missing or mismatches user/tenant/variant; respect `Vary` and cache policies.
- [ ] Distinguish **HTTP error**, **transport failure**, and **protocol/serialization failure**.
- [ ] Retries have deadlines, budgets, and idempotency; POST timeout does not prove rollback.
- [ ] Enforce timeouts/body limits, TLS validation, logs free of tokens/PII, and tests for 401/403/429/503.
- [ ] Contract tests cover empty bodies, Problem Details, off-schema responses, and abnormal headers.

**References:** [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110), [RFC 9457 — Problem Details](https://www.rfc-editor.org/rfc/rfc9457), [Java HttpClient API](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html), [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html), and [Spring WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html).

**Conclusion:** A contract-compliant Java REST client must **read status first**, preserve meaningful headers, and deserialize **bodies only when actually present and matching the media type**. `204` is success with no body, `304` is a caching outcome, and Problem Details provides structured error codes **without replacing HTTP status**. Combining these principles with security, resource limits, and simulated-response testing keeps clients reliable under both business errors and network failures.
