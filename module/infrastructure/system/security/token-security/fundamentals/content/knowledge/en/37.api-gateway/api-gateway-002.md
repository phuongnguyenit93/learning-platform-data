# Token Relay

**Token relay** is a mechanism in which an intermediary component—typically an **API Gateway** or a **Backend for Frontend (BFF)**—receives or retrieves an **access token** issued for a session/user and **forwards that access token** to a downstream API when calling on the user's behalf. The goal is to preserve authorization context across application layers without requiring the client to call each microservice directly.

In the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, the **Token relay** lesson belongs to the **API gateway** chapter. The topic ties directly to trust models and the token lifecycle: an access token can be a JWT or opaque; relaying must respect issuer, audience, scope, expiration, revocation, and replay constraints. Understanding Token Relay also helps distinguish access tokens from refresh tokens, OIDC ID tokens, and OAuth 2.0 mechanisms such as token exchange.

After this lesson, you will be able to:

- Describe how a token travels from a client or gateway session to a downstream API.
- Distinguish between **relaying the original access token**, **having the gateway issue an identity context**, and **token exchange**.
- Choose how to implement with an **inbound Bearer token** or an **OAuth2 client with a login session**, particularly in Spring Cloud Gateway.
- Identify the security conditions required so token relay does not become a path for wrong-audience token usage, privilege escalation, or token leakage.
- Diagnose errors involving expired tokens, missing authorized clients, stripped headers, wrong scopes, wrong audiences, and resource-level authorization failures.

## 1. What Does Token Relay Actually Do?

Suppose a browser wants to view an order via `api.example.com`, while data is managed by `orders-api`. The API Gateway routes `GET /orders/123` to `orders-api`.

With token relay, the request to `orders-api` carries an access token representing permissions granted by the Authorization Server (AS):

```http
GET /orders/123 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
```

The gateway calls downstream with a request carrying the corresponding header:

```http
GET /orders/123 HTTP/1.1
Host: orders-api.internal
Authorization: Bearer <access-token>
```

In the **raw token relay** model, the access token string sent to the backend is identical to the one received or retrieved from the OAuth2 session at the gateway. The gateway does not turn scope `orders:read` into `orders:write`, does not alter `aud`, does not re-sign the JWT, and does not self-issue a new access token.

Core characteristics:

| Component | Responsibility |
|---|---|
| **Authorization Server / IdP** | Issues access tokens according to OAuth 2.0 grants and policies |
| **Client** | Sends the access token to the gateway, or uses a session cookie so the gateway retrieves a managed token |
| **Gateway/BFF** | Selects a valid downstream, retrieves the right access token, and forwards it over a protected channel |
| **Downstream Resource Server** | Validates the token or agreed trusted context, enforcing API-level and record-level permissions |

**Token relay is a mechanism for transporting authorization proof, not the authorization decision itself.** Just because the gateway relayed an access token does not mean the backend may automatically allow the operation. Permission to read order 123 also depends on the subject, tenant, order state, and business policy.

## 2. Two Common Token Relay Flows

### 2.1. Client Sends a Bearer Access Token to the Gateway

Common in mobile apps, SPAs calling APIs with Bearer authentication, or clients performing OAuth 2.0 Authorization Code + PKCE directly.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as Gateway
    participant O as orders-api
    C->>G: GET /orders/123 + Authorization: Bearer T
    Note over G: Check token/policy if configured
    G->>O: GET /orders/123 + Authorization: Bearer T
    Note over O: Verify T, audience, scope, ownership
    O-->>G: 200 / 401 / 403
    G-->>C: HTTP response
```

In this flow:

1. The client holds **access token T** and places T in the `Authorization` header when calling the gateway.
2. The gateway may **verify the token then relay**, or **simply relay and let the backend verify**, depending on the designed trust boundary.
3. The gateway routes to the right upstream and ensures the token header travels over a secure channel. Even if the gateway verifies at the perimeter, the backend must still enforce resource-level access control.
4. The backend authenticates and authorizes the request. When the backend is an independent resource server, it should verify the token itself, even if the gateway already checked it earlier.

**Common pitfall:** having a proxy forward the `Authorization` header from an incoming request **does not necessarily use a filter named `TokenRelay`**. A framework's `TokenRelay` name may specifically refer to retrieving an access token from the gateway's OAuth2 authorized client. You must trace the actual token source rather than equating "has a Bearer header" with "has an `OAuth2AuthorizedClient`."

### 2.2. Browser Uses a Session Cookie; Gateway Retrieves Access Token from OAuth2 Session

Common when the gateway or BFF handles login via **OAuth 2.0 Authorization Code + OIDC**, manages tokens server-side, and issues only a session cookie to the browser.

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant G as Gateway/BFF
    participant A as Authorization Server
    participant O as orders-api
    B->>G: Start login
    G->>A: Authorization Code flow
    A-->>G: Access token + ID token (if OIDC)
    Note over G: Store OAuth2 authorized client on server
    G-->>B: Session cookie
    B->>G: GET /orders/123 + session cookie
    Note over G: Look up authorized client and access token T
    G->>O: Authorization: Bearer T
    Note over O: Verify access token and permissions
    O-->>G: Response
    G-->>B: Response
```

In this flow, **the browser does not need to receive the access token**. The gateway retrieves the access token from the OAuth2 authorized client record bound to the session/user and relays it to the backend. The gateway may also store a refresh token if AS policy permits, but the **refresh token is only for obtaining new access tokens** and must never be relayed to `orders-api`.

The benefit of a BFF is reducing the risk of access tokens being accessed by JavaScript in the browser. In return, the session cookie at the gateway must be protected with appropriate `HttpOnly`, `Secure`, `SameSite` flags and CSRF defenses for state-changing requests; server-side token/session data must be secured and have a storage strategy for multi-instance deployments.

### Comparing Token Sources Across the Two Flows

| Attribute | Bearer from Client | OAuth2 Client at Gateway |
|---|---|---|
| Where is the initial token held? | Client already obtained the access token | Gateway holds the access token in the authorized client |
| What does the request to the gateway carry? | `Authorization: Bearer T` header | Typically a session cookie |
| Where does the gateway get T? | Header sent by the client | `OAuth2AuthorizedClient` or BFF token store |
| Can proxy header forwarding be used? | Yes, per gateway configuration | Not sufficient: token must be injected from gateway store |
| Refresh token protection responsibility | Per OAuth client design | Gateway/BFF, if AS issued a refresh token |
| Primary risks | Client-side token exposure, relaying to wrong downstream | Session fixation/CSRF, token store exposure, wrong user → authorized client mapping |

## 3. Relay Is Not Token Exchange or Identity Header Propagation

Three distinct approaches:

| Approach | What the Backend Receives | Is the Access Token Exchanged? | Primary Security Conditions |
|---|---|---|---|
| **Token relay** | Original access token T | **No** | T must be valid for the backend; protect channel; backend checks token and permissions |
| **Token exchange / On-Behalf-Of** | New access token T2 issued by the AS | **Yes** | AS permits delegation; T2 has suitable audience/scope and can be downscoped |
| **Identity context propagation** | Authenticated info about subject/tenant/scope, possibly without an access token | Not necessarily | Backend only trusts info from an authenticated gateway, never free-form client headers |

For example, if T was issued with `aud=["orders-api"]` and scope `orders:read`, the gateway can relay T to `orders-api` provided other verification checks pass. If T only has `aud=["gateway-api"]`, you **must not automatically** relay it and tell `orders-api` to ignore the audience. Valid options are designing the right audience at issuance, using token exchange to obtain T2 for `orders-api`, or designing an internal context propagation mechanism with clear trust boundaries.

Token exchange is described in **RFC 8693**; it can produce a token with an audience and permissions tailored for the new target per AS policy. Relay merely transports an existing token. Token relay is simpler mechanically, but it preserves the full permission scope and blast radius if T is compromised.

Do not use:

- **ID tokens** to call APIs. OIDC ID tokens are meant for the client receiving the login event and have the client as their audience, not a resource server access token.
- **Refresh tokens** in `Authorization` sent to business APIs. Refresh tokens are only used in the refresh flow at the AS.
- **Service account tokens** in place of user tokens and treat them as acting on the user's behalf. For machine-to-machine calls, define service permissions and delegation context separately.
- **Client-sent `X-User-Id` headers** as proof of authentication at the backend. Only use identity headers if the gateway verifies the token, strips forged headers, and the backend can trust the source over an authenticated channel.

## 4. Conditions for Relaying an Access Token

### 4.1. Right Token, Right Recipient, and Right Permissions

Before allowing a request to reach downstream, the system must answer:

1. **Is the token the right type?** It must be an **access token**. If it is a signed JWT, trust it only after verifying its signature and claims per the profile; if it is an opaque token, use introspection or the verification method defined by the AS.
2. **Is the token still valid?** Check `exp`, `nbf` if present, trusted issuer (`iss`), revocation status per policy, and session usage constraints.
3. **Which service is the token for?** `aud` must match the resource server actually receiving the token. A token valid for `profile-api` is not automatically valid for `orders-api`.
4. **What permissions does the token carry?** The `scope` or permissions provided by the AS must allow the action by HTTP method + route. For example, `orders:read` is only for reading and must not imply `orders:write`.
5. **Who owns the data?** The backend checks the actual record's owner/tenant/ACL. Relaying a valid token can still be denied if the user is not allowed to view someone else's order.
6. **Is the token sender-constrained?** If it is an mTLS-bound or DPoP-bound access token, the gateway and backend must support appropriate binding proof for the downstream hop; simply relaying the token string may fail validation.

Illustrative JWT access token example:

```json
{
  "iss": "https://id.example.com",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893456000,
  "jti": "a-token-id"
}
```

Assuming this is a verified JWT, `orders-api` is in the audience, and the scope allows reading. The backend must still check whether `user-42` has permission for order 123. The `jti` claim is just an identifier; it **does not automatically perform revocation checking**.

### 4.2. JWTs and Opaque Tokens

**JWT access token:** a resource server can verify it locally using the AS's trusted keys/JWKS and claims. The validator must pin the issuer, allowed algorithms, audience, expiration, and token type by policy. Simply Base64URL-decoding and reading `sub` is not verification.

**Opaque access token:** the gateway or backend usually queries the AS via **introspection** (RFC 7662) and receives fields such as `active`, scope, audience, subject, and expiry if provided by the AS. Cache duration/timeouts and a fail-closed policy must be handled. Never treat an opaque token as a JWT to parse claims locally.

If the gateway introspects an opaque token and then relays the opaque string to the backend, the backend still needs a **trust mechanism**: either introspecting itself or receiving authenticated context through an internal design. Merely seeing an opaque token is not enough to know permissions.

### 4.3. When Tokens Have Sender Constraints

With a **Bearer token**, anyone who obtains the token value can attempt to replay it at a resource server that accepts it. TLS, short lifetimes, and protecting token stores reduce risk, but do not bind the token to the sender as proof of possession.

With tokens bound by **mTLS** or **DPoP**, the resource server must also verify proof of key possession. When the gateway terminates TLS or rewrites URLs, passing the client's raw token and proof straight through to the backend can fail:

- An mTLS-bound token requires matching key/certificate proof on the hop the backend verifies.
- A DPoP proof is bound to the HTTP method/URL of the signed request; the public URL and backend URL may differ.
- The gateway cannot arbitrarily mint a new proof if it does not possess the key bound to the token.

The solution must be designed for the specific profile: for instance, the gateway acts as the resource server receiving the bound token and then exchanges it for a token suitable downstream, or an end-to-end controlled trust mechanism is implemented. **Do not disable sender-constraint checks just to make relay work.**

## 5. Implementing with Spring Cloud Gateway

In the Java ecosystem, the name **`TokenRelay`** typically refers to Spring Cloud Gateway's **TokenRelay GatewayFilter**. Two configurations must be clearly distinguished.

### 5.1. Gateway Performing OAuth2 Login: Using TokenRelay with Authorized Clients

When the gateway performs OIDC/OAuth2 login and holds the user's `OAuth2AuthorizedClient`, the `TokenRelay` filter can retrieve the access token from the authorized client and attach it to the downstream request.

Components configured according to the chosen Spring Boot/Spring Cloud Gateway version:

- Spring Cloud Gateway (**reactive/WebFlux** in the example).
- Spring Security OAuth2 Client; registration/provider pointing to the trusted AS.
- Security filter chain supporting `oauth2Login` and `oauth2Client`.
- Gateway route applying `TokenRelay` to the appropriate upstream.

**Illustrative** OAuth2 client configuration example:

```yaml
spring:
  security:
    oauth2:
      client:
        registration:
          gateway-bff:
            provider: company-idp
            client-id: ${GATEWAY_CLIENT_ID}
            client-secret: ${GATEWAY_CLIENT_SECRET}
            authorization-grant-type: authorization_code
            scope: openid, profile, orders:read
        provider:
          company-idp:
            issuer-uri: https://id.example.com
```

Store secrets only through secret management or environment configuration; never commit real values to the repository. The client registration must have an appropriate redirect URI configured on the AS; the AS must issue **an access token whose audience is accepted by `orders-api`**. Requesting scope `orders:read` on the client does not guarantee the AS will set the right audience.

**Reactive** Spring Security snippet:

```java
@Configuration
@EnableWebFluxSecurity
public class GatewaySecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/actuator/health").permitAll()
                .anyExchange().authenticated())
            .oauth2Login(Customizer.withDefaults())
            .oauth2Client(Customizer.withDefaults())
            .build();
    }
}
```

Example route declaration with Gateway Java DSL:

```java
@Configuration
public class GatewayRoutes {

    @Bean
    RouteLocator routes(RouteLocatorBuilder builder) {
        return builder.routes()
            .route("orders-route", route -> route
                .path("/orders/**")
                .filters(filters -> filters.tokenRelay())
                .uri("http://orders-api:8080"))
            .build();
    }
}
```

These snippets illustrate **reactive Spring Cloud Gateway**; import the appropriate Spring classes, install the right dependencies, and verify the APIs/configs for your exact project version. When declaring routes in YAML, many Spring Cloud Gateway versions support the `TokenRelay` filter in the `filters` list, but **route property prefixes** vary across configuration generations, so do not copy an arbitrary prefix across versions.

**Conceptual behavior of the filter:**

```text
request bound to authenticated user/session
        |
        v
retrieve matching OAuth2AuthorizedClient
        |
        v
obtain usable access token per policy
        |
        v
set Authorization: Bearer <access-token>
        |
        v
call orders-api via configured route
```

If the filter supports specifying a `clientRegistrationId`, explicitly identify which registration is used and whether it represents a user or a separate client. Misconfiguration can cause the gateway to send another client's token with the wrong permissions or audience.

**Important operational conditions:**

- The user must have an authorized client matching the request. Having `TokenRelay` on a route **does not guarantee** any incoming Bearer request will have an `OAuth2AuthorizedClient`.
- Access tokens managed by the OAuth2 client can expire. Check how the framework/authorized-client manager in your version handles refreshing and missing refresh tokens; do not assume every `TokenRelay` setup refreshes automatically.
- The authorized client service/repository must store tokens and map them accurately to the user; if using in-memory storage, consider multiple gateway instances, restarts, session distribution, and per-node token persistence.
- A session cookie only authenticates the user to the gateway; it must **never** be turned into a Bearer token by copying the cookie value. Outbound tokens must come from a trusted OAuth2 authorized client.
- The backend must still be configured as a resource server to verify the access token and per-record permissions.

### 5.2. Gateway Receiving a Bearer JWT: Resource Server + Header Forwarding

If the client already has an access token and calls:

```http
GET /orders/123 HTTP/1.1
Authorization: Bearer <client-access-token>
```

the gateway can be configured as an **OAuth2 Resource Server**, verifying the inbound token and using proxy/header forwarding to pass the token to `orders-api`. This configuration **does not need** to rely on an `OAuth2AuthorizedClient` from a login session.

**Illustrative** Spring Security WebFlux example:

```java
@Configuration
@EnableWebFluxSecurity
public class BearerGatewaySecurity {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers(HttpMethod.GET, "/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .pathMatchers(HttpMethod.POST, "/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyExchange().authenticated())
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults()))
            .build();
    }
}
```

Here, the Spring Security resource server verifies the JWT using the configured decoder/validator; with default mapping from `scope` to `SCOPE_...` authorities, the illustrative rules require the right scopes. You must explicitly configure **trusted issuer/JWKS, allowed signing algorithms, expiry, and audience validator**—in particular, **do not assume default issuer verification checks per-backend audiences**. The example only shows the security chain and omits `ReactiveJwtDecoder` and route-specific audience validator configuration.

With a proxying gateway, inspect filter/HTTP client configuration to ensure `Authorization` is forwarded **only** to authorized upstreams and not unintentionally removed or overwritten by `RemoveRequestHeader` or rewrite filters. Do not enable `TokenRelay` just to forward an inbound Bearer header if the request has no matching authorized client; the two mechanisms draw tokens from different sources.

If the gateway receives an **opaque Bearer token**, the Spring Security resource server can be configured for introspection instead of JWT decoding; the principles for relaying and checking audience/scope remain the same.

### 5.3. Backend Must Still Verify and Authorize

`orders-api` needs an explicit token acceptance policy. For example:

```text
GET /orders/123
  1. Read a single valid Bearer access token
  2. Check issuer, signature/introspection, audience, expiration
  3. Check scope orders:read
  4. Query order 123 within the authenticated tenant
  5. Check user/role permission to view the order
  6. Return 200 or deny with 401/403 per policy
```

The backend must not take `userId` from query/path parameters or a client-sent `X-User` header as the identity in place of the authenticated subject. For independent microservices, re-verifying at the backend reduces the blast radius of misrouting, skipped gateway policies, or internal call paths that bypass the gateway.

## 6. Specific Challenges When Relaying Tokens

### 6.1. Audience and Scope Across Multiple Hops

Consider the flow:

```text
browser -> gateway -> orders-api -> payments-api
```

If access token T has `aud=["orders-api"]`, `orders-api` **must not arbitrarily** forward T to `payments-api`. `payments-api` needs a token intended for it or a different delegation mechanism. Multi-hop token relay does not create new permissions; each resource server must enforce its own audience.

If the AS intentionally issues a token for multiple resource servers, multi-hop forwarding still needs explicit policies: which service may pass the token to which service, what the minimum scope is, and what information backends may inspect. Broad-audience tokens increase the blast radius if one downstream service is compromised.

### 6.2. Token Expiration and Refresh

An access token can expire between the client sending the request and the gateway calling downstream. A gateway that validated the token earlier may still receive a **401** from the backend if the token expires under the backend's clock/validation window.

- With **client-supplied Bearer tokens**, the client normally handles obtaining a new access token. The gateway should not assume it holds the client's refresh token.
- With an **OAuth2 client at the gateway/BFF**, the gateway can request a new token if it holds a refresh token and has an appropriately configured authorized-client manager; the refresh token must be protected and sent only to the AS. If no valid token is available to relay, return an error or trigger login according to the client type.
- Never automatically retry a business request with side effects after a refresh without evaluating idempotency. A `POST` request may already have been processed by the backend before the gateway saw a response error.

A **refresh token rotation** strategy helps detect refresh token reuse when supported by the AS. In a BFF session, logout must revoke or invalidate associated authorized clients/sessions per policy; already-issued JWT access tokens may remain valid until expiry unless additional revocation mechanisms are in place.

### 6.3. Revocation and Caching

An offline-verified JWT can continue to be accepted until `exp` even after the AS revokes the session; an introspected opaque token can return `active=false` after revocation. However, **introspection caching** at the gateway/backend can delay recognition of revocation.

You must define:

| Decision | Practical Question |
|---|---|
| Access token TTL | How long can a compromised token still be used? |
| Revocation policy | Does JWT use a denylist/session check, or opaque token introspection? |
| Introspection cache | After AS revocation, what is the maximum window before APIs stop accepting the token? |
| JWKS cache | When the AS rotates keys, how do gateways/backends update their key sets? |
| Fail closed | On introspection timeout, requests must not be automatically permitted |

### 6.4. Relaying Through Proxies, Retries, and Redirects

The `Authorization` header is a secret that must be protected when traversing proxies:

- Use **HTTPS/TLS** on hops requiring protection and verify upstreams. On internal networks, use mTLS according to the system trust model.
- Configure fixed/allowlisted upstreams. Never let user input arbitrarily choose the target host so the gateway leaks the token to an attacker host (SSRF or token exfiltration).
- Never place access tokens into URLs/queries, logs, APM traces, exceptions, metric labels, error pages, or HTTP debug logs.
- Never forward tokens across redirects to hosts outside the trusted list. HTTP clients and redirect policies must validate destinations.
- Limit automatic retries, especially on POST/PATCH/DELETE; if a request already caused side effects, retrying can create duplicate transactions.
- Before building internal requests, strip client-asserted identity headers like `X-Authenticated-User` and `X-Roles` when trusted context is used downstream.
- Define handling for requests with multiple `Authorization` headers or malformed Bearer syntax so proxies and backends do not interpret them differently.

### 6.5. Token Relay Does Not Replace Replay Protection

A stolen Bearer token can be replayed until expiration and before revocation takes effect. Relaying tokens exposes the token to additional backend components; therefore, only relay to services that truly need it.

Mitigations include narrow scopes and audiences, sensible TTLs, token protection at the gateway/BFF, TLS/mTLS, omitting tokens from logs, securing token stores, anomaly detection, and using sender-constrained tokens in supported flows. When sender-constrained tokens are enabled, binding proofs must be verified by the token recipient per the profile; relaying only the Bearer string is insufficient.

## 7. Failure Analysis Along the Flow

| Symptom | Common Cause | How to Inspect and Fix |
|---|---|---|
| Gateway returns 401 before routing | Missing token/session, expired token, wrong issuer/signature | Check gateway authentication, issuer, decoder, and expiration |
| Gateway logs in successfully, but backend receives request without Bearer | `OAuth2AuthorizedClient` not found; `TokenRelay` not attached; token not fetched for the right registration | Check session, authorized-client repository, registration, and route filter |
| Gateway receives valid Bearer, but `TokenRelay` does not inject downstream token | Filter expects `OAuth2AuthorizedClient` whereas request has no matching session/client | Use header-forwarding proxy behavior for inbound Bearer, or explicitly design an OAuth2 client |
| Backend returns 401 | Token lost during relay, expired, wrong `iss`/`aud`, failed introspection, or invalid per backend | Check upstream, header propagation, and backend validator; never log real tokens |
| Backend returns 403 | Valid token but missing scope, role, tenant, or resource ownership | Check method-level policy and backend ownership data |
| 401 immediately after refresh | New token not intended for resource server, wrong registration, or broken rotation/session | Verify new access token has the right AS, audience, scope, and token store entry |
| Route A token accepted on route B | Overly broad token relay config, missing audience/route policy | Separate route policies, relay to allowlisted backends, use token exchange if needed |
| Request succeeds when calling backend directly bypassing gateway | Backend lacks validation or internal port is exposed outside design model | Secure network ingress and enforce authn/authz at the backend |
| Error spike after key rotation | Gateway/backend holds stale JWKS cache, key refresh failed | Inspect JWKS cache and rotation strategy; pin issuer |
| 401 with mTLS/DPoP token | Token relayed without corresponding sender-constrained proof | Design hop-level proof or exchange token per chosen profile |

**Common status codes:** `401 Unauthorized` when credentials are missing/unauthenticated; `403 Forbidden` when the principal is authenticated but lacks permission; `5xx` when the gateway/upstream encounters infrastructure errors. OIDC/login redirects may work in browser flows, but API clients expecting an API response should not be forced to receive an HTML login page.

Do not debug using real tokens by printing raw `Authorization` headers to logs. Instead, inspect route ID, configured issuer, validation outcome category, error codes, processing latency, hashed `jti`, or non-sensitive correlation IDs if policy permits.

## 8. Pre-Production Test Scenarios

A test suite can be executed with test tokens issued by a staging AS:

| Test Case | Expected Behavior |
|---|---|
| Access token with valid issuer, audience `orders-api`, scope `orders:read` | `GET /orders/123` is relayed and succeeds only if ownership is valid |
| Missing or expired token | Rejected; backend is not called without authorization |
| JWT with valid signature but `aud=payments-api` | `orders-api` rejects it; gateway may block early |
| Scope only `orders:read` calling `POST /orders` | `403` per policy; no order written |
| Token for user A requesting user B's order | Backend rejects due to ownership/tenant check |
| Client sends `X-Authenticated-User: admin` | Header is neither trusted nor grants admin rights |
| Gateway OAuth2Login succeeds but authorized client is missing | Never silently sends another user's or service's token |
| BFF access token expires and refresh token is valid | Refresh handled per policy; refresh token is never relayed downstream |
| AS introspection timeout | Fail closed; emit controlled metrics and alerts |
| Upstream redirects to an unknown domain | Token is never sent to the unknown host |
| Backend called directly bypassing the gateway | Authentication and authorization protections remain enforced |
| Sender-constrained token missing valid proof | Backend rejects it; constraint is not skipped |

Explicitly test HTTP methods, path normalization, encoded paths, route precedence, and public endpoints. Ensure no `POST` call or route rewrite can slip past a rule requiring only `read` permissions.

## 9. Rules for Choosing a Model

**Choose relaying the original access token** when the downstream service is genuinely the intended resource server of the token, shares trust in the AS, and you want to preserve user context. Relay is usually simple, but it increases the number of places the token appears; therefore, restrict which services receive the token and enforce verification/authorization at the backend.

**Choose a gateway/BFF holding an OAuth2 authorized client** when the browser should use a session cookie and the gateway manages obtaining/refreshing access tokens; in reactive Spring Cloud Gateway, `TokenRelay` fits this flow. Do not confuse that filter with forwarding arbitrary inbound Bearer tokens.

**Choose token exchange/delegation** when the initial access token is not intended for the downstream service, you need to narrow audience/scope, or you want permissions bound to a specific hop. This decision requires AS support and a clear delegation model.

**Choose internal context propagation** when the architecture intentionally designates the gateway as the authentication point and the backend does not need the raw token; you must guarantee a verifiable context origin, zero bypass paths, and backend enforcement of business permissions.

### Reasoning Example

An SPA sends a JWT with `aud=["gateway-api"]` and `scope="orders:read"` to the gateway. The gateway verifies signature, issuer, expiry, and scope as valid; the `/orders/**` route plans to forward the raw token to `orders-api`.

**Question:** Should `orders-api` accept the JWT simply because the gateway authenticated it successfully?

**Answer:** No. The JWT only has audience `gateway-api`, whereas `orders-api` is not in the audience. The gateway needs a valid mechanism to call downstream: for instance, token exchange to get an access token specifically for `orders-api`, or an authenticated internal context propagation model. Letting `orders-api` ignore the audience opens the door to **cross-service token misuse**.

Token relay becomes secure when we explicitly establish **token origin, token destination, trust boundaries, permission policies, and token lifecycle**. Placing an access token into `Authorization` is just one small step in that chain of responsibility.

### Reference Standards

- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
