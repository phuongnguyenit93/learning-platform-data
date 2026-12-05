# Migrating from Opaque Tokens to JWT

## 1. Scenario: Reducing Introspection Load Without Weakening Authentication

A platform has multiple Resource Servers (RS): `orders-api`, `billing-api`, and `profile-api`. Currently the Authorization Server (AS) issues **opaque access tokens**. Each RS verifies Bearer tokens via **RFC 7662 introspection**. This approach lets the AS keep centralized token state and make revocation take effect quickly, but every cache miss adds a network call, latency, availability dependency, and load on the AS.

The platform team wants to migrate to **JWT access tokens** so RSs can verify signatures and claims locally using public keys from JWKS:

```text
Trước:
Client -> RS -> AS /introspect -> token state

Sau:
Client -> RS -> local JWT signature + claims validation
                     |
                     +-> JWKS public keys (cached/rotated)
```

If you only change the token format and drop introspection, the system may reduce latency but **loses the ability to immediately know when a specific JWT has just been revoked**. A JWT with a valid signature can still be accepted until `exp` if the RS only checks signature/claims offline.

The lesson **"Migrating from Opaque Tokens to JWT"** belongs to the **"Migration"** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. The module covers opaque access tokens in OAuth 2.0, differences from JWT, introspection, scope, audience, expiration, revocation, caching, and fault tolerance.

**Goal:** plan a phased migration, define the token contract, run safely in parallel, control key lifecycle/revocation, and provide rollback without accepting invalid tokens.

> **Principle:** Migrating from opaque to JWT is a **change in trust and revocation model**, not just swapping the token string. The RS must verify signature, issuer, audience, expiration, and permissions for the exact resource; rollout must prove both the old path and the new path.

## 2. Opaque and JWT: Two Ways to Represent an Access Token

An **opaque access token** is typically a reference string that carries no directly readable claims. The RS sends the token to the AS introspection endpoint; the AS returns status and metadata according to the RS caller's permissions.

```text
otk_4f9b0e7a... (illustrative opaque reference)
```

A **JWT access token** is a token with JWT structure, usually signed as JWS. A JWT has a header, payload, and signature; the Base64URL-encoded payload is **not encrypted by default**, so anyone holding the token can read its claims.

```text
BASE64URL(header).BASE64URL(payload).BASE64URL(signature)
```

A JWT **is not automatically an access token**. OAuth 2.0 is an authorization framework; JWT is a token format. When issuing JWTs as OAuth access tokens, follow the **JWT Profile for OAuth 2.0 Access Tokens (RFC 9068)** and the AS/RS contract.

| Aspect | Opaque token + introspection | JWT access token offline validation |
| --- | --- | --- |
| Token data | Reference, claims reside at AS | Claims reside in JWT payload |
| Verification | RS calls AS, can cache | RS checks signature and claims with trusted key |
| Runtime dependency | AS/network on cache miss | Less AS dependency if JWKS keys are cached |
| Revocation | AS can return inactive on next introspection | Offline RS may keep accepting until exp without a revoke channel |
| Latency | Has network/cache miss cost | Usually lower, local crypto |
| Privacy | Fewer claims exposed from token string | Claims readable if JWS is not encrypted |
| Key lifecycle | RS introspection client credential + AS transport trust | Signing private key, JWKS public keys, rotation |
| State auditability | AS is the central source of state | Needs extra mechanisms to know latest state |

**Neither format is always better.** Choose based on latency, scale, revocation requirements, privacy, key management, multi-resource audience, and operability.

## 3. Distinguishing JWT Access Tokens from ID Tokens

A critical migration mistake is taking an **ID token** from an OpenID Connect login and sending it to an API as an access token.

| Token type | Intended for whom? | Purpose |
| --- | --- | --- |
| OAuth access token | Resource Server / API listed in audience | Access resources with scope/authority |
| OpenID Connect ID token | OIDC Client / relying party | Assert login event and user identity to the Client |
| Refresh token | Authorization Server token endpoint | Obtain new access tokens per grant |

**An ID token does not replace an access token.** Even though both may be JWTs and both contain `sub`, an API must not accept an ID token just because its signature is valid.

For JWT access tokens under RFC 9068, check **`typ: at+jwt`** in the protected header and the access-token profile validation rules. Do not rely on a self-named `token_type` claim or just checking for three dot-separated segments.

**Do not parse an untrusted JWT payload to grant permissions.** Header/payload are untrusted data until signature, issuer, audience, timestamps, token profile, and policy are verified.

## 4. When Should You Consider Migrating?

Valid drivers may include:

- Introspection QPS/latency grows with the number of RSs and API traffic.
- AS/network outages prevent many RSs from verifying new tokens after cache misses.
- Multiple RSs across regions need local verification and the AS cannot scale accordingly.
- The system has mature signing-key governance, JWKS distribution, and rotation.
- Claims needed for authorization can be safely issued in the access token and versioned.

However, **JWT does not automatically solve**:

- Immediate per-token revocation.
- Frequently changing tenant/object-level authorization.
- Privacy when tokens contain PII or business metadata.
- Key compromise, JWKS outages, or signing key rotation.
- Audience isolation across multiple APIs.
- Authorization state changes after token issuance.

### Decision table

| Condition | Opaque is usually suitable when | JWT is usually suitable when |
| --- | --- | --- |
| Revocation | Latest AS state is needed | Clear TTL/revocation strategy is acceptable |
| Network | RS always has a path to the AS | RS needs local validation |
| Scale | Introspection has sufficient capacity | High RS scale, well-distributed JWKS |
| Claims | Prefer not to expose metadata | Minimal, non-sensitive claims |
| Key operations | Prefer RS not holding token signing trust | KMS/HSM and rotation process exist |
| Consistency | Centralized state is priority | Signed snapshot within lifetime is acceptable |

**Migration is only worth doing when the trade-offs are approved by the security owner, AS owner, and RS owners.** If only one service needs low latency, you can pilot JWT for that specific audience instead of migrating the entire ecosystem.

## 5. Architecture Before and After Migration

```mermaid
flowchart TB
    C[OAuth Client] --> AS[Authorization Server]
    AS -->|Opaque access token| C
    C -->|Bearer opaque| R[Resource Server]
    R -->|POST RFC7662| AS
    AS --> S[(Token / Grant State)]

    C2[OAuth Client] --> AS2[Authorization Server]
    AS2 -->|Signed JWT access token| C2
    C2 -->|Bearer JWT| R2[Resource Server]
    R2 -->|Fetch / cache JWKS public keys| J[JWKS endpoint]
    AS2 --> K[Signing key in KMS/HSM]
```

In the JWT architecture:

1. The AS signs access tokens with a **private signing key**.
2. The AS publishes **public verification keys** in JWKS.
3. The RS only trusts JWKS from a configured trusted issuer; it never takes a key URL from the JWT header.
4. The RS verifies the signature using an allowlisted algorithm, checks claims, and checks policy.
5. The RS checks scope/authority, tenant/object, and sender-binding before allowing the operation.

**The private signing key must never be distributed to RSs or Clients.** An RS only needs the public verification key for asymmetric algorithms. If a symmetric MAC algorithm is used, every verifier holding the secret can also sign tokens; that changes the trust boundary and is usually unsuitable for multiple independent RSs.

## 6. Standardizing the JWT Access Token Contract Before Issuance

Do not let each RS infer claims on its own. The AS and RSs need a versioned **token contract**.

Illustrative JWT access token payload example:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-17",
  "aud": ["https://orders.example.test"],
  "client_id": "web-orders",
  "iat": 1893455400,
  "exp": 1893456000,
  "jti": "jwt-test-7c9f",
  "scope": "orders.read orders.write"
}
```

Important claims:

| Claim | Meaning | RS policy |
| --- | --- | --- |
| `iss` | Issuer | Exact trusted issuer, never trust unfamiliar issuers |
| `sub` | Subject | Can be a user or principal depending on grant/profile |
| `aud` | Resource recipient | Must include the current API |
| `client_id` | OAuth Client that requested the token | Do not confuse with user `sub` |
| `iat` | Issued-at time | Used for policy/diagnostics, check reasonableness |
| `exp` | Expiration time | Mandatory to validate |
| `jti` | Token identifier | Can support denylist/audit, does not create revocation on its own |
| `scope` | Granted scopes | Map accurately to authorities and route policy |

**RFC 9068 specifies the profile and concrete claim/header requirements.** The example above illustrates the contract, not an exhaustive list for every grant. Check the actual standard and profile, including `typ`, signature algorithm, `nbf` if used, and claim semantics before rollout.

Do not put passwords, refresh tokens, signing secrets, unnecessary PII, or the entire user profile into a JWT. **A JWS signature ensures integrity/authenticity, not payload concealment**; if confidentiality is genuinely needed, evaluate JWE and compatibility support separately.

## 7. Audience: One JWT Should Not Be a Master Key

Audience is one of the most important boundaries when multiple RSs trust the same issuer.

```text
JWT T_orders:
  iss = https://auth.example.test
  aud = https://orders.example.test
  scope = orders.read

JWT T_billing:
  iss = https://auth.example.test
  aud = https://billing.example.test
  scope = billing.read
```

**orders-api must reject T_billing**, even if:

- The signature is valid.
- The issuer is valid.
- The subject matches the current user.
- The token is not expired.
- The AS is the same system.

A broad audience like `aud=["orders","billing","profile"]` increases blast radius if a token leaks. Issue narrow audiences per resource, allowing multi-audience only when architecture and policy truly require it.

**Do not trust an audience sent by the Client outside the token or inferred from the request hostname.** The RS must compare against a trusted configured expected audience. Check exact string/array semantics per the contract; avoid substring matching.

## 8. Scope and Authority Mapping Must Match the Opaque Flow

Before migration, introspection might return:

```json
{
  "active": true,
  "scope": "orders.read orders.write",
  "aud": ["https://orders.example.test"]
}
```

After migration, the JWT access token must express the **same granted permissions** per the contract:

```json
{
  "iss": "https://auth.example.test",
  "aud": ["https://orders.example.test"],
  "scope": "orders.read orders.write",
  "exp": 1893456000
}
```

Spring Resource Server usually maps scopes to authorities prefixed with `SCOPE_`, e.g. `orders.read` → `SCOPE_orders.read`. If the opaque flow uses custom claim/authority mapping, the JWT flow must reproduce those semantics explicitly.

**Do not automatically escalate scopes when changing formats.** For example, if the old opaque token only had `orders.read`, the corresponding JWT must not automatically gain `orders.write` just because a Client or RS converter has a default role.

Equivalence test:

| Token | GET order | POST order |
| --- | --- | --- |
| Opaque active, `orders.read` | Allow if object policy passes | Deny |
| JWT valid, `orders.read` | Same result | Same result |
| Opaque active, `orders.write` | Per separate policy | Allow if policy requires |
| JWT valid, `orders.write` | Same result | Same result |
| JWT valid signature, wrong audience | Deny | Deny |

**Authorization parity is a migration prerequisite**, not merely passing JWT signature verification.

## 9. Expiration, Not-Before, and Clock Policy

A JWT access token typically has a finite lifetime:

```text
iat = 12:00:00
exp = 12:10:00
token lifetime = 10 minutes
```

The RS must check:

- `exp`: do not accept tokens past expiration.
- `nbf` if present: do not accept before the valid-from timestamp.
- Clock skew/leeway: configured small, justified, and consistent across RSs.
- `iat`: if policy uses it, reject implausible issued-at values (too far in the future or lifetime exceeding maximum).
- Lifetime: AS must not issue JWT access tokens longer than allowed by security policy.

**Do not use `iat` in place of `exp`** and do not accept a JWT just because the signature is valid. Clock drift on RSs can cause false rejects or overdue acceptance windows; monitor NTP/clock offset.

With offline JWT validation, **a token does not disappear from all RSs when the user logs out**. If `exp` still has 9 minutes remaining and there is no revocation mechanism, an RS can continue accepting it for the remaining time.

## 10. Revocation: The Biggest Change When Moving Away from Introspection

With opaque tokens, the AS can mark a token inactive and the RS sees it on the next introspection (aside from cache staleness). With offline JWTs, the signature remains valid after the AS revokes a specific token.

Options:

| Mechanism | How it works | Trade-off |
| --- | --- | --- |
| Short-lived JWT | Limit `exp` to be short | Slowest revocation up to nearly the remaining lifetime |
| `jti` denylist | RS looks up revoked state | Adds state/network/cache and synchronization |
| Token introspection for JWT | RS still queries AS state | Reduces offline benefit; usable for sensitive operations |
| User/grant version | RS compares version with current state | Requires state lookup and version semantics |
| Signing key revoke | Stop trusting a key | Can invalidate many JWTs sharing the key, not just one token |
| Back-channel invalidation | Push revoke events to RS caches | Requires reliable delivery, ordering, and replay/recovery |

**No option is free.** Short TTL increases refresh traffic; a denylist adds lookups; introspection reduces AS independence; key revocation has a large blast radius. Choose per the revocation requirements of each resource/operation.

## 11. Choosing a Revocation Strategy by Sensitivity Level

Not every endpoint has the same requirements:

| Resource/operation | Strategy to consider | Reason |
| --- | --- | --- |
| Reading user-scoped public catalog | Short-lived offline JWT | Low risk, prioritize latency |
| Reading personal orders | JWT + short TTL + object authorization | Needs user/order authorization, approved revoke window acceptable |
| Changing email/credentials | Online grant/account state check | Sensitive to account disable/revoke |
| Transferring funds/refunds | JWT signature + online authorization/revocation guard | Wrong decision has high impact |
| Admin/privileged API | Short-lived JWT + online policy/denylist or introspection | Needs fast permission revocation |

**A valid JWT does not replace business authorization.** A token may still have a valid signature while the account has been disabled, the order changed owner, the tenant was suspended, or policy risk changed.

For sensitive endpoints, **opaque tokens or online introspection** can be retained for a longer period, while JWT is used for APIs with an appropriate revocation window. Migration can be **by audience/route/client**; all-or-nothing is not mandatory.

## 12. Signing Keys and JWKS: Which Public Key Does the RS Trust?

The AS signs JWTs with a private key. The RS fetches public keys via a **JSON Web Key Set (JWKS)** from a trusted endpoint configured by issuer/discovery metadata.

```json
{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "kid": "as-signing-2026-02",
      "alg": "RS256",
      "n": "base64url-modulus",
      "e": "AQAB"
    }
  ]
}
```

This is an illustrative JWKS with public key values replaced by placeholders. **Never publish private key parameters** (`d`, `p`, `q`, `dp`, `dq`, `qi`) in a public JWKS endpoint, logs, or repositories.

The RS needs to:

1. Trust **issuer/JWKS URI from configuration or verified metadata**, never trust URLs from the JWT header.
2. Select a key by `kid` in the fetched key set, treating `kid` as an untrusted hint until signature verification succeeds.
3. Verify the signature with the deployment/profile's **algorithm allowlist**.
4. Check issuer, audience, exp/nbf, and access-token profile.
5. Have a JWKS cache, refresh policy, and unknown `kid` handling behavior.

**The private signing key must never be distributed to RSs or Clients.** An RS only needs the public verification key for asymmetric algorithms. If a symmetric MAC algorithm is used, every verifier holding the secret can also sign tokens; that changes the trust boundary and is usually unsuitable for multiple independent RSs.

## 13. Signing Algorithms: Allowlist, Never Take the Algorithm from the Token as Policy

Example JWT header:

```json
{
  "alg": "RS256",
  "kid": "as-signing-2026-02",
  "typ": "at+jwt"
}
```

Rules:

- **Only allow configured algorithms** (e.g., RS256 per profile/deployment); never accept `alg=none`.
- Never downgrade from asymmetric signature to HMAC if verification fails.
- Never use `kid` as a file path/URL; only look it up in trusted JWKS.
- Never treat header/payload as trusted before signature verification.
- Never let a token declare `jku`/`x5u` for the RS to fetch keys from an attacker-controlled host.
- Never reuse the same trust configuration for ID tokens and access tokens if validation profiles differ.

**Algorithm agility must be governed through config and rollout**, not through whatever `alg` value a Client supplies in a token.

A JWT that is syntactically valid with three segments can still have a forged signature, wrong issuer, wrong audience, be expired, or not be an access token.

## 14. Key Rotation: Controlled Overlap Between Old and New Keys

A normal procedure:

```mermaid
sequenceDiagram
    autonumber
    participant A as Authorization Server
    participant J as JWKS endpoint
    participant R as Resource Servers
    A->>J: Publish new public key K2
    R->>J: Refresh JWKS
    J-->>R: K1 + K2
    Note over R: RS trusts K1 and K2
    A->>A: Begin signing new JWTs with private K2
    A-->>R: JWT signed by K2
    Note over R: Verify with cached/refreshed K2
    A->>J: Retain K1 through overlap
    Note over A,J: Wait for old K1-signed tokens to expire
    A->>J: Remove K1 after approved retirement window
    R->>J: Refresh JWKS
    J-->>R: K2 only
```

**Order matters:**

1. Generate K2 in KMS/HSM; only the AS signer may use the private key.
2. Publish the **K2 public key** to JWKS before issuing JWTs signed with K2.
3. Wait for cache/refresh propagation across all RSs.
4. Switch AS signing to K2.
5. Keep K1 public key in JWKS for at least **the longest K1 token lifetime + clock skew + propagation/cache safety margin**.
6. After overlap, retire K1 per the change plan.

If the AS starts signing with K2 before RSs have K2, unknown `kid` values will cause authentication failures. If K1 is removed too early, valid K1-signed JWTs are rejected.

**Do not rotate by deleting all keys and republishing**, unless an incident/key compromise requires it and the blast radius is accepted.

## 15. Unknown kid, JWKS Outages, and Refresh Storms

A new JWT has a `kid` not yet in cache:

```text
RS receives JWT with kid=K2
  -> no matching key in local JWKS cache
  -> refresh JWKS once (bounded/coalesced)
  -> if K2 appears, verify
  -> otherwise reject
```

When many tokens share an unknown `kid`, if every request fetches JWKS independently, the AS/JWKS endpoint can suffer a **refresh storm**. The RS must:

- Coalesce refreshes per issuer.
- Rate-limit/negative-cache unknown `kid` for a short controlled period.
- Enforce HTTP connect/read/total deadlines.
- Use bounded retries and circuits/bulkheads.
- Keep trusted cached keys during outages per policy, but **never accept unverified keys**.
- Alert on unknown `kid` spikes and JWKS fetch failures.

**An unknown kid does not by itself prove the token is an attack**: it could be a new key rollout or a stale RS cache. Still, never accept tokens by skipping signature verification when JWKS is down.

An RS can continue verifying tokens with **keys already trusted and still in local cache** when the JWKS endpoint is temporarily down, if policy/key status permits. This is an availability trade-off; key compromise/retirement requires an **explicit invalidation/revoke-key channel** so cached keys are not trusted indefinitely.

## 16. Private-Key Compromise: Key-Level Blast Radius

If private signing key K1 is exposed:

- An attacker can sign forged JWTs with `kid` K1 and forged issuer/claims.
- Any RS still trusting public K1 may verify the forged signature.
- Simply removing K1 from JWKS does not guarantee all RSs pick it up immediately; JWKS caches/refresh intervals may retain the key.
- Legitimate K1-signed JWTs are also affected under the same key.

**Incident response differs from normal rotation:**

1. Confirm key alias/`kid` and scope of compromise.
2. Stop the signer from using K1, isolate the KMS/HSM identity, and audit signing operations.
3. Issue K2 via an emergency key ceremony.
4. Propagate a **key revocation/denylist signal** or force RSs to refresh/invalidate K1 per policy.
5. Identify RS pods/regions still caching K1 and verify enforcement time.
6. Revoke/expire potentially forged JWTs, considering token lifetime and online validation.
7. Inspect logs/audits, token issuance, and access patterns during the compromise window.
8. Do not rely solely on changing `kid` at the AS; RS trust caches must be updated.

**Normal key rotation is not per-token revocation.** Deleting a key can reject all live JWTs signed by that key, whereas revoking a specific `jti` requires separate state or online checks.

## 17. JWT Claims and Privacy: Do Not Turn the Payload into a User Profile

JWT JWS payloads are Base64URL-encoded, not encrypted. Anyone holding the token can read the payload contents, even when sent over TLS.

Issue **minimal claims**:

```json
{
  "iss": "https://auth.example.test",
  "sub": "opaque-subject-reference",
  "aud": ["https://orders.example.test"],
  "client_id": "web-orders",
  "scope": "orders.read",
  "iat": 1893455400,
  "exp": 1893456000,
  "jti": "random-token-id"
}
```

Do not put in:

- Email, phone number, address, or unnecessary identifying info.
- Account numbers, payment details, order history.
- Refresh tokens, passwords, session cookies, Client secrets.
- Internal policy contents or sensitive tenant data.
- Private keys, symmetric signing secrets, or abusable KMS references.

**A JWT signature does not hide data.** If the payload leaks via browser storage, logs, traces, crash dumps, or URLs, claims remain readable. Avoid putting tokens in URLs; Bearer tokens should be sent in the Authorization header over TLS.

If confidentiality is needed, consider **JWE** based on threat model and compatibility; do not encrypt payloads with an unstandardized custom format.

## 18. Migration Inventory: Mapping the Whole Ecosystem Before Changing

Before coding, list:

| Group | What to collect |
| --- | --- |
| OAuth Clients | grant types, client authentication, refresh behavior, token storage |
| Authorization Server | token issuance, introspection, revoke, consent, signing capability, JWKS |
| Resource Servers | audience, scope, validator, cache, error semantics, Spring version |
| Gateways/BFF | token forwarding, token exchange, header rewriting, caching |
| Service-to-service | client credentials, workload identity, sender binding |
| Multi-tenant | tenant isolation, issuer/audience mapping, authorization version |
| Observability | AS QPS, cache hit/miss, latency, revoke propagation, error taxonomy |
| Operations | key custody, secret rotation, incident response, release ownership |

**Do not inventory only the number of APIs.** You must know where tokens are sent, which Clients use them, which claim/authority mappings are trusted, where refresh tokens live, and which services may cache principals.

### Compatibility table per RS

```text
RS name | issuer | audience | scopes | opaque support | JWT support
orders  | auth-A | orders   | orders.* | yes | planned
billing | auth-A | billing  | billing.*| yes | no
profile | auth-B | profile  | profile.*| yes | pilot
```

One issuer can serve multiple audiences; **each RS must validate its expected audience**. Do not enable JWT globally if some RSs are not yet upgraded or issuer trust differs.

## 19. Defining Token Versions and the Migration Contract

AS and RSs must agree on:

- JWT access token per **RFC 9068** or a clearly documented custom profile.
- Issuer URI, audience values, algorithm allowlist, `kid`, and JWKS URI.
- Claim types/semantics: `sub`, `client_id`, `scope`, `exp`, `iat`, `jti`, `cnf` when present.
- Maximum lifetime, clock skew, `nbf` policy.
- Token type/header validation (e.g., `typ=at+jwt` per profile).
- Which Client grants receive JWTs; which grants keep opaque tokens.
- Revocation/denylist/back-channel policy.
- Error mapping and log redaction.

**Versioning should not rely solely on counting dots.** An opaque token can contain dots; a three-segment string is not necessarily a trusted JWT. The RS must select the validator via **explicit issuer/client/resource configuration or a routing contract**, and then verify strictly.

Do not use untrusted JWT header `jku`/`iss` to discover issuers or JWKS URLs automatically. If multiple issuers are supported, map by **trusted request/resource context** and an issuer allowlist, and then that issuer's validator must verify the exact `iss` claim.

## 20. Migration Strategy: Expand, Migrate, Contract

A safe rollout is divided into three phases:

```mermaid
flowchart LR
    E[Expand] --> M[Migrate]
    M --> C[Contract]
    E --> E1[RS can validate JWT; AS can issue JWT; old opaque remains]
    M --> M1[Canary Clients/RS; compare outcomes; shift issuance]
    C --> C1[Stop new opaque issuance; drain old tokens; retire introspection]
```

**Expand:**

- AS can issue JWTs for pilot audiences/Clients while the old opaque flow remains running.
- RS deploys the JWT validator and JWKS caching without forcing all Clients to use JWT yet.
- Test key rotation, issuer/audience, claims, revocation, and rollback.

**Migrate:**

- Shift one Client or audience at a time via canary.
- RS accepts only the two configured token profiles; never accept "anything that parses."
- Monitor auth parity, invalid-token rates, AS introspection QPS, JWKS errors, latency, and revocation SLO.

**Contract:**

- Stop issuing new opaque tokens for migrated scopes.
- Wait for old opaque tokens to expire or revoke per plan.
- Keep the introspection endpoint and RS support through the overlap/rollback window.
- Retire the opaque path only after **no legitimate opaque token traffic remains** and all consumers have migrated.

**Do not collapse all three phases into a single release flag.** Each step needs exit criteria, an owner, telemetry, and a rollback decision.

## 21. Dual Acceptance: RS Supporting Opaque and JWT During Overlap

During migration, old Clients may still send opaque tokens while pilot Clients send JWTs. The RS must support **two authentication mechanisms with separate policies**, while sharing a common authorization contract where possible.

```mermaid
flowchart TD
    R[Protected request with Bearer token] --> C{Configured token-format route}
    C -->|Opaque profile| O[Opaque AuthenticationManager]
    C -->|JWT profile| J[JWT AuthenticationManager]
    O --> I[RFC7662 introspection]
    J --> V[Signature + JWKS + claims validation]
    I --> P[Common principal/authority contract]
    V --> P
    P --> A[Scope, tenant, object, sender policy]
    A --> D[Allow or deny]
```

**Mandatory conditions:**

- Each format has its **own validator** and trust configuration.
- The opaque manager must never issue an Authentication when introspection fails.
- The JWT manager must never fall back to opaque when signature/claims are invalid.
- Both must map scopes/principals with verified semantics.
- Expected issuer/audience is bound to resource/client configuration.
- Unknown/ambiguous formats must be rejected.

### How to select format?

In order of preference:

1. **Separate endpoints/audiences or deployments** if architecture permits; routing is easiest to audit.
2. If on the same endpoint, use an **explicit issuance/routing contract** agreed between AS and RS.
3. If classifying from the token string is unavoidable, use it only to pick among **fixed, allowlisted validators**; the format classifier grants no authority.
4. Once a validator is selected and fails, **reject**; never try another validator to "rescue" the request.

**Do not just count dots and treat a token as a valid JWT.** An opaque string can have dots, and a JWT can be forged. Selecting a candidate validator is a routing step; signature/issuer/audience/profile validation establishes trust.

## 22. Avoiding Validator Fallback and Token Confusion

An anti-pattern:

```text
try JWT validation
if signature fails:
    try opaque introspection
if introspection fails:
    allow if token has known subject
```

This is a dangerous design. Tokens can be probed across multiple trust paths; a signature failure must never be interpreted as a reason to trust the token in another validator.

**Correct design:**

```text
candidate = deterministic, trusted routing rule(request/token profile)

if candidate == JWT:
    validate JWT completely
    any failure -> reject
else if candidate == OPAQUE:
    introspect through configured trusted AS
    any failure -> reject
else:
    reject unknown/ambiguous format
```

Required tests:

- Invalid JWT signature must not be introspected as opaque.
- Wrong JWT issuer/audience must not be retried through another manager.
- Invalid opaque token must not be parsed as a JWT to receive a fake principal.
- Unknown token format is rejected.
- Client cannot pick the validator via untrusted query parameters/headers.
- A JWT meant for billing must not work at orders even from the same AS.

**Do not use an unverified `iss` claim to fetch an arbitrary JWKS URL.** With multiple issuers, map only to issuers in a trusted registry, and then the decoder verifies the signature and exact `iss`.

## 23. Spring Security 6: Configuring a Standalone JWT Resource Server

A JWT-only configuration for an RS with a fixed issuer and audience:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;

import java.util.List;

@Configuration
class OrdersJwtConfiguration {
  private static final String ISSUER =
      "https://auth.example.test";
  private static final String AUDIENCE =
      "https://orders.example.test";

  @Bean
  JwtDecoder ordersJwtDecoder() {
    NimbusJwtDecoder decoder = NimbusJwtDecoder
        .withJwkSetUri("https://auth.example.test/.well-known/jwks.json")
        .jwsAlgorithm(SignatureAlgorithm.RS256)
        .build();

    OAuth2TokenValidator<Jwt> issuerAndTime =
        JwtValidators.createDefaultWithIssuer(ISSUER);

    OAuth2TokenValidator<Jwt> audience = jwt ->
        jwt.getAudience().contains(AUDIENCE)
            ? OAuth2TokenValidatorResult.success()
            : OAuth2TokenValidatorResult.failure(
                new OAuth2Error("invalid_token",
                    "Required audience is missing", null));

    decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(
        issuerAndTime, audience));
    return decoder;
  }
}
```

This is a **Spring Security 6.x pattern** for JWS JWTs with **RS256 allowlisted**, a fixed JWKS URI, and a separate audience check. Dependencies/imports must match your specific version; production needs TLS validation, bounded HTTP timeouts, JWKS cache/refresh policies, and key rotation.

In the filter chain:

```java
http.oauth2ResourceServer(oauth2 -> oauth2
    .jwt(jwt -> jwt.decoder(ordersJwtDecoder)));
```

**An issuer validator does not replace an audience validator.** Decoder defaults should not be assumed to validate per-API audience. Similarly, a valid signature does not automatically guarantee `typ` matches the access-token profile; add validator/decoder policies matching RFC 9068 and your AS contract.

## 24. Spring Security 6: Opaque Validator Still Running During Overlap

A separate opaque-only configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
class OrdersOpaqueConfiguration {
  @Bean
  OpaqueTokenIntrospector ordersOpaqueIntrospector() {
    return new NimbusOpaqueTokenIntrospector(
        "https://auth.example.test/oauth2/introspect",
        "orders-rs",
        "synthetic-placeholder-from-secret-manager");
  }
}
```

**Do not hard-code secrets** like the placeholder in production; obtain them from a secret manager/credential provider and protect them from logs. In a real application, use properties/typed config.

In the filter chain:

```java
http.oauth2ResourceServer(oauth2 -> oauth2
    .opaqueToken(opaque -> opaque
        .introspector(ordersOpaqueIntrospector)));
```

These are two **independent** examples. A JWT-only chain does not automatically support opaque tokens, and an opaque-only chain does not automatically support JWTs. During dual acceptance, you need a tested **manager resolver or route separation**.

## 25. Dual AuthenticationManagerResolver: Routing Between Configured Validators

Spring Resource Server allows using `AuthenticationManagerResolver` to select a manager per request. Pattern:

```java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.AuthenticationManagerResolver;

final class MigrationAuthenticationManagerResolver
    implements AuthenticationManagerResolver<HttpServletRequest> {

  private final AuthenticationManager opaqueManager;
  private final AuthenticationManager jwtManager;
  private final TrustedTokenFormatClassifier classifier;

  MigrationAuthenticationManagerResolver(
      AuthenticationManager opaqueManager,
      AuthenticationManager jwtManager,
      TrustedTokenFormatClassifier classifier) {
    this.opaqueManager = opaqueManager;
    this.jwtManager = jwtManager;
    this.classifier = classifier;
  }

  @Override
  public AuthenticationManager resolve(HttpServletRequest request) {
    return switch (classifier.classify(request)) {
      case OPAQUE -> opaqueManager;
      case JWT -> jwtManager;
      case UNKNOWN, AMBIGUOUS -> authentication -> {
        throw new org.springframework.security.authentication
            .BadCredentialsException("Unsupported access-token profile");
      };
    };
  }
}
```

`TrustedTokenFormatClassifier` is an **application-specific interface**, not a Spring API:

```java
enum TokenFormat { OPAQUE, JWT, UNKNOWN, AMBIGUOUS }

interface TrustedTokenFormatClassifier {
  TokenFormat classify(HttpServletRequest request);
}
```

Wire the resolver into Resource Server:

```java
http.oauth2ResourceServer(oauth2 -> oauth2
    .authenticationManagerResolver(migrationAuthenticationManagerResolver));
```

**This is an architectural skeleton**, not a full implementation of token extraction/routing classification. Do not copy a naive dot-counting classifier into production. Prefer routing by endpoint/audience/client rollout config; if classifying by token string, pick a fixed manager, reject ambiguous tokens, and **never fall back when the selected manager fails**.

A custom resolver can be called for many requests; configuration must be thread-safe, reusing managers/decoders rather than creating a new HTTP client/JWKS fetcher per request.

## 26. Common Principal Contract: Keeping Authorization Behavior Consistent

The two token formats can map into a single **internal principal model**:

```text
AuthenticatedPrincipal:
  issuer
  subject
  clientId
  audience/resource
  scopes/authorities
  expiry
  tokenProfile
  senderBinding metadata (if any)
```

However, **source provenance** must be preserved:

| Field | Opaque source | JWT source | Guard |
| --- | --- | --- | --- |
| Issuer | Introspection metadata | Signed claim | Exact allowlisted issuer |
| Audience | Introspection metadata | Signed claim | Contains expected resource |
| Subject | Introspection metadata | Signed claim | Grant/profile semantics |
| Scope | Introspection metadata | Signed claim | Same authority mapping |
| Expiry | Introspection metadata | Signed claim | Hard time check |
| Client ID | AS metadata | Signed claim | Do not confuse with subject |
| Sender binding | Introspection metadata | Signed `cnf` claim | Verify request proof/certificate |

**Do not merge claims from a JWT and an opaque result into one principal without checking consistency.** For example, the same `sub` with different issuers or tenants is not implicitly the same identity.

Principal common models must not strip token format from telemetry. During rollout, you need to know whether a request was authenticated via **opaque or JWT** to measure parity and rollback.

## 27. Shadow Validation: Comparing Results Without Granting Authority from the Shadow Path

One rollout approach is **shadow validation**: the RS receives opaque tokens as in production, and also tries verifying a JWT candidate or checks whether the AS can issue an equivalent JWT in test/pilot. However, the shadow path must never alter the primary security decision.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as RS
    participant O as Existing opaque path
    participant J as Shadow JWT validator
    C->>R: Bearer opaque T
    R->>O: Primary authentication
    O-->>R: Trusted principal or reject
    R->>J: Shadow validation only if test token/profile exists
    J-->>R: Shadow outcome, no authority grant
    R->>R: Record bounded comparison result
    R-->>C: Decision from primary path only
```

In shadow mode:

- **Only the primary path decides allow/deny**.
- Shadow failures are recorded in metrics and must never become fallback allows.
- Do not send opaque tokens to a JWT decoder as a comparison if the token is not a JWT.
- Compare claims/authorities using **synthetic fixtures or the same grant/token issuance context**.
- Do not log raw tokens in shadow logs.

Another comparison method is **having the AS issue both an opaque and a JWT token for a dedicated test identity/grant**, and then verifying that the two RS paths produce equivalent principals/authorities. Do not assume the two tokens share the same `jti` or token string.

**Shadow validation does not prove revocation parity** if the JWT path is offline. A separate revoke test with the same commit timestamp is needed to measure last acceptance.

## 28. Canary Rollout: Starting with a Small Audience/Client

Illustrative cohort rollout:

| Phase | Client/audience | AS issuance | RS acceptance | Exit criteria |
| --- | --- | --- | --- | --- |
| 0 | Internal test | Opaque | Opaque | Baseline correctness/latency |
| 1 | Test client + orders sandbox | Opaque + JWT test | Both in sandbox | Contract/key/revoke tests pass |
| 2 | 1% orders pilot | JWT for pilot | Opaque + JWT | No auth parity/security regression |
| 3 | 10–25% orders pilot | JWT | Opaque + JWT | p99, JWKS, refresh, revoke SLO stable |
| 4 | 50–100% eligible orders clients | JWT | Opaque + JWT | All supported consumers migrated |
| 5 | Orders only | Stop new opaque issue | JWT primary, opaque overlap | No legitimate old token traffic |

Percentages are **illustrative**. Do not expand a canary based only on request volume; select **representative grant types, clients, regions, and risk tiers**.

### Guardrails

- Feature flags per **Client/audience/resource** with an owner, audit, and expiry date.
- Limit cohorts and have a kill switch to stop issuing new JWTs.
- Never use a flag from a Client request to pick the token validator.
- Do not remove opaque introspection before old tokens drain.
- Do not change **scope/consent semantics** at the same time unless necessary.
- Monitor **JWT signature failures, unknown kid, wrong issuer/aud, opaque introspection errors, auth parity, revocation staleness, AS/JWKS load**.

## 29. Dual Issuance: How Should Two Tokens for the Same Grant Be Managed?

A transition phase may require the AS to issue both opaque and JWT for the same user/grant. Specify:

- Do both tokens carry **equivalent permissions** or is each bound to a different resource?
- Do the two tokens share a lifetime/expiry policy or differ?
- Does revoking one token revoke the other token/grant family?
- Does refresh rotation generate both at once?
- Which token does the Client store for which API, and how are mix-ups prevented?
- Does token exchange/downstream propagation pass the right audience?

Example:

```text
Grant G1 for user-17:
  opaque T_O -> aud=orders, scope=orders.read, exp=12:10
  JWT   T_J -> aud=orders, scope=orders.read, exp=12:10

Revocation policy:
  revoke grant G1 -> both token forms become unusable
  revoke T_O only -> behavior explicitly defined
  revoke T_J only -> behavior explicitly defined
```

**Do not assume the AS automatically synchronizes revocations between both token forms.** The grant/token relationship must be stored and tested. If permissions match but expirations differ, the longer-lived token can create a rollback gap.

Dual issuance increases token issuance, refresh state, storage, and observability overhead. Enable it only with a **clear migration/testing goal**, never indefinitely.

## 30. Client Migration: Keeping Refresh Tokens and Access Tokens Separate

Clients must not:

- Send **refresh tokens** to the RS.
- Store JWT access tokens in URLs or logs.
- Decode JWT payloads and treat claims as trusted policy.
- Use an ID token in place of an access token.
- Send an orders token to billing if audience does not permit it.
- Retry refreshes infinitely when the RS returns introspection/JWKS errors.

Clients need to:

1. Store access tokens in platform-appropriate secure storage.
2. Know which token profile/audience is issued for which resource per contract.
3. Refresh per response/token lifecycle, using single-flight if multiple requests refresh concurrently.
4. Handle `401 invalid_token` properly; do not refresh infinitely on `403 insufficient_scope`.
5. When changing format, never modify JWT claims/headers locally; obtain a new token from the AS.
6. Clear local tokens per logout/revoke policy, understanding that offline JWTs may remain valid at RSs until expiry/revocation applies.

**The Client is not where signatures are verified to decide API access**; the RS is the enforcement point. Decoding a JWT on the Client for UX display does not turn the payload into a trusted authorization source.

## 31. Test Contracts Before Testing Throughput

Before canary, build a contract test suite using the **same test vectors** for the AS, opaque RS validator, and JWT RS validator.

| Vector | Opaque result | JWT result | Expected authorization |
| --- | --- | --- | --- |
| Active, right issuer/audience, `orders.read` | `active:true` | Valid signature/claims | GET may allow |
| Revoked | `active:false` | Denylist/online state or expired per strategy | Deny per revoke contract |
| Expired | Inactive/exp guard | `exp` guard rejects | Deny |
| Wrong issuer | Reject per AS/RS trust contract | `iss` validator rejects | Deny |
| Wrong audience | Reject per RS resource policy | `aud` validator rejects | Deny |
| Missing required scope | Active but no authority | Valid JWT but no authority | 403 |
| Wrong tenant/object owner | Authentication success | Authentication success | Business deny |
| Wrong sender proof | Binding check fails | Binding check fails | Deny |
| Malformed token | Introspection/format reject | Decoder rejects | 401 |
| AS/JWKS unavailable | Opaque miss fails closed | JWT key cache policy, unknown kid fails closed | No unverified allow |

**Do not test only the token happy path.** Wrong issuer/audience, missing scope, expired, revoked, and object/tenant mismatch cases are what prove migration did not widen permissions.

### Comparing principals

For the same test grant/identity:

```text
OpaquePrincipal:
  issuer, subject, clientId, audience, authorities, expiry

JwtPrincipal:
  issuer, subject, clientId, audience, authorities, expiry

Compare:
  normalized subject semantics
  resource/audience
  exact scope authorities
  expiry boundary
  sender-binding metadata
```

If the AS uses different `sub` values between two grant/token formats, there must be an **identity mapping contract**; never compare display name/email to conclude it is the same user.

## 32. Testing JWT Signature, Profile, and Claims Validation

A JWT RS needs negative tests:

- Signature altered by one byte.
- Signed with a key not in trusted JWKS.
- Unknown `kid` or duplicate/conflicting key selection.
- `alg=none`, algorithm outside allowlist, or downgrade attempt.
- Wrong `iss` or issuer not allowlisted.
- `aud` missing current resource or containing only another audience.
- `exp` in the past, `nbf` in the future beyond leeway, implausible `iat` per policy.
- Token is an ID token, not an access-token profile.
- `typ` does not match required profile.
- Required claims missing or wrong type (string vs array/number).
- `scope` lacks required authority.
- `jku`/`x5u` from token must not be used to fetch arbitrary keys.

**Testing valid signature with wrong audience is especially important**: a verifier that only checks signatures can falsely PASS.

### JWKS lifecycle tests

1. K1 present, K1 JWT verified.
2. Publish K2 before AS signs with K2.
3. RS refreshes JWKS and receives both K1/K2.
4. K2 JWT verified after rollout.
5. K1 JWT still verifies during overlap while valid.
6. K1 removed after drain window and RS refreshes.
7. JWKS timeout with cached trusted K2: behaves per policy.
8. Unknown `kid` while JWKS is down: reject, never bypass.
9. Key compromise: emergency invalidation reaches all RS regions.

**Do not use a test-only static public key in production config** and assume JWKS rotation has been tested. Real endpoint/cache/refresh or an equivalent integration environment must be tested.

## 33. Testing Revocation Parity: JWT Needs an Executable Strategy

If offline JWT uses only `exp`, tests must measure the **worst-case revoke window**, never claim immediate revocation.

A test sequence:

```text
t0: issue JWT T, exp=t0+10m
t1: verify T accepted at all RS pods
t2: revoke grant/token at AS
t3: probe T against each RS
t4: record last successful NEW authentication

revocation staleness = t4 - t2
```

If using a `jti` denylist:

- AS must emit revoke events or RS must query trusted state.
- Denylist entries must live at least until `exp` (or policy requirement).
- Denylist cache must not allow positive state to stay stale indefinitely.
- Event delivery needs retries, idempotency, ordering/replay, and region recovery.
- Unknown/unavailable denylist state must follow a **fail-closed policy** for sensitive operations.

If using short-lived JWTs:

- Enforce maximum lifetime at the AS, not only at the Client.
- RS hard-checks `exp` on every request.
- Measure time from revoke until the token expires naturally.
- Client refresh must not trigger a storm after an AS outage.

If keeping introspection for certain operations:

- JWT signature/claims must still be valid.
- Introspection status supplements revocation/current-state decisions.
- HTTP 200 `active:false` rejects; timeout must not be treated as inactive or active.
- Verify AS caller auth, error mapping, and cache budget explicitly.

**A validly signed but revoked JWT can still be accepted by an offline RS if the strategy lacks state propagation.** That is an architectural constraint that must be accepted, not a bug fixed by adding a `revoked` claim into old JWTs.

## 34. Performance Benchmark: Measuring Total Post-Migration Cost

Opaque and JWT have different cost profiles:

| Component | Opaque + introspection | JWT offline |
| --- | --- | --- |
| Token parsing | Bearer + token string | JWT parse/claim decode |
| Crypto | TLS/network, cacheable | Signature verification |
| Remote call | AS introspection on miss | JWKS fetch on refresh/unknown kid |
| State lookup | AS token store | Usually none, except denylist/online policy |
| Cache | Introspection response | JWKS/public keys, optional denylist |
| Revocation | Central status + cache lag | TTL/denylist/event/online check |
| Memory | Principal snapshots | JWKS keys, validators, optional state |

Benchmark workloads must include:

- Warm and cold RS pods.
- Multiple issuers/audiences and key rotation.
- Realistic JWT payload sizes/claims.
- High QPS, concurrency, request bursts.
- JWKS endpoint latency/outage and unknown `kid`.
- AS introspection latency/error baseline.
- Revocation event propagation and denylist hits.
- JWT signature verification CPU, allocation/GC.
- Protected API DB/business latency to avoid misattributing bottlenecks.

**Measure p50/p95/p99, throughput, CPU, heap/GC, network, AS QPS, and security staleness.** A JWT path that is 2 ms faster but creates 5 minutes of revoke exposure may fail risk policy.

### Example latency model

```text
Opaque auth:
  local cache lookup
  + (cache miss ? network introspection + AS lookup : 0)
  + claim/authority policy

JWT auth:
  JWT parsing
  + signature verification
  + claims/profile validation
  + (unknown kid/JWKS refresh ? network : 0)
  + authorization policy
  + (revocation lookup if required ? network/cache : 0)
```

**Do not benchmark JWT by disabling audience/issuer/expiry validators** or hard-coding a single public key to skip JWKS management overhead that production still requires.

## 35. Rollback: Keeping the Old Path Long Enough to Return Safely

Rollback is not just flipping a feature flag. Determine:

- Can the AS still issue opaque tokens?
- Do RSs still have the introspection endpoint, credentials, and network policy?
- How long do already-issued opaque tokens remain valid?
- Will already-issued JWTs be accepted by old RSs; if not, do Clients need new opaque tokens?
- Can JWT signing keys/JWKS be retired or must they stay for valid JWTs?
- Can refresh token/grant state keep refreshing into opaque or has it switched permanently?
- Are caches/denylists/revocation events compatible when reverting?

### Illustrative rollback sequence

```mermaid
flowchart TD
    A[JWT canary regression] --> B[Stop new JWT issuance for cohort]
    B --> C[Route cohort to opaque issuance]
    C --> D[RS keeps JWT validator during JWT drain]
    D --> E[Client refreshes through approved opaque grant]
    E --> F[Monitor opaque introspection and revoke SLO]
    F --> G[After all JWTs expire/revoke, retire JWT path]
```

**Do not remove JWT public keys immediately when stopping issuance** if valid issued JWTs remain and legitimate Clients/RSs still use them. If key compromise caused the rollback, that is an emergency security incident and immediate key invalidation may be required, accepting the blast radius.

**Do not roll back by accepting any unrecognized Bearer token.** Each format must go through the right validator and every failure must deny.

## 36. Token Coexistence and Drain: When Can Opaque Be Retired?

An old token can remain alive after the AS stops issuing new ones. Therefore **stop issuance** does not mean immediate **stop acceptance**.

Example:

```text
Day 0: stop opaque issuance for orders cohort
Day 0–N: accept old opaque tokens until exp/revoke policy
Day N: last legitimate opaque token expired/revoked
Day N+: remove opaque manager and introspection caller credentials
```

Before retiring:

1. Per-token-format telemetry shows **opaque traffic = 0** for a sufficient duration.
2. No legacy Clients, batch jobs, service-to-service callers, or gateways still send opaque tokens.
3. Opaque token max lifetime + clock skew + retry/queue windows have elapsed.
4. Refresh token flows no longer issue opaque tokens for that cohort.
5. Rollback window is closed per change approval.
6. Security tests prove the JWT-only RS rejects opaque tokens.
7. AS introspection credentials and endpoint access are retired per secret/IAM lifecycle.
8. Runbooks, dashboards, client docs, and ownership are updated.

**Do not retire introspection globally** if another audience/RS still uses opaque. Decommission by **issuer/client/resource cohort**.

## 37. Multi-Resource and Multi-Tenant: Migration Must Not Widen Audience

An AS may issue tokens for multiple resources:

```text
orders-api:
  iss=auth-A
  aud=orders
  scope=orders.read

billing-api:
  iss=auth-A
  aud=billing
  scope=billing.read

profile-api:
  iss=auth-B
  aud=profile
  scope=profile.read
```

JWT migration must preserve each boundary:

- Orders RS only trusts its configured issuer/audience.
- Billing tokens must not work at orders even with the same key/issuer.
- Multi-tenant claims are meaningful only when signed by the AS contract and verified by the RS; tenant authorization still checks membership/resource.
- Do not use one generic `JwtDecoder` for all issuers and omit the audience validator.
- Partition the JWKS cache by issuer; never share key trust just because `kid` names match.
- Key rotation for one issuer must not alter trust for another issuer.

**`kid` is not globally unique.** The same `kid` at two issuers can refer to two different public keys; always look up in the **issuer-specific trusted JWKS**.

If a Client needs to call multiple APIs, prefer separate audience-scoped tokens or token exchange per architecture. Broad multi-audience JWTs increase blast radius and complicate permission control across resource owners.

## 38. Common Migration Mistakes

1. Switching to JWT while keeping too many claims, leaking PII because payloads are unencrypted.
2. Using ID tokens instead of access tokens.
3. Verifying only signature, skipping issuer/audience/exp.
4. Trusting `alg` or `jku` supplied by the token.
5. Using keys from an un-allowlisted issuer's JWKS.
6. Skipping `typ`/access-token profile validation.
7. Scope mapping differing from the opaque flow and widening permissions.
8. Confusing `client_id` with `sub`.
9. Using wildcard audiences or including every API.
10. Deleting old signing keys before old JWTs expire.
11. Starting to sign with K2 before RSs fetch JWKS K2.
12. Unknown `kid` causing every request to fetch JWKS, creating a storm.
13. Skipping signature verification during a JWKS outage.
14. Letting JWT signature failures fall back to opaque introspection.
15. Granting trust to a token based on dot count.
16. Using untrusted `iss` to fetch an arbitrary JWKS URI.
17. Concluding key rotation equals per-token revocation.
18. Having no revocation strategy for offline JWTs.
19. Claiming JWT logout takes effect immediately without a denylist/online state.
20. Caching JWT validation and forgetting to recheck `exp`.
21. Not testing `nbf`/clock skew/`iat` lifetimes.
22. Mixing up refresh tokens and access tokens.
23. Doing dual issuance without defining the revoke relationship.
24. Letting a feature flag allow the Client to choose the validator.
25. Using shadow validation to allow requests when the primary path fails.
26. Lacking common principal/authority parity tests.
27. Switching all clients at once without a canary.
28. Retiring the opaque endpoint before old tokens drain.
29. Rolling back by deleting JWT keys while tokens remain alive, causing an outage.
30. Keeping private signing keys in an RS or repository.
31. Sharing a MAC secret across multiple independent RSs without evaluating the trust boundary.
32. Not testing tokens with wrong audience but valid signature.
33. Not testing cross-tenant/object authorization.
34. Not checking DPoP/mTLS proof per request after migration.
35. Not monitoring JWKS refresh, unknown kid, key age, and signing failures.
36. Logging raw JWTs, access tokens, or authorization headers.
37. Using JWT payloads as an authorization source on the Client.
38. Optimizing latency by increasing token lifetime beyond policy.
39. Treating opaque `active:false` and JWT invalid signature as the same unclassified error.
40. Marking migration complete when only the AS issues JWTs while legacy RS/Clients remain.

## 39. Production Checklist and Migration Runbook

### 39.1. Pre-start checklist

| Item | Required evidence |
| --- | --- |
| Clear business reason? | Baseline AS QPS, p95/p99, availability, and target |
| Revocation requirements approved by owner? | Revocation SLO and threat model |
| Complete inventory of Clients/RS/gateways? | Owner, issuer, audience, grant matrix |
| JWT access-token profile selected? | RFC 9068 or documented contract |
| Claims minimal and privacy-reviewed? | Token sample + data classification |
| Issuer/audience/scope contract agreed? | Test vectors and API owners signoff |
| Signing keys stored in KMS/HSM? | Key custody and audit evidence |
| Algorithm allowlist fixed? | Negative tests for alg confusion |
| JWKS URI trusted and TLS verified? | Configuration review |
| Rotation overlap has a timeline? | K1/K2 drill |
| Unknown kid refresh has coalescing/bounds? | JWKS outage/load tests |
| JWT validator checks typ/iss/aud/exp? | Negative integration tests |
| Opaque path still works during overlap? | Real introspection tests |
| Dual routing does not fall back? | Token-confusion tests |
| Principal/scope parity? | Opaque/JWT contract tests |
| Revocation strategy implemented? | AS commit→RS last-accept tests |
| Client refresh/lifecycle upgraded? | Client integration tests |
| DPoP/mTLS binding preserved? | Sender-proof/cert tests if applicable |
| Telemetry leaks no credentials? | Log/trace/metric scan |
| Canary, rollback, and drain criteria clear? | Approved release plan |

### 39.2. Runbook when invalid JWTs spike after rollout

1. Identify cohort, issuer, audience, region, RS version, and deploy timestamp.
2. Classify: invalid signature, unknown `kid`, JWKS fetch error, issuer/audience/exp/typ failure, scope denial.
3. Compare JWKS key set and AS active signing `kid`; check whether K2 was published before the signer switched.
4. Check clock drift and NumericDate units; never relax expiry arbitrarily.
5. Check whether the Client is sending an **access token** with the right audience or mistakenly an ID/refresh token.
6. Check that the dual resolver picks the right validator; never fall back between managers.
7. If the JWKS endpoint is down, retain trusted cached keys per policy; reject unknown keys.
8. Halt canary/issuance cohort expansion; roll back issuance on contract regressions.
9. Keep the JWT validator for unexpired JWTs if there is no key compromise; do not delete keys arbitrarily.
10. Rerun active/revoked/wrong-aud/expired test vectors and verify security invariants.

### 39.3. Runbook when revoked JWTs are still accepted

1. Confirm authoritative AS revoke commit and revoke type (token, grant, refresh family).
2. Check whether the offline JWT path has a denylist/online state/event; if `exp`-only, verify whether the revoke window was accepted.
3. Probe each RS pod/region with a test token; record last successful new authentication.
4. Check denylist cache/consumer lag, stale positives, event ordering, and replica consistency.
5. On key compromise, follow emergency key invalidation; for per-token revocation, do not carelessly delete a shared key.
6. Contain per policy; never bypass authentication to restore availability.
7. Re-measure revocation staleness, check unrelated token U, and run regression tests.
8. Document clearly if the current architecture **cannot meet immediate revoke**; update design/SLO with the security owner.

### 39.4. Exit criteria to close migration

- JWT issuance enabled for the entire in-scope cohort.
- All relevant RSs verify signature/issuer/audience/profile properly.
- Scope, tenant/object authorization match the opaque path.
- Key rotation and emergency key invalidation have been rehearsed.
- Revocation behavior meets the approved SLO.
- JWT/opaque overlap has drained, with no legitimate legacy traffic remaining.
- Client refresh/logout/error handling is stable.
- AS introspection credentials/path retired only when no consumers remain.
- Dashboards/runbooks/owners/documentation updated.
- Security, platform, RS, and Client owners all sign off.

**"Successful JWT issuance" is not migration complete.** Completion covers all consumers, revocation/key lifecycle, rollback/drain, and evidence that authorization is no broader than before.

## 40. Self-Check Questions, Exercises, and Takeaways

### 40.1. Self-check questions

1. How does an opaque access token differ from a JWT access token in how the RS verifies it?
2. Why is JWT a token format and not automatically an OAuth access token?
3. What role does RFC 9068 solve in the JWT access token profile?
4. Why does an ID token not replace an access token even though both are JWTs?
5. Is a JWT JWS payload encrypted by default?
6. Why is a valid signature not enough for the RS to allow a request?
7. How do `iss` and `aud` differ?
8. Why must orders-api reject a JWT with audience billing?
9. How should scope mapping be compared between opaque and JWT?
10. How does `sub` differ from `client_id`?
11. What roles do `exp`, `nbf`, and `iat` play?
12. How does offline JWT validation change revocation semantics?
13. What trade-offs exist between short-lived JWTs and a `jti` denylist?
14. Why does revoking a signing key have a larger blast radius than revoking a `jti`?
15. What is JWKS and where does the RS obtain its trust anchor?
16. Why must the RS not trust `jku`/`x5u` sent by a JWT?
17. Why must signing algorithms have an allowlist?
18. What order must publishing K2, RS refreshing JWKS, and AS switching the signer follow?
19. How long should K1 be kept during overlap?
20. How should an unknown `kid` be handled during a JWKS outage?
21. How does key compromise differ from normal key rotation?
22. Which claims should be minimized because JWT payloads are readable?
23. Why must the migration inventory include Clients, RSs, gateways, and service-to-service?
24. Why should you not pick a validator by counting dots and then grant trust?
25. Why must you not fall back to opaque after JWT signature validation fails?
26. In what pattern does `AuthenticationManagerResolver` support dual acceptance?
27. Why must a common principal model still preserve token format provenance?
28. Can shadow validation decide allow/deny for the Client?
29. What guardrails does a Client/audience canary need?
30. How must dual issuance define the revoke relationship between the two tokens?
31. After stopping opaque issuance, why must the RS still accept old opaque tokens during overlap?
32. When may the introspection endpoint be retired?
33. Why should rollback not immediately delete JWT public keys if tokens remain unexpired?
34. Does a JWT cache need to hard-check `exp` on every request?
35. Which test proves a JWT with a valid signature but wrong audience is rejected?
36. How do you measure revoke staleness across all RS pods/regions?
37. During an invalid JWT spike, how do you distinguish unknown kid from wrong audience?
38. Why must Clients not use JWT payloads to make authorization decisions locally?
39. What evidence is required before marking migration complete?
40. When should opaque tokens be kept for some resources instead of migrating everything?

### 40.2. Exercise: migrating orders-api by cohort

Assumptions:

```text
Authorization Server:
  issuer = https://auth.test.example
  current opaque introspection = /oauth2/introspect
  planned JWT access token profile = RFC 9068
  JWKS = https://auth.test.example/.well-known/jwks.json
  signing algorithm = RS256

Resource Server:
  orders-api, Spring Boot 3.x / Spring Security 6.x
  audience = https://orders.test.example
  scopes = orders.read, orders.write

Clients:
  web-orders (confidential BFF)
  mobile-orders (public client)
  batch-orders (machine client)

Security requirements:
  issuer and audience exact match
  exp enforced on every request
  object/tenant authorization unchanged
  revocation staleness <= 5 seconds for admin operations
  standard read operations have an approved short revocation window

Rollout:
  sandbox -> 1% -> 10% -> 50% -> 100%
  opaque acceptance remains during drain window
```

**Submit 12 deliverables:**

1. **Decision record**: why migrate, why keep/drop opaque per resource, latency/revocation/privacy trade-offs.
2. **Token contract**: header/claims, RFC 9068 profile, issuer, audience, scope, lifetime, algorithm, and key IDs.
3. **Threat model**: key compromise, wrong audience, token confusion, stale revocation, PII disclosure, JWKS outage.
4. **JWKS/key lifecycle plan**: K1/K2 overlap, cache refresh, unknown kid, emergency invalidation, and owner.
5. **RS JWT validator config** with issuer/audience/algorithm/profile validation; opaque validator still running separately during overlap.
6. **Dual routing design** using route separation or trusted AuthenticationManagerResolver, no fallback on validation failure.
7. **Principal/scope parity tests** for positive and negative token vectors.
8. **Revocation design/tests** for read and admin operations, measuring AS commit→last RS acceptance.
9. **Client migration plan** for web/mobile/batch, refresh, logout, audience, and token storage.
10. **Canary/rollback/drain plan** with feature flags, exit criteria, telemetry, and emergency key compromise path.
11. **Performance/observability plan**: RS p95/p99, AS introspection QPS, JWKS refresh, unknown kid, signature failures, revoke staleness.
12. **Completion evidence**: all RS/Clients migrated, opaque traffic drained, introspection retirement approved, security owners sign off.

### 40.3. PASS criteria

The migration design passes when:

- **JWT access token profile** is clearly defined; ID tokens are not used as replacements.
- RS verifies **signature, algorithm, issuer, audience, time claims, and access-token profile**.
- Claims are minimal, no PII/secrets leaked; scope/authority is no broader than the opaque flow.
- JWKS trust, key rotation, unknown `kid`, and emergency key compromise have plans/tests.
- Revocation windows are measured and approved; sensitive operations have online state checks when needed.
- Dual acceptance selects the right validator and **never falls back on error**.
- Shadow/canary never alters the primary security decision.
- Rollback preserves valid token validators/key overlap and never accepts unknown tokens.
- Opaque path is retired only after old tokens drain and all consumers migrate.
- Tests cover wrong issuer/audience, expired/revoked, scope, tenant/object, and sender binding.

**Takeaway:** **Migrating from opaque to JWT** shifts where trust is placed: opaque typically relies on **AS introspection and centralized token state**, while JWT access tokens let the RS **verify signatures and claims offline** using trusted public keys. A JWT under **RFC 9068** is not an ID token; the RS must check **signature/algorithm, issuer, audience, exp/nbf, token profile, and scope**, and then proceed to tenant/object/sender-binding authorization. **Revocation is the major trade-off**: an offline JWT can still be accepted after revocation until `exp` without a denylist, online check, or invalidation channel. **JWKS, signing-key rotation/compromise, claim privacy, and cache freshness** become operational responsibilities. Safe rollout follows **expand → migrate → contract**, dual validators without fallback, canary by Client/audience, planned rollback/drain, and retiring opaque only when all consumers have migrated. **Migration is complete only when performance improves while issuer/audience boundaries, authorization parity, and revocation guarantees remain proven.**
