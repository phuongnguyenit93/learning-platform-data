# Audience Field

In OAuth 2.0, the **audience** field (commonly named `aud`) indicates the **Resource Server (RS) or resource for which an access token is intended to be used**. Whereas scope answers *what kinds of operations the token allows*, audience answers *which API is permitted to accept the token*. A token that is unexpired, has a valid signature, or is confirmed `active: true` by introspection **is not automatically valid at every API**.

With an **opaque access token**, the token value the client holds is merely a non-self-describing bearer secret. Audience is decided by the **Authorization Server (AS)** at token issuance and typically resides in **AS-side metadata**. When an RS introspects the token under **RFC 7662**, the AS can return the `aud` field to an RS authorized to receive that information. The RS must compare `aud` against **its own configured audience identifier**, and must never trust any client-asserted audience.

This lesson belongs to the **Token metadata** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. Its focus is the semantics, data types, trust sources, matching rules, and testing of the **Audience field**, along with this field's relationship with scope, token lifetime, revocation, introspection caching, and fault tolerance.

## 1. Audience is the token usage boundary

Suppose a system has two independent APIs:

| API | Audience identifier | Scopes used by the API |
| --- | --- | --- |
| Orders API | `orders-api` | `orders.read`, `orders.write` |
| Billing API | `billing-api` | `invoices.read`, `invoices.write` |

The AS issues token **T-orders** to `sales-portal` with `aud=orders-api`, `scope=orders.read`. When the client calls `orders-api`, the RS must still verify the token, check audience, scope, and permissions on the specific order. If the same token is presented to `billing-api`, the billing API must **reject it for wrong audience**, even though the token has not expired.

A classic vulnerability occurs when `billing-api` checks only `active: true` and skips audience. If two APIs trust the same AS, a token issued by the AS for one service can be reused at the other (**token substitution/cross-resource token confusion**). The `aud` field helps enforce the trust boundary, yet only works if **each RS enforces the check**.

Audience does not have to be a real hostname. It can be a logical identifier, a registered resource URI, or another value per the AS–RS contract. Most importantly, it must be a **canonical identifier, unique within the issuer, and matched consistently**.

## 2. The `aud` field across related standards

There are three common places to distinguish:

| Where it appears | Related standard | Role of the audience field |
| --- | --- | --- |
| **Token introspection response** | RFC 7662 | `aud` is an **optional** field; represents a string identifier or list of string identifiers of intended audiences |
| **JWT access token** | RFC 7519, RFC 9068 | `aud` is in the JWT payload; RS verifies signature, issuer, audience, and required claims before trusting contents |
| **Authorization/token request** | RFC 8707 | Client may specify the `resource` parameter to request a token for a specific resource, **if supported by the AS** |

Do not equate **`resource`** and **`aud`**: `resource` is a **request input** (usually a URI); `aud` is **issued metadata** after the AS's policy decision. The AS may map a registered resource URI to a logical audience. Both RS and AS must know that exact mapping rule.

RFC 7662 does not require introspection responses to contain `aud` in every case. However, if the RS's policy requires proof that the token was issued for that API, the parties must agree on a **verification contract with a trusted audience**, or an equivalent resource control mechanism. **Omitting `aud` does not mean the token can be used for every RS.**

### 2.1. Audience as a string

Example AS introspection response:

```json
{
  "active": true,
  "token_type": "Bearer",
  "client_id": "sales-portal",
  "sub": "user-123",
  "scope": "orders.read",
  "aud": "orders-api",
  "exp": 1999999999
}
```

The values are illustrative only. `aud` is **a single string**, appropriate when the token is intended for a single RS. `exp` is Unix time in seconds, though RFC 7662 does not always require this field to appear. `active: true` is data confirmed by the AS at introspection time, not permission to read every record.

### 2.2. Audience as a list

If the AS has a policy to issue tokens for multiple resources, the value may be a list:

```json
{
  "active": true,
  "scope": "orders.read reports.read",
  "aud": ["orders-api", "reporting-api"],
  "exp": 1999999999
}
```

Each RS accepts the token only when **its own audience identifier** is in the list, and scope and RS policy permit the operation. Do not infer that every RS in the list interprets every scope the same way. **Multi-audience** increases blast radius if the bearer token leaks, so narrow-audience tokens are usually easier to control.

### 2.3. When `aud` is missing, empty, or wrongly typed

The following cases require explicit policies:

```json
{"active": true, "scope": "orders.read"}
```

```json
{"active": true, "aud": ""}
```

```json
{"active": true, "aud": [123, "orders-api"]}
```

For an RS with a contract requiring `aud`, all three responses above provide **insufficient evidence** for the RS to accept the token. Never treat missing audience as a wildcard, empty string as every API, or coerce numbers into strings to patch metadata. The AS–RS contract must specify data types, handling of empty arrays/duplicates, aliases, and failure conditions.

## 3. Distinguishing audience from other metadata fields

| Field | Meaning | Can it replace `aud`? |
| --- | --- | --- |
| `active` | AS evaluates token as active and permitted for disclosure in introspection context | **No**; active does not indicate the target RS |
| `scope` | Action categories granted by the AS to the token | **No**; `orders.read` does not prove the token is for `orders-api` |
| `client_id` | OAuth client issued the token by the AS | **No**; the client receiving the token is not the API allowed to accept it |
| `sub` | Subject tied to the token (may be a user or another context) | **No**; subject does not determine the target resource |
| `iss` | Token issuer when present per contract | **No**; the same AS can issue tokens for many RSs |
| `exp`, `nbf`, `iat` | Timestamps related to lifecycle and validity | **No**; valid lifetime does not identify audience |
| `token_type` | Token usage type, e.g., `Bearer` | **No**; Bearer does not indicate the target API |
| `aud` | Intended RS or resource accepting the token | **Is the resource boundary itself**, yet other fields must still be checked |

**`aud` and `client_id` are especially easy to confuse.** For example, client `sales-portal` calls `orders-api`: `client_id=sales-portal`, while `aud=orders-api`. In OpenID Connect, an ID token typically has the client as its audience, yet an **ID token must not be used by default as an access token** for an API. Do not apply ID token audience rules to all OAuth access tokens.

Scope and audience are also insufficient to decide **permissions on a specific resource**. A token for `orders-api` with `orders.read` can still be denied reading order `42` because `sub=user-123` does not belong to the tenant owning that order.

## 4. How does the Authorization Server create and bind the Audience field?

The token issuance process consists of **grant verification** and a **policy decision** before creating the token:

```mermaid
flowchart TD
    A["Client gửi grant, scope, resource nếu có"] --> B{"AS xác thực client/grant hợp lệ?"}
    B -- "Không" --> X["Từ chối cấp token"]
    B -- "Có" --> C{"Resource đã đăng ký và được client/grant phép?"}
    C -- "Không" --> X
    C -- "Có" --> D["Chuẩn hóa resource theo registry của AS"]
    D --> E["Xác định audience và scope được phê duyệt"]
    E --> F["Chọn thời hạn, subject, binding và chính sách thu hồi"]
    F --> G["Sinh opaque token ngẫu nhiên bằng CSPRNG"]
    G --> H["Ghi token fingerprint cùng aud, scope, exp, trạng thái"]
    H --> I["Trả access token sau khi lưu thành công"]
```

Within a system, the AS may maintain a mapping:

| Resource URI client may request | Canonical system audience | Grantable scopes |
| --- | --- | --- |
| `https://orders.example.test/` | `orders-api` | `orders.read`, `orders.write` |
| `https://billing.example.test/` | `billing-api` | `invoices.read`, `invoices.write` |
| `https://reports.example.test/` | `reporting-api` | `reports.read` |

This mapping is an **implementation example**, not a mandatory RFC rule. The AS does not automatically grant access for any arbitrary URI submitted by a client; it must check registry, client, grant, consent, scope, and other constraints.

### Example requesting a resource via RFC 8707

A backend client requests a token specifically for Orders API:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-cua-client>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders.read&resource=https%3A%2F%2Forders.example.test%2F
```

`Basic` here is a placeholder; a real token endpoint must authenticate the client using its registered method over HTTPS. RFC 8707 lets the client state a resource URI **if the AS supports it**. `resource` does not prove the client has permission for that URI and does not necessarily lead to the exact same literal `aud`; the AS must decide the final audience.

A token issuance response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_example_3hR8vKp7",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read"
}
```

In OAuth 2.0, this token response **is not required to include `aud`**. The AS must still bind the audience to the token in its state/metadata store so the RS can verify it properly. The client must not infer "no `aud` shown = works at every API."

## 5. Storing the Audience field with opaque tokens without exposing the bearer secret

An opaque token is typically a high-entropy string generated by the AS with a **CSPRNG**. The token value does not need to embed `aud`, `sub`, `scope`, or `exp` in readable form. Instead, the AS stores metadata bound to the token.

Example internal record:

```json
{
  "token_lookup_key": "hmac_fingerprint_example",
  "client_id": "sales-portal",
  "subject": "user-123",
  "audiences": ["orders-api"],
  "scopes": ["orders.read"],
  "issued_at": "2026-12-05T09:00:00Z",
  "expires_at": "2026-12-05T09:15:00Z",
  "revoked_at": null,
  "state": "active"
}
```

**The record above is not token content seen by the client.** `token_lookup_key` is a simulated lookup key (such as an HMAC-SHA-256 of the token value under an AS-side private key), neither the raw token nor a real HMAC string. When the RS introspects with the raw token, the AS computes the lookup key and evaluates the record, state, and policy before returning appropriate metadata.

Storage design requires constraints:

1. Audience must be **locked in after the policy decision** and stored consistently with scope, client, and grant.
2. Avoid storing raw bearer tokens or logging `Authorization` headers in logs, traces, or easily exposed cache keys.
3. If the system has multiple issuers or environments, the audience identifier must be **bound to the right issuer/environment** to avoid mixing production/staging tokens.
4. When the AS issues a new token with a different audience, a new authorization decision is required; **never alter the token string at the client** to change audience.
5. If metadata is updated dynamically, define **versioning, consistency, and cache validity**. For major permission changes, issuing a new token and revoking the old one is usually easier to audit than mutating `aud` on an in-flight token.

## 6. Introspection: where the RS gets a trusted Audience field

In an opaque token system, the RS needs to introspect the token to verify status and retrieve AS-permitted metadata:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as orders-api
    participant AS as Authorization Server
    C->>RS: GET /orders/42, Bearer opaque token
    RS->>AS: POST /introspect + xác thực RS
    AS->>AS: Kiểm tra caller, token, trạng thái, quyền công bố
    AS-->>RS: active=true, aud=orders-api, scope=orders.read
    RS->>RS: So khớp audience với cấu hình orders-api
    RS->>RS: Kiểm tra scope và quyền đơn 42/tenant
    RS-->>C: 200 nếu mọi điều kiện đều đạt
```

Example request:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <xac-thuc-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_example_3hR8vKp7&token_type_hint=access_token
```

`Basic` is only an example credential slot; in practice the AS may use another RS authentication method. The introspection endpoint must be protected, use TLS, and restrict who can view metadata. `token_type_hint` is only a hint, not proof that the token is an access token.

A successful response under an illustrative contract:

```json
{
  "active": true,
  "scope": "orders.read",
  "client_id": "sales-portal",
  "sub": "user-123",
  "aud": "orders-api",
  "exp": 1999999999
}
```

When a token does not exist, is expired, revoked, or the caller is not permitted detailed status per policy, the AS can return:

```json
{
  "active": false
}
```

Do not confuse **introspection `active: false`** with **network errors/timeouts/HTTP 5xx**. The latter is not a trusted verification result; the RS must handle it per dependency-failure policy rather than treating the token as valid.

### Should the AS filter metadata per Resource Server?

**Yes, under an appropriate authorization model.** The AS must authenticate and authorize the introspection caller; not every RS should see full `sub`, scope, and audience of every token. If a token is not meant for the calling RS, the AS may restrict metadata or return `active: false` per disclosure policy. However, the RS should still have **its own audience check** based on trusted data or equivalent resource-binding evidence; do not treat the mere fact that introspection answered as an audience check.

Point to align on: if the AS applies a policy returning `active: false` for wrong-audience tokens, the RS can reject them as invalid tokens without learning the actual audience. There is no need to disclose audiences of tokens not belonging to the RS.

## 7. Safe Audience field matching rules at the RS

A typical verification algorithm:

1. Extract the access token from `Authorization: Bearer ...` over HTTPS, rejecting tokens from out-of-policy locations.
2. Verify the token via authenticated introspection or **still-valid** metadata cache.
3. Require `active` to be genuine Boolean `true`; reject `false`, missing field, or untrusted response.
4. Read `aud` per **contract-accepted types**: a non-empty string or list of valid non-empty strings.
5. Match the **exact audience value** against one or more configured RS identifiers. Never use substrings, prefixes, client-sent Host headers, or implicit wildcards.
6. Only after audience is valid, evaluate `scope`, lifetime, token binding (if any), and resource/tenant access permissions.
7. If required evidence is missing, **do not grant access**.

### Python code checking audience on verified metadata

```python
from typing import Any


def parse_audiences(aud_value: Any) -> frozenset[str] | None:
    # Chấp nhận chuỗi hoặc mảng chuỗi theo hợp đồng AS-RS.
    if isinstance(aud_value, str):
        return frozenset({aud_value}) if aud_value else None

    if isinstance(aud_value, list):
        if not aud_value:
            return None
        if not all(isinstance(item, str) and item for item in aud_value):
            return None
        return frozenset(aud_value)

    return None


def audience_check(introspection: dict[str, Any], expected: str) -> bool:
    # Chỉ được gọi khi introspection đến từ AS tin cậy.
    if introspection.get("active") is not True:
        return False
    if not expected:
        return False

    audiences = parse_audiences(introspection.get("aud"))
    if audiences is None:
        return False

    return expected in audiences


verified_metadata = {
    "active": True,
    "aud": ["orders-api", "reporting-api"],
    "scope": "orders.read",
}

assert audience_check(verified_metadata, "orders-api") is True
assert audience_check(verified_metadata, "billing-api") is False
```

**Example limitations:** the function checks only **audience** on metadata assumed to be already verified; it does **not** call the AS itself, verify TLS/caller, check issuer, or protect the cache. Returning `True` **does not yet mean access is granted**. To grant access, the RS must still evaluate token state, scope, lifetime, subject/client, and permissions on the specific resource; if metadata lacks required conditions, deny.

In production systems, normalizing audience identifiers must occur **at the controlled registration/mapping step**, not by arbitrarily mutating strings coming from tokens. For example, do not auto-strip trailing slashes on URIs, do not run `.lower()` across the entire audience, and do not match domain suffixes.

## 8. Mistakes that easily cause token confusion

| Wrong check | Example | Risk |
| --- | --- | --- |
| **Ignoring audience** | Evaluating only `active: true` and scope | Accepts tokens issued for other APIs |
| **Trusting `client_id` as audience** | `client_id=sales-portal` so allowed to call every portal API | Confuses the client issued the token with the target resource |
| **Substring matching** | `orders-api` accepted from `orders-api-test` | Mixes test/production tokens |
| **Using hostname suffix** | `https://orders.example.test.attacker.test/` | May accept a URI outside the resource |
| **Trusting `Host` header as expected audience** | Client alters Host to match `aud` | Expected audience becomes request-controlled |
| **Treating empty `aud` as wildcard** | `{"aud": ""}` | Grants access without target resource evidence |
| **Type coercion** | `aud: [123, "orders-api"]` then cast to string | Violates data contract, masks integration bugs |
| **Decoding opaque token like a JWT** | Splitting opaque string on dots to look for `aud` | Untrusted metadata or rejects valid tokens |
| **Accepting ID token as access token** | JWT with `aud=sales-portal` used at `orders-api` | Token substitution across token types |
| **Using cached data from another issuer** | Cache key based solely on token string | Violates issuer/resource boundary, risk of mixing metadata |

**Issuer and audience must always stay bound to the right context.** When there are multiple ASs, the RS must select the trusted AS from trusted config/protocol, not from a client-asserted value inside an opaque token. For JWTs, verifying issuer, key set, and trusted algorithm must accompany audience checks.

## 9. Multi-audience: when needed and associated risks

Tokens intended for multiple RSs are not forbidden by the metadata model. However, when one bearer token can be presented in multiple places, the **blast radius if leaked** increases.

Example:

```json
{
  "active": true,
  "aud": ["orders-api", "billing-api"],
  "scope": "orders.read invoices.read"
}
```

With this token, each API must verify **its own audience**, and interpret only scopes belonging to that API's policy. `orders-api` should not treat `invoices.read` as meaningful permission for orders. The token must also be protected against a less-trusted service forwarding it to another service beyond its purpose.

Prefer **narrow-audience tokens** when APIs have distinct policies or trust boundaries:

- Client requests separate tokens for `orders-api` and `billing-api` if the AS supports matching grants/resources.
- Service A needing to call B can use **OAuth 2.0 Token Exchange (RFC 8693)** if supported, to obtain a new token with `aud=B` and bounded scope after AS policy checks.
- Never swap `aud` by editing an opaque token string; only the AS or an authorized issuing service may create a new token with new bindings.
- Do not issue multi-audience tokens merely to avoid one token endpoint call; weigh risk, privileges, and audit complexity.

## 10. Introspection caching must preserve Audience field constraints

An RS can cache introspection results to reduce latency and avoid overloading the AS. However, caching introduces two distinct risks:

1. **Stale token state:** the token was revoked/expired while the `active: true` cache entry still has remaining TTL, so the RS may temporarily continue accepting it.
2. **Cross-resource cache confusion:** an introspection result is mistakenly reused for another issuer, audience, or RS, bypassing the audience constraint.

Hypothetical timeline example:

| Timestamp | At AS | At RS |
| --- | --- | --- |
| 11:00:00 | T1 active, audience `orders-api` | RS introspects, caches T1 metadata for 20 seconds |
| 11:00:05 | AS revokes T1 | RS may still have unexpired `active: true` cache |
| 11:00:10 | T1 is revoked | RS may still accept if cache policy allows and other checks pass |
| 11:00:20 | T1 remains revoked | RS must use fresh verification or invalidation, never auto-extend cache |

TTLs here are illustrative only, not general recommendations. Sound design includes:

- Cache key uses a **protected fingerprint/handle** along with issuer/AS and appropriate introspection context, never a raw token likely to be logged.
- If the AS applies different policies per introspecting RS, **partition the cache by RS/audience** or validate outputs strongly enough to avoid cross-sharing.
- Return `aud` with metadata from the trusted source; **the RS always checks audience on cached results**, never marking a token "checked for all APIs."
- Bounded TTL, not exceeding remaining token lifetime (when `exp` is present); have invalidation if business requires fast revocation.
- When the AS times out and cache is **expired**, never reuse stale metadata indefinitely.

If user or tenant permissions change continuously, caching `aud` and `scope` does not replace **dynamic business authorization checks** at request-handling time.

## 11. HTTP responses when the Audience field fails

Distinguish three causes:

| Check result | Meaning | Typical RS response |
| --- | --- | --- |
| Token `active: false`, expired, or revoked | Token is not valid | `401 Unauthorized`, `invalid_token` |
| Token `active: true` yet `aud` is not for this API or required audience metadata is missing | Token is invalid **for the current RS** | Typically `401 Unauthorized`, `invalid_token` |
| Token has right audience yet lacks scope for endpoint | Valid token yet lacks operation permission | `403 Forbidden`, `insufficient_scope` |
| Token has right audience/scope yet lacks record permission | Business authorization denies | `403` or `404` depending on policy |
| Unable to introspect due to AS timeout and no valid cache | Cannot verify token | Do not grant access; may return `503 Service Unavailable` |

Example wrong-audience token at Orders API:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

Example right-audience token lacking scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.write"
```

Avoid disclosing the actual audience of a token not belonging to the RS in public responses. Do not log raw bearer tokens or pass tokens in URLs. On infrastructure failures, log a **correlation ID** and standardized error category for investigation, never faking `active: true`.

## 12. How does Audience field in JWT differ from opaque tokens?

With a JWT access token (such as under **RFC 9068**), the `aud` claim is part of the structured payload; the RS must **verify signature, issuer, algorithm, token type/profile, and lifetime** before trusting `aud`. Merely base64url-decoding and reading the claim is not enough.

| Question | Opaque access token | JWT access token |
| --- | --- | --- |
| Can the client see the audience? | Usually **no**, because the raw token is an opaque string | Signed JWT payload is usually readable, not confidential encrypted data |
| Where does the RS get trusted `aud`? | Introspection response from authenticated AS or trusted verification mechanism | Payload with **verified signature** and issuer/profile |
| Revoking an issued token? | AS can return `active: false`; RS may lag due to cache | Offline-verifying RS does not automatically know token was revoked |
| Risk of accepting wrong-API token? | Yes if RS skips the audience field | Yes if RS skips `aud` or misverifies issuer/signature |
| Scope and resource permissions? | RS must still check | RS must still check |

The core difference is **how the RS obtains metadata**, not "JWT has audience while opaque does not." An opaque token still has audience bound at the AS even though it cannot be read from the raw string.

## 13. Practical scenario: one client calling two APIs

Suppose client `sales-portal` is permitted to read orders and invoices, yet the two APIs sit across different access boundaries.

```mermaid
sequenceDiagram
    autonumber
    participant C as sales-portal
    participant AS as Authorization Server
    participant O as orders-api
    participant B as billing-api
    C->>AS: Xin token T-orders, resource=orders
    AS-->>C: T-orders (aud=orders-api trong metadata AS)
    C->>O: GET /orders/42 + Bearer T-orders
    O->>AS: Introspect T-orders
    AS-->>O: active=true, aud=orders-api, scope=orders.read
    O->>O: Kiểm tra aud, scope, tenant/ownership
    O-->>C: 200 nếu được phép
    C->>B: GET /invoices/77 + Bearer T-orders
    B->>AS: Introspect T-orders
    AS-->>B: active=false hoặc metadata bị giới hạn theo policy
    B-->>C: 401, không cho phép sai audience
    C->>AS: Xin T-billing qua grant/resource phù hợp
    AS-->>C: T-billing (aud=billing-api)
    C->>B: GET /invoices/77 + Bearer T-billing
    B->>B: Xác minh aud, scope, quyền hóa đơn
    B-->>C: Kết quả theo chính sách
```

Depending on AS policy, when `billing-api` introspects `T-orders`, the AS may return `active: false` instead of disclosing `aud=orders-api`. What stays unchanged is that **`billing-api` must not grant access without evidence of a matching audience**.

**Note:** requesting a token for another resource must follow AS-approved grants and permissions; a client does not automatically gain a new scope/audience merely by changing the `resource` string.

## 14. Required test suite for the Audience field

| Input or scenario | Expected audience at RS | Desired outcome |
| --- | --- | --- |
| `aud="orders-api"` | `orders-api` | Passes audience check; proceeds to scope, lifetime, and permissions |
| `aud=["orders-api","reporting-api"]` | `orders-api` | Passes audience check if multi-audience is supported by policy |
| `aud="billing-api"` | `orders-api` | Rejected for audience mismatch |
| `aud="orders-api-test"` | `orders-api` | Rejected; do not use substring |
| `aud="https://orders.example.test.attacker.test/"` | `https://orders.example.test/` | Rejected; do not match URL suffix |
| `aud` missing | `orders-api` | Rejected if contract requires audience |
| `aud=[]` or `aud=""` | `orders-api` | Rejected, do not treat as wildcard |
| `aud=[123,"orders-api"]` | `orders-api` | Rejected for wrongly typed metadata |
| `active=false` despite `aud="orders-api"` | `orders-api` | Rejected because token is inactive |
| `active=true`, right `aud` yet missing scope | `orders-api` | `403 insufficient_scope` |
| `active=true`, right `aud`, right scope yet different tenant | `orders-api` | Rejected per data permissions |
| Introspection timeout, no valid cache | `orders-api` | Deny access; classify dependency error |
| Cached metadata from a different issuer | `orders-api` | Do not mix trust sources |
| Token with staging audience sent to production | Production audience | Rejected because audience/issuer does not match environment |
| AS omits `aud` for an RS not permitted to introspect | Current RS | Rejected; do not infer audience from `client_id` or scope |

Run negative tests at **both gateway and each service**, including internal call paths, to prevent cases where the gateway checks audience while a service allows direct access skipping that step. For JWTs, also verify `aud` after signature and profile-correct token type verification.

## 15. Design and operations checklist for Audience field

- AS manages the audience/resource catalog and **issues audiences only per approved grant, client, scope, and policy**.
- `resource` in a request, if supported, is only an **input**; audience in metadata is the **AS's decision**.
- Opaque tokens are randomly generated; audience metadata is stored with state and scope without exposing the raw bearer secret.
- The AS–RS contract explicitly defines **whether `aud` is present, string/array type, URI/ID mapping, and handling of wrong types**.
- Introspection callers are **authenticated and authorized**; AS does not let arbitrary RSs inspect another party's tokens.
- RS gets **expected audience from trusted configuration**, not from Host header, request body, self-asserted headers, or opaque token strings.
- Match audience by **exact full value**, never substring, suffix, or implicit wildcard.
- Multi-audience, if used, is evaluated for **risk blast radius, scopes, and per-API policies**.
- RS still checks **`active`, scope, lifetime, subject/tenant/object permissions** after audience; never treat matching audience as sufficient privilege.
- Introspection caches are bound to issuer/resource, with TTL, invalidation, and behavior when AS is unavailable.
- Revocation/expiration is enforced even when audience matches; introspection errors never become default allow.
- Audit/telemetry excludes raw tokens, `Authorization` headers, client secrets, or unnecessary full sensitive metadata.
- Negative tests cover missing/wrong/multi-valued audience, revoked tokens, missing scopes, wrong tenant, cross-environment tokens, and AS errors.

### Self-check questions

1. Why are `active: true` and `scope=orders.read` still insufficient for Orders API to accept a token?
2. Is `aud` in an RFC 7662 response required in every case? If an API needs audience and the AS does not return it, how should it be handled?
3. Distinguish `client_id=sales-portal`, `sub=user-123`, and `aud=orders-api`.
4. Why must `resource=https://orders.example.test/` sent by the client not be automatically treated as an approved audience?
5. What risks arise when a bearer token has `aud=["orders-api","billing-api"]`?
6. Why can matching `orders-api` by substring create a security vulnerability?
7. How do an AS timeout error and an introspection `active: false` case differ in the RS's decision?
8. If a JWT has `aud=orders-api` yet its signature is unverified, may the RS trust the audience?

**Key takeaway:** **The Audience field binds a token to the Resource Server intended to accept it**, not operation permissions and not client identity. For opaque access tokens, the AS issues and stores audience as metadata; the RS receives it via authenticated introspection and must match it exactly against its own identifier. Checking audience **always goes alongside** checking status, scope, lifetime, revocation, resource permissions, and cache/fail-closed policies.

**Standard reference documents:** RFC 6749 (OAuth 2.0 Authorization Framework); RFC 6750 (Bearer Token Usage); RFC 7519 (JSON Web Token); RFC 7662 (Token Introspection); RFC 7009 (Token Revocation); RFC 8707 (Resource Indicators for OAuth 2.0); RFC 8693 (OAuth 2.0 Token Exchange); RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens); RFC 9700 (OAuth 2.0 Security Best Current Practice).
