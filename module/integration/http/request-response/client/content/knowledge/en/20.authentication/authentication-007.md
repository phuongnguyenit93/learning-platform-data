# Coordinating Token Refresh When Concurrent Requests Expire Together

An HTTP client integrating with a partner service uses an OAuth 2.0 Bearer access token. At 10:00:00, the token expires right as 200 concurrent requests are dispatched. If every request calls `/token` independently to refresh, the system can fire **200 refresh requests** for the same credential. If the authorization server enforces **refresh-token rotation**, the first request exchanges the old refresh token for a new one; the remaining requests submit the old refresh token and receive `invalid_grant`. As a result, the client overloads the token endpoint and risks overwriting or losing the newly rotated credential.

The solution is not wrapping every HTTP request in `synchronized`, but coordinating refreshes via **single-flight**: a single principal/tenant/client/scope key is allowed **one active refresh** within a coordination scope; other requests wait on the **same result** or reuse the freshly refreshed access token. When scaling across multiple instances, you must also address **distributed coordination** and durable storage of rotated refresh tokens.

This lesson belongs to the **Authentication** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. The topic connects directly to building reliable HTTP clients—from URIs, headers, methods, and responses to authentication, timeouts, retries, connection pooling, observability, and testing abnormal network conditions using Java, JDK HttpClient, Spring RestClient/WebClient, and other transports. Examples use **Java 17**, OAuth 2.0, and JUnit 5; actual authorization server APIs and flows must be checked against your real contract and versions.

## 1. Scope: Access Tokens, Refresh Tokens, and Credential Identity

In an OAuth 2.0 integration using refresh tokens, distinguish:

| Concept | Role | What not to do |
| --- | --- | --- |
| **Access token** | Attached to resource requests as `Authorization: Bearer ...` | Store in URLs/queries, logs, or metric labels |
| **Refresh token** | Credential used to obtain a new access token from the token endpoint, when supported by the authorization server | Send to resource APIs or use as a Bearer access token |
| **`expires_in` / expiry** | Expected validity duration of the access token | Wait until the very last second and let every request refresh |
| **Token scope/audience/resource** | Permissions and target resource to which the access token applies | Share one token across every origin/tenant |
| **Token endpoint** | Authorization server endpoint issuing/exchanging tokens | Call it through the very HTTP interceptor requiring that access token, creating recursion |
| **Resource server** | API validating the Bearer token | Treat every `401` or `403` as an expired token |

### 1.1. Not every grant has a refresh token

The OAuth 2.0 **authorization code flow** (or other server-supported flows) may issue a refresh token to the client. By contrast, in the **client credentials grant**, a refresh token is usually omitted/unnecessary: the application obtains a new access token via client authentication and `grant_type=client_credentials`. Single-flight remains valuable for coordinating **new token acquisition**, though you should not call it a refresh-token grant when it is actually re-issuing a token.

The examples below focus on the case where **the authorization server issues refresh tokens and may rotate them**. For client credentials, replace `RefreshOperation` with acquiring a new access token while preserving the exact same synchronization, timeout, cache, and key-partitioning principles.

### 1.2. Security starts with choosing the right cache key

A token cache key must carry enough dimensions to **prevent mixing permissions across two users or two partners**. Depending on your architecture, components may include:

- Authorization server/issuer and client registration ID.
- Tenant or user/principal/account represented by the credential.
- Resource/audience, scope, or permission set associated with the access token.
- Grant type and environment (production/staging), if any cache is shared.

Never use raw access/refresh tokens as **metric label values, plaintext Redis keys, or log tags**. Use a non-sensitive credential identifier or a protected internal hash/key to distinguish entries. Never assume the entire application needs only one cache entry if multiple tenants have distinct permissions.

## 2. The “Refresh Storm” Failure Mode and Token Rotation Races

A common failure sequence:

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Request C
    participant P as Flawed token provider
    participant AS as Authorization server
    A->>P: Token T0 expired
    B->>P: Token T0 expired
    C->>P: Token T0 expired
    par Individual refreshes
        P->>AS: refresh_token=R0 (A)
        AS-->>P: access T1, refresh R1
    and
        P->>AS: refresh_token=R0 (B)
        AS-->>P: invalid_grant
    and
        P->>AS: refresh_token=R0 (C)
        AS-->>P: invalid_grant
    end
    Note over P: Multiple requests fail and may<br/>overwrite credentials if updated carelessly
```

If the authorization server enforces **reuse detection**, replaying a rotated refresh token can cause the entire token family/session to be revoked, depending on server policy. Never treat an `invalid_grant` during a race as a signal to **keep retrying the old refresh token**.

### 2.1. Desired outcome with single-flight

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Request C
    participant P as Single-flight token provider
    participant AS as Authorization server
    A->>P: getToken()
    P->>P: T0 near expiry<br/>create inFlight refresh
    P->>AS: Single refresh R0
    B->>P: getToken()
    P-->>B: Await same inFlight
    C->>P: getToken()
    P-->>C: Await same inFlight
    AS-->>P: T1 + R1
    P->>P: Save new token set;<br/>complete shared result
    P-->>A: T1
    P-->>B: T1
    P-->>C: T1
    Note over P: One refresh,<br/>three requests receive result
```

**Single-flight caps concurrent refreshes per key**, not total HTTP requests to the resource server. Once the new token arrives, 200 resource requests may still run concurrently and require their own connection pools, bulkheads/rate limits, and deadlines.

## 3. Three Error Categories Commonly Confused

| Situation | Common meaning | Action |
| --- | --- | --- |
| Access token nears `expiresAt` | Expected to expire soon | Proactively refresh early, coalesced per key |
| Resource server returns `401` + Bearer `invalid_token` | Token rejected; may be expired, revoked, or signature/claim mismatch | Per contract, consider refreshing **once** and retrying eligible safe requests |
| Resource server returns `403` / `insufficient_scope` | Missing permissions, not merely stale token | Never refresh endlessly; check scopes and authorization |
| Token endpoint returns OAuth `invalid_grant` | Refresh token invalid/expired/revoked or reuse/rotation conflict | Stop retrying the old refresh token; evaluate reauthentication |
| Token endpoint returns `invalid_client` | Invalid client authentication | Fix config/credentials; do not flood refreshes |
| Token endpoint returns `429`, `502`, `503` | Quota or transient outage | Jittered backoff, `Retry-After`, retry budget, and shared cooldown |
| Token endpoint hits connect/read timeout | Incomplete HTTP response | Refresh outcome may be unknown; never blindly resend rotated refresh token |
| Resource API returns `200` with malformed JSON | Data/decoder failure, not auth | Never refresh token simply because body parsing failed |
| User/logout/admin revokes credential | Token set is no longer permitted | Invalidate cache for that exact key; block post-revocation calls |

Distinguish **`401` from a resource server** from **HTTP `400` with JSON `invalid_grant` from the token endpoint**. They occur on **two separate HTTP calls**; a refresh failure is a client authentication error and must never be disguised as “resource returned 404” or “no data.”

### 3.1. Bearer challenges carry distinct semantics

A resource server may return:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Cache-Control: no-store
```

or:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders:write"
```

`WWW-Authenticate` may contain multiple challenges and parameters per HTTP syntax; **never rely on `body.contains("expired")`** or an unchecked `String.contains` to drive security logic. When parsing is required, use an RFC 6750/RFC 9110-compliant parser or a helper tested across partner variants. If a provider does not emit standard challenges, verify its specific contract instead of refreshing on every `401`.

## 4. Refreshing Early: Expiry, Leeway, and Jitter

Waiting until `expiresAt` to refresh creates a burst of failing requests at the exact cutoff. Normally compute a **refresh leeway**:

\[
\text{refreshIf}\quad now + \Delta \ge expiresAt
\]

Here `\Delta` is a safety buffer covering network latency, clock skew, and in-flight request duration. For example, with a 10-minute token TTL and 30-second leeway, when fewer than 30 seconds remain, new requests obtain a fresh token via single-flight.

| Parameter | Example | Boundary |
| --- | --- | --- |
| Token lifetime | 10 minutes | Server may still revoke earlier |
| Refresh leeway | 30 seconds | Must not exceed effective TTL and trigger continuous refreshes |
| Refresh request timeout | 3 seconds | Does not override caller's overall deadline |
| Failure cooldown | 1–5 seconds by error kind | Prevents retry floods during token-server outages |
| Jitter | A few seconds per credential entry | Spreads refreshes across multiple instances |

**Never treat a client-decoded JWT expiry as the sole source of trust.** Clients can use `expires_in`/trusted metadata from the authorization server for scheduling; the resource server remains responsible for validating signatures, issuer, audience, scope, and revocation state. Clients must also enforce TLS, hostname verification, and secure credential storage.

### 4.1. Proactive refresh vs. lazy refresh

- **Lazy/on-demand:** when a request arrives and the token nears expiry, one caller triggers the refresh while others wait. No extra scheduler is required.
- **Proactive/scheduled:** the token provider refreshes ahead of expiry even without inbound traffic; useful for latency-sensitive paths, but needs **one shared scheduler**, jitter, and stop-on-shutdown.
- **Hybrid:** background refresh near expiry, with request-time single-flight and sensible fallback if background refresh has not finished.

Never create a new `ScheduledExecutorService` per request just to “schedule a refresh in 30 seconds,” and never schedule the same credential repeatedly on every method call. For low traffic, lazy refresh is usually simpler.

## 5. Invariants of a Reliable Token Coordinator

A coordinator managing **one credential key** should preserve:

1. At most **one refresh in flight** within the process/coordinator scope.
2. If the cached token is still “fresh” enough, return the cache; never call the token endpoint.
3. Multiple callers wait on **the same refresh work**, yet each caller receives its **own dependent future** so cancelling one waiter never cancels the refresh for others.
4. Never hold a `synchronized` lock while performing HTTP I/O, waiting on responses, parsing JSON, or invoking caller callbacks.
5. On success: validate the new token set, update the cache **atomically**, then complete waiters.
6. On failure: complete waiters exceptionally, clear `inFlight`, apply cooldown/backoff; never leave a failed future stuck forever.
7. Upon receiving `401`: if the request used an **old** token while the cache already holds a **new** token, return the new token without refreshing a second time.
8. Never serve an expired access token when refresh fails, unless the contract explicitly provides for a specific grace mechanism.
9. Refresh-token rotation must be updated/persisted **before publishing the new token** to other requests, per the system's durability requirements.
10. One in-JVM coordinator does not replace distributed locking and compare-and-swap across multiple processes.

```mermaid
flowchart TD
    A["Request needs access token"] --> B{"Cache still fresh<br/>for this key?"}
    B -->|Yes| C["Return cached access token"]
    B -->|No| D{"inFlight refresh active?"}
    D -->|Yes| E["Await shared refresh<br/>via private dependent future"]
    D -->|No| F{"In cooldown<br/>or reauth required?"}
    F -->|Yes| G["Fail fast with classification"]
    F -->|No| H["Register single inFlight<br/>inside critical section"]
    H --> I["Call token endpoint<br/>outside lock"]
    I --> J{"Refresh succeeded?"}
    J -->|Yes| K["Validate, save rotated token,<br/>atomic cache update"]
    J -->|No| L["Record failure/cooldown,<br/>do not serve stale token"]
    K --> M["Complete inFlight;<br/>wake waiters"]
    L --> M
    E --> M
```

## 6. Anti-Pattern: Uncoordinated Refresh Inside an Interceptor

```java
// ANTI-PATTERN (simplified): every request refreshes when it sees expiry.
String tokenForRequest() {
    if (cachedToken.isExpiringSoon()) {
        TokenSet fresh = tokenEndpoint.refresh(cachedToken.refreshToken());
        cachedToken = fresh;
    }
    return cachedToken.accessToken();
}
```

Multiple threads can all pass `isExpiringSoon()` before any thread updates `cachedToken`, concurrently submitting the same old refresh token. `volatile cachedToken` provides only visibility and atomic reference assignment; **it does not make “check → refresh → update” atomic**.

Another anti-pattern:

```java
// Also undesirable: holding a lock across a blocking HTTP network call.
synchronized String tokenForRequest() {
    if (expiring()) {
        cachedToken = httpRefreshBlocking(); // May block for seconds.
    }
    return cachedToken.accessToken();
}
```

This prevents duplicate refreshes **within one process**, yet every caller blocks on the monitor for as long as the token endpoint is slow. On event-loop or callback threads, it can cause thread starvation; if a refresh callback re-enters the same state, it can even deadlock by design. Separate **deciding who refreshes under a brief lock** from **asynchronous I/O outside the lock**.

## 7. Java 17: Asynchronous Single-Flight Token Provider

The following example implements a **per-credential-key coordinator within one JVM**, featuring:

- Caching access token and refresh token in an immutable snapshot.
- Proactive early refresh before expiry.
- One internal `CompletableFuture<TokenState>` acting as single-flight.
- Callers receiving a **dependent future containing only the access token**, never exposing the refresh token.
- `recoverAfterInvalidToken(...)` preventing concurrent requests from triggering a second refresh after `401`.
- Short cooldown on refresh failures to prevent hammering the token endpoint.

**Limitations:** this example is **in-memory** and does not ensure durability of refresh-token rotation across pods or restarts. Versioned persistence must be placed inside `RefreshOperation`/a dedicated repository before completing successfully.

### 7.1. Immutable snapshot

```java
import java.time.Instant;
import java.util.Objects;

public record TokenState(
        String accessToken,
        String refreshToken,
        Instant expiresAt) {

    public TokenState {
        if (accessToken == null || accessToken.isBlank()
                || refreshToken == null || refreshToken.isBlank()) {
            throw new IllegalArgumentException(
                "Token credentials must be present");
        }
        Objects.requireNonNull(expiresAt, "expiresAt");
    }
}
```

The tuple **access token + refresh token + expiry** is replaced atomically under the lock; never update three independent mutable fields where a request could observe a new access token paired with an old refresh token. For an authorization server that **omits a new refresh token** on a valid exchange, `RefreshOperation` must apply server policy: keep the old token only when the contract permits; if the server rotates, **always persist the new value**.

### 7.2. Complete single-process coordinator

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.CompletionStage;

public final class SingleFlightTokenProvider {
    @FunctionalInterface
    public interface RefreshOperation {
        // Must return a valid token set and persist rotation
        // per durability policy BEFORE completing successfully.
        CompletionStage<TokenState> exchange(TokenState previous);
    }

    private final Object monitor = new Object();
    private final RefreshOperation refresh;
    private final Clock clock;
    private final Duration leeway;
    private final Duration failureCooldown;

    private TokenState current;
    private CompletableFuture<TokenState> inFlight;
    private Throwable lastFailure;
    private Instant retryNotBefore = Instant.MIN;

    public SingleFlightTokenProvider(
            TokenState initial,
            RefreshOperation refresh,
            Clock clock,
            Duration leeway,
            Duration failureCooldown) {
        this.current = Objects.requireNonNull(initial);
        this.refresh = Objects.requireNonNull(refresh);
        this.clock = Objects.requireNonNull(clock);
        this.leeway = Objects.requireNonNull(leeway);
        this.failureCooldown =
            Objects.requireNonNull(failureCooldown);
        if (leeway.isNegative()
                || failureCooldown.isNegative()) {
            throw new IllegalArgumentException("Negative durations");
        }
    }

    /** Used before sending a request to the resource server. */
    public CompletableFuture<String> accessToken() {
        return obtain(false, null);
    }

    /** Used after the resource server rejects an old token. */
    public CompletableFuture<String> recoverAfterInvalidToken(
            String rejectedAccessToken) {
        Objects.requireNonNull(rejectedAccessToken);
        return obtain(true, rejectedAccessToken);
    }

    private CompletableFuture<String> obtain(
            boolean after401, String rejectedToken) {
        CompletableFuture<TokenState> shared;
        TokenState basis;

        synchronized (monitor) {
            TokenState snapshot = current;
            Instant now = clock.instant();

            if (after401) {
                // If another thread already rotated T0 -> T1, reuse T1.
                if (!snapshot.accessToken().equals(rejectedToken)
                        && snapshot.expiresAt().isAfter(now)) {
                    return CompletableFuture.completedFuture(
                        snapshot.accessToken());
                }
            } else if (snapshot.expiresAt()
                    .isAfter(now.plus(leeway))) {
                return CompletableFuture.completedFuture(
                    snapshot.accessToken());
            }

            if (inFlight != null) {
                // Cancelling ONE caller's future does not cancel shared work.
                return inFlight.thenApply(TokenState::accessToken);
            }

            if (now.isBefore(retryNotBefore)) {
                return CompletableFuture.failedFuture(
                    new IllegalStateException(
                        "Token refresh is in cooldown",
                        lastFailure));
            }

            shared = new CompletableFuture<>();
            inFlight = shared;
            basis = snapshot;
        }

        // Never call the token endpoint while holding the monitor.
        try {
            CompletionStage<TokenState> remote =
                Objects.requireNonNull(refresh.exchange(basis));
            remote.whenComplete((fresh, failure) ->
                finishRefresh(shared, fresh, failure));
        } catch (RuntimeException failure) {
            finishRefresh(shared, null, failure);
        }
        return shared.thenApply(TokenState::accessToken);
    }

    private void finishRefresh(
            CompletableFuture<TokenState> shared,
            TokenState fresh,
            Throwable failure) {
        Throwable cause = unwrap(failure);
        if (cause == null &&
                (fresh == null || !fresh.expiresAt()
                    .isAfter(clock.instant().plus(leeway)))) {
            cause = new IllegalStateException(
                "Token response has insufficient lifetime");
        }

        synchronized (monitor) {
            if (cause == null) {
                current = fresh;
                lastFailure = null;
                retryNotBefore = Instant.MIN;
            } else {
                lastFailure = cause;
                retryNotBefore = clock.instant().plus(failureCooldown);
            }
            if (inFlight == shared) {
                inFlight = null;
            }
        }

        // Complete OUTSIDE monitor: caller callbacks may run immediately.
        if (cause == null) {
            shared.complete(fresh);
        } else {
            shared.completeExceptionally(cause);
        }
    }

    private static Throwable unwrap(Throwable failure) {
        Throwable current = failure;
        while (current instanceof CompletionException
                && current.getCause() != null) {
            current = current.getCause();
        }
        return current;
    }
}
```

**Concurrency key points:** one thread registers `inFlight` under the monitor; other threads enter the monitor and obtain dependent futures. The refresh request runs **after leaving the critical section**. On success, the snapshot updates before the shared future completes; callers receive the new access token. Because callers do not hold `inFlight` directly, invoking `tokenFuture.cancel(true)` on one request **does not cancel the shared refresh serving other requests**.

### 7.3. Boundaries not yet covered by sample code

1. **Each provider instance manages a single credential key**. Multi-user/multi-tenant services need a partitioned registry with safe TTL/eviction; never mix two refresh tokens in one bean.
2. `failureCooldown` only pauses temporarily. For `invalid_grant`, transition to **permanent reauthentication required** or invalidate the entry per policy; never retry the same refresh token forever after every cooldown.
3. `refresh.exchange(...)` is an abstraction that must call the HTTP token endpoint, parse JSON, handle retries/timeouts, and **persist rotation if applicable**. It must never log secrets and must never recurse through the resource client's auth filter.
4. The example assumes tokens always have a refresh token, not pure `client_credentials`; for that grant, use a dedicated access-token acquisition provider.
5. `Clock` enables unit testing with a fake clock; time comparisons and leeway still must account for authorization server clock skew/JWT TTLs.
6. A shared refresh may keep running after waiting requests time out. That can make sense to serve other callers, yet the refresh itself needs a **dedicated deadline/timeout** so `inFlight` never hangs forever.
7. A token endpoint might return an identical access token string (server-dependent); a resource request must retry at most **once** after one refresh attempt rather than depending on whether the token string changed.
8. In-memory snapshots are **insufficient** for refresh-token rotation across restarts or multiple pods; choose ownership and persistence before deployment.

## 8. Refresh Endpoint: Separate HTTP Client, Form-Encoded Body, and Error Handling

For an OAuth 2.0 refresh token grant, the request typically looks like:

```http
POST /oauth2/token HTTP/1.1
Host: auth.partner.example
Authorization: Basic <client-credentials-redacted>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=refresh_token&refresh_token=<url-encoded-secret>
```

**Send requests only over HTTPS with verified hostname and trust chain.** Never put the refresh token in the URL query; never log the `Authorization` header or form body of the token endpoint. An authorization server may require `client_secret_basic`, `private_key_jwt`, mTLS, public-client PKCE, or another client authentication method—match the actual registration instead of forcing Basic everywhere.

### 8.1. Refresh client example with JDK HttpClient

The snippet below illustrates form encoding, OAuth 2.0 Basic client auth by convention, and timeouts. Token JSON must be parsed with a JSON library—**never use regex on raw bodies**.

```java
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Base64;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

public final class RefreshHttpTransport {
    private final HttpClient tokenHttpClient;
    private final URI tokenEndpoint;
    private final String clientId;
    private final String clientSecret;

    public RefreshHttpTransport(
            HttpClient tokenHttpClient, URI tokenEndpoint,
            String clientId, String clientSecret) {
        if (!"https".equalsIgnoreCase(tokenEndpoint.getScheme())) {
            throw new IllegalArgumentException(
                "Token endpoint must use HTTPS");
        }
        this.tokenHttpClient = tokenHttpClient;
        this.tokenEndpoint = tokenEndpoint;
        this.clientId = clientId;
        this.clientSecret = clientSecret;
    }

    public CompletableFuture<HttpResponse<String>> exchange(
            String refreshToken) {
        String form = "grant_type=refresh_token&refresh_token="
            + encode(refreshToken);
        String basic = encode(clientId) + ":" + encode(clientSecret);
        String authorization = "Basic "
            + Base64.getEncoder().encodeToString(
                basic.getBytes(StandardCharsets.UTF_8));

        HttpRequest request = HttpRequest.newBuilder(tokenEndpoint)
            .timeout(Duration.ofSeconds(3))
            .header("Content-Type",
                "application/x-www-form-urlencoded")
            .header("Accept", "application/json")
            .header("Authorization", authorization)
            .POST(HttpRequest.BodyPublishers.ofString(form))
            .build();

        return tokenHttpClient.sendAsync(
            request, HttpResponse.BodyHandlers.ofString());
    }

    private static String encode(String value) {
        return URLEncoder.encode(value, StandardCharsets.UTF_8);
    }
}
```

In this example, `encode` is also applied to client ID/secret before Basic encoding per RFC 6749's `client_secret_basic` convention. For token endpoints requiring a different authentication method, **do not** use this code verbatim. The `HttpClient` for the token endpoint should be a configured/reused instance **without the resource provider's auth interceptor attached**, avoiding infinite recursion.

### 8.2. Processing token responses and rotation

Illustrative success response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<new-access-token>",
  "token_type": "Bearer",
  "expires_in": 600,
  "refresh_token": "<new-refresh-token-if-rotated>"
}
```

The parser/`RefreshOperation` must:

1. Require **valid status and `Content-Type`**; never treat any HTTP `200` as valid token JSON.
2. Validate non-blank `access_token`, `token_type` matching Bearer, and contract-compliant `expires_in`; compute `expiresAt` from a controlled clock and leeway.
3. If a new `refresh_token` is present, **atomically replace** the old refresh token. If absent, retain the old token **only if server rules permit**.
4. With a persistent store, encrypt credentials at rest; write the rotated token with version/fencing before signaling success.
5. On HTTP `400` + `invalid_grant`, mark the credential as needing remediation/reauthorization; never retry the old `refresh_token` indefinitely.
6. On `429`/`503`, apply shared cooldown/backoff and `Retry-After` within deadline; never let 200 waiting callers fire 200 retries.
7. Bound response/error body sizes, apply redaction, and limit retention; `BodyHandlers.ofString()` **lacks a size cap**, so production must enforce one.
8. If a timeout occurs after the authorization server **already rotated** but before the client received the new token, the client may **lose its valid refresh token**. This is an indeterminate state needing provider-specific recovery/reauthorization—never “just keep retrying R0 until it works.”

**Note:** Access tokens and refresh tokens are **secrets**; even the sample response above uses placeholders. Never enable `FULL` HTTP body logging on the token endpoint.

### 8.3. Parsing token responses with strict validation

This Jackson example illustrates the **success response** path after transport checks confirm HTTP `200`, bounded body size, and valid `Content-Type`. Enable `retainOldRefreshToken` only when the authorization server permits reusing the refresh token if omitted; when the server requires rotation, require the new field.

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.time.Clock;
import java.time.Instant;

public final class OAuthTokenParser {
    private final ObjectMapper mapper = new ObjectMapper();

    public TokenState parseSuccess(
            String body, TokenState previous, Clock clock,
            boolean retainOldRefreshToken) throws IOException {
        // Caller must enforce a size cap before passing body here.
        JsonNode root = mapper.readTree(body);
        if (root == null || !root.isObject()) {
            throw new IOException("Invalid token response shape");
        }

        JsonNode access = root.path("access_token");
        JsonNode type = root.path("token_type");
        JsonNode ttl = root.path("expires_in");
        if (!access.isTextual() || access.asText().isBlank()
                || !type.isTextual()
                || !"Bearer".equalsIgnoreCase(type.asText())
                || !ttl.isIntegralNumber()
                || !ttl.canConvertToLong()
                || ttl.longValue() <= 0) {
            throw new IOException(
                "Token response missing required fields");
        }

        JsonNode rotated = root.path("refresh_token");
        String refreshToken;
        if (rotated.isTextual() && !rotated.asText().isBlank()) {
            refreshToken = rotated.asText();
        } else if (retainOldRefreshToken) {
            refreshToken = previous.refreshToken();
        } else {
            throw new IOException(
                "Expected rotated refresh token but none returned");
        }

        Instant expiresAt = clock.instant()
            .plusSeconds(ttl.longValue());
        return new TokenState(
            access.asText(), refreshToken, expiresAt);
    }
}
```

In OAuth, `expires_in` is lifetime in seconds. In production, enforce a **sensible TTL ceiling** and guard against values that cannot fit into `Instant`, avoiding overflow or absurd drift. If a contract omits `expires_in`, use another agreed expiry mechanism; never assume infinite lifetime.

Error responses from the token endpoint must go to a **dedicated OAuth error parser**, never into `parseSuccess` only to throw a generic “JSON missing fields.” Specifically, `invalid_grant` and `invalid_client` differ fundamentally from `429/503` in recoverability.

## 9. When Hundreds of Resource Requests Receive 401 Together

Proactive expiry reduces errors but cannot eliminate `401` completely. Tokens can be revoked early or resource servers can differ in clock/policy. A typical scenario:

1. Requests A, B, and C all pull access token `T0` from cache and send resource GETs.
2. The resource server returns `401 invalid_token` to all three.
3. A enters `recoverAfterInvalidToken(T0)` and starts refreshing.
4. B and C enter concurrently and await **inFlight** without starting separate refreshes.
5. Authorization server returns `T1`; A/B/C may retry **at most once** (when GET/contract permits).
6. Request D arrives later still holding `T0`, while the provider already holds `T1`: `recoverAfterInvalidToken(T0)` immediately returns `T1` **without refreshing again**.

```mermaid
sequenceDiagram
    participant A as Request A (T0)
    participant B as Request B (T0)
    participant C as Request C (T0)
    participant P as Token provider
    participant AS as Authorization server
    A-->>P: 401 invalid_token for T0
    P->>AS: Single refresh R0
    B-->>P: 401 invalid_token for T0
    Note over P: B waits on inFlight
    AS-->>P: Access T1 + Refresh R1
    P-->>A: T1
    P-->>B: T1
    C-->>P: 401 invalid_token for T0 (arrives late)
    P-->>C: T1 from cache, no refresh
```

**Never refresh unconditionally on every `401`.** Depending on the contract, a `401` can mean a missing header, wrong audience, invalid signature, wrong client credentials, or how the resource server builds challenges. Refreshing helps only when there is evidence the old token needs replacing and the request is safe to retry.

### 9.1. JDK HttpClient example retrying one GET after `invalid_token`

This adapter issues at most **two network attempts** to the resource endpoint: one initial GET, and one GET after refreshing/reusing a new token when the contract-defined challenge appears.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

public final class BearerGetGateway {
    private final HttpClient resourceHttp;
    private final SingleFlightTokenProvider provider;

    public BearerGetGateway(
            HttpClient resourceHttp,
            SingleFlightTokenProvider provider) {
        this.resourceHttp = resourceHttp;
        this.provider = provider;
    }

    public CompletableFuture<HttpResponse<String>> get(URI approvedUri) {
        return provider.accessToken().thenCompose(oldToken ->
            send(approvedUri, oldToken).thenCompose(first -> {
                if (!hasExpectedInvalidTokenChallenge(first)) {
                    return CompletableFuture.completedFuture(first);
                }
                // Retry at most once; if 401 again, return 401,
                // NEVER call get() or recover recursively.
                return provider.recoverAfterInvalidToken(oldToken)
                    .thenCompose(newToken ->
                        send(approvedUri, newToken));
            }));
    }

    private CompletableFuture<HttpResponse<String>> send(
            URI uri, String accessToken) {
        HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(4))
            .header("Authorization", "Bearer " + accessToken)
            .header("Accept", "application/json")
            .GET()
            .build();
        return resourceHttp.sendAsync(
            request, HttpResponse.BodyHandlers.ofString());
    }

    private static boolean hasExpectedInvalidTokenChallenge(
            HttpResponse<?> response) {
        if (response.statusCode() != 401) {
            return false;
        }
        // Illustrates FIXED CONTRACT for test:
        // Real RFC challenges may include realm/scope/parameters.
        return response.headers()
            .allValues("WWW-Authenticate").stream()
            .anyMatch(value -> value.trim().equalsIgnoreCase(
                "Bearer error=\"invalid_token\""));
    }
}
```

**Limitations and preconditions:**

- `hasExpectedInvalidTokenChallenge` recognizes **only one exact challenge shape for illustration**. Production must use a complete Bearer challenge parser tested across attributes/challenges, or a verified error contract. Never use `String.contains("expired")` on the error body.
- `resourceHttp` must be configured **not to follow automatic redirects to untrusted origins**, because Bearer headers must not cross to wrong hosts. E.g., build with `HttpClient.newBuilder().followRedirects(HttpClient.Redirect.NEVER).build()`.
- `approvedUri` must come from an allowlisted base URL and safe URI builder; never send Bearer tokens to arbitrary user-supplied URIs (SSRF/credential exfiltration).
- `BodyHandlers.ofString` suits only small responses; production must bound both success and error response sizes and validate JSON schemas.
- The example retries **GET only**, not arbitrary POST/PATCH methods. Side-effecting writes require idempotency and body-replayability contracts before retrying.
- HTTP `403`, `429`, and `503` do not trigger token refreshes. Never create infinite “refresh → retry → refresh” loops.
- Resource requests and token refreshes have separate timeouts; add an **overall deadline** so refresh + retry stays within SLA.

## 10. Multiple Pods/Instances: In-JVM Single-Flight Is Not Enough

Every Spring Boot pod has its own in-memory `SingleFlightTokenProvider`. If 10 pods share refresh token `R0`, all 10 may detect expiry simultaneously and each fire **one refresh**, totaling **10 refresh requests**. Under token rotation, that remains a dangerous race.

```mermaid
flowchart TD
    A["Pod A: token near expiry"] --> L["Distributed coordinator<br/>lock/lease + fencing"]
    B["Pod B: token near expiry"] --> L
    C["Pod C: token near expiry"] --> L
    L --> D{"Who holds valid ownership?"}
    D -->|One leader| E["Read token set + version<br/>from authoritative store"]
    E --> F["Refresh token endpoint"]
    F --> G["Persist rotated token<br/>and bump version atomically"]
    G --> H["Pods reload updated state"]
    D -->|Other pods| I["Wait/re-read store<br/>within deadline"]
    I --> H
```

### 10.1. Safer distributed coordination workflow

1. Define the **credential key** by tenant/client/audience/scope so locks do not contend across unrelated identities.
2. A pod noticing expiry re-checks the shared cache/store to see if a newer version already exists.
3. The pod acquires a **distributed lease/lock** with a fencing token or matching compare-and-swap mechanism.
4. Once holding the lock, **re-read** the token set + version: another pod may have refreshed right before the lock was granted.
5. Only the valid owner sends the refresh request with the current refresh token.
6. When the authorization server returns a rotated refresh token, the owner **persists the encrypted new token + expiry + version atomically** before signaling pods to use the new access token.
7. Other pods wait with bounds or reload once the version bumps; never fire parallel refreshes while an active owner exists.
8. If the lock owner crashes or times out, rely on lease expiry/fencing and an **unknown outcome** policy to decide recovery—never blindly replay `R0`.

### 10.2. CAS is necessary but insufficient alone

Example store with optimistic versioning:

```sql
UPDATE oauth_credentials
SET access_token_ciphertext = :new_access,
    refresh_token_ciphertext = :new_refresh,
    expires_at = :new_expiry,
    version = version + 1
WHERE credential_key = :key
  AND version = :expected_version;
```

If updated rows equal `0`, the version changed: the actor must not overwrite the newer token set. However, **CAS at write time does not prevent two pods from having already sent `R0` concurrently to the authorization server**. At that point, the refresh token may already be rotated/revoked. Therefore control **who may call the token endpoint before sending**, and use CAS/fencing to guard the write afterward.

### 10.3. Lease expiration and crashes after rotation are hard problems

An owner may:

- Call the authorization server, which **already rotated R0 → R1**.
- Time out or crash **before writing R1** into the shared store.
- Another pod acquires a new lease while the shared store still holds only `R0`.

No local `synchronized`, Redis lock, or DB CAS can automatically undo the authorization server's rotation. Prepare a **recovery contract**: check whether the provider supports an overlap/grace period, idempotent refresh, or refresh-token reuse recovery; whether reauthorization, credential re-issuance, or session status lookup is permitted.

**Never promise “exactly-once refresh across a distributed system” solely from a TTL lock.** Network timeouts can leave indeterminate state at the authorization server. Pick sensible timeouts, lease renewals, and fencing, monitor rotation failures, and document operational recovery steps.

### 10.4. Tenant isolation, encryption, and persistence

- Store refresh tokens in a secret store/database with **encryption at rest**, restricted access, and auditing.
- Never place plaintext refresh tokens in Redis keys, logs, error messages, tracing spans, or correlation IDs.
- Include principal/tenant/client registration/issuer/audience/scope as appropriate in the key identifier.
- Never share an admin access token cache with regular user tokens; never let tenant A's credentials be read from tenant B's registry.
- On user logout/revocation, **invalidate both the shared store and local caches**; an old TTL is never an excuse to keep sending a revoked token.
- Define ownership during scale-downs/rolling deploys and when two app versions handle different token formats.

## 11. Refresh Failures: Cooldowns, Retries, and “Never Flood the Token Endpoint”

An overloaded authorization server may return `429` or `503`. If every caller immediately retries after the first failure, single-flight coalesces only **concurrent calls**, without curbing **back-to-back refresh waves**.

For example: refresh A fails after 20 ms and clears `inFlight`; 200 waiting requests receive the error and immediately retry at the service layer. Without a cooldown, waves of refreshes fire continuously.

### 11.1. Minimum policy for the refresh owner

| Error category | Recommended policy |
| --- | --- |
| `invalid_grant` | Never retry the same refresh token; mark as needing reauthentication/reconciliation |
| `invalid_client` | Stop refreshes for the invalid credential; alert on config/secret |
| `HTTP 429 + Retry-After` | Honor server-requested delay; fail fast if past deadline |
| `HTTP 503` | Bounded retry with jitter/budget or shared cooldown |
| Timeout unsure whether server rotated token | More conservative than GET retries; follow authorization server policy |
| Malformed JSON token response | Contract/parser bug; never retry continuously |
| TLS certificate/hostname mismatch | Configuration fault; never bypass TLS checks or flood retries |
| Caller cancelled | Do not start a new resource retry; shared refresh may still serve other callers |

In the `SingleFlightTokenProvider` sample, `failureCooldown` is a simple shared block per credential key. Production should tailor behavior by error category, support a **reauth required** state, apply exponential backoff with jitter, max attempts, token-endpoint rate limits, and circuit breakers across keys.

### 11.2. Be careful with Retry-After

`Retry-After` may carry seconds or an HTTP-date:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 10
```

```http
HTTP/1.1 503 Service Unavailable
Retry-After: Fri, 30 Nov 2035 12:00:00 GMT
```

Treat this server-supplied header as untrusted input to validate and cap against clock/duration limits. If the refresh endpoint requests waiting 10 seconds while the caller has only 2 seconds left, **never** shorten the delay to 2 seconds to retry early; fail cleanly without a token so later operations follow policy.

Never conflate HTTP `429` from the token endpoint with `429` from the resource API; they govern different quotas and behaviors. Metrics should clearly separate `dependency=authorization-server` from `dependency=orders-api`.

### 11.3. Never nest retries

If the token HTTP transport automatically retries three times, `RefreshOperation` retries three times, and the outer service calls `provider.accessToken()` three times, one credential can trigger far more refresh requests than intended. Assign **one retry owner for refreshes**, bound attempts, overall deadlines, and budgets, and audit default retry settings in SDKs/Feign/OkHttp/gateways.

## 12. Spring WebClient: Injecting Bearer Tokens via Non-Blocking Filter

In Spring WebFlux, you can inject `SingleFlightTokenProvider` into an `ExchangeFilterFunction` so each request awaits a valid access token via `Mono.fromFuture(...)`. This handles **pre-request token attachment**, not automatic retries after `401`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.reactive.function.client.ClientRequest;
import org.springframework.web.reactive.function.client.ExchangeFilterFunction;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

@Configuration(proxyBeanMethods = false)
public class PartnerWebClientAuthentication {
    @Bean("partnerResourceWebClient")
    WebClient partnerResourceWebClient(
            WebClient.Builder builder,
            SingleFlightTokenProvider provider) {

        ExchangeFilterFunction bearerFilter = (request, next) ->
            Mono.fromFuture(provider.accessToken())
                .flatMap(accessToken -> {
                    ClientRequest authenticated =
                        ClientRequest.from(request)
                            .headers(headers ->
                                headers.setBearerAuth(accessToken))
                            .build();
                    return next.exchange(authenticated);
                });

        return builder
            .baseUrl("https://api.partner.example")
            .filter(bearerFilter)
            .build();
    }
}
```

Benefits: never calls `block()` on the event loop during refresh; callers share in-flight work and only their own request contexts receive the needed access token. Keep in mind:

1. The token endpoint **must use a separate transport/HTTP client bypassing this `bearerFilter`**. Otherwise `refresh.exchange` calls the filter and waits on itself, causing deadlock/recursion.
2. Never attach a global default `Authorization` header holding a mutable token. The filter sets `Authorization` per **request and credential key**.
3. For multiple tenants, look up the provider matching the authenticated caller context; the single bean above fits **one credential key/partner**.
4. Never attach an unfiltered `retryWhen` after `retrieve` that accidentally retries `401`/`403`/`invalid_grant` or side-effecting POSTs.
5. When `401` retries are needed, handle them **in the adapter of replayable operations**: inspect the challenge, release response/body buffers properly, invoke `recoverAfterInvalidToken`, and replay **at most once** within deadline.
6. `Mono.fromFuture` may cancel its wrapper future on downstream cancellation; the provider returns **dependent futures**, so one caller does not directly cancel the shared single-flight refresh.

### 12.1. Integrating WebClient with refresh after 401

Not every request is replayable: one-shot multipart streams, payment POSTs, or mutating PATCHes require dedicated contracts. Below is an **outline for GET**, not a filter for every method:

```text
GET resource with token T0
    |
    +-- 200/other 4xx/5xx: classify response normally
    |
    +-- 401 invalid_token per contract:
          provider.recoverAfterInvalidToken(T0)
              |
              +-- use T1 (possibly cached from another request's refresh)
              +-- replay GET at most once
              +-- second 401: return error, DO NOT recurse refreshes
```

With WebClient's `exchangeToMono` or `ClientResponse`, consume or release the error body per API rules before discarding the response and opening a second attempt. Never hold the previous attempt's response/`DataBuffer` open while starting the second attempt; avoid leaks and enforce body limits.

## 13. RestClient and OpenFeign: Blocking Callers Also Need Single-Flight

`RestClient`, `RestTemplate`, and synchronous Feign process requests on blocking threads. The token cache must still be **shared across requests**; never create a new provider/lock inside a per-request interceptor, or single-flight loses all effect.

### 13.1. RestClient: acquire token, then pass via per-request header

In an imperative service running on managed threads/executors:

```java
import java.util.concurrent.TimeUnit;

public OrderDto getOrderBlocking(String id) throws Exception {
    String token;
    try {
        token = tokenProvider.accessToken()
            .get(2, TimeUnit.SECONDS);
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        throw ex;
    }

    return partnerRestClient.get()
        .uri("/v1/orders/{id}", id)
        .headers(headers -> headers.setBearerAuth(token))
        .retrieve()
        .body(OrderDto.class);
}
```

`tokenProvider` and `partnerRestClient` are shared beans scoped to the credential/partner; `OrderDto` is an application DTO. This is an illustrative method; production error handling must also cover `TimeoutException`, `ExecutionException`, HTTP status mapping, overall deadlines, and cancellation policies. `get(2, SECONDS)` **bounds only the caller waiting on the future**, not the underlying refresh HTTP I/O; the refresh HTTP call still needs its own timeout.

Never use this blocking call on a Reactor Netty event loop. For reactive WebClient, use `Mono.fromFuture(...)` as shown earlier. Never mutate a shared `RestClient.Builder` to swap global `Authorization` while concurrent threads call the API.

### 13.2. OpenFeign: never refresh independently in every RequestInterceptor

Feign's `RequestInterceptor` is the common hook for attaching tokens, yet `apply(RequestTemplate)` is a synchronous callback. If every thread entering the interceptor calls `tokenEndpoint.refresh()`, a refresh storm ensues. If the interceptor needs a fresh token, delegate to the **shared coordinator** rather than creating its own HTTP client or refresh cache.

Keep in mind:

- Waiting on `CompletableFuture` inside the interceptor is **blocking**, requiring bounded workers/timeouts and proper interruption handling.
- `ErrorDecoder` classifies `401`, `403`, `429`, and `503` per contract; **never** loop unlimited refreshes + retries inside `decode(...)`.
- Feign `Retryer` and SDK/gateways may already retry; inventory total attempts.
- After `401`, replay only if method/body/idempotency permit and `Authorization` updates accurately.

### 13.3. Spring Security OAuth2AuthorizedClientManager

In apps using Spring Security OAuth2 Client, `OAuth2AuthorizedClientManager` and built-in providers handle parts of the access/refresh token lifecycle per authorized-client registration and principal. When using the framework, **verify actual behavior and repository/service behavior** instead of rewriting the full token protocol.

**Do not blindly assume the framework guarantees single-flight across the JVM or multiple pods.** Verify against your exact version, authorized-client storage, and concurrency tests: do concurrent threads/pods refreshing one authorized client submit the old refresh token in parallel; does refresh-token rotation persist atomically; on `invalid_grant`, is the authorized client properly evicted/invalidated?

If the framework already satisfies your coordination needs, do not build a second coordinator with conflicting state. If gaps remain, add coordination at the exact storage/lock boundary and test it.

## 14. Deadlines, Cancellation, and How Long a Caller May Wait

A caller needs a valid token while the authorization server is slow. Three independent clocks apply:

| Clock | Scope | Example |
| --- | --- | --- |
| **Token refresh HTTP timeout** | Single token-endpoint call | 3 seconds |
| **Caller wait timeout** | Single request waiting on shared refresh | 1 second |
| **Overall business deadline** | Token acquisition + resource API + retry/backoff | 5 seconds |

A request with a 1-second overall deadline **should not wait 3 seconds on a refresh** before even starting its GET. Conversely, when caller A hits its deadline and cancels its dependent future, caller B may still need the running refresh; never let A **cancel the shared `inFlight`** serving B.

### 14.1. Who owns cancellation?

```mermaid
flowchart TD
    A["Caller A (1s deadline)"] --> FA["Dependent future A"]
    B["Caller B (5s deadline)"] --> FB["Dependent future B"]
    FA --> S["Shared refresh future<br/>owned by token provider"]
    FB --> S
    S --> H["Token HTTP exchange<br/>owned by provider"]
    A -. "Cancel A only" .-> FA
    C["Provider lifecycle/shutdown"] -. "Cancel/close per policy" .-> H
```

In `SingleFlightTokenProvider` from section 7, each caller gets a future via `inFlight.thenApply(...)`. Cancelling A's future **does not cancel `inFlight`**. Still, caller cancellation does not stop underlying HTTP I/O by itself; the provider must manage timeouts, connections, lifecycle, and recovery when the token endpoint already rotated before losing the response.

### 14.2. Bound queues waiting for tokens

Single-flight reduces refresh HTTP requests to one, yet 100,000 resource requests queuing for that token can still pin futures, request contexts, memory, and open connections. Admission control should:

- Bound **in-flight logical operations** and request queues.
- Reject/throttle when the downstream auth server is out rather than queuing indefinitely.
- Stop waiting when the caller cancels or hits its deadline; never send resource calls nobody is waiting for.
- Never wait on tokens with `CompletableFuture.join()` on an event-loop thread.
- Separate token-endpoint pools/timeouts/limits from resource-endpoint pools when isolation is needed to prevent pool-exhaustion deadlocks.

## 15. Refresh Success Does Not Mean the Old Request Is Safe to Replay

Even once a new token is obtained, **HTTP method/body and business state** determine whether the request can be resent:

| Method/situation | Resend after `401 invalid_token`? | Conditions |
| --- | --- | --- |
| Pure read GET | Often **once** | Right URI/authorization, remaining deadline and quota |
| HEAD | May once | Partner allows and new token available |
| PUT with stable representation | Possibly per contract | Preserve `If-Match`/ETag; never overwrite newer data |
| DELETE | Requires contract | Was the previous attempt processed? Never assume |
| Order/payment POST | **Not by default** | Server-supported idempotency key, or reconcile |
| Increment-style mutating PATCH | **Not by default** | Deduplication and replayable body |
| Multipart upload from one-shot stream | Cannot blindly replay | Reproducible byte source and contract required |
| Caller cancelled/deadline expired | No | Never start a new resource attempt |

In standard HTTP resource servers, `401` usually means the protected operation was rejected before execution; however, **never treat that as an absolute guarantee of zero side effects**, especially across proxies/gateways or non-standard APIs. If a POST's response is lost before the caller sees status, that is an **unknown remote outcome** requiring idempotency/reconciliation.

### 15.1. Access token retries differ from resource API retries

Two separate retry budgets apply:

- **Refresh budget:** max allowed calls to the token endpoint, shared per credential, never replaying an old refresh token after a rotation conflict.
- **Resource retry budget:** max attempts permitted to the resource endpoint for one logical operation, factoring in method/body/deadline.

Never stack Feign `Retryer`, WebClient `retryWhen`, and gateway 401 retries together: one resource operation can multiply outbound attempts while multiplying refresh attempts underneath. Pick one retry owner and measure actual network attempts at both the token endpoint and the resource endpoint.

## 16. Failure States Should Remain Explicit

| Internal failure kind | Key facts | Impact |
| --- | --- | --- |
| `TOKEN_REFRESH_REQUIRED` | Access token near expiry, no error yet | Start/join single-flight |
| `TOKEN_REFRESH_RATE_LIMITED` | HTTP `429`, `Retry-After` from token endpoint | Cooldown; do not send more right away |
| `TOKEN_REFRESH_UNAVAILABLE` | Token endpoint `502/503/504` or transport error | Backoff/budget and telemetry |
| `REAUTHENTICATION_REQUIRED` | Confirmed `invalid_grant`, revoked credential | Invalidate and trigger appropriate remediation |
| `CLIENT_AUTH_CONFIGURATION_ERROR` | `invalid_client`/TLS trust/cert | Fix config; no retry storm |
| `RESOURCE_UNAUTHORIZED` | Resource `401`, non-refreshable challenge or refresh already tried | Report auth failure; no loop |
| `RESOURCE_FORBIDDEN` | Resource `403`/`insufficient_scope` | Never refresh merely for a “new token” |
| `RESOURCE_RATE_LIMITED` | Resource `429` | Honor resource server quota |
| `REMOTE_OUTCOME_UNKNOWN` | Lost response after side-effecting request | Idempotency/reconciliation |
| `CALLER_CANCELLED` | Caller deadline/interrupt/cancel | Stop starting new attempts |

A `Throwable` from a shared refresh should normalize into an exception carrying safe metadata (error code, dependency category, correlation ID), **never** containing tokens, client secrets, raw HTTP bodies, or token-endpoint URLs with queries. Avoid collapsing every token-endpoint error into a generic `ResourceAccessException`, which erases auth context.

## 17. Observability: Count Refreshes Per Key Instead of Watching Only 401 Rates

During a token-expiry wave, looking solely at resource API error rates might show heavy `401`s without revealing that the token endpoint is being flooded. Measure both paths separately:

| Metric / signal | Meaning |
| --- | --- |
| `token_cache_hit_total` | Requests using an already valid access token |
| `token_refresh_started_total` | Refreshes **actually launched**, excluding waiters |
| `token_refresh_joined_total` | Callers joining an active `inFlight` |
| `token_refresh_success_total` | Successful refreshes updating token state |
| `token_refresh_failed_total{category}` | Classified `invalid_grant`, 429, 5xx, timeout, TLS |
| `token_refresh_duration_seconds` | Refresh HTTP/parse/persist latency |
| `token_refresh_cooldown_denied_total` | Callers blocked by cooldown |
| `token_refresh_rotation_total` | Times a new refresh token was received/stored under rotation |
| `token_resource_401_total` | `401` responses from resource APIs |
| `token_401_recovered_total` | Resource requests succeeding after one attempt with a new token |
| `token_401_retry_exhausted_total` | Post-401 retries still rejected |
| `token_wait_time_seconds` | Caller wait time for token, excluding resource latency |
| `token_coordinator_inflight` | Keys actively refreshing, not total HTTP resource calls |
| `distributed_lock_contention_total` | Ownership contention across pods |

Assign each credential entry a safe bounded identifier; **never use raw access/refresh tokens, arbitrary user IDs, or emails as metric labels** due to secret leaks and high cardinality.

### 17.1. Safe log example

```text
dependency=authorization-server
client_registration=partner-orders
credential_scope=service-account
token_refresh_owner=pod-2
refresh_joined_waiters=73
refresh_result=success
refresh_token_rotated=true
refresh_duration_ms=184
resource_retry_after_401=1
trace_id=<trace-id>
```

This is an example format only. Never emit fields unless actually observed—e.g., `refresh_token_rotated=true` only when the response/store confirmed rotation. Never log `Authorization`, `Cookie`, `Set-Cookie`, refresh tokens, client secrets, raw form bodies, token JSON, or `X-Api-Key` values.

### 17.2. Two quick diagnostic ratios

**Refresh amplification:**

\[
\text{refresh amplification}=
\frac{\text{number of token refresh HTTP calls}}
{\text{number of credential events genuinely requiring replacement}}.
\]

With proper in-JVM single-flight, many waiters hitting one credential expiry usually produce **one refresh**. Across pods or after timeouts/retries, compute the denominator by **credential key/version**, not simply total resource requests.

**401 recovery effectiveness:**

\[
\text{recovery effectiveness}=
\frac{\text{logical GETs succeeding with the new token}}
{\text{GETs permitted to retry due to invalid\_token}}.
\]

If 401 recovery effectiveness is low while refresh attempts are high, you may be refreshing on the wrong cases (scope/audience/token config bugs) or facing continuous revocation. Never “fix” this by bumping refreshes from 1 to 5.

## 18. Deterministic Single-Flight Testing with JUnit 5

Concurrency tests should never rely on `Thread.sleep(100)` hoping threads overlap. Use incomplete `CompletableFuture`s, `CountDownLatch`es, and `Clock.fixed(...)` to control **precisely** when refreshes start and complete.

### 18.1. Multiple callers sharing one refresh

This test exercises `SingleFlightTokenProvider` and `TokenState` from section 7 with no network. It holds the refresh future pending while multiple requests queue up:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.IntStream;
import org.junit.jupiter.api.Test;

class SingleFlightTokenProviderTest {
    private final Instant now = Instant.parse("2030-01-01T00:00:00Z");
    private final Clock clock = Clock.fixed(now, ZoneOffset.UTC);

    private SingleFlightTokenProvider provider(
            TokenState initial,
            SingleFlightTokenProvider.RefreshOperation refresh) {
        return new SingleFlightTokenProvider(
            initial, refresh, clock,
            Duration.ofSeconds(30),
            Duration.ofSeconds(5));
    }

    @Test
    void oneRefreshServesManyOverlappingRequests() {
        TokenState old = new TokenState(
            "T0", "R0", now.minusSeconds(1));
        TokenState fresh = new TokenState(
            "T1", "R1", now.plusSeconds(600));

        AtomicInteger refreshCalls = new AtomicInteger();
        CompletableFuture<TokenState> pending =
            new CompletableFuture<>();
        SingleFlightTokenProvider tokens = provider(
            old, previous -> {
                refreshCalls.incrementAndGet();
                assertEquals("R0", previous.refreshToken());
                return pending;
            });

        List<CompletableFuture<String>> waiters =
            IntStream.range(0, 100)
                .mapToObj(i -> tokens.accessToken())
                .toList();

        assertEquals(1, refreshCalls.get());
        assertTrue(waiters.stream().noneMatch(
            CompletableFuture::isDone));

        pending.complete(fresh);
        for (CompletableFuture<String> waiter : waiters) {
            assertEquals("T1", waiter.join());
        }
        assertEquals("T1", tokens.accessToken().join());
        assertEquals(1, refreshCalls.get());
    }

    @Test
    void cancellingOneWaiterDoesNotCancelSharedRefresh() {
        TokenState old = new TokenState(
            "T0", "R0", now.minusSeconds(1));
        CompletableFuture<TokenState> pending =
            new CompletableFuture<>();
        SingleFlightTokenProvider tokens =
            provider(old, previous -> pending);

        CompletableFuture<String> first = tokens.accessToken();
        CompletableFuture<String> second = tokens.accessToken();
        assertTrue(first.cancel(true));

        pending.complete(new TokenState(
            "T1", "R1", now.plusSeconds(600)));

        assertTrue(first.isCancelled());
        assertEquals("T1", second.join());
        assertEquals("T1", tokens.accessToken().join());
    }

    @Test
    void late401WithOldTokenDoesNotRefreshAgain() {
        TokenState old = new TokenState(
            "T0", "R0", now.plusSeconds(600));
        TokenState fresh = new TokenState(
            "T1", "R1", now.plusSeconds(600));
        AtomicInteger refreshCalls = new AtomicInteger();
        CompletableFuture<TokenState> pending =
            new CompletableFuture<>();

        SingleFlightTokenProvider tokens = provider(
            old, previous -> {
                refreshCalls.incrementAndGet();
                return pending;
            });

        // Token T0 is still valid by client clock,
        // yet resource server rejects T0.
        CompletableFuture<String> a =
            tokens.recoverAfterInvalidToken("T0");
        CompletableFuture<String> b =
            tokens.recoverAfterInvalidToken("T0");
        assertEquals(1, refreshCalls.get());

        pending.complete(fresh);
        assertEquals("T1", a.join());
        assertEquals("T1", b.join());

        // Late 401 for T0; cache already holds T1.
        assertEquals("T1",
            tokens.recoverAfterInvalidToken("T0").join());
        assertEquals(1, refreshCalls.get());
    }
}
```

The first test proves **100 overlapping waiters** trigger only one refresh while the token endpoint future is pending. The second proves cancelling one caller's dependent future does not cancel the shared work. The third tests the tricky race where an older request's 401 arrives after another request already updated the token.

These are deterministic unit tests **within one process**. They do not prove distributed locking, persistence, or real authorization server rotation; those require dedicated integration tests.

### 18.2. Concurrency testing across worker threads

To verify monitor synchronization across real Java threads:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.IntStream;
import org.junit.jupiter.api.Test;

class ConcurrentTokenAccessTest {
    @Test
    void concurrentThreadsStillStartOneRefresh() throws Exception {
        Instant now = Instant.parse("2030-01-01T00:00:00Z");
        AtomicInteger refreshCount = new AtomicInteger();
        CountDownLatch refreshStarted = new CountDownLatch(1);
        CountDownLatch start = new CountDownLatch(1);
        CompletableFuture<TokenState> pending =
            new CompletableFuture<>();

        SingleFlightTokenProvider tokens =
            new SingleFlightTokenProvider(
                new TokenState("T0", "R0", now.minusSeconds(5)),
                previous -> {
                    refreshCount.incrementAndGet();
                    refreshStarted.countDown();
                    return pending;
                },
                Clock.fixed(now, ZoneOffset.UTC),
                Duration.ofSeconds(30),
                Duration.ofSeconds(5));

        ExecutorService callers = Executors.newFixedThreadPool(12);
        try {
            List<CompletableFuture<String>> tasks =
                IntStream.range(0, 36)
                    .mapToObj(i -> CompletableFuture.supplyAsync(
                        () -> {
                            try {
                                start.await();
                                return tokens.accessToken().join();
                            } catch (InterruptedException ex) {
                                Thread.currentThread().interrupt();
                                throw new IllegalStateException(ex);
                            }
                        }, callers))
                    .toList();

            start.countDown();
            assertTrue(refreshStarted.await(
                2, TimeUnit.SECONDS));
            assertEquals(1, refreshCount.get());

            pending.complete(new TokenState(
                "T1", "R1", now.plusSeconds(600)));
            CompletableFuture.allOf(
                tasks.toArray(CompletableFuture[]::new))
                .get(3, TimeUnit.SECONDS);

            assertTrue(tasks.stream()
                .allMatch(task -> "T1".equals(task.join())));
            assertEquals(1, refreshCount.get());
        } finally {
            pending.completeExceptionally(
                new IllegalStateException("Test cleanup"));
            callers.shutdownNow();
        }
    }
}
```

With 12 workers and 36 tasks, some tasks await the token while others sit queued; every task receives T1 while only one refresh executes. The test uses latches to observe refresh start instead of sleeping. On slow CI runners, raise test wait timeouts reasonably without altering production business timeouts.

### 18.3. Testing refresh failures with cooldown

```java
import static org.junit.jupiter.api.Assertions.*;
import java.io.IOException;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class TokenRefreshCooldownTest {
    @Test
    void cooldownPreventsImmediateRefreshStorm() {
        Instant now = Instant.parse("2030-01-01T00:00:00Z");
        AtomicInteger starts = new AtomicInteger();
        SingleFlightTokenProvider tokens =
            new SingleFlightTokenProvider(
                new TokenState("T0", "R0", now.minusSeconds(1)),
                previous -> {
                    starts.incrementAndGet();
                    return CompletableFuture.failedFuture(
                        new IOException("token endpoint unavailable"));
                },
                Clock.fixed(now, ZoneOffset.UTC),
                Duration.ofSeconds(30),
                Duration.ofSeconds(5));

        assertThrows(CompletionException.class,
            () -> tokens.accessToken().join());
        assertThrows(CompletionException.class,
            () -> tokens.accessToken().join());
        assertEquals(1, starts.get());
    }
}
```

This test shows the first error prevents a second caller from **immediately** firing another refresh while cooldown is active. Production must not map every failure to the same cooldown: `invalid_grant` may demand full reauthentication; `429` must honor `Retry-After`; a refresh-token rotation timeout may leave persisted state uncertain.

## 19. Integration Test: GET 401 → Refresh → GET 200

After unit tests, run a test through a **real HTTP client** to prove Authorization headers attach per request and a single `401` triggers at most one GET retry.

This example uses JDK HttpClient and OkHttp MockWebServer as a **mock resource server**. The refresh operation is a fake counting invocations; OAuth token-endpoint parsing is tested in its own integration test.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.http.HttpClient;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class BearerGetGatewayTest {
    @Test
    void refreshesOnceAfterKnownInvalidToken401()
            throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse()
            .setResponseCode(401)
            .addHeader("WWW-Authenticate",
                "Bearer error=\"invalid_token\"")
            .setBody("invalid"));
        server.enqueue(new MockResponse()
            .setResponseCode(200)
            .setBody("{\"id\":\"order-42\"}"));
        server.start();

        try {
            Instant now = Instant.parse("2030-01-01T00:00:00Z");
            AtomicInteger refreshCalls = new AtomicInteger();
            SingleFlightTokenProvider tokens =
                new SingleFlightTokenProvider(
                    new TokenState(
                        "T0", "R0", now.plusSeconds(600)),
                    previous -> {
                        refreshCalls.incrementAndGet();
                        return CompletableFuture.completedFuture(
                            new TokenState(
                                "T1", "R1", now.plusSeconds(600)));
                    },
                    Clock.fixed(now, ZoneOffset.UTC),
                    Duration.ofSeconds(30),
                    Duration.ofSeconds(5));

            HttpClient client = HttpClient.newBuilder()
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
            BearerGetGateway gateway =
                new BearerGetGateway(client, tokens);

            var response = gateway.get(
                server.url("/v1/orders/order-42").uri())
                .get(5, TimeUnit.SECONDS);

            assertEquals(200, response.statusCode());
            assertEquals(1, refreshCalls.get());
            assertEquals(2, server.getRequestCount());

            RecordedRequest first = server.takeRequest(
                2, TimeUnit.SECONDS);
            RecordedRequest second = server.takeRequest(
                2, TimeUnit.SECONDS);
            assertNotNull(first);
            assertNotNull(second);
            assertEquals("Bearer T0",
                first.getHeader("Authorization"));
            assertEquals("Bearer T1",
                second.getHeader("Authorization"));
            assertEquals("GET", first.getMethod());
            assertEquals("GET", second.getMethod());
        } finally {
            server.shutdown();
        }
    }
}
```

This test uses MockWebServer over **loopback HTTP**, not as advice to use cleartext HTTP for tokens/resources in production. In production, the token endpoint must use HTTPS with full TLS validation.

### 19.1. Also test the real OAuth token endpoint

A separate HTTP stub for the authorization server should verify:

- Request uses `POST`, `Content-Type: application/x-www-form-urlencoded`, proper form URL encoding, and registration-matching client auth.
- No refresh token appears in URL queries or enabled logs.
- `200` JSON responses with `access_token`, `token_type`, `expires_in`, and refresh token parse cleanly.
- Refresh-token rotation updates **both access and refresh tokens** in the snapshot/persistent store before callers may use the new token.
- `invalid_grant` is never retried infinitely and transitions to reauthentication.
- `429`/`503`/timeouts apply cooldown, backoff, and deadlines without spawning concurrent refresh waves.
- Oversized bodies, malformed JSON, wrong `Content-Type`, or missing fields fail refresh safely.
- Token endpoint calls bypass the resource WebClient's bearer filter (no recursion).

When testing varied Bearer challenges, test `WWW-Authenticate` values with `realm`, multiple parameters, mixed case/whitespace, and multiple challenges. Helper `hasExpectedInvalidTokenChallenge` in section 9 accepts only one exact format and is **not** a general-purpose HTTP authentication parser.

### 19.2. Required race and error test matrix

| Scenario | Expected |
| --- | --- |
| 100 callers observe expired token in one JVM | One refresh HTTP call per credential key |
| Caller A cancels while B still waits | B still receives result; shared refresh not cancelled |
| Multiple requests receive `401 T0` concurrently | One refresh; all callers may use T1 |
| `401 T0` arrives after cache already holds `T1` | No second refresh |
| Token still fresh | Token endpoint never called |
| Refresh returns token below leeway | Fails safely without triggering continuous refresh loops |
| Refresh returns new access and rotated refresh token | Atomic snapshot/versioned persistence update |
| Token endpoint `invalid_grant` | Does not retry R0; marks reauth required |
| Token endpoint `invalid_client` | No refresh storm; reports config fault |
| Token endpoint `429 Retry-After: 30`, caller deadline 2s | Does not retry before server's requested delay |
| HTTP refresh timeout after server rotated | Does not assume R0 remains valid; follows recovery/reauth contract |
| Resource `401` with non-contract challenge | Does not refresh arbitrarily |
| Resource `403 insufficient_scope` | Never refreshes; reports permission/scope denial |
| Second resource `401` after T1 | Stops; no infinite loop |
| Resource GET replay after 401 | At most 2 requests (per example policy) |
| Payment POST after timeout | Never resends automatically without idempotency/reconciliation |
| Two independent credential keys | Never block each other; never leak access tokens |
| Ten pods expiring together | One valid distributed owner under rotation |
| Owner crashes after token rotation before persisting | Enters uncertain state/recovery plan; never blindly replays |
| Token cache revoked/logged out | Cache invalidated for exact key; blocks subsequent calls |
| Token body/headers contain secrets | Zero raw tokens/secrets in logs or metrics |
| App shutdown during refresh | Drains/cancels per owner; no leaked connections/executors |

## 20. Incident Runbook: Mass Concurrent 401s

**Scenario:** after rolling out 12 pods, the resource API spikes 401s; the authorization server logs 12–100 refresh attempts and multiple `invalid_grant` errors.

1. **Identify the real credential key.** Are pods sharing one refresh token/user/tenant, or are these independent credentials? Never merge tokens with differing scopes/audiences under one key.
2. **Separate error sources.** Which are `401`s from the resource vs. `invalid_grant` from the token endpoint vs. `403`/`insufficient_scope`?
3. **Inspect refresh-token rotation.** Does the token endpoint rotate refresh tokens on every refresh with reuse detection? Is rotation persisted before other pods use the new token?
4. **Count actual calls.** How many refresh calls occur **per key/version**, and are SDK/gateway/service retries nested?
5. **Check per-process single-flight.** Do concurrent requests inside one pod share the same provider/lock? Is a new `TokenProvider` accidentally constructed per request in an interceptor?
6. **Check distributed ownership.** Do pods use locks/fencing/compare-and-swap on the exact key, and re-read state after acquiring the lock?
7. **Check client clocks/expiry.** Is leeway sensible, is token TTL shorter than leeway, or did startup synchronize refreshes without jitter?
8. **Safely halt retry storms.** Enforce cooldowns/rate limits/circuit breakers on the token endpoint, and never retry `invalid_grant` endlessly with R0.
9. **Audit resource retry safety.** Replay only GET/HEAD or idempotent operations; count actual outbound attempts.
10. **Reproduce on stub and staging.** Test token rotation, 401-vs-refresh races, post-rotation timeouts, lock expiration, pod restarts, logout/revocation, and concurrent callers.
11. **Controlled rollout and verification.** Roll out the fix gradually, watching token acquisition rate, `invalid_grant`, 401 recovery rate, and logs for secret leaks.

**Never “fix” this by disabling token expiration validation, stretching timeouts indefinitely, turning off TLS verification, or logging raw refresh tokens to debug.** Those turn a concurrency incident into a severe security breach.

## 21. Common Mistakes and Consequences

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Every request refreshes independently on expiry | Refresh storm, rotation race | Per-key single-flight |
| Assuming `volatile cachedToken` makes check-refresh-update atomic | Multiple threads still refresh together | Brief critical section + shared future |
| Holding `synchronized` lock across blocking HTTP refresh | Callers stall, throughput collapses | Register `inFlight` under lock; perform I/O outside |
| Creating a new provider/lock inside interceptor per request | Single-flight stops working | Singleton/lifecycle-scoped provider per key |
| Returning shared `CompletableFuture` directly to callers | One caller cancelling affects everyone | Private dependent future per caller |
| Leaving `inFlight` populated after refresh failure | Future callers receive stale failed future | Clear and set cooldown/error state |
| Omitting cooldown after `503`/timeout | Back-to-back refresh waves even without overlap | Shared cooldown + budget/backoff |
| Retrying `invalid_grant` with the old refresh token | Rotation/reuse detection can revoke session | Reauth/recovery per authorization server |
| Using CAS only after two pods refreshed | Does not stop both from sending R0 | Distributed ownership **before** the HTTP call |
| Assuming Redis lock TTL guarantees exactly-once refresh | Crash/race loses rotated token | Lease/fencing/durability/recovery plan |
| Caching tokens globally across tenants | Privilege leaks and cross-tenant access | Key by issuer/client/principal/audience/scope |
| Wiring resource bearer filter onto token-endpoint WebClient | Recursion/deadlock | Dedicated transport bypassing auth filter |
| Refreshing on every `401` or `403` | Infinite refresh loops, hides scope bugs | Classify challenge and contract |
| Retrying GET endlessly after `401` | Amplifies load while token remains rejected | Bounded single retry within deadline |
| Retrying POST after timeout/401 ignoring side effects | Duplicate transactions/orders | Idempotency, body replayability, reconciliation |
| Storing rotated tokens only in RAM across pods | Restarts lose the new refresh token | Encrypted, versioned, ownership-controlled store |
| Putting tokens in URI queries or logging headers | Credential exposure | TLS + protected headers, redacted metadata logs |
| Forwarding API A's token to redirect origin B | Credential exfiltration | Disable/allowlist redirects; scope by origin |
| Calling `CompletableFuture.join()` on Netty event loop | Blocks event loop, causes starvation | `Mono.fromFuture` or async composition |
| Assuming `get(timeout)` cancelled underlying refresh I/O | Refresh continues and may still rotate token | Explicit HTTP timeouts/cancellations and ownership |
| Spawning a new executor/scheduler per refresh | Thread/connection churn | Shared managed HTTP client and scheduler |

## 22. Case Study Exercises

**Case A.** 100 Java threads share refresh token `R0` and simultaneously see the access token expire. Do they need 100 calls to the OAuth token endpoint so each request has its own access token?

**Answer:** No. If all 100 requests share the same credential key/scope, they can wait on **one single-flight refresh** and receive the same fresh access token. Resource requests themselves remain independent and still need concurrency limits.

**Case B.** Thread A refreshed `T0 → T1`. Request B, sent earlier with `T0`, just received 401. What happens if B immediately refreshes again?

**Answer:** Redundant. B should compare the token it sent against the current cached token; if the cache already holds valid `T1`, use `T1` for an eligible retry instead of triggering a new refresh.

**Case C.** The server uses refresh-token rotation. Pod A succeeds with R0 and receives R1; Pod B uses R0 concurrently and gets `invalid_grant`. Does merely adding a DB CAS after refresh solve this?

**Answer:** No. CAS prevents overwriting storage **but does not stop both pods from sending R0 concurrently**. You need distributed coordination before refreshing, versioned/fenced store updates, and recovery for uncertain rotation outcomes.

**Case D.** Caller A's `CompletableFuture<String> tokenA` is cancelled while Caller B is still awaiting the same refresh. Should you call `tokenHttpCall.cancel()` immediately?

**Answer:** Not by default. A owns only A's wait; B still needs the token. Issue private dependent futures while the provider owns the shared refresh and cancels based on overall lifecycle/timeouts.

**Case E.** The resource server returns `403 insufficient_scope` for an unexpired access token. Should you refresh the token and retry 5 times?

**Answer:** No. You need updated scopes/permissions or reauthorization; refreshing a token with the exact same permissions usually will not fix `403`. Never create a refresh storm.

**Case F.** The token endpoint returns `429 Retry-After: 20` when the caller has only 2 seconds left. Should you wait 2 seconds and retry?

**Answer:** No. That retries earlier than the server requested. Fail fast/defer per contract, maintain cooldown/budget, and let the caller terminate within its deadline.

**Case G.** The authorization server may have rotated R0, yet the client timed out before receiving R1. Is retrying with R0 guaranteed safe?

**Answer:** No. The refresh outcome is unknown; reusing R0 can trigger `invalid_grant` or reuse detection. Follow the provider's recovery or reauthentication process.

**Case H.** 20 pods each run flawless in-JVM single-flight, yet the token endpoint still receives 20 refresh calls on expiry. Why?

**Answer:** Single-flight limits refreshes only **within one process**. You need a shared token store, distributed lease/lock with fencing, versioning, and re-validation after acquiring ownership when sharing one refresh token.

**Case I.** Spring WebClient's resource filter calls `Mono.fromFuture(provider.accessToken())`, and the token endpoint client also has that same filter attached. What happens?

**Answer:** Refreshing needs an HTTP request, which asks the very provider currently refreshing for a token → recursion/self-deadlock. The token-endpoint client needs its own configuration without the resource client's bearer filter.

**Case J.** A `401` resolved after refresh, yet the original request was a payment POST and the server may have partially processed it. Should you always replay the POST?

**Answer:** No. Verify the contract and idempotency key/reconciliation. Having a new token does not automatically make a mutating operation safe to replay.

## 23. Production Deployment Checklist

### OAuth and credential security

- [ ] Confirmed actual grant type (refresh-token grant vs. client credentials), issuer, client registration, principal/tenant, audience, and scope.
- [ ] Cache/single-flight keys isolate credential contexts properly; tokens never bleed across tenants or origins.
- [ ] Access tokens sent only to allowlisted resource origins over HTTPS; never leaked via redirects or query strings.
- [ ] Refresh tokens, client secrets, and raw token bodies protected at rest, in transit, and in logs/traces.
- [ ] Token endpoint bypasses the resource client's bearer filter.
- [ ] Validated `token_type`, expiry, refresh-token rotation, and JSON/body size limits on token responses.
- [ ] `invalid_grant`/`invalid_client` classified with recovery/reauthorization policies—no retry storms.

### Single-flight, distributed consistency, and retries

- [ ] At most one refresh in flight per credential key **within the coordinator scope**.
- [ ] Refresh I/O never runs under a long-held lock; shared results complete outside the monitor.
- [ ] Callers receive private dependent futures; cancelling one caller never cancels another caller's refresh.
- [ ] Cache updates access token + rotated refresh token + expiry atomically.
- [ ] Late 401s with old tokens when the cache already holds a newer token **do not trigger redundant refreshes**.
- [ ] Sensible expiry leeway, jitter/proactive refresh where needed, and failure cooldowns configured.
- [ ] Multi-pod rotation enforces distributed ownership before the HTTP call, version/CAS/fencing, and crash-after-rotation recovery.
- [ ] Never treat a distributed lock as guaranteeing exactly-once when the token endpoint outcome is unknown.
- [ ] After resource `401 invalid_token`, retry **at most once** when method/body/deadline/idempotency permit.
- [ ] Never refresh on `403 insufficient_scope` or arbitrary `401`s lacking contract support.
- [ ] Refresh retries, resource retries, and gateway/SDK retries are coordinated to avoid multiplying attempts.
- [ ] Token refresh HTTP timeout, caller wait timeout, and overall business deadline are defined separately.
- [ ] Pending refreshes cannot hang indefinitely, and waiting callers are bounded during auth server outages.

### Testing and operations

- [ ] Deterministic unit tests for concurrent waiters, single-waiter cancellation, late 401s, cooldowns, and refresh errors.
- [ ] HTTP stub test for GET T0 → `401 invalid_token` → refresh T1 → GET 200, asserting call counts and `Authorization` headers.
- [ ] Token endpoint HTTP stub verifying form encoding, auth, success parsing, `invalid_grant`/429/503/timeouts.
- [ ] Distributed tests across multiple instances covering lock contention, stale versions, lease expiry, and crash between rotation and persistence.
- [ ] Tests verifying side-effecting POSTs do not auto-replay when outcomes are uncertain.
- [ ] Metrics for refreshes started/joined/succeeded/failed, credential versions, 401 recovery, quotas, and latency.
- [ ] Logs/metrics expose zero access tokens, refresh tokens, client secrets, raw user IDs/PII, or sensitive bodies.
- [ ] Runbooks ready for revocation/logout, reauthentication, and credential recovery after failed rotations.

**Takeaway:** When many HTTP requests face an expiring access token simultaneously, **never let every request refresh independently**. Use **per-key single-flight** so one refresh serves many callers; keep **access tokens, rotated refresh tokens, and expiry** consistent; when an older request hits `401` after the cache already holds a newer token, **do not refresh again**. Across multiple pods, add **distributed ownership, versioned/fenced storage, and recovery for uncertain rotations**. A fresh token solves authentication only: deciding whether to replay an HTTP request still depends on **method, idempotency, replayability, deadline, and retry budget**.
