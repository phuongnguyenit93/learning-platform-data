# Assigning Organizations in Identity Enrollment

## 1. What is organization assignment?

In **Identity and Access Management (IAM)**, *identity enrollment* is the process of ingesting and verifying information about a principal, establishing a digital identity, linking the identity to related entities, and preparing the conditions to issue accounts or access permissions. **Organization assignment** is the step of establishing the relationship between an identity and **the organization or organizational scope in which that identity has a valid basis to participate**.

For example, a new hire is verified as belonging to Company A. IAM can link their identity to organization `org-company-a`. This linkage helps define the identity governance scope, onboarding policies, approval routing, and which resources may be considered for access grants. If the employee is assigned to the Engineering department, the system can additionally store department or position relationships within the organization.

**Assigning an organization does not automatically grant all permissions of that organization.** A person may belong to Company A without being allowed to access every repository, report, or document of Company A. Actual permissions must still be determined via **RBAC/ABAC** policies, groups, roles, entitlements, security conditions, and enforcement in target systems.

In **Joiner–Mover–Leaver (JML)** identity lifecycle management, organization relationships directly determine who belongs to which scope, who is responsible for approving access, who may use which resources, and when access must be modified or revoked.

### Objectives to achieve

A sound organization assignment must answer:

1. **Which identity** is being assigned, and has it been verified and bound to the right person or workload?
2. **Which organization** is the target, and does it have a stable identifier, valid status, and clear governance boundaries?
3. **Why is it assigned:** employment contract, partner relationship, project assignment, sponsorship, or an approved decision?
4. **Who has authority to confirm** the data source and approvers?
5. **When does the relationship take effect**, and must it automatically expire or undergo review upon role changes?
6. **Which permissions depend on the relationship**, and how will they be revoked when the relationship ceases to be valid?

## 2. Distinguishing organization from related concepts

The term `organization` is used by HRIS platforms, IdPs, SaaS applications, and cloud platforms in different ways. Before building an enrollment flow, an organization must define the exact scope.

| Concept | Meaning | Example | Impact on IAM |
| --- | --- | --- | --- |
| **Organization** | Entity or governance domain recognized by the system | `org-company-a` | Scope of management, approvals, policies, and resources |
| **Legal entity** | Corporate legal entity or employing entity in HR | Company A Vietnam | Basis for employment relationship, compliance, and employing entity |
| **Department / Org unit** | Subdivision within an organizational structure | Engineering, Accounting | Attribute for RBAC/ABAC and reporting lines |
| **Project / Team** | Work assignment scope | Project Atlas | Basis for project-scoped access, often time-bounded |
| **Tenant** | Data or configuration isolation boundary of an application/service | Tenant A on a SaaS platform | Access isolation rules that must be enforced at the application |
| **Directory / IdP realm** | Domain storing and authenticating identities | Enterprise directory | Account source, login policies, and synchronization |
| **Group** | Collection of identities/accounts for administration or permission distribution | `engineering-readers` | Can map to specific entitlements |
| **Role** | Defined set of permissions or responsibilities | `ReportViewer` | Determines permitted types of actions |

These concepts **may overlap organizationally without necessarily mapping one-to-one**. A corporate group may have multiple legal entities within one tenant; one organization may span multiple application tenants; one person may work for two organizations; a department may be renamed while the organization code remains unchanged.

Therefore, never assume implicitly that:

- `organizationId` is always identical to `tenantId`;
- an email domain equates to an organization;
- organization membership automatically grants membership in every group of the organization;
- an employee's manager has access to all data belonging to the organization;
- changing departments always requires changing organizations.

If a system uses the organization concept as a **tenant security boundary**, every resource query must enforce the corresponding boundary. If it is only an **HR classification attribute**, a separate policy is needed to govern its impact on access.

## 3. Organization assignment is a lifecycle-managed relationship

Rather than treating `organizationId` merely as a text field in a profile, view the assignment as a relationship with provenance and state:

> Identity X **belongs to** Organization Y, **based on** Z, **during period** T, **confirmed by** an authoritative source.

Fields to define depending on the system model:

| Relationship attribute | Meaning | Example |
| --- | --- | --- |
| `identityId` | Assigned digital identity | `id-482` |
| `organizationId` | Stable organization identifier | `org-company-a` |
| `relationshipType` | Type of relationship | `employee`, `contractor`, `partner` |
| `sourceSystem` | Authoritative confirming system | `hris-main` |
| `sourceReference` | Employment/contract/sponsorship record ID | `employment-2026-18` |
| `validFrom`, `validUntil` | Business validity interval | Starts on hire date, ends per contract |
| `status` | Scheduled, active, suspended, ended | `active` |
| `approvalReference` | Approval evidence if required by policy | `approval-705` |
| `ownerOrSponsor` | Person accountable for the relationship | Valid manager or sponsor |
| `sourceVersion` | Update version from the originating system | `8` |

**An identity may link to multiple organizations** when business needs permit. The model must clearly specify the `primary organization` (if genuinely needed), secondary relationships, applicable scope of each relationship, and how context is selected upon sign-in. Do not enforce a rule limiting an identity to a single organization if the system must support multiple contracts, customers, or tenants.

### Conceptual relationship diagram

~~~mermaid
flowchart LR
    H["Authoritative source<br/>HRIS / partner system"] -->|"confirms"| E["Employment / Sponsorship<br/>Business relationship"]
    P["Person / Workload<br/>Principal"] -->|"mapped to"| I["IAM identity"]
    E -->|"basis for assigning"| M["Organization membership<br/>Time-bounded relationship"]
    I -->|"subject of"| M
    M -->|"within scope of"| O["Organization"]
    O -->|"may link to"| U["Org unit / Project / Tenant"]
    M -->|"input to"| C["IAM policy / Approval"]
    C -->|"grants when eligible"| R["Group / Role / Entitlement"]
    R -->|"controls"| T["Resource"]
    I -->|"provisions"| A["Application account"]
    A -->|"accesses via target controls"| T
~~~

The diagram illustrates the relationship between organizational data and access evaluation. Final authorization is enforced at the **application or service owning the resource**, even when the identity already holds an organization in IAM.

## 4. Authoritative sources for organization assignment

Users should never be allowed to pick an arbitrary organization and have that value treated as a security basis. Organizations must designate **authoritative sources** by identity and relationship type.

| Identity type | Organization confirmation source (examples) | Required basis |
| --- | --- | --- |
| Employee | HRIS and HR administration unit | Employment record, legal entity, status, and effective date |
| Transferred employee | HRIS / approved mobility workflow | Old/new organization, effective date, and remaining relationships |
| Contractor | Contractor/partner management system | Contract, sponsor, term, and sponsoring organization |
| B2B partner | Partner directory or organization invitation flow | Partner legal entity, authorized inviter, collaboration scope |
| Multi-tenant app customer | Product's tenant/membership system | Valid invitation, tenant admin permission, linkage verification |
| Workload / service identity | Service catalog and application ops team | Owner, application, environment, accountable organization |

Within an enterprise, **HRIS may be authoritative for employment relationships while not being the canonical source for all cloud permissions**. Likewise, an application's member list may reflect actual state without necessarily having authority to decide who remains an employee.

Sources must be defined per attribute: `legalEntityId` comes from HR, `projectId` may come from a project system, and SaaS `organizationId` may be governed by a tenant management system. When sources conflict, apply precedence rules defined per relationship type rather than picking the most recently updated value arbitrarily.

### ID mapping challenges

One organization may carry different identifiers across systems: `org-company-a` in IAM, `legal-018` in HRIS, and `tenant-a-01` in SaaS. A **governed mapping table** between these identifiers is required. Avoid relying solely on display names like "Company A," department names, or email domains because they can change, collide, or be shared.

## 5. Pre-assignment verification checks

Before creating or activating a membership, the enrollment workflow should perform the following checks:

1. **Valid identity:** principal verified at an appropriate level; accurately linked to `personId`/`workerId` or workload; no signs of erroneous account linking.
2. **Organization exists:** `organizationId` is real, not disabled, and not an arbitrary code injected by a requester from another tenant.
3. **Valid basis:** employment relationship, contract, invitation, or sponsorship confirmed; never use an unapproved draft as an activation basis.
4. **Authorized requester:** administrators, sponsors, or automated flows may assign only to organizations within their delegated scope.
5. **Non-conflicting relationships:** is multi-organization supported, and does the new membership duplicate, overwrite, or conflict with an active relationship?
6. **Accurate effective dates:** determine `validFrom`, `validUntil`, timezone, and inclusive/exclusive rules when inputs are calendar dates.
7. **Appropriate access policies:** which organization assignments require extra approvals, strong authentication, or segregation of duties?
8. **Data controls:** transmit only necessary attributes to the IdP, tokens, or applications; avoid exposing HR personal data.

If a **condition required for safe assignment** cannot be verified, hold the request in a pending state rather than silently assigning a default organization. Where minimal access is needed to complete onboarding, enforce an explicit policy with restricted resources and expiration.

## 6. Organization assignment workflow during identity enrollment

Typical flow from HR/partner input to access rights:

~~~mermaid
flowchart TD
    A["Receive enrollment request / HR event"] --> B["Verify identity and link person/workload"]
    B --> C["Obtain organization from authoritative source"]
    C --> D["Validate organization ID, status, tenant, term"]
    D --> E{"Valid data and sufficient basis?"}
    E -->|"No"| F["Block activation, log error, handle exception"]
    E -->|"Yes"| G{"Organization owner approval needed?"}
    G -->|"Yes"| H["Verify approval"]
    H -->|"Rejected"| F
    H -->|"Approved"| I["Persist identity–organization relationship"]
    G -->|"No"| I
    I --> J["Evaluate conditional group, role, entitlement policies"]
    J --> K["Provision IdP / applications if needed"]
    K --> L["Reconcile actual permissions and write audit"]
~~~

**Step 1 – Receive request.** Collect at minimum identity ID, organization ID, data source, relationship type, and effective milestone. Never use pre-existing permissions in a target system as sole proof of organizational status.

**Step 2 – Verify and link.** If the person already has an identity, correlate via stable IDs rather than merging by email. For returning hires, check identity reuse and any permissions left over from the prior tenure.

**Step 3 – Validate organization.** The organization must be a governed object with an owner/point of contact and valid state. When an organization has multiple tenants, establish explicit tenant mappings.

**Step 4 – Approve and persist.** Create the relationship with history, status, and validity window. Support safe replay (*idempotency*) so re-delivered events do not create duplicate memberships or access grants.

**Step 5 – Compute derived permissions.** Base them on RBAC/ABAC rules, worker type, role, project, and sensitivity level. Special permissions require resource owner confirmation when policy mandates.

**Step 6 – Provision and verify.** Sync required state to the IdP and applications, then reconcile accounts, groups, roles, ACLs, and effective permissions. On per-system failures, save processing status for retries or hand off to an accountable owner.

## 7. Example organization assignment record

Illustrative JSON example—**not a mandatory standard schema of any IAM product or the SCIM protocol**:

~~~json
{
  "relationshipId": "membership-2026-340",
  "identityId": "id-482",
  "organizationId": "org-company-a",
  "relationshipType": "employee",
  "sourceSystem": "hris-main",
  "sourceReference": "employment-2026-18",
  "status": "active",
  "validFrom": "2026-11-23T00:00:00+07:00",
  "validUntil": null,
  "isPrimary": true,
  "approvalReference": "hr-confirmation-778",
  "sourceVersion": 8,
  "createdAt": "2026-11-22T10:31:00+07:00"
}
~~~

Example Mover event for an organization change:

~~~json
{
  "eventId": "hr-event-940",
  "eventType": "employment.organization_changed",
  "personId": "person-482",
  "employmentId": "employment-2026-18",
  "oldOrganizationId": "org-company-a",
  "newOrganizationId": "org-company-b",
  "effectiveAt": "2026-12-01T00:00:00+07:00",
  "approved": true,
  "sourceVersion": 9
}
~~~

A safe update must determine precisely **which relationship ends**, **which relationship begins**, and **which permissions must be recomputed**. If this person holds another valid relationship with `org-company-a`, ending `employment-2026-18` does not necessarily revoke every permission in organization A.

### Pseudocode for assignment

~~~text
assignOrganization(identityId, requestedOrgId, sourceEvent):
    identity = lookupVerifiedIdentity(identityId)
    organization = lookupManagedOrganization(requestedOrgId)
    require(identity != null AND organization.isActive)
    require(isTrustedAuthoritativeSource(sourceEvent))
    require(sourceEvent.isApprovedFor(requestedOrgId))
    require(sourceEvent.subjectMatches(identity))
    require(requestedOrgId IN permittedOrganizationScope(sourceEvent.actor))
    require(sourceEvent.version >= currentAcceptedVersion(sourceEvent.sourceReference))

    membership = upsertIdempotently(
        identityId,
        requestedOrgId,
        sourceEvent.sourceReference,
        sourceEvent.effectiveInterval
    )
    recordAudit(sourceEvent, membership)
    targetAccess = evaluatePolicies(identity, membershipsAtEffectiveTime(identity))
    provisionAndReconcile(targetAccess)
    return membership
~~~

This is merely pseudocode expressing business responsibilities. Real systems must handle concurrent updates, persist transaction states and idempotent retries, perform asynchronous synchronization, validate versions, and recover from partial successes.

## 8. Primary organization, secondary organization, and multi-organization

Some systems require each identity to have **one primary organization** to determine the managing unit or default directory. Meanwhile, multi-tenant applications may allow users to belong to **multiple organizations**.

Examples:

- A parent-company employee assigned to support a subsidiary: the primary organization may remain the employing company, while a secondary organization reflects approved collaboration access.
- A consultant under contract with two clients: each relationship needs its own sponsor, term, and permission set.
- A SaaS user invited into two tenants: permissions inside tenant A must not automatically bleed into tenant B.

Principles:

1. **Distinguish membership from active selected context.** When a user switches organizations in the UI, the application must evaluate permissions against the target organization; never carry over permissions from the prior organization.
2. **Do not merge permissions across organizations unless policy allows.** Especially across different customers or legal entities.
3. **Relationships have independent terms.** Ending contract A revokes only permissions derived from A without arbitrarily blocking a valid relationship B.
4. **Primary does not mean higher privilege.** It only carries meaning as defined by the system, such as routing administration or choosing a default context.
5. **Prevent cross-tenant leakage.** Queries, APIs, caches, exports, and background jobs must enforce the authenticated tenant/organization boundary.

Changing a primary organization should be treated as a major identity lifecycle event. It may affect the manager, account type, sign-in policies, provisioned applications, and data residency constraints.

## 9. From organization assignment to RBAC and ABAC

**RBAC (Role-Based Access Control)** applies roles according to job function. Organization membership can act as a prerequisite for granting a role—for instance, someone working in organization A with job code `SALES_ANALYST` is eligible for `SalesReportViewer` scoped to A.

**ABAC (Attribute-Based Access Control)** checks attributes of the principal, resource, and context; organization is a common attribute. A policy may require the principal's organization to match the resource's owning organization, the identity to be active, and the role to permit the action.

Example **pseudocode** policy, not representing any specific product's syntax:

~~~text
ALLOW subject READ resource IF:
    subject.identityStatus == ACTIVE
    AND activeMembership(subject, resource.organizationId)
    AND subject.roleWithin(resource.organizationId) includes REPORT_VIEWER
    AND resource.sensitivity <= subject.approvedClearance
    AND request.tenantContext == resource.tenantId
    AND noHigherPriorityDeny(subject, resource, request)
ELSE DENY
~~~

The `activeMembership` condition must check the **currently effective relationship** at request time, not merely a stale claim from an earlier sign-in. Depending on architecture, the backend may query the entitlement source, validate fresh tokens, use bounded caches, or employ active revocation mechanisms.

### Counter-example: organization equals all permissions

If an application checks only `user.organizationId == resource.organizationId`, a new employee in organization A could view all financial, HR, and trade-secret data of A. A proper model must continue verifying **role, resource, action, data classification, and additional conditions**.

## 10. Roles of HRIS, IdP, SSO, and SCIM

Organization assignment often spans multiple system layers. Each layer has a defined scope of responsibility:

| Component | Role in organization assignment | Limitations to understand |
| --- | --- | --- |
| **HRIS / partner source** | Verifies employment/partner relationships and business organization scope | Not the place to govern every technical entitlement |
| **IAM governance** | Links identity–organization; evaluates conditions, approvals, terms, and JML | Target state must be confirmed in target systems |
| **IdP (Identity Provider)** | Manages login identities, status, groups, and required organization attributes | IdP groups/claims do not cover all local ACLs |
| **SSO (Single Sign-On)** | Transmits authentication info and configured claims to applications | Successful login does not auto-grant access to all org resources |
| **SCIM (System for Cross-domain Identity Management)** | Syncs User/Group lifecycle with supported applications | No guarantee every app understands custom `organizationId` or tenant rights |
| **Target application** | Maps accounts/groups and enforces resource, tenant, and ACL controls | May hold local permissions or unrevoked sessions |

In SCIM, transmitting organization info may require **application-supported fields/extensions and explicit mapping contracts**. Never assume simply sending an `organizationId` field causes every application to create tenant memberships or assign proper rights.

In SSO using OIDC or SAML, any organization/tenant claims must be verified by the application for **trusted issuer**, signature, audience, expiration, and appropriate context. **Arbitrary client-supplied claims** cannot replace server-side organization membership decisions. If a user changes organizations, the application must ensure tokens/sessions and effective permissions update properly.

### Example synchronization flow

~~~mermaid
sequenceDiagram
    participant HR as HRIS / authoritative source
    participant IAM as IAM governance
    participant IdP as IdP
    participant App as Target application
    HR->>IAM: New organization, identity, effective time
    IAM->>IAM: Validate source, organization, and policy
    IAM->>IAM: Record identity–organization relationship
    IAM->>IdP: Update approved attributes / groups
    IdP->>App: SCIM / API if supported by app
    App-->>IAM: Provisioning / membership outcome
    IAM->>App: Reconcile actual access and tenant boundaries
    App-->>IAM: Confirmation status / errors to handle
~~~

A successful sync response only reflects that a job ran. To prove the request is complete, verify **membership and effective access inside the application**.

## 11. Organization relationships in Joiner–Mover–Leaver

### 11.1. Joiner — establish valid organization from the start

When a new hire is verified by HR, IAM links the identity to the organization based on `employmentId` or an equivalent basis. Depending on workflow, accounts may be staged ahead of the start date while access is activated only at the permitted milestone. Baseline role policies, additional entitlement approvals, and provisioning tracking follow.

For example, an employee joins organization A, Engineering department. The `member_of_organization A` relation sets governance scope, while `department Engineering` combined with job code and projects determines specific permissions. The system must avoid granting organization B's permissions simply due to similar group names or emails.

### 11.2. Mover — changing organizations or reporting units

Moving from organization A to B may require:

1. Checking whether it is genuinely an **organization change** or merely a department/project transfer within the same organization.
2. Determining the effective date, new HR/partner relationship, and approvals.
3. Computing **current permissions** and **target permissions** in each organization.
4. Revoking permissions tied to A when no longer justified, including groups, app roles, ACLs, direct shares, and API permissions if any.
5. Assigning membership B and granting B permissions per policy; sensitive access requires separate approval where applicable.
6. Reconciling IdP accounts, applications, tenants, and tokens/sessions according to risk requirements.

If a brief handover period is needed, the remaining valid relationship with A must be recorded as a **scoped, approved, time-bounded exception**, rather than leaving membership open indefinitely for convenience.

### 11.3. Leaver — terminating organizational relationships

When a contract or sponsorship ends, IAM must terminate the **organization membership tied to that basis** and revoke derived entitlements. If no other valid working relationship remains, the Leaver workflow may disable the identity/accounts per policy; if relationship B remains valid, preserve B's genuinely valid access while revoking A's portion.

Merely clearing an `organizationId` field in a profile or removing a user from an IdP group does not prove the target application retains no old permissions. Reconcile local accounts, direct ACLs, nested groups, sessions, and tokens according to each system's capabilities.

| Situation | Appropriate handling |
| --- | --- |
| Employee changes department within same organization | Review department-based roles/access; organization change not necessarily required |
| Employee transfers from legal entity A to B | Update relationship from HR source, handle A/B permissions and account state appropriately |
| Contractor sponsorship in A expires | Revoke A membership and access at expiration; evaluate any other relationships |
| SaaS user leaves tenant A while keeping tenant B | Revoke only A permissions and verify no cross-tenant leakage |
| Owner accountable for a workload leaves | Transfer ownership; review workload keys/roles and personal permissions |

## 12. Organizations for service accounts and workload identities

Machine, service, job, or API client identities typically **do not have an HR employee record of their own**. Their organization assignment should originate from the service catalog, application, runtime environment, and accountable operations team.

For example, `billing-sync-prod` is a workload serving organization A's billing system:

- `organizationId` identifies the accountable unit and resource scope.
- `ownerTeam` designates the team authorized to approve and review.
- `workloadId` identifies the service/environment using the identity.
- Entitlements grant access only to necessary APIs, secrets, queues, and databases.
- Workload state must be reviewed when the service is decommissioned, changes owners, or moves organizations/environments.

An owner leaving the organization is **not automatically grounds to immediately delete a running workload identity**, as this can cause service outages. The workflow must transfer accountability, review permissions and credentials, and revoke personal privileges held by the departing user.

Service accounts shared across multiple organizations represent a high-risk area. If unavoidable, isolate permissions per tenant, identify context accurately, log per organization, and avoid using a single credential with administrative access across all tenants when unnecessary.

## 13. Security risks of improper organization assignment

| Risk | Example | Control |
| --- | --- | --- |
| **Self-selecting an unauthorized organization** | User alters request from A to B to enter tenant B | Enforce server-side authorization against authoritative sources |
| **Confusing organization with tenant** | Using HR `orgId` as SaaS `tenantId` | Govern mappings explicitly; verify application boundaries |
| **Linking identity to wrong person** | Two users with same email merged into one identity | Use trusted IDs and link-verification workflows |
| **Over-broad default group assignment** | Membership A automatically grants `OrgAdmin` | Separate membership from admin roles; require approval for privileged roles |
| **Non-expiring memberships** | Contractor past contract end remains in organization A | Store expiration dates, run JML, and reconcile effective access |
| **Residual access after Mover** | Person transferred to B still views A's documents | Compute access delta; inspect ACLs and sessions/tokens |
| **Trusting stale claims** | Token issued before org change still accesses A | Check sessions, token lifetimes, and risk-appropriate revocation |
| **Cross-tenant cache pollution** | Data for tenant A served from B's cache | Partition caches and queries by authenticated tenant context |
| **Organization renamed or merged** | Application IDs not updated during M&A | Maintain immutable IDs, versions, and migration workflows |

Every organization check tied to an **access decision** must execute at a trusted enforcement point (backend/API, policy engine, or appropriate authorized component). Merely hiding UI features or organization dropdowns does not protect data.

### Avoiding pitfalls in multi-tenant application implementation

Suppose an API serves reports at `/organizations/{orgId}/reports`. The server must verify that the identity **is still a valid member of `orgId`**, holds the report-reading role **within that exact context**, and that every queried resource genuinely belongs to the permitted tenant/organization. Never accept `orgId` from the URL path as sole proof of authorization.

In systems with organization hierarchies, permission inheritance from parent to child organizations (if allowed) must be explicitly defined. Never assume everyone in a parent organization may read confidential data across all subsidiaries.

## 14. Auditing and reconciling organization assignments

To explain why an identity belongs to an organization, systems should record:

- Identity ID and organization ID, relationship type, authoritative source, and source record ID.
- Approval status, approver or sponsor where required, purpose, and applicable policy.
- Effective start/end timestamps, ingestion timestamp, and actual execution timestamp.
- Before/after relationship states, event ID, source version, and duplicate/late-event handling outcomes.
- Affected groups, roles, entitlements, and provisioning/deprovisioning statuses.
- Target-system reconciliation outcomes, retry errors, exceptions, and accountable owner.

Example minimal audit record:

~~~json
{
  "eventId": "hr-event-940",
  "identityId": "id-482",
  "action": "organization_membership_changed",
  "oldOrganizationId": "org-company-a",
  "newOrganizationId": "org-company-b",
  "effectiveAt": "2026-12-01T00:00:00+07:00",
  "policyDecision": "approved",
  "provisioningStatus": "completed",
  "accessReconciliation": "confirmed",
  "sourceVersion": 9
}
~~~

This example illustrates log structure only. When an action spans multiple targets, maintain **per-system statuses** rather than a single `completed` flag that masks failures in another application.

Useful operational metrics:

| Metric | Purpose |
| --- | --- |
| Identities holding access without a valid organization | Detect missing links or orphaned accounts |
| Expired memberships still marked active | Identify residual access |
| Mismatches between HR/partner sources and IAM | Detect bad source data or unprocessed records |
| Mismatches between IAM and target apps | Detect un-synced SCIM/API/ACLs |
| Mover/Leaver completion time by organization | Measure access-revocation latency |
| Multi-org memberships lacking an owner or sponsor | Identify unaccountable relationships |
| Organization assignment events rejected for lacking basis | Track enrollment quality and approval rules |

There is no universal KPI threshold for all enterprises. Organizations must define targets and priorities based on data sensitivity, risk level, and revocation SLAs.

## 15. Practical scenario: employee transfers from organization A to B

**Context:** Employee Mai belongs to `org-retail-a`, has an IdP account, belongs to group `retail-a-analysts`, and holds read access to organization A's reports. Starting Dec 1, HR formally transfers Mai to `org-retail-b`. In the reporting app, Mai also holds a directly assigned permission to view dashboard A.

**Workflow to execute:**

1. Verify the authoritative HR event, `employmentId`, organizations A/B, and effective milestone. Confirm this is not merely a department change within the same organization.
2. Link the event to Mai's exact IAM identity using stable IDs; never rely solely on email.
3. Determine which relationship A ends and which B starts; check if any other contract or duty remains valid in A.
4. Evaluate target roles and entitlements. Read access to B reports must satisfy B resource owner policies and approvals.
5. Revoke membership, groups, and specific permissions in A that lack ongoing basis; address the **directly shared dashboard A** as well.
6. Update attributes/groups in the IdP, sync SCIM/API where supported, and check actual permissions in the application.
7. Record source, approvals, execution timestamps, reconciliation outcomes, and any approved handover exceptions.

**Correct outcome:** Mai can use B resources within approved scope and can no longer access A reports unless a separate basis exists. Seeing `organizationId = org-retail-b` in the IdP alone **is not enough** to confirm success.

### Self-check

1. **Can an organization supplied by a user in an account creation request be trusted?** Not by default; verify the source and assignment authority on the trusted server side.
2. **Does sharing an email domain prove belonging to the same organization?** No; domains can be shared, changed, or fail to reflect contracts/tenants.
3. **Can one person belong to two organizations?** Yes, if the model and workflow allow it; each relationship must have its own basis, scope, and term.
4. **Does removing group A guarantee permissions for A are revoked?** Not necessarily; application roles, direct ACLs, inherited groups, or active tokens may persist.
5. **Does assigning organization B automatically grant admin privileges for B?** No; administrative permissions require separate roles, policies, and approvals.

## 16. Design and implementation checklist

| Question | What must be defined |
| --- | --- |
| What does organization mean in the system? | Legal entity, governance domain, org unit, or tenant; concrete security boundaries |
| Where are organization IDs issued and managed? | Stable IDs, authoritative sources, and mappings to target systems |
| Which identity types are assigned? | Employees, partners, customers, workloads; corresponding policies |
| Who is permitted to assign or modify? | HR, sponsors, admins, delegated workflows |
| Is identity trust sufficient? | Person/workload proofing, account linking, and valid state |
| Are multiple organizations supported? | Primary/secondary, tenant context, isolated permissions and terms |
| How do relationships start and end? | Source events, `validFrom`, `validUntil`, timezones, JML |
| Which permissions arise from membership? | RBAC/ABAC, owner approvals, specific resources and actions |
| How is provisioning confirmed? | IdP, SSO claims, SCIM/API, roles/ACLs, application reconciliation |
| What if events are late, duplicated, or out of order? | Idempotency, versioning, snapshot reconciliation, exception handling |
| During Mover/Leaver, how is residual access prevented? | Old/new permission comparison, multi-path revocation, token validity checks |
| Is auditing sufficient? | Who, which org, basis, term, decisions, and execution outcomes |

## 17. Summary

**Organization assignment** in *Identity enrollment* is the step of establishing a **justified relationship between a verified identity and the organization(s) it is authorized to participate in**. To assign accurately, systems must distinguish organizations from legal entities, departments, tenants, and groups; use stable identifiers, authoritative sources, appropriate approvals, and clear effective dates.

Across the **Joiner–Mover–Leaver** lifecycle, this relationship must be created, updated, or terminated in lockstep with job changes. **HRIS/partner sources** supply the basis; **IAM** governs memberships and policies; **IdP, SSO, and SCIM** support authentication and account provisioning; **RBAC/ABAC and target applications** enforce authorization on specific resources. Finally, reconciling effective permissions, governing service accounts, and maintaining audit trails detect and eliminate residual access while preventing cross-organization data leaks.
