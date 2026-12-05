# Token Issuance

In the **Token Lifecycle** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, this lesson explains how an **Authorization Server (AS) issues an opaque access token in OAuth 2.0**: validating the authorization request, determining the subject and access scope, generating an unpredictable token value, persisting state, returning the result to the client, and allowing the Resource Server (RS) to verify the token using **introspection**.

Token issuance is the moment the system turns a valid authorization request into a **credential with bounded permissions and lifetime**. The quality of issuance decisions directly affects every subsequent step: token usage, audience/scope checks, caching, expiration, revocation, and fault tolerance.

## 1. What does token issuance mean?

In OAuth 2.0, an **access token** is a credential a client uses to access protected resources. **Token issuance** is the AS's job of generating and returning an access token after processing a valid request that complies with issuance policies.

With an **opaque access token**, the client and RS must not rely on the token string's structure to infer identity or access permissions. The AS manages the information corresponding to the token and can return status and metadata to the RS through an introspection endpoint.

For example, the client only sees a value similar to:

```text
access_token = "8Crlr4yeYhYfN7nVhZJuXyT6A2c0lP43cI6lp6O1tdM"
```

This is an illustrative string, **not an active token**. Values can take other forms because OAuth 2.0 does not mandate a specific opaque string format.

Three concepts to keep separate:

| Concept | Role |
| --- | --- |
| **OAuth grant** | The authorization basis used to request a token, e.g., authorization code or client credentials |
| **Access token** | The credential the AS issues to the client to call APIs within allowed scope |
| **Token introspection** | How the RS asks the AS whether a token is still valid and what metadata it has |

The grant does not dictate whether the token must be JWT or opaque. With the same grant, the AS can issue an access token in one of several formats, depending on configuration and the contract with the RS. This lesson focuses on **the issuance process for server-stateful opaque access tokens**.

## 2. Participants and responsibilities during issuance

| Component | Responsibility |
| --- | --- |
| **Resource Owner** | The subject that owns/controls access rights; may participate in the authorization step depending on the grant |
| **Client** | Initiates the token request using a supported OAuth flow and protects the received credential |
| **Authorization Server** | Authenticates parties per the grant, applies policies, issues tokens, and manages state |
| **Token store** | Stores token references and metadata or the data the AS needs for verification and revocation |
| **Resource Server** | Receives the access token on an API request, verifies validity, and enforces permissions on the resource |

The token store can be a database, key-value store, or internal AS data architecture. **Opaque** does not require the AS to use a specific token table; however, to illustrate state management and revocation, this lesson uses a model where the token has an AS-side lookup record.

### When does the AS issue a token?

The AS can issue access tokens across multiple grant types:

- **Authorization Code Grant**: the client exchanges an authorization code issued during user authorization; PKCE protects the code exchange. Client authentication is required according to client type and AS policy.
- **Client Credentials Grant**: a confidential client authenticates with the AS and requests a token for configured permissions, typically for machine-to-machine tasks.
- **Refresh Token Grant**: when policy permits, the client uses a valid refresh token to request a new access token; the AS may rotate the refresh token.

Other flows or extension grants may exist, but **every issued token must still undergo grant, client, permission, lifetime, and target-audience checks**. A token should not be issued just because a request contains a `client_id` value or an authorization code string.

## 3. Opaque access token issuance flow

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant Policy as Chính sách cấp quyền
    participant Store as Kho trạng thái token
    participant RS as Resource Server

    C->>AS: POST /token (grant, client auth và dữ liệu cần thiết)
    AS->>AS: Kiểm tra request và xác thực theo grant
    AS->>Policy: Xác định chủ thể, scope, audience, TTL
    Policy-->>AS: Quyền có thể cấp / từ chối
    alt Yêu cầu không hợp lệ hoặc không được cấp
        AS-->>C: OAuth error response
    else Được phép cấp
        AS->>AS: Tạo opaque token bằng CSPRNG
        AS->>Store: Ghi tham chiếu token + metadata + trạng thái
        Store-->>AS: Xác nhận ghi thành công
        AS-->>C: access_token, token_type, expires_in, scope
        C->>RS: API request + Bearer access token
        RS->>AS: Introspection (RS tự xác thực)
        AS->>Store: Tra trạng thái, expiry, revocation
        Store-->>AS: Token metadata
        AS-->>RS: active + metadata được phép
        RS->>RS: Kiểm tra audience, scope và quyền tài nguyên
    end
```

A key point is that **the AS must have a reliable basis to verify the token before considering issuance successful**. If the system relies on a token store for introspection, the AS must ensure the record can be looked up under the committed consistency level before returning the token as a usable credential.

## 4. First step: verifying the token request

The token endpoint is typically called via `POST` over **TLS**, with data encoded as `application/x-www-form-urlencoded`. Checks differ by grant; do not collapse everything into "the client logged in, so that's enough."

### 4.1. Example: issuing a token with the Client Credentials Grant

Inventory Worker is registered as a confidential client and is permitted to read the Reports API.

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <base64-client-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=reports%3Aread&resource=https%3A%2F%2Freports.example.test%2F
```

The AS needs to confirm:

1. Client authentication succeeds with the client's registered method (e.g., client secret basic, mTLS, or private key JWT).
2. The client is allowed to use `client_credentials`.
3. `reports:read` is a valid scope and can be granted to this client.
4. `https://reports.example.test/` is an allowed resource.
5. Other policies, such as whether the client is locked or environment-restricted, are satisfied.

The `resource` parameter is a **Resource Indicator** per RFC 8707, used when supported by the AS. Do not introduce parameters unsupported by the AS into an OAuth integration and treat the request as compliant.

### 4.2. Example: issuing a token with the Authorization Code Grant

An application has completed the user authorization step and is exchanging an authorization code:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=authorization_code&code=<authorization-code>&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&code_verifier=<pkce-verifier>
```

This example does not show all forms of **client authentication**. For confidential clients, the token request typically also needs the registered client authentication method. For public clients, a client secret that cannot be kept confidential must not be required. The AS must verify the code, lifetime, code ownership, associated client, redirect URI when applicable, and PKCE verifier; an authorization code must be enforced as single-use.

**Fundamental difference:** The Authorization Code Grant brings authorized user permissions into the issuance context; the Client Credentials Grant primarily brings workload/client permissions into the issuance context. Opaque tokens can be issued in both cases.

### 4.3. Returning an error instead of issuing a token with wrong permissions

Some OAuth token endpoint error codes per RFC 6749:

| Error | Example meaning | How to handle |
| --- | --- | --- |
| `invalid_request` | Missing required field or malformed request | Fix the request |
| `invalid_client` | OAuth client authentication failed | Check authentication method or credentials |
| `invalid_grant` | Authorization code/refresh token invalid, expired, or mismatched binding | Re-initiate a valid flow |
| `unauthorized_client` | Client is not permitted to use the requested grant | Update client policy |
| `unsupported_grant_type` | AS does not support the grant type | Choose a supported grant |
| `invalid_scope` | Requested scope is invalid or exceeds granted permissions | Adjust permission scope |

Example:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_scope"
}
```

The exact HTTP status code depends on the case; for instance, `invalid_client` with HTTP authentication may use `401 Unauthorized` with an appropriate `WWW-Authenticate`. A rejected request **must not produce an active access token**.

## 5. Policy deciding whom the token is issued to and for what purpose

After authenticating the request, the AS determines **grant metadata** and **token metadata**. The attributes below typically affect the decision:

| Attribute | Example | Question the AS must answer |
| --- | --- | --- |
| `client_id` | `inventory-worker-prod` | Which application receives the token? |
| `sub` or internal subject | `user-123` / service principal | Which subject are permissions tied to? |
| `scope` | `reports:read` | Which actions are allowed? |
| `aud` / resource | `https://reports.example.test/` | Which APIs are permitted to accept the token? |
| `issued_at` | Time when the AS issues the token | From when does the token exist? |
| `not_before` (if any) | Time when the token becomes valid | Does token usage need to be delayed? |
| `expires_at` | After 900 seconds | When does the token expire? |
| `grant_id` / grant session | `grant-781` | Which authorization decision does the token relate to? |
| `token_type` | `Bearer` | How is the token presented? |
| Revocation status | Initially unrevoked | When revoked, how will the AS verify it? |

These are **modeling** attributes; not all of them are mandatory response fields or claims always present in introspection. Some systems split grant, client, subject, and token across multiple records.

### 5.1. Scope: limiting actions

Suppose a client is permitted `reports:read` but sends a request asking for `reports:read reports:delete`. The AS **must not** grant `reports:delete` merely because the client requested it. Per policy, the AS can reject with `invalid_scope` or compute the appropriate scope set and accurately report the granted scopes. The client must check the actual scope in the token response when needed.

If the `DELETE /reports` endpoint requires `reports:delete`, the RS must still verify that permission at access time. Scope is only one part of authorization, not a substitute for tenant checks or per-record permissions.

### 5.2. Audience: limiting where it is used

A token intended for the Reports API **is not automatically valid at the Payments API**. The AS should bind tokens to a specific resource/audience, especially when the same AS issues tokens for multiple RSs.

Example:

```yaml
client_id: inventory-worker-prod
granted_scopes:
  - reports:read
audiences:
  - https://reports.example.test/
# Chỉ là mô hình minh họa metadata, không phải schema OAuth tiêu chuẩn.
```

The RS must check the audience when the verification contract provides appropriate metadata. If it cannot determine that the token is meant for that RS, the RS must not assume every active token works for it.

### 5.3. Subject: user identity or service?

With the Authorization Code Grant, the token usually relates to an authorizing user. With the Client Credentials Grant, **there is no directly logged-in user**; the subject may be a client/service principal depending on the AS profile, and the `sub` field may be absent or have its own semantics.

Therefore, the RS should not write `sub == user_id` logic for every grant. Verification and authorization must rely on the AS's identity contract and the business type the endpoint protects.

### 5.4. Lifetime: bounded principle

The AS sets the issuance time `issued_at` and expiration `expires_at` based on policy. Example:

```text
issued_at  = 2030-01-01T00:00:00Z
expires_at = 2030-01-01T00:15:00Z
expires_in = 900 giây
```

This duration is only a **15-minute example**. Tokens with sensitive scopes or high exposure risk generally need shorter TTLs; the system must also weigh how often clients need to re-request tokens and the AS's capacity.

Expiration is determined server-side, independent of the client modifying `expires_in` or the client's system clock. The RS must apply lifetime policy matching introspection data/trusted configuration.

## 6. How to generate an opaque token securely

After deciding to grant access, the AS needs to generate a value with **strong enough randomness to be practically unpredictable and unguessable**.

### 6.1. Use a CSPRNG and high entropy

A typical implementation:

1. Use a **cryptographically secure pseudorandom number generator (CSPRNG)** from a trusted platform.
2. Generate at least 128 bits of entropy; a popular choice is **32 random bytes (256 bits)** for bearer tokens.
3. Encode into a URL-safe string (such as Base64url without padding) for easy HTTP transport.
4. Check and handle lookup value collisions if the data store requires uniqueness.

Pseudocode example:

```text
random_bytes = secure_random(32)        # 256 bit từ CSPRNG
access_token = base64url_no_padding(random_bytes)
# access_token dài khoảng 43 ký tự khi dùng 32 byte
```

**Do not** use timestamps, auto-incrementing numbers, `Math.random()`, UUIDs without guaranteed randomness, or values derivable from `client_id` to create secure access tokens. There is no need to embed `sub`, `scope`, `aud`, or `exp` directly into the opaque string.

The token in the example is a **bearer credential**: anyone possessing the raw value can present it to request access unless there is additional sender binding. Therefore, the token must be protected at every layer.

### 6.2. Storing the raw token in the store is not mandatory

Instead of storing the raw bearer token string that could leak via backups/logs/DB dumps, the AS can store a one-way derived lookup identifier.

Example:

```text
raw_token = base64url_no_padding(secure_random(32))
lookup_id = HMAC_SHA256(server_secret, raw_token)

store(
  lookup_id = lookup_id,
  client_id = "inventory-worker-prod",
  scope = ["reports:read"],
  audience = ["https://reports.example.test/"],
  expires_at = now + 900 seconds,
  revoked = false
)

return raw_token_to_client_once()
```

When the RS introspects the token, the AS recomputes the HMAC from the raw token sent by the RS to find the record. The `server_secret` key must be managed as a high-sensitivity secret, used consistently across lookup instances, and have a rotation plan. Systems can also use a one-way hash appropriate for truly high-entropy tokens; HMAC adds a layer of protection if the token store is compromised.

This is **a design choice**, not a mandatory requirement of RFC 6749 or RFC 7662. With an HMAC storage model, the lookup key needs a unique constraint and handling for collisions or write failures.

### 6.3. If using sender-constrained opaque tokens

To reduce the impact if a bearer token is copied, systems can use sender-constrained tokens such as **mTLS certificate-bound access tokens** or **DPoP-bound access tokens**, when the AS, client, and RS all support them. At issuance, the AS records a binding to the allowed key/certificate; at usage, the RS additionally verifies proof of possession of that key/certificate.

Even though the token value can remain opaque, sender-constraining mechanisms differ from pure bearer tokens. It is necessary to precisely define how the RS receives metadata and verifies proof; one cannot simply enable mTLS on the AS and assume the RS automatically verifies the binding.

## 7. Persisting state before publishing the token

If the AS issues stateful opaque tokens, generating the token string **is not enough**. The AS must persist information so introspection calls recognize the token accurately.

An illustrative table:

```sql
CREATE TABLE oauth_access_token (
    token_lookup_id   BYTEA PRIMARY KEY,
    client_id         TEXT NOT NULL,
    subject_id        TEXT,
    audience          TEXT[] NOT NULL,
    scope             TEXT[] NOT NULL,
    issued_at         TIMESTAMPTZ NOT NULL,
    not_before        TIMESTAMPTZ,
    expires_at        TIMESTAMPTZ NOT NULL,
    revoked_at        TIMESTAMPTZ,
    grant_id          TEXT
);

CREATE INDEX oauth_access_token_exp_idx
    ON oauth_access_token (expires_at);
```

This table illustrates the idea of storing state; real systems may use multiple tables, indexes, and different access/security policies. A distributed key-value store with TTL can also be used, provided AS instances have an appropriately consistent verification basis.

### Order of operations matters

```mermaid
flowchart TD
    A["Yêu cầu OAuth token"] --> B{"Grant, client và scope/audience hợp lệ?"}
    B -->|Không| X["Trả lỗi OAuth; không cấp token"]
    B -->|Có| C["Tạo opaque token bằng CSPRNG"]
    C --> D["Lập metadata: client, subject, scope, aud, exp"]
    D --> E["Ghi bản ghi token vào kho"]
    E --> F{"Ghi thành công và đủ điều kiện tra cứu?"}
    F -->|Không| Y["Trả lỗi tạm thời; xử lý ghi dở nếu có"]
    F -->|Có| G["Trả access token cho client"]
    G --> H["RS có thể introspect token theo hợp đồng nhất quán"]
```

**Do not return a token that the AS knows has no valid state for verification.** On multi-region or replicated systems, clarify when a record is considered "ready": a successful write on the primary does not guarantee every replica serving introspection immediately sees the record.

Strategies may include reading from a sufficiently consistent source, ensuring *read-after-write*, sticky routing, or an appropriate synchronization mechanism. The goal is to avoid a newly issued token immediately receiving `active: false` just because data has not reached the lookup node.

### Failure after writing but before the client receives the response

There is an unavoidable edge case: the AS successfully wrote the token, but the connection with the client drops before the token response arrives. There may then be **a token record never received by the client**. This is not automatically a vulnerability if the raw string did not leak and the token has a short TTL; the system needs limits on issued token count, cleanup mechanisms, and monitoring.

The client can retry the token request flow if conditions remain valid; **do not assume a retry will receive the exact previous token value**. With a single-use authorization code, a retry may be rejected because the code was already used; the client may have to restart the authorization flow. Recovery design depends on the grant and AS contract; do not arbitrarily allow authorization code reuse to mask network errors.

## 8. Successful response from the token endpoint

After successful issuance, the AS returns an OAuth token response. Example:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opaque-value-generated-by-as",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "reports:read"
}
```

Per RFC 6749, `access_token` and `token_type` are primary fields in a successful response; `expires_in` is recommended so the client knows the lifetime. `scope` must be reported per RFC rules if it differs from the client's requested scope; many ASs still return this field so clients can easily check it. Other fields depend on the grant and AS capabilities.

**Not every token response has a `refresh_token`.** With the Client Credentials Grant, a refresh token **should generally not be issued**. With the Authorization Code Grant, a refresh token is only issued when the AS and authorization policy permit it; it has its own lifecycle, scope, and protection rules.

### How does the client process the response?

- Read `token_type` to use the correct method; for Bearer, send the token in the `Authorization: Bearer ...` header.
- Rely on `expires_in` to cache the token short-term and request a new token before expiration, with a safety margin for network latency and clock skew.
- Respect the **actual granted scope**, without assuming all requested scopes were approved.
- Do not write the token into logs, URLs, analytics, or metrics.
- Do not attempt to decode the opaque token to read authorization data.

The `Cache-Control: no-store` and `Pragma: no-cache` headers help prevent intermediate HTTP caches from retaining the token response; these are important security headers in an OAuth token response. They **do not prohibit** the client application from securely storing the credential according to its designed lifecycle, such as caching in protected memory.

## 9. How is a newly issued token verified by the Resource Server?

Once the client receives the token, issuance only has real value when the RS can verify and make access decisions accurately.

The client calls the API:

```http
GET /v1/reports/inventory HTTP/1.1
Host: reports.example.test
Authorization: Bearer opaque-value-generated-by-as
```

The RS sends an introspection request per RFC 7662. The RS must authenticate itself to the introspection endpoint and use TLS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-rieng-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opaque-value-generated-by-as&token_type_hint=access_token
```

The AS checks the record and policies. Example of a successful response:

```json
{
  "active": true,
  "client_id": "inventory-worker-prod",
  "scope": "reports:read",
  "aud": ["https://reports.example.test/"],
  "token_type": "Bearer",
  "iat": 1893456000,
  "exp": 1893456900
}
```

The two timestamps above are **illustrative Unix seconds**, 900 seconds apart. RFC 7662 requires the `active` field; remaining metadata may or may not be present depending on AS policy and RS permissions. `active: true` does not mean every operation is allowed.

The RS must continue checking:

1. The introspection response comes from a trusted AS and is the result for the received token.
2. The token is valid in the time and policy context.
3. Audience contains the Reports API or satisfies the trusted audience contract.
4. Scope contains `reports:read`.
5. The client/subject has permission to access the **specific report** under business policy.

If the token does not exist, has expired, has been revoked, or the AS does not consider it active, the AS may return:

```json
{"active": false}
```

For a valid introspection request from an authorized RS, HTTP `200 OK` and `active: false` mean **the introspection endpoint processed the request, but the token is inactive**. Timeouts, HTTP `5xx`, or RS authentication errors against the AS are verification errors, not evidence that the token is active.

## 10. States after issuance

```mermaid
stateDiagram-v2
    [*] --> Pending: AS đánh giá yêu cầu
    Pending --> Rejected: Không đạt chính sách
    Pending --> Active: Ghi token thành công, cho phép sử dụng
    Active --> Expired: expires_at đến hạn
    Active --> Revoked: Bị thu hồi trước hạn
    Active --> Inactive: Grant/chủ thể không còn được phép
    Rejected --> [*]
    Expired --> [*]
    Revoked --> [*]
    Inactive --> [*]
```

The states in the diagram are a **conceptual model**; it is not mandatory to have a `status` column with these exact values.

- **Active:** issued token, within lifetime, unrevoked, and meeting AS policies.
- **Expired:** past `expires_at`; must not be accepted even if the record has not been cleaned up yet.
- **Revoked:** revoked early, e.g., suspected credential leak or permissions no longer apply.
- **Inactive:** associated grant or subject disabled per policy.

**Do not reactivate a revoked access token.** When permitted, the client requests a new token through a valid grant. Disabling a client secret and revoking already-issued access tokens are two decisions that may be independent depending on the AS, so both must be checked during incident response.

## 11. Caching and when a token is effective

There are two places commonly cached:

| Cache | Location | Purpose | Risks to manage |
| --- | --- | --- | --- |
| **Access token cache** | Client | Avoid requesting tokens continuously | Using expired tokens, exposing bearer tokens, concurrent renewal requests |
| **Introspection response cache** | Resource Server | Avoid calling the AS for every API request | Accepting stale state after a token has been revoked |

### 11.1. Client caching the received token

If the AS returns `expires_in: 900`, the client can store the token securely and proactively request a new one before the 900 seconds end. For example, with a 30-second safety margin: the client plans to replace the token after about 870 seconds. This is a client-side policy and **does not extend validity at the AS**.

To prevent hundreds of tasks from simultaneously requesting a new token, the client can use a *single-flight* mechanism, add jitter to refresh timing, and bound retries. With client credentials, a new access token is usually obtained by authenticating the client and calling the token endpoint again.

### 11.2. RS caching introspection responses

The RS may cache an `active: true` result briefly, with a cache key tied to the token and verification context (issuer/AS, RS/audience, policy version if needed). The TTL must be capped by the token's remaining lifetime when `exp` is known and the configured TTL.

Example:

- Token lives for 15 minutes.
- RS introspects at second 100 and caches `active: true` for 20 seconds.
- AS revokes the token at second 103.
- During the remainder of the cache window, the RS **may still accept the token** if there is no invalidation mechanism.

Therefore, **instantaneous opaque token revocation at the RS cannot be promised in all cases when results are cached**. Shorter TTLs, invalidation, more consistent state reads, or re-introspecting on sensitive operations help shorten the risk window.

Do not cache timeouts, HTTP 5xx, or RS authentication errors with the introspection endpoint as `active: true`. If there is no valid cached result and the AS cannot verify, the default safe policy is **deny access**, optionally returning a temporary error to the client.

## 12. Error handling during issuance

The issuance system must handle both protocol errors and infrastructure errors.

| Failure point | Example | Expected behavior |
| --- | --- | --- |
| Client/grant authentication | Wrong secret, used code, mismatched verifier | Return appropriate OAuth error, do not issue token |
| Issuance policy | Client requests disallowed audience or scope | Reject or downscope per policy, reflect accurate result |
| Token generation | CSPRNG or entropy source unavailable | Do not fall back to weak randomness; return temporary error |
| Writing to token store | DB timeout, transaction rollback | Do not return success without verifiable state persisted |
| Multi-replica sync | Token written but introspection replica has not received it | Design consistency/read routing; monitor issuance-to-verification lag |
| Sending response to client | Connection drops after token was written | Maintain TTL/cleanup, avoid assuming retry is idempotent |
| Heavy load at token endpoint | Many clients requesting tokens simultaneously | Rate limit, jittered backoff, client-side token caching |
| Credential/token leak | Logs accidentally contain bearer token | Redact sensitive data, restrict log access, rotate/revoke per incident |

### Fault tolerance and choosing trade-offs

In an opaque token architecture, the AS and token store help determine **the availability of issuing new tokens**, while introspection helps determine **the availability of verification** at the RS.

- **Multi-instance AS:** use a shared state/policy store or appropriate distributed mechanism; do not bind tokens to a single instance's RAM if cross-instance access is needed.
- **Replicated token store:** define consistency contracts, especially for newly issued tokens and revocations.
- **Overloaded components:** finite timeouts, connection pooling, bounded retries, exponential backoff + jitter, circuit breakers.
- **RS unable to reach introspection:** fail closed if no policy-valid cached result exists. Do not assume `active: true` without evidence.
- **Token endpoint temporarily down:** clients can use valid access tokens already received; the ability to request new tokens and the ability to use existing ones are separate operations, still depending on whether the RS can verify them.

A system may accept some revocation latency to increase availability, but must **explicitly quantify cache limits and risks** rather than hiding that choice behind technical defaults.

## 13. Security safeguards right at issuance time

Design checklist for the AS:

1. **Issue only after authentication and authorization:** appropriate client authentication; verify grant, code/verifier if any, scope, audience, and policy conditions.
2. **Unpredictable tokens:** use CSPRNG, strong entropy, collision handling, and avoid embedding sensitive data in the opaque string.
3. **Least privilege:** scope/audience per target API, appropriate TTL; do not grant permissions beyond registration.
4. **Protect sensitive data:** TLS, secret manager, never log client secrets, authorization codes, raw access tokens, or refresh tokens.
5. **Protected state store:** restrict access, encrypt, and control backups per threat model; may store HMAC/fingerprint instead of raw tokens.
6. **Ensure verifiability:** token records/metadata must be available for introspection per the consistency contract.
7. **Support expiration and revocation:** AS knows expiration time and has a mechanism to mark inactive; RS must not accept expired tokens.
8. **Verify sender constraints when applicable:** mTLS/DPoP require both AS and RS to understand the same token profile.
9. **Protect the token endpoint:** rate limiting, abuse prevention, anomaly monitoring, and limits on issued token counts.
10. **Monitor incidents without leaking tokens:** measure latency, errors, sync lag, issuance rates, and TTL distribution using non-sensitive metadata.

### What should observability and monitoring record?

Useful metrics:

- Token issuance success/failure counts by `client_id`, grant type, and error category.
- Token endpoint latency at p50/p95/p99; authentication time and token store write time.
- Rejections due to scope/audience, locked client, or invalid grant.
- Active token count and post-expiration cleanup rate.
- Introspection success rate for newly issued tokens; lag from state write to RS verification.
- Effective revocation lag at the RS when caching is used.
- Abnormally repeated token request rate, which may indicate broken client caching or a retry storm.

Log only necessary audit data (e.g., client ID, non-sensitive grant ID, request ID, and decision type). Do not turn `access_token` into metric labels, log messages, or URLs.

## 14. End-to-end example: issuing an opaque token for Inventory Worker

**Problem:** A backend worker needs to call the Reports API every 5 minutes to read inventory for tenant `tenant-A`. The worker runs without a logged-in user and is granted `reports:read` for audience `https://reports.example.test/`.

**Illustrative configuration at the AS:**

```yaml
client_id: inventory-worker-prod
allowed_grant_types:
  - client_credentials
allowed_scopes:
  - reports:read
allowed_resources:
  - https://reports.example.test/
access_token_ttl_seconds: 900
# Cấu hình giả định để học, không phải schema tiêu chuẩn của AS cụ thể.
```

**Issuance progression:**

1. The worker reads credentials from a secret manager and sends a token request over TLS, requesting `reports:read` scope and the Reports API resource.
2. The AS authenticates the client, checks the allowed grant, and confirms the resource/scope are valid.
3. The AS generates 32 random bytes using a CSPRNG and encodes them with Base64url into an opaque access token.
4. The AS persists a lookup fingerprint/HMAC and metadata: `client_id=inventory-worker-prod`, `scope=reports:read`, `aud=https://reports.example.test/`, issuance time, and 15-minute expiration.
5. Once state persistence succeeds and the AS can satisfy the verification contract, the AS returns `access_token`, `token_type=Bearer`, and `expires_in=900`.
6. The worker calls the Reports API with the bearer token. The RS introspects and checks `active`, audience, scope, and permission to read `tenant-A`.
7. When the worker requests `tenant-B` data, the RS rejects it if policy disallows it, **even though the token is still active**.
8. An administrator revokes the token early, and the AS updates state. New introspection calls return `active: false`; if the RS caches results, revocation may take effect with a delay within the configured TTL limit.

### Analyzing edge cases

| Scenario | Expected behavior |
| --- | --- |
| Client also requests `reports:write` without permission | AS rejects or grants only allowed scopes and accurately reports them |
| AS wrote token but failed to return response | Unclaimed record may remain; cleanup by TTL, handle retries per grant |
| Newly issued token introspected via lagging replica | False inactive may occur; must solve consistency rather than skipping verification |
| Token leaked in logs | Revoke token and investigate leak path; fix logging |
| Token reaches 15 minutes but record still exists | Token is no longer active; cleanup can run later |
| RS receives `active: true` but wrong audience | RS must reject |
| RS cannot reach AS and has no unexpired cache | Do not grant access; return an appropriate temporary error |

## 15. How do opaque tokens and JWTs differ at the issuance step?

| Aspect | Stateful opaque access token | Self-contained JWT access token |
| --- | --- | --- |
| Issued value | Unpredictable reference string, no contractually readable claims | Token with claims structure, signed in appropriate JWT/JWS format |
| What the AS manages | Lookup state/metadata, lookup key if using HMAC | Signing keys, claims, and policies; may have additional state |
| RS validity check | Introspection or agreed verification mechanism | Verifies signature, issuer, audience, lifetime, algorithm, and claims |
| Early revocation | AS changes state; RS affected by cache | Usually requires short TTL, denylist, or extra state lookup |
| Risk if credential leaks | Copied bearer token can be used until expiration/revocation | Copied JWT bearer token carries similar risk |
| Ability to change policy mid-lifecycle | Can reflect on next introspection depending on AS state calculation | Signed claims do not change automatically; needs a new token or extra policy checks |

**JWT is not automatically "system-wide stateless".** The AS may still maintain grants/sessions, and the RS may have to check revocation lists. Conversely, **opaque is not automatically more secure than JWT**: security depends on issuance policies, randomness, transport channel, verification, caching, lifetimes, and each system's implementation.

## 16. Consolidation questions

1. Why must the AS authenticate the client and validate the grant before generating an opaque token, even though the client already sent `client_id`?
2. Why do `scope` and `audience` need to be decided at issuance and then checked again at the RS?
3. What benefits does a 32-byte CSPRNG-generated token provide over a token concatenated from a timestamp and client ID?
4. What happens if the AS returns a token before persisting state successfully? In a system with replicas, what problem needs to be solved?
5. What role does `expires_in` in the response play for the client, and why does the RS not trust the client's clock?
6. When client credentials have been revoked, do already-issued access tokens always become invalid automatically? What must be verified at the AS?
7. Why must the RS not turn an introspection timeout into `active: true`?
8. An RS caches introspection results for 30 seconds; how can revocation lag affect decisions?
9. When the AS successfully issues a token but the response is lost, what should the client do and why might retries differ between client credentials and authorization code?

### Takeaways

The **opaque access token issuance** process consists of: authenticating the OAuth request → making the authorization decision (client/subject/scope/audience/TTL) → generating a secure random token → persisting verifiable state → returning the token response over a secure channel. After issuance, the RS must verify the token via introspection, then check scope, audience, and resource permissions.

Good design does not stop at generating a token string: it must synchronously manage state, lifetimes, revocation, caching, and infrastructure failures so a newly issued token can be used with the right permissions at the right time, and safely rejected when no longer valid.

### Reference Standards

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): authorization grants, token endpoint, token response, and errors.
- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients](https://www.rfc-editor.org/rfc/rfc7636): PKCE for Authorization Code Grant.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): RS verifying access token state.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): using and protecting bearer tokens.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): constraining tokens by resource/audience.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): client authentication and mTLS-bound tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained access tokens.
