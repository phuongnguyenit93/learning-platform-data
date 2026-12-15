# Initial Access Assignment in the Joiner Lifecycle

**Initial access assignment** is the step of determining and granting an appropriate set of permissions for a new subject joining an organization. In **Identity and Access Management (IAM)**, this is a core activity of the **Joiner** phase within the **Joiner–Mover–Leaver (JML)** model: after verifying and registering the identity, the organization must ensure the employee has enough access to begin work without receiving permissions exceeding actual need.

For example, a new customer support employee needs to log in to the internal portal, read guidelines, and handle assigned tickets. They do not automatically need permissions to export all customer data, administer systems, or approve invoices. The initial permission set must be grounded in **relationship status, duties, work scope, effective date, and approval policies**, rather than copying every permission held by a colleague with the same job title.

## 1. Inputs Required Before Granting Permissions

| Input | Source or Owner | Role in Decision |
|---|---|---|
| Stable identity ID | HRIS/HCM or authoritative identity source | Links the right person to accounts and permissions |
| Employment status and start date | HR or contract management system | Determines when permissions are permitted to take effect |
| Job code, position, and department | Authoritative HR source | Proposes baseline permission set |
| Team, project, data region | Manager or assignment system | Bounds accessible resources |
| Subject type | HR, partner manager, or workload owner | Distinguishes employees, contractors, and service accounts |
| Permission sensitivity level | App/data owner and security team | Defines approvals, authentication, and extra reviews |
| Approver and duration | IAM policy, manager, and data owner | Provides audit basis, bounds temporary access |

**Job title does not equal permissions.** Two employees with the same job title may belong to different projects or branches; one may also hold approved special duties. IAM must separate standard permission sets from supplemental permissions and log the rationale for each exception.

## 2. Principles of Initial Access Assignment

### Least Privilege

**Least privilege** requires granting only the actions and resource scope needed for the job. Read permissions should not implicitly include editing, bulk export, or deletion. Production administration privileges must be evaluated independently from regular application usage.

### Timely Granting

The system can **stage accounts** before the start date, but must separate account creation from **activating access capabilities**. The date an event is entered into the HRIS is not necessarily the date permissions take effect. The workflow must also handle start-date delays or hire cancellations.

### Segregation of Duties

**Segregation of Duties (SoD)** prevents one person from holding conflicting permissions, such as both creating and self-approving a payment. Belonging to a default permission set does not exempt an entitlement from conflict checks when assigned to a newcomer.

### Ownership and Traceability

Permissions must link back to an identity, account, role, target application, business basis, and accountable owner. Exception or temporary permissions should have an expiration date, approval source, and revocation process.

### Target System Verification

A protocol-level successful provisioning request does not prove the application granted the **right entitlements**. Reconcile outcomes at the target system, checking for both missing and excessive permissions, and handle errors or pending states explicitly.

## 3. RBAC and ABAC in Initial Access Provisioning

**RBAC (Role-Based Access Control)** maps business roles into governed permission sets. **ABAC (Attribute-Based Access Control)** uses attributes of the subject, resource, action, and environment to constrain permission usage. Both models can be combined:

| Joiner Context | RBAC: Base Roles | ABAC or Additional Constraints |
|---|---|---|
| Customer support agent | `ticket-reader`, `ticket-editor` | Only tickets belonging to assigned team |
| New accountant | `invoice-preparer` | Only assigned legal entity; cannot self-approve |
| New operations engineer | `monitoring-reader` | Only managed environments |
| Project contractor | `project-contributor` | Only sponsored project; expires with contract |

These are illustrative roles, not default policies for every enterprise. Actual permissions depend on the application, organizational model, data classification, and business requirements.

Illustrative pseudocode for evaluating ticket reading:

```text
ALLOW read_ticket IF
    subject.lifecycle_status == "active"
    AND "ticket-reader" IN subject.roles
    AND resource.team_id IN subject.assigned_team_ids
    AND action == "read"
    AND session.assurance >= resource.required_assurance
ELSE DENY
```

This rule expresses an **at-request access decision**, not the standard syntax of a specific IAM product. Initial role assignment must still be managed separately; the application must enforce policies on actual resources, even when the user logged in via SSO.

## 4. Workflow from Joiner to Ready Access

```mermaid
flowchart TD
    A[HR confirms Joiner and effective date] --> B[Identity proofing and enrollment per policy]
    B --> C[Read job code, unit, project, and subject type]
    C --> D[Compute baseline permission set via RBAC/ABAC]
    D --> E{Sensitive access or SoD conflict?}
    E -->|Yes| F[Wait for approval or adjust access]
    E -->|No| G[Grant permissions at effective time]
    F --> G
    G --> H[Provision IdP and apps via SCIM/connector]
    H --> I[Reconcile accounts, groups, and entitlements]
    I --> J{Result matches policy?}
    J -->|No| K[Handle errors and review]
    K --> I
    J -->|Yes| L[Log audit and confirm access ready]
```

### Step 1 — Verify Basis

The Joiner event must originate from an authoritative source; identity and relationship are verified through required identity proofing/enrollment flows. Never let a self-declared title or unverified email drive special permission grants.

### Step 2 — Determine Baseline Permission Set

IAM cross-references job code, department, position, team, and project against a governed role catalog. Permissions can be divided into:

- **Birthright access:** foundational permissions that can be auto-granted based on a valid relationship, e.g., internal portal and common work apps.
- **Role-based access:** permissions tied to job, unit, or team; must comply with scope and effective conditions.
- **Request-based access:** permissions outside the default set, requiring separate request and approval.
- **Privileged/temporary access:** sensitive or temporary permissions with extra controls such as strong MFA, time limits, and monitoring.

Not every organization calls baseline access *birthright*; this concept should cover only permissions genuinely safe and necessary for the corresponding subject group.

### Step 3 — Check Conflicts and Approvals

Before granting, check SoD, privileges, and data scope. For example, an accounting staff member allowed to draft invoices may need a separate approval workflow to approve those invoices. Exception permissions must have an accountable owner, rationale, and duration; never turn a one-off request into a new default set.

### Step 4 — Create Groups, Roles, and Entitlements

The **IdP** manages accounts/authentication and can supply groups or attributes. **SSO** enables login to trusting apps, while **SCIM** or connectors sync accounts and groups to target systems when supported. An application may support SSO without supporting SCIM; app-specific roles may still require dedicated APIs or audited manual workflows.

### Step 5 — Activate and Confirm Effectiveness

Permissions only take effect on the exact policy-defined date/time. The system must verify the newcomer can perform approved tasks and **cannot** access out-of-scope resources. If part of provisioning fails, record specifically which app is not ready; do not mark the whole process complete while critical permissions are missing or wrong.

### Step 6 — Retain Evidence and Transition to Ongoing Governance

Audit logs should show who requested, who approved, data source, policy version, granted accounts/groups/entitlements, effective timestamp, and target outcomes. Avoid logging tokens, passwords, API keys, or unnecessary personal info.

## 5. Example: Granting Access for a New Support Agent

Suppose Lan joins the Hanoi regional support team on 1/12:

1. HRIS emits a Joiner event with worker ID, job code `CS_AGENT_L1`, department, manager, region, and start date.
2. IAM links the right identity, creates the IdP account, and requires enrolling an appropriate authentication method.
3. RBAC assigns `ticket-reader` and `ticket-editor` per the approved baseline permission set.
4. ABAC restricts access to tickets belonging to the Hanoi team; bulk customer export permissions are not granted.
5. SCIM/connector provisions the account to the support app, syncing supported groups or attributes.
6. IAM verifies the account only operates from the start date and in-app entitlements match scope.
7. When Lan transfers to the analytics team, the **Mover** workflow revokes no-longer-needed ticket permissions; upon departure, **Leaver** disables the account, revokes permissions, and handles related sessions/tokens.

If Lan needs to temporarily assist the Southern team, rather than opening permanent access, the organization can grant temporary scope with a basis, approver, and end date.

## 6. Initial Access Assignment for Non-Human Subjects

**Service accounts/workload identities** also go through registration and access assignment, though decisions do not rely on a human job title. Technical subjects need an active owner, business purpose, runtime environment, API scope, and credential policy.

For example, a nightly reporting service only needs read access to approved data tables. Do not grant `database-admin` or use an engineer's personal account to run the service. Prefer dedicated workload identities, short-lived credentials, or federation where feasible, alongside reviews and revocation when the service changes owners or is decommissioned.

For contractors and partners, initial access must bind to an internal sponsor, contract, project, and expiration date. Do not infer internal employee permissions simply because a partner logged in successfully via a federated IdP.

## 7. Common Risks and Remediations

| Risk | Consequence | Control |
|---|---|---|
| Copying predecessor's permissions | Carries over special and residual access | Use standard role sets, evaluate need per permission |
| Wrong job title mapping | Grants wrong or missing access | Use governed job codes/catalogs and confirm scope |
| Premature activation | People who haven't started gain access | Separate account creation from effective date |
| Skipping SoD checks | One person can execute conflicting actions | Pre-grant checks and exception approval workflow |
| Checking only IdP groups | Target app lacks permissions or holds extra local permissions | Reconcile entitlements inside the app |
| Partial provisioning failure | Employee cannot work or unintended access paths remain | Safe retries, alerts, and verification |
| No expiry on temporary access | Special access outlasts actual need | TTL, approval, auto-expiration, and revocation verification |
| Not managing access post-Joiner | Permissions accumulate over time | Periodic reviews, event-driven Mover and Leaver handling |

## 8. Metrics and Access Assignment Quality Auditing

Useful metrics include time from Joiner date to **required permissions ready**, provisioning success rate per application, count of requests lacking approval, SoD violation count, out-of-catalog entitlements, and rate of accounts activated on the wrong date.

Post-grant reviews should compare **approved permissions** against **actual effective permissions**. For sensitive permissions, independent checks or resource owner confirmation may be required. Logging "provisioning command sent" is not final proof that IAM is enforcing policy accurately.

## 9. Self-Check Questions

**Scenario A:** A new employee has the same job title as their predecessor. Should all of the old person's groups and permissions be copied? **No.** Only grant the permission set fitting the current position and approved additional requests.

**Scenario B:** IAM creates the IdP account today, but the contract takes effect next week. Can all permissions be turned on starting today? **Not by default.** Effective dates must be managed; technical staging can happen ahead of time while permitting access only per policy.

**Scenario C:** SCIM returns success, yet the target app lacks the ticket-reading role. Is initial access assignment complete? **No.** Reconcile actual entitlements and remediate the unsuccessful portion.

**Scenario D:** An employee is granted the customer support role and tries to view records from another region. Is checking only the role sufficient? **No.** Resource attributes and assigned scope must also be evaluated, e.g., via ABAC.

**Scenario E:** A new engineer needs production permissions for two hours to resolve an incident. Should permanent admin access be granted? **No.** Appropriate approval, resource bounds, duration, authentication, and audits are required.

## Key Takeaways

**Initial access assignment** is the starting point of lifecycle access governance: connecting trustworthy HR data and **identity proofing/enrollment** with **RBAC** roles, **ABAC** conditions, provisioning via **IdP/SCIM**, authentication via **SSO**, and target-system auditing. Permissions must be **right person, right job, right scope, right time**, while remaining easy to review, adjust during **Mover**, and fully revoke during **Leaver** to curb residual access.
