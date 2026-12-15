# Key Rotation, Token Revocation, and Key Compromise Incidents

## 1. Why Must Key and Token Lifecycles Be Tested?

JWTs are commonly verified with signatures or protected with encryption. A system can run smoothly for a long time, yet risk changes drastically when keys reach rotation schedules, users log out, refresh tokens are stolen, or a private key is compromised.

A secure design must answer these questions:

- When issuing tokens with a new key, have all resource servers received the new public key?
- During the transition window, until when are tokens signed with the old key still accepted?
- When a user's privileges are revoked, are previously issued JWT access tokens still usable?
- When a private signing key is compromised, how quickly can the system stop trusting that key across all verifiers?
- When a JWE decryption key is compromised, can previously captured ciphertexts be decrypted?
- When the JWKS endpoint or KMS experiences an outage, does the system continue verifying using cached keys or reject requests?
- Can logs, metrics, and tests prove that key rotation or revocation actually took effect?

These mechanisms are related yet distinct:

- **Key rotation:** replacing active keys on a controlled schedule.
- **Token/session revocation:** invalidating issued credentials or sessions.
- **Key compromise response:** stopping trust in an exposed key, assessing affected tokens, and recovering the system.

Rotating keys does not automatically revoke issued tokens. Revoking a refresh token also does not automatically invalidate offline-verified JWT access tokens immediately. When a private signing key is exposed, attackers can forge tokens with valid signatures under that key. Therefore, each mechanism requires dedicated policies and tests.

This lesson belongs to the **Security Testing** chapter of the **Security - JSON Web Token (JWT)** unit (SECURITY_TOKEN_SECURITY_JWT). Content applies to JWT/JOSE systems and key management components broadly, independent of Java, Spring Security, or any specific library.

## 2. Distinguishing Key Types and Impact Scope

Before building a rotation process, inventory all keys. Not every key in the system plays the same role or requires identical handling.

| Key Type | Role | Consequence of Compromise |
| --- | --- | --- |
| JWS asymmetric private key | Signs JWTs | Attackers can forge tokens accepted by verifiers still trusting the corresponding public key |
| HMAC secret | Signs and verifies JWS | Any party holding the secret can generate valid MACs; all systems sharing the secret may be affected |
| JWE recipient private key | Decrypts CEK or JWE content per algorithm | Attackers can decrypt previously captured ciphertexts and future data until the key is replaced |
| JWE KEK | Wraps/unwraps CEK | CEKs protected by the KEK may be exposed; impact depends on how CEKs are stored, wrapped, and managed separately |
| DPoP private key | Creates proof of possession | Attackers can generate proofs on behalf of the client and use tokens bound to that key |
| KMS/HSM access credential | Authorizes key operations | Attackers can sign, decrypt, export, or alter policies depending on granted permissions |
| TLS private key | Protects TLS connections | Affects server/connection identity; belongs to TLS key/certificate lifecycle, coordinated yet distinct from JWT signing keys |

A non-exportable key can still be abused if an attacker gains permission to invoke sign or decrypt operations. Thus, compromise assessment must cover both key material and KMS/HSM access permissions, workload identities, administrative accounts, and deployment pipelines.

### 2.1. Separating Key Purposes and Scopes

- Use separate signing and encryption keys by purpose.
- Avoid sharing a single HMAC secret across multiple issuers or environments.
- Restrict which services can sign; resource servers need only public verification keys.
- Separate development, staging, and production keys.
- Bind keys to specific issuers, algorithms, key types, and purposes.
- Never allow a single kid to point to multiple keys or meanings within the same trust domain.
- Store private keys in HSMs/KMS or controlled secret stores when required by architecture.

If one key serves multiple issuers or token types, a compromise in one component can impact the entire shared scope.

## 3. Key Lifecycle State Model

An operational process should define explicit key states. The state names below illustrate a governance model rather than mandatory JWK fields.

| State | Meaning | Allowed to Sign New Tokens? | Allowed to Verify/Decrypt Old Data? |
| --- | --- | --- | --- |
| Created | Key generated but not yet published | Not yet | Not yet |
| Published / pre-active | Public key published so verifiers can update | Not yet | Possibly no new tokens to verify yet |
| Active | Current key used by the issuer | Yes | Yes |
| Verify-only / decrypt-only | Stopped issuing new data with this key | No | Yes during transition period |
| Retired | Past the window needed to serve old data | No | No under normal policy |
| Revoked / compromised | Untrusted due to compromise or emergency | No | Reject immediately per emergency policy |
| Destroyed | Key material destroyed per procedure | No | Unusable |

Do not confuse retired with revoked. An old key in a normal rotation may still be needed to verify unexpired tokens. A compromised key must be blocked urgently, even if tokens signed by it have not expired.

## 4. Scheduled JWS Signing Key Rotation Workflow

With asymmetric signatures, the issuer holds the private key for signing; resource servers obtain public keys via JWKS or another trusted channel. A normal rotation uses an overlap period so verifiers receive the new key while still verifying older tokens.

### 4.1. Before Switching the Signer

1. Generate a new key pair in an appropriate KMS/HSM or key management boundary.
2. Generate a new kid unique within the issuer's scope.
3. Attach exact metadata: kty, use, key_ops, alg, and curve if applicable.
4. Validate the key pair with an internal sign/verify test.
5. Publish the new public key in JWKS without signing with it yet.
6. Wait for verifiers, CDNs, proxies, and JWKS caches to pick up the new key.
7. Confirm critical resource servers see the new kid.

Never publish private keys in JWKS. For RSA/EC/OKP, public JWKS carries only public parameters. For symmetric oct keys, never publish secrets in public JWKS.

### 4.2. Switching to the New Key

Once the new public key is available to verifiers:

1. Configure the issuer to begin signing new tokens with the new private key.
2. Record the active signing kid and switchover timestamp.
3. Keep the old public key in JWKS to verify previously issued tokens.
4. Verify new tokens pass verification across all resource servers.
5. Verify unexpired old tokens continue passing within the overlap window.
6. Monitor unknown_kid errors, signature failures, and abnormal JWKS refreshes.

The issuer must explicitly govern its current signing key. Never let multiple instances pick keys inconsistently outside the plan.

### 4.3. Removing the Old Key

Remove the old public key only after:

- The issuer has stopped signing with the old key.
- The last valid token signed with the old key has expired or been revoked per policy.
- Maximum accepted clock skew has elapsed.
- JWKS cache TTLs, token caches, and verifier sync delays have been accounted for.
- Dependent systems have updated their key sets.
- Checks confirm no valid workloads still require the old key.

Reference timeline:

```mermaid
sequenceDiagram
    participant I as Issuer
    participant J as JWKS
    participant V as Resource Servers
    I->>I: Generate key K2
    I->>J: Publish public K2
    J-->>V: JWKS contains K1 and K2
    V->>V: Cache and confirm K2
    I->>I: Switch signer from K1 to K2
    I->>J: Retain K1 to verify old tokens
    Note over I,V: Wait until K1 tokens expire + clock skew + cache window
    I->>J: Remove public K1
    V->>V: Evict K1 from cache per policy
```

No single fixed overlap duration fits every system. It depends on maximum token TTL, cache policy, clock skew, verifier update speed, and availability requirements.

## 5. JWKS Caching and Verifier Synchronization

Key rotation can be executed properly at the issuer yet still fail if resource servers hold stale JWKS caches.

### 5.1. Scenarios That Must Be Tested

- Verifier has not yet fetched the new public key when the issuer begins signing with it.
- Verifier still caches the old public key after it was removed.
- Multiple instances refresh JWKS simultaneously upon seeing a new kid.
- Random kids trigger excessive requests to the JWKS endpoint.
- CDNs or reverse proxies cache stale JWKS longer than expected.
- Offline verifiers fail to update their key set.
- JWKS endpoint temporarily errors while current caches remain valid.
- Multiple issuers inadvertently share the same kid with different keys.

### 5.2. Cache Policy Must Be Explicit

- Configure TTLs and how HTTP cache headers are honored.
- Provide proactive refresh hooks during coordinated rotations.
- Coalesce concurrent refreshes (single-flight).
- Use short-lived negative caching for non-existent kids to prevent fetch storms.
- Fetch JWKS only from trusted URIs bound to configured issuers.
- Never use jku or x5u from untrusted tokens to fetch arbitrary keys.
- Configure timeouts, bounded retries, and backoff.
- Define explicitly whether stale key sets may be used when the JWKS endpoint fails.
- Support emergency cache purging when a key is compromised.

During normal rotation, using a valid cache improves availability. During a private-key compromise, continuing to serve stale JWKS may allow forged tokens to remain accepted. Emergency policies must be able to block a compromised kid directly at verifiers or via an emergency policy service.

### 5.3. kid Is Not Proof of Trust

kid is solely an identifier for selecting a key inside a trusted key set. It does not authenticate the issuer, prove token validity, or permit the verifier to fetch keys from a token-supplied URL.

If duplicate kids appear in the same JWKS or key metadata conflicts, the verifier must reject per policy rather than trying multiple keys arbitrarily.

## 6. Rotating HMAC Secrets

HMAC differs from asymmetric signatures: every verifier holding the secret can also generate valid MACs. Thus, HMAC rotation typically involves broader distribution and higher risk.

A rotation workflow may include:

1. Generate a new high-entropy secret from a secure random source.
2. Distribute the new secret to verifying components via a secret manager/KMS.
3. Confirm all verifiers can read the new secret.
4. Switch the issuer to the new secret and emit tokens with the new kid.
5. Keep the old secret in verify-only mode while older tokens remain unexpired.
6. Remove the old secret after old tokens expire or are revoked per policy.
7. Verify no instances, jobs, or environments still rely on the old secret.

Verifiers should select the secret by configured issuer and policy. Avoid trying every secret in a key ring until a MAC succeeds when avoidable; doing so increases cost and ambiguity.

If an HMAC secret is compromised, assume any party holding the secret can forge tokens. Rotate the secret across the entire shared trust domain, assess affected tokens, and consider migrating to asymmetric signatures to separate signing authority from verification.

## 7. Rotating JWE Keys and Encrypted Data

JWE typically distinguishes two key layers:

- **CEK (Content Encryption Key):** encrypts plaintext using the enc algorithm.
- **KEK or recipient key:** protects the CEK using the alg algorithm, or recipient private key used to recover the CEK.

For each JWE, a CEK is typically generated per algorithm rules and protected for the recipient. When rotating recipient/KEK keys, older ciphertexts may still need decryption over their retention period.

### 7.1. Planned Rotation

- Publish or deploy the new public recipient key before producers begin encrypting to it.
- Transition producers to the new key at a coordinated time.
- Retain the old private key in decrypt-only state until older ciphertexts are processed, expired, or re-encrypted.
- For long-lived stored data, define when to rewrap CEKs or decrypt and re-encrypt under the new key.
- Monitor ciphertexts still referencing the old kid.
- Destroy the old key only when no valid data requires decryption.

Not every JWE supports rewrapping CEKs identically. Rely on the key management algorithm and library/KMS capabilities. When safe rewrapping is unavailable, decrypt and re-encrypt with the new key.

### 7.2. When a Decryption Key Is Compromised

If a recipient private key or KEK is exposed, attackers can decrypt ciphertexts they previously captured if encrypted for that key and allowed by the algorithm. Rotating keys protects only future data; it cannot restore confidentiality to already-copied ciphertexts.

Required actions:

- Stop encrypting new data to the compromised key.
- Transition producers to a new key.
- Assess stored ciphertexts and transmitted data that may have been intercepted.
- Re-encrypt data still under your control if plaintext remains within controlled boundaries.
- Identify historical data that must be considered irreversibly exposed because attackers could retain ciphertexts.
- Revoke KMS/HSM permissions and associated credentials.
- Audit decrypt logs for anomalous operations.

JWE does not inherently provide forward secrecy. If an attacker obtains a long-term recipient private key and recorded matching ciphertexts, future key compromise can expose past data.

## 8. Revoking Access Tokens and Refresh Tokens

### 8.1. JWT Access Tokens Are Often Verified Offline

With JWT access tokens, resource servers may validate signatures, claims, and expiration without querying the authorization server on every request. This lowers latency and network coupling, yet creates a limitation:

**Once an access token is issued, resource servers may continue accepting it until exp unless a revocation state check exists.**

Revoking a refresh token stops the client from requesting new tokens with it. It does not automatically invalidate previously issued JWT access tokens immediately.

### 8.2. Revocation Strategies

| Mechanism | How It Works | Trade-Off |
| --- | --- | --- |
| Short access token TTL | Token expires quickly on its own | Shrinks abuse window; not immediate revocation |
| Token introspection | Resource server queries authorization server for token state | Faster status updates yet adds network dependency and latency |
| Denylist by issuer + jti | Resource server rejects revoked token IDs | Requires storing state until expiration and syncing across instances |
| Session/token version | Compares token version against current state | Can revoke by user/session/tenant; requires lookup or consistent cache |
| Revocation by kid | Blocks all tokens signed with a key ID | Broad blast radius; suited to key compromise, not single-user logout |
| Sender-constrained credentials | Binds token to DPoP key or mTLS certificate | Reduces usability of stolen tokens; still requires revoking compromised keys/tokens |

jti only identifies a token. It does not create a denylist or make a token revocable on its own. The resource server must check jti state under an explicit policy.

### 8.3. Refresh Token Revocation

Refresh tokens typically outlive access tokens. On logout, lost devices, or detected risk:

- Revoke the refresh token or token family at the authorization server.
- Clear the refresh token from client secure storage if the client remains reachable.
- If using rotation, mark the old token consumed.
- Detect reuse of superseded refresh tokens.
- Revoke the session or family per policy upon reuse signals.
- Write audit logs without recording raw token values.

For opaque refresh tokens, servers look up state directly. For JWT refresh tokens, server-side state is still required if revocation before exp is needed.

### 8.4. Logout Is Not Always Revocation

Client-side logout might only delete local tokens. That does not guarantee issued tokens are invalidated on the server.

A complete logout workflow may require:

1. Calling the protocol revocation endpoint if available.
2. Revoking the refresh token/session.
3. Clearing local tokens and session state.
4. Deleting or disabling associated sender-constrained keys if policy requires.
5. Handling remaining unexpired access tokens via TTL, introspection, or denylists based on risk level.

## 9. Standard Revocation and Token Status Checks

### 9.1. OAuth Token Revocation — RFC 7009

RFC 7009 defines a revocation endpoint allowing clients to ask the authorization server to revoke tokens. Token revocation semantics depend on token type, server, and deployment policy.

When integrating, verify:

- Is the client authorized to call the revocation endpoint?
- Does the server authenticate the client according to client type?
- Does revocation affect the refresh token, access token, or entire related token family?
- Does behavior for invalid or already-revoked tokens conform to the API contract?
- How do resource servers learn revocation status (introspection, denylist, or otherwise)?
- Do responses and logs avoid leaking tokens?

Never assume a successful revocation endpoint response means every offline resource server immediately stops accepting JWT access tokens.

### 9.2. Token Introspection — RFC 7662

Introspection lets a resource server query the authorization server about token state. The active field indicates whether the token is still considered active by policy.

Test:

- Revoked tokens transition to inactive within the expected window.
- Introspection caches do not retain active results too long.
- When the authorization server is unreachable, the resource server behaves per policy.
- Introspection endpoints are callable only by authorized clients/resource servers.
- Tokens are never sent to untrusted introspection endpoints.
- Introspection results are bound to the proper audience, issuer, and token type.

Caching introspection reduces load yet introduces revocation lag. Cache TTL must match operation sensitivity.

## 10. Responding to a Compromised JWS Signing Key

This is a high-severity incident because attackers can mint new JWTs that verifiers will accept as valid while they still trust the corresponding public key.

### 10.1. Understanding Impact Scope

When a private signing key is exposed:

- Attackers can forge tokens with arbitrary sub, scope, role, aud, exp, or tenant claims within whatever the verifier accepts.
- Forged signatures created with that key are indistinguishable from legitimate signatures by verification alone.
- Forged tokens may remain accepted by verifiers caching the old public key.
- If the key served multiple issuers, environments, or token types, all of them may be affected.
- If the key was long-lived, both historical tokens and audit records across the exposure window require assessment.

You cannot distinguish real tokens from forged tokens by signature alone when both were signed by the same compromised private key. Rely on timestamps, issuance records, logs, session states, and other signals; when reliable distinction is impossible, revoke more broadly.

### 10.2. Emergency Containment

1. Stop the issuer from using the exposed private key.
2. Block the compromised kid at verifiers using an emergency deny policy.
3. Remove the public key from trusted JWKS and emit cache purge signals.
4. Refresh key caches at gateways, resource servers, and relevant consumers.
5. Issue a new key pair and verify the signing/verification path.
6. Revoke refresh tokens, sessions, or token families within the at-risk scope.
7. Consider revoking all access tokens signed by that kid if forged tokens cannot be separated.
8. Require re-authentication or re-issuance according to impact scope.
9. Audit KMS/HSM logs, access permissions, pipelines, and hosts where the key could have leaked.
10. Preserve evidence and timelines for investigation.

Removing the public key from JWKS does not guarantee instant blocking if verifiers use stale caches. An emergency deny mechanism or confirmed cache invalidation is required. If a verifier cannot receive emergency policy updates, evaluate halting traffic or failing closed for affected tokens.

### 10.3. Recovery

- Generate new keys inside a verified trust boundary.
- Verify the issuer signs only with the new key.
- Verify verifiers reject newly signed tokens from the old key.
- Verify valid tokens signed with the new key are accepted.
- Update all systems that referenced the old key.
- Rotate KMS/HSM credentials, deployment secrets, and related access rights.
- Monitor for anomalous tokens, unauthorized requests, and post-incident activity.
- Document decisions regarding data/sessions requiring notification or follow-up.

Never recover by restoring a compromised public key into JWKS merely to reduce verification errors. Rolling back to an old key is appropriate only when a rotation failure is confirmed to be operational and the old key was never compromised.

## 11. Responding to a Compromised HMAC Secret

An HMAC secret is a shared secret. Any party possessing the secret can forge tokens with valid MACs.

The blast radius can be broader than asymmetric signing because verifiers also hold the secret. When a secret is compromised:

- Identify every issuer, verifier, environment, and workload using the secret.
- Stop signing with the old secret.
- Generate a new secret and distribute via secret manager/KMS.
- Switch the issuer to the new secret with a new kid.
- Update verifiers under a controlled rollout.
- Block the old secret once valid tokens are handled or revoked under emergency policy.
- Revoke affected tokens/sessions.
- Audit logs, hosts, CI/CD, and secret storage locations.

If multiple systems share an HMAC secret, you cannot rotate at a single service alone. All consumers must transition consistently. Such incidents are also an opportunity to evaluate asymmetric signatures to separate issuance from verification.

## 12. Responding to Compromised JWE Decryption Keys or DPoP Keys

### 12.1. JWE Decryption Keys

When a recipient private key or KEK is compromised:

- Stop encrypting new JWEs to that key.
- Transition producers to a new recipient key/KEK.
- Remove or mark the old key compromised per trust policy.
- Audit decrypt logs and key-service access.
- Assess historical ciphertexts that attackers may have collected.
- Re-encrypt data still under your control if ongoing confidentiality is needed.
- Identify historical data that must be treated as potentially exposed.

If data was encrypted to a public key whose private key leaked, attackers can decrypt recorded ciphertexts. Publishing a new public key does not alter older ciphertexts.

### 12.2. DPoP Private Keys

When a client's DPoP key is compromised:

- Revoke access/refresh tokens bound to that key thumbprint according to system capabilities.
- Block or revoke the old key binding.
- Generate a new DPoP key pair in appropriate secure storage.
- Issue new tokens bound to the new public key.
- Verify proofs signed with the old key are rejected.
- Check whether unauthorized requests were sent during the compromise window.

Do not merely delete the private key on the device and consider the incident closed; the server must revoke credentials bound to the old key.

## 13. Key Compromise Incident Runbook

A runbook needs assigned owners, action order, and completion criteria. Example:

| Phase | Action | Completion Evidence |
| --- | --- | --- |
| Detect | Confirm key type, kid, issuer, timestamp, and compromise signals | Incident record with initial scope |
| Contain | Stop signer, block key, purge caches, lock abused KMS/HSM permissions | Verifier tests reject the blocked key |
| Revoke | Revoke related tokens/sessions/families and sender bindings | Revocation state confirmed |
| Recover | Generate new key, publish public key, switch signer | New tokens verify successfully |
| Validate | Test all verifiers and downstream consumers | Test matrix passes; old key no longer accepted |
| Monitor | Watch requests, unknown kids, verification errors, and key access | Dashboards/alerts stable over observation period |
| Review | Investigate root cause, update policies and evidence | Post-incident report and action owners |

### 13.1. Priorities Under Urgent Timelines

When evidence shows a private signing key is actively abused by attackers, prioritize halting forgery capability and blocking verifiers from accepting that key. Root-cause investigation and operational tuning continue in parallel once containment holds.

Never delay blocking a compromised key merely to maintain compatibility with old tokens. Handle resulting disruptions via session recovery or re-authentication workflows.

## 14. Rotation and Revocation Test Scenarios

Tests should run in isolated environments with test keys and tokens. Never deliberately expose production keys or revoke real user tokens to validate procedures.

### 14.1. Planned Signing-Key Rotation

| Test Step | Expected Outcome |
| --- | --- |
| Create key K2 and publish public key | JWKS contains K1 and K2; no private key leaked |
| Verifiers refresh JWKS | Instances observe K2 within SLA |
| Switch issuer to sign with K2 | New tokens carry kid K2 and verify successfully |
| Send old token signed with K1 | Still verifies within valid overlap |
| Overlap window expires | K1 removed per policy |
| Re-send K1 token after removal | Rejected once caches update |
| Send non-existent kid | Controlled rejection; no arbitrary URL fetch or fetch storm |

### 14.2. Emergency Key Compromise

- Mark K1 compromised and activate the emergency deny policy.
- Send test tokens signed with K1 to each verifier.
- Confirm every verifier rejects K1, including instances holding stale JWKS caches.
- Confirm K2 continues working.
- Confirm tokens/sessions in the revocation scope can no longer refresh.
- Confirm newly forged tokens signed with K1 are rejected.
- Check dashboards and audits showing when the policy took effect at each service.

Tests should measure elapsed time from issuing the containment command until the last verifier blocks the old key. This is a key response-capability metric.

### 14.3. Token Revocation

| Scenario | Outcome to Verify |
| --- | --- |
| Revoke refresh token | Token can no longer be used to refresh |
| Refresh token rotation and reuse | Old token detected; family handled per policy |
| Revoke an access token jti | Resource servers with denylists reject that token |
| Increment session version | Tokens carrying old version rejected where state checks apply |
| Introspection reports inactive | Resource servers reject token per policy |
| Introspection cache still active | Revocation lag stays within SLA |
| Logout clears local state only | Test confirms server-side tokens may remain valid unless revoked |
| Unexpired offline access token | Behavior matches chosen TTL/denylist/introspection strategy |

### 14.4. Failure and Race-Condition Tests

- JWKS endpoint fails during rotation.
- KMS/HSM unreachable when signer needs to sign.
- Verifier holds stale cache or empty cache.
- Two issuer instances switch keys at different times.
- Old and new tokens arrive simultaneously.
- Issuer/verifier clocks drift within and beyond limits.
- Refresh token used twice concurrently.
- Cache invalidation delayed or one instance loses connectivity to policy service.
- Configuration rollback after failed rotation.
- Emergency deny policy lost upon service restart.

For compromised keys, tests must disallow rolling back policy to trust the old key again. For normal non-compromise rotations, rollback may be allowed under approved procedures.

## 15. Measurement and Operational Evidence

You cannot conclude rotation succeeded merely because the issuer changed configuration. Observe the entire system.

Recommended metrics:

- Current signer kid by issuer and environment.
- Start and completion timestamps for each rotation.
- Percentage of verifiers loaded with the new key set.
- Counts of unknown_kid, signature invalid, and decrypt failures.
- JWKS cache hits/misses, refresh count, refresh latency, and fetch errors.
- Rejected tokens by key ID or revocation reason.
- Lag from revoke command until the last resource server enforces it.
- Refresh token reuse counts and revoked token families.
- KMS/HSM sign/decrypt operation counts by workload identity.
- Emergency deny policy activations and propagation times.

Never log raw JWTs, private keys, HMAC secrets, CEKs, or sensitive plaintexts. Use kids, request IDs, issuers, and safely designed fingerprints to correlate events. Avoid placing high-cardinality token or user IDs in metric labels.

Audit evidence to retain:

- Change/incident ID.
- Approver and executor.
- Key ID, key type, issuer, and environment.
- Timestamps for publish, activate, verify-only, revoke, and destroy.
- Test outcomes across each verifier.
- Cache invalidation results.
- Scope of revoked tokens/sessions.
- Approved exceptions and residual risks.

## 16. Common Pitfalls

- Deleting the old public key immediately upon switching the signer, causing valid older tokens to fail unexpectedly.
- Keeping a compromised public key merely to keep old tokens working.
- Assuming deleting a key from JWKS immediately clears it from every verifier's cache.
- Rotating keys at the issuer while forgetting consumers, workers, or other environments.
- Revoking refresh tokens and claiming all access tokens are immediately invalidated.
- Putting jti in tokens without implementing a denylist or server-side state.
- Reusing one kid for multiple distinct keys under the same issuer.
- Letting verifiers try every key or every algorithm when kid is missing.
- Sharing a single HMAC secret across too many services.
- Deleting JWE decryption private keys before processing older data that still needs reading.
- Assuming rotating a JWE key renders previously copied historical ciphertexts safe.
- Rolling back to a compromised key to restore availability.
- Failing to test JWKS caches, race conditions, clock skew, and KMS/HSM outages.
- Lacking measurements for the lag from revocation until every verifier rejects the token.

## 17. Key and Token Lifecycle Testing Checklist

- [ ] Inventory built for JWS, HMAC, JWE, DPoP, KMS/HSM, and related keys.
- [ ] Signing, encryption, and per-environment keys separated by purpose.
- [ ] Lifecycle states and owners defined for keys.
- [ ] Planned rotation includes key creation, publish, overlap, signer switch, and retirement.
- [ ] kid unique per issuer and key metadata matches algorithm/purpose.
- [ ] JWKS caches, CDNs, verifiers, and consumers tested during overlap.
- [ ] Tokens signed with old keys accepted only within the defined window.
- [ ] HMAC secret rotation tested across all issuers/verifiers sharing the secret.
- [ ] JWE key rotation plans for decrypting, rewrapping, or re-encrypting older data.
- [ ] Token revocation distinguishes access tokens, refresh tokens, sessions, and token families.
- [ ] jti treated solely as an identifier; denylist/introspection/versioning deployed where required.
- [ ] Revocation and cache invalidation latency measured against SLA.
- [ ] Emergency deny exists for compromised keys, overriding stale JWKS caches.
- [ ] Separate runbooks exist for signing key, HMAC secret, JWE key, and DPoP key compromises.
- [ ] Tests verify forged tokens signed with compromised keys are rejected across all verifiers.
- [ ] KMS/HSM permissions, audit logs, and admin credentials audited.
- [ ] Rollback permitted only when the old key is uncompromised.
- [ ] Logs/metrics contain no tokens or key material.
- [ ] Test evidence, approvals, timelines, and owners recorded.

**Conclusion:** Key rotation, token revocation, and key compromise response are three related workflows that cannot substitute for one another. Normal rotation requires publishing the new key first, switching the signer, retaining the old key while valid tokens remain, and retiring it after verifiers update. Revocation requires server-side state or short lifetimes to invalidate JWT access tokens before exp. When a key is compromised, block it across all verifiers, handle stale caches, revoke affected credentials, and issue new keys; for JWE, also assess historical ciphertext exposure. Testing must verify propagation latency, behavior under cache/KMS failures, and actual rejection of tokens signed with blocked keys.

### Standards and Guidance

- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [NIST SP 800-57 Part 1 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final)
