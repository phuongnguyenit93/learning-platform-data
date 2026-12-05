# Granted Scopes

**Granted scope** is the set of permissions that the **Authorization Server (AS)** actually attaches to an OAuth 2.0 access token after checking the client, authorization grant, subject consent/permissions (when applicable), target resource, and security policy. It is the **result of an authorization decision**, not a default copy of the `scope` parameter the client sent when requesting the token.

In a system using **opaque access tokens**, the client only sees a non-self-describing bearer secret string; granted scopes are stored by the AS as **metadata** and can be provided to the **Resource Server (RS)** via **OAuth 2.0 Token Introspection (RFC 7662)**. The RS must verify that the token is active, has the right **audience**, has the **required scope**, and that the subject is permitted to act on the actual resource.

This lesson belongs to the **Scopes** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. The focus is on the decision process for actually granted scopes, distinguishing requested/granted scopes, storage and introspection, how the RS checks them, and the implications of expiration, revocation, caching, and verification failures.

> **Principle:** A `scope` **requested** by the client is not proof of granted permission. Only the `scope` **granted by the AS and verified by the RS** may be used to evaluate permissions at the API.

## 1. How does granted scope differ from requested scope?

Suppose the `sales-portal` application requests:

```text
requested scope = "orders.read orders.write orders.delete"
```

However, the client is only registered for read/write permissions, the user only consents to read permission, and current policy does not allow deleting orders. The AS may decide:

```text
granted scope   = "orders.read"
```

If the AS chooses to grant a narrower permission set, the token carries **exactly that actually granted set**. The client must not infer that the token has `orders.write` or `orders.delete` just because those scopes appeared in the initial request.

| Concept | Origin | Who is trusted to determine it? | Meaning |
| --- | --- | --- | --- |
| **Requested scopes** | `scope` parameter in authorization/token request | Client only **proposes** | Application's desired permissions |
| **Allowed scopes** | Client registration, resource, AS policy | AS | Maximum permissions grantable in this context |
| **Consented/authorized scopes** | Resource owner's decision or authoritative grant/policy | AS checks and enforces | Permissions approved for the transaction |
| **Granted scopes** | AS's final outcome when issuing the token | **AS** | Permission set attached to the access token |
| **Required scopes** | RS method/route/operation policy | **RS** | Permissions the token must have to perform an operation |

The AS deciding to grant fewer permissions is part of **least privilege**. However, the AS is not forced to “grant the remaining subset” for every overly broad request: when unable to satisfy the request, the AS may also **reject** with an appropriate protocol error, such as `invalid_scope`. The choice depends on the grant and AS policy.

## 2. How is scope represented in OAuth 2.0?

In OAuth 2.0, a typical `scope` value is a list of **scope tokens** separated by **ASCII spaces (SP)**, for example:

```text
orders.read orders.write invoices.read
```

Scope identifiers are **matched literally** and are **case-sensitive** under RFC 6749. Their naming semantics are agreed upon between the AS and RS, not inferred automatically by OAuth.

| Value | Correct interpretation |
| --- | --- |
| `orders.read` | One independent scope |
| `orders.read orders.write` | Two scopes |
| `orders.read_all` | Does **not** automatically imply `orders.read` |
| `Orders.Read` | Not **implicitly** equivalent to `orders.read` |
| `orders.*` | **Not** a standard wildcard unless the system explicitly defines it |
| `orders.admin` | Does **not** implicitly imply all `orders.*` scopes |

Common mistake: do not check `"orders.read" in scope_string` via substring matching, because `orders.read_all` could be mistaken for `orders.read`. Split into a set of scopes and check **exact membership**.

**There is no automatic hierarchy between scopes.** If you want `orders.admin` to allow reading and writing, the system must have **explicit policy rules** or grant the specific scopes. Dot-separated naming is only a convention, not permission inheritance.

## 3. The AS determines the actually granted scope set

A scope issuance decision is usually based on **multiple simultaneous constraints**:

1. **Client**: registered, permitted to use the current grant, and which scopes it is allowed to request.
2. **Authorization grant**: whether the code, refresh token, Client Credentials, or other grant is valid and bound to what range.
3. **Resource owner/consent**, if any: what permissions the user approved; whether consent state is still valid.
4. **Subject and current policy**: subject permissions, tenant, role, risk level, and business requirements.
5. **Resource/audience**: whether that scope is meaningful and approved at the target API.
6. **Token lifetime and constraints**: TTL, token binding, security conditions, and revocability.

```mermaid
flowchart TD
    A["Client yêu cầu scope và resource qua grant OAuth"] --> B{"Client và grant hợp lệ?"}
    B -- "Không" --> X["Từ chối cấp token"]
    B -- "Có" --> C["Đối chiếu scope client được phép xin"]
    C --> D["Kiểm tra consent / grant / principal policy"]
    D --> E["Kiểm tra scope theo audience/resource"]
    E --> F{"Có tập quyền được cấp hợp lệ?"}
    F -- "Không" --> X
    F -- "Có" --> G["Quyết định granted scopes, audience, TTL"]
    G --> H["Sinh opaque token và lưu metadata an toàn"]
    H --> I["Trả access token và scope thực cấp khi cần"]
```

This is a logical diagram: the AS can return an error early at any step. It **must not issue a token before all authorization constraints are complete**. All decisions must be verified at the AS; a client cannot send JSON like `{"granted_scopes":["orders.admin"]}` and expect the AS to trust that value.

### Illustrative policy model

Suppose the system has registered:

| Client | Allowed audience | Scopes client is allowed to request | Scopes approved by subject |
| --- | --- | --- | --- |
| `sales-portal` | `orders-api` | `orders.read`, `orders.write` | `orders.read` |
| `sales-portal` | `billing-api` | `invoices.read` | `invoices.read` |
| `ops-service` | `orders-api` | `orders.read` | User consent does not apply to Client Credentials |

For `sales-portal` and `orders-api`, if the client asks for `orders.read orders.write`, an intersection-based issuance policy may grant only **`orders.read`**. However, **set intersection is only a simplified model**; real policies may add tenant limits, prevent conflicting permission combinations, require strong authentication, or reject an invalid request outright.

## 4. How grants affect granted scopes

### 4.1. Authorization Code + PKCE

In a user-involved flow, the client can request scopes at the authorization endpoint. After the AS processes login, consent, and policy, the **authorization code** is bound to the approved authorization context. When the client exchanges the code at the token endpoint, the AS must verify **single-use code, exact client, redirect binding where applicable, and PKCE** as designed. Clients must not be allowed to expand scopes by changing parameters during code exchange.

Example client request:

```http
GET /authorize?response_type=code&client_id=sales-portal&scope=orders.read%20orders.write&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&code_challenge=EXAMPLE_CHALLENGE&code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
```

This is a **shortened sample**: real execution requires full OAuth protections such as `state`, valid PKCE verifier/challenge, authorization transaction binding, and exact redirect URI registration. Suppose the AS only approves `orders.read`; the granted permission must be **`orders.read`**, not the full `scope` requested by the client.

### 4.2. Client Credentials

A backend service can request a token representing the **client itself**, with no resource owner logging in in real time. For example:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <xac-thuc-client-hop-le>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders.read
```

The `Basic` header is only a placeholder. In real implementations, the client must authenticate via the method registered with the AS (e.g., Basic, private_key_jwt, mTLS...) over TLS. The AS determines scopes based on **policy for the client**, not on consent from a non-existent user. A token issued via Client Credentials **does not automatically represent any user**; the RS must distinguish machine-to-machine permissions from user permissions.

### 4.3. Refresh Token

When the AS allows refreshing, scopes requested in a refresh request **must not expand beyond the scopes originally granted**. Under RFC 6749, scope in a refresh request is optional; if provided, it **must not include scopes not originally granted**. When omitted, the scope is evaluated from the original authorization and current policy; the AS can still reject or narrow permissions if policy state has changed.

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<refresh-token-gia>&scope=orders.read&client_id=sales-portal
```

This is a syntax example; public/confidential clients have different identification and authentication methods. The AS must verify that the refresh token is still valid, bound to the right client, not revoked, and satisfies rotation/reuse detection rules (if applicable). **Do not send refresh tokens to the RS** like access tokens.

### 4.4. Token Exchange

If the AS supports **OAuth 2.0 Token Exchange (RFC 8693)**, a service can request a new access token for another audience with policy-approved scopes. The new token **is not automatically expanded** just because the source token previously had many scopes. The AS must verify the exchanger's permissions, delegation/impersonation authority, and target resource, then issue a new token with the appropriate scope.

## 5. AS informs the client of the granted scopes

After successful issuance, the token endpoint returns an OAuth 2.0 token response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_example_W7f9Lk2x",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read"
}
```

The token value and lifetime here are **dummy values for illustration**, not usable credentials. OAuth 2.0 requires the `scope` field in the **token response** if the actually granted scope **differs** from what the client requested; if identical, this field may be omitted. Therefore:

| Client request | Scope actually granted by AS | Response must reflect |
| --- | --- | --- |
| `orders.read` | `orders.read` | `scope` may be omitted; contract/SDK handling should be clear |
| `orders.read orders.write` | `orders.read` | **Must reflect `scope=orders.read`** when returning a successful token |
| `orders.write` | Not granted | AS may return `invalid_scope` or an error appropriate to policy |
| Client omits `scope` | AS applies a defined default | Handle per default policy, do not grant full permissions by default |

The client should not decide permissions based on the **old request** instead of the token response. Nor should the token response be treated as the **RS's** trusted source: a client can spoof metadata when calling the API. The RS trusts scopes **only after the AS confirms them** via introspection or valid JWT verification.

If the client does not specify `scope`, the AS can use a clearly defined **default scope** or reject an underspecified request (e.g., `invalid_scope`) depending on policy. Default does not mean granting all registered permissions of the client.

## 6. How are granted scopes stored with opaque access tokens?

Opaque tokens are usually high-entropy strings generated by the AS with a **CSPRNG**. The client cannot read scopes from the raw token; instead, the AS stores the granted information:

```json
{
  "token_lookup_key": "hmac_sha256_example_not_a_real_digest",
  "client_id": "sales-portal",
  "subject": "user-123",
  "audiences": ["orders-api"],
  "granted_scopes": ["orders.read"],
  "issued_at": "2026-12-05T09:00:00Z",
  "expires_at": "2026-12-05T09:15:00Z",
  "revoked_at": null,
  "status": "active",
  "grant_id": "grant_reference_example"
}
```

**This is an illustrative internal record**, not encoded contents inside the access token string and not a mandatory OAuth schema. `token_lookup_key` is an example fingerprint/HMAC used for lookup; the AS may use another storage structure, but must protect raw bearer credentials. Scope metadata must come from verified policy and grants; never store a client-asserted scope set as “granted”.

**A safe issuance model:**

1. Check client and grant, requested scopes, consent, audience, and policy.
2. Compute `granted_scopes` and lifetime limits.
3. Generate an unpredictable token with CSPRNG, e.g., 32 random bytes base64url-encoded.
4. Persist lookup key/fingerprint along with scope, audience, subject, client, expiration, and status.
5. **Return the raw access token only after the state store write succeeds.** On write failure, the AS must not return `200 OK` with a token the RS cannot introspect.

Logging raw tokens in logs/traces is dangerous because unexpired bearer secrets can be replayed. If issuance auditing is needed, use event IDs, record IDs, or controlled fingerprints. Do not put `access_token`, `refresh_token`, or client credentials in metric labels.

### Pseudocode for deciding granted scopes at the AS

```python
def resolve_granted_scopes(requested, *, client_allowed,
                           authorized_by_grant, resource_allowed,
                           policy_allowed):
    # requested và các tập allowed là dữ liệu đã parse/kiểm tra từ nguồn
    # phù hợp; trong production còn phải xét quy tắc phụ thuộc giữa scope.
    if requested is None:
        raise ValueError("apply documented default-scope policy first")

    if not requested:
        raise ValueError("no requested scope under this policy")

    granted = (
        set(requested)
        & set(client_allowed)
        & set(authorized_by_grant)
        & set(resource_allowed)
        & set(policy_allowed)
    )
    if not granted:
        raise ValueError("invalid_scope or policy denial")

    return frozenset(granted)


effective = resolve_granted_scopes(
    {"orders.read", "orders.write"},
    client_allowed={"orders.read", "orders.write"},
    authorized_by_grant={"orders.read"},
    resource_allowed={"orders.read", "orders.write"},
    policy_allowed={"orders.read"},
)
assert effective == frozenset({"orders.read"})
```

This is only **constraint-intersection pseudocode**, not a complete OAuth decision: policy may **reject the entire request** when requested scopes contain an invalid permission, and must account for consent, subject/tenant, grant, source trust verification, and standard error representation. Do not call `set(requested)` directly on an unparsed scope string: it turns into a set of **characters**, not a set of scopes.

## 7. Granted scopes received by the RS from introspection

With opaque tokens, the RS usually verifies validity and fetches metadata via **Token Introspection (RFC 7662)**. For example:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server: orders-api
    participant AS as Authorization Server
    C->>RS: GET /orders/42 + Bearer opaque token
    RS->>AS: POST /introspect (RS tự xác thực)
    AS->>AS: Tra token, trạng thái, audience và scope đã cấp
    AS-->>RS: active=true, aud=orders-api, scope=orders.read
    RS->>RS: So khớp audience + scope của endpoint
    RS->>RS: Kiểm tra quyền đối tượng, tenant và chính sách
    RS-->>C: 200 nếu mọi kiểm tra đều đạt
```

Illustrative introspection request:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_example_W7f9Lk2x&token_type_hint=access_token
```

The `Basic` header here is only a placeholder. The AS must use TLS, authenticate, and authorize the RS to introspect; mTLS or other configured methods may be used. `token_type_hint` is only a hint and does not prove the token is an access token.

Response when the token is valid and metadata is disclosed:

```json
{
  "active": true,
  "scope": "orders.read",
  "client_id": "sales-portal",
  "sub": "user-123",
  "aud": "orders-api",
  "token_type": "Bearer",
  "exp": 1999999999
}
```

**RFC 7662 only requires the `active` field** in a valid introspection response; `scope`, `aud`, `sub`, `exp`, and other fields are **optional by specification**, subject to metadata disclosure policy. If the RS **needs** a specific scope to authorize access, the AS and RS must have a contract ensuring the corresponding trusted metadata is provided. **Missing `scope` does not mean all permissions are granted.**

When the token is expired, revoked, non-existent, or the AS is not permitted to disclose detailed status to the RS:

```json
{"active": false}
```

The RS rejects the token. If the AS **times out or returns 5xx**, that means **unverifiable**, distinct from `active: false`; the RS must not fabricate metadata like `{"active": true, "scope": "admin"}` as a “temporary workaround”.

## 8. RS checks granted scopes per endpoint

Each protected endpoint needs a policy **controlled by the RS**, binding at least **HTTP method + route/operation**:

| Method + endpoint | Required scope by policy | Business permission check after scope |
| --- | --- | --- |
| `GET /v1/orders/{id}` | `orders.read` | Subject is allowed to read order `id` in the corresponding tenant |
| `POST /v1/orders` | `orders.write` | Subject/client is allowed to create orders for the tenant |
| `PATCH /v1/orders/{id}` | `orders.write` | Allowed to edit the specific order and allowed business state |
| `POST /v1/orders/{id}/approve` | `orders.approve` | Has approval permission, satisfies separation of duties |
| `GET /v1/invoices/{id}` | `invoices.read` | Token intended for `billing-api`, permission on specific invoice |

Verification conditions at the RS:

1. Receive bearer token over HTTPS; do not trust `X-Scope` or `scope` attached by the client.
2. Verify token via trusted introspection or verified metadata still in a valid cache.
3. Check `active: true`, audience matching the RS, lifetime/binding, and issuer/AS per contract.
4. Extract **actually granted scopes** from verified metadata and parse into a set of scope names.
5. Check the required scope of **the current operation** using exact matching.
6. Also check subject, client, tenant, record ownership, and current business policy.
7. Return data only if **all** conditions pass; classify errors as 401/403/503 when not met.

A token with `orders.read` allows **attempting** to call `GET /orders/42`, but does not prove the user can view another tenant's order. **Scope is an operation-type permission**, not itself a check on a specific resource (object-level authorization).

### AND and OR matching

| Endpoint policy | Scope condition |
| --- | --- |
| Requires `orders.read` | Token contains exact scope `orders.read` |
| Requires `orders.write` **and** `orders.approve` | Token must have **both** |
| Allows `orders.read` **or** `orders.admin` | Token has at least one of the two, **if the RS defines this rule** |
| Requires `tenant.member` **and** (`orders.read` or `orders.admin`) | Check both mandatory condition and alternative option |

OAuth does not automatically define a scope named `admin` as having supreme privileges. **AND/OR is an API policy**, not inferred from scope names or chosen by the client.

## 9. Python example of syntactically accurate scope checking

The Python example only evaluates **already-verified metadata** from introspection. It does not provide an HTTP adapter, AS authentication, cache TTL, or resource-level permission checks.

```python
from typing import Any


def parse_granted_scopes(scope_value: Any) -> frozenset[str] | None:
    if not isinstance(scope_value, str):
        return None
    if not scope_value:
        return frozenset()

    # Phân tách theo dấu cách ASCII theo OAuth 2.0; không dùng substring.
    parts = scope_value.split(" ")
    if any(not part for part in parts):
        return None  # ví dụ này cố ý từ chối cách biểu diễn mơ hồ
    return frozenset(parts)


def require_scopes(metadata: dict[str, Any], *,
                   expected_audience: str,
                   required_all: frozenset[str],
                   required_any: frozenset[str] = frozenset()) -> str:
    # Metadata chỉ được lấy từ AS đáng tin cậy / cache đúng ngữ cảnh.
    if metadata.get("active") is not True:
        return "invalid_token"

    aud = metadata.get("aud")
    if isinstance(aud, str):
        audiences = {aud}
    elif isinstance(aud, list) and all(isinstance(a, str) for a in aud):
        audiences = set(aud)
    else:
        return "invalid_token"
    if expected_audience not in audiences:
        return "invalid_token"

    granted = parse_granted_scopes(metadata.get("scope"))
    if granted is None:
        return "invalid_token"  # hợp đồng yêu cầu scope đúng định dạng

    if not required_all.issubset(granted):
        return "insufficient_scope"
    if required_any and not granted.intersection(required_any):
        return "insufficient_scope"

    return "scope_ok"  # Chưa thay cho kiểm tra authorization nghiệp vụ.


assert require_scopes(
    {"active": True, "aud": "orders-api", "scope": "orders.read"},
    expected_audience="orders-api",
    required_all=frozenset({"orders.read"}),
) == "scope_ok"
```

**Limitations to address in real implementations:** `exp`, issuer/AS, token type, sender-constraining if any, clock skew, tenant policy, data permissions, and introspection timeouts must be checked in the appropriate adapter/middleware. Rejecting scope strings with repeated or leading/trailing spaces is an **illustrative parser policy**; the protocol does not force the RS to use this exact function. If the AS and RS permit another valid scope representation, parsing must be agreed upon in the contract.

**Do not use `scope_ok` as the final decision.** An API can still return `403` because the user lacks permission to read a specific order even though the token has the `orders.read` scope.

## 10. Granted scope must be paired with audience

Scope and audience answer **two independent questions**:

- **Scope:** what *type of action* the AS granted the token permission to perform.
- **Audience:** which *API/resource* the token is intended to be used at.

For example:

| Token metadata | Receiving API | Conclusion |
| --- | --- | --- |
| `aud=orders-api`, `scope=orders.read` | `orders-api` | Correct audience and possibly sufficient scope for GET; still evaluate specific order permission |
| `aud=billing-api`, `scope=orders.read` | `orders-api` | **Wrong audience**, must deny |
| `aud=orders-api`, `scope=invoices.read` | `orders-api` | Audience matches, but lacks scope for orders operations |
| `aud=orders-api`, `scope=orders.write` | `orders-api` handling GET | Do not assume `orders.write` implies `orders.read` |

The AS may support the `resource` parameter under **RFC 8707** so the client specifies the intended resource when requesting a token. This is an **input**, not an automatically approved audience. The AS must verify that the client/grant has permission for the corresponding resource and scope before issuing a token with the appropriate audience.

For example, a client requests `orders.read` for `https://orders.example.test/`, and the AS maps the registered URI to audience `orders-api`; that mapping is an **implementation convention**. The RS must match audience exactly, not by hostname/suffix/substring. Narrow-audience tokens generally reduce impact if a bearer secret is leaked.

## 11. Scope changes across refresh, revocation, and expiration

Being granted once does not mean a scope remains valid forever:

| Event | Old token T1 | New token T2 (if any) |
| --- | --- | --- |
| AS issues T1 | Has `orders.read` until expired or invalidated | Does not exist yet |
| Client performs valid refresh | T1 **is not automatically invalidated** just because T2 is issued, unless policy specifies | T2 has valid scopes per refresh grant and current policy |
| User loses `orders.read` permission | AS/RS must have policy to revoke, update state, or check permissions dynamically | T2 **must not** be granted `orders.read` if current policy forbids it |
| T1 is revoked | Raw token is unchanged, but introspection can return `active: false` | Issue T2 only when grant/client/subject and policy allow |
| T1 expires | T1 is not accepted even if metadata once had scope | T2 has its own lifetime and metadata |

### When permission is withdrawn before the token expires

Suppose T1 was issued at 09:00 with `scope=orders.read`, TTL 15 minutes. At 09:03 the user is removed from the group allowed to read orders. If the AS only stores scopes at issuance time and the RS only checks that scope, the token **may still pass the scope check** even though current permission has been withdrawn.

To reduce risk, the architecture must choose a clear policy:

1. **Revoke T1** so new introspection returns `active: false`.
2. **Dynamically check business permissions at the RS** to deny access immediately when permission is gone, even if the old scope remains in metadata.
3. **Compute effective status from policy at the AS** if introspection design supports it with appropriate consistency.
4. Use short-lived tokens, bounded caching, or invalidation mechanisms; note that short TTLs **do not guarantee instant revocation**.

One should not “silently mutate” scopes in an active stored record without considering race conditions, AS/RS data consistency, and caches. In many cases, **revoking the old token and issuing a new token** with re-approved scopes is easier to audit.

## 12. How does introspection caching affect granted scopes?

The RS can cache introspection responses to reduce latency and AS load. A cache entry may contain `active`, `aud`, `scope`, `exp`, and other metadata from the AS. However, **cached scope is a snapshot at verification time**, not necessarily reflecting just-occurred permission changes.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    C->>RS: GET /orders/42 + Bearer T1
    RS->>AS: Introspection T1
    AS-->>RS: active=true, scope=orders.read, aud=orders-api
    Note over RS: Cache metadata còn hạn theo TTL policy
    AS->>AS: Thu hồi T1 do thay đổi quyền
    C->>RS: GET /orders/42 + Bearer T1
    Note over RS: Có thể còn cache kết quả cũ
    RS->>RS: Luôn kiểm tra audience/scope và quyền bản ghi
    Note over RS: Cache hết TTL / bị invalidate
    C->>RS: Bearer T1
    RS->>AS: Introspection lại
    AS-->>RS: active=false
    RS-->>C: 401 invalid_token
```

Principles for caching:

- Cache keys must bind token fingerprint/handle, issuer/AS, and RS introspection context when needed; do not use raw access tokens where they could easily be logged.
- Cache **verified metadata**, not client-sent `scope`. The RS must still check scope per **the route/method of each request**.
- TTL must be bounded and not exceed remaining token lifetime when `exp` is present; TTL thresholds must align with permission-revocation risk.
- If very fast revocation is required, use very short TTLs, active invalidation, or online verification per policy.
- On AS timeout, **do not automatically extend an expired cache**. If valid unexpired cache exists, use it only per approved policy and continue checking business permissions.

**Hypothetical example:** RS caches `orders.read` for 20 seconds. AS revokes T1 after 5 seconds. RS may still rely on cached `active: true` for the remaining TTL if there is no invalidation; this is **revocation enforcement latency**, not a failure by AS to revoke. One must measure and publish an **SLO for revocation/permission-change latency**, not just configure arbitrary TTLs.

## 13. HTTP errors when a token lacks the proper granted scope

Under **Bearer Token Usage (RFC 6750)**, the API should distinguish errors:

| Situation | Typical response | Meaning |
| --- | --- | --- |
| Missing Bearer credential | `401 Unauthorized` and Bearer challenge | Client has not presented a token |
| Token expired/revoked or introspection `active: false` | `401 invalid_token` | Token is not valid |
| Token `active: true`, valid audience, but lacks endpoint scope | `403 insufficient_scope` | Token lacks sufficient granted permissions |
| Sufficient scope, but lacks permission to read object/tenant | `403` or `404` per policy | Business permission denied |
| Introspection timeout, no valid cache | Possibly `503 Service Unavailable` | Token **could not be verified** |
| Client requests unsupported/unapproved scope at token endpoint | `invalid_scope` or corresponding grant/policy error | **Authorization issuance** error, no token for RS yet |

Example when a token is valid but not granted `orders.write`:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.write"
```

The `scope` value in the challenge indicates the required scope if the API **can safely disclose it**. Do not leak sensitive policies or user data beyond what is necessary. When the token is invalid:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

When scope is insufficient, the client should not retry indefinitely with the same token; it may need to initiate an incremental authorization flow if the AS and application support it. When the AS is unavailable, do not “fix” it by pretending the token has every scope; infrastructure errors need timeouts/retries/backoff, circuit breakers, and separate metrics.

## 14. Common scope design mistakes

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| AS always grants the exact `scope` requested by client | Client can obtain excessive permissions | Check client, grant, consent, audience, and policy |
| AS omits actually granted scope when downscoping | Client mistakenly believes token has broad permissions | Follow RFC 6749 token response rules |
| RS trusts `scope` in client's request body/header | Client self-elevates permissions | Only take scopes from verified AS metadata |
| RS uses substring matching | `orders.read_all` is mistaken for `orders.read` | Parse accurately into a scope set |
| Assuming `write` implies `read` | Unintended permission elevation outside policy | Define explicit AND/OR rules |
| RS checks scope while skipping audience | Token from another API is accepted | Check exact `aud` before granting access |
| Having scope means viewing every record | Cross-tenant BOLA/IDOR vulnerabilities | Check ownership/tenant/object authorization |
| Refresh token grants scopes outside original grant | Escalation via refresh | Check originally granted range and current policy |
| Caching `active: true`/scope too long | Slow permission revocation effect | TTL, invalidation, dynamic permission checks |
| Allowing requests through by default on AS timeout | Fail-open without verification | Do not authorize when lacking trusted basis |
| Putting scopes in guessable opaque strings or logging raw tokens | Information or bearer credential leakage | CSPRNG and separated metadata, redaction |
| Putting all system permissions into an unchecked `admin` scope | Large blast radius on token leak | Least privilege, narrow audience, suitable TTL |

## 15. End-to-end scenario: granted only order read permission

The `sales-portal` application requests read and write permissions for orders, but the user approves only read permission. The AS issues an **opaque access token T1**, with metadata `aud=orders-api`, `scope=orders.read`, and a 15-minute lifetime.

1. **Request**: client asks for `orders.read orders.write` for `orders-api` through a valid grant.
2. **Decision**: AS evaluates client, consent, subject, and resource, deciding to grant only `orders.read`.
3. **Issuance**: AS generates T1 with CSPRNG, stores the granted scope, audience, lifetime, and status, and returns a token response **containing `scope=orders.read`** because it differs from the requested scope.
4. **GET call**: client sends `Authorization: Bearer T1` to `GET /orders/42`; RS introspects, sees `active: true`, `scope=orders.read`, valid audience, then checks whether the user has permission on order `42`.
5. **POST call**: client uses T1 for `POST /orders`. The token may still be `active: true`, but lacks `orders.write`; RS returns `403 insufficient_scope`.
6. **Permission withdrawal**: AS revokes T1 because the user's permission was removed or session locked. New introspection returns `active: false`; RS must deny after receiving the new state. If a cache with remaining TTL exists, revocation latency depends on cache/invalidation policy.
7. **Client refresh**: if the refresh grant is still valid, AS can only issue T2 with scopes within what is permitted at the new time, never automatically adding `orders.write` to compensate for `403`.

### Test matrix

| Test | Expectation |
| --- | --- |
| Requested `read write`, granted `read` | Token response reflects actual granted `scope=read` |
| `GET /orders/42`, T1 has `orders.read`, user has permission | Processed after all checks |
| `POST /orders`, T1 only has `orders.read` | `403 insufficient_scope` |
| `GET /orders/42`, token has `orders.read_all` but not `orders.read` | Fails exact scope check |
| `GET /orders/42`, token has `orders.write` but not `orders.read` | Does not assume write implies read |
| T1 has `orders.read` but audience `billing-api` | Rejected for wrong audience |
| T1 has valid scope/audience but user belongs to another tenant | Rejected by object authorization |
| Introspection `active: true` but missing required `scope` | Rejected, does not default to all permissions |
| AS returns `active: false` | `401 invalid_token` |
| AS timeout, no valid cache | Deny access; handle dependency error |
| AS withdraws permission while RS still caches `active: true` | Verify revocation latency against approved TTL/invalidation |
| Client refresh requests additional scopes outside old grant | AS rejects scope expansion |
| Token/raw Authorization header passes through logs | Redaction test must detect and block it |

## 16. Checklist and self-check questions

Before taking the system to production, verify:

- The AS **distinguishes requested and granted scopes**, checking client/grant/consent/policy before issuance.
- When granted scope differs from requested scope, **the token response declares the actual granted scope** per RFC 6749.
- Default scopes, grant types, and invalid-scope handling rules are clearly defined and tested.
- Opaque tokens are cryptographically random; scopes are stored as AS metadata, not embedded in the raw token.
- The AS protects the introspection endpoint; the RS trusts metadata only from a trusted AS or unexpired cache.
- The RS checks **`active`, audience, method/operation scope, and resource/tenant permissions** before allowing access.
- Scopes are parsed into a set by ASCII space; no substring matching, wildcards, or implicit hierarchy.
- Refresh/token exchange does not increase scopes beyond the authorized range/current policy.
- Expired or revoked tokens are rejected even if scopes were previously valid.
- Caches have appropriate TTL and permission-revocation SLOs; when the AS is unavailable, do not self-grant permissions due to missing data.
- Errors `invalid_scope` at the AS and `invalid_token` and `insufficient_scope` at the RS are clearly classified.
- Access tokens, refresh tokens, `Authorization` headers, and sensitive data are redacted in logs/traces/audits.

**Self-check questions:**

1. If a client requests `orders.read orders.write` but the AS grants only `orders.read`, what information must the client and RS rely on?
2. When is the `scope` field in a token endpoint response mandatory under RFC 6749?
3. Why is token introspection `active: true` insufficient to allow `POST /orders`?
4. Does the `orders.write` scope implicitly include `orders.read`? Why or why not?
5. If introspection does not return `scope` for an endpoint needing `orders.read`, what should the RS do?
6. Why must a valid scope with the wrong audience still be rejected?
7. When a permission is revoked while the RS has a stale introspection cache, what must be measured/bounded?
8. Can a refresh request ask for a scope not included in the originally granted scope?

**Key takeaway:** **Granted scope** is the Authorization Server's authorization decision at access token issuance time, and may be **narrower** than the scope requested by the client. With opaque tokens, this scope is held by the AS as metadata and received by the RS via authenticated introspection. The RS allows access only when **the token is active, the audience matches, the granted scope satisfies policy, and the subject is authorized for the resource**. Refreshing, revocation, caching, and infrastructure error handling must preserve those boundaries and never allow access by default when evidence is insufficient.

**Reference standards:** RFC 6749 (The OAuth 2.0 Authorization Framework); RFC 6750 (OAuth 2.0 Bearer Token Usage); RFC 7636 (Proof Key for Code Exchange); RFC 7662 (OAuth 2.0 Token Introspection); RFC 7009 (OAuth 2.0 Token Revocation); RFC 8693 (OAuth 2.0 Token Exchange); RFC 8707 (Resource Indicators for OAuth 2.0); RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens); RFC 9700 (OAuth 2.0 Security Best Current Practice).
