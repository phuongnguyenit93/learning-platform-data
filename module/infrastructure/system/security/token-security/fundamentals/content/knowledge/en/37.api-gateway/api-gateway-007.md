# Gateway Downstream Trust: Trust Relationships Between the API Gateway and Backend Services

> **Chapter:** API gateway  
> **Module:** SECURITY_TOKEN_SECURITY_FUNDAMENTALS — Understand trust models and the secure token lifecycle; distinguish JWT, opaque token, access token, and refresh token in authentication, authorization, and OAuth 2.0/OIDC; validate claims, scope, audience, storage, revocation, and defenses against token theft or replay.

## 1. Why Must Downstream Trust Be Designed Explicitly?

Systems typically place an API Gateway at the ingress to route traffic, enforce rate limits, validate tokens, and apply global policies. Behind the gateway sit multiple services such as `orders-api`, `payments-api`, and `inventory-api`. The critical question is: **what can downstream services trust from what the gateway forwards, and based on what proof?**

Suppose a customer calls `GET /orders/42` through the gateway. The gateway successfully validating an access token **does not automatically** permit `orders-api` to trust every header, claim, or authorization decision. Connections can be misconfigured, direct routes into backends may exist, or attackers may spoof identity headers. Even an access token valid at the gateway might have been issued **for a different audience**, so backends must not accept it blindly.

**Gateway downstream trust** is how trust relationships between the gateway and downstream services are established and maintained. It answers four questions simultaneously:

1. **Who is calling?** An end user (`sub`), client application (`client_id`), the gateway, or an internal workload?
2. **What proof is accepted?** An access token issued by the authorization server, an exchanged token, or a signed internal assertion?
3. **Who is the proof intended for?** Does the token carry an `aud` matching the receiving service?
4. **What is allowed?** Do `scope`, business permissions, resource ownership, and transaction context allow the operation?

The goal is for **every trust boundary to have an explicit verification mechanism**, even when all services reside on the same internal network.

### Learning Outcomes

After this lesson, you can design authentication flows from client → gateway → downstream, choose between token relay and token exchange, verify JWTs or opaque tokens at the backend, protect identity from spoofed headers, and build test scenarios for bypass, token substitution, and replay.

## 2. Distinguishing Entities and Token Types

| Concept | Meaning in Gateway Flows | What to Avoid |
|---|---|---|
| **Authorization Server / Identity Provider** | Issues or validates access tokens per OAuth 2.0/OIDC policy | Equating it with the API Gateway or backend |
| **API Gateway** | Entry point for clients; routes and may verify/exchange tokens | Treating the gateway as a default trusted identity source without verification mechanisms |
| **Resource Server** | API enforcing resource access permissions, e.g., `orders-api` | Accepting every token simply because it passed through the gateway |
| **Access token** | Credential to call a resource, in JWT or opaque form | Using an ID token in place of an access token |
| **Refresh token** | Used with the authorization server to obtain new access tokens per policy | Forwarding refresh tokens to business APIs |
| **JWT access token** | Token carrying claims that can be signature-verified locally when conforming to profile | Decoding payload only and trusting its contents |
| **Opaque access token** | Reference string requiring a confirmation mechanism such as introspection at the authorization server | Treating an opaque string like a JWT, or merely checking non-emptiness |
| **ID token (OIDC)** | Communicates authentication outcome to an OIDC client; usually has the client as audience | Using it as a bearer credential to call downstream APIs |

**Authentication** establishes who the subject is; **authorization** decides whether an action is allowed. A valid JWT signature proves the token came from the issuer and was not altered; the signature **does not prove** the token was issued for the right API or that the user can view any arbitrary order.

A single request may also involve multiple identities:

- **End user:** the real human user (`sub = user-123`).
- **OAuth client:** the application authorized to call the API.
- **Actor / workload:** the gateway or service acting on behalf of the user.

If the authorization server supports token exchange, the new token may carry delegation semantics and an actor (`act`) per RFC 8693. Never assume every token always includes `act` or that all providers interpret this claim identically.

## 3. Trust Boundaries from Client to Downstream

```mermaid
flowchart LR
    C[Client] -->|HTTPS + access token| G[API Gateway]
    G -->|Verify inbound token| AS[Authorization Server / JWKS]
    G -->|Right-audience or exchanged token| O[Orders API]
    O -->|Verify token + resource permissions| DB[(Orders data)]
    G -->|Controlled forwarding| P[Payments API]
```

The diagram contains **two independent boundaries**:

- **Client → Gateway:** the gateway verifies inbound token validity, ensures the token targets a resource the gateway represents, and enforces routing, quotas, and global policies.
- **Gateway → Backend:** the backend verifies **who sent the request over the connection** (e.g., workload authentication via mTLS) and **which token/assertion grants access** (e.g., an access token carrying the backend's audience). The backend still enforces resource-level permissions itself.

These two forms of proof serve different purposes. **mTLS authenticates the workload on the transport connection**, whereas **an access token authenticates the authorization request**. mTLS from gateway to backend does not carry end-user permissions; a JWT with a user `sub` does not by itself prove the connection came from the gateway.

Placing backends in private subnets and using a service mesh, firewalls, or NetworkPolicy reduces attack paths. These are essential controls, yet they do not replace token validation and business authorization.

## 4. Models for Building Downstream Trust

| Model | What Does the Gateway Send? | When Is It Appropriate? | Mandatory Conditions |
|---|---|---|---|
| **Controlled token relay** | Original access token from client | Token was issued directly for the backend and backend is a valid audience | Backend verifies signature/introspection, `iss`, `aud`, timestamps, scope; never relay wrong-audience tokens |
| **OAuth 2.0 Token Exchange** | New access token, usually with narrowed scope and audience | Client calls gateway, yet each backend has separate permission boundaries | Authorization server supports RFC 8693 exchange; backend accepts only tokens issued for itself |
| **Gateway-issued internal assertion** | Short-lived assertion signed by an internal issuer | System has an internal trust contract and tight controls | Backend verifies issuer, audience, signature, expiry, replay, and connection; internal issuer is tightly governed |
| **Client credentials / workload token** | Token for the gateway or service itself | Machine-to-machine tasks not representing a user | Never treat gateway permissions as end-user permissions; scope per service |
| **Opaque token + introspection** | Original or exchanged token in opaque form | Need authorization server to verify live token status at use time | Authenticated introspection checking `active`, audience/resource, scope, subject, and relevant policies |

### 4.1. Token Relay: Simple, Yet Prone to Audience Mistakes

Suppose the authorization server issues a token with `aud = orders-api` and `scope = orders.read`. The gateway can forward this token to `orders-api` over a protected connection, provided the gateway is configured to allow it and the backend verifies the token independently.

If the token was issued with `aud = api-gateway`, passing the raw token to `orders-api` **does not make it valid for orders-api**. The backend must reject it. If a token carries multiple audiences, listed resources must still verify scope and delegation context; multi-audience tokens also increase blast radius if leaked.

Token relay also risks spreading bearer tokens across multiple hops, enlarging exposure in logs, tracing, or faulty services. Relay only to resources that truly require it; never forward the full `Authorization` header indiscriminately to all upstreams.

### 4.2. Token Exchange: Delegating for the Intended Target

With OAuth 2.0 Token Exchange (RFC 8693), the gateway sends a valid inbound token to the authorization server and requests a new token for `orders-api` with narrowed permissions. The authorization server decides whether to permit the exchange; the gateway never alters `aud` or `scope` claims on the original token itself.

Example flow:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant A as Authorization Server
    participant O as Orders API
    C->>G: GET /orders/42 + token (aud=api-gateway)
    G->>G: Validate inbound token & route policy
    G->>A: Token exchange: resource=orders-api, scope=orders.read
    A-->>G: New access token (aud=orders-api)
    G->>O: GET /orders/42 + downstream access token
    O->>O: Validate iss, signature, aud, exp, scope, object access
    O-->>G: 200 / 401 / 403
    G-->>C: Corresponding response
```

An illustrative exchange request (URLs and credentials are examples only):

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <gateway-client-credentials>

grant_type=urn:ietf:params:oauth:grant-type:token-exchange&
subject_token=<inbound-access-token>&
subject_token_type=urn:ietf:params:oauth:token-type:access_token&
resource=https://api.example.test/orders&
scope=orders.read
```

Names like `resource`, `audience`, how the gateway authenticates, and supported scopes depend on the authorization server. This is a grant that must **be implemented and enabled on the authorization server**, not something automatically present in every OAuth 2.0 deployment. Token exchange does not permit arbitrary privilege escalation: the downstream token's permissions must be determined by the server from the original permissions, caller identity, and delegation policy.

### 4.3. Internal Assertions: Trusting the Gateway via an Explicit Contract

In some architectures, the gateway mints a short-lived JWT assertion intended strictly for `orders-api`. Illustrative payload:

```json
{
  "iss": "https://internal-issuer.example.test",
  "sub": "user-123",
  "aud": ["orders-api"],
  "scope": "orders.read",
  "iat": 1893455700,
  "exp": 1893455760,
  "jti": "unique-request-or-token-id"
}
```

The backend accepts the assertion only if the issuer is on the trusted list, the signature matches the configured key, `aud` matches the backend, the token is unexpired, and replay policies are met. If binding to the exact gateway is required, add mTLS and/or an appropriate sender-constrained mechanism. The gateway must validate the inbound token and permissions before issuing the assertion; never copy raw client-sent header values into trusted claims.

This pattern adds operational responsibility for protecting signing keys, key rotation, issuance policies, and revocation. When an authorization server already supports token exchange, letting the authorization server govern downstream delegation is usually preferable.

### 4.4. Identity Headers: Reference Data, Not Standalone Proof

Headers such as `X-User-Id`, `X-User-Roles`, `X-Authenticated-User`, `X-Forwarded-For`, or `X-Forwarded-Proto` can be set by clients. If the gateway must pass metadata via headers, it must **strip untrusted inbound values and re-establish them itself**, and backends must consume them only under an authenticated proxy contract with controlled access paths and hops.

In particular, never rely solely on `X-User-Id: admin` to grant permissions. When security-sensitive identity representation is needed downstream, use a verifiable token/assertion with explicit issuer/audience, or an equivalent mechanism inside a controlled trust boundary.

## 5. What Must Backends Verify?

Illustrative JWT access token (values for explanation only):

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": ["orders-api"],
  "scope": "orders.read",
  "iat": 1893455700,
  "nbf": 1893455700,
  "exp": 1893456000,
  "client_id": "web-portal"
}
```

| Element | Verification at `orders-api` | Why It Is Needed |
|---|---|---|
| Signature and algorithm | Verify with allowed key/algorithm bound to trusted issuer | Prevents token tampering, algorithm substitution, and forged keys |
| `iss` | Matches configured authorization server | Prevents accepting tokens from other issuers |
| `aud` | Contains resource identifier of `orders-api` | Prevents token substitution and confused deputy |
| `exp` / `nbf` | Token is within validity window; apply bounded clock skew | Blocks expired or not-yet-valid tokens |
| `iat` | Enforce max token age if required by policy | Limits old tokens in sensitive flows |
| `scope` / authority | Sufficient permission for method and endpoint | Blocks unauthorized operations |
| `sub`, `client_id`, `act` | Distinguish user, client, and actor per token profile | Prevents mistaking gateway permissions for user permissions |
| Object permissions | Is user allowed to access order `42`? | Prevents accessing others' resources (BOLA/IDOR) |
| `typ` / token profile | When using a JWT access token profile (e.g., RFC 9068), check exact token type | Prevents misusing ID tokens or other JWT types |

Never fetch signing keys from an arbitrary URL proposed in the JWT (`jku`, `x5u`) and trust them; obtain keys only via the explicitly identified and trusted issuer/JWKS configuration. Algorithms must also be restricted by configuration rather than inferring "whichever algorithm the token asks for is what we verify with." Check both issuer **and** audience; neither substitutes for the other.

For **opaque access tokens**, the backend can call OAuth 2.0 introspection (RFC 7662) over a protected connection and authentication method. Accept the token only when `active=true` and all returned attributes meet backend requirements: matching resource/audience (when supplied), scope, subject/client, delegation policy, and expiration. If introspection does not provide sufficient proof needed by the backend, adjust the contract with the authorization server; never infer audience solely from `active=true`.

**Error code distinction:** missing/invalid/expired tokens typically return `401 Unauthorized` (with an appropriate Bearer challenge); valid tokens lacking permission return `403 Forbidden`. Per-object permissions must be checked after authentication, not only at the gateway.

## 6. Java Spring Security Example Downstream

Suppose `orders-api` is a Spring Boot Servlet Resource Server. The example below illustrates **permissions enforced by the backend itself**, even when the gateway has already validated inbound tokens. Include Spring Security, OAuth2 Resource Server, and JOSE dependencies appropriate to your Spring Boot version.

```java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtClaimValidator;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersSecurityConfig {
    private static final String ISSUER = "https://auth.example.test";
    private static final String JWKS_URI = ISSUER + "/oauth2/jwks";
    private static final String EXPECTED_AUDIENCE = "orders-api";

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth ->
                oauth.jwt(Customizer.withDefaults())
            );
        return http.build();
    }

    @Bean
    JwtDecoder jwtDecoder() {
        NimbusJwtDecoder decoder =
            NimbusJwtDecoder.withJwkSetUri(JWKS_URI).build();

        OAuth2TokenValidator<Jwt> issuerAndTime =
            JwtValidators.createDefaultWithIssuer(ISSUER);

        OAuth2TokenValidator<Jwt> audience =
            new JwtClaimValidator<List<String>>(
                "aud",
                audiences -> audiences != null &&
                    audiences.contains(EXPECTED_AUDIENCE)
            );

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(issuerAndTime, audience)
        );
        return decoder;
    }
}
```

**Notes when applying:**

- `JWKS_URI` must be the real endpoint of the configured issuer; the address above is illustrative only. In production, use trusted configuration and discovery instead of hardcoding placeholder URLs.
- The example checks issuer, expiry via the default validator, audience, and scope at the API route; real architectures must add token profile, allowed algorithms, sender constraints, resource policies, and exception routes.
- Object permissions (`order.ownerId == currentUserId` or equivalent policy) must be enforced by the business layer. `SCOPE_orders.read` does not allow reading every order.
- If the API uses browser cookies/sessions, evaluate CSRF and corresponding protections; this sample illustrates only the Resource Server portion.
- Gateways using Spring Cloud Gateway or other technologies also need proper routing and token forwarding rules. Never assume `TokenRelay` automatically performs token exchange or rewrites audiences.

A case that must be rejected:

```http
GET /orders/42 HTTP/1.1
Host: orders-api.internal
Authorization: Bearer <jwt-with-aud-api-gateway>
X-User-Id: admin
```

`orders-api` must reject it because the token has the wrong audience; the `X-User-Id` header must also never override the verified principal. If a client bypasses the gateway by calling the backend directly, network controls should block it at the connection level; if the request still reaches the application, access token validation and authorization must still protect the resource.

## 7. Protecting Each Hop Against Theft, Replay, and Confused Deputy

### 7.1. Channel Encryption and Workload Authentication

Use TLS from client to gateway; use TLS and, when needed, **mTLS between gateway and backend** or inside a service mesh. Verify server/client identities using hostnames, certificates, and appropriate trust anchors. Avoid treating the presence of just any certificate as proof the gateway is allowed to call the backend.

If TLS terminates at a load balancer or proxy, specify exactly where certificates are validated and how identity is propagated across subsequent hops. Proxy-added headers are trustworthy only when both the receiving path and that proxy lie inside a configured trust boundary.

### 7.2. Bearer Tokens vs. Sender-Constrained Tokens

A bearer token can be used by whoever holds the token string. Reduce risk via short lifetimes, narrow scopes/audiences, keeping tokens out of logs, secret management, and client-appropriate storage.

Advanced mechanisms include:

- **mTLS-bound access tokens** (RFC 8705): binds the token to the client certificate used; the resource server must verify the binding.
- **DPoP** (RFC 9449): binds the token to a public key and a proof over HTTP method, URI, timestamp, and proof identifier; the resource server must validate the proof and prevent replay.

You cannot simply **relay a raw DPoP proof through the gateway** to a backend request: target URI/method/hop and proof keys may differ. Design how each hop proves possession of the right key and handles sender-bound tokens—typically via token exchange or a dedicated standardized forwarding design.

### 7.3. Preventing Confused Deputy

Confused deputy occurs when a service with broad permissions is tricked into performing actions beyond the caller's privileges. For example, the gateway holds a shared service token with `payments.write`; a client holding only `orders.read` induces the gateway to call `payments-api` using the gateway's privileges.

Mitigations include separating **workload tokens** from **acting-on-behalf-of-user permissions**, defining delegation policies, using least-privilege audience/scope tokens, enforcing permissions directly at Payments API, and refusing to forward to non-allowlisted hosts to prevent routing abuse.

### 7.4. Metadata and Redirect Trustworthiness

The gateway must strip/overwrite client-sent identity headers, restrict forwarded headers, and normalize source address and scheme fields. Never let clients control upstream hosts or exchange/introspection URLs. For webhooks or independently signed requests, avoid altering bodies/headers in ways that break signatures before backend verification.

## 8. Token Lifecycle Across the Gateway

A secure design must account for the entire lifecycle:

1. **Issuance:** the authorization server issues access tokens for approved resources/scopes. If downstream tokens are used, the gateway requests them via token exchange or a policy-governed internal issuance mechanism.
2. **Usage:** the gateway validates inbound tokens; the backend validates downstream tokens, audiences, scopes, and data-level permissions.
3. **Temporary storage:** never store access/refresh tokens in logs, URLs, unprotected tracing headers, or shared caches without principal isolation. When storing tokens at a gateway/BFF, use protected stores and policies.
4. **Expiration/renewal:** access tokens should carry TTLs suited to risk. Refresh tokens belong to authorized clients/authorization servers; business backends normally should never see refresh tokens.
5. **Revocation:** with opaque tokens, introspection can reflect live status; with locally verified JWTs, immediate revocation does not occur automatically simply because the issuer invalidated a session.
6. **Key rotation:** backends update trusted keys via JWKS/trusted configuration, handling `kid` and key rollover; never disable signature validation upon encountering a new key.

**JWTs and revocation:** signed JWTs usually remain valid until `exp` under local validation logic unless supplemented by blocklists, status checks, or sender/session designs. OAuth 2.0 Token Revocation (RFC 7009) addresses revocation requests to the authorization server; resource servers need matching mechanisms if rapid revocation enforcement is required.

**Introspection cache:** reduces calls to the authorization server but introduces revocation detection lag. Cache TTLs must be bounded by `exp` and security requirements; never keep `active=true` responses indefinitely. Network failures or token verification timeouts must follow a **fail-closed** policy for protected access, paired with timeouts/circuit breakers for resilience.

**Exchange-token cache:** if caching downstream tokens, cache keys must distinguish at minimum subject, client/actor, audience/resource, scope, and any delegation factor affecting permissions. Never reuse user A's token for user B or across services with different audiences.

## 9. Reference Design for Orders and Payments

Suppose a client uses an access token for `api-gateway`. The gateway exposes `/orders/**` to `orders-api` and `/payments/**` to `payments-api`.

| Hop | Access Token / Proof | Required Decisions |
|---|---|---|
| Client → Gateway | Inbound token, `aud=api-gateway` | Gateway verifies issuer, audience, signature or introspection, expiry, and route permission |
| Gateway → Authorization Server | Token exchange request + gateway authentication | Authorization server evaluates delegation and issues token with target resource/scope |
| Gateway → Orders | New token, `aud=orders-api`, `scope=orders.read` | Orders verifies completely and checks whether user has access to order ID |
| Gateway → Payments | New token, `aud=payments-api`, `scope=payments.read` | Payments verifies independently; rejects tokens issued for Orders |
| Gateway ↔ services | Configured TLS/mTLS connection | Authenticates workloads, restricts routes and networks; does not replace end-user authorization |

Avoid creating a "super token" with `aud=[orders-api,payments-api,...]` and overly broad permissions merely to simplify routing. If per-resource token issuance is infeasible, explicitly document audience boundaries, the threat model, and compensating isolation controls.

For **service-to-service flows with no end user**, the gateway can use client credentials, but the backend must enforce policies specific to that client. Never fabricate `sub=user-123` without valid delegation proof for that user.

## 10. Testing Trust Assumptions

| Test Scenario | Expected Outcome |
|---|---|
| JWT with invalid signature, disallowed `alg`/issuer | Authentication rejected (`401`) |
| Valid signature but `aud=api-gateway` sent to `orders-api` | `orders-api` rejects (`401`) |
| Expired token or `nbf` in the future beyond clock skew | `401` |
| Valid audience but missing `orders.write` on POST | `403` |
| Has `orders.read` yet accesses someone else's order | `403` or `404` per resource hiding policy |
| Client injects `X-User-Id: admin` | Does not alter verified principal or permissions |
| Backend called directly, bypassing gateway | Blocked by network controls and/or backend authn/authz |
| Bearer token for Orders sent to Payments | Payments rejects due to audience/resource mismatch |
| Opaque token revoked; introspection returns `active=false` | Rejected; if cached, respects designed revocation lag bound |
| Gateway uses privileged service token to act for unprivileged user | Rejected per delegation/authorization policy |
| DPoP proof replayed or mismatches method/URI/key | Proof rejected; token binding enforced if active |
| JWKS key rotation or temporary authorization server outage | Handled per key rollover, timeout, and fail-closed policy; security checks not skipped |

Tests must cover both **public paths** and internal backend paths in authorized test environments. For every route, you should know who issues the token, who validates the token, who checks resource permissions, and what evidence is logged/audited.

## 11. Common Mistakes and Fixes

**"The gateway already authenticated, so the backend skips security filters."** This creates a single point of failure and turns internal routes or misconfigured proxies into bypass paths. Require backends to verify tokens/assertions meant for them and business permissions.

**"JWT signature verification succeeded, so the token is valid for all APIs."** Signature is only one piece. Every API must check issuer, audience, lifetime, profile, and matching permissions.

**"Forwarding `X-User-Roles: ADMIN` from the gateway is enough."** Plain headers are easily spoofed and blur trust boundaries. Use only metadata controlled by authenticated proxies, or better yet, verifiable assertions/tokens.

**"The gateway has write access to Payments, so users through the gateway do too."** Machine-to-machine rights do not equal delegated rights. Enforce user delegation, least-privilege scopes, and verification at Payments.

**"Using ID tokens/refresh tokens in Authorization to backends."** ID tokens belong to OIDC clients; refresh tokens belong to token endpoints. Backends should receive right-audience access tokens or assertions per explicit contract.

**"mTLS alone prevents access token replay."** mTLS authenticates the peer, yet a bearer token can still be misused elsewhere unless bound. When sender protection is needed, implement and verify token binding mechanisms.

**"Caching introspection indefinitely saves resources."** Stale `active` decisions contradict revocation state. TTLs and failure modes must align with security requirements.

## 12. Pre-Production Checklist

- [ ] Map out client → gateway and gateway → backend boundaries explicitly; restrict direct backend calls.
- [ ] Specify valid issuer, audience, scope, and token type for **every** backend; keep access tokens separate from ID/refresh tokens.
- [ ] Choose relay, exchange, internal assertion, or opaque/introspection based on requirements; govern gateway token forwarding.
- [ ] Backends verify signature or introspection, expiration, issuer, audience, token profile, scope, and resource permissions.
- [ ] Enforce TLS/mTLS along trust boundaries; never trust client-supplied identity headers.
- [ ] Exclude tokens from logs, metrics, and traces; explicitly manage token caching, revocation, key rotation, and timeouts.
- [ ] Test token substitution, replay, gateway bypass, broken object-level authorization, and authorization server failures.
- [ ] Record minimal audit fields: request ID, route, actor, subject (when permitted), authorization decision, and denial reason; never log tokens or secrets.

### Self-Check Questions

1. Why is `aud=api-gateway` insufficient for `orders-api` to accept a token, even if the signature is valid?
2. When is token relay appropriate, and when is token exchange advantageous?
3. What does mTLS between the gateway and backend prove? Does it replace checking `scope` and order-level permissions?
4. With an opaque token, is `active=true` enough to allow access to any resource?
5. If the gateway loses connectivity to the authorization server, why is "skipping authentication to preserve uptime" wrong?

### Reference Standards

- **RFC 6749:** OAuth 2.0 Authorization Framework; **RFC 9700:** OAuth 2.0 Security Best Current Practice.
- **RFC 7519:** JSON Web Token (JWT); **RFC 9068:** JWT Profile for OAuth 2.0 Access Tokens.
- **RFC 8693:** OAuth 2.0 Token Exchange; **RFC 8707:** Resource Indicators for OAuth 2.0.
- **RFC 7662:** OAuth 2.0 Token Introspection; **RFC 7009:** OAuth 2.0 Token Revocation.
- **RFC 8705:** OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens.
- **RFC 9449:** OAuth 2.0 Demonstrating Proof of Possession (DPoP).
- **OpenID Connect Core 1.0:** Meaning of ID tokens and audiences intended for OIDC clients.

Downstream trust remains resilient only when **each party knows exactly which issuer it trusts, which resource a token was issued for, and which permissions it must decide itself**. The gateway centralizes perimeter control; downstream remains ultimately accountable for the resources it owns.
