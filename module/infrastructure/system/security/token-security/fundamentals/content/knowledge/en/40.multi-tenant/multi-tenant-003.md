# Tenant Resolution from Issuer and Audience

## Objectives

In a **multi-tenant** system, a single API can serve multiple organizations (tenants) while maintaining authentication, authorization, and data boundaries between them. After this lesson, you will be able to:

- Explain the roles of two JWT claims: **issuer** (`iss`) and **audience** (`aud`), and why neither claim alone always determines the tenant.
- Design issuer/audience-to-tenant mapping policies for OAuth 2.0/OIDC access tokens.
- Distinguish **selecting a validation configuration** using untrusted hints from **establishing a verified tenant** after token validation.
- Identify flaws that lead to accepting tokens for the wrong tenant, wrong API, wrong token type, or wrong issuer.
- Apply a consistent tenant context from authentication through data queries and testing.

This lesson belongs to module `SECURITY_TOKEN_SECURITY_FUNDAMENTALS`: beyond JWTs, the principles of access tokens, opaque tokens, claims, scopes, audiences, revocation, and theft/replay protection still apply in multi-tenant deployments.

## 1. The Problem: The API Needs to Know Which Tenant a Token Belongs To

Suppose the `orders-api` service serves two companies, **Acme** and **Beta**:

- `acme.example.com` and `beta.example.com` route requests to the same API cluster.
- Each company has its own users, permissions, orders, and configurations.
- The API receives `Authorization: Bearer <access_token>` and must determine **which tenant is permitted to use that token** before accessing data.

These questions must be resolved independently:

1. **Who issued the token?** — Claim `iss`.
2. **Which receiving service was the token issued for?** — Claim `aud`.
3. **Which tenant is the token bound to?** — May be inferred from issuer/audience configuration or require an additional verified tenant claim.
4. **Does the subject have permission to perform the action in that tenant?** — Check scopes, roles, membership relations, and data policies.

A token with a valid signature is insufficient to grant access to tenant data. The token must also match the **issuer**, **intended service**, **tenant**, and **operation permissions**.

## 2. Understanding `iss` and `aud` Precisely

Illustrative JWT payload example (claims portion only, not a complete token):

~~~json
{
  "iss": "https://login.example.test/realms/acme",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "iat": 1893456000,
  "exp": 1893459600
}
~~~

| Claim | Meaning | What Must **Not** Be Inferred |
| --- | --- | --- |
| `iss` (issuer) | Identifier of the authority responsible for signing/issuing the token; usually an exact URL/URI | Not equal to tenant ID by default; the same issuer can serve multiple tenants |
| `aud` (audience) | One or more identifiers of the token's intended recipient; the API must see an audience it accepts | Not the user, tenant, or calling client by default |
| `sub` (subject) | Subject identifier within the issuer's context | Not guaranteed unique across issuers; does not replace tenant |
| `scope` / `roles` | Granted permissions or scopes per the issuing system's semantics | Does not replace checking `aud`, tenant, or record-level permissions |
| `tid` / `tenant_id` | Specialized claim some providers use to denote a tenant | Not present in all providers and **only trustworthy after token validation** |
| `azp` / `client_id` | May describe the authorized party or client in certain profiles | Not a substitute for the resource server's `aud` |

Notes:

- According to the JWT specification, `aud` can be a **string** or an **array of strings**; JWT libraries should normalize it to a set for matching.
- Match `iss` by its **exact registered value**. Never use `startsWith` like `https://login.example.test/` or construct URLs from untrusted values.
- Payload claims can be read and altered by anyone before signing/verification. **Being able to read a claim does not make it trustworthy.**
- A valid signature proves the token was signed by an accepted key, but you must still verify that **the key belongs to the trusted issuer**.

### ID Tokens Differ from Access Tokens

In OIDC, an **ID token** is primarily targeted at the client application (the audience is typically the client ID) to confirm a login event. An **access token** is meant for resource servers/APIs. Never use an ID token as a bearer access token just because the JWT has `sub`, `iss`, and a valid signature. The resource server must check the accepted token type/profile and the API's own audience. When an access token profile includes a type claim or header, enforce that constraint per the issuer contract.

## 3. Four Models for Mapping Issuer/Audience → Tenant

There is no single formula applicable to every OAuth 2.0/OIDC system. Tenant resolution design depends on how the identity provider (IdP) issues tokens.

### Model A — Dedicated Issuer per Tenant, Shared API Audience

| Tenant | `iss` | `aud` |
| --- | --- | --- |
| Acme | `https://login.example.test/realms/acme` | `orders-api` |
| Beta | `https://login.example.test/realms/beta` | `orders-api` |

If the issuer is uniquely bound to a tenant, the policy can map:

~~~text
(iss = realms/acme, aud contains orders-api) → tenant = acme
(iss = realms/beta, aud contains orders-api) → tenant = beta
~~~

**Condition:** Both issuers must be in an allowlist and undergo independent signature/issuer/audience verification. Never extract the last path segment of `/realms/acme` as a tenant ID through arbitrary string splitting.

### Model B — Shared Issuer, Tenant-Specific Audience

| Tenant | `iss` | `aud` |
| --- | --- | --- |
| Acme | `https://login.example.test` | `orders-api-acme` |
| Beta | `https://login.example.test` | `orders-api-beta` |

Audiences are configured to uniquely represent a tenant's resources, so the `(iss, aud)` pair can identify the tenant. However, audience usually represents the **API**, so this convention must be deliberately designed; never assume every `aud` value is a tenant ID.

### Model C — Both Issuer and Audience Distinguished by Tenant

For example, Acme has issuer `realms/acme` and audience `orders-api-acme`; Beta has issuer `realms/beta` and audience `orders-api-beta`.

Here, the mapping uses the **full tuple** `(iss, aud)`. A token with Acme's issuer and Beta's audience must be rejected, even though both individual values exist in the allowlist.

### Model D — Shared Issuer and Shared Audience

~~~text
Acme: iss = https://login.example.test; aud = orders-api
Beta: iss = https://login.example.test; aud = orders-api
~~~

The `(iss, aud)` pair **lacks sufficient information** to distinguish Acme from Beta. The system needs additional verified information, such as:

- A `tid` / `tenant_id` claim issued by a trusted issuer under a defined contract;
- Server-side membership relations `(issuer, subject) → tenant`;
- The provider's organization-selection mechanism, re-verified against the token and membership permissions.

If a user is a member of multiple tenants, the token might not specify the active tenant. In that case, the hostname/path or tenant selection in the request only states the **requested tenant**; the server must verify the authenticated subject has permission to work in that tenant. Never pick an arbitrary tenant when multiple matches exist.

## 4. Trust Boundary: Use Unverified Claims for Routing, Not Authorization

A multi-tenant resource server often needs a preliminary read of `iss` to know which key set and validation policy to apply. This is an **untrusted routing hint**, because a client can modify the JWT payload.

~~~mermaid
flowchart TD
    A["Receive Bearer access token"] --> B["Read unverified iss hint"]
    B --> C{"Is issuer in allowlist?"}
    C -- "No" --> X["401: Reject token"]
    C -- "Yes" --> D["Select fixed validation config for issuer"]
    D --> E["Verify signature, algorithm, iss, timestamps, token type"]
    E --> F{"Token valid?"}
    F -- "No" --> X
    F -- "Yes" --> G["Match aud against API and tenant policy"]
    G --> H{"Exactly one valid tenant?"}
    H -- "No" --> X
    H -- "Yes" --> I["Compare requested tenant and check access permissions"]
    I --> J{"Authorized?"}
    J -- "No" --> Y["403/404: Deny operation"]
    J -- "Yes" --> K["Establish verified tenant context"]
    K --> L["Query data with tenant constraint"]
~~~

Core checks:

1. **Issuer allowlist:** Accept only administrator-registered issuers; use exact matching and server-side trust configurations.
2. **Keys and algorithms:** Verify signatures using keys from the configured JWKS/metadata for that issuer; restrict accepted algorithms. Never trust `jku`/`x5u` URLs self-specified by the token or accept `alg=none`.
3. **Required claims:** Match `iss` exactly; check `exp` and `nbf` (if present) against server time with a small policy-defined clock skew; check `iat` and lifecycle constraints when required by the profile.
4. **Audience and token type:** Audience must contain the **current API** identifier allowed by policy; the token must be of the type accepted by the API.
5. **Tenant mapping:** Resolve the tenant from **verified** data and a trusted registry. The result must be unambiguous; no match or multiple matches without a valid selection/delegation mechanism must be rejected.
6. **Authorization:** Check scope, role, and resource permissions within the right tenant. Tenant resolution does not automatically grant read/write permissions.

**Order matters:** An unverified `iss` may be used to *look up a preconfigured trust entry*, but only after full verification may claims be used to *conclude tenant and identity*. Specifically, never fetch JWKS arbitrarily from a URL taken directly from a token or build discovery endpoints from an unapproved issuer, as this risks SSRF and trust confusion.

## 5. Designing the Registry and Tenant Resolution Algorithm

A server-managed registry may store:

| Configuration Field | Example | Role |
| --- | --- | --- |
| `tenantId` | `acme` | Internal tenant key used for data partitioning |
| `issuer` | `https://login.example.test/realms/acme` | Exact trusted issuer |
| `acceptedAudiences` | `["orders-api"]` | Permitted audiences for the API/tenant |
| `providerTenantId` | `acme-idp-id` or empty | Additional condition if issuer/audience are shared |
| `jwks/discovery` | Configured endpoint from trusted issuer | Verification key source with caching/rotation |
| `acceptedAlgorithms` | E.g., `RS256` | Issuer-specific list of allowed algorithms |

Depending on integration style, the registry can store issuer configs, resource audience configs, and tenant mappings separately. The decisive rule is that **every choice must originate from a trusted configuration**, never creating a new tenant or issuer simply because a token asks for it.

### Conceptual Algorithm

~~~text
authenticate(request, bearerToken):
    hintedIssuer = parseUnverifiedIssuer(bearerToken)
    issuerPolicy = trustedIssuerRegistry.findExact(hintedIssuer)
    if issuerPolicy is absent:
        reject 401

    verified = verifyAccessToken(
        bearerToken,
        trustedKeys = issuerPolicy.keys,
        allowedAlgorithms = issuerPolicy.algorithms,
        expectedIssuer = issuerPolicy.issuer,
        validTime = true,
        requiredTokenProfile = issuerPolicy.accessTokenProfile
    )
    if verification fails:
        reject 401

    candidates = tenantRegistry.findWhere(
        tenant.issuer == verified.iss
        and intersects(tenant.acceptedAudiences, verified.aud)
        and tenant.additionalClaimsMatch(verified)
    )
    if candidates.size != 1:
        reject 401  // must not pick the first tenant automatically

    tenant = candidates.only()
    if !resourceServer.acceptsAudience(verified.aud, tenant):
        reject 401

    requestedTenant = trustedRouteResolver.lookup(request.host, request.path)
    if requestedTenant exists and requestedTenant != tenant.id:
        deny 403 or 404

    if !authorization.allows(verified.subject, tenant.id,
                              verified.scopes, request.operation):
        deny 403

    return AuthenticatedTenantContext(tenant.id, verified.subject)
~~~

In Model D, `additionalClaimsMatch` is evaluated only **after** `verified` passes validation. If a user is valid across multiple tenants and must choose a tenant per request, the algorithm should be extended to verify membership rather than requiring a single-tenant token; client choice must never replace authorization checks.

### Java Example: Checking Mapping After JWT Verification

The snippet below illustrates a resolver layer **downstream of JwtDecoder/AuthenticationManager**. It assumes the decoder has already verified the signature, issuer, expiration, access token type, and configured audiences. The additional checks here guard tenant routing; the snippet does not perform JWT decoding/verification itself.

~~~java
record TenantPolicy(
    String tenantId,
    String issuer,
    Set<String> audiences,
    String providerTenantId  // null if issuer/audience alone distinguishes it
) {}

String resolveTenant(
    Jwt verifiedJwt,
    String requestedTenant,
    Collection<TenantPolicy> policies
) {
    String verifiedIssuer = verifiedJwt.getIssuer().toString();
    List<String> verifiedAudiences = verifiedJwt.getAudience();
    String providerTenantId = verifiedJwt.getClaimAsString("tid");

    List<TenantPolicy> matches = policies.stream()
        .filter(p -> p.issuer().equals(verifiedIssuer))
        .filter(p -> p.audiences().stream().anyMatch(verifiedAudiences::contains))
        .filter(p -> p.providerTenantId() == null
            || p.providerTenantId().equals(providerTenantId))
        .toList();

    if (matches.size() != 1) {
        throw new BadCredentialsException("Ambiguous or unknown tenant");
    }

    TenantPolicy tenant = matches.get(0);
    if (requestedTenant != null && !tenant.tenantId().equals(requestedTenant)) {
        throw new AccessDeniedException("Requested tenant mismatch");
    }

    return tenant.tenantId();
}
~~~

In Spring Security, `Jwt` represents the claims object after `JwtDecoder` validation; an `OAuth2TokenValidator<Jwt>` must be configured to validate the corresponding issuer and audience. In production systems, `providerTenantId` and claim names must match the IdP documentation accurately, and memberships/roles/scopes must still be evaluated before allowing data access.

**Note on multiple audiences:** If a token lists multiple audiences, validate the API's permitted audience. Do not infer the tenant from the first element of the `aud` array or from list ordering. If multiple tenant policies match, require an additional verified rule or reject for ambiguity.

## 6. Matching Request Tenant and Isolating Data

Even when a token is bound to tenant `acme`, a caller can still send:

~~~http
GET /tenants/beta/orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer <token-for-acme>
~~~

If the system only checks that the token is valid and has scope `orders:read`, and then takes `beta` directly from the path for querying, it can permit **cross-tenant data access**.

Distinguish between:

- **Authenticated tenant:** the tenant resolved from a valid token, registry, and permission checks.
- **Requested tenant:** the tenant asked for by the request URL, hostname, or header.
- **Data tenant:** the mandatory tenant ID used in search predicates, cache keys, messages, audits, and database queries.

Normally, `requestedTenant` must match `authenticatedTenant` or be approved via an explicitly controlled tenant-switching policy. Every data query must bind the authorized tenant ID, for example:

~~~sql
SELECT id, total_amount
FROM orders
WHERE tenant_id = :authenticated_tenant_id
  AND id = :order_id;
~~~

Do not filter solely by `id = :order_id` and assume every ID is globally unique. In multi-organization setups, if permissions allow a user to switch tenants, establish a **per-request tenant context** after checking membership and use it consistently down to the persistence layer. Prevent the previous request's tenant context from leaking across thread pools, asynchronous jobs, or caches.

## 7. Common Security Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Accepting any issuer as long as the signature verifies with some key | Tokens from unauthorized IdPs may be accepted | Issuer allowlist registry; bind keys and policies to the specific issuer |
| Using unverified `iss` to fetch JWKS dynamically | SSRF, trusting wrong keys/issuers, resource exhaustion | Look up exact issuer in allowlist before retrieving configured JWKS |
| Checking only `iss`, ignoring `aud` | Token meant for another API accepted at orders-api | Audience validator dedicated to the resource server |
| Checking only `aud`, ignoring `iss` | Accepting tokens from out-of-policy issuers | Verify signature and issuer under the same trust configuration |
| Mixing Acme issuer with Beta audience when checking each list independently | Cross-tenant token can bypass validation | Validate the valid **tuple/relationship** `(issuer, audience, tenant)` |
| Trusting `tid` or `X-Tenant-ID` before validation | Tenant spoofing or cross-tenant access | Use verified claims; treat header/path as requested input |
| Using an ID token as an access token | Client-targeted token used at an API | Enforce token type/profile and API audience |
| Picking the first tenant when multiple policies match | Permissions and data may fall into the wrong tenant | Reject ambiguous mappings or require selection + membership check |
| Relying solely on gateway tenant context | Microservices behind gateway may bypass or receive forged headers | Every trust boundary verifies context or uses trusted identity propagation |
| Keying cache by `sub` alone | Identifier collisions across different issuers/tenants | Key cache at least by issuer, tenant, and subject where appropriate |

### Confused Deputy and Token Substitution

An API can become a **confused deputy** if it uses its own data access privileges to serve a valid token issued for a different API/tenant. Signature verification does not prevent this scenario; `aud`, `iss`, tenant, and scope/role must be bound under the same policy. Never use a token from tenant A to access tenant B resources without an explicit delegation or token exchange flow.

### Token Theft and Replay

Tenant resolution prevents using a token in the wrong tenant, but **does not on its own prevent stolen tokens**. With bearer access tokens, anyone holding the token can try replaying it within its validity window. Combine short lifetimes, TLS, secure storage, scope controls, appropriate revocation mechanisms, and when needed **sender-constrained tokens** (e.g., DPoP or mTLS). For refresh tokens, use rotation, client binding, and reuse detection per authorization server policy. Never write raw access/refresh tokens to logs.

## 8. JWT and Opaque Tokens: Same Trust Constraints, Different Checks

**JWT access tokens** allow the resource server to verify signatures and claims locally using public keys from a trusted issuer. Update JWKS in a controlled manner during key rotation; never turn a key-fetch failure into a verification bypass. For an unknown `kid`, search only within the key set belonging to the right issuer and reject if no valid key exists.

**Opaque access tokens** do not carry JWT claims for the API to read locally. The resource server must send the token to a **configured and trusted introspection endpoint**, checking the `active` result along with issuer, audience, scope, and tenant fields per the actual contract. Never send an opaque token to a client-specified endpoint and never infer a tenant by guessing token string structure. If introspection does not return enough information to distinguish the tenant, add a verified mapping mechanism or reject the request.

Both formats require determining which resource server is permitted to receive the token and which tenant the token may operate in; the difference lies primarily in where validity and claims are checked.

## 9. Important Test Scenarios

Assume policy:

~~~text
tenant=acme, iss=issuer-A, aud=orders-api
tenant=beta, iss=issuer-B, aud=orders-api
~~~

| Case | Expected Result | Reason |
| --- | --- | --- |
| Issuer A, `aud=orders-api`, valid signature and timestamps, calling Acme, sufficient scope | Allow if resource permissions pass | Correct issuer, audience, tenant, and authorization |
| Issuer A, valid audience, calling Beta path | Reject 403/404 | Acme token does not grant Beta access |
| Issuer A, `aud=billing-api` | Reject 401 | Token intended for another API |
| Issuer not in allowlist | Reject 401 | Untrusted issuer |
| Issuer A but signed with B's key | Reject 401 | Key does not belong to the right issuer |
| Issuer A, Beta audience in dedicated-audience model | Reject 401 | Issuer/audience pair not in policy |
| Expired token, not yet valid, or disallowed `alg` | Reject 401 | Token validation fails |
| Valid token lacking `orders:write` when updating order | Reject 403 | Authenticated, insufficient operation permission |
| Shared issuer/audience, no distinguishing tenant claim/relation | Reject due to ambiguous tenant | Never guess the tenant |
| `aud` is a multi-value array containing API audience without tenant ambiguity | Proceed to remaining checks | Match as a set and per policy |
| ID token with valid signature, web client audience | Reject at resource server | Wrong token type and API audience |

Regarding HTTP status codes, `401` typically applies to missing/invalid bearer tokens; `403` is used when authenticated but lacking permission. For tenant resources whose existence should be concealed, the application may use `404` per security design. Specific response behavior must be consistent across the API and avoid leaking information about other tenants.

## 10. Production Readiness Checklist

1. **Controlled tenant registration:** Store tenant ID, exact issuer, accepted audiences, and additional claim conditions in a trusted registry.
2. **Pin trust configuration:** Only use discovery/JWKS from allowed issuers, restrict algorithms, and manage key caching and rotation.
3. **Full token validation:** Check signature, `iss`, `aud`, timestamps, token profile, and additional constraints; never replace this check with mere JWT decoding.
4. **Unambiguous tenant resolution:** Mapping must yield a unique result or use a permission-checked tenant selection mechanism. Reject mismatches/ambiguity.
5. **Tenant-scoped authorization:** Scope/role is necessary, and you must also verify the subject has permissions on the tenant and target resource.
6. **Safe tenant context propagation:** Use the verified context for databases, caches, jobs, and downstream service calls; never rely on client-assigned headers.
7. **Observability and testing:** Log normalized issuer ID/tenant ID, rejection reasons, and correlation IDs; mask tokens, secrets, and sensitive data. Test valid tokens as well as swapped issuer, audience, tenant, key, and token type cases.

## Key Takeaways

- `iss` answers **who issued it**; `aud` answers **who the token is intended for**. Neither claim **is a tenant ID by default**.
- Only map `(iss, aud) → tenant` when the configuration is deterministic; shared issuer/audience models may require verified claims or membership relations.
- **Selecting a validator** from an untrusted hint is a technical step; **granting a tenant context** occurs only after verification and policy matching.
- Multi-tenant boundaries are preserved only when tenant resolution, authorization, and data queries all use the same verified tenant context.

### Standard References

- **RFC 7519 (JSON Web Token):** semantics of standard claims such as `iss`, `aud`, `exp`, `nbf`.
- **RFC 8725 (JWT Best Current Practices):** safe practices for algorithms, issuer/audience, and JWT confusion types.
- **RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens):** profile when an access token is a JWT.
- **OpenID Connect Core:** ID tokens, audience, and distinguishing client application roles from resource servers.
- **RFC 7662 (OAuth 2.0 Token Introspection):** how resource servers check validity and metadata of opaque tokens.
