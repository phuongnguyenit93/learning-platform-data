# Refresh Tokens and Renewing Access Tokens According to OAuth Flow Capabilities

## 1. Context: Access Token Expires While the User Should Not Re-Login Yet

This lesson belongs to the **Authentication** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. When designing an HTTP client for service integration, the application must manage URIs, methods, headers, responses, authentication, timeouts, retries, and connections. Under OAuth 2.0, access tokens are typically short-lived; a refresh token (when issued by the authorization server) lets the client obtain a new access token without forcing the user through the entire authorization flow again.

For example, an order management application calls a Partner API using a Bearer token. The access token expires after 10 minutes, yet the user remains logged in and access has not been revoked. The app can use its refresh token at the **authorization server** to get a new access token, then continue calling the **resource server**. These two destinations serve distinct roles:

- **Access token** is sent to the resource server to access authorized resources.
- **Refresh token** is sent only to the authorization server's token endpoint to obtain new tokens.
- **Client credentials** authenticate the client to the authorization server when required by client type and token policy.
- **User authorization** defines what permissions the user consented to; refresh tokens never expand those permissions on their own.

After this lesson, you will be able to distinguish both token types, determine which flows issue refresh tokens, execute a refresh grant, manage rotation and caching, handle concurrent requests, classify 401/403, and integrate Spring Security OAuth2 Client.

**Scope:** OAuth 2.0 per RFC 6749, Bearer tokens per RFC 6750, Java 17+, and Spring Security OAuth2 Client compatible with your project's Spring Boot version. Provider extension details and policies must be checked against your authorization server and locked library versions. Never assume every provider shares the same refresh token policy.

## 2. Access Tokens and Refresh Tokens Have Different Jobs

```mermaid
sequenceDiagram
    participant C as OAuth client / app
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>AS: Authorization flow / token request
    AS-->>C: Access token + optional refresh token
    C->>RS: API request with Bearer access token
    RS-->>C: Resource response
    Note over C: Access token nears expiry
    C->>AS: grant_type=refresh_token + refresh_token
    AS-->>C: New access token + optional new refresh token
    C->>RS: Next request with new access token
    RS-->>C: Resource response
```

| Property | Access token | Refresh token |
|---|---|---|
| Purpose | Access the resource server | Obtain a new access token at the authorization server |
| Destination | `Authorization` header to allowed target APIs | Form body of token request to the token endpoint |
| Lifetime | Usually shorter, decided by authorization server | Can be longer; may expire or be revoked |
| Permissions | Granted scopes/audience/resources | Continues existing authorization within policy bounds |
| Sensitivity | Sensitive | **Highly sensitive**, as it can mint new access tokens |
| Call API directly? | Yes, if valid for the API | No |

**Never send a refresh token in the `Authorization` header to a resource API.** Resource servers are not meant to receive refresh tokens. Never attach refresh tokens in generic request interceptors or WebClient filters.

### 2.1. Refresh tokens are not always issued

Refresh tokens are optional depending on the authorization server and grant:

- **Authorization Code Grant:** the server may issue a refresh token when policy, consent, and client config allow.
- **Device Authorization Grant:** may issue a refresh token depending on server policy.
- **Client Credentials Grant:** normally the client obtains a new access token via the `client_credentials` grant itself when the old one expires; never assume a refresh token exists.
- **Implicit Grant:** unsuitable for new applications; never design refresh tokens around it.
- **Password Grant:** dropped from modern OAuth recommendations; never use it as the foundation for new designs.

If client credentials lacks a refresh token, **acquire a new access token via the client credentials flow**. Never invoke a refresh grant with a nonexistent refresh token.

### 2.2. Refreshing does not expand scopes

The refresh grant is not a way to request arbitrary additional permissions. Under OAuth 2.0, if a client includes `scope` during refresh, requested scopes must not exceed those granted in the original authorization. If omitted, the authorization server applies the original scope per its rules.

Beyond scope, the authorization server/resource server may bind tokens to an audience, resource, tenant, client, or sender constraint. An access token issued for the Inventory API does not grant permission to call the Payment API.

### 2.3. Client authentication differs from user authorization

A confidential client may need to authenticate at the token endpoint using HTTP Basic, `private_key_jwt`, mTLS, or another registered method. This represents the **application** identity, distinct from user authorization.

Never place a client secret into a public browser/mobile app as if it were a confidential client. Public clients cannot reliably hold static client secrets; using refresh tokens in public clients requires extra server-enforced safeguards such as rotation or sender-constrained tokens.

## 3. How Does the Refresh Token Grant Work?

When an access token nears expiry, the client sends an `application/x-www-form-urlencoded` token request to the **token endpoint**:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-authentication>

grant_type=refresh_token&refresh_token=<refresh-token>
```

The authorization server verifies:

1. Whether the refresh token is valid, unexpired, and neither revoked nor reused.
2. Whether the refresh token was issued to the authenticating client.
3. Whether the underlying authorization/consent remains valid.
4. Whether requested scope/resource/audience stay within permitted bounds.
5. Whether extra policies (rotation, mTLS/DPoP binding, tenant/session policy) are satisfied.

A general success response looks like:

```json
{
  "access_token": "<new-access-token>",
  "token_type": "Bearer",
  "expires_in": 600,
  "refresh_token": "<new-refresh-token>",
  "scope": "orders.read inventory.read"
}
```

Exact fields depend on the authorization server. The `refresh_token` field in the response **may or may not be present**. If the server issues a new refresh token via rotation, the client must persist the new token and stop using the old one per contract. If the server omits a new token, do not delete the old one yourself unless policy/provider dictates otherwise.

### 3.1. What the client must do after a success response

- Verify the response came from the right HTTPS token endpoint with proper client authentication.
- Validate `token_type`, `access_token`, `expires_in`, and contract-required fields.
- If a new refresh token is returned, **replace the old token safely and durably** before subsequent requests use the updated state.
- Compute the next refresh time earlier than expiry by a buffer margin.
- Update the token cache scoped by principal/client registration/tenant/scope/resource.
- Never log access tokens, refresh tokens, client secrets, or raw token responses.
- Never return the token response to browser/API callers unless explicitly part of the product contract.

### 3.2. Token request example with RestClient

Example for a confidential client permitted to use HTTP Basic at the token endpoint. Use TLS and obtain secrets from a secret manager/protected configuration; never hardcode secrets in source code.

```java
import com.fasterxml.jackson.annotation.JsonProperty;
import org.springframework.http.MediaType;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;
import org.springframework.web.client.RestClient;

public final class OAuthTokenEndpointClient {

    public record TokenResponse(
            @JsonProperty("access_token") String accessToken,
            @JsonProperty("token_type") String tokenType,
            @JsonProperty("expires_in") Long expiresIn,
            @JsonProperty("refresh_token") String refreshToken,
            @JsonProperty("scope") String scope) {}

    private final RestClient tokenClient;
    private final String clientId;
    private final String clientSecret;

    public OAuthTokenEndpointClient(
            RestClient tokenClient,
            String clientId,
            String clientSecret) {
        this.tokenClient = tokenClient;
        this.clientId = clientId;
        this.clientSecret = clientSecret;
    }

    public TokenResponse refresh(String currentRefreshToken) {
        MultiValueMap<String, String> form = new LinkedMultiValueMap<>();
        form.add("grant_type", "refresh_token");
        form.add("refresh_token", currentRefreshToken);

        return tokenClient.post()
                .uri("/oauth2/token")
                .headers(headers -> headers.setBasicAuth(
                        clientId, clientSecret))
                .contentType(MediaType.APPLICATION_FORM_URLENCODED)
                .body(form)
                .retrieve()
                .body(TokenResponse.class);
    }
}
```

`tokenClient` must be created with a `baseUrl` pointing to a trusted token endpoint host and a request factory configured with connect/response timeouts. Secrets should come from a secret manager or equivalent secret mechanism; the constructor merely illustrates dependency injection.

**Limitations of this example:** it does not yet handle rotation persistence, refresh concurrency, `invalid_grant`, timeouts after the server rotated the token, scope validation, or retries. Never place this method inside a per-request interceptor; place it inside a stateful, coordinated token manager.

### 3.3. Client authentication is not always HTTP Basic

An OAuth client may authenticate at the token endpoint using its registered method: `client_secret_basic`, `client_secret_post`, `private_key_jwt`, mTLS, or another provider-defined method. Use the exact registered method. Never put the client secret in the form body if the provider expects HTTP Basic/private-key/mTLS.

Public clients lack confidential secrets. For public clients, pass `client_id` per contract and apply the refresh token protections required by the authorization server; never invent a static client secret to mimic a confidential client.

## 4. Rotation: The Old Refresh Token May Be Invalidated

With **refresh token rotation**, each successful refresh causes the authorization server to issue a new refresh token and invalidate the previous one. This limits exposure from a stolen refresh token: if the old token is replayed, the server can detect reuse and revoke the entire token family/session.

```mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    C->>AS: Refresh with RT-1
    AS->>AS: Validate RT-1, mark as used
    AS-->>C: AT-2 + RT-2
    Note over C: Persist RT-2, stop using RT-1
    C->>AS: Refresh with RT-2
    AS-->>C: AT-3 + RT-3
```

**Client rule:** when a response includes a new refresh token, replace the current token per contract. Never retain the old token as a fallback and retry it after a successful rotation; the old token may already be invalid and reusing it can trigger reuse detection.

### 4.1. Risk of losing the refresh response

1. Client sends refresh with RT-1.
2. Authorization server accepts RT-1, issues AT-2 and RT-2, and invalidates RT-1.
3. The response is lost before the client saves RT-2.
4. Client still holds only RT-1.
5. Client retries RT-1; the server may return `invalid_grant` or detect reuse and revoke the session/token family.

This is an indeterminate outcome in the **token lifecycle**. Never retry old refresh tokens endlessly. Recovery depends on the provider: there may be a grace window, rotation reuse detection, token family revocation, or a requirement for the user to re-authenticate. Consult the authorization server documentation.

### 4.2. Saving the new token must be an atomic update

Minimum token state may include:

```text
registration_id
principal_or_subject_id
tenant_id (if applicable)
access_token (secret)
access_token_expires_at
refresh_token (secret)
token_version / generation
updated_at
```

When rotation occurs, update the access token, expiry, new refresh token, and generation as a **single controlled write**. Never write the new access token in one record while leaving the old refresh token in another, as restarts or concurrent requests could observe a mismatched pair.

When storing tokens in a database, protect token columns with encryption at rest/KMS, least-privilege permissions, and auditing. When storing only in an in-memory cache, accept that process restarts lose state or require reloading from a secure store.

### 4.3. Grace periods are not universally guaranteed

Some authorization servers provide a brief grace window allowing an old token to succeed during races; others detect reuse and immediately revoke the entire token family. Clients must never assume a grace period exists. Even if the provider supports a grace window, understand its exact duration, behavior, and limits—and still enforce single-flight refresh to minimize races.

## 5. Concurrent Refreshes: Many Requests Spotting Expiry Together

Suppose 50 inbound requests all use access token AT-1. As it nears expiry, all 50 trigger refreshes using RT-1. Without coordination, multiple concurrent refresh requests send the same RT-1. One succeeds while the others risk `invalid_grant` or reuse detection. If the provider revokes the token family, the entire session is lost.

**In-process solution: single-flight refresh.** Callers sharing a token key await one in-flight refresh future/promise; only one request goes to the token endpoint.

```mermaid
sequenceDiagram
    participant R1 as Request 1
    participant R2 as Request 2
    participant R3 as Request 3
    participant M as Token manager
    participant AS as Authorization Server
    R1->>M: AT-1 near expiry
    R2->>M: AT-1 near expiry
    R3->>M: AT-1 near expiry
    M->>AS: Refresh with RT-1
    AS-->>M: AT-2 + RT-2, RT-1 rotated
    M-->>R1: AT-2
    M-->>R2: AT-2
    M-->>R3: AT-2
```

### 5.1. Single-flight pattern in the JVM

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.function.Supplier;

public final class SingleFlight<K, V> {
    private final ConcurrentHashMap<K, CompletableFuture<V>> inFlight =
            new ConcurrentHashMap<>();

    public CompletableFuture<V> execute(
            K key, Supplier<V> action) {

        CompletableFuture<V> shared = inFlight.computeIfAbsent(
                key, ignored -> {
                    CompletableFuture<V> future =
                            CompletableFuture.supplyAsync(action);
                    future.whenComplete((value, error) ->
                            inFlight.remove(key, future));
                    return future;
                });

        return shared.thenApply(value -> value);
    }
}
```

This is an **illustrative pattern**, not a production-ready token manager: `supplyAsync` defaults to the common pool; you need a dedicated executor, timeouts, cancellation handling, and lifecycle management. `computeIfAbsent` coalesces callers within **one JVM**; it does not coordinate across multiple pods. Also decouple caller futures from the shared refresh future: cancelling one caller should not accidentally cancel a refresh serving other callers.

A real implementation typically keeps one shared future per key (registration + principal + tenant + resource/scope), runs on a managed executor, and persists token state atomically before completing the future.

### 5.2. Multiple replicas require shared coordination

With multiple pods, per-pod in-memory single-flight still lets every pod refresh the same RT-1 concurrently. Coordination options include:

- Distributed lock with lease/fencing token per token record.
- Optimistic locking/versioning on the token row so only one updater commits the new generation.
- A centralized token broker/service responsible for refreshes.
- A provider rotation grace/idempotency contract explicitly permitting concurrent refreshes.

**A distributed lock does not by itself solve lost responses after rotation.** If the lock holder crashes after the server rotates RT-1 to RT-2 but before persisting RT-2, lease expiration alone will not recover the new token. Prepare a recovery policy per provider and handle the `UNKNOWN` state.

### 5.3. Avoid refreshing on every 401 without checking state

If the resource server returns 401, multiple in-flight requests may notice the invalid token simultaneously. Use single-flight refresh, and once a new token arrives, replay only eligible requests. If a request tried token version 7 while the token store now holds version 8, reuse version 8 instead of triggering another refresh.

## 6. Caching Access Tokens and Refresh Timing

Access tokens normally include `expires_in` in seconds from issuance. Clients should refresh **before** expiration so requests do not hit the resource server right as the token expires.

```text
refresh_at = issued_at + expires_in - safety_skew
```

For example, with a 600-second lifetime and a 30-second safety skew, the client can start refreshing after roughly 570 seconds. Choose the skew based on latency, clock differences, token endpoint load, and policy; avoid refreshing so early that token requests spike unnecessarily.

### 6.1. Use monotonic time to measure lifetime in-process

Inside a JVM, use `System.nanoTime()` to measure elapsed time since receiving the token; never rely solely on `currentTimeMillis()` for duration comparisons because wall clocks can be adjusted.

The token response `expires_in` is the primary contract source. If an access token is a JWT, its `exp` claim can serve as an auxiliary check after proper token validation, **never by decoding an unverified JWT and trusting it**. Opaque tokens expose no readable `exp` claim to the client; never assume all access tokens are JWTs.

### 6.2. Cache keys must isolate identity and permissions

Never cache a single access token globally for all callers. Cache keys may need:

- Client registration / issuer.
- Principal or subject (for delegated/user tokens).
- Tenant/account when permissions are partitioned.
- Granted scopes or requested scope set.
- Resource/audience when the authorization server supports resource-specific tokens.

Omitting principal/tenant from the cache key risks serving user A's token to user B. Sharing a single broad-scoped token across all APIs grants excessive privileges. Treat the token cache as part of the **security boundary**.

### 6.3. Early refresh and jitter

Multiple pods starting up or receiving tokens simultaneously can all refresh at the exact same instant. Add small jitter to refresh timing to spread load without cutting past the expiry safety margin. Never let jitter push a refresh past token expiration.

## 7. 401, 403, and OAuth Errors: Classify Before Refreshing

A resource server may return 401 because the access token is missing, expired, or invalid. With Bearer tokens, `WWW-Authenticate` may specify errors like `invalid_token`. A 403 usually indicates a valid token lacking permissions/scopes or denied by policy; refreshing the token will not grant new permissions.

| Outcome | Typical meaning | Action |
|---|---|---|
| `HTTP 401 + Bearer invalid_token` | Token missing/expired/invalid per resource server | May refresh once if refresh token is valid and flow supports it. |
| `HTTP 401` due to missing Authorization | Client failed to attach token or provider inactive | Fix wiring/injection; do not blindly loop refreshes. |
| `HTTP 403 / insufficient_scope` | Token lacks needed permissions | Never refresh infinitely; obtain proper scope/consent/role. |
| Token endpoint `invalid_grant` | Refresh token expired, revoked, invalid, reused, or grant ended | Re-authenticate/re-authorize per contract; never loop with same token. |
| Token endpoint `invalid_client` | Wrong client authentication or client disabled | Fix credentials/client registration; do not retry continuously. |
| `HTTP 429/503` at token endpoint | Authorization server rate-limiting/overloaded | Bounded backoff, deadline, retry budget; retain current token if still valid. |
| TLS/DNS/connect timeout | Cannot establish/complete connection to token endpoint | Classify as transport error; do not assume refresh token was revoked over a network fault. |

**Never refresh on every 401 unconditionally.** If the new token still lacks the right scope or audience, retrying the resource request only wastes load. Allow at most one controlled refresh/replay for eligible token errors; if 401 persists, stop and report authentication failure.

### 7.1. `invalid_grant` signals authorization state

When the token endpoint returns `invalid_grant`, the refresh token may be expired/revoked, rotated and reused, or the grant/session may have ended. The client should:

1. Stop using the rejected refresh token.
2. Mark the authorized client/credential state as requiring reauthorization per contract.
3. Never log the refresh token or raw form request.
4. For delegated users, prompt the user to re-authorize/re-login via the proper UX.
5. For service account/client flows, check client registration/policy and token re-issuance procedures.
6. Never delete business data or assume prior requests failed; a refresh failure does not undo side effects already committed on the resource server.

### 7.2. Resource server 401 right after refresh

A 401 after refresh can stem from wrong audience/resource on the new token, API cache/JWKS/clock skew, stripped/overwritten Authorization headers, wrong subject/tenant, or outright server rejection. Never loop refreshes endlessly. Log token generation/registration (never the token value), status, redacted `WWW-Authenticate`, and endpoint template; halt after one recovery attempt per policy.

## 8. Replaying Requests After Refresh: Only When Safe

Clients often want to refresh on a resource API 401 and resend the request. These are two separate HTTP exchanges: resource request with the old token, refresh at the token endpoint, then replay of the resource request with the new token.

Replay is valid only when the request **caused no side effects** or the API supports idempotency. GETs are usually replayable; a payment POST whose server execution status is unknown must never be replayed blindly.

Safety rules:

- Refresh automatically only when the error is confirmed as an invalid/expired token and the refresh flow applies.
- Refresh at most once per request attempt; prevent refresh loops.
- If the token store already holds a newer generation than the request used, reuse the newer token instead of refreshing again.
- Replay requests only when method/body are replayable and business semantics permit; for POSTs, use a server-enforced idempotency key.
- Keep the exact same body, operation ID, and idempotency key when replaying the same intent.
- If the refresh token endpoint returns a terminal error, never resend the resource request with the old token.
- If the caller cancelled or the deadline expired, do not start a new refresh/replay.

Bodies backed by byte arrays or DTOs can be re-encoded. A one-shot `InputStream`, a mutating file, or a non-replayable publisher cannot be recreated. For large uploads, design upload sessions/chunk IDs or resumable protocols instead of replaying whole streams automatically.

## 9. Spring Security OAuth2 Client: Prefer Framework Authorized-Client Management

In Spring apps, **Spring Security OAuth2 Client** provides abstractions for managing client registrations, authorized clients, access tokens, and grant-based refreshes. This is generally preferable to building token caches, rotation, persistence, and concurrency from scratch.

| Component | Role |
|---|---|
| `ClientRegistration` | Authorization server/client metadata: client ID, grant, token endpoint, scopes, client authentication method. |
| `OAuth2AuthorizedClient` | Authorized client bound to a registration and principal, holding the access token and optional refresh token. |
| `OAuth2AuthorizedClientManager` | Coordinates authorization/re-authorization across configured providers. |
| `OAuth2AuthorizedClientProvider` | Executes specific grants such as authorization code, refresh token, or client credentials. |
| `OAuth2AuthorizedClientService` / repository | Stores authorized clients application-wide or per web request/session, depending on model. |
| OAuth2 WebClient filter | Fetches the authorized client and adds the access token to outgoing requests per registration. |

### 9.1. Registration configuration

General `application.yml` configuration example (client secrets must come from secret management, never committed to repositories):

```yaml
spring:
  security:
    oauth2:
      client:
        registration:
          partner:
            provider: partner-idp
            client-id: partner-client
            client-secret: ${PARTNER_CLIENT_SECRET}
            authorization-grant-type: authorization_code
            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
            scope:
              - orders.read
              - inventory.read
        provider:
          partner-idp:
            authorization-uri: https://auth.example.com/oauth2/authorize
            token-uri: https://auth.example.com/oauth2/token
            user-info-uri: https://auth.example.com/userinfo
            user-name-attribute: sub
```

This illustrates a delegated authorization code flow; providers may additionally need issuer/JWK/user info or other settings. A refresh token is returned only if the authorization server issues one per policy. Some providers require `offline_access` or custom parameters to issue refresh tokens; **do not add that scope if the provider does not define or need it**.

For client credentials, `authorization-grant-type` is `client_credentials`; when the access token expires, the provider requests a new token using that grant. Do not expect a refresh token for that grant.

### 9.2. `OAuth2AuthorizedClientManager` for service-side use

For service-side tasks managing authorized clients via `OAuth2AuthorizedClientService`, configure the manager and provider:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.client.AuthorizedClientServiceOAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientProvider;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientProviderBuilder;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientService;
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;

@Configuration(proxyBeanMethods = false)
public class OAuthClientConfiguration {

    @Bean
    OAuth2AuthorizedClientManager authorizedClientManager(
            ClientRegistrationRepository registrations,
            OAuth2AuthorizedClientService authorizedClientService) {

        OAuth2AuthorizedClientProvider provider =
                OAuth2AuthorizedClientProviderBuilder.builder()
                        .refreshToken()
                        .clientCredentials()
                        .build();

        var manager =
                new AuthorizedClientServiceOAuth2AuthorizedClientManager(
                        registrations, authorizedClientService);

        manager.setAuthorizedClientProvider(provider);
        return manager;
    }
}
```

Enable only grants the application registers and needs; omit `clientCredentials` if inapplicable. `AuthorizedClientServiceOAuth2AuthorizedClientManager` suits the service tier backed by `OAuth2AuthorizedClientService`; user/session web requests typically require the servlet-request-context manager/repository. Reactive WebFlux has its own reactive counterparts.

**Never assume** declaring a manager automatically attaches Bearer tokens to every `RestClient`/`WebClient`. You must wire an OAuth2 client filter/interceptor or retrieve the authorized client and apply the access token to the exact request. Also verify how your service persists authorized clients, principal names, and refresh tokens across replicas.

### 9.3. WebClient for OAuth2 client registrations

In WebFlux applications, use the reactive OAuth2 authorized-client manager and `ServerOAuth2AuthorizedClientExchangeFilterFunction` (or matching Spring Security reactive integration). In servlet applications, use `ServletOAuth2AuthorizedClientExchangeFilterFunction`. Never mix the two arbitrarily, as their contexts and repositories differ.

The filter should select the right registration/authorized client, fetch a valid access token or ask the manager to refresh/authorize, attach the access token to the resource request's `Authorization` header, and **never send the refresh token on resource requests**. When refresh fails, return a clear authentication error; never send the request with the stale token as if it were still valid.

## 10. Storing and Protecting Refresh Tokens

A refresh token can mint new access tokens, so it requires stricter protection than ordinary cached values.

- **Server-side web application:** store tokens inside a protected `OAuth2AuthorizedClientService`/repository, encrypted at rest where needed, with service/principal access controls.
- **Mobile/native public client:** use secure platform storage (Keychain/Keystore or OS equivalent); never plaintext preferences or files.
- **Backend service:** secret manager/KMS or secure persistence; scope tokens by client, tenant, and principal.
- **Browser SPA:** never assume refresh tokens can be safeguarded like a backend confidential client. Use authorization code + PKCE, BFF, or identity-provider-recommended patterns; consider `HttpOnly`/`SameSite`/`Secure` cookies and CSRF protections when using a BFF.
- **Logs/traces/metrics:** redact Authorization, refresh tokens, client secrets, and raw token-endpoint bodies.
- **Memory:** minimize lifetime and access scope; avoid copying tokens across multiple DTOs or exception messages.

### 10.1. Rotation and storage transactions

When RT-2 replaces RT-1, tie the update to the token record's version/generation. One approach uses optimistic locking:

```sql
UPDATE oauth_authorized_client
SET access_token_ciphertext = :newAccessToken,
    refresh_token_ciphertext = :newRefreshToken,
    access_token_expires_at = :expiresAt,
    token_version = token_version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE registration_id = :registrationId
  AND principal_id = :principalId
  AND token_version = :expectedVersion;
```

If the updated row count is 0, another refresh modified or deleted the record. Never overwrite a newer token generation with an older response. Reload the record and check whether a valid newer access token is already available.

**Warning:** Optimistic locking protects only the storage write. It does not prevent two concurrent requests from both sending RT-1 to the authorization server before either updates the row. Avoiding that race requires single-flight/distributed coordination or provider rotation grace policies.

### 10.2. Sender-constrained refresh tokens

Some systems bind tokens to a client instance, key, or certificate—such as mTLS or DPoP per matching extensions. Clients must protect the private key/certificate, prove possession per contract, and never copy tokens to workers/hosts lacking the bound key. Never enable DPoP/mTLS unilaterally if the authorization server has not registered and supported it.

## 11. Errors, Timeouts, and Retries at the Token Endpoint

The refresh token endpoint is itself an HTTP dependency. It requires timeouts, connection pooling, TLS verification, rate limiting, and observability like any other API. However, retrying token refreshes demands extra care because rotation may already have taken place.

| Token endpoint error | Possible meaning | Handling |
|---|---|---|
| `invalid_grant` | Refresh token expired/revoked/reused or grant invalid | Stop using that token; re-authorize per flow/provider. |
| `invalid_client` | Wrong client auth or disabled client | Fix configuration; never retry continuously. |
| `invalid_request` / `unsupported_grant_type` | Malformed request or registration | Fix protocol/configuration. |
| Explicit HTTP 429/503 | Rate limit/overload | Bounded backoff if provider allows; never exceed deadline. |
| Connect timeout before send | Likely never reached authorization server | Conditional retry per transport/policy, still handle state carefully. |
| Timeout after request sent | Server may have rotated and response was lost | **UNKNOWN**; never blindly reuse old refresh token. Check provider recovery policy. |
| TLS certificate/hostname error | Untrusted token endpoint | Stop and fix trust/TLS; never disable certificate verification. |

When refresh tokens rotate, a timeout after sending the refresh request leaves an **ambiguous credential state**. Never apply standard GET retry policies to token requests. Verify whether the provider offers a grace window or recovery endpoint; otherwise, reauthorization may be necessary. Record failure state safely for operations without logging tokens.

### 11.1. Controlled single retry on 401

```text
1. Fetch valid access token from token manager.
2. Send resource request.
3. If 2xx: return result.
4. If 401 + invalid_token and request is replayable:
   a. Check current token generation.
   b. If newer token already exists: use newer token.
   c. Otherwise: run single-flight refresh once.
   d. Replay request at most once per contract.
5. If still 401/403: stop and report authn/authz failure.
6. If 401 is not invalid_token: classify without auto-refreshing.
```

Never build a loop saying “401 → refresh, retry; 401 again → refresh again.” Tokens with the wrong audience or missing scope will still be rejected. Replays must fit within the request's overall deadline and must never duplicate POST side effects.

## 12. Observing the Token Lifecycle

Useful metrics that expose zero token values:

| Metric/event | Meaning |
|---|---|
| `access_token_refresh_total` by registration/provider/outcome | Refresh frequency and success rate |
| `access_token_seconds_until_expiry` | Whether token cache maintains sufficient safety margin |
| `refresh_duration` and token endpoint latency | Isolate slow authorization servers |
| `refresh_singleflight_waiters` | How many requests wait on a single refresh |
| `refresh_rotation_total` | Track rotation and detect changes in provider behavior |
| `invalid_grant_total` / `invalid_client_total` | Separate refresh token state issues from client configuration errors |
| `resource_401_invalid_token_total` | Rate of expired/invalid access tokens |
| `resource_403_insufficient_scope_total` | Authorization/scope health |
| `unknown_refresh_outcome_total` | Refreshes sent whose response/state became indeterminate |
| `authorized_client_reauthorization_required` | User/service must re-grant authorization |

Logs/traces should carry only registration ID, provider ID, pseudonymized principal reference, token generation, outcome, status, and correlation ID per policy. **Never log access tokens, refresh tokens, client secrets, `Authorization` headers, raw token responses, or full form bodies.**

Alert on spikes in `invalid_grant`, refresh timeouts, token endpoint 429/503s, or abnormal surges in principals requiring reauthorization. Never attach raw tokens/keys/subjects to metric labels due to cardinality and security.

## 13. Testing Refresh Tokens and Rotation

### 13.1. Unit testing the token manager

Use a fake clock and stub token endpoint to verify:

1. Access token valid beyond safety skew: no refresh triggered.
2. Token within safety skew: refreshes once.
3. Refresh response includes RT-2: token store replaces RT-1 with RT-2 and increments generation.
4. Refresh response omits `refresh_token`: retains/handles current RT per provider contract.
5. Missing/invalid `expires_in`: enforces explicit policy, never defaulting to infinite lifetime.
6. Token endpoint returns `invalid_grant`: does not loop on old RT; marks state as needing reauthorization.
7. Caller cancels while waiting: no extra refresh/replay; shared refresh is not cancelled by one waiter.
8. Two concurrent requests: single token-endpoint refresh dispatched; both await same result.
9. Cache keys with different principal/tenant/scope: never share access tokens across boundaries.
10. Wall clock jumps: in-process remaining/expiry logic relies on monotonic elapsed time.

### 13.2. Integration testing rotation and lost responses

Build a mock authorization server maintaining a stateful refresh token family:

```text
Initial state: RT-1 = ACTIVE
Request 1: refresh RT-1
Server: RT-1 -> USED; issue RT-2 = ACTIVE
Fault injector: drop response after server committed rotation
Client: still holds RT-1
Next attempt: refresh RT-1 again
Server: invalid_grant or reuse detection
```

Tests must prove the client enters recovery/reauthorization per policy instead of looping RT-1 infinitely. If the provider offers a grace window, test the configured behavior and verify the token family is not unexpectedly revoked.

### 13.3. Testing multiple replicas and concurrent refreshes

- Run at least two instances sharing a test token store.
- Hit both instances concurrently for an authorized client approaching expiry.
- Count refresh token requests reaching the authorization server.
- Verify single-flight/distributed locking/versioning and rotation state.
- Simulate one instance crashing after server rotation but before persisting the new token.
- Verify the surviving instance does not assume RT-1 is still valid; executes recovery per provider contract.
- Verify token responses never appear in logs, traces, or test reports.

### 13.4. Resource server matrix

| Scenario | Expected outcome |
|---|---|
| Valid access token, GET returns 200 | No redundant refresh. |
| `401 + invalid_token`, refresh succeeds | Refreshes once, safely replays once. |
| 401 without matching Bearer challenge | Classifies error; does not blindly auto-refresh. |
| `403 + insufficient_scope` | No refresh loop; reports insufficient permissions. |
| Refresh token `invalid_grant` | Stops using old token; triggers reauthorization/recovery. |
| Token endpoint 429/503 | Bounded backoff and deadline; no saturation retries. |
| Refresh response includes new RT | Persists new token; subsequent requests use new generation. |
| Refresh response lost after rotation | Ambiguous token state; follows provider policy, no infinite retries of old token. |
| 20 concurrent requests need refresh | Single-flight; avoids 20 refresh requests for the same key within the coordination scope. |
| Two tenants with distinct registrations/principals | Token caches and persistence stay isolated. |
| Caller cancels before refresh starts | Never calls token endpoint. |
| Caller cancels while shared refresh is running | Waiter stops waiting; shared refresh continues per policy for other callers. |
| Non-replayable POST resource request | Never resends consumed body; requires idempotency/resumable protocol. |

## 14. Hands-On Exercise: Partner API with Short-Lived Access Tokens and Refresh Rotation

**Context:** Order Service calls Partner Inventory API. The authorization server issues 10-minute access tokens and may issue rotating refresh tokens for delegated authorization. The service runs three replicas; 30 concurrent requests may hit an expired access token simultaneously. The provider returns `invalid_grant` if an old refresh token is reused.

Complete the following:

1. Determine the actual grant type (authorization code, device, or client credentials) and confirm whether the provider issues refresh tokens. Never assume `client_credentials` requires a refresh token.
2. Configure the HTTPS token endpoint, registration-matching client authentication, scopes/resource/audience, and timeouts.
3. Model token state per registration/principal/tenant with access expiry, refresh token, and generation; persist refresh tokens securely.
4. Use a safety skew to refresh early; cache access tokens by identity/permissions without sharing across users.
5. Implement single-flight refresh within each process and coordination/versioning across multiple replicas.
6. When the server issues a new RT, replace the old RT atomically before other requests use it; test behavior when the response is lost after rotation.
7. When the resource server returns `401 + invalid_token`, refresh/replay at most once if the request is replayable and deadline remains; `403` insufficient scope must not trigger refresh.
8. When the token endpoint returns `invalid_grant`, stop using the old token and transition to reauthorization/recovery per provider policy.
9. Never log tokens/secrets; add metrics for refresh outcomes, single-flight waiters, unknown outcomes, and reauthorization required.
10. Test 20 concurrent requests, two pods, refresh rotation, dropped server response, `invalid_grant`, 429/503, user cancellation, and tenant isolation.

**Acceptance criteria:** only valid tokens are attached to resource requests; refresh tokens go solely to the token endpoint; token caches never mix principals/tenants; rotations persist atomically; concurrent refreshes avoid reuse races within the coordination scope; 401/403 are distinguished; ambiguous refresh errors have clear recovery; zero secret leaks.

## 15. Common Mistakes

- **Sending the refresh token to the resource server.** Refresh tokens belong only at the authorization server's token endpoint.
- **Assuming every OAuth grant issues a refresh token.** Client credentials normally acquires a new access token via the initial grant.
- **Minting a new refresh token on the client.** Only the authorization server issues valid tokens.
- **Generating a new UUID on every refresh retry.** Refresh tokens are server-issued credentials, not client-generated idempotency keys.
- **Continuing to use RT-1 after the server rotated to RT-2.** Can trigger reuse detection and revoke the token family.
- **Two concurrent requests refreshing the same token.** Causes races and `invalid_grant`; requires single-flight/coordination.
- **Treating JVM single-flight as sufficient across multiple pods.** Each pod has separate memory; requires cross-pod coordination or matching provider policy.
- **Refreshing on every HTTP 401.** Handle only eligible token errors; `403` insufficient scope cannot be fixed by refreshing.
- **Retrying `invalid_grant` endlessly.** Expired/revoked/reused tokens require reauthorization or recovery, not blind retries.
- **Assuming a token-endpoint timeout means refresh did not occur.** The server may have rotated and lost the response.
- **Storing refresh tokens in plaintext or logging raw token responses.** This credential can mint new access tokens.
- **Caching tokens solely by client ID.** Risks mixing tokens across principals, tenants, scopes, or audiences.
- **Decoding a JWT to declare a token valid.** Validation requires issuer/signature/audience checks; opaque tokens have no client-readable claims.
- **Replaying every request after refresh.** Side-effecting POSTs or non-replayable body streams can duplicate or fail.
- **Using a refresh token like a long-lived access token.** The two tokens have distinct purposes and destinations.

## 16. Takeaways and Self-Check Questions

**Takeaways:** A refresh token is a credential for the authorization server to request a new access token—not a credential for calling resource APIs. Only supporting flows/providers issue refresh tokens; client credentials normally acquires a fresh access token via the client credentials grant. Under rotation, the client must replace the old token with the new one and protect that update against concurrency. Timeouts during refresh can leave an **indeterminate token state**, particularly when the server rotated before losing the response.

Spring Security OAuth2 Client provides built-in abstractions for managing authorized clients and refresh providers; use them where appropriate, while still understanding registrations, principals, token stores, concurrency, and provider policies. For resource APIs, refresh/replay at most once on eligible `invalid_token` responses and never turn `403` insufficient scope into a refresh loop. Secrets must be protected and kept out of logs.

**Self-check:**

1. Why must a refresh token never be sent in the `Authorization` header to the Inventory API?
2. What does client credentials normally do when an access token expires without a refresh token?
3. When the authorization server issues RT-2 and invalidates RT-1 yet the response is lost, why can retrying RT-1 revoke the token family?
4. Why does a JVM `synchronized` block fail to protect refresh rotation across three pods?
5. How does `401 invalid_token` differ from `403 insufficient_scope`?
6. If a token response omits `refresh_token`, how should the client update its token store per contract?
7. Why must the token cache be scoped by principal/tenant/resource?
8. If a POST already created a reservation yet the client missed the response, does refreshing the access token automatically make replaying the POST safe?
