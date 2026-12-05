# Verifying Audience

## 1. What is audience validation and why is it mandatory?

**Audience validation** is the step where a **Resource Server (RS)** confirms that an access token presented by a Client **was genuinely issued for the current resource/API**. In tokens or introspection results containing an `aud` field, that field represents the designated audience. The RS compares the verified audience against the **expected audience** taken from the RS's own trusted configuration, not from claims made by the request sender.

Suppose a system has three services:

- `https://tasks-api.example.com` — task management.
- `https://billing-api.example.com` — billing.
- `https://auth.example.com` — Authorization Server (AS).

The AS issues an access token to a Client to read tasks. The token has metadata `aud=https://tasks-api.example.com` and `scope=tasks:read`. If the Client or someone who stole the token sends it to the Billing API, the **Billing API must reject it**, even if the token has not expired, has not been revoked, and was issued by the same AS.

Reason: a token valid **at one resource** does not mean valid **at every resource**. Skipping audience verification creates risks of **token substitution** (using one service's token as authorization evidence for another service) and **confused deputy** (a service using its own authority to serve a request not authorized for the right target).

In the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, **opaque access tokens** are especially important. An opaque string does not have a structure the RS should decode itself to look up `aud`. The RS typically calls **token introspection** per RFC 7662, receives metadata from a trusted AS, and checks audience along with **scope, lifetime, revocation status, and business permissions**.

> **Core rule:** **Issuer** answers “who issued the token?”, **audience** answers “which API was the token issued for?”, **scope** answers “what kind of actions is the Client authorized to perform?”. All three conditions must be evaluated separately; passing one does not compensate for failing another.

## 2. Audience in the AS, Client, RS model

OAuth 2.0 components have different responsibilities:

| Component | Responsibility regarding audience |
|---|---|
| **Client** | Requests access tokens for the resources the app actually needs, via AS-supported mechanisms. Must not self-declare that an existing token works at another API. |
| **Authorization Server** | Verifies Client/grant/policy and determines the approved audience when issuing tokens. Manages token-associated metadata and discloses it via verification mechanisms. |
| **Resource Server** | Maintains the list of **trusted expected audiences** for the resource it protects and compares verified token/metadata against it. |
| **API Gateway/BFF** | If verifying at the edge, must select expected audience per **target route/resource**; never use one generic “valid token” flag across all backends. |
| **Downstream service** | Accepts only access tokens issued for itself, or an explicitly designed and verified token delegation contract. |

### 2.1. Difference between access token and ID token

In OpenID Connect (OIDC), an **ID token** typically has the **OAuth Client ID** as its audience because it serves the Client verifying the login event. An **access token** serves the API/Resource Server. Both may be JWTs, yet their purposes and verification steps differ.

For example, an ID token with `aud=tasks-web` intended for Client `tasks-web` is **not** evidence permitting calls to `tasks-api`. An API must check **token type/profile** and the **access token**'s expected audience, never accepting an ID token merely because its signature is valid or it has `sub`.

### 2.2. Audience does not replace object permissions

A token with the right `aud=tasks-api` and `scope=tasks:read` only satisfies two conditions:

1. The token targets the Tasks API.
2. The token covers authorization for the “read tasks” action category.

The RS must still verify whether the subject/service has permission to read the **specific task**, project, and tenant. If the user does not belong to `task-42`'s project, the request is still rejected even when both audience and scope match.

## 3. Where does audience come from? Understanding standard boundaries

Core OAuth 2.0 (RFC 6749) describes roles and access token usage, yet **does not require all access token formats to carry an `aud` field readable in the same way**. AS and RS must agree on:

- Which audience represents each logical resource?
- How do Clients request the target resource?
- Does the AS permit that Client to request a token for that audience?
- How is audience represented in **introspection responses**, JWT claims, or an equivalent trusted mechanism?
- How does the RS handle tokens with missing, wrong-type, or multi-audience values?

### 3.1. RFC 8707: Resource Indicators

**RFC 8707 — Resource Indicators for OAuth 2.0** allows a Client to send the `resource` parameter in supported flows to specify the resource the Client wishes to access.

Illustrative example:

```http
GET /oauth2/authorize?response_type=code&client_id=tasks-web&redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&scope=tasks%3Aread&resource=https%3A%2F%2Ftasks-api.example.com&state=s_example&code_challenge=challenge_example&code_challenge_method=S256 HTTP/1.1
Host: auth.example.com
```

`state` and `code_challenge` in the example are **placeholders**, not valid values for a real environment. Real Authorization Code + PKCE must use an appropriately random `code_verifier`, generate an `S256` challenge, and validate `state` per session. The `resource` parameter is used only when the AS supports this extension.

**A Resource Indicator is a Client request, not an authorization decision.** The AS must check that the registered Client is allowed to request that resource, the grant is valid, and user/service and scopes align. The AS may map the resource indicator to an internal audience; do not assume every AS must copy the raw `resource` string verbatim into `aud`.

### 3.2. When the AS does not support the `resource` parameter

An AS may determine audience via Client configuration, registration, dedicated token endpoints, or a documented profile mechanism. Even then, a **trusted target-resource binding contract** must exist.

Never infer that omitting `resource` means the token is permitted across **all APIs**. If an AS provides no way for RSs to distinguish tokens meant for different APIs, that is an integration design flaw to fix before widening the trust boundary.

## 4. How to define expected audience for a Resource Server

**Expected audience** is one or more identifiers the **RS is configured to accept** after verifying the token. A system may use an HTTPS URL such as `https://tasks-api.example.com` or another logical identifier, provided AS/RS agree on exact semantics.

| Logical resource | Illustrative expected audience | Protection scope |
|---|---|---|
| Tasks API | `https://tasks-api.example.com` | Task management API. |
| Billing API | `https://billing-api.example.com` | Billing and payments API. |
| Reports API | `https://reports-api.example.com` | Report generation and download API. |
| Jobs API | `https://jobs-api.example.com` | Background job execution API. |

A token with `aud=https://tasks-api.example.com` is not automatically accepted by the Reports API, even if the Reports API can read Tasks data through a separate authorization mechanism.

### 4.1. Distinguishing logical identifiers from actual hostnames

An RS may sit behind a load balancer or gateway, using internal host `tasks-svc.cluster.local` and public URL `api.example.com/tasks`. **Expected audience does not necessarily equal the request's hostname**; it is the resource identifier approved by the AS and RS.

Mistake:

```text
expectedAudience = request.headers["Host"]
```

A Client or misconfigured proxy can control this value. If policy reads directly from a caller header, an attacker can cause the RS to pick a different expected audience.

Safer approach:

```text
route = trustedRouter.resolve(request)
expectedAudience = deployedPolicy.audienceFor(route.resourceId)
assert expectedAudience is configured and approved
```

If the system has multiple hosts/tenants, selecting route and tenant must rely on **trusted configuration/identifiers**, then apply the corresponding expected audience.

### 4.2. Be careful with slashes, paths, and aliases

The following strings are **not naturally equivalent** in audience validation:

```text
https://tasks-api.example.com
https://tasks-api.example.com/
https://tasks-api.example.com/v1
https://tasks-api.example.com.evil.test
```

The RS should not arbitrarily strip paths, drop trailing `/`, change case, match prefixes, or match substrings. If an organization needs to accept multiple audience names during a migration, it must declare a **specific alias allowlist** with an expiration deadline.

### 4.3. Audience is not permission for “all APIs on the same domain”

A gateway may expose multiple APIs under `https://api.example.com`. Sharing one hostname across endpoints does not mean any token with `aud=https://api.example.com` should be accepted at all services. When sensitivity levels differ, separate audiences by **logical resource/trust boundary**, not merely deployment topology.

## 5. Audience and scope must be evaluated together

Audience says **“where”**, scope says **“what can be done”**. Two values can both look right in name yet still fail to authorize:

| Token `aud` | Token `scope` | Request | Conclusion |
|---|---|---|---|
| Tasks API | `tasks:read` | `GET /tasks` at Tasks API | May be allowed, after checking expiry and data permissions. |
| Billing API | `tasks:read` | `GET /tasks` at Tasks API | **Reject wrong audience**. |
| Tasks API | `tasks:read` | `POST /tasks` needing `tasks:create` | **Insufficient scope**. |
| Tasks API | `tasks:delete` | `DELETE /tasks/42` yet subject lacks delete rights on task 42 | **Insufficient business permission**. |
| Tasks API | `tasks:read` | Expired token or `active=false` | **Token rejected**. |

**Do not use scope as audience:** `scope=read` can exist on multiple APIs. Without resource binding, read access from a less sensitive API could be misused at a critical data API.

**Do not use audience as scope:** a token intended for the Tasks API does not automatically grant permission to read, edit, or delete every task. The RS must map actions to scopes and enforce business authorization.

## 6. Verifying opaque access token audience via introspection

This is the core flow of the lesson. An **opaque access token** is presented by the Client to the RS as a bearer; the RS need not guess the token string's structure. Instead, the RS calls a trusted AS's **introspection endpoint** per RFC 7662.

### 6.1. Client calls API

```http
GET /v1/tasks HTTP/1.1
Host: tasks-api.example.com
Authorization: Bearer opq_72R_example
```

`opq_72R_example` is an illustrative value. It contains no audience info that the RS may infer by slicing the string. The RS must extract exactly one Bearer token per supported profile, enforce size limits, and never log tokens.

### 6.2. RS calls AS

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credentials-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_72R_example&token_type_hint=access_token
```

This is an example of a **confidential RS** using its own credentials to introspect. The actual method may be HTTP Basic, mTLS, private-key JWT, or another AS-supported mechanism. All exchanges must be protected with TLS; `token_type_hint` is only a hint, not proof that the token is an access token.

### 6.3. AS returns permitted metadata

Example introspection response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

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

The RS treats this response only as **verification input**. Minimum checks per contract:

1. Response arrives from the **configured AS endpoint**, TLS connection is verified, and the RS is authenticated/authorized by the AS.
2. HTTP response succeeded, JSON matches schema; `active` must be Boolean and equal `true`.
3. `aud` value from the AS matches the **Tasks API's expected audience**.
4. Issuer/source metadata meets trust policy; if the contract requires `iss`, verify it strictly.
5. Token is unexpired, matches token type/profile, and does not violate sender constraints if present.
6. `scope` suffices for the action, then check permissions on task/project/tenant.

**HTTP 200 does not mean the token is active.** The AS can return `{"active":false}` in a successful HTTP introspection response. In that case the RS rejects the token, without continuing to check scope to let it slip through.

### 6.4. Is audience a required field in introspection?

Per **RFC 7662**, the **`active` field is required**; `aud`, `iss`, `scope`, `exp`, and many other fields are **optional metadata at the standard level**.

However, if the RS relies on `aud` to distinguish target resources, the **RS–AS contract must require sufficiently trusted audience info**. For instance, AS returns:

```json
{
  "active": true,
  "scope": "tasks:read"
}
```

If RS policy requires `aud`, this response **fails verification requirements**. The RS must not assign `aud=tasks-api` itself merely because the request URL targets Tasks API, nor interpret missing `aud` as a token usable everywhere.

When the AS does not support `aud`, fix the configuration/integration or use an equivalent resource binding **designed with verifiable evidence**. Do not drop audience validation merely for integration convenience.

### 6.5. Verification diagram

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization Server
    participant T as Tasks API
    C->>AS: Xin token cho tasks-api với tasks:read
    AS->>AS: Kiểm client/grant/resource/scope
    AS-->>C: Opaque access token
    C->>T: GET /tasks + Bearer token
    T->>AS: POST introspect (RS tự xác thực)
    AS-->>T: active=true, aud=tasks-api, scope=tasks:read
    T->>T: So expected audience và điều kiện token
    T->>T: Kiểm scope và quyền trên dữ liệu
    T-->>C: 200 nếu đủ quyền; ngược lại trả lỗi phù hợp
```

## 7. Checking exact data type and shape of `aud`

RFC 7662 permits `aud` to appear as a string or list of strings per metadata/profile. JWT `aud` also carries audience semantics and may be a string or string array. **The RS must explicitly define which shapes it accepts**, never coercing types arbitrarily.

### 7.1. `aud` as a string

```json
{
  "active": true,
  "aud": "https://tasks-api.example.com"
}
```

If the expected audience is `https://tasks-api.example.com`, the RS can evaluate the audience condition as satisfied once metadata is verified.

### 7.2. `aud` as a string array

```json
{
  "active": true,
  "aud": [
    "https://tasks-api.example.com",
    "https://reports-api.example.com"
  ]
}
```

Two policies may exist:

- **Allow multi-audience:** token passes the audience check when it contains the RS's identifier within the AS-issued audience set, with extra constraints if any.
- **Require single-audience:** RS only accepts tokens dedicated to a single audience and rejects multi-audience tokens, even when the RS's name appears in the array.

Every RS is not required to accept multi-audience tokens. Policy selection must be based on trust boundary architecture, token replay exposure, and AS/RS conventions.

### 7.3. Missing or wrong-type data

The following values are not valid audience metadata for an RS requiring `aud` under a string/string-array contract:

```json
{"active": true, "aud": null}
```

```json
{"active": true, "aud": {"service": "tasks-api"}}
```

```json
{"active": true, "aud": [42, "https://tasks-api.example.com"]}
```

Do not coerce numbers to strings, do not ignore wrong-type elements inside a list to “let it pass”, and do not treat `null` as matching any audience. **Fail closed** and record the schema/integration error appropriately.

### 7.4. Exact matching table

| Token audience | Tasks API expected audience | Result |
|---|---|---|
| `https://tasks-api.example.com` | `https://tasks-api.example.com` | Match. |
| `https://tasks-api.example.com/` | `https://tasks-api.example.com` | No automatic match. Accept only if alias is declared. |
| `https://tasks-api.example.com/v2` | `https://tasks-api.example.com` | No automatic match. |
| `https://tasks-api.example.com.evil.test` | `https://tasks-api.example.com` | No match, despite sharing the same prefix. |
| `https://billing-api.example.com` | `https://tasks-api.example.com` | No match. |
| Missing `aud` | `https://tasks-api.example.com` | Fails if `aud` is required. |

Use exact string/identifier comparison functions per contract; if URI canonicalization is needed, AS and RS must agree on the **same algorithm and allowlist**, never letting the Client define it.

## 8. Audience verification algorithm at the RS

An audience checker should accept **verified metadata**, not Client-declared headers:

```text
function audienceMatches(verifiedAud, expectedAudiences, policy):
    if expectedAudiences is empty:
        return false    // Cấu hình lỗi, không bật allow-all

    if verifiedAud is a nonempty string:
        tokenAudiences = [verifiedAud]
    else if verifiedAud is a nonempty array of nonempty strings:
        tokenAudiences = verifiedAud
    else:
        return false

    if policy.singleAudienceOnly and length(tokenAudiences) != 1:
        return false

    for audience in tokenAudiences:
        if audience exactly equals a registered expected audience:
            return true

    return false
```

**Do not match by substring:**

```javascript
// SAI: có thể cho phép audience gần giống, giả mạo prefix.
const ok = tokenAudience.includes("https://tasks-api.example.com");

// ĐÚNG VỀ NGUYÊN TẮC: so định danh chính xác sau khi xác minh metadata.
const okExact = tokenAudience === "https://tasks-api.example.com";
```

The code example covers only **audience matching**, not a full OAuth validator. In production systems, it must be combined with issuer/source trust, token type, expiration, scope, and data permissions.

### 8.1. End-to-end validation pseudocode with opaque tokens

```text
function validateApiRequest(request, resourceConfig):
    bearer = extractSingleBearerToken(request)
    if bearer is missing or malformed:
        return REJECTED_401

    result = getFreshVerifiedIntrospectionOrCallAS(
        bearer,
        resourceConfig.trustedAs,
        resourceConfig.introspectionClient
    )

    if result has timeout/TLS/HTTP/authentication/schema error:
        return INDETERMINATE_503   // Fail closed, không cho phép

    if result.active != true:
        return REJECTED_401

    if not trustedIssuerAndProfilePass(result, resourceConfig):
        return REJECTED_401

    if not audienceMatches(
        result.aud,
        resourceConfig.expectedAudiences,
        resourceConfig.audiencePolicy
    ):
        return REJECTED_401

    if not tokenTimeAndBindingChecksPass(result, resourceConfig):
        return REJECTED_401

    if not exactRequiredScopesSatisfied(result.scope, request.operation):
        return INSUFFICIENT_SCOPE_403

    if not objectAndTenantPolicyAllows(result, request.resource):
        return RESOURCE_DENIED_403_OR_404

    return PERMIT
```

Pseudocode is a **conceptual design**. Depending on the AS, `iss` may be absent from introspection; when the RS requires `iss`, a missing field is an error. If the contract uses an authenticated endpoint to bind the AS instead of `iss` in the response, that source must be pre-selected reliably and the binding mechanism must be explicit. **Never** infer issuer by parsing an opaque string.

### 8.2. Error policy when audience is wrong

A token issued for another API is **invalid at the current RS**. Typically, the API returns **`401 Unauthorized`** with Bearer error `invalid_token` per RFC 6750 when appropriate.

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
```

Unlike a token with the right issuer/audience/expiry that **lacks the operation's scope**, which typically returns `403 Forbidden` and possibly `insufficient_scope`. Never expose details of the token's actual audience in messages to unauthorized callers.

## 9. Verifying `aud` in JWT access tokens

An AS can issue **JWT access tokens**, e.g., per **RFC 9068**. Audience is then represented in the JWT's `aud` claim. However, **being able to read a JWT payload is not trusted evidence**.

### 9.1. Mandatory verification steps

1. RS knows in advance the **trusted issuer**, JWT access token profile, and **expected audience** via configuration.
2. Bound accepted JWT size/format. Check token type/profile; do not mistakenly accept an ID token.
3. Only use verification algorithms in an **allowlist** and keys belonging to the configured issuer's JWKS/trusted source.
4. **Verify the signature before trusting claims**; never trust an algorithm or key URL arbitrarily specified by the token itself.
5. Check `iss`, `aud`, `exp`, `nbf` if present, token type, and mandatory profile claims.
6. Check operation `scope`/permissions and permissions on specific resources.
7. If the token is sender-constrained (mTLS/DPoP), verify proof of key/certificate possession per profile.

Example illustrative payload **unsigned, not a valid access token**:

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

A JWT with the right `aud` yet invalid signature **must be rejected**. A validly signed JWT whose `aud` is the Billing API **must also be rejected by the Tasks API**.

### 9.2. `kid`, JWKS, and issuer confusion

The `kid` field in a JWT header is used to **select a key** within an already source-verified key set. Never fetch an arbitrary JWKS from a token-supplied URL or accept issuer A's key to verify issuer B's token.

If there are multiple issuers, each issuer has its **own trust configuration and key set**, plus issuer/audience binding policies. A token carrying the API's audience yet coming from an unapproved issuer must still be rejected.

### 9.3. Where do opaque and JWT differ?

| Aspect | Opaque + introspection | Locally verified JWT |
|---|---|---|
| Audience source | AS metadata returned via authenticated introspection or trusted cache. | `aud` claim from a **signature/profile-verified** JWT. |
| State control | AS can update `active`; RS cache affects freshness. | Signatures/claims do not change automatically upon AS revocation; needs extra state for early revocation. |
| AS dependency at request time | May require introspection round trip unless valid cache exists. | Can verify offline using currently valid trusted keys. |
| Scope/permission check | Still mandatory. | Still mandatory. |
| Token intended for another API | Reject. | Reject. |

**No permissive fallback:** when JWT validation fails on signature/audience, do not fall back to an opaque introspection branch merely to find a way to admit it. If the system genuinely supports introspection for JWTs, that must be an **explicit verification profile with the same security constraints**, not a bypass around signature verification.

## 10. Multi-audience tokens: benefits and risks

An access token with multiple audiences can be used across multiple RSs per policy. This can make sense for a group of APIs sharing a trust boundary, yet **increases the token's blast radius if compromised**.

### 10.1. Questions that must be answered

- Did the AS approve **each resource** in the audience array for the Client/grant?
- Do the APIs share verification standards, sensitivity levels, and revocation policies?
- Does a scope named `read` across two APIs share the same semantics?
- Might a less-trusted backend receive the token and use it to call a more sensitive API?
- Can it be split into **separate tokens per audience** to shrink the blast radius?

Multi-audience tokens should not be the convenient default. When two RSs have differing security requirements, **one dedicated token per resource** usually yields a more controllable authorization model.

### 10.2. Policy restricting multi-audience

A sensitive API may require:

```yaml
# Cấu hình RS minh họa, không phải YAML chuẩn của OAuth
audiencePolicy:
  expected: https://payments-api.example.com
  requireAudience: true
  allowMultipleAudiences: false
```

If the AS issues `aud=[payments-api,reports-api]`, the RS will reject even though Payments API is in the list. This is an **internal policy** that needs agreement with the AS/Client prior to rollout.

### 10.3. Do not treat the audience set as a list of scopes

The `aud` array does not justify inferring “the token can do everything at each API”. Each RS must still check `scope` and request permissions. Multiple audiences **do not** mean multiple permissions.

## 11. Calling downstream APIs: why not forward the token as-is?

Scenario: Client calls Tasks API with an access token meant for Tasks API, yet Tasks API needs to call Billing API to fetch payment status.

**Wrong by audience principle:**

```text
Client --token aud=tasks-api--> Tasks API
Tasks API --cùng token aud=tasks-api--> Billing API
Billing API chấp nhận vì "đã có bearer token"
```

The Billing API should not trust a token that the AS intended solely for the Tasks API.

### 11.1. Two better models

**Model A — Client Credentials:** Tasks API uses its own service identity to request a token intended for Billing API with appropriate scopes. This represents **Tasks service permissions**, not automatically representing the user.

**Model B — Token Exchange:** when preserving user delegation context is needed, the AS may support **OAuth 2.0 Token Exchange (RFC 8693)**. Tasks API presents appropriate credentials to the AS; the AS checks policy and issues a **new token** with Billing API audience and approved scopes.

```mermaid
sequenceDiagram
    participant C as Client
    participant T as Tasks API
    participant AS as Authorization Server
    participant B as Billing API
    C->>T: Token aud=tasks-api
    T->>T: Kiểm đúng audience/tasks scope
    T->>AS: Xin token exchange cho billing-api nếu được phép
    AS->>AS: Kiểm grant, client, delegation và resource
    AS-->>T: Token mới aud=billing-api, scope được cấp
    T->>B: Gửi token dành cho billing-api
    B->>B: Kiểm issuer, audience, scope và quyền
    B-->>T: Kết quả khi đủ quyền
```

Token Exchange **does not automatically escalate permissions**. The AS can reject or downscope; the Billing API continues verifying the new token. Never let downstream services alter audience by editing opaque strings or JWT claims.

### 11.2. API Gateways are no exception

If a Gateway checks tokens before routing to microservices, it must enforce the **target route's audience**. Having verified a token for `/tasks/**` does not permit routing it to `/billing/**`.

The Gateway can pass a **verified security context** to services behind it if the inter-service channel is protected and Clients cannot spoof headers. Without a proven trust boundary, each RS should verify tokens under its own policy.

## 12. Verifying audience with multiple issuers and tenants

An RS serving multiple organizations may accept tokens from multiple ASs or realms. For example:

```text
Issuer cho tenant A: https://auth-a.example.com
Issuer cho tenant B: https://auth-b.example.com

Resource audience chung: https://tasks-api.example.com
```

Even if two issuers emit tokens with the same `aud=tasks-api` and `scope=tasks:read`, they are not interchangeable. The RS must evaluate the **issuer–audience trust-domain pair**, plus tenant binding.

### 12.1. Choosing the right trust policy

- The list of approved issuers must come from RS configuration, never trusting an unverified `iss` to dynamically trust a new issuer.
- If the introspection endpoint is chosen by tenant, tenant must be resolved via a trusted routing/authentication mechanism. Never rely solely on Client-declared `X-Tenant-ID`.
- If the RS uses JWTs, issuer A's keys must never act as issuer B's keys.
- If caches are shared, **partition by AS/issuer and introspection visibility context**, not solely by scope/audience.

A token with the right issuer, audience, and scope must still pass **tenant membership/ownership checks**. Audience may represent a shared logical API yet does not prove a user may access every tenant's data.

### 12.2. Dangerous “issuer mix-up” bug

Suppose an RS has two trust configurations yet takes an unverified JWT, reads `iss`, and downloads JWKS from an arbitrary URL. An attacker can supply a self-signed token with a spoofed issuer.

**Right approach:** allow only issuers from a pre-configured trusted list; verify the token using keys of the right approved issuer; then match audience and tenant. With opaque tokens, never guess the issuer from token characters.

## 13. How can token introspection caching affect audience?

Caching reduces latency yet must not breach audience boundaries. An RS can cache `active=true`, `aud`, and `scope` metadata after introspecting; **every request** must still match audience against the current API.

### 13.1. Mistake: caching a generic verdict

```text
cache[rawToken] = { allowed: true }
```

If that cache is shared between Tasks API and Billing API, Billing API may see `allowed=true` and skip audience. This is an **authorization decision conflation** bug.

### 13.2. Cache trusted metadata, evaluate policy per request

```text
cache_key:
    secure_digest(token)
    + trusted_AS_partition
    + introspection_client_visibility_context

cache_value:
    active
    verified_issuer_if_provided
    verified_audience_set
    verified_scope_set
    expiration_if_provided
    fetched_at
    valid_until

on_every_api_request:
    require cache entry fresh
    require expected audience for current API
    require required scope for operation
    require permission on requested object/tenant
```

If RS A's introspection client receives different metadata from the AS than RS B's, the cache must **partition by query permission** so information is neither leaked nor reused in the wrong context. Never place raw bearer tokens in metric labels, logs, or publicly visible keys.

### 13.3. TTL bounded by token lifetime

When `exp` is present and trusted, positive cache TTL can be bounded:

```text
positive_cache_ttl = max(
    0,
    min(policy_max_cache_ttl, exp - now - safety_margin)
)
```

`now` and `exp` must share the same units (typically Unix epoch **seconds**). If the response lacks `exp` while the contract permits `active`, the RS must set a **conservative, finite** TTL.

### 13.4. Does audience metadata change upon revocation?

The AS can revoke tokens, alter metadata per policy, or revoke grants. When an RS still holds a cached `active=true` entry with old audience, it can keep treating the token as valid until cache expiry or invalidation.

**Audience matching does not detect revocation on its own.** It must be combined with fresh `active` info, TTL, reliable invalidation events, and cache race-prevention strategies.

## 14. Revocation, freshness, and time limits

When a user logs out or a Client is disabled, the AS can revoke access tokens. If the RS re-introspects after revocation, the AS can return `active=false`. Yet an RS holding an earlier positive cache entry may accept the token for an additional window.

For example:

```text
10:00:00  RS introspect -> active=true, aud=tasks-api
10:00:00  Cache metadata trong tối đa 20 giây
10:00:05  AS revoke token
10:00:08  RS nhận request mới, cache còn hiệu lực theo policy
10:00:20  Cache hết hạn, introspection mới -> active=false
```

This is the **revocation detection lag**. If the product commits to blocking tokens within at most 5 seconds after AS confirms revocation, a 20-second cache TTL without guaranteed invalidation **fails to meet it**.

**An already in-flight request** after successful verification is also not automatically aborted when the AS revokes. For sensitive operations or long transactions, the RS may need to re-verify permissions close to commit time.

### 14.1. How is offline JWT different?

A signed JWT access token has fixed `aud` and `exp` inside its issued claims. If the RS only verifies signatures offline, AS revocation **does not automatically change** that token's signature or expiration. Reflecting revocation faster than the JWT's expiry requires an additional state source or short access token lifetimes aligned with security goals.

### 14.2. When metadata lacks audience in legacy systems

Never skip audience validation indefinitely to support legacy tokens. A bounded **migration path** is needed: issue new tokens with explicit audiences; update introspection/JWT contracts; roll out strict RS validation; bound compatibility windows by token and grant lifetimes. Rollout details are in section 17.

## 15. Proper error handling: invalid token, insufficient permission, or unverifiable?

A secure system distinguishes an **unacceptable token** from a **verification failure**:

| Situation | Conclusion | Common HTTP response |
|---|---|---|
| Missing/invalid Bearer token | No access evidence. | `401 Unauthorized`. |
| Introspection `active=false` | Token not accepted by AS. | `401 invalid_token`. |
| `active=true` yet wrong audience | Token invalid at this RS. | `401 invalid_token`. |
| JWT bad signature, unknown issuer, wrong audience | Fails token verification. | `401 invalid_token`. |
| Right audience token lacking scope | Valid token for RS but unauthorized for action. | `403 insufficient_scope`. |
| Right scope yet lacking object/tenant permission | Business permissions not met. | `403` or `404` per disclosure policy. |
| Introspection timeout/`5xx`/TLS error, cache miss | **Unverifiable**. | Fail closed, service error like `503` when appropriate. |
| RS uses wrong credentials calling introspection | RS–AS config/auth error. | Reject request; alert ops. |
| HTTP 200 yet schema-invalid JSON, missing `active` | No valid verification response. | Fail closed, appropriate integration error. |
| `active=true` yet missing required `aud` | Fails validation contract. | Reject; raise integration error rather than defaulting to all audiences. |

Never turn a timeout into `active=true` merely to boost availability. Nor infer `active=false` when the AS actually failed to respond; doing so hides infrastructure incidents and skews `401` metrics.

### 15.1. Bearer response on wrong audience

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
```

### 15.2. Response on insufficient scope

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="tasks:write"
Cache-Control: no-store
```

The `scope` parameter should be disclosed only if API policy allows; never reveal sensitive account/issuer/tenant metadata of the token.

### 15.3. When AS is temporarily unavailable

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Cache-Control: no-store

{
  "error": "authorization_verification_unavailable"
}
```

This is a **custom API error body**, not a mandatory OAuth template. It lets Clients distinguish service outages from genuinely rejected tokens.

## 16. Configuring and testing audience validation

Below is an **illustrative internal policy**, not a standard RFC schema:

```yaml
resourceServer:
  trustedAuthorizationServers:
    - issuer: https://auth.example.com
      introspectionEndpoint: https://auth.example.com/oauth2/introspect

  resourceId: tasks-service
  expectedAudiences:
    - https://tasks-api.example.com
  audienceMode: EXACT
  allowMultiAudience: false
  requireAudience: true

  routes:
    GET:/v1/tasks:
      requiredScopes: [tasks:read]
    POST:/v1/tasks:
      requiredScopes: [tasks:create]

  introspectionCache:
    maxPositiveTtlSeconds: 10
    failClosedOnCacheMissAndAsError: true
```

In deployment, store introspection credentials in a secret manager; never commit them to repos. Every protected route must have a policy; unmapped new routes should be **deny-by-default**, never open to public access.

### 16.1. Audience test matrix

| Test | Input/condition | Expected outcome |
|---|---|---|
| Right audience | Opaque token `active=true`, `aud=tasks-api`. | Passes audience check, proceeds to scope/permission checks. |
| Billing token | `active=true`, `aud=billing-api` sent to Tasks. | `401`, no business processing. |
| Missing audience | `active=true`, no `aud` when contract requires it. | Reject, alert contract mismatch. |
| Null audience | `aud=null`. | Reject. |
| Object audience | `aud={"service":"tasks"}`. | Reject schema mismatch. |
| Valid array audience | One element matches Tasks API; policy permits multi-audience. | Passes audience if other conditions also pass. |
| Forbidden multi-audience | Array audience containing Tasks API, policy requires single-audience. | Reject. |
| Mixed-type array audience | `aud=[42,"tasks-api"]`. | Reject, no type coercion. |
| Prefix attack | `aud=https://tasks-api.example.com.evil.test`. | Reject. |
| Trailing slash | Token `aud=.../`, config lacks slash. | Reject, unless alias is approved. |
| Wrong issuer | Token from another issuer despite `aud=tasks-api`. | Reject. |
| Wrong token type | ID token `aud=tasks-web` sent to RS. | Reject profile/type and audience. |
| Wrong scope | Right audience yet missing `tasks:write` when editing task. | `403 insufficient_scope`. |
| Missing data permission | Right audience/scope, user not in project. | Reject per object/tenant policy. |
| Expired | `exp` past or `active=false`. | `401`. |
| Unauthenticated introspection | Wrong RS credential, AS returns HTTP 401. | Fail closed, config alert; do not infer token revoked. |
| AS timeout | No valid cache. | Fail closed, appropriate service error. |
| Wrong-resource cache | Cached Tasks token metadata used at Billing. | Billing checks its own audience and rejects. |
| Wrong-tenant cache | Issuer/tenant A token used at B. | Rejected due to trust/tenant binding. |
| AS revokes mid-TTL | Cache still holds `active=true` until deadline. | Rejection lag does not exceed committed SLO. |
| Forged JWT signature | Payload has `aud=tasks-api` yet bad signature. | Reject before trusting claims. |
| Validly signed JWT, wrong audience | `aud=billing-api`, trusted issuer. | Reject at Tasks API. |
| Gateway route mismatch | Tasks token calls `/billing/**`. | Gateway/backend must block. |
| Token exchange | Tasks receives new AS-approved token for Billing. | Billing accepts only the new token with right `aud`/scope. |

**Note:** Tests must measure the **actual API decision**, not just check introspection JSON. A token with `active=true` can and must still be rejected if its audience is wrong. For data-level permissions, test that tasks/invoices do not leak across tenants.

## 17. Rollout roadmap for audience validation in legacy systems

A legacy system may check only `active` and scope, without storing/checking audience yet. Turning on strict rejection immediately could break Clients because old tokens lack `aud`. A controlled rollout is needed **without letting compatibility gaps become a permanent default**.

### Phase 1 — Map resources

Inventory RSs, Clients, grant types, trusted issuers, approved audiences, scopes, lifetimes, and introspection sources. Every API must have an owner defining its **expected audience**.

### Phase 2 — Update AS policy

The AS must determine audience for new tokens based on approved Client/grant/resources. If RFC 8707 is supported, Clients request resources per contract. If not, use another clearly documented resource registration mechanism.

### Phase 3 — Clarify metadata

Introspection responses/JWT profiles must provide audience per the RS contract. Test with new tokens, legacy tokens, all grants, and Client Credentials. Never assume every AS automatically returns `aud` just because it supports RFC 7662.

### Phase 4 — Run parallel checks and measure risk

**Shadow evaluation** can be deployed solely to log rates of missing/wrong audience metadata within a **time-bounded** transition window, without exposing raw tokens. Shadow mode **does not block attacks**, so prioritize enforcing on sensitive APIs or use strict reviewed temporary bindings.

### Phase 5 — Enforce per Client/route

Enable exact audience matching API by API, monitoring wrong-audience `401`s and Clients still holding old tokens. Account for token/refresh-token/grant lifetimes, caches, and multi-region rollouts.

### Phase 6 — End compatibility

Do not keep `allowMissingAudience=true` indefinitely. Once old tokens/grants have cycled out, remove compatibility paths; test post-rollout, and alert if the AS ever again returns metadata missing audience.

### Safe rollback

If a rollout hits issues, roll back **token issuance or routing configuration** to a verified state, rather than disabling audience validation across all RSs. If a workaround must be applied, scope it to specific Clients/issuers/resources/time with security approval.

## 18. Case study: Tasks API, Billing API, and token substitution

### 18.1. Illustrative context

- AS: `https://auth.example.com`.
- Tasks RS: `https://tasks-api.example.com`.
- Billing RS: `https://billing-api.example.com`.
- Web Client: `portal-web`.
- Tasks API requires `tasks:read` for `GET /v1/tasks`.
- Billing API requires `billing:read` for `GET /v1/invoices`.
- AS issues **opaque access tokens** with restricted audience; RS calls introspection.

### 18.2. Token intended for Tasks API

AS issues:

```json
{
  "active": true,
  "client_id": "portal-web",
  "sub": "user-42",
  "scope": "tasks:read",
  "aud": "https://tasks-api.example.com",
  "iss": "https://auth.example.com",
  "exp": 1893456000
}
```

**Request A — calling Tasks API:** RS introspects, verifies matching audience, matching read scope, and `user-42` membership. If all conditions pass, returns `200 OK`.

**Request B — calling Billing API with the same token:** AS may still return `active=true` because the token is unexpired, yet Billing API must reject because `aud` does not contain `https://billing-api.example.com`. Same issuer or similar scope names do not grant Billing access.

### 18.3. Token intended for Billing API

The Client must request a **different token** via the AS within its granted scope:

```json
{
  "active": true,
  "client_id": "portal-web",
  "sub": "user-42",
  "scope": "billing:read",
  "aud": "https://billing-api.example.com",
  "iss": "https://auth.example.com",
  "exp": 1893456000
}
```

The Billing API can verify matching audience, scope, and the user's invoice permissions. The Tasks API does not accept this new token merely because the same AS issued it.

### 18.4. Gateway and downstream scenario

The Gateway receives `GET /tasks` with the Tasks token and forwards to the Tasks service. If the Tasks service needs to call Billing for auxiliary data, it must obtain a token suited to the Billing audience (e.g., service credentials or token exchange). Do not forward the Tasks token to Billing assuming that because `portal-web` logged in, it has “enough permission”.

### 18.5. AS failure scenario

If the Billing API cannot introspect a token due to an AS timeout and lacks a valid cache, it must **fail closed**, never letting invoices be read simply because the Bearer token looks well-formed. This conclusion **differs** from when the AS returns `active=false` or wrong `aud`.

## 19. Common implementation mistakes

| Mistake | Risk | Fix |
|---|---|---|
| Checking only `active=true`. | Accepts tokens for other APIs. | Match audience and issuer per config, then scope/permission. |
| Checking only issuer. | Accepts any token issued by the same AS. | Separate expected audience per RS. |
| Checking only scope. | Same-named scopes across APIs cause token substitution. | Audience and scope are two independent constraints. |
| Using Client-supplied `Host`/`X-Audience` as expected audience. | Callers influence validation policy. | Obtain audience identifiers from trusted config/routing. |
| Matching prefix or substring. | Accepts malicious lookalike audience URLs. | Exact match / explicit alias allowlist. |
| Coercing `aud=null` or objects to string. | Schema errors turn into unintended allows. | Strict parsing, fail closed. |
| Skipping `aud` when missing from introspection. | Any API may accept tokens with unclear target. | Establish audience-returning contract; reject when required field is absent. |
| Caching `token → allowed=true` shared across RSs. | Reuses authorization decisions on wrong API. | Partitioned metadata cache and per-request audience checks. |
| Forwarding tokens downstream intact. | Uses tokens outside the AS-granted resource. | Dedicated downstream token / approved Token Exchange. |
| Trusting unverified JWT payloads. | Attackers forge `aud`/`scope`. | Verify signature, issuer, profile, and time before trusting claims. |
| Using ID tokens to call APIs. | Confuses Client ID audience with API audience. | Accept only access tokens matching the right profile. |
| Treating AS timeouts as valid tokens. | Skips verification during infrastructure outages. | Fail closed, unexpired cache per policy, `503` when suitable. |
| Multi-audience by default across all APIs. | One leaked token works across multiple trust domains. | Least-privilege audience, explicit multi-audience rules. |
| Skipping object permissions. | Right aud/scope token still reads other tenants' data. | Check membership/ownership/tenant per request. |

## 20. Self-check questions

**1.** AS introspection returns `active=true`, `aud=billing-api`, and `scope=tasks:read`. May Tasks API accept it?  
**Answer:** No. Wrong audience makes the token invalid **for Tasks API**, even though the scope name fits and the token is active.

**2.** Introspection returns `active=true` without `aud`; RS requires audience. Can expected audience be taken from the request `Host` to admit it?  
**Answer:** No. Expected audience comes from RS configuration; missing required audience in metadata must fail closed and be resolved in the AS–RS contract.

**3.** A JWT payload has `aud=tasks-api` yet its signature has not been verified. Can this claim be used?  
**Answer:** No. Unverified JWT payloads are untrusted data. Signature, issuer, profile, and expiry must be checked before trusting `aud`.

**4.** A token has `aud=[tasks-api,reports-api]`. Must Tasks API accept it?  
**Answer:** Only if the AS issued a valid token and Tasks API policy **permits multi-audience**; even then, scope and data permissions must still be checked.

**5.** Tasks API needs to call Billing API. Should it forward the `aud=tasks-api` token as-is to Billing?  
**Answer:** No. Billing needs a token issued by the AS for Billing under the service's permissions or an appropriate delegation/token exchange mechanism.

**6.** A token has matching audience and scope, yet the user does not belong to the resource's tenant. Is the request allowed?  
**Answer:** Not yet. Audience and scope do not replace object/tenant permissions; the RS must reject when data policy fails.

**7.** The AS revoked a token, while the RS still caches `active=true` for 20 seconds. Does audience checking automatically detect revocation?  
**Answer:** No. Audience remains valid in the stale cache; detecting revocation depends on introspection freshness, TTL/invalidation, and AS state.

**8.** An RS's introspection call times out and misses cache. Can it conclude the token has the wrong audience and return `401`?  
**Answer:** There is no verification evidence to conclude anything about audience. Fail closed and handle the service error rather than inferring a bad token from an outage.

## 21. Standards references

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): roles of AS/Client/RS and access token usage.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): presenting bearer access tokens and `invalid_token`/`insufficient_scope` errors.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, `aud`, `scope`, and introspection metadata.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): the `resource` parameter when Clients request API-specific tokens.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): verifying `aud` in JWT access tokens per profile.
- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519): semantics of the `aud` claim and standard claims.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): protecting key sources, algorithms, and avoiding JWT profile confusion.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): exchanging tokens for appropriate downstream audience/scope when supported by the AS.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking tokens and bounding validity before `exp`.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): reducing risks of tokens used outside their intended purpose and authorization scope.

**Conclusion:** Verifying audience is the guard defending **boundaries between APIs**. With opaque access tokens, the RS must obtain audience from **trusted introspection** or an equivalent verification contract; with JWTs, the RS trusts `aud` **only after verifying signature, issuer, and profile**. Even when a token is active, **if the audience is wrong, the API must reject it**. A complete access decision also requires **scope, lifetime, revocation status, permissions on the resource, bounded caching, and failing closed when verification fails**.
