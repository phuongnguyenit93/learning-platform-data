# Zero Trust and Identity

> **Chapter:** Zero Trust IAM  
> **Topic:** Zero Trust and Identity  
> **Learning Scope:** Identity lifecycle management in Identity and Access Management (IAM), from verification and account creation to granting, reviewing, and revoking permissions under the **Joiner–Mover–Leaver (JML)** model. This lesson connects IdP, SSO, SCIM, RBAC/ABAC, machine identities, auditing, and handling residual access.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain why **identity is a central input to a Zero Trust access decision** yet a single successful login is not sufficient to trust all subsequent actions.
2. Distinguish between identity proofing, authentication, account provisioning, authorization, policy enforcement, and auditing; identify the roles of the IdP, SSO, SCIM, applications, and lifecycle management systems.
3. Design access decisions that depend on **subject, resource, action, and context**, combining RBAC and ABAC with the principle of least privilege.
4. Apply Zero Trust to Joiner, Mover, and Leaver scenarios as well as workload/service account identities.
5. Identify and measure gaps such as orphaned accounts, still-valid tokens, stale permissions after department transfers, and service accounts using long-lived secrets.

## 2. What Questions Does Zero Trust Ask of an Identity?

In a network-perimeter approach, a system might treat users inside a VPN or internal network as relatively trustworthy. **Zero Trust** eliminates implicit trust based on network location or having previously signed in. Every resource access request must be evaluated against policy using appropriate signals.

Three commonly used implementation principles:

- **Verify explicitly:** use evidence about identity, authentication assurance level, account status, device, risk, and the resource being accessed.
- **Least privilege access:** allow the right action on the right resource for the required duration; separate conflicting duties.
- **Assume breach:** an already authenticated account, session, or device can still be compromised or experience a change in risk; the system must limit the blast radius and detect anomalies.

For example, employee An successfully signs in via SSO with MFA. When An opens the finance application, the fact that SSO confirmed "this is An" **does not automatically** answer "is An allowed to view company B's invoices" or "is An allowed to approve transfers." The finance API must still check current permissions, tenant, sensitivity level, and request context.

One way to model a decision:

**Decision = Policy(subject, resource, action, context)**

Where:

| Component | Question to Answer | Example Attributes |
|---|---|---|
| **Subject** | Who or which workload is calling? | Stable ID, identity type, active status, groups/roles, authentication method, accountable person/team |
| **Resource** | Which data or service is being accessed? | Invoice ID, tenant, owner, data classification, production environment |
| **Action** | Which operation is permitted? | read, create, approve, export, delete, assume-role |
| **Context** | Under what conditions is the request occurring? | Device trust, time, session risk, network source, location if lawful and necessary, step-up authentication result |

**Key point:** "Authenticated" is a signal that allows *evaluating* access; it is not a license to access every resource. Policy can return **allow**, **deny**, or require **step-up authentication** or an additional approval workflow. Default to deny when critical evidence is missing.

## 3. IAM Concepts to Distinguish

| Concept | Primary Responsibility | Should Not Be Confused With |
|---|---|---|
| **Identity proofing** | Confirming a person/subject truly is the claimed entity, at a level commensurate with risk | Daily sign-in |
| **Identity lifecycle** | Creating, updating, suspending, revoking, and terminating identities as relationships/roles change | Creating a user only once |
| **Authentication (AuthN)** | Verifying evidence that the requester is the claimed subject | Permission to read/modify a resource |
| **Authorization (AuthZ)** | Deciding whether a specific action is permitted on a specific resource | SSO success |
| **Provisioning / deprovisioning** | Synchronizing accounts, attributes, groups, and status to target applications | Checking permissions at API runtime |
| **Session/token management** | Issuing, scoping, refreshing, and terminating sessions or tokens | Deleting an account in a database |
| **Access review / attestation** | Business owners confirming that current permissions remain justified | Replacing runtime policy enforcement |
| **Audit / monitoring** | Recording and detecting access events, permission changes, and state drift | A mechanism that directly blocks access |

An organization can have a centralized authenticating **Identity Provider (IdP)**, **Single Sign-On (SSO)** across many applications, and **SCIM** for account provisioning, yet still fail to meet Zero Trust goals if each API skips resource-level permission checks or if a departing employee can still use an old refresh token.

### Reference Architecture Flow

~~~mermaid
flowchart LR
    HR["HR / Contract Source"] -->|"Joiner–Mover–Leaver events"| LC["Lifecycle orchestration"]
    LC -->|"Create, update, disable identity"| IDP["IdP / Directory"]
    LC -->|"SCIM or provisioning API"| APP["Application accounts"]
    S["User / workload"] -->|"SSO or appropriate token"| PEP["Application / API gateway / PEP"]
    PEP -->|"Subject + Resource + Action + Context"| PDP{"Policy decision / PDP"}
    IDP -->|"Trusted status and attributes"| PDP
    CTX["Device, session, sensitivity, risk"] --> PDP
    PDP -->|"Allow / Deny / Step-up"| PEP
    PEP -->|"Only when permitted"| DATA["Resource"]
    LC --> LOG["Logs / Audit"]
    PEP --> LOG
    PDP --> LOG
~~~

**Read the diagram along two distinct paths:**

1. **Lifecycle management path (control plane):** HR sources and approval workflows generate events; the IAM system updates identities, groups, status, and accounts in applications.
2. **Access handling path (data plane):** the user/workload sends a request; the **Policy Enforcement Point (PEP)** intercepts the request and enforces the result from the **Policy Decision Point (PDP)**. The PDP uses policies, attributes, and trust signals. In the NIST SP 800-207 model, there is also a **Policy Administrator (PA)** component that helps establish or terminate the communication path according to policy decisions; the exact separation depends on the deployment architecture.

The diagram only illustrates logical responsibilities. A PEP may reside in an API, service mesh, proxy, or application; many organizations deploy both gateway checks and object-level permission checks inside the service itself. **Token validation at the gateway does not replace per-record/per-tenant authorization checks in the backend.**

## 4. Relationship Between IdP, SSO, SCIM, and Zero Trust Policies

### 4.1. IdP and SSO: Centralized Authentication, Bounded Signals

The IdP manages identities, authentication sessions, and configured attributes. With **OpenID Connect (OIDC)**, an application can receive an ID token to learn about the authentication event; with **OAuth 2.0**, an access token is issued for accessing APIs according to audience/scope; **SAML** typically conveys assertions for federated sign-in. Choose the protocol based on the application's requirements and trust model.

On the service side, it is necessary to validate **the signature or token verification mechanism, issuer, audience, expiration, and relevant constraints**, and evaluate the AuthZ policy. Do not treat a username or role sent directly by the client as a source of truth.

Even when SSO has succeeded, the access decision must consider:

- **Current status:** is the account active, suspended, restricted, or terminated?
- **Session assurance level:** what method did the user just authenticate with, and is phishing-resistant MFA/step-up required for sensitive actions?
- **Permissions and scope:** does the role apply to the current resource and tenant?
- **Changing risk:** has the device fallen out of compliance, does the session show signs of hijacking, has the account been revoked, or has the duty changed?

**Note on tokens:** an already issued self-contained access token (e.g., JWT) can still be accepted until it expires if the service only verifies its signature and expiration. Disabling a user at the IdP **does not guarantee that every token is immediately invalidated** across all systems. Reduce this exposure window through appropriate token lifetimes, revoking refresh tokens/sessions, checking current status when needed, introspection, or mechanisms that propagate permission-change events where supported by the platform. You must understand the real limits of each application.

### 4.2. SCIM: Lifecycle Synchronization, Not an Access Decision Engine

**System for Cross-domain Identity Management (SCIM)** is a standard protocol/format supporting user and group management between a source system and target applications. A common flow: the IAM system creates a user, updates department attributes, adds/removes groups, and sets the account inactive when an employee departs.

SCIM handles **account and attribute synchronization**, whereas permitting a specific API request is the responsibility of the policy enforcement system. Synchronization can be delayed or fail; therefore, a Leaver event must be monitored until target systems confirm revocation, while prioritizing fast-acting access blocks on the authentication/access path.

### 4.3. RBAC, ABAC, and Combined Policies

- **RBAC (Role-Based Access Control):** assigns permissions by roles such as support_agent, finance_analyst, finance_approver. Easy to audit across broad business groups, but prone to "role explosion" if every fine-grained condition is turned into a separate role.
- **ABAC (Attribute-Based Access Control):** decides based on subject, resource, action, and context attributes such as same tenant, data within an allowed region, compliant device, or support hours restrictions.
- **Combining RBAC + ABAC:** roles define baseline capabilities, while attributes constrain the scope of each request. When specific owner/member relationships need to be enforced, relationship checks between subject and resource can be added.

Example of a **descriptive** policy, not a configuration to deploy directly:

~~~yaml
policy_id: finance.invoice.read
effect: allow
action: invoice.read
requires:
  subject.status: active
  subject.role: finance_analyst
  subject.tenant_id: same_as_resource_tenant
  device.compliant: true
  session.auth_strength: phishing_resistant_mfa
  request.risk_score_at_most: 30
default: deny
~~~

Even if the user has the finance_analyst role, the system still denies invoices belonging to another tenant or requests from a non-compliant device. The field "risk score 30" only illustrates an internal policy; there is no universal threshold for all organizations. Actions such as **approve_payment** or **export_bulk** require dedicated policies and may add separation of duties, approval, or step-up authentication checks.

## 5. Zero Trust Across the Joiner–Mover–Leaver Lifecycle

The key unifying principle is that **today's access decision must reflect current roles and relationships**, rather than trusting permissions granted in the past.

| Stage | Triggering Event | Identity and Access Handling | Zero Trust Controls to Maintain |
|---|---|---|---|
| **Joiner** | Valid HR/contract record; manager confirms role and start date | Risk-appropriate identity proofing; create unique identity; enroll MFA; provision standard groups/permissions via workflow/SCIM | Do not grant sensitive access solely because the user exists; check role, device, tenant, and effective time upon access |
| **Mover** | Change in group, position, project, responsibility level, or data region | Recompute required permissions; revoke no-longer-appropriate permissions; approve new permissions and handle time-bound exceptions | Do not accumulate old and new permissions by default; force sessions/tokens/policies to reflect the change |
| **Leaver** | End of contract, resignation, end of collaboration, or emergency termination | Disable identity, block new sign-ins, revoke sessions/refresh tokens, remove groups, disable app accounts, revoke keys and delegated rights | Block residual access; confirm status on each application, handle offline/failed syncs, retain logs per policy |

### 5.1. Joiner: Proofing and Binding Permissions to Job Purpose

A new customer support employee needs permission to view assigned tickets. Sample workflow:

1. A trusted HR source generates an onboarding event, binding a **stable subject ID** to the new hire; avoid relying on email because email addresses can change or be reused.
2. The IAM system verifies/reconciles identity at the appropriate level, creates the user in the IdP, enrolls strong authentication methods, and assigns a manager.
3. Baseline permissions are assigned based on governed attributes (department, role, worker type, tenant). SCIM or an API provisions the account to the ticketing application.
4. When opening a ticket, the API still checks that the employee is active, the ticket belongs to an allowed tenant, and the user has an appropriate relationship to that ticket. Account existence is not sufficient to bypass these checks.
5. Production admin permissions, special data access, or bulk exports are granted via separate requests with an approver, justification, and expiration.

### 5.2. Mover: Removing Old Permissions Before Creating Overlap

Employee Binh transfers from **Support** to **Finance**. If only the Finance group is added without removing Support, Binh could retain both customer data viewing rights and transaction approval rights, leading to excess permissions and separation-of-duties conflicts.

Sound process:

1. Receive a role-transfer event with an effective date and approving owner.
2. Compute **desired entitlements** for the new role from trusted attribute sources; compare against **actual entitlements** in the IdP and each application.
3. Remove permissions no longer needed and handle special permissions using expiration and approvals; sequence cutover/handover to avoid uncontrolled business disruption.
4. Update groups and attributes, propagate permission-change events, and handle sessions/tokens that may carry old role claims.
5. Post-change verification: confirm Binh cannot view prior sensitive tickets and can only perform financial actions within the granted scope.

**Common pitfall:** an old access token still contains the Support claim; a service that merely checks this claim may continue allowing access until the token expires. When rapid revocation is needed, the service must use current permission state or an appropriate token/session invalidation mechanism. Avoid relying solely on SCIM synchronization—which may run asynchronously—for Mover correctness.

### 5.3. Leaver: Closing Both Entry Paths and Residual Access

When a user leaves the company, simply setting status to inactive in the IdP is not enough to prove all access is blocked:

- **Sign-in/sessions:** reject new sign-ins, terminate IdP sessions and application sessions, and revoke refresh tokens/relevant authorizations.
- **Target accounts:** disable/remove permissions via SCIM/API, and check non-integrated applications and local accounts.
- **Other credentials:** revoke or rotate API keys, SSH keys, PATs, secrets, certificates, or tokens still held by the user; transfer ownership of valid automations through proper process.
- **Indirect permissions:** remove groups, roles, direct shares, delegations, code repository access, cloud accounts, and no-longer-authorized break-glass access.
- **Confirmation and reconciliation:** verify outcomes per system, alert on failed deprovisioning, and track until resolved.

**Accounts and data do not necessarily have to be deleted immediately:** audit history, business records, document ownership, and retention requirements may need to be preserved. Clearly distinguish **blocking access**, **revoking permissions**, **transferring ownership**, and **deleting data** according to organizational policy.

## 6. Per-Request Access Decision and Enforcement

Suppose an application has an endpoint for reading invoices:

~~~http
GET /api/invoices/inv-2048
Authorization: Bearer <access-token>
~~~

The backend executes a sequence of checks:

1. Validate that the token is valid for **this API** (issuer, audience, expiration, and relevant constraints).
2. Identify the subject ID; look up current identity state when required by risk or architecture.
3. Load invoice attributes from a trusted source, including tenant, sensitivity level, and relationship to the caller. **Do not trust a tenant_id or resource owner arbitrarily declared by the client.**
4. Check the invoice.read action, RBAC/ABAC policy, and session/device conditions. Record the policy decision.
5. Return data only when permitted; otherwise, return an appropriate error code without leaking sensitive resource details.

Example decision table:

| Scenario | Authentication | Permissions/Context | Outcome |
|---|---|---|---|
| An active, strong MFA, finance_analyst, matching tenant, compliant device | Valid | Meets invoice.read requirements | **Allow** |
| An signed in validly, but invoice belongs to another tenant | Valid | Wrong resource scope | **Deny** |
| Binh just moved out of Support, old token still has Support claim | Token not yet expired | Current permission state no longer includes Support | **Deny** when policy uses current state |
| Administrator requests large data export, session lacks required auth level | Valid | Missing assurance for sensitive action | **Step-up** or **Deny**, per policy |
| Leaver user still sends request with an unexpired token | May be valid by signature | Identity is disabled | **Deny** if status/revocation evaluation is fast enough |

**"Continuous verification"** is the ability to re-evaluate when requests, risks, or permissions change; it does not necessarily require prompting the user for MFA on every API call. It can use appropriately short sessions, revocation events, risk-based step-up authentication, bounded-lifetime policy caches, and re-checks on sensitive operations. Design must also cover when the attribute source/PDP is unavailable: define which actions must **fail closed** and which may use tightly bounded cached decisions; strictly avoid "if PDP errors, default allow."

### Preventing Object-Level Authorization Flaws

Two APIs for the same user role can still require different decisions:

- GET /invoices/inv-2048: permission to read a specific invoice.
- POST /invoices/inv-2048/approve: permission to approve a specific invoice, potentially requiring an approver different from the creator.

Therefore, permissions must be enforced at the **actual action and resource** level to prevent broken object-level authorization (BOLA/IDOR), rather than only checking "has finance role" at the API gateway.

## 7. Machine Identities, Service Accounts, and Non-Human Permissions

Zero Trust applies to **workloads, service accounts, CI/CD pipelines, background jobs, and API clients** just as it does to human users, though the identity evidence differs. Service A calling Service B does not become trustworthy simply because they share the same VPC or Kubernetes cluster.

Each workload should have:

- **Dedicated identity and clear owner:** name, purpose, environment, accountable system/team, review date; avoid using shared human accounts for automation.
- **Appropriate authentication:** prefer workload identity/federation, short-lived tokens, or managed mTLS/certificates; scope and rotate static secrets if they cannot yet be eliminated.
- **Narrow permissions:** only the necessary set of APIs, audiences, scopes, resources, and environments; separate staging from production and restrict write permissions.
- **Independent lifecycle:** automatically disable/revoke when the service is decommissioned, the project closes, or the owner changes; check residual permissions of bots and integrations.
- **Observability:** log service principal, workload source, permissions used, and signs of abuse; alert on stale keys or unused permissions.

Example: a reconciliation job only needs to read invoices for a designated tenant. If the job holds a system-wide admin key stored in an environment variable with no expiration, Zero Trust is not being enforced even if all employees use MFA.

### When Is an "Internal Network" Still Useful?

Network segmentation, service meshes, and mTLS reduce the attack surface and support workload authentication, but **do not replace** business-layer authorization policies. Combine both to limit an attacker's path if an identity or workload is compromised.

## 8. Auditing and Signals for Detecting Gaps

Logs must make it possible to reconstruct **who or which service**, **requested what action**, **on which resource**, **based on which policy**, **at what time**, and **with what outcome**, while minimizing the recording of personal data/secrets.

Important event categories:

| Category | Events to Record |
|---|---|
| Lifecycle | Joiner/Mover/Leaver; request source; approver; effective date; status updates |
| Provisioning | User create/modify/disable; group add/remove; target app confirmation; errors and retries |
| AuthN/Sessions | MFA, anomalous logins, account lockouts, session/token issuance and revocation as appropriate |
| Authorization | Allow/deny/step-up decisions for sensitive actions; policy ID/version, sufficient reason for investigation |
| Privileged Access | Elevation/JIT, approvals, expiration deadlines, unused permissions |
| Workload Identity | Credential creation/rotation, spoofing or anomalous use, owner changes, integration revocation |

**Illustrative** audit event structure:

~~~json
{
  "timestamp": "2026-11-23T07:15:00Z",
  "event_type": "access_decision",
  "subject_id": "usr-271",
  "resource_type": "invoice",
  "resource_id": "inv-2048",
  "action": "invoice.read",
  "decision": "deny",
  "reason_code": "TENANT_SCOPE_MISMATCH",
  "policy_id": "finance.invoice.read",
  "policy_version": "v12",
  "correlation_id": "req-8e91"
}
~~~

Do not log access tokens, passwords, secrets, or full sensitive documents/records. Protect log integrity, restrict who can read logs, synchronize clocks, and enforce an appropriate retention period.

Metrics to track according to the organization's SLAs/risk:

- **Actual revocation latency:** from a Leaver/Mover event until access is blocked across critical systems; measure p95/p99 as well as SLA breaches.
- **Entitlement drift:** discrepancy between desired entitlements and actual entitlements; orphaned accounts, non-standard direct permissions, ownerless groups.
- **Coverage:** percentage of applications integrated with SSO/provisioning, percentage of sensitive permissions enforced at the API/resource level, percentage of service accounts with an owner.
- **Review quality:** number of permissions revoked through access reviews, overdue exceptions, privileged access without an end date.
- **Detection capability:** count of denies due to stale permissions, post-offboarding access attempts, credential use after revocation, and unresolved synchronization failures.

Do not measure success solely by "100% of employees have SSO." Goals must tie to **effective permissions**, access-blocking latency, and the ability to prove the system is enforcing policy correctly.

## 9. Common Pitfalls and Mitigations

| Pitfall | Consequence | Appropriate Control |
|---|---|---|
| "On VPN or SSO means trusted" | Lateral movement and over-scoped access when an account is compromised | PEP/PDP checks action, resource, context; network segmentation |
| Checking only roles inside a JWT | Permissions persist after Mover/Leaver until token expiration | Shorten token lifetimes, update/revoke sessions, check current permissions at sensitive points |
| Adding new permissions upon department transfer | Accumulation of old rights, separation-of-duties conflicts | Reconcile desired–actual, revoke old roles, time-bound access and access reviews |
| Letting client-supplied tenant determine scope | BOLA/IDOR and cross-tenant data exposure | Fetch resource attributes from trusted backend, perform object-level checks |
| SCIM errors out but workflow marks complete | Account remains active in the target application | Controlled retries, confirmation tracking, alerts, and periodic reconciliation |
| Sharing one admin API key across multiple jobs | No accountability, hard to revoke, large exposure scope | Dedicated workload identities, narrow privileges, short-lived credentials |
| Allowing access when PDP does not respond | Loss of enforcement layer during outages | Design fail closed for sensitive tasks, bounded decision caching |
| Writing tokens to logs for debugging | Credential leakage in logging systems | Redact, use subject ID/correlation ID, restrict log read permissions |

## 10. Step-by-Step Implementation Guidance

1. **Inventory identities and decision points:** employees, external guests, service principals, applications, APIs, sensitive resources, locations with local accounts and long-lived secrets.
2. **Standardize identity sources:** establish authoritative systems for employment/contract status, roles, and tenants; use stable IDs and clear owners.
3. **Define business-aligned permissions:** catalog actions/resources, baseline roles, ABAC attributes, deny-by-default policies, and separation-of-duties rules.
4. **Automate JML:** integrate IdP/SSO/SCIM or APIs, approval workflows, and reconciliation; handle failures and emergency revocation via appropriate blocking paths.
5. **Embed permission checks into the request path:** PEPs at gateways/services, PDP/policy modules, tenant and object-level checks, step-up for risky operations.
6. **Protect sessions and workloads:** configure token lifetimes, revocation, credential rotation, dedicated machine identities, and logging.
7. **Test and measure:** simulate role transfers, departures, stale tokens, non-compliant devices, cross-tenant access, and sync failures; monitor revocation latency and entitlement drift.

### Design Review Checklist

- [ ] A trusted authoritative source exists for active/inactive status and identity ownership.
- [ ] Permissions are evaluated over **subject + action + resource + context**, with default deny.
- [ ] Backend checks tenant and permissions at the object level, never trusting arbitrary client attributes.
- [ ] Joiner grants least privilege; Mover removes old rights; Leaver blocks both sessions and target accounts.
- [ ] Mitigations exist for stale token/claim risk when status or roles change.
- [ ] SCIM/provisioning includes outcome confirmation, retries, alerting, and reconciliation.
- [ ] Workloads/service accounts have owners, narrow permissions, and lifecycle-managed credentials.
- [ ] Audits sufficiently correlate events and decisions without storing sensitive credentials.
- [ ] Tests cover deny/fail-closed behavior, cross-tenant access, and loss of connectivity to policy components.

## 11. Scenario Exercise

**Context:** A company uses an IdP and SSO to sign in to CRM, accounting, and a data warehouse. Employee Chi transfers from Sales to Finance at 09:00. SCIM updates accounting permissions at 09:02, but CRM synchronization lags until 10:00. A CRM access token was issued at 08:55 and expires at 10:55. At 09:30, Chi can still query the old customer list on the CRM API.

**Questions:**

1. Why did SSO and SCIM fail to protect the request at 09:30?
2. How must this be fixed at the lifecycle layer and the request-handling layer?
3. Which events should be logged to prove Sales permissions were fully revoked?

**Suggested Answers:**

1. Old permissions and the token were still valid in the target application; SSO only authenticates, while SCIM is a synchronization flow with latency. The API may be relying on old claims or an un-updated account.
2. Update target permissions with confirmation and an immediate access-blocking mechanism when roles change; depending on architecture, revoke sessions/refresh tokens, shorten token lifetime, or check current permissions at the API. Enforce per-resource and per-tenant checks under the new policy; investigate SCIM errors/delays and set SLAs for the revocation path.
3. Log the Mover event, effective time, desired/actual roles, revocation command and confirmation at CRM, session/token status, deny/allow decisions after 09:00, and test results for old permissions.

**Extension:** If Chi previously created a personal API key for an integration, how must the Mover/Leaver process find and handle that key without disrupting a legitimate workflow? Distinguish between revoking personal keys and migrating the workflow to a team-owned workload identity.

## 12. Glossary and Further Reading

| Term | Key Takeaway |
|---|---|
| **Zero Trust Architecture (ZTA)** | Architecture making decisions based on policy and signals, without implicit trust by network location |
| **IdP / Directory** | System managing identities, login credentials, groups, and attributes |
| **SSO / OIDC / SAML** | Federated sign-in mechanisms; do not replace resource permission checks |
| **OAuth 2.0 access token** | Credential issued for API access within appropriate limits; must be validated and authorized |
| **SCIM** | Standard supporting provisioning/deprovisioning and user/group synchronization |
| **RBAC / ABAC** | Role-based / attribute-based access control |
| **PEP / PDP / PA** | Enforcement / decision / access-path administration components in a policy architecture |
| **JML** | Joiner, Mover, Leaver: lifecycle tied to the subject's relationship and role |
| **Residual access** | Permissions or sessions remaining usable despite no longer having valid need/authorization |

References for deeper study: **NIST SP 800-207 (Zero Trust Architecture)**; **NIST SP 800-63 (Digital Identity Guidelines)**; **RFC 7643/7644 (SCIM)**; the **OpenID Connect Core** and **OAuth 2.0** specifications; and **OWASP API Security** guidance on object-level authorization flaws.

**Key takeaway:** Zero Trust turns identity into part of a *conditional and mutable access decision*. A sound IAM design must simultaneously ensure knowing who the subject is, what the subject is currently allowed to do, how to revoke promptly when roles change, and audit evidence of enforcement outcomes.
