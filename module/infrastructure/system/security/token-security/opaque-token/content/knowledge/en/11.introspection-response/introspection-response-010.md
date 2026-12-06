# The aud and iss Fields

## 1. Why Are These Two Fields Important in an Introspection Response?

When using **opaque access tokens** in OAuth 2.0, a Resource Server (RS) cannot extract reliable claims from the token string itself. The RS usually sends the token to the **Authorization Server (AS)** via **token introspection** per RFC 7662 to know whether the token is still active and in what context it was issued.

Suppose a system has:

- Authorization Server: `https://auth.example.com/realms/commerce`.
- Orders API: `https://api.example.com/orders`.
- Payments API: `https://api.example.com/payments`.
- Client: `shop-web` receives an opaque access token to read orders.

A client or attacker can send **the exact same Bearer token string** to both Orders API and Payments API. If Payments API only checks `active: true` and skips checking the target API, it risks accepting a token **not intended for it**. If an API does not verify a trusted AS/issuer, it can also accept token status from **the wrong trust domain or wrong tenant**.

Two fields in the introspection response express those boundaries:

- **`aud` — audience:** For **which Resource Server or set of recipients** was the token issued?
- **`iss` — issuer:** **Who is the token issuer**, according to the issuer identifier agreed upon by the system?

**Core point:** `active: true` means the token is active per the AS's decision, **not automatically** proving the token was issued for the current RS. When AS and RS use `aud`/`iss` in their contract, the RS must verify them **before creating a successful authentication**. Afterward, the RS still checks scope and data permissions.

This lesson belongs to the **Introspection response** chapter of module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. It focuses on the meaning, data types, trust boundaries, and usage of **`aud`, `iss`** when verifying opaque tokens via introspection, while connecting to JWT, scope, expiration, revocation, caching, and resilience.

## 2. How Does RFC 7662 Define `aud` and `iss`?

RFC 7662 specifies the introspection response format. An example:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com/realms/commerce",
  "aud": [
    "https://api.example.com/orders"
  ],
  "client_id": "shop-web",
  "sub": "customer-42",
  "scope": "orders.read",
  "token_type": "Bearer",
  "iat": 1893455100,
  "exp": 1893456000
}
~~~

The details in the example are **illustrative metadata**, not real tokens or account details. `iat` and `exp` are Unix timestamps in **seconds**, if the AS returns these fields.

| Field | Type per RFC 7662 | Required per RFC 7662? | Meaning for RS |
| --- | --- | --- | --- |
| **`active`** | Boolean | **Yes**, in a successful introspection response | Whether the AS considers the token active |
| **`aud`** | String or list of strings | **No** | Audiences the token is intended for |
| **`iss`** | String | **No** | Issuer identifier of the token |
| `scope` | Space-separated scope string | No | Granted permissions |
| `client_id` | String | No | Client that received the token |
| `sub` | String | No | Subject per grant/token context |
| `exp`, `iat`, `nbf` | Number, in Unix time | No | Expiration, issuance time, and valid-from time |
| `token_type` | String | No | Token type provided by AS |

RFC 7662 uses definitions of `aud` and `iss` related to JWT (RFC 7519), yet **an introspection response is JSON returned by the AS**, not proof that the opaque string itself contains a JWT. Do not attempt to `Base64url-decode` an opaque token to infer these two fields.

**Distinguishing standard from system contract:**

- By **RFC 7662 standard**, `aud` and `iss` **are optional fields**.
- In the **AS–RS contract**, they **can be made mandatory** to prevent accepting tokens with the wrong audience/issuer.
- Some AS implementations omit `aud`/`iss` because they bind tokens to the authorized introspection caller, or rely on issuer identity from trusted configuration. That approach is only safe if **designed, documented, and tested**, not a general assumption for all ASs.

If the token does not exist, has expired, was revoked, or the AS is not permitted to disclose status to the caller, a valid response can simply be:

~~~json
{"active": false}
~~~

**HTTP 200 with `{"active": false}` does not mean the token is valid.** Successfully processing an introspection request differs from concluding the token is accepted.

## 3. `aud`: Which API Is the Token Intended For?

**Audience** is the identifier of the recipient permitted to use the token. For access tokens, audience usually represents a **Resource Server** or a group of resources defined in AS policy. The identifier can be a URI or a string agreed by AS/RS; it is **not necessarily a browser-opened URL** or a specific HTTP endpoint path.

Example:

~~~text
Orders API:
  expected_audience = "https://api.example.com/orders"
Payments API:
  expected_audience = "https://api.example.com/payments"
~~~

If the AS issues:

~~~json
{
  "active": true,
  "aud": "https://api.example.com/orders",
  "scope": "orders.read"
}
~~~

Orders API can pass **the audience check**. Payments API **must not** treat that token as intended for Payments, even if it trusts the same issuing AS and the token has `active: true`.

### 3.1. Is `aud` a string or an array?

In an introspection response, the AS may use a single string:

~~~json
{"active": true, "aud": "https://api.example.com/orders"}
~~~

Or a list of strings:

~~~json
{
  "active": true,
  "aud": [
    "https://api.example.com/orders",
    "https://api.example.com/reports"
  ]
}
~~~

The RS must support the shapes **committed to by the AS**. Distinguish:

- `"aud": "..."`: single audience.
- `"aud": ["...", "..."]`: list of audiences.
- `"aud": null`, `"aud": 123`, or `"aud": {"value": "..."}`: **wrong type** for a contract based on RFC 7662, must not coerce types to let through.
- **Missing `aud`**: must be handled per predetermined missing-field rule; never guess audience from scope.

A multi-audience token widens its scope of usage. When unnecessary, **a dedicated token per RS** usually reduces the risk of a leaked token being used across services. Even if `aud` contains multiple elements, each API must still check its **own scope** and data permissions.

### 3.2. Comparing audience by registered identifier

The safe rule is **exact matching of the audience identifier**, not approximate comparison:

~~~text
expected = "https://api.example.com/orders"
actual   = "https://api.example.com/orders-admin"

actual.startsWith(expected)   # true nhưng KHÔNG chứng minh đúng audience
actual == expected            # false, phải từ chối nếu contract yêu cầu exact match
~~~

Common mistakes:

- Checking only part of the hostname and allowing all APIs on the same domain.
- Stripping paths or queries, adding/removing trailing `/`, or lowercasing arbitrarily without a registered canonical rule.
- Trusting an `X-Audience` header sent by the client or a `resource` value in the current request.
- Treating scope `orders.read` as proof the token is intended for Orders API.
- Seeing a prefix resembling an API identifier in the token and skipping introspection.

**Recommendation:** AS and RS agree on a **stable identifier and perform exact matching**. An audience URI is not automatically equivalent to another URL merely because DNS points to the same server.

### 3.3. Audience is bound at token issuance

The AS should determine audience when **issuing the access token**, not taking a request from the RS after issuance to widen scope retroactively.

RFC 8707 defines **Resource Indicators for OAuth 2.0**: a client can request a token for a resource via the `resource` parameter if the AS supports it.

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders.read&resource=https%3A%2F%2Fapi.example.com%2Forders
~~~

The AS checks client identity, allowed grant, granted scope, and valid target resource before issuing the audience-bound token. **The `resource` requested by the client does not prove it was granted by the AS**. With opaque reference tokens, the granted audience usually resides in the token state record at the AS.

## 4. `iss`: Who Is the Token Issuance Source?

**Issuer** identifies the party that issued the token. For example:

~~~text
trusted_issuer = "https://auth.example.com/realms/commerce"
~~~

An introspection response may return:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com/realms/commerce",
  "aud": "https://api.example.com/orders"
}
~~~

In systems trusting multiple Authorization Servers, checking `iss` helps prevent **accepting tokens from another issuer/tenant** outside allowed configuration.

**Issuer identifier differs from the introspection endpoint URL.** For example:

~~~text
Issuer identifier:
  https://auth.example.com/realms/commerce

Introspection endpoint:
  https://auth.example.com/realms/commerce/protocol/openid-connect/token/introspect
~~~

The two strings are not identical yet can belong to the same Authorization Server. **Do not** check `iss` by comparing it to the entire introspection URL unless the system explicitly registers both strings identically.

### 4.1. Issuer configuration source must be trusted

The RS's expected issuer must come from **trusted configuration** or safely discovered and verified metadata. If using **RFC 8414 — OAuth 2.0 Authorization Server Metadata**, the issuer is published in the `issuer` metadata field and the introspection endpoint can be published separately.

Simplified metadata example:

~~~json
{
  "issuer": "https://auth.example.com/realms/commerce",
  "token_endpoint": "https://auth.example.com/realms/commerce/oauth2/token",
  "introspection_endpoint": "https://auth.example.com/realms/commerce/oauth2/introspect"
}
~~~

The example only illustrates the relationship among fields, not claiming every AS uses those paths. When using discovery, the RS must verify the metadata source, TLS, and **exact configured issuer identifier**, never trusting arbitrary metadata documents pointed to by unauthenticated input.

### 4.2. Having `iss` does not replace trusting the right endpoint

A JSON response containing `"iss":"https://auth.example.com/realms/commerce"` **is not by itself trustworthy evidence**. An attacker can forge JSON containing that string if the RS calls the wrong endpoint or trusts client-sent data.

Proper sequence:

1. The RS has chosen **the right trusted AS/introspection endpoint** from configuration.
2. The RS establishes a **verified TLS channel** and authenticates/authorizes the introspection caller per AS requirements.
3. The RS receives and processes the introspection response from the trusted channel.
4. If the contract requires `iss`, the RS checks that value by **exact comparison** against the expected issuer.
5. The RS checks audience, expiration, scope, and business permissions.

Do not use an `iss` stuffed by the client into an opaque token, body, or header as grounds to switch target AS. An opaque token has no unverified claim trustworthy enough to steer the introspection address.

### 4.3. `iss` is neither `sub` nor `client_id`

| Field | Content | Should not infer |
| --- | --- | --- |
| `iss` | Issuing AS | Not a user ID or application ID |
| `sub` | Subject of access permission, if present | Not the AS identity |
| `client_id` | Client issued the token | Not the Resource Server/audience |
| `aud` | Intended Resource Server receiving the token | Not the OAuth client identifier |

With the `client_credentials` grant, `sub` may not denote an end user. Yet `iss` must still match the trusted AS, and `aud` must match the RS receiving the token.

## 5. Two Trust Axes: Issuer and Audience

When both fields are used together, the RS needs to verify **right issuance source** and **right recipient**:

~~~mermaid
flowchart TD
    R[Resource Server nhận opaque Bearer token] --> I[Introspect qua AS endpoint được cấu hình tin cậy]
    I --> A{active là true?}
    A -->|Không| D401[401: Token không hợp lệ]
    A -->|Có| ISS{Issuer phù hợp?}
    ISS -->|Không| D401
    ISS -->|Có| AUD{Audience chứa RS hiện tại?}
    AUD -->|Không| D401
    AUD -->|Có| EXP{Thời hạn và ràng buộc token đạt?}
    EXP -->|Không| D401
    EXP -->|Có| S{Có required scope?}
    S -->|Không| D403[403: Thiếu scope]
    S -->|Có| ACL{Quyền trên dữ liệu?}
    ACL -->|Không| D403
    ACL -->|Có| OK[Cho phép xử lý request]
~~~

If the RS trusts multiple issuers, the `(iss, aud)` pair can be part of **routing and token acceptance policy**, yet the issuer identity must bind to a verified endpoint, never extracted from an opaque token string to guess the connection target.

Example:

| Verified metadata | Orders API accepts? | Reason |
| --- | --- | --- |
| `iss=commerce`, `aud=orders`, `active=true` | Potentially, if right expected issuer/audience and sufficient scope | Both axes match |
| `iss=commerce`, `aud=payments`, `active=true` | **No** | Token for another API |
| `iss=partner`, `aud=orders`, `active=true` | **No**, if partner is not trusted in this context | Wrong issuer |
| `iss=commerce`, `aud=orders`, `active=false` | **No** | Token inactive |
| `iss=commerce`, `aud=orders`, missing `orders.read` | Insufficient permission for GET Orders | Missing scope despite right source/target |

Short names `commerce`, `partner`, and `orders` in the table are shorthand for **full configured identifiers**, never use approximate matching in implementation.

## 6. Over Which Protocol Does Introspection Occur?

The RS usually sends an HTTP POST to the trusted introspection endpoint:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
~~~

**Important security requirements:**

- Use **HTTPS/TLS**; the RS must authenticate and trust the exact target AS.
- The AS authenticates and authorizes the Resource Server/caller checking tokens. The RS's introspection credentials **serve a different role** from the `client_id` of the token received by the OAuth client.
- `token_type_hint` is an optional hint, having **no** verification value for audience, issuer, or status.
- RFC 7662 **does not specify mandatory introspection request parameters named `aud` or `iss`** for callers to fill in. A product may define custom extensions, yet requires an explicit contract and verification policy.
- Never forward tokens to an arbitrary endpoint supplied by the client; that risks both **leaking Bearer tokens** and creating **SSRF**.

An illustrative response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com/realms/commerce",
  "scope": "orders.read",
  "sub": "customer-42",
  "client_id": "shop-web",
  "exp": 1893456000
}
~~~

The `Cache-Control: no-store` header in the example represents a policy preventing unintended HTTP caching. If the RS caches **verified results** at the application layer, it needs separate policies on TTL, access scope, and revocation latency, never treating responses as infinitely cacheable.

**AS protects metadata:** An RS should not retrieve `sub`, `scope`, or `aud` of a token intended for another RS if unauthorized. The AS may reject callers or withhold status/metadata under its introspection endpoint protection contract.

## 7. Checking `aud`/`iss` Before Creating Authentication

The following pseudocode describes token acceptance at the Orders API. Suppose the AS and RS agreed the response must contain both `aud` and `iss`:

~~~text
EXPECTED_ISSUER = "https://auth.example.com/realms/commerce"
EXPECTED_AUDIENCE = "https://api.example.com/orders"
REQUIRED_SCOPE = "orders.read"

function authenticate_opaque_token(token, request):
    if missing_or_malformed_bearer_token(token):
        return unauthenticated("invalid_token")

    result = introspect_via_trusted_endpoint_or_valid_cache(token)
    if result is TIMEOUT_OR_NETWORK_OR_PROTOCOL_ERROR:
        return verification_unavailable()   # không fail open

    if result.active is not Boolean true:
        return unauthenticated("invalid_token")

    if result.iss is not a string:
        return unauthenticated("missing_or_malformed_issuer")
    if result.iss != EXPECTED_ISSUER:
        return unauthenticated("wrong_issuer")

    audiences = normalize_audience(result.aud)
    if audiences is INVALID:
        return unauthenticated("missing_or_malformed_audience")
    if EXPECTED_AUDIENCE not in audiences:
        return unauthenticated("wrong_audience")

    if not time_and_sender_constraints_pass(result, request):
        return unauthenticated("invalid_token")

    principal = map_trusted_user_or_client(result)
    authorities = parse_granted_scopes(result.scope)
    authentication = create_authentication(principal, authorities)

    # Tiếp tục ở tầng phân quyền, không phải xác thực token:
    if REQUIRED_SCOPE not in authorities:
        return forbidden("insufficient_scope")
    if not principal_may_read_order(principal, request.order_id):
        return forbidden("business_policy_denied")
    return handle_business_request(authentication)
~~~

The snippet above is **pseudocode**; in a real framework, scope checking usually uses authorities mapped from scopes, such as `SCOPE_orders.read`. The `normalize_audience` function must accept strings/lists of strings matching the contract, without arbitrarily converting objects or numbers to strings.

The key point is **never creating a successful Authentication before verifying mandatory token acceptance conditions**. If `aud`/`iss` is missing or wrong, the RS must not fall back to "`active=true` so trust it" unless another binding mechanism has been previously validated.

## 8. What If the AS Does Not Return `aud` or `iss`?

Because both fields are **optional per RFC 7662**, this is an integration scenario that can certainly occur:

~~~json
{
  "active": true,
  "client_id": "shop-web",
  "scope": "orders.read",
  "exp": 1893456000
}
~~~

**Do not automatically consider the response non-compliant** just for missing both fields. It can still be a valid RFC introspection response. However, it may be **insufficient for the RS's own security policy**.

### 8.1. When `aud` is missing

Safe options:

1. **Preferred:** update AS config/contract to return `aud` and have RS match expected audience.
2. **Audience-aware introspection:** the AS authenticates the querying RS's identity and **commits to returning `active: true` only if the token was issued for that exact RS**. The RS can rely on that guarantee **only if documented as a contract, tested cross-API, and operated properly**.
3. Without metadata or equivalent guarantee, **do not accept the token** for endpoints requiring audience binding.

**RFC 7662 does not mandate that the AS check the RS caller's audience to decide `active`.** Therefore, never rely on an assumption not guaranteed by the AS.

### 8.2. When `iss` is missing

Safe options:

1. If RS policy **mandates receiving `iss` in the response**, reject the token or report an integration error when missing.
2. If the RS is configured to use **a single trusted AS**, the introspection endpoint is tightly bound to the issuer and the AS guarantees it only validates tokens issued by that issuer, the RS can use **the verified AS context** as the basis for token origin without `iss` in every response.
3. With multiple issuers/tenants, explicit routing and corresponding origin guarantees are required; never assume issuer can be determined from an opaque token by parsing the string yourself.

**Do not use `client_id` or `sub` to guess `iss`.** The same client or subject identifier can exist across multiple issuers; identical value pairs do not create a trust boundary.

### 8.3. Missing-field policy must be written into the contract

| Situation | Mandatory per RFC 7662? | How RS handles |
| --- | --- | --- |
| Missing `active` or wrong type for `active` | Fails successful response format | Do not accept |
| Missing `aud` | **Allowed per RFC** | Enforce AS-guaranteed caller-bound audience or reject per policy |
| Missing `iss` | **Allowed per RFC** | Use guaranteed issuer binding to trusted AS or reject per policy |
| `aud` is number/object or `iss` is not string | Invalid metadata type | Do not accept if field is needed for policy |
| Right `aud` but wrong `iss` | Response metadata contradicts policy | Reject |
| Right `iss` but wrong `aud` | Token issued by right AS yet wrong RS | Reject |

**Principle:** Without sufficient trusted proof, the RS should not grant access, even if the RFC itself does not mandate the metadata the RS wishes to use.

## 9. Multiple Issuers, Multiple Tenants, and Secure Routing

An organization might have:

~~~text
Commerce issuer:
  https://auth.example.com/realms/commerce
  Orders audience:
    https://api.example.com/commerce/orders

Partner issuer:
  https://partners.example.com/oauth
  Partner Orders audience:
    https://api.example.com/partners/orders
~~~

An API serving multiple tenants must define **which issuer is trusted for each context**. Never query arbitrary AS instances to "try seeing where this token is valid", because:

- It can leak issuer A's Bearer token to issuer B.
- Trust data of one tenant can be mixed with another tenant.
- Outages or misbehavior of one AS can impact token verification in another domain.
- Cached results can be reused cross-issuer.

### Partitioning example

~~~mermaid
flowchart LR
    R[Resource Server] --> T{Tenant/context đã xác minh}
    T -->|Commerce| C[Trusted AS Commerce + expected issuer]
    T -->|Partner| P[Trusted AS Partner + expected issuer]
    C --> CV[Introspection + issuer/audience policy]
    P --> PV[Introspection + issuer/audience policy]
    CV --> AUTH[Chỉ tạo authentication nếu đúng context]
    PV --> AUTH
~~~

In the diagram, tenant/context must come from a **trusted deterministic mechanism**: route configuration, controlled domain with verified tenant mapping, or an audited authentication channel. Never let an unauthenticated `X-Issuer` header control the introspection URL.

The `iss` field in the response can serve as an **additional cross-check**, yet it does not replace picking and calling the right trusted AS from the start.

## 10. Audience-Aware Introspection on the AS Side

An AS can check the **RS caller** before returning token status. For example:

~~~text
function introspect(token, authenticated_caller):
    require caller_has_introspection_permission(authenticated_caller)

    record = find_token_securely(token)
    if record does not exist or expired or revoked:
        return {"active": false}

    caller_audience = registered_audience_for(authenticated_caller)
    if caller_audience not in record.audiences:
        return {"active": false}   # chính sách AS minh họa

    return {
        "active": true,
        "iss": record.issuer,
        "aud": record.audiences,
        "scope": serialize_scope(record.granted_scopes),
        "exp": record.expiry
    }
~~~

**This is an implementation policy, not mandatory RFC 7662 behavior.** An AS can also return enough metadata for the RS to check `aud` itself, provided the introspection caller is authenticated and authorized to receive that data.

Advantages of filtering by RS caller:

- Limits exposing status and metadata of tokens belonging to other APIs.
- Reduces risk of an RS omitting `aud` and accepting cross-API tokens, when strongly guaranteed and properly implemented by the AS.
- Can enforce tenant/issuer rules at the same level as RS registration.

Limitations:

- The `active` decision depends on **caller identity**, so caches cannot treat one RS's response as global.
- Misconfiguring an RS's audience at the AS can cause false acceptances or false rejections.
- The AS becomes a dependency for availability and consistency of token status.

**Defense-in-depth design:** the AS filters metadata/tokens by caller permissions; the RS still matches `aud`/`iss` when those fields are returned and policy requires. Cases where the AS omits metadata due to a caller-bound contract must be tested accurately.

## 11. Caching: Never Mix Tokens Across Issuers and Audiences

The RS can cache introspection results briefly to reduce latency, yet an `active: true` result **is not an immutable permanent truth**: a token can expire or be revoked.

### 11.1. Cache key must reflect trust context

**Unsafe** cache example:

~~~text
shared_cache[raw_token] = {
    "active": true,
    "scope": "orders.read"
}
~~~

If multiple APIs or tenants share a cache, Payments API might receive a token result already verified for Orders API without the right context.

A safer design:

~~~text
key = (
    configured_issuer_id,
    introspection_caller_identity,
    expected_audience,
    HMAC_SHA256(local_cache_secret, raw_token)
)
value = validated_introspection_metadata
~~~

HMAC in the cache key is an **illustrative choice**, not an OAuth requirement. It helps avoid placing raw tokens in keys that might appear in logs/metrics, yet both the HMAC key and cache must still be protected. **Never cache unverified tokens as `active:true`** just because their prefix or length resembles a real token.

### 11.2. TTL must not exceed token expiration

Suppose RS policy:

~~~text
max_positive_cache_ttl = 25 seconds
clock_safety_margin = 2 seconds

if exp is provided:
    ttl = max(0, min(
        max_positive_cache_ttl,
        exp - current_unix_time - clock_safety_margin
    ))
else:
    ttl = policy_defined_short_ttl_or_zero
~~~

If the token has 11 seconds left before `exp`, TTL per the example is at most **9 seconds**. These numbers are **illustrative parameters**, not RFC 7662 mandatory TTLs.

Remaining rules:

- Only use cache that is **within TTL** and matches issuer, audience, and RS caller.
- If the AS changes token status to revoked, an RS with positive caching may continue accepting until TTL expires; the system must define **maximum revocation latency**.
- If the AS omits `exp`, the RS needs a reliable TTL contract; it may choose not to cache.
- `active: false` can be cached very briefly per policy, considering sync delay; **never cache timeouts/5xx as invalid tokens**.
- Never extend expired cache when the AS loses connectivity.
- Introspection results may contain private data; restrict read permissions and cache retention duration.

## 12. Expiration, Revocation, and Permission Changes Do Not Replace `aud`/`iss`

**Issuer** and **audience** are usually fixed when issuing an access token. Meanwhile, `active` status can change because:

- The token expires.
- The AS or authorized client revokes the token per policy (RFC 7009).
- The grant, client, or associated account is no longer eligible.
- Access policies change and the AS applies appropriate invalidation.

~~~mermaid
stateDiagram-v2
    [*] --> Active: AS phát hành token với iss và aud
    Active --> Expired: Đạt exp
    Active --> Revoked: Thu hồi
    Active --> Disabled: Grant/client không còn hiệu lực
    Expired --> [*]
    Revoked --> [*]
    Disabled --> [*]
~~~

When a token is inactive, the introspection result need not disclose `aud`/`iss`. Even when the token is `active:true`, the RS must still check the right issuer/audience; **validity in time and status does not grant permission to use it at another API**.

If an enterprise wants a token for Orders to work for Payments, it should not silently patch the issued token's `aud` to a wider audience. Instead, issue a **new token** under an appropriate grant/consent/policy or use a well-designed token exchange mechanism, and handle revoking the old token when needed. Altering audience without governing cache/permissions can make a token usable where the client was never authorized.

## 13. When Introspection Fails: Distinguish from Wrong Audience/Issuer Tokens

Not every non-HTTP 200 response means the token is invalid. The RS must distinguish:

| Outcome | Conclusion | Usually appropriate RS behavior |
| --- | --- | --- |
| HTTP 200, `active: true`, right `iss` and `aud`, sufficient scope | Token passes checked conditions | Continue data authorization |
| HTTP 200, `active: false` | Token inactive / status not disclosed | Reject token, typically 401 |
| HTTP 200, `active: true` yet wrong `aud` | Token not intended for this RS | Typically 401 / `invalid_token` |
| HTTP 200, `active: true` yet wrong `iss` | Wrong issuer/trust domain per contract | Reject token |
| HTTP 200, response missing policy-required `aud`/`iss` | Insufficient acceptance proof | Fail closed; log integration error |
| HTTP 200, valid token yet missing scope | Token verified, lacks operation permission | Typically 403 / `insufficient_scope` |
| AS returns 401 due to wrong RS introspection credentials | RS failed to authenticate with AS | Do not conclude token invalid; report config/infra error |
| AS timeout, TLS error, 5xx, or protocol-malformed response | Cannot verify | **Fail closed**; may return infra error like 503 |
| AS error yet RS has valid, right-context, unexpired cache | Previously checked decision exists | May use per policy, continue checking expiration/scope/ACL |

**Fail closed** means **do not grant access when verification fails and no valid unexpired cache exists**. Never:

- Skip `aud`/`iss` when the AS loses network.
- Trust a token with an "expected issuer" prefix.
- Query an arbitrary AS suggested by an opaque token.
- Treat DNS/5xx errors as `active:true`.
- Use cache from another issuer/RS or already expired.

To increase resilience: the AS needs HA, consistent Token Store, timeouts, bounded retries, connection pooling, circuit breakers, and monitoring. On verification errors, RS responses can distinguish **invalid token** from **introspection infra unavailable** so clients do not refresh tokens pointlessly and operations receive accurate alerts.

## 14. Spring Security Resource Server Integration Example

With Spring Security, a Resource Server can use **opaque token introspection** to build an authentication from metadata returned by the AS. Illustrative `application.yml` configuration:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: ${ORDERS_INTROSPECTION_CLIENT_ID}
          client-secret: ${ORDERS_INTROSPECTION_CLIENT_SECRET}
~~~

Introspection credentials belong to the RS backend; they must come from a secret manager/secure config, **never put into browsers or source repositories**. If the AS requires mTLS, private-key JWT, or another mechanism, configure the introspector/HTTP client accordingly.

Endpoints can require scopes using a `SecurityFilterChain`:

~~~java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()));
    return http.build();
}
~~~

**Scope configuration does not guarantee `aud`/`iss` have been checked.** Those fields must be verified before treating the token as a valid authentication, for instance via a wrapper around a trusted `OpaqueTokenIntrospector`:

~~~text
function validate_introspection_result(token):
    principal = trusted_delegate_introspector.introspect(token)

    issuer = principal.attributes["iss"]
    audience = principal.attributes["aud"]

    if issuer is missing/malformed or issuer != EXPECTED_ISSUER:
        throw InvalidBearerTokenException("invalid_token")

    aud_set = normalize_audience(audience)
    if aud_set is INVALID or EXPECTED_ORDERS_AUDIENCE not in aud_set:
        throw InvalidBearerTokenException("invalid_token")

    if principal violates exp/nbf or sender constraints:
        throw InvalidBearerTokenException("invalid_token")

    return principal  # Chỉ ánh xạ scope đáng tin cậy thành authorities
~~~

This is **directional pseudocode**, not compilable Java. In a real system:

- The validation layer must run on **every request requiring a token** before authentication is accepted.
- If a response omits `iss`/`aud` because the AS contract binds origin/caller another way, implement **that exact contract**, never silently dropping the check.
- `aud` data can be a string or an array; handle type, exact match, and multi-audience lists accurately.
- The framework may auto-map scopes into authorities like `SCOPE_orders.read`, yet **does not automatically know every custom audience/issuer constraint of the application**.
- The service layer must still check specific order ownership/tenant permissions. `SCOPE_orders.read` does not grant permission to read every order.

## 15. Comparison with `aud`/`iss` in JWT Access Tokens

Opaque tokens and JWT access tokens can share **the same audience/issuer semantics**, yet how trusted data is obtained differs.

| Aspect | Opaque access token | Signed JWT access token |
| --- | --- | --- |
| Obtaining `aud`/`iss` | From trusted introspection response or equivalent binding contract | From payload **after** verifying signature and claims |
| Trust source | Authenticated AS/introspection endpoint and configured AS identifier | Trusted signing keys, allowed algorithms, configured issuer and audience |
| Reading metadata from token | RS does not need to understand token string | JWT JWS payload is usually readable yet untrusted before verification |
| Early revocation | AS reflects status via introspection, subject to cache limits | Offline-checked JWTs need a separate mechanism to learn of revocation before `exp` |
| Availability | Depends on online AS or unexpired cache | Can verify offline when keys and policy suffice |

Example JWT JWS payload:

~~~json
{
  "iss": "https://auth.example.com/realms/commerce",
  "aud": "https://api.example.com/orders",
  "scope": "orders.read",
  "exp": 1893456000
}
~~~

**Do not merely Base64url-decode to trust a JWT.** Signature and claims must be verified per standard and policy, avoiding tokens from other issuers or audiences. With opaque tokens, **never assume having dots like a JWT means you can switch to a JWT parser** if the token contract does not specify it.

JWTs **can also be introspected** in some architectures. Choosing a verification format does not change the principle: an API only accepts tokens issued **by a trusted source** and **for that specific API**.

## 16. Case Study: Commerce and Partner Using the Same Orders API

Suppose an Orders API serves two isolated contexts:

| Context | Trusted Issuer | Allowed Audience | Scope |
| --- | --- | --- | --- |
| Commerce | `https://auth.example.com/realms/commerce` | `https://api.example.com/commerce/orders` | `orders.read` |
| Partner | `https://partners.example.com/oauth` | `https://api.example.com/partners/orders` | `orders.read` with partner rules |

### Scenario A — Token has right issuer yet wrong audience

Commerce AS issues unexpired token `T1` with audience Commerce Orders. A client uses `T1` to call the Partner Orders endpoint. Introspection may return `active:true`, yet the RS **rejects** because `aud` does not match the Partner audience.

### Scenario B — Token has right audience text yet untrusted issuer

Partner AS or a test AS returns `active:true` with `aud=Commerce Orders`. If the request belongs to the Commerce route, the API must reject because **the issuer/verification source is not on the trusted list for this route**, even if `aud` happens to match.

### Scenario C — Introspection omits `iss`

Commerce AS does not return `iss`, yet operations prove and record in contract that Commerce's dedicated trusted endpoint only validates tokens belonging to the Commerce issuer, without delegating or federating tokens from other issuers. If the RS verifies the exact endpoint and does not support cross-tenants, policy may accept **endpoint-bound issuer assurance** in place of the `iss` claim; mistakenly sent Partner tokens must still be tested.

Without such a commitment, **never infer issuer from `client_id`** or token text.

### Scenario D — Valid token yet AS unavailable

The RS receives no introspection response and has no valid cache matching issuer/audience. The API **must not** self-issue authentication. Instead, return a configured infrastructure error, log the incident, and fail closed.

## 17. Test Matrix for `aud` and `iss`

| Case | Verified input | Expected result |
| --- | --- | --- |
| Valid token matching both fields | `active:true`, right `aud`, right `iss` | Passes token check, continues to scope/ACL |
| Wrong audience, right issuer | `active:true`, `aud=Payments` | Orders RS rejects |
| Right audience, wrong issuer | `active:true`, `iss=Partner` | Commerce RS rejects |
| Inactive token | `active:false`, other fields present or absent | RS rejects |
| String audience | `aud="https://api.example.com/orders"` | Exact match succeeds |
| Array audience | `aud=["orders","reports"]` per registered IDs | Verify membership of exact identifier |
| Array audience lacking required value | `aud=["payments"]` | Reject |
| Missing audience when required by contract | No `aud` | Do not accept, unless validated caller-bound guarantee |
| Missing issuer when required by contract | No `iss` | Do not accept, unless validated endpoint-bound guarantee |
| Wrongly typed `aud` | Number, object, or null | Reject when audience required |
| Wrongly typed `iss` | Array, object, or null | Reject when issuer required |
| Audience shares only prefix | `.../orders-admin` | Does not match `.../orders` |
| Issuer shares only domain | `.../realms/other` | Does not match `.../realms/commerce` |
| Right scope yet wrong audience | `orders.read` + Payments aud | Reject because token is for wrong API |
| Right audience yet insufficient scope | `orders.write` on GET requiring `orders.read` | Reject action, typically 403 |
| RS introspection caller wrong credentials | HTTP 401 from AS | Verification/config error; do not grant access |
| AS timeout, no cache | Network error | Fail closed, possibly 503 |
| Cache has token with same text yet different issuer | Different issuer cache context | Do not share cache |
| Valid cache yet `exp` passed | Expired despite wrong TTL | Do not accept |
| AS revokes token, cache TTL expired | Introspection `active:false` | Reject |
| AS revokes token, cache within TTL | Already verified positive cache | Use only within TTL/revocation limit per policy |
| Introspection response has fake `iss` from untrusted endpoint | JSON matches text yet source untrusted | Do not accept |
| Opaque token contains JWT-like characters | String has dots | Do not auto-decode/verify as JWT unless contract specifies |

**Testing priorities**: `active:true` tokens with wrong `aud`, wrong `iss`, missing fields, wrongly typed fields, tenant mix-ups, cross-caching, and AS disconnects. These are the cases where an API might think "introspection succeeded" yet still accept the wrong token.

## 18. Production Implementation Checklist

1. **Issuer identifier:** Has the RS defined trusted issuers and verified configuration/metadata sources clearly?
2. **Audience identifier:** Does each API have a canonical audience, matched exactly without relying on prefixes/domains?
3. **Trusted endpoint:** Is the introspection URL statically configured/safely discovered over TLS, never taken from tokens or unauthenticated requests?
4. **RFC 7662 contract:** Is it documented that `active` is mandatory by standard, while `aud`/`iss` are optional by standard yet can be mandatory in RS policy?
5. **Missing metadata:** If the AS omits `aud`/`iss`, is there a genuinely tested audience-aware/endpoint-bound guarantee or does the RS reject?
6. **Data types:** Does the parser accept string/array for `aud`, string for `iss`, and reject inappropriate types?
7. **Check order:** Does the RS create authentication only after the token is active, right issuer, right audience, and valid expiration/constraints?
8. **Scope and ACL:** Does the endpoint check required scope and record-level permissions **after** accepting the token?
9. **Multi-tenant:** Is issuer/AS routed based on trusted context, without fanning out tokens to unrelated ASs?
10. **Introspection authorization:** Does the AS authenticate RS callers and restrict returned metadata to authorized parties?
11. **Caching:** Do keys distinguish issuer, audience, RS caller; is TTL capped by `exp` with bounded revocation latency?
12. **Fail closed:** Are timeouts, 5xx, TLS errors, or wrong introspection credentials handled as verification/infra errors, never turning into `active:true`?
13. **Data protection:** Do logs/traces mask Bearer tokens, introspection credentials, and sensitive metadata?
14. **Operational testing:** Is there a matrix covering wrong issuer/wrong audience, missing fields, revoked/expired, multi-audience, multi-tenant, caching, and AS outages?

**Conclusion:** In an opaque access token introspection response, `aud` answers **"which Resource Server was the token issued for?"**, and `iss` answers **"which source issued the token?"**. Both fields are **optional per RFC 7662**, yet when origin and target must be guaranteed to prevent token substitution, the system must verify them or apply **an equivalent, trusted, and tested binding**. `active:true` is only one step of the decision; **scope, expiration, revocation, and business permissions** must still be enforced.

## Standards References

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): response format, `active`, `aud`, `iss`, and endpoint protection.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): definitions of `aud` and `iss` claims referenced by RFC 7662.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): AS/RS roles, issuance, and scope.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer token handling and `invalid_token`/`insufficient_scope` errors.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): issuer identifier and endpoint metadata.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): requesting and binding target resources.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): audience and issuer in JWT access tokens for comparison with opaque tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth 2.0 security practices.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): how a Resource Server uses introspection and creates authentication.
