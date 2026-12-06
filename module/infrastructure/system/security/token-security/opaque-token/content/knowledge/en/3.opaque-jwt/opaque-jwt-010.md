# Migration Strategies

## 1. What problem does migration solve?

In OAuth 2.0, the **Authorization Server (AS)** issues an **access token** to the **Client**; the **Resource Server (RS)** checks the token and protects the API. Two common access token representations are:

- **Opaque access token:** a string that the RS does not decode into authorization info itself. The RS typically calls **token introspection** at the AS to learn whether the token is valid and receive metadata such as `scope`, `aud`, `sub`, `client_id`, and `exp`.
- **JWT access token:** a token with structured claims; when signed per standard and the RS trusts the issuer/signing keys, the RS can check the signature, expiration, audience, and claims **locally**. A JWT may still need additional state checks if immediate revocation or fast policy updates are required.

A **migration strategy** is the plan to change how access tokens are issued, distributed, and verified from one form to the other, while preserving authorization constraints and API availability. It is not merely renaming a configuration field or “decoding” an opaque token into a JWT on one's own.

Example: a task management system currently issues opaque tokens and every API call has to introspect tokens at `https://auth.example.com`. Growing traffic puts heavy load on introspection. The architecture team considers migrating some APIs to JWT access tokens so RSs verify locally. Conversely, a system using JWTs may want to migrate sensitive APIs to opaque tokens for tighter centralized revocation control.

The goal of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module is to understand these choices in an OAuth 2.0 context and design safely around **scope, audience, expiration, revocation, caching, and fault tolerance**.

> **Foundational principle:** Changing token format does not mean changing granted permissions. A request is accepted only after the RS verifies the token via a trusted mechanism **and** determines the request satisfies API policy.

## 2. Before changing, establish how the system currently operates

One cannot pick an approach merely because “JWT is faster” or “opaque is easier to revoke”. Inventory the contracts among AS, Client, RS, and operational infrastructure.

| Question to answer | Why does the architectural decision depend on it? |
|---|---|
| What token format does the AS currently issue? Can it be configured per client, resource, or grant? | Determines whether **both token formats can run in parallel** or everything must switch at once. |
| Is the RS currently verifying via introspection, a JWT library, or an API Gateway? | Identifies where changes must happen and trust boundaries. |
| Which APIs can accept the access token? | Needs an explicit audience/resource list to prevent **cross-API token misuse**. |
| Where are scope, role, permission, and object-level rights checked? | Avoids losing permission checks when switching from introspection to local verification. |
| How long do tokens live? Are there refresh tokens? | Determines overlap duration and how long old signing keys must be kept. |
| How fast must emergency revocation take effect? | Dictates JWT TTL, introspection cache, and need for denylist/extra introspection. |
| How much latency, AS error, and downtime can the API tolerate? | Determines real benefit of JWT and cache/circuit-breaker config for opaque. |
| Is the Client public or confidential? Does it use PKCE, mTLS, DPoP? | Must not weaken token protection during migration. |
| Are there multiple issuers, tenants, environments, or legacy clients? | Must separate trust configurations to prevent accepting tokens from another system. |
| Is there sensitive data in claims? | Signed JWT payloads are usually **readable via Base64URL**, not encrypted by default. |

**Baseline metrics** to measure before changing: API and introspection p95/p99, introspection requests/second, AS timeout/5xx rate, cache hit ratio, 401/403 rate, revocation detection latency, token size, and authentication success rate per Client/RS.

Metrics should be aggregated by error codes and desensitized identifiers; **do not write access tokens, refresh tokens, client secrets, or full JWTs** into logs.

## 3. Choosing migration direction and verification model

| Criterion | Opaque + introspection | JWT + local verification |
|---|---|---|
| Validity evaluation | RS queries AS, receives `active` and metadata; can cache within bounds. | RS checks signature and claims; without querying AS, centralized revocation does not update immediately. |
| Per-request latency | Has network cost on cache miss. | Usually avoids introspection round-trip. |
| AS dependency during API calls | Higher if introspecting online; reduced with cache. | Can verify during temporary AS outage if RS has valid keys and trusted config. |
| Revocation before expiration | AS returns `active=false` on fresh introspection; RS cache may cause delay. | Requires short TTL or extra state like denylist/introspection for early revocation. |
| Info inside token | Can keep metadata at the AS. | Claims are usually readable by token holder if signed only. |
| Primary complexity | RS authentication with AS, timeouts, caching, retries, circuit breakers, infra failures. | Signature/key management, issuer, audience, algorithms, clock skew, token types, key rotation. |
| Token size | Reference tokens are usually compact, though not every opaque token should be assumed short. | Usually larger due to claims and signature; actual size depends on profile. |

No option is optimal for every system. One can use **JWT for high-read, low-latency APIs** and **opaque for sensitive APIs needing centralized revocation**, provided authorization contracts, permissions, and operational capability remain clearly maintained.

### Three architectural options worth considering

1. **Keep opaque and optimize introspection:** add short-TTL caching, deduplicate requests, bound timeouts, and improve AS capacity. This may suffice if the problem is mainly performance.
2. **Migrate to JWT and verify locally:** reduce runtime dependency on introspection; must manage keys and factor revocation requirements into TTL/denylist design.
3. **Hybrid model:** some audiences/APIs use opaque, some use JWT; or during transition RSs accept both while **each format passes through its proper verifier**.

In all options, if a Client receives a bearer access token, a stolen token can still be reused until expiration/rejection. **Opaque does not mean encrypted, and signed JWT does not mean confidential.**

## 4. Security contract that must not change during migration

Before touching issuance configuration, establish a **token verification contract** that both the opaque checker and JWT checker must satisfy.

| Constraint | For opaque access token | For JWT access token |
|---|---|---|
| **Trust source (issuer/AS)** | Call only the configured introspection endpoint for trusted AS; authenticate RS with AS. | Trust only configured issuers; verify signatures using that issuer's keys. |
| **Status/validity** | Require `active=true` from a trusted response. | Verify signature, time claims, and valid profile; extra revocation state if policy requires. |
| **Audience** | Check `aud` in metadata per AS contract; reject if required field is missing. | Check `aud` contains the exact identifier of the API. |
| **Scope** | Normalize introspection `scope`, check scope required for the action. | Normalize AS-assured scope claim; enforce the same policy. |
| **Expiration** | Honor `exp` if provided by AS and cache TTL. | Check `exp`, `nbf` if present, and bounded clock skew. |
| **Token type** | Do not accept refresh tokens or ID tokens as access tokens. | Check token profile/type, preventing confusing ID tokens for access tokens. |
| **Subject/business permissions** | Read `sub`, `client_id` in context and check specific record. | Same standard for interpreting `sub`/`client_id` and access policies. |

**Invariant condition:** A token intended for `https://billing.example.com` must not work at `https://tasks-api.example.com` merely because both APIs have a scope named `read`. Every RS must know its own trusted audience and accept only approved issuers/ASs.

If the AS currently **does not supply audience** via introspection, resolve this through the issuer/resource contract or add the corresponding metadata before rolling out new audience logic. Never silently weaken policy to “if `aud` is absent, accept for any API”.

### Normalizing permissions across both formats

The AS may represent scopes in introspection as a string `"tasks:read tasks:write"`, whereas different JWT systems might use `scope`, `scp`, or custom claims. Before migration:

- Choose a **canonical permission model** for the RS, e.g., scope set, issuer, audience, subject/client, expiration, and tenant info if present.
- Document **where each field comes from** in introspection/JWT. Accept only AS-committed mappings; do not guess claim names.
- Verify the same action (`GET /tasks`, `POST /tasks`) yields identical authorization decisions across both formats.
- Distinguish **OAuth scope** from business role/permission; scope `tasks:read` alone does not prove a user is allowed to read every task.

## 5. Transition architecture: two verifiers with one access policy

During migration, the RS may need to serve old and new tokens. Safe designs usually separate the **token authentication step** from the **permission checking step**.

```mermaid
flowchart TD
    A[Client gọi API với Bearer token] --> B[Resource Server nhận token]
    B --> C{Định tuyến bộ xác minh theo hợp đồng AS}
    C -->|Opaque đã cấu hình| D[OAuth Introspection qua HTTPS]
    C -->|JWT access token đã cấu hình| E[Xác minh chữ ký và claims]
    C -->|Không xác định| X[Từ chối]
    D --> F{active và metadata hợp lệ?}
    E --> G{Chữ ký, issuer, aud, exp hợp lệ?}
    F -->|Không| X
    G -->|Không| X
    F -->|Có| H[Chuẩn hóa Security Context]
    G -->|Có| H
    H --> I{Scope và quyền nghiệp vụ đủ?}
    I -->|Có| J[Cho truy cập tài nguyên]
    I -->|Không| K[Từ chối thiếu quyền]
```

**Trust boundaries are critical:**

- Routing to a verifier must follow the **AS/RS contract and token profile**, such as an AS-guaranteed format convention, configured issuer and audience, or per-API-route/per-client policy during transition.
- A token “having three dot-separated segments” **does not prove** it is a valid JWT access token. The `iss` field read from an **unverified** JWT is untrusted data; do not use that value to automatically fetch keys from an arbitrary URL.
- If a token is routed to the JWT verifier yet its signature/claims fail, **reject**, do not automatically fall back to introspection as a bypass around verification failure.
- If the RS has no reliable way to classify tokens and the AS supports introspecting **both opaque and JWT**, a unified introspection mechanism can be used in the initial phase. Enable local JWT verification only once a sufficiently clear token-type contract exists.
- Each branch must ultimately produce the same permission model; no branch may allow access merely because the token passed parsing.

The pseudocode below illustrates the **concept**; `classifyByTrustedContract` and both verifiers must be implemented with appropriate protocol libraries:

```text
function authorizeRequest(request, apiPolicy, trustedIssuers):
    token = extractSingleBearerToken(request)
    if token is missing:
        return unauthorized(401)

    tokenProfile = classifyByTrustedContract(token, apiPolicy, trustedIssuers)

    if tokenProfile == "opaque":
        result = introspectWithAuthenticatedRS(token, apiPolicy.asConfig)
        if result is unavailable:
            return temporarilyUnavailable(503)  // fail closed
        if result.active != true:
            return unauthorized(401)
        context = normalizeTrustedIntrospection(result)

    else if tokenProfile == "jwt-access-token":
        claims = verifyJwtSignatureTypeAndClaims(
            token, apiPolicy.trustedIssuer, apiPolicy.expectedAudience
        )
        if verification failed:
            return unauthorized(401)           // no permissive fallback
        context = normalizeVerifiedJwtClaims(claims)

    else:
        return unauthorized(401)

    if not matchesIssuerAudienceAndValidity(context, apiPolicy):
        return unauthorized(401)
    if not hasRequiredScope(context, apiPolicy):
        return forbidden(403)
    if not mayAccessRequestedObject(context, request.resource):
        return forbidden(403)

    return proceed()
```

Here `401` applies to invalid/unacceptable tokens, `403` to valid tokens lacking permissions. When AS introspection is unavailable and no valid cache exists, `503` is a reasonable expression of a service error; exact error codes depend on the API contract. Do not turn timeouts into `active=false`, nor treat timeouts as `active=true`.

## 6. Path A — from opaque token to JWT access token

### Step A1. Define measurable benefits

Example goals: reduce online introspection volume, reduce API p95 latency, and reduce RS dependency on AS availability. Add conditions: do not increase acceptance of invalid tokens, do not expose sensitive claims, and maintain business revocation thresholds.

If only a few milliseconds of improvement are needed and the AS is stable, try optimizing introspection caching/connection pooling/timeouts before taking on JWT management overhead.

### Step A2. Design the JWT access token profile

If using **JWT Profile for OAuth 2.0 Access Tokens** (RFC 9068), align the fields/profile issued by the AS and checked by the RS:

| Component | Sample rule to finalize |
|---|---|
| **`iss`** | Exact issuer of the AS, e.g., `https://auth.example.com`. |
| **`aud`** | Identifier of the target RS, e.g., `https://tasks-api.example.com`; may be an array depending on profile. |
| **`exp`, `iat`, `nbf`** | Time claims in Unix epoch seconds; check expiration and bounded clock skew. |
| **`scope`** | Actual granted permissions; Client does not decide contents itself. |
| **`sub`, `client_id`** | Subject and client identifiers per grant; do not confuse client credentials with user identity. |
| **JWT header** | Allow only configured signing algorithms; check `typ` matching the access-token profile (e.g., `at+jwt`). |
| **Signing keys** | AS manages private keys; RS fetches public keys from a **trusted JWKS URI** per AS configuration/metadata. |

**Do not** allow `alg=none`, do not choose algorithms arbitrarily from the token, and do not accept public keys pointed to by an untrusted URL in the token (e.g., `jku`, `x5u` headers). `kid` is only used to pick a key from a **trusted key set pinned to the issuer**, not independent proof of trust.

Signed JWT payloads usually do not preserve confidentiality. Include only genuinely necessary claims; avoid embedding personal data, massive permission lists, or rapidly changing business state. Use **TLS** to protect tokens in transit.

### Step A3. Prepare the RS before issuing JWTs to Clients

The RS must be ready to verify JWTs while continuing to accept old opaque tokens during the transition window. Configure separately for issuer, JWT profile, audience, and scope. Simulate the same request with an opaque token and a JWT issued with equivalent permissions, ensuring **identical authorization outcomes**.

A common mistake is adding a JWT decoding library and simply reading `sub` while skipping checks for `iss`, `aud`, `exp`, or signature. Decoding a string only **reads** data; it does not prove the token was issued by a trusted AS.

### Step A4. Enable JWT issuance for a small, well-bounded group

One rollout approach is canarying by client or audience, if the AS supports such configuration. Pick a pilot Client, narrow scope, and an easily observable API. Legacy Clients keep receiving opaque tokens. Monitor 401/403, latency, key lookup errors, and permission-check outcomes.

**Tokens issued before cutover must still be handled under the old policy** until they expire or are revoked. Enabling JWT issuance does not cause already-issued opaque tokens to change format automatically.

### Step A5. Ramp up traffic and close the parallel phase

Expand by service/client, watch errors, and wait out the **maximum lifetime of opaque access tokens** along with renewal mechanisms, caches, and issuance schedules. Remove the opaque branch only when no supported Client/RS still needs it and no valid opaque tokens remain within the deprecation scope.

If refresh tokens issued to old clients remain, refreshing may yield new JWTs or new opaque tokens per AS policy. Test refresh behavior after cutover: Clients **must not rely on the shape of an access token** unless specified by an API contract.

## 7. Path B — from JWT to opaque access token

This direction typically fits when needing **centralized state lookup**, reflecting permission changes or revocations in near real time, reducing claims exposed in tokens, or simplifying verification across many RSs.

### Step B1. Build the introspection contract between RS and AS

The RS needs a trusted AS endpoint, using HTTPS and appropriate authentication (e.g., HTTP Basic with dedicated credentials, private-key JWT, or mTLS depending on AS). The AS discloses only appropriate metadata to authorized RSs. Do not expose an unprotected token introspection endpoint to external parties.

Illustrative request example (credentials and token are fake values):

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credentials-cua-RS>
Content-Type: application/x-www-form-urlencoded

token=opq_tasks_7D3_example&token_type_hint=access_token
```

The response may be:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "sub": "user-42",
  "client_id": "tasks-web",
  "scope": "tasks:read",
  "aud": "https://tasks-api.example.com",
  "exp": 1893456000,
  "token_type": "Bearer"
}
```

The `active` field is central to RFC 7662. Remaining metadata depends on AS capabilities and policy; before cutover, agree on the name, type, and required status of each field. An `{"active": false}` response does not prove a token never existed; the AS may return that for inactive tokens or when unauthorized to disclose info.

### Step B2. Install the opaque verifier and define error handling

The RS must distinguish:

1. AS returns `active=true` with sufficient metadata to evaluate permissions.
2. AS returns `active=false`: token is not accepted; typically an authentication error (`401`).
3. AS returns timeout, 5xx, TLS error, or RS fails authentication with AS: this is an **unverifiable error**; handle fail closed and monitor as an infrastructure incident.
4. Valid token lacking scope/permission: deny access (`403`).

Do not use opaque tokens as query keys to untrusted sources. Limit token logging/copying, bound input sizes, and apply appropriate rate limiting to reduce introspection load from junk tokens.

### Step B3. Choose caching per revocation requirements

Caching can reduce RS calls to the AS yet extends how long stale info is trusted. Example with a response having a valid `exp`:

```text
effective_cache_ttl = min(policy_max_ttl, exp - now)
```

Compute non-negative minimum TTL, clock skew, and negative-result (`active=false`) TTL per policy. If `exp` is absent, the RS must enforce its own sufficiently conservative maximum TTL. Never cache indefinitely. Caches must isolate issuer/tenant and verification context properly to avoid mixing tokens across environments.

For example, if the AS revokes a token at 10:02 and the RS cached `active=true` until 10:04: the RS may still accept the token for those two minutes. If revocation is required within at most 10 seconds, a two-minute TTL **fails the requirement** despite deploying opaque.

### Step B4. Gradually issue opaque and wait out old JWT expiration

The AS enables opaque issuance for pilot Clients/audiences. The RS keeps the JWT verifier for live access tokens while checking opaque tokens via introspection. Monitor AS performance and cache hit rates while scaling up.

Remove the JWT verifier only after all valid JWTs have expired or been invalidated, supported Clients have migrated, and operational evidence confirms it. If earlier JWTs had long lifetimes or were issued to low-activity Clients, calculate the transition window carefully rather than shutting it off abruptly.

## 8. How are existing tokens converted?

An **already-issued** access token does not transform itself into another format. Two common transition mechanisms:

- **Re-issue tokens under the new profile:** The Client completes an authorization grant or uses a refresh token (if issued and still valid) to receive a new access token. This is the most common and easily controlled approach.
- **AS-supported token exchange:** if exchanging tokens across entities/resources is needed, consider **OAuth 2.0 Token Exchange** (RFC 8693). The AS must verify the input token, authorize the exchange, and issue a target token with appropriate audience/scope. This is a distinct protocol, **not decoding opaque or arbitrarily re-signing JWTs at the Client/RS**.

Do not take an opaque string and wrap it inside a JWT claim to “convert”; do not accept an old JWT and re-sign it with an RS key if the RS is not authorized as a token issuer. Exchanges must be controlled for permissions, subject, delegation limits, and validity duration.

For **refresh tokens**, storage rules, client bindings, and rotation must be preserved or changed according to AS policy; changing access token format does not mean refresh tokens must change too.

## 9. Signing keys, key rotation, and fault tolerance when using JWT

### 9.1. Minimal JWT verification workflow

For a JWT access token expected from a trusted issuer, the RS must:

1. Extract exactly one Bearer token; bound size and parse syntax safely.
2. Identify profile/issuer **by trusted configuration**; do not fetch JWKS from a URL provided by the token itself.
3. Select the verification key via `kid` inside the configured issuer's JWKS set; verify the signature using an algorithm **allowlist**.
4. Check token type `typ` per profile (e.g., `at+jwt` of RFC 9068), `iss`, `aud`, `exp`, and `nbf` when present; check other requirements in the AS contract.
5. Normalize claims and check scope, business/tenant permissions. If using sender-constrained tokens (mTLS/DPoP), verify the **sender-constraint proof** per protocol, not merely by inspecting a claim.

**A validly signed JWT with the wrong audience must still be rejected.** A JWT carrying a valid signature from an unknown issuer is also rejected. `iat` alone does not substitute for `exp`.

### 9.2. Key rotation

The AS should prepare a new key and publish its public key in the trusted JWKS before issuing JWTs with that key; the RS updates/refreshes JWKS under control. When switching to signing with the new key, keep the old verification key long enough for still-valid JWTs to be verified, unless an emergency revocation is required due to key compromise.

Do not delete the old public key immediately upon changing `kid` if valid JWTs signed with that key still exist. On the other hand, when a private key is compromised, keeping a key too long extends risk: a plan is needed to revoke/block tokens, update RSs, and potentially force new token issuance.

An RS holding a cached trusted key set can verify JWTs during a temporary AS disconnect, yet still needs a JWKS caching policy, refresh upon new `kid`, and retry limits. Distinguish **failure to fetch a new key** from **a JWT with an invalid signature**; never allow by default when verification fails.

## 10. Token revocation, caching, and SLA impact

This is often the difference that decides migration direction.

| Situation | Opaque + introspection | Locally verified JWT |
|---|---|---|
| **Token expires** | AS returns `active=false` when RS re-checks; cache must not exceed token validity limit. | RS rejects once `exp` passes, with small policy clock skew. |
| **User logs out or token is revoked** | AS can reflect it immediately on next introspection; RS cache may delay. | JWT still passes signature and `exp` without an extra revocation mechanism. |
| **Scope/permissions change** | AS can update metadata/state at source; RS cache still has delay. | Old claims persist until expiration; may require permission version, denylist, or dynamic policy query. |
| **AS temporarily unavailable** | Valid cache can help for a time; on cache miss, fail closed. | RS can continue verifying using known keys, yet depends on authorization architecture and other data sources. |

### Choosing mechanisms based on real requirements

**Near-instant revocation requirement:** prefer introspection with very short/proactively invalidated cache, or add mandatory state lookup for JWTs. In doing so, the “completely offline” benefit of JWT decreases.

**Very low latency and rarely changing permissions:** short-lived JWT access tokens, tight audiences, and well-managed keys can fit. Accept the reality: an already-issued JWT may continue being accepted until `exp` without another online revocation mechanism.

**Hybrid model:** sensitive APIs may require a separate state/permission check even when the JWT is valid; lower-risk APIs may verify locally only. Clearly define why each API differs and do not loosen audience or scope in either branch.

**Quantifying it:** if policy permits a maximum revocation delay of `R` seconds, introspection cache TTL and invalidation-event propagation delay must fit within `R`. With locally verified JWTs lacking a denylist, maximum remaining token life after revocation can equal roughly the JWT's **remaining lifetime**; merely “recording revoked in the AS” does not inform the RS on its own.

## 11. Phased rollout plan

A controlled rollout should separate **changing the verifier** from **changing token issuance**.

| Phase | Actions | Exit criteria |
|---|---|---|
| **0. Discovery** | Inventory AS, RS, Clients, grants, issuers, audiences, scopes, lifetimes, revocation, claim data, SLOs. | Security contract and baseline metrics confirmed. |
| **1. Preparation** | RS supports new verification mechanism; normalize security context; verify libraries and configs. | Same permission yields identical decisions across both branches. |
| **2. Internal testing** | Issue new tokens to test clients; test valid, expired, wrong audience/issuer tokens, and infra failures. | Zero invalid tokens accepted; complete telemetry. |
| **3. Canary** | Switch a few Clients/audiences first; keep supporting old tokens. | Latency, 401/403/5xx errors, and revocation delay meet set thresholds. |
| **4. Expansion** | Increase issuance ratio of new tokens by clear cohorts; operations on-call monitoring. | Each step can pause or revert to issuing old tokens. |
| **5. Stabilization** | Maintain parallel verification until old tokens expire; handle low-activity Clients. | No legacy tokens left needing support per lifetime window and policy. |
| **6. Cleanup** | Remove unused branches, unnecessary credentials/keys, and transition configs as planned. | Post-migration security checks and runbooks still pass. |

Do not enable “accept both” system-wide unconditionally: scope it by issuer, audience, client/tenant, and transition period. Permitting an additional token format **expands the authentication surface** and requires tight constraints.

### Example canary strategy

API `tasks-api` has three client groups: `web-prod`, `mobile-prod`, `batch-sync`.

1. RS `tasks-api` deploys both opaque and JWT verifiers with the same `tasks:read`/`tasks:write` policy and audience `https://tasks-api.example.com`.
2. AS issues new JWTs only for `batch-sync` in staging, then a small slice of `web-prod` in production (if AS supports cohorting).
3. Monitor valid JWT/opaque token rates, `iss`/`aud` check failures, JWKS incidents, introspection cache, API response times, and test-token revocation results.
4. Once criteria pass, expand to other clients. After old opaque tokens expire, remove the opaque branch at this API if no remaining consumer needs it.

**Note:** thresholds for p95, error rates, or revocation times must be set by product owners and operations from real requirements, never treating an example number as a universal standard.

## 12. Rollback plan needed before cutover

Rollback must return the system to an acceptable state **without accidentally blocking valid tokens or bypassing security checks**.

**If migrating opaque → JWT:** one can stop issuing new JWTs and switch the AS back to issuing opaque. However, the RS still needs to verify **already-issued** JWTs until they expire or are properly revoked. Do not remove the JWT validator immediately if users still hold live JWTs.

**If migrating JWT → opaque:** one can stop issuing new opaque tokens and temporarily revert to JWT, yet the RS must still accept valid opaque tokens during the support window. If the failure is an introspection/AS outage, reverting to JWT does not mean existing opaque tokens will magically run through the JWT validator.

**When suspecting a signing-key leak or wrong audience policy:** this is a security incident, not merely a performance rollback. It may require revoking tokens, rotating keys, updating allowlists, and blocking dangerous tokens per incident runbook; prioritize never accepting unverified tokens.

A minimal rollback checklist includes: who changes token issuance config, who can re-enable the old validator, maximum remaining lifetime of circulating tokens, how to rotate keys/revoke, where to monitor 401/403/503, and criteria confirming rollback success.

## 13. Mandatory testing before ramping traffic

The test suite must intentionally craft **invalid tokens** and **failing infrastructure states**. Do not test only the “valid token → 200” path.

| Test category | Scenario | Expected outcome |
|---|---|---|
| Proper permission | Opaque/JWT issued for `tasks-api` with `tasks:read`, calling `GET /tasks`. | Accepted after verification and data permission check. |
| Missing scope | Token with only `tasks:read` calling `POST /tasks` requiring `tasks:write`. | Access denied, typically `403`. |
| Wrong audience | Token intended for `billing-api` calling `tasks-api`. | Rejected, even if signature is valid or introspection `active=true`. |
| Wrong issuer | Token from untrusted AS/tenant, well-formed claims and unexpired. | Rejected. |
| Expired | JWT `exp` past; opaque confirmed inactive by AS. | Rejected, typically `401`. |
| Revoked | Revoked opaque; JWT with/without denylist per design. | Honors committed revocation delay; do not assume the two behave identically. |
| Tampered JWT | Altered payload, signature, algorithm, or unknown `kid`. | Rejected, no permissive fallback. |
| Token type confusion | Sending an ID token or refresh token to a Bearer API. | Rejected. |
| Introspection error | Timeout, 5xx, TLS failure, RS authentication failure; cache miss. | Fail closed, return appropriate service error and raise alert. |
| JWKS/rotation | New key appears, old key still has valid tokens; unknown untrusted key. | Verify with right key in trusted set; do not fetch arbitrary URLs. |
| Multi-tenant | Tenant A token accesses Tenant B data. | Blocked by issuer/tenant binding and resource permissions. |
| Timing boundaries | Token near `exp`, small clock skew, cache about to expire. | Never accepted beyond configured limits. |
| Transition | Old tokens still unexpired after cutover day. | Handled per active support policy. |
| Unrecognized token | Token does not match any classified profile. | Rejected; do not treat a JWT-looking string as proof of validity. |

In particular, test **comparing authorization decisions**: the same principal and scope issued by the AS via opaque or JWT must yield the same outcome for the same resource. Test backend permission changes to clearly see differences among introspection metadata, caches, and stale JWT claims.

## 14. Operational monitoring and fault tolerance

**Metrics to monitor:**

- Request share by token type/verification mechanism, per API and Client.
- 401/403 rates, separating **token errors** from **insufficient permissions**.
- Token-checking time p50/p95/p99 and overall API latency.
- Introspection call volume, cache hits/misses, timeouts, 5xx, retries, circuit breakers.
- JWT failures due to signature, issuer, audience, expiration, missing key, algorithm/profile.
- JWKS key age in cache and JWKS refresh failures.
- Time from revoke event until the RS actually stops accepting the token in synthetic tests.
- Ratio of clients receiving tokens under new/old profiles and count of unmigrated legacy clients.

**How to attach telemetry safely:** use standardized error-type labels and client IDs/groups; if request correlation is needed, use a request ID or securely designed hash per operational policy. Do not log raw Bearer tokens, Authorization headers, refresh tokens, client secrets, or sensitive JWT payloads. For cached tokens, control access and avoid exposing tokens as cache keys visible in admin UIs/logs.

**Fault tolerance:** RSs using opaque should have clear timeouts, sensible concurrency limits and retries, risk-aligned cache TTLs, and fail-closed handling. RSs using JWT need controlled key caching, handling for new/unknown `kid`s, clock synchronization, and a runbook when the AS rotates keys. Switching to JWT removes only one kind of runtime dependency; it does not eliminate the need to connect to permission policies, user data, or token issuance.

## 15. Practical exercise: migrating a task management API

**Assumed context:**

- AS: `https://auth.example.com`.
- RS: `https://tasks-api.example.com`.
- Web client: `tasks-web`.
- Scopes: `tasks:read`, `tasks:write`.
- User `user-42` may only read tasks belonging to projects they have access to.
- Currently every cache-miss request introspects an opaque token. The team wants to reduce latency with JWT.

### Proposed migration design

1. **Fix the API policy:** every token must have a trusted issuer, audience `https://tasks-api.example.com`, matching scope, and per-project permissions. This is the evaluation baseline, independent of token format.
2. **Select JWT profile:** AS issues JWT access tokens with `iss`, `aud`, `sub`, `client_id`, `scope`, `iat`, `exp`, and header `typ=at+jwt` matching RFC 9068; TTL is set per revocation requirements. Do not embed detailed project lists in claims if they change frequently.
3. **Prepare the RS:** install a JWT verifier with an algorithm allowlist and JWKS from the trusted issuer. Keep opaque introspection for old tokens; both branches return a unified Security Context.
4. **Run canary:** issue JWTs to a small Client group, test valid task reads/writes, wrong-audience tokens, tampered signatures, expired tokens, and recently revoked project permissions.
5. **Measure and expand:** compare API p95, introspection request counts, 401/403 rates, key rotation handling, and time to block revoked tokens.
6. **Complete:** remove the opaque verifier only once no valid opaque tokens remain permitted and relevant Clients are ready; continue monitoring.

### Decisions in specific scenarios

**Case A — Valid JWT lacking `tasks:write`:** when the Client calls `POST /tasks`, the RS returns `403`. A valid signature only proves claims were legitimately issued, not extra permissions.

**Case B — JWT has `tasks:read`, yet `user-42` requests reading a task from an unauthorized project:** the RS still checks task permissions and denies. Do not “freeze” all business permissions into a JWT and assume they stay true forever.

**Case C — AS revokes a JWT at 10:00 and the RS verifies completely offline:** the JWT may remain signature-valid until `exp`. If immediate blocking is required, change the design to use a denylist/introspection/state check or shorten TTL accordingly.

**Case D — AS introspection times out when a Client sends an old opaque token:** the RS uses still-trusted cache if policy allows; otherwise, fail closed. Do not send that token to the JWT branch merely because the AS is failing.

## 16. Common misconceptions

| Wrong assumption | Correct understanding and handling |
|---|---|
| “With JWT, permission checks are no longer needed.” | Must still check issuer, audience, time, scope, and business permissions. |
| “Switching to JWT revokes tokens immediately.” | Only true if adding a sufficiently fast state/revocation mechanism; local signatures alone do not reflect revocations at the AS. |
| “Opaque is automatically safer than JWT.” | Risk depends on storage, bearer/sender constraint, TTL, permission checks, operations, and policy. |
| “Every opaque token is a database ID.” | Reference tokens are a common implementation, not a mandatory definition. |
| “Any three-part token is verified by the JWT verifier.” | String shape proves neither token type nor issuer; route only by trusted contract. |
| “If a JWT fails signature check, try introspection to raise success rate.” | This can become a dangerous verification bypass; never fall back permissively. |
| “Enabling JWT issuance means old opaque tokens disappear.” | Already-issued tokens persist until expiration/revocation and require a compatibility plan. |
| “Checking `active=true` alone is enough to accept an opaque token.” | Must check audience, scope, issuer/subject, and resource policies. |
| “Delete old signing keys immediately when creating new keys.” | Can break still-valid JWTs; requires a rotation process and a separate compromised-key response plan. |
| “Convert opaque to JWT by base64-encoding the token string.” | Does not produce a JWT access token with trusted origin/claims; must request a new token or exchange via a supporting AS. |

## 17. Self-check questions

**1.** A system requires revocation within at most a few seconds. Can fully offline-verified JWTs with long lifetimes satisfy this?  
**Answer:** Not guaranteed. Lifetime must be reduced appropriately or a state/denylist checking mechanism added; if using opaque, cache TTL and invalidation latency must also comply.

**2.** After enabling JWT issuance, a Client still sends an unexpired opaque access token. How should it be handled?  
**Answer:** Per transition contract: keep the opaque verifier until the support window/token validity ends, or perform controlled revocation if needed. Never assume old tokens have vanished.

**3.** A JWT has a valid signature, `scope=tasks:read`, yet `aud=https://billing.example.com`. Should it be allowed to call `tasks-api`?  
**Answer:** No; wrong audience despite matching scope name.

**4.** An RS encounters a JWT with `alg=none` and payload `sub=user-42`. Can the claims be trusted?  
**Answer:** No. Accept only configured signing algorithms and profiles, and verify both signature and claims.

**5.** Introspection returns `active=true` without `aud` while policy requires audience. What should be done?  
**Answer:** Reject per policy and treat missing metadata as an integration-contract failure; do not grant access by default.

**6.** Switching from JWT to opaque causes p99 latency to spike because AS introspection is overloaded. Should the API allow requests through when introspection times out?  
**Answer:** No. Prioritize fail closed, policy-bounded caching, improving AS capacity/availability, and consider adjusting the rollout roadmap or rolling back issuance per plan.

## 18. Standard references

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): roles, grants, and access tokens in OAuth 2.0.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): transmitting bearer tokens and error codes when calling RS.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): introspection endpoint, `active`, and metadata.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation requests.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile for AS and RS alignment.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): secure practices when handling JWTs.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): key representation used for JWT/JWKS.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): discovering AS metadata/endpoints from a trusted source.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): exchanging tokens when supported by AS.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): requesting tokens for specific resources/audiences.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth 2.0 security principles.

**Core mindset:** Migrating opaque ↔ JWT is changing the **token issuance and verification contract** in a distributed system. A sound plan must account for **still-live old tokens, scope/audience mapping, key management, TTL/revocation, timeouts/caches, canarying, measurement, and rollback**. An access token is used only after being verified by an appropriate mechanism and the request fully satisfies resource policy.
