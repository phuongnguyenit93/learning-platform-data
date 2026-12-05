# The scope Field

**Chapter:** Introspection response  
**Module:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

When a **Resource Server (RS)** receives an opaque access token from an OAuth Client, it cannot decode the token string itself to know which permissions the client was granted. Typically, the RS sends the token to the Authorization Server's (AS) **introspection endpoint** per **RFC 7662**. An important field in the response is **`scope`**: the list of access scopes associated with the token.

**`scope` answers the question "which permission scopes was the token granted?"**, not the full question "is this request allowed?". The RS must still verify `active`, audience, expiration, sender constraints if applicable, and business permissions on the specific resource.

This lesson focuses on **the meaning, syntax, validation, and use of the `scope` field in the introspection response**, along with common mistakes when building APIs with opaque token authentication.

## 1. Where does `scope` appear in the OAuth 2.0 flow?

Suppose the application `orders-web` requests permission to read orders from `orders-api`. Along the path, there are three places where the term `scope` commonly appears:

1. **Authorization request:** The client proposes `scope=orders:read`. This is the **requested** scope, not an automatically granted permission.
2. **Token issuance response:** The AS may return `scope` to inform the **actually granted scope**, especially when it differs from what the Client requested.
3. **Introspection response:** The AS may provide the `scope` associated with the access token so the RS can enforce API policies.

| Context | Sender → Receiver | What the `scope` field indicates |
|---|---|---|
| Authorization request or token request per grant | Client → AS | Desired permissions, subject to AS evaluation. |
| Token response | AS → Client | Permission scopes the AS granted to the token; follows OAuth 2.0 response rules. |
| **Introspection response** | **AS → RS** | **Permission scopes associated with the token the RS is checking.** |

Do not let the RS read `scope` from a header sent by the Client itself, such as `X-Scopes: orders:write`, and treat it as equivalent to a scope granted by the AS. **The authoritative source is the AS** over a protected protocol/channel.

### Diagram from requested scope to verified scope

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client (orders-web)
    participant AS as Authorization Server
    participant RS as Resource Server (orders-api)
    C->>AS: Yêu cầu token với scope=orders:read orders:write
    AS->>AS: Kiểm tra client, grant và chính sách
    AS-->>C: opaque access token, scope=orders:read
    C->>RS: GET /orders + Bearer opaque token
    RS->>AS: POST /introspect + xác thực RS
    AS-->>RS: active=true, scope="orders:read", aud=["orders-api"]
    RS->>RS: Kiểm active, aud, scope và quyền dữ liệu
    RS-->>C: Kết quả đọc đơn hàng nếu được phép
```

The example illustrates that the AS **downscoped** the request `orders:read orders:write` to `orders:read`. The RS must use the scopes actually confirmed by the AS, not what the Client originally wanted.

## 2. `scope` Syntax per RFC 7662 and RFC 6749

**RFC 7662, section 2.2** defines `scope` in the introspection response as an **optional field**, whose value is a **JSON string** containing a **space-separated list of scopes**, following the format in RFC 6749, section 3.3.

Correct example of *data type* and *representation*:

```json
{
  "active": true,
  "scope": "orders:read orders:write"
}
```

Note the characteristics:

- **A single string**, not a JSON array: `"scope": "orders:read orders:write"`.
- Each item is a **scope token**; items are separated by an **ASCII space `SP` (U+0020)**.
- **Case-sensitive**: `orders:read` and `Orders:Read` are two different values.
- **Order does not indicate priority**: `orders:read orders:write` and `orders:write orders:read` represent the same permission set unless there is a specific convention.
- **Scope names are defined by the AS and API**. Characters like `:`, `.`, or `/` may be used in scope names, but carry no automatic hierarchical semantics in OAuth.
- **The `scope` field is optional** in the introspection response; a response with `active: true` missing this field can still be protocol-valid.

RFC 6749 specifies the format close to:

```abnf
scope       = scope-token *( SP scope-token )
scope-token = 1*( %x21 / %x23-5B / %x5D-7E )
```

According to this expression, **each token must have at least one character** from the allowed ASCII set; space is only a separator, and double quotes and backslashes do not belong to the scope-token character set. Names containing internal spaces cannot be represented with this syntax without a separate mechanism/profile.

### Valid forms and forms to watch out for

| Received data | Assessment | Why? |
|---|---|---|
| `"scope": "orders:read"` | Valid. | One scope token. |
| `"scope": "orders:read orders:write"` | Valid. | Two tokens separated by a single ASCII space. |
| `"scope": "Orders:Read"` | Syntactically valid. | But **not equivalent** to `orders:read` semantically. |
| `"scope": ["orders:read", "orders:write"]` | **Incorrect type per RFC 7662.** | JSON array is not a standard scope string. |
| `"scope": "orders:read,orders:write"` | Syntactically one token containing a comma. | Must not split by comma into two scopes without a separate profile. |
| `"scope": " orders:read "` | Not standard scope form. | Leading/trailing spaces produce empty tokens under strict splitting. |
| `"scope": "orders:read  orders:write"` | Not standard scope form. | Two consecutive spaces produce an empty element. |
| `"scope": 123` or `"scope": null` | Incorrect string type. | Must not coerce into access permissions. |
| Missing `scope` field | **Can be protocol-valid.** | RS must apply endpoint policy; do not infer all permissions. |

**Interoperability note:** systems may encounter a custom AS returning a JSON array or an extra `permissions` field. In that case, an **explicitly controlled contract and adapter** are required. Do not silently accept every representation just to "make the API work", because inconsistent interpretation can create privilege escalation bugs.

## 3. Example Introspection Response with scope

The Resource Server sends the opaque token to the AS via a form POST over HTTPS. `token_type_hint` is optional and only serves as a lookup hint:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-resource-server-minh-hoa>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opa_DEMO_RANDOM_VALUE&token_type_hint=access_token
```

The AS verifies the RS's identity/permissions, looks up the token, and returns permitted metadata:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "scope": "orders:read orders:export",
  "client_id": "orders-web",
  "sub": "employee-123",
  "aud": ["orders-api"],
  "iss": "https://auth.example.test",
  "exp": 1893456000
}
```

**Meaning of each field group:**

| Field | Meaning for permission checking |
|---|---|
| `active` | Whether the AS recognizes the token as active; must be Boolean `true` before considering granting access. |
| **`scope`** | Permission scopes attached to the token, here `orders:read` and `orders:export`. |
| `aud` | Token is intended for the `orders-api` resource; **distinct from scope**. |
| `client_id` | Client issued the token; not automatically synonymous with the user. |
| `sub` | Subject if provided by the AS; must be checked against business policy, not assumed sufficient on its own. |
| `iss` | Issuer/AS if provided; can be used to enforce trust/tenant constraints. |
| `exp` | Expiration time in Unix epoch seconds; distinct from `expires_in` of the token endpoint. |

According to RFC 7662, **only `active` is a required field** in a valid introspection response. Other fields, including `scope` and `aud`, are optional by protocol but can be **required by contract between AS and RS** to protect the API.

If the AS returns:

```json
{
  "active": false
}
```

then the RS **rejects the token**, without needing to look for a scope list. An `active: false` response usually does not return extra metadata so as to avoid leaking information about an inactive token.

### HTTP 200 does not guarantee access permission

HTTP 200 from the introspection endpoint means **the inspection request was processed successfully**. The RS's decision must still rely on the JSON. `active: false` with HTTP 200 is a normal outcome, not "valid token"; `active: true` with insufficient scope is still rejected.

## 4. Scope in Token Response vs. Introspection Response

A Client may request two scopes but only be granted one scope after the AS applies policy. For example:

```text
Client requested: orders:read orders:write
AS granted:      orders:read
RS sees scope:   orders:read (trong introspection)
```

**RFC 6749, section 5.1** stipulates that `scope` in the token response is **required if the granted scope differs from the requested scope**, and optional if they match. Conversely, **RFC 7662** defines `scope` in the introspection response as **optional**, even when the token is `active: true`.

Consequences for the RS:

1. **Do not use the Client's requested scope as the source of authority.** The Client may ask for `orders:write` but the AS denies or downscopes it.
2. **Do not trust scopes re-declared by the Client in the API request.** A malicious Client could send `scope=admin` if the API accepts that input.
3. **Only use metadata confirmed by the AS** and compliant with the RS security contract.
4. **When introspection omits `scope`**, if the API requires scope checking, the RS must not assume missing permissions are granted.

The AS should return the exact scopes that the token is authorized to use, not reflect the scopes of the entire account or permissions that were requested but not approved.

### Scope is tied to the token, not just the subject

A user may have permission to write orders in the system, yet the OAuth Client was only issued an `orders:read` token. The RS must respect **the token's permission boundaries**, even if the subject has broader permissions in the user database.

Similarly, a Client using `client_credentials` may receive a token belonging to the service's own identity, without a user subject. The token's `scope` remains useful for controlling which API functions the service is allowed to call; do not infer a user `sub`.

## 5. Mapping Scope to Endpoints and Operations

In an orders API, the development team might design a policy like:

| Endpoint | Required Scope | Additional checks |
|---|---|---|
| `GET /orders` | `orders:read` | Restrict list by tenant, unit, or user. |
| `GET /orders/{id}` | `orders:read` | Check permission to view the **specific order**. |
| `POST /orders` | `orders:write` | Check permission to create orders within tenant and business limits. |
| `PATCH /orders/{id}` | `orders:write` | Check edit permission and order status. |
| `POST /orders/{id}/export` | `orders:export` | Check data export permission and information protection policy. |

These scope names are **illustrative system conventions**, not scopes predefined by OAuth 2.0. Names like `read`, `write`, and `admin` do not carry automatic hierarchical relationships simply because they look related.

### Single permission, multiple permissions, and alternative relationships

Suppose an endpoint requires both conditions:

```text
GET /tenant/orders
requires ALL: ["orders:read", "tenant:orders"]
```

The RS must verify **both** scopes. If policy specifies either of two scopes may be used:

```text
GET /reports
requires ANY: ["reports:read", "reports:admin"]
```

The RS may allow access when at least one scope is present, **but only if the ANY rule is defined by the API policy**.

Do not invent rules such as:

- Having `orders:write` automatically implies `orders:read`.
- Having `orders:admin` automatically implies every scope starting with `orders:`.
- Having scope `*` grants every permission.
- Having `orders:read-all` implies `orders:read` because of a shared prefix.

Such relationships **may only exist when explicitly defined and tested by the AS/RS**. RFC 6749 itself imposes no inheritance or wildcard relationships between scopes.

## 6. Parsing and Matching Scope at the Resource Server

**Do not use substring search** to check scope:

```text
Sai:
if introspection.scope.includes("orders:read"):
    allow()

Vấn đề:
"orders:read-all" cũng chứa chuỗi "orders:read",
nhưng hai scope khác nhau và không mặc nhiên tương đương.
```

Instead, the RS needs to:

1. Check `active` is Boolean `true` and the response came from the right AS over a trusted channel.
2. Check `scope` has type **string** if the endpoint requires scope checking.
3. Split the string into **tokens by ASCII space**, validate format per contract, and normalize into a set for matching.
4. Compare each scope **exactly and case-sensitively**.
5. Simultaneously check audience, expiration, sender constraints if any, and business permissions.

### TypeScript example: parsing per standard syntax

```typescript
// Theo cú pháp scope-token của RFC 6749 `3.3.
const SCOPE_TOKEN = /^[\x21\x23-\x5B\x5D-\x7E]+$/;

function parseScopes(value: unknown): Set<string> | null {
  if (typeof value !== "string") return null;

  // Giới hạn độ lớn do ứng dụng đặt để tránh đầu vào bất thường.
  if (value.length === 0 || value.length > 4096) return null;

  const parts = value.split(" "); // SP (U+0020), không dùng dấu phẩy.
  if (parts.some((part) => !SCOPE_TOKEN.test(part))) return null;

  return new Set(parts); // Phần tử trùng không mang thêm quyền.
}

function hasAllScopes(
  granted: Set<string>,
  required: readonly string[]
): boolean {
  return required.every((scope) => granted.has(scope));
}

// Ví dụ:
const granted = parseScopes("orders:read orders:export");
const canRead = granted !== null && granted.has("orders:read");   // true
const canWrite = granted !== null && granted.has("orders:write"); // false
```

This is a **scope field processing function**, not the entire security middleware. In practice, call it only after verifying the introspection source and `active`; if a policy requires `scope` and `parseScopes` returns `null`, access must not be allowed. The 4096-character limit is an **example operational limit**, not a maximum size mandated by the RFC.

### Example full request check

```text
function authorize_order_read(request, order_id):
    token = extract_single_bearer_token(request)
    if token missing or malformed:
        return 401

    introspection = trusted_introspection_or_valid_cache(token)
    if introspection unavailable:
        return 503                 # Không giả định token hợp lệ
    if introspection.active is not boolean_true:
        return 401
    if not expected_audience(introspection.aud, "orders-api"):
        return 401
    if expired_or_not_yet_valid(introspection):
        return 401
    if sender_constraint_required_and_invalid(request, introspection):
        return 401

    scopes = parse_scopes(introspection.scope)
    if scopes invalid or not has_all(scopes, ["orders:read"]):
        return 403                 # Không đủ bằng chứng quyền scope
    if not employee_may_read_order(introspection.sub, order_id):
        return 403                 # Phân quyền nghiệp vụ

    return 200
```

The RS also needs to handle issuer/tenant, token type, and other constraints per contract. For a `scope` field that is missing/wrongly typed when the AS contract requires providing it, that can also be an **integration error** needing an alert; the invariant is **never allow access when required permissions have not been proven**.

## 7. Scope Differs from Audience, Role, and Data Permissions

This is the area most prone to authorization bugs:

| Concept | Question answered | Example |
|---|---|---|
| **`scope`** | What operational permission scopes does the token have? | `orders:read`. |
| **`aud` (audience)** | For which API/resource was the token issued? | `orders-api`. |
| **Role** | Which role group does the subject belong to in the system? | `warehouse-operator`, `finance-manager`. |
| **Object-level permission (ABAC/RBAC)** | Is the subject allowed to operate on this record? | Read only orders belonging to `tenant=A`. |
| **`active`** | Does the AS still recognize the token as active? | `true` or `false`. |

If a token has `scope=orders:read` but `aud=payments-api`, `orders-api` **must not accept the token**. Audience restricts **where** the token can be used, while scope restricts **what kind of actions** are permitted.

Even when `scope=orders:read` and `aud=orders-api` are right, user `employee-123` might only be allowed to read orders belonging to their team. The RS must look up or verify permissions at the data layer. **Scope is not a license to bypass tenant, ownership, or business condition checks.**

### Scope is not user identity information

Do not use `scope` to identify the logged-in user. In OpenID Connect, scopes such as `openid`, `profile`, or `email` relate to OIDC identity/user info claims; however, **ID tokens** and identity verification rules are a separate mechanism from access tokens used to call APIs. The RS should not treat the presence of `openid` as a guarantee that the token has permission to read API data.

## 8. What to do if `scope` is absent or does not match?

An introspection response might be:

```json
{
  "active": true,
  "aud": ["orders-api"],
  "exp": 1893456000
}
```

This is **not automatically an invalid RFC 7662 response**, because `scope` is optional. However, if `GET /orders` requires `orders:read`, the RS **lacks the necessary evidence to grant access**.

Design approaches:

- **API requiring scopes:** deny if `scope` is absent, wrong type, or does not contain the required permission; raise a contract alert if the AS is expected to return scope.
- **API using another authorization policy instead of scope:** allow only when the alternative data source is **authoritative, protected, and clearly documented**. Do not interpret missing scope as "all permissions".
- **AS restricting metadata by RS identity:** ensure the RS is authorized to introspect and receives **enough information to enforce policy**. If the AS omits scope due to introspection authorization settings, fix the configuration/contract rather than disabling checks.

### Distinguishing outcome types

| Result from AS | Conclusion | RS Behavior |
|---|---|---|
| `active: false` | Token is inactive according to AS. | Reject token, usually HTTP 401. |
| `active: true`, `scope="orders:read"`, right audience/permissions | Required scope present. | Continue remaining checks, may allow. |
| `active: true`, `scope="orders:write"` | Missing `orders:read`. | Reject for insufficient scope, usually HTTP 403. |
| `active: true`, no `scope` | Valid per RFC schema but **missing scope proof** for endpoint. | Do not grant access if endpoint requires scope; handle per API contract. |
| `active: true`, `scope` is a JSON array | Invalid standard field format. | Do not treat as valid scope; report integration error if needed. |
| Timeout/HTTP 5xx/JSON missing `active` | **Unable to verify token** or protocol error. | Fail closed; do not treat merely as "missing scope", may return 503. |

### 401 and 403: do not equate them

If the token is inactive, the RS usually returns `401 Unauthorized` per RFC 6750, for example:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

If the token is confirmed active but lacks sufficient scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:read"
```

RFC 6750 allows using the `insufficient_scope` error and the `scope` parameter in `WWW-Authenticate` to indicate the required scope. However, the RS should consider **not disclosing unnecessary sensitive permission information** in error messages. For introspection infrastructure errors, HTTP 503 is usually more meaningful than 401/403 because the Client's token has not been verified.

## 9. Scope Freshness, Revocation, and Introspection Caching

Scope may be decided by the AS at token issuance time. When a user's policies, roles, or permissions change, **do not assume the scope of an existing stored token will change immediately**. Depending on architecture, the AS may:

1. Keep the original scope until the token expires.
2. Revoke the token/related grant when permissions are reduced.
3. Re-evaluate policy on introspection and return `active: false` or appropriate metadata, if designed to do so.

The RS must understand the AS's permission state contract instead of assuming a single strategy.

### Cache can hold stale scope

For example, at 10:00 the RS receives:

```json
{
  "active": true,
  "scope": "orders:read orders:export",
  "aud": ["orders-api"],
  "exp": 1893456000
}
```

The RS caches the result for 20 seconds per policy allowed by the AS. At 10:00:05, the AS revokes the token due to a permission change. While the cache remains valid, the RS may still use the old scope and `active: true` until re-checking, unless a cache invalidation mechanism exists.

Necessary principles:

- **Obey AS cache directives**, especially `Cache-Control: no-store`; do not cache when prohibited.
- For positive caching, TTL **must not exceed token expiration**; use a short duration matching revocation requirements.
- Cache by **token and trust context** (AS/issuer, tenant, RS/policy), avoiding caching token metadata and reusing it across the wrong audience.
- Do not write **raw bearer tokens** into cache key names that may appear in logs; an appropriate HMAC/digest can be used.
- When the AS/RS has revocation or permission update events, consider reliable invalidation.
- **Do not use cached scope to skip object-level authorization**; permissions on an order can change independently of scope.

An illustrative TTL cap when the AS allows caching:

```text
cache_ttl = min(
    local_policy_ttl,
    AS_permitted_cache_ttl,
    max(0, token_exp - now)
)

if AS_response_has_no_store:
    do_not_cache()
```

If `exp` is missing, cache lifetime must be based on **a trust contract and explicit TTL limits**, never cached indefinitely. If the AS omits a required `scope`, caching must not turn missing data into valid permission.

## 10. Scope Testing Examples for `orders-api`

Suppose `GET /orders/42` requires `orders:read` and the token has audience `orders-api`. A test suite can use these cases:

| Response/situation | Expectation |
|---|---|
| `active=true`, `scope="orders:read"`, right audience and user owns order 42. | Allow access. |
| `active=true`, `scope="orders:read orders:export"`. | Sufficient read scope; still must check owner/tenant. |
| `active=true`, `scope="orders:read-all"`. | Do **not** automatically treat as having `orders:read`. |
| `active=true`, `scope="Orders:Read"`. | Do **not** match `orders:read` due to case sensitivity. |
| `active=true`, `scope="orders:write"`. | Insufficient read scope; typically 403. |
| `active=true`, `scope=["orders:read"]`. | Wrong type per RFC 7662; do not grant access based on this data. |
| `active=true`, missing `scope`. | Do not grant access to endpoint requiring `orders:read`. |
| `active=true`, `scope="orders:read"`, `aud=["payments-api"]`. | Reject due to wrong audience. |
| `active=false` even though `scope="orders:read"`. | Reject because token is inactive; scope cannot save the token. |
| `active=true`, right scope/audience, user does not belong to order's tenant. | Reject per business authorization. |
| Introspection timeout, cache TTL expired. | Fail closed; do not grant access using old scope. |

### Practice scenarios

**Scenario A — API checks using substring.** A developer writes `scope.includes("orders:read")`. A token with only `orders:read-all` passes the check. **Cause:** substring matching instead of splitting tokens and matching exactly. **Fix:** parse into a valid scope set and match whole tokens.

**Scenario B — Client requests broader permissions than granted.** The client requests `orders:read orders:write`; the AS grants only `orders:read`. The client sends an order creation request with the received token. **Correct outcome:** The RS rejects `POST /orders` because `orders:write` is missing.

**Scenario C — Right scope but wrong target API.** Token has `scope=orders:read` but audience `reports-api`. Can the RS `orders-api` accept the token? **No.** Scope does not replace audience checking.

**Scenario D — Scope missing in introspection.** AS returns `active: true` without `scope` because the RS is not configured to receive metadata. **Fix:** The RS must not skip scope checking; coordinate with the AS to grant appropriate introspection/metadata access or design another authoritative constraint.

**Scenario E — Permissions reduced while cache is still alive.** Token previously had `orders:export`, then the AS revoked the token. The RS caches `active: true` for 30 seconds. **Lesson:** revocation latency is an architectural requirement that must be quantified, not just string-matching logic.

## 11. Implementation Checklist and Takeaways

Before deploying scope verification logic to production, review:

1. **The AS–RS contract** defines which scopes are granted, exact names, target API, introspection format, and metadata trust level.
2. **Each endpoint** clearly defines scope requirements under `ALL` or `ANY` relationships; do not rely on inferred inheritance rules.
3. **The RS parses `scope` as a standard string**, splitting on ASCII spaces and matching whole tokens case-sensitively.
4. **Missing/wrongly typed scope grants no default permission**; include diagnostics for configuration errors if the AS omits required metadata.
5. **`active`, audience, expiration, and business permissions** are checked separately; a matching scope does not replace these conditions.
6. **Introspection caching** is used only when allowed, with bounded TTL, revocation policy, and protection against logging tokens.
7. **HTTP 401/403/503** are distinguished for invalid token, insufficient permission, and verification outage.

**Core takeaways:**

- `scope` in an **RFC 7662 introspection response** is an **optional JSON string field**, containing scope names separated by **ASCII spaces**.
- Scopes are **case-sensitive** and **have no automatic hierarchy or wildcards**; validate by exact whole-token matching.
- Scope ties to **the permissions granted to the token**, not everything the Client requested or all permissions of the user.
- `active: true` and matching scope are **not enough**: the RS still checks audience, expiration, sender, and per-resource authorization.
- When lacking proof of required scope, **do not grant access by guesswork**. Caching and AS errors must never turn a missing field into a granted permission.

### Standards Documents

- [RFC 7662 `2.2 — OAuth 2.0 Token Introspection Response](https://www.rfc-editor.org/rfc/rfc7662#section-2.2)
- [RFC 6749 `3.3 — Access Token Scope](https://www.rfc-editor.org/rfc/rfc6749#section-3.3)
- [RFC 6749 `5.1 — Successful Token Response](https://www.rfc-editor.org/rfc/rfc6749#section-5.1)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
