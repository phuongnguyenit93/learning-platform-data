# Approval Evidence in IAM and the Joiner–Mover–Leaver Lifecycle

## Learning Objectives

After this lesson, learners will be able to:

1. Explain what **approval evidence** is in IAM access approval workflows and distinguish it from **request**, **decision**, **grant**, **provisioning response**, **effective access**, and **audit log**.
2. Identify required evidence regarding **the approver, approval authority, approved content, timestamp, context, policy version, SoD checks, conditions, and decision validity**.
3. Design an **approval evidence envelope** linking events from access request to decision and execution outcome, with correlation IDs and immutable request snapshots.
4. Understand capabilities and limits of **hashes, digital signatures, HMACs, append-only logs, timestamps, key protection, and evidence chains** in detecting tampering or forgery.
5. Handle evidence from **portals, APIs, tickets, emails, chat, delegated approvals, multi-stage approvals, auto-approvals, and break-glass** without treating every signal as a valid decision.
6. Evaluate **whether an approval remains valid** when request content is edited, permission sources change, approvers lose authority, or beneficiaries undergo Mover/Leaver.
7. Connect approval evidence with **IdP/SSO, SCIM, RBAC/ABAC, PAM, JIT, access reviews**, and target application verification mechanisms.
8. Design auditing, retention, data protection, reconciliation, and incident-response processes ensuring traceability of granted or revoked access.

## 1. What Is Approval Evidence?

In **Identity and Access Management (IAM)**, **approval** is a decision by an authorized actor or policy engine on an access request—such as **Approve, Reject, Request more information**, or a conditional decision.

**Approval evidence** is a sufficiently trustworthy dataset and trail to answer: **who or what mechanism decided, under what authority were they allowed to decide, what exact content was decided on, when, with what outcome and conditions, and how was that decision used by the system?**

For example: Lan requests `invoice.approve` in Branch A for 7 days. Her manager confirms need, the application owner consents, and IGA runs SoD checks. Adequate evidence must show:

- The request actually targeted **Lan, the right account, and the right tenant**.
- The exact entitlement is `invoice.approve`, scoped solely to Branch A, valid at most 7 days.
- The approvers authenticated via an appropriate session or mechanism.
- The manager and application owner held **corresponding authority at approval time**.
- The decision bound to the exact **request version**, not a different draft.
- Policies and SoD results were recorded under the applied version.
- Decision timestamp and status are unambiguous: `APPROVED`, `REJECTED`, or `CONDITIONALLY_APPROVED`.
- Post-approval, connectors and target systems hold **separate evidence** of granted/enforced access.

**Key Point:** writing "Approved by manager" in a ticket does not guarantee complete evidence. Verify **which manager, whether they held authority, how they authenticated, whether content changed since review, and whether the decision remained valid at provisioning time**.

### 1.1. Distinguishing Evidence Layers

| Layer | Question | Example evidence |
|---|---|---|
| **Request evidence** | Who requested what, for whom, why, within what scope? | Request snapshot + request ID |
| **Eligibility evidence** | Is the beneficiary eligible? | HR/contractor state, project assignment |
| **Approval evidence** | Who or which policy approved that exact content? | Actor, authority, approval outcome, version |
| **Policy evidence** | Which rules governed allow/deny? | Policy ID/version, SoD/risk outcome |
| **Provisioning evidence** | Were grant/remove commands sent and applied at target? | Connector operation, target response |
| **Readback evidence** | Does target hold the exact approved role/group/scope? | GET target User/Group/role |
| **Runtime authorization evidence** | Is actual access permitted/denied properly? | PEP/PDP decision, app evaluation |
| **Revocation evidence** | Was access blocked on expiry, Mover, or Leaver? | Grant removal, token/session handling, readback |

Never close a case labeled `GRANTED_VERIFIED` solely because **approval evidence** is complete. Those are distinct events from separate data sources.

### 1.2. Approval Evidence Must Link to the Cause of Provisioning

An approval record may live separately from where accounts/groups are stored. To investigate, link:

```text
IAM/HR Source
  → Access request v3
  → Eligibility & SoD checks
  → Manager decision
  → Application owner decision
  → Final approval decision
  → Provisioning job / SCIM request
  → Target User/Group/role
  → Effective authorization
  → Expiry / Mover / Leaver revoke
  → Evidence review
```

Each layer may emit separate events, yet must share **request ID, grant ID, correlation ID, target ID, and policy version** as appropriate.

## 2. Investigation Questions Evidence Must Answer

When an audit asks: "Why did Binh have customer-data export access last month?", a traceable IAM system must answer:

1. **Who received the access?** Which identity ID and account ID? Right tenant/legal entity?
2. **Who submitted the request?** Did requester differ from beneficiary? Were they permitted to request on behalf?
3. **Which permission was requested?** Role/permission/group/entitlement ID and target app mapping?
4. **What scope and duration?** Resource, action, `validFrom`/`validUntil`, reason/ticket?
5. **Who approved?** Approver's identity/account, authentication method, and authority snapshot?
6. **Did the approver hold authority?** Owner role, manager/sponsor, delegation, delegation bounds?
7. **Were SoD and risk checked?** Results, rules, policy version, and exceptions?
8. **Which request revision was approved?** Does content version/hash match what was provisioned?
9. **Did approval precede provisioning?** Timeline and event sequence?
10. **Was it cancelled, superseded, or expired?** Final status at provisioning time?
11. **Was access provisioned accurately?** Target readback and effective access?
12. **Was it revoked when eligibility ended?** Mover/Leaver/expiry, app sessions/tokens, and audit?

A log line saying only `requestId=123 status=approved` cannot answer all these questions.

## 3. Principles for Governing Approval Evidence

Evidence holds value when satisfying these properties together:

- **Binding:** links the decision to exact request snapshot, beneficiary, entitlement, and tenant.
- **Authenticity:** identifies the actor/service creating the decision and verifies origin.
- **Authority:** actor/policy held authority over that entitlement at the relevant timestamp.
- **Integrity:** unauthorized alteration is prevented or detectable.
- **Temporal correctness:** stores timestamps, versions, validity periods, and processing order.
- **Completeness:** captures all mandatory steps, including rejected, cancelled, and exception paths.
- **Traceability:** links to grant/revoke actions and target evidence.
- **Data minimization (privacy):** avoids storing excess PII, credentials, or tokens.
- **Audit retrievability:** retrievable under retention rules with RBAC/SoD and integrity controls.
- **Verifiability:** auditors can independently verify key assertions.

No single field or technology like hashing or timestamps alone guarantees all properties.

### 3.1. Do Not Equate Integrity with Truthfulness

Suppose a compromised service account logs a "Manager approved" event. If hashed right after writing, the hash can **prove content has not changed since hashing**, yet **does not prove the manager actually approved**.

Integrity must pair with **approver authentication, decision API authorization, key protection, trusted time sources, and independent controls**.

### 3.2. Approval Evidence Is Not Automatically a Legal Electronic Signature

Clicking `Approve` in an authenticated IdP session can serve as internal operational evidence. It **does not automatically equal a legally binding digital signature or absolute non-repudiation**. Legal weight depends on regulations, contracts, authentication methods, processes, and source provability.

Never claim every internal approval is "non-repudiable" simply because the system logs the approver's email or computes SHA-256.

## 4. Architecture for Collecting Approval Evidence

An IAM process can be divided into logical components:

```mermaid
flowchart TD
    HR["HRIS / Contractor Source"]
    REQ["Access Request Portal / API"]
    IGA["IAM / IGA Policy Engine"]
    AUTH["IdP / Session / MFA"]
    OWN["Manager / App Owner / Data Owner"]
    POL["SoD / Risk / Approval Policy"]
    EVD["Evidence Store / Audit Ledger"]
    CON["Provisioning Connector"]
    TAR["Target: Directory / SCIM / App"]
    RUN["App Authorization / PEP"]
    REC["Reconciliation / Auditor"]

    HR --> IGA
    REQ --> IGA
    AUTH --> REQ
    IGA --> POL
    POL --> OWN
    OWN -->|"Decision event"| IGA
    IGA -->|"Versioned evidence"| EVD
    IGA -->|"Approved + revalidated"| CON
    CON --> TAR
    TAR --> RUN
    CON -->|"Result + readback"| EVD
    RUN -->|"Authorization outcome"| EVD
    REC --> EVD
    REC --> TAR
```

In this model:

- **Access portal** collects user requests and decisions.
- **IdP** supplies requester/approver authentication; does not automatically prove authority over all data.
- **IAM/IGA** picks policies, verifies authority, and manages workflows and versioning.
- **Owners** make decisions within their scope of authority.
- **Evidence store** persists events bound to snapshots and required metadata.
- **Connector/target** provides independent provisioning trails.
- **Reconciliation** reads actual state rather than trusting request intent alone.

Evidence may be distributed across ticketing, IGA, IdP, SIEM, directories, or SaaS. Know the **system of record for each evidence type**, correlation keys, and trust boundaries.

## 5. Immutable Request Snapshots: Exactly What Was Approved?

**Approved content** must be locked into an immutable version or verifiable snapshot at decision time.

### 5.1. Attributes That Must Bind to Decisions

| Group | Attributes |
|---|---|
| Request | `requestId`, `requestVersion`, `requestType` |
| Subject | `requesterIdentityId`, `beneficiaryIdentityId`, `targetAccountId` |
| Target | `applicationId`, `targetTenantId`, `entitlementId` |
| Scope | `resourceScope`, `action`, `permissionMapping` |
| Time | `validFrom`, `validUntil`, `requestSubmittedAt` |
| Business | `businessJustification`, `ticketOrProjectRef` |
| Policy | `approvalPolicyId`, `approvalPolicyVersion`, `riskClass` |
| Source | `sourceLifecycleVersion`, `catalogVersion` |
| Content | `requestSnapshotHash` or immutable snapshot ID |
| Lifecycle | `requestState` at approval, `decisionSequence` |

An approval bound only to `requestId` **without version/snapshot** can be reused if the user alters request content later.

### 5.2. Example: Permission Altered Post-Approval

```text
Request AR-4401 v1:
    Beneficiary: Lan
    Entitlement: ReportReader
    Scope: PROJECT-A
    ValidUntil: Dec 15
    Owner approval: Approved v1

Later creates AR-4401 v2:
    Beneficiary: Lan
    Entitlement: ReportExporter
    Scope: ALL_PROJECTS
    ValidUntil: Dec 31
```

You cannot use the v1 approval to provision v2. That is a form of **approval replay / scope escalation** if content is unbound.

Proper process:

1. Persist v1 immutably with decisions and timestamps.
2. Create new v2, marking v1 decisions inapplicable to v2 fulfillment.
3. Re-run eligibility, SoD, risk, and approval routing.
4. Provision only when **all mandatory decisions match v2** and remain valid.

### 5.3. Canonical Snapshots and Hashes

To compare content, generate a fingerprint by canonicalizing a defined set of fields and hashing:

```text
requestFingerprint =
    SHA256(canonicalEncode({
        requestId,
        requestVersion,
        beneficiaryIdentityId,
        targetAccountId,
        targetTenantId,
        entitlementId,
        resourceScope,
        validFrom,
        validUntil,
        policyVersion
    }))
```

This is pseudocode. **`CanonicalEncode`** must be strictly defined:

- Key ordering independent of serialization quirks.
- Consistent Unicode and string normalization.
- Distinguishing numbers vs. strings, Booleans vs. null.
- Timestamps normalized to a consistent format.
- Whether arrays are ordered defined by semantics.
- Every field affecting provisioning included in the fingerprint.

Hashing an arbitrary JSON string can differ solely on key order and **is insufficient** to verify equivalent request content. Hashing also **does not authenticate who approved**; it merely detects alterations to the hashed payload.

## 6. Approval Evidence Envelope: Structure of an Evidence Record

An internal data pattern can wrap a decision alongside the request and required references:

```json
{
  "evidenceId": "APR-EVD-2026-4801",
  "eventType": "ACCESS_APPROVAL_DECIDED",
  "request": {
    "requestId": "AR-4401",
    "requestVersion": 3,
    "immutableSnapshotId": "REQ-SNAPSHOT-4401-V3",
    "snapshotDigest": "sha256:<illustrative-digest>",
    "beneficiaryIdentityId": "IDN-2048",
    "targetApplicationId": "PROJECT_ANALYTICS",
    "targetTenantId": "corp-vn",
    "entitlementId": "ENT-REPORT-READER",
    "resourceScope": {
      "projectIds": ["PROJECT-A"]
    },
    "validFrom": "2026-12-01T02:00:00Z",
    "validUntil": "2026-12-15T02:00:00Z"
  },
  "decision": {
    "decisionId": "DEC-8091",
    "decision": "APPROVED",
    "decisionStage": "DATA_OWNER",
    "decidedAt": "2026-12-01T01:45:00Z",
    "conditions": [
      "Project A only",
      "Read-only"
    ]
  },
  "actor": {
    "approverIdentityId": "IDN-OWNER-120",
    "authenticatedAccountId": "IDP-U-120",
    "authenticationContextReference": "AUTHN-EVD-991",
    "authorityType": "PROJECT_DATA_OWNER",
    "authoritySnapshotId": "AUTHORITY-120-V7",
    "delegationReference": null
  },
  "checks": {
    "policyId": "project-analytics-approval",
    "policyVersion": "4.2",
    "eligibilityResult": "PASS",
    "sodResult": "PASS",
    "riskDecision": "STANDARD"
  },
  "trace": {
    "correlationId": "IGA-FLOW-7712",
    "eventSequence": 14,
    "capturedAt": "2026-12-01T01:45:01Z"
  }
}
```

This is an **illustrative schema**, not a standard SCIM, SAML, OIDC, JSON Web Signature, or vendor IGA format. `snapshotDigest` in the example is a placeholder, **not a valid digest usable for verification**.

### 6.1. IDs That Must Not Be Confused

- `requestId` identifies the entire business request.
- `requestVersion` indicates the content revision.
- `decisionId` identifies one specific decision.
- `evidenceId` identifies the evidence record.
- `correlationId` links systems/jobs together.
- `targetAccountId` and `targetEntitlementId` specify where the grant applies.
- `approverIdentityId` identifies the decision maker, not the beneficiary.
- `sourceEventId` and `sourceLifecycleVersion` help block replays of stale HR events.

One request may have **multiple decisions**, each with its own evidence. Never overwrite a single `approvedBy` field and lose trails of earlier stages.

### 6.2. Conditions Attached to Approvals

An approval may state:

- Approved for the right entitlement, yet only for 7 days.
- Approved for read, not export.
- Approved for Project A, not Project B.
- Approved provided MFA step-up and owner review occur.
- Conditionally approved pending completion of a certification/control.

If the system models `CONDITIONALLY_APPROVED`, explicitly model **which conditions are mandatory** and verify them before provisioning. Never convert every conditional approval into `APPROVED` while ignoring unmet obligations.

## 7. Authenticating the Approver

An `approverIdentityId` evidence field is trustworthy only if the system knows the actor was authenticated and the decision genuinely came from that actor or a validly authorized system.

### 7.1. Portal and IdP Sessions

When an approver clicks `Approve` in the portal:

1. Portal verifies a valid login session/token.
2. Actor is resolved via a stable identity/account ID.
3. Portal verifies the actor holds permission to decide this request/stage.
4. Step-up authentication checks run if policy mandates.
5. Decision binds to the request snapshot and emits an immutable event.
6. Recorded timestamp comes from a trusted server clock.
7. Evidence references the authentication event/session context where suitable **without storing tokens or secrets**.

An email address displayed in the UI **does not itself prove the mailbox owner actively approved**; authenticate through system controls.

### 7.2. MFA and Step-Up

For high privileges such as `iam.role.assign`, `cloud.admin`, or `secrets.read`, organizations may require the approver to have completed strong MFA sufficiently close to decision time.

Evidence may record:

```json
{
  "approverIdentityId": "IDN-OWNER-120",
  "authentication": {
    "issuer": "CORPORATE_IDP",
    "assuranceLevel": "STRONG_MFA",
    "authTime": "2026-12-01T01:42:00Z",
    "stepUpPolicyVersion": "approval-mfa-v2"
  }
}
```

Never place OTPs, passkey private keys, WebAuthn secrets, access tokens, or recovery codes in evidence. Store **references to authentication events** and trusted assurance metadata sufficient for auditing.

### 7.3. MFA Does Not Replace Authority

Someone authenticated via passkey does not automatically become a data owner. **Authentication assurance** answers confidence in who acted; **approval authority** answers whether that person is authorized to approve that specific request.

Both checks are separate and both must PASS per policy.

## 8. Evidence of Approval Authority

Strong approval evidence stores not only **who approved**, but proves **why they were permitted to approve**.

### 8.1. Common Sources of Authority

| Approver type | Confirmation source | Boundaries to check |
|---|---|---|
| **Line manager** | HR manager relationship | Do they manage the beneficiary and cover this access type? |
| **Project sponsor** | Project/contractor management | Is the project still active and sponsor valid? |
| **Application owner** | Application ownership catalog | Authorized to approve this application's entitlements? |
| **Data owner** | Data governance catalog | Authorized to approve this classification/scope? |
| **Security reviewer** | Security policy/approval role | Authorized to approve risk exceptions? |
| **PAM approver** | Privileged access policy | Permitted to grant elevated roles in tenant/time window? |
| **Delegated approver** | Delegation registry | Delegated which scope, timeframe, and rights? |
| **Policy engine** | Versioned auto-approval rule | Valid rule covering exact request? |

Someone being a manager today **does not prove they were the manager at a historical approval timestamp**. Evidence should therefore capture an **authority snapshot** or allow reconstructing authority state from saved events/versions.

### 8.2. Approver Changes Roles After Deciding

If a data owner approves at 09:00 and undergoes Mover at 11:00, the approval is not necessarily retroactively voided solely because the owner left that role. Evaluate:

- Was authority valid **at decision time**?
- What expiry/revocation and conditions does the decision carry?
- Does policy mandate pre-provisioning revalidation?
- Has access already been granted, and does the ownership change warrant re-review?

**Never infer past authority from current state**, yet do not reuse stale approvals indefinitely when policy demands re-evaluation.

### 8.3. Self-Approval and Conflicts of Interest

Sensitive access generally requires blocking requesters from **self-approving for themselves**, directly or indirectly via delegated roles. Evidence must support checking:

- `requesterIdentityId`.
- `beneficiaryIdentityId`.
- `approverIdentityId`.
- Manager/sponsor relationships.
- SoD policies and exception decisions.
- Who approved any exception.

Compare beyond email alone, since one identity may hold multiple accounts or aliases.

## 9. Evidence for Delegated Approvals

Approvers may temporarily delegate decisions while on leave or transitioning duties. Evidence must record **both the actual decision maker and the delegation basis**.

Example:

```json
{
  "decisionId": "DEC-9012",
  "actualApproverIdentityId": "IDN-DELEGATE-201",
  "authorityOriginIdentityId": "IDN-OWNER-120",
  "delegation": {
    "delegationId": "DEL-221",
    "scope": {
      "applicationIds": ["PROJECT_ANALYTICS"],
      "maxRiskClass": "MODERATE"
    },
    "validFrom": "2026-12-01T00:00:00Z",
    "validUntil": "2026-12-05T00:00:00Z",
    "delegationVersion": 3
  },
  "decision": "APPROVED",
  "decidedAt": "2026-12-02T03:10:00Z"
}
```

Verify:

1. Original authority genuinely held delegation rights under policy.
2. Delegate was authenticated.
3. Decision timestamp fell within the delegation window.
4. Entitlement, tenant, risk, and scope matched delegated bounds.
5. No self-approval/SoD conflict existed.
6. Delegation was not revoked or superseded prior to decision.
7. Evidence links delegation ID/version to the specific approval.

**Delegates do not automatically inherit broader rights than the original owner.** A delegation covering data-reading roles cannot approve `SuperAdmin`.

## 10. Evidence for Multi-Stage Approval and Quorum

Requests may require multiple approval levels: manager confirms need, data owner confirms data rights, Security reviews risk.

### 10.1. Storing Per-Stage Decisions

```text
Request AR-4401 v3
  Stage 1: MANAGER
    Decision DEC-100: APPROVED
    Actor: MANAGER-IDN
    Evidence: APR-EVD-100

  Stage 2: DATA_OWNER
    Decision DEC-101: APPROVED
    Actor: OWNER-IDN
    Evidence: APR-EVD-101

  Stage 3: SECURITY
    Decision DEC-102: APPROVED_WITH_CONDITIONS
    Actor: SECURITY-IDN
    Conditions: MFA + TTL <= 7 days
    Evidence: APR-EVD-102

Final decision:
  APPROVED only after all mandatory stages and
  mandatory conditions are satisfied.
```

Systems may apply **all-of**, **any-of**, **quorum**, or sequential rules. Record the **decision combining policy**, rather than storing three standalone `APPROVED` rows and guessing.

### 10.2. Independence Among Approving Parties

If policy requires two independent approvers, two differently named accounts fail if both belong to the same identity or are controlled by one service principal.

Verify by **identity**, delegation links, risk policy, and Separation of Duties where needed.

### 10.3. When One Stage Rejects

If manager approves, data owner rejects, and Security has not decided, the overall request **must not provision** unless a valid new policy exception applies. Evidence must retain both the rejection and appropriate rationale.

Never erase rejection trails merely because a later resubmitted request was approved.

### 10.4. Multi-Entitlement Bundles

A request might include both read and export roles. If only read is approved, evidence must capture **per-line-item decisions** or clearly bounded snapshots. Never use one item's approval to grant the entire bundle.

## 11. Auto-Approval: Evidence of Automated Decisions

Not every approval comes from a human clicking a button. **Auto-approval** is valid when policy is pre-approved and conditions are met for appropriately scoped low-risk access.

Example: an active user assigned to Project A requests read access to Project A documents for 7 days, with no SoD conflict and scope strictly A.

Evidence must show:

- Which system/service principal executed the decision?
- Which policy granted auto-approval, its version, and its owner?
- From which sources and timestamps were evaluation attributes fetched?
- Outcome of every mandatory eligibility/risk/SoD guard?
- Which request snapshot was evaluated?
- Were duration, scope, tenant, and resource bounded?
- Was the decision later marked superseded by new events?
- Who approved the auto-approval **policy itself** and when?

Condensed event example:

```json
{
  "eventType": "ACCESS_AUTO_APPROVAL_DECIDED",
  "requestId": "AR-5502",
  "requestVersion": 1,
  "decisionId": "AUTO-DEC-821",
  "decision": "APPROVED",
  "decisionActorType": "POLICY_ENGINE",
  "executedByServicePrincipal": "IGA-POLICY-SERVICE",
  "policyId": "project-reader-autoapproval",
  "policyVersion": "3.4",
  "inputEvidenceReferences": [
    "HR-STATE-SNAPSHOT-18",
    "PROJECT-MEMBERSHIP-301"
  ],
  "eligibilityResult": "PASS",
  "sodResult": "PASS",
  "scope": "PROJECT-A",
  "approvedDurationDays": 7
}
```

**Never log "Approved by SYSTEM" without being able to explain the rules and data sources.** Auto-approvals lacking policy provenance are hard to audit and can mask mass mis-provisioning bugs.

## 12. Are Emails, Chat Messages, and Tickets Approval Evidence?

Many organizations use email/chat/tickets to confirm requests. Those sources can provide **supplemental context or workflow inputs**, yet evidence strength depends on collection and authentication rigor.

### 12.1. Evidence Source Assessment Table

| Source | What it can prove | Limitations/risks |
|---|---|---|
| **IGA portal authenticated action** | Actor, request version, decision, and authority if properly checked | Session hijacking, workflow misconfiguration |
| **Ticketing approval action** | Actor in ticket and status history | May lack standardized entitlement/scope mapping |
| **Email reply** | Reply from mailbox per metadata | Forwarding/spoofing/aliases; lacks immutable snapshot binding |
| **Chat reaction/message** | Signal sent in workspace | Emojis are not approvals by default; message edits/deletions |
| **Signed API callback** | Verified source system and callback payload | Must validate signature, audience, replay, and authority |
| **Manual document/signature** | Decision in external records | Must verify document, signer, request version, upload integrity |
| **Automated policy event** | Evaluated rule outcome | Requires policy version and attribute provenance |
| **Database field `approved=true`** | Current flag state | Often lacks actor, timestamp, version, and history |

Never accept "Approve" from an arbitrary email to auto-grant sensitive access without verifying it came from **the authorized person, for the exact request version**, via an allowed channel.

### 12.2. Making Email Approvals Safer

If an organization allows approving from email:

1. Email contains a **link** leading to a portal requiring login and authority verification.
2. Approver views full entitlement, scope, beneficiary, duration, and risk.
3. Links/tokens defend against CSRF and replay, with bounded lifetime and audience by design.
4. Server checks that the request remains pending, with matching version and lifecycle.
5. Decision records in the primary approval system, not just email text.
6. Original email may be archived as reference/context per policy, not replacing authorization checks.

**Never use GET links in email that mutate approval state when merely scanned by a mail security scanner**. State-changing actions must use proper authentication and request controls.

### 12.3. Screenshots Alone Are Insufficient Evidence

A screenshot showing "Approved" can omit:

- Request version.
- Authenticated approver identity.
- Full scope.
- Policy version.
- SoD checks.
- Trusted timestamps.
- Proof the image was not edited.
- Evidence that access was actually provisioned.

Treat screenshots as **investigative support**, not replacements for structured source-system events when available.

## 13. Protecting Integrity and Preventing Evidence Tampering

Approval evidence is often used to explain sensitive permissions months or years later. Protect it against unauthorized modification or deletion.

### 13.1. Append-Only and Event History

Instead of overwriting a single `approvedBy` row, record sequential events:

```text
REQUEST_SUBMITTED
REQUEST_VALIDATED
APPROVAL_STAGE_ASSIGNED
APPROVAL_DECISION_APPROVED
APPROVAL_DECISION_REJECTED
REQUEST_CHANGED
REQUEST_CANCELLED
GRANT_PROVISIONING_STARTED
GRANT_APPLIED
TARGET_READBACK_VERIFIED
GRANT_REVOKED
```

Each event carries `eventId`, `requestId`, `version`, actor, timestamp, source, and correlation.

When a request changes, **emit a new event** rather than editing/deleting prior decision history. Erroneous events should receive explicit correction/supplemental events stating rationale, never silent overwrites of original evidence.

### 13.2. Hashes and Hash Chains

Hashing helps verify evidence content has not changed since hashing. A hash chain links events sequentially:

```text
Event 1:
    payloadHash1 = SHA256(canonical(event1))
    chainHash1   = SHA256(genesis || payloadHash1)

Event 2:
    payloadHash2 = SHA256(canonical(event2))
    chainHash2   = SHA256(chainHash1 || payloadHash2)

Event 3:
    payloadHash3 = SHA256(canonical(event3))
    chainHash3   = SHA256(chainHash2 || payloadHash3)
```

Illustrative model. Anchor results **where an attacker modifying data cannot rewrite both data and final hashes**. If an attacker controls the entire database and can recompute the hash chain, tampering goes undetected without an independent anchor.

### 13.3. HMAC and Digital Signatures

| Mechanism | What it protects | Limitation |
|---|---|---|
| **SHA-256 digest** | Detects content differing from a trusted hash | Does not prove who created the hash |
| **HMAC** | Verifies integrity/authenticity among parties sharing a secret | Anyone holding the secret can forge MACs; no intrinsic non-repudiation |
| **Digital signature** | Verifies signatures via private/public keys and trust chains | Depends on key management, identity binding, and process |
| **Append-only storage** | Restricts editing/deleting old records | Requires access configuration and retention governance |
| **WORM/retention lock** | Prevents deletion/edits during retention period per platform capability | Must configure, verify, and protect admin privileges |
| **Trusted timestamp** | Adds trusted timing proof via timestamping service | Does not prove the approver held authority |
| **SIEM/independent log sink** | Separates audit logs from provisioning systems | Must manage integrity, clock sync, and coverage |

**Never use encryption alone as integrity proof**: encryption protects confidentiality, whereas detecting modification requires integrity/authenticated encryption, MACs, or appropriate signatures.

### 13.4. Key Protection and Separation of Duties

If the same IAM admin can:

- Grant permissions to themselves,
- Edit approval evidence,
- Swap signing keys,
- Delete audit logs,

then evidence lacks credibility regardless of cryptographic strength.

Enforce **key management, least privilege, SoD, key rotation, access logging, backups, and retention guards**. For high-risk events, consider replicating/anchoring copies to an independent monitoring system.

## 14. Timing of Approval Evidence

### 14.1. Timestamps to Distinguish

| Timestamp | Meaning |
|---|---|
| `requestedAt` | Request received by system |
| `reviewAssignedAt` | Stage assigned to approver |
| `viewedAt` | Approver viewed content, if tracked |
| `decidedAt` | Decision created/recorded |
| `capturedAt` | Evidence persisted in evidence store |
| `approvedValidUntil` | Approval expires if unused |
| `grantValidFrom` / `grantValidUntil` | Access usage window |
| `provisionedAt` | Write command sent to target |
| `verifiedAt` | Target/readback/runtime confirmed |
| `revokedAt` | Access confirmed revoked |

**Approval time is not access start time.** Approval expiration also does not necessarily match the expiration of the provisioned grant.

### 14.2. Timezones and Clocks

Store unambiguous timestamps, such as ISO 8601 with offset or UTC:

```text
2026-12-05T14:30:00+07:00
2026-12-05T07:30:00Z

Both represent the exact same instant.
```

Use trusted server clocks, clock synchronization, and explicit event ordering. Clients can alter local machine clocks; client-supplied timestamps do not prove accurate approval timing.

### 14.3. Event Timestamps Differ from Causal Ordering

Two systems with skewed clocks might log:

```text
IGA event:
    APPROVED at 09:00:01

SCIM connector event:
    PROVISIONED at 09:00:00
```

Do not immediately conclude provisioning occurred before approval if clocks were unsynchronized or services logged with differing latencies. Inspect **causal correlation, message offsets/sequences, job traces, clock health**, and timestamp sources.

However, if provisioning genuinely preceded approval, treat it as a governance incident—never brush it off as clock skew.

## 15. Does the Approval Remain Valid at Provisioning Time?

Right before granting access, IAM must check **current decisions and current conditions**, not merely query for any past `APPROVED` event.

### 15.1. Minimum Conditions

- Request is in a state allowing fulfillment.
- Request version/hash matches decision.
- All mandatory stages/approvers per policy are satisfied.
- Approver held authority at relevant times and delegations are valid.
- No unresolved rejections under combining policy.
- Approval is not expired, cancelled, or superseded.
- Beneficiary/account/tenant/entitlement remain accurate.
- Scope and duration did not expand post-approval.
- HR/contractor/IGA confirms identity remains eligible.
- SoD/risk/step-up policies still pass or required revalidation succeeded.
- No higher-priority Leaver, security hold, or revoke event occurred.
- Target mapping did not shift into a broader privilege.

**A past valid approval is not a blank check to provision regardless of future changes.**

### 15.2. Race Condition Example

```text
09:00 Request AR-4401 v3 approved by owner.
09:10 HR emits Mover: Lan no longer belongs to Project A.
09:11 Connector dequeues approval v3.
09:12 Connector prepares to add group Project-A.
```

Without rechecking eligibility and source version, IAM could grant access to someone no longer eligible. Historical approval evidence may stay **factually true**, yet **no longer authorize execution**.

### 15.3. Stale Joiner Events Arriving After Leaver

When queues lag, a Joiner create/grant event may arrive after a Leaver event. Workflows must compare source lifecycle versions or read latest state instead of relying solely on message arrival order.

Evidence should capture:

- Source event used for evaluation.
- Source version.
- Timestamp of pre-provisioning recheck.
- Whether final execution was blocked/superseded by Leaver.
- If mis-provisioned, when revocation executed and was verified.

## 16. Approval Evidence in Joiner–Mover–Leaver

### 16.1. Joiner: Baseline vs. Reviewed Access

In Joiner, HRIS may trigger policy-based **birthright access**. When no human approver participated, evidence must cite the **policy-based authorization/decision** and eligible source data—never fabricate a "manager approved" event.

For supplemental access, record specific approvers, scopes, and durations. Accounts pre-provisioned before start date must remain inaccessible until proofing, activation date, and mandatory guards pass.

### 16.2. Mover: New Access Approvals and Revoking Old Access

An employee transfers from Sales to Finance. The new manager approves `FinanceReader`, yet the new approval **does not automatically remove Sales roles**. Mover workflows must compute desired state, revoke obsolete rights, and reconcile apps/tokens.

Evidence to retain:

1. Which approval authorized the Sales access originally.
2. Why Sales access lost validity.
3. Who/what approved and provisioned Finance access.
4. Whether SoD conflicts arose between old and new access.
5. How far revoke/provision steps were read back.

### 16.3. Leaver: Blocking Late Approvals

Once Leaver takes effect, pending approvals, unconsumed callbacks, and queued provisioning must not re-grant access. Evidence to record:

- Leaver source event ID/version and effective timestamp.
- Requests marked `CANCELLED`, `EXPIRED`, `INVALIDATED`.
- Historical approval decisions retained for audit, not erased.
- Grants required to revoke, target readbacks, and session/token handling.
- Why stale callbacks/requests were barred from execution.

**An approval event with valid cryptographic integrity never overrides a Leaver decision at provisioning time.**

### 16.4. Rehire

A returning person may keep the same identity ID while contract, owner, and role differ. Never reuse approvals/grants from a prior tenure as active simply because records were not purged. Store **engagement ID / employment epoch / lifecycle version** to tie decisions to the exact employment period.

### 16.5. Contractors and Guests

Contractor/sponsor sources define end dates, project assignments, and eligible sponsors. Approval evidence must link sponsor authority at approval time, contract/engagement ID, and grant expiry.

For guests authenticating via a partner IdP, a valid federated session proves authentication per trust model—**it does not prove the host organization's sponsor still consents to access**.

## 17. Evidence for Privileged Access, JIT, and Break-Glass

For production, database, cloud IAM, or secrets access, evidence should be stronger than for routine document reads.

### 17.1. JIT/PAM

A JIT grant must prove:

- Requester and privileged identity/account.
- Ticket/incident, need, and resource scope.
- Eligibility and risk policy checks.
- Person or policy approving elevation.
- MFA/step-up and authentication timestamp.
- `validFrom` through `validUntil` window.
- PAM session or token reference, without storing secrets.
- Activation and termination timestamps.
- Target permission readback and session termination where required.
- Post-use review if mandated by policy.

For example, 30-minute admin access approved at 14:00 but activated at 14:10. Specify explicitly whether TTL starts at **approval**, **activation**, or a fixed cutoff—never guess from the label "30-minute access."

### 17.2. Break-Glass

During outages when primary approval systems are unavailable, organizations may use break-glass under strict conditions. Evidence may record:

- Who activated it and authentication proof.
- Incident reason and target scope.
- Protected emergency account/credential used per security design.
- Start time, end time, and actions executed.
- Alerts and independent notification recipients.
- Post-event review and exception approvals as required by policy.
- Post-incident secret rotation/revocation.
- Open unresolved exceptions.

**Break-glass is not a shortcut to fabricate an upfront approval before granting access.** Represent it honestly as an emergency workflow with guards, retrospective review, and dedicated evidence.

### 17.3. SoD and Two Approvers

One individual may hold two accounts or group-based delegations. When policy demands two independent approvers, verify by **identity and authority links**, not merely the count of accounts clicking Approve.

## 18. Connecting Approval Evidence with IdP, SSO, SCIM, and RBAC/ABAC

### 18.1. IdP/SSO

IdP and SSO verify actor sign-in, MFA, and certain role/group claims. Yet token roles can go stale after Mover/Leaver. When using roles to determine approver authority, verify **freshness and governed provenance**.

For example, an IdP token carried `data-owners` at 08:00; at 09:00 ownership was revoked while the token remained unexpired. If the portal relies solely on cached claim snapshots, an erroneous approval may pass. Enforce refresh/revocation/current authority checks commensurate with risk.

### 18.2. SCIM

SCIM manages `User` and `Group` at target apps, without defining a universal standard for IGA approval evidence.

For example, post-approval, a connector adds an account to a Group. A 2xx response is only part of **provisioning evidence**. Read back `Group.members` or equivalent permission APIs and inspect app roles/scope.

A SCIM Group membership does not itself state "Approved by Data Owner"; to prove that, link back to **request, decision, and authority evidence** in IAM/IGA.

### 18.3. RBAC/ABAC

Roles/permissions under RBAC can be granted via approval. ABAC determines effective access from subject, action, resource, and environment. Approval evidence does not replace runtime authorization:

```text
Approval:
    Lan is approved for role InvoiceApprover in BRANCH-A.

RBAC:
    InvoiceApprover holds permission invoice.approve.

ABAC:
    Is Lan still active?
    Does Invoice belong to BRANCH-A?
    Creator differs from approver?
    MFA fresh enough?
    Grant within timeframe?
    Account not on hold?

Enforcement:
    Permit only when all mandatory conditions pass.
```

When roles or groups are removed yet sessions/tokens retain old claims, audits must track **residual access**, not just record the revoke decision.

### 18.4. Service Accounts

Workloads/service principals lack human HR managers. Workload access requests should record:

- Workload ID, owner team, and sponsor.
- Integration purpose, action/resource/tenant.
- Pipeline/environment and credential mechanism.
- Service/data owner policy approvals.
- Duration or review cadence.
- Provisioning and deprovisioning evidence upon workload retirement.

Never emit an "employee manager approved" event for a non-human identity when only a pipeline webhook fired. Evidence must reflect **the true decision mechanism**.

## 19. Storage, Retention, and Privacy

### 19.1. How Long Should Evidence Be Kept?

Approval evidence retention depends on regulations, contracts, data classification, audit cycles, litigation/legal holds, and organizational policies. No single day/hour count fits every environment.

Retention may segment by:

| Evidence type | Purpose | Considerations |
|---|---|---|
| Request/approval events | Prove why access was approved | Governance/audit retention |
| Policy versions/snapshots | Reconstruct historical decisions | Must persist as long as decision history is needed |
| Authority/delegation snapshots | Verify historical authority | Independent of current directory state |
| Provisioning/readback | Prove target permissions | Sufficient for incident investigations |
| PAM privileged session references | High-privilege forensics | Extra protection, restricted retrieval |
| Token/session metadata | Verify security context | Never store plaintext secrets/tokens |
| Security incident exceptions | Incident analysis and response | Subject to separate retention/legal hold |

**Do not blindly keep all evidence forever.** Weigh privacy, processing purpose, retention mandates, and deletion/anonymization requirements under applicable policy.

### 19.2. Data Minimization

Never store:

- Passwords, OTPs, secrets, private keys, API keys.
- Access/refresh tokens, session cookies, or recovery codes.
- Entire HR dossiers when only `lifecycleState` and source version are needed.
- Customer data payloads unrelated to the approval.
- Unnecessary full personal emails outside request scope.

Prefer **stable IDs, source references, reason codes, bounded snapshots**, controlled records, and role-based read controls.

### 19.3. Who May View and Modify Evidence?

- IAM services write events under least privilege.
- Approvers see only requests and data needed to decide.
- Auditors read evidence under control, without edit rights.
- Security holds investigation access, which itself is access-logged.
- Infrastructure admins cannot arbitrarily alter content or defeat retention locks.
- Users may view their own request status without seeing secrets or others' private details.

Encrypt data at rest and in transit by design, monitor access logs on evidence stores, and enforce Separation of Duties between IAM administration and independent auditing.

## 20. Common Flaws and Verification Methods

| Situation | Why evidence is insufficient/invalid | Action |
|---|---|---|
| Only `approved=true` stored | Unknown actor, content, and time | Add events/versions/provenance |
| Email "OK" lacking request ID | Decision unbound to request | Require approval via accepted channel |
| Request v2 uses v1 approval | Scope/role may have changed | Compare snapshot/version; block replay |
| Manager approves beyond data owner bounds | Missing authority | Re-evaluate approval routing |
| Approver had authority revoked | Decision may lack authority at review time | Inspect authority snapshot/review |
| Self-approval on admin access | SoD conflict | Dual control/independent approval |
| Valid signature, yet compromised key | Uncertain real actor | Investigate, revoke key, re-authenticate |
| Logs altered and hashes overwritten too | No independent anchor | Use append-only/anchoring/SoD |
| SCIM 204 logged as "approved" | Conflates provisioning with decision | Separate event stages |
| Leaver still provisioned | Historical approval outran new lifecycle | Block and revoke; investigate stale flow |
| Only approved events kept, rejected purged | Loses decision history | Retain events under controlled retention |
| Missing policy version | Cannot explain past decisions | Version policies/rules |
| Forgot delegation expiry | Delegate keeps approving | Enforce revocation/expiry |
| Approval conditions unrecorded | Provisioned broader than conditions | Bind conditions to fulfillment |
| Timestamp taken from browser | Vulnerable to client clock tampering | Trusted server time and provenance |
| No target correlation | Unknown which decision granted which access | Link grant/job/target IDs |

### 20.1. When Data Is Missing

If a request shows `APPROVED` yet lacks approver identity or request version, never assume validity. For high-risk access, mark `REVIEW_REQUIRED` or `EVIDENCE_INCOMPLETE`, check independent sources, and decide remediation/revocation per policy.

Distinguish:

- **Missing evidence:** cannot prove the decision.
- **Invalid evidence:** data exists but fails verification or rules.
- **Superseded evidence:** once accurate, now replaced.
- **Valid historical evidence:** accurate at the historical moment, yet no longer eligible to apply.
- **Current valid authorization:** decision and all current conditions remain valid.

## 21. Verification Workflow: Re-Reading Before Granting Access

An engine can verify **currently applicable approval evidence** prior to provisioning:

```mermaid
flowchart TD
    A["Fetch current request + immutable snapshot"]
    B["Load all mandatory decisions/evidence"]
    C{"Stages complete and integrity valid?"}
    D["Verify actor, authority, delegation at decision time"]
    E{"Actor/authority valid?"}
    F["Check request version/hash, conditions, SoD"]
    G{"Snapshot and policy match?"}
    H["Read latest lifecycle, account, risk, and target mapping"]
    I{"Still eligible to provision?"}
    J["Provision with optimistic/concurrency guard"]
    K["Readback target + check effective access"]
    L["Audit outcome and schedule revoke/review"]
    X["Reject / review / open exception"]
    A --> B
    B --> C
    C -->|"No"| X
    C -->|"Yes"| D
    D --> E
    E -->|"No"| X
    E -->|"Yes"| F
    F --> G
    G -->|"No"| X
    G -->|"Yes"| H
    H --> I
    I -->|"No"| X
    I -->|"Yes"| J
    J --> K
    K --> L
```

### 21.1. Decision Verification Pseudocode

```text
function verifyApprovalForFulfillment(requestId):
    req = loadCurrentImmutableRequestSnapshot(requestId)

    if req is missing or req.state != APPROVED:
        return DENY("REQUEST_NOT_APPROVED")

    decisions = loadAllRequiredDecisionEvidence(req.requestId)
    policy = loadApprovalPolicyForDecision(req.approvalPolicyVersion)

    if not decisionsCoverRequiredStages(policy):
        return DENY("MISSING_REQUIRED_APPROVAL")

    for evidence in decisions:
        if not verifyIntegrityAndTrustedSource(evidence):
            return REVIEW("EVIDENCE_INVALID")

        if evidence.requestVersion != req.version:
            return DENY("SNAPSHOT_VERSION_MISMATCH")

        if evidence.requestFingerprint != fingerprint(req):
            return DENY("SNAPSHOT_HASH_MISMATCH")

        if not actorHadAuthorityAtDecisionTime(evidence, policy):
            return DENY("INVALID_APPROVER_AUTHORITY")

        if not delegationAndSoDValid(evidence, req, policy):
            return DENY("APPROVAL_SOD_OR_DELEGATION_INVALID")

    if not combiningRuleYieldsApproval(decisions, policy):
        return DENY("APPROVAL_NOT_SUFFICIENT")

    if req.approvalExpired or req.cancelledOrSuperseded:
        return DENY("APPROVAL_NOT_CURRENT")

    lifecycle = loadLatestAuthoritativeLifecycle(req.beneficiaryIdentityId)
    if not lifecycle.eligibleFor(req.entitlementId, trustedNow()):
        return DENY("BENEFICIARY_NOT_ELIGIBLE")

    if not revalidateTargetAccountScopePolicyAndRisk(req):
        return REVIEW("REVALIDATION_FAILED")

    return READY_FOR_CONDITIONAL_PROVISIONING
```

Pseudocode **is not directly runnable code**. Real systems must engineer concurrency controls between verification and write. `READY_FOR_CONDITIONAL_PROVISIONING` does not itself equal `GRANTED_VERIFIED`.

### 21.2. Preventing TOCTOU Between Validation and Provisioning

A request verified at 09:00 sees the beneficiary become a Leaver at 09:01. If the connector writes permissions at 09:02 using the stale snapshot, access opens against policy.

Use **version guards, atomic state transitions where suitable, checking latest sources right before writing**, event invalidation, and reconciliation for targets lacking cross-system transactions.

### 21.3. Blocking Callbacks/Replay

Decision callbacks must verify:

- Message source/signature/authentication.
- Intended audience/endpoint.
- Request ID, version, decision ID.
- Request still awaiting that stage.
- Nonces or idempotency keys where available.
- Replay window/expiry.
- Verified approver authority per decision semantics.
- Valid causal ordering/event sequence.

Never expose an unauthenticated callback URL updating `approved=true` for arbitrary request IDs.

## 22. Reconciliation Between Approvals and Actual Access

Two distinct questions:

1. **Is any permission provisioned without a valid approval or valid birthright source?**
2. **Is any valid approval missing its accurate target grant?**

A reconciliation process gathers:

- **Desired access:** from lifecycle, birthright policy, valid approvals/grants, project assignments, PAM JIT.
- **Actual access:** from directory groups, app-local roles, SCIM Groups, cloud IAM, ACLs, service principal grants.
- **Authorization runtime:** current tokens/sessions/PEPs/PDPs and app-specific residual windows.

### 22.1. Discrepancy Matrix

| Desired | Actual | Conclusion | Handling |
|---|---|---|---|
| Role approved, eligible | Role missing at target | **Missing access** | Retry/provision against latest source |
| No approval/birthright | App holds role | **Unauthorized grant** | Investigate source, revoke per policy |
| Approved only Project A | App grants all projects | **Overprovisioned** | Block/fix scope; incident if needed |
| Approval v1 superseded | App granted per v1 | **Stale decision replay** | Revoke, fix version guard |
| Approval cancelled | Connector still added group | **Late fulfillment** | Revoke and audit |
| Leaver effective | App retains access | **Residual access** | Disable/revoke tokens/sessions, verify |
| Grant expired | Group still contains User | **Expired entitlement** | Revoke and read back |
| Approval valid | App runtime denies | **Provisioning/runtime drift** | Check mapping, cache, scope |
| Evidence lacks integrity | App holds role | **Unverifiable authorization** | Risk review, owner case |
| Connector failed to read full inventory | Actual unknown | **Unknown** | Fix collector; never mark verified |

### 22.2. Multiple Sources Granting the Same Permission

Someone might receive `report.read` from both birthright and a project request. Expiring the project request should not drop all access if **another valid grant with the same scope** remains.

Evidence must record **grant provenance**, showing where each permission came from, which source cancelled, and whether target roles should remain or be removed. Still, if the shared permission grants wider scope than approved, inspect **effective scope**—never declare accuracy solely from matching role names.

## 23. Protecting Approval Workflows from Abuse

### 23.1. Attack Surfaces

- **Self-approval:** user attempts to self-approve their own request.
- **Role/group drift:** approver lost authority yet stale claims still allow approving.
- **Request tampering:** altering scope post-approval.
- **Callback replay:** re-sending expired `APPROVED` messages.
- **Email spoofing:** forging data owner emails.
- **Confused deputy:** over-privileged connector tricked into using User A's approval for User B.
- **Cross-tenant access:** using tenant A's request and actor to provision in tenant B.
- **Insider log tampering:** deleting/altering approval evidence after misconduct.
- **Policy abuse:** creating overly broad auto-approval rules.
- **Emergency bypass:** creating numerous unreviewed break-glass grants.
- **Mass approval:** rubber-stamping or bots bulk-approving without checking scope.

### 23.2. Preventive Controls

1. RBAC/ABAC on approval APIs themselves and scoping approvers by entitlement/tenant.
2. Actor authentication and step-up for high privileges.
3. Immutable request versions/content fingerprints.
4. SoD, dual control, and self-approval restrictions.
5. Versioned approval policies with change testing.
6. Delegation scope, expiry, and authority validation.
7. Callback authentication, anti-replay, and idempotent transitions.
8. Checking latest lifecycle before provisioning.
9. Connector least privilege, mapping stable target IDs.
10. Append-only evidence/independent audit sinks.
11. Drift detection between approvals and target access.
12. Risk-based alerts, reviews, and exception management.

### 23.3. High-Priority Alerts

- Someone authorized to request `iam.role.assign` also self-approves their own request.
- Approval binds to a different request version than what was provisioned.
- Target role/group created lacking approval/policy provenance.
- Departed Leaver approver still emits decisions via stale tokens.
- Delegated approval exceeds tenant, risk, or time bounds.
- One source IP/service principal emits hundreds of anomalous approvals.
- Evidence modified, chain hash mismatch, or abnormal retention changes.
- Break-glass lacks post-review or runs past expiry.
- Connector applies grants after request was `CANCELLED`.
- Leaver retains access after an approval-driven grant executed.

## 24. Metrics and Quality of Approval Evidence

| Metric | Meaning |
|---|---|
| **Approval evidence completeness** | Share of decisions with actor/authority/request version/policy/timestamp |
| **Request snapshot binding coverage** | Share of decisions bound to immutable snapshots or fingerprints |
| **Authority verification rate** | Share of decisions proving approver was permitted |
| **Delegation audit coverage** | Share of delegated approvals with scope/time/issuer evidence |
| **SoD check coverage** | Share of sensitive entitlements evaluated for SoD |
| **Approval policy version coverage** | Decisions capturing exact policy version used |
| **Tamper/integrity verification failures** | Records failing integrity verification |
| **Stale approval rejection count** | Stale callbacks/decisions accurately blocked |
| **Approval-to-provision binding rate** | Share of grants accurately linked to decision and content |
| **Overprovisioning due to approval mismatch** | Provisioned broader than approved content |
| **Evidence retention compliance** | Adequate retention and legal hold/privacy adherence |
| **Time-to-retrieve audit evidence** | Speed of pulling records for audits |
| **Approval-to-grant latency P50/P95** | Time from decision to target readback |
| **Leaver residual access cases** | Access persisting post-Leaver despite valid historical approval |
| **Unauthorized approval attempts** | Attempts out of authority, cross-tenant, or self-approval |
| **Auto-approval explainability coverage** | Automated events with policy/input versions and reasons |

**Complete evidence does not prove accurate provisioning.** Measure **evidence quality**, **provisioning correctness**, **effective access**, and **revocation latency** separately.

### 24.1. Do Not Pad Ratios by Hiding Error Events

If many requests were rejected for missing approvers, never hide them from denominators to inflate `approval success rate`. Distinguish valid rejections, technical approval errors, and mis-grants.

A system with **100% approvals** may also signal weak controls lacking real reviews/risk guards.

## 25. Approval Evidence Test Suite

### 25.1. Test Matrix

| Scenario | Expected result |
|---|---|
| Valid manager approves exact request snapshot | Complete evidence; decision matches version |
| Scope altered post-approval | Old decision does not apply to new version |
| Approver lost authority prior to click | Rejected per policy |
| Approver undergoes Mover after valid past vote | Preserves historical authority evidence and revalidates as needed |
| Unauthenticated email says "OK" | Does not auto-provision |
| Mail scanner fetches approval link via GET | Does not alter decision |
| Callback reuses decision ID | Replay blocked / idempotent handling |
| Unauthorized user requests for someone else | Rejected |
| Self-approval on admin access | Rejected or escalated control per policy |
| Delegation expired | Rejects new decisions via delegation |
| Read-only delegation on admin request | Rejected |
| Multi-stage missing one approval | Does not fulfill |
| One stage rejected | Other approvals cannot auto-override |
| Auto-approval lacking policy version | Evidence rejected as insufficient |
| Snapshot hash tampered | Integrity verification fails |
| Both logs and DB hashes altered | Anchor/independent sink detects by design |
| Clock skew between connector and IGA | Ordering resolved via correlation/version |
| Request cancelled prior to provisioning | Fulfillment blocked |
| Leaver arrives between approval and provisioning | Do not grant; revoke late writes |
| SCIM returns 204, yet app lacks role | Not `GRANTED_VERIFIED` |
| App role broader than approved scope | Overprovisioning incident |
| Direct-grant role lacking request/birthright | Unauthorized grant case |
| Evidence contains plaintext access token | Test catches and removes secrets |
| Reviewer queries evidence from another tenant | Denied per tenant/RBAC |
| Evidence under legal hold | Not deleted against policy |
| Rehire reuses approval from old contract | Forces fresh evaluation |
| PAM break-glass lacks post-review | Raises exception/alert |

### 25.2. Positive and Negative Testing

**Positive tests** prove authorized actors approve exact requests, policy passes, and evidence persists and retrieves accurately.

**Negative tests** prove edited requests, expired approvals, untrusted sources, unauthorized actors, or Leaver events cannot create bypass paths to provision access.

Test across **portal UI, backend approval APIs, queue callbacks, provisioning workers, and evidence query APIs**. Hiding Approve in the UI stops no one from calling HTTP APIs directly.

### 25.3. Testing Integrity and Recovery

A sample test:

1. Create sample request and decision in a test environment.
2. Record snapshot hash and event evidence.
3. Replicate evidence to the audit sink per policy.
4. Alter one scope field in the test copy.
5. Run verifier; confirm mismatch detection.
6. Attempt deleting one event from the chain; confirm gap detection if designed with sequences/anchors.
7. Restore from replica and verify outcomes.
8. Ensure verifiers need no private-key access where digital signatures apply.

Never alter real production evidence to test; use sandboxes and synthetic data.

## 26. Practical Scenario: Valid Approval, Wrong Provisioning

**Context:** A company uses HRIS, IGA, IdP SSO, and SCIM to provision an analytics app. Employee Minh needs to view Project A reports for 7 days. Requested permission is `ReportReader`, scope `PROJECT-A`. Manager confirms need, data owner decides entitlement, and Security checks SoD.

Timeline:

```text
09:00  Minh submits Request AR-8801 version 1:
       ReportReader, PROJECT-A, 7 days.

09:10  Manager approves v1. Event DEC-MGR-1 records identity,
       authority, and request fingerprint.

09:20  Minh edits request to version 2:
       ReportExporter, ALL_PROJECTS, 30 days.

09:25  Data owner opens old v1 notification email
       and clicks the approval link.

09:27  IGA accepts callback matching solely requestId,
       ignoring version, setting status APPROVED.

09:30  HR emits Mover: Minh leaves Project A.

09:31  SCIM connector adds Minh to Group
       report-exporters, whose target role allows exporting
       all projects.

09:40  IGA marks GRANTED_VERIFIED since SCIM returned HTTP 204.

10:00  Audit discovers Minh's old app-local session
       still carries the export role in token.

Next day, Minh becomes a Leaver, yet a callback retry
attempts adding the Group again.
```

### 26.1. Analysis Questions

1. What content did the manager approve? Did it automatically approve v2?
2. Did the email link at 09:25 prove actor identity and current snapshot?
3. What failed when the callback passed only `requestId`?
4. At which stage must data owner authority be verified?
5. Does Group `report-exporters` match v1 approval?
6. What does HTTP 204 prove and not prove?
7. How does the 09:30 Mover affect the request and actual permissions?
8. Once Leaver takes effect, how must old callbacks be handled?
9. Which evidence/logs must be protected from tampering?
10. To close the case, which approval, provisioning, and revocation trails are needed?

### 26.2. Solution Approach

**Step 1 — Establish approved content.** Manager approved only `AR-8801 v1`, not v2. Changing role, scope, and duration requires fresh approval. Evidence must bind immutable snapshots/hashes; never reuse v1 decisions for v2.

**Step 2 — Check source and actor.** The old email is merely a notification. Upon clicking, the portal must authenticate the data owner, verify authority, request version, and stage. Never blindly accept a URL/GET callable by mail scanners or others.

**Step 3 — Prevent elevated access outside approval.** `ReportExporter` and `ALL_PROJECTS` exceed `ReportReader`/`PROJECT-A`. Connectors must not provision broader scopes; if targets cannot enforce narrow scope, block/re-evaluate instead of silently over-granting.

**Step 4 — Revalidate Mover.** Before provisioning at 09:31, IAM must inspect the latest HR source version. Minh left Project A, so the old request may lack eligibility. Block/cancel and reconcile any mis-granted permissions.

**Step 5 — Separate evidence types.** HTTP 204 shows the target API accepted the call, not application role/scope or active sessions. Require target readbacks and runtime checks; evaluate/revoke old tokens per policy.

**Step 6 — Leaver blocks all stale callbacks.** Post-Leaver, systems must never re-add Groups from retries. Enforce event version guards, idempotency, account disablement, and token/session/entitlement revocation with actual verification.

**Step 7 — Store honest evidence.** Audits must preserve v1/v2 requests, approval decisions, actors/authorities, policy/SoD, connector jobs, target roles/scopes, Mover/Leaver events, exceptions, and remediation. Never edit the erroneous `APPROVED` event to hide the bug; emit correction/incident events linked to original evidence.

### 26.3. True/False Questions

1. "Approval evidence must prove who approved, what was approved, when, and under what authority."
2. "An `APPROVED` event guarantees the role was accurately granted in the application."
3. "Request versions or immutable snapshots help prevent post-approval scope tampering."
4. "Hashing data alone proves a specific person clicked Approve."
5. "A digital signature can verify integrity/authenticity under proper key management and trust."
6. "A valid manager can self-approve any entitlement belonging to any data owner."
7. "Delegated approvals require checking delegation scope and duration."
8. "An unauthenticated email reply 'OK' always equals a secure decision."
9. "Multi-stage requests should store per-stage decisions and combining rules."
10. "Auto-approval needs no policy version because no human clicked."
11. "An approval can have been valid once yet become ineligible to provision after Mover/Leaver."
12. "SCIM `Group.members` replaces all approval audits in IGA."
13. "Internal approvals with MFA automatically carry legal signature force in all cases."
14. "Append-only logs and independent anchors help detect certain unauthorized alterations."
15. "HMAC and digital signatures share identical non-repudiation properties in every trust model."
16. "Request ID, decision ID, evidence ID, and correlation ID serve distinct roles."
17. "Never log access tokens, passwords, or private keys in approval evidence."
18. "A Leaver event must not let stale approval callbacks re-grant access."
19. "Complete approval records do not replace target readback/effective authorization."
20. "Historical evidence should retain rejected or superseded decisions under retention."
21. "One user approving via two accounts does not necessarily count as two independent people."
22. "If an approver changes roles after approving, history must be verified against authority at decision time."
23. "Readback and revocation evidence should link to approvals/grants to investigate residual access."
24. "An Approved screenshot is always more complete than structured portal events."

**Answers:** 1 True; 2 False; 3 True; 4 False; 5 True; 6 False; 7 True; 8 False; 9 True; 10 False; 11 True; 12 False; 13 False; 14 True; 15 False; 16 True; 17 True; 18 True; 19 True; 20 True; 21 True; 22 True; 23 True; 24 False.

## 27. Core Principles to Remember

1. **Approval evidence proves an authorized approval decision**, not that access was accurately granted or revoked.
2. **Evidence must bind actor, authentication context, authority, immutable request snapshot, policy version, timestamp, and conditions**—never store just `approved=true`.
3. **Requester, beneficiary, approver, and executing service principal are distinct actors**; require stable IDs and tenants.
4. **Approvals bind to exact request version/hash**; changing beneficiary, role, scope, duration, or target may require re-approval.
5. **Delegation, multi-stage approval, auto-approval, and break-glass require tailored evidence**, with policies/authority and SoD controls.
6. **Hashes, HMACs, signatures, timestamps, and append-only storage aid integrity yet do not automatically verify all business assertions**; key management, authority, and provenance still matter.
7. **IdP/SSO context helps authenticate approvers** yet role/group claims can go stale; verify current authority per policy.
8. **SCIM/connectors execute account/group grant/revoke**, while RBAC/ABAC and apps decide actual permissions; require readback and runtime evidence.
9. **Joiner grants via valid sources; Mover recomputes eligibility; Leaver blocks stale approvals/provisioning** and demands revoking all non-compliant access paths.
10. **Never record credentials, tokens, or excess personal data** in evidence; apply least privilege, retention, privacy, and legal hold properly.
11. **Evidence must be retrievable and re-verifiable**, correlating request → decision → provision → effective access → revoke.
12. **When integrity/authority/version evidence is insufficient, never treat the decision as valid**, especially for high-risk access.
13. **All callbacks, retries, and jobs require idempotency, anti-replay, and revalidation against latest lifecycle**, preventing re-grants after cancellation, Mover, or Leaver.
14. **Content approval and policy approval both require governance**, as one flawed auto-approve policy can mis-provision at scale.
15. **Honest auditing preserves failed events, superseded decisions, and exceptions**, not solely successful approvals.

Strong governance of **Approval evidence** lets organizations prove an entitlement was reviewed by **the right person, with proper authority, for exact content, at the right time, and under which policy**. By linking evidence with **IAM/IGA, HRIS, IdP/SSO, SCIM, RBAC/ABAC, PAM, auditing, and Joiner–Mover–Leaver**, systems not only grant access more transparently, but detect mis-grants, unauthorized decision tampering, and **residual access** once work conditions change.
