# Token Exchange at the API Gateway

## 1. The Problem: Should One Access Token Traverse Every Service?

Applications typically route clients through an **API Gateway** rather than calling individual microservices directly. A client may send an **access token** issued by the Authorization Server to access public APIs. However, a token intended for the Gateway is not necessarily appropriate for `orders-service`, `payment-service`, or `inventory-service`: each service may require a distinct **audience**, **scope**, lifetime, and trust policy.

**Token exchange at the Gateway** is a flow in which the Gateway uses an inbound token as proof in a request to an Authorization Server or Security Token Service (STS) to obtain a new token governed by policy for the target service. The OAuth 2.0 Token Exchange specification is defined in **RFC 8693**.

For example:

- Alice logs in and receives `T_in`, an access token with `aud=public-api`, `scope=orders:read`.
- Alice calls `GET /api/orders/42` via the Gateway with `Authorization: Bearer T_in`.
- The Gateway determines the request targets `orders-service` and is permitted to act on Alice's behalf.
- The Gateway authenticates to the STS and requests exchanging `T_in` for `T_out` with `aud=orders-api`, `scope=orders:read`, and an appropriate lifetime.
- The Gateway sends **`T_out`** to `orders-service`. The service verifies `T_out` and Alice's permission for order `42`.

The benefit of this approach is **limiting token usage scope**: if `T_out` is leaked at the orders service, it will not automatically be accepted at the payment service merely because both belong to the same system. This requires each resource server to actually verify `aud`, issuer, expiration, and permissions.

> **Key point:** Token exchange is a policy-governed transaction that issues a new token. It is not merely decoding a JWT, modifying the `aud` claim, renaming headers, forwarding `Authorization`, or replacing the token string arbitrarily.

## 2. Component Roles and Trust Boundaries

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as API Gateway
    participant AS as Authorization Server / STS
    participant O as Orders Service
    C->>G: GET /api/orders/42, Bearer T_in
    G->>G: Verify token and route policy
    G->>AS: OAuth token exchange (T_in, aud=orders-api)
    AS->>AS: Authenticate Gateway, evaluate token and policy
    AS-->>G: T_out (aud=orders-api, narrowed scope)
    G->>O: GET /orders/42, Bearer T_out
    O->>O: Validate T_out, check owner/tenant
    O-->>G: Result
    G-->>C: Result
```

| Component | Responsibility |
|---|---|
| **Client** | Sends valid access tokens to public APIs; must never self-select internal privileges |
| **API Gateway** | Inspects ingress traffic, determines target route, requests token exchange as an authorized OAuth client, forwards only necessary tokens |
| **Authorization Server / STS** | Authenticates the requester, validates the source token, evaluates subject and permissions, issues or rejects the target token |
| **Resource Server (upstream)** | Validates the target token, checking `aud`, `iss`, lifetime, scope, and permissions on specific resources |
| **Policy System** | Decides which subjects the Gateway may represent, toward which resources/audiences, and at what maximum privilege level |

**The Gateway cannot unilaterally assert its own eligibility to exchange tokens.** The STS must authenticate the Gateway as an OAuth client and verify whether `T_in` may be exchanged for the requested audience/scope. Nor may clients send `X-Target-Audience: payment-admin` to force the Gateway to request a token for another service.

The Gateway must resolve routes from trusted configuration, sanitize self-asserted client identity headers, and block direct calls to internal services bypassing the Gateway. Conversely, `orders-service` must protect itself: receiving a token from the Gateway does not make it valid if its signature, audience, or permissions are wrong.

## 3. How Does Token Exchange Differ from Similar Mechanisms?

| Mechanism | What Actually Happens | When Appropriate |
|---|---|---|
| **Token relay** | Forwards the existing token downstream | Inbound token already carries the right audience/scope; downstream verifies independently |
| **Token exchange** | STS validates and issues a new token for an allowed target | Each downstream needs its own audience/scope or delegation model |
| **Introspection** | Queries the Authorization Server for a token's status/attributes | Validating opaque tokens or policies needing live status data |
| **JWT validation** | Verifies signature, issuer, audience, expiration, and claims of a JWT | Resource Server needs to authenticate a JWT access token |
| **Refresh token grant** | Client uses a refresh token to receive a new access token per granted rights | Renewing sessions/tokens per Authorization Server policy |
| **Authorization code flow** | Client exchanges an authorization code for tokens after consent/auth | Initial login/delegation in OAuth 2.0/OIDC |

A framework's `TokenRelay` or `RemoveRequestHeader=Authorization` **does not perform RFC 8693 automatically**. Token exchange requires calling the token endpoint, authenticating the OAuth client, policy evaluation, handling the issued token response, and propagating the new token downstream.

**Never use an ID token as an API access token.** ID tokens prove user authentication for the designated OIDC relying party. **Never send refresh tokens to business APIs** or treat refresh tokens as exchangeable `subject_token` values unless the STS explicitly defines such a policy. Opaque access tokens can still be exchanged if the STS supports recognizing and validating them.

## 4. The OAuth 2.0 Token Exchange Standard (RFC 8693)

The Gateway calls the token endpoint via an **HTTP POST** request with an `application/x-www-form-urlencoded` body. The `grant_type` for token exchange is the URN:

```text
urn:ietf:params:oauth:grant-type:token-exchange
```

Core parameters:

| Parameter | Role |
|---|---|
| `grant_type` | Required; equals `urn:ietf:params:oauth:grant-type:token-exchange` |
| `subject_token` | Required; token describing the subject on whose behalf the Gateway is requesting |
| `subject_token_type` | Required; URN indicating the subject token type, e.g., access token |
| `requested_token_type` | Optional per spec; requests the output token type, recommended to specify explicitly in implementations |
| `audience` | Logical identifier of the service/recipient the token will serve |
| `resource` | Target resource URI; may be used instead of or alongside `audience` when defined by the STS |
| `scope` | Permissions requested for the output token |
| `actor_token` | Optional; token describing the acting party in a delegation scenario |
| `actor_token_type` | Required when `actor_token` is present; identifies the actor token type |

The Gateway can request `audience`, `resource`, or both, yet **the Authorization Server decides** whether to issue the matching token. These parameters are requests subject to approval, not commands the Gateway forces the STS to obey.

Illustrative `curl` example against an STS supporting RFC 8693 (URLs, tokens, and client auth method are hypothetical):

```bash
curl --request POST "https://auth.example.com/oauth2/token" \
  --user "gateway-client:<gateway-client-secret>" \
  --header "Content-Type: application/x-www-form-urlencoded" \
  --data-urlencode "grant_type=urn:ietf:params:oauth:grant-type:token-exchange" \
  --data-urlencode "subject_token=<incoming-access-token>" \
  --data-urlencode "subject_token_type=urn:ietf:params:oauth:token-type:access_token" \
  --data-urlencode "requested_token_type=urn:ietf:params:oauth:token-type:access_token" \
  --data-urlencode "audience=orders-api" \
  --data-urlencode "scope=orders:read"
```

This is a syntax illustration; in production, never place client secrets or real tokens in command history, logs, shared environment variables, or Git-committed config files. Depending on the STS, the Gateway may authenticate via `private_key_jwt`, mutual TLS, or another supported method instead of HTTP Basic.

A successful response looks like:

```json
{
  "access_token": "<new-access-token-for-orders>",
  "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "orders:read"
}
```

In RFC 8693, `access_token`, `issued_token_type`, and `token_type` are required fields in a successful response; `expires_in` is recommended. The response field name `access_token` is a protocol field name, whereas `issued_token_type` indicates the actual token type issued.

The Gateway must not check only HTTP status `200`; it must verify the expected format, token type, lifetime, scope, and required constraints per the STS contract. Unexpected responses or unsuitable tokens must be rejected rather than passed straight downstream.

### 4.1. Resource and Audience

Two ways to indicate the target:

- `audience=orders-api`: requests a token that Orders API will accept as a valid audience.
- `resource=https://orders.internal.example.com/`: requests a token bound to a URI-identified resource, if the STS supports resource indicators.

Configure an **allowlist of route → target audience/resource → maximum scope** in both the Gateway and STS. Never take audience arbitrarily from client query parameters or headers, and never mint a token containing every internal audience when a request calls only a single service.

### 4.2. Input and Output Token Types

```text
subject_token_type   = urn:ietf:params:oauth:token-type:access_token
requested_token_type = urn:ietf:params:oauth:token-type:access_token
```

These two lines specify token types at the protocol level. An **access token** may be JWT or opaque; the URN `access_token` does not guarantee the token string is JWT-formatted. The STS and Resource Server must agree on issuance, signature verification or introspection, and token revocation.

Other URNs appear in the ecosystem (such as `urn:ietf:params:oauth:token-type:jwt`), but use them only when explicitly supported by both the STS and upstream. Never trade an ID token for API access under uncontrolled default rules.

## 5. Impersonation vs. Delegation: Who Is Acting?

Token exchange enables issuing new tokens with varied authorization semantics. Two concepts must be distinguished:

**Impersonation (acting under the subject's identity):** the resulting token describes Alice as the accessing subject, and upstream enforces permissions as Alice under allowed policies. The token might not show the Gateway as the acting agent if the system omits actor information.

**Delegation (authorized acting with an actor):** the resulting token can describe Alice as the subject and the Gateway as the **actor** acting on Alice's behalf. In JWTs under RFC 8693, the `act` claim can represent the actor; issuance and interpretation of `act` are governed by the STS and services. `actor_token` can supply proof of the actor when required by STS policy.

**Illustrative** JWT target token supporting delegation:

```json
{
  "iss": "https://auth.example.com/",
  "sub": "alice",
  "aud": "orders-api",
  "scope": "orders:read",
  "act": {
    "sub": "gateway-client"
  },
  "iat": 1730000000,
  "exp": 1730000300
}
```

The timestamps above illustrate claims only; this is not a currently valid token. A JWT with `act` is useful only when the service understands policies regarding subject, actor, and delegation chains. Never manually inject `act` into a client-supplied JWT: the Gateway must receive the target token from a trusted STS, and upstream must verify that token.

**Do not confuse `sub`, `client_id`, `azp`, and `act`:**

- `sub` generally identifies the principal/subject the token is about.
- `client_id` or `azp` (if present) reflect distinct client attributes depending on the profile.
- `act` represents the acting party in delegation semantics.
- Scope and audience govern token usability in a specific context; claim names alone do not grant privileges.

**Token exchange does not guarantee delegation vs. impersonation automatically.** The STS must explicitly define the model and issue matching tokens; services must interpret them accurately. If business auditing needs "Alice requested, Gateway executed," ensure trusted actor attribution and track token-exchange events instead of storing `sub` alone.

## 6. Designing Verification and Authorization in a Token Exchange Flow

### 6.1. Gateway Validates the Inbound Token

Before exchanging, the Gateway must enforce security policies for the API it fronts:

1. Accept `Authorization: Bearer T_in` over TLS; reject missing/malformed tokens.
2. If JWT, verify signature with trusted keys, allowed algorithms, `iss`, `aud`, `exp`, `nbf` (when present), and relevant claims; never trust a payload just because it decodes.
3. If opaque token, call introspection or an Authorization Server-supported validation mechanism; enforce active/expiry status per policy.
4. Check that the client/token is permitted on the selected route; enforce access checks determinable at the Gateway.
5. Derive **target audience and scope from route policy**, never directly from client input.

Pre-verification at the Gateway rejects bad requests early, yet **does not replace** STS evaluation. The STS must verify the source token and the OAuth client's exchange eligibility to stop a misconfigured Gateway from requesting overly privileged tokens.

### 6.2. STS Evaluates Policy

The STS should check simultaneously:

| Security Question | Example to Block |
|---|---|
| Has the Gateway authenticated as a valid OAuth client? | An unregistered client attempting token exchange |
| Is the subject token valid and from a trusted issuer? | Forged JWT, revoked opaque token, expired token |
| Is the Gateway authorized to exchange tokens for this subject? | A routine service using Alice's token to call an admin service |
| Is the target audience/resource on the allowlist? | Orders route requesting a token for Payment Admin |
| Are requested scopes within permitted bounds? | Inbound token has read-only rights; outbound asks for delete rights |
| Is the actor valid under the delegation model? | Gateway claiming to act as another privileged service |
| Are tenant, client, purpose, and session constraints met? | A tenant A token exchanged for permissions in tenant B |
| What lifetime and sender constraints does the target token need? | Overly long-lived token or overly broad Bearer token |

Never equate "token exchange" with **privilege escalation**. The STS issues permissions strictly per configured policy; the output token's privileges are usually narrowed to the target resource/scope. Some systems define cross-domain permission translation rules, yet those rules must be explicit, auditable, and never driven by arbitrary client inputs.

### 6.3. Upstream Remains a Resource Server

At `orders-service`, receiving a request from a private network or the Gateway **is not enough** to accept a token. The service must:

- Verify the JWT using valid issuer/key/algorithm, or introspect if the token is opaque.
- Accept only tokens with `aud` matching `orders-api`, sufficient scopes for the endpoint, and unexpired validity.
- Distinguish caller (Gateway) and subject (Alice) per claims/delegation contract.
- Check permissions on the **specific order**: does Alice actually own order 42, within the right tenant?
- Never trust client-spoofable headers like `X-User-Id`, `X-Role`, or `X-Tenant-Id` unless protected at a verified trust boundary.

The Gateway can perform route-level authorization, while business rules such as ownership and order status normally belong to the service.

## 7. What Happens to the Original Token?

Suppose:

```text
T_in : aud=public-api, sub=alice, scope=orders:read, exp=t1
T_out: aud=orders-api, sub=alice, scope=orders:read, exp=t2
```

**`T_out` is a new token** issued by the STS. It may differ in format, scope, actor claims, and expiration. **`T_in` is not automatically revoked when token exchange succeeds.** Their lifecycles and states can be independent unless the Authorization Server implements explicit linking or revocation policies.

Important implications:

- `expires_in=300` in the response describes the new token's lifetime (per STS response); it does not mean the Gateway may extend Alice's inbound token or session by five minutes.
- Output tokens should have lifetimes short enough for the downstream call; long-running jobs require a dedicated mechanism.
- With self-contained JWTs, upstream can verify offline yet cannot immediately detect a recently revoked token without a revocation/status mechanism.
- With opaque tokens, upstream typically relies on introspection; caching introspection results must balance revocation lag.
- RFC 8693 does not automatically grant the Gateway a new refresh token. Do not send refresh tokens upstream or issue refresh tokens on every token exchange.
- Leaked tokens still face **replay** risk while valid if they are bearer tokens. Token exchange narrows blast radius, not theft risk.

If sender constraints are required, systems can use **mTLS-bound access tokens** or **DPoP** per supported profiles. You must maintain consistency regarding which key/certificate proves token usage rights at each hop. You cannot simply forward a DPoP token bound to the client's key to the Gateway/service and expect the recipient to prove possession of that key.

## 8. Gateway Implementation: Filter Placement and Implementation Contract

For maintainability, separate two responsibilities:

1. **Ingress authentication/authorization:** verify the client token, match route, and strip privileged headers.
2. **Pre-upstream token exchange:** call the STS under the Gateway's identity, receive `T_out`, replace `Authorization` for that route, and only then forward the request.

In Spring Cloud Gateway (WebFlux), envision the flow with **pseudocode**—not a complete copy-paste runnable class:

```java
// Pseudocode: all components must use async/non-blocking APIs.
Mono<Void> filter(ServerWebExchange exchange, GatewayFilterChain chain) {
    AuthenticatedPrincipal principal = authenticatedPrincipal(exchange);
    RoutePolicy policy = trustedRoutePolicy(exchange);

    requireScope(principal, policy.inboundScope());
    requireAllowedTarget(policy.targetAudience());

    return tokenExchangeClient.exchange(
            principal.originalAccessToken(),  // T_in: only from verified source
            policy.targetAudience(),           // defined by route config
            policy.outboundScope())
        .flatMap(outbound -> {
            requireExpectedTokenType(outbound);
            requireAllowedScope(outbound, policy);
            requireValidLifetime(outbound);

            ServerWebExchange downstream = exchange.mutate()
                .request(request -> request.headers(headers -> {
                    headers.remove("Authorization");
                    headers.remove("X-Verified-User"); // client may forge this
                    headers.setBearerAuth(outbound.accessToken()); // T_out
                }))
                .build();

            return chain.filter(downstream);
        });
}
```

The real implementation work sits inside `tokenExchangeClient.exchange(...)`: it must call the token endpoint over HTTPS, authenticate the client per STS requirements, properly form-encode the body, parse the OAuth response, and classify errors. `authenticatedPrincipal` must read the already-verified identity/token; never extract an unverified Bearer value and pass it straight to the STS.

**Notes when using Spring Cloud Gateway:**

- Route filters execute in order alongside other global filters. Verify the exact ordering **authenticate → exchange → swap headers → route** on your target version.
- `TokenRelay` forwards an authorized client's access token; it does not invoke RFC 8693 by default.
- WebFlux-based gateways require non-blocking network I/O; never call `.block()` on request-handling threads.
- Avoid attaching both `T_in` and `T_out` across multiple `Authorization` headers. HTTP field names are case-insensitive; handle duplicate headers explicitly.
- For routes without exchange, explicitly define behavior: valid relay, service credentials, or unauthenticated.
- Never fall back automatically from `T_out` to `T_in` when the STS fails: doing so could accidentally send a wrong-audience token upstream.

Illustrative policy example for two routes:

```yaml
# Illustrates the logical configuration contract, not default
# Spring Cloud Gateway configuration syntax.
tokenExchange:
  routes:
    orders-read:
      path: "/api/orders/**"
      method: "GET"
      inboundAudience: "public-api"
      inboundScopes: ["orders:read"]
      targetAudience: "orders-api"
      outboundScopes: ["orders:read"]
      enabled: true
    payment-read:
      path: "/api/payments/**"
      method: "GET"
      inboundAudience: "public-api"
      inboundScopes: ["payments:read"]
      targetAudience: "payments-api"
      outboundScopes: ["payments:read"]
      enabled: true
```

In real systems, implement an adapter/filter enforcing this policy and ensure values cannot be altered by clients. Declaring YAML alone does not create an OAuth Token Exchange filter.

## 9. Securing Tokens Inside the Gateway

Token exchange introduces additional places where access tokens are stored and transmitted, requiring careful secret handling:

| Risk | Mitigation |
|---|---|
| Theft of `T_in` or `T_out` from logs | Mask/strip tokens, Authorization, Cookies from tracing, access logs, exceptions, and APM |
| Gateway exchanging tokens to reach unrelated services | Allowlist target audience/resource and scopes; enforce policies at STS |
| Client spoofing roles via headers | Strip self-asserted headers before stamping trusted identity |
| Replay of unexpired tokens | HTTPS/mTLS, short lifetimes, narrow aud/scopes, sender constraints where appropriate |
| Gateway client credentials leaked | Secret manager, rotation, `private_key_jwt` or mTLS as appropriate; never store in source |
| SSRF targeting token endpoint | Pin STS URL from trusted configuration; never accept arbitrary endpoints from requests |
| Gateway acting as a "confused deputy" | Explicitly bind authority across subject, actor, target, and business request |
| STS failure causing Gateway to skip checks | Fail closed; never forward the original token as a shortcut |
| Upstream trusting wrong-audience headers/tokens | Resource server independently verifies issuer/audience/scope and object permissions |

**Confused deputy** occurs when the Gateway holds privileges to call an internal resource and is exploited by a client to act beyond the client's authority. For example, a client holding an order-read token tricks the Gateway into exchanging for `admin-api` with `scope=users:delete`. Both Gateway and STS must block such scope expansion.

Furthermore, a JWT with a valid signature **does not mean** it is valid for any service. Check token type, `iss`, `aud`, `exp`, `nbf`, scopes, and claims per resource server. In multi-issuer systems, maintain a trusted mapping among issuers, keys, audiences, and policies; avoid confusing tokens issued for other environments or clients.

## 10. Caching Exchanged Tokens Without Widening Permissions

A high-traffic Gateway may want to cache `T_out` to cut latency and STS load. This is a **conditional optimization**; without an explicit revocation/identity design, start without caching and measure performance first.

If caching is needed, differentiate at least every factor affecting permissions:

- Identity or an **irreversible** fingerprint of the subject token; never use raw tokens as keys visible in logs/metrics.
- Authenticated OAuth client/actor and source token's issuer/tenant.
- Target audience/resource, requested scopes, and route policy/version.
- Additional delegation context if relied upon by the STS, plus source token expiry and status.

Never reuse Alice's `T_out` for Bob merely because they share the same `audience` and `scope`. Never reuse tenant A's token in tenant B. Never cache past `T_out`'s expiration, and do not assume caching until `exp` is safe if near-real-time revocation is needed.

Example:

```text
WRONG: cacheKey = "orders-api:orders:read"

RIGHT DIRECTION:
cacheKey = HMAC(serverKey, subjectTokenFingerprint
                + issuer + actorClientId + tenant
                + audience + resource + requestedScope + policyVersion)
```

This illustrates context-partitioned key construction; it is not a complete cache design. Even a granular key does not automatically solve token revocation, token rotation, permission changes, or concurrent request races. You need bounded TTLs, single-flight coalescing for duplicate requests, timeouts, and policy-driven cache invalidation.

## 11. Token Endpoint Errors and How the Gateway Handles Them

Under RFC 8693, when the STS cannot fulfill the requested resource/audience, it may return **`invalid_target`**. Other OAuth errors, depending on cause, include `invalid_request`, `invalid_grant`, `invalid_client`, or `server_error`.

Example error response:

```json
{
  "error": "invalid_target",
  "error_description": "Requested target is not allowed"
}
```

**Never pass raw internal error bodies** back to clients if they expose service names, sensitive policies, or STS internals. The Gateway should record sanitized error codes alongside trace IDs; logs must exclude subject tokens, issued tokens, and secrets.

| Scenario | Recommended Gateway Behavior |
|---|---|
| Missing or invalid/expired inbound token | Reject authentication, typically returning 401 per API contract |
| Valid token, user lacks route permission | Reject authorization, typically returning 403 |
| `invalid_target` because route asked for forbidden audience | Reject per policy, alert on misconfiguration or invalid request; never broaden target |
| STS returns `invalid_client` to Gateway | Treat as config/infrastructure failure; do not pointlessly force client re-login |
| Timeout/5xx from STS | Fail closed; return appropriate Gateway 502/503 per contract |
| STS response missing `access_token` or wrong token type | Refuse forwarding, raise system alert; never substitute `T_in` |
| Resource Server returns 403 on object permissions | Preserve the denial; never request a broader-scope token to "retry" |

Exact HTTP error codes are an **API design choice** with no single universal mapping. Configure finite timeouts, backpressure, bounded retries, and circuit breakers; uncontrolled retries can overload the STS. Never blindly retry authorization or invalid-token errors.

## 12. Real-World Scenarios: Orders, Payments, and Service Chains

### 12.1. Calling One Service Directly Through the Gateway

Alice has permission to read her own order:

```http
GET /api/orders/42 HTTP/1.1
Host: api.example.com
Authorization: Bearer <T_in_for_public_api>
```

The Gateway performs token exchange targeting `orders-api`, then calls:

```http
GET /orders/42 HTTP/1.1
Host: orders.internal.example.com
Authorization: Bearer <T_out_for_orders_api>
```

`orders-service` validates `aud=orders-api`, `scope=orders:read`, issuer, and expiry, then verifies ownership of order 42. If Alice does not own the order, the service denies access despite the valid token.

### 12.2. Orders Service Needs to Call Payment Service

Suppose order processing requires calling `payment-service`. **Do not blindly forward `T_out`** to `payment-service`: that token carries `aud=orders-api`, not `payments-api`.

Two common patterns depending on business logic:

1. **Service credentials:** Orders calls Payment with a token identifying Orders itself, using least-privilege scope; suitable for system operations not needing Alice's delegated authority.
2. **On-behalf-of / chained token exchange:** Orders, if authorized by the STS, uses the appropriate token/proof chain to obtain a new token with `aud=payments-api`; the STS checks subject, actor, and forwarding policy.

When multi-hop auditing is needed, explicitly design actor chains/traces and how each service validates tokens meant for itself. Never mint a bearer token with `aud=[orders-api, payments-api, admin-api]` simply for multi-service convenience unless the architecture and policy genuinely justify it.

### 12.3. When Is Exchange Unnecessary?

If the Gateway merely routes traffic, the inbound token **already carries the right audience for downstream**, scopes are valid, no trust-domain transition is needed, and downstream independently verifies everything, **token relay** can be simpler and more efficient. Token exchange adds STS overhead, latency, caching, and operational complexity; require clear benefits in audience isolation, downscoping, or delegation.

## 13. End-to-End Testing

Focus on the **token actually received upstream**, alongside STS and Resource Server authorization decisions. Checking only a Gateway 200 status or decoding a single JWT is insufficient.

| Test Case | Expected Outcome |
|---|---|
| Valid Alice token, matching `orders:read` route | STS issues `T_out` with `aud=orders-api`; Orders accepts if Alice owns the order |
| Inbound token expired, bad signature, wrong issuer, or wrong audience | Rejected; upstream is never called as a valid user |
| Client requests `aud=admin-api` via header/query | Gateway ignores untrusted input; STS never issues tokens outside allowlist |
| Gateway requests `scope=orders:write` when policy permits only `orders:read` | STS rejects or grants only policy-allowed subset; Gateway never gains escalated permissions |
| Same subject, different tenant | Cannot exchange into permissions for another tenant |
| Token with `aud=orders-api` sent to Payment | Payment rejects due to audience mismatch |
| `T_out` expired/revoked per policy | Downstream rejects; cache does not continue serving bad token |
| STS timeout or response missing fields | Gateway fails closed; never relays `T_in` |
| Client-injected `X-User-Roles: ADMIN` header | Does not alter verified principal/privileges |
| JWT with forged `act` or substituted subject | STS and resource server reject per policy |
| Two users with same target/scope send parallel requests | No cross-user cache collision or token mix-up |
| Direct call to Orders internal address | Cannot bypass Gateway or resource server authentication |
| Real tokens appearing in logs/traces | System masks/strips sensitive values |

In testing, use test tokens in controlled environments. Log **non-sensitive** fields such as request ID, route ID, target audience, policy decision, latency, and error category; never log `subject_token`, `actor_token`, `access_token`, Authorization headers, or client credentials.

Useful observability metrics include token exchange success/failure rates, STS latency, timeouts, `invalid_target` errors, cache hit/miss counts, and downstream `401/403` errors per route. Monitor anomalies in these metrics to spot misconfigurations or abuse.

## 14. Production Design Checklist

1. **Define token contracts:** issuer, JWT/opaque type, inbound and outbound audiences/scopes; distinguish access/ID/refresh tokens.
2. **Establish two-tier policies:** Gateway maps route → target/scope; STS validates client, subject, actor, resource, tenant, and maximum privileges.
3. **Authenticate at the right places:** Gateway validates ingress and STS validates exchange; every resource server validates `T_out` and enforces business authorization.
4. **Manage secrets:** configure trusted token endpoints, authenticate the Gateway properly, protect keys/secrets, and keep tokens out of logs.
5. **Protect every hop:** HTTPS, mTLS when needed, block bypasses; if using sender-constrained tokens, verify key proofs at the right hops.
6. **Prevent wrong-token forwarding:** swap `Authorization` per route and filter ordering; never fall back to the original token when exchange fails.
7. **Design token lifecycle:** short lifetimes, proper revocation, session, and cache policies; token exchange does not automatically revoke the source token.
8. **Test failures and permissions:** audience mismatch, scope escalation, impersonation/delegation, tenant crossing, STS timeouts, and downstream denials.
9. **Monitor operations:** latency, rate limits, bounded retries, safe trace IDs, and alerts on abnormal authentication errors.

**Core principle:** the API Gateway may exchange tokens only within limits permitted by the STS; issued tokens must have **the right purpose, right intended recipient, least-privilege scope, and controllable lifecycle**. Receiving a token from the Gateway does not replace authentication and authorization at the target service.

### Reference Standards

- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): grant type, actor/subject, audience/resource, response, and `invalid_target` errors.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth clients, token endpoints, and authorization concepts.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): transporting and protecting bearer access tokens.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource parameter and bounding tokens to resources.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): JWT validation and preventing token confusion.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth security best practices.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens using DPoP.
