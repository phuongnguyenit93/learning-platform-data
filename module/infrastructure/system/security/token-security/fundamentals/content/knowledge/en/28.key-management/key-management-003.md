# Key rotation

An authorization server (AS) issues **JWT access tokens** signed with RSA private key `K1`; the Orders API holds only the corresponding RSA public key to verify signatures. On rotation day, the AS begins signing new tokens with `K2`. If the Orders API has not yet fetched public key `K2`, new tokens are rejected. If the AS removes `K1` from the JWKS too early, users holding **unexpired** `K1` tokens may suddenly lose access. Yet if private key `K1` was stolen, continuing to trust it to avoid disruption allows an attacker to **mint forged JWTs with valid signatures**.

That is the **key rotation** problem: replacing cryptographic keys in a controlled manner, maintaining availability during scheduled rotation, and **immediately narrowing trust** when a key is compromised. Rotating a key is not merely generating a new key pair; it requires coordination across **issuer, signer, JWKS publisher, resource servers, caches, session/grant policies, and operations**.

This lesson belongs to the **Key management** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. The focus is the signing and verification key lifecycle in OAuth 2.0/OpenID Connect (OIDC), connecting JWT/opaque tokens, access/refresh/ID tokens, `iss`, `aud`, and `scope` claims, key storage, revocation, replay, and preventing stolen-token abuse.

> **Core objective:** Distinguish the key **used to sign new tokens** from keys **still trusted to verify old tokens**, know when to keep an overlap window, when to block an old key immediately, and how to prove resource servers have actually updated trust.

## 1. What is key rotation?

**Key rotation** is the process of replacing an active cryptographic key with a new key per policy; updating issuing/verifying systems; and ultimately disabling, archiving, or destroying the old key in line with security and availability requirements.

For asymmetrically signed JWT access tokens:

- The AS holds the **private signing key** and uses it to create JWS signatures.
- The RS obtains the **public verification key** from trusted configuration or a JSON Web Key Set (JWKS).
- The AS selects **one current signing key** when issuing a token.
- The RS can trust **multiple public verification keys** during the transition window, since both old and new tokens exist.
- Each token typically includes `kid` in its protected header to help locate the corresponding key.

**Key rotation does not automatically revoke tokens.** If public key `K1` is still accepted by the RS and a `K1`-signed token has not expired, that token remains valid. Token/grant revocation and key rotation are **two separate lifecycles**.

### Three questions that must be separated

| Question | Example |
|---|---|
| **Which key is signing?** | From T0, AS signs new access JWTs with private key `K2`. |
| **Which keys are verifying?** | RS accepts public keys `K1` and `K2` during overlap. |
| **Which keys are still trusted?** | `K1` is compromised ⇒ trust must be revoked early, not merely stopped from signing. |

## 2. Different keys in a token system

“Key rotation” can refer to several distinct objects with different impacts.

| Key/Credential Type | Role | How to Rotate | What Must NOT Be Inferred |
|---|---|---|---|
| **AS JWT signing private key** | Signs JWT access/ID tokens. | Generate K2, issue with K2, update trusted public keys. | All K1 tokens are automatically revoked. |
| **RS public verification key/JWKS** | Verifies issuer signatures. | Add or remove trusted public keys per issuer policy. | RS has permission to sign tokens. |
| **HS256 shared secret** | Both creates and verifies HMACs. | Distribute new secret to issuer and authorized verifiers. | Secret can be made public like an RSA JWK. |
| **JWE content/key-encryption key** | Protects encrypted tokens/ciphertext. | Use new encryption key; keep old decryption key for a bounded window. | Successful decryption means the JWT is authorized. |
| **Session/cookie signing/encryption key** | Authenticates/protects session cookies. | Manage key ring and versions; invalidation policy. | OP SSO and OAuth grants are automatically logged out. |
| **OAuth client secret** | Authenticates confidential client. | Dual-credential phase when provider supports it, then revoke old. | AS signing key changes. |
| **`private_key_jwt` client auth key** | Client signs assertions for AS client auth. | Update trusted client public key, switch private key. | This key is the AS's access-token signing key. |
| **mTLS certificate/private key** | Authenticates caller or sender constraint. | Issue new cert/key, update trust and bound tokens. | JWT signing key rotates along with it. |
| **DPoP client key** | Proves client possesses key bound to access token. | Use new key and access token bound to new key. | Old token automatically rebinds to the new key. |
| **Opaque token random value** | Token identifier, typically looked up against AS state. | Issue new identifier/revoke token or grant. | There is a JWS public signing key to rotate. |

This lesson focuses on **JWS/JWT signing and verification keys**, while pointing out cases easily confused with **refresh-token rotation**, client-secret rotation, and encryption-key rotation.

## 3. Roles and trust boundaries

```mermaid
flowchart LR
    HSM[(KMS / HSM / Key Vault)] -->|Permission to sign private K1 or K2| AS[Authorization Server / OP]
    AS -->|JWT signed with active key| CLIENT[OAuth / OIDC Client]
    AS -->|Public verification keys JWKS| JWKS[Trusted JWKS Endpoint]
    CLIENT -->|Bearer access token| RS[Resource Server]
    RS -->|Fetch/cache public JWKS| JWKS
    RS -->|Check signature, iss, aud, exp, scope| DATA[(Protected Data)]
    AS -->|Refresh/grant/token state| STORE[(Grant / Token Store)]
```

The **private key** should reside in the signer/KMS/HSM or a protected secret store. The **public key** is shared with verifiers that need it. **Never put private keys in a public JWKS**, application config, source code, container images, or logs.

**Issuer identity is the trust anchor.** The resource server must know **which issuers are trusted** and use the configured metadata/JWKS accordingly; never fetch keys from URLs supplied by the token or user.

A valid signature only proves the content was signed by **the party holding the private key matching the selected public key**. If an RS selects an **attacker's key** from a `jku` header, the math may evaluate to “verify=true” yet trust has been subverted.

## 4. Key lifecycle: from generation to destruction

A key rotation policy needs to define these states:

| State | Signs new tokens? | Verifies old tokens? | Rules |
|---|---|---|---|
| **GENERATED** | Not yet | Not yet | Key newly generated via CSPRNG/KMS; verify metadata and ownership. |
| **STAGED / PUBLISHED** | Not yet | Possibly, if public key is validly distributed. | JWKS publishes K2 so verifiers pre-load it. |
| **ACTIVE_SIGNING** | **Yes** | Yes | Exact key selected by the issuer for new tokens. |
| **VERIFY_ONLY / RETIRING** | **No** | **Yes** for valid unexpired tokens. | Old key K1 remains in trusted key set during normal rotation. |
| **RETIRED** | No | No per policy. | Removed from JWKS/verification trust after safe overlap. |
| **COMPROMISED / REVOKED** | **No** | **Should not remain trusted**. | Triggers emergency rotation, blocks K1 tokens at verifiers. |
| **DESTROYED** | No | No using that private key. | Private material destroyed per policy; retain secret-free audit trail. |

This is a **conceptual state machine**, not a standard enum in the JWK/JWS RFCs. In practice, KMS/HSM, issuer, and JWKS publisher may manage different state representations; you need a **single authoritative source of truth** and consistency checks.

**Do not treat `kid` as a status.** `kid` is a key identifier in JWS/JWK, not a guarantee that the key is still trusted.

## 5. Scheduled rotation: two phases of issuance and verification

Standard scenario: K1 is not compromised; the AS wants to replace K1 with K2 without logging out users holding valid JWTs.

1. **Prepare K2** with policy-compliant algorithm/size/curve and a distinct key ID.
2. **Store private K2 securely** in KMS/HSM/secret boundary, non-exportable if policy forbids export.
3. **Publish public K2** to the issuer's JWKS while K1 is still present; verify endpoint, cache, and metadata.
4. **Wait for verifiers to update** per prepublication/cache/rollout window; run canary tests.
5. **Switch signing**: AS signs new tokens with K2; K1 transitions to verify-only.
6. **Retain public K1** until the last valid K1 tokens are no longer accepted per TTL/clock-skew/policy.
7. **Remove public K1** from JWKS/trust config, sync caches/nodes, stop issuing K1 tokens.
8. **Disable/destroy private K1** per key lifecycle and audit retention.

```mermaid
sequenceDiagram
    autonumber
    participant K as Key Manager
    participant AS as Authorization Server
    participant JWKS as JWKS Publisher
    participant RS as Orders API
    K->>K: Generate K2, keep private key protected
    K->>JWKS: Publish public K1 + K2
    RS->>JWKS: Refresh trusted JWKS
    JWKS-->>RS: Public K1 + K2
    K->>AS: Switch signing to K2
    AS-->>RS: JWT with kid=K2
    RS->>RS: Verify K2 and authorization claims
    Note over AS,RS: K1 verify-only while old K1 tokens valid
    K->>JWKS: Remove K1 after overlap policy
    RS->>JWKS: Refresh trusted JWKS and retire K1
    K->>K: Retire/destroy K1 private material
```

**Never switch signing before RSs can receive K2** if zero-downtime is required. Conversely, **do not remove K1 as soon as K2 starts signing** while K1 tokens remain unexpired and no incident has occurred.

## 6. Timeline: how long must the overlap be?

Suppose:

- Access tokens signed by K1 have a max lifetime of **15 minutes**.
- K1 stops signing at **T_switch**.
- Clock skew allowed by RS: **30 seconds**.
- Telemetry on actual last issuance may lag across multi-region AS/queues.
- Some other JWTs, such as ID tokens or job tokens, have a **longer lifetime** if they also use K1.

Formula determining the **earliest safe time to retire verification of K1** during normal rotation:

```text
T_last_K1_issuance = the last timestamp ANY issuer instance
                     actually issued a token with K1

T_last_K1_expiry   = max(exp of every permitted K1 token in existence)

T_retire_K1        >= T_last_K1_expiry
                      + clock_skew_tolerance
                      + margin_for_rollout_and_validation
```

For example, if the last K1 token was issued at 10:00 with a 15-minute max TTL and 30-second skew, removing K1 **before 10:15:30** can prematurely reject old tokens; the safety margin depends on deployment and proof that all issuers genuinely stopped using K1.

**Do not grab a “15 minute” TTL from docs and ignore ID tokens, nested JWTs, offline jobs, or other token classes sharing the same key ring.** Tally the **max lifetime across all token classes actually using key K1**.

### Distinguishing two time windows

| Window | Explanation |
|---|---|
| **Prepublication lead time** | K2 is published before T_switch early enough for verifiers/caches to fetch the new key. |
| **Verification overlap** | K1 stays trusted after T_switch until valid K1 tokens expire. |

**JWKS cache TTL** primarily affects **how quickly RSs pick up K2 before signing switches** and **how fast RSs stop trusting K1 after removal/compromise**. It **does not extend a token's `exp`**, though an RS holding a stale cache of K1 can still verify K1 tokens if other policies allow.

## 7. JWKS and `kid`: publishing multiple keys properly

Example public JWKS for `https://id.example.test` during overlap:

```json
{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "alg": "RS256",
      "kid": "rsa-2026-10",
      "n": "OLD_PUBLIC_MODULUS_BASE64URL_PLACEHOLDER",
      "e": "AQAB"
    },
    {
      "kty": "RSA",
      "use": "sig",
      "alg": "RS256",
      "kid": "rsa-2026-11",
      "n": "NEW_PUBLIC_MODULUS_BASE64URL_PLACEHOLDER",
      "e": "AQAB"
    }
  ]
}
```

The `n` values are structural placeholders only, **not usable JWKs for real verification**. Public JWKS **must never contain** private key fields like RSA `d`, `p`, `q` or HMAC `k`.

New tokens carry the protected header:

```json
{
  "alg": "RS256",
  "typ": "at+jwt",
  "kid": "rsa-2026-11"
}
```

The RS finds K2 **within the trusted issuer's key set**, checks the algorithm/key type, and verifies the JWS signing input. Then it still validates `iss`, `aud`, `exp`, `scope`, and authorization.

### Key selection constraints

- `kid` is a **key-lookup hint**, not proof of origin.
- Use **distinct key IDs** for K1 and K2; never reuse a `kid` for different key material within the same issuer.
- `kid` can **collide across two issuers**; cache keys/lookups must include the issuer.
- Avoid two keys sharing the same `kid` inside the same trust set, which causes ambiguous selection.
- Check `kty`, `alg` (per policy), and `use`/`key_ops` where applicable; never trust an `alg` string from the token to downgrade.
- Never silently try another key when `kid` does not match and policy requires an identified key.
- Never use a `kid` containing anomalous characters as a file path, SQL string, or URL.

## 8. The JWKS URI must come from a trusted issuer

A resource server may be configured as:

```text
Trusted issuer:  https://id.example.test
Trusted JWKS:    https://id.example.test/oauth2/jwks
Allowed algs:    RS256
Expected aud:    orders-api
```

**Do NOT:**

- Rely on `jku` or `x5u` in the JWT header to download JWKS from an attacker.
- Accept an unverified `iss` and fetch a new URL outside the issuer allowlist.
- Take the JWKS URI from a client-supplied HTTP header/query parameter.
- Follow uncontrolled cross-origin redirects or disable TLS certificate verification.
- Treat any certificate chain embedded in a token's `x5c` as a trust anchor.

An attacker can self-sign a token with K_attacker, set `jku=https://attacker.example.test/keys`, and if the RS trusts the returned public key, **the signature will verify against the attacker's key**. That is **key substitution**, not issuer authentication.

```mermaid
flowchart TD
    T[Caller-submitted JWT] --> I[Configured trusted issuer policy]
    I --> W[Trusted JWKS URI / cache]
    T --> H[Read kid/alg as untrusted hints]
    H --> MATCH{Key matches issuer and alg allowlist?}
    W --> MATCH
    MATCH -- No --> REJECT[Reject, optional bounded JWKS refresh]
    MATCH -- Yes --> V{Verify JWS signature?}
    V -- No --> REJECT
    V -- Yes --> C{Verify iss/aud/typ/time/scope/policy?}
    C -- No --> REJECT
    C -- Yes --> OK[Accept operation]
```

## 9. JWKS caching and unknown `kid`

RSs typically cache JWKS to avoid downloading public keys on every request. Rotation gets tricky when the issuer begins signing with K2 while the RS still holds a cached JWKS with only K1.

Options:

1. **Pre-publish K2** early enough considering JWKS `Cache-Control`, update lag, and verifier behavior.
2. **Refresh on unknown `kid`**, using cooldowns, rate limits, and cache locking.
3. **Bound JWKS response size, key count, HTTP timeouts**, and TLS policy.
4. **Scope caches per issuer/trust domain**; never use a global `kid → key` map.
5. **Limit retries** so attackers cannot send 1,000 random `kid`s to trigger 1,000 HTTP requests.
6. **Fail closed** if no key can be verified; never skip signature checks or fetch from `jku`.

### Do not over-infer from JWKS TTL

```text
HTTP Cache-Control: max-age=300
```

Some verifiers maintain internal caches that **do not strictly follow HTTP max-age**. “We published K2 5 minutes ago” does not guarantee every RS instance updated: observe issuer signing distribution, decoder metrics, and canary tests.

During **emergency key compromise**, cached K1 is a hazard: **removing K1 from JWKS is not enough to guarantee all RSs stop trusting it immediately**. You need trust-cache invalidation/denylist mechanisms or key config updates at verifiers per your response plan.

## 10. KMS/HSM and protecting private signing keys

A **Key Management Service (KMS)** or **Hardware Security Module (HSM)** can hold private signing keys with controlled access. A common architecture:

```text
AS signer pod:
    requests Sign(keyRef=K2, bytes=JWS_SIGNING_INPUT)
    no need to export private key to app memory if KMS/HSM supports it.

KMS/HSM:
    checks workload identity + authorization policy
    signs with K2 private key inside trust boundary
    returns signature bytes.

AS:
    encodes JWS signature per algorithm
    issues token with kid=K2.
```

**Not every KMS API directly returns JWS-ready signatures.** For instance, ECDSA signatures may be DER whereas JWS ES256 requires `R||S`; RSA-PSS must configure exact hash/salt per JWA. Use a tested JOSE adapter rather than guessing byte combinations.

### Essential key controls

| Factor | Requirement |
|---|---|
| **Key generation** | CSPRNG/approved KMS algorithms, key sizes, and curves meeting security baseline. |
| **Key inventory** | Key ID, issuer, purpose, algorithm, creation, activation, retirement, owner. |
| **Least privilege** | Only the issuer signer can call Sign; RSs can only read public JWKS. |
| **No private export** | Do not export private keys from HSM when policy allows non-exportability. |
| **Separation of duties** | Separate rotation approvers from deployers/secret readers with controls. |
| **Audit** | Log keyRef, operation class, timestamp, workload identity; never log private material or raw tokens. |
| **Backups/recovery** | Per system policy, protect keys and test controlled recovery. |
| **Destruction** | Destroy/disable old private keys after lifecycle; retain secret-free evidence. |

KMS/HSM protects the key **but does not replace** policies verifying issuer, audience, scope, or access to the signing API. If an attacker compromises a workload authorized to call `Sign(K2)`, they can request valid signatures even when the private key is non-exportable.

## 11. Rotating keys in multi-node/multi-region systems

With multiple AS signer instances, every node must sign consistently according to coordinated **activation state**.

| Risk | Consequence | Mitigation |
|---|---|---|
| Region A signs K2, Region B still signs K1. | Actual overlap starts/ends at wrong timestamps. | Verify cutover time via per-region telemetry. |
| JWKS publisher A has K2, publisher B only has K1. | Random RS cache hits, signature failures. | Publish public keys uniformly before cutover. |
| Autoscaling spins up nodes reading old config. | K1 keeps getting issued past T_switch. | Versioned config, readiness gates, deployment verification. |
| Edge/CDN JWKS cache is stale. | RSs cannot find K2 or keep trusting revoked K1. | Cache policy, monitored purge/invalidation. |
| Clock skew between AS and RS. | Token `nbf`/`exp` evaluated inconsistently. | NTP/clock monitoring, bounded leeway. |
| App rollback accidentally re-enables K1 signer. | K1 resumes issuing tokens after retirement. | Key activation state decoupled from code rollout, rollback guard. |

**Never rely solely on a “rotation completed” flag at the AS.** Completing normal rotation requires observing both **issuer signing state** and **RS key acceptance state**.

## 12. How does HS256 rotation differ from RSA/EC/EdDSA?

HS256 is a **symmetric MAC**: every verifier holding the secret can also create valid MACs. Therefore:

- Never publish an HS256 secret in a public JWKS.
- Distribute K2 through a secret manager to **every verifier permitted to hold the secret**.
- Verifiers may temporarily accept both K1 and K2 during overlap, with each key bound to a trusted version/kid and policy.
- If secret K1 leaks at one RS, an attacker can **mint HS256 tokens themselves** until all verifiers stop trusting K1.
- Rotation across many services is harder to control because multiple copies of a **signing-capable secret** exist.

| Property | HS256 | RS256/PS256 | ES256 | EdDSA/Ed25519 |
|---|---|---|---|---|
| Key creating signature/MAC | Shared secret. | RSA private key. | P-256 private key. | Ed25519 private key. |
| Key verifying | **Same secret**. | RSA public key. | EC public key. | OKP public key. |
| Public JWKS appropriate? | **No for HS256 secret**. | Yes. | Yes. | Yes if profile/library supports it. |
| Can verifier sign itself? | **Yes**, since it holds secret. | No if holding public key only. | No if holding public key only. | No if holding public key only. |
| Overlap phase | Securely distribute K2; temporarily keep K1. | Public JWKS K1+K2. | Public JWKS K1+K2. | Public JWKS K1+K2. |

**Prevent algorithm downgrade:** a token header with `alg=HS256` must never trick an RS expecting RSA verification into using the RSA public key bytes as an HMAC secret.

## 13. Algorithms and key types must not be changed arbitrarily

Some systems rotate **key material** and migrate **signing algorithms** simultaneously, e.g., RS256 → PS256 or ES256.

Those are **two changes**: (1) changing the key; (2) changing the verifier profile. Plan separate rollouts and tests.

- **RS256:** RSA PKCS#1 v1.5 + SHA-256.
- **PS256:** RSA-PSS + SHA-256 with PSS parameters per JOSE.
- **ES256:** ECDSA P-256 + SHA-256; JWS signature is raw `R||S`, not DER.
- **EdDSA:** JOSE EdDSA with OKP/Ed25519 or supported variants per profile.

Never permit an algorithm solely because a JWKS includes an `alg` field. **Allowed algorithms** are an independent policy registered per issuer/client/resource. Key `kty`, curve, `alg`, and JWS protected header must be compatible.

**If an environment/JDK/JOSE library does not support the new algorithm**, keep the approved algorithm while adding tests; never enable `alg=none` fallback or bypass signatures.

## 14. Access JWT rotation is not refresh-token rotation

Two easily confused terms:

| Term | What Changes | Purpose |
|---|---|---|
| **JWT signing key rotation** | Private signing key and public verify key set. | Limit signing key lifetime and transition trust safely. |
| **Refresh token rotation** | Refresh token `R1` changes to `R2` on each valid refresh. | Reduce replay risk, support reuse detection and family revocation. |
| **Access token renewal** | New access token when old expires/valid refresh occurs. | Maintain access under the grant. |
| **Client credential rotation** | Client secret/private key/certificate. | Protect client authentication to the AS. |

A new access JWT signed with K2 **does not prove the refresh token family rotated**. Conversely, the AS can issue R2 replacing R1 while **still signing access JWTs with the same signing key K1**.

### Example

```text
09:00  AS signs Access A1 with K1; Refresh R1 is active.
09:10  Valid R1 refresh → AS issues A2 + R2, both A1/A2 may be signed with K1.
10:00  Signing key K2 active → Access A3 from R2 may be signed with K2.
10:05  K1 remains in JWKS to verify A1/A2 while unexpired.
```

If **R1 is compromised**, evaluate the refresh family/grant and associated access tokens; merely switching signing key K1 → K2 **does not stop an attacker from using R1**.

## 15. JWT access tokens vs. opaque access tokens

**JWT access tokens** are typically self-contained JWSs. RSs check the signature with a trusted public key, then check issuer/audience/time/type/scope.

**Opaque access tokens** are typically random token identifiers; RSs do not rely on a JWS signature on the token. They may query the AS via **RFC 7662 Token Introspection** to learn `active` and metadata.

| Aspect | Self-contained JWT | Opaque + introspection |
|---|---|---|
| Key rotation visible at RS | Public verification keys/JWKS. | TLS trust, introspection credentials; signing keys may be purely internal to AS. |
| Token validity after AS switches signer | K1 tokens can still verify while K1 trusted. | AS decides `active` based on token state. |
| Revocation | Needs denylist/grant status/introspection or TTL. | AS can return `active=false`, though RS caching introduces lag. |
| JWKS rotation errors | Can cause RS to reject new/old JWTs. | Does not necessarily affect opaque identifiers, though AS/introspection may depend on other keys. |

**Do not assume AS signing key rotation invalidates opaque tokens.** Nor should you interpret “valid JWT signature” as “grant/consent is still active”.

## 16. Token classes sharing a key ring need policy separation

An OP may use the same or separate signing key rings for:

- **OAuth JWT access tokens** intended for resource servers.
- **OIDC ID tokens** intended for relying parties.
- **Logout Tokens** used in OIDC Back-Channel Logout.
- **JWT client assertions**, token exchange, or other profile-specific messages.

**Sharing a signature key does not make JWTs interchangeable.** Verifiers must enforce token type, audience, and profile-specific claims.

Example:

```json
{
  "alg": "RS256",
  "kid": "rsa-2026-11",
  "typ": "at+jwt"
}
```

With RFC 9068 JWT access tokens, `typ=at+jwt` (or profile-allowed equivalents) helps prevent token confusion when RSs strictly verify it. An **OIDC ID token** has `aud` set to the RP's client ID, not Orders API; it requires `nonce` when requested and OIDC-specific validation.

When calculating **K1's max token lifetime**, include every token class that verifiers may validly accept under K1, not just the shortest access token TTL.

## 17. Key rotation differs from token revocation and logout

### Normal case: do not revoke tokens just because a key rotated

During normal rotation, K1 can be in **VERIFY_ONLY**. K1-signed JWTs continue to be accepted until expiration if claims and policy remain valid.

### When an access token is suspected stolen

If an attacker copies a valid K1-signed JWT intact, its signature still verifies. **Switching signing key to K2 does not fix a copied token.** You need **token/grant revocation** and RS enforcement (`jti` denylist, introspection, grant-state check, short TTL, or sender constraints).

### When a private signing key is suspected stolen

This is much more severe: an attacker can **mint new K1-signed tokens** with forged `sub`, `scope`, or `exp` while RSs continue trusting K1 without additional issuance checks. In this case:

- **Revoking a single `jti` is not enough** because the attacker can generate arbitrary `jti`s.
- **Switching the signing key for new tokens is not enough** if RSs still trust K1.
- You must **stop signing with K1 and remove K1 verification trust at RSs** under an emergency plan, while auditing affected issuers/clients/grants.
- If trust removal cannot propagate instantly, protect sensitive APIs and apply an issuer-backed token state/ledger when appropriate.

**Never keep compromised K1 around just to wait for old tokens to expire as in normal rotation.**

## 18. Normal rotation and emergency rotation must be separate runbooks

| Decision | **Normal rotation** | **Emergency: private key compromised** |
|---|---|---|
| Primary goal | Zero disruption, key lifecycle compliance. | Block forged signer, contain damage immediately. |
| Publish K2 before cutover | Should be done. | As fast as feasible; disruption may occur. |
| Keep public K1 in JWKS | Possible until valid K1 tokens expire. | **Should not** keep trusting K1; remove/deny early. |
| Unexpired K1 tokens | Usually accepted until `exp`. | May need immediate rejection since real vs. forged cannot be told apart. |
| JWKS cache | Design prepublication/overlap. | Requires purge/invalidation/RS coordination. |
| Communication | Maintenance/key change notice. | Security incident, blast radius, reauth, business impact. |
| Rollback to K1 | Possible if K1 is clean and policy allows. | **Never roll back to a compromised key**. |
| Completion criteria | RS accepts K2; K1 tokens expire; K1 retired. | No AS signs K1, RSs no longer trust K1, incident investigated. |

## 19. Key compromise: why “removing K1 from JWKS” is still insufficient

Suppose private signing key K1 is leaked and an attacker can sign JWTs with K1. The AS removes public K1 from JWKS at 10:00, yet an RS cached JWKS including K1 with a 10-minute TTL. If the verifier relies only on cached keys and lacks an emergency trust-update mechanism, it can still accept **forged K1-signed JWTs while the cache remains live**.

```text
09:55  RS-A caches JWKS {K1, K2}.
10:00  AS detects private K1 leak and stops signing K1.
10:01  AS removes K1 from JWKS origin.
10:02  Attacker mints forged JWT signed by K1, unexpired exp.
10:03  RS-A uses cached K1 -> may verify forged JWT.
10:05  RS-B refreshed JWKS -> rejects K1.
10:10  RS-A cache expires -> finally fetches JWKS without K1.
```

**Emergency key rotation requires coordinated trust invalidation at verifiers**, not just swapping the AS signer. Architecture-dependent strategies include:

- Deploying a **key identifier/version denylist** at gateway/RS, bound tightly to issuer + key fingerprint/`kid`, never trusting bare `kid` headers alone.
- Invalidating/purging JWKS caches at proxies, CDNs, and RS instances where supported.
- Pushing a new trusted-key-set configuration version over a secure admin channel.
- Rejecting all K1-signed tokens at sensitive APIs even if unexpired, when real and forged tokens cannot be reliably distinguished.
- If a subset of old tokens must survive, trusting only a protected and verified **issuer-backed token registry/ledger**; verifying the K1 signature alone is no longer enough.
- Monitoring **per region/RS node** whether K1 is still accepted, rather than checking only the JWKS origin.

### Why a `jti` denylist is sometimes useless

If an attacker holds private key K1, they can mint new JWTs with fresh random `jti`s not in the denylist. A denylist of previously known token IDs **does not block newly forged tokens**. The primary defense is **distrusting signing key K1** or requiring additional authoritative issuance checks where applicable.

### What if trust removal cannot propagate instantly?

You may need to temporarily **shrink the token acceptance surface**, disable sensitive routes, use introspection/issuer-issued-token allowlists, or cut access for subsets of clients/grants per emergency policy. The system must accept availability trade-offs rather than leaving forgery doors open.

## 20. Emergency key rotation runbook

A response procedure should clarify steps, owners, and verification evidence.

| Step | Action | Verification Evidence |
|---|---|---|
| 1 | Open incident, confirm key ID/issuer/algorithm and suspected exposure source. | Incident reference and key inventory; do not copy private key into tickets. |
| 2 | Restrict private key/HSM Sign API access. | K1 signing operation disabled per policy. |
| 3 | Activate trusted key K2 or generate K2 securely if absent. | JWKS/issuer trust config contains K2; RS can verify K2. |
| 4 | Switch issuer signing to K2 and prevent K1 rollback. | Telemetry shows zero new K1-signed JWTs. |
| 5 | Remove K1 from trusted verification at RS/gateway. | Every RS/region rejects test tokens signed with K1. |
| 6 | Analyze potentially affected tokens/grants/subjects/clients. | Audit free of raw tokens; clear policy scope. |
| 7 | Revoke affected grants/refresh families/sessions as needed. | Token endpoint and APIs confirm blocked state. |
| 8 | Require reauthentication/reissuance for legitimate tokens invalidated by dropping K1. | Users/clients obtain K2 tokens through valid flows. |
| 9 | Investigate key usage, logs, secrets, build images, KMS IAM permissions. | Root cause, exposure window, evidence. |
| 10 | Recover safely, monitor, and close incident. | RS coverage, key version consistency, residual risk approved. |

**Avoid bringing private key K1 into production to mint forged test tokens.** Use pre-staged test tokens in an isolated environment or safe probe tokens for low-privilege test accounts per policy. Where production verification is needed, inspect **key fingerprint/JWKS configuration state** and non-credential-exposing status probes.

### Blocking key signing at multiple layers

If the signing key sits in KMS, merely changing `activeKid=K2` in AS config is not enough if a compromised workload still holds `Sign(K1)`. You must **disable/quarantine K1 and revoke signing permissions on K1** in KMS/HSM while investigating identities authorized to sign.

## 21. Backup, recovery, and key escrow: controlled recoverability

Key management covers key loss as well as key compromise.

**If private signing key K1 is lost** while public K1 remains trusted by RSs, already-issued K1 tokens can continue verifying until expiry; the issuer simply cannot sign new tokens with K1 and can switch to K2. **If a private JWE decryption key is lost**, data/tokens encrypted under that key may become **undecryptable** — a completely different impact.

| Key Kind | Why keep the old key? | Risk of keeping it long |
|---|---|---|
| JWT signing private key | Usually **not needed** to verify old tokens; public key suffices. | If leaked, allows forging tokens. |
| JWT verification public key | Verify old tokens during overlap. | Dangerous to keep trusting if private key leaked. |
| JWE decryption private/symmetric key | Decrypt old ciphertext still needing access. | Extends window where attacker can decrypt if leaked. |
| Session/cookie encryption key | Decrypt issued cookie/session state, if profile requires. | Old cookies stay accepted if policy lacks bounds. |
| KMS master/wrapping key | Unwrap old data keys until rewrap finishes. | Large blast radius if root key leaks. |

**Private key backups must follow dedicated policy, encryption, access control, and restore testing.** Never put a private key copy in Git “just in case”. Use KMS/HSM key versioning, secure backups, or rewrap strategies per system, with audits/approvals.

## 22. JWE encryption-key rotation differs from signing-key rotation

For **JWE**, distinguish:

- **Encryption key (new)** used to encrypt new tokens/data.
- **Decryption key (old)** may still be needed to decrypt already-issued, still-valid ciphertext.
- **Nested JWTs** may require decrypting the outer JWE first and then verifying the inner JWS in the right order/profile.

```text
Normal JWE rotation:
    T0: Encrypt new content using E2.
        Accept decrypt using E1 + E2 during controlled overlap.
    T1: Old ciphertext E1 expired or re-encrypted.
        Retire E1 decrypt capability.

Emergency E1 compromise:
    Do not keep E1 just for convenience without threat review.
    Re-encrypt or invalidate affected content as required.
```

**Rotating the JWT signing key does not re-encrypt JWE ciphertexts.** If tokens or session cookies contain sensitive data, conduct a separate security review for at-rest/in-transit encryption and encryption-key lifecycles.

With asymmetric JWE, the **public encryption key** can be distributed; the **private decryption key** must stay secret. With symmetric JWE, the secret is protected at both the issuer and authorized receivers.

## 23. Session/cookie key rotation and logout

Some frameworks use a key to sign or encrypt **stateless session cookies** or session state. If application pods use different keys during a rollout, users may be repeatedly logged out because cookies fail verification.

- Normal rotation may need a **key ring** of current-sign + old-verify/decrypt keys.
- Pods must share the **same versioned key ring** or a shared trust source.
- Cookie lifetime limits how long old session keys are retained.
- If a cookie signing/encryption key leaks, **invalidate sessions**, rotate keys, and investigate session hijacking.
- With server-side sessions, rotating a cookie-signing key **does not implicitly revoke access tokens** held in an authorized-client store.
- With OP SSO, rotating an RP cookie key **does not automatically terminate the OP session** or refresh-token family.

**Never confuse the access JWT signing key with keys used for Spring Session cookies, CSRF tokens, or application encryption.** Each secret needs its own key inventory and rotation plan.

## 24. OAuth client secret and `private_key_jwt` rotation

A confidential OAuth client can authenticate to the AS using:

- **Client secret**, e.g., `client_secret_basic`.
- **`private_key_jwt`**, with a registered public client key/JWKS.
- **mTLS client certificate**, per deployment profile.

### Client secret rotation does not change the AS JWT signing key

If `invoice-companion` rotates its secret for calling the token endpoint, **resource servers do not need a new public JWKS** just because the client secret changed. The AS still issues JWT access tokens with the issuer's own key.

### Two-secret overlap

Some ASs temporarily allow two active secrets:

1. Generate the new secret and store it in Secret Manager.
2. Roll out client instances to the new secret.
3. Confirm the token endpoint/AS authenticates the new credential.
4. Revoke the old secret and test that it can no longer authenticate.
5. Purge the old secret from logs, CI, deployments, and backups per policy.

If the AS **does not support overlap**, perform a coordinated rollout, handle planned downtime, or use another verified migration method. **Do not leave both secrets active indefinitely.**

### `private_key_jwt` key rotation

The client signs assertions with its private key; the AS verifies with the registered public key. Validate `iss`/`sub`, `aud`, `exp`, `jti`, and anti-replay per profile. This is a **client authentication key**, not the AS's JWS access-token signing key.

## 25. Sender-constrained tokens: DPoP and mTLS

When access tokens are bound to client keys:

- **DPoP** (RFC 9449): the access token can carry `cnf.jkt` binding it to the DPoP key thumbprint.
- **mTLS-bound tokens** (RFC 8705): the access token is bound to the client certificate fingerprint.

**Rotating the client key/certificate does not automatically rebind old tokens.** The client must obtain new tokens bound to the new key via a valid flow; RSs must still check the DPoP proof or mTLS certificate on **every request**.

| Event | Handling |
|---|---|
| Client rotates DPoP key on schedule. | Issue new tokens bound to new key; stop using old tokens per policy. |
| DPoP private key leaked with access token. | Revoke affected tokens/grants and rotate key. |
| mTLS certificate expires. | Issue new cert, update AS/RS trust and token bindings; manage downtime. |
| AS JWT signing key rotates. | Does not rotate the client's DPoP/mTLS key. |

**A `cnf` claim alone does not prevent replay.** RSs must verify the appropriate proof; access JWT signature verification and DPoP proof verification are **two independent checks**.

## 26. Java 17: illustrating RS256 signing and verification with JCA

The following example illustrates using **two RSA pairs** and selecting the matching public key during rotation; it does not construct a complete JWT token itself.

```java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.Signature;
import java.security.interfaces.RSAPublicKey;

public class RsaKeyRotationDemo {

    private static byte[] sign(String text, KeyPair key)
            throws Exception {
        Signature signer = Signature.getInstance("SHA256withRSA");
        signer.initSign(key.getPrivate());
        signer.update(text.getBytes(StandardCharsets.US_ASCII));
        return signer.sign();
    }

    private static boolean verify(
            String text,
            byte[] signature,
            RSAPublicKey trustedPublicKey) throws Exception {
        Signature verifier = Signature.getInstance("SHA256withRSA");
        verifier.initVerify(trustedPublicKey);
        verifier.update(text.getBytes(StandardCharsets.US_ASCII));
        return verifier.verify(signature);
    }

    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("RSA");
        generator.initialize(3072);
        KeyPair k1 = generator.generateKeyPair();
        KeyPair k2 = generator.generateKeyPair();

        // Illustrates JWS signing input: encodedHeader + "." + encodedPayload
        String signingInput =
            "ENCODED_PROTECTED_HEADER.ENCODED_PAYLOAD";

        byte[] oldSignature = sign(signingInput, k1);
        byte[] newSignature = sign(signingInput, k2);

        boolean oldValidWithK1 = verify(
            signingInput, oldSignature, (RSAPublicKey) k1.getPublic());
        boolean newValidWithK2 = verify(
            signingInput, newSignature, (RSAPublicKey) k2.getPublic());
        boolean newInvalidWithK1 = verify(
            signingInput, newSignature, (RSAPublicKey) k1.getPublic());

        System.out.println(oldValidWithK1); // true
        System.out.println(newValidWithK2); // true
        System.out.println(newInvalidWithK1); // false
    }
}
```

### Limitations of the example

- Uses ephemeral in-memory keys solely to **demonstrate the algorithm**; production fetches private keys from KMS/HSM/secret stores.
- `signingInput` is a placeholder, **not a usable JWS/JWT**; real JWS verification requires exact encoded header and payload bytes.
- Functions do not verify `alg`, `kid`, `typ`, issuer, audience, time, scope, or revocation.
- Uses `SHA256withRSA` for RS256; **do not use** it for PS256, ES256, or EdDSA.
- Never grant API access based solely on `verify() == true`; prefer a JOSE/Spring Security library with a validation profile.

## 27. Java: modeling state for signing and verification keys

The pseudocode below illustrates **separating selection of the key used to sign new tokens** from **the set of public keys trusted to verify**.

```java
// Pseudocode: domain types defined by the system itself.
enum KeyState {
    GENERATED, STAGED, ACTIVE_SIGNING,
    VERIFY_ONLY, RETIRED, COMPROMISED
}

record SigningKeyVersion(
    String issuer,
    String kid,
    String algorithm,
    String kmsKeyReference,
    KeyState state
) {}

SigningKeyVersion selectSigningKey(String issuer, String tokenType) {
    // Key inventory is the trusted source, never the request token.
    SigningKeyVersion key =
        keyInventory.findExactlyOneActiveSigningKey(
            issuer, tokenType);

    requireApprovedAlgorithmForIssuer(
        issuer, tokenType, key.algorithm());

    if (key.state() != KeyState.ACTIVE_SIGNING) {
        throw new SecurityException("No trusted active signer");
    }
    return key;
}

List<PublicJwk> publishedVerificationKeys(
        String issuer, String tokenType) {

    return keyInventory.findKeys(issuer, tokenType).stream()
        .filter(key -> key.state() == KeyState.ACTIVE_SIGNING
                    || key.state() == KeyState.STAGED
                    || key.state() == KeyState.VERIFY_ONLY)
        .map(key -> publicJwkOnly(key))
        .toList();
}
```

**This is not Spring Authorization Server API** and does not solve all concurrency/distributed consistency concerns. In production you need:

- **Atomic activation** or monotonic config versions to prevent multiple signers from picking K1/K2 inconsistently outside planned windows.
- Separate authority for **signing** and **publishing public keys**.
- Never emit private JWK fields.
- Exact mapping of kid/algorithm/purpose/issuer, never reusing key IDs.
- Immediately removing **COMPROMISED** from verification trust per incident policy.
- Rollback protection: prevent old configs from restoring signer K1 after emergency disable.

A STAGED key being published does not mean **the issuer has begun signing with that key**.

## 28. Spring Security Resource Server: auto-updating trusted JWKS

In Spring Security 6.x, an RS can use issuer discovery to retrieve trusted JWKS and verify tokens.

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: "https://id.example.test"
```

Illustrative config pinning RS256 and checking audience:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
public class OrdersApiKeyRotationConfig {

    private static final String ISSUER =
        "https://id.example.test";

    @Bean
    JwtDecoder jwtDecoder() {
        NimbusJwtDecoder decoder =
            NimbusJwtDecoder.withIssuerLocation(ISSUER)
                .jwsAlgorithm(SignatureAlgorithm.RS256)
                .build();

        OAuth2TokenValidator<Jwt> standard =
            JwtValidators.createDefaultWithIssuer(ISSUER);

        OAuth2TokenValidator<Jwt> audience = jwt -> {
            if (jwt.getAudience() != null
                    && jwt.getAudience().contains("orders-api")) {
                return OAuth2TokenValidatorResult.success();
            }
            return OAuth2TokenValidatorResult.failure(
                new OAuth2Error(
                    "invalid_token", "Audience mismatch", null));
        };

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                standard, audience));

        return decoder;
    }

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http)
            throws Exception {

        http.authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .anyRequest().denyAll());

        http.oauth2ResourceServer(oauth2 ->
            oauth2.jwt(org.springframework.security.config.Customizer
                .withDefaults()));

        return http.build();
    }
}
```

**Verify the exact Spring Security version** during integration: JWKS cache refresh behavior, issuer discovery at startup/first request, HTTP client timeouts, algorithm allowlists, and token type validators may vary. This is an **illustrative configuration**, not a complete production guide.

### What Spring Security does not guarantee automatically

- Configuring `issuer-uri` alone **does not replace audience validation** per application contract.
- JWKS changing K1 → K2 **does not revoke K1 tokens** if the verifier still keeps the key in cache.
- The library does not automatically know private key K1 was compromised; you need **emergency trust invalidation** at the decoder/cache/gateway.
- `SCOPE_orders.read` does not replace tenant/object authorization.
- If using RFC 9068 JWT access tokens, verify token profile/`typ`, issuer, audience, required claims, and token purpose per contract (some versions require custom type validation).
- If stolen tokens must be blocked prior to expiry, you need a separate **revocation/status layer**.

Never fix `unknown kid` errors by disabling signatures or enabling `alg=none`.

## 29. Switching signing keys at the AS: deterministic key selection required

An AS issuing JWTs via a JOSE library can fail if its JWKS holds K1 + K2 yet the signer picks **randomly** from a stateless list of keys.

**Operational rules:**

1. Maintain **one deterministic key version** per issuer + token class + algorithm for signing.
2. Key selection depends on **server-side key state**, never on an OAuth-client-supplied `kid`.
3. Protected header `kid` must match the exact key used to sign.
4. JWKS may publish multiple public keys, yet the signing decision is never “pick the first key”.
5. When switching K1 → K2, all signers must receive the same activation version, or follow a clearly bounded transition window.
6. If K2 is unavailable, policy must specify valid failover; **never auto-revert to compromised K1**.
7. Periodically audit issuer key inventory, KMS permissions, and public JWKS set.

If using **Spring Authorization Server** and `JWKSource<SecurityContext>`, configure the key source/selector per version and token type so **only one active signing key is selected consistently**, while verify-only keys continue to be exposed properly in the public JWKS. Do not assume adding two JWKs to a source completes a rotation workflow.

## 30. Rollout and rollback: required technical evidence

| Phase | Gate Before Advancing | Failure Symptoms to Watch |
|---|---|---|
| **Prepare** | K2 key size/algorithm/KMS owner approved; JWKS schema valid. | K2 private key inaccessible or private fields in JWKS. |
| **Publish** | Public K2 appears consistently on issuer JWKS across all regions. | CDN cache only shows K1, duplicate kid. |
| **Prewarm** | Canary RS verifies K2 test token; old K1 tokens still pass. | Unknown kid, JWKS timeout, alg rejected. |
| **Switch signing** | Issuer issues new `kid=K2` tokens across all signer instances. | Region/pod keeps signing K1 unexpectedly. |
| **Overlap** | Valid old K1 tokens pass; K2 passes, claims validation remains accurate. | 401 spikes or wrong issuer/audience. |
| **Retire** | Last K1 token expires; K1 removed from trusted key set. | Caches hold K1 too long or drop it too early. |
| **Close** | K1 private state retired/destroyed, audit complete, alerts normal. | Signing requests using K1 after cutoff. |

### Safe rollback

During **normal rotation**, if K2 is unstable, you can temporarily revert to K1 **only if K1 is clean, still in key inventory, and permitted by policy**. Rolling back must update `T_last_K1_issuance` and **recalculate the verification overlap**.

During **emergency compromise**, **never roll back to K1**. Use K3 or pause issuance under a fail-closed plan.

**Do not roll back the JWKS origin to an old file missing K2** once regions have already issued K2 tokens; doing so will render newly issued tokens unverifiable.

## 31. Monitoring, metrics, and alerting in key rotation

Metrics observable without logging raw JWTs:

| Metric / Event | Question Answered |
|---|---|
| `jwt_issued_total{issuer,kid,token_type}` | Which keys are signers using? |
| `jwt_verify_success_total{issuer,kid}` | What is the distribution of K1/K2 tokens accepted by RSs? |
| `jwt_verify_failed_total{issuer,reason}` | Unknown key, signature, audience, or expiry? |
| `jwks_fetch_total{issuer,status}` | Is fetching trusted JWKS stable? |
| `jwks_cache_age_seconds{issuer}` | Are caches stale beyond policy? |
| `jwks_unknown_kid_total{issuer}` | Rotation issue or token scanning? |
| `kms_sign_total{key_ref,result}` | Is K1 still getting Sign calls after cutover/disable? |
| `key_state_change{key_ref,old,new}` | Who changed key state, when, and under which approval? |
| `rs_emergency_reject_k1_total{issuer,resource}` | After compromise, are RSs blocking K1? |
| `token_reauth_required_total{client,reason}` | Where is a compromised key impacting users? |

**Metric labels must have bounded cardinality.** Never put raw tokens, `sub`, private keys, ID token payloads, long arbitrary `kid`s, or attacker-controlled values directly into labels. `kid` can be normalized or mapped to a key inventory ID.

Alerts should distinguish an **`unknown kid` rise from a K2 rollout** versus **token scanning**. Regardless, never open trust to an attacker's key just to “reduce alerts”.

## 32. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| AS starts signing K2 before publishing K2. | New JWTs get 401 unknown kid from RS. | Pre-publish + prewarm trusted JWKS. |
| Removing public K1 immediately when K2 activates. | Unexpired K1 tokens rejected early. | Normal overlap based on max token expiry. |
| Keeping K1 after private key exposure. | Attackers forge JWTs and RS still accepts. | Emergency trust removal. |
| Removing K1 only at JWKS origin, ignoring caches. | RS keeps trusting K1. | Cache purge/RS coordination. |
| Reusing `kid` for K2. | Verifier misuses K1 or cache fails to update. | Unique key ID/version per issuer. |
| Global `kid → key` map without issuer binding. | Cross-issuer key confusion. | Issuer-bound key lookup/cache. |
| Trusting token `jku`/`x5u` to fetch keys. | Attacker key injection/SSRF. | Pinned issuer JWKS. |
| Public JWKS contains RSA private `d` or HMAC `k`. | Signing capability leaked. | Public-only JWK serialization. |
| Key K2 has `alg=ES256` while verifier only allows RS256. | Rotation fails or alg policy bypassed. | Separate algorithm migration plan. |
| Weak HMAC secret / put in public config. | Attacker forges HS256 tokens. | High-entropy secret manager, separation of duties. |
| All RSs share one HS256 secret. | One RS breach grants signing capability. | Asymmetric signing when appropriate. |
| Config rollback makes AS sign K1 again after compromise. | Reopens forgery window. | Disable key in KMS, monotonic state. |
| Monitoring only JWKS origin, ignoring RSs. | Misses inconsistent acceptance. | Per-region canary/enforcement metrics. |
| Using signing-key rotation as token revocation. | Stolen tokens remain valid. | Grant/token status and RS enforcement. |
| Skipping audience check because signature is valid. | Accepts tokens meant for another API. | Exact `aud` validator. |
| Using an ID token at a resource server. | Token type confusion. | `typ`/purpose/issuer/audience policy. |
| Treating access key rotation as refresh-token rotation. | Compromised family can still refresh. | Handle grants/refresh separately. |
| Old JWE key deleted while ciphertext still needed. | Loss of decryption capability. | Decryption-key overlap/rewrap policy. |
| Not testing KMS permission failover. | AS issuance outage or wrong fallback. | Chaos/security tests, fail closed. |
| Logging raw tokens/private keys to debug rotation. | Secondary credential exposure. | Reference/hash, redaction, and retention. |
| No key inventory/owner/approval. | “Orphan” keys with no clear owner to retire. | Key governance/automated lifecycle. |
| Closing incident when AS switched to K2 while RS still trusts K1. | Forgery window still open. | End-to-end verification at RSs. |

## 33. Key rotation test matrix

Suppose AS `https://id.example.test` signs **RS256 JWT access tokens** for Orders API (`aud=orders-api`), max token TTL 15 minutes, K1 is the old key, K2 is the new key. The resource server verifies JWS signature, issuer, audience, time, type, scope, and owner/tenant. Cases covering HS256, JWE, DPoP, and EdDSA belong to **separate profiles** and do not imply Orders API must accept every algorithm.

| ID | Scenario | Expected Outcome |
|---|---|---|
| KR01 | JWKS has only public K1; valid K1 token. | RS verifies and validates claims successfully. |
| KR02 | Publish public K2 while AS still signs K1. | RS caches K1 + K2; K1 tokens unaffected. |
| KR03 | Canary token signed by K2 before cutover. | RS trusted verifier accepts K2 per allowlist/claims. |
| KR04 | AS switches signing K1 → K2. | New tokens carry `kid=K2` and K2 signature. |
| KR05 | K1 transitions to verify-only. | AS stops signing new K1; RS still accepts unexpired K1 tokens. |
| KR06 | Remove K1 while unexpired K1 tokens exist. | Test catches premature unplanned 401s. |
| KR07 | Last K1 token expires + skew. | RS can retire K1 trust normally. |
| KR08 | One AS region still signs K1 after cutover. | Telemetry/rollout gate detects it. |
| KR09 | One region's JWKS publisher lacks K2. | Gate fails; signing cutover does not complete. |
| KR10 | Unknown K2 kid at RS with stale JWKS cache. | Bounded refresh within policy, re-verifies if trusted K2 exists. |
| KR11 | Attacker sends 10,000 random kids. | Rate-limited JWKS refresh, bounded DoS impact. |
| KR12 | K2 reuses K1's `kid`. | Inventory/publish policy rejects. |
| KR13 | Issuer A/B both have `kid=k1`. | Verifier does not cross-use keys. |
| KR14 | JWT header has `jku` pointing to attacker domain. | RS ignores/rejects untrusted source, never fetches attacker URL. |
| KR15 | JWT embeds attacker's `jwk`. | RS does not treat embedded key as issuer trust. |
| KR16 | `x5u` points to internal URL. | SSRF policy blocks. |
| KR17 | JWKS HTTP redirects to unknown host. | Trust/network policy rejects. |
| KR18 | JWKS TLS cert/hostname mismatch. | Key data rejected. |
| KR19 | Public JWKS exposes RSA private field `d`. | Security test fails and triggers incident response. |
| KR20 | Public JWKS exposes HMAC secret `k`. | Security test fails, secret compromise. |
| KR21 | RSA K2 key size below baseline. | Key creation/activation rejected. |
| KR22 | `alg=none` when API requires RS256. | Unsigned token rejected. |
| KR23 | Token claims HS256 when RS256 configured. | Algorithm confusion rejected. |
| KR24 | PS256 key/token hits RS256-only verifier. | Rejected, no silent algorithm switch. |
| KR25 | ES256 signature uses JOSE `R||S`. | JOSE verifier parses encoding properly. |
| KR26 | EdDSA key unsupported by runtime. | Rejected/canary fails, signature not skipped. |
| KR27 | K2 validly signed yet `iss` differs from trusted issuer. | Rejected. |
| KR28 | K2 validly signed yet `aud=payments-api`. | Orders API rejects. |
| KR29 | K2 validly signed yet token is past `exp`. | Rejected. |
| KR30 | K2 validly signed yet `nbf` is in the future. | Rejected. |
| KR31 | K2 validly signed yet lacks `orders.read`. | Route denies per scope policy. |
| KR32 | K2 validly signed, read scope, another tenant's order. | Object authorization denies. |
| KR33 | K2 validly signed OIDC ID token sent to Orders API. | Token type/audience rejected. |
| KR34 | K2 validly signed yet token revoked/grant inactive. | RS denies per enforcement policy. |
| KR35 | Bearer token K1 copied; K2 begins signing. | Copied token not auto-invalidated solely by rotation. |
| KR36 | Refresh token R1 leaked while K2 is active. | Rotating to K2 does not revoke R1. |
| KR37 | Refresh rotation R1 → R2 without changing signing key. | Token issuance/key policy stays independent. |
| KR38 | K1 private key leaked; AS only stops signing K1. | Test shows RS still accepts K1: incident not closed. |
| KR39 | K1 private key leaked; AS removes K1 from origin yet RS caches K1. | Detects un-invalidated cache trust. |
| KR40 | Attacker mints forged K1 JWT with new `jti`. | Per-jti denylist insufficient; RS must block K1 or check ledger. |
| KR41 | K1 compromised; rollout attempts rollback to K1 signer. | Policy blocks; no rollback. |
| KR42 | K1 compromised; RS key trust invalidated fleet-wide. | All required RSs reject K1. |
| KR43 | K2 signing permission missing in KMS. | Issuance fails closed/canary catches. |
| KR44 | Old workload still holds `Sign(K1)` after compromise. | Security test detects, KMS key disabled. |
| KR45 | KMS/HSM signer returns ECDSA DER while JWS needs raw. | Adapter/crypto test catches encoding mismatch. |
| KR46 | AS signing times out; code falls back to unsigned JWT. | Security test fails: no fallback allowed. |
| KR47 | K1 key exists in backup outside policy. | Key inventory/access review detects. |
| KR48 | Old JWE E1 needed for decryption was deleted too early. | Functional test detects data loss. |
| KR49 | JWE E1 compromised; only signing key rotated. | Security review fails: encryption leak unaddressed. |
| KR50 | Cookie signing keys differ across nodes. | Session consistency test catches sudden logouts. |
| KR51 | Old client secret still accepted after cutover. | Test requires revocation per policy. |
| KR52 | New `private_key_jwt` client key K2 while AS trusts only K1. | Client auth fails; registration overlap needed. |
| KR53 | New DPoP key presented with access token bound to old key. | RS rejects key binding mismatch. |
| KR54 | New mTLS client cert not yet trusted. | Token endpoint/RS fails, rollout gate blocks. |
| KR55 | JWKS cache expired, issuer outage, no trusted K2. | RS fails closed on unverifiable tokens. |
| KR56 | Cached trusted K2 still valid during normal JWKS outage. | RS verifies per cache/trust policy while still checking claims. |
| KR57 | Emergency revoke K1 while JWKS cache allows stale K1. | Incident not marked done; explicit trust invalidation needed. |
| KR58 | Multi-tenant token A signed by trusted key accesses tenant B. | RS denies per tenant/owner. |
| KR59 | Attacker sends multi-MB JWT header / long unknown `kid`. | Bounded parse, no crash/DoS. |
| KR60 | Duplicate `kid` or malformed JWKS JSON. | Strict key-set validation; no ambiguous acceptance. |
| KR61 | Spring Resource Server configures issuer only without `aud` validator. | Integration test detects vulnerability. |
| KR62 | Spring Security Test uses mock `jwt()` and routes pass. | Not treated as real crypto/JWKS rotation test. |
| KR63 | Logs contain raw JWT on unknown `kid`. | Log-redaction/security test fails. |
| KR64 | K1 private key exported against policy from KMS. | Audit/permission alert triggers incident. |
| KR65 | Old key K1 removed from JWKS after overlap; CDN still serves stale copy. | Verify cache TTL and per-region acceptance. |
| KR66 | Normal rotation rollback validly signs K1 again. | Recalculate `T_last_K1_issuance` and overlap. |
| KR67 | Unauthorized employee attempts to change active signing key. | IAM/approval policy denies. |
| KR68 | Signer picks K1/K2 randomly because JWKS has two keys. | Test catches; only active signing key allowed. |
| KR69 | Key rotation finished at AS while RS fails to verify K2. | Rollout state stays PARTIAL. |
| KR70 | Key compromise requires reauth for RPs. | K1 tokens blocked, new K2 flow valid, session policy intact. |

### Testing by layer

- **Unit:** state transitions, key ID uniqueness, algorithm allowlist, key selection, expiry/clock skew, overlap calculation.
- **Cryptography:** real tokens signed with K1/K2, verify valid/wrong keys, RS256/PS256/ES256/EdDSA encodings, key size/purpose.
- **JWKS integration:** prepublication, update/rollback, unknown kid caching, issuer binding, redirects/TLS/SSRF, duplicate keys.
- **Resource server integration:** JWT signature/issuer/audience/type/time/scope, object authorization and revocation; real JWTs signed by test issuer.
- **KMS/HSM tests:** Sign permissions, key-disable, key-ref activation, failover without unsigned fallback, audit.
- **Disaster/security drills:** compromised key, cache purge, cross-region propagation, client reauthentication, persistence/backup exposure.
- **Separate token flows:** refresh family rotation, opaque introspection, JWE decryption retention, DPoP/mTLS key binding.
- **Observability:** per-kid issuance, per-issuer JWKS cache age, 401 unknown kid, token leakage in logs.

**Mocking principals with Spring Security Test `jwt()` verifies route scopes/authorities, but does not prove real signature verification or JWKS rotation.** You need **actually signed JWTs** and a controlled test JWKS/key store.

## 34. Practical scenarios

### A. Deleting K1 too early

The AS switches to signing K2 at 10:00. K1 is removed from JWKS immediately afterward. A K1 access token issued at 09:59 has a 15-minute TTL.

**Question:** Why can users get 401s even though their tokens have not expired?

> Because the RS no longer has public K1 to verify. In **normal rotation**, K1 should remain verify-only until the last K1 token expires plus clock skew/margin. Also determine the **actual last K1 signing timestamp** across all AS nodes.

### B. Public K2 published after signing starts

The AS switches to signing K2, while RS JWKS caches contain only K1.

**Question:** Can we temporarily enable `alg=none` to avoid errors?

> **No.** You must pre-publish/prewarm JWKS, perform bounded refreshes, and fail closed when no trusted key exists. Skipping signature verification is a token authentication vulnerability.

### C. K1 private key exposed publicly

K1 is committed to a public repository. The AS rotates to K2 yet leaves K1 in JWKS for 15 minutes so old tokens do not fail.

**Question:** Is this acceptable as normal rotation?

> **No.** Attackers possess K1 signing capability and can forge JWTs. Execute **emergency key compromise**, block K1 at RSs, and accept necessary reauthentication/disruption per incident policy.

### D. Attacker mints tokens with private K1 using fresh `jti`s

The AS puts known `jti`s into a denylist without disabling key K1 at RSs.

**Question:** Is the denylist enough?

> No. An attacker knowing private K1 can mint JWTs with new `jti`s. Remove K1 from trust or enforce an issuer-backed issuance state that cannot be forged with K1.

### E. Client secret changed, users still hit JWKS errors

Client `reporting-worker` rotates its client secret, yet Orders API still fails to verify AS's K2.

**Question:** Are these two issues directly related?

> **No.** The client secret authenticates the client to the AS; the JWT signing public key lets RSs verify access tokens. Handle JWKS/key rotation separately.

### F. DPoP key changes while access token is unexpired

A client rotates its DPoP key D1 → D2 and keeps using an access token bound to D1.

**Question:** Should the RS accept the token since the AS signing key did not change?

> **No.** A DPoP-bound access token is tied to the key it was issued with. The client must obtain a token bound to D2 or continue proving D1 per policy; changing a DPoP key is not AS signing key rotation.

### G. Issuer uses K1 for both ID tokens and access tokens

Access JWT TTL is 10 minutes; ID tokens have a longer lifetime. The AS plans to retire K1 after 10 minutes.

**Question:** What must be checked?

> **All token classes using K1** that verifiers may still accept. Normal retirement time must be based on the **last remaining valid K1 token**, not just the shortest access token TTL. If K1 is compromised, apply emergency policy without extending trust.

### H. Deployment rollback after K2 cutover

An AS pod rolls back to an old config and resumes signing K1, even though K1 was supposed to stop signing at 10:00.

**Question:** What is the downstream impact?

> `T_last_K1_issuance` shifts later, invalidating the planned K1 retirement schedule; if K1 was compromised, the impact is far worse. Key activation must be managed versioned/atomically, independent of deployment rollbacks.

### I. Rotation measured only at the issuer

Monitoring reports all new JWTs carry `kid` K2, yet an RS in another region still caches a JWKS missing K2.

**Question:** Can rotation be marked complete?

> **Not yet.** You need proof that **all required RSs** verify K2 and still enforce issuer/audience/type/scope policies. Success at the AS does not prove readiness or uniform trust at RSs.

### Self-assessment questions

1. How do key rotation and token revocation differ in target and purpose?
2. Why might a key that stopped signing still need to be trusted for verification?
3. How do prepublication and verification overlap windows differ?
4. How do you determine when K1 can retire based on TTL and last issuance?
5. Does `kid` prove issuer or key legitimacy?
6. Why must JWKS be pinned per issuer and never fetched from arbitrary `jku`s?
7. How does HS256 differ from RS256 in terms of how many parties can sign?
8. Why is switching from RS256 to ES256 not merely “changing keys”?
9. If a JWKS cache lacks K2, how should the RS handle it?
10. When K1 is compromised, why must you not retain overlap like normal rotation?
11. Is a `jti` denylist sufficient protection when an attacker holds the private signing key?
12. Does rotating the signing key strip a leaked refresh token of its ability to refresh?
13. Are an OIDC ID token and an access token signed by the same key interchangeable?
14. What is the role of HSM/KMS, and what are the limits of “non-exportable private keys”?
15. How does rotating a JWE decryption key differ from a JWS verification key?
16. How does DPoP client key/certificate rotation affect token binding?
17. How do you prevent rollbacks from accidentally re-enabling a compromised signer?
18. Which metrics prove RSs accepted K2 and stopped trusting K1?
19. When is reauthentication required after key rotation?
20. Can you mark rotation done when the AS flips `activeKid` without testing RSs?

## 35. Practical implementation checklist

### Before normal rotation

- [ ] Maintain key inventory and owner for issuer + token type + algorithm.
- [ ] Define unique K1/K2 `kid`s with compliant key type/curve/strength.
- [ ] Protect private keys via KMS/HSM or secret store; public JWKS leaks no secrets.
- [ ] Pin trusted issuer/JWKS URI with explicit HTTP/TLS policies.
- [ ] Know max lifetime of **every token class** K1 signs and clock skew.
- [ ] Set prepublication lead time matching actual JWKS/cache behavior.
- [ ] Have canary verifiers per resource server/region and a rollback policy.
- [ ] Set alerts for `unknown kid`, KMS sign failures, and 401 spikes.

### During rotation

- [ ] Publish public K2 before enabling K2 signing.
- [ ] Run real-signed K2 test tokens verifying signature and claims.
- [ ] Switch signing to K2 with versioning; check all AS instances.
- [ ] Keep K1 verify-only for normal rotation, minting zero new K1 tokens.
- [ ] Keep K1 for sufficient overlap per last issuance + expiry + bounded skew.
- [ ] Monitor RS JWKS caches, issuer/audience validation, and business authorization.

### After rotation

- [ ] Confirm the last K1 token has expired per policy.
- [ ] Remove K1 from trusted public key sets and verify per region.
- [ ] Disable/destroy private K1 per key lifecycle, protecting backups.
- [ ] Audit approvals, timeline, metrics, and cleanup.
- [ ] Verify no insecure fallbacks or stale signer configs exist.

### When private key exposure is detected

- [ ] Trigger separate incident response; never rely unconditionally on normal overlap.
- [ ] Disable K1 signing in both AS and KMS/HSM.
- [ ] Remove K1 from RS trust, invalidate caches/gateway trust.
- [ ] Verify K1 tokens are rejected across all required RSs.
- [ ] Reissue tokens/reauthenticate securely per policy.
- [ ] Investigate issuer, grants, impacted clients/sessions, and forged-token risk.
- [ ] Never roll back to K1; report residual risk and PARTIAL status if any node still accepts K1.

## 36. Key takeaways

- **Key rotation is a key lifecycle change, not token revocation.** K1-signed JWTs still verify while K1 remains trusted and unexpired.
- **Separate the active signing key from the verification key set.** Normal rotation pre-publishes K2, signs with K2, and holds K1 verify-only during overlap.
- **Overlap is based on last K1 issuance and max token expiry**, not just a single fixed JWT TTL.
- **JWKS is a trust surface.** Fetch keys only from configured issuers; never trust arbitrary `jku`, `x5u`, or `kid`.
- **Algorithm/key type binding** prevents `alg=none`, HS256/RS256 confusion, and out-of-policy key/curve conversions.
- **Private keys must be protected** with least privilege, KMS/HSM/secret managers, monitoring, and clear ownership.
- **HS256 shared secrets must never be public**, and verifiers holding the secret can also create MACs. RSA/EC/EdDSA public verifiers hold no signing private key.
- **Emergency compromise differs from normal rotation:** when private K1 leaks, do not keep trusting K1 just to keep old tokens working.
- **Removing K1 from the JWKS origin may not stop K1 immediately at RSs** because caches hold the public key; coordinated verifier trust invalidation is needed.
- **Signing key rotation does not replace refresh token rotation, client credential rotation, DPoP/mTLS key rotation, or JWE key rotation.**
- **A valid signature still requires checking `iss`, `aud`, `exp`, token type, `scope`, tenant/owner, and revocation state.**
- **Measure completion across resource servers and regions**, not just `activeKid=K2` at the issuer.
- **Never include real tokens or raw private keys in logs, tickets, or rotation probes.**

### Standard references

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): JWS Compact, signatures, and protected header `kid`.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWK, JWKS, key type, use, and key identifier.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): HS256, RS256, PS256, ES256, key constraints.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT claims, expiration, issuer, and audience.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): encryption/decryption keys and nested JWTs.
- [RFC 8037 — CFRG Elliptic Curve OKP/EdDSA for JOSE](https://www.rfc-editor.org/rfc/rfc8037): Ed25519, Ed448, and OKP JWKs.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): algorithm confusion, key trust, explicit typing, and validation.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): `at+jwt`, audience/issuer/type, and RS validation.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): issuer, `jwks_uri`, metadata/discovery.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html) and [OIDC Discovery](https://openid.net/specs/openid-connect-discovery-1_0.html): ID Token validation, OP signing keys, JWKS metadata.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): AS, clients, access/refresh token lifecycle.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009) and [RFC 7662 — Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): revocation/status distinct from signature key rotation.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): token replay, refresh rotation, and security recommendations.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449) and [RFC 8705 — OAuth 2.0 Mutual TLS](https://www.rfc-editor.org/rfc/rfc8705): sender-bound access tokens.
- [NIST SP 800-57 Part 1 Rev. 5 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): key lifecycle, cryptoperiod, and key protection.
- [Spring Security — JWT Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): JWT decoder, issuer/JWKS, and validation.
- [Spring Authorization Server — Core Model/Configuration](https://docs.spring.io/spring-authorization-server/reference/core-model-components.html): JWKSource, signing/AS components per framework version.
