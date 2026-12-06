# Per-API Scopes

## Lesson objectives

After this lesson, you will be able to:

- Explain why **scopes should be designed per API and action** instead of granting one broad permission across all services.
- Distinguish **scope** (what can be done), **audience/resource** (which API the token is intended for), **subject** (who is calling), and **object-level data permissions** (which records may be operated on).
- Build a **scope catalog**, map endpoints to AND/OR policies, apply the principle of **least privilege**, and avoid overly broad permissions.
- Understand how a Client requests scopes, the Authorization Server (AS) grants permissions, and the Resource Server (RS) retrieves metadata of an **opaque access token** via **RFC 7662 Token Introspection** for verification.
- Prevent **cross-API token substitution**: never accept a token issued for another API, even when two APIs share the same AS or identical scope names.
- Design scope usage across microservices, multiple tenants, gateways, service-to-service calls, and API call chains without accidentally forwarding out-of-bounds permissions.
- Test branches for **active/inactive, wrong audience, insufficient scope, data-level authorization**, as well as the effects of revocation, lifetime, introspection caching, and AS failures.

## 1. What problem do per-API scopes solve?

In OAuth 2.0, **scope** describes one or more access ranges that the system authorizes for an access token. It is not a password, not a username, and not proof that a token remains valid forever.

Suppose a shopping application uses three APIs:

| API (Resource Server) | Data/domain | Example permissions |
|---|---|---|
| **orders-api** | Orders | `orders:read`, `orders:create`, `orders:cancel` |
| **payments-api** | Payments | `payments:read`, `payments:charge`, `payments:refund` |
| **inventory-api** | Inventory | `inventory:read`, `inventory:adjust` |

If the system only uses one scope like `api:all` to call every API, when a token is leaked, an attacker can attempt many unnecessary actions. If each API and action has its own scope, the AS can grant only **the smallest permission set matching the Client's needs**.

For example, a UI that only displays orders should be issued a token for **orders-api** with `orders:read`, instead of also having `payments:refund` or `inventory:adjust`.

**Per-API scope** is the practice of organizing, naming, and checking permissions according to **Resource Server boundaries and protected functions**. This is a **product design convention**: OAuth 2.0 defines the scope mechanism, but **does not prescribe** specific names like `orders:read`.

### Four distinct questions

Whether a request is allowed requires examining at least four dimensions:

| Question | Attribute/mechanism | Example |
|---|---|---|
| **Is the token real and still usable?** | `active`, lifetime, revocation status | AS returns `active: true`. |
| **Which API is the token for?** | **Audience/resource** | `aud = ["orders-api"]`. |
| **What operation is the token allowed to perform?** | **Scope** | `scope = "orders:read"`. |
| **Which data may the subject operate on?** | Authorization by subject, tenant, object, status | `user-42` may only read orders they are permitted to access. |

Do not collapse all of these into a single `active === true` check. An **active** token can be completely inappropriate for a given API or specific request.

## 2. Least privilege mindset and API boundaries

A good scope has **just enough range to express a useful group of actions** without granting excessive permissions. Design from actual usage needs, not from the convenience of having one token that “does everything”.

### 2.1. Principles when naming scopes

1. **Tie to clear resources/domains.** For example, `orders:read` is easier to manage than `read` when multiple APIs share one AS.
2. **Separate read and modify.** `orders:read` differs from `orders:cancel`; delete/cancel/refund actions may need separate scopes and stricter policies.
3. **Do not assume broad permissions imply narrow ones.** `orders:write` does not automatically include `orders:read` unless policy defines it.
4. **Do not use undefined wildcards.** `orders:*` has no default semantics in OAuth; if an organization supports it, it must be defined precisely.
5. **Do not treat a scope name as proof of the right audience.** The name `orders:read` does not itself prove a token is intended for orders-api.
6. **Keep names stable by behavior**, not by volatile internal URLs. Changing a route from `/v1/orders` to `/v2/orders` does not necessarily require changing scopes if business permissions remain the same.
7. **Isolate sensitive permissions.** `payments:refund` or `inventory:adjust` generally require stricter issuance workflows and auditing than read-only access.

### 2.2. An illustrative scope catalog

| API | Scope | Allowed action at API level | What is NOT automatically allowed |
|---|---|---|---|
| orders-api | `orders:read` | Read permitted order information. | Reading others' orders, modifying orders. |
| orders-api | `orders:create` | Create orders. | Creating orders for unpermitted tenants. |
| orders-api | `orders:cancel` | Request order cancellation. | Canceling completed orders or unowned orders. |
| payments-api | `payments:read` | View permitted payment status. | Viewing card/customer data without authorization. |
| payments-api | `payments:charge` | Request payment capture via approved workflow. | Arbitrarily choosing invalid amounts/recipients. |
| payments-api | `payments:refund` | Request refunds. | Refunding beyond limits or bypassing approval steps. |
| inventory-api | `inventory:read` | Query permitted stock levels. | Viewing stock data of other tenants. |
| inventory-api | `inventory:adjust` | Adjust stock via workflow. | Modifying a warehouse without permission. |

This table is **an example system's permission contract**, not a standard RFC list. Scope only authorizes the **type of action**; object rules, limits, tenant, owner, or data state must be checked separately.

## 3. Scope and audience must work together, not replace each other

This is the most important point of per-API scope design.

Suppose the AS issues a token with metadata:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"],
  "client_id": "shopping-web",
  "sub": "user-42"
}
~~~

This token is appropriate for **orders-api** for permitted read actions. It **must not be used at payments-api**, even if payments-api also has a read endpoint and wanted to optimize by accepting a similarly named scope like `read`.

### 3.1. Two common failure modes

**Error A — Checking only scope, skipping audience:**

~~~text
Token do AS cấp:
    aud   = orders-api
    scope = orders:read

Request:
    GET /payments/123

RS payments-api chỉ hỏi: "Token active không?"
=> Sai: request phải bị từ chối vì token không dành cho payments-api.
~~~

**Error B — Checking only audience, skipping scope:**

~~~text
Token do AS cấp:
    aud   = orders-api
    scope = orders:read

Request:
    DELETE /orders/123  (cần orders:cancel)

RS orders-api chỉ hỏi: "Token dành cho orders-api không?"
=> Sai: token không đủ scope cho thao tác hủy.
~~~

**Conclusion:** Audience answers **“who is the token for?”**; scope answers **“what can the token do?”**. Both must pass before evaluating business permissions.

### 3.2. Resource Indicators under RFC 8707

[RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707) defines the **`resource`** parameter so a Client can indicate the target service/resource when requesting a token, where supported by the AS.

Example of a confidential client sending a request to the token endpoint:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <thong-tin-xac-thuc-client>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders%3Aread&resource=https%3A%2F%2Fapi.example.test%2Forders
~~~

In this example:

- `scope=orders:read` is the **requested permission**.
- `resource=https://api.example.test/orders` is the **specified Resource Server** under the RFC 8707 mechanism.
- The AS authenticates the Client, evaluates permissions, determines the actually granted scope, and binds the token to the appropriate resource/audience.
- How the final audience is represented (a URI or a logical identifier like `orders-api`) is an **AS–RS contract**, which must be configured reliably.

Not every AS supports `resource`; some products use their own audience registration mechanisms. **Do not assume a custom `audience` parameter is an automatic standard across all systems.** The RS must have explicit rules to verify granted audiences.

### 3.3. Should one token be used for multiple APIs?

A system can allow **a single token to have multiple audiences**, but doing so widens the set of services that accept the token. Risks must be evaluated:

| Approach | Advantages | Risks/trade-offs |
|---|---|---|
| Separate token per API, narrow scope | Limits token exposure blast radius; easier to enforce least privilege and per-API revocation. | Client must manage multiple tokens/cache keys and request appropriate tokens. |
| Single token with multiple audiences | Can reduce token requests when business flows genuinely span multiple APIs. | Leaked token can be used across multiple RSs; needs clear per-audience policies. |
| One “system-wide” token unbound to any API | Looks simple during initial implementation. | Risk of token substitution and over-privileged tokens; **should not be the default**. |

For systems with distinct sensitive APIs (e.g., orders and payments), **prefer audience-specific, scope-specific tokens**. If multi-audience is used, each RS must still check that **it appears in the valid audience** and accept only the scopes that actually apply to it per contract.

## 4. Issuing per-API scopes: from Client request to AS

**The Client may request, while the AS decides which scopes to grant.** Do not trust a Client-asserted header or query parameter as evidence of granted permission.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client (shopping-web)
    participant AS as Authorization Server
    participant RS as Resource Server (orders-api)
    C->>AS: Yêu cầu token cho orders-api + orders:read
    AS->>AS: Xác thực grant/Client/chủ thể
    AS->>AS: Đối chiếu quyền tối đa, resource, policy
    AS-->>C: Opaque access token (scope thực cấp)
    C->>RS: GET /orders/123 + Bearer token
    RS->>AS: Introspection qua kênh tin cậy
    AS-->>RS: active, aud, scope, sub...
    RS->>RS: Kiểm tra token + endpoint policy + object ACL
    RS-->>C: 200, 401, 403 hoặc lỗi phụ thuộc
~~~

### 4.1. Client-requested scopes can be narrowed

For example, the Client asks for:

~~~text
orders:read orders:cancel
~~~

The AS checks that the Client and subject are only allowed `orders:read`, then returns:

~~~json
{
  "access_token": "opq_Z9mD7xT3vP2kQ8rY",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
~~~

Under RFC 6749, if the granted scope **differs** from the requested scope, the AS must notify the granted scope in the token response. The Client must not assume `orders:cancel` was granted just because it appeared in the initial request.

### 4.2. Difference between Client permissions and user permissions

For **Authorization Code + PKCE**, granted scopes can depend on the registered Client, user, consent, organizational policy, and requested resource.

For the **Client Credentials Grant**, the token usually carries permissions of the **workload/client itself**, without necessarily having an interactive user. In this case:

- `client_id` can represent a backend job like `inventory-sync`.
- `scope=inventory:read` allows the read-inventory action type within the granted range.
- The RS must still verify **tenant, specific warehouse, and business conditions**.
- Do not interpret `sub` of a client-credentials token as an end-user ID unless the AS contract specifies so.

A Client may have maximum permissions `orders:read orders:cancel` at the AS, yet should **request only `orders:read`** for an order-viewing-only workflow. Capping maximum permissions and requesting minimal permissions are **two separate steps** of least privilege.

## 5. How does the Resource Server verify scope from an opaque token?

Opaque access tokens usually do not contain claims that the RS can decode and trust on its own. The RS needs results from a **trusted AS** via [RFC 7662 — Token Introspection](https://www.rfc-editor.org/rfc/rfc7662), or an equivalent trusted state mechanism.

### 5.1. Introspection request

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <thong-tin-xac-thuc-rieng-cua-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_Z9mD7xT3vP2kQ8rY&token_type_hint=access_token
~~~

- **`token`** is a required parameter; it must be properly form-encoded when containing special characters.
- **`token_type_hint`** is an optional hint and does not make the token valid by itself.
- RS credentials must be kept on the backend; the introspection endpoint is authenticated and authorized.
- The RS sends tokens only to an AS **configured as trusted** over **TLS**, never to an arbitrary URL supplied by the Client.

### 5.2. Introspection response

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
  "exp": 1893456000,
  "token_type": "Bearer"
}
~~~

Under RFC 7662:

- **`active`** is a **required** field, of type Boolean.
- **`scope`** is an **optional** field; when returned per standard, it is a **space-delimited string of scopes**.
- **`aud`**, `iss`, `exp`, `client_id`, `sub` are optional metadata; their presence and contents must follow the AS–RS contract.
- **`active: true`** only indicates that the AS considers the token active at query time; it is not enough to authorize the request.

An inactive token may return:

~~~json
{"active": false}
~~~

**HTTP 200 from introspection does not mean the token is active.** The RS must read the Boolean `active` properly. If the AS returns `active: false`, the RS rejects the token before examining scope. If the AS times out, returns 5xx, or returns 401 due to bad RS credentials, the RS **has not verified the token** and must not assume `active: false` or `active: true`.

### 5.3. Whose API scopes are trusted?

Suppose the system uses one AS issuing tokens for both orders-api and payments-api. An RS may only use metadata provided by a **trusted AS**, and then **verify its own audience**.

Even if `scope` contains `orders:read`, the RS **does not infer the audience is right**. Conversely, `aud=["orders-api"]` does not allow the RS to skip scope checks. If the AS does not return a field required by policy, the RS needs another pre-designed trusted binding or must **deny access**.

## 6. Mapping endpoints to scopes at the Resource Server

To keep policies consistent, each API should have a **scope catalog** and a **route → action → scope matrix**.

### 6.1. Example matrix for orders-api

| Endpoint | Minimum scope | Additional business checks |
|---|---|---|
| `GET /orders` | `orders:read` | Filter list by subject/tenant; never return all orders. |
| `GET /orders/{id}` | `orders:read` | Subject has permission to view order `id`. |
| `POST /orders` | `orders:create` | Permitted to create order; valid tenant and input values. |
| `PATCH /orders/{id}` | `orders:update` | Subject permitted to edit; order is in an editable state. |
| `POST /orders/{id}/cancel` | `orders:cancel` | Permitted to cancel; order not yet shipped or satisfies cancellation rules. |
| `GET /orders/{id}/audit` | `orders:audit:read` | Subject belongs to a group permitted to view audits. |

### 6.2. Example matrix for payments-api

| Endpoint | Minimum scope | Additional business checks |
|---|---|---|
| `GET /payments/{id}` | `payments:read` | Subject has permission to read payment. |
| `POST /payments/charges` | `payments:charge` | Verify amount, recipient, and prevent duplicate charges. |
| `POST /payments/{id}/refunds` | `payments:refund` | Refund permission, limits, reason, and approval. |

The scopes above are **design examples**, not mandatory OAuth names. When naming, establish a **clear owner** (API/team), documentation defining meaning, the list of Clients allowed to request them, and permitted authorization flows.

### 6.3. AND / OR / conditional policies

Some APIs may require multiple scopes:

~~~text
GET /orders/export
    cần orders:read AND reports:export
~~~

Others accept alternative permissions:

~~~text
GET /orders/{id}
    chấp nhận orders:read OR orders:read:all
    nhưng vẫn kiểm tra quyền dữ liệu theo profile policy
~~~

Do not infer that `orders:read:all` automatically implies `orders:read` just because of the colons. **OR here is an explicitly declared policy.**

Example of machine-readable configuration:

~~~yaml
api: orders-api
policies:
  - route: GET /orders/{id}
    anyScopes: [orders:read, orders:read:all]
    objectCheck: mayReadOrder
  - route: POST /orders/{id}/cancel
    allScopes: [orders:cancel]
    objectCheck: mayCancelOrder
  - route: GET /orders/export
    allScopes: [orders:read, reports:export]
    objectCheck: mayExportOrders
~~~

This is an **illustrative configuration**, not project YAML or standard OAuth syntax. In real implementations, bind normalized routes and ensure middleware enforces the right policy after the framework resolves the endpoint; never let the client choose `route`, `allScopes`, or `objectCheck`.

## 7. Exact scope matching: do not use substrings

Under [RFC 6749, Section 3.3](https://www.rfc-editor.org/rfc/rfc6749#section-3.3), `scope` consists of **SPACE-delimited scope-tokens**; each scope-token name is **case-sensitive**.

For example:

~~~text
scope = "orders:read payments:read"
~~~

These are **two separate scopes**, not a permission string that can be probed via keyword search.

| Granted scope | Required scope | Conclusion |
|---|---|---|
| `orders:read` | `orders:read` | Pass. |
| `orders:read:any` | `orders:read` | Fail unless a separate mapping policy exists. |
| `Orders:Read` | `orders:read` | Fail: case-sensitive. |
| `orders:write` | `orders:read` | Does not pass by default. |
| `payments:refund` | `payments:read` | Does not pass by default. |
| `orders:*` | `orders:cancel` | Does not pass by default: wildcard is not standard semantics. |
| `orders:read payments:read` | `payments:read` | Pass if audience also matches. |

**Do not write:**

~~~javascript
// Sai: "orders:read:any" chứa "orders:read" nhưng không phải scope đó.
if (introspection.scope.includes("orders:read")) {
  authorize();
}
~~~

### TypeScript example parsing scopes per RFC contract

~~~typescript
// Theo RFC 6749: scope-token chứa các ký tự ASCII cho phép,
// không chứa SPACE và được phân cách bằng đúng một SPACE.
const SCOPE_TOKEN = /^[\x21\x23-\x5B\x5D-\x7E]+$/;

function parseScopeSet(raw: unknown): Set<string> {
  if (typeof raw !== "string") {
    throw new Error("scope_not_a_string");
  }
  if (raw === "") return new Set();

  const items = raw.split(" ");
  if (items.some(s => !s || !SCOPE_TOKEN.test(s))) {
    throw new Error("invalid_scope_format");
  }
  return new Set(items);
}

function satisfiesScopes(
  granted: ReadonlySet<string>,
  allOf: readonly string[] = [],
  anyOf: readonly string[] = []
): boolean {
  const allMatched = allOf.every(s => granted.has(s));
  const anyMatched = anyOf.length === 0 || anyOf.some(s => granted.has(s));
  return allMatched && anyMatched;
}

const scopes = parseScopeSet("orders:read payments:read");
console.log(satisfiesScopes(scopes, ["orders:read"])); // true
console.log(satisfiesScopes(scopes, ["payments:refund"])); // false
console.log(satisfiesScopes(scopes, [], ["orders:cancel", "orders:read"])); // true
~~~

The snippet above only **parses and compares scope data that has come from a trusted source**; it does not verify the access token itself. Only use scope names whose meanings the API policy explicitly knows. **Do not coerce types**, do not call `toLowerCase()`, and do not treat every syntactically valid scope name as a recognized permission.

If `scope` is missing from an introspection response, it can still be a structurally valid RFC 7662 response because `scope` is optional. However, an endpoint **requiring scopes** must not interpret a missing scope as “unlimited permissions”; there must be another trusted binding source or it must deny access.

## 8. Verification pipeline before evaluating scope

Exact scope name matching is useless if the token has not been verified. Order the decision layers at the RS:

~~~mermaid
flowchart TD
    A["Nhận request tại RS"] --> B{"Bearer token hợp lệ về cú pháp?"}
    B -->|"Không / thiếu"| C["400 / 401 theo ngữ cảnh"]
    B -->|"Có"| D["Đọc introspection cache còn hạn<br/>hoặc hỏi AS"]
    D --> E{"Có kết quả tin cậy?"}
    E -->|"Không"| F["Không cấp quyền<br/>Lỗi phụ thuộc, ví dụ 503"]
    E -->|"Có"| G{"active === true?"}
    G -->|"Không"| H["401 invalid_token"]
    G -->|"Có"| I{"Audience đúng API này?<br/>Token còn trong thời hạn?"}
    I -->|"Không"| H
    I -->|"Có"| J{"Scope đáp ứng policy endpoint?"}
    J -->|"Không"| K["403 insufficient_scope<br/>hoặc lỗi metadata phù hợp"]
    J -->|"Có"| L{"Chủ thể/Client có quyền<br/>với tài nguyên cụ thể?"}
    L -->|"Không"| M["403 / 404 theo chính sách"]
    L -->|"Có"| N["Thực thi API"]
~~~

### Pseudocode for orders-api

~~~text
authorize(request, endpointPolicy):
    token = extractExactlyOneBearerToken(request)
    if token missing:
        return 401 with Bearer challenge
    if token syntax invalid:
        return 400 invalid_request

    try:
        info = introspectOrUseApprovedCache(token, trustedAS, rsContext)
        validateIntrospectionSchema(info)
    catch timeout, as_unavailable, invalid_response, as_auth_error:
        return 503 Service Unavailable

    if info.active is not exactly true:
        return 401 invalid_token

    if not trustedAudienceMatches(info.aud, "orders-api"):
        return 401 invalid_token
    if info.exp exists and now >= info.exp:
        return 401 invalid_token

    grantedScopes = parseScopeUnderTrustedContract(info.scope)
    if requiredMetadataMissingOrMalformed(grantedScopes):
        return rejectByAuthorizationMetadataPolicy()

    if not evaluateScopePolicy(grantedScopes, endpointPolicy):
        return 403 insufficient_scope

    principal = resolveTrustedPrincipal(info)
    if not canActOnObject(principal, request.resourceId, endpointPolicy):
        return 403 or 404 according to policy

    return processRequest()
~~~

This is **pseudocode**, not production middleware. You must add `nbf` and issuer checks per contract, sender-constrained tokens if applicable, timeouts, mTLS/TLS, multi-AS mechanisms, and parser error handling. Most importantly: **never use scope as a shortcut to replace `active`/audience**.

### HTTP responses to distinguish

Under [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750):

| Situation | Common RS response | Meaning for Client |
|---|---|---|
| Missing token | **401** and appropriate Bearer challenge | Access token is needed. |
| Token inactive/expired/wrong audience | **401**, possibly `invalid_token` | Request an appropriate token if allowed; do not reuse rejected token. |
| Token active but missing endpoint scope | **403** `insufficient_scope` | Additional granted permission is needed, do not retry infinitely with the same token. |
| Token has sufficient scope but lacks object permission | **403/404** per policy | Not allowed to execute the business operation. |
| Introspection timeout/5xx/bad schema | Possibly **503** dependency error | No proof token is valid; do not assume token was revoked. |

Example insufficient-scope error:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:cancel"
Cache-Control: no-store
~~~

Example when token is considered inactive by the AS:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

Do not include raw tokens, introspection credentials, or sensitive internal policy info in `error_description`, logs, or query strings.

## 9. Per-API scopes with gateways and microservices

### 9.1. What does an API gateway check?

An API gateway can receive Bearer tokens in front of backend RSs:

~~~mermaid
flowchart LR
    C["Client"] -->|"Bearer token"| G["Gateway"]
    G -->|"orders-api request"| O["Orders RS"]
    G -->|"payments-api request"| P["Payments RS"]
    G -->|"Introspection nếu được cấu hình"| AS["Authorization Server"]
    O -->|"Introspection hoặc identity context tin cậy"| AS
    P -->|"Introspection hoặc identity context tin cậy"| AS
~~~

Responsibilities must be clearly delineated:

- **The gateway can** verify tokens, audiences, and preliminary scopes based on configured routes/APIs.
- **The RS must still** check business permissions (e.g., whether user-42 is allowed to refund payment 123), unless another trusted policy layer genuinely already performed that check.
- If the gateway forwards metadata to the RS, the connection must be authenticated and protected; the RS must not trust `X-Scopes` or `X-User` headers sent directly by the Client.
- Avoid letting the gateway use **the gateway's own audience** to infer that all downstream APIs are authorized. The audience contract must represent the actual protected resources.
- The RS must not accept direct traffic bypassing the gateway if the trust model requires all requests to pass through the gateway.

### 9.2. Service-to-service: do not blindly forward incoming tokens

A request flows across services:

~~~text
shopping-web --> orders-api --> payments-api
~~~

A token with `aud=["orders-api"]`, `scope="orders:read"` was issued for **shopping-web to call orders-api**. **orders-api must not simply forward that token to payments-api** and expect it to be accepted.

When orders-api needs to call payments-api, consider:

1. **Client credentials** for orders-api's own workload permissions when it is a service action not requiring end-user identity.
2. **OAuth 2.0 Token Exchange ([RFC 8693](https://www.rfc-editor.org/rfc/rfc8693))** or an AS-supported on-behalf-of mechanism when user authorization context must be propagated to another API.
3. The AS must verify permissions, target resource, actor/delegation, and **never grant scopes beyond the authority** of the Client/subject; the new token needs an audience for payments-api and minimal scope.

Not every AS supports token exchange; this is an **architectural choice**, not a mandatory requirement of opaque tokens.

### 9.3. Scope does not replace tenant isolation

If a token has `inventory:read` and audience `inventory-api`:

~~~text
GET /tenants/tenant-B/inventory
~~~

the request must still be denied if the Client is only allowed to access **tenant-A**. A tenant ID in a Client-chosen URL **is not proof of permission**. The RS must use AS-verified identity/metadata or a trusted authorization service to decide.

A design may include tenant metadata in the token/introspection response, but tenant isolation must be enforced consistently across APIs, database queries, and data caches.

## 10. Scope changes over the token lifecycle

There are two distinct questions:

1. **What scopes was the token originally granted?**
2. **At the moment the RS handles a request, is that permission still allowed to apply?**

RFC 7662 does not force every AS to recompute all business permissions on every introspection. Two common models are:

| Model | What the AS returns when permissions change | What to watch out for |
|---|---|---|
| **Scope snapshot at issuance** | AS keeps returning the original scopes until the token expires or is revoked. | Removing permissions early may require **revoking the token/session** or checking current permissions at the RS. |
| **Scope recomputed/restricted at introspection** | AS may return reduced scopes or `active:false`. | The RS learns about it after a new introspection; caches may still hold old results. |

For example, at **10:00:00** the AS confirms the token:

~~~json
{"active":true,"scope":"orders:read orders:cancel","aud":["orders-api"]}
~~~

At **10:00:05** an administrator removes `orders:cancel`. If the AS updates the returned scope to `orders:read`, an RS introspecting **immediately** can reject the cancel operation. However, if the RS cached the old metadata for 30 seconds, it **may** continue seeing the cancel permission until the cache expires.

### Introspection caching and TTL

When the AS returns `exp`:

~~~text
remainingLifetime = max(0, exp - now)
positiveCacheTTL  = min(configuredMaxTTL, remainingLifetime)
~~~

If `exp` is absent, use a finite TTL per the security contract with the AS. Never cache active tokens indefinitely. In addition:

- Caches must be partitioned by **issuer/AS, tenant, Resource Server, and introspection permission context** when metadata can differ between callers.
- **Do not cache `allow=true` decisions from old route policies** if the RS just updated its scope policy; apply the current policy to unexpired metadata or invalidate appropriately.
- Account for the time it takes the AS to propagate state to replicas, gateways, and RS instances; permission revocation guarantees depend on **the slowest node to observe the change**.
- Do not log raw Bearer tokens or cache keys that could expose the intact token.
- Caching `active:false` and caching AS errors are two different matters; **do not map timeouts/5xx to inactive**.

### Revocation and narrow scopes

When a sensitive permission like `payments:refund` is revoked urgently, decide whether to use:

- **Token revocation** via the AS mechanism (potentially using RFC 7009 if implemented).
- **Effective scope reduction** when the AS supports re-evaluating permissions.
- **Short-lived tokens**, reducing the permission exposure window.
- **Separate status/ACL checks at the RS** for high-risk transactions, even when the token has the scope.
- **Cache TTL/invalidation** measured against the revocation SLO.

Opaque tokens **do not guarantee instant scope revocation** merely because introspection is used: RSs may still hold stale caches, AS replication may lag, and network incidents can occur.

## 11. Preventing overly broad grants when operating scopes

### 11.1. Governance process for a new scope

When creating `payments:refund`, there should be a specification including:

| Governance field | Content to record |
|---|---|
| **Scope name** | `payments:refund`, case-sensitive. |
| **Owner** | Team responsible for payments-api and issuance policy. |
| **Purpose** | Allows initiating a refund request per workflow. |
| **Valid audience** | payments-api (per AS/RS binding). |
| **Endpoint/policy** | `POST /payments/{id}/refunds` and business checks. |
| **Clients permitted to request** | List of confidential/public clients suitable per grant. |
| **Consent/step-up required?** | Based on risk level and user model. |
| **Token lifetime, revocation, audit** | Policies for sensitive actions. |
| **Change plan** | Rollout, documentation, migration, deprecation, testing, and monitoring. |

**The clearer the scope names, the better the auditability and avoidance of cross-API permission mix-ups.** Still, avoid having so many hyper-granular scopes that they become unmanageable; each scope should have an easily identifiable business meaning and a reasonable authorization range.

### 11.2. API versioning and scopes

Not every API version bump needs a new scope:

- If `GET /v1/orders/{id}` and `GET /v2/orders/{id}` perform the same order-reading behavior at the same sensitivity level, both can share `orders:read`.
- If the new version exposes additional sensitive data, consider a new scope such as `orders:sensitive:read` or additional policy.
- If an old scope was already too broad, silently changing its meaning can break Clients or unintentionally expand permissions. There should be a migration plan with a transition phase, AS policy-based issuance, and RS usage monitoring.
- Do not put `v2` in a scope name just because the route is `/v2`; use it only when an actual permission difference must be distinguished.

### 11.3. Avoiding privilege escalation via “admin” scopes

A token with `orders:admin` may be considered powerful in a product sense, but **OAuth does not automatically interpret hierarchical permissions**. If the API's policy allows `orders:admin` to substitute for `orders:read`, state the rule **explicitly**:

~~~text
canReadOrderScope = has("orders:read") OR has("orders:admin")
canCancelOrderScope = has("orders:cancel") OR has("orders:admin")
~~~

At the same time, verify **who is allowed to request admin scopes**, whether approval/step-up is needed, the audience, and object-level permissions. Never grant admin just because a Client sends `scope=orders:admin` in a token request.

## 12. Error handling and fault tolerance

An RS protecting an API with opaque tokens depends on introspection being able to supply trusted metadata. Distinguish:

| Issue | Example | Correct behavior |
|---|---|---|
| Token **inactive** | AS returns HTTP 200, `active:false`. | 401 invalid_token; no need to check scope further. |
| Token active but **missing scope** | `scope="orders:read"`, endpoint requires `orders:cancel`. | 403 insufficient_scope. |
| Token active but **wrong audience** | `aud=["payments-api"]`, request sent to orders-api. | Reject token for current API, usually 401. |
| Token active, valid scope, but **wrong tenant/object** | user-42 accesses user-99's order. | 403/404 per business policy. |
| **Missing scope metadata** at endpoint requiring scope | AS returns no scope; no other trusted binding. | Do not authorize; distinguish policy/contract error from inactive. |
| **AS returns 401/403** due to bad RS credentials | Introspection endpoint rejects RS. | Do not infer token inactive; handle configuration/dependency error. |
| **AS timeout, 429, 5xx, malformed JSON** | No trusted status available. | Fail closed, possibly return 503; bounded retries. |

**Never grant access merely because the AS failed.** When there is no unexpired, trusted introspection result, the RS should fail closed. Expired cache results should only be used under an approved, tightly bounded, and well-observed risk exception; they are not safe defaults.

Resilience measures to consider include finite timeouts, backoff/jitter, retry limits, connection pooling, circuit breakers, single-flight coalescing for introspection of the same token, and monitoring latency/revocation windows. They help protect system availability but **do not create access permissions**.

## 13. Case study: one Client calling two APIs

### Context

The **shopping-web** application has two features:

1. Display order history via **orders-api**.
2. Display payment status via **payments-api**.

The AS supports issuing tokens with separate resources/audiences. Chosen design:

| Token | Audience | Scope | Purpose |
|---|---|---|---|
| **Token O** | orders-api | `orders:read` | Read permitted orders. |
| **Token P** | payments-api | `payments:read` | Read permitted payments. |

The Client manages two separate tokens rather than merging them into `scope="orders:read payments:read"` with an unbounded audience just to save one token request.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as shopping-web
    participant AS as Authorization Server
    participant O as orders-api
    participant P as payments-api
    C->>AS: Xin Token O (orders-api, orders:read)
    AS-->>C: Opaque Token O
    C->>AS: Xin Token P (payments-api, payments:read)
    AS-->>C: Opaque Token P
    C->>O: GET /orders + Bearer Token O
    O->>AS: Introspect Token O
    AS-->>O: active=true, aud=orders-api, scope=orders:read
    O-->>C: Danh sách đơn đã phân quyền
    C->>P: GET /payments + Bearer Token P
    P->>AS: Introspect Token P
    AS-->>P: active=true, aud=payments-api, scope=payments:read
    P-->>C: Thanh toán đã phân quyền
    C->>P: GET /payments + Bearer Token O (gửi nhầm)
    P->>AS: Introspect Token O
    AS-->>P: Thông tin được phép hoặc active=false theo policy
    P-->>C: Từ chối vì token không dành cho payments-api
~~~

**Note:** The AS may return `active:false` to an RS not authorized to look up another API's token, rather than disclosing the token's audience. Regardless of how the AS handles it, payments-api **must not accept Token O** because there is no proof the token was validly issued for payments-api itself.

### Permission change scenario

At **10:00**, the Client has Token O (`orders:read`) and Token P (`payments:read`). At **10:05**, payment-viewing permission is revoked.

- The AS can revoke Token P or update the status/metadata returned when introspecting Token P.
- Token O for orders-api **is not automatically invalidated** unless AS/session policy requires it.
- If payments-api caches `active:true` for Token P, old permissions may still be accepted within the permitted cache TTL.
- If the AS is temporarily unavailable when the cache expires, payments-api must not let requests pass on the assumption that “the old token is probably still valid”.
- For sensitive actions like refunds, payments-api also enforces limits, ownership, approval, and business idempotency.

### Per-API scope test suite

| Scenario | Expected outcome |
|---|---|
| Token O active, aud=orders-api, scope=orders:read, user has permission on order | orders-api allows GET. |
| Token O active, aud=orders-api, scope=orders:read, cancel request | 403 insufficient_scope if endpoint requires orders:cancel. |
| Token O sent to payments-api | payments-api denies even though token is active elsewhere. |
| Token P active, aud=payments-api, scope=payments:read | payments-api allows GET if object permission passes. |
| Token P active, only has payments:read, but refund request | 403 insufficient_scope. |
| Token O has `orders:read:any` but endpoint requires `orders:read` | Does not match by exact match without a separate OR policy. |
| Token O has `Orders:Read`, endpoint requires `orders:read` | Does not match due to case-sensitivity. |
| Token O has right scope but belongs to another tenant | Denied by data authorization. |
| AS returns `active:false` for Token O | 401 invalid_token, do not evaluate scope. |
| AS times out when RS has no unexpired cache | Do not authorize; appropriate dependency error. |
| AS just removed `orders:cancel`, RS still has stale cache | Verify latency limit for enforcing permission changes. |
| Client sends `X-Scope: payments:refund` | Do not trust Client-asserted header. |
| Client requests `payments:refund` outside registered permissions | AS must reject/reduce permissions per policy. |
| RS receives `scope` as an array instead of string per RFC 7662 | Do not authorize; use only an adapter approved under the AS contract. |
| Gateway verifies, but Client accesses backend directly | RS/gateway must prevent bypass across trust boundaries. |

## 14. Common misconceptions

| Misconception | Reality |
|---|---|
| “Scope `orders:read` proves the token is for orders-api.” | Must still verify **audience** from a trusted source. |
| “An active token can be used at any API sharing the same AS.” | The target API must be a valid audience and the corresponding scope must pass. |
| “Requesting a scope means the Client was granted it.” | **The AS** decides the actually granted range, and may reduce or reject it. |
| “A scope named `:write` always implies `:read`.” | There is no default permission hierarchy in OAuth. |
| “`:admin` means the same thing to every RS.” | Permission relationships must be explicitly defined per API and policy. |
| “Use `string.includes()` to check scope.” | Prone to substring false positives; must exact-match each scope-token. |
| “Having the scope means viewing every record.” | The RS still checks **tenant, object ownership, and business permissions**. |
| “RS only needs scope checks at the gateway; backend needs no protection.” | You can only trust the gateway across tight authentication boundaries; backends still need appropriate policies. |
| “You can forward an access token from API A to API B.” | A's token is not valid for B by default; consider separate target tokens/token exchange. |
| “Revoking a scope at the AS is known immediately by every RS.” | Still depends on snapshot/dynamic scope, caching, and state synchronization. |
| “JWT automatically updates its scopes when a user loses permissions.” | Signed claims do not update themselves; a new token or state mechanism is needed. |
| “Introspection returning HTTP 200 is enough.” | Must examine **`active`**, audience, scope, lifetime, and object permissions. |
| “If AS fails, let API calls through to preserve uptime.” | Without trusted verification, default to **fail closed**. |

## 15. Self-check questions

1. Distinguish **audience**, **scope**, **subject**, and **permissions on a specific order** using the orders-api example.
2. Why must a token with `aud=["orders-api"]` and `scope="orders:read"` not be used at payments-api?
3. Are per-API scopes mandatory RFC OAuth 2.0 names? If not, how should an organization govern scope names?
4. The AS receives a request for `orders:read orders:cancel` but grants only `orders:read`. Which source must the RS trust to decide permissions?
5. Does `orders:read:any` automatically satisfy `orders:read`? Why or why not?
6. When an endpoint requires two scopes under an **AND** condition, how does evaluation differ from an **OR** condition?
7. The `orders:cancel` scope passes, but the order is already delivered and the user lacks cancellation permission. What should the RS do?
8. In microservices, why should a token intended for orders-api not be forwarded verbatim to payments-api?
9. Which parameter does RFC 8707 use for a Client to specify a target resource when requesting a token? How does it differ from scope?
10. With opaque tokens, where does the RS obtain scopes and which communication channel must be protected?
11. The AS returns `active:true` with no scope metadata; the endpoint requires `payments:refund`. May the RS allow it by default?
12. The AS revokes refund permission at 10:00:05, while the RS caches introspection for 30 seconds from 10:00:00. State the risk and mitigations.
13. When introspection times out, why should the RS not return `insufficient_scope` as if it had checked scopes?
14. When migrating `GET /v1/orders` to `GET /v2/orders`, when should `orders:read` be kept and when is a separate scope needed?
15. Design a scope catalog for an event-ticketing API, including at least view, book, cancel, and refund permissions; point out checks beyond scope.

**Key takeaway:** **Per-API scopes** help restrict the actions a token is permitted to perform at the **right Resource Server**, reducing excess privileges when a system has multiple APIs. The Resource Server must combine **`active`**, **audience**, **AS-confirmed scope**, **lifetime**, **sender constraints (if any)**, and **data-level authorization**. With **opaque access tokens**, introspection provides trusted metadata, yet permission freshness is also affected by how the AS manages scopes, token lifetimes, caching, revocation, and system fault tolerance.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework, Section 3.3 Scope](https://www.rfc-editor.org/rfc/rfc6749#section-3.3)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
