# Limiting JSON Depth, Request Size, and Processing Cost

A REST API can receive **completely valid JSON syntax** and still suffer denial of service because the payload is too deep, too wide, or triggers work disproportionate to request size. This belongs to **authorization and resource safety**: after authenticating callers, the API must still cap how much CPU, memory, I/O, and downstream work they may consume.

This lesson focuses on HTTP APIs using Java/Spring, though the same principles apply to Jakarta REST, .NET, Node.js, and API gateways. Learners will establish per-endpoint resource budgets, enforce limits before parsing JSON, return consistent HTTP status codes, and test boundaries.

## 1. Why Checking `Content-Length` Alone Is Not Enough

Suppose `POST /v1/orders` accepts up to 1 MiB of JSON. Both requests below are under 1 MiB yet incur vastly different costs:

~~~json
{"items":[{"sku":"BOOK-42","quantity":2}]}
~~~

~~~json
{"items":[{"sku":"A","quantity":1},{"sku":"B","quantity":1},{"sku":"C","quantity":1}]}
~~~

Although small in bytes, the second request has more elements. If each element triggers a database query or external service call, cost grows roughly with element count. Similarly, a string of thousands of nested `[` characters is tiny in bytes yet forces deep parser stack usage or hits structural limits. Conversely, a single multi-megabyte string has depth one.

To protect an API, separate at least five limit axes:

| Axis | Abuse example | Possible impact | Appropriate limit |
| --- | --- | --- | --- |
| **Bytes received over HTTP** | 100 MiB body, slow trickle, or omitted length | Consumes bandwidth, connections, buffers | Max bytes; read timeout; concurrent connection cap |
| **JSON depth** | Hundreds of nested objects/arrays | Recursive parser overhead, stack errors, high CPU | Maximum nesting depth |
| **Width and token size** | Arrays of hundreds of thousands of elements, huge strings, million-digit numbers | Heap allocation, GC pressure, costly number parsing | Element counts, string/field-name/number lengths |
| **Operation count** | 100 items × 5 DB queries or API calls each | N+1 queries, exhausted connection pool, latency spikes | Item count, query count, batching, concurrency, deadlines |
| **Request rate** | Flood of valid yet expensive requests | Worker exhaustion, shared resource contention | Rate limits, quotas, concurrency caps |

These limits do not replace authentication, authorization, or business validation. An authenticated user with a valid token can still accidentally or deliberately overload the system. Rules apply across browsers, mobile apps, partner integrations, and internal services.

## 2. Designing Resource Budgets per API Contract

No single threshold fits every endpoint. `POST /v1/orders` differs from bulk `POST /v1/imports`, while `GET /v1/orders?pageSize=...` incurs read and query costs. Start with published, measurable budgets.

**Illustrative policy** for `POST /v1/orders`:

| Property | Example limit | Enforced at |
| --- | ---: | --- |
| Body after decoding `Content-Encoding` | 1 MiB = 1,048,576 bytes | Ingress/gateway on decompression; application before deserializing |
| Body on the wire | 1 MiB if compressed bodies unsupported | Gateway, reverse proxy |
| JSON nesting depth | 32 | Streaming JSON parser |
| Single JSON string length | 16,384 characters per library counting rules | JSON parser |
| Numeric literal length | 64 characters | JSON parser |
| `items` element count | 1–100 | Validation/streaming parser |
| `sku` and `quantity` per item | Non-empty `sku`, max 64 chars; `quantity` 1 to 1,000 | Business validation |
| Concurrency, rate, processing deadline | Per real load and SLO | Gateway, admission control, service, database |

These numbers are **assumptions for practice**, not defaults of HTTP, Jackson, or Spring. Base production values on valid request distributions, peak load, available memory, parser benchmarks, and downstream limits. For large imports, use controlled uploads or asynchronous workflows rather than raising limits across all endpoints.

Specify units clearly: 1 MiB = 1,048,576 bytes; Java/JSON characters do not equal UTF-8 bytes—accented Vietnamese text or emoji require multiple bytes on the wire. Capping `items` bounds only one array; payloads with multiple arrays also need total token/element budgets and per-branch limits.

**Estimating business cost:** With 100 items, running one SQL query per item causes 100 round trips. Loading SKUs in a single set-based query and batching writes dramatically reduces overhead. JSON caps protect reading/parsing; batched execution and concurrency controls protect downstream stages.

## 3. Ordering Controls from Network Edge to Database

~~~mermaid
flowchart LR
  C[Client] --> G[Gateway / WAF]
  G --> S[HTTP server / Servlet]
  S --> B[Block oversized body]
  B --> J[Jackson: depth / tokens]
  J --> V[DTO + validation]
  V --> A[Authorization + business budget]
  A --> D[(DB / downstream)]
~~~

A sound design protects each layer according to the resource it holds:

1. **Gateway/reverse proxy** rejects oversized bodies and limits connections, rates, and read durations. If compression is supported, cap both wire size and **decompressed size**; a tiny gzip payload can expand to tens of MiB. Account for HTTP/2 concurrent streams and slow-sending clients.
2. **HTTP server/Servlet** handles request framing, headers, timeouts, streams, and buffering. `Content-Length` may be absent with `Transfer-Encoding: chunked`; applications must still count actual bytes. Never interpret conflicting framing headers manually; let proxies/servers normalize and reject malformed requests.
3. **Body reader** enforces a byte ceiling before handing data to Jackson. Avoid reading an unbounded body into a `String`, `byte[]`, or `ContentCachingRequestWrapper`, since memory allocation has already occurred by then.
4. **JSON parser** caps nesting and token lengths while streaming. A 1 MiB cap does not replace a depth cap; a depth cap does not stop wide arrays or thousands of sibling keys.
5. **Validation and service** enforce schema, item counts, field lengths, tenant access permissions, query counts, and execution cost. Never bind JSON directly onto entities with fields like `role`, `price`, or `tenantId` (*mass assignment*).
6. **Shared resources** require concurrency caps, principal/tenant quotas, circuit breakers, or downstream deadlines. Simple request-count rate limits are insufficient when requests vary widely in cost.

Example NGINX configuration (when NGINX serves as ingress):

~~~nginx
location /v1/orders {
    client_max_body_size 1m;
    client_body_timeout 10s;
    proxy_pass http://orders_backend;
}
~~~

`client_max_body_size` caps received request bytes at NGINX; `client_body_timeout` protects body read wait times, **not** total operation deadlines. Verify which proxy decompresses bodies and which layer enforces decompressed byte caps. Gateway policies never exempt the application from checks, especially when internal paths bypass the gateway.

**Spring configuration trap:** `spring.servlet.multipart.max-request-size` applies to multipart uploads; Tomcat POST form limits apply to form parameters. Do not assume they automatically cap `application/json` bodies. Likewise, HTTP header size limits are a separate budget from body limits.

## 4. Mapping Violations to HTTP Status Codes and Problem Details

APIs should return structured responses with stable codes so clients know whether to fix input or retry. Use RFC 9457 Problem Details with `Content-Type: application/problem+json`.

| Scenario | Suggested status | Handling |
| --- | --- | --- |
| Body exceeds byte limit, even without `Content-Length` | **413 Content Too Large** | Do not parse; return stable code; manage connections with unread body bytes |
| Malformed JSON or exceeding parser depth/token limits | **400 Bad Request** | Do not execute business logic; omit raw payload from errors |
| Valid JSON syntax, but `items` count or `quantity` out of range | **422 Unprocessable Content** | Standardize 422/400 per API contract; this lesson uses 422 |
| Unsupported `Content-Type` or `Content-Encoding` | **415 Unsupported Media Type** | Reject before decoding |
| HTTP headers exceed limits | **431 Request Header Fields Too Large** | Let ingress/server reject |
| Rate/quota exceeded | **429 Too Many Requests** | Optionally add `Retry-After` when retry time is known |
| System temporarily overloaded | **503 Service Unavailable** | Admission control; optionally add `Retry-After` |

Sample 413 response:

~~~http
HTTP/1.1 413 Content Too Large
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Request too large",
  "status": 413,
  "detail": "JSON body exceeds the 1048576-byte limit.",
  "code": "REQUEST_TOO_LARGE"
}
~~~

Do not return 500 for predictable over-depth payloads; treat that as an input policy violation. Never put auth tokens, request body contents, stack traces, SQL, or internal info in `detail`. Some proxies emit HTML 413 pages by default: if clients require Problem Details everywhere, normalize ingress responses or document the contract boundary.

## 5. Configuring JSON Limits in Jackson

Since Jackson 2.15, `StreamReadConstraints` enforces limits during JSON streaming. In Spring Boot 3.x with Jackson 2.15+, customize Spring's `ObjectMapper`:

~~~java
import com.fasterxml.jackson.core.StreamReadConstraints;
import org.springframework.boot.autoconfigure.jackson.Jackson2ObjectMapperBuilderCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class JsonParsingPolicy {
    @Bean
    Jackson2ObjectMapperBuilderCustomizer jsonReadLimits() {
        return builder -> builder.postConfigurer(mapper ->
            mapper.getFactory().setStreamReadConstraints(
                StreamReadConstraints.builder()
                    .maxNestingDepth(32)
                    .maxStringLength(16_384)
                    .maxNumberLength(64)
                    .build()
            )
        );
    }
}
~~~

Limits are enforced while parsing, before JSON becomes Java objects. Exceeding a threshold raises a parse error (typically wrapping `StreamConstraintsException`). With `@RequestBody` in Spring MVC, it is usually wrapped in `HttpMessageNotReadableException`, which an exception handler maps to HTTP 400 with a generic message. For example:

~~~java
@RestControllerAdvice
class JsonErrorHandler {
    @ExceptionHandler(HttpMessageNotReadableException.class)
    ResponseEntity<ProblemDetail> invalidJson() {
        ProblemDetail error = ProblemDetail.forStatus(400);
        error.setTitle("Invalid JSON");
        error.setDetail("Malformed body or parsing limit exceeded.");
        error.setProperty("code", "INVALID_JSON");
        return ResponseEntity.badRequest().body(error);
    }
}
~~~

Imports for the advice are `org.springframework.web.bind.annotation.RestControllerAdvice`, `ExceptionHandler`, `org.springframework.http.converter.HttpMessageNotReadableException`, `org.springframework.http.ProblemDetail`, and `ResponseEntity`. In applications with multiple custom `ObjectMapper` or Jackson `JsonFactory` instances, apply the policy to **every parser handling untrusted data**; configuring one mapper does not protect others.

Note that `maxStringLength` reflects Jackson's JSON string character limit, not a total UTF-8 byte cap across the whole request. If clients send many short strings or sibling objects, you still need total byte, token, and element caps. Where systems permit duplicate JSON keys (e.g., two `role` keys with different values), components may interpret them inconsistently; enforce a uniform policy, consider enabling duplicate-key detection on parsers, and never rely on key order for authorization.

## 6. Blocking Oversized Bodies Before Deserialization in Spring MVC

The next example shows a **synchronous, small-body JSON endpoint** enforcing a 1 MiB limit before Jackson runs. This works directly in a controller when no shared filter exists. In larger systems, place byte counting in a controlled filter/ingress so new endpoints are never missed; note that filter exceptions occur outside `@RestControllerAdvice`.

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.servlet.http.HttpServletRequest;
import java.io.IOException;
import java.net.URI;
import java.util.List;
import java.util.UUID;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/v1/orders")
class OrderController {
    static final int MAX_BODY_BYTES = 1_048_576;
    static final int MAX_ITEMS = 100;

    private final ObjectMapper mapper;
    private final OrderService orders;

    OrderController(ObjectMapper mapper, OrderService orders) {
        this.mapper = mapper;
        this.orders = orders;
    }

    @PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<?> create(HttpServletRequest request) throws IOException {
        // Example policy: compressed request bodies are not accepted.
        String encoding = request.getHeader("Content-Encoding");
        if (encoding != null && !encoding.equalsIgnoreCase("identity")) {
            return problem(415, "UNSUPPORTED_ENCODING",
                    "Content-Encoding is not supported.");
        }

        // Early check when Content-Length is present, but never trust it alone.
        if (request.getContentLengthLong() > MAX_BODY_BYTES) {
            return tooLarge();
        }

        // readNBytes(MAX + 1) bounds bytes buffered in memory.
        // Still blocks chunked requests without Content-Length.
        byte[] body = request.getInputStream().readNBytes(MAX_BODY_BYTES + 1);
        if (body.length > MAX_BODY_BYTES) {
            return tooLarge();
        }

        final OrderRequest command;
        try {
            command = mapper.readValue(body, OrderRequest.class);
        } catch (JsonProcessingException ex) {
            return problem(400, "INVALID_JSON",
                    "Invalid JSON or parser limits exceeded.");
        }

        if (command == null || command.items() == null
                || command.items().isEmpty() || command.items().size() > MAX_ITEMS) {
            return problem(422, "INVALID_ITEMS",
                    "items must contain between 1 and 100 elements.");
        }

        for (OrderItem item : command.items()) {
            if (item == null || item.sku() == null || item.sku().isBlank()
                    || item.sku().length() > 64 || item.quantity() == null
                    || item.quantity() < 1 || item.quantity() > 1_000) {
                return problem(422, "INVALID_ITEM",
                        "sku or quantity does not meet API contract.");
            }
        }

        // Service enforces principal/tenant authorization and batches processing.
        UUID id = orders.create(command);
        return ResponseEntity.created(URI.create("/v1/orders/" + id)).build();
    }

    private static ResponseEntity<ProblemDetail> tooLarge() {
        return problem(413, "REQUEST_TOO_LARGE",
                "JSON body exceeds the 1048576-byte limit.");
    }

    private static ResponseEntity<ProblemDetail> problem(
            int status, String code, String message) {
        ProblemDetail detail = ProblemDetail.forStatus(status);
        detail.setTitle("Request rejected");
        detail.setDetail(message);
        detail.setProperty("code", code);
        return ResponseEntity.status(status)
                .contentType(MediaType.parseMediaType("application/problem+json"))
                .body(detail);
    }

    public record OrderRequest(List<OrderItem> items) {}
    public record OrderItem(String sku, Integer quantity) {}
}

// Illustrative contract; implementation must enforce authorization.
interface OrderService {
    UUID create(OrderController.OrderRequest command);
}
~~~

Execution order: **check encoding → header byte check if present → read at most MAX+1 bytes → parse with constrained mapper → validate → authorize and persist**. During `readNBytes`, memory holds at most ~1 MiB for that request's byte array; during deserialization, Jackson allocates additional objects, so concurrent load still needs bounding. Nor does this protect against very slow senders if servers/proxies lack read timeouts.

The snippet takes `HttpServletRequest` directly to read the body manually; do not also declare `@RequestBody OrderRequest`, or Spring will deserialize before the method body executes. For endpoints using `@RequestBody`, enforce byte caps in filters or servers **before** `HttpMessageConverter`. To handle larger JSON payloads with many items, use streaming Jackson (`JsonParser`) to count tokens/elements and abort immediately at thresholds without building full `JsonNode` trees or lists.

Never treat JSON DTOs as trusted entities. `sku` and `quantity` still need purchase permission checks, stock verification, and server-side pricing. Never trust client-sent `tenantId`, `userId`, `role`, or `price` for authorization or billing. Parser constraints are only one layer of a safe contract.

## 7. Preventing Cost Amplification After Parsing

A valid 200 KiB body with 100 `items` can still trigger 100 queries, 100 REST calls, or heavy transactional writes. Practical defenses:

- **Per-endpoint complexity caps:** Cap orders at 100 items; for searches, bound `pageSize`, filter counts, sort fields, `include` width, and relationship expansion depth. Never allow unbounded `expand=*`.
- **Batching:** Load SKUs in one `WHERE sku IN (...)` query or fixed-size batches; avoid N+1 queries. Cap query counts and downstream call timeouts.
- **Authorize before expensive work:** Authenticate, check resource/tenant access, and apply admission control as early as possible; never load thousands of records only to discover the caller lacks permission.
- **Concurrency and quotas:** Enforce rate limits by principal/tenant/API key and cap concurrent expensive tasks. For heavy imports or analytics, enqueue quota-controlled jobs and return 202 with a status resource if supported.
- **Deadlines and cancellation:** Set tiered timeouts across gateway, service, and downstreams; cancel unnecessary work once deadlines expire. Do not assume an HTTP timeout automatically cancels running database work.

In multi-tenant systems, a single authorized customer must never starve other tenants' CPU or connection pools. You can compute a request `cost weight` from item counts, filters, or downstream tasks; base formulas on real measurements and never trust client-provided cost estimates.

## 8. Testing Boundaries and Failure Behavior

Combine parser unit tests with HTTP tests running through real ingress. Minimum cases:

| Test | Stimulus | Expected outcome |
| --- | --- | --- |
| Bytes at limit | Valid JSON measuring exactly 1,048,576 bytes | Not rejected **merely** due to size |
| Bytes over limit | 1,048,577-byte body | HTTP 413; service never invoked |
| Missing `Content-Length` | Chunked HTTP/1.1 request over limit | HTTP 413 based on actual bytes read |
| Depth at/over limit | JSON nested 32 and 33 levels per parser counting | 32 accepted by parser; 33 cleanly rejected |
| Oversized token | String or number longer than Jackson limit | HTTP 400; no internal error exposed |
| Wide array | `items` with 100 and 101 valid elements | 100 passes item-count check; 101 returns 422 |
| Encoding | `Content-Encoding: gzip` when endpoint disallows it | HTTP 415; not deserialized |
| Invalid item | `quantity: -1`, empty `sku`, wrong field type | HTTP 422 or 400 per contract |
| Concurrent burst | High concurrency with large valid payloads | Admission/rate/concurrency limits hold; latency and heap stay within budget |
| Mutated input | Nested objects, many keys, multi-byte Unicode, duplicate keys | No hang, no 500, no stack trace leaked |

Example test snippet using `MockMvc` and an `ObjectMapper` configured with `JsonParsingPolicy`:

~~~java
// Assumes mockMvc and mapper are injected from the test context.
@Test
void rejectsOversizedBodyBeforeParsing() throws Exception {
    byte[] oversized = new byte[1_048_577];
    Arrays.fill(oversized, (byte) 'x');

    mockMvc.perform(post("/v1/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content(oversized))
        .andExpect(status().is(413))
        .andExpect(jsonPath("$.code").value("REQUEST_TOO_LARGE"));
}

@Test
void jacksonRejectsMoreThan32NestedArrays() {
    String deep = "[".repeat(33) + "0" + "]".repeat(33);
    assertThrows(JsonProcessingException.class, () -> mapper.readTree(deep));
}

@Test
void rejectsUnsupportedCompressedRequest() throws Exception {
    mockMvc.perform(post("/v1/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .header("Content-Encoding", "gzip")
            .content(new byte[] {1, 2, 3}))
        .andExpect(status().is(415));
}
~~~

Test imports include JUnit Jupiter `@Test`/`assertThrows`, `java.util.Arrays`, `JsonProcessingException`, `MediaType`, `MockMvcRequestBuilders.post`, `MockMvcResultMatchers.status`, and `jsonPath`. Testing depth directly on the mapper verifies the parser constraint itself rather than merely getting a 400 from schema mismatch. To prove Spring MVC actually uses that mapper, add an HTTP test sending over-deep JSON matching the schema context and verify 400.

`MockMvc` does not fully simulate chunked framing, proxy decompression, or slow clients. Run integration tests against a real server and gateway to verify `Transfer-Encoding: chunked`, absent `Content-Length`, compressed bodies, timeouts, HTTP/2, ingress 413 responses, and connection reuse after rejecting unread bodies.

## 9. Monitoring, Tuning, and Common Pitfalls

Track rejection counts by `endpoint`, HTTP status, `code`, and reason category; add histograms for accepted request sizes, element counts, safe nesting depths, p95/p99 latency, in-flight requests, JVM heap/GC, and downstream load. Log **sanitized metadata**, never whole bodies/tokens. If raising limits lowers 413 rates while heap and latency spike, service quality did not actually improve.

Common mistakes:

- Checking only `Content-Length`, ignoring chunked requests or decompressed sizes.
- Raising system-wide limits to accommodate one rare import endpoint.
- Checking body size after `@RequestBody` finishes deserializing; large allocations have already happened.
- Configuring Jackson on only one `ObjectMapper` while other endpoints use another mapper.
- Returning HTTP 500 or leaking parser exception messages to clients.
- Capping bytes only, letting wide arrays cause N+1 queries or unbounded work.
- Rate-limiting solely by IP in multi-tenant NAT environments while ignoring per-request cost.

When tuning thresholds, pick realistic production workloads, add boundary cases, observe performance under concurrency, and roll out per endpoint. The goal is an explainable, verifiable budget—not a number so huge that "413 never happens."

## 10. Practice Exercises

**Exercise 1 — Reading policy.** An API enforces a 1 MiB body cap, depth 32, max 100 `items`, and rejects compressed bodies. Determine the HTTP status and handling layer for: (a) a 1.2 MiB chunked request; (b) 40-level nested JSON arrays totaling only 2 KiB; (c) 101 valid items; (d) a 30 KiB gzipped request with `Content-Encoding: gzip`; (e) 100 valid items while the service's DB pool is exhausted. Explain why (e) cannot be fixed merely by increasing JSON caps.

**Exercise 2 — Spring implementation.** Build `POST /v1/orders` following the example, add `@RestControllerAdvice` for invalid JSON, check `Content-Type`, cap `items`, and write boundary tests for 1 MiB, depth 32/33, and 100/101 items. Ensure the service is never called for rejected payloads. Explain how to verify 413 for chunked requests at a real ingress.

**Exercise 3 — Anti-amplification design.** Endpoint `POST /v1/reports` accepts 50 filters and runs one query per filter. Propose a policy with filter caps, join limits, processing deadlines, per-tenant quotas, and an async job option. Write a load test demonstrating that one tenant cannot severely degrade another tenant.

**Self-check hints:** (a) 413 from actual received-byte cap; (b) 400 from parser limits; (c) 422 from business contract; (d) 415 from encoding policy; (e) is a quota/concurrency, query-batching, and downstream-protection issue, potentially returning 503 under temporary overload. Where gzip is permitted, (d) shifts to checking the **decompressed** byte cap. Reading/parsing JSON is only part of the cost; network, auth, queries, and writes must fit within the same resource budget.
