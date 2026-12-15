# Key Separation by Environment, Issuer, and Token Purpose

A JWT system can span multiple environments, issuers, tenants, and token types. If all of them share a single signing key, a compromise in one component can impact the entire system. **Key separation** limits trust scope and blast radius: each key serves only a clearly defined domain with its own identity, permissions, algorithm, JWKS endpoint, and lifecycle.

This lesson belongs to the **Keys and JWKS** chapter of the **Security - JSON Web Token (JWT)** module. Its content applies to JWT security in general, independent of programming language, platform, and framework.

## 1. Objectives and Design Principles

After this lesson, the reader will be able to:

1. Identify the boundaries requiring separation: environment, issuer/tenant, token type, and cryptographic purpose.
2. Design a mapping matrix across issuer, token profile, algorithm, key resource, `kid`, and JWKS.
3. Understand when dedicated keys are needed and when a group of verifiers may share a public key.
4. Structure signing, verification, administrative, and JWKS publishing permissions per domain.
5. Safely migrate from one shared key to multiple narrower-scoped keys.
6. Verify that key separation is genuinely enforced in configuration and verification flows.

**Principle:** a key should be used solely within one approved trust scope and one approved purpose. Separation granularity should reflect the impact if a key is compromised or misused, not merely the count of applications.

## 2. Why Separate Keys?

Suppose production, staging, multiple issuers, and both access tokens and ID tokens all share a single RSA key. If the private key leaks in staging, an attacker can forge tokens bearing production's issuer/audience if production verifiers also trust that public key. If the same key also signs multiple token profiles, an attacker can attempt to replay a token from one profile at an endpoint meant for another.

Key separation helps:

- **Limit blast radius:** an incident in one environment or issuer does not automatically compromise all other domains.
- **Minimize usage permissions:** each workload can sign only with the exact key resource it requires.
- **Decouple lifecycles:** service token keys can rotate independently of ID token keys.
- **Prevent algorithm and purpose confusion:** signing keys cannot mistakenly be used for encryption.
- **Simplify incident response:** a single `kid`/issuer can be blocked without disrupting all systems.
- **Support auditing:** know precisely which key serves which token type and who is authorized to invoke it.

Key separation does not replace validating issuer, audience, signature, and claims. A token signed with the right key can still be misused at the wrong API if the verifier fails to check the token profile.

## 3. Dimensions to Separate

There is no single partitioning scheme suitable for every system. Evaluate at least the following dimensions:

| Separation Dimension | Example | Design Question |
| --- | --- | --- |
| **Environment** | Development, test, staging, production | Could a test key mint tokens accepted by production? |
| **Issuer** | Identity provider A, internal issuer B, tenant C | Is one issuer's key trusted by another issuer's verifiers? |
| **Tenant / realm** | Tenant A and Tenant B on the same platform | Could one tenant sign tokens for another tenant? |
| **Token purpose** | Access token, ID token, service token, reset token | Could a token from one profile be accepted at an endpoint for another? |
| **Cryptographic purpose** | Signing, verification, encryption, key agreement | Is a signing key reused for encryption or key wrapping? |
| **Algorithm / key type** | RS256, PS256, ES256, EdDSA, HS256 | Are key and algorithm strictly bound together? |
| **Lifecycle / version** | Active, staged, verify-only, revoked | Can a single version be rotated or revoked independently? |

These dimensions combine. For instance, a production issuer can maintain separate keys for access tokens and ID tokens, while a staging issuer has an entirely separate key set.

## 4. Reference Key Separation Matrix

A simple matrix:

| Environment | Issuer | Token Profile | Signing Key | JWKS / Trust Scope |
| --- | --- | --- | --- | --- |
| Development | `https://dev-id.example.test/` | Access | DEV-ACCESS-A | DEV issuer only |
| Development | `https://dev-id.example.test/` | ID | DEV-ID-A | DEV issuer only |
| Staging | `https://staging-id.example.test/` | Access | STG-ACCESS-A | STAGING issuer only |
| Staging | `https://staging-id.example.test/` | ID | STG-ID-A | STAGING issuer only |
| Production | `https://id.example.test/` | Access | PROD-ACCESS-A | PRODUCTION issuer only |
| Production | `https://id.example.test/` | ID | PROD-ID-A | PRODUCTION issuer only |

Key names here are illustrative labels. Key points:

- Never use development or staging private keys in production.
- Never share the same key resource merely because issuers run the same software.
- Never merge all public keys into a single shared JWKS and let verifiers select solely by `kid`.
- Sharing a public key across multiple verifiers **for the same issuer and same profile** can be intentional; that never implies sharing keys across issuers.

## 5. Environment Separation: Development, Test, Staging, and Production

Environments represent critical security boundaries because access rights, data sensitivity, operators, and control rigor differ across them.

### 5.1. Dedicated Keys per Environment

Recommendations:

- Give each environment its own key resources and distinct `kid` values.
- Use separate KMS/HSM accounts, projects, partitions, or namespaces where supported by the platform.
- Use separate workload identities and IAM policies.
- Separate JWKS endpoints, issuers, and trust registries.
- Separate secrets, backups, audit trails, and break-glass workflows.
- Grant production key access strictly to approved production workloads.

Never bring a production private key into a test environment to mint "realistic" tokens. If verification testing is required, use production public keys in a controlled setting when policy permits, or better yet generate test fixtures/tokens with dedicated test keys. Public keys are not secret, yet distribution must still respect scope and policy.

### 5.2. Never Trust Staging Issuers in Production

A production verifier must never accept a token simply because its signature verifies against a staging key. Production requires its own issuer allowlist and audience. Example:

~~~text
Production trust registry:
  issuer = https://id.example.test/
  audience = payments-api
  allowed algorithms = [RS256]
  JWKS = production JWKS URI

Staging trust registry:
  issuer = https://staging-id.example.test/
  audience = payments-staging-api
  allowed algorithms = [RS256]
  JWKS = staging JWKS URI
~~~

Even if two environments use identical algorithms and token structures, their issuers and keys must differ. Avoid wildcards such as "trust all `*.example.test` subdomains" without a dedicated, governed federation design.

### 5.3. Test Data and Test Keys

Never create test tokens by copying production private keys. Instead:

- Generate independent test key pairs.
- Use synthetic claims and subjects containing no production user data.
- Set short lifetimes on test tokens.
- Never use production audiences or issuers in tests.
- Clean up test keys and tokens with the test environment lifecycle.

When testing compatibility with production verifiers, create a controlled test suite in an isolated environment; never grant production signing rights to test runners.

## 6. Separation by Issuer and Tenant

An issuer defines a token origin boundary. Each issuer should have its own key set and trust configuration, even when multiple issuers share an identity product or hostname.

### 6.1. Multiple Issuers on the Same Platform

Example:

| Issuer | JWKS | Key |
| --- | --- | --- |
| `https://identity.example.test/realm-a` | Realm A JWKS | RSA key A |
| `https://identity.example.test/realm-b` | Realm B JWKS | RSA key B |

Never assume two issuers share a key merely because they share a hostname. Paths, realms, or tenants can establish separate trust domains. Verifiers must:

1. Identify permitted issuers from configuration.
2. Fetch the JWKS bound to that issuer.
3. Look up `kid` strictly within that key set.
4. Verify the signature and exact `iss` match.
5. Validate audience and tenant context.

### 6.2. Should One Key Ever Be Shared Across Multiple Issuers?

Separate by default. Consider sharing only when:

- The issuers belong to the same administrative domain and trust boundary.
- There is a clear architectural justification, such as a single signing authority.
- Verifiers understand that a shared key does not merge issuers into one.
- `iss`, `aud`, token profile, and policy are still validated independently.
- Rotation/revocation workflows evaluate simultaneous impact on all issuers.

Even when public keys match, `iss` must still be checked. A valid signature proves only that the holder of the corresponding private key signed it—it does not identify which of the key-sharing issuers issued the token.

### 6.3. Tenant Separation in Multi-Tenant Systems

If each tenant is a separate issuer, use separate key pairs per tenant or a signing authority with strict authorization and tenant binding. If sharing a key:

- Tenants risk cross-tenant impact if the private key or signer is abused.
- Auditing struggles to trace signing origin if the signer omits tenant context.
- Revoking one tenant may force key replacement across all tenants.

For tenants requiring strong isolation, provision dedicated key resources and dedicated signing permissions. At very high tenant scale, a multi-tenant KMS design with policy/identity isolation can be built; you must prove Tenant A cannot request signatures in Tenant B's namespace.

## 7. Separation by Token Purpose and Token Profile

One issuer can issue multiple JWT types, each with distinct purpose, audience, claims, and lifetime. Sharing one key across all tokens introduces **token substitution** risk: a token valid in one context is replayed in another.

Example profiles:

| Token Profile | Intended Recipient | Typical Claims / Policy | Separation Direction |
| --- | --- | --- | --- |
| Access token | Resource server / API | `aud`, `scope`, short lifetime, issuer | Dedicated key/profile for access tokens |
| ID token | OIDC client / Relying Party | `aud` is client ID, flow-bound `nonce`, user authentication claims | Separate ID token verification policy; consider separate key |
| Service token | Internal service | Service audience, workload subject, narrow scopes | Separate service key/issuer or profile |
| Password reset token | Password reset endpoint | Subject, reset purpose, nonce or one-time state, very short TTL | Separate key or strong token purpose isolation |
| Email verification token | Email verification endpoint | Subject, verification purpose, expiration | Separate profile, never accepted at API access endpoints |
| High-risk transaction token | Specific business flow | Transaction ID, amount, audience, timestamp | Separate key/profile when risk warrants |

These are architectural recommendations; not every profile strictly requires a separate physical key pair. However, **verification policies must be separated** even when a key pair is shared.

### 7.1. Access Tokens vs. ID Tokens

In OpenID Connect, ID Tokens are issued to clients to convey user authentication details; access tokens are used to access resource servers. Both may be JWTs, yet they serve different purposes.

Verifiers must distinguish:

- Audience: ID Tokens target the client; access tokens target the resource server.
- Token profile and required claims.
- Timing rules and issuance flows.
- Where each token is permitted to appear.

Never accept an ID Token as an access token solely because its signature is valid or it shares the same issuer. Dedicated keys may be used for the two profiles to strengthen isolation; if a provider shares a key, the resource server must still enforce the access-token profile and audience.

### 7.2. One-Time or Special-Purpose Tokens

JWTs used for password resets, email verification, or sensitive transactions require explicit purpose control. Include:

- A dedicated or endpoint-specific audience.
- A purpose-identifying claim, such as `purpose`.
- Short TTL and server-side one-time state enforcement where required by business logic.
- Rejection of these tokens by general API access middleware.
- Separate keys if the impact of token substitution is high.

Adding a `purpose` claim alone is insufficient if the verifier does not enforce checking it. Profile separation must be enforced at verification time.

## 8. Separation by Cryptographic Purpose: Signing vs. Encryption

JWKs can represent keys for multiple JOSE operations. A key used for signing should not be arbitrarily reused for encryption, decryption, key wrapping, or key agreement.

| Purpose | Role | Typically Associated Metadata |
| --- | --- | --- |
| JWS signing | Compute signature/MAC | `use=sig`, `key_ops` includes `sign` |
| JWS verification | Verify signature/MAC | `use=sig`, `key_ops` includes `verify` |
| JWE encryption | Encrypt content or manage keys | `use=enc`, operation matching algorithm |
| JWE decryption | Decrypt or unwrap keys | `use=enc`, `key_ops` such as `decrypt` or `unwrapKey` per mechanism |
| Key agreement | Secret agreement | Matching key type/curve and ECDH/XDH algorithm |

With RSA, the same key family can support different signing or encryption algorithms, yet that does not justify using one key pair for both. Separating key pairs reduces the fallout if one algorithm, protocol, or component is compromised.

With EC/OKP, curves and algorithms serve distinct purposes. Never use ECDH/XDH keys as signing keys merely because their curve names appear related.

## 9. Separating Symmetric and Asymmetric Keys

HMAC and asymmetric signatures have distinct trust models:

| Attribute | HMAC | Asymmetric Signatures |
| --- | --- | --- |
| Signing material | Shared secret | Private key |
| Verification material | Same secret | Public key |
| Can verifiers mint tokens? | Yes, since they hold the secret | No, if they hold only the public key |
| Public JWKS distribution | Never publish `oct.k` | May publish public JWK |
| Trust boundary | Every secret holder can generate MACs | Only the private key holder can sign |

When multiple independent verifiers exist, asymmetric signatures generally make privilege containment easier. With HMAC, never reuse one secret across multiple issuers or environments; every verifier group holding the secret must be treated as capable of issuing tokens.

Never reuse the same key bytes between HMAC and asymmetric algorithms, or between HMAC and encryption. Sharing a Base64/JWK representation does not make those purposes equivalent.

## 10. Key Separation and Domain Separation

**Key separation** means using distinct keys for distinct purposes or trust domains. **Domain separation** ensures that a single cryptographic primitive or workflow cannot be confused across contexts by binding distinct labels/context into inputs or derivation steps.

Example context labels:

~~~text
issuer = https://id.example.test/
environment = production
purpose = access-token-signing
algorithm = RS256
~~~

These values can be used in registries, policies, audits, and governance workflows to prevent confusion. They do not create real key separation on their own if everything still points to the same private key and identical signing permissions.

### 10.1. Prefer Independent Keys

By default, generate independent keys using a CSPRNG or KMS/HSM key generation:

- Separate access-token signing keys from ID-token signing keys when isolation is needed.
- Separate production keys from staging keys.
- Separate signing keys from encryption keys.
- Separate issuer A keys from issuer B keys when issuers are distinct trust domains.

Never slice bytes from a master private key to construct child RSA/EC keys manually. Never derive private scalars or RSA parameters via ad-hoc string splitting or transformations.

### 10.2. When to Use a KDF

For certain symmetric key designs, a standard KDF such as HKDF may derive subkeys from a root secret. When doing so:

- Use an approved KDF and hash function.
- Use distinct salt and context/info values per purpose, issuer, and environment.
- Ensure every context label is unique, stable, and governed.
- Never use the master secret directly as an HMAC/JWE key.
- Manage lifecycle and revocation of the master secret; if the master leaks, all derived subkeys may be compromised.
- Use vetted KDF implementations in libraries/KMS; never invent custom derivation algorithms.

A KDF does not replace key management workflows and is not a general way to derive RSA/EC/OKP private keys from an arbitrary secret. For asymmetric JWT keys, prefer generating independent key pairs inside KMS/HSM.

## 11. Mapping Matrix: Issuer, Profile, Algorithm, and Key Resource

A governance registry can express bindings as follows:

| Environment | Issuer | Profile | Algorithm | Key Resource/Version | `kid` | JWKS Scope |
| --- | --- | --- | --- | --- | --- | --- |
| Production | Issuer A | Access | RS256 | KMS key A / v4 | `a-access-v4` | Issuer A |
| Production | Issuer A | ID | ES256 | KMS key B / v2 | `a-id-v2` | Issuer A |
| Production | Issuer B | Service | EdDSA | HSM key C / v1 | `b-service-v1` | Issuer B |
| Staging | Issuer A | Access | RS256 | KMS key D / v3 | `stg-a-access-v3` | Staging A |

This registry serves as the policy governance source, not necessarily the JWKS JSON itself. A JWK contains only public parameters and appropriate metadata; key resource IDs, owners, environments, and states can live in the key management system.

Constraints to enforce:

- A `kid` must map uniquely to a single key material within the issuer/JWKS scope.
- Key resources must belong to the exact environment, issuer, and purpose.
- Algorithms must be allowlisted and compatible with key type/curve.
- Signers may use only the active key version for the corresponding profile.
- Verifiers trust only the configured issuer's JWKS and validate the token profile.
- Never fall back automatically to another profile's key when the expected key is missing.

## 12. Separating Permissions in KMS/HSM

Separating key resources while IAM lets every workload sign with every key achieves no real isolation.

| Principal | Permissions to Grant | Permissions to Deny |
| --- | --- | --- |
| Production access-token signer | Sign using designated production access key | Sign with ID, staging, or encryption keys |
| ID-token signer | Sign using ID-token key/profile | Sign with other access/service keys unless approved |
| Staging signer | Sign using staging keys | Any access to production keys |
| JWKS publisher | Read public parameters and publish public JWKs | Export private keys or invoke signing |
| Verifier/API | Read public JWKS and verify locally | Invoke signing or read unnecessary HMAC secrets |
| Key administrator | Create, rotate, disable, manage policy per workflow | Routine daily token issuance |
| Auditor | Read audit records | Sign, export private keys, or modify audit logs |

Policies must constrain both resources and operations. If one service holds `sign` permission across all keys in an account/project, creating separate keys per issuer will not stop that service from signing on behalf of another issuer.

## 13. Separating JWKS and Trust Configurations

Key separation works only when verifiers know which issuer and profile a key set belongs to.

### 13.1. Dedicated JWKS Endpoints

For independent issuers, publish separate JWKS endpoints—or at least maintain explicit endpoint/metadata mappings:

~~~text
Issuer A -> metadata A -> JWKS A -> keys A
Issuer B -> metadata B -> JWKS B -> keys B
Staging  -> metadata staging -> JWKS staging -> keys staging
~~~

Never combine keys from all issuers into a single shared JWKS and rely solely on `kid` to distinguish them. One JWKS may contain multiple keys for the same issuer, yet distribution must preserve origin boundaries.

### 13.2. When Infrastructure Requires a Shared Endpoint

A shared endpoint may serve multiple issuers on a platform, provided tenant/issuer mapping is strictly controlled:

- Each issuer has an exact identifier and separate policy.
- The endpoint never returns private material.
- Callers cannot select a tenant key arbitrarily via an unauthenticated parameter.
- The verifier still identifies the issuer first, then selects solely from keys belonging to that issuer.
- Caches and audits preserve tenant/issuer context.

A shared endpoint is an infrastructure deployment choice; it does not collapse multiple issuers into one trust domain.

### 13.3. Never Treat `kid` as a Global Identifier

`kid` need only be unique within the key set/issuer scope queried by the verifier. Two issuers can both have `kid="key-01"`. Internal caches or registries should use composite keys such as:

~~~text
environment + issuer + token profile + kid
~~~

Never cache solely by `kid`, and never scan keys across all issuers to see which signature passes.

## 14. Migration Workflow: From One Shared Key to Separated Keys

Legacy systems may use a single key pair across all tokens or all environments. Never switch everything at once without inventorying verifiers and unexpired tokens.

### Phase 1 — Inventory

1. List all issuers, tenants, environments, token profiles, and audiences.
2. Identify key resources/versions, `kid` values, algorithms, and where private material resides.
3. List all signers, verifiers, JWKS consumers, caches, and offline clients.
4. Determine maximum token lifetimes, clock skew, and special flows.
5. Identify compatibility constraints with external systems.

### Phase 2 — Provision New Key Sets

1. Create independent keys for each domain to be separated.
2. Assign new `kid` values; never reuse old `kid` values.
3. Apply distinct IAM/key policies.
4. Generate public JWKs and verify algorithms/curves.
5. Publish the new keys in the JWKS for the exact issuer/profile.

### Phase 3 — Cut Over Signers

1. Migrate one issuer/profile or environment in controlled batches.
2. Confirm verifiers have loaded the new public keys.
3. Sign new tokens with the new key version and matching `kid`.
4. Monitor verification errors, audience/profile mismatches, and rejected requests.

### Phase 4 — Overlap Period

During transition, verifiers may need to trust both old and new keys. However:

- Keep the old key strictly scoped to the issuer/profile that used it.
- Never use the old key as a fallback for arbitrary tokens.
- Never probe keys from other environments.
- Track which tokens are still signed with the old key.
- Define the overlap end time based on token lifetime and policy.

### Phase 5 — Retire the Old Key

1. Stop signing with the old key.
2. Wait for old tokens to expire within the approved window, assuming no security incident.
3. Remove the old public key from JWKS or transition it to untrusted per policy.
4. Revoke signing rights, handle backups, and destroy private material once permitted.
5. Remove legacy shared configurations and confirm verifiers no longer depend on them.

If the old key is compromised, skip normal overlap and execute emergency revocation.

## 15. Incident Handling and Blast Radius Containment

When a key is compromised, clean key separation confines incident response:

| Incident | Response Scope with Key Separation |
| --- | --- |
| Staging key leaked | Revoke staging key; production keys remain untouched if no other trust link exists. |
| Issuer A key leaked | Block Issuer A's `kid`/key; Issuer B continues unaffected with independent keys. |
| ID token key leaked | Revoke ID token profile; access tokens can continue if using separate keys and policies. |
| Encryption key leaked | Address encrypted data and key encryption; independent signing keys are unaffected. |
| Signer workload compromised | Revoke that workload's identity and signing rights; audit tokens issued during compromise. |

Response steps:

1. Identify the key resource, version, `kid`, issuer, environment, and profile.
2. Revoke compromised principals or signing rights.
3. Mark the key/`kid` untrusted at verifiers.
4. Update JWKS and caches via emergency mechanisms.
5. Generate replacement keys inside a clean trust domain.
6. Assess issued tokens; invalidate sessions or require re-authentication as needed.
7. Confirm no other issuers/environments share the affected key or permissions.

Where domains shared keys, impact can propagate further than expected. Never assume removing a key from one endpoint purges caches or statically configured verifiers.

## 16. Verifying That Key Separation Boundaries Are Enforced

Do not merely review diagrams. Test both allowed and prohibited cases.

| Test Case | Expected Result |
| --- | --- |
| Production token signed by production key with valid issuer/audience/profile | Accepted if all claims and policies pass. |
| Staging token sent to production API | Rejected due to disallowed issuer/audience/profile. |
| Issuer A token signed with Issuer B key | Rejected; no cross-issuer key lookup. |
| ID token sent to resource server as access token | Rejected per token profile/audience. |
| Access token sent to OIDC client as ID token | Rejected per profile and audience. |
| Encryption key used to verify JWS | Rejected due to wrong key purpose/policy. |
| Access token signer requests signature with ID token key | Denied by KMS/HSM policy. |
| Staging workload calls production key | Denied by IAM/KMS policy. |
| `kid` absent from issuer's JWKS | Rate-limited refresh if policy permits, then rejected. |
| Two issuers share the same `kid` | Each issuer queries strictly its own key set. |
| Revoked key remains in cache | Deny/revocation policy still blocks that key. |

Include these negative tests in periodic security testing and integration tests across issuer, JWKS publisher, and verifiers.

## 17. Common Anti-Patterns

| Anti-Pattern | Consequence | Remediation |
| --- | --- | --- |
| Sharing private keys between production and staging | A staging leak compromises production. | Separate key resources, IAM, issuers, and JWKS. |
| One key for all tenants | A single-tenant incident impacts all tenants. | Separate per tenant or use a signer with verified policy isolation. |
| One key for access tokens and ID tokens without profile separation | Raises token substitution risk. | Separate keys where appropriate and always separate verifier policy/audience. |
| Using signing keys for JWE encryption | Conflates purposes and worsens fallout if one mechanism weakens. | Use dedicated keys for signing and encryption. |
| Sharing one HMAC secret across many services | Every verifier can forge tokens. | Limit consumers, split secrets, or switch to asymmetric signatures. |
| Changing `kid` while keeping the same key material | Metadata gives the illusion of a new key while key bytes remain unchanged. | Generate new key material and assign a new `kid`. |
| Using global `kid` values | Collisions across issuers or tenants. | Identify keys by issuer/environment/profile plus `kid`. |
| Separate keys exist but IAM allows every service to sign with every key | No real isolation in practice. | Bind principal, operation, and key resource in policies. |
| Merging all keys into one JWKS without issuer mapping | Verifiers easily pick the wrong key. | Separate JWKS and trust mappings per issuer. |
| Rotating keys without inventorying verifiers | New tokens are rejected or old keys remain trusted too long. | Inventory consumers, pre-publish, bound overlap, and retire. |

## 18. Comprehensive Architecture Example

Suppose an organization operates production and staging; production has one issuer for users and one issuer for service-to-service traffic.

~~~mermaid
flowchart TB
    subgraph PROD["Production trust boundary"]
      P1["User issuer"] --> PK1["User signing key"]
      P2["Service issuer"] --> PK2["Service signing key"]
      PK1 --> JW1["User JWKS"]
      PK2 --> JW2["Service JWKS"]
      JW1 --> PV1["User/API verifiers"]
      JW2 --> PV2["Service verifiers"]
    end
    subgraph STG["Staging trust boundary"]
      S1["Staging issuer"] --> SK1["Staging signing key"]
      SK1 --> JW3["Staging JWKS"]
      JW3 --> SV["Staging verifiers"]
    end
    STG -. "No production trust" .-> PROD
~~~

Constraints:

- Production user issuer and service issuer have dedicated key resources, audiences, and profiles.
- Staging has its own issuer, key resource, workload identity, and JWKS.
- Production verifiers do not register the staging issuer.
- User/API verifiers accept only the access-token profile targeting their audience.
- Service verifiers accept only the service-token profile.
- Each signer can invoke only its corresponding key resource.
- The JWKS publisher holds permission solely to fetch public parameters.

If a staging workload is compromised, the attacker cannot use its identity to invoke production keys, and staging tokens will not be accepted by production verifiers.

## 19. Key Separation Design Checklist

**Partitioning**

- [ ] Production, staging, test, and development have separate key resources.
- [ ] Each issuer/tenant has clear trust mapping and JWKS scope.
- [ ] Access, ID, service, and special-purpose tokens have distinct profiles.
- [ ] Signing, encryption, key wrapping, and key agreement use purpose-built keys.
- [ ] HMAC secrets are never shared beyond the necessary trust domain.

**Permissions and identifiers**

- [ ] Workloads can sign solely with designated key resources/versions.
- [ ] Signer, JWKS publisher, verifier, and key administrator roles are separated.
- [ ] Key IDs are never reused and map accurately to key material/versions.
- [ ] Caches and lookups retain environment, issuer, and profile context.

**Verifier**

- [ ] Issuer matches the exact trust registry.
- [ ] JWKS is fetched from the issuer-bound endpoint.
- [ ] `kid`, `alg`, `kty`, `use`, `key_ops`, and curve are compatible.
- [ ] Audience, token type/profile, timestamps, and claims are validated.
- [ ] No fallback to keys of another issuer, tenant, or environment.

**Lifecycle**

- [ ] Independent rotation per key domain.
- [ ] Bounded overlap and retirement plan.
- [ ] Emergency revocation blocks keys even before caches expire.
- [ ] Migration from shared keys includes inventory and negative tests.
- [ ] Audits trace issuer, profile, principal, and key version.

## 20. Reference Standards

- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): `use`, `key_ops`, `kid`, `alg` members and JWKS structure.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): protected header and JWS signatures.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): JOSE algorithms and key types.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): `iss`, `aud`, `exp`, `nbf` claims and JWT structure.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): algorithm verification, issuer/audience validation, and preventing token substitution.
- [RFC 5869 — HMAC-based Extract-and-Expand Key Derivation Function (HKDF)](https://www.rfc-editor.org/rfc/rfc5869): deriving subkeys and using context/info in domain separation designs.
- [NIST SP 800-57 Part 1 Rev. 5 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): cryptographic key lifecycle management and usage scoping.

**Remember:** separate keys by environment to prevent staging from affecting production; by issuer/tenant to bound token origin; by token profile to mitigate token substitution; and by cryptographic purpose to avoid improper key reuse. Separation is effective only when key resources, IAM, `kid`, JWKS, issuer binding, and verifier policies all enforce the same boundary.
