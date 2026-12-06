# Issuing Access Tokens

In OAuth 2.0, the **Authorization Server (AS)** is responsible for evaluating an authorization request, deciding whether the client is granted access, and then **issuing an access token** for the client to present to the **Resource Server (RS)**. If the token is issued in **opaque** format, the client and RS cannot reliably infer authorization information by reading the token string themselves. The AS needs to store or manage a mapping from the token to its state and metadata; the RS typically verifies via **token introspection**.

This lesson belongs to the **Authorization Server** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. The focus is the process of **issuing access tokens securely**: verifying client and grant, determining subject/scope/audience, generating a high-entropy opaque token, persisting state, returning the token per protocol, controlling lifetime, refresh, revocation, and ensuring subsequent introspection reflects the AS's decision.

## 1. Issuing an access token is an authorization decision, not just generating a random string

Suppose a `sales-portal` app wants to call `orders-api` to read orders. Before issuing a token, the AS must determine at least:

- **Who is requesting?** Which client is calling the token endpoint, what authentication mechanism is it registered with, and is it allowed to use the corresponding grant?
- **Where is authorization coming from?** With Authorization Code, the request must rest on a valid authorization code and bindings from the authorization transaction; with Client Credentials, permissions rest on policies for the client.
- **Who or what does the token represent?** Is the subject a user, organization, service, or another context? Do not assume every access token has a logged-in user.
- **What can it do?** The actually granted scope may be **smaller** than the scope the client requested.
- **Where can it be used?** The audience/resource must match the receiving API and AS policy, not an arbitrary value imposed by the client.
- **Until when can it be used?** Lifetime and early invalidation conditions must fit risk and policy.

Only when conditions are satisfied does the AS issue the access token and return it over a protected channel. If not met, the token endpoint returns an appropriate error, **without issuing a token with broader default permissions**.

| Component | Role at issuance time |
| --- | --- |
| Client | Sends token request per permitted grant and protects the received result. |
| Authorization Server | Verifies request, client/grant, decides scope/audience, generates token, stores validity, and returns response. |
| Resource Owner | May participate in login/consent in user-involved flows; does not participate in all grant types. |
| Resource Server | Does not issue tokens; receives and verifies tokens later before protecting resources. |

## 2. General flow from grant to access token

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization Server
    participant DB as Token State Store
    participant RS as Resource Server
    C->>AS: POST /token (grant + thông tin cần thiết)
    AS->>AS: Xác thực client nếu cần; kiểm tra grant và ràng buộc
    AS->>AS: Tính scope, audience, subject, thời hạn
    AS->>AS: Sinh opaque access token bằng CSPRNG
    AS->>DB: Lưu fingerprint/token handle và metadata (atomic)
    DB-->>AS: Lưu thành công
    AS-->>C: 200 access_token, token_type, expires_in, scope
    C->>RS: Authorization: Bearer opaque-token
    RS->>AS: Introspection (RS được cấp quyền)
    AS->>DB: Tra trạng thái token
    DB-->>AS: Chưa hết hạn, chưa bị thu hồi, metadata
    AS-->>RS: active + metadata phù hợp
    RS->>RS: Kiểm tra aud, scope, quyền truy cập tài nguyên
```

In practice, client authentication may occur in a separate layer; issuance and token persistence steps may be carried out by multiple services. Even so, the core requirement is **never returning success for a token that the verification system cannot later recognize**. If persisting issuance state fails, the AS must return an error and not confirm the token as usable.

## 3. Common grants and evidence the AS must verify

OAuth 2.0 specifies multiple authorization grant mechanisms. The token endpoint must not accept a grant merely because the request writes the right `grant_type` name.

### 3.1. Authorization Code combined with PKCE

Suitable for user-facing apps, including web apps and many public clients. The user is sent to the authorization endpoint; after signing in and approving per policy, the client receives an **authorization code** and exchanges it for an access token.

Example token request (dummy values):

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=code_example_once&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&client_id=sales-portal&code_verifier=example-pkce-verifier
```

**Syntactic illustration only, not an executable PKCE transaction**: an actual `code_verifier` must satisfy length/character set requirements and match the `code_challenge` sent when starting authorization. Crucial conditions the AS must verify:

1. Code exists, is **unused**, unexpired, and was issued to the **right client**.
2. `redirect_uri` in the code exchange request (when required by the transaction) matches the value bound at authorization time; callbacks and redirects are strictly validated.
3. **PKCE**: recompute the challenge from `code_verifier` using the bound method, preferring `S256`; reject when the verifier is invalid.
4. Authenticate confidential clients via registered methods; for public clients, `client_id` **is not secret proof** for authenticating the client.
5. The code is **consumed once** atomically, preventing two concurrent requests from exchanging the same code.
6. The issued token reflects only the subject, scope, audience, and bindings approved in the authorization transaction.

If the code is expired, wrong client, wrong PKCE, or already used, the AS returns an appropriate error (typically `invalid_grant`). Do not return internal reasons or secret code contents to the caller.

### 3.2. Client Credentials

Backend services can request tokens to call APIs **on behalf of the application itself**, without a real-time user consent step:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <base64url-khong-phai-vi-du-bat-buoc>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory.read
```

The header above is a placeholder showing credential placement, **not a valid Basic string**; in implementation, `Basic` uses standard base64 of the `client_id:client_secret` pair encoded per HTTP Basic rules, or another client authentication method registered with the AS (e.g., `private_key_jwt`/mTLS). Client Credentials is typically intended for **confidential clients** capable of reliable authentication.

The AS must authenticate the client, verify the client has permission to use `client_credentials`, which scopes are granted, and which audience is allowed. Do not arbitrarily assign a user subject; if issuing a subject claim, interpret it consistently per the system's service/client model.

### 3.3. Refresh Token

If a client was issued a refresh token and policy permits renewal, the client sends the refresh token to the **token endpoint** to obtain a new access token:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=refresh_example_secret&client_id=sales-portal
```

The AS must verify the refresh token is genuine, unexpired, not revoked, bound to the right client, and meets designed additional constraints. If refresh token rotation is used, exchanging an old refresh token for a new one must have an appropriate **atomic mechanism and reuse detection**. Scope during refresh must not **expand beyond the originally granted scope** merely by the client changing the request; the AS may re-issue a narrower scope due to policy changes.

Refresh tokens **must not be sent to Resource Servers**. Not every grant or client receives a refresh token; for example, a Client Credentials response typically should not contain a refresh token per OAuth 2.0.

## 4. AS determines scope and audience before issuing

Scope and audience are two independent axes:

- **Scope**: actions the client is permitted to request, such as `orders.read`, `orders.write`.
- **Audience/resource**: API expected to accept the token, such as `orders-api`. Audience may be an identifier or URI depending on the AS/RS contract.

For example, the client requests `orders.read orders.write` but was approved for only `orders.read`. The AS must issue the exact valid scope, or reject if policy cannot be met. The AS must not copy the client's requested scope verbatim while ignoring granted permissions.

| Input | AS must check against | Authorization outcome |
| --- | --- | --- |
| Client requests scope | Client's registered scopes, user consent, current permissions, business policy | Granted scope set, without expanding beyond valid permissions |
| Client requests resource | Resources client is permitted to request and AS manages | Specific audience, recognized by corresponding RS |
| Subject/user | Login and authorization transaction, org groups/permissions, and constraints | Trusted `sub`/subject context |
| Lifetime policy | Client type, grant, data/action risk, revocation requirements | `issued_at`, `expires_at`, session limits |

If the AS supports **OAuth 2.0 Resource Indicators (RFC 8707)**, the client can pass `resource` to specify the API target, e.g.:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders.read&resource=https%3A%2F%2Forders.example.test%2F
```

This request only illustrates the `resource` field; **actual client authentication** via registered mechanism is still needed. The AS is not required to support RFC 8707; if supported, it must validate allowed targets and map to a consistent audience. Do not take an arbitrary URL sent by a client and implicitly grant access to any Resource Server.

**Crucial rule:** the Resource Server must not treat `scope=orders.read` as permission to read all orders. The API still must verify tenant, record ownership, and access policy at call time.

## 5. Generating opaque access tokens securely

With opaque tokens, the token value should be an **unpredictable secret**, generated from a cryptographically secure random number generator (CSPRNG). The value has high entropy, contains no personal information, and has no predictable relationship between tokens.

Conceptual workflow:

1. After approving the grant, generate at least **256 random bits** (a conservative choice for bearer tokens).
2. Encode into a URL-safe string (e.g., unpadded base64url) or token format defined by the AS. For example, 32 random bytes typically produce 43 base64url characters.
3. Enforce uniqueness at the storage layer; in the extremely rare case of collision, regenerate and handle errors safely.
4. Do not concatenate `client_id`, email, permissions, `user_id`, or issuance timestamp in predictable form into the raw token without a reviewed security design.
5. Return the token to the client only **after** mandatory metadata has been successfully persisted.

Example pseudocode using built-in cryptographic primitives of the runtime:

```text
function issueOpaqueAccessToken(approvedGrant):
    policy = resolveEffectivePolicy(approvedGrant)
    assert policy.clientAllowed
    assert policy.scopesAllowed
    assert policy.audienceAllowed

    rawToken = secureRandomBytes(32)
    tokenValue = base64urlNoPadding(rawToken)
    lookupKey = HMAC_SHA256(serverSecret, tokenValue)

    record = {
        lookupKey: lookupKey,
        clientId: policy.clientId,
        subject: policy.subject,
        scopes: policy.scopes,
        audiences: policy.audiences,
        issuedAt: now(),
        expiresAt: now() + policy.ttl,
        revokedAt: null,
        status: "active",
        grantContext: policy.boundContext
    }

    persistAtomically(record)  // thất bại: không trả token
    return { access_token: tokenValue, token_type: "Bearer",
             expires_in: policy.ttl, scope: join(policy.scopes, " ") }
```

This is **architectural pseudocode**, not a complete OAuth library. A real system needs a consistent point-in-time clock, storage error handling, key mapping, rate limiting, auditing, client bindings, and single-use refresh/code transactions. `HMAC_SHA256` with a server-side secret is one way to create a **lookup key without exposing the raw token**; if using another approach, it must still be demonstrated that stored data does not expose the bearer secret. Do not hard-code `serverSecret` in source code.

### Why avoid storing raw tokens?

An opaque bearer token is a secret that can be used to call APIs. If the database or logs are breached and store raw tokens, anyone with a copy can attempt to present still-valid tokens. The AS can store a **fingerprint** (e.g., an HMAC of the token under a private key) for lookup; when introspection receives a token, the system computes the same fingerprint and looks up the record. Protect the HMAC key independently of the database, restrict access to records, and keep tokens out of logs.

Using a fingerprint does not replace **TLS**, database permissions, or token revocation. On the other hand, if the token already has strong enough entropy, a lookup hash does not make the token "predictable"; the decisive factor is how tokens are generated, stored, and used.

## 6. Minimum metadata and consistency when persisting tokens

A typical opaque token record needs enough information for the AS to verify and return appropriate metadata to the RS:

| Record field (example) | Meaning |
| --- | --- |
| `token_hash` / `lookup_key` | Lookup key derived from the secret value presented by the client. |
| `client_id` | Client issued the token. |
| `subject` | Related subject if any; must interpret grant type accurately. |
| `scope` | Officially granted permissions. |
| `audience` | Target Resource/API. |
| `issued_at`, `expires_at` | Issuance and expiration timestamps. |
| `revoked_at` / status | Revocation or early invalidation status. |
| `authorization_context` | Bindings to session, grant, tenant, consent, or appropriate policy. |
| `binding` (if any) | Sender-constrained token binding info such as mTLS/DPoP by design. |

Some systems also store `token_family_id`, login session, policy version, audit trail, or TTL deletion info. Do not assume all fields above must be returned to the client or RS; **internal storage** and **introspection data** require separate authorization.

States must be unambiguous: **active**, **expired**, **revoked**, optionally with suspended or invalid per business needs. The `expired` state can be computed from time without periodically updating every record. When revocation and introspection occur concurrently, the design must define sufficiently strong consistency to meet revocation latency requirements.

## 7. Returning an OAuth 2.0 compliant token response

After successful issuance, the token endpoint typically returns JSON over HTTPS:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_demo_DYkWd3y7yGL",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read"
}
```

The token value and `expires_in` here are illustrative only. In OAuth 2.0, `access_token` and `token_type` are required fields in a successful issuance response; `expires_in` is recommended. If the granted scope **differs from the client-requested scope**, `scope` must be returned so the client knows the actual permissions; the AS may return `scope` even when unchanged.

The response may include `refresh_token` **if** grant and policy permit. Refresh tokens must be generated, bound, stored, and revoked under dedicated rules; do not equate them with access tokens. Do not return secret contents, internal records, HMAC keys, or unnecessary details.

Set `Cache-Control: no-store` and `Pragma: no-cache` so intermediaries do not cache responses containing tokens. The AS must use TLS, avoid writing tokens to access logs, traces, or analytics, and handle CORS/redirects according to registered client policies.

## 8. Token lifetime, rotation, and permission changes

The AS selects access token lifetime based on risk level and business requirements, such as shorter tokens for sensitive APIs. There is no universal mandatory lifetime for all systems.

- **Expiration (`expires_at`)**: introspection must reflect that the token is inactive once past expiration, regardless of the client still holding the token string.
- **Early revocation**: the AS may change token state due to logout, policy violation, locked account, or suspected token leak.
- **Refresh token rotation**: client exchanges refresh token and can be issued a new access token along with a new refresh token; the AS must manage old token lifecycles and detect reuse per policy.
- **Permission changes**: if a user loses the `orders.read` permission, the system must decide whether old tokens are revoked, introspection recomputes status, or the RS checks dynamic permissions. Do not assume metadata remains immutable until expiration safely enough.
- **Session/consent**: if a token is tied to a session or user consent, ending the session/revoking consent must link to token validity per AS rules.

For example, the AS issues a 15-minute TTL opaque access token at 08:00. At 08:04, the user logs out; the AS marks the token revoked. Subsequent introspection calls can return `active: false`. Yet if the RS previously cached `active: true` for 30 seconds, **token acceptance after revocation still depends on RS cache TTL and policy**. Thus, concrete targets for invalidation latency are required, rather than relying solely on the AS supporting a revocation endpoint.

## 9. Relationship between issuance and introspection

Opaque tokens do not self-contain claims for independent verification by the RS. Per **RFC 7662**, the introspection endpoint lets AS-authorized components determine whether a token is active and retrieve permitted metadata.

Example sent by RS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <xac-thuc-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_demo_DYkWd3y7yGL&token_type_hint=access_token
```

This is an example of **field placement**, not a request with real credentials. The introspection endpoint must be protected; how the RS authenticates depends on AS configuration, not necessarily HTTP Basic. The `token_type_hint` field is only a hint and must not be trusted as proof that the token is of that type.

Response when the token is active may be:

```json
{
  "active": true,
  "scope": "orders.read",
  "client_id": "sales-portal",
  "sub": "user-123",
  "aud": "orders-api",
  "token_type": "Bearer",
  "exp": 1795000900
}
```

The `exp` timestamp is a dummy value. **Only `active` is a core field** under RFC 7662; other fields depend on configuration. The AS should provide sufficient metadata that the RS is permitted to know in order to check issuer/audience/scope and policy. The AS must limit returned information according to the introspecting party's permissions, preventing any RS from probing tokens and data belonging to other resources.

When a token does not exist, is expired, revoked, or the RS is not authorized to know detailed status, the appropriate response is typically:

```json
{
  "active": false
}
```

**The Resource Server must make its own authorization decisions** after introspection. The AS confirms the token is active and supplies related metadata, yet `scope=orders.read` does not mean the user can read all orders; the RS must check tenant, owner, and business rules.

## 10. When should the AS issue JWTs instead of opaque tokens?

The AS can issue **JWT access tokens** when the system requires the RS to verify signatures and claims locally to reduce introspection dependency. The two approaches have trade-offs:

| Aspect | Opaque access token | JWT access token |
| --- | --- | --- |
| Issuance | AS generates secret token, stores mapping/state. | AS creates claims then signs with a protected signing key. |
| Verification at RS | Typically introspection via AS or trusted check mechanism. | RS verifies signature with trusted key and checks claims. |
| Revocation | AS can return `active: false`, though RS cache can delay detection. | Valid signature does not show post-issuance revocation; extra mechanism needed for early revocation. |
| Metadata privacy | Raw token does not publicly reveal scope/subject/audience. | Signed JWT typically has readable payload; should not contain sensitive data. |
| Operational cost | State store, introspection availability, cache, and revocation policy. | Private key management, JWKS, rotation, JWT standard checks, and key incident plan. |

**Both require audience, scope, lifetime, and verification at the RS.** JWT is not inherently more secure than opaque. If a JWT is used as a bearer token, anyone capturing the unexpired token string can still try to replay it; a signature does not authenticate the HTTP sender.

If using JWT access tokens per **RFC 9068**, the AS and RS must agree on token profile, issuer, audience, typ, algorithms, keys, required claims, and handling token type confusion. Do not use an OpenID Connect ID token instead of an access token at APIs.

## 11. Safe token endpoint error handling

The AS must reject clearly without leaking secrets or internal details when issuance fails:

| OAuth code | Example cause | Desired behavior |
| --- | --- | --- |
| `invalid_request` | Missing required parameter, duplicate parameter, or malformed format. | Return client error; do not issue token. |
| `invalid_client` | Client authentication failed or client requiring authentication cannot be identified. | Return appropriate error, typically HTTP 401 when auth header used, limiting info disclosure. |
| `invalid_grant` | Authorization code expired, wrong PKCE, already used; refresh token revoked. | Reject grant; do not issue token. |
| `unauthorized_client` | Client is not permitted to use the requested grant. | Reject grant even if client authenticated successfully. |
| `unsupported_grant_type` | AS does not support the stated grant. | Do not try to guess an alternative grant. |
| `invalid_scope` | Scope invalid, unrecognized, or exceeds policy. | Reject or handle scope per agreed protocol rules and policy. |
| `invalid_target` (if supporting RFC 8707) | Requested resource is invalid or disallowed. | Reject unsupported audience/resource. |

Example token endpoint error:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_grant"
}
```

Do not return a partial access token when state persistence fails. Internal infrastructure errors (database, HSM, KMS, policy service) must be responded to and monitored appropriately; do not convert them into "valid grant" or attempt to issue unmanaged tokens. Use rate limiting and monitoring to stop brute-forcing of client authentication, authorization codes, and refresh tokens.

## 12. Fault-tolerant design of the issuance service

The Authorization Server is a central component; errors at the token endpoint can prevent clients from obtaining new tokens even while the RS continues serving already-issued tokens. Important operational requirements:

1. **Durable and consistent state store**: persist tokens and single-use consumption state for authorization codes/refresh tokens in appropriate transactions; avoid duplicate issuance due to race conditions.
2. **AS availability**: redundancy mechanisms, token issuance error monitoring, bounded retries, and timeouts; do not widen permissions because the policy system is temporarily unavailable.
3. **CSPRNG and key/secret management**: use only trusted system cryptographic primitives, protect HMAC secrets, JWT signing keys, and client credentials.
4. **Old token cleanup**: schedule deletion of expired state per required retention period, while not prematurely deleting data needed for investigation or refresh-token reuse detection per policy.
5. **Secret-free auditing**: record grant/deny decisions, client, grant, resource, time, correlation ID, and safe-level reason; do not log raw access tokens, authorization codes, or refresh tokens.
6. **Reconciling issuance and verification**: track metrics for issued tokens, token endpoint errors, introspection calls returning `active: false`, revocation delay, and RS cache hits (if available).

### Illustrative incident: database write fails after token generation

Suppose the AS generates a random opaque string, yet fails to write the `token_hash` record with scope/audience/expiration into the state store. If the AS still returns `200 OK` with that token, the client receives a token the RS cannot introspect. The system produces hard-to-trace errors and can encourage unsafe workarounds.

**Correct behavior:** treat the issuance transaction as failed, do not return the access token, emit secret-free audit/metrics, and let the client handle bounded service errors. If the request is retried, the AS must safely manage single-use authorization code or refresh token state; avoid "token issued but response lost" causing two processing branches to create inconsistent tokens.

## 13. End-to-end example: issuing an opaque access token for `orders-api`

Suppose client `sales-portal` completed Authorization Code + PKCE for user `user-123`, requesting `orders.read orders.write`, while the user was approved only for `orders.read`.

1. The AS checks the single-use authorization code, client, PKCE, and code expiry; if wrong, returns `invalid_grant`.
2. The AS checks client policy, user consent/permissions, and audience `orders-api`; determines the final scope is **`orders.read`**.
3. The AS generates an opaque token via CSPRNG, e.g., dummy string `opq_example_QvN3...`; computes lookup key and stores metadata: `client_id=sales-portal`, `sub=user-123`, `aud=orders-api`, `scope=orders.read`, `expires_at`, active status.
4. After persistence succeeds, the AS returns `access_token`, `token_type=Bearer`, `expires_in`, and **`scope=orders.read`**, since the actual scope differs from the initial request.
5. Client calls `orders-api` with `Authorization: Bearer ...`. RS introspects with AS; AS verifies fingerprint, expiry, and status, then returns permitted metadata.
6. RS checks audience/scope and permission to view the specific order before returning data. If the token is revoked at minute 2, AS changes state so subsequent introspection reflects `active: false`; how fast RS stops accepting still depends on approved caching.

### Mistakes to avoid

- Issuing tokens before finishing grant validation and persisting state.
- Using `Math.random()`, timestamps, counters, or guessable info as access tokens.
- Copying client-requested `scope`/`resource` verbatim without checking permissions.
- Using a refresh token or ID token instead of an access token when calling APIs.
- Letting the AS return `active: true` for expired or revoked tokens due to buggy cache/state logic.
- Allowing any client to introspect another client's tokens and read sensitive metadata.
- Treating database/introspection failures as a reason to skip verification.
- Forgetting policy for already-issued tokens when accounts are locked, consent is revoked, or org permissions change.

## 14. Self-check

1. Why is generating 256 random bits not by itself enough to properly **issue** an opaque access token?
2. What must the AS verify before exchanging an authorization code for an access token in Authorization Code + PKCE?
3. If a client requests `orders.read orders.write` but is only granted `orders.read`, what must the token response indicate?
4. Why cannot `audience` be decided solely from an arbitrary URL sent by the client?
5. If a token was revoked while the RS caches `active: true`, what requirement must the AS and RS agree on regarding revocation detection time?
6. Why is storing a fingerprint of an opaque bearer token more useful than storing the raw token string in the state store?
7. How does issuing JWTs instead of opaque tokens affect key infrastructure, introspection, and revocation?
8. If persisting token state fails, what should the Authorization Server return and why?

**Takeaway:** issuing an access token is the result of **grant verification + permission decision + secure token generation + consistent state management**. With opaque access tokens, the Authorization Server must coordinate closely with the Resource Server via introspection so decisions on scope, audience, lifetime, and revocation are enforced correctly. Caching and fault tolerance must be designed alongside the acceptable risk level, not patched in arbitrarily after the system goes live.

**Standard references:** RFC 6749 (OAuth 2.0 Authorization Framework), RFC 6750 (Bearer Token Usage), RFC 7636 (PKCE), RFC 7009 (Token Revocation), RFC 7662 (Token Introspection), RFC 8707 (Resource Indicators), RFC 9068 (JWT Profile for Access Tokens), and RFC 9700 (OAuth 2.0 Security Best Current Practice).
