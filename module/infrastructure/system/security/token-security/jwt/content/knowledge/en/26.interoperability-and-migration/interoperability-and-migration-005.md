# Changing Claims Schemas Using Versioning and Transition Windows

## 1. Why Does a Claims Schema Need Version Management?

JWTs commonly carry claims issued by an issuer so a Resource Server or downstream service can make decisions. Over time, data models and business requirements evolve: claim names are standardized, data types are corrected, permissions become more granular, tenant attributes are added, or a legacy field is replaced by a new structure.

For example, the first version of an access token might contain:

~~~json
{
  "iss": "https://identity.example",
  "sub": "user-123",
  "aud": "orders-api",
  "tenant": "tenant-17",
  "roles": ["reader", "operator"],
  "exp": 1893459600
}
~~~

After standardizing the authorization model, the issuer wants to emit:

~~~json
{
  "iss": "https://identity.example",
  "sub": "user-123",
  "aud": "orders-api",
  "tenant_id": "tenant-17",
  "permissions": ["orders:read", "orders:update"],
  "https://identity.example/claims_version": 2,
  "exp": 1893459600
}
~~~

Both tokens can be cryptographically valid JWTs yet follow different claims schemas. A consumer that only understands `tenant` and `roles` may fail to process the new token; a consumer that only understands `tenant_id` and `permissions` may reject the old token or misinterpret permissions.

The problem becomes harder in distributed systems:

- The issuer runs multiple instances or regions and does not switch versions simultaneously.
- Multiple Resource Servers are deployed independently and upgrade at different speeds.
- Previously issued tokens remain valid after the new schema rolls out.
- Old refresh tokens may continue minting access tokens in the old schema if issuer policy has not changed.
- Some consumers process messages or assertions later than token issuance time.
- Application rollbacks can bring back an older consumer while new-schema tokens are still circulating.

**Claims version management** defines the structure, data types, and semantics of claims permitted within a token profile. A **transition window** is a controlled period during which the issuer and consumers coordinate support for related versions so upgrades occur without verification or authorization gaps.

The goal is not merely parsing JSON. Consumers must understand the exact meaning of the data, enforce the right permissions, and explicitly reject unsupported schemas.

## 2. Distinguishing Claims Schema Version from Other JWT Versions

A system has several kinds of versioning, each solving a different concern.

| Concept | Question answered | Example |
| --- | --- | --- |
| JWT/JWS/JWE serialization | By what structure is the token represented or protected? | JWS Compact, JWE Compact |
| JOSE algorithm | Which algorithm is used to sign/MAC or encrypt? | `ES256`, `RS256`, `A256GCM` |
| Signing key version | Which key generated the signature? | `kid` = `signing-k2` |
| Issuer | Who issued the token? | `iss` |
| Token profile/type | Which credential type is this token? | OAuth access token, ID token, assertion |
| Audience | Which resource is the token intended for? | `aud` = `orders-api` |
| Claims schema version | Which structure and semantics do the claims follow? | `claims_version` = 2 |
| API version | Which consumer endpoint or API contract is called? | `/v2/orders` |

Changing the claims schema does not necessarily require changing the signing algorithm, signing key, JWS/JWE format, or API URL. Conversely, rotating a signing key does not automatically increment the claims schema version.

A token with a new `kid` can still carry the old schema. A token with claims schema v2 can still be signed with the key used for v1. Therefore, never use `kid`, `iat`, API path, or issuer name to infer the schema version.

### Version Belongs to the Token Profile

One issuer may issue multiple token types with different claims: access tokens for Orders API, access tokens for Payments API, ID tokens for clients, or service-to-service assertions. Do not assume the same version number shares identical semantics across all profiles.

The contract should scope versioning by at least:

- Issuer/trust profile.
- Token type/profile.
- Audience or resource.
- Claims schema version.
- Required, optional, and forbidden claims.

For instance, schema version 2 of an Orders API access token does not automatically mean schema version 2 of an ID token or Payments API token is identical.

## 3. Choosing How to Represent the Claims Version

JWT does not define a universal registered claim for versioning all application schemas. Systems must agree on an extension claim and document its semantics.

One option is a collision-resistant claim name, such as:

~~~json
{
  "https://identity.example/claims_version": 2
}
~~~

The URI in the example is illustrative; systems should use a namespace controlled by the organization. Another custom name may be chosen per profile, provided issuer and consumers agree and avoid collisions with registered claims or third-party claims.

### Rules for the Version Field

- Use a fixed data type, such as a positive integer.
- Clarify whether it is a major schema version or a full version.
- Specify whether the version applies to the entire claims set or only one namespace.
- Specify whether the version is mandatory on every token in the profile.
- Define handling for tokens missing the version and for unsupported versions.
- Never reuse the same version number for two different structures or semantics.
- Never alter the meaning of an already-released version.

Examples in this guide use positive integer `2` as the major schema version. Backward-compatible additions may stay within the same major version if the contract states consumers must ignore unknown optional claims. Incompatible changes must increment the major version.

If the organization must record minor versions as well, a formatted string like `2.1` may be used, provided all consumers parse the exact same grammar. Never mix numbers, strings, floats, or different data types for the same version claim.

### Do Not Use Version as a Substitute for Verification

The version only tells the consumer which schema to apply. It does not prove the token is trustworthy. Consumers may rely on the version claim only after the token has passed signature/MAC verification or authenticated JWE decryption, as well as issuer, audience, expiration, and token profile checks.

A parser may pre-read the version to select a validator from a bounded list, but unverified values must never trigger discovery, fetch schemas from arbitrary URLs, or alter trust configuration. After verification, re-check the version and apply the exact configured validator.

## 4. Classifying Compatible vs. Incompatible Changes

Not every claims change requires bumping the major version. Distinguish structural changes from semantic changes.

| Change type | Example | Typical compatibility |
| --- | --- | --- |
| Adding an optional claim | Adding `locale` or `department_id` ignored by older consumers | Potentially compatible if schema allows unknown optional claims |
| Adding a required claim | New consumer requires `tenant_id` for authorization | Incompatible with consumers not yet supporting it |
| Renaming a claim | `tenant` to `tenant_id` | Incompatible if the old name is dropped immediately |
| Changing data type | `roles` from string to array | Incompatible |
| Changing structure | Permission object to permission array | Incompatible |
| Narrowing or broadening semantics | `role=admin` changes meaning or grants cross-tenant rights | Semantic change; treat as a breaking change |
| Changing unit or format | Timestamp from seconds to milliseconds | Incompatible without a conversion contract |
| Changing semantics of existing claim | `sub` switches from user ID to account ID | Severe breaking change |
| Removing an old claim | Dropping `roles` after migrating to `permissions` | Safe only once all old consumers no longer need it |

### Adding a Claim Is Not Always Safe

One consumer may reject all unknown claims due to strict schema validation. Another may ignore new claims. Thus, "adding a field" is compatible only if the consumer contract explicitly specifies how unknown optional claims are handled.

Conversely, consumers must never ignore a claim that the schema marks as mandatory for security decisions. If a consumer does not understand a version or a required field, it must reject the token per policy.

### Never Change Meaning Under the Same Name

If `roles` previously meant system-wide roles, do not silently change it to per-tenant roles. Even though the JSON type is unchanged, authorization semantics have shifted, risking privilege escalation or erroneous denials.

When semantics change, introduce a new claim or a new major schema version; document the migration path and the retirement date for the old claim.

## 5. Writing the Schema Contract Before Changing the Issuer

Before implementation, produce a schema document for each issuer/profile/version. The contract should specify:

| Attribute | Must specify |
| --- | --- |
| Schema identifier/version | Which version and its scope |
| Issuer/profile/audience | Which tokens must conform to the schema |
| Claim name | Exact claim name and namespace |
| JSON type | String, integer, boolean, array, object, or null if permitted |
| Required/optional | Whether mandatory |
| Meaning | Business and authorization semantics |
| Constraints | Format, range, allowed values, cardinality |
| Absence/null semantics | How missing field differs from `null` value |
| Unknown claims | When consumers must ignore vs. reject |
| Deprecation | When issuance stops and when support is removed |
| Examples | Valid tokens, invalid tokens, and edge cases |

JSON Schema or an internal schema registry can describe structure, but JSON Schema alone does not define complete token security semantics. Supplement it with rules for issuer, audience, token type, lifetimes, scopes, tenants, and how claims interact in policy.

### Abbreviated Schema Contract Example

~~~yaml
profile: orders-access-token
issuer: https://identity.example
audience:
  - orders-api
claims_version: 2
required:
  - iss
  - sub
  - aud
  - exp
  - https://identity.example/claims_version
  - tenant_id
  - permissions
properties:
  tenant_id:
    type: string
    non_empty: true
  permissions:
    type: array
    items:
      type: string
    unique_items: true
unknown_claims:
  optional: ignore
  security_critical: reject_if_unsupported
~~~

This is an illustrative contract description, not a ready-to-use standard JSON Schema. In real schemas, use your chosen tool's exact syntax and validate both data types and semantics.

## 6. Designing Consumers to Support Multiple Versions

During the transition window, new consumers often need to read both the old and new schemas. Rather than scattering version conditionals throughout business logic, build a translation layer from each schema version into a unified internal principal model.

~~~mermaid
flowchart TD
    A["Verified JWT"] --> B["Read claims_version"]
    B --> C{"Version supported?"}
    C -->|"v1"| D["Validator v1"]
    C -->|"v2"| E["Validator v2"]
    C -->|"No"| F["Reject unsupported schema"]
    D --> G["Map to Canonical Principal"]
    E --> G
    G --> H["Authorization and business logic"]
~~~

Example internal model:

~~~text
CanonicalPrincipal {
    issuer
    subject
    audience
    tenantId
    permissions
    issuedAt
    expiresAt
    tokenProfile
}
~~~

The v1 adapter can map `tenant` and `roles` to `tenantId` and `permissions` via a defined mapping. The v2 adapter reads `tenant_id` and `permissions` directly.

### Mappings Must Have Explicit Semantics

For example, if role `operator` in v1 maps to permission `orders:update` in v2, verify that the old and new privileges are truly equivalent in every context. Never map a role to a broader permission just to make migration easier.

If a safe mapping does not exist, the consumer must reject v1 tokens for that action or require a new token. Never grant broader default privileges when a claim is absent.

### Do Not Pass Raw Claims Across All Layers

After validation, construct a typed principal retaining only required fields. The authorization layer should operate on the canonical model without needing to know v1/v2 claim names. This makes it straightforward to delete migration code once the transition window closes.

## 7. Expand, Migrate, Contract: A Safe Transition Sequence

A common workflow consists of three phases.

### Phase A — Expand Consumers

First deploy consumers capable of understanding both old and new versions:

- Keep the v1 validator active.
- Add the v2 validator and mapping to the canonical principal.
- Test v1 and v2 tokens using test vectors.
- Roll out across all services, instances, and regions.
- Confirm no v1-only consumers remain before the issuer starts issuing v2.

During this phase the issuer still emits v1. Consumer support for v2 does not force the issuer to switch immediately.

### Phase B — Migrate Issuer

Once consumers are ready:

- Update the issuer to issue v2 for the selected profile.
- Optionally canary on a subset of clients or audiences if policy allows.
- Monitor token ratios by version, validation failures, and authorization decisions.
- Maintain v1 reading capability throughout the transition window.
- Ensure all issuer instances/regions emit consistent versions per rollout policy.

If there are multiple issuers or profiles, migrate in controlled batches. Never let two instances of the same issuer emit different schemas arbitrarily for the same client/audience without a compatibility plan.

### Phase C — Contract Old Schema

Remove v1 only after:

- The issuer has stopped issuing v1 across all instances/regions.
- No refresh flow or batch job continues issuing v1.
- All v1 tokens have expired according to the calculated upper bound.
- Consumer metrics show zero v1 requests over a sufficiently long observation window.
- Legacy consumers have been upgraded or removed from routing.
- Runbooks and rollback plans no longer require restoring a v1-only consumer.

Only then remove the v1 validator, legacy claim mappings, and migration-only test vectors if no longer needed for regression/security testing.

## 8. Dual-Read and Dual-Write When Renaming or Restructuring Claims

A common transition pattern is supporting old and new claims in parallel for a short period.

### Dual-Read

Consumers understand both old and new names:

~~~text
if claims_version == 1:
    tenantId = claims["tenant"]
    permissions = mapLegacyRoles(claims["roles"])

if claims_version == 2:
    tenantId = claims["tenant_id"]
    permissions = claims["permissions"]
~~~

This is preferred when the version claim is present and explicit. Do not infer schema merely by "whichever field is present, read that field" if both fields might appear together or have differing semantics.

### Dual-Write

The issuer may emit both old and new claims in transition tokens:

~~~json
{
  "tenant": "tenant-17",
  "tenant_id": "tenant-17",
  "roles": ["reader"],
  "permissions": ["orders:read"],
  "https://identity.example/claims_version": 2
}
~~~

Dual-write is appropriate only when:

- Old and new values have a verified equivalent mapping.
- Legacy consumers still require the old claim.
- New consumers have clear precedence rules favoring the new claim.
- If both claims appear with conflicting values, consumers reject or alert per policy rather than arbitrarily picking one.
- Added token size and sensitive data stay within limits.
- An explicit end date exists for dual-write.

Never dual-write two claims with different meanings just because their names look similar. In particular, never emit both legacy roles and new permissions if the mapping could widen privileges without approval.

### The Version Claim Must Dictate the Validator

If a token declares `claims_version` = 2 yet contains only v1 claims, the consumer must not silently fall back to v1. This token violates schema v2. Automatic fallback can hide issuer bugs or let attackers exploit parsing differences across consumers.

## 9. Defining a Bounded Transition Window

Support for legacy schemas must not remain open indefinitely. Compute the transition window from when the issuer stops emitting the old version plus the token's maximum lifetime.

Let:

- `T_stop`: the last timestamp at which the issuer is allowed to issue v1 tokens.
- `L_max`: maximum lifetime of a v1 token from issuance.
- `S_clock`: accepted clock skew.
- `P_config`: margin for policy/version configuration propagation and stale config cache expiration if consumers cache configuration.

A conservative bound can be written:

~~~text
T_remove_v1 >=
    T_stop
    + L_max
    + S_clock
    + P_config
~~~

This is a planning model, not a mandatory protocol formula. Consumer rollout is a prerequisite that must finish before `T_stop`: every consumer receiving tokens must support the new version before the issuer stops emitting v1. `P_config` accounts only for policy/cache propagation delays remaining after that milestone. Components should be measured or specified per real architecture; avoid double-counting overlapping durations.

### Account for Refresh Tokens and Delayed Issuance Flows

If old refresh tokens still allow minting v1 access tokens, stopping v1 issuance on one instance is insufficient. You must:

- Switch issuance policy across all Authorization Server instances/regions.
- Define whether old refresh tokens mint the new schema or require re-authentication.
- Ensure batch jobs, token exchange, and service assertions do not keep emitting v1.
- Account for configuration cache durations and issuer rollout time.
- Record the final v1 issuance timestamp per issuer/profile.

If the issuer cannot tell which version a token was issued under, use `iat`, the version claim, or controlled issuance metadata for observability. Do not infer version purely from timestamps if delayed legacy issuance or clock skew can occur.

### Do Not Abruptly Shorten Token Lifetimes

During migration, shortening `exp` on newly issued tokens can help shrink future transition windows, but it does not change already-issued tokens. If v1 must be revoked earlier than natural expiration, use denylists, introspection, session versioning, or policy blocking the old version after an effective time, and assess the impact on users and all consumers.

## 10. Handling Missing Versions and Unsupported Versions

A token missing a version may be a legacy token issued before the version claim was introduced, or a non-compliant token. Handling must be specified explicitly per issuer/profile.

Options include:

- **Explicit legacy profile:** only a configured issuer/profile allows versionless tokens to be treated as v1 for a bounded period.
- **Reject missing version:** applied when the version claim is mandatory from the start.
- **Sunset legacy support:** after the cutover date, tokens missing the version are rejected.

Never apply a blanket rule "if version is missing, assume the latest version." Doing so can misinterpret old tokens under the new schema and assign wrong permissions.

### Unknown Version

If version is `3` while the consumer supports only v1/v2:

- Reject with a reason code such as `UNSUPPORTED_CLAIMS_VERSION`.
- Log the verified issuer alias, audience, token profile, and version safely.
- Do not bypass validation and guess claim meanings.
- Alert if an unknown version appears ahead of a scheduled rollout.

If the version claim has the wrong type, is negative, an invalid float, or exceeds parser limits, reject during schema validation. Do not coerce strings to integers unless the contract permits it.

## 11. Changing Permission Semantics Requires Greater Care Than Renaming Fields

Changing authorization claims can silently escalate or restrict a principal's rights without changing signatures or token lifetimes.

Example v1:

~~~json
{
  "roles": ["operator"]
}
~~~

V1 might define role `operator` as permitted to update orders belonging only to the current tenant. If v2 switches to:

~~~json
{
  "permissions": ["orders:update"]
}
~~~

the consumer must continue enforcing tenant and ownership constraints. Having permission `orders:update` does not by itself prove the subject can update all orders across tenants.

When migrating roles to permissions:

1. Enumerate the semantics and scope of every legacy role.
2. Define equivalent new permissions and resource constraints.
3. Test positive and negative cases.
4. Compare v1/v2 authorization decisions on the same test dataset.
5. Monitor decision diffs during canary.
6. Switch the issuer only after the mapping is approved.
7. Never grant default permissions when a mapping is missing or unclear.

A schema migration can pass JSON parsing cleanly yet still be insecure if permissions are mapped too broadly.

## 12. Compatibility Across Multiple Issuers and Consumers

In cross-organization environments, issuers and consumers upgrade independently. Maintain a support matrix rather than assuming all components move in lockstep.

Example:

| Component | v1 | v2 | Role in transition |
| --- | --- | --- | --- |
| Current Issuer A | Issues | Does not issue | Continues v1 before cutover |
| Upgraded Issuer A | Can stop | Issues | Migrates per rollout |
| Legacy consumer | Reads | Cannot read | Must be drained from routing before v2 issuance |
| New consumer during expand | Reads | Reads | Supports both versions |
| Consumer after contract | Does not read | Reads | Works only with v2 |
| Partner consumer | Per contract | Per contract | Requires separate readiness confirmation and deadline |

With multiple issuers, sharing `claims_version` = 2 does not guarantee identical schemas. Versions must be scoped to an issuer/profile or defined schema identifier. Two issuers may both have a `tenant_id` claim with different formats or semantics; never merge them into one schema simply because the field names match.

### Consumers Supporting Limited Versions

Each consumer should advertise its supported version set. Issuers should only emit versions that all target consumers can process. If an audience is shared across services, identify every actual recipient service and confirm version readiness across the entire chain.

Never widen a token's audience just to avoid maintaining a compatibility matrix.

## 13. Rollback When a Schema Migration Fails

Rollback must be planned before switching the issuer. Once v2 tokens are issued, they can remain valid for their entire granted lifetime.

Principles:

- Consumers supporting v1/v2 should keep supporting v2 while the issuer rolls back to v1.
- Never roll back a consumer to v1-only while v2 tokens can still arrive.
- If v2 has a semantic flaw, emergency policy can block v2, accepting the impact of rejecting unexpired v2 tokens.
- When rolling back the issuer, verify all instances/regions stop issuing v2 under the same policy.
- Never reuse version number `v2` for a different schema once already issued.
- Track issued v2 tokens and know when they expire or are revoked.

If v2 has already been issued to clients and a consumer fails, the safe rollback is typically restoring v1/v2-compatible consumers or fixing the adapter. Do not assume reverting the issuer to v1 makes existing v2 tokens disappear.

## 14. Separating Schema Versioning from Key Rotation and Token Revocation

These three activities may occur close in time, yet must be managed independently:

- **Schema migration:** changing claims structure/semantics.
- **Key rotation:** changing signing or encryption keys, typically via `kid` and JWKS.
- **Token revocation:** changing acceptance status of tokens/sessions/families.

For example, an issuer can roll out schema v2 while still using the current signing key, and later rotate keys while continuing to emit schema v2. The two rollouts need separate telemetry and rollback paths.

Never use `kid` to identify schema version, never treat schema v2 as proof that a token was signed with a new key, and never revoke all tokens just because the schema version increased unless policy requires it.

If schema v1 has a severe authorization flaw, early rejection of v1 may be necessary. In that case it is a security-driven deprecation/revocation policy requiring notification, scope assessment, and enforcement across all Resource Servers.

## 15. Compatibility and Transition Window Testing

Test structure, semantics, and deployment behavior. Use test tokens signed with test keys, never production credentials.

| Scenario | Expected outcome |
| --- | --- |
| Valid v1 token to v1/v2 consumer | Verified and mapped to canonical principal |
| Valid v2 token to v1/v2 consumer | Verified and mapped to canonical principal |
| Valid v2 token to v1-only consumer | Explicitly rejected, no fallback to v1 |
| Versionless token in legacy window | Processed only per configured legacy profile |
| Versionless token after sunset | Rejected |
| Token with unsupported version | `UNSUPPORTED_CLAIMS_VERSION` |
| Version with wrong type or out-of-range value | Rejected by schema validation |
| Version v2 containing only v1 claims | Rejected as non-compliant with v2 |
| Dual-write with equal values | Consumer applies defined precedence |
| Dual-write with conflicting values | Rejected or alerted per policy; no arbitrary choice |
| Unknown optional new claim | Handled per unknown-claim policy |
| Missing required claim | Rejected |
| v1/v2 permission mapping | Equivalent authorization decisions per approved policy |
| Unexpired v1 token after issuer cutover | New consumer still processes during transition window |
| Old refresh token after cutover | Issuer issues new version or forces re-auth per policy |
| One region still emitting v1 | Detected by alert and rollout gate |
| Issuer rollback after v2 issued | Consumers still accept valid unexpired v2 tokens |
| Schema version and `kid` change independently | Validator selects right schema and right key per policy |
| Token with valid issuer but mismatched profile/version | Rejected per profile, no automatic schema switching |

### Test Authorization, Not Just JSON Parsing

For each version, verify:

- Subject and tenant map accurately.
- Permissions do not escalate unintentionally.
- Missing claims do not grant default permissions.
- `null`, empty array, `false`, and zero have explicit semantics.
- Resource ownership and tenant boundaries remain enforced.
- Old-version tokens cannot be used on other audiences.
- Unknown versions cannot bypass the validator.
- Consumers never consume claims before signature verification.

## 16. Monitoring Migration with Metrics and Rollout Gates

To know when the transition window can close, monitor by issuer, profile, audience, version, service, and region.

Suggested metrics:

~~~text
jwt_claims_version_total{
    issuer_alias,
    token_profile,
    audience_alias,
    claims_version,
    consumer,
    region
}

jwt_claims_version_rejected_total{
    reason_code,
    issuer_alias,
    consumer,
    region
}

jwt_legacy_claim_seen_total{
    issuer_alias,
    consumer,
    region
}

jwt_issuer_version_issued_total{
    issuer_alias,
    claims_version,
    audience_alias,
    region
}
~~~

Never use raw subjects, tokens, or arbitrary issuer URLs as labels. Dimensions should come from controlled configuration to prevent cardinality explosion.

### Rollout Gates Before Each Step

Before the issuer emits v2:

- All target consumers support v2.
- v1/v2 test vectors pass.
- Metrics and alerts for unknown versions are active.
- A rollback plan and accountable owner exist.
- All regions run compatible verifier/adapter versions.

Before removing v1:

- No issuer emits v1.
- No refresh/token exchange/job generates v1.
- The last v1 token has expired plus clock skew and defined safety margins.
- Consumer metrics show zero v1 usage over an adequate observation period.
- Partners and external consumers confirm completion.
- No rollback path requires v1-only consumers.

Do not rely solely on a fixed elapsed calendar period since deployment; require evidence from issuance state and observed usage.

## 17. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Renaming claims immediately at issuer | Legacy consumers cannot read new tokens | Expand consumers first, then migrate issuer |
| No schema version | Consumers must guess structure from present fields | Explicit version per issuer/profile |
| Missing version defaults to latest | Old tokens may be misinterpreted | Time-bounded legacy profile or reject |
| Using `kid` as schema version | Key rotation breaks validator selection | Manage key versions and claims versions independently |
| Testing only JSON parsing | Permission semantics may shift silently | Test canonical mapping and authorization decisions |
| Dual-writing conflicting claims | Different consumers pick different values | Define precedence and reject conflicts |
| Consumer falls back when version unsupported | Schema-invalid tokens may be accepted | Reject unsupported versions |
| Omitting token lifetime from transition window | Consumers drop support while old tokens remain valid | Compute from last v1 issuance and max `exp` |
| Forgetting refresh flows still emit old schema | v1 continues appearing after cutover | Audit refresh, exchange, and all issuer instances |
| Same version number with different semantics per issuer | Consumer picks wrong validator | Scope version by issuer/profile/schema ID |
| Rolling back consumer to v1-only | Unexpired v2 tokens rejected | Maintain multi-version support during rollback window |
| Ignoring unknown claims policy | Consumers reject or ignore inconsistently | Explicitly define optional vs. critical claims |
| Coupling schema migration with key rotation | Hard to diagnose causes and roll back | Separate rollouts, metrics, and runbooks |

## 18. Checklist for Deploying Claims Schema Changes

**Schema contract**

- Identify issuer, token profile, audience, and schema version.
- Document claim names, JSON types, required/optional, semantics, and constraints.
- Specify absent, `null`, empty, `false`, and zero explicitly.
- Define unknown-claim policy.
- Increment major version for incompatible structural or semantic changes.
- Never reuse version numbers for different schemas.

**Consumers and issuer**

- Deploy consumers supporting both old and new versions before changing the issuer.
- Map each schema to a typed canonical principal.
- Test authorization semantics and tenant/resource boundaries.
- Use dual-read/dual-write only when precedence and equality rules are explicit.
- Never fall back to another schema when the declared version mismatches.
- Roll out issuer via canary/region with metrics and rollout gates.

**Transition window and rollback**

- Record the last issuance timestamp of the old schema.
- Account for maximum token lifetime, clock skew, propagation, and consumer rollout allowance.
- Audit refresh tokens, token exchange, jobs, and all issuer regions.
- Remove the old validator only after old tokens expire and no consumers depend on it.
- Retain support for reading the new version throughout the rollback window.
- Never conflate schema migration with key rotation or token revocation.

**Observability and testing**

- Track issued/observed/rejected token counts by version.
- Alert on unknown/missing versions and issuers emitting wrong versions.
- Test v1/v2 tokens, dual-write conflicts, unknown versions, expired tokens, and multi-region.
- Verify both principal mapping and authorization decisions.
- Use test keys and test tokens; never put production tokens into fixtures.
- Record rollout outcomes and confirm readiness of all relevant consumers.

**Key takeaway:** Claims are a data contract with security semantics. When changing claim names, types, or meanings, version the schema per issuer and token profile, deploy multi-version-capable consumers before changing the issuer, and maintain a transition window calculated from the last old-schema issuance and maximum token lifetime. The version claim only selects the validator after the token has been verified; it does not replace signature, issuer, audience, or authorization checks. Retire the old schema only once old tokens have expired, all issuance flows have switched, and all required consumers are ready.

### Standard References

- **RFC 7519 — JSON Web Token (JWT):** registered claims, private claim names, and representing claims in JWT.
- **RFC 8725 — JSON Web Token Best Current Practices:** validating issuer, audience, algorithms, and distinguishing token profiles.
- **RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens:** claims and validation requirements for JWT access tokens.
- **RFC 7515 — JSON Web Signature (JWS):** JWS structure and verification; claims schema is a payload-layer contract.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** protecting access/refresh tokens and OAuth transition considerations.
