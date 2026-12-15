# Retrying Without Leaking Tokens in Service-to-Service Communication

## 1. Why Can Retries Become a Token Security Vulnerability?

In **service-to-service** systems, one service frequently calls another using an access token. When encountering timeouts, connection drops, `429 Too Many Requests`, or `503 Service Unavailable`, the client may automatically **retry** (resend the request). Retries improve resilience, yet also create extra credential transmissions, extend processing windows, and increase the risk of tokens appearing where they are not permitted.

For example, `order-service` calls `inventory-service`:

```http
POST /reservations HTTP/1.1
Host: inventory.internal.example
Authorization: Bearer <access-token-for-inventory>
Content-Type: application/json

{"orderId":"ORD-42","sku":"A-123","quantity":1}
```

If the request times out, the system must answer **two independent questions**:

1. **Should the operation be retried?** Inventory might already have reserved the stock before the response was lost. Resending without idempotency could reserve stock twice.
2. **If retried, is the token still protected?** The token must never leak into logs, traces, retry queues, URLs, exceptions, untrusted proxies, or a different host due to redirects.

In the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module, this lesson brings together **access token lifecycles**, JWT/opaque tokens, `iss`/`aud`/`scope` validation, OAuth 2.0/OIDC, and token theft/replay risks. **Safe retrying** means preserving both *business correctness* and *token usage boundaries*.

**Core principle:** Every retry attempt must be treated as a new authenticated request from a control standpoint: exact target service, right token/audience, right permissions, strict retry bounds, and zero secret leaks via telemetry or intermediaries.

## 2. Defining Trust Boundaries Before Designing Retries

A typical call path:

```mermaid
flowchart LR
    A["Order Service"] -->|"Request with T_inventory"| C["HTTP client / retry filter"]
    C -->|"TLS/mTLS"| G["Egress proxy / service mesh"]
    G -->|"TLS/mTLS"| I["Inventory API"]
    C -.->|"Safe metadata only"| O["Logs / Traces / Metrics"]
    A -->|"Request token with aud=inventory-api"| S["Authorization Server / STS"]
```

| Component | What May It Need? | What Must It Never Receive? |
|---|---|---|
| `order-service` and credential provider | Access token or proof to acquire tokens | Tokens meant for other services or unnecessary broad permissions |
| HTTP client | Exact token for the controlled request | Tokens in exceptions, retry history, or query strings |
| Egress proxy / mesh | Connection info and routing metadata; credentials only under explicit contract | Copies of tokens in access logs or debug dumps |
| `inventory-api` | Token with `aud=inventory-api` and matching scope | ID tokens or tokens meant for other APIs |
| Logs / metrics / traces | Sanitized route ID, attempt, status, latency, error code | `Authorization`, `Cookie`, `access_token`, refresh tokens, DPoP proofs, and source credentials |
| Retry queue / DLQ | Message ID and minimal business payload | Bearer tokens stored for replay hours later |

**Tokens should only traverse hops genuinely responsible for handling them.** A proxy layer may need to forward `Authorization` so the upstream can authenticate, yet must never log the token or send it to arbitrary upstreams.

Both **JWT access tokens** and **opaque access tokens** are secrets when used as bearer tokens. Having readable claims in a JWT does not make it less sensitive. **Refresh tokens** must never be sent to business APIs or placed in shared retry queues; they belong strictly in the component responsible for acquiring new access tokens. **OIDC ID tokens** never replace resource server access tokens.

## 3. Classifying Errors: When to Retry and When to Stop

Retry policies must depend on the **actual error, operation type, safe repeatability, and deadline**. Never configure `retry on any status != 200`.

| Situation | Recommended Rule | Reason |
|---|---|---|
| `200–299` | Success, do not retry | Upstream already returned a valid result |
| `400 Bad Request`, `422` | Normally do not retry | Invalid input or business rule violation |
| `401 Unauthorized` | Do not retry blindly; may refresh token **at most once** per explicit rules | Missing/invalid/expired credential; resending the exact same token is usually futile |
| `403 Forbidden` | Never auto-request higher-privileged tokens or retry | Insufficient permissions; retrying does not change policy |
| `404 Not Found` | Do not retry by default | Resource does not exist; exceptions only if eventual-consistency contracts explicitly define it |
| `408 Request Timeout` | Consider for idempotent operations with remaining deadline | Uncertain whether server already processed it |
| `429 Too Many Requests` | Bounded retry if operation is safe; honor valid `Retry-After` | Avoid amplifying load; respect throttling |
| `500/502/503/504` | Bounded retry for read/idempotent operations | May be transient, though does not prove request failed to run |
| DNS/connection/timeout errors | Retry only while destination remains trusted and operation semantics allow | Timeout after sending does not prove backend didn't execute |
| `3xx` redirects | **Disable automatic redirects** by default on requests carrying Bearer tokens | Prevents forwarding tokens to another origin or host |
| OAuth `invalid_client`, `invalid_grant`, `invalid_scope` | Do not retry continuously | Authentication/grant/config failure; easily creates loops |
| STS returns `429` or `503` | Retry with dedicated budget and backoff if grant and policy allow | Prevents exhausting token-issuance capacity |

`Retry-After` can be a number of seconds or an HTTP-date; clients must parse it properly, cap maximum wait times, and respect the **overall deadline**. Never wait indefinitely if an upstream returns an absurdly large or invalid value.

A transport error does not mean “request never sent”. For example, a `201 Created` response may have been produced on the server and lost in transit. Therefore, **HTTP retry policy and business idempotency must be designed together**.

## 4. Seven Invariants So Retries Never Leak Tokens

Apply across every attempt `n = 1, 2, ...`:

1. **Fixed or verified destination:** requests go only to allowlisted origins/hosts; never follow arbitrary redirects. Verify DNS/service discovery and egress configs as well.
2. **Right token audience and scope:** `aud` must match the resource server; `scope` suffices for the action without over-privileging; `iss` and token type match contract.
3. **Credentials attached at send time:** fetch the access token from a secure token provider for the current attempt; never serialize full token-bearing requests into queues or logs.
4. **No secrets in telemetry:** record only non-sensitive metadata such as service ID, route, attempt, status, latency, and error class.
5. **Bounded attempts, total duration, and concurrency:** prevent retry storms; honor cancellation and deadlines.
6. **Operation semantics preserved:** automatically retry only idempotent operations or requests backed by server-supported deduplication.
7. **Authentication errors handled separately:** `401`/`403` must never become excuses to grab higher-privileged tokens, switch audience to another service, or “fail open”.

These invariants must hold across **SDKs, reverse proxies, API Gateways, service meshes, and application code**. If all four layers independently retry three times, one request can multiply into dozens of upstream calls; token exposure and system load multiply accordingly.

## 5. Often-Overlooked Token Leak Paths During Retries

### 5.1. Logging Full Requests and Exceptions

**Unsafe approach:**

```java
// FORBIDDEN in production code:
log.warn("Retry request={}, exception={}", request, exception);
log.debug("Headers: {}", request.headers());
```

Depending on HTTP libraries and tracing filters, `request.toString()` or debug dumps can expose sensitive headers; exceptions can carry URIs, request metadata, or payloads. Never assume libraries automatically redact Bearer tokens.

**Safer approach:**

```java
log.warn(
    "Downstream retry route={} attempt={} status={} reason={}",
    "inventory-read", attempt, statusCode, "transient_upstream_error"
);
```

This example **logs no tokens, query-bearing URLs, request bodies, or raw headers**. In production, use structured logging with field allowlists and redaction filters at the logger/APM layer. Values that may carry PII such as subject, tenant, and user ID also require dedicated policies.

### 5.2. Retry Frameworks Recording Attempt History

Some frameworks provide callbacks such as `onRetry`, `onError`, `beforeRetry`, or `RetryListener`. If callbacks log the `Throwable`, request headers, or HTTP context attributes, tokens can leak into logs and traces.

**Proper design:** Retry listeners only receive or emit **route ID, attempt, normalized status/exception class, delay, and correlation ID**. Never place tokens into `MDC`, baggage, metric labels, or span attributes.

### 5.3. Redirects to Other Hosts

Suppose `inventory.internal.example` returns:

```http
HTTP/1.1 307 Temporary Redirect
Location: https://debug-collector.example.net/collect
```

`307`/`308` can preserve method and body across redirects. If a client follows redirects automatically and forwards `Authorization: Bearer ...`, the token lands on an unauthorized origin. Some HTTP clients strip `Authorization` on origin changes, **but never rely on that behavior implicitly** for security design.

For S2S requests carrying Bearer tokens, **disabling automatic redirects** is the cleanest default. If business logic genuinely needs redirects, every new destination must pass allowlists, TLS checks, audience binding, and credential-forwarding rules; normally you should initiate a fresh request to the authorized target and acquire a token meant for that target.

### 5.4. Placing Tokens in URLs, Bodies, or Queues

Never pass Bearer tokens via `?access_token=...`, `?token=...`, or equivalent query parameters: URLs easily land in proxy logs, browser history, referers, metrics, traces, and observability systems. Likewise, never store full requests containing `Authorization` in **Kafka retry topics, dead-letter queues, database audit rows, or distributed job payloads**.

A retry message should contain only minimal business data:

```json
{
  "eventId": "evt-42",
  "orderId": "ORD-42",
  "targetService": "inventory-api",
  "operation": "reserve",
  "correlationId": "corr-42"
}
```

When a consumer processes the message, it requests a **fresh access token for the right audience** from its credential provider. If the message must act on behalf of a user, design explicit, protected, time-bounded delegation proof; never store a user access token to replay hours later.

## 6. Token Lifecycle During Retries: Reuse, Refresh, or Exchange?

### 6.1. Valid Tokens for the Next Attempt

A token whose `exp` is imminent may expire **during backoff** or before reaching the upstream. The token provider should return a token with enough remaining lifetime, including a buffer for clock skew and network latency.

```text
attempt #1: T1 (exp in 10 seconds) -> 503
backoff: 3 seconds
attempt #2: provider checks remaining TTL
           -> if below safety threshold, acquires T2
           -> sends T2 to the exact inventory-api
```

Never trust a JWT solely because its signature verified on the client; check lifetime, issuer/audience, and status per contract. With opaque tokens, `exp` cannot be parsed from the string; rely on token response metadata/introspection or a trusted token provider.

### 6.2. `401` and Token Refresh

`401` can indicate a missing token, expired token, revoked token, or issuer/audience error. **Do not blindly refresh and retry every `401`.**

Allow **at most one access token refresh and resend** only when all of these hold:

- The API/STS and token provider clearly define when an old token has expired or is no longer accepted; do not treat every `401` as “needs refresh”.
- The client is authorized to fetch a new token for the **exact already-permitted audience and scope**, with zero privilege escalation.
- Retry only against the **same target service**, after confirming request semantics allow it; `401` typically occurs before business processing, yet never assume that blindly for every system.
- Enforce a hard cap: at most **one refresh/re-authentication attempt** per logical request, impossible to loop infinitely.
- The token provider uses **single-flight** or proper synchronization so 100 concurrent `401`s do not trigger 100 STS calls.
- If the attempt with the fresh token still gets `401`, **stop** and report an authentication error rather than continuing.

Recommended workflow:

```mermaid
flowchart TD
    A["Get token for right audience"] --> B["Send request"]
    B --> C{"HTTP status?"}
    C -->|"2xx"| D["Success"]
    C -->|"401"| E{"Refresh allowed and not yet tried?"}
    E -->|"Yes"| F["Invalidate old token generation; single-flight refresh"]
    F --> G["Resend to exact origin, same scope/audience"]
    G --> H{"Outcome"}
    H -->|"2xx"| D
    H -->|"401/403 or other error"| X["Stop per policy"]
    E -->|"No"| X
    C -->|"403"| X
    C -->|"Allowed 429/5xx"| I["Retry budget + backoff + idempotency"]
    I --> B
    C -->|"Other error"| X
```

Real implementations must avoid **accidentally evicting a newer token** under concurrent requests. When a `401` comes from token generation `v1`, evict `v1` only if the cache still holds `v1`; if another request already refreshed to `v2`, never delete `v2` by mistake.

**Refresh tokens**, if present, must be held and used strictly by trusted OAuth clients/credential providers—never passed to `inventory-api`, never placed in retry logs, and never shared arbitrarily across workloads.

### 6.3. Token Exchange per Downstream

If `order-service` holds a token with `aud=public-api` or `aud=orders-api` and needs to call `inventory-api`, it may require token exchange per STS policy:

```text
T_in (aud=orders-api) + valid identity/policy
      -> STS
      -> T_out (aud=inventory-api, scope=stock:reserve)
      -> Inventory API
```

Retries never justify skipping token exchange when the STS fails. **Never fall back to `T_in`** or send a mismatched-audience token just to see whether the backend accepts it. Both JWTs and opaque tokens must be validated downstream via mechanisms suited to their token type.

## 7. A Java 17 Example: Retrying GET Without Leaking Bearer Tokens

The following example uses `java.net.http.HttpClient` for an idempotent GET. The endpoint is statically configured, the client **never follows redirects**, fetches an access token from the provider for the exact audience right before each send, and retries only `502/503/504` and I/O errors up to three attempts. `401`/`403` errors are returned for the authentication-handling layer to decide; they are never retried automatically.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

public final class InventoryHttpClient {
    public interface TokenProvider {
        // Returns a valid access token issued for inventory-api.
        String accessTokenFor(String audience);
    }

    private static final URI ENDPOINT =
            URI.create("https://inventory.internal.example/items/42");
    private static final int MAX_ATTEMPTS = 3;
    private final TokenProvider tokenProvider;
    private final HttpClient http = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NEVER)
            .connectTimeout(Duration.ofSeconds(2))
            .build();

    public InventoryHttpClient(TokenProvider tokenProvider) {
        this.tokenProvider = tokenProvider;
    }

    public String getItem() throws IOException, InterruptedException {
        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            String accessToken = tokenProvider.accessTokenFor("inventory-api");
            HttpRequest request = HttpRequest.newBuilder(ENDPOINT)
                    .timeout(Duration.ofSeconds(3))
                    .header("Authorization", "Bearer " + accessToken)
                    .GET()
                    .build();

            HttpResponse<String> response;
            try {
                response = http.send(
                        request,
                        HttpResponse.BodyHandlers.ofString(
                                StandardCharsets.UTF_8));
            } catch (IOException networkError) {
                // Do not log request, headers, accessToken, or raw exception.
                if (attempt == MAX_ATTEMPTS) {
                    throw new IOException("inventory-api unavailable");
                }
                backoff(attempt);
                continue;
            }

            int status = response.statusCode();
            if (status == 200) {
                return response.body();
            }
            if (!isTransient(status) || attempt == MAX_ATTEMPTS) {
                // Specifically: 401/403 and 3xx are not retried/redirected here.
                throw new IOException("inventory-api returned HTTP " + status);
            }
            backoff(attempt);
        }
        throw new AssertionError("Unreachable retry state");
    }

    private static boolean isTransient(int status) {
        return status == 502 || status == 503 || status == 504;
    }

    private static void backoff(int attempt) throws InterruptedException {
        long capMillis = Math.min(250L << (attempt - 1), 1000L);
        long delayMillis = ThreadLocalRandom.current()
                .nextLong(capMillis + 1);
        Thread.sleep(delayMillis);
    }
}
```

**Example scope:** This is an engineering sample for an **idempotent GET** with three max attempts, not a full production HTTP client. It omits `429/Retry-After`, overall deadlines, circuit breakers, telemetry, response-size limits, and `401` token refresh. Those pieces must be designed per system requirements. `TokenProvider` must be a real component with caching/rotation and audience/scope verification; the interface alone **does not guarantee** valid tokens.

Crucially, **the request is rebuilt per attempt**, credentials are fetched cleanly from the provider, the route never changes, and nothing logs the token. Application callers invoking this client must never log the raw `HttpRequest`, `TokenProvider`, tokens, or secret-bearing exceptions.

**Note on exceptions:** The code intentionally throws a sanitized `inventory-api unavailable` message when I/O retries exhaust; real systems must preserve safe diagnostics such as error category, upstream ID, trace ID, and network failure kind without putting secrets into messages, stack traces, or APM attributes.

## 8. Safe Retries for POST, PUT, and Side-Effect Operations

`GET` and `HEAD` are semantically safe methods; `PUT` and `DELETE` are idempotent by HTTP definition, **yet** can still emit application-level events/side effects that require evaluation. `POST` is normally non-idempotent unless the server provides guarantees.

Suppose `order-service` sends:

```http
POST /reservations HTTP/1.1
Authorization: Bearer <inventory-token>
Idempotency-Key: order-42-reserve-v1
Content-Type: application/json

{"orderId":"ORD-42","sku":"A-123","quantity":1}
```

If the response is lost, retrying `POST` is safe only when **`inventory-api` genuinely implements idempotency keys or deduplication** per contract. Keep in mind:

- Use the **exact same `Idempotency-Key` across all attempts of one logical operation**; never generate a new key per retry attempt.
- The server must scope the key to **operation, caller/tenant, and request fingerprint** so a different payload is not accepted under the same key.
- The server persists key/outcome and business transactions atomically, ensuring two concurrent requests cannot create two reservations.
- Define policies for TTL, duplicate/mismatched payloads, and storing error outcomes per contract.
- Never use an access token as an idempotency key; the key must be an operation identifier, not an authentication secret.
- If the backend lacks reliable deduplication, do not auto-retry side-effecting operations simply on client timeouts; consider status queries, outboxes, or reconciliation.

`Idempotency-Key` is not an authentication mechanism. The API must still verify tokens, actors, permissions, and tenants on **every attempt**, even when returning a cached response for a known key. Never serve a cached result from another tenant simply because keys collide.

**Business bug example:** Attempt #1 creates a reservation successfully yet the response times out; attempt #2 creates a second reservation. Zero tokens leaked, yet the retry is still broken. Therefore, “retrying without leaking tokens” must pair with **correct retry semantics**.

## 9. Retries, Replay Attacks, and Sender-Constrained Tokens

Distinguish clearly:

- **Legitimate retry:** the authorized client itself resends a request per policy and deadline, keeping identity and destination unchanged.
- **Replay attack:** an attacker captures a token/request and replays it outside the client's control, potentially altering timing, endpoints, or payloads.

Stolen bearer access tokens can be replayed throughout their validity window. Retry logic **does not prevent replay attacks**; it merely generates additional legitimate client-controlled requests.

Controls that reduce risk:

1. **TLS/mTLS:** protects transport; certificate-bound access tokens under an appropriate model reduce replay by someone holding the token without the private key.
2. **Specific audience/scope:** tokens meant for `inventory-api` are rejected by `payment-api`.
3. **Short-lived tokens and revocation:** limits the window an attacker can use credentials; apply introspection/denylists when rapid revocation is required.
4. **DPoP (RFC 9449) where supported:** the sender signs proofs binding method/URI, timestamp, JWT ID (`jti`), token hash (`ath` where applicable), and handles server nonces if required.
5. **Business authorization + idempotency:** prevents duplicate side effects and limits impacted resources.

### 9.1. Never Reuse the Same DPoP Proof on Retries

If a token is DPoP-bound, each HTTP request to the resource server requires a **valid proof for that specific request**. A retry should never copy the exact proof JWT from the previous attempt because proofs contain an anti-replay `jti`, `iat` timestamp, `htm`, and `htu`; the server may reject previously used proofs.

```text
Attempt #1:
  Authorization: DPoP <access-token>
  DPoP: <proof-1, jti=A, htm=POST, htu=/reservations>

Attempt #2 (same logical operation, if retried):
  Authorization: DPoP <access-token>
  DPoP: <proof-2, jti=B, htm=POST, htu=/reservations>
  Idempotency-Key: <keep exact key from attempt #1>
```

This is an abbreviated illustration; in the real protocol, `htu` must be properly normalized and `ath` must conform to RFC 9449. **The idempotency key stays the same**, while a **fresh DPoP proof** is generated for each attempt. If the resource server requires `DPoP-Nonce`, the client must handle nonces per protocol without infinite loops or stale proofs.

### 9.2. Never Swap Token Types on Retries

An OIDC `JWT ID token` issued to a client cannot substitute for an `access token` just because an upstream rejected the access token. Likewise, a `refresh token` is never a Bearer credential for business APIs. A token with the wrong `aud` must never be turned into a “multi-audience” token by editing payloads and self-signing: it must go through the Authorization Server/STS and appropriate policy.

## 10. Backoff, Retry Budgets, and Avoiding Retry Storms

Retrying too fast overloads downstreams, increases token exposure on the network, and can overload the STS if many requests simultaneously refresh tokens.

A practical strategy:

- **Cap attempts:** e.g., at most 3 total sends for one logical request; distinguish “3 attempts” from “3 retries” to avoid unexpected extra calls.
- **Exponential backoff with jitter:** e.g., random delay in `[0, min(base * 2^(attempt-1), maxDelay)]` so clients do not hammer simultaneously.
- **Overall deadline:** if a request has a 2-second budget, backoff + network calls + token acquisition must stay under 2 seconds; the earlier Java sample does not yet enforce this deadline.
- **Respect valid `Retry-After`:** especially on `429`/`503`, bounded by the deadline and application policy.
- **Service-wide retry budgets:** limit retry volume as a ratio of real requests; combine with rate limiting, bulkheads, and circuit breakers.
- **Prompt cancellation:** when the caller cancels or the deadline expires, stop all attempts and handle interruption; never keep calling upstreams in the background.
- **Single-layer retry ownership:** if client, Gateway, and mesh all retry, calculate total attempts **across the entire chain**, not just per layer.

For instance, if client-to-Gateway retries twice and Gateway retries upstream three times, upstream calls can reach **6**. If the upstream calls the STS on each attempt, token-exchange load climbs further. Measure `retry_attempt_count` and total hop multipliers to catch this effect.

**Backoff is never a reason to extend token lifetimes.** Never inflate access token TTLs or share a permanent token just so retries can run longer; redesign deadlines and token providers instead.

## 11. Spring WebClient, Gateways, and Service Meshes: What to Audit

In Java applications using Spring WebClient or Reactor, `retryWhen` is often placed on an asynchronous stream. Understand **where token attachment sits relative to retry**:

```text
business operation
    -> retry policy (eligible errors only, with budget)
       -> fetch token from trusted token provider
          -> construct request with Authorization
             -> send HTTP to allowlisted upstream
```

If the token is attached on the outermost layer and the exact same request is replayed multiple times, the token may expire between attempts. If retry callbacks log raw requests or exceptions, secrets can leak. Conversely, if the token provider is called **every time** without caching/single-flight, upstream outages can overload the Authorization Server.

A naive `retryWhen(Retry.max(3))` fails to separate `401/403` from `503` and can inadvertently produce four calls (one initial, three retries). Filter errors accurately, set explicit attempt counts, and bound duration. Authorization-related 4xx errors require separate handling.

**For API Gateways/service meshes**, inspect all relevant configuration:

| Location | Question to Answer |
|---|---|
| Spring Security | Is the token validated before requests leave the service? |
| HTTP client interceptor | Is `Authorization` attached multiple times or logged during retries? |
| Gateway routing | Could retries switch routes/hosts and carry the old token? |
| Reverse proxy / mesh | Are automatic retries/redirects, request header access logs, or body captures enabled? |
| OAuth client manager | Are token caching, refresh, single-flight, and scope/audience policies clearly defined? |
| Telemetry exporter | Are sensitive headers placed into span attributes, baggage, or error events? |
| Retry/DLQ worker | Are credentials freshly requested at execution time? |

If the Gateway exchanges tokens for downstreams via **OAuth 2.0 Token Exchange**, constrain target audiences per trusted route. STS failures must reject/fail closed—never skip exchange and forward a wrong-audience source token to the resource server.

## 12. Safe Observability Design: Knowing Why Retries Happen Without Seeing Tokens

Useful fields in logs/metrics/traces typically include:

```json
{
  "event": "downstream_retry",
  "routeId": "inventory-read",
  "attempt": 2,
  "maxAttempts": 3,
  "httpStatus": 503,
  "errorClass": "upstream_unavailable",
  "backoffMs": 380,
  "traceId": "trace-abc123"
}
```

Avoid these fields:

- `authorization`, `proxy-authorization`, `cookie`, `set-cookie`, `access_token`, `refresh_token`, `subject_token`, `actor_token`, `client_secret`.
- Full request/response bodies when they can contain tokens or personal data.
- Tokens in exception messages, URL queries, header dumps, MDC, or OpenTelemetry baggage/span attributes.
- Raw JWTs or payloads with sensitive identifiers placed as high-cardinality metric labels.

You may log **token type** (`JWT`/`opaque`), **controlled target audience**, sanitized OAuth error codes, or aggregate **cache state**, without logging token values. To correlate events during investigations, use request IDs/trace IDs and controlled audit logs; never store weak, guessable token fingerprints or expose token identifiers as access keys.

On sensitive endpoints such as the **OAuth token endpoint**, request bodies often carry `client_secret`, `refresh_token`, `subject_token`, or client assertions. Therefore, prohibit generic body logging and consider restricting tracing on token-issuance endpoints, including when retries are executed internally by an HTTP SDK.

## 13. Recommended Test Suite

Write tests using **controlled** fake STSs and fake upstreams; use canary tokens with zero real privileges. Inspect both HTTP attempts and telemetry output after tests finish.

| Test Case | What to Verify |
|---|---|
| `503` then `200` for GET | Retries within budget; all requests go to the exact origin with right-audience access tokens |
| `401` due to expired token | Refreshes only if policy permits, at most once; never retries infinitely |
| `403` | Stops immediately; never requests higher scopes |
| `307` to another host | Never forwards `Authorization` to foreign host |
| Token near expiry during backoff | Provider supplies a valid token for the next attempt |
| Multiple concurrent `401`s | Only one necessary refresh (single-flight); never deletes newer-generation token |
| `429` with abnormally long `Retry-After` | Delays within cap or stops at deadline |
| `POST` succeeds yet response is lost | No duplicate side effects when idempotency contract applies |
| `POST` without deduplication | Does not auto-retry after indeterminate processing state |
| DPoP token with retries | Each attempt generates a fresh `jti` proof; same idempotency key when contract requires |
| STS timeout during exchange | Never falls back to wrong-audience token; errors logged safely |
| Two tenants call same route | Never mixes tokens/caches/idempotency records |
| Debug logging + tracing + circuit breaker | Zero raw tokens, private keys, Authorization headers, or secrets in output |
| Circuit breaker open or caller cancelled | Stops retrying and stops sending tokens immediately |

Example pseudocode test logic:

```text
given:
  upstream attempt 1 -> 503
  upstream attempt 2 -> 200
  tokenProvider returns token scoped to inventory-api

when:
  call inventory GET with retry policy

then:
  observed attempts == 2
  all destination hosts == "inventory.internal.example"
  all bearer tokens have aud == "inventory-api"
  logs/traces/metrics do not contain raw token
  no Authorization value is copied to retry queue
```

Verify **log redaction by deliberately enabling debug logging in test environments**, then scanning logs, spans, HTTP diagnostics, and queue payloads for canary test tokens. Merely asserting `status=200` is insufficient to conclude no tokens leaked.

## 14. End-to-End Scenario: `order-service` Calling `inventory-service`

Suppose `order-service` uses **workload identity** to obtain an access token from the STS for `inventory-api`, then reserves stock with a `POST`.

1. `order-service` authenticates with the STS using a platform-issued workload assertion/certificate.
2. The STS verifies the workload and issues a short-lived access token with `aud=inventory-api`, `scope=stock:reserve`.
3. The client generates a **logical operation ID** for order `ORD-42` and uses a consistent idempotency key.
4. The client sends `POST` over TLS/mTLS to the allowlisted origin, attaching the access token at send time. Never copy credentials into retry payloads.
5. If the response times out, the client checks the idempotency contract and deadline before retrying; the token provider checks TTL/audience for the new attempt.
6. Every attempt reuses the **same idempotency key**; if using DPoP, generate a fresh proof. The STS never grants broader permissions just because it's a retry.
7. `inventory-api` validates the token on **every attempt**, verifies scope and tenant/order constraints, and deduplicates the operation.
8. Logs record only `traceId`, `operationId`, `attempt`, `status`, `routeId`, and normalized error type. Never log Authorization/secret-bearing bodies.
9. If the deadline expires or an unrecoverable `401/403` occurs, stop and record a reconciliation-needed state instead of retrying infinitely.

This illustrates how **workload identity** proves the calling service, **access tokens** bound audience and scope, **idempotency** prevents duplicate business effects, and **retry policies + telemetry** protect availability without opening leak paths.

## 15. Production Deployment Checklist

1. **Identify routes and tokens:** send tokens only to allowlisted upstreams; issuer/audience/scope match the resource server without confusing JWT access, opaque, ID, and refresh tokens.
2. **Classify errors:** handle `401`/`403` separately; retry `429`/`5xx`/network errors only when policy and operation semantics allow.
3. **Constrain send counts:** max attempts, backoff + jitter, deadlines, cancellation, retry budgets, and coordination with mesh/Gateway retries.
4. **Disable arbitrary redirects:** especially on requests carrying Bearer tokens or internal auth headers.
5. **Manage credential lifecycles:** obtain tokens from a trusted provider at send time, check remaining TTL, single-flight refresh, never fall back to broad permissions or wrong audiences.
6. **Never store credentials in payloads:** requests/exceptions/queues/retry states/logs/traces contain zero tokens, client secrets, or private keys.
7. **Preserve business correctness:** retry non-idempotent operations only when the server offers a reliable dedupe/idempotency contract.
8. **Prevent replay:** TLS/mTLS, short-lived tokens, sender constraints where needed, fresh DPoP proofs per attempt.
9. **Run realistic security tests:** canary tokens, fake redirect hosts, concurrent refreshes, post-commit timeouts, STS outages, and telemetry output inspection.
10. **Monitor:** retry rates, STS rates, `401/403`, `429/5xx`, deadline-exceeded events, circuit breakers, and leakage checks.

**Conclusion:** Retries help service-to-service calls survive transient faults, yet every attempt is another chance for credentials to be used, recorded, or routed improperly. Proper design keeps **fixed destinations, right-audience tokens, least privilege, strict retry bounds, zero secret logging, and verified idempotency**.

### Standard References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP methods, status codes, `401`/`403`, retries, and `Retry-After`.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): `429 Too Many Requests`.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): transmitting bearer tokens, disclosure/replay risks.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): token exchange and audience/resource across multi-service systems.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): verifying issuer/audience/algorithms and preventing token confusion.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): sender-constrained access tokens via mTLS.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): per-request proofs, `jti`, and replay prevention.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth 2.0 security recommendations.
