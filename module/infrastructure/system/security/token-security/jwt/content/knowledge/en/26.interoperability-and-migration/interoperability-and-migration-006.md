# Migrating Algorithms or Keys Without Arbitrarily Expanding the Trust Allowlist

## 1. Objectives and Security Principles

A JWT system may need to rotate signing keys, migrate from HMAC to asymmetric signatures, switch from RSA to ECDSA/EdDSA, or replace a JOSE library. These changes frequently occur while the system is actively serving requests and previously issued tokens have not yet expired.

The greatest risk during migration is making the verifier "more permissive" to avoid disruption: allowing every algorithm supported by the library, trusting any key appearing in a JWKS, adding new issuers without proper verification, or trying multiple keys/algorithms until a signature verifies. That approach turns an operational change into an expansion of the trust boundary.

Goals of a safe migration:

- Accept only approved issuers.
- Accept only token profiles and audiences defined for the resource server.
- Permit only an explicit set of algorithms matching the profile and cryptographic policy.
- Use only keys pre-bound to a specific issuer, algorithm, purpose, and version.
- Bound the acceptance window for tokens signed with old keys/algorithms.
- Maintain a clear plan for rollout, observability, rollback, and retiring legacy key support.

**Migration is a controlled change inside a defined trust boundary. Never let token headers, arbitrary JWKS endpoints, or library capabilities act as trust-granting authorities.**

This article falls under general **Security - JSON Web Token (JWT)**, focusing on migrating algorithms and keys without arbitrarily expanding the trust allowlist, independent of programming language or framework.

## 2. Distinguishing Key Replacement from Algorithm Migration

Two distinct changes are often lumped together as "key rotation," yet their impacts differ.

| Change | Example | What changes | What stays stable |
| --- | --- | --- | --- |
| Same-algorithm rotation | RS256 key A → RS256 key B | Key pair and `kid` | Issuer, audience, token profile, algorithm |
| Algorithm migration | RS256 → PS256 or ES256 | Algorithm and often key type | Issuer, audience, token profile, and trust policy |
| Key model migration | HS256 → RS256 | Symmetric secret → private/public key | Issuer identity and token contract |
| Library replacement | JOSE library A → library B | Implementation and API calls | Standard semantics, trust configuration, and verification behavior |
| Issuer migration | old issuer → new issuer | Token issuing authority | Requires a dedicated trust onboarding process, not ordinary rotation |

Same-algorithm rotation is usually simpler: verifiers only need to recognize an additional public key for a bounded interval. Algorithm migration requires verifying standards support, key types, signature serialization, allowlist policies, and interoperability across all issuers and verifiers.

Changing issuers changes the trust relationship. Never treat adding a new issuer to the allowlist as a side step of key rotation.

## 3. The Trust Registry Must Be Configured Explicitly

### 3.1. Do Not Let Tokens Expand the Trust List

A JWS protected header contains `alg` and may contain `kid`. Before signature verification, both header and payload are untrusted input. The verifier may read the header to route key lookup, but must use those values strictly within pre-existing trusted configuration.

Never:

- Accept every `alg` value supported by the library.
- Use `alg` from a token to switch automatically to another algorithm.
- Fetch `jku` or `x5u` from a URL supplied in the token.
- Trust an issuer solely because the token claims `iss`.
- Treat `kid` as proof that the corresponding key is approved.
- Try every key and every algorithm until one verification succeeds.

### 3.2. Key Binding Model

A trust registry can logically look like:

~~~yaml
trusted_issuers:
  - issuer: https://authorization.example.org
    token_profile: oauth-jwt-access-token
    audience: https://api.example.org/orders
    allowed_algorithms:
      - RS256
    keys:
      - kid: as-rs256-2026-01
        alg: RS256
        kty: RSA
        use: sig
        status: active
~~~

This is a conceptual configuration, not a mandatory product schema. The critical point is the relationship connecting:

- Trusted issuer.
- Accepted token profile/type.
- Resource server audience.
- Allowlisted algorithms.
- `kid` and corresponding key.
- Key type, usage, and lifecycle status.

Never let one `kid` point to an undifferentiated bag of keys without distinguishing algorithm or purpose. Each key must be validated for attributes matching the configured algorithm.

### 3.3. Checking JWK Attributes

For asymmetric keys in JWK/JWKS, the verifier should check relevant attributes:

| Attribute | Operational meaning |
| --- | --- |
| `kid` | Key identifier within the issuer's key set |
| `kty` | Key type, e.g., RSA or EC |
| `alg` | Intended algorithm for the key, if provided |
| `use` | Key usage, e.g., `sig` |
| `key_ops` | Allowed operations, e.g., `verify` |
| `crv` | Curve for EC/OKP keys |
| `n`, `e` | RSA public components |
| `x`, `y` | EC public components |

Attributes must match the allowlist and profile. For example, never use an EC key to verify `RS256` or use a key with `use: enc` as a signing key. If a JWK includes `alg`, that value must match the configured algorithm.

### 3.4. `kid` Is Only an Index, Not a Trust Anchor

`kid` is neither secret nor self-authenticating. It merely selects a key from an already-trusted key set. The verifier must:

1. Identify the issuer from trusted configuration.
2. Fetch JWKS from the URI configured for that issuer.
3. Locate `kid` within the JWKS obtained over the trusted channel.
4. Validate key type, usage, and algorithm.
5. Verify the signature with the matching key.

Never fetch URLs from `jku`/`x5u` in a token to load arbitrary keys. If the system uses certificate chains (`x5c`), it must enforce an explicit certificate path validation policy and trust anchor; never treat a certificate carried inside a token as sufficient proof to trust an issuer.

## 4. Planning Migration Before Making Changes

Before rollout, compile an inventory for each issuer/resource server:

- Current algorithm and key IDs.
- Key types, sizes/curves, and private key/secret storage locations.
- Token profile, `typ`, issuer, audience, and required claims.
- Maximum access token lifetime and accepted clock skew.
- JWKS cache duration at each verifier.
- All consumers still relying on legacy tokens.
- Whether library/provider/HSM versions support the target algorithm.
- Rollback procedure and the owner accountable for closing the migration window.

Do not inspect configuration at the issuer alone. A legacy verifier may still be running in another region, background worker, gateway, or partner integration. If you miss consumers, retiring the old key causes an outage; conversely, keeping old keys indefinitely stretches the trust window.

### 4.1. Choosing the Target Algorithm by Policy

The target algorithm must satisfy:

- Active JOSE/JWT profile.
- Security level policy and compliance requirements.
- Uniform support across issuers and verifiers.
- Key generation/storage support in HSM/KMS if applicable.
- Signature format and interoperability.
- Performance and token size measured on representative workloads.

Never choose an algorithm merely because a library can execute it. Never downgrade security or use weak parameters to make legacy systems compatible.

### 4.2. Defining the Migration Window

The migration window is a bounded period during which verifiers temporarily accept both old and new configurations. The window must be defined by verifiable milestones:

- Time when the new public key is published.
- Time when all verifiers receive the new configuration.
- Time when the issuer begins signing with the new key/algorithm.
- Maximum lifetime of old tokens.
- Clock skew and cache/propagation margin.
- Final deadline after which old tokens are rejected.

Never use an open-ended "we will clean it up later" approach or retain legacy config indefinitely. Set a closing date/condition and assign an owner.

## 5. Controlled Algorithm Migration

### 5.1. Transition Allowlist Must Stay Narrow

Suppose the system currently uses `RS256` and wants to migrate to `ES256`. During the transition, verifiers may need to accept both algorithms:

~~~yaml
allowed_algorithms:
  - RS256
  - ES256
~~~

This list is safe only if both algorithms are approved, keys are bound to their exact types/algorithms, and the migration window is time-bounded. It is never a justification for enabling all JOSE algorithms.

If there are multiple issuers or token profiles, define allowlists separately per issuer/profile/resource. Never create a broad global list letting every API accept every algorithm for every token.

### 5.2. Binding Each Algorithm to Its Exact Key

During transition:

| Issuer | Profile | `alg` | `kid` | Key type | Status |
| --- | --- | --- | --- | --- | --- |
| authorization.example.org | access token | `RS256` | `as-rs256-old` | RSA public | Verify legacy |
| authorization.example.org | access token | `ES256` | `as-es256-new` | EC P-256 public | Verify new |

The verifier must never:

- Try an RSA key with `ES256` or vice versa.
- Use an HMAC secret as an RSA public key.
- Ignore an `alg`/key type mismatch.
- Pick an alternative algorithm when verification fails.
- Accept keys missing from the trusted registry/JWKS.

### 5.3. Never Let Clients Negotiate Access Token Signing Algorithms

Issuance algorithm is an issuer decision per the token contract. Clients must not request an arbitrary `alg` to make the issuer sign with another algorithm. Resource servers must likewise never let tokens dictate the allowlist.

If multiple consumer generations must be supported, the issuer may issue tokens according to a registered profile/config per audience/client when there is a clear interoperability need. Each profile must have its own validation rules; never let a single endpoint guess arbitrarily.

### 5.4. Avoiding Algorithm Confusion

A severe flaw is sharing one verification path for HMAC and asymmetric signatures without binding key types. For example, a flawed implementation might interpret an RSA public key as an HMAC secret when a token switches `alg` from `RS256` to `HS256`.

Defenses:

- Algorithm allowlist independent of the token.
- Each algorithm usable only with its matching key type.
- Separate verifier configurations for HMAC vs. asymmetric when needed.
- No fallback across algorithms.
- Test tokens with swapped `alg`, wrong key types, and anomalous headers.

## 6. Key Rotation Within the Same Algorithm

Same-algorithm rotation is typically less complex than algorithm migration, yet still requires coordination between issuer and verifiers.

### 6.1. Normal Rotation Sequence

~~~mermaid
sequenceDiagram
    participant AS as Issuer
    participant JWKS as JWKS endpoint
    participant RS as Resource Server
    AS->>AS: Generate new key pair, new kid
    AS->>JWKS: Publish new public key
    RS->>JWKS: Refresh JWKS
    JWKS-->>RS: Old + new public keys
    AS->>AS: Switch signer to new private key
    AS-->>RS: Issue JWT with new kid
    RS->>RS: Select new public key and verify
    Note over AS,RS: Keep old public key while old tokens remain valid
    AS->>JWKS: Remove old public key after sunset
~~~

Sequence:

1. Generate a new key via a trusted key management system.
2. Assign a new `kid`; never reuse an old `kid`.
3. Publish the new public key in JWKS.
4. Wait for verifiers to refresh JWKS or confirm key caches updated.
5. Switch the issuer to sign new tokens with the new key.
6. Monitor the ratio of tokens using the new `kid` and verification errors.
7. Remove the old key only once all tokens signed with it have passed their acceptance window.

### 6.2. When to Remove the Old Key

Retention of the old public key must cover:

~~~text
old_key_retirement_time >=
    last_old_token_issued_at
    + maximum_old_token_lifetime
    + accepted_clock_skew
    + verifier_cache_and_propagation_margin
~~~

This is a timing model, not a substitute for cache policy. If verifiers can hold stale JWKS longer than expected, include that duration or use a verified invalidation mechanism.

Never remove the old public key immediately upon switching the signer; old tokens may still be valid. Conversely, never keep old keys indefinitely simply because you do not know which consumers still use them. Use telemetry and a sunset schedule.

### 6.3. `kid` Must Not Be Reused

Never assign the same `kid` to a new key. Caches can continue mapping the old `kid` to old key material, causing verification failures or inconsistent behavior. `kid` should be unique within the issuer's scope and managed as an immutable version identifier.

## 7. Migrating from HMAC to Asymmetric Signatures

Switching `HS256` to `RS256`/`ES256`/`EdDSA` changes both the algorithm and the key privilege model.

### 7.1. Why Does This Require a Dedicated Migration?

With HMAC:

- Issuer and verifiers share the same secret.
- Every verifier has the ability to forge signatures.
- The secret must be distributed to every verifier.

With asymmetric signatures:

- The issuer holds the private key.
- Verifiers need only the public key.
- Public keys can be distributed via JWKS.
- Verifiers cannot sign tokens if they only hold the public key.

Thus, migration is not merely changing the `alg` string. It also requires updating secret access controls, key providers, JWKS configuration, and incident response plans.

### 7.2. Transition Steps

1. Generate a new asymmetric key pair.
2. Publish the new public key via the trusted issuer's JWKS.
3. Configure verifiers to support the exact new algorithm and key type.
4. Confirm all resource servers can fetch and verify with the new public key.
5. Switch the issuer to sign new tokens with the private key.
6. During the migration window, accept only the legacy HS algorithm and approved new asymmetric algorithm, each bound to its respective keys.
7. Stop issuing HMAC tokens.
8. Wait for legacy HMAC tokens to pass their acceptance window or revoke them per plan.
9. Remove the HMAC secret from verifiers and the secret distribution system.
10. Confirm no valid requests require the old key; close the legacy allowlist.

### 7.3. Never Leak HMAC Secrets in Public JWKS

JWK can represent symmetric keys using field `k`, but an HMAC secret is not a public key. Never put an HMAC secret into a public JWKS or any endpoint readable by verifiers or partners lacking signing authority.

During the transition window, if verifiers still need to verify HS tokens, the secret must be distributed over a controlled secret channel. This means those verifiers retain signing capability until the secret is removed.

### 7.4. Ending Signing Capability at Verifiers

Once migration completes:

- Asymmetric verifiers hold only the public key.
- The private key resides solely at the issuer or dedicated signing service.
- The old HMAC secret is purged from secret stores, configs, active backups, and runtimes per secret management procedures.
- KMS access permissions are audited.
- Audit confirms no component still depends on the old secret.

Deleting a secret from one config file is insufficient if copies linger in environment variables, snapshots, container images, logs, or backups. Handle residual copies per retention and incident response policy.

## 8. JWKS Publication, Caching, and Verifier Synchronization

### 8.1. Publish the New Key Before Signing

With asymmetric signatures, the new public key must be available to verifiers before the issuer signs the first token with the corresponding private key. If the issuer signs prematurely, resource servers with unrefreshed JWKS will not find the `kid` and will reject valid tokens.

Safe sequence:

1. Generate the new key pair and verify target libraries can parse the public key.
2. Add the new public JWK to the issuer's JWKS.
3. Verify JWKS responses, TLS, cache headers, and reachability from every region.
4. Refresh caches or wait for cache refresh per policy.
5. Verify test tokens signed with the new key.
6. Switch the issuer to sign production tokens with the new key.

Never put private keys in JWKS. Never expose HMAC secrets on a public JWKS endpoint.

### 8.2. Handling Unknown `kid`

When a verifier receives a token whose `kid` is not in its cache:

1. Verify the issuer is configured as trusted.
2. Refresh JWKS from the trusted URI with timeouts and rate limiting.
3. Look up the exact `kid` again.
4. Validate `kty`, `alg`, `use`, `key_ops`, and curve/modulus if applicable.
5. If no matching key exists, reject the token.

Never fetch keys from a URL supplied by the token. Never refresh JWKS on every request with an unknown `kid`; use a cooldown or short negative cache to prevent refresh storms.

### 8.3. Caches Must Support Both Rotation and Incidents

JWKS caches need:

- Explicit TTL and refresh rules.
- Mechanism to pick up new keys.
- Mechanism to evict revoked keys.
- Limits on response size and key count.
- Timeouts, bounded retries, and circuit breakers.
- Metrics on cache hit/miss, refresh failures, and missing `kid`.

During a key compromise incident, a long TTL can cause verifiers to keep trusting a revoked key. Maintain an emergency invalidation mechanism or policy-level key ID blocklist rather than relying solely on normal cache expiration.

## 9. Handling Old Tokens and Tokens Issued During Migration

### 9.1. Old Tokens May Remain Valid for a Bounded Window

After the issuer switches to a new key/algorithm, existing tokens do not vanish. While unexpired and while verifiers still accept the old key, they remain valid under current policy.

The migration plan must specify:

- Last timestamp at which the issuer may issue old tokens.
- Maximum lifetime of old tokens.
- Clock skew accepted by verifiers.
- JWKS cache and propagation time.
- Handling of refresh tokens or sessions that could keep minting old access tokens.
- How to identify consumers still sending old tokens.

Do not rely solely on `iat` to assume old tokens have expired. Verifiers must still check signatures, expiration, and profile claims; closing migration relies on the final issuance milestone and actual acceptance window.

### 9.2. Never Automatically Re-Sign Old Tokens

Never decode an old JWT and mechanically re-sign its payload with a new key. Doing so can:

- Carry forward stale claims or revoked permissions.
- Bypass verifying the original issuer, audience, profile, and signature.
- Preserve an inappropriate `exp` or `jti`.
- Turn a token issued under legacy policy into a fresh credential without re-evaluating the grant.

To issue a token under the new key, run the authoritative issuance workflow again: verify client/grant, check current status and permissions, construct fresh claims, and sign a new token. If clients need fresh credentials, use standard refresh or re-authentication flows.

### 9.3. Token Type and Audience Must Still Remain Separated

While two algorithms are active, never let verifiers accept a token based on signature validity alone. They must still validate:

- Token profile/type, e.g., access token profile.
- Exact issuer.
- Resource server audience.
- Required claims and data types.
- `exp`, `nbf`, `iat`, and clock skew.
- Scope/permissions per contract.

Never share a single broad validator across ID tokens, access tokens, client assertions, and internal JWTs if their profiles serve different purposes.

## 10. Responding When an Old Key Is Compromised or Suspected

Scheduled migration differs from incident response. When a key is compromised, the top priority is stopping attackers from forging new tokens; preserving overlap to prevent disruption is secondary.

### 10.1. Response Steps

1. Identify affected issuers, `kid`s, algorithms, environments, and resource servers.
2. Assess whether an attacker can sign new tokens with the compromised key.
3. Generate new keys from a trusted source and switch the issuer to the new key.
4. Broadcast revocation/invalidation signals to all verifiers.
5. Stop accepting the affected `kid` or secret via emergency policy.
6. Revoke related sessions, refresh tokens, or credentials if necessary.
7. Inspect logs/audits for forged tokens or anomalous activity.
8. Audit everywhere the key might still exist: secret managers, HSM, CI/CD, runtime, images, backups, and logs.
9. Verify all regions, gateways, workers, and consumers have applied the trust update.

### 10.2. Never Keep a Compromised Key Merely for Compatibility

In routine rotation, keeping the old key to verify unexpired tokens is reasonable. When a key is compromised, leaving it in the allowlist lets attackers continue minting validly signed tokens. Make an explicit decision weighing availability against forgery risk; for high-privilege credentials, removing the compromised key and forcing token re-issuance usually takes precedence.

### 10.3. If an HMAC Secret Is Compromised

Because every verifier holding an HMAC secret can sign tokens, identify every component that ever received the secret, not just the issuer. Revoke the secret at all verifiers and secret distribution systems; check backups and decommissioned environments. Rotate to a new secret or asymmetric model per the incident plan.

### 10.4. If an Asymmetric Private Key Is Compromised

The corresponding public key must be removed from verifier trust sets. Publish a new key and update the issuer. Never leave the old public key in JWKS just because some tokens remain unexpired if an attacker can keep signing forged tokens. You may need to revoke all tokens signed with that key or enforce centralized token state checks.

## 11. Rollout, Observability, and Rollback

### 11.1. Phased Rollout

A rollout plan may follow these phases:

| Phase | Change | Gate to advance |
| --- | --- | --- |
| 0. Inventory | Document issuers, verifiers, keys, algorithms, token lifetimes, and caches | No unidentified consumers remain |
| 1. Prepare | Generate new key, verify libraries, and publish public key | Verifiers can read the new key |
| 2. Enable verification | Enable exact new algorithm/key in narrow allowlist | New test tokens verify in all regions |
| 3. Switch signer | Issuer begins signing with new key/algorithm | Metrics confirm new tokens are accepted |
| 4. Observe | Monitor old tokens, verify errors, and consumers | No valid consumers require old tokens |
| 5. Sunset | Stop accepting old key/algorithm | Past max lifetime + skew + propagation |
| 6. Cleanup | Remove old secrets/keys and transition config | Audit confirms final trust set |

Never advance stages based on a single test request. Observe all regions, replicas, and consumer types.

### 11.2. Metrics to Monitor

- Token verification counts by issuer, `kid`, `alg`, and token profile.
- Ratio of new tokens vs. old tokens.
- Counts of invalid signature, unknown `kid`, issuer/audience mismatch, and expired token errors.
- JWKS cache hit/miss and refresh errors.
- Verification latency p50/p95/p99.
- Requests rejected by policy vs. credential failure.
- Number of consumers still using legacy algorithms/keys.

Never put raw tokens or secrets in metrics or logs. Log controlled configuration identifiers such as known issuer, `kid`, algorithm, and general error codes.

### 11.3. Safe Rollback

Rollback must be defined before switching the signer:

- The signer may revert to the old key only if the old key remains secure, unrevoked, and still in the trust registry.
- Verifiers can keep verifying both keys during the approved migration window.
- Never widen the allowlist to unrelated algorithms as an emergency "fix."
- Never roll back to a compromised key or banned algorithm.
- Once the migration window is closed and old keys are removed, rollback requires a newly approved plan; never re-enable legacy trust unilaterally.

Rollback does not mean accepting every token ever issued. Every token must still pass the same issuer, audience, profile, time, and authorization checks.

## 12. Library Migration and Interoperability

Replacing a JOSE/JWT library is also a migration. Two libraries can claim support for the same algorithm while differing in APIs, verification defaults, key data types, claim parsing, or signature formatting.

### 12.1. Verify Standards Compliance

Before switching libraries, verify:

- JWS Compact Serialization and signing input are constructed accurately.
- JOSE algorithms are supported per exact profile.
- ECDSA signatures use JOSE fixed-width `R || S`, not ASN.1 DER.
- RSA-PSS uses exact JOSE profile parameters, not just any PSS mode.
- EdDSA/curves are supported per RFC 8037.
- JWK/JWKS are parsed properly and key attributes are enforced.
- NumericDate, string/array audiences, and custom claims behave consistently.
- Token types/profiles and validation rules are not silently altered.

### 12.2. Preserve Verification Policy

When changing libraries, do not inadvertently alter:

- Permitted algorithm set.
- Issuer and audience rules.
- Clock skew and `exp`, `nbf`, `iat` checks.
- Required claim rules and data types.
- Key selection and `kid` checks.
- Distinction between invalid tokens and key-provider errors.

A new library returning "valid" does not prove behavioral equivalence if validation defaults differ. Compare behavior with test vectors and negative tests, not just a single valid token.

### 12.3. Using Test Vectors and Cross-Testing

Generate a test token suite issued by implementation A and verified by implementation B, then reverse if B also issues. The suite should cover:

- Every deployed algorithm/curve/key size.
- Tokens with minimal claims and extended claims.
- Tokens with string and array audiences if permitted by profile.
- Expired, not-yet-valid, and wrong issuer/audience tokens.
- Invalid signatures, tampered payloads/headers, and missing `kid`s.
- JWKs with mismatched key type, `use`, `key_ops`, or `alg`.

Never put production private keys into test suites. Generate dedicated test keys and ensure they are never trusted in production.

## 13. Testing Migration Before and During Rollout

### 13.1. Test Matrix

| Case | Expected outcome |
| --- | --- |
| Old token, valid issuer/profile/audience, unexpired in migration window | Accepted with exact old key/algorithm |
| New token, valid issuer/profile/audience | Accepted with exact new key/algorithm |
| Old token after sunset timestamp | Rejected |
| Token using algorithm outside allowlist | Rejected |
| Token claiming new `alg` but paired with incompatible old key type | Rejected |
| New `kid` absent from trusted JWKS | Bounded refresh, then rejected |
| Duplicate `kid` with key material differing from registry/cache | Reject unmanaged change; report config error |
| Token from unapproved issuer | Rejected |
| Token with valid signature but wrong audience | Rejected |
| Token with `jku`/`x5u` pointing to arbitrary host | URL not fetched |
| JWKS endpoint fails while cache holds valid key per policy | Handled per defined cache/availability policy |
| JWKS endpoint fails and no trusted key available | Do not skip verification |
| Old key revoked in emergency | Reject tokens matching blocked key ID |
| ID/access/assertion token used on wrong profile | Rejected per token type rules |

### 13.2. Timing and Cache Testing

Test these milestones:

- Before the new public key is published.
- After JWKS has the new key but before verifiers refresh.
- After verifiers refresh and before the issuer switches signers.
- Immediately after the issuer switches signers.
- Near expiration of old tokens.
- After maximum lifetime + clock skew + cache propagation.
- After the old key is removed or emergency-blocked.

These milestones surface rollout defects and confirm sunset truly closes the old trust path.

### 13.3. Multi-Region and Legacy Consumer Testing

Do not test only on a single instance. Check:

- All regions and replicas share the same trust registry.
- Gateways, background workers, and service-to-service consumers.
- Clients/partners do not retain hardcoded legacy verification logic.
- JWKS caches across nodes update properly.
- No restarting old instance reloads expired trust configuration.

## 14. Unsafe Ways Trust Gets Expanded

1. **Enabling every algorithm the library supports:** widens the acceptance surface and opens paths to algorithm confusion.
2. **Trusting `alg` inside tokens:** lets untrusted input dictate cryptographic policy.
3. **Trying all keys:** breaks binding between issuer, `kid`, algorithm, and key type.
4. **Fetching arbitrary `jku`/`x5u`:** lets tokens dictate key sources, creating SSRF or trust injection risks.
5. **Adding a new issuer to silence failing tokens:** turns a migration error into a trust relationship change.
6. **Keeping old keys indefinitely:** prolongs acceptance of weak or compromised keys/tokens.
7. **Removing old public keys immediately after switching signers:** breaks valid unexpired legacy tokens unexpectedly.
8. **Reusing `kid`:** causes cache ambiguity and wrong key selection.
9. **Automatically re-signing old payloads:** propagates stale claims without re-evaluating grants.
10. **Sharing one verifier across all token types:** causes cross-token confusion.
11. **Rolling back by re-enabling banned algorithms:** turns rollback into a security downgrade.
12. **Not auditing all consumers:** leaves a region or partner relying on the legacy verification path.
13. **No sunset owner:** turns temporary migration windows into permanent configuration.
14. **Removing secrets from only one place:** leaves copies in runtimes, images, backups, or pipelines.

## 15. Safe Migration Checklist

### Trust Boundary

- [ ] Issuers are approved and never added solely from token claims.
- [ ] Audience and token profiles remain strictly enforced.
- [ ] Algorithm allowlist is explicit per issuer/profile/resource.
- [ ] Each algorithm is bound to the exact key type and key purpose.
- [ ] Key URLs from arbitrary `jku`/`x5u` are never trusted.
- [ ] `kid` is used only to select a key within the trusted key set.
- [ ] No fallback or trying multiple algorithms/keys.

### Migration Plan

- [ ] Issuers, verifiers, consumers, token lifetimes, and caches inventoried.
- [ ] Target algorithm meets security policy and interoperability support.
- [ ] Migration window has start time, end time, and owner.
- [ ] New public key published before signer uses it.
- [ ] Old tokens retained only for the bounded required window.
- [ ] Rules exist for refresh tokens/sessions and legacy consumers.

### Rotation and Response

- [ ] New `kid` is unique and never reused.
- [ ] Key rotation has a clear schedule and lifecycle states.
- [ ] Emergency revocation/invalidation path exists.
- [ ] Compromised keys are never retained merely for compatibility.
- [ ] HMAC secrets removed from all verifiers after HS-to-asymmetric migration.
- [ ] Response plan exists for tokens/credentials signed by a compromised key.

### Rollout and Verification

- [ ] Positive/negative tests cover algorithm, key type, issuer, audience, and token profile.
- [ ] Tests cover JWKS cache, unknown `kid`, refresh failures, and key rotation.
- [ ] Tests cover multi-region and all consumer types.
- [ ] Monitoring tracks old/new tokens, verify errors, cache, and p95/p99.
- [ ] Rollback uses only approved, uncompromised keys/algorithms.
- [ ] Migration window closed and legacy config removed after sunset.
- [ ] Audit confirms final trust registry is no broader than approved policy.

## 16. Conclusion

Algorithm and key migrations must preserve the trust boundary while changing components inside it in a controlled manner. Distinguish key rotation from algorithm migration and issuer migration; bind issuer, token profile, audience, algorithm, `kid`, and key attributes; publish new public keys before signing; bound overlap by maximum token lifetime, clock skew, and cache propagation; and then retire legacy configuration.

When migrating from HMAC to asymmetric signatures, progressively remove signing authority from resource servers by stripping HMAC secrets from verifiers. When a key is compromised, prioritize revoking the compromised trust path over maintaining compatibility overlap. When replacing libraries, preserve verification policy and use test vectors and negative tests to prove equivalent behavior.

**Never widen trust simply to make migration easier. Every new issuer, algorithm, and key must be approved, explicitly bound, tested, and given a sunset deadline.**

## Standards for Further Reading

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): protected headers, signing input, and signature verification.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWK, JWKS, and key attributes.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): JOSE algorithms and key bindings.
- [RFC 8037 — CFRG Elliptic Curve Diffie-Hellman and Signatures in JOSE](https://www.rfc-editor.org/rfc/rfc8037): EdDSA and OKP key types.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): issuer metadata and JWKS endpoints.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): algorithm verification, key trust, and token confusion.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): access token profile and validation.
- [RFC 2104 — HMAC: Keyed-Hashing for Message Authentication](https://www.rfc-editor.org/rfc/rfc2104): symmetric HMAC key model.
