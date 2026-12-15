# What Is Authorization in IAM Identity Lifecycle Management?

**Authorization** (*access control / permission granting*) is the process of determining **whether a subject is permitted to perform a specific action on a specific resource within the current context**. It is the step that protects resources after the system has sufficient evidence about the subject and the request. In **Identity and Access Management (IAM)**, authorization must be tied to the **Joiner–Mover–Leaver (JML)** identity lifecycle: granting access when work begins, updating access when roles change, and revoking access when the relationship ends.

For example, Lan has successfully signed in using SSO and MFA. Lan is allowed to read tickets belonging to her support team, but **is not allowed to export company-wide customer data**. The system authenticates who Lan is, while authorization policies decide each permitted operation. A successful sign-in **does not automatically grant permissions**.

## 1. Distinguishing Authentication, Authorization, and Accounting

| Activity | Question | Example |
| --- | --- | --- |
| **Identity proofing** | Is the registrant truly the claimed subject? | Verifying a new employee against HR records |
| **Authentication (AuthN)** | Who controls the sign-in method? | IdP verifying a passkey/MFA |
| **Authorization (AuthZ)** | What is this subject allowed to do, on which resource, and when? | Allowing reading tickets in project A |
| **Accounting/Auditing** | Who requested, decided, and performed what? | Logging deny decisions and API requests |
| **Provisioning** | Which accounts, groups, and entitlements are granted in target systems? | SCIM creating an account and assigning groups |
| **Deprovisioning** | Revoking accounts/permissions when there is no longer a valid basis? | Removing a finance role after a Mover event |

**Authorization is not synonymous with OAuth**, even though OAuth 2.0 is often called an authorization protocol. OAuth helps a client obtain delegated access to resources within a granted scope; **the resource server still needs to evaluate scopes, the subject, the action, the resource, and local policies**. An **OIDC ID token** is used for authentication information of the client/RP, not as a license to call every API.

## 2. Components of an Authorization Decision

At minimum, an authorization decision needs to describe:

- **Subject:** employee, partner, workload, service account, or other actor.
- **Action:** `read`, `create`, `update`, `approve`, `delete`, `export`...
- **Resource:** ticket, invoice, employee record, API, database table, or business object.
- **Context:** tenant, project, timestamp, account status, MFA assurance level, device posture, location, and applicable risk.
- **Policy:** rules defining when a request is permitted or denied.
- **Decision:** `Permit`, `Deny`, or another state depending on the policy system; the application must define safe handling behavior.
- **Enforcement:** an enforcement point capable of blocking the request, not merely showing/hiding buttons in the UI.

Example representation of a request:

```json
{
  "subject": {
    "identityId": "EMP-2084",
    "lifecycleStatus": "active",
    "roles": ["support-reader"],
    "tenantId": "company-a"
  },
  "action": "read",
  "resource": {
    "type": "ticket",
    "id": "T-782",
    "tenantId": "company-a",
    "assignedTeam": "support-north"
  },
  "context": {
    "requestedAt": "2026-11-23T03:00:00Z"
  }
}
```

This is illustrative data, not a mandatory JSON standard. Applications must never blindly trust `roles`, `identityId`, or `tenantId` fields sent by the client; they must be retrieved or verified from trusted sources.

## 3. Authorization Processing Flow in a System

```mermaid
flowchart TD
    A[Client sends resource request] --> B[PEP validates session or access token]
    B --> C{Valid credential and matching audience?}
    C -->|No| D[Deny and record appropriate audit log]
    C -->|Yes| E[Collect subject, action, resource, context]
    E --> F[PDP evaluates policy and entitlements]
    F --> G{Decision is Permit?}
    G -->|No or uncertain| D
    G -->|Yes| H[PEP enforces constraints and accesses resource]
    H --> I[Record audit result]
```

A common architecture uses the following concepts:

| Component | Role |
| --- | --- |
| **PEP — Policy Enforcement Point** | Intercepts requests and enforces decisions, such as an API gateway/endpoint/backend |
| **PDP — Policy Decision Point** | Evaluates rules and returns a decision |
| **PIP — Policy Information Point** | Provides trusted attributes such as roles, JML status, and resource owner |
| **PAP — Policy Administration Point** | Manages and publishes approved policies |

Not every system deploys these four components as four separate services. A small application may contain them within the same backend, yet still needs **logical separation of responsibilities** for testing, auditing, and updating policies.

**Fail closed:** when permissions cannot be verified or the policy service encounters an error, sensitive actions should be denied or routed to a pre-designed fallback mechanism rather than automatically permitting everything. At the same time, errors must be monitored so legitimate users do not suffer prolonged disruption without an operational mitigation plan.

## 4. Common Authorization Models

| Model | Decision Basis | Strengths | Limitations |
| --- | --- | --- | --- |
| **RBAC** | Roles assigned to the subject | Easy to administer permissions by job/position | Role explosion, overly broad permissions |
| **ABAC** | Attributes of subject, resource, action, and environment | Expresses flexible scopes | Requires trusted, fresh attribute data |
| **ReBAC** | Relationships between entities | Suitable for sharing by owner, group, project | Deep relationships and policies can become complex |
| **ACL** | List of subjects/groups and permissions on a resource | Suitable for specific files/resources | Difficult to administer at large scale |
| **DAC** | Resource owners can grant permissions per the model | Flexible for collaboration | Risk of sharing beyond organizational policy |
| **MAC** | Labels/classifications and centralized policy | Suitable for tightly controlled environments | Less flexible for custom needs |

In enterprise IAM, **RBAC and ABAC are often combined**. RBAC may determine that Lan is a support staff member; ABAC restricts Lan to viewing only tickets in the same tenant and assigned team. An entitlement may be represented in an IdP group, an Active Directory security group, or a local application role; **a group name is not proof of effective permission in every system**.

## 5. Example of a Combined RBAC and ABAC Policy

```text
PERMIT read_ticket IF
    subject.lifecycle_status == "active"
    AND "support-reader" IN subject.effective_roles
    AND subject.tenant_id == resource.tenant_id
    AND resource.assigned_team IN subject.authorized_teams
ELSE DENY
```

This is **pseudocode**, not the syntax of SCIM, OIDC, or a specific policy engine. In real implementations, comparisons must run **server-side** with verified subject/resource values; never trust a `tenant_id` parameter freely modified by the user.

For example, if Lan changes `ticketId=T-782` to `ticketId=T-783` in the URL, the API must still verify whether Lan has permission on **T-783**. Checking `role=support-reader` first and then allowing any ID to be read is a **Broken Object Level Authorization (BOLA/IDOR)** flaw.

**Principle:** check the right action and the right object at **every access point**, not only on the screen before opening a feature.

## 6. Role, Entitlement, Permission, and Scope

These terms are easily confused and used interchangeably:

- **Permission:** capability to perform an action on a resource type or object, e.g., `invoice.approve`.
- **Role:** a set of permissions managed as a unit, e.g., `finance-approver`.
- **Entitlement:** rights/permissions granted in a specific system, which may be a group, role, ACL, or license.
- **Scope (OAuth):** scope granted to an access token/client under the contract with the authorization server and resource server.
- **Claim:** data issued in a token/assertion, valid only within the appropriate trust boundary and freshness window.
- **Policy:** evaluation rule, which may also depend on resource data and context.

**Scope does not automatically guarantee object-level authorization.** An access token with scope `orders:read` only expresses permission to read orders within the protocol-granted scope; the API must still check which orders belong to the permitted tenant or subject.

Similarly, **an OIDC ID token should not be used as a bearer credential for APIs**. For APIs, the server must validate the proper access token type, issuer, audience, expiration, and applicable constraints.

## 7. Joiner Lifecycle: Granting Access with a Valid Basis

When a new employee joins an organization, HRIS information and the **identity proofing** process establish identity, department, effective date, and employment relationship. IAM/IGA computes **desired entitlements** per policy, then provisions them to AD, the IdP, or target applications.

Illustrative flow:

1. Verify the Joiner event from an authoritative source and a stable identity ID.
2. Determine baseline roles for the position and ABAC conditions such as tenant, branch, and project.
3. Assign owners/data owners for sensitive permissions and perform policy-based approvals.
4. Create accounts and update groups/entitlements via **SCIM**, connectors, or application APIs.
5. Activate at the exact effective time; an account created early must not necessarily be allowed to sign in early.
6. Read back state in target applications and test both permitted permissions and prohibited actions.
7. Record audit trails of approval, policy version, grant timestamp, and outcome.

**Least privilege** means granting only the level of access necessary for job duties, rather than defaulting every Joiner to `admin` to "avoid generating support tickets."

## 8. Mover Lifecycle: Adding New Permissions and Removing Old Ones

When an employee changes roles, IAM must recompute access state from scratch based on roles, ABAC conditions, and still-valid exceptions. Simply updating `department` or adding new groups can cause **privilege accumulation**.

| Before Mover | Desired After Mover | Drift to Eliminate |
| --- | --- | --- |
| `finance-reader` | `analytics-reader` | Finance group still assigned |
| `invoice-approver` | No longer approves invoices | Local ERP role still persists |
| Project A scope | Project B only | Project A ACL not removed |
| Standard MFA | Step-up for sensitive new permissions | Application does not check assurance |

For example, Ha transfers from Finance to Analytics. The IdP removes the Finance group, but the ERP stores the invoice-approval role directly on Ha's account. **SSO still authenticates Ha properly**; the flaw lies in target authorization/provisioning. The entitlement must be deprovisioned in the ERP, and the `approve_invoice` operation must be verified as denied.

During handover periods, **approved temporary permission exceptions** may exist. Exceptions require an owner, justification, scope, and expiration date; old permissions must not remain indefinitely.

## 9. Leaver Lifecycle: Revoking Effective Access

When employment or a contract ends, authorization must reflect the **no longer eligible** status. However, disabling the account in the IdP/AD does not always revoke all permissions in applications.

| Layer | Action After Leaver | Must Verify |
| --- | --- | --- |
| IdP/SSO | Block new sign-ins, handle IdP sessions | No further valid authentications issued |
| App account | Disable/deprovision via SCIM/connector/API | Account can no longer access the app |
| Group/role/ACL | Remove direct and inherited permissions without basis | Effective entitlements match policy |
| Session/cookie | Revoke or enforce status checks per policy | Old sessions cannot exercise unauthorized permissions |
| Refresh/access token | Revoke where supported, control TTL and enforcement | APIs do not accept invalidated permissions |
| API key/service credential | Revoke or rotate related secrets | No remaining independent access path |

**A self-contained JWT may still be accepted by an API until it expires** if the API has no mechanism to check revocation or current status. Therefore, "Leaver complete" must be evaluated by **actual access capability** and readback results, not solely by workflow status.

## 10. How IdP, SSO, SCIM, and Authorization Work Together

```mermaid
flowchart LR
    HR[HRIS / relationship source] --> IGA[IAM / IGA: desired entitlements]
    IGA --> SCIM[SCIM / connector]
    SCIM --> APP[Accounts and roles in application]
    IDP[IdP: AuthN / MFA / SSO] --> APP
    APP --> PEP[PEP: inspects request]
    IGA --> PDP[PDP: RBAC/ABAC policy]
    PDP --> PEP
    PEP --> DATA[Protected resource]
    PEP --> AUDIT[Audit / reconciliation]
    AUDIT --> IGA
```

This diagram is a conceptual model: in practice, the PDP may reside inside the application, the IdP may read attributes from AD, and applications may use multiple entitlement sources.

**OIDC/SAML authentication does not replace SCIM provisioning; SCIM provisioning does not enforce authorization on its own; RBAC/ABAC does not replace AuthN.** All three layers must align with the JML state to prevent residual permissions.

## 11. Controlling Tenants, Resource Ownership, and Sensitive Data

Authorization must check **data boundaries**, not just functionality. A partner with the `order-reader` role must not read orders belonging to other partners.

Example:

```text
PERMIT read_order IF
    subject.partner_id == resource.partner_id
    AND resource.contract_id IN subject.active_contracts
    AND "order-reader" IN subject.roles
    AND subject.status == "active"
ELSE DENY
```

In implementation, tenant/resource ownership must be derived from server-side data rather than relying on the client sending the right value. For list queries, data must be filtered directly in the query or in a policy-enforcing data layer; **never fetch all records and merely hide them in the UI**.

Beyond object-level access, **field-level authorization** is needed: a user may view order details but must not see national ID numbers or sensitive fields. For update operations, prevent **mass assignment** that lets a client modify fields only admins are allowed to change.

## 12. Service Accounts and Workload Identity

Authorization is not only for human users. A **service account / workload identity** may call APIs on a schedule, process queues, or exchange system data.

Policies must specify:

- Which workload is authenticated, from which environment, and managed by which owner.
- Which APIs/resources may be called, with what audience, scope, and least privilege.
- How short-lived credentials, certificates, or workload identity federation are managed.
- Whether tenant, namespace, project, or production environment restrictions are required.
- How credentials are rotated/revoked, owners changed, and identities deprovisioned when the workload retires.

Never use an employee's long-lived personal access token to run production jobs. When the person who created a job leaves the company, revoke that **individual's administrative permissions**, transfer workload ownership, and evaluate credentials; do not blindly delete a running workload without knowing its dependencies.

## 13. SoD, JIT, and Privileged Access

**Segregation of Duties (SoD)** prevents a single subject from holding conflicting permissions simultaneously, such as both creating and self-approving a payment. **Just-in-Time (JIT) access** enables granting temporary privileges upon an approved request.

| Control | Application | Risk Reduced |
| --- | --- | --- |
| **Least privilege** | Minimal permission set per duty | Unnecessarily broad access |
| **SoD** | Separating creation, approval, and verification of transactions | Fraud or self-approval |
| **JIT privileged access** | Time-bound admin rights with justification and owner | Standing long-lived privileges |
| **Periodic access review** | Owners confirm entitlements are still needed | Stale permissions after Mover |
| **Step-up authentication** | High assurance required for sensitive operations | Risk of weak sessions performing sensitive work |
| **Deny by default** | When no valid decision exists | Implicitly permitted access |

**Step-up MFA does not grant permissions on its own**: a user who just completed stronger authentication must still possess the entitlement and a permit policy for the specific resource.

## 14. Common Authorization Flaws

| Flaw | Example | Prevention |
| --- | --- | --- |
| **BOLA/IDOR** | Changing `documentId` in the URL to view someone else's document | Per-object permission checks |
| **Broken Function Level Authorization** | Regular user calls `/admin/export` endpoint | Backend action-level permission checks |
| **Cross-tenant access** | Tenant A token accesses tenant B data | Enforce tenant checks in data layer and API |
| **Stale entitlement** | Mover loses role, but old session retains claim | Check current permission state, TTL, and revocation |
| **Privilege escalation** | User submits `role=admin` when updating profile | Never trust client-modifiable attributes |
| **Group nesting blind spot** | Missing permissions inherited via nested groups | Reconcile effective permissions and ACLs |
| **Fail-open** | PDP errors cause application to allow requests through | Default deny policy and approved fallback |
| **Overly broad OAuth scope** | Service token has broader scope than needed | Minimal scope and audience |
| **Orphan account** | No owner remains, yet role stays active | Reconciliation and JML deprovisioning |

UI checks are insufficient: hiding a "Delete" button is only a UX measure; **the backend must reject the delete request if the subject lacks permission**. Moreover, policies must be tested with realistic data; having the right role with a broken resource filter still leaks data.

## 15. Systematic Policy Design and Testing

An authorization governance process should include:

1. **Define resources and actions:** catalog APIs, object types, and sensitive fields.
2. **Identify sources of truth:** HR/JML for relationship status, IAM for entitlements, data owners for project access.
3. **Author policies with owners:** state permit/deny conditions, exceptions, effective dates, and versions.
4. **Choose enforcement points:** backend, API gateway, database policy, or service mesh as appropriate; avoid relying solely on UI.
5. **Test both permit and deny:** same/different tenant objects, authorized/unauthorized subjects, and resources transferred between owners.
6. **Test lifecycle changes:** Joiner before start date, Mover changing roles, Leaver with lingering old sessions.
7. **Deploy and observe:** monitor decisions, PDP/PIP errors, policy changes, and access incidents.
8. **Reconcile periodically:** compare desired entitlements against observed entitlements in target applications.

Example test matrix:

| Subject | Action | Resource | Expected |
| --- | --- | --- | --- |
| Active Support | Read | Ticket in same team/tenant | Permit |
| Active Support | Read | Ticket in another tenant | Deny |
| Active Support | Export all | All customer data | Deny |
| Moved-out Finance | Approve | Old invoice | Deny |
| Leaver with old cookie | Read | Any company ticket | Deny |
| Read-only service account | Delete | Production report | Deny |

Do not assume **Permit** cases always succeed if other secondary conditions are missing; this matrix illustrates a hypothetical policy to show how to test along **subject–action–resource–context**.

## 16. Audit, Reconciliation, and Quality Measurement

Important logs include **subject/account ID**, action type, resource (per data handling rules), policy version, permit/deny decision, timestamp, system/tenant, correlation ID, and source of permission change. For sensitive data, avoid logging full record contents. **Never log access tokens, refresh tokens, cookies, or private keys** in standard logs.

Metrics to track:

- **Excess entitlement count:** target permissions exceeding desired permissions.
- **Mover residual access:** old-role permissions not yet revoked.
- **Leaver time to deny:** time from termination event until actual access is denied.
- **Policy coverage:** percentage of APIs/resources with backend authorization checks.
- **Cross-tenant negative tests:** results of cross-tenant access test attempts.
- **SoD violation count:** unresolved conflicting permissions.
- **Orphan/ownerless entitlement:** permissions lacking a trusted identity or owner.
- **Access review completion:** entitlements confirmed or revoked on time by owners.

**A 99% account match rate** can still hide a very dangerous residual administrative permission. Results should be stratified by risk and data impact potential.

## 17. Self-Check Scenarios

**Scenario A:** Lan successfully signs in via the IdP using a passkey, but does not have the `finance-approver` role. Can she approve invoices? **No.** Authentication does not create permissions.

**Scenario B:** An API checks the `orders:read` scope, but does not check the tenant of each order. Is this secure enough? **No.** Object-level and tenant-level authorization is required.

**Scenario C:** Ha went through a Mover event; the IdP removed the Finance group, but the ERP still has a directly assigned admin role. Is the process complete? **No.** The entitlement in the ERP must be deprovisioned and read back.

**Scenario D:** A Leaver employee cannot perform a new SSO login, but an old CRM cookie still allows viewing tickets. Is disabling the IdP alone sufficient? **No.** Sessions and permissions in the CRM must also be blocked.

**Scenario E:** The PDP encounters an error, and the application defaults to `Permit` so users are not disrupted. Is this appropriate? **No for sensitive actions.** Fail-closed behavior or a controlled fallback plan is required.

**Scenario F:** A workload has permission to read reports, yet its token is used to delete data. Should it be allowed because the workload is authenticated? **No.** The API must validate the exact scope, action, and resource.

## Key Takeaways

**Authorization** determines **who can do what, on which resource, and in which context**. It differs from authentication and must be enforced at the backend or resource-protection boundary following **least privilege**, **deny by default**, and models such as **RBAC/ABAC**. Within **IAM Joiner–Mover–Leaver**, **IdP/SSO** provides authentication evidence, **SCIM/connectors** synchronize accounts and entitlements, and **authorization, reconciliation, and audit** verify that permissions are truly granted, updated, and revoked. That is how residual access is contained across humans, partners, and service accounts.
