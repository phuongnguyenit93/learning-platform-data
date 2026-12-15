# Right Access in IAM: Granting the Right Scope, Maintaining Least Privilege, and Revoking on Time

In Identity and Access Management (**IAM**), the **"right access"** goal ensures that every subject can perform only **the actions genuinely needed, on permitted resources, under approved conditions**. A subject may be an employee, contractor, partner, or automated service. A verified identity and successful login do not mean the subject is allowed to read every record or perform every operation.

This goal is especially critical in **Identity Lifecycle Management** under the **Joiner–Mover–Leaver (JML)** model. Access is granted upon joining, adjusted upon role changes, and revoked upon departure. If permissions are only added during department transfers without removing old ones, the system accumulates **residual access** (*privilege creep*), creating opportunities for abuse or exploitation of compromised accounts.

## 1. Learning Outcomes

After this lesson, learners will be able to:

- Distinguish the **right person**, **right access**, and **right time** goals and understand how they relate.
- Differentiate **authentication** from **authorization**, as well as permissions, roles, and **entitlements**.
- Model an access decision by subject, action, resource, and context.
- Compare **RBAC** and **ABAC** and combine them to implement the principle of **least privilege**.
- Apply granting, modifying, reviewing, and revoking steps across the JML lifecycle.
- Recognize risks from overlapping permissions, privileged accounts, service accounts, and resource-level authorization gaps.
- Propose audit evidence, operational metrics, and remediations for residual access.

## 2. What Is Right Access?

Consider an invoice processing system. An accounting clerk needs to view invoices for their own department, whereas a department manager can approve certain invoices below a monetary limit. Both may sign in through the same IdP, yet their effective permissions differ.

| IAM Question | Control Scope | Illustration |
| --- | --- | --- |
| **Right person?** | Is the accessing subject a valid identity? | Account bound to the right employee, authenticated. |
| **Right access?** | What actions on what resources may the subject perform? | Clerk may view invoices; only authorized approvers may approve. |
| **Right time?** | Is the permission currently in effect? | Temporary approval permission expires after a shift coverage period ends. |

**Right access** does not mean granting as few permissions as possible at all costs. **Under-provisioning** blocks legitimate work; **over-provisioning** introduces risk. The objective is **sufficient access to complete authorized duties, with no privileges beyond the necessary scope**.

An authorization decision typically takes the form:

> Is subject S allowed to perform action A on resource R in context C?

Example: "Is employee Lan allowed to approve invoice #INV-42 worth 80 million VND in tenant A right now?" Policy may simultaneously require: Lan is actively employed, belongs to tenant A, holds the invoice-approval role, has an approval limit of at least 80 million VND, and did not create that specific invoice.

### Distinguishing Key Terms

| Term | Meaning | Example |
| --- | --- | --- |
| **Permission** | Allows a specific action on a resource/scope. | `invoice:read`, `invoice:approve`. |
| **Role** | A bundle of permissions assigned to a job function. | `FINANCE_VIEWER`, `FINANCE_APPROVER`. |
| **Entitlement** | A unit of access/group/capability granted to a subject in a system. | Membership in group `erp.invoice.approvers`. |
| **Policy** | Rules evaluating when a request is allowed. | Approve only same-tenant invoices within the monetary limit. |
| **Scope** | Boundaries of objects to which a permission applies. | Only department X invoices or staging environment. |
| **Privilege** | Capability for sensitive operations, usually with high impact. | User administration, changing security configuration. |

Entitlement names and semantics can differ across an IdP, SaaS apps, databases, and internal applications. Therefore, membership in a group named `Admin` is insufficient to infer actual permissions; you must check **how the target application maps groups to permissions**.

## 3. Where Are Permissions Decided in an IAM Architecture?

IAM connects multiple systems, each with distinct responsibilities:

- **HR / partner source system (HRIS, contractor management):** supplies employment status, department, manager, contract type, and authoritative attributes.
- **IdP – Identity Provider:** manages identities, authentication, groups, and may issue claims/roles for authorization.
- **SSO:** lets applications consume authentication outcomes from the IdP; does not by itself validate every operation on data.
- **SCIM / provisioning:** syncs accounts, attributes, and group memberships where supported by the application; does not automatically enforce all fine-grained authorization policies.
- **Application or API service:** checks permissions **at the point of operation**, using real resource state, business rules, and trusted context.
- **Audit / IGA / PAM systems (if present):** manage request workflows, approvals, reviews, privileged access elevation, and traceability.

```mermaid
flowchart LR
    HR[HRIS / partner source] -->|Roles and status| JML[JML Orchestrator]
    JML -->|Provision/remove groups, accounts| IDP[IdP]
    IDP -->|SSO, auth tokens| APP[Application / API]
    JML -->|SCIM or API| APP
    APP -->|Resource request| PEP[Policy Enforcement Point]
    PEP -->|Subject, action, resource, context| PDP[Policy Decision Point]
    PDP -->|ALLOW / DENY| PEP
    PEP -->|Decision and outcome| AUDIT[Audit log]
    JML --> AUDIT
```

In policy architecture, the **PEP** (*Policy Enforcement Point*) intercepts and enforces whether an action proceeds; the **PDP** (*Policy Decision Point*) evaluates policies. This is a logical separation of responsibilities: both can reside inside the same application rather than being two separate services.

**Crucial rule:** authorization checks must happen on the backend or at a trusted enforcement point. Hiding an "Approve" button in the UI does not prevent a user from sending a direct HTTP request to the approval API.

## 4. Three Core Principles for Granting Right Access

### 4.1. Least Privilege

Every human or workload holds only the permissions required for its specific job. For example, a reporting export job needs **read access to reporting data**, not permission to drop entire tables or modify authorization policies.

When defining permissions, consider at least:

1. **Action:** read, create, update, delete, approve, export, administer.
2. **Resource:** invoices, customer records, repositories, namespaces, buckets.
3. **Scope:** project, tenant, department, environment, record subset.
4. **Duration:** standing baseline access vs. time-bounded on-demand access.
5. **Conditions:** employment status, approval, sensitivity level, monetary limit, separation of duties.

Least privilege does not mean "everyone must request permission every minute." Routine baseline access can be modeled through standard roles; rare or sensitive privileges should require approval and automatic expiration.

### 4.2. Default Deny

When policy cannot positively identify the subject, resource, action, or context, the safe default is **deny**. For example, an invoice read request missing a valid tenant must not fall back to allowing access across all tenants.

For systems combining multiple rules, explicitly define precedence and conflict resolution (*deny overrides*, *permit overrides*, or another model). Never assume all IAM platforms share the same precedence rules.

### 4.3. Separation of Duties

No single person should independently execute an entire abuse-prone workflow. For instance, the person who creates a new vendor must not also be the sole approver of payments to that vendor.

Two common forms exist:

- **Static separation of duties:** prohibits one subject from holding two conflicting roles simultaneously, such as `PAYMENT_CREATOR` and `PAYMENT_AUDITOR` within a defined scope.
- **Dynamic separation of duties:** a person may hold related roles, but cannot approve **the specific transaction they created**.

Separation of duties must be enforced at the decision point, not merely in the role-assignment UI.

## 5. RBAC: Role-Based Access Control

**Role-Based Access Control (RBAC)** bundles permissions into roles and assigns roles to subjects. Instead of granting individual permissions per employee, the organization assigns one or more roles aligned with job duties.

Example:

| Role | Permissions | Typical Assignee |
| --- | --- | --- |
| `FINANCE_READER` | View lists and details of authorized invoices. | Finance support staff. |
| `FINANCE_EDITOR` | View, create, and edit draft invoices. | Data entry staff. |
| `FINANCE_APPROVER` | View and submit invoice approval actions. | Designated approvers. |
| `IAM_ADMIN` | Administer identities and policies within scope. | Authorized IAM operations staff. |

Holding `FINANCE_APPROVER` **does not automatically permit approving every invoice**. The application must still verify tenant, approval limit, ownership, and separation-of-duties rules.

#### Controlled RBAC Design Practices

- **Design around job responsibilities:** avoid blanket roles like "full department access."
- **Limit direct per-user permission grants:** use owner-backed roles/groups for easier review, while documenting exceptions when unavoidable.
- **Define role scope explicitly:** `PROJECT_ADMIN` in project A is not equivalent to global system administrator.
- **Manage role lifecycle:** define who can approve changes, who owns the role, review cadence, and retirement criteria.
- **Watch for role explosion:** do not create a new role for every combination of department, region, project, and product when attributes can express those constraints.

A frequent mistake is assigning an "admin" group to quickly resolve a missing-permission ticket. This leads to accidental privilege escalation that persists long after the incident ends.

## 6. ABAC: Attribute-Based Access Control

**Attribute-Based Access Control (ABAC)** evaluates attributes of the subject, resource, action, and environment rather than relying solely on role names.

| Attribute Category | Examples | Trusted Source |
| --- | --- | --- |
| Subject | `department`, `employmentStatus`, `tenantId`, `clearanceLevel`. | HRIS, IdP, or controlled attribute store. |
| Resource | `ownerId`, `tenantId`, `classification`, `amount`. | Authoritative business database. |
| Action | `read`, `edit`, `approve`, `delete`. | API/router and permission model. |
| Environment | Time, session state, step-up authentication status. | Verified authentication/policy infrastructure. |

Example policy for reading confidential documents:

```text
ALLOW when:
    subject.status == ACTIVE
    AND subject.tenantId == document.tenantId
    AND subject.department == document.owningDepartment
    AND subject.clearanceLevel >= document.classificationLevel
    AND action == "read"
    AND session.authenticationAssurance meets required level

Otherwise: DENY
```

This is a policy specification, not standard executable code. Classification ordering must be explicitly defined in the system; never perform arbitrary lexicographical comparisons on strings like `CONFIDENTIAL` and `PUBLIC`.

**Strengths of ABAC** include fine-grained condition expression and reduced role sprawl. **Challenges** include governing attribute sources, data freshness, policy complexity, and explaining why a request was denied. If a user can self-edit their `department` attribute, ABAC ceases to be trustworthy.

### Combining RBAC + ABAC

In practice, systems often combine:

- **RBAC** to check whether someone holds a baseline business capability, such as invoice approval.
- **ABAC** to constrain which tenant's invoices, what monetary limits, and what document states apply.
- **Relationship-based checks** when determining whether someone is the project manager or assigned handler for a record.

This combination allows relatively stable job roles while protecting resources at fine granularity.

## 7. Authorization Checks at API and Resource Levels

An application may properly gate the "view invoice" API by role, yet still leak data if it fails to check which **specific** invoices belong to the caller's scope. This is the classic **Broken Object Level Authorization (BOLA)** or **Insecure Direct Object Reference (IDOR)** vulnerability.

For example, a tenant A user calls:

```http
GET /api/invoices/INV-TENANT-B-77
Authorization: Bearer <access-token>
```

If the backend only verifies a valid token and the `FINANCE_READER` role, the user can read tenant B's invoice. Hard-to-guess IDs do not substitute for authorization checks.

A conceptual secure implementation flow:

```text
function approveInvoice(token, invoiceId):
    claims = verifyAccessToken(token)
    actor = loadTrustedSubject(claims.issuer, claims.subject)
    invoice = loadInvoiceById(invoiceId)

    if actor is absent OR actor.status != ACTIVE:
        DENY
    if invoice is absent:
        return NOT_FOUND

    if actor.tenantId != invoice.tenantId:
        DENY
    if "invoice:approve" not in effectivePermissions(actor):
        DENY
    if actor.approvalLimit < invoice.amount:
        DENY
    if invoice.createdBySubjectId == actor.id:
        DENY
    if invoice.status != PENDING_APPROVAL:
        DENY

    approveAtomically(invoice, actor.id)
    audit(actor.id, "invoice:approve", invoice.id, "SUCCEEDED")
```

**Implementation requirements:**

- `actor` is loaded from the verified identity and trusted attribute sources; **never accept roles, tenant, or approval limits from the request body** if the client can alter them.
- Token verification must validate signature, issuer, audience, expiration, and protocol-specific bindings.
- Both endpoint-level **and** object-level permissions must be checked.
- Where data or state can change concurrently, condition checks and updates must be atomic within a transaction or equivalent mechanism to prevent *time-of-check/time-of-use* races.
- APIs must enforce equivalent authorization policies on **list, view, edit, and bulk export** endpoints—not only approval actions.
- Error responses should avoid leaking the existence of out-of-scope resources; error-return strategy may depend on product policy.
- Server-side authorization also matters when a client submits a background job: the executing worker must carry an authorized context and perform proper checks.

## 8. How Do Permissions Change Across Joiner–Mover–Leaver?

### 8.1. Joiner: Granting Initial Role-Based Access

When someone joins, the goal is to establish a **justified baseline permission set**. The workflow typically includes:

1. Receive a joiner event from the authoritative source after identity proofing.
2. Determine the subject category: employee, contractor, intern, partner, or workload.
3. Map job duties and attributes to approved baseline roles/entitlements.
4. Grant sensitive permissions only after additional controls: resource owner, manager, mandatory training, or business approval as required.
5. Sync accounts/groups to applications via SCIM or APIs; verify actual permissions in target systems.
6. Log the request source, policy, approver, grant timestamp, and expiration.

For instance, a new support agent only needs permission to read assigned tickets and reply to customers. Exporting all customer data or modifying billing systems should require a separate request with explicit justification.

### 8.2. Mover: Transitioning Permissions on Role Change

**Mover is the stage most prone to privilege creep.** Suppose Nam transfers from customer support to operations. If IAM simply adds `OPERATIONS_OPERATOR` while leaving `SUPPORT_EXPORT_ALL` intact, Nam gains a combined privilege set neither role individually requires.

A complete Mover workflow should:

1. Consume the role, unit, manager, or contract-type change event.
2. Compute **desired permissions after the change** from roles, attributes, and active approvals.
3. Compare against **current effective permissions** across the IdP and applications.
4. Revoke permissions no longer needed; update groups, scopes, credentials, and in-app permissions.
5. Grant new permissions per policy, handling time-bounded exceptions if a handover period is needed.
6. Reconcile post-conditions and store evidence that old permissions were removed.

Legitimate **handover windows** sometimes occur. Old access may be retained temporarily with owner approval, narrowed scope, and automatic expiration. Temporary exceptions must never become standing permissions.

### 8.3. Leaver: Revoking All Related Access

When a relationship terminates, all invalid access must cease; scope includes **roles, groups, entitlements, application accounts, local permissions, sessions, tokens, and personal keys**.

| Access Layer | Action to Verify on Leaver |
| --- | --- |
| IdP and SSO | Disable login, revoke sessions and tokens as supported. |
| SaaS / internal apps | Deprovision via SCIM/API and confirm state in target applications. |
| Groups / roles / ACLs | Remove group memberships, direct grants, and inherited permissions. |
| Privileges | Revoke admin rights, emergency roles, or temporary access. |
| Non-SSO credentials | Revoke PATs, personal API keys, SSH keys, and local credentials in scope. |
| Owned resources | Transfer ownership, data, and responsibilities via approved workflows. |

**Clear distinction:** a disabled account in the IdP does not prove permissions in every target system have lost effect. For example, an independently created Personal Access Token may remain usable until explicitly revoked via the application's mechanism.

## 9. Effective Permissions Can Exceed What One List Shows

When calculating **effective permissions**, every grant path must be accounted for:

```mermaid
flowchart TD
    U[Subject] --> D[Direct grants]
    U --> G[IdP / application groups]
    G --> N[Nested groups or inherited roles]
    U --> T[Temporary entitlements]
    D --> E[Effective permissions]
    N --> E
    T --> E
    E --> C[Apply resource conditions and DENY policies]
    C --> A[Actual access decision]
```

This is a conceptual diagram: not every system supports nested groups or identical DENY precedence. Some apps store local roles independently of the IdP; others rely on claims inside access tokens that do not update immediately upon group removal. Understand **sync latency, token lifetimes, and permission refresh mechanics** per system.

### Example of Indirectly Granted Permissions

Huong belongs to group `team-product`. That group holds role `project-editor`, which grants edit access to project X settings. Reviewing only **directly assigned** permissions on Huong would lead an auditor to wrongly conclude Huong cannot modify project settings.

Consequently, a sound access review must expose the **lineage to effective permissions**: subject → group → role → permission → resource scope. Each link should have an owner and approval basis.

## 10. Privileged, Temporary, and Service Account Access

### 10.1. Privileged Access Management and JIT

Infrastructure, database, or IAM admin accounts carry high blast radius. Controls can combine:

- **JIT (Just-in-Time):** grant privileges only on valid request, expiring automatically afterward.
- **JEA (Just Enough Access):** restrict session capabilities to the specific task.
- **MFA / step-up authentication:** additional verification before sensitive operations.
- **Approval and recording:** capture purpose, approver, resource, timing, and outcome.
- **Break-glass:** emergency mechanism with tight constraints, alerts, post-audit, and revocation process.

No single model fits every organization. JIT is only secure when expiration is genuinely enforced and active sessions/credentials are handled accordingly.

### 10.2. Service Accounts and Workload Identities

Automated services also require **right access**. A backup job may need read access to sources and write access to the backup repository; it does not need IAM admin rights or permission to delete all cluster workloads.

Each non-human identity should have:

- **An accountable owner** and documented business purpose.
- **Precise scope**: environment, workload, resources, permissions.
- **Appropriate authentication**: prefer short-lived credentials or federation/workload identity where infrastructure supports it.
- **Environment isolation**: avoid using production-privileged credentials in development environments.
- **Change/revocation procedures** when the service retires, changes owner, or experiences a secret leak.

Sharing one admin-level API key across multiple microservices is an anti-pattern. If leaked, tracing which service sent a request and revoking the key without disrupting the whole platform becomes difficult.

### 10.3. Service Accounts Are Not User Accounts

For human accounts, roles typically stem from HR relationships. For service accounts, entitlements must stem from **workload duties**, owner, deployment target, and operational policy. Never assign employee roles or use personal accounts to run long-lived jobs.

## 11. End-to-End Access Governance from Request to Audit

A sound IAM system operates a closed-loop control cycle:

```mermaid
flowchart LR
    R[User / system requests access] --> V[Check policy and SoD conflicts]
    V --> P[Risk-based approval]
    P --> G[Provision entitlement / role]
    G --> C[Verify permissions in target app]
    C --> A[Periodic audit and access review]
    A -->|No longer needed / expired| X[Revoke]
    A -->|Still valid| C
```

Each link must be clearly designed:

**Access request.** Specify subject, resource, action, business justification, scope, duration, and ticket/reference.

**Approval.** Route to an authority aligned with risk: manager, data owner, resource owner, or privileged access team. Submitting a request does not equate to approval.

**Provisioning.** Apply via group/role/policy and record the decision; where target apps lack automation, track manual fulfillment tasks.

**Verification.** Read back state in the target application or check post-conditions. An API call returning success does not always mean the policy took effect immediately.

**Review.** Periodically ask resource owners whether access is still needed, focusing on sensitive privileges, dormant accounts, exceptions, and role transfers.

**Revocation.** Enforce expirations, revocations, and Leaver events, then reconcile effective permissions.

### Who Should Be Accountable?

| Governance Role | Typical Responsibility |
| --- | --- |
| **HR / authoritative source** | Maintain accurate employment status, position, unit, and work relationship. |
| **Manager** | Confirm business need and duty changes. |
| **Data / resource owner** | Decide access scope commensurate with sensitivity. |
| **IAM team** | Operate grant/revoke workflows, role catalog, synchronization, reconciliation, and evidence. |
| **Application team** | Enforce backend authorization, confirm local state, and protect APIs. |
| **Audit / risk** | Assess control effectiveness, exceptions, and policy drift. |

Exact boundaries depend on organizational structure; the table's aim is to prevent situations where **nobody is accountable for access lingering in a system**.

## 12. End-to-End Example: Role Transfer and Privilege Creep Risk

Suppose Binh works in customer support in tenant A. Six months later, Binh transfers to finance within the same tenant. The environment uses HRIS, IdP, SCIM, and two apps: ticketing and finance.

### Permission States Over Time

| Point in Time | Required Permissions | Permissions to Handle | Desired Outcome |
| --- | --- | --- | --- |
| **Joiner** – customer support | `ticket:read-assigned`, `ticket:reply`. | Grant no finance access. | Operates only on assigned tickets. |
| **Mover** – to finance | `invoice:read`, `invoice:create-draft` in tenant A. | Remove support group and ticket export rights if no longer needed. | Has new job permissions, retains no old ones. |
| **Temporary approval duty** | `invoice:approve` up to 50M limit, valid seven days. | Require approval, check SoD. | Cannot approve self-created invoices; expires after seven days. |
| **Leaver** | No work permissions remain. | Remove roles, groups, tokens, app permissions, and local accounts. | All systems confirm revocation. |

Upon transfer, the IdP removes the `support-agent` group. However, the ticketing app holds a local `supervisor` role granted manually to Binh during an urgent support surge. Because this role is not synced via SCIM, it persists.

Checking only IdP groups misses this local permission. Reconciling effective permissions between the IdP and apps reveals Binh can still export all tickets. The owner must decide to revoke it or issue a new time-bounded exception.

This example demonstrates the need to govern **every grant path**, especially manual exceptions.

## 13. Metrics and Evidence to Verify "Right Access"

### 13.1. Audit Questions That Should Be Answerable

1. For every entitlement, **who owns it** and which job function requires it?
2. Can any grant be traced to its request, policy, and approver?
3. Do the subject's effective permissions reflect their **current role**, or do old Mover-era roles linger?
4. How many unused entitlements, direct grants, out-of-catalog permissions, and overdue exceptions exist?
5. Has revocation been **confirmed by the target application**?
6. Does the system check roles at the endpoint **and** permissions on the exact data object?
7. Do admin accounts, service accounts, JIT elevation, and break-glass access have an owner, reason, and timestamps?

### 13.2. Operational Metrics

| Metric | Meaning | Usage |
| --- | --- | --- |
| **Access with valid owner/approval rate** | Share of entitlements traceable to an owner and grant basis. | Identify unowned access. |
| **Mover cleanup completion rate** | Role-transfer events with confirmed removal of unneeded access / total events. | Measure privilege creep risk. |
| **Revocation latency** | Time from mandatory revocation point to target confirmation of removal. | Track risk exposure window. |
| **Overdue exception count** | Special grants past their expiration date that remain active. | Prioritize risk remediation. |
| **Access review completion rate** | In-scope access attested and remediated by owners. | Measure governance quality, not mere click-approvals. |
| **SoD violation count** | Unresolved conflicting role or action combinations. | Detect fraud and abuse risk. |

Metrics must specify **denominator, data source, cutoff time, and definition of "complete"**. In particular, "revocation command sent" differs from "application confirmed access removed."

### 13.3. Logs to Retain

A grant, usage, or revocation decision should capture enough detail for investigation:

- **Who:** stable subject ID and acting/on-behalf-of principal.
- **What:** entitlement/permission, action, resource, and scope.
- **Why:** policy, business justification, ticket/approval.
- **When:** request, effective, expiration, and revocation timestamps.
- **Where:** target application, tenant, environment.
- **Outcome:** allow/deny, provisioning success/failure, verification result.
- **Correlation:** request ID, event ID, or correlation ID linking systems.

Logs should use identifiers and reference IDs rather than full passwords, access tokens, or secrets. Log access and retention periods must align with data protection policies.

## 14. Common Mistakes

| Mistake | Why It Is Dangerous | Remediation |
| --- | --- | --- |
| Checking only SSO login | Valid users can still access out-of-scope data. | Enforce authorization at the API and per resource. |
| Trusting role/tenant from request body | Clients can assert elevated privileges. | Load attributes from trusted server-side sources. |
| Granting `ADMIN` as a quick fix | Creates privileges beyond job scope. | Design least-privilege roles, JIT, and time-bounded exceptions. |
| Mover only adds new roles | Accumulates legacy permissions. | Recompute desired access and remove invalid entitlements. |
| Reviewing only direct roles | Misses permissions via nested groups/inheritance. | Compute effective permissions and full grant lineage. |
| Treating SCIM success as sufficient | Local roles, sessions, and API keys may remain active. | Reconcile state in each target system. |
| Not applying SoD per transaction | Creators can approve their own transactions. | Check business conflicts at operation time. |
| Sharing admin credentials across services | Overly broad access, hard to trace and revoke. | Give each workload its own identity and permissions. |
| Lacking scheduled access reviews | Stale access remains active indefinitely. | Automate review campaigns and enforce revocation outcomes. |

## 15. Case Exercises

**Case A – Right Role, Wrong Resource.** Mai holds `FINANCE_READER` in tenant A, calls the API for a tenant B invoice, and receives the data. What control is missing?

**Hint:** The backend lacks object- and tenant-level authorization checks. The role only governs action type; the system must verify the subject's relationship to the specific invoice and enforce the same scope on list/export endpoints.

**Case B – Mover with Residual Access.** Tuan moves from support engineer to the product team. IAM adds new groups but leaves direct SSH access to production support hosts intact. What is a sustainable fix?

**Hint:** Compute the delta between current permissions and desired permissions from the new role; review direct grants, groups, and in-app permissions; revoke unneeded access and document a time-bounded handover exception if genuinely required.

**Case C – Approval Rights and Separation of Duties.** A team lead has `FINANCE_APPROVER` with a 100M limit. They create a 70M invoice and approve it themselves. Both role and limit are valid. Does this satisfy "right access"?

**Hint:** No. The system must also enforce dynamic SoD: the transaction creator cannot self-approve, regardless of role and limit.

**Case D – Service Account.** A nightly reporting job uses credentials capable of dropping any database. During review, the system owner argues the job "has never used the delete privilege." How should this be handled?

**Hint:** Non-use does not justify unnecessary privilege. Separate the service identity, reduce permissions to required reads and appropriate result writes, rotate credentials via supported methods, and test the job after tightening scope.

## 16. Key Takeaways

**Right access is an authorization decision that is justified, properly scoped, and maintained throughout the work lifecycle.** In the JML model, **Joiner** grants an approved baseline set, **Mover** recomputes target permissions and removes legacy access, and **Leaver** revokes permissions across all systems and verifies the outcome.

**RBAC** answers what role a subject holds; **ABAC** adds attribute and context conditions; **application policies** ensure actions target the right resources. IdP, SSO, and SCIM help with authentication, binding, and synchronization, but **backend enforcement points alongside reconciliation, reviews, and auditing** ultimately determine whether access is truly appropriate.

A useful self-check for any IAM design is: **Who may do what, on which resource, under what conditions, for what reason, for how long, and what evidence proves the access was properly granted or revoked?**
