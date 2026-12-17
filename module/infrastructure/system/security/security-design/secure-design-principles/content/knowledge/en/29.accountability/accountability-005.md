# Proportionate Non-Repudiation: Building Trustworthy Evidence for Critical Actions

## 1. The Problem: "I Never Performed That Transaction"

A multi-enterprise financial SaaS lets employees create payment requests and managers approve them. After the system transfers 500 million VND, a manager complains: **"I never approved this transaction."**

The application has one log line:

~~~text
2026-12-03 10:15:25 | admin@example.test | approve | payment-1042
~~~

This log is **insufficient** to conclude the manager personally approved it. It could have been produced by a shared account, a hijacked session, an operations script, a mapping bug, or someone permitted to edit logs. More importantly, the log does not show **what content the person saw**: when they clicked the button, the amount might have been 5 million, then changed to 500 million before execution.

**Non-repudiation** is a security goal aimed at producing and preserving **sufficiently trustworthy evidence** so a subject cannot easily deny an action, message, or approval attributed to them. In practice, evidence can render a denial **untenable**, yet **never guarantees absolute proof of who acted** or automatic legal conclusions in all situations.

The key lies in **"proportionate"**: not every page view or button click needs an individual digital signature and heavyweight evidentiary workflow. Assurance levels must match:

- **Consequences:** monetary value, privilege impact, data sensitivity, reversibility.
- **Dispute likelihood:** who stands to gain from denying, when, and why?
- **Threat model:** credential sharing, session hijacking, insiders, log tampering, key compromise.
- **Operational constraints:** user experience, latency, retention cost, and recovery.
- **Organizational/legal requirements:** evidence types and retention windows defined by responsible owners for the context.

This lesson belongs to the **Accountability** chapter of the **Secure Design Principles** module (`SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`). Module scope: applying **least privilege, secure defaults, defense in depth, fail securely**, identifying trust boundaries, reducing attack surface, and evaluating architectural decisions prior to implementation.

### 1.1. Learning Objectives

After this lesson, learners can:

1. Distinguish **authentication, authorization, accountability, auditability, integrity, and non-repudiation**.
2. Build a threat model for **disputed actions or approvals**, stating clearly what evidence does and does not prove.
3. Choose proportionate assurance levels: **basic audit, integrity-protected audit, transaction confirmation, verified digital signatures**.
4. Design evidence capturing **actor, intent, resource, content version, transaction ID, result, time, keys/identities, and processing chain**.
5. Distinguish **HMAC/shared secrets, asymmetric signatures, service signatures, user signatures, and mTLS**, along with each mechanism's limits.
6. Protect **logs, keys, timestamps, chain of custody, privacy, and retention** against errors and insider abuse.
7. Test scenarios covering **spoofing, post-approval content alteration, replay, log tampering, privilege revocation, audit failures, and disputes**.

## 2. Concepts and Boundaries: Do Not Conflate Security Properties

### 2.1. Six Distinct Questions

| Property | Primary Question | Example Evidence | Does Not Automatically Guarantee |
|---|---|---|---|
| **Authentication** | Which identity/account are we communicating with? | Session, MFA, client certificate | That the real human understood/approved the content |
| **Authorization** | What may that identity do on which resource? | Policy decision by actor/action/resource | That the action was actually executed |
| **Integrity** | Was the content modified without authorization? | AEAD tag, hash/signature, version constraint | Who actually authored the content |
| **Accountability** | Can responsibility for an action be attributed to a subject/process? | Actor–action–resource–result audit | Evidence strong enough for independent dispute |
| **Auditability** | Can the event sequence be reconstructed and verified? | Event logs, traces, immutable archive | That logs are accurate, complete, or un-forged by admins |
| **Non-repudiation** | Is there suitable evidence to counter a denial? | Transaction-bound confirmation, signatures, evidence bundle | Absolute legal conclusion or proof of who held the device |

**A system with strong authentication does not automatically have strong non-repudiation.** A user logging in with MFA at 09:00 does not by itself prove they approved a specific 500-million transaction at 10:15.

### 2.2. Types of Denial to Model

- **Denial of origin:** "I never sent this command/message."
- **Denial of approval:** "I never agreed to this amount/recipient/version."
- **Denial of receipt:** "I never received that notification/handoff."
- **Denial of execution:** "My service never performed this mutation."
- **Denial of timing:** "I did not do it before the deadline or after my privileges were revoked."

These are **different evidentiary requirements**. An HTTP `200 OK` from a server only indicates a response was observed; it **does not automatically prove the recipient read and understood the contents**. An email delivery receipt likewise does not prove a human opened or consented.

### 2.3. "Non-Repudiation" Does Not Mean Humans Can Never Deny

Anyone can verbally deny anything. The engineering question is **the trustworthiness, independence, and verifiability of the evidence**, not forbidding denials. Plausible explanations must also be investigated:

- Stolen device or key.
- Shared accounts, authorized assistants/delegates.
- Phishing or session hijacking.
- UI displayed different content than what was signed.
- Provider or system administrator forged or lost audit records.
- Inaccurate server clocks.
- Weak subject verification or account recovery procedures.

Never claim "legally non-repudiable" solely because a system uses hashes, HMACs, KMS keys, or append-only logs.

## 3. Threat Model for Action Evidence

To select proportionate controls, start from a **concrete dispute**, not from "should we use RSA or Ed25519?".

### 3.1. Who Controls Which Components?

| Actor | Assumed Capabilities | What Needs Protection |
|---|---|---|
| Legitimate user | Can click buttons, issue requests, and later deny | Intent, approved content, timing |
| Account/session hijacker | Can call APIs as the user to some degree | Binding fresh authentication to the specific transaction |
| Application admin | Can modify DB or system configs | Separating action execution from evidence editing |
| Log/storage admin | Can delete, edit, or hide logs if over-privileged | Integrity, completeness, and independent storage |
| Compromised workload/worker | Can emit events or use service credentials | Producer identity, scope, job authority |
| External partner | May deny requests/responses or present conflicting logs | Signatures/protocol receipts and mutual reconciliation |
| Key administrator | Can issue, revoke, or use keys per policy | Key governance, auditing, and separation of duties |
| Investigator | Must retrieve and verify evidence months later | Chain of custody, retention, reproducible verification |

### 3.2. Assets to Protect

**Business assets** may include payment intents, approval decisions, role changes, data disclosures, infrastructure config edits, contract signings, software releases, or data deletion requests.

**Evidentiary assets** include:

- Snapshot of the exact content actually viewed and approved.
- Identity and assurance level of the executing human/system.
- Relevant authentication/authorization context at action time.
- Event ID, transaction ID, revision, committed result, and chain-of-events.
- Signatures, public keys, certificates/attestations, and verification metadata.
- Timestamps, time provenance, retention policies, and access control records.
- Artifacts needed for later retrieval and re-verification.

Not every event needs every field above. **Minimizing data and keeping just enough evidence** is part of secure design.

### 3.3. Illustrative Attack Tree

~~~mermaid
flowchart TD
    GOAL["Make an unauthorized action look approved"] --> A["Impersonate actor"]
    GOAL --> B["Alter content after confirmation"]
    GOAL --> C["Edit or delete evidence"]
    GOAL --> D["Exploit replay and timing"]
    GOAL --> E["Abuse delegate or worker"]
    A --> A1["Account/Session takeover"]
    A --> A2["Shared credentials"]
    B --> B1["Approve v7, execute v8"]
    B --> B2["UI differs from signed content"]
    C --> C1["DB admin edits audit"]
    C --> C2["Key admin forges service signature"]
    D --> D1["Replay old signature onto new intent"]
    D --> D2["Stale job after revocation"]
    E --> E1["Queue self-asserts actor/tenant"]
~~~

A single measure like MFA mitigates only certain branches. **Defense in depth** must match the action's consequences.

## 4. Choosing Risk-Based Non-Repudiation Levels

No single tier scale applies universally across every industry. The table below is an **illustrative design framework** for discussing requirements before implementation.

| Illustrative Level | Typical Actions | Minimum Controls to Consider | What Can Be Substantiated |
|---|---|---|---|
| **A — Basic audit** | Viewing dashboards, editing low-risk preferences | Authn, authz, structured audit, request ID, short policy retention | System recorded the account/session performed the action |
| **B — Integrity-protected audit** | Editing team settings, bounded data imports | Tamper-evident logs, before/after versions, actor–action–resource–result, clock policy | Better-protected internal evidence chain |
| **C — Strong transaction confirmation** | Sensitive role grants, bulk PII exports, large payout approvals | Step-up auth, clearly presented content, transaction binding, approval snapshot, SoD, independent audit | Stronger proof of specific intent and committed result |
| **D — High-assurance signatures/evidence** | Contracts or transactions demanding high independent proof | Subject-controlled asymmetric signatures per model, identity/PKI, trusted time if needed, long-term validation, custody | An independent verifier can check signatures and bundle per defined trust model |

### 4.1. Do Not Default to Level D for Every Event

Applying individual digital signatures to toggling a checkbox causes:

- Complex UX, repeated authentication prompts adding little security value.
- Heavy key/certificate management overhead and key-loss risks.
- Excessive retention of sensitive data.
- Difficult migrations and recovery upon key expiration.
- User fatigue, leading users to approve without reading content.

**The goal is evidence proportionate to the decision being protected**, not maximizing signature counts.

### 4.2. Risk-Based Decision Matrix

Organizations can weigh criteria such as:

| Criterion | Low | High |
|---|---|---|
| Financial impact | Changing preferences | Large wire transfer or withdrawal role grant |
| Data impact | Editing private tags | Bulk export of customer records |
| Reversibility | Easily undone | Funds transfer or external data disclosure hard to undo |
| Dispute probability | Low disagreement | Internal approvals, contracts, partner transactions |
| Attacker capability | Ordinary user | Insider holding DB/log/KMS privileges |
| Evidence duration | A few days | Years per identified obligations |
| Independent verification | Internal only | External organization or third-party review needed |

Select controls via **approved risk acceptance and requirements**, rather than mechanically applying the heaviest tier everywhere.

### 4.3. Functional Mapping Reference

| Function | Reference Level | Rationale and Exceptions |
|---|---|---|
| Changing app theme | A | Low impact; structured audit may suffice |
| Editing outbound SMTP config | B or C | Can enable exfiltration depending on permissions and recipients |
| Granting tenant admin role | C | Broad privilege impact; needs approval/step-up and audit |
| Approving large payments | C or D | High content/amount binding and dispute risk |
| Signing electronic contracts | Per specific requirements, possibly D | Legal conditions and identity assurance need specific assessment |
| Deploying to production | B/C | Artifact provenance, approver, environment, diff |
| Creating wiki drafts | A/B | Depends on sensitivity and reversibility |

**Never treat this table as legal compliance certification in any jurisdiction.** Legal requirements and signature validity must be assessed in the deployment context.

## 5. Evidence Chain: Who, Did What, On What Content, With What Outcome?

A meaningful evidence event should separate **request submitted**, **permission decision**, **committed action**, and **external side effects**.

### 5.1. Core Components

| Component | Role | Notes |
|---|---|---|
| `event_id` | Event identifier | Prevents confusion/duplicates; does not prove permission |
| `transaction_id` / `operation_id` | Links request–approval–execution | Tightly bound to one intent; never shared across distinct intents |
| `actor_id` | Account/workload identity recognized by the system | Never self-asserted from untrusted body/headers |
| `authentication_context` | Assurance level, method, recency | Never store secrets/codes or raw MFA tokens |
| `authorization_context` | Action, resource, scope, policy/version | Policy decisions must rely on authoritative sources |
| `intent_snapshot_ref/digest` | Exact content approved | Properly canonicalized and bound to UX presentation |
| `resource_version` | Revision at decision/commit time | Mitigates TOCTOU and stale approvals |
| `result` | DENIED, COMMITTED, FAILED, PARTIAL... | Never equate "clicked" with "executed" |
| `occurred_at/recorded_at` | Event and recording timestamps | Clock provenance and skew must be understood |
| `service_identity` | Emitting/executing workload | Distinct from the human authorizing the action |
| `evidence_integrity` | Tamper protection | Hash chain, signatures, WORM per threat model |
| `tenant_scope` | Organization/customer boundary | Never allow event A to adopt B's identities/targets |

Never log passwords, access tokens, private keys, OTPs, raw session cookies, or full PII payloads merely for "complete evidence".

### 5.2. Separating Lifecycle Events

~~~mermaid
sequenceDiagram
    participant U as User
    participant API as Application API
    participant ID as Identity/Policy
    participant DB as Transaction DB
    participant AUD as Audit writer
    participant ARCH as Protected evidence store
    U->>API: View transaction details v12
    API->>ID: Authn/authz context
    ID-->>API: Permissions established
    U->>API: Confirm intent-bound approval(v12)
    API->>DB: Conditional commit + outbox
    DB-->>API: Committed revision + operation ID
    API->>AUD: Record accepted/committed evidence
    AUD->>ARCH: Append protected record
    API-->>U: Result + receipt reference
~~~

**Important:** the diagram shows responsibilities, not an assumption that post-commit audit delivery is atomic with the DB. Real designs require **transactional outbox or equivalent durable auditing** to prevent business commits succeeding while audit events vanish on crash/network loss.

### 5.3. "Attempted" Events Differ From "Committed"

~~~json
{
  "event_type": "role.grant.attempted.v1",
  "operation_id": "op-A108",
  "actor_ref": "tenant-A/user-17",
  "resource_ref": "tenant-A/user-42",
  "requested_role": "admin",
  "decision": "DENIED",
  "reason_code": "MISSING_APPROVER"
}
~~~

This event proves only under the trust model that **the system recorded an attempt**; it does not prove the role was granted. A `role.grant.committed.v1` event requires proof the mutation committed in the authoritative data store. External side effects require separate events capturing verified provider outcomes.

### 5.4. Evidence Must Not Depend on Mutable Data

If audits store only `document_id=17` and the user later edits the document, reviewers cannot tell **which version was approved**. Designs may retain:

- **Immutable snapshots** under appropriate permissions/retention.
- **Digest of canonical representation** plus reference to a protected original.
- Revision and schema/canonicalization version.
- Action metadata: actor, approver, tenant, policy, and result.

Storing only a hash after deleting source content/re-verification capability makes evidence **hard to use in disputes**; retention must match stated objectives.

## 6. Binding Intent and Presented Content: WYSIWYS

In high-risk operations, a central issue is **"What You See Is What You Sign" (WYSIWYS)** — the content the user sees and confirms must match what the system records, signs, and executes.

### 6.1. Disputes From TOCTOU Between Preview and Execution

~~~text
T0  Client views transfer v9:
    recipient=ACME, amount=10.000.000 VND.

T1  User confirms on screen.

T2  Attacker or concurrent flow edits transfer to v10:
    recipient=ATTACKER, amount=100.000.000 VND.

T3  Worker executes against current ID without checking version.

T4  Audit logs "user approved transfer" yet cannot prove
    approval was bound to the executed values.
~~~

To prevent this:

1. Create a **transaction intent** holding recipient, amount, currency, fees, effective date, and decision-affecting fields.
2. Render confirmation UI from the **server-authoritative snapshot/representation**.
3. Bind confirmation to `intent_id` + `intent_version/digest` + actor + action + expiry.
4. Apply step-up authentication or digital signature over **the exact content/canonical digest**, matching risk tier.
5. Commit/execute only if the confirmed snapshot **remains current and valid**.
6. Record version evidence and committed outcome.

### 6.2. Displayed Content Is Not Always Raw JSON Requests

Two JSON objects can be semantically identical yet differ in key order, whitespace, or Unicode escaping; currency display can depend on locale or exchange rates. Model **representation/canonicalization** explicitly:

- Fixed meaningful field set per schema version.
- Unambiguous numeric types, e.g., integer `amount_minor` and contracted `currency` codes.
- Consistent string/Unicode normalization rules.
- Explicit UTC/offset timestamps with documented display timezone semantics.
- Never omit fees, destination accounts, conditions, or nested influential fields.
- Display template version and mapping from domain intent to UI.

**Hashing `JSON.stringify` of an arbitrary object does not sign what the user saw.** Verifiers must know the exact canonicalization scheme and reproduce identical bytes.

### 6.3. Per-Transaction Challenges

Strong confirmation mechanisms can issue transaction-bound challenges:

~~~text
challenge_id
  actor / device binding
  operation_id
  tenant + resource + action
  canonical_intent_digest
  expires_at
  random challenge nonce
~~~

Challenges must be **unpredictable where needed, scoped/time-bounded, non-transferable across transactions**, and verified at commit time. A generic OTP entered after viewing a screen does not automatically prove the OTP authorized **that exact amount/recipient**, unless the protocol explicitly binds them.

### 6.4. Having a Signature Does Not Prove Who Pressed the Button

Even when signing keys belong to a user account, signatures may be generated by:

- Malware on an infected device.
- Keys stored in a service authorized to sign on behalf of users.
- Legitimate signing delegation flows.
- Weakly controlled account recovery processes.

Therefore **key custody, enrollment, signer authentication, and intent presentation** must accompany cryptographic verification.

## 7. Audit Logs: Foundation of Accountability, Not Automatic Strong Non-Repudiation

Logs describe system behavior; log quality hinges on **event provenance, completeness, tamper resistance, and chain of custody**.

### 7.1. Anti-Pattern: Self-Asserted Logs Without Commit Verification

~~~python
# INSECURE for evidentiary value.
def grant_role_bad(request):
    logger.info("approved_by=%s", request.json["approved_by"])
    database.grant_role(request.json["target"], request.json["role"])
~~~

Flaws:

- `approved_by` is self-asserted by the client, not from authoritative identity.
- Omits real principal, action, tenant, policy, or operation ID.
- No preconditions or committed-outcome verification.
- Developers/admins can edit or delete the log line in the same system.
- Approved content is unlinked from the grant event.

### 7.2. Structured Audit for Committed Events

~~~json
{
  "schema_version": 2,
  "event_id": "evt-7bd0",
  "operation_id": "op-176",
  "event_type": "member.role_granted.v2",
  "actor_ref": "tenant-A/user-17",
  "actor_type": "human",
  "tenant_ref": "tenant-A",
  "resource_ref": "tenant-A/user-42",
  "action": "member:grant_role",
  "requested_change": {
    "role": "editor"
  },
  "resource_version_before": 8,
  "resource_version_after": 9,
  "authorization_decision": "ALLOW",
  "result": "COMMITTED",
  "server_recorded_at": "2026-12-03T03:15:25Z",
  "source_service": "member-service"
}
~~~

This is an **illustrative schema**, not a universal default standard. Identifier fields may constitute personal data requiring audit access controls and retention management. If emitted **after DB commit** without an outbox/durable link, events can still vanish on process crashes.

### 7.3. Audit Completeness Is a Separate Problem

A hash-chained log only shows with relative confidence that events **present in the chain** were not silently modified. It **does not prove every event that should have been logged actually entered the chain**.

For example, a compromised service can **skip calling the audit logger** while mutating data. Mitigate via:

- Coupling audit intents/events to domain commits whenever possible.
- Inventorying all mutation paths, including batch jobs, imports, admin tools, and workers.
- Detecting gaps, lag, sequence discontinuities, and running reconciliation.
- Cross-checking DB transactions, outboxes, provider receipts, and audits.
- Defining policies for when the audit pipeline is unavailable.

### 7.4. Do Not Log Everything "Just to Avoid Missing Evidence"

Logging raw request bodies, passwords, access tokens, MFA codes, or full payment details turns audits into a **massive sensitive-data stockpile** expanding the attack surface.

Choose a **purpose-built evidence schema**: retain fields needed to verify actions, backed by protected snapshots/digests/references and precise retention.

## 8. Integrity-Protected Evidence: Hashes, Hash Chains, WORM, and Signatures

Each mechanism provides distinct protections with specific **trust assumptions**.

| Mechanism | Benefit | Limitations |
|---|---|---|
| **Cryptographic hash** | Detects byte differences when compared against a trusted digest | Anyone able to edit both file and hash can recompute it |
| **HMAC** | Verifies integrity/authenticity among parties holding the shared key | Either key holder can forge MACs; no independent non-repudiation between them |
| **Hash chain** | Binds relative ordering/immutability across records | Anyone controlling the whole chain can recompute it without independent checkpoints |
| **Merkle tree/root** | Proves record inclusion in a set with a trusted root | Root must be properly protected/published/anchored |
| **Asymmetric signature** | Verifiers with public key verify signatures made by private key | Must trust key ownership/custody and signing policies |
| **WORM/immutable storage** | Restricts modification/deletion within configured retention window | Admin/control plane and platform conditions still need review |
| **External timestamp/anchor** | Creates an independently verifiable time or state checkpoint | Must evaluate trust service, semantics, and retention |
| **Independent audit pipeline** | Prevents a service from altering its own evidence | Ingestion and completeness still need protection |

### 8.1. Illustrative Hash Chain

~~~text
Event_1 -> h1 = H(domain || seq_1 || canonical(Event_1) || h0)
Event_2 -> h2 = H(domain || seq_2 || canonical(Event_2) || h1)
Event_3 -> h3 = H(domain || seq_3 || canonical(Event_3) || h2)

Periodic checkpoint:
  (stream_id, last_sequence=3, root=h3, time)
  -> signed / stored in independently controlled evidence store
~~~

Here `H` is a suitable cryptographic hash; `domain` prevents cross-context digest misuse; `seq` must carry strict semantics. Never ship an example straight to production without canonical encoding, lost-event recovery, concurrency ordering, fork prevention, and checkpoint rotation.

### 8.2. Hash Chains Do Not Automatically Stop Over-Privileged Admins

If an admin can delete both event 3 and the checkpoint, then rewrite the chain from event 2, verifiers lack an independent reference showing history was rewritten. Thus systems may need **checkpoints signed and stored across another boundary**, immutable retention, independent replication, or publishing roots into verifiable stores.

### 8.3. WORM Alone Does Not Ensure Input Truthfulness

Writing a false event to immutable storage only protects that false event from later edits—**it never turns fiction into fact**. Verify source identity, request-to-commit mapping, and policies prior to writing; WORM addresses **post-write modification/deletion**.

### 8.4. Chain Failure and Recovery Considerations

- Duplicate or out-of-order events require explicit sequence policies.
- Checkpoint/stream rotation must preserve links to prior epochs.
- Crashes after commit but before audit append require reconciliation.
- Access to checkpoints/roots must be authorized.
- Old archives require verifiers retaining original schemas, canonicalization rules, and algorithms.
- Never publish raw PII logs merely for proof; publish roots/checkpoints instead where appropriate.

## 9. Digital Signatures, HMAC, Service Identity, and Human Identity

### 9.1. What Does an Asymmetric Signature Prove?

Under a properly used signature scheme, a verifier confirms that **a private key matching the public key produced a valid signature over specific message bytes**, subject to cryptographic and key-management assumptions.

It **does not automatically prove**:

- Only one person could use the private key.
- The key user actually saw the exact content.
- That person still held organizational signing authority.
- The key had not been stolen at signing time.
- The signature carries specific legal force.
- The system committed the business outcome.

### 9.2. HMAC / Shared Secrets Differ From Digital Signatures

Suppose server A and server B share secret `K`. B receives a payload with `HMAC_K(payload)`; B verifies the payload came from **a party holding K**, yet **B could equally compute the same MAC**. In a dispute between A and B, a MAC **cannot independently arbitrate origin**.

HMAC remains valuable for **webhook authentication, integrity, and replay control**, but should never be marketed as strong non-repudiation between parties sharing the key.

### 9.3. Service Signatures Differ From User Signatures

A backend using KMS to sign every audit record proves **the service holding that key signed the record**. If the service signs:

~~~text
actor = user-17
action = approve invoice
~~~

the server signature **does not independently prove user-17 actively signed**. Evidence about the human still hinges on pre-record authn/intent binding and backend trustworthiness.

For stronger independent user verification, user/device-bound signing keys under suitable custody can be used, alongside evaluating enrollment, recovery, delegation, and device compromise risks.

### 9.4. mTLS and TLS Are Not User Transaction Evidence

mTLS verifies workload or client certificates during a connection. TLS protects data in transit. Neither creates long-lived evidence of **the transaction content a human approved**, especially after the connection closes.

Similarly, an `Authorization: Bearer ...` header is not a user signature over the payload: anyone holding that bearer token can send requests within its scope.

### 9.5. Third-Party Evidence Requires Trust-Chain Governance

When relying on PKI/certificates or identity providers, verifiers must know:

- Who owns the key/certificate per enrollment records?
- What usage scope and validity window does the certificate carry?
- Do the chain of trust and CA policy suit the action?
- Was the key/certificate revoked or compromised, and **when**?
- What assurance backs the timestamp records?
- Can records still be verified years later after algorithm, certificate, or trust-store changes?

**Never assert that any X.509 certificate suffices for legally binding signatures.** Evidentiary and legal validity depend on dedicated processes and applicable frameworks.

## 10. Managing Keys and Identities So Evidence Cannot Be Forged

### 10.1. Signing Key Lifecycle

~~~mermaid
flowchart LR
    EN["Identity enrollment"] --> GEN["Key generation/provision"]
    GEN --> BIND["Bind key to principal + purpose"]
    BIND --> USE["Sign authorized intent/evidence"]
    USE --> ROT["Rotate/reissue"]
    ROT --> USE
    USE --> REV["Revoke/disable"]
    REV --> ARCH["Retain verification metadata"]
    ARCH --> END["Expiry/disposal per policy"]
~~~

Evidence may need verification long after a private key is retired. Separate **protecting active private keys** from **retaining public keys, certificates, policies, timestamps, and revocation-status evidence** so verifiers can validate historical records.

### 10.2. Key Custody Is the Central Constraint

| Signing Model | Stronger Proof About | What to Watch Out For |
|---|---|---|
| Server signs with service key | Event created by trusted service | Service/admin can sign on behalf of many users |
| User key on managed device | Intent signed by key bound to user/device | Malware, key enrollment, and recovery |
| Shared team key | A group held signing capability | Cannot distinguish individual team members |
| Audited KMS/HSM signing | Key usage per control-plane permissions | Who can call sign, admin grants, signer binding |
| Partner/attester signature | Data corroborated by another domain | Trust agreements, evidence scope, retention |

An HSM protects private keys from export, yet if an application can submit **any arbitrary payload** to the HSM for signing, a compromised app can still mint valid signatures. Enforce policies governing **who can sign what content in which context**.

### 10.3. Rotation and Replay

- New signatures must use only currently approved keys/algorithms.
- Verifiers may need historical key-version metadata to validate older signed artifacts.
- Upon key compromise, establish the exposure window and re-evaluation procedure for affected evidence.
- Signatures do not expire automatically when a resource mutates: **execution authorization** must check version/state/revocation.
- Yesterday's valid signature can be replayed unless bound to operation ID, nonce, expiry, and resource/context.

### 10.4. Enrollment and Account Recovery

If an attacker can register a new public key under another user without strong verification, every subsequent signature passes cryptographically **yet represents the wrong subject**. High-assurance non-repudiation therefore requires:

1. Identity established and verified at a commensurate level.
2. Keys explicitly bound to identity, device, purpose, and scope.
3. Independent checks and audits on key registration/rotation/recovery.
4. Recovery flows that never silently grant retroactive signing power over past intents.
5. Time-precise revocation/compromise enforcement and evidence.

**MFA protects only part of the chain**; it does not replace content binding, authorization, and key custody.

## 11. Timestamps and Event Ordering: "When Did It Happen?"

A dispute can center on **timing** rather than content: a manager claims their privileges were revoked prior to approval, or a payout ran after an authorization deadline.

### 11.1. Application Times Are Not Automatically Trusted Timestamps

~~~json
{
  "event_id": "evt-1102",
  "actor_ref": "user-17",
  "action": "approve",
  "claimed_at": "2026-12-03T03:15:25Z"
}
~~~

`claimed_at` could come from a client or a drifting server clock. It **does not prove** an event preceded or followed a disputed cutoff.

Distinguish:

- **Client-observed time:** purely client-supplied information.
- **Server-received time:** when a controlled service received the request, subject to server clock accuracy.
- **Database-committed time:** when the transaction was accepted per storage semantics.
- **Independent timestamp evidence:** verifiable time proof issued by an independent service/party under protocol.
- **Logical sequence/generation:** event progression within an authoritative stream, independent of global wall-clock alignment.

### 11.2. Synchronized Clocks Still Have Error Margins

NTP and sync mechanisms reduce drift yet do not automatically yield legal proof or exact global total ordering across nodes. When reasoning about ordering:

1. Record **time source and sync assumptions** for the environment.
2. Use **transaction log sequences, versions, and event sequences** at authoritative points.
3. Tie to independent checkpoints/audits where needed.
4. For stringent demands, evaluate trusted timestamping services and third-party verifiability.
5. Define handling for clock skew, leap seconds, timezones, and pre/post-commit timestamps.

**Never rely solely on client-supplied time** to decide whether a role remained active or a transaction met a deadline.

### 11.3. Valid Signature Without Knowing Signing Time

A signature can verify cryptographically years later. However, if the private key was compromised or the certificate revoked, one must know **whether the signature existed before compromise/revocation**. A self-asserted `signed_at` field is insufficient.

Long-term verification may require archiving **trusted timestamp evidence, certificate/PKI chains, point-in-time revocation status, verification policies, and algorithms**. Exact scope depends on the trust model and requirements.

### 11.4. Timestamps Do Not Replace Content or Authority

A timestamp proving a digest existed at or before time T under a trusted mechanism **does not prove** who saw, understood, or held authority to approve that digest. It is one link in the evidence bundle.

## 12. Audit Integrity and Chain of Custody in Investigations

**Chain of custody** is the record of who collected, accessed, transferred, copied, transformed, or verified evidence, following steps enabling reviewers to tell whether evidence was altered.

### 12.1. Illustrative Chain of Custody

~~~mermaid
flowchart TD
    APP["Event source + authorized commit"] --> OUT["Durable outbox"]
    OUT --> COL["Authenticated audit collector"]
    COL --> STORE["Protected append-only evidence store"]
    STORE --> CP["Signed checkpoint / integrity root"]
    CP --> ARCH["Independent archival boundary"]
    STORE --> EXP["Controlled evidence export"]
    ARCH --> VER["Independent verifier"]
    EXP --> VER
    VER --> REPORT["Verification report + chain of custody"]
~~~

Boundaries to answer:

- Who can **emit events**, and for which actions/resources?
- Who can **edit/delete audit sources** or disable emission?
- Who administers **retention/WORM** on the evidence store?
- Are exports logged, hashed, and protected?
- Who can **sign checkpoints** or alter trust keys?
- Does the verifier depend entirely on the very administrator under suspicion?

### 12.2. Permission Model

| Role | Needed Permissions | Permissions Not Granted by Default |
|---|---|---|
| Domain service | Emit schema-valid evidence events | Delete/edit audit history |
| Audit collector | Append + validate source identity | Modify business data |
| Evidence retention admin | Configure policies via approved workflow | Create/edit emitted events |
| Audit investigator | Scoped read/export per case | Delete logs or reissue signing keys |
| KMS signer | Sign checkpoints per policy | Arbitrarily sign off-purpose messages |
| Security auditor | Verify signatures/chains/custody | Read all plaintext PII unnecessarily |

**"Append-only" is meaningful only within a specific privilege boundary.** If one operator can delete buckets, disable retention, rotate keys, and rewrite audits, insider investigations require a more independent retention boundary.

### 12.3. Protecting Evidence Exports

An export workflow:

1. Verify investigator permissions and case scope.
2. Select event range, checkpoints, and related metadata.
3. Export in a **schema-versioned format**, preserving ordering or ordering proofs.
4. Compute export artifact digest; log creator, timestamp, reason, and recipient.
5. Verify signatures/chains at export time; record any errors too.
6. Transfer via secure channel and restrict copy access.
7. Never mutate original records during redaction; if producing a redacted copy, preserve provenance links and mark redacted parts.

**A screenshot of a log dashboard** may aid triage, yet is far weaker than **an export carrying integrity verification and custody metadata** in serious disputes.

### 12.4. Preserving Evidence After Incidents

When admin audit tampering is suspected, avoid:

- Running "repair" scripts that discard anomalous records before imaging evidence.
- Deleting error logs dismissed as "spam".
- Overwriting original checkpoints with a new root and declaring the chain valid.
- Using suspected compromised admin credentials to re-sign past records.

Runbooks should prioritize **protected snapshots, anomalous state extraction, key usage history, and independent-source verification**.

### 12.5. Completeness Is Hard to Prove Absolutely

A pipeline may record events cleanly while a legacy mutation path skips emission. For strong accountability, audits evaluate **coverage** via:

- Inventorying sensitive actions and real mutation paths.
- Reconciling DB revisions/transaction logs against committed audit events.
- Alerting on sequence gaps, sudden event drops, and outbox lag.
- Controlling direct DB writes and break-glass access.
- Evidence of logging config or audit policy changes.

Inspecting hash chains alone **cannot detect events never emitted** without an independent reconciliation source.

## 13. Relationship Between Non-Repudiation, Authorization, and Separation of Duties

### 13.1. Proving Who Did It Does Not Make It Authorized

A user may produce a valid digital signature requesting `super_admin` for themselves. If policy forbids self-grants, the action must still be denied regardless of cryptographic signature validity.

**Non-repudiation protects action verifiability; authorization governs whether the action is allowed.** They complement rather than replace each other.

### 13.2. Two-Person Approval and Separation of Duties

For a sensitive change:

~~~text
Requestor: user-A
Reviewer:  user-B
Executor:  service-C

Request v4:
  target = tenant-A/key-policy-7
  action = grant-decrypt
  scope = reports-only
  expires = ...

Evidence:
  user-A requested exact v4
  user-B approved exact v4
  service-C committed exact authorized v4
~~~

Conditions:

- Each actor/role is resolved from authoritative identity/policy.
- Requestor and approver are distinct when separation of duties applies.
- Approvals bind to exact **revision/action/scope/expiry**.
- Executors commit only while required approvals remain valid.
- Audits separate request, approval, and execution.

If employee A can **impersonate or alter user-B** in logs, separation of duties exists only on paper.

### 13.3. Delegation and Acting-on-Behalf-Of

An assistant may legitimately act for a director, or a service may execute requests for an end user. Evidence must accurately reflect **the representation chain**:

~~~text
End-user principal : user-17
Delegated actor    : assistant-5
Service identity   : approval-service
Delegation grant   : delegate-882
Action             : invoice:approve
Resource           : tenant-A/invoice-31
Decision           : COMMITTED
~~~

Never record `actor=user-17` as if the user clicked personally when assistant-5 acted under delegation. In disputes, this distinction matters deeply.

### 13.4. Impersonation and Customer Support

Admins may use "impersonate user" mode for troubleshooting. If audits log only the impersonated user **without the real operator**, the system manufactures misleading evidence.

Separate:

- `effective_subject`: identity the business action represents.
- `initiating_actor`: human or workload initiating the operation.
- `delegation_or_impersonation_context`: grant, reason, ticket, expiration.
- `execution_service`: executing workload.

High-security support actions may require customer approval and notifications per policy.

### 13.5. Break-Glass and Emergency Access

During emergencies, never disable logging "to move fast". Designs require:

- Recorded reason, ticket, principal, and scope.
- Time-bounded and scoped emergency credentials/permissions.
- Auditing shipped to an isolated domain where possible.
- Post-incident review even for permitted operations.
- Preventing operators from editing/deleting their own break-glass logs.

Emergency procedures still require **accountability commensurate with elevated privilege**.

## 14. Multi-Tenant Accountability: Avoid Leaking Data While Creating Evidence

In SaaS, audit events carry `tenant_id`, actors, resource IDs, and sensitive metadata. Protect both **scope accuracy** and **audit read permissions**.

### 14.1. Tenant ID in Request Body Is Never Authoritative

~~~python
# INSECURE: client self-asserts scope and actor.
audit.write({
    "tenant": request.json["tenant_id"],
    "actor": request.json["actor_id"],
    "action": "delete_customer",
})
~~~

These fields must come from **verified principals and authoritative resource ownership/grants**. Requests may supply `target_id`, yet before recording "user A deleted B", verify target permission and actual mutation outcome.

### 14.2. Audit Readers Also Require Authorization

A tenant A admin generally must not view:

- Audit events carrying tenant B emails, accounts, or documents.
- Internal service signatures/approvals belonging to other organizations.
- Support staff PII beyond strict necessity.
- Secrets/credentials embedded in evidence metadata.

Shared evidence stores require **tenant-aware access control**, action/resource scoping, and dedicated policies for cross-tenant investigations.

### 14.3. Shared Audit Streams and Integrity

A cross-tenant hash chain helps platform-wide integrity, yet exporting tenant A alone raises issues:

- Publishing the raw chain leaks tenant B events/metadata.
- Truncating the chain leaves verifiers needing inclusion proofs without B's contents.
- Consider per-tenant chains, Merkle inclusion proofs, or isolated checkpoints.

Pick structures matching **verification goals, access rights, and metadata-leakage risks**, not storage cost alone.

### 14.4. Pseudonyms and Evidentiary Data

A stable `actor_ref` allows linking activity across months even without names. Pseudonymization and hashing **do not automatically make data anonymous**.

Controls:

- Minimize identifying details in events while preserving verifiability.
- Keep actor-identity mappings in a separate store with strict permissions and retention.
- Separate investigator permissions from product-user permissions.
- Restrict log visibility by tenant and action.
- Support privacy-request workflows alongside evidence preservation under assessed obligations.

## 15. Retention, Privacy, and Long-Term Reliability

### 15.1. Keeping More Evidence Is Not Automatically Better

Retaining every request body, token, IP, device, response, and personal record indefinitely creates a **high-risk target**, whereas investigators usually need only classified fields.

Retention decisions must weigh:

| Factor | Question |
|---|---|
| Business purpose | Why is the evidence needed? |
| Dispute window | Over what timeframe might disputes arise? |
| Data classification | Do events hold PII, financial data, security metadata, or secrets? |
| Legal/contractual | Which retention/deletion mandates were confirmed by responsible owners? |
| Verification | After keys/certificates expire, can historical records still be verified? |
| Access | Who can view during retention, and who approves exports? |
| Incident response | Can scoped evidence be preserved under hold when needed? |
| Deletion | Upon expiry, how are records deleted, archived, or separated from metadata? |

**Never treat 7 or 10 years as a universal legal default.** Actual retention must reflect business purpose and applicable requirements.

### 15.2. Long-Term Signature Verification

A long-lived evidence bundle may need:

- Signed data or canonical snapshot.
- Signatures and algorithm identifiers.
- Public keys/certificates and trust chains.
- Signing-time metadata or timestamp proofs.
- Revocation/status info matching the trust model.
- Policy/schema/canonicalization versions.
- Proof the storage system remained unaltered.

When algorithms weaken over time, **renew evidence via newer cryptographic mechanisms, timestamps/checkpoints, or archival policies**. Renewal must never erase original evidence or falsify original provenance.

### 15.3. Controlled Redaction

When sharing bundles with investigators, sensitive unrelated fields like bank numbers may need masking. Distinguish:

- **Original evidence:** protected raw source accessible only to authorized roles.
- **Redacted disclosure copy:** masked shared copy explicitly marking hidden regions.
- **Integrity proof:** hashes/signatures or provenance links to originals proving reported portions remained unchanged.

Never claim "the redacted copy retains the exact original byte signature" if masking altered bytes. Use an appropriate disclosure proof protocol or custody attestation.

### 15.4. Data Deletion vs. Evidence Preservation

User deletion requests can conflict with retaining audit events for security/disputes. Designs should support:

- Separating **primary business data** from **evidentiary records**.
- Minimizing audit detail, isolating identity mappings, and bounding lifetimes.
- Evaluating deletion-request rules within applicable scopes.
- Avoiding blanket claims that all logs can be deleted instantly or kept forever.
- Recording authorized retention/deletion decisions.

Solutions balance **accountability and data minimization**, never letting one become an unbounded excuse against the other.

### 15.5. How Should Systems Handle Evidence Store Failures?

No single behavior fits every event:

- **Low-risk operations:** bounded queues or async audits under explicit risk acceptance.
- **High-risk approvals/grants/payments:** may require **durable audit intent/outbox prior to returning COMMITTED**, or blocking/deferring when mandatory evidence cannot persist.
- **Emergency operations:** protected local spools or secondary channels per runbook, never dropping all traces.

Allowing admin grants while the audit pipeline is down to "backfill later" without durable records destroys accountability. Conversely, crashing the entire site because a non-critical log dashboard lags is disproportionate. **Failure policies must follow consequences.**

## 16. Case Study 1: Disputed Payment Approval

### 16.1. Context

**Helios Pay** serves tenants **Aster** and **Boreal**. Employees create payment intents, managers approve amounts above thresholds, and workers dispatch to a payment provider. Following a disputed transaction, a manager insists they **approved only 5 million**, while the system transferred **50 million**.

**Initial design:**

~~~text
POST /payment-intents/{id}/approve
  if session.isAuthenticated:
     database.setApproved(id, true)
     logger.info("approved_by=" + session.userId)
     queue.send({payment_id:id})

Payment worker:
  p = database.load(payment_id)
  provider.charge(p.amount, p.recipient)
~~~

Weaknesses:

1. Sessions may be stale or hijacked; no per-transaction step-up auth.
2. No `payment:approve` authorization checks across tenant, amount, owner, and SoD.
3. Approval not bound to **amount, recipient, currency, and revision**.
4. Worker executes latest mutable state instead of the approved snapshot.
5. Application logs can be altered by admins and omit committed results.
6. Retries can double-charge on timeouts/redeliveries.
7. No evidence of what the user actually saw.
8. No record of executor, delegation rights, or emergency overrides.

### 16.2. Target Design

~~~mermaid
sequenceDiagram
    participant U as Approver
    participant API as Payments API
    participant ID as Identity/Policy
    participant DB as Intent DB + outbox
    participant W as Payment worker
    participant P as Provider
    participant AUD as Protected evidence store
    U->>API: Load canonical intent v12
    API->>ID: Actor permissions, amount tier, SoD
    ID-->>API: Authorized policy context
    API-->>U: Show recipient, amount, currency, fee, version
    U->>API: Transaction-bound step-up/confirmation v12
    API->>DB: CAS approve exact v12 + durable evidence outbox
    DB-->>API: Commit result + operation ID
    DB->>W: Durable payment intent event
    W->>DB: Check approved revision + idempotency
    W->>P: Charge using provider idempotency key
    P-->>W: Provider receipt/reference
    W->>DB: Reconcile result
    DB->>AUD: Event stream + checkpoint
    API-->>U: Receipt with operation/reference
~~~

Requirements:

- Approver identity and amount/tenant permissions are verified.
- Confirmation binds to **the canonical intent snapshot**, not merely intent ID.
- Approval verifies version and SoD at commit time.
- Audits record **attempt/decision/commit/provider outcome** under an operation ID.
- Provider outcomes and internal state use idempotency/reconciliation.
- Verification data/certificates/metadata persist through the retention window.

### 16.3. Evidence Available During Disputes

A bundle may contain:

| Evidence | What It Proves | Limitations |
|---|---|---|
| Intent v12 snapshot + digest | Exact bound content | Still requires proof snapshot rendered accurately |
| Login/session authn record | Account/device authentication assurance | Does not guarantee owner pressed approve |
| Step-up confirmation on intent digest | Fresh confirmation tied to specific transaction | Strength depends on challenge/channel |
| Approval state CAS/DB commit | System accepted exact revision | Does not rule out client-side UI malware |
| Signed audit checkpoint | Logs protected against post-write tampering | Does not guarantee original event truthfulness |
| Provider receipt/reference | Which intent provider processed | Does not show who approved it |
| Key enrollment/rotation/compromise history | Key/signature trustworthiness at the time | Depends on assumptions and independent sources |

No single log line answers every question. **Strength comes from a consistent evidence chain** ruling out plausible attack paths.

### 16.4. When Amount Mutates After Approval

~~~text
T0  Intent v12 amount=5.000.000 VND
T1  Approver confirms digest(v12)
T2  Another workflow edits amount -> v13 amount=50.000.000
T3  Worker attempts executing approval(v12) against intent(v13)
T4  Conditional check fails -> no charge
T5  Create new approval request for v13 if business permits
~~~

Rejecting execution at T4 preserves **approval integrity**. Storing only `approver` and `approved=true` leaves disputes murky even when logs are signed.

## 17. Case Study 2: Production Configuration Changes and Provenance

### 17.1. Context

A DevOps team deploys a production release. An IAM change grants sensitive data read access to a new service. After an incident, developers state they **never approved the running policy**, only an earlier draft.

Evidence flow to construct:

~~~text
Change request / ticket
  -> reviewed diff/policy snapshot
  -> CI build / artifact digest
  -> approval identity + scope + revision
  -> deployment job identity
  -> committed environment/config version
  -> immutable audit/checkpoint
  -> post-deploy verification
~~~

### 17.2. Provenance Is More Than "Who Clicked Deploy"

Details to bind:

- Source commit/revision and review status.
- Build artifact digest and appropriate pipeline provenance.
- Deployment environment/cluster/tenant.
- Security-relevant config diffs, especially IAM and data access.
- Approver and separation of duties.
- Time windows, approval expiry, or change windows.
- Executing service identity, pipeline version, and rollout outcome.
- Post-deploy runtime effective policy, not merely proposed files.

A signature on a **build artifact** does not prove who approved **deploying that artifact to production**. A pull request approval does not automatically authorize production deployment across environments.

### 17.3. Proportionate Evidence Tiers

| Action | Suggested Evidence |
|---|---|
| Deploying insensitive UI tweak | Build/commit trace and deployment audit |
| Changing secret store permissions | Diff/approval binding, actor–resource, post-commit effective IAM |
| Break-glass policy edit | Emergency reason, scoped identity, protected audit, post-review |
| Changing signing-key policy | Dual control where required, key policy version, independent audit |
| Rollback | Target digest/revision, actor, cause, post-rollback verification |

### 17.4. Ways Evidence Gets Corrupted

- Pipelines accept user-supplied `approved_by` parameters.
- Build artifacts change post-approval via mutable tags.
- CI signs artifacts using keys any developer can invoke.
- Deploy scripts pull branch HEAD instead of the reviewed commit.
- Audits live in an account deploy admins can wipe.
- Runtime policies get hand-edited post-deploy without emitting events.

Solutions require **content-addressed artifacts, scoped CI credentials, protected approval records, drift detection, auditing in appropriate trust domains**, and verifying final execution paths.

## 18. Design Pseudocode: Producing and Verifying Evidence Bundles

Goal: produce **tamper-evident internal evidence** for a critical role change. A service can sign checkpoints/events to verify internal provenance; **service signatures must never be misrepresented as personal user signatures**.

### 18.1. Separating Command DTOs From Authoritative Context

~~~python
# PSEUDOCODE: illustrative interfaces, not a production library.
def request_sensitive_role_grant(http_request):
    actor = identity.authenticate(http_request)
    if actor is None:
        return response(401)

    dto = parse_role_grant_request(http_request.body)
    tenant = policy.resolve_authorized_tenant(actor, dto.target_tenant)
    target = repository.get_user_scoped(
        tenant_id=tenant.id,
        user_id=dto.target_user_id,
    )
    if target is None:
        return response(404)

    # Permissions, SoD, auth assurance, and content-bound approval.
    policy.require(
        actor=actor,
        action="member:grant_role",
        resource=target,
        requested_role=dto.role,
        approval_reference=dto.approval_ref,
    )

    canonical_intent = canonicalize_grant_v2(
        operation="member:grant_role",
        tenant_id=tenant.id,
        target_user_id=target.id,
        new_role=dto.role,
        target_version=dto.expected_version,
        approval_reference=dto.approval_ref,
    )
    intent_digest = crypto.digest_with_domain(
        "ROLE-GRANT-INTENT-V2",
        canonical_intent,
    )

    with repository.transaction() as tx:
        affected = tx.grant_role_if_version_and_policy_state(
            tenant_id=tenant.id,
            target_id=target.id,
            expected_version=dto.expected_version,
            new_role=dto.role,
        )
        if affected != 1:
            raise StaleOrForbiddenState()

        operation_id = tx.new_operation_id()
        tx.insert_audit_outbox_event(
            schema="member.role_granted.v2",
            operation_id=operation_id,
            actor_ref=actor.authoritative_id,
            tenant_ref=tenant.id,
            resource_ref=target.id,
            intent_digest=intent_digest,
            approval_ref=dto.approval_ref,
            result="COMMITTED",
        )

    return response(200, {"operation_id": operation_id})
~~~

**Explicit limitations:** `crypto.digest_with_domain`, `tx.grant_role_if_version_and_policy_state`, and services above are simulated interfaces. The snippet omits full transaction isolation, audit delivery, approval lifecycles, and exhaustive exception handling. Real systems must verify **approvals remain valid at commit time**; if policies change concurrently, enforce locking, versioning, or capabilities.

### 18.2. Audit Collector and Signing Boundary

~~~python
# PSEUDOCODE for an audit service with dedicated signing privileges.
def append_protected_evidence(outbox_event, collector_identity):
    require_authenticated_service(collector_identity, "audit-outbox-relay")
    validate_event_schema_and_source_scope(outbox_event)

    stream = evidence_store.resolve_stream(outbox_event.tenant_ref)
    with evidence_store.atomic_append_scope(stream) as append:
        if append.already_has_event(outbox_event.event_id):
            return append.existing_receipt(outbox_event.event_id)

        prev = append.latest_checkpoint_hash()
        seq = append.next_sequence()
        canonical = canonicalize_evidence_v2(outbox_event, seq, prev)
        digest = crypto.digest_with_domain("AUDIT-EVENT-V2", canonical)
        append.store_immutable_event(
            event=outbox_event,
            seq=seq,
            previous_hash=prev,
            digest=digest,
        )

    # Sign/anchor checkpoints per policy batch/cadence.
    checkpoint = evidence_store.checkpoint_when_due(stream)
    if checkpoint is not None:
        signature = kms_signer.sign_with_scoped_key(
            purpose="audit-checkpoint",
            payload=canonicalize_checkpoint_v2(checkpoint),
        )
        independent_archive.store(checkpoint, signature)

    return evidence_store.receipt_for(outbox_event.event_id)
~~~

Real implementations must handle **concurrent writers, sequence transactions, duplicate events, crashes between append/sign/anchor, and completeness checks**. Writing `atomic_append_scope` in pseudocode does not make cross-system calls atomic; real recovery and reconciliation are required.

### 18.3. Verifiers Do More Than Check Signatures

~~~python
# PSEUDOCODE independent verifier, not a real signing library.
def verify_evidence_bundle(bundle, trust_policy):
    assert bundle.schema_version in trust_policy.supported_versions
    assert verify_canonical_structure(bundle)
    assert verify_event_hashes_and_sequence(bundle)

    for checkpoint in bundle.checkpoints:
        key = trust_policy.resolve_trusted_verification_key(
            checkpoint.signer_ref,
            checkpoint.key_version,
            checkpoint.claimed_time,
        )
        assert asymmetric_signature_verify(
            public_key=key,
            message=canonicalize_checkpoint_v2(checkpoint),
            signature=checkpoint.signature,
        )
        assert checkpoint_is_anchored_as_required(checkpoint, trust_policy)

    assert verify_inclusion_and_consistency(bundle)
    assert verify_timestamp_evidence_when_required(bundle, trust_policy)
    return {
        "cryptographic_checks": "PASS",
        "origin_assertions_checked": True,
        "scope_of_claim": "audit service checkpoint integrity only",
        "remaining_questions": [
            "Was the original event truthful and complete?",
            "Was the human account or signer compromised?",
            "Was the approved content actually shown to the user?",
        ],
    }
~~~

**Signature verification passing yields conclusions strictly within the defined trust policy.** A well-designed verifier explicitly reports **what remains unproven**, never conflating cryptographic passes with settling all disputes.

### 18.4. Do Not Roll Your Own Cryptographic Primitives

In production, use vetted signature libraries, KMS/HSMs, and canonical serialization. Never hand-roll RSA padding, ECDSA nonces, EdDSA implementations, signature verification, or ad-hoc canonical formats.

Crypto architecture review questions:

- Which scheme/algorithm/version is used, and is domain separation enforced?
- Are all meaningful fields covered by the signature?
- Can untrusted inputs influence key selection?
- Does the verifier prevent algorithm confusion and key substitution?
- Could canonicalization mismatches cause signing and verification over differing bytes?
- Which trustworthy evidence anchors survive if a service or key is compromised?

## 19. Typical Failures and Fail-Secure Handling

### 19.1. Losing the Audit Pipeline After Mutation Commits

If a DB write succeeds and the subsequent audit network call fails, a critical action may **lack durable evidence**. Use outboxes/durable audit records or, for strict tiers, **block commits unless minimal evidence metadata persists** atomically or via equivalent guarantees.

### 19.2. "Re-Signing" Historical Audits After Bug Fixes

When incorrect logs are discovered, never silently overwrite old events and re-sign as if no error occurred. **Preserve originals, append correction/superseding events, record reasons, and link versions**, unless authorized retention/erasure policies require otherwise.

### 19.3. Backend Signing for Every User With a Service Key

When a service signs an event containing `actor=user-X`, evidence proves **the service made that assertion**. If independent proof of user-X's confirmation is needed, use appropriate user/device custody or strong transaction confirmation rather than renaming a field `user_signature`.

### 19.4. Key Compromise

A cryptographically valid signature created after key compromise may come from an attacker. Procedures:

1. Suspend/revoke key usage per runbook.
2. Record suspected compromise timestamp and scope.
3. Identify potentially affected evidence/operations.
4. Cross-check independent sources: prior checkpoints, provider receipts, IAM logs.
5. Rotate keys and retain historical verification metadata.
6. Never declare all prior signatures invalid or valid without evidence.

### 19.5. User Denies Action Due to Shared Account

Shared accounts undermine attributing actions to individuals. High-consequence operations require **individual accounts, appropriate MFA/step-up, zero shared credentials**, and explicit delegation auditing where proxies are permitted.

### 19.6. UI Content Altered Before Confirmation

If the user saw "5 million" while canonical intent signed "50 million", logs and signatures may look intact yet **fail to capture real intent**. Bind presentation, transaction details, revisions, and confirmation channels/devices commensurate with risk. Client-side malware remains a documented residual risk.

### 19.7. Timestamp or Clock Drift

Never silently overwrite original timestamps claiming them as real time. Emit discrepancy/correction events, retain time sources and logical ordering, and use trusted timestamps/independent anchors when required.

### 19.8. Worker Replay or Duplicate Execution

Audits may show one "approved" record while workers executed twice due to queue retries. Enforce **idempotency, version/conditional state checks, provider reconciliation, and intent-vs-outcome separation**; non-repudiation alone does not prevent duplicate side effects.

### 19.9. Insider Admin Deletes Logs

If admins can delete the evidence store, logs cannot protect themselves. Enforce append-only rights, retention locks, independent checkpoints, separation between audit admins and data admins, and test actual platform deletion behavior.

### 19.10. Equating HTTP 200 With Recipient Acknowledgement

HTTP 200 proves only that a server responded, not that a specific human recipient read or signed acceptance. For **non-repudiation of receipt**, enforce dedicated acknowledgement protocols, endpoint identities, signed receipts/transaction binding, and an appropriate dispute model.

### 19.11. Treating IP, Email Address, or User-Agent as Absolute Identity

These are **supporting signals** subject to sharing, spoofing, or rotation. An IP or email in logs never conclusively identifies a physical individual.

### 19.12. Concluding "No Log Means It Never Happened"

Absence of evidence is not evidence of absence when audit coverage/availability is unproven. Ingestion gaps, disabled policies, cron bypasses, or lost outboxes omit valid events. Check **completeness and independent sources** before concluding.

### 19.13. Over-Logging Sensitive Data

Dumping OTPs, private keys, secrets, raw PII, and payloads turns accountability tooling into a **data breach vector**. Design minimal evidence schemas; keep sensitive snapshots in separately authorized stores referenced via digests/refs.

### 19.14. Retaining Only Current Service Public Keys When Independent Verification Is Required

Post-rotation, losing older verification keys/certificates or metadata prevents verifying historical signatures. Retain verification bundles per retention/trust requirements—never keep retired private keys indiscriminately.

### 19.15. Confusing Internal Evidence With Legal Validity

Strong cryptography and solid audits **do not automatically confer desired legal signature validity or evidentiary weight across jurisdictions**. Legal teams must specify applicable **signature classes, identity proofing, preservation, timestamping, and certification requirements**.

## 20. Testable Security Invariants

These requirements guide design and testing, **not a claim any system already satisfies them**.

| ID | Security Invariant | Expected Evidence |
|---|---|---|
| AC-01 | Sensitive actions have explicit actor/action/resource/tenant/result | Audit event schemas and integration tests |
| AC-02 | Actor is never taken directly from client-asserted fields | Authentication + request spoofing tests |
| AC-03 | Request/approval/commit/outcome evidence are separated | Operation IDs, state transitions, and result tests |
| AC-04 | Critical evidence binds to exact intent/content revision | Transaction-bound approval/TOCTOU tests |
| AC-05 | Authentication context meets defined risk tier | Step-up/expiry/assurance tests |
| AC-06 | Authorization and SoD check independently of signatures | Self-grant, wrong-role/tenant tests |
| AC-07 | User signatures, service signatures, and HMACs are accurately labeled | Evidence schemas and verifier review |
| AC-08 | Keys/certificates bind strictly to signer, purpose, and scope | Enrollment/key-binding tests |
| AC-09 | Signing keys/permissions cannot be used outside policy | Effective KMS/HSM grants and misuse tests |
| AC-10 | Evidence enforces integrity with explicit canonicalization/version | Tamper/reorder/algorithm tests |
| AC-11 | Evidence chains maintain checkpoints/trust anchors per threat model | Hash chain + external verification tests |
| AC-12 | One audit admin cannot unilaterally edit/delete all tracks in high tiers | Role/retention/separation tests |
| AC-13 | Audit completeness reconciles against domain commits | Outbox/reconciliation/gap-detection tests |
| AC-14 | On audit failures, high-risk actions do not lose mandatory evidence | Crash/fault-injection no-unlogged-commit tests |
| AC-15 | Timestamps/sequences preserve provenance and valid semantics | Clock-skew/order/timestamp tests |
| AC-16 | Replay/challenge reuse cannot apply approvals to different intents | Nonce/idempotency/version tests |
| AC-17 | Role/tenant/approval revocations take effect per contract | Stale job/revocation tests |
| AC-18 | Delegation, impersonation, and worker identities remain distinct | Acting-on-behalf-of tests |
| AC-19 | Audit readers view only granted tenants/scopes | Cross-tenant BOLA/disclosure tests |
| AC-20 | Evidence stores hold no unnecessary secrets/PII | Data-minimization/redaction tests |
| AC-21 | Retention, custody, export, and deletion follow defined purpose | Lifecycle/access/retention tests |
| AC-22 | Signatures/evidence remain verifiable post-rotation over retention | Long-term verification/archival tests |
| AC-23 | Key compromise incidents have runbooks preserving originals | Incident/rotation/revocation exercises |
| AC-24 | Evidence never equates a valid signature with human certainty | Verification reports and residual-risk reviews |
| AC-25 | External outcomes match intent via receipts/reconciliation | Payment/provider callback/idempotency tests |
| AC-26 | Exports and corrections never silently overwrite originals | Chain-of-custody/correction tests |
| AC-27 | Bulk/import/admin/break-glass paths honor audit policy | Mutation surface/inventory tests |
| AC-28 | Assurance tiers follow consequences, never applied blindly | Risk-based ADRs and stakeholder approvals |

### 20.1. Acceptance Thresholds per Proportionate Tier

For each action, design teams should document:

~~~text
Action: approve high-value payout
Risk tier: High (per internal policy, not automatic legal status)
Attacker capabilities: user/session takeover, dishonest admin, worker replay
Claim needed: account-bound, content-specific approval at v12 + committed outcome
Controls:
  - independent reviewer policy / SoD
  - step-up or signer mechanism bound to canonical intent
  - version CAS at execution
  - durable audit outbox
  - protected checkpoint and custody
  - provider idempotency + receipt reconciliation
Evidence retention: defined per approved policy/contract
Residual uncertainty: device takeover, compromised keys, input presentation
Owners: payment/security/evidence teams
~~~

**Having many controls does not automatically confer "high assurance."** Assurance depends on the real evidence chain and trust assumptions, not counting enabled features.

## 21. Non-Repudiation and Accountability Test Matrix

### 21.1. Identity, Authorization, and Transaction Binding

| Test | Scenario | Expected Result |
|---|---|---|
| T01 | Valid user approves exact v7 content | Evidence binds right actor, resource, intent digest, and outcome |
| T02 | Client supplies `actor_id=CEO` in body | Audit uses authoritative actor, ignores input |
| T03 | Actor lacks approve role yet holds valid signature | Action denied; signature does not override authz |
| T04 | Creator attempts self-approve when SoD requires two people | Denied with accurate attempt audit |
| T05 | Tenant A approves B's resource via guessable ID/version | No commit and no B metadata leaked |
| T06 | User confirms intent v7, content mutates to v8 | v7 approval rejected for executing v8 |
| T07 | UI renders 5M, canonical payload differs at 50M | Test catches mismatch, blocks false confirmation |
| T08 | Same challenge reused on different operation | Rejected via binding/expiry |
| T09 | Transaction step-up expired | Requires re-authentication per risk policy |
| T10 | Approver role revoked before execution | Enforces revocation/delegation policy |
| T11 | Support admin impersonation | Audit records initiating actor and effective subject separately |
| T12 | Worker emits self-asserted event claiming user approval | Never treated as user signature without valid provenance |

### 21.2. Signatures, Keys, and Canonicalization

| Test | Scenario | Expected Result |
|---|---|---|
| T13 | Valid signature over canonical payload | Verifier passes within key trust policy |
| T14 | Modify one byte of signed content | Signature verification fails |
| T15 | Alter `amount_minor` while keeping signature | Signature/digest mismatch |
| T16 | Swap signature between tenants A and B | Domain/scope binding or policy rejects |
| T17 | Swap algorithm ID/key reference to unexpected value | No algorithm confusion or key substitution |
| T18 | Shared HMAC key reported as independent user signature | Review/verifier distinguishes evidence type |
| T19 | Server signs event stating `actor=user-1` | Report avoids claiming user-1 directly used a private key |
| T20 | Post-key-rotation verification of prior bundles | Historical verification succeeds within retention |
| T21 | Key revoked/compromised after signing time | Evaluated against timestamps/trust policy, not blindly |
| T22 | Account recovery enrolls new public key | Requires proper enrollment, audit, and permissions |
| T23 | Signing key usable outside intended purpose | IAM/KMS policy test detects and blocks |
| T24 | Unicode, timezone, or numeric format deviates from canonical scheme | Deterministic bytes/rules prevent mis-signing |

### 21.3. Audit Integrity, Completeness, and Custody

| Test | Scenario | Expected Result |
|---|---|---|
| T25 | Domain transaction commits | Corresponding durable audit/outbox exists per contract |
| T26 | DB transaction rolls back | No fabricated `COMMITTED` event |
| T27 | Crash after DB commit before network audit delivery | Outbox replay prevents evidence loss |
| T28 | Audit collector receives duplicate event | Idempotent append, no duplicate fake outcomes |
| T29 | Edit one field in archived log | Chain/signature/retention test detects or blocks |
| T30 | Delete event mid-stream | Sequence/checkpoint/reconciliation detects gap |
| T31 | Admin tries deleting independent checkpoint | Permissions/immutability block per threat model |
| T32 | Admin rewrites whole chain and swaps root | Independently anchored root detects inconsistency |
| T33 | Service disables audit producer then edits DB | Coverage/reconciliation test catches missing event |
| T34 | Export evidence then redact without metadata | Custody/export policy catches inconsistency |
| T35 | Investigator exports tenant A | Never leaks out-of-scope raw audits for B |
| T36 | Valid checkpoint signature over fabricated origin event | Clearly reports crypto pass does not prove truthfulness |

### 21.4. Timing, Failures, and Lifecycle

| Test | Scenario | Expected Result |
|---|---|---|
| T37 | Client supplies past timestamp | Never treated as trusted server/independent time |
| T38 | One node clock skews by minutes | Logical ordering/time provenance and alerts function |
| T39 | Evidence requires independent timestamp during service outage | Fails per assurance contract rather than faking timestamps |
| T40 | Audit store down during admin role grant | No unlogged commit if policy mandates durable evidence |
| T41 | Log queue fills during low-risk actions | Follows defined bounded/backpressure policy |
| T42 | Signing service times out | Rejects incomplete/broken signature evidence |
| T43 | HMAC/key secret rotated | Webhook/audit verification uses versioned keys, never trust-all |
| T44 | Tenant deleted while permitted audit retention persists | Data minimization/deletion workflow executes properly |
| T45 | Long-term evidence after canonical schema change | Older versions remain decodable/verifiable by suitable verifiers |
| T46 | Exported artifact loses verification metadata | Verification checks flag incomplete bundle |
| T47 | Key compromise discovered late | Runbook preserves original sources and reclassifies trust |
| T48 | External provider times out after processing | Reconciliation separates intent/commit/provider outcome |

### 21.5. Multi-Tenant, Workers, and Edge Cases

| Test | Scenario | Expected Result |
|---|---|---|
| T49 | Support operator impersonates user and edits data | Audit captures both operator and effective user |
| T50 | Worker A emits queue event asserting `tenant_id=B` | Consumer validates source scope, rejects wrong tenant |
| T51 | Old-version approval replayed after revocation | No execution; stale attempt audited |
| T52 | Two concurrent approvers exceed/race quorum | Accurate approval count evidence, no double counting |
| T53 | DevOps deploys mutable tag instead of approved digest | Provenance check rejects or catches drift |
| T54 | Break-glass action during audit pipeline outage | Uses controlled emergency evidence path per policy |
| T55 | Another user signs via shared team account | Never claimed as individual proof when shared |
| T56 | Recipient returns HTTP 200 without signed ack | Never claimed as recipient non-repudiation |

**This is a test plan, not executed test results.** For financial operations, signing keys, revocations, WORM deletions, or certificate compromises, use synthetic data, test keys, and authorized sandboxes only. Never trigger real transfers or destroy production evidence for tests.

### 21.6. Pseudocode Test for Version-Bound Approval

~~~python
# TEST PSEUDOCODE, not executed code.
intent = fixture.payment_intent(
    tenant="A",
    version=7,
    amount_minor=5_000_000,
    recipient="merchant-1",
)

preview = service.render_confirmation(
    actor=fixture.approver("A"),
    intent_id=intent.id,
)
assert preview.version == 7
assert preview.amount_minor == 5_000_000

confirmation = fixture.confirm_exact_intent(preview)
fixture.authorized_concurrent_mutation(
    intent_id=intent.id,
    amount_minor=50_000_000,
    new_version=8,
)

result = service.execute_approved_intent(confirmation)
assert result.is_stale_or_reapproval_required
assert no_provider_charge_for_changed_intent()
assert audit_contains_correct_attempt_and_rejection()
~~~

Tests must verify **DB state, payment provider sandbox, outbox, audit, and receipt**; an HTTP error status alone is insufficient if a charge already occurred.

### 21.7. Pseudocode Test for Audit Integrity

~~~python
original = fixture.protected_evidence_stream()
assert verifier.verify(original).cryptographic_checks == "PASS"

modified = fixture.copy_stream(original)
modified.events[3].result = "COMMITTED"  # Original event was DENIED.
assert verifier.verify(modified).cryptographic_checks == "FAIL"

# Independently test missing events, not just checksums.
incomplete = fixture.remove_event_from_copy(original, sequence=4)
assert verifier.detect_sequence_gap_or_inclusion_failure(incomplete)
~~~

Never assume this test covers an insider empowered to **recompute chains, delete checkpoints, and edit storage metadata**. Test against real threat-model attacker capabilities, especially authorization separation and independent anchoring.

## 22. Practice Exercise: Proportionate Evidence for a Permission-Management SaaS

### 22.1. Problem Statement

An account-management SaaS has two tenants, **Orchid** and **Maple**. Each has users and roles `viewer`, `editor`, `admin`. Orchid also supports warehouse connections and exporting customer records to partners.

Functions:

~~~text
1. User changes theme.
2. Editor renames a dashboard.
3. Admin grants admin role to another user.
4. Tenant owner enables bulk customer data export to a new vendor.
5. Operator uses break-glass to edit production policy.
6. Finance approver approves a large payout.
7. Worker sends webhook to provider and gets a response.
~~~

**Initial design:**

- Endpoints check only `session.isLoggedIn` and write free-text logs.
- `actor_id` comes from the request body to "ease impersonation".
- One `audit_log` table lives in the same DB where product admins have UPDATE/DELETE.
- One shared KMS service key signs all logs and all "user signatures".
- Logs keep only `resource_id`, omitting revisions or content snapshots.
- When sending webhooks, workers skip checking approved tenant/registrations.
- Provider returning `HTTP 200` is reported as "partner read and agreed".
- When audit fails, all endpoints proceed with no durable fallback.
- Team proposes keeping all raw bodies, auth headers, and user IPs forever for "non-repudiation".

### 22.2. Tasks

1. Assign **reference evidence levels A/B/C/D** to each action; justify not selecting the highest tier everywhere.
2. Sketch data flows from **principal/intent/approval/commit/outbox/evidence store/verifier** for granting the admin role.
3. Propose a proportionate **evidence schema** for role grants and data exports.
4. Identify **at least eight attack paths or flaws** in the initial design.
5. Distinguish evidence of **user consent**, **service execution**, and **partner receipt**.
6. Propose how to manage user identity, delegation, break-glass, and separation of duties.
7. Design log protection against DB admins while bounding audit reader scope and retention.
8. Propose an `actor–action–resource–revision–intent digest–expiry` binding scheme for payment approvals.
9. Write **eight negative tests, two fault-injection tests, and one long-term verification test**.
10. Document **residual risks**: compromised user devices, key compromise, audit omissions, and unverified legal constraints.

### 22.3. Suggested Assurance Levels

| Action | Reference Level | Evidence |
|---|---|---|
| Change theme | A | Authenticated account, preference changed, basic audit |
| Rename dashboard | A/B | Object version, actor, old/new value or digest, commit |
| Grant admin role | C | Strong confirmation/SoD per policy, target role/scope, protected audit |
| Bulk PII export to new vendor | C | Recipient account, scope, approval, data contract, outcome |
| Break-glass production IAM edit | C, potentially higher per threat model | Real actor, reason/ticket, diff, checkpoint, and independent review |
| Approve high-value payment | C/D per specific requirements | Transaction-bound approval, stronger signing/timestamp where needed |
| Provider webhook | Depends on event | Service identity, event ID, payload digest, protocol-based provider response/receipt |

This is neither legal advice nor a universal mandate; it equips teams to **propose and defend choices** in design reviews.

### 22.4. Risks to Highlight

- Self-asserted `actor_id` lets callers impersonate others.
- Shared KMS service key proves **service signing**, not human signing.
- Audits in the same DB with UPDATE/DELETE are vulnerable to insider alteration.
- Missing revision/digest lets approvals bind to mutated content.
- Session-only login ignores per-transaction assurance.
- Shared team credentials break individual attribution.
- Mis-scoped webhooks leak data to unapproved recipients.
- HTTP 200 does not prove a human recipient agreed.
- Audit outages leave critical actions un-evidenced.
- Indefinite raw credential/PII logging creates privacy exposure.
- Missing completeness checks between DB commits and audits.
- Signatures can be replayed if not bound to nonce/intent/expiry.

### 22.5. Minimal Evidence Schema for Role Grants

~~~json
{
  "schema": "role.grant.evidence.v1",
  "operation_ref": "op-19",
  "actor_ref": "Orchid/user-7",
  "actor_type": "human",
  "tenant_ref": "Orchid",
  "target_ref": "Orchid/user-9",
  "requested_action": "member:grant_role",
  "new_role": "admin",
  "target_version_before": 4,
  "target_version_after": 5,
  "approval_ref": "approval-92",
  "authorization_policy_ref": "member-policy-v8",
  "intent_digest": "DIGEST_OF_CANONICAL_GRANT",
  "result": "COMMITTED",
  "operation_time_ref": "server-event-time",
  "evidence_checkpoint_ref": "checkpoint-32"
}
~~~

**Note:** `DIGEST_OF_CANONICAL_GRANT` and references are illustrative placeholders in sample data, not real hashes/signatures. Implementations need defined algorithms, canonicalization versions, verification metadata, and protected source content.

### 22.6. Suggested Tests

| Scenario | Pass Criterion |
|---|---|
| User body claims tenant owner | Real actor comes from verified identity, not body |
| Lacking role yet holding valid signature | Authorization denies |
| Approved v2, resource already at v3 | No role grant / stale approval rejected |
| DB admin edits audit record | Tamper detection catches or storage policy denies |
| Audit collector fails during admin grant | Mandatory durable evidence not lost |
| Shared HMAC held by sender and receiver | Report does not treat as independent personal signature |
| Queue webhook replayed | No duplicate effect beyond contract |
| Orchid evidence export | Zero Maple audits exposed |
| KMS signer disabled | Fails per policy, never trust-all |
| Post-certificate-rotation verification | Verifier succeeds using historical metadata |
| Provider returns 200 only | Never claims recipient read/consented |

### 22.7. Solution Evaluation Criteria

Strong solutions explicitly state **what a verifier can assert, from which sources, under what assumptions, and which uncertainties remain**. Adding `signed=true` to JSON or logging "user clicked approve" proves none of those claims.

## 23. Architecture, Implementation, and Operations Review Workflow

### 23.1. Before Writing Code

1. **List disputable actions:** payments, role grants, PII exports, contract signings, releases, break-glass.
2. **Define claims to prove:** origin, confirmed content, receipt, timing, or execution outcome.
3. **Describe attacker capabilities:** dishonest users, session theft, insider admins, service compromise, key theft.
4. **Select proportionate assurance tiers** matching impact, retention duration, and independent verification needs.
5. **Map trust boundaries** across identity, UI, policy, domain, audit, KMS, archive, and verifier.
6. **Design evidence schemas** capturing actor, action, resource, tenant, intent revision, result, and provenance.
7. **Select integrity mechanisms:** log protection, append-only, signatures, checkpoints, independent timestamps as required.
8. **Segregate privileges** among signers, domain admins, log admins, investigators, and retention control.
9. **Specify custody and privacy:** required metadata, visibility, retention, export/redaction workflows.
10. **Define failure contracts** when audit/KMS/timestamp/proxy or external providers go down.

### 23.2. Code and API Review

| Review Point | Red Flags to Inspect |
|---|---|
| Actor source | Taking actor from request body/headers instead of trusted identity? |
| Request/commit separation | Logging success prior to commit? |
| Audit durability | Window where DB commits yet event is non-durable? |
| Version binding | Are approvals bound to content revision/digest, tenant, resource, purpose? |
| Signature scope | User key or service key? Does verifier state the right claim type? |
| Canonicalization | Are signed bytes defined, versioned, and consistently reproducible? |
| Key custody | Can anyone call sign without approval or outside purpose? |
| Admin/impersonation | Are initiating actor and effective subject logged separately? |
| Redaction | Are plaintext secrets or raw authorization tokens logged? |
| Error/fallback | Does audit/key failure fail-open on high-risk actions? |
| Long-term verification | Are key/cert/timestamp/revocation metadata retained for the full horizon? |
| Coverage | Do batch, worker, maintenance, and admin paths share identical audit obligations? |

### 23.3. CI/CD and Integration Testing

Release gates can include:

- Unit tests for canonicalization, digests, schemas, and event versions.
- Integration tests across domain transactions + outbox + audit collector.
- Negative authn/authz/SoD and transaction-binding tests.
- Key signing permission and verification tests with test keys.
- Tamper, sequence-gap, and checkpoint-anchor tests.
- Fault injection post-commit, pre-audit publish, and during KMS failures.
- Revocation, account recovery, impersonation, and delegated approval workflows.
- Evidence export, retention, and tenant-isolation tests.
- Verification survival tests after key rotation and migrations.

**A full PKI is unnecessary for every unit test.** However, actions requiring high-assurance evidence need integration tests validating real boundaries and effective signing policies.

### 23.4. Operations and Monitoring

Useful signals:

- Mismatches between committed mutations and durable audit/outbox events.
- Audit ingestion lag, missing sequences, retries, and dead-letter growth.
- Changes to retention locks, WORM policies, key grants, or signing-key versions.
- Anomalous break-glass or impersonation usage.
- Unexpected signing rates or verification failures.
- Timestamp/clock-sync failures.
- Evidence exports from sensitive scopes.
- Spikes in disputed actions or stale approvals.

**Alert on defined anomalies rather than presuming every complaint is fraud.** Review evidence in context rather than making unsupported inferences about individuals from single log lines.

### 23.5. Dispute Response Runbook

1. Record the dispute claim, operation/reference, and authorized investigation scope.
2. Preserve originals, checkpoints, key usage logs, and provider receipts per retention/incident policy.
3. Verify **identity provenance, delegated actors, and enrollment/key history**.
4. Reconstruct the approved canonical intent/content snapshot.
5. Verify signatures/hash chains, timestamps, and audit consistency.
6. Reconcile DB commits, outbox, workers/jobs, and provider outcomes.
7. Assess token/session/device compromise, role revocations, and clock skew.
8. Report clearly **what is proven, what remains unproven, and confidence levels**.
9. Maintain chain of custody when exporting/sharing bundles.
10. Remediate, adjust permissions/keys/logging, and capture preventive lessons.

### 23.6. Sample Architecture Decision Record (ADR)

~~~text
Decision:
  Admin-level role grants use strong transaction confirmation;
  preference updates use basic audit.

Claim:
  Prove the system received and committed the exact role grant intent
  under a verified actor with independent policy-compliant approval.

Threat model:
  Account takeover, stale approvals, DB admin audit tampering,
  service key misuse, cross-tenant crossing.

Controls:
  Authn + threshold step-up; object/resource policy; SoD;
  intent digest + version; atomic commit/outbox; protected audit;
  scoped key IAM and periodic independent checkpoints.

Evidence:
  Actor, effective subject, tenant, target, intent/version,
  authorization decision, committed result, checkpoint ref.

Retention:
  Per specific policy/contract approved by data/security owners.

Failure behavior:
  Mandatory audit non-durable -> never COMMITTED.
  Signer unavailable -> deferred/denied per assurance contract.

Residual risk:
  Device compromise, pre-audit service code compromise,
  key compromise, and differences between technical and legal confirmation.

Validation:
  Negative tests, fault injection, independent verifier,
  key rotation, and evidence export/custody drills.
~~~

### 23.7. Pre-Production Acceptance Criteria

Require system owners to **demonstrate with evidence**, not merely say "we have logging":

- Critical actions exhibit complete intent/commit/result chains in tests.
- No mutation path bypasses mandatory auditing.
- `approved_by`, actor, or tenant cannot be spoofed via request bodies.
- Evidence preserves integrity under stated attacker capabilities.
- Keys/identities have explicit scopes and lifecycles.
- Authorized investigators can independently verify as required.
- Privacy and retention are enforced rather than ignored.
- Runbooks handle key, audit, and time-service failures.

## 24. Final Checklist: Proportionate Non-Repudiation

- [ ] Identified actions genuinely requiring high non-repudiation assurance.
- [ ] Explicitly stated claims to prove: origin, intent, receipt, timing, or outcome.
- [ ] Assurance tiers reflect risk rather than digitally signing every click.
- [ ] Threat model covers users, account takeover, insider admins, services, and key compromise.
- [ ] Distinguished authentication, authorization, integrity, accountability, and non-repudiation.
- [ ] Actors come from trustworthy identity sources, never self-asserted client fields.
- [ ] Tenant/resource/action scoping enforced; initiated, effective, and delegated actors separated.
- [ ] For critical approvals, displayed content binds to canonical intent/digest/version.
- [ ] Version/state checked at commit time to prevent WYSIWYS/TOCTOU mismatches.
- [ ] Step-up authentication or user signing matches selected risk tier.
- [ ] OTP, TLS, bearer tokens, or HMACs are not treated as independent user signatures without matching protocols.
- [ ] Service-created signatures distinguished from user-key signatures.
- [ ] Key enrollment, custody, recovery, rotation, revocation, and compromise managed.
- [ ] No hardcoded private keys or unconstrained KMS signing for arbitrary payloads by workers.
- [ ] Canonicalization, domain separation, algorithms, and schema versions documented.
- [ ] Signatures/digests verify exact bytes alongside expected signer and purpose.
- [ ] Evidence captures actor, action, resource, tenant, intent, decision, committed result, and required operation references.
- [ ] "Attempt", "approved", "committed", and "provider executed" events never collapsed into one fake result.
- [ ] Critical audit events durably coupled to business commits (outbox or equivalent).
- [ ] Audit completeness/gaps verified alongside hashes of recorded events.
- [ ] Evidence logs protected against editing/deletion per stated attacker capabilities.
- [ ] Where required, checkpoints/hash roots stored or signed in an independent domain.
- [ ] Event-emitting services cannot edit/delete full audit history.
- [ ] Timestamp sources, error margins, and logical ordering understood.
- [ ] Long-term evidence preserves key/certificate/revocation/timestamp verification metadata.
- [ ] Events store minimal needed proof without logging raw tokens, private keys, or OTPs.
- [ ] Audit readers/exports authorized by tenant and case scope.
- [ ] Retention, deletion, redaction, and chain-of-custody workflows defined.
- [ ] Audit/KMS/timestamp outages never silently downgrade mandatory evidence actions.
- [ ] Tests cover actor spoofing, authorization failures, stale approvals, replays, tampered events, missing events, and insider admins.
- [ ] Tests cover outbox crash/retry, provider outcomes, worker idempotency, and key rotation.
- [ ] Drills test evidence bundle verification post-migration and audit export.
- [ ] Residual risks documented; legal validity not claimed until applicable requirements verified.
- [ ] ADR/design review, owners, build/config, test evidence, and dispute response plan in place.

**Conclusion:** **Proportionate non-repudiation** is not "turning on logging", "adding signatures", or "keeping everything forever". It is the capability to produce a **trustworthy, verifiable chain of evidence** showing **which human or service formed a specific intent, over which content and version, under what authority, and what outcome actually occurred**. Evidence strength rests on identity verification, authorization, keys, presentation, integrity, time, custody, and event completeness. By tailoring assurance to risk, protecting audits from insiders, minimizing stored data, and documenting evidentiary limits, systems achieve **Accountability** without excessive complexity, cost, or data-exposure surface.
