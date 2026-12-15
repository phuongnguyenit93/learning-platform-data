# Assigning Managers in Identity Enrollment

When a new employee joins an organization, an Identity and Access Management (IAM) system must not only create an account, but also know **who is accountable for managing that employee's work and confirming their access needs**. In many enterprises, the direct manager is a key link in approving access requests, conducting periodic reviews, or confirming duty changes. If the wrong manager is assigned, access requests can route to the wrong person, sensitive privileges can be approved without proper authority, or an identity transferring departments may retain stale permissions.

**Manager assignment** in **Identity Enrollment** is the process of establishing, verifying, and maintaining the **relationship between an identity and a designated manager or accountable principal**. This relationship is stored using stable identifiers and used across identity governance, provisioning, and **Joiner–Mover–Leaver (JML)** lifecycle workflows.

This lesson focuses on **assigning and managing manager relationships** in an IAM system. It connects **authoritative HR sources, IdP, SSO, SCIM, RBAC/ABAC, service accounts, approval workflows, auditing, and reducing residual access**.

## 1. What is manager assignment?

In an IAM context, a **manager** is typically the direct line manager of a principal within the organizational hierarchy. The system can use this relationship to:

- Know **who confirms the role and job needs** when an identity is enrolled.
- Route **access requests or access renewals** to the right person.
- Select participants for **access reviews / access certification**.
- Identify reporting lines when an employee **changes teams, switches roles, or leaves**.
- Find whom to notify when an account or permission **is no longer appropriate**.
- Support org charts, management-chain lookups, and related HR workflows.

A simple relationship can be represented as:

```text
employee-105  --reportsTo-->  employee-019
      │                          │
   Employee                Direct manager
```

In this example, `employee-019` is the **manager's identifier**, not the manager's display name or email address.

**Note:** Appearing in the `managerId` field does not automatically grant the manager every permission over the employee's accounts, data, or systems. Approval or administrative rights must be granted by **separate authorization policies** and checked at operation time.

### 1.1. The manager relationship is a referential attribute

Attributes such as `department` or `jobTitle` hold codes or descriptive strings. By contrast, `managerId` is an attribute that **references another identity**.

This introduces additional requirements:

1. The manager identity must exist or be resolved via a valid workflow.
2. Reference keys must be **stable and clearly namespaced**.
3. The system must know the **authoritative source** and when the relationship takes effect.
4. Relationships must not form policy-violating cycles, such as A managing B while B manages A in a direct reporting tree.
5. When a manager changes positions or leaves, dependent relationships must be re-evaluated.

### 1.2. Distinguishing manager from other accountability roles

| Concept | Typical duties | Always the same as direct manager? |
|---|---|---|
| **Line manager** | Manages work, personnel, and confirms needs per org structure. | This is typically the value of `managerId`. |
| **Access approver** | Approves a specific access type per policy and delegated scope. | No. Sensitive access may require data owners or security. |
| **Resource owner** | Accountable for the accessed system or dataset. | No. Application owners may sit in another unit. |
| **Identity sponsor** | Sponsors contractors, partners, or external guests. | Not necessarily an HR reporting relationship. |
| **Service account owner** | Accountable for workload/application identities and credential lifecycles. | Usually a technical team, not a line manager. |
| **Delegate approver** | Handles requests on behalf of an approver within delegated scope and timeframe. | A separate delegation relationship. |
| **Administrator** | Holds administrative privileges over accounts, systems, or policies. | A manager is not an Administrator by default. |

Use clear data naming: `lineManagerId`, `sponsorId`, `resourceOwnerId`, `approverId`, or `ownerTeamId` have distinct meanings. Avoid collapsing all of them into one `manager` field when the business has multiple accountability types.

## 2. Why manager assignment matters in the IAM lifecycle

Manager assignment looks like a simple HR profile update, yet it directly affects authorization and security controls.

### 2.1. Joiner: the right person confirms the right access

A new hire needs departmental applications to work. If the manager is pulled from an accurate, up-to-date HR source, requests route to someone authorized to confirm duties.

If manager data is wrong:

- Access requests may be sent to someone unfamiliar with the employee.
- Required permissions are not approved on time.
- Special privileges may be approved without proper evaluation.
- Onboarding records may lack an accountable owner when exceptions arise.

### 2.2. Mover: manager changes often signal access context changes

When an employee transfers teams, the new manager can confirm current access needs. However, a manager change **does not automatically mean all roles must change**; policies must consider department, job title, duties, projects, data scope, and exceptions.

A common mistake is updating `managerId` without reviewing permissions previously approved by the former manager. Some permissions may need immediate revocation; others remain during a controlled handover window.

### 2.3. Leaver: reducing residual access

When an employee leaves, the system must revoke access at the effective time from the authoritative source. The manager may receive notifications, assist with resource handover, and confirm exceptions. However, the Leaver workflow **must not depend entirely** on a manager clicking an approval button before blocking access, especially for urgent terminations.

When a manager departs, IAM must inspect **all employees, contractors, or technical accounts pointing to them** so requests do not stall with an inactive user.

## 3. Data needed when assigning a manager

A manager relationship may include the following fields:

| Field | Meaning | Governance requirement |
|---|---|---|
| `subjectId` | Identity being assigned a manager. | Stable internal key. |
| `managerId` | Direct manager's identity. | Stable reference key existing in a valid domain. |
| `relationshipType` | Relationship type: direct, sponsorship, project management… | Clearly defined; prevents privilege confusion. |
| `sourceSystem` | Authoritative system issuing the relationship. | E.g., HRIS, approved contract system. |
| `sourceRecordId` | Source record link ID. | Supports reconciliation and remediation. |
| `effectiveFrom` | Timestamp when the relationship takes effect. | Handles scheduled manager transfers. |
| `effectiveTo` | Timestamp when the relationship ends, if any. | Supports role changes and history retention. |
| `observedAt` | Timestamp when IAM ingested or recorded it. | Distinguishes ingestion time from business effective time. |
| `verificationStatus` | Source/relationship verification state. | Never treat self-asserted data as approved. |
| `changeEventId` | Change event ID. | Prevents duplicate processing and supports auditing. |

**Not every system needs to store all fields in this table within a single record.** This is a conceptual design structure, not a mandatory standard schema.

### 3.1. Use stable identifiers instead of emails and names

Manager names can collide; emails can change during domain migrations or renames, and are sometimes reused. If a departed account's email is reassigned to someone else, email-based manager assignment can point to the wrong person.

Conceptually sound example:

```json
{
  "subjectId": "person-105",
  "managerId": "person-019",
  "sourceSystem": "workforce-directory",
  "sourceRecordId": "employment-105",
  "effectiveFrom": "2026-12-01T08:00:00+07:00",
  "relationshipType": "LINE_MANAGER"
}
```

These IDs are fictional. In real deployments, define the **namespace** for each ID. If HRIS uses `019` and the IdP also has `019`, the system must not assume both refer to the same individual. A mapping table or unified identity key is required.

### 3.2. Manager values can vary over time

Manager assignments can be entered prior to an employee's start date; manager transfers can be scheduled for the future; change events can arrive late. Distinguish carefully between:

- **Effective time:** when the relationship becomes business-valid.
- **Observed/received time:** when IAM receives the data.
- **Processing time:** when the system processes or synchronizes it.
- **Review time:** when an authorized reviewer verifies whether the relationship remains valid.

For example, HRIS announces on Nov 25 that an employee moves to a new manager on Dec 1. The new manager should not be allowed to approve full permissions before the effective date merely because the notice arrived early, unless a pre-approval workflow is explicitly defined.

## 4. Authoritative sources and manager verification steps

Manager information can come from several sources:

- **HR system (HRIS):** direct line-management relationships for employees.
- **Contractor management system:** sponsors or personnel overseeing contractors.
- **Project system:** project managers or project-scoped approvers.
- **Service catalog:** owner teams or principals accountable for service accounts.
- **Onboarding forms:** assignment requests that are verified and approved before application.

Authoritative sources must be designated **per relationship type**, not merely by field name `manager`. For instance, HRIS may be authoritative for line managers while not governing who approves production application access, which is controlled by resource owners.

### 4.1. Do not trust self-asserted values to alter approval routing

Suppose a registration form lets users type in a manager's email and routes all access requests to that address. Without verification, a user could enter an account they control or a colluding person, creating an unauthorized approval path.

A safer workflow:

1. Obtain the manager value from an authoritative source or a controlled change request.
2. Verify the manager is a valid, active identity within an appropriate management scope.
3. For critical changes, require confirmation from an independent authority.
4. Mark verification status before using the relationship to route sensitive approvals.
5. Record source, event, and effective time.

### 4.2. Validating the manager before accepting the relationship

| Check | Problem prevented |
|---|---|
| Manager exists in a trusted registry. | Assigning to a non-existent ID. |
| Manager has a valid status. | Routing requests to a terminated or locked account. |
| Manager is an allowed subject type. | Accidentally assigning a service account as an HR manager. |
| Relationship falls within verified org/scope. | Assigning across unauthorized units. |
| Not managing oneself if policy forbids it. | Self-approval and loops. |
| No invalid management cycles. | Broken manager-chain lookups, infinite approval loops. |
| Effective date does not conflict with newer events. | Overwriting current relationships with stale events. |
| Handling defined when manager is not yet created. | Onboarding stalls or assigns bogus placeholders. |

Rules depend on the enterprise model. For instance, top executives may have no direct manager; `managerId=null` can be a valid state by rule rather than creating a dummy account to pass validation.

## 5. Manager assignment workflow in Identity Enrollment

A basic flow for a new hire may proceed as follows.

### Step 1 — Receive Joiner details

The HR source sends the hire record, employee ID, start time, department, and expected manager ID. Events must carry source identifiers and effective metadata for safe replay.

### Step 2 — Verify the principal's identity

IAM validates the hire record, checks for duplicates, and creates or links the employee's identity. If the source has not met required assurance, status may stay pending. Having a manager supplied **does not replace** identity proofing.

### Step 3 — Resolve the manager's identity

The system maps the HRIS manager ID to the canonical `subjectId` in the identity registry. If the manager lacks an IdP account yet has a trusted HR record, the relationship may need to remain pending until linking finishes; never automatically pick the closest-matching name.

### Step 4 — Validate relationship policies

Check manager status, organizational structure, effective time, and policy conditions. Check for self-references, cycles, and any change-approval requirements.

### Step 5 — Persist the relationship in the identity governance system

Save the `subjectId → managerId` record with source, version, status, and effective time. Separate **desired relationships** from sources from **actual relationships** stored in each application.

### Step 6 — Synchronize to IdP and required systems

The IdP or directory may receive the manager attribute via API, connector, or provisioning workflow. Consuming applications must be registered and receive only necessary fields per granted permissions.

### Step 7 — Trigger appropriate approval flows

If policy requires manager confirmation of access, route to the authorized person while checking permission scope and cases needing resource owner or security approval.

### Step 8 — Readback and audit

Read back the manager value from the registry and critical target systems, compare against target state, record results, and open remediation tasks if sync fails. Once all required conditions hold, update enrollment status.

### 5.1. Flow diagram

```mermaid
flowchart TD
    HR["HRIS: Joiner + manager source ID"] --> V["Verify record and effective date"]
    V --> E["Create or link employee identity"]
    E --> R["Resolve manager ID to canonical identity"]
    R --> C{"Valid relationship?"}
    C -->|"No / unclear"| X["Keep pending, create verification request"]
    X --> R
    C -->|"Yes"| G["Record manager relationship with provenance"]
    G --> P["Sync IdP / Directory / applications"]
    P --> Q{"Reconciled to expected state?"}
    Q -->|"Error"| F["Controlled retry / exception handling"]
    F --> P
    Q -->|"Match"| A["Route approvals per policy"]
    A --> L["Audit and complete enrollment"]
```

"Expected state" must be defined per target system; an API returning success may only mean the command was queued for asynchronous processing.

## 6. Manager assignment in IdP, SSO, and SCIM

### 6.1. IdP and directory store relationships but do not decide all permissions

An **Identity Provider (IdP)** or directory can store management attributes, such as a manager reference. Applications use this data to render org charts or route business workflows.

However:

- Manager info in a profile does not guarantee it has been verified.
- Different IdPs/applications may use different keys requiring accurate mapping.
- Editing the manager field in the IdP does not automatically update the authoritative HR source.
- Read/write access to the manager attribute must be restricted; never let users edit it themselves if it governs sensitive permissions.

### 6.2. SSO passes claims per policy

With **Single Sign-On (SSO)**, applications can receive claims via protocols like SAML or OpenID Connect (OIDC) if the IdP is configured to issue them. Some systems emit manager claims; others do not.

A validly signed IdP claim **does not mean the manager is verified**. The target system must still validate issuer, audience, expiration, and attribute provenance/status. If an application uses manager data for authorization, define how missing or stale claims are handled.

**Do not broadcast emails, phone numbers, or full org charts to every application simply because SSO is enabled.** Release only the information required for approved purposes.

### 6.3. SCIM can carry manager references

**System for Cross-domain Identity Management (SCIM)** standardizes certain operations on User and Group objects between provisioning sources and target systems. In the **SCIM Enterprise User extension**, the `manager` attribute can represent a manager reference; fields such as `value`, `$ref`, and `displayName` carry distinct meanings.

Illustrative example of a User object with the Enterprise extension (other attributes omitted):

```json
{
  "schemas": [
    "urn:ietf:params:scim:schemas:core:2.0:User",
    "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User"
  ],
  "userName": "new.employee@example.invalid",
  "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User": {
    "manager": {
      "value": "scim-user-019",
      "displayName": "Manager Example"
    }
  }
}
```

This is an **illustrative payload**; inspect each SCIM provider/server's specification and actual capabilities before use. Specifically:

- `manager.value` is interpreted as the identity of the **manager object inside that SCIM system**; never assume it matches the HRIS `managerId`.
- The manager may need to be provisioned first before the reference resolves.
- Products may partially support or omit manager synchronization.
- `displayName` is a descriptive label and should not act as an access-control key.
- SCIM only syncs objects; **it does not verify that a manager is authorized to approve requests or revoke active sessions**.

For target systems lacking manager-reference support, IAM may need a custom connector, sync only a suitable scalar value, or omit manager data if unnecessary.

### 6.4. Assigning a manager differs from granting permissions

**RBAC (Role-Based Access Control)** defines permissions by role, whereas **ABAC (Attribute-Based Access Control)** can evaluate attributes and context. Manager is a **relational attribute** that can participate in decisions—for example:

- A unit manager may view access approval statuses of direct reports.
- A manager may be proposed as an approver for standard access without being allowed to self-assign high-level admin rights.
- A project manager may view only requests pertaining to that project.

Separate the `reportsTo` relationship from the `canApproveAccess` permission; resolving a manager is only **one input** to an authorization decision.

## 7. How managers participate in access approval workflows

Not every request needs manager approval, and the manager is not the sole authority.

| Request type | Potential reviewers | Additional controls |
|---|---|---|
| Baseline role-based work access | Automated policy or manager confirmation per workflow. | Cross-check employment state and target role. |
| Sensitive data access | Manager + data/resource owner per policy. | Data scope, purpose, expiration, and audit. |
| Administrator / production access | System owner, security team, or appropriate independent approver. | SoD, PAM/JIT, MFA, session and time limits. |
| Contractor project access | Internal sponsor + project/resource owner. | Contract end date, scope, and owner. |
| Workload/service account access | Service owner + resource owner or security team. | Workload attestation, secret/token lifecycle. |
| Temporary access renewal | Authorized approver at renewal time. | Re-verify need and actual usage. |

### 7.1. Approval policies based on manager relationships

Suppose an employee in Finance needs to view internal reports. Policy may require:

1. Identity is active and belongs to Finance per an authoritative source.
2. Request states a clear purpose and valid resource.
3. Approver is the current manager **or a valid delegate**.
4. Approver is not the requester when SoD prohibits self-approval.
5. If sensitivity exceeds a threshold, additional resource owner approval is required.
6. Every approval binds to specific permissions, scope, timestamp, and policy.

Conceptual logic pattern:

```text
canApprove(request, approver) =
    request.isPending
    AND approver.isActive
    AND approver.hasApprovalAuthorityFor(request.resource, request.action)
    AND (
         approver.id == currentManager(request.subjectId)
         OR validDelegationExists(approver, request)
    )
    AND NOT violatesSeparationOfDuties(approver, request)
```

**This is pseudocode**, not a policy expression to copy directly into an IAM product. Additional conditions may include sensitivity tier, effective time, trusted source, resource owner, and session validity.

### 7.2. Preventing self-approval and approval loops

Common mistakes:

- Employees allowed to change `managerId` to themselves.
- Team managers able to approve special privileges for themselves without extra controls.
- Manager-chain traversal hitting an A → B → A cycle.
- Requests routed to a departed manager with no fallback.
- Permissions approved last month still being granted after the employee's manager and duties changed.

Verify **approval authority at decision time**, not solely at request creation. For long-pending requests, re-verify the current manager, requester status, and active policy before granting access.

### 7.3. Delegation when a manager is absent

A manager may be on leave or unavailable. Organizations can provide **approval delegation** to another person with:

- Identities of delegator and delegate.
- Scope of approvable request types/resources.
- Start and end timestamps.
- SoD constraints; sensitive permissions may forbid or restrict delegation.
- Audit logs showing **who actually approved** and on what delegation basis.

Do not overwrite `managerId` just to cover leave when the HR reporting line has not changed. Management relationships and approval delegation are two distinct datasets.

## 8. Manager assignment across the Joiner–Mover–Leaver lifecycle

### 8.1. Joiner: accurate relationship from onboarding

Recommended sequence:

1. Verify employee/contractor from authoritative source.
2. Resolve manager or sponsor identity.
3. Validate relationship eligibility, effective dates, and relationship type.
4. Establish relationship in the identity registry.
5. Sync to consuming systems.
6. Route access approvals per policy; never grant overly broad permissions from self-declared managers.
7. Read back status and persist evidence.

If the manager is not yet in the IdP due to sync lag, the identity may temporarily hold an internal state like `PENDING_MANAGER_RESOLUTION`. Grant only permissions permitted independently of manager verification; sensitive permissions may have to wait.

### 8.2. Mover: changing managers alongside role changes

For example, Lan moves from Support to Finance on Dec 1:

| Field | Before transfer | After transfer |
|---|---|---|
| `subjectId` | `person-lan` | `person-lan` |
| `department` | `support` | `finance` |
| `managerId` | `person-manager-A` | `person-manager-B` |
| Business role | `support-agent` | `finance-analyst` |
| Target access | View support tickets | View permitted financial reports |

During Mover, the system should:

- Ingest the HRIS change at the exact effective time.
- Update the manager relationship while processing role and department attributes.
- Recompute target access and grant new permissions per policy.
- **Revoke obsolete permissions**, including permissions previously approved by manager A.
- Review pending requests: re-route to the current approver or handle per business rules.
- Ensure handover exceptions have an owner, scope, and expiration date.
- Reconcile effective permissions across applications.

Changing managers **does not automatically cancel every permission approved by the old manager**. Revocation must be driven by **duties, attributes, timing, and current policy**, avoiding unnecessary disruption.

### 8.3. Leaver: when an employee or manager leaves

**When an employee leaves the organization:**

- Block access at the effective time from the authoritative source.
- Revoke associated roles, groups, accounts, sessions, and credentials.
- Notify the manager or handover owner per policy.
- Record execution evidence and resolve resources owned by the departing employee.
- Retain or close the manager relationship in historical records per policy; historical data **must never continue granting access**.

**When a manager leaves the organization:**

- Revoke the manager's personal access and approval rights.
- Locate identities pointing to that person in management relationships.
- Obtain replacement managers from the authoritative source, or queue for resolution.
- Re-route or re-evaluate pending approvals per policy; never randomly assign approval authority.
- Verify target systems updated and no longer route requests to inactive accounts.

### 8.4. Temporary manager status changes

A manager may take extended leave, have their account temporarily locked, or face incident-related restrictions. The HR relationship may still be accurate, yet **approval eligibility** must depend on account status, valid delegation, and security policies. Never delete relationship history just because a manager is temporarily unavailable.

## 9. Special scenarios: contractors, partners, and service accounts

### 9.1. Contractors and partners

Contractors generally need an **internal sponsor** accountable for access purpose and expiration; the sponsor is not necessarily their contractual line manager.

Example:

```yaml
identityId: contractor-246
identityType: EXTERNAL_CONTRACTOR
sponsorId: person-019
projectId: migration-project
contractEndAt: "2027-02-28"
accessReviewDate: "2027-01-31"
```

This YAML is a data-model example. If an organization reuses the `managerId` field for contractors, it must explicitly mark whether it represents a **sponsor relationship** or another management type so approval flows do not falsely assume the sponsor holds full HR line-manager authority.

When a sponsor leaves, the system must assign a new sponsor through an authoritative process or restrict contractor access until resolved per risk policy.

### 9.2. Service accounts and machine identities

A service such as `inventory-sync` has no HR line manager. It needs an **owner team**, technical contact, linked application, purpose, and credential lifecycle.

| Governance field | Example | Reason |
|---|---|---|
| `workloadId` | `inventory-sync-prod` | Identifies the authorized running workload. |
| `ownerTeamId` | `platform-inventory` | Ensures an accountable operations team. |
| `technicalContactId` | `person-081` | Contact point for incidents/reconciliation. |
| `resourceOwnerId` | `team-data-services` | Authority to approve accessed resources. |
| `reviewAfter` | `2027-02-01` | Periodic review of permissions and credentials. |

Avoid arbitrarily plugging an individual into a service account's `managerId` and treating that as complete governance. When an owning employee leaves, a valid service can keep operating if ownership and permissions are properly handed over.

## 10. Data design and referential error checks

### 10.1. Relationships can be managed as dedicated records

In systems requiring history, manager relationships can be standalone objects:

```json
{
  "relationshipId": "rel-811",
  "subjectId": "person-105",
  "relatedSubjectId": "person-019",
  "relationshipType": "LINE_MANAGER",
  "sourceSystem": "workforce-directory",
  "sourceEventId": "hr-change-811",
  "effectiveFrom": "2026-12-01T08:00:00+07:00",
  "effectiveTo": null,
  "status": "VERIFIED"
}
```

This is a self-contained illustrative schema; storing a simple attribute on a User table or maintaining a separate relationship table can both be reasonable depending on requirements. For each `subjectId`, specify whether **one or multiple concurrent managers** are allowed. If multiple accountability types coexist, store them separately by `relationshipType` with clear rules.

### 10.2. Detecting management cycles

Suppose we have:

```text
A → B
B → C
C → A
```

If the arrow means "is managed by," this chain forms an invalid cycle in a tree-structured direct-reporting model. It can trigger infinite loops when applications traverse upward for approvals or reporting.

To prevent errors when accepting `A → B`:

1. Verify `A != B`.
2. Traverse the current manager chain upward from B.
3. If A is encountered, reject or route per workflow.
4. Bound traversal depth to avoid infinite loops on corrupt data.
5. Log policy violation conditions.

For **matrix management** or parallel project-management roles, do not rigidly impose tree rules across every relationship type. Cycle checks must match the exact **relationship type and use case**.

### 10.3. Manager not yet provisioned

During bulk onboarding, a manager's record may arrive after an employee's record. This is a synchronization-ordering issue and must not be solved by assigning an unauthorized "default manager."

Options include:

- Resolving manager identities via the source-backed registry prior to application provisioning.
- Queuing manager-sync tasks and retrying once the manager appears.
- Allowing applications to hold a `PENDING` state where supported.
- Setting SLAs and alerts for unresolved relationships.
- Restricting sensitive access approvals while the manager remains unverified, per policy.

### 10.4. Idempotency and out-of-order events

An HRIS event may be delivered twice or arrive out of order. If a system uses "last received wins," stale events can overwrite the new manager.

Use:

- Unique event IDs for deduplication.
- Effective timestamps/versions from the authoritative source.
- Current source-state comparisons before updating.
- Rules for discarding stale events.
- Post-write readback.
- Bounded retries and exception queues.

For example, a delayed Mover message arriving after a Leaver event **must never reactivate an account** merely because it contains a valid manager.

## 11. Concrete workflow example with approvals and reconciliation

Suppose employee Minh joins the engineering team. HRIS provides `subjectId=person-105`, `managerId=person-019`, and role `developer`. Minh needs repository read access and temporary staging access.

```mermaid
sequenceDiagram
    participant HR as HRIS
    participant IAM as IAM Workflow
    participant IDP as IdP
    participant M as Manager / Approver
    participant APP as Application
    participant LOG as Audit

    HR->>IAM: Joiner(subjectId, managerRef, role, effectiveAt)
    IAM->>IAM: Verify identity and resolve manager
    IAM->>IDP: Create account + update manager reference
    IDP-->>IAM: Sync status
    IAM->>APP: Grant baseline access per policy
    APP-->>IAM: Current baseline access
    IAM->>M: Request time-bounded staging access
    M-->>IAM: Valid approval decision
    IAM->>IAM: Validate scope, SoD, expiration
    IAM->>APP: Grant restricted staging access
    APP-->>IAM: Readback
    IAM->>LOG: Record source, approval, and outcome
```

Here, the manager can be routed to confirm **need**. Yet staging access still passes policy checks; some systems may also require resource owner or security approval. Managers cannot automatically bypass those rules.

### 11.1. Mover after three months

Minh transfers to the Data team under new manager `person-044`. IAM receives the effective-dated HR event:

- Update the current manager at the exact effective time.
- Review pending approvals routed to the former manager.
- Compute new permissions based on Data duties.
- Revoke old staging access if no longer needed.
- If special access remains active for handover, require owner/approval and an expiration date.
- Read back manager relationships and actual permissions in the IdP/applications.

If only the manager reference is edited while retaining all old repository and staging privileges, the system has missed **reducing residual access**.

### 11.2. Leaver of the new manager

Later, `person-044` leaves the organization. The Leaver workflow locks the manager's access while HRIS supplies a replacement manager or triggers assignment resolution. Pending approvals must re-route per active rules with audit trails, never leaving a disabled account as a valid approver.

## 12. Auditing and governing manager changes

Manager data can influence **authorization decisions**, so it must be protected almost as strictly as other critical IAM attributes.

### 12.1. What should audit records contain?

| Data group | Example | Purpose |
|---|---|---|
| Target of change | `subjectId` and relationship type. | Identifies who is affected. |
| Before/after values | `oldManagerId` → `newManagerId`. | Traces changes. |
| Source and actor | HRIS event / exception approver. | Establishes authority. |
| Timestamps | Received, effective, applied. | Explains latency and ordering. |
| Validation decision | PASS/REJECTED/PENDING and reason. | Explains why the change was valid. |
| Target systems | IdP, applications, approval workflows. | Tracks where synchronization is needed. |
| Readback result | Match/mismatch, verification timestamp. | Proves actual state. |
| Related requests | Access request, review, delegation. | Checks impact on permissions. |

Do not log passwords, access tokens, or sensitive HR secrets merely to prove a manager changed. Restrict read access to audit logs since org-chart relationships can also be sensitive internal information.

### 12.2. Operational metrics

- **Manager resolution rate:** proportion of records needing a manager successfully mapped to valid identities.
- **Stale manager references:** relationships pointing to inactive managers or out of sync with the source.
- **Approval routing error rate:** requests sent to the wrong person or lacking a valid approver.
- **Manager update latency:** delay from effective time until consuming systems reflect the update.
- **Unresolved ownership cases:** contractors/technical identities missing a policy-compliant sponsor or owner.
- **Access recertification backlog:** access reviews lacking an accountable reviewer or past due.
- **Post-Mover entitlement drift:** old permissions still active after a Mover past any approved handover period.

A high manager-sync success rate **does not prove all access permissions are correct**. Combine it with metrics on target permissions, actual permissions, and revocation latency.

## 13. Common mistakes

| Mistake | Risk | Remediation |
|---|---|---|
| Assigning managers solely by display name or email. | Misassignment on name collisions, address changes, or email reuse. | Use stable ID keys and explicit namespace mappings. |
| Letting employees enter their own manager for sensitive approvals. | May pick an unauthorized approver. | Source from authoritative systems; verify and enforce approver permissions. |
| Granting managers default Administrator rights. | Violates least privilege. | Separate reporting relationships from admin roles. |
| Making the manager the sole approver for all access. | Bypasses resource owners or SoD. | Route by permission type, sensitivity, and authority. |
| Not handling departing managers. | Approvals stall; invalid owners remain. | Reassign from authoritative source; use controlled delegation/fallbacks. |
| Manager changes without reviewing old permissions. | Residual access after Mover. | Recompute desired access and reconcile actual state. |
| Overwriting current state with late events. | Workflows use expired manager info. | Versioning, effective dating, and latest-source checks. |
| Not checking management cycles. | Approval and chain lookups loop indefinitely. | Check self-references/cycles per relationship type. |
| Waiting for manager approval to lock urgent Leavers. | Departed accounts retain access. | Block access on schedule per source and emergency procedures. |
| Trusting API success as full sync completion. | Target apps retain old manager or permissions. | Readback, reconciliation, retries, and exception handling. |
| Assigning HR managers to every service account. | Unclear workload accountability. | Use owner teams, resource owners, and service catalogs. |
| Mixing managers with leave delegates. | Corrupts org charts and relationship history. | Manage delegation separately with scope and expiration. |

## 14. Case studies

### Scenario A — Manager in a registration form

An application lets new hires enter a manager's email. Any financial data read access is granted if that email replies "Approve."

**Question:** What is missing in this identity enrollment workflow?

**Hint:** Missing manager verification from an authoritative source, approver eligibility checks per resource, relationship integrity, and sensitive-access controls. Email confirmation alone does not prove authority.

### Scenario B — Manager transfers teams

An employee transfers from Support to Finance and gets a new manager, yet the system updates only the profile. The employee still holds permissions to manage old Support tickets.

**Question:** Is manager assignment complete? Which IAM lifecycle steps remain?

**Hint:** The manager reference may be recorded accurately, yet **Mover is incomplete** because old permissions were neither evaluated nor revoked. Reconcile roles, groups, accounts, and actual permissions.

### Scenario C — Manager leaves the organization

A manager has left, yet 18 access requests sit pending approval in the workflow system. Employees cannot proceed with their work.

**Question:** Should all requests automatically go to the nearest person in the same department?

**Hint:** Never guess an approver. Obtain the replacement manager/sponsor from the authoritative source or an authorized delegation/fallback mechanism, check request status, and log audit records.

### Scenario D — SCIM reference mismatch

HRIS records manager ID `EMP-019`, while the target app's SCIM assigns manager ID `scim-user-77`. Sync fails when sending `EMP-019` directly.

**Question:** What needs fixing?

**Hint:** Resolve the mapping from HRIS identifier → internal identity → target SCIM object ID; verify the manager already exists in the target system. Never patch around it using display names.

## 15. Manager assignment implementation checklist

Before releasing the workflow to production, verify:

1. Are **manager relationship types** and intended uses clearly defined?
2. Are authoritative sources designated properly for employees, contractors, and workloads?
3. Are `subjectId` and `managerId` stable, namespace-safe, and mappable?
4. Do checks verify the manager exists, is active, and is eligible per policy?
5. Are unprovisioned managers, missing records, or conflicts handled without fake placeholder data?
6. Are self-references and management cycles detected?
7. Are effective times, sources, events, and verification statuses persisted?
8. Are manager relationships separated from Administrator roles, resource owners, and delegate approvers?
9. Do approval workflows verify **authority, SoD, scope, expiration, and current status**?
10. Do Movers update both managers and desired access while revoking obsolete access?
11. Does manager offboarding handle direct reports and pending requests?
12. Do contractors and service accounts have proper sponsor/owner types?
13. Are SCIM/IdP and applications mapped accurately by ID, schema, and capability?
14. Are **readback, reconciliation, retries, and auditing** enforced after changes?
15. Is manager data minimized in SSO claims and excluded from applications that do not need it?

## Conclusion

**Manager assignment in Identity Enrollment** establishes and maintains a **verifiable relationship between an identity and an accountable manager or sponsor**, grounded in authoritative data sources, stable IDs, and clear effective timing. This relationship supports approval routing, access reviews, and **Joiner–Mover–Leaver** governance, yet **never automatically grants Administrator rights or guarantees access correctness**.

To enforce it safely, IAM must separate **line manager, sponsor, resource owner, approver, and service owner**; validate relationships and approval authority; synchronize to **IdP/SCIM/applications** per actual schemas; share attributes via **SSO** only when needed; compute target access via **RBAC/ABAC**; and perform **reconciliation and auditing** after every change. Whenever employees or managers change duties or leave, relationships must update alongside provisioning and revocation workflows to minimize **residual access**.
