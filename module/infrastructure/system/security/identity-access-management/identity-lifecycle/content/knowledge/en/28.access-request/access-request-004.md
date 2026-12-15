# Role Selection in Access Requests: Granting the Right Access, Scope, and Duration

## 1. Why Is Role Selection Important?

In **Identity and Access Management (IAM)**, an **Access request** is the process by which a person or authorized entity requests granting, modifying, or extending access to applications and resources. The **role selection** step translates business needs into one or more **roles with well-defined permissions** for the organization to inspect, approve, and provision.

For example, employee Mai needs to **view revenue reports for Project Atlas**. The system offers three roles:

| Role | Primary Permissions | Suitable for Mai's Need? |
| --- | --- | --- |
| **Atlas Report Viewer** | Read Atlas reports | **Suitable**, if Mai holds a valid work relationship with Atlas |
| **Atlas Report Editor** | Read and edit Atlas reports | Too broad if Mai only needs to view |
| **Atlas Report Administrator** | Administer access, change configuration, manage data | Inappropriate without administrative duties |

If Mai picks **Administrator** merely to avoid lacking permissions, the system can introduce **overprivilege**, increasing accidental damage or account abuse risks. Conversely, if the application only offers an overly restrictive role that prevents Mai from doing her job, role selection must highlight the **permission gap** rather than automatically defaulting to the highest role.

A proper request must fully answer **who needs what permission, for what purpose, on which resource, within which organization, from when until when, and who is authorized to approve**.

Within the **Joiner–Mover–Leaver (JML)** identity lifecycle module, role selection ties into HR source verification, account creation, role-based provisioning, reconciliation upon job transfer, and revocation when employment ends. **HRIS, IdP, SSO, SCIM, RBAC/ABAC, target apps, and auditing** must coordinate to prevent residual access.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **business roles**, **technical roles**, **entitlements**, and policy attributes.
2. Locate suitable roles from a **role catalog** based on task, subject, and resource scope.
3. Check **eligibility, least privilege, separation of duties (SoD), duration, and risk level** prior to submitting requests.
4. Understand how role selections are approved, provisioned, and verified for effective access.
5. Handle requests for new hires, transferring employees, contractors, and workloads.
6. Distinguish **requested, approved, provisioned, and effective access verified** states.

## 2. Where Does Role Selection Sit in an Access Request?

Typical flow:

~~~mermaid
flowchart TD
    A["Business need or JML event"] --> B["Verify subject and valid relationship"]
    B --> C["Select application, tenant, resource"]
    C --> D["Browse role catalog and choose minimal role"]
    D --> E["Specify justification, duration, and scope"]
    E --> F["Check eligibility, SoD, role hierarchy, and risk"]
    F --> G{"Allowed to submit request?"}
    G -->|"No"| X["Explain denial or adjust need"]
    G -->|"Yes"| H["Approval per owner and policy"]
    H --> I{"Approved?"}
    I -->|"No"| X
    I -->|"Yes"| J["IdP/SCIM/API or JIT/PAM provisioning"]
    J --> K["Read back permissions on target application"]
    K --> L{"Effective access accurate?"}
    L -->|"Yes"| M["Audit and close request"]
    L -->|"No/Unknown"| N["Exception, owner, and remediation"]
    N --> K
~~~

**Selecting a role is not the act of granting access.** A user can select a role on a form, yet access only takes effect after **policy and proper approval**, target system provisioning, and accurate application enforcement.

Distinguish four outcomes:

| Status | Meaning | What Has Not Yet Been Proven? |
| --- | --- | --- |
| **REQUESTED** | User has proposed the role | Not yet approved |
| **APPROVED** | Authorized party approved the role and scope | Target app may not have applied it |
| **PROVISIONED** | Connector reported role/group assignment succeeded | Actual access may still be inaccurate |
| **VERIFIED_EFFECTIVE** | Target readback and access tests meet criteria | Only verified within tested scope and time |

Operationally, failure states such as **REJECTED, EXPIRED, PARTIAL, BLOCKED, UNVERIFIED** must remain distinct; never turn timeouts into successes.

## 3. How Do Roles, Entitlements, Groups, and Attributes Differ?

| Concept | Meaning | Example | Role in Access Selection |
| --- | --- | --- | --- |
| **Business role** | Understandable business responsibility | Financial Analyst | Describes what the user does |
| **Technical/application role** | Technical role defined by the application | `ReportReader` | Translates need into system-supported permissions |
| **Entitlement** | Specific permission on a system/resource | `READ` Atlas reports | Outcome to be verified |
| **Group** | Set of members mapped to permissions | `atlas-analysts` | Implementation mechanism, not always 1:1 with roles |
| **Subject attribute** | Attribute of the subject | `departmentId`, `employmentStatus` | Condition for ABAC evaluation |
| **Resource attribute** | Attribute of the resource | `ownerOrgId`, `projectId` | Bounds accessible resources |
| **OAuth scope** | Capability granted to a client/token for an API | `reports:read` | Token constraint, does not replace object permissions |
| **Policy** | Contextual Permit/Deny rule | Analyst may only read assigned project reports | Determines effective access |

An employee holding the **Data Analyst** business role is not automatically granted the **Cloud Administrator** technical role just because "analyst" appears on a form. Mappings between business roles and entitlements must be **approved by owners, documented, and version-controlled**.

**Groups and roles are not 1:1 in every application.** One SCIM group may map to multiple roles, one role may inherit another, or an app may use direct ACLs instead of groups. When selecting a role, examine **the permissions actually unlocked**, not just the display name.

## 4. What Should a Useful Role Catalog Contain?

A **role catalog** is a searchable directory of roles permitted for request by the organization. Each role record should clearly convey its full impact to both requester and approver.

| Catalog Attribute | Why Needed? | Example |
| --- | --- | --- |
| Stable **roleId** | Avoids confusion when display names change | `reports.viewer.v2` |
| **displayName** | Helps users recognize the role | Atlas Report Viewer |
| **businessDescription** | States appropriate duties | Read reports of assigned projects |
| **targetSystem** | Identifies the target application | Reports SaaS |
| **resource/tenant scope** | Bounds organization, project, environment | `org-a / atlas` |
| **allowedActions** | Shows actual permissions | `READ_REPORT` |
| **riskTier / classification** | Routes controls | `LOW`, `MODERATE`, `HIGH`, `PRIVILEGED` |
| **eligibleSubjects** | Who may request | ACTIVE employee, sponsored contractor |
| **roleOwner** | Accountable for role definition | Reports Product Owner |
| **approvalPolicy** | Who approves and under what conditions | Manager + Resource Owner |
| **SoD conflicts** | Detects incompatible permissions | Requester cannot self-approve |
| **maxDuration/defaultDuration** | Prevents indefinite grants beyond need | 30 days for temporary access |
| **provisioningMapping** | What group/permission the role maps to | SCIM Group `atlas-readers` |
| **status/version** | Retires old or unpublished roles | `ACTIVE`, `v2` |
| **reviewCadence** | Basis for access recertification | Based on risk tier |

The role catalog should be **governed by resource owners or IGA**, rather than letting anyone define arbitrary roles. Retired roles must be marked **deprecated**, restricted from new requests, and given a migration plan instead of being renamed and losing history.

### Warning on Ambiguous Role Names

Labels like **Power User**, **Owner**, **Full Access**, **Admin**, or **Member** mean different things across SaaS apps. The catalog must list actual capabilities and scopes. Never assume **Member** in App A equals **Member** in App B without a verified mapping.

## 5. Start From the Task, Not the Role Name

Requesters usually know their **work goal** better than permission names. Good forms guide users by need:

1. What do you need to do: view, create, edit, export, approve, or administer access?
2. Which application, project, and organization are you working in?
3. From what date and for how long do you need access?
4. Is this an ongoing duty, a short-term project, or incident handling?
5. Which existing permissions already satisfy part of the need?
6. Does the action touch sensitive data, change configurations, or grant access to others?

Examples:

| Task | Minimal Action | Role to Consider |
| --- | --- | --- |
| View Atlas dashboard | `READ` | Atlas Viewer |
| Prepare Atlas project data | `READ`, scoped `EDIT` | Atlas Editor if owner approves |
| Periodic sensitive report export | `EXPORT` with approval/expiry | Bounded Exporter |
| Approve payments | `APPROVE` per amount/legal entity | Payment Approver with SoD |
| Handle production incident | Narrow operational actions | JIT Operator instead of standing Admin |
| Create accounts for others | `CREATE_USER` within admin scope | IAM Provisioner, not default SystemAdmin |

**Users must not pick a higher role merely out of fear of lacking permissions.** If the catalog lacks a role meeting minimal needs, submit a role design request or controlled exception rather than defaulting to maximum privilege.

## 6. Identify the Exact Subject Before Allowing Role Selection

In an access request, distinguish:

| Entity | Question |
| --- | --- |
| **Requester** | Who creates the request? |
| **Beneficiary/target subject** | Which person or workload receives the access? |
| **Manager/sponsor** | Who is accountable for the subject's business need? |
| **Resource owner** | Who holds authority over the data or application? |
| **Approver** | Who is authorized to approve per policy? |
| **Provisioning actor** | Which automation/staff executes the change? |

The requester **may not be the beneficiary**. For instance, a manager requests roles for a new hire, a sponsor requests access for a contractor, or DevOps requests roles for a workload. Never default the requester's identity as beneficiary if the request targets someone else.

**Identity correlation** must use trusted IDs: `personId`, `workerId`, `employmentId`, IAM `identityId`, IdP `issuer + subject`, and target account ID. Never merge people by email, name, or phone number alone, as those values can change or be recycled.

If information is uncertain or multiple candidate accounts exist, route to **NEEDS_IDENTITY_VERIFICATION** instead of provisioning to a guessed account.

## 7. Eligibility: Who Qualifies to Request Which Role?

**Eligibility** governs the conditions before a role is displayed, selectable, or submitted for review. Relevant attributes may include:

- **identityType:** employee, contractor, partner, temporary worker, or workload.
- **employmentStatus:** `ACTIVE`, `PENDING`, `SUSPENDED`, `TERMINATED` from an authoritative source.
- **organizationMemberships:** which legal entity or tenant.
- **jobCode/department/projectAssignment:** whether duties align.
- **employmentStart/end:** window during which the role can be effective.
- **training/certification:** whether mandatory business or compliance training is satisfied per policy.
- **privilegedEligibility:** whether permitted to request admin roles or enter PAM workflows.
- **resource sensitivity:** whether requested data demands higher-tier approval.

These conditions require an **authoritative source**. HRIS or sponsors typically confirm employment; project registries confirm assignments; IGA/owners confirm entitlements; IdP verifies session/assurance; resource owners verify data.

**Hiding a role in the UI is not a sufficient security control.** The backend must still enforce eligibility, requester authorization, and approval authority upon receiving API calls. Users can craft requests submitting hidden `roleId` values.

### Eligibility Example

~~~text
Role: atlas-report-editor
Eligible IF:
    beneficiary.identityType IN [EMPLOYEE, APPROVED_CONTRACTOR]
    AND exists active relation for organization org-a
    AND Atlas IN approvedProjects of that relation
    AND request.resourceScope == org-a/Atlas
    AND requestedDuration <= allowedDurationForRole
    AND requiredTrainingSatisfied
    AND noHardDenyCondition
~~~

This is **policy pseudocode**, not runnable syntax for a specific product. Being eligible **does not grant access automatically**; it simply establishes standing to enter the appropriate approval workflow.

## 8. Selecting Roles by Organization and Resource Scope

A role must usually be interpreted alongside its **scope**:

~~~text
roleId        = ReportReader
targetSystem  = ReportsSaaS
organization  = org-a
project       = atlas
resource      = report-collection
actions       = [READ]
effectiveFrom = 2026-12-01T09:00:00+07:00
effectiveTo   = 2026-12-31T18:00:00+07:00
~~~

Writing only **ReportReader** without tenant/project may cause the role to be applied organization-wide. Conversely, a "Viewer" role may only apply to a specific workspace.

### Anti-Tenant-Confusion Rules

| Condition | Check |
| --- | --- |
| Beneficiary belongs to multiple organizations | Request must specify which relationship backs the access |
| Role valid only for project Atlas | Must not be used for Nova without separate approval |
| User holds Admin in `org-a` | Do not infer Admin in `org-b` |
| Resource belongs to `org-b` | Backend must check ownership, never trusting client-sent `tenantId` |
| Role must span multiple tenants | Evaluate per tenant or require explicit cross-tenant approval |

**RBAC/ABAC** policies at the API must validate the exact resource. A token carrying OAuth scope **reports:read** does not grant permission to read reports of another organization.

## 9. Applying Least Privilege When Selecting Roles

**Least Privilege** does not mean "pick the role with the fewest permissions regardless of whether the job can get done." The objective is selecting the **minimal permission set that still fulfills the entire approved task**, with proper resource scope and duration.

Simple procedure:

1. List mandatory task operations.
2. Eliminate operations lacking clear need.
3. Check the role catalog for roles covering required operations.
4. Compute **inherited permissions, nested groups, or app mappings**.
5. Prefer roles with **narrower scope**, not just shorter permission lists.
6. If sensitive permissions are only needed occasionally, consider **JIT/PAM or temporary roles**.
7. Consult owners when no suitable role exists rather than defaulting to full-admin.

### Role Breadth Example

| Role | READ | EDIT | DELETE | MANAGE_ACCESS | Scope |
| --- | --- | --- | --- | --- | --- |
| Viewer | Yes | No | No | No | Atlas |
| Editor | Yes | Yes | No | No | Atlas |
| Administrator | Yes | Yes | Yes | Yes | Entire tenant |

If the task is purely **viewing Atlas reports**, Viewer suffices. If editing is required, Editor may fit—still verify it does not unexpectedly grant access to unrelated resources.

**An unused permission in logs does not prove it is unnecessary.** Logs may lack coverage, or quarterly/emergency tasks may require it. Conversely, a frequently used permission can still be broader than necessary for the task.

## 10. Single Role vs. Combining Multiple Roles

One person may validly need multiple roles. However, **combining roles** can produce privileges greater than each role individually.

Example:

- **InvoiceCreator** allows creating invoices.
- **InvoiceApprover** allows approving invoices.
- Holding both allows someone to create and self-approve invoices unless the application enforces **Separation of Duties (SoD)**.

A multi-role request must verify:

1. Does each role have a distinct need and approval?
2. Which roles are already held vs. genuinely new?
3. Does a **role hierarchy** cause one role to subsume another?
4. Are there **static SoD** or **dynamic SoD** conflicts?
5. Do permissions to re-grant/delegate/reconfigure enable **privilege escalation**?
6. Are roles across multiple tenants improperly mixed?
7. Does approving one role automatically pull in another role undisclosed to the reviewer?

**Role selection selects the resulting capability set**, not isolated form items. Approvers should see the **effective permission delta** when roles are combined.

## 11. SoD: Checking Conflicts Before Submission and Provisioning

**Separation of Duties** separates tasks that no single subject should execute unchecked.

| Requested Role | Existing Role | Risk Type | Control |
| --- | --- | --- | --- |
| `PaymentApprover` | `PaymentCreator` | Creating and approving own payment | Separate roles or block self-approval per transaction |
| `IAMRoleApprover` | `IAMRoleProvisioner` | Approving and provisioning own access | Separate approval from execution |
| `ProductionDeployer` | `UnreviewedCodeApprover` | Bypassing code review | Deployment approval rules |
| `SecretManager` | `AuditLogAdministrator` | Reading secrets and altering audit trails | Duty separation or independent monitoring |
| `UserAdministrator` | `PrivilegeGrantAdministrator` | Creating accounts then granting privileges | Policy-based approval and SoD |

**Static SoD:** prohibits one subject from simultaneously holding two conflicting roles within a scope.

**Dynamic SoD:** allows holding both roles under certain conditions, yet prohibits approving **the exact transaction the user created**. Dynamic SoD must be enforced at the workflow/resource server, not only at request submission.

When conflicts arise, the system should explain why, suggest alternatives, or route to an authorized exception approver. **Never override SoD merely because a manager approved a routine request.**

## 12. Standing Roles, Time-Bound Roles, and JIT

Not every role should be held indefinitely. When selecting a role, specify **start and end timestamps**.

| Need | Suitable Option | Risk of Standing Grant |
| --- | --- | --- |
| Daily dashboard reading | Standing role reviewed periodically | Access becomes stale after Mover |
| 2-week project participation | Project-scoped role with clear `expiresAt` | Ongoing access after project ends |
| 1-hour production maintenance | **JIT/PAM** or time-limited admin | Standing admin increases exposure |
| Emergency incident handling | Controlled, audited break-glass | Bypasses approval/SoD if poorly designed |
| One-time data export | Temporary export entitlement | Retains export rights longer than needed |

**Just-in-Time (JIT)** grants/activates privileges on demand and ends them after an appropriate window. **Privileged Access Management (PAM)** governs privileged operations, approvals, credentials, or sessions per product architecture. JIT is not secure if a granted role **fails to actually expire** in the target application.

Distinguish:

- **`requestedStartAt`/`requestedEndAt`** from the user;
- **`approvedStartAt`/`approvedEndAt`** decided by policy/owner;
- **`provisionedAt`** on the target system;
- **`revokedAt`/`effectiveDeniedAt`** when access actually stops working.

A **date-only** end date needs explicit timezone and "last valid day" semantics, never an arbitrary assumed instant.

## 13. Assessing Role Risk Before Routing Approvals

Risk depends on **role + resource scope + actor + duration + existing permissions**.

| Factor | Lower-Risk Example | Higher-Risk Example |
| --- | --- | --- |
| Action type | `READ` a dashboard | `DELETE`, sensitive `EXPORT`, `MANAGE_ACCESS` |
| Scope | Single project | Entire org or multi-tenant |
| Data | Internal public content | Financial, HR, trade secrets |
| Duration | Expires after task | Indefinite standing privilege |
| Subject type | Employee with active assignment | Unsponsored account or Leaver |
| Credential/assurance | Appropriate auth, fresh session | Legacy password-only for admin actions |
| Existing access | No conflicts | SoD/toxic combination |
| Granting path | Audited IGA/SCIM | Unmanaged manual local grant |

Organizations can compute a **risk tier**, yet risk scores serve as **routing signals**, not substitutes for business justification. Privileged roles may require **resource owner, security, or PAM owner** approval, whereas Viewer may auto-approve if published criteria are met.

**A role named "ReadOnly" is not automatically low-risk**: reading secrets, private keys, or sensitive data can still open pathways to further compromise.

## 14. Who May Select and Who May Approve?

| Person/Group | Permitted Capabilities | Should Not Be Defaulted |
| --- | --- | --- |
| **Beneficiary** | Select roles for their own needs per policy | Self-approve high-risk privileges |
| **Manager** | Confirm task, organization, duration | Approve data access outside authority |
| **Sponsor** | Vouch for contractor/partner | Bypass identity or tenant checks |
| **Resource owner** | Approve access to owned data/apps | Override mandatory security policies |
| **Security/IAM governance** | Check SoD, risk, and policies | Act as business owner for everything |
| **PAM/privileged role owner** | Approve sensitive privileges | Permit standing admin indefinitely by default |
| **Provisioning service** | Execute approved grants | Independently escalate beyond approval |

Some roles can **auto-approve** via policy—such as verified Joiner baseline access. This remains a **pre-approved policy decision**, not "uncontrolled access."

Approval workflows should prevent conflicting **self-approval**, handle absent managers, and specify authorized delegates. If a resource owner no longer exists, never default all requests to a global Administrator.

## 15. Selecting Roles for Contractors, Partners, and External Accounts

Contractors and partners may lack standard employee HRIS records. The authoritative source may be a **vendor management system** or **sponsor registry**, yet must still supply:

- Verified identity and a valid **sponsor**.
- Organization/tenant, contract, task, and duration.
- Which roles are permitted for that **identityType**.
- Access to personal or production data if applicable, with extra approvals.
- Appropriate partner authentication/SSO/MFA.
- Deprovisioning workflow when the contract ends or the sponsor leaves.

For example, a contractor needs to read Project Atlas docs for 14 days. The role should be **scoped to Atlas, READ, and 14 days**, instead of tenant-wide Member if Member accesses other projects.

Never treat **email domain** as sufficient proof to identify contractors or authorize permissions; email domains can be shared, transferred, or outlast active work relationships.

## 16. Selecting Roles for Multi-Employment / Multi-Organization Users

A single person may hold multiple work relationships, such as one contract in **org-a** and an independent one in **org-b**. Role selection must bind requests to the **correct relationship**.

~~~json
{
  "identityId": "iam-482",
  "employmentRelations": [
    {
      "employmentId": "emp-org-a-01",
      "organizationId": "org-a",
      "status": "ACTIVE",
      "approvedProjects": ["atlas"]
    },
    {
      "employmentId": "emp-org-b-07",
      "organizationId": "org-b",
      "status": "ACTIVE",
      "approvedProjects": ["nova"]
    }
  ]
}
~~~

When requesting **Atlas Viewer**, eligibility may rely on **`emp-org-a-01`**. If the `org-a` relationship ends, Atlas access must be revoked per policy even if the person remains **ACTIVE in `org-b`**. Never merge roles across organizations into one shared set applied across tenants.

For a **rehire**, never automatically restore roles/grants from an earlier contract. Re-verify the new employment, current role catalog, and required approvals.

## 17. Role Missing From Catalog or Requesting a New Role

Many applications have coarse-grained permissions. If a need requires `READ` and limited `UPDATE`, yet the catalog only lists Viewer or Administrator, never grant Administrator as a shortcut.

Proper procedure:

1. State the exact **business action**, resource, duration, and why existing roles fall short.
2. Check whether **combining narrower roles** works without conflict.
3. Check whether **ABAC/resource policies** can constrain an existing role's scope.
4. If needed, open a **Role Design/Role Change** request to owners and IAM governance.
5. Analyze permissions, SoD, least privilege, operational cost, and migration plan.
6. Update the catalog, mappings, and test in authorized environments.
7. Only then enable requesting the new role via approval workflows.

**Role creation is not an ad-hoc requester action inside an Access request.** Creating or altering a role can impact many existing users if groups or hierarchies shift.

## 18. Designing the Role Selection Form

A well-designed form constrains options using **trusted criteria** while giving enough context so users never guess.

Commonly needed fields:

| Field | When Required? | Example Value |
| --- | --- | --- |
| **beneficiaryIdentityId** | Always, to bind the exact recipient | `iam-482` |
| **employmentRelationId/sponsorId** | When the role depends on a relationship | `emp-org-a-01` |
| **targetSystem** | Always for app roles | `reports-saas` |
| **roleId** | Always | `reports.viewer.v2` |
| **targetTenant/resourceScope** | When the role has resource boundaries | `org-a/atlas` |
| **businessJustification** | Per policy, especially for sensitive access | View Atlas summary reports |
| **requestedFrom/requestedUntil** | Temporary/JIT roles or policy-required | 01–31 Dec 2026 |
| **ticket/projectRef** | When linked to a project or incident | `project-atlas` |
| **requesterIdentityId** | Always required for audit | `iam-manager-17` |
| **existingRoleContext** | System-computed | Roles/permissions beneficiary already holds |

The UI can highlight **least-privilege role suggestions**, explain differences between Viewer/Editor/Admin, and flag roles requiring extra approval.

**Do not filter solely on the frontend.** The backend must verify:

- `roleId` is genuinely **ACTIVE and requestable**;
- `targetSystem` and tenant exist in the valid catalog;
- beneficiary and requester are authorized for their respective steps;
- duration complies with policy;
- eligibility, SoD, and approval chain are recomputed from live data;
- target IDs and permissions are never client-defined.

## 19. Access Request Data Example

A minimal yet controlled request record might look like:

~~~json
{
  "requestId": "ar-2026-1042",
  "requesterIdentityId": "iam-manager-17",
  "beneficiaryIdentityId": "iam-482",
  "employmentRelationId": "emp-org-a-01",
  "targetSystem": "reports-saas",
  "targetTenant": "org-a",
  "resourceScope": "project-atlas",
  "requestedRoleId": "reports.viewer.v2",
  "roleCatalogVersion": "roles-v24",
  "businessJustification": "View Atlas project reports for wrap-up",
  "requestedStartAt": "2026-12-01T09:00:00+07:00",
  "requestedEndAt": "2026-12-31T18:00:00+07:00",
  "riskTier": "LOW",
  "status": "REQUESTED",
  "createdAt": "2026-11-23T09:40:00+07:00"
}
~~~

**This is an illustrative schema**, not a standard format of SCIM, OIDC, or a specific access request product. `roleCatalogVersion` records **what the role meant when the user selected it**. If a role's permissions change between submission and provisioning, the system must re-evaluate per policy instead of silently granting broader permissions than approved.

**Never log or store passwords, tokens, client secrets, TOTP seeds, or private keys** in requests or audits. If justification contains sensitive data, enforce retention and read-access controls.

## 20. Policy-Based Role Selection Logic: Pseudocode

~~~text
selectRole(request):
    requester = resolveVerifiedHumanIdentity(request.requesterIdentityId)
    beneficiary = resolveVerifiedSubject(request.beneficiaryIdentityId)

    if requester.isUnknown or beneficiary.isAmbiguous:
        return REJECT_OR_VERIFY_IDENTITY

    if not canRequestFor(requester, beneficiary):
        return DENY_REQUEST_CREATION

    relation = loadCurrentAuthorizedRelation(
        beneficiary,
        request.employmentRelationId,
        request.targetTenant
    )
    if not relation.isEligibleAt(request.requestedStartAt):
        return INELIGIBLE

    role = roleCatalog.getActiveRole(
        request.targetSystem,
        request.requestedRoleId,
        request.roleCatalogVersion
    )
    if not role.isRequestableFor(relation.identityType):
        return INELIGIBLE

    if not role.scopePolicy.allows(request.resourceScope, relation):
        return SCOPE_REJECTED

    if not durationPolicy.allows(role, request.requestedStartAt,
                                 request.requestedEndAt):
        return DURATION_REJECTED

    existing = readCurrentGrantsAndEffectiveAccess(beneficiary)
    delta = calculateRolePermissionDelta(role, existing, request.resourceScope)
    conflicts = evaluateSoDAndRisk(
        beneficiary, existing, delta, relation, request
    )

    if conflicts.hasHardDeny:
        return POLICY_DENIED

    return REQUIRE_APPROVAL(
        requestedRole=role,
        permissionDelta=delta,
        risk=conflicts.riskTier,
        route=approvalPolicy.selectApprovers(role, relation, request)
    )
~~~

This pseudocode is illustrative only and **does not auto-provision the role upon selection**. When role definitions, employment, resource scope, or policy change during approval, **revalidate prior to provisioning** instead of relying solely on initial checks.

If existing effective access or relations cannot be read, set state to **NEEDS_EVIDENCE**; never assume zero prior access and blindly add broad roles.

## 21. Approval Policies by Role Type

| Role Category | Example Approval Route | Additional Conditions |
| --- | --- | --- |
| Job-based Baseline Viewer | Policy auto-approval or manager | Eligibility, resource scope, and expiry |
| Business Data Editor | Manager + Resource Owner | Edit need and data classification review |
| Sensitive Data Export | Resource Owner + Data/Security policy approver | Duration, logging, MFA/step-up |
| IAM Role Administrator | Privileged Role Owner + Security | SoD, phishing-resistant MFA, PAM |
| JIT Production Operator | Incident owner/PAM workflow | Ticket, duration, service scope |
| Cross-tenant role | Relevant owners in each organization | Tenant scope and data boundaries |
| Contractor temporary role | Sponsor + resource owner when needed | Contract, expiry, identity type |

These routes are **design examples**, not universal mandates. Some requests may auto-approve when roles belong to pre-approved baselines. For high-risk roles, ensure **the approver is not the beneficiary or a conflicted actor**, barring explicitly defined emergency procedures.

**Approval decisions must bind to role version and scope.** An approval for Viewer in `org-a/Atlas` cannot be reused to provision Administrator in `org-b`.

## 22. Post-Approval: From Role to Groups, ACLs, and Entitlements

Provisioning may consist of:

1. Confirm **approval remains valid** at grant time.
2. Verify role version, beneficiary, tenant, and expiry under current policy.
3. Map **identity → target account** using trusted IDs.
4. If no account exists yet, run **User provisioning** per proper procedure.
5. Map the role to **groups, application roles, ACLs, entitlements, or policy assignments**.
6. Push changes via connectors/SCIM/APIs or controlled operations.
7. Read back assigned access; compute/test **effective access** at the resource server.
8. Schedule expiration/revocation jobs and audit for time-bound access.

### What Can SCIM Do?

**SCIM 2.0** typically handles **User/Group** management. It can add users to `Group.members` or update user attributes per application contract. However, **SCIM does not establish a universal standard equating every Group to a business role or dictating how a successful response unlocks permissions**.

If a SaaS maps Group **atlas-readers** to `ReportReader`, verify that mapping on the SaaS app. **A successful SCIM PATCH does not prove RBAC/ABAC permits the exact right resources.**

For apps lacking SCIM, use approved admin connectors/APIs or audited manual procedures. Never bypass controls with unmanaged shared credentials just because a connector is unavailable.

## 23. IdP, SSO, and MFA Do Not Replace Role Selection and Provisioning

The **Identity Provider (IdP)** handles authentication and may hold groups; **Single Sign-On (SSO)** lets apps trust login assertions; **Multi-Factor Authentication (MFA)** raises subject assurance.

| Condition | Role in Access Requests |
| --- | --- |
| User can sign in to IdP | Authentication condition; **does not prove** SaaS entitlement |
| Registered MFA | Protects login; does not auto-grant Viewer/Editor/Admin |
| Valid SSO session | Authenticates to RP/SP; authorization must still be checked |
| Approved role in IGA | Basis for provisioning; target may not be updated yet |
| Group in IdP/SCIM | One role implementation path; needs mapping and readback |
| API returns ALLOW on action | Evidence of effective access at check time |

Privileged roles may demand **phishing-resistant MFA** and sufficiently fresh sessions before acting. With OIDC, claims such as **`amr`, `acr`, `auth_time`** can assist if issuer and RP agree on semantics and verify properly.

**Step-up authentication does not create entitlements.** A strongly authenticated user still cannot administer another tenant's data without authorization.

## 24. RBAC, ABAC, and Policy-Based Access Control During Role Selection

**RBAC** assigns permissions by role. **ABAC** constrains access via attributes and context. **Policy-Based Access Control (PBAC)** combines conditions into rules evaluated at a **Policy Decision Point (PDP)** and enforced by a **Policy Enforcement Point (PEP)**.

Example decision to read a report:

~~~text
ALLOW READ(report) IF:
    user.hasRole("ReportViewer", report.organizationId)
    AND exists activeEmploymentRelation(user, report.organizationId)
    AND report.projectId IN user.approvedProjects
    AND user.authenticationMeetsPolicy(report.classification)
    AND noPriorityDeny
~~~

Even after selecting and provisioning **ReportViewer**, if the user undergoes a **Mover** event to another project, ABAC/PBAC can deny access to the old report. Conversely, if a PEP lacks object-level authorization checks, a Viewer role becomes broader than intended.

**Role selection cannot replace backend authorization.** Systems must enforce resource owner, tenant, and action checks in the API, rather than merely filtering roles displayed in the portal.

## 25. OAuth Scopes and Workload Roles: Do Not Equate Them

In OAuth 2.0, a **scope** limits what a token/client can request against an API. A scope like **reports:read** does not imply the user holds `ReportReader` across every tenant.

Two models to distinguish:

| Case | Subject | Access to Select |
| --- | --- | --- |
| User signs in to app via OIDC | Human identity and OAuth client | Business role/entitlement + appropriate token scope |
| Client calls API on user's behalf | User-delegated access | Intersection never exceeding user's entitlements |
| Service-to-service via client credentials | Workload/service principal | Machine role, OAuth scopes, audience, tenant/resource |
| Production bot | Workload identity | Access scoped to job, service owner, and environment |

A request for a workload role must state **`serviceId`, `ownerTeam`, `environment`, application purpose, required API actions, TTL, and credential model**, instead of naming a human employee as beneficiary.

Do not force a bot to rely on an employee approving MFA pushes on every API call. Use **managed identities, workload federation, certificates/private keys, or short-lived tokens** supported by the platform, with minimal privileges and dedicated revocation paths.

## 26. Roles for Workloads and Service Accounts

Workloads often need roles distinct from human users:

| Workload | Task | Suitable Role | Role to Avoid |
| --- | --- | --- | --- |
| `report-exporter` | Read source and export scheduled reports | `ReportExporter` on approved scope | `OrganizationAdministrator` |
| `metrics-collector` | Read monitoring metrics | `MetricsReader` | `ClusterAdmin` |
| `deploy-pipeline` | Deploy a single service | Environment-scoped `ScopedDeployer` | `GlobalCloudOwner` |
| `billing-sync` | Read invoices for one tenant | `BillingReadOnly` for that tenant | `BillingAdmin` across all tenants |

Verify:

- Is the **owner** still accountable for the workload?
- Are dev/test/prod **environments** separated?
- Does the workload need **IAM/secret management rights** or just data read/write APIs?
- Can **resource-specific permissions** replace wildcards?
- Do credentials and grants have expiry, rotation/revocation, and auditing?
- Did an engineer who previously operated the workload and left/moved retain personal PATs or secrets?

When an owner leaves, do not blindly delete active production bots; **transfer ownership, review secrets, revoke personal PATs, and verify machine permissions**.

## 27. Role Hierarchy, Group Nesting, and Indirectly Inherited Access

A role can **inherit** other permissions. A SCIM Group can belong to another group or map to multiple SaaS rights. Therefore, compute **permission expansion** prior to approval.

Example:

~~~text
Business role: ProjectEditor
    -> Group: atlas-editors
    -> App role: DataEditor
    -> Permissions:
       READ_REPORT
       EDIT_REPORT
       EXPORT_REPORT
    -> Nested group: global-collaborators
       -> Permission: READ_ALL_WORKSPACES
~~~

If the user only needs to edit Atlas, **READ_ALL_WORKSPACES** is an unintended inherited permission. A role catalog showing only "ProjectEditor" without displaying expanded rights leaves both requester and approver making uninformed decisions.

Provide an **effective permissions preview** from verified role configurations, memberships, and policies. If expansion cannot be computed, flag **UNVERIFIED_EXPANSION** and require owner confirmation rather than claiming the role is least privilege.

## 28. Role Selection in the Joiner Lifecycle

**Joiner** starts when HRIS or a sponsor source confirms the new hire, employment relation, position, and start date. Access requests may be auto-generated from **birthright access** or manually supplemented by the manager.

Process:

1. Verify **person, worker/employment ID, `identityId`**, avoiding email-only matching.
2. Fetch **`jobCode`, department, organization, project assignment, and start date** from authoritative sources.
3. Compute **baseline roles** per approved policy, never defaulting to admin.
4. If non-baseline roles are needed, manager/requester selects from the catalog with justification.
5. Evaluate eligibility, SoD, risk, and scope.
6. Approve or auto-approve per policy.
7. Provision User/Group/role at the target and configure SSO/MFA if required.
8. Test **allowed actions and denied actions** on test resources.
9. Close only Joiner items backed by evidence; keep others **PENDING/BLOCKED**.

### Prior to Start Date

Accounts may be pre-created to prepare onboarding, yet business permissions must not activate early. Selecting a role for Dec 1 does not mean it works on Nov 23. Enforce **time-bound policies** and live checks rather than relying solely on a form date field.

## 29. Role Selection Upon Mover and Revoking Old Roles

**Mover** is a change in role, project, unit, or privilege level. It requires not just **selecting new roles** but computing the **entire desired permission set after the change**.

| Assignment | Before Mover | Desired After Mover |
| --- | --- | --- |
| Project Atlas | `ReportEditor` | No access, unless handover exception |
| Project Nova | None | `ReportViewer` |
| Organization | `org-a` | `org-a` |
| Admin privileges | No | No |

Proper workflow:

1. Read HR/project change with **`effectiveAt` and `sourceVersion`**.
2. Compute new roles from job/assignment and approvals.
3. Compare against **existing roles and direct ACLs** to determine **grant, revoke, keep**.
4. Gate time-bound handover access to prevent privilege accumulation.
5. Update IdP/SCIM/SaaS rather than only adding the Nova group.
6. Clear JWTs/refresh tokens/sessions or caches carrying old roles per SLA.
7. Reconcile **`READ` Nova = ALLOW**, **`READ` Atlas = DENY** once the move takes effect.

Do not treat "new role provisioned" as proof of Mover completion if old roles remain usable.

## 30. Leaver, Expired Access, and Rehire

When employment ends, roles granted under that relationship must **expire or revoke at the approved milestone**.

Key questions:

- Which employment granted each role; does the person retain any other valid relationship?
- Which local accounts, ACLs, groups, owner roles, or direct shares remain?
- Which **OAuth grants, refresh tokens, access tokens, PATs/API keys, sessions** stay usable?
- Could stale provisioning jobs **re-grant roles** after Leaver?
- Is access needed for legal/business continuity transferred to **a successor** via process rather than left on the Leaver?

**SCIM deactivation** and IdP locking do not automatically terminate all application sessions or tokens. With offline JWTs, resource servers may keep trusting tokens until expiry absent denylists, security epochs, introspection, or policy rechecks.

Upon **rehire**, never auto-restore permissions from prior employment. Compute roles from the **new job/organization/approvals**, even if `personId` or username matches earlier employment.

## 31. Detecting Anomalous or Overly Broad Role Requests

Signals worth monitoring:

| Signal | Why Worth Reviewing | How to Handle |
| --- | --- | --- |
| Employee needing only read requests Administrator | Overprivilege | Suggest Viewer, require justification |
| Contractor requests non-expiring role | Exceeds contract term | Bound to sponsor/contract |
| Cross-tenant role outside assignment | Potential org boundary crossing | Per-tenant eligibility/owner approval |
| Requester self-approves same access | Approval conflict | SoD and approver independence |
| Role holds IAM/secret rights unrelated to task | Privilege escalation | Security review, PAM |
| User already holds equivalent role | Duplicate/privilege accumulation | Read existing effective access |
| Request alters `roleId` post-approval | Approval mismatch | Re-approve the change delta |
| Deprecated role still requested | Catalog drift | Block new requests or migrate role |
| Mover requests new role while retaining old | Residual access | Recompute expected access |
| Leaver or expired sponsor still requests access | Lifecycle failure | Hard deny per authoritative source |

Signals are **triggers for inspection**, not proof of malicious intent. A high-privilege request may be valid when required by the job, provided it receives **proper approval, scoping, and compensating controls**.

## 32. Common Technical Errors in Role Selection and Provisioning

| Symptom | Possible Cause | Remediation |
| --- | --- | --- |
| Role missing in portal | Ineligible, catalog hidden/deprecated, bad source data | Inspect role policy and authoritative attributes |
| Role visible yet submit blocked | Backend recheck differs from frontend data | Inspect policy version, scope, SoD, employment |
| Approved yet no access | Provisioning failed, wrong target mapping, stale cache | Check connector and live SaaS/API rights |
| Role granted yet lacks actions | Technical role lacks permission or ABAC blocks | Check resource/action and catalog mapping |
| Role broader than requested | Group nesting, local default role, wildcard | Narrow scope, fix mapping, test negative cases |
| Mover got new role yet retains old | Direct ACL/PAT/old token still active | Revoke exact source and target |
| Same role name across wrong tenant | Namespace/mapping confusion | Store `roleId` + tenant + app + version |
| Request submitted twice | Retries or double-click | Idempotent orchestration and duplicate checks |
| Request expired yet role stays active | Expiration job failed or target lacks TTL | Reconcile and revoke per SLA |
| User gets 403 | May be proper denial, not always a bug | Compare expected vs. effective access |

**Never fix every 403 error by granting Administrator.** If the cause is wrong tenant, missing MFA, wrong token audience, or an app policy bug, adding roles fails to solve the root issue while creating excess privilege.

## 33. Request Idempotency and Preventing Stale Events From Re-Granting Roles

In asynchronous systems, the same Access request may be processed repeatedly due to retries, timeouts, or message redelivery. Prevent:

- Creating duplicate approval records for the same request.
- Granting the same role multiple times across distinct paths.
- Losing track of granted roles when a connector response times out.
- **Stale events re-granting access** after Mover/Leaver removal.
- Extending `expiresAt` beyond approval during retries.

An orchestration record should correlate **`requestId`, beneficiary, `roleId`, target, tenant, scope, `approvedVersion`, `sourceVersion`, and `effectiveAt`**. Before retrying, read current desired state and perform **target readback**. Never assume an unanswered POST/SCIM call was not applied.

If a role already existed prior to a new request's approval, verify **exact role, scope, and expiry**. Do not assume a new request succeeded merely because a similarly named role exists.

## 34. Verifying Effective Access After Role Selection and Provisioning

**Choosing the right role is not enough.** A request is fulfilled only when actual access matches the approved decision.

### Three Verification Layers

| Layer | What Must Be Proven |
| --- | --- |
| **Approval correctness** | Exact beneficiary, role, scope, tenant, duration, owner, and policy version |
| **Assigned access readback** | Target stores exact group/role/ACL/entitlement without unapproved extras |
| **Effective access test** | API allows valid actions and denies out-of-scope actions at check time |

Example matrix:

| Subject | Action | Resource | Expected Outcome |
| --- | --- | --- | --- |
| Mai – Atlas Viewer | `READ` | Atlas Report | `ALLOW` |
| Mai – Atlas Viewer | `EDIT` | Atlas Report | `DENY` |
| Mai – Atlas Viewer | `READ` | Nova Report | `DENY` |
| Mai – Atlas Viewer | `MANAGE_ACCESS` | Atlas workspace | `DENY` |
| Non-ACTIVE user | `READ` | Atlas report | `DENY` per policy |
| `org-a` Leaver | `READ` | `org-a` Report | `DENY` |

If a connector cannot query APIs or read target roles due to permission limits, keep status **UNVERIFIED** with an owner and deadline; never mark it `VERIFIED_EFFECTIVE`.

**Successful group mapping does not ensure stale JWTs/sessions have picked up new roles or dropped old ones.** Check cache/policy/token lifecycles according to system risk.

## 35. Auditing Role Selection and Approval

A useful audit record must answer **who requested, for whom, which role, what scope, why, who approved, what was actually provisioned, and how access was verified**.

Audit metadata JSON example:

~~~json
{
  "accessRequestId": "ar-2026-1042",
  "requesterRef": "iam-manager-17",
  "beneficiaryRef": "iam-482",
  "employmentRef": "emp-org-a-01",
  "targetSystem": "reports-saas",
  "targetTenant": "org-a",
  "resourceScope": "project-atlas",
  "roleId": "reports.viewer.v2",
  "roleCatalogVersion": "roles-v24",
  "riskTier": "LOW",
  "decision": "APPROVED",
  "approvedByRef": "resource-owner-21",
  "approvedAt": "2026-11-23T09:50:00+07:00",
  "approvedEndAt": "2026-12-31T18:00:00+07:00",
  "provisioningStatus": "SUCCESS",
  "targetAccountRef": "saas-u-482",
  "assignedRoleReadback": "VERIFIED",
  "effectiveAccessCheck": "VERIFIED",
  "auditStatus": "RECORDED"
}
~~~

This is an **illustrative record**, not a mandatory schema. In practice, also log correlation IDs, source event/version, approval policy, SoD state, provisioning, and revocation outcomes. **Never log credentials or full HR records.**

Restrict audit read permissions since roles, projects, approvals, and organizational structures can be sensitive. Apply retention and access controls per policy.

## 36. Metrics for Evaluating Role Selection Quality

| Metric | Meaning | Interpretation Caveat |
| --- | --- | --- |
| **Least-privilege match rate** | Share of requests picking roles matching verified need | Meaningful only with clear business criteria |
| **Overprivileged requests detected** | Requests exceeding duties/policies caught | Higher counts may reflect better coverage |
| **SoD conflict rate** | Share of conflicting role requests | Distinguish real conflicts from false positives |
| **Role selection correction rate** | Share of users switching roles pre-approval | Helps refine catalog/UI |
| **Time to approval** | Speed from submission to decision | Must not be optimized by dropping controls |
| **Time to verified access** | From approval to verified effective access | Measure accurately for critical targets |
| **Expired roles still effective** | Overdue roles still yielding `ALLOW` | Close only once actual access stops |
| **Mover stale roles** | Old roles lingering post-transfer | Anchor to effective timestamp |
| **Leaver residual roles** | Residual roles post-departure | Classify by sensitivity and system |
| **Unverified role assignments** | Rights unreadable at the target | Never equate `UNKNOWN` with safe |
| **Temporary vs. standing privilege ratio** | Adoption of time-bound/JIT access | Consider operational reliability |

Break down KPIs by **role risk tier, application, tenant, `identityType`, and JML event** so averages do not mask a few critical privileges.

## 37. Testing the Role Selection Workflow

| Test Case | Scenario | Expected Outcome |
| --- | --- | --- |
| T01 | ACTIVE employee requests Viewer for right project | Submission allowed if eligible |
| T02 | User needing `READ` requests Administrator | Warning/risk review or block per policy |
| T03 | Contractor requests non-expiring role | Requires expiry limit/sponsor |
| T04 | Beneficiary is Leaver in `org-a` | Denied access from ended relationship |
| T05 | Person ACTIVE in `org-b` yet Leaver in `org-a` | Retains only valid `org-b` access |
| T06 | Requester alters `roleId` to admin via API | Backend denies or triggers privileged workflow |
| T07 | Role v1 is deprecated | Not silently provisioned under old mapping |
| T08 | Role uses nested group granting out-of-scope rights | Caught via effective permission preview |
| T09 | Two roles violate SoD | Blocked or routed to proper exception flow |
| T10 | Requester equals approver against policy | Self-approval blocked |
| T11 | Approval succeeds yet SCIM times out | Remains `UNKNOWN` and reconciles |
| T12 | Group provisioned yet API returns 403 | Investigate AuthN/scope/ABAC, no auto-admin |
| T13 | Group removed yet direct ACL still yields `ALLOW` | Do not mark revocation complete |
| T14 | Temporary role expired yet remains active | Alert and revoke per playbook |
| T15 | Stale Mover job runs after Leaver | Does not re-grant access |
| T16 | Dev workload role used to call prod | `DENY` due to environment/scope |
| T17 | Read role attempts out-of-scope `EDIT`/`DELETE` | PEP must `DENY` |
| T18 | Role permissions changed post-approval | Re-evaluate delta and policy before granting |

**Catalog/policy unit tests are insufficient**; integration tests covering provisioning connectors and APIs/PEPs are necessary. Tests that mutate permissions should use authorized test accounts/resources without touching production users.

## 38. Practical Scenario: Selecting Roles for a Project-Transferring Employee

**Context:** Huy is a technical employee in **org-a**, moving from Project Atlas to Nova effective **01/12/2026, 09:00 +07:00**. Huy only needs to view Nova monitoring dashboards and run one service recovery action during assigned on-call shifts.

The catalog offers:

- **Nova Viewer**: `READ` Nova dashboards, standard role.
- **Nova Operator**: `READ` and `RESTART` certain Nova services, conditional.
- **Global Platform Administrator**: `MANAGE_ACCESS`, `DELETE`, and broad production actions.

### Step 1: Separate Routine Duties From Privileged Duties

Huy needs daily dashboard `READ`, so **Nova Viewer** suits routine work. `RESTART` is only needed during incident on-call shifts, pointing to **Nova Operator via JIT/PAM** with an approved ticket and duration. **Global Administrator** is far too broad for both tasks.

### Step 2: Verify Role Selection Criteria

IAM confirms Huy holds ACTIVE employment in `org-a` and a Nova assignment starting on schedule; the role catalog permits organization roles. The resource owner/PAM owner approves Operator per policy.

### Step 3: Compute New Access and Access to Revoke

| Permission | Before Mover | Desired After Mover |
| --- | --- | --- |
| `READ` Atlas dashboard | Yes | `DENY` when old assignment ends |
| `RESTART` Atlas | Yes during past on-call | `DENY` barring handover exception |
| `READ` Nova dashboard | No | `ALLOW` after granting Viewer |
| `RESTART` Nova | No | `ALLOW` only with valid activated JIT Operator |
| Global Admin | No | `DENY` |

### Step 4: Approval and Deployment

The **Nova Viewer** request is approved/provisioned per baseline policy if eligible. Operator enters a privileged workflow with approval, appropriate step-up, and expiration. SCIM/API provisioning updates groups/entitlements per app mapping while IAM revokes unsupported Atlas roles.

### Step 5: Verification

On test resources, the system confirms:

~~~text
READ Nova dashboard          -> ALLOW
READ Atlas dashboard         -> DENY
RESTART Nova without JIT     -> DENY
RESTART Nova with valid JIT  -> ALLOW when eligible
MANAGE_ACCESS production     -> DENY
RESTART Atlas                -> DENY
~~~

If **`READ` Atlas** still returns `ALLOW` due to old JWT claims/ACLs, Mover is not yet complete. Residual access and tokens/sessions must be remediated per policy.

### Self-Check Questions

**Question 1:** Why not choose Global Platform Administrator for Huy?

**Answer:** It exceeds the described `READ`/`RESTART` duties, spans excessive production scope, and unnecessarily exposes `MANAGE_ACCESS`/`DELETE`.

**Question 2:** Is Nova Viewer enough for a single `RESTART` during an incident?

**Answer:** No. If `RESTART` is a genuine authorized task, use an appropriate role/entitlement—such as via JIT/PAM with approval and expiry.

**Question 3:** Does successfully granting Nova Viewer mean Atlas permissions are revoked?

**Answer:** No. Roles, ACLs, tokens, sessions, and effective access on Atlas must be reconciled independently.

**Question 4:** Can someone authenticated with strong MFA self-select Admin?

**Answer:** No. Authentication never replaces eligibility, SoD, approval, and resource authorization.

**Question 5:** If a role request is `APPROVED` yet the SaaS app has not confirmed access, should the request be closed?

**Answer:** No. Provisioning/readback and effective access tests within required scope are needed; otherwise keep `PARTIAL`/`UNVERIFIED`.

## 39. Role Selection Checklist in Access Requests

| Question | Expected Evidence |
| --- | --- |
| Are requester and beneficiary accurately identified? | Stable identity/account mapping, exact subject |
| Is employment/sponsorship currently valid? | HRIS/sponsor, `employmentId`, status, `effectiveAt` |
| Are the right app and resource owner chosen? | Target system, tenant, project, owner |
| Is the role ACTIVE in the catalog? | `roleId`, `roleVersion`, description, and allowed actions |
| Is the business need clear? | Task, justification, business outcome |
| Does the role follow least privilege? | Permission delta vs. task, no default admin |
| Is tenant/resource scope accurate? | Organization/project/resource binding and role scope |
| Were group nesting/role hierarchy checked? | Effective permissions preview |
| Were SoD and role combinations assessed? | Conflict matrix and approved exceptions if any |
| Do privileged roles carry extra requirements? | PAM/JIT, approver, MFA/assurance, and expiry |
| Is the grant duration reasonable? | `startAt`/`endAt`, expiration job, and policy |
| Did the rightful people approve? | Manager, sponsor, resource/security owner per risk tier |
| Is policy-violating self-approval blocked? | SoD across requester, beneficiary, and approver |
| Are approval and provisioning separated? | Workflow states and target outcomes |
| Is the role verified at the target? | User/Group/ACL/role readback and session/token checks |
| Were `ALLOW`/`DENY` tested on resources? | Effective access verified at PEP/API |
| Did Joiner receive accurate baseline access? | Account, MFA/SSO readiness, and fitting roles |
| Did Mover revoke old roles? | New expected rights and residual access checks |
| Did Leaver block remaining paths? | Local roles, PATs, tokens, sessions, and revocation |
| Do workloads have separate identities/owners? | `serviceId`, purpose, environment, scope, expiry |
| Are audits and review/expiration schedules set? | `RequestId`, approvals, grant, `verifiedAt`, owner |

## 40. Summary

**Role selection** in an **Access request** translates **business need** into a **verifiable, approvable, and deployable role and access scope**. The right role is not the highest-privileged or easiest one to grant, but the one carrying **just enough permissions, resources, tenant boundaries, duration, and authentication conditions** to fulfill an authorized task. Selection must consider **role catalog, eligibility, least privilege, SoD, role hierarchy, risk tier, and authorized approvers**.

Across the **Joiner–Mover–Leaver** lifecycle, **HRIS/sponsorship sources** supply authoritative person and employment evidence; **IAM/IGA** manages catalogs, requests, and approvals; **IdP/SSO/MFA** handles authentication; **SCIM/APIs** provision Users/Groups or entitlements; **RBAC/ABAC/PBAC** decide access by role and context; and **PEPs/resource servers** enforce live actions. **Service/workload identities** require distinct roles, owners, and credentials. Only when **roles are properly selected, approved, provisioned, and reconciled for effective access on target systems** can organizations maintain **least privilege**, prevent overprivilege, and reduce **residual access** when duties or employment relationships change.
