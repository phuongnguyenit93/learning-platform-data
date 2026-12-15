# Forwarding Access Tokens Downstream Through an API Gateway

## 1. Context and Objectives

In systems using an **API Gateway**, clients typically call only a single public address, while the gateway routes requests to backend services (*downstream services*). When a client sends an OAuth 2.0 **access token**, the gateway must decide whether it is allowed to forward that token downstream or must obtain a different token suited to the downstream service.

This lesson falls within **SECURITY_TOKEN_SECURITY_FUNDAMENTALS**: understanding trust models and the secure token lifecycle, distinguishing access tokens from ID tokens and refresh tokens, validating claims, scopes, and audiences, storing and revoking tokens, and mitigating token theft or replay. The specific topic in the **API gateway** chapter is **forwarding access tokens downstream**.

After this lesson, learners can:

- Describe the client → gateway → downstream flow and identify who is responsible for authentication and authorization.
- Distinguish **token relay** (forwarding an existing access token) from **token exchange** (exchanging for a new access token for downstream).
- Decide when a token may be forwarded based on `iss`, `aud`, `exp`, `scope`, and delegation policies.
- Avoid mistakenly sending refresh tokens, ID tokens, tokens for other services, or tokens into logs, URLs, and untrusted headers.
- Design error handling, testing, and monitoring for secure token forwarding flows.

## 2. Components and Trust Boundaries

| Component | Role | What Must Be Trusted or Verified |
| --- | --- | --- |
| **Client** | Web app, mobile app, or API caller | May present an access token, but must not self-declare identity or permissions via arbitrary headers. |
| **Authorization Server (AS/IdP)** | Issues access tokens under OAuth 2.0; may support OpenID Connect (OIDC) | Gateway and downstream must know the trusted issuer, signing keys, or corresponding introspection endpoint. |
| **API Gateway** | Receives requests, verifies tokens and perimeter policies, selects routes, forwards requests | The gateway is a policy enforcement point; a token reaching the gateway does not mean it is valid for every downstream. |
| **Downstream Resource Server** | API executing business logic, such as Orders API or Payments API | Must validate tokens issued for itself and enforce permissions on actual operations and data. |

An **access token** is a credential used to access protected resources. It may be a **JWT** (APIs can locally verify signatures and claims) or an **opaque token** (often requiring introspection with the authorization server). Format does not determine whether a token may be forwarded; what decides is **issuance context, intended recipient (`audience`), and granted permissions**.

An **ID token** in OIDC provides information about the user's authentication event to the *client*; it does not replace an access token when calling APIs. A **refresh token** is used to request new access tokens at authorized components; never forward refresh tokens to business APIs. With a **bearer token**, anyone holding a valid copy of the token can attempt to use it, so the token must be protected across its entire path.

## 3. Purpose-Aligned Token Relay Flow

For instance, a client holds an access token issued for `orders-api` with scope `orders:read`. The client calls `/api/orders/123` on the gateway; the gateway forwards the request to Orders API after verifying the token and route policy.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization Server
    participant G as API Gateway
    participant O as Orders API

    C->>AS: Request access token per OAuth 2.0
    AS-->>C: access token (aud=orders-api; scope=orders:read)
    C->>G: GET /api/orders/123 + Authorization: Bearer token
    G->>G: Check issuer, signature/introspection, expiration
    G->>G: Check aud, scope, and target route
    G->>O: GET /orders/123 + Authorization: Bearer token
    O->>O: Re-verify token, audience, and permission on order 123
    O-->>G: 200 OK (only authorized data)
    G-->>C: 200 OK
```

In this model, the gateway and Orders API jointly protect `orders-api` resources. The gateway can verify tokens as a perimeter policy enforcement point; Orders API must still verify tokens and business permissions itself because requests might also arrive via an internal path or a misconfigured route.

Example claims payload of a **hypothetical JWT access token** after successful verification:

```json
{
  "iss": "https://login.example.com",
  "sub": "user-42",
  "aud": ["orders-api"],
  "client_id": "mobile-client",
  "scope": "orders:read",
  "iat": 1893452400,
  "exp": 1893456000
}
```

These values are illustrative only, not a usable token. `aud` may be a string or an array depending on the token profile; the claim name representing scope also depends on the authorization server (for example, string `scope` or array `scp`). Never rely on manually decoded JSON before verifying the signature, issuer, expiration, and related constraints.

The request entering the gateway may look like:

```http
GET /api/orders/123 HTTP/1.1
Host: api.example.com
Authorization: Bearer <orders-api-access-token>
```

After authentication and authorization checks, the gateway sends the request to a fixed, trusted downstream address:

```http
GET /orders/123 HTTP/1.1
Host: orders-service.internal
Authorization: Bearer <same-valid-access-token>
X-Request-ID: req-12345
```

The gateway **forwards only a verified access token permitted for that route**. `X-Request-ID` is a request correlation identifier; it must not contain tokens, secrets, or anything treated as identity proof.

### 3.1. `Authorization` Does Not Create Trust by Itself

The `Authorization: Bearer ...` header is merely a credential carrier. The gateway must verify the token **before** forwarding. Downstream services must not assume a token is valid simply because the request passed through the gateway. Likewise, a client-sent `X-User-Id: user-42` header does not prove the caller is `user-42`; if the system genuinely uses internal identity headers, client-supplied headers must be stripped and regenerated only through an authenticated communication mechanism between trusted components.

### 3.2. `audience` Binds a Token to Its Recipient

Suppose there are two APIs: `orders-api` and `payments-api`. A token with `aud=orders-api` must not be used to call Payments API, even if it bears a valid signature from the same issuer. A common flaw is verifying only the signature and expiration, then forwarding the token to **whichever** downstream the client requests.

For a gateway serving multiple APIs, `aud` checks must be tied to the **target route**: `/api/orders/**` requires an audience appropriate for Orders API; `/api/payments/**` requires an audience appropriate for Payments API. If the gateway itself is a resource server with its own audience (`edge-api`) while downstream only accepts `orders-api`, **token exchange** is normally required to get a new token rather than forwarding the `edge-api` token as-is.

## 4. Choosing the Right Token Forwarding Strategy

| Scenario | Strategy | Rationale |
| --- | --- | --- |
| Client sends an access token issued for Orders API; gateway acts as a guard in front of Orders API | **Relay the same access token** | Audience and scope already match Orders API; avoids an extra token issuance. |
| Client sends a token specific to the gateway, while Orders API requires a different audience | **Token exchange** | Obtains a new token with `aud=orders-api`, narrowed scope, and suitable lifetime. |
| Gateway calls a service using **the gateway's own permissions**, not representing a user | **Client credentials** or equivalent workload identity | Downstream recognizes the principal as an application/service rather than assuming an end user. |
| Gateway/BFF holds a login session and calls downstream on behalf of a user | **Store token server-side; relay or exchange by audience** | Avoids exposing access/refresh tokens unnecessarily while preserving authorization context. |
| Token is bound to a client's DPoP key or mTLS certificate | **Dedicated delegation design; often requires exchange/re-issuance** | Copying only the access token string onto another connection can lose key-possession proof or fail recipient checks. |

### 4.1. Token Relay (Forwarding the Original Access Token)

Token relay is appropriate when **all** of the following hold:

1. The token is an **access token**, issued by a trusted issuer, currently valid, and permitted for use at the target resource server.
2. The token's `aud` includes the exact downstream to call, or satisfies an explicitly published audience policy for that resource; never broaden audience by guesswork.
3. Granted `scope`/permissions allow the current action, along with other conditions such as tenant, client, or route policy.
4. The gateway sends tokens only to **configured trusted upstreams**; users cannot arbitrarily specify destination URLs or leak tokens to another host.
5. Communication channels and logs are configured to minimize bearer token exposure, while downstream independently runs security checks.

Relaying preserves the identity and permissions inside the token; the gateway **cannot** modify `aud`, `sub`, `scope`, or `exp` on a JWT and treat it as a valid new token. Modifying claims on a signed JWT breaks its signature. With opaque tokens, the gateway cannot even infer claims from the token string alone.

### 4.2. Token Exchange (Exchanging for a Downstream-Appropriate Token)

When trust boundaries must be separated, the gateway can use OAuth 2.0 Token Exchange (RFC 8693), if supported by the authorization server and allowed by policy:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as API Gateway
    participant AS as Authorization Server/STS
    participant O as Orders API

    C->>G: Request + access token (aud=edge-api)
    G->>G: Verify token and route authorization
    G->>AS: Request exchange subject_token + resource/audience=orders-api
    AS->>AS: Validate delegation, client, subject, and allowed scope
    AS-->>G: New access token (aud=orders-api, narrowed scope)
    G->>O: Request + Bearer new access token
    O->>O: Verify token intended for Orders API
    O-->>G: Response
    G-->>C: Response
```

A token exchange request at the protocol level may look like this (values and client authentication method depend on configuration):

```http
POST /oauth2/token HTTP/1.1
Host: login.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:token-exchange
&subject_token=<inbound-access-token>
&subject_token_type=urn:ietf:params:oauth:token-type:access_token
&requested_token_type=urn:ietf:params:oauth:token-type:access_token
&audience=orders-api
&scope=orders:read
```

This example omits **how the gateway authenticates to the authorization server**; real systems must use an appropriate method and never log request bodies containing `subject_token`. The authorization server decides whether to permit the exchange; the gateway must not claim authority to elevate scopes. The output token should have a narrow audience, least-privilege permissions, and a sensible lifetime. When acting-on-behalf-of attribution is needed, the authorization server can express actor/delegation context according to its policy.

Alongside token exchange, OAuth 2.0 Resource Indicators (RFC 8707) allow clients to specify target resources when requesting tokens **if** the authorization server supports it. Which approach fits depends on the architecture and authorization contract; you cannot assume every issuer supports these features.

### 4.3. Client Credentials Do Not Carry End-User Identity

If the gateway calls a technical health-check service using **the gateway's own permissions**, it can obtain a service access token via client credentials. Here, `sub` or `client_id` (depending on the issuer) identifies the workload/client, not an end user. Never attach the original request's `X-User-Id` to a service token and treat it as acting on behalf of the user. A downstream service acting for a user requires a designed and verified delegation mechanism.

## 5. Verification Workflow at Gateway and Downstream

### Step 1: Identify the Inbound Token

For HTTP bearer tokens, read the exact `Authorization` header and accept `Bearer <token>` syntax per policy. Reject requests missing tokens on authenticated routes, with malformed syntax, or with multiple ambiguous credential values. Do not read tokens from query strings, paths, `Referer`, or custom headers without a controlled protocol design.

### Step 2: Verify Authenticity and Validity

For a **JWT access token**, the resource server verifies at minimum:

- Signature using an allowed algorithm and key belonging to a trusted issuer; never accept insecure algorithms or select keys from untrusted data.
- `iss` matches the configured issuer; `exp`, `nbf` (if present), and time constraints fall within acceptable bounds.
- The token is of the expected type supported by the API, including `typ`/profile constraints when enforced by the issuer and resource server, preventing ID tokens from being confused with access tokens.
- `aud` aligns with the target resource server/route; other critical claims are interpreted per the agreed token profile.

JWKS can be cached and refreshed when signing keys rotate. When no trusted key is available or the token cannot be verified, **fail in a controlled manner (reject)**—never skip signature verification to avoid downtime.

For an **opaque access token**, typically call the **introspection** endpoint (RFC 7662) over a secure connection with proper caller authentication; check the `active` result along with issuer/audience/scope or equivalent data per the issuer contract. If introspection fails or returns an invalid result, do not treat the token as valid. Cache positive results if needed, but use a short TTL that does not exceed token expiration and accepts the resulting revocation detection delay.

### Step 3: Check Route- and Action-Bound Permissions

Example:

| Request | Required Audience | Minimum Scope at Gateway | Additional Checks Downstream |
| --- | --- | --- | --- |
| `GET /api/orders/123` | `orders-api` | `orders:read` | Whether the caller is permitted to view order `123`. |
| `POST /api/orders` | `orders-api` | `orders:write` | Order creation rules, tenant, business limits. |
| `POST /api/payments` | `payments-api` | `payments:write` | Payment permissions, transaction state, risk limits. |

Scope expresses granted capability at the API level; it does **not** answer whether a user may access record `123`. Downstream services must enforce permissions by subject, tenant, and concrete data (to prevent cross-user object access vulnerabilities).

### Step 4: Select Trusted Routes and Sanitize Headers

The gateway routes to a system-controlled list of downstreams, applying timeouts, request size limits, and appropriate network rules. Strip identity headers that clients could spoof, such as `X-User-Id`, `X-User-Roles`, and `X-Authenticated-User` if the system uses them. Do not forward unrelated credentials; when relaying a token, set **a single** matching `Authorization: Bearer ...` header.

`Forwarded`/`X-Forwarded-*` headers also require a trust policy matching your reverse proxy infrastructure. Accept only values built by trusted proxies; never use client-modified source IP or scheme headers for authorization decisions.

### Step 5: Independent Downstream Verification

Downstream verifies that the access token is valid, matches its own audience, holds suitable scopes, and satisfies business permissions. Running services only on an internal network or behind an API Gateway **does not replace** these checks. If token exchange is used, downstream verifies only the newly issued token meant for it; it does not need to receive the inbound token intended for the gateway.

## 6. Java Example with Spring Cloud Gateway (WebFlux)

The example below illustrates **a single route** for Orders API using JWT access tokens. The gateway acts as an OAuth 2.0 Resource Server; Spring Security authenticates the bearer token before the route filter reads `JwtAuthenticationToken`.

```yaml
# application.yml (illustrative)
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://login.example.com
```

In real configurations, per-route audience must be checked; `issuer-uri` **does not automatically ensure** tokens carry the right audience for all services. The core logic can be expressed as follows (omitting imports and auxiliary wiring to focus on security):

```java
@Configuration
public class OrdersGatewayConfiguration {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(ex -> ex
                .pathMatchers("/api/orders/**").authenticated()
                .anyExchange().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2.jwt(Customizer.withDefaults()))
            .build();
    }

    @Bean
    RouteLocator ordersRoutes(RouteLocatorBuilder builder) {
        return builder.routes()
            .route("orders-api", r -> r
                .path("/api/orders/**")
                .filters(f -> f
                    .rewritePath("/api/(?<remaining>.*)", "/${remaining}")
                    .filter((exchange, chain) ->
                    exchange.getPrincipal()
                        .ofType(JwtAuthenticationToken.class)
                        .switchIfEmpty(Mono.error(
                            new ResponseStatusException(HttpStatus.UNAUTHORIZED)))
                        .flatMap(authentication -> {
                            Jwt jwt = authentication.getToken();

                            // Issuer, signature, and expiration have already been
                            // validated by Spring Security before this step.
                            if (!jwt.getAudience().contains("orders-api")) {
                                return Mono.error(new ResponseStatusException(
                                    HttpStatus.UNAUTHORIZED, "Invalid audience"));
                            }

                            HttpMethod method = exchange.getRequest().getMethod();
                            boolean readRequest = HttpMethod.GET.equals(method)
                                || HttpMethod.HEAD.equals(method);
                            String requiredAuthority = readRequest
                                ? "SCOPE_orders:read" : "SCOPE_orders:write";

                            boolean allowed = authentication.getAuthorities().stream()
                                .anyMatch(a -> requiredAuthority.equals(a.getAuthority()));
                            if (!allowed) {
                                return Mono.error(new ResponseStatusException(
                                    HttpStatus.FORBIDDEN, "Insufficient scope"));
                            }

                            ServerHttpRequest outgoing = exchange.getRequest()
                                .mutate()
                                .headers(headers -> {
                                    headers.remove("X-User-Id");
                                    headers.remove("X-User-Roles");
                                    headers.remove("X-Authenticated-User");
                                    headers.setBearerAuth(jwt.getTokenValue());
                                })
                                .build();

                            return chain.filter(exchange.mutate()
                                .request(outgoing).build());
                        })))
                .uri("https://orders-service.internal"))
            .build();
    }
}
```

The snippet illustrates three key practices: **never read an unverified token to claim identity**, check `aud` and scope per route, and remove client-sent identity headers before forwarding. Production systems must add appropriate TLS/mTLS configuration, RFC 6750 bearer error handling, granular HTTP method/path policies, and token verification at Orders API. With multiple routes, extract audience and scope policies into explicit per-service configuration.

> **Note on Spring Cloud Gateway's `TokenRelay`:** the filter named `TokenRelay` is typically used alongside the **OAuth2 Client/authorized client** mechanism to retrieve a currently managed access token and send it downstream. Do not assume that merely enabling `TokenRelay` will automatically verify and relay all inbound bearer tokens in a **Resource Server** configuration. Clarify whether the application uses OAuth2 Client, Resource Server, or both, and test the credential path.

## 7. Security Risks and Mitigations

| Risk | Concrete Scenario | Mitigation |
| --- | --- | --- |
| **Wrong audience / confused deputy** | Token meant for Orders API is sent by the gateway to Payments API | Enforce audience checks per route; use exchange when crossing resource boundaries. |
| **Header spoofing** | Client sends `X-User-Id: admin` so downstream thinks it is an administrator | Strip inbound identity headers; downstream verifies tokens or signed/authenticated internal identity mechanisms. |
| **Bearer token exposure** | Gateway logs raw `Authorization` or URLs containing tokens in access logs | Mask/redact credentials; keep tokens out of URLs, traces, errors, and analytics. |
| **Routing to client-controlled hosts** | Client exploits open redirect/SSRF to make the gateway send tokens to an unknown host | Relay only to a fixed upstream allowlist; validate redirects and proxy settings. |
| **Token replay** | Token is copied and reused before `exp` | Use TLS, short-lived tokens, narrow scopes; consider DPoP/mTLS sender-constrained tokens where appropriate. |
| **Confusing ID tokens with access tokens** | Client uses an ID token to call an API because it has a valid `sub` | Check token type/profile and resource server audience; never treat ID tokens as API credentials. |
| **Excessive privilege** | Gateway relays a broad-scope token to many services | Downscope with token exchange; split tokens by resource; enforce least privilege. |
| **Cross-tenant or object permission bypass** | Valid token accesses an order belonging to a different tenant | Enforce tenant, ownership, and record-level permissions downstream. |
| **Trusting revoked tokens** | JWT has not expired yet, though session or privileges were revoked | Short-lived tokens, appropriate revocation/denylist mechanisms, or introspection if required by architecture. |
| **Over-reliance on the gateway** | Internal calls bypass the gateway and hit APIs directly | Downstream verifies tokens independently; apply network controls and workload identity. |

### 7.1. Sender-Constrained Tokens: DPoP and mTLS

Standard bearer tokens can be relayed in headers once audience and trust conditions are satisfied. However, **DPoP** (RFC 9449) binds an access token to the holder's key; a DPoP proof is also tied to the HTTP method and target URL. An **mTLS-bound access token** binds the token to a client certificate. When the gateway becomes the caller to downstream, merely copying the token can cause downstream to miss or fail key-possession proof verification.

Do not copy a client's DPoP proof and reuse it against a different downstream URL. Explicitly design where proof terminates, how subsequent hops sign, and what delegation rights the gateway holds, or exchange for a downstream-specific access token. Never downgrade a sender-constrained token to a plain bearer token just to make relaying convenient.

### 7.2. Lifecycle, Storage, and Revocation

The gateway should hold access tokens only for the scope of request processing; if exchanged tokens are cached, the cache key must accurately reflect issuer, subject, client, audience, scope, and delegation context, with a TTL not exceeding token validity. Never cache solely by user ID, as that can mix tokens across different clients, tenants, or scopes. Protect caches, memory, and logs from unauthorized access.

For self-signed/locally verified JWTs, revocation at the authorization server **does not mean** every resource server immediately knows the token was revoked; design short lifetimes or verification/denylist checks per risk requirements. With opaque tokens, introspection helps detect inactive tokens, though caching introduces a delay window. Never forward refresh tokens through the gateway to downstream services so those services can renew tokens for the client.

### 7.3. HTTP, RPC, and Asynchronous Jobs

Direct access token relay fits synchronous requests with a clear relationship to the caller best. For gRPC, credential-bearing metadata must follow the same audience, TLS, and sensitive-data scrubbing rules as HTTP. For WebSockets, an authenticated handshake does not mean the token stays valid indefinitely; enforce connection-duration policies and periodic re-authentication as appropriate.

For queues, events, or multi-hour background jobs, never embed a short-lived client access token into a message for later worker use. Instead, send minimal job payload data, use a workload identity, and rely on a separate delegation/authorization mechanism capable of enforcing lifetimes and permissions.

## 8. Errors, Observability, and Safe Behavior

| Status | When Applied | Handling Guidance |
| --- | --- | --- |
| **401 Unauthorized** | Missing token, expired token, invalid signature, wrong issuer/audience, or invalid credential | Return an appropriate `WWW-Authenticate: Bearer` challenge; never expose tokens or signing key details in responses. |
| **403 Forbidden** | Valid access token, but missing scope/permissions for the action or object | May include `insufficient_scope` per RFC 6750 where appropriate; never auto-escalate scopes. |
| **502/503** or appropriate infrastructure error | Required upstream/authorization server unavailable | Fail closed, distinguish infrastructure errors from token errors; retry only with strict bounds and when safe. |
| **429 Too Many Requests** | Rate limit exceeded | Limit by verified identity/tenant/client where appropriate; never let arbitrary client headers decide rate-limit buckets. |

Never turn an introspection or token-exchange timeout into **bypassing** authentication. If exchange fails, never attempt to send an `edge-api` token straight to `orders-api` as a "fallback." For state-mutating requests, retry only after assessing idempotency or using an appropriate idempotency key.

For observability, record metrics such as `401/403` counts, token verification errors by category, exchange/introspection errors, upstream latency, and errors per route. You may log permitted issuer/route/client details and correlation IDs; avoid logging access tokens, refresh tokens, DPoP proofs, or full claims containing personal data. When incident investigation requires correlation, use irreversible identifiers and appropriate log protection policies.

## 9. Scenarios to Test

| Test Case | Input | Expected Outcome |
| --- | --- | --- |
| Valid read flow | Valid JWT, `aud=orders-api`, `scope=orders:read`, GET Orders API | Gateway relays exactly one token; Orders API verifies and returns permitted data. |
| Wrong audience | Valid JWT with `aud=payments-api` calling Orders API | Rejected with `401`; token is not sent to Orders API. |
| Insufficient scope | `aud=orders-api`, only `orders:read`, POST to create order | Rejected with `403` before any write occurs. |
| Expired token or forged signature | Expired JWT or invalid signature | Rejected with `401`; downstream is not called. |
| Spoofed identity header | Request contains `X-User-Id: admin` | Forged header is stripped; permissions derive solely from verified token. |
| Wrong token type | ID token/refresh token sent in place of access token | Rejected per token type/audience policy. |
| Route to another API | Token intended only for Orders API sent to Payments API | Token is not relayed to Payments API. |
| Inactive opaque token | Introspection returns `active=false` | Rejected with `401`; not forwarded. |
| Exchange failure | Gateway holds `edge-api` token, STS denies `orders-api` token | Fail closed; `edge-api` token is not substituted. |
| Downstream re-verification | Misconfigured gateway sends wrong-audience token | Downstream still rejects the token. |
| Duplicate credential headers | Request has multiple ambiguous `Authorization` values | Rejected before forwarding. |
| Logs and traces | Request with valid bearer token | No credential strings appear in logs/traces/URLs. |

In integration tests, inspect **the actual request delivered downstream**: right host, right path, exactly one bearer header when relaying, no client-injected spoofed identity headers, and no token relayed to non-allowlisted routes. Testing only the gateway's HTTP status is insufficient to detect token leakage to the wrong service.

## 10. Implementation Checklist

- [ ] Identify what resource server each downstream is, which issuers are trusted, and which audiences are accepted.
- [ ] Decide explicitly which routes **relay**, which **exchange**, and which use **service tokens**.
- [ ] Verify signature/introspection, issuer, expiry, token type, and audience before forwarding.
- [ ] Bind scopes/permissions to HTTP methods and business operations; downstream still enforces ownership and tenant checks.
- [ ] Transmit access tokens only over secure connections to trusted configured upstreams; never transmit ID/refresh tokens.
- [ ] Strip client-asserted identity headers; handle proxy and credential headers consistently.
- [ ] Keep tokens out of URLs, logs, metrics, traces, error messages, and message queues.
- [ ] Account for refresh/revocation, caching, signing key rotation, and issuer/introspection/token-exchange outages.
- [ ] Separately evaluate DPoP, mTLS-bound tokens, WebSocket/gRPC, and asynchronous jobs.
- [ ] Test both denial behavior and the actual forwarded request contents.

## 11. Rules to Remember

**Forwarding an access token** is an authorization decision crossing a trust boundary, not merely copying an `Authorization` header. An access token may only be relayed if it is still valid, has the right audience for downstream, carries sufficient permissions, and is sent only to a trusted target service. When audience, permissions, or delegation roles change, consider **token exchange** or another suitable issuance mechanism. The gateway enforces policy at the perimeter; downstream always enforces final access control on its own resources.

### Related Standards and Terminology

- **RFC 6750:** OAuth 2.0 Bearer Token Usage — transporting bearer tokens and handling errors.
- **RFC 7519:** JSON Web Token (JWT) — structure and common claims.
- **RFC 7662:** OAuth 2.0 Token Introspection — checking the state of opaque tokens.
- **RFC 7009:** OAuth 2.0 Token Revocation — revoking tokens at the authorization server.
- **RFC 8693:** OAuth 2.0 Token Exchange — exchanging tokens across contexts.
- **RFC 8707:** Resource Indicators for OAuth 2.0 — specifying target resources when requesting tokens.
- **RFC 9068:** JWT Profile for OAuth 2.0 Access Tokens — JWT profile for access tokens.
- **RFC 9449:** OAuth 2.0 DPoP — binding tokens with proof of key possession.
