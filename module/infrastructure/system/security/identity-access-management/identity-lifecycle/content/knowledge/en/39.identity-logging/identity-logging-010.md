# Log integrity in Identity Logging: preserving and verifying IAM access evidence

**Log integrity** is the ability to ensure—or **reliably detect**—when content, ordering, relationships, and critical metadata of log records have been altered outside authorized processes after recording. In **Identity and Access Management (IAM)**, log integrity answers vital audit questions: **who requested and approved access? which system granted it? who logged in or exercised privileges? when was access revoked? did anyone erase or alter trails to conceal behavior?**

Suppose HRIS emits a Leaver event for Lan at 09:00 and IAM commands account disablement at 09:02, yet an admin tries deleting the `ACCOUNT_DISABLE_FAILED` line from the logs. If logs sit on a host that admin can edit, an "offboarding succeeded" report can be wrong yet hard to catch. Sound design **collects events from trusted sources, ships them over protected channels, stores them with restricted edit/delete permissions, chains records via hashes/signatures when appropriate, governs keys, and checks for missing events**. When discrepancies appear, Security must have enough evidence to bound **the untrusted scope** and remediate residual access.

This lesson belongs to the **Identity logging** chapter of the **Security — Identity and Access Management (IAM) — Identity Lifecycle** module. The module scope is the **Joiner–Mover–Leaver (JML)** model, from identity verification and account/entitlement creation to reviews, role shifts, and revocation—connecting **IdP, SSO, SCIM, RBAC/ABAC, PAM, service/machine identities, auditing, and deprovisioning**. This lesson focuses on **trail trustworthiness**, not merely enabling log output.

> **Principle:** "Logs have SHA-256" **does not equal tamper-resistant logs**. If an attacker can alter content **and recompute the hash**, or delete both the logs and the hash table, hash checks still report valid. Integrity requires **trust boundaries, chaining or asymmetric proofs, anchors/checkpoints beyond the writer's control, restricted storage privileges, and independent verification**.

## 1. What does log integrity protect?

In IAM, logs serve as **control-execution evidence**, not merely debugging text. An event showing someone received `ProductionAdmin` lets auditors reconcile access decisions, approvals, connector actions, and effective permissions at target apps.

**Integrity** ensures that **records used as evidence** are genuinely the ones created/received under defined conditions and unaltered unauthorizedly afterward. It spans:

1. **Content integrity** — critical fields remain unaltered: actor, target, action, outcome, policy, timestamps.
2. **Ordering integrity** — ordering within a source/partition is verifiable and cannot be silently inverted.
3. **Append integrity** — injecting fake records or swapping historical records is prevented or detectable.
4. **Deletion/truncation detection** — dropped lines, missing segments, or truncated suffixes are caught via sequences/checkpoints.
5. **Origin authenticity** — confirms records came from trusted sources/agents via signatures/MACs and source identity mechanisms.
6. **Evidence provenance** — tracks origin, collection time, transformations, schema version, storage location, and who accessed it.
7. **Tamper detection** — periodic and incident-driven integrity verification processes exist.

None of these properties **automatically exist just because "audit logging" is turned on**. Each layer requires intentional design.

### 1.1. Integrity vs. other security properties

| Property | Question | Example in IAM |
| --- | --- | --- |
| **Integrity** | Were logs altered/deleted/injected out-of-process? | `PAM_SESSION_STARTED` record remains intact. |
| **Authenticity** | Did the event truly come from a trusted component? | Event came from production IdP, not a spoofed service. |
| **Completeness** | Were all required events created and collected? | No `ROLE_REVOKED` event lost during outage. |
| **Confidentiality** | Who may read log contents? | Emails, device/IPs, credentials, and sensitive details stay protected. |
| **Availability** | Can logs be retrieved during investigations/audits? | Security views audits even if an app cluster fails. |
| **Durability** | Are received logs retained throughout retention? | Survives crashes and disk failures. |
| **Correctness/semantic validity** | Do event contents reflect business truth? | `REVOKED` is emitted only once actual access is gone. |
| **Non-repudiation** | How strongly does evidence prevent a subject denying an action? | Depends on identity binding, key custody, and trust—never from hashes alone. |

**Integrity does not prove correctness or completeness.** A system can sign a false log from the start or deliberately **omit emitting an event**. A "valid" hash chain over incomplete data remains incomplete data.

### 1.2. Goals must align with a threat model

Integrity does not mean "nobody can ever alter logs." Ask:
- Protecting against accidental file edits by **developers/operators**?
- Protecting against **local admins** on a compromised server?
- Protecting against stolen **service accounts** with storage write permissions?
- Protecting against **cloud storage administrators** deleting/modifying objects?
- Protecting against insiders able to **create logs and modify retention**?
- Protecting against insiders able to change SIEM configs?
- Requiring evidence suitable for independent audits or legal proceedings?

Each adversary has different capabilities; designs must state **who is trusted, who is not, and evidence limits**.

## 2. Which IAM events must be logged to verify the identity lifecycle?

An Identity Lifecycle spans multiple event sources:

| Stage/function | Worthwhile events | Why integrity matters |
| --- | --- | --- |
| **Identity proofing** | Staff/contractor verification, authoritative source, result. | Prevents concealing unverified identity creation. |
| **Joiner provisioning** | Account created, baseline roles granted, MFA enrolled. | Proves initial accounts/access were valid. |
| **Mover** | HR assignment changed, old grants removed, new roles approved. | Catches old privilege accumulation across transitions. |
| **Leaver** | HR termination event, disable issued, target readback verified. | Prevents hiding active accounts post-offboarding. |
| **IdP/SSO** | Successful/failed logins, MFA challenges, sessions created/revoked. | Traces anomalous authentication. |
| **OAuth/OIDC** | Tokens issued, client auth failures, client secret rotations, revoked grants. | Detects abused app-only tokens or credentials. |
| **SCIM** | Create/PATCH/DELETE, target responses, reconciliation outcomes. | Prevents faking provisioning status during connector errors. |
| **RBAC/ABAC** | Role/group/policy changes, critical authorization decisions. | Proves who changed access and affected scope. |
| **PAM/JIT** | Eligibility, activation, sessions, checkouts, revocations. | Prevents erasing emergency privilege trails. |
| **Access review/SoD** | Reviewer decisions, exception approvals, compensating-control checks. | Proves independent approvals and valid expirations. |
| **Machine/service identities** | Workloads created/retired, key/cert rotations, grant changes. | Ensures residual technical access is never overlooked. |
| **Audit system** | Log policy edits, ingest disabled, retention altered, verification failures. | Detects attacks targeting the evidence pipeline itself. |

### 2.1. Decision, execution, and verification are separate events

~~~text
09:00  HR_LEAVER_CONFIRMED
09:01  IAM_DEPROVISION_TASK_CREATED
09:02  TARGET_DISABLE_REQUEST_SENT
09:02  TARGET_DISABLE_RESPONSE_RECEIVED
09:03  TARGET_ACCOUNT_READBACK
09:05  SESSION_TOKEN_REVOCATION_CHECKED
09:06  DEPROVISION_VERIFIED_CLOSED
~~~

If only `DEPROVISION_VERIFIED_CLOSED` is logged, auditors cannot check whether that conclusion rested on real target readback. Log integrity protects only what was recorded; **processes must still generate accurate evidence at each stage**.

### 2.2. Log only appropriate metadata

Logs must exclude passwords, OTPs, refresh tokens, client secrets, private keys, session cookies, full Authorization headers, and sensitive documents. For identities, retain **stable IDs, target references, actions, outcomes, approval/policy references, correlation IDs**, and minimal investigative metadata.

## 3. Threat model for IAM logs

| Threat | What an attacker might do | Required evidence/controls |
| --- | --- | --- |
| **Modify content** | Flip `DENY` to `PERMIT`. | Hash/MAC/signature + trusted canonicalization. |
| **Delete one record** | Drop a privilege escalation event. | Sequencing, hash chains, or gap detection, checkpoints. |
| **Truncate log tail** | Wipe all events after 11:00. | External anchors, heartbeats, expected source continuity. |
| **Inject fake records** | Add non-existent approval events. | Origin authentication and signature/MAC, policy controls. |
| **Reorder events** | Place approval before grant when it followed. | Per-source sequences, timestamp metadata, causal correlation. |
| **Replay** | Resend old events as new. | Unique event IDs, sequences, idempotency/deduplication. |
| **Alter timestamps** | Shift decisions relative to deadlines. | Trusted receive times + clock-skew checks and time sync. |
| **Tamper with pipeline** | Disable audits, change filter/drop rules. | Dedicated config auditing, independent monitoring. |
| **Swap keys** | Replace HMAC or signing keys to forge. | KMS/HSM, key governance, rotation, audits, anchored public keys. |
| **Storage deletion** | Delete buckets/log objects. | Object immutability/retention, external copies, alarms. |
| **Suppress events** | Stop sending logs or kill agents. | Heartbeats, source inventories, sequence/gap/lag alerts. |
| **Compromise producer** | Emit lying events validly signed. | Independent reconciliation across HRIS/target/IdP/PAM; never signatures alone. |

### 3.1. Threat model goes beyond deleting files

An admin might leave immutable objects untouched yet:
- Disable auditing before acting.
- Add a filter dropping `ROLE_GRANTED` events.
- Alter the source host's clock.
- Feed false data directly from the producer.
- Use a secondary unmonitored account.
- Flood ingestion queues to drop events.
- Alter audit queries/reports to hide specific records.

Hence **end-to-end controls** from event origin to evidence consumption are needed, not just WORM at storage.

## 4. Trustworthy log pipeline: creation, transport, storage, verification

~~~mermaid
flowchart LR
    HR["HRIS / JML"] --> A["Source event producers"]
    IDP["IdP / SSO / OAuth"] --> A
    SCIM["SCIM / target API"] --> A
    PAM["PAM / admin / PEP"] --> A
    A --> B["Trusted agent / collector"]
    B --> C["Authenticated transport + buffering"]
    C --> D["Central ingest / schema validation"]
    D --> E["Append / sequence / hash / signature"]
    E --> F["Immutable or versioned log archive"]
    E --> G["SIEM / detection / query copy"]
    F --> H["Independent verifier / checkpoint"]
    H --> I["Audit evidence / incident response"]
    G --> I
~~~

### 4.1. Never trust a compromised source host

Once an attacker holds root on an app server, local log files **are not a trustworthy sole source of evidence**. A typical strategy:
- Ship events promptly off-host to external collectors/queues.
- Restrict the app/process from reading or editing shipped logs.
- Enforce collector authentication and TLS/mTLS.
- Maintain immutable archives or independent checkpoints.
- Monitor intervals where sources go silent.
- Cross-check with **downstream targets or independent audit sources**.

**Securing remote logging does not prove producers did not lie at emission.** It strengthens preservation of events once received by collectors.

### 4.2. Raw logs vs. enriched logs

Distinguish:
- **Raw source events**: original events/byte representations received.
- **Normalized/enriched events**: added identity mappings, geo/risk fields, normalized schemas.
- **Analytical projections**: indexes, dashboards, and reports.

Never **overwrite raw evidence** whenever enrichment rules change. Keep `sourceEventRef`, `transformationVersion`, and lineage tracing derived views back to raw events.

### 4.3. SIEM is not necessarily the evidence archive

SIEMs optimize for search, analytics, and alerting; their retention, indexing, and admin privileges may not satisfy **immutability**. Depending on architecture, retain **raw originals or hashes/checkpoints in a separate archive**, treating SIEM as a read/index layer.

## 5. Hashes: foundational yet insufficient alone

A cryptographic hash function like SHA-256 maps data to a fixed digest:

~~~text
eventBytes = UTF8(canonicalEvent)
digest     = SHA-256(eventBytes)
~~~

If content changes, the digest virtually certainly changes under a sound cryptographic hash. Yet one must ask whether **the original digest was preserved independently and trustworthily**.

### 5.1. Mistake: "hash and data sit in the same editable place"

~~~text
events.log:
  {"action":"PAM_ACTIVATED","subject":"person-2048"}

events.sha256:
  0a12... (hash of events.log)
~~~

If an attacker can edit both `events.log` and `events.sha256`, they alter the event and recompute the hash—and verification passes. Thus a lone digest **catches accidental corruption** well, yet fails against adversaries controlling both **data and hash storage**.

### 5.2. Checksums vs. cryptographic hashes

CRCs/checksums catch unintentional transmission/storage errors, **unsuitable as proof against active attackers**. For tamper-evidence, use modern cryptographic hashes and proper signing/anchoring mechanisms; avoid collision-weakened algorithms for this purpose.

### 5.3. Canonicalization enables consistent verification

Two JSON documents with identical semantics may have different bytes due to key order, whitespace, or escaping:

~~~json
{"actor":"person-2048","action":"LOGIN"}
~~~

~~~json
{
  "action": "LOGIN",
  "actor": "person-2048"
}
~~~

Signing/hashing **raw bytes** yields different digests; signing **semantic JSON** requires a **versioned canonicalization rule** implemented identically by writer and verifier (e.g., an accepted canonical JSON standard). Never rely on language-specific `JSON.stringify` assuming floating-point formatting and Unicode match everywhere.

### 5.4. Avoid mutating events after hashing

If a pipeline adds `geoCountry` post-signing by overwriting the original event, signatures break. Preserve the **raw signed event** and store enrichments in **linked derived records** carrying transform versions.

## 6. HMAC: proving knowledge of a shared secret key

**HMAC-SHA-256** generates a message authentication code using a secret key and event content:

~~~text
tag_i = HMAC-SHA256(K, canonical(event_i))
~~~

Without `K`, attackers struggle to forge valid tags for modified records. However, HMAC is **symmetric authentication**:
- Writers and verifiers share the key or call the same MAC service.
- Anyone holding the key can **forge tags for fake records**.
- Independent "signed by one specific party" non-repudiation **is not achieved** with HMAC alone.
- Key compromise forces re-evaluating trust across all records signed under that key.

### 6.1. HMAC key governance

- Generate keys from cryptographic random sources.
- Store in KMS/HSM or secret managers per policy.
- Separate principals permitted to **generate MACs** from those permitted only to **verify** where architecture permits.
- Record `keyId`/version in record metadata.
- Rotate keys periodically or upon compromise.
- Retain verification capability with old keys throughout retention while **blocking new signing** under retired keys.
- Audit all key accesses/usages.

### 6.2. HMAC does not detect missing events

If only 99 of 100 events are delivered, all 99 tags verify validly. Pair with **sequences, checkpoints, heartbeats, and independent reconciliation** to check completeness.

## 7. Digital signatures for logs: who signs and who verifies?

With **digital signatures**, a trusted component holds a **private signing key** while multiple auditors/verifiers use the **public key** to verify records or batch digests:

~~~text
signature_i = Sign(privateKey, digest_i)
verified    = Verify(publicKey, digest_i, signature_i)
~~~

Unlike shared HMACs, verifiers lack the power to mint new valid signatures. Still, establish:
- Which source/function genuinely owns the public key?
- How is the private key protected and who may invoke signing?
- Which exact event, schema/version, timestamp, sequence, and source does the signature bind?
- Could the signing service be abused to sign fake events?
- How are key compromises or rotations audited?

### 7.1. Collector signatures vs. source signatures

**Producer-signed logs** bind events to the source owning the private key. Yet if the producer is compromised, attackers can emit lying signed events.

**Collector-signed receipts/checkpoints** prove the collector **received** events at a point in time per policy—not that the producer's event claim was truthful.

Trustworthy designs combine **source identity, collector receipts, independent target-side evidence, and tamper-evident archives**.

### 7.2. Signatures do not encrypt contents

Hashes/MACs/signatures address integrity/authenticity within bounds; **they do not encrypt logs**. Logs holding PII or security-sensitive metadata still need encryption/access controls and data minimization.

## 8. Hash chains: ordering links and mid-stream tamper detection

A **hash chain** binds each record's digest to the previous record:

~~~text
H_0 = trustedGenesisOrCheckpoint

H_i = SHA-256(
    encode(H_(i-1)) ||
    encode(sequence_i) ||
    encode(length(canonicalEvent_i)) ||
    canonicalEvent_i
)
~~~

**`||` denotes unambiguously framed concatenation**, not naive string joining that invites boundary ambiguity. Standardize encodings, byte lengths, domain separation, and versions.

### 8.1. Three-event example

~~~text
event #101: ACCESS_REQUEST_APPROVED
    H101 = Hash(H100, 101, canonical(event101))

event #102: GROUP_MEMBERSHIP_ADDED
    H102 = Hash(H101, 102, canonical(event102))

event #103: TARGET_GRANT_READBACK_VERIFIED
    H103 = Hash(H102, 103, canonical(event103))
~~~

If event #102 is modified or deleted without recomputing downstream hashes, verifiers catch the broken link. Yet if an attacker can **rewrite the entire suffix and swap the final checkpoint**, an **unanchored** hash chain can still be rewritten.

### 8.2. Genesis and external anchors

Store and protect:
- Genesis hash or starting checkpoint.
- Stream ID, sequence range, prior checkpoint.
- Batch ending hash/sequence.
- Signing/MAC key metadata.
- External checkpoints across a boundary writers cannot alter: independent archives, trusted signers, or access-controlled log ledgers/monitoring services.

**Anchors boost detection of historical edits** prior to the protected anchor timestamp. They still do not prove every event that should have occurred was generated.

### 8.3. Single stream vs. concurrent streams

A system with hundreds of producers cannot easily enforce **one global total order** without a trusted sequencer. Use:
- **Per-source or per-partition sequences/hash chains**.
- Ingest receipt sequences at collectors.
- Per-source/partition batches and checkpoints.
- Correlation IDs and causal links to join cross-source transactions.
- Scheduled signed digests/anchors per stream.

Never infer strict **global total order** solely from timestamps across different hosts given network latency and clock skew.

## 9. Merkle trees and batch integrity at scale

When millions of events arrive daily, hash events as leaves of a **Merkle tree**:

~~~text
leaf_1 = H(domain_leaf || event_1)
leaf_2 = H(domain_leaf || event_2)
leaf_3 = H(domain_leaf || event_3)
leaf_4 = H(domain_leaf || event_4)

parent_12 = H(domain_node || leaf_1 || leaf_2)
parent_34 = H(domain_node || leaf_3 || leaf_4)
root      = H(domain_node || parent_12 || parent_34)
~~~

Roots can be **independently signed and anchored**. A **Merkle inclusion proof** verifies an event belongs to a committed batch without transferring the whole batch, assuming trusted tree construction and root.

### 9.1. Inclusion differs from completeness

A proof for event #58 confirms inclusion in the committed batch; **it does not prove event #57 or #59 existed and were included**. Supplement with:
- Batch manifests and record counts.
- Sequence range/gap detectors.
- Consecutive checkpoints.
- Append-only consistency proofs/monitors if using transparency logs.
- Reconciliation against target events.

### 9.2. Merkle trees do not replace other controls

Merkle trees suit **large-scale verification** and compact proofs, yet add implementation, key/root governance, and operational complexity. Without protecting roots or verifying proofs, a tree is just a data structure.

## 10. WORM, immutable storage, and Object Lock

**WORM (Write Once, Read Many)** or object immutability controls restrict or lock **overwriting or deleting stored objects** during configured retention windows.

An architecture can combine:
- Access-controlled append-only log stores or journals.
- Object storage retention/Object Lock per platform capability.
- Bucket/object versioning and protected archives.
- Immutable backup/recovery copies.
- Audited storage/retention policies with separated administration.

### 10.1. Do not equate "immutable" with "impossible to delete"

Effectiveness depends on:
- Product retention/governance/compliance modes.
- Who holds rights to alter retention or place legal holds.
- Bypass/override mechanisms permitted in certain modes.
- Permissions to delete buckets/accounts, encryption keys, or storage namespaces.
- Protection of service principals and cloud control planes.
- Legal policies and storage residency.

**Verify exact provider semantics**, never assuming toggling an "immutable" checkbox stops all deletion in every scenario.

### 10.2. Sharing one storage account across apps and auditors is risky

If production admins can change log retention, delete encryption keys, or edit archives, they can cover tracks. Prefer:
- Isolating log archives in dedicated security accounts/projects/tenants.
- Granting apps **write-only/append-only** rights where supported; never delete/edit history.
- Limiting PII read access by need.
- Requiring dual control/approvals for retention, policy, and key lifecycle edits.
- Auditing and alerting on all changes to immutability settings.

### 10.3. Immutable logs can still be "poisoned"

A producer emitting false or fabricated events still gets stored immutably. WORM protects **received records**, not truthfulness of real-world actions. Pair with **independent signal reconciliation** and source protection.

## 11. Completeness: counts, sequences, heartbeats, and reconciliation

**Completeness** is a distinct challenge. If an attacker halts logging or drops events before signing, every hash on remaining data still verifies cleanly.

### 11.1. Sequence numbers

Each source/partition can emit:
- `sourceId` and `streamId`.
- Monotonically increasing `sequenceNo` per source.
- Unique `eventId`.
- `previousHash`.
- `ingestReceivedAt`.
- `checkpointId`.

If a collector receives sequences 201, 202, 204, investigate **gap 203** rather than declaring integrity passed simply because received records carry valid MACs.

### 11.2. Not every missing number is an attack

Gaps can stem from:
- Producer restarts resetting counters.
- Batch buffering/retries/duplication.
- Message queue partitions and out-of-order delivery.
- Network outages.
- Policy-based event filtering.
- Data still in flight due to eventual consistency.

Define **sequence epochs, partitions, retry/deduplication rules, ordering windows, and source protocols** to avoid false positives.

### 11.3. Heartbeats

Trusted sources can emit **periodic heartbeats**, or collectors monitor **expected data rates/`lastSeenAt`**. If a busy production IdP goes silent for 30 minutes mid-day, that is a **gap worth investigating**, even without proof login events were deleted.

### 11.4. Cross-system reconciliation

~~~text
HRIS: 1 Leaver event
IAM:  1 deprovision task
SCIM: 1 deactivate request
Target: 1 account state readback = inactive
PAM:  0 active privileged sessions
Audit: all links/correlation IDs present
~~~

If IAM logs task success while the target remains `active=true`, log integrity **does not turn wrong state into right state**. Discrepancies must open remediation or incidents, with integrity-protected logs pinpointing accountability and timing.

## 12. Time integrity: source time vs. collector time

In IAM, a few minutes determine **MFA enrollment, JIT expiry, Leaver SLAs, token lifetimes, or SoD violations**. Event timestamps can be altered by hosts or drift out of sync.

### 12.1. Store at least two timestamps when possible

| Field | Meaning |
| --- | --- |
| `eventTime` | Time the source claims the event occurred. |
| `receivedAt` | When the collector first received the event. |
| `processedAt` | When the pipeline normalized/enriched/indexed it. |
| `effectiveAt` | Business time permissions/assignments start or end. |
| `verifiedAt` | When target evidence was checked. |
| `sourceClockStatus` | Clock sync/offset signal if available. |

**Never unconditionally replace `eventTime` with `receivedAt`**; they measure two different things. An event delayed by an offline collector can remain valid, yet needs its delay explained.

### 12.2. Normalized points and timezones

~~~text
eventTime  = 2026-11-23T10:05:00+07:00
receivedAt = 2026-11-23T03:05:02Z

Both instants across two timezones correspond
with roughly 2 seconds of collector lag.
~~~

Store instants with explicit offsets/UTC using reliable time sources. When checking event ordering, evaluate **clock skew, monotonic sequences, and causal correlation**.

### 12.3. Signed timestamps can still be wrong

A producer with a clock 15 minutes off can still sign records with a valid key. Signatures protect **the declared timestamp** from later alteration; they do not prove the source clock was accurate. Supplement with **trusted time sources/collector receipts/checkpoints**, defining confidence and latency bounds.

## 13. IAM event schema suited for integrity verification

Schemas need sufficient metadata for traceability without embedding secrets.

| Group | Suggested fields | Purpose |
| --- | --- | --- |
| **Identity** | `actorIdentityId`, `targetIdentityId`, `targetAccountId` | Identify exact people/accounts without email dependence. |
| **Event** | `eventId`, `eventType`, `action`, `result` | Explicit type and outcome. |
| **Lifecycle** | `jmlPhase`, `effectiveAt`, `sourceAuthority` | Bind to HRIS/Joiner–Mover–Leaver. |
| **Authorization** | `entitlementId`, `resourceScope`, `policyVersion` | Specify modified permissions. |
| **Review/approval** | `requestId`, `reviewDecisionId`, `approverIdentityId` | Reconcile approval authority. |
| **Technical provenance** | `sourceSystem`, `streamId`, `sourceSequence` | Verify origin and gaps. |
| **Correlation** | `correlationId`, `causationId`, `traceId` | Link multi-system action chains. |
| **Timing** | `eventTime`, `receivedAt` | Compare source vs. collector times. |
| **Integrity** | `canonicalizationVersion`, `previousHash`, `digest`, `signatureRef`, `keyId` | Verify records/chains. |
| **Evidence** | `targetReadbackRef`, `verificationStatus` | Avoid closing solely on API accepted. |

### 13.1. Separate human identities from technical accounts

An operation can involve:
- `actorIdentityId=person-2048` (decision maker).
- `executorPrincipalId=scim-connector-prod` (executing machine identity).
- `targetAccountId=target-user-9008` (account losing access).
- `approverIdentityId=person-901` (approver).
- `sourceSystem=scim-connector`.

Never collapse all into a single `user` field and lose "who did what."

### 13.2. Event outcomes must describe truth

~~~text
REVIEW_DECIDED_REVOKE
SCIM_DEPROVISION_REQUEST_SENT
SCIM_DEPROVISION_RESPONSE_ACCEPTED
TARGET_ACCOUNT_READBACK_INACTIVE
SESSION_REVOCATION_VERIFIED
REVOCATION_VERIFIED_CLOSED
~~~

`REVIEW_DECIDED_REVOKE` differs from `TARGET_ACCOUNT_READBACK_INACTIVE`. Fully intact logs using misleading event semantics still misguide auditors.

## 14. JSON example: raw event and integrity metadata

Illustrative record:

~~~json
{
  "eventId": "evt-2026-11802",
  "eventType": "IAM_GROUP_MEMBERSHIP_REMOVED",
  "source": {
    "system": "scim-connector-prod",
    "streamId": "scim-outbox-03",
    "sequence": 881
  },
  "actor": {
    "executorPrincipalId": "workload-scim-connector",
    "requesterIdentityId": "person-2048"
  },
  "target": {
    "system": "analytics-app",
    "accountId": "user-9008",
    "groupId": "group-ops-admin",
    "tenant": "tenant-vn"
  },
  "authorization": {
    "approvalRef": "APR-2026-440",
    "policyVersion": "iam-access-v12"
  },
  "outcome": {
    "operation": "REMOVE_MEMBERSHIP",
    "result": "TARGET_CONFIRMED"
  },
  "time": {
    "eventTime": "2026-11-23T10:05:00+07:00",
    "receivedAt": "2026-11-23T03:05:02Z"
  },
  "correlationId": "JML-2026-3381",
  "integrity": {
    "schemaVersion": "identity-audit-v2",
    "canonicalizationVersion": "audit-c14n-v1",
    "previousDigestRef": "sha256:<previous-digest-placeholder>",
    "digestRef": "sha256:<digest-placeholder>",
    "signatureRef": "sig:<signature-placeholder>",
    "signingKeyId": "audit-signing-key-v3",
    "checkpointRef": "audit-checkpoint-2026-11-23-10"
  }
}
~~~

**This is an illustrative internal schema**, not a standard format of SCIM/OIDC/PAM. `digestRef`/`signatureRef` are placeholders, not valid cryptographic proofs. Production implementations must specify **which payload bytes are signed**, avoiding hashing the hash/signature field itself (self-referential loop). Separating **payload and integrity envelope** into two objects avoids this cleanly.

### 14.1. Never put secrets inside events

Events should carry **reference IDs** for credentials rather than storing:
- Plaintext client secrets.
- Passwords/OTPs.
- Full OAuth access/refresh tokens.
- `Authorization` headers.
- Private keys, SSH private keys.
- Session cookies or recovery codes.

High-integrity logs containing secrets become **long-preserved secret vaults**, extremely hard to purge under privacy/incident-response demands.

## 15. Separating signed payload from integrity envelope

To avoid hash loops, model as:

~~~json
{
  "payload": {
    "eventId": "evt-2026-11802",
    "eventType": "ROLE_REVOKED",
    "subjectIdentityId": "person-2048",
    "targetAccountId": "user-9008",
    "eventTime": "2026-11-23T10:05:00+07:00"
  },
  "integrityEnvelope": {
    "algorithm": "SHA-256 + signature",
    "schemaVersion": "audit-v2",
    "sequence": 881,
    "previousDigest": "<previous-digest-placeholder>",
    "payloadDigest": "<payload-digest-placeholder>",
    "signingKeyId": "audit-key-v3",
    "signature": "<signature-placeholder>"
  }
}
~~~

### 15.1. Rules must be versioned

A complete design specifies:
- Payload bytes/canonicalization.
- Field set/ordering included in signing.
- Encodings, Unicode, and number/date formatting.
- Framing, algorithms, and domain separation.
- Whether sequence/`streamId`/previous digest enter signed inputs.
- Key IDs and signature encoding.
- Schema migration and key rotation.
- Verification policies and trusted anchors.

Changing serialization without versioning breaks verification of older logs even when nobody tampered with them.

### 15.2. Writers should not freely edit integrity envelopes

If an app can update `integrityEnvelope.signature` post-write, re-examine trust and anchors. A stronger pattern lets an **independent collector/signer** build envelopes/checkpoints upon receipt before archiving immutably.

## 16. Illustrative Java: framed HMAC over canonical bytes

In Java, standard APIs like `javax.crypto.Mac`, `javax.crypto.spec.SecretKeySpec`, and `java.security.MessageDigest` can be used. The snippet below illustrates **computing a MAC over an externally prepared canonical event**; it is not a complete log integrity system.

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class AuditMac {
    private AuditMac() {}

    public static byte[] tag(
            byte[] key,
            String streamId,
            long sequence,
            byte[] previousDigest,
            byte[] canonicalEventBytes
    ) throws Exception {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(key, "HmacSHA256"));

        byte[] stream = streamId.getBytes(StandardCharsets.UTF_8);
        byte[] event = canonicalEventBytes;

        mac.update("IAM-AUDIT-V1".getBytes(StandardCharsets.US_ASCII));
        mac.update(ByteBuffer.allocate(4).putInt(stream.length).array());
        mac.update(stream);
        mac.update(ByteBuffer.allocate(8).putLong(sequence).array());

        mac.update(ByteBuffer.allocate(4).putInt(previousDigest.length).array());
        mac.update(previousDigest);

        mac.update(ByteBuffer.allocate(4).putInt(event.length).array());
        mac.update(event);

        return mac.doFinal();
    }
}
~~~

**Key limitations of this example:**
- `canonicalEventBytes` must come from a **versioned canonical serializer**, not arbitrary object-to-string conversion.
- `key` is an illustrative parameter; real systems need KMS/HSM/secret management, access restrictions, and rotation.
- The snippet computes a **chained MAC** (including previous digest in inputs), without implementing storage, checkpoints, verification, or a trusted source for `previousDigest`.
- **MAC verification** requires constant-time comparison and key governance; never compare tags via timing-leaky string checks in sensitive paths.
- Input lengths, nulls/overflows, concurrency, epochs/partitions, retries, and DoS require production handling.
- Never generate fake raw secrets/tags/nonces or log plaintext keys in apps.
- For legal/independent audits, HMAC remains symmetric proof; **digital signatures and external anchors** may be required.

### 16.1. Why use length prefixes?

Two pairs `"ab"+"c"` and `"a"+"bc"` concatenate into identical bytes `abc` when joined raw. **Length prefixes** prevent boundary ambiguity. Multi-field serialization must strictly preserve unambiguous boundaries.

### 16.2. Never roll your own cryptography

The example merely calls JDK libraries. Never implement SHA-256/HMAC yourself or invent ad-hoc "hash with password" schemes for logs. Use **maintained cryptographic libraries and signing/key-management services**.

## 17. Verification: what to check before trusting logs

Verifiers must go beyond comparing digests. Follow a multi-step flow:

1. **Define scope**: stream, dates, sources, checkpoints, schemas, and key IDs.
2. **Load raw evidence** from provenance-tracked source/archived objects.
3. **Verify anchors/checkpoints**: independent source, signature/trust, and timestamps.
4. **Canonicalize per exact version** or verify raw payload bytes as committed.
5. **Verify every MAC/signature/hash-chain link**.
6. **Verify sequence ranges** and record counts/gaps/duplicates.
7. **Verify stream transitions/rotations** and checkpoint continuity.
8. **Verify expected source heartbeats/ingestion** to spot missing data.
9. **Cross-check critical events** against independent HRIS/IdP/PAM/target readbacks.
10. **Record verification outcomes** as separate controlled events.

### 17.1. Result classification

| Result | Meaning | Action |
| --- | --- | --- |
| **`VERIFIED_INTACT`** | Cryptographic and continuity checks pass within verified scope. | Usable as evidence within the trust model. |
| **`HASH_OR_SIGNATURE_MISMATCH`** | Data differs from committed values. | Containment, preserve raw copies, investigate tampering/corruption. |
| **`SEQUENCE_GAP`** | Expected event/sequence missing. | Check buffers, retries, outages, suppression. |
| **`MISSING_CHECKPOINT`** | Required anchor or checkpoint absent. | Do not claim integrity beyond the last verified point. |
| **`UNTRUSTED_KEY_OR_SOURCE`** | Origin/trust chain unverifiable. | Do not use as source-authenticated evidence. |
| **`INSUFFICIENT_EVIDENCE`** | Missing data or semantics needed to conclude. | Document gaps, gather more evidence. |
| **`VERIFIED_BUT_INCOMPLETE`** | Cryptographic proofs pass yet cross-system gaps exist. | Open investigation/reconciliation. |

These are **illustrative statuses**, not mandatory enums across IAM or SIEM platforms.

### 17.2. Never silently "pass" when verifiers fail

If a verifier cannot read keys, parse schemas, or reach anchors, report **verification unavailable/failed** per policy—never report `PASS` merely because no mismatch was observed.

## 18. State machine for log ingestion and verification

~~~mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> TRANSMITTED: authenticated source
    TRANSMITTED --> RECEIVED: collector ack
    RECEIVED --> SEALED: signed or MAC/checkpoint
    SEALED --> ARCHIVED: retention/immutability
    ARCHIVED --> VERIFICATION_PENDING
    VERIFICATION_PENDING --> VERIFIED_INTACT: chain + anchor + continuity passed
    VERIFICATION_PENDING --> GAP_DETECTED: missing sequence or heartbeat
    VERIFICATION_PENDING --> TAMPER_SUSPECTED: hash or signature mismatch
    GAP_DETECTED --> INCIDENT_INVESTIGATION
    TAMPER_SUSPECTED --> INCIDENT_INVESTIGATION
    INCIDENT_INVESTIGATION --> REMEDIATION_REQUIRED
    VERIFIED_INTACT --> [*]
~~~

In practice, ingestion can run in batches or streams, and archived events may be **re-verified multiple times** during investigations. A `VERIFIED` status at time T does not prove future events will stay intact.

### 18.1. Key invariants

- App producers cannot arbitrarily **delete/modify sealed history**.
- Writer keys are not implicitly independent audit keys.
- All log pipeline/retention changes carry a **dedicated audit trail**.
- Audit streams bind **source identities and scopes**.
- Replayed/deduped records are handled traceably, never silently erased.
- Systems must never treat `REQUEST_ACCEPTED` as `ACTION_VERIFIED`.
- Log verifier failures must not flip to success upon backend timeouts.
- Revoking a Leaver's log-admin privileges must be verified on both **control plane and storage**.

## 19. Transporting logs: TLS/mTLS, buffering, and anti-loss

### 19.1. Transport authentication

TLS protects the **channel** against eavesdropping/tampering between authenticated endpoints. mTLS authenticates **collectors and agents**. Ensure:
- Validate CAs/trusts and hostnames; never skip certificate verification.
- Identify producer/agent machine identities.
- Restrict log-receiving endpoints/ports.
- Manage certificate/key rotation.
- Never treat mTLS as proof that the producer's event content is truthful.

### 19.2. Queues and at-least-once delivery

Many log pipelines use **at-least-once delivery** to avoid dropping events. Events may redeliver, requiring `eventId`, source sequences, dedup, and idempotency. **Duplicates do not automatically mean tampering.**

With at-most-once designs, failures drop events; even when a layer advertises exactly-once semantics, evaluate **end-to-end** from producer to archive rather than assuming accuracy across the whole chain.

### 19.3. Full buffers or stopped agents

Specify:
- Buffer sizes, disk persistence, and backpressure behavior.
- Overflow policies: retain locally or drop? If dropping, emit counters and alerts.
- Which sensitive events take priority?
- How sequences/offsets/checkpoints recover on service restarts.
- How generated event counts compare against received counts.
- Whether attackers can intentionally fill queues.

### 19.4. Never log secrets in error stacks

When exporters fail, retry logs must not print raw HTTP headers carrying access tokens, client secrets, or session cookies. Integrity cannot cure credential leaks; it merely preserves the leak longer.

## 20. Log access controls and Separation of Duties

An app or admin able to **cause** an IAM event should not also hold power to **erase logs of that event** without detection.

### 20.1. Separation of responsibilities

| Role | Needed rights | Avoid |
| --- | --- | --- |
| **Application/connector** | Send/append events to collectors. | Deleting/overwriting history, altering retention. |
| **Log collector** | Ingest, normalize per rules, seal/checkpoint. | Disabling verification without auditing. |
| **Security operations** | Query/alert/investigate in scope. | Turning off audit sources without change governance. |
| **Audit/compliance** | Read/verify evidence, independent outcomes. | Forging producer records or arbitrary signing. |
| **Platform admin** | Operate infra per runbooks. | Default ability to edit contents/signatures/history. |
| **Key custodian** | Manage signing keys/rotations. | Uncontrolled rights to both edit logs and wipe key audits. |
| **Retention/legal owner** | Approve valid durations/holds/deletions. | Bypassing policy via manual file edits. |

### 20.2. RBAC/ABAC for log data

IAM logs hold identity IDs, IPs, devices, app IDs, and security metadata. Enforce:
- **Least privilege** for read/query/export.
- Scoping by team/tenant, investigative purpose, and classification.
- MFA/PAM/JIT for administrative actions on log archives.
- SoD between administrators of monitored systems and evidence verifiers.
- Auditing reads/downloads/exports/deletions/retention edits of logs.
- Approved exceptions with owners, time limits, and reviews.

### 20.3. "Read-only SIEM" is not enough

An auditor cannot edit search results, yet log sources could have been disabled earlier or storage checkpoints altered. **Read-only dashboards** do not automatically prove underlying data trustworthiness.

## 21. Retention, legal holds, and privacy

Log integrity often accompanies long evidence retention, yet never justifies perpetual retention for all data.

### 21.1. Requirements to balance

- Audit/regulatory retention obligations.
- Security incident investigative needs.
- Data minimization and purpose limitation.
- PII access rights and retention durations.
- Legal holds or preservation during disputes/incidents.
- Cost/availability and restore capabilities.
- Retaining cryptographic keys long enough to verify historical records.

There is no **universal number of retention years** across every IAM module or country. Policies need legal, risk, and architectural grounding.

### 21.2. Authorized deletion differs from tampering

Logs may be deleted upon retention expiration absent legal holds. That is **not tampering** when:
- Deletion follows approved policy.
- Decisions, scopes, actors, and deletion events are audited.
- Zero active holds/preservation orders remain.
- Archives/verifiers know the segment was validly retired.
- Chains/checkpoints/manifests are managed so "valid deletion" is not mistaken for an anomalous gap.

### 21.3. Do not use immutable storage to retain secrets forever

Prior to archiving, **mask/remove** secrets and unneeded PII. If data accidentally entered WORM, execute incident response, access containment, and legal/capability-aligned handling—never secretly purge to hide breach evidence.

## 22. Hash/key rotation and log continuity over time

Long-lived log integrity faces:
- Signing key rotations.
- Certificate expirations.
- Algorithm migrations.
- Schema/canonicalization upgrades.
- Log partition rollovers.
- Storage migrations.
- Ownership/tenant shifts.
- Key loss or suspected compromise.

### 22.1. Binding key IDs and epochs

Records/checkpoints need:
- `algorithm` and `canonicalizationVersion`.
- `signingKeyId` or `macKeyId`.
- Key validity window.
- Trusted signer issuer/identity.
- Stream/sequence range.
- Parent/previous checkpoint.
- Timestamps and verification metadata.

### 22.2. Rotating while preserving historical verification

When rotating V1 → V2:
1. Close the old batch/epoch with a protected checkpoint.
2. Sign epoch/stream transition metadata if needed.
3. Activate V2 for new events.
4. Block V1 from signing new events outside policy.
5. Keep public verification material/capability for V1 logs throughout retention.
6. Verify chain continuity across the cutover boundary.
7. Audit the rotation operator and policy approvals.

### 22.3. Key compromise degrades historical trust

If a private signing key leaks:
- Revoke/rotate the key/issuer as feasible.
- Bound the records and timeframe susceptible to forgery.
- Use **external anchors/checkpoints predating compromise** to narrow uncertainty.
- Cross-verify against independent HRIS, target, IdP, or PAM logs.
- Do not assert every record signed by that key is definitely fake, **but downgrade assurance accordingly**.

## 23. Integrating JML: evidencing Joiner, Mover, Leaver

### 23.1. Joiner — logging account creation and initial grants

A Joiner can emit:
- `IDENTITY_PROOFING_COMPLETED`.
- `ACCOUNT_CREATED` at IdP.
- `MFA_ENROLLED`.
- `ROLE_ASSIGNED` per baseline/approval.
- `TARGET_PROVISIONING_VERIFIED`.

Integrity catches tampering with evidence of **who granted rights, when, and from which HR/manager source**. Still, intact logs do not prove a role satisfies least privilege; policies and reviews handle that.

### 23.2. Mover — catching role accumulation

Lan transfers from Operations to Finance:
- HRIS event changes assignment with `effectiveAt`.
- IAM computes `REMOVE OpsAdmin`, `GRANT FinanceReader`.
- Connectors dispatch SCIM/PAM updates.
- Target readback confirms `OpsAdmin` is gone.
- Access reviews handle remaining exceptions.

If an admin deletes `OpsAdmin REVOKE FAILED`, hash chains/checkpoints or independent target queries expose the discrepancy. **Never let Finance approval events mask lingering Ops permissions.**

### 23.3. Leaver — evidence must cover targets

~~~mermaid
sequenceDiagram
    autonumber
    participant HR as HRIS
    participant IAM as IAM / IGA
    participant IDP as IdP / SSO
    participant APP as Target SaaS / SCIM
    participant PAM as PAM
    participant LOG as Audit collector / archive
    HR->>IAM: Leaver event + effectiveAt
    HR-->>LOG: HR source event
    IAM->>IDP: Disable account
    IDP-->>LOG: Account disable outcome
    IAM->>APP: SCIM deprovision
    APP-->>LOG: Target response/readback
    IAM->>PAM: Revoke privilege + sessions
    PAM-->>LOG: Session/credential verification
    IAM-->>LOG: Reconciliation + final closure decision
    LOG->>LOG: Seal + checkpoint + independent verification
~~~

**Do not assume every component emits logs directly**; the diagram illustrates the categories of evidence required. The distinction between `request accepted` and `target effective denied` must survive intact in the chain.

### 23.4. Human Leaver while machine identity remains active

The owner of `billing-etl` leaves, yet the job keeps running. Required evidence:
- HR Leaver event.
- Revocation of human vault/CI-CD/app-admin rights.
- Ownership handover for the workload.
- Credential exposure review/rotation if needed.
- Job retains valid app-only access.
- Zero remaining personal tokens or impersonation paths for the former owner.

A "service account deleted" log is not mandatory and could be an outage if the workload stays needed.

## 24. IdP/SSO, OAuth/OIDC, and SCIM: linking without trusting one source

### 24.1. IdP/SSO logs

Record:
- Login successes/failures.
- MFA challenges/step-ups.
- Session creations/revocations.
- Conditional access decisions.
- App assignment/group edits.
- Admin policy/client registration edits.

These trace **authentication**, yet do not prove downstream APIs allowed or denied an action—target authorization logs are needed.

### 24.2. OAuth/OIDC logs

Track:
- Token issued: client ID, grant type, scope/audience, token reference, expiry.
- Client authentication failed.
- Client secret rotated/revoked.
- Refresh token/grant revoked.
- Admin consent or app-only role changes.

**Never log full OAuth tokens, client secrets, or Basic Authorization headers.** Token IDs/references link events per policy without exposing credentials.

### 24.3. SCIM provisioning logs

Critical requests/responses should separate:
- Client/connector identity.
- Target URL/resource ID.
- Operation Create/PATCH/DELETE.
- Request correlation ID.
- Outcome/status, retry/timeout semantics.
- Target readback when needed.

**SCIM HTTP 200/204 is not proof an account lost access across every path**; local roles or sessions/tokens may remain. Integrity protects the execution trace; **reconciliation** confirms desired vs. actual state.

### 24.4. Never trust one source's clock or summary alone

IdP, SCIM connectors, and targets experience different clock skews. Keep source timestamps and `receivedAt` separate; use correlation and sequences to interpret chains rather than asserting total timelines from a single date field.

## 25. PAM/JIT and emergency access: logs matter most at high privilege

Privileged accounts capable of editing logs require **evidence protected outside the ordinary reach of those privileged users**.

An emergency access case may need:
- Incident/request ID and justification.
- Beneficiary person identity.
- Break-glass credential checkout/custody.
- PAM eligibility/activation and duration.
- Session start/end and session ID.
- Command/action audits or recording references.
- Modified role/group/credential grants.
- Approval/SoD exception decisions (if valid).
- Session/token/credential revocation.
- Independent post-use review.

### 25.1. Session recordings do not replace log integrity

Videos/recordings can be trimmed or deleted if stored on operator-controlled hosts. For critical recordings, enforce **file digests, capture metadata, checkpoints/immutable archives, access controls, and chain of custody**. Recordings also do not prove no commands ran off-camera if alternate access paths exist.

### 25.2. Break-glass when collectors are offline

If IdP/PAM/log collectors are down, maintain a **fallback evidence procedure**:
- Who retrieved recovery credentials?
- Was there a manual/independent witness per policy?
- Which timestamps and resources were recorded?
- Which systems retain target-side action logs?
- Upon recovery, import evidence preserving **distinct `createdAt` and `importedAt`**.
- Document windows lacking provable continuity.
- Reconcile events against target changes without backdating logs as "recorded live."

### 25.3. Never let emergency admins erase their own post-audit

Emergency roles should not implicitly permit deleting or modifying archive retention covering their own actions. If log-infra access is required for disaster recovery, enforce separate external anchors and independent reviews.

## 26. RBAC/ABAC and policy change logs

**Authorization decisions** rely on RBAC, ABAC, and environmental conditions. Events to log:

~~~text
ROLE_CREATED / ROLE_UPDATED / ROLE_DELETED
USER_ROLE_ASSIGNMENT_ADDED / REMOVED
GROUP_MEMBERSHIP_ADDED / REMOVED
RESOURCE_POLICY_CHANGED
ABAC_RULE_VERSION_CHANGED
PAM_ELIGIBILITY_GRANTED / REVOKED
SOD_EXCEPTION_APPROVED / EXPIRED
AUTHZ_DECISION_DENY / PERMIT (by sampling/risk)
~~~

### 26.1. Never log full PII or payloads for every decision

High-volume APIs need not capture every request body. Options:
- Log sensitive decisions or high-impact actions.
- Apply policy-governed sampling with explicit sampling metadata.
- Record `policyVersion`, `subjectId`, `action`, `resourceRef`, `decision`.
- Keep trace/correlation IDs.
- Protect logs for incident response.

**Sampling weakens absolute completeness proofs**; explicitly note this limitation in audit claims.

### 26.2. Policy drift and log integrity

If an ABAC rule changes yet `POLICY_CHANGED` is lost, audits cannot explain why a previously Denied call became Permitted. Require **config change logs**, policy-edit permissions, independent version control where appropriate, and verifiers monitoring event pipelines.

### 26.3. SoD in auditing

Someone authorized to grant `GlobalAdmin` should not simultaneously be able to:
- Disable auditing.
- Alter audit schemas to omit actors.
- Delete log retention.
- Swap signing keys and checkpoints without leaving evidence.
- Self-certify verification `PASS` when log tampering is suspected.

These are **Separation of Duties conflict paths** to govern in IAM/IGA.

## 27. Logging for non-human accounts and machine identities

Machine identities operate in:
- OAuth Client Credentials grants.
- Workload federation.
- mTLS API connections.
- CI/CD deployments.
- Kubernetes ServiceAccounts.
- Database service accounts.
- Automation/bots/RPA.

Quality events attach:
- Logical workload identity.
- Runtime/workload instance reference when trusted.
- OAuth client/service principal ID.
- Issuer/trust domain, credential reference (no secrets).
- Target resource/action and authorization outcome.
- Owner team/business service.
- Pipeline/job/version where relevant.
- Correlation ID and signing/source metadata.

### 27.1. Shared credentials weaken attribution

If three jobs share `svc-data-admin`, `"svc-data-admin SELECT"` fails to identify which job ran it. Hashes/signatures prove the record stayed intact, **yet cannot turn a shared identity into per-job attribution**. Split workload identities/credentials or bind job contexts via trusted sources.

### 27.2. Retired machine identities

When retiring a service, logs must prove:
- Clients/roles/grants were revoked.
- Keys/certs/client secrets are no longer valid.
- Scheduled jobs and trust mappings were handled.
- Live tokens/sessions were assessed.
- Targets retain zero effective access.
- Owners/auditors confirmed closure.

If logs stop merely because the service stopped running, **do not infer "no access remains."** Read actual target state.

## 28. Case study A — Admin tries erasing GlobalAdmin grant traces

**Context:** An admin receives temporary IdP admin rights to fix an outage, then self-grants `GlobalAdmin` beyond the window. The admin holds read/write access to local audit files on the same server.

### 28.1. Weak architecture

~~~text
IdP writes local audit.log
Admin has administrator/root permissions on host
SIEM periodically reads audit.log once per day
No external checkpoint or heartbeat
~~~

The admin edits/deletes `ROLE_GRANTED` before SIEM polls. SIEM may never learn the event existed, and hashes computed post-edit verify **the altered version**, not the original.

### 28.2. Architecture improving detection

- IdP streams events promptly to an independent collector.
- Collector authenticates the source and assigns ingest sequences/receipt timestamps.
- Archives separate permissions from IdP admins.
- Batch digests/hash chains are signed/anchored beyond producer control.
- Heartbeats and log-source alerts fire if IdP stops sending.
- IdP role assignments reconcile via independent APIs.
- Both `LOG_CONFIG_CHANGED` and `ROLE_GRANTED` are monitored.
- Audit reviews separate grant accepted, actual role, and expiry.

### 28.3. Calibrated conclusion

If local files were altered **before reaching collectors**, archives cannot recover an unreceived event. Yet **role readbacks, IdP target audits, directory changes, or independent signals** catch anomalous privileges. Designs should shrink **time-to-collection** and add cross-verification sources.

## 29. Case study B — Leaver marked complete while session stays alive

**Context:** HRIS sends Leaver for Lan; IAM disables IdP User; SCIM returns 204; dashboard shows "Offboarding completed." Yet an OAuth refresh token and app-local session remain usable.

### 29.1. Why log integrity alone is insufficient

Every event can hold valid cryptographic signatures, yet the workflow recorded a false conclusion by checking only **IdP and SCIM API responses** without inspecting target sessions/tokens. This is a **semantic correctness and verification coverage** defect, not cryptographic tampering.

### 29.2. Required evidence chain

~~~text
HR_LEAVER_CONFIRMED
  -> IAM_DEPROVISION_TASK_CREATED
  -> IDP_ACCOUNT_DISABLED
  -> SCIM_TARGET_DEACTIVATED
  -> APP_SESSION_INVALIDATION_REQUESTED
  -> OAUTH_REFRESH_TOKEN_REVOKED
  -> TARGET_EFFECTIVE_ACCESS_DENIED
  -> OFFBOARDING_VERIFIED_CLOSED
~~~

Each event needs source, identity binding, correlation/time, and integrity protection. If an app cannot revoke sessions instantaneously, log **residual access windows/containment** instead of `Verified`.

### 29.3. Never rewrite history to make dashboards green

If closure was logged prematurely, emit a **`CORRECTION`/`RETRACTION` event** referencing the original event, explaining the error, and opening remediation. **Never edit/delete old events** in the archive. Append-only evidence lets auditors see how conclusions evolved.

## 30. Case study C — Log collector offline for 25 minutes

**Context:** SCIM connector runs continuously while the collector suffers a network partition from 11:00 to 11:25. Upon recovery, buffered events replay.

### 30.1. Possibilities

- Agent buffered sufficiently and shipped all → **ingest delay**, zero lost events.
- Buffer filled and dropped records → **sequence gap**.
- Agent restarted and reset counters → needs **epoch/partition metadata** to distinguish.
- An event sent twice → valid at-least-once duplicate.
- Attacker intentionally stopped collector → investigate log source/infra edits.

### 30.2. Verification steps

1. Check source/stream IDs and sequences/epochs.
2. Reconcile producer counters with collector receipts.
3. Check duplicate IDs and reorder windows.
4. Verify chains/signatures and external checkpoints.
5. Inspect heartbeats, lag, and drop counters.
6. Reconcile SCIM operations against target readbacks.
7. If events are missing, flag evidence gaps and remediate—never fabricate filler records to "patch" the chain.

### 30.3. Balanced resilience

An IAM system may favor availability when audit sinks fail, yet high-privilege actions may demand stricter logging. **Fail-open vs. fail-closed on logging failure** must be set by risk policy per action/impact; no single rule fits every application.

## 31. Incident response playbook for detected log tampering

When verifiers flag a mismatch or SIEM is suspected altered/deleted:

1. **Triage remaining trust**: which sources, streams, timeframes, and last trusted checkpoint remain reliable.
2. **Preserve evidence**: raw archives, snapshots, signed roots, key/audit events, and time references per capability and law.
3. **Never overwrite sources** by "fixing hashes to match" or deleting corrupted segments.
4. **Restrict modification paths**: isolate suspected compromised credentials/sessions/roles per playbook.
5. **Audit signing keys and storage admin edits** to assess key compromise.
6. **Gather independent evidence** from HRIS, IdP, SCIM targets, PAM, cloud APIs, DB logs, and network/security telemetry.
7. **Reconcile IAM state**: roles, group memberships, privileged sessions, tokens, service credentials, and Leaver status.
8. **Identify root cause**: serialization bugs, outages, sequence handling, malicious tampering, or key misuse.
9. **Restore pipeline and trust boundaries**, rotating/revoking keys if warranted.
10. **Re-run verification** and publish a new incident conclusion detailing scope, limitations, and sign-offs.
11. **Update detections/tests** to prevent recurrence.

### 31.1. Chain of custody

To make evidence usable in formal investigations, log:
- Who collected evidence, when, and with what tools.
- Origin/locations/IDs.
- Digests/checkpoints/signatures of collected artifacts.
- Who read/copied/transferred/decrypted them.
- How analyzed copies differ from originals.
- Authorized transforms and tool versions.
- What cannot be proven.

**Computing a hash after copying a file** proves the file stayed unchanged **only from that hash moment onward** (if the digest is protected), not that it was unaltered beforehand.

### 31.2. Never conclude solely from one mismatch

Mismatches can stem from:
- Canonicalization or schema version bugs.
- Encoding/normalization differences.
- Truncated transmissions.
- Key rotation using the wrong version.
- Data corruption.
- Intentional tampering.

Every case requires investigation, yet avoid declaring "attacker deleted logs" without corroborating evidence.

## 32. Log integrity test matrix

| Test | Scenario | Expected outcome |
| --- | --- | --- |
| **T1** | Alter one byte in a sealed payload. | Hash/signature verification fails. |
| **T2** | Delete one mid-stream event. | Chain/sequence gap detected. |
| **T3** | Swap order of two events in same stream. | Sequence/chain invalid. |
| **T4** | Replay previously received event. | Duplicate event ID/sequence identified. |
| **T5** | Truncate entire suffix after checkpoint. | Checkpoint/heartbeat/expected continuity reports missing tail. |
| **T6** | Edit event and recompute local digest. | External anchor/independent signature catches it under trust assumptions. |
| **T7** | Producer omits event without altering existing ones. | Heartbeats/cross-system reconciliation detects potential gap. |
| **T8** | Source clock skewed 10 minutes. | `EventTime`–`receivedAt` skew alerted; never fakes total order. |
| **T9** | Collector offline then replays queue. | Dedup/gap recovery, ingest lag recorded. |
| **T10** | Canonicalization schema changes without versioning. | Verification fails; rolled back/fixed via governed migration. |
| **T11** | Key V1 rotated; old logs need verification. | Verifies via historical trust material throughout retention. |
| **T12** | Signing key suspected compromised. | Assurance scope narrowed, incident/rotation/independent checks run. |
| **T13** | App admin tries deleting archive. | Blocked by policy; security alert/audit emitted. |
| **T14** | Retention config modified. | Independent change event + approval/alert. |
| **T15** | SIEM query projection altered. | Raw/archive digest still verifies; projection diff detected. |
| **T16** | SCIM logs success yet target account active. | Correctness/reconciliation fails even though signatures pass. |
| **T17** | Leaver session persists past disable. | Residual-access incident/remediation, not `VerifiedClosed`. |
| **T18** | Shared service account obscures attribution. | Surfaces evidence limits; recommends identity separation. |
| **T19** | Token/secret accidentally appears in logs. | Secret-scanning alert, containment, and data handling. |
| **T20** | Legal retention ends, record validly deleted. | Deletion carries approval/audit/manifest, not mistaken for tampering. |
| **T21** | Merkle inclusion proof valid while another event is missing. | Integrity proof passes, completeness insufficient; gap check fails. |
| **T22** | Break-glass during SIEM outage. | Manual/alternate evidence with truthful timestamps and post-review. |
| **T23** | Validly authorized writer signs fake record. | Signature passes; independent business/target evidence flags inconsistency. |
| **T24** | Verifier cannot access keys/checkpoints. | `INSUFFICIENT_EVIDENCE`/verification error, never auto-`PASS`. |
| **T25** | Writer can alter retention and HMAC keys. | SoD/security design review fails; requires independent trust. |
| **T26** | Dashboard cache hides new alerts. | Independent archive/event receipts still confirm them. |

### 32.1. Positive and negative verification

- **Positive:** logs emit properly, store accurately, verify intact, and remain retrievable throughout retention.
- **Negative:** modification/deletion/injection/reordering/replays are detected within the threat model.
- **Resilience:** outages/retries cause neither fake logs nor silent drops.
- **Operational:** key rotations, schema migrations, and legal deletions leave evidence.
- **IAM-specific:** JML/IdP/SCIM/PAM events reconcile back to actual access and verified revocations.

## 33. KPIs and SLOs for log integrity

| Metric | Reference definition | Pitfall |
| --- | --- | --- |
| **Integrity verification coverage** | % of batches/streams verified per policy. | 100% verified batches do not prove producer completeness. |
| **Verification failure count** | Mismatches or trust errors per source/time. | Separate config/serialization bugs from suspected tampering. |
| **Sequence gap count** | Missing sequence ranges by stream/epoch. | May reflect valid retries/repartitions; requires triage. |
| **Missing heartbeat/source silence** | Sources failing to emit within expected intervals. | Low-volume sources need dedicated heartbeats. |
| **Ingest lag** | `receivedAt - eventTime` delta by source. | Clock skew corrupts numbers. |
| **Archive coverage** | Events/streams holding immutable storage + anchors. | Do not count SIEM index alone. |
| **Anchor/checkpoint compliance** | Checkpoints saved/verified on schedule. | Anchors under writer control are not independent. |
| **Unowned log sources** | Sources lacking owners/schemas/retention. | Makes integrity gaps hard to investigate. |
| **Privileged log-access anomalies** | Unusual queries/exports/config edits. | Needs justification/approvals and named identities. |
| **Log pipeline config drift** | Changes to filters/retention/keys/agents diverging from desired state. | Cannot measure solely by incoming event counts. |
| **JML evidence completeness** | Leaver/Mover flows carrying approvals, actions, and target readbacks. | "Completed" events do not replace target verification. |
| **Time-to-detect tampering** | From initial indicator to alert/triage. | Measure using trusted timestamps and source conditions. |
| **Verification recovery time** | Time to restore trust after mismatches/outages. | "Fixing the dashboard" is insufficient. |
| **Residual privilege after verified event** | Logs claim revoked yet actual access persists. | Requires independent target probes/readbacks. |
| **Evidence access audit coverage** | Reads/exports/holds/deletions of logs are audited. | Integrity does not replace confidentiality/privacy. |

Set thresholds based on **resource risk, event frequency, retention, telemetry capability, and internal policy**. No single percentage fits every organization.

## 34. Common anti-patterns

| Anti-pattern | Why insufficient | Fix |
| --- | --- | --- |
| Computing SHA-256 and saving hash in the same editable file. | Attackers alter both content and hash. | Independent signatures/anchors, protected archives. |
| Treating TLS as end-to-end log integrity. | TLS protects only the wire between endpoints. | Source trust, storage/key governance, and verification. |
| Turning on immutable storage without checking producers. | False/missing events get stored immutably. | Independent source reconciliation, heartbeats. |
| Letting app admins delete logs. | Allows erasing self-incriminating tracks. | Separate accounts/projects/roles, SoD. |
| Using SIEM dashboards as sole primary evidence. | Queries/indexes can be altered or expire early. | Raw immutable archive + verifiable references. |
| Hash chains without anchors outside writer control. | Entire history and hashes can be rewritten. | Signed external anchors. |
| Checking content without checking sequences. | Deleting one record may go unseen in some stores. | Per-stream sequencing/gap alerts. |
| Checking signatures and assuming events are truthful. | Compromised producers sign false claims. | Target readbacks and cross-source verification. |
| Treating authentication logs as AuthZ proof across APIs. | Apps hold direct grants/local sessions. | PEP/resource logs + correlation. |
| Logging `REVOKED` immediately when PATCH is accepted. | Semantically wrong closure. | Separate request/response/readback/verified. |
| Merging `sourceTime` and `receivedAt`. | Masks ingestion lag/clock skew. | Two timestamps and time synchronization. |
| Reviewing logs with shared admin accounts. | Destroys individual attribution. | Named accounts, PAM, identity binding. |
| Rotating signing keys without logging key ID/version. | Historical logs become unverifiable. | Key inventory/rotation/checkpoints. |
| Keeping full JWTs/client secrets in audits. | Turns logs into credential stores. | Redaction and reference IDs. |
| Deleting original records and replacing with "fixed" ones. | Breaks forensic history. | Append-only correction/retraction events. |
| Not logging audit-disablement or retention edits. | Attackers turn off capture silently. | Protected control-plane auditing. |
| Auto-passing when verifiers time out. | Misreports assurance. | Verification error/insufficient evidence. |
| Immutability without backup/recovery tests. | Archives become unretrievable. | Durability/availability tests. |
| Dropping low-volume sources from monitoring. | DR/break-glass identities lack audit readiness. | Heartbeats/source ownership and periodic tests. |
| Looking only at logs to declare Leaver complete. | Residual access may still exist. | Actual target reconciliation. |

## 35. Log integrity design and operations checklist

### 35.1. Sources and ingest flows

- [ ] Inventory HRIS/IAM/IdP/SSO/SCIM/PAM/target/CI sources and service identities.
- [ ] Every source has an owner, event schema, and business purpose.
- [ ] Separate human actors, executing machine principals, and target accounts.
- [ ] Event IDs, source streams, sequences/epochs, and correlation IDs carry clear semantics.
- [ ] Capture `eventTime`/`receivedAt` with time-sync/skew monitoring.
- [ ] Ingest over TLS/mTLS or appropriately authenticated channels.
- [ ] Buffers/retries/backpressure track drops and duplicates.
- [ ] Heartbeats/source silence are monitored.
- [ ] Raw evidence stays isolated; enrichment never overwrites raw bytes.
- [ ] No unnecessary secrets/tokens/PII enter logs.

### 35.2. Cryptographic protection and verification

- [ ] Hashes/MACs/signatures and tamper-resistance goals match the threat model.
- [ ] Canonicalization/framing/algorithms/versions are documented.
- [ ] Sequences/hash chains or batch commitments protect per-stream ordering.
- [ ] External checkpoints/anchors sit outside writer control.
- [ ] Signing/HMAC keys are managed via KMS/HSM/vault with least privilege.
- [ ] Key ID/rotation/compromise processes preserve historical verification.
- [ ] Archives enforce suitable retention/immutability and admin separation.
- [ ] Verification runs periodically and during investigations without auto-passing on errors.
- [ ] Gaps/mismatches have triage, owners, severities, and evidence preservation.
- [ ] Tampering/replays/deletions/truncations are tested beyond happy paths.

### 35.3. IAM lifecycle and auditing

- [ ] Joiner logs connect identity proofing, account creation, and baseline entitlements.
- [ ] Mover logs capture old role removal, new role grants, and target readbacks.
- [ ] Leaver logs separate disable requests, target outcomes, and token/session closures.
- [ ] SoD/approval/exception logs capture independent approvers and policy versions.
- [ ] PAM/emergency logs cover activations, sessions, credentials, and post-use reviews.
- [ ] OAuth/SCIM logs leak no credentials and keep client/target references.
- [ ] Service owner Mover/Leaver never orphans workload audit ownership.
- [ ] Key/retention/log policy edits are audited independently.
- [ ] Log access enforces RBAC/ABAC, MFA/PAM per risk, and access logging.
- [ ] Retention/legal holds/privacy comply with policy and produce evidence.
- [ ] Dashboards never claim "100% verified" while target access remains mismatched.
- [ ] Close incident/log-integrity remediations only once scope and trust are verified.

## 36. Self-check exercises

### 36.1. Exercise A — Hashes sitting beside logs

An admin can edit `audit.log` and `audit.sha256`. After altering an event, they recompute SHA-256 and checks still `PASS`. Explain why, and propose separated signatures/HMACs/anchors and storage permissions.

### 36.2. Exercise B — Signed logs carrying false facts

The IdP signs `ACCOUNT_DISABLED`, yet target SaaS still lets Lan sign in with a local password. Do the logs have integrity? Which additional evidence does JML need to conclude offboarding properly?

### 36.3. Exercise C — Missing sequence 203

A collector receives sequences 201, 202, 204. List benign and malicious causes of the gap. Design heartbeat, retry, epoch, checkpoint, and reconciliation checks.

### 36.4. Exercise D — Skewed timestamps

HRIS logs Leaver at 10:00; SIEM shows the log at 09:57 because the source clock ran slow. How should `eventTime` and `receivedAt` be stored, and how should trusted time/sequences prevent wrong SLA conclusions?

### 36.5. Exercise E — Rotating signing keys

Signing key V1 expires and V2 activates. What key IDs, trust material, and epoch-transition checkpoints must the system retain to verify V1 logs 3 years from now?

### 36.6. Exercise F — PAM recording

A break-glass session is video-recorded, yet the operator can delete recordings before auditors review them. Design custody, digests/anchors, external archives, and actor attribution to strengthen the evidence.

### 36.7. Exercise G — Retention and valid deletion

A stream hits retention expiration with no legal hold. Is deleting it log tampering? Which approvals, manifests, checkpoints, and deletion audits separate valid deletion from covert purging?

### 36.8. Exercise H — Offline log collector

The collector drops offline for 25 minutes; the producer has a 10-minute buffer and does not track drop counts. Can the enterprise prove completeness? Propose buffering, heartbeats, reconciliation, and incident reporting.

### 36.9. Exercise I — Shared service account

Three CI jobs share OAuth client `deploy-prod`; all logs record one shared client ID. Do hashes/signatures suffice to attribute actions to individual jobs? Propose dedicated workload identities and job IDs bound to trusted runtimes.

### 36.10. Exercise J — Compromised signer

A private signing key leaks at 15:00, yet the breach is spotted the next day. How much trust remains in logs before/after that point? How do external anchors and cross-source evidence narrow the suspect window?

### 36.11. Exercise K — Merkle inclusion

An auditor holds a Merkle proof showing event #512 belongs to a signed batch, yet suspects 50 events were omitted before building the tree. Does an inclusion proof solve completeness? Which additional controls are required?

### 36.12. Exercise L — Log-administration SoD

One admin can grant `GlobalAdmin`, edit log filters, delete archive objects, and self-confirm verifier `PASS`. Identify the SoD conflicts and propose role separation, JIT/PAM, and independent verification.

### 36.13. Exercise M — OAuth credential leak

A client secret leaks into token-endpoint logs that get signed and written to WORM. Why is high integrity not automatically secure? Outline a plan to redact future logs, revoke/rotate credentials, lock down archive access, and investigate secret exposure.

### 36.14. Exercise N — Fixing bad events under append-only

`REVOCATION_VERIFIED_CLOSED` was emitted prematurely, and later a token is found still valid. Should the original event be edited/deleted? Propose a correction/retraction event and remediation record preserving transparent history.

### 36.15. Exercise O — 100% dashboard

A report reads "100% log signatures valid," yet 20% of service accounts lack owners, an HRIS feed went silent 4 hours, and 12 Leaver accounts stay active in SaaS. Why can't you declare the IAM audit complete? Build a dashboard separating **integrity, completeness, correctness, and effective-access closure**.

**Key takeaway:** **Log integrity** in IAM is the ability to protect or **detect modifications/deletions/injections/reordering/replays of access trails** within a **clear trust model**. Hashes are just one piece; pair with **canonicalization, sequencing, hash chains/MACs/signatures or Merkle proofs when appropriate, external anchors, key governance, immutable archives, independent verification, and SoD**. Simultaneously protect **completeness and correctness of evidence** via heartbeats, gap detection, and reconciliation across **HRIS, IdP/SSO, SCIM, RBAC/ABAC, PAM, machine identities, and actual target permissions**. Across **Joiner–Mover–Leaver**, a high-integrity `REVOKE_REQUESTED` log still **does not prove access is gone**; declare completion only when **target readbacks, session/token state, effective permissions, and verifiable audit chains** all satisfy policy.
