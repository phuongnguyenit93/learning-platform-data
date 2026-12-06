# Submitting Tokens for Inspection

**Token introspection** is a mechanism allowing an authorized component, usually a **Resource Server (API)**, to send a token to the **Authorization Server (AS)** to ask whether the token is still valid and obtain the metadata needed to decide access permissions. RFC 7662 standardizes an introspection endpoint that accepts **HTTP POST** and returns JSON containing the `active` field.

When a system uses **opaque access tokens**, the API typically cannot decode the token string itself to know `scope`, `audience`, expiration, or revocation status. Instead of guessing the meaning of the token string, the Resource Server sends it to a system-trusted introspection endpoint, authenticates itself to the AS, and then **checks both the token status and the permissions applicable to the request**.

This is a sensitive security operation. Sending a token to the wrong place can leak a bearer credential; mistaking HTTP `200` for "token is valid" can lead to granting access erroneously; caching an `active: true` result for too long can delay revocation. This article presents the full workflow from when the API receives an access token, builds the introspection request, interprets the result, to error handling, caching, and resilient design.

## 1. Why must the token be sent to the Authorization Server?

Suppose a client has a token:

```text
opaque-access-token = "mD-1r0A_j3OrN...<chuoi-ngau-nhien>"
```

This string is only a **secret reference** to state managed by the AS, not a JSON payload that the Resource Server can read directly. Typically, the API cannot know from the token string:

- Whether the token was issued by a trusted AS.
- Whether the token has expired or been revoked.
- Which API (`aud`/resource) the token is intended for.
- Which permissions (`scope`) the token was granted.
- Which client, subject, grant, or constraints the token is bound to.

The AS can store an internal record associating the token with metadata and policies. **Introspection** is the standard contract allowing an authorized Resource Server to query the needed state/metadata without requiring both sides to share a token database.

**Note:** introspection is not only for opaque tokens. RFC 7662 can be applied to token types supported by the Authorization Server, including a JWT. However, with self-contained JWT access tokens, the API typically has the capability to verify signatures/claims locally; with opaque access tokens, introspection or an equivalent lookup source usually plays the primary role.

### Components and communication path

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Resource Server / Orders API
    participant A as Authorization Server
    participant S as Token Store / Grant Store
    C->>R: GET /orders, Authorization: Bearer AT1
    R->>R: Trích xuất AT1 và xác định policy endpoint
    R->>A: POST /introspect, token=AT1 (xác thực API)
    A->>A: Xác thực/phân quyền bên gọi introspection
    A->>S: Tra cứu token + trạng thái grant + hạn dùng
    S-->>A: Trạng thái, scope, audience, subject...
    A-->>R: JSON active + metadata được phép công bố
    R->>R: Kiểm tra active, aud, scope, exp, quyền tài nguyên
    R-->>C: 200 khi đủ quyền; nếu không thì 401/403
```

In this model there are **two credentials that must not be confused**: the **client's** access token being inspected by the API, and the **Resource Server's** credential used to authenticate when calling the introspection endpoint. The Client must never possess the Resource Server's internal credential.

## 2. Responsibilities at each point in the flow

| Component | Responsibility | Should not do |
|---|---|---|
| **Client** | Obtains an access token via the right grant, stores it securely, and sends it to the designated API | Send a refresh token or ID token instead of an access token |
| **Resource Server** | Receives token; sends introspection securely; verifies status, audience, scope, business permissions | Merely see HTTP 200 and allow; ignore audience; trust tokens by shape |
| **Authorization Server** | Authenticates/authorizes introspecting party, checks token status, and returns appropriate metadata | Publicly provide information on any token to unauthorized callers |
| **Token/Grant Store** | Holds status, expiry, scope, audience, grant, and revocation information | Treat "having a record" as proof the token is still valid without checking policy |
| **API Gateway** (if any) | Can introspect at the edge and securely forward identity/permissions | Let clients spoof internal headers or allow downstream to be accessed bypassing the gateway |

The ultimate goal of introspection is to **provide verification facts**, not replace the entire authorization decision. The API still needs to know whether a user is allowed to read a **specific order**, or whether the tenant is right.

## 3. Step 1 — Resource Server receives the access token from the client

For bearer tokens per RFC 6750, the usual way is a header:

```http
GET /orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer opaque-access-token-AT1
```

This is the **Client → Resource Server** request. The token `AT1` does not have to be a JWT, does not need three dot-separated parts, and must not have scope/subject inferred solely from character count.

When receiving a request, the API should:

1. **Accept the token only in the defined location**, usually the `Authorization` header. Passing bearer tokens in the query string is discouraged due to risk of leakage via URLs, logs, browser history, and referer headers.
2. **Perform minimal syntax checks:** a single bearer token value, no duplicate/ambiguous headers, or excessively long strings exceeding operational limits. Syntax checks do not mean confirming the token is valid.
3. **Do not log raw tokens** in tracing, reverse proxies, exceptions, or audits. If events need correlation, a server-side fingerprint/HMAC can be used.
4. **Determine endpoint policy:** `GET /orders/123` requires scope `orders:read` and the `Orders API` audience; permission on order 123 must be checked further.
5. **Check valid introspection cache** if permitted by the system. If there is no unexpired cache hit, the Resource Server calls the AS.

The API should not try to "decode" an opaque token with Base64 and treat readable data as trusted claims. An opaque token may simply be an unpredictable random string; its format is an AS implementation detail.

## 4. Step 2 — Sending the token to the introspection endpoint via HTTP POST

According to RFC 7662, an introspection request typically has the following required characteristics:

- Sent as **HTTP POST** to the introspection endpoint published/configured by the AS.
- Body uses **`application/x-www-form-urlencoded`** (UTF-8).
- Has parameter **`token`** containing the token string to inspect.
- May include **`token_type_hint`** to hint the token type, e.g., `access_token`. This is a **hint**, not a trusted assertion; the AS may ignore the hint and check other token types it supports.
- The Resource Server must be **authenticated/authorized** per the mechanism supported by the AS; a user's bearer token is not a substitute credential for the Resource Server authenticating to the AS.
- Use **TLS**, verify the server, and restrict connections to trusted endpoints.

### 4.1. Illustrative request: confidential Resource Server using HTTP Basic

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <base64-of-api-client-id-and-secret>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opaque-access-token-AT1&token_type_hint=access_token
```

This is the **Resource Server → Authorization Server** request. The `Authorization: Basic ...` header authenticates the **Resource Server**. The token to be inspected sits in the body under key `token`. If the token data contains special characters, the HTTP client must **form-encode properly**, rather than concatenating raw strings unencoded.

For example, with tokens containing `+`, `/`, or `=`, if concatenated into the body without proper percent-encoding, the server may receive a value different from the original token. Use an HTTP library with form-sending support instead of manual string concatenation.

### 4.2. Other authentication methods

HTTP Basic in the example is just **one option**. Depending on the product, the AS may accept mTLS, private_key_jwt, or another separately configured client authentication mechanism. The mandatory points are:

1. The credential belongs to a **party authorized to introspect**, not the business token the client just submitted.
2. The AS determines whether the caller has the right to query the token's status per policy, e.g., only allowed to introspect access tokens for the corresponding API/audience.
3. Introspection authentication secrets/keys are protected, rotatable/revocable, and never issued to browsers or mobile clients.

If using an API Gateway, the gateway can be a dedicated introspection client. In a multi-Resource-Server model, avoid using a single introspection credential with permission to read system-wide metadata when each API only needs a narrow set of permissions.

### 4.3. Where should the introspection URL come from?

The URL can be statically configured from a **trusted Authorization Server**, or obtained from metadata published by the AS per RFC 8414 when supported by the deployment. The Resource Server must verify the configuration source and TLS; never build the introspection URL from part of a token string submitted by a client.

With multiple issuers/ASs, trusted route or tenant configuration may be needed to select the right endpoint. **Do not try sending the same bearer token sequentially to multiple unrelated Authorization Servers**, as that can leak the token to unauthorized parties.

## 5. Step 3 — Authorization Server receives and processes the request

The Authorization Server does not merely "look up a token string in the database". A secure workflow typically includes:

1. **Validate request:** POST, properly formatted body, required `token` parameter present, and request size limits enforced.
2. **Authenticate caller:** check credentials/certificate/assertion configured for the Resource Server.
3. **Authorize introspection:** is the caller allowed to know this token's status and metadata?
4. **Look up token:** find the record or inspect the token per AS mechanism; if storing HMAC/fingerprint, compute the corresponding lookup key.
5. **Check validity:** token exists, right type per policy, not expired (`exp`), not before effective time (`nbf` if any), not revoked, and grant/session satisfies AS-enforced conditions.
6. **Apply resource/caller policy:** only disclose information the introspecting party is entitled to know; avoid leaking personal data or unnecessary internal metadata.
7. **Return JSON:** at minimum `active` as a boolean. If still valid, the AS can also return scope, client, subject, audience, expiration, and other fields per policy.

Valid token status is also affected by grant and user state if the AS architecture links them to the access token. However, **a change at the Identity Provider does not automatically revoke tokens** unless the AS has defined and implemented a state-linking mechanism.

### 5.1. Lookup does not have to use the raw token as the key

A common opaque token design:

```text
token_from_request = "opaque-access-token-AT1"
lookup_key = HMAC_SHA256(server_secret, "access-token:" + token_from_request)
record = token_store.find(lookup_key)
```

HMAC is only a **way to look up and reduce the need to store raw bearer tokens**; it does not prove the token is still active. The AS continues checking `status`, `exp`, grant, resource, and metadata disclosure permissions.

Opaque tokens should be generated using a CSPRNG with high entropy; a token can use 32 random bytes encoded with Base64URL as a design choice. RFC 7662 **does not** require opaque tokens to have a fixed character length.

## 6. Step 4 — Reading the introspection response properly

### 6.1. Valid token: HTTP 200 with `active: true`

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "scope": "orders:read orders:write",
  "client_id": "orders-web",
  "username": "alice",
  "token_type": "Bearer",
  "exp": 1796400600,
  "iat": 1796400000,
  "sub": "user-123",
  "aud": "https://api.example.test/orders",
  "iss": "https://auth.example.test",
  "jti": "opaque-token-record-987"
}
```

Meaning of each group of fields:

| Field | Meaning | Cautious usage |
|---|---|---|
| **`active`** | Boolean indicating whether the token is active per the AS | **Must** check `true`; do not treat a string `"true"` as equivalent |
| `scope` | Space-separated string of scopes | Split properly, check required scope; do not infer business permissions from general scopes |
| `client_id` | Client that requested/received the token | Useful for client policies; does not replace subject when grant involves a user |
| `username` | Human-readable username if disclosed by the AS | Can change/collide; do not use as a durable identifier key without a policy |
| `token_type` | Token usage type, usually `Bearer` | Check if required by the API contract |
| `exp` | Expiration time as Unix timestamp in seconds | Do not cache/allow past expiration; verify seconds unit, avoid millisecond confusion |
| `iat` | Token issuance time | Can serve audit and policy checks |
| `nbf` | Time before which the token is not yet valid, if any | Reject before timestamp; allow small clock skew if policy specifies |
| `sub` | Subject associated with the token | Determine user/client semantics by grant; do not rely on email |
| **`aud`** | Target Audience/Resource Server | **Must check** if API policy requires audience |
| `iss` | Issuer published by the AS | Match trusted issuer if policy uses it |
| `jti` | Token ID if used by the AS | Do not treat as a bearer secret or proof of permission |

**`active` is the core standard field in RFC 7662; other fields are optional or token/policy-dependent.** The Resource Server must not assume every response has all of `scope`, `aud`, `exp`, `sub`. If the API requires audience but the response lacks `aud`, the safe choice is to **reject** or apply another pre-designed trusted information mechanism, rather than accepting all audiences.

In the example, `active: true` only indicates the AS confirms the token is active. The API still must check scope `orders:read` for `GET /orders/123`, audience for Orders API, and actual permissions on order 123.

### 6.2. Inactive token: HTTP 200 with `active: false`

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": false
}
```

Per RFC 7662, this is a valid response when the token is inactive or unrecognized per disclosure policy. The AS may return `active:false` when the token:

- Does not exist, was not issued by the AS, or is not recognized.
- Has expired or been revoked.
- Has not yet met effective-use conditions, or the associated grant has been invalidated.
- Does not have detailed status disclosed to the querying Resource Server.

**Do not try to classify the reason from a response containing only `active:false`.** This is a metadata-minimization mechanism: the caller does not need to know whether the token ever existed or which subject owned it. The Resource Server should reject the corresponding bearer token, typically returning HTTP `401 Unauthorized` to the client with minimal error description per RFC 6750.

### 6.3. Three cases that must never be conflated

| HTTP from introspection | Sample body | Meaning | Resource Server handling |
|---|---|---|---|
| **`200 OK`** | `{"active": true, ...}` | AS confirms token is active within disclosed scope | Continue checking aud/scope/exp/permissions; do not automatically return `200` to client |
| **`200 OK`** | `{"active": false}` | Token is inactive or not disclosed as active | Reject access token; typically `401` at the API |
| **`401 Unauthorized`** from introspection endpoint | No valid JSON/error details | Resource Server is not authenticated/authorized for introspection at AS | API configuration/auth error; **do not** conclude user's token was revoked |
| **`429`, `5xx`, timeout** | Service/network error | No fresh trusted verification result | Use unexpired cache if policy allows; otherwise fail closed and respond with appropriate service error |
| **`200 OK`** but invalid JSON schema | `{"active":"yes"}` | Response violates contract | Do not allow token; record contract-error event |

**HTTP 200 from introspection is not HTTP 200 from the business API.** The API may receive `active:true` and still have to return `403 Forbidden` if lacking scope/permission, or `401` if the token fails authentication requirements.

## 7. Step 5 — Resource Server decides whether to allow or deny

After introspection, the decision at the Resource Server should be layered:

1. **Trust the result:** introspection returned by the right AS, over TLS and a trusted HTTP client; JSON structure strictly checked.
2. **Token active:** `active === true`, token is of a type accepted by the endpoint and not expired per metadata/policy.
3. **Audience:** token is intended for this API. Do not accept a token issued for `payments-api` at `orders-api`.
4. **Scope:** token has enough permissions for the HTTP method/endpoint, e.g., `orders:read` for `GET` and `orders:write` for `POST /orders`.
5. **Business context:** is the subject allowed to read/modify the **specific object**? Tenant, ownership, order status, and approval rules are still checked by the API.
6. **Additional bindings:** if the token is sender-constrained (mTLS/DPoP) and the API supports it, the corresponding proof must be verified; introspection `active:true` does not replace proof of key possession.

Example:

```text
Endpoint:  GET /orders/123
Required:  aud=orders-api, scope=orders:read, tenant=company-A

Introspection: active=true
               aud=orders-api
               scope="orders:read"
               sub=user-123

Authorization: user-123 được đọc order 123?
  true  -> trả dữ liệu
  false -> từ chối, dù token vẫn active=true
```

### 7.1. API-side error codes: 401, 403, or 503?

| Situation | Typical API behavior | Explanation |
|---|---|---|
| Missing access token | `401 Unauthorized` | Client has not provided suitable authentication info |
| Token `active:false` or expired | `401` with `invalid_token` when appropriate | Credential is no longer accepted |
| Wrong audience/issuer on token | Reject, usually `401` | Token is not intended for this Resource Server |
| Valid token but insufficient scope | `403 Forbidden`, possibly `insufficient_scope` | Different permission needed; refreshing alone does not add scope |
| Valid token but forbidden from object | `403` or `404` per resource-disclosure-prevention policy | Permissions on specific data are insufficient |
| AS unavailable and no valid cache | Fail closed; usually `503 Service Unavailable` | Cannot verify due to infrastructure error; cannot conclude token was revoked |

Example API response when access token is expired:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

Example response when missing scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:read"
```

Information in error headers should be minimal, without echoing raw tokens or user metadata. Specific HTTP codes depend on the API contract and RFC 6750 in bearer authentication contexts.

## 8. Pseudocode pattern for a Resource Server calling introspection

The following pseudocode focuses on **validation constraints and failure safety**, not a complete implementation. In real production, the HTTP library must have TLS verification, timeouts, DNS/endpoint allowlists, client authentication, and safe JSON parsing.

```text
authorize_order_read(http_request, order_id):
    token = extract_single_bearer_token(http_request)
    if token is missing_or_malformed:
        return HTTP_401

    # Cache phải phân biệt token, AS, resource và policy liên quan.
    key = secure_cache_key(token, trusted_issuer, "orders-api")
    entry = introspection_cache.get(key)

    if entry exists and entry.verified_until > now():
        metadata = entry.metadata
    else:
        result = post_form_to_configured_introspection_endpoint(
            token=token,
            token_type_hint="access_token",
            authentication=resource_server_credential,
            tls_verify=true,
            timeout=short_timeout
        )

        if result.network_error or result.http_5xx or result.http_429:
            return HTTP_503  # Không coi lỗi mạng là active=false.

        if result.http_401 or result.http_403:
            audit_service_auth_failure()
            return HTTP_503  # Lỗi quyền gọi introspection của API.

        if result.http_status != 200 or not valid_json_schema(result.body):
            audit_introspection_contract_error()
            return HTTP_503

        metadata = result.body
        if metadata.active is not boolean:
            return HTTP_503

        if metadata.active == false:
            cache_negative_briefly_if_policy_allows(key)
            return HTTP_401

        ttl = bounded_ttl(policy_cache_limit, metadata.exp, now())
        if ttl > 0:
            introspection_cache.put(key, metadata, ttl)

    if metadata.active != true:
        return HTTP_401

    if metadata.exp is required and now() >= metadata.exp:
        return HTTP_401

    if not audience_contains(metadata.aud, "orders-api"):
        return HTTP_401

    if not scope_contains(metadata.scope, "orders:read"):
        return HTTP_403

    if not subject_can_read_order(metadata.sub, order_id):
        return HTTP_403_or_404_according_to_policy

    return ALLOW
```

Notable point: the cache only reuses **results already verified by the AS within TTL**. The pseudocode has no branch saying "AS is failing so treat as active". Tenant-based authorization, complex scopes, sender constraints, and business actions need to be added per actual policy.

### 8.1. Why not let the client call introspection instead of the API?

In the standard architecture, **the client sends the access token to the Resource Server**, and the Resource Server verifies it. If the client were allowed to call introspection itself and send an `active:true` result to the API, the client could:

- Forge the JSON response, bypassing the time of genuine AS verification.
- Reuse a result from another token or another API.
- Intentionally omit audience/scope or pass unverified metadata.

The API must only trust **responses it receives directly from a trusted AS**, or a bound internal assertion with a protected issuer, never verification results self-asserted by the client.

## 9. Introspection cache: reducing load while maintaining safety limits

Introspection typically adds a **network round-trip** from the Resource Server to the AS. If every API request calls the AS, a high-traffic endpoint may experience increased latency and place heavy load on the AS. Caching responses improves performance, at the cost that **`active:true` information can become stale**.

### 9.1. Caching positive results

Suppose the AS returns:

```json
{
  "active": true,
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1796400600
}
```

An illustrative cache policy:

```text
ttl_positive = min(policy_ttl, max(0, token_exp - current_time))
```

If policy TTL is 15 seconds but the token only has 7 seconds left until `exp`, the positive cache must expire **no later than 7 seconds** (possibly earlier to subtract clock skew). If the response has no `exp`, the Resource Server must use an **independent and strict maximum TTL**; never default to infinite caching.

The cache key needs to avoid token confusion and context collision, and can be based on an **HMAC of the token + AS/issuer identifier and Resource Server or policy**, rather than relying solely on an unkeyed hash if correlation risk should be limited. Raw tokens should not appear in cache logs, readable dashboard keys, or public observability systems.

### 9.2. Caching negative results

Caching `active:false` for a very short time can reduce the cost of token scanning, but requires consideration:

- Do not confuse **genuine `active:false`** with timeouts/`5xx` or wrong introspection credentials.
- Do not extend negative cache so long that a token temporarily not yet valid due to `nbf` gets rejected longer than policy allows.
- Bound the number of cache keys to prevent attackers sending huge numbers of random tokens to fill the cache.
- Do not store unnecessary sensitive metadata in negative cache entries.

Some systems do not cache negative responses due to risk and usage patterns; the choice depends on the load/threat model. **There is no mandatory universal TTL in RFC 7662** for all APIs.

### 9.3. Impact on revocation

```mermaid
sequenceDiagram
    autonumber
    participant R as Resource Server
    participant A as Authorization Server
    participant K as Cache introspection
    R->>A: Introspect AT1
    A-->>R: active=true, exp=...
    R->>K: Cache positive 15 giây
    Note over A: AT1 bị thu hồi
    R->>K: Request tiếp theo dùng AT1
    K-->>R: active=true còn hạn theo cache
    Note over R: Có thể còn chấp nhận AT1 trong phần TTL
    Note over K: Hết TTL hoặc được invalidation
    R->>A: Introspect AT1 lần nữa
    A-->>R: active=false
    R-->>R: Từ chối token
```

**Revoking at the AS does not automatically clear all caches holding `active:true` immediately.** If the product requires near-instant session lock, reduce TTL, use a reliable invalidation mechanism, or check fresh status for sensitive actions. Revocation lag must be **measured on the actual request path**, including multiple instances and network zones.

## 10. Protecting data when sending tokens and receiving metadata

### 10.1. A token is a bearer credential, not a harmless string

Anyone holding a valid bearer access token can call the API within the permissions granted to the token, unless the token is sender-constrained. Therefore:

- Only send tokens to **trusted APIs and introspection endpoints**, over HTTPS/TLS.
- Do not put tokens into query strings, URLs, referer headers, browser history, or error messages.
- Configure reverse proxies, tracing, and APM to **mask or strip the Authorization header and `token` form field** before logging.
- Do not send raw tokens to monitoring, analytics, or queues just for debugging.
- Protect Resource Server credentials used to call introspection: use secret manager/mTLS/private keys as appropriate, rotate, and restrict permissions.
- Return only the introspection metadata needed by the authorized API; the AS can restrict information by caller and audience.

### 10.2. Preventing SSRF and issuer confusion

The Resource Server should not accept an introspection URL submitted by a client in a header or query. If the system has multiple ASs, select the endpoint from trusted configuration, such as a tenant identified via route/registration. Do not use characters inside an opaque token to infer a domain and send the token externally.

When the AS publishes metadata, verify the source and identity of the endpoint before use. A response containing `"iss": "..."` is only a piece of metadata checked within the context of **an AS the Resource Server already trusts**; do not make `iss` a reason to trust a new server.

### 10.3. Sender-constrained access tokens

If a token follows the **DPoP-bound** or **mTLS-bound** model:

1. The Authorization Server issues the token associated with the holder's key/certificate.
2. Introspection can provide related metadata, e.g., `cnf`, if the protocol policy supports it.
3. The Resource Server must verify proof of key possession in the **request to the API**, per the applicable protocol; do not only check `active:true`.

In the normal bearer model, there is no possession-proof step; thus keeping the token secret, short TTLs, and effective revocation are especially important.

## 11. Fault tolerance when the Authorization Server is unavailable

Introspection adds a network and AS state dependency. In a microservice architecture, timeout, overload, and disconnect scenarios must be designed in advance to protect both **security** and **availability**.

### 11.1. Flow when a timeout occurs

```text
Client -> Orders API (opaque AT1)
Orders API -> introspection endpoint (timeout)

Nếu có cache dương của AT1 còn hạn và policy cho phép:
    áp dụng lại kết quả đã xác minh trong TTL của nó
Nếu không:
    KHÔNG cấp quyền dựa vào hình dạng token
    trả lỗi dịch vụ phù hợp, ví dụ HTTP 503
```

**Do not turn a timeout into `active:false` as if the AS confirmed the token was revoked**, because that misrepresents status and can trigger unnecessary logout/refresh. Also do not turn a timeout into `active:true` to boost availability.

### 11.2. Timeout, retry, and circuit breaker

- Set connect/read timeouts appropriate to internal latency; never let an API HTTP request wait forever.
- If retrying, bound the retry count, use backoff/jitter when needed, and avoid simultaneous retries creating a **retry storm** on the AS.
- Use connection pooling, concurrency limits, and rate limiting at the introspection calling layer.
- A circuit breaker can stop sending more failing requests, but **must not grant access on its own when the breaker is open**.
- Distinguish Resource Server authentication errors (wrong credential, usually 401 at introspection) from infrastructure errors (timeout, 5xx) and inactive tokens (HTTP 200, `active:false`).
- Unexpired positive introspection caches may be used within valid TTL; never automatically extend TTL because the identity system is failing unless an explicit policy mechanism exists.

### 11.3. Consistency dependency at the AS

If the AS stores tokens/grants across multiple instances, introspection needs to see issuance and revocation state consistent with service objectives. A newly issued token whose record has not replicated yet may abnormally return `active:false`; a recently revoked token on a lagging read replica may still return `active:true`.

Therefore, the architecture needs to:

1. Persist/commit the token record before returning the token to the client.
2. Define the consistency level needed for introspection and revocation.
3. Monitor `issuance-to-introspection lag` and `revocation-to-denial lag`.
4. Test AS failover, replication lag, and multiple Resource Servers caching the same token.

## 12. Practical scenario: Orders API and Payments API

A platform has two Resource Servers sharing one Authorization Server:

- **Orders API** needs `scope=orders:read`, `aud=orders-api`.
- **Payments API** needs `scope=payments:create`, `aud=payments-api`.

The AS issues an opaque access token `AT-ORDERS` specifically for Orders API. The Client sends the token to Orders API:

```http
GET /orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer AT-ORDERS
```

The Resource Server sends:

```http
POST /introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <orders-api-introspection-credentials>
Content-Type: application/x-www-form-urlencoded

token=AT-ORDERS&token_type_hint=access_token
```

The AS returns:

```json
{
  "active": true,
  "client_id": "orders-portal",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1796400600
}
```

| Operation | Correct outcome | Reason |
|---|---|---|
| `GET /orders/123` when user is allowed to read the order | Allow | Token is active, right audience/scope, and resource permission |
| `POST /orders/123` requiring `orders:write` | Reject, typically 403 | `orders:read` does not automatically include write permission |
| Using `AT-ORDERS` to call Payments API | Reject | Wrong audience; AS may not even disclose metadata to another API |
| Token revoked after being cached | Reject when cache expires or invalidation takes effect | Positive cache can delay the revocation event |
| Orders API calls introspection with wrong credential | Integration/API error | HTTP 401 from introspection must not be treated as `active:false` |
| AS timeout and no valid cache | Fail closed, service error | API lacks evidence that the token is valid |

The example shows that **submitting a token for inspection** does not end at the HTTP POST call. The Resource Server needs to combine the AS response with **the API's own policy** before executing business logic.

## 13. Testing introspection integration

A test plan should include the following groups:

| Test case | Data / condition | Expectation |
|---|---|---|
| Valid token | Active access token, right scope/audience | API calls introspection and allows when data permissions suffice |
| Non-existent token | Unissued random token | AS `200 {"active":false}`; API rejects |
| Expired token | `exp` in the past | AS marks inactive or API rejects per policy |
| Revoked token | Revoked grant/token | AS returns inactive once state updates; cache does not outlive TTL |
| Wrong audience | Token for API A sent to API B | API B rejects |
| Missing scope | `orders:read` used for write endpoint | API rejects, typically `403` |
| Unauthenticated introspection caller | Wrong API secret/certificate | AS rejects introspection, does not disclose token metadata |
| Missing or wrong `token_type_hint` | Valid token, incorrect hint | AS processes per support; hint does not decide validity |
| HTTP 200 but malformed JSON | `active` is string or wrong field type | API rejects safely, does not treat as active token |
| Timeout/`5xx` | AS unavailable | Unexpired cache or fail closed, no fake `active:true` |
| Positive cache near expiration | `exp` 3 seconds left, policy TTL 15 seconds | Cache does not outlive token expiration |
| Request contains token in URL | `?access_token=...` outside contract | API does not use disallowed token location |
| Sensitive metadata | Token has many internal claims | AS limits fields by Resource Server's introspection permissions |

Beyond unit tests, test **concurrent load**, **AS failover**, **Resource Server credential rotation**, **multi-instance TTL**, and **token revocation during in-flight requests**.

### 13.1. Observability and auditing without leaking tokens

Track at minimum:

- Introspection count, percentile latencies (p95/p99), and `active:true/false` ratio.
- Introspection caller authentication errors, network errors, timeouts, and `5xx`.
- Cache hit/miss, effective TTL, and cache entry count.
- API rejection rate due to insufficient scope, wrong audience, or expiration.
- Latency from revocation at AS to token rejection at API.
- Signs of random token probing or abnormal replay levels.

**Do not record raw tokens** into metric labels or logs for aggregation. When events need correlation, use fingerprint/HMAC, request ID, and low-sensitivity metadata.

## 14. Common misconceptions

**"HTTP 200 from introspection means the token is valid."** False. HTTP 200 only indicates the introspection request was processed; `{"active":false}` is still a valid answer for an inactive token.

**"The Resource Server can send the user's access token in the Authorization header to authenticate introspection."** Not by default. The token being inspected belongs in the `token` form parameter; the Resource Server must use a separate credential issued and approved by the AS.

**"Successful introspection means no need to check scope/audience."** False. `active:true` does not equate to all permissions; the API must check scope, audience, and permissions on data.

**"`token_type_hint=access_token` is proof the token is the right type."** False. The hint helps the AS optimize lookup; it is not trusted authentication info and does not determine status.

**"Opaque tokens contain no information so TLS isn't needed."** False. An opaque bearer token is a credential; anyone holding the valid string can use it per granted permissions.

**"AS timeout means the token was revoked."** False. A timeout means it could not be verified at that moment; only a valid `active:false` from the AS is an inactive answer per contract.

**"If an `active:true` cache exists, just keep using it until the AS recovers."** False. Cache is only valid within the permitted TTL and must not be self-extended because the AS is failing.

**"Introspection is a feature exclusive to JWTs."** False. RFC 7662 defines a token status lookup mechanism; opaque access tokens are a classic use case.

**"If the client sends JSON `active:true` itself, the API can trust it."** False. Verification results must come from the AS or a trusted source that the Resource Server itself uses and protects.

## 15. Implementation checklist for submitting tokens for inspection

1. **Receive token properly:** client sends Bearer access token in the location specified by the API, not using refresh tokens or ID tokens.
2. **Identify trusted AS:** introspection URL and issuer come from trusted configuration/metadata, not from client-supplied tokens.
3. **Send compliant HTTP:** POST, form URL encoded content type, required `token` parameter, and `token_type_hint` as a hint only.
4. **Protect connection:** verified HTTPS/TLS, reasonable timeouts, SSRF prevention, and no token leaks in logs/URLs.
5. **Authenticate Resource Server:** dedicated introspection credential, least privilege, rotation and revocation support.
6. **Handle responses properly:** check HTTP status and JSON schema; `active` must be boolean `true` to be treated as active.
7. **Check permissions:** issuer, audience, scope, expiration, token type, sender constraints if any, and business permissions.
8. **Distinguish errors:** `200 active:false` differs from introspection HTTP `401`, timeouts, and `5xx`.
9. **Cache safely:** bounded TTL, never exceeding `exp`, keyed appropriately by token/issuer/resource, handle negative results carefully.
10. **Meet revocation targets:** account for cache-induced lag and invalidation mechanisms for sensitive APIs.
11. **Fail closed:** do not accept unverified credentials when the AS is unavailable and there is no unexpired positive cache.
12. **Monitor:** thoroughly audit error rates, cache behavior, and revocation lag without exposing tokens or sensitive metadata.

## 16. Conclusion

**Submitting a token for inspection** in OAuth 2.0 is a security workflow performed by the **Resource Server**: extracting the access token from the request, sending **POST `application/x-www-form-urlencoded`** to a **trusted introspection endpoint** with the `token` parameter, authenticating itself to the AS, and reading **`active` and metadata** before deciding whether to allow access.

With **opaque access tokens**, introspection lets the API enforce validity, scope, audience, expiration, and revocation without needing to understand the token's internal format. However, overall system security still depends on how the **Resource Server authenticates introspection requests, handles network errors, caches results, and checks business permissions**. Core rule: **`active:true` is a necessary condition to evaluate permissions, not an unconditional access pass.**

**Reference standards:** RFC 6749 (OAuth 2.0 Authorization Framework), RFC 6750 (Bearer Token Usage), RFC 7009 (Token Revocation), **RFC 7662 (OAuth 2.0 Token Introspection)**, RFC 8414 (Authorization Server Metadata), RFC 8707 (Resource Indicators), RFC 9068 (JWT Access Token Profile), RFC 9449 (DPoP), and RFC 9700 (OAuth 2.0 Security Best Current Practice).
