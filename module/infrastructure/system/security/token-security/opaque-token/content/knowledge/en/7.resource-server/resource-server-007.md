# Validating Audience at the API

## 1. Why Must a Resource Server Check Audience?

In OAuth 2.0, a **Resource Server (RS)** is an API that receives an **access token** from a Client to decide whether to serve a request. An access token may be completely valid: unexpired, unrevoked, issued by a trusted Authorization Server (AS), and carrying `scope=read`. However, if that token was issued **for another API**, the current API must not accept it.

**Audience** (often appearing as `aud`) is the information identifying the **resource or group of resources toward which the access token is directed**. Checking audience at the API means matching the verified token's audience against the **trusted configured audience identifier of the API receiving the request**.

For example, a system has two APIs:

- `https://tasks-api.example.com`: reads and updates tasks.
- `https://billing-api.example.com`: reads invoices.

A Client is issued a token by the AS solely for `tasks-api`, carrying `scope=read`. The Client or an attacker sends this token to `billing-api`. Even though both APIs have read functions, **billing-api must reject the token due to wrong audience**. If only scope is checked, the API can suffer **token substitution** or become a **confused deputy**: accepting authorization evidence not intended for it.

In module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, the focus is on **opaque access tokens**: token strings without a structure the RS should decode on its own to extract `aud`. The RS typically queries the AS via **token introspection** (RFC 7662), receives trusted metadata, and matches `aud`. With JWT access tokens, the RS can read `aud` after verifying the signature and claims per profile. Regardless of format, **`active=true` or a valid signature is insufficient to accept a request**.

> **Rule:** The RS permits processing only if the token has been verified **and** the token's audience is permitted for that API, alongside issuer, lifetime, scope, and resource permission requirements.

## 2. Distinguishing Audience from Easily Confused Concepts

| Concept | Answers the question | Example |
|---|---|---|
| **Audience — `aud`** | *Which resource/API is this token intended for?* | `https://tasks-api.example.com`. |
| **Scope — `scope`** | *What kind of action is the Client authorized to perform?* | `tasks:read`, `tasks:write`. |
| **Issuer — `iss`** | *Which system issued the token?* | `https://auth.example.com`. |
| **Subject — `sub`** | *Which subject is bound to the token?* | `user-42`; may be another subject type. |
| **Client ID — `client_id`** | *Which OAuth Client received the token?* | `tasks-web`. |
| **Expiration — `exp`** | *When does the token expire?* | Unix timestamp in seconds. |
| **Permission/ownership** | *Does the subject have permission on the specific object?* | Only read tasks belonging to allowed projects. |

**Audience is not scope.** A token with `aud=tasks-api` and `scope=tasks:read` indicates the token targets the tasks API and has read permission scope. If `aud=billing-api` yet `scope=tasks:read`, the tasks API **must still reject it**.

**Audience is not issuer.** Two APIs may trust the same AS `https://auth.example.com`, yet must not automatically accept every token issued by that AS. Each RS must have its own **expected audience**.

**Audience is not the caller URL.** Do not infer allowed audience from `Host`, `Origin`, or `Referer` headers carried by the request. The RS identifier is determined by **trusted service/route configuration**, especially behind a reverse proxy or API Gateway.

**Audience is not user identity.** What `sub=user-42` proves about a user depends on the verified token and grant context. Even when `sub` is valid, a wrong-audience token remains invalid for the API.

## 3. Where Does Audience Come From in OAuth 2.0?

Core OAuth 2.0 (RFC 6749) specifies how a Client requests and uses access tokens, yet **does not require every access token representation to carry an `aud` claim in the exact same form**. An AS may have its own mechanism to constrain target APIs. Therefore, RS and AS must agree on an **audience contract**: how the Client requests tokens, how the AS determines audience, how audience appears in introspection/JWTs, and how the RS checks it.

A helpful extension is **Resource Indicators for OAuth 2.0** (RFC 8707), allowing the Client to supply a `resource` parameter to indicate the target resource in authorization/token requests when supported by the AS.

Example of a Client wanting a token for the tasks API:

```http
GET /oauth2/authorize?response_type=code&client_id=tasks-web&redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&scope=tasks%3Aread&state=st_example&code_challenge=example_challenge&code_challenge_method=S256&resource=https%3A%2F%2Ftasks-api.example.com HTTP/1.1
Host: auth.example.com
```

`state` and `code_challenge` here are **illustrative placeholders**: real applications must generate and protect them per Authorization Code + PKCE. `resource` is used only if the AS supports RFC 8707; the AS must **verify whether the Client is permitted to request that resource**, never blindly trusting a Client-submitted URL.

The AS may return a token intended for `https://tasks-api.example.com`. With opaque tokens, the audience value typically resides in state/metadata supplied by the AS via introspection. With JWT access tokens under RFC 9068, audience is represented in the `aud` claim of the signed token and verified by the RS per profile.

### 3.1. Audience Issuance and Verification Flow

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization Server
    participant RS as Tasks Resource Server
    C->>AS: Xin scope=tasks:read, resource=tasks-api
    AS->>AS: Kiểm tra Client, grant, policy, audience
    AS-->>C: Opaque access token dành cho tasks-api
    C->>RS: GET /tasks + Authorization: Bearer token
    RS->>AS: Introspect token bằng credential của RS
    AS-->>RS: active=true, aud=tasks-api, scope=tasks:read
    RS->>RS: So khớp issuer, audience, scope, thời hạn
    RS->>RS: Kiểm tra quyền trên task/dự án
    RS-->>C: 200 hoặc lỗi phù hợp
```

Not every grant has a user screen. **Client Credentials** can request a token for a service under the Client's own permissions; audience must still be issued appropriately by the AS and checked by the RS. **Refresh Token** only obtains new access tokens within grant bounds and AS policy; it cannot turn a `tasks-api` token into a `billing-api` token to expand permissions.

## 4. Defining Expected Audience at Each API

**Expected audience** is the set of resource identifiers accepted by the RS, managed via trusted configuration. An API may have one or multiple approved identifiers; choose **one clear identifier** per logical resource when feasible.

Example:

| Component | Accepted audience |
|---|---|
| Tasks API | `https://tasks-api.example.com` |
| Billing API | `https://billing-api.example.com` |
| Jobs API | `https://jobs-api.example.com` |

The same OAuth issuer may serve all three APIs, yet each API **must not** automatically trust tokens of the other two.

Example descriptive configuration at the RS, **not a mandatory OAuth schema**:

```yaml
resourceServer:
  trustedIssuer: https://auth.example.com
  introspectionEndpoint: https://auth.example.com/oauth2/introspect
  expectedAudiences:
    - https://tasks-api.example.com
  requiredScopes:
    GET:/v1/tasks: tasks:read
    POST:/v1/tasks: tasks:write
  failClosedWhenAudienceMissing: true
```

In real systems, store introspection secrets in a secret manager, not in public configuration files. The sample config only illustrates that **expected audience and issuer** live on the RS side.

### 4.1. Choosing the Right Audience Identifier

- An identifier can be a **URI**, logical string, or other identifier depending on the AS/RS contract. An HTTPS URL is simply a common choice and does not imply every token containing a similar hostname is valid.
- Match **exactly according to the agreed convention**. For example, `https://tasks-api.example.com` differs from `https://tasks-api.example.com/v2` and differs from `https://tasks-api.example.com/` unless the contract defines corresponding aliases.
- Do not automatically strip trailing slashes, strip paths, lowercase, or swap environments to "fix" a mismatched token. If aliases are needed, **declare them explicitly** in the accepted audience list.
- Never take `expectedAudience` directly from the `Host` header or Client-controlled query parameters. When an application serves multiple tenants/hosts, select configuration based on **route/tenant identified and verified by trusted infrastructure**.
- Separate production, staging, and test audiences. A production RS must not accept staging tokens merely because scopes and issuers look alike, unless that is a tightly controlled trust design.

### 4.2. One Route Using Multiple Scopes—Does Audience Need to Change Per Route?

Typically, audience represents the **logical resource/API**, while scope represents the **action**:

```text
aud = https://tasks-api.example.com

GET    /v1/tasks         -> tasks:read
POST   /v1/tasks         -> tasks:write
DELETE /v1/tasks/{id}    -> tasks:delete
```

There is no need to create a new audience for each CRUD endpoint if they belong to the same RS and trust boundary. Conversely, a public API Gateway hosting multiple APIs with differing trust levels **should not** lump them all under one overly broad audience just because they share a domain name.

## 5. Verifying Audience of an Opaque Access Token via Introspection

With opaque access tokens, the RS typically sends the token string to the AS's **introspection endpoint** (RFC 7662). The RS must use HTTPS, authenticate to the AS per supported mechanism, and trust only the configured endpoint. RS credentials for calling introspection **differ** from the access token sent by the Client to the API.

### 5.1. Client Calls the API

```http
GET /v1/tasks HTTP/1.1
Host: tasks-api.example.com
Authorization: Bearer opq_A7c2_example
```

`opq_A7c2_example` is a mock token. The RS does not treat the `A7c2` substring as audience, user ID, or scope.

### 5.2. RS Introspects at the Trusted AS

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-rieng-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_A7c2_example&token_type_hint=access_token
```

`token_type_hint` is only a hint and does not replace AS token checking. The RS must verify the response comes from the trusted endpoint over TLS; tokens and credentials must never be written to logs.

### 5.3. AS Returns Metadata

Example response intended for Tasks API:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "client_id": "tasks-web",
  "sub": "user-42",
  "aud": "https://tasks-api.example.com",
  "scope": "tasks:read",
  "exp": 1893456000,
  "token_type": "Bearer"
}
```

The AS may return `aud` as a string or list of strings per the integration contract. RFC 7662 requires the **`active`** field, whereas many other metadata fields, including audience, are **not mandatory on every system**. The RS **must not infer audience on its own** when the AS omits that field.

If receiving `aud=https://billing-api.example.com`, Tasks API must reject it even if `active=true`. If policy requires audience checking and the response **lacks `aud`**, the RS must also **deny per policy**, while noting this may be a configuration contract mismatch requiring coordination with the AS—never interpret "missing aud means usable on every API".

### 5.4. When Introspection Returns `active=false`

```json
{
  "active": false
}
```

The RS rejects the token. `active=false` can correspond to an expired, revoked, unknown token, or one whose status the AS withholds from the introspecting party. The exact cause cannot be reliably inferred from this response.

If introspection **times out, has a TLS error, returns 5xx, or the RS fails to authenticate to the AS**, this is an **unverified token status**, distinct from `active=false`. The RS must **fail closed**; it may use an unexpired policy-compliant cache if permitted, otherwise return an appropriate temporary service error.

## 6. Safe Audience Matching

### 6.1. Audience Can Be a String or an Array

The integration contract must specify the `aud` shape and matching rules. Example:

```json
{
  "aud": [
    "https://tasks-api.example.com",
    "https://reports-api.example.com"
  ]
}
```

The Tasks API RS accepts only when **at least one valid audience element** matches an identifier configured for Tasks API. **Do not** match `aud` by substring search; do not accept wrong data types or arbitrary structures outside the contract.

A single-audience-only policy may **reject multi-audience tokens** even when one element matches, if policy aims to prevent sharing tokens across multiple RSs. Allowing multiple audiences must be an intentional decision by the AS and relevant RSs.

### 6.2. Pseudocode for an Audience Matcher

```text
function audienceMatches(verifiedAud, expectedAudienceSet):
    if expectedAudienceSet is empty:
        return false  // Cấu hình sai, không cho phép mọi audience

    if verifiedAud is string:
        tokenAudiences = [verifiedAud]
    else if verifiedAud is array of nonempty strings:
        tokenAudiences = verifiedAud
    else:
        return false  // Thiếu aud, null, kiểu sai hoặc mảng rỗng

    for aud in tokenAudiences:
        if aud exactly equals an approved expected audience:
            return true

    return false
```

This pseudocode is illustrative; for systems enforcing a **single-audience-only** policy or subset requirement, apply stricter rules. The mandatory point is to **process only verified metadata from the AS**, never checking `aud` values self-asserted by the Client in headers or body.

### 6.3. Pitfalls of Substring or Prefix Matching

| `aud` in token | Expected audience | Substring/prefix match | Exact match |
|---|---|---|---|
| `https://tasks-api.example.com` | `https://tasks-api.example.com` | Yes | Yes |
| `https://tasks-api.example.com.evil.test` | `https://tasks-api.example.com` | May falsely accept | No |
| `https://tasks-api.example.com/admin` | `https://tasks-api.example.com` | May falsely accept | No |
| `https://billing-api.example.com` | `https://tasks-api.example.com` | No | No |
| Missing `aud` | `https://tasks-api.example.com` | Unclear | No |

Libraries/validators should be tested with lookalike strings, trailing-slash cases, and array audiences. Do not normalize URLs in ways that invent new audiences unapproved by the AS.

## 7. Access Decision Flow at the Resource Server

For APIs using opaque tokens, audience checking logic is **one step in the authentication and authorization pipeline**:

```mermaid
flowchart TD
    A[Nhận request và Bearer token] --> B{Có token đúng định dạng chấp nhận?}
    B -->|Không| X[401 Unauthorized]
    B -->|Có| C[Tra cache đáng tin hoặc introspect qua AS]
    C --> D{Có kết quả xác minh hợp lệ?}
    D -->|AS lỗi và không có cache hợp lệ| Z[503 hoặc lỗi dịch vụ phù hợp]
    D -->|Có| E{active=true?}
    E -->|Không| X
    E -->|Có| F{Issuer và audience đúng?}
    F -->|Không| X
    F -->|Có| G{Thời hạn và loại token hợp lệ?}
    G -->|Không| X
    G -->|Có| H{Scope đủ cho hành động?}
    H -->|Không| Y[403 Forbidden]
    H -->|Có| I{Quyền đối với bản ghi/tenant?}
    I -->|Không| Y
    I -->|Có| J[Thực hiện thao tác và trả kết quả]
```

**The order above illustrates control conditions, not a mandatory execution sequence for every library**. The crucial requirement is that a request must satisfy **all** constraints before the API returns data or executes a protected operation.

### 7.1. Overall Pseudocode

```text
function authorizeRequest(request, apiConfig):
    token = extractSingleBearerToken(request)
    if token is absent or malformed:
        return unauthorized(401)

    inspection = trustedIntrospectionOrValidCache(
        token,
        apiConfig.trustedAuthorizationServer
    )

    if inspection unavailable:
        return serviceUnavailable(503)   // Không bỏ qua xác minh
    if inspection.active != true:
        return unauthorized(401)

    if not issuerMatchesContract(inspection, apiConfig.trustedIssuer):
        return unauthorized(401)
    if not audienceMatches(inspection.aud, apiConfig.expectedAudiences):
        return unauthorized(401)
    if not tokenLifetimeAndTypeAreAcceptable(inspection, apiConfig):
        return unauthorized(401)

    grantedScopes = parseExactScopes(inspection.scope)
    if not containsRequiredScope(grantedScopes, request.action):
        return forbidden(403)
    if not businessPolicyAllows(inspection.subject, request.resource):
        return forbidden(403)

    return proceed()
```

The illustrative functions must be implemented according to the chosen AS profile and OAuth library; if the AS omits a field required by the RS under contract, that is a **verification failure**. Never "patch" it by reading `aud` from the request URL.

### 7.2. HTTP Status When Audience Mismatches

A **wrong-audience** token is not a valid credential for the current API, so it is typically handled as an **invalid token** at the RS layer, returning **`401 Unauthorized`** with `WWW-Authenticate` for Bearer under RFC 6750:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
```

This differs from **`403 Forbidden`** when a token has been accepted for the API yet lacks sufficient scope or business permission. For system errors unable to verify the token due to an introspection outage and no valid cache, `503 Service Unavailable` may be returned per API contract. Do not let the response disclose which API the token belongs to or sensitive AS metadata.

## 8. Verifying Audience with JWT Access Tokens

An API may simultaneously support or replace opaque tokens with **JWT access tokens**. In that case `aud` typically resides in the JWT payload; **being able to read a claim does not mean the claim is trustworthy**.

If deploying JWT access tokens under **RFC 9068**, the RS must follow the JWT access token profile, including verifying token validity, issuer, audience, lifetime, type, and appropriate signing keys.

### 8.1. Secure Flow

1. **Determine trusted issuer and expected audience upfront** per RS configuration.
2. Accept JWTs matching the supported profile; cap size, format, and allowed signing algorithms.
3. Fetch verification keys only from the **JWKS/trusted key source of the configured issuer**; never fetch any URL specified by the token itself.
4. Verify the signature with an algorithm on an **allowlist**, never accepting `alg=none` or unapproved algorithms. `kid` only helps select a key within the trusted key set.
5. Check `iss`, `aud`, `exp`, `nbf` (when present), token type/profile (e.g., `typ=at+jwt` in the JWT access token profile), and other mandatory claims.
6. Normalize scopes and subject, enforcing the same API policy as the opaque branch. If the token is sender-constrained (mTLS/DPoP), the RS must also check proof of key possession/binding per the corresponding protocol.

Example JWT claims **for illustration only, unsigned and therefore must not be used as an access token**:

```json
{
  "iss": "https://auth.example.com",
  "sub": "user-42",
  "aud": "https://tasks-api.example.com",
  "client_id": "tasks-web",
  "scope": "tasks:read",
  "iat": 1893455700,
  "exp": 1893456000
}
```

**A JWT with a valid signature yet `aud=billing-api` is still rejected by Tasks API.** Conversely, a JWT with `aud=tasks-api` yet invalid signature, expired, or unknown issuer is also rejected. Audience is meaningful only after the JWT passes **cryptographic verification and trust policy**.

### 8.2. Avoid Confusing ID Tokens with Access Tokens

OpenID Connect ID tokens are used by Clients to receive information about an **authentication event**. Their audience is normally the **Client ID**. An RS must not accept an ID token just because it is a JWT with `sub` and a valid signature. The RS must enforce profile/type, expected API audience, and **access token** policies.

For example, an ID token with `aud=tasks-web` is intended for Client `tasks-web`, **not** proof of permission to call `tasks-api`.

### 8.3. How Does JWT Revocation Differ from Opaque?

If a JWT is verified completely offline by the RS, token revocation by the AS **does not alter the signature or `exp`**. An RS needing to detect revocation before expiration must use supplementary policies like short token TTLs, denylists, or online status checks. Opaque tokens can have `active=false` reflected by the AS on fresh introspection, though **RS caching still introduces lag**.

## 9. One Token with Multiple Audiences: When Is It Acceptable?

A token may be issued by the AS for multiple resources if policy and profile support it. For example, `aud` includes both Tasks API and Reports API. This increases **the blast radius if one leaked token can be used in multiple places**.

### 9.1. Questions to Answer

- Is each audience **approved by the AS** for the Client and grant in use?
- Are scopes interpreted identically across RSs? Does `read` on Reports API mean the same as `tasks:read`?
- Do the RSs share the same security requirements, token lifetimes, and revocation windows?
- Do they run in different trust domains, or could a token be forwarded to a less-trusted service?
- Are separate tokens needed per resource to limit impact if a token is exposed?

**Design recommendation:** issue **least-audience access tokens** per API whenever feasible. If multi-audience must be issued, the AS and all involved RSs need an explicit scope contract and cross-API test coverage.

### 9.2. Do Not Blindly Forward Tokens to Downstream APIs

Suppose a Client calls `tasks-api` with a token meant only for Tasks API, and Tasks API needs to call `billing-api`. Tasks API **should not** forward the raw bearer token to Billing API hoping Billing API accepts it. Instead, obtain a token genuinely intended for downstream with the right scopes.

When the AS supports **OAuth 2.0 Token Exchange** (RFC 8693), a service can request the AS to exchange the token within delegation bounds for a new token with downstream audience/scopes. Token Exchange **does not automatically permit privilege expansion**, and the downstream RS must still verify the new token.

```mermaid
sequenceDiagram
    participant C as Client
    participant T as Tasks API
    participant AS as Authorization Server
    participant B as Billing API
    C->>T: Token aud=tasks-api
    T->>T: Xác minh aud=tasks-api + scope
    T->>AS: Yêu cầu token exchange đến billing-api nếu được phép
    AS->>AS: Kiểm tra Client, subject token, policy
    AS-->>T: Token mới aud=billing-api, scope được cấp
    T->>B: Gọi bằng token dành cho billing-api
    B->>B: Xác minh issuer, aud=billing-api, scope
    B-->>T: Kết quả khi đủ quyền
```

Not every system needs Token Exchange. Service-to-service calls can use Client Credentials for the service's own permissions, yet **must decide explicitly whether it is acting on a user's behalf**, avoiding implicit privilege escalation.

## 10. API Gateway, BFF, and Multiple Resource Server Layers

In microservices architectures, Bearer tokens may traverse an **API Gateway**, Backend-for-Frontend (BFF), or proxy layer before reaching a service.

### 10.1. Gateway Verifies Audience

If the gateway verifies tokens first, it needs to know **which route maps to which audience**:

```text
GET  /tasks/**    -> expectedAudience = https://tasks-api.example.com
POST /tasks/**    -> expectedAudience = https://tasks-api.example.com
GET  /billing/**  -> expectedAudience = https://billing-api.example.com
```

A token with `aud=tasks-api` calling `/billing/invoices` must be blocked right at the gateway. **Do not lump all valid tokens issued by the same AS** into a single pass-through permission at the gateway.

### 10.2. What Should Services Behind the Gateway Trust?

There are two common deployment styles:

1. **Services re-verify tokens independently:** each RS enforces issuer/audience/scope; higher cost, yet reduces reliance on gateway assertions.
2. **Gateway verifies and passes a protected security context:** appropriate only when services have clear trust boundaries, use service-to-service authentication, and block Clients from spoofing headers carrying principal/scope/audience. Forwarded context must have integrity and trusted provenance.

**Never trust headers set by external callers**, such as `X-Verified-Audience: tasks-api` or `X-User-Scope: tasks:write`, unless gateway/service guarantees stripping external headers and attaching verified context securely.

### 10.3. Multi-Tenant Routes

If one service handles both tenant A and tenant B under the same audience, **a matching audience does not prove a matching tenant**. The RS must verify tenant constraints, ownership, and business permissions. If tenants have distinct issuers, the RS must also pick the right **issuer/tenant trust policy**, rather than relying solely on a Client-controlled `X-Tenant-ID` header.

## 11. Introspection Caching: Impact on Audience

To reduce latency, an RS may cache introspection responses. However, the cache must preserve **all constraints** used for access decisions: `active`, `aud`, `scope`, issuer, expiration, and AS context.

### 11.1. Where to Cache and for How Long?

Example TTL for `active=true` results when metadata contains a valid `exp`:

```text
effective_positive_ttl =
    max(0, min(max_ttl_by_policy, exp - now))
```

Beyond token lifetime, TTL must reflect **revocation and permission-change SLOs**. If the AS revokes a token or changes audience/scope per policy, the RS may still trust stale metadata until cache expiration or invalidation. If introspection does not provide `exp`, the RS must apply an independent conservative maximum TTL, **never caching indefinitely**.

### 11.2. Never Let Caching Mix Audiences Across APIs

A cache shared across multiple RSs must not store decisions like `token → allowed=true` without accompanying policy data. An `active=true` result at Tasks API **is insufficient** for Billing API.

Design example:

```text
cache key (concept):
  HMAC_or_secure_digest(token)
  + trusted_AS_or_tenant_partition
  + introspection_client_or_visibility_context

cache value:
  active, trusted_aud, trusted_scope, iss, exp, fetched_at, policy_version

each API request:
  read trusted metadata from cache
  THEN check expectedAudienceOfThisAPI and requiredScopeOfThisRoute
```

This is a conceptual model. In practice, partition caches by RS/tenant, introspection client authentication, audience, or policy version to avoid context confusion; **never** put raw tokens into logs, publicly visible keys, or metric labels. If the AS returns different metadata depending on the introspection client's permissions, isolate caches by that context.

### 11.3. Caching During Revocation or AS Outages

- When the AS revokes a token, fresh introspection can return `active=false`; positive caching can delay token rejection.
- Invalidation events or short TTLs can reduce delay, though lost events/races must be handled.
- When the AS times out and **no valid cache exists**, the RS **fails closed**.
- `active=false` caching, if used, must have an appropriately bounded TTL to avoid retaining negative results too long when systems permit valid issuance/recovery in special cases.

## 12. Error Types and RS Reactions

| Scenario | What the RS knows | Proper reaction |
|---|---|---|
| Token missing or invalid Bearer syntax | No valid access token to evaluate. | `401` per Bearer contract. |
| Introspection `active=false` | AS denies token status. | `401`; do not guess detailed reason. |
| `active=true`, wrong audience | Token is not intended for this API. | `401 invalid_token`, do not invoke business logic. |
| `active=true`, missing `aud` though policy requires it | Fails verification contract. | Fail closed, report appropriate internal config/integration error. |
| Matching audience, missing scope | Token valid for API yet lacks action permission. | Usually `403 insufficient_scope`. |
| Matching audience and scope, wrong resource owner/tenant | Subject lacks permission on specific record. | `403` or `404` per data-concealment policy. |
| Introspection timeout/5xx, cache miss | Unable to verify status. | Fail closed; service error like `503` when appropriate. |
| JWT bad signature, unknown issuer, or expired | JWT fails trust/validity. | `401`, do not try to "slip through" to a looser verification branch. |
| JWT valid signature but wrong audience | Token belongs elsewhere. | `401`, even if issuer is trusted. |
| Multi-audience when policy accepts single audience only | Token fails API profile. | Reject per defined policy. |

**`401` and `403` errors must not be swapped:** `401` indicates the token is not accepted for this RS or credentials are insufficient; `403` applies when identity/token is accepted yet lacks permission for the action. When a system hides resource existence, some record-level permission denials may be represented as `404` per policy.

## 13. Common Implementation Mistakes

### 13.1. Checking Only `active=true`

**Wrong:**

```text
if introspection.active == true:
    allow()
```

This skips audience, scope, lifetime, and business permissions. **Fix:** continue processing only with sufficient trusted metadata and all RS policies passing.

### 13.2. Accepting Tokens for Every API Under the Same Issuer

**Wrong:** `iss=https://auth.example.com` so the token can be used at any API.  
**Fix:** each RS has an independent audience; `iss` tells who issued it, **`aud` tells where the token may be used**.

### 13.3. Using Scope Instead of Audience

**Wrong:** token has `read`, so allow reading invoices even though the token was issued for the tasks API.  
**Fix:** match audience before evaluating scopes and business data.

### 13.4. Trusting Unverified Claims

**Wrong:** decode JWT to grab `aud` and let it pass.  
**Fix:** verify signature, issuer, expiration, and JWT profile per trusted configuration before trusting claims. Never fetch JWKS from a URL inside the token.

### 13.5. Taking Audience from Caller Input

**Wrong:** Client sends `X-Expected-Audience: billing-api`, and RS uses that header to decide policy.  
**Fix:** expected audience lives in RS configuration or trusted route/tenant mappings.

### 13.6. Prefix Matching

**Wrong:** audience is accepted when the string starts with `https://tasks-api.example.com`.  
**Fix:** exact matching against registered identifiers; aliases must be declared explicitly.

### 13.7. Gateway Checks Once and Every Service Trusts Headers

**Wrong:** backend service trusts `X-Verified-Scopes` from an external Client.  
**Fix:** protect the channel between Gateway and service, strip external headers, pass context with clear provenance, or re-verify the token.

### 13.8. Disabling Audience Checks to Handle Legacy Tokens

**Wrong:** when legacy AS introspection omits `aud`, the RS drops audience checking and continues allowing system-wide access.  
**Fix:** negotiate the AS/RS contract, add audience metadata, or run a compatibility roadmap with **strict bindings by issuer, client, route, and time limit**, then enforce policy. Never implement a "missing aud means all" rule.

## 14. Roadmap for Adding Audience Validation to Legacy Systems

An existing system using opaque tokens may previously have checked only `active` and `scope`. Enabling audience checks all at once can disrupt Clients because circulating tokens may lack `aud` metadata.

### Step 1. Audit the AS–RS Contract

Inventory ASs, introspection endpoints, Clients, grants, APIs/audiences, scopes, token TTLs, caches, and actual responses. Determine **whether the AS provides `aud`** and for which Client/token types.

### Step 2. Lock Down Expected Audience for Each RS

Define logical resources and stable identifiers, e.g., `https://tasks-api.example.com`. Register audiences at the AS and have Clients request tokens for the right resource via AS-supported mechanisms. Do not derive audience from dynamic per-request hostnames.

### Step 3. Prepare Issuance of New Tokens with Explicit Audience

The AS issues tokens only for resources the Client is permitted to access. Token introspection must return sufficient metadata for RS authorization. If the AS does not support `resource` under RFC 8707, a custom audience registration mechanism **agreed by AS and RS** may be used, yet authorization decisions must still happen on the AS side.

### Step 4. Reconcile Using Safe Telemetry

Before mandatory enforcement, the RS can record **counts/rates** of missing/wrong-audience tokens via check logic running in observation mode, within a controlled environment or transition window. Observation mode **does not protect** against token substitution; do not leave it running indefinitely on sensitive APIs. Never write raw tokens to logs.

### Step 5. Enable Enforcement per API/Client and Test

Roll out fail-closed audience validation RS by RS. Test new tokens, legacy tokens, wrong-audience tokens, multi-audience tokens, tokens missing aud, and AS outages. Monitor `401` by internal cause, introspection latency, and cache hits/misses.

### Step 6. End Compatibility and Controlled Rollback

Remove legacy-token support configuration only after accounting for lifetimes of circulating access tokens, refresh tokens/grants, and caches. If rollback is needed due to deployment errors, **do not disable audience validation unconditionally**; prefer reverting to securely verified token/route issuance config while handling affected Clients per playbook. Already-issued tokens do not automatically change audience just because RS config changes.

## 15. API Audience Test Matrix

To test accurately, generate test tokens via a controlled AS and verify **actual outcomes at the RS**. Never use production tokens or real passwords in fixtures.

| Group | Input | Expectation |
|---|---|---|
| Valid | Opaque token `active=true`, `aud=tasks-api`, has `tasks:read`. | Permits reading proper data if business permissions pass. |
| Wrong audience | Opaque token `active=true`, `aud=billing-api`, has `tasks:read`. | `401`; does not invoke task-reading logic. |
| Missing audience | Introspection omits `aud`, RS requires `aud`. | Reject per policy; alert on AS/RS contract mismatch. |
| Wrong audience type | `aud=null` or object instead of valid string/array. | Reject, do not loosely coerce types. |
| Valid multi-audience | `aud=[tasks-api,reports-api]`, policy allows. | May accept if an element matches and other policies pass. |
| Forbidden multi-audience | Array audience containing Tasks API when policy requires single-audience token. | Reject per RS profile. |
| Substring attack | `aud=https://tasks-api.example.com.evil.test`. | Reject, despite containing lookalike string. |
| Slash/alias | `aud=.../` when expected lacks trailing /. | Accept only if alias is explicitly declared. |
| Wrong issuer | Token from untrusted AS with audience matching Tasks API. | Reject. |
| Missing scope | Token has right audience yet lacks `tasks:write` on POST task. | `403 insufficient_scope`. |
| Missing record permission | Token has right audience and scope, user not in project. | Reject per business permissions. |
| Inactive token | Introspection `active=false` even if other metadata looks right. | `401`. |
| Introspection error | Timeout/5xx and cache miss. | Fail closed, appropriate service error. |
| Cross-API cache mistake | Billing RS reads `active=true` cache created by Tasks RS. | Billing still matches expected audience and rejects Tasks token. |
| JWT bad signature | Payload contains `aud=tasks-api` yet invalid signature. | Reject before using claims. |
| JWT valid signature, wrong `aud` | Valid `iss`, `aud=billing-api`. | `401`. |
| ID token instead of access token | ID token has audience equal to OAuth Client. | RS rejects due to wrong token profile/audience. |
| Cross-tenant | Token has right audience yet targets another tenant's resource. | Reject per tenant constraint. |
| Gateway misrouting | Tasks token sent to `/billing/**`. | Blocked by Billing route's audience policy. |
| Token exchange | Original token for Tasks; new AS-issued token for Billing. | Billing accepts only new token matching aud/scope and policy. |

**Time-bound testing:** for tokens with `exp` nearing expiration, never let introspection cache outlive expiration. For fast-revocation requirements, measure from AS update until every RS rejects the token, including cache and propagation delay.

## 16. Operational Observability and Resilience

Track:

- `401` rates by **audience mismatch**, **issuer mismatch**, **token inactive/expired** (internal labels), separated from `403` due to scope or business permissions.
- Introspection cache hit/miss ratios; p95/p99 latency of introspection and APIs.
- Count of `active=true` responses **missing `aud`** when the RS requires audience, to catch AS contract drift.
- Share of Clients still using legacy tokens, and attempts of tokens for other APIs at this RS.
- Requests rejected at gateway vs. service, avoiding double counting during analysis.
- AS introspection incidents (timeouts, 5xx, TLS, wrong credentials) and impact on the RS.
- Rate at which token revocations are observed by RSs within committed windows, across different nodes/regions.

**Safe logging:** log normalized error codes, policy/route names, and request IDs; permitted Client/tenant identifiers may be included, yet never log raw Bearer tokens, Authorization headers, refresh tokens, JWT payloads, or RS credentials. If correlation is needed, use keyed digests with restricted access, avoiding token leaks via cache keys or metric labels.

**Fail closed:** when the RS lacks a trustworthy introspection result, never accept requests just because the AS is temporarily unavailable. Use explicit timeouts, bounded retries, circuit breakers, and short caches if policy permits. Never turn infrastructure errors into `active=true` or guess audience when metadata is absent.

## 17. Case Study: Audience Validation for Tasks API and Billing API

### 17.1. Configuration and Scenario

A product has two APIs and one AS:

```text
Authorization Server: https://auth.example.com
Tasks Resource Server: https://tasks-api.example.com
Billing Resource Server: https://billing-api.example.com

Client: portal-web
Tasks scope: tasks:read
Billing scope: billing:read
```

The AS issues an **opaque access token** to portal-web with `aud=https://tasks-api.example.com` and `scope=tasks:read`. The Client uses this token to call Tasks API; the RS introspects and validates successfully.

Later, the Client accidentally reuses the same token when calling `GET https://billing-api.example.com/invoices`. Billing API's introspection may receive `active=true` since the token is still alive, yet it must reject because **`aud` does not contain Billing API**. If Billing API checks only `active=true`, that is an out-of-scope token acceptance vulnerability.

### 17.2. Handling Design

1. The AS configures `portal-web` to request only registered scopes/resources, restricting each access token's audience.
2. Tasks API configures expected audience as `https://tasks-api.example.com`, and Billing API configures expected audience as `https://billing-api.example.com`.
3. Each RS calls authenticated introspection or uses an unexpired cache, receiving `active` and AS-confirmed metadata.
4. Each RS checks **audience before applying scope and business permissions**; rejects tokens missing mandatory audience metadata.
5. If the Client needs to access Billing API, the Client must request a token intended for Billing API via a supported OAuth flow, or via appropriate token exchange/authorization if allowed by the AS.
6. Test wrong-issuer, wrong-aud, missing-scope, expired tokens, AS timeouts, and shared-cache scenarios to confirm consistent behavior.

### 17.3. Expected Outcomes

| Request | Token | Result |
|---|---|---|
| `GET /tasks` at Tasks API | `aud=tasks-api`, `scope=tasks:read`, active | May return `200` if task permissions pass. |
| `GET /invoices` at Billing API | `aud=tasks-api`, `scope=tasks:read`, active | `401 invalid_token` due to wrong audience. |
| `GET /invoices` at Billing API | `aud=billing-api`, `scope=billing:read`, active | May return `200` if invoice permissions pass. |
| `POST /tasks` at Tasks API | `aud=tasks-api`, only `scope=tasks:read` | `403 insufficient_scope` when API requires `tasks:write`. |
| `GET /tasks` at Tasks API | Cannot introspect and cache miss | Fail closed, return appropriate service error. |

## 18. Self-Check Questions

**1.** The AS returns `active=true` and `scope=tasks:read`, yet `aud=https://billing-api.example.com`. May Tasks API accept the token?  
**Answer:** No. An active token does not prove it was issued for Tasks API.

**2.** Introspection does not return `aud`, yet the Client also sends `X-Audience: tasks-api`. Can the RS use this header to let it pass?  
**Answer:** No. Audience must come from the AS/trusted verification source or an equivalent authorization contract, never from a Client-asserted header.

**3.** A JWT has `aud=tasks-api`, yet its signature has not been verified. Can we check audience and let the API return data?  
**Answer:** No. An unverified JWT payload is untrusted data. Signature, issuer, type/profile, expiration, and audience must all be checked before evaluating permissions.

**4.** A token has two audiences: Tasks API and Reports API. Should Tasks API automatically let it pass?  
**Answer:** Only when the AS issued a valid token and **Tasks API policy permits multi-audience**, one element matches expected audience, and scope plus business permissions both pass.

**5.** The Gateway verifies a token with `aud=tasks-api` on route `/tasks`. When routing to Billing API, can Billing API trust that token because the Gateway already verified it?  
**Answer:** No. Gateway and services must enforce the right audience for the target resource; verifying a token for Tasks API creates no permission to use it at Billing API.

**6.** The RS caches introspection metadata and the AS has revoked the token. Does checking audience let the RS immediately detect revocation?  
**Answer:** No. Audience checks the token's target destination; revocation depends on AS state and cache freshness. Appropriate TTL/invalidation and fail-closed policies are needed.

## 19. Standards References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Client, AS, RS model and access tokens.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): presenting Bearer tokens and `invalid_token`/`insufficient_scope` errors.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): verifying opaque tokens, `active`, `aud`, `scope`, and related metadata.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): `resource` parameter and restricting tokens to target resources.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): constraints when using JWT access tokens and verifying `aud`.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): verifying JWTs safely, preventing profile/algorithm confusion.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): obtaining tokens with appropriate audience for downstream services when AS supports it.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation and impact on token state.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): reducing risk of unintended bearer token usage and protecting OAuth flows.

**Key Takeaways:** **Issuer** tells who issued the token; **audience** tells which API may accept the token; **scope** tells which actions are authorized; and **business permissions** constrain specific resources. With opaque tokens, the RS gets audience from trusted introspection and matches it against the API's own configuration. With JWTs, the RS trusts audience only after cryptographic and profile verification. Any wrong-audience token, even with `active=true` or a valid signature, must be rejected at that API.
