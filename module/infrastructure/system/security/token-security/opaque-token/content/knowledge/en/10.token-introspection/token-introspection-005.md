# Introspection Responses

## 1. What questions does an introspection response answer?

In OAuth 2.0, a Client receives an **access token** from the **Authorization Server (AS)** and presents it to a **Resource Server (RS)** to access an API. If the AS issues an **opaque access token**, the token string does not provide a format the RS can decode itself to determine permissions, expiration time, or revocation status. The RS typically calls the AS's **token introspection endpoint** to ask about that token.

An **introspection response** is the AS's reply per **RFC 7662**, consisting of one required property, `active`, and potentially containing metadata such as `scope`, `aud`, `client_id`, `sub`, and `exp`. This is data for the RS to evaluate the token, not a guarantee that every request using the token is allowed.

An example: a tasks API receives `Authorization: Bearer opq_72Q_demo`. The AS confirms the token is active and was issued for the tasks API with scope `tasks:read`. The RS still must check whether the user has permission to view the **specific task**.

In the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, reading the introspection response properly is the bridge between topics: **opaque vs. JWT, scope, audience, lifetime, revocation, caching, and resilience**. An RS relying solely on `active=true` or treating HTTP 200 as an allow decision can create serious security bugs.

> **Principle:** `active=true` is a necessary condition in the opaque-token-via-introspection verification model. To allow a request, the RS still must verify **the response source, audience, scope, lifetime, and resource access policy** per its contract with the AS.

## 2. Roles and where the response fits

| Component | Role | Example |
|---|---|---|
| **Client** | Receives a valid access token per OAuth grant and sends it to the RS. | Application `tasks-web`. |
| **Authorization Server (AS)** | Issues tokens, manages state, determines metadata returned via introspection. | `https://auth.example.com`. |
| **Resource Server (RS)** | Calls introspection, interprets the response, and enforces API permissions. | `https://tasks-api.example.com`. |
| **Introspection endpoint** | AS interface accepting token inspection requests from authorized parties. | `POST https://auth.example.com/oauth2/introspect`. |
| **Opaque access token** | Secret value presented by the Client to the RS; the RS does not infer claims from the string. | `opq_72Q_demo`. |
| **Introspection response** | JSON data returned by the AS, consisting of `active` and optional metadata. | `{"active":true,"scope":"tasks:read"}`. |

Illustrative diagram:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    C->>RS: GET /v1/tasks + Bearer opaque token
    RS->>AS: POST introspect (RS được xác thực)
    AS->>AS: Kiểm tra token, hạn, thu hồi và quyền tiết lộ metadata
    AS-->>RS: JSON active, scope, aud, exp...
    RS->>RS: Đối chiếu issuer, audience, lifetime, scope, quyền trên task
    alt Hợp lệ và đủ quyền
        RS-->>C: 200 OK + dữ liệu được phép
    else Token không được chấp nhận
        RS-->>C: 401 Unauthorized
    else Token hợp lệ nhưng thiếu quyền
        RS-->>C: 403 Forbidden
    end
```

**Two channels must be distinguished:** the Client calls the API with a bearer access token; the RS calls the AS with **the RS's own authentication credentials** per a method supported by the AS. RS credentials used for introspection are not the user's access token, and must not be handed to the Client.

## 3. Response structure per RFC 7662

RFC 7662 defines the JSON response of token introspection. The only **required** property is:

- **`active`:** Boolean value `true` or `false`, decided by the AS according to token state and applicable policies.

Other properties are returned by the AS **when appropriate** and may be restricted to protect information. Never assume the RS will always see every claim listed in the RFC.

### 3.1. Response for an active token

**Illustrative** example, not a production token or endpoint:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "scope": "tasks:read tasks:write",
  "client_id": "tasks-web",
  "token_type": "Bearer",
  "exp": 1893456000,
  "iat": 1893452400,
  "nbf": 1893452400,
  "sub": "user-42",
  "aud": "https://tasks-api.example.com",
  "iss": "https://auth.example.com",
  "jti": "token-id-42"
}
```

Here `Cache-Control: no-store` is the example's **HTTP-level response protection choice**, which does not mean the RS cannot store introspection results in a **protected internal cache designed by policy**. Internal caches must have their own TTLs and access controls. An AS may use different cache headers per profile; the RS must understand how responses are permitted to be stored in the architecture.

### 3.2. Response for an inactive token

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": false
}
```

**HTTP 200 with `active=false` is a valid introspection response**, not an endpoint error. RFC 7662 recommends returning no additional information about an inactive token, in order to reduce information leakage. In a given context, `false` may reflect an expired token, a revoked token, a non-existent token, policy mismatch, or the AS disallowing the introspecting party from receiving information. **The RS cannot determine the exact cause solely from `active=false`**.

### 3.3. Response when the endpoint itself fails

If the RS uses wrong credentials or is not permitted to call the endpoint, the AS may return an HTTP error, for example:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="introspection"
Content-Type: application/json

{
  "error": "invalid_client"
}
```

This is an **example of an RS-to-AS authentication error**; the exact HTTP code, challenge, and body are determined by the protocol/authentication method and provider. The RS must not turn an HTTP 401 at the introspection endpoint into a conclusion that "the user's access token was revoked".

**Three states that must be separated:**

1. **HTTP success + JSON `active=true`:** AS confirms the token is active; RS continues permission checks.
2. **HTTP success + JSON `active=false`:** AS confirms the token is **not accepted** per AS evaluation; RS rejects.
3. **HTTP error, timeout, TLS error, malformed JSON, or untrusted response:** RS **has no valid verification result yet**; it must fail closed, handle the infrastructure/configuration incident, and only use a still-valid cache if policy permits.

## 4. Meaning and data types of the fields

| Field | Typical data type | Meaning | Interpretation rules |
|---|---|---|---|
| **`active`** | **Boolean**, required | AS evaluates token as active. | Only Boolean `true` counts as active; do not accept string `"true"`, number `1`, or null instead. |
| **`scope`** | String | Space-separated list of scopes. | Parse into an **exact scope set**; scope names are agreed between AS/RS. |
| **`client_id`** | String | OAuth Client issued the token. | Do not equate `client_id` with the end user or subject. |
| **`username`** | String | Human-readable name/identifier of the resource owner in an appropriate context. | Do not use as a security identifier key without a binding contract. |
| **`token_type`** | String | Token type, e.g., `Bearer`. | RS only processes token types configured as supported. |
| **`exp`** | NumericDate | Token expiration timestamp. | Unix epoch **seconds**, not milliseconds. |
| **`iat`** | NumericDate | Token issuance timestamp. | Insufficient alone to confirm token validity without `exp`/policy. |
| **`nbf`** | NumericDate | Timestamp before which the token must not be accepted. | Apply only if provided and part of the AS contract. |
| **`sub`** | String | Subject attached to the token by the AS. | May be a user, service, or other principal; depends on grant. |
| **`aud`** | String or list of strings | Audience/target resource of the token. | Match **exact identifier** against the RS's expected audience. |
| **`iss`** | String | Token issuer/AS. | Compare against trusted configured issuers, if the contract requires this field. |
| **`jti`** | String | Unique token identifier when provided by the AS. | Do not assume it is the bearer token string; does not replace checking `active`. |

**Note on required fields:** Aside from `active`, the fields above are **optional under RFC 7662**. "Optional under the RFC" does not mean the RS should skip checking them. **The security contract between RS and AS may require `aud`, `scope`, `exp`, `iss`, or other metadata**; if a contract-required field is missing or has the wrong type, the RS must reject and log an integration error.

### 4.1. Extension fields

An AS can return custom fields per profile, for example:

```json
{
  "active": true,
  "scope": "tasks:read",
  "aud": "https://tasks-api.example.com",
  "tenant_id": "tenant-17",
  "permissions_version": 8
}
```

`tenant_id` and `permissions_version` here are **illustrative extension fields, not mandatory standard fields of RFC 7662**. The RS should only use them when the AS and RS have an explicit contract on name, type, meaning, update behavior, and disclosure permissions.

For sender-constrained access tokens such as mTLS or DPoP, the system can pass key/certificate confirmation metadata, such as `cnf` info per supported profile. Merely reading binding metadata **is not enough**: the RS must still verify **proof that the sender possesses the key** according to the relevant protocol.

## 5. What does `active` decide, and what does it not decide?

RFC 7662 describes the `active` status as evaluated by the AS; the AS may consider more conditions than expiration:

- Is the token recognized and accepted by the AS?
- Has the token reached its start time and not passed its expiration time?
- Has the token been revoked or has the associated grant/client been invalidated?
- Does the token satisfy current AS policies?
- Is the introspection caller allowed to know that status/metadata?

**`active=true` does not mean the token can be used at every resource server.** A token may be active and have `scope=tasks:read` yet have `aud` set to `https://billing-api.example.com`. The Tasks API still must reject it for wrong audience.

**`active=true` does not grant permission on every record.** User `user-42` may only read tasks belonging to projects they are allowed in. The RS needs to check permissions at the data/business layer, rather than relying solely on scope.

**`active=false` does not tell why.** Do not return speculative messages to the Client like "token belongs to a locked user" solely from this value. The API can return an appropriate Bearer `invalid_token` error without exposing internals.

### 5.1. Watching status when a token is revoked

With opaque reference tokens, the AS can update the record to revoked and subsequent introspection calls return `active=false`. However, the RS may still hold a **stale cached `active=true` response**, so revocation effect at the RS can lag. Effective state in practice = **status at AS + freshness of the result the RS uses**.

### 5.2. Token still within `exp` but inactive

Example:

```text
AS issued_at:  10:00
AS expires_at: 10:10
AS revoked_at: 10:02
RS introspect: 10:03 -> active=false
```

Even though the token has not naturally expired, revocation makes the AS evaluate it as inactive. Do not use `exp > now` to "override" an `active=false` conclusion into active.

## 6. `scope` in the response and how to check permissions properly

`scope` indicates the **granted scope**, not every permission the Client requested. RFC 7662 describes scope as a space-separated string of scope names, e.g.:

```json
{
  "active": true,
  "scope": "tasks:read tasks:write"
}
```

The RS needs to split it into independent elements and check the exact required element, e.g.:

```text
grantedScopes = {"tasks:read", "tasks:write"}

GET    /v1/tasks       -> require "tasks:read"
POST   /v1/tasks       -> require "tasks:write"
DELETE /v1/tasks/{id}  -> require "tasks:delete"
```

A common bug is `scope.includes("tasks:read")`, which can **mistakenly accept** `tasks:read-all` or a longer string. Do not interpret `tasks:write` as implying `tasks:read` unless policy explicitly defines and tests that relationship.

| Actually granted token scope | API requires | Scope check outcome |
|---|---|---|
| `tasks:read` | `GET /tasks` needs `tasks:read` | Pass. |
| `tasks:read` | `POST /tasks` needs `tasks:write` | Insufficient, usually `403`. |
| `tasks:read-all` | `GET /tasks` needs `tasks:read` | Fail unless an explicit scope hierarchy is declared. |
| No `scope` | `GET /tasks` requires scope | Fail. |
| `tasks:read tasks:write` | `DELETE /tasks` needs `tasks:delete` | Fail. |

If the AS returns scope as optional while the RS **requires scope to protect an endpoint**, missing scope must make the check **fail**, never be treated as "full access". With Client Credentials, `sub` may not represent a user; the RS needs to enforce service policies instead of assuming user permissions by default.

## 7. `aud` and `iss`: who is the token from and which API is it for?

**Issuer** identifies the token's issuing source; **audience** identifies the allowed target recipients. One issuer can issue tokens for multiple Resource Servers.

Suppose:

```text
trusted_issuer = https://auth.example.com
tasks_expected_audience = https://tasks-api.example.com
billing_expected_audience = https://billing-api.example.com
```

The AS returns a response:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": "https://billing-api.example.com",
  "scope": "tasks:read"
}
```

The Tasks API must reject due to **wrong `aud`**, even though the issuer is trusted, the token is active, and the scope name fits a read operation. Do not use `Host`, `Origin`, or client-sent headers as the **expected audience**; that must come from trusted RS/route configuration.

### 7.1. String or array audience

Introspection metadata may use:

```json
{
  "active": true,
  "aud": [
    "https://tasks-api.example.com",
    "https://reports-api.example.com"
  ]
}
```

If the RS allows **multi-audience** tokens, check that the `aud` set contains the approved audience identifier for the API. If policy requires a single-audience token, the RS can reject multi-audience tokens even if one element matches. Matching depends on the contract, yet **must never be checked by substring/prefix**.

For example, `https://tasks-api.example.com.evil.test` must not be treated as `https://tasks-api.example.com`.

### 7.2. When the AS does not return `aud` or `iss`

These fields are not mandatory per RFC 7662, so some ASs may omit them. If the RS requires metadata-based audience/issuer checks that the response does not satisfy, **fail closed** and resolve via integration contract: configure the AS to return the metadata, issue resource-scoped tokens, or use another clearly designed trust-binding mechanism.

Never weaken policy to "no audience means usable at every API". When multiple issuers or tenants share a gateway endpoint, partition by verified issuer and tenant context to avoid accepting tokens from another trust domain.

## 8. `exp`, `iat`, and `nbf` in the response

These time fields are represented as **NumericDate**, meaning seconds since the Unix epoch, not milliseconds. Example:

```json
{
  "active": true,
  "iat": 1893455700,
  "nbf": 1893455700,
  "exp": 1893456000
}
```

In the example, `exp - iat = 300` seconds. This is not a formula that always holds for inferring lifetime; the AS may use a different start time, revoke early, or omit `iat`/`nbf`.

**How should the RS handle them?**

1. If the AS provides `exp`, compare with current time in the same unit; do not let positive metadata cache exceed token expiration.
2. If the AS provides `nbf`, check that the token is not accepted before the start time per contract and bounded clock skew tolerance.
3. If `exp` is missing while required by the contract, reject and log an integration error; if allowed to be absent, apply an independent conservative cache TTL.
4. If `active=true` yet `exp` is clearly expired, or `nbf` is in the future against policy, treat the response as **failing required consistency**; fail closed and report an AS/clock anomaly.
5. Never infer `exp` from `iat + TTL` self-stated by the Client. **The AS is the authoritative source for token expiration**.

### 8.1. Seconds vs. milliseconds mismatch example

```javascript
// Chỉ minh họa cách thống nhất đơn vị, không thay OAuth validator.
const expSeconds = 1893456000;
const nowSeconds = Math.floor(Date.now() / 1000);

if (nowSeconds >= expSeconds) {
  // Kết quả introspection dương này không còn được tin.
}
```

Do not compare `expSeconds` directly with `Date.now()` because `Date.now()` returns milliseconds. When a trusted introspection/JWT library is available, prefer it over writing scattered time logic manually.

## 9. Connecting request, response, and HTTP decision at the API

A complete flow:

### 9.1. Client presents token

```http
GET /v1/tasks HTTP/1.1
Host: tasks-api.example.com
Authorization: Bearer opq_72Q_demo
```

### 9.2. RS calls introspection

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_72Q_demo&token_type_hint=access_token
```

`token_type_hint` is a token-type **hint**, not verification proof; the AS can determine token type in its own way. The RS must be permitted to call the endpoint, send over TLS, and protect both credentials and the token string.

### 9.3. AS returns response

```json
{
  "active": true,
  "scope": "tasks:read",
  "client_id": "tasks-web",
  "sub": "user-42",
  "aud": "https://tasks-api.example.com",
  "iss": "https://auth.example.com",
  "exp": 1893456000,
  "token_type": "Bearer"
}
```

### 9.4. RS checks multiple conditions

```mermaid
flowchart TD
    A[Nhận Bearer token] --> B[Tra cache còn hợp lệ hoặc introspect]
    B --> C{HTTP/TLS/JSON đáng tin?}
    C -->|Không| Z[Fail closed, lỗi dịch vụ phù hợp]
    C -->|Có| D{active là Boolean true?}
    D -->|Không| X[401 invalid_token]
    D -->|Có| E{Issuer, audience, thời gian, loại token đúng?}
    E -->|Không| X
    E -->|Có| F{Scope đủ cho API?}
    F -->|Không| Y[403 insufficient_scope]
    F -->|Có| G{Quyền trên object/tenant?}
    G -->|Không| Y
    G -->|Có| H[Cho xử lý request]
```

**Data access policy** lives at the RS; for example, a token with `tasks:read` is not enough to view tasks of another project. When lacking permission on a resource, the API can choose `403` or `404` per resource-non-disclosure policy.

### 9.5. Error codes that must not be conflated

| Situation | Meaning | Common RS response |
|---|---|---|
| Client sends no token | No access proof yet. | `401` with appropriate Bearer challenge. |
| Introspection `active=false` | AS does not accept the token. | `401 invalid_token`. |
| `active=true` but wrong issuer/audience/expiry | Token is invalid **for this RS**. | `401 invalid_token`. |
| Token valid for RS but missing `scope` | Verified, lacks action permission. | `403 insufficient_scope`. |
| Token valid but no permission on record | Lacks business permission. | `403` or `404` per policy. |
| Introspection timeout/`5xx`/TLS error | No fresh verification evidence. | Fail closed; service error like `503` when appropriate. |
| RS uses wrong introspection credential | RS-to-AS configuration/auth error. | Fail closed; alert operations, do not conclude token was revoked. |

Example unacceptable token:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
```

Example accepted token lacking scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="tasks:write"
Cache-Control: no-store
```

Do not return sensitive information to the Client such as "which user the token belongs to" or the exact reason for `active=false` without grounds and disclosure permission.

## 10. Building a robust response parser/validator

The RS must treat the response as **data from an external system with a trust contract**, not an internal object always having the right types. Even when the AS is trusted, software version bugs or misconfigurations can still produce responses with missing fields, wrong types, or self-contradictions.

### 10.1. Minimal parsing rules

- Accept responses only from the **configured introspection endpoint**, over verified TLS; ensure the RS authenticates to the AS and is permitted to receive metadata.
- Check HTTP status, `Content-Type`, and valid JSON before using content.
- Bound response size, read timeout, and structural depth to avoid exhausting RS resources.
- Require a top-level JSON object and **`active` as strict Boolean**, never coercing `"true"` into `true`.
- For `active=false`, reject the token without leveraging other claims to grant access.
- For `active=true`, check all metadata **required by the RS contract**: `scope`, `aud`, `iss`, `exp`, type, and specific bindings if any.
- Reject invalid types/formats in required fields; never fall back to a default audience or broad default scope.
- After metadata verification, check **scope and business permissions** on every request.

### 10.2. Illustrative pseudocode

```text
function verifyOpaqueAccessToken(token, routePolicy):
    cached = lookupTrustedIntrospectionCache(token, routePolicy.asContext)

    if cached is fresh and meets cachePolicy:
        response = cached.verifiedResponse
    else:
        result = introspectOverTLSWithRsAuthentication(
            routePolicy.trustedAsEndpoint, token
        )

        if result.timeout or result.tlsError or result.httpError:
            return SERVICE_UNAVAILABLE   // fail closed

        if not isSuccessfulJsonResponse(result):
            return SERVICE_UNAVAILABLE   // response lỗi, không xác minh được

        response = parseBoundedJsonObject(result.body)

        if response parse failed or not isBoolean(response.active):
            return SERVICE_UNAVAILABLE   // lỗi hợp đồng AS

        if response.active:
            cachePositiveForBoundedTtl(token, routePolicy.asContext, response)

    if response.active != true:
        return INVALID_TOKEN

    if not trustedIssuerMatchesContract(response.iss, routePolicy):
        return INVALID_TOKEN

    if not exactAudienceMatches(response.aud, routePolicy.expectedAudience):
        return INVALID_TOKEN

    if not timeAndTokenTypeChecksPass(response, routePolicy):
        return INVALID_TOKEN

    scopes = parseExactScopeSet(response.scope)
    if not scopesContainRequiredAction(scopes, routePolicy):
        return INSUFFICIENT_SCOPE

    return VERIFIED_SECURITY_CONTEXT(response)
```

Pseudocode only shows condition ordering. In real applications, returned HTTP codes and caching capability depend on the integration library, AS contract, and approved policy. **Important:** "parse error" must belong to the **unable to verify** state, never turned into `active=true` to keep the system running.

### 10.3. When JSON contains extra fields

The RS can ignore unknown extension fields if the contract allows it and those fields do not alter the meaning of critical metadata. Conversely, for a required field with the wrong type (e.g., `aud` is an object, `exp` is an invalid string, or `scope` is not a string), **do not try to coerce types to keep granting access**.

If the AS provides tenant/policy version metadata, the RS needs to validate the exact schema and trusted source; never assume every `sub` is an end user or every `permissions` claim shares the same semantics.

## 11. Caching introspection responses

An RS introspecting **every request** incurs network latency and depends on the AS. Caching `active=true` responses briefly is a common operational choice, yet brings a **window of delayed detection of revocation/permission changes**.

### 11.1. Positive TTL

If the AS returns a trusted `exp`, an illustrative bound can be applied:

```text
positive_cache_ttl = max(
  0,
  min(policy_cache_max_seconds, token_exp - now_seconds - safety_margin_seconds)
)
```

If `exp` is absent while the AS contract still allows using `active`, the RS needs its own conservative maximum TTL, never caching infinitely. It must also be bounded by revocation/permission reflection requirements and appropriate invalidation mechanisms.

**Example:** RS introspects at 10:00:00, receives `active=true`, and caches for at most 15 seconds. AS revokes the token at 10:00:05. Without an invalidation event, the RS may continue trusting the cache until around 10:00:15. That is **revocation lag** caused by caching, even though the AS marked it revoked.

### 11.2. Negative caching

Caching `active=false` can reduce load from bad tokens or attacks sending many invalid tokens. However, it requires:

- A separate TTL, usually conservative and bounded, because negative decisions do not always share the same cause.
- Protection against attackers creating countless random cache keys to cause memory exhaustion.
- Distinguishing valid negative responses from **HTTP errors/timeouts**: never create an "invalid token" cache entry from an infrastructure error.
- Ensuring data is not cached by raw token in a publicly readable system.

### 11.3. Cache keys and preventing context confusion

**Do not** cache a `token → allowed=true` conclusion and reuse it across all APIs. Keep trusted metadata and verify each route's audience/scope.

```text
cache_key:
    secure_digest(token)
    + trusted_as_partition
    + introspection_client_or_visibility_context

cache_value:
    active
    verified_scope_set
    verified_audience_set
    issuer
    token_type
    exp
    fetched_at
    valid_until

on_each_request:
    if entry fresh:
        verify expected API audience
        verify required scope
        verify object/tenant permission
```

An AS can return different metadata depending on which RS calls introspection. If sharing a cache, partition by **introspection client** permissions and tenant/issuer to prevent an RS from using metadata it is not permitted to see.

### 11.4. Race between cache and revocation events

If the AS emits invalidation events, the RS must account for the scenario:

1. Introspection request starts while the token is still active.
2. AS revokes the token and sends an invalidation event.
3. RS clears cache, then the older `active=true` response arrives late.
4. RS writes the stale response back into the cache if no race protection exists.

A generation/version or synchronized cache update can prevent stale data from being written back, plus a short TTL as a final backstop. Lost events, temporarily offline nodes, and multiple regions must also be factored into the revocation SLO.

## 12. Protecting the endpoint and response from information leaks

Introspection can disclose who is using the app, scopes, subject, client ID, audience, lifetime, and granted permissions. **Protecting the response is just as important as protecting the token**.

### 12.1. On the Authorization Server side

- Serve the endpoint over **HTTPS** and enforce supported Client/RS authentication mechanisms, such as client secret with HTTP Basic in appropriate environments, mTLS, or private-key JWT.
- Enforce **authorization**: RSs may only see token metadata per policy. RS A does not automatically have permission to query tokens for RS B.
- Limit sensitive fields and response verbosity; `active=false` responses should not disclose identity or specific causes.
- Rate limit, measure latency, protect against random/oversized tokens, and control lookup cost.
- Maintain consistency across token store, revocation, expiration, and introspection to avoid returning `active=true` for tokens invalidated in the source of truth.

### 12.2. On the Resource Server side

- Configure a **trusted introspection endpoint**; never take endpoint URLs from Client input or unverified token headers; prevent SSRF and issuer confusion.
- Keep introspection credentials in a secret manager/secure config; never send credentials to the frontend.
- Use TLS and verify server identity; set timeouts and bound retries so as not to overload the AS.
- Do not log `Authorization` headers, raw access tokens, refresh tokens, or full responses containing sensitive metadata.
- Only let authorized operators view verification telemetry/status; if request correlation is needed, use IDs or time-bounded secure digests.
- Do not forward full introspection responses across microservices without authentication and integrity protection for the security context.

**Are tokens encrypted?** Opaque only means the recipient has no structure to self-interpret. A stolen opaque bearer token can still be replayed. The system should minimize permissions and TTL, avoid token leaks; if stronger replay resistance is needed, consider sender-constrained tokens where infrastructure supports them.

## 13. Introspection responses with JWTs and migration systems

Although commonly used with opaque tokens, **introspection can be supported by the AS for other tokens**, including JWT access tokens if the AS permits. The differences are:

| Aspect | Opaque + introspection | Locally verified JWT access token |
|---|---|---|
| How metadata is obtained | RS calls AS and gets response `active`, scope, aud, exp... | RS verifies signature, issuer, audience, lifetime, then trusts claims per profile. |
| Early revocation | Fresh introspection can return `active=false`; cache still lags. | A JWT with valid signature/`exp` does not change on AS revocation; additional state is needed for early revocation. |
| Infrastructure dependency | RS depends on introspection, can cache briefly. | RS needs trusted keys/JWKS, key rotation policy, and can verify offline. |
| API permissions | Always check scope, audience, and resource permissions. | Always check scope, audience, and resource permissions. |

If the RS supports both opaque and JWT in parallel, each token must go through its **explicitly configured appropriate verifier**. Do not treat any dot-containing string as a valid JWT access token; do not skip the JWT signature and extract claims from an unverified payload. If the JWT validator fails, do not automatically fall back to a permissive introspection path to bypass policy.

**An ID token is not an access token:** OpenID Connect ID tokens serve the Client in an authentication context. The RS must not accept an ID token merely because it has `sub` or was issued by the same AS issuer. Every token type must satisfy the profile/type and audience intended for the RS.

## 14. Error handling and resilience

### 14.1. Timeouts and circuit breakers

Introspection adds a runtime dependency: if the AS is slow or overloaded, the RS can slow down too. A practical system should have **timeouts**, bounded retries, circuit breakers, concurrent connection limits, and positive caching with appropriate TTLs.

**Fail closed** means protected requests are not served when the RS has not verified the token through a trusted source and has no unexpired cache. It does not mean every error must return `401`: an AS timeout can be expressed as **`503 Service Unavailable`** to distinguish a system error from an invalid token.

### 14.2. Response-handling state machine

```mermaid
stateDiagram-v2
    [*] --> RequestReceived
    RequestReceived --> IntrospectOrCache
    IntrospectOrCache --> TransportError: Timeout / TLS / HTTP lỗi
    IntrospectOrCache --> InvalidResponse: JSON / schema sai
    IntrospectOrCache --> Inactive: active=false
    IntrospectOrCache --> Active: active=true
    TransportError --> FailClosed
    InvalidResponse --> FailClosed
    Inactive --> RejectToken
    Active --> PolicyCheck
    PolicyCheck --> RejectToken: Sai issuer / audience / lifetime
    PolicyCheck --> RejectPermission: Thiếu scope / quyền
    PolicyCheck --> Allow: Tất cả điều kiện đạt
    FailClosed --> [*]
    RejectToken --> [*]
    RejectPermission --> [*]
    Allow --> [*]
```

Do not retry infinitely on an `active=false` response: that is a valid decision from the AS. Do not treat introspection `500`/`503` errors as expired tokens; the two situations have different operational meanings and Client experiences.

## 15. Introspection response test matrix

A system should be tested with **test tokens legitimately issued by the AS**, controlled simulated error responses, and cache/revocation scenarios. Never use production raw tokens in fixtures.

| Scenario | Response/condition | Expected result at RS |
|---|---|---|
| Valid token | `active=true`, right issuer/audience/scope/lifetime. | Allow if record permissions pass. |
| Expired token | `active=false` or past `exp`. | `401 invalid_token`. |
| Revoked token | AS returns `active=false` on fresh introspection. | `401`; measure lag when cached. |
| Unknown token | `{"active":false}`. | `401`, do not speculatively display "token does not exist". |
| String `active` | `{"active":"true"}`. | Reject malformed schema response; do not coerce to true. |
| Missing `active` | `{"scope":"tasks:read"}`. | Reject contract-error response. |
| `active=null` | `{"active":null}`. | Reject contract-error response. |
| Non-object response | Array, string, or malformed JSON. | Fail closed, log AS integration error. |
| Wrong issuer | `active=true`, untrusted `iss`. | `401` if contract checks issuer. |
| Wrong audience | `active=true`, `aud=billing-api` while RS is Tasks API. | `401 invalid_token`. |
| Missing required audience | `active=true`, no `aud`. | Reject per policy; alert contract mismatch. |
| Wrong-type audience | `aud` is object/null/mixed array. | Reject, do not coerce. |
| Missing scope | Right audience but missing `tasks:write` for POST. | `403 insufficient_scope`. |
| Substring scope | Has `tasks:read-all` while API needs `tasks:read`. | Do not accept as the same scope. |
| `exp` in the past | `active=true` yet `exp` clearly expired. | Reject, report state/clock anomaly. |
| Future `nbf` | `active=true` yet before `nbf`. | Reject per contract. |
| Introspection HTTP 401 | Wrong RS credential. | Fail closed, investigate RS auth; do not conclude bearer token was revoked. |
| Introspection timeout | No unexpired cache. | Fail closed, appropriate service error; alert. |
| Empty or HTML response | HTTP 200 yet body is not valid JSON. | Fail closed, deny access. |
| Metadata exposure | RS not permitted to introspect another RS's token. | AS enforces information limits and avoids over-disclosure. |
| Cache before revoke | RS caches `active=true`, AS just revoked. | Block within committed revocation time; never cache infinitely. |
| Cross-RS cache mixup | Cache of token for Tasks API used at Billing API. | Billing still checks its own audience and rejects. |
| Clock skew | AS/RS have small time difference. | Check TTL and time claims with bounded tolerance. |
| Client Credentials | Service token, no end user. | Do not assume `sub` is a user; apply service policy. |
| Sender-constrained token | Response has binding metadata; request lacks proof. | Reject despite `active=true` and right audience. |

In integration tests, distinguish **signals returned by the AS** from **decisions made by the RS**: an active response can still lead to `403` due to permissions, whereas a TLS error can lead to `503` even when the token is active at the AS.

## 16. Operational observability and data protection

Some useful metrics:

- Percentage of `active=true` and `active=false` introspection responses by AS, client/service, and environment; avoid metric labels with huge cardinality.
- Rate of responses **missing `active`**, wrong type on `aud`/`scope`/`exp`, missing RS-required fields.
- Count of introspection client auth errors, TLS errors, timeouts, 4xx/5xx, p95/p99 latency.
- Cache hit/miss, positive entry age, effective TTL, and cache invalidation event count.
- Time from revoke at AS to token rejection at RS in controlled test runs.
- Rate of `401` due to inactive token/wrong issuer/audience and `403` due to insufficient scope/business permissions.
- State discrepancy during regional rollouts or AS/RS version transitions.

**Avoid logging** raw Bearer tokens, introspection credentials, refresh tokens, or full JSON responses with sensitive subjects/claims. Log **request ID, service/route, error class, latency, and normalized result codes**; correlation identifiers must be designed to limit data leakage.

When observing many `active=false` responses, do not assume a wave of "revoked tokens": they could be expired tokens, junk tokens, wrong AS, or disclosure-restriction policies. Use **authorized and secured** operational sources at the AS to investigate further.

## 17. Practical exercise: two APIs sharing an Authorization Server

### 17.1. Hypothetical context

- AS: `https://auth.example.com`.
- Tasks RS: `https://tasks-api.example.com`.
- Billing RS: `https://billing-api.example.com`.
- Client: `portal-web`.
- AS issues opaque tokens; RS calls introspection or uses valid cache.
- Tasks API requires `tasks:read`; Billing API requires `billing:read`.

The AS issues a token for Tasks API and returns the response:

```json
{
  "active": true,
  "scope": "tasks:read",
  "client_id": "portal-web",
  "sub": "user-42",
  "aud": "https://tasks-api.example.com",
  "iss": "https://auth.example.com",
  "exp": 1893456000
}
```

### 17.2. Decisions at the Resource Server

**Scenario A: Client calls Tasks API to read a task in an allowed project.** RS verifies token is active, right issuer, audience, scope, lifetime; then checks permission on the project. If all pass, return `200`.

**Scenario B: Client reuses this token to read invoices.** Billing API might introspect `active=true`. Yet `aud` is still Tasks API. Billing API returns `401 invalid_token` because the token is not intended for Billing API, even if the system wanted to simplify read permissions.

**Scenario C: Client calls Tasks API to edit a task.** Token has the right audience but only `tasks:read`. RS returns `403 insufficient_scope` if the endpoint needs `tasks:write`.

**Scenario D: AS revokes token, RS still has positive cache.** RS may continue trusting the token for the remaining TTL if no invalidation exists. Token-blocking latency must be measured and caching tuned to revocation commitments.

**Scenario E: AS introspection times out while RS has no cache.** RS cannot infer permissions or lifetime from the opaque string. RS fails closed and returns an appropriate service error, not letting data through.

### 17.3. From response to shared security context

A multi-API system can normalize verified responses into an internal security context:

```text
VerifiedTokenContext {
    trusted_issuer
    approved_audiences
    granted_scopes
    subject_or_service
    client_id
    token_expires_at
    token_type
    verified_at
}
```

This context **must be created from a verified introspection response** and protected when passed between layers/gateways; never accept a raw `VerifiedTokenContext` object submitted by the Client. Each RS or route still needs to check **its own audience, scope, and business permissions**.

## 18. Misconceptions to avoid

| Misconception | Accurate understanding |
|---|---|
| "Introspection returned HTTP 200 so the token is valid." | HTTP 200 can contain `active=false`. Must check Boolean `active`. |
| "`active=true` means valid for every API." | Must check audience, scope, lifetime, and policy. |
| "`active=false` means the token was definitely revoked." | Could be expired, unknown, not permitted to disclose, or failing AS policy. |
| "HTTP 401 from introspection endpoint means the bearer token was revoked." | Could be **wrong RS credential**; this is an AS call error, not a verdict on the token. |
| "Opaque tokens don't carry scope/audience." | AS can associate scope/audience and disclose them via introspection metadata. |
| "No `aud` in response means the token works everywhere." | When audience is required by policy, missing the field must be rejected. |
| "Having `scope=tasks:read-all` also grants `tasks:read`." | Only true with explicit scope-relationship policy; do not match substrings. |
| "`exp` is in milliseconds like `Date.now()`." | Usually NumericDate in **seconds**. |
| "Just cache `active=true` responses until token lifetime ends." | Long caches delay revocation and permission updates; TTL must follow policy. |
| "If the AS fails, let traffic through to keep the API up." | When lacking valid verification/cached result, must fail closed. |
| "RS has `sub` so it knows for sure that's a user." | For some grants, tokens represent a service; subject semantics depend on AS/profile. |
| "Switching to JWT removes the need to check audience." | JWTs also must pass signature, issuer, audience, lifetime, and policy checks. |

## 19. Self-check questions

**1.** Introspection returns HTTP 200 with `{"active":false}`. May the API continue processing?  
**Answer:** No. HTTP success only shows the endpoint returned a valid response; `active=false` means the token is not accepted.

**2.** Introspection returns `{"active":"true"}`. Can it be coerced to Boolean and allowed?  
**Answer:** No. `active` must be a Boolean per schema; mistyped responses must be treated as contract/verification errors.

**3.** AS returns `active=true`, `scope=tasks:read`, and `aud=billing-api`. May Tasks API allow reading tasks?  
**Answer:** No, because the token has the wrong audience. Right scope does not replace audience.

**4.** Token is active, right issuer/audience/scope, yet the user has no permission to view tasks of another project. May the API return the task?  
**Answer:** No. The RS still must check business/ownership/tenant permissions.

**5.** RS calls introspection and times out, with no valid cache. Can it infer the token is inactive and return `401 invalid_token`?  
**Answer:** Do not conclude the token is invalid from a timeout. Must fail closed, record an infrastructure error, and return an appropriate service error, such as `503`.

**6.** AS revokes a token at 10:00:05; RS cached `active=true` from 10:00:00 with a 30-second TTL. Can the API still accept the token after 10:00:05?  
**Answer:** Possibly, if there is no invalidation and the cache is still valid. Design must factor that revocation lag into the security SLO.

**7.** AS introspection does not return `exp`. What must the RS do?  
**Answer:** Depends on contract: if `exp` is required, reject; if the AS is permitted to omit it, the RS still must check `active` and set a bounded, conservative cache TTL.

## 20. Standard references

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): **primary standard** for response structure, `active`, and metadata.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): roles, issuing access tokens, scopes, and authorization grants.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): sending Bearer access tokens, `invalid_token`, and `insufficient_scope`.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation and impact on AS state.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): semantics of `exp`, `iat`, `nbf`, `aud`, `iss`, `sub`, `jti`.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): comparing JWT claims checks with introspection responses.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): scoping access tokens by resource/audience.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): principles for protecting tokens and OAuth 2.0 flows.

> **Takeaway:** An introspection response is **status data and metadata disclosed by the Authorization Server to an authorized Resource Server**. Only `active` is a required field per RFC 7662; other fields must be processed per the verification contract. The RS must distinguish **`active=false` from endpoint errors**, check **issuer, audience, scope, lifetime, and data permissions**, bound caching to meet revocation targets, and **fail closed** when lacking valid verification evidence.
