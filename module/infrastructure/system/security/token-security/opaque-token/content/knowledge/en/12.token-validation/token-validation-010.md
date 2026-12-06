# Validation Decision Summary

## 1. What does "Validation Decision Summary" mean?

When a **Resource Server (RS)** receives a request with an OAuth 2.0 access token, the ultimate goal is not simply to answer "does the token string look valid?", but to decide **whether there is enough trusted evidence to process the requested action**.

With **opaque access tokens**, the RS cannot read privileges by decoding the string. The RS typically queries the **Authorization Server (AS)** via **token introspection** (RFC 7662). The AS may confirm the token is active via `active=true` and provide metadata, yet that is **insufficient** for the RS to allow the request: the token must also match the trusted issuer/target resource (**audience**), timing, sufficient **scope**, and satisfy **business permissions**.

For instance, an active token with `scope=tasks:read` issued for `billing-api` cannot be used to call `tasks-api`. Conversely, a token intended for `tasks-api` may be successfully verified yet the user is still disallowed from viewing tasks belonging to someone else's project.

In the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, this lesson connects token issuance, introspection, verification, and token lifecycle into an **enforceable decision at the API**. The most important part is not conflating:

1. **Token verified**: the RS has evidence the token is an accepted access token from a trusted source for this API.
2. **Request authorized**: the token is verified, scopes are sufficient, and the subject is permitted to perform the specific action.
3. **Unable to verify**: the RS lacks evidence because the AS, network, cache, or response data failed. This state **does not** mean the token is automatically valid or definitely revoked.

> **Safety principle:** Do not grant access without still-trustworthy verification evidence and a valid authorization decision. Unverifiable failures must be handled **fail closed**, while classified separately so operations and Clients do not misunderstand.

## 2. Three decision layers that must be separated

A sound design separates three layers: **token verification**, **API authorization**, and **HTTP response mapping**.

| Layer | Question | Example outcome |
|---|---|---|
| **Layer 1: Token verification** | Can the token be verified from a trusted AS/issuer and intended for this RS? | `VERIFIED`, `REJECTED`, `INDETERMINATE`. |
| **Layer 2: Request authorization** | Given the verified token context, does the request have the right scope and resource permissions? | `PERMIT`, `DENY`, `INDETERMINATE`. |
| **Layer 3: API response** | Which data or HTTP error does the RS return to the Client? | `2xx`, `401`, `403`, `404`, or suitable `5xx` service error. |

A **token verification outcome** should not pre-bake an answer like "allowed to read all tasks"; it only supplies trusted context to the authorization layer.

### 2.1. Three technical token outcome states

| State | Meaning | May the RS allow the request immediately? |
|---|---|---|
| **`VERIFIED`** | All contract conditions on source, status, audience, token type, and expiration are verified. | **Not yet**; scope and business permissions must still be checked. |
| **`REJECTED`** | Trusted evidence shows the token fails policy: `active=false`, wrong audience, expired, invalid JWT signature… | **No**. Usually returns `401` at the authentication layer. |
| **`INDETERMINATE`** | No trusted result obtained due to timeout/5xx/TLS error, schema-invalid response data, or unavailable verification dependency. | **No** when no unexpired cache exists. Return suitable service error while alerting operations. |

Do not use a single Boolean `isValid` if the application needs to distinguish genuinely invalid tokens from verification system errors. Neither outcome receives **PERMIT**, yet handling, retries, metrics, and messages differ.

### 2.2. Outcome after authorization

For a `VERIFIED` token:

- **`PERMIT`:** audience matches, scope is sufficient, and resource/tenant/ownership policy also allows it.
- **`DENY_INSUFFICIENT_SCOPE`:** valid token for the RS yet missing the action's scope, usually mapped to `403 insufficient_scope`.
- **`DENY_RESOURCE_POLICY`:** token has sufficient scope yet subject/service is not allowed to act on the specific record; return `403` or `404` per policy avoiding resource-existence leakage.
- **`INDETERMINATE_POLICY`:** unable to verify a required permission condition (e.g., dynamic permission service is down); fail closed with an appropriate service error, **never** default to allow.

The final decision for a request can be **allow** only when *all mandatory conditions* pass.

## 3. Sources of evidence for validation decisions

### 3.1. Opaque access tokens: introspection

With opaque tokens, the RS typically sends the token to a trusted introspection endpoint and authenticates to the AS with appropriate credentials/mechanisms.

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-rieng-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_7c2_example&token_type_hint=access_token
```

If the AS returns a successful response like:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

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

The RS has **trusted input to continue evaluation**, not a default `PERMIT`. Metadata beyond `active` is optional under RFC 7662. The AS–RS contract must define which fields are **required** for the API, how data types are interpreted, and behavior when fields are absent.

For example, if the API requires `aud` yet the response lacks `aud`, the RS **must not synthesize an audience** from the Client-sent `Host` header to fill the gap.

### 3.2. An `active=false` response is token rejection

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": false
}
```

This is a **protocol-successful** introspection response carrying the **conclusion that the token is inactive**. The RS rejects the request. Do not guess the reason: the token may be expired, revoked, non-existent, or the AS may not be allowed to disclose details to the RS.

`active` must be a **Boolean**. `"active":"true"` or `"active":1` violates schema and must not be coerced to allow access.

### 3.3. Endpoint failures are not `active=false`

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json

{
  "error": "temporarily_unavailable"
}
```

Or the RS may encounter timeouts, TLS errors, HTML responses, or rejected RS authentication credentials at the AS. This is a state of **not obtaining a trusted introspection result**, not a valid `active=false` response. The RS must treat it as `INDETERMINATE`: fail closed; it may use a **policy-valid unexpired** cache result if one exists, otherwise return an appropriate service error.

### 3.4. JWT access tokens: different verification evidence

For JWT access tokens configured for local verification, the RS must verify:

- The JWT matches an accepted **access token profile** (e.g., RFC 9068), not a misused ID token.
- The signature uses an algorithm in the **allowlist**, with public keys fetched from a **configured trusted** issuer/JWKS, never from arbitrary URLs specified inside the token.
- `iss`, `aud`, `exp`, `nbf` if present, token type, and mandatory claims satisfy the contract.
- If the token is **sender-constrained** (e.g., mTLS or DPoP), proof of key/certificate possession must be verified per protocol, not just by reading a claim.

**Decoding a JWT to inspect `scope` or `aud` is not verification.** A JWT with a valid signature yet wrong audience is still **REJECTED**. Compared with opaque tokens: JWTs can be verified locally, yet revocation before `exp` requires an additional status-checking mechanism if policy demands immediate reflection.

## 4. Final decision model at the Resource Server

```mermaid
flowchart TD
    A[Nhận request có Bearer token] --> B{Token được hỗ trợ và có đúng một giá trị?}
    B -->|Không| U[REJECTED: 401]
    B -->|Có| C[Chọn bộ xác minh theo cấu hình tin cậy]
    C --> D{Có bằng chứng xác minh còn hiệu lực?}
    D -->|Lỗi hệ thống, không có cache hợp lệ| Z[INDETERMINATE: fail closed]
    D -->|Bằng chứng cho thấy token sai| U
    D -->|Có| E{Nguồn, audience, loại và thời hạn hợp lệ?}
    E -->|Không| U
    E -->|Có| F[Token VERIFIED]
    F --> G{Scope đủ cho action?}
    G -->|Không| X[DENY_SCOPE: 403]
    G -->|Có| H{Quyền tài nguyên / tenant đủ?}
    H -->|Không| Y[DENY_RESOURCE: 403 hoặc 404]
    H -->|Không thể kiểm do lỗi hệ thống| Z
    H -->|Có| I[PERMIT: xử lý request]
```

The diagram illustrates the decision workflow, without requiring every library to execute each step in the exact visual order. **The decision conditions themselves are what are mandatory:** missing any verification or authorization condition required by policy prevents the request from proceeding.

### 4.1. RS policy input data

The RS should hold **server-managed** data, never taken from arbitrary caller headers:

```yaml
# Cấu hình minh họa, không phải schema chuẩn của RFC.
resourceServer:
  trustedAuthorizationServer: https://auth.example.com
  introspectionEndpoint: https://auth.example.com/oauth2/introspect
  acceptedTokenProfiles:
    - opaque_bearer
  expectedAudiences:
    - https://tasks-api.example.com
  routes:
    GET:/v1/tasks:
      requiredScopes: [tasks:read]
    POST:/v1/tasks:
      requiredScopes: [tasks:write]
  requireAudience: true
  failClosed: true
  maxPositiveIntrospectionCacheTtlSeconds: 15
```

The example omits introspection credentials. Credentials must live in a secret vault/secret manager, using TLS and an AS-supported auth method. Setting `failClosed=true` in a config file **only expresses design intent**, and cannot replace actual error-handling tests.

### 4.2. Required conditions for a decision

| Condition | Opaque token (via introspection) | JWT access token |
|---|---|---|
| **Trusted AS/issuer** | Call only configured endpoint, authenticate RS, and check issuer per contract. | Trust only configured issuers; verify signature with issuer's trusted keys. |
| **Token status** | Boolean `active=true` from successful response, or valid cache. | Valid signature and claims; extra revocation status when required by policy. |
| **Token profile/type** | Accept only RS-permitted access tokens/bearer schemes. | Check `typ`/access-token profile; never accept ID tokens as access tokens. |
| **Audience** | Compare AS-published `aud` against expected audience. | Compare `aud` claim **after** signature is verified. |
| **Expiration** | Respect `exp` when provided/required; never cache past expiration. | Check `exp`, `nbf`, and bounded clock skew per profile. |
| **Scope** | Parse `scope` from trusted AS metadata into exact permission set. | Parse AS-signed scope per profile, never infer permissions. |
| **Resource permissions** | RS verifies current ownership/project/tenant/permissions. | Same resource policy; JWT does not replace this check. |

RFC 7662 requires `active`; other metadata are optional per standard. Nevertheless, **if the RS needs a field to make a safe decision, that field must be mandated in the integration contract**. Never apply a default of "missing scope/audience allows everything".

## 5. Distinguishing `VERIFIED` from `PERMIT` by example

Suppose the RS is `https://tasks-api.example.com`; the API has two routes:

- `GET /v1/tasks` requires `tasks:read`.
- `POST /v1/tasks` requires `tasks:write`.

AS introspection returns:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": "https://tasks-api.example.com",
  "scope": "tasks:read",
  "sub": "user-42",
  "client_id": "tasks-web",
  "exp": 1893456000
}
```

After the RS checks issuer, audience, status, expiration, and profile:

| Request | Verification outcome | Permission check | Request decision |
|---|---|---|---|
| `GET /v1/tasks` for a project user can view | `VERIFIED` | Read scope and ownership both pass | `PERMIT`, may return `200`. |
| `POST /v1/tasks` | `VERIFIED` | Missing `tasks:write` | `DENY_INSUFFICIENT_SCOPE`, usually `403`. |
| `GET /v1/tasks/secret` of another project | `VERIFIED` | Lacking permission on record | `DENY_RESOURCE_POLICY`, `403`/`404` per policy. |
| `GET /v1/tasks` when token expired | `REJECTED` | Not executed | `401 invalid_token`. |
| `GET /v1/tasks` on AS introspection timeout, cache miss | `INDETERMINATE` | Cannot verify yet | Fail closed, service error like `503`. |

**Specifically:** a token for `billing-api` carrying `tasks:read` **does not reach `VERIFIED` at Tasks API**, even though the scope string matches. Audience must be checked independently of scope.

## 6. Proposing a clear internal decision interface

If every API layer receives only a Boolean `valid`, different components easily misinterpret and handle errors inconsistently. Results can be standardized as a **discriminated outcome**.

Example logical structures:

```text
TokenValidationOutcome =
  VERIFIED {
    trusted_issuer,
    validated_audiences,
    granted_scopes,
    subject_or_service,
    client_id,
    expires_at_if_available,
    validated_at,
    token_profile,
    optional_binding_context
  }
  | REJECTED {
    reason_code
  }
  | INDETERMINATE {
    reason_code,
    dependency
  }

RequestAuthorizationOutcome =
  PERMIT
  | DENY_INSUFFICIENT_SCOPE
  | DENY_RESOURCE_POLICY
  | INDETERMINATE_POLICY
```

These structures are only **internal design patterns**, not a standard RFC 7662 response format.

### 6.1. Data appears only once verified

Only `VERIFIED` may contain the security context used by the API. Never construct a `VerifiedTokenContext` object from a Client-sent JSON body, from an unverified JWT, or from an introspection response with mistyped `active="true"`.

For service-to-service tokens via Client Credentials, `subject_or_service` must reflect the exact grant semantics; **do not arbitrarily assign `sub` as a human user**. One can rely on `client_id` and AS-confirmed metadata to apply service policies.

### 6.2. Reason codes for operations

| Suggested internal code | Group | Example cause |
|---|---|---|
| `TOKEN_MISSING` | `REJECTED` | No Bearer token. |
| `TOKEN_INACTIVE` | `REJECTED` | AS returned `active=false`. |
| `TOKEN_EXPIRED` | `REJECTED` | Past `exp` per trust policy. |
| `TOKEN_WRONG_AUDIENCE` | `REJECTED` | Token meant for another API. |
| `TOKEN_UNTRUSTED_ISSUER` | `REJECTED` | AS/issuer is untrusted. |
| `TOKEN_PROFILE_INVALID` | `REJECTED` | Wrong ID token/type or invalid JWT signature/claims. |
| `INSUFFICIENT_SCOPE` | `DENY` | Valid token yet lacks endpoint permission. |
| `RESOURCE_ACCESS_DENIED` | `DENY` | Not allowed to access that task/tenant. |
| `INTROSPECTION_UNAVAILABLE` | `INDETERMINATE` | Timeout, TLS error, or upstream `5xx`. |
| `INTROSPECTION_SCHEMA_ERROR` | `INDETERMINATE` | Successful HTTP response yet schema-invalid JSON. |
| `POLICY_DEPENDENCY_UNAVAILABLE` | `INDETERMINATE_POLICY` | Required permission system temporarily unavailable. |

The codes above are **suggested names**, not standard OAuth codes. Do not put sensitive internal reason codes into HTTP responses for external callers; use **safe logs and telemetry** for diagnostics. An `active=false` token only supports concluding `TOKEN_INACTIVE`, **never** definitively inferring `TOKEN_REVOKED` or `TOKEN_UNKNOWN`.

## 7. End-to-end pseudocode for validation decisions

The following pseudocode clearly separates verification outcomes from authorization outcomes. Functions must be implemented with configuration-controlled OAuth/JWT libraries, never copied verbatim as production code.

```text
function validateOpaqueToken(bearerToken, asContract, now):
    if bearerToken is absent or malformed:
        return REJECTED(TOKEN_MISSING_OR_MALFORMED)

    cached = findTrustedCacheEntry(bearerToken, asContract.context)
    if cached is fresh and acceptableUnderCachePolicy:
        data = cached.verifiedMetadata
    else:
        upstream = callAuthenticatedIntrospection(
            endpoint = asContract.trustedEndpoint,
            token = bearerToken,
            deadline = asContract.timeout
        )

        if upstream has TLS/network/HTTP/authentication error:
            return INDETERMINATE(INTROSPECTION_UNAVAILABLE)

        if upstream.body is not a bounded valid JSON object
           or upstream.body.active is not Boolean:
            return INDETERMINATE(INTROSPECTION_SCHEMA_ERROR)

        data = upstream.body

    if data.active != true:
        return REJECTED(TOKEN_INACTIVE)

    if not metadataMeetsRequiredContract(data, asContract):
        return REJECTED(TOKEN_CONTRACT_NOT_MET)

    if not isApprovedIssuer(data.iss, asContract):
        return REJECTED(TOKEN_UNTRUSTED_ISSUER)

    if not exactAudienceMatches(data.aud, asContract.expectedAudiences):
        return REJECTED(TOKEN_WRONG_AUDIENCE)

    if not tokenTypeAndTimeAreAcceptable(data, now, asContract):
        return REJECTED(TOKEN_EXPIRED_OR_WRONG_TYPE)

    context = normalizeVerifiedContext(data, asContract)
    return VERIFIED(context)


function authorizeRequest(request, routePolicy):
    result = validateOpaqueToken(
        extractSingleBearerToken(request),
        routePolicy.asContract,
        trustedNow()
    )

    if result is REJECTED:
        return HTTP_401_INVALID_TOKEN

    if result is INDETERMINATE:
        return HTTP_503_SERVICE_UNAVAILABLE  // fail closed

    verified = result.context

    if not exactRequiredScopesSatisfied(
        verified.grantedScopes, routePolicy.requiredScopes
    ):
        return HTTP_403_INSUFFICIENT_SCOPE

    decision = evaluateObjectAndTenantPolicy(verified, request)
    if decision is DENY:
        return HTTP_403_OR_404_AS_POLICY_REQUIRES
    if decision is INDETERMINATE:
        return HTTP_503_SERVICE_UNAVAILABLE

    return EXECUTE_AUTHORIZED_OPERATION
```

**Note two design points:**

1. On a **cache hit**, metadata must still be checked against the expected audience, route scopes, and expiration **of the current request**. Never cache a blanket "request permitted across all APIs" conclusion.
2. When required metadata is missing, the outcome may be recorded as `REJECTED` per policy or `INDETERMINATE` due to an AS contract error, depending on the known cause. **Neither may PERMIT**. Align on a taxonomy so Clients and operators do not misinterpret.

## 8. Validation decisions and HTTP status codes

The **HTTP response** is how the outcome is communicated externally; it should not contain full reasoning or token metadata. Common mappings under RFC 6750 and API contracts:

| Decision | Common HTTP status | Example response | Meaning for Client |
|---|---|---|---|
| Missing/unaccepted token for API | `401 Unauthorized` | Bearer challenge, possibly `invalid_token`. | Needs a valid token for the API; may need to re-acquire token/login. |
| Valid token yet missing scope | `403 Forbidden` | `insufficient_scope`, optionally naming required scope per policy. | Insufficient permissions; ordinary refresh will not add scopes. |
| Valid token yet lacking permission on record | `403` or `404` | Generic body not leaking internal data. | Not permitted to perform action on resource. |
| Required introspection/policy failed | `503 Service Unavailable` or compatible `5xx` error | Notice temporarily unable to process. | May retry under control; token is not concluded invalid. |
| Verified token, all permissions satisfied | `2xx` or API success code | Business data/effect. | Request processed legitimately. |

### 8.1. Missing token

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="tasks-api"
Cache-Control: no-store
```

### 8.2. Rejected token

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
```

There is no need to publicly distinguish "token revoked", "account locked", or "token only for Billing" if that information poses a disclosure risk.

### 8.3. Valid token yet missing scope

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="tasks:write"
Cache-Control: no-store
```

Exposing the required scope name must align with API policy. Never let the Client believe adding the string `tasks:write` to the request will grant access; scopes must come from the AS.

### 8.4. Unable to verify due to AS error

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Cache-Control: no-store

{
  "error": "service_temporarily_unavailable",
  "message": "Cannot complete authorization verification."
}
```

The example above is a **custom API error format**, not a mandatory OAuth standard error. It distinguishes system outages from invalid tokens without exposing credentials or introspection response contents.

## 9. Decisions by scope, audience, and business permissions

### 9.1. Scope must be checked by exact element

The RS must not use substring matching:

```text
// Sai:
"tasks:read-all".contains("tasks:read") == true

// Đúng về nguyên tắc:
splitScopesIntoExactSet("tasks:read-all")
    .contains("tasks:read") == false
```

`scope=tasks:read` checks the read-operation condition; it **does not** create permission to read every task. Whether `tasks:write` includes `tasks:read` must be explicitly defined in the policy contract, not inferred from names.

### 9.2. Audience must be decided by the RS itself

A token with `aud=https://tasks-api.example.com.evil.test` must not be treated as the audience for `https://tasks-api.example.com`. Use only **exact identifiers** or explicitly configured aliases, never prefix/substring comparisons or Client-sent `X-Expected-Audience` headers.

If `aud` is an array, the RS checks per contract: it may accept when the array contains an approved audience, or require **single-audience** tokens to reduce token-sharing risk. Never coerce objects/null into valid audiences.

### 9.3. Data authorization needs a properly contextualized subject

With Authorization Code + PKCE, `sub` is usually tied to a user; with Client Credentials, the token represents Client/service permissions. A `VERIFIED` outcome must retain sufficient `client_id`, `sub`, and grant/profile context so the permission layer never mistakes a service for a human user.

For instance, a `tasks:read` token may read project A's list but not project B's. The **RS** must check membership/tenant/ownership against trusted policy data sources; a scope string does not fully describe record-level permissions.

### 9.4. When the business permission system fails

If the API must check current membership yet the permission service is temporarily down, the outcome **cannot** be `PERMIT`. An unexpired permission cache within approved bounds may be used, or a service error returned per policy. Never equate `DENY_RESOURCE_POLICY` (confirmed lack of permission) with `INDETERMINATE_POLICY` (unable to determine).

## 10. Expiration, revocation, and decision freshness

A validation outcome has an **evaluation timestamp**. A token verified successfully at 10:00 does not mean it remains accepted forever, because:

- The token can expire at `exp`.
- The AS can revoke the token prior to expiration (RFC 7009).
- Scopes/grants/permissions can be changed per policy.
- RS caches can continue holding `active=true` for a period, delaying detection of changes.

Therefore a validation engine must distinguish **fresh evidence** from **stale evidence**.

### 10.1. Positive cache TTL

When `exp` is reliably provided by the AS, an illustrative limit:

```text
remaining_seconds = exp - trusted_now_seconds

positive_cache_ttl = max(
  0,
  min(policy_max_cache_seconds, remaining_seconds - safety_margin_seconds)
)
```

Never cache `VERIFIED` past token expiration, and never treat Client-sent `expires_in` as proof. When the AS omits `exp` yet the contract allows it, maximum cache TTL must be conservative and explicitly bounded; **never cache indefinitely**.

### 10.2. Cache metadata, not "allow all routes"

Partition caches by AS/issuer, tenant, and introspection client permission context; avoid sharing caches across sources with different trust levels.

```text
cache_key:
  secure_digest_of_token
  + trusted_as_partition
  + introspection_visibility_context

cache_value:
  active
  verified_audience
  verified_scope
  expiration
  issuer_if_provided
  fetched_at
  valid_until
  policy_version_if_applicable

every_request:
  assert cache is fresh
  assert expected audience matches this route/API
  assert scope satisfies this action
  assert resource/tenant policy allows
```

A token with `aud=tasks-api` cached `active=true` at Tasks API **must not** be implicitly usable at Billing API. The Billing RS must still check its own audience.

### 10.3. Revocation latency

Example:

```text
10:00:00 RS introspect token -> active=true; cache 15 giây
10:00:05 AS ghi nhận revocation
10:00:07 Request đến RS; cache active=true còn sống
10:00:15 Cache hết hạn; introspection mới -> active=false
```

From 10:00:05 to around 10:00:15 there is a revocation-detection delay window if no invalidation exists. If the business commits to reflecting revocation within 5 seconds, a 15-second cache without a guaranteed invalidation mechanism **fails**.

### 10.4. Do not allow stale-on-error outside policy

Some HTTP caches support serving stale content when upstream fails. For introspection, **stale `active=true` is a security risk**. Once the cache expires, an AS timeout must not automatically extend the entry. Use a degraded mode only if an **explicitly analyzed and approved policy** exists; the default is fail closed.

### 10.5. In-flight requests when a token is revoked

A request may already have received `PERMIT` before the AS records a revocation. Revocation does not automatically halt transactions already underway. For long-running sensitive operations, the RS may need to re-verify permissions near commit time or use dedicated business locks/authorizations. Validation decisions must be **point-in-time** and never presented as guarantees for all future events.

## 11. Decisions on unexpected errors

| Situation | Token verification state | Why must it not pass? |
|---|---|---|
| AS returns HTTP 200, JSON `{"active":false}` | `REJECTED` | AS already evaluated the token as inactive. |
| AS returns HTTP 200, `{"active":"true"}` | `INDETERMINATE` or contract error rejected per policy | `active` is wrong Boolean type; response untrusted for authorization. |
| AS returns HTTP 500 | `INDETERMINATE` | Service error, no trusted token evaluation. |
| RS introspection call times out | `INDETERMINATE` | Token may or may not be active; RS does not know yet. |
| RS authentication to AS fails | `INDETERMINATE` | No valid introspection result; fix credential config. |
| Response `active=true`, missing mandatory `aud` | `REJECTED` per policy or integration error | Does not prove token is meant for current RS. |
| Response `active=true`, `aud` is another API | `REJECTED` | Token not meant for RS. |
| Response `active=true`, `exp` clearly past | `REJECTED` | Never stretch expiration just because AS returned contradictory active. |
| JWT invalid signature or disallowed `alg` | `REJECTED` | Claims are untrusted. |
| Valid JWT yet `aud` is another API | `REJECTED` | Insufficient evidence to use token at this RS. |
| Valid token, membership service unavailable | `VERIFIED`, authorization `INDETERMINATE_POLICY` | Lacks object permission evidence. |
| Valid token, missing scope | `VERIFIED`, authorization `DENY_INSUFFICIENT_SCOPE` | Insufficient permissions for action. |

**Internal classification may vary** by system, yet safety decisions must be consistent: if token/metadata fails requirements or evidence is missing, **do not PERMIT**. Never mask 5xx errors by turning every failure into `401 invalid_token`, which causes Clients to re-login pointlessly and hides infrastructure outages in telemetry.

## 12. Risks of relying solely on a Boolean conclusion

### 12.1. `isValid=true` without checking audience

A token issued by the same AS may be meant for another API. Trusting `active=true` alone causes the API to accept tokens not intended for it, even with `scope=read`.

**Fix:** enforce expected audience binding per RS/route, checking exact match after metadata origin is verified.

### 12.2. `isValid=true` while forgetting to check scope

A read token `tasks:read` cannot be used to delete tasks requiring `tasks:delete`.

**Fix:** separate `VERIFIED` from `PERMIT`; route policy verifies scopes and object permissions after verification.

### 12.3. `isValid=false` on AS timeout

Conflating upstream errors with invalid tokens causes Clients to receive 401 and repeatedly refresh/re-login, potentially amplifying load on a struggling AS.

**Fix:** return `INDETERMINATE` and an appropriate service error response, with bounded retries/circuit breakers.

### 12.4. Parsing JWT first and trusting claims

JWT header/payload strings are readable via Base64URL, yet must not be treated as proof of issuer, scope, or audience before verifying signature and profile.

**Fix:** dedicated JWT verifier, algorithm allowlist, keys from trusted issuer, verify `iss`/`aud`/`exp`/type.

### 12.5. Falling back from a rejected verifier to another

When supporting both opaque and JWT, never default to "if JWT fails, try introspection and allow if AS returns something", as this can create a bypass around signature or profile checks.

**Fix:** classify tokens per **trusted AS–RS contract** and verify the exact profile; never accept based on dots/JWT-like strings. If JWT introspection must be supported, design it explicitly, not as a permissive fallback.

### 12.6. Caching `PERMIT` across all resources

An allowed `GET /tasks/1` does not mean `GET /tasks/2` is also allowed. Boolean caching keyed by token without route, object, and tenant causes data leaks.

**Fix:** cache verification metadata with bounded TTL; evaluate permissions on each request or use a separate permission cache with protected keys/context/policy version.

### 12.7. Token expired yet cache still "valid"

An `active=true` stored before `exp` cannot be used past expiration. Cache TTL must be capped by the AS deadline, never a longer default TTL.

**Fix:** check expiration at request time and manage bounded clock skew; never extend expiration via caching.

## 13. Example security logging and telemetry structure

### 13.1. Standardized internal log

An internal event may look like:

```json
{
  "request_id": "req-7c2",
  "service": "tasks-api",
  "route_id": "GET:/v1/tasks",
  "verification_outcome": "REJECTED",
  "reason_code": "TOKEN_WRONG_AUDIENCE",
  "authorization_outcome": "NOT_EVALUATED",
  "http_status": 401,
  "introspection_duration_ms": 42,
  "cache_hit": false
}
```

**Do not log** raw Bearer tokens, refresh tokens, Authorization headers, client secrets, or full introspection JSON containing sensitive subjects/claims. If linking usages of the same token is needed for investigation, use an approved keyed identifier or digest, with restricted access and retention.

### 13.2. Metrics to monitor

- Distribution of `VERIFIED`/`REJECTED`/`INDETERMINATE` by API and AS; separate internal causes.
- Distribution of `PERMIT`/`DENY_INSUFFICIENT_SCOPE`/`DENY_RESOURCE_POLICY` and policy dependency errors.
- Rates of `401`, `403`, `503` over time, distinguishing authentication/authorization/infrastructure errors.
- Introspection latency p50/p95/p99, timeouts, 4xx/5xx, TLS failures, and cache hit/miss.
- Age of positive cache entries, actual TTLs, and delayed or lost invalidation events.
- Latency from AS revocation to RS actually rejecting the token in tests.
- Counts of missing required metadata, wrong issuer/audience, or schema-invalid JSON.
- Decision divergence when running the same policy across opaque tokens and JWTs during migration.

**Do not assume `active=false` means a wave of revocations.** The system may be receiving random token scans, expired tokens, or the RS may lack permission to see metadata. Deep analysis relies only on protected audit sources at the AS.

## 14. Validation decision test matrix

When testing, verify both **intermediate decisions** and **final HTTP responses**, not just "valid token returns 200".

| Situation | Verification outcome | Authorization outcome | Expected HTTP |
|---|---|---|---|
| Active opaque token, right issuer/aud/exp, sufficient scope and object permission | `VERIFIED` | `PERMIT` | `2xx` per API. |
| No Bearer token | `REJECTED` | Not evaluated | `401`. |
| AS introspection returns `active=false` | `REJECTED` | Not evaluated | `401`. |
| AS returns `active="true"` (string) | `INDETERMINATE`/schema error | Not evaluated | Fail closed, suitable integration/infra error. |
| Response missing `active` | `INDETERMINATE`/schema error | Not evaluated | Fail closed. |
| Active token yet wrong audience | `REJECTED` | Not evaluated | `401`. |
| Active token yet untrusted issuer | `REJECTED` | Not evaluated | `401`. |
| Token past `exp` | `REJECTED` | Not evaluated | `401`. |
| Valid token yet missing scope | `VERIFIED` | `DENY_INSUFFICIENT_SCOPE` | `403`. |
| Valid token, user lacks permission on task | `VERIFIED` | `DENY_RESOURCE_POLICY` | `403`/`404`. |
| AS introspection timeout, cache miss | `INDETERMINATE` | Not evaluated | `503` or suitable `5xx` error. |
| AS returns 5xx, cache still valid per policy | May be `VERIFIED` from cache, then check metadata on new request | Depends on scope/object | Per policy, must not exceed TTL. |
| Expired cache while AS is failing | `INDETERMINATE` | Not evaluated | Fail closed. |
| AS revokes token, RS cache not yet invalidated | May be `VERIFIED` from cache within allowed window | Depends on scope/object | Must stay within revocation SLO. |
| JWT invalid signature | `REJECTED` | Not evaluated | `401`. |
| JWT valid signature, wrong audience | `REJECTED` | Not evaluated | `401`. |
| ID token used as access token | `REJECTED` | Not evaluated | `401`. |
| Valid service-to-service token | `VERIFIED` | Check service permission | `2xx` or `403` per permissions. |
| Token wrong tenant despite valid scope | `VERIFIED` or `REJECTED` per binding | `DENY_RESOURCE_POLICY` if lacking permission | Must never return another tenant's data. |
| Policy service outage when token is valid | `VERIFIED` | `INDETERMINATE_POLICY` | Fail closed, service error. |
| Wrong introspection client credentials | `INDETERMINATE` | Not evaluated | Service error and config alert. |

### 14.1. Important adversarial tests

- **Token substitution:** use a Billing API token at Tasks API; must be `REJECTED` even when `active=true` and scopes match.
- **Scope substring:** `tasks:read-all` does not match `tasks:read`.
- **Header spoofing:** Client adds `X-Verified-User` or `X-Verified-Audience`; RS must never trust these headers as AS metadata.
- **JWT tampering:** modify `aud`/`scope` in payload without re-signing; JWT must be rejected.
- **Malformed introspection:** HTTP 200 yet HTML, object missing `active`, `active=null`, or mistyped `aud`; never PERMIT.
- **Revocation race:** stale `active=true` response arrives after invalidation event; TTL/version/cache generation must protect per SLO.
- **Cross-tenant cache:** cache from AS/tenant A must not serve as verified metadata for AS/tenant B.
- **Clock boundary:** right at `exp` and before `nbf`; never let cache extend expiration.
- **Sender-constrained token replay:** token alone is insufficient; valid DPoP/mTLS proof is required if profile mandates it.

### 14.2. Testing identical decisions across opaque tokens and JWTs

If a system simultaneously runs opaque and JWT access tokens, identical **issuer, audience, scope, principal, and policy** should yield the same API decision. For example, a user lacking permission for project B must be blocked in both branches.

What **is not necessarily identical** is immediate revocation visibility: fresh introspection can see AS state, whereas offline JWTs may continue being accepted until `exp` without extra state. Tests must verify against **each branch's SLO and security mechanism**, never assuming both stop accepting at the exact same moment.

## 15. Case study: summarizing validation decisions for Tasks API

### 15.1. Context

System setup:

- Authorization Server: `https://auth.example.com`.
- Tasks Resource Server: `https://tasks-api.example.com`.
- Billing Resource Server: `https://billing-api.example.com`.
- Client: `tasks-web`.
- API `GET /v1/tasks/{id}` requires `tasks:read` and permission to read the specific task.
- Opaque access tokens are verified via introspection; RS caches positive metadata for at most **10 seconds** per illustrative policy.

### 15.2. Four requests with different decisions

**Case A — Right token, right permissions.**

AS returns `active=true`, `aud=tasks-api`, `scope=tasks:read`, `sub=user-42`, unexpired. Task `t1` belongs to a project the user can read.

- Token verification: **`VERIFIED`**.
- Authorization: **`PERMIT`**.
- API: returns `t1` data, usually `200 OK`.

**Case B — Right token yet lacking business permission.**

Same token, yet task `t2` belongs to a project the user cannot read.

- Token verification: **`VERIFIED`**.
- Authorization: **`DENY_RESOURCE_POLICY`**.
- API: `403` or `404` per policy against leaking resource existence.

**Case C — Token intended for Billing API.**

AS returns `active=true` and `scope=tasks:read`, yet `aud=https://billing-api.example.com`.

- Token verification at Tasks API: **`REJECTED`** due to wrong audience.
- Authorization: **not evaluated**.
- API: `401 invalid_token`, never invokes task-reading logic.

**Case D — AS timeout after cache expires.**

RS has no usable cached result; AS introspection does not respond.

- Token verification: **`INDETERMINATE`**.
- Authorization: **not evaluated**.
- API: fail closed, e.g., `503 Service Unavailable`. Do not conclude the token was revoked.

### 15.3. When the AS revokes a token

Suppose a token is cached `active=true` by the RS at 10:00:00, the AS revokes at 10:00:04, and there are no invalidation events. With a 10-second TTL, the RS may still use positive metadata until around 10:00:10 per policy, even though the AS considers the token inactive. To commit to blocking within at most 3 seconds, **a 10-second TTL without a reliable extra mechanism is insufficient**.

Do not tell users "the token is instantly invalidated across every API" merely because the revocation endpoint returned success. When RSs stop accepting depends on TTL, invalidation, replication, and in-flight requests.

## 16. How to review a validation decision design

When reviewing a new Resource Server, use these questions:

1. **Where is trusted input?** Which AS does the RS introspect through, or which issuer/keys verify JWTs? Are endpoints authenticated and introspection permissions bounded?
2. **What does "Token valid" mean?** Just `active=true` or also issuer, audience, expiration, token type, and sender constraints?
3. **Are validation and authorization separated?** How are scopes and object/tenant permissions checked on each request?
4. **What if required metadata is missing?** Does missing `aud` or `scope` fail closed?
5. **Are invalid tokens distinguished from introspection unavailable?** Are `401` and `503` separated properly in metrics?
6. **How long does cache live?** Is TTL capped by `exp` and revocation requirements? Is there a risk of sharing caches across audiences/tenants?
7. **Can JWTs be confused with ID tokens?** Are signature, issuer, audience, type, algorithm, and key trust all checked?
8. **For sensitive operations, what if permissions just changed?** Are revocation, invalidation, re-checks, or near-commit permission checks in place?
9. **When the AS/permission service crashes, do requests get through?** Without valid evidence/cache, it must fail closed.
10. **Are decisions observable without leaking tokens?** Do logs hold only reason codes, request IDs, latency, and safe metadata, without storing credentials or raw tokens?

Not every system needs the same library, cache, or internal reason codes. However, **every mandatory safety condition must be expressed and tested into an explicit final decision**.

## 17. Common misconceptions

| Wrong claim | Right conclusion |
|---|---|
| "`active=true` means the request is permitted." | Only token status at AS; still check audience/scope/resource permissions. |
| "Validation result only needs a Boolean." | Separate `VERIFIED`/`REJECTED`/`INDETERMINATE` for proper error handling. |
| "HTTP 200 from introspection means valid." | HTTP 200 can contain `active=false`. |
| "Introspection timeout means token was revoked." | Timeout means **unable to verify**, not proof of revocation. |
| "Wrong audience with right scope is acceptable." | Audience and scope are two independent constraints. |
| "Having `sub` identifies a human user for sure." | For service tokens, subject meaning depends on grant/profile. |
| "Reading JWT claims means it is verified." | Must verify signature, issuer, audience, type, expiration. |
| "Caching `allowed=true` globally across routes is fast and safe." | No; check route/action/object and audience on every request. |
| "Deleting token client-side makes RS reject immediately." | No; AS revocation/status and proper caching are required. |
| "On AS failure, temporarily skip validation to stay up." | Without still-valid verification evidence, **fail closed**. |
| "`401` and `403` are interchangeable." | `401` is typically for unaccepted tokens; `403` for insufficient permissions when token is valid. |
| "One `PERMIT` decision applies to all subsequent requests." | Decisions bind to specific action/resource/context/point in time. |

## 18. Self-check questions

**1.** AS returns HTTP 200 and `{"active":false}`. What is the token verification outcome?  
**Answer:** `REJECTED`, not `INDETERMINATE`. The HTTP request succeeded yet the AS judged the token inactive.

**2.** AS returns HTTP 503 and RS has no valid cache. Can `401 invalid_token` be returned because "the token is definitely bad"?  
**Answer:** There are no grounds to conclude the token is bad. The result is `INDETERMINATE`; fail closed and return an appropriate service error.

**3.** Token has `active=true` and `scope=tasks:read` yet `aud=billing-api`. Does Tasks API `PERMIT`?  
**Answer:** No. Wrong audience causes the token to be `REJECTED` for Tasks API before considering scope.

**4.** Token is `VERIFIED`, has `tasks:read`, yet the subject has no permission to read project B's task. What is the decision?  
**Answer:** `DENY_RESOURCE_POLICY`; successful token verification does not mean access to all objects.

**5.** Introspection returns `{"active":"true"}`, where `active` is a string. Can it be coerced to avoid errors?  
**Answer:** No. `active` must be a Boolean; handle as a schema-invalid response and fail closed.

**6.** RS caches `active=true` past `exp`. Can the cache continue being used because the AS has not returned `active=false` again?  
**Answer:** No. Caches must never extend expiration; check time at request and bound TTL.

**7.** A validly signed JWT has `aud` of another API while `scope` satisfies the current route. Outcome?  
**Answer:** `REJECTED` at the current API due to wrong audience; right scope does not validate a token used in the wrong place.

**8.** RS verifies token successfully, yet the object permission service fails. Can permission be treated as `DENY` and return 403 to every Client?  
**Answer:** It must still fail closed, yet operationally distinguish `INDETERMINATE_POLICY` from actually lacking permissions; typically return a suitable service error instead of masking infrastructure failures as 403.

## 19. Standard references

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active` and metadata responses, endpoint protection requirements.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer header, `invalid_token`, `insufficient_scope`, and API errors.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): AS/Client/RS roles, access tokens, grants, and scopes.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking tokens prior to expiration.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): verifying JWT access tokens and distinguishing them from other JWTs.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): handling JWTs safely.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): restricting audience/resource of access tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth security practices reducing unintended token usage risks.

**Conclusion:** A secure token validation system does not merely output "true/false". It distinguishes **`VERIFIED`, `REJECTED`, and `INDETERMINATE`** at the token layer, and only issues **`PERMIT`** when scope and data policies are satisfied. With opaque access tokens, decisions rely on trusted introspection and bounded caching; with JWTs, decisions rely on signature/claims verification and additional state when needed. **Wrong audience, missing scope, expiration, revocation, or unverifiable failures must never open the door to unauthorized access.**
