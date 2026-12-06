# Audience Metadata

An **opaque access token** can be active, unexpired, and granted scope `orders.read`, yet still **not be permitted for use at the Billing API**. The reason is that the token was issued for a different **audience**. In an OAuth 2.0 system with multiple Resource Servers, audience metadata helps each API determine **whether this token was actually intended for it**, instead of merely checking that the token exists and is still `active`.

This lesson belongs to the **Token metadata** chapter and focuses on **Audience metadata**: the meaning of `aud`, how it is issued and how a Resource Server receives it when using opaque tokens, its relationship with the `resource` parameter of RFC 8707, single- vs. multi-audience representation, matching rules, configuration errors, caching, and revocation. The goal is to design safe validation when multiple APIs trust the same Authorization Server yet **do not share the same permission scope**.

> **Core rule:** `active: true` proves the token is active according to the Authorization Server; a **matching audience** proves the token is intended for use at the current Resource Server. These two conditions are independent and both must be evaluated before granting access.

## 1. What is audience metadata?

**Audience** is the identifier of one or more recipients for which the token is intended to be used. For an access token, the recipient is usually a **Resource Server**, an API, or a logical group of resources defined by the issuer.

In the token metadata content, audience is usually represented by the **`aud`** attribute.

Example:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "client_id": "sales-dashboard",
  "sub": "user-42",
  "exp": 1893456000
}
```

The response above states that, according to the Authorization Server, the token is active and intended for use with the Resource Server identified by `https://api.orders.example`. It does **not** state that every API on the `example` domain is permitted to accept the token.

The identifiers here are examples only. In a real system, the parties must **agree in advance** on specific audience values and usage policies.

### 1.1. Comparing `aud` with other metadata

| Metadata | Question it answers | Example |
| --- | --- | --- |
| `active` | Is the token currently active according to the AS? | `true` |
| **`aud`** | **At which Resource Server is the token intended to be used?** | `https://api.orders.example` |
| `scope` | What types of operations was the token granted? | `orders.read orders.export` |
| `iss` | Which party issued the token? | `https://auth.example` |
| `client_id` | Which Client received the token? | `sales-dashboard` |
| `sub` | Which subject is the token about per grant/profile? | `user-42` |
| `exp` | At what time does the token expire? | Unix timestamp |
| `token_type` | By what type/mechanism is the token used? | `Bearer` |

**Audience is not scope.** Scope may indicate permission to read orders, but it does not indicate the token can be used at every API that has read operations. Conversely, a matching Orders API audience does not grant permission to delete orders if the corresponding scope and policy are missing.

**Audience is also not client ID.** `client_id` identifies the party issued the token; `aud` identifies the party expected to receive and process the token. In a typical client–server model, those are two different parties.

### 1.2. The audience identifier is not always the request URL

Suppose a client calls an API through a gateway:

```text
URL công khai: https://api.example/v1/orders/123
Gateway route: /v1/orders/*
Backend:       orders-service.internal
Audience ID:   https://api.orders.example
```

Audience can be a **logical identifier** URI of the Orders API, not necessarily equal to the internal hostname, public gateway URL, or URL of a specific record. If the gateway changes a route while the logical Resource Server stays unchanged, the audience can stay the same.

Do not guess the audience by taking the hostname or prefix from the path. **The AS, gateway, and RS must use the same trusted audience catalog**.

## 2. Where does opaque token audience metadata come from?

An opaque token is a string that does not allow the recipient to read claims on its own and treat them as authoritative data.

```text
opq_jB3q8N5s...opaque-reference-value...
```

When issuing a token, the Authorization Server can store an internal state record containing the audience and related attributes. The Resource Server receives AS-approved metadata back via **OAuth 2.0 Token Introspection (RFC 7662)** or a dedicated authoritative state lookup mechanism.

```mermaid
flowchart LR
    C["Client<br/>Bearer opaque token"] --> RS["Orders Resource Server"]
    RS -->|"POST /introspect<br/>xác thực RS"| AS["Authorization Server"]
    AS --> STORE[("Token state / metadata")]
    STORE --> AS
    AS -->|"active, aud, scope, exp..."| RS
    RS --> P{"Audience của Orders<br/>có khớp?"}
    P -->|Không| DENY[Từ chối]
    P -->|Có| AUTH["Kiểm tra scope và<br/>quyền tài nguyên"]
```

A reference storage model at the AS:

```text
token_lookup_key: hash-of-opaque-token
issuer:           https://auth.example
client_id:        sales-dashboard
subject:          user-42
audiences:        [https://api.orders.example]
scopes:           [orders.read]
expires_at:       ...
state:            active
grant_id:         grant-123
```

This is **not a required OAuth schema**. An AS may use a centralized token store, distributed cache, token-derived identifier, or another internal mechanism. What matters is that **audience metadata must be bound to the permissions the AS actually granted**, not fabricated arbitrarily at the RS from a client-sent header.

### 2.1. Typical introspection flow

Request sent by client to Orders API:

```http
GET /orders/123 HTTP/1.1
Host: api.orders.example
Authorization: Bearer opq_jB3q8N5s...opaque-reference-value...
```

RS asks AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Content-Type: application/x-www-form-urlencoded
Accept: application/json
Authorization: Basic <resource-server-credentials>

token=opq_jB3q8N5s...opaque-reference-value...&token_type_hint=access_token
```

AS returns an illustrative response:

```json
{
  "active": true,
  "token_type": "Bearer",
  "iss": "https://auth.example",
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "client_id": "sales-dashboard",
  "sub": "user-42",
  "exp": 1893456000
}
```

Security requirements for introspection:

1. The endpoint must be **pre-configured and trusted**, never taken from the token or the client's request.
2. Use **HTTPS/TLS** with certificate verification and corresponding trust requirements.
3. The AS must **authenticate and authorize the introspection caller** via a supported mechanism, such as confidential client authentication or mTLS.
4. The RS accepts metadata only from a valid AS response; do not treat client-asserted `X-Audience` headers, cookies, or query parameters as trusted sources.
5. Do not put Bearer tokens, client secrets, or full sensitive introspection responses into logs.
6. When the AS cannot verify or returns an invalid response, the RS must not "fill in" a favorable audience to grant access.

### 2.2. Is `aud` required in RFC 7662?

**No.** In a successful introspection response, RFC 7662 requires the **`active`** field, whereas `aud` is **optional metadata**. That creates a distinction worth remembering:

- A response like `{"active": true}` can be valid under the **introspection protocol structure**.
- However, an Orders API that needs to prevent cross-Resource-Server token reuse **cannot rely on `active: true` alone to allow access**.
- If the RS needs to check audience, it must receive `aud` or an **equivalent trusted binding** explicitly specified in the AS–RS contract.
- When required audience evidence is missing, **fail closed** instead of assuming the token works at every API.

Therefore, when integrating with an AS, do not only ask "Does the AS support introspection?" but also ask "Does the AS return reliable and consistent audience metadata for this Resource Server?".

## 3. Audience representation: single value or multiple values?

Audience can be represented by **one identifier** or **a set of identifiers**, depending on the token type and metadata contract. RFC 7662 describes `aud` as a service identifier or list of service identifiers intended to receive the token.

Single-audience example:

```json
{
  "active": true,
  "aud": "https://api.orders.example"
}
```

Multi-audience example following JSON array convention:

```json
{
  "active": true,
  "aud": [
    "https://api.orders.example",
    "https://api.reporting.example"
  ]
}
```

When designing the parser, clearly agree on:

- Does the AS use a **string**, an **array of strings**, or support both?
- Is an empty list accepted? For an API requiring audience, an empty list is **insufficient basis to grant access**.
- What is the element data type? `null`, objects, or numbers are not valid audience strings.
- Should limits on count, length, and URI type be enforced?
- Are matched values normalized by any rule or not?

**Do not automatically coerce arbitrary data types into strings** for matching; for example, the JSON object `{"value": "..."}` is not an audience string merely because it contains a `value` property.

### 3.1. Exact audience checking

The RS determines the **expected audience** from trusted configuration:

```text
expectedAudience = "https://api.orders.example"
```

A semantically correct match:

```text
tokenAudiences = normalizeTrustedAudClaim(response.aud)
if expectedAudience not in tokenAudiences:
    deny
```

Do not use prefix or substring checks:

```text
receivedAudience = "https://api.orders.example.attacker.test"

receivedAudience.startsWith("https://api.orders.example") == true
// Nhưng token KHÔNG dành cho Orders API.
```

Unless the system explicitly defines normalization rules, match **exact registered identifiers**. Be careful with trailing slashes, letter case, scheme, port, path, and aliases. Do not loosen matching merely because two URIs "look close."

### 3.2. Should one token be issued for multiple Resource Servers?

**It is possible**, if the AS and policy allow it. But it is not always advisable.

| Policy | Advantages | Risks / trade-offs |
| --- | --- | --- |
| **One audience/token** | Limits the token per API; easy to reason about blast radius | Clients may need multiple tokens for different APIs |
| **Multiple audiences/token** | One token can be used across an intended group of APIs | Increases impact if leaked; scopes must be evaluated per resource |
| **Shared audience for API facade** | Simple with one logical Resource Server fronting multiple backends | Gateway must enforce route separation and backends must properly trust the gateway |

A multi-audience token must still have **sufficient scope and permissions under each API's policy**. If Orders and Billing both accept one token, the AS should actively evaluate why access is granted to both rather than assuming sharing an AS lets them share every token.

Design principle: **the broader the audience, the larger the token reuse surface**. Prefer narrow audiences when possible, especially across business domains holding different sensitive data.

## 4. How does the AS decide the audience at token issuance?

Audience is not merely a field the AS "adds later" during introspection. It reflects the **token issuance decision**.

A typical process:

```mermaid
flowchart TD
    A[Client xin token cho resource] --> B[AS xác định client và grant]
    B --> C{Resource được đăng ký và cho phép?}
    C -->|Không| X[Từ chối hoặc xử lý theo policy]
    C -->|Có| D{Scope và subject/grant hợp lệ?}
    D -->|Không| X
    D -->|Có| E[AS chọn audience được phê duyệt]
    E --> F[AS phát hành opaque token]
    F --> G[Lưu audience cùng trạng thái token]
    G --> H[RS nhận aud qua introspection]
```

The AS needs a **registry/resource policy** specifying which Resource Servers are supported and which clients may request tokens for them. If a client sends an unfamiliar audience string, the AS must not blindly issue a token for whatever value was requested.

### 4.1. Are `resource` in RFC 8707 and `aud` the same?

**RFC 8707 — Resource Indicators for OAuth 2.0** defines the **`resource`** parameter, allowing a client to specify the Resource Server intended to be used during the token issuance flow.

Example at the token endpoint, in a flow where the AS supports that usage:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-credentials>

grant_type=client_credentials&scope=orders.read&resource=https%3A%2F%2Fapi.orders.example
```

`resource` is the **value requested by the client**. It is not proof that the client actually has rights to the resource.

After checking client, grant, scope, and policy, the AS may issue a token with the approved audience. That audience is stored in token metadata or appears as the `aud` claim in a JWT depending on token format.

Distinguish clearly:

| Stage | Field / concept | Who controls it? |
| --- | --- | --- |
| Client requests access | `resource` | Client proposes the target resource; AS must verify |
| AS makes authorization decision | Approved audience | AS determines permitted resources based on policy |
| AS stores/issues token | Audience binding | AS binds the token to the approved audience |
| RS introspects opaque token | `aud` in metadata | AS returns trusted metadata per contract |
| RS handles request | Expected audience | RS/gateway gets it from trusted route/resource config and compares |

Do not say `resource` and `aud` are **always two identical strings in every implementation**: an AS may apply aliases/canonical resource identifiers or intentional mapping policies. What is mandatory is an **explicit mapping contract, without letting the client transform values to widen the audience**.

### 4.2. When the client does not send `resource`

Not every system uses RFC 8707 or forces the client to send `resource` in every request. The AS may have a **default resource** per client registration or policy, or require the client to specify one.

**Do not infer** that omitting a resource indicator means the token is intended for all APIs. If the system supports multiple RSs, document the exact default audience and the cases that must be rejected because the target cannot be determined.

### 4.3. When the client refreshes a token

If a client uses a refresh token to obtain a new access token, the AS must check whether the request **expands resource/audience or scope beyond previously granted permissions**.

For example, a grant allowed only for Orders API must not silently turn into a token for Billing API just because the client changed `resource` in the refresh request. Changing the intended recipient may require **new authorization or an AS-approved flow**.

Similarly, when one service needs to call another API on behalf of a subject, consider **OAuth 2.0 Token Exchange (RFC 8693)** or a dedicated service-to-service mechanism so the AS issues a token with the right target audience. Do not simply forward a token meant for service A to service B if B is not a granted audience.

## 5. Audience checking flow at the Resource Server

At Orders API, a typical pipeline:

1. Determine the **protected route** and expected audience from configuration.
2. Receive a syntactically valid Bearer token, enforcing size and processing time limits.
3. Verify the opaque token via **authenticated introspection** or an unexpired, context-matching cache.
4. Require a successful response containing **`active === true`**.
5. Read `aud` per the schema contract; verify the expected audience **matches a granted value**.
6. Check that the token is within its lifetime and meets sender constraints if any.
7. Check `scope` matches the method/route.
8. Check **subject, client, tenant, and permissions on the specific resource**.
9. Allow only when all required conditions pass; otherwise reject per policy.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as Orders API
    participant AS as Authorization Server
    C->>O: GET /orders/ord-123 + opaque token
    O->>AS: POST /introspect (đúng AS, RS auth)
    AS-->>O: active=true, aud=Orders, scope=orders.read
    O->>O: So khớp audience và scope
    O->>O: Kiểm tra quyền của principal trên ord-123
    alt Tất cả điều kiện đúng
        O-->>C: 200 + dữ liệu được phép
    else Audience sai
        O-->>C: Từ chối token
    else Scope/đối tượng không đủ quyền
        O-->>C: 403 / 404 theo chính sách
    end
```

### 5.1. Parser and `aud` verification pseudocode

This is pseudocode, not a production library:

```text
function parseAudienceMetadata(rawAud):
    if rawAud is string and not empty:
        return setOf(rawAud)

    if rawAud is array:
        if rawAud is empty:
            return INVALID
        if any element is not a nonempty string:
            return INVALID
        if array exceeds allowed size or limits:
            return INVALID
        return setOfElements(rawAud)

    return INVALID

function validateOpaqueTokenForRoute(token, route):
    response = introspectViaTrustedASOrValidContextCache(token, route.context)

    if response is UNAVAILABLE:
        return DENY_WITH_DEPENDENCY_ERROR

    if response.active is not exactly boolean true:
        return DENY_INVALID_TOKEN

    audiences = parseAudienceMetadata(response.aud)
    if audiences is INVALID:
        return DENY_INVALID_TOKEN  // trừ khi có binding đáng tin tương đương

    expected = trustedRouteConfiguration(route).audienceId
    if expected not in audiences:
        return DENY_INVALID_TOKEN

    if not tokenTimeAndBindingValid(response):
        return DENY_INVALID_TOKEN

    if not requiredScopesPresentExactly(response.scope, route.requiredScopes):
        return DENY_INSUFFICIENT_SCOPE

    return CONTINUE_TO_RESOURCE_AUTHORIZATION
```

Important:

- `route.context` is trusted RS/gateway configuration, **not an audience sent by the client**.
- Handle **UNAVAILABLE** (timeouts, AS errors, unexpected HTTP statuses) separately from **INACTIVE** (`active: false`). Do not turn a timeout into ALLOW.
- `parseAudienceMetadata` is strict to avoid type-coercion bugs, though the actual schema must follow the agreed contract. If the AS does not provide `aud`, an alternative mechanism must be explicit and carry equivalent trust guarantees.
- Audience matching is **one validation step**, not a substitute for scope or data permission checks.

### 5.2. Why must audience checking be independent of scope?

Imagine a token:

```json
{
  "active": true,
  "aud": "https://api.billing.example",
  "scope": "orders.read"
}
```

If Orders API only looks for `scope=orders.read` and ignores `aud`, it may **accept a token issued for Billing API**. This is a form of **cross-resource token replay**: a token valid in one place is presented elsewhere and receives unintended access.

Conversely, a token with the right Orders audience but `orders.read` scope **must not be used to DELETE an order** if `orders.delete` is required.

| `active` | Orders audience? | Operation scope? | Object permission? | Result |
| --- | --- | --- | --- | --- |
| `false` | Irrelevant | Irrelevant | Irrelevant | Reject token |
| `true` | No | Yes | Yes | **Reject token** |
| `true` | Yes | No | Yes | Reject operation |
| `true` | Yes | Yes | No | Reject resource |
| `true` | Yes | Yes | Yes | May allow, if other conditions pass |

## 6. Multiple Resource Servers sharing one AS

Suppose three APIs all trust `https://auth.example`:

| Resource Server | Audience ID | Example scope |
| --- | --- | --- |
| Orders API | `https://api.orders.example` | `orders.read` |
| Billing API | `https://api.billing.example` | `billing.read` |
| Profile API | `https://api.profile.example` | `profile.read` |

Same issuer does **not** mean same audience. Orders API must reject a token intended solely for Billing API, even if the token is unexpired and the AS responds `active: true`.

### 6.1. Scenario where a token is presented to the wrong API

The client receives:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "sub": "user-42"
}
```

If the client attempts to call:

```http
GET /invoices/inv-123 HTTP/1.1
Host: api.billing.example
Authorization: Bearer opq_orders_token_example
```

Billing API must check expected audience `https://api.billing.example`. Since it does not appear in the token audiences, the request is rejected.

The AS **may also** enforce caller-based introspection policies and report the token inactive or restrict metadata for unauthorized RSs. However, the RS **should not skip audience checks merely by trusting that the AS will always block all cross-API tokens on its own**; define the contract explicitly.

### 6.2. When a gateway receives requests for multiple backends

```text
https://api.example/orders/*  -> Orders Service
https://api.example/billing/* -> Billing Service
```

Possible implementations:

**Option A — Per-backend audience:** the gateway selects the route and checks the matching `aud`; the backend continues verifying gateway context and object permissions.

**Option B — Shared logical audience of the API facade:** the gateway acts as the logical Resource Server and enforces route and scope policies; backends depend on an internal trust contract. This can work, though the risk of overly broad token scope must be evaluated.

In both cases:

- **Do not use a client-supplied audience header to determine the protected route.**
- The gateway must **strip/overwrite self-asserted identity headers** before forwarding verified metadata.
- Backends must authenticate the **gateway origin** (mTLS/service identity, signed internal token, controlled network) and block direct calls through bypass paths.
- Backends still check owner, tenant, ACL, and business permissions of the resource.

### 6.3. Multi-tenant: right audience is not enough

A token intended for Orders API may be permitted only within **tenant A**. A token with Orders audience does not mean access to every tenant or every order.

```text
ALLOW =
    tokenActive
    AND audienceMatchesOrders
    AND containsExactScope("orders.read")
    AND verifiedTenantAllowsRequestedOrder
    AND subjectHasPermissionOnOrder
```

Tenant information must come from the AS, a trusted entitlement source, or a verified policy mechanism. Do not take a client-asserted `tenant_id` as proof of authorization.

## 7. Comparing audience metadata of opaque tokens and JWTs

Even though both involve audience, how a Resource Server obtains evidence differs.

| Aspect | Opaque access token | Signed JWT access token (JWS) |
| --- | --- | --- |
| Where does the token hold audience? | In metadata/state managed by the AS | Usually in the signed `aud` claim |
| How does the RS read audience? | Introspection or trusted state lookup | Read claims **after verifying signature** |
| Source of trust | Authenticated AS/introspection, context-matching result | Valid issuer, algorithm/signing key, profile, and claims |
| Early revocation | AS can return `active: false` on a fresh check | Offline signature/`exp` does not know revocation on its own |
| Cache | Introspection result has TTL; can become stale | Usually caches JWKS/keys; token re-checks claims itself |
| Typical mistake | Trusting `active: true` while ignoring `aud`; wrong-caller cache | Decoding payload or verifying signature while forgetting `aud` |
| Final condition | Scope and resource permissions must still be checked | Scope and resource permissions must still be checked |

Under **RFC 7519**, a JWT's `aud` can be a string or an array of strings. For a JWT access token under the **RFC 9068** profile, the Resource Server must verify the token was issued for the audience it represents, along with related profile conditions.

**Do not confuse an access token with an ID token** merely because both can be JWTs with an `aud` claim. An ID token belongs to the OpenID Connect authentication context and typically has the client as its audience; it is not by itself a valid access token to call a protected API.

## 8. How can introspection caching affect audience metadata?

Caching introspection results reduces round trips to the AS and improves latency. However, it makes the RS use a **snapshot of state from when the cache entry was created**, including audience metadata and `active` status.

### 8.1. Caching results in the right context

A reference cache key:

```text
cacheKey = HMAC(cacheKeySecret, rawOpaqueToken)
           + configuredIssuerNamespace
           + introspectionCallerOrResourceContext
```

This is an implementation idea, not a required structure. Two important security points:

1. **Do not put raw Bearer tokens in cache keys easily captured by logs/metrics**; use HMAC or an appropriate derived identifier and protect the cache.
2. **Do not use a result received for caller/resource A to grant access at caller/resource B** if the AS restricts metadata by caller or audience policy. If sharing a cache, prove the verified context is equivalent and still match audience on every request.

### 8.2. TTL and token lifetime

When the response contains `exp`:

```text
remaining = max(0, exp - now - clockSkewMargin)
cacheTtl  = min(configuredMaxTtl, remaining)
```

Values use the same Unix seconds unit. If the AS does not return `exp`, the RS needs a finite TTL per contract or must avoid caching active results for sensitive operations.

**Do not use expired cache** to allow a token when the AS fails. An `active: true` cache entry does not guarantee the token is still active at present if it was revoked or the grant changed.

### 8.3. Can audience change after token issuance?

A token issued with a specific audience should have **stable permission semantics** per contract. However, the AS can change policies, disable grants, block a Resource Server, or revoke the token. Some introspection implementations may reflect current state/policy different from issuance time.

For strict systems, an existing token should not be "shifted" to a broader audience simply by changing RS configuration or overwriting cached metadata. If a token needs to be issued for a new Resource Server, **make a new authorization decision**, such as token exchange or an appropriate token request flow.

**Cache invalidation** can be used when the AS revokes a token or changes related policies, though multiple replicas, duplicate events, lost events, and update ordering must be handled. Cache latency determines when RSs actually stop accepting an invalidated token.

### 8.4. Example of revocation while cache is valid

| Time | Event | Possible behavior |
| --- | --- | --- |
| 10:00:00 | RS introspects and caches `active: true, aud: Orders` for 30 seconds | Token passes Orders audience check |
| 10:00:02 | AS revokes token | AS state becomes inactive |
| 10:00:10 | Client resends token to Orders API | RS may still use stale cache if policy permits |
| 10:00:30 | Cache expires, RS introspects again | Receives `active: false`, rejects |

A 30-second TTL is only an example. For an API requiring revocation to take effect within **5 seconds**, a longer TTL without active invalidation is insufficient.

## 9. Fail closed when audience metadata is missing or AS fails

When the RS lacks sufficient evidence about audience, the safe solution is **do not grant access**. Still, distinguish a **rejected token** from **verification infrastructure being down**.

| Situation | Meaning | Handling |
| --- | --- | --- |
| `active: false` | AS reports token is inactive | Reject token |
| `active: true`, matching `aud` | Audience condition met | Continue scope/resource permissions |
| `active: true`, wrong `aud` | Token not intended for this API | Reject token |
| `active: true`, missing `aud` | Optional metadata per RFC, but may be required by contract | Do not grant access unless equivalent trusted binding exists |
| `aud` is object/number or typed array invalid | Response violates AS–RS schema | Do not grant access; log alert |
| AS timeout/HTTP 5xx, no valid cache | No current evidence | Do not grant access; dependency error |
| AS returns HTTP 401 due to wrong RS credentials | Introspection caller error | Do not grant access; investigate integration |
| Metadata cache expired, AS error | Stale result is no longer permitting evidence | Do not use expired cache |
| Gateway forwards client-asserted `X-Audience` | Metadata lacks trusted source | Must not trust |
| Right audience but missing scope | Insufficient operation permissions | Return 403 when appropriate |

**Fail closed** means not letting the request into the data-processing path when basis is missing. It does not mean every error must return 401. For example, **503 Service Unavailable** may be appropriate when introspection is temporarily unavailable, whereas a wrong-audience token is handled as a token unsuitable for the API.

### 9.1. HTTP errors for audience mismatch

Under **RFC 6750**, when a token is not accepted at the current Resource Server, the API typically uses **401 Unauthorized** with a Bearer challenge and `invalid_token` when appropriate:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

If the token is valid for the API but lacks the required scope, **403 Forbidden** with `insufficient_scope` is typically used:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.read"
Cache-Control: no-store
```

If the token has the right audience/scope yet the user lacks permission on a specific record, the API may return 403 or 404 per a policy to avoid disclosing resource existence.

### 9.2. Protecting the AS from bogus requests

An attacker can send floods of random opaque tokens to the API, forcing the RS to introspect every request and creating heavy load. Enforce header size limits, rate limits, timeouts, connection pools, concurrency limits, and controlled retries. Positive caching with TTL and bounded short negative caching can be used, but **never treat an AS error as `active: true`**.

## 10. Common mistake scenarios with audience metadata

### Mistake 1 — Checking only `active`

```text
if introspection.active == true:
    allow()  // SAI: chưa kiểm tra audience và quyền.
```

Even when the AS confirms the token is active, it may be meant for another API. The RS must compare `aud` against its registered expected audience.

### Mistake 2 — Trusting an `aud` string sent by the client

Client calls `GET /orders` and adds `X-Audience: https://api.orders.example`. This header **does not authenticate** the access token's audience. Only metadata from the AS/trusted source may be used to make decisions.

### Mistake 3 — Matching URIs by prefix

`https://api.orders.example.attacker.test` starts with `https://api.orders.example` yet **is not the same audience**. Match exact identifiers or agreed normalization rules; do not use substring/prefix checks.

### Mistake 4 — Confusing client audience with Resource Server

`client_id=sales-dashboard` does not say whether the token may be used at Orders API. `sub=user-42` also does not say which API is the intended target. `aud` or an equivalent binding must be checked.

### Mistake 5 — Using one token with too many audiences

A token issued for both Orders and Billing at once can be abused at both APIs if leaked. Identify cases that genuinely need multi-audience, issue minimal scopes, and bound lifetimes.

### Mistake 6 — Not distinguishing routes at the gateway

A gateway may process `/orders/*` and `/billing/*` through a single shared parser. If it only checks that the token is active and forwards, an Orders token can reach Billing without audience validation. Route policy must specify the exact audience.

### Mistake 7 — Context-wrong caching

An introspection result for Orders is reused at Billing without re-matching audience or checking caller context. Caches need namespaces/context and must still verify audience on every request.

### Mistake 8 — Skipping resource permissions

Right Orders audience and `orders.read` scope do not give a user permission to read all orders. The RS must also verify tenant, owner, ACL, and current business policy.

### Mistake 9 — Reading `aud` from an opaque token like a JWT

An opaque token is not trustworthy claims data for the RS to parse on its own. Do not trust a substring that appears to contain `aud` or decode an undisclosed internal structure as a protocol.

### Mistake 10 — Using `aud` of an unverified JWT

A JWT payload can be decoded without keys; an attacker can craft a payload with any desired `aud`. Verify signature, issuer, algorithm/key, and related claims **before** trusting `aud`.

## 11. Test suite for audience metadata

| Scenario | Expected result |
| --- | --- |
| Opaque token active, `aud` matches Orders, sufficient scope and permissions | RS allows |
| Opaque token `active: false` even with matching `aud` | RS rejects |
| Token active, `aud` Billing sent to Orders | RS rejects |
| `aud` wrong type: number/object/null | RS does not grant access |
| `aud` absent, yet RS requires audience and has no equivalent binding | RS does not grant access |
| `aud` array containing Orders and another API, policy permits | RS continues checking other conditions |
| `aud` array not containing Orders | RS rejects |
| `aud` is an empty array | RS does not grant access |
| `aud` array contains a non-string element | RS does not grant access under strict schema |
| `aud` has hostname `api.orders.example.attacker.test` | Must not match via prefix |
| `aud` has trailing slash differing from registered ID | Accept only if normalization contract explicitly specifies |
| Right audience but missing scope `orders.read` | RS rejects operation |
| Right audience/scope but wrong tenant or owner | Backend rejects resource |
| Client requests unregistered `resource` | AS rejects token request |
| Client alters `resource` on refresh to exceed grant | AS does not expand audience against policy |
| Service A forwards a token meant only for A to B | B rejects if audience B is absent |
| Gateway routes to Billing using Orders audience policy | Test detects misconfiguration, does not falsely allow |
| Orders cache used at caller Billing | Must not skip audience/context matching |
| Token revoked, active cache still within TTL | Measure revocation latency per TTL/invalidation |
| AS timeout and no valid cache | Do not grant access, report service error |
| AS HTTP 200 but missing `active` | Do not grant access |
| Properly signed JWT, wrong `aud` | JWT RS rejects |
| Unverified JWT whose payload has right `aud` | RS does not trust payload |
| Multi-tenant sharing Orders audience but different tenant user | RS rejects cross-tenant access |

Additionally measure **audience mismatch count**, missing metadata errors, invalid `resource` queries, cache hit/miss ratios, introspection latency, cross-resource replay occurrences, and time for revocations to reflect across RSs. Do not log verbatim Bearer tokens in audits/traces.

## 12. AS–RS contract checklist for audience

Before taking the system to production, agree on:

1. **Canonical audience identifiers:** what URI/ID each Resource Server has, whether aliases exist, when they change, and who governs them?
2. **Audience source:** how the AS registers resources; whether `resource` per RFC 8707 is used; if `resource` is missing, what default applies?
3. **Request privileges:** which clients/grants/tenants may request tokens for which audiences; which scopes are valid on each resource?
4. **Response format:** whether introspection returns `aud`, as string or array, exact schema, and data limits?
5. **Caller visibility:** which Resource Servers may introspect tokens and receive metadata; whether returning `active` depends on caller/audience?
6. **Validation at RS:** how expected audience is determined from route, exact matching rules, and rejection conditions when metadata is missing/malformed?
7. **API gateway:** how the gateway maps routes to audiences; how backends receive trusted context; how bypass paths are blocked?
8. **Additional authorization:** whether scope, tenant, subject/client, and resource permissions are checked independently of audience?
9. **Lifecycle:** whether expiration/revocation/refresh/token exchange preserves audience boundaries?
10. **Cache and fault tolerance:** TTL, caller namespace, invalidation, revocation latency bounds, and fail-closed when AS is unavailable?
11. **Testing & observability:** negative tests for wrong audience, wrong type, multi-audience, cross-RS cache, gateway config, and identifier changes?
12. **Data protection:** TLS, introspection authentication, redacting tokens/credentials in logs, metadata authorization, and controlled auditing?

**Conclusion:** Audience metadata answers the question **"Which Resource Server is this access token intended to be used at?"**. With opaque tokens, the Resource Server usually obtains the answer from the **Authorization Server via introspection**; `aud` is **optional under RFC 7662 yet can be required under the API's security contract**. Only when a token is **active, has the matching audience, sufficient scope, is unexpired, and the subject has permissions on the specific resource** may the Resource Server allow the request. Caching, revocation, and error handling must preserve that boundary rather than letting tokens be used outside their granted scope.

### Standard reference documents

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** OAuth roles, access token, scope, and grant.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer header and `invalid_token`, `insufficient_scope` responses.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active` and `aud` in introspection metadata.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** `resource` parameter and identifying the Resource Server intended to receive the access token.
- **RFC 8693 — OAuth 2.0 Token Exchange:** issuing a new token for an approved audience/resource.
- **RFC 7519 — JSON Web Token (JWT):** semantics of the JWT `aud` claim.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** verifying audience in JWT access tokens.
- **RFC 8725 — JSON Web Token Best Current Practices:** safely verifying issuer, key, algorithm, and audience.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revoking tokens and updating state.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** OAuth 2.0 security recommendations.
