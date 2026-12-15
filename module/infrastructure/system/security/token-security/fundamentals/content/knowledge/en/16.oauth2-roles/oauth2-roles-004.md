# Resource server role

A retail application signed a user in via OpenID Connect (OIDC) and received an access token from the authorization server. When the client calls `GET /orders/42` with the `Authorization: Bearer <access-token>` header, **who** decides whether the request is permitted to read order 42? Not the login interface, nor merely the issuer of the token. The **resource server**—in this example, the **Orders API**—is the party that **receives credentials, protects resources, and enforces access control**.

This lesson belongs to the **OAuth2 roles** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. We will define the resource server's responsibilities within the OAuth 2.0/OIDC trust model, distinguish JWT from opaque access tokens, separate access/refresh/ID tokens, verify `issuer`, `audience`, `scope`, claims, and token status, as well as handle revocation, storage, token theft/replay, and object-level authorization.

After this lesson, you will be able to:

- Distinguish the four OAuth 2.0 roles and identify the **specific responsibilities of the resource server**.
- Explain the differences between **token authentication**, **token validation**, and **resource authorization**.
- Build a verification flow for **JWT access tokens** or **opaque access tokens** prior to permitting an API request.
- Distinguish `scope`, `aud`, user roles, and permissions on individual orders/tenants.
- Design HTTP 401/403 responses, Bearer challenges, and fail-closed policies.
- Understand trust boundaries across API gateways, BFFs, microservices, token exchange, DPoP, and mTLS.
- Test common flaws such as accepting ID tokens, audience mismatches, revoked tokens, or Broken Object Level Authorization (BOLA).

## 1. What is a resource server?

Under the OAuth 2.0 role model (RFC 6749), the **resource server (RS)** is **the server hosting the protected resources, capable of accepting and responding to protected resource requests using access tokens**. It can be an HTTP API, an internal service, or a set of endpoints behind a gateway.

Examples:

- **Orders API** protecting order details and create, update, or cancel operations.
- **Billing API** protecting invoices, payment methods, and refunds.
- **Document API** protecting files by owner, group, and sharing permissions.
- **Reporting API** protecting analytical reports that may contain sensitive data.

In this model, the **resource server is not merely a data reader**. It is responsible for verifying that an access token **is valid to use here**, for the **right type of operation**, by the **right principal**, and against the **right data object**.

Some systems combine the authorization server and resource server in the same application or vendor. However, **logically**, these remain **two distinct roles**: one issues/evaluates grants and the other protects resources at request time.

### 1.1. The four foundational roles

| OAuth 2.0 role | Primary responsibility | Example |
| --- | --- | --- |
| **Resource owner** | Entity capable of granting access to protected resources, typically an end user | Owner of a sales account |
| **Client** | Application requesting permissions and calling APIs using an access token | Web app, BFF, mobile app, batch service |
| **Authorization server (AS)** | Authenticates/evaluates grants per flow, issues tokens, and enforces issuance policies | `https://login.example.com` |
| **Resource server (RS)** | Receives access tokens, validates tokens, and enforces resource access permissions | `https://api.example.com/orders` |

**Do not confuse OAuth roles with business roles** such as `ROLE_ADMIN`, `sales_manager`, or `order_viewer`. "Resource server" is a **system component role** in the protocol; "admin" is an **application permission/role** and does not arise automatically from OAuth.

### 1.2. Relationships between roles

```mermaid
flowchart LR
    O[Resource owner / user] -->|Authenticates and grants access per policy| AS[Authorization server]
    C[Client / application] -->|Requests token per grant| AS
    AS -->|Issues access token| C
    C -->|Presents access token to API| RS[Resource server / Orders API]
    RS -->|Verifies JWT or introspects opaque token| AS
    RS -->|Checks order/tenant permissions| DB[(Business data)]
    RS -->|Allows or denies| C
```

The RS → AS arrow in the diagram is **architecture-dependent**. A resource server using **signed JWTs** can typically verify locally once it holds trusted public keys; a resource server using **opaque tokens** may need **introspection**. Not every API must call the AS on **every request**.

## 2. Responsibilities and boundaries of the resource server

Let's divide RS responsibilities into **six layers**:

1. **Receive credentials per protocol:** e.g., HTTP `Authorization: Bearer <access-token>` over HTTPS; never capture secrets in URLs/logs.
2. **Trustworthy token verification:** JWT signature or trusted opaque token introspection/lookup; issuer, token type, audience, lifetime, and status.
3. **Determine actual granted token permissions:** scope, claims, or contracted permissions; never trust client-asserted permissions.
4. **Evaluate object permissions:** owner, tenant, organization, order status, limits, sharing relationships, business conditions.
5. **Enforce decisions:** return data/allow writes only when all conditions pass; return appropriate 401/403/404 avoiding information leakage.
6. **Limit blast radius on token compromise:** audience, TTL, revocation/policy checks, sender constraints, and safe auditing.

The resource server **should not**:

- Self-issue access tokens on behalf of the authorization server, unless it **explicitly and securely also fulfills the AS role**.
- Treat an **authorization code**, **refresh token**, **ID token**, another app's session cookie, or a client secret as an API OAuth access token.
- Accept a JWT simply because it has three dot-separated segments or a readable payload.
- Skip audience checks because all APIs share the same issuer/keys.
- Rely solely on the frontend hiding a `Delete` button to protect an endpoint.
- Allow a token with a read scope to access every tenant merely because `sub` was verified.

> **Principle:** The AS grants an access capability per grant and policy; the RS is the party enforcing that capability **on each request, resource, and current condition**.

## 3. A resource server is neither a client nor an authorization server

A common confusion: "The API receives a token and then calls the AS, so isn't the API the client?". You must distinguish **roles per interaction context**:

- When the **Orders API receives an access token** from a web app and protects `GET /orders`, it acts as the **resource server**.
- When the **Orders API needs to call the Billing API**, it may become an **OAuth client** for a downstream request and must obtain an appropriate token.
- When a service **issues OAuth tokens** to other applications, it assumes the **authorization server** role.

A single process can hold multiple roles, yet **policies across roles must never be mixed**. A token received by the Orders API with `aud=orders-api` does not automatically become a token for the Orders API to call the Billing API.

### 3.1. What does the AS decide vs. what does the RS decide?

| Decision | Typically responsible party |
| --- | --- |
| Which client can use a grant type / registered redirect URI? | AS |
| How did the user authenticate and consent per flow? | AS/OP |
| Which scopes and resources are put into the token? | AS |
| Does the token have a valid signature under issuer keys? | RS verifies using keys published/trusted by AS |
| Is an opaque token `active=true` per AS state? | AS returns result; RS checks and enforces |
| Is the access token intended for **Orders API**? | RS checks `aud`/resource binding |
| Is scope sufficient to view the order list? | RS |
| Can the user read an order belonging to tenant X right now? | RS with policy/data service |
| Is a 5-million refund allowed for a specific transaction? | Billing RS and business policy |

**The AS does not need to know every individual data record** to issue a useful grant. **The RS must never assume** scope already implies owner/tenant permissions; those policies can change after token issuance.

## 4. The access token is the credential the RS must accept

An **access token** represents an access capability granted by the AS. Tokens may be **JWT**, **opaque**, or another format per contract. For HTTP OAuth Bearer tokens, clients typically present:

```http
GET /v1/orders/42 HTTP/1.1
Host: api.example.com
Accept: application/json
Authorization: Bearer <orders-api-access-token>
```

Under RFC 6750, `Bearer` is the **authentication scheme** for bearer access tokens. Any party possessing a **copy of the token** can present it unless additional proof-of-possession applies, so both RS and client must protect tokens from disclosure.

### 4.1. Access tokens differ from ID tokens and refresh tokens

| Credential | Intended recipient / purpose | How should the RS handle it? |
| --- | --- | --- |
| **OAuth access token** | Issued to call a resource server | Accept for **verification and authorization** if profile/issuer/audience match |
| **OIDC ID token** | Intended for an OIDC client verifying sign-in, `aud` contains client ID | **Reject** if used as an OAuth access token |
| **Refresh token** | Intended for AS/token endpoint to obtain new access tokens | **Reject**, never used to call APIs |
| **Authorization code** | Exchanged by client at AS/token endpoint under flow conditions | **Reject** at API |
| **BFF session cookie** | Used by backend to authenticate application sessions | Never treat automatically as a bearer access token; if an RS uses its own auth cookie it must be explicitly designed |

An ID token may share **the same issuer, same `sub`, and valid signature** as an access token, yet have a different audience and purpose. An API checking only JWT signatures falls into **cross-JWT confusion** (confusing identically formatted tokens serving different purposes).

### 4.2. Bearer does not mean JWT

An RS may receive `Authorization: Bearer <opaque-string>`; an opaque string cannot be decoded into JSON claims on the API side. Conversely, an RS may receive a JWT access token; decoding only reveals the payload and **does not verify authenticity**. Recognizing token type and selecting a verifier must rely on **configured profiles/issuers**, not merely counting dots in arbitrary input.

## 5. Trust boundaries in a request

```mermaid
flowchart TD
    CLIENT[Client sends Bearer credential] --> EDGE[API gateway / ingress]
    EDGE --> RS[Orders resource server]
    RS --> TYPE{Valid token type and trusted issuer?}
    TYPE -->|No| DENY[Deny]
    TYPE -->|Yes| VALID{Valid signature or trusted status?}
    VALID -->|No| DENY
    VALID -->|Yes| CLAIMS{Matching audience, time, scope?}
    CLAIMS -->|No| DENY
    CLAIMS -->|Yes| OBJECT{Owner, tenant, business policy?}
    OBJECT -->|No| DENY
    OBJECT -->|Yes| OK[Return data / perform operation]
```

Each layer has a job:

- **Network/TLS:** protects credentials in transit, but does not prove token authorization.
- **Gateway:** can verify at the edge, rate-limit, and normalize requests; cannot be implicitly trusted if clients can reach backend services directly.
- **Authentication/token validation:** verifies source, purpose, and token state.
- **Authorization:** maps scope/subject and policies into endpoint and object decisions.
- **Data layer:** enforces tenant/owner filtering to prevent out-of-bounds data access.

**A token valid at the gateway can still lack permission for a specific order.** Final responsibility lies with the system protecting the resource, whether logic sits in the service, gateway, policy engine, or a combination of layers.

## 6. What must the resource server verify on a JWT access token?

For a **signed JWT access token (JWS)**, the RS can usually verify locally. An illustrative payload:

```json
{
  "iss": "https://login.example.com",
  "sub": "user-42",
  "aud": "https://api.example.com/orders",
  "client_id": "orders-web-client",
  "scope": "orders.read orders.create",
  "iat": 1795000000,
  "nbf": 1795000000,
  "exp": 1795000900,
  "jti": "example-token-42"
}
```

These are **illustrative decoded claims**, not a verified JWT. The RS must use a trusted JWT/OAuth library with concrete policies:

1. **Issuer (`iss`):** accept only the exact configured AS; never trust an unknown issuer just because the signature verifies against a key suggested in the request.
2. **Signature:** verify JWS signature using a public key or secret **authorized for the issuer**, with an algorithm allowlist and proper key type.
3. **Token type/profile:** e.g., RFC 9068 JWT access-token profile uses `typ=at+jwt`; block ID tokens or other JWT types.
4. **Audience (`aud`):** the token must target **this resource server**. Orders API must reject `aud=billing-api`.
5. **Time (`exp`, `nbf`, `iat`):** not expired, active time reached; handle NumericDate in **seconds** with small configurable clock skew.
6. **Schema:** claim types fit the profile; `aud` string or array per JWT; `scope` per contract, never substring matching.
7. **Scope/permissions:** right operation permissions, e.g., `orders.read`; proceed to apply user/tenant/object policies.
8. **Additional state if required:** denylist, session version, account status, token binding, DPoP/mTLS proof depending on the threat model.

### 6.1. Why signature alone is not enough

Suppose the issuer signs an ID token for `orders-web-client` with `sub=user-42`. If the Orders API checks only signature and `sub`, the API may mistake a **client-intended ID token** for an **API-intended access token**. That is a token substitution flaw.

Likewise, a validly signed access token with `aud=shipping-api` must not call the Orders API. **Issuer answers who issued it; audience answers whom it is for; scope answers what capability was granted**—each dimension must be verified independently.

### 6.2. Public keys and JWKS rotation

When the AS uses asymmetric signatures, the RS can fetch **JWKS** (JSON Web Key Set) from a configured trusted source or controlled discovery metadata. `kid` in the JOSE header selects the key from the **trusted key set**.

- Never fetch `jku`, `x5u`, or URLs from an unverified token header simply because they appear in the token.
- Never use `kid` as an unguarded file path, arbitrary URL, or unsafe query parameter.
- Never accept `alg=none` for JWT access tokens requiring signatures; prevent algorithm/key confusion.
- Refresh JWKS with rate limits and per-issuer caching; plan a two-key overlap window when the AS rotates keys.
- If a private signing key is compromised, have a plan to revoke trust/keys and affected tokens; routine rotation alone is insufficient for an incident.

### 6.3. Do not treat `roles` inside a token as omnipotent

An AS may add a `roles` claim under a dedicated contract. The RS must only consume claims from a **trusted issuer** and understand their semantics, tenant context, freshness, and corresponding scope. An `admin` role sent by the client via `X-Role` or JSON body **holds zero authorization value**.

Self-contained JWTs can carry **stale** permissions after a user loses membership. For sensitive operations, the RS must consult live policy or implement appropriate revocation-aware mechanisms.

## 7. How does the resource server handle opaque access tokens?

An **opaque token** has no claim structure for the RS to decode itself. The resource server needs a **trusted source of state**, typically **OAuth 2.0 Token Introspection** (RFC 7662) on the AS.

```mermaid
sequenceDiagram
    participant C as Client
    participant RS as Orders resource server
    participant AS as Authorization server
    participant DB as AS token/grant state
    C->>RS: Authorization: Bearer opaque-token
    RS->>AS: Introspection request over HTTPS, RS authentication
    AS->>DB: Checks token, expiry, grant, revocation
    DB-->>AS: Status and permissions
    AS-->>RS: active=true/false and permitted metadata
    RS->>RS: Checks resource binding, scope, principal
    RS->>RS: Checks tenant and per-order permissions
    RS-->>C: 200 / 401 / 403 / 404
```

Simplified request example (omitting RS authentication method):

```http
POST /oauth2/introspect HTTP/1.1
Host: login.example.com
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
```

The RS must **authenticate to the introspection endpoint** per policy, such as mTLS or appropriate client authentication. Only a configured AS/trust service is authoritative. `token_type_hint` is merely a **hint**, not proof the token is genuinely an access token.

### 7.1. Introspection response with `active=true`

Example per a **specific AS contract**:

```json
{
  "active": true,
  "iss": "https://login.example.com",
  "sub": "user-42",
  "client_id": "orders-web-client",
  "aud": "https://api.example.com/orders",
  "scope": "orders.read",
  "exp": 1795000900
}
```

The RS must:

- Verify `active` is literally boolean `true`, not an arbitrary string.
- Confirm the **token targets Orders API** via `aud` or a trusted resource-binding mechanism committed by the AS.
- Verify scope, principal, and data permissions.
- Enforce returned time/state conditions while applying caching and revocation policies.

**RFC 7662 does not mandate every AS return `aud` in every response.** If introspection omits audience, the RS **must not assume `active=true` suffices**; a resource-binding contract is needed, such as the AS returning active only for the authenticated target resource server or verifiable dedicated metadata. Without trustworthy proof ⇒ **deny**.

### 7.2. Inactive token

```json
{"active": false}
```

HTTP 200 from introspection only means the **lookup call succeeded**, not that the token is valid. The resource server must reject tokens with `active=false`. The AS may avoid disclosing whether the token expired, was revoked, never existed, or the caller lacked introspection rights.

### 7.3. Introspection endpoint unavailable

If the AS times out or returns an unverifiable response, the RS lacks proof of a valid token. **Fail closed**: never disclose sensitive data. Return **503/5xx** for infrastructure failures rather than misreporting bad credentials, or use **valid unexpired cache** if permitted by policy. **Never use expired cache entries to self-authorize.**

## 8. Scope is token permission; object policy is resource permission

This is the resource server's most important boundary.

Suppose `user-42` holds an access token:

```json
{
  "sub": "user-42",
  "aud": "https://api.example.com/orders",
  "scope": "orders.read"
}
```

This token **may be valid to request reads from Orders API**, yet it **does not grant access to every order**. For instance, `GET /orders/9001` pointing to another tenant's order must be blocked even with a valid signature and scope.

| Condition | Example | Who checks? |
| --- | --- | --- |
| **Token validity** | Valid signature or `active=true` | RS per profile |
| **Audience** | `aud=orders-api` | RS |
| **Scope** | `orders.read` to call read endpoint | RS |
| **Subject** | `sub=user-42` | RS derived from verified token |
| **Tenant membership** | User currently belongs to `tenant-a` | RS/policy service |
| **Object ownership** | Order 42 belongs to tenant A | RS/database |
| **Business rule** | Locked orders cannot be edited | RS/business policy |
| **Field-level access** | Do not return payment account numbers to unauthorized users | RS/serialization/data policy |

### 8.1. Scope is not role

- `orders.read`: **token** permission to request read operations on Orders API.
- `sales_manager`: **business** role of the principal, from a policy DB or trusted claims.
- `tenant_id`: tenant context; not sufficient proof of active membership.
- `order.owner_id`: resource attribute fetched from trusted data.

Never match scopes by substring: `orders.read.all` does not automatically equal `orders.read` unless explicitly defined by contract. Parse scope sets per syntax/profile and compare full values.

### 8.2. Deny by default

If the token is missing, audience mismatches, scope is unclear, user is not in the tenant, policy fails to answer, or record is out of scope, **grant no access**. Ambiguous cases must be handled safely, never turning into "allow until the AS comes back up".

## 9. Complete request example: reading an order

Suppose Orders API exposes:

```http
GET /v1/orders/42 HTTP/1.1
Host: api.example.com
Authorization: Bearer <orders-access-token>
```

A sound pipeline:

1. Accept exactly one Bearer credential and enforce header/size bounds.
2. Select the configured verifier for the access-token issuer/profile.
3. Verify JWT or opaque token, Orders API audience, expiration, and status.
4. Check `orders.read` scope.
5. Determine `sub`, client, and trusted context (user or workload).
6. Load **Order 42** within the permitted tenant context, or evaluate owner/policy.
7. Return only permitted fields; prevent access to sensitive fields and cross-tenant data.

Illustrative pseudocode:

```java
// PSEUDOCODE: not an API of any specific Java framework.
HttpResponse getOrder(HttpRequest request, String orderId) {
    RawCredential raw = bearerParser.parseStrictly(request);
    if (raw.isMissingOrInvalid()) {
        return unauthorizedWithBearerChallenge();
    }

    VerifiedAccessToken token = resourceServerVerifier.verify(
        raw.token(),
        "https://login.example.com",
        "https://api.example.com/orders"
    );
    if (!token.isAccepted()) {
        return unauthorizedInvalidToken();
    }

    if (!token.scopes().contains("orders.read")) {
        return forbiddenInsufficientScope("orders.read");
    }

    // Never trust orderId, tenantId, or userId in the request as authorization.
    Order order = ordersRepository.findById(orderId);
    if (order == null) {
        return notFound();
    }

    if (!orderPolicy.canRead(
            token.issuer(),
            token.subject(),
            token.clientId(),
            order.tenantId(),
            order)) {
        return forbiddenOrNotFoundAccordingToDisclosurePolicy();
    }

    return ok(orderPolicy.allowedView(order, token.subject()));
}
```

Real applications should use trusted security frameworks/JWT libraries, **never roll custom cryptography** or loose regex Bearer parsers. `token.isAccepted()` in the example must cover **source integrity, token type, audience, time, schema**, and applicable policies.

### 9.1. APIs allowing lists while restricting individual objects

If a token holds `orders.read`, `GET /orders` must also **filter lists by tenant/user**. Never return all records and merely hide unauthorized ones on the frontend. For ID lookups, SQL/ORM queries should enforce tenant/owner predicates or evaluate policy before returning objects to mitigate BOLA.

### 9.2. Separating read and write operations

| Endpoint | Example scope | Additional business conditions |
| --- | --- | --- |
| `GET /orders/{id}` | `orders.read` | Owner/tenant has view rights |
| `GET /orders` | `orders.read` | List only within permitted boundary |
| `POST /orders` | `orders.create` | Client/user allowed to create in this tenant |
| `PATCH /orders/{id}` | `orders.update` | Order state allows editing, valid data permission |
| `POST /orders/{id}/cancel` | `orders.cancel` | User permitted to cancel, limits and state allow |

**Scope names are custom examples**, not a mandatory OAuth 2.0 scope set. API and AS must share a contract defining their exact semantics.

## 10. HTTP 401, 403, and Bearer challenges

The resource server must return errors per HTTP semantics and Bearer token conventions. RFC 6750 defines `WWW-Authenticate` Bearer challenges and error codes.

| Situation | Typical response | Meaning |
| --- | --- | --- |
| Missing credential | **401 Unauthorized** with Bearer challenge | No appropriate credential supplied |
| Invalid signature, expired, wrong issuer/audience/type | **401**, possibly `invalid_token` | Credential rejected |
| Malformed Bearer syntax, duplicate delivery methods | **400 Bad Request**, possibly `invalid_request` | Malformed authentication request |
| Valid token but missing scope | **403 Forbidden**, `insufficient_scope` if appropriate | Token lacks operation permission |
| Valid scope but cross-tenant order access | **403 or 404** per policy | Object-level authorization failure |
| AS/introspection lookup fails due to outage | **503/5xx** per policy, fail closed | Infrastructure failure, never auto-allow |

Missing token example:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
```

Invalid token example:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

Insufficient scope example:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.create"
```

**`scope` in the challenge hints at the permission required by the resource**, not proof that the AS granted extra permissions. The client must request the new scope via a valid OAuth flow. Never put access tokens, refresh tokens, sensitive claims, or key/trust details into `error_description`, response bodies, or logs.

Not every 403 is `insufficient_scope`: wrong owner/tenant with sufficient scope is an **object-policy failure**. An API may return 404 to avoid disclosing resource existence per its threat model.

## 11. RS and audience: who is the token for?

**Audience** binds **which recipient the token was issued for**. Under the JWT access token profile (RFC 9068), the resource server must verify the token has an `aud` matching **this RS's identifier**.

Example:

| Token | `aud` | Receiving resource server | Verdict |
| --- | --- | --- | --- |
| A | `https://api.example.com/orders` | Orders API | Proceed if token, scope, and policy are valid |
| B | `https://api.example.com/billing` | Orders API | **Reject** |
| C | `orders-web-client` | Orders API | Typically an ID token/client audience; **reject** per API profile |
| D | `https://api.example.com/orders` | Billing API | **Reject** |

Two APIs sharing a domain, issuer, or JWT key set **do not automatically share an audience**. Identifiers may be logical URLs or other values agreed upon by AS/RS; never guess audiences based solely on hostname.

### 11.1. Resource Indicators

RFC 8707 defines the `resource` parameter for clients to specify the target resource when supported by the AS. Example:

```text
client_id = orders-web-client
requested_scope = "orders.read"
resource = "https://api.example.com/orders"
```

**The AS decides** token issuance and actual audience; **the RS checks** audience from verified tokens/metadata. Clients cannot self-set `aud` in a header/body and expect the RS to trust the token belongs to that API.

### 11.2. Tokens with multiple audiences

JWT `aud` can be an array. If the AS intentionally issues a token for multiple RSs and the profile allows it, each RS must verify **its own identifier is within the valid set** and enforce additional policies. However, multi-audience tokens widen the **blast radius** of a leaked bearer token; many architectures prefer API-specific tokens.

## 12. How does RS differ for users vs. service-to-service?

A resource server may serve two access patterns:

### 12.1. User-delegated access

A web app or mobile client obtains a token from a user flow. The access token may carry `sub` as the user, `client_id` as the app, and granted scopes. The RS must verify both the **granted token**, **current user permissions**, and **the object**.

For instance, user A with `orders.read` cannot use the token to read user B's order in another tenant. Consenting to an app reading data does not allow a user to grant permissions beyond their own.

### 12.2. Client Credentials / workload access

A backend job uses `client_credentials` to obtain an access token under a service identity. `sub` in the token may represent the **OAuth client** or workload per profile, not necessarily a person; `client_id` also helps the RS identify the actor per contract.

For example, `reporting-worker` holds `reports.read` to access Reporting API, but must never be interpreted as an MFA-authenticated user or allowed to read all tenant data. The RS enforces **service policies** and workload resource boundaries.

| Request | Token principal | What the RS must check |
| --- | --- | --- |
| User views their own order | User-delegated access token | User subject, client, scope, owner/tenant |
| Batch exports internal report | Workload/client token | Workload identity, audience, scope, allowed dataset |
| Service creates invoice at user's request | Delegated downstream token or equivalent model | Trusted actor + user context, Billing API permission, and object |

**Never use a single rule `sub != null ⇒ authenticated user`**. Subject semantics depend on issuer/grant/profile and token type. The RS must understand those semantics before mapping to accounts or business roles.

## 13. When a resource server becomes a client of another API

A common requirement:

1. User client calls **Orders API** with an access token having `aud=orders-api`.
2. Orders API needs to call **Billing API** to retrieve payment status.
3. If Orders API forwards the user's `aud=orders-api` token directly to Billing, Billing must **reject** the wrong-audience token.

Solutions depend on business requirements:

- **Token exchange/on-behalf-of (RFC 8693)** when supported by AS: Orders presents the source token and appropriate actor/authentication to obtain a new token targeting Billing API with narrow scope and delegation policy.
- **Client Credentials** when Orders performs a technical task under its own service identity; Billing must still verify the service is authorized to perform the action.
- **Dedicated downstream delegation contract** when applied by the platform, without bypassing issuer/audience/scope or enabling confused deputy attacks.

```mermaid
sequenceDiagram
    participant USER as User client
    participant O as Orders API (RS then client)
    participant AS as Authorization server
    participant B as Billing API (RS)
    USER->>O: Access token aud=Orders, scope=orders.read
    O->>O: Verify token + object policy
    O->>AS: Token exchange requesting aud=Billing, scope=billing.summary.read
    AS->>AS: Verify source token, actor, target, grant, policy
    AS-->>O: New access token for Billing
    O->>B: Bearer token aud=Billing
    B->>B: Verify issuer, aud, scope, subject/actor, object policy
    B-->>O: Permitted data
```

**Token exchange does not automatically ensure narrowed output permissions**; the AS must check who is asking, which token is exchanged, which permissions, which original user, and which target resource. Never use a broad backend identity to bypass the original user's permissions when business logic requires acting on the user's behalf (**confused deputy**).

## 14. Resource server in gateway and microservices architectures

A gateway may handle **part of token validation**:

```mermaid
flowchart LR
    CLIENT[Client] -->|Bearer token| G[Gateway]
    G -->|Trusted identity context / verified token| O[Orders microservice]
    G -->|Trusted identity context / verified token| B[Billing microservice]
    O -->|Business policy| DB1[(Orders data)]
    B -->|Business policy| DB2[(Billing data)]
```

However, **resource server is a logical role** protecting resources, not strictly tied to a single process. A gateway may check shared issuer/audience, yet each service must still enforce **its own scopes and permissions** over its data.

### 14.1. Trusted identity headers must be protected

If a gateway injects internal headers:

```text
X-Verified-Subject: user-42
X-Verified-Issuer: https://login.example.com
X-Verified-Scope: orders.read
```

These headers are **illustrative**. A backend may only trust them when:

- The gateway **strips any client-supplied values** with those same header names before setting verified values.
- The backend can only be reached by the **trusted gateway/workload**, enforced via mTLS/service auth, network policy, or equivalent.
- The data is **bound to the request** and cannot be tampered with across internal hops.
- Policies separate API audiences; a wrong-audience token is never accepted across services.
- The backend still enforces **object-level authorization**.

If an outsider can call the backend directly with `X-Verified-Subject: admin`, the system has created an impersonation vulnerability even if the gateway functions properly.

### 14.2. One JWT issuer across all services is not blanket permission

Microservices may share an AS and JWKS. **Being verifiable by the same public key does not mean every service accepts every token.** Each RS must enforce its own expected audience and allowed scopes, or a clearly controlled resource-group contract.

### 14.3. Gateway state caching

If a gateway caches `active=true` introspection results, a recently revoked token can remain usable until cache expiry. Define a **revocation latency budget**, key caches by issuer/RS/audience, and avoid letting API A's introspection result substitute for API B's token check.

## 15. Revocation and changing permissions: how does the RS know?

The RS must balance the trade-off between **fast offline verification** and **fast revocation detection**.

| Token type / mechanism | RS verifies | Revocation limitation |
| --- | --- | --- |
| Self-contained JWT access token, offline validation | Signature, claims, time, policy | Logout/refresh token revocation **does not automatically invalidate issued JWT access tokens** before `exp` |
| Opaque token + introspection | AS returns `active` and metadata | Sees revocation on lookup, though **caching** adds delay |
| JWT + denylist/`jti` or session version | Signature + claims + state lookup | Increases state lookup/sync, requires outage handling |
| JWT/opaque + policy DB | Token validity + current permissions | Can block locked accounts/membership changes if looked up properly |

Scenarios:

- User logs out; BFF clears session and AS revokes refresh token. An old JWT access token may still be accepted offline by the RS until `exp` unless extra state checks exist.
- User is removed from tenant A; token still contains `scope=orders.read`. **Orders RS must check live membership** if policy requires immediate effect.
- AS performs routine signing key rotation; RS needs a JWKS cache/rotation strategy to keep verifying unexpired tokens. If a **key is compromised**, a strategy to revoke trust and handle signed tokens is required.

### 15.1. The resource server does not accept refresh tokens to "self-refresh"

Refresh tokens are presented by the client to the **AS/token endpoint**. The RS never asks callers to supply refresh tokens so the API can "fix an expired token". When an access token is invalid, the RS returns the appropriate error; the client handles refresh/re-authorization per grant and policy.

### 15.2. Do not treat `jti` as automatic anti-replay

The `jti` claim is a token identifier. An RS merely verifying signatures and observing `jti` **does not prevent a copied bearer token from being reused**. Detecting/rejecting replay requires state tracking, sender binding, or matching rules. For access tokens reused across multiple legitimate requests, you cannot unconditionally ban every second occurrence of `jti`.

## 16. Bearer token theft, DPoP, and mTLS at the resource server

An RS often accepts **Bearer access tokens**: whoever possesses the token string can present it. If an attacker copies a token with the right audience/scope, the JWT signature remains valid or opaque `active` remains true. The RS must recognize that **token validation alone does not authenticate the device/holder**.

Risk mitigations:

- HTTPS/TLS; never log `Authorization` headers or tokens in URLs/traces.
- Least-privilege scope, narrow audience, short access token TTL, object authorization.
- Anomaly monitoring, revocation, or risk-based policy lookups.
- **Sender-constrained access tokens** such as DPoP or mTLS certificate-bound tokens when appropriate for the threat model.

### 16.1. DPoP

DPoP (RFC 9449) binds tokens to keys and signed proofs. With a DPoP-bound token, a request typically carries:

```http
GET /v1/orders/42 HTTP/1.1
Host: api.example.com
Authorization: DPoP <dpop-bound-access-token>
DPoP: <signed-proof-jwt>
```

The RS must verify token and proof per profile: key/`cnf` binding, HTTP method `htm`, URI `htu`, `iat`, `jti`, `ath`, and nonce/replay protection when applicable. Never accept a DPoP-bound token as a plain bearer token simply because its signature/`active` status is valid.

### 16.2. mTLS-bound access tokens

With mTLS certificate-bound tokens (RFC 8705), the RS verifies the mTLS connection and matches the certificate binding against token/AS metadata. The header may still be `Authorization: Bearer <token>`, **yet the token string alone is insufficient** because certificate binding must be verified.

DPoP and mTLS **do not replace `aud`, `scope`, or owner/tenant policies**. They reduce the usability of copied token strings outside the key-holding environment, but do not eliminate XSS/RCE attacks where an attacker controls the legitimate client to call the API.

## 17. Resource server and OIDC: where are ID tokens verified?

OIDC is an **authentication** layer built on OAuth 2.0. An OIDC client/Relying Party verifies **ID tokens** to confirm login outcomes, typically with `aud` containing its **`client_id`**. An OAuth resource server verifies **access tokens** to authorize API access.

```mermaid
flowchart LR
    U[User] --> RP[OIDC Client / BFF]
    RP <-->|Authorization code + ID token| OP[OpenID Provider / AS]
    RP -->|Access token aud=Orders API| RS[Orders Resource Server]
    RS -->|Verifies scope and data| D[(Orders data)]
```

**Never** use an ID token as an access token merely because `sub` is the user and the OP signed it. Likewise, an OIDC client creating a login session does not prove the user currently has permission for every resource.

If the application requires **step-up authentication** for sensitive actions, the RS or backend must receive trusted authentication context by design (e.g., policy based on `acr`/`auth_time` from a verified source or an appropriate authorization context token profile). **A fresh access token's `iat` does not mean the user just completed MFA.**

## 18. HTTP security: TLS, CORS, proxies, and logging

### 18.1. TLS protects credentials in transit

The RS should accept credentials only over **HTTPS** in production, validate TLS/certificate configurations, and protect hops behind reverse proxies. If TLS terminates at the gateway, downstream traffic must be protected via mTLS, policy-controlled trusted networks, or identity-propagation mechanisms suited to the threat model. **TLS does not prevent tokens from leaking in logs, browser XSS, or server compromises.**

### 18.2. CORS is not an OAuth check

When a browser SPA calls an API cross-origin with an `Authorization` header, the browser typically performs a CORS preflight. `Access-Control-Allow-Origin` tells the browser which scripts may read responses; **it does not prove token validity** and does not stop non-browser attackers holding bearer tokens. The RS must verify the access token on actual requests rather than allowing access because `Origin` is allowlisted.

### 18.3. Reverse proxies and headers

A reverse proxy might strip `Authorization`, causing the API to return 401 despite a valid token. Fix this by **configuring proper header forwarding** and securing hops, never by moving tokens into query parameters as a workaround. When a proxy validates tokens and injects trusted identity context, the RS must block direct bypass paths and strip spoofed headers as noted in the gateway section.

### 18.4. Logs and tracing

Never log:

- Raw access tokens, refresh tokens, or ID tokens.
- Unredacted `Authorization`, `Cookie`, or `Set-Cookie` headers.
- Tokens in URLs/queries, exception stack metadata, APM spans, or analytics.

Log **minimal post-verification metadata**: issuer, resource audience, OAuth client ID when needed, endpoint, scope/policy check outcome, correlation ID, and reason code. If a token fingerprint is needed, choose an HMAC/digest scheme with appropriate linkage risk, never turning logs into a credential database.

## 19. Case study: valid signature, wrong tenant

**Context:** `seller-web` receives a JWT access token from a trusted AS, with `aud=orders-api`, `scope=orders.read`, and `sub=user-42`. User 42 belongs to tenant A. Request:

```http
GET /v1/orders/9001 HTTP/1.1
Host: api.example.com
Authorization: Bearer <valid-orders-access-token>
```

Order 9001 belongs to tenant B.

**Wrong approach:** The RS verifies signature, expiry, and scope, then returns the data. **Result:** BOLA/IDOR leaks orders from another tenant.

**Correct approach:** The RS verifies the token, checks `orders.read`, and then uses **trusted membership and order attributes in the data/policy layer** to deny the request. It may return 404 instead of 403 to avoid disclosing order existence per policy.

**Lesson:** OAuth token validation answers whether the credential can be processed; **resource authorization** answers whether the specific operation on specific data is permitted.

## 20. Case study: active opaque token with wrong audience

**Context:** Billing API and Orders API share an AS. A client receives an opaque token for Billing API with scope `payments.read`. Orders RS calls introspection, receives `active=true`, and does not check resource binding.

**Wrong approach:**

```text
if introspection.httpStatus == 200 &&
   introspection.active == true:
    allow()
```

**Problem:** `active` only confirms the AS considers the token active within the lookup context; it does not permit Orders to accept a Billing token. **Correct approach:** The RS needs proof the token targets Orders API (`aud` or a resource-bound introspection contract), matching scope, and data policy.

If the introspection response **provides no resource binding** and the AS does not guarantee per-RS scoping, **do not allow by default**.

## 21. Case study: a backend acting as both resource server and client

**Context:** Orders API receives a user token to view an order, then needs Shipping API to return delivery status.

**Mistake:** Orders forwards the incoming `Authorization` header directly to Shipping, even though the token only has `aud=orders-api`. If Shipping properly checks audience, the request fails; if Shipping skips checking, that is a token substitution vulnerability.

**Design:**

1. Orders RS validates the source token and confirms the user has permission to read the order.
2. Orders (acting as downstream client) requests an access token **intended for Shipping** via appropriate delegation/token exchange or service credentials.
3. Shipping RS validates issuer, audience, scope, actor/user context, and corresponding tracking permissions.
4. Never pass broader permissions merely because Orders has high technical privileges.

**Lesson:** A single service may play multiple roles, yet each access token has its **own recipient, scope, and contract**.

## 22. Common anti-patterns at the resource server

| Anti-pattern | Consequence | Replace with |
| --- | --- | --- |
| Accepting any validly signed JWT | ID tokens or tokens for other APIs misused | Token type/profile + issuer + audience |
| Decoding payload and reading `roles` directly | Clients can forge claims | Verify signature/trust, token type, and schema first |
| Skipping `aud` due to "same issuer" | Token substitution across APIs | Separate expected resource identifier per RS |
| Opaque introspection `active=true` ⇒ allow all | Wrong-resource or under-scoped tokens accepted | Resource binding + scope + object policy |
| Matching `scope.contains("read")` | Permissions misinterpreted | Parse scope sets and match full names |
| Trusting admin role in client header | Privilege escalation | Use only claims/policies from trusted sources |
| Only hiding buttons in the frontend | Direct HTTP requests bypass UI | RS enforces permissions server-side |
| Accepting expired JWTs because `sub` is present | Stale credentials accepted | Check `exp`/`nbf` with clock policy |
| Single access token `aud=*` for all APIs | Widens blast radius on token leak | Audience/resource restriction |
| Assuming offline JWTs revoke immediately on logout | Old tokens remain valid until `exp` | TTL/denylist/introspection/session policy |
| API accepts refresh token as Bearer | Long-lived credential exposed, wrong purpose | Refresh only at AS/token endpoint |
| Gateway passes unprotected identity headers | Downstream spoofing | Authenticate gateway/hop; strip headers |
| API A forwards wrong-audience token to B | Confused deputy/token substitution | Appropriate token exchange/client auth |
| Introspection timeout ⇒ allow | Fail-open | Deny access, infrastructure error, or valid cache per policy |
| DPoP-bound token accepted without proof | Bypassed sender constraint | Verify full proof/certificate binding |

## 23. Resource server test matrix

Do not test only the `200 OK` happy path. At minimum cover:

| # | Input / condition | Expected result |
| --- | --- | --- |
| 1 | Missing `Authorization` header | 401 and appropriate Bearer challenge |
| 2 | Empty Bearer token or duplicate headers | Reject, do not run business logic |
| 3 | Forged JWT payload `scope=orders.admin`, invalid signature | 401 |
| 4 | JWT `alg=none` or algorithm outside allowlist | Reject |
| 5 | Validly signed JWT from untrusted issuer | 401 |
| 6 | JWT `aud=Billing API` sent to Orders API | 401 or `invalid_token` per profile |
| 7 | OIDC ID token `aud=orders-web-client` sent as Bearer | Reject |
| 8 | Refresh token or authorization code sent to API | Reject |
| 9 | Expired JWT or before `nbf` | 401 per clock policy |
| 10 | JWT with unknown `kid`/attacker `jku` URL | Do not fetch arbitrary keys; reject if unverifiable |
| 11 | Opaque introspection HTTP 200, `active=false` | Reject |
| 12 | Opaque `active=true` without proof of matching audience | Do not allow automatically |
| 13 | Introspection/JWKS unavailable with no valid evidence | Fail closed, return no data |
| 14 | Access token matches audience but lacks `orders.read` | 403, possibly `insufficient_scope` |
| 15 | Token has `orders.read` for order in another tenant | 403/404, return no data |
| 16 | Token authorized but order is locked against edits | 403 per business policy |
| 17 | Client Credentials token mistakenly handled as user token | Reject operations requiring user context |
| 18 | API gateway receives spoofed `X-Verified-Subject` | Client header stripped, no impersonation |
| 19 | Orders forwards wrong-audience token directly to Billing | Billing rejects |
| 20 | Revoked token, stale introspection cache | Behavior aligns with revocation latency target |
| 21 | DPoP token missing proof / wrong `ath` / wrong `htu` | Reject per DPoP profile |
| 22 | mTLS-bound access token missing matching client certificate | Reject |
| 23 | Access token exposed in logs/tracing | Redaction prevents raw token appearance |
| 24 | User changes tenant membership before JWT expires | RS enforces current policy per security target |

Combine **unit tests** for access-policy functions, **integration tests** for JWT/JWKS/introspection, **negative security tests** for audience/type/scope, and **failure injection** for AS outages and cache/revocation. Token state tests must match the **issuer/profile** used in production—never just mock a fake JWT and allow it.

## 24. Checklist when designing a resource server

1. **Which resources are protected?** Do endpoints, records, tenants, fields, and write actions have explicit policies?
2. **Which AS is trusted?** Are trusted issuers, JWKS/introspection endpoints, and token profiles configured rather than read from arbitrary input?
3. **Which credentials does the API accept?** Only valid access tokens, blocking ID tokens/refresh tokens/out-of-profile session credentials?
4. **Complete JWT validation?** Signature, key/algorithm, `iss`, `aud`, `exp`, `nbf`, token type, and schema?
5. **Trustworthy opaque validation?** Authenticated introspection with AS, typed `active`, resource binding, and expiry/scope?
6. **Audience matches the API?** Reject tokens for other APIs even with the same issuer, hostname, or trusted client?
7. **Scope matches the endpoint?** Parse full values case-sensitively without arbitrary substring/prefix matching?
8. **Complete object authorization?** Owner, tenant, active membership, business state, field-level filtering, and limits?
9. **Users vs. workloads?** Does the RS interpret subject/actor per grant rather than assuming `sub` is always a logged-in user?
10. **Proper HTTP errors?** 401/`invalid_token` for bad credentials, 403/`insufficient_scope` for missing scope, 403/404 per object policy?
11. **Gateway trust protected?** Impossible to bypass the gateway or spoof trusted identity headers?
12. **Right downstream audiences?** Does API A request dedicated tokens for API B via valid delegation/service identity?
13. **Revocation and stale claims?** Do TTL, introspection caching, denylists, state lookups, and key compromise plans meet requirements?
14. **Bearer security?** TLS, keeping tokens out of URLs/logs, least privilege; DPoP/mTLS verified if profile applies?
15. **Monitoring and testing?** Safe audit metadata, negative tests, and response procedures if tokens or signing keys are compromised?

**Conclusion:** **The resource server protects resources and enforces decisions on every request.** The authorization server may issue appropriate access tokens, yet a token is only an **input condition**. The resource server must verify source/token type/status, check **issuer + audience + time + scope**, and then enforce **principal permissions on the specific data**. This principle holds for JWT and opaque tokens, user-delegated access and Client Credentials, gateways and microservices. Whenever bearer tokens can be copied or permissions change mid-session, the RS must also address TTL, revocation, replay/sender constraints, and residual risk.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Section 1.1 defines OAuth roles; scopes, authorization grants, access and refresh tokens.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): `Authorization: Bearer`, `WWW-Authenticate`, 401/403, and security considerations.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): `iss`, `sub`, `aud`, `exp`, and `nbf` claims.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): signature verification and JOSE protected headers.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): public keys and JWKS.
- [RFC 8725 — JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): token type separation, issuer/audience checks, and key/algorithm confusion.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): resource-server validation of JWT access tokens and `at+jwt`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): validating opaque tokens, `active`, and metadata.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience restriction.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): token delegation and exchange for downstream APIs.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking OAuth tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP proof and sender-constrained access tokens.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS-bound tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): practical OAuth risks and controls.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID token, OAuth client `aud`, and authentication context.
- [OWASP API Security Top 10 — API1: Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): object-level authorization risks in APIs.
