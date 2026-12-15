# External Users in Identity Lifecycle Management (IAM)

## 1. Who is an external user and why do they require separate management?

In **Identity and Access Management (IAM)**, an *external user* is a **human user** who needs access to an organization's resources but does not belong to the internal workforce directly managed by that organization. They may be partner employees, contractors, independent auditors, implementation specialists, invited collaborators, or customers using a service.

For example: Company A provides an order management portal for Company B. Company B's employee logs in to view B's orders on A's system. To A, that employee is an external user, even though they are an internal employee of B. A's IAM policy must control **what they are allowed to do within A's resources**, even when B is responsible for authenticating them.

The difficulty lies at the organizational boundary:

- **Who verifies the human user?** It could be the partner's IdP, a Customer IAM (CIAM) system, or the application-providing organization itself.
- **Who grants and takes accountability for permissions?** The resource owner and the *sponsor* on the side of the access-providing organization.
- **Who knows when the user leaves the partner or their contract ends?** Usually the partner side, so the access-granting system must have synchronization mechanisms, periodic reviews, and automatic expiration.
- **Who revokes sessions and permissions on target systems?** The IAM system and the applications enforcing permissions within the scope of the resource-providing organization.

**External user is not synonymous with external IdP.** An external user is the accessing principal; an IdP is the system that authenticates and issues identity information. An external user may use the provider's internal IdP (a guest account) or their own organization's IdP (federation). In addition, an external user differs from a **service account/workload identity**: a service account serves machine processes, API integrations, or automated tasks, requiring a separate lifecycle and authentication method.

### Common models

| Scenario | Identity and authentication | Access provisioning in target system | Prominent risks |
|---|---|---|---|
| B2B partner employee | Sign in via partner IdP using SAML/OIDC or via a guest account | Roles scoped by tenant, project, contract | Permissions persist after the employee leaves the partner |
| Contractor/consulting firm | Guest account or federation depending on integration level | Task-based permissions, short validity, with a sponsor | Accounts without an accountable owner |
| B2C customer user | CIAM, social login, or appropriate IdP | Permissions bound to the customer's own account and data | Identity confusion and access to another customer's data |
| External auditor | Identity verified and approved per engagement | Primarily read-only permissions, with an expiration date | Downloading data beyond scope or permissions not removed |

**Core principle:** Successful authentication only answers "who is this person according to the IdP"; the resource system must still decide for itself "which resources this person can access, with what actions, and for how long".

## 2. Components that make up an external identity

A design can model an external user identity using separated components:

| Component | Meaning | Example |
|---|---|---|
| Identity source | Where the origin identity is asserted and managed | Company B's IdP |
| Stable subject identifier | Stable identifying key within the source's scope | OIDC `(issuer, subject)` pair |
| Local principal / guest record | Representative record at organization A | Guest ID 3842, status active |
| Organization membership | Which partner/tenant this person belongs to at A | Tenant "B", contract C-2026 |
| Authorization grants | Roles, conditions, and resource scope | Viewer of project P42 |
| Sponsor / owner | Person or unit accountable for approving access | Project P42 owner at A |
| Access validity | Duration, status, conditions to maintain access | Expires 2026-12-31 |
| Audit evidence | Trail of granting, usage, modification, and revocation | Who approved, what changed, when |

### Do not use email as the sole identity key

Email is a convenient attribute for communication, but it can change, be recycled, or collide across organizations. With OIDC, accounts should be linked using the **(iss, sub)** pair after validating the token according to rules. With SAML, use an identifier agreed upon as stable within an authentication source, such as a persistent NameID or a verified immutable identifier attribute. When changing IdP, linking to the new identity must go through a controlled verification process.

Do not automatically merge two accounts solely because their emails match, and do not infer permissions from an email domain. For example, "@partner.example" may help check organizational affiliation, but it **does not prove** an individual is permitted to view all projects of that partner.

### Authentication and authorization flow diagram

~~~mermaid
flowchart LR
    U["External user"] --> APP["Application / Service Provider"]
    APP <-->|"OIDC / SAML SSO"| IDP["Partner IdP"]
    IDP -->|"SCIM if implemented"| DIR["A's guest directory / IAM"]
    DIR --> POLICY["RBAC / ABAC + tenant scope"]
    APP --> POLICY
    POLICY -->|"Allow or deny"| R["A's resources"]
    SP["Sponsor / resource owner"] -->|"Approve and review"| DIR
    AUD["Audit log"] <-->|"Grant and access events"| APP
    DIR --> AUD
~~~

The diagram illustrates **distinct** flows. OIDC/SAML serves login and identity assertion; SCIM (if present) synchronizes the lifecycle of user records; RBAC/ABAC and tenant scope decide access permissions. Not every federation integration supports SCIM.

## 3. Joiner–Mover–Leaver lifecycle of an external user

For external users, Joiner–Mover–Leaver (JML) remains the foundational model, but triggers often come from **contracts, partners, projects, and sponsors**, not solely from an internal HR system.

~~~mermaid
stateDiagram-v2
    [*] --> Requested: Invite / access request
    Requested --> Active: Verify + approve + grant access
    Requested --> Rejected: Does not meet criteria
    Active --> Active: Mover / scope change / review
    Active --> Suspended: Incident, risk, or re-verification needed
    Suspended --> Active: Approved for restoration
    Active --> Revoked: Expired / left partner / contract ended
    Suspended --> Revoked: Request closed or expired
    Rejected --> [*]
    Revoked --> [*]
~~~

### 3.1. Joiner: onboarding and initial access provisioning

Typical Joiner process:

1. **Generate a valid request.** The sponsor specifies the partner, access justification, application, resources, role, and expiration date. Do not accept a request for "full admin permissions" when the job only requires viewing reports.
2. **Verify relationship and identity.** Check that the partner has a valid contract, the identity is verified, the invitation reaches the right person, and that person still belongs to the invited unit. The level of verification is proportional to resource sensitivity.
3. **Accountable approval.** The resource owner or authorized delegate approves according to policy. Sensitive permissions may require additional approvals and stricter conditions.
4. **Create or link the IAM record.** Bind the IdP identifier with the local principal/guest, partner organization, sponsor, validity period, status, and data scope. Avoid creating unmanaged duplicate accounts.
5. **Grant least privilege.** Use RBAC groups/roles and ABAC conditions to restrict by tenant, project, data type, time, or device when appropriate.
6. **Establish secure access.** Prefer trusted SSO/federation, appropriate MFA (prioritizing phishing-resistant MFA in sensitive positions), reasonable session lifetimes, and anomalous login monitoring.
7. **Record evidence.** Store the request, approver, granted permissions, scope, expiration date, and account creation event.

Two common account provisioning methods:

- **Pre-provisioning:** Creating the account before login via an invitation workflow, API, or SCIM. Suitable when permissions must be confirmed in advance, a user list exists, and a reliable sync source is available.
- **Just-in-time (JIT) provisioning:** Creating the record when the user first signs in via federation. Must be bound to the organization, an invitation/approval condition, and least privilege; a successful login must never automatically grant access to sensitive data.

Example: Partner B needs access to project P42 for reconciliation. After A's project owner approves, IAM creates a guest for B's user, assigns tenant=B, role=report_viewer, project=P42, and sets expiration to the end of the contract. The user logs in via B's IdP; the application only permits reading reports belonging to P42.

### 3.2. Mover: changing roles, scope, or relationships

Mover occurs when a user switches projects, changes duties, moves units within the partner, changes contracts, or transitions from read-only to operational permissions. These events must lead to **re-evaluating permissions**, rather than accumulating old and new permissions.

Safe process:

1. Receive change signal from the partner, sponsor, contract, IAM, or access review campaign.
2. Compare current permissions against permissions needed for the new assignment, including tenant, groups, environments, and data.
3. Revoke permissions no longer appropriate before or simultaneously with granting new ones; require re-approval if elevating privileges.
4. Update groups/roles/attributes in IAM and target applications; verify synchronization and enforcement at the authorization point.
5. Record before/after permissions, reason, approver, and applied outcome.

**Example:** Employee B leaves P42 and is moved to P51. If IAM only adds P51 permissions and forgets to remove P42, this person retains *residual access*. Proper design must remove P42 permissions and grant P51 under a new request; if P51 belongs to a different tenant, separate approval and data-sharing grounds are required.

### 3.3. Leaver: termination and permission revocation

Leaver is triggered by resignation at the partner, contract termination, invitation expiration, sponsor withdrawing access, the partner organization losing eligibility, or a security incident.

It is necessary to distinguish **no longer able to log in** from **no longer having access**. An account disabled at the partner IdP may still hold active application sessions, API tokens, group memberships, or shared data in target systems.

Reference processing order:

1. Mark the identity or membership at the resource provider as suspended/revoked as soon as the revocation event takes effect; block new grant decisions.
2. Revoke group memberships, roles, policy bindings, data shares, and permissions in downstream applications. For sensitive permissions, verify actual state at the target application.
3. Invalidate sessions/refresh tokens where manageable; revoke credentials and API tokens owned by this individual, and handle related key copies according to policy.
4. Block effective access from already-issued access tokens using appropriate mechanisms (short-lived tokens, status checks at the resource server, or supported revocation mechanisms). Do not assume locking an account immediately invalidates already-issued JWTs.
5. Retain or delete data according to retention, legal, and privacy policies; do not delete audit trails that must be preserved. Disabling first and deleting later can be used.
6. Reconcile account and permission lists across systems; record completion evidence and detect sync failures.

When partner events arrive late or not at all, the system still needs **mandatory expiration dates**, re-approval mechanisms, and checks for sponsorless accounts. This is a guardrail against residual permissions.

## 4. How do IdP, SSO, SCIM, RBAC, and ABAC work together?

| Mechanism | What question does it answer? | Proper use in external-user IAM |
|---|---|---|
| **IdP** (Identity Provider) | Who authenticates the user? | Issues identity assertions/tokens; establishes trust with relying applications |
| **SSO via OIDC/SAML** | How does the user perform federated login? | Authenticates via a trusted IdP; the application validates the token/assertion and creates a session |
| **SCIM** | How are user/group records created, updated, and deactivated? | Synchronizes lifecycle when both systems integrate, handles drift and retries |
| **RBAC** | Which role has which permission set? | E.g., partner_viewer, auditor_readonly, project_editor |
| **ABAC** | Which additional conditions must hold? | Tenant, project, active contract, classification, time |
| **PAM/JIT elevation** | When is temporary privilege elevation allowed? | Requires approval, short-lived privileged session, monitoring, and revocation |
| **Access review** | Are current permissions still needed? | Sponsor/resource owner confirms periodically and upon changes |

### Federation verification and trust boundaries

When receiving an OIDC ID token, the application must verify signature, issuer (iss), audience (aud), expiration (exp), nonce/login flow binding where applicable, and other configured security requirements. With SAML, it must verify signature, issuer, audience, timing, recipient/destination, and assertion conditions. Do not trust a "role" field sent directly by a partner IdP unless it has been mapped under a specific trust policy and contract.

Even after valid authentication, the application needs to check that the user record is still active, membership is valid, sponsor/contract remain eligible, and permissions match the requested resource. These checks must be performed at the resource access point, not only in the user interface.

### What does SCIM help with and what does it not replace?

SCIM standardizes user/group management operations between systems that implement it. For example, a provisioning system with appropriate permissions can send a request to deactivate a user at a target system:

~~~http
PATCH /scim/v2/Users/7e18b2 HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {
      "op": "Replace",
      "path": "active",
      "value": false
    }
  ]
}
~~~

This is an illustrative example of a standard SCIM PATCH, not proof that every IdP or application supports this operation. The sync system must authenticate the sender, use least privilege, handle errors/retries, and reconcile state after the call. **SCIM does not automatically terminate application sessions**, does not replace access approvals, and does not guarantee downstream resources were revoked if the integration fails.

### Tenant- and project-scoped authorization

Policy example in pseudocode:

~~~text
allow(request, principal, membership, grant):
    if principal.status != "active": deny
    if membership.status != "active": deny
    if current_time >= membership.expires_at: deny
    if membership.tenant_id != request.tenant_id: deny
    if grant.project_id != request.project_id: deny
    if request.action not in grant.allowed_actions: deny
    if request.data_classification exceeds grant.clearance: deny
    return allow
~~~

A "viewer" permission should not take effect across every tenant. In a multi-tenant SaaS system, backend tenant checks are mandatory, even when the front-end already hides resources the user is not permitted to view. When a user holds multiple memberships, an explicit access context must be selected and authorization evaluated against the corresponding membership.

## 5. A practical scenario: partner invited to an operations portal

Suppose Company A manages an operations portal for multiple suppliers. Company B needs two people to participate in the "Fulfillment 2026" project:

| Time | Event | Proper IAM handling | Required evidence |
|---|---|---|---|
| Day 1 | B requests two accounts to view reports | Sponsor A approves, links identities from IdP B, assigns project viewer with 90-day expiry | Request, identity, sponsor, role, scope, expiry |
| Day 10 | One person needs to process orders | Evaluate and approve additional editor permission in the exact project; can be time-bound | Who elevated permissions, reason, expiry, before/after permissions |
| Day 30 | One person moves to another project | Remove old project membership, evaluate new permissions after approval | Mover event and sync result |
| Day 60 | B notifies that the remaining person resigned | Lock access at A, revoke sessions/grants, reconcile downstream | Event receipt timestamp, disable, revoke, verification |
| Day 90 | Invitation period expires | Automatically expire permissions; renew only if sponsor confirms need | Expiry/review and renewal or revocation result |

Bad case: B has locked the account in IdP B, but A only authenticates users at login time. An already-open session or cached permissions in application A can still persist. Therefore, A needs session management, expiration, membership status, and revocation mechanisms within its own services.

## 6. Access review and ensuring no residual access remains

**Access review** is the activity of reviewing current permissions against job needs. For external users, at minimum you should verify:

- Does the user still work with the partner and remain sponsored by a valid sponsor?
- Are the contract, project, and data processing purpose still valid?
- Are there excess permissions, privileged roles, or memberships crossing tenants/projects?
- Are there accounts with no logins for a long time, without an owner, or expired yet still active?
- Do downstream applications accurately reflect the revoked status?
- Is any external user owning tokens, API keys, or automated integrations that require responsibility handover?

Review frequency should be based on sensitivity and risk: privileged permissions/sensitive data are reviewed more strictly than regular permissions. Beyond periodic reviews, events such as sponsor change, project transfer, contract amendment, resignation, and anomalous login detection must trigger immediate evaluation when appropriate.

**Separate three concepts to avoid mistakes:**

1. **Authentication state:** Does the IdP accept login?
2. **Local access state:** Are the user's record and permissions at the resource still valid?
3. **Active sessions/credentials:** Do issued sessions, tokens, API keys, or shared permissions continue to work?

Complete termination can only be asserted once all relevant layers have been processed and verified.

## 7. Security, privacy, and auditing

### Common risks and corresponding controls

| Risk | Cause | Recommended controls |
|---|---|---|
| Orphan account | Sponsor resigned or contract expired | Mandatory owner, access expiry, automatic suspension, and review |
| Privilege creep | Mover only adds permissions | Compare before/after permissions, remove old permissions, recertification |
| Wrong tenant/cross-tenant access | Permission checks role without checking scope | Tenant isolation in every query, backend policy |
| Account compromise | Weak MFA, phishing, or forwarded invitation | Strong MFA, expiring invitations, login risk checks |
| Identity mis-linking | Using email as an immutable identifier | Link via trusted issuer identifier, controlled account linking process |
| Partner leaves but session persists | Only disabled at IdP or slow sync | Revoke sessions/tokens where supported, resource server status checks |
| Over-provisioning | Blindly trusting groups/roles sent by partner | Resource-owner-controlled role mapping, least privilege |
| Insufficient evidence | Only logging logins | Log creation, approval, granting, changes, reviews, revocations, and sync errors |

Useful audit events can record: internal user ID and external subject, issuer, tenant, resource, action, before/after state, timestamp, requester/approver, event source, correlation ID, and applied outcome in the target application. Audit log access must be restricted, integrity protected, and retention schedules followed. Do not write passwords, usable tokens, or unnecessary personal data into logs.

With third parties, cross-organizational data transfers are also subject to contractual requirements and applicable data protection laws. IAM only enforces permissions per policy; lawfulness of processing purpose, retention periods, and data-sharing mechanisms still require separate governance.

### Operational metrics to track

- **Time to revoke access:** From receiving the leaver event until target systems confirm deactivation.
- **Number of expired external users still active.**
- **Number of accounts without a valid sponsor/owner.**
- **On-time access review completion rate**, and revocation rate after review.
- **Number of unresolved or unreconciled provisioning/deprovisioning sync errors.**
- **Number of external users with privileged access** and usage level of those privileges.

Set thresholds and SLAs based on system risk, rather than assuming one number fits every account type.

## 8. Special scenarios requiring explicit design

**Partner changes IdP or domain.** Do not automatically transfer all permissions based on the new email. Organization vetting, controlled identity mapping, duplicate account checks, and revoking old trust upon completion are required.

**User belongs to multiple organizations.** Do not merge all permissions into one shared role. Maintain per-organization membership and scope, explicitly select the active tenant, and record the tenant in authorization/audit decisions.

**User is both an internal employee and has a partner relationship.** Permissions and roles may need to be separated by work context; avoid automatically inheriting internal permissions into external contexts or vice versa.

**Federation/SCIM fails or partner does not send resignation events.** Establish drift checks, bounded retries, alerts, and independent expiration/review mechanisms. For verification failures or suspicious states, access policy for sensitive resources should follow deny-by-default.

**External user needs automated operations via API.** If the task is executed by a program, use a workload identity/service account with an owner, managed credentials, and dedicated permission scope. Do not share an external user's password or use a human account as a long-running robot.

## 9. External-user lifecycle design checklist

Before deployment, the IAM team and application owners can verify:

1. Clear classification of external users, partners, tenants, and access purposes.
2. Defined requester, sponsor, resource owner, and approval workflow.
3. Stable identifiers, secure account linking, and vetted IdP trust.
4. Risk-based MFA/session policy, and full token/assertion verification.
5. Access expiry, least-privilege roles, and backend tenant/project checks.
6. Joiner, Mover, and Leaver workflows with specific event sources and accountabilities.
7. Ability to revoke local accounts, groups, sessions, and downstream permissions; with outcome reconciliation.
8. Access review schedule, orphan account handling, and privileged access handling.
9. Audit logs, sync failure alerts, and revocation latency metrics.
10. Fallback plan when federation/SCIM is unavailable or the partner ends collaboration.

## 10. Self-check

**Question 1:** A partner employee has been locked at the IdP, yet they are still able to use your application. Has IAM completed Leaver?

**Answer:** Not yet. You must check active sessions, valid tokens, local memberships, grants, and permissions in target systems; perform revocation and verify effectiveness.

**Question 2:** An OIDC ID token contains an email matching the partner's domain. Can the administrator role be assigned automatically?

**Answer:** No. Email/domain is not proof of authorization. You must verify the token's issuer/audience, bind the stable subject, and apply approvals, role mapping, scope, and policies of the resource-owning organization.

**Question 3:** When moving an external user from project P42 to P51, what is the most critical action?

**Answer:** Evaluate permissions needed in P51, revoke P42 permissions no longer needed, and grant new permissions only after meeting approval criteria; verify enforcement at the application.

**Question 4:** Does deploying SCIM eliminate the need for access reviews?

**Answer:** No. SCIM synchronizes records according to a configured source, but events can be missed, syncs can fail, or it may not reflect permission needs per contract/project. Access reviews remain necessary to detect residual permissions.

## Conclusion

External users are a critical link in **identity lifecycle management** within an IAM system because access crosses administrative boundaries between organizations. An effective design coordinates **IdP and SSO for authentication**, **SCIM or provisioning workflows for synchronization**, **RBAC/ABAC to restrict permissions**, together with **sponsors, access expirations, access reviews, and audits** to maintain control throughout Joiner–Mover–Leaver. The goal is that every external person holds only the exact permissions needed for the current collaboration, and those permissions are verifiably revoked as soon as the reason for them ceases to exist.
