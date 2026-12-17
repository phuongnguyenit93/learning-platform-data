# Repeated 401s, Concurrent Token Refresh, and Invalid Credentials

## 1. Why Are Repeated HTTP 401s a Dangerous Operational Incident?

In the **Operations and Incidents** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, an HTTP client must call external services using accurate URIs, methods, headers, and credentials while managing timeouts, retries, connections, and abnormal network responses. A minor authentication error can escalate into a widespread outage if the client refreshes tokens improperly or retries without bounds.

A typical symptom looks like this:

~~~text
10:15:00.100  request A -> Catalog API -> 401
10:15:00.110  request B -> Catalog API -> 401
10:15:00.115  request C -> Catalog API -> 401
10:15:00.120  A refreshes access token
10:15:00.125  B refreshes access token
10:15:00.130  C refreshes access token
10:15:00.300  refresh A succeeds, rotates refresh token R1 -> R2
10:15:00.310  refresh B uses R1 -> invalid_grant
10:15:00.315  refresh C uses R1 -> invalid_grant
10:15:00.400  A retries request with new access token -> 200
10:15:00.410  B/C continue using stale credentials -> 401
~~~

Three requests encountering 401 simultaneously triggered three refresh attempts. If the authorization server uses refresh-token rotation, only one request can succeed; the others submit the stale refresh token and get rejected. The application may then spawn additional retries, spreading failures across multiple endpoints.

Repeated 401s can also stem from an expired token, wrong audience, issuer, or scope, clock skew, signing key rotation, wrong credentials, revoked tokens, expired refresh tokens, or requests sending missing/malformed `Authorization` headers. **Not every 401 can be fixed by refreshing.**

### 1.1. Learning Objectives

After this lesson, you can:

1. Distinguish HTTP 401, 403, and transport errors before a response arrives.
2. Read `WWW-Authenticate` and classify challenges/errors by authentication scheme.
3. Understand access tokens, refresh tokens, expiry, audience, issuer, and scope.
4. Design token caches scoped by security boundary instead of sharing tokens across different tenants/audiences.
5. Build single-flight refresh so multiple requests await a single refresh operation.
6. Handle refresh-token rotation, `invalid_grant`, and refresh timeouts/unknown outcomes.
7. Prevent refresh loops and unsafe request replays.
8. Handle clock skew, stale concurrent 401s, and token versioning.
9. Observe incidents without logging tokens/secrets.
10. Execute a runbook and perform controlled credential recovery.

### 1.2. Scope

This lesson focuses on HTTP clients calling APIs protected by access tokens, typically Bearer tokens. OAuth 2.0 refresh tokens are a common example; if your system uses mTLS, API keys, signed requests, or session cookies, apply the same error classification and credential lifecycle principles to the corresponding mechanism.

The examples use dummy tokens and illustrative endpoints. Never place real credentials in source code, logs, fixtures, or test reports.

## 2. Distinguishing 401, 403, and Connection Failures

| Situation | Meaning | HTTP Response Present? | Initial Handling |
| --- | --- | --- | --- |
| 401 Unauthorized | Request lacks valid credentials recognized by the resource server | Yes | Inspect challenge/token; refresh only when policy permits |
| 403 Forbidden | Server understands the request but denies permission | Yes | Check scope/role/tenant/policy; do not blindly refresh |
| 407 Proxy Authentication Required | Proxy requires authentication | Yes | Handle proxy credentials separately |
| DNS/connect/TLS failure | No HTTP response received from origin | No | Investigate transport; never trigger token refresh on network errors |
| 429 Too Many Requests | Rate limit | Yes | Respect `Retry-After`/deadline; do not refresh by default |
| 5xx | Server/gateway failure | Yes | Separate dependency retry policy with bounds |

HTTP 401 and 403 are not interchangeable. A valid token lacking permissions produces 403; refreshing the same token with the same scopes will not magically grant extra permissions.

### 2.1. HTTP 401 Does Not Automatically Mean an Expired Token

Possible causes include:

- Missing `Authorization` header.
- Wrong scheme, such as `Basic` instead of `Bearer`.
- Malformed token, bad signature, or unsupported algorithm.
- Expired token (`exp`), not yet valid (`nbf`), or clock skew.
- `iss` does not match the expected issuer.
- `aud` does not include the resource server.
- Scopes/claims mismatch policy; servers may return 403 or 401 depending on contract.
- Revoked token or invalidated session.
- Resource server has not yet fetched the new signing key after key rotation.
- Token truncated, URL-encoded, or padded with whitespace in transit.
- `Authorization` header stripped by a proxy/gateway.

### 2.2. Inspecting `WWW-Authenticate`

A Bearer challenge may look like:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="catalog", error="invalid_token"
Content-Type: application/problem+json
~~~

Under RFC 6750, Bearer token errors can carry values such as `invalid_request`, `invalid_token`, and `insufficient_scope`. Avoid ad-hoc substring parsing on the header; it has formal grammar and may contain multiple challenges/parameters, quoted strings, and commas. Use a tested HTTP authentication parser or implementation.

| Challenge/Error | Interpretation | Action |
| --- | --- | --- |
| No challenge | Insufficient detail to conclude cause | Follow API contract, log status, and investigate |
| `invalid_token` | Token not accepted | Check token metadata; refresh once if token type permits refresh policy |
| `insufficient_scope` | Token lacks required scope | Do not repeatedly refresh with the same scope; fix grant/config |
| `invalid_request` | Authentication request malformed | Fix header/request construction |
| `invalid_client` at token endpoint | Client authentication invalid | Check client ID/secret/assertion/mTLS |
| `invalid_grant` at token endpoint | Refresh grant no longer valid | Re-authenticate/recover per policy |

### 2.3. A 401 from a Proxy Differs from a 401 from Origin

When a proxy requires authentication, `407` is the dedicated status code; a gateway may also return `401` for itself. Inspect `Via`, gateway-specific headers, and authorized traces to determine which party emitted the response. Never send origin tokens to a proxy or vice versa.

## 3. Access Tokens and Refresh Tokens Have Distinct Lifecycles

An OAuth 2.0 access token goes to the resource server; a refresh token goes to the authorization server's token endpoint to obtain a new access token. These two credentials have different audiences, storage rules, and handling policies.

~~~text
Application / secure token store
  | access token AT1
  v
Resource server (Catalog API)
  | 401 invalid_token
  v
Token manager
  | refresh token RT1
  v
Authorization server / token endpoint
  | access token AT2 + refresh token RT2 (rotation)
  v
Secure token store atomically updates AT2/RT2
~~~

### 3.1. Access Token

- Sent in `Authorization: Bearer ...` when calling the resource server.
- Typically shorter-lived than a refresh token.
- May be a JWT or an opaque token.
- Can be revoked before `exp`.
- Claims `iss`, `aud`, `exp`, `nbf`, and `scope`/`scp` follow issuer/resource-server semantics.

Never decode a JWT client-side and trust its payload as proof of validity; the client is not the resource server. Reading metadata to decide proactive refresh is fine, while verifying signatures/claims belongs to the authorization server/resource server.

### 3.2. Refresh Token

- Sent only to the configured trusted token endpoint.
- Never sent to Catalog/Billing resource APIs.
- May be opaque, single-use, or rotated on every refresh.
- Can be revoked, expired, or bound to a client/device/session.
- Requires protected storage; never log or write it in plain text into local configs or traces.

### 3.3. Lacking a Refresh Token Does Not Mean Calling the Token Endpoint Blindly

The client credentials grant acquires a new access token via client authentication rather than a refresh token. Authorization Code + PKCE usually receives a refresh token if the issuer grants one. Device/user sessions may require the user to sign in again. Select the flow according to the authorization contract; never switch grant types spontaneously upon receiving 401.

### 3.4. Which Security Context Does a Token Belong To?

A token cache key may need to include:

~~~text
issuer
client_id / credential identity
tenant or organization
resource audience
normalized scopes
subject / user session (if delegated)
token binding / certificate identity (if applicable)
~~~

If cached only by `client_id`, a token for tenant A or audience Catalog could be sent to tenant B or Billing. That is both a security vulnerability and a source of baffling 401/403 failures.

## 4. Token Cache: Scope, Expiry, and Version

The token manager typically stores an immutable snapshot:

~~~java
public record TokenSnapshot(
        String accessToken,
        String refreshToken,
        Instant expiresAt,
        Set<String> scopes,
        String audience,
        long version) {}
~~~

This data type is illustrative. In production, prevent `toString()` or debuggers from dumping secret fields; wrap secrets in redacted types and encrypt them in storage.

### 4.1. Cache Keys Must Isolate Contexts

~~~java
public record TokenKey(
        String issuer,
        String clientId,
        String tenantId,
        String audience,
        Set<String> scopes,
        String subjectId) {}
~~~

Normalize scopes (e.g., sort/dedupe) before constructing the key. For delegated tokens, `subjectId`/session identity must appear in the key or a separate partition. Never use a raw bearer token as a cache key or log label.

### 4.2. Expiry and Proactive Refresh

If a token carries `expiresAt`, refresh ahead of expiry using a skew margin:

\[
refreshAt = expiresAt - safetyWindow
\]

The safety window can cover clock skew and network latency. Do not hardcode one constant across all issuers; derive it from `expires_in`, issuer metadata, and observed latency. Randomized jitter helps avoid instances refreshing in lockstep, yet it does not replace single-flight within a process or distributed coordination when refresh tokens are shared.

### 4.3. Opaque Tokens

If an access token is opaque without embedded expiry claims, rely on the token endpoint's `expires_in` response field or introspection/issuer metadata per contract. Do not try to decode an opaque token as a JWT simply because it resembles three base64 segments.

### 4.4. Clock Skew

Client hosts and authorization servers can experience clock drift. Use synchronized infrastructure clocks and a safety margin; record bucketed `token_age`/remaining lifetime without logging tokens. If `exp` lies in the future yet the server returns `invalid_token`, inspect issuer/audience/revocation/key rotation rather than endlessly increasing clock skew margins.

## 5. Why Does Concurrent Refresh Cause Race Conditions?

Suppose 100 inbound requests share an expired token. Each request receives 401 and invokes the token endpoint independently. Within milliseconds, the system fires 100 refresh calls.

Consequences include:

- Token endpoint rate limiting or bot protection triggers.
- Refresh-token rotation: only the first request using RT1 succeeds; subsequent calls submit an invalidated RT1.
- Refresh responses arrive out of order, allowing an older response to overwrite a newer token.
- The client persists the new access token alongside the stale refresh token, or vice versa.
- Several requests retry using stale credentials.
- Continued 401s drive refresh loops and amplify upstream load.

### 5.1. Race Timeline Without Single-Flight

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Request C
    participant R as Token endpoint
    A->>R: Refresh with RT1
    B->>R: Refresh with RT1
    C->>R: Refresh with RT1
    R-->>A: AT2 + RT2
    R-->>B: invalid_grant (RT1 consumed)
    R-->>C: invalid_grant (RT1 consumed)
    A->>A: Store AT2 + RT2
    B->>B: Mark credentials invalid
    C->>C: Mark credentials invalid
~~~

Even when a token endpoint does not rotate refresh tokens, concurrent refresh calls waste capacity, invite rate limits, and create last-write-wins races. Single-flight remains valuable.

## 6. Single-Flight Refresh: One Refresh for Many Requests

**Single-flight** means callers needing to refresh the same token context all await one in-flight refresh operation. The first caller acts as leader; remaining callers share the result.

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Request C
    participant M as Token manager
    participant AS as Authorization server
    A->>M: get valid token / receives 401
    B->>M: receives 401
    C->>M: receives 401
    A->>M: start refresh for TokenKey K
    B->>M: join in-flight refresh K
    C->>M: join in-flight refresh K
    M->>AS: one refresh request with RT1
    AS-->>M: AT2 + RT2
    M->>M: atomically publish version 2
    M-->>A: AT2
    M-->>B: AT2
    M-->>C: AT2
~~~

### 6.1. The Single-Flight Key Must Be `TokenKey`

Never share a single global `refreshFuture` across all credentials. Different tenants, subjects, audiences, or scope sets must never wait on and receive each other's tokens. The in-flight refresh key must match the token cache's security partition.

### 6.2. Illustrative Java `CompletableFuture` Pattern

The snippet below demonstrates coalescing calls within **a single process/JVM**. `TokenStore`, `TokenEndpoint`, and exceptions represent application abstractions; real implementations must supply atomic persistence, secure storage, and timeouts.

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

public final class SingleFlightTokenManager {
    private final TokenStore store;
    private final TokenEndpoint endpoint;

    private final ConcurrentMap<
            TokenKey, CompletableFuture<TokenSnapshot>> inFlight =
            new ConcurrentHashMap<>();

    public SingleFlightTokenManager(
            TokenStore store, TokenEndpoint endpoint) {
        this.store = store;
        this.endpoint = endpoint;
    }

    public CompletableFuture<TokenSnapshot> refreshIfVersion(
            TokenKey key, long rejectedVersion) {

        TokenSnapshot current = store.read(key);

        // Another request may have finished refreshing while the
        // current request was receiving/reading the old 401 response.
        if (current != null && current.version() > rejectedVersion) {
            return CompletableFuture.completedFuture(current);
        }

        CompletableFuture<TokenSnapshot> mine =
                new CompletableFuture<>();

        CompletableFuture<TokenSnapshot> existing =
                inFlight.putIfAbsent(key, mine);

        if (existing != null) {
            // Canceling a dependent future must not cancel the shared refresh.
            return existing.thenApply(snapshot -> snapshot);
        }

        try {
            TokenSnapshot latest = store.read(key);

            if (latest != null && latest.version() > rejectedVersion) {
                mine.complete(latest);
                inFlight.remove(key, mine);
                return mine.thenApply(snapshot -> snapshot);
            }

            if (latest == null) {
                mine.completeExceptionally(
                        new MissingCredentialsException());
                inFlight.remove(key, mine);
                return mine.thenApply(snapshot -> snapshot);
            }

            endpoint.refresh(latest)
                    .whenComplete((tokens, error) -> {
                        try {
                            if (error != null) {
                                mine.completeExceptionally(error);
                                return;
                            }

                            TokenSnapshot replacement =
                                    tokens.withVersion(
                                            latest.version() + 1);

                            // Write new AT and new RT in a single transaction/CAS.
                            boolean committed = store.replaceIfVersion(
                                    key, latest.version(), replacement);

                            if (!committed) {
                                TokenSnapshot winner = store.read(key);
                                if (winner == null ||
                                        winner.version() <= latest.version()) {
                                    throw new IllegalStateException(
                                            "Token snapshot CAS conflict");
                                }
                                mine.complete(winner);
                            } else {
                                mine.complete(replacement);
                            }
                        } catch (RuntimeException persistenceError) {
                            mine.completeExceptionally(persistenceError);
                        } finally {
                            inFlight.remove(key, mine);
                        }
                    });
        } catch (RuntimeException error) {
            mine.completeExceptionally(error);
            inFlight.remove(key, mine);
        }

        return mine.thenApply(snapshot -> snapshot);
    }
}
~~~

This skeleton illustrates synchronization, not a complete production implementation. In real code:

- `TokenSnapshot` must guard against secret leakage via `toString()`, debuggers, and exception messages.
- `replaceIfVersion` must guarantee atomicity in actual storage.
- On a CAS conflict, return only a newer committed snapshot; never return unpersisted tokens.
- If persistence fails after the authorization server rotated RT, recovery may be impossible; define an incident/re-auth policy.
- Catch targeted error types; never swallow `Error` or convert arbitrary throwables into an HTTP retry.
- Use a bounded executor/scheduler for the token endpoint rather than running blocking network I/O on the common ForkJoinPool.
- Add timeouts/deadlines, cancellation semantics, and metrics.
- Never allow a caller canceling a shared future to abort the refresh for all waiters; hand back dependent views/copies or decouple waiter cancellation from the leader operation.

### 6.3. Avoiding Races When Removing the Future

`inFlight.remove(key, mine)` performs a conditional removal so an older refresh cannot evict a newer future under the same key. Always remove entries on both success and failure; leaving a permanently failed future in the map makes every subsequent request see the same stale exception and blocks recovery.

### 6.4. Another Process Can Still Refresh Concurrently

`ConcurrentHashMap` coordinates within only one JVM. If 10 pods share one refresh-token rotation family, each pod can independently become a leader. Choose an appropriate strategy:

- Per-pod tokens/sessions or workload identity if supported by the authorization server.
- Distributed locks/leases with fencing/versioning per token key.
- A shared token store with compare-and-swap and appropriate coordination.
- A dedicated token broker/service owning the refresh token and vending access tokens to workloads.
- Authorization server rotation/reuse policies explicitly designed for your deployment topology.

A distributed lock alone does not solve lost responses or process crashes occurring after server rotation and before client persistence. Fencing/version checks and a recovery path remain necessary.

## 7. Version Check: A Stale 401 Must Not Refresh a New Token

A frequently missed race:

1. Request A sends AT1.
2. Request B also sends AT1.
3. A receives 401 and refreshes to AT2.
4. B receives the 401 for AT1 **after AT2 has already been stored**.
5. If B blindly refreshes, it may unnecessarily rotate RT2 again or hit `invalid_grant`.

B must compare the token version it sent against the current version:

~~~text
request used token version = 1
current token store version = 2
response status = 401

=> Do not refresh version 2 because of a rejection for version 1.
=> Retry once with current version 2 if request is replay-safe.
~~~

### 7.1. Binding the Token Snapshot to Each Attempt

Do not pass only a raw string. Request execution context should record the snapshot/version used (or an opaque version identifier), without logging secrets:

~~~java
public record AuthorizedAttempt(
        TokenKey tokenKey,
        long tokenVersion,
        String audience,
        String requestId) {}
~~~

### 7.2. Pseudocode for 401 Recovery

~~~java
TokenSnapshot used = tokenManager.current(key);

HttpResponse response = send(request, used.accessToken());

if (response.statusCode() != 401) {
    return map(response);
}

if (!bearerChallengeSaysInvalidToken(response.headers())) {
    throw mapUnauthorized(response);
}

TokenSnapshot current = tokenManager.current(key);

TokenSnapshot replacement;
if (current.version() > used.version()) {
    // Another request already refreshed this token.
    replacement = current;
} else {
    replacement = tokenManager
            .refreshIfVersion(key, used.version())
            .join();
}

if (!retryPolicy.mayReplay(request)) {
    throw new AuthenticationRecoveryRequired(
            "Request cannot be replayed safely");
}

return sendOnceWithToken(request, replacement.accessToken());
~~~

Real implementations require exception mapping, timeouts, and body lifecycle handling. `sendOnceWithToken` must never trigger a nested refresh/retry chain.

### 7.3. Retry 401 at Most Once per Logical Attempt

If a request sent with the fresh token still returns 401, stop recovery. Record outcome `AUTH_REJECTED_AFTER_REFRESH` and investigate issuer/audience/scope/credentials. Never refresh a second time unconditionally.

## 8. Refresh-Token Rotation: Update as an Atomic Transaction

The authorization server may return a new access token together with a new refresh token:

~~~json
{
  "access_token": "access-test-2",
  "token_type": "Bearer",
  "expires_in": 900,
  "refresh_token": "refresh-test-2",
  "scope": "catalog.read"
}
~~~

In OAuth 2.0, responses may issue a new refresh token; when present, the client must replace the old refresh token per the token endpoint contract. Under rotation, the previous refresh token may be invalidated the instant the token endpoint accepts the request.

### 8.1. Never Write Access and Refresh Tokens Separately

Wrong:

~~~java
store.saveAccessToken(key, newAccessToken);
store.saveRefreshToken(key, newRefreshToken);
~~~

If the process crashes between those two calls, storage holds AT2 + RT1. Because the server already invalidated RT1, the next refresh fails.

Instead, perform a single transaction/CAS on the snapshot:

~~~java
TokenSnapshot replacement = new TokenSnapshot(
        tokenResponse.accessToken(),
        tokenResponse.refreshToken(),
        clock.instant().plusSeconds(tokenResponse.expiresIn()),
        normalizedScopes(tokenResponse.scope()),
        expected.audience(),
        expected.version() + 1);

boolean committed = tokenStore.compareAndSet(
        key, expected.version(), replacement);
~~~

If CAS fails, never overwrite a newer token with an older response. Re-read the current snapshot and check its version. Atomicity must be guaranteed by the real database/secure store; an in-JVM `synchronized` block does not protect multi-pod deployments.

### 8.2. Token Endpoint Response Omits `refresh_token`

OAuth providers do not necessarily issue a new refresh token in every response. Never blindly write `null` and erase the active refresh token when the contract specifies the existing token remains valid. The rule is: if the response supplies a new refresh token, update it; otherwise, follow the provider contract and preserve a consistent snapshot.

### 8.3. Rotation Reuse Detection

Some authorization servers detect reuse of an older refresh token and revoke the entire token family. Consequently, a refresh race does not merely fail a single request — it can invalidate the whole session. Never retry an old refresh token after receiving `invalid_grant`; transition to the recovery/re-auth flow per policy.

## 9. Refresh Timeouts and Unknown Outcomes

A difficult scenario:

1. Client sends RT1 to the token endpoint.
2. Authorization server succeeds and rotates RT1 to RT2.
3. The response carrying AT2/RT2 is lost on the wire.
4. Client sees only a timeout or connection reset.

The client **does not know** whether the server consumed RT1. This is `UNKNOWN_REFRESH_OUTCOME`, not proof that the token endpoint never processed the request.

### 9.1. Do Not Blindly Retry the Same Refresh Token

If rotation already happened, retrying RT1 can yield `invalid_grant` or trigger reuse detection. Do not apply an HTTP GET retry policy to a refresh-token POST by default.

### 9.2. Recovery Choices

- Authorization server defines a grace/reuse-detection window and explicit retry contract: follow the provider's exact policy.
- Token endpoint supports provider-backed operation ID/idempotency semantics: look up the result by operation.
- Secure shared state tracks in-flight refreshes: inspect the leader's/persisted result.
- No recovery guarantee exists: mark the credential state uncertain and require re-authentication/re-consent per product policy.

Client-side retries or distributed locks alone cannot synthesize exactly-once refresh; server-side semantics and durable coordination determine correctness.

### 9.3. Isolating Token Endpoint Timeouts

Token refresh is a separate dependency. Enforce:

- Short connect/TLS/response timeouts bounded by the logical deadline.
- Dedicated connection/client pools when isolation is needed.
- No recursive auth interceptor on the token endpoint.
- Bounded concurrency per token key.
- Dedicated token endpoint metrics rather than mixing them into resource API latency.
- Secret-safe error mapping and audit events.

## 10. Token Endpoint Must Never Invoke Its Own Refresh Interceptor

A dangerous misconfiguration reuses the same authenticated WebClient/RestClient for both resource APIs and the token endpoint. When the token endpoint returns 401 `invalid_client`, the interceptor mistakes it for an expired token and calls the token endpoint again, causing recursion.

~~~text
Resource client:
  Authorization: Bearer access-token
  401 invalid_token -> TokenManager

Token client:
  Client authentication (secret/private_key_jwt/mTLS)
  POST /oauth/token
  No resource-token refresh interceptor
~~~

Use a separate client or an explicit marker/context so token endpoint traffic never passes through resource refresh logic. Client credentials/token endpoint calls must use the proper client authentication method configured on the authorization server, never stuffing client secrets into URLs or logs.

## 11. Classifying Token Endpoint Errors

Token endpoints emit OAuth error responses; not every error is retryable.

| OAuth Error | Meaning | Operational Action |
| --- | --- | --- |
| `invalid_request` | Missing/extra/malformed parameters | Fix form/body/headers |
| `invalid_client` | Invalid client authentication | Inspect client ID, secret, private key, mTLS, and rotation |
| `invalid_grant` | Refresh grant/token no longer valid | Check revocation/expiry/rotation; re-auth per policy |
| `unauthorized_client` | Client unauthorized for grant | Fix authorization-server client config |
| `unsupported_grant_type` | Grant type unsupported | Use the registered flow |
| `invalid_scope` | Requested scope invalid | Fix scope configuration; never retry identically |
| HTTP 429 | Token endpoint rate limited | Follow provider `Retry-After` and deadline; do not retry stale token if outcome is unknown |
| HTTP 5xx | Authorization server error | Retry only when provider semantics guarantee the grant was unconsumed or recovery is idempotent |
| DNS/TLS/connect failure | Unknown whether server received request | Distinguish pre-send failures from unknown outcomes |

OAuth token errors normally return a JSON body with `error` and optionally `error_description`/`error_uri`. Never log `error_description` verbatim if it can expose identifiers or internal details; map to an allowlisted internal error code.

### 11.1. `invalid_client` Is Not `invalid_token`

`invalid_client` concerns client authentication at the token endpoint. Refreshing again with the same secret/certificate will not fix a misconfiguration. Inspect client ID, secret version, certificate expiry, `private_key_jwt` clock/claims, mTLS trust, and client registration.

### 11.2. `invalid_grant` Has Multiple Causes

`invalid_grant` can arise from an expired/revoked refresh token, an already rotated/consumed token, a token belonging to another client/session, or a disallowed grant. Never conclude every `invalid_grant` means "user typed the wrong password".

### 11.3. Do Not Wipe the Entire Token Cache When One Context Fails

If the Catalog audience token becomes invalid, do not clear tokens for Billing or another tenant. Invalidate/mark invalid only the affected `TokenKey` and credential version. Re-authentication may only be necessary for one subject/session.

## 12. Refresh Policy: When to Refresh, When to Stop?

A clear policy keeps every 401 from hammering the token endpoint:

~~~text
resource response
  |
  +-- 2xx / expected business response -> map result
  |
  +-- 403 -> authorization denied; no refresh
  |
  +-- 401
        |
        +-- challenge not understood -> report unauthorized; no blind refresh
        |
        +-- invalid_request -> fix request construction
        |
        +-- invalid_token
              |
              +-- current token version > used version
              |     -> retry once with current token if replay-safe
              |
              +-- no newer version
                    -> single-flight refresh once
                          |
                          +-- success -> retry once if replay-safe
                          +-- invalid_grant -> re-auth/recovery
                          +-- invalid_client -> configuration incident
                          +-- timeout/connection loss -> unknown outcome policy
                          +-- second 401 -> stop and investigate
~~~

### 12.1. Do Not Refresh on Every Endpoint/Status

Skip refresh logic for:

- Token endpoint requests.
- `403` `insufficient_scope`/authorization denial.
- `400` malformed request.
- `407` proxy authentication.
- DNS/connect/TLS failures without an HTTP 401 response.
- A generic 401 when the provider contract does not confirm refresh is valid.
- A request already retried with a refreshed token.

### 12.2. Proactive Refresh and Reactive Refresh Can Coexist

Preemptive refresh before expiry reduces 401 bursts, yet a reactive path remains needed because tokens can be revoked or signing keys rotated. Both paths must share the exact same `TokenKey`, single-flight coordinator, and version/CAS logic. Never maintain two independent refresh mechanisms.

### 12.3. Caller Deadlines Still Apply

If an inbound request only has 100 ms remaining in its deadline while refreshes average 300 ms, do not refresh/retry only to deliver a late result. Fail with a typed deadline/auth recovery outcome; background refresh is only appropriate if lifecycle and credential ownership permit running independently of the caller.

## 13. Retrying Requests After Refresh: Replay Safety Is Mandatory

401 is typically returned before the resource server executes a business action, yet clients must never assume this across every gateway/proxy/custom server. The request body may already have been streamed, a proxy might emit 401 after upstream processed work, or flawed implementations might still trigger side effects.

### 13.1. Replay Classification

| Request | After 401 `invalid_token` | Conditions |
| --- | --- | --- |
| GET/HEAD | Usually replayable | Bodyless or replayable body, allowed by policy |
| PUT/DELETE | Potentially idempotent per semantics, still verify | API contract, preconditions, and replayable body |
| POST create/payment | Do not replay by default | Idempotency key/contract and unknown-outcome handling |
| Streaming upload | Usually not auto-replayable | Repeatable body source and clear remote semantics |
| One-shot publisher/`InputStream` | Do not replay once consumed | Safely reconstruct body or reject retry |

### 13.2. Request Bodies Must Be Repeatable

A one-shot `InputStream`, file stream, or reactive publisher may already have been consumed on the first attempt. Never re-send the same object assuming it resets to byte zero. Build a fresh body publisher from an immutable command/file source or mark the request non-retryable.

### 13.3. Do Not Turn 401 Recovery into a Generic Retry Interceptor

Separate concerns:

- Authentication handler governs refresh and token versions.
- Retry policy determines whether an operation is replay-safe.
- Deadline policy caps overall time and attempt count.
- HTTP adapter rebuilds the request with the new token.
- Idempotency policy protects mutations.
- Error mapper classifies the final response.

A request may replay only when every policy permits it.

## 14. Token Cache Persistence and Multi-Instance Coordination

If a refresh token lives solely in one pod's memory, pod restarts lose state. If it lives in a shared database, multiple pods can read the same version and refresh concurrently.

### 14.1. Compare-and-Swap with Versioning

A token record may store:

~~~text
token_key_hash
access_token_ciphertext
refresh_token_ciphertext
expires_at
scope_set_hash
audience
version
updated_at
credential_state
refresh_operation_id (if supported)
~~~

`token_key_hash` contains no raw token; access/refresh tokens are encrypted via proper key management. Conditional database updates use `WHERE version = expectedVersion` so only one writer commits the next snapshot.

### 14.2. Distributed Leases Require Fencing

A lease can expire while the leader is still waiting on the token endpoint. A new leader may start refreshing before the old leader stops. Use monotonically increasing fencing/version tokens so storage rejects stale writers; never rely solely on a Redis TTL lock assuming it gives exactly-once behavior.

### 14.3. Never Keep Refresh Tokens in Unprotected Shared Caches

Refresh tokens typically outlive access tokens. Restrict access by service identity, encrypt at rest, audit reads/writes, rotate storage keys, control backup/restore, and never expose them in diagnostics.

### 14.4. Tenant/User Isolation

Each cache entry must strictly bind tenant/subject/audience/scopes. Never place raw tenant IDs or subjects in metric labels; use controlled identifiers/buckets in telemetry. Authorization decisions must still rely on exact identity inside the request context.

## 15. Clock Skew, Token Expiry, and Key Rotation

### 15.1. Refresh Before Expiry with a Safety Margin

For example, suppose a token has `expires_in=900` seconds. If the client expects an operation to take several minutes, refresh once remaining lifetime drops below a safety window derived from SLOs and issuer behavior. Never refresh on every request; reuse the cached token while sufficient lifetime remains.

### 15.2. Jitter to Avoid Synchronized Refreshes

Pods starting simultaneously or receiving identical TTLs can refresh all at once. Add jitter to the proactive refresh window while preserving deadlines and token version semantics. Jitter does not replace single-flight; it only spreads out proactive refresh timing.

### 15.3. JWT Signing Key Rotation

A resource server might not yet hold the newest JWKS key or still cache an old key. If `401`/`invalid_token` spikes right after key rotation:

- Check the issued token's `kid` against current public key-set metadata.
- Inspect issuer/JWKS cache refresh policies and propagation delays.
- Check clocks and TLS certificate/trust chains if validation fetches JWKS over HTTPS.
- Compare across instances/regions to spot uneven rollouts.
- Never weaken validation or accept `alg=none` as a workaround.

Clients should not adjudicate token signatures locally; verification belongs to the resource server. Clients record safe error rates/claims metadata and escalate evidence to the identity platform team.

### 15.4. Certificate/Client Secret Rotation

For mTLS or `private_key_jwt`, client credentials also have lifecycles. During a rollout, some pods may hold the old certificate while others hold the new one. Log an allowlisted `credential_version`/key identifier rather than private keys/secrets; plan rollout overlaps per authorization server policy.

## 16. Observability: Measuring Incidents Without Exposing Tokens

A sound 401 dashboard separates resource API traffic from the token endpoint.

### 16.1. Useful Metrics

| Metric | Meaning |
| --- | --- |
| `outbound_auth_401_total` | Resource 401 responses |
| `outbound_auth_403_total` | Resource 403 responses |
| `token_refresh_attempts_total` | Refresh leader attempts |
| `token_refresh_waiters_total` | Callers joining an in-flight refresh |
| `token_refresh_success_total` | Successful refreshes |
| `token_refresh_failure_total` | Refresh failures by bounded error class |
| `token_refresh_unknown_outcome_total` | Timeouts/resets leaving refresh outcome unknown |
| `token_refresh_duration_seconds` | Token endpoint exchange latency |
| `token_cache_hit_total` | Token cache hits |
| `token_early_refresh_total` | Refreshes triggered by expiry window |
| `auth_retry_total` | Resource request replays after refresh |
| `auth_retry_exhausted_total` | Still 401 after refresh/retry |

Metrics must use low-cardinality labels such as dependency, grant type, outcome class, client application alias, and region. Never use tokens, user IDs, raw tenant IDs, emails, subjects, or full URLs as labels.

### 16.2. Safe Log Events

~~~json
{
  "event": "outbound_auth_recovery",
  "dependency": "catalog",
  "route": "/v1/items/{id}",
  "token_key_alias": "catalog-service-account",
  "token_version_used": 7,
  "token_version_current": 8,
  "http_status": 401,
  "challenge_error": "invalid_token",
  "action": "reuse_newer_token",
  "attempt": 2,
  "outcome": "success"
}
~~~

`token_key_alias` must be an alias that avoids leaking tenants/subjects. Never log `Authorization`, `Cookie`, access tokens, refresh tokens, client secrets, private keys, signed client assertions, raw token response bodies, or unsanitized exception messages.

### 16.3. Trace Spans

~~~text
CatalogHttpAdapter.getItem
  ├─ resource.http.attempt (401)
  ├─ token_manager.singleflight_wait
  ├─ authorization_server.token_refresh
  └─ resource.http.attempt (200)
~~~

Do not emit a synthetic token endpoint call span for every waiter. Waiters can emit a `singleflight_wait` span linked to the leader's refresh span; only the leader executes the token endpoint exchange. Trace attributes must contain zero credentials.

### 16.4. Alert on Both Ratio and Volume

A high 401 ratio on a low-traffic route might merely be an expired test token; a sudden surge in refresh failures across every dependency could signal an identity platform outage. Combine ratios, absolute counts, and affected dependencies/regions, with separate alerts for `invalid_client`, `invalid_grant`, and unknown outcomes.

## 17. Runbook: Investigating Repeated 401s

When an alert fires, proceed systematically to isolate scope.

### 17.1. Determine Scope

- One dependency or every upstream?
- One tenant/subject or all callers?
- One pod/region or the entire deployment?
- Strictly following a deploy, credential rotation, or key rotation?
- Are 401s coming from the resource server or the token endpoint?
- Are 403s rising concurrently?
- Are requests with the same token version succeeding on other pods?

### 17.2. Inspect Resource Requests

- Is the `Authorization` header attached?
- Does the scheme match `Bearer` or the contract scheme?
- Is a proxy/gateway stripping headers?
- Was the token issued for the right audience/issuer?
- Are scopes/roles/tenants correct?
- Are token versions/expiries consistent across pods?
- Does `WWW-Authenticate` report `invalid_token`, `insufficient_scope`, or another challenge?

Never pull raw tokens from logs to inspect; use safe metadata or approved identity-provider tooling.

### 17.3. Inspect Refresh Operations

- How many refresh leaders and waiters exist per token key?
- Are duplicate refresh requests carrying the same refresh token version?
- Does the token endpoint return `invalid_grant`, `invalid_client`, `429`, or `5xx`?
- Was the refresh token rotated, revoked, or expired?
- Are AT and RT committed atomically?
- Are stale pods overwriting newer snapshots?
- Are timeouts/connection resets producing unknown outcomes?
- Does the client have a recursive refresh interceptor or retry loop?

### 17.4. Recovery Actions

- `invalid_client`: roll back/fix client credentials/certificate registration; never delete user sessions.
- `invalid_grant`: trace the revoked token family/session; re-auth the proper user/service identity rather than replaying stale RTs.
- `insufficient_scope`/403: adjust grants/policies instead of refreshing the same scopes.
- Audience/issuer mismatch: fix token request/resource configuration.
- Signing key propagation: coordinate identity/resource-server rollout and JWKS cache policy.
- Unknown refresh outcome: invoke recovery contract or require re-auth; stop continuously retrying old RTs.
- Token store CAS/persistence failure: protect snapshots, halt refresh storms, and restore from the authoritative secure source.

### 17.5. Post-Recovery

Monitor 401/403 ratios, refresh leaders, `invalid_grant`, token endpoint latency, auth retries, affected tenants, and resource API success. Verify only one refresh leader operates per token key within the chosen coordination scope. Confirm zero credentials appeared in logs/traces.

## 18. Three Common Incident Scenarios

### 18.1. Token Endpoint Rotates RT Yet the Response Times Out

**Symptom:** Resource API returns 401; client sends a refresh request; token endpoint misses its response deadline; retrying with the old refresh token returns `invalid_grant`.

**Hypothesis:** The authorization server consumed the old refresh token and rotated to a new one, yet the response dropped in transit. The client cannot determine the server-side result.

**Investigation:** Inspect token endpoint logs/traces via a sanitized operation correlation ID; verify whether the server recorded refresh success; review rotation/reuse policy, grace windows, and recovery APIs; verify whether the client auto-retried POST refresh on socket reset; inspect whether the token store persisted a new snapshot.

**Recovery:** Halt retries with the old refresh token. Use provider-supported recovery if offered; otherwise mark credentials uncertain and trigger re-auth/re-consent for that session. Post-incident, introduce single-flight, durable operation state, or a token broker if deployments share a refresh-token family.

### 18.2. `invalid_client` After Credential Rotation

**Symptom:** Resource calls gradually fail with 401; token endpoint returns `invalid_client`; existing pods still pass while newly rolled-out pods fail.

**Hypothesis:** Secret/certificate rotation drifted out of sync; new pods use an unregistered credential version or old pods still carry an expired key.

**Investigation:** Compare credential version aliases against pod rollout times; verify client registration, certificate chains/expiries, mTLS trust, and `private_key_jwt` claims/clocks; verify whether the authorization server accepted both old/new credentials during an overlap window; separate `invalid_client` from `invalid_grant`.

**Recovery:** Roll back/fix client credential configuration per change procedures. Use overlap windows if supported by the provider; never emit new secrets in logs. Never delete user refresh tokens since `invalid_client` is a client authentication failure, not necessarily a revoked user grant.

### 18.3. 401 Only on One Audience or Tenant

**Symptom:** Catalog calls succeed, Billing calls fail with 401/403, and both share the same token cache.

**Hypothesis:** A Catalog token was sent to Billing, or the cache key lacks audience/tenant/scope.

**Investigation:** Compare requested resource/audience against issued token metadata; verify which adapter attaches `Authorization`; audit token cache keys and qualifiers; confirm tenant/subject/scope contexts are unmixed.

**Recovery:** Partition token keys by issuer/client/tenant/audience/scopes/subject. Bind distinct credential providers per upstream security boundary. Evict/reissue only the misscoped entry instead of clearing the entire cache.

## 19. Protecting Tokens and Logs During Investigation

### 19.1. Never Write Secrets into Logs or Traces

Strictly never log access tokens, refresh tokens, `Authorization`/`Proxy-Authorization` headers, client secrets, private keys, signed client assertions, cookies/session IDs, raw token endpoint bodies, unsanitized exception messages, or URL queries holding credentials/sensitive user data.

Log safe aliases, token versions, expiry buckets, audience aliases, challenge error codes, and operation outcomes.

### 19.2. Never Send Refresh Tokens to Resource Servers

Send refresh tokens strictly to the trusted token endpoint over TLS. Resource clients must never dump the credential store into default headers. Never forward refresh tokens across redirects, untrusted proxies, or arbitrary URIs.

### 19.3. Token Storage

- Encrypt at rest using KMS/HSM/suitable key management.
- Restrict access by service identity and audit reads/writes.
- Rotate storage keys and control backup/restore.
- Never export tokens in diagnostics.
- When credentials are revoked, mark the exact key/version invalid and delete safely per policy.
- Restoring an older refresh token snapshot may be unusable post-rotation; maintain a recovery procedure.

### 19.4. Sender-Constrained Tokens and mTLS

If the authorization server issues sender-constrained tokens (e.g., certificate-bound or DPoP-bound), tokens only work alongside the matching proof/key. Both the cache key and request context must capture the token binding identity. Never copy tokens between workloads holding different keys; 401 can stem from proof/key mismatch rather than expiry.

## 20. Testing 401 and Refresh Concurrency

Fake servers help reproduce races and error responses without touching production authorization servers.

### 20.1. Testing Single-Flight

Use a barrier/latch so N concurrent requests receive 401 on the same token version simultaneously. Have the fake token endpoint return a new token after a controlled delay. Assert:

- Only one refresh leader executes per `TokenKey` in a process.
- All waiters receive the identical token snapshot/version.
- A different `TokenKey` does not join the shared future.
- Canceling one waiter's future does not cancel the leader refresh.
- A stale request returning 401 after refresh reuses the newer token version without triggering another refresh.
- Refresh failures fan out to waiters and remove the in-flight entry so subsequent recovery can retry per policy.

### 20.2. Testing Rotation Atomicity

Stub the token endpoint to return AT2 + RT2. Assert the token store commits both within one version update. Deliberately trigger CAS or storage failures in separate tests; the client must neither publish an unpersisted snapshot nor overwrite a newer version.

### 20.3. Testing OAuth Errors

- `invalid_grant`: never retries the same refresh token endlessly; routes to re-auth/recovery.
- `invalid_client`: never loops refreshes; raises a configuration incident.
- `insufficient_scope`/403: never calls the token endpoint.
- `invalid_token`: refreshes/retries at most once per policy.
- 401 with fresh token: stops and reports `AUTH_REJECTED_AFTER_REFRESH`.

### 20.4. Testing Unknown Outcomes on Timeout

Configure a fake token server that records receipt and commits token rotation, then deliberately closes the socket before sending a response. Assert the client records `UNKNOWN_REFRESH_OUTCOME` and does not resend the stale refresh token unless the provider contract guarantees idempotent recovery.

### 20.5. Testing Multi-Pod Coordination

A `ConcurrentHashMap` unit test does not prove distributed coordination. If a refresh token is shared across pods, run integration tests with the real shared store/lease/fencing or token broker; simulate two leaders reading the same version and ensure only one CAS commits. Also test a leader pausing past lease TTL and returning as a stale writer.

## 21. Credential Recovery Workflow and User Communication

| Cause | Appropriate Recovery |
| --- | --- |
| Expired access token, valid refresh | Single-flight refresh |
| Expired/revoked refresh token | Re-auth/re-consent per session |
| `invalid_client` | Fix service credentials/certificates |
| `insufficient_scope` | Update grants/permissions through authorization workflow |
| Wrong audience/issuer | Fix token/resource configuration |
| JWKS propagation/key rotation | Fix rollout/cache on resource server |
| Unknown refresh outcome | Provider recovery or mark uncertain/re-auth |
| Tenant context mismatch | Restore tenant binding; never borrow another tenant's token |
| Clock skew | Sync time services and tune safety margin |

Service-to-service client credentials flows recover via refreshed client credentials; delegated user refresh tokens may require user login/consent. Never show "Please log in again" for a service account hitting `invalid_client`; that is an application operational incident.

Credential states may include:

~~~text
ACTIVE
REFRESH_IN_PROGRESS
UNKNOWN_REFRESH_OUTCOME
REAUTH_REQUIRED
CLIENT_CONFIGURATION_ERROR
REVOKED
~~~

State transitions require clear ownership, timestamps/versions, and recovery paths. Never let `UNKNOWN_REFRESH_OUTCOME` degrade into an endless refresh loop; require operator/user action or provider reconciliation. User-facing messages should state that the session needs re-authentication or the operation could not finish right now; never expose raw OAuth errors, internal token endpoint URLs, or token fragments in the UI.

## 22. Anti-Patterns Causing 401 Storms

| Anti-Pattern | Consequence | Fix |
| --- | --- | --- |
| Every 401 refreshes independently | N refresh calls for one token | Single-flight per `TokenKey` |
| One global refresh future for all users | Cross-user/tenant token leak | Key by full security context |
| No version check on stale 401s | Re-refreshes a brand-new token | Compare used vs. current version |
| Retrying stale refresh token after timeout | `invalid_grant`/reuse detection | Unknown outcome recovery |
| Writing AT and RT separately | Inconsistent snapshot | Atomic transaction/CAS |
| Stale pod overwrites newer token | Credential rollback | Version/fencing |
| Refreshing on every 401 | Refresh loops, wrong grant | Parse challenge and policy |
| Refreshing on 403 `insufficient_scope` | Permissions never change | Fix scope/grant |
| Using resource client for token endpoint | Recursive interceptor | Separate token client |
| Blindly retrying POST after auth failure | Duplicate side effects | Replay safety/idempotency |
| Caching tokens solely by client ID | Wrong tenant/audience | Complete `TokenKey` |
| Logging `Authorization`/token bodies | Credential compromise | Redaction/secret-safe telemetry |
| Disabling TLS verification to fix token endpoint | MITM exposure | Fix trust/certs properly |
| Refreshing in lockstep at pod startup | Token endpoint burst | Jitter + single-flight/distributed coordination |
| Relying on in-memory locks for multi-pod | Pods still race refreshes | Shared coordinator/token broker |
| Flushing entire cache when one audience fails | Widespread outage | Invalidate exact `TokenKey` |
| Retrying `invalid_client`/`invalid_grant` | Extra load, never self-heals | Separate permanent vs. transient |
| Canceling waiter cancels shared future | Other callers fail needlessly | Dependent future per waiter |

## 23. Production Checklist

1. Are HTTP 401, 403, 407, and transport failures clearly separated?
2. Is resource API 401 checked against `WWW-Authenticate`/provider contracts?
3. Do only `invalid_token` or confirmed eligible cases trigger refresh?
4. Does 403 `insufficient_scope` halt refresh and route to authorization handling?
5. Does the token cache key include issuer/client/tenant/audience/scopes/subject/binding as required?
6. Are access and refresh tokens stored securely and excluded from logs?
7. Does proactive refresh apply an appropriate safety margin and jitter?
8. Does single-flight coalesce requests per `TokenKey` within a JVM?
9. Is waiter cancellation decoupled from leader refresh?
10. Do stale 401 responses perform a version check to reuse newer tokens?
11. Is a logical request capped to a maximum number of refreshes/retries?
12. Do retries only proceed when request bodies are replayable and operations are replay-safe?
13. Do POST mutations carry stable idempotency contracts/keys?
14. Does refresh-token rotation update snapshots atomically via CAS?
15. Do multi-pod topologies use suitable distributed coordination, token brokers, or fencing?
16. Is the token endpoint client isolated from the resource auth interceptor?
17. Does refresh timeout/connection loss map to a dedicated `UNKNOWN` outcome?
18. Does the client avoid blindly retrying stale refresh tokens after unknown outcomes?
19. Are `invalid_client`, `invalid_grant`, `invalid_scope`, and `429`/`5xx` mapped distinctly?
20. Are token endpoint deadlines, concurrency, and pools bounded?
21. Are clock skew and issuer/audience/scope/JWKS rotations observable?
22. Do metrics separate resource 401s from token refresh leaders/waiters/successes/failures?
23. Are labels, traces, and logs redacted and low-cardinality?
24. Does the runbook distinguish credential config incidents from user re-auth?
25. Do tests cover concurrent 401s, stale responses, token rotation, and unknown outcomes?
26. Are CI tests strictly free of production tokens, client secrets, and certificates?
27. Does re-authentication/credential recovery preserve the exact tenant/subject context?

## 24. Standards and Official API References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): 401/403/407 statuses and HTTP authentication semantics.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Authorization Bearer, `WWW-Authenticate`, and `invalid_token`/`insufficient_scope`.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): refresh token grant, token endpoint, and error responses.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): refresh token rotation, replay detection, and sender-constrained tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof-bound access tokens.
- [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html): ID tokens, issuer, audience, and authentication context.
- [OAuth 2.0 Token Introspection — RFC 7662](https://www.rfc-editor.org/rfc/rfc7662): inspecting opaque/reference token state when supported by the provider.
- [Spring Security — OAuth2 Client](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/index.html): authorized clients, token acquisition, and client integrations.
- [Spring Security — Reactive OAuth2 Client](https://docs.spring.io/spring-security/reference/reactive/oauth2/client/index.html): reactive client/token management.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): storage, rotation, and access controls.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): secret redaction and safe logging.

Apply the exact authorization server/provider contract and library version in use. Refresh token rotation, grace windows, `invalid_grant` semantics, and retry guarantees vary across providers; never assume idempotent refresh unless documentation/contracts explicitly state so.

## 25. Remember

1. **401 does not always mean token expiration**; inspect challenges, issuer, audience, scope, and credential paths.
2. **403 is typically an authorization denial**, unsolvable by refreshing the same permissions.
3. **A token key represents a security context** encompassing tenant/audience/scope/subject and required bindings.
4. **Single-flight** prevents multiple requests from refreshing the same token concurrently within a coordination scope.
5. **Version checks** stop stale 401s from re-refreshing after a newer token has already been stored.
6. **Refresh-token rotation requires atomic updates** of access and refresh tokens together.
7. **A timeout during refresh may leave an unknown outcome**; never blindly retry the old token.
8. **In-JVM single-flight does not suffice for multi-pod deployments** sharing a refresh token.
9. **Isolate the token endpoint from resource refresh interceptors** to avoid recursion.
10. **Request replay requires idempotency, repeatable bodies, and remaining deadlines**, not merely a 401.
11. **`invalid_client`, `invalid_grant`, `insufficient_scope`, and `invalid_token` are distinct failure classes**.
12. **Observe token versions and outcomes, never token values**; keep credentials out of logs and traces.
13. **Correct recovery matches credential ownership**: fix service config, repair grants, reconcile with the provider, or prompt user re-auth.
14. **Test concurrency, rotation, cancellation, and unknown outcomes** before shipping a refresh manager to production.

Repeated 401s usually indicate uncoordinated token lifecycles, request identities, or callers. When clients classify challenges, key token caches by security context, coordinate refreshes with single-flight/versioning, and commit rotations transactionally, systems recover cleanly without refresh storms, revoked token families, or leaked credentials.
