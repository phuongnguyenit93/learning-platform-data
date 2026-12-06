# The username Field

In the **Introspection response** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, this lesson explains the exact role of the **`username`** field in an **OAuth 2.0 Token Introspection** response per **RFC 7662**. When a Resource Server (RS) receives an **opaque access token**, it cannot read permissions or identity from the token string and must query the **Authorization Server (AS)** for status and permitted metadata. `username` may appear in that metadata, but it **is not a required field and is not sufficient evidence for authorization**.

The lesson focuses on the meaning of `username`, its differences from `sub` and `client_id`, cases where this field is absent, personal data protection requirements, impacts of login-name changes and caching, and how to build a Resource Server that handles tokens safely across scope, audience, expiration, and revocation.

After studying, you can explain when to use `username`, when another stable identifier must be used, handle introspection responses with or without `username`, and avoid identity conflation bugs when an API protects resources.

## 1. What is the `username` field?

**RFC 7662, section 2.2**, defines `username` as an **optional** field in an introspection response: a **human-readable** identifier for the **Resource Owner who authorized this token**.

Example where the AS receives an introspection request from the Orders API and returns:

```json
{
  "active": true,
  "client_id": "orders-web",
  "username": "linh.nguyen",
  "sub": "user-8742",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "iss": "https://auth.example.test",
  "exp": 1893456900
}
```

In this example:

- `username: "linh.nguyen"` is a **human-readable** label identifying the Resource Owner; naming rules are determined by the AS and identity system.
- `sub: "user-8742"` is the subject identifier per the AS contract, usually better suited for machine-processed identity linking.
- `client_id: "orders-web"` is the OAuth application issued the token, **not** a username.
- `active: true` indicates the AS considers the token active in the introspection context.
- `scope` and `aud` help the RS decide whether the token matches the operation and API.
- `exp` is a Unix timestamp in **seconds**; the value above is illustrative only.

**There is no OAuth rule forcing `username` to be an email, login account name, full name, or identical to `sub`.** The AS may return a nickname, an internal login name, or a readable label per policy; the Resource Server must rely on the integration contract to interpret the specific value.

> **Core principle:** `username` is useful for **display or providing human-friendly context** when permitted; it does not replace verifying `active`, audience, scope, and permissions on individual resources.

## 2. Position of `username` in the Opaque Token Flow

An opaque access token is usually a random string whose structure neither the client nor the RS may infer. When calling an API, the client presents the token, and the RS uses introspection to obtain trusted evidence.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Orders API (Resource Server)
    participant AS as Authorization Server
    participant TS as Token / Grant Store
    participant DB as Orders Database

    C->>RS: GET /v1/orders/123 + Bearer opaque-token
    RS->>AS: POST /introspect, token + xác thực riêng của RS
    AS->>TS: Tra token, grant, expiry, revoked, phạm vi
    TS-->>AS: Trạng thái và metadata
    AS-->>RS: active, sub, username, client_id, scope, aud, exp
    alt active=false hoặc xác minh thất bại
        RS-->>C: Từ chối hoặc lỗi tạm thời phù hợp
    else Token active và đủ điều kiện cho API
        RS->>RS: Kiểm tra audience, scope và principal tin cậy
        RS->>DB: Kiểm tra quyền đối với order 123
        DB-->>RS: Quyết định và dữ liệu được phép
        RS-->>C: Kết quả API theo chính sách
    end
```

**`username` is only a metadata field in the response; it is not an opaque token and not a credential to send to the AS.** An RS can receive a valid token even when the AS omits `username`.

### 2.1. Introspection request

Per RFC 7662, the RS sends the token to the configured introspection endpoint over TLS, typically using `POST` with `application/x-www-form-urlencoded`:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-rieng-cua-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opaque-example-token&token_type_hint=access_token
```

- The `token` parameter contains the access token the client gave the RS.
- `token_type_hint=access_token` is an **optional** hint, not proof of token validity.
- The `Authorization` header in **this** request contains the RS's authentication credentials to the AS, distinct from the bearer token the client sent to the Orders API.
- The AS should only return metadata the caller is permitted to receive. Do not let a client request choose an arbitrary introspection URL, as that could leak the bearer token.

### 2.2. Response with `username`

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "username": "linh.nguyen",
  "sub": "user-8742",
  "client_id": "orders-web",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456900
}
```

This is an **illustrative response**, not a fixed template every AS must return. In RFC 7662, **`active` is the required field**; `username`, `sub`, `client_id`, `scope`, `aud`, `exp`, and other metadata appear conditionally based on the token profile and AS policy.

### 2.3. Response without `username`

```json
{
  "active": true,
  "sub": "user-8742",
  "client_id": "orders-web",
  "scope": "orders:read",
  "aud": ["orders-api"]
}
```

The response above **can still be completely valid**. Missing `username` **does not mean** the token is inactive, the user is not logged in, or the AS could not verify the subject. If the API does not need to display a name, the RS can continue processing once other verification and authorization conditions are met.

## 3. Comparing `username`, `sub`, and `client_id`

The three fields have different meanings; confusing them can lead to misidentification or granting permissions to the wrong person.

| Field | Meaning in introspection | Commonly used for | Should not assume |
| --- | --- | --- | --- |
| `username` | Human-readable identifier for the Resource Owner who authorized the token | Display, UI information, or controlled auditing | Immutable, globally unique, or a verified email |
| `sub` | Subject of the token; usually the machine-processed identifier of the Resource Owner | Mapping principal/subject per AS contract | Present in every token, identical to username, or unique across all issuers |
| `client_id` | Identifier of the OAuth client requesting/receiving the token | Identifying the application, checking client policy | Representing an end user |
| `iss` if present | Identifier of the token issuer | Scoping the identity namespace when contract provides it | Automatically present in every RFC 7662 response |
| `scope` | Permission scopes of the token | Matching endpoint operations | Permission on all data records |
| `aud` | Target resource/API of the token | Preventing token use at other APIs | Can be ignored simply because `active=true` |

### 3.1. Why is `username` usually not a stable identifier key?

Suppose two accounts in two different tenants both have username `admin`. If the application uses the `admin` string alone as a permission key, two different people may be merged into one identity.

Similarly, user `linh.nguyen` can change their username to `linh.tran` while remaining **the same subject**. A username can also be reused after an old account is deleted, if the identity management system permits it.

Therefore, when determining order ownership, one should use a subject identifier agreed upon by the AS and RS as appropriate, usually tied to **issuer + `sub`** or an immutable internal identifier mapped safely. Within what scope `sub` is stable or unique must be grounded in the identity contract; OAuth introspection **does not automatically make every `sub` an absolute global ID**.

Example:

```text
issuer = https://auth.example.test
sub    = user-8742
username ban đầu = linh.nguyen
username sau đổi = linh.tran

principal tin cậy: (issuer, sub)
hiển thị:          username hiện tại nếu được phép
```

**Do not use `username` as the foreign key for sensitive data when it can change, collide, or be reused.**

### 3.2. `sub` is not always present

RFC 7662 also defines `sub` as an **optional** field. If an endpoint must know the user's identity, the RS must define a contract with the AS to return a trusted principal. When insufficient data is received to verify resource permissions, the RS **must reject operations requiring that identity**; do not populate `sub` with `username` and treat it as solved.

### 3.3. `client_id` is the application, not the user

`client_id: "orders-web"` only identifies the OAuth client. Many users can use the same client. Hence, grouping data by `client_id` alone does not distinguish who owns an order.

With the Client Credentials Grant, the token usually represents **a workload's permissions** rather than a logged-in user. The RS must use appropriate service principal/client policies, not take `client_id` or `username` to fabricate a user identity.

## 4. Is `username` required when the token is active?

**No.** The `username` field is **OPTIONAL** per RFC 7662, even when `active=true`.

The AS may omit `username` because:

1. The token is not tied to an interactive human Resource Owner.
2. The AS only provides `sub` or a machine-processed identifier per profile.
3. The Resource Server is not allowed to see a human-readable identifier due to privacy policy.
4. The AS is designed not to store usernames in token metadata.
5. The integration contract has no need for username and wants to minimize returned data.

The RS **should not treat a missing `username` as a default protocol error**. If an endpoint needs to display a name, the UI can use a fallback label or look up the user profile via an authorized service, complying with privacy requirements. If business policy truly requires a specific attribute, agree with the AS on the necessary metadata and how to handle absence, rather than assuming the RFC requires it.

### Case table

| Introspection result | `username` | How RS handles |
| --- | --- | --- |
| `active: true`, valid `aud` and `scope`, has trusted principal | Present | Can use as display label after permission check |
| `active: true`, other verification info sufficient | Absent | Continue permission check; do not assume token is invalid |
| `active: true`, missing identity needed by endpoint to check owner | Present or absent | Do not bypass resource permission check |
| `active: false` | Usually no metadata | Reject token, do not use old username |
| Introspection timeout or HTTP `5xx` | No fresh verification result | Use unexpired cache per policy or temporary failure |
| `username` has invalid type, e.g., object | Invalid against defined contract | Do not trust that value; handle metadata error, avoid granting permissions based on it |

## 5. `active: false` Response Is Not for Searching Usernames

Per RFC 7662, for an inactive token or one not permitted to be verified in the caller's context, the AS returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": false
}
```

**HTTP 200 here means the introspection endpoint processed the request successfully, not that the token is valid.** The AS should not reveal extra metadata about inactive tokens to limit using introspection as a tool to probe which tokens or accounts exist.

Therefore, the RS **must not**:

- Continue using `username` from an old cache when the AS has confirmed `active: false`.
- Send batches of random tokens to introspection to find usernames or check accounts.
- Fabricate a `username` when the token does not exist and treat it as a verified identity.
- Return detailed information about an account to the client just because the bearer token is invalid.

The RS should return `401 Unauthorized` or an equivalent rejection for an API request requiring a token. Details about why a token is inactive should not be overly disclosed to the caller.

## 6. The `username` Field and the Client Credentials Grant

A machine-to-machine example:

- **Metrics Worker** uses `client_credentials` to request an opaque access token.
- The AS issues a token for client `metrics-worker-prod`, scope `metrics:write`, audience `metrics-api`.
- The token is not associated with a user who just interacted with the authorization endpoint.

The introspection response might be:

```json
{
  "active": true,
  "client_id": "metrics-worker-prod",
  "scope": "metrics:write",
  "aud": ["metrics-api"],
  "exp": 1893456900
}
```

The absence of `username` is normal. Some AS implementations may model a service principal and return `sub` per a specific profile. The RS must handle the principal based on **the authorization type and identity contract**, without inferring that missing username means an anonymous request that should be automatically allowed.

| Context | Appropriate identification | Mistake to avoid |
| --- | --- | --- |
| Authorization Code Grant on behalf of user | Subject from AS (usually `sub`) and trusted issuer/tenant | Using username alone as the unique identifier |
| Client Credentials Grant | Client/service principal identity per contract | Creating a fake user from `client_id` |
| Token lacks sufficient metadata for permission decision | Do not allow action requiring that permission | Treating every `active:true` as authorized |
| No display name needed | No need to read `username` | Requiring AS to disclose unnecessary data |

**Grant type and token format are two orthogonal axes.** Tokens from Authorization Code or Client Credentials can both be opaque; while `username` is optional introspection metadata, not a mandatory trait of a particular grant.

## 7. `username` Does Not Replace Scope, Audience, or Object-Level Authorization

Suppose the AS returns:

```json
{
  "active": true,
  "username": "linh.nguyen",
  "sub": "user-8742",
  "client_id": "orders-web",
  "scope": "orders:read",
  "aud": ["orders-api"]
}
```

The RS receiving `GET /v1/orders/123` needs to check:

1. Token confirmed `active=true` by trusted AS or RS holds an unexpired cached introspection result.
2. `aud` matches Orders API.
3. `scope` contains exact `orders:read`.
4. Trusted principal, e.g., subject `user-8742` in the AS namespace, has permission to read **order 123**.
5. Other business conditions such as tenant, order status, and role permissions are met.

**`username="linh.nguyen"` does not prove this person owns order 123.** It can support displaying "Orders of linh.nguyen" after all permission checks pass and policy permits using the name.

### BOLA/IDOR can still happen when username is right

Example:

```text
Đã xác minh:
  active=true
  sub=user-8742
  username=linh.nguyen
  scope=orders:read
  aud=orders-api

Yêu cầu:
  GET /orders/456

Dữ liệu phía server:
  order 456 thuộc subject=user-9999

Kết quả:
  DENY (403 hoặc 404 theo chính sách)
```

If the RS only checks that username was authenticated by the AS and then allows reading records of any ID, the application still suffers from **Broken Object Level Authorization (BOLA)**.

### Client-sent username has no verification value

A caller might send:

```http
GET /v1/orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opaque-token-value
X-Username: admin
```

`X-Username: admin` is self-declared client data. The RS **must not** treat it as OAuth metadata confirmed by the AS. Headers from a gateway also need protection via trust boundaries, source authentication, and anti-spoofing mechanisms; do not trust arbitrary headers with identity-like names.

## 8. Implementation at the Resource Server: Treating `username` as a Display Field

A good design separates two phases: **verification and authorization** use trusted identification data; **presentation** can use `username` when actually needed.

```mermaid
flowchart TD
    A["RS nhận Bearer token"] --> B["Introspect token với AS tin cậy"]
    B --> C{"Introspection hợp lệ?"}
    C -->|Không| X["Không cấp quyền; lỗi tạm thời"]
    C -->|Có| D{"active=true?"}
    D -->|Không| U["401 Unauthorized"]
    D -->|Có| E{"Audience và scope phù hợp?"}
    E -->|Không| V["Từ chối theo hợp đồng API"]
    E -->|Có| F{"Có principal và quyền trên tài nguyên?"}
    F -->|Không| V
    F -->|Có| G["Thực thi API/đọc dữ liệu được phép"]
    G --> H["Nếu cần, hiển thị username đã được phép dùng"]
```

### TypeScript example with verified metadata

The code snippet below only illustrates **metadata evaluation logic after introspection has succeeded**. The function does not perform HTTP itself, authenticate the AS, or fetch object data. In a production implementation, audience/issuer policies and data type handling must be configured for the actual AS.

```typescript
type Introspection = {
  active: boolean;
  username?: string;
  sub?: string;
  client_id?: string;
  scope?: string;
  aud?: string | string[];
  iss?: string;
  exp?: number;
};

type Principal = {
  issuer: string;
  subject: string;
};

type Decision =
  | { allowed: true; principal: Principal; displayUsername?: string }
  | { allowed: false; reason: "invalid_token" | "insufficient_scope" };

function authorizeOrdersRead(
  response: Introspection,
  trustedAsIssuer: string,
  nowSeconds: number
): Decision {
  if (response.active !== true) {
    return { allowed: false, reason: "invalid_token" };
  }

  // 'iss' có thể không được AS trả. Nếu có thì phải phù hợp
  // với AS được cấu hình đã cung cấp introspection response.
  if (response.iss !== undefined && response.iss !== trustedAsIssuer) {
    return { allowed: false, reason: "invalid_token" };
  }

  const audiences =
    typeof response.aud === "string"
      ? [response.aud]
      : Array.isArray(response.aud) ? response.aud : [];

  if (!audiences.includes("orders-api")) {
    return { allowed: false, reason: "invalid_token" };
  }

  if (response.exp !== undefined) {
    if (!Number.isFinite(response.exp) || nowSeconds >= response.exp) {
      return { allowed: false, reason: "invalid_token" };
    }
  }

  const scopes = new Set(
    (response.scope ?? "").trim().split(/\s+/).filter(Boolean)
  );
  if (!scopes.has("orders:read")) {
    return { allowed: false, reason: "insufficient_scope" };
  }

  // Endpoint này cần subject là người dùng đã xác minh.
  // Không dùng username hoặc client_id thay thế khi thiếu sub.
  if (typeof response.sub !== "string" || response.sub.length === 0) {
    return { allowed: false, reason: "invalid_token" };
  }

  const displayUsername =
    typeof response.username === "string"
      ? response.username
      : undefined;

  return {
    allowed: true,
    principal: { issuer: trustedAsIssuer, subject: response.sub },
    displayUsername
  };
}
```

The function above still requires an **authorization step for the specific order**: only after using the `issuer + sub` pair to look up ownership/tenant permissions in the database may the handler return data. `displayUsername` is merely a value for the UI to use if policy allows, and must be escaped when rendered in HTML or dangerous contexts.

**Important limitation:** TypeScript types do not validate JSON from the network at runtime. The actual introspection client layer must parse the schema and validate types (`active` boolean, `aud` in proper shape, `exp` finite when present, etc.), apply timeouts, and handle invalid responses. If the AS contract requires `exp` or a specific issuer, reject when missing; this example permits omitting optional fields to emphasize the semantics of `username`.

### Rules for handling username in the UI

A display function can use:

```text
if username là chuỗi hợp lệ và policy cho phép hiển thị:
    label = username
else:
    label = "Tài khoản"
```

But **never** apply:

```text
if username vắng mặt:
    principal = "anonymous"
    allowAllResources()
```

A missing display name does not create new access permissions, and the presence of a display name is not grounds to grant access.

## 9. Username Changes During Token Lifetime

A Resource Owner can change their username while an opaque access token is still valid.

Example:

| Time | Event |
| --- | --- |
| 09:00 | AS issues token for `sub=user-8742`, username `linh.nguyen` |
| 09:02 | RS introspects, receives `username=linh.nguyen` and caches metadata for 30 seconds |
| 09:10 | User changes username to `linh.tran` |
| 09:11 | RS introspects again after cache expires |

**Whether the RS sees the new username depends on how the AS generates introspection responses**, not a general guarantee of RFC 7662:

- **Snapshot at token issuance:** The AS stores the username in token metadata and keeps returning the old value until the token expires or is replaced.
- **Dynamic lookup from identity system:** The AS returns the current name on introspection, potentially reflecting the rename without issuing a new token.
- **AS/RS metadata caching:** The name may remain stale for the TTL or sync duration, even if the AS looks it up dynamically.

Therefore, **`username` should not be used for operations requiring immutable identity binding**. Changing a username is usually just a display information update and **does not automatically revoke tokens**; token revocation conditions are governed by the AS and security policy.

### When a username is reused

If the old account `linh.nguyen` is deleted and that name is assigned to someone else, querying resources by the username string can mistakenly merge the history of two accounts. Storing resource ownership by **a subject ID appropriate to the namespace and identity policy** avoids this flaw.

## 10. Introspection Caching and Effects on `username`

The Resource Server can cache introspection results to reduce requests sent to the AS. When the cache contains `username`, both **display information freshness** and **access token validity** must be managed simultaneously.

### 10.1. Cache TTL

For an `active: true` result with `exp`:

```text
remaining = exp - trusted_now - safety_margin
ttl = max(0, min(configured_introspection_ttl, remaining))
```

For example, the token has 12 seconds left, while the configured TTL is 30 seconds: the RS may only use cached metadata **within the remaining validity period per policy**, never keeping a token active past expiration.

When the introspection response has no `exp`, the RS must enforce a strict TTL per AS contract; never infer the token lives forever. Caching must bind the token to the AS/issuer and the appropriate Resource Server or introspection context, especially if the AS only returns metadata to authorized callers.

### 10.2. Stale username window differs from revocation window

Suppose the RS caches `active:true`, `username=linh.nguyen` for 20 seconds. During that time:

- If the user **changes their username**, the display label may be stale until the cache expires; this is a UI freshness and personal data issue.
- If the AS **revokes the access token**, the RS may still accept the token for the remaining cache TTL unless an invalidation mechanism exists; this is a **security** issue.
- If record ownership changes, the RS still needs to check current data policy; never use a cached username as a reason to skip permission checks.

These impacts must be evaluated separately. Do not increase introspection TTL just to reduce how often `username` is queried if doing so prolongs acceptance of revoked tokens.

### 10.3. Cache keys without raw tokens or sensitive usernames

An illustrative cache key derivation:

```text
key = issuer_id
    + ":" + resource_server_id
    + ":" + policy_version
    + ":" + hex(HMAC_SHA256(cache_secret, raw_access_token))
```

Do not use raw bearer tokens as cache keys easily exposed through Redis inspection or logs. Also do not use `username` alone as a token verification key; multiple tokens can share one username, and usernames can collide, change, or be reused.

The cache should restrict stored fields to what is necessary. If the RS does not need `username`, it is better not to store it.

## 11. Privacy: `username` Can Be Personal Data

A username can be linked to a real identity, email address, or internal account. RFC 7662 allows the AS to return optional metadata, but **does not require disclosing all information to every Resource Server**.

### The AS should control providing username

The AS needs to decide based on:

1. **Identity of the RS/introspection caller:** the endpoint is protected by TLS and the RS must be authenticated and authorized.
2. **Resource and audience:** a token intended for Orders API should not automatically reveal metadata to another API.
3. **Data minimization:** does the RS truly need a human-readable name or only `sub` to check permissions?
4. **Data processing purpose:** is the name used strictly for a defined and permitted purpose?
5. **Retention/audit limits:** retention duration, access permissions for logs, traces, and caches.

The AS can return only:

```json
{
  "active": true,
  "sub": "user-8742",
  "scope": "orders:read",
  "aud": ["orders-api"]
}
```

and omit `username` if unnecessary. Omitting it helps reduce the exposure surface of personal data.

### The RS should not use username as default log data

Audit examples **should prefer** approved fields:

```json
{
  "event": "orders.read.denied",
  "request_id": "req-271",
  "issuer_id": "auth-primary",
  "principal_ref": "user-8742",
  "route": "GET /v1/orders/{id}",
  "reason": "object_policy_denied"
}
```

Logged IDs must comply with the organization's data protection policy; `principal_ref` in the example can also be sensitive data in some contexts.

**Avoid** writing `access_token`, RS client secrets, entire introspection JSON, or username/email into logs, metric labels, and URLs without an explicit purpose and authorization. When incident analysis is needed, use request IDs and controlled audit identifiers.

### Displaying username must be safe

Even when `username` comes from a trusted AS, it is still data that **should not be treated as HTML or executable code**. If the username contains special characters, the UI must encode/escape it according to the display context. Do not insert `username` directly into HTML, SQL, shell commands, or file paths.

The RS trusting the AS **about verified identity** does not mean trusting that every returned string is safe when concatenated directly into a language with its own syntax.

## 12. Username and OpenID Connect: Avoid Confusing Claims

In systems with OpenID Connect (OIDC), applications may encounter claims such as:

- `preferred_username`: the name by which the user wishes to be referred to, not guaranteed to be unique.
- `name`: full display name.
- `email`: email address.
- `sub`: subject identifier per the OIDC contract.

Those claims belong to the relevant OIDC profiles/endpoints. **RFC 7662's `username` is not automatically synonymous with `preferred_username`, `name`, or `email`.** An AS may map them, but an application must not assume such a mapping exists.

| Field | Where it appears | Risk if misused |
| --- | --- | --- |
| `username` | Introspection response per RFC 7662, optional | Used as a stable ID or authentication secret |
| `preferred_username` | OIDC claims when supported and issued by AS | Assuming it is always unique/immutable |
| `email` | OIDC/user profile when permitted | Assuming email is verified or never changes |
| `sub` | Various identity/token contracts | Ignoring namespace/issuer and identification rules |

If the application needs to display a rich profile, consider using the **UserInfo endpoint** or a protected profile service per current OIDC/authorization standards, instead of expanding introspection into a general-purpose user lookup service.

## 13. HTTP Errors: Missing Username Differs from Inactive Token and Network Errors

The RS must distinguish the cases:

| Situation | Meaning | Safe behavior |
| --- | --- | --- |
| Introspection `200`, `active=true`, with username | AS confirms token active; optional label present | Check audience, scope, principal, and data permissions |
| Introspection `200`, `active=true`, no username | Token can still be valid | Do not return `401` just because name is missing |
| Introspection `200`, `active=false` | AS confirms token is inactive | Reject, typically `401` at RS |
| Introspection HTTP `401` due to invalid RS credentials | RS is not authenticated to introspect | Operational/configuration error, do not allow API |
| Introspection `5xx` or timeout | No fresh verification result | Use unexpired cache per policy, otherwise temporary error |
| `active` absent or wrong type | Invalid response | Do not grant access based on that response |
| Username is an object or array instead of string | Metadata contract violation | Do not use username; if attribute is required by policy, reject processing depending on it |
| Has username but no `sub` for user-only endpoint | Lacks machine-processed identifier per contract | Reject operations requiring a principal |

**RFC 7662 requires `active` in the introspection response.** Do not treat "AS returned HTTP 200" or "username exists" as sufficient proof that the token is active.

Example API error when token is inactive:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

For insufficient scope after a token is verified, the RS usually returns `403 Forbidden`; for AS timeout with no valid cache, it can return `503 Service Unavailable`. Specific rules must be consistent with the API contract and RFC 6750.

## 14. End-to-End Scenario: Username Changed After Token Issuance

**Context:** User `user-8742` uses application `orders-web` to read orders. The AS issues an opaque access token with scope `orders:read`, audience `orders-api`, TTL 15 minutes.

### Timeline

1. AS issues the token; at that moment the username is `linh.nguyen`.
2. Client calls `GET /v1/orders/123` with the bearer token.
3. RS introspects the token and receives `active:true`, `sub=user-8742`, `username=linh.nguyen`, matching scope/audience.
4. RS uses principal `(issuer, user-8742)` to check permission on order 123. If permitted, the API returns data; the UI can display `linh.nguyen`.
5. The user changes their username to `linh.tran`. If the AS returns username dynamically, the RS may receive the new name on the next introspection after cache TTL expires; if the AS stores a snapshot, the old token may continue reflecting the old name.
6. The user tries to read order 456 belonging to another subject. The RS **rejects**, even though the token is still active and the username displays properly.
7. An administrator revokes the token. After the active cache expires or is invalidated, introspection returns `active:false` and the RS rejects.
8. If introspection times out while the cache has expired, the RS does not use the previous username to infer the token is still valid; handles temporary error per policy.

### Analysis of two ways of using username

| Usage | Evaluation |
| --- | --- |
| Displaying "Hello, linh.nguyen" after verification and authorization | Appropriate when data policy allows and output is escaped |
| Using `username` as the primary key of the orders table | Risks name collision, renaming, and reuse |
| Taking `username` from the request and assigning it as subject | Untrusted; client can modify it freely |
| Treating `active:true` plus username present as enough to read all orders | Wrong: missing audience/scope/object-level authorization |
| Not storing username when the API does not need display | Sensible under data minimization principle |

## 15. Design and Testing Checklist

When integrating with a new AS, the RS should test the following scenarios:

| Test case | Expectation |
| --- | --- |
| `active=true`, username is a string | Accept metadata; continue checking permissions |
| `active=true`, missing username | Do not automatically treat token as invalid |
| `active=true`, empty username | Do not use as ID or assume default permission |
| `active=true`, username contains Unicode and HTML characters | Display safely, escape per context |
| `active=true`, username is object/list | Do not trust wrongly typed data |
| `active=false` and no username | Token rejected |
| `active=false` yet response includes username | Do not use username to grant access or reveal identity |
| Identical usernames across two tenants | Do not merge two principals |
| Username changes while token is still valid | Resource permissions remain mapped to stable principal |
| Username reused by a new account | Resource history remains with the old subject |
| Client Credentials Grant, no username | Apply appropriate service principal/client policy |
| Right scope but wrong API audience | Reject |
| Right audience/scope but wrong owner/tenant | Reject |
| `sub` missing on endpoint requiring user principal | Do not substitute with username |
| AS does not return `exp` | Apply TTL/caching per contract; do not assume token lives forever |
| AS timeout, no valid cache | Do not grant access; temporary error |
| Token revoked while RS is caching active | Behavior within defined TTL/invalidation window |
| Attempt to log full introspection response | Must be prevented/redacted per policy |
| Introspection caller not permitted to see username | AS should not disclose unnecessary metadata |

### Self-check questions

1. According to RFC 7662, is `username` required in an `active: true` response?
2. How do `username`, `sub`, and `client_id` differ?
3. Why should `username` not be used as the order ownership key?
4. If `username` is absent in a Client Credentials Grant token, what should the RS do?
5. Can the AS return the old username after a user renames? Why?
6. On an `active: false` response, should the RS use a previously cached username to display the account?
7. Once the RS receives a trusted username, what other conditions must it check before returning resources?
8. Why might an AS intentionally omit `username` from a response for a given RS?
9. How does introspection caching affect display names and revocation effectiveness differently?
10. Why should OIDC's `preferred_username` not be automatically treated as RFC 7662's `username`?

## 16. Takeaways

**`username` in an OAuth 2.0 introspection response is an optional field describing a human-readable identifier for the Resource Owner who authorized the token.** This field can be convenient for user interfaces, yet is usually unsuitable as an immutable identifier or standalone authorization basis. In particular, **missing username does not mean an inactive token** and **having username does not mean the token can be used for every endpoint**.

With opaque access tokens, the Resource Server must retrieve status from **a trusted AS's introspection**, checking `active`, audience, scope, expiration, and resource permissions against a trusted principal. Exposure of `username` should be minimized, raw tokens or unnecessary personal data must not be logged, caching must use proper TTLs, and **access must never be opened when the AS cannot verify the token**.

### Standards References

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): section 2.2 on `active`, `username`, `sub`, `client_id`, and metadata.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth roles, grants, and access tokens.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): transmitting bearer tokens and Resource Server error responses.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): audience/resource during token issuance.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth security recommendations.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): meaning of `sub`, `preferred_username`, `name`, and `email` claims in OIDC.
