# Temporary Access in IAM: Granting Time-Bound Privileges under Least Privilege

> **Chapter:** Least privilege
>
> **Lesson:** Temporary access
>
> **Module:** SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE
>
> **Context:** Identity lifecycle management under Joiner–Mover–Leaver (JML), from verification, account creation, and access provisioning to role changes and revocation. This lesson connects IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and reducing residual access.

## 1. What is temporary access?

An engineer needs to restart the production payment service for 30 minutes. If granted org-wide standing administrative privileges, the account keeps the ability to alter production long after the incident ends. A compromised session or leaked credential the next day could lead to abuse of privileges that are no longer needed.

**Temporary access** is granting a permission set with **bounded purpose, scope, conditions, and usage duration**, following a verifiable workflow from request through revocation. It is one way of implementing **Least Privilege**: giving only needed permissions, to the right principal, on the right resources, only while justification genuinely holds.

A temporary grant must answer:

- **Who** receives the permission: employee, partner, administrator, or workload?
- **What can they do:** read logs, change config, approve transactions, or retrieve data?
- **On which resources:** specific service, project, database, tenant, file, or record?
- **Why:** verified task, ticket, audit, or incident?
- **From when until when:** clearly defined effective and expiration timestamps?
- **Who approved:** proper authority and separation of duties?
- **Which system enforces:** was the permission granted accurately at the target?
- **When it ends:** are roles, sessions, tokens, API keys, direct grants, and side paths blocked?
- **Evidence:** is there readback or behavioral verification confirming access is no longer valid?

### 1.1. Opening example

Employee An has standing permission to read staging logs. During incident INC-2841, An needs permission to restart only `payment-api` in tenant A.

**Bad design:** add An to `global-admin` and plan to remember to remove it at day's end.

**Better design:** request access against the ticket, verify An is active and assigned the task, apply proper approval, activate only the restart action on that exact service for up to 30 minutes, revoke early when the ticket closes, and verify the target no longer allows restarts.

Temporary permissions need not be admin rights. They can also be permission to view a set of customer records for an investigation, download a report during an audit, or run a bot job for a few minutes.

## 2. Least Privilege is not one-dimensional in time alone

A short-lived grant scoped to an entire cloud organization remains highly dangerous. Conversely, narrow permissions left open indefinitely also create unnecessary attack surface.

| Least privilege dimension | Question | Example |
|---|---|---|
| Subject | Which exact person or principal needs it? | On-call engineer, not the whole team |
| Action | What are the minimal actions? | Restart service rather than IAM admin |
| Resource | Which resource? | One service in Project A |
| Tenant/environment | What scope boundary? | Production tenant A |
| Duration | How long is access needed? | 30 minutes rather than days |
| Context | What extra conditions apply? | Appropriate MFA, compliant device |
| Delegation | May rights be re-granted? | Cannot create other roles |
| Session/credential | Are there side access paths? | Bounded, monitored PAM session |

The goal of temporary access is to reduce **privileged effective duration**, while also shrinking **privilege scope** and ensuring provable termination.

### 2.1. Standing privilege vs. eligible privilege

- **Standing privilege:** pre-granted permission continuously usable even without active work needing it.
- **Eligible privilege:** the user qualifies to request activation of a role per policy. Eligibility is not an active runtime permission.
- **Activated privilege:** permission active after request and activation checks succeed.
- **Just-in-Time (JIT) access:** activated only when needed and auto-expiring or revoked on condition, rather than pre-granted indefinitely.

Someone may be eligible for a production operator role yet still be denied production actions while the role is inactive.

## 3. Distinguishing common terms

| Term | Focus | Do not confuse with |
|---|---|---|
| Temporary access | Permission bounded by time/purpose/scope | Merely a temporary password |
| JIT access | Activating permissions right when needed | JIT provisioning during SSO login |
| JEA | Just Enough Administration: limiting executable capabilities | Short-TTL full admin |
| PAM | Privileged Access Management: vault, session, credential, approval, audit | A single MFA prompt |
| PIM | Privileged Identity Management: privileged eligibility/activation | Business roles across every SaaS |
| Time-bound grant | Entitlement valid only in a time window | A token with an expiry date |
| Temporary session | Time-limited session | Entire entitlement revoked |
| Temporary credential | Short-lived token/secret/certificate | Account stripped of rights across all APIs |
| Break-glass | Controlled emergency flow | Unmonitored standing admin |
| Access review | Certifying ongoing need for access | Auto-expiring grants |

**JIT access differs from JIT provisioning.** A SaaS app creating an account on first SSO login does not make that account's roles controlled temporary access.

## 4. Modeling a Temporary access grant

A grant can be described with minimum fields:

~~~text
grant = {
  subjectId,
  subjectType,
  actionSet,
  resourceScope,
  reasonOrTicket,
  approvalEvidence,
  validFrom,
  validUntil,
  constraints,
  policyVersion,
  grantStatus
}
~~~

Illustrative **sample data**:

~~~json
{
  "grantId": "tmp-access-2026-006",
  "subjectId": "employee-1042",
  "subjectType": "USER",
  "actions": ["service.restart"],
  "resources": ["prod/tenant-a/payment-api"],
  "reason": "INC-2841",
  "approvedBy": "prod-duty-manager",
  "validFrom": "2026-11-23T09:00:00+07:00",
  "validUntil": "2026-11-23T09:30:00+07:00",
  "requiredAssurance": "corp-strong-auth",
  "policyVersion": "jit-service-v4",
  "status": "ACTIVE",
  "correlationId": "INC-2841"
}
~~~

Fields are illustrative only, not an IAM vendor standard schema. `approvedBy` must come from a **system-verified approval decision**, never free text typed by the requester on a form.

### 4.1. Grant ID differs from account ID

One employee may hold multiple temporary grants across different tickets. Each grant needs its own ID and history so the system can:

1. Revoke the right grant.
2. Distinguish standing rights from temporary rights.
3. Track separate expirations and approvals.
4. Detect duplicate grant retries.
5. Reconstruct who used which permission during which interval.

### 4.2. Managed states

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> REJECTED: Ineligible
    REQUESTED --> APPROVED: Valid approval
    APPROVED --> ACTIVE: Activated and read back
    APPROVED --> CANCELLED: Cancelled before use
    ACTIVE --> EXPIRING: Reached deadline
    ACTIVE --> REVOKING: Early revocation
    EXPIRING --> VERIFYING: Block access
    REVOKING --> VERIFYING: Block access
    VERIFYING --> VERIFIED_CLOSED: Reconciliation PASS
    VERIFYING --> PARTIAL: Access path remains
    PARTIAL --> VERIFYING: Remediate
    REJECTED --> [*]
    CANCELLED --> [*]
    VERIFIED_CLOSED --> [*]
~~~

State names are an educational model. An `EXPIRED` entry in the request portal **does not sufficiently prove** access is gone at the target system.

## 5. Request–approve–activate–expire–verify workflow

~~~mermaid
flowchart TD
    REQ[Subject requests temporary access] --> CHK[Check identity, ticket, scope]
    CHK --> ELIG{Eligible and SoD met?}
    ELIG -- No --> NO[Deny]
    ELIG -- Yes --> APP[Approve or policy auto-approve]
    APP --> ACT[Activate grant / session]
    ACT --> RB[Read back granted permissions]
    RB --> USE[Use within action and scope]
    USE --> END{Expired / closed / revoked?}
    END -- No --> USE
    END -- Yes --> REV[Revoke grant + related paths]
    REV --> VR[Check effective access]
    VR --> OK{Sufficient evidence?}
    OK -- Yes --> CL[VERIFIED_CLOSED]
    OK -- No --> ES[PARTIAL / escalation]
    ES --> VR
~~~

Each step requires clear accountability:

| Stage | Inputs | Output evidence |
|---|---|---|
| Request | Subject, action, resource, justification, duration | Request ID, verified identity |
| Eligibility | HR/IAM status, role, tenant, risk | Eligibility decision |
| Approval | Policy, resource owner/manager | Approver, approved scope and duration |
| Activation | Target credential/session/grant | Actual in-scope permission |
| Use | Requests against resources | Appropriate action/session logs |
| Expiry/revoke | Deadline or termination trigger | Grant no longer active per policy |
| Verification | Readback and access-path checks | VERIFIED or PARTIAL with cause |

Never mark completion simply because a revoke API returned HTTP 200 without verifying the target applied it.

## 6. Requests must bind to specific purposes

A valid request must not merely say "give me admin," but demonstrate need and scope:

~~~text
Requester: employee-1042
Ticket: INC-2841
Task: Restart payment-api to resolve connection error
Action: service.restart
Resource: prod/tenant-a/payment-api
Requested duration: 30 minutes
Approver: Production duty manager
Risk: Service availability
Evidence: Approved incident record
~~~

Backend must verify the incident ID and approver authority from trusted sources. Never trust client-declared fields like `approved=true`, `scope=global`, or `tenant=all`.

### 6.1. Restricting permissions by action

For log reading, `logs.read` fits; `logs.delete`, `role.assign`, or `iam.policy.update` are unnecessary. For service restarts, check whether the platform supports restarting only that specific service.

If the platform only exposes overly broad roles, evaluate compensating controls: PAM session proxy, command allowlists, heightened approvals, tight monitoring, and time limits, while logging residual risk.

### 6.2. Resource scope

Viewing one team's reporting table does not grant exporting all customers. Reading one database view does not grant reading all tables containing personal data.

Temporary access must enforce **resource-level authorization**, not just actions or OAuth scopes.

## 7. Approval, Separation of Duties, and accountability

Not all temporary access needs manual approval. Low-risk tasks can be policy auto-approved, whereas administrative rights need authorized sign-off.

| Request type | Suitable approval approach |
|---|---|
| Reading filtered logs of low-sensitivity systems | Policy auto-approval with audit |
| Viewing customer data for a ticket | Resource owner/manager approval |
| Exporting sensitive data | Explicit purpose and scope, proper approval |
| Production administration | On-call lead/owner approval, strong MFA, action logs |
| Editing IAM policies or granting roles | Privileged approval, strict SoD, monitoring |
| Emergency break-glass | Dedicated mechanism with alerts and post-review |

### 7.1. SoD prevents self-granting and self-concealment

One person must not by default request, approve, activate, and then certify/erase audit trails of their own admin rights. For high privileges, separate requester, approver, and auditor roles.

Short duration does not eliminate **self-approval** or **privilege escalation** risk.

### 7.2. Approvals must bind to the exact request

An approval for `logs.read` cannot be reused to grant `iam.admin`. If scope, action, tenant, or duration changes, the prior approval may no longer be valid. Systems must match request ID, approval ID, policy version, and entitlement semantics.

### 7.3. Preventing forged approvals

An API must never accept user-submitted JSON containing `approvedBy="director"` and treat it as approved. Approvals must come from workflows tracking approver identity, authority, and separate audit logs.

## 8. JIT activation, PIM, and PAM

When an eligible user requests a sensitive role, the system can require step-up auth, verify the approver, and activate briefly.

~~~mermaid
sequenceDiagram
    participant U as User
    participant P as Access Portal
    participant I as IdP / Policy / Approval
    participant T as Target / PAM
    participant A as Audit
    U->>P: Request action + resource + ticket
    P->>I: Verify eligibility, context, approval
    I-->>P: Approved with max duration
    P->>T: Activate targeted grant
    T-->>P: Operation response
    P->>T: Readback effective permissions
    T-->>P: Grant active in requested scope
    P->>A: Record ACTIVATED
    U->>T: Execute authorized action
    P->>T: Revoke at expiry or early close
    T-->>P: Revoke operation response
    P->>T: Readback
    T-->>P: Verified or remaining access
    P->>A: VERIFIED_CLOSED or PARTIAL
~~~

**PAM** can add credential vaulting, rotation, session recording, and command controls. **PIM** can manage eligibility, activation, and role assignments. Exact details depend on the vendor.

### 8.1. JEA reduces potential damage

Temporary admin for 15 minutes remains dangerous if scoped organization-wide. **Just Enough Administration** restricts the exact commands/actions usable, per session or target. It complements time limits rather than replacing them.

### 8.2. Covering all access paths

If a user exits a PAM session yet still holds a personal SSH key, local admin account, or direct DB login, temporary access is not fully revoked. Inventory and reconcile access paths outside the proxy/portal.

## 9. Effective timestamps, TTLs, and time constraints

A grant may be valid only within:

~~~text
validFrom  = 2026-11-23T09:00:00+07:00
validUntil = 2026-11-23T09:30:00+07:00

If now < validFrom: DENY
If validFrom <= now < validUntil: evaluate RBAC/ABAC/context
If now >= validUntil: DENY
~~~

Use explicit timezone timestamps, synchronized clocks, bounded clock skew, and trusted time sources.

### 9.1. Where does duration start counting?

An approval may happen ahead of activation. Specify whether TTL counts from:

- Request time;
- Approval time;
- Actual activation time;
- Or a fixed scheduled window.

If approved at 09:00 yet activated at 11:00, do not blindly assume every system starts counting TTL at 11:00. Align behavior with approved policy.

### 9.2. Portal expiry vs. target expiry

Three milestones can diverge:

1. **Expected expiry:** when policy requires access to end.
2. **Enforced expiry:** when the target actually blocks access.
3. **Verified expiry:** when readback/evidence confirms blocking.

If the portal displays `EXPIRED` at 09:30 while SaaS keeps accepting permissions until 09:35, that is **5 minutes of residual privilege**, which must be evaluated against SLA and risk.

### 9.3. Caching authorization decisions

A PDP may cache PERMIT. If cached for an hour on a 30-minute grant, stale decisions can keep permitting past expiry. Bound caches by **`validUntil`**, policy version, principal, resource, tenant, and context, and invalidate on revocation.

## 10. Right scope: subject, action, resource, and tenant

Permissions should not be defined solely by role names. Examine exact actions/resources:

| Requested task | Narrow grant | Inappropriate grant |
|---|---|---|
| Diagnose `payment-api` | `service.logs.read` on `payment-api` | `cloud.organization.admin` |
| Restart `payment-api` | `service.restart` on `payment-api` | Restart every service in cluster |
| Investigate ticket | `ticket.read` for approved ticket ID | `crm.export.all` |
| Reconcile invoices | `invoice.read` on tenant A | `invoice.read` across all tenants |
| Run a database migration | Only needed schema and operations | Standing database superuser |
| Inspect IAM policy | `iam.policy.read` on assigned scope | `iam.policy.write` across organization |

### 10.1. API scope does not mean access to every object

An access token with `invoice.read` does not prove the user can read every customer's invoices. APIs must enforce tenant, owner, classification, RBAC/ABAC, and specific constraints.

### 10.2. Permission to create new grants is riskier than it looks

A temporary grant with `role.assign` can create **long-lived permissions** for the user or peers. `document.share` can create unexpired download links. Restrict delegation and govern **secondary grants/artefacts** generated during a session.

### 10.3. Business SoD

Someone who created an invoice must not self-approve that same invoice even with an activated temporary approver role and strong MFA. Temporary privileges never bypass transaction-level separation of duties.

## 11. Early termination when conditions no longer hold

Permissions must be re-evaluated or revoked on triggers such as:

- Ticket closed or task completed.
- Approval withdrawn by an authorized party.
- User changes roles (Mover) or departs (Leaver).
- Account suspended or device reported compromised.
- Project or resource transferred to another owner/tenant.
- Anomalous session or leaked credential detected.
- Workload retired, moved environments, or changed owner.
- Grant expired per policy.

**Do not wait for TTL expiry when justification ended early** and policy requires revocation.

### 11.1. Multi-layer revocation

| Access path | What to check on revocation |
|---|---|
| JIT role/entitlement | Role deactivated or rejected by enforcement |
| IdP group/claim | Membership changed; tokens with old claims handled |
| SaaS local permission | Directly assigned roles removed |
| PAM session | Sessions/commands no longer executable |
| Access/refresh tokens | Unexpired tokens handled per policy |
| SSH keys/certificates | Trust, TTL, cert revocation, or host policy |
| API keys/secrets | User/workload-created credentials bounded/revoked |
| Share links | Links no longer accessible after grant ends |
| Cloud resource policies | Direct and inherited grants invalidated |
| Workload trust | Service principals and bindings still valid |

### 11.2. PARTIAL state when unverifiable

If a revoke returns HTTP 200 yet the target still shows the role active, do not record `VERIFIED_CLOSED`. Keep `PARTIAL` or `PENDING_VERIFICATION` with owner, deadline, and containment measures.

### 11.3. Effective permission readback

Readback can include reading roles via target API, checking group memberships, reconciling sessions/credentials, or running an authorized negative test. A single HTTP 403 on one endpoint does not prove every access path is closed.

## 12. IdP, SSO, OIDC/OAuth, and limits of token expiration

Temporary access typically combines centralized identity with target applications:

~~~mermaid
flowchart LR
    HR[HRIS / Lifecycle] --> IAM[IAM: Temporary Grants]
    U[User] --> IDP[IdP / SSO / MFA]
    IDP --> APP[Application / Resource Server]
    IAM --> IDP
    IAM --> TARGET[SaaS / PAM / Cloud IAM]
    APP --> POLICY[RBAC / ABAC Enforcement]
    TARGET --> POLICY
    POLICY --> DATA[(Protected Resources)]
    IAM --> AUDIT[Audit / Reconciliation]
~~~

### 12.1. Unexpired tokens after grant ends

~~~text
Temporary grant: 09:00 to 09:30
Access token: issued 09:20, expires 10:20
~~~

If the Resource Server checks only signature and `exp`, it may keep trusting embedded roles until 10:20. **Token validity differs from entitlement validity.**

A solution may combine:

- Appropriate access token TTLs that do not outlive expiring privileges where supported.
- Checking grant `validUntil` at API/PDP.
- Introspection, account/entitlement state checks, or revocation per AS/RS contract.
- Invalidating sessions, refresh tokens, or applying denylists appropriately.
- Re-issuing tokens without expired permission claims post-expiry.
- Keeping object-level authorization active regardless of token validity.

Never assume IdP logout or user disablement instantly kills all SaaS sessions/tokens.

### 12.2. MFA freshness differs from permission freshness

In OIDC, `auth_time` or `acr/amr` informs authentication context per issuer contract. Yet recent MFA **does not extend `validUntil`**, prove a role stays valid, or grant resource access.

### 12.3. Enforcing exact API audience

An access token issued for a reporting API must not be accepted at a payment API just because both share an IdP. Resource Servers must check issuer, audience, expiration, and token profile before evaluating temporary policies and object permissions.

## 13. SCIM, provisioning, and temporary access

SCIM supports User/Group/membership provisioning as offered by the SaaS app. It can:

1. Add a user to a group at activation.
2. Remove the user from the group at expiry/revocation.
3. Disable the account on Leaver.
4. Reconcile User/Group state at target.

However, **SCIM does not natively define a full JIT permission workflow**, enforce approvals/TTLs, or guarantee revocation of sessions, tokens, local roles, or direct ACLs.

### 13.1. Synchronization lag

Suppose IAM sends remove-group at 09:30 yet SaaS applies the update at 09:33. Access can persist during that window. Verify how the SaaS evaluates memberships, caches/sessions, and when access is actually blocked.

### 13.2. SCIM and JIT provisioning

JIT provisioning creates an account on a user's first login; it is not temporary access. A JIT-provisioned account can hold long-term roles unless governed by dedicated lifecycle/deprovisioning.

## 14. RBAC and ABAC for Time-bound Access

RBAC can manage temporarily activated roles:

~~~text
subject = employee-1042
role = prod.operator
resourceScope = prod/tenant-a/payment-api
activeFrom = 09:00
activeUntil = 09:30
~~~

Never assume every RBAC/SCIM group supports an `expiresAt` attribute. When targets lack native expiration, use automated removal and compensating controls to shrink delayed revocation.

### 14.1. ABAC checking context and time limits

~~~text
PERMIT if:
  subject.employmentStatus == ACTIVE
  AND subject.hasApprovedTemporaryGrant("service.restart")
  AND resource.id == "prod/tenant-a/payment-api"
  AND now >= grant.validFrom
  AND now < grant.validUntil
  AND session.assurance meets requiredPolicy
  AND ticket.status IN ["OPEN", "IN_PROGRESS"]
  AND resource.tenantId == subject.allowedTenantId
~~~

Employment status, approvals, tickets, resources, and clocks must come from trusted sources. Never trust client-declared open tickets or valid approvals.

### 14.2. Attribute freshness

If HRIS records a Leaver or a ticket closes while the PDP uses stale data past the risk window, grants can be misused after justification ends. Attribute freshness and temporary access must be co-designed.

## 15. Pseudocode for request-time grant verification

~~~text
function authorizeTemporaryAction(request):
    principal = verifyTrustedPrincipalAndSession(request)
    if principal is NONE:
        return UNAUTHENTICATED

    resource = loadTrustedResource(request.resourceId)
    if resource is NONE:
        return NOT_FOUND

    if principal.currentEmploymentStatus != ACTIVE:
        return DENY

    grant = trustedGrantStore.findMatching(
        principal.id, request.action, resource.id, resource.tenantId
    )

    if grant is NONE or grant.status != ACTIVE:
        return DENY

    now = trustedClock.now()
    if now < grant.validFrom or now >= grant.validUntil:
        return DENY

    if not grant.approvalStillValid:
        return DENY

    if not subjectMeetsAuthenticationAndDevicePolicy(principal):
        return REQUIRE_STEP_UP_OR_DENY

    if not evaluateRBAC_ABAC_SoD(principal, request.action, resource):
        return DENY

    return PERMIT_WITH_AUDIT_CONTEXT
~~~

This is pseudocode, not a production implementation. Real systems must solve consistency, token binding, caching, derived rights, TOCTOU, and separating grant issuance from grant use.

### 15.1. TOCTOU right at the boundary

If an API checks access at 09:29:59 and executes a dangerous command at 09:30:05, define a clear policy on when validity must hold. For irreversible changes, consider checking inside the same transaction or using version/fencing mechanisms.

### 15.2. Re-granting rights

If a user holds `role.assign` during a temporary session, enforce that new grants cannot exceed allowed duration, scope, or authority. The simplest control is **never granting delegation** unless the task explicitly requires it.

## 16. Break-glass: controlled emergency access

**Break-glass** handles outages of normal access/auth systems or emergencies needing pre-prepared access paths.

A valid mechanism needs:

- Defined activation triggers and protected resources.
- Protected accounts/credentials; avoid casual sharing.
- Immediate alerts to independent parties and strict post-review.
- Session/command evidence where infrastructure supports.
- Bounded actions and duration wherever possible.
- Credential rotation/revocation and session cleanup post-use.
- Periodic testing during simulated core outages.
- Policy separating true break-glass from routine maintenance exceptions.

### 16.1. Avoiding circular dependencies

If primary IdP/PAM is down, requiring break-glass to call that very IdP/PAM for approval locks everyone out. Design suitable independence while retaining protection and auditability.

### 16.2. Keep break-glass from becoming a backdoor

An emergency admin account used daily without an owner, logging, or rotation is a high-risk standing privilege—not JIT access.

## 17. Temporary access in the Joiner lifecycle

In Joiner, new hires may need brief onboarding permissions, such as:

- Standing access: `project.viewer` for assigned duties.
- Temporary access: `project.import` for one session to migrate data.
- Temporary right ends after import or expiration.
- Standing viewer remains only while work need continues.

Workflow:

1. HRIS verifies identity, status, and start date.
2. IdP creates account and enforces risk-appropriate MFA.
3. IAM separates baseline entitlements from temporary grants.
4. Confirm task, scope, approval, and duration.
5. Activate no earlier than effective date.
6. Read back granted permissions.
7. Revoke on schedule and verify remaining access matches baseline.

**Joiner mistake:** granting "temporary full admin for new hires" with nobody owning removal.

## 18. Temporary access in the Mover lifecycle

Mover includes department transfers, project changes, new duties, or work handover.

Example: An moves from Finance to Operations:

| Permission | Before Mover | Valid after Mover |
|---|---|---|
| Finance viewer | Needed for old job | Revoke |
| Operations viewer | Not yet held | Grant per new task |
| Finance handover read | Not yet held | May grant temporarily on select docs |
| Invoice approver | Held | Revoke when basis ends |
| Production restart | Not yet held | JIT with approved task |

### 18.1. Handover is not keeping all old permissions

Instead of leaving a Finance role active for a month, identify the specific documents/tasks to hand over and grant temporary read access over that scope with approval, TTL, and readback.

### 18.2. Out-of-order events

An old Mover job may run after a Leaver event. Never re-enable groups or temporary grants merely because an event arrived last. Use lifecycle versions, `effectiveAt`, desired-state checks, and idempotent retries to stop privilege resurrection.

## 19. Temporary access in the Leaver lifecycle

When an employee leaves, active temporary grants must be blocked at Leaver time if that precedes `validUntil`.

~~~text
Grant validUntil: 20:00
Leaver effectiveAt: 17:00
Policy access cutoff: 17:00
~~~

Waiting for a 20:00 batch expiry leaves three hours of unauthorized privilege.

### 19.1. Layers to control

- IdP/SSO blocks new authentication.
- Grant store revokes active grants.
- PAM/PIM ends relevant activations and sessions.
- SCIM/API removes roles/groups and disables SaaS accounts.
- Cloud IAM/databases revoke direct permissions.
- Tokens/sessions checked against continued use of old privileges.
- User-generated credentials/share links/API keys reviewed.
- Reconciliation verifies state at every target.

### 19.2. Ownership and active resources

An administrator's Leaver **does not mean deleting every dataset or job they managed**. Transfer ownership of legitimate services, documents, and workloads while revoking personal access.

### 19.3. Measuring actual revocation time

Distinguish policy cutoff time, command sent time, target block time, and verified time. Never report rosy SLAs using HTTP 200 timestamps instead of actual revocation.

## 20. Temporary access for service accounts and workloads

A CI/CD pipeline may need deploy or secret-update rights for a few minutes. Instead of long-lived cloud admin credentials:

1. Create a dedicated workload principal with owner/environment/purpose.
2. Use workload identity federation or short-lived credentials if supported.
3. Constrain issuer, audience, subject, target resource, and permissions.
4. Scope permissions per job/action.
5. Revoke or expire credentials/trust per policy.
6. Reconcile stale role/trust bindings when jobs change or retire.
7. Audit service principals; never pretend a human completed MFA.

### 20.1. Even a 5-minute token can be too broad

A short-lived token carrying `cloud.admin` across every project still causes massive damage if stolen or misused. TTL never substitutes for action/resource scoping.

### 20.2. Workloads are not personal accounts

Never automate reading an employee's OTP so a nightly job can run. Workloads need machine authentication, scope, owner, and dedicated lifecycles; humans editing production workloads must follow MFA/approvals during admin login.

### 20.3. Transfer ownership when an employee leaves

Do not rush to delete a production bot just because its previous owner departed. Confirm whether the bot is still needed; if so, transfer ownership, revoke the departed person's credentials, and review workload grants/trust.

## 21. Common pitfalls and controls

| Pitfall | Consequence | Control |
|---|---|---|
| TTL exists only in portal | Target still permits past expiry | Enforcement and readback |
| Full admin for a few minutes | Huge blast radius in short window | JEA, resource scope, SoD |
| Self-approval | User grants themselves dangerous rights | Separate requester and approver |
| JWT outlives grant | Stale permission claims stay valid | Runtime entitlement checks or revocation |
| Slow SCIM sync | Residual rights in SaaS | Lag alerts, reconciliation, containment |
| PDP cache keeps PERMIT | Access extends past `validUntil` | Bound decision cache / invalidate |
| Local roles outside IAM | Group removed yet admin remains | Inventory and reconciliation |
| Stale event retries | Re-grants access post-Leaver | Sequence/version + idempotency |
| Endless renewals | Temporary turns into standing privilege | Cap renewals and require new approvals |
| Forgotten secondary grants | Share links or API keys linger | Govern delegations and artefacts |
| Shared credentials | Loss of individual attribution | Dedicated principals/sessions, no shared secrets |
| Unaudited break-glass | Abuse goes undetected | Alerts, post-review, rotation |
| Wrong-tenant permissions | Cross-org data leakage | Namespaces and object authorization |
| Ownerless workload rights | Orphaned secrets/trusts | Owner, expiry, review |
| Closing revoke without readback | Real access still exists | Explicit VERIFIED/PARTIAL states |

### 21.1. Renewals require re-evaluation

A request for 30 more minutes must never blindly edit `validUntil` from client input. Re-check task, ticket, subject status, approval, and maximum total duration. Prevent chained short grants from bypassing policy caps.

### 21.2. Handling targets that cannot revoke immediately

If a target lacks fast revocation, block network paths, invalidate upstream credentials, lock accounts, update resource policies, or apply approved containment. Record limitations and when effective access is actually blocked.

## 22. Activation and revocation pseudocode

### 22.1. Activating a grant

~~~text
function activateTemporaryAccess(request):
    user = authoritativeIdentityStore.get(request.subjectId)
    task = trustedTicketStore.get(request.ticketId)
    policy = policyStore.findApplicablePolicy(
        request.action, request.resourceId
    )

    if user.status != ACTIVE:
        return DENY
    if task is NONE or not task.isAuthorizedAndOpen:
        return DENY
    if not policy.userEligible(user):
        return DENY
    if not policy.allowsScope(request.action, request.resourceId):
        return DENY

    approval = approvalService.verifyExactRequest(request)
    if not approval.valid:
        return DENY
    if policy.forbidsSelfApproval and approval.actorId == user.id:
        return DENY

    duration = min(request.duration, policy.maxDuration,
                   approval.maxDuration)
    grant = grantStore.createIdempotentGrant(
        requestId=request.id,
        subjectId=user.id,
        action=request.action,
        resourceId=request.resourceId,
        validUntil=trustedClock.now() + duration,
        lifecycleVersion=user.lifecycleVersion
    )

    target.applyGrant(grant)
    if not target.readbackExactEffectiveGrant(grant):
        grantStore.markPartialAndEscalate(grant.id)
        return PARTIAL

    grantStore.markActive(grant.id)
    return ACTIVE_WITH_AUDIT_ID
~~~

### 22.2. Reconciling after expiry or trigger

~~~text
function reconcileTemporaryGrants():
    for grant in grantStore.findPotentiallyInvalidGrants():
        user = authoritativeIdentityStore.get(grant.subjectId)
        shouldRevoke = (
            trustedClock.now() >= grant.validUntil
            or grant.explicitRevokeRequested
            or user.status != ACTIVE
            or user.lifecycleVersion != grant.eligibleVersion
        )

        if not shouldRevoke:
            continue

        grantStore.markRevoking(grant.id)
        target.revokeGrantIdempotently(grant)

        if target.verifyNoEffectiveAccessForThisGrant(grant):
            grantStore.markVerifiedClosed(grant.id)
        else:
            grantStore.markPartialAndEscalate(grant.id)
~~~

Both snippets are **educational pseudocode**, not production programs. Production code must handle transactions, concurrent requests, network errors, source freshness, TOCTOU, tokens/sessions, and all grant paths. One revoked grant does not prove the user lacks **all permissions** on a resource if other valid grants exist; verification must evaluate **the specific entitlement being revoked** and overall policy.

## 23. Case study: JIT production access

### 23.1. Context

An enterprise runs `payment-api`. Nam is a support engineer holding standing `support.viewer`. During incident INC-2841, Nam needs to restart the service within a maintenance window.

Security requirements:

- Only `service.restart` on `prod/tenant-a/payment-api`.
- Approved by Production duty manager.
- Appropriate MFA assurance, no self-approval.
- Maximum 30 minutes, early-revocable.
- Audit across request, activation, action, and verification.
- No `global-admin` or shared credentials.

### 23.2. Illustrative timeline

| Time | Event | Required evidence |
|---|---|---|
| 08:55 | Nam submits request | Request with valid ticket and scope |
| 08:57 | Duty manager approves | Approval bound to request and duration |
| 09:00 | Grant activated | Target role/action readback |
| 09:04 | Nam restarts service | Resource/action audit |
| 09:08 | Ticket closed | Early revocation triggered |
| 09:09 | Target blocks action | Evidence permission ended |
| 09:10 | Workflow closed | `VERIFIED_CLOSED` if evidence complete |

Timestamps are illustrative only, not standardized SLAs.

### 23.3. Incident 1: token keeps permission after ticket closes

A JWT issued at 09:01 expires at 10:01. If the API checks only signature/exp and role claims, Nam can still restart after 09:08. Check live grant state or use proper token/session revocation rather than relying solely on token expiry.

### 23.4. Incident 2: SCIM group removal lags

IAM removes membership at 09:08, yet SaaS applies the change at 09:13. The revoke command succeeds at the protocol level while real access lingers for five minutes. Keep status `PARTIAL`, measure revocation lag, and apply containment if high risk.

### 23.5. Incident 3: Nam loses eligibility while grant is active

Nam transfers to another team at 09:05 and leaves the on-call rotation. Temporary access must be re-evaluated per policy and revoked early. Request-time eligibility never overrides current status.

## 24. Auditing and operational metrics

An audit record must answer: **Who requested what, why, who approved, when did it activate, what did they do, and when was it actually blocked?**

~~~json
{
  "eventId": "temporary-access-2026-006",
  "grantId": "tmp-access-2026-006",
  "principalRef": "employee-1042",
  "subjectType": "USER",
  "action": "service.restart",
  "resourceRef": "prod/tenant-a/payment-api",
  "reasonRef": "INC-2841",
  "approvalRef": "APR-9051",
  "policyVersion": "jit-service-v4",
  "activatedAt": "2026-11-23T09:00:00+07:00",
  "validUntil": "2026-11-23T09:30:00+07:00",
  "revokeReason": "INCIDENT_CLOSED",
  "revokeRequestedAt": "2026-11-23T09:08:00+07:00",
  "verifiedRevokedAt": "2026-11-23T09:09:30+07:00",
  "finalState": "VERIFIED_CLOSED",
  "correlationId": "INC-2841"
}
~~~

This is fictional JSON. Never log raw access tokens, private keys, passwords, OTPs, or session cookies. Session recordings require privacy policies, restricted viewing permissions, and retention limits.

### 24.1. Milestones that must not be mixed up

- Approval time: when the authorized party approved.
- Activation time: when the grant took effect.
- Intended expiry: deadline when access should end.
- Revoke requested: revocation command dispatched.
- Enforced revocation: access actually blocked.
- Verified revocation: system holds confirmation evidence within scope.

If a revoke command was sent without target evidence, never fabricate a verified timestamp.

### 24.2. KPIs/SLOs to track

| Metric | Meaning |
|---|---|
| Count of standing admin grants | Continuously exposed high-privilege surface |
| JIT vs. standing usage ratio | Progress cutting unnecessary standing rights |
| Activation latency | Operational efficiency |
| Self-approval violation rate | SoD gaps |
| Grants exceeding maximum duration | Misconfiguration or renewal abuse |
| Expiry-to-enforcement lag | Delay in blocking access |
| `VERIFIED_CLOSED` rate | Quality of revocation evidence |
| `PARTIAL` count / oldest pending | Unresolved residual risk |
| Break-glass count | Usage level and potential abuse |
| Ownerless workload grants | Non-human identity governance gaps |
| Out-of-scope request block rate | Authorization quality |
| Secondary grants surviving expiry | Unmanaged indirect rights |

Metrics must define denominators, scope, and telemetry lag. High JIT adoption means little if every request grants full-admin.

## 25. Temporary access test matrix

| Test | Expectation |
|---|---|
| Unauthenticated user requests sensitive role | Denied |
| Leaver/suspended user | Activation denied |
| Request missing mandatory ticket | Denied or requires completion |
| Ineligible user | Not activated |
| Requester self-approves when policy forbids | Denied |
| Approval for `logs.read` reused for `iam.admin` | Denied due to action mismatch |
| Tenant A grant used on tenant B | Denied |
| Duration exceeds policy max | Capped or denied |
| Request before `validFrom` | No access yet |
| Request right before `validUntil` | Allowed only if other conditions pass |
| Request at or after `validUntil` | Denied |
| Ticket closed before expiry | Triggers early revocation |
| Mover removes eligibility | Revoked/re-evaluated per policy |
| Leaver earlier than TTL | Blocked at Leaver timestamp |
| JWT unexpired after grant ends | Revoked action cannot execute |
| PAM session still open | Action blocked/session terminated per mechanism |
| SCIM API returns 200 yet role remains | `PARTIAL`, retry/escalation |
| Group removed yet direct ACL remains | Residual access path detected |
| Break-glass used outside incident | Audited/alerted/denied per policy |
| Workload credential unexpired yet trust revoked | Blocked per designed mechanism |
| Stale PDP cache PERMIT | Not accepted post-expiry |
| Service clock skew | Does not extend access against policy |
| Worker processes duplicate expiry event | Idempotent, does not re-grant |
| Scope altered post-approval | Rejected or requires re-approval |
| User extends repeatedly in sequence | Blocked past caps and approval policy |
| Token/API key created during temporary session | Lifecycle of new artefact governed |
| Valid in-scope unexpired grant | Permits valid action, logs audit |
| Backend called directly bypassing gateway | Authorization still enforced |

### 25.1. Time boundary testing

Evaluate at `validFrom` minus a small delta, exact `validFrom`, just before `validUntil`, exact `validUntil`, and past `validUntil`. Test alongside pre-expiry issued tokens, stale caches, and delayed JML events.

### 25.2. Real target testing

Do not verify only that the portal shows `EXPIRED`; verify enforcement at the target system using readback APIs or approved behavioral tests without causing unsafe production mutations outside permitted bounds.

## 26. Mistakes to avoid

**"Adding `expiresAt` in the database is enough."** Not if the API or PAM target fails to enforce expiration.

**"A temporary password equals temporary access."** Credential lifetime and entitlement lifetime are distinct concepts.

**"Strong MFA justifies standing admin forever."** MFA never replaces least privilege.

**"Full admin for 15 minutes is always safe."** Overly broad rights can still be abused within 15 minutes.

**"Closing the ticket and sending remove-group finishes everything."** Old sessions, local roles, share links, and tokens may linger.

**"SCIM 200 means all access is gone."** Readback and effective-access verification are required.

**"JIT provisioning is JIT access."** Accounts created at login can retain long-term roles.

**"Leaver can wait a few days for grants to expire."** If employment ends early, access must stop per Leaver policy.

**"Break-glass can be an unaudited shared admin."** That is a risky backdoor needing protection and post-review.

**"Short-TTL workload tokens make any scope fine."** Short-lived credentials do not replace action/resource scoping.

**"When temporary roles end, API keys created during the session die too."** Secondary artefacts can survive independently.

**"Conditions only need checking at activation."** During an active grant, Mover, Leaver, incident closure, or resource changes can occur.

## 27. Practice scenarios

### Scenario A: admin access after maintenance

An engineer gets `database-admin` for table maintenance, and the team plans to remove it manually over the weekend. Work finishes in one hour.

**Analysis:** Over-provisioned in both time and scope. Define specific action, schema, TTL, approval, auto-expiry/containment, and readback.

### Scenario B: token outlives permission

A report-export grant expires at 10:00, yet a token issued at 09:50 stays valid until 10:50.

**Analysis:** The API must not equate an unexpired token with a valid grant. Check entitlement expiry or apply suitable session/token revocation.

### Scenario C: Mover handing over three documents

An employee moves to a new team and needs to view three old documents for two days to hand over work.

**Analysis:** Revoke the broad old team role; grant read-only access strictly on those three documents with owner, approval, `validUntil`, and revocation verification.

### Scenario D: Contractor departs early

A contractor holds a grant until day 30, yet the contract terminates on day 25.

**Analysis:** Leaver `effectiveAt` must block the grant per policy starting day 25, rather than waiting for day 30.

### Scenario E: IdP outage and break-glass

The IdP goes down while the payment system needs emergency recovery.

**Analysis:** Break-glass plans must work independently of the downed IdP while still constraining access, sending independent alerts, and requiring post-review and rotation.

### Scenario F: temporary access spawns long-lived API key

During a 15-minute admin session, a user creates an API key with export permissions and saves it in a script. The admin role expires, yet the API key keeps working.

**Analysis:** Govern secondary credentials/permissions, not just the initial grant. Restrict key-creation privileges and maintain revocation/handover mechanisms.

## 28. Temporary access design checklist

1. **Purpose:** Does the task have a clear ticket/purpose and owner?
2. **Subject:** Is the human or workload stably identified and currently eligible?
3. **Action:** Are permissions narrowly scoped to exact operations?
4. **Resource:** Does the target specify tenant, project, environment, and instance?
5. **Eligibility:** Are eligible privileges separated from active privileges?
6. **Approval:** Does the approver hold authority and satisfy SoD?
7. **Authentication:** Does MFA/step-up meet assurance for sensitive access?
8. **Time:** Are `validFrom`/`validUntil`/`maxDuration` and timezone unambiguous?
9. **Activation:** Is there readback verifying the target applied exact permissions?
10. **Enforcement:** Does the API/PDP check the grant at action time?
11. **RBAC/ABAC:** Do policies combine role, resource, context, and state?
12. **JEA:** Are commands/actions restricted instead of granting full-admin?
13. **PAM/PIM:** Are sessions and privileged paths covered?
14. **Token/session:** Can JWTs, refresh tokens, or SaaS sessions outlive the grant?
15. **SCIM:** Do provisioning groups have sync lag or miss local roles?
16. **Revoke early:** Do incident close, Mover, Leaver, or eligibility loss trigger early revocation?
17. **Expiry:** Does access end via enforcement, not just a UI color change?
18. **Verification:** Is effective access read back at the target?
19. **Partial failure:** Are there an owner, deadline, escalation, and containment?
20. **Secondary grants:** Are share links, API keys, and delegated roles governed?
21. **Renewal:** Are extensions prevented from bypassing policy or approval?
22. **Break-glass:** Are emergency controls usable, alerted, and post-reviewed?
23. **Workload:** Do workloads have dedicated owners, scopes, credentials, trust, and TTLs?
24. **Joiner:** Are baseline rights separated from temporary onboarding rights?
25. **Mover:** Are old roles removed and only narrow handover rights granted?
26. **Leaver:** Are grants blocked at employment cutoff regardless of remaining TTL?
27. **Audit:** Can request/approval/activation/use/revoke/verify be correlated?
28. **KPIs:** Are standing rights, lag, `PARTIAL`, and exceptions tracked?
29. **Testing:** Are boundary, stale-token, wrong-tenant, cache, direct-grant, and race tests run?
30. **Accountability:** Who is accountable if a target retains access past expiry?

---

**Key takeaway:** **Temporary access** means permission for **the right subject, right action, right resource, and strictly while justification holds**—not merely a short-lived password or token. Implementing Least Privilege requires coordinating **JIT/JEA, PAM/PIM, approvals, MFA, and RBAC/ABAC** with a request–activate–expire/revoke–verify workflow. In **Joiner–Mover–Leaver**, only after verifying actual permissions are gone across IdP, SSO, SCIM, APIs, SaaS, and related workloads can you conclude **residual access** has been reduced.
