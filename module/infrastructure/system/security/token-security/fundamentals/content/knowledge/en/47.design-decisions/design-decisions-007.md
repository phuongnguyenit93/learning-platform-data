# Choosing key rotation schedule

## Learning objectives

After this lesson, you will be able to:

- Explain cryptoperiods and why signing keys need planned rotation.
- Select a rotation schedule based on key type, token lifetime, signing volume, compromise impact, and JWKS distribution capability.
- Design a normal rotation workflow with publish, activate, verify-only, and retire phases.
- Distinguish planned rotation from emergency rotation when a key is compromised.
- Define overlap windows, cache behavior, rollback criteria, and tests prior to production rollout.
- Document the design decision as a policy with owners, evidence, and a review cadence.

## 1. What is a key rotation schedule?

A **key rotation schedule** is the cadence and procedure for replacing an active cryptographic key with a new one. In OAuth 2.0/OIDC systems, this schedule typically applies to signing keys used to sign JWTs, though encryption keys, HMAC secrets, TLS certificates, and other keys must also be considered separately.

Token signing keys protect the integrity and origin of JWTs. If a private key is exposed, an attacker can forge tokens with any subject, audience, scope, or expiration they choose. If a key lives too long, the window during which a compromised key can be exploited also lengthens. Rotation bounds how long a single key is used and helps an organization replace keys before incidents occur.

Rotation does not automatically invalidate old tokens. For JWTs, resource servers can continue verifying signatures with the old public key and accepting tokens until they expire or are blocked by a stateful mechanism. Therefore, the rotation schedule must be designed together with token lifetimes, JWKS caching, synchronization time, and revocation mechanisms.

**No single fixed cadence fits every system.** The decision must be based on key usage purpose, algorithm, risk level, regulatory/internal standard requirements, KMS/HSM capabilities, and operational capacity.

## 2. Distinguishing key types and lifecycles

Do not apply a single rotation schedule to every key in the system:

| Key type | Purpose | Factors determining schedule |
| --- | --- | --- |
| Asymmetric signing key | Private key signs JWT; public key verifies | Cryptoperiod, token TTL, token volume, issuer scope, KMS/HSM, and JWKS propagation |
| HMAC signing secret | Same secret signs and verifies tokens | Number of verifiers holding secret, usage count, secret distribution method, and exposure risk at each service |
| Encryption key | Encrypts data or wraps data keys | Data type, encrypted volume, long-term retention requirements, and re-encryption capability |
| TLS private key/certificate | Protects transport channel and authenticates servers/clients | Certificate lifetime, PKI policy, ACME/CA workflow, and reload capability |
| Client secret | Client authentication at token endpoint | Credential lifetime, dual-secret rollout capability, and exposure level |
| KMS/HSM root/key-encryption key | Protects key material or key hierarchy | Provider policy, compliance, backup/recovery, and administrative privileges |

This lesson focuses on JWT signing keys and the components that directly affect token verification. Encryption key or TLS certificate schedules must be managed under separate policies.

### 2.1 Cryptoperiod

A **cryptoperiod** is the time span during which a specific key is authorized for use for a given cryptographic purpose. It can be bounded by time, number of uses, volume of data processed, or a combined condition.

When selecting a cryptoperiod, answer:

- Which token types and which issuer does the key sign for?
- How many tokens does the key sign per day?
- What is the maximum allowed token lifetime?
- If the key is exposed, how many applications and tenants are affected?
- Is the key stored in a KMS/HSM with usage access controls?
- What durations are required by standards, contracts, or internal policies?
- Can keys be rotated and verifiers updated within the target time?

NIST SP 800-57 provides key management guidance and factors for determining cryptoperiods by key type, purpose, and risk. Do not pull a single number out of the document and apply it to every signing key; match the exact key type and applicable guidance version.

### 2.2 Separating keys by purpose and scope

Organizations should consider separating keys by:

- Environment: development, test, staging, and production.
- Issuer or trust domain.
- Tenant or customer group when risk isolation is needed.
- Purpose: signing access tokens, ID Tokens, or other assertion types.
- Deployment region or governance boundary if required by security policy.

Never share production private keys with test environments. Do not share one signing key across unrelated issuers if separating keys reduces blast radius. Key separation must be balanced against the number of keys to operate and JWKS management capacity.

## 3. Inputs for choosing a rotation schedule

Before setting a cadence, gather these parameters:

| Input | Question | Impact on decision |
| --- | --- | --- |
| Key purpose | Which token types does the key sign? | Defines policy and trust scope |
| Token max lifetime | How long at most can a token signed by the key live? | Determines how long the old public key must be retained to verify valid tokens |
| Clock skew | How much clock drift do verifiers permit? | Added to old key retention time |
| JWKS cache TTL | How long do verifiers cache JWKS? | Determines how early to publish the new key before signing |
| Propagation delay | How long until all verifiers receive new config/keys? | Determines publish lead time and rollout criteria |
| Signing volume | How many tokens does the key sign per day? | May impose usage-count limits |
| Compromise impact | How many APIs, tenants, and clients trust the key? | Blast radius and how frequently rotation is needed |
| KMS/HSM capability | Can creation, disabling, rotation, auditing, and deletion be automated? | Operational capability and response speed |
| Compliance/policy | Are there cryptoperiod or audit-evidence requirements? | Minimum constraints and retention |
| Recovery capability | Are there backup keys, rollback, and emergency procedures? | Reduces risk if rotation fails |

### Token lifetime and overlap window

Suppose the issuer switches from key K1 to K2 at time T. After T, the issuer stops signing new tokens with K1. The last token signed with K1 can remain valid until its expiration timestamp.

The retention period for public key K1 to verify valid tokens must at least cover:

`last_K1_issue_time + max_token_lifetime + allowed_clock_skew`

After that point, valid tokens signed with K1 must have expired per policy. If the system allows different token TTLs per client or audience, use the largest actually permitted lifetime. Do not just use the average TTL.

JWKS caching plays two different roles:

- **Before signing with K2:** K2 must be published early enough for verifiers to fetch the new public key. Lead time must account for cache TTL, propagation delay, and refresh/retry time.
- **After removing K1:** verifiers may still hold public key K1 in cache. During normal rotation, expired K1 tokens are blocked by expiration checks. If you want to ensure the key is removed from the trust set, you need cache invalidation or to wait out the old cache expiry.

Therefore, do not use a single overlap formula that ignores these two stages. Calculate **publish lead time**, **old-key verification window**, and **trust-cache convergence** separately.

## 4. Planned rotation workflow

A normal rotation should have clear states:

~~~mermaid
stateDiagram-v2
    [*] --> PREPARED
    PREPARED --> PUBLISHED: Publish new public key
    PUBLISHED --> ACTIVE_SIGNING: Verifiers received new key
    ACTIVE_SIGNING --> VERIFY_ONLY: Stop signing with old key
    VERIFY_ONLY --> RETIRED: Old tokens expired
    RETIRED --> DESTROYED: Delete private key per policy
~~~

### Step 1: Prepare the new key

Generate the new key inside a KMS/HSM or approved protected environment. Assign a unique key ID (`kid`), and record the algorithm, issuer, purpose, creation timestamp, and owner. Verify key usage policies and access permissions. Private keys do not need to be exported if the provider can sign directly.

### Step 2: Publish the new public key

Add public JWK K2 to the JWKS alongside public JWK K1. Do not switch the issuer to sign with K2 until verifiers have had the opportunity to fetch the new key. Check the JWKS response, TLS, cache headers, `kid`, `kty`, `use`, `alg`, and required profile fields.

### Step 3: Confirm verifiers have received the key

Use telemetry, probes, or multi-region tests to verify resource servers have loaded K2. Do not only check that the JWKS endpoint returns K2; check caches in real verifiers. If a verifier only refreshes upon encountering an unknown `kid`, understand its behavior and retry limits.

### Step 4: Switch the signing key

The issuer begins signing new tokens with K2 and sets the `kid` header to match the corresponding public key. Keep K1 in verify-only state to validate previously issued tokens. Monitor the success rate of new tokens being verified across resource servers.

### Step 5: Wait for K1 tokens to expire

Record the last timestamp K1 was used for signing. Retain public key K1 until the last valid token has expired, plus clock skew and the defined operational safety margin. If the issuer could issue abnormally long-TTL tokens, block that configuration before calculating retirement time.

### Step 6: Remove the old key and verify

Remove K1 from the JWKS/trust set, refresh caches where possible, and verify:

- New tokens signed with K2 remain valid.
- Expired K1 tokens are rejected.
- Tokens with forged signatures or untrusted `kid`s are rejected.
- No verifiers unexpectedly still depend on K1.

### Step 7: Destroy or archive the key per policy

After retirement, disable/delete private key K1 per KMS/HSM and retention policies. If historical signatures need verification for audits or archived records, retain metadata/public keys or certificates as regulated; retaining a public key for historical verification does not mean continuing to trust it for new access tokens.

## 5. How to choose the rotation cadence?

There is no universal schedule. Use this approach:

1. Identify the cryptoperiod prescribed by applicable policies/standards for the key type.
2. Evaluate the blast radius if the key is compromised and the volume of signed tokens.
3. Determine maximum token lifetime, clock skew, and cache/propagation behavior.
4. Confirm KMS/HSM automation and control capabilities.
5. Choose the planned rotation cadence and preparation lead time.
6. Set triggers to rotate ahead of schedule when risk indicators appear.
7. Measure the outcome of each rotation and tune the policy.

### Suggested decision matrix

| Risk level | Characteristics | How to choose schedule |
| --- | --- | --- |
| Low | Few verifiers, short token TTL, key in KMS/HSM, small blast radius | Can use a longer cryptoperiod per policy; still test rotation periodically |
| Medium | Many APIs/clients, many replicas, moderate token TTL | Automated periodic rotation; measure propagation and set controlled overlap |
| High | Many tenants, sensitive data, high signing volume, or many systems trusting issuer | Shorter cryptoperiod per risk assessment; automate, isolate keys, and run emergency drills |
| Very high | Critical infrastructure or severe compromise impact | Specialized policy, usage limits, HSM/dual control, continuous monitoring, and frequent drills |

These levels are relative classifications, not mandatory day-count schedules. The final decision must have rationale, an owner, an approver, and test evidence.

### Illustrative schedule example

An organization might start a PoC with a sample policy:

~~~yaml
tokenSigning:
  algorithm: RS256
  plannedRotationDays: 90
  publishLead:
    jwksCacheMaxAgeSeconds: 3600
    propagationBudgetSeconds: 300
    safetyMarginSeconds: 300
    publishBeforeActivationSeconds: 4200
  tokenPolicy:
    maxAccessTokenLifetimeSeconds: 600
    allowedClockSkewSeconds: 60
  oldKey:
    retainForVerification: true
    retireAfterLastIssuePlusSeconds: 960
  emergency:
    compromisedKeyAction: immediate_reject
    purgeVerifierCaches: required
~~~

This is an example configuration illustrating how to express a policy, **not a recommendation of 90 days for every system**. In the example, 960 seconds corresponds to a 10-minute token lifetime + 60 seconds clock skew + 5-minute operational safety margin. `publishBeforeActivationSeconds` is 4,200 seconds, corresponding to 3,600 seconds max JWKS cache + 300 seconds propagation budget + 300 seconds safety margin. Publish lead is the stage for the new key to reach verifiers; it is calculated separately from the old-key verification window. Production environments must substitute their own measured cache TTL, propagation time, cryptoperiod, and risk level.

## 6. Planned rotation vs. emergency rotation

The two rotation types have different goals:

| Aspect | Planned rotation | Emergency rotation |
| --- | --- | --- |
| Trigger | Reached cryptoperiod or policy schedule | Private key suspected exposed, KMS permissions compromised, algorithm broken, or severe incident |
| Goal | Controlled key replacement without disruption | Stop token forgery as quickly as possible |
| Overlap | Can keep old key verify-only while old tokens remain valid | May need to remove old key immediately without maintaining trust overlap |
| Old tokens | Accepted until expiration per policy | May need to reject all tokens signed by the compromised key |
| Cache | Updated on schedule and monitored | Emergency purge/invalidation, confirmed per verifier |
| Approval | Normal change management | Incident response / emergency change |

When a private key is compromised, keeping the old public key in the JWKS to "wait for tokens to expire" can allow the attacker to keep signing forged tokens. You must block the compromised `kid` at verifiers, purge caches, revoke related tokens, and assess the scope of forgery. If you cannot guarantee every verifier received the block command, you may need to isolate resource servers or switch to rejecting tokens from the affected issuer until trust is restored.

## 7. Handling JWKS caches and multiple verifiers

JWKS is the set of public keys verifiers use to validate signatures. Rotation succeeds only when verifiers actually obtain the needed key and stop trusting retired keys.

Check:

- `Cache-Control`/`ETag` and how verifiers perform conditional requests.
- Periodic refresh intervals and behavior upon receiving an unknown `kid`.
- Whether `stale-if-error` or cache fallback exists; how long does fallback last?
- Whether remote cache purging or event push exists.
- Whether each replica/region has an independent cache or shares one.
- If the JWKS endpoint fails, do verifiers fail closed or use stale cache per what policy?
- Do verifiers permit algorithms outside the issuer's allowlist?

Never fetch keys from a URL supplied in the JWT header. `kid` is only a selector to pick a key inside the configured and verified issuer's JWKS; it is not proof of trust and must not be used to construct arbitrary paths or queries.

### Post-rollout status checks

Telemetry should cover:

- Issuer and `kid` currently signing new tokens.
- Count of verifiers confirmed to have received the new key.
- Token verification rates by `kid`.
- Errors for unknown keys, invalid signatures, and invalid issuer/audience.
- Replicas still using old cache versions.
- Tokens signed with the old key still being used past the expected retirement time.

If verifiers still receive K1 tokens after the retirement timestamp, distinguish between valid unexpired tokens, stale caches, an issuer still signing with K1, or forged tokens. Do not delete the key before finding the root cause during a planned rotation; during a compromise, prioritize containment and accept controlled disruption.

## 8. HMAC and asymmetric key rotation

### Asymmetric signing

With RSA or EC, the issuer holds the private key to sign; resource servers only need the public key to verify. This reduces the number of places holding token-signing capability. When rotating:

- Publish the new public key.
- Switch the issuer to the new private key.
- Retain the old public key for the old-token verification window.
- Remove the old public key after the validity window ends.

This is usually the right choice for systems with multiple independent resource servers.

### HMAC signing

With HMAC, every verifier needs the secret to verify and therefore also possesses the ability to forge signatures. Rotation requires securely distributing the new secret to all verifiers:

1. Deliver the new secret to verifiers using a dual-key mechanism.
2. Verify that all verifiers have the new secret.
3. Switch the issuer to sign with the new secret.
4. Keep the old secret only to verify old tokens during the calculated overlap.
5. Remove the old secret from all verifiers and secret stores.

If a microservice does not need signing privileges, giving it an HMAC secret enlarges the blast radius. Consider asymmetric keys to separate signing authority from verification authority.

## 9. Rollback and failure handling

Rotation can fail due to KMS unavailability, JWKS failing to update, replicas not receiving the key, or the issuer issuing tokens with an unpublished `kid`. Define in advance:

- Rollout halt conditions: verification failure rates, unknown `kid` counts, or un-updated replicas exceeding thresholds.
- Who has authority to halt and who approves rollback.
- Whether the issuer can switch back to the old key and whether the old key remains protected.
- Never roll back to a compromised or disabled key.
- How to preserve tokens already issued with the new key while resolving the incident.
- How to notify dependent applications and record audit events.

For a planned rotation, rollback can temporarily revert the issuer to K1 if K1 is still safe and within its cryptoperiod. For an emergency rotation caused by a K1 compromise, never restore K1 as a signing key to resolve a rollout failure.

## 10. Testing the schedule before production

Create a test environment with an issuer, JWKS, and multiple verifiers/replicas. Use dedicated test keys, never production private keys.

| Test case | Action | Expectation |
| --- | --- | --- |
| Publish new key | Add K2 to JWKS without signing with K2 yet | Verifiers can load K2 while K1 tokens remain valid |
| Switch signing | Issuer signs new tokens with K2 | New tokens carry `kid=K2` and are accepted by all verifiers |
| Old token overlap | Use an unexpired K1 token | Valid token continues to be accepted during overlap |
| Old token expired | Advance clock past `exp` + skew | Expired K1 token is rejected |
| Retire old key | Remove K1 and refresh caches | Verifiers stop trusting K1 per policy |
| Unknown `kid` | Send token with a `kid` absent from JWKS | Rejected; no arbitrary URL fetched |
| Stale JWKS cache | Keep one replica unrefreshed | Detect stale replica and do not mark rollout complete |
| KMS unavailable | Disrupt signing operation | Do not issue tokens with unknown-state keys |
| Concurrent rotation | Trigger two rotations simultaneously | Locking/coordination prevents corrupt state transitions |
| Emergency compromise | Mark K1 exposed and issue block command | All verifiers reject K1 tokens within emergency SLA |
| Rollback | Simulate K2 not received by verifiers | Roll back only if K1 is still safe and permitted |
| Audit | Execute create/publish/activate/retire | Records actor, time, key ID, and outcome; never logs private keys |

Tests must include tokens with valid signatures but wrong issuer/audience. Rotation does not replace validating those claims.

## 11. Java example: checking retirement time

The following example calculates the earliest time an old public key can be retired based on the timestamp of the last token signed with it. It is purely scheduling logic; it does not replace verifying each verifier's actual state.

~~~java
import java.time.Duration;
import java.time.Instant;

final class KeyRetirementSchedule {
    static Instant earliestRetirement(
            Instant lastOldKeyIssueTime,
            Duration maxTokenLifetime,
            Duration allowedClockSkew,
            Duration operationalSafetyMargin) {

        if (maxTokenLifetime.isNegative()
                || allowedClockSkew.isNegative()
                || operationalSafetyMargin.isNegative()) {
            throw new IllegalArgumentException(
                    "Durations must not be negative");
        }

        return lastOldKeyIssueTime
                .plus(maxTokenLifetime)
                .plus(allowedClockSkew)
                .plus(operationalSafetyMargin);
    }
}
~~~

Unit test example:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Duration;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class KeyRetirementScheduleTest {
    @Test
    void includesTokenLifetimeClockSkewAndSafetyMargin() {
        Instant lastIssue =
                Instant.parse("2030-01-01T00:00:00Z");

        Instant result = KeyRetirementSchedule.earliestRetirement(
                lastIssue,
                Duration.ofMinutes(10),
                Duration.ofSeconds(60),
                Duration.ofMinutes(5));

        assertEquals(
                Instant.parse("2030-01-01T00:16:00Z"),
                result);
    }
}
~~~

This function assumes the issuer stopped signing with the old key at `lastOldKeyIssueTime` and no outlier token lifetimes exist. If tokens are issued by multiple nodes, determine the latest timestamp across all nodes. If the system has verifier-specific clock skews or differing token TTLs, use the largest permitted values. JWKS publish lead and post-retirement cache invalidation must be calculated separately.

## 12. Documenting the design decision

A rotation ADR/policy should document:

- Issuer scope, token types, algorithms, and key purposes.
- Cryptoperiod policy source and rationale for the chosen cadence.
- Max token lifetime, clock skew, JWKS cache TTL, and propagation budget.
- Publish lead time, old-key verification window, and trust-cache convergence.
- KMS/HSM, key owner, usage permissions, dual control, and auditing.
- Procedures for planned rotation, emergency rotation, and rollback.
- Approvers, review schedule, and off-schedule triggers.
- Test evidence, metrics, and results of the latest drill.

Illustrative decision template:

~~~yaml
keyRotationDecision:
  issuer: https://identity.example
  keyPurpose: jwt-access-token-signing
  algorithm: RS256
  keyStore: managed-kms
  plannedCryptoperiodDays: 90
  maxTokenLifetimeSeconds: 600
  allowedClockSkewSeconds: 60
  jwksCacheMaxAgeSeconds: 3600
  publishBeforeActivationSeconds: 4200
  oldKeyRetirement:
    fromLastIssueSeconds: 960
    requiresVerifierConvergence: true
  emergency:
    compromisedKey: reject-immediately
    cachePurge: mandatory
  owner: identity-platform-team
  reviewCadence: quarterly
~~~

The numbers are sample data and must be replaced with real measurements and policies. Specifically, `publishBeforeActivationSeconds` must cover cache TTL + propagation + margin; `oldKeyRetirement.fromLastIssueSeconds` must cover max token lifetime + skew + margin. The verifier convergence condition serves as an additional operational gate.

## 13. Common mistakes

1. **Picking a rotation cadence from a popular number:** ignoring cryptoperiods, token TTLs, key usage, and actual risk levels.
2. **Removing the old key right after switching signing:** valid tokens signed with the old key may be rejected prematurely.
3. **Signing with the new key before publishing the public key:** verifiers lack the key to verify new tokens.
4. **Checking only the JWKS endpoint:** caches at replicas/regions may remain un-updated.
5. **Using overlap during a compromise incident:** attackers can continue forging tokens with the old key.
6. **Treating private key deletion as revoking all JWTs:** verifiers with cached public keys may keep accepting tokens.
7. **Failing to record the last signing timestamp:** makes accurate retirement timing impossible.
8. **Permitting arbitrary token TTLs:** a single long-lived token can extend the overlap unexpectedly.
9. **Sharing HMAC secrets too broadly:** every verifier becomes a potential token-signing point.
10. **Having no rollback/emergency drill:** when rotation fails, operations teams do not know how to recover safely.

## 14. Key rotation schedule selection checklist

- [ ] Identified key type, purpose, issuer, and trust scope.
- [ ] Cryptoperiod grounded in risk assessment, standards, and policy.
- [ ] Measured signing volume and evaluated blast radius on key compromise.
- [ ] Defined max token lifetime and allowed clock skew.
- [ ] Measured JWKS cache TTL, propagation delay, and verifier refresh behavior.
- [ ] Publish lead is sufficient for all verifiers to receive the new public key before signing.
- [ ] Old key is retained verify-only only for the duration needed by valid tokens.
- [ ] Recorded the last signing time with the old key and a clear retirement formula.
- [ ] Emergency rotation can block compromised keys, purge caches, and revoke related tokens.
- [ ] KMS/HSM, key access, dual control, and auditing are verified.
- [ ] Rollback exists solely for safe old keys.
- [ ] Tests cover multiple replicas/regions, stale caches, unknown `kid`, and failure modes.
- [ ] Metrics, owner, approver, and policy review schedule are established.

## Takeaways

**Choose a key rotation schedule by balancing cryptoperiods, token lifetimes, key distribution capability, and compromise blast radius.** Planned rotation requires publishing the new key before signing, keeping the old key to verify unexpired tokens, and retiring it after a safe point. Emergency rotation must block compromised keys and update every verifier as fast as possible. The day-count schedule is only one part of the policy; verification, revocation, monitoring, and drills determine whether rotation is safe in production.

### Reference documents

- NIST SP 800-57 Part 1 Rev. 5 — Recommendation for Key Management: https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final
- IETF RFC 7517 — JSON Web Key (JWK), JWKS, and key identifiers: https://www.rfc-editor.org/rfc/rfc7517
- IETF RFC 7519 — JSON Web Token (JWT), claims, and expiration: https://www.rfc-editor.org/rfc/rfc7519
- IETF RFC 9700 — Best Current Practice for OAuth 2.0 Security: https://www.rfc-editor.org/rfc/rfc9700
- OWASP Key Management Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Key_Management_Cheat_Sheet.html
