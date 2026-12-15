# Overdue Escalation in Access Recertification: Routing to the Right Owner, Handling Risk Properly, and Verifying Revocation

**Overdue escalation** in **Access Recertification** is the process of **detecting, reminding, escalating, intervening, and tracking remediation** for access review items that **lack a valid decision or remain unremediated past their committed deadline**. The goal is not merely nudging reviewers to click a button, but ensuring **risky access is never retained indefinitely due to non-response**, decisions are made **with proper authority**, and revocation requests **are genuinely enforced**.

A recertification campaign might send 2,000 items to managers and application owners. If 150 items become overdue, the system must know **which items carry high risk, who is currently accountable, why they are delayed, whom to notify next, whether temporary restrictions are needed**, and **when the issue can be concluded as resolved**. Those questions define the scope of overdue escalation.

This lesson belongs to the **Access recertification** chapter of module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE**. The broader context is **Joiner–Mover–Leaver (JML) IAM lifecycle management**: identity proofing, account creation, access provisioning, review upon duty changes, and revocation when a relationship ends. Escalation must connect data across **HR/VMS, IAM/IGA, IdP/SSO, SCIM, RBAC/ABAC, PAM/PIM, service accounts, and auditing** to prevent **residual access**.

**Core principle:** **Overdue neither automatically means “keep access” nor always means “delete access immediately.”** The decision depends on **policy, risk, access type, JML state, verifiability, and operational impact**. For privileged rights or Leaver subjects, delays must be treated as time-bound security issues; for production systems relying on service accounts, compensating controls and safe change plans are required.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain **overdue escalation** and distinguish it from **reminders, reviewer reassignment, access certification, remediation, and incident response**.
2. Classify overdue types: **unreviewed, missing info, unapproved, unrevoked, un-read-back, and expired exceptions**.
3. Design auditable **deadlines, internal SLAs/SLOs, timers, risk thresholds, escalation paths, and closure criteria**.
4. Avoid two mistakes: **auto-KEEP when nobody responds** and **blind auto-REVOKE disrupting critical systems**.
5. Select backup reviewers, owners, and appropriate management levels; check **delegation, conflicts of interest/SoD** during escalation.
6. Distinguish **review decision completion** from **remediation completion** and **verified effective access**.
7. Connect **Joiner–Mover–Leaver** events, contractors, federated subjects, and workload/service accounts to escalation priorities.
8. Design notifications, workflows, dashboards, logs, evidence, and quality metrics.
9. Apply escalation workflows to **privileged access, data export, tokens, sessions, direct grants, and cross-app entitlements**.

## 2. What Is Access Recertification and Where Does Escalation Fit?

**Access recertification** is the process by which an **authorized** person or body re-confirms existing granted entitlements: **whether they are still needed, properly scoped, aligned with duties, and compliant with policy**. It is typically an access review organized by campaign, risk, or event.

An illustrative item:

~~~text
Review item: RI-904
Subject:      P-2048
Account:      crm-P-2048
Entitlement:  customer.export@tenant-A
Grant source: direct ACL
Reviewer:     Customer Data Owner
Due:          2026-12-10 17:00 +07:00
Status:       PENDING_REVIEW
Risk:         HIGH
~~~

If the deadline passes without a valid KEEP/REVOKE/MODIFY decision, the item becomes **review overdue**. If the reviewer picked REVOKE yet the target CRM still allows export past the execution deadline, the item is **remediation overdue**. Both need escalation, yet **they do not follow the same playbook**.

### 2.1. Distinguishing Activities

| Activity | Purpose | Replaces Escalation? |
|---|---|---|
| **Reminder** | Alerts the accountable party before/near deadline | No; communication step only |
| **Escalation** | Transfers accountability or priority to higher/more suitable authority | It is the backlog-resolution mechanism |
| **Reassignment** | Moves item to an authorized alternate reviewer | Can be one action within escalation |
| **Certification decision** | KEEP, REVOKE, MODIFY, ESCALATE... | Does not prove access changed |
| **Remediation** | Removes or narrows access per decision | Can become overdue separately |
| **Readback/verification** | Proves target genuinely applied desired state | Closure condition for many items |
| **Security incident** | Responds to suspected abuse/compromise or urgent danger | Can run in parallel without waiting for campaign |
| **Exception management** | Tracks cases not yet remediable with risk owner and expiry | Not a way to artificially close items |

**“Reminder email sent” is not “escalation succeeded.”** You must know whether the escalated recipient accepted responsibility, took action, and whether the outcome was verified.

## 3. Four Separate Deadline Clocks

A system can bind a recertification item to multiple timestamps:

1. **Review due time**: Deadline for the reviewer to submit a valid decision.
2. **Remediation due time**: Deadline to apply REVOKE/MODIFY at the target.
3. **Verification due time**: Deadline to capture readback or negative tests per policy.
4. **Access expiry / JML effective time**: Moment access **is no longer allowed to exist**, independent of campaign schedule.

Example:

~~~text
03/12    Campaign assigns item to reviewer
08/12    Reviewer decision deadline
09/12    Reviewer selects REVOKE (already 1 day late)
10/12    Connector access-removal deadline
11/12    Target still allows -> remediation overdue
12/12    Readback deadline -> verification overdue

However:
07/12    Contractor's engagement ended.
         Contractor access must be handled per
         Leaver policy starting 07/12,
         DO NOT wait for campaign deadlines 08–12/12.
~~~

**Security event milestones can arrive before the review deadline.** A sound escalation system never uses a campaign deadline to legitimize an improper access window after Leaver.

### 3.1. SLA, SLO, and Policy Deadline

- **Deadline:** Specific cutoff for an item/campaign.
- **Internal SLA:** Accountability and timing commitment between teams, if established by the organization.
- **Operational SLO:** Processing quality target, which may differ from mandatory obligations.
- **Policy enforcement deadline:** Time when access must lose effect per policy.

There is no universal international rule requiring escalation after “three days.” Handling intervals must be designed by **business owners, IAM governance, and security** based on risk and operational realities.

## 4. Overdue States That Must Be Classified

| Overdue Type | Symptom | Typical Owners Involved | Priority Action |
|---|---|---|---|
| **Assignment overdue** | Item lacks an authorized reviewer | Campaign owner, manager hierarchy | Assign the right reviewer |
| **Decision overdue** | Reviewer has not chosen KEEP/REVOKE/MODIFY | Reviewer, reviewer manager, resource owner | Remind, escalate, assess risk |
| **Information overdue** | Missing evidence, unclear permissions | App owner, IAM data steward | Supplement data, do not guess |
| **Approval overdue** | Exception proposed yet approver unresponsive | Risk owner, approver delegate | Escalate independent approval |
| **Remediation overdue** | REVOKE/MODIFY not yet applied | IAM provisioning, target owner | Fix connector/target, compensating control |
| **Verification overdue** | Operation sent yet effective access unverified | Target owner, verification team | Readback, appropriate negative tests |
| **Exception expiry overdue** | Exception past TTL still unclosed/unreviewed | Risk owner, security | Re-review or block per policy |
| **Ownership overdue** | Reviewer or service owner became Leaver | HR/VMS, service catalog owner | Reassign, prevent orphan rights |

**Do not lump all of these under one “PENDING” label.** Without reason codes, operations teams easily email the wrong people and overlook high-risk access still in effect.

## 5. Why Is Overdue Escalation a Security Control?

Recertification spans multiple groups: managers understand duties, app owners understand permissions, security understands SoD, and IAM operates connectors. Reviews stall when reviewers are busy, depart, misunderstand privileges, or source data is wrong.

Without escalation, such items will:

- Keep being treated as **valid access because nobody rejected them**.
- Cause **privilege creep** after Mover and project completion.
- Retain unconfirmed **admin/export/delete** rights.
- Mask **ownerless accounts** and abandoned service principals.
- Make campaigns report “done” while **REVOKE remains unapplied**.
- Lengthen the window where systems accept **stale tokens/sessions/grants**.
- Leave **SoD conflicts, cross-tenant access**, and lingering exceptions open.

**Escalation establishes accountability and resolution**, yet works only if it produces **verifiable outcomes**. Sending daily emails adds no security when nobody has authority to resolve the issue.

## 6. Risk Stratification to Choose Escalation Paths

One day overdue for `wiki.read` vs. `production.admin` must not receive the same handling.

| Illustrative Risk Tier | Example | Escalation Direction |
|---|---|---|
| **Low** | Reading non-sensitive internal docs | Remind reviewer, route to owner on schedule |
| **Medium** | Editing limited project tickets/data | Escalate to manager/app owner if decision missing |
| **High** | Exporting sensitive data, cross-project access | Security/data owner coordination, temporary limit if needed |
| **Very high/privileged** | Cloud admin, IdP admin, signing keys, production secrets | Prioritize handling; may temporarily restrict/revoke upfront per policy |
| **Lost eligibility** | Leaver, expired contractor, compromised identity | Trigger JML/incident immediately; campaign never delays revoke |

### 6.1. Risk-Scoring Factors

- **Action:** read, write, export, approve, delete, administer.
- **Resource:** production/staging, tenant, project, data classification.
- **Privilege reach:** Can it grant access to others, alter policies, or access credentials?
- **Subject:** Human, contractor, guest, service account, privileged persona.
- **Identity state:** Active, suspended, Mover, engagement ended, unknown.
- **Grant provenance:** Standard role, direct grant, JIT, exception, unowned access.
- **Authentication/session:** Are long-lived tokens/credentials/sessions present?
- **Data confidence:** Are snapshot and IdP/SCIM/target sync trustworthy?
- **Remediation feasibility:** Safe to remove immediately or has production dependencies?
- **Threat intelligence:** Are signs of ongoing abuse/compromise present?

**Risk tiers must not be arbitrarily self-declared by requesters/reviewers.** Base them on the entitlement catalog, resource classification, policies, sources of truth, and security signals.

## 7. Illustrative Time-Based Escalation Matrix

An operational matrix may anchor on **T = decision deadline**, with intervals **strictly illustrative for learning**:

| Illustrative Milestone | State | Recipients | Action |
|---|---|---|---|
| **T−5 business days** | Approaching due | Reviewer | Task reminder, list of items to review |
| **T−1 day** | Nearly due | Reviewer and registered delegate | Highlight priority and escalation path |
| **T** | Due | Reviewer/campaign owner | Flag undecided items |
| **T+1 day** | Overdue Level 1 | Reviewer manager + app/data owner | Require action or justified reassignment |
| **T+3 days** | Overdue Level 2 | IAM governance + risk owner | Decide risk-based restriction/exception |
| **T+5 days** | Overdue Level 3 | Security lead/appropriate executive unit | Trigger critical backlog resolution |
| **After REVOKE decision** | Separate remediation timer | Connector/target owner | Apply and verify within privilege SLA |

**These milestones are neither mandatory recommendations nor universal numbers.** Leaver accounts or privileges showing signs of abuse must be handled **immediately per policy**, never waiting for T+3/T+5. For routine access tied to live jobs, escalation may prioritize **reassignment and need verification** before disrupting systems.

### 7.1. Business Days or Calendar Days?

Explicitly define:

- Whether deadlines count **business days** or **calendar days**.
- Timezone, cutoff hour, holidays, and reviewer timezone.
- When timers may validly pause: e.g., awaiting source-data repair with an assigned owner.
- Whether deadline extensions are permitted, who approves them, and how many times.
- Policy-mandated JML/revocation milestones **must not be extended** merely because review deadlines moved.

Avoid editing `dueAt` directly to “wipe overdue debt”; preserve **originalDueAt, extendedDueAt, extensionReason, approver, and audit trail**.

## 8. Escalation Must Route to the Right Person

Escalation paths represent an **accountability chain**, not merely an org chart.

~~~text
Review item
  ├─ Current reviewer
  ├─ Reviewer delegate / backup reviewer
  ├─ Authorized manager or sponsor
  ├─ Application / resource / data owner
  ├─ IAM campaign owner + connector owner
  ├─ Security / privileged access / SoD owner
  └─ Risk owner and leadership per severity
~~~

### 8.1. Cases Requiring Reassignment

- Reviewer became **Leaver** or reviewer's engagement ended.
- Reviewer became Mover and no longer manages the resource.
- Reviewer is on extended leave; verified delegate exists.
- Reviewer has a conflict of interest, reviewing their own access.
- Reviewer lacks entitlement context; app owner needed.
- Item is unowned or misassigned due to wrong identity mapping.

**Never replace a reviewer with a generic admin account** to bulk-mark KEEP. The new reviewer must hold authority, scope, and ability to justify decisions.

### 8.2. Managing Reviewer Delegation

A delegate can act while a manager is away, provided checks verify:

1. Who granted delegation and for what duration?
2. Which items/resources may the delegate view?
3. Can they decide on sensitive rights or only forward them?
4. Does it create self-review or an SoD conflict?
5. Does audit log both **original reviewer, delegate, and decision actor**?

Delegation must never become a way to bypass “four-eyes” controls for high privileges.

## 9. Escalation Workflow from Detection to Closure

~~~mermaid
flowchart TD
    A["Campaign / Review item<br/>deadline + scope + owner"] --> B["Scheduler evaluates<br/>clock + risk + JML state"]
    B --> C{"Valid decision before<br/>due time?"}
    C -->|Yes| D{"Decision is<br/>KEEP or REVOKE/MODIFY?"}
    D -->|KEEP| K["Verify basis + version<br/>Close review decision"]
    D -->|REVOKE/MODIFY| R["Separate remediation timer<br/>Target update"]
    C -->|No| E["OVERDUE_REVIEW<br/>Risk-based escalation"]
    E --> F{"Eligibility/incident<br/>requires urgent block?"}
    F -->|Yes| S["JML/Incident/PAM<br/>Immediate priority handling"]
    F -->|No| G["Reminder -> delegate<br/>manager -> owner/security"]
    G --> H["Decision or<br/>approved exception"]
    H --> D
    S --> R
    R --> V["Readback role, ACL,<br/>token/session, and API"]
    V --> W{"Effective access<br/>matches desired state?"}
    W -->|Yes| X["VERIFIED_CLOSED<br/>Audit + evidence"]
    W -->|No / Unknown| Y["OVERDUE_REMEDIATION<br/>Owner + compensating control + retry"]
    Y --> R
    K --> Z["Monitor TTL,<br/>JML, and next recert"]
~~~

**Diagram is for reference.** A KEEP decision may require re-evaluation if JML state changes while waiting; therefore never “lock in” long-term access on stale data without current checks.

### 9.1. Do Not Close Just Because an Email Was Sent

Status `ESCALATED` only means **escalation began**. Closure conditions must tie to a **valid decision** or **verified remediation**, depending on item and policy.

## 10. State Model for Overdue Items

An illustrative state machine:

~~~text
ASSIGNED
  └── PENDING_REVIEW
       ├── REMINDER_SENT
       ├── OVERDUE_L1
       ├── OVERDUE_L2
       ├── OVERDUE_L3
       ├── NEEDS_INFORMATION (still has owner/SLA)
       ├── REASSIGNED (retains reviewer history)
       └── DECISION_RECORDED
             ├── KEEP_VERIFIED_BY_POLICY
             ├── REVOKE_PENDING
             ├── MODIFY_PENDING
             └── EXCEPTION_APPROVAL_PENDING

REVOKE_PENDING / MODIFY_PENDING
  ├── TARGET_CHANGE_IN_PROGRESS
  ├── REMEDIATION_OVERDUE
  ├── READBACK_PENDING
  ├── VERIFICATION_FAILED
  └── CLOSED_VERIFIED

EXCEPTION_APPROVAL_PENDING
  ├── APPROVED_TIME_BOUND_EXCEPTION
  ├── DENIED
  └── ESCALATED_TO_RISK_OWNER
~~~

State names are not specific to any IGA product. What matters is **never losing history** when an item changes reviewers or extends a deadline. One item may carry **both decision-overdue and high-risk flags**, and an item may need reopening if access is found not to have disappeared.

## 11. Handling Unresponsive Reviewers

If an item stays `PENDING_REVIEW` past due:

1. **Verify item status:** Is it genuinely awaiting a decision, or did the system drop a callback?
2. **Check reviewer status:** Away, Mover, Leaver, lacking view permissions, or SSO error?
3. **Verify data sufficiency:** Did the reviewer see permission semantics, scope, and account mapping?
4. **Contextual reminder:** Include item/risk/deadline/next action.
5. **Valid reassignment:** To delegate, manager, or appropriate resource owner.
6. **Risk-based escalation:** For high privileges, security/risk owner must evaluate restriction.
7. **Record decision and provenance:** Actor, timestamp, source/evidence.
8. **Close properly:** Decision completion does not replace remediation verification.

**No response is not a KEEP decision.** If an organization has an automated overdue policy, it must be **transparently defined, tested by entitlement/risk, and logged as a policy action**, never forging a reviewer's sign-off.

## 12. Auto-KEEP or Auto-REVOKE After Deadline?

This is a sensitive design choice.

### 12.1. Why Is Auto-KEEP Dangerous?

If all undecided overdue items flip to KEEP:

- Old Mover access stays alive.
- Contractors past project end keep access.
- Standing admins and ownerless direct grants become “certified” by default.
- Campaign reports look complete despite **zero business validation**.

**Never use non-response as justification to retain access.** If enterprise policy permits temporary retention to prevent outages, record **temporary status, rationale, risk level, owner, expiry, and compensating controls**—never call it reviewer-executed recertification.

### 12.2. Why Is Blind Auto-REVOKE Also Dangerous?

If all overdue grants are automatically removed:

- A billing service account could stop running.
- Backup/DR workflows could break.
- Healthcare/operations staff on valid duties could lose access.
- A shared role across sources could get mis-scoped.

**Auto-revoke may fit** temporary grants already holding `expiresAt`, unjustified post-Leaver access, or explicit policies on special privileges. Yet check:

- Does the approved grant have a TTL/end time?
- Does removal hit the exact subject/resource without deleting another valid grant?
- Are dependencies protected and safe rollout steps in place for workloads?
- Is there rollback/re-grant **through a proper workflow** if an error occurs?
- Are readback and alerts triggered when the target fails to revoke?

**Choose via risk-based policy, not a desire to polish campaign completion numbers.**

## 13. Decision Overdue vs. Remediation Overdue

Consider two examples:

**A. Decision overdue**

~~~text
User: P-301
Access: cloud.viewer@project-A
Reviewer: Project owner
Review due: 10/12 17:00
By 11/12: No KEEP/REVOKE/MODIFY
Action: Escalate reviewer/delegate, verify duties.
~~~

**B. Remediation overdue**

~~~text
User: P-302
Access: cloud.admin@production
Decision: REVOKE (approved)
Remediation due: 10/12 18:00
By 11/12: IAM removed group yet target still grants admin
Action: Escalate target/cloud owner + security,
        address tokens/sessions/direct grants and readback.
~~~

For B, emailing the reviewer to “re-approve” **misses the root cause**. You need an incident/remediation owner capable of blocking access at the target.

### 13.1. Three Levels of “Done”

| Completion Level | Requires | Does Not Prove |
|---|---|---|
| **Decision completed** | Authorized reviewer picks justified action | Target changed |
| **Remediation applied** | Remove/modify command confirmed by target per contract | Every access path is right |
| **Verified closure** | Readback/effective-access check passes scope criteria | Zero uninventoried paths if inventory is incomplete |

Dashboards must not collapse all three into one `completed` number.

## 14. Overdue Privileged Access Needs Special Priority

**Privileged access** includes cloud admin, IdP/directory admin, DB admin, secret access, CI/CD modification rights, and permissions able to expand access indirectly.

An overdue item may involve:

- **PIM eligible role:** Able to elevate later even if not currently ACTIVE.
- **Active JIT grant:** Currently holds high rights past approved duration.
- **PAM session:** Privileged session still open after grant removal.
- **Standing admin:** Not reviewed on time.
- **Break-glass:** Needs owner, availability, restriction, and post-audit verification.
- **Privileged service principal:** Workload credential with a large blast radius.

### 14.1. Example: PIM Eligible After Mover

An employee left the Cloud team yet remains eligible for `subscription-owner`. The review campaign is overdue and the old reviewer departed. Never assume “inactive means harmless”: the user can activate it later if the system allows.

**Needed:** Reassign reviewer, check HR Mover, verify current eligibility, apply policy to restrict/withdraw unjustified eligibility, check activation ability, and audit.

### 14.2. Never Let Escalation Bypass SoD

Someone higher in the org chart does not automatically gain the right to **approve their own privileges**. Escalating to management or a risk owner must still check **separation of duties, approval authority, and evidence data**.

## 15. Leaver: Mandatory Event That Cannot Wait for Campaign Deadlines

If HR/VMS reports a user or engagement **ENDED** at 09:00, unjustified work access must be processed from the **Leaver cutoff**, without waiting for a reviewer to respond on the final day of the campaign.

### 15.1. Priority Flow

~~~mermaid
sequenceDiagram
    autonumber
    participant H as HR / VMS
    participant I as IAM / IGA
    participant C as Campaign / Escalation
    participant P as IdP / PIM / SCIM
    participant T as Target API / App
    participant A as Security / Audit

    H->>I: Leaver event + effectiveAt
    I->>C: Flag review item with Leaver risk
    C->>C: Do not wait for normal reviewer
    I->>P: Disable/revoke account & roles per policy
    I->>T: Remove local ACL + token/session path
    P-->>I: Provisioning response
    T-->>I: Target response
    I->>A: Request actual access verification
    A->>T: Readback + negative access check
    T-->>A: DENY or residual access remains
    A-->>C: VERIFIED / ESCALATE_REMEDIATION
~~~

### 15.2. Where Can Residual Access Persist?

- IdP disabled yet JWT access token remains unexpired.
- Local account still active in non-SSO application.
- Direct share or ACL outside SCIM.
- PIM eligible role unremoved.
- PAM session or SSH connection still open.
- Known PAT/API key, database credential, certificate, or secret.
- Inherited access from another group or unsynced project membership.

**Never report Leaver complete simply because the review item was marked REVOKE.** Require **actual revocation results** across mandatory target scope; open failures require an owner, compensating controls, and remediation deadline.

## 16. Mover: Reviewers May Go Overdue Because Org Info Changed

**Mover** alters department, project, location, or duties while canonical identity may stay the same. It is a common source of residual access.

Example:

~~~text
Before Mover:
  subject=P-412, role=sales_manager@tenant-A

After Mover:
  subject=P-412, role=finance_reader@project-B

Old campaign snapshot:
  Reviewer=Sales Manager
  Entitlement=quote.approve@tenant-A

Problem:
  Old Sales Manager may no longer hold accountability;
  review item remains unhandled past deadline.
~~~

How to handle:

1. Ingest Mover event from authoritative source.
2. Update **reviewer routing** across both resource owner and new manager.
3. Check whether Sales privileges remain justified under any other engagement.
4. If not, REVOKE; if an approved handover exists, create a time-bound exception.
5. Check new roles, old rights, direct ACLs, groups, and tokens/caches.
6. Read back at target and fix any source causing re-provisioning.

**Never keep Sales access because the old reviewer failed to respond**, nor delete valid access of an independent engagement simply because the primary job title changed.

## 17. Joiner and Contractor: Avoid “Legitimizing” Wrong Access

**Joiners** can receive access via **role catalog/birthright policy**; recertification helps catch over-provisioning or exceptions, yet future reviews must not substitute for upfront controls.

When a Joiner review is overdue:

- Verify the new hire completed identity proofing and has an effective engagement.
- Compare baseline access against approved role/job assignments.
- If the target over-provisioned scope, remediate per policy rather than waiting on the manager.
- Identify the right reviewer after org changes.
- Do not “provision like the previous employee” just to finish the review fast.

For **contractor/guest/federated identities**, check:

- Are sponsor/engagement still active?
- Are IdP issuer and subject mapping accurate?
- Which tenant/project does the access cover?
- Is the contract expiration earlier than the review due date?
- Do guest/SCIM accounts persist after the engagement ends?

**When a contract expires, the engagement end timestamp can be a more critical access cutoff than the campaign deadline.**

## 18. Escalation for Service Accounts and Workload Identities

A **service account** typically lacks an HR line manager. Review workflows must route to the **technical owner, service owner, application owner, or deployment team**, rather than randomly assigning the account creator.

### 18.1. Mandatory Questions When Overdue

1. Is the workload/service still active with a valid purpose?
2. Who currently owns the technical asset?
3. Is the access under review an API scope, secret access, cloud role, database grant, or local account?
4. Which credentials are in use? Are rotation/expiry in place?
5. Is it tied to production, payments, backups, or recovery?
6. Are there excess privileges or accounts with zero dependencies?
7. If the former owner became Leaver, who takes over?
8. Can network/roles be temporarily restricted or credentials safely replaced?

### 18.2. Avoid Two Extremes

**Never keep forever:** An unowned workload holding `cloud.admin` cannot be marked KEEP just because it might be running.

**Never delete immediately:** If a workload processes production payments, blind revocation can cause an outage. Perform **triage, find the owner, check dependencies, apply compensating controls, and plan revocation/reduction**, escalating according to risk.

### 18.3. Owner Leaver Does Not Mean Workload Leaver

When a service deployer leaves while the workload remains valid, **transfer ownership, inspect previously known secrets, rotate/revoke as needed, and re-evaluate permissions**. Escalation aims to **restore governance accountability**, not blindly delete production identities.

## 19. Escalation When Data and Connectors Fail

A campaign can go overdue because the reviewer **cannot make a justified decision**: connectors failed to fetch permissions, nested groups were unresolved, account mapping is uncertain, or entitlement names lack descriptions.

| Failure | Do Not Do | Proper Handling |
|---|---|---|
| Cannot read local ACLs | Assume user has no direct grants | Mark incomplete; task app owner to retrieve data |
| Unknown account owner | Match randomly by email | Correlate via identity source, investigate owner |
| Cryptic group `APP_GRP_07` | Tell manager to click KEEP | Enrich entitlement dictionary, app owner review |
| SCIM connector timeout | Close REVOKE because command was sent | Safe retry, readback, open remediation escalation |
| PDP/PEP failure | Return PERMIT to avoid disruption | Pre-approved fail-safe/degraded mode |
| HR/VMS Mover sync delayed | Keep old policy indefinitely | Check `effectiveAt`, official source, and reconciliation |
| Previously issued tokens/sessions | Only remove IdP group | Assess tokens/sessions and effective access at RS |

**Missing data is not a KEEP decision.** Separate **data remediation SLA** from **decision SLA**, while never letting data-repair delays hold back mandatory revocation on Leaver/incident events.

## 20. Escalation Coordinating with IdP, SSO, SCIM, and RBAC/ABAC

Technical layers fulfill distinct duties:

| Component | Role in Overdue Escalation | Limitation |
|---|---|---|
| **HR/VMS** | Person/engagement status, JML milestones | Unaware of all local entitlements |
| **IAM/IGA** | Campaigns, reviewer routing, policy, grant provenance, remediation | Does not prove target applied rights |
| **IdP/SSO** | Authentication/sessions, groups/claims | SSO login does not prove app roles are right |
| **Directory** | Accounts and group/nested memberships | Replicas/caches may lag updates |
| **SCIM/API connector** | Provisions/deprovisions users/groups/roles where supported | Does not auto-revoke all ACLs/tokens |
| **RBAC** | Role–permission assignments | Role name alone does not explain resource scope |
| **ABAC/PBAC** | Policies over subject/resource/action/context | Requires accurate, sufficiently fresh attributes |
| **PIM/PAM** | Eligibility, JIT activations, privileged credentials/sessions | Revoking eligibility does not terminate all sessions |
| **Target/PEP/RS** | Effective decisions at action/resource | Must check every access path |
| **Audit/monitoring** | Escalation, decision, and outcome trails | Does not replace preventive controls |

### 20.1. Once a REVOKE Decision Exists

~~~text
Decision: REVOKE customer.export@tenant-A
  |
  +-> IGA updates desired state
  +-> SCIM/API/gateway/target removes privilege
  +-> IdP/Directory removes group if grant source
  +-> PAM/PIM handles privileged eligibility/grants if any
  +-> Tokens/sessions/ACLs evaluated per policy
  +-> Resource Server denies unjustified actions
  +-> Readback + audit conclude VERIFIED or FAILED
~~~

If a step stalls, **escalation must go to that step's owner**, not loop back to the person who already completed the business decision.

## 21. Designing a Structured Escalation Policy

A policy must answer:

- Which items are in scope?
- Where are deadlines derived from?
- When are reminders sent vs. true escalations triggered?
- Which risk tiers/subject kinds receive priority?
- Who is the reviewer/owner/delegate chain?
- Who holds authority for extensions, exceptions, and temporary restrictions?
- Which situations mandate invoking security incident or Leaver workflows?
- When does escalation advance to the next tier?
- When can an item validly pause and with what evidence?
- When does it close as **DECISION_COMPLETE** vs. **VERIFIED_CLOSED**?

### 21.1. Illustrative YAML Sample

~~~yaml
# Policy illustration; NOT a standard schema for any product.
policyId: access-recert-overdue-v1
scope: corporate-access-recertification
timezone: Asia/Ho_Chi_Minh
timeBasis: business-days
defaultActionOnNoResponse: ESCALATE_NOT_AUTO_KEEP
decisionEscalation:
  - level: 0
    trigger: before-due
    offsetBusinessDays: -2
    notify: [reviewer]
  - level: 1
    trigger: after-due
    offsetBusinessDays: 1
    notify: [reviewer, reviewerManager, campaignOwner]
  - level: 2
    trigger: after-due
    offsetBusinessDays: 3
    notify: [resourceOwner, iamGovernance]
  - level: 3
    trigger: after-due
    offsetBusinessDays: 5
    notify: [securityRiskOwner]
riskOverrides:
  - condition: SUBJECT_ENGAGEMENT_ENDED
    action: INITIATE_LEAVER_CONTROL_IMMEDIATELY
  - condition: PRIVILEGED_HIGH_RISK
    action: EVALUATE_TEMPORARY_RESTRICTION_BY_POLICY
remediation:
  separateDeadline: true
  requiresTargetReadback: true
  onVerificationFailure: OPEN_REMEDIATION_ESCALATION
exception:
  ownerRequired: true
  expiryRequired: true
  compensationRequiredByRisk: true
audit:
  preserveOriginalDueAt: true
  preserveReassignmentHistory: true
  preserveDecisionAndVerification: true
~~~

**Note:** Offsets `-2/+1/+3/+5` are simulated values for learning. Adapt real policies to business hours, holiday calendars, risk levels, and operational needs.

## 22. Overdue Item Data: Separating Decision and Remediation

JSON example:

~~~json
{
  "campaignId": "RECERT-2026-Q4",
  "reviewItemId": "RI-904",
  "subject": {
    "kind": "HUMAN",
    "canonicalId": "P-2048",
    "engagementId": "ENG-712"
  },
  "entitlement": {
    "applicationId": "crm",
    "permission": "customer.export",
    "tenantId": "tenant-A",
    "grantSource": "direct-acl",
    "riskTier": "HIGH"
  },
  "review": {
    "assignedReviewer": "DATA_OWNER_A",
    "originalDueAt": "2026-12-10T17:00:00+07:00",
    "currentDueAt": "2026-12-10T17:00:00+07:00",
    "decision": null,
    "decisionAt": null,
    "status": "OVERDUE_L1"
  },
  "escalation": {
    "level": 1,
    "reason": "DECISION_OVERDUE",
    "assignedActionOwner": "IAM_CAMPAIGN_OWNER",
    "lastNotifiedAt": "2026-12-11T09:05:00+07:00",
    "nextActionAt": "2026-12-12T09:00:00+07:00"
  },
  "remediation": {
    "required": false,
    "status": "NOT_STARTED",
    "verifiedAt": null
  },
  "auditRef": "ESC-2026-4401"
}
~~~

**Illustrative data only.** `decision=null` means **no decision yet**, never interpreted as KEEP. `remediation.required=false` in the example reflects **unknown action so far**; once the reviewer chooses REVOKE/MODIFY, create a remediation item and separate timer.

### 22.1. Additional Data Needed in Real Systems

- Reviewer/owner routing version, delegation approval.
- `snapshotAt`, data freshness, and entitlement semantics.
- Policy version and source of risk tier.
- Reminder/escalation history, responses, reassignments, and deadline extensions.
- Verified JML event/`effectiveAt` and identity state.
- SoD, security incidents, exception rationale, and compensating controls.
- Target state, connector responses, effective access, evidence references.
- Retention and report access controls per policy.

**Do not store passwords, API tokens, private keys, or full HR files in items.**

## 23. Safe Overdue Escalation Pseudocode

The following Python example illustrates **state and risk reasoning**, without directly touching real IAM/SCIM/PAM systems.

~~~python
from datetime import datetime

FINAL_STATES = {
    "CLOSED_VERIFIED",
    "CANCELLED_WITH_AUDIT"
}

def evaluate_overdue(item, now: datetime, sources):
    """
    Pseudocode:
    - sources provide authoritative identity, engagement, risk,
      reviewer routing, and readback.
    - Actions only create tasks; they do not directly grant/revoke.
    """
    if item["status"] in FINAL_STATES:
        return {"action": "NONE", "reason": "ALREADY_FINAL"}

    subject = sources.current_subject(item["subjectId"])
    if subject is None:
        return {
            "action": "ESCALATE_SECURITY_AND_IDENTITY_OWNER",
            "reason": "UNKNOWN_SUBJECT"
        }

    if not subject.eligible_for(item["resourceId"]):
        return {
            "action": "INITIATE_JML_OR_SECURITY_REMEDIATION",
            "reason": "CURRENT_ELIGIBILITY_INVALID"
        }

    if item["decision"] in ("REVOKE", "MODIFY"):
        readback = sources.target_readback(item)

        if readback is not None and readback.matches_desired_state:
            return {"action": "CLOSE_VERIFIED"}

        if now > item["remediationDueAt"]:
            return {
                "action": "ESCALATE_REMEDIATION_OWNER",
                "reason": "REMEDIATION_OR_VERIFICATION_OVERDUE"
            }

        return {"action": "WAIT_AND_MONITOR_REMEDIATION"}

    if item["decision"] == "KEEP":
        # KEEP is valid only if approver and state
        # are confirmed under current policy.
        if sources.keep_decision_is_valid(item, subject):
            return {"action": "CLOSE_REVIEW_DECISION"}
        return {
            "action": "REOPEN_REVIEW",
            "reason": "INVALID_OR_STALE_KEEP"
        }

    if now <= item["reviewDueAt"]:
        return {"action": "REMIND_IF_POLICY_REQUIRES"}

    reviewer = sources.resolve_authorized_reviewer(item)
    if reviewer is None:
        return {
            "action": "ESCALATE_OWNER_ASSIGNMENT",
            "reason": "NO_AUTHORIZED_REVIEWER"
        }

    risk = sources.current_risk(item)
    if risk.is_high_or_privileged:
        return {
            "action": "RISK_ESCALATION_AND_CONTROL_EVALUATION",
            "reviewer": reviewer.id
        }

    return {
        "action": "ESCALATE_REVIEWER_CHAIN",
        "reviewer": reviewer.id
    }


# Production design still requires:
# timezone/business-calendar, idempotency, concurrency,
# retries, RBAC/SoD, signed evidence, auditing, and tests.
# Any auto-revoke/temporary deny must be approved by policy,
# not inferred directly from this pseudocode.
~~~

### 23.1. Limitations of Illustrative Code

- Does not implement specific holiday calendars/timezones.
- Does not connect to real HR/VMS, IdP, SCIM, or targets.
- Does not model all grant/source types and sessions/tokens.
- Does not guard race conditions when a reviewer decides concurrently with the scheduler.
- Does not enforce exception approval conditions or production restrictions.

**Specifically:** The code does not “auto-REVOKE because overdue.” It only **selects a workflow branch**, while privilege changes must go through approved policies and authorized tools.

## 24. Timezones, Business Calendars, and Timeliness

Time handling is a subtle bug source across distributed teams.

Suppose:

~~~text
dueAt UTC:     2026-12-10T10:00:00Z
dueAt in VN:   2026-12-10T17:00:00+07:00

If comparing only date strings "2026-12-10":
  May miss that the item is overdue starting 17:01.
~~~

Sound design:

1. Store timestamps with explicit **offset/UTC**, formatted in the reviewer's timezone.
2. When using business days, maintain a configured and versioned **business calendar**.
3. Compare current time to deadline by **instant**, not date strings.
4. Apply scheduler lag tolerances/idempotency to avoid duplicate escalation blasts.
5. Track deadline edits; never overwrite original due.
6. If a review finished right before due yet the event queue lagged, evaluate trusted `decisionAt` before flagging overdue.

**Never extend Leaver cutoffs or privilege expiries simply because a reviewer sits in another timezone or is on holiday.** Security deadlines per policy may require continuous holiday execution.

## 25. Preventing Race Conditions and Duplicate Alerts

A system may encounter:

- Reviewer picks REVOKE at 17:00:00.
- Scheduler reads stale state at 17:00:01.
- Escalation fires to management despite a decision already existing.
- Connector is removing access while another job writes KEEP from an old snapshot.

Controls needed:

- **Optimistic concurrency/versioning** on review items.
- **Idempotency keys** for notifications, escalations, and remediation.
- Re-check state **right before sensitive actions**.
- **Outbox/event processing** or appropriate transactional boundaries.
- Prevent a KEEP decision from a stale snapshot from **reprovisioning** Leaver-revoked access.
- Retain event history and reasons when skipping obsolete escalations.

**Latest safe state must prevail over stale snapshots**, especially for Leavers, security holds, and mandatory policy denies.

## 26. Contents of a Useful Escalation Notification

Notifications must **help recipients act**, not merely add pressure.

### Should Include

- Campaign and review item/reference.
- Resource/application, permission, and **enough scope to understand**.
- Original deadline and overdue days/hours per chosen calendar.
- Risk tier and current state.
- Escalation reason: unresponsive reviewer, invalid owner, connector failure...
- Accountable party and **exact next action**.
- Controlled internal link to the workflow.
- Next deadline and support/escalation channel.
- Correlation ID and policy/version if needed for audit.

### Must Exclude

- Access tokens, passwords, keys, or secrets.
- Full HR or contract files.
- Sensitive customer details unneeded for the decision.
- One-click “approve all” links bypassing authorization checks.
- Claims that “access has been revoked” prior to readback.

### 26.1. Two Scenarios Need Different Messages

**Decision overdue:** “Please confirm whether this access remains justified; if unfamiliar with the role, route to the app owner.”

**Remediation overdue:** “Revocation was decided yet the target still grants access; connector/app team intervention required, and security is monitoring compensating controls.”

If both send the generic template “You have not approved,” remediation never reaches the right technical team.

## 27. Controlled Deadline Extensions

Extensions are sometimes legitimate: missing target data, changing owner, or an unverified business dependency. Yet extensions can be abused to mask overdue items.

### Minimum Conditions

- **Specific rationale** and evidence of missing data/dependencies.
- **Authorized party** approving the extension.
- **New due milestone**, capped by max count or total duration per policy.
- **Risk and interim controls** during the wait.
- **Immutable history**: original due, previous due, new due, approver, reason.
- **JML/incident triggers** stay active even if the review deadline shifts.
- Extension must never change status to “recertified.”

### 27.1. Extension Is Not Automatic Risk Acceptance

For example, review of `customer.export` is overdue because the data owner is away, so a manager requests 14 more days. Granting the extension **does not prove export access is valid during those 14 days**. Risk policy must decide whether **temporary restriction, reviewer reassignment, or blocking sensitive actions** is needed.

## 28. Time-Bound Exceptions and Compensating Controls

When immediate removal is infeasible, **exception management** approved by a risk owner may be required.

For example, a production service account holds broad secret read access; narrowing it requires deployment changes first.

An exception minimally needs:

| Field | Example |
|---|---|
| **Exception ID** | EX-PRIV-2026-41 |
| **Linked item** | RI-904 or target remediation |
| **Risk** | Excess secret privilege with blast radius |
| **Reason unremediated** | Legacy app requires config change |
| **Owner/risk approver** | Service owner + security risk owner |
| **Compensating controls** | Network restriction, monitoring, limited credential use |
| **Remediation plan** | Migrate to managed identity and narrow policy |
| **Expiry/review date** | Approved milestone |
| **Evidence** | Change ticket, tests, readback at closure |

**An exception does not mean the risk disappeared.** Dashboards should surface open exceptions and expiries rather than counting them under `VERIFIED_CLOSED`.

### 28.1. When Exceptions Also Expire

Trigger fresh escalation to **risk owner and security**, re-evaluating impact, compensating controls, and whether to block risky permissions. Never auto-renew indefinitely.

## 29. Escalation and Privacy Protection

Recertification lists reveal who holds access across systems. For high privileges, the metadata itself is sensitive.

Practices:

- Restrict visibility by **reviewer assignment, resource ownership, and need-to-know**.
- Display **only what is needed to decide**, never emailing full account lists.
- Use controlled references/links rather than attaching full entitlement rosters.
- Keep passwords, SSH keys, tokens, and secrets out of notifications, tickets, and logs.
- Enforce access auditing, retention, and data minimization.
- On reassignment, re-check who may view the item.
- Record both **decision actor** and delegated reviewer.
- Avoid dumping full context into unauthorized ticketing tools.

**Escalation is not an excuse to grant broad IAM report visibility** to every manager uninvolved with the resource.

## 30. Auditing Escalation: Proving Who Did What

A complete audit record should answer:

1. Which entitlement went overdue, for which subject/account/target?
2. What were the original and modified deadlines?
3. Why was it overdue and what risk level applied?
4. How many reminders/escalations fired, to whom, and when?
5. Which reviewer/delegate actually made the decision and on what data?
6. Was it escalated to security/risk owner and what was decided?
7. If REVOKE/MODIFY, what command did connector/target receive?
8. When did effective access end or get scoped down?
9. Which exceptions remain open, with what owners and expiries?
10. Did Mover/Leaver occur mid-review invalidating older decisions?

### 30.1. Illustrative Audit Event

~~~json
{
  "eventType": "RECERT_ESCALATION",
  "eventId": "EVT-2026-4105",
  "time": "2026-12-11T09:05:00+07:00",
  "campaignId": "RECERT-2026-Q4",
  "reviewItemId": "RI-904",
  "subjectRef": "P-2048",
  "resourceRef": "crm/tenant-A",
  "entitlementRef": "customer.export",
  "overdueKind": "DECISION_OVERDUE",
  "originalDueAt": "2026-12-10T17:00:00+07:00",
  "escalationLevel": 1,
  "fromOwnerRole": "DATA_OWNER",
  "toOwnerRole": "IAM_CAMPAIGN_OWNER",
  "riskTier": "HIGH",
  "policyVersion": "access-recert-overdue-v1",
  "action": "ROUTE_FOR_DECISION",
  "decisionStatus": "PENDING",
  "remediationStatus": "NOT_STARTED",
  "effectiveAccessVerified": false,
  "correlationId": "IAM-ESC-904"
}
~~~

Illustrative data only; not a real system log. `effectiveAccessVerified=false` does not state access **definitely still exists** if readback has not run; it states **verification evidence does not yet exist**. Separate **unknown** from **definitely still permitted** in risk assessments.

## 31. Measuring Overdue Escalation Effectiveness

| Metric | Suggested Definition | Pitfall to Avoid |
|---|---|---|
| **Decision overdue rate** | Items lacking valid decision past due / items due | Do not count bogus/duplicate items |
| **Risk-weighted overdue backlog** | Overdue items stratified by risk | Do not count only low-risk volume |
| **Average overdue age** | Time from original due to now/decision | Averages hide extreme long tails |
| **P95 overdue age** | 95th percentile delay | Report high-risk separately |
| **Escalation acknowledgment time** | From escalation to owner acknowledgment | Acknowledgment does not equal remediation |
| **Reassignment completion** | Unowned items properly reassigned | New reviewer must hold authority |
| **Decision completion** | Items with valid decisions | Does not prove target changed |
| **Remediation overdue rate** | REVOKE/MODIFY items unapplied past due | Separate error types: connector/target/policy |
| **Verified closure rate** | Items with valid readback | Do not count un-evidenced auto-close |
| **Leaver residual access time** | From Leaver `effectiveAt` to out-of-policy access blocked | Never substitute campaign due date |
| **Privileged overdue exposure** | Count/age of privileged rights awaiting decision/remediation | Account for eligibility and sessions |
| **Extension frequency** | Number/length of extensions per item | Detect extensions used to hide debt |
| **Exception aging** | Open exceptions past due | Never count approved exceptions as fixed |
| **Repeat overdue by owner** | Recurring backlogs by team/app | Analyze workflow and data quality instead of only blaming |
| **Notification noise** | Duplicate/unactionable alerts | More alerts do not mean faster action |
| **Coverage gap** | Unreviewed apps/direct grants/workloads | Never report 100% if inventory lacks coverage |

### 31.1. Metric Check Formulas

~~~text
DecisionOverdueRate =
  Count(items due, no valid decision after dueAt)
  / Count(items in review population whose dueAt has passed)

VerifiedRemediationRate =
  Count(REVOKE/MODIFY items with verified desired target state)
  / Count(REVOKE/MODIFY items requiring target change)
~~~

Define the denominator: are properly cancelled items, duplicates, incomplete-data items, or out-of-scope items counted? **Never drop items from the sample just to improve ratios**; record audited exclusion reasons.

### 31.2. Aging and Risk Reporting

A dashboard should break down backlog like:

~~~text
                   0-1d     2-3d      4-7d      >7d
LOW                  45        22        10         4
MEDIUM               11         9         5         2
HIGH                  3         4         3         2
PRIVILEGED            1         1         1         0

Simulated numbers. Action priority:
  1 privileged item at 4-7d can be more urgent
  than 45 low-risk items 1 day overdue.
~~~

If charts sort only by volume, ops teams polish dozens of low-risk items while leaving privileged residual access open.

## 32. Runbook for Decision Overdue

Brief runbook:

1. **Read item and deadline** from IGA; confirm snapshot, policy, and risk.
2. **Check JML/incident**: If Leaver, compromise, or expired privilege, route urgently.
3. **Check reviewer assignment**: Still in role and authorized?
4. **Verify data**: Are role, scope, grant provenance, and owner sufficient to decide?
5. **Notify the right chain**: Remind, reassign, or escalate per policy.
6. **Record status**: Escalation level, reason, action owner, next action deadline.
7. **Track**: Was a valid decision recorded, or is re-review needed due to changed data?
8. **Close decision phase**: Only upon justified KEEP/REVOKE/MODIFY; if remediation needed, open next step.
9. **Reconcile**: Prevent stale decisions from restoring Leaver-revoked rights.

### 32.1. If Reviewer Answers “I Don't Know What This Privilege Is”

Transfer to the app/data owner or enrich the entitlement catalog; **never tell the reviewer to click KEEP to clear the deadline**. For unverified high privileges, the risk owner must decide interim controls.

## 33. Runbook for Remediation Overdue

Once REVOKE/MODIFY is decided:

1. Verify exact **decision, scope, and target account mapping**.
2. Check dispatched commands, request IDs, retries, and connector/target responses.
3. Read actual access: roles, groups, direct ACLs, inherited permissions, and target accounts.
4. If access remains, find why: another role, cache, local account, token, session, credential.
5. Escalate to **authorized application/platform owner**, plus security if high risk.
6. Consider **compensating controls**: gateway/PEP block, network restriction, session termination, risk hold per policy.
7. Execute scoped change with idempotency while avoiding removing valid other grants.
8. Run readback/negative test, verifying target reached desired state.
9. Save evidence, close remediation; if unmet, keep **EXCEPTION_OPEN** with owner and deadline.
10. Inspect grant source so access does not **reappear** via directory/IdP sync or automation.

**Never bounce the request back to the business reviewer just because a connector failed.** Route to an owner with technical authority while preserving the approved decision's audit.

## 34. Scenario A: Manager on Leave, Campaign Delayed

**Context:** A manager must certify 250 project entitlements. At deadline, 60 items remain undecided; the manager is on leave without a registered delegate. Most are low-risk reads, yet 2 of the 60 are `customer.export`.

**Analysis:**

- Do not auto-KEEP all 60 items.
- Route the two export rights to the data owner/security per risk; consider temporary restriction if needed.
- Management hierarchy or campaign owner confirms an authorized delegate for the remaining items.
- Enrich context/entitlement descriptions so the new reviewer is not forced to guess.
- Preserve original due and reassignment history rather than resetting deadlines to clear dashboard overdue counts.
- Track decision + remediation separately.

**Lesson:** **Escalation changes who is accountable; it does not replace justified decisions.**

## 35. Scenario B: Reviewer Picked REVOKE Yet SCIM Timed Out

**Context:** Reviewer confirmed a contractor no longer needs a CRM account. IAM sends SCIM PATCH to remove the group. Connector times out, yet the campaign UI shows “decision complete.” Contractor retains a local ACL and the API still accepts an old access token.

**Handling:**

1. Keep the REVOKE decision valid while marking **remediation unverified**.
2. Determine actual outcome of the PATCH so retries do not alter the wrong resource.
3. Check local ACLs and app roles outside SCIM.
4. Escalate to application owner + connector owner; engage security per risk level.
5. If engagement ENDED, block via Leaver flow without waiting for campaign.
6. Handle tokens/sessions and API readback after changes.
7. Close only when revocation outcome satisfies policy or an exception is documented and governed.

**Lesson:** **Remediation overdue is a distinct failure class**, never hidden behind high review-decision completion.

## 36. Scenario C: PIM Eligible Admin After Mover

**Context:** Engineer Linh transferred out of Cloud Operations yet remains `PIM eligible: subscription-owner`. Reviewer Cloud Manager also became Mover and did not reply; item is 3 days overdue. Linh has not activated the role in months.

**Risk:** Even inactive, Linh can **elevate privileges** if other conditions allow.

**Handling:**

- Check Mover event and current role eligibility.
- Classify as privileged risk rather than treating unused as low risk.
- Reassign to the right cloud/security owner and check SoD.
- Per policy, temporarily restrict/withdraw unjustified eligibility.
- Verify inability to reactivate, and inspect active sessions/grants.
- Record decision and verified readback.

**Lesson:** **Risk lies not only in currently used privileges, but also in privileges that can be activated in the future.**

## 37. Scenario D: Ownerless Production Service Account

**Context:** `svc-invoice-batch` can read production secrets. Former owner became Leaver and the application catalog was never updated. Reviewer assignment failed and the item went overdue. The job still runs nightly.

**Handling:**

1. Trace the service/workload via deployment metadata, scheduler, logs, and CMDB.
2. Assign a new authorized owner rather than randomly picking the account creator.
3. Assess blast radius of secret access; restrict and protect while waiting.
4. Plan credential rotation/scope narrowing respecting dependencies.
5. If workload is retired, deprovision safely; if active, certify needed rights with the new owner.
6. Read back job and permissions; log exception/risk while unresolved.

**Lesson:** **Escalation for non-human identities requires governance and operations**, not merely emailing a departed employee's manager.

## 38. Scenario E: Overdue Items and Artificial Deadline Extensions

**Context:** A reviewer repeatedly requests moving `dueAt` to month-end because “no time yet.” The system allows deadline changes without logging reasons; dashboards always report 0 overdue items. A `billing.admin` right sits undecided all quarter.

**Handling:**

- Protect `originalDueAt` and all extension history.
- Require approval/owner for extensions per policy.
- Trigger risk-based escalation when total time or extension count crosses thresholds.
- Admin rights require immediate assessment rather than using review extensions to prolong special access.
- Measure **age since original due**, not only age since revised deadline.
- Audit modified data and strengthen workflow controls.

**Lesson:** **Extending deadlines must not turn security debt into “on-time” on paper.**

## 39. Scenario F: One User With Two Engagements

**Context:** Contractor Hung has projects A and B. A ends; repo A access is overdue review. User still logs in via SSO because engagement B is active. A's reviewer does not reply, and the system proposes disabling the entire account to “clear overdue.”

**Problem:** That disrupts valid engagement B; conversely, keeping the account active is no reason to retain project A access.

**Handling:**

1. Verify each engagement and grant provenance.
2. Revoke `repo.write@A` and A-related tokens/ACLs per policy.
3. Retain `repo.read@B` if B remains justified and properly scoped.
4. Escalate A's review to A's app/data owner.
5. Read back that API A denies actions while B continues working properly.
6. Preserve scope-separation evidence and escalation cause.

**Lesson:** Escalation must target **source-specific entitlements**, not handle accounts all-or-nothing.

## 40. Scenario G: Access Removed Yet Reappears After Sync

**Context:** Reviewer picks REVOKE on `finance-exporter`. IAM removes it at target, readback PASSES. Overnight, sync from a legacy directory group re-grants the role because provisioning rules were left unfixed.

**Analysis:** Point-in-time readback is insufficient if the **grant source keeps generating assignments**.

**Handling:**

- Trace grant provenance, role mapping, and source of truth.
- Fix the faulty rule/assignment or remove the group at the authoritative source.
- Add periodic reconciliation to detect regrants.
- Ensure privileges revoked by Mover/Leaver events cannot be restored.
- Link an incident/problem record to the review item and remediation owner.
- Re-verify the target within a risk-appropriate window.

**Lesson:** **Escalation should fix the root cause of residual access**, not close once after a single successful PATCH.

## 41. Scenario H: Review Expired Yet Anomalous Access Detected

**Context:** `data.export@all-tenants` is overdue review. Monitoring alerts that the subject ran unusual off-hours exports; the risk owner receives the escalation.

**Action:**

- Do not wait for a periodic campaign decision when compromise signals appear.
- Hand off to **security incident response** per organizational process.
- Verify identity, tokens/sessions, and blast radius.
- Temporarily block access or revoke credentials/rights per policy.
- Preserve logs and evidence without destroying investigation clues.
- Resume review/remediation once safe state is established.

**Lesson:** Escalation is a **detection and accountability-routing mechanism**, not an upper limit on security incident response.

## 42. Testing the Escalation Workflow

Before rollout, test normal flows and edge cases:

| Test Case | Expectation |
|---|---|
| Reviewer completes before `dueAt` | No overdue escalation sent |
| Reviewer decides near cutoff, event delayed | Scheduler checks `decisionAt`, avoids false escalation |
| Item overdue, reviewer still active | Remind/escalate per policy |
| Reviewer became Leaver | Reassign to authorized party, log audit |
| Reviewer self-approves own privileges | Blocked/routed to independent reviewer if policy requires |
| Missing resource owner | Escalate ownership, never auto-KEEP |
| Overdue privileged entitlement | Risk path, evaluate appropriate restriction |
| Contractor ENDED before due | JML revocation takes priority, do not wait for review |
| Production service account lacks owner | Inspect dependencies, risk owner, avoid blind revoke |
| SCIM returns 200 yet local ACL remains | Remediation unverified |
| Grant removed yet old token still works | Evaluate sessions/tokens and effective access |
| User holds two engagements | Revoke unjustified grant, retain valid portion |
| Two schedulers run concurrently | Single escalation execution with idempotency |
| Deadline extended | Preserve `originalDueAt` and approval, retain history |
| Policy exception expired | Open fresh escalation, no auto-renew |
| Stale campaign snapshot clicks KEEP after Leaver | Blocked/reopened, no re-provisioning |
| UTC and Asia/Ho_Chi_Minh timezones | Accurate instant comparison |
| Target offline during readback | Stay PENDING/UNKNOWN with owner, no fake closure |

**Tests must inspect permission states at APIs/targets**, not only whether notifications display properly.

## 43. Self-Check Questions

**Question 1.** An item lacks a reviewer decision past `dueAt`. Which overdue category is this?

**Hint:** **Decision overdue**, requiring reviewer/owner verification and risk-based escalation.

**Question 2.** Reviewer selected REVOKE, yet the target still permits access. Can the campaign item close?

**Hint:** Not if the goal requires removing access. This is **remediation/verification overdue**, requiring target intervention and readback.

**Question 3.** Nobody responded so the system auto-selected KEEP. Why is that dangerous?

**Hint:** Lack of response proves no business necessity, easily perpetuating Mover/Leaver leftover access or improper privileges.

**Question 4.** Should all overdue service accounts be auto-revoked?

**Hint:** Not blindly. Assess workload, dependencies, owner, risk, compensating controls, and policy.

**Question 5.** An employee became Leaver while review due is in 10 days. Can we wait for campaign expiry?

**Hint:** No. Leaver events and policy revocation milestones carry independent priority.

**Question 6.** The old reviewer also departed. Who gets escalated to?

**Hint:** Authorized reviewer delegate, resource/application owner, or appropriate IAM governance line; verify SoD, never assign randomly.

**Question 7.** A Mover user still has a PIM eligible role. Though never activated, is urgent review needed?

**Hint:** Likely yes, because the ability to elevate remains and may no longer be justified.

**Question 8.** Access removed from IdP yet an old JWT is accepted by the API. What kind of escalation is this?

**Hint:** Incomplete remediation/verification against policy requirements; check tokens/sessions and the Resource Server.

**Question 9.** Does extending a deadline erase overdue history?

**Hint:** No. Keep `originalDueAt`, reason, approver, timestamp, and extension count for audit.

**Question 10.** Why separate reviewer escalation from technical owner escalation?

**Hint:** Reviewers make governance decisions; technical owners fix targets/connectors. Once REVOKE is decided, emailing the reviewer will not fix SCIM errors.

**Question 11.** Why might an item passing readback still need reconciliation later?

**Hint:** Directory groups/provisioning rules or automation may re-grant the access.

**Question 12.** High-risk export and low-risk wiki read are both two days overdue; handle in the same order?

**Hint:** Stratify by risk and impact; export privileges typically require higher priority.

**Question 13.** Why must missing connector data not be marked “no access”?

**Hint:** Unknown ≠ absent; repair the source and avoid false certification.

**Question 14.** Contractor finished A yet keeps B; should escalation disable the whole account to clear overdue?

**Hint:** Not automatically. Revoke A access, keep B if justified, and read back exact scope.

## 44. Overdue Escalation Implementation Checklist

- [ ] **Definitions:** Distinguish review overdue, remediation overdue, verification overdue, and exception overdue?
- [ ] **Deadlines:** Maintain `originalDueAt`, `currentDueAt`, timezone, calendar, and policy source?
- [ ] **Risk:** Prioritize by permission, subject, resource, tenant, environment, SoD, and JML?
- [ ] **Remind vs. escalate:** Define distinct thresholds for reminders and escalations?
- [ ] **Ownership:** Does every item have an authorized reviewer and target owner?
- [ ] **Delegation:** Do reassignments have approval/scope without violating SoD?
- [ ] **Context:** Do reviewers see permission semantics, grant provenance, resource, and risk?
- [ ] **No auto-KEEP:** Non-response never treated as business certification?
- [ ] **Auto-revoke:** If applied, backed by policy, scope, dependency checks, and target verification?
- [ ] **Privileged:** Standing admin, PIM eligible, active JIT, and PAM sessions triaged separately?
- [ ] **Joiner:** Erroneous baseline roles fixed without waiting for recertification?
- [ ] **Mover:** Old access and old reviewers re-evaluated; tokens/caches assessed?
- [ ] **Leaver:** Event-driven revocation never delayed by campaign deadlines?
- [ ] **External:** Guests/contractors have active sponsors, tenants, and engagements?
- [ ] **Workload:** Service accounts have checked service owners, credentials, and dependencies?
- [ ] **IdP/SSO:** Authentication not confused with effective app permissions?
- [ ] **SCIM:** Provisioning response not confused with complete revocation?
- [ ] **RBAC/ABAC:** Roles and resource scopes verified at PEP/RS?
- [ ] **Data quality:** Unknown/missing data routed via dedicated escalation paths?
- [ ] **JML precedence:** Stale KEEP never restores access after Leaver/security revoke?
- [ ] **Extensions:** Extensions carry risk owner, rationale, new due, and immutable history?
- [ ] **Exceptions:** Carry owner, expiry, compensating controls, and escalation on expiry?
- [ ] **Remediation:** Have task/change IDs, safe retries, and partial failure handling?
- [ ] **Readback:** Check roles, groups, direct ACLs, credentials, and sessions/tokens in scope?
- [ ] **Regrants:** Monitor whether revoked privileges reappear from other sources?
- [ ] **Audit:** Capture item, deadlines, policy, actor/reviewer, escalation level, and decisions?
- [ ] **Privacy:** Notifications contain no secrets and reach only need-to-know recipients?
- [ ] **Metrics:** Separate decision completion, remediation completion, verified closure, and backlog age?
- [ ] **Tests:** Cover timezone, concurrency, JML, SoD, and target failures with unit/integration tests?
- [ ] **Closure:** Mark VERIFIED only with sufficient policy evidence?

## 45. Conclusion

**Overdue escalation in Access Recertification is the mechanism that resolves items awaiting certification or remediation past their deadlines**, by classifying risk, routing to the right accountable party, enforcing action, and verifying results. It is neither “sending extra reminder emails” nor a trick to polish reports via **auto-KEEP or blind mass deletion**.

In practice, **separate reviewer decision deadlines from remediation and verified closure deadlines**, preserve deadline history, block decisions from stale snapshots, and maintain priority paths for **privileged access, Movers, Leavers, contractors, and non-human identities**. **IAM/IGA** orchestrates workflows; **HR/VMS** provides identity states; **IdP/SSO, SCIM, PAM/PIM** coordinate privilege changes; **RBAC/ABAC/PEP/Resource Servers** enforce actual actions; **auditing and readback** prove final state.

**A properly resolved escalation is not merely “someone replied,” but “access received a valid decision, required actions executed, and effective access was verified within mandatory scope.”** That is how Access Recertification helps **grant the right access, resolve overdue accountability, and cut residual access across the Joiner–Mover–Leaver lifecycle**.
