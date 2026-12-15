# Retention identity: Managing identity data retention in IAM

> **Chapter:** Privacy and identity  
> **Module:** `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`  
> **Scope:** Retention, use restriction, controlled archival, deletion, and reconciliation of identity data across the **Joiner–Mover–Leaver (JML)** lifecycle. Content connects HRIS, Identity Provider (IdP), Single Sign-On (SSO), SCIM, RBAC/ABAC, service accounts, auditing, and residual access risks.

## 1. What is identity data retention?

**Identity data retention** is the set of policies and processes defining **which identity information is kept, where, for what purpose, for how long, who may use it, and what happens when the retention period or purpose expires**.

For IAM, identity data is not just a person's profile. It also encompasses mappings from core identity to application accounts, group/role/entitlement details, authenticators, identity proofing data, Joiner–Mover–Leaver events, login logs, approval records, and evidence that a revocation request was executed.

For example, when an employee departs, three actions are distinct:

- **Revoke/deactivate:** block login, sessions, API tokens, SSH keys, and application permissions.
- **Restrict/archive:** stop using the profile for routine access operations; retain records genuinely needed for reconciliation or proving obligations.
- **Delete/anonymize:** remove no-longer-needed data per policy, including copies in target systems, caches, and observability tools where applicable.

Do not assume a deactivated account means its data was deleted. Likewise, do not assume retaining certain records for audit means the former user can still log in.

### 1.1. Principles to combine

| Principle | Question to answer in IAM |
|---|---|
| **Purpose limitation** | For which specific purpose is the data retained? |
| **Data minimization** | Which fields and granularity suffice for that purpose? |
| **Storage limitation** | When does the retention purpose expire? |
| **Least privilege** | Who can view, modify, export, or decrypt retained data? |
| **Accuracy/integrity** | Do records accurately reflect events and state at the relevant point in time? |
| **Accountability** | Is there evidence of granting, modifying, revoking, and deleting data? |
| **Security lifecycle** | Is it certain that credentials and access rights have expired even while records remain retained? |

**Key takeaway:** retention is the lifecycle of **data**; JML is the lifecycle of **identity relationships and access rights**. Both lifecycles are related yet carry different states and durations.

## 2. Properly defining objects to retain

IAM systems typically generate many record types with distinct retention characteristics:

| Data group | Examples | Business/security value | Retention questions |
|---|---|---|---|
| **Core identity** | `personId`, `identityType`, lifecycle state | Accurately link one subject, prevent mistaken grants | How long to keep the key for reconciliation, rehires, or duplicate detection? |
| **Organizational attributes** | `orgUnitId`, `managerId`, relationship type, effective date | Compute RBAC/ABAC access | Are current values, history, or merely decision results needed? |
| **Identity proofing** | Verification outcome, document photos, liveness evidence | Prove eligibility to hold an identity | Is retaining raw evidence post-verification truly needed? |
| **IdP/SSO** | `issuer`, `subject`, MFA method, session ID | Authentication, SSO linking, session revocation | How to keep metadata for investigation while deleting credentials? |
| **Account mapping** | `applicationId`, `tenantId`, `scimId` | Locate exact target accounts on mover/leaver | Delete only after confirming all targets are processed? |
| **Entitlements** | Groups, roles, permissions, approvals, `expiresAt` | Determine and prove access rights | How long to retain access history after revocation? |
| **Audit/security events** | Login events, access reviews, policy decisions, outcomes | Investigation, compliance proof, and recovery | Should retention durations vary across log types? |
| **Service identities** | Workload ID, owner team, secret reference, rotation history | Manage non-human systems | When a service retires, which records stay without keeping secrets? |
| **Exports/replicas** | CSVs, backups, traces, dead-letter events, caches | Recovery, operations, analytics | Are they covered by the main retention policy? |

A single record may relate to multiple purposes. For instance, `personId` exists in HRIS, IdP, and IAM audit, yet **each copy can have different retention limits and read permissions**. Never apply a single TTL to every field merely because it falls under "user data."

### 2.1. Source data, copies, and references

Distinguish:

1. **Authoritative source data:** e.g., employment status in HRIS.
2. **Synchronized copies:** e.g., `orgUnitId` in the IdP or a SCIM target.
3. **Reference identifiers:** e.g., `proofingReferenceId` replacing document photos.
4. **Derived data:** e.g., `accessEligible=true` or the `finance-reader` group.
5. **Historical evidence:** policy decision outputs at event time.

Deleting a synchronized copy does not necessarily require deleting source data that retains a valid purpose; conversely, it does not allow recipients to keep copies lacking an independent basis.

## 3. Building a retention schedule by purpose and trigger

A **retention schedule** is a table specifying data categories, purposes, trigger events, retention durations, deletion conditions, owners, and exceptions.

No fixed threshold such as "keep all identity data for 90 days" fits every organization. Durations must derive from business needs, legal/contractual obligations, security risk, and jurisdictional scope.

### 3.1. Defining retention triggers

| Data | Potentially appropriate trigger event to start the clock |
|---|---|
| Canceled Joiner application | When cancellation decision is confirmed |
| Identity proofing evidence | Upon verification completion, relationship end, or another milestone per applicable basis |
| Stale Mover attributes | When the new value takes effect and no purpose remains for the old copy |
| Deprovisioned accounts | When each application confirms deactivation/deletion and reconciliation finishes |
| Revoked entitlements | When access is actually revoked, or when the related audit period ends |
| Login/audit events | From event timestamp or policy-specified retention milestone |
| Security incidents | Upon case closure or end of appropriate evidence-preservation obligations |
| Retired service identities | When credential revocation, owner/resource transfer, and reconciliation complete |

Specify clearly whether timestamps represent the **business event** or **when the system observed the event**.

Example:

```text
employmentEndAt = 2026-11-30T17:00:00+07:00   # relationship termination time
eventReceivedAt = 2026-11-30T17:01:20+07:00    # time IAM received notice
deactivatedAt   = 2026-11-30T17:02:00+07:00    # IdP locked
lastTargetConfirmedAt = 2026-12-01T08:00:00+07:00
```

If policy retains **deprovisioning completion evidence** from the time all applications confirm, 17:00 on Nov 30 is not yet the proper starting point. If policy retains **access logs**, retention can be measured from when each event occurred.

### 3.2. Minimum fields of a retention rule

A rule should include:

- **`dataCategory`:** category of data.
- **`purposeId`:** permitted retention and usage purpose.
- **`sourceSystem` / `storageLocation`:** where it is managed.
- **`retentionTrigger`:** starting milestone.
- **`retentionPeriod`:** retention duration, with basis and policy version.
- **`classification`:** sensitivity level.
- **`allowedReaders`:** personnel or services authorized to access.
- **`endOfRetentionAction`:** delete, anonymize, conditional archive, or move to restricted state.
- **`exceptionPolicy`:** legal holds, incidents, or supplemental retention duties.
- **`owner`, `reviewedAt`:** accountable owner and review schedule.
- **`downstreamHandling`:** how copies, SaaS, backups, and queues are handled.

Rules must explain **why data is kept** and **what conditions terminate retention**. A duration without a purpose is insufficient for governance.

## 4. Sample retention table by identity layer

The table below is a **policy decision template, not a default legal timeframe**. "Duration" cells are framed as conditions rather than arbitrary numbers.

| Group | Why retain | Post-activity restrictions | End-of-lifecycle processing conditions |
|---|---|---|---|
| Identity core | Link subject, prevent errors on deprovision/rehire | Disable interactive rights; reduce exposed fields | Linking need and all retention obligations end |
| Identity proofing result | Prove verification occurred per policy | Only authorized people/services read status | Proofing validity period or related obligations end |
| Raw proofing evidence | Verify or resolve discrepancies per purpose | Segregated store, export controls | Delete as early as possible when no reason remains |
| IdP account | Manage login, sessions, and status | Disable/lock, remove from active groups | Revocation and required retention complete |
| SCIM account mapping | Locate/reconcile target accounts | Readable only by lifecycle service/audit | Targets confirmed, control purpose ends |
| Entitlements/approvals | Prove which access existed at a given time | Never use as active authorization | Applicable audit/dispute resolution window ends |
| Sessions/tokens | Authenticate and manage sessions | Revoke or expire; protect credentials | Delete credentials and session data per policy |
| Security events | Detect/investigate incidents | Restrict out-of-purpose analytics | Detection, investigation, and retention duties end |
| Service identity metadata | Manage owner, rights, and workloads | Disable, transfer owner when needed | No remaining workloads/resources or audit duties |
| Service secrets | Authenticate workloads | Rotate/revoke when no longer needed | Destroy/purge secrets via secret management system |

**Example of a sound choice:** a work-management app can delete redundant HRIS attributes immediately when no longer needed, whereas the IAM service retains minimal mappings long enough to verify account revocation. An audit system can retain `entitlement.revoked` events without storing document scans or subject tokens.

## 5. Retention in Joiner: creating accounts and handling aborted onboarding

### 5.1. Successful Joiner

Joiner workflows typically include verification, identity creation, MFA enrollment, baseline group grants, and account provisioning. Distinguish data at each step:

- **Needed during execution:** `personId`, relationship status, role/unit for access calculation, effective date, request ID.
- **Outcome data to manage:** `issuer` + `sub` in IdP; SCIM `id` and `externalId`; account mappings.
- **Verification evidence:** assurance level or `proofingStatus`; do not send document scans to every target by default.
- **Authentication material:** MFA seeds, recovery codes, private keys belong in dedicated systems, not synced profiles.
- **Provisioning evidence:** policy, version, approvals, and per-application results.

Do not retain raw proofing dossiers indefinitely just because an account was created. Recipients should hold only genuinely needed fields with retention aligned to each recipient's purpose.

### 5.2. Canceled or incomplete onboarding

For example, a new hire never starts work. Systems may have already created an IdP identity, sent an MFA invite, or pre-created SaaS accounts ahead of the start date.

A workflow must:

1. Mark onboarding as canceled via an event from an authoritative source.
2. Disable or delete pre-created accounts, cancel invites, and revoke issued credentials.
3. Verify target applications have processed it, including local non-SSO accounts.
4. Process proofing evidence, tickets, and temporary files under their own retention schedules.
5. Keep cancellation evidence minimally as needed to explain account state, rather than retaining all uploaded records by default.

This scenario shows that retention **does not begin only at Leaver**. Data may need processing as soon as a Joiner workflow is canceled.

## 6. Retention in Mover: history differs from live authorization state

When an employee changes roles, `orgUnitId`, `managerId`, or access groups may change. Some past state must be retained to explain past decisions, yet must never be used to grant current access.

Example:

| Attribute/access | Before Mover | After Mover | How to handle old data |
|---|---|---|---|
| `orgUnitId` | `support` | `finance` | Policy uses `finance`; history sits only in authorized stores |
| `managerId` | `person-12` | `person-85` | New workflows use the new manager |
| `support-ticket-reader` | Active | No longer needed | Revoke; keep revocation event rather than live permission |
| `finance-report-reader` | Absent | Granted post-approval | Keep approval/effective evidence |
| SSO claims/cache | Held Support info | Must reflect new state | Refresh or invalidate per design |

Mover data has at least two perspectives:

- **Current state:** serves authorization at the present moment.
- **Historical evidence:** serves investigations or decisions that occurred in the past.

Keep usage paths for the two strictly separated. If a policy engine accidentally reads an old snapshot to compute privileges, retention creates **privilege accumulation** risk.

### 6.1. Handover exception rights

Someone transferring departments may need to read specific old documents during a handover window. Exceptions must specify scope, owner, justification, expiration date, and revocation conditions.

**Handover expiration** triggers privilege revocation; historical evidence may be retained under separate rules. Never treat temporary access as a reason to retain group membership permanently.

## 7. Retention in Leaver: ensure revocation first, then process data per policy

**Leaver** involves terminating interactive access and cleaning up residual data. Separate these steps because target systems hold varying actual states.

### 7.1. Logical sequence

```mermaid
flowchart TD
    E["Authoritative HRIS confirms Leaver"] --> I["IAM resolves identity + account mappings"]
    I --> D["Disable IdP / block new auth"]
    D --> R["Revoke sessions, tokens, keys as supported"]
    R --> T["SCIM/API/Runbook revokes access across targets"]
    T --> C{"All targets confirmed?"}
    C -- "No" --> Q["Retry, alert, handle exceptions"]
    Q --> C
    C -- "Yes" --> A["Close reconciliation and save minimal evidence"]
    A --> H{"Basis to retain further?"}
    H -- "Yes" --> X["Store restricted per purpose / legal hold"]
    H -- "No" --> P["Purge/anonymize per retention schedule"]
    X --> Z["Review conditions ending hold"]
    Z --> P
```

The diagram reflects logical order; in real environments steps can run in parallel depending on urgency and dependencies. **Never delay blocking access while waiting for data deletion decisions.**

### 7.2. Deactivation, soft delete, and hard delete

| Action | Effect | Limitations |
|---|---|---|
| **Deactivation** | Prevents an account from operating per app capabilities | Other sessions/keys may persist |
| **Soft delete** | Hides or flags as deleted while keeping data | Often still retains PII, credentials, or access needing separate revocation |
| **Hard delete** | Removes record from operational store | Not guaranteed to clear backups, audits, exports, other SaaS |
| **Anonymization** | Removes identifiability via appropriate technical and organizational means | Hard to prove if linkable metadata remains |
| **Pseudonymization** | Replaces identifiers with reverse-linkable codes | May still constitute personal data; needs retention and ACLs |
| **Credential revocation** | Invalidates secrets/tokens/sessions per system | Independent of whether the profile record was deleted |

**Forbid "restoring" access by restoring profiles:** if a backup stores `active=true` from before Leaver, recovery procedures must reconcile the latest lifecycle state before allowing the system to serve access.

### 7.3. Why retain account mappings after disabling?

Once the IdP locks an account, IAM may still need to locate accounts in:

- SCIM applications.
- Tools using local accounts.
- Source repositories or cloud environments with admin accounts.
- VPN, SSH, secrets, and device management systems.
- Linked SaaS tenants or partner organizations.

Deleting `personId → applicationAccountId` too early makes it impossible to find remaining access paths. Keeping **minimal, time-bound mappings** can be a security requirement; keeping complete HR profiles is not an inevitable consequence.

### 7.4. Rehire: historical data is not current privilege

A returning individual may receive a new employee ID or changed email. Rehire requires identity verification per workflow, linking or separating identities per policy, and **computing privileges from the new relationship**. Never restore all old rights merely because account mappings or historical entitlements still exist.

## 8. Distinguishing where data resides across IdP, SSO, and provisioning

### 8.1. IdP and authenticators

The IdP manages accounts, `issuer` + `subject`, authentication info, MFA, and sessions. Retention varies by component:

- Identity subjects may need retention to prevent subject confusion and support audits.
- MFA method metadata may be retained within limits for investigation or device management.
- Refresh tokens, recovery codes, or secrets must be revoked/destroyed per credential lifecycles.
- Login history carries its own retention for `security-monitoring`.
- Issued ID tokens carry `exp`, yet **account deactivation does not guarantee already-issued tokens become invalid instantaneously**.

SSO handles federated authentication; it does **not** automatically manage target application retention comprehensively.

### 8.2. OIDC/SAML: limiting claims and copies

Applications may receive claims such as `sub`, `email`, `name`, or roles. **Token** lifetime differs from how long an application retains a **local profile** built from tokens.

In OIDC, use `iss` + `sub` to identify within the issuer's scope; emails can change or be recycled. When the IdP uses pairwise subject identifiers, each sector can receive distinct subjects to reduce unnecessary cross-linking.

For any sensitive claim, answer:

1. Does the recipient genuinely need this claim?
2. Does the recipient store the claim or only evaluate it at decision time?
3. What are the retention periods in target tokens, logs, caches, and databases?
4. If the claim changes or the user departs, how are copies refreshed or deleted?

JWTs are signed to verify integrity, **not to conceal payload contents**. Never put identity documents, recovery secrets, or private-life details in tokens simply because tokens have short TTLs.

### 8.3. SCIM and SaaS accounts

Example deactivating a User with SCIM 2.0:

```http
PATCH /scim/v2/Users/app-user-172 HTTP/1.1
Content-Type: application/scim+json
Authorization: Bearer <redacted>

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    { "op": "replace", "path": "active", "value": false }
  ]
}
```

`active=false` typically deactivates per SCIM semantics, though individual providers vary in behavior, capabilities, and session handling. After receiving success, verify actual state, direct groups/roles, API tokens, and the application's data retention policy.

In SCIM, `id` is assigned by the service provider; `externalId` may be supplied by the provisioning client. IAM must retain mappings scoped by `applicationId`/`tenantId` to revoke accurately. Deleting records in SaaS must account for API behavior, data processing agreements, and vendor obligations; **deactivating a User does not mean the SaaS deleted profiles and backups**.

## 9. RBAC/ABAC: retention of entitlements and decision data

**RBAC** uses roles and groups; **ABAC** uses subject, resource, action, and environmental attributes. If permissions rely on `orgUnitId`, `lifecycleState`, `deviceCompliant`, or `approvalTier`, those data points must have adequate freshness.

A simple access decision:

```text
permit when:
    subject.lifecycleState == "active"
    AND subject.orgUnitId == resource.ownerOrgUnitId
    AND action == "read"
    AND environment.deviceCompliant == true
```

On Leaver, `active` must switch to false or policy must equivalently block, even while audit keeps the event that the person **previously** belonged to unit X.

### 9.1. Current rights versus historical evidence

| Data | Used for current decisions? | Usable for audit? |
|---|---|---|
| Active roles/groups | Yes | Yes, via snapshots or events when needed |
| Revoked roles | No | Yes, proves the period during which it was granted |
| Old HRIS attribute versions | No | Yes, explains past decisions |
| Expired entitlement exceptions | No | Yes, proves approval and revocation steps |
| Superseded policy versions | No, not for new decisions | Yes, reconstructs policy at an earlier timestamp |

Never let **retention for auditing** become a **live privilege source**. Architecture should separate the current-entitlement store from event history, restricting consumers and read access.

### 9.2. Privilege duration differs from data duration

A `prod-admin` entitlement may expire at `expiresAt`, while its grant approval record may need longer retention. Upon expiration, the system must revoke the privilege first; only afterward does record retention take over.

Keeping privileges without expirations or owners risks **residual access**. Deleting grant records too early loses the ability to investigate who approved them. Design must solve both.

## 10. Sensitive verification data and credentials

### 10.1. Raw proofing evidence

Document scans, liveness data, and biometric samples/templates can be sensitive and hard to change if exposed. Consider separating:

- **Proofing store:** receives only data needed for the assurance level and stores it under control.
- **IAM lifecycle:** receives `proofingStatus`, `verifiedAt`, a reference ID, and sufficient assurance level.
- **Target apps:** typically learn only that the account is eligible, receiving no raw evidence.

Once the proofing purpose completes, check if any obligation or valid purpose remains to retain originals. If none, schedule deletion and handle copies per policy. Keeping `proofingStatus` in IAM does not mean keeping document photos everywhere.

### 10.2. Authentication secrets are not "archival records"

Passwords, passkey private keys, TOTP seeds, API tokens, refresh tokens, recovery codes, and service secrets must follow separate credential lifecycles.

- User passwords should be stored as verifiers via appropriate password hashing, never in plaintext.
- Passkey private keys normally remain on the user's authenticator; the service stores public-key credentials and required metadata.
- Recovery codes or TOTP seeds must never be exported into IAM/SCIM profiles or logs.
- When an account terminates, revoke/destroy authenticators per system capabilities; do not retain usable tokens merely for logging needs.
- When investigative obligations exist, store **event IDs, secure hashes/identifiers, or needed metadata**, never plaintext secrets.

A policy can keep a record stating "credential X was revoked at time T" after credential material has been erased. Do not conflate those two purposes.

## 11. Retention of service accounts and non-human identities

Service accounts, workload identities, bots, and pipelines lack direct HR lifecycles, yet still require governing **purpose**, **owner**, **review date**, **permissions**, and **credentials**.

Example:

```json
{
  "serviceIdentityId": "svc-billing-report-prod",
  "ownerTeamId": "platform-ops",
  "purposeId": "nightly-billing-reconciliation",
  "environment": "production",
  "resourceScope": ["billing-report-store"],
  "credentialMode": "workload-federation",
  "reviewDueAt": "2027-01-31T00:00:00Z"
}
```

When a service retires:

1. Check dependencies across workloads, jobs, APIs, secrets, and resources.
2. Stop issuing new credentials; revoke keys, tokens, and certificates appropriately.
3. Revoke IAM roles, policies, SaaS access, and data-store rights.
4. Reconcile production components so related services do not break.
5. Retain evidence of ownership, privileges, and revocation decisions for a justified period.
6. Delete registry entries, secret references, and copies with no remaining purpose.

When an individual owner leaves the company, **transfer ownership and review permissions**, rather than automatically deleting a production service in active use. Conversely, never keep a departed individual's personal API key as a long-lived workload credential.

## 12. Designing data states and retention holds

An identity record may have lifecycle states such as `pending`, `active`, `suspended`, `deactivated`, whereas retention has states such as `operational`, `restricted`, `eligible-for-purge`, or `purged`.

```mermaid
stateDiagram-v2
    [*] --> Operational: Identity created
    Operational --> Restricted: Operational purpose ends
    Restricted --> Eligible: Retention rules expire
    Restricted --> Hold: Retention basis / legal hold exists
    Hold --> Restricted: Hold lifted
    Eligible --> Purged: Delete or anonymize + verify
    Purged --> [*]
    note right of Operational
        Account can be active or disabled;
        retention state is an independent axis
    end note
```

For example, an account can already be `deactivated` while retention state remains `restricted` to finish deprovisioning. Never cram everything into one ambiguous flag like `deleted=false`.

### 12.1. Legal holds and retention exceptions

A **legal hold** or justified retention exception temporarily suspends deletion for a **specific data scope**. Record:

- Who requested and who approved.
- Purpose/basis and record categories within hold scope.
- Start timestamp, review criteria, and how the hold lifts.
- Authorized readers and usage restrictions.
- Evidence of hold updates/lifts and impact on purge schedules.

Never apply "legal hold" as an indefinite default label across the entire identity repository. **Holds retain data, not login rights**; revoked credentials must remain disabled.

### 12.2. Handling multiple overlapping rules

A single record may fall under multiple retention obligations. For instance, an audit event may serve both incident investigation and periodic compliance audits. When evaluating eligibility:

- Do not delete while a valid retention obligation remains active.
- Do not let an expired purpose keep accessing the record simply because another purpose still requires retention.
- Restrict permissions to **currently valid purposes**.
- When all retention bases end, execute end-of-lifecycle processing per policy.

Resolve conflicts between deletion policies and retention obligations through owners/privacy/legal rather than mechanically picking the shortest or longest date.

## 13. Retention policy as code: illustrative configuration data

A design can manage retention rules via configuration that is reviewed, versioned, and deployed through controlled pipelines.

```yaml
policyId: iam-identity-retention
version: "2026-11-example"
records:
  - category: application-account-mapping
    purposeIds:
      - account-deprovisioning
      - audit-evidence
    trigger: all-targets-confirmed-deprovisioned
    retentionPeriodRef: iam-mapping-schedule
    allowedReaders:
      - lifecycle-service
      - authorized-audit
    onExpiry: purge
    holdPolicy: scoped-hold-check
    downstream:
      - scim-target
      - reconciliation-store

  - category: raw-identity-proofing-evidence
    purposeIds:
      - identity-proofing
    trigger: proofing-process-completed
    retentionPeriodRef: proofing-evidence-schedule
    allowedReaders:
      - proofing-review-team
    onExpiry: secure-delete
    holdPolicy: scoped-hold-check

  - category: entitlement-decision-evidence
    purposeIds:
      - audit-evidence
      - security-investigation
    trigger: entitlement-decision-recorded
    retentionPeriodRef: access-decision-schedule
    allowedReaders:
      - authorized-audit
      - security-investigation
    onExpiry: purge-or-anonymize
    holdPolicy: scoped-hold-check
```

This is **illustrative YAML** for internal design documentation, not a standard schema and does not prescribe specific statutory periods. In production, bind `retentionPeriodRef` to approved rules, defining time-calculation logic and jurisdictional scope.

### 13.1. Minimum inputs for the retention evaluation engine

```json
{
  "recordId": "account-map-581",
  "category": "application-account-mapping",
  "subjectId": "person-42",
  "purposeIds": ["account-deprovisioning", "audit-evidence"],
  "triggerEventId": "jml-778",
  "triggerAt": "2026-12-01T04:30:00Z",
  "policyVersion": "2026-11-example",
  "holdIds": [],
  "targetAccountId": "app-user-918",
  "targetConfirmationId": "confirm-667"
}
```

`targetConfirmationId` matters because it marks when the target confirmed deprovisioning, not merely when the request was sent. If confirmation is missing, the record must stay in a **discrepancy resolution queue**, rather than being silently purged and closing the ticket.

## 14. Safe retention processing logic example

Pseudo-Java illustrating condition checks before a record qualifies for purge:

```java
enum RetentionDecision {
    KEEP_ACTIVE_PURPOSE,
    KEEP_LEGAL_HOLD,
    KEEP_PENDING_RECONCILIATION,
    KEEP_UNTIL_DEADLINE,
    ELIGIBLE_FOR_PURGE
}

RetentionDecision evaluate(
        IdentityRecord record,
        RetentionPolicy policy,
        Instant now) {

    if (policy.hasActiveHold(record.id())) {
        return RetentionDecision.KEEP_LEGAL_HOLD;
    }
    if (policy.hasOtherActiveRetentionPurpose(record.id())) {
        return RetentionDecision.KEEP_ACTIVE_PURPOSE;
    }
    if (record.isAccountMapping()
            && !record.allTargetsConfirmedDeprovisioned()) {
        return RetentionDecision.KEEP_PENDING_RECONCILIATION;
    }

    Instant deadline = policy.calculateDeadline(record);
    if (deadline == null || now.isBefore(deadline)) {
        return RetentionDecision.KEEP_UNTIL_DEADLINE;
    }
    return RetentionDecision.ELIGIBLE_FOR_PURGE;
}
```

This is **pseudocode to illustrate conditions**, not standalone runnable Java or a legally guaranteed algorithm. A real system needs to:

- Authenticate event sources, policy versions, and tenant scope.
- Re-check policy at **purge execution time**, not just when enqueuing the job.
- Handle concurrent transactions when new holds or late events arrive.
- Distinguish account mapping records stuck in incidents from complete audit evidence.
- Execute deletion/anonymization across all stores and record outcomes.
- Support retries/idempotency, partial failures, reconciliation, and monitoring.

Do not run a raw job like "DELETE WHERE createdAt < now - N days" across the entire IAM database, because `createdAt` is not necessarily the right trigger and the job could wipe mappings needed for an unresolved leaver incident.

### 14.1. Separating eligibility from purge execution

A two-phase approach works well:

1. **Evaluate:** identify eligible records, recording policy version, basis, deadline, holds, and target states.
2. **Execute:** re-verify conditions, delete/anonymize per system plan, reconcile, and record outcomes.

Separating the two phases controls policy changes, prevents race conditions, and supports reviews for high-risk data. If a purge fails in one system, never mark the overall operation as complete.

## 15. Deletion, pseudonymization, and anonymization

### 15.1. Delete does not always remove all copies immediately

Data may reside in:

- Operational databases.
- IdP directories and SaaS targets.
- Data warehouses and CSV exports.
- Caches, search indexes, event streams, and dead-letter queues.
- Logs, traces, monitoring.
- Backups, snapshots, or archives.
- Proofing provider systems and other processors.

Policies must specify deletion or discontinuation capabilities at each location. For backups that cannot edit single records immediately, apply appropriate **retention/expiry, restore controls, and re-application of deletion state**.

### 15.2. Pseudonymization is not yet anonymization

```text
personId = person-42
pseudonym = ref-9c81
lookup: ref-9c81 -> person-42
```

If a reverse lookup table remains or identification is possible by combining other data, the record remains linkable to an individual. Pseudonymization reduces risk yet is not proof of anonymous data.

Do not call data **anonymous** simply because names were removed or emails were hashed. When designing anonymization, evaluate re-identification risk, remaining fields, joinable datasets, and usage purpose.

### 15.3. Tombstones and preventing accidental identity recreation

Occasionally an organization needs a minimal record noting that a subject/account was deleted or disabled, to prevent:

- Stale provisioning events from recreating the account.
- Reusing a revoked ID.
- Backup restores from reviving access.
- Reconciliation from treating stale data as desired state.

A **tombstone** can hold an opaque key, effective timestamp, version number, and relevant decision ID, yet must still have a purpose, access restrictions, and retention. Do not retain tombstones forever without basis.

### 15.4. Cryptographic erasure

Some encryption architectures partition data with dedicated keys, enabling key destruction to render data difficult to recover. Effectiveness depends on key management design, key copies, backups, encryption scheme, and threat model. **Never treat deleting one key as sufficient proof of erasing every data copy** when plaintext exports, tokens, logs, or backup keys still exist.

## 16. Backup, restore, and preventing privilege "resurrection"

Restoring a system from an old snapshot is particularly hazardous in IAM:

- HRIS already marked an employee as departed, yet the old IAM snapshot still shows `active=true`.
- Old SCIM mappings list accounts that had been created.
- Revoked tokens/secrets sit inside the backup as old material or state.
- Pre-Mover permission groups get restored.

### 16.1. Conceptual safe restore

```mermaid
sequenceDiagram
    participant DR as Restore process
    participant DB as Recovered IAM database
    participant SRC as Authoritative lifecycle source
    participant REC as Reconciliation service
    participant APP as IdP / Applications
    DR->>DB: Restore snapshot
    DR->>SRC: Fetch latest JML state and revocation ledger
    SRC-->>DR: Effective events + source versions
    DR->>DB: Re-apply disable/revoke/tombstone/policy
    DR->>REC: Reconcile accounts and permissions
    REC->>APP: Inspect and fix state drift
    APP-->>REC: Confirm per target
    REC-->>DR: Results and errors needing action
    DR->>DR: Open service only under controlled workflow
```

Steps vary by architecture, yet the principle holds: **restored state must be reconciled against lifecycle sources and the latest revocation decisions before permissions take effect**.

### 16.2. Controlled deletion ledger

A **deletion/revocation ledger** preserves deleted or revoked events enough to detect erroneous restoration. The ledger itself can still relate to individuals and requires its own access controls, purpose, and retention. Do not put PII/secrets into the ledger when reference IDs and effective metadata suffice.

## 17. Auditing and proving retention enforcement

Evidence must answer:

- **Who/what** triggered the deletion or hold?
- **Which records**, sources, and tenants were impacted?
- **Which policy version** and purpose applied?
- How were **conditions, deadlines, and holds** evaluated?
- **Which systems** confirmed deletion/anonymization; which still fail?
- **When** did the decision and execution happen?
- **Who approved** exceptions, and when do they expire?

Scoped purge audit event example:

```json
{
  "operationId": "purge-9401",
  "eventType": "identity-data.purge-confirmed",
  "recordCategory": "application-account-mapping",
  "subjectRef": "person-42",
  "targetStore": "iam-mapping-archive",
  "triggerEventId": "jml-778",
  "policyVersion": "2026-11-example",
  "decisionId": "retention-decision-71",
  "confirmedAt": "2027-01-06T03:10:00Z",
  "outcome": "success"
}
```

This is illustrative data and sets no valid timeframe for `application-account-mapping`. Audit events need their own retention and should hold only required metadata, never embedding deleted records inside logs.

### 17.1. Audit trails and deletion events do not conflict

Retaining "deleted record X at time T per policy V" supports accountability even after record X's detailed contents are erased. However, the audit event may still identify a person; protect and retain it for a justified duration.

### 17.2. Never let logs become a second PII store

Avoid:

- Writing full SCIM bodies or sensitive HRIS events.
- Writing access tokens, refresh tokens, TOTP seeds, or private keys.
- Writing identity document numbers into error messages.
- Storing full profiles "for convenient debugging" in telemetry.
- Allowing bulk audit exports without approval.

Use attribute allowlists for logs, redaction, and query permissions paired with controlled investigation workflows.

## 18. Data subject rights and legal/contractual obligations

Rights such as access, rectification, erasure, or restriction of processing may apply differently depending on law, jurisdiction, organizational role, and record type. An erasure request must follow a workflow covering **requester verification, data classification, processing basis, and related retention obligations**.

A workflow may include:

1. Receive request and verify requester authority appropriately.
2. Locate records via permission-controlled identity mappings rather than relying on a single email key.
3. Classify operational, audit, security event, verification evidence, and SaaS replica records.
4. Check retention bases, active purposes, holds, and valid exceptions.
5. Execute deletion/rectification/restriction across each system within applicable timelines.
6. Record minimal outcomes and notify per appropriate procedure.
7. Check backups, vendors, and late-arriving data.

**Never claim all security logs must be deleted immediately on request**, nor assume all logs are exempt from every erasure request. Evaluate applicable regulations and actual purposes.

## 19. Contracts and third-party responsibilities

When HRIS, IdP, cloud, proofing providers, or SaaS apps store identity data, the organization must know **who is primarily accountable**, who acts as processor, which data may be kept, retention limits, and deletion capabilities at the target.

A contract or technical checklist should examine:

| Item | Questions for the recipient |
|---|---|
| **Purpose** | Which functions does the recipient use attributes for? Are they reused for analytics/marketing? |
| **Storage** | Where is data stored, and which replicas and subprocessors are involved? |
| **Deprovision** | Does `active=false` only block login or also invalidate sessions and API keys? |
| **Deletion** | Are there APIs to delete accounts/profiles and derived data? |
| **Retention** | When the contract ends or an account is deleted, how long is data retained per agreement? |
| **Backup** | Do backups have expiration cycles and restore safeguards? |
| **Audit** | Is deletion/disablement evidence and error handling provided? |
| **Security** | Are exports restricted, ACLs, encryption, and support access controlled? |
| **Requests** | How are data subject requests and security incidents supported? |

A target supporting only deactivation without a delete API must be factored into retention design according to vendor reality. Never simulate a "fully deleted" state solely from an HTTP 200 on a disable call.

## 20. Operational observability and metrics to track

| Metric | Meaning | Risk when spiking abnormally |
|---|---|---|
| **Overdue retention records** | Records past deadline lacking a valid retention reason | Residual data, broken purge jobs |
| **Pending deprovision confirmations** | Target accounts lacking revocation confirmation | Residual access |
| **Orphaned accounts** | Accounts unmapped to a valid identity or owner | Cannot govern JML |
| **Stale attribute copies** | Attribute copies lagging behind source | Wrongful authorization on Mover/Leaver |
| **Open retention holds** | Active holds with owners and review dates | Forgotten holds keeping data too long |
| **Purge job error rate** | Deletion/anonymization failure rate per store | Unsynchronized deletion, audit drift |
| **Restored revoked access findings** | Cases where restores recreated revoked privileges | Severe security risk |
| **Downstream deletion acknowledgements** | Targets confirming requested processing | Drift between IAM and SaaS |
| **Sensitive-data-in-logs findings** | Log records containing unauthorized data/secrets | PII/credential leaks via observability |

A system showing "100% purges completed" while SaaS accounts remain active or secrets sit in logs misses the overall goal. Track both **retention compliance** and **deprovisioning completeness**.

## 21. End-to-end scenario: from Joiner to policy-driven deletion

Suppose **Minh** joins the company, later switches departments, and then leaves. Dates in the table illustrate business sequence only, **not mandatory retention durations**.

| Time | Event | Access action | Retention action |
|---|---|---|---|
| 2026-11-01 | Joiner verified and account created | IdP creates subject; SaaS provisioned via SCIM | Keep only needed proofing results/mappings; raw evidence follows separate schedule |
| 2026-11-15 | Mover from Engineering to Finance | Recalculate RBAC/ABAC; revoke unneeded Engineering access | Snapshot old rights in audit, never as live permission source |
| 2026-11-30 | Leaver takes effect | Block IdP; revoke sessions/tokens/keys; disable targets | Account mappings enter deprovisioning and audit scope |
| 2026-12-01 | Final SaaS confirms disable | Reconcile no remaining active accounts or access | Record `lastTargetConfirmedAt`; start/continue relevant retention triggers |
| Afterward | Retention purposes expire | Never restore old account | Check holds, valid obligations, purge/anonymize, and log confirmation |

An open exception may occur: one SaaS has not responded. At that moment IAM must keep resolving residual access without deleting the account mapping and losing visibility. If a legal hold applies to specific audit events, only that scope stays retained; other records whose purposes have ended still require separate evaluation.

### 21.1. Rehire after data reduction

If Minh returns, the system applies the appropriate proofing and identity-linking workflow. If consulting tombstones or mapping history is needed, access to that data must be controlled and purpose-bound. Access revoked during prior employment **does not automatically resurrect**.

## 22. Anti-patterns to avoid

**"On Leaver, immediately DELETE every table."** Wiping all mappings before confirming apps can leave residual accounts impossible to locate. Prioritize blocking access, reconciling, and processing retention by data category.

**"Disabling the IdP means data is deleted."** SCIM users, local accounts, tokens, SaaS profiles, logs, and backups may remain. Run dedicated deprovisioning, session revocation, and deletion processes.

**"To be safe, keep every record forever."** Indefinite storage expands breach impact and violates purpose limitation; establish clear retention schedules, owners, and exceptions.

**"Delete based only on createdAt."** Records use different clocks: event receipt, workflow closure, target confirmation, entitlement expiry, or investigation closure.

**"Pseudonymization equals anonymous data."** Linkability via keys, timestamps, cohorts, or logs can still identify individuals.

**"Audit must save full requests/responses."** Keep only enough metadata to reconstruct decisions and state; do not turn audit into a vault of tokens or documents.

**"Current database deleted means deletion complete."** Backups, search indexes, queues, data warehouses, and third parties may retain copies. Define and verify execution scope.

**"Legal hold keeps all privileges alive."** A hold is solely a condition to retain **data**, not a license to keep login rights or continue using data for expired purposes.

**"Snapshot restore has no JML impact."** Old snapshots can carry active states, roles, or secrets already revoked. Replay and reconcile the latest state.

**"Retention is compliance's job, unrelated to engineering."** Enforcing retention requires schemas, event timestamps, policy engines, workflows, APIs, access controls, backups, monitoring, and reconciliation.

## 23. Retention identity design checklist

| Check question | Recommended evidence |
|---|---|
| Have identity data types been classified? | Inventory by source, store, tenant, consumer |
| Does each category have a clear retention purpose? | Retention schedule and purpose IDs |
| Are time sources and triggers defined? | `effectiveAt`, `confirmedAt`, event ID, policy version |
| Is access privilege separated from data storage state? | Independent lifecycle state and retention state |
| Are sensitive fields restricted? | Attribute contract, allowlists, masked logging |
| Is there a workflow for canceled Joiners? | Revoking accounts, credentials, temporary files |
| Does Mover delete stale rights/claims? | RBAC/ABAC reconciliation and cache invalidation |
| Does Leaver reconcile every target? | Disable/revoke confirmations by account/tenant |
| Are sessions and service secrets handled? | Revocation/rotation logs, owner handoff |
| Is audit history protected from granting live access? | Separation of current state and historical store |
| Do legal holds/exceptions have scope/owners? | Request ID, scope, review, and release |
| Are eligibility criteria checked prior to purge? | Policy decision and condition verification |
| Are SaaS, queues, backups, and warehouses covered? | Data flow map and per-store confirmations |
| Is there an anti-resurrection mechanism after restore? | Revocation ledger, replay events, reconciliation |
| Are purge failures and residual data measured? | Dashboards, alerts, and handling owners |
| Is deletion proven without leaking PII? | Scoped audit events and separate retention |
| Are data subject requests addressed? | Verification, classification, and handling per applicable law |
| Is policy reviewed on system changes? | Versioning, owners, approvals, migration plans |

## 24. Takeaways

**Retention identity** governs the identity data lifecycle from collection until purpose expiry, with appropriate retention durations and end-of-life actions per data layer. Avoid applying a single deletion rule across HRIS profiles, proofing, IdP, SSO, SCIM mappings, entitlements, audit, secrets, and service data.

In **Joiner**, keep only evidence and attributes needed for verification, account provisioning, and auditing. In **Mover**, old privileges and claims must expire even while history remains retained under control. In **Leaver**, rapidly block and revoke all access paths, reconcile targets, and process remaining data per purpose, retention obligations, and purge schedules. For service accounts, always manage ownership, credentials, and privileges alongside record retention.

A resilient design answers four questions per record: **"Why keep it?"**, **"Until when?"**, **"Who may use it while retained?"**, and **"How do we prove access was revoked and data processed everywhere relevant?"**

### References

- [GDPR, Article 5](https://gdpr-info.eu/art-5-gdpr/) — reference for how one legal framework expresses *storage limitation*, *purpose limitation*, and *data minimization*; applicability must be assessed separately.
- [GDPR, Article 17](https://gdpr-info.eu/art-17-gdpr/) — reference for the right to erasure and related conditions/exceptions within that framework.
- [IETF RFC 7643 — SCIM Core Schema](https://www.rfc-editor.org/rfc/rfc7643) — definitions of User, Group, `id`, and `externalId` attributes.
- [IETF RFC 7644 — SCIM Protocol](https://www.rfc-editor.org/rfc/rfc7644) — resource management, PATCH, update, and delete per implementation capabilities.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html) — ID tokens, subject identifiers, claims, and federation.
- [NIST Digital Identity Guidelines](https://pages.nist.gov/800-63-4/) — guidance on identity proofing, authentication, and federation.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — designing audits/logs while reducing sensitive data.
