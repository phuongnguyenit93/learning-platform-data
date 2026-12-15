# Privacy IAM review: Inspecting privacy in identity lifecycle management

> **Chapter:** Privacy and identity  
> **Module:** `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`  
> **Context:** Identity lifecycle management under **Joiner–Mover–Leaver (JML)**, from proofing, account creation, and provisioning to reviews and revocation on role changes. This lesson links **Identity Provider (IdP), SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and reducing **residual access**.  
> **Objective:** Learn how to plan, execute, and evidence a **privacy IAM review** grounded in data and technical proof, spot discrepancies, assess risk, and verify remediation actions.

## 1. What is a privacy IAM review?

A **privacy IAM review** is a structured assessment checking whether personal identity data is **collected, shared, used, protected, retained, and handled upon purpose expiry** in line with policies, contracts, and applicable obligations. The review scope covers not only user profiles, but also **identity data flows** and **access permissions** that could expose or misuse data.

A typical review must answer:

1. Which **types of identity data** does the system process, for which subject groups, and for what purposes?
2. Where does data originate, which apps receive it, who can view it, and is it reused for other purposes?
3. Does the Joiner–Mover–Leaver workflow **create, update, and revoke** the right permissions, at the right time, on the right accounts?
4. Do the IdP, SSO tokens, SCIM, and RBAC/ABAC policies transmit or consume **more attributes than necessary**?
5. Do logs, exports, service accounts, target systems, and backups retain excessive data or credentials?
6. Is there inspection evidence and verified remediation for every discrepancy?
7. When an incident or data-rights request occurs, can the organization **locate the right person and fulfill within proper scope**?

For example: a work-management app needs an account ID and display name. If a SCIM connector also sends birth date, ID document number, or termination reason, that is a finding needing evaluation even without signs of attacker access. A review checking only "SSO works" misses that risk.

### 1.1. Privacy review differs from related activities

| Activity | Primary question | Intersection with IAM |
|---|---|---|
| **Access certification / access review** | What privileges does this person currently hold, and are they still needed? | Checks excess privileges and residual access |
| **Security assessment** | What vulnerabilities, misconfigurations, or attack paths exist? | Credentials, tokens, policies, sessions, audits |
| **Privacy IAM review** | Is identity data processed properly for purpose, recipients, scope, retention, and individual rights? | Entire JML, IdP, provisioning, logs, and replicas |
| **DPIA / data protection impact assessment** | What risks does planned processing pose, and what safeguards exist? | May be required before major changes depending on applicable law |
| **Compliance audit** | Are specific framework controls/evidence satisfied? | Consumes substantial evidence from privacy reviews |
| **Incident response** | When harm happens, how do we contain and remediate? | Reviews reveal gaps and feed response readiness |

A passing access review **does not prove** attribute syncing is minimized. Strong data encryption **does not prove** data is used within purpose. Distinctly scoped checks must work together.

### 1.2. Expected outputs

Post-review, accountable owners must have:

- A map of data and consumers by identity type, application, and tenant.
- Approved purpose catalog and attribute contracts.
- Test results backed by **observable evidence**.
- A findings list ranked by risk, with owners, deadlines, and remediation steps.
- Confirmation that changes were enforced at sources and target systems.
- Explicitly documented residual risks signed off by authorized decision-makers.
- Re-inspection schedules or triggers when systems, data flows, or regulations change.

A review is never complete merely because a checklist has "Yes" ticked down every row.

## 2. Defining boundaries: which identity data is in scope?

In IAM, an individual's data spans multiple technical domains. One `personId` in the identity registry can link to an IdP account, a SAML account, a SCIM User, separate admin accounts, cloud roles, MFA history, and numerous audit events.

```mermaid
flowchart LR
    HR["HRIS / authoritative identity source"] --> CORE["IAM core<br/>Joiner–Mover–Leaver"]
    PROOF["Identity proofing"] --> CORE
    CORE --> IDP["IdP / SSO<br/>claims, sessions"]
    CORE --> SCIM["SCIM provisioning<br/>User / Group"]
    CORE --> PDP["RBAC/ABAC policy engine"]
    IDP --> APPS["SaaS and applications"]
    SCIM --> APPS
    PDP --> APPS
    CORE --> AUD["Audit / monitoring"]
    IDP --> AUD
    APPS --> AUD
    AUD --> BI["Analytics / reporting"]
    CORE --> MAP["Account mapping / reconciliation"]
```

Every arrow is a **flow to inspect**: source, data, recipient, purpose, protocol, permissions, freshness, logs, and retention. A diagram naming systems without **field lists and purposes** is insufficient for a privacy review.

### 2.1. Classifying data for inspection

| Type | Examples | Risks to check |
|---|---|---|
| Core identity | `personId`, name, email, lifecycle state | Right person, non-reusable IDs, replica limits |
| Organizational attributes | `orgUnitId`, `managerId`, relationship type | Authoritative source, freshness, usage rights |
| Identity proofing | Evidence, verification result, assurance level | Are originals needed, who views, how long kept |
| Authentication | Password verifiers, MFA enrollment, recovery metadata | No secret leaks, controlled resets |
| SSO/federation | OIDC claims, SAML attributes, `iss` + `sub` | Client-specific release, avoid unneeded cross-linking |
| SCIM | `id`, `externalId`, `userName`, `active`, groups | Just-enough attribute sync, right tenant/target |
| Entitlements | Roles, groups, privileges, approvals | Over-broad access, residual access, RBAC/ABAC accuracy |
| Access activity | Login times, IPs, devices, session state | Individual tracking, retention, monitoring purpose |
| Security/audit evidence | Decisions, source versions, outcomes | Adequate traceability without a second PII vault |
| Service identities | Workload ID, human owner, client secret ref | Human owner PII, workload secrets and permissions |
| Derived/analytics | MFA KPIs, risk signals, scores, pseudonyms | Re-identification, purpose drift, inferred data |
| Copies | Caches, CSVs, queues, backups, vendor exports | Stale data, access controls, non-compliance with retention |

**Personal data is not just names and emails.** An opaque subject ID, an IP paired with timestamps, or an entitlement list can link to a real person if the organization or recipient holds mapping means.

### 2.2. Data subject cohorts

Examine at least the cohorts in actual scope:

- Regular employees, probationers, candidates, or Joiners lacking accounts yet.
- Contractors, interns, partner staff, invited users.
- Role-changers, leavers, rehires.
- Service account owners and approvers.
- People referenced in logs/approvals: managers, reviewers, operators, customers.

Never sample only "active employees," because severe risks often hide in **canceled Joiners** or **Leavers with leftover accounts**.

## 3. Review basis and criteria must be clearly defined

A privacy review must not start with "are we GDPR-compliant?" and apply random checklists. Define:

1. **Review objective:** harden JML controls, prepare SSO launch, assess a new SaaS, periodic check, or remediate findings.
2. **Accountable entities:** which organization decides processing purposes/means, which systems act as processors/vendors under applicable context.
3. **Jurisdictions and contracts:** which laws, regulations, policies, or standards genuinely apply.
4. **Subject cohorts and data types:** concrete review scope.
5. **Specially protected data:** proofing, biometrics, private info, tokens, privileged roles.
6. **Acceptable evidence:** configs, records, events, logs, reconciliation outputs, target confirmations.
7. **Review limitations:** unconnected systems, unlogged events, unresponsive vendors.

Personal data rights, notification duties, retention periods, and DPIA requirements **differ across jurisdictions**. Engineering provides evidence, while privacy/legal owners determine and approve assessments under actually applicable rules. This lesson provides technical methodology, not legal advice.

### 3.1. Distinguish two types of assessment

- **Design review:** does the design have proper field-release policies, access controls, retention, and runbooks?
- **Operating effectiveness review:** is that policy **enforced in reality** with evidence?

For example, a doc stating "Leavers must lose access within an internal SLA" is design evidence. Inspecting **HRIS event timestamps, IdP disable times, and per-SaaS confirmations** evaluates actual operating effectiveness.

## 4. Review timing and triggers

Combine **periodic reviews** with **event-driven reviews**. Avoid assigning one absolute cadence to all data; choose schedules by sensitivity, technical change, and applicable duties.

| Trigger | New risk | What to review |
|---|---|---|
| Adding IdP/SaaS/SCIM connector | New recipient and data replicas | Data contract, field mapping, retention, vendor |
| Changing HRIS schema or custom attributes | New fields auto-synced | Allowlists, purposes, sensitive data |
| Adding OIDC/SAML client | Claims/NameID potentially over-shared | Client-specific release, scope, issuer/sector |
| Changing RBAC/ABAC policies | New or expanded permissions | Attribute provenance, least privilege, SoD |
| Upgrading recovery/MFA | New proofing/recovery data | Secret lifecycle, helpdesk, logs |
| Changing JML workflows | Events/effective times/revocation may drift | Canceled Joiner, Mover, Leaver, rehire |
| Incident or near miss | Insufficient controls | Root cause, replay, and verification |
| Vendor changes contract/subprocessors | Purpose, storage region, recipients change | Transfers, retention, request handling |
| Launching analytics/AI | Reusing logs/identity profiles | Purpose limitation, anonymization, access |
| Backup restore or DR change | Risk of resurrecting privileges | Revocation replay and reconciliation |
| DSAR or erasure failure | Missing identity resolution and sources | Discovery, scope, retention, exports |
| Access/retention review due | Privileges and data may no longer be needed | Access certification, deletion schedule |

**Principle:** adding a column in HRIS must never automatically push that field to every SaaS. Every data-flow change needs a pre-release checkpoint.

## 5. Planning and scoping reviewers' own privileges

A review team may include IAM engineers, IdP owners, HRIS owners, app/SaaS owners, SOC, privacy, legal/compliance, and audit. Depending on scale, one person can hold multiple roles, yet separate clearly:

| Role | Responsibility |
|---|---|
| Review lead | Scope, schedule, methodology, evidence governance |
| IAM/JML engineer | Desired/actual identity state, account mappings, events |
| IdP/SSO owner | Claims, federation, MFA, sessions, recovery |
| SCIM/application owner | Target fields, accounts, group memberships, local access |
| Privacy owner | Purposes, subject rights, data categories, impacts |
| Legal/compliance | Statutory criteria and applicable exceptions |
| SOC/audit | Logs, incident evidence, privileged monitoring |
| Service owner | Workload identities, secrets, owner handoffs |
| Remediation owner | Fix, verify, and operationalize |

### 5.1. Limiting reviewers' own access

A privacy review **must not create a new privacy incident**:

- Use dedicated accounts and scoped/ticket/case access during inspection.
- Prefer filtered views, reference IDs, and stats; avoid full database exports.
- Never pull plaintext tokens, recovery codes, private keys, or proofing scans unless strictly required.
- Separate permission to read configs from permission to alter production policies.
- Restrict where evidence sits, retention limits, and who may export.
- Audit sensitive-data reads performed by reviewers.
- When real data is required for reproduction, obtain approval and proportionate safeguards.

Reviewer audit trails can themselves be personal data; they require dedicated purposes, read permissions, and retention.

## 6. Six-phase methodology: from scope to finding closure

```mermaid
flowchart TD
    P["1. Plan<br/>scope, policy, owner"] --> I["2. Inventory<br/>subjects, systems, flows"]
    I --> D["3. Design review<br/>purposes, contracts, controls"]
    D --> T["4. Technical tests<br/>samples, negative cases"]
    T --> F["5. Findings<br/>risk, evidence, owners"]
    F --> R["6. Remediation + retest<br/>accept/reopen"]
    R --> M["Continuous monitoring"]
    M -. "New trigger" .-> P
```

### Phase 1: Plan

Lock systems, identity cohorts, review window, applicable criteria, PASS/FAIL standards, access rights, and limitations. Example goal: verify whether all Leavers across three tenants in the period were disabled in the IdP and mandatory apps.

### Phase 2: Inventory

Catalog systems and data flows: HRIS → IAM → IdP/SCIM → SaaS, alongside logs, data warehouses, vaults, and backups. Record custodians, data categories, purposes, retention, and recipients.

### Phase 3: Design review

Inspect policies, approval records, data contracts, client claim mappings, schema allowlists, DSAR workflows, incident runbooks, retention schedules, and vendor relationships.

### Phase 4: Technical tests

Run read-only queries, inspect live configs, compare desired vs. actual state, and run **positive, negative, error, and out-of-order test cases** in appropriate environments. Never mark PASS based solely on paper policies.

### Phase 5: Findings

Document each finding with **observed condition**, **failed criterion**, **risk**, **scope**, **evidence reference**, **owner**, **temporary containment**, and **remediation plan**.

### Phase 6: Retest and monitoring

After fixing policies, connectors, or workflows, retest at source and target; verify JML did not break. Residual risk findings must have an approving owner and review date if accepted.

## 7. Building an inspectable data inventory

Each data flow should be described concretely:

| Field | Question to answer |
|---|---|
| `dataFlowId` | Which flow? Does it have a version/owner? |
| `sourceSystem` | Which system creates and holds authority over fields? |
| `destinationSystem` | Who receives data, in which tenant and trust zone? |
| `subjectTypes` | Employees, contractors, customers, or service owners? |
| `fields` | Field names, data types, sensitivity classification? |
| `purposeId` | Processed for what, and is it approved? |
| `protocol` | OIDC, SAML, SCIM, API, event bus, or export? |
| `accessPolicy` | Who can read/edit/export; what are service permissions? |
| `retentionPolicyRef` | Retention trigger, duration, deletion, and backups? |
| `downstreamProcessors` | Do recipients forward or create copies? |
| `auditAndIncidentOwner` | Who inspects, detects, and responds to incidents? |
| `reviewedAt` | When last checked, and re-review triggers? |

### 7.1. Illustrative data contract

```yaml
dataFlowId: hris-to-iam-provisioning-v2
ownerTeam: identity-platform
sourceSystem: workforce-hris
destinationSystem: iam-lifecycle
purposeId: account-provisioning
subjectTypes:
  - employee
  - contractor
fields:
  - name: personId
    reason: "Stable identity linkage"
  - name: lifecycleState
    reason: "Determine ongoing account eligibility"
  - name: effectiveAt
    reason: "Apply accurate JML timing"
  - name: orgUnitId
    reason: "Compute baseline access per policy"
excludedByDefault:
  - personalHealthDetails
  - identityDocumentImage
  - terminationReasonDetail
downstreamPolicyRef: iam-attribute-release
retentionPolicyRef: iam-lifecycle-records
reviewTriggers:
  - source-schema-change
  - new-application
  - new-purpose
```

This is an **internal schema example**, not a standard SCIM or OIDC format. Retention limits, processing bases, sensitivity classes, and subject rights must link to actual policies.

### 7.2. Evidence for a flow

Do not store only mapping documentation. Inspect **restricted/redacted payloads** or schema logs of real events in an appropriate environment; compare actual fields against allowlists. If a new unapproved field appears, the flow must not release it automatically.

## 8. Reviewing purpose and necessity of every field

Three vital questions:

1. **Why collect it?** Is there a specific purpose and owner?
2. **Does the consumer genuinely need raw values?** Can verification outcomes or entitlements replace them?
3. **When the purpose ends, how do data and processing rights change?**

| Raw data | Potentially valid purpose | Lower-disclosure share when sufficient |
|---|---|---|
| Document scan | Proofing | `identityVerified` + assurance level and reference |
| Date of birth | Age eligibility check | `ageRequirementMet=true` from trusted source |
| Org details | App access provisioning | App-scoped entitlements |
| Manager info | Approval routing | Specific `approverId` needed for workflow |
| Detailed login history | Anomaly detection | Aggregated stats when only reporting |
| Termination reason | Dedicated HRIS dossier | `lifecycleState=leaver` or operational priority level |
| All user groups | Per-app authorization | Only groups/claims belonging to the specific client |

A **derived attribute** can still be personal data if linkable to a person. For example, `identityVerified=true` is not "anonymous"—merely **lower disclosure**.

### 8.1. Inspecting secondary use

If security logs originally collected to detect unauthorized access are requested by another unit to evaluate employee productivity, the review must flag this as a **new purpose**. Never legitimize it because "we already have the logs." Require privacy/legal evaluation of purpose, basis, compatibility, notice, and impact per applicable rules.

## 9. Reviewing Joiner: from proofing to initial provisioning

**Joiner** may begin before an individual holds an IdP account. The flow can handle more sensitive data than later stages because of identity proofing.

### 9.1. Control points

| Control | How to verify | Evidence |
|---|---|---|
| Authoritative identity source | Does `personId` originate from approved source? | Source event, version, mapping |
| Risk-aligned proofing | Is raw data in a segregated store, releasing only needed results? | Attribute contract, ACLs, retention |
| Duplicate account prevention | Is uncertain identity matching detected? | Joiner exception cases |
| Minimal provisioning | Do apps receive only needed fields? | SCIM payload/schema allowlists |
| Default privileges | Are there over-broad groups or default admin grants? | RBAC policy, generated entitlements |
| MFA/recovery | Can helpdesk read secrets or reset lacking verification? | Workflow, permission tests |
| Pre-provisioning | If Joiner cancels, are invitations/accounts revoked? | Cancel events, target confirmations |
| Auditing | Are decisions linked to target outcomes? | Correlation IDs, outcomes |

### 9.2. Key negative tests

- Unverified employee requesting privileged access: **denied** per policy.
- HRIS adds `nationalId`: **not auto-exported** to SaaS.
- Joiner with a previously used email: **not mislinked** to old identity.
- Canceled onboarding: **no active accounts/credentials** remain at targets post-processing.
- Client requests proofing scans without purpose: **not granted**.

Testing only "normal Joiner creates account successfully" is insufficient for privacy.

## 10. Reviewing Mover: role changes must revoke old privileges

When employees change departments or roles, top risks are **privilege accumulation** and stale authorization data.

Example employee transferring from Support to Finance:

| Component | Before state | Expected post-Mover |
|---|---|---|
| `orgUnitId` | `support` | `finance` at exact `effectiveAt` |
| Support group | Active | Revoked when purpose ends |
| Finance group | Absent | Granted per policy and approval |
| SSO claims | Held Support role | Refreshed/scoped when policy changes |
| SaaS local roles | Possibly granted directly | Reviewed, none left lingering |
| Entitlement history | Recorded past roles | Stored under control, never live privilege |

### 10.1. Tests to run

1. Pull source event with version and effective date.
2. Compute **desired entitlements** from active role/ABAC policies.
3. Read **actual entitlements** at IdP, SaaS, cloud, and direct grants.
4. Compare per resource, not solely by group ID.
5. Handle caches/tokens carrying old claims per risk requirements.
6. Verify handover exception access has owner, scope, and expiry.
7. Confirm apps stop receiving unneeded organizational attributes.
8. Verify evidence that old permissions were revoked.

**Sample finding:** the system removed the Support group in the IdP, yet the SaaS kept local role `support-data-viewer`. This indicates residual access creating privacy risk even though IdP reports look clean.

## 11. Reviewing Leaver: revocation, reconciliation, and residual data

**Leaver** is the acid test of IAM lifecycle accuracy. Someone may be disabled in the IdP while retaining API tokens, local accounts, or app sessions.

### 11.1. Access paths to cover

- IdP/SSO and sessions/refresh tokens.
- SCIM User/Group apps, directly granted permissions, local sessions.
- VPN, SSH keys, cloud roles, repository PATs, secrets.
- Dedicated admin accounts of the same person.
- Secondary SaaS tenants or non-SCIM apps.
- Devices and offline data per organizational policy.
- Service accounts using the Leaver's personal credentials.
- Accounts restored from backups after revocation.

```mermaid
flowchart TD
    HR["HRIS: Leaver effective"] --> IAM["IAM: resolve personId and targets"]
    IAM --> BLOCK["Block IdP and appropriate credentials"]
    BLOCK --> TARGET["Disable/revoke each application"]
    TARGET --> CONF{"All targets confirmed?"}
    CONF -- "No" --> EX["Exceptions, retry, owner, alert"]
    EX --> CONF
    CONF -- "Yes" --> REC["Reconcile actual vs desired"]
    REC --> RET["Keep minimal audit/mappings per retention"]
    RET --> END["Purge/restrict when purpose and duties end"]
```

### 11.2. How to evaluate

Never mark PASS merely for sending a SCIM PATCH or setting `active=false` at one spot. Confirm **target state**, sessions/credentials, and direct rights per system capabilities.

If a target lacks read-back or logging, record **limitation/unknown** and compensating controls; never turn "missing evidence" into "confirmed."

### 11.3. Reviewing remaining data

Post-deprovisioning, ask:

- Which mappings must stay to prevent account reactivation or support audits?
- Does raw proofing evidence retain any purpose?
- How long are logs and app profiles kept per law and contract?
- Account is disabled, yet what copies does the SaaS retain?
- Are processes in place to prevent backup restores from reviving old privileges?
- Is there a privacy access request channel for former staff without reopening SSO?

**Revoking access** and **erasing data** are independent goals; both require proof at appropriate times and scopes.

## 12. Reviewing IdP, OIDC, and SAML: minimizing claims and cross-linking

The IdP holds many attributes, yet relying parties are not entitled to all of them by default.

### 12.1. OIDC: client–claim matrix

| Example client | Need | Evaluated claims |
|---|---|---|
| Internal docs | Auth and doc read rights | Mandatory protocol claims and scoped rights |
| Notification app | Send work emails | Subject and email when needed |
| Access review portal | Confirm reviewer | Subject, reviewer role, assignments |
| Proofing service | Specialized verification workflow | Contract-specific fields; never broadcast to all clients |

During review, check:

- Are `iss`, `sub`, `aud`, `exp`, `iat`, and protocol/flow rules accurate?
- Is releasing `email`, `name`, `groups`, `phone_number`, or `address` based on per-client need?
- Are documents, biometrics, recovery codes, or private details placed in JWTs?
- Do audience and scope prevent cross-app token reuse?
- Are sessions, refresh tokens, and revocations risk-appropriate?
- Are tokens written to URLs, gateway logs, telemetry, or tickets?

**Signed JWTs do not protect payload confidentiality via encryption.** Never assume PII inside tokens is hidden merely because the signature validates.

### 12.2. Pairwise subjects and SAML NameID

Where reducing cross-app data correlation is needed, consider scoped subject identifiers. In OIDC, **sector-based pairwise subject identifiers** reduce cross-matching; they **do not anonymize users**, because the IdP still knows mappings and relying parties may receive other identifying details.

For SAML, inspect `NameID`, attribute statements, Service Provider-scoped identifiers, and local profile storage permissions. A signed SAML assertion does not automatically encrypt all attributes.

### 12.3. Testing attribute changes

When Mover changes `orgUnitId` or Leaver disables an account, do apps keep using old sessions/local claims? Reviews must inspect actual sync/session paths, not solely token TTL configs.

## 13. Reviewing SCIM: which attributes actually reach apps?

SCIM 2.0 provides User/Group schemas and protocols for create, update, and disable. In SCIM:

- `id` is the resource ID issued by the service provider.
- `externalId` can be supplied by the client as a linking key.
- `userName` is a required User attribute in the Core Schema.
- `active` commonly represents account status.

### 13.1. Minimal payload example

```http
POST /scim/v2/Users HTTP/1.1
Content-Type: application/scim+json
Authorization: Bearer <redacted>

{
  "schemas": ["urn:ietf:params:scim:schemas:core:2.0:User"],
  "externalId": "p-418",
  "userName": "user-p418",
  "active": true
}
```

This example works only if the app accepts alias-style usernames. Some apps require email or other attributes; document such requirements in the data contract rather than enabling full HRIS mappings by default.

### 13.2. SCIM test suite

| Check | Passes when |
|---|---|
| Field allowlist | Only approved fields are sent |
| Tenant and account mapping | Source identity points to exact target account, no tenant mix-up |
| Group scope | Only app-needed groups, not the entire directory |
| Authentication secret | Provisioning bearer tokens never logged |
| Mover update | Accurately adds and **removes** groups/privileges |
| Leaver deactivation | Target confirms status and related access paths |
| Retry/idempotency | Never spawns duplicate accounts or re-enables old ones |
| Out-of-order events | Source version/effective state stops stale events from overwriting |
| Logging | Full PII payloads omitted when unnecessary |
| Vendor retention | Plan exists for recipient copy retention/deletion |

**Negative test:** add a new column to HRIS, then confirm SCIM payloads **do not change** until the approved data contract is updated.

## 14. Reviewing RBAC/ABAC and privileged access through a privacy lens

Inspect privileges to read personal data, alter identity attributes, and **export data** across every layer:

| Layer | Questions |
|---|---|
| HRIS/IAM database | Who can read profiles, roles, history, and export? |
| IdP admin | Who can alter MFA, recovery, claims, account status? |
| Provisioning service | Can it write to every app or is it scoped? |
| SaaS app | Can local admins or direct grants bypass IAM policies? |
| Policy decision point | Do attributes come from authoritative sources and remain fresh? |
| Helpdesk | Can they view raw proofing data or recovery secrets? |
| Audit/SIEM | Can anyone query every employee's behavior? |
| Data warehouse | Is personal profile access occurring outside reporting purposes? |

### 14.1. ABAC using accurate, minimal data

```text
permit(subject, action, resource, context) if:
    subject.lifecycleState == "active"
    AND subject.entitlements contains "case-reviewer"
    AND subject.orgUnitId == resource.ownerOrgUnitId
    AND context.deviceCompliant == true
```

This policy does not need document IDs, birth dates, or full HR dossiers. Yet `lifecycleState` and `orgUnitId` must originate from trusted sources and stay current.

### 14.2. Negative privilege and SoD tests

- Can regular users read proofing evidence tables?
- Can helpdesk reset MFA and self-approve for admin accounts?
- Can reviewers approve requests they created themselves when policy forbids it?
- Can operators open another tenant's data by swapping `tenantId`?
- Do APIs enforce permissions on the backend rather than just hiding UI buttons?
- Can a client spoof `purposeId=security-monitoring` to fetch extra fields?
- Does break-glass access have an owner, expiry, reason, and audit?

Purposes inside requests **must never be trusted solely because clients declare them**. Bind them to verified workload/client identities and workflow contexts.

## 15. Reviewing service accounts and non-human identities

Service accounts and workload identities are not humans, yet they can process huge volumes of personal data and carry human owner metadata.

| Item | Inspection points |
|---|---|
| Service identity registry | `serviceIdentityId`, purpose, owner team, environment |
| Owner person | When an owner is Leaver/Mover, is accountability transferred? |
| API keys/client secrets | Valid past needed timeframes, or leaked in logs/repos? |
| Workload federation | Are issuer/audience/subject trusts overly broad? |
| Entitlements | Over-broad `read-all-users` or `global-admin` beyond purpose? |
| Secret rotation | Are old-key revocation workflows defined and tested? |
| Expiry/review | Periodic reviews of owners, resources, policies? |
| Decommissioning | How are credentials, rights, and metadata/copies handled? |

### 15.1. Well-structured service registry record

```json
{
  "serviceIdentityId": "svc-report-prod",
  "ownerTeamId": "platform-operations",
  "purposeId": "scheduled-access-report",
  "environment": "production",
  "allowedResources": ["access-report-store"],
  "credentialMode": "managed-workload-identity",
  "reviewDueAt": "2027-01-31T00:00:00Z"
}
```

No private keys sit in the registry. If secrets must be stored, use dedicated systems with access controls, rotation, and auditing. Renaming a service account does not reduce the validity of an exposed credential.

### 15.2. Testing Leaver connections

If a bot's creator resigns, **never auto-delete production bots** while business dependencies remain; transfer ownership, review secrets, and strip personal PATs from workflows. An unowned service account post-departure is a finding requiring resolution.

## 16. Reviewing proofing, MFA, and account recovery

Verification and recovery stages handle data capable of severe harm if leaked.

### 16.1. Proofing

Check:

- Is collecting raw evidence required for the assurance level and purpose?
- Where do originals live, and who can read and export?
- Do IAM/IdP receive only `proofingStatus`, `verifiedAt`, assurance level, and reference when sufficient?
- Are document images, liveness samples, or biometric templates copied into logs/tickets?
- Are retention, deletion, backups, and proofing-vendor contracts in place?

A proofing outcome can suffice to activate accounts; **every SaaS does not need document scans**.

### 16.2. MFA and credential recovery

| Component | Risks to review |
|---|---|
| Passwords | Stored as secure password verifiers instead of plaintext? |
| TOTP seeds | In protected stores, or leaked in logs/exports or readable by support? |
| Recovery codes | Protected, single/limited-use, not arbitrarily re-displayed? |
| Passkeys/WebAuthn | Does app store only needed public-key credentials/metadata? |
| Helpdesk resets | Requester verification and social-engineering controls present? |
| Sessions | Properly invalidated on logout, Leaver, or incident? |
| Secret stores | Scoped access, auditing, and lifecycle enforced? |

Never demand users upload fingerprint scans to an app just to "enable passkeys": devices authenticate users locally while the app verifies cryptographic signatures without receiving raw biometrics.

## 17. Reviewing logs, auditing, observability, and exports

IAM needs audits to answer who granted access, when, under which policy, and how it was revoked. Yet logs can become an **uncontrolled replica of personal data**.

### 17.1. Minimal audit event

```json
{
  "eventId": "evt-7724",
  "correlationId": "jml-588",
  "occurredAt": "2026-11-23T03:20:00Z",
  "subjectRef": "p-418",
  "actorRef": "iam-lifecycle-service",
  "action": "account.deactivated",
  "targetApplicationId": "tasks-app",
  "policyVersion": "jml-policy-v5",
  "outcome": "confirmed",
  "targetConfirmationId": "confirm-881"
}
```

This event supports traceability without carrying IDs, detailed termination reasons, OTPs, or bearer tokens. `subjectRef` remains potential personal data because internal mappings exist.

### 17.2. Commonly missed locations

- Reverse proxy access logs and authorization headers.
- Distributed tracing capturing full HTTP request/response bodies.
- Application error messages, debug dumps, and crash reports.
- Dead-letter queues holding HRIS events or SCIM payloads.
- BI dashboards, CSV exports, ticket attachments, and screenshots.
- Log backups/snapshots.
- Third-party observability services receiving out-of-contract data.

### 17.3. Tests

1. Send a test request with a dummy token and verify the token never writes to logs.
2. Trigger a SCIM validation error; confirm error logs record only field codes and request IDs.
3. Verify who can query logs by subject/time range and run bulk exports.
4. Inspect retention of operational logs, security logs, and audits by **distinct purpose**.
5. Verify whether pseudonym reverse lookups in logs require cases/approvals/auditing.
6. Check aggregated reports for size-one cohorts.

Never feed real production credentials into log tests; use unusable dummy values in controlled environments.

## 18. Reviewing retention, deletion, and anti-resurrection controls

A **retention review** differs from checking active accounts. When someone departs, the organization may need to revoke accounts immediately while retaining certain valid audit evidence; conversely, raw proofing evidence must not be kept indefinitely simply because audit keeps an outcome code.

### 18.1. Required retention table

| Record | Usable trigger | End of life |
|---|---|---|
| Proofing evidence | Proofing workflow completed/canceled | Delete or restrict per actual rules |
| SCIM account mapping | Deprovision confirmed across all targets | Keep minimally, then process per schedule |
| Current entitlements | Role change, expiry, Leaver | Revoke from active enforcement policy |
| Historical entitlements | Decision concluded | Keep evidence per purpose and deadline |
| Login/security events | Event time or policy milestone | Delete/aggregate/restrict when purpose ends |
| Sessions/credentials | Logout, expiry, revoke, incident | Invalidate and destroy unneeded material |
| Service registry | Workload decommissioned | Close owner/secrets/rights; keep time-bound evidence |
| DSAR exports | Response package delivered | Destroy or expire download per policy |
| Backups | Snapshot/backup schedule milestone | Expire and govern restores |
| Incident evidence | Case closure or related retention duties | Scoped holds and handle when permitted |

Never assign one fixed statutory period across all columns; require **policy owners and bases**. One record may fall under overlapping obligations; resolve conflicts through privacy/legal owners.

### 18.2. Legal holds

Reviews verify legal holds include:

- Concrete data scope, rationale, and approver.
- Start timestamp, review schedule, and lift criteria.
- Restricted access during hold period.
- Prohibition on reusing held data for expired purposes.
- Prohibition on restoring logins or credentials due to a hold.

### 18.3. Backups and restores

An old restore can revive `active=true`, groups, or revoked credentials. During reviews, **rehearse or inspect drill evidence**:

1. Restore into an isolated zone where appropriate.
2. Pull the latest source JML state and revocation ledger.
3. Reapply active revocation/deletion events.
4. Reconcile IdP and target applications.
5. Verify no revoked privileges resurrected before opening access.

Well-encrypted backups never replace checking privilege state post-restore.

## 19. Reviewing pseudonymization, anonymization, and analytics data

**Pseudonymization** is not **anonymization**. Opaque IDs, pairwise subjects, or email hashes can still link back to real people through mappings, timestamps, rare roles, or external sources.

### 19.1. Reviewing an IAM dashboard

Suppose a dashboard needs only monthly MFA adoption rates. Ask:

- Does `personId` need to leave the computation zone?
- Can we output `month`, `orgGroup`, `eligibleUsers`, and `mfaUsers` instead of per-person records?
- Could overly small cohorts reveal an individual?
- Do filters and repeated exports allow differencing to deduce individuals?
- Do CSVs, caches, or traces contain raw identity data?
- Who can export, and is data reused for other purposes?

### 19.2. Hashing does not anonymize emails

`SHA256(email)` is vulnerable to dictionary matching because emails are guessable. HMAC with a secret key and scoping supports better **pseudonymization** in certain workflows, yet **does not guarantee anonymity** and requires key governance, purpose, linkability checks, and retention.

If only aggregated numbers are needed, never output user identifiers in the first place.

## 20. Reviewing data subject rights and DSARs

A review must check whether the organization can fulfill individual data requests under **applicable legal criteria**, even before an account is issued or after Leaver.

### 20.1. Rights and capability map

| Common request | IAM check |
|---|---|
| Data access | Is identity resolution by `personId` and account mappings working? |
| Rectification | Are authoritative HRIS/IdP sources clearly known? |
| Erasure | Are deactivate, delete, archive, and obligated retention distinguished? |
| Restriction of processing | Can fields be blocked from restricted purposes? |
| Withdrawal of consent where applicable | Can optional flows disable without dropping mandatory controls? |
| Right to be informed | Are catalogs of purposes, recipients, and retention maintained? |
| Requests via representative | Is representative authority verified? |
| Post-Leaver | Do off-SSO channels and proportionate verification exist? |

### 20.2. Testing against wrong-person disclosure

Never locate data solely by email. Use a scoped identity graph across `iss`/`sub`, `applicationId`/`tenantId`, and timeframes. Review a **recycled email** scenario to verify exports never merge two people.

Responses must be reviewed for third-party info, secrets, and valid exceptions. Never ship entire logs or RBAC tables simply because a user requested access.

### 20.3. DSAR workflows also generate data

Requester info, verification evidence, export packages, and case audits require dedicated retention. Multi-system export packages are highly sensitive; enforce authenticated download channels, access expirations, and storage limits.

## 21. Reviewing privacy incident readiness

Privacy reviews do not wait for an incident. Check readiness to:

- Detect over-sharing from IdP claims or SCIM.
- Alert on Leaver permissions still valid past revocation time.
- Detect tokens or secrets written into logs/repositories.
- Identify affected data categories, subjects, and targets.
- Contain accounts/tokens/connectors/file shares.
- Preserve evidence safely and trace timelines.
- Coordinate security, privacy, legal, and vendors.
- Assess notification duties under actual laws/contracts.
- Restore accurate privilege states post-remediation/restore.

### 21.1. Distinguishing incidents from personal data breaches

Not every IAM alert confirms personal data leaked. Yet a user holding residual access demands investigation because it can lead to exposure. Review runbooks must separate:

- `suspected`: anomalous signal observed.
- `confirmed technical failure`: privilege/provisioning bug confirmed.
- `observed access`: evidence of resource access exists.
- `confirmed disclosure`: evidence of data exposure per classification.
- `unknown impact`: insufficient telemetry to confirm.

Notification obligations must follow applicable rules and actual risk; **never apply one legal SLA across all regions**.

## 22. Reviewing vendors, SaaS, and data processors

A SaaS may retain profiles, sessions, logs, analytics, backups, and local permissions after IAM sets `active=false`.

| Question for vendor | Required evidence |
|---|---|
| Which fields does the vendor receive, and why? | Data contract, SCIM/OIDC/SAML mappings |
| Any subprocessors or secondary recipients? | Contracts and technical disclosures |
| Any processing outside service purpose? | Terms, data processing documentation |
| Where is data stored and for how long? | Retention/deletion policy |
| Does disabling an account revoke sessions/API keys? | API behavior and tests |
| Are deletion/profile export APIs provided? | Docs and controlled test results |
| Who owns privacy requests? | Escalation contacts |
| How does the vendor notify on incidents? | Incident response agreement |
| How are backups and deletion requests handled? | Procedures, exceptions/confirmations |
| Can support/vendor access be audited? | Reports/permissions and appropriate logs |

**Never assume** every vendor is always a processor or all data in SaaS falls under one legal regime. Roles, responsibilities, and purposes vary by product and agreement.

## 23. Sampling for inspection: representative of risk

You do not need to export the entire workforce roster to review. A sampling strategy can combine:

- **Risk-based:** privileged accounts, apps holding sensitive data, new connectors, high-turnover units.
- **Event-based:** selected Joiners, Movers, Leavers, rehires, expired contractors, canceled Joiners.
- **Random sampling:** random selection within valid scope to catch unexpected defects.
- **Exception sampling:** SCIM failures/retries, manually granted roles, orphaned accounts.
- **Boundary testing:** other tenants, rare roles, small cohorts, accounts with changed emails.
- **Negative testing:** disallowed fields, spoofed purposes, disabled users, late source events.

### 23.1. Execution sample for Leavers

For each sampled Leaver, collect **minimal metadata**:

| Data | Inspection purpose |
|---|---|
| `personId` (or protected ref) | Account linkage |
| `effectiveAt` and source event version | Authoritative milestone and state |
| `targetApplicationId`, `targetAccountId` | Targets requiring handling |
| `commandIssuedAt` | What IAM sent and when |
| `targetConfirmedAt` and actual state | Actually revoked yet? |
| `sessionRevocationStatus` | Any residual session/credential paths? |
| `exceptionId` | Errors or valid exceptions? |
| `reviewEvidenceRef` | Trace tests without storing excess dossiers |

When target confirmation is missing, mark **pending/unknown**—never guess PASS or FAIL. If active access is confirmed, log a finding and trigger incident triage per risk.

### 23.2. Watching for sampling bias

A small sample cannot prove all production is compliant. When risk is high or results hint at systemic errors, expand samples or run automated checks over **scoped metadata** without pulling full PII.

## 24. Automated checks: concrete verification

Checks can run in CI/CD pipelines, reconciliation jobs, IdP configs, API controls, and monitoring.

### 24.1. Invariants to verify

- No consumer receives attributes outside its purpose-bound allowlist.
- No effective Leaver retains an active target account past approved operational windows.
- Movers retain no old groups outside approved time-bound exceptions.
- No ownerless service identity persists past review thresholds.
- No logs contain unauthorized credentials/secrets.
- No DSAR export is downloaded by an unverified requester.
- No data sits past retention deadlines lacking a retention basis.
- No account in tenant A links to a subject in tenant B.
- No restore process reactivates revoked accounts.

### 24.2. Java pseudocode: detecting residual Leaver access

```java
enum ReviewOutcome {
    PASS,
    FAIL_RESIDUAL_ACCESS,
    INCONCLUSIVE_SOURCE,
    INCONCLUSIVE_TARGET
}

ReviewOutcome reviewLeaver(
        LifecycleEvent event,
        TargetAccountSnapshot target,
        Instant now) {

    if (!event.isFromAuthoritativeSource()
            || !event.hasVerifiedVersion()) {
        return ReviewOutcome.INCONCLUSIVE_SOURCE;
    }

    if (!event.isLeaverEffectiveAt(now)) {
        // This case is not yet eligible for "already Leaver" check.
        return ReviewOutcome.INCONCLUSIVE_SOURCE;
    }

    if (!target.isFreshConfirmedSnapshot()) {
        return ReviewOutcome.INCONCLUSIVE_TARGET;
    }

    if (target.isActive()
            || target.hasUsableCredential()
            || target.hasUnexpectedDirectRole()) {
        return ReviewOutcome.FAIL_RESIDUAL_ACCESS;
    }

    return ReviewOutcome.PASS;
}
```

This is **pseudocode** illustrating check results, not runnable Java. Production systems must address late source events, policy-defined sync windows, multi-tenancy, off-IdP sessions, unobservable credentials, retries, exception approval tools, and metadata read permissions.

**`ReviewOutcome.PASS` does not mean "data was erased" or "zero privacy incidents occurred"**; it states only that the tested case showed no residual access **across observed targets and evidence**.

### 24.3. Checking field releases via allowlist

```java
Set<String> allowedFields = Set.of(
        "schemas", "externalId", "userName", "active");

Set<String> actualFields = payload.keySet();

if (!allowedFields.containsAll(actualFields)) {
    throw new IllegalArgumentException(
            "Unapproved SCIM fields detected");
}
```

This example focuses on a top-level **field-level allowlist**. Production systems must inspect **nested attributes, SCIM extensions, schema versions, field values, and groups**; comparing only top-level keys is never enough to declare safety.

## 25. Reviews in CI/CD and change management

A privacy guardrail can integrate into change management:

```mermaid
flowchart LR
    CH["Proposed IdP/SCIM/RBAC change"] --> DIFF["Analyze field, consumer, policy diff"]
    DIFF --> RISK{"Flows or risk changed?"}
    RISK -- "No" --> TEST["Regression + negative tests"]
    RISK -- "Yes" --> PRI["Privacy/data owner review"]
    PRI --> TEST
    TEST --> GATE{"Checks passed?"}
    GATE -- "No" --> FIX["Fix and retest"]
    FIX --> TEST
    GATE -- "Yes" --> DEP["Controlled rollout"]
    DEP --> OBS["Observe and reconcile"]
```

Mandatory triggers for supplemental review can include:

- New sensitive fields in HRIS or directories.
- New apps/clients receiving expanded claims.
- Expanded permission scopes for service identities.
- New analytics purposes consuming login logs.
- Extended retention or vendor changes.
- Changing authoritative sources for `lifecycleState` or `orgUnitId`.
- Changing deprovisioning, recovery, or access review workflows.

"No application code changed" does not mean "no privacy change": a single IdP config tweak can push data to many systems.

## 26. Scoring finding risk and prioritizing remediation

A straightforward model for **internal prioritization** evaluates:

- **Impact:** data type, sensitivity, subject count, harm potential, privileged access, critical systems.
- **Likelihood/exposure:** open access paths, frequency, recipients, existing controls.
- **Persistence:** still-usable tokens, remaining replicas, dwell time, difficulty of revocation.
- **Detectability/evidence:** whether sufficient logs/reconciliation exist, or impact scope is nearly blind.
- **Regulatory/contractual implications:** assessment or notification duties under applicable criteria.

### 26.1. Illustrative matrix

| Finding | Expected impact | Urgency | Rationale |
|---|---|---|---|
| Privileged refresh token leaked in logs | Very high | Handle immediately per runbook | Ongoing access potential |
| Leaver retains read access to customer data | High | Urgent handling and incident triage | Privilege lacks purpose and may be used |
| App receives unneeded birth date | Scope-dependent; potentially high | Halt over-sharing and investigate | Data reaching recipient lacking need |
| Small-cohort report can re-identify | Medium–high per context | Restrict publication, fix aggregation | Individual data inference risk |
| Retention policy lacks owner | Grows with data and time | Assign owner and review limits | Unable to justify continued retention |
| Access review omits target confirmation | Scale-dependent | Add evidence and test | Revocation not yet proven |

These are **illustrative classifications**, not conclusions for a real system. Never assume low account counts equal low risk if subjects hold high privileges or highly sensitive data.

### 26.2. Recording risk acceptance

If immediate remediation is infeasible, document: risk description, reason unfixed, compensating controls, owner, review date, and authorized approver. Accepting technical risk **never waives legal obligations**; privacy/legal owners must assess separately where needed.

## 27. Writing findings: from observation to verifiable remediation

A solid finding should contain these fields:

```yaml
findingId: IAM-PRIV-024
title: "SCIM connector releases field lacking purpose"
reviewScope:
  source: workforce-hris
  target: tasks-app
  tenant: corp
criterion: "approved-attribute-contract-v3"
observed:
  field: "dateOfBirth"
  evidenceRef: "evidence-817"
  discoveryStatus: confirmed
risk:
  dataCategory: "personal-attribute"
  assessmentStatus: privacy-review-required
temporaryContainment:
  action: "disable-unapproved-attribute-mapping"
  ownerTeam: iam-platform
remediation:
  action: "enforce-allowlist-and-regression-test"
  ownerTeam: iam-platform
  dueDate: "2026-12-15"
verification:
  target: "no-unapproved-field-in-scim-payload"
  requiredEvidence:
    - schema-diff
    - target-observation
    - negative-test
status: remediation-in-progress
```

This is an **illustrative finding**, not an inspection result from a specific system. Never put full names, ID numbers, or raw tokens in reports to prove issues when reference IDs and redacted evidence suffice.

### 27.1. Finding closure criteria

| Finding type | Closure evidence |
|---|---|
| Field over-sharing | Fixed mapping, payload tests, target confirms out-of-scope fields stopped |
| Leaver residual access | Target state, credential/session checks, reconciliation |
| Mover stale permissions | Old access removed, valid exceptions carry expiry |
| Weak recovery flow | Verification/approval tests; cannot reset with guessable info |
| Uncontrolled audit export | RBAC/ABAC scope, export policy, and deny tests |
| Overdue retention | Records processed or valid retention basis applied, per-store confirmation |
| Vendor gap | Updated contract/procedure/confirmation verified |
| Re-identification risk | Granularity reduced, small-cohort tests, release approval |

**Updating paper policies alone is insufficient:** verify in reality at sources and targets within observable scope.

## 28. Review report template

A report can follow this structure:

```text
Review ID:
Module/service:
Period and scope:
Applicable policy set:
Subject types:
Systems/tenants:
Data categories:
Review owners:
Evidence collection method:
Sample selection:
Controls tested:
  - design assessment
  - operating effectiveness
  - negative cases
Findings:
  - confirmed
  - pending evidence
  - not applicable with reason
  - remediation in progress
Risk and impact summary:
Critical open issues and containment:
Vendor dependencies:
Retention / DSAR / incident gaps:
Limitations and blind spots:
Remediation owners and target dates:
Retest evidence:
Residual risk and approvals:
Next review triggers:
```

Reports should explicitly explain **unassessed scopes** and confidence levels. For example, "SaaS A provides no read audit" is a **limitation**, not a PASS for "nobody accessed the data."

## 29. Post-review monitoring metrics

| Metric | Question it helps answer |
|---|---|
| **JML reconciliation coverage** | How many target systems are reconciled against sources? |
| **Leaver residual access count** | How many invalid accounts/credentials remain confirmed? |
| **Deprovision confirmation latency** | How long until each target confirms revocation? |
| **Mover privilege accumulation findings** | Which old privileges stayed unremoved or lacked expiries? |
| **Unapproved attribute releases** | Which claims/SCIM fields exceeded contracts? |
| **Privileged review overdue** | Which admin/service accounts missed scheduled reviews? |
| **Secrets in logs** | Are credentials written in unauthorized places? |
| **Retention overdue without basis** | Is data retained past deadlines lacking a basis? |
| **DSAR identity-matching exceptions** | Is there risk of mislinking people or missing accounts? |
| **Vendor pending confirmations** | Which recipients have not confirmed deactivate/delete/fix? |
| **Re-identification access events** | Who reversed pseudonyms, under which case/purpose? |
| **Post-restore revoked access regressions** | Did revoked privileges reappear after restores? |
| **Open high-risk privacy findings** | What remains open and who owns remediation? |

**Interpret metrics in context.** Few findings may not be good news if few systems were checked; rising findings can reflect better observability. Track **coverage, evidence quality, and remediation effectiveness** together.

## 30. Practical exercise: reviewing a JML and SaaS chain

Suppose an organization runs an HRIS, a central IdP, a SCIM-enabled SaaS, and a legacy app with local accounts.

### 30.1. Hypothetical dataset

- **Joiner A:** account created accurately, yet SCIM also sent `dateOfBirth`.
- **Mover B:** transferred Support → Finance; IdP removed Support group, yet SaaS kept direct grant `support-reader`.
- **Leaver C:** IdP locked; SaaS SCIM reported `active=false`, yet legacy app keeps an active local account.
- **Service D:** report-sync bot has `ownerPersonId` pointing to a departed employee; still uses a personal PAT.
- **Analytics E:** departmental MFA dashboard has a cohort with only one person.

### 30.2. Review plan

| Case | What to prove | Potential finding |
|---|---|---|
| A | Field mapping matches purpose and schema allowlist | Personal data over-sharing |
| B | Desired = actual permissions post-Mover | Privilege accumulation in SaaS |
| C | Deprovisioning covers local accounts too | Residual access post-Leaver |
| D | Workload has formal owner and credentials | Unmanaged secrets and ownership |
| E | Reports do not disclose individuals via small cohorts | Re-identification risk |

### 30.3. Sample remediation

**A:** stop releasing `dateOfBirth`, ask the app about replicas, fix allowlist, test schema changes.

**B:** remove direct grant, audit access during drift window, add SaaS readback reconciliation and handover-exception expiries.

**C:** disable local account, revoke sessions/credentials, inspect logs, and store target confirmation; never claim deprovisioning complete based on IdP alone.

**D:** transfer ownership to an appropriate team, revoke personal PAT, adopt managed/workload identity where supported, scope resources, and review secrets.

**E:** merge cohorts, suppress, or adjust publication format; assess multi-period differencing risks and restrict exports.

### 30.4. Self-check questions

1. Why might deleting email while keeping `dateOfBirth` and timestamps still fall short of protecting privacy?
2. Does a successful SCIM PATCH prove a user cannot log in with a local session?
3. Why is `support-reader` remaining in SaaS after IdP group removal still a finding?
4. Should account mappings be erased immediately after HRIS sends Leaver to "reduce PII"?
5. What bug occurs if email replaces `personId` when someone is rehired?
6. For Service D, why does renaming the bot fail to remediate the active personal PAT?
7. When access logs are missing, should a review record "no data viewed" or "undetermined"?
8. Who must approve reusing login logs for productivity scoring?

Hint: start from **actual data flows, authoritative sources, purposes, and target evidence**; never replace investigative facts with guesses.

## 31. Anti-patterns in privacy IAM reviews

**"We already run access reviews, so no privacy review is needed."** Access reviews focus on entitlements; they do not automatically inspect purpose, field mappings, replicas, and retention.

**"Check compliance using policy screenshots and mark PASS."** Verify operating effectiveness, especially drift in SaaS and local accounts.

**"Review only active employees."** Leavers, expired contractors, canceled Joiners, and rehires carry residual access and identity-mislinking risks.

**"With SSO, apps store no data."** Local profiles, sessions, SCIM mappings, logs, and backups have independent lifecycles.

**"Sending more fields helps apps work better."** Out-of-purpose data widens privacy risk and incident blast radius.

**"Signed JWTs need no claim inspection."** Signatures do not conceal payloads; claims must match audience/consumer and minimal data.

**"SCIM `active=false` means all data was erased."** Deactivation differs from deletion; privileges, sessions, logs, and replicas persist.

**"Job titles and roles are obviously public data."** Privileged groups and org details can aid re-identification or abuse.

**"Hashing emails makes them anonymous."** Hashes can be probed; pseudonyms still link to people while mappings remain.

**"More complete logs are always better."** Full requests/responses can embed tokens, documents, or PII unneeded for audits.

**"A legal hold keeps every file forever."** Holds require scope, basis, owner, and review; keeping data never means keeping access rights.

**"System reports zero privileges, so revocation definitely succeeded."** When target data is stale or read permissions fail, record missing evidence.

**"Review ends when the findings list is emailed."** Require remediation, retesting, owners, and closure evidence or documented residual risk acceptance.

**"Privacy reviewers get read access to everything for audit purposes."** Reviews themselves must obey least privilege, purpose, and retention.

## 32. Master checklist before signing off review results

| Question | Inspection evidence |
|---|---|
| Are scope, purpose, and legal/policy owners defined? | Review charter and criteria |
| Is identity data inventoried by subject, source, and target? | Data flow map, data contracts |
| Are proofing, PII, credentials, and audits classified? | Classification and ACLs |
| Are field allowlists and purpose limitation enforced? | Schema diffs, release configs |
| Does Joiner enforce minimal proofing and accurate account creation? | Source events, approvals, SCIM targets |
| Do canceled Joiners revoke invitations/accounts? | Cancellation tests and confirmations |
| Does Mover revoke old privileges/claims? | Desired/actual diffs, cache checks |
| Do handover exceptions carry owners/expiries? | Exception/approval records |
| Does Leaver cover IdP, SaaS, local, cloud, PATs? | Target inventory and reconciliation |
| Is actual state confirmed per target? | Confirmation IDs, snapshot freshness |
| Are restores handled to prevent account resurrection? | DR tests, revocation ledger |
| Do OIDC/SAML release claims fit client and sector? | Client matrix, token/assertion review |
| Are JWTs, tokens, and secrets excluded from logs? | Negative logging tests |
| Does SCIM transmit only schema/purpose-valid fields? | Payload allowlists, field diffs |
| Do RBAC/ABAC use trustworthy, properly versioned attributes? | Policy tests, source versions |
| Are SoD/least privilege and admin export limits enforced? | Negative tests, access logs |
| Do service accounts have owners and secret lifecycles? | Registry, key rotation, policies |
| Does raw proofing evidence have separate store/retention? | ACLs, lifecycle policies |
| Do audits explain decisions without copying excess PII? | Sample logs and retention |
| Is analytics assessed for re-identification? | Small-cohort and release reviews |
| Does DSAR have identity resolution and Leaver channels? | Request case tests |
| Are privacy incident and notification reviews ready? | Runbooks, drill evidence |
| Do vendors/SaaS handle data post-deactivation? | Contracts and confirmations |
| Are legal hold scopes and deletion schedules defined? | Hold register, purge evidence |
| Are limitations and blind spots documented? | Review report, evidence gaps |
| Do findings have owners, risk, deadlines, and retests? | Remediation tracking |
| Is remediation verified via actual state? | Readbacks/target checks |
| Are reviewer evidence access and retention reviewed? | Scoped access, cleanup |
| Are re-reviews triggered on app/field/purpose shifts? | Change management gates |

## 33. Takeaways

A **privacy IAM review** is an evidence-backed inspection of how **identity data and access privileges** are governed across the entire system chain: HRIS, proofing, IAM core, **IdP/SSO, SCIM, RBAC/ABAC, target applications, service accounts, logs, analytics, and backups**. The goal is not merely proving policies exist on paper, but verifying **policies are accurately enforced and reconcilable**.

In **Joiner**, check that data is collected and shared minimally, accounts match the right subjects, and privileges fit. In **Mover**, check old rights, stale claims, and handover exceptions. In **Leaver**, verify all access paths, target confirmations, and post-revocation data retention/deletion.

A trustworthy review combines **inventory, purpose and attribute contracts, positive/negative testing, risk-based sampling, evidence-backed findings, owned remediation, and target-level retesting**. "Unknown" answers must be recorded as gaps needing resolution, never converted into PASS.

Final question when signing off a report: **"Have we proven the right people hold the right access, only genuinely needed data is shared and retained, all invalid privileges have been revoked, and every remaining risk has an accountable owner?"**

### References

- [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — approach to governing privacy risk and controls.
- [NIST Digital Identity Guidelines](https://pages.nist.gov/800-63-4/) — identity proofing, authentication, federation.
- [NIST SP 800-53 Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) — security and privacy control catalog, tailored per applicable system.
- [IETF RFC 7643 — SCIM Core Schema](https://www.rfc-editor.org/rfc/rfc7643) and [RFC 7644 — SCIM Protocol](https://www.rfc-editor.org/rfc/rfc7644) — User/Group data and provisioning/deprovisioning.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html) — ID tokens, subjects, claims, and federation.
- [GDPR, Article 5](https://gdpr-info.eu/art-5-gdpr/) — example of a legal framework expressing purpose limitation, data minimization, storage limitation, and accountability; verify applicable legal scope.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) and [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — principles for access control and safe logging.
