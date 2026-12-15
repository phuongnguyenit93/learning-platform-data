# Tenant-Specific Signing Keys in Multi-Tenant Systems

## 1. Why Might Each Tenant Need a Dedicated Signing Key?

In a **multi-tenant** system, multiple organizations or customers share a single API platform. Each tenant has its own users, data, and access policies. The Authorization Server may issue JWT access tokens for public or internal APIs. An important design question is: **should all tenants share one JWT signing key, or should each tenant have its own signing key?**

A **tenant-specific signing key** is a key management approach where each tenant is associated with a dedicated signing key (or a versioned key set). The Authorization Server uses the tenant's private key to sign tokens; the Resource Server uses the corresponding public key to verify the signature and check the tenant context.

For example: a SaaS system has tenants `acme` and `northwind`. An Acme access token is signed with private key `K_acme_v3`; a Northwind token uses `K_northwind_v2`. When the API validates a token, it must verify the signature using the right tenant's public key while also validating `iss`, `aud`, expiration, scope, and tenant claim.

Primary goals:

- **Limit blast radius:** if one tenant's signing key is compromised, key replacement and token invalidation can be confined to that tenant.
- **Separate trust:** a token signed for tenant A must not be accepted as a token for tenant B.
- **Support independent lifecycles:** each tenant can provision, rotate, or disable keys under its own policy.
- **Meet governance requirements:** auditing, key ownership, HSM/KMS policies, and access controls can be scoped to each tenant.

However, per-tenant keys **do not automatically guarantee data isolation**. The API must still verify the token's tenant against the resource's tenant and the verified tenant context. If database queries omit the tenant condition, an attacker can still exploit authorization bugs even when JWTs are signed with dedicated keys.

## 2. Signing Keys, Tokens, and Tenant Context

A JWS-based JWT access token typically has three parts: header, payload, and signature.

```text
base64url(header).base64url(payload).base64url(signature)
```

The header may include the algorithm and `kid`:

```json
{
  "typ": "at+jwt",
  "alg": "RS256",
  "kid": "acme-signing-2026-03"
}
```

The payload may include claims:

```json
{
  "iss": "https://auth.example.com/",
  "sub": "user-1842",
  "aud": ["orders-api"],
  "tid": "acme",
  "scope": "orders:read orders:write",
  "iat": 1795400000,
  "exp": 1795400300,
  "jti": "token-id-example"
}
```

This is an illustrative example, not a validly signed JWT. `tid` is a system-defined tenant claim; naming and semantics must be agreed upon between the issuer and resource servers. Fields `iss`, `sub`, `aud`, `iat`, `exp`, and `jti` follow their corresponding JWT/OAuth profile semantics.

Distinguish between:

| Component | Meaning |
|---|---|
| **Tenant** | The data/policy space of a customer or organization |
| **Signing key** | The private key used to sign JWS or the corresponding key in a signing system |
| **Verification key** | The public key used by the Resource Server to verify signatures |
| **`kid`** | Key ID in the JOSE header, a hint for selecting a key within a trusted key set |
| **`tid` / tenant claim** | Signed claim representing the tenant the token acts on behalf of |
| **`iss`** | Issuer that issued the token; must match a configured trusted issuer |
| **`aud`** | Resource server or resource group the token was issued for |
| **`scope`** | Permissions expressed by the token under the API contract |

`kid` is **not authentication proof**. It is merely a key selector; an attacker can craft a header with any `kid`. Only after the signature is verified using a key from a trusted configuration may claims be used for security decisions.

## 3. Three Signing Key Management Models

### 3.1. One Shared Key for All Tenants

All tokens across all tenants are signed with a single shared private key.

**Pros:** simple implementation, few keys to manage, small JWKS, and easier rotation operations.

**Cons:** if the key is compromised, every tenant may be affected. Issuance bugs or misconfigurations at the issuer have a wide impact. Harder to satisfy per-tenant key isolation requirements.

This model can work for small systems or when the threat model permits, provided tenant claims, tenant authorization, and auditing remain independent. A shared key must never be viewed as an isolation boundary between tenants.

### 3.2. One Dedicated Signing Key per Tenant

Each tenant has its own key, potentially with multiple key versions during rotation windows.

**Pros:** limits blast radius per tenant, supports independent rotation/disabling, and allows per-tenant KMS policies and audits.

**Cons:** key count scales with tenants and versions; requires managing JWKS, caching, KMS/HSM quotas, backups, rotation, and tenant states. A `tenant → key` mapping bug can cause legitimate rejections or, worse, cross-tenant verification.

This is the model this lesson focuses on. It fits when isolation requirements, compliance mandates, or independent tenant security lifecycles justify the operational cost.

### 3.3. Dedicated Issuer and JWKS Namespace per Tenant

In addition to separate keys, each tenant has its own issuer, for example:

- `https://acme.auth.example.com/`
- `https://northwind.auth.example.com/`

Each issuer publishes its own metadata/JWKS configuration. This makes trust namespaces clearer, though it increases the number of issuers, metadata endpoints, domains, caches, and Resource Server configurations.

A separate hostname per tenant is not strictly required. You can use issuer paths or a single shared issuer backed by an internal key registry. The choice depends on OIDC discovery needs, library capabilities, and tenant isolation requirements.

| Model | Key Isolation | Complexity | Blast Radius on Key Compromise |
|---|---|---|---|
| Shared key | Low | Low | Potentially system-wide |
| Per-tenant key, shared issuer | Higher | Medium/high | Confined to the tenant if mapping is correct |
| Per-tenant key + dedicated issuer | High, clearly separated namespaces | High | Usually confined to the tenant/issuer |

## 4. Token Issuance and Verification Architecture

A typical architecture:

```mermaid
flowchart LR
    U["Client / User"] --> A["Authorization Server"]
    A --> P["Resolve trusted tenant context"]
    P --> K["Tenant Key Registry"]
    K --> H["KMS / HSM signing key"]
    H --> A
    A --> T["JWT access token"]
    T --> R["Resource Server"]
    R --> J["Trusted JWKS / key resolver"]
    J --> V["Signature + claims validation"]
    V --> Z["Tenant authorization + resource policy"]
```

The issuer must resolve the tenant from a **trusted source** such as an authenticated client, verified tenant membership, controlled route/domain mapping, or valid login session. Never let callers choose an arbitrary `tid` and ask the signer to sign claims with that value.

The signing service should accept business-level requests, e.g., `issueAccessToken(principal, tenantContext, audience, scopes)`, and internally verify:

1. The tenant exists and is active.
2. The principal is permitted to operate within that tenant.
3. The OAuth client is authorized to request tokens for the chosen audience.
4. Requested scopes fall within the maximum allowed policy.
5. The signing key is mapped to the tenant in the registry and is in active status.
6. Claims are constructed by the issuer; callers cannot override `iss`, `sub`, `tid`, `aud`, `exp`, or `jti`.

The Resource Server receives the token and must verify:

1. Signature using a public key from the trusted key set.
2. Algorithm and key type match the allowlist.
3. `iss` matches the configured issuer.
4. `aud` includes the current API.
5. `exp`, `nbf`, and `iat` satisfy timing policies.
6. Tenant claim matches the request's verified tenant context.
7. Scope/permissions allow the endpoint.
8. Permissions on the specific record/resource belonging to that tenant.

## 5. Selecting the Right Tenant Key During JWT Verification

This is one of the easiest places to introduce vulnerabilities. **Never select a signing key solely because an unverified token claims `tid`.**

For instance, an attacker crafts a fake JWT with payload `tid=northwind` and header `kid=northwind-key`, then sends it to an `acme` tenant endpoint. If the server trusts unverified values to dynamically load keys or choose arbitrary issuers, this can cause key confusion, SSRF, or cross-tenant acceptance.

A secure workflow:

1. Determine the tenant context from a verified host/route/client/session; never trust raw `Host`, query parameters, or client-supplied headers unless they have passed a trusted proxy/tenant resolver.
2. Select the issuer and key namespace configured for that tenant.
3. Treat `kid` from the JOSE header as an **untrusted selector**, looking it up only inside the key registry/JWKS for the chosen issuer/tenant.
4. Permit only configured algorithms and matching key types; never let the token dictate `alg` freely.
5. Verify the signature.
6. After verification succeeds, validate `iss`, `aud`, `exp`, `nbf`, and the tenant claim.
7. Compare the signed tenant claim against the request's tenant context. If they differ, deny.

In some architectures, a shared issuer and JWKS hold public keys for multiple tenants. In that case, an internal registry must map key ID → tenant/key metadata; after verification, confirm the tenant claim matches the key owner. Using globally unique `kid` values reduces ambiguity, but does not replace checking tenant binding.

**Never fetch keys from arbitrary `jku` or `x5u` URLs in a token.** JWKS endpoints/certificate URLs must come from trusted issuer metadata or static configuration. Fetching attacker-controlled URLs turns the Resource Server into an SSRF client or tricks it into trusting an attacker-generated public key.

## 6. Algorithms and Key Types

### 6.1. Asymmetric Signing: RS256, PS256, or ES256

With asymmetric signatures, the Authorization Server holds the private key while Resource Servers only need the public key to verify. This is usually ideal when multiple APIs must verify tokens without being able to mint them.

- **RS256:** RSA PKCS#1 v1.5 with SHA-256; requires appropriate key sizes and policies.
- **PS256:** RSA-PSS with SHA-256; requires compatible libraries and profiles.
- **ES256:** ECDSA P-256 with SHA-256; requires proper curve management and JOSE signature formatting.

Pin algorithms via system configuration. Never allow a token header to switch algorithms arbitrarily. Key type, curve, modulus, and algorithm must be compatible; never allow the `none` algorithm.

### 6.2. Symmetric Signing: HS256

With HMAC, the issuer and every verifier must hold the exact same secret. If a Resource Server holds the HMAC secret, it also gains the ability to sign new tokens. Thus, using HS256 in a multi-service environment increases the number of places capable of minting tokens.

Per-tenant HMAC secrets can shrink the blast radius compared to a single shared secret, but distributing secrets to each API adds heavy protection overhead. When multiple resource servers only need verification, asymmetric signing provides cleaner privilege boundaries.

### 6.3. Never Invent Algorithms or Key Derivation Schemes

Never concatenate a master secret with a tenant ID using a homegrown formula to derive a "signing key". If hierarchical key derivation or envelope encryption is used, design it on top of KMS/HSM, standard KDFs, version management, and a reviewed threat model. A safe default is separate KMS/HSM-managed keys or an explicitly controlled key hierarchy.

## 7. Managing the Key Registry and KMS/HSM

An internal registry may store metadata:

| Field | Example | Purpose |
|---|---|---|
| `tenant_id` | `acme` | Key owner |
| `issuer` | `https://auth.example.com/` | Issuer namespace |
| `kid` | `acme-signing-2026-03` | Key ID |
| `kms_key_ref` | `kms://prod/tenant/acme/signing-v3` | Key reference in KMS |
| `algorithm` | `RS256` | Allowed algorithm |
| `key_version` | `3` | Key version |
| `status` | `ACTIVE` | Usage status |
| `not_before` | start timestamp | Prevents using key before activation |
| `sign_until` | stop-signing timestamp | Controls new token issuance |
| `verify_until` | stop-verifying timestamp | Retains public key during rotation overlap |

Private keys should reside in a **KMS/HSM** or equivalent key-protection mechanism. Token-signing applications invoke authorized signing operations; raw private keys need not be loaded into memory if KMS supports remote signing.

Governance controls:

- Separate permissions for **provision key**, **sign token**, **rotate key**, **disable key**, and **read public JWKS**.
- Use IAM policies bound to tenant/key references; tenant A's signer must not be able to invoke tenant B's key.
- Audit who/which app signs, rotates, or disables keys, without logging key material or raw tokens.
- Maintain KMS/HSM-appropriate backup/recovery workflows; never bulk-export private keys for operational convenience.
- Enforce quotas and rate limits on signing operations so one tenant cannot exhaust signing capacity for the entire platform.
- Monitor key-not-found errors, permission denials, KMS throttling, and latency.
- When a tenant is suspended, block new token issuance per tenant policy; do not rely solely on hiding the tenant from the UI.

Whether a per-tenant KMS key is physically isolated or logically isolated via access policies depends on the platform. Read your KMS/HSM service's actual isolation guarantees; never claim "physical isolation" if the service only enforces logical access control.

## 8. JWKS: Publishing Public Keys for Resource Servers

For asymmetric JWTs, the Authorization Server can publish public keys as a **JSON Web Key Set (JWKS)**. Each JWK typically includes metadata such as `kty`, `kid`, `use`, `alg`, and public key parameters. Never publish private parameters such as RSA `d`, `p`, `q`, or EC private scalars.

Abbreviated JWKS example:

```json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "acme-signing-2026-03",
      "use": "sig",
      "alg": "RS256",
      "n": "<base64url-modulus>",
      "e": "AQAB"
    },
    {
      "kty": "RSA",
      "kid": "northwind-signing-2026-02",
      "use": "sig",
      "alg": "RS256",
      "n": "<base64url-modulus>",
      "e": "AQAB"
    }
  ]
}
```

This is illustrative data containing no real keys. In practice, an issuer may expose a shared JWKS endpoint containing keys for multiple tenants or separate endpoints per issuer/tenant. Resource Servers must fetch JWKS only from trusted configured issuers.

Never put private keys into JWKS. `kid` must be unique within the resolver's scope; if a shared endpoint serves multiple tenants, use collision-free IDs and keep owner mappings in the registry. JWK `use=sig` and `alg` can assist key selection, but verifiers must still enforce their own allowlists.

### 8.1. JWKS Caching and Key Rotation

Resource Servers normally cache JWKS to reduce load. Consequently, key rotation requires timing coordination:

1. Create a new key version in KMS/HSM.
2. Publish the **new public key** in JWKS before signing any tokens with it.
3. Wait for cache TTLs or refresh mechanisms so verifiers see the new key.
4. Switch the issuer to sign with the new key and new `kid`.
5. Retain the old public key while previously issued tokens remain valid, plus clock skew and cache buffer margins.
6. Once old tokens expire and no longer need verification, remove the old public key from JWKS per policy.

Removing the old public key as soon as the new key starts signing will cause valid unexpired tokens to fail verification. Keeping an old key too long after a compromise allows attackers to continue using tokens signed by that key while resource servers still trust it.

## 9. Rotation and Revocation Workflows

A tenant key may transition through states:

```text
PENDING -> ACTIVE -> VERIFY_ONLY -> RETIRED
                    |
                    +-> COMPROMISED / REVOKED
```

- **PENDING:** key created but not yet used for signing.
- **ACTIVE:** key permitted to sign new tokens and verify corresponding tokens.
- **VERIFY_ONLY:** stopped signing new tokens, still verifies previously issued valid tokens.
- **RETIRED:** no longer used after the verification window ends.
- **COMPROMISED/REVOKED:** key suspected of exposure; stop signing immediately and remove from trust per incident procedure.

### 9.1. Normal Rotation

Suppose Acme rotates from `K_acme_v3` to `K_acme_v4`:

| Phase | Issuer Signs With | Verifier Accepts |
|---|---|---|
| Before rotation | `v3` | `v3` |
| Publish new key | `v3` | `v3`, `v4` |
| Switch signing | `v4` | `v3`, `v4` |
| Old tokens expire | `v4` | `v4` |
| Complete | `v4` | `v4` |

The overlap window for keeping the old key must account for **maximum token lifetime + clock skew + JWKS cache/refresh behavior** as well as actual revocation requirements. Do not hardcode one constant across all tenants if their token policies differ.

### 9.2. Key Compromise

If tenant Acme's private key is compromised:

1. Immediately stop signing new tokens with the compromised key.
2. Disable the key in KMS/HSM or block signing operations.
3. Issue a new key version and publish the new public key.
4. Update verifiers/caches to **stop trusting the old key** with emergency priority.
5. Handle tokens already signed with the old key: `jti` denylist, introspection, session revocation, or key-blocking policy depending on architecture.
6. Review logs/audits to determine the exposure timeframe and affected scope.
7. Notify and coordinate with the tenant per incident response procedures; never leak key material in reports.

Revoking a public key immediately invalidates all unexpired tokens signed by it. This may be necessary during a compromise, though it disrupts the tenant. Have a recovery plan ready and distinguish single-tenant incidents from platform-wide issuer compromises.

**Offline JWT signature validation does not provide immediate revocation on its own.** If near-real-time revocation is required, consider opaque tokens + introspection, token status/revocation services, or synchronized denylists; each carries its own latency and availability trade-offs.

## 10. Preventing Cross-Tenant Token Substitution

A dangerous bug occurs when a token validly signed for tenant A is accepted in a tenant B request. For example:

- The client is operating in tenant `northwind`.
- It sends a valid token belonging to tenant `acme`.
- The API checks only the signature, issuer, and shared audience `orders-api`.
- The API reads `tid=acme` from the token but queries the database using the tenant from header `X-Tenant: northwind`, or vice versa.

This can cause cross-tenant data access, confused deputy vulnerabilities, or writing data into the wrong tenant.

**Mandatory rule:** the tenant context used for authorization decisions must be bound to the verified identity. After validating the token, the service compares the signed tenant claim with the tenant context resolved from the request/authenticated client. On mismatch, deny. Every data query must apply a tenant filter in the repository/database layer or an appropriate row-level security mechanism.

Checks that must work together:

| Check | Goal |
|---|---|
| Tenant context from trusted source | Prevent client from switching tenants via header/query |
| `iss` | Token comes from the right issuer |
| `kid` and key ownership | Key belongs to an authorized trust namespace/tenant |
| Signature | Claims were not altered after signing |
| `tid` claim | Tenant in token matches the verified tenant |
| `aud` | Token intended for the right resource server |
| Scope/role | Permit only granted actions |
| Resource ownership | Record genuinely belongs to the active tenant |

Never treat `kid` as a tenant identity. Nor should `tid` in an unverified JWT be treated as truth to open a database connection or fetch keys from a client-controlled URL.

## 11. Secure Token Verification Logic Pattern

The pseudocode below illustrates the processing order. Exact APIs depend on the JWT/OIDC library used:

```java
VerifiedTenantToken verify(
        String rawToken,
        TrustedTenantContext requestTenant) {

    // Tenant context comes from verified route/client/session.
    TenantKeySet keySet = trustedKeyRegistry
            .keySetForIssuer(requestTenant.issuer());

    // Unverified header: use kid only as a selector within the trusted key set.
    UntrustedHeader header = jwtParser.readHeaderOnly(rawToken);

    requireAllowedAlgorithm(header.algorithm(), keySet.allowedAlgorithms());
    VerificationKey key = keySet.findByKid(header.keyId());
    require(key != null, "unknown signing key");
    require(key.tenantId().equals(requestTenant.tenantId()),
            "key belongs to another tenant");

    // Signature must be verified before trusting claims.
    VerifiedJwt jwt = jwtParser.verify(rawToken, key.publicKey());

    require(jwt.issuer().equals(requestTenant.issuer()), "wrong issuer");
    require(jwt.audience().contains("orders-api"), "wrong audience");
    require(jwt.expiresAt().isAfter(now()), "expired token");
    require(jwt.tenantId().equals(requestTenant.tenantId()),
            "tenant mismatch");

    return new VerifiedTenantToken(jwt);
}
```

This is **pseudocode**, not a complete production JWT verifier. In real implementations:

- Use maintained JOSE/JWT libraries with explicit algorithm allowlists and issuer/audience validators.
- Never parse/verify by writing custom cryptography.
- Handle `nbf`, `iat`, clock skew, key type/size, token type, and claim profiles per policy.
- Key resolvers must read only trusted JWKS/registries; never access arbitrary `jku`/`x5u` URLs from tokens.
- When `kid` is missing, perform at most a rate-limited JWKS refresh once before rejecting; prevent forged tokens from triggering unbounded requests to JWKS.
- After verification, still check scopes and resource permissions rather than stopping at the tenant claim.

## 12. Do Tenant-Specific Signing Keys Replace Tenant Authorization?

**No.** Per-tenant keys separate signing origins and limit blast radius, but they do not answer every authorization question.

Example valid token:

```json
{
  "iss": "https://auth.example.com/",
  "sub": "service-account-orders",
  "aud": "orders-api",
  "tid": "acme",
  "scope": "orders:read"
}
```

This token does not automatically permit the service to read all orders in Acme. The API must verify that the service account is authorized in tenant Acme, has the right scope, and that the specific resource belongs to that tenant. If a user/service holds memberships across multiple tenants, the token must represent the tenant context selected and verified in the current session.

A policy may require:

- The principal is allowed to operate in the tenant.
- The client/service is permitted to call the API.
- The token carries the corresponding scope.
- The resource belongs to the right tenant.
- The tenant is active and not suspended.
- For delegated actions, a valid actor/delegation exists.

This is application-layer **authorization**. Signatures only protect token integrity and issuer origin.

## 13. Operating at Multi-Tenant Scale

At thousands or hundreds of thousands of tenants, per-tenant keys significantly change operations.

### 13.1. Provisioning and Onboarding

When creating a new tenant:

1. Create the tenant record and initial state.
2. Provision a signing key per KMS/HSM policy.
3. Generate a unique key ID and key registry metadata.
4. Publish the public key to JWKS or a tenant-specific discovery endpoint.
5. Verify that verifiers have picked up the key.
6. Enable token issuance for the tenant only after trust setup completes.

Never issue tokens using a shared fallback key if provisioning the tenant's key fails. The system must fail closed or keep the tenant in onboarding pending status.

### 13.2. Disabling and Deleting Tenants

When a tenant is suspended, you may need to:

- Block new token issuance.
- Revoke refresh tokens/sessions per policy.
- Stop accepting tokens/keys for that tenant.
- Block access to the data plane and background jobs.
- Retain audits per retention policy.
- Handle data export/deletion requests through a separate workflow.

Deleting a key does not automatically wipe all data or invalidate every cache. Resource servers and token caches must be aware of tenant status. Distinguish **temporary suspension**, **offboarding**, **key compromise**, and **deletion**.

### 13.3. Quotas and Cost

Per-tenant keys increase key counts, KMS operations, metadata/JWKS entries, and rotation overhead. You should:

- Monitor active/retired key counts per tenant.
- Rate-limit provisioning and signing operations.
- Cache public keys with sensible TTLs and refresh rules.
- Mitigate JWKS refresh storms on unknown `kid` values.
- Monitor KMS latency, quotas, throttling, and error rates.
- Establish a cleanup process for orphaned keys after tenant deletion.
- Ensure one high-traffic tenant cannot exhaust signing capacity for other tenants.

If a shared JWKS endpoint aggregates public keys for vast numbers of tenants, use pagination/sharding or tenant-specific endpoints once response sizes grow too large. Whichever approach is chosen, ensure verifiers can still fetch trusted keys reliably and rotation creates no verification gaps.

## 14. Testing and Attack Scenarios

| Test Case | Expected Result |
|---|---|
| Acme token signed with Acme key, `tid=acme`, right audience | Verification succeeds if scope and resource permissions pass |
| Acme token sent to Northwind tenant | Rejected due to tenant context/key ownership mismatch |
| Non-existent `kid` header | Bounded key-set refresh then reject |
| Attacker alters `tid` in payload while keeping old signature | Signature verification fails |
| Attacker self-signs JWT with own key using same `kid` | Untrusted because key is not in trusted registry/JWKS |
| JWT sets `alg=none` or non-allowlisted algorithm | Rejected |
| JWT has `jku` pointing to attacker server | Verifier ignores untrusted URL; does not fetch |
| Two tenants accidentally share `kid` in a shared resolver | Registry detects collision or uses separated namespaces; never picks wrong key |
| Tenant A key disabled | Tokens signed by that key rejected per compromise/revocation policy |
| Rotation while JWKS cache is stale | Verifiers handle overlap; no mass failures on new tokens |
| Right-tenant token missing scope | 403 per policy |
| Valid signature but resource belongs to another tenant | Rejected at resource authorization/data layer |
| KMS timeout during token issuance | Never fall back to shared key or another tenant's key |
| Tenant suspended while token unexpired | Resource server checks status/policy per revocation requirements |
| Unauthorized modification of tenant key metadata | Integrity/access control/audit catches it; signer refuses invalid mapping |

Tests must cover both **positive and negative cases**. Validating happy-path tenant tokens alone is insufficient; it is essential to prove that tenant A's token cannot substitute for tenant B's token and that the key resolver cannot be steered by untrusted headers/JWT fields.

## 15. Production Deployment Checklist

1. **Choose a key model:** shared key, per-tenant key, or dedicated issuer; document isolation requirements and blast radius.
2. **Controlled key provisioning:** KMS/HSM, tenant registry, unique key IDs, and tenant-bound IAM policies.
3. **Sign tokens at a trusted issuer:** tenant context and claims verified server-side; callers never pick `tid`, `iss`, `aud`, `scope`, or `exp`.
4. **Verify JWTs in the right order:** trusted issuer/key set → `kid` selector → algorithm allowlist → signature → issuer/audience/time/tenant claims.
5. **Prevent key confusion:** never fetch arbitrary `jku`/`x5u`; never select keys solely from an unverified tenant claim.
6. **Isolate tenants in the data plane:** tenant claim matches request context, scope is valid, resource ownership and tenant filters are enforced.
7. **Rotate with overlap:** publish new public key before signing, keep old key per lifetime/cache policy; maintain an emergency revocation runbook.
8. **Operate tenant lifecycle:** separate states for onboarding, suspension, offboarding, deletion, and key compromise.
9. **Monitor:** KMS usage, JWKS refreshes, unknown `kid`, signature failures, tenant mismatches, cross-tenant denials, and key rotations.
10. **Negative testing:** forged JWTs, wrong issuer/audience, key substitution, `alg` confusion, tenant mismatch, stale JWKS, and KMS outages.

**Core principle:** Tenant-specific signing keys bind tokens to a trust domain and bound incident blast radius. Yet only when combined with a **trusted key registry, issuer/audience/algorithm validation, tenant-context matching, resource authorization, and rotation/revocation workflows** can a multi-tenant system truly protect boundaries between tenants.

### Reference Standards

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): JOSE signature structure and verification.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): public/private key representation and JWKS.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT claims and token structure.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): Authorization Server discovery metadata.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): validating algorithms, issuer, audience, and preventing JWT confusion.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth 2.0 security recommendations.
