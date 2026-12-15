# Do Proxies and Gateways Change Audience?

**Short answer:** A **reverse proxy**, **load balancer**, or **API gateway** that merely forwards HTTP requests **does not automatically change the audience** of an access token. The `aud` claim is part of the data issued by the Authorization Server (AS); for signed JWT access tokens, modifying `aud` directly invalidates the signature. However, a gateway **can participate in a new token-issuance flow** (such as AS-supported token exchange), or terminate use of the external token and switch to a different internal credential. In that case, **the new token or new credential** can target a different audience—rather than the old token mutating on its own as it passes through the proxy.

Example: A browser calls `https://api.example.test/orders/42` via a gateway; the gateway forwards the request to `http://orders-service:8080/orders/42`. If the access token contains `"aud": "orders-api"`, changing the network hostname and port **does not** turn the claim into `orders-service`. Order API must verify the token against the audience **agreed upon by the AS and system**, not guess audience from the internal hostname it sees.

This lesson belongs to the **Audience** chapter in the **Security Token Security Fundamentals** module. We will examine why that matters for JWTs, opaque tokens, OAuth 2.0/OIDC, scopes, issuers, per-API permission checks, token exchange, and preventing tokens from being used at the wrong service.

## 1. Separating Three Things Often Called "Target"

When saying "a token passes through the gateway to API B," distinguish:

| Concept | What Does It Describe? | Example |
|---|---|---|
| **HTTP destination** | Actual host, path, and port of the request at each network hop | `api.example.test` → `orders-service:8080` |
| **OAuth resource identifier / audience** | Logical resource server the token was issued to serve; identifier per AS contract | `orders-api` or `https://api.example.test/orders` |
| **Backend service identity** | Workload/microservice identity accepting connections or calling peers | `spiffe://example.test/ns/prod/sa/orders` |

These three values **can coincide in one design**, though they do not have to. A difference is not a bug; the bug occurs when the token recipient **ignores the audience contract** and guesses from `Host` or container names.

An illustrative access token:

~~~json
{
  "iss": "https://login.example.test",
  "sub": "user:an",
  "aud": "orders-api",
  "client_id": "sales-web",
  "scope": "orders:read",
  "iat": 1800000000,
  "exp": 1800000900
}
~~~

This token describes:

- `iss`: the token issuer; must match an issuer trusted by the resource server.
- `aud`: intended recipient, here **Order API** by logical identifier `orders-api`.
- `sub`: subject described by the token per issuance profile; does not by itself prove the current HTTP request was sent by An.
- `client_id`: client issued the token, when the profile includes and guarantees this claim.
- `scope`: access permissions granted to the token; `orders:read` does not implicitly allow viewing all orders.

The gateway may rewrite hostnames, paths, add request IDs, or terminate TLS **without altering the claims above**. To grant valid access, Order API must still verify the token and then check scope, tenant, order ownership, and business policy.

## 2. A Signed JWT Cannot Have `aud` Rewritten While Keeping the Old Signature

For a JWT access token in **JWS Compact Serialization**, a typical signed token has three parts:

~~~text
BASE64URL(protected-header).BASE64URL(claims-payload).BASE64URL(signature)
~~~

The signature protects the signed header and payload contents. If a gateway Base64URL-decodes it and replaces:

~~~json
{"aud": "gateway-api"}
~~~

with:

~~~json
{"aud": "orders-api"}
~~~

while keeping the old signature, the resource server must **reject due to an invalid signature**. If the gateway re-signs the token with a separate key, it has created **a new token with a different issuing source/trust contract**. That is safe only when designed as an authorized token/credential issuance mechanism: with a trusted issuer and key, explicit audience, subject/actor, scope, lifetime, constraint policy, and auditability. A gateway must never assume it has authority to elevate scopes or impersonate users.

**Not every JWT is a three-part JWS**: JWTs can also use JWE for encryption. With JWE, a gateway is even less able to interpret or alter contents without decryption keys; even if it can decrypt, rules on integrity and re-issuance must still be obeyed.

For **opaque access tokens**, the token string likewise does not change meaning merely by crossing a proxy. Only the AS or introspection system determines whether the token remains `active`, which resource it targets, and which scopes it carries. A gateway cannot change an opaque token's binding by editing HTTP headers.

### Changing `Host` Does Not Change `aud`

Example of the same request across two hops:

~~~http
GET /orders/42 HTTP/1.1
Host: api.example.test
Authorization: Bearer eyJ...redacted...
~~~

After the gateway routes into the internal network:

~~~http
GET /orders/42 HTTP/1.1
Host: orders-service:8080
Authorization: Bearer eyJ...redacted...
X-Forwarded-Host: api.example.test
X-Forwarded-Proto: https
~~~

This is an example of **token relay**: the token bytes are preserved untouched, and the audience stays the same. `X-Forwarded-Host` and `X-Forwarded-Proto` are HTTP routing metadata, **not JWT claims** and not authorization proof. Forwarded headers can be spoofed unless the gateway strips client-supplied values and backends restrict trusted sources.

## 3. Four Common Gateway Patterns

| Pattern | What Does the Gateway Do with the External Token? | What Does the Backend Verify? | Does Audience Change? |
|---|---|---|---|
| **A. Pure proxy / token relay** | Forwards the raw access token to the resource API | API verifies issuer, audience, expiration, scope, and data permissions itself | **No** |
| **B. Gateway checks then relays** | Gateway performs preliminary token/route checks, then forwards raw token | Backend still verifies token intended for itself or enforces a protected trust contract | **No** |
| **C. Gateway terminates external token** | Gateway validates token then passes a **protected internal context** or an internal token issued by a trusted issuer | Backend verifies internal proof, service identity, and business permissions | External token is **not modified**; the **new** credential may have its own audience |
| **D. Token exchange / re-issuance** | Gateway or service requests a **new** access token for the backend from the AS | Backend verifies the new token intended for itself | **Can differ** in the **new token**, not the old token |

No single pattern fits every system. What matters is knowing **which component is the resource server**, which token or credential is accepted at each hop, and **who enforces object permissions**.

### Pattern A: Routing-Only Reverse Proxy

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User An
    participant C as Web client
    participant AS as Authorization Server
    participant G as Gateway / Reverse proxy
    participant O as Order API
    U->>C: Request to view order
    C->>AS: Request token for orders-api
    AS-->>C: Access token aud=orders-api
    C->>G: GET /orders/42 + bearer token
    G->>O: Forward request and token unchanged
    O->>O: Verify iss, aud, exp, and scope
    O->>O: Check caller may view order 42
    O-->>G: 200 or reject
    G-->>C: Forward response
~~~

A key trait of this pattern is that **Order API remains the resource server consuming the access token**. The gateway may handle TLS termination, rate limiting, WAF, routing, or preliminary checks, yet it does not automatically transform `aud` into the backend's address.

### Pattern B: Gateway Validates First, Backend Retains Its Own Boundary

The gateway can reject tokens with wrong issuers, expired lifetimes, or missing general scopes **before** requests reach the API. That helps, yet is insufficient when backends have multiple direct call paths or need to check order ownership:

~~~text
Gateway:
  validate token for a configured protected resource
  enforce route-level policy
  forward trusted request

Order API:
  validate expected token/proof for its own boundary
  enforce order:read and ownership/tenant policy
~~~

If both gateway and backend check **the same access token**, they must agree on which audience is issued for the resource API and related token profiles. Never let the gateway accept `aud=api-gateway` and have the backend implicitly accept all such tokens as meant for Order API merely because the gateway let them pass.

### Pattern C: Gateway Consumes the External Token

The gateway can act as the **resource server at the public boundary**, receiving `aud=api-gateway` access tokens and **not relaying** those access tokens to the backend. After verification, the gateway communicates with backends using a dedicated trust mechanism, such as:

- An mTLS connection identifying the gateway while passing verified user context via a **signed assertion** with bounded audience/TTL.
- The gateway obtains an internal token **dedicated to Order API** from an issuer trusted by the backend.
- A service mesh or gateway supplies **identity and authorization context** via a designed, end-to-end protected mechanism.

At the backend, an assertion with `aud=orders-api` must still be checked for **issuer, signature, expiration, subject/actor, and policy**. Simply sending `X-User-Id: user:an` over plain HTTP lets an attacker spoof users if they find a direct call path. mTLS **proves the connection comes from an authorized gateway**, yet does not automatically validate arbitrary headers as user-originated or object-authorized. The gateway must **strip** security headers sent by clients before adding its own, and backends must be unreachable via unprotected bypass paths.

**Distinction:** This is **switching trust mechanisms at the boundary**, not the gateway editing the `aud` claim of an external JWT.

### Pattern D: Gateway or Service Requests a Downstream Token

When the external token has the gateway/API A's audience yet backend B requires a different token, **OAuth 2.0 Token Exchange (RFC 8693)** is an option if the AS supports it. The client/service submits the subject token along with target resource/audience info and applicable policy to request a new token. The AS decides whether to permit delegation, permission scope, and recipient:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as Gateway / Report API
    participant AS as Authorization Server
    participant B as Order API
    C->>G: Access token aud=report-api
    G->>G: Verify token and permissions at G
    G->>AS: Token exchange requesting token for orders-api
    AS->>AS: Verify grant, client/actor, scope, audience, and policy
    AS-->>G: NEW access token aud=orders-api, granted scope
    G->>B: Call with NEW token
    B->>B: Verify token, aud, scope, and order permissions
    B-->>G: Permitted result or reject
~~~

The new token may keep the user in `sub` and represent the actor via `act` per the token exchange profile, or represent the service itself under `client_credentials`. **Never treat every token exchange as automatically safe or automatically downscoped**: the AS must enforce policies preventing permissions from exceeding the permitted grant/subject/client/actor, while the backend enforces resource permissions.

## 4. Audience Must Follow the Logical Resource Server, Not Accidental Hostnames

In a real architecture:

~~~text
Public URL:
  https://api.example.test/orders/42

API gateway route:
  /orders/**  ->  http://orders-service.default.svc:8080/**

AS + Order API contract:
  issuer   = https://login.example.test
  audience = orders-api
~~~

With token `aud=orders-api`, Order API can accept it even though the internal request URL differs from the public URL, provided other token and permission conditions hold. If the AS defines audience as URI `https://api.example.test/orders`, the backend must compare against **that URI**, rather than changing it to `http://orders-service...`. Either naming convention can be chosen per contract/profile; avoid mixing conventions within the same system.

### What Must Never Be Used to Infer Audience?

Never compute expected audience from:

- Client-sent `Host` header; in many architectures it can be altered by proxies.
- `X-Forwarded-Host`, `Forwarded`, `X-Original-URL`, or unverified self-declared headers.
- Service discovery names, pod names, internal hostnames, or listening ports.
- Path strings or query values controlled by an attacker.
- The **unverified** token's `aud` claim; never use a token's self-declared value to configure its own validation criteria.

Instead, the resource server uses a **trusted configured audience identifier** or controlled mapping rules consistent with the AS. Selecting validators per route must come from system policy config, never letting untrusted inputs decide which audience they should be validated against.

### Resource Indicators When Requesting Tokens

**RFC 8707 (Resource Indicators for OAuth 2.0)** lets clients specify the desired resource via the `resource` parameter when communicating with the AS in supported flows:

~~~http
POST /oauth2/token HTTP/1.1
Host: login.example.test
Authorization: Basic <client-authentication-redacted>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
scope=orders%3Aread&
resource=https%3A%2F%2Fapi.example.test%2Forders
~~~

This is a **request**, not self-granted permission; the AS still authenticates the client, checks grant, allowed resource, and scope, then decides issuance. The relationship between resource URI and `aud` depends on AS profile and configuration; where a profile specifies rules, follow them. Backends accept only the audience **actually inside the verified token** per their contract.

## 5. Token Relay, Token Exchange, and Internal Tokens: Which to Choose?

| System Condition | Usually Suitable Approach | Notes |
|---|---|---|
| Gateway is solely a reverse proxy, backend is the direct RS | **Relay token intended for backend** | Backend verifies its own `aud`, scope, and object permissions |
| Gateway verifies to filter requests and backend also receives tokens | **Check repeatedly at each boundary needing protection** | Do not let backend blindly rely on gateway verdict; standardize validators |
| External token is for gateway, backend does not receive it directly | **Terminate external token + trusted internal credential** | Backend still identifies caller and checks permissions, blocking bypasses |
| Service A calls B on user's behalf yet token is only for A | **Token exchange or AS-supported downstream issuance** | AS checks delegation/actor/scope; new token targets B |
| Batch service calls B with its own permissions | **Client credentials** with B's audience | Do not assume an end user; dedicated policy for service |
| AS issues token for a shared API group with one logical audience | **Intentional shared audience** | Broader token usage scope; each API must enforce permissions separately |

**Never resolve mismatches by removing audience checks at the backend** just to "make the system work." If gateway and backend have not agreed on token boundaries, clarify who the RS is, who tokens are issued for, and the credential mechanism per hop.

## 6. Does One Multi-Audience Token Solve Everything?

Under RFC 7519, `aud` can be a JSON string or array of strings:

~~~json
{"aud": "orders-api"}
~~~

~~~json
{"aud": ["orders-api", "report-api"]}
~~~

A resource server configured as `orders-api` may accept tokens with an array `aud` containing exact `orders-api` **if token profile and policy permit**. Yet multi-audience tokens are not the default answer for every microservice call:

1. **Expands exposure if leaked:** a bearer token valid across multiple services gives thieves more targets to try.
2. **Does not solve delegation:** whether service A may act on a user's behalf at B remains a policy decision.
3. **Does not replace scope:** `orders:read` does not grant `payments:write`, nor grant per-record permissions.
4. **Does not replace sender authentication:** for bearer tokens, `client_id` and `sub` in claims do not prove the current process holding the token is legitimate.

Where possible, prefer issuing tokens with a **narrow resource-server audience** and **minimal scope**. Only use shared or multi-audience tokens when trust boundaries and stolen-token impact have been clearly evaluated.

## 7. What If the Gateway Receives an OIDC ID Token?

An **OIDC ID token** is meant for the **client (relying party)**, usually having the login app's `client_id` as `aud`. An ID token like:

~~~json
{
  "iss": "https://login.example.test",
  "sub": "user:an",
  "aud": "sales-web",
  "iat": 1800000000,
  "exp": 1800000900
}
~~~

is not an access token for Order API. Having a valid signature from the same AS and the gateway having authenticated the user **does not turn it into an access token**. The gateway must use the ID token for client OIDC purposes, and use an **access token or suitable internal credential** accepted by the resource server to call APIs.

For **JWT access tokens under RFC 9068**, there are profile requirements such as token type `at+jwt` and OAuth claims; resource servers must validate supported profiles to reduce **token confusion**. Never check only signature and read `sub`, nor rely solely on `typ` to skip issuer/audience/validity checks.

## 8. Opaque Tokens and Introspection Across Gateway/Backend

An opaque access token cannot be parsed for `aud` via Base64URL decoding. Gateway or backend can use **OAuth 2.0 Token Introspection (RFC 7662)** over a trusted channel:

~~~json
{
  "active": true,
  "iss": "https://login.example.test",
  "sub": "user:an",
  "aud": ["orders-api"],
  "client_id": "sales-web",
  "scope": "orders:read",
  "exp": 1800000900
}
~~~

The core conditions remain unchanged: trusted AS, active token, audience/purpose targeting the API, scope, and object permissions. **The gateway calling introspection does not alter the token itself**. An AS may scope introspection responses to the calling resource server, yet the API should not assume that without an explicit guaranteed contract.

If the response lacks `aud` or a trusted equivalent binding, the backend must know which resource the AS and system controls **actually bind the token to**. When unable to prove the token targets itself, **fail closed**. Introspection caches should have an appropriate lifetime since token or permission revocation can happen before cache expiry.

## 9. With mTLS and DPoP, Proxies Can Break Token Binding

Audience does not change across a proxy, yet **sender proof** (proof of possession) can be affected by how the proxy terminates connections or rewrites URLs.

### Certificate-Bound Access Tokens (mTLS)

For tokens bound to a client certificate, the resource server must verify the appropriate binding against the certificate used in the corresponding flow. If a gateway terminates mTLS from the client and opens a separate mTLS connection to the backend with the **gateway's own certificate**, the backend cannot simply treat the inner-hop certificate as the original client's certificate. An architecture checking token/binding at the proper point or an internal attestation trusted by the backend is needed.

### DPoP

DPoP can bind an access token to a client key and use a proof containing attributes such as HTTP method and target URI. If a proxy **changes path, host, or scheme**, the backend must understand the exact **external URI** per trust contract to verify the proof, or the gateway checks DPoP and creates a separate downstream credential. Never take client-sent `X-Forwarded-*` headers as the authenticated URI; use only values normalized and protected by a trusted proxy.

**Takeaway:** "Proxies do not change `aud`" does not mean proxies are invisible to all token protections. JWT signature, audience, scope, and sender constraints are **independent conditions**, each needing verification at the proper trust boundary.

## 10. Validating Audience and Permissions at the Backend: Java/Spring Example

In Spring Security 6.x, JWT resource servers typically verify signature, issuer, and timestamps per config, yet **never assume audience is automatically checked for the exact API without configuring a validator**.

Example configuration for Order API:

~~~java
@Configuration
public class OrderApiSecurityConfig {
    @Bean
    JwtDecoder jwtDecoder(
            @Value("${security.oauth2.issuer}") String issuer,
            @Value("${security.oauth2.jwks-uri}") String trustedJwksUri) {

        // Use only a JWKS URI configured from a trusted source.
        NimbusJwtDecoder decoder =
            NimbusJwtDecoder.withJwkSetUri(trustedJwksUri).build();

        OAuth2TokenValidator<Jwt> issuerAndTime =
            JwtValidators.createDefaultWithIssuer(issuer);

        OAuth2TokenValidator<Jwt> targetAudience = jwt ->
            jwt.getAudience().contains("orders-api")
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                    new OAuth2Error("invalid_token",
                        "Token is not intended for orders-api", null));

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                issuerAndTime, targetAudience));
        return decoder;
    }

    @Bean
    SecurityFilterChain apiSecurityFilterChain(HttpSecurity http)
            throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .anyRequest().denyAll()
        );
        http.oauth2ResourceServer(oauth2 ->
            oauth2.jwt(Customizer.withDefaults()));
        return http.build();
    }
}
~~~

This snippet is only an **illustrative skeleton**: imports/dependencies, trusted algorithm/JWK settings, token profile/type checks, web protections, and service-level business authorization are still needed. `SCOPE_orders:read` assumes Spring Security's common scope mapping; mappings can be customized. For APIs using opaque tokens, use appropriate introspection mechanisms instead of a JWT decoder.

**Key point:** `orders-api` is a configuration constant **agreed upon by the AS and Order API**. Never use `request.getServerName()`, the `Host` header, or container hostnames as the expected audience. In another deployment, audience may be a resource URI, yet must likewise be explicitly configured.

### Checking Object-Level Permissions Further

~~~text
function getOrder(request, id):
    ctx = verifiedAccessTokenContext(
        issuer = "https://login.example.test",
        audience = "orders-api"
    )
    if ctx.invalid:
        return HTTP_401
    if not ctx.scopes.containsExactly("orders:read"):
        return HTTP_403

    order = repository.findWithinTenant(id, ctx.verifiedTenant)
    if order == null:
        return HTTP_404
    if not policy.mayReadOrder(ctx.subject, ctx.clientOrActor, order):
        return HTTP_403_or_404_by_policy

    return HTTP_200_with_allowed_fields
~~~

`verifiedTenant` and `clientOrActor` are **context verified per token contract/authority source**, not mandatory built-in claims in every access token. The resource server must enforce resource authorization itself even when the token was already checked by a gateway.

## 11. Common Architectural Mistakes

| Mistake | What Can Happen | Fix |
|---|---|---|
| Gateway rewrites `Host`, so backend changes expected `aud` to match new host | Valid tokens get rejected or dev team removes audience checks to "make it work" | Use logical audience from trusted configuration |
| Gateway accepts `aud=gateway-api` and relays to every backend | Backends mistakenly accept tokens not meant for them | Design gateway endpoints as RS and use separate downstream credentials, or issue backend-specific tokens |
| Backend skips audience because gateway checked signature | Valid token for API A can be used at API B | Check per boundary and contract; prevent direct bypass calls |
| Gateway edits payload `aud` and keeps old signature | Invalid JWT | Never edit signed JWTs; issue a new token properly if needed |
| Gateway re-signs new token itself and grants all scopes | Privilege escalation, loss of issuer/actor control | Trusted AS/issuer must enforce grant, delegation, downscoping |
| Trusting `X-User-Id` and `X-Tenant-Id` from client | Spoofing principals and crossing tenants | Strip external headers; pass verified context over protected channel |
| Using OIDC ID token as access token at gateway | Token confusion, wrong audience and purpose | Verify token profile and use proper access token/credential |
| Accepting arbitrary multiple audiences without checking scope | Expands token usability surface and escalates privilege | Restrict audience/scope and check object-level authorization |
| Forwarding mTLS/DPoP-bound tokens without validating proper proof at next hop | Sender constraint bypassed or always fails | Define proof verification point, canonical URL/cert, and downstream credential |
| Gateway caches introspection too long | Revoked tokens remain treated as active | Policy-bound TTL/cache; check revocation/status as needed |

A prominent risk is **confused deputy**: an API or gateway with broad privileges is tricked by a less-privileged client into performing unauthorized actions. Audience is one boundary, yet must combine with **scope, subject/client/actor, and object-level permissions** to avoid services becoming abused deputies.

## 12. Test Matrix for Proxies and Gateways

Suppose the system is:

~~~text
Public ingress: https://api.example.test
Gateway:        gateway-prod
Order API:      orders-api   (backend orders-service:8080)
Payment API:    payment-api  (backend payments-service:8080)
Issuer:         https://login.example.test
~~~

Each test below should run both through the gateway and through **every backend entry path permitted to exist**; if backends must not be called directly, verify direct entry is genuinely blocked.

| Scenario | Condition | Expectation |
|---|---|---|
| **Normal route rewrite** | Token `aud=orders-api`, public request to `/orders/42` with different backend host | Order API processes if token, scope, and object permissions hold |
| **Token for another API** | Token `aud=payment-api` sent to Order API | **401 / invalid_token**, never passed because of shared issuer |
| **Gateway token** | Token `aud=gateway-api` relayed raw to backend expecting `orders-api` | Backend **rejects** unless contracted to accept this token |
| **Intentional multi-audience** | Token `aud=["orders-api","payment-api"]` | Each API considers accepting only if profile/policy allows, then checks scope & permissions |
| **Lookalike audience** | `aud=orders-api-v2` when expected is `orders-api` | **Reject**, no prefix matching |
| **Missing `aud` or wrong type** | JWT access token under profile requiring audience | **Reject** |
| **Unknown issuer or tampered signature** | Payload has `aud=orders-api` yet untrusted | **Reject** before using claims for authorization |
| **OIDC ID token** | `aud=sales-web`, used as bearer at Order API | **Reject** for wrong purpose/token profile |
| **Valid token exchange** | Gateway gets new token from AS with `aud=orders-api`, reduced scope | Order API checks new token and resource permissions |
| **Token exchange requesting elevated scope** | Gateway requests scope beyond client/subject rights | AS must **reject** or cap per policy; never auto-escalate |
| **Spoofed headers** | Client sends `X-User-Id: admin` and `X-Forwarded-Host` | Must not alter principal, audience, or permissions |
| **Revoked opaque token** | Introspection returns `active=false` | **Reject** at responsible verification hop |
| **Wrong object permissions** | Valid `aud=orders-api` and `scope=orders:read` yet order in another tenant | **403 or 404**; leak no data |
| **Bypassing gateway** | Client calls backend directly via internal port | Access denied if direct path disallowed; backend still checks policy |
| **Wrong DPoP/mTLS context** | Proxy alters URL/cert without valid proof verification mechanism | **Reject** or handle via proper binding design; never drop proof checks |

### Scenario Exercise

The AS issues a token:

~~~json
{
  "iss": "https://login.example.test",
  "sub": "user:an",
  "aud": "report-api",
  "scope": "orders:read",
  "exp": 1800000900
}
~~~

Client calls `https://api.example.test/reports/daily`. The gateway routes the token to **Report API**. Then Report API sends the original token as-is to **Order API** via `http://orders-service:8080`.

**Question 1:** Does the gateway cause `aud` to automatically change to `orders-api` after routing?

**Answer:** No. The token's audience remains `report-api`; HTTP path rewriting does not modify token contents.

**Question 2:** Should Order API accept it because the token has `scope=orders:read` and the right issuer?

**Answer:** No. The token **is not intended for Order API**. Scope does not replace audience. Order API must reject wrong-audience tokens.

**Question 3:** How can Report API read orders legitimately while preserving delegation?

**Answer:** Report API can request a **downstream token for `orders-api`** from the AS via a supported mechanism, such as token exchange, with scope and subject/actor permitted by the AS. Order API verifies the new token, then still checks An's permissions on each order. Another option is using **service credentials and a service policy** if the operation is permitted under service identity, without pretending it acts on An's behalf.

**Question 4:** If the gateway attaches `X-User-Id: user:an` to the request to Order API, is that enough?

**Answer:** Not enough. The backend must trust the **origin, integrity, and authority to use that context**, strip spoofed client headers, and enforce object permissions; merely forwarding a proxy header does not create secure delegation.

## 13. Pre-Deployment Design Checklist

1. **Which resource server accepts tokens at each hop?** Is the gateway the RS, the backend the RS, or both?
2. **What is the audience identifier?** Is it a URI or logical ID defined by the AS? Does each service have a validator from trusted configuration?
3. **Does the proxy relay tokens or terminate external tokens?** Is the contract for downstream context explicit and protected?
4. **Did you avoid dynamically changing expected audience from `Host`, `X-Forwarded-Host`, or container hostnames?** Use trusted routing info only for appropriate purposes.
5. **Did you distinguish re-issuance/token exchange from modifying JWTs?** New tokens must be issued by a trusted issuer under policies preventing unintended privilege escalation.
6. **Are token profiles and exact audiences checked?** Distinguish JWT/opaque, access/ID/refresh tokens, issuer, `exp`, `scope`, actor/client.
7. **Does the backend check business permissions?** Are scope, tenant, owner, role, and object state enforced at proper boundaries?
8. **Are internal entry paths protected?** mTLS/service identity, internal assertion verification, anti-header-spoofing, and blocking gateway bypasses?
9. **What if a token is stolen or revoked?** Are TTL, introspection cache, downscoping, sender binding, and safe logging sufficient?
10. **Have you tested both through the proxy and direct entry paths?** Test valid-signature/wrong-audience tokens, route rewrites, multi-aud, delegation, DPoP/mTLS, and wrong-tenant data.

**Key takeaway:** **Proxies/gateways do not automatically alter an access token's `aud` when routing requests.** If a different audience is needed at the backend, there must be a **new token/credential per trust contract**, such as one issued by the Authorization Server after token exchange. Resource servers must never skip audience checks merely because traffic travels over an internal network; meanwhile, a right audience is only **one condition**—issuer, validity, scope, and permissions on specific resources must still be verified.

### Reference Standards

- **RFC 7519 — JSON Web Token (JWT):** `aud` claim and JWT recipient validation requirements.
- **RFC 6749 — OAuth 2.0 Authorization Framework:** AS, RS, client, and grant roles.
- **RFC 6750 — Bearer Token Usage:** presenting bearer tokens and handling invalid tokens.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** specifying target resources when requesting tokens.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** claims and rules for JWT access token profiles.
- **RFC 7662 — OAuth 2.0 Token Introspection:** checking validity and context of opaque tokens.
- **RFC 8693 — OAuth 2.0 Token Exchange:** requesting new tokens for downstream resources/audiences.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** binding tokens to keys and HTTP proofs.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** binding tokens to certificates.
- **OpenID Connect Core 1.0:** ID tokens intended for clients, distinct from resource server access tokens.
