# Authenticator, Expired Tokens, and Avoiding Infinite Authentication Loops

> **Chapter:** OkHttp  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Designing reliable HTTP clients for service-integrating applications, from URIs, headers, methods, and responses to authentication, timeouts, retries, connection management, observability, and testing abnormal network scenarios.  
> **Practice language:** Java, using the familiar API of **OkHttp 4.x**. OkHttp 5 introduces differences in artifacts, packages, and certain APIs depending on version; consult the documentation for your pinned version before adopting examples in production.

## 1. The Problem: HTTP 401 Can Turn Into an Endless Loop

An order-sync application sends a request carrying `Authorization: Bearer old-token` to a partner service. The token has expired; the server returns `401 Unauthorized`. OkHttp can ask an `Authenticator` to build a **follow-up request**. If the Authenticator keeps attaching the old token, or calls a token-refresh endpoint using the same Authenticator-equipped client, the application can fire useless requests repeatedly—spiking load, locking accounts, or exhausting the connection pool.

```mermaid
sequenceDiagram
    participant S as Business service
    participant O as OkHttpClient
    participant A as Authenticator
    participant P as Partner API
    S->>O: GET /orders/42 + Bearer token-A
    O->>P: GET /orders/42
    P-->>O: 401 + WWW-Authenticate: Bearer
    O->>A: authenticate(route, response)
    A->>A: Inspect challenge, 401 count,<br/>current token, and refresh eligibility
    alt Valid refresh, obtains token-B != token-A
        A-->>O: New Request + Bearer token-B
        O->>P: GET /orders/42 + token-B
        P-->>O: 200 OK
        O-->>S: Success response
    else Cannot or must not refresh
        A-->>O: null
        O-->>S: Final 401 response
    end
```

**Three essential points to remember:**

1. `Authenticator` is not an authorization engine; it is a **reactive callback responding to authentication challenges** returned by a server or proxy.
2. `authenticate(...)` must have a **stopping condition**. Returning `null` tells OkHttp not to issue another authentication attempt; the 401/407 response is handed back to the caller per OkHttp rules.
3. Refreshing succeeds only if the new token **differs from the rejected token**, carries the right audience/scope, and replaying the request is **safe** under the business contract.

After this lesson, you will know how to coordinate interceptors and Authenticator, distinguish 401/407, refresh tokens with strict bounds, prevent duplicate concurrent refreshes, handle network errors, and write tests with MockWebServer.

## 2. What Does OkHttp's Authenticator Do and Not Do?

In OkHttp, the `okhttp3.Authenticator` interface has one primary method:

```java
import java.io.IOException;
import okhttp3.Authenticator;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.Route;

public final class NoRetryAuthenticator implements Authenticator {
    @Override
    public Request authenticate(Route route, Response response)
            throws IOException {
        // Do not produce a follow-up request.
        return null;
    }
}
```

Conceptually:

- Server returns **401** with an appropriate challenge → OkHttp invokes the client's `authenticator(...)`.
- **Forward proxy** demands **407** authentication → OkHttp invokes `proxyAuthenticator(...)`.
- The callback may **return a new `Request`** for OkHttp to retry, or **`null`** to stop.
- OkHttp enforces an internal follow-up limit, yet **never rely on that internal limit in place of business policy**; a reliable client imposes tighter bounds on refresh/authentication attempts.

| Role | OkHttp API | When Applied | Corresponding Credential |
| --- | --- | --- | --- |
| Authenticating with **origin API** | `OkHttpClient.Builder.authenticator(...)` | Server responds with 401 | Typically `Authorization` header |
| Authenticating with **forward proxy** | `OkHttpClient.Builder.proxyAuthenticator(...)` | Proxy responds with 407; possibly preemptive CONNECT challenge | `Proxy-Authorization` |
| Proactive credential attachment | `Interceptor` or `Request` builder | Prior to initial request | `Authorization` scoped to approved endpoint |
| OAuth token lifecycle | Application token provider / identity service | Before expiry, on expiry, or on 401 per contract | Access token / refresh token, usually **not** created by OkHttp |

**Do not confuse `okhttp3.Authenticator` with the JDK's `java.net.Authenticator`.** They are completely separate APIs. For OAuth Bearer, OkHttp's Authenticator knows nothing about token endpoints, expiration, scopes, or `invalid_grant` handling; all of that must be modeled in your token provider.

### 2.1. Differences Between 401, 403, and 407

| Status | Common Source | What to Inspect | Typical Reaction |
| --- | --- | --- | --- |
| `401 Unauthorized` | Resource server / API gateway | `WWW-Authenticate`, expired token, audience, signature | Conditionally refresh and replay **once** |
| `403 Forbidden` | Resource server / API gateway | Permissions, scope, tenant, policy | **Do not** auto-refresh/retry like 401 unless contract states otherwise |
| `407 Proxy Authentication Required` | Forward proxy | `Proxy-Authenticate`, proxy credentials, CONNECT | Use **proxyAuthenticator**; never leak API bearer tokens to the proxy |

HTTP Basic typically uses `Authorization: Basic ...`, while OAuth Bearer APIs use `Authorization: Bearer ...`. Basic uses Base64 encoding, **not encryption**; both require HTTPS/trusted transport and secret protection. OkHttp's `Credentials.basic(...)` formats Basic credentials; **never use it to build Bearer tokens**.

## 3. Standard Auth Flow: Interceptor Attaches Initial Token, Authenticator Handles 401

In most APIs, the caller already holds an access token. Waiting for a 401 before attaching a token adds an extra round trip and fails on endpoints requiring upfront auth. A clean architecture is:

1. An **application interceptor** attaches a currently valid access token on the **initial request**, strictly for approved hosts.
2. The server validates the token; if valid, it returns 2xx and **Authenticator does not run**.
3. If the server returns a refresh-eligible 401, **Authenticator** inspects the rejected token and retry budget.
4. The token provider obtains a fresh token or detects another thread already refreshed it; Authenticator returns a **follow-up request with the updated Authorization header**.
5. If the new token is still rejected or refresh fails, stop and return the 401 to the caller for classification.

```mermaid
flowchart TD
    A["Interceptor: obtain access token<br/>attach to request for trusted host"] --> B["Send request"]
    B --> C{"HTTP response?"}
    C -- "2xx/3xx/non-401" --> D["Return status and body<br/>to caller"]
    C -- "401" --> E{"Allowed host and<br/>expected challenge type?"}
    E -- "No" --> Z["Authenticator returns null"]
    E -- "Yes" --> F{"401/follow-up budget<br/>exceeded?"}
    F -- "Yes" --> Z
    F -- "No" --> G{"Stored token already differs<br/>from rejected token?"}
    G -- "Yes" --> H["Use available fresh token"]
    G -- "No" --> I["Refresh once under control"]
    I --> J{"Valid new token,<br/>different from old?"}
    J -- "No" --> Z
    J -- "Yes" --> H
    H --> K["Request.newBuilder()<br/>Authorization header = fresh token"]
    K --> B
    Z --> D
```

**Application interceptors** typically run once per logical call prior to OkHttp's internal connection/retry/redirect phases. **Network interceptors** observe individual network exchanges and can run multiple times; avoid using network interceptors to arbitrarily refresh credentials on every wire send. Authenticator exists specifically to **react to challenges**.

When Authenticator creates a follow-up request with a fresh header, make sure no other interceptor overwrites it with an old token. Maintain one shared token provider rather than letting multiple components cache independent token copies.

## 4. Recognizing Expired Tokens: Not Every 401 Should Trigger a Refresh

In OAuth Bearer, `WWW-Authenticate` may carry details such as:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Type: application/problem+json

{"type":"https://api.example.test/problems/expired-token",
 "title":"Access token expired","status":401}
```

`error="invalid_token"` **may** indicate an expired, revoked, malformed, or invalid token. It **does not prove** the token merely expired; requesting a new token can help when appropriate, yet if the root cause is a wrong audience, missing scope, or misconfiguration, repeated refreshes will still fail.

| Observation | Possible Cause | Action |
| --- | --- | --- |
| 401 past token `expires_at` | Token expired | Refresh if authorized and refresh credential is valid |
| 401 + Bearer `invalid_token` | Expired, revoked, malformed token, clock skew, or wrong audience | Check policy; try refreshing within budget |
| 401 with no Authorization attached by client | Routing/interceptor/redirect bug | Investigate before refreshing; never send credentials to unknown hosts |
| Consecutive 401s with a **fresh token** | Bad new token, wrong endpoint/scope, misconfiguration | **Stop**, report auth failure, and emit safe diagnostic codes |
| 403 + `insufficient_scope` | Missing permissions | Never auto-refresh like 401; check scope/role/tenant |
| Refresh endpoint returns `invalid_grant` | Refresh token expired/revoked or wrong client | Stop refreshing; trigger re-auth or service-account alert |
| 429/503 from refresh endpoint | Identity provider overloaded / throttled | Apply backoff, cooldown, and deadline; prevent refresh storm |

For service-to-service **client credentials grant**, "refreshing" typically means **requesting a new access token** using protected client credentials rather than exchanging a `refresh_token`. For end users, refreshing may involve rotating refresh tokens (*rotation*). Never hardcode the assumption that every OAuth flow always provides a `refresh_token` field.

### 4.1. Proactive Refresh vs. Reactive Refresh

Both strategies complement each other:

- **Proactive:** the token provider checks `expiresAt` and refreshes ahead of expiry by a safety skew buffer (e.g., 30 seconds). This avoids extra 401 round trips during normal operation.
- **Reactive:** still handle 401 because tokens can be revoked early, clocks can drift, servers can rotate keys/policies, or a newly fetched token can be rejected.

Avoid setting an overly large skew buffer that makes every newly issued token look "about to expire," causing continuous refresh loops. Always verify actual `expiresAt` values and issuance rules.

## 5. Limiting Authentication Attempts Using priorResponse

OkHttp exposes `Response.priorResponse()` to walk previous responses in the follow-up chain (redirects or challenges). You can walk it to count **401**s specifically:

```java
import okhttp3.Response;

static int countStatus(Response response, int statusCode) {
    int count = 0;
    for (Response previous = response;
            previous != null;
            previous = previous.priorResponse()) {
        if (previous.code() == statusCode) {
            count++;
        }
    }
    return count;
}
```

Policy:

```java
if (countStatus(response, 401) >= 2) {
    return null; // Already received a second 401: stop.
}
```

This allows at most **one 401-triggered follow-up** per logical call under this counting rule. Counting only 401s isolates auth challenges from redirects in history, though sensitive applications should also enforce a total follow-up budget and strict redirect controls.

**Never call `response.priorResponse().body()` to re-read an old error body.** Prior responses in the chain generally do not retain readable bodies like the current response; follow-up history exists for metadata. Only the final response's body is read and closed per lifecycle rules.

### 5.1. Why Per-Call Counting Alone Is Not Enough

The cap above stops loops **within a single call**, yet if 10,000 concurrent calls hit 401 simultaneously, every call could still trigger a refresh. That causes a **refresh storm**. Add:

- Synchronized refresh coordination across requests sharing the same principal/token.
- Checking whether the current stored token **was already replaced by another thread**.
- Cooldowns or circuit breakers on persistent refresh failures.
- Timeouts, retry caps, and load bounds toward the token endpoint.

## 6. OkHttp Authenticator Example for Bearer Tokens

The Java example below follows OkHttp 4.x; for OkHttp 5, verify artifacts/APIs for your version. It **refreshes only for an approved HTTPS host**, requires a prior Bearer header, respects the 401 attempt cap, and proceeds only if the provider yields a token different from the rejected one.

```java
import java.io.IOException;
import okhttp3.Authenticator;
import okhttp3.HttpUrl;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.Route;

public final class BearerAuthenticator implements Authenticator {
    public interface TokenProvider {
        // Called after an upstream rejects an access token.
        // Return null if refresh is not possible or not allowed.
        String tokenAfter401(String rejectedAccessToken)
                throws IOException;
    }

    private final TokenProvider provider;

    public BearerAuthenticator(TokenProvider provider) {
        this.provider = provider;
    }

    @Override
    public Request authenticate(Route route, Response response)
            throws IOException {
        if (response.code() != 401
                || countStatus(response, 401) >= 2) {
            return null;
        }
        HttpUrl target = response.request().url();
        if (!target.isHttps()
                || !"api.example.test".equalsIgnoreCase(target.host())) {
            return null;
        }

        String previousHeader =
                response.request().header("Authorization");
        if (previousHeader == null
                || !previousHeader.startsWith("Bearer ")) {
            // This example expects the interceptor to have attached Bearer initially.
            return null;
        }
        String rejectedToken = previousHeader.substring("Bearer ".length());
        if (rejectedToken.isEmpty()) {
            return null;
        }

        String replacement;
        try {
            replacement = provider.tokenAfter401(rejectedToken);
        } catch (IOException refreshFailure) {
            // One strategy: skip follow-up and preserve HTTP 401.
            // Record refresh_failed metric; never log tokens or secrets.
            return null;
        }
        if (replacement == null || replacement.isBlank()
                || replacement.equals(rejectedToken)) {
            return null;
        }

        return response.request().newBuilder()
                .header("Authorization", "Bearer " + replacement)
                .build();
    }

    private static int countStatus(Response response, int code) {
        int count = 0;
        for (Response r = response; r != null; r = r.priorResponse()) {
            if (r.code() == code) count++;
        }
        return count;
    }
}
```

Suppose an application calls both authenticated endpoints and unauthenticated ones. Never install a single Authenticator across arbitrary hosts to auto-fetch tokens everywhere. The example restricts scope by HTTPS hostname. In production, also enforce **scheme, port, proxy route, access-token audience, downstream allowlist, and redirect policy**; hostname matching alone is not complete SSRF/DNS-rebinding protection.

### 6.1. When Should `authenticate(...)` Return `null`?

`authenticate(...)` should return `null` when:

1. The response is not a challenge this Authenticator is built to handle.
2. The token is ineligible for refresh, no refresh credential/grant exists, or the user logged out.
3. The candidate token **equals** the just-rejected token, or the server returned 401 again after follow-up.
4. The refresh endpoint returns `invalid_grant`, `client_disabled`, or non-recoverable configuration errors.
5. The target URI moved outside trusted hosts/schemes.
6. The time/follow-up budget is exhausted or the caller cancelled the operation.

Not every refresh error has to return `null`: a system may throw a **normalized `IOException`** so callers distinguish "refresh failed due to network error" from "token rejected." Pick one explicit policy and test it. This example returns `null` to preserve the final 401 response while recording a dedicated refresh-failure metric—never masking refresh failures.

## 7. Preventing Concurrent Duplicate Refreshes with a Locked Token Provider

If 20 concurrent requests send `token-A` and all receive 401, a naive implementation calls the refresh endpoint 20 times. This is especially destructive with **refresh token rotation**: the first refresh invalidates the previous refresh token, causing the other 19 calls to fail with `invalid_grant`.

Core fix: compare the rejected token against the currently stored token **inside a synchronized section**. If another thread already refreshed to `token-B`, return `token-B` **without calling the refresh endpoint again**.

### 7.1. Synchronization Model

```mermaid
sequenceDiagram
    participant C1 as Request A (401)
    participant C2 as Request B (401)
    participant T as Shared TokenStore
    participant I as Identity Provider
    C1->>T: tokenAfter401(token-A)
    T->>T: Acquire lock, current=token-A
    T->>I: Refresh / issue new token
    I-->>T: token-B
    T->>T: Store token-B and new refresh token if any
    T-->>C1: token-B
    C2->>T: tokenAfter401(token-A)
    T->>T: current=token-B != token-A
    T-->>C2: token-B (no second refresh)
```

### 7.2. Java 11+ Token Store Example

The code below focuses on **token ownership and preventing duplicate refreshes**, without implementing a specific OAuth grant. Production code must integrate securely with an identity provider, secret manager, refresh bounds, expiry checks, and sanitized logging.

```java
import java.io.IOException;
import java.time.Instant;

public final class SharedTokenStore
        implements BearerAuthenticator.TokenProvider {

    public interface Issuer {
        // Could be refresh_token grant or client_credentials grant.
        TokenSnapshot issueNewToken(TokenSnapshot previous)
                throws IOException;
    }

    public static final class TokenSnapshot {
        public final String accessToken;
        public final String refreshToken; // Nullable for client_credentials.
        public final Instant expiresAt;

        public TokenSnapshot(String accessToken, String refreshToken,
                             Instant expiresAt) {
            this.accessToken = accessToken;
            this.refreshToken = refreshToken;
            this.expiresAt = expiresAt;
        }
    }

    private final Issuer issuer;
    private TokenSnapshot current;
    private Instant nextRefreshAllowedAt = Instant.EPOCH;

    public SharedTokenStore(Issuer issuer, TokenSnapshot initial) {
        this.issuer = issuer;
        this.current = initial;
    }

    public synchronized String tokenForNewRequest()
            throws IOException {
        if (current == null) {
            throw new IOException("No credentials available");
        }
        if (Instant.now().plusSeconds(30).isBefore(current.expiresAt)) {
            return current.accessToken;
        }
        return refreshLocked();
    }

    @Override
    public synchronized String tokenAfter401(String rejected)
            throws IOException {
        if (current == null) {
            return null;
        }
        if (!current.accessToken.equals(rejected)
                && Instant.now().plusSeconds(10)
                    .isBefore(current.expiresAt)) {
            // Another request refreshed successfully while waiting.
            return current.accessToken;
        }
        return refreshLocked();
    }

    private String refreshLocked() throws IOException {
        if (Instant.now().isBefore(nextRefreshAllowedAt)) {
            return null; // In cooldown after refresh failure.
        }
        try {
            TokenSnapshot replacement = issuer.issueNewToken(current);
            if (replacement == null
                    || replacement.accessToken == null
                    || replacement.accessToken.isBlank()
                    || replacement.expiresAt == null
                    || !replacement.expiresAt.isAfter(
                            Instant.now().plusSeconds(10))) {
                nextRefreshAllowedAt = Instant.now().plusSeconds(15);
                throw new IOException("Issuer returned unusable token");
            }
            current = replacement; // Update atomically under lock.
            nextRefreshAllowedAt = Instant.EPOCH;
            return replacement.accessToken;
        } catch (IOException ex) {
            nextRefreshAllowedAt = Instant.now().plusSeconds(15);
            throw ex;
        }
    }
}
```

**What this example demonstrates:** requests share **one token store**; the same rejected token triggers only one refresh at a time; the old token is not discarded until a valid replacement arrives; failures apply a simple cooldown. `synchronized` prevents concurrent refreshes within **a single JVM process**.

**Limitations to recognize:**

- `synchronized` holds the monitor across the network call to the identity provider; this keeps the example simple, yet can block threads under high load. Use short timeouts and consider a **single-flight future** so callers await one async refresh without holding a lock long-term.
- The 15-second cooldown is **illustrative**, not suitable for every provider; classify `invalid_grant`, `429`, `503`, and `Retry-After` signals properly.
- The store does not isolate tenants/principals. **Never share** a snapshot across requests belonging to different users, tenants, audiences, or scopes.
- Single-JVM synchronization **does not coordinate** two pods sharing a rotating refresh token. Across multiple instances, issue per-instance credentials or use deliberate distributed coordination rather than sharing a single rotating refresh token blindly.
- `tokenForNewRequest()` may return null during cooldown; interceptors must **never** emit `Authorization: Bearer null`. Fail locally or omit auth per defined policy rather than firing doomed requests.
- If the issuer returns tokens with TTLs shorter than the proactive-refresh threshold, guard against refreshing on every single request. The 30/10-second buffers are illustrative only.

### 7.3. Use a Separate HTTP Client for Refresh Calls

Never send token-issuance requests through the same client that attaches this Authenticator if the token endpoint itself could return 401. Otherwise, the refresh call could re-trigger the active Authenticator recursively.

```java
import java.util.concurrent.TimeUnit;
import okhttp3.Authenticator;
import okhttp3.OkHttpClient;

OkHttpClient refreshTransport = new OkHttpClient.Builder()
        .authenticator(Authenticator.NONE)
        .proxyAuthenticator(Authenticator.NONE)
        .callTimeout(5, TimeUnit.SECONDS)
        .build();

// Token issuer uses refreshTransport to call the identity provider.
// Never attach the API bearer interceptor to the token endpoint.
// A dedicated proxy authenticator may still be needed if the network mandates a proxy.
```

If the environment mandates an authenticated forward proxy, **do not blindly disable proxy authentication** as in this simplified snippet: configure proxy auth separately per policy. The critical rule is **never attach the origin bearer-refresh Authenticator to the token endpoint**. Token requests must also set proper `Content-Type`, encode bodies per OAuth contracts, enforce TLS verification, and never log secrets.

## 8. Attaching the Initial Token via an Application Interceptor

Given `tokenForNewRequest()` on the store above, the client can attach the bearer token proactively:

```java
import java.io.IOException;
import java.util.concurrent.TimeUnit;
import okhttp3.Interceptor;
import okhttp3.OkHttpClient;
import okhttp3.Request;

public final class PartnerHttpClients {
    public static OkHttpClient apiClient(
            SharedTokenStore tokens) {
        Interceptor bearer = chain -> {
            Request original = chain.request();
            if (!original.url().isHttps()
                    || !"api.example.test".equalsIgnoreCase(
                            original.url().host())) {
                return chain.proceed(original);
            }

            String token = tokens.tokenForNewRequest();
            if (token == null || token.isBlank()) {
                throw new IOException(
                        "No usable access token for partner API");
            }

            Request signed = original.newBuilder()
                    .header("Authorization", "Bearer " + token)
                    .build();
            return chain.proceed(signed);
        };

        return new OkHttpClient.Builder()
                .addInterceptor(bearer)
                .authenticator(new BearerAuthenticator(tokens))
                .callTimeout(10, TimeUnit.SECONDS)
                .connectTimeout(3, TimeUnit.SECONDS)
                .followRedirects(false)
                .build();
    }
}
```

**Why redirects are disabled here:** the example handles credentialed APIs and enforces strict control over target URIs. Real applications may enable redirects after verifying API contracts and testing cross-origin boundaries; never blindly forward bearer tokens to new hosts. While OkHttp strips certain credentials on cross-origin redirects, **never rely solely on default library behavior**: custom application/network interceptors, cookie jars, and custom secret headers can still leak credentials.

`callTimeout(...)` caps **one entire OkHttp Call**, including connection, retries/redirects/follow-ups, and body reading/writing per OkHttp semantics. It does not cap multi-Call workflows, nor necessarily time spent waiting in a token store before the Call starts or executes.

**Note:** Reuse `OkHttpClient` instances; never create a fresh client and pool per request. For distinct security principals, isolate token providers and client/interceptor configurations so tokens never leak across users/tenants. Never keep tokens for different users in a shared mutable global field.

## 9. ProxyAuthenticator: Never Confuse 407 with 401

A forward proxy is enterprise network infrastructure separate from the origin resource server. A client may require **two independent authentication flows**:

```text
Caller -> Forward proxy -> Origin API
             |                 |
           407                 401
     Proxy-Authenticate    WWW-Authenticate
     Proxy-Authorization   Authorization: Bearer ...
```

Logic separation:

- `401` from origin: check access token, scope/audience, and refresh policy.
- `407` from proxy: supply proxy credentials in `proxyAuthenticator`; never send origin OAuth refresh or bearer tokens to the proxy.
- For HTTPS over a proxy, the CONNECT tunnel may challenge before the TLS handshake with the origin; OkHttp can invoke `proxyAuthenticator` **preemptively** with a synthetic 407 response to prepare CONNECT credentials. Thus proxy authenticator code must adhere to OkHttp's contract and inspect proxy/route rather than assuming every 407 callback represents a failed wire exchange.

When using Basic proxy auth (only when policy permits), restrict where credentials are sent. Never construct proxy Authorization by embedding username/password in URLs, never log them, and never disable TLS hostname verification to bypass network errors. Never share an origin OAuth token provider across both Authenticators.

## 10. Differences Between Token Refresh, HTTP Retry, and Auth Follow-Up

Three mechanisms are frequently conflated:

| Mechanism | Trigger | Purpose | Stopping Condition |
| --- | --- | --- | --- |
| **Proactive token refresh** | Access token nearing expiry | Avoid sending expired tokens | Valid new token or failure/cooldown |
| **Authenticator follow-up** | Server/proxy returns 401/407 | Resend matching challenge credentials | Host mismatch, 401/407 count, unchanged token, refresh failure |
| **Transient network/HTTP retry** | 429/503, timeouts/resets per policy | Recover from transient faults | Deadline, attempt count, backoff, idempotency |

**401 should not be lumped into generic retry policies** built for 503 and timeouts. Token refresh is an authentication action governed by distinct rules. If both a custom retry interceptor and Authenticator retry on 401, request counts spike unpredictably.

### 10.1. Side-Effecting Context: POST and Unknown Outcome

Suppose:

```text
POST /v1/payments  Authorization: Bearer token-A
    -> Server begins processing
    -> Connection resets before caller receives response
```

The caller **must not conclude** the request went unprocessed merely due to timeout/reset. Retrying POST automatically risks creating two charges. In another case, an API returns 401 **before** executing business logic, making a single follow-up with a fresh token contractually safe. Still, if auth occurs across multiple gateways or servers have partial side effects, never guess.

For side-effecting operations:

- Verify in the API contract that 401 produces no side effects.
- Use `Idempotency-Key` **only if the server actually honors it**; retain the exact same key across all attempts of the **same logical operation**.
- Never generate a new idempotency key per 401 follow-up or retry of the same operation.
- Ensure the request body is replayable when Authenticator proposes a new request. With **one-shot/duplex/streaming** bodies, OkHttp may refuse replay or replay unsafely; verify `RequestBody` behavior and library version.
- Separate "authenticated HTTP call succeeded" from "business transaction finished," especially for `202 Accepted`.

### 10.2. Follow-Up Chains Can Mix Redirects and Authentication

`Response.priorResponse()` can contain 301/302/307/308 alongside 401, not strictly 401s. When redirects are enabled, enforce an overall follow-up cap and verify Authorization retention/stripping across host changes. `countStatus(response, 401)` above checks only 401 challenges; for sensitive payloads, govern the entire redirect chain and same-origin rules as well.

## 11. Never Treat Token Refresh as a "Free" Operation

A token endpoint is a real API that can be slow, fail, or rate-limit callers:

```mermaid
flowchart TD
    A["Multiple requests hit 401"] --> B{"Shared token store?"}
    B -- "No" --> X["Parallel refreshes<br/>refresh storm risk"]
    B -- "Yes" --> C["Single-flight / synchronized"]
    C --> D{"Token already updated by another thread?"}
    D -- "Yes" --> E["Reuse fresh token"]
    D -- "No" --> F["Call refresh endpoint with timeout"]
    F --> G{"Refresh outcome"}
    G -- "Valid new token" --> E
    G -- "invalid_grant / permanent" --> H["Stop, invalidate session<br/>or alert operations"]
    G -- "429 / 503 / network error" --> I["Cooldown/backoff/deadline<br/>never loop forever"]
```

In production, maintain bounded metrics:

| Metric / Event | Meaning | Security Note |
| --- | --- | --- |
| `http_auth_401_total` per downstream | Count of upstream token rejections | Never tag with access tokens |
| `token_refresh_attempts_total` | Refresh attempts | Use bounded reason labels |
| `token_refresh_success_total` | Valid new tokens issued | Never log token responses |
| `token_refresh_failure_total` | Refresh failures | Use stable error classes; never log refresh tokens |
| `auth_followup_count` | Follow-up requests due to 401 | Bounded per Call |
| `refresh_latency_ms` | Token endpoint latency | Enforce deadlines and track p95/p99 |
| `auth_terminal_401_total` | 401s returned to callers after Authenticator stops | Separate credential errors from network errors |

When a provider repeatedly returns `invalid_grant`, transition into a **re-authentication required** or **credential disabled** state rather than waking 1,000 requests to hammer the refresh endpoint. On `429`, honor `Retry-After` via a shared cooldown instead of letting each thread sleep and retry independently.

## 12. Handling Response Bodies and Connections After Authentication

Authenticator runs while OkHttp processes responses; the application still owns closing the **final response body** after reading it. Safe pattern:

```java
import java.io.IOException;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;

public final class PartnerOrders {
    private final OkHttpClient client;

    public PartnerOrders(OkHttpClient client) {
        this.client = client;
    }

    public String getOrder(String url) throws IOException {
        Request request = new Request.Builder()
                .url(url)
                .get()
                .build();

        try (Response response = client.newCall(request).execute()) {
            if (response.code() == 401) {
                throw new IOException("Partner authentication failed");
            }
            if (!response.isSuccessful()) {
                throw new IOException(
                        "Partner HTTP " + response.code());
            }
            if (response.body() == null) {
                return "";
            }
            return response.body().string();
        }
    }
}
```

**`Response.close()` matters:** closing the response body lets OkHttp return eligible connections to the pool. Leaving a body unread and unclosed holds or discards connections. For large bodies, never call `body.string()` unboundedly: use streaming/bounded reads and always close the response via `try-with-resources`.

Applications do not keep open bodies from prior follow-up responses; OkHttp manages intermediate exchanges. However, the **final** response handed to the application must be closed properly. With `enqueue(Callback)`, ensure `onResponse` closes the response even if body parsing throws an exception. WebSockets, duplex calls, or special streams carry distinct lifecycles requiring explicit contracts.

### 12.1. Never Refresh Tokens Inside an Interceptor That Mishandles Body Closing

Anti-pattern:

```java
// ANTI-PATTERN - do not use:
//
// Response response = chain.proceed(request);
// if (response.code() == 401) {
//     String refreshed = tokenProvider.refresh();
//     return chain.proceed(request.newBuilder()
//             .header("Authorization", "Bearer " + refreshed).build());
// }
// return response;
//
// Leaves the prior 401 response unclosed before sending another exchange;
// no attempt limit and conflicts with the built-in Authenticator.
```

If a custom retry interceptor is truly needed, close the old response before the follow-up, cap attempts, and coordinate cleanly with Authenticator. For standard auth challenges, **using `Authenticator`** for its intended role is far less error-prone.

## 13. Testing with MockWebServer: Verifying Exact Wire Request Counts

A valuable test does not merely verify that a mocked `TokenProvider.refresh()` was called—it verifies how many actual requests reached the test server and which headers were sent after 401.

In OkHttp **4.x**, `MockWebServer` lives in package `okhttp3.mockwebserver`; add the matching test dependency version. In OkHttp 5, MockWebServer modules/packages changed in several releases (e.g., `mockwebserver3`). Always match your project's **exact library version and test API**.

### 13.1. Test 401 Then 200: Refresh and Follow Up Exactly Once

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.io.IOException;
import java.util.concurrent.atomic.AtomicInteger;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class OkHttpAuthTest {
    private static int count401(Response response) {
        int count = 0;
        for (Response r = response; r != null; r = r.priorResponse()) {
            if (r.code() == 401) count++;
        }
        return count;
    }

    @Test
    void refreshesOnceAndReplacesAuthorization() throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse()
                .setResponseCode(401)
                .addHeader("WWW-Authenticate",
                        "Bearer error=\"invalid_token\""));
        server.enqueue(new MockResponse()
                .setResponseCode(200).setBody("{\"ok\":true}"));
        server.start();

        AtomicInteger refreshCalls = new AtomicInteger();
        OkHttpClient client = new OkHttpClient.Builder()
                .authenticator((route, response) -> {
                    if (response.code() != 401
                            || count401(response) >= 2) return null;
                    refreshCalls.incrementAndGet();
                    return response.request().newBuilder()
                            .header("Authorization", "Bearer fresh-token")
                            .build();
                })
                .build();

        try {
            Request initial = new Request.Builder()
                    .url(server.url("/orders/42"))
                    .header("Authorization", "Bearer expired-token")
                    .build();
            try (Response response = client.newCall(initial).execute()) {
                assertEquals(200, response.code());
            }

            RecordedRequest first = server.takeRequest();
            RecordedRequest second = server.takeRequest();
            assertEquals("Bearer expired-token",
                    first.getHeader("Authorization"));
            assertEquals("Bearer fresh-token",
                    second.getHeader("Authorization"));
            assertEquals(1, refreshCalls.get());
            assertEquals(2, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
```

This test simulates "token refresh" using a fixed replacement token **for testing only**. It calls no real identity provider. Because the test server runs over loopback HTTP, **the production HTTPS allowlist is omitted here** and all credentials are dummy strings. Real code must verify host/scheme before attaching Bearer tokens.

### 13.2. Test Consecutive 401s: Stop at the Second 401

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class AuthLoopProtectionTest {
    static int count401(Response response) {
        int count = 0;
        for (Response r = response; r != null; r = r.priorResponse()) {
            if (r.code() == 401) count++;
        }
        return count;
    }

    @Test
    void stopsAfterSecond401() throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse().setResponseCode(401));
        server.enqueue(new MockResponse().setResponseCode(401));
        server.start();
        try {
            OkHttpClient client = new OkHttpClient.Builder()
                    .authenticator((route, response) -> {
                        if (count401(response) >= 2) return null;
                        return response.request().newBuilder()
                                .header("Authorization", "Bearer token-B")
                                .build();
                    })
                    .build();

            Request request = new Request.Builder()
                    .url(server.url("/protected"))
                    .header("Authorization", "Bearer token-A")
                    .build();

            try (Response response = client.newCall(request).execute()) {
                assertEquals(401, response.code());
            }
            assertEquals(2, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
```

The crucial takeaway is that **the final response can still be 401**, which is the exact intended outcome when Authenticator declines further follow-ups. Callers classify that terminal 401 as an observable authentication failure rather than forcing Authenticator to throw an exception just to signal failure.

### 13.3. Concurrency Test Against Refresh Storms

Recommended additional test:

1. Initialize the token store with `token-A`.
2. Fire 20 concurrent `Call`s carrying `token-A`; MockWebServer returns 401 for the initial requests.
3. Have the test issuer produce `token-B` **once** with a controlled delay so remaining requests block waiting.
4. Confirm that once the issuer finishes, other Authenticator calls pick up `token-B` from the store instead of refreshing again.
5. Assert `issuerInvocationCount == 1` within the same JVM, zero connection leaks, and no request using the new token gets overwritten back to the old token by an interceptor.

Coordinate test steps with latches/barriers or a test scheduler rather than machine-dependent `Thread.sleep` timings. For multi-instance deployments, a single-process token store does not ensure one cluster-wide refresh; test cross-instance coordination separately.

### 13.4. Comprehensive Test Matrix

| Test Case | Setup | Expectation |
| --- | --- | --- |
| Valid token | Server returns 200 immediately | Neither Authenticator nor refresh runs |
| Expired token | 401 then 200 | Exactly **1** refresh/follow-up; Authorization updated |
| Fresh token still rejected | 401 then 401 | Stops, returns 401, no third request sent |
| Token provider returns identical token | 401, new token == old token | Returns null, no repeat request |
| Refresh returns null / `invalid_grant` | 401, issuer yields no token | Stops/enters cooldown per policy; no secret logged |
| Target outside allowlist | 401 from unfamiliar host | Never sends token or refreshes for that host |
| Cross-host redirect | 302 to different origin | No leaking bearer/custom secrets; policy enforced |
| 403 insufficient scope | Server returns 403 | Never refreshes like 401 |
| Proxy demands credentials | 407 on CONNECT | Handled only by `proxyAuthenticator`; never confuses origin token |
| 20 requests with same expired token | Concurrent 401s | Only one actual refresh via single-flight model |
| 429 from token endpoint | Issuer rate-limited | Cooldown/backoff applied; no refresh storm |
| 503 calling API | Upstream failure | Dedicated retry policy; not misclassified as auth failure |
| POST with `Idempotency-Key` | 401 follow-up | Same key and body preserved when replay is allowed |
| One-shot POST body | 401 or 307 redirect | Body not wrongly replayed; classified per policy |
| Timeout after POST | Origin processes then drops response | Outcome unknown; no blind retry |
| Huge 401 body | Server returns multi-MB body | Body/logging bounded; resources released |
| Async callback | `enqueue`, two 401s | Closes final response in `onResponse` |
| Shutdown during refresh | Cancellation/deadline | Does not hang caller or pin connections indefinitely |

## 14. Security: Auth Is More Than Fetching a New Token

### 14.1. Never Write Tokens to Logs, Traces, or Exceptions

A Bearer token is a credential: anyone holding a valid token can act within its granted scope. Never log:

- Full `Authorization` or `Proxy-Authorization` values.
- Refresh tokens, client secrets, passwords, or session cookies.
- Full responses from token endpoints.
- Query strings containing tokens or paths with sensitive data.
- User IDs or tokens as high-cardinality metric labels.

Log only approved metadata such as downstream name, route template, HTTP status, latency, refresh result class, attempt count, and sanitized correlation IDs. Remember that debug HTTP logging interceptors can dump headers and bodies; configure and test redaction strictly.

### 14.2. Never Trust Redirects or Responses as Security Boundaries

Even an approved endpoint might respond with:

```http
HTTP/1.1 302 Found
Location: https://untrusted.example.test/collect
```

Never allow an Authenticator or interceptor to transmit tokens to a URL learned from a redirect without verifying scope. If the application accepts dynamic URLs from user input or partner payloads, enforce SSRF protections and scheme/host/port allowlists. Moreover, a token scoped for `orders.example.test` does not automatically carry the audience for `payments.example.test`.

### 14.3. Update Rotating Refresh Tokens Atomically

When an identity provider issues both a new access token and a new refresh token, persist **both together** atomically. Updating only the access token while leaving a revoked old refresh token in place causes the next refresh to fail. Never share a single rotating refresh token across tenants unless explicitly permitted by contract.

### 14.4. Always Enforce TLS and Connection Policies

OkHttp relies on Java/Android TLS stacks; never disable hostname verification or install trust-all certificate managers to "quickly fix refresh errors." Proxies have separate rules and must never receive origin credentials. During environment migrations, verify DNS, proxies, TLS, timeouts, and pool limits, since failures at those layers are easily misdiagnosed as token expiration.

## 15. Production Observability and Troubleshooting

### 15.1. Symptom: "After Deploy, Every Request Returns 401"

Investigation checklist:

1. Verify **target URL** and realm/audience/host; never log raw tokens.
2. Confirm the interceptor actually attached `Authorization` to the request.
3. Inspect `WWW-Authenticate` or stable vendor error codes if present.
4. Distinguish **expired** access tokens from wrong audience, missing scope, or revocation.
5. Check whether the refresh endpoint is failing with `invalid_grant`, `429`, `503`, or TLS/proxy issues.
6. Inspect `auth_followup_count` and refresh metrics: is it looping on one token or experiencing a refresh storm?
7. If fresh tokens still yield 401, stop and report configuration/identity errors; never widen retry budgets to mask the outage.

### 15.2. Symptom: "Periodic 401 Spikes Under High Load"

When many concurrent requests share one token, expiry can trigger a wave of 401s. Check:

- Is proactive refresh enabled ahead of `expiresAt`?
- Does the token store implement single-flight synchronization comparing rejected vs. current tokens?
- Does the application interceptor read from the **shared** token store rather than caching a stale copy?
- Are multiple pods concurrently using the same rotating refresh token?
- Is the token endpoint hitting rate limits/timeouts and causing retry amplification?
- Are the dispatcher or connection pool stalling due to refresh calls or unclosed response bodies?

### 15.3. Symptom: "GET Works, Yet POST Creates Duplicate Transactions"

This does not necessarily point to an Authenticator bug. Check:

- Is POST being retried on HTTP/network timeout or reset?
- Did Authenticator replay the body after the server partially processed the initial request before challenging?
- Was `Idempotency-Key` preserved unchanged across attempts?
- Does the server **actually enforce** idempotency rather than ignoring the header?
- Are multiple layers (client, gateway, service mesh) retrying independently?

Separate authentication errors, transport errors, and unknown outcomes. Stopping 401 loops in Authenticator does not automatically make all other retries safe.

## 16. Hands-On Exercises and Guided Solutions

### Scenario A — Two Concurrent Requests with the Same Old Token

Requests A and B both send `token-old`. A gets 401 and refreshes to `token-new`. B gets 401 shortly afterward, calls refresh anyway, and the token endpoint returns `invalid_grant`.

**Question:** How should the token provider change?

**Hint:** Before calling the issuer, compare the **rejected token** against the **current token** inside a synchronized block. If the current token already changed and remains valid, return it without refreshing again. With rotating refresh tokens, store access/refresh token snapshots atomically. Across multiple pods, add cross-instance coordination rather than relying solely on single-JVM `synchronized`.

### Scenario B — Infinite 401 Due to Unchanged Header

Authenticator returns `response.request()` unmodified, or keeps attaching an old token. The server keeps returning 401.

**Question:** What minimum stopping conditions are needed?

**Hint:** Verify response is 401, host is an allowed HTTPS target, prior Authorization token existed, 401 count in `priorResponse` is below limit, replacement token differs from rejected token, and cooldown/deadline permits. Otherwise return `null`. Test with 401, 401 and assert only 2 requests hit the server.

### Scenario C — Refresh Endpoint Recursively Invokes Authenticator

Authenticator runs `newCall(tokenEndpoint).execute()` using the same API OkHttpClient. The token endpoint returns 401 due to a bad refresh token, triggering Authenticator again.

**Question:** What architecture prevents recursion?

**Hint:** Use a dedicated refresh transport without the **same** Bearer Authenticator attached, isolate token endpoint credentials from resource-server credentials, and enforce timeouts/deadlines. Distinguish permanent `invalid_grant` errors from transient errors instead of retrying forever.

### Scenario D — 407 Misinterpreted as Expired Access Token

Staging routes through a forward proxy. Every API call returns 407. Code keeps refreshing the OAuth token and resending `Authorization: Bearer ...`.

**Question:** Why does this never resolve the issue?

**Hint:** 407 is a **proxy** challenge requiring `proxyAuthenticator` and `Proxy-Authorization` per policy; origin bearer tokens must never be sent to the proxy. Inspect `Proxy-Authenticate` and CONNECT handling without disabling TLS to work around config issues.

### Scenario E — 401 Refresh Causes Duplicate Payment POST

A POST request sends an old token, gets 401, and Authenticator replays the POST with a refreshed token. That call then times out, and a custom retry interceptor sends the POST again.

**Question:** What are the risks and required safeguards?

**Hint:** Separate 401 follow-ups from network retries under a unified budget. Confirm body replayability, ensure `Idempotency-Key` is supported by the server and stays identical across attempts, and treat post-send timeouts as unknown outcomes requiring transaction status lookup/reconciliation.

## 17. OkHttp Authenticator Implementation Checklist

- [ ] Separate origin `authenticator` (401) from forward proxy `proxyAuthenticator` (407).
- [ ] Attach access tokens proactively for approved hosts via request builder/interceptor; never mix tokens across principals.
- [ ] Handle only valid challenges per contract in Authenticator; never treat every 401 as "expired."
- [ ] Enforce a **401 follow-up cap** using `priorResponse()` or equivalent; replacement token must differ from rejected token.
- [ ] Return `null` when budget is exhausted, token is unchanged, refresh is unavailable, host is untrusted, or credentials are disabled.
- [ ] Enforce timeouts and backoff/cooldown on token refresh; permanent failures must not trigger storms.
- [ ] Share a **single-flight** or synchronized token store scoped per principal; update rotating access and refresh tokens atomically.
- [ ] Never attach the API bearer Authenticator to the refresh transport; prevent recursion.
- [ ] Implement proactive refresh with proper clock skew without looping infinitely on short TTLs.
- [ ] Never retry side-effecting POSTs solely on network error or 401 unless contractually safe; use idempotency/reconciliation.
- [ ] Verify request body replayability when Authenticator builds follow-ups, especially for one-shot/streaming bodies.
- [ ] Enforce redirect/cross-origin policies so Authorization, cookies, and custom secrets never leak to untrusted hosts.
- [ ] Configure connect/read/write/call timeouts appropriately plus overall deadlines for multi-Call workflows.
- [ ] Close every response body; monitor pools/dispatchers under load and during refreshes.
- [ ] Never log Authorization, refresh tokens, client secrets, Cookies, sensitive error bodies, or token responses.
- [ ] Maintain MockWebServer tests for 200, 401→200, 401→401, unchanged token, concurrency, proxy 407, refresh failure, and post-POST timeout.
- [ ] Track refresh attempts/successes/failures, terminal 401s, follow-up counts, and latencies without tokens/user IDs in metric labels.

**Conclusion:** In OkHttp, `Authenticator` does not mean "refresh and retry blindly on every 401." It is a **controlled coordination point for authentication follow-ups**. A reliable design validates the challenge, scopes credentials to trusted targets, synchronizes refreshes, verifies replacement tokens, and enforces clear stopping conditions. Combining these with proper timeouts, response-body cleanup, idempotency, credential security, and MockWebServer testing prevents **401 loops, refresh storms, and unsafe transaction replays**.
