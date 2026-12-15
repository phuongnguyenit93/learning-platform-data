# Identity Owner in IAM Subject and Role Management

## 1. Who Is an Identity Owner and Why Must One Be Designated?

In Identity and Access Management (IAM), an **identity owner** is the designated individual or unit **accountable for the lifecycle and validity of a digital identity**, including confirming that the identity still needs to exist, has a valid business relationship with the organization, and is governed per policy. Depending on governance models, this role may be called *identity custodian*, *account sponsor*, or *responsible owner*, though the names are not always synonymous; organizations must clearly define corresponding responsibilities.

Example: an integration account `svc-payment-export` runs nightly to transmit reconciliation files. The account may continue logging in for years after its creator transfers roles. Without a current accountable person, nobody confirms whether permissions should persist, who can approve changes, or how to revoke the account when the service retires. The **identity owner** closes that accountability gap.

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, this role ties directly to identity lifecycle management under **Joiner–Mover–Leaver (JML)**: from verification, account creation, and authorization to review, transfer, and revocation. Identity owners coordinate with IdP, SSO, SCIM, IGA, and RBAC/ABAC policies to reduce orphaned identities and residual access permissions; they do not necessarily operate those technical systems themselves.

**Lesson objective:** after reading, learners can identify the right identity owner for each subject type; distinguish owner from subject, manager, and resource owner; design owner assignment/handover; describe responsibilities in JML; and inspect governance evidence for both user accounts and service identities.

## 2. Distinguishing Identity Owner from Related Roles

A common source of confusion is that *owner* appears in many places in IAM. To avoid misdirected approvals, clarify **owner of which object**.

| Role | Accountable Object | Example Decisions or Actions | What Does Not Automatically Belong to the Role |
| --- | --- | --- | --- |
| **Identity owner** | Validity, accountability, and lifecycle of an identity | Confirm identity is still needed, periodically recertify sponsor, coordinate upon departure or service retirement | Cannot self-grant any permission on every application |
| **Identity subject** | Entity represented by the identity | Employee using an account, workload calling an API | Being the subject does not grant authority to edit employment status or approve one's own rights |
| **Manager / line manager** | Reporting line and employee job needs | Confirm job role, approve needs per policy | Not necessarily system owner or data owner |
| **Sponsor** | Sponsorship relationship for contractors, B2B guests, or special identities | Confirm contract, project, duration, and continued use | Not automatically an IdP operator |
| **Application owner** | Application, features, and in-app permissions | Define app roles, approve special privileges | Not the source of truth on employment status for all users |
| **Data / resource owner** | Dataset, resource, or sensitivity classification | Decide conditions for who can read/edit data | Does not automatically manage identity profiles |
| **Entitlement owner** | A specific role, group, or permission | Assess risk and approve sensitive permission grants | Does not necessarily decide identity creation |
| **IAM/IGA administrator** | Platform, provisioning workflows, and operational policies | Configure workflows, execute provisioning, track errors | Should not approve all requests merely due to technical privilege |
| **Source-of-truth owner** | Authoritative data source and data quality | Maintain HRIS, contractor catalog, or service registry | Not synonymous with owner of each individual identity |

An employee typically uses their account directly, while HR and business management confirm the employment lifecycle. An application has an *application owner* responsible for the system, while the application's service account has an *identity owner* designated as the service owner by the organization. The same person may hold both roles, yet **responsibilities** must still be separated in design.

> Useful rule: **The identity owner is accountable for whether the identity remains valid and governed; the resource/entitlement owner decides what the identity may do on their resources.** IGA policies may require multiple approvers together.

### Does "Owner" Mean Owning Another Person's Identity?

Do not interpret identity owner as owning a human being or holding full rights over their personal data. This role is **governance accountability and a point of escalation**, bounded by security policies, data protection, and data subject rights. Permissions to access personal data, lock accounts, view logs, or approve access must all be granted separately under least privilege.

## 3. Determining Owner by Subject Type

A single `owner = manager` rule cannot be imposed on all identities. Different subjects require different evidence and owner assignment rules.

| Identity Type | Who Is Typically the Identity Owner or Accountable Contact? | Authoritative Data Supporting Decision | Triggers to Watch |
| --- | --- | --- | --- |
| Employee (*workforce*) | Assigned manager/unit per policy; HR owns employment status | HRIS, personnel transfer system | Hiring, department transfer, departure, manager change |
| Intern, contingent worker, contractor | Internal sponsor or contract manager | Vendor management, contracts, project management system | Contract expiration, sponsor change, project end |
| B2B partner/guest | Internal sponsor or partner relationship team | Partner agreement, approved access requests | Access expiry, partner termination |
| B2C customer | Assigned CIAM/customer governance process; do not assign an employee as owner of each customer without business reason | CIAM/CRM, registration flows, legal requests | Account closure, fraud, data management requests |
| Service account / bot | Service owner, app ops team, or accountable engineering team | Service registry, CMDB, application catalog | Owner change, service retirement, integration stop |
| Cloud workload identity | Workload-owning team, service owner, designated ops group | Cloud inventory, IaC, service catalog | Workload deletion, environment change, auth change |
| Emergency (*break-glass*) account | Security team or designated privileged management role | PAM, emergency access control procedures | Custodian change, usage event, key review |
| Remaining shared account | One explicit accountable owner, alongside a replacement plan when feasible | Exception account catalog and PAM | User group change, need to rotate secrets, end exception |

**Owner selection rules should rest on real operational accountability, not on whoever first created the account.** An engineer creating a service account during deployment may leave; the durable owner must be the service owner or a role capable of assuming responsibility upon staff changes.

Some organizations assign a **primary accountable individual** and a **notification/backup group**. For critical accounts, naming only a generic group without an operational point of contact can create handling gaps; conversely, naming only one individual without a handover path is also risky. Governance agreements must clarify accountability, decision authority, and replacements.

## 4. How Does Identity Owner Relate to the Source of Truth?

The **source of truth** stores or confirms authoritative data; the **identity owner** holds accountability at the identity or business-relationship level. Some attributes are proposed by the owner yet must be confirmed by another source.

For example, a line manager knows an employee is about to switch departments; HRIS must still update the HR status through workflow before that change becomes trusted input for provisioning. Likewise, a sponsor may assert an external specialist is still on a project while the contract has expired; the system must enforce contract expiration policies rather than auto-extending access based solely on verbal confirmation.

| Attribute | Common Authoritative Source | What Role Does Identity Owner Play? |
| --- | --- | --- |
| `employeeStatus`, `department`, `managerId` | HRIS | Confirm business need, report discrepancies to HR; do not edit finalized status without authorization |
| `contractId`, `contractEndAt`, `sponsorId` | Contract/contractor catalog, sponsorship workflow | Confirm current sponsor, request approved extensions |
| `identityId`, IdP and account links | Authoritative identity store/IAM | Supply verification evidence when linking or resolving duplicate identities |
| `ownerId`, `ownerGroupId`, `ownershipStatus` | Identity governance/service registry per assignment | Accept or hand over accountability, periodically recertify |
| `approvedEntitlements` | IGA, approvals per app/data policy | Request and justify need; do not self-approve rights one manages |
| `actualEntitlements`, `accountEnabled` in apps | Target application or authentication system | Coordinate remediation when actual state drifts from approved decisions |

Good architecture prevents owners from freely editing every field that drives access. If `department` grants access via ABAC, write access to that attribute must be controlled. If a service owner wants to raise permissions on a privileged account, policy may require additional approval from the resource owner or security.

## 5. Data Model for Recording Owners and Evidence

An IAM/IGA system must be able to answer: **who holds current accountability, why, from when, until when, and who approved the change?** Having only an `ownerEmail` field is insufficient because email can change or the person's account may be disabled.

Simplified example record of a service account:

```json
{
  "identityId": "id-svc-271",
  "identityType": "SERVICE_ACCOUNT",
  "accountRef": "svc-payment-export",
  "lifecycleStatus": "ACTIVE",
  "serviceRef": "payment-export",
  "ownership": {
    "ownerIdentityId": "id-employee-431",
    "ownerGroupId": "team-payments-platform",
    "backupOwnerIdentityId": "id-employee-217",
    "assignedBy": "id-service-governance",
    "approvedAt": "2026-11-10T09:00:00Z",
    "effectiveFrom": "2026-11-10T09:00:00Z",
    "nextReviewAt": "2027-02-10T09:00:00Z",
    "status": "CONFIRMED"
  },
  "purpose": "Export reconciliation files",
  "environment": "production",
  "credentialManagement": "WORKLOAD_FEDERATION",
  "approvedEntitlementRefs": ["queue-read-finance", "storage-write-export"],
  "lastReconciledAt": "2026-11-22T06:00:00Z"
}
```

This is an **illustrative schema to explain principles**, not a mandatory format for SCIM, IdP, or IGA products. In practice, ownership relationships may be split into a separate table to record multiple owners by role, durations, and change history.

Design equivalent fields or structures for:

- **Stable identifiers:** `identityId`, `serviceRef`, referencing owners via policy-immutable internal IDs; email is only for contact.
- **Scope of accountability:** owner of which identity, which account, in which environment or contract.
- **Validity:** `effectiveFrom`, review date, or expiration; if ownership is revoked, provide a path to assign the next owner.
- **Decision origin:** who proposed, who approved, business basis, policy/rule version.
- **Confirmation state:** confirmed, awaiting handover, unowned, under review.
- **Evidence:** before/after owner history, review logs, change tickets, provisioning and reconciliation outcomes.

**Retain owner change history** rather than overwriting and losing the trail. When auditing an entitlement granted six months ago, you need to know who the owner was **at the time of approval**, not just today's owner.

## 6. Responsibilities Across the Joiner–Mover–Leaver Lifecycle

The identity owner is a governance link in JML. They can propose or confirm needs, while creating/disabling accounts and granting permissions are executed by IAM/IGA, IdP, SCIM/API, or application administration per policy.

| Stage | What Identity Owner Must Confirm | Coordinating Systems/Subjects | Closure Criteria |
| --- | --- | --- | --- |
| **Joiner** | Valid identity, usage purpose, business relationship, assigned owner, and expiry | HRIS/vendor system, IGA, IdP, application owner | Correct subject link, least privilege, accountable owner, and grant evidence |
| **Mover** | New relationship, old/new owner, rights to keep and rights to revoke | HR/contract manager, IGA, entitlement owner | Ownership handed over; old rights gone if unjustified; new rights approved |
| **Leaver** | Whether subject/service ended, resources to hand over, access list to revoke | HRIS, sponsor, IdP, PAM, applications | Access blocked per policy, reconciliation outcomes recorded, exceptions handled |
| **Periodic review** | Identity still needed, owner still right, actual rights valid | IGA, application/data owner, audit | Decisions and evidence recorded; drift findings tracked to remediation |

### 6.1 Joiner: Owner as a Governance Prerequisite When Creating Identities

A new employee is confirmed by HRIS and issued an `identityId`. Governance rules may automatically designate the manager as identity owner for review purposes; specialized permissions still go through corresponding approvals. For contractors, a sponsor is assigned before granting access, bound to the contract end date; for service accounts, a service owner and clear purpose are required.

An onboarding step should verify:

1. A **valid business event/relationship** from an authoritative source.
2. An **identity owner or equivalent accountability model** appropriate for the identity type.
3. **Least-privilege permissions**, expiration, and sensitivity-based approval routing.
4. **Accurate identity linking** across IAM profile, IdP, and application accounts; never rely solely on email.
5. An **audit trail** proving who requested, who approved, who executed, and actual outcomes.

### 6.2 Mover: Role Changes Must Also Address Ownership

When an employee transfers from Sales to Finance, the former manager may no longer be appropriate as the accountable contact. The workflow must address all three transitions: **HR attribute changes**, **owner/manager relationship changes**, and **permission changes**.

The new owner confirms job needs; the former owner hands over identities or assigned resources per process. IGA recomputes permissions using RBAC/ABAC and exception policies, revoking permissions tied to the old role if no longer approved. Where certain rights must be kept during handover, the request requires its own expiration, justification, and approver.

**Never turn Mover into simply adding new groups.** Keeping old groups after transferring departments is a common source of *permission creep* and residual access.

### 6.3 Leaver: Properly Revoking Responsibilities and Access

When HRIS confirms an employee departure, IAM must block access paths per policy. The identity owner or manager can help inventory resources for handover, yet **incomplete handover must never be used to keep unauthorized access open**. Emergencies require lock authority under incident response procedures without depending on owner availability.

For service accounts, an accountable person may leave while the service remains active. This is an **owner-change** event, not necessarily **service identity deletion**: find a successor person/team and verify whether continuing the account remains justified. Only when the service itself stops running should the workflow proceed to revoking identity and credentials and handling related permissions, secrets, and resources.

### 6.4 Review: Checking Identity Existence and Permission Level Separately

An owner may confirm an account still needs to exist while **lacking authority** to decide all application permissions. Therefore, reviews should separate at least two questions:

- **Identity certification:** is the identity still valid, is the owner right, and do purpose and duration remain accurate?
- **Access certification:** do granted and actual permissions still match needs, least privilege, and app/data policies?

Deciding to keep an account does not automatically mean keeping all its existing permissions.

## 7. Safe Identity Owner Handover

Owner changes due to team transfers, project rotation, or departures require a traceable workflow. For example, service `payment-export` transfers from Lan to Minh:

```mermaid
flowchart TD
    A["Detect owner leaving team / departing org"] --> B["Identify affected identities and accounts"]
    B --> C{"Valid new owner available?"}
    C -->|Yes| D["Verify eligibility, duties, conflicts of interest"]
    C -->|No| E["Assign controlled interim owner and alert"]
    E --> D
    D --> F["Approve handover per policy"]
    F --> G["Record owner history, effective date, and approver"]
    G --> H["Re-evaluate purpose, rights, credentials, and resources"]
    H --> I["Notify and confirm acceptance of accountability"]
    I --> J["Schedule review / close alert"]
```

A thorough handover handles **business accountability** and **technical privileges** together. If the outgoing owner held application admin rights, review those rights separately. Updating `ownerIdentityId` does not automatically revoke personal tokens, cloud roles, or access keys previously issued to the former owner.

**When no valid owner is found:** flag `ORPHANED_OWNER` or equivalent status, route to the responsible team, assess risk, and set a resolution deadline. For high-risk accounts or accounts lacking business basis, apply restriction/disablement measures per procedure. Never create an illusion of resolution by populating an arbitrary name merely to make the field non-null.

### Backup Owner Assignment Rules

For critical identities, define `primaryOwner`, `backupOwner`, and `owningTeam`. Document who bears **final accountability** and who acts when the primary is absent. If everyone is merely an undifferentiated "co-owner," during an incident each person may assume someone else will act.

## 8. Illustrative RACI Matrix

RACI clarifies who is **Responsible**, **Accountable**, **Consulted**, and **Informed**. This is an **example for one organization**; adjust to actual authorities, separation-of-duties policies, and IAM tooling.

| Activity | Identity owner / sponsor | HR or contract manager | IAM/IGA team | Application/data owner |
| --- | --- | --- | --- | --- |
| Confirm employment/contract status | C | **A/R** | I | I |
| Confirm purpose and accountable person for identity | **A/R** | C | C | I |
| Create/link canonical identity and technical accounts | C | C | **A/R** | I |
| Evaluate business access needs | **A/R** | C | C | C |
| Approve sensitive permissions on apps/data | C | I | C | **A/R** |
| Execute provisioning/deprovisioning via workflow | C | I | **A/R** | C |
| Recertify owner and continued need | **A/R** | C | C | I |
| Confirm actual permissions and remediate app drift | C | I | R | **A/R** |

A decision can involve multiple approval steps. The matrix aims to assign **one A role per activity**, though in real systems operational or incident-handling duties may be decomposed into smaller activities to preserve that rule. For employees, confirming the subject remains employed belongs to authoritative sources such as HRIS; a manager cannot unilaterally set status to `ACTIVE` if HR processes have not finalized it.

## 9. Identity Owner Across IdP, SSO, SCIM, and RBAC/ABAC

The owner role connects to IAM technologies, yet **does not replace** their functions.

**IdP and SSO.** The IdP manages sign-in sessions, MFA, and authentication credentials; SSO lets users enter applications via trust relationships, typically OIDC or SAML. Identity owners help confirm identities are authorized to operate per workflow, yet they do not hold the subject's passwords or tokens. Changing an owner should not silently alter authentication credentials unless an actual event requires it.

**SCIM/API provisioning.** After approval, provisioning systems can create, update, or disable accounts or groups. The owner is the accountability contact when discrepancies arise; an API response of `HTTP 200` or `204` **does not prove** all related permissions and active sessions have expired. Read back application state when needed and reconcile by risk.

**RBAC.** Roles like `finance-analyst` or `service-reader` map to permissions. The identity owner confirms business purpose and requests appropriate roles; entitlement owners or policies approve sensitive roles. An owner change is not a reason to automatically grant new admin permissions.

**ABAC.** Attributes like `department`, `partnerId`, `employmentType`, `environment`, or `dataClassification` participate in authorization decisions. Attributes affecting permissions must have their own trusted sources. Never trust self-declared values like `owner=admin` or `role=privileged` from a client to grant access.

Pseudocode for a service-access request policy:

```text
requestServiceAccess(identity, entitlement, purpose):
    require identity.type == SERVICE_ACCOUNT
    require identity.lifecycleStatus == ACTIVE
    require identity.owner.status == CONFIRMED
    require identity.owner.isCurrentlyEligible()
    require purpose is documented
    require policy.allowsRequestedScope(identity, entitlement)
    approval = entitlementOwner.review(identity, entitlement, purpose)
    if approval.denied:
        rejectRequest()
    else:
        provisionApprovedEntitlement(identity, entitlement)
        verifyTargetStateAndRecordAudit(identity, entitlement)
```

This is pseudocode illustrating control logic, not a specific API. In practice, add conflict-of-interest checks, multi-tier approval conditions, correlation IDs, retries, and rollback/remediation when target applications fail.

## 10. Service Accounts and Workload Identities: Where Clear Ownership Matters Most

Service accounts easily become **orphan identities** because they do not resign like employees. The engineer who created an account may leave the project, architecture may change, or an app may stop running; the account itself remains until a revocation workflow runs.

An owner accountable for a service identity should know:

1. **Which workload does the account serve?** Are `serviceId`, environment, repo/app, or workload clearly identified?
2. **Are permissions and resources justified?** Does it access only truly needed queues, buckets, APIs, and scopes?
3. **How are credentials managed?** Prefer workload federation, managed identity, or short-lived credentials where possible; for long-lived secrets, enforce vaulting, rotation, and revocation schedules.
4. **Who operates it and receives alerts?** Are there a primary owner, backup group, and incident escalation path?
5. **When should it be revisited?** Upon service retirement, maintainer change, API change, contract end, or review cycle.
6. **How is technical scope verified?** Are cloud permissions, local service accounts, access keys, tokens, certificates, and manual integrations reconciled?

Do not use personal user accounts to run long-lived system jobs. If an application forces a user-type account, manage it as an exception with explicit owner, purpose, replacement plan, and review deadline.

### Scenario: Service Owner Leaves While the Application Continues Running

- Employee Phong created `svc-monthly-report` when deploying reporting. The account has read access to database tables and write access to storage.
- Phong leaves. HRIS triggers Leaver for **Phong's identity**; inventory detects Phong is the owner of the **service identity**.
- The application-owning team confirms the service must keep running and designates the ops team lead as new owner with a backup. IGA records handover history.
- IAM reviews actual permissions of `svc-monthly-report`; removes unneeded rights, checks credentials, rotates secrets or binds workload identity per design as needed.
- If nobody accepts accountability or no evidence of the service remains, the account enters a risk-based revocation review workflow. Never leave it running indefinitely by default.

Key point: **owner Leaver and workload Leaver are two different events**, yet they must be linked so accounts managed by departing staff are never overlooked.

## 11. Periodic Reviews and Auditing of Identity Owners

Owner governance is trustworthy only with **periodic confirmation evidence** and **automated drift detection**. Simply adding an `ownerId` column to a database is not complete identity management.

| Control | Question to Verify | Appropriate Evidence |
| --- | --- | --- |
| Owner completeness | Which identities lack an owner or sponsor when required by policy? | Missing-owner identity report, remediation queue |
| Owner validity | Does the current owner still belong to an authoritative org/unit? | Reconciliation of owners against HRIS and service registry |
| Purpose of existence | Does the owner confirm the identity still has a purpose and active contract/service? | Recertification decision, expiry, and justification |
| Approval separation | Did a requester self-approve their own sensitive permissions? | Approval workflows, SoD policies |
| Actual permissions | Do app accounts/groups match approved permissions? | Reconciliation reports from IdP and applications |
| End of lifecycle | Do Leaver identities retain sessions, keys, or out-of-band accounts? | Deprovisioning outcomes, token/key reviews |
| Accountability history | Who was owner when the decision was made and when access was used? | Immutable/auditable history or protected change logs |
| Overdue reviews | How long have owner/access certification items been pending? | Due-date dashboard, risk levels, escalation |

A useful audit trail records: subject and owner IDs, event source, decision and reason, requester/approver, before–after validity, account/permission changes, per-target provisioning outcomes, execution timestamps, and correlation IDs. Protect logs and personal data per policy; **never log passwords, tokens, or secrets**.

Usable operational metrics:

- **Missing-owner identity rate** = identities requiring an owner without a valid owner / total governed identities.
- **Invalid-owner rate** = identities tied to departed or ineligible owners / total owned identities.
- **Owner handover turnaround time** = time from detecting handover trigger until new owner acceptance.
- **On-time owner review rate** = certification cycles completed before deadline / total due cycles.
- **Residual access drift rate** = identities holding actual permissions outside approvals / total reconciled identities.

Target thresholds depend on risk level, systems, and organizational regulations; a single SLA cannot apply identically across all workforce, partner, and service identities.

## 12. Integrated Scenario: Accountability and Access Rights Must Move Together

An enterprise has an order management application. The Logistics team owns the `delivery-sync` service with identity `svc-delivery-sync`. Initially, team lead Trang is the owner; the account can read a partner's orders and write delivery status.

**Joiner stage.** When initializing the service, app admin registers `serviceId`, integration purpose, and owner. Trang confirms the need; entitlement owners approve only required read/write rights; IAM provisions the workload identity, links it to the app, and records evidence.

**Mover stage.** The organization moves the service to the Platform team. Simply changing the repository ownership label is not enough: the identity's owner must transfer to an accountable person in Platform, operational alerts must update, and permissions for the new scope must be evaluated. An unused old staging access is revoked; valid production rights are kept upon approval.

**Leaver stage.** Months later, `delivery-sync` is replaced by another solution. The owner notifies of workload retirement; app admin confirms no dependent business flows remain; IAM disables the service identity and revokes related permissions, tokens/credentials, and integration accounts, then reconciles target state. Logs show who approved termination and which components confirmed successful revocation.

Suppose midway through Mover, outgoing owner Trang leaves before Platform accepts handover. This is an **escalation trigger**, not a reason to leave "owner = Trang" forever. The organization can assign an authorized interim owner and open an urgent task for formal confirmation. Owner changes must leave an audit trail while also reviewing Trang's permissions in repositories and service management systems.

## 13. Common Design Mistakes

**Mistake 1 — Treating the account creator as permanent owner.** The creator may only have executed a technical command. Assigning owners from a service catalog, business accountability, and handover processes is far more durable.

**Mistake 2 — Treating the owner as authorized to approve everything.** The owner confirms identity need; special permissions may require separate approval from resource owners, data owners, security, or SoD workflows.

**Mistake 3 — Failing to react when an owner leaves.** HRIS/IdP marks the person as Leaver, yet service accounts they managed keep running. Query `ownedIdentities` in reverse to trigger handover or review.

**Mistake 4 — Assigning a group mailbox nobody owns as owner.** A mailbox can receive notifications, yet an accountable role/individual and clear backup mechanism are still needed.

**Mistake 5 — Reviewing only permissions without reviewing identity existence.** An identity with no remaining purpose can hold a small permission set and still pose risk. *Identity certification* and *access certification* controls must complement each other.

**Mistake 6 — Disabling only SSO on Leaver.** Applications may retain local accounts, old sessions, API keys, or shared access. The subject may lose IdP login while residual access remains uncleaned.

**Mistake 7 — Auto-updating owner attributes from unauthoritative data.** If a client self-submits `ownerId` or `department`, that data is unapproved. Attributes affecting permissions must validate source, actor, and change policies.

## 14. Checklist for Applying in an IAM Project

When designing identity owner governance for a new subject type or application, answer:

1. **Definition:** Which decisions is the identity owner accountable for? How does the role differ from manager, sponsor, application owner, entitlement owner, and IAM operators?
2. **Scope:** Which identity types require an owner? For B2C users, non-human subjects, and break-glass accounts, what is the alternative accountability model?
3. **Source of truth:** From which system and policy is the owner determined? Who can change and approve owners?
4. **Durability:** Which identifier key links owners? Are there backup owners, change history, expirations, and detection of invalid owners?
5. **Joiner:** Are owner/sponsor and valid business purpose present before granting access, along with accurate identity linking to app accounts?
6. **Mover:** Are responsibilities and permissions automatically re-evaluated, old permissions revoked, and time-bound exceptions managed?
7. **Leaver:** Are departing owners detected so owned identities are never overlooked? Are there procedures for service retirement, contract termination, and emergency access locking?
8. **Authorization:** Are requester, approver, and executor separated in line with SoD, especially for high privileges?
9. **Reconciliation:** Is actual state verified across IdP/apps/SCIM and non-SSO credentials, handling orphaned accounts and excessive rights?
10. **Auditing:** Can you trace who was accountable at change time and what actually executed, with protected history and evidence?

**An identity owner is the point of accountability throughout an identity's lifecycle**, connecting subject, business purpose, source of truth, and access decisions. When this role is clearly defined and integrated with JML, RBAC/ABAC, IdP, SSO, SCIM, service account management, and audit reconciliation, organizations can address both core questions: "**Does this identity still have a valid reason to exist?**" and "**Do its actual permissions remain within approved scope?**"
