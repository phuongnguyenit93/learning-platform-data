# Token Response

After the Authorization Server (AS) approves a token request, the **token endpoint** returns a **token response**: an HTTP response containing the access token along with attributes for the client to use properly. In systems using **opaque access tokens**, this is where the client receives a token string that it cannot decode into permissions on its own; meanwhile, the **Resource Server (RS)** will verify status and permissions from the AS using **introspection** or an equivalent trusted mechanism.

Designing the token response accurately tells the client **which token was issued, what token type it is, how long it lives, what actual scope was granted, and whether a refresh token is present**. It is also a critical point to prevent credential leakage, avoid unintended caching, prevent using tokens for the wrong audience, and avoid equating an issued token with permission to access every resource.

This lesson belongs to the **Token issuance** chapter, focusing on the structure, meaning, handling, and protection of the **token response** per OAuth 2.0, along with connections to opaque tokens, JWTs, scope, audience, lifetime, revocation, and overall system fault tolerance.

## 1. Where does the token response appear?

Two kinds of responses must be distinguished in the **Authorization Code flow**:

- **Authorization response:** the AS redirects the browser to the client's redirect URI, typically carrying an **authorization code** and `state`; this is **not** a token response containing an access token.
- **Token response:** the client sends the code to the **token endpoint**, along with required parameters and proofs (e.g., PKCE `code_verifier`); the AS verifies the request and returns the access token and associated metadata.

```mermaid
sequenceDiagram
    autonumber
    actor U as Resource Owner
    participant C as Client
    participant B as Browser
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>B: Chuyển đến authorization endpoint + PKCE
    B->>AS: Yêu cầu cấp quyền / scope / resource
    AS->>U: Đăng nhập và chấp thuận nếu cần
    U-->>AS: Đồng ý theo chính sách
    AS-->>B: Redirect với authorization code + state
    B-->>C: Gửi callback code + state
    C->>AS: POST /token (code + PKCE verifier)
    AS->>AS: Kiểm tra code, client, grant, policy
    AS-->>C: Token response: access_token, token_type, expires_in...
    C->>RS: Gọi API với access token
    RS->>AS: Introspection khi dùng opaque token
    AS-->>RS: active + metadata được phép tiết lộ
    RS-->>C: Dữ liệu hoặc lỗi sau khi kiểm tra quyền
```

**Never put an access token into the redirect URL** of the Authorization Code flow. The client receives the token over a direct connection to the token endpoint per the mechanism appropriate to its client type; do not confuse the authorization code in the URL with a Bearer token.

Token responses also appear in other flows, such as:

- **Client Credentials:** an eligible client authenticates to the AS and receives an access token representing the client's own permissions or per service policy.
- **Refresh Token:** the client exchanges a valid refresh token to receive a new access token; the AS may issue a new refresh token per rotation policy.
- **Token Exchange:** systems supporting RFC 8693 may issue a new token with an appropriate scope/audience.

Depending on the grant type, **the fields present in the token response may vary**. Do not assume every token response contains a refresh token or an end-user identifier.

## 2. Example successful token response

Client `sales-dashboard` is granted order-reading permission by the AS. Illustrative response from the token endpoint:

```http
HTTP/1.1 200 OK
Content-Type: application/json;charset=UTF-8
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_K8v4qX3...random-secret...",
  "token_type": "Bearer",
  "expires_in": 300,
  "refresh_token": "rt_A7s3...random-secret...",
  "scope": "orders.read"
}
```

This is an **opaque access token** response, where:

- `access_token` is the credential used to call the Resource Server.
- `token_type` indicates how to use the token; e.g. `Bearer` per RFC 6750.
- `expires_in` is the communicated lifetime in **seconds**, measured from when the response was issued.
- `refresh_token` is a separate credential to request a new access token, **which may or may not be present**, depending on grant type and policy.
- `scope` expresses the granted permission scope; it may differ from the scope originally requested by the client.

The strings `opq_...` and `rt_...` are purely illustrative. The OAuth standard **does not force opaque tokens to use this prefix**; systems must never treat a prefix as authentication proof.

The **`Cache-Control: no-store`** and **`Pragma: no-cache`** headers are measures required by RFC 6749 when a response contains sensitive tokens/credentials. They help prevent standard HTTP caches from storing the token response; application memory, logs, tracing, and token storage still require protection.

## 3. Which fields are required, optional, or recommended?

Per **RFC 6749, section 5.1**, the core fields of a successful token response have the following semantics:

| JSON field | Requirement level per RFC 6749 | Interpretation |
| --- | --- | --- |
| **`access_token`** | **Required** | Access token value issued by the AS |
| **`token_type`** | **Required** | Token type, such as `Bearer` |
| **`expires_in`** | **Recommended** | Seconds the token remains valid from response issuance |
| **`refresh_token`** | **Optional** | Token usable to request a new access token; depends on flow and policy |
| **`scope`** | Optional if identical to client-requested scope; **required if different** | Actual scope granted by the AS |

Some extensions or profiles may specify extra fields. For instance, OIDC may return `id_token` in flows involving user authentication; that **does not make `id_token` a required field of a regular OAuth 2.0 token response**.

### 3.1. `access_token`: contents are not necessarily readable

There are two common forms:

**Opaque access token:**

```text
opq_K8v4qX3...random-secret...
```

The client uses the token string verbatim. When permission verification is needed, the Resource Server queries the AS or an authoritative state source. **Do not attempt to split an opaque token to look for `sub`, `scope`, or `exp`.**

**Signed JWT access token (JWS):**

```text
base64url(header).base64url(payload).base64url(signature)
```

The Resource Server can verify the signature using trusted keys, then inspect claims such as `iss`, `aud`, `exp`, `scope`, and token type/profile. **Being able to read the payload via Base64URL decoding does not mean the JWT has been verified**.

The client normally **does not need to read access token claims** to function; it uses the token response fields and the AS's protocol documentation. The client must not infer that a token is still valid simply because the access token has three segments or an unpassed `exp`. Verification and access decisions belong to the Resource Server.

### 3.2. `token_type`: how to present the token to the RS

With `Bearer`, the client normally sends:

```http
GET /v1/orders/ord-123 HTTP/1.1
Host: api.orders.example
Authorization: Bearer opq_K8v4qX3...random-secret...
```

**A Bearer token is a credential reusable by any party holding it**, for as long as the token remains valid and accepted by the RS. TLS/HTTPS must be used, the token string kept secret, and never placed in query strings or logs.

The client **must understand the token type before using it**. Do not assume every token type is Bearer: for example, when a system deploys **DPoP** per RFC 9449, the token response may use `token_type: "DPoP"` and the client must present key-binding proof per the corresponding protocol. Never strip the sender-constraint proof step to turn the token into a plain Bearer token.

### 3.3. `expires_in`: relative seconds, not a Unix timestamp

In the example `"expires_in": 300`, the token is communicated as having a **300-second** lifetime, i.e. 5 minutes, at the time the response is issued. It is **not** a Unix timestamp value.

The client can calculate the expected renewal time based on a monotonic clock/appropriate timer and a safety margin:

```text
receivedAt = monotonicClockNow()
expiresAtEstimated = receivedAt + expires_in
renewBefore = expiresAtEstimated - safetyMargin
```

This is a **client-side estimate for scheduling usage/renewal**, not sufficient proof for the RS to allow a request. Network latency, clock skew, token revocation, and AS policy can render the token unusable sooner.

Never assign “token lives forever” if the response **omits `expires_in`**; apply lifetime information from AS documentation/contract or handle per client policy. The `expires_in` field is **recommended** by RFC 6749, yet not required in every response.

### 3.4. `scope`: actual permissions may be narrowed

Client sends request:

```text
scope = orders.read orders.write
```

The AS may approve only:

```json
{
  "access_token": "opq_limited...",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "orders.read"
}
```

This is an example of granting a narrower scope when policy permits. Because the actually granted scope **differs from the requested scope**, the AS must express `scope` in the response per RFC 6749. The client must rely on the **granted scope**, not assume the token obtained all requested permissions.

Scope is typically a space-delimited list of values; match **exact elements**, never using substring checks like `"orders.read" in "orders.read.private"` and assuming permission is sufficient.

### 3.5. `refresh_token`: may be absent despite having an access token

A refresh token is a credential used at the **token endpoint**, and must not be passed to a Resource Server to call APIs like an access token. Issuing a refresh token depends on client type, grant type, and security policy.

- **Authorization Code:** the AS **may** issue a refresh token when the client and delegated authorization are eligible.
- **Client Credentials:** per RFC 6749, the response **should not** contain a refresh token (`SHOULD NOT`) in this flow.
- **Refresh Token grant:** the AS may return a new refresh token when applying rotation; the client must update the issued credential per AS rules.
- **Public client:** must apply measures per the OAuth 2.0 Security BCP, such as refresh-token rotation or sender-constrained refresh tokens when issued and appropriately deployed.

**Do not use the presence of `refresh_token` to infer the access token's lifetime or status.** The two tokens have different purposes and lifecycles.

## 4. Authorization Code + PKCE: the request leading to the token response

Example public client `sales-dashboard` using **Authorization Code + PKCE**. After receiving and checking the authorization response, the client sends a token endpoint request:

```http
POST /token HTTP/1.1
Host: auth.example
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=AUTH_CODE&redirect_uri=https%3A%2F%2Fdashboard.example%2Fcallback&client_id=sales-dashboard&code_verifier=ORIGINAL_PKCE_VERIFIER
```

Notes:

1. `grant_type=authorization_code` tells the AS the grant type.
2. `code` is a **short-lived, single-use authorization code** received via a valid redirect.
3. `redirect_uri` must satisfy the binding from the initial authorization request when required, and must not be used to redirect tokens to an arbitrary destination.
4. `code_verifier` must match the `code_challenge` sent when initiating PKCE.
5. `client_id` identifies the public client; **do not treat `client_id` as a client secret**.
6. For **confidential clients**, the AS also requires client authentication using the configured mechanism, e.g. `client_secret_basic`, private-key JWT, or mTLS; sending `client_id` alone is insufficient when authentication is required.
7. When using resource indicators per RFC 8707, `resource` at the token endpoint must align with the grant and AS policy. The client must not expand audience simply by changing the URL.

If the AS checks pass, it issues the token response. **Never return an access token if the code has already been used, the PKCE verifier is wrong, the client binding fails, or it is invalid or expired.**

### 4.1. Data flow after the response

```mermaid
flowchart LR
    A["Token endpoint của AS"] -->|HTTPS 200 + JSON| B["Client xử lý token response"]
    B --> C["Lưu access token theo cơ chế an toàn"]
    B --> D["Theo dõi expires_in, scope, loại token"]
    B --> E["Lưu refresh token nếu được cấp"]
    C --> F["Gọi API với access token"]
    F --> G["RS xác minh token"]
    G --> H["Kiểm tra aud + scope + quyền tài nguyên"]
    H --> I["Allow / Deny"]
```

Key point: a successful token response indicates **the AS issued a credential**. It **does not say a specific API has accepted the request**, because that also depends on the Resource Server, audience, scope, time state, revocation, and data permissions.

## 5. Where is audience in the token response?

**Audience** identifies **which Resource Server/API the token is intended for**. **Scope** identifies the types of operations authorized. The two attributes are independent.

Example AS allowing a client to request a token to call Orders API with a resource indicator per RFC 8707:

```text
resource = https://api.orders.example
scope    = orders.read
```

A standard token response may be:

```json
{
  "access_token": "opq_orders_only...",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "orders.read"
}
```

Points to note:

- RFC 6749 **does not mandate an `aud` field** in the JSON token response.
- `resource` per RFC 8707 is a **request parameter specifying the target resource**, not automatically a required field returned by the AS in the token response.
- The AS must restrict audience based on the resource indicator, client registration, grant, and policy; never blindly trust any `resource` supplied by the client.
- With opaque tokens, audience is normally stored in server-side token state at the AS and provided to the RS via introspection or a trusted verification contract.
- With JWT access tokens, audience normally resides in the signed `aud` claim. The API must verify the signature and check that `aud` matches the value it represents.

**The client must not treat the absence of an `aud` field in the token response as permission to use the token at any API.** Only use the token at resources approved by the AS per contract.

### 5.1. Example of rejecting cross-service token reuse

An access token is issued for:

```text
aud = https://api.orders.example
scope = orders.read
```

If the client sends it to `https://api.billing.example`, Billing API must **reject** it even when the token is unexpired. For opaque tokens, Billing API receives metadata from introspection or a trusted mechanism to learn the audience. For JWTs, it checks `aud` after verification.

Never use a `read` scope string, same issuer, or same client ID as proof that a token is intended for the current service.

## 6. A token response is not an introspection response

Two JSON payloads may both mention an access token, yet their meanings are completely different.

| Aspect | **Token response** (RFC 6749) | **Introspection response** (RFC 7662) |
| --- | --- | --- |
| **Who calls the endpoint?** | Client calls token endpoint | Authorized RS/gateway calls introspection |
| **Purpose** | AS issues token and usage metadata | AS reports token status/metadata |
| **Core field** | `access_token`, `token_type` | `active` |
| **Scope** | Scope granted to client | Scope attached to token (if provided by AS) |
| **Audience** | Not a required field per RFC 6749 | May appear in `aud` per RFC 7662 |
| **Lifetime** | `expires_in` in relative seconds | May have `exp` in Unix seconds |
| **Revocation** | Token issuance response does not self-update after issuance | Fresh introspection may reflect `active: false` |
| **Sensitive data** | Contains access token/refresh token; protect strictly | Contains token metadata; AS must authenticate and authorize caller |

An example introspection response:

```json
{
  "active": true,
  "client_id": "sales-dashboard",
  "sub": "user-42",
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "exp": 1893456000
}
```

If the token is revoked or invalid, the AS may return:

```json
{"active": false}
```

**`active` is the required field in a successful introspection response**, not a field of a normal token response. Other metadata are optional per RFC 7662 and integration contract.

The RS must verify **`active === true`**, audience, scope, lifetime, and resource permissions per policy. **`active: true` is not equivalent to “allow every request”.**

## 7. Token response in the Client Credentials flow

For an `invoice-worker` service wanting to call an API within its own permissions, the system can use **Client Credentials** if supported by the AS and permitted for the client:

```http
POST /token HTTP/1.1
Host: auth.example
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <base64(client-id:client-secret)>

grant_type=client_credentials&scope=invoices.read
```

Illustrative result:

```http
HTTP/1.1 200 OK
Content-Type: application/json;charset=UTF-8
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_service_token...",
  "token_type": "Bearer",
  "expires_in": 180,
  "scope": "invoices.read"
}
```

**Omitting `refresh_token` is appropriate and aligns with RFC 6749's recommendation** for Client Credentials. An eligible client can request a new access token by repeating the AS-permitted flow. The AS must authenticate the confidential client and restrict audience/scope per policy; never allow calling all APIs merely because the client authenticated.

In this flow, the token may represent the **client or service**, not necessarily a user. The client must not infer a user identity simply from receiving an access token.

To restrict the destination to one API, the client can send the `resource` parameter per RFC 8707 when supported by the AS. AS policy determines which audience the actual issued token carries.

## 8. Token response when using the Refresh Token grant

The client holds a valid refresh token `rt_old` and needs a new access token. It sends:

```http
POST /token HTTP/1.1
Host: auth.example
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=rt_old&client_id=sales-dashboard
```

This example uses a public client and illustrates only the parameters. With a confidential client, the token endpoint must authenticate the client via its registered method; with a sender-constrained refresh token, the AS must also verify the corresponding proof.

The AS may return:

```json
{
  "access_token": "opq_access_new...",
  "token_type": "Bearer",
  "expires_in": 300,
  "refresh_token": "rt_new",
  "scope": "orders.read"
}
```

If the AS performs **refresh token rotation**, `rt_new` replaces `rt_old`, and `rt_old` is no longer usable per AS policy. The client needs to **persist the new token update atomically** and guard the refresh process so two concurrent flows do not accidentally reuse the old refresh token.

Points to note:

1. **Refresh tokens must not be used to call a Resource Server**; they are purely credentials for the renewal process at the AS.
2. The AS may **omit issuing a new refresh token** in the response if policy does not rotate; the client must follow the contract rather than assuming one is always present.
3. The client must not request **broader scopes** or a **new audience beyond what the grant permits** when refreshing.
4. If the refresh token is revoked/expired/invalidly reused, the AS may return `invalid_grant` and the client must handle re-authorization per policy, **never infinitely reusing a failed refresh token**.
5. Refresh token rotation helps detect reuse signals, yet **does not automatically guarantee the old access token is rejected by all RSs**.

### 8.1. Preventing refresh request storms

When multiple requests simultaneously detect the access token is near expiry, the client may accidentally send a burst of refresh requests with the same refresh token. With rotation, this situation can trigger **reuse detection** and cause the entire session to be invalidated per AS policy.

A common solution is **single-flight refresh**: only one refresh task per session/token family runs at a time; other requests use the new result after the update succeeds. Across multiple client/backend instances, appropriate locking or synchronization is required.

If the token endpoint is unavailable, the client must apply timeouts, bounded retries, and backoff; never spread refresh tokens through logs or detailed error payloads containing credentials.

## 9. Handling errors from the token endpoint

Not every token request succeeds. Per RFC 6749 section 5.2, the AS returns an error with an appropriate HTTP status, typically **400 Bad Request**, with an **`error`** field and optionally `error_description`, `error_uri`. For **`invalid_client`** errors, the AS may return **401 Unauthorized**; if the client attempted authentication using an `Authorization` header, the 401 response per standard rules must carry an appropriate challenge.

Example of an expired or already-used code:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json;charset=UTF-8
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_grant",
  "error_description": "Authorization grant is invalid or expired"
}
```

The error description is an example. The AS should avoid exposing secrets or unnecessary internal details in `error_description`.

| `error` | Common cause | How the client should react |
| --- | --- | --- |
| `invalid_request` | Missing required parameter, duplicate parameter, or malformed request | Fix request, do not blindly retry |
| `invalid_client` | Client authentication failed or unsuitable | Check configuration and credentials, do not log secret |
| `invalid_grant` | Authorization code/refresh token wrong, expired, revoked, or does not belong to client | Stop using that grant/token; re-run authorization flow when appropriate |
| `unauthorized_client` | Client not permitted to use this grant type | Fix client registration or permissions |
| `unsupported_grant_type` | AS does not support the submitted `grant_type` | Use an AS-supported grant |
| `invalid_scope` | Scope invalid, disallowed, or out of bounds | Request only policy-valid scopes |
| `invalid_target` (RFC 8707) | Resource indicator invalid/unapproved | Verify registered resources and requested permissions |

Errors at the **token endpoint** differ from errors at the **Resource Server**. When a client sends an access token to an API, a missing/wrong/expired Bearer token usually yields **401** with `WWW-Authenticate: Bearer`, while a valid token lacking scope usually yields **403** with `insufficient_scope` per RFC 6750. Never confuse `invalid_grant` when requesting a token with `invalid_token` when calling an API.

### 9.1. Does a timeout mean a token was issued?

If the client sends a request to the token endpoint and hits a timeout, two situations can occur:

- The AS has not processed the request yet.
- The AS **already issued a token or rotated the refresh token**, yet the response was lost on the network.

Never conclude with certainty “the AS has not issued” simply because the client received no response. Infinitely retrying with a **single-use authorization code** or **rotated refresh token** can cause `invalid_grant` errors or reuse security reactions. Retry and session recovery design must rely on the AS contract, flow idempotency, and client synchronization mechanisms.

## 10. Securing token responses in transit and at rest

A token response contains **sensitive credentials**. Several principles must be enforced:

- **TLS/HTTPS:** the token endpoint and all token transit paths must be protected; verify the AS certificate properly.
- **Prevent HTTP caching:** the AS sends `Cache-Control: no-store` and `Pragma: no-cache` on responses containing credentials.
- **Never put tokens in URLs:** avoid query strings, redirect URLs, referrers, analytics, and browser history.
- **Never log tokens:** redact `access_token`, `refresh_token`, `Authorization` headers, and any copies in tracing or crash reports.
- **Store tokens by client type:** confidential clients keep secrets and tokens in controlled environments; public clients must not assume they can hide a client secret. Consider a BFF/secure session cookie model when appropriate for web apps.
- **Restrict permissions and lifetimes:** the AS issues least-privilege scope/audience, policy-based `expires_in`, and appropriate refresh mechanisms.
- **Sender constraints when needed:** if using mTLS/DPoP, both client and RS must verify the binding rather than relying solely on holding the token string.
- **Protect response parsing:** bound sizes, catch JSON errors, validate data types, guard against field overwriting, and never trust unfamiliar metadata as a new permission.

**`no-store` does not make tokens vanish from application memory or databases.** Token lifecycle management is required to define clearly when credentials are deleted, updated, revoked, or reissued.

### 10.1. How should the client validate response data?

Pseudocode describing processing steps (not production implementation code):

```text
function handleTokenResponse(httpResponse):
    assert response received over trusted TLS connection
    if response is OAuth error:
        handleRecognizedErrorWithoutLoggingCredentials()
        return

    assert httpResponse.status == 200
    data = parseJsonWithLimits(httpResponse.body)

    if access_token absent or not a nonempty string:
        rejectMalformedResponse()
    if token_type absent or not recognized by this client:
        rejectUnsupportedTokenType()

    if expires_in is present:
        assert it is a valid nonnegative JSON number according to contract
        planRenewalUsingBoundedSafetyMargin(expires_in)
    else:
        useDocumentedASLifetimePolicy()

    grantedScopes = interpretScopePerRFCAndGrantContext(data.scope)
    assert requestedOperationFits(grantedScopes)

    storeAccessTokenSecurely(data.access_token)

    if refresh_token present:
        validateAndStoreRefreshTokenSecurely(data.refresh_token)

    useTokenOnlyForApprovedResourceAudience()
```

When `scope` is **absent**, the client may only apply RFC 6749 rules regarding scope matching the request and the flow's contract. If the request did not request any scope at all, rely on AS policy/registration docs; never guess that the token has unlimited scope.

**Code note:** RFC 6749 states `expires_in` is a **JSON number**; for example `300`. Some ASs may return additional custom metadata or handle different representations per contract, yet clients should avoid arbitrary type coercion that causes lifetime misinterpretation.

## 11. Token response and token revocation

A successful response proves **the AS issued a credential at that point in time**, not a promise that the token always stays active up to its maximum lifetime.

Example:

| Time | Event | Consequence |
| --- | --- | --- |
| 10:00 | AS returns `expires_in: 300` | Client expects token to work for about 5 minutes |
| 10:01 | User withdraws app permissions | AS may revoke related grant/access token |
| 10:01:02 | Client still holds old token | Holding a copy does not restore permissions |
| 10:01:03 | Fresh RS introspection | May receive `active: false` and reject |
| 10:01:15 | RS uses unexpired `active: true` cache | May temporarily accept if cache has not been invalidated by design |
| 10:05 | Token reaches natural expiration | Must not continue to be used even without a revocation event |

Times are illustrative examples. **`expires_in` does not guarantee a token has never been revoked**. Opaque tokens checked via introspection can reflect fresh revocation state; however, an RS caching earlier results can introduce revocation lag.

With offline-verified JWT access tokens, a valid signature and unexpired `exp` **do not automatically indicate that the AS just revoked the grant**. If early revocation is required, the system must have a denylist, JWT introspection, revocation events, or equivalent mechanisms.

**Never use a saved token response as “proof allowing access” at the Resource Server.** The RS must evaluate state and permissions itself per system contract.

## 12. How does the token response tie into overall system fault tolerance?

The token endpoint is a critical component: if the AS cannot issue new tokens, many clients may lose access once access tokens expire. Nevertheless, an AS outage does not mean Resource Servers should skip checking tokens.

| Incident | What the Client must do | What the Resource Server must do |
| --- | --- | --- |
| AS returns `invalid_grant` | Stop using the invalid grant/refresh token; re-initiate flow when appropriate | Reject invalid tokens per validation mechanism |
| Token endpoint returns 5xx/timeout | Bounded retries per flow characteristics, without logging credentials | Continue verifying requests per RS mechanism |
| Introspection endpoint errors | Client must not self-declare the token valid | Use unexpired cache per policy or fail closed |
| AS revoked refresh token | Client cannot renew using that token | Old access tokens are handled per actual status/revocation |
| RS encounters expired access token | Client requests new token when authorized, avoiding infinite refresh loops | Return appropriate 401, never skip expiration |
| JWT signing key rotated, RS lacks new key | Client must still use the exact token issued by AS | RS trusts only verified matching keys; never skip verification |

For opaque token systems, RSs typically verify state via introspection. `active: true` results can be cached with short TTLs bounded by `exp`, paired with invalidation strategies and fail closed behavior. This is the design of the **RS token verification path**, distinct from HTTP caching of the **token response** at the client.

## 13. Common token response implementation mistakes

| Error | Harm | Remediation |
| --- | --- | --- |
| Returning access token via URL query or leaky redirect | Token recorded in history, logs, or referrers | Use token endpoint with proper flow and HTTPS |
| Omitting `Cache-Control: no-store` when returning credentials | Intermediary caches may store tokens | Set headers per RFC 6749 |
| Client assumes `expires_in` is a Unix timestamp | Miscalculates token lifetime | Treat as **relative seconds** |
| Client assumes a refresh token is always present | Client Credentials flow or no-refresh policies break | Only use when the field is actually issued |
| Using refresh token to call APIs | Credential misuse | Send only access tokens to RS |
| Client assumes requested scope equals granted scope despite narrower response | Requests permissions beyond what was issued | Respect `scope` in the response |
| Using Orders token to call Billing | Cross-audience token reuse | AS limits audience; RS re-verifies |
| Client treats opaque token as JWT and decodes | Incorrect claim assumptions | Opaque tokens are looked up/introspected by RS |
| Decoding JWT without verifying | Trusts forged token contents | RS verifies signature, issuer, audience, exp, profile |
| Client logs token response for debugging | Leaks access/refresh credentials | Redact and log only safe metadata |
| Treating `200` token response as always valid until expiry | Ignores revocation, policy, and object permissions | RS checks status, scope, audience, and ACL |
| Two concurrent refresh requests use the same rotated token | Reuse detection accidentally locks session | Single-flight/synchronize refresh token updates |
| Uncontrolled retry of single-use code after timeout | `invalid_grant` or unrecoverable state | Design retry and recovery per grant properties |

## 14. Token response test matrix

| Case | Expected outcome |
| --- | --- |
| Token endpoint returns `200`, valid `access_token` and `token_type` | Client accepts valid response per profile/contract |
| Missing `access_token` or non-empty string absent | Reject malformed response |
| Missing `token_type` or unsupported type by client | Reject/do not use token |
| `expires_in=300` | Interprets 300 seconds, calculates renewal point with safety margin |
| Response omits `expires_in` | Handle per AS policy, never assign infinite lifetime |
| Granted scope smaller than requested | Client applies actual scope from response |
| Token response has no refresh token | Client still handles access token properly, does not fabricate refresh |
| Client Credentials response has access token | Does not default subject to an end user |
| AS rotation issues new refresh token | Client updates safely, stops using old token |
| Reused auth code or wrong PKCE verifier | AS does not issue token; appropriate grant error |
| Resource indicator asks for API B beyond grant | AS rejects or restricts, never issues over-privileged token |
| Token response omits `aud` | Client does not assume every API is an audience |
| Received opaque token sent to RS | RS introspects/looks up and verifies aud/scope/permissions |
| RS receives token revoked prior to `expires_in` | RS rejects upon verifying current status |
| Token endpoint times out after AS rotated refresh token | Client handles uncertain state, does not blindly retry |
| Response missing `no-store`/`no-cache` | Flag security violation per RFC 6749 |
| Logs contain raw `access_token` or `refresh_token` | Tests must detect and scrub sensitive data |
| RS faces AS/introspection outage | Does not fail open; valid cache per policy or reject |

Tests should also measure token issuance latency, grant error rates, concurrent refreshes, retry rates, post-rotation error rates, and actual time for RSs to reflect revocations. When observing, never record verbatim tokens/secrets.

## 15. Token endpoint integration checklist

A client and Authorization Server must agree on:

1. **Supported grant types:** Authorization Code + PKCE, Client Credentials, Refresh Token, or specific extensions.
2. **Client authentication:** public/confidential client, authentication method, PKCE, and redirect URI.
3. **Response structure:** JSON, required fields `access_token` and `token_type`, conventions for `expires_in`, `scope`, refresh token, and extensions.
4. **Access token type:** opaque or JWT; sender-constrained or Bearer; whether client supports the exact `token_type`.
5. **Scope/audience:** which permissions are actually granted, RFC 8707 resource indicators, and which Resource Servers may accept the token.
6. **Lifetime and renewal:** access token lifetime, refresh token policy, rotation, synchronizing refresh requests, and handling revoked tokens.
7. **Response security:** TLS, `Cache-Control: no-store`, `Pragma: no-cache`, secure storage, redaction in logs/tracing.
8. **Errors and resilience:** OAuth error codes, timeouts, bounded retries, avoiding reusing codes or invalid refresh tokens.
9. **Verification at RS:** opaque introspection or JWT verification, audience, scope, expiration, revocation, and permissions on specific data.
10. **Interoperability testing:** narrowed scopes, multi-audience, expired/revoked tokens, AS failures, multi-instance, and exposed token identifiers.

**A token response is the authorization result on the Authorization Server side, not a decision permitting an operation at a Resource Server.** The client must use the exact approved token type, lifetime, scope, and audience; the Resource Server must verify the access token according to its actual token type and enforce resource policies. This separation enables systems using **opaque access tokens** to keep access controlled even when token state changes after issuance.

### Standard reference documents

- **RFC 6749 — The OAuth 2.0 Authorization Framework**, sections 5.1–5.2 and grant types: structure of successful/error token responses.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** how to use Bearer tokens to call APIs and `invalid_token`/`insufficient_scope` errors.
- **RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients:** binding Authorization Codes with PKCE.
- **RFC 7662 — OAuth 2.0 Token Introspection:** verifying opaque tokens and retrieving metadata at the Resource Server.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revoking tokens prior to expiration.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** specifying and restricting resource/audience.
- **RFC 8693 — OAuth 2.0 Token Exchange:** exchanging tokens with policy-compliant scope/audience.
- **RFC 7519 — JSON Web Token (JWT):** structure and claims of JWTs.
- **RFC 9068 — JSON Web Token Profile for OAuth 2.0 Access Tokens:** JWT access token profile.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** presenting sender-constrained tokens.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** security best practices for token issuance, clients, and refresh tokens.
