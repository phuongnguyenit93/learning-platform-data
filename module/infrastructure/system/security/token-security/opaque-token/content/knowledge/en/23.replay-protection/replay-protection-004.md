# Restricting Audience

## Lesson Objectives

After the **"Restricting Audience"** lesson in the **"Replay protection"** chapter, you can:

- Explain **token replay** and **cross-resource token substitution** attacks in OAuth 2.0 systems using opaque access tokens.
- State clearly **what audience restriction protects** and its limits: a token intended for API A will not be accepted by API B, yet an exposed Bearer token can still be replayed **at API A itself** if no other constraint exists.
- Distinguish **audience**, **scope**, **issuer**, **client_id**, **subject**, and **object-specific business permissions**.
- Use the **resource indicator** concept per RFC 8707 when a Client requests a token; understand that the Authorization Server (AS) must **decide the actual granted audience**, without trusting Client-supplied values at the Resource Server (RS).
- Describe how an RS verifies the audience of an **opaque access token** via **RFC 7662 Token Introspection**, where `active: true` is not enough to allow a request.
- Design narrow audiences for APIs, gateways, microservices, and service-to-service call paths; avoid forwarding tokens to an RS that is not an intended target.
- Recognize the need for **sender-constrained access tokens** such as mTLS-bound tokens per RFC 8705 or DPoP per RFC 9449 when needing to curb token thieves replaying at the right audience itself.
- Assess risks of multi-audience, caching, revocation, expiration, introspection failures, and multi-region deployment incidents.
- Apply runbooks, test matrices, and observability metrics to detect and limit cross-API token replay.

## 1. The problem: a valid token sent to the wrong resource

Imagine a system with three APIs:

| Resource Server | Function | Logical audience |
|---|---|---|
| **orders-api** | View, create, and cancel orders | `orders-api` |
| **payments-api** | View payments, capture funds, and refund | `payments-api` |
| **inventory-api** | View and adjust stock | `inventory-api` |

The **Authorization Server** issues an opaque Bearer token to an order-viewing app. The token has metadata:

~~~json
{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893492600
}
~~~

If the token leaks, an attacker can try presenting it to both `orders-api` and `payments-api`. If **`payments-api` only looks at `active: true` and fails to check the audience**, `payments-api` risks accepting a token **not issued for itself**.

That is a form of **cross-resource token replay/token substitution**: a credential valid in context A is brought into context B to try to cross trust boundaries.

**Audience restriction** prevents this situation via the principle: *Each RS only accepts tokens bound to a trusted audience meant for that RS or the resources it serves.*

### 1.1. Same token, two different places of use

~~~text
Token O:
  active = true
  aud    = ["orders-api"]
  scope  = "orders:read"

Request 1:
  GET /orders/123
  Host: orders-api
  => Qua được bước audience, còn phải kiểm tra scope và quyền đơn hàng.

Request 2:
  GET /payments/456
  Host: payments-api
  => Bị từ chối ở bước audience, dù Token O còn active.

Request 3:
  GET /orders/999
  Host: orders-api
  => Audience đúng, nhưng vẫn phải kiểm tra user-42 có quyền xem đơn 999.
~~~

**Two distinct conclusions:** Restricting audience **reduces the scope of services where a token can be replayed**, yet **does not guarantee a request at the right audience was sent by the legitimate token holder**.

## 2. What is replay and how far does audience restrict it?

### 2.1. Bearer tokens are credentials that can be re-presented

Per [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750), any party possessing a Bearer token can present it to request access, without needing to prove possession of a separate private key unless an additional sender-constraint mechanism exists.

A scenario:

1. `shopping-web` requests an opaque access token for `orders-api`.
2. The token leaks via proxy logs, XSS, a compromised machine, or an insecure channel.
3. The attacker copies the token value.
4. The attacker attempts to call `orders-api` and `payments-api`.
5. If the RS checks audience strictly, `payments-api` rejects because it is not the token's target.
6. **`orders-api` still risks accepting** the token if it has not expired/been revoked, has a matching scope, and the attacker picks an object within granted permissions.

Audience does not provide **proof of possession** of the original Client; it only constrains the **target** where the token is used.

### 2.2. Classifying replay to choose the right countermeasures

| Attack type | Example | Does audience restriction help? | Additional defense needed |
|---|---|---|---|
| **Cross-API replay** | Token issued for `orders-api` sent to `payments-api`. | **Yes**, if `payments-api` checks audience properly. | Scope and object permissions, AS/RS trust boundary. |
| **Cross-environment replay** | Staging token sent to production. | **Yes**, when audience/issuer are separated and verified accurately. | Environment isolation, issuer config, separate keys/AS if appropriate. |
| **Same-audience Bearer replay** | Stolen `orders-api` token reused at `orders-api`. | **Insufficient**. | Token TTL, sender constraints, revocation, leak prevention, anomaly detection. |
| **Business request replay** | Resending a payment/refund command with a valid token. | **Not** blocked by audience alone. | Idempotency key, transaction state, deduplication, business policy. |
| **Refresh-token replay** | Used RT1 reused to request a new access token. | Not purely an access token audience issue. | Refresh token rotation/sender constraint, reuse detection. |
| **DPoP proof replay** | Proof JWT resent to the same endpoint. | Access token audience is insufficient. | Check proof `jti`, `iat`, `htm`, `htu`, nonce per RFC 9449. |

Therefore, **state your security objective specifically**: "Cannot use an `orders-api` token at `payments-api`" differs from "Cannot use a leaked `orders-api` token at `orders-api`."

## 3. Audience, scope, and subject are independent axes

Four minimum questions when an RS handles a Bearer request:

| Question | Mechanism | Example |
|---|---|---|
| **Does a trusted source confirm the token is active?** | `active`, issuer/AS, expiration, revocation status | AS returns `active: true`. |
| **Is the token meant for this API?** | **Audience** | `aud=["orders-api"]` at `orders-api`. |
| **What actions is the token permitted to perform?** | **Scope** | `scope="orders:read"` for GET orders. |
| **Which records can the Client/subject access?** | Tenant/object authorization | `user-42` must not view orders belonging to `user-99`. |

**`client_id`** indicates the Client recorded by the AS at token issuance. **`sub`** represents the subject per grant/profile. **`iss`** identifies the issuer. None of these attributes substitutes for checking audience.

Examples of faulty reasoning:

- `scope=orders:read` **does not itself prove** the audience is `orders-api`.
- A token with `aud=orders-api` **does not automatically** hold scope to cancel orders.
- Same `iss` or `client_id` **does not mean** every RS trusting the AS can use the token.
- An active token with right audience/scope **is not automatically** allowed to read every record on that API.

### 3.1. Decision model for an RS

~~~text
ALLOW(request) =
    trustedIntrospectionResult
    AND activeIsExactlyTrue
    AND timeConstraintsValid
    AND receivingResourceServerIsInAllowedAudience
    AND endpointScopePolicySatisfied
    AND senderConstraintValidIfRequired
    AND objectAndTenantAuthorizationSatisfied
~~~

The expression above is a **conceptual model**. Depending on the API type, you may also need to check session, `nbf`, grant characteristics, transaction limits, payment status, and risk policy.

**Audience should be checked before trusting scope metadata to grant access**. A matching scope name cannot "rescue" a token sent to the wrong API.

## 4. Where are opaque access tokens bound to an audience?

An opaque access token is typically an **unpredictable handle**. The Resource Server does not need to—and should not—guess the audience from token prefixes or length.

~~~text
Client nhận:
    access_token = opq_<random-secret>

AS quản lý trạng thái:
    token_lookup_key
    client_id
    subject/grant
    scopes
    audiences
    expiration/revocation
    sender-binding (nếu có)

RS nhận Bearer token:
    xác minh qua AS introspection
    đối chiếu audience của chính mình
~~~

There is no opaque token format required to carry `aud` inside the string itself. Audience can live in the token database, grant state, session, or another AS state source.

### 4.1. Example AS metadata storage

~~~json
{
  "token_id": "internal-record-782",
  "client_id": "shopping-web",
  "subject_id": "user-42",
  "audiences": ["orders-api"],
  "scopes": ["orders:read"],
  "issued_at": "2030-01-01T10:00:00Z",
  "expires_at": "2030-01-01T10:10:00Z",
  "revoked_at": null
}
~~~

This is an **illustrative schema**, not a standard OAuth data template. In production, do not use sequential internal IDs or predictable keys as raw Bearer tokens. Tokens should be generated with a **CSPRNG** and stored with a protected lookup key/digest per AS design.

### 4.2. Audience is an AS-granted attribute, not a Client-set header

If a Client sends:

~~~http
GET /payments/456 HTTP/1.1
Host: api.example.test
Authorization: Bearer opq_example_orders_token
X-Audience: payments-api
X-Scopes: payments:refund
~~~

`payments-api` **must not trust** the two headers `X-Audience` and `X-Scopes` attached by the Client. They do not change metadata granted by the AS.

Audience must be verified from a **trusted source**; a gateway passing metadata to a backend must have a mechanism ensuring headers/identity context **cannot be spoofed by the Client**.

## 5. Client requesting target resource with RFC 8707

[RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707) defines the **`resource`** parameter for a Client to indicate the target resource when interacting with the AS, if the AS supports it.

Example confidential Client requesting a token using the client credentials grant:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-authentication>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=orders%3Aread&resource=https%3A%2F%2Fapi.example.test%2Forders
~~~

In which:

- **`grant_type`** specifies the grant being used.
- **`scope=orders:read`** is the **requested** permission scope.
- **`resource=https://api.example.test/orders`** is the **requested target Resource Server/resource**.
- The AS authenticates the Client and checks **whether the Client is allowed to request a token for that resource and scope**.
- The AS **decides the actual granted audience/metadata**, and may reject invalid resource requests or narrow scopes.

`resource` per RFC 8707 is typically expressed as an **absolute URI without a fragment**. An AS may map this URI to a logical audience identifier like `orders-api` under the **AS–RS contract**. There is no universal rule that the URI must appear verbatim in the `aud` field across all implementations.

### 5.1. `resource` is not self-granted permission

A Client can send:

~~~text
resource = https://api.example.test/payments
scope    = payments:refund
~~~

That **does not mean the AS must grant** refund permission. The AS can reject because the Client is not allowed to call `payments-api` or cannot be granted `payments:refund`.

Do not trust `resource` on a token request as proof that the client is authorized. It is an **input request**, and AS policy is the deciding authority.

### 5.2. Not every AS supports `resource`

Some OAuth products use separate audience registration mechanisms, or non-RFC-8707 `audience` extensions. When designing:

1. Identify which parameters the **AS actually supports**.
2. Register the resource/audience catalog on the AS and RS.
3. Specify how URIs map to audience IDs if applicable.
4. Do not invent an `audience` parameter and treat it as standard behavior across every AS.
5. Never let Clients pick a "wildcard" audience unapproved by the AS.

### 5.3. One token per resource reduces blast radius

Comparing options:

| Option | Where the token can be validly presented | Trade-offs |
|---|---|---|
| Token O has only `aud=["orders-api"]` | `orders-api`. | Fewer places to replay, yet Client must obtain separate tokens for other APIs. |
| Token P has only `aud=["payments-api"]` | `payments-api`. | Isolates token exposure at another sensitive API. |
| Token has `aud=["orders-api","payments-api"]` | Both RSs if scope/policy match. | Replay surface increases; requires strict resource-specific policies. |
| Token lacks trusted audience and RS does not check | No clear target boundary. | Risk of cross-resource token substitution; **should not be deployed**. |

**Prefer narrow audiences based on actual need**. Single-audience tokens are not mandatory in every case; however, if multi-audience is used, assess that one exposed token affects **all RSs** for which it was issued.

## 6. Resource Server verifies audience via RFC 7662

With opaque access tokens, the RS typically queries the AS using [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662). This is a **channel between components authenticated/authorized by the AS**, not a place for an SPA to send the RS's introspection secret.

### 6.1. Introspection request

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-rieng-cua-orders-api>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_example_orders_token&token_type_hint=access_token
~~~

- The **`token`** parameter is required; its actual value must be properly **form-encoded**.
- **`token_type_hint`** is only an optional hint, and does not itself verify token type.
- Introspection credentials belong to the **RS**, not the client secret of the `shopping-web` application.
- The RS must use the AS endpoint from **trusted configuration**, verify TLS, and never send Bearer tokens to a Client-specified URL.
- Do not log raw tokens, introspection request bodies, RS credentials, or HTTP Authorization headers.

### 6.2. Introspection response for a valid token

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "iss": "https://auth.example.test",
  "exp": 1893492600,
  "token_type": "Bearer"
}
~~~

Per RFC 7662:

- **`active`** is a **required** field of type **Boolean**.
- **`scope`, `aud`, `iss`, `exp`** and other metadata are **optional**.
- **`scope`**, if present, is a space-delimited **string** of scope-tokens.
- **`aud`**, if present, identifies the token's intended audience per the applicable contract/standard data type.
- **`active: true`** only confirms the AS considers the token active under policy at query time; **does not automatically permit every API**.

**Do not assume missing `aud` = accepted by every RS.** If API policy mandates audience, the RS must have other explicitly designed trusted proof or **reject**.

### 6.3. Inactive tokens and callers not permitted metadata disclosure

When a token does not exist, has expired, was revoked, or the AS does not disclose information about this token to the RS, the AS may return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

An AS may **withhold the audience of a token issued for API A** when API B introspects it; returning `active:false` instead. Hence, the RS must not expect the AS to always display metadata of tokens outside its lookup authority.

**HTTP 200 from introspection does not equate to an active token**. The RS must read the exact Boolean `active`, and check audience and scope per policy.

If introspection returns **HTTP 401/403 due to wrong RS credentials**, timeout, 429, or 5xx, that is a **verification/availability error**, not a conclusion that the token is `active:false` or `active:true`.

### 6.4. Example verification algorithm at RS

~~~text
authorizeRequest(request, routePolicy):
    token = extractSingleBearerToken(request)
    if token missing:
        return 401 Bearer challenge

    try:
        info = trustedIntrospectionOrApprovedCache(token, receivingRS)
        validateResponseSchema(info)
    catch as_timeout, as_auth_failure, invalid_response, as_unavailable:
        failClosedWithDependencyError()

    if info.active is not exactly true:
        return 401 invalid_token

    if not trustedAudienceContains(info.aud, receivingRS.audienceId):
        return 401 invalid_token

    if info.exp exists and now >= info.exp:
        return 401 invalid_token

    if not routePolicy.scopesSatisfiedBy(info.scope):
        return 403 insufficient_scope

    if not senderBindingValidWhenRequired(token, request, info):
        return 401 invalid_token

    if not objectAuthorizationAllows(info, request.resource):
        return 403 or 404 according to policy

    return processRequest()
~~~

This is **pseudocode**; add checks for issuer/AS, `nbf`, token class, client/grant, multiple ASs, rate limits, and retries/caching matching the implementation. **Wrong audience is typically handled as an invalid token for the current RS**, whereas a valid, right-audience token lacking scope is typically **403 `insufficient_scope`**.

## 7. Check audience exactly; do not use approximate matching

Audiences are often identified by strings or URIs. A dangerous mistake:

~~~javascript
// SAI: token cho orders-api-test có thể bị nhận ở orders-api.
if (introspection.aud.startsWith("orders-api")) {
  allow();
}
~~~

Similarly, do not use:

~~~text
tokenAudience.includes(expectedAudience)
host.endsWith("example.test")
audience.startsWith("https://api.example.test")
~~~

to guess a matching audience. Those approaches can cause **cross-environment/cross-resource audience confusion**.

### 7.1. Matching against a normalized audience set

TypeScript example illustrating a **defined AS–RS contract** where `aud` is a string or string array:

~~~typescript
type IntrospectionMetadata = {
  active: boolean;
  aud?: string | string[];
  scope?: string;
  exp?: number;
  iss?: string;
};

function parseAudiences(raw: unknown): Set<string> {
  if (typeof raw === "string" && raw.length > 0) {
    return new Set([raw]);
  }
  if (Array.isArray(raw) && raw.length > 0 &&
      raw.every((s) => typeof s === "string" && s.length > 0)) {
    return new Set(raw);
  }
  throw new Error("audience_missing_or_invalid");
}

function audienceMatches(
  raw: unknown,
  expectedAudience: string
): boolean {
  return parseAudiences(raw).has(expectedAudience);
}

console.log(audienceMatches(["orders-api"], "orders-api")); // true
console.log(audienceMatches(["orders-api-test"], "orders-api")); // false
console.log(audienceMatches(["payments-api"], "orders-api")); // false
~~~

The code only checks the audience **already received via a trusted introspection result**. It does not verify the AS, token, expiration, or scope itself. **Never take `expectedAudience` from a Client-supplied header.** The RS must know its own audience from protected configuration, possibly per route if a gateway serves multiple APIs.

### 7.2. Scopes do not use substring matching

Per [RFC 6749, Section 3.3](https://www.rfc-editor.org/rfc/rfc6749#section-3.3), scope-tokens are separated by SPACE, and scope names are case-sensitive.

~~~text
scope="orders:read:any" không tự chứa scope-token "orders:read".
scope="Orders:Read" không bằng "orders:read".
scope="orders:write" không mặc nhiên bao hàm "orders:read".
~~~

Once the audience matches, the RS must still match scope-tokens with **exact match** or explicit AND/OR policy; never grant permissions via `string.includes("read")`.

## 8. Designing audiences for environments and trust domains

A system typically has dev, staging, production, and multiple tenants. **Audience restriction must serve boundary separation**, not merely separating APIs within one environment.

### 8.1. Cross-environment token replay

Suppose:

~~~text
STAGING:
  issuer  = https://auth-staging.example.test
  aud     = orders-api-staging

PRODUCTION:
  issuer  = https://auth.example.test
  aud     = orders-api-production
~~~

Production `orders-api` must trust only the issuer/AS configured for production and the exact production audience. Do not accept staging tokens merely because `client_id` or scope names match production.

If intentionally sharing an AS across environments, cleanly separate audiences/resources, Client registrations, permissions, and data planes. **Same issuer does not permit skipping audience**.

### 8.2. Multi-tenant may require additional constraints

A token with audience `inventory-api` does not automatically have permission to access `tenant-B` if the Client was only authorized for `tenant-A`.

Architectural options:

- Separate audience per **Resource Server**, combined with trusted tenant claim/policy/ACL;
- Separate audience/resource per tenant when the threat model and configuration truly require it;
- Token exchange or requesting a new token for the appropriate tenant/resource;
- RS enforcing tenant isolation at the database query layer.

Do not use a tenant ID in a URL or a Client-asserted header as proof of authorization. **Audience does not replace object permissions or tenant isolation.**

### 8.3. Service-level or endpoint-level audience?

Typically an audience corresponds to **a Resource Server or a resource boundary**; scopes and endpoint policies define internal operations.

~~~text
aud = orders-api
scope = orders:read
GET /orders/123 -> có thể đủ scope, vẫn cần object check

aud = orders-api
scope = orders:read
POST /orders/123/cancel -> thiếu orders:cancel
~~~

Finer-grained audiences can be designed when truly distinct security domains exist, yet **every URL/HTTP route does not necessarily need its own audience**. Too many audiences can make it hard for Clients to request/cache tokens and cause misconfigurations; too few audiences widen the replay surface. Balance by Resource Server boundaries, ownership, data, and risk level.

## 9. Multi-audience: when is one token accepted at multiple APIs?

An AS may issue a token with multiple audiences if policy allows. For example:

~~~json
{
  "active": true,
  "scope": "orders:read inventory:read",
  "aud": ["orders-api", "inventory-api"],
  "client_id": "reporting-worker"
}
~~~

In that case, the token can be **evaluated by both `orders-api` and `inventory-api`**. Yet each RS must still verify `active`, its own audience, endpoint scope, and business permissions. **Multi-audience does not mean a single scope applies identically across all APIs.**

### 9.1. Reasons to limit multi-audience

If the token above leaks, an attacker can try both APIs. A token with only `aud=["orders-api"]` would be rejected by `inventory-api` at the audience layer.

| Criterion | One audience per token | One token with multiple audiences |
|---|---|---|
| **Blast radius if token leaks** | Limited to one granted RS/resource. | Can impact multiple RSs/resources. |
| **Client token management** | Requires separating tokens by audience and scope. | Can reduce token count yet increases aggregate privilege. |
| **Grant control at AS** | Clear per granted resource. | Must check Client permissions across every resource. |
| **Control at RS** | Checks single audience and API scope. | Checks matching audience in list, per-API policy. |
| **Per-API revocation** | Can invalidate tokens meant for just one API. | Revoking the whole token impacts multiple APIs. |
| **Token substitution risk** | Lower when RS checks properly. | Broader valid presentation surface per granted privileges. |

**Design recommendation:** For payments/refunds and sensitive operations, prefer narrow tokens with separate audiences and minimal scopes. Use multi-audience only when there is a proven need, threat-model evaluation, and clear AS/RS contract.

### 9.2. Multi-audience must not be formed by Client string concatenation

Do not trust a value like:

~~~http
X-Requested-Audience: orders-api,payments-api
~~~

in a request to an RS to expand privileges. Audience must be **confirmed by the AS in token state**; the RS has no authority to "upgrade audience" after seeing a self-asserted header.

Even in a token request per RFC 8707, a Client can request multiple resources, yet **the AS must permit them per policy**; not all are granted by default.

### 9.3. Scope contract for multi-audience

A system needs to define which scope belongs to which API:

~~~text
orders-api:
    orders:read
    orders:create

inventory-api:
    inventory:read
    inventory:adjust

payments-api:
    payments:read
    payments:refund
~~~

Each RS must have a clear scope catalog. **Do not interpret a generic `read` scope as permission to read all APIs** merely because a token carries multiple audiences. If a scope is intentionally shared, define its meaning per RS and the risk of overlapping privileges.

## 10. Gateway and microservices: do not lose the audience boundary

In many systems, Clients send tokens to an **API Gateway**, which then routes to `orders-api` or `payments-api`. The domain name may be the same:

~~~text
https://api.example.test/orders/...
https://api.example.test/payments/...
~~~

However, **same hostname does not mean same audience**. The enforcing party must know **which Resource Server/resource** the request was routed to.

~~~mermaid
flowchart LR
    C["Client"] -->|"Bearer token"| G["API Gateway"]
    G -->|"Route /orders"| O["orders-api"]
    G -->|"Route /payments"| P["payments-api"]
    G -->|"Introspection nếu được giao nhiệm vụ"| AS["Authorization Server"]
    O -->|"Introspection hoặc context tin cậy"| AS
    P -->|"Introspection hoặc context tin cậy"| AS
~~~

### 10.1. Two verification patterns at the gateway

**Model A — RS verifies itself:**

1. Gateway routes the request over a protected internal channel.
2. `orders-api` receives the token and verifies via AS introspection.
3. `orders-api` compares audience against `orders-api`, and checks scope/ACLs.
4. `payments-api` does the same with its own audience.

**Model B — Gateway verifies partly on behalf of RS:**

1. Gateway determines the route/resource from trusted configuration.
2. Gateway introspects and checks the audience of the **target API**, not just a generic gateway audience.
3. Gateway passes identity/authorization context to the backend over an **authenticated/protected channel**.
4. Backend trusts only metadata from an authenticated gateway, while still enforcing business permissions on data.
5. All direct access paths bypassing the gateway must be blocked or have equivalent protection.

**Dangerous mistake:** Gateway checks `active:true` once, then forwards `X-User`, `X-Scopes` headers and lets every backend accept without binding the token to a specific RS.

### 10.2. Do not trust Client-forged headers

If a Client can send:

~~~http
X-Verified-Audience: payments-api
X-Verified-Scope: payments:refund
~~~

and the backend trusts them as authentication results, an attacker can bypass audience checks. Need to:

- Strip sensitive headers from external requests before the gateway reassigns them;
- Have a trusted, authenticated, network-restricted gateway–backend channel;
- Have integrity/authentication of internal context when required by architecture;
- Have the RS/backend use only verified claims, never self-asserted data;
- Test direct bypass paths and intermediate reverse proxies.

### 10.3. Service-to-service must not simply forward tokens

Consider the call path:

~~~text
shopping-web
    |
    | Token O (aud=orders-api, scope=orders:read)
    v
orders-api
    |
    | orders-api cần hỏi payments-api
    v
payments-api
~~~

**`orders-api` must not just forward Token O to `payments-api`** and expect `payments-api` to accept it. That is the wrong-audience cross-resource replay pattern.

When `orders-api` needs to call `payments-api`, it can:

1. Use **client credentials** if the request genuinely belongs to `orders-api`'s workload authority and AS policy permits.
2. Use [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693) or a supported on-behalf-of mechanism if user context propagation is needed, so the AS issues a new token **with `payments-api`'s exact audience** and minimal scope.
3. Design dedicated delegation/policy with actor/subject evidence and matching permissions if supported by the system.

Token exchange does not automatically escalate privileges: the AS must evaluate Client, resource, subject, actor, grant, and scope. Not every AS supports RFC 8693.

### 10.4. Distinguish "call path" from "target audience"

A token sent to gateway hostname `api.example.test` should not be treated as having every backend as its audience just because the **network destination** is the gateway. When checking audience, distinguish:

- A gateway can be an independent RS when **it owns the resource itself**;
- A gateway can also just be a reverse proxy protecting `orders-api`'s resources;
- A gateway-only audience token may **not be sufficient evidence** for backend `payments-api` if the contract does not bind the actual target audience.

The solution does not necessarily require every backend to call the AS directly; however, **the audience evidence chain down to each target resource must be explicit and unforgeable**.

## 11. Restricting audience does not stop replay within the same RS

This limitation is often misunderstood. Suppose Token O:

~~~text
active = true
aud    = orders-api
scope  = orders:read
type   = Bearer
~~~

An attacker holds the Bearer token value. If sent to `orders-api` from another machine, **the audience still matches**. The RS may reject if the token was revoked, expired, lacks scope, or lacks object access; yet **audience itself does not prove the request was sent by the legitimate Client**.

### 11.1. Visualizing the limitation

~~~mermaid
flowchart TD
    T["Attacker sở hữu Bearer Token O bị lộ"] --> A["Gửi Token O sang payments-api"]
    T --> B["Gửi Token O sang orders-api"]
    A --> C{"aud có payments-api?"}
    C -->|"Không"| D["Từ chối cross-API replay"]
    B --> E{"aud có orders-api?"}
    E -->|"Có"| F["Tiếp tục kiểm tra active, scope, quyền dữ liệu"]
    F --> G{"Có sender constraint hợp lệ?"}
    G -->|"Không yêu cầu"| H["Bearer replay vẫn có thể xảy ra"]
    G -->|"Có yêu cầu, proof thiếu/sai"| I["Từ chối request"]
    G -->|"Proof hợp lệ"| J["Tiếp tục policy nghiệp vụ"]
~~~

**Audience prevents target-based replay**, not all forms of token replay. Thus "opaque token + audience" is one defense layer, not a complete anti-replay system.

### 11.2. Additional measures for Bearer tokens

- Protect tokens from leaks: TLS, Authorization header, no logging, redaction, XSS prevention.
- Appropriately short token lifetimes, narrow scopes/audiences, and minimal data permissions.
- Timely revocation, introspection cache TTLs matching requirements, and latency measurement.
- Monitor token usage from unusual locations/devices; do not rely solely on IP/User-Agent as strong evidence.
- For sensitive APIs, consider **sender-constrained access tokens** such as mTLS-bound or DPoP-bound.
- For state-changing actions, require **idempotency keys, transaction constraints, and duplicate-request detection**; token binding does not replace business safety.

### 11.3. Same audience can still have different object permissions

A valid request using an `orders:read` token to view order 123 does not mean it may view order 999. The RS must check **user/tenant/object**; scope names do not represent every record.

This limits damage even when a token leaks at the right RS: an attacker can only attempt operations within the **scope and business permissions** granted by the AS/RS, unless vulnerabilities exist in other layers.

## 12. Sender-constrained access tokens with mTLS per RFC 8705

[RFC 8705](https://www.rfc-editor.org/rfc/rfc8705) describes **mutual-TLS Client Authentication and Certificate-Bound Access Tokens**. With a certificate-bound access token, the token is bound to a **public-key certificate** of the token holder.

Concept:

1. Client establishes an **mTLS** connection using its certificate and corresponding private key.
2. AS issues an access token **bound** to the certificate (e.g., thumbprint in `cnf` metadata per profile).
3. Client calls the RS with the token and conducts appropriate mTLS.
4. RS verifies **the binding between the token and the certificate actually presented by the Client**.
5. A stolen token where the attacker lacks the matching private key/certificate will be hard to reuse at the right RS itself.

### 12.1. What must be checked at the RS?

An introspection response may carry certificate binding, depending on configuration and what the AS returns:

~~~json
{
  "active": true,
  "aud": ["payments-api"],
  "scope": "payments:refund",
  "cnf": {
    "x5t#S256": "BASE64URL_SHA256_CERT_THUMBPRINT_EXAMPLE"
  }
}
~~~

This is a **structural example**, not a real thumbprint value. The RS must check the Client certificate used on the matching TLS connection, never trusting an `X-Client-Cert` header sent from the Internet by the caller.

**Seeing `cnf` alone is insufficient**: the RS must verify actual sender evidence, while still verifying audience, scope, `active`, expiry, and object permissions.

### 12.2. When behind a reverse proxy or TLS termination

If mTLS terminates at the gateway, the backend RS may not directly see the Client certificate. In that case, a **trusted authenticated boundary between gateway and backend** is needed to convey mTLS and token-binding results, protected against header spoofing and bypass.

If implemented improperly, an attacker can send a forged certificate header and defeat sender binding. Direct connections, proxies, regions, and failover must all be tested.

### 12.3. Limitations of mTLS

- Certificate/private-key management and renewal increase operational cost.
- Some devices/browsers/network paths find mTLS harder to use than backend workloads.
- If the private key or Client machine itself is compromised, replay resistance decreases.
- **mTLS-bound tokens do not change the requirement for an accurate audience**; holding the right key still does not permit calling APIs outside the audience.

**mTLS prevents replay via sender evidence; audience prevents replay to unauthorized targets.** The two layers complement each other.

## 13. Sender-constrained access tokens with DPoP per RFC 9449

[RFC 9449 — Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449) provides a mechanism where a Client creates a **signed proof JWT** bound to a public key, HTTP method/URI, and other constraints. The AS can issue an access token **bound to the DPoP key**, while the RS verifies the proof upon token use.

**DPoP is not just adding an arbitrary header to a Bearer token.** Token type, proof, and `cnf`/public key binding must be implemented properly per profile.

### 13.1. Main components of a DPoP proof

| Component | Role |
|---|---|
| **Client public/private key** | Client uses private key to sign proofs; AS/RS bind token to public key. |
| **`htm`** | HTTP method bound by proof, e.g., GET. |
| **`htu`** | Target URI per DPoP rules (excluding query/fragment per profile). |
| **`iat`** | Proof issuance time, supporting freshness bounds. |
| **`jti`** | Unique ID for the proof, used to detect/reject proof replay within the acceptance window. |
| **`ath`** | Access token hash when proof is used to present an access token to an RS, linking the proof to a specific token. |
| **`nonce`** | Can be required by AS/RS per the DPoP nonce mechanism to strengthen replay protection. |
| **`cnf.jkt`** | Public key thumbprint in the bound token's metadata per profile. |

When using proofs in resource requests, the RS must verify signature, public key, `htm`, `htu`, `iat`, `jti`, `ath`, nonce when required, and key correspondence with the token.

### 13.2. Example DPoP-bound token request

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.test
Authorization: DPoP <opaque-access-token-duoc-rang-buoc>
DPoP: <signed-proof-jwt>
~~~

This is a structural example, not a real proof JWT. A bearer token typically uses `Authorization: Bearer`; **DPoP tokens must be handled under the corresponding scheme/profile**. Do not let the RS accept an unbound fallback just because the Client forgot the proof.

### 13.3. How does DPoP prevent proof replay?

Suppose an attacker copies the access token without the DPoP private key: the attacker cannot mint a valid new proof for the RS. If the attacker copies **an entire old proof**, replay is restricted by:

- The proof being bound to a specific method/URI;
- The proof having `ath` binding the access token;
- The RS checking `iat`/nonce per policy;
- The RS using a **`jti` replay cache** and rejecting proofs already accepted within the appropriate window.

**Missing `jti` or time-window checks can allow a proof to be replayed at the same endpoint.** DPoP requires dedicated replay handling; an access token with the right `aud` does not replace a replay cache.

### 13.4. DPoP cannot stop all attacks from a compromised Client environment

If XSS/malware controls the legitimate app or uses the private key to sign proofs, the attacker can create valid requests while compromised. Non-extractable keys from WebCrypto/keystores can reduce **key extraction** risk, yet do not always stop **abuse of signing capability**.

XSS mitigation, refresh token protection, narrow scopes/audiences, session control, revocation, business checks, and anomaly monitoring remain necessary.

### 13.5. Audience and DPoP must still be verified independently

A DPoP proof accurately signed for `GET /payments/456` **does not turn an `orders-api`-audience token into a token for `payments-api`**. Before executing, the RS needs all of:

~~~text
active == true
AND aud contains payments-api
AND scope covers required payment action
AND DPoP proof signature, method, URI, time, jti, ath and key binding valid
AND object/tenant policy permits request
~~~

This is why **audience restriction** and **sender constraints** are two distinct defense layers that do not replace one another.

## 14. Expiration, revocation, and cache: limiting the replay window

Audience restriction does not change token lifetime. A narrow-audience token can still be replayed at the right RS while still valid, unrevoked, and lacking a valid sender constraint.

### 14.1. Replay window over time

Suppose the AS issues a token at **10:00**, expiring **10:10**, audience `orders-api`:

| Timestamp | AS and RS | Impact |
|---|---|---|
| 10:00 | Token active, right audience. | Client can call `orders-api` within granted permissions. |
| 10:03 | Token exposed. | Attacker can attempt same-audience replay. |
| 10:05 | AS has not revoked yet. | Audience only blocks attempts against other APIs. |
| 10:06 | AS revokes token. | RS must learn new status; caching may exist. |
| 10:10 | Token expires. | RS must not accept once expiration has passed. |

Short-lived tokens reduce the **potential abuse duration**, yet do not stop an attacker from sending requests right after stealing a token. Combine revocation, sender binding, scope limits, and data permissions.

### 14.2. Introspection cache and TTL

The RS can cache `active:true` introspection metadata to reduce latency/AS load. For example, RS caches at 10:00:00 with a 30-second TTL, and AS revokes at 10:00:05. The RS might still see the stale active result for nearly **25 seconds** per cache policy.

When the AS returns `exp`:

~~~text
remainingLifetime = max(0, exp - nowUnixSeconds)
positiveCacheTTL = min(configuredMaxTTL, remainingLifetime)
~~~

If the AS does not return `exp`, the cache needs a **finite** TTL per contract. Do not let a token stay valid just because the AS stops responding or the Client just requested another token.

### 14.3. Cache must be bound to Resource Server context

The AS may **restrict introspection metadata per RS caller**. A token disclosed by the AS to `orders-api` does not mean `payments-api` gets the same data. Hence caches must be isolated by issuer/AS, RS identity, tenant, and lookup authority context as needed.

~~~text
cacheKey = HMAC(cacheSecret,
  encodeUnambiguously(issuerId, rsId, tenantContext, rawToken)
)
~~~

This is **pseudocode**. Do not log raw tokens, secret cache keys, or put tokens into metric labels. Do not use a single global `active:true` cache shared across all RSs and skip audience checks.

### 14.4. When routes/policies change

If the gateway moves `/reports` from `orders-api` to `reporting-api`, cached `allow=true` decisions from the old policy **cannot automatically be reused** for the new resource. Re-evaluate audience/scope against current policy or invalidate decision caches by policy version.

### 14.5. Multi-tier revocation latency

[RFC 7009](https://www.rfc-editor.org/rfc/rfc7009) defines a revocation mechanism when supported by the AS. However, visibility time at the RS may include:

- AS committing revoked/grant state;
- DB replicas or cross-region synchronization;
- AS token-state cache;
- Gateway/RS introspection cache;
- Event invalidation and in-flight requests.

**Do not promise "instant revocation" merely because opaque tokens are introspected**; measure the slowest path and design TTL/invalidation accordingly.

## 15. Distinguishing wrong audience, missing scope, and unverifiable

| Condition | Decision | Typically appropriate HTTP |
|---|---|---|
| Missing Bearer token | No credential yet. | **401** Bearer challenge. |
| AS returns `active:false` | Token inactive per AS/caller. | **401 `invalid_token`**. |
| Token active but `aud` mismatches RS | Token invalid at this RS. | **401 `invalid_token`** typically suitable. |
| Token active, right audience, missing scope | Insufficient endpoint permission. | **403 `insufficient_scope`**. |
| Token sufficient scope but wrong tenant/object | Insufficient business permission. | **403/404** per policy. |
| DPoP/mTLS-bound token missing proof or wrong binding | Sender constraint not met. | Reject per profile, usually **401** branch. |
| AS timeout/5xx/invalid schema | **UNVERIFIABLE**, no trusted result. | Possibly **503** dependency error. |
| AS introspection returns 401 due to wrong RS credentials | RS-to-AS authentication failure. | Do not conclude token inactive; **fail closed**. |
| Valid unexpired context-matched cache available on AS failure | Allowed to use cached metadata per policy. | Continue checking audience/scope/expiry. |
| Only expired cache available | No valid unexpired evidence. | Do not allow through; usually **503** on dependency error. |

Example wrong-audience token:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="payments-api", error="invalid_token"
Cache-Control: no-store
~~~

Example missing scope:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="payments-api", error="insufficient_scope", scope="payments:refund"
Cache-Control: no-store
~~~

Example RS unable to introspect due to AS error:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Cache-Control: no-store

{"error":"authorization_dependency_unavailable"}
~~~

The HTTP 503 body is only an **illustrative API convention**, not a mandatory RFC 7662 body.

**HTTP 401 from AS to RS due to wrong introspection credentials is completely different from HTTP 401 from RS to Client due to an invalid token.** Do not turn AS errors into Client re-login events or mass refreshes.

The RS can use timeouts, bounded retries/backoff, circuit breakers, and single-flight to protect the AS from overload; these measures **do not grant access** when the token cannot be verified.

## 16. Case study: preventing replay between `orders-api` and `payments-api`

### 16.1. Context

A system has:

- **AS:** `auth.example.test`.
- **Client:** `shopping-web`.
- **RS O:** `orders-api`, audience `orders-api`.
- **RS P:** `payments-api`, audience `payments-api`.
- **Token:** short-lived opaque Bearer token.
- **Scopes:** `orders:read`, `payments:read`, `payments:refund` depending on action.

The AS issues three independent tokens in the example:

| Token | Audience | Scope | Purpose |
|---|---|---|---|
| O | `orders-api` | `orders:read` | Read orders. |
| P | `payments-api` | `payments:read` | Read payments. |
| R | `payments-api` | `payments:refund` | Request refund per workflow. |

### 16.2. Valid flow and testing token on wrong API

~~~mermaid
sequenceDiagram
    autonumber
    participant C as shopping-web
    participant AS as Authorization Server
    participant O as orders-api
    participant P as payments-api

    C->>AS: Xin Token O cho orders resource, scope=orders:read
    AS-->>C: Opaque Token O
    C->>O: GET /orders/123 + Bearer Token O
    O->>AS: Introspection Token O
    AS-->>O: active=true, aud=[orders-api], scope=orders:read
    O->>O: Kiểm tra audience/scope/quyền đơn hàng
    O-->>C: 200 nếu đủ quyền

    C->>P: GET /payments/456 + Bearer Token O (sai audience)
    P->>AS: Introspection Token O
    AS-->>P: active=false hoặc metadata bị giới hạn
    P->>P: Không có bằng chứng audience payments-api
    P-->>C: Từ chối request

    C->>AS: Xin Token P cho payments resource
    AS-->>C: Opaque Token P
    C->>P: GET /payments/456 + Bearer Token P
    P->>AS: Introspection Token P
    AS-->>P: active=true, aud=[payments-api], scope=payments:read
    P-->>C: 200 nếu quyền đối tượng đạt
~~~

The AS may return `active:false` instead of disclosing Token O to caller P. If it returns metadata with audience `orders-api`, P must still **reject** because it does not contain its own audience.

### 16.3. Three replay tests

**Test A — Token O sent to `payments-api`:**

~~~text
Request: GET /payments/456 + Token O
Token O: aud=orders-api
Expected: payments-api
Result: REJECT do wrong audience
~~~

**Test B — Stolen Token O resent to `orders-api`:**

~~~text
Request: GET /orders/123 + Token O
Token O: aud=orders-api, scope=orders:read, active=true
Result: Audience đúng; Bearer replay CÓ THỂ thành công
        nếu không có sender constraint và object policy cũng đạt
~~~

**Test C — Token O used to cancel an order:**

~~~text
Request: POST /orders/123/cancel + Token O
Token O: aud=orders-api, scope=orders:read
Required: orders:cancel
Result: REJECT do insufficient_scope
~~~

**Conclusion:** Audience blocks A, scope blocks C; those two layers **do not automatically block B**. For case B, credential leak reduction, sender constraints, or token revocation are needed per threat model.

### 16.4. When using DPoP-bound tokens

If Token O is issued under DPoP and the RS enforces standard-compliant proof validation, an attacker stealing only the token without the private key **cannot mint valid proofs** for `orders-api`.

However, an attacker controlling the Client environment might still access signing capabilities or trigger requests through the app. The RS must still verify audience, scope, proof, and object permissions; DPoP is not an automatic way to eliminate all replay.

## 17. Operational controls and abuse detection

### 17.1. Audience catalog must be governed

An organization should maintain a standard table for each RS:

| Attribute | Example | Meaning |
|---|---|---|
| RS owner | Orders team | Responsible for resource boundaries. |
| Trusted AS/issuer | `auth-prod` | Never accept arbitrary issuers from Clients. |
| Expected audience | `orders-api` | Exact matching. |
| Resource indicator | `https://api.example.test/orders` | Token request contract at AS. |
| Scope catalog | `orders:read`, `orders:cancel` | Per-endpoint permissions. |
| Introspection caller | `orders-rs` | Who AS allows to view token metadata. |
| Token lifetime | 10 minutes (example) | Bounds window a token can be used. |
| Max RS cache TTL | 10 seconds (example) | Bounds revocation visibility delay. |
| Sender constraint | mTLS/DPoP if any | Reduces same-audience replay. |
| Object/tenant policy | `mayReadOrder` | Blocks unauthorized data access. |

When adding a new API, register a clear audience and test that tokens from other APIs **are not automatically valid at the new API**.

### 17.2. Metrics and alerting signals

Monitor:

- Wrong-audience rejections by RS/issuer/environment.
- API 401 `invalid_token`, 403 `insufficient_scope`, and 503 introspection outages.
- Unexpected resource/scope token issuance, abnormal multi-audience requests.
- DPoP `jti` replay, `htm`/`htu` mismatches, `ath` mismatches, mTLS certificate-binding mismatches.
- AS 429/5xx, introspection p95/p99 latency, and cache hit ratio.
- Token revocation propagation delay to all RSs and AS replication lag.
- Gateway bypasses, header spoofing, or wrong-audience routing.
- Signs of the same credential used abnormally across many locations, **without treating IP/User-Agent as strong sender authentication proof**.

**Never log raw tokens, refresh tokens, RS secrets, DPoP private keys, or Authorization headers.** Correlate using internal identifiers or keyed derived fingerprints with proper access controls/retention.

### 17.3. Runbook when cross-resource replay is detected

1. **Identify** which AS issued the token, actual audience, receiving RS, `client_id`/grant, and timestamp.
2. **Isolate** routes/gateways/backends that might have skipped audience checks or suffered header spoofing.
3. **Contain abuse:** fix policies, block bypasses, consider revoking the token/grant if signs of token exposure exist.
4. **Assess caches:** ensure stale active introspection results do not exceed TTL, invalidate via trusted mechanism if available.
5. **Assess accessed data:** scope, object/tenant, executed actions, and possibility of business replay.
6. **Investigate token leak source:** logs, frontend XSS, proxies, telemetry, secret handling.
7. **Regression tests:** wrong audience, wrong issuer, invalid proofs, stale caches, direct backend bypasses, and multi-audience.
8. **Postmortem:** update audience catalog, metrics, security SLOs, and deployment processes.

Do not assume every wrong-audience request is an attack; it may be a Client token-cache bug. Still, this signal must be analyzed by frequency, source, and risk level.

## 18. Test matrix for audience restriction and replay

| Scenario | Expected result |
|---|---|
| Active token, right `orders-api` audience, GET orders | Passes audience check; proceeds to scope/ACL. |
| Active token, `orders-api` audience, sent to `payments-api` | **Rejected** for wrong audience. |
| Token scope `payments:read` yet audience `orders-api`, sent to `payments-api` | Rejected even if scope matches endpoint name. |
| Token right audience, missing scope | 403 `insufficient_scope` when appropriate. |
| Token right audience/scope yet different tenant/object | Rejected per data permissions. |
| Token with two audiences O and I, sent to `inventory-api` | Passes audience if granted; still checks scope/policy. |
| Token audience `orders-api-test` sent to `orders-api` | Rejected; no prefix matching. |
| Token missing `aud` while RS requires audience | Do not allow by default. |
| AS returns `active:false` | Token rejected, usually 401. |
| AS returns HTTP 200 with string `active:"true"` | Schema error; no access granted. |
| AS rejects RS introspection credentials | Do not label token inactive; fail closed. |
| AS timeout and cache TTL expired | No access granted; possibly 503. |
| AS timeout, another RS's cache still active | Do not use out-of-context metadata. |
| RS caches active longer than `exp` | Must not accept expired token. |
| RS caches active after AS revokes | Risk bounded by approved TTL/SLO. |
| Gateway checks only active, skips route audience | Test catches vulnerability; must block wrong audience. |
| Client sends forged `X-Verified-Audience` header | Gateway strips/ignores; backend rejects. |
| Attacker calls backend directly bypassing gateway | Policy must not be bypassed. |
| Service A forwards Token A (audience A) to Service B | B rejects; needs token with audience B. |
| Client requests unauthorized resource per RFC 8707 | AS rejects or narrows per policy. |
| Attacker replays Bearer token right at matching audience | Audience does not stop it alone; check binding/TTL/revoke/ACL. |
| DPoP-bound token without proof | RS rejects. |
| DPoP proof signed with key not bound to token | RS rejects. |
| DPoP proof has wrong `htm`, `htu`, or `ath` | RS rejects. |
| DPoP proof has `jti` reused within window | RS rejects replay. |
| mTLS-bound token uses certificate differing from binding | RS rejects. |
| Reverse proxy passes forged client-cert header | Do not treat Client-submitted header as mTLS proof. |
| Token missing sender proof when endpoint mandates proof | Rejected; never auto-downgrade to Bearer. |
| Duplicate payment request with valid token | Idempotency/transaction policy prevents duplicate business execution. |
| Staging token sent to production | Rejected by issuer/audience boundary. |

## 19. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| "Audience stops all replays." | It restricts **which RS accepts the token**, not same-audience replay itself. |
| "One active token works on any API trusting the AS." | Each RS requires its own matching audience. |
| "Scope `payments:refund` proves audience `payments-api`." | Scope and audience are independent. |
| "Same issuer/`client_id` means same audience." | One AS/Client can have tokens for many different resources. |
| "Approximate audience matching is fine." | Must use exact match/trusted mapping. |
| "If the Client sends `resource`, the AS must grant it." | The AS decides permissions per policy. |
| "Opaque tokens cannot check audience because they aren't JWTs." | The AS can return audience via introspection. |
| "Introspection HTTP 200 means token active." | Requires Boolean `active` and all other constraints. |
| "Missing `aud` means token works everywhere." | Without audience proof, access cannot open by default. |
| "Multi-audience is always better since fewer tokens." | It widens the replay surface when a token leaks. |
| "Once the gateway checks, backend trusts any header." | Must protect trust boundary and bind target API audience. |
| "Service A can forward raw tokens to Service B." | Token A is not automatically authorized for B. |
| "mTLS/DPoP replaces audience." | Sender constraints and audience protect orthogonal dimensions. |
| "DPoP has signatures so no replay cache needed." | RS must verify `jti` and time/nonce per profile. |
| "Right audience means attackers can't use leaked tokens." | Same-audience Bearer replay can still happen. |
| "AS revoke means all RSs block immediately." | Caches/replicas/events can cause lag. |
| "If AS errors, allow through to keep uptime." | Without trusted verification, fail closed. |
| "Idempotency isn't needed when tokens have DPoP." | Proof protects token use; business logic still must stop duplicate requests. |

## 20. Self-check questions

1. What is cross-resource token replay? How does it differ from same-audience Bearer replay?
2. Why must a token with audience `orders-api` not be accepted at `payments-api` even if sharing an AS?
3. Why can a leaked Bearer token still be replayed right at `orders-api` even with the right audience?
4. Distinguish issuer, audience, scope, `client_id`, and subject using the orders example.
5. What is the `resource` parameter per RFC 8707 used to request, and who decides the actual grant?
6. AS returns `active:true`, `aud=["orders-api"]`; what must `payments-api` do?
7. When introspection omits `aud`, how must an RS requiring audience validation handle it?
8. Why is `startsWith("orders-api")` a dangerous matching method?
9. How does multi-audience increase the blast radius of a leaked token?
10. How should a token with the right audience but missing scope be answered?
11. What if a token has the right scope but a different object tenant/owner?
12. How is it dangerous if a gateway only checks token active without checking per-route audience?
13. Why shouldn't an audience-A token be forwarded to Service B? What are the alternatives?
14. How does an mTLS-bound token bind the token to a Client certificate?
15. What are `htm`, `htu`, `iat`, `jti`, `ath` in a DPoP proof for?
16. Why must an RS have DPoP proof replay detection rather than checking only signatures?
17. When malware can invoke the DPoP signing key inside the app, what limits remain on DPoP?
18. RS caches `active:true` with 30s TTL; AS revokes after 5s. How much longer does risk linger in the example?
19. Distinguish 401 `invalid_token`, 403 `insufficient_scope`, and 503 introspection unavailable.
20. Why does a payment API still need idempotency when tokens already have audience and DPoP?
21. Design separate audiences for dev/staging/prod sharing identical scope names without letting tokens cross environments.
22. Propose a test ensuring Token O cannot be accepted by `payments-api` via the gateway **or** directly on the backend.
23. When a token is multi-audience, what permissions must each RS still check?
24. When the AS is down and RS cache expires, why can't requests pass based on stale results?

**Remember:** **Restricting audience** defends **against replay to other resources**: a token for RS A is not accepted by RS B. With **opaque access tokens**, the RS can verify audience via **RFC 7662 introspection**; `active:true` alone is not enough to permit a request. Yet audience **does not itself stop same-audience Bearer replay**. When risk warrants, combine token protection, expiry/revocation/caching, scope and object permissions, **mTLS-bound tokens or DPoP**, and business deduplication. These boundaries must be enforced consistently from AS through gateway to every RS.

## References

- [RFC 6749 — OAuth 2.0 Authorization Framework, Section 3.3 Scope](https://www.rfc-editor.org/rfc/rfc6749#section-3.3)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
