# Temporary Access and Emergency Privileges

A learning platform hits an outage preventing many learners from opening quizzes. On-call operations staff need to inspect some progress records and error logs in the production database. Regular accounts can only view aggregated metrics; the on-call engineer requests full database admin access for one week “to fix it quickly.” A colleague suggests using a pre-stored shared admin account. The situation grows harder if the centralized identity management system is itself failing, while involved data may include assignments, employee details, or children's data.

The organization needs to restore service quickly without turning bug-fixing into **unlimited access to personal data**. The answer is not simply “grant access” or “deny access,” but designing **temporary access** (*time-bound / just-in-time access*) and **emergency privileges** (*emergency access / break-glass*) with clear scope, basis, accountable owners, duration, monitoring, and closure.

This lesson belongs to the **Internal Data Use** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module. Its content links controlling who uses data with the entire privacy lifecycle: purpose limitation, data minimization, transparency, processing bases, subject rights, *Privacy by Design*, sharing governance, retention, deletion, and impact assessment.

> **Legal boundary:** Technical access permissions, managerial approval, and emergency situations **do not automatically create a legal basis** to process any personal data. Rules on party roles, usage purposes, sensitive data, children, employees, security obligations, log retention, notifications, and incidents vary under applicable law and contracts. Timeframes, approval rules, and configurations in examples are **technical governance templates**, not universal legal thresholds or exemptions.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish standing access, temporary access, task-based access, and genuine **break-glass** mechanisms for emergencies.
2. Explain why **having system access** does not mean **being permitted to use data for every purpose**.
3. Define minimal permission scope by data, environment, action, purpose, time, and actor.
4. Design request–assess–approve–activate–monitor–revoke–post-review workflows with appropriate evidence.
5. Handle scenarios where IAM/PAM systems or normal approvers are unavailable while preserving accountability controls.
6. Design revocation and execution-time enforcement checks so sessions, tokens, jobs, and credentials do not outlive expiration.
7. Manage risks from data exports, internal sharing, vendor support, logs, copies, inferred data, and subject rights.
8. Establish metrics, alerts, and test suites for temporary and emergency access mechanisms.
9. Apply the methodology to restoring a learning platform containing personal data.

## 2. Definitions and Concepts to Distinguish

### 2.1. Standing Access

Access maintained long-term for recurring duties. For example, support staff may view account status information **strictly within the scope needed for support handling**.

Standing access **does not mean unlimited access**. It still requires scope, purpose, periodic reviews, revocation mechanisms on role changes, and prevention of out-of-function use.

### 2.2. Temporary Access

Access granted **with a time limit** for a specific task: ticket investigation, migration, discrepancy verification, recovery testing, or vendor assistance. Upon expiration or task completion, permissions must be revoked and active sessions handled per design.

Example: an engineer views minimal log fields of one service during a maintenance window, rather than accessing the entire database for days.

### 2.3. Just-in-Time (JIT) Access

**JIT** is an access model activated **only when an evaluated need arises** and automatically terminated per conditions. It can integrate with *privileged access management* (PAM) or *privileged identity management* (PIM).

JIT is not limited to emergencies. It is also valuable for routine pre-approved maintenance that does not warrant holding permanent admin privileges.

### 2.4. Emergency Privileges (*Break-glass*)

**Break-glass** is a fallback access path for severe situations—for example, when standard authentication or a critical administrative channel fails and the organization must restore operations, limit harm, or handle an incident.

It must be **designed and tested in advance**, with activation conditions, actor verification, practical permission limits, logging, and post-review. “Project deadline approaching” does not make a situation break-glass.

### 2.5. Distinguishing by Purpose and Mechanism

| Access type | When appropriate? | Approval / activation | Lifecycle |
| --- | --- | --- | --- |
| Standing access | Recurring duties genuinely needing a bounded dataset. | By role and periodic review. | Revoked on role change, offboarding, or policy change. |
| Temporary access | Planned or foreseeable work needing non-routine permissions. | Specific request checking scope, owner, and duration. | Provision–monitor–revoke–verify. |
| Privileged JIT | Needs high-privilege actions without holding them permanently. | Activated via pre-designed mechanism; may require approval. | Opens only while working; auto-closes with appropriate post-review. |
| Break-glass | Severe emergency where normal paths cannot respond in time or are unavailable. | Follows prepared emergency procedure; appropriate compensating controls. | Short activation, high monitoring, revocation, and post-review. |
| Vendor access | External recipient assisting a defined task. | Check role/contract, system owner, and limits. | Clear start, expiry, session controls, and termination. |
| Service accounts | Systems or jobs processing data per automated functions. | Machine identity, functional policy, and secrets. | Never use human break-glass to replace machine mechanisms. |

Access can be both **temporary** and **privileged**, yet not all temporary access is emergency access.

## 3. Privacy Risks of Internal Access

Security typically asks: **“Is this person authenticated and authorized to read the system?”** Privacy also asks: **“Which data do they need for which purpose, and is using that data appropriate?”**

### 3.1. Technically Valid Access Can Still Be Out of Purpose

An employee authorized to query an analytics store can read learning history to debug errors. Yet that same access does not authorize building a leaderboard of peers or sharing low-score lists with unrelated managers.

**RBAC or an admin account is not a personal data processing basis.**

### 3.2. Five Typical Control Failures

- **Overly broad scope:** granting access to an entire database instead of a few fields or records.
- **Overly long duration:** “temporary” access lasting months or auto-renewing.
- **Purpose drift:** using data gathered while debugging for analytics or recruiting.
- **Uncontrolled copies:** exporting CSVs, taking screenshots, pasting request bodies into chat/tickets.
- **Lack of attribution:** using shared accounts or omitting actor logging.

### 3.3. Consequences for Data Subjects

| Situation | Potential consequences |
| --- | --- |
| Engineer views personal assignments unrelated to the bug. | Loss of privacy, feeling surveilled, sensitive info exposed beyond need. |
| Admin exports all learner data “just in case.” | Increases copies, risks out-of-purpose reuse, complicates erasure rights. |
| Break-glass account lacks an accountable individual. | Hard to tell who accessed, remediate misconduct, or give accurate answers when asked. |
| Permissions remain active past expiry. | Larger access surface than intended, risk of prolonged data use. |
| Logs record raw lesson data to trace operator activity. | Creates new personal data copies with new retention and recipients. |
| Vendor granted support access across the entire environment. | External party exposed beyond contract scope and support purpose. |

A system can suffer zero cyberattacks yet still create **privacy risk** because internal access is poorly bounded and monitored.

## 4. Design Principles for Temporary Access

### 4.1. Grant Least Privilege

Grant only genuinely needed actions: viewing metadata, bounded queries, running a task, editing a scoped record, or restarting a service. Never grant `database_owner` if the need is only reading an aggregate result.

### 4.2. Just-in-Time and Truly Expiring

Access limits should stem from the task, not “grant a month for convenience.” A window sufficient for execution plus reasonable buffer can be picked, yet **specific numbers in examples are internal policy**, not universal statutory requirements.

### 4.3. Tied to an Accountable Person

A privileged session must have **actor identity or verifiable attribution**. A shared fallback technical account may exist in backup architecture, yet requires controls over who uses it, credential protection, logging, and post-event attribution.

### 4.4. Tied to a Defined Purpose

Record ticket, incident, maintenance, subject-rights, or business reference. A ticket **does not authorize viewing all data**; verify purpose and genuinely relevant data.

### 4.5. Minimize Data Before Elevating Permissions

Issues can often be solved via:

- Aggregated dashboards instead of detailed tables.
- Logs with sensitive fields masked instead of full records.
- Test accounts and fake data instead of production.
- Queries scoped to specific subjects instead of full dataset exports.
- Support tools displaying filtered statuses.
- An automated recovery action instead of an admin shell.

**Sometimes the best control is not accessing personal data at all.**

### 4.6. Measurable and Revocable

Every temporary grant needs status, expiry, owner, grant/revocation events, and post-review outcomes. Never rely on an employee's memory to remove permissions when a project ends.

## 5. Designing Access Requests: Who, What, Why, When?

### 5.1. Minimum Request Record

| Field | Goal |
| --- | --- |
| `access_request_id` | Stable request ID linked to history. |
| `requester_id` | Authenticated actor or support provider identity. |
| `business_justification` | Description of required work, not just “for debugging.” |
| `purpose_id` and `ticket_ref` | Traceable purpose and ticket/incident. |
| `resource_scope` | System, environment, dataset, subjects. |
| `allowed_actions` | Read-only, defined admin actions, controlled edit/delete. |
| `data_categories` | Categories of personal data potentially exposed. |
| `start_at` / `expires_at` | Proposed access window, with time zone. |
| `approver_ref` | Authorized approver per hierarchy. |
| `risk_flags` | Sensitive data, children, production, vendors, write/delete rights. |
| `compensating_controls` | Additional restriction and monitoring measures. |
| `closure_requirements` | Revocation evidence, export checks, and residue handling. |

Do not store raw learner profile contents or copies of sensitive documents inside approval tickets when **safe references** work.

### 5.2. Insufficiently Specific Request

> “Requesting admin access to the learning system to fix a bug for as long as needed.”

Unclear:

- Which bug, which data, which environment?
- Read or edit needed?
- Are lower-privilege options available?
- Who approves, for what time window?
- Is others' data or special sensitive data involved?

**Vague requests must be narrowed**, never defaulted to highest privileges.

### 5.3. Clearer Request

> “During remediation of the progress-display error on ticket INC-DEMO-014, need to view error codes and sync statuses for test accounts or identified record subset. Read-only, no list exports, within the approved window; if out-of-scope real data is needed, open an additional request.”

This still requires **verifying data processing conditions and actual permissions**, yet establishes a clear foundation to minimize scope.

## 6. Screening Purpose and Legal Conditions

Being assigned an incident does not authorize processing all information in the database. Technical permissions must remain within **the organization's valid processing scope**.

### 6.1. Questions to Ask Before Granting Access

1. Does the defined purpose relate to an existing processing activity?
2. Which data is genuinely needed for the action and which merely sits in the same table?
3. Have legal bases and processing obligations under applicable law been assessed?
4. Is children's data, employee data, sensitive data, or third-party data involved?
5. If external parties assist, what is their role and contractual boundary?
6. Are notices and data subject rights execution affected?
7. Is there a lower-data or indirect approach?
8. Is a PIA/DPIA or change assessment required as impact increases?
9. Is the data being read under processing restriction, legal hold, or pending erasure?
10. Must Legal/Compliance assess before proceeding?

### 6.2. Emergency Is Not a Blanket Processing Basis

Some legal frameworks have specific processing conditions for defined emergencies. Yet **“we need to fix the system right away” does not prove those conditions are met**.

For restoring a learning platform, operational/security purposes and data scopes must generally be assessed under applicable rules. Never declare all sensitive data, privacy rights, or contractual obligations waived.

### 6.3. Never Use Technical Privileges to Override Subject Rights

If a user exercised a valid choice or right halting a processing flow, privileged accounts **must not be treated as a bypass** to restart that flow for the old purpose.

A record retained under legal restriction is not automatically usable for analytics or marketing. Checking/handling it must stay within **the exact permitted purpose**.

## 7. Multi-Layer Least Privilege

### 7.1. Resources, Actions, and Context

Scope can be defined across multiple dimensions:

| Dimension | Scope example |
| --- | --- |
| **Environment** | Production for one service only, not opening all systems automatically. |
| **Resource** | Progress table of the learning service, not the whole database. |
| **Data** | Status and timestamp fields; mask emails and assignment contents. |
| **Subjects** | Record subset linked to the ticket or identified IDs. |
| **Action** | Read-only, no export, no edit, no viewing secrets. |
| **Purpose** | Diagnosing the defined incident, not HR reporting. |
| **Time** | Approved window, auto-expiring and session-limited. |
| **Identity** | One authenticated person, authorized admin device/channel. |
| **Recipients** | No resharing with other teams, vendors, or AI tools. |

**Least privilege** is not just picking a smaller role. If a role can read entire assignments when the task needs one error code, it remains overly broad.

### 7.2. RBAC, ABAC, and Purpose-Bound Access

- **RBAC:** grants by role like support, SRE, incident commander. Useful yet insufficient to describe full scope.
- **ABAC:** decides by attributes of user, resource, time, situation, sensitivity, or environment.
- **Purpose-bound access:** binds operations to a defined processing purpose and corresponding conditions.
- **PAM/PIM:** controls activation of privileged identities, sessions, credentials, or admin rights.

Multiple mechanisms can combine. **Putting `purpose_id` on a request is useless if the backend ignores it or users supply fake purposes.**

### 7.3. Sensitive Data and Columns

Do not create a single `read_all` role for all support specialists. Ways to limit exposure include:

- **Column masking:** hide unneeded fields.
- **Row filtering:** only relevant records.
- **Proxies or templated queries:** provide controlled operations instead of arbitrary SQL.
- **Separate export approval:** bulk downloads need stricter conditions than viewing one record.
- **Bounded read-only replicas:** only if replica contents and lifecycles are governed.
- **Auditing sensitive queries:** log appropriate metadata without storing full results.

### 7.4. Never Merge Read, Edit, and Delete Permissions

Access to **view** data differs from permission to **adjust** progress or **delete** learning profiles. A bug can be diagnosed using aggregates, whereas editing real state requires change checks, rollback, and appropriate notifications.

**Never escalate to write/delete permissions merely because temporary read access was granted.**

## 8. Task-Based Temporary Access Provisioning Workflow

A governance workflow can follow these steps:

~~~mermaid
flowchart TD
    A["Specific task arises"] --> B["Try options needing no real data or less privilege"]
    B --> C{"Additional permissions needed?"}
    C -- "No" --> D["Execute under normal permissions"]
    C -- "Yes" --> E["Submit ticket: purpose, scope, actions, expiry"]
    E --> F["Owner and Privacy/Security assess when needed"]
    F --> G{"Meets conditions and scope?"}
    G -- "Not yet" --> H["Narrow, supplement, or deny"]
    H --> E
    G -- "Yes" --> I["Authorized person approves"]
    I --> J["Activate JIT with expiry and policy"]
    J --> K["Execute via controlled channel, log"]
    K --> L["End early or expire"]
    L --> M["Revoke roles, tokens, sessions, jobs as needed"]
    M --> N["Verify and review outcomes, exported data"]
    N --> O["Close ticket, store minimal evidence"]
~~~

Workflows are not legal formulas. Specialist escalations and approvers must fit risk level, roles, and organizational structure.

### 8.1. Recommended Workflow States

| State | Meaning |
| --- | --- |
| `draft` | Insufficient information. |
| `submitted` | Submitted, awaiting assessment. |
| `scope_review` | Narrowing data, permissions, and purpose. |
| `approval_pending` | Awaiting authorized approver. |
| `approved_not_active` | Conditions approved, yet window not started or not activated. |
| `active` | Temporary access currently active per policy. |
| `suspended` | Paused due to changed conditions or risk. |
| `expired` | Past validity cutoff; must verify permissions lost effect. |
| `revoked` | Revoked early before expiration. |
| `closure_review` | Checking sessions, exports, remaining work. |
| `closed` | Has outcomes and completion evidence. |

**“Expired on the ticket” does not automatically mean actual roles, sessions, and credentials are disabled.**

### 8.2. Conditional Approval

A request can be approved **only if** auditing works, the data store filters fields, and the actor completes appropriate authentication.

Never grant access upfront and add controls after the event ends. If conditions cannot be met, evaluate alternatives or deny per workflow.

## 9. Approval: Separation of Duties and Avoiding “Self-Approval”

### 9.1. Typical Participating Roles

- **Requester:** describes work and scope.
- **Business or incident owner:** confirms need and urgency.
- **Data/system owner:** confirms assets and appropriate access level.
- **Security/IAM/PAM:** designs activation, credential protection, and revocation.
- **Privacy/Legal/Compliance:** assesses legal issues, data scope, exceptions, and evidence when needed.
- **Authorized approver:** decides within delegated authority.
- **Independent reviewer:** conducts post-review, especially for high-privilege or emergency cases.

Not every simple request needs the same number of approval tiers, yet **requesters should not default to approving their own risks**.

### 9.2. Dual Control in Sensitive Situations

For actions capable of exporting bulk data, altering admin permissions, or impacting integrity, **dual control/four-eyes** can apply where appropriate.

This is an internal control, not a universal legal rule. When emergency response is needed and the second person is unreachable, the organization must have **pre-designed fallback procedures and post-review**, rather than ad-hoc control workarounds.

### 9.3. Limiting Conflicts of Interest

Someone under investigation for anomalous queries should not approve deleting related audit logs. A product employee should not use data-provisioning permissions to view a colleague's profile out of curiosity.

Workflows need **role separation, monitoring, and escalation** for conflicts.

## 10. Designing Break-Glass Before Incidents Strike

**Break-glass** must be part of resilience engineering, not a “secret passed around” by an admin group.

### 10.1. Valid Activation Cases

Depending on the organization, e.g.:

- Standard identity systems cannot grant permissions needed to restore an essential service.
- Primary admin paths fail when needing to isolate a threat actor or recover a critical component.
- Primary recovery holders are unreachable during a defined severe situation.
- Emergency system action is needed to stop ongoing harm, under permitted conditions and appropriate technical scope.

**Never** use break-glass just because a manager is busy, a request lacks a ticket, or a project wants to skip normal procedures.

### 10.2. Fallback Mechanisms Must Be Truly Independent

If a break-glass account can only sign in via **the very IAM/SSO system that is down**, it cannot help recover.

Assess dependency risks:

- Is the fallback authentication channel protected, tested, and governed?
- Are credentials, hardware keys/devices, and physical access appropriately controlled?
- If the primary approver is unreachable, who is delegated as alternate?
- Do notifications and logs still emit via appropriate mechanisms when primary infrastructure fails?
- How will events be reconciled once the central system recovers?
- Does recovery capability create an **unmonitored, permanent high-privilege account**?

No single backup architecture fits every system. Balance **usability during emergencies with standing-privilege risk**, credential protection, and post-review.

### 10.3. Authentication and Credential Management

Technical options can include controlled credential vaults, protected dedicated accounts, delegated access release mechanisms, or time-bound tokens. Choices must fit infrastructure, physical/technical controls, and offline resilience.

Principles:

1. Identity or operator must be attributable.
2. Credentials are protected—never stored in plaintext in docs/chats.
3. Never use emergency accounts for daily work.
4. Detect whenever emergency accounts are used.
5. Permit only minimal operations required for recovery.
6. Post-event, revoke/rotate credentials or restore protected state per process.
7. Test usability and access controls periodically.

### 10.4. Procedures When Approval Channels Are Unavailable

Organizations should define upfront:

- Thresholds for genuinely severe situations.
- Who holds authority to declare activation.
- Minimal evidence recorded immediately during the emergency.
- Non-bypassable controls.
- Compensating measures when contemporaneous approval is impossible.
- Who gets notified at the earliest possible moment.
- Timing of post-review and handling anomalous access.
- Necessary revocation and data preservation actions.

**Post-review is not retroactive approval to whitewash unlawful data processing that already occurred.**

## 11. Lifecycle of a Break-Glass Session

~~~mermaid
flowchart TD
    A["Severe incident identified"] --> B["Check if standard solutions still work"]
    B --> C{"Meets emergency criteria?"}
    C -- "No" --> D["Return to standard JIT/approval"]
    C -- "Yes" --> E["Activate per pre-designed emergency runbook"]
    E --> F["Log incident, identity, reason, scope"]
    F --> G["Grant minimal usable privilege, trigger monitoring alerts"]
    G --> H["Operate via controlled channel"]
    H --> I["Recover/halt harm and end session"]
    I --> J["Revoke permissions, keys/tokens/sessions; verify"]
    J --> K["Post-review: who did what, which data accessed"]
    K --> L{"Any discrepancy / data incident?"}
    L -- "Yes" --> M["Escalate to incident/legal obligations handling"]
    L -- "No" --> N["Close report and improve runbook"]
    M --> N
~~~

**Emergency durations should be short and proportionate per organizational design**, without treating a fixed hour count as a universal legal basis. In exceptional cases, renewal or reactivation still requires controls, justification, and evidence.

### 11.1. Activation Does Not Mean Reading Data

An emergency account may be tasked with **restoring IAM, fixing network config, or restarting services** without reading personal info. Whenever **infrastructure** recovery rights and **data-content** reading rights can be separated, consider separating them.

### 11.2. Limits Once Recovered

When normal admin paths resume, emergency sessions must stop, temporary privileges must be stripped, and subsequent actions must return to standard workflows. Never let a break-glass session become a “shortcut” used for weeks after an incident.

## 12. Provisioning Permissions with Technical Tools

### 12.1. JIT Role Activation

Systems can define a role **capable of performing the job yet inactive by default**, activated only per time-bound specific request.

Verify:

- Is the user authenticated and in an eligible group?
- Is the request/ticket still valid?
- Has the purpose been assessed?
- Is permission activated on the **exact resource**?
- Is MFA or step-up authentication enforced where appropriate?
- Can any tokens/sessions outlive expiration?
- Can it be revoked early and verified?

### 12.2. Session Brokers and Mediated Operations

A **bastion or privileged proxy** lets handlers execute operations via a controlled channel instead of obtaining raw credentials. It can restrict commands, connections, sessions, and record appropriate metadata.

However, **recording full screens or SQL statements with user values** can multiply sensitive data inside audit systems. Define how session recordings are stored by purpose, masking capabilities, viewing rights, and retention.

### 12.3. Secret Rotation and Token TTLs

Upon expiry, removing an IAM role may not immediately invalidate already-issued tokens, open database connections, or running jobs. Determine:

- How long do issued tokens/JWTs remain valid?
- Is **revocation/introspection** supported when needed?
- Do live sessions re-check permissions?
- Do database connections hold privileges for the entire connection lifetime?
- Are temporary credentials destroyed or rotated?
- Can a job started before expiry keep running after access revocation?

**An `expires_at` field alone does not invalidate every avenue of permission use.**

## 13. Checking Permissions at Execution Time

### 13.1. Why Checking Only at Token Issuance Is Not Enough

An engineer activates permissions at 09:00, expiring at 10:00. Token cache lives until 16:00; a bulk data job is enqueued at 09:30 yet executes at 11:00.

If the system only checks permissions at login or enqueue time, “temporary” access **effectively lasts longer than intended**.

### 13.2. Authorization Check Pseudocode

~~~typescript
type AccessDecision =
  | { action: "allow"; grantId: string }
  | { action: "deny"; reason: string }
  | { action: "review"; reason: string };

type TemporaryGrant = {
  grantId: string;
  principalId: string;
  resourceId: string;
  purposeId: string;
  actions: string[];
  validFromMs: number;
  validUntilMs: number;
  status: "approved" | "active" | "suspended" | "revoked";
};

function evaluateTemporaryAccess(input: {
  grant: TemporaryGrant | null;
  authenticatedPrincipalId: string;
  requestedResourceId: string;
  requestedAction: string;
  activePurposeId: string;
  nowMs: number;
  subjectRestrictionApplies: boolean;
  mandatoryRequirementsMet: boolean;
}): AccessDecision {
  // Illustrative access-boundary logic; policies and state
  // must come from trusted systems, never trust client booleans.
  if (!input.mandatoryRequirementsMet) {
    return { action: "deny", reason: "Mandatory requirements not met" };
  }
  if (input.subjectRestrictionApplies) {
    return { action: "deny", reason: "Processing restriction applies" };
  }

  const g = input.grant;
  if (g === null) {
    return { action: "review", reason: "No applicable temporary grant" };
  }
  if (g.status !== "active") {
    return { action: "deny", reason: "Grant not active" };
  }
  if (input.nowMs < g.validFromMs || input.nowMs >= g.validUntilMs) {
    return { action: "deny", reason: "Grant outside valid window" };
  }
  if (g.principalId !== input.authenticatedPrincipalId) {
    return { action: "deny", reason: "Grant belongs to another principal" };
  }
  if (g.resourceId !== input.requestedResourceId) {
    return { action: "deny", reason: "Resource out of scope" };
  }
  if (g.purposeId !== input.activePurposeId) {
    return { action: "deny", reason: "Purpose out of scope" };
  }
  if (!g.actions.includes(input.requestedAction)) {
    return { action: "deny", reason: "Action out of scope" };
  }

  return { action: "allow", grantId: g.grantId };
}
~~~

This function **does not determine law, subject rights, or emergency validity**. Real systems must check roles, data subjects, sensitivity attributes, context, requester authority, grant versions, race conditions, tokens/sessions, and policy-source assurance.

### 13.3. “Fail Closed” Controls and Emergency Paths

For sensitive data access, when permissions cannot be verified, do not default to **allowing all access**. Yet an organization must also design a **separate controlled emergency channel** so it does not lock itself out during an IAM outage.

The key is a **break-glass path with clear conditions**, not replacing every authorization failure with `allow_all=true`.

### 13.4. Never Trust Client-Supplied Ticket IDs

Having a ticket is not enough to grant access. The backend must verify the ticket is active, the requester is authenticated, scope was approved, grant version matches, and conditions remain satisfied.

## 14. Example Grant Model and Audit Event

### 14.1. Sample Temporary Grant YAML

~~~yaml
grant_id: TEMP-ACCESS-DEMO-006
type: just_in_time
principal_ref: employee-test-014
environment: production
resource_scope:
  service: learning-progress-api
  dataset: restricted-diagnostic-view
  allowed_record_refs:
    - secure-incident-scope-reference
allowed_actions:
  - read_error_code
  - read_sync_status
prohibited_actions:
  - export_personal_records
  - modify_learning_results
  - use_for_hr_or_marketing
purpose_id: resolve-learning-sync-incident
incident_ref: INC-DEMO-014
legal_and_privacy_review:
  applicable_conditions_ref: pending_real_world_review
  personal_data_minimization_ref: pending_real_world_review
approval:
  decision: not_approved
  approver_ref: null
  verified_at: null
window:
  starts_at: null
  expires_at: null
monitoring:
  event_stream_ref: controlled-access-audit
  incident_owner: learning-sre
closure:
  revoke_evidence_ref: null
  exported_data_review_ref: null
status: illustrative_not_effective
~~~

This is an **unapproved template**, not an active grant. Real data and tickets must be properly scoped before activation.

### 14.2. Minimal Audit Event Sample

~~~json
{
  "event_id": "ACCESS-EVENT-DEMO-0006",
  "grant_id": "TEMP-ACCESS-DEMO-006",
  "principal_ref": "employee-test-014",
  "event_type": "data_view_access",
  "resource_ref": "learning-progress-restricted-view",
  "action": "read_sync_status",
  "purpose_ref": "INC-DEMO-014",
  "occurred_at": "2026-11-30T09:20:00+07:00",
  "decision": "allowed",
  "source_policy_version": "training-example-v1",
  "sensitive_payload_recorded": false,
  "example_only": true
}
~~~

Events must suffice to investigate and reconcile permissions and timestamps, yet **should never copy emails, assignments, passwords, or sensitive contents into audit logs** just to prove who accessed them.

### 14.3. Grant State vs. Session State

Separate:

- **Grant state:** approved, active, suspended, revoked, expired.
- **Session state:** open, closed, lingering connections, or active tokens.
- **Task state:** async jobs started/completed/failed.
- **Data outcome:** whether data was exported/edited/deleted or generated copies.
- **Review state:** post-reviewed, findings identified and remediated.

`grant.status=revoked` alone does not prove every session, job, and export was handled.

## 15. Logging and Monitoring Access: Accountable Without Over-Collecting

### 15.1. Audit Fields to Consider

| Information field | Purpose |
| --- | --- |
| Authenticated actor/source | Attribute accountability. |
| Grant, role, permission version | Know conditions granted when event occurred. |
| Ticket, incident, or purpose | Cross-check valid purpose. |
| Resource and action type | Determine actual access scope. |
| Timestamp and decision outcome | Verify within valid window. |
| Export signals, volume, anomalous queries | Detect out-of-scope risks. |
| Session/tool/access point | Aid investigation on discrepancy. |
| Safe evidence link | Retrieve details only when genuinely needed. |

No single mandatory audit schema fits every system; granularity must fit risk, obligations, and necessity.

### 15.2. Distinguish Access Logs from Accessed Contents

Audits must record that someone viewed an object under a given scope. **That does not always require storing copies of the data values viewed.**

For example, logging “queried 12 sync-status rows” is often more useful than storing 12 emails, test scores, and assignment texts in the monitoring system.

### 15.3. Session Recording Can Create New Sensitive Data

Screen recordings or command transcripts can expose on-screen data, passwords, tokens, and profile contents. Evaluate:

- Is full recording needed or does metadata suffice?
- Can contents and secrets be masked/redacted?
- Who may view recordings, under what conditions?
- How long, where, and how safely are recordings stored?
- Are there specific notice/condition requirements for employees, vendors, or affected individuals?

**Privileged monitoring is itself a data processing activity requiring privacy governance.**

### 15.4. Never Allow Self-Deleting or Editing Logs to Evade Post-Review

Privileges used during emergencies should not let the actor erase all access evidence wherever separation is technically feasible. Logs need integrity protection, authorized retrievability, retention limits, and matching rights controls.

## 16. Exporting Data: Viewing Rights Differ from Copying Rights

A time-limited session can still cause long-term risk if within a few minutes the user downloads entire profiles.

### 16.1. Classifying Action Levels

| Action | Risks typically requiring review |
| --- | --- |
| View aggregated metrics | Small-group re-identification and metric usage purpose. |
| View one masked record | Remaining identifiability, object-level authorization. |
| Arbitrary queries in production | Out-of-scope access, data linking, system load impact. |
| Export CSV/spreadsheets | Hard-to-revoke copies, device storage, onward sharing. |
| Screenshot or paste into tickets | Copies outside governed primary stores. |
| Send data to vendors or AI tools | Recipients, new purposes, contracts, retention, and derived data. |
| Edit/delete data | Integrity, subject rights, rollback capability, and evidence. |

### 16.2. Make Export a Separate Permission

When a record must be inspected, never auto-grant `export_all`. Options:

- Row/field-limited query results.
- View-only proxy tools restricting downloads.
- Extra approval for bulk exports.
- Fake data or properly reduced-identifiability versions for sharing bugs.
- DLP or sharing controls within practical scope.
- Schedule and mechanism to dispose of temp files, caches, and logs afterward.

Never promise “nobody can take screenshots” unless verifiable; govern both **human workflows and technical controls**.

### 16.3. Ending Access Does Not Delete Exported Copies

If a user already downloaded a CSV, IAM expiration does not erase the file. Before closing the record, verify **whether data was exported, file locations, recipients, purpose, expiry, and disposal plan**.

## 17. Temporary Access for Support Staff and Vendors

### 17.1. Support Staff

Support often needs to view account info, progress, or learner requests. Design **task-based support tools**:

- View only info needed to resolve the request.
- Require ticket IDs and object binding.
- Hide sensitive fields when unnecessary.
- No bulk viewing across all users.
- Monitor anomalous views or views unrelated to tickets.
- Restrict copies in support emails/chats.

Never force all support staff into the production database just because an appropriate admin UI was never built.

### 17.2. Technical Vendors

When external parties must fix bugs, additional questions arise:

1. Who determines purposes and who processes on instruction?
2. Have contracts, service scopes, and security/data conditions been evaluated?
3. What permissions does the vendor receive and who approves?
4. Do they actually need real user data, or only redacted logs?
5. Can a session broker or internal operator mediation be used?
6. Are there subprocessors, remote tools, session recordings, or cross-location transfers?
7. How are access and data copies revoked/handled when work finishes?

**A signed contract does not automatically permit vendor accounts to view all data**, and a support ticket does not replace sharing bases/conditions under applicable law.

### 17.3. Contractor Accounts at Contract End

Temporary access might expire properly on System A while VPN accounts, log stores, or Tool B tokens remain live. Maintain an **identity–resource–credential inventory** and thorough offboarding workflow.

## 18. Service Accounts and Automation Must Not “Borrow” Emergency Paths

### 18.1. Machine Identities Differ from Human Identities

A scheduled job may need to read personal data for a defined purpose. It should use a **service identity** with dedicated permissions, rather than reusing emergency or employee admin accounts.

### 18.2. Three Distinct Risks

| Risk | Measure |
| --- | --- |
| Job secrets lack expiry, shared broadly. | Credential management/rotation, per-service permissions. |
| Job runs under old permissions after purpose ends. | Check current policy and state at execution time. |
| Job logs personal data into out-of-purpose logs/queues. | Payload minimization, log/queue retention, monitoring. |

### 18.3. Do Not Depend on One Super-Privileged Account

A single service account able to edit every database expands blast radius and obscures attribution. Separate tasks, scopes, and owners by system.

## 19. Relationship to Data Subject Rights Requests

### 19.1. Rights-Request Access Does Not Mean Arbitrary Viewing

Someone submits an access or rectification request. Handlers may need to inspect related profiles to locate sources and fulfill rights. Yet they need **purpose, scope, proportionate verification, and dedicated channels**, without using the request to open full histories or unrelated third-party data.

### 19.2. Do Not Create a “DSAR Exception” by Requesting Admin Rights

If a system lacks an API to execute erasure, controlled technical operations may be required. Yet **an admin grant does not waive statutory conditions or deadlines** for rights.

Legal/privacy determines rights and exceptions; engineering executes in scope; compliance/DSAR tracks evidence and responses. Never promise full deletion after running a task on only one source.

### 19.3. Privacy of Third-Party Data

An assignment access request may contain info about instructors, peers, or people appearing in files. When granting temporary access to handle it, assess **third-party protection**, redaction, and copy limits—do not let everyone with the ticket read unrelated contents.

### 19.4. Restriction of Processing or Legal Hold

Data may be retained for a defined restricted purpose. Granting temporary access does not allow using that data for behavioral analytics or advertising.

**Authority to access a data source differs from permission to process data for a new purpose.**

## 20. Retention and Deletion of Data Arising from Temporary Access

A session lasting only minutes can spawn secondary data living for years.

### 20.1. Commonly Forgotten Copies

- CSVs and downloaded files.
- Error screenshots or videos.
- SQL results saved in query tools.
- Clipboards, chats, tickets, and support emails.
- Logs, traces, and session recordings.
- Temporary workspaces, VMs, and debug containers.
- Caches, queues, data warehouses, and snapshots.
- Files collected by vendors during support.
- AI prompts/outputs if used.

A **purpose-driven disposal plan for generated data** is required, not just one command disabling a role.

### 20.2. Administrative Records Also Hold Personal Data

Employee identity, IP, device, access timestamp, and business reason can be personal data. Audits and approval records need their own **purpose, access permissions, retention, and safeguards**.

### 20.3. Avoid Accidentally Deleting Mandatory Evidence

Do not delete all audits immediately when a session ends. Certain evidence may need retention under valid obligations or defined purposes. Separate **minimal evidence** from **source data needing no further retention**, and restrict use of retained records.

### 20.4. Backups and Restores

If a grant was revoked yet an old IAM backup is restored, stale permissions can reappear. Drill restore workflows with checks for **revoked/expired permission decisions**, not merely verifying login works.

## 21. Monitoring, Alerting, and Investigating Privilege Use

### 21.1. Signals Worth Checking

| Signal | Investigation question |
| --- | --- |
| Repeated emergency activations outside severe incidents. | Is break-glass replacing standard workflows? |
| Temporary grants renewed repeatedly. | Is there a standing need requiring a narrower dedicated role? |
| Accessing datasets unrelated to the ticket. | Is scope or purpose control flawed? |
| Bulk data exports during an expected read-only session. | Did tools grant excess rights or get bypassed? |
| Sessions active past `expires_at`. | Are tokens, connections, jobs, or revocation broken? |
| Vendor accounts accessing outside support windows. | Are offboarding or conditional controls ineffective? |
| Emergency login without an incident. | Is there anomalous access or a missing incident record? |
| Same emergency credential used by multiple people. | Can each action be attributed and investigated? |
| Audit logging stops right when elevated access activates. | Is fallback logging/alerting needed? |
| Data reappears after restore. | Were revocations and data disposals reapplied? |

### 21.2. Alerts Must Not Leak Data

An alert can state grant ID, resource type, responsible owner, timestamp, and action needing review. Never attach full assignment contents, learner profiles, secrets, or sensitive query results into wide chat channels.

### 21.3. When Out-of-Scope Usage Is Detected

1. Preserve minimal evidence and check whether the activity is ongoing.
2. Revoke/restrict permissions per workflow when needed.
3. Determine which data was viewed, edited, exported, or sent onward.
4. Analyze root cause: policy, scope, user, tool, job, vendor.
5. Assess personal data incident obligations under applicable law/contracts.
6. Execute remediation, copy handling, and appropriate response channels.
7. Record an honest timeline and verify non-recurrence.

**Never create a backdated access request** to legitimize out-of-scope behavior that already happened.

## 22. Practice Scenario: Learning Progress Sync Incident

### 22.1. Context

The learning platform stores:

- Accounts and contact info.
- Per-lesson progress and quiz results.
- Assignment files that may contain third-party data.
- Security and operational logs.
- Enterprise customer reports for relevant programs.
- An analytics store and backup copies.

One morning, learners report **progress resetting to 0%** after completing lessons. Error rates spike; SRE needs to restore service.

### 22.2. Risky Proposal

> “Grant `db_admin` and `export_all` to the entire ops team for seven days; we'll remove it once fixed.”

Problems:

- Privileges far exceed diagnosing sync status.
- Unclear what each team member needs to do.
- Bulk exports create copies of personal data.
- No verified expiration or revocation mechanism.
- Fails to separate viewing data from editing learning results.
- Third-party data in files may be exposed out of purpose.
- The “seven days” window lacks any concrete remediation plan.

### 22.3. Option 1 — Minimize Permissions First

The team can:

1. Inspect alerts and aggregated metrics.
2. Use test accounts or masked logs to reproduce the bug.
3. Narrow failing records via controlled reference IDs.
4. Grant a **restricted diagnostic view** showing only status codes, timestamps, and sync errors—without emails or assignment contents.
5. Allow only one or a few assigned responders to read during a defined window.
6. If records must be fixed, create a **conditional operation** with separate approval rather than turning read access into write access.

### 22.4. Illustrative Sequence

| Scenario timestamp | Event | Control |
| --- | --- | --- |
| 09:00 | SRE spots error-rate spike. | Open incident, assess initial impact. |
| 09:10 | Team checks metrics and test accounts. | No real-data permissions needed yet. |
| 09:25 | Need to inspect a few specific statuses. | Create request with narrow scope and purpose. |
| 09:35 | Authorized approver grants JIT after checking conditions. | Read-only on restricted view granted. |
| 09:40–10:10 | Engineer inspects scoped records. | Audit metadata, block unneeded exports. |
| 10:15 | Finds worker retry overwriting with stale status. | Shift to code/queue fix and change review. |
| 10:40 | Diagnosis finishes. | Revoke access early; verify sessions/tokens. |
| Post-incident | Post-review and QA of repaired data. | Assess learner impact and rights if needed. |

Timestamps are **operational illustrations**, not SLAs or mandatory legal deadlines.

### 22.5. What If Central IAM Is Also Down?

When JIT cannot activate and the system requires recovery under emergency criteria, consider a **pre-designed, tested, protected break-glass path**.

Runbooks must distinguish **IAM/infrastructure recovery permissions** from **learner-profile reading permissions**. If fixing a network config resolves the outage, never default to using emergency accounts to read assignment contents.

### 22.6. What If Responders Must View Real Profiles?

Only with valid reason, basis, and conditions, use a controlled read channel with minimal fields. Log scope, reason, viewer, outcome, and any created copies.

**Never put personal contents into external AI/chat tools just because it is an emergency.**

### 22.7. What If Something Goes Wrong During Handling?

An engineer accidentally exports more people's data than needed. This is not “just delete the file.” Identify data, destinations, recipients, obligations, and risks; reclaim/handle per workflow and document honestly.

### 22.8. Scenario Conclusion

A sound access mechanism lets teams **recover quickly without throwing every door wide open**: ticket-based access, field and action limits, short windows, prepared emergency paths when genuinely needed, post-review evidence, and handling for generated data.

## 23. Additional Scenarios

### 23.1. Vendor Requests Access at Midnight

An infrastructure vendor wants to log into production to inspect a hard-to-reproduce bug. Verify role/contract, processing conditions, approvers, monitoring plan, and scope. If no standing channel is authorized, never lend an internal employee's personal credentials.

### 23.2. Support Agent Wants to View a Relative's Profile

Even with a support role, viewing a relative's profile unrelated to a task signals out-of-purpose use. Check access reason, owner, permissions, and anomaly alerts; never cite “account had permission” to conclude validity.

### 23.3. Engineer Needs to Fix Progress After Read Access Was Granted

A read-only JIT grant does not authorize editing `progress_percent`. Writing changes can impact certificates or reports; requires controlled actions, authorized decision-makers, and integrity tests.

### 23.4. Admin Privileges Granted During Security Testing

Security testing may require elevated privileges, yet still needs **purpose, environment, permitted data, evidence logging, and result handling**. Never use such privileges to extract personal data beyond scope.

### 23.5. Access System Fails When Recovery Is Needed

Lacking tested fallback accounts can deadlock operations. Conversely, storing a fallback account in an unprotected shared file creates another risk. Run **controlled drills** and protect/monitor emergency channels.

### 23.6. User Requested Erasure, Yet Logs Remain

An engineer requests JIT log access to trace root cause. Data may need processing for system protection or investigation under appropriate conditions, yet never use the grant as a basis for out-of-scope processing or indefinite log retention.

### 23.7. Report Contains Children's Data

Access to an “academic-staff-only” dashboard may include children's data. Check subjects, actual authorized viewers, granularity, and enhanced statutory conditions; never assume academic admins may view all children's data by default.

### 23.8. Emergency Account Regularly Used for Deployments

If a team uses break-glass weekly to deploy, revisit **release workflow design and standard JIT permissions**. Repeated emergency paths cease to serve their purpose and mask the need to fix standard controls.

## 24. Responsibilities and RACI

**RACI** distinguishes Responsible (R), Accountable for outcome (A), Consulted (C), and Informed (I). This matrix is only an internal example and **does not alter statutory liability**.

| Activity | Requester | Data/System owner | Security/IAM | Privacy/Legal | Incident/Business owner |
| --- | --- | --- | --- | --- | --- |
| Describe need and scope | **R** | C | C | C when needed | **A** for business goal |
| Define minimal data | C | **A/R** | C | C | I |
| Identify legal conditions | C | C | C | **A/R** advise per authority | I |
| Design JIT/PAM permissions | I | C | **A/R** | C | I |
| Approve grant | C | C | R workflow mgmt | C | **A** or delegated |
| Execute task | **R** | C | R technical conditions | I | **A** coordinate |
| Monitor session and scope | I | C | **A/R** | C when needed | I |
| Revoke and verify | C | C | **A/R** | C if data/incident | I |
| Post-review break-glass | C | C | R | C | **A** or independent reviewer |
| Investigate out-of-purpose use | C | C | R technical | R privacy obligations | **A** per incident workflow |

Organizations may structure authority differently. What matters is **who actually approves, who ensures permissions are stripped, who verifies whether data was exported or misused, and who reports incidents when required**.

## 25. Measurement and KPIs/KRIs

Do not evaluate access controls merely by “we bought PAM.” Measure effectiveness and impact on data.

| Metric | Meaning | Warning if misused |
| --- | --- | --- |
| % of privileged permissions standing permanently. | Finds scope reducible via JIT. | Never blindly strip needed ops rights without a plan. |
| Overdue temporary grants still active on resources. | Actual revocation failures. | Ticket status isn't enough; check sessions/tokens. |
| Break-glass uses outside defined criteria. | Are emergency paths bypassing procedures? | Don't just count occurrences and ignore severity. |
| % of grants with complete ticket/purpose/scope/owner. | Accountability level. | Full fields that don't match reality remain risky. |
| Time from task end to revocation. | Privilege lingering latency. | Must include all credential types and jobs. |
| % of privileged sessions reviewed by risk. | Post-review effectiveness. | Collecting excessive audit data creates risk too. |
| Out-of-scope accesses/exports detected. | Ability to catch drift. | Rising detections may reflect better monitoring. |
| % of vendors offboarded across all systems. | Lingering access risk. | Check credentials, VPN, repos, exported data. |
| Emergency privileges unusable during drills. | Risk of failing service recovery. | Never use overly broad real access just to test. |
| Restores resurrecting revoked grants. | IAM/authorization recovery flaws. | Drill and verify before reopening service. |
| Data exports lacking owner/expiry. | Risk of losing personal data control. | Cover copies outside primary tools too. |

### 25.1. Never Optimize for One Metric Alone

A “0-minute provisioning” goal can push teams to skip reviews. A “nobody holds elevated permissions” goal can leave the organization unable to recover systems. Balance **ability to perform work with substantive controls and recovery time**.

### 25.2. Measuring Residual Risk

If an organization claims JIT lowered risk, verify:

- Are long-lived tokens still issued?
- Do sessions stay alive after permissions expire?
- Are other data paths left unblocked?
- Can bulk data be exported in a short window?
- Do audits hold sufficient evidence while protecting sensitive content?

A design that is **short-lived on paper** is not necessarily short-lived in practice.

## 26. Testing Temporary Access and Emergency Privilege Systems

### 26.1. Test Case Suite

| Scenario | Expected result |
| --- | --- |
| Person without a ticket requests elevated access. | Not granted via standard flow; routed for proper review. |
| Person has ticket for wrong system. | Denied as resource out of scope. |
| Has read permission, tries exporting. | Blocked or requires separate export permission/approval. |
| Grant before start time. | Cannot activate early. |
| Grant hits expiration timestamp. | New actions under old scope blocked. |
| Session/token still alive after revocation. | Controlled/terminated per design; drift detected. |
| Job enqueued before grant expired. | Policy and purpose rights checked at execution time. |
| Processing purpose changes while grant is active. | Cannot automatically serve the new purpose. |
| User's processing permission revoked per rights decision. | Grant cannot act as a bypass around restrictions. |
| Accessing logs containing sensitive data. | Appropriate filtering, masking, and limits exist. |
| Vendor finishes task early. | Permissions revoked early and offboarding checked. |
| Central IAM system fails. | Pre-designed break-glass can restore essential functions. |
| Break-glass triggered without qualifying incident. | Blocked or alerts/triggers anomaly review per design. |
| Standard approvers unreachable. | Only pre-authorized fallback path used when criteria met. |
| Central audit unavailable. | Proportionate fallback evidence/monitoring exists for emergencies. |
| After restoring an old IAM backup. | Revoked grants do not reactivate automatically. |
| Employee copies data into ticket/chat. | Copy paths limited/detected and copies handled appropriately. |
| Children's or third-party data among subjects. | Permissions and operations assessed with enhanced protections where applicable. |
| Testing with mock data. | Never need real user-data access just to test features. |
| Closing record without revocation evidence. | Closure blocked/flagged for missing items per workflow. |

### 26.2. Periodic Break-Glass Drills

Drills can use **simulated environments or controlled test scopes** without viewing real personal data. Verify:

- Fallback channels still work when a dependency is disabled per scenario.
- Authorized staff know how to activate and log events.
- Credentials, sessions, and audits can be revoked/restored properly.
- Monitors receive alerts.
- Post-drill grant records no longer remain active.
- Test environments create no unexpected live access paths.

### 26.3. Testing After Architecture Changes

Changing SSO, IdP, PAM tools, cloud accounts, token lifetimes, access rules, providers, or database structures requires **re-testing both standard and emergency paths**. Never wait for a real outage to discover emergency accounts depend on the broken system.

## 27. Common Mistakes and Misconceptions

| Mistake | Consequence | Fix |
| --- | --- | --- |
| “Admin permission means allowed to view all data.” | Used outside valid purposes. | Separate technical authorization from processing basis/purpose. |
| “Temporary, so grant everything for a week for convenience.” | Permissions too broad and outlive the task. | Narrow fields/actions/time; use JIT. |
| “Break-glass is for anything urgent.” | Emergency path abused. | Define severe incident criteria and post-review. |
| “Shared accounts are easy to operate.” | Hard to attribute actor. | Individual identities or trustworthy attribution mechanisms. |
| “Just require a ticket ID.” | Ticket alone doesn't prove scoped authority. | Verify purpose, approver, data, and actions. |
| “Read-only roles carry zero risk.” | Can still read/export sensitive info. | Check data, subjects, exports, and monitoring. |
| “Expiring the IAM grant is enough.” | Tokens/sessions/jobs keep running. | Enforce revocation checks at execution time. |
| “Debugging means all logs are needed.” | Over-collects data and exposes unrelated info. | Log only needed fields, mask content. |
| “More detailed session recordings are always better.” | Duplicates content, secrets, and employee data. | Assess purpose, minimization, permissions, and retention. |
| “Removed vendor VPN so we're done.” | Tokens, repos, apps, exports may remain. | Offboard against comprehensive inventory. |
| “MFA is down so allow everyone.” | Opens uncontrolled access. | Pre-designed, conditional emergency path. |
| “Emergency privilege waives incident/notification duties.” | Skips applicable obligations. | Check legal/contractual conditions; separate incident response. |
| “Granted read, so self-edit data too.” | Damages integrity and rights. | Separate approval for writes/deletes. |
| “Restoring IAM lets old grants resume.” | Revoked privileges resurrect. | Reapply revocation decisions post-restore. |
| “Deleting the CSV means no copies remain.” | File may live in chat, email, backups, logs. | Data inventory and disposal workflow. |
| “Legal approved, so every query is valid.” | Approval conditions may be narrower than operations. | Check actual flows and grant scope. |
| “All sensitive requests must wait days.” | Obstructs needed response or drives workarounds. | Tier by risk; prepare JIT/break-glass upfront. |
| “Once emergency access ends, no review needed.” | Unknown what data was viewed, exported, or misused. | Revoke, post-review, and remediate. |

## 28. Self-Check Questions

**Q1.** How do standing access, JIT, and break-glass differ?

**Hint:** Standing access serves recurring duties; JIT activates only when need and expiry exist; break-glass is a fallback path for severe incidents following pre-designed procedures.

**Q2.** Can an engineer with `db_admin` automatically use learner data for HR analysis?

**Hint:** No. Technical roles do not replace purpose, basis, and data processing conditions.

**Q3.** Why provide a diagnostic view instead of full-database read access?

**Hint:** Reduces fields, records, and personal info handlers can see; supports resolving the exact task.

**Q4.** A token remains valid after its grant expires. What must be checked?

**Hint:** Execution-time authorization checks, session revocation, token TTLs, jobs, and credentials.

**Q5.** Should break-glass depend entirely on an IdP that could fail?

**Hint:** Fallback paths must be designed and tested against dependency scenarios while still protecting identities, credentials, and post-reviews.

**Q6.** If approvers are unreachable during a severe outage, can staff toggle `allow_all`?

**Hint:** No. Pre-prepared emergency channels and alternate delegations are needed, with appropriate conditions, monitoring, and post-review.

**Q7.** Why does a support ticket not authorize viewing a user's entire history?

**Hint:** A ticket is only a work reason; data scope and permissions must be proportionate to the required task.

**Q8.** Should viewing one record and exporting everything share the same permission?

**Hint:** No. Exports create persistent copies with distinct risks, needing separate scope and conditions.

**Q9.** Does session recording pose privacy risks?

**Hint:** Can capture personal data, secrets, or employee info; needs minimization, access protection, and retention.

**Q10.** Does IAM role expiration delete a CSV a user already downloaded?

**Hint:** No. Exported copies must be governed with purpose-based disposal plans.

**Q11.** A job was enqueued while access was active, yet executes after revocation. How should this be handled?

**Hint:** Check policy and decisions at execution time, not just at job creation.

**Q12.** Why avoid using break-glass accounts for routine deployments?

**Hint:** Turns an emergency path into hard-to-monitor standing privileges; build proper JIT/operational workflows instead.

**Q13.** When a vendor finishes troubleshooting, what is needed besides closing the ticket?

**Hint:** Revoke credentials, sessions, app/VPN permissions, check exports, and obtain offboarding evidence.

**Q14.** If data is restricted under subject rights or legal hold, does a temporary grant unlock it for a new purpose?

**Hint:** No. System access permissions do not override purpose constraints, bases, and valid exceptions.

**Q15.** Does a KPI of “100% tickets closed on time” prove temporary permissions were revoked?

**Hint:** No. Must verify roles, tokens, sessions, jobs, and data copies within scope.

**Q16.** A break-glass activation lacks an incident ID. Should it immediately be concluded a violation?

**Hint:** Investigate context, reason, evidence, and fallback procedures; never conclude validity or misconduct from a single metadata field alone.

## 29. Temporary Access and Emergency Privileges Checklist

### A. Before Granting Access

- [ ] Task, purpose, and accountable owner defined.
- [ ] Options needing lower privilege or no real personal data tried first.
- [ ] Needed data, subjects, fields, systems, and environments identified.
- [ ] Processing bases/conditions and obligations checked under applicable law/contracts.
- [ ] Additional review performed for sensitive, children's, employee, or third-party data when needed.
- [ ] Read, write, delete, and export permissions separated; not one role for everything.
- [ ] Ticket/incident/purpose ID, owner, and authorized approval record exist.
- [ ] Time window defined, never indefinite by default.
- [ ] Conditions verified for restricted data or active rights requests.
- [ ] Vendors/external parties have reviewed roles and access conditions.
- [ ] Verification mechanism and minimal audit fields defined.

### B. Activation and Operation

- [ ] User authenticated and grant bound to exact identity.
- [ ] Access granted per approved scope and purpose.
- [ ] Enhanced measures like step-up auth/monitoring enforced where appropriate.
- [ ] Clients prevented from forging `is_approved=true` in place of backend decisions.
- [ ] Current permissions checked at execution time for risky operations.
- [ ] Exports, data copying, and out-of-scope vendor/AI transfers restricted.
- [ ] Access logs capture sufficient metadata without recording excess sensitive contents.
- [ ] Alerts fire on out-of-scope, after-hours, or over-limit usage.
- [ ] Early-termination mechanisms exist if purpose ends, risk rises, or conditions lapse.
- [ ] For break-glass, emergency criteria, delegated actors, and independent fallback channels defined.
- [ ] Break-glass never used to bypass normal procedures just for speed.

### C. Closure and Post-Review

- [ ] Related roles, tokens, sessions, credentials, VPNs, and jobs revoked/checked.
- [ ] Never rely solely on ticket status to claim revocation.
- [ ] Actions reconciled against permitted purpose and scope.
- [ ] Checked whether data was exported, shared, or copied.
- [ ] Copies in files, tickets, logs, caches, queues, and AI/vendors handled per rules.
- [ ] Outcome evidence, reviewer, and remaining residue have clear owners.
- [ ] Anomalies or mishandling escalated to incident/legal workflows when needed.
- [ ] Revoked permissions do not resurrect after syncs or restores.
- [ ] Grant records and audits have appropriate purpose, access rights, and retention.
- [ ] Runbooks updated from lessons learned and drills.

### D. Periodic Governance

- [ ] Standing privileged access inventory reviewed to minimize where possible.
- [ ] Extended temporary grants or repeated break-glass uses reviewed.
- [ ] IdP/PAM/SSO outage scenarios drilled in safe environments.
- [ ] Updated upon changes to APIs, cloud accounts, vendors, tokens, or sensitive data.
- [ ] Actual overdue grants, live sessions, exports, and drift tracked.
- [ ] Clear division across product, data owner, IAM/security, privacy/legal, and approvers.
- [ ] Never assume access is safe solely because MFA or expiry was configured.

Checklists only assess **process and control maturity**; they do not replace legal analysis, privacy assessments, or verification that a system behaves properly in reality.

## 30. Conclusion

**Temporary access and emergency privileges are complementary mechanisms:** temporary access reduces standing privileges for planned or assessable tasks; break-glass preserves recovery capability in severe incidents when normal paths fall short. Both must bind tightly to **purpose, data, actions, identity, time, authority, monitoring, and revocation**.

Within **SECURITY_DATA_PROTECTION_PRIVACY**, internal access governance is trustworthy only when simultaneously respecting **purpose limitation, collection minimization, processing bases, transparency, data subject rights, Privacy by Design, recipient management, retention/deletion, and impact assessment**. High-privilege operators may need to fix systems, yet that never turns personal data into a free-for-all resource.

**Before granting temporary access or activating break-glass, ask: “Who needs to perform which action for what purpose, can less data and fewer rights be used, when will access genuinely lose effect, and who can prove data and sessions were controlled afterward?”**
