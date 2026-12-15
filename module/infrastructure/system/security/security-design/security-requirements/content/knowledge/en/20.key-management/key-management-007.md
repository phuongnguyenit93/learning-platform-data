# Key revocation

## 1. Key revocation is withdrawing an authorization

Key revocation is the declaration that a key, key version, or related trust binding is no longer permitted for use within a defined scope.

Causes may include:

- Key material was exposed or is suspected of exposure.
- A workload holding usage rights is no longer trusted.
- A relationship with a partner or principal has ended.
- A key was issued for the wrong purpose or wrong identity.
- A cryptographic profile is no longer permitted.
- Policy requires terminating a right earlier than planned.

Crucially, revocation is not merely writing a `REVOKED` status into a database. The decision must take effect wherever that key is used or trusted.

In security requirements design, answer:

> What is being revoked, which operations are prohibited, at which points, and within how long after an authoritative decision?

### 1.1. Two distinct goals

It may be necessary to:

1. Prevent systems controlled by the organization from continuing to use a key.
2. Prevent relying parties from continuing to accept data authenticated by a key or certificate.

For example, disabling a signing key in KMS can block workloads from calling the signing service. Yet if the raw private key leaked externally, anyone holding a copy can still compute signatures.

Therefore, response requires both blocking usage in infrastructure and updating trust decisions on the verification side. No internal API erases knowledge of a key another party already obtained.

### 1.2. Scope must be specific

A request to "revoke all partner keys" may cover multiple objects:

- A principal's permission to call the key service.
- A key version in KMS.
- An HMAC shared secret.
- An X.509 certificate.
- A public key in a trust list.
- An alias pointing to an affected version.
- Credentials or sessions minted via that key.

Identify each type and its dependencies. Revoking one item does not automatically invalidate the others.

## 2. Distinguish revocation from related operations

| Operation | Purpose | What does not happen automatically |
|---|---|---|
| Expiration | Ends a pre-planned validity period | Does not react early to an incident |
| Retirement | Stops creating new protection in normal lifecycle | Does not necessarily forbid processing old data |
| Rotation | Switches new operations to another key/material | Does not automatically make old keys untrusted |
| Disable | Blocks operations in a management system | Does not erase all copies of material |
| Revocation | Withdraws usage permission or trust binding per scope | Does not automatically destroy data or all key copies |
| Destruction | Eliminates material per mechanism and scope | Does not recall data already read beforehand |

### 2.1. Revoking a grant vs. revoking a key

If one workload is compromised yet the key was never exported and still serves other workloads, the decision may be revoking that workload's permissions.

If key material leaked, removing one principal's grant is likely insufficient. Evaluate every party able to use the material or trust outputs it produced.

Designs must match response to the situation. Do not assume every incident requires immediately deleting a key protecting long-retained data.

### 2.2. Suspected compromised keys differ from routinely retired keys

A retired key may still decrypt old data under defined conditions.

For a compromised key, data encrypted or authenticated under it requires deeper impact assessment. Never preserve normal acceptance paths merely for "old data compatibility."

A dedicated recovery or investigation flow may exist, yet that must be a separately controlled privilege—not an automatic fallback for ordinary requests.

### 2.3. Certificate revocation differs from deleting a private key

Revoking a certificate announces that an identity–public key binding is no longer accepted under PKI policy.

Deleting a private key on one host does not notify relying parties. Conversely, a revoked certificate does not make private key copies vanish.

When incidents involve certificates, design key/certificate replacement, endpoint updates, and revocation status distribution together.

## 3. Threat model and enforcement points

### 3.1. Paths that may continue using a key

A system may include:

```text
Key management control plane
    → KMS/HSM
    → workloads with caches
    → background tasks
    → verifiers in other services
    → external clients or partners
```

Individual points may retain:

- Key material.
- Wrapped data keys.
- Public keys.
- Certificates.
- Prior verification results.
- Cached permissions or `ACTIVE` states.
- Sessions established prior to revocation.

Requirements that merely update a central database will fall short if these points can keep operating independently.

### 3.2. Inventory by capability, not just service name

Distinguish:

| Component | What can it do post-incident? |
|---|---|
| Workload calling KMS only | Depends on key service permissions and state |
| Workload already holding plaintext DEK | May still use local material depending on controls |
| Verifier holding public key | May keep verifying if trust policy has not changed |
| Partner holding shared secret | Can generate MACs outside organization infrastructure |
| Already-established session | May not re-check key state on every operation |
| Backups holding material | Can reinstate old states if uncontrolled |

These capabilities dictate revocation enforcement points and latency.

### 3.3. Example of disabling a managed key

[AWS KMS key enable/disable documentation](https://docs.aws.amazon.com/kms/latest/developerguide/enabling-keys.html) states that a disabled key cannot be used for operations through the service according to its state and consistency model; yet data already protected by data keys is unaffected until KMS is needed again.

The design implication is accounting for data keys already held elsewhere. Disabling a KEK does not mean every in-memory DEK lost usability.

This illustrates one platform rather than asserting every KMS shares identical state models or propagation delays.

## 4. Identifying revocation targets

### 4.1. Use immutable references

An alias can change targets. If a revocation command names only an alias, the effect can vary depending on when resolvers read it.

Specify an appropriate immutable target:

- Key version reference.
- Platform-specific key material identity.
- Certificate issuer and serial or corresponding identifier.
- Specific trust binding.
- Grant/principal/operation to revoke.

Aliases can be recorded to aid investigation, yet should not be the sole anchor when scope targets a specific version.

### 4.2. Identical material under multiple names

If raw material was imported in multiple places or has multiple copies, revoking one key object does not automatically cover the others.

Inventories must help locate:

- Related copies or imports.
- Replicas.
- Environments or workloads sharing usage.
- Certificates containing the same public key.
- Distributed trust stores or key sets.
- Recovery systems capable of bringing the material back.

Renaming a `keyId` does not make compromised material trustworthy again.

### 4.3. Operation scope

A decision should specify:

```text
Target: specific key version
Prohibited operations: all normal usage
Reason: suspected material exposure
Scope: production and related replicas
Exceptions: none in normal business paths
Recovery flow: separate approved privilege if needed
```

In another scenario, scope might cover only `generate-MAC` for one integration or `decrypt` permission for one workload.

Never use the single word "revoked" without defining its impact on related operations.

## 5. Authoritative sources and decision history

### 5.1. Who is authorized to revoke?

Revocation can cause service disruption or data inaccessibility. Arbitrary requests must not be permitted to alter key states.

Define:

- Identities authorized to initiate.
- Approval levels per revocation type.
- Emergency mechanism, if any.
- Conditions for invoking emergency paths.
- Post-action audit and verification.
- Who may restore or replace.

Not every event can wait for a lengthy workflow. Yet emergency paths still require clear authority and evidence.

### 5.2. Decision record

A logical event may include:

```json
{
  "revocationId": "revocation-example-007",
  "targetType": "KEY_VERSION",
  "targetReference": "immutable-version-reference",
  "policyEpoch": 18,
  "reason": "SUSPECTED_COMPROMISE",
  "scope": "NORMAL_OPERATIONS",
  "decisionReference": "incident-reference"
}
```

This is illustrative metadata, not a complete API command.

Decision timestamp, expected effective time, actor, and approval reference may also be required per policy. Never put key material into revocation events.

### 5.3. Prevent stale messages from restoring ACTIVE state

A consumer may receive events out of order:

```text
Epoch 18: REVOKED
Epoch 17: ACTIVE arrives late
```

It must never apply the older message to re-enable the key.

Version/epoch mechanisms or authoritative state are required to detect rollback. A self-asserted timestamp is insufficient without source authentication and ordering rules.

When missing events or gaps are detected, consumers must resynchronize per design. Never assume "haven't seen a revoke yet" means "definitely still active."

### 5.4. Protect distribution channels

Revocation events may travel over brokers or APIs. Those channels require source authentication, integrity, and authorization controls.

A forged event can cause denial of service. A dropped event can perpetuate unauthorized access. Thus, the revocation plane is itself a security asset, not merely an operational topic.

## 6. Revocation latency and cache limits

### 6.1. Define start and end timestamps

An illustrative target:

```text
Within at most 60 seconds from when an authoritative revocation decision
is recorded, new operations within the prohibited scope must be rejected.
```

The number is only an example. Systems must choose deadlines matching real risk and architecture.

Clarify:

- Decision timestamp—not confused with when suspicion began.
- Operations measured.
- In-scope nodes and regions.
- How a new request is defined.
- Behavior for in-flight requests.
- Paths unable to meet the deadline, such as offline clients.

Without stating scope, a "60-second revocation" SLO might be reported met while one region still accepts the key.

### 6.2. Separate detection, decision, and propagation

Evaluate:

```text
Incident detection interval
    + decision-making interval
    + distribution and enforcement interval
```

Optimizing propagation cannot make up for a key remaining exposed for days before detection.

Operations must know each interval to assess exposure and improve the right bottleneck. Never equate API call completion time with total revocation time.

### 6.3. TTL sets an upper bound on allowed staleness

If a verifier caches `ACTIVE` state for 5 minutes without invalidation, it cannot commit to stopping acceptance within 60 seconds of a new decision.

Required mechanisms may include:

- Shorter TTLs.
- Push invalidation with fallback.
- Bounded-duration leases.
- Online status lookup for sensitive operations.
- Dedicated policy for disconnected operation.

These mechanisms carry availability and performance costs. Requirements must make explicit choices rather than promising instant revocation.

### 6.4. No response does not mean healthy state

If the status service fails, the result is indeterminate or relies only on caches within permitted freshness.

For sensitive paths in the example model, policy might be:

```text
Fresh ACTIVE status → continue other checks
REVOKED status → reject
Missing or stale → reject/controlled interruption
```

Another product may have a separately evaluated degraded mode. However, never silently fail-open, turning network errors into indefinite permissions.

### 6.5. Material caches differ from status caches

An expired status cache is easy to refresh. A raw key or unwrapped DEK residing in-process can still be used without calling the status service.

Know who holds material and constrain its usage layer. Removing a key from a metadata map does not prove other copies were revoked.

## 7. Java example: gate rejecting stale or revoked states

The Java 17+ example below models a step blocking normal usage. Snapshots must come from a trusted policy source, not client-supplied JSON.

```java
import java.time.Instant;
import java.util.Objects;

public final class RevocationGate {
    public enum Status {
        ACTIVE,
        REVOKED,
        UNKNOWN
    }

    public enum Decision {
        PASS_THIS_GATE,
        REJECTED_STATUS,
        STALE_SNAPSHOT,
        REFERENCE_MISMATCH,
        POLICY_ROLLBACK
    }

    public record Snapshot(
            String immutableVersionReference,
            Status status,
            long policyEpoch,
            Instant freshUntil
    ) {
        public Snapshot {
            Objects.requireNonNull(immutableVersionReference);
            Objects.requireNonNull(status);
            Objects.requireNonNull(freshUntil);

            if (immutableVersionReference.isBlank() || policyEpoch < 0) {
                throw new IllegalArgumentException(
                        "Invalid status snapshot"
                );
            }
        }
    }

    private RevocationGate() {
    }

    public static Decision evaluate(
            String expectedVersionReference,
            long minimumKnownEpoch,
            Snapshot snapshot,
            Instant now
    ) {
        Objects.requireNonNull(expectedVersionReference);
        Objects.requireNonNull(now);

        if (minimumKnownEpoch < 0) {
            throw new IllegalArgumentException(
                    "Invalid policy epoch"
            );
        }

        if (snapshot == null) {
            return Decision.STALE_SNAPSHOT;
        }

        if (!expectedVersionReference.equals(
                snapshot.immutableVersionReference()
        )) {
            return Decision.REFERENCE_MISMATCH;
        }

        if (snapshot.policyEpoch() < minimumKnownEpoch) {
            return Decision.POLICY_ROLLBACK;
        }

        if (snapshot.status() != Status.ACTIVE) {
            return Decision.REJECTED_STATUS;
        }

        if (!now.isBefore(snapshot.freshUntil())) {
            return Decision.STALE_SNAPSHOT;
        }

        return Decision.PASS_THIS_GATE;
    }
}
```

### 7.1. Meaning of the example

- Reference must match the expected version.
- `UNKNOWN` status is never treated as `ACTIVE`.
- Stale `ACTIVE` snapshots are never reused past freshness.
- An epoch older than the minimum known milestone is rejected.
- `REVOKED` is never re-enabled merely because the status service stops responding.
- `freshUntil` is an exclusive upper bound.

### 7.2. What the code does not guarantee on its own

`minimumKnownEpoch` is meaningful only if supplied by a trusted mechanism. A local "latest known" milestone does not prove the broader system has no newer decision.

`freshUntil` must be issued per cache policy and managed time; callers must never pick a far-future bound themselves.

`PASS_THIS_GATE` is not `ALLOW` for the whole operation. The system still needs checks on workload, operation, tenant, key purpose, profile, and actual provider.

The snippet does not provide atomicity between checking the snapshot and running the cryptographic operation. Requests can run concurrently with revocation; in-flight policy must be addressed in execution architecture.

### 7.3. Do not turn logic into fallbacks

Never add branches like:

```text
If snapshot fails then use cached key indefinitely
If revoked then try old alias
If verification denied then skip status check
```

Those paths defeat revocation even while `evaluate` still sits in the codebase.

## 8. Certificate revocation and public-key trust

### 8.1. Certificates can be revoked prior to expiration

A certificate still within its validity window is not guaranteed accepted until its final day.

[RFC 5280](https://www.rfc-editor.org/rfc/rfc5280.html#section-3.3) describes certificate revocation and CRLs: signed status structures checked within appropriate certificate and issuer scope.

Do not merely extract a serial number and compare it against an unverified list. Issuer, scope, signature, and freshness all matter.

### 8.2. CRLs and freshness

CRLs distribute status via periodic publications. Effectiveness at relying parties therefore depends on issuance cycle, re-fetch, and caching.

PKI requirements must specify:

- Which certificates are checked.
- Accepted status sources.
- Maximum freshness.
- How signatures and scopes are verified.
- Behavior when data is missing or stale.
- Download, parsing, and caching limits.

Never claim "we have a CRL so revocation is instant."

### 8.3. OCSP and distinct statuses

OCSP supplies `good`, `revoked`, or `unknown` statuses per protocol. `good` does not replace full certificate validation; `unknown` does not mean `good`.

Recipients must verify the response matches the certificate, has an authorized signer, and satisfies policy time bounds. These requirements are detailed in [RFC 6960](https://www.rfc-editor.org/rfc/rfc6960.html), particularly Sections 2 and 3.2.

Never accept a response solely because it contains the string `good`. Signature, binding, and freshness must be verified via a proper implementation.

### 8.4. Losing connectivity to status services

Separate:

| Situation | Meaning |
|---|---|
| Verified status is revoked | Trust binding rejected per policy |
| Verified status is good and fresh | Can proceed with remaining checks |
| Response unknown | This source cannot determine status |
| Timeout or network error | Fresh result not obtained |
| Invalid signature or stale response | Do not use as trustworthy status |

Whether caches may be used or rejection is required depends on published policy and risk. Never collapse all cases into a single boolean `notRevoked=true`.

### 8.5. Trust anchors and key pinning

A configured root/trust anchor should not be handled identically to an ordinary leaf certificate in all situations.

When a trust anchor or pin is affected, client trust configuration or software updates may be necessary. Do not assume a leaf CRL invalidates trust in an already-installed root.

Applications pinning keys must also plan pin replacement and revocation. Without a client update channel, revocation latency commitments are constrained accordingly.

## 9. Verifiers, tokens, and established connections

### 9.1. Already-distributed public keys

A verifier may retain a previously downloaded public key. Removing a key from the distribution endpoint does not automatically notify all caches.

Requirements must specify:

- Key cache and TTL.
- How trust sets update.
- How revoked keys are signaled.
- Behavior for keys no longer in the allowed set.
- Handling stale metadata when offline.

A key may still verify signatures mathematically yet no longer be policy-accepted.

### 9.2. Previously issued credentials or tokens

Revoking a signing key can affect many already-signed credentials, yet is not automatically identical to revoking an individual token or session.

Define the goal:

- Reject all messages under the key.
- Reject specific tokens.
- Block a principal or session.
- Retain certain historical evidence under dedicated policy.

Do not treat an `issuedAt` field signed by the compromised key itself as independent proof that a message predated the incident. Anyone holding the private key can fabricate timestamps.

### 9.3. Existing connections

A TLS/mTLS connection or application session may have been established prior to the revocation decision.

Never assume updating certificate or key status automatically closes every active connection.

If ongoing activity must be bounded, policy may require:

- Finite connection lifetimes.
- Re-checking permissions at sensitive operations.
- Identity-based session termination mechanisms.
- Explicit rules for reconnect or resumption.
- Distinguishing transport sessions from application sessions.

Mechanisms must be verified against the real stack. Evidence must inspect existing connections, not only new handshakes.

### 9.4. In-flight requests and commit boundaries

Decide whether requests started before revocation finishes may complete.

For example:

- A short read might be allowed to finish per policy.
- A signing or sensitive grant operation may require a fresh check at the issuance boundary.
- A queued job needs re-evaluation at execution time.
- A generated artifact may still need permission verification at download time.

Never promise pre-commit checks without proper race-prevention coordination. Define the consistency model and enforceable latency.

## 10. Recovering post-revocation without losing data

### 10.1. New keys for new activity

A plan may:

1. Halt normal use of the affected key.
2. Prepare a new key from a trusted source.
3. Grant permissions and update workloads.
4. Verify new operations use the new key.
5. Handle old data and evidence per risk assessment.
6. Maintain revoked status on the old target.

Do not switch an alias and delete traces of the old key from inventory; you still need to know which data and parties were involved.

### 10.2. Data encrypted under old keys

Revoking usage permissions does not always mean immediately destroying material.

If data still needs recovery, a restricted workflow may decrypt and re-encrypt under controls. That flow requires dedicated permissions, logs, limits, and validation.

If material leaked, re-encrypting current data does not restore confidentiality to old ciphertexts already copied by outsiders.

With symmetric authenticated mechanisms, a compromised key can also forge data carrying valid tags. Recovery plans must not assume every successfully decrypted record is guaranteed authentic original data.

### 10.3. Historical signatures or MACs

Evaluating old evidence must rest on policy, trusted timestamps, and appropriate corroborating evidence.

Do not apply a blanket rule:

```text
All signatures before the revocation date are valid
```

if that timestamp is solely a claim producible by the compromised key.

Likewise, do not delete public keys needed for investigation by default. Public material and metadata may need retention for historical analysis while no longer accepted for new activity.

### 10.4. Prevent reinstating revoked permissions

Configuration backups or policy databases may contain old `ACTIVE` states.

On restore, the system must reconcile authoritative revocation state or current policy epoch before serving traffic.

Never let a disaster recovery workflow silently re-accept a compromised key merely because a snapshot predated the incident.

### 10.5. Can keys be un-revoked?

Distinguish temporary operational suspension from permanent revocation due to compromise.

If a platform permits re-enabling a disabled key, that action does not restore trust in exposed material. It may be appropriate only within a restricted recovery flow.

Restoring permissions must be a fresh authoritative decision, never a side effect of a retry or startup script.

## 11. Translating decisions into security requirements

### 11.1. Vague requirement

> The system must support rapid key revocation.

This statement lacks target, operations, timeframe, and enforcement points.

### 11.2. Scope requirement

> Every revocation decision must specify an immutable target, prohibited operations, reason, authoritative timestamp, and workload/verifier scope. Aliases must not serve as the sole anchor when a decision targets a specific version or material.

### 11.3. Effectiveness requirement

> Within the published timeframe, new operations in scope must be rejected across all inventoried enforcement points. Caches, local key material, and existing sessions must have corresponding policies; compliance must not be claimed solely from control-plane readback.

### 11.4. Unknown-state requirement

> When sufficiently fresh status is unavailable, sensitive paths must not automatically allow normal usage. If a product has a degraded mode, its scope and time limits must be separately defined and verified, with no unbounded fallbacks.

### 11.5. Evidence and audit requirement

> Every revocation action records actor, target, policy version, decision, and outcome. The system retains state evidence alongside behavioral verification from representative regions/workloads. Logs contain no raw keys, plaintext, or unnecessary credentials.

### 11.6. Recovery requirement

> Revoked keys must not return to active duty via restores, stale events, or alias changes. Data recovery flows using old keys, if needed, are separately controlled privileges and do not reopen normal business paths.

### 11.7. Traceability template

```text
ID: KEY-REVOKE-01
Assets:
    key material, cryptographic permissions, and trust bindings
Target:
    immutable version/binding/grant
Trigger:
    authoritative decision per incident or policy
Effectiveness:
    concrete operations and timeframe
Enforcement points:
    key service, workloads, verifiers, and relevant caches
In-flight:
    rules for running requests/jobs
Recovery:
    no automatic trust restoration
Evidence:
    control-plane state + data-plane rejection
```

## 12. Risk matrix and acceptance evidence

| Risk | Control | Evidence |
|---|---|---|
| Alias revoked yet material still used | Immutable target and copy inventory | Related references create no bypass |
| Control plane changed yet cache stays ACTIVE | Freshness, invalidation, and SLO | New operations blocked within timeframe |
| Unwrapped DEK continues to be used | Material cache management | Local behavior fits revocation commitment |
| Stale ACTIVE event arrives late | Policy version/epoch | Status never downgraded to older version |
| Network error treated as good | Explicit UNKNOWN handling | No out-of-policy fail-open |
| Unexpired certificate already revoked | Status checks per PKI policy | Revoked certs rejected for new use |
| Public key cache un-updated | Trust set lifecycle | Verifiers stop accepting on deadline |
| Old sessions retain permissions | In-flight/session policy | No activity outside published bounds |
| Restore re-enables key | Reconcile revocation authority | Stale snapshots never re-grant rights |
| Immediate deletion loses data | Separate revoke and destroy | Recovery/retention handled with controls |
| Spoofed revocation disrupts service | Control-plane auth and authorization | Unauthorized actors/events rejected |

## 13. Verification design

The scenarios below are implementation criteria, not executed test results for a specific system.

### 13.1. Measuring effectiveness on real paths

Using synthetic keys and data in a controlled environment:

```text
T0: revocation decision recorded
T1: control plane reports corresponding state
T2...Tn: workloads/verifiers begin rejecting new operations
```

Compare the last in-scope timestamp against the SLO. Do not measure only one node next to the control plane.

Document clearly:

- Identity and operation tested.
- Version or binding.
- Region and workload type.
- Relevant snapshot/cache state.
- Whether the request started before or after the cutoff.
- Result and side effects.

### 13.2. Caches and network partitions

Cover:

- Valid `ACTIVE` cache at revocation time.
- Push events arriving normally.
- Missed push events.
- Cache expired while status service errors.
- Node goes offline then returns.
- Stale or duplicate events.
- Clock skew within policy limits.
- Unwrapped or locally held material.

Results must match the published effectiveness model. If a cache usage window exists, report that exact window rather than claiming "instant."

### 13.3. Stateful PKI checks

| Scenario | What to verify |
|---|---|
| Unrevoked, policy-valid certificate | Normal path still works |
| Revoked certificate | Rejected for new use within scope |
| Stale or invalid-signature CRL | Not used as trustworthy status data |
| OCSP response mismatching certificate | Reject that response |
| Unauthorized OCSP signer | Do not trust status |
| OCSP unknown or timeout | Behave per policy; never auto-convert to good |
| Trust anchor changed | Trust store/clients update per plan |
| Already-established old connection | Behaves per session policy |

Never disable certificate validation to make a test "pass past errors." That eliminates the exact control under evaluation.

### 13.4. In-flight, jobs, and side effects

Test:

- An operation running while the decision is recorded.
- A job created before yet executing after revocation.
- Retries of a rejected request.
- Migration tasks using the old key.
- A generated artifact not yet downloaded.
- Two policy changes occurring close together.

Inspect business state and side effects, not merely response codes. A call returning an error that already issued a signature, plaintext, or new grant may fail requirements.

### 13.5. Restore and permission reinstatement

In test environments:

- Restore a snapshot carrying an old `ACTIVE` status.
- Boot a workload with an old trust set.
- Recover a replica that missed the revocation.
- Change an alias after the decision.
- Replay an old event.
- Execute an authorized re-enable procedure if policy allows.

Passing requires no path automatically flips a revocation decision back to `ACTIVE`. Permitted recovery actions must generate a fresh decision with matching scope and audit.

### 13.6. Administrative privilege failure tests

Verify:

- Workloads with key usage rights alone cannot revoke other keys.
- Unauthorized actors cannot create decisions.
- Forged messages are not trusted by consumers.
- Changing target or epoch outside policy is detected.
- Emergency rights are bounded and recorded.

Revocation protects the system, yet can also serve as a disruption vector if the control plane is unprotected.

## 14. Operations and incident response

### 14.1. Runbooks by key type

A runbook requires:

- Identifying target and owner.
- Halting related operations.
- Distributing status.
- Verifying across regions/workloads.
- Replacing keys or trust bindings.
- Handling legacy data.
- Preserving evidence without leaking secrets.
- Assessing recoverability and later destruction.

Never just run one disable command and consider the incident closed.

### 14.2. Meaningful metrics

Track:

- Time from decision to each enforcement point.
- Unacknowledged nodes or stale snapshots.
- Operations using revoked targets.
- Key service/status service unavailability.
- Verifiers still using stale trust sets.
- Sessions/jobs outside policy windows.
- Epoch rollback or gap events.
- Recovery flows using old keys.

Never log raw keys or plaintext into diagnostic logs. Key references and incident details also require proper access controls.

### 14.3. Do not equate acknowledgment with effectiveness

A consumer ACK proves a communication step occurred. It does not prove all related threads, caches, providers, or processes blocked the operation.

Combining ACKs, readbacks, and synthetic behavioral probes may be needed. Verification methods must fit risk and cost rather than picking whichever signal is easiest to collect.

### 14.4. Periodic drills

A rarely exercised revocation mechanism can break when genuinely needed. Drills using test keys help uncover:

- Missing inventory.
- Excessive copies.
- Caches exceeding SLOs.
- Broken emergency permissions.
- Clients lacking update channels.
- Restores recreating stale states.
- Runbooks lacking clear owners.

Results should drive requirement or architectural adjustments, not merely check off that a drill ran.

## 15. Common mistakes

### 15.1. Treating rotation as revocation

A new key does not make verifiers stop trusting the old key. Acceptance status must be decided and distributed explicitly.

### 15.2. Treating KMS disable as deleting all copies

Material or DEKs held elsewhere may remain usable. Promised scope must match actual inventory and mechanisms.

### 15.3. Treating unexpired certificates as still trusted

Expiration and revocation are distinct conditions. Validation must satisfy policy for both.

### 15.4. Treating unknown or timeout as good

Never treat absence of information as proof a key is unrevoked. If a degraded mode exists, define and bound it.

### 15.5. A self-asserted timestamp proves history

Timestamps generated by a compromised key are not always independent evidence. Evaluate time sources and corroborating trust evidence.

### 15.6. Measuring only the control plane

New state on a console does not prove every verifier or cache stopped accepting the key. Execution-path evidence is required.

### 15.7. Immediately deleting keys to close an incident

Uninventoried destruction can destroy data needed for recovery. Revoke and destroy require separate gates.

### 15.8. Restores reactivate exposed keys

Backups must never bypass revocation status. Recovery procedures must reconcile current policy before serving traffic.

## 16. Key takeaways

Key revocation is a scoped decision regarding continued use or trust of a key, version, or binding. It differs from rotation, expiration, and material destruction.

Designs must specify immutable targets, operations, authority, effective latency, and places holding state or material. Caches, offline verifiers, sessions, and in-flight jobs all belong to the revocation contract.

Acceptance evidence must show permissions blocked on execution paths within published bounds—not merely a control-plane state. Data recovery and key replacement must preserve revocation decisions rather than silently returning untrusted material to normal flows.
