# Application-Centric Access Review in IAM: Reviewing Access Rights per Application

**Application-centric access review** collects and evaluates all identities, accounts, roles, direct permissions, and effective access paths governing **a specific application or business system**. Authorized application stakeholders review who still needs access, whether scopes match current duties, and whether exceptions remain valid—deciding to **keep, modify, revoke, or investigate**. Outcomes are trustworthy only when changes are **executed and verified inside the application**, not merely when a reviewer clicks a button inside an IAM campaign.

This **“Application-Centric Access Review”** lesson belongs to the **Access review** chapter of module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE**. The module covers **Joiner–Mover–Leaver (JML)** identity lifecycle management—identity proofing, account creation, access provisioning, review, and revocation upon role change or departure. An application review integrates **HRIS, IGA, IdP, SSO, SCIM, RBAC/ABAC, service accounts, and auditing**, primarily to uncover **residual access** misaligned with current personnel status.

**Opening scenario:** An enterprise uses Finance Portal to view and approve invoices. IdP group listings show employee An left the Finance group. Yet Finance Portal still holds a directly assigned Approver role and an active local session; service account `invoice-sync` also retains production read access with no current owner. Reviewing only IdP groups would conclude “no access remains” while the app still allows actions. Application-centric review discovers, classifies, and verifies those paths.

## 1. Application-Centric Mindset: The Application as the Unit of Review

An **application** in review scope is rarely a single web screen. It can include:

- Web/mobile UIs and backend APIs.
- SSO/OIDC/SAML configuration and sessions issued from it.
- **Local** accounts and roles inside the app.
- **Tenants, workspaces, projects, and environments** within the product.
- Groups and entitlements synced via directories, IGA, or SCIM.
- Direct ACLs, delegated access, shared permissions, API keys, and personal access tokens.
- Service accounts, OAuth clients, workloads, integrations, and background jobs.
- Application admin access, policy settings, data export, and emergency accounts.

### Three Questions of an Application Review

1. **Who can access?** Not just IdP users, but local accounts, external users, contractors, bots, and service principals.
2. **What can they do?** Read, create, export, approve, delete, administer, impersonate, manage secrets, or alter permissions; constrained by which tenants/resources/contexts?
3. **Should they still be allowed to?** Check against current duties, owner approval, HRIS status, SoD, expiry, and least-privilege policies.

Application review differs from asking managers “does your team member still need this system?” **Managers confirm job need**, while **application/data owners** understand role structures, data sensitivity, and the impact of overbroad access.

## 2. Distinguishing Application Review from Other Access Reviews

| Review Type | Starting Point | Primary Question | When Especially Useful |
| --- | --- | --- | --- |
| **Application-centric** | One application and its internal accounts/entitlements. | Who holds what rights inside this application? | Finance, CRM, HR, ERP, SaaS with internal roles/ACLs. |
| **User/identity-centric** | One person or technical identity. | What rights does this subject hold across all systems? | Movers, Leavers, heavily privileged staff. |
| **Entitlement/role-centric** | A specific role or permission. | Who holds this sensitive right and why? | Admin roles, data exports, payment approvals. |
| **Group/manager-centric** | Direct reports of a manager. | Who still performs duties needing these rights? | Periodic workforce recertification. |
| **SoD/risk-centric** | Conflicting permission sets or high exposure. | Do prohibited or under-controlled combinations exist? | Maker-checker, finance, IAM administration. |
| **Workload-centric** | A service or app integration. | Do technical principals have owners and least privilege? | OAuth clients, CI/CD, cloud service accounts. |

These perspectives **complement**, never replace, one another. An application review proves CRM access is clean without proving the same user lacks stale Vault or CI/CD privileges.

## 3. Application Boundaries and Sources of Truth

Before reviewing, define the **application boundary**: which system is the target, which paths it or integrated systems expose, and which rights are governed elsewhere.

~~~mermaid
flowchart TD
    HR["HRIS / Contractor Registry<br/>Joiner–Mover–Leaver"] --> IGA["IGA / IAM<br/>Approved access & campaigns"]
    DIR["Directory / IdP<br/>Identity + groups"] --> IGA
    IGA --> CONN["SCIM / API connectors"]
    CONN --> APP["Target Application<br/>Accounts + roles + ACL"]
    DIR --> SSO["SSO / OIDC / SAML"]
    SSO --> APP
    WORK["Service accounts / OAuth clients"] --> APP
    APP --> API["API / Resource Server<br/>PEP & business authorization"]
    API --> EV["Audit & effective access"]
    APP --> EV
    EV --> CAM["Application access review"]
    IGA --> CAM
    CAM --> FIX["KEEP / CHANGE / REVOKE / INVESTIGATE"]
    FIX --> CONN
~~~

| Information Type | Design-Time Authoritative Source | Role in Review |
| --- | --- | --- |
| **Employment status/effectiveAt** | HRIS or approved contract registry. | Are Leavers, suspended staff, pre-hires, or expired contractors still eligible? |
| **Business purpose/approval** | IGA, business owners, approval systems. | Why is access still needed? Has it expired? |
| **Stable subject identity** | Identity registry/IdP, verified mappings. | Links accounts reliably across HRIS, directory, and application. |
| **Application-local roles** | Application admin interface/APIs. | Actual existing rights, including out-of-SCIM grants. |
| **Resource ownership/tenant** | Managed databases/resources or catalogs. | Is access properly scoped without crossing tenants? |
| **SCIM users/groups** | Target app and connector mappings. | Is desired state accurately provisioned and read back? |
| **Sessions/tokens** | IdP, Authorization Server, SP, Resource Server. | Does legacy access still execute after account/role removal? |
| **Workload credentials** | Vault, IAM workload manager, client registry. | Are there ownerless service identities or out-of-scope rights? |

**Never use email as the sole join key**: emails change, get recycled, or duplicate across tenants. Use **stable subject IDs** and **target account IDs** with trusted mappings to avoid approving or revoking the wrong individual.

## 4. Inventorying What Must Enter the Review

A simple Users list is rarely sufficient. Build an **application inventory** covering:

| Component | Review Question | Drift Example |
| --- | --- | --- |
| Internal users | Active employment? Right tenant? | Leaver employee still ACTIVE in app. |
| External/guest users | Sponsor/contract active? | Ownerless guest lacking expiration. |
| Local accounts | Managed outside SSO/SCIM? | Local admin outside IGA visibility. |
| Roles/role hierarchy | Which actions are inside? Any inheritance? | “Viewer” modified into “Exporter” since last cycle. |
| Groups/nested groups | Where is access inherited? | IdP group removed, nested app group still grants role. |
| Direct grants/ACLs | Assigned straight to user/resource? | Write access on shared folder persisting post-Mover. |
| Temporary/JIT entitlements | Are expiries and activations enforced? | JIT window expired, admin role still active. |
| Administrative accounts | Who can grant rights to others? | Self-grants, standing global admins. |
| API keys/PATs | Who owns, what scopes, still valid? | PAT survives user disablement. |
| OAuth/SAML integrations | Client/app registrations, audiences, certs/trusts. | Ownerless client or overbroad production scope. |
| Workload/service identities | Owner, namespace, secret/key, runtime. | Retired job leaving wildcard service account. |
| Resource scopes | Tenant, project, invoice class, document owner. | Valid role spanning wrong tenant. |
| Session/cache paths | App local sessions, API auth caches, presigned links. | Newly revoked role still works in old session. |
| Audit/telemetry | Can usage and allow/deny be proven? | Export worker emits no authorization logs. |

### Scoping Must Be Specific

Example of an app with three tenants and two environments:

~~~yaml
campaignId: finance-app-review-2026-q4
application:
  appId: finance-portal
  tenantScope: [tenant-vn, tenant-sg]
  environments: [production]
include:
  - direct_and_inherited_roles
  - local_accounts
  - privileged_actions
  - external_users
  - workload_and_service_accounts
  - group_and_acl_grants
  - token_and_session_exposure_review
exclude:
  - environment: sandbox
    reason: separate_campaign
owner: finance-application-owner
status: PREPARATION
~~~

This is **illustrative YAML**, not a specific IGA platform schema. Exclusions require **reasons and accountable campaigns**, rather than silently dropping hard-to-connect targets from metrics.

## 5. Participants and Approval Responsibilities

Application-centric review separates **need confirmation** from **change execution and verification**.

| Role | Responsibility | What to Avoid |
| --- | --- | --- |
| **Application owner** | Confirms app scope, role catalog, owners, and risk. | Cannot know every employee’s duties without managers. |
| **Business/data owner** | Decides who operates on sensitive data/resources. | Do not approve by role name without knowing real actions. |
| **Line manager/sponsor** | Confirms work need and staff/partner duration. | Cannot grant global admin outside authority. |
| **IAM/IGA operator** | Creates campaigns, collects data, routes, coordinates remediation. | Never marks KEEP on owners’ behalf. |
| **Security/SoD reviewer** | Assesses sensitive rights, SoD, exceptions, abuse signals. | Do not let risk scores override hard policies. |
| **Application admin/connector** | Applies approved grants/removals on exact targets. | Do not expand scopes or alter approval data. |
| **Verifier/auditor** | Checks readback, effective access, evidence, and exceptions. | Never rely solely on HTTP success or email confirmation. |

**Self-certification** for a reviewer’s own admin rights generally must be prohibited or routed to an **independent reviewer** by risk. If an app owner left or moved, campaigns need **controlled reassignment**, never auto-approving due to missing owners.

## 6. Modeling Objects to Certify: Account, Role, Entitlement

An application review needs an explicit **decision unit**:

\[
\text{ReviewItem} =
(\text{Application}, \text{Account}, \text{Entitlement}, \text{Scope}, \text{Validity})
\]

| Unit | Example | What Must Be Checked |
| --- | --- | --- |
| App-level access | User can access Finance Portal. | Still needs the app? |
| Role membership | person-4821 holds FINANCE_READER. | Fits duties and holds only needed actions? |
| Privileged entitlement | FINANCE_APPROVER in tenant VN. | SoD, limits, authority, step-up, expiry? |
| Resource-specific ACL | READ on invoice project-7. | Still on project? Resource owner approved? |
| Temporal grant | JIT admin for a 60-minute window. | Expired and revoked properly? |
| Workload identity | invoice-sync client has invoice.read. | API/tenant/scope valid; owner/credential policy met? |

**Reviewing “does this user still need the app?” is insufficient** when apps offer tiered privileges. Someone needing read login does not automatically need export, approve, or user-admin rights.

### Recording Grant Provenance

If access stems simultaneously from a **group**, an **ACL**, and a **direct role**, record all three. When a reviewer chooses REVOKE, deleting only one group may leave **effective access** intact via another source.

## 7. Data Normalization and Ensuring Freshness

Reliable campaigns match **desired access** against **actual/effective access** at a review point in time.

~~~text
Desired state:
  HRIS / contract status
  Business task and approvals
  IGA roles, SoD and exceptions
  Validity/effectiveAt

Actual state:
  Application users + role assignments
  Local groups, direct ACL and inherited permissions
  API keys/PATs, OAuth clients, workloads
  Sessions, grants and relevant enforcement state

Comparison:
  KEEP / CHANGE / REVOKE / INVESTIGATE
  + priority + responsible owner + proof requirements
~~~

### Data Requiring Provenance

- **Subject ID, target account ID, tenant, and environment.**
- **Role/entitlement definition version** showing permission content at review time.
- **Snapshot/cutoff timestamp** and collection source.
- **HR/contract revision, effectiveAt, status** at decision time.
- **Owner, justification, approval, and expiry** for sensitive access.
- **Grant sources and inheritance:** groups, direct assignments, ACLs, delegations.
- **Connector capability:** whether readback/disable/revoke is supported.

### Avoid Wrong Conclusions from Stale Data

Suppose a campaign snapshots at 08:00, an employee leaves effective 09:00, and a reviewer clicks KEEP at 10:00. During execution, the system must check **live HRIS**, preventing a stale KEEP from reactivating a Leaver’s access.

For high-risk rights, **revalidate before remediation/provisioning** and enforce event ordering with revisions/idempotency.

## 8. Application Review Campaign Workflow

~~~mermaid
flowchart TD
    A["Select application by risk, cadence, or JML"] --> B["Confirm scope and owners"]
    B --> C["Inventory: accounts, roles, ACL, workloads, tokens"]
    C --> D["Link identity + HRIS/IGA + trusted attributes"]
    D --> E["Classify permissions, risk, SoD, and exceptions"]
    E --> F["Route each review item to authorized reviewer"]
    F --> G{"Decision?"}
    G -->|KEEP| H["Store justification + certification expiry"]
    G -->|CHANGE| I["Narrow permissions / scope / TTL"]
    G -->|REVOKE| J["Revoke from source and target"]
    G -->|INVESTIGATE| K["Gather evidence / escalate"]
    I --> L["Readback + effective access tests"]
    J --> L
    K --> E
    H --> M["Audit + next review cycle"]
    L --> N{"Required targets VERIFIED?"}
    N -->|Yes| M
    N -->|No| O["Remediation / coverage gap"]
    O --> L
~~~

This workflow **never equates “review completed” with “remediation completed.”** A campaign can achieve 100% reviewer decisions while 10 REVOKE rights remain active in SaaS. Reports must track both states separately.

### Automatable Steps

Collecting accounts/roles, detecting Leavers, expirations, ownerless workloads, sending reminders, and diffing desired vs. actual access can be automated. However, automatically **keeping** access when reviewers fail to reply is dangerous for sensitive rights; fallbacks must follow policy and risk.

## 9. What Reviewers Need to See to Decide Soundly

An interface showing only **user ID – role name – Approve** leaves reviewers guessing what access actually does. Display for each item:

| Information Group | Example Content | Purpose |
| --- | --- | --- |
| **Subject** | Stable person ID, manager, department, employee/contractor/workload. | Verify right subject and status source. |
| **Lifecycle** | ACTIVE/MOVER/LEAVER, effectiveAt, contract expiry. | Avoid retaining post-transition rights. |
| **Application** | Finance Portal production, tenant VN, account ID. | Confirm exact system and scope. |
| **Entitlement** | Finance Approver; approves payments below threshold. | Understand real actions, not just role names. |
| **Grant source** | SCIM group, direct role, delegated ACL, local account. | Know which revocation paths need action. |
| **Business justification** | Monthly invoice reconciliation, owned project. | Confirm duties still require access? |
| **Risk/SoD** | High risk, requester–approver conflict, cross-tenant. | Routing approvals and prioritization. |
| **Usage** | Last used, telemetry completeness, observed sessions. | Supporting signal, never sole evidence. |
| **Validity** | Time-bound until date X vs. standing. | Assess TTL and continued need. |
| **Previous review** | Decision, reviewer, time, role changes since. | Spot repeatedly rubber-stamped grants. |
| **Effectiveness** | Which APIs allow access, target readback. | Avoid conflating assigned with effective access. |

### Human-Readable Explanation Card

~~~text
Application     : Finance Portal / Production / tenant-vn
Target account  : finance-user-527
Identity        : person-4821, ACTIVE, department=FINANCE
Entitlement     : FINANCE_INVOICE_APPROVER v4
Capability      : Approve invoices within limit, no self-approve
Grant source    : Direct role assignment
Business reason : Monthly invoice control process
Risk            : HIGH, requires independent owner
Last observed   : 31 days ago; complete telemetry for this action
Previous review : KEEP, certification expired
Decision        : KEEP / CHANGE / REVOKE / INVESTIGATE
~~~

If data is **UNKNOWN**, display UNKNOWN accurately. Never turn a missing last-used timestamp into “never used.”

## 10. Review Decisions and Follow-Up Actions

| Decision | Meaning | Actions Needed | Completion Criteria |
| --- | --- | --- | --- |
| **KEEP** | Access still needed, valid scope and policy. | Record justification, owner, next review cycle. | Valid approval; no hard policy violation. |
| **CHANGE/REDUCE** | Access needed yet overly broad or long-lived. | Downgrade role, restrict tenant/resource, switch to JIT, add expiry. | Readback confirms only approved scope works. |
| **REVOKE** | Access no longer needed or prohibited. | Remove grants from source/app, handle related sessions/tokens. | Effective access denied at required targets. |
| **INVESTIGATE** | Unclear identity, owner, role effect, or usage. | Collect data, reroute to right reviewer, verify risk. | Final decision and evidence; no auto-KEEP. |
| **EXCEPTION** | Bounded scope temporarily accepted per separate process. | Confirm owner, approval, action limits, duration, controls. | Bounded exception, monitoring, expiry/revoke proof. |

**Never approve by silence** for high-risk privileges. When campaigns pass deadlines or approvers are absent, escalate per policy; critical confirmed risks may warrant temporary blocking.

### Decisions Can Be Superseded by Newer Data

Suppose a manager clicks KEEP at 08:30; HRIS emits a Leaver effectiveAt 09:00; the connector prepares to apply at 09:05. The workflow must **revalidate state**, preventing stale KEEP from reactivating the account. Approvals must bind to **snapshots/versions and effective times**, never holding perpetual validity.

## 11. Reviewing the Role Catalog and Least Privilege

Role names can mislead: **ReportReader** might be edited to grant full record export; **Support** might inherit admin privileges via a nested group.

Reviews need two layers:

1. **Role definition review:** Which permissions, scopes, and conditions does the role currently hold? Approved by app/data owners at the right version?
2. **Role assignment review:** Who holds that role and still needs it? Is effective access broadened by direct grants/ACLs?

### Example Classification Table

| Role | Typical Actions | Suggested Review Rigor | Questions |
| --- | --- | --- | --- |
| PortalViewer | Read limited internal pages. | Risk-based, periodic. | Correct tenant/project? |
| InvoiceReader | Read approved invoices. | Data owner confirmation. | Contains sensitive data; which tenant scope? |
| InvoiceExporter | Bulk data export. | Dedicated sensitive-right review. | Purpose and TTL? |
| PaymentApprover | Approve transactions. | SoD, limits, and assurance. | Can user approve own transactions? |
| AppAdmin | Manage users, grants, configs. | Independent; prefer least privilege/JIT. | Can user self-grant access? |
| EmergencyAdmin | Emergency access. | Verify emergency policy and post-use audit. | Standing access held too long? |

**Do not equate “one role per user” with least privilege.** One wildcard role can exceed several narrow roles. Judge by **actions, scope, duration, and risk**, including inherited rights.

### Verifying Old Rights Disappeared After Role Downgrade

When downgrading someone from AppAdmin to Viewer, inspect **old admin roles, group/nested grants, tokens/sessions, and admin endpoints**. Seeing the new role in the UI does not prove admin APIs are blocked.

## 12. Reviewing Direct Grants, ACLs, and Non-SSO Paths

**Direct grants** are a common source of residual access because they do not always appear in IdP or IGA group lists. Paths to reconcile:

1. **Direct app roles** assigned in the SaaS console.
2. **Object ACLs** granting access to a folder, project, document, or dashboard.
3. **App-managed nested groups / team memberships**.
4. **Delegation:** Assistants reading/acting for managers.
5. **Shared links/capabilities** and active download URLs.
6. **Local admin accounts** independent of SSO.
7. **Personal access tokens / API keys** generated inside the app.
8. **App-integrated workload principals** reading/writing via client credentials.
9. **Background exports/jobs** scheduled before role removal.

### Distinguishing Assigned vs. Effective Access

\[
\text{GrantedSources} =
\{\text{Groups}, \text{Roles}, \text{ACL}, \text{Delegations}, \ldots\}
\]

Effective permission cannot be computed by mechanically unioning grants. **Explicit denies, RBAC/ABAC, tenant boundaries, resource states, session/token policies**, and backend checks determine ALLOW or DENY.

For example, FinanceReader group persists, yet the account is LEAVER; the business API must deny per policy. Conversely, removing FinanceReader may fail to block access if the user still holds direct role FinanceAdmin.

### Verification Probes Confirming Revocation

When a reviewer selects REVOKE, check:

- Exact user/target ID, tenant, and entitlement removed.
- No remaining grant source provides the same capability.
- A **positive control** confirms the API is healthy.
- A **negative access probe** with an authorized test principal/context is denied by authorization, not network failure.
- For write operations, **no side effects** such as jobs, files, records, messages, or permission updates occur.

## 13. Application JML Review: Joiner, Mover, Leaver

JML checks are the cornerstone of application review because apps can retain stale rights after HR status changes.

| Event | Application Review Question | Evidence Needed |
| --- | --- | --- |
| **Joiner** | Account created for right person, effective date, baseline roles? | No access before eligible date; valid access post-approval. |
| **Mover** | Old roles/groups/ACLs removed? New rights create SoD? | DENY old access, ALLOW new access within approved scope. |
| **Leaver** | Accounts, sessions, tokens, PATs, local roles blocked? | No residual access beyond policy/SLA. |
| **Suspension** | Can suspended accounts reuse old sessions? | Blocked per suspension status without destroying retained data. |
| **Rehire** | Correct identity link without restoring legacy grants? | Only newly approved access; no old roles restored. |
| **Contract expiry** | Partner sponsors and accounts expire on time? | Grants/keys/sessions gone post-contract within SLA. |

### Joiner: Pre-Provisioning Does Not Equal Active Access

SCIM may create users before start dates. Reviews must separate **account existence** from **effective access**: pre-hire accounts must not access resources before `effectiveAt` or before required identity proofing completes.

### Mover: Old Access Can Persist Across Many Paths

Someone moving Sales → Finance may lose the Sales IdP group yet retain:

- Direct CRM Exporter role.
- Document read via direct ACL.
- An app caching roles in local sessions.
- Valid OAuth access tokens carrying old claims.
- Access to legacy department vault/workload credentials.

Application reviews must uncover these **effective access** paths while checking new Finance rights for SoD or over-scoping.

### Leaver: Revocation Must Be Measured at Target

Disabling the IdP account and sending SCIM disable **does not guarantee** SaaS sessions and API keys immediately die. Targets using local sessions, JWT access tokens, or personal tokens require explicit checks per design:

\[
\text{RevocationLatency} =
t_{\mathrm{verified\_deny\ at\ required\ targets}} - t_{\mathrm{effectiveAt}}
\]

Never use **“revocation requested”** timestamps to claim access is revoked. If targets lack readback/probes, mark **UNVERIFIED** and escalate to owners rather than PASS.

## 14. SSO, IdP, SCIM, OAuth/OIDC, and App-Local Authorization

In application reviews, know **where each technology applies and what it does not guarantee**:

| Component | What It Provides | What Must Not Be Inferred |
| --- | --- | --- |
| **IdP/SSO** | Authentication, IdP sessions, groups/claims. | That all app-local sessions are revoked. |
| **OIDC ID token** | Authentication proof for client session setup. | That this token authorizes calling all APIs. |
| **OAuth access token** | Token for resource servers with scopes/audiences. | That scopes alone suffice for business authorization. |
| **SCIM User/Group** | Provisioning account status and groups. | That app-local roles, PATs, ACLs, and sessions are SCIM-managed. |
| **RBAC** | Access by role/hierarchy. | That roles lack tenant/resource conditions. |
| **ABAC** | Access by subject/resource/context attributes. | That every PEP holds fresh attributes or called the PDP. |
| **App-local policy** | Enforces owner, object, tenant, and workflows. | That local policy always matches IGA desired state. |

### Stale Tokens and Sessions

Self-contained JWT access tokens remain accepted until expiry if the RS checks only signature and `exp`. Revoking refresh tokens blocks new tokens yet **does not delete existing access tokens**. Reviews must understand **TTL, introspection, denylists, entitlement checks, and session revocation** supported by the app/AS/RS.

**Never promise instant revocation** if architecture relies on short-lived tokens without stateful revocation. Document the **residual window, approved SLA, compensating controls, and PEP evidence** instead.

### Identity Mapping in Applications

One IdP user may map to multiple app accounts across tenants, historical emails, external identities, or merges/splits. Reviews must distinguish:

- Stable **identity source ID**.
- Trusted **IdP subject/issuer**.
- Actual **SCIM target `User.id` / `externalId`**.
- **Application account ID** and tenant.
- **Unmapped local/legacy accounts**.

Unmapped accounts go to **INVESTIGATE/ORPHANED**—never auto-delete or assume unowned solely from an email mismatch.

## 15. Service Accounts, Bots, and Third-Party Integrations

Reviewing only human employees misses **machine-to-machine access**. Workloads may use client credentials, managed identities, workload federation, mTLS, or API keys depending on platform.

| Technical Access Type | What to Review |
| --- | --- |
| OAuth confidential client | Client owner, allowed grants, scopes, audiences, secret/key rotation, decommission. |
| Managed/workload identity | Cluster/namespace/service bindings, trust, environment, tenant. |
| Local service account | API/DB permissions, credentials, owner, consuming team. |
| CI/CD integration | Deploy rights, release editing, secret reads, approvals, cross-environment access. |
| SaaS automation bot | Actions, data, projects, TTL, admin privileges. |
| Third-party connector | Readable/exportable data, trust/contract, sponsor, revoke path. |

### Transferring Ownership When Employees Leave

If a service account’s custodian becomes a Leaver, **do not automatically delete valid running workloads**. Transfer ownership, revoke the former employee’s access to vaults/repos/trusts, evaluate **key/secret rotation**, inspect scopes, and maintain operational continuity.

### Indirect Workload Privileges

A user without a Finance Portal role who can **read `invoice-sync` secrets** or **modify the app’s CI/CD pipeline** can control the API via the service identity. Application reviews must check related **impersonation, secret access, assume-role, and trust-policy edit** paths—especially in production.

## 16. Reviewing Sensitive Privileges, SoD, and Emergency Access

Permissions needing dedicated review tracks and stronger evidence:

- **Global/Application Admin:** Create users, assign roles, edit policies, or configure authn.
- **Sensitive Export:** Bulk export of PII/financial/secret records.
- **Payment Approver:** Approve transactions; risk of self-creation/self-approval.
- **Impersonation/Delegation:** Act on behalf of other users or service principals.
- **Break-glass/Emergency:** Recovery paths when primary SSO/PAM fails.
- **Service credential read:** Access private keys, API tokens, DB credentials.

### Context-Aware Separation of Duties

For example, Finance Portal has **PaymentCreator** and **PaymentApprover**. Reviews must examine:

1. Can both roles be held **concurrently** (static SoD)?
2. If held via exception, can the user **approve a transaction they created** (dynamic SoD)?
3. Does the app enforce **limits, step-up, transaction states, and audits**?
4. Can reviewers **self-certify their own Approver access**?

A manager confirming “this person needs the app” cannot authorize a prohibited SoD conflict.

### Emergency/Break-Glass

Emergency accounts may remain unused for long periods while remaining vital for disaster recovery. Reviews must check **owner, vaulting, authentication method, usage restrictions, session logging, credential custody, past usage events, and post-use audits**. Never auto-delete dormant emergency accounts; consider **eligible/JIT, dual control, TTL, and drills**.

## 17. Unused Rights, Expired Rights, and Exceptions

**Last-used** is a helpful signal, not sufficient for REVOKE. A DR admin role may go unused for months, whereas an out-of-policy export permission may be used daily.

| Status | Handling Direction |
| --- | --- |
| Clearly expired / Leaver | Prioritize revocation and verification without waiting for periodic review. |
| Unused and lacks business owner | INVESTIGATE, assess risk, consider policy-driven blocking. |
| Unused yet approved DR right | Retain under valid emergency/JIT model; verify readiness. |
| Heavily used beyond approved role | Do not auto-KEEP; investigate abuse, narrow scope, or revoke. |
| Valid temporary access before expiry | Confirm retention until expiry without auto-extending. |
| Active exception | Has owner, approval, action/resource scope, expiry, monitoring. |
| Expired exception | Revoke and verify DENY; flag SLA breach if overdue. |

### Do Not Treat Missing Telemetry as Dormant

If the app does not log last-used for exports, display **UNKNOWN**, never “unused.” Reviewers need **observation window, log source, logging enabled status, and logged action types** to decide soundly.

## 18. Review Cadence and Application Risk Prioritization

No single cadence fits all applications. Frequency and depth should reflect **risk and rate of privilege change**.

| Application Profile | Example | Appropriate Review Approach |
| --- | --- | --- |
| **Critical** | IAM admin, production secrets, payments. | Frequent, independent, event-driven on JML/incidents and key role edits. |
| **Sensitive** | Finance, HR, CRM with PII or exports. | Periodic by risk and upon Mover/Leaver/owner changes. |
| **Medium** | Project management, internal reporting. | Per project, manager changes, and governance cycles. |
| **Low** | Read-only internal sites. | Suitable cadence with account lifecycle checks. |
| **Ownerless/hard to integrate** | Legacy apps, self-managed integrations. | Prioritize investigation and coverage-gap closure; never ignore. |

### Out-of-Cycle Review Triggers

- Leaver, Mover, rehire, or contractor expiry.
- Newly granted admin rights, break-glass events, or SoD conflicts.
- Role catalog or ABAC policy changes altering permissions.
- Application migration, tenant split, or SSO/SCIM integration changes.
- Token/credential leaks, account takeover, or shadow-admin incidents.
- App owner departure, project end, or SaaS decommissioning.
- Directory/app restore from backup risking resurrection of historical rights.

**Periodic review schedules must never delay Leaver revocations.** Deprovisioning is event-driven with its own SLA; campaigns provide detective reconciliation and attestation.

## 19. Modeling a Review Item as a State Machine

Reviewer decisions and target application updates must be tracked across **two state layers**:

~~~mermaid
stateDiagram-v2
    [*] --> DISCOVERED
    DISCOVERED --> READY_FOR_REVIEW: Linked identity + entitlement
    DISCOVERED --> INVESTIGATE: Missing owner / mapping
    READY_FOR_REVIEW --> AWAITING_DECISION: Assigned reviewer
    AWAITING_DECISION --> KEEP_DECIDED: KEEP with justification
    AWAITING_DECISION --> CHANGE_DECIDED: Scope reduction
    AWAITING_DECIDED --> REVOKE_DECIDED: No longer needed
    AWAITING_DECIDED --> INVESTIGATE: Insufficient evidence
    INVESTIGATE --> READY_FOR_REVIEW: Evidence resolved
    CHANGE_DECIDED --> REMEDIATING
    REVOKE_DECIDED --> REMEDIATING
    REMEDIATING --> VERIFYING: Connector applied change
    VERIFYING --> VERIFIED: Target readback + policy probes pass
    VERIFYING --> REMEDIATING: Drift or residual access
    VERIFYING --> BLOCKED: Target cannot be verified
    KEEP_DECIDED --> CERTIFIED: Approval valid, no hard conflict
    VERIFIED --> CLOSED
    CERTIFIED --> CLOSED
    BLOCKED --> INVESTIGATE: Remediation or approved exception
    CLOSED --> [*]
~~~

**State names are illustrative**; organizations may tailor flows. Critically:

- **REVOKE_DECIDED** means only that the reviewer requested removal.
- **REMEDIATING** means the connector or admin is processing it.
- **VERIFIED** requires target evidence within scope/SLA.
- **CLOSED** must record actual status and approved exceptions without hiding target failures.

### Preventing Premature Closure

A campaign with 400 KEEP and 100 REVOKE decisions cannot be considered remediated if **20 REVOKEs still lack readback**. Reviewer completion may be 100%, while **remediation verification is only 80/100 = 80%** on items requiring removal.

## 20. Application Review from Snapshot to Effective Access

### Input Data

Retrieve application accounts/entitlements, binding each record to:

- **Target account ID and environment/tenant.**
- **HR/IGA subject ID** or an unmapped-account flag.
- **Entitlement ID/version, grant source, and state.**
- **Application owner, business/data owner, policy.**
- **Observed usage**, only when telemetry is trustworthy.
- **Grant validity and last approved review.**
- **Risk/SoD sensitivity** and target revocability.

### Reconciling Across Entitlement Sets

\[
\text{PotentialExcess} =
\text{EffectiveAccessAtApp} \setminus \text{DesiredAccessNow}
\]

This is a **conceptual framing**. Under RBAC/ABAC, permissions span objects, tenants, and time; set comparison must normalize action/resource/context rather than comparing role names alone.

| Reconciliation Bucket | Meaning | Suggested Action |
| --- | --- | --- |
| **MATCHED** | Present in both desired state and effective access. | Review necessity, risk, and TTL; never auto-KEEP all. |
| **EXCESS_CANDIDATE** | Effective access lacks matching current basis. | Prioritize owner review, REVOKE/CHANGE, or locate missing approval. |
| **MISSING_REQUIRED** | Approved access not yet permitted by app. | Investigate provisioning/false deny; do not add wildcards. |
| **ORPHANED_IDENTITY** | Unmapped account or missing owner. | Investigate, contain sensitive rights, link carefully. |
| **UNVERIFIED** | Unable to read/probe target access. | Coverage gap, owner, SLA, compensating controls. |
| **EXCEPTION_APPROVED** | Scoped, time-bound policy exception. | Track expiry and prove automatic revocation. |

**“Low usage” does not automatically place a right into EXCESS_CANDIDATE.** It becomes a candidate only when misaligned with valid need or paired with other signals.

## 21. SQL Example: Detecting Accounts and Entitlements for Review

This SQL assumes a **custom-designed schema**, not directly applicable to Google Workspace, Microsoft Entra ID, SCIM, or a specific IGA vendor. It illustrates joining **target accounts**, **desired access**, and **snapshots**.

~~~sql
-- Same measurement/review run snapshot; identifiers normalized.
SELECT
    a.review_run_id,
    a.application_id,
    a.target_account_id,
    a.subject_id,
    a.tenant_id,
    e.entitlement_id,
    e.grant_source,
    e.is_effective,
    CASE
      WHEN a.subject_id IS NULL THEN 'ORPHANED_IDENTITY'
      WHEN e.verification_status <> 'VERIFIED'
        THEN 'UNVERIFIED'
      WHEN d.subject_id IS NULL THEN 'EXCESS_CANDIDATE'
      ELSE 'MATCHED'
    END AS review_bucket
FROM application_account_snapshot a
JOIN application_entitlement_snapshot e
  ON e.review_run_id = a.review_run_id
 AND e.target_account_id = a.target_account_id
 AND e.application_id = a.application_id
LEFT JOIN desired_entitlement_snapshot d
  ON d.review_run_id = a.review_run_id
 AND d.subject_id = a.subject_id
 AND d.application_id = a.application_id
 AND d.tenant_id = a.tenant_id
 AND d.entitlement_id = e.entitlement_id
 AND d.approval_status = 'APPROVED'
WHERE a.review_run_id = :review_run_id
  AND e.is_effective = TRUE;
~~~

### Production SQL Caveats

- Direct entitlement ID matching **does not evaluate** role inheritance, tenant expressions, ABAC conditions, or permission wildcards. Use appropriate resolvers/policy engines.
- **Do not treat every account lacking an HRIS ID as an attacker**: it could be a technical account or guest in a separate registry.
- Missing approval records might stem from IGA sync issues; have owners verify before labeling a grant confirmed excessive.
- If an app lacks a collector, SQL alone cannot detect missing coverage. Maintain an **`application_coverage`** table to surface uncollected targets.
- Snapshots taken at **different timestamps** require timestamps/revisions or reconciliation to prevent false positives.

**SQL generates review candidates only**; it never issues production REVOKE commands directly.

## 22. Java Pseudocode: Orchestrating an Application Access Review

This code illustrates data boundaries and checks. It is **architectural pseudocode**, not an executable IAM SDK:

~~~java
ReviewReport reviewApplication(ApprovedCampaignScope scope) {
    campaignPolicy.requireApprovedScope(scope);

    ApplicationInventory inventory =
        applicationRegistry.resolve(scope.applicationId());
    WorkforceSnapshot workforce =
        hrRegistry.currentTrustedSnapshot();
    DesiredAccess desired =
        igaPolicy.calculateForApplication(workforce, inventory, scope);
    ApplicationAccessSnapshot actual =
        targetConnector.readAccountsAndEntitlements(inventory, scope);

    ReviewReport report = new ReviewReport(scope.campaignId());

    for (ApplicationGrant grant : actual.grants()) {
        IdentityLink link = identityResolver.linkStableIdentity(grant);
        if (!link.isVerified()) {
            report.markInvestigate(grant, "identity_mapping_unknown");
            continue;
        }

        ReviewContext context = new ReviewContext(
            link.subjectId(),
            workforce.state(link.subjectId()),
            grant.applicationId(),
            grant.entitlementId(),
            grant.tenantId(),
            grant.grantSource(),
            scope.policyVersion()
        );

        // Reviewers must see business need and real risk,
        // not just a string comparison on role names.
        ReviewItem item = reviewCatalog.buildItem(
            grant, context, desired, inventory.roleDefinition(grant));

        if (context.isLeaverEffective() || item.violatesNonWaivablePolicy()) {
            remediationQueue.enqueuePriorityRevocation(item);
        } else {
            reviewerRouter.assignByAuthority(item);
        }
        report.add(item);
    }

    report.recordCoverage(inventory, actual.readbackCapabilities());
    auditStore.persistMetadataWithoutSecrets(report);
    return report;
}
~~~

This snippet alone does not verify target enforcement. After **REVOKE/CHANGE**, a separate job must run:

~~~java
RevocationEvidence applyReviewDecision(ApprovedDecision decision) {
    decisionPolicy.verifyReviewerAuthority(decision);
    decisionPolicy.verifyBoundSnapshot(decision);

    // Do not execute an old decision on a changed subject/target.
    LifecycleState state =
        hrRegistry.current(decision.stableSubjectId());
    decisionPolicy.assertCompatibleWithCurrentState(decision, state);

    targetConnector.applyIdempotently(
        decision.approvedTargetChange(),
        decision.idempotencyKey()
    );

    VerifiedAccess observed = verifier.readAndProbeAtTarget(
        decision.applicationId(),
        decision.targetAccountId(),
        decision.entitlementId(),
        decision.tenantId()
    );

    if (!observed.matchesApprovedDecision(decision)) {
        incidentWorkflow.openRemediation(decision, observed.safeSummary());
        return RevocationEvidence.unverified();
    }

    auditStore.recordVerifiedDecision(decision, observed.evidenceRef());
    return RevocationEvidence.verified(observed.evidenceRef());
}
~~~

### Required Production Hardening

1. **Approval authority + SoD:** Prevent self-approval of own privileges; scope decisions properly.
2. **Concurrency/idempotency:** Retries and stale events must not resurrect Leaver access.
3. **Actual vs. desired reconciliation:** Identify every alternate grant source.
4. **Application session/token handling:** Do not merely remove directory roles.
5. **Positive/negative probes:** Test API enforcement; never misread HTTP 503 as DENY.
6. **Coverage gaps:** Targets without readback must report UNVERIFIED.
7. **Privacy:** Audits must omit tokens, passwords, API keys, and full HR records.

## 23. Proper Remediation Flow After a REVOKE Decision

This stage determines the entire campaign’s effectiveness:

~~~mermaid
sequenceDiagram
    participant REV as Reviewer
    participant IGA as IGA Campaign
    participant HR as HRIS / Desired State
    participant CON as SCIM / App Connector
    participant APP as Target Application
    participant PEP as Protected API / PEP
    participant AUD as Evidence
    REV->>IGA: REVOKE grant + reason + approval context
    IGA->>HR: Revalidate subject lifecycle and policy
    HR-->>IGA: Current state + revision
    IGA->>CON: Revoke exact entitlement/account mapping
    CON->>APP: Remove direct/group role or disable account
    APP-->>CON: Applied response
    CON-->>IGA: Applied metadata
    IGA->>APP: Readback actual role/ACL/session controls
    APP-->>IGA: Observed state
    IGA->>PEP: Authorized negative probe
    PEP-->>IGA: DENY + no unauthorized side effect
    IGA->>AUD: VERIFIED result or remediation gap
~~~

### Multiple Grant Sources: Remove Until Invalid Access Ceases

Suppose someone holds FinanceApprover via both a **direct role** and a **nested app group**. If the review requires removing Approver rights, removing only the direct role is insufficient. Compute **effective access** and remove/replace invalid grants per authoritative sources without wiping valid groups used by others.

### When the Connector Succeeds Yet Outcomes Fail

A successful SCIM PATCH or API revoke might not clear local roles, caches, or issued tokens. If PEP probes still return ALLOW, status must be **REMEDIATION_REQUIRED**, never VERIFIED—requiring an owner and SLA, especially for export/admin privileges.

### Positive Control Before Negative Probe

If an API returns 503 due to downtime, never conclude access is blocked. Use a **valid test principal** to prove the endpoint is healthy and test data exists; then execute the DENY probe in an authorized environment.

## 24. Exceptions, Hard-to-Verify Rights, and Overdue Handling

Not every application supports SCIM, audit APIs, or session revocation. Reviews must establish transparent **exception and coverage-gap workflows**.

| Situation | Responsible Handling |
| --- | --- |
| Legacy app cannot export ACLs | Controlled manual export or helper tooling, documenting limits. |
| App owner departed or unresponsive | Reassign owner via workflow; escalate high-risk rights to security. |
| Target cannot disable API keys | Consider credential rotation, user revocation, gateway blocking, or compensating controls. |
| SAML SSO disabled yet local session survives | Verify SP session handling and resource policy; do not close prematurely. |
| Special right needed for DR, rarely used | Review owner/runbook and convert to JIT if appropriate; do not delete solely as dormant. |
| Temporary post-Mover handover | Scoped, approved, expiring exception with audit and revocation proof. |
| Review expires with no decision | Escalate and record UNREVIEWED; never auto-certify. |
| Cannot link account to person | INVESTIGATE; restrict high-risk access per risk policy. |

### Exception State

Valid exceptions require **application/tenant, account, entitlement, business reason, owner, approver, start–expiry dates, and compensating controls**. Upon expiry, execute revocation with proof; never let an expired exception remain marked KEEP via an old review.

**Never turn manual exceptions into permanent valid states.** If Critical verification requirements cannot be met, block, redesign, or formally accept risk under real authority—never let workers/connectors decide alone.

## 25. Practical Walkthrough: Application Review of Finance Portal

### Context

Finance Portal features:

- Finance users logging in via OIDC/SSO.
- RBAC roles **Reader, Exporter, Approver, AppAdmin**.
- ABAC constraints on **tenant, classification, and invoice status**.
- SCIM syncing select users/groups from IGA.
- Roles **directly assigned** in the app console.
- OAuth client **invoice-sync** running data sync jobs.
- A **local administrator** path for emergency recovery.

The app enters Q4 review. Snapshot time is 09:00 on 23/11; names and data are fictional for training.

### Step 1 — Inventory and Identity Correlation

| Account | Type | Recorded Access | Lifecycle Event | Priority |
| --- | --- | --- | --- | --- |
| **An** | Employee | Tenant VN Reader, direct Exporter. | Mover to Sales before review. | HIGH: residual Finance access. |
| **Binh** | Employee | Tenant VN Approver. | Leaver effectiveAt 08:30. | CRITICAL: departed account. |
| **Chi** | Employee | Tenant VN Reader. | ACTIVE Finance, duties require reading invoices. | LOW/MEDIUM per data classification. |
| **Dung** | Contractor | Temporary project Viewer. | Contract expired 20/11. | HIGH: no valid sponsor. |
| **invoice-sync** | Workload | invoice.read + export scope. | Former owner became Leaver. | HIGH: ownerless service principal. |
| **local-admin-1** | Emergency account | AppAdmin. | ACTIVE, non-SSO. | CRITICAL: independent admin access. |

**Application review surfaces all accounts on one resource**, including workloads and local admins that IdP-group-only campaigns miss.

### Step 2 — Expected Reviewer Decisions

| Review Item | Authorized Reviewer | Expected Decision | Explanation |
| --- | --- | --- | --- |
| An: Reader | Finance app/data owner | REVOKE | No longer has Finance duties post-Mover. |
| An: Exporter direct | Data owner + security | REVOKE | Sensitive export granted directly. |
| Binh: Approver | IAM deprovisioning + Finance owner | Immediate REVOKE per Leaver | Never wait for campaign close. |
| Chi: Reader | Finance manager + data owner | KEEP | Matches job function and tenant. |
| Dung: Viewer | Contractor sponsor + app owner | REVOKE | Contract expired. |
| invoice-sync: scopes | Workload owner + API/security owner | INVESTIGATE/CHANGE | Unclear owner; export may be overbroad. |
| local-admin-1: AppAdmin | Independent Security/PAM + app owner | INVESTIGATE | Ensure emergency controls and prevent self-review. |

Reviewers must see **role meaning and JML data**. If the app cannot prove a grant’s source, record an investigation instead of guessing.

### Step 3 — Remediate at Source and Target App

IAM applies approved changes:

1. Remove An’s Finance rights; remove **direct Exporter** inside the app, not just the SCIM group.
2. Disable Binh’s account, remove Approver access, and terminate app sessions/tokens.
3. Revoke Dung’s account/role after verifying exact target mapping.
4. Keep Reader for Chi, confirming no extraneous Exporter or Admin rights.
5. Transfer `invoice-sync` ownership to the current team; narrow export scope if unapproved and evaluate secret rotation.
6. Review `local-admin-1` against the emergency runbook, vault/dual control/audits; prohibit owner self-certification.

### Step 4 — Verify Effective Access

Prepare test data in tenant VN and a separate tenant to verify:

| Post-Remediation Probe | Correct Result | Proof |
| --- | --- | --- |
| An uses old token to call invoice export. | DENY within SLA. | PEP log, no export artifact. |
| Binh uses old SaaS session to call approve. | DENY. | App healthy, authorization accurate. |
| Chi reads APPROVED invoice in tenant VN. | ALLOW. | Positive control on permitted resource. |
| Chi reads invoice in another tenant. | DENY. | Tenant ABAC. |
| Dung uses account post-contract expiry. | DENY. | Disabled account + API probe. |
| `invoice-sync` calls API beyond approved scope. | DENY. | OAuth audience/scope and workload policy. |
| Regular user calls admin endpoint. | DENY. | BFLA test, independent of UI menus. |
| Valid emergency admin activation. | Controlled ALLOW. | Approval/assurance/audit and expiry match runbook. |

If Binh is disabled yet a local session still calls Approve successfully, remediation **is incomplete**, regardless of SCIM and IdP reporting success.

### Step 5 — Campaign Conclusion

The application can record:

~~~text
Review Decisions:
  KEEP=1, REVOKE=4, INVESTIGATE=2

Target Verification:
  Verified revoked=3
  Revoke still allowing access=1
  Investigation pending=2

Campaign:
  Reviewer decisions recorded? YES
  Remediation fully verified? NO
  Overall status: REMEDIATION_REQUIRED
~~~

Figures are illustrative. **Never report “campaign complete” in security terms** when any REVOKE decision still receives ALLOW at the PEP.

## 26. Testing Application Review: Scenario-Based Regression Suite

Run tests in **authorized** environments with authorized principals using synthetic data; avoid probing real accounts or querying out-of-scope customer records.

| ID | Scenario | Expected Result |
| --- | --- | --- |
| AR01 | App has users via both SSO and direct roles. | Inventory displays both grant sources. |
| AR02 | User holds same right via two nested groups. | Do not double-count effective capabilities; store all grant sources. |
| AR03 | User fails HRIS map due to email change. | INVESTIGATE mapping; no auto-delete or merge. |
| AR04 | Two local accounts share email across tenants. | Review separately by target account ID/tenant. |
| AR05 | Pre-Joiner has SCIM user pre-created before effectiveAt. | No active business access. |
| AR06 | Mover lost IdP group yet holds direct app role. | Residual access detected and remediated. |
| AR07 | Leaver has stale KEEP ticket queued to apply. | State revalidated; no re-granting. |
| AR08 | Contractor expired yet local session survives. | Review/verification fails PASS until blocked. |
| AR09 | Reviewer clicks REVOKE, SCIM succeeds, app role remains. | REMEDIATION_REQUIRED, not VERIFIED. |
| AR10 | Reviewer changes Admin to Reader; old token holds Admin. | PEP blocks admin within design SLA. |
| AR11 | Viewer role modified to include Exporter. | Role-definition drift forces re-evaluation. |
| AR12 | Account exports via personal API key. | PAT/API key included in inventory and review. |
| AR13 | Temporary grant expires yet worker still ALLOWs. | Expiry verification FAILS; resolve residue. |
| AR14 | User KEPT yet moved tenants. | Legacy-tenant access not retained against policy. |
| AR15 | Data owner self-reviews own privileged access. | Self-certification blocked or routed independently. |
| AR16 | App owner no longer ACTIVE. | Audited reassignment; no auto-KEEP. |
| AR17 | Manager confirms app need without knowing Admin role. | Authorized reviewer required for sensitive rights. |
| AR18 | Unknown usage because audit logging disabled. | Show UNKNOWN; do not mark dormant. |
| AR19 | Rarely used break-glass with valid runbook. | Review confirms controls; no auto-delete. |
| AR20 | Service account owner Leaver, workload still needed. | Transfer owner, revoke personal access, evaluate credentials. |
| AR21 | Staging OAuth client holds production scope. | Cross-environment/trust risk flagged. |
| AR22 | SCIM User `active=false` yet app API accepts old JWT. | Not VERIFIED; needs RS policy/revocation. |
| AR23 | Entitlement held via direct role and ACL. | REVOKE PASSes only when all non-policy paths terminate. |
| AR24 | Main API enforces PEP; bulk export worker lacks PEP. | Coverage gap/security regression logged. |
| AR25 | Negative probe gets HTTP 503 due to downtime. | Do not count as policy DENY. |
| AR26 | Out-of-tenant resource ID called with valid token. | Backend denies BOLA/cross-tenant access. |
| AR27 | Normal user invokes admin endpoint directly. | Backend denies BFLA. |
| AR28 | Reviewer clicks KEEP without reason on High-risk right. | Cannot complete when policy requires justification. |
| AR29 | Reviewer fails to respond past deadline. | Escalate and log UNREVIEWED; never fake APPROVED. |
| AR30 | Exception expired yet grant persists. | Revoke/verify and flag exception breach. |
| AR31 | Late Mover event arrives after Leaver. | Does not re-create role/account; check revision. |
| AR32 | Rehire reuses old email with new subject ID. | Verified identity link; no automatic historical grant restore. |
| AR33 | Snapshot and target readback differ in revision. | Flag reconciliation needed; do not compare as identical state. |
| AR34 | App connector lacks role-level readback. | Coverage gap/compensating verification per policy. |
| AR35 | Denied request still spawns export job. | No-side-effect check FAILS; fix enforcement bug. |
| AR36 | Review narrows scope from all tenants to VN only. | Connector applies only approved delta; readback shows VN only. |
| AR37 | App has 100% decisions yet 10% REVOKEs UNVERIFIED. | Separate two KPIs; do not report remediation complete. |
| AR38 | Risk model omits local admin accounts. | Inventory/policy coverage fails. |
| AR39 | OAuth client management missed in service identity review. | Add owners, token grants, and trust/impersonation paths. |
| AR40 | Partner contract canceled while reviewer clicks KEEP. | Revalidate before apply; block per live state. |

### Test Oracle and Evidence Design

Expected decisions must derive from **approved policies, live HRIS/IGA, and business owners**, never using the API under test as the source of truth. For negative tests, always confirm:

- Target/API **is healthy** via positive control.
- Test resource **actually exists** with a defined owner/tenant.
- Missing access is blocked by **authorization policy**, not network errors.
- No sensitive data leaks in responses, files, queues, or logs.
- Write tests produce **no side effects** before failing.

## 27. Auditing and Evidence for an Application Review

A record might use a structure like:

~~~yaml
campaignId: finance-review-2026-11
applicationRef: finance-portal
reviewItemId: review-item-4821
scope:
  tenantId: tenant-vn
  environment: production
identity:
  subjectRef: person-4821
  targetAccountRef: finance-account-527
  sourceRevision: hris-205
entitlement:
  id: FINANCE_APPROVER
  roleDefinitionVersion: 4
  grantSource: DIRECT_ROLE
decision:
  value: REVOKE
  reviewerRef: finance-data-owner
  authorityVerified: true
  decidedAt: "2026-11-23T03:00:00Z"
implementation:
  connectorResult: APPLIED
  targetReadback: REMOVED
  resourceAccessProbe: DENY_VERIFIED
  verifiedAt: "2026-11-23T03:06:00Z"
  evidenceRef: access-probe-527
overallStatus: VERIFIED
~~~

This is an **illustrative schema**. Items with multiple grant sources or targets require richer evidence than a single record. **Never store access tokens, refresh tokens, passwords, private keys, OTPs, session cookies, or sensitive financial data** in tickets or evidence.

### Distinguishing Four Timestamps

| Timestamp | Meaning |
| --- | --- |
| **effectiveAt** | When access ought to change per HR/IGA/policy. |
| **decidedAt** | When the reviewer made the decision. |
| **appliedAt** | When the connector/app reported applying the change. |
| **verifiedAt** | When mandatory targets were verified for effective enforcement. |

For Leavers, measure latency from **effectiveAt to verifiedAt** within scope; do not measure from decidedAt if the reviewer was late. If targets remain unchecked, report **partial/unknown** rather than fabricating a completion time.

### Minimum Audit Evidence

1. List of in-scope apps/targets and justified exclusions.
2. Account–role–ACL snapshots with sourced identity mappings.
3. Policy, role definition versions, desired state, and risk/SoD findings.
4. Reviewer identity, authority, decision, justification, timestamp.
5. Approved changes and connector/app readback results.
6. API/PEP probes for sensitive rights post-REVOKE/CHANGE.
7. Exceptions, owners, expiries, and monitoring.
8. Coverage gaps, SLA breaches, remediations, and sign-offs.

**Auditing does not replace authorization:** logs only record whether a request succeeded or failed; if policies or PEPs are flawed, complete logs still do not make access secure.

## 28. KPIs: Measuring Review Quality and Revocation Quality Separately

| KPI | Meaning | What to Watch |
| --- | --- | --- |
| **Application inventory coverage** | How many apps/tenants and account types were collected. | Do not drop legacy/high-risk apps from denominator. |
| **Reviewer completion rate** | Share of items with valid decisions. | Does not mean REVOKEs were removed. |
| **Revocation verification rate** | Share of REVOKE/CHANGE verified at target. | Distinguish config updates from effective DENY. |
| **Reviewer overdue items** | Items past review SLA by risk tier. | Absent reviewers cannot auto-KEEP. |
| **Orphaned account count** | Accounts lacking owners/valid identity mappings. | Categorize guests and workloads separately. |
| **High-risk entitlements retained** | Admin/Export/Approve rights KEPT. | Require justification, owner, and expiry/cadence. |
| **SoD findings** | Create–approve, self-grant, or banned combinations. | May depend on resource/transaction, not role name alone. |
| **Residual access after JML** | Mover/Leaver access still usable past policy cutoff. | Measure across PEP/sessions/tokens/ACLs. |
| **Revocation latency** | Time until verified DENY at mandatory targets. | Annotate SLA by risk tier. |
| **Exception aging** | Exceptions nearing/past expiry, ownerless, broad scope. | Never hide exceptions from reports. |
| **False deny / business impact** | Valid rights wrongly removed or lost post-review. | Least privilege must preserve valid work. |
| **Review data freshness** | Age of HRIS/IGA/app snapshots and policy version. | Prevent decisions on stale data. |

### Example Distinguishing Two Rates

A campaign has 200 review items. All 200 have valid decisions, meaning **100% reviewer completion**. Of those, 50 require revocation or reduction; 40 are verified at target, 5 remain pending, and 5 lack verification APIs.

\[
\text{Verification Rate} = \frac{40}{50}\times100\%=80\%
\]

**The remaining 20% cannot be counted as secure.** Report the 5 pending and 5 unverified items separately with accountable owners and compensating controls.

### Trends and Scope

If a cycle expands reviews from 10 apps to 30 apps, “orphaned” account counts may rise due to **improved coverage**, not degrading security. Compare **fixed cohorts** and disclose policy/campaign versions, app lists, and collection methods.

## 29. Data Protection, Privacy, and Result Integrity

Application reviews consolidate **HR info, app rights, projects, sensitive groups, and resource usage trails**. Reports are therefore sensitive assets, not routine internal docs.

### Data Handling Principles

- **Data minimization:** Show reviewers only needed entitlement, justification, and status details—never attach full HR files.
- **Purpose limitation:** Use access logs strictly for policy-driven access evaluation, not out-of-context personal profiling.
- **Least privilege for reviewers:** Finance reviewers should not automatically see secrets/roles across unrelated apps.
- **Retention:** Retain snapshots, decisions, audits, and exports per organizational obligations and regulations.
- **Encryption/access logging:** Protect exported identity–entitlement files; log downloads and views.
- **Token/secret hygiene:** Never include access tokens, refresh tokens, PATs, private keys, or passwords in CSVs, emails, evidence, or tickets.
- **Independent approvals:** Review admins and their own Critical rights may require separate reviewers.
- **Deletion/cleanup:** Purge temporary exports per policy; never leave snapshots in uncontrolled shared folders.

### Using Last-Used Data

A **no-activity** timestamp might reflect disabled audit logging or quarterly/DR usage. Reviewers must see **observation window, log source, logging status, and logged actions**. Never use sparse data alone to revoke valid rights or justify KEEPing out-of-policy access.

### Evidence Integrity

A console screenshot at time A, an HRIS record at time B, and a previously issued token can describe conflicting states. Sound decisions require explicit **timestamps, policy/role versions, source revisions, and target scopes**. Reconcile major timing gaps before concluding.

## 30. Common Mistakes in Application Access Reviews

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Exporting only IdP groups. | Misses local admins, direct ACLs, PATs, service principals. | Multi-source app inventory with coverage reports. |
| Asking managers “still need app?” for all roles. | Fails to distinguish Viewer from Admin/Exporter. | Review at entitlement/action/resource scope. |
| Defaulting to KEEP on reviewer silence. | Dangerous rights survive via inaction. | Risk-based escalation and handling. |
| Letting app owners self-approve own admin rights. | Self-certification, SoD gap. | Independent approver for sensitive rights. |
| Using email as sole identity key. | Mis-mapping, especially on rehire/cross-tenant. | Stable subject IDs and verified target mappings. |
| Assuming app ACTIVE equals employment ACTIVE. | Leavers keep access. | HRIS/contract source and lifecycle gates. |
| Skipping contractors/guests. | External access outlives contracts. | Sponsors, owners, expiries, dedicated reviews. |
| Omitting bots/service accounts. | Ownerless principals hold admin/wildcards. | Workload inventory, owners, credential lifecycles. |
| Reviewing assigned role names without meanings. | Catalog drift quietly expands privileges. | Versioned role definitions and action-level review. |
| Removing one group and assuming revocation. | Direct grants or cached sessions survive. | Read back all grant sources and verify APIs. |
| Treating SCIM 200/204 as final proof. | Target roles or local sessions unchanged. | Effective access probes/reconciliation. |
| Treating HTTP 503 as DENY. | Availability failures mistaken for security controls. | Positive controls and policy decision proof. |
| Deleting all rights unused for 90 days. | Breaks DR/infrequent business cycles. | Review justification, telemetry, and JIT. |
| Reviewing Leavers quarterly. | Weeks of residual exposure. | Event-driven deprovisioning; review is detective. |
| Tracking only review completion. | Unremoved REVOKEs masked as “complete.” | Track remediation verification separately. |
| Skipping bulk/export/async paths. | Secondary APIs lack PEPs. | Coverage across actions and execution paths. |
| Approving based on stale snapshots. | Movers/Leavers get re-provisioned. | HR revisions and pre-apply revalidation. |
| Creating exceptions without expiry. | Temporary grants turn permanent. | TTL, owner, auto-revoke, and re-review. |
| Lacking partial failure handling. | Some roles drop while others persist. | Reconciliation, idempotent retry, PARTIAL status. |
| Ignoring post-review missing access. | Blocked users seek workarounds. | Positive tests and missing-required metrics. |
| Unmanaged exported evidence files. | Leaks PII and privilege maps. | Encryption, ACLs, retention, and cleanup. |

## 31. Checklist for Closing an Application Access Review

Before declaring a campaign satisfactory, verify all categories:

1. **Approved scope:** Application ID, environments, tenants, time window, review period, and exclusions documented.
2. **Valid app owner:** Lead owner is ACTIVE, authorized, and not self-certifying own privileges.
3. **Complete inventory:** Users, guests, contractors, local admins, workloads, roles, groups, ACLs, tokens/capabilities, and temporary access.
4. **Identity linking:** Stable subject IDs, target account IDs, tenant mappings, and orphaned identities resolved or escalated.
5. **Role definitions:** Accurate versioned role/permission content including inheritance and direct grants.
6. **Current JML sources:** HRIS/contract registry, IGA approvals, effectiveAt/revisions reconciled.
7. **Business necessity:** Owners determine who needs what and why, not merely rubber-stamping existing access.
8. **Risk/SoD:** Admin, export, payment approval, impersonation, tenant boundaries, and conflicts evaluated.
9. **Authorized decisions:** KEEP/CHANGE/REVOKE/INVESTIGATE/EXCEPTION backed by justification, reviewer, and timestamp.
10. **No silent keeps:** Unreviewed items escalated; zero auto-certification.
11. **Approved snapshots:** Entitlements, targets, scopes, and durations unaltered post-approval.
12. **Source/target remediation:** Groups, direct ACLs, local roles, accounts, secrets, and residual channels updated.
13. **Sessions/tokens:** Expiry/blocking of access tokens, refresh tokens, local sessions, and PATs checked per SLA.
14. **No unauthorized effects:** DENY blocks APIs without spawning unauthorized files, jobs, messages, or mutations.
15. **PEP readback:** Critical REVOKE/CHANGE items carry effective enforcement evidence per tenant/resource.
16. **Workloads:** Owners, service accounts, environment trusts, secret age/scope, and decommissioning assessed.
17. **JML latency:** Residual access post-Mover/Leaver measured accurately without equating connector acks to verifiedAt.
18. **Coverage gaps:** Hard-to-observe apps/targets carry owners, risk tiers, due dates, and compensating controls.
19. **Exception governance:** Exceptions carry scope, approvals, expiries, and post-expiry verification.
20. **Dual reporting:** Reviewer completion **and** remediation verification, false denies, and residual risk.
21. **Audit/data security:** Sourced, versioned, timestamped evidence free of credentials or excess data.
22. **Closure/sign-off:** All mandatory targets met or residual items transparently flagged **PARTIAL/BLOCKED/EXCEPTION_APPROVED**—never falsely marked VERIFIED.

**Acceptance principle:** Reviewer responses reflect a **governance** milestone; changed and verified application access reflects an **enforcement** outcome. A credible campaign requires both.

## 32. Self-Check Questions

**Q1.** How does application-centric review differ from user-centric review?

**Answer:** Application-centric review starts from one application and lists every account, workload, role, ACL, and permission tied to it. User-centric review starts from one identity and spans multiple apps. Both perspectives complement each other.

**Q2.** Why is a manager confirming “the employee still needs Finance Portal” insufficient?

**Answer:** The employee might need Reader while holding Approver, Exporter, or AppAdmin. Entitlements and scopes must be reviewed individually, especially for sensitive rights and SoD.

**Q3.** The IdP removed a Leaver’s groups. Can Finance Portal access be assumed fully revoked?

**Answer:** No. The app may still hold direct roles, ACLs, local sessions, PATs, or stale JWT access tokens. Verify execution paths at the application within SLA.

**Q4.** Should `invoice-sync` running on Client Credentials be reviewed?

**Answer:** Yes. Workloads need owners, purposes, scopes/audiences, trust boundaries, expiries, and dedicated credential lifecycles. Do not treat service accounts like employees or omit them from campaigns.

**Q5.** Why avoid using email to link all accounts in a review?

**Answer:** Emails can change, collide, recycle, and repeat across tenants. Stable identity IDs and target account IDs with verified mappings are essential.

**Q6.** A reviewer clicks REVOKE and the connector returns HTTP 204. Is it finished?

**Answer:** Not necessarily. Read back roles/ACLs and probe PEP authorization; sessions/tokens or another grant source might still allow actions.

**Q7.** An app has 100% of items decided, yet 10% of REVOKEs remain unexecuted. Can the campaign close safely?

**Answer:** No. Report reviewer completion and remediation verification separately. Remaining access needs owners, risk levels, deadlines, and PARTIAL/REMEDIATION status.

**Q8.** Must access unused for 180 days always be revoked?

**Answer:** No. Disaster recovery or periodic tasks may be valid, and telemetry may be incomplete. Check business justification, ownership, risk, and JIT options.

**Q9.** Why must application reviews inspect role definitions too?

**Answer:** A role’s underlying permissions may change after assignment or since the last review. A role named “Reader” might have gained export/admin rights, so KEEP decisions must reflect actual capabilities.

**Q10.** A tester gets HTTP 503 when calling an API with a Leaver account. Does that count as a valid DENY?

**Answer:** No. 503 indicates an availability error, not authorization denial. Run a positive control and verify policy-based enforcement denial.

**Q11.** For Movers, why test both DENY on old access and ALLOW on new access?

**Answer:** To ensure legacy excess rights are gone while legitimate duties in the new role continue uninterrupted; blanket DENY disrupts business.

**Q12.** If a legacy app cannot expose live roles for readback, how should we conclude?

**Answer:** Record a coverage gap/UNVERIFIED, establish suitable compensating verification with an owner and deadline—never mark PASS simply because no failure was observed.

**Q13.** Why distinguish application accounts, IdP subjects, and SCIM `User.id`?

**Answer:** They are distinct identifiers across separate systems; poor mapping leads to revoking the wrong person, creating duplicate accounts, or missing local privileges.

**Q14.** What evidence is needed to close a REVOKE review item?

**Answer:** Approved decision and verified reviewer authority, exact subject/target/entitlement/scope, timestamps and policy revisions, connector/app readback, effective-access DENY evidence, resolution of related sessions/tokens/ACLs, and secure audit logging.

---

**Remember:** **Application-centric review is more than confirming someone still needs to log into an app.** It reconciles **all human and workload identities, roles, ACLs, local accounts, tokens, and access paths** against business need, least privilege, and live **Joiner–Mover–Leaver** states. Its ultimate value rests on two pillars: **authorized stakeholders make accurate decisions**, and **invalid access is truly blocked at the application/PEP**, backed by evidence to eliminate **residual access**.
