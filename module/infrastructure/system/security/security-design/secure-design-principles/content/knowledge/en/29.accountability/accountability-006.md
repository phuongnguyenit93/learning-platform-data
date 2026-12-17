# Tamper-Resistant Audit Logs

## Learning Objectives

After this lesson, you can:

1. Explain why **audit logs serve as evidence of actions and decisions**, not merely `console.log` lines for debugging.
2. Distinguish **append-only**, **tamper-resistant**, **tamper-evident**, **immutable storage**, **WORM**, **integrity verification**, **retention**, **durability**, and **non-repudiation**, avoiding claiming guarantees a mechanism does not provide.
3. Build threat models covering service RCE, over-privileged operators/admins, database compromise, pipeline outages, clock skew, and attackers attempting to **modify, delete, insert, reorder, or suppress events**.
4. Design **audit event schemas** capturing actor, executor, action, target, tenant, decision, outcome, correlation, and time; distinguish **who requested**, **who executed**, and **what actually occurred**.
5. Build audit pipelines with separate identities, least privilege, **separation of duties**, append-only ingestion, integrity controls, periodic verification, and replication to independent trust domains.
6. Know when to apply **hash chains, digital signatures/HMACs, Merkle trees, independent checkpoints/anchors, object versioning, or WORM retention**, and understand each mechanism's limits when events are omitted upstream.
7. Handle audit failures safely without leaking secrets/PII, support controlled investigative queries, and design tests proving log tampering is **prevented or provably detected**.
8. Write ADRs, runbooks, checklists, and review accountability architectural decisions before deployment.

## 1. Scenario: Administrator Erases Tracks After Granting Privileges

A multi-tenant SaaS exposes an admin API:

```http
POST /api/tenants/tenant-A/roles/assign HTTP/1.1
Authorization: Bearer <VERIFIED_ADMIN_TOKEN>
Content-Type: application/json

{"targetUserId":"user-77","roleId":"export-admin"}
```

The API writes a log row into the same database used by the application:

```sql
INSERT INTO audit_logs (actor_id, action, target_id, created_at)
VALUES ('admin-12', 'role.assign', 'user-77', now());
```

The security team assumes every change is traceable. However, the `application_prod` service account holds `SELECT/INSERT/UPDATE/DELETE` on `audit_logs`, and database administrators can modify both business tables and the audit table. After an unauthorized role grant, an attacker can run:

```sql
-- ANTI-PATTERN: dangerous privilege that must be eliminated;
-- NEVER execute this against a real system.
DELETE FROM audit_logs WHERE actor_id = 'admin-12';
```

The problem goes beyond "missing logs." **Whoever has a motive to alter data can also alter evidence of their own actions.** Even a service account compromised via RCE can abuse database permissions to hide tracks. Without independent copies or checkpoints, investigators cannot tell whether logs were erased or never existed.

To protect accountability, ask:

- Who may emit audit events?
- Who may **append** records versus **modify/delete** them?
- Are logs kept within the same trust boundary as the audited system?
- Can modified, inserted, deleted, rolled-back, or reordered events be detected?
- Who owns cryptographic keys, retention policies, and verification proofs?
- If logging fails, may sensitive operations proceed?
- How do we protect personal data in logs while preserving evidence?

> **Principle:** Audits must resist unauthorized modification **and** evidence integrity must be independently verified. The mere existence of a log row proves neither truthfulness, completeness, nor immutability.

## 2. Accountability: Goal and Scope of Audit Logs

**Accountability** is the ability to bind system-changing actions/conditions to a verifiable subject, decision, timestamp, and outcome under policy. Audit logs form one pillar of accountability, yet cannot replace authentication, authorization, or action controls.

### 2.1. Distinguishing Log Types

| Data Type | Primary Purpose | Usable as Audit Evidence? |
| --- | --- | --- |
| **Application debug log** | Diagnosing code errors, stack traces | Only with suitable provenance, integrity, and retention; no by default |
| **Access log** | Requests received, HTTP status | Useful for cross-checking; does not prove side effects |
| **Security audit event** | Who did what, with which scope, decision/outcome | Designed as controlled evidence |
| **Database change log** | Table mutations, transactions/CDC | Aids data verification yet often lacks business actor |
| **Infrastructure/control-plane audit** | IAM, KMS, policies, network, deploys, admins | Vital for monitoring privileges that govern audits themselves |
| **Business ledger** | Recording business transactions and state | Cross-check source; often independently protected |
| **Traces/metrics** | Performance, correlation, usage | Supports investigation; lacks completeness/integrity guarantees |

An `HTTP 200` in access logs does not prove a role assignment committed. A `REQUEST_ACCEPTED` event does not prove an external partner executed a transaction.

### 2.2. Properties to Verify Separately

| Property | Question | Example |
| --- | --- | --- |
| **Completeness** | Are all mandatory events recorded? | Does every role change emit an audit? |
| **Integrity** | Was content altered outside policy? | Mismatched hashes/signatures/checkpoints |
| **Authenticity/provenance** | Did the event truly originate from the claimed producer? | Workload identity verified by collector |
| **Ordering** | Can relevant order be reconstructed reliably? | Per-stream sequence + DB commit order |
| **Availability/durability** | Remains readable if a component fails? | Independent replicas/backups |
| **Retention** | Retained for the approved duration? | WORM retention + lifecycle policy |
| **Confidentiality** | Who may read audit data? | Search/read ACLs, encryption, and redaction |
| **Verifiability** | Can evidence be checked against an independent source? | Externally anchored checkpoints |
| **Attribution** | Captures actor, executor, grant, and target? | Never attributing every job to "system" |

A system can maintain perfect integrity yet lack **completeness** if an attacker bypasses the logger altogether. Conversely, complete logs that any admin can wipe are untrustworthy against insider threats.

### 2.3. State "Tamper-Resistant" Precisely

In real architectures, few systems guarantee **no adversary—even one controlling physical hardware or all root keys—can ever alter a byte**. State concrete objectives instead:

1. **Prevent**: routine operational principals hold no API/rights to edit or delete recorded audits.
2. **Detect**: modifications, omissions, or rollbacks are surfaced via integrity proofs, checkpoints, or independent source reconciliation.
3. **Preserve**: retention/replication prevents a single compromise from wiping all evidence.
4. **Respond**: alerting, evidence preservation, and investigation runbooks trigger upon verification failure.

When writing requirements, prefer phrasing like "**append-only for application writers; verified WORM retention per config; tampering detected within X minutes per checkpoint cadence**" rather than slogans like "logs can never be altered."

## 3. Threat Model: What Tracks Do Attackers Want to Erase?

### 3.1. Assets and Trust Boundaries

An illustrative system comprises Browser, Admin API, Job Service, Documents DB, Audit Collector, Audit Storage, Security Verification Service, and an independent checkpoint store.

```mermaid
flowchart LR
    USER["Actor / admin / attacker"]
    API["Business API<br/>AuthN + AuthZ"]
    DB[("Business DB")]
    AGENT["Audit producer<br/>bounded event emitter"]
    COL["Audit collector<br/>authenticate + validate"]
    STORE[("Protected audit store<br/>append/WORM controls")]
    VERIFY["Verifier<br/>separate identity"]
    ANCHOR[("Independent checkpoint store")]
    SOC["Security review / incident"]

    USER -->|"Command"| API
    API -->|"Business transaction"| DB
    API -->|"Signed/verified event context"| AGENT
    AGENT -->|"Authenticated transport"| COL
    COL -->|"Append + seal"| STORE
    COL -->|"Checkpoint/commitment"| ANCHOR
    VERIFY -->|"Read/check sequence + hashes"| STORE
    VERIFY -->|"Compare anchored values"| ANCHOR
    VERIFY -. "Mismatch/missing heartbeat" .-> SOC
```

The diagram shows **proposed trust boundaries**; simply "adding a collector" does not automatically secure logs. If API, collector, WORM policies, signing keys, and anchors all fall under **the same compromised full-privilege admin**, practical independence remains weak.

### 3.2. Who Can the Adversary Be?

1. **Unauthorized user** attempting to spoof actors in requests or submit fake audit events.
2. **Legitimate tenant admin** wanting to hide privilege escalations, exports, or deletions.
3. **Application RCE attacker** acting under the process's workload identity and tokens.
4. **DB administrator** modifying rows, indexes, WALs, or backups within DB privileges.
5. **Logging operator** modifying sinks, filters, retention, pipelines, or disabling collectors.
6. **Cloud control-plane admin** altering IAM, object lifecycles, KMS grants, or routing.
7. **Authorized reader insider** copying audit logs holding sensitive metadata.
8. **Network adversary** intercepting, injecting, or replaying events across unprotected channels.
9. **Signing-key attacker** forging valid signatures for bogus data within key scope.
10. **Storage provider or system failure** causing unintended data loss or rollback.

Threat models must specify **each adversary's actual effective privileges**. Never describe an append-only trigger as protection against a superuser able to disable triggers or replace binaries.

### 3.3. Common Evasion and Tampering Techniques

| Technique | Consequence | Indicators / Needed Controls |
| --- | --- | --- |
| `DELETE` audit rows | Lost events | Revoke delete rights, WORM, sequence gaps |
| `UPDATE` actor/target/outcome | Misattribution | Append-only, hash/signature verification |
| Insert fake events | Fabricated evidence | Producer identity, schema/issuer binding |
| Alter timestamps | Obscures order or investigation window | Receipt time + sequence + trusted checkpoints |
| Reorder rows | Distorts interpretation | Per-stream monotonic sequence, canonical chain |
| Roll back entire DB | Erases recent logs while internal hashes remain "valid" | External checkpoints + replication |
| Truncate chain tail | Hides latest events | Published high-water marks/checkpoints and heartbeats |
| Stop producer/collector | No new logs arrive | Mandatory event contracts, gap monitoring, fail policies |
| Alter/filter rules | Skips sensitive actions | Protected configs + inventory/mutation tests |
| Silently shorten retention | Premature deletion | SoD, WORM locks, alerts/config audits |
| Delete signing keys | Cannot verify old logs | Key escrow/public-key archives/rotation policies |
| Leak tokens in logs | Enables further compromise | Minimize, redact, ACLs, encryption |

### 3.4. Limits of Every Audit Mechanism

If a server is compromised **before emitting an event** and the attacker acts via an unmonitored path, logs may hold zero evidence of that action. Hash chains verify only **events actually received and sealed under protocol**.

Therefore maintain **multi-source visibility**: application command audits, DB change logs/CDC, cloud IAM logs, object storage access logs, control-plane events, and business-state reconciliation—each protected with independent permissions and retention.

## 4. Which Events Must Be Audited?

Not every debug message has equal forensic or legal value. Classify by **actions affecting security, privileges, data, or accountability**.

### 4.1. Illustrative Event Catalog

| Category | Critical Events | Why Needed |
| --- | --- | --- |
| Identity/AuthN | Login success/failure, session revoked, MFA changes | Investigating account takeovers |
| Authorization | Access DENY, permission grant/revoke, role changes | Tracing privilege changes |
| Data | Bulk exports, deletes, retention edits, cross-tenant shares | Attributing data access/sharing |
| Admin/Control plane | IAM policy changes, service account role changes | Detecting escalation paths |
| Crypto/PKI | Key rotate/delete, trust anchor/CA policy changes | Verifying integrity/authenticity |
| Audit infrastructure | Audit config/retention changes, verifier fails, access logs | Watching who modifies evidence itself |
| Deployment | Production releases, rollbacks, feature flag/security rule edits | Correlating incidents with system changes |
| Jobs/Providers | Request accepted, execution, final outcome, cancellation | Separating retries from real effects |
| Break-glass | Emergency elevation, approvals, usage, revocation | Detecting and reviewing emergency privileges |
| Resource limits | Quota overrides, costly job admission, disabled policies | Analyzing availability abuse |

### 4.2. Prioritize High-Impact Events

A frontend `user.clickedButton` event does not prove a DB commit. For `tenant.role.assign`, capture:

- Verified actor and **tenant scope**.
- Target user/membership and safe **before/after roles**.
- Permission/approval/policy version authorizing the decision.
- **ALLOW/DENY** decision prior to side effects.
- **COMMITTED/FAILED/UNKNOWN** execution result.
- Correlation with requests, transactions, and downstream events.

Proof requires neither secrets nor raw tokens. Many fields can be references to ACL-protected durable records rather than copies of sensitive data.

### 4.3. Never Log Only Successes

**DENY** attempts against admin APIs, out-of-scope role assignments, cross-tenant probes, and suspected replays are vital. Yet if an attacker can trigger infinite DENY requests each emitting a 1 MB audit record, **audit logging itself becomes a resource exhaustion target**.

Enforce schemas, size/rate bounds, bounded ingestion, and overload policies that never allow silent loss of mandatory events.

## 5. Designing Attributable Audit Event Schemas

### 5.1. Sample Event

```json
{
  "schemaVersion": 1,
  "eventId": "evt-7a18",
  "source": "identity-service-prod",
  "sourceSequence": 8713,
  "occurredAt": "2026-12-03T04:00:04.320Z",
  "receivedAt": "2026-12-03T04:00:04.384Z",
  "actor": {
    "type": "user",
    "id": "admin-12"
  },
  "executor": {
    "type": "workload",
    "id": "identity-service-prod"
  },
  "tenantId": "tenant-A",
  "action": "tenant.role.assign",
  "resource": {
    "type": "membership",
    "id": "membership-77"
  },
  "decision": "ALLOW",
  "outcome": "COMMITTED",
  "policyVersion": "authz-2026-12",
  "requestId": "req-901",
  "commandId": "cmd-421",
  "approvalRef": "approval-88",
  "reasonCode": "ROLE_ASSIGNMENT_APPROVED"
}
```

IDs and timestamps are **illustrative**. This JSON is a **logical unsealed event**, carrying no built-in integrity proof. Receivers must authenticate producer identity, validate schema, size, and sequence, then append/sign/hash per protocol.

### 5.2. Fields and Trusted Sources

| Field | Meaning | Preferred Source |
| --- | --- | --- |
| `eventId` | Identifies a logical event for deduplication | Verified producer/collector per protocol |
| `source` | Emitting service | mTLS/workload identity or signature verifier |
| `sourceSequence` | Position in source stream | Server-owned per-stream counter/transaction |
| `occurredAt` | When producer recorded action | Managed clock with bounded trust |
| `receivedAt` | When collector received event | Collector clock/receipt |
| `actor` | Subject originating intent | Verified session/token/approval context |
| `executor` | Workload performing actual effect | Workload identity, job grant |
| `tenantId` | Resource boundary | Verified tenant/resource owner |
| `action` | Business operation | Server-defined enum, never client input |
| `resource` | Primary target | Scoped authorized lookup |
| `decision` | Policy evaluation result | PEP/PDP per policy version |
| `outcome` | Real outcome | DB transaction/worker/provider confirmation |
| `requestId` | Technical correlation | Trusted ingress, anti-spoofed if used as evidence |
| `commandId` | One logical intent across retries | Job/command ledger |
| `approvalRef` | Additional approval | Independently audited approval service |

### 5.3. Actor, Executor, and Delegated Identity

A worker exporting files from a user-initiated job involves at least three distinct identities:

```text
initiator/actor  = user-17
approver         = admin-22 (if required)
executor         = export-worker-prod
job              = job-901
resource         = tenant-A/document-91
```

Logging only `actor="system"` hides who requested it. Logging only the user hides which workload executed it, under which grant, and whether deadlines passed.

### 5.4. Decisions Differ From Outcomes

A PEP may permit a request, yet the DB transaction rolls back, a provider times out, or a worker crashes:

```text
AUTHZ: ALLOW
COMMAND: ACCEPTED
JOB: STARTED
PROVIDER: UNKNOWN
RECONCILIATION: SUCCEEDED
```

Never collapse these into `success=true` prematurely. For async commands, record **trustworthy state transitions** linked by command/job ID.

### 5.5. Never Log Raw Secrets or Excessive Data

Avoid writing into audits:

- Raw bearer/access/refresh tokens, session cookies, or passwords.
- Private keys, API keys, webhook signing secrets, or DB credentials.
- Full contract contents, uploaded files, or health/medical records.
- Live signed download URLs.
- Full request/response bodies when action/resource/outcome suffice.
- Headers and query parameters holding unneeded PII.

**Audit logs are not raw data warehouses.** An integrity-protected audit leaking credentials causes a worse security incident.

## 6. Append-Only: First Line of Defense at the Right Layer

**Append-only** means writers can add records but cannot arbitrarily edit or delete committed records within the designed guarantee boundary.

### 6.1. Application and Administrative Privileges Must Be Separated

```text
application business service:
  - can send validated audit events
  - cannot UPDATE/DELETE audit records
  - cannot modify retention or signing keys

audit collector:
  - can append authenticated events
  - cannot alter sealed history after checkpoint
  - cannot change its own trust policy

audit verifier:
  - can read audits/checkpoints and report mismatches
  - cannot rewrite signed/anchored records

audit/security admin:
  - can review and approve policy/config changes
  - cannot unilaterally erase evidence
```

Key principle: an application runtime hit by RCE must not be able to wipe audits, and a business DB admin should not single-handedly control audit retention, KMS grants, and external anchors.

### 6.2. Distinguish API-Level Append-Only From Storage Immutability

Exposing only `POST /audit/events` over REST does not make storage immutable if the backend DB role holds `DELETE`. Conversely, an `INSERT`-only DB role can be bypassed by anyone able to alter schemas/tables, restore snapshots, delete volumes, or reconfigure storage.

Combine:

- **Application-level append-only:** services hold append rights only.
- **Storage-level enforcement:** product-specific write-once/retention/object lock.
- **Cryptographic tamper evidence:** verifiers detect mismatches against independent commitments.
- **Administrative separation:** no single identity controls policies, keys, retention, and storage across every layer.

### 6.3. Minimum Invariants

1. Records acknowledged as **committed/sealed** cannot be modified or deleted via app APIs.
2. Events carry verified provenance; producer principals cannot forge another source's identity.
3. No sensitive business transaction claims audited status until audit persistence succeeds per contract.
4. Changes to audit pipeline configs, retention, or keys are audited via an **independent channel** and reviewed.
5. Disconnections, drops, mismatches, sequence gaps, and verification failures emit operational signals.

## 7. Tamper-Resistant, Tamper-Evident, and WORM

### 7.1. Easily Conflated Terms

| Term | What It Guarantees Within Configuration Scope | What It Does NOT Guarantee |
| --- | --- | --- |
| **Tamper-resistant** | Hard to modify/delete under defined roles/paths | Invulnerable to attackers owning every layer |
| **Tamper-evident** | Post-seal alterations are detectable upon verification | Preventing anyone from altering bytes |
| **Append-only** | Normal writers only add records | Preventing truncates or storage restores |
| **WORM / immutable retention** | Blocks object/record rewrites/deletes during configured retention per product semantics | That producers emitted every event or events are truthful |
| **Object versioning** | Retains old object versions for recovery/tracing | Stopping a privileged actor from deleting all versions |
| **Digital signature** | Binds data to a verifiable key | Detecting events omitted prior to signing |
| **Hash chain** | Detects tampering within chained records given a trusted anchor | Stopping full-history rewrites or rollbacks lacking anchors |
| **Independent replication** | Preserves evidence if one site fails/is compromised | Isolation if replicas share admin credentials |

### 7.2. WORM Requires Explicit Retention and Config Controls

Merely toggling a feature named "immutable" is insufficient:

- Does it lock **individual object versions or logical keys**?
- Who can modify or bypass retention or legal holds?
- How do governance and compliance modes (if offered) differ?
- Does retention apply immediately at write time or only on later policy updates?
- Do versioning, lifecycle rules, replication, and backups preserve guarantees?
- Upon expiry, who can delete, and do verification artifacts remain intact?

**Verify against the exact documentation and behavior of the storage product used.** A generic marketing label never proves even the cloud account owner cannot alter data under any circumstance.

### 7.3. Why Versioning Alone Is Insufficient

Versioning saves previous copies on overwrite, yet a principal permitted to delete **all object versions** or shorten retention policies can still destroy evidence. Versioning aids recovery; immutability requires strict IAM policies, retention/WORM locks, and verification.

### 7.4. Append-Only + WORM Still Does Not Prove Completeness

If an attacker patches the Application Service to **skip emitting `role.assign`**, WORM faithfully preserves a log **missing that event**. Monitor producers, track sequences/heartbeats, collect DB/control-plane audits, and reconcile business state.

## 8. Hash Chains: Detecting Alterations in Event Sequences

A hash chain links each event to the preceding event's hash. Changing any byte in a sealed event changes recomputed hashes when verifiers use identical canonicalization and boundary rules.

### 8.1. Conceptual Formula

Let:

- `E_i`: the `i`-th event canonicalized per schema version.
- `H_i`: commitment/hash at position `i`.
- `H_0`: known genesis value.
- `Hash`: approved cryptographic hash function.

```text
H_0 = Hash("audit-v1/genesis" || streamId || trustedGenesisNonce)
H_i = Hash(
  "audit-v1/event" ||
  streamId ||
  uint64_be(i) ||
  H_(i-1) ||
  encode_canonical(E_i)
)
```

Here `||` denotes **unambiguous length- or boundary-delimited concatenation**, never ambiguous raw string joining. Tag `audit-v1/event` enforces domain separation. Bind `streamId` and `i` so events cannot migrate across streams.

### 8.2. Illustrating Invalid Modifications

```mermaid
flowchart LR
    G["Genesis H0"] --> E1["E1: role.assign<br/>H1 = Hash(H0, E1)"]
    E1 --> E2["E2: bulk.export<br/>H2 = Hash(H1, E2)"]
    E2 --> E3["E3: key.rotate<br/>H3 = Hash(H2, E3)"]
    E3 --> CP["Checkpoint seq=3<br/>root/hash=H3"]
    A["Attacker edits E2"] -. "H2/H3 must change" .-> E2
    CP -. "Verifier checks anchor" .-> A
```

If an attacker alters `E2` while leaving `H2` untouched, verification catches the mismatch. If the attacker **recomputes H2 and H3** yet cannot alter the independent checkpoint, the verifier catches the mismatch against the anchor.

### 8.3. A Hash Chain Inside the Same Database Is Insufficient

If an attacker can edit both events and hashes, they can:

1. Alter an old event.
2. Recompute all subsequent hashes.
3. Rewrite the table with a self-consistent chain.

A verifier reading **only that compromised DB table** will report the forged chain valid. Maintain **checkpoints/anchors outside the attacker's control** or signatures under keys they cannot abuse to re-sign history.

### 8.4. Hash Chains Must Also Protect the Tail

If an attacker deletes **both E9, E10, and their hashes**, E1–E8 remain internally valid. Detecting truncation requires publishing/anchoring **high-water marks** like `streamId, lastSequence, lastHash, checkpointTime` independently.

Heartbeats or expected checkpoint cadences detect when a stream stops emitting; they **cannot prove** every action that ought to emit an event actually did.

### 8.5. Per-Source vs. Global Chains

**Per-source/per-partition chains** scale easily with straightforward sequence assignment per producer or partition. **Global total-order chains** introduce bottlenecks and availability coupling. Designs must specify:

- Who issues `sourceSequence` and whether it can reset?
- With multiple producer replicas, who defines order?
- How are out-of-order events from queues/retries normalized?
- How are partition/epoch seals and watermarks handled?
- Does a cross-partition checkpoint/root enumerate all active streams to verify?

Never claim global total ordering solely because every service stamps timestamps.

## 9. Digital Signatures, HMAC, and Key Authority

### 9.1. What Do Digital Signatures Provide?

A **digital signature** over an event or checkpoint binds bytes to a public key trusted by verifiers under an issuer/key-version policy. Provided **the signing key sits outside the control of whoever can edit storage**, attackers struggle to forge valid commitments without stealing the key or breaking the signature scheme.

However:

- Signatures do not prove event contents are **business truth**; signers can receive fabricated inputs.
- Signatures do not prove **no events were dropped** prior to signing.
- If the key leaks, attackers can forge records or checkpoints within its scope.
- If public keys/trust histories can be swapped simultaneously, verifiers can be steered to rogue keys.
- Detecting truncation still requires independent **sequence checkpoints and time proofs**.

### 9.2. HMAC vs. Asymmetric Signatures

| Mechanism | Verification | Tradeoffs |
| --- | --- | --- |
| **SHA-256 hash** | Anyone holding the data can recompute | Does not authenticate author if attacker can update hashes too |
| **HMAC** | Parties holding **the shared secret** can compute and verify | Verifiers can also forge MACs; unsuitable as proof between mutually untrusting parties |
| **Digital signature** | Public-key holders verify; signer guards private key | Demands key lifecycle, rotation, and trusted public-key history |
| **WORM storage** | Storage policy blocks rewrites/deletes during retention | Neither authenticates events nor catches pre-ingest omissions |

When proving integrity to external auditors, **asymmetric signatures over checkpoints** separate signing from verification better than shared HMACs. Still, algorithms, threat models, and key custody dictate real assurance.

### 9.3. Sign Events or Sign Checkpoints?

Two options:

1. **Per-event signing**: strengthens source provenance and per-event checks; higher CPU and key-lifecycle overhead.
2. **Signing periodic checkpoints**: seals batches/hashes/Merkle roots periodically; more efficient yet leaves an **unanchored window** between checkpoints.

Hybrid models work well: workloads authenticate events on submission; collectors validate/canonicalize and hash-chain; a security-owned signer signs checkpoints and publishes them to an independent store.

### 9.4. Key Separation and Versioning

Signing keys need:

- Usage constrained strictly to signing matching checkpoint/stream types.
- Inability to modify log retention policies or delete audit keys outside change control.
- Risk-matched KMS/HSM protection; never assume every KMS key is automatically non-exportable.
- Stored `keyId, algorithm, signer identity, key validity` per checkpoint.
- Archived **historical public keys/trust anchors** retained long enough to verify old events.
- Rotation/revocation procedures and compromise playbooks.

**Note:** Revoking a key today does not automatically invalidate or validate every past signature. Establish trustworthy signing-time evidence and post-compromise evaluation policies.

### 9.5. Prevent Signers From Becoming Signing Oracles

If a writer can ask KMS to sign **arbitrary payloads**, an attacker compromising the writer can sign fake events that still verify cryptographically. Constrain signers by **principal, purpose, stream, sequence, policy/schema, and submission authority**, or keep signers behind trusted validation boundaries.

## 10. Merkle Trees and Checkpoints for Large-Scale Verification

**Merkle trees** aggregate many record hashes into one root. With the root signed/anchored independently, verifiers check **inclusion proofs** for individual events or validate batch roots without transferring full datasets every time.

### 10.1. Conceptual Model

```mermaid
flowchart BT
    E1["Hash(event 1)"] --> A["Hash(E1,E2)"]
    E2["Hash(event 2)"] --> A
    E3["Hash(event 3)"] --> B["Hash(E3,E4)"]
    E4["Hash(event 4)"] --> B
    A --> ROOT["Merkle root"]
    B --> ROOT
    ROOT --> C["Signed checkpoint + independent anchor"]
```

Real implementations must define **leaf hashing, internal-node domain separation, batch boundaries, leaf order, odd-leaf handling, and encoding**. A self-computed root inside a compromised zone is not independent evidence.

### 10.2. Inclusion Is Not Completeness

An inclusion proof demonstrates only that event E belongs to the set committed under the root. It does not prove **every significant event that occurred** entered that set.

Detecting **dropped records** in a stream needs sequence/ordering/size commitments and expected ranges; detecting events omitted upstream requires cross-checking independent sources.

### 10.3. Consistency Proofs and Append-Only History

In properly constructed transparency logs, **consistency proofs** prove a newer checkpoint strictly extends an older checkpoint rather than branching into rewritten history. Never assume arbitrary batch Merkle trees support consistency proofs automatically; this depends on **append-only log tree construction**.

### 10.4. Checkpoint Cadence and Detection Latency

| Anchor Frequency | Advantage | Risk / Cost |
| --- | --- | --- |
| Per event | Minimal unanchored window | Signing/write overhead and throughput |
| Every 10 seconds | Near real-time for sensitive events | Depends on key service/anchor availability |
| Every 1 minute | Common balance in some systems | Longer unanchored exposure window |
| Every 1 hour | Low overhead, simple | Gives attackers more time before commitments seal |

Intervals above are **illustrative**. Pick cadences matching desired detection windows, risk, throughput, and retention. If periodic anchoring stops immediately after a sensitive event, monitoring must detect **missing expected checkpoints**.

## 11. External Anchoring: Defending Against Self-Consistent Forged History

An **anchor** is a commitment stored in a domain the adversary cannot silently alter alongside primary logs.

### 11.1. Illustrative Checkpoint Record

```json
{
  "schemaVersion": 1,
  "streamId": "identity-prod/partition-7",
  "epoch": 4,
  "fromSequence": 8700,
  "toSequence": 8799,
  "eventCount": 100,
  "lastChainHash": "hex-digest-of-last-event",
  "merkleRoot": "hex-digest-of-batch-root",
  "checkpointId": "checkpoint-8799",
  "signedAt": "2026-12-03T04:05:00Z",
  "signerKeyId": "audit-checkpoint-key-v3",
  "signature": "signature-over-canonical-checkpoint-fields"
}
```

This is a **conceptual schema** with no real digests or signatures. Implementations must canonicalize exact signed bytes per protocol; `signature` must sit outside the bytes being signed unless separated explicitly.

### 11.2. Where Anchors Can Live

Options depending on the system:

- WORM object storage in a **separate security account/tenant**, with independent IAM and retention.
- A security-operated audit/transparency service with separate keys and logs.
- A trusted notarization/timestamping service issuing verifiable receipts.
- A separate append-only ledger/repository under segregated administrative authority.
- Periodic offline/air-gapped or vaulted replicas per recovery requirements.

Simply using "another bucket" does not create independence: two buckets governed by one compromised IAM role or KMS policy share the same blast radius.

### 11.3. What Must Be Retained to Verify History?

- Events/batches and canonical schema versions.
- Chain genesis/epoch/stream IDs.
- Checkpoints (sequences, roots/hashes, timestamps).
- Signatures and **public key/trust history**.
- Receipts from independent stores/notaries.
- Missing-stream/heartbeat check metadata.
- Hash/signature/serialization specs and matching verifier versions.

Keeping a bare hex hash in an email without knowing which bytes or signer produced it limits re-verification.

### 11.4. Two-Way Verification

Verifiers must fetch **checkpoints from the trusted store first**, then read event ranges from primary logs and recompute. Fetching both logs and "trusted hashes" from the same compromised DB risks validating a forged history.

Across replicas, compare roots/high-water marks and check signatures. On divergence, never blindly pick the "newest" copy without checking external authority.

## 12. Timestamps and Ordering: Which Time Is Trustworthy?

### 12.1. Three Distinct Timestamps

```text
occurredAt   = when application recorded action
receivedAt   = when collector received/validated event
anchoredAt   = when independent service confirmed checkpoint
```

**Application clocks** can drift, be altered, or experience delivery delays. **Collector clocks** also are not tamper-proof if the collector is compromised. **Independent anchor receipts** establish an **upper time bound** on a commitment's existence under trust policy, yet do not certify exact `occurredAt` values.

### 12.2. Supplement Timestamps With Sequences

Events may share millisecond timestamps or arrive out of order. Per-source monotonic sequences or DB commit sequences detect missing, duplicate, and out-of-order events within a stream.

Never infer global causality from physical timestamps across regions/services. Use **requestId, commandId, parentEventId, transaction IDs, and causal links** to reconstruct relationships.

### 12.3. NTP and Clock Drift

Synchronize and monitor system clocks. If clocks jump backward, verifiers must distinguish **clock anomalies** from event rewrites. Policies that "drop events with non-increasing timestamps" destroy valid evidence during clock skew; retain `receivedAt` and flag anomalies separately instead.

### 12.4. Do Not Create "Trusted Timestamps" Simply by Signing Them

Signing a producer-supplied timestamp proves only **the signer signed that timestamp string**, not that the producer's clock was accurate. When externally provable time is required, use an appropriate trusted timestamping receipt boundary.

## 13. Completeness: Preventing Missing Events Before Sealing

This is often the hardest part. **An unedited log can still omit actions that occurred.**

### 13.1. Ways Logs Go Missing

1. Code path fails to invoke `audit.emit()`.
2. Producer queue overflows and silently drops events.
3. Worker crashes between DB commit and audit emission.
4. Broker returns ACK before durable persistence per semantics.
5. Collector filter excludes `role.assign`.
6. Admin disables the audit agent or changes routing.
7. Attacker mutates the DB directly bypassing service layers.
8. Log rebuilt from an older snapshot drops recent tail.
9. Collector receives event in memory then loses it on outage before sealing.
10. Event falsely deduplicated because caller controlled `eventId`.

### 13.2. Enforce Auditing at Privilege Enforcement Points

For sensitive actions like role grants, bulk exports, evidence deletion, or IAM changes, emit events not merely at UI/Gateway layers. **Use-case/command handlers or authoritative transaction points** must record actual actions, while outer layers supplement with request/denial logs.

### 13.3. Transactional Outbox for Business + Audit Intent

When mutations and audit events belong in **the same database transaction**:

```text
BEGIN TRANSACTION
  -> Verify principal/permission/tenant/approval
  -> Apply business update
  -> INSERT audit_outbox event with committed actor/action/outcome
  -> COMMIT
END

Background dispatcher:
  -> Read durable outbox
  -> Send to independent audit collector (at-least-once)
  -> Mark delivered on verified durable receipt
  -> Retry with same eventId on timeout
```

Strength: prevents business changes committing without **same-transaction audit intent**. Yet an outbox in the business DB can still be edited by DB admins prior to shipping; combine with **bounded publisher latency, collector receipts, replicas/checkpoints, and control-plane audits**.

### 13.4. Do Not Confuse "Outbox Committed" With "Immutable Audit Committed"

If legal/architectural mandates forbid **executing an operation before evidence reaches an independent store**, transactional outbox alone falls short because events still await dispatch. Specify explicitly:

- **Strict synchronous audit acknowledgement** before side effect?
- **Atomic business+outbox** with bounded propagation window?
- **Temporary blocking** of high-risk commands when collector is down?
- **Parallel control-plane auditing** for operations outside shared DB transactions?

Never claim "outbox makes logs uneditable"; it enforces **atomic intent** within DB boundaries and supports reliable shipping when properly built.

### 13.5. Sequence Gaps and Heartbeats

Detecting missing ranges:

```text
producer: identity-service-prod/epoch-4
received sequence: 201, 202, 204
expected:            203  -> GAP ALERT
```

Yet if a compromised source skips sequence increments or stops emitting entirely, gap alerts alone miss it. Pair with **expected producer inventories, heartbeats, independent event volumes, high-water marks, and DB/CI/control-plane reconciliation**.

### 13.6. Defending Against Replay and Duplicates

At-least-once delivery redelivers events. Collectors validate producer/stream/epoch/sequence/digest and handle duplicates idempotently. Matching event IDs with **differing digests** indicate conflicts requiring investigation—never silently overwrite.

If an attacker can pick future event IDs/sequences ahead of real events, they could cause **suppression/poisoning** if the collector trusts them. Enforce provenance and verified producer namespaces.

## 14. Producers, Collectors, and Audit Storage: Security Boundaries

### 14.1. Why a Separate Collector?

A dedicated collector can enforce:

- Producer workload authentication via mTLS/audience-scoped tokens.
- Event schema/size validation, source, and stream identity checks.
- Duplicate/replay protection and sequence verification.
- Stamping `receivedAt`, `collectorSequence`, and receipts.
- Batching, hashing, checkpointing, and shipping to WORM/anchors.
- Separating read/write/audit admin roles from business workloads.

Still, collectors **improve security only** when IAM, keys, deployment controls, and event sources are truly segregated. A collector sharing processes or root accounts with audited services can be bypassed.

### 14.2. Sample Processing Flow

```mermaid
sequenceDiagram
    participant A as Business API
    participant DB as Business DB / Outbox
    participant P as Audit Publisher
    participant C as Audit Collector
    participant S as Protected Storage
    participant K as Independent Anchor

    A->>DB: Commit change + durable audit intent
    DB-->>A: Transaction committed
    P->>DB: Read pending audit event
    P->>C: Authenticated event + stable eventId
    C->>C: Validate source/schema/sequence
    C->>S: Append event/batch
    S-->>C: Durable receipt (per storage semantics)
    C-->>P: Accepted/durable event receipt
    C->>K: Signed checkpoint (periodic)
    K-->>C: Independent checkpoint receipt
    P->>DB: Mark delivered
```

This flow provides **eventual audit sealing**: mutations commit in business DB before anchoring. Define **maximum acceptable gaps**, alert on lag, and govern behavior on threshold breaches or collector outages.

### 14.3. Bounded Ingestion Without Silent Drops

Audit pipelines face volume abuse. Enforce:

- Max event size and schema validation.
- Quotas/rate limits on optional events.
- Reserved capacity/priority for sensitive mandatory events.
- Bounded buffering with durable overflow handling.
- Omitting raw PII/tokens to shrink payloads and exposure.
- Alerts and clear fail policies if mandatory events fail persistence.

Never allow an actor spamming debug/deny traffic to cause **role assignment events** to silently drop.

### 14.4. Gap Between Receipt and Durable Commitment

A collector returning HTTP `202 Accepted` might only buffer in RAM. If producers treat that as "durably audited," crashes lose events. Protocols must distinguish receipts at:

1. **Received**: bytes accepted.
2. **Validated**: schema/source checked.
3. **Persisted**: durably stored per storage contract.
4. **Sealed/anchored**: independent integrity commitment generated.

Never report a higher durability tier than actually achieved.

## 15. PostgreSQL: Append-Only Roles Do Not Replace Admin Protections

In PostgreSQL, application privileges can be restricted to **INSERT only**, forbidding UPDATE/DELETE. Even so, database owners/superusers can override standard table restrictions. The example below provides a **DB-layer defense**, not protection against all database administrators.

### 15.1. Illustrative Schema

```sql
CREATE SCHEMA audit AUTHORIZATION audit_schema_owner;

CREATE TABLE audit.events (
    audit_id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_id          text NOT NULL,
    producer_id       text NOT NULL,
    producer_seq      bigint NOT NULL CHECK (producer_seq >= 0),
    schema_version    integer NOT NULL,
    occurred_at       timestamptz NOT NULL,
    received_at       timestamptz NOT NULL DEFAULT clock_timestamp(),
    tenant_id         text,
    action            text NOT NULL,
    actor_id          text,
    executor_id       text NOT NULL,
    resource_type     text,
    resource_id       text,
    decision          text,
    outcome           text,
    event_body        jsonb NOT NULL,
    UNIQUE (producer_id, event_id),
    UNIQUE (producer_id, producer_seq)
);

-- Runtime writer must never be owner/superuser,
-- nor hold CREATE privileges for functions/triggers/DDL in audit schema.
REVOKE ALL ON SCHEMA audit FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA audit FROM PUBLIC;

GRANT USAGE ON SCHEMA audit TO audit_ingest_writer;
GRANT INSERT ON audit.events TO audit_ingest_writer;
GRANT USAGE, SELECT ON SEQUENCE audit.events_audit_id_seq
    TO audit_ingest_writer;

GRANT USAGE ON SCHEMA audit TO audit_verifier_reader;
GRANT SELECT ON audit.events TO audit_verifier_reader;
```

**Implementation notes:**

- SQL assumes roles (`audit_schema_owner`, `audit_ingest_writer`, `audit_verifier_reader`) were provisioned via approved IAM/DBA workflows. This is a **minimal example**, not a drop-in migration.
- Actual IDENTITY sequence names depend on schema/table/DDL; verify exact names and privileges for your PostgreSQL version.
- An INSERT-only writer can still **inject false events** if the collector skips source/schema verification, or flood events causing DoS.
- Default grants, role inheritance, object ownership, superusers, or `SECURITY DEFINER` functions can bypass restrictions. Audit **effective privileges**, not just two GRANT statements.
- `UNIQUE (producer_id, producer_seq)` prevents duplicate keys within **a suitable primary DB**, yet does not prove completeness or ordered emission.
- JSONB normalizes formatting differently from raw JSON; when hashing/signing events, define a **canonical representation** post-parse rather than signing raw bytes assuming JSONB preserves them verbatim.
- Event bodies may contain PII requiring schema allowlists and retention policies.

### 15.2. Append-Only Triggers — An Additional Layer, Not Absolute

Triggers can reject UPDATE/DELETE from ordinary roles:

```sql
CREATE FUNCTION audit.reject_mutation()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
  RAISE EXCEPTION 'audit event history is append only';
END;
$$;

CREATE TRIGGER audit_no_update_or_delete
BEFORE UPDATE OR DELETE ON audit.events
FOR EACH ROW EXECUTE FUNCTION audit.reject_mutation();
```

Owners/superusers with DB admin rights can disable triggers, replace functions/DDL, or tamper at storage level. **Triggers catch app bugs and low-privilege access, never replacing WORM + independent anchors + SoD.**

### 15.3. Never Let Application Runtimes Own Audit Tables

A common mistake makes `application_prod` the table owner for convenient migrations. Table owners hold DDL privileges far exceeding insert-only; on RCE, attackers can alter schemas or triggers. Separate **migration role**, **ingestion role**, **read/verifier role**, and **DB admin**, auditing migration runs separately.

### 15.4. Row-Level Security and Tenant Isolation

For multi-tenant audits, RLS or API access policies restrict queries by tenant/role. Yet RLS provides neither integrity nor immutability, and superusers/owners can bypass RLS depending on configuration.

Tenant admins generally **must not** view platform-wide security audits even when viewing their own tenant's activity. Every audit query must check permissions and itself be audited.

## 16. TypeScript Example: Emitting Audit Events After Business Decisions

### 16.1. Constructing Events From Verified Context

```ts
type VerifiedActor = Readonly<{
  actorId: string;
  tenantId: string;
  sessionId: string;
}>;

type RoleAssignmentAudit = Readonly<{
  eventId: string;
  schemaVersion: 1;
  actorId: string;
  executorId: "identity-service-prod";
  tenantId: string;
  action: "tenant.role.assign";
  targetMembershipId: string;
  targetRoleId: string;
  decision: "ALLOW" | "DENY";
  outcome: "COMMITTED" | "REJECTED";
  requestId: string;
  policyVersion: string;
}>;

async function assignRoleWithAudit(
  principal: VerifiedActor,
  targetUserId: string,
  targetRoleId: string,
  requestId: string
): Promise<void> {
  // Scope and authority never come from self-asserted req.body.role/tenant.
  const membership = await memberships.findInTenant(
    principal.tenantId,
    targetUserId
  );
  if (!membership) throw new NotFoundError();

  const decision = await policy.evaluate({
    principal,
    action: "tenant.role.assign",
    resource: membership,
    context: { targetRoleId }
  });

  if (decision.effect !== "ALLOW") {
    // Deny logs can flow through a dedicated protected channel;
    // never produce role-grant side effects.
    await securityAudit.recordDenyBounded({
      principal,
      action: "tenant.role.assign",
      membershipId: membership.id,
      requestId,
      reasonCode: decision.reasonCode
    });
    throw new ForbiddenError();
  }

  await database.transaction(async (tx) => {
    // Re-check invariants/role assignment policy within consistent boundary
    // per threat model to mitigate TOCTOU.
    await membershipCommands.assignRoleWithConditions(tx, {
      principal,
      membership,
      targetRoleId
    });

    const event: RoleAssignmentAudit = {
      eventId: randomEventId(),
      schemaVersion: 1,
      actorId: principal.actorId,
      executorId: "identity-service-prod",
      tenantId: principal.tenantId,
      action: "tenant.role.assign",
      targetMembershipId: membership.id,
      targetRoleId,
      decision: "ALLOW",
      outcome: "COMMITTED",
      requestId,
      policyVersion: decision.policyVersion
    };

    // Store intent in the same transaction as business change.
    await auditOutbox.insert(tx, event);
  });
}
```

This is **architectural pseudocode**, not standalone runnable code. `database`, `securityAudit`, `auditOutbox`, `policy`, and helpers need real implementations enforcing authorization and exception handling. Specifically, pre-transaction `decision.effect=ALLOW` must **bind validity at commit time** if memberships or policies change concurrently.

### 16.2. Transactions Can Roll Back Events Too

If a role grant fails, the same-transaction `COMMITTED` outbox row rolls back. That **does not mean skipping evidence of failed attempts**. Emit `REQUEST_DENIED` or `TRANSACTION_FAILED` via a separate policy-controlled channel without faking `COMMITTED`.

### 16.3. Never Trust Client-Supplied Events

Anti-pattern:

```ts
// INSECURE: client dictates evidence contents.
await auditCollector.append(req.body.auditEvent);
```

Attackers can send `{"actor":"admin","action":"role.assign","outcome":"approved"}` to inject false evidence. Audit events must originate from **verified principals + server-side decisions/outcomes**, with collectors verifying producer identity.

### 16.4. Audit Emitters Must Never Hold History-Deletion Rights

`securityAudit.record()` should hold credentials scoped solely to schema-valid appends. Giving the API an API key allowing both "append" and "delete entire audit stream" lets an RCE erase tracks.

## 17. Building Hash Chains and Checkpoints at Proper Cryptographic Boundaries

### 17.1. TypeScript Pseudocode for Canonical Hashing

```ts
import { createHash } from "node:crypto";

type AuditEnvelope = Readonly<{
  streamId: string;
  epoch: number;
  sequence: number;
  previousHashHex: string;
  event: unknown;
}>;

function sha256Hex(data: Buffer): string {
  return createHash("sha256").update(data).digest("hex");
}

function hashAuditEvent(envelope: AuditEnvelope): string {
  // Requires encodeCanonicalAuditV1: deterministic bytes,
  // no ambiguous fields, bounded schema and encoding.
  const canonical = encodeCanonicalAuditV1(envelope.event);
  const previous = Buffer.from(envelope.previousHashHex, "hex");

  if (!/^[a-f0-9]{64}$/i.test(envelope.previousHashHex)) {
    throw new Error("Invalid previous hash format");
  }
  if (!Number.isSafeInteger(envelope.sequence) ||
      envelope.sequence < 0) {
    throw new Error("Invalid sequence");
  }

  const header = encodeLengthPrefixedAuditHeaderV1({
    domain: "audit-chain-v1",
    streamId: envelope.streamId,
    epoch: envelope.epoch,
    sequence: envelope.sequence
  });

  return sha256Hex(Buffer.concat([header, previous, canonical]));
}
```

**Do not use directly as production code.** `encodeCanonicalAuditV1` and `encodeLengthPrefixedAuditHeaderV1` are **unimplemented** interfaces; never substitute arbitrary `JSON.stringify` and assume hash chains are secure. Validate `epoch`, stream identity, exact bytes, schema versions, digest format, and replay/duplicate rules.

### 17.2. Signing and Sealing Checkpoints

```text
checkpointBody = canonicalEncode({
  streamId,
  epoch,
  previousCheckpointId,
  fromSequence,
  toSequence,
  eventCount,
  lastChainHash,
  merkleRoot,
  algorithmId,
  signerKeyId
})

signature = authorizedSigner.sign(
  domain="audit-checkpoint-v1",
  checkpointBody
)

publish(checkpointBody, signature) to independent WORM/anchor
```

Signers must be **authorized only for their designated namespace/policy**, and publishing targets must reject forged signatures. Verifiers fetch **trusted public key history** and verify signatures, hashes, sequences, retention receipts, and anchor statuses.

### 17.3. Never Call a Hash Chain a Signature

A SHA-256 chain lacking secret/public-key verification **does not authenticate who authored data**. It detects edits relative to independent commitments. Even valid signatures can come from compromised signers, requiring key custody, issuer policies, independent attestations, and monitoring.

### 17.4. Batching and Time Boundaries

Sealing checkpoints every N records or every T minutes requires clear policies:

- If a batch has fewer than N records, does it seal on timeout?
- During quiet periods, emit **heartbeat checkpoints** or alerts?
- If the collector crashes, what state are persisted-but-unanchored events in?
- If signing fails for a batch, how do retries avoid arbitrarily switching keys or sequences?
- On epoch resets or region moves, how is the final checkpoint of the old epoch anchored?

Never let systems silently "forget" uncheckpointed tails to evade failure alarms.

## 18. WORM Storage, Retention, and Evidence Preservation

### 18.1. Illustrative Storage Topology

```text
Business account:
  application / production database / audit outbox
              |
              v
Security logging account:
  collector -> append-only event batches -> WORM retained objects
              |
              v
Independent evidence account:
  signer receipts, anchored roots, verifier reports

Different IAM administrators / KMS grants / policy approval where feasible
```

**Cloud account separation does not separate controllers** if one identity or emergency role administers every account. Audit effective IAM, policy-change logs, and offboarding.

### 18.2. Retention Modes and Bypasses

When cloud object storage provides governance/compliance retention modes, inspect **exact product semantics**. One mode may let privileged roles bypass locks, whereas another restricts changes for the retention window; always review product-specific caveats.

Never slap `immutable=true` into app-controlled object metadata and call it WORM. Test **actual API delete/overwrite behaviors**, lifecycle rules, and administrator permissions.

### 18.3. Legal Hold Does Not Mean Keeping Everything Forever

Active incidents/investigations may require retaining records past normal expiry. **Legal holds** (where supported) need strict grant/release workflows, reasons, case IDs, and independent auditing. Never let subjects under investigation clear holds.

Conversely, never retain all metadata indefinitely by default. Base retention on **actual legal, contractual, internal, and privacy requirements** verified by authorized teams—avoid inventing universal rules.

### 18.4. Encryption at Rest Differs From Log Immutability

A KMS-encrypted bucket where a writer holds `DeleteObject` still permits deletion. Encryption protects confidentiality at rest; it does not stop edits/deletes. Use IAM, retention/WORM, cryptographic checkpoints, and independent verification.

### 18.5. Replication and Backups

Replicate to **an independent blast radius**, test restores, and verify record completeness. If synchronous replication mirrors an unauthorized primary deletion, replicas lose data too unless retention blocks it.

Combine destination WORM retention, offsite archived checkpoints, and integrity-verified backups. Backups alone cannot detect tampering occurring between snapshots.

## 19. Separation of Duties and Control-Plane Protection

### 19.1. Four Privileges Never to Concentrate in One Person

| Role | Needed Duties | Should Not Unilaterally Hold |
| --- | --- | --- |
| **Business admin** | Manage tenant users/data | Delete audit evidence |
| **Audit producer** | Emit schema-valid events | Edit/delete sealed events |
| **Audit operator** | Operate collectors and capacity | Wipe retention history or swap signer keys arbitrarily |
| **Security verifier** | Read, check integrity, alert | Edit both logs and anchors |
| **KMS/key administrator** | Manage key lifecycles per approvals | Alter logs/anchors to cover tracks |
| **Retention/policy administrator** | Propose retention edits | Self-approve retention cuts or clear legal holds |
| **Incident responder** | Collect/preserve evidence | Blanket delete rights or unrestricted multi-tenant secrets |

**SoD cannot exist solely on org charts**: enforce it via IAM grants, approval workflows, MFA/JIT, session reviews, production break-glass, and continuous auditing.

### 19.2. Never Let an Admin Turn Off Their Own Monitoring

Actions such as switching audit sinks, shortening retention, altering collector IAM roles, disabling verifiers, or deleting signing keys must be **logged over an independent channel**, such as security-account control-plane logs.

If audit control plane and data plane share one compromised identity, an admin can silence logging before altering policies.

### 19.3. Break-Glass Must Remain Auditable

Emergency access during outages must enforce:

- Emergency approvals or justified case/incident workflows.
- Scoped permissions, TTL, session identity, and alerting.
- Logging management API calls via **independent monitoring sources**.
- Prompt revocation and post-incident review.
- No "permanently disable auditing to fix faster" switch.

If any special role can bypass WORM locks, **strictly monitor and test** assignments to that role rather than relying on role names.

### 19.4. Check Effective Privileges

Never stop at reading "`application` role has INSERT". Effective rights leak through:

- Role membership and inheritance.
- Service account impersonation.
- IAM wildcards and resource policies.
- CI/CD pipelines able to redeploy collector code.
- DB table ownership, migrations, `SECURITY DEFINER`.
- KMS grants and key-policy admin roles.
- Bucket lifecycle/delete/versioning admin rights.
- Log routing agents and cross-account replication.

Accountability design audits **who can alter recording or verification mechanisms**, not just who reads tables.

## 20. Security When Reading Audit Logs

### 20.1. Audited Does Not Mean Public

Audit events reveal IPs, emails, staff actions, document titles, tenant memberships, security decisions, and incident metadata. Protect audit stores with:

- Encryption in transit and at rest.
- Role-based reader authorization (security, compliance, tenant audit viewer).
- Field-level projection/redaction when sharing.
- Auditing **audit searches and exports themselves**.
- Rate/cost caps on heavy queries.
- Retention limits and periodic access reviews.

### 20.2. Tenant Audit Viewers Differ From Platform Security Analysts

A tenant admin may inspect role-change history inside their tenant, yet must never see:

- Platform-wide IAM events or sensitive security detections.
- Out-of-scope cross-tenant actors or objects.
- Internal detection rules or signing keys.
- Raw tokens/session IDs mistakenly emitted by producers.

**Resource-level authorization** applies to audit APIs; integrity never grants read access.

### 20.3. Bound Query Responses

An API `GET /audit/events?from=&to=` must never return unbounded records. Enforce pagination, query complexity/time limits, rate/quotas, and output minimization, ensuring filters cannot bypass tenant boundaries.

### 20.4. Accessing Protected Evidence

Investigative exports may need separate roles, MFA/approvals, case IDs/purposes, expiring download links, and provenance tying exports to **exact exported records**. Export audits must live **outside or chained inside integrity-protected logs** so accessors cannot erase tracks.

## 21. Privacy, Redaction, and Data Deletion Rights

"Immutable logs" can conflict with **data minimization, retention, and personal-data rights** if not reconciled upfront.

### 21.1. Never Solve This by Over-Logging

Minimize at the source:

1. Log **event types, identity refs, decisions/outcomes** instead of raw payloads.
2. Restrict PII fields strictly to traceable essentials.
3. Separate audit metadata from sensitive payloads security readers do not need.
4. Apply tokenization/pseudonymization where appropriate with separately governed re-identification maps.
5. Align retention with approved data categories and legal/compliance policies.

### 21.2. Post-Seal Redaction Needs an Explicit Protocol

If an immutable record accidentally captures a secret or disallowed PII, never **silently edit the sealed record** while pretending the hash chain held. Options by requirement:

- Keep the raw record under legal hold and serve **redacted projections** to limited viewers without modifying the sealed artifact.
- Append **correction/annotation events** referencing the original, preserving history.
- Use **envelope encryption** with dedicated data keys; upon approval, crypto-shredding keys renders content unreadable while preserving metadata/commitments (understanding backup/copy caveats).
- Where deletion is mandated, design **retention/erasure workflows** upfront and document actual scope across keys, backups, and replicas.

Never claim crypto-shredding deletes data if plaintext copies, archived keys, or downstream exports still exist.

### 21.3. Correcting False Audit Events

Bugs, clock drift, or identity-mapping errors can produce inaccurate audit events. Never overwrite history to "clean it up." Emit an annotation event instead:

```json
{
  "action": "audit.event.annotation",
  "originalEventId": "evt-7a18",
  "annotationType": "CORRECTION",
  "reasonCode": "INCORRECT_EXECUTOR_MAPPING",
  "approvedBy": "security-review-case-991",
  "occurredAt": "2026-12-03T05:00:00Z"
}
```

Annotations follow approval/trust policies and stand as **new evidence** without mutating original sealed bytes.

### 21.4. No Universal Legal Default Applies Everywhere

Retention, legal holds, data subject rights, and cross-border storage rules vary by industry, jurisdiction, and contract. This lesson teaches **engineering design principles**, not legal advice or universal organizational policy. Translate verified constraints into retention classes and owned workflows.

## 22. Fail Securely: When Collectors or Storage Fail

### 22.1. Auditing Is a Security Dependency, Though Not All Events Are Equal

Critical actions like `platform.iam.change`, `key.destroy`, `audit.retention.change`, or `tenant.role.assign` may require **durable audit acknowledgement** before committing. Routine actions like reading a public catalog can emit asynchronously with tolerable lag.

**Classify mandatory vs. optional events**, maximum unsealed intervals, and outage behaviors. Never default to "fail-open everywhere" just to protect latency.

### 22.2. Failure Matrix

| Incident | Risk-Appropriate Behavior | Anti-Pattern |
| --- | --- | --- |
| Collector timeout before durable ACK | Mandatory actions: reject/hold pending per contract; outbox recovers | Assume audited once written to socket |
| Audit DB full | Protect reserved audit capacity, alert, shed optional load | Silent log drops |
| WORM store unavailable | Bounded wait/retry, mark unsealed, enforce fail policy for sensitive actions | Claim SEALED while buffered in RAM |
| Signing key unavailable | Refuse claiming checkpoint signed; backlog + alert | Substitute unkeyed hash and label signed |
| Signature/hash mismatch | Distrust affected range, preserve evidence, investigate | Recompute chain to "fix" mismatch |
| Anchor missing | Alert on high-water mark / checkpoint delay | Treat self-consistent internal chain as sufficient |
| Producer sequence gap | Investigate source/outbox/replication; never pad gaps | Fabricate dummy events to fill numbers |
| Clock drift | Record time anomaly; preserve sequences and receipts | Drop events with backward timestamps |
| DB transaction rollback | Emit no `COMMITTED`; record attempt/denial separately | Log success despite business rollback |
| Outbox publisher crash | Durable retry with stable event ID | Mint new event IDs causing infinite duplicates |
| Collector overloaded | Bounded queues, prioritize mandatory events, alert | Disable auth/schema checks to boost throughput |
| Retention policy modified | Independent alert, approval, freeze evidence if needed | Log warning solely inside the tampered store |
| Cloud/KMS admin compromised | Check separate control-plane logs, revoke, snapshot evidence | Trust new signatures from suspected compromised keys |

### 22.3. "Reject", "Hold Pending", and "Commit Then Ship"

For business transactions needing auditing:

- **Strict denial:** if required audit persistence cannot be assured beforehand, return error and execute **no** side effect.
- **Durable intent:** atomically commit business change + audit outbox, shipping to the independent store within bounded SLA; alert or throttle further mutations if lag exceeds thresholds.
- **Pending external operation:** persist intent first, holding provider calls or key deletions until policy-compliant audit evidence exists.

Select strategies based on **real atomic boundaries**. For off-DB side effects, never assume a single transaction spans DB, audit store, and external providers.

### 22.4. Audit Outages Must Never Become a Bypass Path

Never write:

```ts
// ANTI-PATTERN: audit outage lets unlogged admin actions proceed.
try {
  await auditCollector.record(roleAssignment);
} catch {
  logger.warn("audit unavailable; continue");
}
await identityService.assignPrivilegedRole(target);
```

When policy mandates **durable auditing** before sensitive grants, verify actual receipts and run only within accepted assurance bounds. Any fallback must be a **durable, bounded, security-owned channel**, never a local file the service can delete.

### 22.5. When Primary Auditing Fails, Secondary Channels Must Record the Outage

Control planes, error monitors, and security-owned heartbeat streams should capture collector downtime, replication errors, and missing anchors. Test that a single shared failure cannot silence **every audit path simultaneously**.

## 23. Auditing Distributed Systems and Asynchronous Events

### 23.1. Requests, Commands, Transactions, and Provider Events Differ

A full-document export may span:

```text
User -> API: export requested
API -> AuthZ: allowed
API -> Job DB: accepted
Queue -> Worker: started
Worker -> Data API: read 1000 documents
Worker -> Object Store: upload encrypted report
Worker -> Job DB: completed
User -> Download API: download
```

Audits must record **transitions meaningful for accountability**. `REPORT_REQUESTED` does not replace `REPORT_COMPLETED`; `ALLOW` does not prove a file was read or downloaded.

### 23.2. Local Order, Not Absolute Global Order

If Worker X and API Y run in different regions, X's clock may trail even if its step ran later. Use **causal references**:

```json
{
  "eventId": "evt-job-completed-91",
  "source": "export-worker-prod",
  "sourceSequence": 311,
  "parentEventId": "evt-job-accepted-90",
  "commandId": "cmd-export-71",
  "jobId": "job-71",
  "action": "report.export.completed",
  "outcome": "SUCCEEDED"
}
```

Validate references per namespace without fabricating proof. Causal edges convey ordering semantics timestamps alone lack.

### 23.3. At-Least-Once Delivery and Duplicate Events

Outbox dispatchers can double-publish. Collectors/inboxes must process **idempotently** by `verifiedProducer + stream + eventId` (or protocol composite key), flagging **same ID / different digest**.

Never "deduplicate" events sharing `action/resource` blindly: two valid sequential edits are distinct events, and dropping one ruins completeness.

### 23.4. Never Trust Self-Asserted Actors in Webhooks or Queue Messages

A queue message:

```json
{
  "source": "identity-service-prod",
  "actorId": "platform-admin",
  "action": "iam.policy.changed",
  "outcome": "SUCCESS"
}
```

is untrusted payload data alone. Verify broker mTLS/ACLs, producer signatures/trust policies, schemas, business authority, and correlating state. "Arrived on an internal topic" is not sufficient proof.

### 23.5. Projection Rebuilds Must Not Fabricate New Audits

Replaying events to rebuild search/read models must neither emit fresh `role.assign COMMITTED` events as if executed today nor re-trigger side effects. For derived audit indexes, separate **original event ID/occurredAt/anchor** from **indexing timestamp**, never conflating historical records with new actions.

### 23.6. One Stream per Producer/Partition and Scale-Out

With multiple producer replicas, key streams by `logical producer identity + partition + epoch` with authoritative sequences. If every replica counts `sourceSequence=1,2,...` while claiming identical `source`, verifiers hit collisions.

Solutions:

- Collector assigns canonical ingest sequences per stream.
- Producers append to an ordered transactional log/partition.
- Per-instance epochs with verified checkpoint/transition events.
- Batch Merkle roots with explicit leaf IDs and a global stream catalog.

Document **the exact ordering guarantee scope** in an ADR and test failovers.

## 24. Independent Evidence: Reconciling Audits Against Other Sources

A self-consistent hash chain validates integrity only for sealed records. Detect omitted actions by reconciling:

### 24.1. Cross-Source Reconciliation

| Source A | Source B | What Discrepancies Reveal |
| --- | --- | --- |
| Role membership changes/CDC | `tenant.role.assign` audit | Role changes lacking audit events |
| KMS key usage/control-plane logs | Application signature events | Key usage bypassing app workflows |
| Object download/access logs | Export/download audits | Data downloads lacking request audits |
| Cloud IAM history | Security audit policy changes | IAM loosened while local logs stay silent |
| Payment provider transactions | Billing audits/outbox | Charges/refunds executed without app outcome logs |
| Deploy manifests/provenance | Security-config-change events | Version/policy edits lacking audits |
| DB WAL/change streams | Audit event streams | Direct DB updates/deletes bypassing service layer |
| Job state/outbox | Collector high-water marks | Outbox committed yet audit never arrived |

Each source carries **distinct latency, trust, and failure modes**. Reconciliation does not prove Source B is complete if both share keys/control planes, yet dramatically raises detection over a single standalone log table.

### 24.2. Sampling vs. Exhaustive Checks

Privilege and admin events may warrant **100%** periodic reconciliation. High-volume events can use aggregate counts, sampling, keyed set hashes, and risk-driven alerts.

Never claim "100% completeness guaranteed" from sampling alone. Document coverage, lag, and unchecked sources.

### 24.3. External Attestation and Trusted Receipts

An independent service signing **high-water marks** or batch proofs proves **commitments existed before a given time**. Never interpret that as "events definitely occurred at `occurredAt`" if `occurredAt` came solely from an application clock.

### 24.4. Monitoring Logging Pipeline Blind Spots

Monitor:

- Emitted audit events vs. committed commands.
- Queue/outbox lag to collector.
- Event bytes/sequence gaps and missing stream heartbeats.
- Age of last sealed/anchored checkpoint.
- Time since verifier's last full pass.
- Counts of mismatches, truncated, or rolled-back ranges.
- Changes to audit policies and keys.
- Privileged events lacking corresponding approvals/authorizations.

A dashboard reading "zero verification errors" can simply mean **the verifier crashed**. Alert on **verification cadence** and verifier heartbeats.

## 25. Independent Integrity Verification Workflow

Verifiers should run with **read-only** credentials in a separate trust boundary from producers and writers, unable to rewrite logs to force "PASS".

### 25.1. Per-Stream Verification Procedure

```text
INPUT:
  target stream, expected epoch, trusted checkpoint ID

1. Fetch checkpoint from independent anchor account/service.
2. Verify checkpoint signature, signer key version, and trust policy.
3. Verify trusted receipt/high-water mark and checkpoint chain.
4. Fetch sealed event range from audit storage by stream/epoch/seq.
5. Validate exact count, no missing/duplicate seq, source namespace.
6. Validate schema and canonical bytes per version.
7. Recompute event hash chain and/or Merkle root.
8. Compare with checkpoint hashes/sequence/count.
9. Check continuity from previous checkpoint and expected streams.
10. Reconcile critical business/control-plane events with sources.
11. Produce an immutable verification report with status and gaps.
12. Alert/investigate any mismatch, missing checkpoint, unexpected
    epoch reset, stale verifier, or out-of-policy configuration.
```

### 25.2. Classifying Verifier Outcomes

| Result | Meaning |
| --- | --- |
| **VERIFIED** | Commitments and data range satisfy all required checks |
| **HASH_MISMATCH** | Bytes/ordering mismatch anchored hash root/chain |
| **SIGNATURE_INVALID** | Checkpoint signature/key policy failed |
| **MISSING_RANGE** | Committed sequence/records missing |
| **UNEXPECTED_TRUNCATION** | Latest record trails trusted high-water mark |
| **UNTRUSTED_ANCHOR** | Cannot retrieve or verify trusted checkpoint |
| **UNVERIFIED_WINDOW** | Events unsealed/uncheckpointed beyond allowed window |
| **SOURCE_COMPLETENESS_GAP** | Business/control-plane source shows actions lacking events |
| **VERIFIER_STALE** | Verification failed to run within policy cadence |
| **CONFIG_DRIFT** | Retention/IAM/collector/signing policy drifted from baseline |

**VERIFIED never means "the system was never attacked."** It certifies strictly the properties and scope checked by the verifier.

### 25.3. Verifier Pseudocode Never Fetching "Trusted Hashes" From Primary Logs

```ts
async function verifyAuditRange(
  streamId: string,
  checkpointId: string
): Promise<VerificationReport> {
  const anchored = await independentAnchor.read(checkpointId);
  await signatureVerifier.requireTrustedCheckpoint(anchored);
  await anchorPolicy.requireApprovedStream(anchored, streamId);

  const rows = await auditReadOnlyStore.readRange({
    streamId,
    epoch: anchored.epoch,
    fromSequence: anchored.fromSequence,
    toSequence: anchored.toSequence
  });

  const result = await cryptographicVerifier.verifyCanonicalRange({
    rows,
    expectedCount: anchored.eventCount,
    expectedLastChainHash: anchored.lastChainHash,
    expectedMerkleRoot: anchored.merkleRoot,
    expectedPreviousCheckpoint: anchored.previousCheckpointId
  });

  const report = {
    streamId,
    checkpointId,
    decision: result.ok ? "VERIFIED" : "INTEGRITY_MISMATCH",
    verifiedAt: timeAuthority.now(),
    evidenceRefs: result.evidenceRefs
  } as const;

  await securityEvidenceSink.appendProtectedReport(report);
  if (!result.ok) await securityAlerts.raise(report);
  return report;
}
```

Illustrative architecture only. `cryptographicVerifier` must enforce **signatures, schema versions, domain-separated hashes, checkpoint continuity, and sequence/range integrity**. `signatureVerifier.requireTrustedCheckpoint` must validate algorithms, keys, and anchor receipts—**a boolean `valid=true` in JSON proves nothing**.

### 25.4. Running Verification During Incidents

When log tampering is suspected:

1. **Preserve current evidence**: snapshot/copy per legal/security workflow without altering original records.
2. Fetch trusted checkpoints and signer-key histories from independent locations.
3. Verify each partition/range, preserving reports and **raw evidence references**.
4. Compare replicas/backups and control-plane logs without assuming the latest replica is truthful.
5. Isolate credentials/roles able to alter logs or retention without accidentally destroying evidence.
6. Record collection provenance, tool/version, timestamps, and accessors.
7. Investigate actual side effects: role grants, exports, deletions, or KMS operations.

Never "fix hashes to PASS"—doing so erases tampering evidence. If restoring a working copy, keep **original evidence and verification reports intact**.

## 26. Audit Integrity and Immutability Test Matrix

Verifying an event appears in a table after an API call is **insufficient**. Prove unprivileged actors cannot edit/delete, high-privilege actors cannot silently alter anchored evidence, mandatory events survive crashes, and verifiers **catch tampering accurately**.

### 26.1. Negative Tests Against Tampering Vectors

| # | Test Scenario | Invariant to Prove |
| --- | --- | --- |
| 1 | App role executes `UPDATE audit.events` | DB denies; original record untouched |
| 2 | App role executes `DELETE audit.events` | DB denies |
| 3 | Ingest writer tries `TRUNCATE` or schema change | Blocked by effective privileges |
| 4 | App role tries deleting sealed WORM object | Storage denies per retention mode |
| 5 | Routine cloud role tries shortening retention | Policy denies / demands approval |
| 6 | Business admin tries editing audit signer key policy | Denied; control-plane audit logs attempt |
| 7 | Caller sends audit event spoofing `platform-admin` | Collector rejects self-asserted actor/source |
| 8 | Different workload uses wrong-audience token to append | Collector DENIES |
| 9 | Staging workload uses forged production identity/cert | Trust-domain policy DENIES |
| 10 | Duplicate event ID with differing body/hash | Collector raises conflict; never overwrites |
| 11 | Duplicate event ID with identical digest on queue retry | Idempotent accept, no duplicate logical event |
| 12 | Producer sequence skips a number | GAP alert, never fabricates filler record |
| 13 | Producer performs unauthorized sequence/epoch reset | Verifier/collector alerts |
| 14 | Attacker modifies action in a sealed event | Hash/signature verification FAILS |
| 15 | Attacker modifies actor/tenant/outcome | Integrity verification FAILS |
| 16 | Attacker deletes mid-chain event | Missing sequence/hash verification FAILS |
| 17 | Attacker inserts event and recomputes internal hashes | External checkpoint mismatch |
| 18 | Attacker reorders records | Sequence/hash/root mismatch |
| 19 | Attacker truncates tail after checkpoint | High-water mark/truncation alert |
| 20 | Attacker replaces all primary logs + internal checkpoints | Independent trusted anchor blocks silent forgery |
| 21 | Backup restore reverts to stale snapshot | Latest external checkpoint detects rollback |
| 22 | Primary and replica roots diverge | Verifier flags mismatch rather than trusting newest |
| 23 | Checkpoint signed with untrusted/retired key | Point-in-time signature/trust policy DENIES |
| 24 | Modify keyId/algorithm/streamId in checkpoint | Signature or context validation FAILS |
| 25 | Verifier's HMAC secret abused as signing oracle | SoD/key scope or signature model flags limitation |
| 26 | Collector stops yet dashboard shows 0 errors | Heartbeat/checkpoint age alert triggers |
| 27 | Disable audit producer in one service | Missing stream heartbeat / command reconciliation alerts |
| 28 | Business transaction commits without audit event | Atomic outbox/reconciliation test catches omission |
| 29 | Outbox dispatcher crashes post-collector-accept | Retrying stable eventId creates no duplicate fake audit |
| 30 | Collector returns RAM-only 202 then crashes | Event never treated as persisted/sealed |
| 31 | Mandatory audit store down during IAM change | Fail-safe policy: no unlogged privileged effect |
| 32 | Log flood targeting DENY endpoint | Bounded ingestion preserves mandatory events, alerts overload |
| 33 | Verifier fails repeatedly with silent warnings | Health/cadence alarm catches stale verifier |
| 34 | Actor writes `SUCCESS` status before DB commit | No false audit outcome produced |
| 35 | User queries another tenant's audits | Query/resource AuthZ DENIES |
| 36 | Unprivileged user tries exporting audits | DENIES and mints no signed URL |
| 37 | App logs raw Authorization/private key into event | Schema/redaction/secret-detection gate FAILS |
| 38 | One admin role can edit both WORM and anchors | Separation-of-duties/effective IAM test catches overlap |
| 39 | Retention job deletes record prematurely | WORM/policy test denies |
| 40 | Unauthorized user attempts removing legal hold | Access/approval gate denies and audits |
| 41 | Producer clock jumps backward | Event preserved; anomaly logged |
| 42 | Source self-sets `priority=security-critical` to bypass quota | Priority derived from trusted producer policy |
| 43 | Encrypted log backups lack decryption keys | Recovery test catches unreadable archives within retention |
| 44 | Signing key rotates without retaining public-key history | Verification readiness test warns |
| 45 | Replay historical events to rebuild index | Produces no false new business audits/outcomes |
| 46 | Immutable events exist while direct DB edit bypassed producer | Cross-source reconciliation detects gap |

### 26.2. Positive Tests

1. Authorized producer emits schema-valid event → collector authenticates, appends, and returns **receipt matching committed durability tier**.
2. DB transaction succeeds and outbox commits together → dispatcher ships to collector, event seals.
3. Sealed/anchored events verified end-to-end across chain, signatures, checkpoints, and sequences → `VERIFIED`.
4. Consumer retries identical eventId/digest → no extra logical record or broken order.
5. Controlled signing key rotation → both older and newer events verify via **trusted key history**.
6. Unexpired WORM objects remain readable/verifiable and resist ordinary edit/delete.
7. Storage node fails → recovers from independent replica/backup and verifies against anchored root.
8. Authorized scoped audit reader → paginated queries returning secret-free projections.
9. Approved investigator exports evidence for case ID → export audit event records on protected channel.
10. Annotation event corrects bad description while original event/hash remains untouched.
11. Outbox retries after collector outage → zero lost committed events; backlog clears within bounds.
12. Security control plane detects retention/collector config edits and alerts independently.

### 26.3. Correctness Must Be Proven by Behavior, Not Config Reading

Strict-looking IAM policies can still fail via:

- Unintended role inheritance.
- Over-privileged CI/CD pipelines.
- Unexpected DB table ownership.
- Storage governance bypass permissions.
- Replication accounts permitted to delete in both regions.
- KMS key admins able to grant themselves usage.
- Signers co-located inside compromised processes.

Test using **actual sandbox principals/roles and real storage APIs**, not merely mocking `permissionDenied()`.

### 26.4. Mutation Tests

In an authorized test environment, temporarily:

1. Grant `DELETE audit.events` to the app role.
2. Disable hostname/identity checks at the audit collector.
3. Omit emitting events for `tenant.role.assign`.
4. Return `PERSISTED` before durability commits.
5. Skip last sequence/hash checks in the verifier.
6. Read expected checkpoints from the verified DB instead of the external anchor.
7. Disable heartbeat/checkpoint freshness alerts.
8. Let signers accept arbitrary request-specified keys.
9. Shorten retention in test bucket policy.
10. Allow tenant audit readers cross-tenant queries.
11. Allow audit schemas to accept raw token fields.
12. Let consumers overwrite existing events on duplicate IDs with differing payloads.

Your test suite/policy gates must fail on every single mutation. If tests still "PASS" without an external anchor, **history rollback protection** under the threat model remains unproven.

### 26.5. Fault Injection Checkpoints

```text
T1: after business UPDATE, before audit outbox INSERT
T2: after business + outbox INSERT, before DB COMMIT
T3: after DB COMMIT, before API response
T4: after outbox publish, before producer ACK
T5: collector received event, before disk persistence
T6: collector persisted, before checkpoint signing/anchoring
T7: signing key/KMS unavailable mid-batch
T8: anchor write succeeds, response lost
T9: primary audit storage restored to older snapshot
T10: producer stops emitting events while mutating business state
T11: signer key rotation active across multi-version stream
T12: retention/replication/control-plane admin privileges misconfigured
```

Each checkpoint has distinct state and recovery behavior. Never report `AUDIT_COMPLETE` at T4 or T5 when the contract demands T6 checkpointing.

## 27. Monitoring and Alerting for Log Tampering

### 27.1. Metrics Worth Tracking

| Metric / Signal | Purpose |
| --- | --- |
| `audit_events_expected_vs_received` | Spot producers dropping events |
| Per-source high-water mark | Track stream progress |
| Sequence gaps / duplicate conflicts | Detect omissions, injections, replays |
| Outbox oldest age and pending count | Measure delay leaving business boundary |
| Collector accepted/persisted/sealed counts | Avoid equating receipt with sealing |
| Last external checkpoint age | Spot delayed or halted anchoring |
| Signature/hash verification failures | Catch tampering or canonicalization bugs |
| Verifier heartbeat/coverage | Prevent unnoticed verifier death |
| Storage retention/IAM changes | Catch weakened deletion protections |
| KMS key usage/rotation/changes | Spot rogue signing or lost key history |
| Audit reader/export activity | Spot out-of-scope investigative access |
| Cross-source reconciliation mismatches | Catch unaudited business changes |
| Unknown/rolled-back epochs | Catch snapshot restores or partition resets |
| WORM/backup restore drill results | Measure real preservation readiness |

### 27.2. Prevent Attackers From Disabling Alerts Easily

If `audit_integrity_failed` writes solely into the very audit table being wiped, attackers erase alerts too. Route alerts through an **independent security operations channel** with separately governed access and retention.

### 27.3. Baselines and Observability Blind Spots

Event volume shifts can stem from deployments or traffic drops. Combine event source inventories, expected heartbeats, committed commands, policy configs, and workload history to distinguish real downtime from attacker log silencing. **Never equate zero alerts with zero attacks.**

### 27.4. Metrics Must Not Leak Sensitive Data

Avoid using raw user emails, tokens, or event IDs as high-cardinality metric labels. Audit stores themselves hold sensitive metadata needing scoped queries and retention.

## 28. Incident Response: Preserve Evidence Before Fixing

### 28.1. Indicators of Suspected Tampering

- Invalid checkpoint signature.
- Hash chain/Merkle root diverges from external anchor.
- Sequence gaps or unexpected epoch resets.
- Retained objects vanish unexpectedly.
- Audit producer stops emitting while business transactions continue.
- IAM/key/storage policies changed right before security alerts stopped.
- Audit replicas across trust domains diverge.
- Privileged actor exports data while audit stream remains empty.

### 28.2. Response Steps

1. **Log alert and scope**: stream IDs, sequence ranges, checkpoints, policy versions, source systems, suspected window.
2. **Preserve evidence before changing anything**: sealed objects, checkpoint receipts, key histories, collector logs, IAM control-plane logs, DB/WAL/CDC, and snapshots per approved procedure.
3. **Contain tampering vectors**: revoke/suspend suspected credentials without prematurely deleting accounts needed for attribution.
4. **Cross-verify independently**: verify from external anchors, compare replicas and business state; distinguish serializer/algorithm bugs from deliberate edits.
5. **Reconstruct timeline**: actor, executor, source, event ID/sequence, command ID, and related approvals/transactions.
6. **Assess impact**: granted privileges, viewed/exported/deleted data, used keys, modified configurations.
7. **Verified recovery**: restore logging/key/retention configs, recover from authoritative sources, and re-verify without editing originals to erase mismatches.
8. **Notify/escalate** per policies and contractual/legal obligations.
9. **Post-mortem**: add tests for bypass paths, strengthen SoD, source completeness, monitoring, and runbooks.

### 28.3. Chain of Custody

Formal investigations must record who collected evidence, when, from where, tools/versions, hashes/sizes, and every transfer/access. Storage integrity **never replaces** chain-of-custody procedures when presenting evidence externally.

### 28.4. Never Treat Integrity Mismatches Alone as Proof of Guilt

Mismatches can stem from serializer bugs, botched key rotations, storage corruption, or attacks. They are **investigative signals**. Audits establish technical facts; personal or legal attribution requires formal processes, corroborating evidence, and appropriate standards. Avoid inferring motive from single events.

## 29. Migration: From Mutable `UPDATE/DELETE` Tables to Protected Evidence

Legacy systems often share a `logs` table for debug and audit under one all-powerful service account, unclear retention, and zero external verifiers. Migration must reduce risk **even before replacing the entire database**.

### 29.1. Phase 1 — Define Requirements and Evidence Inventory

- Inventory **business operations** mandating audits: role edits, exports, deletes, IAM/keys, break-glass, provider effects.
- Map where logs currently live, who can edit/delete, and who governs keys and retention.
- Classify audit records by sensitivity and retention tier.
- Write the threat model: app RCE, business admin, DB superuser, cloud control-plane admin, logging operator.
- Assess **expected completeness**, source inventory, and bypass paths (CLI/DB/direct RPC).

### 29.2. Phase 2 — Revoke Application Write-Back Privileges First

Segregate credentials:

```text
legacy_business_app:
  - no direct UPDATE/DELETE/TRUNCATE on audit store
  - no audit-table ownership
  - no retention/signing key admin

audit_ingest_writer:
  - append-only interface

audit_verifier_reader:
  - scoped read/verify

separate security admin:
  - policy/change approval according to SoD
```

Audit **role inheritance and CI/CD** to eliminate indirect paths. If the business app remains DB owner, changing GRANTs alone provides no real isolation.

### 29.3. Phase 3 — Standardize Schemas and Emission Paths

- Introduce stable event IDs/stream IDs/sequences, actor/executor/action/resource/tenant/decision/outcome.
- Emit events at **use-case/business transaction** boundaries rather than solely in GUIs.
- Use outboxes or synchronous audit protocols per risk tier.
- Define versioned canonicalization and validation per schema.
- Strip raw credentials/PII before sending to collectors.

### 29.4. Phase 4 — Introduce Immutable Storage and Anchors

- Deploy audit collectors in a separate security trust domain.
- Grant append-only and enforce retention per actual storage semantics.
- Enable signatures/checkpoints or hash chains/Merkle roots as appropriate.
- Publish trusted checkpoints to an independent account/store.
- Archive signer public-key histories and verification tools.
- Schedule periodic verification alerting on **checkpoint freshness, expected streams, and mismatches**.

### 29.5. Phase 5 — Dual-Write and Reconciliation

During transition, emit to both legacy logs and the protected audit sink:

```text
Business event
  -> durable outbox
  -> legacy analytics/debug index (query convenience)
  -> protected audit archive + trusted checkpoint
```

**Never treat legacy tables as integrity sources of truth.** Reconcile counts, event IDs, critical operations, and timestamps; log gaps rather than equating ingestion success with completeness.

### 29.6. Phase 6 — Migrate Readers and Retire Edit Paths

Audit readers can query a **search index/projection** built from the protected archive, re-verifying against sealed originals/checkpoints when formal proof is required. Restrict cross-tenant reads and audit evidence exports.

Decommission legacy delete APIs, disable unprotected sinks for mandatory events, and review retention/backup lifecycles. A forgotten `/v1/admin/audit/delete` route undoes the entire migration.

### 29.7. Phase 7 — Disaster Recovery Drill

Restore an audit range from independent replicas, verify trusted checkpoints, retrieve key/policy histories, and rebuild search indexes. Confirm:

- Do **final records prior to outage** match high-water marks?
- Are decryption/verification keys and trust stores intact?
- Did snapshot restores drop outbox sequences or events?
- Are business/IAM reconciliation sources intact for the affected window?
- Do retention and access controls survive restoration?

### 29.8. Rollbacks Must Never Reopen Delete Permissions

If the new collector fails, never roll back by restoring `DELETE audit_logs` to the app or disabling retention. Use approved **bounded/durable fallbacks**, throttle or hold sensitive actions, and reconcile once the pipeline recovers.

### 29.9. Assessing Legacy History

If older logs lacked independent hashes/checkpoints, signing them today **never proves they were untouched beforehand**. Migrate and seal from a **new trust epoch**, documenting provenance and verification limits for legacy records.

## 30. Practice Case: Audit Deletion After Data Export and Privilege Escalation

### 30.1. SaaS Scenario Context

A multi-tenant records management platform:

```text
Employee/Admin Browser
     |
     v
Identity Service ------> Business DB
   |                          |
   | (audit writes)           +-- DB admin/maintenance CLI
   v
audit_events table
   |
   +-- Admin dashboard / export CSV
   +-- Daily backup snapshot

Analytics Worker --------> Export API --------> Object Storage
CI/CD Pipeline ----------> Logging configuration + KMS
```

Current state:

1. Business Service uses a DB account holding `INSERT/UPDATE/DELETE` on audits.
2. Platform DB admin also has full write rights across business data and audits.
3. `POST /admin/roles/assign` logs `HTTP 200` without DB commit outcomes.
4. Bulk export jobs log only `actor="system"`, omitting the initiator.
5. Audit logs store raw `Authorization` headers and signed download URLs.
6. Collector accepts events from any private-subnet workload without verifying producer identity.
7. Audit object storage enables versioning **without** WORM/retention locks.
8. Signing keys and event storage are both editable by the CI service account.
9. Hash chains live in the same DB with no external checkpoints.
10. Event IDs come from clients; duplicate keys overwrite existing rows.
11. Admins can set `occurredAt`, with no collector `receivedAt`.
12. On audit timeouts, the app ignores errors and grants the role anyway.
13. A scheduled job purges logs after 7 days with no owner or review.
14. No alerts fire when audit producers stop emitting events.
15. Security analysts view dashboards without access to original evidence.
16. Restoring backups can lose the preceding 24 hours of events.
17. No audits exist for IAM changes, WORM policy edits, or KMS key deletions.
18. Audit export endpoints return all tenants to any tenant admin.

### 30.2. Tasks

1. **Threat model:** Who can edit/delete/omit events? Contrast Application RCE, DB owner, cloud admin, signing-key admin, and tenant admin.
2. **Data separation:** Which events mandate auditing versus belonging in debug/search indexes?
3. **Event schema:** Define actor, approver, executor, action, tenant, resource, decision/outcome, request ID, and job command ID.
4. **Privilege separation:** Design roles for producer, collector writer, verifier, audit reader, key admin, retention admin, and break-glass.
5. **Append-only:** Write PostgreSQL INSERT-only role policies and explain why they fail against DB superusers.
6. **Tamper detection:** Propose hash chains and externally anchored checkpoints; explain how editing E2 or truncating E9–E10 is caught.
7. **WORM:** Propose retention and test real delete/overwrite semantics; never equate versioning with WORM.
8. **Completeness:** For `role.assign`, choose transaction/outbox or strict audit receipts; identify remaining failure windows.
9. **Collector provenance:** Block event ID poisoning, fake sources, and schemas permitting raw tokens.
10. **Time/order:** Design per-source sequences, `occurredAt/receivedAt/anchoredAt`, and clock-drift alerts.
11. **Recovery:** If backups restore 24 hours back, how do verifiers use anchors, replicas, and control-plane logs?
12. **Privacy:** When legacy events contain signed URLs, how do you contain exposure and annotate without mutating sealed records?
13. **Audit access:** What may tenant admins view? Who may run platform-wide exports?
14. **Testing:** Write at least 12 negative tests, 6 positive tests, and three fault-injection checkpoints.
15. **Metrics/alerts:** Missing heartbeats, outbox lag, stale verifiers, IAM/KMS/retention edits, replication mismatches.
16. **ADR:** Compare DB append-only alone, WORM-only, and WORM + independently anchored cryptographic verification + cross-source reconciliation.

### 30.3. Reference Solution Guidance

**Target architecture:**

```mermaid
flowchart LR
    I["Identity Service<br/>authz + business transaction"]
    O[("Audit Outbox<br/>same DB transaction")]
    P["Publisher<br/>verified workload"]
    C["Security Collector<br/>validate + append"]
    W[("WORM Archive<br/>security account")]
    A[("Signed Anchors<br/>independent account")]
    V["Read-only Verifier"]
    S["Security Team<br/>incident evidence"]

    I --> O
    O --> P
    P --> C
    C --> W
    C --> A
    V --> W
    V --> A
    V -. "Verification + gap alerts" .-> S
```

**Privileges:** Identity Service lacks `UPDATE/DELETE` on audit archives; collectors are append-only; verification identities are read-only; IAM/retention/signing keys never sit under one CI account. Platform config edits require review/JIT and independent control-plane audits.

**Schema:** `tenant.role.assign` events populate from verified actors and transaction results, capturing target role/tenant/approval ref and distinguishing `decision=ALLOW` from `outcome=COMMITTED`. Export Workers record initiating actors alongside workload executors.

**Integrity:** Collectors hash-chain and seal batches; signers with separate key custody sign checkpoints. Verifiers compare roots/high-water marks against independent anchors. Attackers editing events and recomputing internal chains **cannot forge previously anchored checkpoints** while trust boundaries hold.

**Completeness:** Role grants and audit intents share DB transactions; publishers ship to collectors, monitor lag, and reconcile against business changes/CDC. Actions requiring proof prior to side effects enforce strict receipts or pend per policy instead of assuming outboxes suffice.

**Retention/privacy:** WORM retention has explicit owners and legal-hold workflows; raw tokens never enter new events. Where legacy records hold secrets, restrict access, preserve forensic evidence, rotate credentials, and serve redacted projections/controlled remediations per policy.

**Testing:** App DB role denied deletes; unexpired WORM objects resist normal deletion; editing an event fails verification; tail truncation caught by external high-water marks; cloud policy edits trigger alerts; collector outages block unlogged privileged actions; legitimate events record and verify cleanly.

**Residual limitations:** Compromised producers can **skip emitting events** on bypass paths before collectors see them. Auditing never replaces least privilege, independent control-plane logs, source reconciliation, or incident response, nor can any single log source prove everything alone.

## 31. Sample Architecture Decision Record (ADR)

```text
ADR-127: Protecting Audit Logs Against Modification, Deletion, and History Rollback

Context:
- Multi-tenant SaaS handling sensitive data, role grants,
  exports, secrets, and cloud administrative operations.
- Several business services can UPDATE/DELETE audit tables;
  DB/storage admins and CI accounts share overlapping rights.
- Asynchronous events expose loss windows across DB commits, queues,
  collector persistence, and checkpoint anchoring.
- Audit records require privacy/retention and independently
  verifiable evidence when tampering is suspected.

Goals:
- Business writers cannot edit or delete sealed audit history.
- Record edits, reordering, truncation, rollback, and unapproved
  retention/policy edits are prevented or detected.
- Critical actions carry provenance, actor/executor, scope, decision,
  outcome, and correlation without logging raw credentials/excess PII.
- Audit evidence remains readable/verifiable across node/account
  failures within accepted resilience bounds.
- Verification includes reports, cadences, and incident response.

Decision:
- Enforce versioned audit schemas, stable event IDs, verified
  producer identities, per-source sequences/epochs, actor/executor,
  tenant/resource/action, policy decision, outcome, and causal refs.
- Business services emit mandatory audit intent at use-case/transaction
  boundaries; DB mutations write audit outbox in the same transaction.
- Actions needing durable independent receipts before execution are
  classified separately and fail/pend per security policy.
- Audit Publishers use authenticated transport, durable retries, and
  idempotent event IDs; collectors validate source/schema/sequence.
- Security-controlled Audit Collectors append to archives without
  granting UPDATE/DELETE to business/service roles.
- Protect sealed batches via WORM/retention verified against actual
  storage semantics, isolating IAM/control planes.
- Per-stream/partition hash chains with versioned encoding/algorithms;
  periodic signed checkpoints capture high-water mark, event count,
  last chain hash, Merkle root, and previous checkpoint ref.
- Publish checkpoints/signatures to independent evidence accounts/stores
  with dedicated signing-key custody and public-key histories.
- Read-only verifiers fetch trusted external anchors, validate signatures,
  canonical hashes, scoped sequences/completeness, checkpoint continuity,
  and freshness, and reconcile against business/control-plane logs.
- Separate producer/collector/verifier/retention/KMS/security-reader roles;
  audit policy/key edits require approval and independent channel logs.
- Audit reader APIs enforce tenant/resource authz, pagination, and field
  minimization; security exports require purpose/case and self-audit.
- Support policy-approved retention, legal hold, redactions/projections,
  correction annotations, and lawful erasure without silent rewrites.
- Define collector/storage/key failure runbooks, fail-secure policies,
  bounded buffers, and missing-checkpoint/outbox-lag alerts.
- Never claim cryptographic completeness against pre-ingest drops; use
  source inventories, heartbeats, CDC/IAM/provider reconciliation, and
  mutation tests.

Alternatives Not Chosen:
- Application console logs inside the same business database.
- UPDATE/DELETE triggers alone claimed to stop DB superusers.
- Object versioning or encryption at rest without retention locks.
- Same-DB hash chains lacking independent checkpoints.
- Signing all events with business app/CI-owned private keys.
- Accepting audit collector timeouts while proceeding with all admin effects.
- Logging full request/response bodies for "complete evidence".

Tradeoffs:
- Storage, retention, replication, verification, and ops overhead.
- Added latency on strict-audit actions; async outboxes leave a
  detection window prior to archival/checkpointing.
- Canonical schemas, stream epochs, key rotation, and trust histories
  add complexity over basic database tables.
- WORM retention must align with privacy/erasure obligations via
  upfront minimization and correction workflows.
- Cross-region logs lack global total ordering from timestamps alone.
- Admins controlling multiple accounts remain risky; requires effective
  SoD and break-glass controls.

Acceptance Criteria:
- Runtime business identities cannot update, delete, or truncate audits.
- Invalid producer identities/audiences are rejected on append.
- Duplicate event IDs with mismatched hashes trigger conflicts; identical
  replays dedup idempotently.
- DB role-grant commits share transactions with audit intent; outbox
  dispatcher crashes lose no mandatory events.
- Zero unlogged privileged side effects when strict policy requires
  independent receipts during collector outages.
- WORM storage enforces delete/overwrite protections for full duration.
- Byte edits, middle/tail deletes, reorders, primary rollbacks, and
  forged internal checkpoints are caught by verifier/anchors.
- Historical logs verify cleanly across key rotations and restores via
  archived public keys, checkpoints, and trusted receipts.
- Readers see only granted scopes; zero leaked raw tokens/excess PII.
- Audit control-plane config/key/retention changes emit alerts.
- Stale verifiers, missing producer heartbeats, and outbox lag alert.
- Investigative extractions preserve chain of custody and immutable reports.

Residual Risks:
- Compromised producers prior to emission can omit audits; hashing and
  WORM cannot recover events never emitted.
- Compromising issuer/anchor/signer control planes remains dangerous
  if effective privileges overlap.
- Key compromise weakens signatures within affected windows; requires
  incident/key history and independent timestamp evidence.
- Extended outages can halt high-risk operations.
- Retention/erasure obligations require dedicated legal/compliance
  review per deployment rather than universal defaults.
```

## 32. Review Checklist for Tamper-Resistant Audit Logs

### 32.1. Goals and Evidence Sources

- [ ] Identified mandatory audited actions: AuthN/AuthZ, role edits, bulk exports, deletes, IAM, KMS, retention, and break-glass.
- [ ] Separated access/debug logs, audit events, business ledgers, and control-plane records.
- [ ] Every mandatory event has an owner, schema, criticality, expected source, and retention class.
- [ ] Threat model addresses app RCE, DB owner/superuser, cloud admin, logging operator, and signing-key compromise.
- [ ] Requirements separate completeness, integrity, authenticity, ordering, durability, retention, and confidentiality.
- [ ] "Append-only", "tamper-evident", and "WORM" specify verifiable bounds without absolute claims.
- [ ] Audited bypass paths across admin CLIs, queues, workers, direct DB, RPCs, cloud control planes, and legacy routes.

### 32.2. Schemas and Provenance

- [ ] Events carry stable IDs, source identities, source sequences/epochs, and schema versions.
- [ ] Actor, executor, approver/job grant distinguished under delegation.
- [ ] Tenant/resource/action derived from verified context/owners, never client self-claims.
- [ ] Audit events capture separate `decision` and `outcome`, never equating acceptance with commit.
- [ ] `occurredAt`, `receivedAt`, and `anchoredAt` semantics and trust sources documented.
- [ ] Command/request/causal references link distributed workflows and attempts.
- [ ] Collectors validate schema, size, identity, audience, blocking spoofed producers/actors.
- [ ] Same-ID/same-hash duplicates handled idempotently; same-ID/different-hash flag conflicts.
- [ ] Canonical bytes, encoding, hash/signature algorithms, and key versions strictly specified.
- [ ] Raw PII, credentials, signed URLs, and high-cardinality metadata excluded at emission.

### 32.3. Writing, Protecting, and Lifecycle

- [ ] Application writers hold append rights only—zero UPDATE/DELETE/TRUNCATE/DDL or audit-table ownership.
- [ ] Effective roles, inheritance, DB owners, `SECURITY DEFINER`, and CI/CD grants verified beyond surface GRANTs.
- [ ] Audit collectors run with dedicated identities/permissions authenticated across producer→collector channels.
- [ ] Business mutations + audit intents share transactions/outboxes or strict receipt protocols per risk tier.
- [ ] Outbox ACKs/collector receipts distinguish received, persisted, sealed, and anchored.
- [ ] Mandatory event failures never drop silently; bounded queues/backpressure/alerts and fail policies enforced.
- [ ] Archive storage enforces WORM/retention per actual provider semantics, tested against real roles.
- [ ] Versioning and encryption at rest are not mistaken for immutability.
- [ ] Replication/backups live in appropriate trust boundaries; restore drills verify hashes and checkpoints.
- [ ] Key histories/trust anchors, schemas, and verifier tools retained throughout retention windows.
- [ ] Legal hold and retention changes have owners, approvals, audits, and privacy conflict workflows.

### 32.4. Cryptographic Tamper Evidence

- [ ] Per-stream chains bind stream/epoch/sequence, domain separation, and deterministic canonicalization.
- [ ] Attackers altering events and recomputing internal chains cannot simultaneously alter trusted anchors under the threat model.
- [ ] Signed checkpoints/Merkle roots and high-water marks/lastSequence detect truncation.
- [ ] External anchors protected by identities/IAM/keys independent of primary log writers.
- [ ] Signers sign only permitted checkpoint/stream types, never acting as generic signing oracles.
- [ ] HMAC vs. digital signatures chosen per verifier trust/custody without confusing hashes with signatures.
- [ ] Key rotation/revocation retain histories and rules for evaluating pre/post-compromise signatures.
- [ ] Verifiers fetch checkpoints from independent stores, never reading expected hashes from the verified DB.
- [ ] Verifiers check sequence gaps, duplicates, consistency, signer trust, and freshness/cadences.
- [ ] Heartbeats/source inventories and cross-source reconciliation catch un-ingested omissions.
- [ ] Verification outputs and failure alerts persist in an independent security-controlled channel.

### 32.5. Separation of Duties, Reading, and Privacy

- [ ] Producer, collector writer, verifier reader, KMS/key admin, and retention policy admin never collapse into one service role.
- [ ] Modifying audit pipelines/sinks, keys, WORM policies, and legal holds requires approval/JIT and control-plane auditing.
- [ ] Break-glass enforces scope, TTL, justification, monitoring, and post-review.
- [ ] Tenant audit readers view only records within their tenant/data scope and allowed fields.
- [ ] Audit searches/exports enforce authorization, pagination/cost controls, and self-auditing.
- [ ] Sealed originals are never silently overwritten for corrections; annotations or redacted projections apply per policy.
- [ ] PII/secret retention and erasure workflows reviewed by authorized owners rather than claiming blanket WORM overrides.
- [ ] Log stores, indexes, backups, and DLQs protected against unauthorized reads.

### 32.6. Testing and Operations

- [ ] Negative tests prove app roles cannot UPDATE/DELETE/TRUNCATE audit tables or WORM archives.
- [ ] Tests prove single-event tampering, reordering, tail truncation, and rollbacks are caught via anchors.
- [ ] Tested forged sources, wrong audiences, duplicate event ID conflicts, wrong epochs, and clock drift.
- [ ] Fault injection tests cover pre/post DB COMMIT, collector persistence, checkpoint signing, and anchor receipts.
- [ ] Tests confirm mandatory audit outages block unlogged privileged actions where policy forbids.
- [ ] Role hierarchy/CI/KMS tests confirm no indirect history-rewrite paths exist.
- [ ] Negative tests cover out-of-scope tenant audit queries/exports and raw token logging.
- [ ] Positive tests cover legitimate writes, verification, recovery, key rotation, and reads.
- [ ] Scheduled verification/reconciliation runs with alerts on stale verifiers or late checkpoints.
- [ ] Metrics track observed completeness, sequence gaps, outbox lag, and integrity mismatches without leaking secrets.
- [ ] Incident runbooks cover forensic preservation, chain of custody, restore, and re-verification.
- [ ] ADRs document threat model, trust boundaries, control-plane admins, detection windows, retention, privacy, and residual risks.

## 33. Self-Assessment Questions

1. How do audit logs differ from application debug logs in goals and guarantees?
2. Why is having an `audit_logs` table insufficient to prove users or admins cannot hide misconduct?
3. How do **tamper-resistant** and **tamper-evident** differ?
4. Does an append-only API prevent DB owners/superusers from dropping the table? Why?
5. Which bypass permissions and limitations must be checked on WORM retention?
6. Do object versioning or encryption at rest automatically guarantee audit immutability?
7. Into which concrete, measurable/testable criteria should "logs cannot be altered" be translated?
8. How does completeness differ from integrity? Can a valid hash chain still miss events?
9. Why should audit events separate **actor** from **executor**, especially with async workers?
10. Does `ALLOW` in a log prove a side effect committed or a provider executed?
11. How do `occurredAt`, `receivedAt`, and `anchoredAt` differ in trust provenance and meaning?
12. Why can logging full raw request bodies, bearer tokens, or signed URLs cause new security incidents?
13. Which permissions on an audit store should an application writer hold versus lack?
14. Which failures do DB triggers blocking UPDATE/DELETE catch, and whom can they not stop?
15. How does a chain `H_i = Hash(H_(i-1), event_i)` detect record modifications?
16. If an attacker edits an event and recomputes all hashes inside the same database, what catches it?
17. Why is a trusted high-water mark required to detect **tail truncation** of a hash chain?
18. What tradeoffs exist between global hash chains and per-source/per-partition chains?
19. How do SHA-256 hashes, HMACs, and digital signatures differ regarding who can forge evidence?
20. Does a valid signature prove an event actually occurred? When can a signer still sign false data?
21. Why must signers be restricted by stream/purpose instead of acting as general signing oracles?
22. How do Merkle roots help verify huge batches?
23. Does an inclusion proof confirm every business action was logged?
24. What do consistency proofs establish, and why doesn't every Merkle tree support them out of the box?
25. Which fields must an external checkpoint carry to detect truncation/rollbacks?
26. If the audit store and checkpoint store share one compromised IAM admin, does sufficient "independence" remain?
27. Why should you never fetch both events and expected hashes from the same suspected compromised DB?
28. When signing keys rotate or are revoked, what must verifiers retain to verify historical signatures?
29. If a private signing key leaks, should all prior signatures automatically be assumed false or valid?
30. If a producer stops emitting `role.assign` before the collector receives anything, will WORM/hash chains catch it?
31. What kinds of missing audit intent does a transactional outbox protect against, and what risk windows remain?
32. How do `RECEIVED`, `PERSISTED`, `SEALED`, and `ANCHORED` receipts differ?
33. When the audit collector is down, how can an IAM change handle failure securely?
34. Why must systems never report "audit complete" after writing only to a RAM buffer?
35. What happens if a compromised producer emits a duplicate event ID carrying a different payload?
36. Which forms of missing data do heartbeats and per-source sequences detect?
37. Are timestamps alone sufficient to reconstruct global order across services/regions?
38. Why must edits to **retention, IAM, audit routes, and KMS keys** be audited on an independent channel?
39. How should separation of duties among audit writer, security verifier, retention admin, and key admin be enforced?
40. Should a tenant admin view platform-wide security logs or export another tenant's audits?
41. When an original sealed event holds inaccurate data, how can it be corrected without rewriting history?
42. How do you minimize privacy exposure over long log retention while preserving investigative evidence?
43. If an old DB snapshot with a self-consistent hash chain is restored, can rollback be detected? From what?
44. Which failure states should an audit verification report distinguish?
45. Why must systems monitor **verifier heartbeats**, not solely `verification_failures=0`?
46. What do CDC, provider, IAM, and KMS logs add beyond application audits?
47. Does a hash mismatch always mean intentional attack? Which other possibilities must you check?
48. Which chain-of-custody details are needed when submitting logs to an investigation?
49. What minimal negative tests prove application RCE cannot erase logs?
50. In an ADR, how should **threat model, detection windows, retained history, key/admin independence, and completeness limits** be documented?

**Key takeaway:** **Tamper-resistant audit logs** are a **verifiable architectural goal**, not a free property of a log table, TLS, or a digital signature. Emit events from **verified actors and business outcomes**, segregate write/read/admin privileges, grant **append-only** to writers, enforce **WORM/retention** per verified storage semantics, and pair **hash chains/Merkle roots + signed checkpoints + external anchors** to catch modifications, deletions, reordering, and rollbacks. To prove **completeness**, add transactional outboxes, independent reconciliation sources, sequences/heartbeats, and monitoring. Protect privacy, handle outages by risk tier, and always preserve and re-verify original evidence before drawing investigative conclusions.
