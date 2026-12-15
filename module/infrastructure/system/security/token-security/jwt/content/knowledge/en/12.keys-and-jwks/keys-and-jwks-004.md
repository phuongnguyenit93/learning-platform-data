# JWKS and Selecting the Right Key for Verification

In **Security - JSON Web Token (JWT)** systems, a verifier typically needs the issuer's public key to validate a signature. When an issuer holds multiple keys, rotates keys over time, or serves multiple token types, selecting the right key becomes a critical part of the security boundary. A **JSON Web Key Set (JWKS)** provides a collection of JWKs for key distribution; the verifier must select a key from the right trusted source, verify matching metadata and key type, and only then validate the signature and claims.

This lesson belongs to the **Keys and JWKS** chapter of the **SECURITY_TOKEN_SECURITY_JWT** module. Its scope is cross-platform JWT security, independent of programming language and framework.

## 1. Objectives and Core Principle

After this lesson, the reader will be able to:

1. Explain JWKS structure and the relationships among issuer, metadata, JWKS URI, and JWK.
2. Establish the JWKS source based on a trusted issuer.
3. Select a JWK matching a JWT using `kid`, `alg`, `kty`, `use`, `key_ops`, and policy.
4. Properly handle missing `kid`, nonexistent `kid`, duplicate `kid`, stale caches, or temporarily unreachable JWKS endpoints.
5. Design key rotation and revocation without weakening signature verification.

**Guiding principle:** a token may provide hints for key lookup, but a token must never determine which key source the verifier trusts. Only keys fetched from a configured trusted source and compliant with policy may be used for verification.

## 2. What Is a JWKS?

A **JWK** is a JSON object representing a key along with associated metadata. A **JWKS** is a JSON object with a `keys` member containing an array of JWKs.

Example of a JWKS containing two RSA public keys:

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "access-signing-2026-a",
      "use": "sig",
      "alg": "RS256",
      "n": "<BASE64URL_RSA_MODULUS_A>",
      "e": "AQAB"
    },
    {
      "kty": "RSA",
      "kid": "access-signing-2026-b",
      "use": "sig",
      "alg": "RS256",
      "n": "<BASE64URL_RSA_MODULUS_B>",
      "e": "AQAB"
    }
  ]
}
~~~

The `<BASE64URL_...>` strings are illustrative placeholders only, not usable public keys. A key set may contain multiple JWKs because:

- The issuer is rotating keys: the new key has been published while the old key is still needed to verify unexpired tokens.
- The issuer supports multiple algorithms or multiple token classes.
- The issuer serves multiple client types or verifying systems using distinct keys.

A JWKS is a key distribution format. It is **not** a list of valid tokens, does not store session state, does not revoke JWTs on its own, and does not determine user permissions.

### 2.1. Which Key Types Can Appear?

A JWK can represent RSA (`kty=RSA`), EC (`kty=EC`), OKP (`kty=OKP`), or symmetric keys (`kty=oct`). A public JWKS endpoint used for signature verification should normally publish **only public material** of asymmetric keys.

Never include private components such as RSA `d`, `p`, `q`, `dp`, `dq`, `qi`, EC/OKP `d`, or symmetric secret `oct.k` on a public JWKS. If any of these fields are exposed, treat it as a key compromise incident and respond accordingly.

### 2.2. A JWKS Does Not Self-Establish Trust

An attacker can easily generate their own RSA key pair, build a public JWK, and place it into a fake JWKS. Mathematically, signatures produced by their private key will verify cleanly against that public key. That proves nothing about whether the token came from a legitimate issuer.

Trust must come from **verified issuer configuration and an authenticated JWKS source**. Finding a key in syntactically valid JSON is never sufficient to trust that key.

## 3. Establishing a Trusted JWKS Source

Before inspecting `kid` or selecting a key, the verifier must identify which issuer is authorized to issue the incoming token class.

A trusted configuration typically binds the following:

| Component | Role |
| --- | --- |
| Issuer ID / `iss` | Exact identifier of the permitted issuer. |
| Metadata endpoint or JWKS URI | Source for retrieving the issuer's metadata and public keys. |
| Permitted algorithms list | Restricts signature algorithms allowed for the issuer/token class. |
| Expected audience | Identifies which API or client the token is issued for. |
| Token profile/type | Distinguishes access tokens, ID tokens, service tokens, or other token classes. |
| Cache and rotation policy | Governs cache lifetime and key refresh behavior. |

### 3.1. Configure the Issuer First, Look Up JWKS Second

Illustrative configuration example:

~~~yaml
trustedIssuers:
  - issuer: "https://identity.example.test/"
    jwksUri: "https://identity.example.test/.well-known/jwks.json"
    allowedJwsAlgorithms:
      - "RS256"
    audiences:
      - "orders-api"
    tokenProfile: "access-token"
~~~

This is a conceptual example; actual formats vary by system. The essential point is that `jwksUri` and the algorithm allowlist belong to **governed trusted configuration**, never fetched dynamically from an arbitrary URL inside a token.

When using metadata discovery, the verifier must start from a known issuer, fetch metadata over HTTPS, and verify that the metadata's `issuer` value exactly matches the expected issuer. `jwks_uri` is accepted only after metadata has been authenticated per policy. Never let a token self-declare a new issuer and trigger arbitrary discovery.

### 3.2. How to Use an Unverified `iss`

In a JWT, the `iss` claim is verified only after the signature is valid. However, multi-issuer systems may need to inspect the payload beforehand to identify which configuration applies. An unverified `iss` value may be used **solely as a lookup key into a preconfigured issuer list**:

1. Read `iss` as untrusted data.
2. Perform an exact lookup for that issuer in the local allowlist or trust registry.
3. If no matching configuration exists, reject the token.
4. If found, use only the JWKS URI and policy bound to that issuer.
5. After verifying the signature, confirm the verified `iss` exactly matches the configured issuer.

Never use an unverified `iss` to fetch metadata from an arbitrary domain. `iss` only selects among already-trusted configurations; it never grants trust to a new issuer.

### 3.3. Securing the JWKS Transport Path

- Use HTTPS and verify server certificates against an appropriate trust store.
- Accept only configured endpoints or endpoints discovered from trusted metadata.
- Control redirects; prevent endpoints from redirecting to internal hosts or unlisted origins.
- Apply timeouts, response size limits, retry limits, and DNS/destination IP controls to mitigate SSRF.
- Never allow JWT headers `jku` or `x5u` to drive network requests unless governed by an explicit allowlist policy.
- Monitor unexpected JWKS changes and protect endpoint/metadata administration workflows.

## 4. JWT Header Information for Key Selection

A compact JWS has a header, payload, and signature. The header is decoded prior to verification to read the declared algorithm and key ID. Because the token sender controls header content, **every value in the header remains untrusted until the signature is verified**.

Example:

~~~json
{
  "typ": "JWT",
  "alg": "RS256",
  "kid": "access-signing-2026-b"
}
~~~

| Header Parameter | Purpose | Safe Handling |
| --- | --- | --- |
| `alg` | Declares the JWS algorithm used by the token. | Accept only if present in the issuer/profile allowlist and compatible with the JWK. |
| `kid` | Hints at the key ID within the JWKS. | Look up strictly within the trusted issuer's key set. |
| `typ` | Hints at content/token type. | May assist distinguishing profiles, while still validating claims and context. |
| `crit` | Lists critical header extensions the verifier must understand. | Reject the token if any required extension is unsupported. |
| `jku` | URL of a JWK Set. | Never automatically fetch token-supplied URLs; allow only with explicit trusted configuration/allowlist. |
| `jwk` | JWK embedded directly in the header. | Never trust a key carried by the token to verify that same token, unless a profile has a separate key-origin authentication mechanism. |
| `x5u` | URL of an X.509 certificate. | Never fetch arbitrarily; introduces SSRF and key-substitution risks. |
| `x5c` | X.509 certificate chain. | Requires verifying the chain and binding to a trust anchor; presence of a certificate does not self-prove trust. |

### 4.1. Why Not Fetch JWKS from a Token's `jku`?

If a verifier fetches a URL placed by an attacker in `jku`, the attacker can:

- Point the request to an attacker-controlled server serving forged public keys.
- Point to loopback addresses, internal networks, cloud metadata services, or admin interfaces to exploit SSRF.
- Use redirects or DNS rebinding to reach unintended targets.
- Supply large volumes of distinct URLs to exhaust network bandwidth and cache capacity.

Systems needing multiple endpoints must map issuer/profile to permitted endpoints from trusted configuration. Never turn a token header into an arbitrary trust-source discovery mechanism.

### 4.2. `kid` Is Not Authentication Proof

An attacker can place any `kid` in a JWT. `kid` serves solely to choose a candidate **within an already-trusted JWKS**. Never pass `kid` directly into filenames, database queries, URLs, table names, or OS commands without treating it as untrusted input.

## 5. General Key Selection Workflow

A secure flow consists of two parts: **candidate selection** and **token verification**. Selecting a JWK does not mean the token is valid.

~~~mermaid
flowchart TD
    A["Receive JWT"] --> B["Parse header/payload as untrusted data"]
    B --> C["Identify issuer in configured list"]
    C --> D{"Is issuer trusted?"}
    D -- No --> X["Reject"]
    D -- Yes --> E["Fetch JWKS from issuer-bound source"]
    E --> F["Filter by kid and key metadata"]
    F --> G{"Exactly one matching candidate?"}
    G -- No --> X
    G -- Yes --> H["Check alg allowlist and kty/curve compatibility"]
    H --> I{"Allowed by policy?"}
    I -- No --> X
    I -- Yes --> J["Verify JWS signature"]
    J --> K{"Signature valid?"}
    K -- No --> X
    K -- Yes --> L["Validate iss, aud, exp, nbf, and token profile"]
    L --> M{"Claims and policy valid?"}
    M -- No --> X
    M -- Yes --> N["Accept token"]
~~~

This sequence is a conceptual model. Caching or check ordering may be optimized to reduce cost, but no trust condition may be omitted.

## 6. Step 1 — Select the Right Issuer and JWKS

The verifier must know which trust domain a token belongs to. Depending on architecture, the issuer may be determined from:

- Endpoint or API configuration handling the request.
- A client/tenant already authenticated at an earlier layer.
- An unverified `iss` value used strictly to look up an entry in a preconfigured issuer allowlist.

Once the issuer is selected, load the JWKS from the exact endpoint bound to that issuer. Never search across all known JWKS sets and take the first matching `kid`.

**Example:** two issuers A and B both have a key with `kid="signing-01"`. Identical `kid` strings do not make the keys equivalent. Tokens from A may only be looked up in JWKS A; tokens from B only in JWKS B, if B is also trusted.

## 7. Step 2 — Filter Candidates by `kid`

If the JWT includes `kid`, the verifier looks for a JWK with an exact `kid` match in the selected issuer's JWKS.

### 7.1. Matching Rules

- Perform exact string comparison; do not alter case or normalize.
- Search only within the key set of the right issuer and profile.
- Never pair a token's `kid` with a key from another issuer.
- Never interpret `kid` as a URL or file path.
- Require `kid` uniqueness within the key set used by the verifier.

If two distinct JWKs share the same `kid` and match all constraints, selection is ambiguous. The safe policy is to reject that configuration/key set, alert, and have the issuer fix it. Never select the first item, last item, or try keys randomly until a signature succeeds.

### 7.2. If the JWT Lacks `kid`

`kid` is optional in both JWKs and JWT headers. Omitting `kid` does not automatically render a token non-compliant. However, the verifier needs an explicit policy:

- If filtering by issuer, algorithm, key type, and purpose leaves **exactly one** valid candidate, that candidate may be used if the profile allows tokens without `kid`.
- If multiple candidates remain, do not pick arbitrarily. Reject because a unique key cannot be identified, unless the profile defines another clear, safe selection rule.
- Never iterate across an unbounded list of keys to see which verifies; this wastes CPU and creates a DoS surface.

### 7.3. If `kid` Is Not Found

An unknown `kid` may occur because the issuer just rotated keys, the verifier holds a stale JWKS cache, or the token is forged. Controlled handling:

1. Check current cache state and JWKS fetch status.
2. If policy permits, trigger a single JWKS refresh from the **trusted endpoint**.
3. Enforce refresh rate limits, coalesce concurrent refreshes, and apply backoff.
4. Search for `kid` again in the refreshed JWKS.
5. If a single matching key is still not found, reject the token and log an appropriate event.

Never fall back to an arbitrary key, skip signature verification, or fetch URLs from the header to locate an alternative key.

## 8. Step 3 — Validate Metadata and Key Type

After finding a candidate by `kid`, confirm the JWK is suitable for signature verification.

| JWK Property | Typical Condition for JWS Verification | Action on Mismatch |
| --- | --- | --- |
| `kty` | Must be compatible with the permitted algorithm. | Reject candidate. |
| `use` | If present, must equal `sig` for signing purpose. | Do not use key for JWS. |
| `key_ops` | If present, must permit `verify`. | Do not use key for verification. |
| `alg` | If present, must match the JWS algorithm permitted by policy. | Reject on incompatibility. |
| `crv` | For EC/OKP, must be a curve permitted by algorithm and policy. | Reject incompatible curve. |
| Key material parameters | Must be valid and sufficient for verification. | Reject malformed or invalid key. |

If both `use` and `key_ops` are present, they must be consistent. For instance, `use="enc"` is incompatible with `key_ops=["verify"]` for a signature-verification JWK. If a public RSA JWK carries only `key_ops=["sign"]`, never treat it as a verification key.

These fields are key metadata and do not replace KMS/HSM access controls or verifier allowlists. If optional fields are omitted, apply defined policy; stricter environments may mandate full metadata.

### 8.1. Parameter Checks by Algorithm

Common constraints include:

| JWS `alg` | Matching JWK | Key Conditions |
| --- | --- | --- |
| `HS256` | `kty=oct` | Secret has sufficient entropy and length; used only within shared-secret trust domains. |
| `RS256` | `kty=RSA` | Valid RSA public key, modulus meets policy strength. |
| `PS256` | `kty=RSA` | Valid RSA key and verifier supports RSA-PSS per profile. |
| `ES256` | `kty=EC` | Curve `P-256`, valid coordinates. |
| `ES384` | `kty=EC` | Curve `P-384`, valid coordinates. |
| `ES512` | `kty=EC` | Curve `P-521`, valid coordinates. |
| `EdDSA` | `kty=OKP` | Supported EdDSA curve, e.g., `Ed25519`. |

Do not infer an algorithm from `kty` alone. RSA can be used across multiple algorithm families; EC supports multiple curves; OKP has curves for different purposes. Key/algorithm pairings must be explicitly constrained.

## 9. Step 4 — Enforce the Algorithm Allowlist

`alg` in the JWT header is supplied by the sender. It states which algorithm the token **claims** to use—it has no authority to dictate which algorithm the verifier must use.

The verifier should:

1. Determine the allowlist from the issuer and token-type configuration.
2. Reject if header `alg` is not in the allowlist.
3. Verify `kty`, curve, and JWK parameters are compatible with the algorithm.
4. If the JWK has an `alg` member, ensure it matches the algorithm being verified.
5. Use a trusted JOSE library to verify the exact signing input and signature.

### 9.1. Never Accept `none` as a Fallback

When a profile requires signed JWTs, never accept `alg="none"` to bypass verification. When an algorithm is unsupported or no suitable key exists, reject the token.

### 9.2. Preventing Algorithm/Key Confusion

A critical flaw is interpreting the same byte string differently depending on the token's `alg`. For example, a verifier expecting `RS256` allows a token to switch to `HS256` and uses the RSA public key as the HMAC secret. Knowing the public key, an attacker can forge MACs.

Mitigations:

- Bind algorithm allowlists to issuer and token profile.
- Bind algorithms to `kty` and actual JWK parameters.
- Never use a single key across incompatible algorithms or purposes.
- Never automatically retry another algorithm when the initial verification fails.

### 9.3. Distinguishing JWT Types

An issuer may emit several types of JWTs: access tokens, ID tokens, internal service tokens, or specialized workflow tokens. Verifying a signature with the right key is insufficient if a token is replayed in the wrong context.

Separate policies by token profile:

- Distinct audiences.
- Distinct token types (`typ`) and required claims.
- Distinct scopes/permissions and lifetimes.
- Distinct keys or key groups where feasible to reduce token substitution risk.

Do not rely solely on `typ`, as it remains an unverified header field until verification. After verifying the signature, validate full claims and profile to ensure the token is used in the proper context.

## 10. Step 5 — Verify Signature and Validate Claims

Once the right public key and algorithm are selected, the verifier checks the signature over the **original JWS signing input**:

~~~text
ASCII(BASE64URL(protected-header) + "." + BASE64URL(payload))
~~~

Do not parse the JSON and re-serialize header or payload to reconstruct the signing input, as changes to whitespace, member ordering, or formatting will diverge from what was signed. Use a JOSE library that handles standard compact serialization.

After the signature is valid, continue checking:

- `iss`: exactly matches the selected issuer.
- `aud`: contains the receiving API/client audience per profile rules.
- `exp`: token has not expired, accounting for bounded clock skew.
- `nbf`: token has reached its valid start time.
- `iat`: reasonable per policy if issuance time is checked.
- Token type/profile: matches what the API expects.
- Business claims such as scope, role, tenant, subject, and session state as required.

A valid signature proves only that content was unmodified and created with the corresponding key. It does not prove the token is unexpired, intended for this audience, or authorized for the action.

## 11. JWKS Caching and Key Refresh

Fetching a JWKS on every request increases latency and creates unnecessary network dependency. Verifiers normally cache JWKS data, but caches must have explicit bounds and refresh mechanics.

### 11.1. Caching Policy

- Honor appropriate HTTP caching directives such as `Cache-Control`, `max-age`, `ETag`, and `Last-Modified` when provided by the server.
- Enforce a maximum internal TTL per policy; never cache a JWKS indefinitely.
- Use conditional requests where possible to save bandwidth.
- Limit response sizes, JWK counts, issuer counts, and total cache capacity.
- Key the cache by issuer/JWKS URI; never share cache entries keyed solely by `kid`.
- Support proactive refreshes and endpoint error handling.

### 11.2. Unknown `kid` and DoS Protection

An attacker can send thousands of JWTs with random `kid` values to force continuous JWKS fetches. Therefore:

1. Refresh solely from trusted endpoints.
2. Rate-limit refreshes per issuer, not per individual token.
3. Coalesce concurrent requests into a single in-flight refresh (request coalescing).
4. Apply a short, bounded negative cache for missing `kid` values to avoid repeated fetches.
5. Apply backoff on endpoint errors and cap outbound requests.
6. Reject tokens if no valid key is found after the permitted refresh flow.

Negative caches must not persist so long that they delay adopting newly rotated keys. Their TTL must balance DoS protection against key-update responsiveness.

### 11.3. When the JWKS Endpoint Is Unreachable

Policy must distinguish among cases:

- **Key already cached within trust lifetime:** may continue verifying under a defined stale-cache policy, provided no revocation signal or security incident exists.
- **New key absent from cache:** cannot verify tokens requiring that key; reject rather than skipping signature verification.
- **Key compromise/revocation notice received:** never keep trusting an old key merely because its cache entry is unexpired; trigger emergency blocking/refresh mechanisms.

Cap the maximum stale-cache window during endpoint outages. Never allow indefinite stale fallback, or verifiers may keep trusting keys removed from the JWKS long ago.

## 12. Rotation and Old-Key Retention in JWKS

During normal rotation, the issuer must publish the new public key before signing tokens with the new private key. During transition, the JWKS may hold both old and new public keys.

~~~mermaid
sequenceDiagram
    participant I as Issuer
    participant J as JWKS endpoint
    participant V as Verifier
    I->>J: Publish public key B alongside public key A
    V->>J: Fetch JWKS, cache A and B
    I->>I: Switch signing from private A to private B
    I->>V: New tokens carry kid B
    V->>V: Verify A/B tokens with matching public key
    I->>J: After transition window, remove public key A
    V->>J: Refresh and evict A from trusted cache
~~~

### 12.1. Rotation Sequence

1. Generate key B and protect its private material.
2. Assign a new `kid` to B; never reuse A's `kid`.
3. Add public JWK B to the JWKS while A remains present.
4. Wait for verifiers to fetch the updated JWKS; monitor caches, lag, and critical consumers.
5. Switch the issuer to sign with B; stop signing new tokens with A.
6. Retain public key A to verify unexpired tokens signed by A.
7. After the acceptance window, remove A from the JWKS and refresh caches.
8. Revoke signing permissions, handle backups, and destroy private A per procedure.

### 12.2. Estimating Old Public Key Retention Time

Let:

- `T_stop`: when the issuer actually stops signing with A.
- `L_max`: maximum lifetime of tokens signed with A.
- `S`: accepted clock skew.
- `B`: justified operational buffer for issuance/distribution delay.

Reference mark for normal rotation:

~~~text
T_remove_A >= T_stop + L_max + S + B
~~~

This assumes the issuer truly stops signing with A, verifiers enforce `L_max`, and no special token classes or offline workflows extend lifetimes further. JWKS caches must also factor into distribution and removal plans. Never use this formula to delay revocation when a private key is compromised.

### 12.3. Why Pre-Publish?

If the issuer starts signing with B before verifiers learn public key B, new tokens may be rejected because `kid` is absent from caches. Pre-publishing the public key and confirming consumers can fetch it reduces verification failures during cutover.

## 13. Emergency Revocation and Compromised Keys

When a private key leaks or shows signs of unauthorized use, normal rotation is insufficient. The goal is to **stop trusting the affected key as soon as possible**.

Response steps may include:

1. Identify the affected issuer, `kid`, key type, environment, and verifiers.
2. Revoke signing access or isolate the compromised HSM/KMS/account.
3. Halt token issuance with the compromised key.
4. Block the affected `kid` at verifiers; push emergency updates, refresh caches, or invalidate stale caches operationally.
5. Generate a replacement key inside a trusted environment, publish its public key, and resume signing.
6. Handle tokens signed with the compromised key: reject them per policy even if `exp` has not passed, or require re-authentication.
7. Investigate root cause, audit replicas/backups, revoke related credentials, and preserve audit evidence.

**Deleting a JWK from a JWKS does not guarantee instant revocation.** Verifiers may retain stale caches or rely on locally configured keys. An emergency mechanism is needed to propagate revocation signals to critical consumers.

A blocked `kid` should be tracked as an independent trust state, enforced even while the JWK remains in cache. Never reuse the same `kid` for the replacement key.

## 14. Multiple Issuers, Tenants, and Trust Domains

Multi-tenant systems or federations with multiple identity providers risk selecting the wrong key if lookup relies solely on `kid`.

Example:

| Issuer | `kid` | Public Key | Trusted by System? |
| --- | --- | --- | --- |
| `https://id-a.example.test/` | `key-01` | Key A | Yes |
| `https://id-b.example.test/` | `key-01` | Key B | Yes |
| `https://attacker.example.test/` | `key-01` | Key X | No |

Colliding `kid` values between issuers A and B are completely plausible. Verifiers must partition caches and lookups by **issuer + JWKS source + kid** (and profile if needed), never treating `kid` as a global identifier.

Principles:

- Allow only registered and governed issuers.
- Bind each issuer to its own JWKS URI, audience, algorithms, and profile.
- Never allow one tenant to alter another tenant's JWKS URI.
- Verify the final `iss` claim after signature verification.
- Keep keys isolated across production, staging, test, and distinct trust domains.
- Never allow an issuer A token to verify against an issuer B key simply because a `kid` or signature happens to match.

## 15. JWS and JWE: Selecting Keys by Purpose

A JWKS may contain keys serving different JOSE purposes. Determine whether an incoming token is a JWS (signature/MAC) or JWE (encryption) before choosing an operation.

| Purpose | Relevant Metadata | Typical Operation |
| --- | --- | --- |
| Verify JWS | `use="sig"`, `key_ops` includes `verify`, matching `alg` | Use permitted public key or secret to verify signature/MAC. |
| Decrypt JWE | `use="enc"`, `key_ops` includes `decrypt` or `unwrapKey` | Use private key or secret to decrypt/unwrap per algorithm. |
| Create JWS | `use="sig"`, `key_ops` includes `sign` | Only the issuer/signing service may use the private key or secret. |

Never use an `enc` key for signature verification, or a `sig` key for decryption, solely because the key type matches. When a special design allows a key to serve multiple roles, metadata and policy must state so explicitly; separate keys by purpose whenever possible to reduce confusion.

## 16. Key Selection and Verification Pseudocode

The following pseudocode outlines general logic, independent of library or language:

~~~text
function verifyJwt(token, trustedIssuerRegistry):
    header, untrustedClaims = parseJwtWithoutTrust(token)

    issuerValue = untrustedClaims.iss
    issuerConfig = trustedIssuerRegistry.findExact(issuerValue)
    if issuerConfig is null:
        reject("issuer is not trusted")

    if header.alg is missing:
        reject("missing signing algorithm")
    if header.alg not in issuerConfig.allowedAlgorithms:
        reject("algorithm is not allowed")
    if header.alg == "none":
        reject("unsigned token is not accepted")

    jwks = cache.getOrLoad(issuerConfig.jwksUri)
    if jwks cannot be loaded and no acceptable trusted cache exists:
        reject("trusted JWKS unavailable")

    if header.kid exists:
        candidates = jwks.keys with exact kid match
    else:
        candidates = jwks.keys matching the configured no-kid policy

    candidates = filter candidates by:
        compatible kty and valid key parameters
        use absent or use == "sig"
        key_ops absent or includes "verify"
        alg absent or alg == header.alg
        curve and other constraints allowed by policy
        key is not revoked and belongs to this issuer/profile

    if candidates is empty and kid was supplied:
        refresh trusted JWKS once, subject to rate limits
        repeat candidate selection

    key = require exactly one candidate
    if key is not unique:
        reject("missing or ambiguous signing key")

    if not verifyJwsSignature(token.originalSigningInput, key, header.alg):
        reject("invalid signature")

    claims = parseVerifiedClaims(token)
    require claims.iss exactly equals issuerConfig.issuer
    validate audience, expiration, not-before and token profile
    validate application permissions and session policy
    accept(claims)
~~~

This pseudocode serves only to clarify decision logic. In production, use a maintained JWT/JOSE library; configure explicit issuer, audience, algorithms, key resolver, and caching policies. Never implement signature primitives manually.

## 17. Practical Scenarios and Handling

| Scenario | Possible Cause | Proper Action |
| --- | --- | --- |
| JWT carries new `kid` missing from cache | Issuer just rotated keys. | Refresh trusted JWKS within rate limits; reject if still missing. |
| JWT carries `kid` still missing after refresh | Forged token, wrong issuer, or publisher out of sync. | Reject and log event; do not try other keys. |
| JWKS has two keys with identical `kid` | Ambiguous publisher configuration. | Reject ambiguous candidates and alert publisher. |
| JWT lacks `kid`, JWKS has multiple keys | Cannot uniquely identify the key. | Accept only if policy narrows down to a single candidate; otherwise reject. |
| `alg` is `HS256`, JWK is RSA | Key type mismatch or confusion attempt. | Reject per allowlist and key-type constraints. |
| JWK has `use="enc"` | Key intended for encryption. | Do not use for JWS verification. |
| JWK has `key_ops=["sign"]` | Metadata does not permit verification. | Do not use as a verification key. |
| JWKS endpoint temporarily fails, key is cached | Network or publisher outage. | Use stale cache strictly within policy limits if unrevoked. |
| JWKS endpoint temporarily fails, new `kid` unknown | No trusted public key to verify with. | Reject token; never skip signature verification. |
| Compromised key remains in cache | Cache has not received revocation update. | Trigger denylist/emergency revocation and untrust the key. |
| JWT has `jku` pointing to internal address | Potential SSRF or rogue key source. | Never fetch arbitrary header URLs; use trusted endpoints only. |
| Two issuers share the same `kid` | `kid` is scoped only to a key set. | Look up and cache per issuer, never globally by `kid`. |

## 18. Common Design Mistakes

### Looking Up `kid` Without Checking the Issuer

This allows a same-named key from another issuer to be chosen mistakenly. Always resolve the issuer and JWKS source first, then look up `kid`.

### Trusting `alg` from the JWT

This enables attackers to switch algorithms or exploit confusion between symmetric and asymmetric keys. Always enforce an allowlist from trusted configuration.

### Directly Fetching `jku`/`x5u`

This causes SSRF, connects to attacker-controlled key sources, or bypasses network boundaries. Use only configured/allowlisted endpoints.

### Trying Every Key When Key Lookup Fails

This wastes CPU, produces ambiguous behavior, and widens DoS exposure. Select keys deterministically and require a unique candidate.

### Not Refreshing Caches on Rotation

This causes valid new tokens to be rejected even after the issuer publishes the new key. Implement pre-publishing, bounded TTLs, and controlled refreshes.

### Caching Indefinitely

This causes verifiers to continue trusting retired or compromised keys. Bound TTL/staleness and support emergency revocation.

### Mixing Public and Private Keys in Public JWKS

This leaks private keys or symmetric secrets. Validate publication schemas and export strictly public material.

### Verifying Signature While Ignoring Claims

This lets tokens from the wrong issuer/audience or expired tokens be accepted. Always validate claims and token profiles post-verification.

## 19. JWKS Verifier Implementation Checklist

**Trust source**

- [ ] Issuer is present in the trusted configuration list.
- [ ] JWKS URI is obtained from configuration or authenticated metadata.
- [ ] HTTPS, redirects, DNS, timeouts, and response sizes are controlled.
- [ ] Arbitrary `jku`/`x5u` URLs from JWTs are never fetched.

**Key selection**

- [ ] `kid` matches strictly within the right issuer's JWKS.
- [ ] No multiple candidates satisfy the same criteria.
- [ ] Missing `kid` is governed by deterministic policy; never picks the first key arbitrarily.
- [ ] `kty`, curve, key parameters, `use`, `key_ops`, and `alg` match policy.
- [ ] Key is unrevoked and belongs to the right token profile.

**Token verification**

- [ ] `alg` is allowlisted; `none` is rejected in signed-token profiles.
- [ ] No fallback to other algorithms/keys when verification fails.
- [ ] Signature is verified over the original signing input via a trusted JOSE library.
- [ ] `iss`, `aud`, `exp`, `nbf`, token type, and business permissions are checked.

**Operations**

- [ ] Cache enforces TTL, staleness limits, and supports conditional requests.
- [ ] Unknown-`kid` refresh enforces rate limits, coalescing, and backoff.
- [ ] Rotation includes pre-publishing and a clear old-key retention window.
- [ ] Emergency revocation path and `kid` blocking operate even before caches expire.
- [ ] Logs capture issuer/`kid`/rejection reason appropriately without private keys or sensitive tokens.

## 20. Reference Standards

- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWK, JWKS, and contextual key selection.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): protected header, JWS signing input, and signatures.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): JOSE algorithms and relationships with key types.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT structure and claims.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): JWT verification rules, algorithm confusion, and token substitution.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): authorization server metadata, including key endpoint advertisement in OAuth.
- [OpenID Connect Discovery 1.0](https://openid.net/specs/openid-connect-discovery-1_0.html): issuer and metadata discovery in OpenID Connect.

**Remember:** identify the trusted issuer first; retrieve the JWKS from the issuer-bound source; select exactly one JWK using `kid` and compatible metadata; enforce the algorithm allowlist; verify the signature; and finally check claims and token profile. Caching, rotation, and revocation must all be engineered as part of that same trust model.
