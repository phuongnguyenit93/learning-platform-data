# Retrying Introspection

A **Resource Server (RS)** receives an opaque access token via `Authorization: Bearer ...` and must verify token status with the **Authorization Server (AS)**. Per **RFC 7662 — OAuth 2.0 Token Introspection**, the RS typically sends an **HTTPS POST** to the introspection endpoint and reads `active`, `scope`, `aud`, `exp`, and related metadata. But what happens when the connection times out, the AS returns `503 Service Unavailable`, or the AS applies rate limiting with `429 Too Many Requests`?

**Retrying introspection** is the mechanism of **re-attempting a token verification request when the failure is genuinely likely to be transient**. It helps improve availability during brief glitches, but if poorly designed it turns a slow authentication system into an **introspection storm**, increasing AS load, extending tail latency, masking credential errors, or most dangerously creating a **fail-open** path.

The lesson **"Retrying Introspection"** belongs to the **Remote call resilience** chapter, module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. It connects HTTP/retry semantics, Spring Boot/Spring Security WebFlux and MVC, Reactor retry/backoff, per-request deadlines, caching/revocation, fail-closed behavior, scope/audience, monitoring, and testing with a mock AS. The core focus is **opaque access tokens**; JWTs are only compared where helpful to clarify dependencies. Examples use **Spring Boot 3.x / Spring Security 6.x**, Java 17+, and RFCs; verify exact dependency version APIs before implementation.

> **Golden rule:** **Retries must never manufacture access permissions**. They only give the RS a finite number of extra chances to obtain a **trustworthy introspection response**. When unable to verify the token via a policy-valid unexpired cache entry or the AS, the RS **must not guess `active:true`**. HTTP 200 + `active:false` is a conclusion that the token is invalid, **not a network error to retry**.

## 1. Context: The AS Sits on the Authentication Path

Normal flow:

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client / BFF
    participant RS as Resource Server
    participant A as Authorization Server
    participant D as Orders Domain Service
    C->>RS: GET /api/orders/ord-123<br/>Authorization: Bearer T
    RS->>A: POST /introspect<br/>token=T + RS caller authentication
    A-->>RS: HTTP 200 {"active":true, "scope":"orders.read", ...}
    RS->>RS: Kiểm tra active / audience / expiry / scope
    RS->>D: Principal đã xác minh + action
    D->>D: Kiểm tra tenant / owner / ACL
    D-->>C: 200 hoặc 403/404
```

When the RS **lacks valid cached metadata**, the RS → AS step is a **synchronous dependency for the authentication decision**, even if HTTP is executed with a reactive client. A slow network call can slow down the entire API request.

### 1.1. Opaque tokens and JWTs have different dependencies

| Property | Opaque token with introspection | Locally verified JWT |
| --- | --- | --- |
| What the RS receives | String not carrying trustworthy claims on its own | Token containing claims and signature |
| Primary verification source | AS introspection/trusted token store | Verify signature and claims |
| Loss of AS connectivity | Cache misses may fail to verify | If keys are already cached, can still verify offline |
| Revocation before expiration | AS can report inactive on the next query | Offline signature verification does not automatically know revocation |
| Per-token retries | Possible on transient network/AS errors | No introspection call by default |
| Stale cache risk | `active:true` may be stale after revocation | Claims remain valid until `exp` without extra revocation state |

**Do not switch from opaque to JWT just to avoid handling retries** without evaluating revocation requirements, sender constraints, audience, and latency.

### 1.2. At which layer should retries occur?

Retries can exist in many places:

```text
Client SDK
    -> API gateway
       -> Spring Resource Server
          -> HTTP/WebClient to AS
             -> AS gateway
                -> token store
```

If each layer independently retries multiple times, total calls can grow exponentially. For example, **if RS retries twice and the proxy also retries twice**, one inbound introspection need at the RS can turn into **up to 3 × 3 = 9 HTTP attempts** downstream, depending on actual timeouts/proxy behavior.

**Designate one primary retry owner**, or split budgets explicitly. Never let gateway, service mesh, WebClient, and Reactor all retry uncontrollably.

## 2. What Retry Is and What It Is Not

**Retry**: re-executing the same introspection request when the previous attempt **did not yield a trustworthy verification result** due to an error classified as transient.

**Not retry**:

- Retrying to turn an inactive token into an active one.
- Switching issuer URLs based on client input until some AS returns active.
- Bypassing TLS certificate verification errors.
- Trying an admin secret or another caller credential when the AS returns 401.
- Falling back to an expired token cache.
- Fabricating a fake principal during an AS outage.
- Refreshing the access token on the OAuth client's behalf at the Resource Server.
- Re-submitting the client's **POST business operation** simply because introspection failed.

### 2.1. Comparing responses

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

**Do not retry** because the AS has answered regarding **token state**.

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 1
```

This may be a **transient AS failure**. The RS may retry if total deadline, retry budget, and AS policy permit.

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="introspection"
```

This may be an **RS caller authentication failure against the AS**; retrying with the same client ID/secret usually only increases load and obscures the root cause. Distinguish it from the HTTP 401 the RS returns to the client when the Bearer token is invalid.

### 2.2. Caller verification differs from token verification

| Information | Where does it appear? | Purpose |
| --- | --- | --- |
| `Authorization: Bearer T` | Client → RS | Present access token T |
| `token=T` | Form body RS → AS | Token to introspect |
| `Authorization: Basic ...` | RS → AS | Authenticate the RS caller |
| `active: true/false` | AS → RS | Token status |
| `scope`, `aud`, `exp` | AS → RS | Metadata the RS must verify |

If the RS Basic credential is wrong, **retrying with the same credential will not fix the error**; rotation/config/AS registration fixes are required. If the user's Bearer token is revoked, **never retry hoping to catch an active response**.

## 3. RFC 7662: Semantics of the Introspection Request

Sample request:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Authorization: Basic <ORDERS_RS_INTROSPECTION_CREDENTIALS>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_EXAMPLE_TOKEN&token_type_hint=access_token
```

- `POST`: the method mandated by RFC 7662.
- `application/x-www-form-urlencoded`: form body format.
- `token`: required parameter.
- `token_type_hint`: optional, not proof of token type.
- HTTP Basic is only **one caller authentication mechanism**; the AS may require another method.
- The endpoint must be a **trusted HTTPS URL**, never client-supplied.

### 3.1. Can POST introspection be retried?

**HTTP POST is not assumed idempotent by default at the general HTTP layer.** However, by standard purpose, introspection is a **token state lookup**, not a business state-mutating command. With a compliant AS that supports retries, repeating the query may be acceptable semantically.

Still evaluate:

1. Does the AS trigger side effects such as audit records, throttling counters, or quota charging?
2. Could the second query happen after the token has been revoked or expired?
3. Does client authentication involve nonces/one-time assertions that must be regenerated per attempt?
4. Will a proxy retry again on top?
5. Does the AS specify attempt limits or `Retry-After`?
6. Is the request guaranteed to re-execute intact, against the right issuer and credentials?

**A repeated introspection POST can legitimately return a different result because token state changes over time; that is normal.** Never force the new response to match the old one or "pick `active=true` from any single attempt".

### 3.2. Retries must rebuild new requests safely

With reactive HTTP clients, each subscription/retry can initiate a new network call. Ensure you:

- Re-form-encode the **exact token**.
- Never put the token into a URL query string.
- Authenticate the RS caller with the proper method and secret version.
- Never forward credentials to an unfamiliar redirect host.
- Never store/log raw tokens across attempts.
- Never pull a cache entry belonging to a different token/issuer.
- Never trigger business side effects because introspection retry is purely an **authentication query**.

## 4. Error Classification: The Most Critical Decision

**Never retry on every Exception.** First separate **token state**, **caller auth/config**, **network/transient AS availability**, and **trust/protocol failure**.

### 4.1. Retry policy table

| Situation | Retry? | Reason and handling |
| --- | --- | --- |
| HTTP 200 + `active:true` | **No** | Verdict obtained; continue validation/policy |
| HTTP 200 + `active:false` | **No** | AS confirmed token is inactive |
| HTTP 200 + `active:"true"` | **No** | Wrong JSON type, protocol error |
| HTTP 200 missing `active` | **No** | Invalid response contract |
| HTTP 200 + wrong `aud` | **No** | Token not intended for this RS |
| HTTP 200 + missing scope | **No** | Authorization denial, not transient |
| HTTP 400 `invalid_request` | **No** | Malformed form/contract request |
| HTTP 401 at AS | **No** | RS caller auth failed |
| HTTP 403 at AS | **No** | RS caller lacks permission to introspect |
| HTTP 404 endpoint missing | **Not by default** | Usually wrong URI configuration |
| HTTP 408 | **Possible** | Timeout; only under policy and deadline |
| HTTP 409 | **Not by default** | Depends on contract extensions |
| HTTP 429 | **Conditionally** | Respect `Retry-After` and budget |
| HTTP 500 | **Conditionally** | Transient if AS contract permits |
| HTTP 502 | **Conditionally** | Upstream gateway error |
| HTTP 503 | **Conditionally** | AS unavailable |
| HTTP 504 | **Conditionally** | Gateway timeout |
| Network connection reset | **Conditionally** | Possibly transient; must classify root cause |
| Connect timeout | **Conditionally** | Possibly temporary |
| Read/response timeout | **Conditionally** | Possibly temporary; total deadline critical |
| DNS NXDOMAIN/wrong hostname | **Not by default** | Likely persistent config/trust error |
| TLS invalid certificate/hostname | **No** | Trust/security failure |
| SSL handshake auth failure | **No** | Credential/mTLS/trust issue |
| Malformed JSON body | **Not by default** | Protocol/data issue; retrying offers no guarantee |
| Invalid DPoP/mTLS holder proof | **No** | Sender binding failure |
| Token `exp` passed | **No** | Deny authorization |
| Revoked/authoritative deny | **No** | Token has been blocked |

### 4.2. Beware of `WebClientRequestException`

A client may wrap many different causes into one wrapper exception:

```text
WebClientRequestException
  -> ConnectException
  -> SocketTimeoutException
  -> SSLHandshakeException
  -> UnknownHostException
  -> ...
```

**Never write** `retryWhen(...filter(WebClientRequestException.class::isInstance))` without inspecting the cause, because a **TLS certificate mismatch** would be treated as a "network error" and retried pointlessly.

Use an **error classifier** checking:

- HTTP response status, if present.
- Whether the root cause is allowlisted as transient.
- Whether the deadline of the **inbound API request itself** has expired—if so, **do not keep retrying**.
- Trust failures have their own category and are never retried.
- AS caller auth/config failures have their own category and are never retried.

### 4.3. Do not infer token revoked from an AS 401

```mermaid
flowchart TD
    A["AS response hoặc transport result"] --> B{"Nhận HTTP 200 + JSON?"}
    B -->|Có| C{"active đúng kiểu boolean true?"}
    C -->|Có| D["Kiểm tra aud/scope/exp và domain policy"]
    C -->|Không| X["DENY token; KHÔNG retry"]
    B -->|Không| E{"HTTP 400/401/403 hoặc trust error?"}
    E -->|Có| F["KHÔNG retry; báo lỗi cấu hình/quyền"]
    E -->|Không| G{"Transient 429/5xx/timeout phù hợp?"}
    G -->|Không| H["KHÔNG retry; fail closed"]
    G -->|Có| I{"Còn deadline, quota và retry budget?"}
    I -->|Không| J["Fail closed / dependency error"]
    I -->|Có| K["Backoff + jitter / Retry-After"]
    K --> L["Tạo lại POST tới AS đáng tin"]
    L --> A
```

Ensure the retry loop is **finite**, bounded by both **attempt count** and **time**.

## 5. Retries Are Only One Component of Resilience

A resilient mechanism usually coordinates:

| Component | Goal | Avoid |
| --- | --- | --- |
| Timeout | Bound AS wait duration | Threads/connections hanging forever |
| Conditional retry | Ride out brief glitches | Retrying 401/`active:false` |
| Exponential backoff | Reduce re-call frequency to AS | Request storms |
| Jitter | Prevent replicas from retrying in lockstep | Thundering herd |
| Total deadline | Stay within the API request's budget | Multi-second latency tails |
| Retry budget | Cap extra generated traffic | Amplification during AS outage |
| Bulkhead | Isolate AS dependency from shared resources | Exhausting event loops/worker pools |
| Rate limit | Curb token spraying | Arbitrary callers driving high QPS |
| Circuit breaker | Stop calling during prolonged failures | Futile retries |
| Finite cache TTL | Reduce cache misses | Stale active state after revocation |
| Deny overlay/invalidation | Meet revoke-to-deny SLO | Revoked tokens still getting ALLOWed |
| Metrics/runbook | Separate invalid tokens from outages | Misdiagnosis or logging secrets |

**No component may ever convert "unable to verify token" into "token has access"**.

## 6. Attempt Counts and Load Amplification Formulas

Suppose the Spring RS configures **2 retries**. In many retry APIs, that means:

```text
Initial attempt: 1
Retry attempts: 2
Maximum total attempts: 3
```

Do not confuse `maxAttempts=3` with `maxRetries=3` if a library uses different terminology.

### 6.1. When the AS fails completely

With 1,000 cache misses per second, **3 attempts per miss** can generate:

```text
1,000 inbound introspection needs / sec
  × 3 total attempts
  = up to 3,000 outbound AS calls / sec
```

This is a simple upper bound assuming no circuit breaker, cancellation, retry budget, or wait delays; **not real performance telemetry**. During an outage, extra retries can slow AS recovery.

### 6.2. When attempts fail independently

Suppose each attempt succeeds with 20% probability; a retry policy with at most 3 attempts yields an expected attempt count of:

\[
E[N] = 1 + (1-0.2) + (1-0.2)^2 = 2.44.
\]

At 1,000 requests/second needing the AS, that averages roughly 2,440 attempts/second in this simple model. **The independence model does not hold strictly in real outages**: attempts often fail correlatedly due to the same AS/region/network.

### 6.3. Multi-layer retries multiply load

```text
RS HTTP client:    3 attempts
Gateway to AS:     2 attempts per RS attempt

Potential calls at AS edge:
    3 × 2 = 6
```

Control **end-to-end total attempts**, not just individual library configs. Ideally establish a clear **retry owner**; avoid having the service mesh automatically retry every POST while WebClient also retries.

## 7. Exponential Backoff and Jitter

An illustrative policy:

```text
retryNumber = 1, 2, ...

baseDelay = 100 ms
maxBackoff = 400 ms

nominalDelay = min(
    maxBackoff,
    baseDelay × 2^(retryNumber - 1)
)

actualDelay = jitter(nominalDelay)
```

Example with **full jitter**:

```text
retry 1 nominal 100 ms -> random from 0 to 100 ms
retry 2 nominal 200 ms -> random from 0 to 200 ms
```

This is **one jitter strategy**, not a claim that Reactor `Retry.backoff(...).jitter(0.5)` implements this exact full-jitter distribution. Each library has different semantics; check docs/version.

### 7.1. Why is jitter needed?

If 100 RS replicas all encounter an AS `503` at the exact same moment and retry together after 100 ms:

```mermaid
flowchart LR
    A["AS 503 at T0"] --> B["100 replicas schedule retry +100ms"]
    B --> C["Burst 100 POST /introspect at T0+100ms"]
    C --> D["AS vẫn quá tải"]
```

With jittered retries, attempts spread over time, reducing **synchronized spikes**. Jitter **does not eliminate total load**, so a **retry budget** is still required.

### 7.2. Backoff must not exceed the deadline

If a request only has 60 ms of budget left while the next backoff requires 200 ms, **do not retry**. Never sleep until the deadline expires just to record "we tried" before failing.

## 8. Total Deadline: The Most Important Limit

There are several distinct timeouts:

- **Connect timeout:** establishing the TCP/TLS/proxy connection.
- **Response/read timeout:** waiting for data from the AS.
- **Pool acquisition timeout:** waiting for an idle connection.
- **Per-attempt timeout:** a single introspection attempt.
- **Retry backoff delay:** waiting between attempts.
- **Overall deadline:** total auth validation from request receipt.

### 8.1. Budget formula

Illustrative example:

```text
API total request deadline:        1,500 ms
Non-auth business reserve:           600 ms
Introspection total budget:          700 ms
Other margin:                        200 ms
```

A retry policy must satisfy:

\[
\sum_{i=1}^{n} t_{\text{attempt},i}
+
\sum_{i=1}^{n-1} t_{\text{backoff},i}
\leq
D_{\text{introspection}}
\]

where `D_introspection` is the total budget allocated to introspection. If the request was canceled by the client or the gateway deadline expired, stop retrying.

### 8.2. Time upper bound

Suppose:

```text
Attempt 1 timeout 200 ms
Backoff 100 ms
Attempt 2 timeout 200 ms
Backoff 200 ms
Attempt 3 timeout 200 ms

Potential elapsed: 900 ms
```

If `D_introspection=700 ms`, the final attempt cannot be granted the full 200 ms. You must **truncate to the remaining deadline** or skip starting the retry. In a reactive pipeline, place `timeout(totalBudget)` **outside the entire retry chain**, while also configuring transport/per-attempt timeouts on the HTTP client.

### 8.3. Retrying after client disconnect?

With Reactor/WebFlux, upstream subscriber cancellation can propagate down to the network publisher. Do not detach the introspection call via a manual `subscribe()` and keep retrying after the client request has canceled, unless there is a justified, budgeted separate audit workflow. In particular, never hold raw bearer tokens in a background queue just to "retry authentication later".

## 9. Spring Security: Which Layer Should Host Retries?

In WebFlux, Spring Security uses **`ReactiveOpaqueTokenIntrospector`**; in servlet/MVC it uses **`OpaqueTokenIntrospector`**.

```text
Client / BFF
    -> Spring Security Bearer authentication
       -> Opaque token introspector
          -> HTTP client POST /introspect
             -> AS
```

There are two approaches:

1. **Wrapper/decorator** around a trusted introspector: retries **only exceptions classified as transient**, without altering token validation.
2. **Custom HTTP adapter**: classifies HTTP statuses/network errors close to `WebClient`/`RestClient`, then handles retries and JSON/claims validation.

**Prefer the built-in introspector** when the AS follows standard RFC 7662 and the framework meets requirements. When adding custom retries, verify whether the built-in or transport layer already has timeouts/retries to avoid double retries.

### 9.1. Do not place retries inside `BearerTokenResolver`

The resolver only extracts the Bearer token from the HTTP header. It **does not own the AS call**.

Wrong:

```text
BearerTokenResolver.resolve(request):
    call AS with token
    retry until success
    return token

OpaqueTokenIntrospector.introspect(token):
    call AS again
```

That would call the AS twice per request, scatter error/cache management, and fail to curb amplification. Keep retries at the **introspection dependency boundary**.

### 9.2. Do not retry the user's business action

If a POST `/api/orders` requires token validation, the RS may retry **only the introspection POST** on transient errors. **Never re-execute order creation**. A non-idempotent write operation needs its own idempotency key/transaction handling; never confuse it with retrying token verification.

## 10. WebFlux: Conditional Reactor `Retry.backoff`

Example of a **decorator** around `ReactiveOpaqueTokenIntrospector`. A crucial precondition: **the delegate must clearly distinguish retryable AS transport failures from token-invalid/trust/auth failures**.

### 10.1. Dedicated error type

```java
package example.security;

/**
 * Chỉ tạo khi transport/classifier xác định lỗi AS là tạm thời:
 * ví dụ HTTP 429/502/503/504, connect/response timeout được cho phép.
 * Không dùng cho active:false, AS caller 401/403 hoặc lỗi TLS trust.
 */
public final class RetryableIntrospectionException
        extends RuntimeException {

    public RetryableIntrospectionException(String safeMessage) {
        super(safeMessage);
    }

    public RetryableIntrospectionException(
            String safeMessage, Throwable cause
    ) {
        super(safeMessage, cause);
    }
}
```

**Never mark every `RuntimeException` as retryable.** AS caller auth failures, malformed JSON, and scope/audience denials must use separate exception types.

### 10.2. Decorator with deadline and backoff

```java
package example.security;

import java.time.Duration;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.ReactiveOpaqueTokenIntrospector;

import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

public final class RetryingReactiveOpaqueTokenIntrospector
        implements ReactiveOpaqueTokenIntrospector {

    private final ReactiveOpaqueTokenIntrospector delegate;
    private final Duration totalBudget;

    public RetryingReactiveOpaqueTokenIntrospector(
            ReactiveOpaqueTokenIntrospector delegate,
            Duration totalBudget
    ) {
        this.delegate = delegate;
        this.totalBudget = totalBudget;
    }

    @Override
    public Mono<OAuth2AuthenticatedPrincipal> introspect(String token) {
        // Mono.defer ensures delegate is re-invoked for each retry
        // if delegate.introspect() has non-deferred side effects.
        return Mono.defer(() -> delegate.introspect(token))
            .retryWhen(
                Retry.backoff(2, Duration.ofMillis(80))
                    .maxBackoff(Duration.ofMillis(250))
                    .jitter(0.5)
                    .filter(RetryableIntrospectionException.class::isInstance)
                    .onRetryExhaustedThrow((spec, signal) ->
                        signal.failure()
                    )
            )
            // Encompasses attempts and backoff delays.
            .timeout(totalBudget);
    }
}
```

Reading it accurately:

- `Retry.backoff(2, ...)` means **at most 2 retry attempts**, not 2 total attempts.
- `.filter(...)` guarantees **only** `RetryableIntrospectionException` is retried.
- `.maxBackoff(...)` and `.jitter(...)` reduce synchronized retries.
- `.timeout(totalBudget)` sits **after `retryWhen`** to cap total attempts plus backoffs.
- `Mono.defer(...)` ensures each subscription/retry re-invokes the delegate as needed; the delegate should also return a **cold publisher**.
- `onRetryExhaustedThrow(...)` preserves the original failure so error handling can classify the dependency fault instead of emitting an opaque wrapper exception.
- This snippet **lacks a global retry budget/bulkhead**, so **do not treat this decorator alone as complete production resilience**.
- `totalBudget` must be a positive configured value validated at startup; never read from caller-supplied HTTP request headers.
- Never log `token` in `doOnError` or retry signal hooks.

### 10.3. Why not use `retry(3)`?

```java
// PHẢN VÍ DỤ:
return delegate.introspect(token).retry(3);
```

`retry(3)` can retry **every error signal** if unfiltered: inactive tokens, AS caller 401s, wrong audiences, JSON schema errors, or TLS trust errors. Moreover, it has no default backoff/jitter; during an outage, attempts slam into the AS.

### 10.4. Why is `onErrorResume(...allow...)` dangerous?

```java
// PHẢN VÍ DỤ NGUY HIỂM:
return delegate.introspect(token)
    .onErrorResume(ex ->
        Mono.just(principalWithAdminAuthorities())
    );
```

The AS not replying **is not proof that the token is active**. Only use a **valid cached metadata entry compliant with security policy**; otherwise propagate the error and fail closed.

### 10.5. Retries need a total deadline from request context

The decorator example uses a static `totalBudget`. In real systems, the inbound request/gateway may have less time left. Use **effective deadline = min(configurationBudget, verifiedRemainingRequestBudget)**; never blindly trust client-supplied `X-Deadline`. Cancellation, overall timeouts, and downstream calls must be wired accurately.

## 11. Classifying HTTP Errors in WebClient Before Retrying

If writing a custom WebClient adapter, **assign semantic error types** right where HTTP statuses are observed.

### 11.1. Example status classifier

```java
import org.springframework.http.HttpStatusCode;
import org.springframework.web.reactive.function.client.ClientResponse;
import reactor.core.publisher.Mono;

// Pseudocode gần API Spring WebClient:
// Các lớp exception cần được định nghĩa bởi ứng dụng.
Mono<? extends Throwable> classifyAsStatus(
        ClientResponse response
) {
    int status = response.statusCode().value();

    if (status == 429 || status == 502
            || status == 503 || status == 504) {
        return Mono.just(
            new RetryableIntrospectionException(
                "AS temporary HTTP failure: " + status
            )
        );
    }

    if (status == 400 || status == 401 || status == 403) {
        return Mono.just(
            new NonRetryableIntrospectionException(
                "AS request/client authentication failure: " + status
            )
        );
    }

    return Mono.just(
        new NonRetryableIntrospectionException(
            "AS returned unexpected HTTP status: " + status
        )
    );
}
```

Here `NonRetryableIntrospectionException` is an **application-defined type**, not built into Spring. The example illustrates where status classification happens—it is **not yet** a standalone runnable class, does not handle HTTP 408/500 per contract, and does not inspect body/status header `Retry-After`.

### 11.2. Wiring into `retrieve()`

```java
// Đặt tại nơi đã cấu hình trusted WebClient, Basic caller auth
// và body form-urlencoded đúng RFC 7662.
return webClient.post()
    .uri(trustedIntrospectionUri)
    .headers(h -> h.setBasicAuth(callerId, callerSecret))
    .contentType(MediaType.APPLICATION_FORM_URLENCODED)
    .accept(MediaType.APPLICATION_JSON)
    .body(BodyInserters.fromFormData("token", rawToken))
    .retrieve()
    .onStatus(
        HttpStatusCode::isError,
        this::classifyAsStatus
    )
    .bodyToMono(
        new ParameterizedTypeReference<Map<String, Object>>() {}
    );
```

**This is only an HTTP adapter outline**. After receiving JSON, you must verify boolean `active`, audience, `exp`, scope, sender binding, and policy. `setBasicAuth` must be checked against the AS contract's client password encoding if IDs/secrets contain special characters; production should use a helper/client auth implementation compliant with OAuth `client_secret_basic`.

### 11.3. Do not overlook HTTP 500

In some AS implementations, `500` is a transient error worth retrying. The classifier above intentionally allowlists only `429/502/503/504`: if your contract allows retrying `500`, add it to the retry policy and test it. **Do not automatically assume every HTTP 5xx is always safe to retry**, since systems may return 501/505 for incompatibilities or misconfigurations.

### 11.4. Network exception classifier

Use a clear decision table:

```text
Connect refused / connect timeout:
    retryable? -> yes if bounded and dependency policy allows

Read timeout / connection reset:
    retryable? -> yes if bounded and downstream is safe to repeat

SSLHandshakeException due to cert/trust:
    retryable? -> NO

Unverified hostname / wrong endpoint:
    retryable? -> NO

UnknownHostException:
    retryable? -> only if known transient DNS policy,
                  otherwise NO

Caller credential failure:
    retryable? -> NO
```

Implementations must inspect the **cause chain** of the HTTP client/connector in use; never catch every `IOException` and mark it transient. A TLS trust error must never turn into "try another host" or disabling certificate verification.

### 11.5. HTTP 200 Is Not Automatically a Valid Result

```json
{
  "active": false
}
```

This is an inactive token—do not retry. If `active` is missing, wrong-typed, or the response fails to parse, **do not create a principal**. Treat malformed responses as protocol errors by default, never retrying hoping to get lucky parsing a privilege-granting response.

## 12. `Retry-After`: Respecting Load-Shedding Signals from the AS

When the AS returns `429 Too Many Requests` or `503 Service Unavailable`, it may include a header:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 2
```

Or an HTTP-date:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: Wed, 21 Oct 2037 07:28:00 GMT
```

**`Retry-After` may be a non-negative integer number of seconds or an HTTP-date** per HTTP semantics. Parse strictly, guard against overflow, and accept the header only from a **trusted AS endpoint**.

### 12.1. Do not wait when the deadline would expire

Suppose:

```text
Remaining introspection budget = 400 ms
AS Retry-After = 2 seconds

Decision:
  do not retry within this request
  fail closed / dependency unavailable
```

`Retry-After` **grants no authority to bypass verification**. It only tells you how long to wait before **calling again**, if the request is still viable and policy allows.

### 12.2. Do not obey unbounded headers from faulty environments

A system might emit:

```text
Retry-After: 999999999999999
```

You must cap it with `maxBackoff`, total deadline, and policy, never holding an authentication `Mono` open indefinitely.

### 12.3. Combining with jitter per contract

If the AS asks *not to retry before 2 seconds*, do not apply jitter that causes the next attempt to fire **earlier than 2 seconds**. Add **non-negative jitter after the earliest allowed moment** within the deadline. If the deadline cannot accommodate it, do not retry.

### 12.4. Shared rate limits and `Retry-After`

The AS may rate-limit by the RS's `client_id`. A `Retry-After` directed at the caller can affect many concurrent requests. Consider a **per-caller shared cooldown** rather than letting each individual request keep retrying and triggering continuous `429`s.

## 13. Retry Budgets and Token Buckets

A system with thousands of concurrent requests cannot allow every single request to burn 2 retries during an AS outage.

### 13.1. Per-request and global budgets

**Per-request cap**:

```text
maxRetries = 2
totalIntrospectionTime <= 700 ms
```

**Global retry budget**:

```text
Allow retries only while retry tokens available.
Retry token budget refills at controlled rate.
Per-issuer / per-caller retry quota separate.
```

One way to set the budget is capping retry traffic at a **small fraction of initial-attempt traffic**, or using a token bucket. Ratios and limits must come from AS capacity/SLOs; there is no universal ratio fitting all services.

### 13.2. Token bucket pseudocode

```text
function canRetry(context):
    if context.error is not transient:
        return false

    if context.deadlineRemaining < minimumUsefulRetryTime:
        return false

    if context.retryCount >= configuredMaxRetries:
        return false

    if circuitBreaker.isOpen(context.issuer):
        return false

    if !retryTokenBucket.tryAcquire(context.issuer, context.caller):
        return false

    return true
```

Crucial point: **when the retry budget is exhausted, stop retrying**; never convert it to ALLOW.

### 13.3. Bounded per-issuer concurrency

A struggling AS recovers better when the RS bounds:

- In-flight introspections.
- Pending queue size.
- Requests/s.
- Retries/s.
- Per-client/issuer fairness.
- Connection pool size.

When limits are hit, **fail fast** or serve from an unexpired valid cache if applicable—never queue indefinitely and trigger cascading API timeouts.

## 14. Circuit Breaker: Not Permission to Bypass the AS

A **Circuit breaker** tracks dependency failures:

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Failure threshold exceeded
    OPEN --> HALF_OPEN: Cooldown elapsed
    HALF_OPEN --> CLOSED: Probe calls succeed
    HALF_OPEN --> OPEN: Probe calls fail
```

- **CLOSED**: allows requests to the AS, with brief retries per policy.
- **OPEN**: rejects most calls to the AS to shed load; never ALLOWs unverified tokens.
- **HALF_OPEN**: allows very few probe calls to the AS to test recovery.

### 14.1. Count only dependency failures

An AS returning `active:false` is a **valid reply**, not a dependency failure. If the circuit breaker counts invalid tokens as failures, an attacker can send many bogus tokens to **trip the circuit**, causing a DoS for legitimate users.

Count:

```text
Dependency failure:
  AS 5xx/timeout/connection error selected by policy

Not dependency failure:
  active:false, invalid token, wrong audience, insufficient scope
```

### 14.2. HALF_OPEN must prevent thundering herds

Limit the number of concurrent probe calls; never let all RS replicas enter HALF_OPEN together and fire thousands of POSTs the instant the AS starts recovering.

### 14.3. Circuit breakers and caching

When the circuit is OPEN:

- Cached metadata still valid under TTL/revocation policy may be used when the security contract permits.
- Tokens without valid cache entries **must not be ALLOWED**.
- Expired caches or authoritative denials must be honored.
- Never take the latest `active:true` state and allow it indefinitely.

## 15. Introspection Caching Can Reduce the Need for Retries

An RS may cache token metadata to reduce AS QPS. This also lowers the number of cache misses needing retries, but carries the **risk of stale allows after revocation**.

### 15.1. Cache key structure

```text
tokenFingerprint = HMAC(secretCacheKey, rawOpaqueToken)

cacheKey = (
    trustedIssuer,
    resourceOrIntrospectionCallerContext,
    tokenFingerprint
)
```

Never use token prefixes, `sub`, or plain access tokens as metric labels. One subject can hold multiple tokens with different scopes/expirations.

### 15.2. TTL bounded by `exp`

```text
remaining = max(0, expUnixSeconds - nowUnixSeconds - skewMargin)

positiveCacheTtl = min(
    configuredMaxPositiveTtl,
    remaining
)
```

`exp` per profile is in Unix epoch seconds; do not confuse with milliseconds. `exp` is optional in RFC 7662; when absent, use a finite TTL per AS–RS contract or do not cache.

### 15.3. Retries and caching have two distinct time bounds

```text
Request deadline:
   giới hạn bao lâu được chờ các attempts

Positive cache TTL:
   giới hạn bao lâu được coi một introspection result còn đủ mới
```

Never use request retry timeout as TTL or vice versa. **A stale cached result does not become valid just because an AS retry failed**.

### 15.4. Caching negative results

You may cache `active:false` for a very short TTL when the AS contract permits, to mitigate token spraying. However, consider lifecycle, potential state changes, quotas, and memory cardinality.

**Never negative-cache AS 401/503 errors as inactive tokens**, because caller credential rotation or outages affect all tokens and say nothing about token revocation.

## 16. Retries and Revocation: State Can Change Between Calls

Suppose token T is initially active:

```mermaid
sequenceDiagram
    autonumber
    participant RS as Resource Server
    participant AS as Authorization Server
    participant SOC as Revocation Controller

    RS->>AS: Introspect T attempt 1
    AS--xRS: Network timeout
    SOC->>AS: Revoke T
    AS->>AS: Commit T inactive
    RS->>RS: Backoff + retry budget check
    RS->>AS: Introspect T attempt 2
    AS-->>RS: HTTP 200 {"active":false}
    RS-->>RS: DENY; no more retries
```

**A retry is a fresh query**, and the AS may reflect updated state. Never use a "probably active" assumption from a prior attempt because that attempt **received no trustworthy response**.

### 16.1. Delayed active response arriving after a denial

```text
T0: attempt 1 reads T active=true at AS, response delayed.
T1: AS revokes T.
T2: RS receives trusted deny event version=42.
T3: old active=true response arrives.

Expected: authoritative deny still wins.
```

If caching/invalidation events exist, ensure **a newer deny marker beats an older cached allow**, even when retries cause responses to arrive out of order.

### 16.2. Retry the same token or request a new token?

The **Resource Server** is responsible for verifying the presented token. It does not execute a `refresh_token` grant on the client's behalf when the AS returns `active:false`. The Client/BFF may have its own token refresh mechanism, which is **a separate flow**, not Retrying Introspection.

### 16.3. Token rotation is not retry

When access token T1 rotates into T2 (or the client refreshes to obtain T2), the RS must verify **the token actually presented in the request**. Never swap T1 for T2 from an unsubstantiated cache/context.

### 16.4. AS revocation endpoint differs from introspection

**RFC 7009** provides revocation, yet HTTP 200 from `/revoke` does not guarantee every RS cache has cleared. Retrying introspection can fetch fresh state, yet **does not replace an invalidation architecture** when near-real-time revoke-to-deny is required.

## 17. Single-Flight: Coalescing Concurrent Introspections of the Same Token

If 100 concurrent requests use token T and hit a cache miss, 100 calls to the AS may be unnecessary.

**Single-flight** coalesces **concurrent** verification work for the **same token and same trust context**, letting waiters share **one result**.

```mermaid
flowchart TD
    R1["Request 1: token T"] --> K["Same issuer/resource + token fingerprint"]
    R2["Request 2: token T"] --> K
    R3["Request 3: token T"] --> K
    K --> SF{"In-flight lookup?"}
    SF -->|Có| W["Join existing Mono/promise"]
    SF -->|Không| A["Start one introspection with bounded retry"]
    A --> W
    W --> V["Distribute verified result or failure"]
```

### 17.1. Single-flight is not an infinite positive cache

- **Single-flight** only coalesces **in-flight** work.
- **Positive cache** holds metadata after the request completes, subject to TTL/revocation.
- **Retry** only repeats the outbound AS call on transient failures.

The three mechanisms should have clear ownership, avoiding caching an error `Mono` long-term.

### 17.2. Keys must match trust context

Do not coalesce:

- The same token string across AS-A and AS-B.
- The same token string with different caller/resource permissions.
- Tokens A and B sharing the same `sub`.
- A token already authoritatively denied with an older pending allow request.

### 17.3. Memory must be bounded

An attacker can send countless random tokens, preventing an in-flight map from ever shrinking if cleanup logic has bugs. Enforce a size cap, timeouts, evict-on-terminal-signal, and rate limits. Never write raw tokens into logs/cache diagnostics.

### 17.4. Cancellation semantics

If one waiter cancels its request, it should not by default cancel the network call for all remaining live waiters; however, if nobody is waiting anymore, it may cancel per policy. Reactor's `Mono.cache()` caches terminal signals, including errors; never apply it indiscriminately to a global in-flight map.

## 18. Retry Token Spraying: Adversaries Targeting the AS for DoS

An attacker may send:

```http
GET /api/orders HTTP/1.1
Authorization: Bearer random-token-0001
```

and change the token on every request. If each token triggers 3 AS attempts, the attacker can amplify load.

### 18.1. Protective layers before introspection

- Bound the `Authorization` header/token size at ingress.
- Accept Bearer tokens only from permitted sources.
- Reject malformed/duplicate credential transports.
- Rate-limit requests by caller/IP/route/threat model.
- Cap introspection concurrency.
- Circuit breakers driven by AS dependency signals.
- Retry budgets per issuer/caller.
- Never log raw tokens.
- Ultra-short negative caching if the AS profile permits.

**Never try to predict valid opaque tokens from prefixes like `opq_`** unless the AS contractually guarantees the format; valid tokens might lack a prefix.

### 18.2. Protecting Redis/caches from cardinality explosions

Use bounded caches, TTLs, token HMAC fingerprints, and memory accounting. A negative cache per random token can also be abused to exhaust memory. Do not turn caching into a new DoS surface.

### 18.3. Throttling must never make tokens more valid

When a rate limiter/circuit breaker rejects introspection, never do:

```text
return active = true "because AS too busy"
```

That is a security vulnerability. Stay fail closed.

## 19. MVC/Servlet: How Does Retry Differ from WebFlux?

In Spring MVC (servlet), `OpaqueTokenIntrospector` is synchronous:

```java
public interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
```

In WebFlux, `ReactiveOpaqueTokenIntrospector` returns a `Mono`.

### 19.1. Synchronous decorator

Pseudocode:

```text
function introspect(rawToken):
    deadline = nowMonotonic() + totalBudget
    attempts = 0

    while attempts < maxTotalAttempts:
        attempts += 1
        try:
            return trustedDelegate.introspect(rawToken)
        catch error:
            classification = classify(error)

            if classification != TRANSIENT:
                throw error

            if attempts >= maxTotalAttempts:
                throw dependencyUnavailable

            delay = computeBoundedBackoffJitter(attempts)

            if nowMonotonic() + delay + minimumAttemptBudget > deadline:
                throw dependencyUnavailable

            sleepOnBoundedWorkerThread(delay)

    throw dependencyUnavailable
```

This is **pseudocode**, not directly runnable Java. In servlet:

- Never sleep/retry on an unbounded thread pool.
- Bound the number of blocked workers/connections.
- Enforce total timeouts, per-call timeouts, and cancellation/interrupt handling per the library.
- Never retry generic parser/custom validator exceptions.
- Enforce a global retry budget and circuit breaker.
- If using Resilience4j/Spring Retry, choose APIs matching your **version** and write integration tests.

### 19.2. Never call `block()` in WebFlux

Wrong:

```java
// PHẢN VÍ DỤ nếu chạy trên reactive event-loop:
Mono<OAuth2AuthenticatedPrincipal> mono = callAs(token);
return mono.block();
```

Calling `block()` on an event loop forfeits non-blocking benefits and can cause a blocked event loop and cascading timeouts. In MVC, blocking code follows a different model yet still requires bounded latency and threads.

### 19.3. Synchronous retries can increase thread occupancy

Each attempt waiting on the AS plus backoff can tie up a servlet worker. During an AS outage, hundreds of workers can wait on retries simultaneously, leaving the system with no threads to return health/error responses. Use concurrency limits, circuit breakers, and bounded retries.

## 20. Sample Spring Boot Configuration

### 20.1. Opaque token auto-configuration

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example/oauth2/introspect
          client-id: orders-resource-server
          client-secret: ${ORDERS_INTROSPECTION_CLIENT_SECRET}
```

These properties configure the introspection endpoint and caller auth in Spring Boot support. **They do not automatically guarantee a proper retry policy** across every Spring Security/HTTP client version.

### 20.2. Application-specific retry policy

```yaml
app:
  security:
    introspection:
      retry:
        enabled: true
        max-retries: 2
        min-backoff: 80ms
        max-backoff: 250ms
        jitter: 0.5
        total-budget: 700ms
      outbound:
        connect-timeout: 200ms
        response-timeout: 350ms
      limits:
        max-concurrent-calls: 100
        retry-budget-per-second: 20
```

**This is an illustrative custom schema**, not standard Spring Boot/Resilience4j properties. To take effect, you must create `@ConfigurationProperties`, validate values, and **wire them properly into the HTTP client/introspector**. These numbers are **illustrative**, not universal recommended defaults.

### 20.3. Never accept caller-driven dynamic retry policies

Wrong:

```http
GET /api/orders HTTP/1.1
X-Retry-Count: 100
X-Retry-AS: https://untrusted.example
```

Never take `maxRetries`, the AS endpoint, or Basic credentials from client headers. Configure them only server-side from trusted config or an authenticated control plane.

## 21. Wiring the Decorator into Spring Security WebFlux

Example:

```java
package example.orders.security;

import java.time.Duration;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.oauth2.server.resource.introspection.ReactiveOpaqueTokenIntrospector;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
public class ReactiveApiSecurity {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(
            ServerHttpSecurity http,
            ReactiveOpaqueTokenIntrospector retryingIntrospector
    ) {
        return http
            .authorizeExchange(ex -> ex
                .pathMatchers("/actuator/health").permitAll()
                .pathMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .anyExchange().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(opaque ->
                    opaque.introspector(retryingIntrospector)
                )
            )
            .build();
    }

    // Construct the trusted delegate separately with:
    // trusted AS URI, caller authentication, WebClient transport
    // timeouts and safe error classification.
}
```

A properly constructed `ReactiveOpaqueTokenIntrospector` bean is needed, but **do not create a recursive bean**:

```java
// PHẢN VÍ DỤ: bean có thể tự phụ thuộc chính nó.
@Bean
ReactiveOpaqueTokenIntrospector introspector(
        ReactiveOpaqueTokenIntrospector introspector) {
    return new RetryingReactiveOpaqueTokenIntrospector(
        introspector,
        Duration.ofMillis(700)
    );
}
```

Instead, construct the delegate explicitly via a factory, distinct bean names/qualifiers, and a separate wrapper, or configure via the API of your actual Spring Security version. Ensure **one retry owner** and do not forget AS Basic/mTLS/`private_key_jwt` caller auth when replacing auto-configuration.

### 21.1. Scope is not decided by retries

If the AS returns:

```json
{
  "active": true,
  "scope": "orders.read",
  "aud": "https://api.orders.example",
  "exp": 1893456000
}
```

Spring can map the scope to `SCOPE_orders.read`. A retry decorator must never invent `SCOPE_orders.write` or `ROLE_ADMIN` to increase success rates. **Use only verified metadata.**

### 21.2. Add audience validation

Having only:

```java
.hasAuthority("SCOPE_orders.read")
```

is **not enough** if the token carries `aud=https://api.billing.example`. A custom introspector/validator must check the expected audience and object permissions. Retries do not remove or alter this requirement.

## 22. DPoP and mTLS: Retries Do Not Skip Sender Constraints

An opaque token may be a **sender-constrained token** via DPoP or mTLS.

### 22.1. DPoP

AS introspection may return:

```json
{
  "active": true,
  "scope": "orders.read",
  "cnf": {
    "jkt": "BASE64URL_JWK_THUMBPRINT"
  }
}
```

The Resource Server must verify the DPoP proof of the **client→RS request**: signature, public JWK thumbprint, `htm`/`htu`, `ath`, `iat`/`jti`, nonce when required, and the replay store.

**Retrying RS→AS POST introspection does not verify the DPoP proof on the client's behalf**. If the token requires a proof and the request lacks one, reject it even if the AS responds active.

### 22.2. mTLS certificate-bound access token

The AS may return:

```json
{
  "active": true,
  "cnf": {
    "x5t#S256": "BASE64URL_CERT_THUMBPRINT"
  }
}
```

The RS must verify the authenticated **client→RS** certificate, never using the **RS→AS** certificate as proof of possession. If TLS terminates at a gateway, the verified certificate context must cross a protected trust boundary.

### 22.3. Retries do not fix invalid token bindings

A bad DPoP proof signature, mismatched mTLS cert thumbprint, expired nonce, or `jti` replay is an **authorization/authentication failure**, not a transient AS error. Never retry introspection trying to turn a bound token into a Bearer token.

## 23. Fail Closed and Client-Facing HTTP Statuses

When all attempts fail, API responses can be handled as follows:

- **Invalid/inactive token**: usually `401 Unauthorized` with Bearer error `invalid_token`.
- **Active token lacking scope**: usually `403 Forbidden`, optionally `insufficient_scope`.
- **AS unavailable/timeouts**: **must not ALLOW**; may return `503 Service Unavailable` via an appropriate handler to express a dependency failure.
- **Wrong AS caller secret/403 permission**: an operational integration issue; **do not** default to treating every user token as revoked.
- **Malformed request**: handle per `invalid_request`/400 or matching policy.

### 23.1. RS 401 and AS 401 are not the same

```text
Client -> RS:
  Bearer token T

RS -> AS:
  Basic RS credential

AS -> RS:
  HTTP 401 because RS Basic credential invalid

RS -> Client:
  authentication not established;
  response depends on tested exception mapping
```

**Never retry an AS 401** simply because the end caller receives HTTP 401. Classify the **source** of the 401.

### 23.2. Errors must not leak into `WWW-Authenticate`

Never put into public responses:

```text
AS client_secret value
raw opaque access token
Authorization: Basic ...
stack trace with token form body
full introspection response containing PII
```

You may return an approved internal error code and `traceId`, without disclosing secrets.

### 23.3. Do not map every error to `invalid_token`

If an AS outage is presented as every user token expiring, clients may re-login en masse and hammer the OAuth/token endpoint, creating a worse feedback loop. Separate observability and statuses where architecture permits, though the **security invariant** remains denying access.

## 24. Observability: Measuring Retries Without Logging Tokens

Useful metrics:

| Metric | Meaning | Notes |
| --- | --- | --- |
| `introspection_requests_total` | Auth checks needing introspection | Separate cache hits/misses |
| `introspection_attempts_total` | Total outbound attempts | Includes retries |
| `introspection_retries_total` | Triggered retries | Labels: AS alias, reason category |
| `introspection_retry_exhausted_total` | Exhausted retries/deadlines | Alert per SLO |
| `introspection_duration_seconds` | End-to-end auth dependency latency | Histogram/P95/P99 |
| `introspection_as_http_status_total` | AS 2xx/4xx/5xx by class | Never log raw responses |
| `introspection_active_false_total` | Inactive token state | Do not count as AS outage |
| `introspection_caller_auth_failures_total` | AS caller 401/403 | Alert on rotation/registration |
| `introspection_circuit_open_total` | Circuit breaker open | Distinguish AS degradation |
| `introspection_cache_hit_ratio` | Cache effectiveness | Tied to revocation SLO |
| `revocation_to_deny_latency` | Time until RS stops accepting revoked tokens | Security metric |

### 24.1. Labels must not contain tokens

Never use:

```text
token=<raw bearer token>
authorization=<Authorization header>
sub=<user email>
secret=<AS caller credential>
```

as metric labels or log fields. These cause leaks and high-cardinality issues. Use **issuer alias**, **resource alias**, **safe error category**, **retry attempt number**, and **trace ID** per policy.

### 24.2. Safe retry log

```json
{
  "operation": "oauth.introspection",
  "issuerAlias": "as-primary",
  "resource": "orders",
  "attempt": 2,
  "maxAttempts": 3,
  "failureCategory": "AS_TEMPORARY_UNAVAILABLE",
  "retryDecision": "BACKOFF",
  "delayMs": 119,
  "remainingBudgetMs": 380,
  "token": "REDACTED",
  "callerSecret": "REDACTED"
}
```

Numbers are illustrative. If token reference correlation is needed, use an **HMAC fingerprint** in protected logs, never a raw token or weak unsalted hash as a public identifier.

### 24.3. Distinguish client retries from server retries

An OAuth client may retry a **GET API** request upon seeing 503. The RS may in turn retry introspection multiple times; monitoring must track both inbound client attempts and outbound AS attempts to avoid mistaking higher QPS for user growth.

### 24.4. Error logs must redact on failure paths too

Avoid HTTP wiretaps/traces recording:

- Inbound Bearer tokens.
- Outbound Basic caller secrets.
- Form `token=...`.
- AS JSON metadata containing PII.
- mTLS private keys/DPoP proofs.

When the AS fails and debug logging is enabled is the most common moment for leaks. Test redaction on **both success and failure paths**.

## 25. SLA/SLO: Reliability Is Not Just the 200 Rate

A team can measure:

- **Authentication dependency availability**: % of requests needing introspection that receive a response within budget.
- **Latency**: P95/P99 token validation duration.
- **Retry success**: % of transient errors recovered by retries.
- **Retry amplification ratio**: outbound attempts / introspection-needed requests.
- **Circuit open duration** and AS saturation.
- **Cache staleness risk** and revoke-to-deny SLO.
- **Fail-open incidents**: must be 0 per security policy.
- **Bad credential incidents**: count of AS caller 401s after rotation.

### 25.1. A successful retry can still miss the SLO

If the initial AS call takes 200 ms, backoff takes 300 ms, and the retry takes 400 ms, the total 900 ms can breach the API latency SLO even though the AS eventually returned active. Balance recovery probability against the latency budget rather than maximizing success counts blindly.

### 25.2. Retries can reduce availability when the AS is overloaded

During overload, extra requests increase queue time, increase timeouts, and trigger more retries that add further load. **Circuit breakers, load shedding, and retry budgets** often improve availability more than increasing retry counts.

### 25.3. Avoid trading revoke correctness for availability

An overly long cache TTL may look great in benchmarks while widening the window in which revoked tokens remain accepted. Optimization must account for the **security SLO**, not just API p99.

## 26. Testing: Unit, HTTP Contract, Resilience, and End-to-End

Separate the layers:

1. **Classifier unit tests:** which errors are retryable vs. not.
2. **Retry decorator tests:** attempt counts, backoff, overall deadline, cancellation.
3. **HTTP contract tests:** WebClient/RestClient sends proper POST/form/caller auth.
4. **Reactive integration:** SecurityWebFilterChain + mock AS.
5. **Load/chaos tests:** slow AS/429/5xx, retry budgets, circuit breakers, rate limits.
6. **Revocation tests:** active→revoked token, cache invalidation, out-of-order responses.

### 26.1. Test retry 503 then 200 active

```text
Given:
  attempt 1 -> AS HTTP 503
  attempt 2 -> AS HTTP 200 + active=true, correct aud/scope
When:
  RS introspects T
Then:
  exactly 2 AS requests
  non-zero backoff
  principal is based only on verified second response
  domain authorization still runs
```

### 26.2. Test `active:false` does not retry

```text
Given:
  attempt 1 -> AS HTTP 200 {"active":false}
When:
  RS introspects T
Then:
  exactly 1 AS request
  token is DENIED
  retry metrics do not count this as AS outage
```

### 26.3. Test AS 401 caller auth

```text
Given:
  AS rejects introspection client secret with HTTP 401
When:
  RS introspects T
Then:
  no retry with same secret
  no authenticated principal
  caller-auth error metric/alert
  no secret/token in logs
```

### 26.4. Test backoff and deadline with virtual time

Reactor offers `StepVerifier.withVirtualTime` for publishers/Retries using compatible schedulers:

```java
// Cấu trúc minh họa, cần test setup/virtual scheduler đúng.
StepVerifier.withVirtualTime(
        () -> retryingIntrospector.introspect("opq_SYNTHETIC_T")
    )
    .thenAwait(Duration.ofMillis(500))
    .expectError()
    .verify();
```

**Do not treat the snippet above alone as a complete test**: you must assert attempt counts, emitted error type, delay durations, and subscription behavior. With real WebClient networking, **virtual time does not replace TCP timeouts**; use a fake delegate or an appropriate mock server.

### 26.5. Fake delegate counting attempts

```java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger attempts = new AtomicInteger();

ReactiveOpaqueTokenIntrospector delegate = token ->
    Mono.defer(() -> {
        int n = attempts.incrementAndGet();

        if (n == 1) {
            return Mono.error(
                new RetryableIntrospectionException(
                    "Temporary AS outage"
                )
            );
        }

        return Mono.just(validTestPrincipal);
    });
```

`validTestPrincipal` is a test fixture built with the right scope/audience. Expect **2 calls**, not 3. Use assertions/StepVerifier in a complete test case.

### 26.6. Test cancellation

```text
Given:
  AS call is pending
  client cancels upstream request
When:
  Reactor subscription is cancelled
Then:
  no detached subscribe loop continues to retry
  outstanding resources are eventually released
```

### 26.7. Test load spike

Generate 1,000 concurrent synthetic tokens while the mock AS returns 503 for a brief period. Verify:

- Max concurrency does not exceed config.
- Retry token bucket sheds load per policy.
- Circuit breaker opens after dependency failure threshold.
- Outbound AS QPS does not amplify uncontrollably.
- Error responses never turn into ALLOW.
- Logs contain no raw credentials.

**Run load tests in authorized environments**, never using a third-party production AS as a load target.

## 27. Retry Introspection Test Matrix

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| 01 | AS returns 200 + `active:true` | No retry, continue aud/scope policy |
| 02 | AS returns 200 + `active:false` | No retry, token denied |
| 03 | AS returns 200 + `active:"true"` | No retry, reject malformed schema |
| 04 | AS returns 200 missing `active` | Fail closed, no default retry |
| 05 | AS returns missing `scope` | Route requiring scope denies, no retry |
| 06 | AS returns wrong audience | Deny, no retry |
| 07 | AS returns expired `exp` token | Deny, no retry |
| 08 | AS HTTP 400 malformed introspection form | No retry |
| 09 | AS HTTP 401 wrong caller secret | No retry, credential alert |
| 10 | AS HTTP 403 caller lacks introspect permission | No retry, policy alert |
| 11 | AS HTTP 404 wrong endpoint | No default retry |
| 12 | AS HTTP 408 transient | Conditional/budgeted retry |
| 13 | AS HTTP 429 with Retry-After | Respect floor, budget, and deadline |
| 14 | AS HTTP 429 Retry-After > deadline | Do not wait/retry; fail closed |
| 15 | AS HTTP 429 valid Retry-After HTTP-date | Parse date per HTTP contract |
| 16 | Retry-After with huge number | Cap/reject, never wait indefinitely |
| 17 | Retry-After negative/malformed | Safe policy preventing crashes/busy-loops |
| 18 | AS HTTP 500 transient per contract | Bounded retry if policy allows |
| 19 | AS HTTP 501 unsupported | No default retry |
| 20 | AS HTTP 502 | Bounded retry |
| 21 | AS HTTP 503 | Bounded retry |
| 22 | AS HTTP 504 | Bounded retry |
| 23 | AS TCP connection refused | Retry if classifier permits |
| 24 | AS connection reset | Retry if contract/transport permits |
| 25 | Connect timeout | Bounded retry and total deadline |
| 26 | Read timeout | Bounded retry and total deadline |
| 27 | TLS invalid certificate | No retry |
| 28 | TLS hostname mismatch | No retry and never disable TLS verification |
| 29 | AS mTLS caller certificate invalid | No retry with same cert |
| 30 | Misconfigured DNS hostname | No default retry |
| 31 | AS response malformed JSON | No principal created, no default retry |
| 32 | Oversized AS response body | Bound memory, deny access |
| 33 | `Retry.backoff(2)` | At most 3 attempts, not 2 |
| 34 | Retry decorator filters transient exception | Only exact transient errors retried |
| 35 | Delegate throws `BadOpaqueTokenException` | No retry |
| 36 | Delegate throws generic RuntimeException | Do not retry unclassified errors |
| 37 | `WebClientRequestException` from TLS trust | Never retry solely due to wrapper class |
| 38 | Unfiltered `retry(3)` | Regression test catches it |
| 39 | Mono.error AS 503 then 200 | Success uses verified response |
| 40 | Mono.error AS 503 three times | Retry exhausted, fail closed |
| 41 | Total timeout smaller than one backoff | Do not execute futile retry |
| 42 | Synchronized backoff+jitter across 100 replicas | Jitter spreads attempts |
| 43 | AS outage 1000 RPS + 2 retries | Global budget caps amplification |
| 44 | Gateway also retries full POST | Detects double retry |
| 45 | Circuit OPEN due to AS 5xx | Do not create allow principal |
| 46 | Circuit OPEN from abnormal `active:false` | Never count invalid tokens as dependency failures |
| 47 | Multiple replicas in HALF_OPEN | Bounded probe concurrency |
| 48 | Retry budget exhausted | Fail closed |
| 49 | Token spraying sends 10,000 random tokens | Rate limit/concurrency protects AS |
| 50 | Client drops connection before retry | Cancel/clean up network publisher |
| 51 | Requests A and B share token T | Single-flight when context matches |
| 52 | Token T on AS-A and AS-B | Do not share single-flight/cache |
| 53 | Same token T with different caller resource | No cross-context cache |
| 54 | In-flight map not cleared on error | Test detects memory leak |
| 55 | Mono cache stores 503 error forever | Test catches it |
| 56 | AS `active=true` cached past `exp` | Reject stale |
| 57 | AS revoked T while cache still active | Measure revoke-to-deny |
| 58 | Trusted deny event arrives before old active reply | Deny wins |
| 59 | AS returns `active:false` on second retry | Deny, no further retries |
| 60 | AS 401 after secret rotation A→B | Do not retry A, alert stale instance |
| 61 | Secret sent to untrusted redirect | HTTP client blocks it |
| 62 | Client sends `X-Introspection-URL` | Ignore, prevent SSRF |
| 63 | AS endpoint uses plaintext HTTP | Config review blocks in production |
| 64 | Form token contains `+`/`&` | Encode properly without altering token |
| 65 | Token leaked in HTTP query | Test blocks it |
| 66 | Basic Authorization leaked in wire log | Redaction test blocks it |
| 67 | Token leaked in error log on retry exhausted | Redaction test blocks it |
| 68 | Metrics use raw token label | Test blocks it |
| 69 | Client Bearer token compromised | Revoke token directly, not just rotate caller secret |
| 70 | RS caller secret compromised | Rotate caller secret independently, do not assume AT auto-revoked |
| 71 | DPoP token valid scope but missing proof | Deny, never retry introspection to rescue |
| 72 | DPoP `jti` replay | Deny, no retry |
| 73 | mTLS-bound token cert mismatch | Deny, no retry |
| 74 | Wrong tenant/object despite active token | Domain policy denies, no retry |
| 75 | Multi-audience token for wrong resource | Deny per `aud`, no retry |
| 76 | Client POST business operation during AS outage | Never retry business side effect |
| 77 | WebFlux code calls `block()` on event loop | Architecture/performance test catches it |
| 78 | WebFlux uses detached `subscribe()` for authentication | Test catches it |
| 79 | MVC sync retry sleep holds workers forever | Deadline/bulkhead test blocks it |
| 80 | Retry success improves but P99 breaches SLO | Tune using latency + availability together |
| 81 | AS rate-limits per caller identity | Shared cooldown/rate control |
| 82 | Circuit OPEN with unexpired cached metadata | Use only under approved policy |
| 83 | Circuit OPEN + expired cache | Do not ALLOW |
| 84 | AS outage + no cache | Fail closed / dependency error |
| 85 | Mock principal test passes while HTTP client retries wrong | HTTP contract test catches it |
| 86 | Reactor virtual time test vs real TCP network | Test setup does not assume network is virtualized |
| 87 | AS HTTP 503 + response without Retry-After | Default bounded backoff |
| 88 | AS HTTP 200 `active=true` after revoke marker | Newer deny marker still wins |
| 89 | Service mesh auto-retry + app backoff | Total outbound attempt cap verified |
| 90 | Caller retry policy read from HTTP request header | Ignore untrusted policy |

These tests must use **synthetic tokens/test credentials** and an authorized mock/staging AS. Never actively send floods of introspection calls against systems you lack permission to test.

## 28. Runbook: AS Unresponsive or Retries Causing Failures

### 28.1. All APIs slow down after enabling retries

Check in order:

1. How much did `introspection_attempts_total` rise compared to cache misses?
2. Is there **double retrying** from gateway/service mesh?
3. How are backoff + per-attempt timeout + total deadline configured?
4. What is the current AS P95/P99 latency?
5. Are retries firing on `active:false` or 401 due to a buggy classifier?
6. Are circuit breakers/bulkheads enabled?
7. Is WebFlux calling `block()` on the event loop?
8. Is token spraying causing many unique-token misses?

Remediation is usually **reducing attempts, tightening total budget, classifying errors accurately, and bounding concurrency**, not increasing retries indefinitely.

### 28.2. Some replicas return 401 after secret rotation

Old RS replicas may still hold client secret A while the AS disabled A. **AS HTTP 401 caller authentication is not an invalid user token**.

- Check AS caller-auth failures by replica/client ID.
- Inspect secret version references without printing secret values.
- Roll out/restart properly so instances receive B.
- Never retry A repeatedly.
- If A was compromised, never re-enable A just to patch a failing pod.

### 28.3. AS returns 429 continuously

- Identify rate limits by caller/resource/issuer.
- Honor `Retry-After`.
- Cut off retries exceeding the deadline.
- Reduce cache misses if security policy permits.
- Enable per-caller shared cooldowns, rate limits, and circuit breakers per design.
- Contact the AS owner regarding quota/capacity.
- Never "try" another resource's credential or an admin secret.

### 28.4. AS 503 yet the circuit does not OPEN

Check the error classifier/meters: did you accidentally count `active:false` as errors while missing HTTP 503? Is an exception being wrapped? Per-instance breaker vs. global AS saturation? To fail fast, tune breaker thresholds/probe policy from metrics, without turning OPEN into ALLOW.

### 28.5. Revoked token can still call APIs

Retries are unlikely to be the first culprit. Check:

- Is the AS token state actually inactive?
- Positive cache TTL and `exp`?
- Did trusted revocation events/deny overlays reach every region?
- Did a delayed active response overwrite a newer deny?
- Does the AS have multiple replicas/replication lag?
- Does the gateway have a bypassed route?
- Is another token in the same grant family still active?

Measure **revoke-to-deny** rather than looking only at AS revocation endpoint HTTP 200s.

### 28.6. Retry marked successful yet user still gets 403

The final retry may have received a valid `active:true`, while the token lacks scope, has the wrong audience, or the principal lacks permission on the object. That is a **correct authorization decision**. Do not retry again hoping to "change" permissions.

### 28.7. AS timeouts cause clients to re-login continuously

If an AS outage gets mapped to `invalid_token` for every request, frontends can enter a login/refresh loop. Separate dependency failures per tested API contract/mapping and emit proper metrics; never return plaintext upstream secrets. **Even when the UI shows "service temporarily unavailable", the RS remains fail closed.**

## 29. End-to-End Hands-On Lab

Context:

```text
Authorization Server:
  https://auth.example/oauth2/introspect

Resource Server:
  https://api.orders.example

Route:
  GET /api/orders/{id} -> SCOPE_orders.read

AS caller:
  orders-resource-server

Security:
  active=true
  aud includes https://api.orders.example
  scope includes orders.read
  token not expired or revoked
  order belongs to authorized principal/tenant
```

### Lab 1 — Baseline without retries

Build an HTTP mock AS accepting form `token` and returning `active:true`. Verify exactly one introspection attempt and that order permissions are enforced.

### Lab 2 — Transient AS 503

Mock AS returns `503` on attempt 1 and `200 active:true` on attempt 2. Apply bounded backoff + jitter. Verify exactly **2 outbound attempts**, request completion within deadline, and no raw tokens in logs.

### Lab 3 — AS 401 due to wrong secret

AS returns `401`. Verify retry count equals 0, no authenticated principal, and caller auth failure metric increments.

### Lab 4 — AS 200 `active:false`

Inactive tokens must be rejected immediately after **1 AS call**. If retry count rises, the classifier is buggy.

### Lab 5 — Rate limit

AS returns `429 Retry-After: 2`, while the request only has 300 ms remaining. The system **must not wait 2 seconds**; stop retrying and fail closed.

### Lab 6 — Overall timeout

Each AS attempt stalls 500 ms; total introspection budget is only 700 ms. Verify the retry chain is cut off by the total budget rather than dragging on for seconds.

### Lab 7 — Circuit breaker

AS repeatedly returns 503. Verify the breaker OPENS based on dependency failures, cuts outbound calls, and **never permits unverified tokens**.

### Lab 8 — Token spraying

Generate many synthetic random tokens and verify AS outbound QPS and retry budgets do not grow unbounded. Never use a production AS for stress testing.

### Lab 9 — Cache + revocation

AS returns `active=true`, RS caches within a finite TTL; then AS revokes the token and emits trusted invalidation if supported. Measure time until RS begins denying. Test out-of-order event delivery.

### Lab 10 — Wrong audience

After retrying, AS returns `active=true` with `aud=Billing`. RS **DENIES** even though the network retry succeeded.

### Lab 11 — Domain permission

AS returns valid `orders.read` scope, yet the order belongs to another tenant. RS **DENIES** after checking domain authorization.

### Lab 12 — Log redaction

Simulate AS 401/503/timeout and inspect RS/gateway logs/traces. Ensure no raw Bearer tokens, Basic secrets, form tokens, or introspection PII appear.

### Lab 13 — Client disconnect

Cancel the inbound subscription mid-backoff. Verify no detached retry loop persists and network calls/resources clean up per lifecycle.

### Lab 14 — Secret rotation A→B

When AS accepts B and retires A, only replicas still holding A fail caller auth. Compliant retry policy **must not retry the same secret A** as transient; resolve via deployment/secret management.

## 30. Production Checklist for Retrying Introspection

1. **Place retries at the introspection layer**, not in `BearerTokenResolver`.
2. **Use proper RFC 7662 POST form-urlencoded** with `token`.
3. **Configure RS caller auth separately** with the AS and manage secrets securely.
4. **Source the AS URI from trusted config**, never from HTTP requests.
5. **Never put raw tokens/secrets in URLs** or redirect to unfamiliar hosts.
6. **Never retry `active:false`**.
7. **Never retry wrong audience/scope/expired tokens**.
8. **Never retry AS 400/401/403** by default.
9. **Only retry transient HTTP/network errors permitted by the classifier**.
10. **Never retry TLS certificate/hostname trust failures**.
11. **Inspect HTTP exception cause chains**; never retry every `IOException`.
12. **Explicitly cap max retries and max total attempts**.
13. **Apply exponential backoff + jitter** to desynchronize replicas.
14. **Honor `Retry-After`** where appropriate without exceeding the deadline.
15. **Enforce a total introspection deadline** covering attempts and backoffs.
16. **Configure connect/response/pool timeouts** in the HTTP transport.
17. **Avoid double retrying** across gateway/service mesh.
18. **Enforce a global retry budget** or per-issuer/caller quota.
19. **Enforce a bulkhead/concurrency cap** on outbound AS calls.
20. **Use a circuit breaker keyed to dependency failures**; never count inactive tokens.
21. **Guard against token spraying** and high-cardinality caches.
22. **Single-flight coalesces only matching token/trust contexts** and cleans up in-flight state.
23. **Never cache successes indefinitely**; TTL never exceeds `exp` if present.
24. **Never cache AS 401/503 as inactive tokens**.
25. **Never cache error `Mono`s indefinitely**.
26. **Ensure newer authoritative denials beat older stale allows**.
27. **Measure revoke-to-deny SLO** across multiple replicas/regions.
28. **Never fabricate default principals during AS outages**; fail closed.
29. **Separate AS caller 401 from RS invalid-token 401**.
30. **Implement response mapping for dependency failures**, such as `503` per policy.
31. **Check audience, scope, expiry, and domain object/tenant** after retries.
32. **Do not skip DPoP/mTLS bindings** when a retry succeeds.
33. **Never retry user business writes** solely because token introspection failed.
34. **WebFlux must never call `block()`/`subscribe()` improperly**.
35. **MVC must never hold blocking workers indefinitely** via sleep/retries.
36. **Expose separate metrics for attempts/retries/exhausted/dependency latency**.
37. **Keep tokens/Basic secrets/PII out of logs**, including error paths.
38. **Write unit tests for classifier, timeout, budget, jitter, and cancellation**.
39. **Write HTTP mock AS contract tests** to verify wire format/caller auth.
40. **Run authorized load/chaos tests** to verify storms/breakers.
41. **Review HTTP client implementation and Spring/Reactor versions**.
42. **Maintain runbooks for AS outages, rate-limiting, rotation, and token leakage**.
43. **Document the owner of the retry policy** to avoid multi-layer conflicts.
44. **Evaluate availability + latency + revoke correctness together**.

**Conclusion:** **Retrying introspection** should only trigger when the RS fails to obtain a trustworthy token verification result **due to transient errors** such as AS 503, rate limits, or classified network timeouts. A sound design combines **strict error filtering, at most a few attempts, exponential backoff with jitter, an overall deadline, `Retry-After`, a global retry budget, bulkheads, and circuit breakers**. `active:false` verdicts, wrong audience/scope tokens, or AS caller authentication errors **must never be retried to alter the decision**. For opaque access tokens, access validity still depends on **AS state, expiration, revocation propagation, cache TTL, sender constraints, and object/tenant policy**. Once the budget is exhausted without valid verification metadata, **fail closed** — never turn a network fault into access permission.

### References

- **RFC 7662 — OAuth 2.0 Token Introspection:** POST request, `active` response, and protected introspection endpoint.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** OAuth actors, scope, and client authentication.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer header, `invalid_token`, and `insufficient_scope`.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revoking prior to expiration.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** access token audience/resource.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** sender-constrained tokens.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** token holder proof, `jti` anti-replay, and `cnf`.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** OAuth 2.0 security recommendations.
- **RFC 9110 — HTTP Semantics:** POST semantics, retries, `Retry-After`, and status codes.
- **RFC 6585 — Additional HTTP Status Codes:** `429 Too Many Requests`.
- **Spring Security Reference — OAuth 2.0 Resource Server / Opaque Token:** introspection, principals, and authorities.
- **Spring Security Reference — Reactive OAuth 2.0 Resource Server:** `ReactiveOpaqueTokenIntrospector`.
- **Spring Framework Reference — WebClient:** request/response, `retrieve()`, error handling, and codecs.
- **Project Reactor Reference — Retry and Error Handling:** `Retry.backoff`, `Mono.timeout`, and cancellation.
- **Resilience4j documentation:** retry, circuit breaker, rate limiter, and bulkhead (when choosing this library).
- **OWASP API Security Top 10:** object-level authorization, resource consumption, and API resilience.
- **OWASP Logging Cheat Sheet:** protecting tokens/secrets in logging and tracing.
- **OWASP Secrets Management Cheat Sheet:** AS introspection caller credential lifecycle.
