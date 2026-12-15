# Multiple Issuers and Configuration Mapping via Trusted Lists

An API can receive access tokens from multiple Identity Providers (IdPs) or Authorization Servers, such as an internal HR system, enterprise identity providers, and federated partners. Supporting multiple issuers does not mean accepting any JWT with a valid signature. Each issuer is a separate trust domain: the system must know in advance which issuers are accepted, which keys belong to each issuer, which algorithms are allowed, which resources the token is intended for, and how claims from each issuer are mapped.

This lesson belongs to the **Service Boundaries** chapter of the **Security – JSON Web Token (JWT)** module. Content focuses on designing issuer allowlists, mapping trust configurations, safely selecting JWKS, verifying issuer/audience/token profiles, and normalizing claims from multiple issuers. Scope applies to all platforms, languages, and frameworks.

## 1. Why does a system need to support multiple issuers?

An organization may use multiple identity sources:

- An internal IdP for employees.
- A parent company's IdP for SSO.
- Enterprise customers' identity providers.
- A dedicated Authorization Server for a specific product or business domain.
- Partners issuing tokens for an integrated API.
- Multiple environments or deployment regions with distinct issuers.

A resource server may need to accept tokens from multiple sources while maintaining boundaries between them. Two tokens having the same `sub` or the same `kid` do not mean they share the same identity or the same key.

For example, an API receives tokens from two issuers:

~~~text
Issuer A: https://login.corp.example
Issuer B: https://identity.partner.example
~~~

Both issuers can issue JWTs with `sub` claim `user-42`. That is not inherently the same person. In JWTs, subject must be interpreted within the issuer context; a safe identifier is typically the `(iss, sub)` pair.

### 1.1. Risks when checking only the signature

A JWT with a valid signature can still be unsuitable for the API:

- Signed by an issuer not on the trusted list.
- Intended for a different audience.
- An ID Token used as an access token.
- Using an algorithm disallowed by the issuer's profile.
- Having syntactically valid claims that carry different semantics from the schema the API expects.
- Having a subject string colliding with another user from a different issuer.

A signature only proves the data matches the corresponding verification key. The system must still determine which issuer that key belongs to and whether that issuer is permitted to issue tokens for the API.

## 2. Each issuer is a separate trust configuration domain

Avoid a generic configuration like "all tokens share the same JWKS, same algorithms, and same claim mappings." Instead, create a dedicated trust profile for each permitted issuer.

A trust profile typically requires:

| Component | Role |
| --- | --- |
| Issuer identifier | Exact identifier of the issuing authority |
| Discovery/JWKS configuration | Location of metadata and trusted key set |
| Allowed algorithms | List of algorithms permitted for the issuer |
| Audience/resource | APIs or resources the token is permitted to call |
| Token profile/type | Distinguish access tokens, ID tokens, and other token types |
| Required claims | Mandatory claims and data types |
| Claim mapping | Mapping issuer-specific claims to the internal model |
| Subject namespace | Non-colliding subject identification across issuers |
| Tenant mapping | How tenants are identified and memberships checked |
| Client/workload policy | Which clients are allowed to issue or use tokens |
| Key rotation policy | Caching, refresh, rollover, and handling compromised keys |
| Revocation policy | Introspection, denylist, session state, or TTL |

Trust profiles must originate from system-governed configuration, such as deployment config, a controlled internal registry, or a signed/reviewed configuration store. Never let request senders invent a new issuer by putting an arbitrary URL inside a token.

### 2.1. Example list of trusted issuers

~~~yaml
trusted_issuers:
  - id: corporate
    issuer: https://login.corp.example
    discovery_url: https://login.corp.example/.well-known/openid-configuration
    audiences:
      - https://billing-api.example
    allowed_algorithms:
      - RS256
    token_profile: oauth_access_token
    required_claims:
      - iss
      - sub
      - aud
      - exp
    claim_mapping: corporate_v1

  - id: partner
    issuer: https://identity.partner.example
    discovery_url: https://identity.partner.example/.well-known/openid-configuration
    audiences:
      - https://billing-api.example
    allowed_algorithms:
      - ES256
    token_profile: oauth_access_token
    required_claims:
      - iss
      - sub
      - aud
      - exp
      - tenant
    claim_mapping: partner_v2
~~~

This is an illustrative configuration, not mandatory OIDC syntax. Actual issuer, discovery URL, audience, algorithm, and mapping values must be confirmed per issuer and profile. Configuration must be protected against unauthorized changes and audited.

### 2.2. Do not infer trust from look-alike domain names

Do not use loose rules such as:

- Issuer starts with a domain string.
- Hostname contains the company name.
- Checking only the same registrable domain.
- Accepting all subdomains of a domain.
- Stripping trailing slashes or arbitrarily normalizing URLs to treat two issuers as one.

An issuer identifier is a profile-defined identifier. Match against the exact configured value per protocol comparison rules; never turn distinct issuers into equivalents. If an organization wants to change an issuer URL, use a deliberate migration process and update trust profiles.

## 3. Safely selecting an issuer before the token is verified

A resource server often needs to select configuration and keys before verifying the signature. The `iss` claim resides in the JWT payload, which is unverified when initially read. Therefore, the `iss` value may only be used as a **lookup hint** into a pre-existing trust profile.

Safe workflow:

1. Parse the token structure using a strict parser with input size limits.
2. Read the unverified `iss` value as untrusted data.
3. Look up `iss` using exact matching in the configured issuer allowlist.
4. If no matching issuer exists, reject the token.
5. Retrieve algorithms, JWKS/discovery, and audiences from the corresponding trust profile.
6. Select a key from the key set bound to that issuer.
7. Verify the signature.
8. After verification succeeds, re-verify that `iss` in the payload exactly matches the trust profile's issuer.
9. Check audience, token type, expiration, claims, and mapping per that profile.

~~~mermaid
flowchart TD
    A["Receive JWT"] --> B["Parse structure within input limits"]
    B --> C["Read unverified iss"]
    C --> D{"iss in trusted issuer registry?"}
    D -- "No" --> X["Reject"]
    D -- "Yes" --> E["Load issuer trust profile"]
    E --> F["Select key from issuer's trusted JWKS"]
    F --> G["Verify signature with allowlisted algorithm"]
    G --> H{"Signature valid?"}
    H -- "No" --> X
    H -- "Yes" --> I{"Verified iss matches profile?"}
    I -- "No" --> X
    I -- "Yes" --> J["Check aud, typ, time bounds, and schema"]
    J --> K["Map claims per issuer profile"]
    K --> L["Create internal security context"]
~~~

### 3.1. Do not use unverified iss to fetch arbitrary URLs

A critical mistake is reading `iss`, `jku`, or `x5u` from a token and making an HTTP request to that URL to fetch keys or metadata. An attacker can point the URL to:

- A server they control.
- Internal addresses or metadata services.
- Localhost or private network endpoints.
- URLs redirecting to another destination.
- Slow services or huge payloads causing resource exhaustion.

This can become Server-Side Request Forgery (SSRF), key substitution, or trust injection.

Never fetch discovery/JWKS from arbitrary URLs extracted from a token. URLs must come from governed trust profiles or discovery metadata verified against configured issuers. If a profile supports `jku`/`x5u` parameters, accept them only under an explicit pinning/allowlist policy; the safe default is never using them to replace trusted key sources.

### 3.2. OIDC Discovery must be bound to configured issuers

OpenID Connect Discovery can provide metadata such as `issuer`, `authorization_endpoint`, `token_endpoint`, and `jwks_uri`. When using discovery:

- Start from a governed and trusted issuer URL.
- Fetch metadata over HTTPS with certificate verification.
- Confirm the `issuer` field in metadata exactly matches the expected issuer.
- Use only the accepted `jwks_uri` from verified metadata.
- Control redirects, DNS/network egress, size, and timeouts.
- Cache metadata/JWKS per policy and maintain a refresh process.

Never treat a syntactically valid discovery document as a source of trust if it is not bound to an issuer approved by the organization.

## 4. Partitioning JWKS and key selection

Each issuer can publish its own JWKS. When verifying tokens from multiple issuers, keys must be partitioned by issuer, not solely by `kid`.

### 4.1. kid is not a global identifier

The `kid` header is merely a key identifier within the context of the corresponding key source. Two issuers can both use `kid` `key-2026-01` while having completely different public keys.

Example:

| Issuer | kid | Key |
| --- | --- | --- |
| Corporate | `key-2026-01` | Public key A |
| Partner | `key-2026-01` | Public key B |

Never look up keys in a pooled JWKS ignoring issuer and pick the first matching `kid`. Cache keys should include at least issuer and `kid`; key selection must be restricted to the JWKS of the selected trust profile.

### 4.2. Checking JWK attributes

When selecting a JWK, check relevant attributes:

- `kty`: key type matches the algorithm.
- `use`: if present, must suit signing/verification.
- `key_ops`: if present, must permit `verify`.
- `alg`: if present, must be compatible with the algorithm permitted by the profile.
- `kid`: key identifier within the issuer's key set.
- Key size and parameters: meet current cryptographic requirements.

Do not rely solely on `kid`. Never use an encryption key for signature verification or vice versa. Never accept weak keys, malformed parameters, or JWKs incompatible with the algorithm.

### 4.3. Algorithms must be configured outside the token

The `alg` header is sender-supplied and untrusted prior to verification. Each trust profile must maintain an independent algorithm allowlist:

| Trust profile | Illustrative allowed algorithms |
| --- | --- |
| Corporate | `RS256` |
| Partner | `ES256` |

Do not automatically accept every algorithm supported by a library. Avoid the `none` algorithm, avoid confusion between MAC algorithms and asymmetric signatures, and never let the token header select an algorithm outside the allowlist.

If using HMAC, any party possessing the verification secret can also generate a valid MAC. In systems with multiple resource servers or operational domains, asymmetric signatures typically help restrict issuance authority to the issuer holding the private key.

### 4.4. Do not fall back to another issuer's keys

If the signature is invalid against the selected issuer's JWKS, reject the token. Never loop through keys of all issuers until one happens to verify successfully.

Such fallback breaks issuer boundaries: a token could be verified with one issuer's key yet interpreted under another issuer's policy. Never change the issuer profile just because another key happened to verify the signature.

## 5. Managing JWKS caching and key rotation for multiple issuers

Each issuer has different rotation cycles, cache headers, and availability characteristics. Never use an issuer-agnostic cache or a single TTL when issuers follow different policies.

### 5.1. Caching per issuer

Caches should be keyed by issuer/trust profile:

~~~text
cache_key = (issuer_identifier, jwks_uri, key_id)
~~~

A cache entry may store:

- Fetched JWKS and fetch timestamp.
- HTTP cache metadata per policy.
- Key fingerprints and JWK attributes.
- In-flight refresh status.
- Most recent refresh timestamp and rate-limit state.

Never cache keys solely by `kid`, as `kid` can collide across issuers.

### 5.2. Handling unknown kid

When a token presents an unseen `kid`:

1. Refresh JWKS only for the selected issuer.
2. Rate-limit refreshes to prevent attackers from sending random `kid` values to cause a request storm.
3. Coalesce concurrent refreshes across requests to avoid duplicate fetches.
4. If the key still does not exist after refresh, reject the token.
5. Never try other JWKS URLs or issuers.

Do not retain old keys indefinitely just because a JWKS endpoint is failing. Stale-key policies must balance availability against revoking compromised keys; for compromise incidents, an emergency mechanism to stop trusting a key is required.

### 5.3. Normal rotation

A common rollover process:

1. Issuer publishes the new public key in JWKS.
2. Resource servers refresh JWKS and learn the new key.
3. Issuer begins signing tokens with the new private key.
4. Issuer keeps the old public key in JWKS long enough for already-issued tokens and caches.
5. Once old tokens expire and the transition window ends, issuer removes the old public key.

The retention window for old keys must account for access token TTL, clock skew, JWKS caching, and deployment delays. Different issuers may have different schedules.

### 5.4. When a key is compromised

Normal rotation differs from emergency handling:

- Mark the compromised key and immediately stop accepting it per incident policy.
- Update the trust profile/JWKS cache and emit an emergency refresh signal.
- Do not continue stale-caching a suspected key.
- Assess tokens signed during the affected window.
- Revoke tokens/grants or require re-authentication when necessary.
- Verify that all resource servers have received the update.

Do not simply wait for cache TTLs to expire when evidence shows a key was leaked.

## 6. Audience, token type, and profile must be bound per issuer

A trusted issuer does not mean every token from that issuer works for every API.

### 6.1. Audience must match the resource server

Each trust profile must declare the audiences/resources accepted by the API. The resource server checks `aud` after the signature is verified.

Example:

~~~json
{
  "iss": "https://login.corp.example",
  "sub": "employee-42",
  "aud": "https://billing-api.example",
  "scope": "invoice:read",
  "exp": 2000000000
}
~~~

A token issued for the Billing API should not be accepted at the Payment API simply because both APIs trust the same issuer.

If an issuer issues tokens for multiple resources, define an audience allowlist per service. Avoid a broad wildcard audience across the whole system without a clear protection model.

### 6.2. Distinguishing access tokens and ID Tokens

An OIDC ID Token is issued for a client to confirm login outcomes and user authentication details. An access token is issued to call resource servers. The two token types have different purposes and validation rules.

A resource server must not accept an ID Token simply because:

- The token has a valid signature.
- The issuer is a recognized IdP.
- The token contains `sub` and `email` claims.
- The token has not expired.

Specify the token profile, audience, and token type. For JWT access tokens per RFC 9068, the profile uses `typ` as `at+jwt` in the JOSE header as specified by the profile. Apply this profile only when both issuer and resource server have agreed to support it.

Do not share one permissive validator across ID Tokens, access tokens, logout tokens, and internal tokens.

### 6.3. Client identity and user identity

Claims can represent different principals:

- `sub`: subject of the token, which may be a user or workload depending on grant/profile.
- `client_id`: application/client to which the token was issued or bound.
- `azp`: authorized party in certain OIDC contexts.
- actor/delegation claim: service performing an action on behalf of the subject.

Never assume `sub` is always an end user. Each issuer profile must specify whether tokens represent users, clients, or workloads, along with the corresponding mapping.

## 7. Mapping claims from multiple issuers to an internal model

Different issuers can use different claim names and semantics. One source uses `groups`, another uses `roles`, and a third uses a URI claim. A resource service should have a unified internal model, yet mappings must be explicit and per-issuer.

### 7.1. Example of two issuers with different schemas

Corporate Issuer:

~~~json
{
  "iss": "https://login.corp.example",
  "sub": "employee-42",
  "groups": ["finance-readers"],
  "tenant": "corp-vn"
}
~~~

Partner Issuer:

~~~json
{
  "iss": "https://identity.partner.example",
  "sub": "p-8842",
  "roles": ["billing_viewer"],
  "org_id": "partner-17"
}
~~~

The two payloads cannot be interpreted with an arbitrary shared mapping. The system needs to specify:

| Internal concept | Corporate mapping | Partner mapping |
| --- | --- | --- |
| External subject | `sub` | `sub` |
| Tenant source | `tenant` | `org_id` |
| Group/role source | `groups` | `roles` |
| Issuer namespace | `corporate` | `partner` |
| Canonical permission | `finance.invoice.read` | `billing.invoice.read` |

Mappings must translate verified values, never granting elevated authority simply because a group/role name sounds privileged.

### 7.2. Using a canonical security context

After verifying the token and applying the issuer's mapping, the system can build an internal context:

~~~json
{
  "principal": {
    "issuer_id": "corporate",
    "issuer": "https://login.corp.example",
    "subject": "employee-42"
  },
  "actor": {
    "type": "user",
    "client_id": "finance-portal"
  },
  "tenant": "corp-vn",
  "permissions": [
    "finance.invoice.read"
  ],
  "authentication_context": {
    "token_profile": "oauth_access_token",
    "validated": true
  }
}
~~~

This is an illustrative internal structure, not a standard JWT. Build the context only after the token has been verified and schema/mapping validation passes. Never accept this context directly from a client.

### 7.3. Subject must be namespaced by issuer

Never use bare `sub` as a global account key when multiple issuers exist.

Example:

| Issuer | sub | External principal key |
| --- | --- | --- |
| Corporate | `user-42` | `(corporate, user-42)` |
| Partner | `user-42` | `(partner, user-42)` |

The two principals above are two distinct identities until a verified account-linking workflow runs.

Do not automatically merge accounts simply because:

- Emails match.
- Display names match.
- `sub` values match.
- Both issuers return an unverified `employee_id` field.

Account linking requires proving control over both identities or administrator approval via a trusted workflow. Emails should only be used under an explicit policy; if relying on email, consider the issuer, verified status, and potential mutability/reuse.

### 7.4. Tenant is not synonymous with issuer

One issuer can issue tokens for multiple tenants; conversely, one tenant can use multiple issuers. Do not infer the tenant solely from the issuer's hostname unless the actual model guarantees a one-to-one relationship.

Tenant mapping requires:

- Claim source defined per issuer profile.
- Type, value domain, and tenant status checks.
- Checking that the subject/client belongs to that tenant.
- Never letting clients override tenant via headers or request parameters.
- Defining behavior when a token lacks a tenant or carries an unmapped tenant.

## 8. Mapping roles, groups, and scopes without privilege escalation

Claim names and claim values from multiple IdPs lack uniform semantics. For example, an `admin` group in one IdP might only mean directory administration, not administrative permissions in the Billing API.

### 8.1. Mappings must be allowlists

Example:

~~~yaml
claim_mappings:
  corporate_v1:
    source_claim: groups
    value_mapping:
      finance-readers:
        - finance.invoice.read
      finance-approvers:
        - finance.invoice.read
        - finance.invoice.approve

  partner_v2:
    source_claim: roles
    value_mapping:
      billing_viewer:
        - finance.invoice.read
      billing_operator:
        - finance.invoice.read
        - finance.invoice.update
~~~

The mapping above is illustrative only. Values not on the allowlist should be ignored or cause token rejection per policy; never automatically turn arbitrary unknown groups into roles of the same name.

### 8.2. Do not merge permissions via a permissive union

If a token carries multiple claims such as `groups`, `roles`, `permissions`, and `scope`, do not automatically sum all permissions across every claim. That can unexpectedly escalate privileges.

Determine:

- Which claim is the authoritative permission source for that issuer.
- Whether `scope` represents OAuth permissions granted to the client or business permissions of the subject.
- Which groups map to canonical permissions.
- Rules when two claims conflict.
- Which permissions must be looked up from a policy engine or business data.

Never use an uncomprehended claim to grant permissions. Unknown roles/groups should not receive default permissions or map to similar-sounding roles.

### 8.3. Scope does not replace resource checks

Even when mapping produces the canonical permission `finance.invoice.read`, the resource service must still check permissions on each invoice, tenant, and business state. An API-level permission does not inherently permit reading every record.

## 9. Trust registry configuration must be protected

The list of trusted issuers is part of the security boundary. If an attacker can add an issuer or replace a JWKS URL, they can make the resource server trust tokens they issue.

### 9.1. Configuration change controls

- Only administrative groups/roles may modify trust profiles.
- Require review/approval for changes to issuers, discovery URLs, JWKS URIs, algorithms, and claim mappings.
- Log change history and who made each change.
- Separate production, staging, and development configurations.
- Never allow test issuer configs to reach production.
- Protect any secrets/credentials used to call metadata endpoints.
- Support rolling back trust configurations to previous versions.

### 9.2. Discovery/JWKS endpoints and SSRF

When fetching metadata/JWKS:

- Use HTTPS only with certificate verification.
- Restrict hostnames/endpoints per trust profile.
- Control DNS resolution and network egress to prevent unauthorized internal address access.
- Limit redirects, timeouts, response size, and content types.
- Never accept URLs from untrusted headers or claims.
- Verify `issuer` in metadata matches the configured issuer.
- Never let arbitrary keys inside a JWKS document alter allowed algorithms.

### 9.3. Do not mix environments

Staging and production issuers must have separate trust profiles, audiences, and keys. Tokens issued from staging must never be accepted in production simply because `sub` or algorithm matches.

Never share signing keys across environments. If a staging key is leaked, the blast radius must never reach production.

## 10. Multi-issuer token verification workflow

A multi-issuer validator can be organized in the following steps:

1. **Input limits:** check size, segment count, encoding, and parser bounds.
2. **Parse untrusted envelope:** read header and payload needed for routing, without trusting any claims yet.
3. **Resolve issuer:** look up `iss` via exact match in the trusted issuer registry.
4. **Load issuer profile:** fetch algorithm allowlist, discovery/JWKS, audience, token type, and schema.
5. **Select key:** locate `kid` in the issuer's JWKS; verify `kty`/`use`/`key_ops`/`alg`.
6. **Verify signature:** verify using configured algorithms; never fall back across issuers/keys.
7. **Confirm issuer:** compare verified `iss` against the profile's issuer.
8. **Validate token profile:** check `typ`, access-token profile, `aud`, `exp`, `nbf`, `iat`, and required claims.
9. **Validate schema:** check types, duplicate names, value domains, and claim relationships.
10. **Map claims:** apply the issuer-specific mapping; construct canonical principal, tenant, actor, and permissions.
11. **Authorize resource:** check permissions on operation, object, and tenant.
12. **Audit:** log issuer ID, subject namespace, client, audience, mapping version, and outcome; never log raw tokens.

### 10.1. Language-neutral pseudocode

~~~text
function validate_multi_issuer_token(token):
    enforce_input_limits(token)

    untrusted = parse_untrusted_jwt_envelope_strictly(token)
    issuer_hint = untrusted.payload.iss

    profile = trusted_issuer_registry.find_exact(issuer_hint)
    if profile is missing:
        reject("untrusted_issuer")

    require(untrusted.header.alg in profile.allowed_algorithms)

    jwks = load_jwks_from_trusted_profile(profile)
    key = jwks.find_compatible_key(
        kid = untrusted.header.kid,
        alg = untrusted.header.alg,
        use = "sig"
    )
    if key is missing:
        refresh_jwks_with_rate_limit(profile)
        key = jwks.find_compatible_key(...)

    require(key exists)
    require(verify_signature(token, key, profile.allowed_algorithms))

    claims = parse_verified_payload_strictly(token)
    require(claims.iss == profile.issuer)
    require(audience_matches(claims.aud, profile.audiences))
    require(token_type_matches(claims, untrusted.header, profile))
    validate_claim_schema(claims, profile.required_claims, profile.schema)

    principal = map_identity(claims, profile.claim_mapping)
    require(principal is valid)

    return authorize_resource(principal)
~~~

This pseudocode illustrates the flow, not a complete library implementation. Real implementations must properly handle each token profile, JWS/JWE, JSON parsers, caching, and network errors. The unverified `iss` value is used strictly to look up a pre-configured profile; it must never be used to fetch arbitrary URLs or grant permissions.

## 11. Errors and fail-closed behavior

In multi-issuer verification, a configuration error or network failure should never cause the system to fall back to another issuer or relax checks.

| Situation | Safe behavior |
| --- | --- |
| Issuer not in registry | Reject |
| Issuer differs only in case or URL normalization | Reject if it does not match the profile's identifier |
| Discovery metadata issuer mismatch | Reject profile/refresh |
| JWKS URL outside allowlist | Do not fetch |
| `kid` still missing after rate-limited refresh | Reject |
| Invalid signature | Reject; do not try other issuers' keys |
| `alg` not on allowlist | Reject |
| Mismatched `aud` | Reject |
| ID Token sent to access-token API | Reject |
| Claim mapping does not recognize role/group | Do not grant permission from that value; reject if claim is mandatory |
| Tenant claim cannot be mapped | Reject access |
| Discovery/JWKS timeout | Never trust unverified new keys; apply defined stale-key policy |
| Anomalous issuer configuration change | Halt accepting changes, alert, and roll back per incident process |

Fail-closed does not necessarily mean the entire system must stop operating when one issuer is unavailable. The system can continue processing tokens from other issuers if their trust profiles remain valid. Never use an error with Issuer A as a reason to relax checks on Issuer B.

## 12. Multiple issuers and user identity management

### 12.1. Identify principals by issuer and subject

External identity keys should include the issuer namespace:

~~~text
principal_key = (issuer_id, subject)
~~~

Never use bare email or bare `sub` as a global key when multiple issuers can issue colliding values.

### 12.2. Account linking must be a verified action

When a user wants to link Corporate and Partner accounts:

1. The user is already authenticated to the current account.
2. The system requires separate authentication with the second issuer.
3. Verify both identities against their respective trust profiles.
4. Check linking policies, tenants, and permissions.
5. Require explicit confirmation or administrative approval when needed.
6. Store the mapping between the two principals with an audit trail.
7. Support unlinking and handling when trust in an issuer is revoked.

Do not automatically link accounts solely because two tokens share the same email. Emails can change, be unverified, be reused, or follow different uniqueness rules across providers.

### 12.3. When an issuer is no longer trusted

If an organization stops trusting an issuer:

- Disable the trust profile or transition its status to disabled.
- Stop accepting new tokens from that issuer.
- Update validator and JWKS caches so out-of-policy tokens are no longer verified.
- Revoke/assess issued sessions, grants, and tokens based on incident severity.
- Handle account links depending on that issuer.
- Review audits to identify affected principals or tenants.

Never delete the issuer's history from audits, as investigators need to trace prior decisions.

## 13. Real-world scenarios

### Scenario A — Two issuers share the same sub

Corporate and Partner both issue `sub=user-42`. The application uses `sub` as the account key and accidentally merges two distinct users into one.

**Lesson:** identify principals by the issuer and subject pair; account linking requires a dedicated verification workflow.

### Scenario B — Duplicate kid across two JWKS

Two issuers both use `kid=key-01`. The validator looks up keys in a global cache and retrieves the wrong issuer's public key.

**Lesson:** partition JWKS/caches by issuer; never fall back to another issuer's keys.

### Scenario C — Token specifies its own JWKS URL

The API reads `jku` from the JOSE header and fetches keys from the token-provided URL. An attacker controls that URL and issues tokens using their own private key.

**Lesson:** JWKS/discovery must be bound to governed trust profiles; never fetch arbitrary URLs from tokens.

### Scenario D — Valid issuer, wrong audience

Billing API trusts the Corporate issuer. An ID Token or an access token intended for the HR API is sent to Billing API with a valid signature.

**Lesson:** trusting an issuer does not mean accepting all tokens from that issuer; verify audience and token profile.

### Scenario E — admin group mapped to API admin permissions

Partner sends `roles=[admin]`. A generic mapping automatically turns `admin` into `system.admin` even though that role only meant directory administration at Partner.

**Lesson:** map roles/groups per issuer using value allowlists; never treat look-alike role names as semantically equivalent.

### Scenario F — Issuer changes JWKS URI

A discovery change points `jwks_uri` to a different endpoint. The validator automatically accepts it without checking metadata/issuer or change controls.

**Lesson:** discovery must be bound to configured issuers; changing key endpoints is a trust boundary change requiring control and auditing.

### Scenario G — Staging issuer accidentally added to production

The production trust registry contains a staging issuer. Test tokens are validly signed and used to call production APIs.

**Lesson:** separate configs, keys, audiences, and registries across environments; enforce deployment policy checks.

## 14. Multi-issuer configuration checklist

### Trust registry

- [ ] Every issuer is explicitly registered and has an owner.
- [ ] Issuer identifiers are matched exactly per profile.
- [ ] Never accept self-asserted issuers outside the allowlist.
- [ ] Discovery URLs/JWKS URIs come from governed configuration.
- [ ] Discovery metadata `issuer` matches the configured issuer.
- [ ] Production/staging/development configurations are separated.
- [ ] Trust profile changes undergo review, audit, and rollback capability.

### Keys and algorithms

- [ ] JWKS and caches are partitioned by issuer.
- [ ] `kid` is searched only within the selected issuer's JWKS.
- [ ] Verify `kty`, `use`, `key_ops`, `alg`, and key strength.
- [ ] Algorithm allowlists are configured per issuer.
- [ ] Reject `none` and prevent algorithm confusion.
- [ ] Never fall back to keys of another issuer.
- [ ] Unknown `kid` refreshes are rate-limited and single-flight.
- [ ] Maintain procedures for normal rotation and emergency compromise handling.

### Token profile and claims

- [ ] Verify issuer after signature verification.
- [ ] Audience/resource matches the target API.
- [ ] Distinguish access tokens, ID Tokens, logout tokens, and internal tokens.
- [ ] Check `exp`, `nbf`, `iat`, and mandatory claims.
- [ ] Claim schemas are defined per issuer.
- [ ] Subjects are namespaced by issuer.
- [ ] Tenant mapping is verified, not taken arbitrarily from requests.
- [ ] Role/group/scope mappings use allowlists without implicit escalation.

### Operations and testing

- [ ] Never fetch `jku`/`x5u` or discovery URLs arbitrarily from tokens.
- [ ] Prevent SSRF when fetching metadata/JWKS.
- [ ] Enforce timeouts, response-size limits, and redirect policies.
- [ ] Emit per-issuer metrics without logging raw tokens.
- [ ] Maintain a procedure to disable an issuer and handle related tokens/sessions.
- [ ] Include tests for cross-issuer, same-`sub`, same-`kid`, wrong-audience, and wrong-type scenarios.
- [ ] Include tests for claim mapping, tenant isolation, and account linking.

## 15. Multi-issuer security testing

| Scenario | Expected result |
| --- | --- |
| Token from allowlisted issuer with valid signature and profile | Proceeds to permission checks |
| Token with unregistered issuer | Reject |
| Issuer differing only in case or URL normalization | Reject if it does not match configured issuer identifier |
| Two issuers sharing the same `kid` | Each token resolves keys only within its corresponding issuer's JWKS |
| Issuer A token signed with Issuer B's key | Reject; no fallback |
| Token with `jku` pointing to attacker host | Fetch not executed |
| Discovery metadata returns an issuer differing from config | Reject metadata |
| Continuous requests with unknown `kid` | Refresh is rate-limited; invalid tokens rejected |
| `alg` not on issuer's allowlist | Reject |
| Valid token with wrong `aud` | Reject |
| ID Token used as access token | Reject |
| Two issuers issuing the same `sub` | Creates two distinct principals |
| Group claim not in mapping allowlist | Permission not granted |
| Tenant claim unmapped or not belonging to subject | Reject |
| Issuer disabled | Tokens from that issuer rejected per policy |
| Normal JWKS rotation | New key accepted; old key retained during transition window |
| Compromised key | Key blocked per incident policy; no continued stale-caching |
| Staging config pushed to production | Deployment/policy check detects and rejects |

## 16. Self-check

| Question | Answer |
| --- | --- |
| Is a valid signature sufficient to accept a JWT from any issuer? | **No.** The issuer must be in the trust registry and the token must match the resource server's profile. |
| Can unverified `iss` be used to pick a trust profile? | **Yes, but strictly as an exact lookup into a configured allowlist.** Never use it to fetch arbitrary URLs or grant permissions. |
| Can two issuers use the same `kid`? | **Yes.** `kid` only has meaning within the corresponding JWKS/issuer context. |
| Should you try keys from all issuers if a signature fails? | **No.** Never fall back to another key domain. |
| Can a token specify `jku` for the API to download its public key? | **No under secure defaults.** Key sources must be bound to governed trust profiles. |
| Does an allowlisted issuer mean all of its tokens are valid for the API? | **No.** Audience, token type, expiration, algorithm, and schema must all be verified. |
| Can an ID Token be used instead of an access token to call an API? | **No.** The two token types have different purposes and profiles. |
| Can bare `sub` be used as a global identifier across multiple issuers? | **No.** Use the issuer namespace alongside the subject. |
| Should every group named `admin` map to `system.admin`? | **No.** Mappings must be explicit per issuer using value allowlists. |
| Can tenant always be inferred from the issuer? | **No.** One issuer can serve multiple tenants; explicit claim/policy mapping is required. |

## 17. Takeaways

- Each issuer is a separate trust domain with its own trust profile, JWKS, algorithms, audiences, token profiles, and claim mappings.
- Unverified `iss` values may only be used for exact allowlist lookups; after signature verification, confirm `iss` matches the profile.
- Never fetch discovery/JWKS from arbitrary URLs in tokens; prevent SSRF and verify metadata issuers.
- `kid` is not a global identifier; partition keys and caches by issuer and never fall back to another issuer's keys.
- Algorithms must be in an allowlist configured outside the token; never let `alg` dictate verification policy.
- Trusting an issuer does not mean accepting every token: audience, token type, expiration, and schema must all be valid.
- Identify principals by issuer and subject; never auto-merge accounts by `sub` or email.
- Map groups, roles, scopes, and tenants per issuer using allowlists; never grant implicit privilege escalation.
- Protect the trust registry as part of the security boundary; changes to issuers/JWKS/mappings must have review, audit, and rollback.
- Test cross-issuer, same-`kid`, same-`sub`, wrong-audience, key rotation, SSRF, and claim mapping before going to production.

### Standards and references

- [RFC 7519 – JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 7515 – JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515)
- [RFC 7517 – JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517)
- [RFC 7518 – JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518)
- [RFC 8414 – OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 8725 – JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 – JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [OpenID Connect Discovery 1.0](https://openid.net/specs/openid-connect-discovery-1_0.html)
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html)
- [OWASP API Security Top 10](https://owasp.org/API-Security/)
- [OWASP SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html)
