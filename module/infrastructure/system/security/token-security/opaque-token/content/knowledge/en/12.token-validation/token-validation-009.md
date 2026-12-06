# Validating Effective Scopes

## Lesson objectives

After this lesson, you will be able to:

- Explain **scope** in OAuth 2.0 as a way to describe the range of permissions granted to an access token, and distinguish **Client-requested scopes**, **Authorization Server (AS)-granted scopes**, **scopes returned by the AS during introspection**, and the **effective permissions of a request**.
- Validate **effective scopes** when a Resource Server (RS) receives an **opaque Bearer access token**, based on **token introspection** results per RFC 7662 together with status, audience, and expiration constraints.
- Parse space-separated scope strings accurately, match **each scope token exactly**, and avoid substring-matching bugs, casing errors, or implicitly granting higher privileges.
- Design scope policies by endpoint, HTTP method, operation, and **AND/OR** relationships, while maintaining business authorization checks on each data object.
- Distinguish **invalid token (401)**, **valid token with insufficient scope (403)**, and **unverifiable due to AS failure (503)**.
- Understand how permission changes, revocation, token expiration, introspection caching, and system errors affect scope validation across distributed RSs.

## 1. What does effective scope mean?

In OAuth 2.0, **scope** is a set of permission identifiers helping the Client and authorization system describe the **access range** an access token is permitted to exercise. Names such as `orders:read`, `orders:write`, and `invoice:send` are **system-defined examples**, not a universal set of scopes standardized by OAuth 2.0.

In the **Token validation** chapter, "**validating effective scopes**" means the RS checks **permissions that have been verified and are validly applicable to the current token/request**, **not** trusting scopes self-declared by the Client in the API request.

Three layers must be distinguished:

1. **Token validity:** the token actually exists, **is active**, is within its allowed time window, and comes from a trusted source.
2. **Token authorization context:** the token is intended for the **current RS (audience)** and carries the **required scopes**.
3. **Business authorization:** the Client/subject is permitted to perform the action on the **specific resource**, which may depend on tenant, owner, data state, or organizational rules.

A token with scope `orders:read` does not necessarily allow reading **every order**. Similarly, a token with scope `orders:write` is not automatically usable at another API such as `payments-api`.

We can express the general access condition as:

~~~text
Allowed(request)
  = TokenIsTrustedAndActive
    AND TimeAndTokenBindingValid
    AND AudienceMatchesThisResourceServer
    AND RequiredScopesSatisfied
    AND BusinessPolicyAllowsActionOnTarget
~~~

This expression describes **conditions that must all be satisfied together**, not a mandatory RFC algorithm. Depending on the system, sender-authentication bindings (e.g., mTLS-bound tokens), tenant, risk policy, or session conditions may also be needed.

## 2. Where is scope formed and transformed?

From when the Client requests a token to when the RS permits an API request, multiple scope values can appear:

| Context | Illustrative value | Who controls it? | May RS treat it as granted permission? |
|---|---|---|---|
| **Client-requested scope** at authorization/token endpoint | `orders:read orders:delete` | Client proposes; AS evaluates. | **No.** That is only a request. |
| **AS-granted scope** | `orders:read` | AS based on Client/subject rights, grant, resource, policy. | Yes, upon receiving trusted evidence per contract. |
| **Scope in token response** | `scope: "orders:read"` | AS informs the Client. | Client learns its range, yet **not a source for RS to trust** if Client forwards it. |
| **Scope in introspection response** | `scope: "orders:read"` | AS returns to an authorized introspection RS. | **Can be used** after verifying response and trust context. |
| **Scope self-sent by Client with API request** | `X-Scope: orders:delete` | Client sets it arbitrarily. | **No.** Not authorization evidence. |
| **Endpoint-required scope** | `orders:delete` | Policy at RS/API. | Used as comparison criteria, not a granted scope. |

**Point to remember:** the scope a Client **requests** does not equal the scope the AS **grants**. Nor are AS-granted scopes sufficient if the token has the wrong audience, was revoked, or fails object-level authorization.

### Example of the AS narrowing requested scope

Client wants:

~~~text
scope = "orders:read orders:write"
~~~

The AS may grant fewer permissions per policy:

~~~json
{
  "access_token": "opq_q7K3vN2wD8fA9zR6",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
~~~

The Client **must not** assume the token has `orders:write` merely because it requested it. At the Resource Server, a trusted introspection result may return:

~~~json
{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456000
}
~~~

That is the information the RS uses to evaluate permissions in this opaque-token architecture, alongside the RS's own policy.

## 3. Scope validation flow from Client to Resource Server

Suppose the system has:

- **Client:** `shopping-web`.
- **Authorization Server:** `auth.example.test`.
- **Resource Server:** `orders-api`.
- **Opaque access token:** a secret string whose structure neither Client nor RS infers.
- **Read-order endpoint:** `GET /orders/{id}` requiring `orders:read`.
- **Cancel-order endpoint:** `DELETE /orders/{id}` requiring `orders:delete`.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client (shopping-web)
    participant AS as Authorization Server
    participant RS as Resource Server (orders-api)

    C->>AS: Xin token với scope yêu cầu
    AS->>AS: Xác thực/ủy quyền, tính scope được cấp
    AS-->>C: Opaque token + scope được cấp
    C->>RS: GET /orders/123 + Authorization: Bearer token
    RS->>AS: POST /introspect, xác thực RS
    AS-->>RS: active: true, scope: orders:read, aud: orders-api
    RS->>RS: active + audience + scope + quyền đơn hàng
    RS-->>C: 200 nếu mọi điều kiện đạt
    C->>RS: DELETE /orders/123 với cùng token
    RS->>RS: Token active nhưng thiếu orders:delete
    RS-->>C: 403 insufficient_scope
~~~

### Step 1 — RS extracts the Bearer access token

Client calls the API:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer opq_q7K3vN2wD8fA9zR6
Accept: application/json
~~~

Under [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750), the RS supports receiving Bearer tokens via the **Authorization header**. Avoid tokens in query strings whenever possible; never log raw tokens and never take scopes from untrusted headers like `X-User-Scopes`.

**Receiving a token does not mean the token is valid**. Opaque tokens must not be "decoded" by the RS to find scopes; a trusted verification source is needed.

### Step 2 — RS introspects the token with the AS

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-rieng-cua-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_q7K3vN2wD8fA9zR6&token_type_hint=access_token
~~~

In a real request, the token value must be **form URL-encoded**; `token_type_hint` is an optional hint. The introspection endpoint must be protected, the RS authenticated/authorized by the AS, and communication conducted over **HTTPS/TLS**.

For an active token, the AS may return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"],
  "sub": "user-42",
  "client_id": "shopping-web",
  "exp": 1893456000,
  "token_type": "Bearer"
}
~~~

Under [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662), **`active` is a required field** of a successful introspection response; **`scope` is an optional field** and when present is represented as a **space-separated string of scopes**. Other fields such as `aud`, `exp`, `sub`, and `client_id` may also be absent or restricted depending on the AS/RS contract.

If the token is expired, revoked, non-existent, or not permitted by the AS to be disclosed to the RS, the AS may return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

When **`active: false`**, the RS must reject the token and **must not continue evaluating scopes**. HTTP 200 from introspection only shows the AS handled the query; it does not prove the token is valid.

### Step 3 — RS checks audience, expiration, and scope

After obtaining a trusted **`active: true`** response, the RS checks:

1. **Audience:** the token is intended for `orders-api`. A token with scope `orders:read` yet audience `payments-api` must still be rejected at `orders-api`.
2. **Expiration:** the token is unexpired; if `exp` is present, the RS must not allow cache results to extend past this timestamp.
3. **Required scope:** endpoint `GET /orders/123` requires `orders:read`; the granted scope set must contain this **exact** name.
4. **Subject and business permissions:** is `user-42` allowed to read order 123?

**Scope is a necessary condition, not a replacement for resource authorization.** A token with `orders:read` for user-42 does not mean reading user-99's orders.

## 4. Parsing and matching scope strings accurately

### 4.1. Scopes are not substrings

According to [RFC 6749, section 3.3](https://www.rfc-editor.org/rfc/rfc6749#section-3.3), the `scope` value is a list of **scope-tokens** separated by **SPACE** characters; each token is **case-sensitive**.

Example:

~~~text
scope = "orders:read orders:write profile:read"
~~~

Corresponding permission set:

~~~text
{
  "orders:read",
  "orders:write",
  "profile:read"
}
~~~

Correct:

~~~text
hasScope("orders:read") === true
hasScope("orders:delete") === false
~~~

**Serious mistake:**

~~~javascript
// Không làm như vậy: kiểm tra chuỗi con có thể khớp nhầm scope!
if (scopeString.includes("admin")) {
  allowAdminAction();
}
~~~

For example, `scopeString = "not-admin"` also contains the substring `"admin"` even though **there is no `admin` scope**. Similarly, finding `"orders:read"` inside `"orders:read:any"` is a substring match, **not a matching scope-token**.

### 4.2. Rules to preserve

| Case | Conclusion under exact matching |
|---|---|
| Granted scope `orders:read`, required `orders:read`. | Pass. |
| Granted scope `orders:read:any`, required `orders:read`. | **Fail**, unless an explicitly declared hierarchy policy exists. |
| Granted scope `Orders:Read`, required `orders:read`. | **Fail** due to case mismatch. |
| Granted scope `orders:read profile:read`, required `profile:read`. | Pass. |
| Granted scope `orders:write`, required `orders:read`. | **Fail by default**; `write` does not automatically imply `read`. |
| Granted scope `orders:*`, required `orders:delete`. | **Fail by default**; `*` has no universal OAuth wildcard semantics. |
| Granted scope `orders:read-archive`, required `orders:read`. | Fail. |
| Granted scope `orders:read`, required `orders:write`. | Fail. |

**OAuth has no mandatory scope naming hierarchy.** To have `orders:admin` imply other operations or `orders:write` imply `orders:read`, the system must define, check, and govern that **permission relationship** as an explicit policy; avoid inferring it solely from string names.

### 4.3. Example TypeScript scope parser

The snippet below illustrates reading scopes from an **already verified introspection response**. It does not call the AS itself and is not a complete middleware:

~~~typescript
// Theo RFC 6749: scope-token là các ký tự ASCII hợp lệ,
// cách nhau bằng một ký tự SPACE. Không ép kiểu hay toLowerCase.
const SCOPE_TOKEN = /^[\x21\x23-\x5B\x5D-\x7E]+$/;

function parseScopeSet(raw: unknown): Set<string> {
  if (typeof raw !== "string" || raw.length === 0) {
    throw new Error("missing_or_invalid_scope_metadata");
  }

  const tokens = raw.split(" ");
  if (tokens.some((s) => s.length === 0 || !SCOPE_TOKEN.test(s))) {
    throw new Error("malformed_scope_metadata");
  }
  return new Set(tokens);
}

function hasAllScopes(
  granted: ReadonlySet<string>,
  required: readonly string[]
): boolean {
  return required.every((scope) => granted.has(scope));
}

function hasAnyScope(
  granted: ReadonlySet<string>,
  alternatives: readonly string[]
): boolean {
  return alternatives.some((scope) => granted.has(scope));
}

const granted = parseScopeSet("orders:read profile:read");
console.log(hasAllScopes(granted, ["orders:read"])); // true
console.log(hasAnyScope(granted, ["orders:delete", "orders:write"])); // false
~~~

The function uses **exact matching** without changing case. RFC rules permit specific ASCII characters and forbid SPACE within a scope-token name. In production, use only **registered/approved scope names**, avoiding treating every syntactically valid name as a meaningful permission.

If `scope` is missing, mistyped, or violates the AS contract, **endpoints requiring scopes must reject the request** or follow another designed trusted binding mechanism. The snippet intentionally throws an error to force callers to handle it explicitly; **never catch parse errors and default to granting all permissions**.

### 4.4. Can scope be an array?

In **RFC 7662**, the `scope` field is defined as a **string**. Some ASs, gateways, or frameworks may provide a `scp` claim as an array or another mapping. That is a **product/profile contract**, not to be confused with the standard type of `scope` in introspection.

If the RS needs to support `scp` or extension metadata:

- Explicitly define **which AS/issuer and profile** may use that structure.
- Convert only via a **trusted adapter** with schema validation and permission bounds.
- Never arbitrarily merge `scope`, `scp`, and Client-supplied headers to get the "broadest" permission set.
- If two data sources conflict, apply a defined safe policy and investigate; never default to taking the union of permissions.

## 5. Defining required scopes per endpoint

The Resource Server must maintain **its own policy** mapping routes/actions to required scopes, independent of what the Client requested.

Example:

| API | Required scope | Additional condition |
|---|---|---|
| `GET /orders/{id}` | `orders:read` | Subject is allowed to view the specific order. |
| `POST /orders` | `orders:create` | Subject is allowed to create orders in current tenant. |
| `PATCH /orders/{id}` | `orders:update` | Subject has update rights, order is in an editable state. |
| `DELETE /orders/{id}` | `orders:delete` | Subject is permitted to cancel/delete per policy. |
| `GET /orders/{id}/audit` | `orders:audit:read` | Appropriate internal role, tenant, and audit authorization. |

These scope names are **suggestions for an example system**, not a standard OAuth 2.0 scope list.

### 5.1. Requiring multiple scopes simultaneously (AND)

Suppose a sensitive reporting API requires **`orders:read` AND `reports:export`**. With only one scope, the request must be rejected:

~~~text
requiredAll = ["orders:read", "reports:export"]
granted     = ["orders:read"]

requiredAll.every(scope => granted.includes(scope)) // false
~~~

When using a `granted` array in illustrations, that is an **array already parsed** from a trusted introspection string, never directly from Client input.

### 5.2. Accepting one of multiple scopes (OR)

An API may accept **`orders:read` OR `orders:read:all`** per policy:

~~~text
requiredAny = ["orders:read", "orders:read:all"]
granted     = ["orders:read:all"]

Một trong hai scope xuất hiện => đạt điều kiện scope
~~~

This is an **explicitly configured OR rule**. Do not infer that a `:all` suffix automatically implies other scopes.

### 5.3. Composite policies

An endpoint may use an expression:

~~~text
scopePolicy =
    has("orders:read")
    AND (
        has("orders:export")
        OR has("orders:admin")
    )
~~~

Alongside the scope policy, the RS must still verify **audience, tenant, object access roles/permissions**, and all related data constraints.

**Never let the Client choose `requiredScope` or trusted `resourceOwnerId`.** Required scope names come from the RS's endpoint/policy configuration, while object permissions must be verified from trusted sources.

## 6. "Issued scope" and "current effective scope" can differ

A common mistake is assuming that if a token was initially issued `orders:write`, that permission remains effective until the token expires, **regardless of policy or user permission changes**. This depends on the AS/RS design.

There are at least two models:

| Model | When system permissions change | What the RS can observe |
|---|---|---|
| **Scope fixed at issuance (snapshot)** | Issued tokens may still carry original scopes until expiration or AS revokes the token/session. | If introspection still returns old scopes and `active: true`, the RS needs revocation/session/additional policy mechanisms to enforce privilege removal. |
| **Scope re-evaluated per AS policy** | The AS may narrow returned scopes or mark the token inactive when permissions are removed. | The RS can see reduced scopes or `active: false` **upon re-introspection**. |

**RFC 7662 does not itself require the AS to recompute current permissions from the business database on every introspection.** Thus, when an organization speaks of "effective scope", it must define the **authoritative source** and **how fast permission changes take effect**.

For example, an administrator revokes `orders:delete` from user-42:

- If the AS **actively revokes the token**, a new introspection can return `active: false`.
- If the AS **narrows active scopes**, a new introspection can return `scope: "orders:read"`.
- If the AS **only stores snapshots**, the old token may still be considered active with `orders:delete`; revocation/short-lived tokens or business permission checks at the RS are needed.
- If the RS has an **introspection cache**, stale responses may still be used until the cache expires or is invalidated.

**Do not promise "instant" scope revocation merely because the system uses opaque tokens.** AS behavior, permission sync delay, and RS caching must be demonstrated.

### Scope does not replace user permissions or per-object permissions

Suppose a token has `scope: "orders:read"` and the right audience. The Client requests `GET /orders/123`, yet the order belongs to user-99.

- **Scope:** passed.
- **Audience:** passed.
- **Token status:** may be active.
- **Order ownership:** **failed**.

The RS **must reject**. This is a scenario that often leads to Broken Object Level Authorization (BOLA) when systems check only tokens/scopes and skip data objects.

With the **client credentials grant**, the token usually represents a **workload** rather than necessarily a user. The RS may need to use `client_id` along with tenant bindings and service permissions instead of assuming `sub` is always a user ID.

## 7. Checking scopes in the right order alongside other attributes

A suitable pipeline for the RS:

~~~mermaid
flowchart TD
    A["Nhận API request"] --> B{"Có đúng Bearer token?"}
    B -->|"Không / sai cú pháp"| C["401 / 400 theo ngữ cảnh"]
    B -->|"Có"| D["Introspect hoặc dùng cache hợp lệ"]
    D --> E{"Kết quả từ AS tin cậy?"}
    E -->|"Không, AS lỗi"| F["503 hoặc lỗi phụ thuộc<br/>Không cấp quyền"]
    E -->|"Có"| G{"active === true?"}
    G -->|"Không"| H["401 invalid_token"]
    G -->|"Có"| I{"Đúng audience và thời hạn?"}
    I -->|"Không"| H
    I -->|"Có"| J{"Có metadata scope hợp lệ<br/>cho policy endpoint?"}
    J -->|"Không"| K["Không cấp quyền;<br/>xử lý thiếu metadata"]
    J -->|"Có"| L{"Đủ scope theo AND/OR?"}
    L -->|"Không"| M["403 insufficient_scope"]
    L -->|"Có"| N{"Được phép với đối tượng dữ liệu?"}
    N -->|"Không"| O["403 / 404 theo policy"]
    N -->|"Có"| P["Xử lý request"]
~~~

### Pseudocode for a Resource Server

~~~text
authorize(request, requiredPolicy):
    bearer = extractExactlyOneBearerCredential(request)
    if bearer missing:
        return 401 with WWW-Authenticate: Bearer
    if bearer malformed:
        return 400 invalid_request

    try:
        meta = lookupTrustedIntrospectionCache(bearer, rsContext)
        if meta missing:
            meta = introspectWithConfiguredAS(
                token=bearer,
                rsAuthentication=serverSideCredentials,
                timeout=finiteTimeout
            )
            validateIntrospectionResponse(meta)
            cacheWithApprovedTTL(bearer, rsContext, meta)
    catch AS_failure or malformed_response or network_timeout:
        return 503 Service Unavailable

    if meta.active is not exactly true:
        return 401 invalid_token

    if not hasTrustedAudience(meta, "orders-api"):
        return 401 invalid_token
    if meta.exp exists and now >= meta.exp:
        return 401 invalid_token
    if meta.nbf exists and now < meta.nbf:
        return 401 invalid_token

    try:
        granted = parseCanonicalScopeSet(meta.scope)
    catch missing_scope or malformed_scope:
        return rejectByMandatoryScopePolicy()

    if not evaluateEndpointScopePolicy(requiredPolicy, granted):
        return 403 insufficient_scope

    if not isAllowedOnResource(meta, request.method, request.resourceId):
        return 403 Forbidden

    return continueProcessing()
~~~

This is **pseudocode**, not a complete library. Points requiring explicit implementation: per-route scope mapping, strict Boolean `active` check, `aud` parsing per AS contract, response limits, multi-issuer/tenant handling, and sender binding if present.

If **`scope` is absent while the API requires scopes**, the RS **must not allow by default**. Returning 403 for insufficient permissions or reporting an AS/RS contract error is an integration decision to standardize; if the AS returns **mistyped** metadata, distinguish this as a **verification/contract error** rather than asserting the token was revoked.

## 8. HTTP 401, 403, and 503: do not conflate the causes

Under OAuth 2.0 Bearer Token Usage ([RFC 6750](https://www.rfc-editor.org/rfc/rfc6750)), states are distinguished:

| Case | Usually appropriate RS response | Meaning |
|---|---|---|
| Missing token on auth-required endpoint | **401 Unauthorized**, Bearer challenge. | Client needs an appropriate access token. |
| Introspection returns `active: false` | **401**, typically `invalid_token`. | Token is not accepted. |
| Active token meant for a different audience | Usually **401 invalid_token**. | Token does not match receiving RS. |
| Active token, right audience, missing required scope | **403 Forbidden**, `insufficient_scope`. | Granted permissions do not satisfy the action. |
| Active token with scope, lacking permission on specific object | **403**, sometimes **404** per policy. | Business authorization failure. |
| Introspection HTTP 401/403 due to RS mis-authenticating with AS | Dependency/config error, possibly **503** to Client. | **Do not conclude** the access token was revoked. |
| Introspection timeout, 429/5xx, schema-invalid JSON | Verification error, possibly **503**. | No trustworthy token evidence. |

**Example Client lacking scope:**

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:delete"
Cache-Control: no-store
~~~

**Example inactive token:**

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

**Example introspection unavailable:**

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Cache-Control: no-store

{"error":"temporarily_unavailable"}
~~~

The 503 JSON body is only an **illustrative convention of orders-api**, not a mandatory error payload in RFC 7662. In errors returned to the Client, never expose tokens, RS credentials, sensitive internal policy names, or object data the Client is not allowed to see.

### How should the Client react?

- On **401 invalid_token**, stop using the old token; obtain a new token via an appropriate grant if permitted, bounding retry count.
- On **403 insufficient_scope**, **refreshing with the same permissions does not create new permissions**; a flow to request additional scopes or adjust grant policy at the AS is needed when permitted.
- On **business 403/404**, do not attempt privilege escalation by swapping object IDs or adding self-declared scope headers.
- On **503**, apply bounded retries with backoff if the operation is safe; do not conclude Client credentials are wrong or the token was revoked.

## 9. How does introspection caching affect "effective scope"?

A Resource Server can cache introspection results to reduce AS queries. However, the cache retains both the **active state and scope metadata observed at an earlier point in time**.

Suppose a token is issued `orders:read orders:delete` and the RS caches introspection for **30 seconds**:

| Time | At AS | At RS |
|---|---|---|
| **10:00:00** | Token active, has both scopes. | Introspects, caches `active: true` and both scopes until 10:00:30. |
| **10:00:05** | AS revokes `orders:delete` via scope-narrowing mechanism. | Cache does not automatically update with AS. |
| **10:00:10** | AS already returns narrowed scope if queried. | RS **may still see old scopes**, depending on cache policy. |
| **10:00:30** | AS returns narrowed scope. | Cache expires; RS re-introspects and denies delete operation. |

In this example, the RS may continue seeing `orders:delete` as granted for **nearly 25 extra seconds** after the AS removed the permission. If the AS **revokes the entire token**, it can return `active:false` when the RS queries again.

**Cache TTL must be chosen according to permission-sync and revocation targets**, not performance alone. If a scope can be revoked urgently within 5 seconds, a 60-second cache fails that target without a reliable invalidation mechanism.

### Basic TTL bounds

If the AS provides a trusted `exp`:

~~~text
remainingTokenLifetime = max(0, exp - currentTime)
positiveCacheTTL = min(configuredMaximumTTL, remainingTokenLifetime)
~~~

- Never cache `active:true` **past token expiration**.
- If the AS omits `exp`, enforce a finite TTL per contract; never treat scopes as valid indefinitely.
- Cache must be partitioned by **AS/issuer, RS, tenant, and introspection context** when metadata depends on the caller.
- When the **RS's route scope-mapping policy changes**, the RS must evaluate the **new policy** against unexpired metadata, or invalidate cached decisions; never cache an immutable `allow=true` decision across policy changes.
- If using permission/revocation events for early cache eviction, design handling for **lost events**, re-syncing, and monitoring lag at the slowest instance.
- Never put raw tokens into cache keys that can leak through logs/metrics or error messages.

### Cache design for sensitive endpoints

A high-risk API may need shorter TTLs, per-request introspection, or extra status checks. Never assume a single TTL fits every operation. Permission-revocation propagation across regions also depends on **AS replicas, gateways, RS instances, and cache policy**.

## 10. When the Authorization Server fails

**Being unable to introspect a token** does not mean **the token lacks scope** or **the token was revoked**.

| Situation | What does the RS know? | Reference behavior |
|---|---|---|
| AS returns `active:true`, valid scope | Has permission data from a trusted source. | Check audience/scope/object. |
| AS returns `active:false` | Token inactive in lookup context. | 401 invalid_token. |
| AS returns HTTP 401 due to wrong RS introspection credentials | RS is unauthorized to query; no token result. | Do not authorize; alert config/dependency error. |
| AS returns HTTP 200 yet `scope` is an array violating contract | Metadata does not match expected standard schema. | Do not authorize from untrusted data; integration error if policy needs scope. |
| AS returns 5xx/timeout, cache unexpired and valid | May use verified result within approved TTL. | Re-check remaining conditions per current policy. |
| AS returns 5xx/timeout, cache expired | No sufficiently trustworthy result remains. | **Fail closed**; possibly return 503. |

**Fail closed** means not authorizing when trusted verification is lacking. It does not mean every error must become 401; a 503 can accurately reflect a dependency error without trapping Clients in refresh/login loops.

Useful operational mechanisms:

1. **Finite timeouts**, bounded retries, and backoff for introspection.
2. **Connection pooling**, concurrency limits, and circuit breakers against AS overload.
3. Metrics separating **inactive tokens**, **insufficient_scope**, **wrong audience**, **AS errors**, and **parser errors**.
4. Logging/tracing controls: never record raw Bearer tokens, Client secrets, or introspection credentials.
5. Testing during AS network partitions, slow AS replicas, newly expired RS caches, and recent scope-policy changes.
6. If **expired-TTL cache** must be used during an incident, require explicit risk sign-off with time/endpoint bounds; this is **not a safe default** as it can honor revoked permissions.

## 11. Authorizing across multiple APIs, multiple tenants, and distinct tokens

### 11.1. Audience and scope must both match

A token issued for **billing-api** might carry `invoices:read`. If sent to **orders-api**, the RS must reject even if the Client hits a valid route and the token is still `active:true`.

In multi-API systems, avoid vague scope names like `read` or `write` without clear context rules. Systems can namespace scopes by resource, e.g., `orders:read`, `payments:read`, yet **a scope name itself does not replace audience**.

### 11.2. Tenant is an independent boundary

A token with `orders:read` does not implicitly grant access to **tenant B** if the subject belongs only to **tenant A**. Scope is an API-level operation permission; tenant and object checks must come from trusted metadata/sources, never from Client-supplied query parameters.

Example:

~~~text
active        = true
aud           = orders-api
scope         = orders:read
principal     = service-inventory-A
allowedTenant = tenant-A

GET /tenants/tenant-B/orders/123
=> Từ chối theo chính sách tenant dù scope hợp lệ.
~~~

### 11.3. How do JWT scopes differ from opaque token scopes?

- With **opaque access tokens**, the RS usually receives scopes from a trusted **introspection response**, typically as a string per RFC 7662.
- With signed **JWT access tokens**, the RS can read scopes from verified claims according to the **token profile** agreed by AS and RS (e.g., [RFC 9068](https://www.rfc-editor.org/rfc/rfc9068)).
- Regardless of token type, check **issuer, audience, expiration, permissions**, and architectural revocation mechanisms.
- If an RS verifies JWTs locally without online state, recent AS scope changes/permission revocations **are not automatically noticed by the RS** prior to token expiration; short-lived tokens, denylists, sessions, events, or introspection are needed when appropriate.

**Never use an ID token to call a Resource Server in place of an access token.** ID tokens serve OpenID Connect user-identity contexts and do not substitute for API authorization.

## 12. Case study: changing the scopes of an active token

### Requirements

An enterprise has two APIs:

- `GET /orders/{id}` requires `orders:read`.
- `DELETE /orders/{id}` requires `orders:delete`.

A Client is issued an opaque access token for `orders-api` with scopes:

~~~text
orders:read orders:delete
~~~

At **14:00:00**, the AS returns introspection `active:true` with both scopes. The RS caches the result for **20 seconds**. At **14:00:03**, an admin removes delete permission and the AS is configured to **reduce effective scopes in introspection** rather than marking the token inactive.

### Timeline

| Time | Action | Possible verdict |
|---|---|---|
| 14:00:00 | RS introspects; caches active + both scopes until 14:00:20. | GET/DELETE can pass the scope step, yet still require object authorization. |
| 14:00:03 | AS updates permission state, dropping `orders:delete`. | AS is ready to return narrowed scope when queried again, once updates sync. |
| 14:00:05 | Client calls DELETE on same RS, cache unexpired. | **May** still pass scope check from stale data; risk of honoring newly removed permission. |
| 14:00:20 | RS cache expires. | Fresh introspection sees only `orders:read` if AS updated. |
| 14:00:21 | Client calls GET. | Passes scope step, if token remains active and other conditions pass. |
| 14:00:22 | Client calls DELETE. | **403 insufficient_scope** due to missing `orders:delete`. |

**Assessment:** A design aiming for "removed delete permission takes effect within 5 seconds" **fails** if active cache has a 20-second TTL and no invalidation mechanism. Adjust TTL, add reliable revocation notifications, check current permissions at the RS, or apply another measured policy.

### Test matrix

| Input from introspection / context | Expected outcome |
|---|---|
| `active:false`, regardless of scope | Reject token, usually 401. |
| `active:true`, right audience and scope `orders:read`; GET on permitted order | Allow. |
| `active:true`, only `orders:read`; DELETE requiring `orders:delete` | 403 insufficient_scope. |
| `active:true`, scope `orders:read:any`; endpoint requiring `orders:read` | No match under exact matching. |
| `active:true`, scope `Orders:Read`; endpoint requiring `orders:read` | No match due to case sensitivity. |
| `active:true`, `aud: ["payments-api"]`; calling orders-api | Reject due to wrong audience. |
| `active:true`, sufficient scope yet accessing another tenant's data | Reject per business permissions. |
| `active:true`, missing scope field at endpoint requiring `orders:delete` | Do not authorize; missing mandatory metadata per policy. |
| `active:true`, scope has array type instead of string | Do not silently broaden permissions; schema/contract error if no trusted adapter. |
| `active:true`, scope contains unusually long names, invalid encoding/syntax | Validate input, bound size, do not authorize on parse failure. |
| `active:true` yet `exp` already passed | Reject token. |
| AS timeout, no unexpired cache | Fail closed; handle dependency failure, possibly 503. |
| Active cache holds old scope before permission removal | Tolerated at most within approved risk window; re-check once TTL expires. |
| RS changes route policy from read to write while active metadata is cached | Apply **new policy** per request, never reuse allow verdict from old policy. |

## 13. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| "Whatever scope the Client requests, the token definitely has it." | AS can reject or grant narrower scopes; RS trusts only verified data. |
| "`active:true` means having every scope." | Active only states the token is active; does not decide action scope. |
| "`scopeString.includes('read')` is enough." | Substring matching can grant permissions erroneously; parse scope-tokens and match exactly. |
| "`orders:write` always implies `orders:read`." | OAuth has no default hierarchy rule. |
| "`Orders:Read` and `orders:read` are the same." | Scope-tokens are case-sensitive. |
| "`scope` in introspection is always an array." | RFC 7662 defines a **string** of space-separated scopes. |
| "Missing scope field means full permissions." | Scope is optional in introspection; RS must have a trusted contract/binding or reject scope-requiring endpoints. |
| "Right scope means permitted on every object." | Data permissions, tenant, ownership, and business conditions remain mandatory. |
| "Removing scope at AS is instantly known by every RS." | Depends on how AS reflects changes, RS/gateway caching, and multi-node sync. |
| "HTTP 401 from introspection means token inactive." | RS may have mis-authenticated with AS; that is an inability-to-verify error. |
| "Scope from Client-sent headers can be used." | Self-declared headers are not a trusted authorization source. |
| "JWT carrying scope automatically knows permissions were revoked." | Signed claims do not update after issuance; status checks are needed for early revocation. |

## 14. Self-check questions

1. How does **effective scope** differ from **Client-requested scope**? When can the two sets differ?
2. AS returns `{"active":true,"scope":"orders:read","aud":["orders-api"]}`. Client calls `DELETE /orders/123` requiring `orders:delete`. What error does the RS return?
3. Why is `scopeString.includes("admin")` a dangerous permission check?
4. Does `orders:read:any` automatically satisfy scope `orders:read`? If permission hierarchy is desired, what must the system do?
5. Are scopes case-sensitive? Why should parsers avoid `toLowerCase()`?
6. `active:true` yet audience is `payments-api`: how must `orders-api` behave even if the scope looks right?
7. Why does scope `orders:read` still not permit reading an order of another tenant?
8. AS reduces token scope at 14:00:03, while RS cached prior metadata until 14:00:20. What risk occurs during this window?
9. If the AS omits scope while the API requires `orders:delete`, is the RS allowed to assume the token has permission?
10. Distinguish an HTTP 401 from the **RS when a token is inactive** from an HTTP 401 from the **introspection endpoint when RS credentials are wrong**.
11. Give a scenario where an **AND** condition between two scopes fits better than an **OR** condition.
12. JWT has signed scopes, whereas opaque tokens are verified via introspection. When a subject's permission is revoked, why can the two architectures observe the change with different latencies?
13. Which points (AS replica, RS, gateway, cache, policy engine) must be measured when committing that "revoked scope takes effect across all APIs within at most 5 seconds"?

**Key takeaway:** **Validating effective scopes** is the Resource Server's responsibility based on **information confirmed by the AS**, never on scopes the Client requested or self-declared. An allow decision must simultaneously satisfy **active token**, **audience**, **expiration**, **exact scope**, and **resource authorization**. Scope changes are observed by the RS only according to the designed issuance/revocation, introspection, cache, and sync mechanisms; when unable to verify, the system must handle errors safely instead of granting access.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework, section 3.3 Access Token Scope](https://www.rfc-editor.org/rfc/rfc6749#section-3.3)
- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
