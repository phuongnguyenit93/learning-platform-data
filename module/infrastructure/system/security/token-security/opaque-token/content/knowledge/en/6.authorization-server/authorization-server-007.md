# Scope Management

## 1. Why must the Authorization Server manage scopes?

In OAuth 2.0, a **Client** requests an **access token** to call a **Resource Server (RS)**. That token should not allow the Client to access every API and perform every action. **Scope** is a mechanism for expressing the authorization boundary granted to the Client, for example only reading a task list (`tasks:read`), or both reading and modifying (`tasks:read tasks:write`).

The **Authorization Server (AS)** is where it is decided which permissions are **allowed to be granted** in an OAuth flow: which scopes a registered Client may request, which subject has authority to consent, which scopes can be issued under the grant type, and whether the scope matches the target resource and current policy. After issuing the token, the **Resource Server** still must independently check scope, audience, and business permissions for each request.

For example, a web Client requests `tasks:read tasks:write` to call a task management API, but the user agrees only to read permission. The AS must reflect the **actually granted scope**, such as only `tasks:read`. When the Client uses the token to call `POST /tasks`, the RS must reject it if that operation requires `tasks:write`.

In the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, the key point is that **scope lives in the authorization decision**, not in the ability to read the token string. With an **opaque access token**, the Client and RS do not infer scopes from the token characters; the RS typically receives AS-confirmed scopes via **token introspection**. With a JWT access token, scopes may appear in claims validly verified by the RS. In both formats, **token format does not determine permission policy by itself**.

> **Principle:** The Client *requests* scopes; the AS *decides and grants* scopes; the RS *enforces* access permissions. A user approving a request does not mean the AS must grant every requested permission, and a token having a scope does not mean it can access every record.

## 2. Core vocabulary and responsibility boundaries

| Term | Meaning in scope management |
|---|---|
| **Scope** | String identifier for an authorization boundary, e.g., `tasks:read`. Names and meanings are agreed upon by the system/AS and RS; some scopes like `openid` carry semantics under their respective extension standards. |
| **Requested scope** | List of scopes the Client **proposes** when making an authorization request, typically in the `scope` parameter. |
| **Registered/allowed scope** | Scopes the Client **is permitted to request** per Client registration and AS policy. Not proof that the Client was granted the scope in a given token. |
| **Granted scope** | Scopes **actually granted by the AS** for that authorization/access token, which may be a subset of requested scopes. |
| **Consent** | Approval of the Resource Owner when required by flow and policy. The AS can still restrict permissions even if the user consented. |
| **Audience/resource** | Target API or resource of the token, often reflected by `aud` in metadata. Audience tells **where** the token is meant for; scope tells **what kinds of actions** the token permits. |
| **Authorization grant** | Mechanism for requesting tokens, such as Authorization Code + PKCE, Client Credentials, or Refresh Token. Grant type affects scope issuance conditions. |
| **Access token** | Authorization credential the Client brings to the RS. For opaque tokens, scopes are typically stored/associated at the AS and disclosed via introspection. |
| **Resource Server** | API deciding whether to allow an operation on a specific resource based on token verification results and application policy. |
| **Permission/role** | Business permissions or roles of a user/service. Can be used to determine granted scopes, but **not identical** to OAuth scopes. |

### 2.1. Which layers does a scope pass through?

Consider a request asking for `tasks:read`:

1. **Registration and policy:** AS knows Client `tasks-web` is permitted to request `tasks:read` for `tasks-api`.
2. **Authorization request:** Client sends `scope=tasks:read` in the authorization request.
3. **Decision:** AS evaluates grant type, Client status, user, consent, and policy limits.
4. **Token issuance:** AS issues an access token with the actually granted scope, linked to the client and target resource.
5. **Verification at RS:** RS checks that the token is still active, is intended for this API, and contains the required scope.
6. **Business authorization:** RS checks whether the subject has permission to read the **specific task** by owner/project/tenant.

If step 5 checks only `active=true` and skips scope, scope management at the AS does not protect the API. If step 6 is skipped, a token with `tasks:read` could expose tasks not belonging to the user.

## 3. Scope differs from audience, role, and object-level permissions

Three questions must be answered independently:

| Mechanism | Question | Example |
|---|---|---|
| **Audience** | "Which **API** was the token issued for?" | `aud=https://tasks-api.example.com`. |
| **Scope** | "Which **action scope** does the token carry?" | `tasks:read`. |
| **Business authorization (RBAC/ABAC/ownership)** | "May the subject perform that action on **this object**?" | User only reads tasks of projects they participate in. |

For example: a token is still active and has `tasks:read`, yet `aud` is `https://billing-api.example.com`. The tasks API must still reject it, even if the scope name matches. Conversely, a token with the right audience and scope does not necessarily have permission to read someone else's tasks.

**Role** usually describes a set of responsibilities like `project-admin`; **scope** describes an authorization boundary for a Client in an OAuth context. The AS may rely on roles to permit granting scopes, yet the RS should not infer that `tasks:write` automatically means "administer all projects".

**Scope is not a record filter**. For instance, `tasks:read` usually only indicates an operation type; filtering by tenant, project, owner, or data classification requires a separate policy mechanism at the RS or a trusted policy decision service called by the RS.

## 4. Designing a scope catalog for long-term operations

A mature system should have a **scope registry**: a formal catalog defining scope names, meanings, applicable resources, owners, and sensitivity levels. The registry can live in the AS's configuration/code/database; the example below is an **illustrative configuration**, not a mandatory OAuth schema.

```yaml
scopes:
  - name: tasks:read
    description: Read tasks visible to the authorized subject
    resource: https://tasks-api.example.com
    owner_team: tasks-platform
    sensitivity: normal
    consent_required: true
    supported_grants:
      - authorization_code
      - client_credentials
  - name: tasks:write
    description: Create and edit tasks allowed by business policy
    resource: https://tasks-api.example.com
    owner_team: tasks-platform
    sensitivity: elevated
    consent_required: true
    supported_grants:
      - authorization_code
  - name: system-jobs:run
    description: Trigger approved scheduled jobs
    resource: https://jobs-api.example.com
    owner_team: operations
    sensitivity: privileged
    consent_required: false
    supported_grants:
      - client_credentials
```

Fields such as `owner_team`, `sensitivity`, `consent_required`, and `supported_grants` are governance metadata designed by the system itself; **OAuth 2.0 does not prescribe YAML or these field names**.

### 4.1. Naming principles and boundary separation

- **Clear meaning:** `tasks:read` and `tasks:write` are clearer than `full_access`. Use consistent names across API docs, AS configuration, and RS policies.
- **Avoid overly broad scopes:** `admin` or `*` can create uncontrolled authorization boundaries. For sensitive operations, define dedicated scopes and add business permissions.
- **Avoid overly granular scopes:** creating one scope per task ID makes tokens hard to manage, constantly changing, and breaks contract stability. Per-record permissions belong in RS policy.
- **Define permission relationships explicitly:** `tasks:write` **does not implicitly include** `tasks:read` unless the AS/RS contract defines it that way. Do not interpret by prefix/substring matching.
- **Case-sensitive names:** in OAuth 2.0, scopes are case-sensitive value strings; Client and RS must match **exact elements**, not substrings.
- **Bind resources clearly:** services sharing the verb `read` should use namespaces or sufficiently tight resource/audience bindings to avoid issuing cross-API tokens.

According to RFC 6749, the `scope` parameter is a **space-delimited list of strings**, and the order of scopes carries no meaning. An AS can define custom scopes, but must be consistent in syntax and matching.

Example:

```text
scope=tasks:read tasks:write

# Tập scope gồm hai phần tử:
# { "tasks:read", "tasks:write" }
# "tasks:read" KHÔNG khớp "tasks:read-all"
```

Do not authorize by checking `scopeString.includes("tasks:read")` because it might mistakenly accept `tasks:read-all`. Parse the set of elements per the standard contract and match exactly.

### 4.2. Scopes by action or by object?

For a CRUD API, one can start with `tasks:read`, `tasks:create`, `tasks:update`, and `tasks:delete` if clear separation is required. If the domain only needs read/write, two scopes `tasks:read` and `tasks:write` may suffice. Choose granularity matching **API responsibilities**, sensitivity, consent needs, and governability.

For example, `tasks:delete` carries higher risk than `tasks:update`; the AS can restrict `tasks:delete` to confidential clients or special workflows. The RS still checks whether the caller has permission to delete the specific task, regardless of scope.

### 4.3. Standard scopes and custom scopes

- **`openid`** is an OpenID Connect scope to request an OIDC authentication context; do not treat `openid` as permission to read business API data.
- **`profile`, `email`** have OIDC semantics in the corresponding UserInfo/claims context; do not equate them with scopes for internal APIs.
- **`offline_access`** relates to requesting refresh tokens in OIDC under specific conditions, yet **is not a guarantee** the AS will always issue a refresh token. Refresh token issuance rules must follow the profile and AS policy.
- **Custom scopes** like `tasks:read` must be documented, versioned, and tested under the AS–RS–Client contract.

## 5. Scope issuance policy model at the Authorization Server

The AS should not trust that every scope a Client sends is valid. **The requested list** must be checked against multiple constraints:

```mermaid
flowchart TD
    A[Client yêu cầu scope và resource] --> B[AS xác thực hoặc nhận diện Client]
    B --> C{Scope có tồn tại và đúng cú pháp?}
    C -->|Không| X[Trả lỗi theo giao thức]
    C -->|Có| D{Client và grant được phép?}
    D -->|Không| X
    D -->|Có| E[Kiểm tra audience và chính sách tenant]
    E --> F{Có chủ thể người dùng?}
    F -->|Có| G[Đánh giá quyền, consent, rủi ro]
    F -->|Không| H[Đánh giá quyền service và policy]
    G --> I[Chốt tập scope thực cấp]
    H --> I
    I --> J{Có đáp ứng điều kiện phát token?}
    J -->|Không| X
    J -->|Có| K[Phát token với granted scope]
    K --> L[RS xác minh token và thực thi chính sách]
```

A set intersection helps visualize theoretical limits:

```text
eligible_scopes =
    requested_scopes
    ∩ client_registered_scopes
    ∩ grant_allowed_scopes
    ∩ resource_allowed_scopes
    ∩ tenant_policy_scopes
    ∩ subject_or_service_allowed_scopes
    ∩ consented_scopes_if_required
```

This is a **conceptual model**, not a mandatory protocol formula. Some conditions depend on each other, e.g., allowing `tasks:delete` only with strong authentication, or disallowing two conflicting scopes simultaneously. Invalid, disallowed, or partially granted requested scopes must follow AS policy and the corresponding OAuth response; **never silently turn a sensitive request into broader permissions**.

### 5.1. Common policy layers

| Policy layer | Example check | Consequence if unmet |
|---|---|---|
| Scope registry | Is `tasks:export` declared? | Request error, such as `invalid_scope`. |
| Client registration | Is `reporting-app` allowed to request `tasks:write`? | Reject request or grant subset per valid policy. |
| Grant type | `tasks:delete` only for Authorization Code, not Client Credentials. | Do not grant scope for an unsuitable grant. |
| Resource/audience | `tasks:read` applies only to `tasks-api`. | Do not issue token for wrong resource, or reject scope. |
| User/tenant policy | User is locked or tenant forbids export. | Refuse issuance or restrict scopes. |
| Consent | User approved only reading, not writing. | Grant only approved portion or reject flow per policy. |
| Risk/context | Sensitive operation requires additional authentication. | Require step-up authentication or reject. |
| Privileged approval | Admin scope requires an approved Client. | Do not grant scope to unapproved Clients. |

**Do not let the Client self-assert permissions:** parameters sent up like `scope=tasks:write` or `resource=https://tasks-api.example.com` are only **requests**, not granted decisions. The AS must verify against Client registration and trusted policy sources.

### 5.2. When granting fewer scopes than requested

According to RFC 6749, the AS may **fully or partially ignore** requested scopes per policy; when granted scopes **differ** from requested scopes, the AS **must** inform the Client of the actual granted scope via the `scope` parameter in the token response. When requested scopes are invalid, unknown, or malformed, the AS may return `invalid_scope` at the appropriate step.

Example where Client requests two permissions:

```text
requested = { tasks:read, tasks:write }
granted   = { tasks:read }
```

The Client must handle not having `tasks:write`, rather than assuming the requested list was granted. AS approval of a subset is appropriate only when the flow, product, and security contract permit it; an app requiring mandatory write operations may have to notify the user that sufficient permissions were not granted.

## 6. Managing scopes in Authorization Code + PKCE

The Authorization Code + PKCE flow suits interactive user apps, including public clients lacking a secure client secret. The AS remains responsible for validating the Client, redirect URI, `scope`, target resource, and approval decision.

### 6.1. Client requests minimal scope

Suppose:

- AS: `https://auth.example.com`.
- Client: `tasks-web`.
- RS: `https://tasks-api.example.com`.
- Registered Redirect URI: `https://app.example.com/oauth/callback`.
- Needed scope: `tasks:read`.

Abbreviated authorization request example:

```http
GET /oauth2/authorize?response_type=code&client_id=tasks-web&redirect_uri=https%3A%2F%2Fapp.example.com%2Foauth%2Fcallback&scope=tasks%3Aread&state=st_x7_example&code_challenge=ch_example&code_challenge_method=S256&resource=https%3A%2F%2Ftasks-api.example.com HTTP/1.1
Host: auth.example.com
```

`code_challenge=ch_example` is only a **placeholder**; real implementations must generate a random `code_verifier` and compute `code_challenge` per PKCE, using `S256`. `state` must be bound and matched by the Client against the original request to reduce session mix-up/CSRF risk. The `resource` parameter belongs to RFC 8707 and is sent only when supported by the AS.

The AS checks the scope list against Client registration, user policy, audience, and consent requirements. If granted, the AS returns an **authorization code** via the redirect URI and the Client exchanges the code at the token endpoint with `code_verifier`. **An authorization code is not an access token** and must not be used to call the RS.

### 6.2. AS returns access token with granted scope

Example token response, assuming the AS granted only read permission:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_7M2example",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "tasks:read"
}
```

The `access_token` value is an **opaque token**. Read permission does not live inside the string `opq_7M2example` in a way the RS can inspect on its own; the AS manages metadata/token state and the RS verifies via introspection. `expires_in` is the validity duration in seconds reported to the Client. Field names and metadata semantics follow standards and the integrated AS contract.

### 6.3. Consent is not the final check

A user may consent for a Client to read tasks yet have no permission to read tasks belonging to another project. When calling `GET /projects/other/tasks`, the RS must check the subject against the **accessed object**. The AS is responsible for the permission scope granted to the Client; the RS enforces the final access policy.

The AS may skip the consent screen when a prior decision exists or due to trusted-app policy. Not showing consent **does not** mean skipping checks on scope, client, user, and resource.

## 7. Managing scopes with Client Credentials

The **Client Credentials** flow is for services representing themselves. There is no user consent step; the AS evaluates permissions based on **Client identity and configuration** along with resource and service policies.

For example, `batch-worker` is only allowed to request `tasks:read` for the tasks API:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <credentials-cua-batch-worker>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=tasks%3Aread&resource=https%3A%2F%2Ftasks-api.example.com
```

The `resource` parameter is optional and requires the AS to support Resource Indicators; credentials in the header are illustrative only. Use HTTPS and do not write credentials/tokens to logs.

**AS decision:**

1. Authenticate Client with an appropriate method (e.g., HTTP Basic, mTLS, or private-key JWT).
2. Verify Client is permitted to use `client_credentials`.
3. Verify `tasks:read` is in the Client's allowed scope set on `tasks-api`.
4. Check quotas/risk policies or service approvals if any.
5. Issue an access token carrying **service** permissions, without assuming an end user exists.

If a technical Client requests `tasks:write` without being registered for it, the AS must reject or apply an appropriate subset policy and clearly report the actually granted scope. Do not use a Client's knowledge of a client secret as a reason to grant all permissions. In service-to-service designs, register **separate clients per service and environment** for accurate revocation and auditing.

## 8. Refresh Tokens, scopes, and the no-privilege-escalation principle

A refresh token, when issued by the AS, helps the Client request new access tokens. **Refreshing must not be used to self-escalate permissions** compared to the original authorization grant.

For example, the Client holds a grant for `tasks:read tasks:write`, yet wants a new access token only for `tasks:read`:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=rt_example&client_id=tasks-web&scope=tasks%3Aread
```

The example assumes a public client; a confidential client still must authenticate per AS requirements, and refresh token policy can add Client binding measures.

According to RFC 6749, the `scope` parameter of a refresh request **must not contain scopes beyond those originally granted**; if `scope` is omitted, it is generally interpreted as the original scope per protocol, though the AS can still reduce permissions under current policy. The AS must protect refresh tokens, check revocation status, and not issue new access tokens exceeding allowed bounds.

### 8.1. Permission changes between refreshes

Suppose a user is removed from a project after receiving a refresh token. When administrative permissions change, the AS must have a clear policy: block refresh, reduce scopes, or update the grant. **A retained `tasks:read` scope does not mean permission to read every task stays unchanged**; the RS still checks dynamic permissions on data.

For high-privilege scopes, the AS may require re-authorization, strong authentication, or new consent when the Client wants to expand access. Never "automatically add" permissions to new access tokens merely because a scope registry table gained a new entry.

## 9. Issuing opaque tokens bound to scopes

An opaque access token is usually an unpredictable random string serving as a reference to AS state. The AS can store information about Client, subject, actually granted scopes, audience, expiry, and revocation status.

Example logical record in the token store:

| Attribute | Illustrative value | Meaning |
|---|---|---|
| `token_digest` | HMAC/digest of token | Lookup key without storing raw tokens in an easily readable table if design supports it. |
| `client_id` | `tasks-web` | Client issued the token. |
| `subject_id` | `user-42` | Related subject, when a user is involved. |
| `granted_scopes` | `["tasks:read"]` | Set of **granted** scopes, not what the Client asked for. |
| `audience` | `https://tasks-api.example.com` | Target resource. |
| `expires_at` | UTC timestamp | Time limit within which the token is accepted. |
| `revoked_at` | `null` | Revocation status. |
| `grant_id` | `grant-42` | Link to authorization/refresh token per design. |

This is an **illustrative internal design**, not a mandatory structure of opaque tokens or RFCs. Different ASs use databases, distributed stores, or custom structures. What is mandatory for security is that the AS can accurately determine and return **the status and permission scope** of the token at check time.

When the AS returns the token to the Client, the Client generally does not need and should not interpret the opaque token's content. The Client can learn the granted `scope` from the token response; the RS must **trust AS-verified metadata**, not trust a Client-supplied header such as `X-OAuth-Scope: tasks:write`.

## 10. Publishing scopes via token introspection

**Token introspection** (RFC 7662) lets an authorized RS send a token to the AS to learn whether the token is active and which permissions it has. This is an essential mechanism when the RS cannot decode opaque tokens itself.

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server
    U->>C: Chọn đọc danh sách task
    C->>AS: Xin scope=tasks:read qua OAuth grant
    AS->>AS: Kiểm tra client, consent, audience, policy
    AS-->>C: Opaque access token
    C->>RS: GET /tasks + Bearer token
    RS->>AS: POST introspect, RS tự xác thực
    AS-->>RS: active=true, scope, aud, exp
    RS->>RS: Kiểm tra scope và quyền từng task
    RS-->>C: 200 nếu được phép, lỗi nếu không
```

Example of an RS authenticating with the AS and sending the token:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credentials-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_7M2example&token_type_hint=access_token
```

The AS may return:

```json
{
  "active": true,
  "client_id": "tasks-web",
  "sub": "user-42",
  "scope": "tasks:read",
  "aud": "https://tasks-api.example.com",
  "iss": "https://auth.example.com",
  "exp": 1893456000,
  "token_type": "Bearer"
}
```

Under RFC 7662, `active` is a required field in an introspection response; other fields are metadata the AS may return per policy and integration profile. `scope` is usually a space-delimited string list. `aud` may be a string or list depending on profile; the RS must understand the AS's exact contract. `exp` represents the expiration timestamp in **Unix time in seconds**.

If the token is invalid, expired, revoked, or the AS does not allow the caller to receive metadata, the response may be:

```json
{
  "active": false
}
```

**The RS must not infer** detailed causes from `active=false` and must not treat `active=true` as permission to access every API. An introspection response for an active token is only **an input** to the RS's authorization policy.

### 10.1. The AS must protect scope data at introspection

- Allow only **authenticated and authorized** RSs/introspection callers; endpoint must use TLS.
- Apply metadata disclosure policies per API/audience if needed; prevent one RS from reading sensitive info of tokens meant for another RS.
- Check token status, client/grant, expiration, and revocation before returning `active=true`.
- Clearly define which `scope` fields are required for the RS and how to handle missing metadata. If policy requires scope and the response lacks it, the RS must **deny per policy**, never assuming full permissions.
- Do not write Bearer tokens, client secrets, or full sensitive introspection bodies into access logs.

**Infrastructure errors differ from `active=false`:** when the AS times out or returns 5xx, the RS has no reliable introspection decision. The RS must fail closed (optionally using still-valid cache per policy) and return an appropriate service error; never pass requests through because "the AS is down".

## 11. How does the Resource Server interpret scopes?

Each API should maintain a **scope-to-action mapping** controlled by the RS owning team, optionally sharing a registry source with the AS to prevent configuration drift.

| API | Required scope | Additional checks at RS |
|---|---|---|
| `GET /v1/tasks` | `tasks:read` | Filter tasks by user, project, tenant. |
| `GET /v1/tasks/{id}` | `tasks:read` | Subject must be allowed to read task `id`. |
| `POST /v1/tasks` | `tasks:write` | Check permission to create tasks in the project. |
| `PATCH /v1/tasks/{id}` | `tasks:write` | Permission to edit task, workflow status, tenant. |
| `DELETE /v1/tasks/{id}` | `tasks:delete` | Delete permission, audit, and sensitivity policy. |

### 11.1. Minimal checking algorithm

```text
function authorizeApiRequest(request, requiredScope, expectedAudience):
    token = extractSingleBearerToken(request)
    if token is missing:
        return 401

    inspection = introspectFromTrustedAS(token)
    if inspection failed due to timeout or service error:
        return 503  // fail closed, không nhầm với active=false
    if inspection.active != true:
        return 401

    if not matchesTrustedIssuerAndAudience(inspection, expectedAudience):
        return 401
    if isExpiredAccordingToPolicy(inspection):
        return 401

    grantedScopes = parseScopesAsExactSet(inspection.scope)
    if requiredScope not in grantedScopes:
        return 403

    if not subjectCanAccessObject(inspection, request.resource):
        return 403

    return ALLOW
```

The pseudocode only illustrates responsibilities; in real builds, introspection method, caching, issuer check, audience check, scope mapping, HTTP errors, and record-level permissions must use configured libraries and contracts. **Do not trust an introspection object supplied by the Client**.

### 11.2. Distinguishing `401` from `403`

- **`401 Unauthorized`:** missing token or unaccepted token; with Bearer, an appropriate `WWW-Authenticate` header can be returned. Expired/inactive tokens typically fall here.
- **`403 Forbidden`:** token is valid yet lacks permission, e.g., missing `tasks:write`. RFC 6750 defines the `insufficient_scope` error; the header may declare the required scope per policy.
- **`503 Service Unavailable`:** a reasonable choice when the RS cannot verify the token because introspection failed and no trusted cached result exists. This is not evidence that the token is invalid.

Example rejection due to insufficient permissions:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="tasks:write"
Cache-Control: no-store
```

Avoid leaking internal admin/security scope details in error messages if it could help unauthorized actors probe permission structures; response detail must follow the API contract.

## 12. Scopes and JWT access tokens: what stays the same?

If the AS also issues JWT access tokens (e.g., per RFC 9068), scopes may reside in the JWT's `scope` claim. The RS can validate JWTs locally when appropriately configured:

1. Trust only issuer and JWKS signing key sets from trusted configuration, verifying signatures with an allowlisted algorithm.
2. Check token profile/type matching an access token, `iss`, `aud`, `exp`, `nbf` (if any), and required claims.
3. Parse AS-signed scopes into an exact set of values and verify the scope required for the action.
4. Check object, tenant, or project permissions per RS policy.

**Do not decode and immediately trust a scope claim**: a JWT payload can be read and altered by any tool; only claims after **signature verification and trust bindings** can participate in security decisions. Signed-only JWTs typically have readable payloads, so avoid embedding unnecessary sensitive info into scopes/claims.

When permissions change, a signed JWT can continue carrying old scopes until expiration if the RS verifies only offline. With opaque tokens, the AS can update state or metadata for introspection, though RS caching still introduces delay. Therefore, **scope update strategy** must tie into token lifetime, revocation, and how the RS receives state.

## 13. Scope changes after token issuance

The AS must define behavior when a user loses permissions, a Client is blocked, a scope is deprecated, or tenant policy changes. There are at least three options:

| Strategy | How it works | Trade-offs |
|---|---|---|
| **Affect only new tokens** | Already-issued tokens retain scopes until expiration per initial contract. | Easy to operate, but permission changes lag. |
| **Revoke related tokens/grants** | AS marks inactive; new introspection returns `active=false`. | Faster reaction, though may require Client to re-acquire tokens; RS cache still lags. |
| **Dynamic permission checks on API calls** | RS queries current permissions/ownership beyond scope. | Fits object-level permissions, but increases dependency on policy system; must fail closed. |

**Reducing permissions does not mean altering the token string.** An opaque reference token can be associated with updated metadata by the AS depending on policy, yet changing the scope content of a live token requires considering auditing, caching, and contract consistency. A clearer approach in many systems is to **revoke the old token and issue a new token** with the exact scopes.

### 13.1. Delay window when the RS caches introspection

Suppose a token has `tasks:write`, and the RS caches `active=true` and `scope=tasks:write` for 60 seconds. The AS revokes write permission at 10:00. Even though the AS updated state immediately, the RS may continue allowing writes until cache expires or is invalidated via a reliable mechanism.

```text
positive_cache_ttl =
    max(0, min(policy_max_cache_ttl, exp - now))
```

This is an illustrative bound when the AS provides a valid `exp`. If `exp` is absent, a conservative TTL must be chosen per contract; never cache indefinitely. If the requirement is to revoke permissions within at most 10 seconds, a 60-second cache without guaranteed invalidation **does not satisfy** the requirement.

### 13.2. How does revocation relate to scopes?

RFC 7009 specifies the revocation endpoint for authorized Clients to request invalidation of access tokens/refresh tokens. When a Client is no longer permitted to request `tasks:write`, the AS may need to revoke related grants or refresh tokens to prevent continued issuance of tokens with old scopes.

Changing a Client registration from `tasks:read tasks:write` to `tasks:read` **does not automatically guarantee** every issued access token is immediately rejected by the RS. You must determine:

- Are already-issued tokens revoked?
- Can related refresh tokens/grants still issue old scopes?
- How long does the RS cache introspection results?
- Do cache-eviction events reach every RS/region?
- Do sensitive APIs need dynamic permission checks before committing?

For "logout all devices" behavior, revoking a single access token is usually insufficient if multiple refresh tokens or grants remain alive.

## 14. Defining scopes across multiple audiences, APIs, and tenants

One Authorization Server can issue tokens for multiple RSs, e.g., `tasks-api`, `billing-api`, and `admin-api`. Relying solely on a string like `read` makes it easy for the AS to create tokens with unclear scope boundaries. You can combine:

- Business-namespaced scopes: `tasks:read`, `billing:read`.
- Exact audiences: `https://tasks-api.example.com`.
- **Resource Indicators** (RFC 8707) when the AS supports the `resource` parameter, so the Client identifies the target API.
- Client registration/consent/policy per tenant, application, and grant type.
- Least-privilege tokens scoped per audience; do not combine sensitive scopes of multiple systems into one token without genuine need.

**Multi-tenant:** having the same scope name `tasks:read` does not mean a user in tenant A can read tasks of tenant B. The AS can restrict permissions by tenant, while the RS must verify tenant context and data access policies in the request, avoiding trusting a Client-asserted tenant parameter.

**Confused deputy:** an RS or backend must not take a token sent by a Client for one audience and forward it to call a downstream service as if that token were issued for the downstream service. If the system needs service-chain delegation, consider token exchange (RFC 8693) or requesting a token with appropriate audience/scope via the AS, with proper policy checks.

## 15. Governing consent, privileged permissions, and incremental authorization

### 15.1. Informed consent

For scopes requiring user consent, the AS should show sufficiently clear descriptions:

| Scope | User-friendly description |
|---|---|
| `tasks:read` | View tasks you have access to. |
| `tasks:write` | Create and modify tasks in projects you are permitted to access. |
| `tasks:delete` | Delete tasks according to granted permissions. |

Do not display raw technical scope names without explanation, especially for permissions that modify or delete data. Consent must bind to the exact Client and resource targets. The AS must decide whether consent is saved for future use, when it expires, and when re-prompting is required.

### 15.2. Incremental authorization

A Client should request only `tasks:read` when the user needs to view a list. When the user initiates a write action, the Client can trigger a **new authorization request** to ask for `tasks:write` through the AS, per supported profile. This reduces initial over-privileging.

Never mutate scopes inside an existing token or refresh token to add permissions. A new scope may require new consent, additional authentication, or different policy conditions.

### 15.3. Privileged scopes

Sensitive scopes such as `tasks:delete` or `admin:manage-users` generally require stronger controls than read scopes. Requirements may include:

- Granting only to approved Clients with appropriate authentication mechanisms.
- Specific grant and audience rules, avoiding exposing them in broad Client Credentials setups.
- Shorter lifetimes, usage monitoring, action limits, or step-up authentication.
- Scoped administrative consent/permissions, never relying solely on the Client sending `scope`.
- Ensuring the RS checks both scope and business permissions, never treating a scope as an override over all policies.

## 16. Change management and the scope registry lifecycle

A scope registry needs clear ownership, configuration versioning, and a change workflow, especially when the AS serves multiple API teams.

A suggested governance lifecycle:

1. **Propose scope:** the RS team describes the protected action, target resource, sensitivity, and why existing scopes are insufficient.
2. **Security review:** identify allowed Clients/grants, required consent, tenant/object permissions, and token leak impact.
3. **Register at AS:** add to the scope registry and policy mapping. Do not allow all existing Clients to request the new scope by default.
4. **Deploy at RS:** protect endpoints with exact scope checks; test missing scopes and wrong-audience tokens.
5. **Integration testing:** request tokens via real grants, introspect, verify actual granted scope fields and 401/403 outcomes.
6. **Operational monitoring:** track request rates with the new scope, `invalid_scope` errors, `insufficient_scope`, and anomalies.
7. **Deprecate/rename:** roll out a Client/RS compatibility path, handle legacy tokens and refresh tokens; remove the scope only when no supported dependencies remain.

### 16.1. Renaming or retiring an old scope

For example, replacing an overly broad `tasks:manage` with `tasks:read` and `tasks:write`:

- Publish an explicit **business** mapping; do not assume the new permissions equal the old ones.
- At the AS, stop issuing `tasks:manage` to new Clients and phase out legacy Clients per plan.
- At the RS, temporarily support both policies during a transition window while clearly specifying which permission each endpoint requires.
- Account for unexpired legacy tokens, refresh tokens/grants, Client Credentials consumers, and introspection caches.
- Once the support window ends, revoke/clean up remaining old tokens and remove unused scopes and mappings.

If a scope is discovered to be **dangerously over-broad**, do not wait for a routine deprecation cycle: the AS and RS need an emergency disablement/revocation procedure proportional to incident severity.

## 17. Protecting the Authorization Server from scope management errors

| Threat | Example | Mitigation |
|---|---|---|
| **Scope escalation** | Client sends `admin:all` on its own despite not being registered. | AS verifies Client's allowed scope list, grant, and policy; does not trust the request. |
| **Audience confusion** | Identical scope name across tasks and billing APIs. | Restrict resource/audience, require RS to check `aud`. |
| **Consent bypass** | Client adds `tasks:delete` after user approved only reading. | AS binds grant/consent to granted scopes; requires new consent or permission decision. |
| **Scope parsing error** | Checking substring `tasks:read` inside `tasks:read-all`. | Parse scope set properly, match exact elements. |
| **Excessive privilege** | `full_access` scope issued to every Client. | Design least privilege, Client registration, separate sensitive scopes. |
| **Stale authorization** | AS removed scope yet RS caches old `active=true`. | Appropriate TTL, invalidation, token revocation, and latency testing. |
| **Tenant mix-up** | Tenant A token used on tenant B data. | AS/RS bind tenant, issuer/audience, and data permissions. |
| **Refresh privilege growth** | Client refreshes and requests extra scope not in grant. | AS forbids scope elevation on refresh; start new authorization flow when needed. |
| **Misused ID token** | RS accepts ID token merely because it has an `email` claim. | RS accepts only access tokens per profile and verification policy. |
| **Bearer token theft** | Broad scope and token leaked in logs. | TLS, short-lived tokens, avoid logging, least privilege, consider mTLS/DPoP. |
| **Introspection outage** | AS fails, RS skips scope checks to keep API alive. | Fail closed, bounded caching, timeouts, and redundancy. |

### 17.1. Verifying the Client differs from verifying permissions

A Client having the right client secret **does not mean** it can request any scope. Client authentication proves the Client's identity to the AS; authorization policy determines granted permissions. Conversely, a **public client** cannot hold a long-term secret yet can still use Authorization Code + PKCE to request scopes within registered bounds and user consent.

### 17.2. Do not confuse user authentication with scope

If a user logged in successfully, that speaks only to authentication state. Scope indicates the authorization boundary for the Client; the RS still controls permissions on resources. To identify users under OIDC, apps can use ID tokens intended for Clients; do not treat ID tokens as API access tokens.

## 18. Designing a Policy Service layer for large-scale ASs

An AS serving multiple products can separate a **Policy Decision Point (PDP)** from endpoint logic, or implement policies directly inside the AS. Either way, scope issuance decisions must rest on trustworthy inputs and be auditable.

### 18.1. Minimum inputs for a decision

```text
ScopeGrantRequest {
  client_id
  grant_type
  authenticated_subject_or_service
  requested_scopes
  requested_resources
  tenant_context
  consent_state
  security_context
}
```

The output should contain **actually granted scopes**, approved resources/audiences, time limits, and decision reasons at a log-safe level. Do not send secrets or raw tokens to audit logs.

### 18.2. AS decision pseudocode

```text
function decideGrantedScopes(request, client, registry, policy):
    assert client.identityVerifiedAsRequiredForGrant
    assert client.isEnabled
    assert request.grantType in client.allowedGrantTypes

    requested = parseExactScopes(request.scope)
    if requested contains unknown, malformed or disallowed scopes:
        return invalid_scope_or_policy_denial

    resource = resolveRequestedResourceUnderTrustedPolicy(
        request.resources, client
    )
    assert resource is allowed for client and grant

    candidates = intersect(
        requested,
        client.registeredScopes,
        registry.scopesFor(resource),
        policy.scopesForGrant(request.grantType),
        policy.scopesForSubjectOrService(request.subject, resource),
        policy.scopesForTenant(request.tenant)
    )

    approved = applyConsentAndRiskPolicy(candidates, request)
    if approved does not satisfy issuance requirements:
        return deny_or_request_additional_authorization

    return {
        grantedScopes: approved,
        audience: resource,
        lifetime: policy.lifetimeFor(approved, client)
    }
```

This **does not replace the OAuth specification**: error responses, subset issuance support, audience bindings, and permission decision sources must be implemented according to the specific AS profile and OAuth flow. The set intersection simply shows **you cannot obtain a scope set broader than trusted limits**.

### 18.3. Performance principles

The AS should not query external permission systems unboundedly on every token issuance without timeouts/rate limits. Policy registries or user entitlements may be cached as needed, but must set appropriate TTLs and revocation mechanisms. When the permission decision system is unavailable, **do not automatically grant broad default scopes** to bypass infrastructure failures.

## 19. Scope management test matrix

Tests must verify both **AS decisions** and **RS enforcement**. A validly issued token is not proof that every endpoint protects permissions properly.

| Category | Input/condition | Expected result |
|---|---|---|
| Valid scope | Client registered for `tasks:read`, valid grant/resource. | AS can grant `tasks:read`; RS allows reading right objects. |
| Unknown scope | Client requests `tasks:superpower`. | AS rejects invalid scope request, typically `invalid_scope`. |
| Unregistered scope | Client has only `tasks:read` yet requests `tasks:write`. | AS does not grant `tasks:write` against policy; reports error or accurate subset scope. |
| Subset grant | Requests read + write, only read approved. | Token response announces `scope=tasks:read`; no write permission. |
| Wrong matching | Token has `tasks:read-all`, API requires `tasks:read`. | RS rejects; no substring matching. |
| Wrong audience | Token has `tasks:read` yet `aud=billing-api`. | Tasks RS rejects token. |
| User lacks permission | Token has `tasks:read`, subject not in project. | RS denies reading tasks of that project. |
| Unsuitable grant | Client Credentials requests `user-profile:write` meant only for user grants. | AS rejects or omits unsuitable scope. |
| Refresh tries elevating scope | Refresh grant has only read yet requests write. | AS does not grant write; reports error per contract. |
| Missing consent | Sensitive scope requires consent but is unapproved. | AS does not grant scope before policy is satisfied. |
| Expired opaque token | Token introspection returns `active=false`. | RS rejects token, typically `401`. |
| Missing metadata | AS returns `active=true` without required scope. | RS rejects per verification contract. |
| Permission removal | AS revokes token; RS caches old scope. | Blocking latency stays within committed target. |
| AS failure | RS cache miss, introspection timeout/5xx. | Fail closed; appropriate service error response. |
| Multi-tenant | Tenant A token with valid scope calls tenant B resource. | RS rejects due to tenant/ownership binding. |
| JWT/opaque migration | Both access token types carry equivalent permissions. | API policy reaches the same decision on both branches. |

An integration test suite should generate test tokens directly through the AS, store **safe test identifiers**, and compare actual introspection responses/RS conditions. Do not hardcode real access tokens in test code, and do not log live bearer values.

## 20. Case study: managing scopes for a task application

**Context:**

- `tasks-web`: interactive user app; registered to request `tasks:read` and `tasks:write`.
- `reports-batch`: report aggregation service, permitted to request only `tasks:read` via Client Credentials.
- `tasks-api`: RS protecting task read/write endpoints.
- `billing-api`: another RS, does not accept tokens meant only for tasks.
- AS issues **opaque access tokens**; RS checks introspection and enforces resource policies.

### 20.1. AS scope issuance matrix

| Client | Grant | Allowed scopes | Audience | Additional conditions |
|---|---|---|---|---|
| `tasks-web` | Authorization Code + PKCE | `tasks:read`, `tasks:write` | `tasks-api` | Permitted user, consent when needed. |
| `reports-batch` | Client Credentials | `tasks:read` | `tasks-api` | Valid service credential, read permission per service policy. |
| `reports-batch` | Client Credentials | `tasks:write` | `tasks-api` | **Not granted**, even though Client knows credential. |
| `tasks-web` | Authorization Code + PKCE | `billing:read` | `billing-api` | **Not granted** unless separately registered and approved. |

### 20.2. Three illustrative requests

**Request A — reading tasks succeeds**

Client `tasks-web` requests `tasks:read`, AS issues an opaque token with audience `tasks-api`. RS introspects and sees `active=true`, `scope=tasks:read`, and matching audience. After verifying the user may read the relevant tasks, RS returns `200 OK`.

**Request B — requesting excessive privileges**

Client `reports-batch` requests `tasks:write` even though registration allows only reading. AS checks Client Credentials and the scope registry and withholds write permission. If the AS has a subset issuance policy, the token response must reflect the actually granted scope and exclude write. When the service calls `POST /tasks`, the RS rejects.

**Request C — removing permissions after token issuance**

A user loses write permission at 10:00, yet an old opaque token has `tasks:write` cached at the RS until 10:01. The AS must have token revocation/update policies and cache invalidation to meet the permission reflection latency promised by the product. If the requirement is blocking within 10 seconds, a one-minute cache cannot be accepted without another guarantee mechanism. The RS should still check current business permissions for sensitive operations.

### 20.3. Operational metrics to observe

- Tokens issued by `client_id`, grant, audience, and **normalized scope set**, avoiding high-cardinality metric labels.
- Rejected scope requests due to unknown, unregistered, missing consent, or risk.
- Rates of `401 invalid_token` and `403 insufficient_scope` at RS, separating scope errors from introspection infrastructure errors.
- Introspection cache hit rate, p95/p99 latency, and revocation reflection delay.
- Clients still using deprecated scopes.
- Sensitive scope issuances, tracked by internal identifiers sufficient for auditing without exposing bearer tokens.

## 21. Misconceptions to avoid

| Misconception | Accurate understanding |
|---|---|
| "Whatever scope the Client asks for, the AS must grant." | AS checks registration, grant, consent, resource, and policy; actual granted scope may be narrower or the request rejected. |
| "The user consented, so the API must let it through." | Consent is part of authorization; RS still checks audience, scope, and resource policies. |
| "One role equals one OAuth scope." | Roles/permissions and scopes are distinct concepts, though AS may use roles to decide scope issuance. |
| "Scope substitutes for audience." | A token with the right scope but wrong audience must still be rejected. |
| "Opaque tokens cannot have scopes." | Scopes are stored/linked to the token at the AS and can be returned via introspection. |
| "Just `active=true` is enough." | RS still must check scope, audience, lifetime, and business permissions. |
| "Initially requested scopes equal the scopes in the token." | AS may issue a subset; Client must use the actually granted scope, not requested scope as the result. |
| "If you can read the scope in a JWT, you can trust it right away." | RS must verify signature and trusted claims before using JWT scopes. |
| "Changing Client registration automatically strips write from old tokens." | Already-issued/cached tokens may retain old state until expiry or revocation/update. |
| "Refresh tokens let you request extra permissions." | Refresh does not elevate scope beyond the original authorization grant. |
| "Having `tasks:read` lets you read every task." | RS must check permissions on specific tasks, tenants, and projects. |

## 22. Self-check questions

**1.** Client requests `tasks:read tasks:write` but AS grants only `tasks:read`. Should the Client call the task-editing API?  
**Answer:** It should not assume write permission. The Client must rely on the actually granted scope and handle missing permissions; the RS must still return `403` for operations requiring `tasks:write` when the token only has `tasks:read`.

**2.** An opaque token has `active=true` and `scope=tasks:read`, but `aud` is for `billing-api`. Should the tasks API accept it?  
**Answer:** No. Audience must match the protected RS, independent of scope.

**3.** A Client Credentials client has the right client secret and requests `admin:delete`. What must the AS evaluate?  
**Answer:** Client authentication is only the first step; the AS still must check allowed grant, registered scopes, audience, and privileged issuance policies.

**4.** A user granted `tasks:read` yet does not belong to the project containing task `t42`. May the API return the task's content?  
**Answer:** No. Scope authorizes the type of operation, while the RS must check permissions on the specific object.

**5.** A Client holds a refresh token bound to a grant allowing only `tasks:read`. The Client sends a refresh request asking for `tasks:write`. May the AS grant the new permission?  
**Answer:** Scope cannot be expanded beyond the grant via refresh; expanding validly requires going through a new authorization process per policy.

**6.** The AS just revoked an opaque access token containing `tasks:write`, and the RS caches `active=true` for two minutes. Can you promise blocking the token within 10 seconds merely because it was revoked at the AS?  
**Answer:** No. Cache TTL/invalidation and revocation latency testing must be designed to match the commitment, along with a fail-closed policy when introspection fails.

## 23. Standard references

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): defines scope, AS/Client/RS roles, grants, token responses, and `invalid_scope`.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): how to protect the Authorization Code flow.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): specifying target resources, helping restrict audience when requesting tokens.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): how the RS receives `active`, `scope`, `aud`, and metadata of opaque tokens from the AS.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): transmitting access tokens, `invalid_token` and `insufficient_scope` errors.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking tokens when permissions change or sessions end.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): representing scopes in JWT access tokens for comparison with opaque tokens.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): exchanging tokens to serve downstream services per valid audience/scope.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth security principles, limiting permissions, and protecting tokens.

**Key point:** Scope management is a lifecycle of **definition → Client registration → authorization request → policy and consent evaluation → actual scope issuance → RS enforcement → change/revocation**. The AS must grant least-privilege permissions by Client, grant, resource, and subject; the RS must verify opaque tokens via a trusted source and then check **scope, audience, lifetime, and resource permissions**. Cache TTLs, permission updates, and fault tolerance determine the security effectiveness of the entire design.
