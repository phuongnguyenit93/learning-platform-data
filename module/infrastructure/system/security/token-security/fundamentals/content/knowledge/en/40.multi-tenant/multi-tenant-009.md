# Tenant-Aware Cache Validation in Token Security Systems

## 1. Why Must Caches Be Tenant-Aware?

In a multi-tenant system, multiple organizations share a single platform and may call a common API. For example, Tenant A and Tenant B both access the Orders API, yet their data, users, permissions, configurations, and security policies must remain isolated. A valid access token for a user in Tenant A must not become a credential to access Tenant B's data simply because both tenants share the same issuer, client, or endpoint.

Caching reduces latency when validating tokens, looking up memberships, loading policies, and computing access permissions. However, if a cache does not bind entries to a **verified tenant**, a valid result for Tenant A can be reused for Tenant B. This is a form of *cross-tenant cache confusion* that can lead to data leaks or privilege escalation.

For instance, an application stores the decision `user-123 has permission orders:read` under a cache key consisting solely of `user-123`. A user shares the same internal identifier across Tenant A and Tenant B, or the same service account is used across multiple tenants. If a cache hit does not verify the tenant, the API may apply one tenant's permissions to another.

This lesson focuses on **tenant-aware cache validation** across the token lifecycle: resolving the tenant from a trusted source, validating tokens and tenant binding, designing cache keys, caching JWTs/JWKS/introspection results, caching permissions, invalidation, and testing against cross-tenant access.

## 2. Concepts to Distinguish

| Concept | Meaning | Example |
| --- | --- | --- |
| **Tenant** | Organizational/customer and data boundary in the system | `tenant-01` |
| **Tenant context** | The tenant identified and verified for the current request | `tenantId=tenant-01` |
| **Tenant claim** | Claim in a token representing the associated tenant or organization, per the issuer contract | `tid=tenant-01` |
| **Subject** | Principal represented by the token | `sub=user-123` |
| **Client/workload** | Application or service that requested the token | `client_id=orders-service` |
| **Issuer** | Authorization Server issuing the token | `iss=https://auth.example.test` |
| **Audience** | Resource/API permitted to receive the token | `aud=api://orders` |
| **Scope/permission** | Operation type or granted permission | `orders:read` |
| **Membership** | Which tenant a user/service belongs to and the status of that relationship | Alice is a member of Tenant A |
| **Policy version** | Policy version used to make access decisions | `policyVersion=42` |

Never conflate `sub`, `client_id`, and `tenant_id`. `sub` answers whom the token represents; `client_id` identifies the OAuth client; tenant claims or tenant bindings identify the organizational context per system contract. One person can belong to multiple tenants, one workload can be authorized for several tenants, and one API can serve multiple tenants.

**A tenant context does not become authentication proof merely by appearing in a URL, hostname, or header.** It must be resolved via trusted routing configuration and bound to a verified token, membership, and policy.

## 3. Workflow for Resolving Tenants and Validating Tokens

### 3.1. Where Does the Tenant Come From?

Systems typically receive tenant hints from one of these sources:

- **Subdomain/custom domain:** `tenant-a.api.example.test`, or a verified custom domain mapped to a canonical tenant.
- **Path:** `/tenants/tenant-a/orders`; the path value is an input requiring membership and permission verification.
- **Header:** `X-Tenant-ID`; this is client-sent data, not inherently trustworthy.
- **Access token claim:** e.g., custom claims `tid`, `tenant_id`, or an issuer-defined organization structure.
- **Service/workload configuration:** a service account assigned a tenant or set of tenants in administrator-controlled policy.

Use a resolver to map inputs to a **canonical tenant ID** within the system. If domain, path, and token all supply a tenant, check that they are consistent. On conflict, reject the request or require re-authentication per the designed flow; never pick whichever source is "most convenient".

Example request:

```http
GET /orders/42 HTTP/1.1
Host: tenant-a.api.example.test
Authorization: Bearer <access-token>
X-Tenant-ID: tenant-a
```

`Host` and `X-Tenant-ID` are merely routing signals. The gateway/backend must verify that the host is configured, strip forged tenant headers from untrusted proxies, and match the tenant against claims/membership per policy. If the app allows users to switch tenants, the switching action must verify that they are genuinely members and permitted to access the target tenant.

### 3.2. Verification Order

A conceptual sequence:

1. **Normalize route/host:** resolve the tenant from a configured domain/path, validating proxy and header forwarding.
2. **Validate the token:** verify the JWT signature using keys from a trusted issuer or introspect an opaque token; check algorithm, `iss`, `exp`, `nbf`, and token type.
3. **Check audience:** the token must target the current API/resource.
4. **Check tenant binding:** the tenant in the token, issuer-to-tenant mapping, or verified membership relation must match the request's tenant context.
5. **Check subject/client:** the subject or workload must remain active and hold a valid relationship with the tenant.
6. **Check scopes and permissions:** scope is only part of the decision; verify permissions, roles, resource ownership, and tenant boundaries.
7. **Check sender constraints:** if the token is mTLS/DPoP-bound, verify proof of key possession as required.
8. **Only after the necessary checks may authorization decision caches be read/written** using a cache key containing the tenant and appropriate policy version.

Never use a cache hit to bypass tenant resolution. Cryptographic or introspection results may be cached, yet they must still be matched against the current request's tenant context.

### 3.3. Illustrative Token

A JWT access token may carry a tenant claim depending on the profile and issuer contract:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "api://orders",
  "client_id": "web-portal",
  "tid": "tenant-01",
  "scope": "orders:read",
  "iat": 1795000000,
  "exp": 1795000600
}
```

`tid` in the example is a **custom claim**, not a mandatory standard claim across all JWT/OAuth providers. Some systems use `tenant_id`, object-shaped claims, or dedicated issuers per tenant. Resource servers must follow the agreed contract; never guess claim names or treat a token missing `tid` as a cross-tenant wildcard token.

If the AS issues a dedicated issuer per tenant, the tenant can be identified from a configured issuer mapping. If the AS uses a shared issuer, a verified claim or binding mechanism is required to distinguish tenants. Either way, verify issuer, audience, and permissions.

## 4. Distinguishing Related Cache Types

In a multi-tenant request, several distinct caches exist. They should not share a single key format or TTL:

| Cache | Contents | Primary Key Scope |
| --- | --- | --- |
| **JWKS/public-key cache** | Issuer public keys and key metadata | Issuer + JWKS URI/key ID per trust contract |
| **Introspection cache** | `active` status, scopes, audiences, token metadata | Issuer/AS + token fingerprint; store verified tenant binding if present |
| **Access-token cache** | Access tokens used by OAuth clients to call resources | Issuer + client/principal + audience + scope + tenant/security context + binding |
| **Tenant configuration cache** | Domain mappings, tenant status, feature/security configuration | Canonical tenant ID + config version |
| **Membership cache** | Subject/workload relation to tenant, member status | Tenant ID + issuer + subject/client + membership version |
| **Authorization decision cache** | Allow/deny decision for an action on a resource | Tenant + subject + actor/client + action + resource + policy version |
| **Revocation/denylist cache** | Revoked or blocked status of a token/credential | Issuer + token identifier/fingerprint or credential ID |

For example, a JWKS cache can be shared across multiple tenants if they genuinely share the same issuer/key set and trust policy allows it. Yet Alice's membership result in Tenant A cannot be shared with Tenant B. Conversely, if each tenant has its own issuer or JWKS URI, key caches must also partition by issuer/URI; never use issuer A's keys to verify issuer B's tokens.

**A cache is not a neutral data zone.** For every cache, define who creates entries, conditions for reading an entry, the value's tenant binding, lifetime, and invalidation rules.

## 5. Designing Cache Keys Without Cross-Tenant Leakage

### 5.1. Cache Keys Must Contain the Verified Tenant

Example key for an authorization decision:

```text
AuthorizationDecisionKey = (
  canonicalTenantId,
  issuer,
  subject,
  actorOrClientId,
  action,
  resourceType,
  resourceId,
  normalizedScopeSet,
  membershipVersion,
  policyVersion
)
```

Key for an access token:

```text
AccessTokenKey = (
  authorizationServer,
  clientId,
  credentialVersion,
  grantType,
  canonicalTenantId,
  resourceOrAudience,
  normalizedScopeSet,
  tokenBindingKeyId
)
```

Fields may vary by system, but they must preserve every factor that alters effective permissions. Specifically:

- Use the **canonical tenant ID** from a verified resolver, never raw header strings.
- Distinguish issuer and subject: the same `sub=user-123` from two different issuers is not necessarily the same principal.
- Separate client/workload and subject if decisions depend on both.
- Include audience/resource and scope so one API's token is not reused for another API.
- Include membership/policy versions or an invalidation version so permission changes invalidate old cache entries.
- Include key/certificate IDs when tokens are sender-constrained.
- Canonicalize scope sets deterministically without expanding permissions.

### 5.2. Example Bug: Caching Solely by User ID

```java
// Wrong: tenant is missing from the key.
String key = "permission:" + subjectId;
PermissionDecision decision = cache.get(key);
```

If `user-123` is a member of two tenants, a decision from Tenant A can be served when a request arrives for Tenant B.

A proper design binds tenant and policy:

```java
// Pseudocode: tenantId must be the verified canonical ID.
String key = String.join(":",
    "permission",
    tenantContext.canonicalId(),
    verifiedPrincipal.issuer(),
    verifiedPrincipal.subject(),
    action,
    resourceType,
    resourceId,
    policyVersion
);
PermissionDecision decision = cache.get(key);
```

Merely adding the tenant to the key is insufficient if `tenantContext` comes directly from an untrusted header. The mandatory order is **resolve + verify tenant context first, then use it to build the key**. Cached values should also store `tenantId`, `policyVersion`, and creation timestamp; on cache hit, verify they match the current request.

### 5.3. Never Use Raw Bearer Tokens as Cache Keys or Logs

For introspection caches, use a one-way fingerprint of the token, such as HMAC-SHA-256 with a protected internal key, rather than putting raw tokens into keys or logs. HMAC fingerprints reduce the risk of leaking tokens through observability tools or cache UIs. Cached values must store issuer/AS, status, audience, scope, expiry, and tenant binding per contract.

Never treat a fingerprint as a new token or independent authentication proof. It is solely an entry lookup key; the token must still be verified under the right mechanism and context.

## 6. Tenant Validation with JWTs and Opaque Tokens

### 6.1. JWT Access Tokens

With JWTs, the API can verify signatures offline via JWKS, then validate claims. A tenant-aware flow should:

- Select the issuer from an established allowlist or trust configuration; never fetch arbitrary JWKS URLs from unverified claims.
- Verify algorithm/signature, `iss`, `aud`, `exp`, `nbf`, and token type/profile.
- Read the tenant claim from the token **after the signature is verified**; match it against the canonical tenant context.
- Check membership/tenant status and scopes/permissions.
- If a single issuer issues tokens for multiple tenants, require an unambiguous tenant claim/binding; never treat a shared issuer as proof that a user belongs to every tenant.

A JWT with `tid=tenant-A` routed to Tenant B must be rejected, even if its signature is valid and it is unexpired. Likewise, a token lacking a tenant claim must not default to any tenant unless the issuer contract defines an explicit alternative resolution mechanism.

### 6.2. Opaque Access Tokens and Introspection

Opaque tokens do not allow the API to read tenant claims directly from the token string. The resource server calls the introspection endpoint (RFC 7662) to obtain `active`, scopes, audiences, and AS-published metadata. The API then validates tenant binding using the introspection result and tenant resolver.

If introspection returns only `active=true` without a tenant claim, membership, or equivalent tenant verification mechanism, **you cannot infer the token belongs to the current tenant**. Establish an AS contract or look up membership from a trusted source before allowing access.

Introspection caches should key by AS/issuer and token fingerprint; cached values can store the verified tenant binding. When the same token is sent in a request for another tenant, never let a cached `active=true` skip the tenant check.

### 6.3. Dedicated Issuer per Tenant vs. Shared Issuer

| Model | How Tenant Is Determined | What to Check |
| --- | --- | --- |
| Dedicated issuer per tenant | Map canonical issuer → tenant from trust configuration | Issuer in allowlist, right key set, audience, and tenant status |
| Shared issuer, token has tenant claim | Signed tenant claim in access token | Valid claim schema, tenant exists/active, request context matches |
| Shared issuer, membership looked up separately | Subject + issuer look up membership in resolved tenant | Active membership, role/permission, and policy version |
| Multi-tenant workload | Workload identity + list of authorized tenants | Request tenant is in workload's allowlist/authorization; never take arbitrary client tenant |

Never derive a tenant from an issuer hostname via string splitting or spoofable heuristics. Use governed, versioned mappings.

## 7. Caching Memberships and Authorization Decisions

### 7.1. Membership Does Not Equal Permission

A user may be a member of Tenant A yet only be permitted to read reports, not view orders. Membership answers "does the principal belong to this tenant and remain active?"; an authorization decision answers "is the principal allowed to perform this action on this resource?".

Accordingly, separate:

- **Tenant membership cache:** principal, tenant, member status, base roles, and membership version.
- **Permission/decision cache:** principal, actor, action, resource, tenant, policy version, and allow/deny outcome.
- **Resource ownership cache (if used):** mapping of resource to tenant; never infer ownership from ID alone.

A decision cache key containing only `(tenant, subject, action)` can still miss `resourceId` or resource version if permissions depend on individual records. For example, Alice may read Order 42 but not Order 99; caching broadly by action `orders:read` grants overly wide access.

### 7.2. Decision Example

Suppose Alice belongs to Tenant A and Tenant B:

- Tenant A: Alice has `orders:read` on Order 42.
- Tenant B: Alice only has `reports:read`.
- Request 1 reads Order 42 in Tenant A: policy allows.
- Request 2 reads Order 42 in Tenant B: must check Tenant B membership, resource ownership, and policy; Tenant A's result must not be reused.

Decision cache keys must minimally distinguish the two tenants and the resource:

```text
(tenant-A, issuer-X, alice, orders:read, order-42, policy-v7) -> ALLOW
(tenant-B, issuer-X, alice, orders:read, order-42, policy-v3) -> DENY
```

Do not cache `ALLOW` for long when permissions can change rapidly. Negative `DENY` decisions also need sensible TTLs and invalidation: if a user was just granted permission, a stale deny cache should not lock them out unnecessarily long.

## 8. TTL, Stale Data, and Per-Tenant Invalidation

Cache expiration should be bounded by data sources and revocation requirements. An entry should only be used until the earliest of the relevant boundaries:

```text
usableUntil = min(
    tokenExpiry,
    introspectionFreshUntil,
    membershipFreshUntil,
    policyFreshUntil,
    tenantConfigFreshUntil
)
```

This is a mental model; not every cache entry has all of these boundaries. A cache storing only JWKS follows key metadata lifetimes and refresh policies; an authorization decision cache must account for membership, policy, and resource state.

Events requiring invalidation or version bumps:

| Event | Caches to Review |
| --- | --- |
| Tenant locked, deleted, or status changed | Tenant configuration, membership, authorization decisions, token acceptance policy |
| User removed/locked from tenant | Subject's membership and decisions within that tenant |
| User role/permission changed | Membership/role and authorization decisions |
| Resource transferred across tenants or owner changed | Resource ownership and related decisions |
| Policy updated | Decision cache by policy version |
| Client secret/private key/certificate rotated or revoked | Credential state, token acquisition cache, trust/binding state |
| Token revoked or replay detected | Introspection/revocation cache and access-token cache per token |
| Issuer rotated signing keys/JWKS | JWKS cache and token verification state per policy |
| Tenant domain transferred/changed | Domain-to-tenant mapping cache and route resolver |

**Offline JWT validation may not detect revocation immediately.** If a tenant is suspended or a user's membership is removed, resource servers need sufficiently fresh status/membership/policy checks, introspection/denylists where required, or short-lived access tokens. Never let an allow cache outlive the organization's acceptable revocation window.

When invalidation messages are lost, rely on maximum TTLs and version checks as a fallback. For critical data, verify the current policy version or membership version from a high-trust source before sensitive operations.

## 9. Multi-Tenancy and Distributed Caches

A Redis instance or distributed cache may be shared across multiple services or tenants. Design for:

1. **Namespacing:** prefix keys with environment and canonical tenant ID, e.g., `prod:authz:tenant-01:...`.
2. **ACLs:** workloads may access only required namespaces/key patterns; never let a tenant choose arbitrary keys or read another namespace.
3. **Encryption:** protect sensitive data in transit and at rest; manage encryption keys and rotation.
4. **Data minimization:** cache minimal claims; avoid storing raw tokens, PII, or unnecessary business data.
5. **Tenant binding inside values:** store tenant ID, issuer, version, and expiry to re-verify on hit.
6. **Eviction/invalidation:** support deleting or bumping versions per tenant without wiping other tenants' entries.
7. **Concurrency:** use single-flight/locking per full cache key, not a global lock across all tenants or solely by subject.
8. **Observability:** log canonical/sanitized tenant IDs, cache hit/miss, and decision codes; never log tokens.

Namespacing only aids partitioning—it does not replace authorization. If a service has permission to read every Redis key, a code bug can still access another tenant's entry. Both ACL/network isolation and application-level tenant binding checks are necessary.

Never use cache keys supplied directly by clients. If a key contains an unverified tenant header, an attacker can steer lookups into another tenant's namespace or flood the cache with junk keys causing cache exhaustion (*cache pollution*).

## 10. Preventing Cache Poisoning, Tenant Confusion, and Enumeration

### 10.1. Cache Poisoning

An attacker sends non-existent tenant IDs or unnormalized tenant aliases to spawn junk entries, or abuses host/header forwarding to misroute domains. Mitigations:

- Cache only after the tenant resolver confirms the tenant exists and is in an allowed state.
- Canonicalize domains/IDs under a single rule; handle Unicode/IDN, letter casing, trailing dots, ports, and percent-encoding.
- Never trust `X-Forwarded-Host` from proxies outside an allowlist.
- Bound cache size, number of tenant keys per principal, TTLs, and context creation rates.
- Use allowlists for issuers, resources/audiences, and tenant routing.

### 10.2. Cross-Tenant Cache Confusion

Scenario: the API caches `ALLOW` by `sub` and scope; Alice has permission in Tenant A. An attacker switches the `X-Tenant-ID` header to Tenant B, causing the API to reuse the cached `ALLOW`. The solution is resolving and verifying the tenant before lookup, including tenant/resource/policy version in the key, and validating binding in the value on cache hit.

### 10.3. Tenant Enumeration

Overly distinct error messages between "tenant does not exist", "tenant is locked", and "user is not a member" let attackers enumerate customer lists. Use appropriate response/error normalization and rate limiting; internal logs can retain detailed reason codes for investigation. Never expose tokens, memberships, or other tenants' data in error responses.

### 10.4. Cache Stampede and Denial of Service

When a large tenant's cache entries expire simultaneously, many requests may hammer the AS or membership service at once. Use per-full-key single-flight, jitter, timeouts, bounded concurrency, backoff, and rate limiting. Avoid a single global lock affecting all tenants, and prevent one tenant from monopolizing cache capacity.

## 11. Tenant-Aware Validation Pseudocode

The Java snippet below illustrates the processing order; interfaces are hypothetical components, not APIs of a specific library:

```java
TenantContext tenant = tenantResolver.resolveAndVerify(request);
// Returns only a canonical ID from trusted host/path/config.

VerifiedToken token = tokenVerifier.verify(
    request.bearerToken(),
    trustedIssuers,
    expectedAudience
);

if (!token.isValidAt(clock.instant())) {
    throw new InvalidTokenException();
}

if (!tenantBinding.matches(token, tenant)) {
    throw new InvalidTenantContextException();
}

VerifiedPrincipal principal = principalMapper.from(token);

MembershipKey membershipKey = new MembershipKey(
    tenant.canonicalId(),
    token.issuer(),
    principal.subject()
);

Membership membership = membershipCache.getOrLoad(
    membershipKey,
    membershipService::loadAndVerify
);

if (!membership.isActive()) {
    throw new AccessDeniedException();
}

AuthorizationKey decisionKey = new AuthorizationKey(
    tenant.canonicalId(),
    token.issuer(),
    principal.subject(),
    principal.actor(),
    request.action(),
    request.resourceType(),
    request.resourceId(),
    policyVersion.current(tenant)
);

Decision decision = authorizationCache.getOrLoad(
    decisionKey,
    () -> policyEngine.evaluate(tenant, principal, request)
);

if (!decision.allowed()) {
    throw new AccessDeniedException();
}

return businessService.execute(tenant, principal, request);
```

Key points:

- `tenantResolver` verifies and returns a canonical tenant context; it never returns raw headers.
- `tokenVerifier` validates the token before reading claims.
- `tenantBinding` matches the token against the tenant context per the issuer contract.
- Membership cache and authorization cache use separate keys that include the tenant.
- `policyVersion` prevents stale decisions after policy updates.
- `businessService` receives the verified tenant context and must apply tenant filters when querying data.

If tokens lack a tenant claim because the system uses dedicated issuers per tenant or membership lookups, `tenantBinding` must implement that exact model. Never synthesize fake claims or default the tenant from `sub`.

## 12. HTTP Responses and Authorization Boundaries

Common cases:

| Situation | Typical Response | Explanation |
| --- | --- | --- |
| Missing token, bad signature, expired, wrong issuer/audience | `401 Unauthorized` | Credential not accepted |
| Valid token, yet tenant context conflicts with tenant binding | Usually rejected as `403` or auth error per contract | Cannot carry a token over to another tenant |
| Subject no longer holds membership in tenant | `403 Forbidden` or generic response per policy | Identity may be valid but lacks tenant permissions |
| Insufficient scope | `403 Forbidden` (`insufficient_scope` when appropriate) | Token not granted permission for the operation |
| Tenant suspended/locked | Generic response per policy, usually denied | Avoid leaking tenant status to unauthorized callers |
| Resource belongs to another tenant | Deny and avoid revealing resource existence | Prevent guessable IDs from crossing the tenant boundary |

There is no single mandatory status code for every tenant binding design. What matters is keeping the contract consistent, avoiding sensitive disclosures, and never letting a cache hit alter the authorization outcome.

## 13. Test Scenarios for Tenant-Aware Cache Validation

| Test | Condition | Expected Result |
| --- | --- | --- |
| T1 | Token `tid=tenant-A`, request Tenant A | Allowed to proceed if issuer, audience, membership, and permissions pass |
| T2 | Token `tid=tenant-A`, request Tenant B | Rejected due to tenant mismatch |
| T3 | Same `sub=user-123` in two tenants with different permissions | Cache entries partitioned by tenant; no permission leakage |
| T4 | Same client ID with Ledger and Orders audiences | Token cache partitioned by audience/resource |
| T5 | Same issuer, two colliding subject strings for principals in different tenants | No cross-use of membership/decisions |
| T6 | Client-spoofed `X-Tenant-ID` header | Resolver verifies or rejects; header never creates tenant context on its own |
| T7 | Host tenant alias not in allowlist | No cache entry created and no misrouting |
| T8 | Valid JWT signature with wrong audience | Resource server rejects |
| T9 | Opaque token introspection `active=true` without verified tenant binding | Tenant not inferred; requires trusted contract/lookup |
| T10 | Tenant locked after allow entry was cached | Invalidation/version/TTL retires stale decision within SLA |
| T11 | User removed from tenant | Membership/decision cache invalidated or expires within bounds |
| T12 | Policy version incremented | Cached decisions with old version are not used |
| T13 | Resource moved from Tenant A to Tenant B | Ownership cache and authorization decisions updated |
| T14 | Issuer A JWKS key rotation | Keys cached/refreshed for right issuer; never uses issuer B's key set |
| T15 | mTLS/DPoP token bound to key A used with key B | Request rejected |
| T16 | Concurrent requests causing cache miss for one tenant | Per-key single-flight prevents cluster-wide stampede |
| T17 | Attacker sends floods of random tenant IDs | Rate limits/size limits prevent cache pollution and tenant enumeration |
| T18 | Distributed cache returns a value whose tenant ID differs from key | Application detects binding mismatch and rejects |
| T19 | Tenant A has `ALLOW`, Tenant B has `DENY` for same subject/resource/action | B still yields DENY; A's ALLOW is not reused |
| T20 | Stale introspection result `active=true` after token revocation | Cache freshness/revocation policy bounds the acceptance window |

Run tests with both JWT and opaque tokens, shared issuers and per-tenant issuers, multi-tenant users, multi-tenant workloads, suspended tenants, and direct backend requests bypassing the Gateway. Inspect logs and cache dashboards to confirm no bearer tokens or cross-tenant data are exposed.

## 14. Key Takeaways and References

**Tenant-aware cache validation is part of the authorization boundary.** Tenants must be resolved from verified sources; tokens must match issuer, audience, lifetime, and tenant binding; memberships and permissions must be checked per specific tenant/resource. Any cache capable of influencing security decisions needs keys/values bound to canonical tenant, issuer/principal, audience/scope, and appropriate policy version. When tenants, memberships, credentials, or policies change, caches must be invalidated or expire within the accepted window.

Never use a cache key based solely on `sub`, `client_id`, or scope; never trust client-sent tenant headers; never use a token valid in Tenant A for Tenant B; and never let a stale allow cache bypass permission revocation.

Standards and guidelines to consult:

- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519): `iss`, `sub`, `aud`, `exp` claims and JWT structure.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): verifying issuer/audience and avoiding token context confusion.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile and resource server validation.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active` status and opaque token metadata.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer token transport and error handling.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): binding tokens to certificates.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens and replay reduction.
- [OWASP Multi-Tenant Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html): tenant isolation practices and multi-tenant access controls.
