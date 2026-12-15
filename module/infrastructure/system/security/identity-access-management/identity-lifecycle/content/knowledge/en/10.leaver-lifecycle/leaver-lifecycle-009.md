# Retaining Necessary Data During Leaver: Preserving Records, Revoking Access, and Timely Deletion

When an employee or contractor leaves the organization, the **Identity and Access Management (IAM)** system must prevent them from continuing to access resources. At the same time, the organization may still need certain records related to that person to process payroll, fulfill legal obligations, reconcile work, maintain services, investigate incidents, or prove that access was revoked. **Retaining necessary data** is the process of determining *which data must be kept, why, who may access it, how long to keep it, and how to dispose of it upon expiration*.

This lesson is part of the **Leaver lifecycle** chapter in the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module. The module governs the **Joiner–Mover–Leaver (JML)** identity lifecycle from verification, account creation, and provisioning to review and revocation upon role changes; it connects HRIS, **IdP**, **SSO**, **SCIM**, **RBAC/ABAC**, service accounts, and auditing to reduce residual access. For Leaver, the dual goal is **terminating invalid access** while **retaining justified data for permitted durations**.

After this lesson, learners can:

- Distinguish **account disabling**, **access revocation**, **data transfer**, **archival**, **deletion**, and **anonymization**.
- Inventory Leaver-related data and determine purpose, owner, retention basis, retention-period start trigger, and authorized readers.
- Explain how HRIS, IGA, IdP, SCIM, and applications coordinate when a subject leaves while business data must persist.
- Design a controlled retention workflow with a *retention schedule*, *legal hold* exceptions, and timely deletion/destruction.
- Assess risks of residual accounts, premature data loss from early deletion, backups, improper access rights, and over-retention.

## 1. What Does Retaining Necessary Data Mean?

In IAM, a **Leaver** event generally terminates a subject's eligibility to use services. However, **the subject's access rights** and **data created by or related to the subject** have different lifecycles.

For example: Lan leaves at the end of November 30. From the effective termination timestamp onward, Lan can no longer log into corporate systems. However:

- Payroll records and HR compliance records may need to be retained under applicable regulations.
- Approved invoices, project documents, or work source code may still be needed for operations and auditing.
- Logs of Lan's access-permission changes may be needed to account for an incident.
- Lan's application accounts do not need to remain active simply because work data must be kept.
- Copies of personal mailboxes or all communications are **not automatically** kept indefinitely; purpose, scope, and appropriate access rights must be defined.

**Core principle:** *retaining necessary data does not mean keeping a Leaver's accounts, login sessions, or access permissions active*. Systems must preserve legitimate records while effectively revoking credentials, sessions, tokens, and entitlements of departed individuals.

### 1.1. Distinguishing Operations

| Operation | Effect | What must not be inferred |
| --- | --- | --- |
| **Disable/suspend account** | Blocks or restricts account login per system capability. | Does not guarantee data, local app permissions, or issued sessions were removed. |
| **Revoke access** | Removes groups, roles, direct grants, tokens, sessions, or credentials. | Does not necessarily delete the account or audit records. |
| **Transfer ownership** | Transfers responsibility for work assets to an authorized person/group. | Does not grant the new manager permission to view all of the Leaver's private data. |
| **Archive** | Moves or marks records into a controlled archival mode. | Does not inherently mean deleted, anonymized, or inaccessible. |
| **Retention** | Keeps a data category for a defined purpose for a valid duration. | Does not mean keeping all data indefinitely. |
| **Deletion/destruction** | Removes data via a verified process once retention basis expires. | May not finish immediately across backups, replicas, or async systems. |
| **Anonymization** | Transforms data so individuals are no longer identifiable by reasonably likely means. | Replacing names with pseudonyms (*pseudonymization*) usually remains linkable personal data. |

## 2. Starting from Purpose and Retention Basis

Before deciding to keep a Leaver's data, establish **why the organization has the right or obligation to keep it**. Bases may stem from applicable law, contracts, audit requirements, security, business continuity, or approved archival mandates. Exact requirements depend on **jurisdiction, data type, employment relationship, and internal policy**; there is no universal retention year count for every IAM record.

Questions to answer:

1. **Which data type?** HR records, IAM logs, project documents, email, customer data, financial reports, secret keys, or application data?
2. **Which purpose remains?** Financial settlement, transaction proof, dispute handling, business continuity, incident response, or legal obligation?
3. **Who is accountable?** HR, Legal, Security, application owner, record custodian, or data governance team?
4. **What is the retention basis?** Specific legal/contractual/policy clause confirmed by an authoritative function?
5. **For how long?** What is the duration and what *event triggers the clock*?
6. **Who may view or export the data?** Are approvals, purpose controls, logging, and scope limits required?
7. **When is it deleted?** How are replicas, SaaS data, backups, and preservation holds handled?

**Do not retain data "just in case" without a defined purpose and duration.** Over-retention increases breach exposure, unauthorized access risk, governance overhead, and compliance difficulty for personal data protection.

### 2.1. Classifying Leaver-Related Data

| Data category | Examples | Owner / basis to identify | Post-Leaver handling |
| --- | --- | --- | --- |
| **HR records** | Contracts, employment dates, payroll records. | HR/Legal, applicable laws and obligations. | Restrict access, retain per schedule, delete/destroy on time. |
| **IAM identity records** | `subjectId`, relationship type, account link IDs, JML states. | Identity Governance, reconciliation/audit needs. | Keep minimal required references, mark relationship ended. |
| **Security and audit logs** | Logins, permission grants/revocations, approvals, admin actions. | Security/Compliance and log retention schedule. | Protect integrity, role-based access, delete when expired without active holds. |
| **Business data** | Reports, customer contracts, source code, project files. | Business owner, records policy. | Controlled ownership transfer; continue applying record-class policy. |
| **Mailboxes and collaboration tools** | Work email, chat, personalized documents. | Service owner/Legal/HR, work scope requiring retention. | Selective review, authorized transfer, restrict reading private content. |
| **Copies and backups** | Snapshots, database backups, exports. | Infrastructure owner, backup schedules and recovery needs. | Ensure Leaver access is not restored; apply backup lifecycle. |
| **Credentials and secrets** | Passwords, API keys, refresh tokens, personal certificates. | IAM/Security. | **Revoke/rotate/destroy per policy**; never retain usable secrets for investigation convenience. |
| **Workloads/service accounts** | Jobs, service principals, app tokens owned by Leaver. | System owner and operations team. | Transfer owner, review permissions and secrets, retire unneeded workloads. |

Each data category has its **own retention schedule**. For instance, financial voucher retention differs from authentication log or chat retention, so a single "Delete employee" button cannot govern everything.

## 3. Where Does a Leaver's Data Live?

Data tied to one person can span many systems, while IAM directly controls only part of those accounts and permissions.

~~~mermaid
flowchart TD
    HR["HRIS / contract source<br/>Confirms Leaver"] --> IGA["IGA / IAM lifecycle<br/>Orchestrates revocation"]
    IGA --> IDP["IdP / Directory<br/>Locks login and credentials"]
    IGA --> APP["SaaS / business apps<br/>SCIM, API, or dedicated process"]
    IGA --> CATALOG["Asset and data catalog<br/>Owner + retention schedule"]
    APP --> CATALOG
    HR --> CATALOG
    CATALOG --> OWNER["HR / Legal / Security / business owner<br/>Keep, transfer, or delete decision"]
    OWNER --> STORE["Controlled repository<br/>Restricted access + audit"]
    OWNER --> DELETE["Destroy/delete upon expiration<br/>Verify + record evidence"]
    IDP --> AUDIT["Audit / reconciliation"]
    APP --> AUDIT
    STORE --> AUDIT
    DELETE --> AUDIT
~~~

Component roles:

- **HRIS** confirms employment relationship status and end date/time; HR may own HR records needing retention.
- **IAM/IGA** generates the Leaver event, identifies accounts/permissions, and routes tasks to IdP, SCIM/APIs, data owners, and records governance.
- **IdP/SSO** blocks new authentication and controls central login paths; local SaaS accounts and issued sessions must be checked separately.
- **SCIM** can propagate `active=false` updates or appropriate account actions to apps. Disabling a SCIM User **does not equate to deleting business data associated with the account**.
- **RBAC/ABAC** determines who may continue viewing, taking handover of, or managing data; that access does not automatically pass to a manager or peer.
- **Audit/reconciliation** tracks actual state at each system and evidence of data retention/deletion decisions.

## 4. Separating Identity, Accounts, and Data to Retain

One subject can hold multiple accounts across IdP, CRM, ERP, Git, VPN, and storage systems. Upon Leaver:

1. **Work relationship expires:** HRIS emits event or authoritative source confirms.
2. **IAM identity transitions state:** retain minimal references needed for traceability; do not blindly delete IDs immediately.
3. **Accounts are disabled:** new logins must be blocked per policy; handle sessions/tokens/credentials separately.
4. **Entitlements are revoked:** remove invalid groups, roles, API permissions, direct grants, admin rights, and delegations.
5. **Data is classified:** business records needing retention are separated from the Leaver's login access.
6. **Records past basis are deleted/destroyed:** per retention schedule and active exceptions.

### 4.1. Why Are Some IDs Still Needed After Account Deletion?

Suppose an approval log records `actorId=person-1042`; if every ID mapping is deleted immediately, auditors may be unable to determine who approved a past change. An organization can retain a **minimal identity reference table** for legitimate audit durations under restricted access. There is no need to retain active accounts, passwords, MFA secrets, or full personal attributes.

Suggested design:

| Entity | Post-Leaver state | Minimal data potentially needed |
| --- | --- | --- |
| **Person/Subject** | No longer eligible for access under ended relationship. | Durable ID, links to engagements within valid retention period. |
| **Engagement** | `TERMINATED` or equivalent value. | Start/end timestamps and authoritative source reference. |
| **IdP Account** | Disabled, then deleted per schedule and system capabilities. | Link ID/audit reference held in separate store if justified. |
| **Application Account** | Disabled/revoked; needed data handed over per workflow. | Account ID for activity reconciliation and business records. |
| **Credentials & Sessions** | Revoked/invalidated where feasible. | Keep only metadata or revocation-proof logs; never keep usable secrets. |
| **Business Records** | Retained or ownership transferred per classification. | Necessary content, versions, and permitted transaction history. |

**Never use "we need logs" as an excuse to keep a Leaver's credentials.** Audit trails should record revocation timestamp, account ID, credential type, and outcome; secret values must be protected, rotated, or invalidated.

## 5. Building a Data Retention Schedule

A retention schedule is a consistent table governing each record class. Minimum fields should include:

| Field | Meaning |
| --- | --- |
| **Record class** | Clear classification of data covered. |
| **Owner / steward** | Function accountable for decisions and reviews. |
| **Purpose / legal basis** | Approved purpose and basis. |
| **Retention trigger** | Event starting the clock: termination date, transaction close, contract end, case closure, or other milestone. |
| **Retention period** | Duration per applicable policy/regulation. |
| **Storage & access policy** | Storage location, encryption, authorization, and access monitoring. |
| **Hold/exception rule** | Rules pausing destruction during disputes, legal requests, or valid exceptions. |
| **Disposition action** | Delete/destroy, anonymize, move to another archive, or approved action. |
| **Evidence & reviewer** | Who approved, when executed, how outcomes are recorded. |

**The retention-clock trigger is not always the departure date.** For example, a commercial contract drafted by an employee may begin its retention period when the contract ends or transaction completes, whereas employment termination records follow their own schedule.

### 5.1. Conceptual Policy Example

~~~yaml
# Illustrative policy structure, not a mandatory retention period.
recordClass: access-approval-audit
owner: identity-governance
purpose: security-and-audit
retentionTrigger: request-closed
retentionPeriod: defined-by-approved-policy
accessPolicy: restricted-auditors-and-incident-responders
disposition: delete-after-retention-if-no-active-hold
evidenceRequired: true
~~~

Do not fill in months/years from habit. In production, replace placeholder values with specific rules approved by **Legal, Compliance, HR, and data owners** under applicable law.

### 5.2. Retention Periods and Evidence Preservation Holds

Some data reaching its deletion due date must be preserved for investigations or disputes. A **legal hold / preservation hold** prevents deletion of records **within the exact justified scope** while the requirement remains active.

- A hold needs an ID, authorized issuer, reason, data scope, placement timestamp, and release condition.
- Data stores must avoid auto-purging records under active holds even if normal schedules expire.
- A hold does not mean all of a Leaver's data is kept forever or visible to every employee.
- Once a hold is lifted, **re-evaluate the retention schedule** and execute disposition if no other basis remains.
- Every hold placement/removal needs an audit trail and access control.

Business teams should not place indefinite holds merely for convenient future data access.

## 6. Sequence for Handling Leaver and Data Retention

A sound workflow coordinates **blocking access as soon as the relationship is invalid** with **controlled data transfer procedures**.

### Phase A — Confirm and Prepare

1. Receive event from HRIS/contract system with subject ID, Leaver effective timestamp, relationship type, and priority.
2. List IdP accounts, app accounts, groups, roles, sessions/tokens, privileged access, and related owners.
3. Consult data inventory: personal files, business data, mailboxes, cloud drives, repositories, logs, and backups.
4. Map each data group to its **retention schedule and decision authority**.
5. Identify work handover needs, holds, or high-risk cases requiring evidence preservation.

### Phase B — Revoke Access

1. At the approved timestamp, lock/disable IdP logins and local-account applications.
2. Revoke groups/roles/entitlements, VPN, API keys, SSH keys, tokens, sessions, and other credentials per each target's technical capabilities.
3. Use SCIM/APIs or controlled steps to disable app accounts; never assume every app disables automatically with the IdP.
4. Reconcile each system; explicitly record **command sent**, **response received**, **status verified**, or **error remaining**.
5. Check public shares and delegations granted by the Leaver, secondary admin accounts, and service accounts they owned.

### Phase C — Retain and Hand Over Necessary Data

1. Identify which work records must remain usable and who the valid owner is.
2. Transfer assets via application mechanisms, preserving IDs, edit history, and ownership evidence where needed.
3. Move data requiring retention to **read-only/least-privilege** storage or states per policy; avoid keeping the Leaver's account active so peers can "go grab files."
4. Limit access to personal or sensitive data; mailbox/collaboration access must be controlled, selective, and justified.
5. Log decisions, approvers, handed-over data, and target system states.

### Phase D — Periodic Review and Timely Deletion

1. At review time, check whether retention purpose remains valid and whether any hold applies.
2. Execute expiration via approved deletion/destruction, anonymization, or other disposition workflows.
3. Check whether active replicas, search indices, exports, and integrations hold extra copies.
4. Apply backup schedules and controls preventing backups from restoring old permissions.
5. Record destruction evidence, items not yet deletable, and the accountable remediation owner.

**Access-revocation and data-retention streams can run in parallel**, but waiting for data transfer must never delay blocking a Leaver's access when policy requires immediate lockout.

## 7. Handing Over Ownership of Data and Work Assets

A departing person may be the **owner**, **creator**, **editor**, or **approver** of many assets. Each role must be reviewed separately. Transferring document "ownership" to a new manager does not mean every record the Leaver ever viewed should be copied.

| Asset | Common need | Controlled handover method |
| --- | --- | --- |
| **Source code repositories** | Maintain commits, issues, pipelines, release permissions. | Preserve author history, change project maintainer/owner, revoke personal SSH/API tokens. |
| **Cloud drives and project docs** | Maintain team documentation. | Select work-related files, transfer owner/folder to appropriate group, record provenance. |
| **Work mailboxes** | Maintain active customer threads. | Selectively transfer necessary records via approval workflow; avoid arbitrary full-read grants. |
| **CRM / customer records** | Avoid orphaned account ownership. | Reassign record owner to new staff, keep audit history, revoke old account access. |
| **ERP / financial approvals** | Prevent stuck transactions or lost evidence. | Reassign open tasks per rules; preserve original historical approver attribution. |
| **Automations / service accounts** | Maintain services. | Assign new team/technical owner, inspect secrets and permissions, avoid orphan accounts. |
| **IAM records** | Prove source, approvals, and revocation results. | Keep minimal audit reference in protected store; do not reactivate the account. |

### 7.1. Do Not Rewrite History to "Swap Actors"

For instance, a transaction approved by Lan while employed should keep **evidence that Lan was the approver at that time**. Reassigning tasks to Binh applies only to current responsibilities or upcoming steps. Overwriting historical approvers to Binh for administrative convenience corrupts audit evidence.

### 7.2. Mailboxes and Personal Data

Mailboxes and collaboration tools may contain both work data and unnecessary or private information. Post-departure access requires a **specific purpose, scope, approving role, logging workflow, and duration**. Prefer scoped search, export, and filtered handover of relevant items; never use the Leaver's login or share passwords to read contents.

### 7.3. Co-Authored or Multi-Owner Data

Not every file created by a Leaver is "the Leaver's personal data," and not all Leaver-related data falls under a manager's transfer authority. Decide handling based on **record class, data subject, contracts, and IP/privacy policies**. Rights of customers and other individuals appearing in records must also be respected.

## 8. Retaining Identity Information and IAM Evidence

A trustworthy audit store must explain what happened without keeping a login-capable account alive.

### 8.1. Appropriate Audit Fields

| Data field | Purpose |
| --- | --- |
| `subjectId`, `engagementId` | Links exact person and employment period. |
| `sourceSystem`, `sourceEventId` | Identifies Leaver event from authoritative source. |
| `effectiveAt`, `processedAt`, `verifiedAt` | Separates termination, execution, and target confirmation times. |
| `targetSystem`, `targetAccountId` | Shows which application account was processed. |
| `action`, `result`, `reasonCode` | Lock/revoke/retain/delete command and outcome. |
| `requestId`, `traceId` | Traces task chains across multiple systems. |
| `retentionClass`, `retentionTrigger` | Associates records with the right retention schedule. |
| `approverId`, `evidenceRef` | Traces authoritative actor and evidence. |

Example **account revocation verification** record; this is an illustrative internal schema:

~~~json
{
  "eventType": "LEAVER_ACCESS_REVOKE_VERIFIED",
  "eventId": "evt-20261130-824",
  "traceId": "leaver-person-1042-20261130",
  "subjectId": "person-1042",
  "engagementId": "EMP-5812",
  "sourceSystem": "HRIS",
  "targetSystem": "expense-app",
  "targetAccountId": "usr-882",
  "action": "DISABLE_AND_REVOKE",
  "result": "VERIFIED",
  "effectiveAt": "2026-11-30T17:00:00+07:00",
  "verifiedAt": "2026-11-30T10:01:30Z",
  "retentionClass": "iam-offboarding-evidence",
  "evidenceRef": "audit://case/LEAVER-502"
}
~~~

Never record **passwords, session cookies, access tokens, refresh tokens, MFA codes, or private keys** in logs. When auditing token revocation, record a derived ID or non-reusable reference and policy-compliant revocation status, never the token itself.

### 8.2. Combining IdP, SSO, and Application Logs

The IdP can prove an account was locked, yet **SSO does not control every local account or app session**. During SCIM revocation, `active=false` indicates only an account-status change sent/applied at the service provider; examine target system behavior to see what happens to sessions, tokens, and business data.

Therefore, audits should stitch together:

1. Effective Leaver event from the authoritative source.
2. Account lock, group/permission, credential, and session revocation requests.
3. SCIM/API responses and errors from applications.
4. Actual state read back or reconciled at targets.
5. Data classification, handover, archive, hold, and disposition decisions.

**An "Offboarding completed" ticket is insufficient evidence** if critical apps still have active accounts or handover data remains unhandled.

## 9. Backups and Data Restoration After Leaver

Backups typically have separate schedules and purge mechanics from active data. Deleting an expired record in the primary app does not necessarily erase every backup copy immediately. Still, a **concrete backup lifecycle policy** and safeguards for backup-resident data are required.

### 9.1. Minimum Requirements

- Define snapshot/backup retention durations around recovery goals, legal obligations, and technical capabilities; avoid unbounded retention without basis.
- Encrypt, restrict read access, and monitor backup access—especially backups holding HR records or historical credentials.
- Distinguish **logical deletion in primary systems** from copies remaining in backup vaults.
- Maintain a **replayable list of revocation/deletion events** for restores: Leaver accounts must never automatically become active again from an old snapshot.
- When restoring a copy to test or forensic environments, enforce access isolation, data minimization, and post-task erasure.

### 9.2. Notable Restoration Scenario

On November 30, Lan's account is disabled. On December 5, an application fails and is restored from a November 25 backup, when Lan's account was still active.

If the system allows logins right after restoration without **re-reconciling current identity/access state**, Lan could regain unauthorized access. Recovery procedures must:

1. Isolate or restrict access post-restore until essential controls are confirmed.
2. Re-sync Leaver status, revoked permissions/groups, and credential changes from authoritative sources.
3. Verify tokens, sessions, and local accounts were not restored to usable states.
4. Check data flagged for deletion/restriction; reapply handling within policy and technical limits.
5. Record verification evidence before returning the application to service.

Backups serve **resilience**, not a loophole to bypass data deletion decisions or reopen departed users' access.

## 10. Deleting, Destroying, or Anonymizing Upon Expiration

When reaching final *disposition*, systems must check whether any retention basis or valid hold still applies.

| Method | When to use | What to verify |
| --- | --- | --- |
| **Source deletion** | Record reached retention end with no remaining processing basis. | Object/record no longer exists, action logged, dependent copies processed per workflow. |
| **Secure destruction** | Physical media or specialized sensitive data requiring destruction. | Method matches sensitivity; accountable actor evidence recorded. |
| **Anonymization** | Analytical metrics still needed without personal identification. | Re-identification risk assessed; linking attributes and auxiliary data do not defeat anonymity. |
| **Pseudonymization** | Need to restrict identity exposure while retaining controlled linkage. | Mapping key protected; data still governed appropriately. |
| **Transfer to another archive** | Long-term retention basis remains at lower access tier. | New repository policies, authorized readers, duration, and retrievability. |

Never equate **renaming files**, **hiding from UI**, **removing share links**, or **disabling accounts** with data deletion. Conversely, never delete required audit records just to quickly "wipe clean" an account.

### 10.1. Cases Where Immediate Deletion Is Impossible

In some SaaS platforms or immutable backups, deleting individual records immediately may be technically infeasible. Document clearly:

- Which copies remain and expected resolution timeline per system capabilities.
- Access-restriction, encryption, and misuse-prevention controls during the waiting period.
- How removal will be verified at next expiration or natural backup rollover.
- Accountable owner, open governance/compliance requirements, and completion evidence.

Never claim **"deleted everywhere"** if deletion happened only in the primary app without verifying in-scope copies.

## 11. Service Accounts and Privileged Access Cases

A departing employee may be named owner of a **service account**, service principal, CI/CD pipeline, bot, or production app. These are **non-human identities** and often must persist post-Leaver to keep services running.

The workflow should:

1. Inventory workloads/service accounts created or managed by the Leaver; identify current business and technical owners.
2. Transfer ownership to a valid person/group per approval; separate the **accountable human** from the **executing technical identity**.
3. Review service account permissions against **least privilege** and required duration.
4. Rotate or revoke secrets/certificates/tokens if the Leaver knew or could access them, based on risk assessment and policy.
5. If a service is no longer needed, execute a decommissioning plan revoking permissions/credentials while retaining needed business data per schedule.
6. Log ownership transfers, permission changes, secret rotations, and operational test results.

For **PAM/break-glass**, revoke privileged account checkout rights, admin sessions, SSH keys, certificates, and emergency access usable by the Leaver. Never keep usable credentials just to preserve auditability of old sessions; retain **permitted metadata and session recordings** under dedicated policy.

## 12. Security and Privacy Risks During Retention

| Risk | Example | Recommended control |
| --- | --- | --- |
| **Keeping accounts to retrieve data** | Manager uses departed employee's password to read files. | Lock account on time; transfer data via approved owner/export flows. |
| **Over-retaining data** | Keeping entire mailboxes forever "just in case." | Purpose-driven retention schedule, periodic reviews, controlled auto-disposition. |
| **Premature deletion** | Deleting transaction records before proof obligations expire. | Check retention schedule, verify holds, approve disposition by record class. |
| **Personal data exposure** | Handing entire mailbox to new manager. | Scope work data, approve selective access, log retrievals. |
| **Orphan SaaS accounts** | IdP locked yet app retains local account. | Inventory, SCIM/API, and actual target account verification. |
| **Still-valid sessions/tokens** | Departed person's API key keeps reading data post-Leaver. | Revoke/rotate credentials, inspect sessions and non-SSO access paths. |
| **Restoring permissions from backups** | Old snapshot reopens locked accounts. | Re-sync JML state, verify permissions before serving traffic. |
| **Unreleased holds** | Data retained forever after case closure. | Hold owner, review cadence, release workflow, and recalculated expiry. |
| **Wrong data owner** | Project files transferred to unauthorized person. | Hand over based on classification, need-to-know scope, and approval. |
| **Broken audit trails** | Deleting user ID makes logs uncorrelatable. | Keep minimal link, protect mapping and history for valid periods. |

**Both opposite errors cause harm:** keeping too much data and access increases abuse risk; indiscriminate deletion destroys records the organization remains obligated to preserve. The solution is governing by **record class, purpose, and duration**, while cleanly separating access rights from record lifecycles.

## 13. Implementation Example: Employee Leaves While Project Continues

**Context:** Minh is a technical employee whose employment ends at **17:00 on November 30** (Vietnam time). Minh managed repositories, shared project documents, approved infrastructure changes, and owned a reporting service account. The organization must keep the project operating and preserve system-change evidence per approved schedules.

| Item | Post-Leaver action | Required evidence |
| --- | --- | --- |
| **IdP/SSO and VPN** | Disable login on time; revoke sessions/tokens where possible. | Timestamp, account, and verification outcome. |
| **Git/repositories** | Revoke account, SSH keys, and personal PATs; change maintainer; preserve commit history. | Credential revocation log, successor owner, intact commit history. |
| **Cloud drive** | Classify project files, transfer ownership to project team, restrict unnecessary content. | Handover file list and approval. |
| **ERP/approvals** | Reassign pending requests per policy; keep historical approver names. | Before/after workflows and audit trail. |
| **Reporting service account** | Assign new owner, review scope, and rotate appropriate secrets. | Ticket, new owner, check that job continues running. |
| **HR records** | HR retains mandatory scoped records per schedule. | Record class, basis, authorized readers, duration. |
| **IAM/Security logs** | Retain grant/revocation evidence for approved period. | Trace ID, per-app reconciliation, retention schedule. |
| **Backups** | Apply backup schedule; prevent Minh's access from restoring. | Restore procedure and test results. |

### 13.1. Testing a Failure Scenario

On December 2, the project team finds Minh's documents cannot be opened because the owner was deleted from SaaS. Someone suggests **reactivating Minh's account** to download the files. That solution risks recreating an invalid access path.

Proper handling:

1. Identify document type and data owner; verify valid ongoing business need.
2. Check SaaS admin/transfer-ownership/export features; let authorized personnel extract or reassign ownership via workflow.
3. If the app requires an account in a specific state to transfer, process within tightly controlled admin tools/permissions only when approved under policy; never return credentials to the Leaver.
4. Log actions, transfer rights to the project team, and keep Minh's access paths disabled.
5. Audit similar apps to prevent repeating missing-handover gaps.

### 13.2. Illustrative Business State Chain

~~~text
HRIS: TERMINATED (11/30 17:00 +07:00)
    -> IGA: LEAVER_CASE_OPENED
    -> IdP: account disabled (verified)
    -> App A: SCIM disable (verified)
    -> App B: API error (exception + owner + retry)
    -> Repository: personal credentials revoked (verified)
    -> Data inventory: business files assigned to retention class
    -> Transfer: approved business documents moved to team owner
    -> Archive: audit records stored with restricted access
    -> Scheduled disposition: evaluate deadline and hold status
    -> Deletion/retention outcome: verified and recorded
~~~

The **access-revocation** workflow may finish earlier than the **data retention/deletion** workflow. Manage both status tracks separately so "Leaver incomplete" is never misread as the departed person still being allowed to log in.

## 14. Auditing and Measuring Necessary Data Retention

To prove the workflow functions properly, an organization must know **which data is kept**, **who holds authority**, **disposition deadlines**, **who accessed it**, and **whether expired data was deleted/destroyed**.

| Metric | Suggested measurement | Purpose |
| --- | --- | --- |
| **Leaver data inventory completeness rate** | Leavers with inventoried assets, apps, records, and owners ÷ total Leavers in scope. | Reduce missed data/permissions. |
| **Valid retention-class record rate** | Managed records with valid class, owner, and trigger ÷ total records in scope. | Detect unjustified retained data. |
| **On-time handover completion rate** | Work assets transferred to right owner and verified ÷ total assets needing handover. | Maintain business continuity. |
| **Target-disabled Leaver account rate** | Accounts verified disabled/revoked ÷ total accounts requiring revocation. | Control residual access. |
| **Overdue-retention record count** | Records past disposition deadline without hold/other basis still unprocessed. | Prevent unnecessary retention. |
| **Timely hold review rate** | Holds reviewed by authoritative owner ÷ total holds due for review. | Prevent indefinite holds. |
| **Evidenced disposition rate** | Deletion/anonymization/destruction tasks with verified outcomes ÷ total due tasks. | Strengthen accountability. |
| **Restore-induced Leaver drift count** | Leaver accounts or permissions reactivated after backup restore. | Evaluate restoration safety. |
| **Approved retained-data access rate** | Justified, approved, and audit-logged reads/exports ÷ total scoped requests. | Protect sensitive data. |

Each metric needs scope, owner, and risk-based thresholds. **Never conclude all data was deleted** simply because a job returned `SUCCESS`; verify outcomes, understand backup limits, and document exceptions.

## 15. Practical Checklist for Leaver Processing

1. **Authoritative source:** Are exact subject, relationship type, and Leaver effective timestamp confirmed?
2. **Access:** Are IdP and app accounts disabled, and scoped permissions, credentials, sessions, tokens, and privileges revoked?
3. **Classification:** Are HR records, business files, mailboxes, logs, service accounts, copies, and backups inventoried?
4. **Basis:** Does every record group requiring retention have an approved purpose, owner, and retention schedule?
5. **Handover:** Are documents and operational responsibilities transferred to valid owners, preserving history without reopening Leaver access?
6. **Privacy:** Is access to mailboxes/personal data restricted and retrieval logged?
7. **Audit:** Are HRIS events, SCIM/API commands, revocation verifications, retain/delete decisions, and exception tasks linked?
8. **Holds:** Is there a mechanism to place, monitor, and lift preservation holds with clear scope and owners?
9. **Backup/restore:** Are controls in place to prevent old accounts and permissions from being restored from snapshots?
10. **Disposition:** Is expired data deleted/destroyed/anonymized per workflow, with copies reconciled and outcome evidence stored?
11. **Service accounts:** Are owners transferred, secrets reviewed, and unneeded workloads closed?
12. **Exception governance:** Do unrevoked accounts, unclassified data, and failed deletions have owners, deadlines, and alerts?

**Key Takeaway:** In the **Leaver lifecycle**, necessary data may continue to exist for valid obligations or purposes, while **the departing person's access rights must end per policy**. Proper retention means classifying records, defining bases and durations, handing over valid work assets, protecting retained data, reconciling revoked access, and deleting/destroying when no basis remains. This approach sustains operations and auditability while curbing surplus data and residual access.
