# Hybrid Token Models

In an OAuth 2.0 system, **opaque access tokens** and **JWT access tokens** address the same need: representing resource access permissions granted to a client. The primary difference lies in **how the Resource Server verifies the token**. With opaque tokens, the API typically looks up status and metadata at the Authorization Server via **introspection**; with self-contained JWTs, the API typically checks the signature and claims locally.

In practice, many platforms do not use a single token type for every application. They may use **opaque tokens at the outer boundary** for centralized revocation control, then use **short-lived JWTs with dedicated audiences** between internal services; or use JWTs for high-load APIs and opaque tokens for business workflows needing strict revocation. This organization is called a **hybrid model**.

A hybrid model can leverage the strengths of both token types, yet is only secure when clearly defining **who issues**, **who verifies**, **which resource a token is for**, **which permissions are forwarded**, and **when revocation status takes effect**. Changing token formats does not automatically create extra security or performance.

## 1. Master the boundaries before combining

### 1.1. Two access token representations

| Criterion | Opaque access token | Self-contained JWT access token |
|---|---|---|
| Appearance | Reference string not directly exposing claims | Structured token, usually three dot-separated Base64URL parts if JWS compact |
| Source of validity info | Usually the Authorization Server via introspection | Signature, claims, and verification policies at the Resource Server |
| Early revocation | Can be reflected on the next state lookup; affected by caching | Usually requires additional central state/denylist or waiting for token expiration |
| Per-request latency | May incur a network call on cache miss | Usually avoids calling the Authorization Server if verification keys are available |
| Metadata exposed in token string | Usually does not directly disclose claims | Signed JWT payload is **not encrypted by default** and can be read |
| Operational dependencies | Introspection, state data, and caching | Signing key/JWKS distribution, claim checks, key rotation, and revocation |

This compares **common deployment patterns**, not mandatory limits of the formats. JWTs can also be introspected; opaque tokens can be verified through an internal lookup store. **“Opaque” does not mean “encrypted”**, and **“JWT” does not mean “always secure and needing no lookup”**.

Access tokens, refresh tokens, and ID tokens serve different functions. An **ID token** under OpenID Connect represents authentication information for the client and **must not be used instead of an access token to call APIs**. Refresh tokens belong to the refresh flow at the token endpoint, not the token type accepted by APIs. This lesson focuses on **hybrid models for access tokens**.

### 1.2. Four mandatory verification questions

Regardless of whether the token is opaque or JWT, the Resource Server must answer:

1. **Is the issuing source trustworthy?** For JWT, verify signature from the configured issuer; for opaque, trust only introspection responses from a valid Authorization Server.
2. **Is the token still valid?** Check `exp` and relevant claims for JWT; check `active` and appropriate time bounds for introspection. Permission changes/revocations may require additional state checks.
3. **Is the token intended for this API?** Check `aud`/resource indicator; a token issued for API A must not be accepted by default at API B.
4. **Does the token have sufficient permissions for the specific operation and resource?** Check `scope` and business policies such as data ownership, organizational roles, or transaction conditions.

An API that only checks `active: true` or a valid JWT signature while skipping audience/scope can still grant unauthorized access. This error is especially dangerous when an architecture has **multiple token types and multiple Resource Servers**.

## 2. Three common hybrid architectures

### 2.1. Pattern A: opaque at the edge, short-lived JWT in the internal network

The client receives an **opaque access token** from the Authorization Server. When the client calls the API Gateway, the gateway introspects the token, checks basic permissions, and then obtains or generates an **internal JWT with a short lifetime and restricted audience** through an authorized issuance mechanism. Downstream services verify the JWT using trusted keys, avoiding re-introspecting the external token at every hop.

```mermaid
flowchart LR
    C[Client] -->|Opaque token| G[API Gateway]
    G -->|Introspection| A[Authorization Server]
    A -->|active, scope, aud, exp| G
    G -->|Đổi/cấp token đã được ủy quyền| T[Token Service]
    T -->|JWT nội bộ, hạn ngắn| G
    G -->|JWT aud=Orders| O[Orders Service]
    G -->|JWT aud=Payments| P[Payments Service]
    O -->|JWKS tin cậy| K[Khóa xác minh]
    P -->|JWKS tin cậy| K
```

The diagram shows possible processing branches. Tokens issued for Orders and tokens issued for Payments must have **separate** matching audiences/scopes; the gateway should not obtain one broad-permission JWT and pass it to every service.

**Pros:** clients do not see internal claims; opaque tokens can be revoked at the edge; downstream services verify JWTs locally, reducing introspection calls and inter-service network cost.

**Trade-off:** the gateway or token service becomes a critical trust boundary. If the gateway is permitted to issue JWTs without checking the original token or restricting permissions, every service trusting those JWTs can be affected. The gateway may issue tokens only when authorized to do so, or must use a **trusted Authorization Server/token service** to perform token exchange.

### 2.2. Pattern B: choosing access token type per Resource Server

The Authorization Server supports issuing tokens according to each API's requirements and policies:

- **Opaque tokens** for payment, administrative, or sensitive data-processing APIs requiring fast revocation status and centralized control.
- **JWT access tokens** for low-sensitivity read APIs, high traffic, or multi-region operation where local verification cuts latency.

```mermaid
flowchart TD
    C[Client] --> A[Authorization Server]
    A -->|Opaque token: aud=Payments| C
    A -->|JWT: aud=Catalog| C
    C -->|Opaque token| P[Payments API]
    C -->|JWT| K[Catalog API]
    P -->|Introspection| A
    K -->|Xác minh chữ ký + claims| J[JWKS được tin cậy]
```

**Pros:** matches each API's exact security and performance needs. APIs do not have to bear extra mechanisms they do not need.

**Risks:** clients and APIs must clearly understand which token type is accepted. Do not design an API to arbitrarily try every format, e.g., “if JWT verification fails, fall back to introspection at another issuer”; this can cause **token confusion** or mistakenly accept tokens belonging to unrelated resources.

Each Resource Server should have explicit trust configuration: permitted issuers, accepted audiences, verification method, valid JWT algorithm set, or corresponding introspection endpoint. Clients should request the exact resource/audience within their grant, instead of reusing one access token across every API.

### 2.3. Pattern C: JWT for local verification, state lookup when needed

The Resource Server verifies JWT signatures and claims locally; for high-risk actions or fast revocation requirements, the API also queries **session/token status** at the Authorization Server, via supported introspection or a defined state mechanism.

Example: reading a product catalog verifies only the JWT, whereas transferring money requires an active-status check right before the transaction.

**Pros:** most traffic enjoys low latency while sensitive actions are protected by fresh state checks.

**Limitations:** signature checks only prove the token was signed by a trusted issuer and claims were unaltered; **they do not prove access rights have not been revoked**. The API must explicitly specify which endpoints require state lookup. If the lookup fails, an action requiring lookup must not silently fall back to “signature only” mode unless permitted by policy.

## 3. Detailed design of the external opaque, internal JWT pattern

Pattern A is frequently chosen in microservices. Suppose an e-commerce application has `Gateway`, `Orders Service`, and `Payments Service`. The client receives opaque token `AT-EXT` with `orders:read` permission for the public API gateway. It does not need to know about the system's internal JWTs.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as API Gateway
    participant A as Authorization Server
    participant S as Token Service / Exchange
    participant O as Orders Service
    C->>G: GET /orders + Bearer AT-EXT
    G->>A: Introspect AT-EXT (client authentication)
    A-->>G: active=true, scope=orders:read, aud=public-api, exp=...
    G->>G: Kiểm tra trạng thái, audience, scope và giới hạn phiên
    G->>S: Yêu cầu token cho Orders Service
    S->>S: Kiểm tra quyền trao đổi và giảm scope/audience
    S-->>G: JWT-ORDERS (scope=orders:read, aud=orders-api, TTL ngắn)
    G->>O: GET /orders + Bearer JWT-ORDERS
    O->>O: Xác minh chữ ký, iss, aud, exp, scope, quyền tài nguyên
    O-->>G: 200 OK
    G-->>C: 200 OK
```

In this design, the gateway **does not automatically turn an opaque string into a JWT**. Issuing an internal token is a new authorization operation across a trust boundary. The Token Service must verify the gateway is permitted to request that token type and ensure the issued token carries no permissions exceeding those approved by policy.

### 3.1. Security layers at the Gateway

The Gateway needs to perform the following steps before forwarding requests:

1. **Intake:** extract the access token only from the designated location, usually `Authorization: Bearer`; do not take tokens from query strings.
2. **Source verification:** call introspection over TLS, authenticate the Gateway with the Authorization Server, and trust only the configured endpoint.
3. **Validity check:** require `active` to be boolean `true`, check `exp` if present, and check status matching revocation policy.
4. **Target check:** confirm `aud` contains the exact public resource the gateway represents and `scope` satisfies the API route.
5. **Downscoping during delegation:** select the specific downstream service, minimal scope, and target audience when requesting an internal JWT.
6. **Prevent internal info spoofing:** strip any client-injected identity headers (`X-User-Id`, `X-Internal-Role` if present), setting identity info only after authentication.
7. **Protect internal channels:** use mTLS or an appropriate service identity mechanism; downstream services must not expose paths accepting public requests directly bypassing the gateway.

A gateway that verifies opaque tokens properly yet accepts a client-set `X-User-Id` can still cause severe vulnerabilities. Self-asserted headers are untrusted data and do not replace internal JWTs issued by a valid issuer.

### 3.2. Security layers at the downstream service

`Orders Service` must verify received JWTs itself, rather than merely trusting that “the request surely came through the Gateway”:

- **Signature:** use an explicitly allowed algorithm; fetch verification keys from a trusted issuer. Do not accept `alg: none` or fetch keys from arbitrary URLs inside the JWT header.
- **Issuer (`iss`):** matches the exact configured internal issuer.
- **Audience (`aud`):** targets `Orders Service` specifically, not merely `public-api` or `payments-api`.
- **Expiration (`exp`, `nbf` if present):** valid within a small, controlled clock skew.
- **Permission claims:** scope matching the endpoint; continue checking permissions on the specific order record or tenant being accessed.
- **Token type:** when using a JWT access token profile, check type markers such as `typ: at+jwt` per contract to avoid confusing ID tokens or JWTs serving other purposes.

If the internal JWT expires while the external opaque token remains valid, the gateway may request a new internal JWT **after re-checking conditions**. If the opaque token has been revoked, the gateway must reject as soon as revocation state is reflected per cache policy.

## 4. Token exchange: delegating permissions properly

OAuth 2.0 Token Exchange (RFC 8693) provides a standard mechanism for an authorized component to request another token based on an existing token. In the external opaque, internal JWT pattern, the gateway can send the opaque access token as the **subject token** to request an access token tailored to an internal service.

Illustrative request example (`<...>` values are placeholders only):

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <gateway-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:token-exchange&subject_token=<opaque-access-token>&subject_token_type=urn:ietf:params:oauth:token-type:access_token&requested_token_type=urn:ietf:params:oauth:token-type:access_token&resource=https%3A%2F%2Forders.internal.example&scope=orders%3Aread
```

Example response when the system **is configured to return a JWT access token** for `Orders Service`:

```json
{
  "access_token": "<signed-internal-jwt>",
  "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
  "token_type": "Bearer",
  "expires_in": 120,
  "scope": "orders:read"
}
```

The `issued_token_type` value describes the **OAuth token type issued**, not proof on its own that the token is formatted as a JWT. Issuing a JWT or opaque token is a decision of the Authorization Server and its contract with the Resource Server. `expires_in=120` here is only an example of a short lifetime, not a mandatory standard figure.

An internal JWT might carry the following **illustrative payload** (signature and header omitted for readability):

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "https://orders.internal.example",
  "client_id": "web-client",
  "scope": "orders:read",
  "iat": 1796400000,
  "exp": 1796400120,
  "jti": "token-id-unique"
}
```

The example above is only to illustrate **expected claims**, not a real JWT or values allowed to be trusted before signature verification. The Authorization Server must define how to convey subject, client, and **delegation** or **impersonation** when appropriate; one should not arbitrarily put a user's `sub` into every machine token with ambiguous semantics. If using the actor claim (`act`) to represent an actor chain, exact service verification policies and contracts must be enforced.

Key constraints during exchange:

| Constraint | Illustration | Why it is needed |
|---|---|---|
| Client permitted to exchange | Only authenticated Gateway may request internal tokens | Blocks external clients from minting tokens with internal privileges |
| Valid subject token | Active opaque token, issued by appropriate AS | Prevents forwarding expired/revoked tokens |
| Explicit audience | `orders.internal.example` | Prevents the JWT from being used at Payments or other APIs |
| Scope does not escalate | `orders:read`, never adding `orders:write` | Prevents privilege escalation during token translation |
| Bounded lifetime | Internal JWT 1–2 minutes per example policy | Narrows the impact window when the original token loses validity |
| Context binding | Consistent tenant, subject, client, and delegation model | Avoids subject confusion or cross-tenant access |

If the external access token is bound to its holder using **DPoP or mTLS**, the gateway must not assume it can transfer that binding intact into the new token. Token exchange, holder-of-key/sender constraint, and service authentication require specific policies; converting into an uncontrolled bearer JWT can strip the original token's protective properties.

## 5. Interaction of scope, audience, and authorization policy

A hybrid model must distinguish **token authentication** from **resource authorization**. Suppose the external token is issued for `public-orders-api`, has `orders:read`, and accesses only data of tenant `tenant-A`. The Gateway wants to call `Orders Service` to read an order.

| Field/attribute | External (opaque) | Internal (JWT) | Forwarding rule |
|---|---|---|---|
| `iss` | Determined via trusted AS introspection | `https://auth.example.test` | Only configured issuers may issue internal tokens |
| `sub` | Subject info from AS | Subject permitted for downstream | Preserve exact subject and delegation semantics |
| `aud` | `public-orders-api` | `orders-service` | Narrow down to target internal API; do not copy broadly |
| `scope` | `orders:read` | `orders:read` or lower privilege | Never auto-increase scope beyond grant/policy |
| `tenant` | Info verified by AS/policy | Include only trusted tenant claims | Resource Server still verifies order access belongs to tenant |
| `exp` | Original access token expiration | Short and controlled expiration | Never let internal tokens outlive desired permission window |

In the example, `GET /orders/123` succeeds only when the JWT is valid **and** `Orders Service` confirms order 123 belongs to the tenant the user is permitted to access. If the internal token has `scope=orders:read` yet the tenant is wrong, it must be rejected. **Scope does not replace authorization on specific data.**

Choosing audience when issuing internal tokens must follow an explicit policy. In OAuth 2.0, the `resource` parameter of RFC 8707 helps specify the targeted Resource Server. Do not use a single `aud=*` JWT across the whole network to save configuration effort, as doing so raises the risk of tokens being forwarded to unintended APIs.

## 6. Token revocation, caching, and effectivity latency

### 6.1. Two revocation windows in the Gateway pattern

The external opaque, internal JWT pattern has two timings to observe:

1. **Gateway recognizing original token revocation:** depends on when the Authorization Server updates state and the **TTL of the introspection cache**. While the gateway still caches `active: true`, new requests may still pass the gate.
2. **Already-issued internal JWTs expiring:** JWTs are usually verified locally. Without a dedicated revocation mechanism, an already-issued JWT may continue being accepted until `exp`, even if the original token was just revoked.

Illustrative example parameters:

```text
TTL cache introspection tại Gateway: tối đa 15 giây
Thời hạn JWT nội bộ:              tối đa 60 giây
Opaque token gốc bị thu hồi:      lúc 10:00:00
```

After the AS revokes the original token, new requests may still pass the Gateway while the positive cache has not expired. Already-issued internal JWTs can also survive independently until expiration. Therefore, **system-wide invalidation delay depends on both caching and already-issued JWTs**, plus the possibility of JWT reuse while still valid. One must not interpret the gateway's 15-second TTL alone as a commitment that “every service stops accepting permissions within 15 seconds”.

To meet stricter revocation requirements, one can combine:

- Reducing introspection cache TTL, especially on sensitive endpoints; TTL must not exceed remaining valid lifetime of the original token.
- Using **short-lived** internal JWTs with narrow audiences and issuing no new ones if the original token status is no longer valid.
- Providing proactive cache invalidation or denylist/session status for internal JWTs when required by policy.
- Requiring fresh state checks right before executing sensitive actions, e.g., payment approval.
- Restricting network paths and entities allowed to use internal JWTs, preventing external clients from reusing them.

Cache policy should bound TTL using the mental formula:

```text
ttl_cache_hop_le = min(ttl_chinh_sach, max(0, exp_token_goc - now))
```

If introspection does not return `exp`, the system needs its own sufficiently tight maximum cache lifetime. Caches should be keyed by token hash and trust context such as issuer/audience; never write raw tokens to logs. Timeouts, `5xx`, or network errors do not equal `active: false` and should not be negatively cached as a conclusion that the token was revoked.

### 6.2. Do not confuse refresh token revocation with access tokens

A client may hold a **refresh token** to request new access tokens. Revoking a refresh token mainly prevents issuing subsequent access tokens, yet **already-issued access tokens** may remain valid until expiration or until an access-token revocation policy takes effect. In a hybrid model, the system also needs to handle already-issued internal JWTs.

Therefore, if the product requires “log out all devices” or near-immediate account lockout, the design must explicitly specify policies for **grants/refresh tokens, opaque access tokens, introspection caches, and internal JWTs**.

## 7. Error handling and fault tolerance across layers

Combining opaque/JWT usually increases the number of components on the request path. The crucial rule is that **each layer must know the minimum conditions to accept a token** and behave safely if unable to verify.

| Incident | Risk | Appropriate handling |
|---|---|---|
| Introspection at Gateway times out | Unknown whether opaque token is valid | Use unexpired positive cache if permitted; lacking evidence, fail closed, optionally return `503` |
| Introspection returns `active: false` | Original token is not accepted | Reject (`401` for invalid bearer token) and do not exchange |
| Token Service fails to issue JWT | Cannot call downstream under current model | Do not forge a JWT or forward opaque token to an unsupported service; return appropriate service error |
| JWKS not updated after key rotation | Service cannot verify new JWTs | Refresh JWKS from trusted source per policy; do not skip signature checking |
| Internal JWT expired | No longer authorized to use issued token | Reject JWT; gateway can obtain a new token after re-checking conditions |
| JWT valid signature, wrong `aud`/`iss` | Token belongs to another source/target | Reject immediately; do not arbitrarily try switching issuers |
| Insufficient scope | Token lacks permission for operation | Return `403` or contract error code; do not auto-add scope |
| Token replayed | Credential copied or forwarded | Enforce audience limits, expiration, sender constraint if any, and anomaly detection |

### 7.1. Fail-closed principle

Suppose the gateway cannot reach the Authorization Server. If an opaque token has never been verified, **validity cannot be inferred** merely because it looks well-formed or appeared in an earlier request. Likewise, `Orders Service` must not skip signature checks when JWKS fails or it receives a JWT with an unknown key.

Components should use reasonable timeouts, bounded retries, circuit breakers, policy-bounded caching, and error-rate monitoring. Availability during identity-system outages depends on the chosen cache/TTL model; **raising availability by defaulting to trusting unverified credentials breaks the security boundary**.

### 7.2. Signing keys and JWKS rotation

If using internal JWTs, signing-key management is a core component:

- The issuer manages private keys securely, restricts signing permissions, and rotates keys on schedule and during incidents.
- Resource Servers fetch public keys/JWKS from the **configured issuer address**, cache under control, and support key transitions within an appropriate window.
- `kid` in a JWT is a **key-selection hint** from the trusted key set; never use arbitrary `kid`, `jku`, or `x5u` in a token to fetch keys from an attacker-specified location.
- Resource Servers maintain an algorithm allowlist matching the issuer; never accept unexpected algs or share an issuer's signing keys outside its trust scope.
- Monitor signature errors during key rotation to distinguish configuration issues from signs of forged tokens.

Fast local verification is meaningful only when key management and claims are consistently configured across all services.

## 8. Choosing a model based on real requirements

| Product/technical need | Model to consider | What to trade off or check |
|---|---|---|
| Many microservices, clients must not see internal claims | Opaque at Gateway → short-lived internal JWT | Protect Gateway/Token Service and permission-exchange boundaries |
| Payment API needing fast session lockout | Opaque + introspection at sensitive APIs or JWT with state check | Network latency, cache TTL, guaranteed revocation effectivity |
| High-QPS read API operating across multiple regions | Local JWT with short TTL | JWKS updates, audience limits, and revocation mechanism when needed |
| One platform serving many client and API types | Issue per audience/Resource Server | Define token contract and prevent token confusion |
| Reduce direct dependency on Authorization Server in internal network | Short-lived internal JWT after trusted verification point | Issued JWTs may remain valid after original token revocation |
| Need per-transaction access auditing | Token verification + business checks and auditing at API | Introspection logs do not reflect all requests when caching is used |

Do not choose hybrid merely because it lets you use both technologies. Every token translation and every new verification mode increases the number of policies, keys, caches, and failure sources to operate. If a small system has only a few APIs and one uniform revocation requirement, **opaque + introspection** may suffice; if centralized per-request state checks are unnecessary, **locally verified JWT** may also fit.

## 9. Practical scenario: Catalog API and Payments API

A retail application provides two functional groups:

- `Catalog API`: reads product data with high traffic; permissions change infrequently.
- `Payments API`: creates high-risk payment orders, needing verification of session state and current permissions.

The design team chooses **Pattern B**: the Authorization Server issues JWTs with audience `catalog-api` for `catalog:read` permission; it issues opaque tokens with audience `payments-api` for `payments:create` permission.

| Scenario | Handling API | Expected outcome |
|---|---|---|
| Client sends JWT `aud=catalog-api`, `scope=catalog:read` | Catalog API | Verify signature/claims and permissions; may return data |
| Client sends Catalog JWT to Payments API | Payments API | Reject due to wrong audience and/or wrong token type per contract |
| Client sends active Payments opaque token | Payments API | Introspect, check `payments:create`, audience, and transaction conditions |
| Administrator revokes payment permission | Payments API | Reject on fresh state check; may lag within cache TTL |
| Authorization Server temporarily down, Catalog has valid JWKS | Catalog API | Unexpired JWT can continue being checked locally |
| Authorization Server temporarily down, Payments lacks valid cache | Payments API | Cannot verify opaque token; fail closed and handle service error |

The two APIs are optimized differently, yet **neither API may skip audience or scope**. This distinguishes an intentional hybrid architecture from accepting tokens indiscriminately.

## 10. Implementation and operations checklist

### Trust design

1. Clearly define **Resource Servers** and allowed `aud`, token types each API accepts, valid issuers, and subjects permitted to request tokens.
2. Every JWT must have its signature, issuer, audience, expiration, token type, scope, and corresponding business permissions verified.
3. Every opaque token must be verified via a trusted state source; enforce `active`, audience, scope, expiration, and business permissions per policy.
4. If token exchange is used, allow only the right clients and targets, preserve subject/delegation semantics, do not escalate permissions, and bound internal JWT lifetimes.
5. Prevent clients from injecting trusted identity info via headers; block unauthorized direct calls to internal APIs.

### Revocation and fault tolerance

6. Define target revocation times, accounting for introspection caches, already-issued internal tokens, and session-handling mechanisms.
7. Use bounded cache TTLs, distinguish invalid tokens from verification failures, and do not auto-extend token lifetimes during outages.
8. Design timeouts, bounded retries, circuit breakers, rate limiting, and scaling for the Authorization Server/Token Service as needed.
9. Manage JWKS key rotation with pinned issuers, allowed algorithms, and key-compromise response procedures.

### Data protection and monitoring

10. Keep raw tokens out of URLs/logs/telemetry; use TLS on every hop and protect bearer tokens in clients, gateways, and services.
11. Monitor introspection failures, token exchange failures, cache hits/misses, latency, rejected tokens, signature/JWKS errors, and revocation effectivity delay.
12. Record audits at business endpoints, because logs at the Authorization Server miss requests when the Gateway/Resource Server caches.

## 11. Misconceptions to avoid

**“When converting opaque to JWT, the new JWT automatically inherits the original token's revocation mechanism.”** Incorrect. Self-contained JWTs are typically accepted until `exp` unless extra state checks, denylists, or other binding mechanisms are added. Revocation latency must be modeled for both token types.

**“An internal JWT that passed the Gateway does not need downstream verification.”** Incorrect. Downstream services still must verify issuer, signature, audience, expiration, scope, and access permissions; otherwise, another internal access path could bypass the gateway.

**“With a valid signature, a JWT works at every microservice.”** Incorrect. Audience determines which resource the token targets, while scope and business policy determine allowed operations.

**“Introspection is only for opaque tokens.”** Not entirely true. RFC 7662 defines a token status-checking endpoint; an Authorization Server can support introspection for JWTs. Usage must follow the service contract.

**“The Gateway can edit the JWT payload to add permissions and re-sign with any key.”** Incorrect. Internal tokens are trusted only when issued by an authorized issuer and token permissions obey policy. Minting JWTs outside the trust boundary can turn the gateway into an unauthorized privilege grantor.

**“A hybrid system must have exactly one verification endpoint for all cases.”** Incorrect. An architecture may use local verification for JWTs, introspection for opaque tokens, and extra state checks for sensitive operations; what matters is that **each API's verification contract is explicit and testable**.

## 12. Conclusion

**Hybrid opaque token and JWT models** enable OAuth 2.0 designs balancing goals: centralized state control and fast revocation where needed, low-latency local verification where appropriate, while limiting metadata exposure at external boundaries. Three typical implementations are **opaque at the Gateway exchanged for internal JWTs**, **issuing different token types per API**, and **local JWT combined with state lookup for high-risk actions**.

The model's value does not come from using two formats simultaneously, but from the ability to accurately define and enforce **trust boundaries, issuers, audiences, scopes, lifetimes, and revocation policies**. Caching, token exchange, signing keys, and error handling must be treated as part of the security mechanism from the start.

**Standard references:** RFC 6749 (OAuth 2.0), RFC 6750 (Bearer Token Usage), RFC 7009 (Token Revocation), RFC 7662 (Token Introspection), RFC 8693 (OAuth 2.0 Token Exchange), RFC 8707 (Resource Indicators), RFC 9068 (JWT Profile for Access Tokens), RFC 9449 (DPoP), and RFC 9700 (OAuth 2.0 Security Best Current Practice).
