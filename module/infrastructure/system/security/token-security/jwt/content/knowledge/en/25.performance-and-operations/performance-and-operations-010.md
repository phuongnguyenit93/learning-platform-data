# Key Rotation, Key Compromise, and JWKS Outage Drills

## 1. Operational Objectives

In module **SECURITY_TOKEN_SECURITY_JWT — Security - JSON Web Token (JWT)**, signing keys and key distribution sources are critical pillars of the trust chain. A system can verify JWTs cryptographically accurately yet still suffer severe incidents if:

- Keys are rotated out of order, leaving verifiers unaware of the new public key when the issuer starts signing with it.
- A private signing key is exposed while verifiers keep accepting its public key from caches or JWKS.
- The JWKS endpoint suffers an outage, returns malformed data, or fails to distribute rotations across regions.
- Components enforce mismatched cache policies, causing verifiers to observe inconsistent key sets.
- Operators lack clarity on when to continue issuing tokens, when to serve stale keys, and when to fail closed.

This article explains how to design and execute **operational drills** for three scenarios: planned key rotation, signing key compromise, and JWKS source outages. The objective is testing coordination among issuers, verifiers, operations, security, and key custodians; measuring detection, propagation, and recovery times; and verifying that verification policies are never weakened under incident pressure.

Drills must use test issuers, test keys, and isolated environments. Never deliberately expose production private keys, disable production keys, or disrupt live JWKS endpoints serving real users.

## 2. Components and Terminology to Align

| Component | Responsibility |
| --- | --- |
| Issuer / Authorization Server | Mint tokens, select signing keys, and publish public keys |
| JWKS endpoint | Publish the set of public JWKs authorized by the issuer |
| Verifier / Resource Server | Retrieve trusted public keys, verify signatures and claims |
| KMS/HSM or key vault | Generate, protect, operate, disable, and audit key material |
| Key custodian | Manage key lifecycles and approve privileged operations |
| Operations/SRE | Monitor availability, caches, propagation, and service recovery |
| Security incident lead | Coordinate key-exposure response and define containment scope |
| JWKS cache | Snapshot of fetched keys bound to issuer and trusted key source |

Terminology:

- **Signing key:** key pair or secret used to sign JWTs.
- **Verification key:** public key or secret used to verify signatures/MACs.
- **Key rotation:** replacing an active key with a new key via an overlap procedure.
- **Key compromise:** signing private key or secret is exposed, accessed without authorization, or no longer trustworthy.
- **JWKS outage:** verifier cannot retrieve or refresh the JWK Set from the configured source.
- **Stale key:** cached key whose snapshot has exceeded normal freshness lifetime.
- **Key denylist:** independent state flagging a key identity as no longer permitted to verify tokens.
- **Propagation delay:** time required for issuer/JWKS changes to become visible across all relevant verifiers.

Each key identity must be scoped to its issuer/trust domain. Never use a bare `kid` string globally since multiple issuers can share identical strings.

## 3. Design Principles Before Running Drills

### 3.1. Trust Sources Must Be Fixed

Verifiers must obtain the JWKS URI from trusted issuer configuration or metadata bootstrapped through trusted processes. Tokens must never choose key-retrieval URLs. When fetching JWKS, verifiers must validate TLS, hostname, data source, JWK structure, and per-key policy.

### 3.2. Key Rotation Is an Ordered Transition

Routine key rotation generally requires publishing the new public key before the issuer begins signing with the new private key. During transition overlap, verifiers may need both old and new public keys to verify unexpired tokens.

### 3.3. Key Compromise Is an Emergency Event

When a private key leaks, normal overlap cannot be followed blindly. Attackers can mint forged tokens using the exposed key. Stop using the key, flag the compromised key identity, and distribute deny state to verifiers, overriding cached copies.

### 3.4. JWKS Outage Does Not Equal Key Compromise

An outage is a key-source availability issue. Key compromise is a trust failure. Both can happen simultaneously yet require distinct policies:

- During routine outages, known-good cached keys may serve within an approved stale window.
- During key compromise, cached copies of the compromised key must be rejected immediately once verifiers receive emergency state; `stale-if-error` must never preserve it.

### 3.5. Never Verify Without a Trusted Key

If a verifier lacks a matching trusted public key, it must reject the token. Never fall back to `alg: none`, try weaker algorithms, trust unauthorized embedded JWKs, or borrow keys from another issuer.

## 4. Planning and Scoping the Drill

Before every drill, document:

- Objectives and hypotheses to validate.
- Issuers, token types, audiences, and verifiers in scope.
- Current JWKS URI, cache TTL, `stale-if-error` limit, and invalidation mechanisms.
- Test key identities: issuer, `kid`, JWK thumbprint, or certificate fingerprint.
- Facilitator, operators, observers, and stop-authority owner.
- Communication channels and timeline/evidence logging locations.
- Start conditions, abort criteria, and recovery verification criteria.
- Out-of-scope systems and safeguards ensuring zero cross-impact.

Execute at two tiers:

1. **Tabletop exercise:** walk through the scenario, requiring each role to state decisions and planned actions without altering live services.
2. **Technical game day:** use test issuers, test JWKS, and staging verifiers to execute real changes and measure cache and propagation behavior.

Advance to a technical game day only after tabletop exercises confirm clear ownership, rollback procedures, and bounded blast radius.

## 5. Defining Measurement Targets

Do not ask merely "did the service come back up?" Each scenario should measure:

| Metric | Meaning |
| --- | --- |
| MTTD | Time from event start until detection |
| MTTA | Time until responsible responder acknowledges and engages |
| MTTR | Time to restore target service state |
| Key propagation time | Time until the new public key appears across all in-scope verifiers |
| Emergency revocation propagation | Time until key denylist reaches all verifiers |
| JWKS fetch success rate | Share of successful JWKS fetches |
| Cache age | Age of active JWKS snapshots |
| Unknown-kid rejection rate | Rate of tokens with unknown `kid` rejected |
| Stale-key acceptance count | Count of tokens accepted using stale keys |
| Compromised-key acceptance count | Count of tokens using a compromised key still accepted; target is 0 after emergency state arrives |
| False rejection rate | Rate of valid tokens rejected due to propagation/cache/config errors |

Set concrete SLOs/RTOs tailored to system risk. Never apply one default across all organizations; read-only APIs, payment flows, and admin operations carry distinct tolerances.

## 6. Key Lifecycle and State Model

A key can traverse logical states:

```mermaid
stateDiagram-v2
    [*] --> Generated
    Generated --> Published: public key published
    Published --> Active: issuer begins signing
    Active --> Retiring: issuer stops signing with old key
    Retiring --> Retired: old tokens expire + leeway
    Active --> Compromised: private key exposure detected
    Published --> Compromised: key exposure detected pre-activation
    Compromised --> Revoked: key denylist distributed
    Revoked --> Destroyed: key material disposal and audit complete
    Retired --> Destroyed: key material retention no longer needed
```

Actual states may vary across KMS/HSM platforms and internal processes. The key distinction is that **Retired** and **Compromised/Revoked** carry different meanings:

- Retired: the issuer stopped signing with the key, yet the old public key may still be needed to verify valid unexpired tokens.
- Compromised/Revoked: the key is no longer trusted to verify new or old tokens; reject immediately per key identity and emergency policy.

Avoid a generic "inactive" label if it obscures whether a key retired normally or suffered compromise.

## 7. Drill A — Planned Key Rotation

### 7.1. Objective

Demonstrate that the issuer can transition from an old key to a new key such that:

- Tokens are never minted with the new key before its public key is published and distributed widely enough.
- Verifiers validate old tokens throughout their remaining validity window.
- Verifiers validate new tokens once the new key is published.
- No `kid` collisions or ambiguous key selections occur.
- The old key is removed once no valid tokens still depend on it.

### 7.2. Preconditions

- Dedicated test issuer and test signing keys.
- Test JWKS endpoint matching production cache configuration.
- Recorded old key, `kid`, public key thumbprint, and max token expiration.
- Known cache TTL, refresh interval, `stale-if-error`, and push invalidation mechanism.
- Verifiers across representative regions or deployment groups.
- Visibility into JWKS version, ETag, cache age, and key selection.

### 7.3. Execution Sequence

1. Generate a new key pair in the test KMS/HSM or key service.
2. Assign a new issuer-unique `kid`; never reuse an existing `kid`.
3. Publish the new public JWK in JWKS alongside the old public key.
4. Verify the JWKS response matches the issuer, schema, and contains only public key material.
5. Wait for propagation per cache TTL/refresh policy or trigger controlled invalidation.
6. Confirm in-scope verifiers see the new key and select it by `kid`.
7. Switch the issuer to sign new tokens with the new private key.
8. Verify new tokens across all verifier groups.
9. Verify old tokens continue working during their remaining validity window.
10. Stop signing with the old key and record the timestamp of the final token signed by it.
11. Wait for the maximum lifetime of tokens mintable by the old key plus accepted clock skew.
12. Remove the old public key from JWKS, invalidate caches per policy, and confirm no verifier still relies on it.
13. Close the old key lifecycle per key-material archival/destruction and audit procedures.

### 7.4. Calculating When the Old Key Can Be Removed

If the last token signed with the old key has maximum expiration timestamp T, and verifiers allow maximum clock skew L, the earliest timestamp when that token can no longer be accepted is:

```text
oldKeyRetainUntil = T + L
```

If the system enforces maximum token lifetime D and signing with the old key stops at S, a conservative estimate is:

```text
oldKeyRetainUntil = S + D + L
```

Issuer and verifiers must share the same expiration/leeway rules. If tokens lack `exp`, carry unbounded lifetimes, or verifiers enforce extended stale policies, this simple formula does not suffice; apply explicit rules before removing keys.

### 7.5. Success Criteria

- New public key reaches all in-scope verifiers before the issuer signs with the new private key.
- New tokens verify cleanly under the exact key identity.
- Old tokens continue verifying throughout the defined overlap.
- Zero tokens verify under keys from another issuer.
- Zero duplicate `kid` collisions or multi-key ambiguities occur.
- Old key is removed only after old tokens pass their acceptance window.
- Zero JWKS refresh spikes caused by uncontrolled cache misses.

## 8. Drill B — Private Signing Key Compromise

### 8.1. Objective

Demonstrate that the organization can detect and disable a compromised key rapidly while understanding the impact on valid tokens previously issued by that key.

When a private signing key leaks, attackers can mint new tokens with mathematically valid signatures. Therefore, verifiers need a trusted signal to reject the compromised key identity. Simply stopping issuance or deleting the public key from JWKS may be insufficient while verifiers hold caches.

### 8.2. Trigger Conditions

Example detection sources:

- KMS/HSM audits showing anomalous signing calls.
- Unauthorized private key export or secret appearing in logs/repositories.
- Alerts on unusual key vault access permissions.
- Forged tokens detected bearing valid signatures from an active key identity.
- Staff or vendor reporting exposed key material.

Do not wait to verify whether an attacker already exploited the key before starting containment. The incident lead may activate emergency procedures upon credible evidence of private key compromise.

### 8.3. Response Sequence

1. Open the incident, record detection time, and identify issuer/key identity.
2. Halt all new signing operations with the suspected private key.
3. Disable or revoke key usage permissions in KMS/HSM; audit workload identities able to invoke signing.
4. Generate a replacement key pair within a controlled trust boundary.
5. Publish the new public key via configured JWKS and verify propagation.
6. Emit a key-compromise signal independent of JWKS cache: denylist by issuer and key thumbprint/identity; combine `kid` with fingerprint if needed to prevent ambiguity.
7. Distribute emergency state to all verifiers and invalidate caches holding the compromised key.
8. Confirm verifiers reject every token using the compromised key identity, including mathematically valid signatures.
9. Evaluate revoking sessions, refresh token families, or descendant tokens per threat model.
10. Investigate exposure window, key access vectors, potentially forged tokens, and accessed data/resources.
11. Rotate other credentials if they shared secrets, privileges, or affected trust boundaries.
12. Preserve evidence, protect audit trails, and complete the incident report.

### 8.4. Why Is an Independent Key Denylist Necessary Alongside JWKS?

JWKS can reside in memory or regional caches. If the issuer only deletes the key from JWKS:

- Verifiers holding older snapshots can keep using the public key.
- Isolated/offline regions may miss the update.
- `stale-if-error` caches may preserve the key past normal cache TTL.
- CDNs/proxies may serve unexpired copies.

Therefore, an emergency status channel taking precedence over stale caches is required. Key denylists can be distributed via control planes, signed configurations, or authenticated invalidation mechanisms. Verifiers must check the denylist prior to using any key, including cached keys.

Key identity should bind to issuer and public key fingerprint/thumbprint. Using `kid` alone may be insufficient if `kid` was reused or collides. Identification rules and denylist distribution channels must be defined before an incident occurs.

### 8.5. Impact on Valid Tokens

When a signing key is compromised, verifiers cannot reliably distinguish legitimate issuer-signed tokens from attacker-forged tokens signed by the same private key on signature alone. Consequently, rejecting all tokens signed by that key can disrupt legitimate users.

This trade-off must be drilled and pre-approved:

- **Security-first:** immediately reject all tokens under the compromised key; require users to re-authenticate or obtain fresh tokens.
- **Risk-segmented:** reject on sensitive endpoints first, permitting exceptions on low-risk endpoints only with independent evidence and approved policy. Never use this if token safety cannot be proven.
- **Session recovery:** revoke affected refresh token/session families and issue new tokens under the replacement key.

Never retain a compromised key solely to avoid logging users out. Availability decisions must be grounded in the threat model and approved by incident authority.

### 8.6. Success Criteria

- Signing operations using the compromised key are halted.
- Key identity is denylisted across all in-scope verifiers.
- Stale caches cannot bypass the denylist.
- Zero verifiers accept new tokens signed by the compromised key once emergency state arrives.
- Replacement key is published and used following safe procedures.
- Scope of tokens/sessions requiring revocation is evaluated.
- Audit records and evidence are preserved.

## 9. Drill C — JWKS Endpoint Outage

### 9.1. Objective

Confirm the system operates according to policy when the JWKS source is temporarily unreachable, while rejecting unknown or untrusted keys.

### 9.2. Failure Modes to Simulate

- DNS lookup failure or unroutable resolution.
- TLS handshake failure or expired endpoint certificate/hostname mismatch.
- Timeouts, connection resets, or HTTP 5xx.
- HTTP 429 rate limiting.
- Oversized responses, wrong content types, or malformed JSON.
- JWKS returning an abnormally empty `keys` array.
- CDN/proxy serving a stale snapshot.
- One region reaching JWKS while another cannot.
- JWKS outage coinciding with a scheduled issuer key rotation.

Each failure mode has distinct effects. For instance, HTTP 429 must honor `Retry-After`; malformed JSON must never overwrite a good cache; DNS/TLS errors must be distinguished from valid responses lacking a key.

### 9.3. Distinguishing Known Keys from Unknown kids

| Case | Recommended Behavior |
| --- | --- |
| Known key, cache fresh | Continue verifying per policy |
| Known key, cache stale within grace window | May use stale key if not denylisted and policy permits |
| Known key, past max-stale | Reject or enter approved degraded mode; never extend indefinitely |
| New unknown `kid`, JWKS in outage | Reject; no trust basis for the new key |
| Key identity present in denylist | Reject immediately, even if cache is fresh |
| Malformed/invalid JWKS response | Do not overwrite last-known-good snapshot |
| Valid JWKS response omitting old key | Follow key lifecycle policy; never treat an outage as excuse to keep a revoked key |

`stale-if-error` applies strictly to previously trusted keys not flagged as compromised/revoked. It never permits accepting new keys introduced by tokens.

### 9.4. Stale-Key Policy

A stale-key policy should clearly specify:

- Normal cache freshness TTL.
- Maximum duration stale keys may be used during source failures.
- Which error types trigger `stale-if-error`.
- Which keys qualify for stale use: only previously validated known keys not on any denylist.
- Which endpoints or token types qualify for grace mode.
- Conditions forcing fail-closed behavior.
- Who holds authority to adjust limits during an incident.
- Logging, metrics, and alerts when stale keys are served.

Never apply one arbitrary max-stale duration system-wide. Admin endpoints, security settings updates, or high-risk transactions may require failing closed earlier than low-sensitivity endpoints.

### 9.5. Never Replace Cache with Bad Data

Verifiers should fetch and validate a new snapshot before updating caches:

1. Verify source/issuer and TLS.
2. Check HTTP status, size, and content type.
3. Parse JSON strictly.
4. Verify `keys` structure and bound key count.
5. Validate each JWK against algorithm/key policy.
6. Replace the cache with the accepted snapshot atomically.

On fetch failures or malformed payloads, keep the last-known-good snapshot within stale policy limits. If an independent compromise signal exists, the denylist takes precedence and blocks that key even if the snapshot persists.

### 9.6. Success Criteria

- Known keys behave per configured freshness and stale policies.
- Unknown `kid` is rejected when trusted keys cannot be fetched.
- Malformed responses never overwrite good snapshots.
- Denylisted keys are always rejected even if still in JWKS or caches.
- Refresh retries do not trigger storms.
- Alerts fire when exceeding stale bounds or during JWKS outages.
- Once JWKS recovers, caches converge cleanly onto the same key set.

## 10. JWKS Cache and Refresh Policy

### 10.1. Caching Per Issuer and Key Source

Cache identity should combine issuer/trust domain and configured key-source identity. Never cache solely by `kid` since multiple issuers can reuse the same value; never use arbitrary token-supplied URLs as cache keys.

A cache entry should record:

- Issuer/trust domain.
- Configured JWKS URI.
- Snapshot version or ETag/Last-Modified.
- Successful fetch timestamp.
- Freshness TTL and max-stale deadline.
- List of key identities and thumbprints.
- Denylist/invalidation state applicable per key.

### 10.2. Conditional Requests and Refresh Controls

HTTP conditional requests (`ETag`/`If-None-Match` or `Last-Modified`/`If-Modified-Since`) reduce load when JWKS is unchanged. Verifiers should:

- Honor `Cache-Control`/TTL per agreed policy.
- Apply jitter so all instances do not refresh simultaneously.
- Use single-flight/coalescing so concurrent unknown-kid requests emit one fetch.
- Rate-limit refreshes per issuer.
- Enforce exponential backoff and retry budgets.
- Honor `Retry-After` on 429 or 503 responses where present.
- Cap timeouts and response sizes.

Never refresh JWKS on every invalid-signature request. Attackers could exploit that to cause refresh storms. Only policy-defined triggers, such as unknown `kid`, may initiate bounded refreshes.

### 10.3. Unknown-kid Cooldown

When consecutive tokens carry unknown `kid` values, the verifier may refresh once per issuer and then enter cooldown. "Key not found" outcomes may be briefly negative-cached to avoid redundant requests, yet negative caches must never hide a newly published key once the issuer publishes it. Invalidate negative caches when the JWKS version changes or cooldown expires.

## 11. Operational Decision Matrix

This matrix aligns incident leads and verifiers on uniform behavior:

| Scenario | Key Source / Cache | Verification Action | Operational Action |
| --- | --- | --- | --- |
| Normal rotation, new key published | Fresh JWKS has both old and new keys | Accept tokens under matching issuer key and policy | Monitor propagation, then switch signing |
| Rotation where verifiers do not see new key yet | JWKS/caches have not converged | Reject tokens using unknown new key | Hold issuer cutover or pause rollout |
| JWKS outage, known key fresh | Cache trusted and fresh | Continue per policy | Restore source, monitor caches |
| JWKS outage, known key stale within grace | Cache trusted but stale | Accept only if key not denylisted and policy allows | Alert, bound grace, restore JWKS |
| JWKS outage, unknown `kid` | No trusted key | Reject token | Never manually inject keys; fix source or issuer |
| Signing key compromise | Cache may still hold old key | Reject denylisted key identity | Halt signing, distribute emergency denylist, rotate key |
| Malformed JWKS response | New snapshot invalid | Keep last-known-good within stale limit; ignore bad response | Alert and investigate source |
| Denylist/control plane has not reached a verifier | Trust state un-converged | Follow high-risk policy; never claim global revocation | Isolate un-updated verifier or drain traffic |

If even one verifier has not received an emergency denylist, the system cannot declare global key revocation complete. Track confirmed rollout/invalidation acknowledgments rather than merely sending events.

## 12. Coordination Workflow and Responsibilities

A straightforward responsibility model:

| Role | Primary Responsibility |
| --- | --- |
| Incident commander | Activate, coordinate, set severity, and close incident |
| Key custodian | Halt/disable keys, mint replacement keys, confirm key lifecycle |
| Issuer owner | Switch signing keys, govern token lifetimes and issuance |
| JWKS owner | Restore endpoints, verify contents and propagation |
| Verifier owner | Cache policies, denylists, verification, and fail-closed behavior |
| SRE/Network | DNS, TLS, CDN, egress, health, and capacity |
| Security | Assess compromise, forged token scope, and evidence |
| Communications | Internal updates and approved user notifications |

Decisions requiring explicit ownership:

- Who is authorized to declare a key compromised?
- Who holds privileges to disable keys in KMS/HSM?
- Who approves emergency denylists?
- Who decides to pause token issuance?
- Who can modify stale-key grace windows during an incident?
- Who verifies all verifiers received updates?
- Who approves incident closure and lifting emergency controls?

Never let the same person alter trust policies and independently certify success on high-risk actions without independent verification.

## 13. Sample Tabletop Scenario

### Inject 1 — Unconverged Rotation

The facilitator announces the issuer published a new key, yet one verifier region still does not see the new `kid` past expected propagation time.

Questions:

- Should the issuer proceed to sign with the new key?
- How will that region's verifiers handle unknown `kid`?
- Which trusted source can be safely refreshed?
- Who holds authority to pause the rollout?
- What evidence proves all regions converged?

Expected outcome: do not cut over signing before the new key propagates sufficiently; unknown `kid` is rejected; refreshes stay bounded.

### Inject 2 — Signs of Private Key Compromise

The facilitator presents a KMS alert for anomalous signing calls plus a JWT with a valid signature and suspicious claims.

Questions:

- Who declares the incident?
- Who halts signing and disables the key?
- Which channel distributes the denylist?
- How are offline verifiers or stale caches handled?
- Which tokens/sessions require revocation?
- Must users re-authenticate?

Expected outcome: containment begins without waiting for full forensics; denylist operates independently of JWKS; every verifier confirms the compromised key is rejected.

### Inject 3 — JWKS Outage During Rotation

The facilitator announces JWKS returns HTTP 503 while the issuer prepares to switch to a new key.

Questions:

- May the issuer sign with a key unknown to verifiers?
- Are known cached keys fresh or stale?
- Does stale grace apply to sensitive endpoints?
- How are unknown `kid` requests handled?
- Could retries trigger a refresh storm?
- What conditions permit resuming rotation?

Expected outcome: never sign with an unpropagated key; known keys serve strictly under stale policy; unknown `kid` is rejected; rotation pauses until key distribution recovers.

## 14. Detailed Runbook for Rotation

Runbooks should list verifiable steps and owners:

| Step | Action | Evidence to Retain |
| --- | --- | --- |
| R1 | Generate new key in KMS/HSM | Key version, algorithm, creation timestamp, approver |
| R2 | Inspect public JWK and thumbprint | JWK metadata stripped of private material |
| R3 | Publish new key alongside old key | JWKS version/ETag and validated response |
| R4 | Wait for propagation or invalidate cache | Inventory of verifiers confirming visibility |
| R5 | Switch issuer to new key | Cutover timestamp, new `kid`, signing verification |
| R6 | Verify new tokens across all regions | Test results per verifier/region |
| R7 | Track old tokens and final expiry | Timestamp of last token signed with old key, max `exp` |
| R8 | Remove old key after retention window | Approval, JWKS snapshot, cache convergence |
| R9 | Close old key lifecycle | KMS state, audit log, destruction/archival proof |

Abort conditions:

- A critical verifier fails to observe the new public key.
- JWKS response is invalid or leaks private key material.
- New key violates algorithm/key policy.
- New tokens fail verification in any region.
- Signs of old-key compromise appear mid-rotation.

If compromise signs emerge, abort the normal rotation runbook and pivot to incident response. Never continue overlap merely because a rotation had begun.

## 15. Detailed Runbook for Key Compromise

| Step | Action | Evidence to Retain |
| --- | --- | --- |
| C1 | Open incident and identify key identity | Incident ID, issuer, `kid`, thumbprint, timestamp |
| C2 | Halt signing with suspected key | KMS/HSM deny/disable event, signing failures |
| C3 | Generate replacement key | Key version and approval |
| C4 | Publish new public key | JWKS version and propagation |
| C5 | Emit emergency denylist | Signed control-plane event/config version |
| C6 | Confirm every verifier receives denylist | Per-region/instance acks or health inventory |
| C7 | Block traffic from unconverged verifiers | Network/service routing evidence |
| C8 | Revoke impacted sessions/refresh families | Count of revoked sessions/token families |
| C9 | Investigate forged tokens and access | Timeline, audit logs, evidence chain |
| C10 | Restore service and heightened monitoring | Error rates, rejected-key counts, residual risk |

Never mark an incident "contained" merely because JWKS dropped the key. Confirm verifiers are no longer honoring cached copies and private-key signing has ceased.

### 15.1. Key Compromise When Verifiers Are Offline

Offline or network-partitioned verifiers may miss emergency denylists. Options include:

- Drain or block traffic to that verifier until it receives emergency state.
- Place the verifier in a mode rejecting tokens under potentially compromised keys.
- Use an independent, authenticated control plane with retry/ack for state delivery.
- Define a hard maximum time-to-revoke with automated action upon expiry.

If a verifier cannot prove receipt of the denylist, you cannot assert system-wide key invalidation.

## 16. Detailed Runbook for JWKS Outages

### 16.1. Fault Triage

Pinpoint where the failure occurs first:

- DNS/resolver.
- TLS/certificate/hostname.
- Network route, firewall, proxy, or egress.
- CDN/cache.
- JWKS origin/application.
- HTTP rate limits or capacity.
- Malformed JWKS content or policy validation failure.

Never alter trust policies to work around transient network errors. For example, never disable TLS verification or allowlist arbitrary hosts just to restore JWKS fetches.

### 16.2. Remediation Sequence

1. Confirm scope: affected issuers, endpoints, regions, and verifiers.
2. Check endpoint health with approved diagnostic tools without sending production tokens to debug utilities.
3. Inspect DNS, TLS, HTTP status, response size, and JWKS schema.
4. Check cache ages across verifiers and identify which keys remain fresh.
5. Apply approved stale-key policy; never manually extend max-stale unilaterally.
6. Reject unknown `kid` when trusted public keys cannot be fetched.
7. Reduce refresh concurrency, enable backoff, and honor `Retry-After`.
8. Remediate origin/CDN/DNS/TLS or network paths.
9. When the endpoint recovers, validate the fresh JWKS snapshot before updating caches.
10. Monitor cache convergence, unknown-kid rejections, and false rejections.
11. Exit grace mode once normal freshness resumes.

### 16.3. When Outages Coincide with Key Rotation

Issuers must never begin signing with a new key without proof its public key has propagated. If the issuer switched too early:

- Stop issuing tokens with keys unknown to verifiers.
- If the new private key is uncompromised, retain it and wait for JWKS recovery; do not mint extra keys merely due to the outage.
- If tokens were already minted with it, log scope and lifetime; permit verification only once verifiers receive the public key from a trusted source.
- Never inject public keys via headers/tokens or unapproved channels.

## 17. Recovery and Rollback Planning

Rollbacks must match the incident type:

| Incident | Can You Roll Back to Old Key? | Conditions |
| --- | --- | --- |
| Rotation fails before signing with new key | Usually yes | Old key uncompromised and still trusted |
| Rotation fails after issuing tokens with new key | May require keeping both public keys | Never remove new key before new tokens expire or are revoked |
| Old key compromised | No | Never revert signing or verification to a compromised key |
| New key misconfigured but uncompromised | Can revert to old key | Old key remains safe, unrevoked, and policy-compliant |
| JWKS outage | Not a key rollback | Restore JWKS source and enforce cache policy |

Never treat rollback as blindly restoring an old config file. Account for tokens already issued per key, compromise state, denylists, and verifier caches.

## 18. Observability, Alerting, and Evidence

Operational dashboards should include at minimum:

- JWKS fetch successes/errors by issuer and region.
- HTTP status, latency, and DNS/TLS failure categories.
- JWKS snapshot age, ETag/version, and valid key count.
- Cache freshness and stale usage.
- Unknown `kid` counts and refresh cooldown activity.
- Token verification failures by reason category.
- Key denylist version and propagation acknowledgments.
- Signing operations by key identity.
- Key activation, retirement, and revocation timestamps.

Alerts should trigger when:

- JWKS becomes unreachable beyond threshold.
- Caches approach max-stale limits.
- Abnormal surges in unknown `kid` occur.
- JWKS responses shift unexpectedly in key count or key types.
- Key denylist fails to reach a verifier within target time.
- KMS/HSM records anomalous signing activity or unauthorized key export.
- Any verifier accepts a denylisted key identity.

Never put raw JWTs, private keys, or plaintext claims in monitoring metrics/logs. Use controlled issuer identifiers, key fingerprints, reason codes, and correlation IDs.

## 19. Safeguards to Prevent Drills from Causing Real Incidents

Key-compromise drills closely resemble real incidents. Enforce:

- Disposable test keys and isolated test issuers.
- Execute strictly in staging or isolated game-day environments.
- Use simulated JWKS endpoints or bounded fault injection.
- Never probe real internal metadata endpoints or services during SSRF/JWKS tests.
- Assign a kill switch and independent facilitator.
- Verify zero production routes, credentials, or keys are referenced.
- Use fake tokens and synthetic subjects.
- Purge test keys, caches, tokens, and fixtures afterward per cleanup procedures.
- Record all changes and restore baseline test state.

If a test accidentally impacts production, halt the drill immediately, declare a real incident, and preserve evidence; never push through to finish the script.

## 20. Technical Test Scenarios

| ID | Scenario | Expected Result |
| --- | --- | --- |
| ROT-01 | Publish new key prior to signing | Verifiers see new key before cutover |
| ROT-02 | New token uses new key after propagation | Verifies cleanly |
| ROT-03 | Old token during overlap | Verifies cleanly via old key |
| ROT-04 | Remove old key prior to max exp + leeway | Test catches false rejections |
| ROT-05 | Two issuers share identical `kid` | Keys never confused across issuers |
| CMP-01 | Halt signing with compromised key | KMS/HSM rejects new signing requests |
| CMP-02 | Denylist reaches verifiers | Key rejected despite cached public key |
| CMP-03 | Offline verifier misses denylist | Traffic isolated or safe policy engaged |
| CMP-04 | Forged token signed with exposed test private key | Rejected once denylist takes effect |
| JWK-01 | JWKS timeout with fresh cache | Known keys continue per policy |
| JWK-02 | JWKS outage with stale cache in grace | Only non-denylisted known keys allowed |
| JWK-03 | Unknown `kid` during JWKS outage | Rejected |
| JWK-04 | Malformed JWKS JSON | Last-known-good snapshot preserved |
| JWK-05 | JWKS returns 429 | Backoff and `Retry-After` honored |
| JWK-06 | JWKS recovers | Caches converge and freshness restores |
| JWK-07 | Outage coincides with rotation | Issuer pauses cutover to unpropagated key |
| SEC-01 | Denylist and `stale-if-error` both apply | Denylist takes precedence |
| SEC-02 | Refreshes triggered by many unknown `kid` values | Single-flight/rate limit stops refresh storm |

## 21. Operational Readiness Checklist

- [ ] Complete inventory of issuers, JWKS URIs, verifiers, and key identities.
- [ ] Documented procedures to generate keys, publish public keys, switch signing, and retire keys.
- [ ] Consistent maximum token lifetimes and clock skew across systems.
- [ ] Rule retaining old keys until final tokens pass their acceptance window.
- [ ] `kid` never reused within an issuer, and caches properly namespaced.
- [ ] Key denylist operates independently of JWKS for compromises.
- [ ] Emergency denylist uses authentication, versioning, acknowledgments, and retries.
- [ ] Verifiers check denylists prior to using cached keys.
- [ ] Stale-key policy defines freshness TTL, max-stale, scope, and fail-closed thresholds.
- [ ] Unknown `kid` rejected when trusted keys are unavailable.
- [ ] JWKS fetches enforce timeouts, response-size limits, backoff, and rate limits.
- [ ] Caches update only after new snapshots validate cleanly.
- [ ] Dashboards track cache age, fetch health, key propagation, and denylist propagation.
- [ ] Named owners assigned for disabling keys, emergency revocations, and closing incidents.
- [ ] Periodic tabletop exercises and technical game days run with test keys.
- [ ] Abort criteria, rollback paths, and isolation procedures ready for non-converging verifiers.
- [ ] Stale caches never serve compromised keys.
- [ ] Post-exercise reviews assign action owners and remediation deadlines.

## 22. Self-Check Questions

**Question 1.** Why must the new public key be published before the issuer starts signing with the new private key?

**Answer:** So verifiers can retrieve and trust the public key before receiving new tokens; switching too early causes un-converged verifiers to reject valid tokens.

**Question 2.** Why must the old public key stay published after the issuer stops signing with it?

**Answer:** Previously issued tokens may remain valid. The old key must stay until the last token passes its acceptance window, including clock skew.

**Question 3.** Why is deleting a compromised key from JWKS insufficient?

**Answer:** Verifiers, CDNs, or proxies may hold cached copies. An independent emergency denylist/invalidation with confirmed delivery across all verifiers is required.

**Question 4.** Can `stale-if-error` be used for a compromised key?

**Answer:** No. Denylist or compromise state must override cache freshness and stale policies.

**Question 5.** During a JWKS outage, if a token arrives with an unknown new `kid`, what should the verifier do?

**Answer:** Reject the token because no trusted public key exists to verify it. Never extract keys from tokens or unauthorized sources.

**Question 6.** If JWKS returns malformed JSON, how should the cache react?

**Answer:** Never overwrite the last-known-good snapshot with the bad response; retain cache strictly within stale policy limits and alert.

**Question 7.** When is rolling back to an old key permitted?

**Answer:** Only when the old key is uncompromised, unrevoked, and still trusted by policy. Never roll back to an exposed key.

**Question 8.** What conditions allow declaring a key compromise globally contained?

**Answer:** Signing with that key has stopped, the denylist has been received and acknowledged by all in-scope verifiers, stale caches cannot bypass the denylist, and unconverged verifiers are isolated.

## 23. Reference Standards

- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWK/JWKS structure and key attributes.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): JOSE signatures and related headers.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): claims such as issuer, audience, and expiration.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): algorithm, issuer, and safe key-handling constraints.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP caching, conditional requests, and response semantics.
- [RFC 7638 — JSON Web Key (JWK) Thumbprint](https://www.rfc-editor.org/rfc/rfc7638): generating thumbprints to identify JWKs.
- [NIST SP 800-57 Part 1 Rev. 5 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): key lifecycle management and compromise handling.
- [NIST SP 800-61 Rev. 3 — Incident Response Recommendations and Considerations for Cybersecurity Risk Management](https://csrc.nist.gov/pubs/sp/800/61/r3/final): organizing and coordinating incident response.

**Key takeaway:** Routine rotation requires publishing first, cutting over second, and retaining old keys until final tokens expire. Compromise requires halting signing and denylisting the key identity independently of JWKS/caches. JWKS outages may serve known-good stale keys inside an approved grace window, yet unknown `kid` must be rejected and stale caches must never override compromise status.
