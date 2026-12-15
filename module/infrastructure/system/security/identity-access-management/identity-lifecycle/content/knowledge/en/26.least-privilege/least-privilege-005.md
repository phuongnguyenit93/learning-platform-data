# Context-Aware Access in Least Privilege: Right Scope, Right Time, Right Conditions

**Context-aware access** (*context-dependent privileges*) is a way of applying the **Least Privilege** principle so that an identity can only use **permissions required for a specific action, resource, and situation**, within permitted times and conditions. Instead of permanently granting every permission someone might need, the system checks **who the principal is, what task they are doing, which resource they want to touch, at what time, and with what authentication session, device, and risk signals** before permitting access.

For example, a finance employee holds role `PaymentApprover` yet **is not automatically allowed to approve every payment**. Approval may apply only to transactions in an assigned unit, within approved limits, when the approver **differs from the creator**, the login session completed appropriate MFA, and the work record remains active. For production admin rights, the system can require **Just-in-Time (JIT)** activation tied to a ticket that automatically expires when the maintenance window ends.

This lesson sits in the **Least privilege** chapter of the **IAM (Identity and Access Management) identity lifecycle** module under **Joiner–Mover–Leaver (JML)**. It connects **HRIS, IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and reducing residual access**. The goal is turning business needs into **conditional least privilege**, knowing trusted context sources, and verifying that conditions are enforced at target systems—not merely shown in configuration or UI.

> **Core principle:** A permission assigned to an identity **does not necessarily** mean a permission usable **at all times, everywhere, and on every resource**. Yet a contextual condition also **does not replace revoking permissions when justification ends**: stale privileges must be reviewed and deprovisioned per JML.

## 1. Distinguishing assigned, activated, and enforced permissions

"The user has permission" is an imprecise statement without scope. Modern IAM systems should separate at least four layers:

| Layer | Question | Example |
| --- | --- | --- |
| **Eligibility / entitlement** | Does the user have justification and approval to **potentially hold** this permission? | Lan qualifies for `FinanceReportReader` due to a valid Finance assignment. |
| **Assignment / provisioning** | Have the role, group, scope, or policy been **written to the target app**? | SCIM added Lan to the reporting group in the Finance Portal. |
| **Activation / session context** | Is this permission currently **activated** in the allowed session or time window? | Admin role is activated only after JIT approval for 30 minutes. |
| **Request-time authorization** | For a **specific** resource and action, does the system allow execution? | `GET /reports/123` succeeds only if tenant/department match and permission remains valid. |

An identity may be eligible without being provisioned; have a provisioned role not yet activated; hold a valid session yet be denied a specific resource; or have a role removed while **old sessions/tokens remain valid** if the app fails to block them.

### 1.1. Least privilege is not just "fewer roles"

Some systems reduce role count on paper by collapsing all features into `SuperUser`. The user "has only one role" yet holds far too many permissions. Least privilege must evaluate simultaneously:

1. **Minimal actions:** `read` only when `update/delete` is unneeded.
2. **Minimal resource scope:** only the right project, department, tenant, or dataset.
3. **Minimal time:** only during a shift, JIT ticket, or valid assignment period.
4. **Necessary safety conditions:** identity status, AuthN assurance, device/risk context per policy.
5. **Minimal principals:** only people/workloads that genuinely need access.
6. **Minimal access paths:** no uncontrolled local accounts, tokens, direct grants, or fallback privileges.

**Least** does not mean always denying as much as possible. Access must remain **sufficient to complete legitimate duties**, while shrinking the attack surface and abuse window.

### 1.2. Example: right role name, wrong scope

~~~text
Role:             ReportReader
Permission:       report:read
Subject tenant:   tenant-vn
Subject unit:     Finance-VN
Resource:         report-2026-Q4
Resource tenant:  tenant-sg
Resource unit:    Finance-SG

Role check:       PASS
Tenant condition: FAIL
Final decision:   DENY
~~~

If the system checks only the role without checking tenant and target metadata, `report:read` becomes permission to **read every report**—exceeding true need.

## 2. Four context dimensions of an access decision

A context-aware access expression can evaluate **subject, action, resource, and environment**:

~~~mermaid
flowchart TD
    S["Subject: identity, assignment, role, account state"] --> P["Authorization policy"]
    A["Action: read, approve, deploy, export"] --> P
    R["Resource: tenant, owner, classification, project"] --> P
    E["Environment: time, device, assurance, risk"] --> P
    P --> D{"Permit conditions satisfied?"}
    D -->|Yes| ALLOW["PEP allows scoped operation"]
    D -->|No / missing trusted data| DENY["PEP denies or requires additional step"]
~~~

| Dimension | Illustrative attributes | Narrowing effect |
| --- | --- | --- |
| **Subject** | `identityId`, `employmentStatus`, `department`, `activeAssignments`, `effectiveRoles`. | Only active, justified people/relationships gain access. |
| **Action** | `invoice:approve`, `report:read`, `cluster:restart`, `secret:rotate`. | Avoids bundling read operations with sensitive changes. |
| **Resource** | `tenantId`, `department`, `projectId`, `ownerId`, `classification`. | Permissions apply strictly to the right objects. |
| **Environment** | Time, MFA level, device posture, session, risk score, production environment. | Permissions are not available unconditionally. |

A conceptual policy:

~~~text
PERMIT IF
    subject.lifecycleStatus == ACTIVE
    AND action == "report:read"
    AND "ReportReader" in subject.effectiveRoles
    AND subject.tenantId == resource.tenantId
    AND subject.department == resource.department
    AND subject.clearanceRank >= resource.classificationRank
    AND environment.authAssurance >= requiredAssurance(resource)
    AND requiredAttributesAreTrustedAndFresh
OTHERWISE DENY / UNRESOLVED according to policy model
~~~

This is **pseudocode**, not a standard DSL of SCIM, XACML, Cedar, or Rego. `clearanceRank` must derive from a **valid classification taxonomy**, not alphabetical string comparisons between `SECRET` and `CONFIDENTIAL`. MFA/assurance levels must come from trusted sources with agreed semantics.

### 2.1. "Context" is not necessarily geographic location

Context can be a **business relationship** ("approver is not creator"), **resource attribute** ("report belongs to an active project"), **JML status** ("assignment is active"), or **request time**. Location is merely an optional signal and may be insufficiently reliable.

**Never treat IP address or geolocation as strong identity proof.** VPNs, proxies, remote work, NAT, and network shifts make location unstable; an attacker inside the "corporate network" can still strike. When using network/geo context, understand its limits, privacy impact, signal provenance, and risk level.

### 2.2. Policy context vs. request-time context can differ

- **Policy definition:** who may do what, on what resource types, under what conditions.
- **Request-time data:** is the account currently active, is the action truly `approve`, does the resource belong to an approved tenant, and is MFA sufficiently fresh?

Never let a client self-assert an attribute as authoritative. For example, `request.department=Finance` must never replace `resource.department` from a trusted database or `subject.department` from verified HR records.

## 3. Common context-aware access patterns

| Control pattern | Idea | Example in IAM | Limitation to understand |
| --- | --- | --- | --- |
| **Resource-scoped role** | Role valid only over exact resource scope. | `ProjectMaintainer` for `project-alpha`. | Same role name has different scopes. |
| **Time-bound grant** | Permission carries `validFrom` and `expiresAt`. | Access project data for 14 days. | Record expiry does not auto-kill sessions/tokens everywhere. |
| **Just-in-Time (JIT) elevation** | High privilege activates only with reason/approval. | Production admin during maintenance ticket. | Requires deactivation, revocation, and verification. |
| **Just-Enough Administration (JEA)** | Admin operations bounded by command/action. | Restart one service only, not org-wide IAM. | Must be technically enforced, not merely advised. |
| **Risk-adaptive access** | Adjusts requirements based on trusted risk level. | Step-up MFA before downloading sensitive datasets. | Risk scores can be missing/changing; handle safely. |
| **Device-conditioned access** | Requires device to meet posture policy. | Managed device required for production. | "Compliant" must come from a verified source. |
| **Relationship-based condition** | Checks link between subject and resource. | Ticket assignee can edit tickets in their team. | Relationships need owners, expiry, SoD, and timely updates. |
| **Transaction-level SoD** | Checks per-transaction context. | Cannot self-approve a payment you created. | Separating roles alone may be insufficient. |
| **Emergency access** | Bounded, monitored, audited emergency exception. | Break-glass during IdP/PAM outage. | Must not become a default bypass path. |

These patterns compose. For example, an employee **holds role** `ProductionOperator`, **activates JIT** for 60 minutes, **acts only** on an approved cluster, from a session satisfying **phishing-resistant MFA**, with an open change ticket.

## 4. RBAC as foundation, ABAC constraining effective access

**RBAC (Role-Based Access Control)** groups permissions into roles; **ABAC (Attribute-Based Access Control)** additionally checks subject/resource/action/environment attributes. Context-aware least privilege usually combines both rather than choosing only one.

### 4.1. One role, many effective scopes

Suppose `FinanceReportEditor` permits `report:read` and `report:update`. You do not need a separate role for **every report** if policy narrows the scope:

~~~text
user has FinanceReportEditor
AND resource.type == "FinanceReport"
AND resource.tenantId == subject.tenantId
AND resource.department in subject.authorizedDepartments
AND action in {"report:read", "report:update"}
AND resource.state != "ARCHIVED"
~~~

Explicitly define where `authorizedDepartments` originates, which valid assignments compute it, and whether it changes during **Mover**.

### 4.2. Role hierarchy can expand permissions unexpectedly

If `Admin >= Editor >= Viewer`, a user assigned `Admin` usually inherits permissions of junior roles. Never deduce that "holding an admin role" permits **every tenant and every resource**. Even inherited permissions need **ABAC scoping** and object-level checks.

Changing a single hierarchy edge can widen access for hundreds of accounts without assigning anyone a new direct role. Thus you need:
- Impact analysis across **effective permissions** and all inheritance paths.
- Checks on SoD, least privilege, and affected principals.
- Verification of mappings across IAM roles, IdP groups, SCIM Groups, and app roles.
- Rollouts/revocations via approved, audited change processes.

### 4.3. Provisioning-time vs. request-time conditions

| Timing | Question | Strength | Risk |
| --- | --- | --- | --- |
| **Provisioning-time** | Does the user qualify to receive the role/group/entitlement? | Reduces standing rights; easier inventory audits. | During HR transfers, slow connectors may keep old rights. |
| **Activation-time** | May the high privilege be activated right now? | Shrinks privileged availability window. | Ticket expires yet sessions/tokens stay unrevoked. |
| **Request-time** | Does this specific action on this resource satisfy current context? | Fine-grained scope; can block per resource. | If PIP/PEP caches stale data or fails to enforce, access persists. |

**Strong designs layer controls**: provision only justified entitlements, activate only when needed, and **verify conditions at the actual action/resource**.

## 5. PAP, PDP, PIP, PEP architecture and IAM/IGA roles

Context-aware access works only if one component **makes decisions** and another **enforces decisions**.

| Component | Name | Role |
| --- | --- | --- |
| **PAP** | Policy Administration Point | Authors, reviews, approves, and versions policies. |
| **PIP** | Policy Information Point | Fetches attributes with clear source, freshness, and semantics. |
| **PDP** | Policy Decision Point | Evaluates outcome from roles/permissions and conditions. |
| **PEP** | Policy Enforcement Point | Allows or blocks operations at API, service, or resource layer. |
| **IAM/IGA** | Identity and access governance | Identity lifecycle, desired access, approvals, provisioning, access reviews. |
| **IdP** | Identity Provider | Authentication, MFA, sessions, and issuing assertions/claims for SSO apps. |
| **Target app** | Service provider/resource server | Accounts, resource state, entitlements, and actual enforcement. |

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User / client
    participant E as PEP: App API
    participant D as PDP: Policy engine
    participant I as PIP: HR/IAM/resource/IdP signals
    participant R as Resource store
    U->>E: Operation on resource X
    E->>E: Verify token/session and account binding
    E->>R: Fetch trusted metadata of X
    R-->>E: owner, tenant, classification, state
    E->>D: Subject + action + X + environment
    D->>I: Fetch attributes, lifecycle state, policy version
    I-->>D: Data provenance and freshness
    D->>D: Evaluate role, scope, SoD, and context
    D-->>E: PERMIT / DENY / other policy result
    alt Permitted and obligations enforced
        E->>R: Execute allowed operation within scope
        E-->>U: Result
    else Not permitted / cannot decide safely
        E-->>U: Deny or require appropriate next step
    end
~~~

**PDP returning Permit does not prove PEP enforced properly.** An API can leak another tenant's data via a flawed DB query even after policy checked the user's role. Test **object-level authorization**, query scopes, bulk/exports, caches, and secondary endpoints.

### 5.1. Not every system has one centralized PDP

Some systems embed policy libraries inside each app; others enforce authorization at a gateway, service mesh, or database. What matters is knowing **which policy is authoritative**, **which PEP must obey it**, **which context sources are valid**, and **how to prove decisions are actually applied**.

### 5.2. Missing information must never auto-become Permit

Models like XACML distinguish `Permit`, `Deny`, `NotApplicable`, and `Indeterminate`. Other engines may return booleans or errors. Either way, define **combining algorithms and default behavior** for every outcome.

Never write logic like "block only on Deny; allow through on timeout." For sensitive privileges, if mandatory attribute sources are missing or the policy engine is down, **fail safe** based on risk—never auto-open access.

## 6. Resource-level constraints: one permission does not mean all objects

### 6.1. Object-level authorization

An API:

~~~http
GET /api/reports/123 HTTP/1.1
Authorization: Bearer <access-token>
~~~

must check which tenant, department, or project **report 123 actually** belongs to. If the user changes the URL to `/reports/124`, the app must re-evaluate conditions for **124** rather than reusing 123's decision.

An illustrative policy:

~~~text
allowed =
  subject.accountActive
  AND "ReportReader" in subject.effectiveRoles
  AND subject.tenantId == report.tenantId
  AND report.department in subject.authorizedDepartments
  AND subject.clearanceRank >= report.classificationRank
~~~

Constraining by **resource ID and server-side attributes** prevents **Broken Object-Level Authorization (BOLA/IDOR)**. Never trust a client-supplied `report.department` for decisions.

### 6.2. Scope in listings and exports

Suppose a user calls `GET /api/reports`. If policy only checks `ReportReader` and returns all records, access is no longer least privilege. Apply scope at the **query/database level or verified server-side filtering** before returning results, including:
- Listings and search.
- Full exports or downloads.
- Statistics, counts, and aggregates that could leak information.
- Batch APIs and background jobs acting on a user's behalf.
- Caches shared across multiple tenants/users.

**One well-protected endpoint is not enough if a separate export endpoint skips checks.**

### 6.3. Scope as tokens or capabilities

Some systems issue tokens carrying scopes like `reports.read` or role claims. Scope indicates what permissions/objects the token may carry **per issuer/resource server design**, yet does not turn the token into permission to read every report. The resource server still checks **audience, issuer, resource tenant, ownership, and current policy** per deployment model.

Never use an OIDC **ID token** instead of an **OAuth access token** to call APIs; each token type has a distinct purpose and audience.

## 7. Time and task bounds

### 7.1. Temporary entitlement vs. JIT elevation

A **temporary entitlement** is a role/permission with an expiration date, potentially pre-provisioned and active only within a defined timeframe. **JIT elevation** requires an explicit activation/grant action when needed, typically tied to a ticket, approval, and short duration.

| Attribute | Temporary grant | JIT elevation |
| --- | --- | --- |
| When granted | Before work window or at approval. | When a specific task needs execution. |
| Duration | Tied to contract/project/exception. | Typically short and just enough for the operation. |
| Default state | May be provisioned while awaiting start time. | High privilege **inactive** until triggered. |
| Evidence | Effective dates, approval, owner, readback. | Plus request/ticket, actor, approval, activation, deactivation. |
| Residual risk | Session/role caches past expiration. | Activated privilege not removed on time or overly broad scope. |

For both, distinguish **reaching expiration** from **access actually blocked at target**.

### 7.2. Half-open time intervals

A standard temporal model:

~~~text
eligibleAt(now) =
    validFrom <= now
    AND (validUntil is absent OR now < validUntil)
~~~

This makes access **expire right at `validUntil`**. Normalize instants, timezones, and "end-of-day" semantics. Never compare arbitrary time strings when systems span different timezones.

### 7.3. JIT for a production incident

Example:
- Engineer holds standing `ProductionViewer`.
- Incident requires `service:restart` on `cluster-vn-2`.
- On-call files a ticket with incident ID, reason, and duration.
- Owner/policy auto-approves or authorized reviewer approves.
- PAM/JIT activates `RestartOperator` on that exact cluster for 45 minutes.
- Engineer completes appropriate MFA/step-up.
- Afterward, access is deactivated/revoked with session/command audit.
- Readback verifies no `service:restart` remains via old roles or tokens.

~~~mermaid
flowchart TD
    A["Privileged task need"] --> B["Ticket + scope + duration"]
    B --> C{"Identity active, role sufficient, SoD/approval met?"}
    C -->|No| X["DENY + handle request"]
    C -->|Yes| D["Step-up AuthN if required by policy"]
    D --> E["JIT activates least privilege"]
    E --> F["PEP permits only approved action/resource"]
    F --> G["Expired / ticket closed / withdrawn"]
    G --> H["Deactivation + revoke session/token if needed"]
    H --> I["Readback effective access and audit"]
~~~

**Granting global `ClusterAdmin` just to restart one service** is a textbook overprivilege case. Scoping to cluster, service, and operation minimizes damage if credentials leak or an operator errs.

## 8. Device, network, risk, and authentication assurance

### 8.1. MFA and step-up are extra conditions, not permissions

Someone holding a valid role who logged in with a weaker method may face **step-up** before approving a payment or changing admin rights.

Example:

~~~text
mayApproveHighValuePayment =
    hasApprovedPermission("payment:approve")
    AND transactionWithinScope
    AND transactionSoDValid
    AND authentication.methodSatisfies(PHISHING_RESISTANT_POLICY)
    AND authentication.freshWithin(requiredWindow)
~~~

**Successful MFA does not grant `PaymentApprover`.** Conversely, holding the role does not prove the current session meets AuthN rules. In OIDC, `amr/acr` claims can serve as reference signals if IdP/RP agree on semantics and RP validates the token; never trust a client-supplied `mfa=true`.

### 8.2. Device posture and managed devices

Conditions like `device.compliant == true` are useful only when:
- A device identity is bound to the exact session or workload.
- Posture results come from a trusted device management system.
- Posture carries clear freshness bounds.
- Apps/IdP reject self-declared client "compliant" flags.
- Exception handling exists for broken or pending-update devices.

Not every personal device must be banned automatically: policy depends on data and need. Yet sensitive resources should not lower posture requirements merely to bypass errors.

### 8.3. Dynamic risk and false positives

Risk scoring evaluates session, device, network, behavioral, and security anomalies. However:
- **A risk score is not absolute truth.**
- Signals can be wrong, missing, or unstable.
- Legitimate users can log in from unexpected networks/locations.
- Attackers can operate from legitimate-looking environments.

Define **proportional responses** to risk: deny, require step-up, narrow scope, manual review, or monitor, depending on sensitivity. Never let "unknown" risk silently default to "low" and open access.

## 9. Distinguishing context-aware denial from lifecycle deprovisioning

A permission may be **temporarily unusable** due to a missing condition while the role/group/credential still sits on the application. That is not revocation.

| State | Example | Control implication |
| --- | --- | --- |
| **Granted and permitted** | User holds role, within scope, MFA met. | Valid if aligned with task and JML. |
| **Granted but currently denied by condition** | User holds Finance role, requests another tenant's report. | Condition protects now, yet should the role stay? |
| **Unjustified but still provisioned** | Mover left Operations, Operations group still assigned. | **Residual entitlement**; must deprovision even if PEP blocks some calls. |
| **Entitlement gone but old session usable** | Group removed, old access token keeps privilege. | **Residual effective access**; needs session/token control. |
| **Revoked and verified** | Role, credentials, and required access paths blocked. | Desired outcome in JML workflows. |

### 9.1. Four independent permission sources can coexist

- **Roles/groups from IAM/IdP**.
- **Direct grants at the application** unknown to provisioning connectors.
- **Permissions via role hierarchy/nested groups**.
- **Independent tokens, local logins, sessions, API keys** with separate lifetimes.

A condition checking only IdP groups misses local app roles. Conversely, deleting an IdP group fails if the app does not re-evaluate authorization. Least privilege design must **inventory every permission source and enforcement path**.

## 10. Joiner: granting by task and start milestone

In **Joiner**, HRIS or an authoritative contractor source creates/reports the workforce record; IAM verifies identity, sets effective dates, and provisions just-enough baseline permissions. Never use a broad "AllStaffAdmin" role just to let new hires complete onboarding.

### 10.1. Reference workflow

1. Confirm identity and engagement/sponsor for the exact person and tenant.
2. Determine position and **active assignments**, not merely job title.
3. Compute minimal functional **baseline entitlements**.
4. Set **`effectiveFrom`/`effectiveUntil`** on temporary rights and exceptions.
5. Provision accounts/roles/groups at IdP/targets via SCIM/API/manual steps as supported.
6. Enroll and verify required AuthN/MFA methods.
7. Verify resource scope and conditional authorization at PEP.
8. Read back target accounts, permissions, and logs, retaining ticket/owner.

### 10.2. Access before start date

A hire may need to submit HR paperwork before their official start date. Instead of enabling production privileges, define **pre-start access** strictly for onboarding resources:

~~~text
if identity.inVerifiedPreStartState
   AND now in approvedOnboardingWindow
   AND action in {"onboarding:read", "onboarding:submit"}
   AND resource.tenantId == identity.tenantId
then MAY_ALLOW_ONBOARDING_ONLY
~~~

**Never use pre-start as an excuse to enable sensitive permissions ahead of the effective date.** Once the employee starts, IAM transitions to the approved baseline; onboarding exceptions must be removed if no longer needed.

### 10.3. "Having an account" vs. "entering every app"

SCIM provisioning can create `User` and `Group`; SSO can authenticate successfully. Still, targets must enforce **roles/permissions, resource scope, and context**. A Joiner with an IdP account who has not completed MFA may be blocked at login/step-up per policy; someone with SSO whose app account is not yet provisioned fails at a different layer.

## 11. Mover: context change must alter effective permissions

**Mover** is a change in role, department, project, unit, or responsibility level. Identity and IdP account may stay the same, yet permissions must be recomputed. This is a prime spot for **residual permissions from stale synced data or old sessions**.

### 11.1. Example: Operations → Finance

Lan transfers from Operations to Finance. Before transfer:
- `OperationsReportReader` and `ProductionViewer` were justified.
- `subject.department = Operations`.
- Some app claims/sessions reflected the old department.

After Mover takes effect:
- `FinanceReportReader` may be granted once approved.
- `OperationsReportReader` and `ProductionViewer` must be removed if no valid assignment remains.
- `subject.department` updates to Finance in the authoritative source.
- PEP must block Operations report requests without a valid delegation.
- Sessions/tokens carrying the old department or roles must be evaluated for revocation timing.

~~~mermaid
sequenceDiagram
    autonumber
    participant HR as HRIS
    participant IAM as IAM/IGA
    participant IDP as IdP / SSO
    participant APP as Target / PEP
    HR->>IAM: Mover effectiveAt, Operations -> Finance
    IAM->>IAM: Compute KEEP / REMOVE / GRANT and SoD
    IAM->>IDP: Update attributes, roles/groups
    IAM->>APP: SCIM/API deprovision old + provision approved new
    Note over IDP,APP: Old token/claim or app cache may still contain Operations
    IAM->>APP: Trigger invalidation/revocation if supported
    APP->>APP: Evaluate authorization with current attributes
    APP-->>IAM: Actual access + reconciliation evidence
~~~

### 11.2. New context does not auto-delete old entitlements

An app using department-based ABAC may immediately deny Operations reports once HR updates. Yet app group `ops-prod-deployers` remains. **Another** app may grant permissions from that group without applying the same ABAC condition.

Therefore Mover must:
1. Compute desired access across all valid assignments.
2. Remove roles/groups/direct grants lacking justification.
3. Provision new rights per approval and SoD.
4. Handle stale tokens/sessions/cached authorization.
5. Prove actual access across critical targets reflects the change.

### 11.3. Multi-assignment and time-bound handover

Someone might support Operations for 7 days during handover. Rather than keeping the old role forever or altering primary department, model a **delegated assignment**:

~~~text
delegation:
  subjectId: person-2048
  projectId: ops-handover-2026
  permissions: ["ticket:read", "runbook:comment"]
  validFrom: 2026-12-01T00:00:00+07:00
  validUntil: 2026-12-08T00:00:00+07:00
  approver: operations-owner
  reason: approved-handover
~~~

This is an **illustrative data structure**, not a SCIM schema. PEP must check time and scope, and workflows must remove the delegation at expiry. Never leave production deploy access open for "handover support" if unneeded.

## 12. Leaver: denying login and closing every access path

Once HRIS confirms **Leaver** at effective time, least privilege no longer means "reducing rights"—it means **no ordinary work access remains** on resources tied to that relationship, except explicitly designed and separately approved post-separation exceptions.

### 12.1. Multi-layer blocking

| Layer | Commonly needed action | What to verify |
| --- | --- | --- |
| **HRIS/IAM** | End employment/contract status at effective time. | Authoritative source event and accurate identity mapping. |
| **IdP/SSO** | Disable account/block new AuthN; revoke methods as needed. | New logins denied per policy. |
| **SCIM/API target** | Disable User, remove Groups/roles/entitlements. | Read back `active`, memberships, and effective rights. |
| **App sessions** | Revoke/expire sessions or block on next request. | Old sessions cannot be used. |
| **Tokens/keys** | Evaluate access/refresh tokens, PATs, API keys, certificates. | No required access path remains. |
| **Local/privileged accounts** | Find and disable secondary/privileged accounts too. | Inventory and test valid status. |
| **Delegated/JIT access** | Cancel open delegations/activations. | No temporary tickets/roles remain active. |

**A policy condition** `employmentStatus == ACTIVE` can deny requests if PEP truly queries fresh state. Yet it **does not automatically invalidate** local sessions or API tokens across every target. Close Leaver only when required access is blocked and verified, or drift has an assigned owner/control per process.

### 12.2. Rehire does not reconnect old privileges

A rehire may share the same email or employee ID under HRIS rules. Never simply re-open an old account while keeping uncleaned JIT/privileged roles or delegations. Perform proofing/identity correlation, recompute desired access from current assignments, and grant under fresh authority.

## 13. Sessions, tokens, claims, and enforcement lag

### 13.1. Claims inside tokens are issuance-time snapshots

An OIDC ID token or OAuth access token may hold claims like role or department. Those claims may be **accurate and validly signed at issuance**, yet fail to reflect a subsequent Mover/Leaver.

Example:
- 08:00: user gets an access token with `department=Operations`, valid 60 minutes.
- 08:10: HRIS confirms Mover to Finance.
- 08:11: IAM removes Operations Group.
- 08:12: API verifies only signature and claims in the old access token.

Without proper runtime checks/revocation, the user can keep reading Operations data until token expiry or another blocking event. **This is a residual access window**, not a token syntax bug.

### 13.2. Controlling context freshness

Consider:
- Short-lived access tokens for sensitive operations.
- Introspection/revocation or session invalidation where supported by architecture.
- PDP/PIP querying live attributes for sensitive privileges.
- Cache TTLs and policy-version binding.
- Back-channel/notifications per IdP/target capabilities.
- Forced re-auth/step-up upon privilege changes.
- Token exchange or scoped tokens to enforce resource boundaries.

**No single mechanism guarantees instant revocation across every application.** Publish risk-tiered **revocation SLAs**, test on real targets, and apply containment if SLAs cannot be met.

### 13.3. Logout is not deprovisioning

Logout may close an app or IdP session, yet does not remove SCIM Groups, local roles, personal access tokens, or API keys. Conversely, removing a role in IAM does not guarantee existing sessions terminate. Architecture must clearly assign ownership for each path.

## 14. Context-aware access for service accounts and workloads

**Non-human identities** like service accounts, jobs, and workloads can use conditional permissions similarly to humans, without forcing them into HR JML or human MFA.

For example, job `billing-etl` may read a dataset only when:

~~~text
subject.kind == WORKLOAD
AND subject.workloadId == "billing-etl"
AND subject.accountState == ACTIVE
AND subject.ownerTeam == "finance-platform"
AND action == "dataset:read"
AND resource.datasetId in approvedDatasetsFor(subject.workloadId)
AND resource.tenantId == subject.tenantId
AND environment.runtimeIdentityVerified
AND environment.executionEnvironment == "production"
~~~

Here `runtimeIdentityVerified` must come from **workload identity federation, mTLS, managed identity, or another trusted mechanism** genuinely verified by the platform; a client-supplied `X-Workload-Verified: true` header is insufficient.

### 14.1. Service accounts do not need "global admin just to work"

A report-sync job should not have permission to:
- Delete tenant Users.
- Modify org-wide IAM policies.
- Read every secret in the vault.
- Deploy unrelated workloads.
- Access another project's data.

Replace with **resource-scoped permissions**, appropriate credential lifetimes, rotation/revocation, workload identity binding, and clear ownership. Avoid long-lived static secrets via workload identity mechanisms where possible to shrink secret exposure.

### 14.2. Owner departure does not mean the workload must stop

When an engineer owning a service account leaves:
1. Transfer workload owner and sponsor.
2. Revoke the departed person's individual admin permissions.
3. Assess and rotate credentials they could have viewed.
4. Review whether the workload's permissions are still needed for the service.
5. Deprovision the workload identity when **the service** retires, not merely when one person leaves.

This avoids both **residual privilege** and **disruption to legitimate operations**.

## 15. Context sources and attribute trustworthiness

A permission can be logically sound yet wrong because **input data lacks authority or is stale**.

| Attribute | Common trusted sources | Avoid |
| --- | --- | --- |
| `employmentStatus` / effective dates | HRIS/contractor source verified by IAM. | Self-asserted "active" from user. |
| `identityId` / tenant binding | IAM registry, verified IdP account binding. | Matching display email alone. |
| `department` / assignment | HR org source and approval workflows. | Accepting old claims indefinitely. |
| `role/entitlement` | IAM/IGA, target app permission store. | Trusting frontend-supplied roles. |
| `resource.owner/tenant` | Protected resource database/catalog. | Trusting resource owner in request body. |
| `device posture` | Device management/risk service bound to session. | Trusting self-declared `compliant` boolean. |
| `authentication assurance` | Verified IdP/SSO, policy, and timestamps. | Trusting `mfa=true` from client. |
| `risk indicator` | Risk engine with owner, version, freshness. | Treating unknown as low risk. |
| `ticket/approval` | Ticketing/approval system with actor and expiry. | Free-text user-entered justification. |
| `time` | Trusted server/authorization service clock. | Browser clock. |

### 15.1. Attribute freshness is a permission condition

A field like `department=Finance` may traverse:

~~~text
HRIS authoritative event
    -> IAM identity attribute
    -> IdP/directory update
    -> OIDC/SAML claim or PIP API
    -> PDP policy evaluation
    -> PEP enforcement
~~~

Each hop introduces **latency and caching**. Specify which attributes must be near real-time, which allow short-lived caches, and whether stale/unavailable data should deny or restrict operations.

Never equate `signature valid` with `attribute fresh`. A signature proves who issued the token, not that HRIS stayed unchanged since issuance.

### 15.2. Missing/suspect attributes and fail-safe handling

Example:

~~~text
NOT subject.suspended
~~~

If `suspended` is missing and the engine silently coerces missing to `false`, the condition evaluates to `true`. A safer policy requires **explicitly verified status**:

~~~text
subject.accountState == "ACTIVE"
AND subject.accountStateSource == "TRUSTED_IDENTITY_REGISTRY"
AND subject.accountStateFreshEnough
~~~

Syntax is illustrative. Understand null/missing/unknown semantics in your specific engine so you never create **fail-open** behavior.

## 16. SoD and transaction policies: limiting privileges even when holding a role

**Segregation of Duties (SoD)** stops one principal from exercising conflicting rights per policy. Even assigning minimal roles may be insufficient if two roles activate on the same transaction.

### 16.1. Maker–checker

~~~text
mayApprovePayment =
    subject.accountActive
    AND subject.hasPermission("payment:approve")
    AND transaction.status == "PENDING_APPROVAL"
    AND transaction.createdByIdentityId != subject.identityId
    AND transaction.tenantId == subject.tenantId
    AND transaction.amount <= subject.approvalLimit
    AND authentication.recentAndStrong
~~~

`createdByIdentityId`, `approvalLimit`, and `tenantId` must come from controlled transaction/authorization systems. Never let clients overwrite `createdBy` to gain approval rights.

If a user acquires both `payment:create` and `payment:approve` through **role hierarchy**, a transaction-level maker–checker condition blocks self-approval, though static/dynamic SoD and role governance must also be checked per policy.

### 16.2. Risk of context explosion

Creating a separate role for every combination of `[department × project × action × shift × device]` causes **role explosion**. Conversely, an overly dynamic ABAC policy without account governance becomes hard to audit.

Balanced approach:
- Use **stable roles** for functional capabilities.
- Use **resource scopes/attributes** for changing data and tasks.
- Use **JIT and expiration** for rarely used high privileges.
- Use **SoD** for conflicting permissions.
- Keep **IAM/IGA** as the authoritative source for assignments and accountability.
- Ensure **PEP enforces** and audits every change.

## 17. Break-glass: contextual exception without becoming a backdoor

Sometimes IdP/PAM is down or a critical outage requires restoring service. **Break-glass access** is a controlled fallback mechanism—not standing admin rights for all staff.

A design should define:
- **Pre-defined activation triggers**: major incidents or dependency outages per runbook.
- **Dedicated identities/accounts**, appropriately protected and isolated.
- **Minimal scope/resources/actions** sufficient for recovery.
- **Accountable owners** and usage time limits.
- **Logging, monitoring, and alerts** whenever used.
- **Post-incident review** and cleanup of credentials/sessions/permissions.
- **Periodic drills** testing availability without losing control.

Never "fail open the entire API" when PDP or IdP fails. Prepare emergency paths **in advance**, bound their scope, and audit them so they never turn into a shortcut around MFA, SoD, or JML.

## 18. Policy patterns and enforcement operations

### 18.1. Illustrative YAML policy

~~~yaml
policyId: prod-service-restart-jit
version: 4
owner: platform-security
effect: permitWhenAllConditionsMatch
target:
  action: service:restart
  environment: production
conditions:
  subject:
    lifecycleStatus: ACTIVE
    requiredRole: ProductionOperator
  resource:
    allowedClusterBinding: approvedJitRequest.clusterId
  activation:
    ticketStatus: APPROVED
    grantActive: true
    durationMinutesMax: 60
  authentication:
    requireStepUp: true
    assurancePolicy: strong-workforce-authn
  governance:
    requireNoSoDConflict: true
    approvalEvidence: required
defaultBehavior: DENY
~~~

**This is an illustrative internal YAML structure**, not standard syntax of a specific policy engine. `durationMinutesMax` must actually be enforced by the activation/enforcement systems—it does not take effect merely by sitting in YAML.

### 18.2. Request-time enforcement pseudocode

~~~text
function authorizeRestart(request):
    subject = authenticateAndResolveAccount(request)
    if subject is unresolved:
        return DENY

    resource = loadTrustedServiceAndCluster(request.resourceId)
    context = loadTrustedContext(subject, request)
    approvedJit = loadApprovedJitGrant(subject, resource, request.action)

    if requiredContextMissingOrStale(subject, resource, context):
        return DENY

    if subject.lifecycleStatus != ACTIVE:
        return DENY

    if not hasEffectivePermission(subject, "service:restart"):
        return DENY

    if not approvedJit.isActiveAt(context.serverTime):
        return DENY

    if approvedJit.clusterId != resource.clusterId:
        return DENY

    if not context.authentication.meetsRequiredAssurance:
        return STEP_UP_OR_DENY_BY_POLICY

    if hasSoDConflict(subject, resource, request):
        return DENY

    return PERMIT_ONLY_FOR(resource, "service:restart")
~~~

Note this is **pseudocode, not a production implementation**. Production systems also require request/session/token verification, safe handling of `STEP_UP_OR_DENY`, race-condition protection, and pre-commit state re-checks where needed.

### 18.3. Illustrative Rego-style policy example

~~~rego
package example.context_privilege

default allow := false

allow if {
  input.subject.account_active == true
  input.action == "report:read"
  "ReportReader" in input.subject.effective_roles
  input.subject.tenant_id == input.resource.tenant_id
  input.subject.department == input.resource.department
  input.subject.clearance_rank >= input.resource.classification_rank
  input.context.verified_authentication == true
}
~~~

This illustrates **the concept in Rego**; it omits freshness, JML effective dates, multi-assignment scopes, token revocation, and PEP integration. Inputs must be built from trusted sources; never treat self-submitted HTTP body fields as authoritative.

### 18.4. Watch for TOCTOU

**Time-of-Check to Time-of-Use (TOCTOU)** can arise: the system permitted at 10:00:00, yet before completion, the JIT ticket was revoked or the resource changed state.

For sensitive operations, define:
- Which action/resource/transaction the decision binds to.
- Which state must be re-checked before commit.
- Whether transaction/version checks or short-lived capabilities can be used.
- How stale decisions are handled when resources or permissions change.
- Auditing of both the decision and final outcome.

**Never treat a cached Permit decision as permanent license to proceed regardless of changing circumstances.**

## 19. Measuring effective privilege and reconciliation

### 19.1. Desired access vs. actual access

**Desired access**: roles, scopes, durations, and conditions **approved** for an identity/workload. **Actual access**: operations target systems **actually accept** across all access paths, sessions, tokens, and grants.

A conceptual model:

~~~text
DesiredPrivilege(identity, t) =
  approvedAssignments
  ∩ validTimeWindow(t)
  ∩ authorizedResourceScope
  ∩ policyConstraints

EffectivePrivilege(identity, resource, action, t) =
  actualTargetEntitlements
  ∩ activeSessionsAndCredentials
  ∩ currentPolicyDecision
  ∩ enforcedResourceScope
~~~

The intersection symbol here is **a metaphor for simultaneously satisfying conditions**, not a literal set operation across mismatched types. In practice, permissions arrive through multiple unioned paths and are then constrained by conditions. **Analyze the grant graph and actual enforcement**, not merely role names.

### 19.2. Evidence needed to prove privilege reduction

| Check | Question | Evidence |
| --- | --- | --- |
| **Identity/relationship** | Does the person still hold a valid assignment? | HRIS event, `effectiveAt`, IAM identity ID. |
| **Entitlement inventory** | Which roles/groups/direct grants still exist? | IdP/SCIM/app permission store readback. |
| **Contextual policy** | Which tenant/project/time/device rules apply? | Policy ID/version, owner, PIP source. |
| **Activation** | Is any JIT grant/ticket currently active? | PAM/JIT state, approval, expiration. |
| **Session/token** | Which credentials/sessions remain usable? | Session/token inventory and revocation evidence per capability. |
| **PEP enforcement** | Does the API/resource actually block invalid access? | Test/decision logs, API responses, scoped query outputs. |
| **Remediation** | Who owns drift, and by when is it fixed? | Ticket/incident ID, owner, verification timestamp. |

**Do not record `COMPLETED` merely because a provisioning API returned HTTP 200.** That proves the request was accepted or processed per contract, not that all effective access updated.

### 19.3. Reference metrics

| Metric | Measurement | Note |
| --- | --- | --- |
| **Standing privileged access** | Users/workloads holding standing admin rights in scope. | Prioritize reducing unnecessary standing privileges without creating broad JIT bypasses. |
| **Time in elevated state** | Duration privileged roles are actually active. | Measure via verified activation/deactivation, not just tickets. |
| **Over-scoped grants** | Resource permissions broader than approved scope. | Consider tenant, project, action, and data classification. |
| **JIT expiration success** | Rate of expired grants verified blocked on time. | Check beyond `expiresAt` in the IAM database. |
| **Mover residual-access latency** | Time from required revocation to actual access blocked. | Distinguish HR update, SCIM success, and app enforcement. |
| **Leaver closure coverage** | Share of required access paths verified blocked. | Include local accounts/tokens and secondary roles. |
| **Policy enforcement coverage** | Share of sensitive endpoints/resources with tested PEPs. | Do not skip exports, batch, or service-to-service APIs. |
| **Unknown-context handling** | Rate at which missing required attributes do not yield Permit. | Test timeouts, caches, and partial failures. |
| **SoD exceptions** | Conflicting permissions with valid exception, owner, and deadline. | Prevent unbounded or unmonitored exceptions. |
| **Service identity owner coverage** | Workloads with clear owner, purpose, credential lifecycle, and scope. | Human owner changes must not create orphaned accounts. |

No single threshold fits every system. Stratify metrics by **resource sensitivity, action, exploitability, and acceptable revocation window**.

## 20. End-to-end scenario: operations engineer and finance staff

**Context:** A company runs HRIS, IAM/IGA, IdP with SSO/MFA, SCIM syncing Users/Groups to several apps, PAM/JIT for production, and a finance app with RBAC/ABAC.

### 20.1. An — Joiner in Operations

An's identity is verified and an IdP account is created. IAM grants baseline access:
- `RunbookReader` for assigned team runbooks.
- `IncidentViewer` for tickets on An's owned services.
- No standing `ProductionAdmin`.

On day one, An signs in via SSO and reads appropriate runbooks. **No permission to deploy or restart production** without assignment, ticket, and approval.

### 20.2. An — JIT during an incident

A service owned by An's team suffers an outage. An requests restart rights on `cluster-vn-2` for 45 minutes linked to an approved ticket. PAM activates the narrow `service:restart` capability, and IdP enforces appropriate MFA. The API PEP verifies the right cluster and time window before executing.

If An changes the URL to `cluster-sg-9`, the system must **Deny** even though the JIT role is active because **resource scope mismatches**.

### 20.3. An — Mover to the Data team

HRIS sends Mover with `effectiveAt`. IAM computes `KEEP / REMOVE / GRANT`, revokes unjustified Operations roles/groups and active JIT grants per policy, and grants dataset read rights for the new role.

An's old IdP session may contain Operations claims, so assess how apps consume claims/caches and verify production endpoints **no longer permit operations** past the cutoff.

### 20.4. Binh — Finance Approver per transaction

Binh holds role `PaymentApprover` yet can approve only:
- Transactions in tenant Finance-VN.
- Amounts within approval limit.
- Status `PENDING_APPROVAL`.
- Transactions created by someone else.
- Sessions satisfying step-up MFA if required by policy.

Valid role and MFA **are insufficient** if Binh created the payment. The maker–checker condition must Deny based on trusted `createdByIdentityId`.

### 20.5. An — Leaver and residual access

When An leaves, IdP blocks new sign-ins and IAM deprovisions accounts/roles. However, an old API token is still accepted by the monitoring service. **This is residual access**, even though the JIT dashboard no longer shows the role. The workflow must identify the token owner, revoke/block the access path, and verify at the target before closing offboarding.

### 20.6. Lessons from the scenario

- **Right role** does not equal **right resource**.
- **Right resource** does not equal **right time**.
- **Right time** does not equal **right person/authentication method**.
- **Successful MFA** does not equal **authorization success**.
- **Group removed** does not equal **session/token expired**.
- **Condition Deny** does not equal **every access path deprovisioned**.

True least privilege must unite **grant governance, contextual conditions, runtime enforcement, and lifecycle verification**.

## 21. Common design and operational mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Granting global `Admin` just to read logs. | Privilege escalation and huge impact if credentials leak. | Separate scoped, time-bound `logs:read`. |
| Reducing role count without reducing permissions. | Users stay over-privileged. | Measure effective permissions/resources/actions. |
| Hiding UI buttons only by context. | Direct API calls still succeed. | Server-side PEP and object authorization. |
| Using IP or location as sole identity proof. | Can be bypassed/spoofed or block valid users. | Combine AuthN, device, and risk from trusted sources. |
| Trusting frontend-supplied department/role. | Users self-expand scope. | Verified PIP/IdP/HRIS/target attributes. |
| JIT grant expires yet sessions/tokens persist. | Residual privileges after ticket closure. | Deactivation, revocation, and readback. |
| Creating permanent emergency exceptions. | Break-glass becomes a backdoor. | Time limits, owner, audit, review. |
| Relying only on IAM roles, ignoring direct app grants. | Missed secondary permissions. | Reconcile actual target access. |
| Checking only SCIM group lists. | Misses nested/dynamic groups, local roles, tokens. | Inventory all paths and effective access. |
| Using stale JWT claims post-Mover. | Continued access from old department. | Freshness, session/token policy, re-evaluation. |
| Permitting on PDP/PIP timeout. | Fail-open. | Fail-safe handling and governed break-glass. |
| Not distinguishing unknown from false. | `NOT suspended` grants access on missing data. | Explicit states and validation. |
| Approver role without checking creator. | Self-created, self-approved transactions. | Transaction-level SoD. |
| Equating IdP logout with offboarding. | Local sessions/tokens keep working. | Deprovision/verify all targets. |
| Enforcing policy on single resource only, skipping bulk/export. | Mass out-of-scope data leak. | PEP on every endpoint and query-level constraints. |
| Deleting workload credentials immediately when owner leaves. | Outage for legitimate services. | Transfer owner, rotate, and apply separate least privilege. |
| Marking ticket done on SCIM 200. | Actual access may remain unblocked. | Readback, enforcement tests, remediation owner. |

## 22. Checklist and self-check exercises

### 22.1. Context-aware privilege checklist

- [ ] Every entitlement has a **business purpose, owner, scope, approval, and effective dates**.
- [ ] Distinguish **eligible**, **provisioned**, **active**, and **PEP-enforced** permissions.
- [ ] Define **subject/action/resource/environment** dimensions and needed attributes.
- [ ] Roles/permissions are only sufficient for duties; analyze role hierarchy/multiple grants and effective access.
- [ ] Resources carry trusted tenant/owner/classification, and PEP checks every resource.
- [ ] JIT/PAM grants narrow privileges with approval/ticket, deadline, and revocation/readback.
- [ ] MFA/step-up uses verified signals; never treat AuthN as universal resource access.
- [ ] Device/network/risk signals have owners, freshness, and defined missing-data behavior.
- [ ] Boolean logic handles `AND/OR/NOT`, missing/null/unknown, and time boundaries cleanly.
- [ ] Static/dynamic/transaction SoD evaluated, especially for approval rights.
- [ ] Clear ownership across PAP/PDP/PIP/PEP and IAM/target teams.
- [ ] All APIs, exports, batches, and background jobs have appropriate enforcement.
- [ ] Sessions/tokens/claims handled upon role/department/account changes.
- [ ] Joiner activates on schedule; Mover strips old access; Leaver closes all required access paths.
- [ ] Service accounts have dedicated owners, resource scopes, and credential lifecycles.
- [ ] Revocation SLAs defined, eventual consistency handled, and containment triggered past SLA.
- [ ] Reconciliation checks **desired access vs. actual effective access**.
- [ ] Policies/tickets/access decisions log version, correlation ID, audit, and verification outcome.
- [ ] Passwords, OTPs, full tokens, and unnecessary PII never appear in logs.

### 22.2. Scenario A — Role broader than scope

A user holds `ReportReader` yet tries to access another tenant's report by changing the URL ID. Identify which resource attributes the PEP must read from the server, why a pure role check is insufficient, and how to test the API against BOLA/IDOR.

### 22.3. Scenario B — Expired JIT

An engineer received JIT `service:restart` for 30 minutes. The ticket expired, yet an access token still carries `ProductionOperator`. Identify the **deactivation, token/session handling, policy re-evaluation, and readback** steps needed before marking verified.

### 22.4. Scenario C — Mover and stale claims

Lan moves from Operations to Finance. HRIS updates properly, yet an old IdP token still carries `department=Operations`. Why doesn't a valid token signature guarantee old permissions are blocked? Propose TTL/revocation/PIP freshness and verification steps at the app PEP.

### 22.5. Scenario D — Maker–checker

Binh holds roles allowing both creating and approving transactions. Design a condition using `createdByIdentityId`, `approvalLimit`, tenant, and transaction state; explain why Static SoD or a single role name does not solve the full requirement alone.

### 22.6. Scenario E — Break-glass during IdP outage

The IdP is unavailable during a production incident. Someone proposes turning off MFA and opening admin APIs to all staff for 2 hours. Explain the fail-open risk and describe a pre-governed break-glass mechanism with scope/owner/audit/review.

### 22.7. Scenario F — Service identity owner departs

Daily job `billing-etl` runs and its owner leaves the company. Should the workload account be deleted immediately? Outline a plan for **owner handover, personal access revocation, secret assessment/rotation, resource scope review, and deprovisioning upon service retirement**.

### 22.8. Scenario G — Distinguishing Deny from deprovisioning

An ABAC policy denies a transferred user, yet the target still holds local role `OpsAdmin` and an API key unbound by that policy. Identify **which layer is protecting**, **which residual paths remain**, and which reconciliation checks must run before closing Mover.

### 22.9. Scenario H — Time-bound project access

A specialist is granted read access to project reports for exactly 14 days scoped to `project-alpha`. Define `effectiveFrom`, `effectiveUntil`, scope/action, approval, attribute sources, and how to prevent sessions/tokens from continuing access past expiry.

**Key takeaway:** **Context-aware least privilege** does more than reduce role counts—it **constrains actions, resources, time, authentication conditions, and enforceable privilege sources**. RBAC provides baseline permissions; ABAC, JIT/PAM, SoD, and session policies keep access **active only for the right task**. In IAM **Joiner–Mover–Leaver**, synchronize IdP/SSO, SCIM provisioning, and target apps, govern tokens/sessions, and **read back/reconcile actual access** to prove unjustified privileges are blocked.
