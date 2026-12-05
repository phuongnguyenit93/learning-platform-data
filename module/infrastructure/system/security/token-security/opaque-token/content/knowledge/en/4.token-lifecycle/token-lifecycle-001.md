# Token Generation

**Chapter:** Token Lifecycle  
**Module:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

In OAuth 2.0, **access token generation** is the step where the Authorization Server (AS) issues an access credential after verifying a valid authorization request. If the access token is **opaque**, the token string the client receives does not self-disclose identity, permission scope, or expiration date; that information is managed by the AS and provided to the Resource Server (RS) through a trusted mechanism such as **token introspection**.

A long random token is only a *secret identifier*. To become a meaningful and secure access token, the AS must also bind it to the **client, subject, granted permissions, target resource, lifetime, and revocation status**. This lesson goes from the token issuance request to the complete token record, how the token is delivered to the client, and how to ensure the RS can verify the token throughout its entire lifecycle.

## 1. Token generation starts from an authorization grant decision

Suppose the application `orders-web` wants to call the `orders-api` API on behalf of an employee. A successful user login is not enough for the application to be allowed to read all orders; the AS must also determine whether the request matches the client, user, authorization scope, and target API.

A typical issuance flow includes:

1. **Receiving a valid grant.** For example, the client exchanges a PKCE-verified authorization code, or a service uses `client_credentials` when there is no direct user.
2. **Authenticating the client according to client type.** Confidential clients use their registered authentication method. Public clients must not treat a `client_secret` embedded in the app as a trustworthy secret.
3. **Evaluating the issuance policy.** Determining the identity/context, actual granted scopes, target resource, lifetime, and protection conditions.
4. **Generating an unpredictable opaque value.** Using a cryptographically secure pseudorandom number generator (CSPRNG) with sufficient entropy.
5. **Persisting server-side state at the AS.** Creating a record linking the token value with metadata, lifetime, active state, and revocation information.
6. **Returning the token over a protected channel.** Only responding with success once the AS has ensured the required state is saved or can be verified consistently.
7. **RS verification upon use.** The RS receives the bearer token from the client, introspects the token if the architecture requires it, and then enforces API permission checks.

Token issuance can only begin after the AS has a **valid authorization basis**. An endpoint that generates tokens from a `user_id` or `client_id` declared by any caller creates a severe vulnerability if there is no corresponding authentication and approval step.

### Who is responsible for token generation?

| Component | What can it do? | Do not confuse with |
|---|---|---|
| **Authorization Server** | Evaluates grants/policies, generates and issues tokens, manages state and introspection. | An arbitrary API claiming the right to issue tokens just because it knows `sub`. |
| **OAuth Client** | Requests tokens using an allowed flow and safeguards the received token. | Creating a string itself and claiming the AS granted authorization. |
| **Resource Server** | Verifies tokens and permissions before returning resources. | Issuing access tokens to clients on behalf of the AS. |
| **Resource Owner** | Authenticates and approves permissions when required by the flow. | Directly writing claims or choosing an unlimited TTL. |

## 2. What components make up an opaque token?

An opaque token typically consists of **two parts in two different places**:

- **Token value handed to the client**: a secret, high-entropy string that cannot be guessed from previous tokens and does not self-contain the claims needed by the RS. Example format: `opa_x7Q2...`.
- **State and metadata managed by the AS**: a record describing whom the token was issued to, which API it can call, what permissions it has, what its lifetime is, and whether it is currently active.

An illustrative data model:

| AS-side field | Role |
|---|---|
| `token_digest` | Hash/HMAC digest used to look up the token; avoids storing the raw token when unnecessary. |
| `client_id` | Client receiving the token, e.g., `orders-web`. |
| `subject_id` | Associated user or subject, if the grant has such a subject. |
| `grant_id` | Link to the authorization grant or authorization session to support group revocation. |
| `scopes` | The scopes *actually approved*, e.g., `orders:read`. |
| `audiences` | Resources allowed to receive the token, e.g., `orders-api`. |
| `issued_at` and `expires_at` | Issuance and expiration timestamps. |
| `status` or `revoked_at` | Active/revoked state. |
| `token_type` | E.g., `Bearer`, or sender-binding information when an appropriate implementation exists. |

This is a **design model**, not a mandatory OAuth 2.0 database schema. The AS can implement it using SQL, a key-value store, distributed memory, or a dedicated state service. Regardless of storage method, the RS needs an authoritative mechanism to know whether the token is still valid.

**Note:** `subject_id` may be absent in grants without a user, such as some `client_credentials` cases. A fake user identity should not be assigned to a service token.

## 3. Generating a sufficiently unpredictable opaque token string

### 3.1. Use entropy from a cryptographic random source

An attacker does not need to know the token's contents; merely *guessing an active token* is enough to use it if the token is a bearer token. Therefore, do not generate tokens using:

- Auto-incrementing IDs, emails, `user_id`, timestamps, or combinations of predictable values.
- General-purpose random functions intended for simulation or UI.
- Fixed strings, hashes of user information alone, or low-entropy data encoded in Base64.

Use the operating system's **CSPRNG** or a trusted cryptography library. A common design uses **32 random bytes (256 bits)** encoded in Base64URL to about **43 characters without padding**. This is a design example with a large safety margin, not a rule that every opaque token must be exactly 256 bits.

```text
random_bytes = CSPRNG(32 bytes)         # 256 bit ngẫu nhiên
token_value  = BASE64URL_NO_PADDING(random_bytes)

# Client nhận token_value. Bản ghi phía server lưu dấu băm/định danh tra cứu.
```

**Encoding does not create entropy**: turning a predictable string into Base64URL only makes it look harder to read, not more secure. A prefix such as `opa_` can help classify tokens in operations, but it **is not a secret** and does not replace the random portion.

### 3.2. Ensure tokens are unique

With 256 random bits, the probability of an accidental collision at practical scale is negligible. However, the data store should still have a **unique constraint** for the token lookup digest. If a collision occurs, the AS regenerates a new value within a reasonable retry limit, rather than overwriting the old token record.

Do not reuse the same token to represent two grants with different scopes or audiences. Reusing values creates ambiguity in state, revocation, and audit logs.

### 3.3. Keep the raw secret only where truly needed

One storage approach is keeping `HMAC_SHA256(k, token_value)` as the lookup key. When receiving a token for introspection, the AS computes the HMAC on the received string and finds the corresponding record. **The AS does not need to store the raw token** if all verification operations can use that lookup digest.

```text
token_value  = secure_random_token()
lookup_key   = HMAC_SHA256(server_lookup_key, token_value)

persist(lookup_key, metadata, expires_at, status = "active")
return_to_client(token_value)           # Chỉ gửi giá trị thô qua kênh bảo vệ
```

The HMAC key must be managed like a secret key, with restricted access and a key rotation plan. Rotating the lookup key needs to preserve the ability to look up unexpired tokens according to policy (e.g., supporting key versions during a transition period). Direct SHA-256 hashing may also suffice for **truly random, high-entropy tokens**, but HMAC reduces the ability to correlate lookup digests if only the record store is leaked.

Do not write `token_value` into logs, APM, traces, exceptions, analytics, or URLs. If technical tracking is needed, use a non-secret internal record ID or an access-restricted identifier.

## 4. Attaching permissions and constraints at issuance

The unpredictability of the token string only protects against **forgery by guessing**. A token's permissions depend on the metadata and policies approved by the AS.

### 4.1. Scope: Client requests, AS decides what to grant

Suppose the client requests `orders:read orders:write`. If the user and client are only allowed to read, the AS must grant at most `orders:read` or reject the request per policy. **Do not copy requested scopes verbatim into the token record** without verification.

A conceptual rule:

```text
granted_scopes =
    requested_scopes
    ∩ allowed_scopes_for_client
    ∩ allowed_scopes_for_subject_or_grant
    ∩ policy_scopes_for_resource
```

Depending on AS policy, the intersection of scope sets may be a necessary but insufficient condition; for example, the AS must also check roles, account status, client type, authentication level, or multi-tenant rules. If the grant has no user, the AS applies the policy of the corresponding service identity.

**Scopes differ from record-level permissions:** `orders:read` allows performing read-type operations, but does not automatically allow a user to read orders of another department. The RS must still enforce business authorization checks.

### 4.2. Audience: Tokens intended for the right resource

A token for `orders-api` should not be used to call `payments-api`, even if both APIs trust the same AS. The AS needs to determine the **granted resource/audience** based on the grant, client registration, and policy. The RS must match the audience against itself.

In OAuth 2.0, how the target resource is requested depends on the AS and profile in use. **RFC 8707 Resource Indicators** defines the `resource` parameter for the Client to state the desired resource, such as `https://orders.example.test`. One should not assume every AS understands a custom parameter named `audience`.

If introspection returns `aud`, the RS must check that the value contains an allowed audience. If the security contract requires an audience and the result is missing this field, the RS needs to reject per policy rather than guessing that the token was issued for it.

### 4.3. Lifetime: Balancing usability and blast radius

The AS sets `issued_at` and `expires_at` according to the **server clock** and defined policy. The lifetime should not be chosen arbitrarily by the Client, nor stored in an ambiguous local time format.

```text
issued_at  = current_server_time_utc()
ttl        = policy_ttl(client, scopes, audience, risk_context)
expires_at = issued_at + ttl

assert ttl > 0
assert ttl <= configured_max_ttl
```

For example, the AS chooses an access token lifetime of **10 minutes** for a tightly controlled API; this is an illustrative number, not an OAuth 2.0 default TTL. More sensitive permissions may require shorter TTLs, faster revocation mechanisms, and more frequent online verification.

The `expires_in` response field is the **number of seconds of validity**; introspection may return `exp` as a Unix epoch timestamp. Do not confuse them. Clock skew between services must be handled within bounded limits; it does not permit extending token lifetimes arbitrarily.

### 4.4. Should a refresh token be issued?

An access token and a refresh token are **two different types of credentials with different purposes**. The AS may issue a refresh token depending on client type, grant type, risk, and policy, but it is not mandatory. If issued, the refresh token needs to be generated and stored/managed with commensurate protection, bound to the client/grant, and have expiration, rotation, or sender-constraining policies where appropriate.

**Refresh tokens are only used with the AS**, and must not be sent to a Resource Server in the `Authorization` header. Systems that need to reduce refresh token reuse risk must have a replay detection mechanism, such as refresh token rotation and revoking the token family when reuse is detected per policy.

## 5. End-to-end opaque access token issuance flow

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant DB as Token Store
    participant RS as Resource Server
    C->>AS: POST /token với grant hợp lệ
    AS->>AS: Xác thực client và grant
    AS->>AS: Đánh giá scope, audience, TTL
    AS->>AS: Sinh opaque token bằng CSPRNG
    AS->>AS: Tính dấu tra cứu của token
    AS->>DB: Lưu trạng thái + metadata + hạn sử dụng
    DB-->>AS: Lưu thành công
    AS-->>C: access_token, token_type, expires_in, scope
    C->>RS: Authorization: Bearer <opaque token>
    RS->>AS: POST /introspect + xác thực RS
    AS->>DB: Tra cứu dấu token, trạng thái, hết hạn
    DB-->>AS: Bản ghi và metadata
    AS-->>RS: active + các trường được phép trả về
    RS->>RS: Kiểm audience, scope, thời hạn, nghiệp vụ
    RS-->>C: Trả tài nguyên nếu được phép
```

### Token endpoint request and response example

The backend client already has a valid authorization code bound with PKCE. The client sends a token request over HTTPS:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <xacthuc-client-gialap>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=CODE_EXAMPLE&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&code_verifier=VERIFIER_EXAMPLE
```

The AS must verify that the code has not been used, has not expired, belongs to the right client, matches the redirect URI, passes PKCE verification, passes client authentication if required, and meets other issuance conditions. **Example values are placeholders** and cannot be used as real authorization codes or verifiers.

After successfully generating and storing the opaque token, the AS returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opa_EXAMPLE_RANDOM_VALUE",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
```

The `access_token` field is a secret string to protect, `token_type` describes how it is used, `expires_in` is in seconds, and `scope` expresses the granted permission scope when needed. The token response may contain additional fields depending on the grant/AS profile; do not infer that `refresh_token` is always present.

Example of an *AS-side* record (structural illustration only; the lookup digest is not a real HMAC result):

```json
{
  "token_digest": "DIGEST_EXAMPLE_NOT_REAL",
  "client_id": "orders-web",
  "subject_id": "user-123",
  "grant_id": "grant-456",
  "scopes": ["orders:read"],
  "audiences": ["orders-api"],
  "issued_at": "2026-12-05T02:00:00Z",
  "expires_at": "2026-12-05T02:10:00Z",
  "status": "active"
}
```

This is **internal** metadata, not a JSON embedded inside the opaque token. In a real product, the AS may encode/store the schema differently as long as security invariants and validity checks are met.

### After generation: What does the RS see?

The client sends the bearer token to `orders-api`:

```http
GET /orders HTTP/1.1
Host: orders.example.test
Authorization: Bearer opa_EXAMPLE_RANDOM_VALUE
```

The RS calls the introspection endpoint published by the AS and protected using appropriate RS authentication:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <xacthuc-resource-server-gialap>
Content-Type: application/x-www-form-urlencoded

token=opa_EXAMPLE_RANDOM_VALUE&token_type_hint=access_token
```

The AS returns only metadata appropriate for the RS's introspection permissions, for example:

```json
{
  "active": true,
  "client_id": "orders-web",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1796436600
}
```

At this point, the RS must check `active`, `aud`, `scope`, lifetime, and business permissions itself before granting access. A token with `active: true` **is not enough** to automatically allow access to every API. When the AS cannot find the token, or the token has expired or been revoked, the introspection response is typically `{"active":false}`. If the AS encounters a network error, timeout, or RS authentication error, that is a **lookup failure**, not `active: true`.

## 6. Designing consistency right at issuance time

An easy mistake to make is **returning the token before the state record has been successfully persisted**. The client gets the token string, yet when the RS immediately calls introspection it receives `active: false` because the AS cannot find the record.

The issuance flow must clearly define the commit point:

1. Validate the grant and policies.
2. Generate a unique token value and prepare metadata.
3. Write the record to a store capable of validity checking, handling unique collisions and grant state.
4. Confirm the write succeeded according to the designed consistency level.
5. Only then return the token to the Client.

If issuing from an authorization code, **marking the code as used** must be coordinated atomically with the token exchange workflow to prevent two concurrent requests from using the same code. A transaction or appropriate synchronization mechanism needs to prevent double redemption; do not rely solely on checking `used == false` and updating later.

If persisting the token fails, the AS returns an appropriate error **without leaking the raw token**. If the client times out after the AS has successfully persisted the token, the client may not receive the token; retry mechanisms must rely on grant/idempotency properties supported by the AS. Do not assume resending the same authorization code will issue another token; codes are single-use.

### Multi-cluster AS and replication lag

In a distributed system, a token just issued on node A may not yet be visible during introspection on node B if the database replicates asynchronously. This is a **read-after-write consistency** failure.

Mitigation approaches include reading from a store with appropriate consistency guarantees, routing lookups to the region with the latest state, or waiting for required commit/replication before publishing the token as valid. Do not "fix" this bug by treating a not-yet-found token as active.

Testing token issuance should include the scenario of **calling the API immediately after receiving the token** to detect distributed consistency bugs.

## 7. Designing revocation, caching, and fault tolerance right from token generation

Secure token generation requires deciding early on how a token will *stop* being valid.

### Revocation and expiration

The AS needs a mechanism to update `revoked_at`/`status` or grant state, along with a process to clean up expired data per retention policy. **Physically deleting the record is not the only way to revoke**; what matters is that introspection stops returning `active: true` once the token is expired or revoked.

RFC 7009 describes the token revocation endpoint. The specific issuance and revocation model depends on the AS; some systems revoke a single token, an entire grant, or a group of related tokens during an incident.

### Introspection caching and reaction time

If the RS caches an `active: true` result for 30 seconds, the AS revoking the token may not affect the RS until the cache expires or receives an invalidation signal. Therefore, choosing the token's `ttl` and the **introspection cache TTL** are two separate decisions:

```text
cache_ttl <= min(
    introspection_cache_policy_ttl,
    token_expires_at - current_time
)
```

For sensitive APIs, you can use a very short TTL, introspect on every request, or emit cache invalidation events. Each approach trades off revocation latency, AS load, and fault tolerance. Do not cache `active: true` past the token's expiration.

### AS or token store unavailability

When introspection times out, the RS has no fresh evidence to allow access. The security-appropriate default policy is **fail closed**: do not turn a network error into `active: true`. Cached results that are **still valid according to TTL, expiration, and policy** may be used if the system intentionally supports that, but do not extend cache indefinitely just to avoid transient errors.

The AS needs timeouts, query limits, scalability, error-rate monitoring, bounded retries, and state-store protection mechanisms. Generating tokens with a good CSPRNG does not help if introspection frequently fails or returns inconsistent state.

## 8. Comparing opaque token generation and JWT access token generation

| Criterion | Opaque access token | Self-contained JWT access token |
|---|---|---|
| Value handed to Client | Usually a random string with no readable claims. | Token with header/payload/signature; signed JWT payload is usually readable. |
| Where permission metadata lives | In an authoritative record or state at the AS. | Signed claims inside the JWT, optionally paired with other state data if required by architecture. |
| Main generation step | CSPRNG, store lookup digest and metadata, establish state. | Construct claims, determine allowed algorithm/key, sign token, set `iss`, `aud`, `exp`, etc. |
| RS verification | Usually calls introspection or checks an authoritative state store. | Usually verifies signature and claims locally using appropriate public keys/JWKS. |
| Early revocation | AS changes state; RS sees it once sufficiently fresh info is received. | Local signature check does not inherently know the token was revoked; requires extra mechanisms or short lifetimes. |
| Operational dependencies | Token store and introspection must withstand traffic and failures. | Key/signing management, key rotation, and verification key distribution; typically fewer queries to the AS. |

**Token format does not determine the OAuth flow.** The same Authorization Code or Client Credentials grant can result in an opaque access token or a JWT, depending on AS design. Self-contained JWTs can also be introspected in a stateful system, and opaque tokens do not strictly always require HTTP introspection if the RS has another authoritative lookup mechanism.

## 9. Common mistakes when generating tokens

| Mistake | Consequence | How to avoid |
|---|---|---|
| Generating tokens from timestamps/IDs or a weak random generator. | Attackers guess valid tokens. | Use a CSPRNG with sufficiently high entropy. |
| Only Base64-encoding a patterned string. | Token looks unreadable but remains predictable. | Generate random secrets before encoding. |
| Copying Client-requested scopes without verification. | Token is granted excessive permissions. | Compute granted scopes based on client, grant, subject, and policy. |
| Not binding audience or RS not checking audience. | Token is used cross-API. | Determine the target resource at issuance and verify it at the RS. |
| Letting the Client decide `expires_at`. | Token lives too long, hard to revoke and control. | TTL is determined by AS policy. |
| Storing or logging bearer tokens in raw form. | Data leak equals access leak. | Minimize secret storage locations, use HMAC/hashes for lookup, exclude tokens from logs. |
| Returning the token before state persistence succeeds. | Client gets a token but RS cannot verify it. | Commit the record and grant state before responding with success. |
| Ignoring atomicity when exchanging an authorization code. | One code can be exchanged multiple times under race conditions. | Guarantee one-time code usage via transactions/synchronization. |
| Not accounting for cache during token revocation. | Revoked tokens continue to be accepted temporarily by the RS. | Bound cache TTL, have an invalidation policy, and measure revocation latency. |
| Treating AS timeout as a valid token. | Bypasses the authentication layer during outages. | Fail closed or use unexpired cache under controlled policy. |

## 10. Checklist and self-check questions

When designing an opaque access token issuance feature, you can review:

1. Are the Grant and Client authenticated and approved before issuance?
2. Is the token generated with a CSPRNG, sufficient entropy, never reused, and never logged?
3. Does the AS determine scope, audience, subject/client, and TTL by policy?
4. Are the lookup digest, metadata, state, and grant changes persisted consistently before returning the token?
5. Can the RS check `active`, audience, scope, expiration, and business permissions?
6. Are behaviors for revocation, introspection caching, network errors, and token store outages clearly defined?

**Scenario 1:** An engineer creates a 60-character string `base64(user_id + timestamp)`. Is the token secure? **No.** Length and Base64 do not turn predictable inputs into secrets. A CSPRNG is required.

**Scenario 2:** The AS issues a token with `scope=orders:read`, `aud=orders-api`. The RS `payments-api` receives this token and sees introspection return `active: true`. Should it be accepted? **No.** The token is not intended for `payments-api`.

**Scenario 3:** The AS generates a token, returns HTTP 200, and writes to the DB afterward. The client immediately calls the API, but introspection returns `active: false`. Where is the bug? **The commit order during token generation** failed to ensure state was readable before the token was published.

**Scenario 4:** The AS revokes a token immediately, but the RS caches `active: true` for 45 seconds. Can it be guaranteed that the RS rejects all requests right after revocation? **No**, unless there is a guaranteed cache invalidation mechanism or the RS checks fresh state in time.

## 11. Takeaways

- **Opaque token generation = generate unpredictable secret + decide permissions + persist authoritative state + issue securely**.
- The Authorization Server decides which client/subject the token represents, its **scope**, **audience**, lifetime, and revocation mechanism. The raw token does not present this information itself.
- Bearer tokens must be protected because anyone possessing a valid token can use it; for high replay-protection requirements, consider sender-constrained tokens such as mTLS/DPoP alongside token policies.
- Consistency when writing state **before** issuance and the ability to introspect immediately afterward are part of correctness.
- Right from token generation, the entire lifecycle must be designed: **use → verify → expire/revoke → clean up state**.

### Standards References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
