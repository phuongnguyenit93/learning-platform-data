# Role Review in access control and Security Assurance

## 1. Why conduct role reviews?

An invoice-management SaaS platform has the roles **Viewer**, **Accountant**, **Billing Admin**, and **Platform Admin**. Initially, Viewer could only view invoices within its tenant. Over several releases, engineers added report-export rights to Viewer to ship fast. A former user still holding Viewer without active business duties can now bulk-download data. Meanwhile, a technical support account received temporary Billing Admin rights that nobody revoked.

The system might still report “100% of users have assigned roles.” Yet role definitions, embedded permissions, and role assignments may all have drifted out of alignment.

**Role review** is the systematic assessment of whether **access roles**, **permissions granted by roles**, and **role assignments/usage** remain aligned with duties, least privilege, separation of duties, data classification, and current risk.

In the **Access Control** chapter of **SECURITY_SECURITY_ASSURANCE**, role review must be treated as an **evidence-backed security control**. The module’s goal is to establish justified conclusions that systems meet security objectives via risk analysis, requirements, controls, testing, auditing, remediation, and continuous monitoring. Therefore, a role review cycle must never be evaluated merely by “having emailed team leads for confirmation.”

A credible review must answer:

1. **Is the role still needed?** Are business purpose, owner, and scope still accurate?
2. **What permissions does the role grant?** Including inherited rights, nested groups, direct grants, and paths outside RBAC.
3. **Are permissions overly broad?** Do they allow unauthorized actions or create duty conflicts?
4. **Who holds the role?** Are human users, service accounts, vendors, emergency accounts, and other identities appropriate?
5. **What evidence proves review decisions were enforced?** Have revocations, live configs, tests, and change monitoring been verified?

> **Role review is not merely signing off on a list of role names.** It is an evaluation of **duties → roles → effective permissions → owning humans/accounts**, backed by decisions, actions, and post-action verification.

## 2. Distinguishing key terms

| Term | Meaning | Example |
| --- | --- | --- |
| **Identity / principal** | Authenticated identity of a human or entity. | User, service account, workload identity. |
| **Role** | Set of permissions or capabilities grouped by function, per product model. | InvoiceViewer, TenantBillingAdmin. |
| **Permission / entitlement** | Ability to act on a resource or resource group. | READ_INVOICE, EXPORT_INVOICES, MODIFY_REFUND. |
| **Role assignment / membership** | Link between an identity and a role, possibly via groups. | User A belongs to Accounting group holding InvoiceEditor. |
| **Effective access** | **Actually active** rights after computing grant paths, inheritance, conditions, bounds, and denies. | A holds export rights from both role and temporary grant. |
| **Role definition review** | Reviewing whether a role’s design and permissions match objectives/principles. | Viewer must not issue refunds. |
| **Access recertification / user access review** | Reviewing who should continue holding roles/rights in the period. | Employee transferring departments no longer needs BillingAdmin. |
| **Role mining / role engineering** | Analyzing permissions and duties to propose, design, or refine roles. | Splitting BillingAdmin into InvoiceEditor and RefundApprover. |
| **SoD – Separation of Duties** | Segregating duties/privileges with conflict risks. | Refund creator cannot simultaneously approve that transaction. |
| **JML – Joiner, Mover, Leaver** | Managing access when staff join, change roles, or leave. | Revoking old access upon moving from accounting to support. |
| **PAM / JIT / break-glass** | Privileged access management, just-in-time grants, emergency paths. | Granting 30-minute admin access post-approval with audit trail. |

**Role review has two complementary yet distinct scopes:**

- **Review role-to-permission:** what **can this role do**, on which assets, under which conditions?
- **Review identity-to-role:** **who holds this role**, through which path, and is the justification still valid?

Organizations may run separate cycles for these two goals, yet doing only one side leaves gaps. A minimally designed role granted to everyone remains risky; a role assigned to the right people whose embedded rights are overly broad is also risky.

## 3. Where role review sits in the access control model

### Authentication is not authorization

**Authentication** verifies identity via trusted mechanisms. **Authorization** decides which actions that identity may perform on which resources. Roles are one input to authorization, not final proof of valid access.

For example, a valid token carrying `InvoiceViewer` does not prove a user may read **an arbitrary invoice**: Invoice Service must still check tenant, data owner, object status, or other conditions.

### RBAC, ABAC, ReBAC, and direct grants

| Model | How access is decided | What role review must remember |
| --- | --- | --- |
| **RBAC – Role-Based Access Control** | Permissions bind to roles; identities receive roles. | Review role definitions, memberships, hierarchies, and new permission impacts. |
| **ABAC – Attribute-Based Access Control** | Policies depend on principal, resource, action, and context attributes. | Reviewing roles alone is insufficient; examine attributes and policy conditions. |
| **ReBAC – Relationship-Based Access Control** | Rights depend on relationships between identities and objects/groups. | Review relationship paths, inheritance, and object scopes. |
| **Direct grants / ACL** | Rights granted directly to identities or objects. | Such rights can persist even when all role assignments are approved. |
| **PAM/JIT** | Conditional, temporary, or elevated privileges on demand. | Review base privileges, activation ability, approvals, durations, and audits. |

Systems typically **combine multiple models**. For instance, `BillingOperator` grants invoice editing functions, ABAC restricts invoices to active state and tenant, while the database runs under a broadly privileged service account. Reviewing roles solely in the IAM console misses actual data-flow privileges.

### Design principles

- **Least privilege:** grant only permissions needed for defined duties.
- **Need-to-know / purpose limitation:** access only data aligned with purpose and duty when applicable.
- **Default deny:** absent a valid basis to allow, safe default denies.
- **Separation of duties:** reduce risk of one subject executing a full conflicting chain.
- **Accountability:** know who was granted access, who approved, when, why, and how effective access changed.
- **Time-bound access:** temporary privileges should have explicit expiration, renewal, and review criteria.

## 4. Mapping permission relationships before reviewing

In multi-service systems, effective rights often stem from multiple layers:

~~~mermaid
flowchart TD
    A["Identity: staff / service / partner"] --> B["IdP group / direct assignment"]
    B --> C["App role / cloud role"]
    C --> D["Permission / entitlement"]
    D --> E["Authorization policy + tenant/object context"]
    E --> F["Effective action on resource"]
    G["Temporary grant / PAM / break-glass"] --> C
    H["Direct ACL / delegation / nested group"] --> D
    I["Deny rules / conditions / policy changes"] --> E
    J["Evidence: inventory, tests, logs"] -. "Reconcile" .-> F
~~~

This shows why a table with `user_id, role_name` may omit full permissions. When preparing a review, identify:

1. **Identity sources:** IdP, HR, local accounts, workload identities, or third parties.
2. **Role sources:** app DB roles, IdP groups, cloud IAM, PAM, Kubernetes RBAC, or other systems.
3. **Permission sources:** API catalogs, IAM policies, SQL grants, object ACLs, resource policies, and relationships.
4. **Inheritance mechanisms:** nested groups, role hierarchies, role mappings, delegations, direct grants.
5. **Effective conditions:** tenant, environment, time, device, purpose, transaction state, and deny policies.
6. **Alternate access paths:** exports, batches, admin APIs, webhooks, background jobs, break-glass, machine accounts.

**Key point:** understand **effective access** by analyzing grant paths against the live system. No universal simple union rule fits every engine; **explicit denies, permission boundaries, session policies, or object conditions** can make final rights differ from the sum of roles.

## 5. Establishing a role inventory

A role inventory avoids overlooking legacy roles, inherited rights, and unmanaged groups. Each role should hold metadata:

| Field | Role |
| --- | --- |
| **role_id / name** | Stable ID; standardized business/technical naming. |
| **business purpose** | Why the role exists and which legitimate operations it supports. |
| **business owner / role owner** | Who validates business need and is accountable for designed permissions. |
| **system/control owner** | Who maintains technical setup and operates controls. |
| **data classification / scope** | Asset sensitivity, tenants, regions, and environments involved. |
| **permissions / effective boundaries** | Permission set, resource scopes, hierarchies, direct grants, and conditions. |
| **assigned principals** | Human, system, vendor, or group identities holding the role. |
| **privilege tier** | Standard, sensitive, privileged, or emergency per organization rubric. |
| **SoD constraints** | Role/permission pairs barred from simultaneous assignment, or compensating controls. |
| **approval rule** | Who can grant new, renew, or modify privileges. |
| **expiry / review frequency** | Expiration, recertification schedule, or review triggers. |
| **version / last reviewed** | Role definition version, last review date, outcome, and evidence. |

### Inventory states requiring action

- **Orphan role:** no clear owner, yet still contains permissions or active holders.
- **Unused role:** no observed active assignments/usage in measurement scope; verify before deletion.
- **Duplicate/overlapping roles:** two roles with nearly identical permissions yet different owners and purposes.
- **Overprivileged role:** contains permissions unneeded for the majority of assignees’ duties.
- **Role with stale purpose:** created for an ended project or superseded system.
- **Role with toxic combination:** allows both creating and approving sensitive transactions in one context.
- **Shadow grants:** direct, inherited, or bypass rights omitted from primary role assignment lists.

**Never delete a role simply because 90 days saw zero usage events**: logs may be incomplete, functions may be seasonal, or roles may be emergency-only. Verify purpose, impact, and rollback plans before disabling.

## 6. Reviewing role-to-permission: are permissions still right?

For each role, reviewers must understand **permitted operations and resource scopes**, comparing them to real business needs.

### Illustrative permission matrix for an invoicing system

Suppose an invoicing system supports these operations:

| Role | View tenant invoices | Edit draft | Export reports | Request refund | Approve refund | Manage permissions |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| **InvoiceViewer** | Yes | No | No | No | No | No |
| **InvoiceEditor** | Yes | Yes | No | No | No | No |
| **InvoiceAnalyst** | Yes | No | Yes, bounded | No | No | No |
| **RefundRequester** | Yes, scoped | No | No | Yes | No | No |
| **RefundApprover** | Yes, scoped | No | No | No | Yes | No |
| **TenantAccessAdmin** | Per admin duty | Not by default | Not by default | No | No | Yes, tenant-scoped |

This matrix is a **hypothetical teaching design**, not a standardized norm for all apps. “Yes” columns still require tenant, object, business-state, and data-type constraints; roles must not freely act across every customer’s resources.

### Questions when reviewing permission sets

1. Does each permission **directly serve an approved duty**?
2. Were new permissions added since the last review without owner approval?
3. Are privileges overly broad regarding **read/write/delete/export/admin**, environments, or data?
4. Should rare privileges split into **JIT elevation** instead of standing grants?
5. Can overly broad roles be split into specialized roles?
6. Does the role create or enable **SoD conflicts** when paired with other roles?
7. Do batch/job paths, service accounts, or exports expand effective rights beyond the matrix?
8. Do any rules rely on UI visibility without server-side checks?

### Reviewing permission names alone is insufficient

A permission named `EXPORT_REPORT` sounds benign, yet could allow downloading **all customer data across multiple tenants** if scope controls are absent. Reviewers need **permission semantics**: actions, resource types, object-level constraints, volumes, delegations, side effects, and business conditions. Sensitivity must reflect real impact, not just labels.

## 7. Reviewing identity-to-role: who still needs the role?

After validating role definitions, verify identities holding roles, including:

- Employees performing matching functions.
- Staff who **transferred teams, changed jobs, or left**.
- Contractors, partners, or vendors with contracts and access expiries.
- Technical and service accounts with clear owners, duties, and lifecycles.
- Break-glass accounts, support accounts, and temporary grants.
- Nested IAM/IdP groups and direct grants outside standard role workflows.

### Every review decision needs a reason

| Decision | When used | Required evidence |
| --- | --- | --- |
| **Keep** | Identity continues needing the role in proper scope. | Business justification, owner/approver, review date, effective access. |
| **Revoke** | Need no longer exists or privilege is inappropriate. | Ticket/approval, revocation action, and check that access is gone. |
| **Modify** | Narrower access or different role needed. | New permission matrix, change record, verification. |
| **Suspend pending investigation** | Unclear subject or severe risk requiring inquiry. | Investigation record, interim containment, decision maker, and deadline. |
| **Exception** | Temporary acceptance via valid process and criteria. | Risk decision, compensating controls, scope, expiry, owner. |
| **Needs information / pending** | Insufficient evidence to approve or deny. | Clarification items, deadline, and escalation. |

Avoid default “Approve All” buttons that skip viewing rights or reasons: they breed **rubber-stamp reviews**. Bulk decisions can be valid given clear criteria, complete aggregated evidence, and auditable checks, yet never skip privileged accounts or exceptions for convenience.

### Indirect rights still require review

Someone is not directly assigned `BillingAdmin`, yet belongs to `FinanceOps`, which holds `BillingAdmin` in the app. Exporting only direct role assignments misses effective access. Inventories must resolve **nested group expansion and role mapping**, recording grant paths so reviewers know where to revoke.

## 8. Separation of Duties (SoD) and toxic combinations

**SoD** reduces the risk that one person or related group can **create, approve, and finalize** a sensitive action without independent reconciliation. SoD can operate by role, permission, transaction, or context.

### Two common conflict forms

**Static SoD:** roles barred from simultaneous assignment to the same principal within a scope—for example, access administrator and self-approver of one’s own privileges.

**Dynamic SoD:** a principal may hold multiple functional capabilities yet **cannot execute conflicting steps on the same transaction**—for example, approving a refund request they created.

### Refund business example

~~~mermaid
flowchart LR
    A["Refund request"] --> B["Requester identity"]
    B --> C["Validate transaction and limit"]
    C --> D["Approver identity"]
    D --> E{"Approver != requester and authorized?"}
    E -- "No" --> F["Reject / escalate / alternate workflow"]
    E -- "Yes" --> G["Approve + audit decision"]
    G --> H["Execute refund"]
    H --> I["Reconciliation / monitoring"]
~~~

If `RefundRequester` and `RefundApprover` are assigned to one person, check whether **static policy** prohibits that. Even with two separate roles, **transaction-level checks** are still needed if rules forbid approving one’s own created transaction.

### SoD is not just two columns in a role table

Conflict scenarios include:

- An **access approver** able to self-assign privileged roles.
- A **vendor creator** also holding bank-account edit and payment approval rights.
- A **code deployer** able to disable all testing/monitoring and alter audit logs.
- A service account holding both **sensitive data read and public ACL assignment** on storage.

Mitigations include separating roles, independent confirmations, per-transaction checks, higher-level approvals, JIT bounds, and monitoring. However, **monitoring does not eliminate conflicts**; if compensating controls are used, assess and approve them properly.

## 9. End-to-end role review process

A review cycle needs **scope, population, reviewers, methodology, deadlines, decision trails, and post-change verification**.

~~~mermaid
flowchart TD
    A["Risk + policy + review trigger"] --> B["Finalize scope, criteria, owners"]
    B --> C["Collect inventory: identities, roles, permissions, groups"]
    C --> D["Reconcile HR, systems, effective access"]
    D --> E["Role definition + SoD review"]
    E --> F["Membership / access recertification"]
    F --> G{"Decision"}
    G -- "Keep" --> H["Record reason and approval"]
    G -- "Modify / Revoke" --> I["Execute changes"]
    G -- "Exception / Pending" --> J["Escalation + risk decision + deadline"]
    I --> K["Re-query effective access + negative tests"]
    H --> L["Evidence review and closure"]
    K --> L
    J --> L
    L --> M["Monitor drift, JML, expiry, changes"]
    M --> C
~~~

### Step 1 — Finalize scope and criteria

Document systems, environments, tenants, role types, privilege tiers, review periods, and obligations. Prioritize admin, sensitive export, transaction approval, IAM modification, or control-disabling roles. **Review by risk**, rather than forcing identical cycles on every permission.

### Step 2 — Gather a reliable population

Export identities/roles/groups/permissions from authoritative sources. Reconcile against HR, IAM, local accounts, vendor registries, service identity inventories, and JIT logs. Check API pagination, inactive accounts, disconnected sources, and nested groups.

### Step 3 — Assess role design

Business/role owners confirm purpose, permissions, SoD requirements, data sensitivity, and provisioning criteria. Security reviews privileged or anomalous roles. Note roles to split, narrow, retire, or reassign owners.

### Step 4 — Review identity-to-role

Managers or functional owners confirm who needs roles; data/system owners consult on sensitive data access. Reviewers must see **actual rights, grant justifications, contextual last-used dates, and grant paths**, not merely usernames.

### Step 5 — Make authorized decisions

For each row, record Keep/Modify/Revoke/Exception/Pending, reason, decision maker, and timestamp. Handle SoD conflicts and special privileges per risk levels and approval workflows. Never allow someone to **self-approve their own access** when policy requires independent approval.

### Step 6 — Execute and verify

IAM/service teams apply changes with tickets and records. **Re-query effective access** post-revocation; test risky paths where feasible. Watch lingering sessions/tokens, slow group syncs, permission caches, static credentials, secondary SaaS rights, and service accounts.

### Step 7 — Close and monitor

Assessors reconcile the initial population against decisions and final states; track active exceptions, overdue remediations, and unverified items. Assess residual risk; set triggers when role definitions, users, systems, or data change.

## 10. Effective permissions: nested groups, inheritance, and bypass paths

A system may have grant paths like:

~~~text
Employee A
   ├─ HR job = Finance Analyst
   ├─ IdP group: Finance
   │     └─ Nested group: BillingOps
   │           └─ App role: BillingAdmin
   ├─ Direct grant: EXPORT_INVOICES
   └─ Temporary PAM grant: CloudReadOnly (time-bound)

App role: BillingAdmin
   ├─ READ_INVOICES
   ├─ EDIT_INVOICES
   └─ APPROVE_REFUND (unexpected)
~~~

If direct IAM tables list only “Employee A → Finance,” reviewers miss **BillingAdmin via nested groups**, direct exports, and PAM. Trace the full **path to permission** to know where to remediate.

### Policy engine evaluation order

Never assume “final permissions equal the union of all roles.” Depending on technology, explicit denies, permission boundaries, resource policies, time conditions, session scopes, tenants, and app-layer authorization can alter results. A role may hold database write rights while the API allows read-only; conversely, an internal endpoint skipping role checks may run with a broad service account, creating a bypass path.

To assess actual rights:

1. **Inspect policy/config:** identify all grant sources and conditions.
2. **Resolve identities and mappings:** group nesting, role hierarchies, delegations, direct grants.
3. **Evaluate effective policy:** per corresponding engine and resource scope.
4. **Verify behavior:** positive/negative tests on critical operations.
5. **Compare expected vs. observed:** document discrepancies, owners, and remediation plans.

### Tokens and caches post-revocation

Revoking IdP membership does not guarantee active tokens/sessions immediately expire. Behavior depends on architecture: whether apps query online, access token lifetimes, revocation mechanisms, cache policies, and sync intervals. **Review criteria must specify revocation propagation SLAs** aligned with risk, then verify in practice.

## 11. Privileged accounts, workloads, and break-glass

Role reviews must not focus solely on human interactive logins. Many sensitive privileges sit on **service accounts, workload identities, automation, integration keys, cluster roles, and emergency ops accounts**.

| Identity type | Key review questions | Useful evidence |
| --- | --- | --- |
| **Human privileged account** | Still needs admin rights? JIT, MFA, session controls, SoD per policy? | Assignments, approvals, PAM logs, sign-in tests, access reviews. |
| **Service account** | Function still exists? Resources/actions too broad? Has owner? | Workload inventory, IAM policies, usage logs, negative permission tests. |
| **Cloud workload identity** | Roles across which accounts/projects/regions; what cross-account trusts? | Effective policies, trust configs, service deployment identities. |
| **CI/CD identity** | Can it deploy, modify secrets, disable controls, or ship to production? | Pipeline permissions, OIDC/workload trusts, deploy audits. |
| **Third-party/vendor account** | Contract, purpose, data, access expiry still valid? | Vendor ownership, approvals, expiries, access logs. |
| **Break-glass account** | Who can use it, how are credentials held, are logs/post-reviews active? | Vault/PAM configs, access reviews, safe procedural tests. |

### Two especially dangerous mistakes

**Counting unused accounts and bulk-deleting them:** a monthly/quarterly workload may generate activity rarely. Confirm owners, dependencies, and transition plans first.

**Assuming machine accounts need no review:** service accounts can read millions of records, bypass user-level roles, or alter control planes. Review them **by risk and effective permissions**, even without interactive human logins.

## 12. Role design anti-patterns and remedies

| Anti-pattern | Potential consequence | Evidence-backed remedy |
| --- | --- | --- |
| **Super-role** bundling read, edit, export, admin. | Huge blast radius upon compromise. | Split by duty, test allow/deny rights, and review assignments. |
| **Role explosion** creating near-duplicate roles. | Confusing, vague reviews, easy privilege overlap. | Role engineering, standardize naming/purpose while keeping real business distinctions. |
| **Ownerless role** | Nobody approves edits or keep/delete decisions. | Assign owners per governance; re-audit permissions and holders. |
| **Default broad access** for newcomers. | Privileges exceed need immediately after onboarding. | Minimal default roles; grant extras via approved requests. |
| **Permanent emergency privilege** | Temporary rights turn into standing privileges. | Explicit expiries, JIT/PAM, monitoring, and post-use reviews. |
| **UI-only authorization** | APIs/batches bypass UI restrictions. | Server enforcement, integration tests per action and object. |
| **Hard-coded role names** across services. | IAM role edits misalign with business logic. | Standardize permission contracts and integration tests; avoid scattered role logic. |
| **Uncontrolled nested groups** | Reviewers miss indirect permissions. | Expand memberships; alert on high-impact role/group edits. |
| **Single-snapshot role review** | Misses temporary grants or mid-period grant-and-revoke rights. | Pair snapshots with grant/revoke history and JML audits. |
| **Approval by same requestor** | Lacks independence; self-grant risk. | Workflow SoD, authorized approvers. |
| **Skipping post-revoke completion checks** | Tokens, caches, secondary SaaS retain access. | Effective access re-checks and negative tests. |

### When should roles be redesigned?

If roles hold many unused permissions, require frequent exception grants, trigger repeated SoD conflicts, or users struggle to justify needs, perform **role engineering**: observe real duties, build a permission catalog, group cleanly, check SoD, pilot with user groups, and plan migration/rollback.

**Never let role-mining algorithms automatically decide allowed permissions.** Existing privilege patterns may reflect historical drift; proposed roles still require owner and security reviews.

## 13. Practical example: reviewing roles in a multi-tenant Invoice SaaS

### Context

The app serves 30 businesses, each an independent tenant. Several internal support staff hold customer support privileges. Engineers added invoice export and upgraded authorization without re-checking legacy roles.

**Security objective:** read, edit, and export invoice rights must match function, tenant, and permitted data; roles must not allow modifying or approving transactions beyond authority.

### Step 1 — Gather inventory

The review team collects:

- Role definitions in Invoice Service by release and tenant.
- Identity-to-role assignments, IdP group mappings, and direct grants.
- Entitlement/API action lists, export jobs, and worker privileges.
- Role owners, business justifications, grant histories, and team-transfer records.
- Latest authz test results, in-scope access/audit logs, and exceptions.

### Step 2 — Findings

| Finding | Indicator | Initial assessment |
| --- | --- | --- |
| **RR-01** | `InvoiceViewer` gained `EXPORT_ALL` without owner approval. | Role definition drift; broad disclosure risk. |
| **RR-02** | Transferred support staff still holds `TenantBillingAdmin` via nested group. | Stale indirect assignment; check effective access. |
| **RR-03** | `RefundRequester` and `RefundApprover` assigned to same identity in one tenant. | SoD conflict; examine per-transaction checks. |
| **RR-04** | Export service account can read all tenants from the database. | Over-scoped technical privilege; design job/tenant scoping. |
| **RR-05** | Reviewer has role screenshots yet no quarterly grant/revoke history. | Operating effectiveness evidence gap over the period. |

### Step 3 — Remediation decisions

Role owners consider splitting export out of Viewer. IAM owners revoke unneeded assignments at **the exact granting group source**; app teams verify endpoint permissions. Product/business owners define workflow-level SoD for refunds. Platform teams scope down service accounts; data owners assess cross-tenant export consequences.

### Step 4 — Verifying changes

| Test scenario | Expectation |
| --- | --- |
| Viewer reads invoices only within own tenant. | Valid read; no export/edit without extra rights. |
| Viewer attempts bulk invoice export. | Denied per policy; creates no unauthorized file or job. |
| Tenant A attempts accessing Tenant B invoices. | Denied on API and in-scope export/worker paths. |
| Revoked support staff opens admin functions. | No remaining effective access; check tokens/sessions per requirements. |
| Refund requester self-approves own transaction. | Denied when transaction-level SoD applies. |
| Service account receives job lacking tenant context. | Reads/exports no data beyond policy grants. |

### Step 5 — Scoped conclusion

Only when role definitions are adjusted, assignments revoked, and tests pass on the exact release/environment is there basis to state **deviations are resolved within inspected scope**. Completing a role review does not prove the entire application is free of authorization flaws on uninspected paths.

## 14. Java/Spring Security testing example by role and object

In Java/Spring Security, roles can represent permission groups, yet **method security or controller annotations do not replace ownership/tenant checks** when policy demands object-level rules.

### Example logic by permission and tenant

The snippet below is illustrative; interfaces and repositories depend on real apps:

~~~java
@Service
public class InvoiceAccessService {
    private final InvoiceRepository repository;

    public InvoiceAccessService(InvoiceRepository repository) {
        this.repository = repository;
    }

    @PreAuthorize("hasAuthority('INVOICE_READ')")
    public InvoiceView read(UUID id, VerifiedPrincipal principal) {
        String verifiedTenant = principal.tenantId();
        if (verifiedTenant == null) {
            throw new AccessDeniedException("Tenant required");
        }

        Invoice entity = repository
                .findByIdAndTenantId(id, verifiedTenant)
                .orElseThrow(() -> new ResponseStatusException(
                        HttpStatus.NOT_FOUND));
        return InvoiceView.fromAuthorized(entity);
    }
}
~~~

**Critical safety condition:** `VerifiedPrincipal` must bind to **verified authentication in the security context**, never an object arbitrarily constructed from client request bodies/headers. In real designs, avoid letting callers pass untrusted principals directly; extract principals from `SecurityContext` or verified adapters.

The snippet assumes method security is genuinely enabled and invoked through Spring Security proxies/interceptors; self-invocation or misconfiguration can render annotations ineffective. Test enforcement at both API and service layers.

### Test table for role reviews

| Test ID | Condition | Expected outcome |
| --- | --- | --- |
| **ROLE-01** | User with `INVOICE_READ`, tenant A, reads invoice A. | Returns A data within permitted scope. |
| **ROLE-02** | User with `INVOICE_READ`, tenant A, reads invoice B. | Does not return B data despite knowing ID. |
| **ROLE-03** | User revoked from `INVOICE_READ`, calls read. | Denied after defined propagation window. |
| **ROLE-04** | User with Viewer role lacking export permission calls export. | Denied; creates no export job. |
| **ROLE-05** | User injects admin role name in request. | Does not alter trusted principal/permissions. |
| **ROLE-06** | User held role via nested group; group revoked. | Effective permissions updated within scope. |
| **ROLE-07** | Service account lacking tenant context calls batch. | Cannot access out-of-scope tenant data. |
| **ROLE-08** | Role definition gains new permission. | Review gates and regression tests catch out-of-policy changes. |

Testing with mock principals verifies **authorization logic**, yet does not prove live token validation, signatures, or real IAM propagation. Assurance requires pairing logic tests with **identity and production-config integration tests** where appropriate.

## 15. Designing risk-based review workflows and cadences

No single “every role reviewed strictly every 90 days” rule fits every organization. Cadence must reflect **privilege tier, data type, rate of change, obligations, and churn**.

### Risk-based cadence

| Privilege group | Review mechanism to consider | Out-of-cycle triggers |
| --- | --- | --- |
| **Routine, narrow privileges** | Periodic reviews per organizational criteria; integrated with HR changes. | Team transfers, role definition edits, detected abuse. |
| **Sensitive data access / bulk export** | Reviews involving data owners, checking SoD and effective scopes. | Changes to data, customers, partners, or processing purposes. |
| **Privileged admin / control-plane** | Tighter risk-based cadence, favoring JIT/PAM and action logging. | Special privilege grants, anomalous logins, IAM policy edits. |
| **Service accounts / workload identities** | Review owners, permission scopes, and dependencies; inspect contextual usage. | New deploys, workload migrations, credential/role changes. |
| **Break-glass** | Review configs/emergency readiness and conduct post-reviews on every use per procedure. | Any usage, custodian changes, auth model shifts. |

If 30-, 90-, or 180-day intervals are chosen, document the rationale in policy/standards rather than blindly applying “best practice” without risk context. Highly sensitive rights may need **event-driven verification** immediately upon grant, alongside periodic reviews.

### Triggers for immediate re-evaluation

- Adding permissions to roles or modifying role hierarchies.
- Changing Identity Providers, group mappings, or session/token mechanisms.
- Adding export/batch/admin endpoints or changing data classification.
- M&A, org restructures, vendor onboarding/offboarding.
- Discovering SoD conflicts, privilege escalations, or security incidents.
- Audits finding missing owners, overly broad roles, or expired exceptions.
- A service account losing its owner or dependent systems retiring.

## 16. Population, sampling, and review completeness

A role review’s **population** can include:

- All roles within an application/environment.
- All role-to-permission edges and role hierarchies in the period.
- All principal-to-role assignments, including indirect grants.
- Grant, elevation, reduction, and revocation events over a timeframe.
- All service accounts, admin accounts, and temporary grants in scope.

Define the **denominator before claiming coverage**. If reports omit local accounts outside the IdP, “100% of role assignments approved” holds only for **an incomplete report**, not actual permissions.

### Checking completeness

1. Reconcile identity inventories with HR, vendor registries, and workload registries.
2. Reconcile role inventories with apps, IAM, cloud accounts, nested groups, and direct grants.
3. Check pagination, export errors, API limits, timestamps, and disconnected components.
4. Reverse-sample from action/audit logs to find active principals missing from lists.
5. Check privileges granted and revoked **between snapshots** if claims span an entire period.

### When is sampling acceptable?

When assessing thousands of assignments, reviewers may sample using appropriate audit methodologies, especially for routine operations; however, **privileged role definitions and critical SoDs** may require 100% inspection per policy. Samples must document:

- Original population and completeness verification method.
- Selection methodology, sample size, and risk criteria.
- Every examined attribute (role purpose, approval, actual access, SoD).
- Results, exceptions, and scope expansion upon finding errors.
- Inference limitations.

For instance, inspecting 25 of 500 assignments and finding 2 lacking approval does not permit concluding precisely 8% of all permissions are wrong. It means **2 errors in the sample**, requiring root-cause analysis, methodology review, and system scoping.

## 17. Evidence for role reviews and assessing control effectiveness

### Design effectiveness

A role review control is well designed when:

- Clear scope and trusted source inventories exist.
- Role definition review is separated from identity membership review.
- Reviewers receive enough context to understand permissions, data, and purpose.
- SoD rules, role owners, decision types, exceptions, and escalations exist.
- Mechanisms handle action execution, post-change effective access checks, and review schedules.
- Provenance, integrity, and retention are managed for records.

### Operating effectiveness

Operating assessment verifies controls **actually ran in the period**:

- In-scope roles/assignments were routed to the right reviewers.
- Reviewers made justified, timely, and authorized decisions.
- Required revocations/edits were executed and verified.
- SoD conflicts, pending items, and exceptions were tracked.
- Post-review role changes triggered proper workflows.
- Incidents/mis-provisioned rights were detected and remediated promptly.

### Claim – test – evidence matrix

| Claim | Test/activity | Valuable evidence |
| --- | --- | --- |
| Roles have valid owners and purposes. | Reconcile role inventory with owner registry; review purposes. | Versioned role catalog, approvals, and orphan role lists. |
| Roles do not grant out-of-duty rights. | Compare actual rights to approved role-permission matrix. | Policy exports, code/service mappings, check results, and findings. |
| User rights fit functions. | Reconcile HR/job/tenant against role assignments and reviewer decisions. | Population, JML records, Keep/Revoke/Modify decisions. |
| SoD-conflicting roles are addressed. | Scan role/permission pairs and test transaction workflows. | SoD rulebooks, conflict reports, anti-self-approval tests. |
| Revocation genuinely takes effect. | Re-query roles/groups and negative-test the application. | IAM events, before/after states, session propagation tests. |
| Technical identities are also controlled. | Reconcile service accounts, secrets, cloud roles, and owners. | Workload inventories, IAM configs, usage logs, and access reviews. |
| Review process operated during period. | Inspect population, timestamps, coverage, approvals, SLAs, and exceptions. | Review campaign reports, original decisions, audit trails, overdue lists. |

### Claim – Argument – Evidence (CAE)

**Claim:** “Roles holding customer-data export privileges in production Invoice SaaS were reviewed for permission sets and assignments against organizational criteria during the defined period; revocation decisions were verified.”

**Argument:** “Inventory included direct/nested assignments; data owners confirmed sensitivity and purpose; role owners inspected permissions; IAM operators executed actions; assessors reconciled post-fix states and logged exceptions.”

**Evidence:** pre/post-review inventories, role matrices, HR/vendor owner data, timestamped IAM exports, role-change history, review decisions, effectiveness tests, and tickets/retests.

When missing a local SaaS account or unable to verify nested groups, **narrow the claim** or open an evidence gap. Never mark the entire program PASS by default.

## 18. Sample YAML record for a role review cycle

The example below is a **learning template**, not a mandatory IAM tool format:

~~~yaml
review_id: RR-INVOICE-PROD-2026-Q4
review_type:
  - role_definition
  - role_assignment
system: invoice-saas
environment: production
assessment_period:
  from: "2026-10-01"
  to: "2026-12-31"
scope:
  role_ids:
    - InvoiceViewer
    - InvoiceEditor
    - InvoiceAnalyst
    - TenantBillingAdmin
  include:
    - direct_assignments
    - nested_group_assignments
    - service_accounts
    - temporary_privileged_access
  known_exclusions:
    - "Legacy partner portal pending separate assessment"
population:
  source:
    - "application role registry"
    - "identity-provider group export"
    - "workload identity inventory"
  completeness: "Pending review of local portal accounts"
role_definition_findings:
  - id: RR-01
    role_id: InvoiceViewer
    issue: "Unexpected bulk export entitlement"
    decision: "REMOVE_PERMISSION_PENDING_DEPLOYMENT"
    owner_role: "Invoice Product Owner"
assignment_findings:
  - id: RR-02
    principal_ref: "redacted-principal-id"
    role_id: TenantBillingAdmin
    grant_path: "nested-group"
    decision: "REVOKE"
    verification: "Effective access retest required"
sod_findings:
  - id: RR-03
    conflict: "refund requester and approver"
    status: "OPEN"
decisions:
  approved_by_role: "Authorized Business and Risk Owners"
  approval_state: "PARTIAL"
assurance:
  design_evidence: "restricted://role-review/design-example"
  operating_evidence: "restricted://role-review/campaign-example"
  result: "PARTIAL - evidence and remediation open"
reassessment_triggers:
  - "Role permission changed"
  - "Tenant/data classification changed"
  - "New privileged identity or workload"
~~~

All roles, IDs, dates, paths, and outcomes are **illustrative placeholders**, not reflecting a real review. In real records, protect access since data can disclose user identities, high-privilege systems, SoD conflicts, and sensitive privileges.

### Essential fields never to omit

**Scope, population sources, completeness checks, role definition versions, decisions, reviewer authority, action status, post-change verification, exceptions, and limitations**. Never save just “Role review completed,” as it cannot reconstruct what was verified or who is accountable.

## 19. RACI and decision governance

| Role | Responsibility in review |
| --- | --- |
| **Role/business owner** | Confirms role purpose, reasonable privilege levels, scope, and eligible holders. |
| **Data owner** | Assesses data access by sensitivity, purpose, and impact. |
| **Application/system owner** | Supplies permission semantics, access paths, and deployment capability for edits. |
| **IAM/PAM owner and operator** | Provides effective assignments, group/role hierarchies, executes grants/revokes, supplies evidence. |
| **HR/vendor management** | Confirms employment relationships, job roles, onboarding/transfer/offboarding dates. |
| **Security governance** | Defines criteria, cadence, SoD policies, exception workflows, and escalations. |
| **Security assurance / assessor** | Verifies population, design/operating evidence, and remediation outcomes. |
| **Risk owner** | Decides residual risk or exceptions within authority; does not replace business reviewers. |
| **Privacy/legal/compliance** | Clarifies obligations and approval boundaries around data/access when needed. |

### Illustrative RACI

**R = Responsible (executes); A = Accountable; C = Consulted; I = Informed.**

| Task | Role owner | IAM operator | Assurance | Data owner | Risk owner |
| --- | :---: | :---: | :---: | :---: | :---: |
| Define role purpose and approved permissions | **A/R** | C | C | C | I |
| Export population, effective grants, and role hierarchy | C | **A/R** | C | I | I |
| Decide Keep/Modify/Revoke memberships per duty | **A/R** | C | C | C | I |
| Execute permission changes and verify state | C | **A/R** | C | I | I |
| Independently assess completeness and evidence | C | C | **A/R** | C | I |
| Decide acceptance of residual risk | C | I | C | C | **A/R** |

For organizational admin roles or critical financial privileges, **actual approvers** may belong to higher governance tiers. Not every company lets a role owner unilaterally approve every SoD exception.

## 20. Evidence protection, audit trails, and retention

Role review evidence can be more sensitive than routine security scan reports: admin identities, high-privilege systems, group graphs, grant paths, customer data, vendor names, and bypass vectors.

### Protective measures

- Store evidence in repositories with **RBAC, retention, versioning, access auditing, and tamper/deletion protection**.
- Separate full copies for authorized reviewers from redacted versions for broader sharing.
- Exclude tokens, passwords, private keys, or session cookies from exports.
- Record **timestamps, environments, sources, query/report versions, and collectors**.
- Preserve role/group mapping sources and before/after snapshots; avoid overwriting originals post-remediation.
- Follow procedures if records relate to active incident investigations or audits.

### Integrity and provenance

File hashes help detect tampering if reference hashes are protected, yet **hashes alone do not prove population completeness, accuracy, or legitimate sources**. Inspect collection logic, API permissions, filters, pagination, and effective-access computation.

### Justified retention

Evidence retention periods must match control type, obligations, audit needs, and sensitivity risk. Never blindly store every role export forever. When preservation is required for incident/legal holds, obtain authorized decisions and manage copies.

## 21. Metrics for Role Review controls

Dashboards should never show only “100% campaigns completed” because reviewers might all have clicked Approve without checking.

| Metric | Meaning | Limitations to state |
| --- | --- | --- |
| **Role inventory completeness** | Share of in-scope roles/accounts reconciled to live sources. | Inventories missing sources distort the denominator. |
| **Reviewed role definitions** | Roles with purpose, owner, and rights assessed in period. | Permission reviews do not replace membership reviews. |
| **Assignment decision coverage** | Share of identity-role links with valid decisions. | Must include nested/direct/temporary grants. |
| **Privileged roles with valid owner** | Share of high-privilege roles with clear owners. | Having an owner does not prove accurate approvals. |
| **Open/aged SoD conflicts** | Remaining conflicts, severity, and age. | Counts omit impact without scope and compensating controls. |
| **Revocation verified rate** | Share of revocations verified at effective-access level. | Closed tickets alone are insufficient. |
| **Overdue/exception count** | Pending decisions, expired exceptions, or overdue plans. | Risk acceptance does not equal control compliance. |
| **Time to revoke** | Duration from trigger or decision to verified revocation. | Must specify start/end timestamps and propagation. |
| **Role drift detection** | Out-of-process permission changes detected. | Zero drift detected proves nothing if sources are incomplete. |
| **Review quality and reopens** | Decisions reopened due to missing basis or lingering access. | High approval counts do not prove quality. |

### Scoped calculation example

A review cycle reports 120 assignments: 110 Keep, 6 Revoke, 4 Pending. Out of 6 Revoke requests, only 5 revocations have been verified in the target app.

Conclusion:

- **116/120** have initial Keep or Revoke decisions, yet 4 Pending lack final decisions.
- **5/6** Revoke requests are verified executed, with 1 still open.
- Cannot announce “100% role review completed” if closure criteria require resolving Pending items and revocations.

These numbers are **illustrative**, excluding population completeness. If the base list omitted nested groups, these ratios do not represent total effective access.

## 22. Exceptions and residual risk in role reviews

Overly broad roles sometimes cannot be split immediately due to legacy constraints or third-party dependencies. Organizations may need interim measures, yet **remediation plans do not automatically lower current residual risk**.

An exception record should contain:

1. Affected **role/permission/identity and data asset**, scope, and duration.
2. **Risk scenario**: what could happen, likelihood, and impact per organizational method.
3. **Current controls and evidence**: what actually operates today; omit unimplemented controls.
4. **SoD, regulatory, or contractual constraints** if applicable; never assume waivability.
5. **Compensating measures** with verified effectiveness, e.g., JIT, privileged monitoring, and independent transaction confirmation.
6. **Owner, deadline, role-split/revocation plan, and testing**.
7. **Authorized risk owner** approval, rationale, conditions, expiry, and review triggers.

**Current residual risk** reflects active permissions and operating controls today. **Target residual risk** estimates risk after roles are fixed, direct grants revoked, and tests pass. Review completion does not equal risk acceptance.

## 23. Continuous Role Review in SDLC and operations

Role reviews should not be an annual manual campaign when roles and permissions change weekly. Combine:

| Stage | Appropriate control | Evidence |
| --- | --- | --- |
| **Feature design** | Analyze roles, permission matrices, SoD, and tenant boundaries. | Requirements, approved access matrices, threat models. |
| **Development** | Code review authorization; test roles/permissions/objects. | Unit/integration tests, negative cases, change mappings. |
| **CI/CD** | Gate when role definitions or IAM policies shift outside criteria. | Policy-as-code results, diffs, and approvals. |
| **Provisioning** | Manager/role owner approvals, expiry, least privilege. | Requests, justifications, approvers, effective grant logs. |
| **JML events** | Revoke or alter access upon transfer/offboarding. | HR triggers, IAM actions, verification. |
| **Production** | Monitor role drift, SoD, orphaned access, and privileged usage. | Telemetry, effective access checks, alerts. |
| **Periodic review** | Risk-based review of definitions and memberships. | Populations, decisions, exceptions, post-action tests. |
| **Audit/incident** | Verify actions, analyze root causes, and prevent recurrence. | Findings, incident timelines, retests, risk decisions. |

### Automation: helpful yet never replaces business judgment

Automation can flag ownerless roles, privilege creep, anomalous memberships, leavers retaining rights, expired exceptions, and SoD conflicts. Yet machines cannot independently know whether an accountant **genuinely needs refund-approval authority** in a new workflow. Role owners and business/data owners remain accountable for **justifications and decisions**.

### A post-change verification flow for role definitions

~~~text
Role/permission changed
    -> Detect diff + identify affected principals
    -> Evaluate sensitivity and SoD implications
    -> Require authorized role owner review
    -> Run permission and object authorization tests
    -> Deploy with change evidence
    -> Reconcile effective access in production
    -> Update risk/control evidence and trigger review
~~~

A tiny permission rename could unlock multi-tenant sensitive data access. Assess impact by **actual rights and resources**, not merely lines changed in IaC.

## 24. Common mistakes

| Misconception | Accurate understanding |
| --- | --- |
| “Reviewing the user list completes the role review.” | Must verify both **role definitions and permissions**; broad roles stay risky even when assigned to right users. |
| “Right person assigned means right permissions.” | Role permissions can drift, expand data scope, or expose bypass paths. |
| “Every role needs the exact same review frequency.” | Cadence follows risk, privilege tier, data, obligations, and churn. |
| “Nobody used the role in 30 days, so delete it.” | Could be seasonal, emergency, or missing logs; verify dependencies first. |
| “Removing group membership revokes immediately.” | Tokens/sessions/caches and SaaS syncs may stay valid; verify propagation. |
| “IAM exports reflect all effective permissions.” | May omit nested groups, direct grants, resource policies, local roles, and conditions. |
| “Granting two distinct roles satisfies SoD.” | May still require per-transaction **dynamic SoD** and independent approval. |
| “IAM admins can self-approve all rights.” | Approvals must follow authority and duty segregation. |
| “Service accounts aren’t human so need no review.” | Workload identities hold major privileges; owners and lifecycles must stay explicit. |
| “Approve All is complete review evidence.” | Needs justifications, scoped permission visibility, methodology, and exception handling. |
| “Role name alone tells you the risk.” | Need permission semantics, data, tenants, and blast radius. |
| “Closed revoke ticket means access disappeared.” | Must verify effective access and target access paths. |
| “Zero SoD conflicts on dashboard means safe.” | May lack sources, conflict rules, or transaction-level checks. |
| “No evidence of errors means PASS.” | Evidence gaps must be classified and explicitly resolved. |

## 25. Role review execution checklist

When preparing a role review cycle, use this checklist:

1. **Objectives and scope:** which systems, environments, data, period, and privilege groups are examined?
2. **Population:** reconciled against IdP, apps, cloud, vendors, HR, service accounts, and direct grants?
3. **Role definitions:** have role IDs, business purposes, owners, permission semantics, sensitivity tags, and versions?
4. **Effective access:** inherited/nested groups, conditions, denies, sessions, and object scopes considered?
5. **Least privilege:** are permissions still required per duty and data?
6. **SoD:** checked static/dynamic conflicts, compensating controls, independent approvers?
7. **Identity lifecycle:** joiners/movers/leavers, vendors, and temporary grants included?
8. **Review decisions:** Keep/Revoke/Modify/Pending/Exception backed by reasons, approvers, timestamps, and authority?
9. **Remediation:** actions applied at exact granting sources with tickets/traceability?
10. **Post-action verification:** effective access re-read, negative tests passed, tokens/caches handled per SLA?
11. **Evidence quality:** provenance, integrity, completeness, versions, period, limits, and reviewer present?
12. **Risk closure:** findings, SoDs, evidence gaps, residual risk, and review triggers resolved or routed to right owners?

## 26. Exercises and solution hints

### Exercise A — Viewer role holds export rights

Role `InvoiceViewer` is assigned to the right staff, yet a new release adds `EXPORT_ALL_INVOICES` without approval. An access review report still displays 100% assignments confirmed.

**Hint:** Identity-to-role review may have finished, yet **role definition review failed**. Diff permissions against the approved matrix, check data disclosure impact, fix role/split export, run negative access tests, and assess risk during the over-privileged window.

### Exercise B — SoD conflict across distinct roles

Employee A holds both `RefundRequester` and `RefundApprover`. The team explains these are two separate roles, thus meeting SoD.

**Hint:** Distinct role names do not prove segregation. Check static SoD policies, dynamic SoD on the exact refund, approval authority, and self-approval capability. Run transaction-level denial tests with logs; review owners and exceptions if any.

### Exercise C — Group revoked yet session stays valid

A support agent offboarded and the IdP group was removed. A live access token still lets them invoke admin APIs for 45 more minutes.

**Hint:** Evaluate policy-required propagation/revocation bounds; inspect session lifetimes, token validation, and session invalidation mechanisms. Membership removal is just one step; conclusions depend on **effective access and when rights genuinely cease**.

### Exercise D — Shared over-privileged service account

An invoice export worker uses a shared service account able to read all tenants’ databases and update bucket policies. Because no human logs in interactively, it was excluded from role reviews.

**Hint:** Technical identities remain in scope. Require owners, business need, role-to-permission review, job/tenant boundaries, storage rights, SoD, and unauthorized-operation tests. Consider splitting workload identities and tightening rights with a safe migration plan.

### Exercise E — Snapshot omits nested groups

This month’s report lists 60 role assignments, all approved. An employee receiving admin privileges via a nested group did not appear in the export.

**Hint:** Incomplete population means the 100% rate cannot apply to effective access. Expand group hierarchies, inspect direct grants, reconcile actual accounts/rights, update scope, and re-evaluate impacted decisions.

### Exercise F — An unused role

A data-admin role saw zero audit usage events over six months. An owner proposes immediate deletion to reduce role count.

**Hint:** Verify log completeness, owner, seasonal apps, emergency use, and dependencies. Post-review, the role can be deprecated with migration/rollback plans and tests, yet **never conclude privileges are unneeded solely from missing events**.

### Exercise G — Review results still hold Pending

A review campaign has 120 assignments: 110 Keep, 6 Revoke, and 4 Pending. Only 5/6 Revokes are verified in the app. The team reports “Campaign completed.”

**Hint:** If closure requires full decisions and actions, this report **fails criteria**. Resolve the 4 Pending items, verify the remaining revocation, and document status and risk owner/escalation per policy. Never mistake submitting forms for control effectiveness.

## Conclusion

**Role review** is a crucial security control ensuring **role definitions, granted permissions, and active holders** remain aligned with business needs, data, and risk. A credible role review program examines **role-to-permission** alongside **identity-to-role**, distinguishes declared roles from **effective access**, and covers nested groups, direct grants, privileged/technical accounts, JML, tenant bounds, and SoD conflicts. In **SECURITY_SECURITY_ASSURANCE**, reviews hold real value only with **complete populations, justified decisions, authorized owners, evidence of deployed changes, and post-revocation access checks**, paired with exception and residual risk management. Combine periodic evaluations with change-triggered checks across the SDLC and operations so access security rests on **verifiable evidence** rather than formalistic sign-offs.
