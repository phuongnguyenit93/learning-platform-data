# Regression Testing Timeouts, Retries, Redirects, Cookies, and Resource Release

An application migrating from JDK HttpClient to Apache HttpClient 5, from `RestTemplate` to `RestClient`, or swapping a `WebClient` connector may still compile and return `200 OK` on the happy path while changing production behavior: timeouts start counting from a different point, POSTs retry unexpectedly, redirects carry `Authorization` to a different host, tenant A's cookies leak to tenant B, or unclosed response bodies exhaust the pool. **Migration regression testing must prove the observable contract of the HTTP client is preserved**, even under slow networks, errors, redirects, and cancellations.

This lesson belongs to the **Client Migration** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module—designing reliable HTTP clients from URI, headers, methods, and responses to authentication, timeouts, retries, and connection management; practicing JDK HttpClient, Spring `RestClient`/`WebClient`, error handling, observability, and testing abnormal network conditions. The direct topic is **regression testing timeouts, retries, redirects, cookies, and resource release** when swapping implementations or upgrading library versions.

> **Principle:** Lock down the contract before changing the client; run the exact same test suite against both old and new implementations; inject reproducible faults; assert HTTP/business outcomes and resource recovery across every terminal path. Compare **meaningful behavior** rather than forcing two libraries to throw the identical exception class or manage connections identically internally.

Examples use Java 17+/21, JUnit 5, OkHttp `MockWebServer` 4.x, Spring Framework, Apache HttpClient 5, and Reactor Netty. Dependency/API signatures must match your project's actual versions. Hostnames, cookies, IDs, and secrets in this lesson are test data.

## 1. Why Does Migration Need Contract-Based Regression Tests?

~~~mermaid
flowchart TD
    A["Business gateway API"] --> B["Old HTTP client"]
    A --> C["New HTTP client"]
    B --> D["Old transport + pool + cookie state"]
    C --> E["New transport + pool + cookie state"]
    D --> F["Observable behavior"]
    E --> F
    F --> G["Status, body, timing, retries, redirects, cookies, cleanup"]
~~~

If you only verify compilation and one successful GET, you miss:

- Old connect timeout was 500ms while the new client waits 5s.
- POST auto-retries after a socket reset even though the server committed.
- 302 redirect turns POST into GET, or 307 fails to replay the body.
- The new client stops persisting cookies between requests like the old implementation did.
- A singleton cookie jar gets shared across tenants.
- Cross-origin redirects send unauthorized `Authorization`/`Cookie` headers.
- Error response bodies are neither consumed nor closed.
- Cancelling `WebClient` fails to release pooled `DataBuffer`s.
- Pool `leased`/`pending` counts climb after every test round.

### 1.1. Contract Dimensions to Lock Down First

| Group | Contract to Describe |
| --- | --- |
| Request | URI normalization, method, headers, body encoding |
| Timeout | Pool acquire, connect, TLS, response headers, body idle, overall deadline |
| Retry | Eligible methods/statuses/errors, attempts, backoff, `Retry-After`, idempotency |
| Redirect | Status codes, max hops, method/body semantics, allowed origins |
| Cookies | Store scope, domain/path/secure/expiry, persistence, isolation |
| Response | Status/error mapping, decoding, body size cap, streaming |
| Resources | Body/stream/buffer/lease release on success/error/timeout/cancel |
| Security | TLS, proxy, auth forwarding, cookie forwarding, SSRF |
| Observability | Error categories, attempt counts, dependency labels, zero secret leakage |

### 1.2. Regression Parity Does Not Mean Identical Internals

For example, Apache might throw `ConnectionRequestTimeoutException` while Reactor Netty throws `PoolAcquireTimeoutException`. Both satisfy the contract **"fail to acquire a slot within 500ms and classify as pool-acquire timeout."** Tests should assert the error category, elapsed upper bound, request arrival/non-arrival, and resource recovery rather than forcing identical exception classes.

## 2. Migration Test Harness: One Contract Suite Across Multiple Clients

Separate the business API from transport:

~~~java
public interface InventoryHttpGateway {
    StockResponse getStock(String sku);
    OrderResult createOrder(CreateOrder request, String idempotencyKey);
}
~~~

Implement this interface for both old and new clients; contract tests invoke both. Tests need not care whether the underlying client is JDK, Apache, `RestClient`, or `WebClient`.

### 2.1. Parameterized Contract Tests

~~~java
import java.util.stream.Stream;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;

record GatewayFixture(
        String name,
        InventoryHttpGateway gateway) {}

class InventoryGatewayContractTest {
    static Stream<GatewayFixture> implementations() {
        return Stream.of(
                new GatewayFixture("old-client", oldGateway()),
                new GatewayFixture("new-client", newGateway()));
    }

    @ParameterizedTest(name = "{0}")
    @MethodSource("implementations")
    void successfulReadPreservesContract(
            GatewayFixture fixture) {
        StockResponse response =
                fixture.gateway().getStock("SKU-42");

        assertEquals("SKU-42", response.sku());
        assertTrue(response.available());
    }
}
~~~

`oldGateway()` and `newGateway()` are fixture factories in the test project. For each test case, create **fresh client state**, fake servers, and separate cookie stores; never share a mutable client/cookie jar across tests unless specifically verifying persistence.

### 2.2. What Should Be Compared

- Business result/status/body schema.
- Request method/path/headers/body arriving at the server.
- Number of physical attempts and side effects.
- Timing staying within budgets.
- Redirect destinations and actual sent headers.
- Cookie state per origin/tenant.
- Pool/buffer state after terminal events.
- Error categories and retryability.

Exact error messages, thread names, socket reuse IDs, header order, and internal event-loop details do not need to match across libraries.

## 3. Building Deterministic Fake Servers

Test network behavior with local servers, never depending on the Internet or production dependencies.

### 3.1. `MockWebServer` Response Sequences

~~~java
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

try (MockWebServer server = new MockWebServer()) {
    server.enqueue(new MockResponse()
            .setResponseCode(503)
            .setHeader("Retry-After", "0")
            .setBody("{\"error\":\"temporary\"}"));
    server.enqueue(new MockResponse()
            .setResponseCode(200)
            .setBody("{\"available\":true}"));
    server.start();

    String baseUrl = server.url("/").toString();
    // Create gateway/client pointing to baseUrl in test.
}
~~~

### 3.2. Latches Instead of Fixed Sleeps

Use `takeRequest(timeout)`, `CountDownLatch`, `QueueDispatcher`, or test server handlers with latches to synchronize:

- Request arrived at the server.
- Server sent headers.
- Server is holding the body stream open.
- Client cancelled/closed.
- Server is allowed to send the rest of the body.

Never use `Thread.sleep(2000)` assuming a request reached the server. Fixed sleeps make tests slow and flaky; tests should wait on **observable signals** with bounded deadlines.

### 3.3. One Server or Two Servers?

Cross-origin redirects and cookie isolation require at least two origins/ports:

~~~text
origin A: http://127.0.0.1:portA
origin B: http://127.0.0.1:portB

A /start -> 302 Location: B/target
B /target -> capture Authorization, Cookie, custom headers
~~~

Two ports on loopback are still **two distinct origins**. Never fake hostname aliases unless the client resolver is configured explicitly; capture exact headers at B to prove no leak occurred.

## 4. Timeouts: Distinguish Every Phase

There is no single "timeout." A logical call can pass through:

~~~text
Overall deadline
  + pool/connection acquire
  + DNS resolution
  + TCP connect
  + TLS handshake
  + wait for response headers
  + read response body (idle gaps)
  + decode / downstream processing
~~~

| Phase | Fault Fixture | Assertion |
| --- | --- | --- |
| Pool acquire | Hold lease A, call B | B fails within acquire budget; server never receives B |
| Connect | Unaccepting test destination | Connect failure/timeout within budget |
| TLS | Test server stalls handshake or presents wrong cert | Handshake deadline/fail closed |
| Response headers | Server accepts request then holds headers | Request/response deadline |
| Body read | Headers return immediately, body drips or stalls | Read-idle/overall timeout per contract |
| Overall | Each phase moderately slow, total exceeds deadline | Call ends before global deadline |

### 4.1. Defining Contracts via Elapsed Upper Bounds

~~~text
pool acquire timeout: 400ms
connect timeout: 700ms
response/header timeout: 2s
overall operation deadline: 3s
test assertion upper bound: phase budget + scheduler margin
~~~

These are **illustrative fixtures**. CI runners are not real-time; avoid asserting exact `400ms ± 5ms`. Assert the right phase error and completion under a margin-adjusted upper bound, e.g., 1.5s for a 400ms acquire timeout. Verify server arrival to confirm whether the request went out.

### 4.2. JDK HttpClient Timeouts

~~~java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofMillis(700))
        .build();

HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(2))
        .GET()
        .build();
~~~

`connectTimeout` lives on the client; `HttpRequest.timeout` lives on the request. With `BodyHandlers.ofInputStream()` or `ofPublisher()`, the response may return to the caller before the body stream finishes consuming; test the body-read lifecycle and application deadline separately. Never assume `request.timeout` guards every custom streaming consumer to EOF with identical semantics across all JDK versions.

### 4.3. Apache HttpClient 5 Timeouts

Apache separates connection-request (pool lease), connect, and response/socket timeouts. Configuration APIs vary across minor versions, so tests should invoke your real factory and verify behavior against a fake server. When changing versions, verify the right `Timeout`/`ConnectionConfig`/`RequestConfig` took effect rather than just checking bean fields.

### 4.4. Reactor Netty Response Timeout

Reactor Netty's `HttpClient.responseTimeout(Duration)` bounds time between network-level reads per connector version/semantics; never automatically equate it with a global deadline from start to business completion. Combine acquire timeout, connect timeout, response timeout, and an application-layer deadline.

### 4.5. Timeout Tests Need Positive and Negative Controls

Each phase test should include:

1. **Positive control:** fast response, call succeeds.
2. **Fault case:** intentionally slow down only the target phase.
3. **Negative control:** faults in other phases are not misclassified.
4. **Recovery:** a follow-up request succeeds after timeout/cancellation.

For example, a response-header timeout test should not assert only `TimeoutException`; server logs must prove the request arrived before headers were delayed. For pool-acquire timeout, prove the server never received request B.

## 5. Retries: Check Actual Wire Sends, Not Just Final Results

A client can return a final `200` after firing three physical requests. Asserting only the final DTO allows migrations to introduce duplicate writes, higher latency, and downstream load spikes silently.

### 5.1. Distinguish Logical Calls from Physical Attempts

~~~text
Logical operation: reserve inventory
  attempt 1 -> 503
  backoff
  attempt 2 -> 503
  backoff
  attempt 3 -> 200

Business result: success
Physical HTTP requests: 3
~~~

Each attempt must be observable in test servers, metrics, and traces; the logical operation returns one business result. Never let library-level retries stack atop service-layer, gateway, or message-consumer retries.

### 5.2. Retry Matrix to Lock Down

| Failure | Retry? | Conditions |
| --- | --- | --- |
| Pool acquire timeout before sending request | Possibly | Deadline remains, operation safe |
| Connect failure before request bytes sent | Possibly | Client knows request was not processed or operation is idempotent |
| Read timeout after sending request | Not automatically | Outcome may be ambiguous |
| HTTP 429 | Possibly | Honor `Retry-After`/quota/deadline |
| HTTP 502/503/504 | Possibly | Method/body replayable, retry budget remains |
| HTTP 400/401/403/404/422 | Normally no | Fix request/auth/resource; not transient |
| TLS certificate/hostname failure | No | Security/config failure |
| JSON decode/schema failure | No by default | Retries normally repeat the same error |
| Caller/shutdown cancellation | No | Do not issue new work after cancel/drain |

This is an example policy; business contracts define which statuses are transient. Never retry every caught exception simply because "the HTTP client threw."

### 5.3. Retrying Non-Idempotent POSTs Is a Major Risk

~~~text
Orders -> POST /payments (attempt 1)
Payment service commits payment
Network drops response before Orders receives it
Orders sees read timeout
Orders retries POST (attempt 2)
Payment service commits a second payment
~~~

A read timeout does not prove the server never received the request. For side-effecting POSTs, use server-enforced idempotency keys/operation IDs or query/reconcile status before retrying. Sending an `Idempotency-Key` header alone is insufficient; the server must implement deduplication and retention semantics.

### 5.4. Is the Request Body Replayable?

Retries can resend a body only when the source remains usable:

- Byte arrays/Strings/immutable serialized DTOs: normally regenerate body per attempt.
- Files: reopen/seek to start per attempt, verifying the file hasn't mutated.
- One-shot `InputStream`: cannot replay without bounded buffering/teeing.
- Reactive publishers: may be cold/replayable or hot/one-shot; verify subscription semantics.
- Multipart uploads: boundary, file streams, and idempotency must be tested.

Never buffer bodies unboundedly just to enable retries. For large payloads, use resumable uploads/chunk IDs or disable automatic retries.

### 5.5. `Retry-After`

HTTP `Retry-After` may carry integer seconds or an HTTP date. Tests must verify:

1. Server returns `429`/`503` with `Retry-After`.
2. Client does not retry sooner than allowed by policy.
3. Delay never exceeds remaining deadline; capped if the date is far in the future.
4. Invalid headers neither crash parsers nor sleep infinitely.
5. Cancellation/shutdown during backoff aborts scheduled retries.

Avoid `Thread.sleep` on request threads for backoff in concurrent apps; use schedulers/async delays supporting cancellation and deadlines.

### 5.6. Testing Attempt Counts and Side Effects

~~~java
try (MockWebServer server = new MockWebServer()) {
    server.enqueue(new MockResponse().setResponseCode(503));
    server.enqueue(new MockResponse().setResponseCode(503));
    server.enqueue(new MockResponse().setResponseCode(200)
            .setBody("{\"available\":true}"));
    server.start();

    StockResponse result = gateway(server.url("/").toString())
            .getStockWithRetry("SKU-42");

    assertTrue(result.available());
    assertEquals(3, server.getRequestCount());
}
~~~

`getRequestCount()` here is total requests received by `MockWebServer`. Production-grade tests also assert each request shares the same logical correlation/idempotency key, attempt counters match policy, delays fall within expected windows, and no fourth request arrives.

## 6. Retries Must Not Stack Across Layers

If the HTTP library allows 2 attempts, service retries allow 3 attempts, and queue redelivery allows 4 attempts, worst-case calls reach `2 × 3 × 4 = 24`. That is retry amplification.

~~~mermaid
flowchart TD
    A["Message delivery: up to 4"] --> B["Service retry: up to 3"]
    B --> C["HTTP client retry: up to 2"]
    C --> D["Upstream physical attempts: up to 24"]
~~~

### 6.1. Single Retry Owner Contract

Pick one layer to own retries per failure class:

- HTTP transport can safely retry connect failures before bytes are sent.
- Service layer owns business-aware retries with idempotency/deadlines.
- Queue consumer owns job/message redelivery with durable state.
- Other layers do not re-retry the same operation.

When multi-layer retries are unavoidable, compute total attempts/deadlines and test the end-to-end upper bound.

### 6.2. Testing Retry Storms

Mock server returns 503 continuously; run N concurrent callers:

- Count physical requests on the server.
- Verify max attempts per logical operation.
- Verify backoff/jitter spreads load per policy.
- Verify deadlines cap total duration.
- Verify cancellation stops scheduled retries.
- Verify pool pending/active return to baseline after tests finish.

Do not assert exact random jitter values; assert values lie within range and total request rate stays within quota.

## 7. Redirects: Status Codes Carry Different Semantics

Redirects do more than change URLs—methods and bodies can change too:

| Status | Common Redirect Semantics | What to Test |
| --- | --- | --- |
| 301 | Permanent; POST handling may switch to GET per compatibility policy | Method/body and caching |
| 302 | Found; legacy clients often switch POST to GET | Method/body |
| 303 | Follow-up is normally GET (or HEAD) | Do not resend POST body |
| 307 | Temporary; preserves method/body | Body must be replayable |
| 308 | Permanent; preserves method/body | Body must be replayable, cache semantics |

Exact behavior depends on client/version/redirect strategy. Never test only `302` and extrapolate to all redirect statuses.

### 7.1. Redirect Policy Is Security Policy

- Disable redirects if destinations must be tightly controlled.
- Cap max hops and detect loops.
- Allowlist scheme/host/port per dependency.
- Revalidate DNS/IP/SSRF policy on the new destination.
- Never forward `Authorization`, `Proxy-Authorization`, `Cookie`, or internal headers to untrusted origins.
- On HTTPS → HTTP, never downgrade credentials or sensitive data.
- Log sanitized redirect chains, never raw signed URLs or token queries.

### 7.2. JDK HttpClient Redirect Modes

~~~java
HttpClient client = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
~~~

JDK offers `NEVER`, `NORMAL`, and `ALWAYS`. `NORMAL` blocks HTTPS → HTTP downgrades per JDK policy; `ALWAYS` follows more broadly. None of these **replace destination allowlists or auth policies**. Inspect actual requests, methods, and headers at the destination rather than asserting builder getters.

### 7.3. Apache/Spring Redirect Behavior

Apache HttpClient 5 has its own redirect strategies/configs; Spring `RestClient`/`WebClient` depend on their request factory/connector. Do not assume `RestClient` automatically follows redirects like JDK or Apache. Identify the redirect owner (transport vs. application) and avoid following twice at two layers.

### 7.4. Cross-Origin Redirect Test

Start servers A and B on two ports:

1. A returns `302 Location: http://127.0.0.1:portB/target`.
2. Initial request carries `Authorization: Bearer fake-secret`, `Cookie`, and `X-Correlation-ID`.
3. B captures all request headers.
4. Assert sensitive headers are stripped per policy; only permitted headers remain.
5. Test 307/308 separately to verify method/body replay per contract.

Never assert only the final `200`; what matters is **what got sent to B**.

### 7.5. Redirect Loops and Hop Limits

Mock A → B → A → B; assert the client halts after max hops and classifies as redirect-loop/max-redirects. Never let redirect loops hold threads or burn retry budgets infinitely.

## 8. Redirects Affect Cookies and Authentication

Cookies match by domain/path/secure attributes; `Authorization` is typically managed per origin/auth strategy. A same-host redirect to a different path can send a different set of cookies; a cross-host redirect must never casually carry credentials.

| Scenario | Expectation to Verify |
| --- | --- |
| Same-origin, path matches cookie `Path` | Valid cookie is sent |
| Same-origin, path outside cookie `Path` | Cookie is not sent |
| Host-only cookie redirecting to subdomain | Not sent to subdomain |
| Domain cookie matching domain | Sent if valid/secure rules pass |
| HTTPS → HTTP with `Secure` cookie | `Secure` cookie not sent over HTTP |
| Cross-origin redirect | `Authorization`/cookies not leaked per policy |
| 307/308 preserving POST body | Auth/cookies follow destination policy; body replayability verified separately |

Never assume all Java HTTP clients enforce `SameSite` like browsers; server-side Java HTTP clients are not browser security contexts.

## 9. Cookie Jars: Persistence, Scope, and Isolation

Cookies are state across requests. During migration, a new implementation may stop storing cookies, store them in a different scope, or automatically send cookies to unintended destinations.

### 9.1. Attributes to Test

| Attribute | Meaning | Regression Case |
| --- | --- | --- |
| Name/Value | Key/value pair | Multiple cookies in one response |
| Domain | Permitted hosts/domains | Host-only vs. domain cookie |
| Path | Request paths receiving cookie | API path vs. admin path |
| Secure | Send over secure transport only | HTTPS vs. HTTP |
| HttpOnly | Hidden from browser JS | Does not prevent Java HTTP client from sending |
| Max-Age | Lifetime in seconds | Expires after duration |
| Expires | Expiration date | Expires per clock/date |
| SameSite | Browser cross-site policy | Java clients do not behave like browsers by default |

**Cookies are not port-scoped.** Two URLs on the same host/path with different ports can still share cookies under domain/path rules, whereas HTTP origins comprise scheme, host, and port. Thus "cross-origin redirect" does not automatically mean cookies are stripped. Tests must exercise real host/domain semantics rather than differing ports alone when claiming cookie isolation.

### 9.2. JDK HttpClient Uses `CookieHandler`

~~~java
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.http.HttpClient;

CookieManager cookieManager =
        new CookieManager(null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

HttpClient client = HttpClient.newBuilder()
        .cookieHandler(cookieManager)
        .build();
~~~

This `CookieManager` keeps an in-memory cookie store. Reusing the same client/manager persists sessions across calls; create separate managers per tenant/session when isolation is needed. `CookiePolicy.ACCEPT_ORIGINAL_SERVER` is Java's `CookieHandler` policy, not an application authorization policy.

### 9.3. Apache HttpClient 5 `CookieStore`

~~~java
import org.apache.hc.client5.http.cookie.BasicCookieStore;
import org.apache.hc.client5.http.impl.classic.HttpClients;

BasicCookieStore cookieStore = new BasicCookieStore();

CloseableHttpClient client = HttpClients.custom()
        .setDefaultCookieStore(cookieStore)
        .build();
~~~

The cookie store is state attached to client context/config. Sharing one `BasicCookieStore` across tenant users leaks session cookies. Design per-authenticated-session stores or controlled client isolation; never let one mutable singleton store hold every user's cookies.

### 9.4. `WebClient` Is Not Automatically a Browser Cookie Jar

The `WebClient` facade does not promise a persistent browser-like cookie store. Cookie behavior depends on the connector and custom filters/client state. If session persistence is needed, build an explicit cookie abstraction (parsing `Set-Cookie`, selecting `Cookie` per URI, updating the jar) or use a verified cookie-aware connector. Never copy inbound browser `Cookie` headers blindly to all outbound dependencies.

### 9.5. Testing Cookie Persistence

~~~java
try (MockWebServer server = new MockWebServer()) {
    server.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Set-Cookie", "sid=test-123; Path=/; HttpOnly"));
    server.enqueue(new MockResponse()
            .setResponseCode(200)
            .setBody("ok"));
    server.start();

    // Configure client with cookie store.
    client.send(firstRequest, bodyHandler);
    client.send(secondRequest, bodyHandler);

    RecordedRequest first = server.takeRequest();
    RecordedRequest second = server.takeRequest();
    assertNull(first.getHeader("Cookie"));
    assertEquals("sid=test-123", second.getHeader("Cookie"));
}
~~~

This is a **skeleton**: `client`, requests, and body handler depend on implementation. When testing `CookieManager`/Apache `CookieStore`, reuse the same store and client across both calls. Never assert cookie pair ordering unless required by contract.

### 9.6. Testing Path/Domain/Secure/Expiry

Create independent cookies:

- `sidRoot=1; Path=/` sent to both API and admin paths.
- `sidScoped=2; Path=/api` sent to nested API paths, not admin paths.
- `sidSecure=3; Secure` sent only over HTTPS.
- Host-only cookie from `localhost` not sent to `127.0.0.1`.
- `Max-Age=0` deletes the existing cookie.
- Expired cookies not sent once clock/test policy crosses expiry.

Inject clocks/test fixtures to control expiry where the cookie store API permits; avoid sleeping minutes in CI just to test `Max-Age`.

### 9.7. Testing Tenant/Session Isolation

~~~text
Tenant A -> CookieStore A -> sid=A
Tenant B -> CookieStore B -> sid=B

Request A -> upstream receives sid=A
Request B -> upstream receives sid=B
Concurrent A/B -> never cross-send
~~~

Run concurrent requests and assert the fake server receives each tenant's exact cookie. Also test logout/session clearing and expiry. Sequential A-then-B tests can miss races on a shared mutable store.

### 9.8. `HttpOnly` and `SameSite` Are Not Authorization

`HttpOnly` mainly blocks browser JavaScript from reading cookies; server-side Java HTTP clients still store/send them when permitted by the jar. `SameSite` is a browser navigation/site policy; never assume JDK/Apache/OkHttp enforce full browser rules. Authorization and CSRF defenses must be enforced independently by the server/API contract.

## 10. Cookie Migration: Frequently Lost Behaviors

| Change | Regression Risk | Test |
| --- | --- | --- |
| `RestTemplate` → `RestClient` | Request factory/cookie state changes | `Set-Cookie` followed by next request |
| JDK HttpClient → Apache | `CookieManager` becomes `CookieStore` | Domain/path/secure/expiry |
| Apache → `WebClient` | Connector lacks default persistent jar | Explicit jar/filters |
| Singleton client → per-request client | Cookie persistence vanishes | Session continuity |
| Shared client → multi-tenant | Cookie state leaks across tenants | Concurrent isolation |
| Auto redirect → manual redirect | Cookie selection at new hop changes | Capture all hops |
| HTTP → HTTPS | `Secure` cookies start being sent | TLS/secure attribute test |
| Host alias change | Host-only/domain matching shifts | Hostname-based tests |
| Cookie parser/library upgrade | Expires/quoted values/attributes shift | RFC 6265 fixtures |

Cookie stores need policies for memory lifetime, persistence across restarts, encryption at rest if persisted, logout/rotation, and size limits. Never serialize session cookies into logs or config snapshots.

## 11. Response Bodies and Resource Release After Migration

An implementation may decode bodies properly yet leak underlying resources. Regression suites must verify every branch:

| Terminal Path | Body/Resource to Close |
| --- | --- |
| 2xx success, buffered DTO | Decoder finishes consuming |
| 4xx/5xx error handler | Bounded consume or close error body |
| Redirect follow | Release intermediate response bodies |
| Retry | Release prior attempt's response before backoff per policy |
| Timeout before headers | Cancel exchange/pending waiter |
| Timeout after headers | Cancel/close body stream |
| Caller cancellation | Clean up subscription/future/body/buffers |
| Decode exception | Release response body and pooled buffers |
| Oversized response | Stop at byte cap, close/cancel |
| Application shutdown | Clean up in-flight bodies before disposing pool |

### 11.1. JDK HttpClient `InputStream` Ownership

~~~java
HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    return decodeBounded(body, 1024 * 1024);
}
~~~

Even on error status codes, close the body. `ofString()`/`ofByteArray()` buffer the entire body; use only for bounded payloads. With `sendAsync` returning `InputStream`, future completion does not mean the stream is closed.

### 11.2. Apache HttpClient 5

~~~java
try (CloseableHttpResponse response =
             apacheClient.execute(request)) {
    int status = response.getCode();
    if (status >= 400) {
        throw mapError(status, response.getEntity());
    }
    return decodeBounded(response.getEntity());
}
~~~

`mapError` must consume the error entity boundedly or let the response close; never leak the entity stream outside scope. If a helper throws before closing, `try-with-resources` still closes the response.

### 11.3. `RestClient` `exchange` Callback

~~~java
return restClient.get()
        .uri("/file/{id}", id)
        .exchange((request, response) -> {
            try (InputStream body = response.getBody()) {
                return copyBounded(body, destination);
            }
        });
~~~

Never return the `InputStream` outside the callback to read after the framework closes the response. For long-lived streaming, design a dedicated streaming ownership API and test its lifecycle.

### 11.4. `WebClient` `DataBuffer`

~~~java
return webClient.get()
        .uri("/large")
        .retrieve()
        .bodyToFlux(DataBuffer.class)
        .doOnNext(buffer -> {
            try {
                writeChunk(buffer);
            } finally {
                DataBufferUtils.release(buffer);
            }
        })
        .doOnDiscard(
                DataBuffer.class,
                DataBufferUtils::release)
        .then();
~~~

This illustrates ownership when an application receives raw `DataBuffer`s. Check exact connector/codec and API versions: never double-release if the framework already consumed/released, never release before finishing writes, and clean up discarded buffers on cancel/error.

### 11.5. OkHttp Response Body

~~~java
try (okhttp3.Response response =
             okHttpClient.newCall(request).execute()) {
    if (!response.isSuccessful()) {
        throw new IOException("HTTP " + response.code());
    }
    try (ResponseBody body = response.body()) {
        return decodeBounded(body.byteStream());
    }
}
~~~

OkHttp `Response` is closeable and its body stream must be closed; avoid body leaks when migrating from another client to OkHttp. Avoid calling `body.string()` and then trying to read again, as the stream can normally be consumed once.

## 12. Intermediate Responses: Redirects and Retries Must Also Release

A redirect chain or retry loop can receive several response bodies before the final response. Each intermediate response must be consumed/closed per contract before continuing:

~~~text
attempt 1 -> 503 + error body -> release
attempt 2 -> 302 + redirect body -> release
redirect target -> 200 + success body -> consume/close
~~~

Do not close only the final response. If the application implements redirect/retry manually, it owns each intermediate response. If the transport follows automatically, verify the transport handled intermediate bodies; never double-consume a body already freed by transport.

### 12.1. Body Size Caps

An error response can carry a huge body. Test:

- Declared `Content-Length` exceeding cap.
- Chunked body without `Content-Length` exceeding cap.
- Compressed response small on the wire yet huge when decompressed.
- Decoder failure mid-body.
- Caller cancelling mid-chunk.

Limits must be enforced on **post-decompression / actually consumed bytes** if memory/disk resources hold decompressed data. Never trust server-declared `Content-Length` alone.

### 12.2. Pool Recovery Assertions

After every success, error, redirect, retry, timeout, or cancellation:

1. Pool `leased`/`active` returns to expected state.
2. Pending acquires are not stuck indefinitely.
3. `DataBuffer`/native memory does not climb monotonically over loops.
4. A follow-up request to the same dependency finishes within deadline.
5. Client shutdown does not hang due to unclosed resource owners.

It is not mandatory that the exact same TCP socket be reused after an early close; transports may discard closed sockets. What is mandatory is that leases/streams/buffers are freed and the client recovers.

## 13. Testing Redirect Method and Body Semantics

Send a POST with an identifiable payload and test each status individually. Never lump 301/302/303/307/308 into one assertion.

### 13.1. Method Capture With `MockWebServer`

~~~java
try (MockWebServer server = new MockWebServer()) {
    server.enqueue(new MockResponse()
            .setResponseCode(307)
            .setHeader("Location", "/target"));
    server.enqueue(new MockResponse()
            .setResponseCode(200)
            .setBody("ok"));
    server.start();

    // Client redirect policy enabled intentionally.
    Response result = gateway(server.url("/").toString())
            .postWithRedirect("/start", "payload-42");

    RecordedRequest first = server.takeRequest();
    RecordedRequest second = server.takeRequest();

    assertEquals("POST", first.getMethod());
    assertEquals("POST", second.getMethod());
    assertEquals("payload-42", first.getBody().readUtf8());
    assertEquals("payload-42", second.getBody().readUtf8());
}
~~~

This is a skeleton: `gateway` is the adapter under test. For 307, the test requires preserving method/body when following redirects; the body must be replayable. If the client does not support body replay, it should cleanly reject the redirect/error rather than sending an empty body.

### 13.2. Testing 301, 302, and 303 Separately

For each status:

1. Enqueue redirect from start endpoint to target endpoint.
2. Send a POST with payload.
3. Capture method/body at hop 2.
4. Assert exact behavior matching the pinned policy for that client/version.
5. Assert side effects at the target occur strictly per contract.

Many clients have legacy behavior rewriting POST to GET on 301/302/303; do not hardcode a single assumption across all transports. If migration needs to preserve business semantics, the app can disable auto-redirects and handle them manually per allowlist/status.

### 13.3. Redirect Bodies and Resource Cleanup

Mock a redirect response with a large/slow body; after the client follows the redirect:

- The intermediate response body is drained/closed by transport or the connection is cleanly discarded.
- The target response is consumed/closed.
- Pool `leased`/`pending` return to baseline.
- Repeating redirect chains does not exhaust the pool.

## 14. Testing Cross-Origin Redirects for Zero Credential Leakage

Use two `MockWebServer` instances on two hostnames/ports:

~~~java
try (MockWebServer originA = new MockWebServer();
     MockWebServer originB = new MockWebServer()) {
    originA.start();
    originB.start();

    originA.enqueue(new MockResponse()
            .setResponseCode(302)
            .setHeader("Location",
                    originB.url("/target").toString()));
    originB.enqueue(new MockResponse()
            .setResponseCode(200)
            .setBody("ok"));

    // Send request to originA, then capture requests on both.
}
~~~

The example uses two ports, though `MockWebServer` URLs default to the same loopback host. For cookie host isolation, switch one URL host to `localhost` and keep the other as `127.0.0.1` (both resolve to loopback); for `Authorization` redirects, two distinct ports suffice to test origin policy.

### 14.1. Required Assertions

- Origin A receives `Authorization`/`Cookie` per the original request.
- Origin B receives only policy-permitted headers.
- `Authorization` and `Proxy-Authorization` are never forwarded to another origin.
- Cookie jars send only cookies matching host/domain/path/secure rules.
- Internal headers (tenant principal, trace baggage, private correlation) do not leak if prohibited by policy.
- HTTPS → HTTP redirects are rejected or strip sensitive data per contract.
- Redirect loops/max hops are bounded.

**Caution:** Cookies are not port-scoped. If origins A and B differ only in port on the same host, cookies may still match both under domain/path rules; test cross-host cookie isolation using distinct hostnames, and maintain a separate same-host/different-port test to verify exact semantics.

### 14.2. Testing JDK Redirect Modes

~~~java
HttpClient noRedirect = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpResponse<String> response = noRedirect.send(
        request, HttpResponse.BodyHandlers.ofString());

assertEquals(302, response.statusCode());
~~~

With `NEVER`, tests prove the client returns the redirect response for the application to handle. Add tests for `NORMAL`/`ALWAYS` when used, checking requests at both servers. Do not only assert the builder getter, as the actual call path might use a different client instance.

## 15. Cookie Regression Tests by URI and Session

### 15.1. Cookie Path

Server sets two cookies:

~~~http
Set-Cookie: root=R; Path=/
Set-Cookie: api=A; Path=/api
~~~

Then send requests to `/api/orders` and `/admin`. Expected:

| Request Path | `Cookie` Header |
| --- | --- |
| `/api/orders` | `root=R; api=A` |
| `/admin` | `root=R` |

Never assert cookie pair order unless required by contract; parse the header into a map/set for comparison.

### 15.2. Cookie Domain and Port

1. Host-only cookie from `127.0.0.1` is not sent to `localhost`.
2. Domain cookie is sent only to hosts matching `Domain` rules.
3. Cookies are not port-scoped; same host on another port can still receive them.
4. `Secure` cookies are never sent over plain HTTP.
5. Expired or deleted cookies are not sent.

Tests must use real hostnames in the URL; manually overriding only the `Host` header may not alter cookie selection because `CookieHandler` inspects the URI host.

### 15.3. Session Persistence Across Multiple Requests

Test a sequence:

~~~text
GET login -> Set-Cookie: session=S1
GET profile -> Cookie: session=S1
POST logout -> Cookie: session=S1, response clears cookie
GET profile -> no session cookie
~~~

Expectations follow the server contract. Reuse the same cookie store across the sequence; swap in a fresh store between requests in a negative control to prove the test catches lost persistence.

### 15.4. Cross-User Isolation

~~~text
User A: login -> session=A
User B: login -> session=B
Concurrent requests:
  A/profile -> only session=A
  B/profile -> only session=B
~~~

Use barriers to execute concurrently and capture cookies on the server. If the client facade is a singleton, the cookie jar must not be a shared global store holding all users' sessions. If the contract uses one jar per tenant, test each jar's ownership and lifecycle.

### 15.5. Cookie Parser Compatibility

Use fixtures containing:

- Multiple `Set-Cookie` headers in one response.
- Quoted values and supported legacy cookie syntax; malformed comma/semicolon values must be rejected or handled consistently.
- `Expires` containing a comma inside the HTTP-date.
- Negative, zero, and positive `Max-Age`.
- Invalid or mismatched `Domain` attributes.
- `Path` not starting with a slash.
- Cookie names/values exceeding size limits.

Never parse `Set-Cookie` via naive `split(",")` because `Expires` dates contain commas and responses can carry multiple headers. Use a proper parser/cookie store and verify which cookies get sent on the next request.

## 16. Timeout Regression Tests: Independent Phases

### 16.1. Slow Response Headers

~~~java
try (MockWebServer server = new MockWebServer()) {
    server.enqueue(new MockResponse()
            .setHeadersDelay(2, TimeUnit.SECONDS)
            .setResponseCode(200)
            .setBody("late"));
    server.start();

    HttpRequest request = HttpRequest.newBuilder(
            server.url("/slow-headers").uri())
            .timeout(Duration.ofMillis(300))
            .GET()
            .build();

    assertThrows(HttpTimeoutException.class, () ->
            HttpClient.newHttpClient().send(
                    request,
                    HttpResponse.BodyHandlers.ofString()));
}
~~~

This is a JDK test fixture; add margin for CI/scheduler jitter. Server logs/captured requests prove the request arrived before headers were delayed. For Apache/`RestClient`/`WebClient`, build the equivalent test using the exact request factory/connector being migrated.

### 16.2. Slow Body After Headers Arrive

Enqueue a response that sends headers immediately and throttles the body in chunks. Read the body via a streaming handler; test read-idle/overall timeouts and close the stream on error. With JDK `ofInputStream`, `send` may return after headers, so test the **body consumer's** timeout/cancellation explicitly rather than only asserting future completion.

### 16.3. Pool Acquire Timeout

1. Pool `max=1`; request A holds its response body unclosed.
2. Request B starts; wait until pool pending count = 1.
3. Assert B has not appeared at `MockWebServer`.
4. B's acquire timeout fires within upper bound.
5. Close A; send C; assert C succeeds and `leased`/`pending` return to baseline.

### 16.4. Connect/TLS Timeouts

Use a controlled local test network/proxy fixture to delay connect or TLS handshake. Never rely on an Internet IP "that looks unreachable," since CI network behavior varies. Include a positive control with a valid cert and negative controls with untrusted certs/hostname mismatches.

### 16.5. Overall Deadline Across Retries

Make each attempt respond moderately slowly with configured backoff so combined attempts exceed the deadline. Assert the logical operation stops before the global budget rather than resetting full timeouts on every retry. Check server request counts to prove no further attempts run after deadline/cancellation.

## 17. Testing Retries: Attempt Counts, Delays, and Replay Safety

### 17.1. Status Retry Sequence

~~~text
503 -> 503 -> 200
Expected physical requests: 3
Expected business result: success
Expected logical operation: one
~~~

Include a case exceeding max attempts of 503; expected failure has a transient error category. Verify intermediate error bodies are released before backoff/next attempt.

### 17.2. Non-Retryable Cases

- 400/401/403/404/422 are not retried per contract.
- TLS hostname/certificate failures are not retried.
- JSON decode failures are not retried blindly.
- Caller cancellation/shutdown schedules no new attempts.
- POSTs without idempotency support never auto-retry after ambiguous read timeouts.

### 17.3. `Retry-After` Tests

Test both `Retry-After: 2` and HTTP-dates:

- Delay honors header yet is capped by operation deadline.
- Invalid/negative/malformed headers fall back per policy.
- Cancellation during backoff stops the next attempt.
- Concurrent callers do not trigger a retry storm.

To keep tests fast, inject a clock/scheduler abstraction or test retry policies with virtual time. Never change production policy to zero-delay just to speed up tests if that deviates from the contract.

### 17.4. Replayable Request Bodies

Give the POST body a sequence ID and record bytes on each attempt at the server. Assert every attempt sends identical bytes when retries are permitted. Use a one-shot `InputStream` fixture and assert the client **does not retry** when replay is impossible. For file uploads, modifying the file mid-attempt must fail or use an immutable snapshot; never send a altered payload under the same idempotency key.

### 17.5. Idempotency Contract

Fake server holds a map `Idempotency-Key -> result R`:

1. Attempt 1 receives key K and commits result R, yet the response drops.
2. Attempt 2 resends key K.
3. Server returns the same result R without incrementing the side-effect counter.
4. Test a different key K2 creates a distinct operation.
5. Expired key retention window is handled per documented policy.

This test requires server-side deduplication behavior; client-only tests cannot prove exactly-once semantics.

## 18. Resource-Release Regressions: Measure Across All Terminal Paths

Do not only check that bodies can be read. Verify the client returned resources after success, error, redirect, retry, timeout, and cancellation.

### 18.1. Apache `PoolStats` Baseline

With `PoolingHttpClientConnectionManager`, snapshot before and after tests:

~~~java
PoolStats before = manager.getTotalStats();

try (CloseableHttpResponse response =
             client.execute(new HttpGet(url))) {
    assertEquals(200, response.getCode());
    EntityUtils.consume(response.getEntity());
}

await().atMost(Duration.ofSeconds(2)).untilAsserted(() -> {
    PoolStats after = manager.getTotalStats();
    assertEquals(0, after.getLeased());
    assertEquals(0, after.getPending());
});
~~~

`await()` is an Awaitility-style helper in the test project; do not pull in a specific library if the project doesn't use Awaitility—replace with bounded-deadline polling. Do not assert `available` equals a fixed absolute count because idle eviction/keep-alive policies vary across clients.

### 18.2. Pool Exhaustion and Recovery

1. Pool `maxPerRoute = 1`.
2. Request A receives headers and holds its response body open.
3. Request B starts; assert `pending = 1` or acquire timeout per policy.
4. Close/cancel A.
5. Assert B finishes or times out within its assigned budget.
6. Send C; assert C succeeds.
7. Assert `leased`/`pending` return to baseline.

If the new client uses HTTP/2 multiplexing, test stream limits/cancellation rather than assuming one connection equals one request.

### 18.3. `WebClient` `DataBuffer` Leaks

Enable Netty's leak detector in the test profile:

~~~text
-Dio.netty.leakDetection.level=paranoid
~~~

`paranoid` carries high overhead; enable only in test/debug. Inspect leak detector logs alongside native-memory/pool metrics and repeated cancellation loops. Never treat "no warnings" as sufficient proof of zero leaks; ownership review and resource recovery assertions remain essential.

### 18.4. JDK `InputStream`

Send a slow response body, read one chunk, and close the `InputStream`. Then send a follow-up request. Assert the follow-up completes within deadline; do not require the identical TCP socket to be reused if the transport legitimately discards it after early close.

### 18.5. Response Errors and Decoder Failures

Enqueue:

- 500 with a small error body.
- 500 with an error body exceeding the cap.
- 200 with malformed JSON.
- 200 with a mid-stream disconnect.

Assert each branch returns the right error category, closes responses/bodies, and lets follow-up requests succeed.

## 19. Cancellation and Timeouts: Open Bodies Must Be Closed

### 19.1. Cancel Before Response Headers

Use `MockWebServer` `SocketPolicy.NO_RESPONSE` or a fake server holding requests open. Call `sendAsync`/`WebClient` publisher, wait until the server confirms request arrival, then cancel. Assert the future/subscription reaches terminal state and the client can still serve new requests.

### 19.2. Cancel After Response Headers

Server sends headers immediately and throttles the body slowly. Caller receives response/first chunk and then cancels:

- JDK: close `InputStream` or cancel the `BodyPublisher`/`BodySubscriber` subscription per API.
- Apache: close the response/entity stream.
- `RestClient`: consume/close inside callback; never return the stream outside.
- `WebClient`: cancel subscription and release owned/discarded buffers.
- OkHttp: close `Response`/`ResponseBody` or cancel `Call`.

### 19.3. Caller Timeout vs. Transport Timeout

An outer future timeout may only stop the caller from waiting without freeing an already-returned response body. Tests must verify the **transport exchange**, body owner, and pool metrics. With reactive `timeout` operators, cancellation usually propagates upstream, yet custom buffers/side tasks still need cleanup.

### 19.4. Do Not Assume the Server Stopped

After cancellation, the fake server may still finish processing a request it already received. Assert client resources are released; check business side effects/idempotency separately. Never rely on "server didn't write an access log after cancel" as your sole criterion.

## 20. Security Regressions: Auth, Cookies, and Redirects

When changing HTTP clients, redirect/auth/cookie forwarding defaults can change. Use fake servers capturing wire-level requests:

| Case | Original Request | Destination | Assertion |
| --- | --- | --- | --- |
| Same-origin redirect | `Authorization` + cookie | Same origin | Sent only per contract |
| Cross-origin redirect | `Authorization` + cookie | Different host | No credential leakage |
| HTTPS → HTTP | Bearer token | Cleartext origin | Reject or strip |
| Host-only cookie | `Set-Cookie` from host A | Host B | Not sent |
| Domain cookie | Domain match | Valid subdomain | Sent if rules pass |
| Proxy auth | `Proxy-Authorization` | Origin server | Never forwarded to origin |
| Internal correlation | Tenant/internal headers | Third-party host | Stripped per egress policy |
| Redirect to loopback/private IP | External URL | Internal target | SSRF policy rejects |

### 20.1. Authentication Challenges and Redirects

Test 401/407 challenges, token refreshes, and redirects separately. The client must never:

- Retry 401s with the same expired token infinitely.
- Send `Proxy-Authorization` to origins.
- Forward bearer tokens to untrusted origins.
- Put credentials into query strings on redirect.
- Fire concurrent token refreshes causing a refresh storm.

When using preemptive Basic/Bearer auth, verify auth scope by origin and destination allowlist. Never check only that the final response succeeded.

### 20.2. Cookies and CSRF

A cookie jar holds session transport state, not proof of request validity. If the server requires CSRF tokens/headers, test token fetch/refresh separately; never infer from passing cookie persistence that CSRF protection passes too. Java HTTP clients do not automatically enforce browser `SameSite`/navigation rules.

### 20.3. Negative TLS Tests

Run identical certificate fixtures against old and new clients:

- Trusted CA + matching SAN → success.
- Unknown CA/self-signed → fail.
- SAN mismatch → fail.
- Expired certificate → fail.
- mTLS missing/wrong client cert → fail.
- Proxy `CONNECT` with valid/invalid cert → matches policy.

Never disable hostname verification or use trust-all to pass migration tests.

## 21. Observability Regressions: Measuring Logical Operations and Physical Attempts

The new client might return valid responses yet lose metrics/traces or miscount attempts. Migration tests should verify:

- Each logical operation has a stable correlation/operation ID.
- Each physical attempt is counted accurately.
- Timeouts/errors distinguish pool acquire, connect, response headers, body read, and TLS.
- Redirect hops are identifiable without logging raw signed URLs.
- Status codes are recorded only once a response exists; transport errors never fabricate HTTP statuses.
- Trace/client spans are not duplicated by manual instrumentation + agents.
- Cookies, `Authorization`, request/response bodies, and secrets never appear in logs.

### 21.1. Bounded-Cardinality Metric Labels

Use dependency alias, method, route template, status class, and error category. Never put full URLs, query strings, trace IDs, correlation IDs, cookie values, or user IDs in metric labels. IDs belong in access-controlled structured logs/traces.

### 21.2. Comparing Attempts

~~~text
Logical operation: inventory.read
  attempt 1: 503
  attempt 2: 200

Expected:
  logical_calls_total += 1
  physical_attempts_total += 2
  retry_attempts_total += 1
  final_outcome = success
~~~

These are illustrative semantics; meter names depend on instrumentation. Tests can assert counters on a test meter registry and cross-check server request counts.

## 22. Comparing Old/New Behavior in a Result Matrix

Do not compare implementation internals; compare the contract:

| Dimension | Old Client | New Client | Acceptance |
| --- | --- | --- | --- |
| Success GET/POST | Captured | Captured | Same business semantics |
| Connect/response timeout | Measured | Measured | Within agreed budget |
| Pool acquire | Measured | Measured | Bounded, accurate error category |
| Retry count | Counted | Counted | No extra side effects |
| `Retry-After` | Observed | Observed | Policy preserved |
| 301/302/303 method | Captured | Captured | Matches explicit contract |
| 307/308 body replay | Captured | Captured | Replayed or safe failure |
| Cross-origin auth | Captured | Captured | Zero credential leak |
| Cookie persistence | Captured | Captured | Contract preserved |
| Cookie isolation | Captured | Captured | Zero cross-session leakage |
| Error body cleanup | Pool stats | Pool stats | Zero leaks |
| Cancel after headers | Recovery | Recovery | Follow-up request succeeds |
| Positive/negative TLS | Results | Results | Same trust policy |
| Proxy routing | Captured | Captured | Same egress policy |
| HTTP version | Negotiated | Negotiated | Meets explicit compatibility need |
| Traces/metrics | Exported | Exported | No duplicate/missing signals |

### 22.1. Avoid Blind Golden Snapshots

Header order, `Date`, `Server`, connection IDs, ephemeral ports, trace IDs, and cookie order can validly vary. Normalize volatile fields and assert semantics. If a golden file stores raw `Authorization`/`Cookie`, that is a secret leak in test artifacts; use fake tokens and redaction.

### 22.2. Tolerances Must Be Approved

Set acceptance thresholds for timeout latency, retry attempts, p95/p99, pool pending, and memory growth before running tests. Never widen a threshold after seeing a failure without explaining the regression. Record justification for every accepted behavioral difference.

## 23. Migration Regression Matrix

| # | Scenario | Evidence/Expected Result |
| ---: | --- | --- |
| 1 | Happy path GET | Accurate status/body/headers |
| 2 | Happy path POST | Accurate method/body, one side effect |
| 3 | Pool acquire timeout | Bounded wait, request never reaches server |
| 4 | Connect refused | Connect error category |
| 5 | Connect timeout | Bounded connect phase |
| 6 | TLS handshake failure | Fail closed |
| 7 | Delayed response headers | Accurate header/request timeout |
| 8 | Slow-drip body | Accurate read-idle/overall deadline |
| 9 | Overall deadline across retries | Zero attempts after deadline |
| 10 | 429 + `Retry-After` seconds | Accurate delay/budget |
| 11 | 503 + `Retry-After` date | Accurate date parser/cap |
| 12 | 503 → 503 → 200 | Exact attempt count |
| 13 | Max retries reached | Accurate final error |
| 14 | 400/401/403/404/422 | No unintended retries |
| 15 | TLS/hostname failure | No retries |
| 16 | Read timeout after POST | No blind duplicate write |
| 17 | Repeated idempotency key | Single side effect |
| 18 | One-shot body retry | Safely refused/no replay |
| 19 | Replayable file body | Identical bytes per attempt |
| 20 | 301 POST | Method/body per contract |
| 21 | 302 POST | Method/body per contract |
| 22 | 303 POST | Follow-up method per contract |
| 23 | 307 POST | Method/body preserved or safe failure |
| 24 | 308 POST | Method/body preserved or safe failure |
| 25 | Redirect loop | Max hops enforced |
| 26 | Cross-origin redirect | Zero auth/cookie leakage |
| 27 | HTTPS → HTTP redirect | Downgrade rejected/stripped |
| 28 | Large redirect body | Intermediate body released |
| 29 | Cookie `Set-Cookie` persistence | Next request sends cookie |
| 30 | Cookie `Path` | Accurate path selection |
| 31 | Cookie host-only/domain | Accurate host selection |
| 32 | Cookie `Secure` | Never sent over cleartext |
| 33 | Cookie expiry/`Max-Age=0` | Expired/cleared cookie absent |
| 34 | Cookie same host, different port | Domain/path semantics respected |
| 35 | Cookie tenant isolation | Zero cross-user/session leakage |
| 36 | Multiple `Set-Cookie` headers | All valid cookies parsed |
| 37 | `Expires` comma/quoted values | Parser compatibility |
| 38 | 2xx body close | Resources released |
| 39 | 4xx/5xx body close | Error path released |
| 40 | Decoder failure | Body/buffer cleanup |
| 41 | Oversized `Content-Length` | Rejected under cap |
| 42 | Chunked oversized body | Rejected under cap |
| 43 | Cancel before headers | Exchange cancelled, client recovers |
| 44 | Cancel after headers | Stream/body released |
| 45 | `WebClient` `DataBuffer` cancel | Zero buffer leak/double release |
| 46 | Pool `max=1`, pending | Waiter observed |
| 47 | Release first response | Next request succeeds |
| 48 | 100 repeated cancellations | No monotonic resource growth |
| 49 | Client shutdown with body open | Bounded close/cancel |
| 50 | Proxy route/`CONNECT` | Proper proxy and auth scope |
| 51 | Trace propagation | Accurate spans/attempt metrics |
| 52 | Old/new runtime dependency graph | Approved versions resolved |

### 23.1. Testing Tiers

| Test Level | What It Tests |
| --- | --- |
| Unit | Retry policy, redirect allowlist, cookie policy adapter, timeout budgets |
| Component | Client factory, request factory, cookie store ownership |
| Integration | `MockWebServer`/proxy/TLS + real transport |
| Concurrency | Cookie isolation, retry storms, pool pressure |
| Resource | Pool stats, `DataBuffer` leaks, body cleanup |
| Staging | Real DNS/proxy/service mesh/TLS, rollout |
| Canary | SLOs, errors, latency, retries, resource behavior |

Never use unit mocks to claim redirect header forwarding or TLS was tested; those require transport/network-level tests.

## 24. Migration Workflow: Baseline, Shadow, Canary, Cutover

### 24.1. Baseline Before Replacing the Client

Record:

- Artifact digest, JDK vendor/version, Spring Boot/Framework.
- Old client/library versions and resolved runtime dependency graph.
- Actual request factory/connector.
- Timeout/pool/retry/redirect/cookie/TLS/proxy settings.
- Traffic volume, status/error categories, latency p50/p95/p99.
- Ratio of physical attempts to logical calls.
- Cookie store scope and persistence contract.
- Pool leased/available/pending, active streams, native memory.
- Current test suite and known accepted behavioral differences.

### 24.2. Controlled Shadow Traffic

If running old and new clients side-by-side:

- Mirror only **read-only/idempotent** operations.
- Never send side-effecting POST/PUTs to a production shadow target unless the downstream has a sandbox/dedup contract.
- Never share mutable cookie jars or auth sessions between old and new clients.
- Redact headers/bodies and avoid mirroring unnecessary secrets.
- Compare status/schema/latency/redirects/cookie state over sampled traffic.

Shadow mode alone cannot prove write retry safety if the downstream genuinely executes side effects.

### 24.3. Canary Rollout

~~~text
Stage 0: unit + component + integration regression pass
Stage 1: canary 1% or one isolated instance
Stage 2: small traffic increase after evidence review
Stage 3: gradual rollout with automated stop gates
Stage 4: full cutover + post-deploy observation
~~~

Percentages/steps are examples; tune to blast radius, capacity, and deployment platform. Keep the old artifact/config rollback-ready until the canary clears adequate traffic and time windows.

### 24.4. Stop/Rollback Gates

- Retry attempts or duplicate side effects exceed contract.
- Cross-origin credential/cookie leak (roll back immediately).
- TLS verification weakened or unexpected HTTP downgrade.
- Timeouts/pool pending/acquire errors exceed thresholds.
- p95/p99 or error rate degrades outside budget.
- Native memory/connection churn climbs steadily.
- Response bodies/cancel paths fail to release.
- Tracing/metrics drop to the point of losing diagnostic visibility.

### 24.5. Post-Cutover

Run smoke tests hitting the new client/transport; verify resolved versions, config revisions, negotiated HTTP protocol, cookie/session behavior, and pool metrics. Archive test reports and approved behavioral differences. Retire the old client once the rollback window closes; do not maintain two implementations indefinitely with diverging security/config policies.

## 25. Anti-Patterns in Migration Testing

| Anti-pattern | Why Insufficient/Wrong | Fix |
| --- | --- | --- |
| Asserting only final status 200 | Misses attempt counts/duplicate writes | Count requests + side effects |
| Asserting the old exact exception class | Different libraries use different types | Assert normalized error category |
| Using one timeout for all phases | Hides which phase is slow | Phase-specific fault tests |
| Asserting exact millisecond elapsed times | CI is not real-time | Upper bound + phase evidence |
| Testing timeouts with public Internet IPs | Network fluctuates/flaky | Local server/proxy fixtures |
| Retrying every `IOException` | Can duplicate writes or retry TLS | Explicit retryability policy |
| Retrying POST without idempotency | Duplicate side effects | Idempotency/reconciliation |
| Testing only status 503 | Misses `Retry-After`/body replay | Delay/attempt/body assertions |
| Stacking retries across transport/service/queue | Retry amplification | One owner per failure class |
| Using 302 test to represent all redirects | 307/308 differ on method/body semantics | Test each status |
| Asserting only final 200 on redirects | Credentials may leak at intermediate hops | Capture every origin |
| Using two servers differing only in port for cookie isolation | Cookies are not port-scoped | Use distinct hostnames and test ports separately |
| Assuming `WebClient` cookie jar acts like a browser | Connector-specific, `SameSite` differs | Explicit store contract |
| Singleton cookie store across all tenants | Session leakage | Per-session/tenant isolation |
| Parsing `Set-Cookie` via comma split | `Expires` dates contain commas | Standards-aware parser |
| Testing cookies only sequentially | Misses cross-session races | Concurrent isolation tests |
| Ignoring error response bodies | Connection/buffer leaks | Bounded consume/close |
| Closing only the final response | Intermediate redirect/retry leaks | Verify every hop/attempt |
| Cancelling future and abandoning `InputStream` | Body stays open | Close returned stream |
| Releasing `DataBuffer` twice | Ref-count corruption | Clear ownership boundaries |
| Failing to release discarded `DataBuffer`s | Native memory leaks | Discard/cancel cleanup |
| Requiring socket reuse after early close | Transport may legitimately discard | Assert lease recovery/follow-up |
| Testing only HTTP/1.1 when production runs HTTP/2 | Misses stream limits/multiplexing | Protocol-specific tests |
| Sharing one cookie jar between old/new | Tests pollute each other | Fresh isolated state |
| Putting production secrets in fixtures | Leaks into CI artifacts | Fake credentials |
| Skipping follow-up request after cancel | Fails to prove recovery | Send next request |
| Running only unit tests | Misses wire behavior | Local mock servers/proxies/TLS |
| Comparing raw golden headers | Ephemeral/volatile fields | Normalize, assert semantics |
| Enabling trust-all TLS to pass | False positive/security regression | Positive/negative certificate tests |
| Enabling full body/header logging | Secrets/PII leak | Sanitization + allowlists |

## 26. Pre-Cutover Review Checklist

### 26.1. Timeout/Retry

- [ ] Timeouts distinguished across pool/connect/TLS/headers/body/overall?
- [ ] Old/new tests share identical fault fixtures and deadline budgets?
- [ ] Pool acquire timeout triggers before the server receives the request?
- [ ] Retry attempts counted at the physical request level?
- [ ] `Retry-After` seconds/dates handled?
- [ ] Retries restricted to safe failures/methods?
- [ ] POST writes have idempotency/reconciliation?
- [ ] Body replayability tested?
- [ ] Multi-layer retries have a total upper bound?
- [ ] Cancel/shutdown halts scheduled retries?

### 26.2. Redirect/Cookie/Security

- [ ] 301/302/303/307/308 tested individually?
- [ ] Method/body semantics match contract?
- [ ] Redirect max hops/loops bounded?
- [ ] Cross-origin headers captured and verified?
- [ ] `Authorization`/`Proxy-Authorization` never leak?
- [ ] Cookie domain/path/secure/expiry tested?
- [ ] Same-host/different-port semantics understood?
- [ ] Cookie stores isolated per session/tenant?
- [ ] Logout/expiry/rotation tested?
- [ ] TLS hostname verification and HTTPS downgrade policy preserved?

### 26.3. Resource Lifecycle/Observability

- [ ] Success/error/redirect/retry/cancel all release bodies?
- [ ] Raw `DataBuffer`s have clear ownership and cleanup?
- [ ] Pool `leased`/`pending` return to baseline after repeated tests?
- [ ] Follow-up requests succeed after cancel/timeout?
- [ ] HTTP/1.1 and HTTP/2 tested per production protocol?
- [ ] Retry attempts, timeout categories, and redirects emit metrics?
- [ ] Logs contain no cookies/tokens/bodies?
- [ ] Client/connection pools have clear lifecycle owners?

### 26.4. Release

- [ ] Resolved dependency versions checked?
- [ ] Actual runtime transport/factory verified?
- [ ] Regression matrix passes on target JDK/runtime image?
- [ ] Canary stop/rollback thresholds defined?
- [ ] Old artifact/config remains rollback-compatible?
- [ ] Behavior changes documented and approved?

## 27. Hands-On Exercise: Migrating an Inventory Client

**Task:** Migrate an Inventory gateway from the old implementation to a new one. Preserve business contracts, timeouts, retries, redirects, cookies, and resource cleanup. Run old and new side-by-side against the same fake server suite.

### 27.1. Fixture

~~~text
GET /stock -> 200 JSON
GET /slow-headers -> delay headers
GET /slow-body -> 200 headers, throttled body
GET /redirect-302 -> Location /target
POST /redirect-307 -> Location /target, preserve body
GET /cookie-login -> Set-Cookie session=S1
GET /cookie-profile -> capture Cookie
GET /retry -> 503, 503, 200
GET /large-error -> 500, body exceeds cap
GET /disconnect -> disconnect during response body
GET /target -> capture method/body/headers
~~~

Add origin B on a distinct hostname to verify cross-origin redirects; add local proxy/TLS fixtures if your app enforces those policies.

### 27.2. Stage A — Contract Harness

1. Define the `InventoryHttpGateway` interface.
2. Implement old and new gateways.
3. Parameterize the same test suite across both.
4. Build fresh clients/cookie stores per test.
5. Lock expected behavior before running.

### 27.3. Stage B — Timeout/Retry

1. Test headers/body/pool acquire timeouts per phase.
2. Verify physical attempt counts and `Retry-After`.
3. Use POST simulating payment with an idempotency key where the response drops after commit.
4. Assert retry creates no duplicate side effect.
5. Test replayable and one-shot body publishers.

### 27.4. Stage C — Redirect/Cookie

1. Test 301/302/303/307/308 separately.
2. Capture method/body at redirect targets.
3. Cross-origin redirect: assert `Authorization`/`Cookie` do not leak.
4. `Set-Cookie` followed by subsequent call to verify persistence.
5. Test path/domain/secure/expiry.
6. Run two sessions concurrently and assert zero cross-sending.

### 27.5. Stage D — Resource Release

1. Success/error response bodies consumed/closed.
2. Cancel after headers and mid-body.
3. Disconnect/decode error/oversized response.
4. Apache/Reactor pool `max=1`, create a pending waiter.
5. Release request A, prove B/C proceed.
6. Loop 100 iterations; check `leased`/`pending`/direct memory.

### 27.6. Stage E — Compare/Canary

1. Run full suite on old and new.
2. Classify behavior differences and record accepted/rejected decisions.
3. Compare latency/error/attempt/pool metrics under the same workload.
4. Deploy canary per rollout gates.
5. Roll back if auth/cookie leaks, TLS downgrades, duplicate writes, or resource leaks appear.

### 27.7. Acceptance Report

| Group | Old | New | Result |
| --- | --- | --- | --- |
| Timeout phase behavior | *(fill)* | *(fill)* | PASS/FAIL |
| Retry attempts/side effects | *(fill)* | *(fill)* | PASS/FAIL |
| `Retry-After`/deadline | *(fill)* | *(fill)* | PASS/FAIL |
| Redirect method/body | *(fill)* | *(fill)* | PASS/FAIL |
| Cross-origin auth/cookie | *(fill)* | *(fill)* | PASS/FAIL |
| Cookie persistence/isolation | *(fill)* | *(fill)* | PASS/FAIL |
| Body release/cancellation | *(fill)* | *(fill)* | PASS/FAIL |
| Pool `leased`/`pending` recovery | *(fill)* | *(fill)* | PASS/FAIL |
| TLS/proxy/HTTP version | *(fill)* | *(fill)* | PASS/FAIL |
| Metrics/tracing/redaction | *(fill)* | *(fill)* | PASS/FAIL |

**Pass criteria:** old and new implementations satisfy the same business contract; zero extra retries or duplicate side effects; redirects never leak credentials; cookie state persists accurately and remains tenant-isolated; timeouts trigger in the right phases; response/buffer/pool resources release across all terminal paths; follow-up requests succeed within deadlines.

## 28. Self-Check Questions

1. Why is a passing GET 200 test insufficient to declare an HTTP client migration safe?
2. How does contract-based regression testing differ from testing implementation internals?
3. Which behavioral dimensions should be pinned before replacing a client?
4. Why should old and new implementations run through the same contract suite?
5. When should two implementations never share a cookie store in tests?
6. Why is matching exact exception classes a poor acceptance criterion between two libraries?
7. Which signals must a fake server provide for deterministic timeout/cancellation tests?
8. Why are two origins needed to test cross-origin redirects?
9. Which components make up an HTTP origin?
10. Are cookies port-scoped?
11. How does pool acquire timeout differ from connect timeout?
12. How does connect timeout differ from response/header timeout?
13. How does read-idle timeout differ from an overall deadline?
14. Why should JDK HttpClient request timeout not be treated as a deadline for every custom `InputStream` consumer?
15. Which timeouts must Reactor Netty `responseTimeout` be distinguished from?
16. Why do timeout tests need both positive controls and negative controls?
17. Why should CI tests assert elapsed upper bounds rather than exact milliseconds?
18. How should a pool-acquire timeout test prove the server never received request B?
19. Why can one logical call produce multiple physical attempts?
20. Beyond final 200, what must a 503 → 503 → 200 retry test assert?
21. Why can a read timeout after POST cause duplicate side effects?
22. Does a client-sent idempotency key alone guarantee exactly-once execution?
23. When is a request body replayable?
24. Why can a one-shot `InputStream` usually not be retried safely?
25. What two formats can `Retry-After` take?
26. How must retry backoff respect deadlines and cancellation?
27. How does retry amplification arise when multiple layers retry?
28. Why should TLS certificate failures never be retried like transient 503s?
29. How can 301, 302, and 303 affect methods/bodies?
30. How do 307 and 308 differ from 302 regarding method/body preservation?
31. Why do 307/308 require replayable request bodies?
32. What redirect modes does JDK HttpClient offer?
33. Why does a redirect mode not replace a destination allowlist?
34. Which headers must be inspected on cross-origin redirects?
35. Why should redirect tests not assert only the final 200 response?
36. Why must redirect loops and max hops be tested?
37. How does cookie `Path` govern cookie sending?
38. How does a host-only cookie differ from a domain cookie?
39. Is a `Secure` cookie sent over HTTP?
40. Does `HttpOnly` stop a server-side Java HTTP client from sending a cookie?
41. Do all Java HTTP clients enforce `SameSite` identically to browsers?
42. Why does the `WebClient` facade not promise a browser-like persistent cookie jar?
43. Which abstraction does JDK HttpClient use to receive/send cookies?
44. Which cookie store does Apache HttpClient 5 use in the example?
45. Why can a singleton `BasicCookieStore` leak sessions across tenants?
46. Why are cookies not port-scoped while `Authorization` redirect policies can still distinguish origins by port?
47. Why should host-only cookie tests use distinct hostnames rather than just changing ports?
48. Why should you not parse `Set-Cookie` using `split(",")`?
49. What does `Max-Age=0` normally signify?
50. What state must a logout test prove was cleared?
51. Why does a concurrency test need two independent cookie stores?
52. Which response bodies beyond the final success response must be released?
53. How must intermediate redirect responses and retry error responses be cleaned up?
54. Why does JDK `BodyHandlers.ofInputStream` require callers to close the stream?
55. Why should Apache `CloseableHttpResponse` be managed with `try-with-resources`?
56. Why should a `RestClient` `exchange` callback not return `InputStream` outside its scope?
57. When receiving raw `DataBuffer`s, how must ownership and release boundaries be defined?
58. Why can releasing a `DataBuffer` too early cause use-after-release?
59. Why can releasing twice corrupt reference counting?
60. After cancellation, which pool/buffer metrics must return to baseline?
61. Why is a follow-up request a critical assertion after timeout/cancellation?
62. Why is reusing the identical TCP socket not mandatory after an early close?
63. Under HTTP/2 multiplexing, how does pool/stream capacity differ from HTTP/1.1?
64. Why assert physical request counts to catch unintended retries?
65. Which metric labels must be avoided for cardinality or privacy reasons?
66. Why should raw `Authorization`/`Cookie` values never sit in golden test artifacts?
67. Which operations should shadow traffic be restricted to?
68. Why not mirror production POST side effects to a shadow client without deduplication/sandboxing?
69. How should canary monitor latency, errors, retry attempts, and pool metrics?
70. Which conditions must trigger an immediate rollback?
71. Why might rolling back the app artifact be insufficient if truststores/proxies/configs changed?
72. Why must negative TLS tests include hostname mismatches and untrusted CAs?
73. Why does trust-all TLS render regression tests meaningless?
74. How do you prove cookie state never cross-sends between tenants?
75. Why can client-only tests not prove server-side idempotency?
76. Which groups must a minimum migration regression matrix cover?
77. Why should old and new tests share the same fake-server fixtures?
78. When are integration tests needed instead of unit mocks?
79. How do you distinguish a body leak from legitimate peak traffic?
80. What evidence around timeouts, retries, redirects, cookies, and resource release must exist before cutover?

## 29. Official References

- [JDK 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): connect timeout, redirects, `CookieHandler`, `send`/`sendAsync`, and client lifecycle.
- [JDK 21 — HttpRequest](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.html): request timeout, URI, method, and body publishers.
- [JDK 21 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): buffered/streaming response handlers.
- [Java CookieManager](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/CookieManager.html): `CookieHandler`, `CookieStore`, and `CookiePolicy`.
- [Java HttpCookie](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/HttpCookie.html): cookie attributes/domain/path/expiry semantics.
- [Apache HttpClient 5 — Redirect Handling](https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/): redirect strategies, request config, and version-specific client behavior.
- [Apache HttpClient 5 — Cookie Management](https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/cookie/package-summary.html): `CookieStore`, cookie specs, and cookie matching.
- [Apache HttpClient 5 — Connection Management](https://hc.apache.org/httpcomponents-client-5.6.x/connection-management.html): pool leases, connection reuse, and resource management.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): `RestClient` request factories, `retrieve`/`exchange`, and error handling.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): reactive client request/response lifecycle, `exchange`, and cancellation.
- [Spring Framework — DataBufferUtils](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/io/buffer/DataBufferUtils.html): buffer release, write, discard, and lifecycle APIs.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html): connection provider, timeouts, redirects, proxies, metrics, and resource lifecycle.
- [OkHttp — Follow-up Requests](https://square.github.io/okhttp/5.x/okhttp/okhttp3/-ok-http-client/): redirects, authentication follow-ups, and connection behavior; match the major version in use.
- [OkHttp — CookieJar](https://square.github.io/okhttp/5.x/okhttp/okhttp3/-cookie-jar/): cookie persistence contract and store ownership.
- [OkHttp MockWebServer](https://square.github.io/okhttp/4.x/mockwebserver/okhttp3.mockwebserver/): deterministic HTTP responses, delays, and socket faults.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): methods, status codes, redirect semantics, retry, and idempotency concepts.
- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265): `Set-Cookie`, `Domain`, `Path`, `Secure`, `HttpOnly`, expiry, and cookie selection.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): 429 Too Many Requests and `Retry-After` context.
- [RFC 9110 — Retry-After](https://www.rfc-editor.org/rfc/rfc9110#section-10.2.3): delay-seconds and HTTP-date.
- [OpenTelemetry — HTTP Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/http/http-spans/): client spans, resend counts, HTTP attributes, and error semantics.
- [OWASP — REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): TLS, authentication, redirects, and outbound API security considerations.

**Conclusion:** An HTTP client migration is safe only when old and new implementations satisfy the same **observable contract** under both successes and faults. Timeouts must be tested by phase; retries must be bounded with replayable bodies and idempotency; redirects must preserve method/body semantics without leaking credentials; cookie jars must maintain session state per contract and isolate tenants; response bodies, streams, buffers, and pool leases must release across every terminal path. Use fake servers, proxies, and TLS fixtures to measure real requests rather than inferring from builder settings or a final status code. Cutting over once the regression matrix, resource recovery, security checks, and canary gates all have evidence on the exact transport/version sharply lowers the risk of turning a working HTTP client into a production incident.
