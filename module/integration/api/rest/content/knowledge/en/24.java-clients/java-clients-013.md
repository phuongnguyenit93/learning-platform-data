# Propagating Trace Context and Idempotency Keys When Supported by the Contract

## 1. Two distinct mechanisms when a Java client calls a REST API

A Java application creating orders or payments over HTTP faces two questions:

1. **Which services did this request traverse, and where did it slow down or fail?** Needs *distributed tracing* to link spans across the Java client, API gateway, services, and database.
2. **If the response is lost and retried, will the server create the order or charge twice?** Needs an *idempotency contract* and deduplication keys durably enforced on the server.

In module **INTEGRATION_API_REST**, both concerns connect directly to URIs/resources, POST/PUT/GET, HTTP statuses, timeouts, retries, OpenAPI, authentication, authorization, and API testing with Java/Spring. Both **trace context** and **`Idempotency-Key`** can ride on the same request, yet they **never replace one another**:

| Concept | Purpose | Lifecycle/changes | Who enforces it? |
|---|---|---|---|
| **traceparent** | Links spans in a distributed trace | Span ID usually differs per HTTP call/attempt | Tracing SDK/instrumentation and services |
| **tracestate** | Tracing-system-specific state accompanying traceparent | Follows W3C and tracing vendor rules | Tracing propagator |
| **baggage** (if used) | Carries allowed metadata across services | Can spread widely; easy data leak risk | Tracing/baggage policy |
| **X-Request-ID / correlation ID** | Aids log correlation by internal convention | Depends on gateway and ops contract | Gateway/application |
| **Idempotency-Key** | Identifies the same *business intent* across retries | **Kept constant across every attempt of one intent** | **Server/provider**, using durable storage |
| **Authorization** | Proves identity/permissions | Scoped and time-limited token | Security layer |

**A Trace ID is not an Idempotency-Key.** One order-creation intent can span multiple HTTP attempts and spans; they must carry the **same idempotency key**, even though each attempt carries a different span context. Tracing does not stop a database from inserting two rows, and idempotency does not build a distributed trace.

> **Design principle:** Send only headers supported by the **partner/endpoint contract**. Never assume every API understands `Idempotency-Key`, accepts W3C Trace Context, or shares identical replay/TTL policies.

## 2. W3C Trace Context: propagating the current trace position

### 2.1. traceparent and tracestate

**W3C Trace Context** defines HTTP headers for distributed tracing. Illustrative example:

~~~http
GET /api/orders/ord-741 HTTP/1.1
Host: orders.example.test
Authorization: Bearer <access-token>
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendor=opaque-state
~~~

For traceparent version **00**, the format is:

~~~text
traceparent: 00-<trace-id>-<parent-id>-<trace-flags>

00          : version (2 hex digits)
trace-id    : 32 hex digits; must not be all zeros
parent-id   : 16 hex digits; must not be all zeros
trace-flags : 2 hex digits; sampling bit has defined meaning
~~~

- **trace-id** groups spans belonging to the same distributed observation flow.
- **parent-id** identifies the caller span that the receiving service uses as its remote parent, depending on how instrumentation organizes spans.
- **trace-flags** carries a sampling signal; it is **not** a guarantee the server logs or persists the entire trace.
- **tracestate** is a syntactically structured list for vendor/system tracing metadata; never stuff business payloads, JWTs, or PII into it.

**The values above are fixed for learning; never hardcode or reuse the same trace ID/parent ID across real requests.** Let the tracing SDK generate span contexts and the HTTP propagator inject headers properly. If a service receives a malformed `traceparent`, follow tracing instrumentation policy and never treat it as a trusted identity source.

### 2.2. Trace context across multiple hops

In a **Java client → gateway → Orders → Payment** flow, each service creates server spans and child/client spans for outbound calls. **Never hard-copy inbound `traceparent` to every outbound call**: the propagator reads `Context.current()` from the active span and injects context per attempt.

**An HTTP retry is normally a new client attempt**, so each attempt can get a distinct span ID while remaining under the intent's trace (if a parent context exists). If a job resumes hours later or after a restart, it may start a new trace; **`Idempotency-Key` must still stay the same** within the contract window.

### 2.3. Baggage, correlation IDs, and trust boundaries

**W3C Baggage** propagates key/value pairs across many services and easily leaks into third parties/logs. Never pass JWTs, emails, card numbers, tenant secrets, or sensitive payloads in baggage/tracestate; bound size/cardinality and **allowlist recipients**. **X-Request-ID** is a correlation convention, not a mandatory W3C header. None of these IDs **are credentials**; propagate context across trust boundaries only when policy permits.

## 3. Idempotency-Key: a business contract, not a "magic header"

### 3.1. When is it needed?

**GET/HEAD** are *safe* and **PUT/DELETE** are *idempotent* per HTTP when properly implemented, though timeouts and concurrency still matter. **POST creating payments, orders, or side-effecting commands** is the classic case needing an idempotency key when the API/provider **explicitly supports it**.

Order creation example:

~~~http
POST /api/orders HTTP/1.1
Host: orders.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: 7b08dc36-3e44-4a6c-9ad8-9c025f13c415
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01

{"customerId":"cus-17","items":[{"sku":"BOOK-01","quantity":2}]}
~~~

On success, the server may return:

~~~http
HTTP/1.1 201 Created
Location: /api/orders/ord-741
Content-Type: application/json
Cache-Control: no-store

{"id":"ord-741","status":"PENDING_PAYMENT"}
~~~

If the 201 response drops after commit, the Java client can retry with the **same method/URI, tenant, logical payload, and exact same `Idempotency-Key`**. The server must specify how it replays the **stored outcome**: status, body, and critical headers like Location. Some APIs return the exact original status/body; others return current resource/operation state. **Never guess**—follow the published contract.

### 3.2. What the contract must specify

The contract must state the **header name/syntax/length**, applicable endpoints/methods, **tenant/account/operation** scoping, **payload fingerprint** matching rules, **TTL**, and whether **replay** returns the saved status/headers/body or operation state. It must also define behavior when an earlier request is **still in flight** (wait, 202, or conflict), when a **key is reused with a different payload**, and when downstream times out with an unknown outcome. Keys must be scoped to verified identity to avoid leaking outcomes across tenants.

**`Idempotency-Key` does not take effect just because the client sends the header.** If the server ignores it or stores keys in an in-memory Map, retries across replicas or restarts can still create duplicates. Serious implementations require atomic claim, deduplication, fingerprinting, and durable outcome persistence.

### 3.3. Never generate a new key for the same intent

Client key-management rules:

- **Generate a random key** (e.g., UUID v4) once when creating a new logical intent.
- **Persist the key alongside the payload** in a durable job/checkout record; reuse it across all retries/restarts within the published TTL; new intents get new keys.
- Never derive keys solely from trace ID, request ID, timestamp, customer ID, or **body hash**: identical payloads can represent two separate intents.

Do not attach `Idempotency-Key` to every GET or every request; send it only where the API contract supports/requires it. Audit SDK and gateway header policies to verify they **never strip or mutate** the key between retries.

## 4. Failure-prone timeline: server commits, client sees only timeout

~~~mermaid
sequenceDiagram
    participant C as Java client
    participant S as Orders API
    participant D as Database
    C->>S: POST /orders, Key=K, Trace attempt A
    S->>D: Claim K, save order + outcome
    D-->>S: Commit
    S--xC: 201 lost on the network
    Note over C: Unknown whether committed
    C->>S: Retry, Key=K, Trace attempt B
    S->>D: Look up K + fingerprint
    D-->>S: Outcome of created order
    S-->>C: Replay/operation status per contract
~~~

**A timeout does not mean the transaction rolled back.** If the client generates K2 on retry, the server treats it as a new intent and creates a second order. Nor can timeout + retry alone guarantee exactly-once execution, because an external payment provider may already have executed side effects outside the server's DB.

For long-running work, the server can return **202 Accepted + an operation resource**. The client polls status via GET rather than resending POST endlessly. When a provider returns an *indeterminate* state, perform inquiry/reconciliation; resending with the same key is safe only when the provider publishes matching deduplication guarantees.

**Per-attempt trace context helps diagnose why a timeout happened**, while `Idempotency-Key` lets the server recognize two attempts share one intent. Both run side by side with separate lifecycles.

## 5. Java HttpClient: preserve key per intent, inject tracing per attempt

Java **`java.net.http.HttpClient`** allows setting request headers and timeouts. Manual trace propagation can use the **OpenTelemetry API + W3C propagator**, though if JDK HttpClient is **already auto-instrumented**, omit manual propagation to avoid duplicate `traceparent` headers or spans.

### 5.1. Generate the key once, not once per request

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.time.Duration;
import java.util.UUID;

// Initialize once for a "new" order creation intent.
String intentKey = UUID.randomUUID().toString();
String payload = """
    {"customerId":"cus-17",
     "items":[{"sku":"BOOK-01","quantity":2}]}
    """;

HttpClient http = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(3))
    .build();

URI endpoint = URI.create("https://orders.example.test/api/orders");

// Persist intentKey + payload into a durable job/checkout record if
// retries span restarts; NEVER generate a new UUID per attempt.
~~~

UUID v4 typically offers good entropy in examples, yet **format and length must match the provider's contract**. Some APIs require key syntax constraints; never add quotes or custom encoding unless documented by the partner.

### 5.2. Propagating W3C context via OpenTelemetry API

This method sending **one attempt** shows creating a client span, injecting current context, and attaching the intent key. It assumes an **OpenTelemetry SDK/propagator is configured** in the application; OpenTelemetry API alone does not produce useful traces.

~~~java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import io.opentelemetry.context.propagation.TextMapSetter;
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

class TracedOrdersClient {
    private static final TextMapSetter<HttpRequest.Builder> SETTER =
        (carrier, name, value) -> {
            if (carrier != null) carrier.header(name, value);
        };

    private final HttpClient http;
    private final Tracer tracer;

    TracedOrdersClient(HttpClient http) {
        this.http = http;
        this.tracer = GlobalOpenTelemetry.getTracer("orders-client");
    }

    HttpResponse<String> sendAttempt(
            URI uri, String json, String intentKey)
            throws IOException, InterruptedException {

        Span span = tracer.spanBuilder("POST /api/orders")
            .setSpanKind(SpanKind.CLIENT)
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            HttpRequest.Builder request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(8))
                .header("Content-Type", "application/json")
                .header("Accept", "application/json")
                .header("Idempotency-Key", intentKey)
                .POST(HttpRequest.BodyPublishers.ofString(
                    json, StandardCharsets.UTF_8));

            // Inject context of the CURRENT span for this attempt.
            GlobalOpenTelemetry.getPropagators()
                .getTextMapPropagator()
                .inject(Context.current(), request, SETTER);

            return http.send(
                request.build(), HttpResponse.BodyHandlers.ofString());
        } catch (IOException | InterruptedException ex) {
            span.recordException(ex);
            throw ex;
        } finally {
            span.end();
        }
    }
}
~~~

**Conditions for this example to work properly:**

- Configure a **W3C Trace Context propagator** on the OpenTelemetry SDK, sampler/exporter, and parent transaction/operation context. Otherwise `GlobalOpenTelemetry` may run as a **no-op** and fail to inject a real `traceparent`.
- **Pick only one instrumentation mechanism.** If a Java agent/instrumentation already creates client spans and injects headers, remove manual span/injection code and pass only `Idempotency-Key`.
- One call to **sendAttempt** is one attempt. On retry, call again with the **same `intentKey` and `json`**, creating a new span under the same parent operation context when available.
- Java HttpClient **`send()` is blocking**; never call it directly inside a WebFlux event loop. Use `sendAsync()` or `WebClient` if the path is reactive.
- Never place Authorization in logs/tracing attributes. Obtain tokens from a secure secrets/token provider rather than hardcoding in code or shared examples.

### 5.3. Reading outcomes: do not rely solely on one exception

~~~java
TracedOrdersClient api = new TracedOrdersClient(http);
try {
    HttpResponse<String> res =
        api.sendAttempt(endpoint, payload, intentKey);

    if (res.statusCode() == 201) {
        // Parse and validate Location/body against schema.
    } else if (res.statusCode() == 409) {
        // Inspect code; key/payload conflict must NOT auto-retry.
    } else if (res.statusCode() == 202) {
        // Switch to GET operation status if contract allows.
    } else {
        // Handle 4xx/5xx per contract and retry policy.
    }
} catch (java.io.IOException unknownOutcome) {
    // Network failure: server MAY have processed it.
    // Retry only if endpoint supports idempotency,
    // reusing intentKey/payload within attempt & deadline limits.
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    // Cancel / return decision to caller; do not retry blindly.
}
~~~

This is a **decision fragment**, not a production retry engine. A real client needs retry limits, backoff + jitter, an overall deadline, `429/503/Retry-After` handling, and status-query logic when outcomes remain unknown. Never treat server-returned data as executable commands or arbitrary URLs without enforcing trust policies.

## 6. Spring RestClient and WebClient: prefer built-in instrumentation

In **Spring Boot** configured with Micrometer Observation/Tracing and appropriate bridges, Boot-managed builders normally wire HTTP clients into automatic tracing. Verify **Spring Boot version, tracing dependencies, builder configuration, and trace propagation format**; having only `spring-boot-starter-web`/`webflux` does not automatically mean `traceparent` is sent.

### 6.1. RestClient for blocking flows

~~~java
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

record OrderInput(String customerId, java.util.List<Item> items) {
    record Item(String sku, int quantity) {}
}
record OrderView(String id, String status) {}

@Component
class OrdersRestGateway {
    private final RestClient client;

    // Use the Boot-configured RestClient.Builder instead of calling
    // RestClient.create() to preserve observation customizers.
    OrdersRestGateway(RestClient.Builder builder) {
        client = builder.baseUrl("https://orders.example.test").build();
    }

    ResponseEntity<OrderView> create(
            OrderInput input, String intentKey) {
        return client.post()
            .uri("/api/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .header("Idempotency-Key", intentKey)
            .body(input)
            .retrieve()
            .toEntity(OrderView.class);
    }
}
~~~

**RestClient is synchronous.** Use `ResponseEntity` to check 201, Location, and response body rather than reading only the body and losing status/headers. For 4xx/5xx, `retrieve()` usually raises **`RestClientResponseException`** or a custom status-handler exception; map per contract. Attach `Authorization` via proper OAuth2/credential integration, never hardcoded in source.

When tracing is configured, HTTP client observation can **start a new span and inject trace headers automatically**. Never pin an old `traceparent` in `defaultHeaders` or use a UUID as a trace ID; if traces disappear across services, inspect **observation registry, instrumentation, sampling, and propagation format** before injecting headers manually.

### 6.2. WebClient for reactive flows

~~~java
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Component;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

@Component
class OrdersWebGateway {
    private final WebClient client;

    OrdersWebGateway(WebClient.Builder builder) {
        client = builder.baseUrl("https://orders.example.test").build();
    }

    Mono<ResponseEntity<OrderView>> create(
            OrderInput input, String intentKey) {
        return client.post()
            .uri("/api/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .header("Idempotency-Key", intentKey)
            .bodyValue(input)
            .retrieve()
            .toEntity(OrderView.class);
    }
}
~~~

WebClient executes when the `Mono` is **subscribed**. With `retryWhen`, every resubscription can send a new HTTP attempt; **`intentKey` is a fixed parameter**—never put `UUID.randomUUID()` inside `Mono.defer` per attempt. Tracing requires proper Reactor context propagation; auto-instrumentation only works if configuration and schedulers/contexts preserve traces.

~~~java
// Illustration: NEVER generate a new key on resubscription.
String key = loadOrCreateDurableIntentKey();
Mono<ResponseEntity<OrderView>> operation =
    gateway.create(payload, key);

// Add retryWhen only after verifying the idempotency contract,
// error classification, and retry budget.
~~~

**Do not retry every `WebClientResponseException`.** 400/401/403/409 key-payload conflicts must not retry blindly; 429/503/timeouts may qualify *per contract* yet still require an overall time cap. WebClient and Reactor distinguish network failures, HTTP errors, and decoding errors; classify them accurately.

### 6.3. Choosing the client approach

**JDK HttpClient** fits plain Java apps; **RestClient** fits blocking Spring MVC; **WebClient** fits reactive flows. If a provider supplies its own SDK, check how it handles headers and retries. Never switch to reactive solely for tracing: **W3C propagation is framework-agnostic**. Group HTTP client and retry policies into a single testable layer.

## 7. Server side must enforce deduplication, not merely read the header

Client-sent `Idempotency-Key` only helps if **Orders API** enforces the contract. One minimal ledger table design:

~~~sql
CREATE TABLE idempotency_requests (
    tenant_id       VARCHAR(80) NOT NULL,
    operation       VARCHAR(100) NOT NULL,
    idem_key        VARCHAR(128) NOT NULL,
    request_hash    VARCHAR(128) NOT NULL,
    state           VARCHAR(20) NOT NULL,
    response_status INTEGER,
    response_body   TEXT,
    expires_at      TIMESTAMP NOT NULL,
    PRIMARY KEY (tenant_id, operation, idem_key)
);
~~~

This is an **illustrative schema**; adapt database types, retention, response headers, and isolation. Flow:

1. **Authenticate/authorize** caller/tenant, validate header, compute payload fingerprint per contract.
2. **Atomically claim** tenant + operation + key; block two concurrent attempts from running side effects.
3. Key already completed: matching fingerprint → replay; mismatch → **409**. Request still in progress → respond per in-flight policy.
4. Persist outcome atomically with business state where possible. For external off-DB providers, use **provider keys, outbox/inquiry/reconciliation**.
5. Expire via TTL; avoid purging intents while valid retries may still arrive.

A Spring MVC controller can read the header via:

~~~java
@PostMapping("/api/orders")
ResponseEntity<OrderView> create(
        @RequestHeader("Idempotency-Key") String key,
        @Valid @RequestBody CreateOrderRequest input,
        Authentication authentication) {
    OrderResult result = service.createOrReplay(
        verifiedCaller(authentication), key, input);
    return ResponseEntity.status(result.httpStatus())
        .location(URI.create("/api/orders/" + result.order().id()))
        .body(result.order());
}
~~~

This is a **fragment** needing its own DTOs, use case, and error handling; it **does not implement the ledger itself** nor guarantee replaying every header. Spring Security must verify JWT/tenant/scope. On replay, status, Location, and body must come from the **stored outcome rules**, not always assuming 201 regardless of contract.

### 7.1. Documenting Idempotency-Key in OpenAPI

~~~yaml
paths:
  /api/orders:
    post:
      operationId: createOrder
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          description: >
            Stable per logical create intent; scoped by caller/tenant.
            Reuse with identical payload during retries within the
            published retention period.
          schema: {type: string, minLength: 1, maxLength: 128}
      responses:
        '201': {description: Created or replayed saved result}
        '202': {description: Operation accepted, if async mode is supported}
        '400': {description: Invalid key or request}
        '401': {description: Authentication required}
        '403': {description: Forbidden}
        '409': {description: Key reused with different payload}
        '429': {description: Rate limited}
        '503': {description: Temporarily unavailable}
~~~

This is a **fragment**, not a complete OpenAPI document; add `requestBody`, response content, `Location`, operation status, `securitySchemes`, and error schemas. **`traceparent` can be propagated by tracing infrastructure**, so there is no need to publish it as a required business parameter unless the API explicitly demands it.

## 8. Retry policy: same key, yet never infinite retries

| Signal observed by Java client | Default decision | Condition to retry |
|---|---|---|
| **201/200** per contract | Done | No retry |
| **202** with operation URI | Poll status within limits | Do not resend POST infinitely |
| **400/401/403** | Fix request/token/permissions | Do not retry the same request |
| **409 key/payload mismatch** | Stop, fix key-management bug | Never generate a new key "to try again" |
| **409 in-progress** if API specifies it | Poll operation/retry after specified interval | Per explicit provider policy |
| **429/503** | Backoff, honor Retry-After if present | API permits; retry budget remains |
| **408/502/504, IOException, timeout** | Outcome may be unknown | Retry with same key/payload or query status if contract supports |
| **Wrong response schema** | Report integration error | Do not auto-retry side-effecting transaction |

Retry using **exponential backoff + jitter**, capping attempts and **overall deadline** including wait times. Avoid a *retry storm* where every service retries 3 times. `Retry-After` may be seconds or an HTTP-date; honor valid values up to a policy cap. **Circuit breakers** stop cascading load but do not replace idempotency.

When an API **does not support** idempotency, a POST timeout cannot safely be retried: prefer querying outcome via business reference/operation ID, or reconcile/escalate operationally. Never recreate a payment just because a user clicks a button twice; the key must belong to the checkout/job state.

## 9. Security and observability: both headers are untrusted input

- **TLS/auth:** HTTPS, verify certificates and tokens/scopes; `traceparent`/keys are not identities.
- **Headers/tenants:** bound length/charset/CRLF; scope keys by verified caller/tenant.
- **Propagation/logs:** never put PII/JWTs in baggage, tracestate, or metric labels; enforce redirects and destination allowlists.
- **Payloads:** persist a snapshot so retries send identical content; if the server hashes raw bytes, changing JSON field order or timestamps can trigger a mismatch.

A missing sampled trace in a dashboard **does not prove** the request never reached the server. Likewise, logs showing only one trace ID **do not prove** the business effect ran once. Investigations must correlate traces, ledgers, transaction IDs, provider receipts, and authorized audit logs.

## 10. Testing trace propagation and idempotency

### 10.1. Contract matrix to automate

| Test | Outcome to verify |
|---|---|
| Java client calls API with tracing enabled | Valid `traceparent`; outbound span links to parent context |
| Two retries of the same intent | **Same `Idempotency-Key`**, each attempt creates appropriate tracing span |
| Client restarts then retries | Key/payload restored; no new intent created |
| Two concurrent POSTs with same key/payload | One business effect, consistent outcome |
| One key with two different payloads | Explicit conflict, no second side effect |
| Missing key when endpoint requires it | Contract error, business logic skipped |
| Tenant A and B use the same key | Neither sees or affects the other's outcome |
| Server commits then drops HTTP response | Retry with same key creates no duplicate order/charge |
| 429/503 with Retry-After | Client backs off properly without exceeding overall deadline |
| Baggage carries sensitive value | Filter/scrubber stops propagation and logging |

### 10.2. Testing the HTTP client with a mock upstream

Use **OkHttp MockWebServer** or WireMock to inspect actual sent headers. JUnit fragment assuming tracing SDK/W3C propagator is configured:

~~~java
mockServer.enqueue(new MockResponse()
    .setResponseCode(201)
    .addHeader("Location", "/api/orders/ord-741")
    .addHeader("Content-Type", "application/json")
    .setBody("{\"id\":\"ord-741\",\"status\":\"PENDING_PAYMENT\"}"));

String key = "intent-test-741";
client.sendAttempt(mockServer.url("/api/orders").uri(),
    payload, key);

RecordedRequest observed = mockServer.takeRequest();
assertEquals("POST", observed.getMethod());
assertEquals(key, observed.getHeader("Idempotency-Key"));
assertNotNull(observed.getHeader("traceparent"));
~~~

**Non-standalone fragment:** requires `mockServer`, `client`, `payload`, imports, OpenTelemetry SDK, and a real W3C propagator. If tracing is a no-op, the `traceparent` assertion must fail; **never hardcode fake headers to make tests pass**. Validate format/context linkage rather than asserting a fixed trace ID. To test retries, mock two attempts and assert the **same key** and policy-compliant call count.

**Server-side integration tests** need a real DB/Testcontainers to prove atomic unique claiming under concurrent requests; mocked repositories do not prove deduplication. For payment providers, use sandboxes or fault injection dropping responses **after commit**, then reconcile receipts and charge counts. Never conclude exactly-once merely because HTTP tests return identical responses.

## 11. Exercises and suggested answers

**Exercise 1 — Confusing keys.** On every retry, the Java client uses the new trace ID as `Idempotency-Key`. **Answer:** Wrong: retries may be treated as brand-new intents. Generate the key once per logical intent; let the SDK manage trace context per span.

**Exercise 2 — Failure after commit.** A payment POST times out, yet the provider may already have charged the card. Should you resend with a new UUID? **Answer:** No. Keep the provider idempotency key when supported by contract; when outcome is unclear, query operation status/inquiry and reconcile.

**Exercise 3 — Reactor retry.** Putting `UUID.randomUUID()` inside `Mono.defer` with `retryWhen`. **Answer:** Each resubscription can generate a new key. Load/store the key outside the publisher and pass the same value across all attempts.

**Exercise 4 — Trace context.** Service A copies inbound `traceparent` verbatim onto every outbound call. **Answer:** Instrumentation must start child/client spans and inject the active context; trace headers are not authentication.

**Exercise 5 — Security.** Sending baggage with emails/raw JWTs to a payment provider, using a global key to look up results. **Answer:** Data leak and cross-tenant risk; allowlist propagation, strip PII/secrets, and scope keys by verified caller.

## 12. Pre-production checklist for Java clients

- [ ] Endpoint/provider **publishes** tracing and `Idempotency-Key` support in its contract?
- [ ] Key binds to **one logical intent**, survives retries/restarts, and never changes with traces?
- [ ] Scope, fingerprint, TTL, replay, and in-flight behaviors are clearly understood?
- [ ] Trace context is generated/injected by SDK without copying old spans or double-injecting?
- [ ] HTTPS, tokens, baggage/tracestate, redirects, and trust boundaries are protected?
- [ ] Retries enforce error classification, backoff/jitter, deadlines, and `Retry-After`?
- [ ] 409 mismatch, 202 operation status, and unknown outcomes have dedicated branches?
- [ ] Server/provider implements durable deduplication and tenant authorization rather than just reading headers?
- [ ] Tests cover headers, concurrency, post-commit timeouts, and provider receipts?

**Conclusion:** **Trace context** tracks a request's journey, whereas **`Idempotency-Key`** keeps a business intent from duplicating across retries. Java HttpClient, Spring RestClient, and WebClient can all carry both, provided instrumentation manages traces, keys stay anchored to intents, and **retries occur only where server/provider contracts publish and test safety guarantees**.
