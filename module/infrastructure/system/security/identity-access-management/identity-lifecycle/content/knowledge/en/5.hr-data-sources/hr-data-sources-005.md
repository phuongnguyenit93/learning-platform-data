# Manager in HR data sources and IAM identity lifecycle management

> **Chapter: HR Data Sources.** In Identity and Access Management (IAM) systems, **Manager** typically denotes the direct supervisor of a worker, determined from authoritative organizational data such as an HRIS/HCM. This relationship is used to route access requests, confirm business need, review access rights, and process **Joiner–Mover–Leaver** events. Manager can also be a business role inside an application, so those two meanings must be clearly distinguished.

## Learning objectives

After this lesson, you can:

1. Explain the meaning of **Manager** as a direct reporting relationship in HR data, distinct from administrative roles or approval authority.
2. Describe how to resolve, link, and update **employee → manager** relationships across HR, IdP, access governance systems, and applications.
3. Design workflows using Manager in **Joiner, Mover, and Leaver**, including cases where managers change positions, leave the company, or delegate.
4. Understand how management relationships are represented in the **SCIM Enterprise User extension** and the limitations of IdP/SSO and RBAC/ABAC regarding Manager data.
5. Identify mapping errors, stale data, management loops, wrong approvers, and residual access; build corresponding reconciliation and audit steps.

## 1. What is Manager in IAM?

In HR records, **manager** typically references the **direct supervisor** of an employee or contractor. It may be stored as the manager's HR ID, an identifier of the management relationship, or a composite structure depending on the HR product.

For example:

- Employee **An** (employeeId = EMP-2001) reports to **Binh** (employeeId = EMP-1004).
- HR may store this relationship as **managerEmployeeId = EMP-1004**, and IAM systems then map EMP-1004 to the corresponding identityId/User ID.
- When An requests access to a project data repository, the approval workflow can route the business-need confirmation step to Binh if policy requires.
- When An transfers to a team managed by **Chi**, HR updates the manager relationship; IAM must know both the **new approver** and which existing permissions require review.

The term "Manager" has at least three uses:

| Meaning | Example | Why distinguish |
| --- | --- | --- |
| **Manager relationship** | An has managerEmployeeId pointing to Binh. | Organizational attribute of An; **does not automatically grant permissions** to Binh in all systems. |
| **Manager role** | A User holds the TeamManager role in CRM. | Set of permissions assigned by the application or RBAC; may not match HR data. |
| **Approval authority** | The person authorized to approve production access is the system owner or delegate. | Must be defined by policy; **direct manager is not automatically sufficiently authorized**. |

**Core principle:** the relationship "An reports to Binh" is an **organizational fact**, whereas "Binh may read An's data" or "Binh is authorized to grant privileges to An" is an independent **authorization/approval decision** requiring explicit policy.

## 2. Where does Manager come from?

For employees, an HRIS/HCM or organizational management system is typically the **source of truth** for direct reporting lines. However, not every identity type uses the same source:

| Identity type | Possible Manager/owner source | Items to check |
| --- | --- | --- |
| Full-time employees | HRIS/HCM and org chart. | Effective date, employee transfers, manager is active. |
| Contractors | Contractor management system, HR, or sponsor. | Do not confuse sponsor/contract owner with line manager if the two roles differ. |
| Matrix project staff | Separate HR manager and project manager. | Who holds authority to approve requests belonging to each project? |
| Partners/customers | Contract relationship owner or partner organization administrator. | Do not infer an HR employee acts as direct manager. |
| Service/workload accounts | Business owner, technical owner, or application team. | Do not fabricate manager relationships for machine accounts; use clear owners and separate revocation workflows. |

IAM should define **which source has authority to update the Manager attribute**. Never allow a low-trust application to edit Manager data and automatically turn that change into enterprise-wide approval authority.

### Which identifier should be used?

To map managers safely, distinguish:

- **employeeId / personId:** personal code issued by the HR system, used within HR's scope and policies.
- **identityId:** identity ID in the IAM/IGA layer, linking accounts across multiple systems.
- **IdP id / subject:** User identifier in a specific IdP; may differ from employeeId.
- **applicationUserId:** User ID in CRM, source code tools, or SaaS platforms.
- **email/displayName:** mutable or colliding attributes; should not serve as the sole matching key.

For example, the HR field **managerEmployeeId = EMP-1004** cannot be arbitrarily written verbatim into the **manager User ID** field of every application. Each target system has its own namespace, so the sync flow must **resolve** the manager's identity and translate it into the target's appropriate User ID.

## 3. Modeling the employee → manager relationship

A management relationship can be represented as a directed edge between two identities:

~~~mermaid
flowchart TD
    HR["HR: authoritative manager<br/>EMP-1004 — Binh"] --> IAM["IAM: identityId = ID-BINH"]
    E["HR: employee EMP-2001 — An<br/>managerEmployeeId = EMP-1004"] --> R["Resolve managerEmployeeId"]
    IAM --> R
    R --> P["IAM: relationship An → Binh<br/>effectiveFrom, source, version"]
    P --> W["Approval workflow<br/>policy check"]
    P --> SCIM["Provisioning to IdP/applications"]
    SCIM --> T["Target account and manager field"]
    T --> V["Reconciliation / audit"]
    W --> V
~~~

An illustrative internal model may look like this. **This is not a mandatory schema of any IAM or SCIM product**:

~~~json
{
  "personId": "EMP-2001",
  "identityId": "ID-AN",
  "department": "CustomerSupport",
  "status": "ACTIVE",
  "reportingLine": {
    "managerPersonId": "EMP-1004",
    "managerIdentityId": "ID-BINH",
    "relationType": "LINE_MANAGER",
    "source": "HRIS",
    "effectiveFrom": "2026-12-01",
    "sourceVersion": 184
  }
}
~~~

Attributes in the example serve different purposes:

| Attribute | Purpose |
| --- | --- |
| managerPersonId | Reference to the manager in HR, used as matching input. |
| managerIdentityId | Link to the IAM-recognized identity, used for workflows and export to target systems. |
| relationType | Distinguish line manager, project manager, or sponsor if the model supports multiple lines. |
| source | Record the authoritative data source for the relationship. |
| effectiveFrom | When the relationship takes effect; avoids premature updates when changes are scheduled. |
| sourceVersion | Helps identify newer records, preventing overwrites by late-arriving stale events. |

For reporting-line org charts, verify **referential integrity**: does the manager exist, belong to a valid namespace, avoid self-referencing, and avoid creating invalid cycles? Depending on the organization, top executives may have no manager or have specialized reporting structures; **manager = null** can be policy-valid rather than an error.

### Checking cycles in the management graph

Suppose An → Binh, Binh → Chi, and Chi → An. A system walking the management chain to escalate approvals could enter an infinite loop.

Safeguards:

1. Block self-referential links unless explicitly permitted by policy.
2. Detect cycles before using reporting lines as approval paths.
3. Bound traversal depth; missing managers or cycles should route to a controlled manual handling queue.
4. Never guess a manager from full names or emails when references fail to resolve.

## 4. Using Manager in the Joiner–Mover–Leaver lifecycle

### Joiner: manager confirms access needs

When a new employee joins:

1. HR verifies the record, start date, department, title, and **manager**.
2. IAM creates or links the employee's identity with a stable HR ID.
3. IAM verifies the designated manager holds a valid, active identity and is eligible to receive requests per policy.
4. Baseline permissions are computed by role/department; sensitive access additionally requires resource owner, security, or designated approver sign-off depending on rules.
5. After approval, provisioning creates/updates accounts and permissions in the IdP and apps via SCIM or connectors.
6. IAM verifies actual access at the target, storing evidence of request, approver, timestamp, and outcome.

**Example:** An joins the support team. Binh is the line manager in HR and can confirm An needs SupportAgent access. However, CRM admin access still requires policy engine or CRM owner approval; Binh being manager is insufficient to bypass privilege controls.

### Mover: changing manager may not change all permissions, yet requires review

A Mover event can occur when an employee:

- Changes line manager without changing job role.
- Transfers department, title, project, or work location.
- Gains an additional project manager in matrix reporting.
- Is temporarily assigned a substitute manager during handover.

IAM must examine **which policies are impacted** by the Manager change. For example, a department-based RBAC policy need not change permissions if only the manager changes within the same team; however, an access group for "employees reporting to Binh" may need immediate adjustment. With ABAC, if policies evaluate management relationships, data scopes of both old and new managers must be recalculated.

The Mover workflow should:

1. Receive the event and effective time from the HR source.
2. Map the new manager and verify validity.
3. Recompute desired permissions for the employee and permissions inferred from the manager's subordinate relationships.
4. Revoke invalid permissions/data-viewing paths; grant new access after approval when required.
5. **Reassign pending approval requests** to an authorized person per policy, preserving request history; never alter who made prior decisions.
6. Reconcile permissions and manager attributes in target systems.

This is a common source of **residual access**: the former manager may continue viewing HR data or approving requests for a transferred employee if the system caches management relationships too long.

### Leaver: two distinct scenarios

**Scenario A — Employee leaves:** IAM must revoke the employee's accounts, groups, permissions, sessions, and credentials under the Leaver workflow. The manager often receives notifications or is responsible for confirming handover, but does not replace the authoritative Leaver event source.

**Scenario B — The manager themselves leaves:** IAM must simultaneously handle:

- Revoking the manager's access and accounts at the effective time.
- Identifying subordinates reporting to that manager to update reporting lines per HR sources.
- Reassigning or halting pending approval requests so they do not land in a disabled account's queue.
- Revoking permissions derived from the old management relationship, including subordinate data access if applicable.
- Reviewing ownership of permissions, projects, applications, or service accounts for which the departing manager was accountable.

**Do not delay locking a departing person's access just because new manager data is not ready yet.** Approvals can be routed to an emergency queue or policy-defined escalation path while HR completes reporting-line updates.

### Illustrative event matrix

| Event | Manager data change | Impact to evaluate | Verification step |
| --- | --- | --- | --- |
| An starts work | Create link An → Binh. | Route new access requests; apply Joiner policy. | Manager resolves properly, initial access accurate. |
| An moves to Chi's team | An → Chi replaces An → Binh. | Revoke old-team access, update approver and subordinate visibility. | No access remains based on old relationship. |
| Binh leaves | Binh's subordinate relationships need HR update. | Lock Binh's account, reroute approvals, handle pending ownership. | No approval queues depend on the locked account. |
| Chi travels and delegates to Dung | Keep HR line manager; add time-bound delegation. | Dung receives approval rights only for delegated request types during the allowed window. | Approval, expiration, log, and revocation exist. |

## 5. Manager in IdP, SSO, and SCIM

Manager can appear as a User profile attribute, yet having that field **does not automatically create permissions**.

### IdP and SSO

An **IdP (Identity Provider)** can store or sync the Manager attribute from HR. SSO uses authentication to grant users access to federated apps, typically via OIDC or SAML. Some apps may receive organizational attributes via claims or provisioning per configuration.

Points to remember:

- **Manager is not a mandatory standard claim in every OIDC ID token or SAML assertion.**
- Never trust a Manager value from a token or payload without verifying issuer, signature, audience, expiration, and attribute trustworthiness.
- If an app uses Manager to authorize access to current data, consider **attribute freshness**: info embedded in older sessions or tokens may not reflect a recent Mover change.
- The Manager field in an IdP may be a copy from HR; clearly define who is authoritative when data mismatches.

### SCIM Enterprise User extension

**SCIM 2.0** defines the User resource and provisioning mechanisms. Management relationships are supported in the **SCIM Enterprise User extension**, with schema URI:

~~~text
urn:ietf:params:scim:schemas:extension:enterprise:2.0:User
~~~

Abbreviated example representation of User An at a SCIM service provider:

~~~json
{
  "schemas": [
    "urn:ietf:params:scim:schemas:core:2.0:User",
    "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User"
  ],
  "id": "scim-an-33",
  "userName": "an@example.org",
  "active": true,
  "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User": {
    "employeeNumber": "EMP-2001",
    "department": "CustomerSupport",
    "manager": {
      "value": "scim-binh-15",
      "$ref": "https://id.example.org/scim/v2/Users/scim-binh-15",
      "displayName": "Binh"
    }
  }
}
~~~

Where:

- **manager.value** references the **id of the User resource representing the manager at this SCIM service provider**, not necessarily the HR employeeId.
- **manager.$ref** is a reference to the manager's User resource when provided.
- **manager.displayName** is convenient for display and should not be used to uniquely identify someone.
- Extension attributes such as **employeeNumber**, **department**, and **manager** belong to the Enterprise User schema when supported and implemented by the application.

This is a conceptual resource example, **not proof that all providers support writing, updating, or reading fields identically**. Inspect the schema and capabilities of the target system. When the manager does not yet exist at the target, the provisioning flow must handle account creation ordering, retry mechanisms, or pending states; never send raw HR IDs in place of a SCIM User ID.

### Manager relationship synchronization workflow

~~~mermaid
sequenceDiagram
    participant HR as HRIS
    participant IGA as IAM / IGA
    participant IDP as IdP
    participant APP as SCIM Application
    HR->>IGA: Mover: An changes manager from Binh to Chi
    IGA->>IGA: Verify effective time and resolve Chi's identity
    IGA->>IDP: Sync relationship attribute per policy
    IGA->>APP: Resolve Chi's application User ID
    IGA->>APP: Update manager reference to Chi
    APP-->>IGA: Return update result
    IGA->>APP: Read back User An and manager relation
    APP-->>IGA: Actual state at target
    IGA->>IGA: Compare desired vs observed; audit
~~~

The diagram is an illustrative implementation flow. In practice, data may travel through an IdP, HR connector, provisioning engine, or IGA along different paths; the final reconciliation step remains necessary.

## 6. How does Manager participate in access approvals?

An approval model typically has multiple tiers of responsibility:

| Person / component | Example responsibility | What not to assume |
| --- | --- | --- |
| **Line manager** | Confirm business need, role scope, access duration. | Authorized to self-approve every access type or view all subordinate data. |
| **Resource owner** | Confirm access to specific applications, systems, or data. | All permissions only need line manager confirmation. |
| **Security / IAM / PAM policy** | Check risk, SoD, privileges, and extra requirements. | Can be bypassed because the manager clicked approve. |
| **Delegated approver** | Execute validly delegated approval steps. | Permanently delegated and automatically granted all manager permissions. |
| **IAM workflow** | Verify subject, conditions, timing, approvals, and execution outcome. | Trust any arbitrary manager field without verification. |

### Example: requesting report read access

An requests the **SalesReportReader** role for 30 days. A hypothetical internal policy requires:

1. Direct manager confirms An has sales analysis duties.
2. Data owner confirms branch scope and report type.
3. IAM checks role conflicts, access expiration, and active status.
4. Once conditions are met, grant time-bound access and verify in the reporting system.
5. Upon expiration, automatically revoke, reconcile, and store evidence.

Notably: **the Manager confirms business justification**, while actual access further depends on the resource owner, policy controls, and target system.

### Authorization rules based on management relationships

An HR administration app sometimes lets managers view subordinate profiles. **Pseudocode** policy example:

~~~text
ALLOW "employee.profile.read" WHEN
    requester.active = true
    AND target.active = true
    AND reportingRelationship.isCurrent = true
    AND reportingRelationship.managerIdentityId = requester.identityId
    AND requestedField in allowed_fields_list
    AND requester.session meets authentication_requirements
ELSE DENY
~~~

In production systems, tenant boundaries, roles, contract types, legal obligations, and privacy rules may also be required. Subordinate relationships may be **direct** or **indirect**; policy must explicitly specify how many levels down are permitted. Do not infer access to the entire chain of indirect reports if permission is only for direct reports.

**Preventing self-approval:** if An is the requester, conditions must prevent An from becoming the approver of their own request via a flawed manager relationship, delegation rights, a secondary account, or workflow cycles. Sensitive permissions require SoD and independent approver checks.

## 7. Handling difficult data scenarios

### 7.1. Manager lacks an account in the target application

HR confirmed Chi as manager, but Chi does not yet have a User in the SCIM-receiving application. Do not write guessed values or link wrongly by email. Provisioning may need to create Chi's User first, put An's relationship update in a pending state, retry, and read back once mapped. If the app does not support a manager attribute, keep the relationship in an appropriate IAM source rather than forcing a nonexistent schema.

### 7.2. Manager leaves or is locked

New approvals must not be routed to an inbox or account that has lost access. Workflows must update reporting lines from a valid source or fall back to a configured escalation path. Still lock the departing person's account on schedule; do not delay revocation waiting for HR to change managers.

### 7.3. Manager changes while a request is pending

If Binh received An's access request and An is transferred to Chi, apply effective-time and assignment policies: pending requests may need to be reassigned to Chi or an alternate approver. Do not overwrite logs of approvals already made; if a prior approver is no longer valid, determine whether re-approval is needed.

### 7.4. Multiple Managers in a matrix model

An has line manager Binh, project manager Chi, and sponsor Dung. Do not merge everyone into an ambiguous single manager field. Use explicit relationship types and responsibility scopes; define who approves which permission types.

### 7.5. Acting manager or delegation

When Binh goes on leave, Dung is delegated approval authority for a defined period. **Approval delegation** should be a standalone record independent of the HR line manager relationship: containing delegator, delegate, request scope, effective window, revocation mechanism, and usage history.

### 7.6. Late or out-of-order HR data

An "An → Chi" event is processed first, and then an old "An → Binh" event arrives. Without checking version or effective time, the system would restore the wrong relationship. Use source version/sequence, idempotency keys, effective history, and HR snapshot reconciliation. Do not treat webhook receipt time as absolute business order.

### 7.7. Self-pointing, missing, or cyclic managers

These cases can break management hierarchy inference or approval flows. Validate referential integrity, detect cycles, define valid exceptions for top-level executives, and use controlled manual handling routes when a manager cannot be validated.

## 8. Designing synchronization and auditing for Manager relationships

A Manager data pipeline should include these stages:

**Step 1 — Ingest:** receive data and events from authoritative sources; identify subject, manager, effective date, and version ID.

**Step 2 — Validate:** check syntax, identifiers, tenant, subject status, valid relationships, and absence of policy-violating cycles.

**Step 3 — Resolve:** map manager from HR personId to IAM identityId and target applicationUserId; track unresolved relationships as stateful errors/pending items.

**Step 4 — Evaluate:** recompute desired state for the Manager attribute, approval chains, and relationship-dependent permissions. Check SoD, expiration, and delegations.

**Step 5 — Provision:** update IdP, SCIM/API, or access management systems; support controlled retries, idempotency, and per-target error tracking.

**Step 6 — Reconcile:** read back target system state, compare **desired state** with **observed state**, and assign discrepancies to owners.

**Step 7 — Audit:** log who/what changed Manager, before/after values, source, effective time, reason, approver, affected permissions/approval chains, and enforcement results.

### Example audit record

~~~json
{
  "eventId": "evt-7952",
  "eventType": "MANAGER_CHANGED",
  "subjectIdentityId": "ID-AN",
  "oldManagerIdentityId": "ID-BINH",
  "newManagerIdentityId": "ID-CHI",
  "source": "HRIS",
  "effectiveAt": "2026-12-01T00:00:00+07:00",
  "sourceVersion": 184,
  "provisioningState": "RECONCILED",
  "actorType": "HR_SOURCE",
  "correlationId": "corr-2290"
}
~~~

This is an illustrative record, not a universal event standard. In production, restrict personal data logged, control log read permissions, and avoid placing passwords, private keys, or full tokens in logs.

### Metrics to detect operational issues

| Metric | Control value |
| --- | --- |
| **Unresolved manager reference rate** | Detects inconsistent HR data or missing manager users at targets. |
| **Manager relationships pointing to inactive identities** | Alerts on outdated reporting/approval chains. |
| **Relationship update latency after Mover** | Measures risk of former manager retaining view or approval rights. |
| **Pending approvals sitting with departed managers** | Detects bottlenecks and risky approval flows. |
| **Expired delegation records still active** | Detects unrevoked temporary exceptions. |
| **Manager mismatch rate across HR, IAM, and target apps** | Evaluates provisioning and reconciliation effectiveness. |

Do not set a single numeric threshold for every organization; alert thresholds and remediation SLAs must reflect access sensitivity, risk, and specific operational commitments.

## 9. Practical scenarios

### Scenario 1 — Mover yet old manager still approves

An moves from Binh's team to Chi's team. HR updated correctly, yet the IAM workflow pulled the manager field from a token issued before the Mover event. Binh continues being assigned to approve An's financial access.

**Question:** Where is the issue and how should it be fixed?

**Hint:** The system used a **stale management relationship** to determine the approver. Retrieve trustworthy, fresh manager data at evaluation time, update or invalidate caches, reroute pending requests per policy, and log the change. For sensitive permissions, verify the resource owner's role and require additional approval.

### Scenario 2 — SCIM returns an error because manager User is missing

A SaaS app receives a request to update manager.value = scim-chi-22, but User Chi does not exist in the app yet.

**Question:** Should the manager be replaced with Chi's email address to avoid the error?

**Hint:** Do not substitute identifiers arbitrarily. Verify HR → IAM → SCIM User ID mappings, provisioning order, and app capabilities. If the manager resource is missing, create or sync it when permitted, then retry in a controlled manner; hold in pending status and alert if it cannot complete.

### Scenario 3 — Manager leaves the company

Binh leaves today. IAM locked Binh's account, yet ten access requests remain queued waiting for Binh's approval. Some subordinates do not yet have a new manager in HR.

**Question:** Should Binh's account be reopened to approve remaining requests?

**Hint:** No. Keep the Leaver revocation intact, find a valid escalation/delegation path for the requests, and flag cases missing a manager for controlled manual handling. HR updates reporting lines; IAM reconciles relationships and approvals, ensuring nobody bypasses policy to self-grant access.

### Scenario 4 — An employee has two managers

An belongs to engineering under Binh while working on a finance project coordinated by Chi. An requests read access to the project's financial data.

**Question:** Is the HR manager field alone enough to determine the approver?

**Hint:** Not necessarily. Distinguish line manager from project manager and resource owner. Policy may require Binh to confirm job responsibilities, Chi to confirm project need, and the data owner to approve data scope; granted permissions must still be time-bound and reconciled.

## 10. Self-check questions

**1. Is Manager in HR synonymous with an Admin role in IAM?**  
No. Manager is an organizational relationship, while Admin is a technical permission or role; all granted permissions must be based on policy.

**2. Why shouldn't manager be stored by displayName or email as the sole linking key?**  
Names can collide; emails can change or be reused. Use stable identifiers per source and map to each system's namespace.

**3. What does the manager.value attribute in SCIM Enterprise User usually reference?**  
It references the identifier of the User resource representing the manager at the SCIM service provider, not by default the HR employeeId.

**4. When a manager changes after a Mover event, whose permissions must be reviewed?**  
Review the employee's permissions, permissions and scopes dependent on the relationship for both old and new managers, pending approval requests, sessions/caches, and relevant target applications.

**5. If a manager cannot yet be resolved, should privileged access be auto-approved to avoid disruption?**  
No. Policy should deny or route to a controlled exception approval path; never guess an approver or bypass constraints.

## Key points to remember

- **Manager** in HR data sources is a reporting relationship with a source, identifier, effective time, and lifecycle; the relationship itself does not confer administrative rights.
- In IAM, **resolve managers via stable identifiers**, validate references, and synchronize relationships to IdP/SCIM/apps in the right namespace.
- **Joiner** confirms reporting lines and access needs; **Mover** updates relationships and dependent permissions; **Leaver** handles the departing person, stalled approvals, and residual access.
- **RBAC/ABAC, SoD, resource owners, and approval policies** determine true authority; a direct manager is not automatically allowed to self-approve all access or view all subordinate data.
- Controlling **data freshness, event ordering, time-bound delegation, reconciliation, and auditing** maintains accurate approval chains and reduces residual access risk when organizations change.
