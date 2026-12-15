# What Is Access Review? Reviewing Access Rights to Keep Valid Access and Revoke Unjustified Access

**Access review** is a controlled process for **re-evaluating access rights already granted** to users, accounts, services, or workloads in order to determine **which rights remain necessary, policy-compliant, and must be retained, modified, revoked, or routed for exception handling**. The evaluation is based on **current job duties, identity lifecycle status, resource ownership, risk level, usage/governance evidence, and security requirements**.

Many organizations also refer to this activity as **access certification**, **entitlement review**, **user access review (UAR)**, or **recertification**. Terminology may vary by product or scope, but the core principle is the same: **an authorized party re-confirms the justification for existing access**, rather than assuming that a previously approved entitlement remains valid forever.

This lesson belongs to the **Access review** chapter of the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module. The module focuses on identity lifecycle management across **Joiner–Mover–Leaver (JML)**: verifying individuals, creating accounts, granting access, reviewing access, and revoking access upon role changes or termination. Access review connects **HR/VMS, IAM/IGA, IdP/SSO, directories, SCIM, RBAC/ABAC, service accounts, PAM/PIM, and auditing** to reduce **residual access**.

**Key takeaway:** From a security standpoint, a review campaign is complete only when **decisions have been implemented and verified**. Clicking “Revoke” in the UI, sending a notification email, or receiving a successful API response **does not by itself prove that effective access on the target system has been removed**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Define **access review** and distinguish it from **access request, approval, access certification, provisioning, continuous monitoring, and audit**.
2. Identify **who is reviewed, what entitlements are reviewed, in which applications/resources, and when**.
3. Describe the roles of **reviewer, manager, business owner, application/data owner, IAM/IGA, security, provisioning operator, and auditor**.
4. Design reviews by **risk tier, JML events, expiration, privileged roles, subject types, and grant provenance**.
5. Distinguish **assigned entitlement, effective access, direct grant, nested groups, inherited roles, local ACLs, sessions, and tokens**.
6. Understand **KEEP, REVOKE, MODIFY, and ESCALATE/NEEDS_INFORMATION** decisions along with execution responsibilities.
7. Read review reports and identify **orphan accounts, privilege creep, SoD conflicts, unused entitlements, cross-tenant entitlements, and overdue exceptions**.
8. Build the end-to-end flow: **campaign → review decision → remediation → readback → evidence → closure**.
9. Apply access review in **Joiner–Mover–Leaver**, including contractors, federated IdPs, and **service accounts/workloads**.
10. Define metrics, evidence, and controls so reviews do not become a “rubber-stamp” bulk-approval exercise.

## 2. What Access Review Is and Is Not

A simple example: A CRM system records that employee An holds the `customer.export` permission. One year ago, An worked in market analytics; today An has moved to internal operations. **Access review** asks again:

> Does An still have any duties that require exporting customer data? Who is responsible for deciding? If no justification remains, has this entitlement been revoked **in the CRM and across related access paths**?

### 2.1. Comparison with Adjacent Activities

| Activity | Core Question | Output |
|---|---|---|
| **Access request** | Should a new entitlement be requested? | Request with business justification and scope |
| **Access approval** | Does an authorized approver agree to the request? | APPROVE/DENY with rationale |
| **Provisioning** | Has the account/grant been created or updated? | Target operation status |
| **Access review** | Are **existing** entitlements still appropriate? | Keep, modify, revoke, handle exceptions |
| **Access certification** | Have entitlements been attested by an accountable party per control requirements? | Decision and review evidence |
| **Access monitoring** | Is anomalous behavior or unauthorized entitlement occurring right now? | Alerts/analytical signals |
| **Access reconciliation** | Does actual access match desired access? | Drift findings and remediation results |
| **Security audit** | Do controls and evidence satisfy audit criteria? | Assessment conclusions and findings |

**Review does not replace initial approval.** A grant that was wrong when issued still needs to be fixed without waiting for the scheduled review. Conversely, a valid initial approval does not prove a grant remains appropriate after a Mover or Leaver event.

**Review is not merely collecting signatures.** A manager clicking “Approve all” without visibility into resource, scope, and expiration **does not produce quality evidence that each entitlement is genuinely required**.

## 3. Why Access Review Matters in IAM

Access is not static over time. Accounts can be modified or granted additional rights due to incidents, team transfers, new projects, or temporary needs.

Typical issues include:

- **Privilege creep:** New rights are added during a Mover event while old rights are not removed.
- **Orphan accounts:** Accounts with no remaining accountable human or workload owner.
- **Stale grants:** Rights for ended projects or expired contracts.
- **Overprivileged roles:** Roles containing more permissions than needed.
- **Direct grants:** Permissions granted directly inside an application, outside standard roles.
- **SoD conflicts:** A single subject able to both create and approve the same transaction when prohibited by policy.
- **Hidden inheritance:** Nested groups or role hierarchies causing one grant to yield many permissions.
- **Local identities:** Applications holding independent accounts/credentials that are not disabled when the IdP changes.
- **Service accounts:** Workloads that stopped running while their credentials/permissions still exist.
- **Session/token residue:** Grants are revoked, yet tokens or sessions continue to be accepted.

Access review turns these risks into **decisions with accountable owners**, backed by evidence and remediation actions.

### 3.1. Review Is Not About Deleting as Many Permissions as Possible

A secure system must both **prevent excess privilege** and **avoid disrupting legitimate work**. A review may confirm **KEEP** for a genuinely needed role with clear justification. If an entitlement is needed but its scope is too broad, the right outcome may be **MODIFY** rather than keeping it as-is or deleting everything.

**The metric “how many rights were revoked” is not enough to measure quality.** What matters more is that existing access is justified, properly scoped, policy-compliant, and revoked when the justification ends.

## 4. Unit of Review: Subject, Account, Role, Entitlement, or Effective Access?

One person may have multiple accounts; one role may grant multiple permissions; one permission may originate from multiple sources.

~~~text
Canonical identity: P-2048
  ├─ IdP account: idp-P-2048
  │    ├─ group: finance-readers
  │    └─ group: project-A-users
  ├─ CRM account: crm-992
  │    └─ local direct grant: customer.export
  ├─ Database account: db-p2048
  │    └─ role: reporting_reader
  └─ Active session / token
       └─ scope/claims may still retain historical permissions
~~~

If a reviewer only inspects **groups in the IdP**, the `customer.export` permission granted directly in the CRM may be missed. If they only inspect **accounts**, the reviewer may not know which canonical identity an account maps to.

### 4.1. Key Concepts to Distinguish

| Object | Example | Review Question |
|---|---|---|
| **Identity/subject** | Employee P-2048 | Is the engagement/access eligibility still valid? |
| **Application account** | `crm-992` | Who owns the account, and is it still needed? |
| **Role** | `finance_reader` | Does the role fit current duties? |
| **Entitlement/grant** | `invoice.export@project-A` | Is this permission still justified? |
| **Group membership** | `project-A-analysts` | Does the group create any indirect access? |
| **Direct ACL/share** | Read/write on a folder/report | Does out-of-role access have an owner? |
| **Privileged eligibility** | Eligible to activate cloud admin | Is elevation capability still needed? |
| **Active privileged grant** | 30-minute admin activation | Does it expire/revoke properly? |
| **Credential/token/session** | API key, PAT, refresh token | Is there an independent residual access path? |
| **Resource** | Database/tenant/secret | Who is still permitted on this resource? |

**Assigned access** differs from **effective access**. An API may deny access under ABAC even though the user holds a role; conversely, a direct ACL or stale token may preserve access even after a role has been removed.

## 5. Who Participates in an Access Review?

| Role | Typical Responsibilities | Important Limitations |
|---|---|---|
| **Beneficiary/subject** | Person or workload holding the access | Should not self-certify their own sensitive access if prohibited by policy |
| **Manager** | Verifies duties, department, role changes | May not understand technical application permissions |
| **Application owner** | Verifies roles/permissions and provisioning mechanics in the app | Does not necessarily know every HR/contract detail |
| **Data/resource owner** | Decides who may access data/resources they own | Needs sufficient context about requests and subjects |
| **IAM/IGA team** | Organizes campaigns, data, workflows, connectors, tracks remediation | Does not accept access on behalf of business owners |
| **Security/PAM/SoD reviewer** | Evaluates privileged rights, risks, and conflicts | Does not replace managers in verifying all job duties |
| **HR/VMS owner** | Confirms employment/engagement/status | Does not directly decide every business entitlement |
| **Service owner** | Confirms workload is still running and machine rights remain needed | Must have a current accountable owner |
| **Auditor/compliance** | Inspects quality, evidence, and exceptions | Not by default a granter or revoker of access |

### 5.1. Reviewers Must Actually Understand the Access

A manager may know which project An works on, yet not know that `DB_OWNER` can drop schemas and alter policies. A data owner may understand data sensitivity yet not know AD nested groups.

Therefore, **multi-stage review** can be used:

- Manager confirms **the person and their duties**.
- Application/resource owner confirms **the entitlement and scope**.
- Security/PAM confirms **privileges, SoD, and risk**.

Never force an unequipped reviewer to guess; support **ESCALATE/NEEDS_INFORMATION** and route to the appropriate owner.

## 6. Core Questions Behind Every Review Decision

A high-quality decision must answer:

1. **Who?** Which canonical identity or workload ID owns the access? Is account mapping accurate?
2. **Doing what?** Current duties, role, project, and active engagement?
3. **Which permission?** Specific action/role/group/direct grant, not just an obscure group name?
4. **Where?** Application, tenant, project, environment, resource, and data classification?
5. **Why?** Business justification, request/approval, manager, or sponsor?
6. **Until when?** Expiration, end condition, or event source to track?
7. **Risk?** Admin/export/delete, data sensitivity, SoD, broad scope?
8. **Effective now?** Direct grants, inherited access, tokens/sessions, or caches?
9. **Confirmed by whom?** Does the reviewer have authority and no conflict of interest?
10. **Outcome?** Keep, modify, revoke, or investigate; when does actual access change?

**“Account is active” is not enough to retain all access**, especially when someone still has engagement B while engagement A has ended.

## 7. Review Architecture in the Identity Lifecycle

~~~mermaid
flowchart TD
    H["HR / VMS<br/>JML + engagement status"] --> I["IAM / IGA<br/>Canonical identity + desired access"]
    D["IdP / Directory<br/>Groups + accounts"] --> INV["Access inventory / snapshot"]
    APP["App / API / DB<br/>Roles, ACL, local users"] --> INV
    PAM["PAM/PIM + cloud<br/>Privileged + machine access"] --> INV
    I --> INV
    INV --> C["Review campaign<br/>Population, scope, risk, owner"]
    C --> R["Reviewer: business + app owner<br/>KEEP / MODIFY / REVOKE / ESCALATE"]
    R --> G["IAM remediation workflow<br/>approval, expiry, change"]
    G --> P["SCIM / API / PAM / directory<br/>Provision / deprovision"]
    P --> V["Readback effective access<br/>role, ACL, token, session"]
    V --> A["Audit + exceptions<br/>evidence of decisions and result"]
    V --> I
    A --> C
~~~

This diagram is a logical model. An application might not support SCIM, or rights may exist only as local ACLs; some decisions are executed through controlled manual workflows. **Never conclude a review covers everything just because one connector returned data successfully.**

### 7.1. Access Review as a Feedback Loop

IAM maintains a **desired access model**: what entitlements a subject ought to have. The target system holds **effective access**. Access review detects drift between these two sets, feeds governance decisions back into IAM, and then verifies that the target has converged.

~~~text
Authoritative sources + policy
          ↓
Desired access
          ↓ compare
Observed / effective access
          ↓
Reviewer determines justification
          ↓
KEEP / MODIFY / REVOKE / ESCALATE
          ↓
Target change + readback + audit
~~~

## 8. Periodic Review vs. Event-Driven Review

Access reviews can be triggered by **schedule**, **events**, or **risk level**.

| Review Type | When Triggered | Example |
|---|---|---|
| **Periodic certification** | On an organization-defined cycle | Quarterly or risk-based Finance access review |
| **Joiner readiness review** | At onboarding or when initial access is unusual | Confirm baseline roles and exceptions |
| **Mover-triggered review** | Upon team, project, position, or site change | Revoke roles/data from former duties |
| **Leaver-triggered validation** | When an engagement ends | Block all access lacking remaining justification |
| **Privileged access review** | Tighter cadence or risk trigger | PIM eligibility, cloud admin, vault |
| **Project/contract expiry review** | When a project or contract ends | Contractor repo/tenant access |
| **Resource ownership change** | Data/app owner changes | Transfer review authority |
| **Risk/anomaly-triggered review** | Out-of-band grants or role drift detected | Direct ACL or ownerless key |
| **Access exception review** | Exception nearing expiry or extension | Temporary export permission |

**There is no single optimal review cadence** for all access. Risk differs across a domain admin account, read access to an internal page, and a production service principal; review schedules should match **impact, observability, organizational requirements, and source data reliability**.

### 8.1. Periodic Review Does Not Replace Timely Revocation

If an employee becomes a Leaver today, you cannot wait until next quarter’s review campaign to disable the account. **JML deprovisioning is an event-driven action**, while periodic review serves as an additional detective layer.

## 9. Scoping a Campaign: Who and What to Review?

A **review campaign** is a defined set of subjects and entitlements evaluated within a time window, with specified reviewers, deadlines, and workflows.

Campaign example:

~~~text
Campaign: CR-FINANCE-2026-Q4
Population:
  - All human subjects in Finance
  - Contractors holding grants to Finance applications
  - Service accounts owning or accessing Finance data
Targets:
  - Invoice API, Finance Drive, Reporting DB
Review focus:
  - Roles, direct ACLs, export, privileged eligibility
  - Entitlements outside assigned project/tenant
As-of snapshot:
  2026-12-01T00:00:00Z
Review window:
  01/12 -> 15/12
Owner:
  Finance Data Owner + IAM Campaign Lead
Remediation:
  Begin per policy upon decision;
  do not wait for campaign close for high-risk entitlements.
~~~

This is an **illustrative example**, not a mandatory default process. A campaign may also be scoped by **application, resource, privileged entitlement group, or owner**, rather than by department.

### 9.1. Scope Boundaries Must Be Disclosed

If data collection reads only IdP groups and omits direct ACLs inside the application, the report must explicitly state that **direct ACLs are uncovered**, rather than claiming 100% application coverage.

### 9.2. Snapshots and Changes During the Review Window

A campaign may run for two weeks while users experience Mover or Leaver events. Record:

- **snapshotAt/asOf**: Which data did the reviewer see?
- **decisionAt**: When did the reviewer decide?
- **effectiveAt**: When should access change?
- **targetAppliedAt**: When did the connector/app apply it?
- **accessVerifiedAt**: When was effective access verified?

**Reviews based on a stale snapshot must never overwrite newer state.** If a Leaver was disabled after the snapshot, the system must not resurrect their access merely because a reviewer clicked KEEP on the old snapshot.

## 10. Data Quality Determines Review Quality

A reviewer can make good decisions only when presented with **accurate, complete, and explainable data**.

| Required Data | Appropriate Source | Risk if Missing |
|---|---|---|
| Canonical identity ID | IAM/HR/VMS correlation | Confusing accounts between two people |
| Employment/engagement status | HR/VMS | Retaining access for Leavers/expired contractors |
| Permission name and meaning | App owner/entitlement catalog | Reviewers approving permissions they do not understand |
| Resource scope | API/app/DB/cloud metadata | Missing cross-tenant or cross-project access |
| Grant provenance | IGA request, role, direct grant, JIT | Not knowing why access was granted |
| Reviewer/owner target | Role catalog, app/data catalog | Routing to an unauthorized reviewer |
| Inherited access | Nested groups, role hierarchy | Underestimating effective access |
| Direct/local permissions | Target app/ACL/PAM | Missing out-of-band IAM access |
| Last-used telemetry (if available) | Audit/usage logs | Helps surface unused access |
| Policies and SoD | IAM governance/PDP | Failing to detect conflicts |
| Token/session state | AS, IdP, app, PAM | Revoking a role while sessions remain active |
| Data confidence | Connector health, sync lag | Empty data mistaken for no access |

### 10.1. Unknown Data Must Not Be Interpreted as No Access

If an application fails to return local ACLs due to a connector error, the campaign needs an **UNKNOWN/INCOMPLETE_DATA** status rather than treating all local permissions as zero.

### 10.2. Last Login and Last Used Are Not Sufficient Alone

Unused access over 90 days **can be a signal** to question necessity, but it does not prove the access is unneeded: some duties are year-end audits, incident response, or break-glass. Conversely, **frequently used** access is not automatically legitimate; it may be abused or part of an overbroad role.

**Reviews require business necessity and policy**, not usage charts alone.

## 11. Common Access Review Patterns

### 11.1. User-Centric / Manager Review

The reviewer sees all entitlements or role groups held by people they manage and verifies whether they remain appropriate for current duties.

**Pros:** Managers understand work changes and know Mover/Leaver status. **Limits:** They may not understand technical or resource-specific permissions.

### 11.2. Application-Centric Review

The application owner reviews which accounts and entitlements exist in the system, evaluating access in application terms.

**Pros:** Understands roles/ACLs and technical risk. **Limits:** May not know contract status or individual job assignments.

### 11.3. Resource-Centric / Data Owner Review

The resource owner inspects all subjects permitted to access a data store, project, bucket, database, or API.

**Pros:** Easy to verify need-to-know per resource. **Limits:** Requires accurate account-to-identity mapping and ownership metadata.

### 11.4. Role/Group Certification

Reviews role definitions or memberships: who holds the role, what permissions it contains, and whether it remains appropriate.

**Caution:** Retaining a role does not automatically grant access to every resource if ABAC restricts project/tenant. Changing a role definition affects **many subjects simultaneously** and requires a different change review than deciding on a single assignment.

### 11.5. Privileged / SoD Review

Focuses on high-impact rights such as admin, secret access, production deployment, policy editing, SoD conflicts, and **PIM eligible roles**. Requires reviewers with security authority and rapid revocation paths.

### 11.6. Non-Human / Service Account Review

Reviews workload identities, service principals, API keys, owners, purpose, resources, environments, and credential lifetimes. Do not simply ask “which employee uses this account?” when the subject is a service.

## 12. Decisions: KEEP, REVOKE, MODIFY, and ESCALATE

| Decision | Meaning | Next Step |
|---|---|---|
| **KEEP / CERTIFY** | Access remains needed and policy/scope-compliant at review time | Record justification, owner, next review/expiry |
| **REVOKE** | Access lacks justification or violates policy | Dispatch removal, check all grant sources, and readback |
| **MODIFY / REDUCE** | Still needed, but role/scope/duration is broader than required | Provision or retain valid portion, revoke excess |
| **ESCALATE** | Reviewer lacks authority or identifies risk | Route to owner/security/SoD |
| **NEEDS_INFORMATION** | Insufficient data to decide | Gather source/evidence within deadline |
| **EXCEPTION_REVIEW** | Temporarily retained under an approved exception | Attach risk owner, TTL, compensating controls |
| **REASSIGN_REVIEWER** | Incorrect or unavailable reviewer | Route to an appropriate independent reviewer |

**Never default “no response = KEEP”** for sensitive access. Overdue handling must be risk-defined, including escalation and safeguards for legitimate services, rather than silently certifying on someone’s behalf.

### 12.1. “MODIFY” Differs from “REVOKE Then Grant an Arbitrary Role”

If a user holds `report.admin@all-projects` when they only need `report.read@project-A`, adjust access to the proper scope with approval and target capability. If the app does not support narrow scoping, do not blindly keep the broad admin role because “there is no alternative.”

### 12.2. Understanding the Effective Impact of REVOKE

An entitlement may be granted by two roles. Removing one role **does not guarantee the permission is gone** if the other role still grants it. Reviewers and remediation engines must understand **grant provenance**, effective permissions, and parallel access paths.

## 13. State Model of a Review Item

A **review item** is the unit of decision—for example, “Subject P-2048 has `invoice.export@project-A` via role Finance Exporter.”

State model:

~~~text
DISCOVERED
    ↓
ASSIGNED_TO_REVIEWER
    ↓
UNDER_REVIEW
    ├── NEEDS_INFORMATION ──> UNDER_REVIEW
    ├── ESCALATED ──────────> UNDER_REVIEW
    ├── KEEP_DECIDED ───────> CERTIFIED
    ├── MODIFY_DECIDED ────> REMEDIATION_PENDING
    └── REVOKE_DECIDED ────> REMEDIATION_PENDING
                                   ↓
                             TARGET_UPDATE
                                   ↓
                              READBACK
                            /          \
                        VERIFIED      FAILED/UNKNOWN
                           ↓             ↓
                       CLOSED       EXCEPTION_OPEN
                                          ↓
                                  REMEDIATE + RETRY
~~~

State names are **illustrative only**; IGA products use different enums and workflows.

**Key point:** `REVOKE_DECIDED`, `REMEDIATION_PENDING`, and `CLOSED_VERIFIED` are three distinct states. If the connector fails or removes only one of three grants, the review is not complete with respect to effective access.

## 14. End-to-End Access Review Process

~~~mermaid
sequenceDiagram
    autonumber
    participant H as HR/VMS + IAM
    participant T as Target app / IdP / PAM
    participant C as IGA Campaign
    participant R as Reviewer
    participant X as Remediation
    participant A as Audit / Verification

    H->>C: Canonical identity + JML status
    T->>C: Account, role, direct grant + scope
    C->>C: Normalize + map + assign reviewer
    C->>R: Review item + business context + risk
    R->>C: KEEP / MODIFY / REVOKE / ESCALATE
    C->>C: Validate decision, authority, SoD
    C->>X: Action for items requiring change/revocation
    X->>T: Deprovision/modify grant via connector
    T-->>X: Operation result
    X->>A: Request readback
    A->>T: Verify account, role, ACL, effective access
    T-->>A: Actual state
    A-->>C: VERIFIED or exception
    C->>C: Close item with evidence/owner
~~~

### 14.1. Preparation

1. Define objectives, scope, risk tier, and review schedule.
2. Collect account/grant inventory from targets.
3. Map accounts to the right canonical identities/workloads.
4. Distinguish direct entitlements, inherited grants, and policy exceptions.
5. Enrich with HR/VMS engagement, project/tenant, owner, and provenance.
6. Verify data completeness and connector health.
7. Assign authorized reviewers while preventing policy-violating self-certification.

### 14.2. Review Execution

1. Reviewers read **permission semantics**, not just group names.
2. Assess business need, scope, duration, and risk.
3. Check tickets/approvals and current job status.
4. Check SoD and other existing entitlements.
5. Choose KEEP, REVOKE, MODIFY, or ESCALATE.
6. Record rationale, evidence references, and timestamps.

### 14.3. Remediation and Closure

1. Generate target change tasks.
2. Remove or narrow scope without automatically expanding access.
3. Handle partial failures, controlled retries, and owner escalation.
4. Read back state and effective access where appropriate.
5. Check sessions/tokens/credentials when privileges or policy require.
6. Close items only when criteria are met; unresolved items require exception tracking.

## 15. Considering RBAC, ABAC, and PBAC During Review

**RBAC** groups permissions into roles; **ABAC** adds attribute-based conditions; **PBAC** organizes policies evaluated at the PDP/PEP. Access review needs visibility into both **assigned roles** and **effective authorization conditions**.

Example:

~~~text
User: P-2048
Assigned role: finance_reader
Current attributes:
  projectIds = [PRJ-17]
  tenant = tenant-vn
  engagement = ACTIVE

Resource:
  invoice INV-200
  projectId = PRJ-52
  tenant = tenant-vn

API decision:
  DENY because user does not belong to PRJ-52,
  even though user holds role finance_reader.
~~~

If a reviewer sees only `finance_reader` and concludes “this person can read all invoices,” they may misjudge exposure. Conversely, if ABAC permissions are computed from stale attributes after a Mover event, the API might still permit access to old projects.

### 15.1. Role Mining Does Not Replace Access Review

**Role mining** discovers permission patterns to propose roles. If historical access is already bloated, algorithms may pull bad patterns into candidates. **Access review** verifies entitlement validity and provides clean input for role engineering.

### 15.2. Policies May Deny Even While a Role Remains Assigned

A role may linger in the directory while the PDP blocks a Leaver account, making **effective usability** narrower than assigned entitlements. **Unjustified grants** still need removal so they cannot be reactivated or exploited via APIs missing policy enforcement.

## 16. Separation of Duties (SoD) in Reviews

**SoD** prevents one individual from holding or exercising conflicting combinations of permissions that enable fraud, concealment, or errors where prohibited by policy.

| Permission A | Permission B | Review Question |
|---|---|---|
| `payment.create` | `payment.approve` | Can the subject both create and approve a transaction? |
| `user.provision` | `access.certify` | Can the provisioner certify the very access they granted? |
| `vendor.create` | `payment.release` | Is there a path to create a fake vendor and pay it? |
| `policy.modify` | `audit.log.delete` | Can the subject alter policy and erase the trail? |
| `backup.delete` | `production.admin` | Risk of system manipulation and loss of recoverability |

### 16.1. Static vs. Dynamic SoD

- **Static SoD:** Two conflicting roles must not be assigned to the same subject simultaneously.
- **Dynamic SoD:** Roles may be held, but cannot be combined within a specific session or transaction—for example, prohibiting approval of an invoice created by oneself.

**Reviews must evaluate effective access across all sources**, not just roles within a single application. Risky combinations can span CRM, Payment, and Cloud IAM.

### 16.2. SoD Exceptions Require Evidence

If special circumstances require someone to temporarily perform two normally separated roles, the exception must be approved by an **authorized risk owner**, time-bound, accompanied by compensating controls, monitored, and audited afterward. Reviewers must not mark a conflict KEEP simply because “the team is short-staffed.”

## 17. Privileged Access Review: A Stricter Tier

Privileged rights can affect many users or entire systems, so reviews must distinguish:

- **Standing admin:** Always-on privileges.
- **PIM eligible:** Inactive until activated, yet capable of elevating to privilege.
- **Active JIT grant:** Time-bound active privilege.
- **PAM credential/session:** Target secrets or privileged sessions.
- **Direct cloud IAM role:** Permissions that may sit outside IdP groups.
- **Break-glass:** Dedicated emergency access paths.

### 17.1. Do Not Review Only Activated Privileges

A Mover employee who no longer operates production may **have no currently open admin session**, yet still remain **ELIGIBLE** to activate an admin role. Reviews must address **re-elevation capability**, not just recent activity.

### 17.2. Indirect Privileges

Anyone who can edit CI/CD pipelines, secret managers, IAM policies, or admin groups can achieve admin-level impact even without a role named `admin`. Inventory and review the **blast radius** of permissions.

### 17.3. Rarely Used Emergency Rights

Break-glass accounts may not appear in logs for months while still being essential for recovery. Do not delete solely on `last-used=never`; review **purpose, owner, availability, credential protection, activation conditions, and post-use audit** per policy.

## 18. Reviewing Service Accounts and Workload Identities

**Non-human identities** such as service principals, automation users, database bind accounts, CI/CD runners, and OAuth clients can hold broad rights and outlive their creators.

| Criterion | Human Access Review | Workload Access Review |
|---|---|---|
| Identity | Canonical person, HR/VMS | Workload/service ID, service catalog |
| Owner | Manager/sponsor | Technical/service owner |
| Eligibility | Engagement/job duties | Workload still active with valid purpose |
| Credential | MFA, user session, token | Key, certificate, managed identity, secret |
| Permission | Role/project/tenant | API scope/audience, environment, resource |
| Evidence | Task/project/ticket | Deployment/service dependency, change ID |
| Trigger | Joiner/Mover/Leaver | Service deploy/change/decommission/owner change |
| Revocation | Role, account, session/token | Credential, role, service principal, and dependencies |

### 18.1. Questions When Reviewing Workloads

1. Is this service still running or deployed?
2. Who is currently technically accountable for it?
3. Which credentials have been issued, and do they expire/rotate?
4. Do scopes/audiences exceed intended purpose?
5. Does it have cloud admin, secret access, or policy-modification rights?
6. Does the workload enforce production/staging separation?
7. Can it migrate to managed identities or short-lived credentials where appropriate?
8. Why is the account still active if the service has stopped?
9. If the former owner became a Leaver, who took over ownership and assessed previously known secrets?
10. If revoked, will production break and how should rollout be safely staged?

**Do not blindly delete production service accounts just because the creator left.** Verify dependencies, transfer ownership, reduce privileges, and rotate/revoke credentials according to risk. Equally, **do not keep ownerless privileged workloads indefinitely**.

## 19. Guests, Contractors, and Federated Identities

In partner or contractor environments:

- **Partner IdPs** authenticate users, yet the organization still decides which resources they can access.
- **Engagements/sponsors** have expiration and scope, not just active accounts.
- A subject may be **linked via `(issuer, sub)`** or authoritative federation mapping.
- Guest accounts in applications may outlive contracts.
- Access granted via **SCIM, groups, app roles, or direct shares** must be evaluated together.

### 19.1. One Person, Multiple Engagements

If a contractor finishes project A while contract B remains active, the reviewer should **REVOKE** unjustified grants from A while retaining B access if verified. Do not treat an active account supporting B as justification to retain all rights from A.

### 19.2. Sponsors Are Not Data Owners for All Permissions

Sponsors confirm whether a contractor is still working on a project; data owners may need to confirm sensitive data export permissions. A campaign that assigns everything solely to sponsors without permission semantics risks over-certifying access.

## 20. Access Review in the Joiner Lifecycle

**Joiners** are typically provisioned via role catalogs or birthright policies when starting work. Access review helps **verify initial access accuracy and catch exceptions**.

Example:

~~~text
Joiner: Lan, Finance Analyst at PRJ-17
Authoritative event: HR-JOIN-2088
Role expected: finance_reader@PRJ-17

Observed at target:
  finance_reader@PRJ-17
  finance_exporter@ALL_PROJECTS

Review:
  KEEP finance_reader@PRJ-17 if aligned with duties
  REVOKE finance_exporter@ALL_PROJECTS if unjustified
  Investigate why connector/role mapping over-provisioned scope
~~~

### 20.1. Review Does Not Replace Provisioning Controls

Do not grant Joiners global admin immediately and “review it later” if unapproved. **Least privilege and eligibility** must apply at access request and provisioning time.

### 20.2. Verifying Person and Timing

Accounts may be pre-created before start dates for onboarding readiness, but business entitlements must align with **effectiveAt**. Reviewers should see the accurate person ID/account mapping, not just an email address that might be recycled.

## 21. Access Review in the Mover Lifecycle

**Mover** events are a classic trigger for event-driven reviews: the individual remains a valid employee, yet **duties and permissions** change.

### 21.1. Mover Example

~~~text
Subject: P-2048
Before Mover:
  Team: Sales
  Rights:
    CRM lead.read@A
    CRM lead.export@A
    quote.approve@A

After Mover:
  Team: Finance
  Task: invoice reconciliation@B
  Desired rights:
    invoice.read@B

Review results:
  REVOKE lead.export@A
  REVOKE quote.approve@A
  REVOKE lead.read@A if no valid engagement remains
  KEEP/GRANT invoice.read@B per policy, with new justification
~~~

### 21.2. Why Review Must Accompany Provisioning

If IAM only adds the Finance role without reviewing old access, the user accumulates Sales rights. If review flags a revocation yet the SCIM target fails to remove the group, the **MOVER transition is incomplete in effective access**.

### 21.3. Stale Tokens and Sessions

JWT access tokens issued before a Mover event may retain old scopes/claims until expiry; applications may hold local sessions. Revocation decisions from reviews must connect to **current-state checks, token/session invalidation, or appropriate TTL limits**.

## 22. Access Review in the Leaver Lifecycle

**Leaver** events require **event-driven revocation**, never waiting for periodic campaigns. Reviews help detect residual paths missed by automated deprovisioning.

~~~mermaid
flowchart TD
    H["HR/VMS<br/>Leaver effectiveAt"] --> I["IAM: canonical subject<br/>all accounts + engagements"]
    I --> D["IdP/Directory<br/>disable/revoke group"]
    I --> P["PIM/PAM<br/>eligibility, grant, session"]
    I --> A["SCIM/App/DB<br/>role, ACL, local account"]
    I --> T["Tokens/credentials<br/>PAT, API key, SSH, OAuth"]
    D --> R["Target readback + negative tests"]
    P --> R
    A --> R
    T --> R
    R --> Q{"Policy-violating access remains?"}
    Q -->|No| C["Closed with evidence"]
    Q -->|Yes / Unknown| E["Exception + owner<br/>compensating control"]
    E --> R
~~~

### 22.1. Common Post-Leaver Failures

- IdP user is disabled, yet a CRM local account remains active.
- Project access was granted via direct share outside IAM.
- Self-contained JWT remains valid at the Resource Server.
- PAM eligible role was not removed.
- Admin/shared credentials were known to the departed person.
- A service account still uses a secret the individual previously managed.
- Replicas or caches have not yet synchronized state.

**Review supports detection and verification**; it does not replace actual revocation actions. A “REVOKE” decision must be tracked until targets prove access is no longer effective.

### 22.2. Historical Access Must Not Be Restored for Rejoiners

Returning employees may be linked to their prior identity after verification, but roles/grants reviewed and revoked before Leaver must not be automatically restored. **Rejoiners require eligibility/roles matching new duties** and current justification.

## 23. When Is a “KEEP” Decision Valid?

KEEP requires credible justification, such as:

- Subject still holds a valid engagement with verified identity.
- Access is genuinely required for current duties.
- Resource/tenant/project scope is appropriate.
- Role or entitlement does not exceed task requirements.
- No SoD conflict, or covered by an authorized exception.
- Clear grant provenance and owner.
- Appropriate expiration/review schedule.
- No unresolved account/credential compromise signals.

### 23.1. Sample KEEP Justification

~~~text
Subject: P-2048
Entitlement: invoice.read@PRJ-17
Reviewer: Finance Data Owner
Reason:
  Handling invoice reconciliation for PRJ-17,
  assignment FIN-218 still active.
  Read-only within project; no export/admin.
Decision: KEEP
Review as-of: 2026-12-01
Review again: upon project end or Mover,
  and per approved review cadence.
~~~

Reviewers do not need to write essays per entitlement if the form captures **task ID, resource, and evidence reference**. However, a KEEP decision without justification or tied to an inactive owner will fail audit scrutiny.

## 24. When Must a Review Lead to REVOKE or MODIFY?

Signals include:

- Engagement is **ENDED** or subject lacks an owner.
- No task requires the permission.
- Role/resources exceed valid tenant/project boundaries.
- Admin/export exception exceeded its TTL.
- Unapproved direct ACL duplicating or expanding beyond standard roles.
- Role creates an unwaived SoD conflict.
- App/workload is decommissioned.
- Credential leaked or unauthorized use suspected.
- Unclear ownership of account/secret.
- Access granted based on a pre-Mover job or former manager.

**“No usage in logs” is an investigation signal, not always sufficient grounds for REVOKE.** Nor may critical access be retained simply because the reviewer lacked time to verify: escalate, apply temporary controls, and enforce deadlines.

### 24.1. MODIFY Must Be Measured by Effective Access

For example, `storage.admin@all-buckets` needs reduction to `storage.read@bucket-A`. After modification, verify:

- API allows reading bucket A per duties.
- API denies admin operations on A.
- API denies reading bucket B.
- Admin permission does not persist via inherited roles or other tokens.

## 25. Which Fields Should a Review Record Store?

Illustrative JSON data:

~~~json
{
  "campaignId": "CR-FINANCE-2026-Q4",
  "reviewItemId": "RI-2048-INV-EXPORT",
  "snapshotAt": "2026-12-01T00:00:00Z",
  "beneficiary": {
    "kind": "HUMAN",
    "canonicalId": "P-2048",
    "engagementId": "ENG-713",
    "accountId": "invoice-user-2048"
  },
  "target": {
    "applicationId": "invoice-app",
    "entitlement": "invoice.export",
    "tenantId": "tenant-vn",
    "resourceScope": "project-A",
    "grantSource": "direct-grant"
  },
  "risk": {
    "classification": "SENSITIVE_EXPORT",
    "sodConflict": false
  },
  "review": {
    "reviewerRole": "finance-data-owner",
    "decision": "REVOKE",
    "reasonCode": "MOVER_SCOPE_ENDED",
    "evidenceRef": "HR-MOVER-991",
    "decidedAt": "2026-12-02T11:00:00Z"
  },
  "remediation": {
    "requestedAt": "2026-12-02T11:05:00Z",
    "targetState": "ACCESS_REMOVED",
    "verified": false,
    "status": "PENDING_TARGET_READBACK"
  }
}
~~~

**`verified=false` is critical:** The reviewer decided REVOKE, yet the target has not confirmed removal. Do not transition the item to CLOSED merely to report campaign completion.

This is an **illustrative schema**, not a mandatory structure of any specific IGA product. Fields like `engagementId`, `risk.classification`, and `grantSource` must come from **authoritative sources**, not arbitrary requester input.

### 25.1. Protecting Review Data

Reviews expose an organization’s people–system–privilege graph. Restrict reviewers by scope, redact raw secrets/tokens, enforce retention, audit reads/edits, and avoid sending full sensitive entitlement lists via unprotected email.

## 26. Pseudocode for Quality Checks and Closing Review Items

This Python example illustrates **workflow logic**, not real IAM/PAM calls:

~~~python
# Educational pseudocode: not a production authorization enforcement system.
def evaluate_review_item(item, authoritative, target):
    issues = []

    subject_id = item["subjectId"]
    entitlement = item["entitlement"]
    resource = item["resourceId"]

    identity = authoritative.identity(subject_id)
    if identity is None:
        issues.append("UNKNOWN_IDENTITY")
    elif not identity.has_current_eligible_engagement(resource):
        issues.append("NO_CURRENT_BUSINESS_ELIGIBILITY")

    owner = authoritative.resource_owner(resource)
    if owner is None:
        issues.append("UNKNOWN_RESOURCE_OWNER")

    observed = target.read_effective_access(subject_id, resource, entitlement)
    if observed is None:
        issues.append("INCOMPLETE_TARGET_DATA")

    return {
        "readyForReview": len(issues) == 0,
        "issues": issues,
        "observedAccess": observed
    }


def can_close_revoke_item(decision, remediation, readback):
    if decision != "REVOKE":
        return False
    if remediation["status"] != "APPLIED":
        return False
    if readback is None or not readback["confidenceSufficient"]:
        return False

    # Verify effective permission within the decision scope.
    return readback["effectivePermission"] is False


# Do not auto-delete entitlements before a reviewer decides.
# Do not default to KEEP when data is missing or tasks expire.
# Exceptions must have an owner, deadline, and safeguards.
~~~

**Limitations:** This example does not handle cross-app account mapping, nested groups, multiple grant sources, sessions/tokens, tenants, deny policies, sync errors, or retries. Real systems require safe connectors, idempotency, SoD, auditing, and **end-to-end testing**.

## 27. Remediation: From Reviewer Decision to Actual Change

**Remediation** executes REVOKE/MODIFY decisions and resolves discovered exceptions.

| Scenario | Possible Action Needed | Verification Method |
|---|---|---|
| Unneeded role | Remove role/assignment in app | Read back role + test API access |
| Wrong IdP group | Remove membership | Check directory/IdP and target app |
| Excess direct ACL | Delete direct permission | Read back resource ACL |
| Expired PAM eligible | Revoke eligibility | Activation no longer possible |
| Active JIT grant | Terminate grant, session if needed | Session/target has no privilege |
| Contractor Leaver | Disable account, revoke roles and tokens | Read back IdP/SCIM/app/RS |
| Abandoned service principal | Deprovision workload/credentials | Target rejects old credentials |
| Overbroad export right | Switch to narrow read | Negative test export and out-of-scope |
| SoD conflict | Remove combination or enforce constraint | Test workflow/SoD policy |
| Unowned account | Investigate mapping; restrict by risk | Reconcile identity and access |

### 27.1. SCIM Is Only One Change Delivery Path

**SCIM** can create, update, or deprovision users/groups in supported applications. However, not every app implements SCIM, and **SCIM success does not prove local ACLs, sessions, or PATs were revoked**.

### 27.2. IdP Logout Does Not Equal Revoking All Tokens

SSO logout or disabling an account blocks **new logins**, yet issued access tokens or local sessions may still be accepted by Resource Servers until revoked or checked. Sensitive rights require risk-appropriate verification.

### 27.3. Multiple Grant Sources for One Permission

If a permission persists after removing role A because role B also grants it, verify whether **grant B still has valid justification**. Do not blindly delete B if it supports a separate engagement; equally, do not mark “revoke effective access” successful while policy-violating actions remain permitted.

## 28. Handling Overdue Reviews, Exceptions, and Missing Information

Every campaign encounters unanswered items, connector errors, and unclear entitlements.

### 28.1. Non-Responsive Reviewers

- Send reminders and escalate per policy.
- Reassign reviewers if the manager/owner had a Mover or Leaver event.
- For high-risk privileges, **temporary restriction** may be required lacking confirmed justification.
- Never manufacture fake certification via an unsubstantiated “auto KEEP.”
- If policy automates low-risk decisions, record the rule/version and source data basis.

### 28.2. Target Rejects Revocation Command

- Keep item in **REMEDIATION_PENDING / EXCEPTION_OPEN**.
- Retry safely so duplicate commands do not affect the wrong subject.
- Apply compensating controls: block at IdP, PEP, VPN/ZTNA, or other layers where suitable.
- Assign owner, deadline, severity, and notify security upon breach.
- Read back after recovery and update audit logs.

### 28.3. Reviewer Does Not Understand an Entitlement

Do not tell reviewers to “mark keep to be safe.” Provide a **data dictionary, app owner explanation, grant provenance, and risk label**; if still unclear, escalate.

## 29. Why a 100% Completed Review Campaign May Still Be Ineffective

Compare:

~~~text
Campaign A:
  1000 / 1000 items clicked KEEP
  0 revokes, 0 exceptions
  Reviewers saw no scope/permission semantics
  No target readback
  => Completion = 100%, effectiveness unproven.

Campaign B:
  960 / 1000 items decided
  70 REVOKE, 30 MODIFY
  20 revocations still unverified
  40 items awaiting owner clarification
  => Completion < 100%, but open risks are transparent.
~~~

Quality reporting separates **decision completion**, **remediation completion**, and **verified access correction**. Measuring only button clicks encourages uninformed bulk certification.

### 29.1. What Access Remains Uncovered?

If 100% of listed items were reviewed yet the list **excluded direct ACLs, workloads, and local accounts**, overall coverage cannot be claimed as 100% of the application.

## 30. Metrics and Audit Evidence

| Metric | What to Measure | Pitfall to Avoid |
|---|---|---|
| **Inventory coverage** | Share of apps/entitlement types collected | Missing data ≠ no access |
| **Identity mapping coverage** | Accounts mapped to right person/workload | Mapping by email/name causes mix-ups |
| **Reviewer assignment quality** | Items assigned to authorized owners | HR managers may not understand DB admin |
| **Decision completion** | Share of items with valid decisions | Does not reflect target remediation |
| **Remediation completion** | Share of REVOKE/MODIFY executed | API 200 does not prove effect |
| **Verified closure** | Share of items with valid readback | Ensure adequate test scope |
| **Stale access findings** | Grants past duties, expiry, or without owners | Check other valid grant sources |
| **Privileged exposure** | Standing/eligible high-risk roles remaining | Do not count only roles named “admin” |
| **SoD findings** | Conflicts in effective access | Can span multiple applications |
| **Unowned workload accounts** | Service principals lacking owners | Blind deletion can cause outages |
| **JML convergence** | Time from Mover/Leaver to valid effective state | Do not measure command dispatch time as outcome |
| **Exception aging** | How long unverified items persist | Never allow indefinite exceptions |
| **Review decision reversals** | Erroneous KEEPs requiring correction | Do not optimize by hiding mistakes |
| **Certification evidence quality** | Rationale, approver, resource, and policy captured | Bulk signatures are insufficient |
| **Access drift recurrence** | Previously revoked access reappearing | Check provisioning sources and role re-sync |

### 30.1. Evidence to Retain

- Campaign ID/scope, snapshot timestamp, and data coverage.
- Review item ID, identity/account mapping, and permission semantics.
- Reviewer, reviewer authority, and decision timestamp.
- Reason code, task/approval, or justification for KEEP/REVOKE/MODIFY.
- SoD/risk flags, separate exception/approval records when needed.
- Remediation command, target system, outcome, and timestamp.
- Readback/negative tests confirming effective access.
- Policy/version, JML events, and correlation IDs.
- Unresolved items, owners, deadlines, and compensating controls.

Do not store **passwords, private keys, raw access tokens, OTPs**, or unnecessary HR records in evidence packages. Restrict access to review reports because they expose the organization’s privilege map.

## 31. Scenario A: Manager Certifies All Employee Access

**Context:** A new manager oversees 30 staff and receives 1,500 access review items. The UI shows only `APP_GRP_0172` with no purpose description. The manager clicks KEEP ALL to finish on time.

**Flaw:** Decisions are not based on evaluable facts. One group could grant tenant-wide export or production admin.

**Improvements:**

1. Add business name, app, scope, risk, and permission semantics.
2. Reduce repetition by logically grouping roles while preserving drill-down.
3. Route complex technical entitlements to application/data owners.
4. Surface Mover/Leaver flags and grant provenance.
5. Allow ESCALATE or NEEDS_INFORMATION.
6. Measure decision quality, not just click completion rate.

**Lesson:** Accountable reviewers must have **comprehension and sufficient evidence to decide**.

## 32. Scenario B: Mover Accumulates Access Across Two Departments

**Context:** Phuong transfers from Sales to Finance. IAM grants the Finance role but does not remove CRM export. The Finance reviewer sees only Finance roles and selects KEEP on everything.

**Problem:** A department-scoped campaign **missed access in the former application**. Looking at a single system or scope hides residual paths.

**Resolution:**

1. Review by **canonical identity across applications**.
2. Compare current roles/projects against legacy Sales entitlements.
3. Check direct grants, nested groups, and tokens/sessions.
4. REVOKE unjustified Sales rights; retain rights supporting other valid engagements if any.
5. Verify CRM no longer permits policy-violating exports.
6. Update Mover rules to trigger access reviews on role changes.

**Lesson:** **Mover handling must address both access to add and access to remove**.

## 33. Scenario C: Leaver Whose Old Token Still Works

**Context:** HR/VMS triggers a Leaver event for a contractor at 18:00. IdP disables the account and IGA marks roles REVOKE. However, the API accepts a JWT access token issued at 17:50 until 18:50.

**Problem:** Role removal and IdP disablement do not guarantee the Resource Server stops accepting tokens. If policy requires immediate revocation at Leaver, additional mechanisms are required.

**Resolution:**

- Check API token validation, introspection, or account-state checks.
- Revoke refresh tokens/grants/sessions where supported.
- Evaluate token lifetimes and emergency blocking at the PEP.
- Read back via authorized, safe probes.
- Do not close Leaver while policy-violating access persists.
- Document actual latency and per-system responsibility.

**Lesson:** **Certified REVOKE does not equal verified deprovisioning**.

## 34. Scenario D: Ownerless Service Principal

**Context:** `svc-payment-reconcile` holds `db.read` and `vault.secret.read` in production. Its creator left six months ago. The current team is unsure which workflows rely on the credential.

**Risk:** Overbroad privileges, unrotated secrets, and an orphaned workload; yet immediate deletion could break payment reconciliation.

**Resolution:**

1. Inspect workloads, deployments, calling logs, and service catalogs.
2. Assign an accountable new owner.
3. Assess permissions and data classification.
4. Prioritize reducing `vault.secret.read` safely if unneeded.
5. Rotate/revoke credentials potentially known to the departed user when warranted by risk.
6. Test jobs after changes and read back denial of out-of-scope access.
7. If no valid workload remains, perform controlled deprovisioning.

**Lesson:** **Non-human identity reviews** require understanding production dependencies and credential governance.

## 35. Scenario E: Role Removed, Permission Persists

**Context:** A user is REVOKED from `storage_admin`. The connector removes the role and returns success. Yet `storage.delete@bucket-A` still works due to a direct ACL granted months earlier.

**Root cause:** **Multiple grant sources**. The review removed only one grant path, falling short of revoking the permission.

**Resolution:**

- Enumerate **roles, direct ACLs, resource policies, and nested memberships**.
- Identify which grants remain justified.
- Revoke invalid access across every source.
- Run negative API tests or equivalent verification.
- Record closure only after effective access is accurate, never prematurely.

## 36. Scenario F: Rarely Used Emergency Break-Glass Access

**Context:** Tooling flags an emergency account unused for over a year and recommends deletion as “unused.”

**Root cause:** Rarely used access may be **designed strictly for crisis scenarios**. Sound decisions cannot rest on usage alone.

**Review approach:**

- Verify purpose, authenticator/credential protection, custodians, and invocation path.
- Confirm privilege boundaries and emergency activation conditions.
- Conduct drills in authorized environments or procedures.
- Verify alerts, logging, post-use audit, and rotation.
- Consider KEEP under strict policy or MODIFY to bound risk.

**Lesson:** **Usage frequency neither proves necessity nor proves superfluity by itself**.

## 37. Self-Check Questions

**Q1.** How does access review differ from an access request?

**Hint:** A request asks for new access; a review re-evaluates **existing access** against current needs and state.

**Q2.** Manager chooses REVOKE, and the connector dispatches the command successfully. Is access considered actually revoked?

**Hint:** Not yet. Target readback is needed, along with checking alternate grant sources, sessions, and tokens within scope.

**Q3.** Must any permission unused for six months be deleted?

**Hint:** No. Check purpose, risk, infrequent duties, break-glass needs, and evidence.

**Q4.** A user remains active but transferred departments. Can former department access be KEPT because the account is active?

**Hint:** Not automatically. Review against engagement/duties and grant provenance.

**Q5.** A reviewer does not understand group `APP_GRP_0172`. What should they do?

**Hint:** Request app owner clarification, consult the permission catalog, or ESCALATE—never certify blindly.

**Q6.** A Leaver’s IdP is disabled, yet a local app account remains active. Must the review handle this?

**Hint:** Yes. Non-IdP paths must be deprovisioned and verified.

**Q7.** Workload `svc-report` has no HR manager. Should access review skip it?

**Hint:** No. Use the technical/service owner and service catalog; review access and credential lifecycles.

**Q8.** A user with Finance Reader accesses an invoice in another tenant. Should review check only the role name or resource scope?

**Hint:** Tenant/resource context and RBAC/ABAC effective authorization are required.

**Q9.** A PIM role is ELIGIBLE but not ACTIVE. Does it require review?

**Hint:** Yes, because the subject still holds the capability to elevate privileges.

**Q10.** A campaign reaches 100% completion without remediation evidence. Can we conclude all access is accurate?

**Hint:** No. Separate decision completion, remediation completion, and verified closure.

**Q11.** A contractor finishes contract A while holding contract B. How should review handle this?

**Hint:** Revoke A grants, verify B justification, and avoid over-revoking B or retaining A simply because the account is active.

**Q12.** A reviewer KEEPs access because the user uses it frequently. Is that enough?

**Hint:** No. Usage frequency does not replace business necessity, policy, and risk/SoD review.

## 38. Access Review Implementation Checklist

- [ ] **Purpose:** Campaign scope, risk tiers, and expected outcomes clearly defined?
- [ ] **Identity:** Accounts accurately mapped to canonical identities or workload IDs?
- [ ] **JML:** HR/VMS engagements, jobs/departments, projects, and effective dates reconciled?
- [ ] **Inventory:** IdP/directory, app-local roles, direct ACLs, nested groups, cloud/PAM, and required targets covered?
- [ ] **Data quality:** Missing/unknown distinguished from no access; connector health and snapshots checked?
- [ ] **Permission semantics:** Reviewers understand which actions/resources each role/group grants?
- [ ] **Scope:** Tenant, project, environment, and data classification clearly displayed?
- [ ] **Reviewers:** Valid owners, independent where SoD requires, with absence/delegation coverage?
- [ ] **Business evidence:** Tasks, tickets, engagements, or owner confirmation backing KEEP decisions?
- [ ] **Decisions:** KEEP, MODIFY, REVOKE, and ESCALATE recorded with reasons and timestamps?
- [ ] **Least privilege:** Overbroad roles, export/admin privileges, and unneeded permissions detected?
- [ ] **SoD:** Intra-app and cross-app conflicts plus time-bound exceptions evaluated?
- [ ] **Privileged:** Standing/eligible/JIT roles, PAM sessions, and secret access reviewed by risk?
- [ ] **Non-human:** Service accounts/workloads have owners, purposes, credentials, and expiries?
- [ ] **External:** Contractors/guests/federated subjects reviewed by sponsor/engagement?
- [ ] **Joiner:** Baseline rights match duties without cloning predecessor exceptions?
- [ ] **Mover:** Both old and new rights, multiple engagements, and stale tokens/sessions reviewed?
- [ ] **Leaver:** Never waiting for periodic campaigns; mandatory rights deprovisioned event-driven?
- [ ] **Provisioning:** SCIM/API/direct target updates have owners and controlled retries?
- [ ] **Readback:** Roles, ACLs, resource permissions, and sessions/tokens verified per policy?
- [ ] **No silent keep:** Non-responsive reviewers never treated as valid certification without policy?
- [ ] **Exceptions:** Unverified items have owners, risk, deadlines, and compensating controls?
- [ ] **Versioning:** Snapshots, decisions, remediation, policies, and review evidence timestamped?
- [ ] **Metrics:** Inventory coverage, decision completion, remediation, and verified closure tracked separately?
- [ ] **Privacy:** No passwords/secrets/tokens logged or entitlement lists shared beyond authority?
- [ ] **Reconciliation:** Reappearing revoked rights detected?
- [ ] **Governance:** Recurring issues fed back into role catalog and JML workflow improvements?
- [ ] **Closure:** Evidence proves **effective enforcement**, not just UI completion?

## 39. Summary

**Access review is the practice of re-evaluating granted permissions to determine whether a subject still genuinely needs, is permitted, and has justification to hold each right.** It differs from **access request** (asking for new access), **approval** (deciding on requests), and **provisioning** (executing changes). Quality reviews require **accurate data, authorized reviewers, clear scope/risk context, justified decisions, and verified remediation**.

In IAM, review connects **Joiner** (initial access matching duties), **Mover** (preventing old privilege accumulation), and **Leaver** (removing rights when engagements end) across **IdP/SSO, SCIM, RBAC/ABAC, PAM/PIM, service account governance, and auditing**. It must ask not only “keep or remove?” but also “**has scope been kept accurately or truly removed across all required access paths?**”

**A complete review campaign is never judged solely by KEEP/REVOKE button counts.** Quality lies in **business necessity, least privilege, SoD handling, remediation of wrong access, effective-access readback, and reducing residual access** across the entire identity lifecycle.
