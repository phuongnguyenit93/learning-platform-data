# Key Rotation with a Transition Window Between Old and New Keys

## 1. Why Is a Transition Window Needed During Key Rotation?

**Key rotation** is the controlled, planned replacement of an active key with a new key. For JWT and JOSE, changing keys requires coordination across the token issuer, verifiers or decryptors, key distribution services, and JWKS caches across multiple systems.

If keys are switched abruptly, two failure modes can occur:

- The issuer already signs tokens with the new key while recipients do not yet have the new public key to verify them.
- The issuer stops using the old key and removes the old public key too early while unexpired tokens signed by that key remain in circulation.

Therefore, routine key rotation requires a **transition window (overlap period)**. During this window, the system publishes both old and new keys; the issuer begins signing with the new key while recipients can still verify tokens signed with the old key.

For an asymmetric signing key pair:

- The old private key stops signing new tokens at cutover time.
- The old public key remains published to verify unexpired old tokens.
- The new public key is published before signing begins with the new private key.
- Only after all valid tokens using the old key have expired per policy is the old public key removed from the JWKS.

**The overlap period is not an excuse to keep signing arbitrarily with both keys.** It is the period during which verifiers continue accepting tokens previously signed with the old key while new tokens are issued using the new key.

## 2. Key States in the Rotation Lifecycle

A signing key's lifecycle can be modeled as follows:

| State | Issuer | Verifier | Public JWKS |
| --- | --- | --- | --- |
| **Prepared** | Not yet signing tokens with new key | Does not yet need to verify new tokens | Not yet published or in staging |
| **Published / Pre-active** | Not yet using new private key to sign | Can already fetch new public key | New key published alongside old key |
| **Active for signing** | Uses new key to sign new tokens | Verifies tokens with both new and old keys | Retains both keys |
| **Verify-only** | Does not sign new tokens with old key | Continues verifying old tokens | Retains old public key if still needed for verification |
| **Retired** | Old key disabled for issuance | No longer needs old key for valid data | Old key removed from JWKS |
| **Revoked / Compromised** | Immediately halted | Rejects data relying on compromised key per incident response | Removed or flagged revoked, alongside cache handling |

These states describe intended usage. A key can transition from **active for signing** to **verify-only** without being deleted immediately from the system. Stopping signing and stopping verification are two distinct milestones.

Do not rely on a single status field in place of real enforcement policy. Separately govern whether a key is permitted to sign, verify, encrypt, or decrypt.

## 3. Planned JWS Signing Key Rotation Workflow

Suppose the issuing service signs JWTs with key pair **K1** and prepares to transition to key pair **K2**. The public JWKS holds the corresponding verification keys.

~~~mermaid
flowchart TD
    A["Currently signing with K1"] --> B["Generate K2 and validate key"]
    B --> C["Publish public K2 alongside public K1"]
    C --> D["Wait for distribution and JWKS caches to update"]
    D --> E["Switch issuer to sign with K2"]
    E --> F["Keep public K1 to verify old tokens"]
    F --> G["Wait for K1 tokens and leeway to expire"]
    G --> H["Remove public K1 from JWKS"]
    H --> I["Retire K1"]
~~~

### Phase 1 — Prepare the New Key

- Generate K2 using an appropriate key management system, such as an HSM or KMS.
- Verify algorithm, key length, intended usage, and access permissions.
- Assign a new, unique KEY ID (KID) within the issuer's key set.
- Protect private key K2 and grant signing permissions solely to required components.

The new key must comply with both issuer and verifier algorithm policies. Do not silently change algorithms at the same time as rotating keys without a dedicated compatibility plan.

### Phase 2 — Pre-Publish the New Public Key Before Use

Publish K2's public JWK in the JWKS while keeping K1's public JWK present:

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "signing-k1",
      "use": "sig",
      "alg": "RS256",
      "n": "public-modulus-for-k1",
      "e": "AQAB"
    },
    {
      "kty": "RSA",
      "kid": "signing-k2",
      "use": "sig",
      "alg": "RS256",
      "n": "public-modulus-for-k2",
      "e": "AQAB"
    }
  ]
}
~~~

This is a structural example; modulus values are placeholders, not usable keys.

Recipients need an opportunity to fetch the updated JWKS before the issuer begins emitting tokens carrying KID K2. If signing with K2 starts immediately upon updating the origin JWKS, verifiers holding stale caches may not recognize K2 yet and reject valid tokens.

### Phase 3 — Wait for Distribution and Cache Updates

Waiting time depends on:

- JWKS `Cache-Control max-age` or equivalent caching policy.
- Configuration propagation time to CDNs, proxies, and deployment regions.
- How often verifiers refresh JWKS.
- How verifiers handle `ETag`, `Last-Modified`, or unchanged responses.
- Verifiers that ignore cache headers or load keys only at startup.

Confirm that K2 appears in the JWKS visible from critical regions and verifier groups. If any verifier does not refresh keys automatically, plan an appropriate update or restart before issuing tokens with K2.

### Phase 4 — Cut Over to Signing with the New Key

Once public key K2 is sufficiently distributed:

- Switch the issuer to sign new tokens using private key K2.
- Record KID K2 in the JWS protected header.
- Keep K1 in the JWKS to verify tokens signed before cutover.
- Monitor verification errors, token counts per KID, and JWKS refresh health.

From cutover onward, K1 must be in **verify-only** state. Do not keep signing new tokens with K1 simply because its public key remains in the JWKS.

### Phase 5 — End Overlap and Remove the Old Key

Once all valid tokens signed with K1 have expired per policy, remove public key K1 from the JWKS. Complete retirement of the old key according to retention, auditing, and secrets management policies.

Do not remove the old key merely because the issuer switched to K2. Account for unexpired old tokens, clock skew, and in-flight request processing time.

## 4. Calculating When It Is Safe to Remove the Old Public Key

The old-key removal milestone must be based on the **latest expiration time of tokens signed with the old key**, not merely the rotation date.

If the system enforces a maximum token lifetime, estimate:

~~~text
oldKeyRemovalTime >=
    lastOldTokenIssuedAt
    + maximumTokenLifetime
    + acceptedClockSkew
    + operationalSafetyMargin
~~~

Where:

- **lastOldTokenIssuedAt:** the latest time the issuer could still issue a token using K1.
- **maximumTokenLifetime:** the maximum lifetime permitted for K1 tokens by profile.
- **acceptedClockSkew:** clock tolerance accepted by verifiers when checking `exp`.
- **operationalSafetyMargin:** buffer for processing latency, in-flight requests, or assessed operational variance.

If the actual maximum `exp` of all issued K1 tokens is known, use that timestamp instead of computing from maximum lifetime:

~~~text
oldKeyRemovalTime >=
    maximumExpirationOfK1Tokens
    + acceptedClockSkew
    + operationalSafetyMargin
~~~

### Overlap Calculation Example

Suppose:

- The last old token was issued at **12:00**.
- The profile caps access token lifetime at **15 minutes**.
- Verifiers permit **60 seconds** of clock skew.
- Operations selects a **2-minute** safety margin.

Then:

~~~text
12:00 + 15 minutes + 1 minute + 2 minutes = 12:18
~~~

Under these assumptions, public K1 should not be removed before **12:18**. This timestamp is illustrative; real systems must use their own token limits, clock skew, and processing bounds.

### What If Tokens Have No Maximum Lifetime?

If K1 tokens can omit `exp` or the issuer allows unbounded lifetimes, a finite safe overlap cannot be calculated from cutover time alone.

Address this through token policy, such as:

- Requiring `exp` on access tokens.
- Capping maximum token lifetime per profile.
- Using revocation or state checks where necessary.
- Setting a hard cutoff date to stop accepting old tokens and rolling out that policy consistently across all verifiers.

Never retain old keys indefinitely merely because token lifetimes were left unbounded.

## 5. Role of the JWKS Cache During the Transition Window

**JWKS (JSON Web Key Set)** is the published set of JWKs used by recipients to locate verification keys. During rotation, JWKS caches directly determine when a new key can take effect and when an old key can be removed.

### What Can Fail If Cache TTL Is Too Long?

If verifiers fetch the JWKS just before K2 is published and cache it for too long, new tokens carrying KID K2 may be rejected because verifiers have not learned the new key yet.

### What Can Fail If Cache TTL Is Too Short?

Overly short cache TTLs increase request volume to the JWKS endpoint, adding unnecessary load on the issuer, CDN, and network. With many verifiers, synchronized refreshes can cause load spikes.

### Operational Rules to Follow

- Pre-publish the new key before starting to sign with it.
- Configure cache lifetimes balancing rotation cadence and incident-response agility.
- Use `ETag` or version checks to avoid redundant payload transfers.
- Support JWKS refreshes on unknown KID, governed by rate limits and request coalescing.
- Never allow every token with a random KID to trigger a fresh JWKS fetch; that can be abused for DoS.
- Handle JWKS endpoint errors via explicit policy; never fall back to trusting keys supplied by the token.
- Monitor JWKS versions, last successful update times, and the count of verifiers holding stale data.

A verifier may refresh the JWKS upon encountering an unknown KID, but must query **only the configured trusted JWKS source**. Never use `jku`, `x5u`, or arbitrary URLs from tokens unless explicitly permitted by profile with an origin-verification mechanism.

### Stale Caches and Key Removal

When K1 is removed from the JWKS, a verifier may still hold a cached copy containing K1 until its cache expires or refreshes. For routine rotation, factor this into cache design and token lifetimes. For a compromised key, stronger controls are needed—active cache invalidation/refresh or a KID denylist—because waiting for caches to expire takes too long.

## 6. How KID Guides Key Selection During Overlap

In a JOSE Header, the KEY ID (`kid`) helps the recipient pick a candidate key from its trusted key set.

Example:

~~~json
{
  "alg": "RS256",
  "typ": "JWT",
  "kid": "signing-k2"
}
~~~

During overlap, the JWKS contains both K1 and K2. The verifier reads KID to locate the matching JWK, then still verifies:

- The key belongs to the right issuer or trust domain.
- The key matches the algorithm configured for the endpoint.
- Key type and intended usage are right—for example, an RSA key used for signature verification.
- JWK attributes such as `use`, `key_ops`, and `alg` when used by the profile.
- The signature is genuinely valid over the original Signing Input.

KID is neither cryptographic proof nor a secret. Any token sender can write an arbitrary KID into a header. Therefore:

- Never use KID as a file path or URL.
- Never query an unbounded keystore using a token-controlled value.
- Never reuse an old KID for a new key while old tokens or caches remain active.
- If a KID is missing, execute rate-limited refresh per policy and reject if still absent.

Assigning a unique KID per key version prevents verifiers from selecting the wrong key during transitions.

## 7. Managing Private and Public Keys During Rotation

With asymmetric signatures, the two key halves have distinct operational lifecycles:

| Stage | Old Private Key K1 | Old Public Key K1 | New Private Key K2 | New Public Key K2 |
| --- | --- | --- | --- | --- |
| Before rotation | Signs tokens | Verifies tokens | Prepared, not signing | Not yet published |
| Pre-publish K2 | Still signs old tokens | Verifies old tokens | Not signing | Published |
| After cutover | Stops signing | Verifies old tokens | Signs new tokens | Verifies new tokens |
| During overlap | Must not be used to sign | Continues verifying old tokens | Actively signing | Actively verifying |
| After overlap | Retired/disabled and handled per retention | Removed from JWKS | Continues signing | Continues verifying |

Private key K1 does not need to stay provisioned to the issuer just because public K1 is still needed for verification. Signing permissions can be disabled while retaining controlled archival storage if permitted by audit or recovery policy.

**Never place private keys in a public JWKS.** A public RSA JWK contains only public components; EC or OKP publish only their corresponding public components. A JWK containing a symmetric key with field `k` is a secret and must never be published on a public JWKS endpoint.

## 8. Does Key Rotation for JWE Differ from JWS?

Yes. JWS uses a signing key for issuance and a verification key for signature checks. For JWE, distinguish keys used to encrypt or establish the CEK from keys used to decrypt.

### JWE Recipient Key Rotation

Suppose senders encrypt to a recipient's public key:

1. The recipient generates a new key pair K2.
2. Publishes public K2 in the JWKS alongside public K1.
3. Senders fetch or update their key list and begin encrypting new messages to K2.
4. The recipient retains private K1 to decrypt older JWEs still needing processing.
5. Only after message lifetimes, retry windows, and allowed retention windows expire is private K1 retired.

With JWE, the recipient may need to keep the **old private key to decrypt data encrypted before cutover**. This lifecycle differs from a JWS signing private key, which can stop signing immediately at cutover while the old public key continues verifying.

### When to Remove the Old Public Key from a JWE JWKS

If senders rely on a JWKS to select encryption public keys, public K1 should be removed or marked deprecated for new encryption once all senders have moved to K2. However, keeping or removing public K1 for senders depends on key-distribution contracts and whether senders still hold stale caches.

The recipient must still keep private K1 for as long as older ciphertexts require decryption, even after public K1 is no longer advertised for new encryption.

### Compromised JWE Keys

If decryption private key K1 leaks, an attacker can decrypt any previously captured ciphertexts encrypted to K1. Rotating keys protects only new data encrypted after senders switch to K2; it cannot restore confidentiality to previously captured ciphertexts.

Assess halting receipt of K1 ciphertexts, re-encrypting stored data under a new key, revoking keys, and handling potentially exposed data. Retaining compromised private K1 to decrypt legacy data must be weighed against the ongoing risk of holding a compromised key.

## 9. Does HMAC Key Rotation Differ?

With symmetric algorithms such as HS256, issuer and verifier share **the same secret**. This secret cannot be published in a public JWKS.

HMAC rotation typically requires coordination across all issuers and verifiers:

1. Generate a new secret K2 in the secrets vault.
2. Securely distribute K2 to all verifiers before the issuer uses it.
3. Configure verifiers to accept both K1 and K2 during the overlap window.
4. Switch the issuer to sign new tokens with K2 and set KID K2.
5. Continue verifying unexpired K1 tokens using K1.
6. After K1 tokens expire per policy, remove K1 from all issuers/verifiers and complete retirement.

Because every holder of an HMAC secret can forge valid MACs, HS256 has a different trust scope from asymmetric signatures. Restrict which components hold the secret and never expose it on a public JWKS endpoint.

## 10. Scheduled Rotation vs. Emergency Rotation on Compromise

These two situations require distinct workflows.

### Scheduled Rotation

The goal is zero-downtime transition:

- Pre-publish the new key.
- Wait for distribution and cache updates.
- Cut over issuance to the new key.
- Retain the old key to verify or decrypt still-valid data.
- Remove the old key after the acceptance window expires.

Here, overlap preserves continuity for valid tokens issued prior to cutover.

### Emergency Rotation Due to Compromise

If signing private key K1 leaks, never keep K1 in verify-only mode just to preserve overlap like a scheduled rotation. An attacker can mint fresh tokens with valid signatures using the leaked key.

Response steps to consider:

1. Immediately halt signing with K1 and revoke access to the compromised private key.
2. Generate K2 and switch the issuer to sign with K2 via emergency procedures.
3. Remove K1 from the JWKS or mark it revoked using a mechanism every verifier actively checks.
4. Actively refresh JWKS caches, push invalidation signals, or update KID denylists at verifiers.
5. Reject tokens signed with K1—even if `exp` has not passed—if incident policy deems trust lost.
6. Assess tokens and data issued during the potential exposure window; consider requiring re-authentication or revoking sessions.
7. Audit logs, key access scope, and root cause of compromise; preserve forensic evidence.

Merely deleting K1 from the JWKS is insufficient if verifiers keep stale caches and continue accepting K1 signatures. In a compromise, you need a revocation mechanism independent of normal caches or a guaranteed immediate verifier update path.

Furthermore, a valid K1 signature cannot distinguish a legitimate issuer token from an attacker's forged token created after stealing the private key. When a signing key leaks, all tokens validated by that key during the exposure window are suspect.

## 11. Timeline Example for Zero-Downtime Rotation

Suppose a system uses JWS RS256 with a maximum 5-minute JWKS cache and a maximum 15-minute access token lifetime.

~~~text
11:50       Publish public K2 in JWKS; public K1 remains.
11:50-11:56 Wait for caches and verifiers to update; verify K2 visibility.
12:00       Issuer switches to sign new tokens with private K2.
12:00+      Verifiers verify K2 tokens with public K2 and older tokens with public K1.
12:15       Last K1 token may expire per max lifetime (assuming last issued at 12:00).
12:16       Add 60 seconds clock skew.
12:18       Add 2 minutes safety margin; consider removing public K1 if no in-flight requests remain.
~~~

These milestones illustrate the calculation. Pre-publish wait times and key-removal timestamps must reflect actual caches, `exp` limits, clock skew, in-flight requests, and each verifier's policy.

## 12. Monitoring and Testing During Overlap

During transition, maintain visibility into both old and new keys.

### Metrics to Monitor

- Token issuance counts by KID.
- Verification success/failure counts by KID.
- Count of verifiers that have fetched the JWKS version containing the new key.
- JWKS refresh frequency and endpoint connection errors.
- Unknown KID counts and triggered refresh counts.
- Unexpired tokens signed with the old key, if the issuer can safely track statistics.
- Requests still requiring decryption with an old JWE key.

Never log raw tokens or private keys. KID, issuer, error codes, and timestamps are normally sufficient to diagnose rotation when logged under log-protection policies.

### Testing Before and After Cutover

| Scenario | Expected Outcome |
| --- | --- |
| Pre-cutover K1 token, unexpired | Verified successfully during overlap |
| Post-cutover K2 token | Verified successfully after verifiers receive K2 |
| Verifier has stale JWKS cache and sees K2 | Refreshes trusted JWKS within limits, then verifies |
| Token with nonexistent KID | Controlled refresh, then rejected |
| Expired K1 token | Rejected even though public K1 remains in JWKS |
| K1 removed after overlap | No valid tokens still require K1 |
| Token signed with K1 after K1 compromise | Rejected per emergency revocation policy |
| Old JWE within retention window | Decrypted with old private key if unrevoked and allowed by policy |
| New JWE after cutover | Decrypted with new private key |

## 13. Common Mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Signing with the new key before publishing the public key | Verifiers with stale caches cannot find the new KID | Pre-publish and wait for propagation |
| Deleting the old public key immediately upon issuer cutover | Unexpired old tokens are rejected | Retain old public key through the acceptance window |
| Continuing to sign with the old private key during overlap unnecessarily | Extends dependency on the old key | Switch the issuer fully to the new key at cutover |
| Allowing unbounded token lifetimes | Impossible to compute a safe old-key removal time | Mandate `exp` and cap maximum lifetimes |
| Ignoring JWKS caches | Some verifiers remain on old key sets | Establish cache/refresh policy and test multi-region |
| Fetching keys from URLs inside tokens | Attackers can control the key source | Use trusted configured issuer/JWKS URIs |
| Reusing an old KID for a new key | Stale caches map the KID to the wrong key | Assign a new, unique, non-reused KID |
| Putting private or symmetric keys in public JWKS | Leaks signing/decryption secrets | Publish strictly public JWKs; keep secrets in vaults |
| Retaining a compromised key to preserve overlap | Forged tokens continue to be accepted | Revoke the key and force verifiers to reject the leaked KID |
| Removing a JWE private key too early | Cannot decrypt older ciphertexts still needing processing | Retain private keys through the policy retention window |
| Retaining a compromised JWE private key too long | Extends exposure of captured historical ciphertexts | Handle incident, consider revocation and re-encryption |

## 14. Rotation Implementation Checklist

**Before cutover**

- [ ] Identify rotation reason and key role: JWS signing, JWE recipient, or HMAC.
- [ ] Generate the new key and verify algorithm, intended usage, and access controls.
- [ ] Assign a new KID that does not collide with active or overlapping keys.
- [ ] Pre-publish the new public key before use; exclude private/symmetric secrets from public JWKS.
- [ ] Verify JWKS across critical regions, CDNs, and verifier groups.
- [ ] Confirm caching, refresh, ETag, and unknown-KID policies.

**During overlap**

- [ ] Switch the issuer to the new key at a recorded cutover timestamp.
- [ ] Stop signing with the old private key.
- [ ] Retain the old public key to verify unexpired old tokens.
- [ ] Monitor tokens by KID, verification errors, and JWKS cache state.
- [ ] Retain the old JWE private key if valid ciphertexts still need decryption.
- [ ] Never relax checks for issuer, audience, `exp`, algorithm, or key type.

**Completing rotation**

- [ ] Compute latest old-token expiration plus clock skew and safety margin.
- [ ] Confirm no valid requests still rely on the old key.
- [ ] Remove the old public signing key from JWKS or remove the old encryption key from new-encryption lists.
- [ ] Retire/disable the old key and handle retention or destruction per policy.
- [ ] Confirm all verifiers have updated and no longer depend on the old key.

**Remember:** Safe rotation requires pre-publishing the new key before use, switching the issuer to the new key, keeping the old key just long enough to process unexpired data, and retiring it once no longer needed. For JWS, the old public key continues verifying old tokens after the private key stops signing. For JWE, the old private key may still be needed to decrypt older ciphertexts. Scheduled rotation uses overlap to maintain continuity; compromise rotation must revoke trust immediately and force verifiers to reject the leaked key, even for unexpired tokens.

### Reference Standards

- **RFC 7517 — JSON Web Key (JWK):** key representation, JWK Set, and `kid`, `use`, `key_ops` attributes.
- **RFC 7515 — JSON Web Signature (JWS):** JWS signatures, protected header, and key verification.
- **RFC 7516 — JSON Web Encryption (JWE):** JWE key management, encryption, and decryption.
- **RFC 7518 — JSON Web Algorithms (JWA):** algorithms for signatures, MACs, key management, and content encryption.
- **RFC 8725 — JSON Web Token Best Current Practices:** algorithm policy, trusted keys, and secure JWT verification.
- **RFC 9111 — HTTP Caching:** HTTP caching behavior relevant to JWKS distribution.
