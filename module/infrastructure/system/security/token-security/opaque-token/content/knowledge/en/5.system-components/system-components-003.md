# Authorization Service

> **Chapter:** System Components  
> **Lesson:** Authorization service  
> **Context:** OAuth 2.0 using opaque access tokens; the Resource Server verifies validity via introspection and checks resource permissions itself.  
> **Objective:** Understand what the Authorization Service is responsible for, how to organize the issuance – state storage – verification – revocation flow, and how to operate this service safely under high load or failures.

## 1. Which Component Is the Authorization Service?

In OAuth 2.0, the **Authorization Server (AS)** is the component that issues access tokens to clients after processing a valid authorization mechanism (*grant*). In software architecture, development teams may call the component implementing these duties the **Authorization Service**. The name “service” expresses an implementation boundary; the corresponding standard OAuth 2.0 concept is the Authorization Server.

When the access token is an **opaque reference token**, the client only receives an unpredictable secret string, such as:

```text
access_token = "Obv_G0Bmz...8jPq"    # Chỉ minh họa, không phải token hợp lệ
```

This string does not need to contain readable claims like `sub`, `scope`, `aud`, or `exp`. Authorization information and validity are managed by the AS as state; the Resource Server (RS) typically queries the AS via **Token Introspection** per [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662.html). A token can be revoked while the string held by the client does not change at all.

**Primary responsibilities of the Authorization Service:**

1. Determine whether a client/grant has the right to receive an access token, along with the allowed permission scope and target resources.
2. Issue sufficiently unpredictable tokens, manage lifetimes, token types, and security constraints.
3. Store/look up token state or use securely managed state infrastructure.
4. Provide controlled validity information to the RS via introspection.
5. Handle revocation, expiration, and policy changes related to token/grant state.
6. Protect endpoints, data, availability, and observability across the entire authentication path.

**Do not confuse the Authorization Service with the Resource Server or a business authorization service.** The AS can decide a token is granted the `orders:read` scope; the Orders API must still verify that the caller has permission to read a **specific order** based on owner, tenant, and current rules. A system may also have a separate Authorization Policy Service/PDP to compute fine-grained permissions; that is an architectural choice and does not automatically replace the AS in the OAuth protocol.

## 2. Position of the Authorization Service in the Architecture

The illustrative model uses four component groups: clients, the Authorization Service, the token state store, and Resource Servers.

```mermaid
flowchart TB
    C[OAuth Client]
    AS[Authorization Service]
    TS[(Token State Store)]
    P[Client/Grant/Policy Data]
    O[Orders API - Resource Server]
    M[Payments API - Resource Server]
    C -->|Xin access token| AS
    AS <--> |Kiểm client, grant, scope| P
    AS <--> |Ghi và tra cứu trạng thái| TS
    AS -->|Opaque bearer access token| C
    C -->|Gửi Bearer token| O
    C -->|Gửi Bearer token riêng theo audience| M
    O -->|Authenticated introspection| AS
    M -->|Authenticated introspection| AS
```

| Component | Trusted data managed by the component | Decisions it is responsible for |
| --- | --- | --- |
| **Authorization Service (AS)** | Client registrations, grants, token issuance policies, token information, and revocation status | Should a token be issued? Is the token active? What metadata is the RS allowed to receive? |
| **Token State Store** | Mapping from token handle to state/metadata; accessed only by the AS or authorized internal components | Provides state to the AS; does not issue HTTP API decisions on its own. |
| **Client** | Issued access token, possibly also a refresh token depending on the grant | Sends the token to the right target, keeps it secret, requests a new token when valid. |
| **Resource Server** | Policies for endpoints, audiences, and permissions on resources and business data | Can the token be used **at this API** and for **this operation**? |

The diagram shows the logical flow; an AS deployment may be a single process, multiple replicas, or separate internal services for token issuance, introspection, and revocation. In all cases, there must be **a single source of truth for token state** or a synchronization model with a defined latency bound.

### Key Trust Boundaries

- **The client cannot self-declare a token active or modify scope/audience.** The AS decides granted permissions; the RS checks usage permissions.
- **The RS does not access the token store directly by default.** Introspection provides an interface with authentication, authorization, data hiding, and the ability to change the backend without forcing RSes to depend on the storage schema.
- **The introspection endpoint should not be open arbitrarily to the Internet.** The AS must authenticate the RS, restrict query permissions, and disclose only appropriate metadata.
- **An HTTP response from the AS is not a permit for every request.** The RS still checks audience, scope, time, and resource permissions; `active: true` is only a necessary fact.

## 3. Endpoints and Interfaces of the Authorization Service

Depending on the grant and OAuth configuration, the AS provides one or more endpoints. Below are the endpoints directly related to opaque access tokens; the URLs are **illustrative examples**, not mandatory names in the RFCs.

| Illustrative Endpoint | Caller | Role | Security Requirements |
| --- | --- | --- | --- |
| `POST /oauth/token` | OAuth Client | Exchanges a valid grant for an access token and possibly a refresh token | HTTPS, client authentication when applicable, grant/scope/resource checks, abuse rate limiting |
| `GET /oauth/authorize` | Browser via interactive authorization flow | Authenticates user, requests/finalizes consent, and creates an authorization code when using this flow | Redirect URI policy, PKCE, state, and appropriate protective measures |
| `POST /oauth/introspect` | Resource Server or authorized party | Queries state/metadata of an issued token | Authentication and authorization of the caller, HTTPS, minimal response, no token leakage |
| `POST /oauth/revoke` | Client authorized to perform revocation | Requests token revocation, per [RFC 7009](https://www.rfc-editor.org/rfc/rfc7009.html) | Client authentication when applicable, secret protection, and ensuring idempotent outcome semantics |
| Internal admin/orchestration channel | Authorized service or administrator | Locks accounts, disables grants, emits revocation events | Strong authorization, auditing, change control, and anti-abuse protection |

Which endpoints an AS supports depends on the protocol profile, grants, and product requirements. For example, a service issuing tokens solely via `client_credentials` may not need an interactive flow at `/authorize`. Likewise, **a JWKS endpoint is not required to verify an opaque reference token**: JWKS is useful when the system also signs JWTs or needs to publish keys for other purposes.

At the token endpoint, an illustrative OAuth response may look like:

```json
{
  "access_token": "opaque-random-reference",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read"
}
```

`expires_in` is the remaining lifetime, in seconds, at the time of response. The `access_token` string in the example merely represents a handle and has no structure the client is permitted to rely on for self-decoding. The AS still needs to store the absolute expiration timestamp for later verification.

## 4. Responsibilities of the AS in Token Issuance

Issuing an opaque token is not merely generating a random string. The Authorization Service needs to determine the **maximum permissions the client is actually granted**, based on the grant, policies, and requested resource.

An issuance flow typically includes:

1. **Receive the request.** The client presents a grant or refresh token at the token endpoint; the AS checks the format, client information, and allowed grant type.
2. **Authenticate and validate the grant.** For an authorization code, verify validity, client/redirect binding, and PKCE; for client credentials, authenticate and evaluate the client's permissions. Other grants have their own rules.
3. **Decide scope and audience.** The AS grants the exact scope allowed by policy; it does not automatically expand permissions just because the client requested them. When supporting [RFC 8707](https://www.rfc-editor.org/rfc/rfc8707.html), the AS can use `resource` to determine the target API.
4. **Choose lifetime and bindings.** The access token has a risk-appropriate TTL; if using mTLS/DPoP, attach binding information with the token for the RS to check upon use.
5. **Generate a secret handle.** Use a CSPRNG to create a token with sufficient entropy, avoiding sequential or guessable values.
6. **Persist state before responding.** The AS stores a queryable record along with scope/audience/expiry/grant/client; avoid returning success when saving the token fails.
7. **Return the token over a protected channel.** Do not put the access token in URLs, logs, analytics events, or returned errors.

### Creating Unpredictable Reference Tokens

A practical example is generating **32 cryptographically random bytes (256 bits)** and then URL-safe encoding them for use as a bearer token. This is an illustrative design choice with a large safety margin, not a mandatory length required by the OAuth standard.

```text
Không an toàn:
  token = "user-42-1735000000"
  token = "0000123489"
  token = SHA256("client-id" + timestamp)

Phù hợp về nguyên lý:
  random_bytes = CSPRNG(32)
  token = base64url(random_bytes)
```

Even though external parties do not understand the contents of an opaque token, **anyone who steals a bearer token can still present it** if there is no sender binding. Therefore, high entropy must go hand in hand with HTTPS, permission limits, time limits, token store protection, and revocation policies.

### Should an Old Token's Scope Be Expanded When a User's Permissions Increase?

Issuing scopes for a token should not be treated as a permission variable that can be arbitrarily increased. If a user is granted additional roles, the AS should require a new token issuance decision or appropriate approval flow before granting higher permissions. When permissions are **reduced**, the AS can revoke the token or reflect restricted scopes/validity in introspection according to the designed contract. The RS must still check permissions on business objects even when the AS returns valid scopes.

## 5. State Store of Opaque Tokens

A key characteristic of reference tokens is that **the token is tied to an identifier that can be looked up at the AS**. That data can reside in a relational database, key-value store, or distributed storage system. OAuth does not force the AS to choose a specific database type or fixed schema.

Reference logical schema:

| Field | Example | Meaning |
| --- | --- | --- |
| `lookup_key` | HMAC of the token | Lookup key without needing to store the raw bearer token |
| `client_id` | `storefront-web` | Client that was issued the token |
| `grant_id` | `grant-761` | Link to the grant or authorization session when present |
| `subject_id` | `customer-42` or `null` | User/subject if the grant has one; client credentials may have no end user |
| `audiences` | `["https://api.example.com/orders"]` | RSes allowed to accept the token |
| `scopes` | `["orders:read"]` | Granted permissions |
| `issued_at` | UTC/Unix timestamp | Issuance timestamp |
| `not_before` | UTC/Unix timestamp or `null` | Validity start time when applicable |
| `expires_at` | UTC/Unix timestamp | Expiration deadline |
| `revoked_at` | `null` or timestamp | Revocation status |
| `sender_binding` | Certificate/key data if any | Information to verify sender-constrained tokens |
| `policy_version` | Optional | Supports versioned revocation/permission synchronization policies |

`lookup_key = HMAC-SHA256(k, access_token)` can be stored instead of the bearer token itself to reduce the impact if stored data is leaked. The key `k` must be protected separately, for instance via an appropriate secret manager/HSM, with restricted access permissions and a rotation plan. With genuinely random high-entropy tokens, a suitable cryptographic hash function can also serve as the lookup index; HMAC strengthens the protection boundary when the secret key does not reside in the same data store.

**Note:** Hashing/HMACing the token in the database does not automatically protect sensitive metadata such as `sub`, client, scope, or grant. It remains necessary to control read permissions on the state store, apply appropriate encryption, and protect backups and access logs.

### Token State Transitions

```mermaid
stateDiagram-v2
    [*] --> Issued: AS cấp và ghi thành công
    Issued --> Active: Đạt not_before nếu áp dụng
    Issued --> Expired: Đến expires_at
    Active --> Revoked: Yêu cầu thu hồi hợp lệ
    Active --> Expired: Đến expires_at
    Revoked --> [*]: Hết thời gian lưu giữ
    Expired --> [*]: Hết thời gian lưu giữ
```

The diagram represents **logical states**, without requiring a `status` column update when the clock passes `expires_at`. The AS can compute expiration from the timestamp at introspection time. A revoked/expired token must not be restored to active simply because the AS clears a cache or receives a re-issuance request: if access is needed, a **new** token must be issued after satisfying grant conditions.

To avoid race conditions, writing issuance/revocation state must be atomic within an appropriate transaction scope. When the AS is deployed across multiple regions, a consistency level must be chosen that can meet the product's revocation bounds; slow replication can cause an introspection replica to see stale state.

## 6. Introspection Endpoint: The AS Verifying State for the Resource Server

When the RS receives an opaque token, it cannot rely solely on length or prefix to validate the token. It sends a request to the configured **introspection endpoint** of the AS, per [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662.html).

Example request (illustrative, no real secrets):

```http
POST /oauth/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <rs-client-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<opaque-access-token>&token_type_hint=access_token
```

Important details:

- `token` is a required parameter. `token_type_hint` is an **optional hint** helping the AS optimize lookup and must not be trusted as proof of token type.
- The AS **must authenticate the caller of introspection** and enforce authorization policies; do not allow public clients to arbitrarily probe tokens.
- The RS calls the endpoint over TLS and verifies the server certificate; the endpoint is taken from trusted configuration, not from data input by the token/client.
- The AS returns only metadata the RS is permitted to know. Different RSes may receive differently restricted metadata per AS policy.

Example response when the token is valid and the RS is allowed to view it:

```json
{
  "active": true,
  "token_type": "Bearer",
  "client_id": "storefront-web",
  "sub": "customer-42",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "iat": 1893492000,
  "exp": 1893492900
}
```

`active` is the **mandatory** field per RFC 7662; the remaining fields are optional depending on the implementation. `scope`, when present, is a space-separated string of scopes; `exp`/`iat` represent Unix time seconds. For the RS to accurately check issuer, audience, and expiry, both sides must agree on an **introspection contract** specifying the required fields in the concrete system.

When inactive, not found, expired, revoked, or the RS is not authorized to know about the token, the AS may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

**HTTP 200 does not mean the token is still valid.** The AS should not provide metadata or detailed reasons in the `active: false` case to avoid disclosing information about the token. Meanwhile, if the RS uses wrong authentication credentials to call introspection, the AS may return `401 Unauthorized` for the **introspection request**; this is an inter-service error and does not prove the client's access token was invalid.

### Policy for Computing `active`

An Authorization Service can determine `active` from the following conditions:

```text
active = token tồn tại
     AND token chưa bị thu hồi
     AND grant/client/subject không bị chặn theo chính sách AS
     AND thời điểm hiện tại >= not_before (nếu có)
     AND thời điểm hiện tại < expires_at
     AND yêu cầu introspection đáp ứng chính sách hiển thị của AS
```

This is an **illustrative policy model**, not a mandatory formula of RFC 7662. Different systems may apply different grant, subject, device, or session constraints. `active: true` only asserts that the AS considers the token active in the inspected context; **the RS must still verify audience, scope, and request permissions**.

If the AS is configured to issue a token solely for audience `https://api.example.com/orders`, the Payments API must not accept that token. The AS should restrict disclosing token data to unrelated RSes; even if the Payments API receives metadata, it must still reject it on its own due to wrong audience.

## 7. Illustrating Issuance and Introspection Implementation

The pseudocode below emphasizes responsibility boundaries. The functions `secureRandomBytes`, `hmacSha256`, `tokenStore`, `authenticateOAuthClient`, and `authenticateResourceServer` are hypothetical components; OAuth grant validation, TLS, input validation, HTTP responses, auditing, and rate limiting need to be implemented separately according to standards and appropriate libraries.

### 7.1. Issuing an Opaque Access Token

```javascript
async function issueOpaqueAccessToken(request, context) {
  const client = await authenticateOAuthClient(request);
  const grant = await validateGrant(request, client);

  // Không cấp scope ngoài những quyền client/grant được phép có.
  const scopes = await approvedScopes(client, grant, request.scope);
  const audience = await approvedAudience(client, grant, request.resource);

  if (scopes.length === 0) {
    throw new OAuthError("invalid_scope");
  }
  if (!audience) {
    throw new OAuthError("invalid_target"); // Ví dụ khi dùng RFC 8707.
  }

  const now = Math.floor(Date.now() / 1000);
  const ttl = 900; // 15 phút: giá trị ví dụ, tùy chính sách.
  const rawToken = base64url(secureRandomBytes(32));
  const lookupKey = hmacSha256(context.tokenLookupSecret, rawToken);

  await tokenStore.insert({
    lookupKey,
    clientId: client.id,
    grantId: grant.id,
    subjectId: grant.subjectId ?? null,
    scopes,
    audiences: [audience],
    issuedAt: now,
    expiresAt: now + ttl,
    revokedAt: null,
  });

  // Chỉ trả token sau khi bản ghi trạng thái đã được lưu thành công.
  return {
    access_token: rawToken,
    token_type: "Bearer",
    expires_in: ttl,
    scope: scopes.join(" "),
  };
}
```

The code above intentionally does not infer username or permissions from the token handle. `approvedAudience` must verify that the resource is allowed for the client/grant and AS policy; it must not simply issue a token for whatever URL the client supplies. For sender-constrained tokens, records and responses must follow the chosen binding mechanism.

### 7.2. Introspecting a Token

```javascript
async function introspectOpaqueToken(request, context) {
  // Sai xác thực RS là lỗi endpoint (401/403 tùy chính sách),
  // không phải kết quả active:false do token client không hợp lệ.
  const rs = await authenticateResourceServer(request);

  const rawToken = request.form.token;
  if (typeof rawToken !== "string" || rawToken.length === 0) {
    throw new ProtocolError("invalid_request");
  }

  const lookupKey = hmacSha256(context.tokenLookupSecret, rawToken);
  const record = await tokenStore.findByLookupKey(lookupKey);

  // Không phân biệt token không tồn tại, hết hạn hay bị thu hồi.
  if (!record) return { active: false };

  const now = Math.floor(Date.now() / 1000);
  const valid =
    record.revokedAt === null &&
    now < record.expiresAt &&
    (record.notBefore == null || now >= record.notBefore) &&
    await isGrantStillAllowed(record.grantId);

  if (!valid) return { active: false };

  // AS có thể ẩn hoàn toàn trạng thái token khỏi một RS không liên quan.
  if (!canIntrospectForAudience(rs, record.audiences)) {
    return { active: false };
  }

  return {
    active: true,
    token_type: "Bearer",
    client_id: record.clientId,
    sub: record.subjectId ?? undefined,
    scope: record.scopes.join(" "),
    aud: record.audiences,
    iss: context.issuer,
    iat: record.issuedAt,
    exp: record.expiresAt,
  };
}
```

In a production system, `isGrantStillAllowed` may need to check client, subject, session/grant status, or policy version; a failed query **must not default to `true`**. Calling the database on every introspection is one option, which can be optimized with caching and an invalidation mechanism while maintaining the state freshness target.

The pseudocode only handles successful queries; state store errors or timeouts must become an appropriate **introspection infrastructure error**, never returning `active: true`. Returning `active: false` on backend errors can also mislead the RS into thinking the token was revoked; operational failures should be distinguished from verified state decisions.

## 8. Token Revocation: Responsibility for Changing State

The Authorization Service is the natural point for revoking a reference token or grant. Per [RFC 7009](https://www.rfc-editor.org/rfc/rfc7009.html), an authorized client can request token revocation at the revocation endpoint:

```http
POST /oauth/revoke HTTP/1.1
Host: auth.example.com
Authorization: Basic <oauth-client-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-token>&token_type_hint=access_token
```

The AS checks that the caller has authority over the token/grant and applies the revocation policy. A valid request is processed with a success result even if the token no longer exists or was already inactive, to reduce token-probing capability. Do not use the revocation endpoint as an API for arbitrary clients to look up whether a token exists.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client/Admin hợp lệ
    participant AS as Authorization Service
    participant S as Token Store
    participant E as Cache invalidation
    participant RS as Resource Server

    C->>AS: Thu hồi token/grant
    AS->>S: Đánh dấu revoked hoặc cập nhật grant
    S-->>AS: Đã ghi trạng thái
    AS->>E: Phát sự kiện vô hiệu cache (nếu hỗ trợ)
    AS-->>C: Kết quả thu hồi thành công
    RS->>AS: Introspection tiếp theo
    AS->>S: Kiểm trạng thái hiện tại
    S-->>AS: Revoked
    AS-->>RS: active=false
```

The **revocation scope** must be clearly defined:

- Revoking **a single access token**: at minimum, the corresponding access token stops working per AS policy.
- Revoking a **refresh token** or **authorization grant**: whether related access tokens are simultaneously revoked depends on the token type and AS policy; this must be designed and tested clearly.
- Locking a **client or account**: the AS can invalidate related tokens/grants via a list or high-level status check, with a defined propagation latency.
- Revocation **due to suspected token exposure**: in addition to changing state, anomaly monitoring, session restrictions, and evaluating related tokens may be required.

**Revocation at the AS does not automatically take effect immediately at every RS.** An RS caching `active: true` can still accept the token until the TTL expires, unless the cache is reliably invalidated. If the AS runs multiple replicas with sync lag, a replica may also return stale state.

### Race Between Introspection and Revocation

For example, the RS introspects at `10:00:00` and receives `active: true`, while the revocation request is written at `10:00:01`. The in-flight request may be allowed based on pre-revocation information. That is a question of **check-time semantics** and consistency, not solved merely by updating a `revoked_at` column.

For systems with very tight revocation bounds, it is necessary to define: **from when** a revocation command is considered effective, tolerance for in-flight requests, maximum TTL, replication lag, and fail-closed conditions when state cannot be verified.

## 9. Caching and Fault Tolerance of the Authorization Service

The reference token verification path can experience heavy load. If an RS receives 10,000 requests/second and introspects every request, the AS can receive equivalent traffic from that RS alone. Multiple RSes combined put pressure on the AS and token store.

A simple estimation model, **for preliminary planning only**:

```text
introspection_qps ≈ api_request_qps × (1 - introspection_cache_hit_ratio)

Ví dụ:
  api_request_qps = 10.000
  cache_hit_ratio = 90%
  introspection_qps ≈ 1.000
```

The formula assumes one introspection step per API request before considering caching; in reality, it also depends on the number of RSes, distinct tokens, shared cache keys, batch behavior, anonymous requests, and gateway caching. For capacity forecasting, real traffic distribution must be measured.

### 9.1. Common Cache Layers

| Cache Layer | Benefit | What to Guard Against |
| --- | --- | --- |
| **RS cache of introspection responses** | Reduces round trips and AS load | Delayed revocation until cache expires or is invalidated |
| **AS cache of token metadata** | Reduces direct reads to the token store | AS may return stale status if internal cache is not invalidated |
| **State store replicas** | Increases scalability and redundancy | Revoked status may not yet have synchronized to all replicas |
| **Permission/grant cache at AS** | Reduces recomputation of grant policies/permissions | Client/subject was disabled, yet cached permission copy is stale |

When determining the time for revocation state to reach the RS, **every layer that may hold stale information** must be considered, not only the RS TTL. If multiple cache/replica layers sit in series, observed latency can increase; the actual bound depends on how the layers coordinate and the invalidation mechanism.

For an `active: true` response, the RS should bound the TTL by `exp` (if required by contract) and the product's revocation latency limit:

```text
ttl = max(0, min(configured_ttl, exp - now - safety_margin))
```

Cached metadata does not replace the RS checking expiry, audience, scope, and business permissions on each request. Do not use cache beyond `exp`; do not extend TTL indefinitely just because the AS is temporarily failing.

### 9.2. When the Authorization Service Experiences Failures

| Failure | Recommended Behavior | Explanation |
| --- | --- | --- |
| AS cannot connect to token store | Return an appropriate upstream/temporary error; do not fabricate `active: true` | Insufficient evidence to verify the token |
| RS calls introspection with wrong credentials | AS returns an authentication error to the RS; RS handles as an infrastructure/config error | Do not conclude the user's token is invalid solely from this `401` |
| Token store/AS timeout | Bounded wait time, controlled retries, circuit breaker | Avoid causing a retry storm |
| An AS replica has stale revocation state | Apply designed consistency policy or invalidation mechanism | Must measure revocation delay against system targets |
| RS has **still-valid** cache | May use per risk policy and TTL | Do not reuse expired cache |
| RS lacks reliable data | Deny access; typically return a temporary error like `503` | Avoid failing open when verification cannot be performed |

The AS needs separate operational targets for `/token`, `/introspect`, and `/revoke`: they have different load profiles, data paths, and criticality levels. Track p50/p95/p99 latency, error rate, throughput, RS authentication errors, inactive token query ratio, sync lag, and the time from revocation to the first rejection at the RS.

## 10. Security of the Authorization Service Interfaces and Data

The following measures support defense in depth:

### 10.1. Protecting Access Tokens

- Generate handles using a CSPRNG with adequate entropy; do not use auto-incrementing IDs or user-identifying information.
- Use TLS on all transport channels, verify certificates, and restrict where tokens appear.
- Do not log `access_token`, `refresh_token`, or `Authorization` header values in application logs, tracing, analytics, or error reports.
- Protect the token store, backups, and access permissions; consider lookup hashes/HMACs to avoid storing raw bearer tokens.
- Design minimal TTL, scope, and audience; consider sender-constrained tokens such as mTLS or DPoP when context requires replay protection.

### 10.2. Protecting Introspection

- Require RS authentication; restrict permissions per RS, and do not allow under-privileged clients to probe tokens.
- Perform input validation and token size limits; enforce rate limits and monitor token-probing behavior.
- Do not disclose detailed reasons for `active: false`; share only the minimum metadata needed by the RS.
- Use trusted endpoint configuration instead of taking URLs from tokens/clients to prevent SSRF and redirection to untrusted sources.
- Have a mechanism to distinguish endpoint errors from inactive token state; do not equate an introspection `401` with an API `401`.

### 10.3. Protecting Administration and Auditing

- Control permissions to modify token issuance policies, grant scopes/audiences, revoke tokens, or lock clients.
- Record audit logs for failed or successful issuance/revocation events using **identifiers that do not disclose the bearer token**, such as an internal token ID or protected HMAC.
- Separate introspection credentials, token issuance credentials, and administrative credentials; apply least privilege.
- Maintain a rotation policy for secrets used in token lookup, RS authentication, and data encryption, while avoiding breaking lookup of currently valid tokens.

**Note on JWTs:** If the AS simultaneously issues JWT access tokens to some RSes, local signature verification at the RS may not use the introspection path. In that case, the AS must manage signing keys, JWKS rotation, and a suitable revocation strategy if early revocation is required. With opaque reference tokens, state lookup and introspection authorization are central.

## 11. Design Case: Orders API and Payments API

Suppose the system has these components:

```text
Authorization Service     https://auth.example.com
Orders Resource Server    https://api.example.com/orders
Payments Resource Server  https://api.example.com/payments
OAuth Client              storefront-web
```

The client requests a token to read orders and the AS issues:

```json
{
  "access_token": "<opaque-handle>",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
```

The AS stores the logical metadata:

```json
{
  "client_id": "storefront-web",
  "sub": "customer-42",
  "aud": ["https://api.example.com/orders"],
  "scopes": ["orders:read"],
  "expires_at": "<time-of-issue-plus-600s>",
  "revoked_at": null
}
```

The system handles the following situations:

| Situation | What does the AS do? | What must the RS do? |
| --- | --- | --- |
| Client calls `GET /orders/123` | Introspection returns `active: true` and metadata if still valid | Check audience, scope, and owner of order `123` |
| Client uses the same token at Payments API | May withhold status disclosure from Payments, depending on AS policy | **Reject** due to audience mismatch, even if the token is still active |
| Account owner is locked | Updates grant/token state or related policy mechanism | Receives new status from AS or invalidation; does not trust cache beyond limits |
| Token expires | `active: false` on state lookup | Reject; do not use cache past `exp` |
| RS calls introspection using an old client secret | Returns authentication error to that RS | Fail closed and raise an operational alert; do not treat all user tokens as invalid |
| AS cannot reach the token store | Cannot make a reliable state decision | Use still-valid cache only if policy allows; otherwise deny |
| Client uses `orders:read` token to create an order | AS may still consider the token active | Reject due to missing `orders:write` |

If the Payments API requires revocation status to take effect within 5 seconds, the design team cannot just choose "opaque token" — they must determine the total update time across the **token store, replicas, AS cache, RS cache, and event emission mechanisms**. A 30-second cache without invalidation does not meet that target.

## 12. Checklist for Implementing the Authorization Service

### OAuth Contract and Token Issuance

- [ ] Define supported grants, allowed client types, client authentication mechanisms, and corresponding security requirements.
- [ ] AS issues tokens according to approved scope/audience; do not accept arbitrary `resource` or scope values.
- [ ] Access token is an unpredictable value with a clear TTL, returned only after state is persisted successfully.
- [ ] Distinguish access tokens, refresh tokens, and ID tokens; protect each type according to its role.

### Introspection and RS Boundaries

- [ ] Introspection is allowed only for authenticated and authorized RSes/callers.
- [ ] Return `active: false` for inactive tokens; do not disclose sensitive metadata in this case.
- [ ] Agree precisely on the metadata fields the RS is required to verify, especially `aud`, `scope`, `exp`, and `iss` when needed.
- [ ] The RS verifies audience, scope, and business permissions itself; do not treat `active: true` as full permission.
- [ ] Distinguish RS authentication errors from inactive token responses.

### Operations, Revocation, and Security

- [ ] Define when revocation takes effect, the scope of grant/token revocation, and latency bounds at the RS.
- [ ] Cache TTL is bounded; caches/replicas and invalidation events have a consistent design.
- [ ] Provide redundancy for the AS and token store, timeouts, bounded retries, circuit breakers, and fail-closed behavior.
- [ ] Do not store/log raw bearer tokens where unnecessary; protect lookup hashes/HMACs, metadata, secrets, and backups.
- [ ] Test network errors, AS `401`/`5xx`, expired tokens, wrong audience, missing scope, and revocation between multiple requests.
- [ ] Have metrics for performance, errors, cache, and **actual time for the RS to stop accepting revoked tokens**.

## 13. Self-Check Questions

**1. The Authorization Service returns `active: true` for a token intended for the Orders API. May the Payments API accept the token?**

No. The Payments API must check the token's audience. `active: true` does not substitute for access authorization at the right target resource.

**2. The AS uses a database to store `expires_at` but has no `status: expired` column. Is that design wrong?**

No. Expiration can be computed at introspection time based on the timestamp; a background job to update status for every expired token is not mandatory.

**3. A client sends an arbitrary token to introspection, and the AS returns HTTP `200` with `{"active": false}`. Does this prove the token existed previously?**

No. The AS should return the same inactive result pattern for nonexistent, expired, revoked, or unauthorized-to-view tokens, avoiding token enumeration.

**4. When the RS uses wrong introspection credentials and the AS returns `401`, can the client be told “your token has been revoked”?**

No. That is an authentication error between the RS and AS; the RS should deny access and handle it as an operational error, without asserting the state of the client's token.

**5. The AS writes revoked immediately, but the RS caches metadata for 20 seconds. Is revocation guaranteed to take effect at the RS within 2 seconds?**

No. Without an invalidation mechanism and appropriate consistency, the RS can continue relying on its still-valid cache.

**6. Why should the AS not let RSes query the token database directly by default?**

An introspection API allows the AS to retain control over the caller, hide unnecessary schemas/metadata, protect data, and change storage without having to modify every RS. Direct access is appropriate only with a specifically designed trust and operational model.

**7. Does a system with only self-verifying JWTs still need an Authorization Service?**

An AS or equivalent component is still needed to issue JWTs, decide scope/audience, and manage clients/grants and signing keys. The RS may not call introspection on every request, but token authorization and lifecycle management functions still exist.

## 14. Reference Standards

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): roles of AS, RS, client, token endpoint, grants, and scopes.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): how bearer tokens are presented and risks of token theft/exposure.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): introspection protocol, `active` field, authentication requirements, and information protection.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): revocation endpoint and token/grant revocation semantics.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): binding tokens to a target Resource Server.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): OAuth 2.0 security recommendations and authorization flows.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html) and [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): sender-constrained token mechanisms.

> **Conclusion:** The Authorization Service is where decisions are made to **issue, maintain, and revoke the validity** of opaque access tokens, while providing a trusted introspection interface for Resource Servers. For the system to be secure, **scope/audience policies, the state store, caller authentication, caching, revocation synchronization, and incident handling** must work together. Introspection results are input facts; the Resource Server remains responsible for deciding access permissions on specific resources.
