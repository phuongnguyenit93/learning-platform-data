# Dual Validation

> **Chapter:** Migration  
> **Lesson:** Dual validation  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Context:** Migrating an OAuth 2.0 Resource Server from JWT access tokens to opaque access tokens via introspection, while a subset of Clients and legacy tokens still need to be served in a controlled manner.  
> **Goal:** Design a time-bound dual validation phase, verifying JWTs by signature and opaque tokens under RFC 7662; standardize issuer, audience, expiration, scope, tenant, and token class; prevent token confusion, downgrade, and fail-open; execute cohort/canary rollouts, observe migration, drain/revoke legacy tokens, roll back, and exit dual mode safely.

## 1. What Is Dual Validation?

During migration, an Authorization Server may gradually transition from issuing JWT access tokens to opaque access tokens. For a period, a Resource Server must accept both old tokens and new tokens so unmigrated Clients are not disrupted.

- **JWT validation path:** The RS verifies signature, algorithm, key, issuer, audience, expiration, and claims per profile.
- **Opaque introspection path:** The RS sends the token to a trusted AS introspection endpoint and checks active state and metadata under RFC 7662.
- **Common authorization policy:** After authentication succeeds on one path, the RS applies the same scope, tenant, ownership, and business authorization standards.

Dual validation is a time-bound migration mode, not a reason to maintain two trust models permanently.

### 1.1. Transition example

~~~text
Before:
  Authorization Server issues JWT access tokens.
  Resource Server validates JWT locally using JWKS.

Migration:
  Existing JWTs still accepted through legacy verifier.
  Newly issued opaque tokens are verified by AS introspection.

After:
  All Clients receive opaque access tokens.
  RS removes legacy JWT trust configuration after drain.
~~~

### 1.2. Two token types, two validation mechanisms

~~~mermaid
flowchart TD
    C["Client sends Authorization: Bearer"] --> R["Resource Server"]
    R --> K{"Trusted token classifier"}
    K -->|"Legacy JWT namespace"| J["JWT verifier"]
    K -->|"New opaque namespace"| O["Opaque introspector"]
    K -->|"Unknown/ambiguous"| X["Reject"]
    J --> P["Common verified principal policy"]
    O --> P
    P --> A["Scope + audience + tenant + object authorization"]
    A --> B["Business operation"]
~~~

The classifier only picks one trust path based on a **server-defined, unambiguous token namespace or migration contract**. It does not prove the token is valid. Every token must still undergo full validation before creating a principal.

### 1.3. Not "try JWT, if it fails try introspection"

A dangerous approach is trying to parse/verify JWT; if it fails, sending that token to AS introspection, or vice versa. This creates a fallback/downgrade path, widens trust boundaries, and turns malformed JWTs into opaque-token candidates. **A token classified into one path must only be verified by that path; validation failure means reject, never try the other path.**

### 1.4. Do not weaken authorization during migration

A valid JWT does not automatically carry the same permissions as an opaque token, and vice versa. The two validators must map metadata into a unified authorization contract, never unioning scopes to grant higher privileges.

## 2. Why Use Dual Validation and When Not to Use It?

### 2.1. Migration reasons

- Clients cannot switch token formats at the exact same moment.
- Old JWT access tokens still have valid remaining lifetimes.
- Some services already receive opaque tokens while others do not.
- APIs need rollout per cohort/tenant/Client.
- Compatibility and performance must be observed before retiring JWTs.
- The AS wants to reduce claims disclosure and support centralized revocation state.

### 2.2. Dual validation is not the end goal

Once all Clients have moved to opaque, keeping the JWT verifier/JWKS trust long-term increases attack surface and operational complexity. You need a sunset condition and an owner responsible for removing the legacy path.

### 2.3. When tokens cannot be safely distinguished

If token formats lack a reliable distinguishing namespace, a Client must never declare a header it controls to force the RS to pick a validator. Redesign the rollout with:
- A token prefix/namespace controlled by the AS and guaranteed collision-free.
- Issuer/AS-specific endpoints or separate resource audiences.
- Separate API routes/hosts with fixed authentication policies during migration.
- A token broker/classifier based on a trusted registry/metadata.

Without a clear classification contract, **do not enable ambiguous dual acceptance**.

### 2.4. When to do a hard cutover

- Legacy JWT keys/signing algorithms are compromised.
- Tokens can be forged or the old validator has a bypass.
- Two validators cannot be maintained safely.
- The legacy token profile lacks a clear issuer/audience.
- It cannot be proven that route/token classification will not be confused.
- Compliance requires stopping legacy trust immediately.

In such cases, revoke/shorten legacy tokens and migrate Clients with a clear cutover plan rather than keeping a dangerous validation path.

## 3. Components and Trust Boundaries

~~~mermaid
flowchart LR
    C["Client cohorts"] --> G["Gateway"]
    G --> R["Resource Server"]
    R --> CL["Trusted classifier"]
    CL --> JV["Legacy JWT validator"]
    CL --> OI["Opaque introspection adapter"]
    JV --> N["Normalized principal"]
    OI --> N
    N --> Z["Shared authorization policy"]
    Z --> D["Domain service"]
    JV --> JW["Trusted legacy JWKS"]
    OI --> AS["Trusted AS introspection"]
    AS --> OI
    M["Migration control plane"] -.-> CL
    M -.-> JV
    M -.-> OI
    R -.-> T["Metrics / traces / audit"]
~~~

### 3.1. Trust responsibilities

| Component | Responsibility |
|---|---|
| Client | Present credential; must not select trust policy via untrusted headers |
| Gateway | Routing/rate limiting/transport; does not replace RS validation if backend is directly reachable |
| Classifier | Select exactly one validation path per server-defined contract |
| JWT validator | Verify signature/key/issuer/audience/lifetime/token type |
| Opaque introspector | Authenticate RS caller, query trusted AS, parse active metadata |
| Normalizer | Create common principal only from verified metadata |
| Authorization policy | Apply scope, tenant, object, and business rules |
| Migration control plane | Enable/disable cohorts via reviewed config |
| Telemetry | Measure migration without leaking credentials |

### 3.2. The two validators must not implicitly trust each other

The JWT validator must not fetch metadata from the opaque introspector if JWT verification fails. The opaque adapter must not trust JWT claims to supplement scopes for an opaque principal. The common principal is only an output after **one path** succeeds verification.

### 3.3. Two trust roots

The JWT JWKS issuer and opaque introspection AS may belong to the same organization, yet they are two separate trust operations. Key rotation, caller authentication, token status, availability, and cache semantics differ. Do not share one config variable and swap endpoint/key without checking migration state.

### 3.4. Data flow must be auditable

Record migration cohort, validator type, and policy version using low-cardinality enums/static IDs. Never log raw tokens, token hashes/fingerprints, or full principals.

## 4. Migration Contract Before Enabling Dual Mode

### 4.1. Contract to align on

| Item | Legacy JWT | New opaque token | Common policy |
|---|---|---|---|
| Issuer | Exact allowlist | Trusted AS identity/context | Approved issuer set |
| Audience | Required resource | Required resource | Exact resource match |
| Lifetime | exp/nbf/iat policy | exp/profile/freshness policy | No expired tokens |
| Token class | Access token profile | Access token profile | Reject ID/refresh tokens |
| Scope | Claim mapping | Introspection mapping | Exact required grants |
| Subject | Verified sub | Verified sub | Identity namespace |
| Client | Verified client_id | Verified client_id | Client policy |
| Tenant | Trusted claim/registry | AS profile metadata | Domain membership |
| Sender binding | JWT confirmation profile | Introspection confirmation metadata | Per-request proof |
| Revocation | Key/token denylist/lifetime | AS active/cache TTL | Documented max lag |
| Error handling | Signature/claim invalid | active=false vs AS unavailable | Fail closed |
| Cache | JWKS/key cache, optional claims cache | Positive introspection cache | Separate trust namespaces |

### 4.2. Common policy must be unambiguous

The two paths may have different metadata. JWT scope claims and introspection scopes are often strings, whereas audience, exp, client_id, tenant fields, and token class may have different types. The contract must define parsing, normalization, and missing-field behavior.

### 4.3. Do not union scopes

If a JWT has orders:read and an opaque token has orders:cancel, do not construct a principal with both read+cancel. Each request only uses grants from the **credential currently presented** and the verified path.

### 4.4. Identity equivalence

Subject sub=user-42 across two issuers is the same identity only if the issuer/profile specifies the same namespace. Subjects across two issuers can collide. The common principal should keep the issuer/identity namespace alongside subject.

### 4.5. Lifetime equivalence

Do not assume JWT exp and opaque exp share the same lifetime, clock skew, or revoke semantics. The common policy may impose a lower maximum accepted lifetime/freshness; never relax legacy tokens for compatibility.

### 4.6. Versioned contract

Attach migration_policy_version and versioned issuer/audience/scope mappings. A single change can cause old or new tokens to be rejected; test before rollout and rollback.

## 5. Classifying Tokens Without Creating a Downgrade Path

### 5.1. Token format is only a routing hint

JWT compact serialization typically uses dots to separate segments. However, an opaque token is an implementation-defined string; you cannot assert that every dotless string is opaque or every dotted string is a valid JWT.

### 5.2. Prefer an AS-controlled namespace

For example, the AS issues:
- A legacy JWT namespace already known via issuer/key profile or API audience.
- Opaque tokens with a dedicated prefix/namespace guaranteed by the AS not to collide with the JWT namespace.

The prefix only helps choose the validator; opaque tokens still must be introspected, and JWTs still must verify signature and claims.

### 5.3. Structural JWT classifier

If JWT structure is used for classification, parse only within a controlled contract; successful Base64 decoding **is not verification**. A credential looking like a JWT with an invalid signature must reject on the JWT path, never fall back to introspection. The parser needs size limits, strict parsing, and rejection of ambiguous/malformed forms.

### 5.4. Do not let the Client pick the validator

Headers like X-Token-Type, X-Auth-Mode, validator query parameters, or Client-controlled cookies cannot decide the trust path. If separate API routes are used for migration, route policy must be configured server-side and Clients must not access weaker paths.

### 5.5. Classification matrix

| Credential classification | Action |
|---|---|
| Explicit legacy JWT namespace | JWT validator only |
| Explicit new opaque namespace | Opaque introspection only |
| Unknown prefix/namespace | Reject |
| Ambiguous namespace | Reject |
| JWT-looking malformed token | Reject; no opaque fallback |
| JWT invalid signature | Reject; no introspection fallback |
| Opaque token AS active=false | Reject |
| Oversized/control-character token | Reject before downstream |
| Missing credential | 401 challenge |

### 5.6. Parser abuse protection

Bound Bearer token length, header size, and parser work. Token spray can exploit CPU parsing/JWKS refreshes/introspection QPS; rate limit before expensive paths.

## 6. Legacy JWT Validator: Keep a Strict Profile

Dual mode must not weaken the old JWT validator for convenience.

### 6.1. Signature verification

- Allowlist algorithms strictly per issuer contract.
- Reject alg=none and algorithm confusion.
- Select keys from trusted JWKS/issuer config; never trust arbitrary jku/x5u URLs from the token header.
- Verify kid mapping and key type/algorithm compatibility.
- Reject invalid signatures, malformed JWTs, and unsupported critical headers.
- Bound JWKS refreshes and unknown-kid behavior to prevent key-fetch storms.

### 6.2. Claims

- Exact iss allowlist.
- aud contains the current resource API.
- exp still valid; nbf/iat per profile.
- sub and client_id per agreed semantics.
- typ/token class if provided by the AS profile.
- Scope claims parsed with exact type and exact semantics.
- Tenant/custom claims come from trusted issuer, never from request headers.

### 6.3. JWKS cache

Cache public keys by issuer/key ID with bounded refresh. An unknown kid must not trigger a remote JWKS fetch on every attacker token; use refresh throttling and a bounded stale-key policy.

### 6.4. JWT revocation

Offline JWT signature validation does not automatically know when a token is revoked immediately. The legacy path can rely on short lifetimes, denylists/jti stores, introspection overlays, or revocation events. Document **max legacy revocation lag**; never claim local signature validation is equivalent to an AS active check.

### 6.5. Do not silently change validator behavior

Keep the legacy validator versioned and tested before/after migration. Changing algorithms, issuer/audience, clock skew, or key cache is a separate security policy change.

## 7. Opaque Introspection Path

### 7.1. Remote verification

The RS sends the token over TLS to a trusted introspection endpoint, authenticating the RS caller per AS profile. The AS returns active and metadata per RFC 7662.

### 7.2. Caller authentication

Use client_secret_basic, private_key_jwt, mTLS, or a method supported by the AS. RS credentials must be separate from end-user Clients, least-privilege, stored in a secret manager, and rotated under control.

### 7.3. Strict response validation

- HTTP 200 does not equal active=true.
- active=false → reject.
- active=true → check aud/exp/token class/issuer/tenant per profile.
- Exact scope mapping; missing scope grants no default permissions.
- Wrong JSON types/malformed/oversized responses → reject.
- AS caller 401/403 is an RS–AS integration failure, not user insufficient_scope.
- Timeout/TLS/429/5xx is validation unavailable, not active=false.

### 7.4. Freshness

Positive cache is bounded by min(configured TTL, exp, revoke-lag budget). No unbounded sliding TTL. On AS outage past hard TTL, do not serve stale principals.

### 7.5. Do not parse opaque tokens to infer claims

Do not Base64-decode, split by delimiter, or treat prefixes as user ID/scope. Only use the token string for introspection/cache identity via HMAC if needed; do not log raw tokens/fingerprints.

### 7.6. Sender binding

If the opaque token is DPoP/mTLS-bound, confirmation metadata must be checked and the proof/certificate verified on every request, including cache hits. Legacy JWTs with different sender binding must have equivalent common semantics or a separate cohort.

## 8. Normalizing Principals from Both Validators

The goal is for the authorization policy to receive the same verified shape without losing issuer/trust context.

### 8.1. Normalized principal model

~~~java
package example.security.migration;

import java.time.Instant;
import java.util.Set;

public record VerifiedAccessPrincipal(
    String issuerId,
    String subject,
    String clientId,
    String resourceAudience,
    Set<String> scopes,
    String tenantId,
    Instant expiresAt,
    TokenValidationPath validationPath,
    String policyVersion
) {}

enum TokenValidationPath {
    LEGACY_JWT,
    OPAQUE_INTROSPECTION
}
~~~

This is an illustrative internal model. validationPath serves migration metrics/diagnostics; do not grant extra privileges based on path. Avoid serializing the entire principal into logs/traces.

### 8.2. Trust guarantee before construction

The JWT adapter creates VerifiedAccessPrincipal only after signature/claims verification. The opaque adapter creates it only after AS active=true and profile validation. Do not use a public constructor as a way to build a principal from arbitrary request attributes.

### 8.3. Immutable exact scopes

Normalize scope strings into an exact set, reject invalid delimiters/types per profile, and duplicates must not increase permissions. Never prefix-match or auto-map wildcards.

### 8.4. Namespaced identity

The identity key should include issuerId + subject, not subject alone. If the JWT issuer and opaque AS differ, never merge users just because sub matches.

### 8.5. Validation path is not an authority

~~~java
if (principal.validationPath() == TokenValidationPath.OPAQUE_INTROSPECTION) {
    // Do not add privileges based on validation path.
}
~~~

Token type is not a privilege. Authorization depends solely on verified grants and domain policy.

### 8.6. Do not hide revocation differences

Local JWT validation and opaque introspection have different freshness/revocation guarantees. Keep validationPath/freshness class in internal telemetry; common policy still denies expired/wrong-audience tokens.

## 9. Migration State Machine and Timing of Dual Validation

Dual mode should be controlled by an explicit state/version, not scattered booleans that are hard to synchronize.

### 9.1. States

~~~text
LEGACY_ONLY
  -> OPAQUE_CANARY
  -> DUAL_VALIDATION
  -> OPAQUE_PREFERRED
  -> OPAQUE_ONLY
  -> LEGACY_TRUST_RETIRED
~~~

| State | Legacy JWT | New opaque | Issuance behavior |
|---|---|---|---|
| LEGACY_ONLY | Accept | Reject/not issued | JWT |
| OPAQUE_CANARY | Accept | Accept selected cohort | Opaque only to canary cohort |
| DUAL_VALIDATION | Accept bounded legacy | Accept migrated clients | Per-client migration policy |
| OPAQUE_PREFERRED | Limited legacy drain | Accept | Opaque by default |
| OPAQUE_ONLY | Reject | Accept | Opaque |
| LEGACY_TRUST_RETIRED | Removed | Accept | Opaque |

This is an illustrative state model. Which states may be reverted must be security-reviewed; never roll back to legacy if the legacy key/token profile was compromised.

### 9.2. State transition guardrails

- Every transition has an owner, entry criteria, exit criteria, and rollback conditions.
- State/config versions roll out consistently across RS replicas.
- AS issuance policy and RS acceptance policy update per the compatibility plan.
- Do not open opaque acceptance for a cohort without a corresponding AS caller/client registration.
- Do not retire JWT keys before legacy token lifetime/revoke/drain conditions are met.
- Do not stay in dual state past the sunset date without fresh risk acceptance.

### 9.3. Monotonic migration where possible

Migration should progress toward opaque-only. A rollback may temporarily return to DUAL if the opaque path fails, but only while legacy trust remains safe, before sunset, and approved by the risk owner. Never restore a compromised signing key to regain availability.

### 9.4. State consistency

If one replica receives OPAQUE_ONLY config while another still accepts JWTs, fleet behavior becomes inconsistent. Use versioned configuration, readiness gates, and rollout checks to ensure policy state per release/cohort.

## 10. Rollout Phases: Step-by-Step with Evidence

### 10.1. Phase 0 — Inventory and baseline

- List OAuth Clients, API resources, issuers, JWT signing keys, TTLs, and scope grants.
- Identify which Clients support receiving opaque tokens.
- Measure JWT request rates by route/client cohort using low-cardinality dimensions.
- Check the legacy revocation model, denylist, and key rotation.
- Lock in the sunset date and owner.
- Identify sensitive APIs needing separate cutover or no dual mode.

### 10.2. Phase 1 — Build the opaque path in shadow/staging

Configure introspection URI, RS caller credentials, TLS, strict audience/exp profile, scope mapping, and error handling. Use synthetic tokens/AS stubs to test:
- active=true and active=false.
- Wrong audience, expired, missing metadata.
- AS caller 401/403.
- Timeout/429/5xx/TLS error.
- No fallback principal and no credential leak.

Production Clients do not need to use opaque tokens yet.

### 10.3. Phase 2 — Deploy dual-capable RS, legacy-only traffic

Deploy the classifier + both validators without broadly enabling opaque issuance yet. Verify production-like TLS/JWKS/AS connections, startup config, cache partitioning, telemetry, and route security. Observe zero accidental acceptance from unknown namespaces.

### 10.4. Phase 3 — Canary cohort

AS issues opaque tokens to a small Client/test cohort. RS allows only the configured cohort's opaque namespace. Verify:
- End-to-end token issuance and introspection.
- Audience/resource binding.
- Scope mapping and domain authorization.
- p95/p99, AS QPS/cache hits, caller auth errors.
- Revocation probes and fail-closed outages.
- Client refresh behavior and token storage.

### 10.5. Phase 4 — Expand cohorts

Expand gradually by Client/service/tenant/region. After each batch, wait long enough to observe traffic, expiry, and refresh cycles; do not ramp rapidly just because a few synthetic probes pass.

### 10.6. Phase 5 — Opaque preferred, legacy drain

Stop issuing new JWTs for migrated cohorts; continue accepting legacy JWTs only within a time-bound drain window. Monitor remaining legacy tokens in use, expiry distribution, and unexpected legacy traffic.

### 10.7. Phase 6 — Opaque-only

When exit criteria are satisfied:
- No valid legacy JWT requests remain in the drain window.
- Old JWT tokens have expired/been revoked per policy.
- All Clients are migrated and verified.
- Legacy trust/key removal is approved.
- Negative tests prove JWTs are rejected.
- Rollback plan no longer depends on legacy acceptance.

Then remove the JWT validator/JWKS trust config, code, dependencies, secrets, and related dashboards.

## 11. Safe Cohort Selection and Feature Flags

### 11.1. Select cohorts from a server-side registry

Cohorts can be based on Client registration, tenant onboarding records, deployment rings, or API versions. **Do not** rely on untrusted request headers X-Token-Type/X-Migration-Cohort self-declared by the Client.

### 11.2. Illustrative feature flag schema

~~~yaml
migration:
  policy_version: "opaque-migration-v2"
  mode: "DUAL_VALIDATION"
  legacy_jwt:
    accept: true
    allowed_issuers:
      - "https://legacy-issuer.example.vn"
    resource_audience: "orders-api"
    sunset_at: "2027-03-01T00:00:00Z"
  opaque:
    accept: true
    introspection_profile: "orders-api-v1"
    allowed_as_id: "primary-as"
  cohorts:
    opaque_enabled_client_ids:
      - "orders-web-canary"
      - "mobile-app-canary"
~~~

This is an illustrative config. IDs/URIs are not credentials; schema validation, review, version control, and exact issuer/client allowlists are still required.

### 11.3. Do not put tokens into feature flags

Feature flags select policies for known Clients/cohorts; they do not store raw tokens, user IDs, or token fingerprints. Do not let Clients control flags via queries/headers.

### 11.4. Feature flag changes are security changes

- Who is allowed to toggle them?
- Is there an audit log/version?
- Is there approval/dual control for production?
- Are changes atomic/consistent across replicas?
- Are cache entries partitioned by policy version?
- Is there an immediate kill switch for a compromised token path?

### 11.5. Kill switch per path

If the opaque AS is compromised or response validation is buggy, opaque acceptance can be disabled; however, legacy fallback may only be enabled if the JWT path remains trusted and rollback is reviewed. If legacy signing keys are compromised, the kill switch must reject JWTs without fallback.

### 11.6. Client registration and audience mapping

Do not use Client ID as audience. Client ID identifies the caller/application; audience identifies the resource the token is intended for. Cohort config must keep these two concepts separate.

## 12. Client Migration: Changing Issuance, Storage, and Refresh Behavior

### 12.1. Clients must not decode opaque tokens

Opaque tokens are not JWTs; Clients must not decode claims, rely on token shape, or parse scope/exp from the string. If a Client needs to know when to refresh, use token response metadata provided by the AS per the OAuth contract and keep server-side policy.

### 12.2. Token storage

- Browser: prefer BFF/session architecture when appropriate; avoid long-lived localStorage when safer options exist.
- Mobile: OS secure storage/Keychain/Keystore, protecting backups/debug builds.
- Confidential backend Client: secret manager/secure token cache with access controls.
- CLI/desktop: OS credential store, short-lived credentials.
- Never write access/refresh tokens into app logs, crash reports, analytics, or support tickets.

### 12.3. Refresh flow

An expired opaque access token does not refresh itself. The Client uses a refresh token via the token endpoint per grant/rotation policy; the RS never accepts a refresh token in place of an access token.

### 12.4. Token refresh race

When multiple requests concurrently use a near-expiry token, a Client can cause a refresh storm. Use single-flight/serialized refresh per session, handle invalid_grant per policy, and never retry infinitely.

### 12.5. Clients must not infer permissions from old JWT claims

After migration, Clients can no longer decode scopes from the access token. API responses/authorization failures need an appropriate contract; never let the UI trust an old token and assume it has permission to act.

### 12.6. Clocks and token response metadata

If the AS returns expires_in, the Client uses this metadata for refresh scheduling with a safety margin; never get exp by decoding an opaque string. The server-side RS remains the validation authority.

### 12.7. Backward compatibility

Old Client versions may assume JWT claims. Before a cohort receives opaque tokens, confirm every Client code path does not parse JWT-only fields and has token refresh/logout/revoke tests.

## 13. Endpoint Architecture for Dual Validation

### 13.1. One endpoint accepting both formats

Possible if the server-side classifier is unambiguous and both validators are strict. A common AuthorizationManager/domain policy runs after both.

### 13.2. Separate route/host during migration

Some systems choose:
- api-legacy.example.vn with a JWT-only policy.
- api.example.vn with an opaque-only policy.

This reduces ambiguity at the cost of routing/client config burden. Do not let the legacy host outlive sunset; protect both hosts with the same domain policy.

### 13.3. Separate SecurityFilterChains

Spring Security can use multiple SecurityFilterChains/ServerSecurityWebFilterChains with ordered matchers. Each chain needs:
- Explicit path/host matcher.
- The right validator.
- The right required audience/scopes.
- Default deny for undefined paths.
- Negative tests ensuring requests cannot fall into a weaker chain.

### 13.4. Avoid ambiguous chain fallback

If the first chain does not match, the request may fall into the next chain. Check matcher order, catch-all chains, and actuator/admin routes. A broad legacy chain could accidentally accept opaque tokens or new routes.

### 13.5. Same Authorization header

JWT and opaque both typically use Authorization: Bearer. You cannot distinguish them by scheme name. The classifier must rely on an AS-guaranteed namespace contract or server-side route/cohort, never a user-provided flag.

### 13.6. Direct backend access

If the Gateway selects the auth path while the backend is directly reachable, the backend must enforce token classification/validation itself or only accept authenticated identity via a cryptographically trusted proxy protocol. Network isolation alone does not prove identity.

## 14. Common Authorization Policy and Migration Parity

### 14.1. Normalize into a common principal

After a validator returns a verified principal, apply a shared authorization layer:
- Exact issuer/resource identity.
- Exact scope set.
- Subject/client identity namespace.
- Tenant/delegation metadata.
- Token expiration/freshness.
- Sender binding.
- Domain object ownership.

### 14.2. Policy parity matrix

| Policy | Legacy JWT | New opaque | Required parity |
|---|---|---|---|
| orders:read | Verified claim | AS scope | Same endpoint permission |
| orders:cancel | Verified claim | AS scope | Same required grant |
| orders:export | Read AND export | Read AND export | Same AND logic |
| tenant Alpha | Trusted claim | Trusted AS metadata | Same tenant isolation |
| owner/delegation | Domain registry | Domain registry | Same object check |
| wrong audience | JWT aud reject | Introspection aud reject | Both reject |
| expired | JWT exp reject | AS/profile exp reject | Both reject |
| wrong token class | JWT typ/profile reject | AS token class/profile reject | Both reject |
| sender proof | JWT-bound profile | Opaque cnf/profile | Same proof strength or separate cohort |

### 14.3. Do not lower policy to the weaker path

If legacy JWT lacks a tenant claim while the opaque profile has tenant_id, do not drop tenant checks for everyone just for parity. Define a legacy-compatible domain lookup/registry, or retire the legacy route; common policy cannot drop below the risk baseline just so both pass.

### 14.4. Scope mapping

JWT claims may be named scp, scope, or authorities depending on issuer; introspection uses scope metadata per RFC/profile. Each adapter must map accurately to normalized scope identifiers; no wildcard prefixes, no treating arbitrary roles as scopes.

### 14.5. Error semantics

Invalid token/invalid profile → authentication failure (usually 401). Valid token missing required scope → 403 insufficient_scope. Tenant/object denial → 403 or 404 concealment. AS unavailable → dependency error/fail closed. Keep a shared taxonomy with separate reason sources.

### 14.6. Policy versioned, not duplicated

Do not maintain two copies of domain authorization rules inside JWT/opaque adapters. Validators only verify credentials and normalize claims; one shared policy layer enforces permissions to prevent drift.

## 15. Cache Isolation in Dual Mode

### 15.1. Separate three caches

- **JWT JWKS cache:** Public signing keys by trusted issuer/kid.
- **JWT revocation/claims cache:** If present, by JWT profile and jti/issuer, bounded TTL.
- **Opaque positive introspection cache:** AS-verified active/metadata by token-specific identity and trust context.

Never use a shared cache key namespace for all three.

### 15.2. Opaque cache key

~~~text
opaqueKey = HMAC-SHA256(cacheSecret, rawOpaqueToken)

cacheNamespace = encode(
  trustedAS,
  introspectionCaller,
  resourceAudience,
  tokenProfileVersion,
  policyVersion,
  opaqueKey
)
~~~

The HMAC fingerprint is still a sensitive correlation value; do not log/export it. Raw tokens should not appear in heap dumps/diagnostic artifacts.

### 15.3. JWT cache key

JWT public key cache by issuer + kid; never use unverified token claims as cache identity. If caching validated JWT claims, partition by issuer/audience/policy and token identifier with privacy controls and hard expiration.

### 15.4. Different TTL semantics

JWKS key TTL controls key refresh/rotation, not token revocation TTL. Opaque positive TTL controls revoke lag. Do not reuse the same TTL for convenience.

### 15.5. Cache invalidation when policy changes

Changes to migration policy version, audience mapping, or scope mapping may require invalidating entries for the corresponding path. Opaque caches must not be reused under legacy namespaces; JWT caches must not carry principals over to opaque.

### 15.6. Cache hits still re-check common policy

If common domain policy changes tenant/owner, requests must still check it. Sender-bound proofs still check every request. Token expiration must be checked on cache hits too.

### 15.7. Cache outage

If cache is down, bypass cache to call the trusted AS within a bounded budget, or fail closed. Never fall back to the JWT validator just because opaque cache/AS failed; that is token confusion/downgrade.

## 16. Revocation and Draining Legacy JWTs

### 16.1. Local JWT validation does not mean the token is still active

A JWT with a valid signature and unexpired exp may still have been revoked at the AS. The legacy path needs a documented mechanism:
- Short access-token lifetime and accepting revoke lag.
- Denylist/jti lookup with TTL.
- Revocation event feed with consistency/ordering guarantees.
- Introspection overlay for high-risk actions.
- Key-level emergency revoke when a signing key is compromised.

### 16.2. Do not assume key rotation revokes one specific token

JWKS rotation changes signing keys. While the old public key remains trusted, JWTs signed by the old key can pass until exp. Removing the old key can revoke **all tokens signed by that key**, causing a large blast radius. Use planned overlap/retirement, never simply delete keys as soon as JWT issuance stops.

### 16.3. Legacy drain window

Set the drain window based on remaining maximum legacy token lifetime, refresh behavior, clock skew/leeway, denylist propagation, Client offline/mobile usage, and emergency revocation requirements. Do not pick an arbitrary duration and declare old tokens gone.

### 16.4. Stop issuance before acceptance

1. AS stops issuing new JWTs for migrated cohorts.
2. Clients switch to opaque tokens and refresh per flow.
3. RS continues accepting legacy JWTs during a bounded drain window.
4. Monitor legacy request counts down to zero or explained residuals.
5. Revoke or wait out legacy token lifetimes.
6. Disable JWT acceptance.
7. Remove legacy JWKS trust/key config after approval.

### 16.5. Measure revocation lag

Use synthetic JWTs and opaque tokens in staging/test tenants to measure AS revoke to RS deny, JWKS key removal, denylist/event propagation, positive cache expiry, and multi-region consistency. Never use live user tokens in test artifacts.

### 16.6. Key compromise is an emergency, not normal migration

If a JWT signing key is compromised, do not wait for the drain window. Trigger emergency key revocation, block the legacy path, and force Client migration/reauth per the incident plan. Availability never justifies keeping a compromised key.

## 17. Migration Observability: Measuring Both Paths Separately

### 17.1. Minimum metrics

| Metric | Safe dimensions | Meaning |
|---|---|---|
| token_validation_total | path, outcome, service | JWT vs opaque usage/success |
| jwt_validation_failure_total | reason enum, issuer ID allowlist | Signature/issuer/aud/exp failures |
| opaque_introspection_total | AS ID, outcome | Introspection volume/availability |
| opaque_introspection_latency | AS ID, bounded outcome | Remote dependency latency |
| opaque_cache_hit_ratio | AS/resource class | Cache effectiveness |
| migration_client_cohort_requests | registered cohort ID if approved | Client migration progress |
| legacy_jwt_requests_total | route template, service | Remaining legacy traffic |
| opaque_requests_total | route template, service | Opaque adoption |
| authorization_denials_total | reason, policy version | Common policy behavior |
| token_profile_rejections_total | profile reason enum | aud/exp/type mismatches |
| validation_unavailable_total | path, dependency error class | Availability failures |

Metric names are suggested, not Spring/OTel defaults. Do not label by raw token, fingerprint, subject, email, order ID, or arbitrary tenant ID.

### 17.2. Migration ratio

~~~text
opaque_share =
  opaque_authenticated_requests
  /
  (opaque_authenticated_requests + legacy_jwt_authenticated_requests)
~~~

Define the denominator clearly; exclude public routes, unauthenticated requests, and synthetic probes if out of scope. Do not use sampled trace counts as migration percentage.

### 17.3. Path failures to separate

- JWT invalid signature.
- JWT invalid issuer/audience/expiration.
- Opaque active=false.
- Opaque AS unavailable/caller unauthorized.
- Unknown/ambiguous token classification.
- Common scope/tenant/owner denial.

Do not lump everything into invalid_token because remediation differs.

### 17.4. Safe trace attributes

~~~text
token.validation.path = legacy_jwt | opaque
token.validation.outcome = valid | invalid | unavailable
migration.mode = DUAL_VALIDATION | OPAQUE_ONLY
migration.policy.version = opaque-migration-v2
authorization.reason = missing_scope | tenant_denied | owner_denied
~~~

These are custom low-cardinality attributes. Do not record tokens, raw claims, user identities, or full AS responses.

### 17.5. Do not log Authorization headers

JWTs may contain PII/claims, opaque tokens are bearer secrets. Neither may appear in logs/traces, including prefixes/hashes. Auto-instrumentation must disable header/body capture for auth endpoints.

### 17.6. Audit differs from traces

If subject/action auditing is needed, use a secure audit pipeline with access controls/retention and privacy review. Sampled traces do not replace a mandatory audit trail.

### 17.7. Migration alerts

- Opaque adoption does not increase after rollout → Client issuance/compatibility.
- Legacy JWT traffic does not drop before sunset → Client inventory/refresh behavior.
- Unknown classifier outcomes increase → namespace/config bug or abuse.
- Opaque AS caller 401/403 → RS machine credentials/config.
- active=false increases while AS is healthy → Client grants/revoke/token class.
- JWT invalid signatures increase → key rotation, wrong issuer, or attack.
- Common policy denials increase → scope/tenant rule migration.
- Both paths unavailable → deployment/config/network incident.

## 18. Do Not Let Telemetry Create Credential Leaks

### 18.1. Do not log or record

- Raw Authorization Bearer header.
- JWT compact string, even though signatures look public; claims can be sensitive and the token is a bearer credential.
- Opaque token or prefix/suffix.
- Refresh token, authorization code, PKCE verifier.
- RS introspection Client secret, Basic header/private key.
- Full introspection response, raw JWT claims set.
- Token hash/fingerprint as a metric label.
- DPoP proof/private key, mTLS private key.
- Arbitrary user/tenant/object IDs in trace/metric dimensions.

### 18.2. Safe events

~~~json
{
  "event": "token_validation",
  "service": "orders-api",
  "validation_path": "opaque",
  "outcome": "valid",
  "policy_version": "opaque-migration-v2",
  "http_route": "/api/orders/{id}"
}
~~~

~~~json
{
  "event": "token_validation",
  "service": "orders-api",
  "validation_path": "legacy_jwt",
  "outcome": "invalid",
  "reason": "wrong_audience",
  "policy_version": "opaque-migration-v2"
}
~~~

### 18.3. Traceparent and baggage

W3C traceparent is correlation, not identity. Client-sent baggage/tracestate is untrusted; never propagate credentials, user claims, or tenant grants across trust boundaries to the AS or third-party vendors.

### 18.4. Synthetic canaries

Create fake markers for JWT-like tokens, opaque tokens, refresh tokens, and RS secrets in isolated tests. Scan logs, spans, collector queues, APM raw exports, and CI artifacts; if a canary appears, the release fails.

### 18.5. Leak response

Stop source capture, restrict sinks, determine exposure window and secret/token class, revoke/rotate per incident policy, purge by data lineage, check positive cache/revoke lag, and add regression tests. Dashboard masking does not delete raw storage.

## 19. Failure Taxonomy and Response Semantics in Dual Mode

### 19.1. Decision table

| Classifier/validation | Result | Typical HTTP behavior |
|---|---|---|
| Missing Bearer | No path | 401 challenge |
| Unknown/ambiguous namespace | Reject | 401 invalid_token or invalid_request per profile |
| Legacy JWT signature invalid | JWT path failure | 401 invalid_token |
| JWT issuer/audience/exp invalid | JWT path failure | 401 invalid_token |
| Opaque AS active=false | Opaque path invalid | 401 invalid_token |
| Opaque aud/exp/type invalid | Opaque profile invalid | 401 invalid_token |
| Valid token, missing scope | Common authorization deny | 403 insufficient_scope |
| Valid scope, wrong tenant/owner | Domain deny | 403/404 |
| JWT JWKS unavailable | Validation unavailable | Fail closed, API dependency mapping |
| Opaque AS timeout/TLS/429/5xx | Validation unavailable | Fail closed, API dependency mapping |
| AS caller HTTP 401/403 | RS–AS integration failure | Fail closed, ops alert |
| Policy/config missing | Deployment/config error | Not ready or fail startup |

### 19.2. Do not fall back between paths on dependency errors

An opaque token classified as opaque whose AS times out must not try the JWT validator. A JWT classified as legacy whose JWKS is unavailable must not be sent to introspection. The two paths have separate trust contracts.

### 19.3. Do not map validation unavailable to invalid_token

If the Client receives 401 invalid_token when the AS times out, it may loop refreshing/re-logging in fruitlessly. You can return 503 per the API contract, but test entry points/handlers; frameworks do not guarantee every exception maps identically.

### 19.4. Do not map every denial to insufficient_scope

Wrong tenant/owner, CSRF, WAF, or Gateway denials may return 403/404 without being OAuth scope errors. Typed reasons keep support/Client behavior accurate.

### 19.5. Default deny

If migration mode/config fails to load or the classifier cannot determine a safe path, do not let protected requests proceed. Never use a permissive fallback.

## 20. Rollback Strategy: Never Return to a Retired Trust Path

### 20.1. Rollback before OPAQUE_ONLY

During DUAL_VALIDATION/OPAQUE_PREFERRED, if the opaque path fails, you may temporarily pause opaque issuance/acceptance for a specific cohort **only if** legacy JWT trust remains safe, has not passed sunset, and rollback is approved by the risk owner.

### 20.2. Rollback after OPAQUE_ONLY

If the JWT validator/keys were removed or signing keys were compromised, do not arbitrarily re-enable the legacy path. Roll forward to fix the opaque path, restore AS HA/credentials, or enter controlled maintenance.

### 20.3. Rollback checklist

1. Identify affected cohort/route/AS/path.
2. Distinguish classifier, JWT validator, opaque introspection, common policy, or network.
3. Verify legacy trust is still within sunset and signing keys are uncompromised.
4. Select a known-good versioned config/artifact.
5. Canary roll back one replica/cohort.
6. Verify audience/scope/tenant/expiry are still enforced.
7. Verify no fallback and no side effects.
8. Monitor 401/403/validation unavailable, cache, JWKS/AS QPS.
9. Record decision/risk owner and sunset impact.
10. If rollback is unsafe, stay fail closed/maintenance and fix forward.

### 20.4. Do not roll back with permit-all

Never replace a validator with authenticated(), trust unauthenticated gateway headers, or disable audience checks to recover quickly. That is a bypass, not a rollback.

### 20.5. Rollback config atomicity

A fleet must not run divergent classifier policy versions outside the rollout design. Have readiness/version gates, non-secret config checksums, and the ability to pin previous releases.

## 21. Opaque-Only Cutover and Retiring JWT Trust

### 21.1. Exit criteria

- Opaque adoption reaches 100% of scoped cohorts, after excluding synthetic/non-app traffic by definition.
- Legacy JWT request count equals 0 during the drain window or residuals are explained.
- Old JWTs expired/revoked; no accepted legacy credentials remain.
- All Clients migrated and refresh/session flows verified.
- Opaque introspection capacity, availability, revocation lag, and cache budgets pass.
- Security tests reject JWT tokens on the opaque-only endpoint.
- Rollback path does not require re-enabling compromised legacy keys.
- Security/operations owners approve retirement.

### 21.2. Retire in order

1. AS stops JWT issuance for the cohort.
2. Block the JWT path on RS via versioned policy.
3. Monitor unexpected legacy traffic and reject it.
4. Remove JWT validators/configuration.
5. Remove JWKS trust anchors if no other consumers remain.
6. Revoke/retire old signing credentials per AS lifecycle.
7. Delete legacy caches/denylist integrations when safe.
8. Delete unused dependencies, dashboards, alerts, and runbooks.
9. Update Client/API docs and architecture inventory.
10. Record closure/sunset evidence.

### 21.3. Do not delete JWKS if other consumers remain

An issuer may serve multiple APIs/Clients. Retire only the trust material owned by this migration after confirming no other consumers remain; do not break shared systems.

### 21.4. Opaque-only tests

- Legacy JWT namespace → reject.
- Unknown/ambiguous token → reject.
- Valid opaque → pass profile then policy.
- Opaque active=false/expired/wrong audience → reject.
- AS unavailable → fail closed.
- Zero JWT JWKS fetches occur.
- No fallback to legacy validator.
- New routes remain deny-by-default.

### 21.5. Post-sunset monitoring

Keep aggregate legacy rejection and unexpected traffic metrics for an appropriate monitoring period. Do not keep the legacy validator just to generate metrics; the classifier can count rejected namespaces before dropping credentials, without logging tokens.

## 22. Implementing Classifier and Dispatch: Choosing a Single Path

### 22.1. Classifier contract

The classifier receives the raw Bearer value after HTTP-layer credential syntax checks and returns an enum:
- LEGACY_JWT: route to legacy JWT validator.
- OPAQUE: route to AS introspector.
- UNKNOWN: reject.

The classifier **does not verify signatures, active state, issuer, audience, or permissions**.

### 22.2. Namespace contract example

Suppose the AS guarantees new opaque tokens always carry prefix ot1_ and legacy tokens are compact JWS with an exact three-segment structure. This is only an example if the AS contract guarantees the two namespaces do not collide.

~~~java
package example.security.migration;

public enum TokenKind {
    LEGACY_JWT,
    OPAQUE,
    UNKNOWN
}

public final class MigrationTokenClassifier {

    public TokenKind classify(String token) {
        if (token == null || token.isBlank()
                || token.length() > 8192) {
            return TokenKind.UNKNOWN;
        }

        if (token.startsWith("ot1_")) {
            return TokenKind.OPAQUE;
        }

        if (looksLikeCompactJws(token)) {
            return TokenKind.LEGACY_JWT;
        }

        return TokenKind.UNKNOWN;
    }

    private boolean looksLikeCompactJws(String token) {
        int first = token.indexOf('.');
        if (first <= 0) {
            return false;
        }
        int second = token.indexOf('.', first + 1);
        return second > first + 1
            && second < token.length() - 1
            && token.indexOf('.', second + 1) < 0;
    }
}
~~~

This code illustrates routing only. Compact JWS shape is not verification; the validator still must verify signature/claims. If the legacy format lacks a sufficiently distinct namespace structure, use server-side routes/cohorts or another classifier contract, never guess from strings.

### 22.3. Dispatch pseudocode

~~~java
public VerifiedAccessPrincipal authenticate(String rawToken) {
    return switch (classifier.classify(rawToken)) {
        case LEGACY_JWT -> legacyJwtValidator.validate(rawToken);
        case OPAQUE -> opaqueTokenValidator.validate(rawToken);
        case UNKNOWN -> throw invalidCredential();
    };
}
~~~

If the JWT validator throws invalid signature, the request is rejected. If the opaque validator times out, the request gets validation unavailable. Never invoke the second validator in a catch block.

### 22.4. Prefix is neither secret nor authorization

Prefix ot1_ only distinguishes the namespace; an attacker can craft strings starting with the prefix. AS introspection must still return active=true and a valid profile. Likewise, a JWT-looking string must never be trusted before verification.

### 22.5. Parser limits

Bound token/header size, segment count, Base64 decode sizes, nesting/depth, and CPU. Reject abnormal control characters/whitespace per the Bearer/token profile. Never copy raw tokens into exception messages.

### 22.6. Unknown token metrics

Record classifier outcome=unknown and rate-limited counters. Never log token prefix/value. A spike could be an unmigrated Client, wrong route, or token spray; analyze cohort/route aggregates.

## 23. Spring Security Integration: Architectural Choices

Spring Security provides building blocks for JWT Resource Server and opaque-token Resource Server, but dual-format routing must be explicitly designed.

### 23.1. Option A — separate endpoint/host

- Legacy API path/host has a JWT-only SecurityFilterChain.
- New API path/host has an opaque-only SecurityFilterChain.
- Each chain has exact matchers, audience, and authorization rules.
- Default catch-all chain denies unknown protected paths.

Pros: simple classifier, clear trust boundary. Cons: Clients must switch endpoints, and Gateways/routing/docs must manage two hosts during the drain window.

### 23.2. Option B — custom authentication dispatch

A single Bearer authentication entry path extracts the token once, and the classifier chooses the JWT or opaque AuthenticationProvider/AuthenticationManager. Both providers return a common verified principal model.

Requirements:
- Server-side resolver/provider dispatch.
- Each token enters exactly one provider.
- Typed exceptions preserve invalid vs unavailable.
- No fallback between providers.
- Common authorization layer runs after authentication.
- Correct Spring APIs/versions for Servlet or WebFlux.
- Raw Bearer integration tests prove path selection.

### 23.3. Option C — trusted edge token exchange/broker

A Gateway or token broker can verify the legacy credential and exchange it for an internal token format. Then the RS trusts broker-issued identities/tokens under a separate trust contract, including signing keys, audience, expiry, and network/authenticated hops. This is a different architecture, not automatically safer.

### 23.4. Do not configure two validators in "whoever passes wins" style

A Bearer token has only one deterministic validation path. If two independent filters/providers both try to authenticate and chain order picks a validator, a malformed token might accidentally pass through a weaker validator. Explicitly test unknown/ambiguous/invalid JWTs and inactive opaque tokens.

### 23.5. Servlet vs WebFlux

Servlet typically uses SecurityFilterChain, HttpSecurity, JwtDecoder, and OpaqueTokenIntrospector. WebFlux uses SecurityWebFilterChain, ServerHttpSecurity, ReactiveJwtDecoder, and ReactiveOpaqueTokenIntrospector. Never call synchronous introspection on the reactive event loop.

### 23.6. Method security and domain policy

After the normalized principal, use method security or a shared domain service. Method security does not replace tenant/object lookup filters; both controller/route guards and repository authorization must be checked.

### 23.7. Version-specific implementation

Builder names, AuthenticationManagerResolver/provider composition, and exception mapping vary across Spring Security versions. Do not copy Servlet code into WebFlux; pin the Boot BOM and test directly with raw Authorization headers.

## 24. Migration Configuration: Versioned, Reviewed, and Fail Closed

### 24.1. Example config without secrets

~~~yaml
migration:
  mode: DUAL_VALIDATION
  policy-version: opaque-migration-v2
  legacy-jwt:
    enabled: true
    issuer-id: legacy-issuer
    issuer-uri: https://legacy-issuer.example.vn
    jwk-set-uri: https://legacy-issuer.example.vn/.well-known/jwks.json
    audience: orders-api
    accepted-algorithms:
      - RS256
    sunset-at: "2027-03-01T00:00:00Z"
  opaque:
    enabled: true
    as-id: primary-as
    introspection-uri: https://auth.internal.example.vn/oauth2/introspect
    audience: orders-api
    require-expiration: true
    positive-cache-max-ttl: 5s
    revocation-lag-budget: 5s
  classifier:
    opaque-prefix: "ot1_"
    legacy-format: "compact-jws"
    reject-unknown: true
    fallback-between-paths: false
~~~

This is illustrative, not a built-in Spring Boot schema. All fields require typed configuration classes, startup validation, schema tests, and review.

### 24.2. Separate secret configuration

~~~text
OAUTH_RS_CLIENT_ID = orders-resource-server
OAUTH_RS_CLIENT_SECRET = injected from approved secret manager
JWT_JWKS_URI = configured trusted endpoint
JWT_TRUST_ANCHORS = managed via platform config
~~~

Never put actual secrets into Git, Helm values, ConfigMaps, images, or test fixtures. JWT JWKS public keys are not signing private keys; signing private keys reside only on the AS.

### 24.3. Startup validation

- Mode is in the allowlisted enum.
- Legacy issuer/JWKS endpoint is an exact trusted configuration.
- Opaque introspection endpoint is HTTPS/allowlisted.
- RS caller credentials are present and match the method.
- Audience and token namespaces are non-empty.
- Prefixes are collision-free per the AS issuance contract.
- Sunset date is in the future during rollout phases.
- Fallback-between-paths is always false.
- TTL does not exceed exp/revocation budget.
- Unknown mode/config never opens permitAll.

### 24.4. Change control

Production mode/prefix/issuer/audience/sunset changes are security-sensitive config. They require code/config review, approval, audit, staged rollout, and rollback. Do not let operators arbitrarily change endpoints to URLs supplied in tickets/requests.

### 24.5. Config drift

Each replica exposes its non-secret migration policy version in info/metrics; readiness gates can require the expected version. Do not expose secrets or raw config endpoints to the Internet.

## 25. Cohort Rollout and Client Compatibility

### 25.1. Pick cohorts from registry

Cohorts are based on registered Clients, services, deployment rings, or tenant onboarding records. Never rely on untrusted caller-sent X-Migration-Cohort headers.

### 25.2. Grouping

- Internal synthetic Client.
- Employee/test Client with isolated data.
- One confidential backend Client.
- One mobile/web cohort with known release version.
- Tenant/region batches per capacity and compliance.

Do not expand to a cohort whose Client storage/refresh behavior is unverified.

### 25.3. Canary gates

Each cohort expands only when:
- Opaque issuance and introspection pass.
- Audience/scope/domain policy parity passes.
- Zero AS caller auth/TLS errors.
- 401/403 distribution matches baseline.
- p95/p99, AS QPS, cache hit, and connection pools are stable.
- Revocation lag probes pass.
- Zero token leaks/side effects.

### 25.4. Wait for refresh cycles

A Client may continue using a JWT access token until exp even after config updates. Wait for refresh cycles and maximum old-token lifetime before concluding a cohort is migrated.

### 25.5. Mobile/offline clients

Apps may be offline for days and return with legacy tokens/sessions. Contracts must handle old app versions, minimum supported versions, forced upgrades/re-auth, and sunset communications; do not keep legacy validation forever.

### 25.6. Rollout order

Migrate Clients/AS issuance policy by cohort and deploy dual-capable RSs first. When Clients begin receiving opaque tokens, the RS must already have the opaque validator, AS caller credentials, and monitoring. Never turn on opaque issuance before the RS path is ready.

### 25.7. Do not infer adoption from issuance alone

AS issuing opaque tokens does not prove Clients actually send those tokens to APIs. Measure the authenticated request path per cohort, distinguishing issuance, refresh, and Resource API usage.

### 25.8. Stop/hold conditions

Hold rollout if AS caller is unauthorized, unknown classifier rises, wrong audience appears, policy denials spike abnormally, p99 breaches SLO, cache/revocation lag breaches budget, or leak canaries trigger. Do not expand cohorts to "get more sample" while a security invariant fails.

## 26. Test Strategy for Dual Validation

A test suite must prove **each credential takes exactly one path**, both paths enforce the same policy, and migration can finish.

### 26.1. Unit tests for classifier

- Explicit legacy JWT namespace → LEGACY_JWT.
- Explicit opaque prefix → OPAQUE.
- Missing/empty/oversized → UNKNOWN/reject.
- Ambiguous namespace → reject.
- JWT compact structure with invalid signature → still JWT path then reject.
- Opaque prefix with AS active=false → opaque path then reject.
- Unknown token calls neither validator.
- Never logs token values.

### 26.2. Unit tests for each validator

JWT:
- Valid/invalid signature, unsupported alg, wrong kid, JWKS outage.
- Wrong issuer/audience, expired/future nbf, wrong token class.
- Wrong scope type, missing tenant profile, malformed claims.

Opaque:
- AS active=true/false, wrong audience, expired, missing required metadata.
- RS caller HTTP 401/403, timeout/TLS/429/5xx.
- Scope string conversion, wrong JSON type, oversized response.
- Positive cache hard TTL, exp boundary, revoke lag.

### 26.3. Common policy tests

Using identical normalized principal fixtures from both paths:
- Same grants → same route decision.
- Read-only cannot cancel.
- Export requires read AND export.
- Wrong tenant/owner denied.
- Same subject from different issuers does not merge.
- Unknown scopes/roles do not escalate privileges.
- Denied writes have no side effects.

### 26.4. Do not mock too deeply

Mock principal injection is useful for common authorization unit tests, but does not prove JWT signature/JWKS, raw Bearer classifier, AS introspection HTTP, response conversion, or filter chain selection. Integration tests are needed at those boundaries.

### 26.5. Positive and negative controls

A 403 negative test must have valid authentication, valid CSRF setup if needed, and domain fixtures allowing the operation to prove the scope guard itself is denying. A 401 test must assert zero controller/domain invocations.

## 27. Integration Tests: Raw Bearer Through the Right Validation Path

### 27.1. Test harness

Use WebTestClient for WebFlux or MockMvc/TestRestTemplate appropriate for Servlet, wired with the real security filter chain. AS HTTP stubs and JWKS test servers must have isolated endpoints/certificates, synthetic tokens, and test credentials.

### 27.2. Path assertions

A raw Bearer request sending a valid JWT:
- JWT validator is invoked.
- Opaque introspector is not invoked.
- JWKS/key cache is used for the right issuer.
- Common policy receives normalized principal path=LEGACY_JWT.

An opaque token:
- Opaque introspector is invoked for exactly one logical operation.
- JWT validator is not invoked.
- AS request has the right URI/form/caller authentication.
- Common policy receives path=OPAQUE_INTROSPECTION.

### 27.3. No fallback assertions

- Malformed/invalid-signature JWT → reject; opaque introspector call count remains 0.
- Opaque active=false → reject; JWT validator call count remains 0.
- Opaque AS timeout → validation unavailable; JWT validator call count remains 0.
- JWKS unavailable → validation unavailable; opaque introspector call count remains 0.
- Unknown classifier → both call counts equal 0.

### 27.4. AS HTTP contract

Check form-encoded token POST, caller auth, active response, scope mapping, aud/exp/custom profile fields. Do not capture form bodies or Basic credentials into test logs/trace exporters.

### 27.5. JWT/JWKS contract

Use a test keypair and JWKS stub, never production signing private keys. Test kid rotation, unknown kid throttling, issuer/audience, and invalid signature. Test private key material exists only in restricted test fixtures.

### 27.6. Filter chain/route selection

With multiple SecurityFilterChains, test that every route/host/method matches the right chain and never falls into a permissive legacy chain. Include negative tests for unknown routes, actuator/admin endpoints, and direct backend paths.

### 27.7. No side effects

Authentication/authorization failure must occur before business mutations; inspect DB state, event publishers, downstream calls, and file exports. Never assert HTTP status alone.

## 28. Resilience, Cache, and Load Tests During Migration

### 28.1. Dual path capacity

Measure JWT verification CPU/JWKS refreshes and opaque introspection QPS/latency separately. During rollout, AS load can rise even if total API request rate is unchanged due to opaque cache cold starts.

### 28.2. Cache stampede

Multiple requests missing on the same opaque token can coalesce per key on one instance. Many unique tokens still create unique introspection calls; single-flight does not solve token spray.

### 28.3. Chaos scenarios

- AS timeout/429/5xx.
- JWKS endpoint timeout/unknown kid.
- TLS CA/certificate rotation failure.
- Secret manager unavailable.
- Cache backend outage/eviction.
- Rolling deployment with empty local caches.
- Policy version mismatch across replicas.
- AS failover across regions.
- Client refresh storm.
- Token spray with random opaque/JWT-like strings.

### 28.4. Expected safe behavior

No principal on dependency unavailable; no cross-path fallback; no default allow; bounded retries; caches never exceed hard TTL; metrics distinguish paths; zero business side effects for denied requests.

### 28.5. Load test metrics

- API throughput/p95/p99.
- JWT verifier CPU and JWKS refresh counts.
- Opaque AS QPS/latency/429.
- Cache hit/miss/expired ratios.
- HTTP connection pool queue/concurrency.
- Retry/circuit/Bulkhead counters.
- Heap, thread/event-loop saturation.
- Validation failure vs unavailable rates.
- Per-cohort adoption.
- Trace exporter queue and dropped telemetry.

### 28.6. Do not use production tokens in load tests

Use a synthetic token corpus with token namespaces and test AS/JWKS. Never copy live tokens from logs/caches to replay.

## 29. Runbook: 401 Spike in Dual Mode

### 29.1. Classify before changing config

1. Inspect migration mode/policy version/cohort/route.
2. Identify classifier outcomes: legacy, opaque, unknown.
3. For JWT path: signature, issuer, audience, exp, kid/JWKS.
4. For opaque path: AS HTTP status, active result, caller auth, aud/exp/profile.
5. Distinguish dependency unavailable from authoritative invalid token.
6. Check Client issuance/refresh version and token class.
7. Compare rollout cohort against baseline and previous version.

### 29.2. Common signatures

~~~text
JWT signature failures up + JWKS unknown-kid:
  Possible signing key rotation/issuer misconfiguration.

Opaque AS caller HTTP 401:
  RS machine credential/configuration problem.

Opaque AS HTTP 200 active=false:
  Token inactive/revoked/wrong token context.

Unknown classifier outcome:
  Token namespace or Client migration mismatch.
~~~

### 29.3. Remediation

- Wrong key/issuer config: fix trusted configuration and verify canary.
- AS caller credential: rotate using secret-manager playbook.
- Active=false: inspect AS grant/revoke/client token flow using synthetic tests.
- Unknown namespace: validate AS prefix/route contract; do not add a permissive fallback.
- Expired legacy JWT: allow normal Client refresh/re-auth; don't extend acceptance arbitrarily.

### 29.4. Do not treat 401 rate alone as AS outage

Random invalid tokens can raise 401 while the AS is healthy. SLOs must separate invalid credential traffic from validation-unavailable server failures.

## 30. Runbook: 403 Spike After Scope/Policy Migration

### 30.1. Identify the layer

- Did the authentication path produce a valid principal?
- Does JWT vs opaque scope mapping share the same semantics?
- Are route matchers in the right order?
- Did AND/OR requirements change?
- Is method security enabled and going through Spring proxies?
- Did the tenant/owner data source change?
- Were Client registrations/granted scopes migrated?
- Is a cache holding an old policy mapping version?

### 30.2. Compare cohorts

If the JWT cohort passes while the opaque cohort is denied:
- Check AS scope response format.
- Check custom claim/scope conversion.
- Check missing-field policy.
- Check opaque profile version/audience.
- Check AS issuance grant vs Client request.
- Never union scopes from old JWTs with new opaque tokens.

### 30.3. Remediation

Roll forward the common mapping or fix AS grant migration; roll back policy only if security review confirms it is safe. Never change required scopes to authenticated or remove tenant checks to cut 403s.

### 30.4. Positive/negative verification

Tokens with sufficient scope from each path must pass the same policy. Tokens missing scope must deny; wrong tenant/owner must deny; zero side effects. Check error challenges if the contract requires distinguishing insufficient_scope.

## 31. Runbook: Opaque AS/JWKS Outage During Dual Validation

### 31.1. Never automatically fall back to the other path

An opaque token classified as opaque whose AS times out must not try JWT. A JWT classified as legacy whose JWKS is unavailable must not be introspected. Fallback can turn a credential of one namespace into a credential for another trust path.

### 31.2. When one path fails

- Identify affected cohorts.
- Keep fail closed for unverified tokens.
- Check AS/JWKS health, DNS, TLS, caller credentials, quotas.
- Check cache entries still within hard TTL and exp.
- Bound retries, circuit breakers, Bulkheads.
- If the remaining path serves a separate cohort, do not move Clients/tokens onto it without a migration contract.
- Consider maintenance/degraded responses instead of bypasses.

### 31.3. When both paths fail

No new tokens can be verified from either trust root. Only cached verified state still within freshness budget may be used per policy. Remaining requests fail closed; protect service capacity and recover dependencies.

### 31.4. After recovery

Test valid/invalid tokens on each path, revoke lag, unknown classifier, cache expiry, no cross-path fallback, policy version, and Client refresh. Do not open full traffic solely because the health endpoint returns 200.

## 32. Runbook: Signing Key Compromise or Token Leak

### 32.1. JWT signing key compromise

- Identify issuer/key ID/time window.
- AS rotates the signing key and stops signing with the compromised key.
- RS blocks the compromised key per emergency policy, accounting for impact across all tokens.
- Do not retain the old JWKS key for compatibility if compromised.
- Force affected Clients to re-auth/refresh per incident plan.
- Verify logs/telemetry contain no compact JWT strings.
- Verify all replicas updated key/deny policies.

### 32.2. Opaque token leak

- Identify token class/issuer/cohort; never print raw tokens in tickets.
- AS revokes the token or related session/grant.
- Check positive cache hard TTL and targeted invalidation if available.
- Inspect replay/access events via controlled audit.
- Assess Client refresh token leaks separately.
- Verify RS denial within the revoke budget across all replicas/regions.

### 32.3. RS introspection caller secret leak

Rotate/revoke the machine credential, restrict AS introspection caller permissions, and check AS logs and access scope. Do not confuse this with end-user token revocation.

### 32.4. Dual mode increases blast radius

Incident response must identify the exact affected validator path, issuer, cohort, and resources. If only one trust path is compromised, disable that path; never automatically route credentials to the other path.

## 33. Case Study 1: Malformed JWT Falls Back to Introspection

### 33.1. Context

An implementation tries the JWT verifier. If the verifier throws any exception, the code calls the opaque introspector for "compatibility":

~~~java
try {
    return jwtValidator.validate(token);
} catch (Exception invalidJwt) {
    return opaqueIntrospector.introspect(token);
}
~~~

### 33.2. Risks

- An invalid-signature JWT can be passed to another trust path.
- The opaque AS endpoint may not be designed to receive legacy malformed credentials.
- Error classification loses precision.
- Attackers can probe for namespace/parser differences.
- Opaque introspection QPS spikes as attackers send JWT-like garbage.
- If the AS has broad acceptance rules, token confusion can arise.

### 33.3. Fix

The classifier must route tokens by server-defined namespace before validation. Invalid JWT signature rejects; inactive opaque token/AS unavailable preserves the opaque outcome. Never fall back between validators.

### 33.4. Regression test

Send a JWT-shaped token with an invalid signature:
- JWT validator is called exactly once.
- Opaque introspector is not called.
- Response is invalid credential.
- Zero business side effects.
- Raw token does not appear in logs/traces.

**Lesson:** Compatibility must never create a backup verification path that alters the trust contract.

## 34. Case Study 2: Two Validators Union Scopes and Escalate Privileges

### 34.1. Context

A Client presents a new opaque token with only orders:read, while the application cached an old JWT principal in session/cache with the same subject. A developer merges authorities so "permissions aren't lost during transition."

~~~text
Legacy JWT principal:
  sub=user-42
  scope=orders:read orders:cancel

New opaque token:
  sub=user-42
  scope=orders:read

Bad merged principal:
  scope=orders:read orders:cancel
~~~

### 34.2. Why is this wrong?

Authorization must be bound to the **current credential**. Matching subjects do not mean identical tokens/grants. A new token with downgraded/revoked scope must never inherit cancel permission from an old token.

### 34.3. Fix

- Never merge Authentication/authorities across requests or token generations.
- Cache per token/trust context, never by subject.
- Clear old sessions/principals when migration policy requires.
- Refresh flows issue new tokens per AS grant.
- Shared policy reads scopes only from the verified principal of the current request.

### 34.4. Regression tests

T1 JWT has cancel, T2 opaque has read only, same subject:
- T1 cancel passes while still valid.
- T2 cancel denies 403.
- T2 never calls the JWT validator and never pulls the cached T1 principal.
- Concurrent requests do not share SecurityContext.

**Lesson:** Common principal normalization never means merging grants across credentials.

## 35. Case Study 3: Opaque Rollout Before the RS Is Ready

### 35.1. Context

AS enables opaque issuance for the mobile cohort, while some RS replicas lack introspection Client credentials or do not trust the right AS CA. Some requests return 503/401; others still use the JWT path.

### 35.2. Root cause

- AS issuance and RS acceptance rollouts were out of sync.
- Deployment config versions were inconsistent.
- Secret manager propagation/Pod restarts were incomplete.
- Canary checked only one replica and missed other regions.
- Readiness did not verify config version.

### 35.3. Fix

Deploy dual-capable RSs first; canary AS opaque issuance on a test cohort; confirm every replica/region has the right policy version, TLS trust, caller credentials, and strict validator. Only then open the cohort.

### 35.4. Rollback

Temporarily pause opaque issuance for the affected cohort if legacy trust remains safe; do not alter the token classifier to "unknown → JWT." Restore the last-known-good version and continue failing closed on unverified tokens.

**Lesson:** Rollout ordering is a security control, not merely release management.

## 36. Anti-Patterns in Dual Validation

| Anti-pattern | Consequence | Correct approach |
|---|---|---|
| Try JWT, on error introspect | Downgrade/token confusion | Classify one path then reject on failure |
| Try introspection, on error verify JWT | Trust fallback | No cross-path fallback |
| Client header selects validator | Attacker controls trust path | Server-defined namespace/route |
| Decode JWT without verifying signature | Fake principal | Full JWT verification |
| Opaque prefix treated as valid token | Forgery | AS introspection still mandatory |
| Two validators union scopes | Privilege escalation | One credential, one principal |
| Cache principal by sub | Borrowing authorities from another token | Per-token + trust context cache |
| Use JWT issuer as default opaque AS | Wrong trust root | Explicit issuer/AS mapping |
| active=true equals allow all | Missing aud/exp/type/scope | Strict profile + authorization |
| Valid JWT signature means unrevocable | Revoke lag ignored | Lifetime/denylist/introspection policy |
| Keep old JWT key forever for compatibility | Compromised key trust | Bounded key overlap/drain |
| Use JWKS TTL as token revoke TTL | Wrong semantics | Separate key cache and token state |
| Opaque cache shares JWT cache | Cross-path bleed | Namespaced caches |
| Cache key by Client ID | Scope/tenant bleed | Token-specific key |
| Cache hit skips exp | Expired token passes | Check hard TTL/exp on every hit |
| AS timeout returns fallback JWT principal | Authentication bypass | Fail closed |
| JWT JWKS timeout sends token to AS | Cross-path fallback | Validation unavailable |
| Opaque AS timeout returns 401 invalid_token | Wrong semantics/retry loop | Dependency error mapping |
| AS caller 401/403 mapped as user scope deny | Wrong trust boundary | RS–AS integration error |
| Missing scopes mapped to admin | Privilege escalation | No default grants |
| Prefix scope matching | Scope confusion | Exact authorities |
| Same sub from two issuers auto-merged | Identity collision | issuer + subject namespace |
| Client parses opaque token | Client coupling/credential exposure | Treat as opaque |
| Migration feature flag sent by Client | Policy manipulation | Trusted cohort registry |
| Dual mode with no sunset | Permanent attack surface | Explicit exit criteria |
| Retire JWT before drain | Client outage | Bounded drain and expiry |
| Keep JWT path after key compromise | Continued attacker access | Emergency disable |
| Rollback after opaque-only enables JWT arbitrarily | Reintroduces legacy trust | Fix forward or controlled maintenance |
| Unknown token namespace permitAll | Auth bypass | Reject unknown |
| Classifier relies solely on dots | Ambiguous routing | Contract-guaranteed namespace |
| Dual filters run without order tests | Wrong validator may win | Explicit resolver/provider dispatch |
| Separate chains missing catch-all deny | Route bypass | Ordered matchers + default deny |
| Telemetry logs token prefix | Credential correlation/leak | Safe enums only |
| Sampled traces used to measure adoption | Wrong KPI | Aggregate metrics |
| Not testing path call counts | Hidden fallback | Verify each validator invoked/not invoked |
| Not checking no side effects | Business mutation after deny | Domain/DB/event assertions |

## 37. Dual Validation and Migration Test Matrix

| Test case | Expected result |
|---|---|
| Valid legacy JWT namespace | JWT validator only |
| Valid opaque namespace | Opaque introspector only |
| Unknown token namespace | Reject; no validator call |
| Ambiguous namespace | Reject |
| JWT-looking malformed | JWT path rejects; no opaque fallback |
| JWT invalid signature | Reject; no opaque fallback |
| JWT alg none/unsupported | Reject |
| JWT wrong issuer | Reject |
| JWT wrong audience | Reject |
| JWT expired/future nbf | Reject |
| JWT wrong token class | Reject |
| JWT unknown kid/JWKS unavailable | Typed unavailable; no opaque fallback |
| Opaque prefix but active=false | Reject; no JWT fallback |
| Opaque active=true valid profile | Normalize principal |
| Opaque wrong audience | Reject |
| Opaque expired/missing required exp | Reject |
| Opaque malformed scope JSON | Reject profile |
| Opaque AS timeout/TLS/429/5xx | Unavailable; no JWT fallback |
| AS caller 401/403 | RS–AS integration error |
| JWT and opaque same common scopes | Same authorization decision |
| Same subject but different issuer | Namespaced identity |
| Same subject JWT has cancel, opaque read-only | Opaque cancel denied |
| Export read-only | Deny if AND(read,export) |
| Export export-only | Deny if AND(read,export) |
| Export read+export | Pass scope policy |
| Wrong tenant/owner | 403/404, no data |
| X-Token-Type header says opaque for JWT | Ignored/rejected |
| X-Tenant-ID says privileged tenant | No authority change |
| Prefix classifier collision | Startup/config contract fails |
| Oversized token | Reject before remote call |
| Random token spray | Bounded parsing/introspection |
| Opaque cache hit | No AS call if valid; still profile/domain checks |
| Opaque cache expired | Fresh AS validation |
| AS outage after cache TTL | Fail closed |
| JWT key rotation overlap | Only approved issuers/keys pass |
| Old JWT key retired | Old token rejected |
| Signing key compromised | Emergency legacy disable |
| Policy version changes | Cache invalidation/remap |
| Dual feature flag mismatch across replicas | Readiness/release gate detects |
| Opaque issuance before RS rollout | Release gate blocks |
| Mobile old Client refresh | Documented drain/sunset behavior |
| Client assumes JWT claims | Client compatibility test fails |
| Raw Bearer through Spring filter | Correct resolver/provider path |
| Unknown route/security chain | Default deny |
| Direct backend path | Same authz or trusted proxy guarantee |
| AS HTTP body capture | Canary leak test fails |
| JWT token in logs/traces | Canary leak test fails |
| Two concurrent users | No SecurityContext bleed |
| Denied mutation | No DB update/event |
| Opaque-only state with JWT token | Reject, no JWKS fetch |
| Post-sunset legacy traffic | Aggregate rejection metric/alert |
| Rollback after key compromise | Legacy path remains disabled |

### 37.1. Evidence required

Do not assert HTTP status alone. Require:
- Validator call counts/path outcomes.
- Normalized principal fields and source.
- Authorization decision/rule version.
- No fallback and no side effects.
- AS/JWKS request/response contract.
- Safe telemetry, no credential markers.
- Cache freshness and revocation behavior.

## 38. Checklist Before Enabling Dual Validation

### 38.1. Token classification and trust

- [ ] Server-defined, non-ambiguous token namespace or endpoint/route separation exists.
- [ ] Unknown/ambiguous tokens are rejected.
- [ ] Clients do not select validators via headers/queries.
- [ ] Each token takes only one validation path.
- [ ] Validation failure does not fall back to the other path.
- [ ] JWT alg/issuer/audience/kid/exp/nbf/typ are strict.
- [ ] Opaque AS caller auth/TLS/active/aud/exp/type are strict.
- [ ] AS/JWKS trust roots are versioned.
- [ ] Common principal is created only after verification.
- [ ] Subject is namespaced by issuer.
- [ ] No unioning of authorities across tokens.

### 38.2. Authorization and domain

- [ ] JWT and opaque scope mappings have contract/parity tests.
- [ ] Exact scope matching, explicit AND/OR.
- [ ] Default deny on unknown routes/methods.
- [ ] Tenant/object ownership checked at domain layer.
- [ ] Sender binding DPoP/mTLS checked on every request if applicable.
- [ ] Denied writes have zero side effects.
- [ ] 401/403/404/dependency errors distinguished properly.

### 38.3. Migration operations

- [ ] State machine has owner, phase, and sunset date.
- [ ] AS stops JWT issuance before draining/retiring legacy.
- [ ] Cohort selection relies on a trusted registry.
- [ ] Canary has synthetic tests and production guardrails.
- [ ] Opaque AS capacity and cache budgets are measured.
- [ ] Legacy JWT revoke/key retirement semantics are clear.
- [ ] Opaque positive TTL does not exceed exp/revoke lag.
- [ ] JWT JWKS cache is separate from opaque introspection cache.
- [ ] Secret rotation/rollback plans are rehearsed.
- [ ] Rollback does not re-enable compromised trust.
- [ ] Opaque-only exit criteria are approved.
- [ ] Legacy validator/code/keys have a removal owner.

### 38.4. Observability and release

- [ ] Metrics path/outcome/cohort are low-cardinality.
- [ ] 401 invalid is separated from AS/JWKS unavailable.
- [ ] No logging of JWT/opaque/refresh tokens or secrets.
- [ ] Traces do not capture Authorization/body/full claims.
- [ ] Synthetic canary leak tests pass through the entire telemetry pipeline.
- [ ] Raw Bearer integration tests verify dispatch/no fallback.
- [ ] Cache/revocation/chaos/load tests pass.
- [ ] Config versions are consistent across replicas.
- [ ] Runbooks for 401/403/outage/key compromise are reviewed.
- [ ] Security owner signs off on sunset and residual risk.
- [ ] Do not release if the unknown token path permits or falls back.

## 39. Self-Check Questions and Exercises

### 39.1. Theoretical questions

1. What problem does dual validation solve in a JWT-to-opaque token migration?
2. Why does dual mode need a sunset date?
3. How do JWT signature validation and opaque introspection differ?
4. Why is active=true insufficient to grant permission?
5. Why should you not try JWT and fall back to introspection?
6. Does a token format/prefix prove a credential is valid?
7. Why must Clients not choose the validator via request headers?
8. If a JWT-looking token has an invalid signature, which path must handle it?
9. What if an AS opaque token has a valid prefix but active=false?
10. How does issuer namespace relate to subject identity collision?
11. Why should scopes not be unioned between JWT and opaque principals?
12. Which fields does the common principal model need so trust context is not lost?
13. Can offline JWT validation detect immediate revocation?
14. How does JWKS key rotation differ from token revocation TTL?
15. Why must the opaque cache and JWKS cache use separate namespaces?
16. How do hard TTL and sliding TTL differ?
17. If the AS times out on the opaque path, may JWT be tried?
18. If JWKS times out on the JWT path, may introspection be tried?
19. When is hard cutover better than dual mode?
20. Is rolling back after a JWT signing key compromise safe?
21. Why does a token prefix classifier need a collision-free contract?
22. Why is structural JWT parsing only a routing hint?
23. How do you distinguish AS caller 401 from an end-user invalid token?
24. Why does common policy need exact scope matching?
25. Why does scope not replace tenant/object authorization?
26. Which metadata should Clients base opaque token refreshes on?
27. Why do Clients not decode opaque access tokens?
28. Why do mobile offline clients complicate the drain window?
29. Which data should migration adoption metrics use?
30. Why are sampled trace counts not an adoption KPI?
31. How do you test path dispatch via raw Bearer headers?
32. Why must unknown tokens be rejected before remote calls?
33. When can separate SecurityFilterChains be used?
34. What is the security risk of two chains lacking a catch-all deny?
35. Can a cache hit skip DPoP proof verification?
36. Why is issuer + subject better than subject alone?
37. When does removing an old JWKS key have a large blast radius?
38. What do opaque-only exit criteria include?
39. When must the legacy JWT path be emergency-disabled?
40. What must a migration release test prove beyond HTTP status?

### 39.2. Exercise 1 — designing a token classifier

The AS guarantees:
- Legacy JWTs are compact JWS.
- New opaque tokens always have prefix ot1_.
- No opaque token starts with prefix ot1_ and is also a legacy JWT.

Write a classifier with size limits and an UNKNOWN state. Design tests for valid JWT shape, invalid signature, inactive opaque, unknown, ambiguous, oversized, and no fallback. Explain why prefix/structure only perform routing.

### 39.3. Exercise 2 — common authorization parity

Two verified principals:
~~~text
JWT:
  issuer=legacy-issuer
  subject=user-42
  scopes=orders:read orders:cancel
  tenant=alpha

Opaque:
  issuer=primary-as
  subject=user-42
  scopes=orders:read
  tenant=alpha
~~~

Design tests proving GET read is allowed under both; POST cancel is allowed only with the JWT credential while legacy remains valid; opaque token does not inherit cancel. Explain why the same subject must not union grants.

### 39.4. Exercise 3 — migration state machine

Propose phases/states, owners, entry/exit criteria, canary cohort, sunset date, and rollback rules. Handle the scenario of a mobile Client offline for 30 days while legacy JWT max lifetime is 15 minutes and refresh sessions remain active; distinguish access token drain from refresh/session migration.

### 39.5. Exercise 4 — AS outage and no fallback

An opaque token is routed opaque by the classifier; AS times out at 800ms. Write tests proving:
- Opaque introspector is called the exact number of times per retry policy.
- JWT validator is never called.
- No principal/no domain side effects.
- Typed validation unavailable.
- Cache entries past hard TTL are not extended.
- API error response matches the application contract.

### 39.6. Exercise 5 — rollout key rotation

Legacy JWT signing key K1 is about to retire, and K2 has been issued. Build a timeline for JWKS overlap, AS stop-signing K1, RS trusting K1/K2, draining K1-signed JWTs, and removing K1. State emergency behavior if K1 is compromised before sunset and how to measure the affected cohort without logging tokens.

### 39.7. Exercise 6 — rollout dashboard

Propose a dashboard for opaque share, legacy JWT share, unknown classifier, JWT invalid signature, opaque active=false, AS unavailable, common scope denial, policy version, AS QPS/cache hit, and revoke lag. Explain denominators and cardinality.

### 39.8. Exercise 7 — rollback decision

The opaque path fails after 70% of Clients migrated. Legacy JWT keys remain trusted, uncompromised, with 5 days left in the drain window. Build a safe rollback for the failing cohort. Then change the condition: key K1 is compromised. Explain why the same rollback is no longer allowed.

### 39.9. Exercise 8 — opaque-only retirement

Write an exit checklist to remove the JWT verifier, JWKS trust, key cache, old Client docs, alerts, and dependencies. Test that the legacy JWT namespace is rejected with no fallback. Explain how to verify whether other JWKS consumers remain before deleting a shared trust anchor.

## 40. Conclusion and References

**Dual validation** enables gradual migration from JWT to opaque tokens without forcing all Clients to switch simultaneously. It is safe when the two validation paths have independent trust contracts, a server-defined classifier selects exactly one path, both construct a normalized principal only after verification, and a shared authorization policy enforces the same audience/scope/tenant/ownership rules. **No fallback between validators, no unioning scopes, and no extending caches past expiration/revocation budgets.**

Migration must progress through inventory, staging, dual-capable RSs, canary cohorts, opaque preferred, legacy drain, and opaque-only retirement. Observe path-specific metrics, test raw Bearer dispatch/no fallback, protect telemetry, maintain a rollback that never re-enables compromised trust, and enforce a concrete sunset date.

### References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Client, access token, scope, and grants.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer header, invalid_token, and insufficient_scope.
- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519): JWT claims and token structure.
- [RFC 7515 — JSON Web Signature](https://www.rfc-editor.org/rfc/rfc7515): JWS signing and compact serialization.
- [RFC 7517 — JSON Web Key](https://www.rfc-editor.org/rfc/rfc7517): JWK/JWKS key representation.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active state and introspection metadata.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation endpoint and propagation implications.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource audience restrictions.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS caller auth and certificate-bound tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP sender constraint and replay protection.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth security guidance.
- [Spring Security — Servlet OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): JWT validation.
- [Spring Security — Servlet OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): opaque token introspection.
- [Spring Security — Reactive Resource Server JWT](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/jwt.html): WebFlux JWT validation.
- [Spring Security — Reactive Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): WebFlux introspection.
- [Spring Security — Multiple HttpSecurity Instances](https://docs.spring.io/spring-security/reference/servlet/configuration/java.html): ordered filter chains and matchers.
- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/): trace/span design.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): distributed trace propagation.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): deny by default and least privilege.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): credential storage and rotation.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): object-level authorization risks.

**Version and scope note:** The classifier, normalized principal, and migration config examples are educational models; API composition for AuthenticationManagerResolver/providers/FilterChains depends on the Spring Security version and Servlet/WebFlux stack. Token prefixes should only be used if the AS contract guarantees a collision-free namespace. TTL/drain window numbers are not defaults; they must be derived from actual token lifetimes, refresh behavior, revocation guarantees, and SLOs. This content was written at **STEP 4**; specialist Content QA/refactoring belongs to STEP 6 and has not yet been performed.
