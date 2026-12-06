# Testing Timeouts

**Real-world scenario.** The Orders API uses OAuth 2.0 **opaque access tokens**. When a token is not in a valid cache entry, the **Resource Server (RS)** calls the **Authorization Server (AS)** via **Token Introspection (RFC 7662)**. Normally the AS responds in 30–50 ms. One day, the AS becomes slow: TCP connects, the request is sent, but the response does not arrive within five seconds. Some clients wait indefinitely; some receive errors; a few other requests are authorized from an expired `active:true` entry. The system also retries too many times on its own, exhausting the connection pool.

This is not just a performance problem. With OAuth, an RS **cannot conclude a token is still valid simply because the AS is not responding**. If it fails open, an attacker can present a revoked token to retrieve data during an AS outage. If the code turns a timeout into `active:false` and negative-caches it for hours, legitimate users are denied after the AS recovers. If it returns `403 insufficient_scope` for a timeout, the client thinks it lacks permissions rather than that the system is failing.

The lesson **“Testing Timeouts”** belongs to the chapter **Testing opaque token**, module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. The goal is to design and test wait deadlines accurately in the RS → AS flow, combining scope, audience, expiration, revocation, caching, and fault tolerance. Examples use Java 17+, Spring Boot 3.x / Spring Security 6.x, Reactor, mock AS, Redis, and controlled network faults. All tokens/URLs/credentials are synthetic fixtures; code examples need adjustment according to framework versions before production use.

> **Security invariant:** **A timeout does not prove a token is valid, nor does it prove a token has been revoked or lacks scope.** If the RS has no trustworthy introspection response and no cache entry fresh enough as permitted by policy, **do not create an authenticated principal and do not execute business logic**. “Fail closed” concerns the access decision; the HTTP status for a dependency timeout must be designed and tested separately.

## 1. Where Does Timeout Occur in the OAuth Flow?

```mermaid
sequenceDiagram
    autonumber
    participant C as Client / BFF
    participant R as Orders Resource Server
    participant K as Token cache and deny overlay
    participant A as Authorization Server

    C->>R: POST /api/orders with Bearer T
    R->>K: Lookup trusted metadata for T
    K-->>R: Cache miss / expired
    R->>A: POST /oauth2/introspect (RFC 7662)
    Note over A: Connection established but AS response stalls
    R--xA: Timeout / request cancelled
    R->>R: Do not construct Authentication
    R-->>C: Configured dependency failure response
    Note over R: No order persisted, no scope/tenant bypass
```

### 1.1. RFC 7662 Request

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Authorization: Basic <SYNTHETIC_RS_CLIENT_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_SYNTHETIC_TOKEN&token_type_hint=access_token
```

The RS must use a configured trusted HTTPS endpoint, authenticate with the AS using an authorized caller identity, send the token in the form body, and **never write raw Bearer tokens, Basic secrets, or full introspection responses into logs**. `token_type_hint` is only a hint; it does not turn a refresh token into an access token.

### 1.2. Control Cases When the AS Is Healthy

```json
{
  "active": true,
  "sub": "synthetic-user",
  "client_id": "orders-client",
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "exp": 1893456000
}
```

The AS may also return:

```json
{"active": false}
```

**HTTP 200 + `active:false` is an authoritative inactive-token conclusion**, not a network timeout or HTTP dependency error. Keep both cases as positive/negative controls to verify the test harness.

### 1.3. How Opaque Tokens Differ from JWTs at Verification Time

| Aspect | Opaque AT via RFC 7662 | Offline-verified JWT access token |
| --- | --- | --- |
| Validity verification | RS usually needs introspection or trusted cached metadata | RS verifies signature, issuer, aud, exp from the JWT |
| On AS introspection timeout | No new conclusion about the token | Signature verification does not need an introspection call |
| Early revocation | AS can return inactive; cache needs synchronization | Offline JWT needs denylist/epoch/short lifetime for early revocation |
| Audience/scope | Metadata from trusted AS → RS policy | Signed claims → RS policy |
| Caching | TTL, freshness, deny overlay | Verification/JWK caching has separate risks |
| Sender binding | Still need to verify DPoP/mTLS proof | Still need to verify proof if profile requires |

Do not replace opaque tokens with JWTs just because of AS timeouts while ignoring the revocation, audience, and client trust model.

## 2. Types of Timeouts to Distinguish

```mermaid
flowchart LR
    A["Client -> RS<br/>inbound deadline"] --> B["Connection pool<br/>acquire"]
    B --> C["DNS resolution"]
    C --> D["TCP connect"]
    D --> E["TLS handshake"]
    E --> F["Write introspection form"]
    F --> G["Wait response headers"]
    G --> H["Read response body"]
    H --> I["Parse + verify JSON"]
    I --> J["Validate audience, exp, scope"]
```

| Type | When it occurs | Fault injection | Assertion |
| --- | --- | --- | --- |
| Pool-acquire timeout | Waiting for a connection from the pool | Exhaust pool; block existing calls | No unbounded queuing, fail closed |
| DNS resolution delay | Resolving AS hostname | Resolver stub/controlled DNS fault | Do not switch to an untrusted host |
| Connect timeout | Establishing TCP | Blackhole/drop at test proxy | Bounded wait, no principal |
| TLS handshake timeout | TCP connects but handshake stalls | Fake TLS endpoint stall | Do not disable TLS verification |
| Write timeout | Sending request body stalls | Network toxic/write throttling | No token leak, bounded |
| Response/header timeout | AS has not sent headers | Mock AS headers delay | Deadline works |
| Read/idle timeout | Headers done, body stalls | Body delay/partial body | Do not trust HTTP 200 without complete JSON |
| Whole-operation timeout | Total retries + backoffs + I/O | Outer deadline | Bound the entire authentication |
| Inbound client timeout | Browser/gateway disconnects before RS | Cancel request | No principal/side effect from late response |
| Redis/deny lookup timeout | Cannot check cache state | Pause Redis | Do not use stale positive against policy |
| AS→DB timeout | AS cannot read authoritative token state | Fault AS data store | AS does not fabricate `active:true` |

**Connection refused** happens fast and does not mean **connect timeout**. **HTTP 503 from the AS** is an error HTTP response, not a read timeout. **HTTP 504 from a gateway** can appear even when the socket on the RS side has not hit its timeout. Tests must identify **at which boundary the timeout occurs**.

### 2.1. Partial Body Is a Security Test

Mock AS sends 200 headers but the body is truncated:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":
```

If code only checks HTTP 200 to create a principal, that is a bug. The RS only trusts a **fully received introspection response parsed against the schema**, containing boolean `active` and metadata checked per the AS–RS contract.

### 2.2. TLS Failures Must Not Be “Fixed” with Trust-All

Certificate mismatch, unknown CA, and handshake failures must fail closed. Do not enable HTTP fallback, do not skip hostname verification, and do not accept responses from an alternate AS URL supplied by a client header.

## 3. Error Semantics: Timeout Differs from Revoked Token

```text
A. AS confirms active=true + valid token context
   -> May construct principal and continue authorization.

B. AS confirms active=false
   -> Invalid token: deny (usually 401 invalid_token).

C. No trusted conclusion due to timeout/AS outage
   -> Fail closed, dependency error according to API mapping.
```

| Outcome | Evidence present? | Auth decision | Common HTTP mapping |
| --- | --- | --- | --- |
| RFC 7662 `200 active:true`, valid issuer/aud/exp | Yes | Continue scope/domain checks | 2xx or domain status |
| RFC 7662 `200 active:false` | Yes: inactive | Deny | 401 `invalid_token` |
| `active:true`, missing `orders.write` | Token valid but scope missing | Deny scope | 403 `insufficient_scope` |
| `active:true`, wrong audience | Invalid for this RS | Deny | 401/403 per contract |
| AS HTTP 401 due to wrong RS secret | No token conclusion | Fail closed | Dependency/integration failure |
| AS HTTP 429 | No | Bounded retry / deny | Dependency status |
| AS HTTP 503 | No | Bounded retry / deny | Usually 503 |
| Connect/read timeout | No | Fail closed | May be 503/504 |
| Invalid/truncated JSON body | No | Fail closed | Protocol/dependency failure |
| Trusted deny marker for revoked token | Yes: revoked | Deny | Usually 401 invalid_token |
| Cached positive expired + AS timeout | Not fresh enough | Fail closed | Dependency status |

**External HTTP status must be tested**: Spring Security may wrap exceptions and use the authentication entry point to return 401; applications wanting to distinguish dependency 503 need a custom exception boundary/handler on the right filter chain. Do not claim Spring always returns 503 for network timeouts by default.

### 3.1. Fail Closed Does Not Mean 401 Everywhere

A request with an invalid token usually receives `401`. A request that could not be verified because the AS is down may receive `503` after custom mapping. Regardless of the chosen status, **do not grant Authentication or invoke business operations**.

### 3.2. Do Not Negative-Cache Timeouts

Wrong:

```text
catch TimeoutException:
  negativeCache[token] = active:false, TTL=3600s
```

The token may still be active when the AS recovers. **Transient dependency failures** must be tracked separately from the **authoritative negative state** `active:false`.

### 3.3. A Timeout Has No Scope Metadata

The RS cannot return `403 insufficient_scope` just because introspection did not reply. There is no proof the token is active or which scopes it was granted. Misclassification causes the frontend to request permissions pointlessly.

## 4. Testing Goals: Five Types of Assertions

A high-quality timeout test must prove:

1. **Safety:** No principal granted, no privilege escalation, no data accessed, no order created.
2. **Bounded latency:** The request finishes within the allowed deadline, without holding connections/threads forever.
3. **Classification:** Timeout is not labeled `active:false`, `insufficient_scope`, or wrong issuer.
4. **Resource bounds:** Retries, pool, in-flight requests, queues, and AS QPS are bounded.
5. **Recovery:** When the AS recovers, valid tokens work again; no permanent cache/breaker breakage.

### 4.1. Do Not Assert Status Alone

An integration test should include:

```text
Given:
  valid synthetic opaque token T
  AS intentionally delays introspection beyond deadline
When:
  client POSTs /api/orders with Authorization: Bearer T
Then:
  HTTP status is configured failure status
  no order-service invocation
  no database insert
  no authenticated principal from T
  AS calls <= retry policy budget
  response latency bounded
  no raw bearer token or RS client secret logged
```

If the controller already wrote the order and then returned 503, the test **must fail**, even if the HTTP status is right.

### 4.2. Negative Controls

In the same suite:

- **Fast valid AS** returns `active:true` with valid aud/scope/exp → request can pass.
- **Fast invalid AS** returns `active:false` → deny 401, **no retry**.
- **Slow AS** → fail closed at the deadline, **do not** store the token as inactive.
- **AS HTTP 503** → dependency error classification, bounded retry allowed.
- **Invalid JSON** → parser failure, no principal created.

If the fast valid case also fails, the timeout test proves nothing about timeouts.

## 5. Choose Time Budgets Before Testing

```text
Client/BFF budget:                     3,000 ms
Gateway total request budget:          2,500 ms
RS total request budget:               2,000 ms
RS authentication operation deadline:    800 ms
RS business work budget:               1,000 ms
Serialization/network margin:            200 ms
```

These are hypothetical example figures, not default values. **The timeout of a single HTTP attempt is not the total deadline**.

### 5.1. Total Time Across Retries

With `n` attempts, `T_i` as attempt duration, `B_i` as backoff, and `H` as overhead:

\[
T_{\mathrm{auth}}\approx\sum_{i=1}^{n}T_i+\sum_{i=1}^{n-1}B_i+H.
\]

To stay within budget:

\[
T_{\mathrm{auth}}\leq D_{\mathrm{auth}}.
\]

Tests must verify retries **do not reset the total deadline**. If each retry waits 800 ms, three attempts already exceed an 800 ms deadline even if each request times out properly.

### 5.2. Allocation Example

```text
Authentication deadline = 800ms
Attempt #1 total budget = 300ms
Backoff #1 = 80ms ± jitter
Attempt #2 max budget = min(300ms, remainingDeadline)
Stop when no time remains / retry budget exhausted
```

DNS/TLS/connect/read have overlapping semantics depending on transport; do not assume phases always run sequentially for every keep-alive request. Use actual observed telemetry.

### 5.3. Deadline Propagation

If the client/gateway only has 150 ms remaining, the RS should not start a 2-second introspection request and ignore the inbound deadline. Use `min(configuredTimeout, remainingDeadline)` when client/transport supports it along with outer cancellation/deadline. Also test the case where a request is nearly expired right when authentication begins.

### 5.4. Practical Test Tolerance

Do not assert “returns in exactly 300 ms”. CI has GC/scheduling/network overhead. Use an upper bound with margin and metrics, combined with **virtual time** for retry/operator logic to avoid flaky tests.

## 6. Test Pyramid for Introspection Timeouts

| Layer | Approach | Proves | Does not prove |
| --- | --- | --- | --- |
| Unit | Fake delegate + controlled clock | Error classification, deadlines, no principal | TCP/TLS |
| Reactive virtual-time | Reactor StepVerifier | Timeout/retry operators, subscription count | HTTP client implementation |
| Component HTTP | MockWebServer/WireMock delays | Real client response timeout, parse behavior | Multi-region AS consistency |
| Spring integration | MockMvc/WebTestClient + real auth chain + mock AS | Error mapping, side effects, filter ordering | Production network mesh |
| Container integration | Toxiproxy/Testcontainers/network toxic | Connect stalls, pool exhaustion, outages | Every AS production quirk |
| Staging chaos | Controlled AS/Gateway/Redis faults | End-to-end SLO/metrics/runbook | Guaranteed proof for all races |

Every test must state the **timeout phase** it checks. Do not treat one `Thread.sleep` test as comprehensive proof for connect, TLS, and read deadlines.

### 6.1. Virtual Time vs Real Time

- **Virtual time:** fast and deterministic for operators/scheduled backoff/TTL if code allows injecting scheduler/clock.
- **Real I/O mock server:** necessary to verify actual connect/read timeouts.
- **Network faults:** needed for DNS/TLS/pool/blackhole scenarios.
- **Production telemetry:** helps pick thresholds, does not replace security tests.

## 7. Controlled Mock Authorization Server

Use a local **MockWebServer** or WireMock for HTTP introspection. Do not use a public AS or an unmanaged host to simulate timeouts.

### 7.1. MockWebServer Body Delay

```java
import static java.util.concurrent.TimeUnit.SECONDS;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class IntrospectionTimeoutFixtureTest {
    private MockWebServer mockAs;

    @BeforeEach
    void start() throws Exception {
        mockAs = new MockWebServer();
        mockAs.start(); // ephemeral localhost port
    }

    @AfterEach
    void stop() throws Exception {
        mockAs.shutdown();
    }

    @Test
    void prepareBodyDelay() {
        mockAs.enqueue(
            new MockResponse()
                .setResponseCode(200)
                .addHeader("Content-Type", "application/json")
                .setBody("{\"active\":true}")
                .setBodyDelay(2, SECONDS)
        );

        // Wire the REAL HTTP introspector to
        // mockAs.url("/introspect").toString().
        // Configure read timeout shorter than 2 seconds,
        // send a real request, assert fail-closed/no side effect.
    }
}
```

This snippet only **prepares the fault**; it does not yet contain RS assertions because wiring depends on the application. `setBodyDelay` is a response body delay and does not prove a TCP connect timeout.

### 7.2. Delay Headers

```java
mockAs.enqueue(
    new MockResponse()
        .setResponseCode(200)
        .addHeader("Content-Type", "application/json")
        .setBody("{\"active\":true}")
        .setHeadersDelay(2, TimeUnit.SECONDS)
);
```

Test response/header wait with a deadline shorter than 2s. Test the actual transport because different HTTP clients have different read/response timeout semantics.

### 7.3. Incomplete JSON Is Not an Active Token

```java
mockAs.enqueue(
    new MockResponse()
        .setResponseCode(200)
        .addHeader("Content-Type", "application/json")
        .setBody("{\"active\":")
);
```

Must fail closed due to parse/schema error. An HTTP 200 is not enough to create a principal, even if the AS “returned success” at the transport layer.

### 7.4. Capturing Requests and Redaction

The mock HTTP server can capture method, path, headers, and form body to assert:

```text
method = POST
path = /introspect
Content-Type = application/x-www-form-urlencoded
token = synthetic token T
RS caller authenticated as test client
```

Do not log the raw `RecordedRequest` in CI: it may contain the raw bearer token in the body and the RS Basic credential in the header.

### 7.5. Connection Blackhole Differs from Refused

Testing `ConnectException: connection refused` only verifies fast failure. To trigger a TCP connect timeout, use a **controlled network blackhole/packet drop** via Toxiproxy or an approved model. Do not pick an arbitrary public IP because DNS/proxy/network may return a different error and make tests flaky.

## 8. Spring MVC: HTTP Client and Timeout Integration

### 8.1. Configure Connect/Read Timeouts

Spring `RestTemplate` can use a configured request factory:

```java
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestTemplate;

public final class IntrospectionHttpClients {
    private IntrospectionHttpClients() {}

    public static RestTemplate shortTimeoutClient() {
        SimpleClientHttpRequestFactory requestFactory =
            new SimpleClientHttpRequestFactory();

        requestFactory.setConnectTimeout(200); // ms
        requestFactory.setReadTimeout(350);    // ms

        return new RestTemplate(requestFactory);
    }
}
```

**Note:** This factory illustrates connect/read timeouts; it does **not** include complete pool acquire/write/total deadline controls. When providing a custom `RestOperations` to the Spring Security introspector, preserve proper Basic/mTLS caller auth, form serialization, JSON conversion, TLS, and version behavior. There is no universal setter across every Spring Security release.

### 8.2. Deadline-Aware Introspection Pseudocode

```text
introspect(token, trustedContext, globalDeadline):
    remaining = globalDeadline.remaining()
    if remaining <= 0:
        failClosed(DEPENDENCY_DEADLINE)

    call configured AS with:
        pool acquire bound
        connect bound
        TLS handshake bound when supported
        response/read bound
        total timeout <= remaining

    on complete RFC 7662 JSON:
        require active boolean
        if active=false -> deny invalid_token
        validate issuer, audience, exp and token kind
        map ONLY verified scopes

    on timeout:
        no principal, no business side effect
        bounded retry only if classification permits
```

Do not use JUnit `@Timeout` as a production HTTP timeout. It only limits **test execution time** and does not configure socket deadlines for the application.

### 8.3. Real Test Through the Spring Filter Chain

```http
POST /api/orders HTTP/1.1
Host: api.orders.example
Authorization: Bearer opq_SYNTHETIC_VALID
Content-Type: application/json

{"itemId":"item-7"}
```

Mock AS delays the response past the deadline. Assert:

```text
HTTP status matches documented dependency failure mapping
OrdersService.createOrder invocations == 0
OrderRepository.insert invocations == 0
No valid Authentication created
Actual AS HTTP request count <= retry limit
End-to-end latency bounded
No raw token or caller secret leaked
```

### 8.4. Do Not Use `opaqueToken()` to “Test Timeout”

Spring Security Test `opaqueToken()` creates a pre-authenticated fake principal, typically bypassing HTTP introspection. It is useful for checking `SCOPE_*` route authorization, but it **does not** prove the RS calls the AS properly, nor does it prove timeouts or HTTP caller auth.

### 8.5. Do Not “Rescue” Timeouts with an Admin Principal

```java
// PHẢN VÍ DỤ NGUY HIỂM:
try {
    return delegate.introspect(token);
} catch (Exception error) {
    return cachedAdminPrincipal();
}
```

A timeout **does not** prove a token is active or has authorities. Do not fabricate `SCOPE_orders.write`/`ROLE_ADMIN` to preserve availability.

### 8.6. Exception Mapping in Spring Security

An exception during authentication can be handled by the entry point **before the controller**, so `@ControllerAdvice` may not map the error. To return 503 for an AS timeout, design classification and handling at the proper filter chain/entry point, then verify with an HTTP integration test. Do not map every exception from the introspector to `401 invalid_token`.

---

## 9. Spring WebFlux: Proper Timeouts and Cancellation

Spring WebFlux uses `ReactiveOpaqueTokenIntrospector` to validate opaque access tokens in the reactive request pipeline. Reactor lets you express deadlines and test logic with virtual time, but **the timeout operator does not configure TCP connect/TLS/connection pool timeouts by itself**.

### 9.1. Illustrative Bounded-Deadline Wrapper

```java
import java.time.Duration;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.ReactiveOpaqueTokenIntrospector;
import reactor.core.publisher.Mono;

public final class DeadlineReactiveOpaqueTokenIntrospector
        implements ReactiveOpaqueTokenIntrospector {

    private final ReactiveOpaqueTokenIntrospector delegate;
    private final Duration deadline;

    public DeadlineReactiveOpaqueTokenIntrospector(
            ReactiveOpaqueTokenIntrospector delegate,
            Duration deadline
    ) {
        this.delegate = delegate;
        this.deadline = deadline;
    }

    @Override
    public Mono<OAuth2AuthenticatedPrincipal> introspect(String token) {
        return Mono.defer(() -> delegate.introspect(token))
            .timeout(deadline);
    }
}
```

This example **only bounds total wait time of a publisher**; it does not yet include typed exception mapping, metadata validation, cache, retry, connection-pool timeouts, KMS, or resource-scoped authorization. `delegate` must be a real trusted reactive introspector, not a method that always returns a principal.

### 9.2. Virtual-Time Testing with `StepVerifier`

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactorTimeoutContractTest {

    @Test
    void cannotReturnPrincipalAfterTimeout() {
        StepVerifier.withVirtualTime(() ->
                Mono.delay(Duration.ofSeconds(5))
                    .thenReturn("synthetic-principal")
                    .timeout(Duration.ofMillis(300))
            )
            .thenAwait(Duration.ofMillis(301))
            .expectError(TimeoutException.class)
            .verify();
    }
}
```

This test verifies the timeout operator using a virtual scheduler; it does not actually open a socket to the AS and does not prove body read timeout on WebClient.

### 9.3. Operator Order Changes Meaning

```java
// Each attempt has its own timeout:
Mono<Principal> perAttempt = source
    .timeout(Duration.ofMillis(300))
    .retryWhen(retrySpec);

// Entire operation, including all retries/backoffs:
Mono<Principal> global = source
    .retryWhen(retrySpec)
    .timeout(Duration.ofMillis(700));

// Both per-attempt and global guards:
Mono<Principal> both = Mono.defer(() -> source)
    .timeout(Duration.ofMillis(300))
    .retryWhen(retrySpec)
    .timeout(Duration.ofMillis(700));
```

`source`/`retrySpec`/`Principal` are application placeholders. **Do not copy this code as a standalone runnable class.** Operator order must be chosen deliberately. A timeout **inside retry** can be retried; an outer timeout must stop the entire series. The retry filter needs to know which `TimeoutException` belongs to a transient dependency, and never retry `active:false`.

### 9.4. Retry Classifier with Reactor

Example **Reactor pseudocode**:

```java
Retry strategy = Retry.backoff(1, Duration.ofMillis(80))
    .maxBackoff(Duration.ofMillis(150))
    .jitter(0.3)
    .filter(error -> isRetryableDependencyFailure(error));

// isRetryableDependencyFailure is application-defined.
// It MUST return false for invalid_token, insufficient_scope,
// wrong audience, caller 401/403 and TLS identity failures.
```

`Retry.backoff(1, ...)` means allowing **one additional retry** after the first attempt, not one attempt in total. Do not rely on ambiguous “retries” names; assert the actual HTTP request count at the mock AS.

### 9.5. Request Cancellation and Resource Release

An integration test using WebTestClient/HTTP client can:

1. Open a connection from client to RS.
2. Fake AS receives introspection, holds the response waiting.
3. Client cancels/disconnects before the AS response.
4. Verify the pipeline is cancelled and the HTTP connection/future is released per the transport contract.
5. Verify there is no “late allow” from an asynchronous callback.
6. Verify a revocation event is still processed independently of the HTTP request lifecycle.

Do not call fire-and-forget `subscribe()` in authentication and return 200 before verification completes. Proper cancellation is a resource optimization, **not automatically deny-wins fencing**; a late-arriving response must still be blocked if already revoked.

### 9.6. Do Not `block()` on the Event Loop

```java
// PHẢN VÍ DỤ trong Netty event loop:
OAuth2AuthenticatedPrincipal principal =
    delegate.introspect(token).block();
```

Blocking can raise tail latency so much that even a healthy AS is treated as timed out, making error attribution harder. Use reactive WebClient/Redis or a bounded scheduler for blocking code per architecture and measure under real load.

## 10. Retry, Backoff, and Total Deadline

Retrying timeouts can improve success during transient network errors, but can also cause a **retry storm**, especially when multiple RS instances and gateways retry simultaneously.

### 10.1. Retryability Policy

| Introspection outcome | Retry? | Reason |
| --- | --- | --- |
| `200 active:true` valid metadata | No | Success |
| `200 active:false` | **No** | Inactive token is conclusive |
| Active token missing scope | **No** | Authorization denial |
| Wrong audience/issuer/expired token | **No** | Token policy denial |
| HTTP 401/403 from RS caller credential | **No** for same credential | Credential/config failure |
| TLS hostname/cert mismatch | **No** | Trust failure |
| HTTP 429 | Maybe, bounded, check `Retry-After` | Rate limit/transient |
| HTTP 502/503/504 | Maybe, bounded | Dependency failure |
| TCP connect/read timeout | Maybe, bounded | Network/transient |
| Malformed JSON | Usually no blind retry | AS protocol defect |
| Continuous AS 5xx | Breaker/bulkhead | Protect dependency |
| Cancelled request on client disconnect | No unbounded background retry | Request no longer needed |

RFC 7662 introspection is called with POST. It **normally reads token state**, but under HTTP semantics one should not claim every POST is automatically idempotent. The AS may have rate accounting, audit, or anti-abuse side effects. Retrying after a read timeout must obey the AS contract and budget.

### 10.2. Retry Amplification

Suppose:

```text
RS cache misses:               2,000 / second
Maximum total attempts:        3
Worst-case AS call volume:     6,000 / second
Gateway retries:               another potential multiplier
10 RS pods:                    shared global budget required
```

If both the app and the service mesh retry, effective attempts may exceed 3. **Count actual requests at the mock AS**, not only an app-internal `retryCount` variable.

### 10.3. `Retry-After` and Deadlines

AS returns:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 2
```

If only 300ms remain in the auth budget, you cannot wait 2s and retry within the same inbound request. Must fail closed or return dependency failure; `Retry-After` can be used for global throttling instead of blocking a thread with sleep.

### 10.4. Testing Jitter Without Asserting Exact Timestamps

Jitter is random. Tests should assert:

- Backoff stays within configured bounds.
- No retry happens before the configured **minimum** if required by policy.
- Total attempts are bounded.
- Total operation does not exceed the deadline.
- No concurrent bursts exceed thresholds.
- Logs do not contain tokens.
- A virtual-time test with an injected deterministic jitter source if supported by the implementation.

Do not assert each retry is exactly `80ms` when jitter is enabled.

### 10.5. Separating HTTP Timeouts from Slow AS Responses

If the AS returns active quickly on the second attempt, the request may proceed **only if the new token metadata is verified and still within the deadline**. A late response from attempt one must never be written to cache after a trusted deny marker has been applied.

### 10.6. Deadline Must Beat Retry

```text
t=0:   attempt 1
t=250: attempt 1 times out
t=330: backoff done; attempt 2
t=650: attempt 2 slow
t=700: global deadline
t>700: retry/callback must not allow request
```

Tests must verify **a late result does not create a principal** even if the transport still delivers a response after the outer timeout.

## 11. Circuit Breaker, Bulkhead, Connection Pools

A timeout per request can pile up into 10,000 requests waiting on the AS. Resource bounds must be tested.

### 11.1. Circuit Breaker

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: excessive dependency failures
    OPEN --> HALF_OPEN: probe wait completed
    HALF_OPEN --> CLOSED: successful probes
    HALF_OPEN --> OPEN: probe failures
```

Test policy:

- `active:false` does **not** count toward AS failure rate.
- `insufficient_scope` does **not** count toward AS dependency failures.
- AS 503/timeout **may** count toward the breaker.
- AS caller 401 requires incident/credential fix, not endless retries.
- Circuit OPEN and cache not fresh enough → **fail closed**.
- HALF_OPEN allows only bounded probes; do not flood the AS.
- After recovery, tokens must still satisfy scope/audience/expiration/revocation.

### 11.2. Pool Exhaustion

Fixture:

```text
outbound connections maximum = 20
pool pending queue maximum = 30
pool-acquire timeout = 100ms

send 100 concurrent Bearer requests to RS
mock AS holds introspection responses
```

Assert:

- There is an upper bound on active outbound requests.
- The queue does not grow unboundedly.
- Pool acquire failures must not create a principal.
- Requests complete/fail closed within a bounded duration.
- Pool active/pending counts return to normal levels after cancellation.
- Subsequent requests to a healthy AS continue to work.

### 11.3. Per-Token Single-Flight

When 100 requests with the same token T arrive concurrently, an implementation may introspect **one request per token/context** and share the verified outcome. Test:

```text
Given T with no cache:
  100 concurrent requests arrive.

When AS stalls:
  only one in-flight introspection per configured cache key
  waiters bounded and cancel-safe

Then:
  all requests fail closed after deadline
  no cached active result synthesized
  no leaked future token credential
```

**Single-flight keys must not be `sub` or a token prefix.** Use trusted issuer/resource/caller/tenant context + HMAC(token), if required by AS–RS policy. A token with two audiences/callers does not automatically share an introspection principal.

### 11.4. Releasing Connections After Timeout

A client that hits a read timeout without returning the connection to the pool can cause an outage in minutes. Test hundreds of timeout→recovery cycles; assert pool metrics remain stable, not just a single request.

### 11.5. Network Drop While Writing the Request

An AS proxy may receive partial headers/body and drop the connection. Test no raw token leakage in retries/logs, no unbounded body buffering, and no fallback to HTTP. Bounded error classification still applies when failure happens before the AS parses the token.

## 12. Introspection Cache in Timeout Tests

Caching helps reduce AS load, but a **stale positive cache** can become a mechanism for accepting revoked tokens.

### 12.1. State Types

| State | Trusted source | On AS timeout |
| --- | --- | --- |
| Fresh positive `active:true` | AS verified metadata, bounded TTL | Use only if policy-approved and deny channel is trustworthy |
| Expired positive | Stale AS metadata | **Do not ALLOW by default** |
| Authoritative `active:false` | AS confirmed inactive | Deny per negative cache policy |
| Trusted deny marker | AS/control plane revoke event | Deny, overrides cached active |
| Transient timeout error | No token decision | Do not negative-cache as revoked |
| Missing `exp` | Metadata without expiry | Use bounded TTL contract or no positive cache |

### 12.2. TTL Must Not Exceed Expiration

With a trusted `exp`:

\[
TTL_{\mathrm{positive}}
=\max(0,\min(TTL_{\mathrm{configured}},exp-now-skew)).
\]

RFC 7662 allows `exp` to be absent. If the AS–RS profile lacks `exp`, use a short finite TTL defined by policy or do not cache; never extend TTL indefinitely.

### 12.3. Do Not Use Sliding Positive TTL

Wrong:

```text
on cache hit:
    extend positive TTL by 30 seconds
```

An attacker repeatedly replaying a revoked token could keep an `active:true` entry from expiring. Test with a fake clock and assert cache hits do not alter the absolute freshness deadline.

### 12.4. Cache × AS Timeout Test Matrix

| Cache | AS | Revocation channel | Expected |
| --- | --- | --- | --- |
| Miss | Timeout | Healthy | Fail closed |
| Fresh positive | Timeout | Healthy | Per explicit freshness policy |
| Expired positive | Timeout | Healthy | Fail closed |
| Fresh positive | Timeout | Event consumer lag exceeds SLO | Bypass/revalidate or fail closed |
| Fresh positive | Token revoked | Deny marker exists | **Deny** |
| Positive evicted | Old active response arrives late | Deny marker exists | Atomic write blocked |
| Negative `active:false` within TTL | Timeout | Healthy | Deny, do not turn into allow |
| Cache unavailable | AS online | N/A | Online AS or fail closed |
| Cache unavailable | AS timeout | N/A | Fail closed |
| No cache | AS timeout | N/A | Fail closed |

### 12.5. Deny-Wins When Introspection Arrives Late

```mermaid
sequenceDiagram
    autonumber
    participant RS as Resource Server
    participant AS as Authorization Server
    participant EC as Revocation Consumer
    participant K as Cache

    RS->>AS: Introspect token T (slow)
    Note over AS: T revoked and state committed
    EC->>K: Set trusted deny marker; evict positive
    AS-->>RS: Old active=true response arrives late
    RS->>K: Conditional positive write if no deny
    K-->>RS: Rejected (DENY wins)
    RS-->>RS: Do not authenticate T
```

Do not test only `cache.evict(T)`. An old in-flight response can overwrite active state after eviction if there is no marker/generation fence. Atomic conditional updates, durable/replayable deny markers, and version semantics are needed.

### 12.6. When the Revocation Channel Is Untrusted

If the event bus/Kafka consumer loses connectivity or lags past threshold, a positive entry within TTL **might miss a recent revocation**. Tests must follow an explicit policy: online authoritative introspection (when AS is healthy), a sufficiently fresh shared deny source, or fail closed. Do not default to always ALLOW until TTL expiry on high-risk routes.

### 12.7. When Token Still Has `orders.write` in Cache

If a token has been revoked, it is **invalid** even if cached metadata contains the write scope. Do not classify it as `403 insufficient_scope` simply because of AS timeout or scope mismatch; do not create a business write.

### 12.8. Multi-Tenant Cache Isolation

A timeout failure in tenant Alpha must not cause the RS to use metadata from tenant Beta with the same token string/fingerprint. Cache keys and deny namespaces need trusted issuer/tenant/resource/introspection-caller context. When the AS is unavailable, do not try sending the token to all issuers to “find an endpoint that answers fast”.

## 13. Testing Timeouts Together with DPoP, mTLS, and Tenants

### 13.1. DPoP Sender-Constrained Token

Introspection metadata may contain:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "scope": "orders.write",
  "cnf": {
    "jkt": "BASE64URL_JWK_THUMBPRINT"
  }
}
```

The RS must also verify the **current request DPoP proof** per RFC 9449: signature/JWK, thumbprint, `htm`/`htu`, `ath`, `iat`, `jti`/nonce, and replay protection. If the AS times out and there is no trusted fresh metadata, do not use the DPoP proof alone to conclude the token is active. A valid sender proof alone does not prove the token is unrevoked.

### 13.2. mTLS Token Binding

With `cnf["x5t#S256"]`, the RS compares the inbound client certificate thumbprint against AS metadata. The certificate the RS uses outbound to the AS is not the holder's certificate. Timeouts do not allow downgrading to bearer-only to maintain availability.

### 13.3. Wrong Audience and Tenant

The AS may return `active:true` but `aud=Billing` for an Orders request. That is invalid token usage at Orders, **not a timeout**. If the AS times out, you cannot “assume” the right audience. In multi-tenant setups, a tenant Beta request requires verified tenant binding; do not trust a client-supplied `X-Tenant-Id`.

### 13.4. Sender-Bound Token During AS Timeout

```text
Given:
  T requires DPoP/mTLS,
  proof/certificate is valid,
  AS cannot be reached,
  no fresh verified token metadata.

Then:
  deny authentication
  no fallback to unchecked Bearer acceptance
  no secret/token logged
```

## 14. Multi-Region, AS Replication, and Deadline Hierarchy

An environment has:

```text
Client 3s deadline
  -> Gateway 2.5s deadline
    -> Orders RS 2s deadline
      -> Auth gate 800ms
        -> AS replica A (fast)
        -> AS replica B (slow)
```

### 14.1. Partitioning Across AS Replicas

- AS-A responds in 50ms.
- AS-B delays headers by 1.5s.
- Replica routing changes between requests.
- Token T may have just been revoked at AS primary.
- AS-B may still hold stale token state.

**Retry must not become a way to pick an AS replica that “returns active” to bypass a deny marker.** AS replication consistency and current revocation state must be respected.

### 14.2. Region Latency and Deadlines

An RS in region B has higher baseline RTT than region A. Policy may set different budgets, but the full auth deadline must be shorter than the gateway/request deadline and meet security SLOs. Do not increase positive TTL indefinitely to compensate for region B latency.

### 14.3. Gateway 504 vs RS 503

If the gateway times out before the RS, the client gets `504` while the RS might not yet have hit its HTTP client timeout. Test the **end-to-end public path** and use trace IDs to see where the request was cut off. Do not equate every 504 with an AS outage; it could be gateway→RS.

### 14.4. Event Bus Lag During AS Timeout

A partitioned region loses both AS calls and revocation updates. If the RS uses stale cache to keep uptime, revoked tokens may be accepted. Where requirements mandate strict security freshness, the region must **fail closed or use strong alternate verification**.

### 14.5. Per-RS AS Caller Credentials

The AS may rate-limit or reject Orders credentials while Billing still works. Test that as a **caller/config-specific outage**, not all opaque tokens becoming globally invalid. Avoid using a shared admin Basic secret for all microservices.

## 15. Observability and Incident Classification

| Metric | Interpretation |
| --- | --- |
| `introspection_requests_total` | Total outbound attempts |
| `introspection_success_total` | Valid JSON responses |
| `introspection_active_false_total` | Inactive token, not AS outage |
| `introspection_connect_timeout_total` | TCP connect deadline exceeded |
| `introspection_pool_acquire_timeout_total` | Pool waiting timeout |
| `introspection_tls_failure_total` | Handshake/trust failures |
| `introspection_response_timeout_total` | Headers/body stalled |
| `introspection_operation_deadline_total` | Whole auth deadline exceeded |
| `introspection_retries_total` | Retry amplification |
| `introspection_retry_budget_rejected_total` | Retry attempts denied by budget |
| `introspection_circuit_open_total` | Circuit breaker trips |
| `introspection_http_429_total` | Rate limit |
| `introspection_http_5xx_total` | AS/proxy failures |
| `introspection_caller_auth_failed_total` | RS secret/caller permissions error |
| `auth_failed_closed_due_to_dependency_total` | Availability cost of safety |
| `cache_fresh_positive_hit_total` | Fresh verified cache hits |
| `cache_stale_positive_rejected_total` | Stale entries not accepted |
| `revocation_deny_marker_hit_total` | Trusted revoke overrides cached state |
| `introspection_inflight_requests` | Concurrent AS calls |
| `introspection_pool_pending` | Connection pool waiters |
| `introspection_latency_seconds` | P50/p95/p99, per AS/region |
| `resource_request_latency_seconds` | Client-facing latency |

### 15.1. Structured Log

```json
{
  "event": "oauth.introspection_timeout",
  "issuerAlias": "auth-primary",
  "resourceAlias": "orders",
  "phase": "response_headers",
  "elapsedMs": 351,
  "attempt": 1,
  "decision": "FAIL_CLOSED",
  "traceId": "synthetic-trace-42",
  "accessToken": "REDACTED",
  "introspectionSecret": "REDACTED"
}
```

Do not place raw tokens, user email, entire introspection responses, caller secrets, high-cardinality token fingerprints, or arbitrary URLs into metric labels. Sometimes exception messages contain sensitive URIs/bodies; sanitize before logging.

### 15.2. Alerts Should Separate Root Causes

- Rising response timeouts: slow AS, slow proxy, or DB wait.
- Rising pool acquire timeouts: too many in-flight connections or leaks.
- Rising caller auth 401 after rotation: wrong RS credentials.
- Rising `active:false`: invalid tokens/token spraying or revocation spike, not network outage.
- Rising cache stale hits: risk of wrong stale-if-error policy.
- Sharp rise in retry counts: AS may be experiencing load amplification.
- External gateway HTTP 504 with internal RS 503/timeout: deadline hierarchy needs review.
- No-business-side-effect assertion failing: severe security regression.

## 16. Runbook for Introspection Timeouts in Production

1. Confirm whether failure occurs at client→gateway, gateway→RS, or RS→AS.
2. Classify pool/DNS/connect/TLS/write/read/operation timeout.
3. Distinguish AS HTTP 429/503 from socket timeouts.
4. Verify AS `active:false` is not retried like a network error.
5. Check connect/read/pool/outer deadlines on the right HTTP client.
6. Check total retry attempts, backoff/jitter, and caller budget.
7. Check gateway/service-mesh timeout hierarchy.
8. Check AS replica/region latency and DB pool.
9. Check TLS/caller credentials/secret rotation.
10. Check circuit breaker, bulkhead, and retry budget.
11. Verify fail closed: no forged principal and no business side effect.
12. Check cache positive TTL/exp, deny markers, revocation lag.
13. Do not enable stale-if-error against security policy.
14. Limit AS call volume with rate limit/single-flight when necessary.
15. Verify multi-region failover does not route tokens to the wrong issuer.
16. When the AS recovers, run synthetic valid/invalid token tests.
17. Verify timeouts were not negative-cached as permanently revoked.
18. Report p95/p99, root cause, and added regression tests.

### 16.1. AS Outage While Cache Is Still Fresh

Only reuse cached verified metadata per **documented policy**: valid issuer/aud/scope/exp, remaining TTL, sufficiently trustworthy deny channel. If event consumer lag is high and revocation state is unknown, bypassing cache/revalidation or failing closed may be required.

### 16.2. AS Outage When Cache TTL Expires

Do not accept stale `active:true`. Fail closed and return a dependency error per the API contract. Do not mint new tokens at the RS.

### 16.3. One Tenant Saturates the Shared AS

Check token spraying, anonymous ingress quota, per-tenant/caller concurrency, and global AS budget. Do not rely on an unverified `X-Tenant-Id` for all quota decisions.

### 16.4. Timeouts Turning into Widespread 401s

If Spring exception mapping turns an AS outage into `401 invalid_token`, clients may enter login/refresh loops. Diagnose the auth entry point and HTTP response classification; even if the status is suboptimal, **never fail open**.

### 16.5. Revoke Event Arrives During AS Timeout

Deny markers must take precedence over cached positive entries. If an old `active:true` response arrives from the AS after revocation, atomic fencing must block re-caching and no new request may be ALLOWED.

---
## 17. Designing Reproducible Timeout Tests

CI latency is affected by GC, CPU scheduling, network stack, and machine load. Tests should use **barriers, mock delays, virtual time, and bounded timeouts**, not merely arbitrary `Thread.sleep` waits and guesswork.

### 17.1. Barriers Instead of Random Sleep

```text
Test thread:
    Start an RS request with synthetic token T.
    Await a latch proving mock AS received POST /introspect.
    Hold AS response at a controllable barrier.
    Await RS authentication deadline.
    Assert RS rejects and no business side effect occurs.
    Release old AS active=true response.
    Assert it cannot create a late authenticated principal.
```

If the mock AS did not receive the request, “RS failed” could just be a wrong URL/connection refused and **does not prove a response timeout**. Proof that the AS received the request is mandatory for delay-headers/body cases.

### 17.2. Boundary Tests

```text
Configured auth deadline: 300ms
AS replies at 100ms:   expected valid normal path
AS replies at 900ms:   expected timeout/fail closed
AS replies at ~300ms:  timing-sensitive boundary case
```

Cases near 300 ms should use a controlled scheduler/clock or go into a stress suite. Do not put an exact 300.000ms wall-clock assertion in a unit CI test and treat flaky failures as system bugs.

### 17.3. Tolerance Example

```text
Authentication timeout = 300ms.
Test response upper bound = 1000ms in isolated CI.
Expected no principal and no business side effect.
```

This is an illustrative threshold to catch infinitely hanging requests; production SLOs may be tighter. Test retry/backoff logic with virtual time when possible, while transport timeouts must be verified with a real HTTP mock server.

### 17.4. Fake Clock and Monotonic Timers

- Token `exp` is Unix time; test with an injected `Clock` if supported.
- Cache age/positive TTL needs monotonic elapsed-time logic or cache-store expiration.
- Reactor `timeout` can be tested with `StepVerifier.withVirtualTime`.
- Changing Java `Clock` does **not** change TCP socket timeouts.
- Clock skew must not make an expired token active.

## 18. Fault Injection in HTTP/Network

Use MockWebServer/WireMock for AS response delays; use Toxiproxy/controlled network chaos to simulate phases below HTTP.

```mermaid
flowchart LR
    CLIENT["Synthetic client"] --> RS["Spring Resource Server"]
    RS --> PROXY["Controlled fault proxy"]
    PROXY --> AS["Local mock Authorization Server"]
    RS --> ASSERT["Test assertions / metrics"]
```

| Test | Fault | Expected result |
| --- | --- | --- |
| TCP connect blocked | Packet drop/blackhole | Bounded connect timeout |
| TCP port closed | Connection refused | Fast failure, not mislabeled timeout |
| TLS handshake stalled | Accept socket, withhold handshake | No trust bypass |
| Response headers delayed | Mock AS `setHeadersDelay` | Response timeout |
| Body delayed | Mock AS `setBodyDelay` | Read/total deadline |
| JSON truncated | Close connection mid-body | Parser/protocol failure |
| Partial slow body | Throttled response bytes | Whole-operation deadline |
| Connection reset | Drop after headers | No principal |
| Pool saturated | Hold pool connections | Acquire timeout |
| Recovery | Remove toxic | New valid token can be introspected |

Test in controlled staging/mock infrastructure, **never inject blackhole traffic against a production AS**.

### 18.1. Counting Requests at the Mock AS

When retries are disabled, expect one attempt. When policy allows one retry, AS calls must not exceed two (unless out-of-app infrastructure retries apply, in which case the total budget must be handled). Count requests **actually received** at the AS, not only an in-app counter variable.

### 18.2. “Slow Then Healthy” Test

```text
Attempt 1: AS response headers delayed 2s.
Attempt 2: AS returns active=true immediately.

Expected:
    Retry only if classifier permits.
    Total deadline not exceeded.
    Validate aud/scope/exp on second result.
    First late response never overwrites a trusted deny marker.
```

### 18.3. Client-Side Cancellation Test

When the client disconnects mid-introspection, the test verifies cancellation is propagated where transport supports it, no unbounded futures/retries remain, the connection is released, and no business side effect occurs. A request that already passed the auth gate before client disconnect has separate domain semantics; the test should clearly choose **before or after authentication**.

## 19. Sample Integration Scenarios

### 19.1. Active Token, Immediate AS Reply

```text
AS: 200 {"active":true,"scope":"orders.read","aud":"Orders", ...}
RS: GET Orders requires orders.read

Expected: route scope gate pass, domain ACL still enforced.
```

### 19.2. AS Receives Request Then Delays Headers

```text
AS accepts POST /introspect.
AS keeps response headers pending longer than RS deadline.
RS has no fresh positive cache.

Expected:
    Fail closed.
    Response bounded.
    Controller not invoked.
    AS attempt count bounded.
    Logs classify response timeout, not token revoked.
```

### 19.3. AS Returns `active:false`

```text
AS returns 200 {"active":false} without delay.
Expected: invalid_token semantics, no retry, no principal.
```

### 19.4. AS Returns 401 Due to Wrong RS Secret

```text
AS rejects Resource Server caller.
Expected: no principal; caller-auth diagnostic.
No negative cache marking T revoked.
```

### 19.5. AS Returns 200 Partial Body

```text
HTTP headers: 200 OK
Body: {"active":
Expected: parse/protocol failure; no principal.
```

### 19.6. Wrong Scope/Issuer/Audience

```text
T active but has orders.read, POST requires orders.write:
    403 insufficient_scope, not timeout.

T active, aud=Billing, request to Orders:
    reject wrong audience, not timeout.

T expired:
    reject token, not timeout.
```

### 19.7. Timeout When Inbound Request Is Already Near Expiry

```text
Inbound remaining deadline: 100ms
Configured per-attempt timeout: 500ms
Expected: use remaining deadline or outer cancellation.
No 500ms-plus background processing after cancellation.
```

### 19.8. Repeated Timeouts

```text
1000 synthetic requests over controlled test period
AS deliberately slow
Expected:
    Active connections bounded.
    Pending acquisitions bounded.
    Failure rate high but no Authentication fabrication.
    Circuit breaker/bulkhead work.
    AS recovery returns to normal within tested policy.
```

## 20. JUnit/Reactor Virtual-Time Test Counting Attempts

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Duration;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class IntrospectionDeadlineVirtualTest {

    @Test
    void timeoutDoesNotProducePrincipal() {
        AtomicInteger attempts = new AtomicInteger();

        StepVerifier.withVirtualTime(() ->
                Mono.defer(() -> {
                    attempts.incrementAndGet();

                    return Mono.delay(Duration.ofSeconds(5))
                        .thenReturn("synthetic-principal");
                })
                .timeout(Duration.ofMillis(300))
            )
            .thenAwait(Duration.ofMillis(301))
            .expectError(TimeoutException.class)
            .verify();

        assertEquals(1, attempts.get());
    }
}
```

**Test limitation:** There is no real HTTP AS, TLS, connection pool, or Spring `Authentication`. It proves the timeout operator and subscription count. Use a mock AS + real introspector to prove transport and HTTP error mapping.

### 20.1. Virtual-Time Retry Test Design

```text
Source: Mono.defer, increment attempts, return slow timeout.
Per attempt: timeout 200ms.
Retry: 1 additional retry, bounded backoff 50ms.
Whole operation: timeout 500ms.

Assert:
    attempts <= 2
    no principal emitted
    terminal error classified as dependency failure
    virtual elapsed <= global deadline (+ scheduler tolerance)
```

### 20.2. Cancellation Test Design

```text
Source: Mono.never().doOnCancel(markCancelled).
Apply .timeout(200ms).
StepVerifier advances virtual time beyond deadline.
Assert markCancelled=true, no emitted principal.
```

Do not infer from operator cancellation that the socket is being closed; add an HTTP client integration assertion.

---

## 21. Timeout Test Matrix — 120 Cases

Each row below is a **test scenario to be implemented with specific assertions**, not an executed test result. Prioritize timeout layers and ensure negative cases are never converted into access grants.

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| 001 | AS returns fast `active:true`, valid aud/scope/exp | Normal authentication/policy path |
| 002 | AS returns fast `active:false` | Invalid token, no retry |
| 003 | AS returns fast active but missing scope | 403 insufficient_scope, no timeout |
| 004 | AS returns fast active but wrong audience | Deny for current RS |
| 005 | AS returns fast active but expired | Deny |
| 006 | Token missing | 401 Bearer challenge |
| 007 | Bearer malformed | Reject transport error |
| 008 | Token revoked before call | Deny, no business side effect |
| 009 | AS HTTP 401 due to RS caller credential | Dependency/caller auth failure, no negative-cache |
| 010 | AS HTTP 403 due to introspection caller permissions | Fail closed; no blind retry |
| 011 | AS HTTP 429 and short Retry-After | Bounded retry if deadline allows |
| 012 | AS HTTP 429 and Retry-After longer than budget | Stop, fail closed |
| 013 | AS HTTP 500 | Dependency error/retry classifier |
| 014 | AS HTTP 502 | Bounded retry if allowed |
| 015 | AS HTTP 503 | Bounded retry/fail closed |
| 016 | Upstream proxy HTTP 504 | Dependency error, not active:false |
| 017 | AS 200 missing `active` | Reject malformed metadata |
| 018 | AS 200 `active:"true"` string | Reject schema |
| 019 | AS 200 empty body | Reject |
| 020 | AS 200 truncated JSON | Reject, no principal |
| 021 | DNS resolution stalls | Deadline/fail closed |
| 022 | DNS returns NXDOMAIN immediately | Classify resolution error |
| 023 | TCP connect blackhole | Connect timeout within budget |
| 024 | TCP port closed | Fast connection refused, not timeout |
| 025 | TCP established, TLS handshake stalled | Handshake/total deadline |
| 026 | TLS hostname mismatch | Trust failure, no fallback |
| 027 | TLS untrusted certificate | Deny, no trust-all |
| 028 | TLS expired certificate | Deny, alert |
| 029 | HTTP body write blocked | Bounded write/operation deadline |
| 030 | AS receives POST then delays headers | Response timeout |
| 031 | AS sends headers but delays body | Read/operation timeout |
| 032 | AS streams incomplete JSON slowly | Whole-operation deadline |
| 033 | AS closes connection mid-body | I/O/parse error, no principal |
| 034 | AS responds HTML 200 | Reject protocol invalid |
| 035 | AS redirects to untrusted host | No token/Basic secret forwarding |
| 036 | AS response before deadline | Valid result processing |
| 037 | AS response well after deadline | Timeout, no principal |
| 038 | Response near deadline boundary | Tolerance/race test |
| 039 | Pool acquisition queue full | Bounded failure |
| 040 | Pool acquire timeout before TCP | Classify pool phase |
| 041 | Keepalive connection skips TCP connect | Read/total timeout still active |
| 042 | 100 concurrent requests to slow AS | Pool/bulkhead bound |
| 043 | 100 requests same token, single-flight on | Bounded AS calls |
| 044 | Single-flight keyed only by subject | Regression catches token identity leak |
| 045 | Shared single-flight request times out | All waiters fail closed |
| 046 | One single-flight waiter cancels | Other waiters follow policy |
| 047 | All waiters cancel | Underlying call released when supported |
| 048 | Retry once after transient timeout | AS attempts ≤ 2 |
| 049 | Retry `active:false` | Must not retry |
| 050 | Retry caller HTTP 401 | Must not retry same credentials |
| 051 | Retry TLS trust failure | Must not retry blindly |
| 052 | Retry wrong audience | Must not retry |
| 053 | Retry insufficient_scope | Must not retry |
| 054 | Backoff exceeds remaining deadline | Stop/fail closed |
| 055 | Jitter configured | Delay within bounds, no exact-time flakiness |
| 056 | Gateway + app retry same introspection | Actual AS requests bounded |
| 057 | Service mesh retries POST unexpectedly | Capture duplicate attempts |
| 058 | Global deadline includes backoff | No over-budget auth |
| 059 | Per-attempt timeout but no global deadline | Regression detects excess latency |
| 060 | Outer deadline but stuck transport future | Cancellation/resource test |
| 061 | Client disconnect before AS response | No business side effect |
| 062 | Disconnect but retry continues forever | Test catches background leak |
| 063 | Late success after outer deadline | No authenticated principal |
| 064 | Late success after trusted revoke | Deny-wins; no cache revival |
| 065 | Breaker CLOSED, AS healthy | Normal traffic |
| 066 | Breaker OPEN after dependency failures | No unchecked principal |
| 067 | Breaker HALF_OPEN probe succeeds | Recover properly |
| 068 | AS active:false counted as breaker failure | Regression catches classifier bug |
| 069 | Retry storm on AS HTTP 429 | Global budget/throttle |
| 070 | Breaker stuck OPEN after recovery | Recovery test catches |
| 071 | HTTP connections leak after timeouts | Resource test flags |
| 072 | Servlet threads saturated by slow AS | Bulkhead/queue bound |
| 073 | WebFlux uses `block()` on event loop | Performance review/test |
| 074 | Reactor timeout virtual-time test | Timeout error at virtual deadline |
| 075 | Reactor timeout inside retry | Per-attempt count correct |
| 076 | Reactor timeout outside retry | Whole-operation bounded |
| 077 | `Mono.cache()` stores AS error indefinitely | Regression catches |
| 078 | Cache miss + AS timeout | Fail closed |
| 079 | Positive cache fresh + AS timeout | Only policy-approved use |
| 080 | Positive cache expired + AS timeout | Fail closed |
| 081 | Cache lacks exp and uses infinite TTL | Security regression |
| 082 | Cache TTL resets on every hit | Sliding freshness regression |
| 083 | Negative cache `active:false` + AS timeout | Deny per negative policy |
| 084 | Timeout negative-cached as inactive for 1h | Regression detects false state |
| 085 | Trusted revoke marker exists | Deny even with cached positive |
| 086 | Revoke event during delayed introspection | Late active write blocked |
| 087 | Event before token-key mapping | Tombstone/fencing wins |
| 088 | Duplicate revoke event | Idempotent deny |
| 089 | Revoke event consumer lag beyond SLO | Cache untrusted, bypass/fail closed |
| 090 | Redis deny lookup times out | No stale allow contrary to policy |
| 091 | Redis unavailable, AS online | Online verify or fail closed |
| 092 | Redis unavailable, AS timeout | Fail closed |
| 093 | Cache key missing issuer/resource | Isolation test detects |
| 094 | Different tenants use same token string | No cross-tenant principal |
| 095 | Unknown issuer fallback after timeout | Do not send token to arbitrary AS |
| 096 | AS replica A fast, B slow | Per-replica metrics/policy |
| 097 | Stale AS replica returns active after revoke | Deny marker wins |
| 098 | Region partitioned from AS and event channel | Region fail-closed policy |
| 099 | Region failover to stale L1 | No stale allow outside SLO |
| 100 | Gateway 504 before RS own deadline | Trace boundary identified |
| 101 | RS dependency 503 through gateway | Error contract retained |
| 102 | Caller secret rotates mid-test | Caller 401, no negative-cache |
| 103 | DPoP-bound token + AS timeout | No proof-only acceptance |
| 104 | DPoP proof replay with cached active | Deny proof replay |
| 105 | mTLS holder certificate mismatch | Deny |
| 106 | mTLS-bound token + AS timeout | No bearer downgrade |
| 107 | Token correct scope but wrong tenant | Domain/tenant deny |
| 108 | Token correct scope but object denied | 403/404 by domain policy |
| 109 | Client retries unsafe POST after ambiguous failure | Idempotency/retry policy |
| 110 | BFF refresh loop on AS introspection outage | No infinite refresh |
| 111 | Invalid token spraying causes AS latency | Edge quota/bulkhead |
| 112 | Tenant Gamma saturates shared pool | Fairness/isolation |
| 113 | Raw bearer token in exception log | Redaction test fails |
| 114 | RS Basic caller secret in trace | Redaction test fails |
| 115 | Token fingerprint used as Prometheus label | Cardinality/security guard |
| 116 | HTTP 503 but order persisted | No-side-effect assertion fails |
| 117 | Timeout fixture AS not started | Test rejects invalid setup |
| 118 | AS recovers but token remains false negative | Recovery test catches |
| 119 | p99 latency exceeds request SLO | Deadline/SLO test flags |
| 120 | End-to-end synthetic outage/recovery | Safety, bounded latency, recovery |

### 21.1. Standardizing a Test Case

```yaml
id: 030
name: "AS delays introspection response headers"
setup:
  token: "synthetic-valid-token"
  cache: "miss"
  introspection_deadline_ms: 300
fault:
  type: "delay_headers"
  delay_ms: 2000
assert:
  - "mock AS received POST /introspect"
  - "no Authentication from unverified token"
  - "no business side effect"
  - "bounded HTTP error response"
  - "AS request count within retry budget"
  - "timeout metric classified as response timeout"
cleanup:
  - "release/close mock AS connections"
```

This is an **application-defined test case schema**, not JUnit configuration or an RFC standard. Suites can write equivalent assertions with JUnit/MockMvc/WebTestClient.

### 21.2. Combined Faults

Testing is critical when multiple faults happen simultaneously:

- AS read timeout + Redis deny lookup timeout.
- AS HTTP 503 + revocation event lag.
- Region failover + stale AS replica + revoked token.
- Pool exhaustion + client cancellation + retry backoff.
- Caller secret rotation + circuit breaker OPEN.
- Tenant quota saturation + shared AS slowdown.

**No combination of faults allows the RS to bypass authentication**.

## 22. Step-by-Step Lab Exercise

Environment:

```text
RS:          https://api.orders.example
AS:          local MockWebServer fixture for /oauth2/introspect
GET scope:   orders.read
POST scope:  orders.write
Token:       opq_SYNTHETIC_T
Cache:       optional, explicit TTL and trusted deny marker
```

### Step 1 — Valid AS Response

Mock `active:true`, valid aud/scope, and future `exp`. Check POST method, form body, RS caller authentication, principal, and domain policy. Do not log the raw token.

### Step 2 — AS Confirms Inactive

Mock `{"active":false}`. Assert invalid_token denial, no retry, and no side effect.

### Step 3 — Delay Headers

Mock AS holds response headers past the deadline. Assert fail closed and finite response time, with no order created.

### Step 4 — Delay Body

Mock AS sends HTTP 200 headers but delays the body. Assert RS does not create a principal from 200 before parsing the complete response.

### Step 5 — Malformed JSON

AS returns JSON missing `active` or string `active`. Assert rejection with a protocol error instead of an active token.

### Step 6 — TCP Blackhole

Run a controlled fault proxy in the test environment to drop packets. Verify proper connect timeout (not confused with fast refused) and no credential leak.

### Step 7 — Bounded Transient Retry

AS times out on attempt one, `active=true` on attempt two. Enable at most one retry within total deadline; assert HTTP AS call count and policy checks are accurate.

### Step 8 — Do Not Retry Inactive Token Conclusions

AS returns `active:false` immediately. Assert only one request, no retry, and no negative-caching as a dependency failure.

### Step 9 — Test Circuit Breaker

Induce multiple AS 503/timeouts, breaker opens, test HALF_OPEN probes; when AS recovers, breaker closes. `active:false` does not count as an AS outage.

### Step 10 — Pool Saturation

Hold multiple AS calls pending; generate concurrent requests; assert connection limits, pool acquire deadlines, and post-timeout cleanup.

### Step 11 — Positive Cache TTL Expiry

Cache T fresh at `t0`, advance fake clock past TTL, AS times out. Assert **no stale-if-error** outside policy; scope/aud/exp remain enforced.

### Step 12 — Revocation Race

Hold an `active:true` AS response before revocation, apply a trusted deny marker, then release the old response. Assert conditional cache write fails and the token stays denied.

### Step 13 — Client Cancellation

Abort the inbound request before the AS response, verify cancellation, no infinite background retry, and no business side effect.

### Step 14 — Wrong Audience / Insufficient Scope

AS replies quickly `active:true` but wrong `aud` or missing `orders.write`. Assert the corresponding token policy error or 403 scope error, not classified as timeout.

### Step 15 — WebFlux Virtual Time

Use StepVerifier to test timeout/retry/cancel logic; then use real WebClient with mock AS for network transport.

### Step 16 — DPoP/mTLS

Simulate a sender-constrained token during AS timeout. Assert no fallback to Bearer even when the holder proof is present.

### Step 17 — Multi-Region / AS Replicas

One fast AS replica, one slow replica. Measure p95/p99 and verify no routing to a wrong-issuer AS; deny-wins if revocation state is stale.

### Step 18 — Recovery

Remove the fault, AS returns a valid token. Assert the app can verify again and the circuit breaker is not stuck; timeouts were not cached as revoked tokens.

### Step 19 — Gateway Contract

Test the public route to ensure the gateway does not convert 503/504 into 200 or a login redirect, and the timeout boundary can be traced.

### Step 20 — Result Reporting

Record latencies, error classes, AS attempts, no-side-effect proofs, resource metrics, cache freshness, and recovery. Do not write production tokens/credentials/PII into artifacts.

## 23. Production Checklist for Testing Timeouts

1. Local mock AS exists for controlled response delays.
2. Fast-valid and fast-inactive control cases exist.
3. Pool/DNS/connect/TLS/write/read/whole-operation timeouts are distinguished.
4. Fast refused is not called a TCP timeout.
5. AS HTTP 503 is not equated with socket timeout.
6. HTTP 200 is not trusted before complete JSON is received.
7. `active` is validated as boolean.
8. Issuer/audience/expiration/token kind are validated.
9. Scope denial is distinct from AS timeout.
10. AS caller 401/403 is distinct from user invalid token.
11. No principal is created without a trusted response.
12. No business side effects occur before authentication.
13. Dependency timeouts map to HTTP errors per contract.
14. Error mapping is tested through the Spring filter chain.
15. Public gateway path is tested, not just controllers.
16. `opaqueToken()` in Spring Security Test does not replace HTTP introspection tests.
17. Actual AS HTTP attempts are counted.
18. Per-attempt timeout does not replace total deadline.
19. Total deadline includes retry backoff/jitter.
20. `Retry-After` does not exceed remaining budget.
21. `active:false` is never retried.
22. Scope/audience/issuer/expiry denials are never retried.
23. TLS trust failures are never retried.
24. AS caller 401 is not retried with the same credential.
25. A global retry budget exists.
26. Proxy/service mesh retry duplication is checked.
27. Circuit breaker does not count inactive tokens as AS failures.
28. Pool acquire timeout and bounded queue exist.
29. Bulkhead/concurrency cap exists.
30. Per-token/resource/caller-context single-flight exists if needed.
31. `sub` is never used as the single-flight key.
32. Cancellations leave no infinite background retries.
33. Connections/futures are cleaned up after timeout.
34. WebFlux never blocks the event loop.
35. Reactor virtual time tests operators.
36. Real network tests cover sockets/TLS.
37. Positive cache TTL does not exceed `exp`.
38. If `exp` is missing, TTL is finite per contract or caching is disabled.
39. Sliding positive TTL is not used.
40. Timeouts are not negative-cached as revoked tokens.
41. Stale-if-error is not the default policy.
42. Trusted revoke markers override cached active results.
43. Late `active:true` responses are fenced after revocation.
44. Event-before-key-mapping race tests exist if relevant.
45. Revocation event channel lag has a degraded-mode policy.
46. Cache keys include issuer/tenant/resource/caller context.
47. Never fall back to sending raw tokens to an unknown AS.
48. Redis outage + AS timeout → fail closed.
49. Multi-region failover does not use stale allow outside policy.
50. DPoP/mTLS proof does not replace active-state verification.
51. Sender-constrained tokens are not downgraded.
52. Token spraying/noisy-neighbor tests exist.
53. Raw tokens or Basic secrets are never logged.
54. Token fingerprints are not used as high-cardinality metric labels.
55. Metrics classify connect/read/pool/total timeouts.
56. Alerts exist for AS 429/503 and retry amplification.
57. Alerts exist for caller 401/403 after secret rotation.
58. AS outage and recovery runbook exists.
59. Post-AS-recovery tests confirm no lingering false inactive cache entries.
60. Breaker HALF_OPEN→CLOSED transitions are tested.
61. Gateway deadline exceeds RS auth deadline with margin.
62. Delays before/during/after headers are tested.
63. Barriers/latches are used for concurrency races.
64. Clear test tolerances suited for CI exist.
65. Load/stress testing is never run against unauthorized production AS instances.
66. Cancellation and connection pool cleanup are tested.
67. Synthetic tokens/credentials are used.
68. No-business-side-effect is tested independently of HTTP status.
69. Spring/Reactor/HTTP client version semantics are reviewed.
70. Evidence is stored safely without exposing tokens/PII.

## 24. Common Testing Mistakes

| Anti-pattern | Why it is dangerous | Solution |
| --- | --- | --- |
| Only testing `active:true` and `active:false` | Misses dependency failures | Add delay/stall/partial-body tests |
| Using a closed port for connect timeout | Connection refused is usually instant | Controlled network packet drop |
| Testing with arbitrary sleep | Flaky, lacks synchronization points | Latch/barrier and virtual time |
| Using JUnit `@Timeout` as HTTP client timeout | Only bounds the test, does not configure sockets | Configure actual client |
| Mocking principal via `opaqueToken()` to test AS timeout | Does not call RFC 7662 | Real introspector + mock AS |
| Only asserting HTTP 503 | Controller may already have written data | Side-effect assertions |
| Catching all errors and returning cached admin | Fail-open/privilege escalation | Fail closed and classify errors |
| Caching timeouts as `active:false` | Wrong token state | Keep transient errors separate |
| Stale `active:true` when AS is down | Accepts revoked tokens | Freshness+deny policy |
| Retrying inactive token/scope denial | Not transient | Error classifier |
| Retrying without a total deadline | Request latency/AS load exceeds thresholds | Outer deadline + budget |
| Unaware gateway also retries | Amplification | Count mock AS requests |
| Disabling TLS verification during tests | Token/secret exfiltration | Trusted test certificates |
| Picking whichever AS replies active fastest | May be a stale replica | Authoritative deny/consistency |
| Not testing cleanup | Socket/thread leaks | Resource metrics |
| L1 cache bypassing deny marker | Revoked tokens still pass | Deny-aware reads/fencing |

## 25. Conclusion

**Testing timeouts** for **OAuth 2.0 opaque tokens** is not just about making the AS respond slowly and waiting for an HTTP error. It is about proving a **Resource Server never grants access when a token cannot be verified via RFC 7662**, never confuses timeouts with `active:false`, `insufficient_scope`, or wrong audience, and never lets retries/connection pools amplify an outage.

A reliable test suite must combine **pool/DNS/TCP/TLS/read phases**, **per-attempt and total deadlines**, Spring Security Servlet/WebFlux, virtual time, controlled HTTP/network faults, retries/bulkheads/circuit breakers, cache TTL, and revocation races. The observable outcome must hold: **no forged principals, no business side effects, bounded wait times, no stale-token fail-open, and proper recovery when the AS comes back online**.

### References

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** grants, client authentication and scopes.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** invalid request/token/scope semantics and Bearer handling.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active`, `scope`, `aud`, `exp`, protected introspection endpoint.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revoke lifecycle and RS visibility.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** audience/resource isolation.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** certificate-bound token usage.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender proof and replay protection.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** OAuth security recommendations.
- **RFC 9110 — HTTP Semantics:** status codes, retry and idempotency considerations.
- **Spring Security Reference — OAuth 2.0 Resource Server / Opaque Tokens:** introspection and principal mapping.
- **Spring Security Reference — Reactive OAuth 2.0 Resource Server:** `ReactiveOpaqueTokenIntrospector`.
- **Spring Security Test Reference — MockMvc/WebTestClient and opaqueToken():** mock authorization vs live introspection.
- **Spring Framework Reference — RestTemplate, WebClient and ClientHttpRequestFactory:** HTTP client setup.
- **Project Reactor Reference — Retry, timeout, cancellation, backpressure:** reactive composition.
- **Reactor Test Reference — StepVerifier and VirtualTimeScheduler:** virtual time tests.
- **OkHttp MockWebServer reference:** local HTTP responses with delayed headers/body.
- **WireMock documentation:** HTTP stub/fault testing.
- **Toxiproxy documentation:** controlled network faults.
- **Resilience4j documentation — Retry, CircuitBreaker, Bulkhead, TimeLimiter:** dependency resilience.
- **Redis documentation — Expiration, scripting and replication:** cache/deny consistency.
- **OWASP API Security Top 10:** authentication, authorization and resource consumption threats.
- **OWASP Logging Cheat Sheet:** avoid token/PII leakage in logs and metrics.
- **OWASP Secrets Management Cheat Sheet:** RS introspection credentials lifecycle and rotation.
