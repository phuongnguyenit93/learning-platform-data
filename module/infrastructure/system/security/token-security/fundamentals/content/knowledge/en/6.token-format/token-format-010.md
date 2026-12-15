# Token format version: managing token format versions

As an authentication and authorization system evolves, token structures may need to change: a claim is renamed, audiences are split per API, tenant data is added, or access tokens migrate from opaque strings to JWTs. If the **authorization server** already emits the new format while a **resource server** still reads only the old format, legitimate users can be denied access—or, far worse, the system can misinterpret permissions.

**Token format version** is how you define, govern, and upgrade the **format/semantics contract of a token** between issuer and consumer. This concept is distinct from the version of OAuth 2.0, JWT, or signing algorithms. Within the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, understanding token versioning helps properly design issuance lifecycles, claim verification, scope, audience, storage, revocation, and protection against token theft or replay in OAuth 2.0/OpenID Connect (OIDC).

This lesson belongs to the **Token format** chapter. Its central question is: **When v1 and v2 tokens coexist, how does an API interpret each version accurately without opening the door to forged tokens, wrong-purpose tokens, or security downgrades?**

## 1. What is "token version" actually versioning?

A token has multiple layers. Before adding a `version` field, identify **which layer is being versioned**:

| Layer | Examples | Meaning of change |
| --- | --- | --- |
| **Encoding/serialization** | Compact JWS, Compact JWE, opaque string | Recipient must know how to parse the wire representation |
| **Protection mechanism (JOSE)** | JWS signed with allowed algorithm; JWE encrypted | Signature/decryption verification and key management rules may change |
| **Token profile** | JWT access token per RFC 9068; OIDC ID token | Governs token kind, required headers/claims, and recipient |
| **Application schema** | `tenant_id`, `permissions`, `token_format_version` | Contract between issuer and API on claim names, types, and meanings |
| **Access policy** | Must verify tenant, scope, owner, resource state | Can change **without issuing a new token format version** |

For example, changing `"scope": "orders:read"` to `"permissions": ["orders.read"]` is a **schema and semantic** change that can break compatibility. Adding an optional audit-only claim that all APIs may safely ignore is usually backward-compatible. Rotating signing keys via **key rotation** does not inherently constitute a schema version bump.

**There is no mandatory `ver` or `token_format_version` claim in standard JWT (RFC 7519).** If a system adds one, it is a **custom contract** between issuer and consumer, requiring explicit data type, valid values, and handling rules when missing or unrecognized.

### 1.1. Protocol version, format version, and concrete token instance

Three easily confused concepts:

- **OAuth 2.0/OIDC** is the protocol suite and token exchange rules. The protocol/profile version does not dictate whether an application token carries `tenant_id` or `org_id`.
- **Format/profile version** describes how recipients interpret the token. A system can support internal schemas v1/v2 while adhering to the same OAuth/OIDC profile.
- **Specific token ID/value**, such as `jti`, distinguishes individual tokens for tracking/revocation/anti-replay. `jti` is not a schema version number.

With **refresh token rotation**, each refresh issues a new refresh token value; that is a **credential generation change** in lifecycle terms, **not automatically** a token format version change.

## 2. Why do you need a versioning strategy?

A system initially serves only `orders-api`. Access token v1 carries `scope` and `sub`; when expanding to multi-tenancy, the team adds `tenant_id` and splits `aud` per API. At rollout time:

1. Some RS instances already understand v2; other RS instances still understand only v1.
2. Users hold unexpired v1 access tokens.
3. Clients hold sessions/refresh tokens and request new access tokens.
4. Cluster nodes may upgrade rolling-fashion.

If the AS emits v2 before RS instances are ready, valid requests can fail. If an RS "guesses" token format and falls back to a laxer parser when parsing fails, attackers can exploit that **downgrade** behavior to bypass new constraints.

Versioning ensures:

- **Controlled compatibility:** each RS knows exactly which versions are accepted per issuer and audience.
- **Distinct claim semantics:** never misread v1 `role` as elevated privilege or omit mandatory v2 `tenant_id`.
- **Staged upgrades:** RS instances become ready first, AS rolls out issuance afterward, and older tokens drain within expected lifetimes.
- **Clean deprecation:** clear cutoff dates to block v1 and handle unexpired tokens per policy.
- **Auditing:** know which profile/schema drove an access decision without logging raw tokens.

Not every change warrants a v2. If all consumers safely ignore a new optional claim and existing field semantics stay intact, you can stay on the current version. When changing **data types, authorization calculation, audience, trust assumptions, or required fields**, introduce a new schema version with explicit compatibility rules.

## 3. JWT, opaque tokens, and version identification

### 3.1. JWT: structured tokens are not automatically secure

JWTs typically use compact JWS with three parts `header.payload.signature`; compact JWE uses five parts. Nested JWTs can also exist, e.g., a signed payload subsequently encrypted. Dot-separated strings are **never enough** to prove trustworthiness.

In JWT, JOSE headers include related fields that **differ in meaning from format version**:

| Header/claim | Purpose | Is it a schema version number? |
| --- | --- | --- |
| `alg` | Declares the JOSE algorithm used | **No**; validator must restrict allowed algorithms |
| `kid` | Hint selecting a key from the trusted key set | **No**; serves key rotation, not schema |
| `typ` | Token type/profile hint to prevent type confusion | **No**; e.g., `at+jwt` for JWT access tokens per RFC 9068 |
| `cty` | Content type, useful for nested tokens | **No** |
| `iss` | Token-issuing authority | **No**; identifies trust source |
| `aud` | Intended recipient of the token | **No**; prevents token misuse on wrong API |
| `jti` | Unique identifier of a specific token | **No**; supports revocation/replay tracking |
| `token_format_version` | Application-agreed claim distinguishing schemas | **Potentially**, if explicitly defined and validated |

For **RFC 9068** JWT access tokens, `typ` in the header identifies the profile access token type (e.g., `at+jwt`), separating it from JWTs with other purposes. For **OIDC ID tokens**, the recipient and verification contract belong to the **client/Relying Party**, not the resource server. **Never use ID tokens as access tokens**, even if version claims, issuers, or signatures appear similar.

Headers `alg`, `kid`, `typ`, and version claims are all **sender-supplied untrusted data until signature/origin is verified**. Never use `alg`/`kid` or header URLs to expand allowed algorithms or trusted key stores dynamically.

### 3.2. Opaque tokens: versioning lives server-side or in a contracted prefix

An opaque token is a string the resource server **does not self-interpret**. The AS may store:

```text
digest(token) -> {
  issuer,
  token_type,
  token_schema_version: 2,
  audience,
  subject,
  scopes,
  expires_at,
  revoked_at
}
```

The RS can call **token introspection** (RFC 7662) over an authenticated protected channel to obtain state/metadata. The response can carry a version attribute **if agreed by AS and RS**; it is not a required standard introspection field.

Some systems prepend a prefix such as `ot_v2_...` to opaque tokens for lookup routing. Prefixes aid operations yet **provide zero authentication proof**: any client can send a string starting with `ot_v2_`. RS/AS must still verify the actual token, active state, audience, scope, and policy; prefixes never grant authority.

### 3.3. Comparison table

| Criterion | JWT access token | Opaque access token |
| --- | --- | --- |
| Version info | Can be a signed claim per issuer–RS contract | Stored in AS record or introspection metadata |
| Validity verification | Verify signature/keys/claims and policy | Verify state with trusted source |
| Pre-expiry revocation | Needs supplemental mechanism if RS verifies offline | Reflected via introspection, subject to cache |
| Schema migration | RS must understand active schemas concurrently during transition | AS can hide storage schema and expose unified metadata |
| Risk if trusting version blindly | Claim can be forged before signature verification | Prefix can be forged before token verification |

**Versioning does not make a format inherently safer.** Verification rigor, key/state management, audience, scope, and resource-level authorization remain the primary defenses.

## 4. Designing a token format version contract

Suppose `inventory-api` accepts JWT access tokens issued by `https://auth.example.test`. We define two internal schemas:

- **v1 (legacy):** space-delimited `scope` string, `sub` as principal, no `tenant_id`. API v1 applies only in a known single-tenant context.
- **v2:** adds `token_format_version: 2`, mandatory `tenant_id` on user tokens with explicit tenant matching rules; preserves standard access token `scope`.

Two illustrative payloads:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "inventory-api",
  "client_id": "warehouse-web",
  "scope": "inventory:read inventory:write",
  "iat": 1893456000,
  "exp": 1893456900
}
```

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "inventory-api",
  "client_id": "warehouse-web",
  "scope": "inventory:read inventory:write",
  "tenant_id": "tenant-a",
  "token_format_version": 2,
  "iat": 1893456000,
  "exp": 1893456900
}
```

These are **example payloads**, not real JWTs, and timestamps are illustrative. Under RFC 9068, issuers must follow mandatory profile claims/headers including appropriate `typ`; fields like `tenant_id` and `token_format_version` are application agreements. Never infer v2 merely from seeing `tenant_id`: **the version value must match the contract exactly**.

### 4.1. Acceptance rules must be explicitly defined

The contract should specify:

| Aspect | v1 | v2 |
| --- | --- | --- |
| Trusted issuer | `https://auth.example.test` | Same as v1 |
| Audience | `inventory-api` | `inventory-api` |
| Token type | JWT **access token** per configured profile | Same as v1 |
| Version | **Missing claim** treated as v1 only during defined compatibility window | `token_format_version` **exact integer** `2` |
| Tenant | Accepted only if safe legacy policy configured; disallowed on multi-tenant endpoints | `tenant_id` mandatory wherever contract specifies |
| Scope | String `scope` | String `scope`; permissions checked separately |
| Deprecation cutoff | Explicit cutover date/TTL | Supported continuously post-cutover |

Note: treating a missing version claim as v1 is strictly a **time-bounded migration exception**, not a permanent rule that "missing version = valid". Once v1 support ends, tokens lacking a version must be rejected per policy.

Changing `scope` to an array or altering `aud` requires an **explicitly designed profile/contract**. With RFC 9068 JWT access tokens, avoid arbitrarily breaking required profile claim conventions. Add separate application claims or switch profiles/formats via dedicated contracts and matching validators.

### 4.2. Use numbers or strings for version?

You can choose `2`, `"2"`, or `"v2"` depending on contract. What matters is **type consistency**:

```json
{"token_format_version": 2}
```

Never implicitly treat `"2"`, `2.0`, `true`, or `null` as `2`. Type-coercing parsers create bypasses policy authors never anticipated. If the schema specifies an integer, accept only exact integers in the allowed range, rejecting negative or unrecognized values.

Never make version the sole trust anchor. **Schema version only selects validation rules**; issuer, audience, type, lifetime, scope, and business permissions must still be checked on every token.

## 5. Safe verification flow when supporting multiple versions

To prevent token type confusion or downgrade attacks, the resource server should follow:

1. **Preconfigure allowed issuers, audiences, token types, and algorithms** in API config. Never take arbitrary issuers or JWKS URLs from tokens.
2. **Verify using the appropriate mechanism**: for JWT, signature, trusted issuer keys, allowed algorithms, and JWT conditions; for opaque, trusted introspection/state lookup. Version headers/claims become trusted inputs **only after this step**.
3. **Prevent token type confusion**: the RS accepts only registered-profile access tokens; ID tokens and refresh tokens never enter the same API authorization pipeline.
4. **Verify `iss`, `aud`, `exp`, `nbf`, and other bindings** such as token binding if present. Server clocks use bounded skew tolerance.
5. **Read the verified version and select the schema validator** via allowlist. If unsupported, missing when mandatory, wrong type, or conflicting, **reject**.
6. **Validate required claims and cross-claim relationships** per exact schema. Never skip tenant, resource, client, or token-purpose checks just because another parser can read it.
7. **Enforce live business authorization**: scope is merely a baseline condition; the API still verifies owner, tenant, state, and policy on concrete resources.
8. **Emit safe telemetry**: accepted token/profile/schema type, normalized issuer, audience, check results, and rejection reason; **never log raw tokens**.

```mermaid
flowchart TD
    A["API receives access token"] --> B{"JWT or opaque per config?"}
    B -->|JWT| C["Verify signature, algorithm, issuer, audience, lifetime, type"]
    B -->|Opaque| D["Introspection/lookup at trusted source"]
    C --> E{"Proof valid?"}
    D --> E
    E -->|No| X["Reject: invalid token"]
    E -->|Yes| F["Read verified schema version"]
    F --> G{"Version allowlisted?"}
    G -->|No| Y["Reject: unsupported format"]
    G -->|Yes| H["Validate required claims against exact schema"]
    H --> I{"Scope, tenant, owner, policy pass?"}
    I -->|No| Z["Reject: insufficient privilege"]
    I -->|Yes| J["Allow resource processing"]
```

### 5.1. Java pseudocode: dispatching after token verification

This is **design-guiding code**, not an off-the-shelf library API. `jwtVerifier` must use a proper JOSE/JWT library and configured key sources; `verified` represents a token already fully validated by the library.

```java
AuthorizationPrincipal validateAccessToken(String rawBearerToken) {
    // Validator is configured for issuer, audience, algorithms,
    // trusted keys, type=access token, exp/nbf, and token binding if present.
    VerifiedAccessJwt verified = jwtVerifier.verify(
        rawBearerToken,
        "https://auth.example.test",
        "inventory-api"
    );

    // Only access already-verified claims.
    Object rawVersion = verified.claim("token_format_version");
    int version;
    if (rawVersion == null && legacyV1Window.isStillAllowed()) {
        version = 1; // Migration exception, not a default fallback.
    } else if (rawVersion instanceof Integer && ((Integer) rawVersion) == 2) {
        version = 2;
    } else {
        throw invalidToken("Unknown or invalid token format version");
    }

    AuthorizationPrincipal principal;
    switch (version) {
        case 1:
            principal = schemaV1.validate(verified);
            // Legacy v1 applies only within safe permitted resources.
            if (!legacyPolicy.isSafeForThisEndpoint(principal)) {
                throw insufficientScope("Legacy token not allowed");
            }
            break;
        case 2:
            principal = schemaV2.validateRequiredClaims(verified);
            break;
        default:
            throw invalidToken("Unsupported token version");
    }

    if (!principal.hasScope("inventory:write")) {
        throw insufficientScope("Missing required scope");
    }
    // Caller must still enforce permissions and tenant on the actual resource.
    return principal;
}
```

The illustration deliberately **refuses v1 when a token declares another version**. For example, `token_format_version=3` must never "try v2, on failure try v1". Unknown versions must be rejected and recorded per policy so new tokens with mandatory fields are never downgraded.

In real deployments, JSON mappers may parse integers as `Long` or other numeric types; validators should convert **explicitly while preserving integer semantics and range bounds** rather than hardcoding Java class checks as in the pseudocode. Duplicate keys, malformed JSON, and required fields must also be handled consistently across libraries.

### 5.2. Why not infer version from the signing algorithm?

Suppose v1 uses RS256 and v2 uses ES256. A developer might write "RS256 is v1, ES256 is v2". That couples **cryptographic agility** to **schema migration**, increasing risk:

- A legitimate algorithm rotation can cause tokens to be misparsed under the wrong schema.
- Validators might keep deprecated algorithms enabled for edge cases.
- An unverified `alg` header could directly steer parsing paths.

Signing algorithms must be chosen/restricted per configured issuer and token profile; schema version must be resolved independently per contract after verifying the token. **`kid` selects trusted keys, not schema numbers.**

## 6. Upgrading v1 → v2 without disrupting the system

In distributed deployments, **resource servers must understand v2 before the authorization server emits v2**; v1 tokens may still remain on clients until expiration or revocation.

```mermaid
sequenceDiagram
    participant Ops as Operations
    participant RS as Resource Server
    participant AS as Authorization Server
    participant C as Client
    Ops->>RS: Deploy validator supporting v1 + v2
    RS-->>Ops: Verify compatibility, telemetry, health
    Ops->>AS: Enable v2 access token issuance per rollout plan
    C->>AS: Request access token
    AS-->>C: v2 token
    C->>RS: Call API with v2 token
    RS->>RS: Verify and dispatch schema v2
    RS-->>C: API response
    Note over AS,RS: Legacy v1 tokens remain only during migration window
    Ops->>RS: Disable v1 acceptance after deadline and safety checks
```

Practical rollout plan:

1. **Define the v2 contract:** specify token type, issuer, audience, claim names/types, required/optional status, semantics, canonical data, and rejection rules.
2. **Deploy updated validators at RS:** include explicit v1/v2 branches. Restrict legacy v1 to endpoints safe without v2 claims; never let v1 call multi-tenant endpoints lacking tenant proof.
3. **Test before issuing:** build valid/invalid test token suites per version covering signature/issuer/audience/type, wrong data types, unknown versions, and unauthorized access.
4. **Enable v2 issuance gradually:** roll out by environment, client, resource, or small canary percentage if policy permits. Never emit v2 to an RS that cannot validate it.
5. **Monitor:** track valid v1/v2 counts, `unsupported_version`, `invalid_token`, and application impact; collect metrics without logging raw tokens.
6. **End v1 issuance:** AS stops minting v1 and records the final cutoff; RS maintains compatibility only across the remaining lifetime window of issued tokens.
7. **Retire v1 acceptance:** once TTL windows, revocation policies, and legacy drain conditions are met, remove legacy code and update docs/tests.

If v1 bearer tokens have a 15-minute TTL, how long the RS must keep accepting v1 after issuance stops ties to **the maximum remaining lifetime** plus reasonable clock skew and cache windows. **Do not assume waiting 15 minutes is enough** if an un-upgraded AS node can still mint v1 or renewal flows keep emitting v1.

### 6.1. Compatibility matrix

| Supported by RS | v1 token | v2 token | Unknown v3 token |
| --- | --- | --- | --- |
| **Old RS (v1-only)** | Allowed per v1 policy only | **Reject**, never guess structure | Reject |
| **Migrating RS (v1 + v2)** | Allowed only within permitted scope/time window | Allowed if verification and policy pass | Reject |
| **New RS (v2-only)** | Reject | Allowed if verification and policy pass | Reject |

"Allowed" cells in the table mean only that **the token proceeds to authorization**, not that every request succeeds. Scope, tenant, owner, and resource state can still reject the call.

### 6.2. Rollback and backward compatibility

If v2 causes issues and requires rollback:

- Before enabling v2 on the AS, verify whether old RS nodes handle v2 safely. Typically **you cannot immediately roll back RS to v1-only** while clients hold live v2 tokens.
- You may halt **new v2 issuance** if planned, yet RS must still handle remaining valid v2 tokens or revoke them via established procedures.
- Rollback plans must cover refresh tokens, login sessions, JWKS/introspection caches, and staggered AS nodes.
- If v2 patched a **critical authorization flaw**, re-enabling v1 for compatibility may be unsafe; prioritize revocation, forced re-login, or least-privilege fallback per security decision.

**Never guarantee easy rollback by making validators accept missing or malformed versions by default.** That creates a security downgrade path.

## 7. Migrating JWT ↔ opaque or switching token profiles

A larger transition switches **JWT access tokens** to **opaque tokens**, or opaque to JWT. Here "version" must be handled at the **protocol/transport and validator layer**, not merely by adding a claim.

Architectural sketch:

```text
Client
  |
  | Authorization: Bearer <access_token>
  v
Resource Server
  |--- Permitted JWT mode: verify JWS, issuer, aud, typ, exp ...
  |
  +--- Permitted Opaque mode: introspect with AS,
                               verify active, aud, scope ...
```

The RS must explicitly configure which modes are allowed per issuer/audience/profile. Format traits can guide **technical routing** to a validator, yet "having two dots" or a prefix is never proof of validity. Whichever branch runs, the final decision still rests on **trusted verification** and identical resource authorization policies.

For OIDC, **ID tokens** follow a client-targeted profile. Both ID tokens and access tokens being JWTs **never** allows sharing a single purpose-blind validator. If an ID token carries `aud=client-id`, the resource server must reject it even with a valid issuer and signature. Maintain separate validators and contracts per token type.

### 7.1. Refresh tokens and migration

Refresh tokens go to the **authorization server**, not resource servers. Multiple refresh token generations may coexist during migrations; the AS must identify and protect them under issuance/rotation/revocation policies.

- **Refresh token rotation** prevents old tokens from being reused after successful exchange; reuse detection can trigger revoking the token family.
- **Refresh token format version** governs how the AS parses issued credentials (e.g., storage structure or envelope). These two mechanisms are independent yet must coordinate during upgrades.
- Because refresh tokens outlive access tokens, legacy deprecation windows may need extension—or **upgrading to the new generation upon valid refresh**.
- Never send refresh tokens or ID tokens to RS nodes so RS can "figure out v1/v2"; each token goes strictly to its designed recipient.

## 8. Common security pitfalls in token versioning

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Trusting `token_format_version=2` before verifying signature | Attacker alters payload to pick a laxer parser | Verify trusted issuer/keys/algorithms before trusting claims |
| `try parse v2; catch -> parse v1` | Invalid v2 tokens get downgraded to legacy v1 | Dispatch by verified version; reject unknown/invalid |
| Treating `kid` or `alg` as schema version | Confuses key rotation with permission changes; widens algorithms beyond policy | Decouple key/algorithm choice from schema version |
| Omitting `typ` and `aud` checks | ID tokens or tokens for other APIs are accepted wrongly | Verify token type, issuer, audience, and profile |
| Missing version always falls back to v1 | Legacy parser lingers indefinitely | Allow v1 only inside bounded migration with a firm cutoff |
| v2 changes `scope` semantics without versioning/contract | Resource server misreads permissions | Keep standard profiles; define new claims and matching validators |
| v1 lacks tenant, so v2 API trusts client input for tenant | Cross-tenant read/write bypass | Reject legacy on tenant-scoped endpoints or use trusted lookup |
| Loose JSON parser and claim type checks | Duplicate keys, type coercion, malformed claims parsed inconsistently | Strict schema validation, parser testing, reject ambiguous inputs |
| RS drops v1 before AS stops issuing v1 | Mass failures on valid traffic | Coordinate AS–RS rollout matrix and TTL drain |
| Caches/introspection serve old schema too long | Revocations and permission updates lag | Appropriate TTL/invalidation and dynamic policy evaluation |
| Logging full JWTs to debug version issues | Exposes bearer tokens or identity data | Log minimal metadata, never raw tokens |
| Assuming new version automatically stops replay | Stolen v2 bearer tokens can still be reused | Short TTL, secure storage, revocation, DPoP/mTLS where needed, anti-replay policy |

Notably, bumping `token_format_version` does not alter a token's **bearer** nature. If an access token is stolen, whoever holds it can still try using it until expiry or supplemental rejection controls intervene. Lifetime limits, revocation, secure storage, XSS defenses, and **sender-constrained access tokens** (mTLS/DPoP) are separate security layers that schema numbering cannot replace.

## 9. Required test suite for v1/v2

To validate a migration, build a test token suite covering both valid signatures/states and failure cases:

| Case | Expectation |
| --- | --- |
| v2 with valid issuer, audience, type, signature, expiry, and required claims | Proceeds to v2 authorization |
| Valid v1 within migration window on permitted legacy endpoint | Proceeds to restricted v1 authorization |
| v1 after cutover | Reject |
| Unsupported `token_format_version=3` | Reject; no fallback |
| Missing version once v1 is disabled | Reject |
| Version as `"2"`, `2.5`, `null`, or array | Reject under integer schema |
| Missing `tenant_id` on v2 user token where policy requires it | Reject |
| Valid scope claim but wrong tenant | Deny resource access |
| Bad signature, disallowed algorithm, `kid` absent from trusted keys | Reject before trusting version |
| Foreign issuer or audience targeting another API | Reject |
| OIDC ID token presented as API access token | Reject per type/profile/audience |
| Expired token or before `nbf` | Reject |
| JWT with duplicate claim keys or invalid JSON types | Reject consistently |
| Opaque token with `ot_v2_` prefix that is missing/revoked | Reject after state verification |
| Old RS receiving v2 | Fail safely without wrong authorization |
| Rollback while v2 tokens remain valid | System follows explicit plan; never accepts tokens arbitrarily |
| Mixed RS node versions deployed | No privilege escalation; availability matches deployment matrix |

Run tests with **test issuers/keys**, synthetic data, and controlled clocks. Unsigned hand-built payloads **are insufficient** to validate full JWT verification flows. When using introspection, also test AS unavailability, stale caches, and revoked states.

## 10. Token format version design checklist

Before issuing v2 tokens, verify:

1. **Scope:** Are you versioning application schema, JWT profile, opaque representation, or token protection? Is the decision documented?
2. **Contract:** Are version claim name, data type, allowed values, required claims, v1/v2 semantics, and missing/invalid-version rules specified?
3. **Trust boundary:** Does the resource server trust version **only after** verifying issuer, signature/introspection, audience, token type, and expiration?
4. **Token separation:** Do ID tokens, access tokens, refresh tokens, and authorization codes have dedicated recipients, profiles, and validators?
5. **Compatibility:** Are AS issuance / RS acceptance matrices, legacy support windows, rollout plans, and rollback plans defined?
6. **Authorization:** Does the v2 validator enforce tenant, scope, owner, and resource state; is legacy v1 blocked from endpoints lacking required proof?
7. **Key rotation:** Are `kid`, JWKS, and algorithm allowlists managed independently of schema version?
8. **Lifecycle:** Are TTLs, renewal, revocation, introspection/caching, and refresh token rotation accounted for until v1 retirement?
9. **Observability:** Are accepted/rejected version counts and reasons metered without logging raw tokens?
10. **Security testing:** Were unknown/invalid versions, downgrade fallbacks, type confusion, wrong claim types, wrong audience, expired tokens, and rollback tested?

## Summary

**Token format version is a contract between issuer and consumer governing how tokens are parsed and understood.** It may appear as an application claim in a JWT, server-side metadata for opaque tokens, or a profile/format change. Versioning **never replaces** signatures, introspection, audience, scope, lifetime, revocation, or resource-level authorization. When upgrading, specify clear schemas, verify tokens before trusting versions, support concurrent versions only within bounded windows, reject unknown versions, and retire legacy support in a controlled manner.

**References:** RFC 7519 (JSON Web Token); RFC 7515 (JSON Web Signature); RFC 7516 (JSON Web Encryption); RFC 8725 (JWT Best Current Practices); RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens); RFC 7662 (OAuth 2.0 Token Introspection); RFC 7009 (OAuth 2.0 Token Revocation); RFC 9700 (OAuth 2.0 Security Best Current Practice); OpenID Connect Core.
