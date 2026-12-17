# OAuth 2.0 Client Credentials for Service-to-Service Calls

In the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, reliable HTTP client design goes beyond building URIs, methods, headers, and bodies. When a service calls a protected API, the client must also acquire and send the right credentials, restrict access permissions, handle 401/403, manage token lifetimes, timeouts, retries, connection pools, and observe network faults without exposing secrets.

This lesson belongs to the **Authentication** chapter and focuses on **OAuth 2.0 client credentials** for **service-to-service (machine-to-machine, M2M)** calls. In this flow, an application that can safeguard its own credentials requests an **access token** from an **Authorization Server**, then sends that token to a **Resource Server** to invoke APIs. This is **not** a user login mechanism, nor does “having a token” mean access to every API.

Examples use Java 17+, JDK HttpClient, Spring Boot 3.x/Spring Security 6.x with compatible versions, Spring RestClient/WebClient, and MockWebServer 4.12.x. Some APIs depend on the release train; before using in production, verify against your actual versions and identity system contract.

> **Key point:** `client_credentials` is an **OAuth grant type**. The client authenticates to the **token endpoint**, receives a scoped and time-limited `access_token`, and calls the protected API with `Authorization: Bearer <access_token>`. **A client secret is not a Bearer token**, and tokens must never be forwarded to a different host or tenant.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish OAuth Client, Authorization Server (AS), Resource Server (RS), client identity, and access tokens.
2. Recognize when to use client credentials instead of authorization code/OIDC or user delegation.
3. Construct properly formatted `application/x-www-form-urlencoded` `POST` token requests with `grant_type=client_credentials` and client authentication.
4. Distinguish `client_secret_basic`, `client_secret_post`, mTLS, and `private_key_jwt`.
5. Read `access_token`, `token_type`, `expires_in`, and `scope`; distinguish scope from audience.
6. Protect Bearer tokens from URLs, logs, unsafe redirects, and accidental transmission to other resources.
7. Cache tokens by client registration/scope/resource and prevent **refresh storms** under concurrent requests.
8. Explain the difference between token endpoint `invalid_client`/`invalid_scope` errors and resource server 401/403 responses.
9. Handle `401 invalid_token` with bounds, avoiding automatic retries of side-effecting POSTs.
10. Integrate OAuth2 Client with JDK HttpClient, Spring RestClient, WebClient, and Feign.
11. Write integration tests with MockWebServer verifying form/Basic, Bearer, token reuse, and concurrency.
12. Operate safely with credential rotation, timeouts/deadlines, rate limits, observability, and least privilege.

## 2. Three Roles, Two HTTP Exchanges, and One Trust Boundary

- **OAuth Client:** service initiating calls to a protected API, e.g., `orders-integration`.
- **Authorization Server (AS):** authenticates the client, validates the grant, and issues tokens, e.g., `identity.partner.example`.
- **Resource Server (RS):** API receiving the Bearer token and enforcing access controls, e.g., `orders.partner.example`.

~~~mermaid
sequenceDiagram
    participant C as Service A - OAuth Client
    participant AS as Authorization Server
    participant RS as Service B - Resource Server
    C->>AS: POST /token, Basic client auth, grant_type=client_credentials
    AS->>AS: Authenticate client, validate scope/grant
    AS-->>C: 200 access_token + expires_in + token_type
    C->>RS: GET /v1/orders/A-42, Authorization: Bearer token
    RS->>RS: Verify issuer, audience, expiry, scope
    RS-->>C: 200 JSON or 401/403
    Note over C: Reuse valid token for subsequent requests
~~~

**Exchange 1 — token acquisition:** the client uses application credentials to request a token. They are sent **only to the trusted Authorization Server**.

**Exchange 2 — protected resource:** the client uses the **access token** to call the target API. The Resource Server **does not need the client secret**; it validates the token and checks permissions.

### 2.1. Machine-to-machine has no user session

With client credentials, the access token normally represents **permissions granted to an application/workload**, with no browser redirect, no user password entry, and no interactive user consent at token acquisition time.

| Need | Common suitable flow | Note |
| --- | --- | --- |
| Scheduled job querying inventory API | Client credentials | Permissions granted to the service |
| Backend service A calling backend B | Client credentials or equivalent workload identity | Explicit scope/audience |
| Web app calling API on behalf of user | Authorization code + PKCE/OIDC depending on goal | Has user/delegated context |
| Service A needing to act on behalf of user U | Delegated authorization/token exchange per design | Never spoof users with custom headers |
| Publicly distributed SPA/mobile app | Appropriate public-client flow | Never embed client secrets in distributed code |
| Internal communication using mTLS | Can complement client auth/token binding | mTLS alone does not replace scope/authorization |

A JWT issued via client credentials may contain `client_id` or `sub` identifying the **client**; never infer an end-user identity from it. If business logic needs to know “who approved the payment,” service identity alone is insufficient.

## 3. Prerequisites Before Enabling Client Credentials

The client must be registered at the AS and permitted to use `client_credentials`. Minimum configuration includes:

- `client_id`: client identifier.
- Client authentication method: e.g., `client_secret_basic`.
- Corresponding protected secret/private key/certificate.
- Permitted grant type: `client_credentials`.
- Permission scope: e.g., `orders.read`.
- Trusted token endpoint URI, e.g., `https://identity.partner.example/oauth2/token`.
- Target Resource API and audience/resource policy.
- Token lifetime, rotation, revocation, and error-handling policies.

**Never** allow an arbitrary user to enter a token URL/client secret and have the service send them to an untrusted host: that introduces credential leakage and SSRF risks. Production should use fixed configured URLs or strict allowlists, HTTPS with TLS hostname verification, and no following of token endpoint redirects to unfamiliar origins.

## 4. Token Request: Form-Urlencoded POST, Not JSON

A compliant OAuth 2.0 client credentials request typically looks like:

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.partner.example
Authorization: Basic BASE64_OF_FORM_ENCODED_ID_COLON_SECRET
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=orders.read
~~~

`BASE64_OF_FORM_ENCODED_ID_COLON_SECRET` is only a placeholder, not a real client secret. Under OAuth 2.0 HTTP Basic client authentication, client ID and secret are form-encoded individually, joined with `:`, and Base64-encoded. **Base64 is not security encryption**, so the token endpoint must use TLS and the application must avoid logging the Basic header.

### 4.1. Form encoding matters

Data sent in the body:

~~~text
grant_type=client_credentials
scope=orders.read
~~~

When requesting multiple scopes, `scope` contains a space-separated list. When form-encoded, spaces typically become `+`:

~~~text
grant_type=client_credentials&scope=orders.read+orders.status
~~~

Do not send JSON:

~~~json
{"grant_type":"client_credentials","scope":"orders.read"}
~~~

unless the provider explicitly documents that extension. Never concatenate raw input directly into a form body because `&`, `=`, `+`, and `%` have special meanings.

### 4.2. Client authentication methods are distinct from the grant

| Method | How client identity is proven | Notes |
| --- | --- | --- |
| `client_secret_basic` | HTTP Basic at token endpoint | Shared secret, easy integration, must rotate |
| `client_secret_post` | `client_id` and `client_secret` in form body | Use only if registered/permitted by AS; body logging risk |
| `private_key_jwt` | JWT assertion signed by client's private key | Must control `aud`, `exp`, `jti`, rotation |
| mTLS client authentication | Client certificate and private key in TLS | Manage PKI, cert rotation, gateway termination |
| Workload identity/federated assertion | Short-lived assertion from a platform trusted by AS | Depends on identity infrastructure |

Never send **both Basic and `client_secret_post` simultaneously** to “improve compatibility.” OAuth requires clients to use one matching client authentication method per token request.

### 4.3. Never send the secret to the Resource Server

Wrong:

~~~http
GET /v1/orders/A-42 HTTP/1.1
Host: orders.partner.example
Authorization: Basic CLIENT_ID_AND_SECRET
~~~

Right when the resource API requires Bearer:

~~~http
GET /v1/orders/A-42 HTTP/1.1
Host: orders.partner.example
Authorization: Bearer ACCESS_TOKEN_FROM_AS
~~~

The client secret is used to **obtain** an access token; the access token is used to **access** the API. The two are not interchangeable.

## 5. Token Response and Token Lifecycle

Example success response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "EXAMPLE_ACCESS_TOKEN",
  "token_type": "Bearer",
  "expires_in": 3600,
  "scope": "orders.read"
}
~~~

| Field | Meaning | Handling |
| --- | --- | --- |
| `access_token` | Credential to call Resource Server | Keep secret; never print token |
| `token_type` | Typically `Bearer` | Use only token types the client supports |
| `expires_in` | TTL in **seconds** | Refresh before expiry with clock-skew margin |
| `scope` | Actually granted permissions if returned | Do not assume it always equals requested scope |
| `refresh_token` | Usually omitted for client credentials | Most M2M flows fetch a new token via client credentials |

Per OAuth 2.0, a `refresh_token` **should not** be issued in a standard client credentials flow. Saying “refresh” operationally usually means **fetching a new access token with the same grant**, not sending `grant_type=refresh_token`.

`Cache-Control: no-store` prevents HTTP caches from storing the token response. The application may still retain the **access token in protected memory** to reuse while valid; never cache the raw response in proxies/CDNs, logs, or traffic analyzers.

### 5.1. JWT or opaque access token?

The client **must not assume** an access token is always a JWT. It may be:

- An opaque string validated by the Resource Server via introspection or internal infrastructure.
- A signed JWT verified by the Resource Server against issuer and trust config.
- Another format per agreed `token_type`/profile.

The client simply safeguards the token and sends it as required. Client-side JWT decoding **does not prove a token is valid**, because the Resource Server is responsible for verifying signature/audience/expiry/revocation/permissions.

### 5.2. Resource Server checks more than “not expired”

Typically a Resource Server validates:

- `iss`: trusted issuer.
- `aud`: audience matching this API/resource.
- `exp` and time claims with controlled clock skew.
- Signature, algorithm, and trusted key if JWT.
- Required scope/authorities for the method and endpoint.
- Tenant/client identity and system authorization policies.
- Sender constraint if token is bound to an mTLS/DPoP key.

**Scope differs from audience:** `orders.read` describes *what actions are permitted*, whereas audience specifies *which system the token is meant for*. A token with the right scope but wrong audience must still be rejected. Never reuse an Orders token for Payments merely because both share a client ID.

### 5.3. Resource indicator vs. audience extension

OAuth defines **Resource Indicators** (RFC 8707) using the `resource` parameter if supported by the AS. Some providers use `audience` as a custom extension:

~~~text
grant_type=client_credentials
scope=orders.read
resource=https://orders.partner.example
~~~

Never assume `audience` and `resource` are standard interchangeable parameters. Read the AS documentation and verify the token's `aud` claim against Resource Server requirements.

## 6. Caching Tokens: Cache by Registration, Scope, and Resource

Calling `POST /token` on every request adds a round trip, increases latency, and burdens the Authorization Server. For M2M, valid tokens should generally **be reused** while valid.

Cache keys must capture at least the relevant identity/authorization context:

~~~text
(authorization_server, client_registration, scope, resource_or_audience, tenant)
~~~

If a client needs both an `orders.read` token and a `payments.write` token, never collapse them into a single static variable sent everywhere. In multi-tenant systems, enforce strict tenant boundaries so tenant A's token is never issued to tenant B's request.

### 6.1. Caching requires a safety margin

If a token has `expires_in=3600`, do not wait until second 3600 to refresh due to network latency and clock skew. For instance, mark a token “needs refresh” 30 seconds before expiry.

However, a token with `expires_in=10` should not unconditionally subtract 30 seconds—it would look expired immediately and cause a token storm at the AS. Cap the margin proportionally to TTL (e.g., max 30 seconds or around 10% of TTL), with dedicated handling for extremely short-lived tokens.

**Unit:** `expires_in` is in seconds, not milliseconds.

### 6.2. Measure TTL with a monotonic clock

Inside a JVM, measure elapsed time using `System.nanoTime()` instead of subtracting two wall-clock timestamps that NTP can adjust. Token issuers may have clock skew; measure empirically and apply a margin, without ignoring `exp`/expiry when the AS is down.

If a token response **omits `expires_in`**, do not guess a 24-hour TTL. Follow a policy aligned with the AS contract or another verifiable mechanism; if unconfirmable, avoid uncontrolled caching.

### 6.3. Single-flight: one refresh across many concurrent calls

~~~mermaid
sequenceDiagram
    participant T1 as Thread A
    participant T2 as Thread B
    participant C as Token cache
    participant AS as Authorization Server
    T1->>C: accessToken()
    T2->>C: accessToken()
    C->>C: Token expired, only one thread refreshes
    C->>AS: POST /token (once)
    AS-->>C: New token
    C-->>T1: Same access token
    C-->>T2: Same access token
~~~

Never implement “every thread seeing expiry calls the token endpoint,” because 100 simultaneous requests will trigger 100 token requests. Single-flight reduces AS load within **one instance**; with 20 replicas, 20 refreshes can still happen near each other. At higher replica counts, check quotas/backoff/jitter without over-sharing token scope.

## 7. Java 17: Complete ClientCredentialsTokenProvider

The synchronous example below uses JDK `java.net.http.HttpClient` and Jackson Databind for real JSON parsing. It provides:

- Form-urlencoded POST token requests.
- HTTP Basic client authentication.
- Timeouts and no redirect following.
- Token response validation.
- In-RAM cache with a TTL-proportional safety margin.
- `volatile` + `synchronized` for single-flight refresh.
- Conditional invalidation only if the old token is still current.

**Limitations:** This is a teaching example; for Spring apps, Spring Security OAuth2 Client is usually preferable because it provides managers and authorized-client services. This Java sample omits distributed caching, full RFC challenge parsing, pre-buffering body size caps, and complete metrics/rotation tooling.

### 7.1. Implementation

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Base64;
import java.util.Objects;
import java.util.concurrent.TimeUnit;

public final class ClientCredentialsTokenProvider {
    private final HttpClient http;
    private final URI tokenUri;
    private final String clientId;
    private final String clientSecret;
    private final String scope;
    private final ObjectMapper mapper = new ObjectMapper();

    private volatile CachedToken cached;

    private record CachedToken(
            String value, long createdNanos, long freshNanos) {
        boolean fresh() {
            return System.nanoTime() - createdNanos < freshNanos;
        }
    }

    public ClientCredentialsTokenProvider(
            HttpClient http, URI tokenUri,
            String clientId, String clientSecret, String scope) {
        this.http = Objects.requireNonNull(http);
        this.tokenUri = Objects.requireNonNull(tokenUri);
        this.clientId = Objects.requireNonNull(clientId);
        this.clientSecret = Objects.requireNonNull(clientSecret);
        this.scope = scope == null ? "" : scope;

        // Production HTTPS only, or HTTP loopback for unit tests.
        String scheme = tokenUri.getScheme();
        String host = tokenUri.getHost();
        boolean https = "https".equalsIgnoreCase(scheme);
        boolean loopback = "http".equalsIgnoreCase(scheme)
                && ("localhost".equalsIgnoreCase(host)
                    || "127.0.0.1".equals(host)
                    || "::1".equals(host));
        if (!https && !loopback) {
            throw new IllegalArgumentException(
                    "Token URI must be HTTPS");
        }
    }

    public String accessToken()
            throws IOException, InterruptedException {

        CachedToken current = cached;
        if (current != null && current.fresh()) {
            return current.value();
        }

        synchronized (this) {
            // Another refresh thread may have updated the cache.
            current = cached;
            if (current != null && current.fresh()) {
                return current.value();
            }

            CachedToken replacement = fetchToken();
            cached = replacement;
            return replacement.value();
        }
    }

    public synchronized void invalidateIfSame(String usedToken) {
        if (cached != null && cached.value().equals(usedToken)) {
            cached = null;
        }
    }

    private CachedToken fetchToken()
            throws IOException, InterruptedException {

        // OAuth 2.0 Basic: form-encode components individually.
        String encodedId = URLEncoder.encode(
                clientId, StandardCharsets.UTF_8);
        String encodedSecret = URLEncoder.encode(
                clientSecret, StandardCharsets.UTF_8);

        String basic = Base64.getEncoder().encodeToString(
                (encodedId + ":" + encodedSecret)
                        .getBytes(StandardCharsets.UTF_8));

        String form = "grant_type=client_credentials";
        if (!scope.isBlank()) {
            form += "&scope=" + URLEncoder.encode(
                    scope, StandardCharsets.UTF_8);
        }

        HttpRequest request = HttpRequest.newBuilder(tokenUri)
                .timeout(Duration.ofSeconds(4))
                .header("Authorization", "Basic " + basic)
                .header("Content-Type",
                        "application/x-www-form-urlencoded")
                .header("Accept", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(form))
                .build();

        HttpResponse<String> response = http.send(
                request, HttpResponse.BodyHandlers.ofString());

        // Never log the Basic header or token response body.
        if (response.statusCode() != 200) {
            throw new IOException(
                    "Token endpoint HTTP " + response.statusCode());
        }

        String body = response.body();
        if (body == null || body.length() > 16_384) {
            throw new IOException("Invalid token response size");
        }
        // This check runs after buffering the body. Production should
        // bound bytes earlier using an appropriate HTTP body handler.

        JsonNode root = mapper.readTree(body);
        JsonNode token = root.path("access_token");
        JsonNode type = root.path("token_type");
        JsonNode ttl = root.path("expires_in");

        if (!token.isTextual() || token.textValue().isBlank()
                || !type.isTextual()
                || !"Bearer".equalsIgnoreCase(type.textValue())
                || !ttl.isIntegralNumber()) {
            throw new IOException("Malformed OAuth token response");
        }

        long expiresIn = ttl.longValue();
        // Illustrative TTL bounds policy; align with AS contract.
        if (expiresIn < 2 || expiresIn > 604_800) {
            throw new IOException("Unexpected token expires_in");
        }

        long safety = Math.min(30L, Math.max(1L, expiresIn / 10));
        long usableSeconds = expiresIn - safety;

        return new CachedToken(
                token.textValue(),
                System.nanoTime(),
                TimeUnit.SECONDS.toNanos(usableSeconds));
    }
}
~~~

### 7.2. Significance of each boundary

**`accessToken()`** always returns a Bearer token checked for format and TTL. When the cache is fresh, no HTTP call goes to the AS. When expired, one thread holds the monitor and queries the AS; other threads wait and reuse the updated cache entry.

**`invalidateIfSame(usedToken)`** prevents races: an HTTP 401 from old token `A` cannot erase newer token `B` just refreshed by another thread.

**`expires_in`** is not an absolute wall-clock expiration; the provider uses monotonic elapsed time. The example assumes the AS returns `expires_in` as an integer of at least 2 seconds. If a provider omits TTL, enforce a contract-driven policy instead of caching indefinitely.

**Token URI** must be HTTPS in production; HTTP is allowed only on loopback for tests. Real applications also need hostname allowlists, TLS hostname verification, certificate trust, proxy policies, and token-endpoint redirect policies.

**Never store client secrets in source.** Inject secrets via Spring config/secret managers, omit from `toString`, and never log exceptions alongside full request headers.

### 7.3. Initializing the HTTP client and provider

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient tokenHttp = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(1))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

ClientCredentialsTokenProvider provider =
        new ClientCredentialsTokenProvider(
                tokenHttp,
                URI.create("https://identity.partner.example/oauth2/token"),
                System.getenv("PARTNER_CLIENT_ID"),
                System.getenv("PARTNER_CLIENT_SECRET"),
                "orders.read");
~~~

Environment variables are an illustrative config source; platform secret managers, workload identities, or mounted secrets may be better depending on infrastructure. Applications should **fail fast** if a required variable is missing rather than calling the AS with null values.

## 8. Attaching Bearer Tokens to JDK HttpClient Resource Requests

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient resourceHttp = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(1))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

String accessToken = provider.accessToken();

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://orders.partner.example/v1/orders/A-42"))
        .timeout(Duration.ofSeconds(3))
        .header("Authorization", "Bearer " + accessToken)
        .header("Accept", "application/json")
        .GET()
        .build();

HttpResponse<String> response = resourceHttp.send(
        request, HttpResponse.BodyHandlers.ofString());

int status = response.statusCode();
if (status == 200) {
    String orderJson = response.body();
    // Parse and validate per JSON contract.
} else {
    // Classify 401/403/404/429/5xx; do not blindly retry.
}
~~~

To the Resource Server, send only the **Bearer token**, never `client_secret`. Never reuse an Orders token for Payments unless **audience/scope/contract** permit it.

### 8.1. Never automatically send tokens to arbitrary destinations

A single `HttpClient` can call multiple hosts. If a method accepts URIs from users or `Location` headers, validate:

- HTTPS scheme; never downgrade to HTTP.
- Host and port within allowlist.
- Cross-origin redirects never carry Authorization to external hosts.
- DNS/proxy/SSRF policies.
- Credential and audience match the specific resource.

Attaching Bearer unconditionally without validating the destination turns an HTTP client into a **credential exfiltration primitive**. For service-to-service calls, build separate client wrappers per upstream.

## 9. Two Permission Layers: Scope and Audience

Example:

~~~text
client_id = inventory-worker
requested_scope = orders.read
resource/audience = https://orders.partner.example
~~~

A client may obtain a valid token yet still be rejected when:

- Scope lacks `orders.write` for POST/PUT.
- Audience targets a different Resource Server.
- Issuer is not among identity providers trusted by the Resource Server.
- Token is expired, revoked, or has an invalid signature.
- Client or tenant is unauthorized for the specific order.

**Scope is necessary, not always sufficient.** The Resource Server must still enforce per-object/tenant authorization. Never check only that a token contains `orders.read` and grant access to every order.

### 9.1. Do not expand scopes just to fix 403

`HTTP 403 insufficient_scope` usually requires an intentional **authorization grant decision** at the identity system and resource policy. Never add `payments.write` to a token request just to bypass an error if the client was not granted that permission. In multi-tenant environments, overly broad scopes widen the blast radius if a token leaks.

### 9.2. Opaque vs. JWT: clients do not need to parse permissions from tokens

If a client needs to know which scopes were granted, prefer the `scope` field in the token response (if present) and the contract. Clients should not decide “the token is valid” merely by Base64-decoding a JWT payload without verifying signatures. The RS validates tokens; the client sends credentials in the proper format and within policy.

## 10. Token Errors and Resource Errors Are Different

### 10.1. Token endpoint errors

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{"error":"invalid_client"}
~~~

| Token request error | Common cause | Policy |
| --- | --- | --- |
| `invalid_request` | Bad form/missing parameter | Fix request; do not retry identically |
| `invalid_client` | Invalid ID/secret/cert/assertion | Fix credentials/rotation/config |
| `unauthorized_client` | Client not permitted to use grant | Fix registration/permissions |
| `unsupported_grant_type` | AS does not support grant | Fix contract |
| `invalid_scope` | Invalid/over-privileged scope | Fix registration/scope |
| HTTP 429 | AS rate-limited | Honor `Retry-After`, backoff, and deadline |
| HTTP 503 | AS unavailable | Bounded retry if policy permits |
| TLS trust/hostname error | Trust/config error | Do not continuously retry; investigate security |

Token request failures belong to the **Authorization Server/identity upstream**. Never feed them into an “Orders API HTTP 503” circuit breaker or dashboard simply because the outer Orders operation failed.

### 10.2. Protected resource errors

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
~~~

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders.write"
~~~

| Resource result | Typical meaning | Action |
| --- | --- | --- |
| 200/201/204 | Valid API response | Process body/status per contract |
| 400/415 | Bad URI/body/Content-Type | Fix request; do not refresh token |
| `401 invalid_token` | Token rejected | May invalidate/reacquire **once** for GET |
| 401 missing Authorization | Token interceptor did not run | Fix wiring; do not retry endlessly |
| `403 insufficient_scope` | Insufficient permissions | Investigate grant/scope/authorization |
| 404 | Resource missing or concealed by policy | Do not assume token expired |
| 409/412/422 | Conflict/business semantics | Do not refresh identically |
| 429 | Quota exceeded | Rate limiter/backoff/`Retry-After` |
| 502/503/504 | Resource/gateway failure | Budgeted retry when operation is safe |
| Read timeout/reset after POST | Outcome unknown | Idempotency/status query/reconciliation |

**401 does not always mean expiration:** wrong audience/issuer, untrusted signature, or revoked tokens also cause 401. **403 is not a generic refresh signal:** fetching a new token with the same scope can return an equivalent token and will not resolve missing permissions.

## 11. Bounded `401 invalid_token` Policy

For an **idempotent GET**, a cautious strategy:

1. Fetch token from cache, send GET.
2. If response is 200, handle normally.
3. If 401 and `WWW-Authenticate` explicitly indicates `invalid_token` per contract, consider invalidation.
4. Call `invalidateIfSame(usedToken)` to avoid deleting a newer token acquired by another thread.
5. Reacquire a token and replay **the same GET at most once** if overall deadline permits.
6. If still 401, stop and report an authentication error; never loop indefinitely.
7. Never apply this same branch to a payment POST without guaranteed idempotency/reconciliation.

~~~java
// Pseudocode placed in an orchestration method.
String used = provider.accessToken();
HttpResponse<String> first = sendSafeGetWithToken(used);

if (first.statusCode() == 401
        && hasBearerInvalidTokenChallenge(first.headers())) {
    provider.invalidateIfSame(used);
    String newToken = provider.accessToken();
    return sendSafeGetWithToken(newToken);  // At most 1 retry.
}
return first;
~~~

`sendSafeGetWithToken` and `hasBearerInvalidTokenChallenge` are application helpers, **not JDK APIs**. Parse `WWW-Authenticate` according to header grammar, supporting multiple challenges rather than searching for the substring `"token"`. Do not retry 401s caused by wrong audience/issuer or registration until investigated.

### 11.1. Token refresh does not solve POST timeouts

If `POST /payments` already sent its body and the response was lost, the server may **have committed the payment**. Requesting a new token only swaps credentials; it **does not** tell you whether the payment succeeded. Record `OUTCOME_UNKNOWN`/`PENDING_VERIFICATION` and query status by operation ID, or retry only when the partner enforces idempotency keys per contract.

### 11.2. Which errors use Retry-After?

Either the AS or RS may return 429/503 with `Retry-After`. The header may contain seconds or an HTTP-date. Retry policies must bound max attempts, backoff/jitter, rate limits, and **total business deadline**. If the server asks to wait longer than the deadline, stop/defer; never retry earlier than instructed just to use up retry attempts.

## 12. Spring Boot/Spring Security OAuth2 Client

In Spring applications, prefer **Spring Security OAuth2 Client** over reimplementing token caches and authorized-client management yourself. Exact setup depends on Boot/Security versions; the examples below target Spring Boot 3.x with compatible Spring Security 6.x.

Common dependency:

~~~text
org.springframework.boot:spring-boot-starter-oauth2-client
~~~

### 12.1. Client registration

~~~yaml
spring:
  security:
    oauth2:
      client:
        registration:
          partner-orders:
            provider: partner-identity
            client-id: ${PARTNER_CLIENT_ID}
            client-secret: ${PARTNER_CLIENT_SECRET}
            authorization-grant-type: client_credentials
            client-authentication-method: client_secret_basic
            scope:
              - orders.read
        provider:
          partner-identity:
            token-uri: https://identity.partner.example/oauth2/token
~~~

In deployments, `${PARTNER_CLIENT_ID}`/`${PARTNER_CLIENT_SECRET}` must be supplied by a secret manager or secure config. In Spring Boot, runtime-resolved environment property placeholders avoid committing real secrets. Each registration must bind to a specific client identity/scope/audience policy.

**Do not mechanically copy user-login/authorization-code annotations.** Services calling APIs without a servlet user session need an authorized-client manager built for service contexts.

### 12.2. Manager for background services without an inbound HTTP request

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import org.springframework.security.oauth2.client.OAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientProviderBuilder;
import org.springframework.security.oauth2.client.AuthorizedClientServiceOAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientService;

@Configuration(proxyBeanMethods = false)
public class PartnerOauthConfig {

    @Bean
    OAuth2AuthorizedClientManager partnerAuthorizedClientManager(
            ClientRegistrationRepository registrations,
            OAuth2AuthorizedClientService authorizedClients) {

        var manager =
                new AuthorizedClientServiceOAuth2AuthorizedClientManager(
                        registrations, authorizedClients);

        manager.setAuthorizedClientProvider(
                OAuth2AuthorizedClientProviderBuilder.builder()
                        .clientCredentials()
                        .build());

        return manager;
    }
}
~~~

`OAuth2AuthorizedClientManager` authorizes/re-authorizes a client registration. For client credentials, pass a stable `principal` such as `orders-integration` as the key for authorized-client storage. The principal in this context **does not represent a logged-in user**.

Never construct a new manager/authorized-client-service per HTTP request. For multiple tenants with distinct credentials, partition storage/keys strictly per tenant and never share tokens across wrong scopes.

### 12.3. Attaching tokens in Spring RestClient

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.client.OAuth2AuthorizeRequest;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientManager;
import org.springframework.web.client.RestClient;

@Bean("ordersRestClient")
RestClient ordersRestClient(
        OAuth2AuthorizedClientManager manager) {

    return RestClient.builder()
            .baseUrl("https://orders.partner.example")
            .requestInterceptor((request, body, execution) -> {
                var authorization =
                        OAuth2AuthorizeRequest
                                .withClientRegistrationId("partner-orders")
                                .principal("orders-integration")
                                .build();

                OAuth2AuthorizedClient authorized =
                        manager.authorize(authorization);

                if (authorized == null) {
                    throw new IllegalStateException(
                            "OAuth2 authorization unavailable");
                }

                request.getHeaders().setBearerAuth(
                        authorized.getAccessToken().getTokenValue());

                return execution.execute(request, body);
            })
            .build();
}
~~~

This `@Bean` snippet is a **method meant for a `@Configuration` class**, not a standalone Java source file. It shows attaching tokens via an interceptor without depending on auto-injection helpers introduced in newer releases.

Usage:

~~~java
OrderView order = ordersRestClient.get()
        .uri("/v1/orders/{id}", "A-42")
        .retrieve()
        .body(OrderView.class);
~~~

`OrderView` and `ordersRestClient` are application types/beans. The RestClient still needs pool/timeout settings, error handling, destination allowlists, and observability. **Never** attach this bearer interceptor to a `RestClient` allowed to target arbitrary URLs; cross-origin redirects must also be blocked/controlled to prevent token leaks.

### 12.4. Latency impact of token acquisition

While the token is valid, the manager can return the cached authorized client. When a new token is needed, the interceptor can trigger an **HTTP call to the Authorization Server before sending GET Orders**. Measure separately:

- Time waiting on token manager/cache.
- Time acquiring token from AS.
- Time acquiring connection/sending request to Orders.
- Time reading/decoding Orders response.
- Total business deadline.

Never trip the Orders circuit breaker on an AS 503, and never assume 100 concurrent requests produce only one token call unless your version's authorized-client storage/provider has been tested for single-flight behavior.

## 13. Spring WebClient / Reactive OAuth2 Client

Non-blocking Spring WebClient must not invoke a synchronous token provider via `HttpClient.send(...)` on the Reactor Netty event loop. Spring Security provides reactive authorized-client managers and exchange filter functions.

### 13.1. Reactive service-style manager

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import org.springframework.security.oauth2.client.ReactiveOAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.ReactiveOAuth2AuthorizedClientProviderBuilder;
import org.springframework.security.oauth2.client.AuthorizedClientServiceReactiveOAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.registration.ReactiveClientRegistrationRepository;
import org.springframework.security.oauth2.client.ReactiveOAuth2AuthorizedClientService;

@Configuration(proxyBeanMethods = false)
public class ReactivePartnerOauthConfig {

    @Bean
    ReactiveOAuth2AuthorizedClientManager reactivePartnerManager(
            ReactiveClientRegistrationRepository registrations,
            ReactiveOAuth2AuthorizedClientService authorizedClients) {

        var manager =
                new AuthorizedClientServiceReactiveOAuth2AuthorizedClientManager(
                        registrations, authorizedClients);

        manager.setAuthorizedClientProvider(
                ReactiveOAuth2AuthorizedClientProviderBuilder.builder()
                        .clientCredentials()
                        .build());

        return manager;
    }
}
~~~

### 13.2. WebClient filter by registration

~~~java
import org.springframework.security.oauth2.client.ReactiveOAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.web.reactive.function.client.ServerOAuth2AuthorizedClientExchangeFilterFunction;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

ServerOAuth2AuthorizedClientExchangeFilterFunction oauthFilter =
        new ServerOAuth2AuthorizedClientExchangeFilterFunction(
                reactivePartnerManager);

WebClient ordersWebClient = WebClient.builder()
        .baseUrl("https://orders.partner.example")
        .filter(oauthFilter)
        .build();

Mono<OrderView> order = ordersWebClient.get()
        .uri("/v1/orders/{id}", "A-42")
        .attributes(ServerOAuth2AuthorizedClientExchangeFilterFunction
                .clientRegistrationId("partner-orders"))
        .retrieve()
        .bodyToMono(OrderView.class);
~~~

This is a **fragment** assuming `reactivePartnerManager` is injected and `OrderView` is a DTO. Explicit `clientRegistrationId` reduces the risk of picking up another client registration's token.

**Reactive retries:** `retryWhen` can resubscribe the HTTP source. If the AS token cache misses while multiple subscriptions retry simultaneously, a refresh storm can erupt. Policies must cover resource retries, token acquisition budgets, and cancellation. Never block the event loop with `Thread.sleep` or hold locks across network calls.

## 14. Spring Cloud OpenFeign: RequestInterceptor and Scope of Application

With Feign, a `RequestInterceptor` can add a Bearer token before each request:

~~~java
import feign.RequestInterceptor;
import org.springframework.context.annotation.Bean;

import org.springframework.security.oauth2.client.OAuth2AuthorizeRequest;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientManager;

// Fragment inside a dedicated configuration class for @FeignClient:
@Bean
RequestInterceptor partnerBearer(
        OAuth2AuthorizedClientManager manager) {

    return template -> {
        var authorized = manager.authorize(
                OAuth2AuthorizeRequest
                        .withClientRegistrationId("partner-orders")
                        .principal("orders-integration")
                        .build());

        if (authorized == null) {
            throw new IllegalStateException(
                    "No OAuth2 authorized client");
        }

        template.header("Authorization",
                "Bearer " + authorized.getAccessToken()
                        .getTokenValue());
    };
}
~~~

Never put a `RequestInterceptor` bean inside general Spring component scanning if it is meant for **only one** Feign client: Feign configuration can become global and send Orders tokens to Payments. Scope configuration via `@FeignClient(configuration=...)` and verify effective interceptors for your version.

**Feign Retryer is not OAuth refresh.** Feign core and Spring Cloud OpenFeign have different retry defaults; 401 requires a dedicated auth policy, and a POST that already sent its body must never be blindly retried if the response is lost.

## 15. AS and Resource Server Have Different Timeouts and Bulkheads

When a token expires, the client may have to call the AS before calling the business API. If the AS fails or throttles QPS, business requests can fail even while the Resource Server is healthy.

| Resource | Authorization Server | Resource Server |
| --- | --- | --- |
| HTTP pool | Separate pool/connection budget if needed | Pool per upstream |
| Concurrent calls | Refresh limit / single-flight | In-flight bulkhead per business flow |
| Timeout | Token acquisition budget | Connect/read/body budget |
| Retry | Only bounded transient/429/503 errors | Classify status and idempotency |
| Circuit breaker | Tracks AS health | Tracks resource API health |
| Rate limit | Token endpoint quota | Request/operation quota |
| Metrics | Token latency/errors/cache hit | Resource latency/status/retries |

The **business deadline** must encompass token acquisition, resource request, backoff, and retries. For instance, a 5-second SLA with a 4-second token timeout and 4-second resource read timeout will easily breach SLA without a shared deadline.

Never retry `invalid_client` or `invalid_scope` repeatedly: they indicate config/permission errors that will not self-heal. On 429/503 with `Retry-After`, honor the hint and deadline instead of causing an AS stampede.

## 16. Practical Testing with MockWebServer

Use `com.squareup.okhttp3:mockwebserver:4.12.0` (test scope), JUnit 5, and Jackson Databind. All credentials here are **synthetic**; unencrypted HTTP runs only on `127.0.0.1` for tests.

### 16.1. One token request serving two GETs

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.TimeUnit;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class ClientCredentialsTest {

    @Test
    void tokenIsCachedAndUsedOnlyAsBearerOnResource()
            throws Exception {

        MockWebServer server = new MockWebServer();
        server.start();
        try {
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type", "application/json")
                    .setBody("{\"access_token\":\"fake-A\","
                            + "\"token_type\":\"Bearer\","
                            + "\"expires_in\":3600}"));

            server.enqueue(new MockResponse()
                    .setResponseCode(200).setBody("order-1"));
            server.enqueue(new MockResponse()
                    .setResponseCode(200).setBody("order-2"));

            HttpClient http = HttpClient.newBuilder()
                    .followRedirects(HttpClient.Redirect.NEVER)
                    .build();

            var provider = new ClientCredentialsTokenProvider(
                    http,
                    URI.create(server.url("/token").toString()),
                    "test-client", "test-secret", "orders.read");

            for (int i = 1; i <= 2; i++) {
                String token = provider.accessToken();

                HttpRequest req = HttpRequest.newBuilder(
                        URI.create(
                                server.url("/v1/orders/" + i).toString()))
                        .timeout(Duration.ofSeconds(2))
                        .header("Authorization", "Bearer " + token)
                        .GET()
                        .build();

                var response = http.send(
                        req, HttpResponse.BodyHandlers.ofString());
                assertEquals(200, response.statusCode());
                assertEquals("order-" + i, response.body());
            }

            assertEquals(3, server.getRequestCount());

            RecordedRequest tokenReq =
                    server.takeRequest(1, TimeUnit.SECONDS);
            RecordedRequest get1 =
                    server.takeRequest(1, TimeUnit.SECONDS);
            RecordedRequest get2 =
                    server.takeRequest(1, TimeUnit.SECONDS);

            assertNotNull(tokenReq);
            assertNotNull(get1);
            assertNotNull(get2);

            assertEquals("POST", tokenReq.getMethod());
            assertEquals("/token", tokenReq.getPath());
            assertTrue(tokenReq.getHeader("Authorization")
                    .startsWith("Basic "));
            assertEquals(
                    "application/x-www-form-urlencoded",
                    tokenReq.getHeader("Content-Type"));

            String form = tokenReq.getBody().readUtf8();
            assertTrue(form.contains("grant_type=client_credentials"));
            assertTrue(form.contains("scope=orders.read"));

            assertEquals("Bearer fake-A",
                    get1.getHeader("Authorization"));
            assertEquals("Bearer fake-A",
                    get2.getHeader("Authorization"));
            assertFalse(get1.getHeader("Authorization")
                    .startsWith("Basic "));
        } finally {
            server.shutdown();
        }
    }
}
~~~

This test proves **1 token POST + 2 resource GETs**, proper client auth at the token endpoint, proper Bearer header to the API, and no secret sent on resource requests. Asserting status 200 alone is insufficient; inspect `RecordedRequest` to verify method/headers/form.

### 16.2. Verifying Basic Base64 encoding

To test special characters accurately, check client IDs/secrets containing colons, plus signs, and Unicode. Tests should:

1. Read the Basic header at the token endpoint.
2. Strip the `Basic ` prefix and Base64-decode.
3. Split the **form-encoded** username and password properly.
4. Compare against `URLEncoder.encode(clientId, UTF_8)` and `URLEncoder.encode(clientSecret, UTF_8)`.
5. Never print real secrets to stdout on assertion failure.

Example fragment:

~~~java
String header = tokenReq.getHeader("Authorization");
assertNotNull(header);
assertTrue(header.startsWith("Basic "));

String decoded = new String(
        java.util.Base64.getDecoder().decode(
                header.substring("Basic ".length())),
        java.nio.charset.StandardCharsets.UTF_8);

String expected =
        java.net.URLEncoder.encode("a:b+ç",
                java.nio.charset.StandardCharsets.UTF_8)
        + ":"
        + java.net.URLEncoder.encode("s:e+c",
                java.nio.charset.StandardCharsets.UTF_8);

assertEquals(expected, decoded);
~~~

This fragment uses `tokenReq` assuming the test initialized the provider with the exact ID/secret in `expected`; it is not a standalone Java class. The data are synthetic test secrets only.

### 16.3. Testing single-flight under concurrent load

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.net.URI;
import java.net.http.HttpClient;
import java.util.ArrayList;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class TokenConcurrentTest {

    @Test
    void eightCallersTriggerOnlyOneRefresh() throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();
        var executor = Executors.newFixedThreadPool(8);

        try {
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type", "application/json")
                    .setBody("{\"access_token\":\"fake-A\","
                            + "\"token_type\":\"Bearer\","
                            + "\"expires_in\":3600}"));

            var provider = new ClientCredentialsTokenProvider(
                    HttpClient.newHttpClient(),
                    URI.create(server.url("/token").toString()),
                    "test-client", "test-secret", "orders.read");

            CountDownLatch start = new CountDownLatch(1);
            ArrayList<Future<String>> futures = new ArrayList<>();

            for (int i = 0; i < 8; i++) {
                futures.add(executor.submit(() -> {
                    start.await();
                    return provider.accessToken();
                }));
            }

            start.countDown();
            for (var future : futures) {
                assertEquals("fake-A",
                        future.get(3, TimeUnit.SECONDS));
            }

            assertEquals(1, server.getRequestCount());
        } finally {
            executor.shutdownNow();
            server.shutdown();
        }
    }
}
~~~

This is a concurrency test over loopback sockets, not just a mock of `accessToken()`. It demonstrates single-flight within **one provider instance**. Across 20 pods, each pod may still refresh independently; size AS budgets accordingly. On overloaded CI runners, increase latch/future timeouts reasonably rather than relying on `Thread.sleep(50)` to “wait for concurrency.”

### 16.4. Testing error scenarios

| Scenario | Mock response | What to verify |
| --- | --- | --- |
| Token `invalid_client` | 401 JSON | Never return an empty cached token; no blind retry |
| Token `invalid_scope` | 400 JSON | Fix registration/scope |
| Token 429 | 429 + Retry-After | No refresh storm |
| Token 503 | 503 | Separate AS metrics/circuit breaker |
| Missing `token_type` | 200 JSON missing field | Reject malformed response |
| Non-Bearer token type | 200 `token_type=MAC` | Never attach token as Bearer |
| Invalid `expires_in` | 200 negative/string | Do not cache erroneously |
| Oversized token response | 200 huge body | Size limit and memory safety |
| Token endpoint redirect | 302 to external host | Never send secret to unfamiliar origin |
| Resource `401 invalid_token` | 401 WWW-Authenticate | Invalidate right token, bounded GET retry |
| Resource `403 insufficient_scope` | 403 | Never refresh repeatedly |
| Resource 404 | 404 | Never assume token expired |
| POST timeout after body | Server already recorded transaction | No blind retry; reconcile |

### 16.5. Testing token expiration without long sleeps

To test near-expiry behavior, refactor the provider to accept an injectable **monotonic ticker**. Tests use a fake ticker:

- Token has 120s TTL and 12s margin.
- At 100s fake elapsed, cache is still reused.
- At 109s, provider reacquires a new token.
- If reacquisition fails, never publish an invalid token.

Never sleep for minutes in unit tests; CI timing will be flaky. Also test refresh races: a thread getting 401 for token `A` must not invalidate token `B` just acquired by another thread.

## 17. Security Hardening and Secret Rotation

### 17.1. HTTPS and destination control

Both token and resource endpoints must run over proper TLS. Never disable certificate validation to “fix” handshake failures. Use TLS hostname verification, managed CA truststores, proxy policies, and destination allowlists.

**Disable or strictly control automatic redirects**, especially on requests carrying `Authorization`. A redirect from Orders API to an untrusted domain must never receive the Bearer token. Similarly, a token POST must never carry client secrets to a host indicated by `Location` or user input.

### 17.2. Managing shared secrets

- Never commit `client_secret`/private keys to repositories.
- Use secret managers/credential injection per deployment.
- Never pass secrets in query strings or command-line args exposed in process lists.
- Maintain a rotation schedule and emergency revocation plan.
- When the AS permits overlap, deploy the new secret before revoking the old one.
- Verify all replicas have rolled out before revoking.
- Watch for `invalid_client` spikes after rotation.
- Previously issued access tokens may remain valid until expiry or explicit revocation per AS policy; rotating a secret **does not always invalidate existing tokens immediately**.

### 17.3. Sender-constrained tokens

Bearer tokens generally allow “whoever holds the token to use it within its valid scope.” When token-theft risk is high, consider **mTLS-bound access tokens** or **DPoP** if supported by AS/RS. Distinguish:

- mTLS authenticating the client to the AS.
- Access tokens bound to a certificate/key at the RS.

The two are related but not automatically equivalent. When using proxies/service meshes, protect TLS termination, certificate forwarding, and trust headers.

### 17.4. Never log tokens or Basic credentials

Avoid enabling full request/response logging on token endpoints and protected APIs. Never record:

- `Authorization: Basic ...`.
- `Authorization: Bearer ...`.
- Raw token responses or `access_token`.
- Client secrets, private keys, raw JWTs.
- URLs containing tokens or secrets.
- Error messages containing sensitive headers/bodies.

You may log **registration name, AS/RS logical names, status class, normalized OAuth error code, token acquisition duration, and cache hit/miss**; never place tokens/secrets into metric labels.

## 18. Observability and Incident Analysis

| Metric | Source | Meaning |
| --- | --- | --- |
| `oauth.token.acquire.duration` | Client/AS | Is the token endpoint slow? |
| `oauth.token.acquire.errors` | Client/AS | `invalid_client`, 429, 503 |
| `oauth.token.cache.hit` | Token manager | Are tokens acquired too frequently? |
| `oauth.token.refresh.count` | Cache/provider | Is there a refresh storm? |
| `oauth.token.singleflight.wait` | Local cache | Are many callers waiting on one refresh? |
| `http.client.duration` | Resource client | Is Orders/Payments API slow? |
| `http.client.status_class` | Resource client | Are 401/403/429/5xx rising? |
| `http.client.attempts` | Retry owner | Is there retry amplification? |
| `pool.pending` | HTTP transport | Is the pool congested before sending? |
| `bulkhead.rejected` | Admission controller | Is in-flight concurrency overloaded? |
| `oauth.registration.errors` | Config/AS | Wrong scope/client auth? |

These metric names are **suggested examples**, not claims that Spring/Micrometer emits all of them out of the box. Keep tags low-cardinality: `registration=partner-orders`, `grant_type=client_credentials`, `downstream=orders`, `status=401`. Never put access tokens, client secrets, raw URLs containing PII, user IDs, or transaction IDs into metric labels.

### 18.1. Four operational scenarios

**AS 503, RS healthy:** requests holding valid cached tokens continue succeeding; requests needing new tokens fail. Do not conclude Orders API is down.

**Resource 401 spikes after rotation:** check issuer/audience/token cache/interceptor; do not infinitely retry tokens. Replicas may still hold stale tokens.

**Resource 403 spikes after deploy:** check scope, permissions, tenant mappings, and grant policies. Do not arbitrarily escalate permissions.

**Token POST rate exceeds resource QPS:** suspect a refresh storm/broken cache key or every request fetching a fresh token. Measure cache hits and concurrency before enlarging connection pools.

## 19. Common Misconceptions

**“Client credentials represent a user.”** False; they represent the client/workload and the application's own permissions.

**“A Bearer token is the client secret.”** False; the client secret is for the token endpoint, while the access token is for the resource API.

**“`POST /token` sends JSON by default.”** Not in standard OAuth 2.0 client credentials; use form-urlencoded.

**“Base64 Basic encrypts the secret.”** False; Base64 offers zero protection if the header is exposed.

**“Access tokens are always JWTs.”** No. Tokens can be opaque; the RS must validate them.

**“Scope and audience are the same thing.”** False; scope defines permissions, audience defines the target API.

**“Having `orders.read` works on every API.”** No; issuer/audience/tenant/resource policies still apply.

**“Every GET should fetch a fresh token.”** No; cache valid tokens and bound refreshes.

**“`expires_in` is measured in milliseconds.”** False; it is measured in seconds.

**“Client credentials always includes a `refresh_token`.”** No; usually the client requests a new access token via the same grant.

**“401 always means the token expired.”** No; issuer/audience/signature/config may be wrong.

**“403 can be fixed by refreshing the token like 401.”** Usually false; missing scopes/permissions require updating grant policy.

**“If the token endpoint fails, Orders API is broken.”** Not necessarily; AS and RS are separate upstreams.

**“One global Bearer interceptor for every URL is safe.”** False; it risks leaking tokens on redirects/SSRF/dynamic URIs.

**“Adding the Spring OAuth2 starter makes RestClient attach tokens to every call automatically.”** Not by default; you need an authorized-client manager/interceptor or appropriate integration.

**“WebClient `retryWhen` properly refreshes tokens on every 401.”** No; subscription retry is not OAuth reauthorization.

**“Refreshing the token and retrying a timed-out POST won't duplicate anything.”** False; the server may have committed side effects before the response was lost.

**“Rotating the client secret immediately invalidates all old tokens.”** Not necessarily; depends on the AS, revocation, and TTL.

**“Not logging bodies is enough to keep tokens safe.”** Insufficient; Authorization headers, URLs, exceptions, and traces can also leak secrets.

## 20. Production Deployment Checklist

- [ ] Use client credentials for confidential M2M workloads, never for public clients storing secrets.
- [ ] Separate client identity from end-user delegation.
- [ ] Define AS and RS endpoints via allowlist; HTTPS only in production.
- [ ] Never follow uncontrolled redirects from the token endpoint.
- [ ] Use proper `grant_type=client_credentials` and form-urlencoded requests.
- [ ] Client authentication matches registration: Basic, mTLS, or signed assertion.
- [ ] Never send multiple client authentication methods simultaneously.
- [ ] Never send `client_secret` to a Resource Server.
- [ ] Attach Bearer tokens only for matching destinations/audiences.
- [ ] Grant least-privilege scopes, separating read/write where needed.
- [ ] RS validates issuer, audience, expiry, signature/introspection, scope, and tenant authorization.
- [ ] Token cache keys include registration/scope/resource/tenant.
- [ ] TTL measured in seconds; proactive refresh with sensible safety margin.
- [ ] Cache is thread-safe with single-flight coordination.
- [ ] Never fall back to expired tokens generally when AS fails.
- [ ] Secrets stored in secret manager/protected env injection with rotation/revocation plan.
- [ ] Separate token endpoint timeouts/breakers/metrics from the resource API.
- [ ] Business deadline includes token acquisition, resource calls, and retries.
- [ ] Distinguish `invalid_client`/`invalid_scope` from AS 429/503.
- [ ] `401 invalid_token` triggers bounded refresh/retry only on eligible operations.
- [ ] `403 insufficient_scope` does not refresh infinitely.
- [ ] Side-effecting POSTs require idempotency/reconciliation on lost responses.
- [ ] Reactive pipelines never block the event loop during token acquisition/retries.
- [ ] Test Basic/form token requests, Bearer headers, caching, and concurrency.
- [ ] Test 401/403, `invalid_client`, scope mismatch, redirects, and rotation.
- [ ] Never log Basic, Bearer, token responses, private keys, or credentials in tracing/metrics.

## 21. Hands-On Exercises

1. Draw an AS/RS/client sequence diagram for `GET /v1/orders/A-42` and explain which credential goes to which endpoint.
2. Send a token POST with `grant_type=client_credentials` and scope `orders.read` as form-urlencoded; explain why JSON deviates from the spec.
3. Test Basic auth when client ID/secret contain colons, plus signs, and Unicode.
4. Configure two registrations `orders.read` and `payments.write`; design cache keys to avoid wrong-audience reuse.
5. Run MockWebServer: one token POST issuing a token for two resource GETs; assert total request counts.
6. Inject a fake monotonic clock to test expiry refresh without sleeping for minutes.
7. Launch 20 concurrent callers against one provider and verify single-flight behavior.
8. Simulate token endpoint `invalid_client`/`invalid_scope`; verify the app does not retry endlessly.
9. Simulate AS 429/503; add retry budgets/backoff/`Retry-After`.
10. Wire Spring Boot OAuth2 client registration + service-style manager + RestClient interceptor.
11. Wire a reactive manager + WebClient OAuth filter; verify the event loop is never blocked.
12. Create a Feign `RequestInterceptor` scoped strictly to Orders; verify tokens are never sent to other clients.
13. Simulate resource `401 invalid_token`; invalidate the used token and reacquire at most once for GET.
14. Simulate resource `403 insufficient_scope`; verify no blind refresh.
15. Test that redirects to another host never forward Authorization.
16. Simulate a payment POST losing its response after commit; explain why a new token does not resolve an unknown business outcome.
17. Design a secret rotation with overlap across multiple replicas and a dashboard tracking auth failures.

### Self-Check Questions

**1.** When should client credentials be used?  
**Answer:** When a confidential client/service needs to call an API using the application's own identity and permissions, with no direct interactive user.

**2.** How do a client secret and an access token differ?  
**Answer:** The client secret authenticates with the Authorization Server; the access token is presented to the Resource Server to gain access.

**3.** Why is the token request form-urlencoded?  
**Answer:** That is the format specified for OAuth 2.0 token endpoint client credentials grants; JSON is used only when a provider has a documented custom extension.

**4.** What does `expires_in=3600` mean?  
**Answer:** The token remains valid for approximately 3600 seconds per the response, not milliseconds.

**5.** Is a refresh token mandatory in client credentials?  
**Answer:** No; normally the client requests a fresh token via client credentials when the access token expires.

**6.** Is an access token always a self-decodable JWT?  
**Answer:** No; access tokens can be opaque. The Resource Server is responsible for validating tokens per contract.

**7.** How does scope differ from audience?  
**Answer:** Scope specifies permitted actions/rights; audience specifies the target resource/API intended to accept the token.

**8.** Why is single-flight refresh needed?  
**Answer:** So multiple threads encountering a cache miss or expiry simultaneously do not flood the AS with redundant token requests.

**9.** Should 401 and 403 be handled identically?  
**Answer:** No. 401 can mean missing/invalid token; 403 usually indicates authorization/scope denial. Always check `WWW-Authenticate` and the contract.

**10.** After refreshing a token, can you immediately retry a timed-out payment POST?  
**Answer:** No. The server may have committed. You need server-supported idempotency or status querying/reconciliation.

> **Takeaway:** `client_credentials` lets a **confidential service** use its own identity to obtain an **access token** from an Authorization Server and call a Resource Server with a **Bearer token**. Permissions must be constrained by **scope/audience/issuer**, tokens need proper **caching and single-flight** lifecycles, client secrets must be protected and rotated, and **timeouts, retries, and idempotency** must stay cleanly separated between the token endpoint and business APIs.
