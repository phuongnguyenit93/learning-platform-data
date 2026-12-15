# Signing Key Revocation and Blast Radius

## 1. Why Can Revoking a Signing Key Invalidate Many JWTs?

A JSON Web Token (JWT) protected by a JSON Web Signature (JWS) carries a signature created using a signing key. Resource servers use the corresponding key to verify the signature. If a signing key is no longer trusted, every token relying on that key may have to be rejected, including tokens that were legitimately issued earlier.

This is a broad-scale revocation mechanism: **revoking trust in a signing key to prevent acceptance of tokens signed with it**. This approach is especially critical when a private key is leaked, used without authorization, or the issuer cannot accurately identify which forged tokens were minted.

However, JWT has no universal key-revocation field or command across all systems. Whether a resource server stops trusting a key depends on how it retrieves keys, caches keys, updates configuration, and enforces verification policy. Removing a key from a JWKS is a distribution signal; it does not guarantee every verifier immediately purges its cached copy of the key.

Three actions must be distinguished:

- **Key rotation:** replacing the current key with a new key on a planned schedule, usually with an overlap period where both keys are accepted.
- **Key revocation:** declaring a key untrusted and rejecting tokens relying on that key.
- **Token/session revocation:** invalidating one token, one session, or a group of tokens by their identifiers/relationships while the signing key itself can continue to be used.

**Key revocation has a broad blast radius scoped to the key; token or session revocation can target much more precisely.** Choose the measure based on incident type, confidence regarding which key was affected, and required revocation latency.

## 2. How Do Signing Keys, `kid`, and JWKS Relate?

### 2.1. Signing Keys and Verification Keys

With asymmetric signatures such as RSA or ECDSA:

- The issuer holds the private key to sign JWTs.
- Resource servers use the corresponding public key to verify.
- Knowing the public key does not allow a resource server to produce valid signatures.

With HMAC:

- The issuer and all verifiers share a single secret.
- Any component holding that secret can produce valid signatures.
- Revoking the secret requires removing or rotating it across every component that uses it.

This difference directly affects incident blast radius. With asymmetric keys, signing capability is isolated to the issuer while public keys are distributed to many verifiers. With HMAC, every verifier also possesses signing capability, so sharing the secret widely increases the number of components capable of forging tokens.

### 2.2. `kid` Is a Key Identifier

The JOSE header may contain `kid` (Key ID) so the verifier selects the corresponding key from a configured or published key set:

~~~json
{
  "alg": "RS256",
  "kid": "signing-key-2026-02",
  "typ": "JWT"
}
~~~

**`kid` is neither proof of key trustworthiness nor a revocation mechanism on its own.** It merely locates a key. Verifiers must look up `kid` within the key set bound to a trusted issuer, and verify that algorithm, key type, and key usage match expectations.

Never fetch keys from arbitrary URLs inside a token such as `jku` or `x5u`. Never use `kid` directly as a file path, database query fragment, or URL. Never reuse the same `kid` for two distinct keys within the same issuer scope while tokens from both keys may still be accepted.

If a token omits `kid`, a verifier can only process it if the profile and configuration define an unambiguous key-selection rule. Never iterate over every key across every issuer and accept whichever verifies successfully.

### 2.3. JWKS Is a Published Public Key Set

Issuers can publish verification keys via a JWKS (JSON Web Key Set). A JWK typically includes attributes such as `kty`, `kid`, `use`, `key_ops`, `alg`, and key parameters.

Verifiers typically fetch the JWKS from an endpoint configured in the issuer's trusted metadata and cache it for some period. Consequently, deleting a key from the JWKS does not automatically evict cached copies immediately.

Nor is a JWKS a standard revocation list automatically enforced by all verifiers. It is a key-distribution mechanism. Systems must specify cache refresh rules, handling of unpublished `kid` values, and emergency signaling when a key is compromised.

## 3. Blast Radius When Revoking a Key

### 3.1. Which Tokens May Be Affected

When a key is revoked, the set of affected tokens is typically determined by the combination of:

- Issuer that issued the tokens.
- Key ID `kid` and signing algorithm.
- Token type/profile signed with that key.
- Audiences/resources targeted by those tokens.
- Issuance timing and policy.

If the same key signs multiple token types or multiple audiences, revoking the key impacts all of them. Sharing one key across access tokens, ID Tokens, client assertions, and internal tokens can create a larger blast radius than expected.

`kid` is meaningful only within its corresponding issuer/key set scope. Two independent issuers may use identical `kid` strings; never revoke or trust a key based solely on `kid` without issuer context.

### 3.2. Blast Radius Example

Suppose an issuer uses the same key `signing-key-A` to sign:

| Token group | Audience | Maximum lifetime |
| --- | --- | --- |
| Orders access token | `https://api.orders.example.org` | 10 minutes |
| Payments access token | `https://api.payments.example.org` | 5 minutes |
| ID Token | `web-client-123` | 15 minutes |

If key A is compromised, removing it only from the Orders API configuration is insufficient if the Payments API and OIDC client still trust it. An attacker can mint forged tokens for those other audiences that verifiers will still accept.

Conversely, using separate keys per issuer, token type, or audience group narrows the blast radius. Key separation must balance containment benefits against operational key-management and rotation complexity.

### 3.3. Key Revocation Can Invalidate Legitimate Tokens Too

When a key is compromised, verifiers generally cannot reliably distinguish a legitimate issuer-signed token from an attacker-forged token solely by verifying the signature of the same key. Both carry mathematically valid signatures.

Therefore, the safe default is rejecting all tokens signed by the compromised key—even tokens issued prior to discovery—unless the system possesses trustworthy independent evidence to classify them.

Do not rely solely on `iat` to preserve older tokens during a key-leak incident. An attacker holding the private key can backdate `iat` in forged tokens. Issuer issuance logs can aid investigation, but retain tokens only if an independent mechanism verifies the token was genuinely issued.

## 4. Planned Rotation vs. Emergency Revocation

| Criterion | Planned rotation | Emergency revocation |
| --- | --- | --- |
| Reason | Scheduled, key age limit, policy change, or proactive hygiene | Key leaked, suspected abuse, or trust boundary violation |
| Goal | Transition to a new key without disruption | Stop trusting the old key as fast as possible |
| Old key | Usually continues verifying old tokens until expiration | Rejected under emergency policy |
| Overlap phase | Intentional and time-bounded | Typically shortened or eliminated |
| JWKS cache | Can wait out TTL/overlap | Requires emergency invalidation and denylist |
| User impact | Usually unnoticeable | May force re-login / re-issuance |

Never use a normal rotation workflow for a key confirmed to be compromised. Keeping the old key in the JWKS just so older tokens keep working allows verifiers to keep accepting attacker-forged signatures.

## 5. Planned Key Rotation Workflow

For an uncompromised key, the goal is a coordinated transition between issuer and verifiers:

1. **Generate the new key:** create a key pair in KMS/HSM or appropriate key protection boundary; assign a new `kid` and never reuse old IDs.
2. **Publish the new verification key:** add the public key to the JWKS or trusted distribution mechanism before the issuer starts signing with it.
3. **Wait for verifiers to update:** let resource servers fetch/update the new key; verify cache propagation across all environments.
4. **Switch the issuer to sign with the new key:** issue new tokens bearing the new `kid`.
5. **Keep the old public key during overlap:** continue verifying tokens signed by the old key until maximum token expiration plus required clock skew and cache windows elapse.
6. **Unpublish the old key:** only after no valid tokens remain needing verification under that key.
7. **Destroy or archive the old private key:** per retention and audit policies; ensure the old private key can never sign again.

Example:

~~~text
Time T0: JWKS publishes K1
Time T1: JWKS publishes K1 + K2
Time T2: Issuer begins signing new tokens with K2
Time T3: Final K1 token expires + clock skew
Time T4: Remove K1 from JWKS and end overlap
~~~

The overlap period must reflect actual token lifetimes, clock skew, caches, and configuration rollout timing. Do not hardcode one fixed overlap duration for every system.

## 6. Emergency Revocation When a Key Is Compromised

When credible evidence or suspicion exists that a private key has leaked, prioritize containment and blast-radius scoping.

### 6.1. Response Steps

1. **Confirm key scope:** identify issuer, `kid`, algorithm, key type, intended usage, and all systems trusting the key.
2. **Stop signing with the key:** disable signing permissions or remove the private key from the signing service/KMS/HSM per incident procedures.
3. **Mark the key untrusted:** add `kid` to an emergency denylist at verifiers or update trust configuration. Do not rely solely on removing the key from JWKS.
4. **Distribute the revocation signal:** refresh JWKS/caches, push emergency config updates, and confirm resource servers apply the new policy.
5. **Generate and publish a replacement key:** only after securing the signing environment and confirming the new key is not exposed via the same vector.
6. **Switch the issuer to the new key:** verify new tokens carry the new `kid` and verifiers accept it cleanly.
7. **Invalidate affected tokens/sessions:** apply introspection, session revocation, denylists, or forced re-issuance per incident severity.
8. **Investigate and audit:** review suspected exposure duration, signing logs, issued tokens, anomalous requests, and accepted actions.

### 6.2. Why Removing the Key From JWKS Is Not Enough

A verifier may hold the old public key in cache and continue verifying tokens with it until cache TTL expires. Some systems only fetch JWKS at startup or upon encountering an unknown `kid`. Without invalidation, removing a key on the JWKS host may have no immediate effect.

For emergencies, establish a key-rejection signal independent of JWKS caching, such as:

- A distributed denylist of revoked `issuer + kid` pairs pushed to verifiers.
- Emergency denylist configuration taking precedence over key caches.
- Push-based invalidation or acknowledged refresh mechanisms.
- Gateway/resource server policies rejecting the compromised `kid` before signature verification.

Denylists must be protected, audited, and synchronized. Never let a token pick its own issuer or endpoint to influence trusted key sets.

### 6.3. Actual Revocation Propagation Time

The time from revocation decision until every verifier rejects affected tokens depends on:

- JWKS cache TTL.
- Refresh behavior on unknown `kid`.
- Configuration and invalidation distribution speed.
- Number of resource servers, regions, gateways, and client apps.
- Fallback behavior when the config service or JWKS endpoint is temporarily unreachable.

If revocation within seconds is required, simply setting a low JWKS cache TTL may not suffice. Measure propagation latency and test emergency revocation end-to-end.

## 7. HMAC Secrets and Asymmetric Keys Have Different Revocation Scopes

### 7.1. HMAC Secrets

With HS256/HS384/HS512, issuer and verifiers share the same secret. If the secret leaks at any verifier, an attacker can forge tokens with valid signatures accepted by all systems sharing that secret.

When revoking an HMAC secret:

- Every verifier using the old secret must stop accepting it.
- The issuer must switch to a new secret.
- Audit every copy of the secret across configs, environment variables, secret stores, backups, and deployment pipelines.
- If multiple issuers/services share the secret, evaluate the entire shared scope.

HMAC may suit a small trust boundary, but sharing a secret across many resource servers multiplies where tokens can be forged. Never rotate the secret only at the issuer and assume old verifiers automatically stop trusting it.

### 7.2. Asymmetric Signatures

With RS256, PS256, ES256, or other asymmetric algorithms:

- The signing private key stays at the issuer or authorized signing service.
- Verifiers only need the public key.
- If the private key is compromised, remove the public key from trusted key sets and distribute a rejection directive for that `kid`.
- Old public keys may linger in caches, so emergency denylists/invalidation remain necessary.

Asymmetric signing limits who can create signatures to the issuer, but does not by itself solve distributing revocations to every verifier.

### 7.3. Do Not Confuse Signing Keys With Encryption Keys

If the system uses JWE or Nested JWTs, manage separately:

- JWS signing keys: protect integrity and signing origin.
- JWE encryption keys: protect confidentiality and decryption capability.

Revoking a signing key causes verifiers to reject JWS tokens signed with it. Revoking a decryption key can render older JWEs encrypted under that key unreadable. The two operations have different scopes and operational effects; never rotate or delete both key types as if they shared the same role.

## 8. Reducing Blast Radius Through Key Design

Revocation blast radius is shaped by how keys were allocated upfront. One signing key shared across all token types and APIs creates a huge blast radius.

Consider separating keys by:

- Issuer or environment (production, staging, development).
- Token profile (access token, ID Token, client assertion, internal token).
- Audience/resource groups with distinct trust boundaries.
- Sensitivity levels or differing revocation requirements.
- Regions or security domains when operationally justified.

You do not need a dedicated key for every tiny API if management overhead outweighs the benefit. Choose boundaries so that if a key is compromised, you know precisely which tokens and consumers must be impacted.

Supporting controls:

- Use KMS/HSM or dedicated signing services to restrict private key access.
- Scope signing permissions by workload/client and purpose.
- Audit all key usages and key-status transitions.
- Enforce maximum key ages and rotation schedules.
- Use unique `kid` values per issuer and never reuse them.
- Isolate keys across environments; never use staging keys in production.
- Cap access token lifetimes to limit how long older tokens remain accepted.

## 9. Distinguishing Key Revocation From Token or Session Revocation

Not every revocation need requires invalidating a signing key:

| Mechanism | Scope | Best Fit | Limitations |
| --- | --- | --- | --- |
| Key revocation by `kid` | All tokens signed by that key within applicable issuer/profile | Compromised or untrusted key | Broad impact; may force many users to re-authenticate |
| JWT ID denylist (`jti`) | One specific token | Stolen or misissued token | Requires state storage/lookup and unique `jti` per issuer |
| Session revocation | One session or token group in a session | Logout, lost device, risky session | Requires binding tokens to sessions and checking state |
| Refresh token revocation/rotation | Ability to mint new access tokens from refresh token | Ending ongoing session access | Previously issued access tokens remain valid until expiry unless checked |
| Token introspection | Token status at the authorization server | Need centralized status decisions | Adds network dependency and requires caching policy |
| Shortening token lifetime | Newer tokens have shorter usage windows | Reducing impact of leaked tokens | Does not immediately revoke existing tokens |

`kid` identifies the key that signed a token; `jti` identifies the token itself. Never confuse the two, and never use a `jti` list as a substitute for rejecting a compromised signing key.

If an issuer retains full issuance logs and tokens include `jti`, it can list tokens legitimately issued by the affected key for analysis or targeted revocation. However, once a private key is leaked, an attacker can mint forged tokens with arbitrary `jti` values; a list of legitimate issued tokens cannot catch newly forged ones.

## 10. Caching, JWKS, and Missing-Key Behavior

### 10.1. Caches Require Explicit Policy

Verifiers should define:

- How long JWKS entries are cached.
- When refreshes happen: TTL expiry, unknown `kid`, invalidation signal, or config update.
- Whether stale JWKS may still be used when the endpoint fails.
- How emergency denylists are distributed and their maximum propagation SLA.
- How to confirm all instances have received the updated policy version.

For planned rotation, controlled caching reduces load on the JWKS endpoint. For key compromise, continuing to use stale keys prolongs acceptance of forged tokens. Stale-if-error policies must distinguish normal rotation from key compromise incidents.

### 10.2. Unknown `kid`

When a token presents a `kid` absent from the JWKS cache, the verifier may perform a policy-bounded JWKS refresh once to handle newly published keys. If the key is still missing, reject the token.

Never refresh unboundedly for every token carrying a random `kid`. An attacker could send flood requests with random `kid` values to DoS the JWKS endpoint. Enforce rate limits, short-term negative caching of missing keys, and concurrency caps on refreshes.

### 10.3. Revoked Key Still in Cache

Emergency denylists keyed by `issuer + kid` must be checked before accepting signatures. Even if the cache still holds the public key, the verifier must reject if the key ID is revoked.

Do not check key status only during JWKS fetches. Revocation status must be enforced on every verification decision or via a status cache with bounded, measured latency.

## 11. Identifying and Communicating Blast Radius

When a key is revoked, operations teams must inventory affected components:

| Attribute | Questions to Answer |
| --- | --- |
| Issuer | Which issuer used the key? Do multiple issuers share a secret? |
| `kid` | Which tokens carry this key ID? Are any tokens missing or colliding on ID? |
| Algorithm/key type | Which algorithm and key type are affected? |
| Token profile | Access tokens, ID Tokens, assertions, or internal tokens? |
| Audience | Which APIs, clients, or resource servers accept these tokens? |
| Lifetime | Until when could affected tokens remain valid? |
| Verifiers/caches | Which instances still cache the key or lack the denylist? |
| KMS/HSM | Where was the private key/secret used, and who had access? |
| Sessions/refresh | Which sessions or refresh tokens require additional revocation? |

Incident notices should specify `issuer + kid`, effective time, affected token groups/audiences, required verifier actions, how to confirm updates, and guidance for logged-out users. Never send private keys, HMAC secrets, or raw tokens over ordinary notification channels.

## 12. Testing Key Revocation Capability

Do not test only that the issuer stops signing with the old key. Test the full path from revocation decision down to every verifier:

| Scenario | Expected Result |
| --- | --- |
| Token signed with K1 before planned rotation | Accepted during overlap if unexpired and policy permits |
| New token signed with K2 post-rotation | Accepted once K2 is published and trusted |
| K1 token expired after overlap | Rejected by time validation |
| K1 token after emergency revocation | Rejected even though signature is mathematically valid |
| Verifier still caching K1 public key | Emergency denylist still rejects K1 token |
| One region has not received revocation config | Caught by telemetry; system-wide revocation not declared complete |
| Token with nonexistent `kid` | Bounded refresh, then rejected |
| Token with revoked `kid` | Rejected without falling back to other keys |
| Two issuers sharing same `kid` string | One issuer's revocation does not mistakenly affect the other |
| Stale HMAC secret left on one verifier | Testing detects verifier missed rotation/revocation |
| Token using algorithm mismatched with key config | Rejected |
| JWE using old encryption key | Handled under encryption-key lifecycle plan, separate from signing keys |

Measure elapsed time from issuing the revocation command until the last verifier rejects affected tokens. That is the true revocation latency—not merely when the JWKS server updated.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming removing a key from JWKS revokes immediately | Verifiers keep using cached keys | Emergency denylist and acknowledged cache invalidation |
| Keeping a compromised key so old tokens keep working | Attackers can still mint accepted tokens | Reject all tokens using the compromised key |
| Rotating the key only at the issuer | Older verifiers keep trusting the old key | Update and verify all verifiers |
| Using one key for all token types and audiences | Single key incident impacts entire system | Separate keys along appropriate trust boundaries |
| Sharing an HMAC secret across multiple APIs | Every API holding the secret can sign tokens | Limit secret scope or use asymmetric signatures |
| Treating `kid` as a revocation mechanism | No revocation state is enforced | Use denylists/trust policies keyed by issuer and `kid` |
| Trusting `iat` to preserve tokens before leak time | Attackers can backdate tokens | Reject compromised `kid` or require independent issuance proof |
| Unbounded JWKS refresh on unknown `kid` | Vulnerable to DoS against the key endpoint | Rate-limit and cap refreshes |
| Deleting decryption keys alongside signing keys | Unable to decrypt still-needed JWEs | Manage both key lifecycles separately |
| Failing to test the last region/instance | Some verifiers continue accepting the old key | Track rollout and confirm every verifier group |

## 14. Self-Check Scenario

An issuer mints access tokens using an RSA key with `kid=key-A`. The private key leaks. Some resource servers poll JWKS every 5 minutes, while some instances cache longer. The issuer removes public key A from JWKS and begins signing with `key-B`.

**Question 1:** Does removing `key-A` from JWKS guarantee every token signed with A is rejected immediately?

**Answer:** No. Verifiers caching public key A can still verify tokens with it. You must distribute an `issuer + key-A` revocation signal to verifiers, invalidate caches or enforce a denylist overriding JWKS caches, and confirm every instance applied it.

**Question 2:** Should `key-A` tokens issued before the leak was detected continue to be accepted?

**Answer:** Once a private key is compromised, signatures cannot distinguish legitimate from forged tokens, and attackers can backdate `iat`. The safe default is rejecting all `key-A` tokens unless reliable independent issuance evidence exists for a specific set.

**Question 3:** Does switching to `key-B` automatically invalidate old refresh tokens?

**Answer:** Not necessarily. Refresh tokens may be opaque tokens or protected under different mechanisms/keys. Evaluate refresh token and session lifecycles separately; if the incident affects sessions, revoke them via their respective mechanisms.

**Question 4:** When can the revocation incident be declared complete?

**Answer:** When the issuer no longer signs with `key-A`, all relevant verifiers have applied the `key-A` rejection policy, caches/trust paths are cleared, tests confirm `key-A` tokens are rejected across all audiences/regions, and telemetry confirms zero verifiers accept the revoked key.

## 15. Key Takeaways

Signing key revocation is a broad-scope measure: it can invalidate every token signed by that key within the issuer and verifier policy scope. `kid` identifies keys and JWKS distributes them; neither guarantees instant revocation because verifiers cache keys.

For planned rotation, publish the new key before signing with it and retain the old key until existing tokens expire. For a compromised key, halt signing, mark `issuer + kid` untrusted, push emergency denylists/invalidations, and confirm all verifiers reject the key. Evaluate access tokens, ID Tokens, refresh tokens, sessions, HMAC secrets, and encryption keys separately.

**Revocation blast radius must be designed when allocating keys—not discovered during an incident while figuring out which systems trust the key.**

## References

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): JWS signatures and protected headers.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): key representation and JSON Web Key Sets.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): JOSE signing and encryption algorithms.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT structure and claims.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): secure practices for algorithm selection, keys, and JWT verification.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile and verification requirements.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): querying token status at the authorization server.
