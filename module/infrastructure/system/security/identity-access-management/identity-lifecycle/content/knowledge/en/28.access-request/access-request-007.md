# Access Request Risk in IAM: Assessing Risk Before Approval and Provisioning

**Access request risk** is the level of risk introduced if **a specific request to grant, expand, extend, or activate access** is approved within a given context. To evaluate it accurately, an organization must examine **who is requesting, for whom, which permission, on which resource, when, for what purpose, for how long, and how the system will actually provision the access**. Risk does not stem solely from the number of roles requested: a single permission such as IAM administration or reading all vault secrets can be far riskier than many constrained read permissions.

This **"Request Risk"** lesson belongs to the **Access request** chapter of module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE**. The module covers identity lifecycle management across **Joiner–Mover–Leaver (JML)**—from verification, account creation, access provisioning, and review to revocation upon role changes or departure. Risk assessment in access requests must coordinate with **HRIS/IGA, IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and the goal of reducing **residual access**.

**Opening Scenario:** An employee who recently transferred from Sales to Finance requests **Payment Approver** in production for 90 days to "support reconciliation." The employee has MFA and an ACTIVE account, yet still retains payment-creation rights from their former team. If the system only checks "user is signed in" and auto-approves, it can create a **Separation of Duties (SoD)** conflict, excessive privilege duration, and financial exposure. A risk-aware access request workflow must detect these conditions **before granting**, route to the appropriate approvers, and verify that access only takes effect per the final decision.

## 1. What Is Request Risk, and What Is It Not?

**Request risk** concerns the **proposed access-change action**. It differs from closely related concepts:

| Concept | Question | Example |
| --- | --- | --- |
| **Request risk** | If this access is granted with this scope and duration, how does impact/risk increase? | Adding `approve payment` in production for 90 days. |
| **Identity risk** | Are there signals that the subject or credentials are compromised? | Anomalous login session, account under investigation. |
| **Entitlement risk** | How powerful or abusable is a given permission? | Global admin is riskier than read-only tenant-scoped. |
| **Resource/data risk** | What sensitivity and potential fallout does the resource carry? | Signing keys, customer data, payment systems. |
| **Session/transaction risk** | Is the context of the current auth or transaction trustworthy? | Unmanaged device, missing step-up for sensitive actions. |
| **Residual access risk** | After the request ends or HR status changes, does access linger? | Old tokens, local ACLs, unrevoked SaaS roles. |

These factors interact, yet **a low identity risk score cannot auto-authorize any entitlement**. A completely legitimate employee can still request overly broad access or violate SoD.

### Risk Decisions Do Not Replace Authorization Decisions

The request workflow typically decides **whether new access should be provisioned**. Runtime authorization at the application/API decides **whether a specific access attempt executes**. An approved ticket does not automatically grant access across all systems; conversely, a successfully provisioned entitlement does not allow an API to skip checking roles, tenants, owners, actions, time windows, or JML state.

**Principle:** risk assessment supports **granting decisions and compensating controls**, whereas enforcement at the **PEP/Resource Server** must still validate policy whenever access is used.

## 2. Components of an Access Request

A request should be a structured object, not an email reading "make me admin please."

| Field | Content | Why It Affects Risk |
| --- | --- | --- |
| **requestId** | Unique identifier preventing duplicate processing. | Links approvals, provisioning, and audits. |
| **requester** | Person/application submitting the request. | May differ from recipient; prevents self-approval or spoofing. |
| **beneficiary / subject** | Subject receiving access: user, contractor, workload. | Checks identity, owner, relationship, and JML state. |
| **target / resource** | App, tenant, project, resource group, secret path. | Blast radius of data/impact if abused. |
| **entitlement / action** | Role, scope, group, ACL, permission, JIT activation. | Privilege power and escalation potential. |
| **environment** | Production, staging, sandbox, region/tenant. | Production carries distinct impact and control needs. |
| **business purpose** | Specific task, project, change ticket. | Determines necessary access and approval source. |
| **validFrom / validUntil** | Effective start and expiration timestamps. | Limits lingering access; requires duration calculation. |
| **context / assurance** | MFA/step-up, device, network, break-glass. | Establishes assurance prerequisites before activation. |
| **current access / conflicts** | Existing rights, SoD, delegated grants. | Risk from **permission combinations**, not only new items. |
| **approval route** | Owner, manager, security, data owner, SoD controller. | Who holds authority to accept or reject the risk? |
| **provisioning target** | SCIM connector, cloud IAM, PAM, SaaS local role. | Can it be accurately provisioned, revoked, and read back? |
| **evidence / lifecycle** | Policy version, timestamps, reviews, revocation status. | Proves access was granted and removed per decision. |

### Structured Request Example

~~~yaml
requestId: ar-2026-0107
requestType: TEMPORARY_GRANT
requesterRef: person-842
beneficiary:
  type: WORKFORCE_USER
  subjectId: person-4821
  workforceStatus: ACTIVE
target:
  application: finance-platform
  environment: production
  tenantId: tenant-vn
entitlement:
  action: invoice.approve
  resourceScope: invoices-under-50m
  role: FINANCE_APPROVER
businessPurpose: Support approved reconciliation cycle
validFrom: "2026-11-24T01:00:00Z"
validUntil: "2026-11-25T01:00:00Z"
approvalRefs:
  businessChange: change-410
  dataOwner: pending
requestRisk:
  status: NOT_YET_ASSESSED
~~~

This example uses **synthetic data**, not a specific IAM vendor schema. `workforceStatus` in the ticket is merely a snapshot; prior to approval/provisioning, the system must **reconcile against live HRIS/IGA**. Approval privileges remain subject to SoD and runtime policy.

## 3. Risk Assessment Flow in Access Requests

~~~mermaid
flowchart TD
    R["User / Sponsor / Workload owner<br/>Submit access request"] --> C["Normalize: subject, action, resource, purpose, TTL"]
    C --> V["Verify identity, JML state, source, and mandatory data"]
    V --> P["Resolve existing access, entitlement catalog, SoD, and policy"]
    P --> S["Assess risk by scope, sensitivity, context, and exposure"]
    S --> H{"Hard policy violation / missing mandatory criteria?"}
    H -->|Yes| B["BLOCK / DENY / REMEDIATE"]
    H -->|No| A{"Risk-based approval route"}
    A -->|Low risk, permitted by policy| AP["Controlled rule-based approval"]
    A -->|Needs owner/SoD/security| M["Business + Data Owner + Security Review"]
    AP --> G["Minimal grant / JIT / PAM / SCIM"]
    M -->|Approved with conditions| G
    M -->|Reject| B
    G --> Q["Readback + effective access at PEP"]
    Q --> L["Monitor, expire, revoke, and JML audit"]
~~~

**Order matters:** evaluate **hard prohibitions/constraints** before computing composite scores so a moderate score never "offsets" unacceptable violations like **prohibited SoD, Leaver subject, wrong tenant, or legally barred access**.

## 4. IAM Context: How Joiner–Mover–Leaver Shifts Risk

| State | What to Check Before Granting | Risk Example |
| --- | --- | --- |
| **Pre-Joiner** | Proofing, approved start date, inactive account. | Provisioning production before effective date. |
| **Joiner ACTIVE** | Baseline roles, identity assurance, approvals, right tenant. | Overly broad defaults or duplicate accounts. |
| **Mover** | New desired roles, old permissions, SoD, overlap window. | Granting Finance Approver before removing payment creation. |
| **Leaver** | HR `effectiveAt`, disable, revoke, app-local sessions. | Late-approved old ticket resurrecting access. |
| **Suspended** | Reason, processing restrictions, suspension validity. | User under investigation requesting new tokens/roles. |
| **Rehire** | Stable identity mapping, new onboarding, no auto-restore of old entitlements. | Email/subject remap linking wrong privileged account. |
| **Contractor expiry** | Sponsor, contract, expiration date, partner tenant. | Partner access lasting past contract end. |
| **Service identity owner change** | Active workload, new owner, old secrets/trusts. | Unowned service account or departed staff retaining control. |

### Mandatory State Gates

Across **submission, risk assessment, approval, provisioning, and activation**, systems need risk-proportional live status checks. A ticket opened while a user was ACTIVE **is no longer eligible** if the user becomes a Leaver before provisioning.

**Never decide solely on message arrival order.** Use authoritative HRIS/contract registries, stable subject IDs, event revisions, `effectiveAt`, and idempotent handling so stale Mover events or late approvals never re-grant revoked access.

## 5. Factors That Increase or Decrease Request Risk

An assessment framework can group factors by **impact, likelihood/exposure, and control effectiveness**. This is a classification method, not a literal statistical probability model.

| Factor Group | Risk-Increasing Signals | Potential Risk-Reducing Controls |
| --- | --- | --- |
| **Entitlement power** | Global admin, `grantRole`, impersonate, delete, bulk export. | Narrow access, single action/resource, no self-escalation. |
| **Data sensitivity** | PII, financials, secrets, signing keys, production credentials. | Resource scoping, data masking, allowlists, data owner approval. |
| **Blast radius** | Wildcards across tenants, projects, accounts. | Restrict tenant, folder, namespace, environment. |
| **Duration** | Standing access without expiry, endless renewals. | JIT/short TTL, auto-expiry, and revocation verification. |
| **Subject lifecycle** | Pre-hire, suspended, Leaver, contractor nearing end. | Enforce via HRIS, effective dates, and entitlement eligibility. |
| **Existing access/SoD** | Create + approve combinations, indirect access via groups/ACLs. | Remove conflicting rights pre-grant, dual control. |
| **Request behavior** | Unusual hours, volume, velocity, or scope. | Verify purpose/sponsor, step-up, and security review. |
| **Authentication assurance** | Missing MFA/reauthentication for privileged actions. | Phishing-resistant auth/step-up per policy. |
| **Endpoint/device context** | Unmanaged device, weak or unknown posture signals. | Trusted device/network, session limits, context checks. |
| **Provisioning/revocation capability** | SaaS lacks revocation API, lingering local sessions. | Tighter TTLs, compensating controls, owner-backed readback. |
| **Principal type** | API client with long-lived secret, unowned service account. | Managed/workload identity, credential rotation, narrow audience. |
| **Approval assurance** | Non-owner approver, self-approval. | Approval SoD, rightful data owner/security reviewer. |

**Missing data must never reduce risk.** When resource classification, subject mapping, SoD, or target revocability is unknown, mark **UNKNOWN/REQUIRES_REVIEW** and apply a safe policy fallback—never default to `LOW`.

## 6. Four Commonly Confused Risk Types

### 6.1 Inherent Risk

**Inherent risk** is the request's risk **prior to applying mitigating controls** under a defined framework. For example, production-wide `read secrets` carries massive inherent impact even if the requester authenticated with MFA.

### 6.2 Residual Risk

**Residual risk** is the remaining risk **after verifying** effective controls such as resource limits, JIT, independent approval, MFA step-up, and revocation. If the target lacks session revocation or PEP evidence, residual risk has not dropped merely because a ticket says "TTL=1 hour."

### 6.3 Incremental Risk

**Incremental risk** is the added risk relative to existing permissions, especially from **permission combinations**. Examples:

- A user holding **PaymentCreator** requests **PaymentApprover**, creating an SoD conflict even though each role alone is valid.
- A user allowed to edit CI/CD pipelines requests production secret reads, enabling code substitution or workload takeover.
- A workload holding `assumeRole` requests trust-policy editing, creating an escalation path.

Incremental risk cannot be computed by counting permission names; evaluate **action chains, inheritance, and effective access**.

### 6.4 Risk Acceptance

**Risk acceptance** is an authorized decision accepting residual risk **within a defined scope and duration**, with clear evidence and accountability. It is **not a bypass for absolute policy prohibitions**, not permanent approval, and does not replace monitoring/revocation.

A request denied by hard policy does not become valid just because a manager clicks "Accept Risk"; an authorized exception workflow explicitly permitted by organizational policy is required.

## 7. Hard Prohibitions and Pre-Scoring Gates

A composite risk score helps prioritize queues. However, a "low risk score" must never offset a **mandatory violation**.

| Check Condition | Example Request | Policy-Driven Outcome |
| --- | --- | --- |
| **Invalid subject** | Leaver account requests admin role. | `BLOCK` pre-provisioning, inspect stale events/tickets. |
| **Insufficient identity proofing** | Unverified partner requests production access. | `PENDING` verification or `DENY` per risk/policy. |
| **Missing sponsor/owner** | Service principal requests wildcard without owning team. | `BLOCK` and require owner registration. |
| **Disallowed SoD violation** | `PaymentCreator` requests `PaymentApprover` in same flow. | `DENY` or resolve conflict first; exceptions only if policy permits. |
| **Wrong tenant/trust boundary** | Tenant A employee requests Tenant B access without contract. | `DENY` or route to authorized partner workflow. |
| **Data-policy-prohibited access** | Exporting `RESTRICTED` data to an unauthorized destination. | `DENY`; never let risk scores "offset." |
| **Access exceeding approver's authority** | Team lead self-approves global admin. | Do not complete; route to proper authority. |
| **Invalid timing** | Grant before Joiner effective date or after contractor end. | Adjust/reject; never grant before eligibility. |
| **Unverifiable mandatory revocation** | High privilege on SaaS lacking revocation and approved mitigations. | `BLOCK` or escalated risk review. |

**`BLOCK` does not always mean permanently closing the ticket.** When data or assurance is missing, the system may ask for details, step-up, or narrower scope. Still, **never temporarily grant policy-violating privileges just to unblock later**.

## 8. Designing Risk Scales: Transparent Without "False Precision"

Organizations may use **qualitative LOW/MEDIUM/HIGH/CRITICAL** bands or scoring to standardize approval routing. All figures below are **illustrative models requiring calibration**, not mandatory standards or literal loss probabilities.

### 8.1 Factor Scores

| Factor | 1 Point | 3 Points | 5 Points |
| --- | --- | --- | --- |
| **Action power** | Read low-sensitivity data. | Edit/approve within narrow scope. | IAM admin, secrets, mass export, or money movement. |
| **Resource impact** | Sandbox, public data. | Internal, important tenant/project. | Critical production, PII/secrets/financial controls. |
| **Scope/reach** | Single resource or narrow project. | Single tenant/service. | Multi-tenant, wildcard, cross-account. |
| **Duration/exposure** | Short temporary with auto-expiry. | Few days with clear task. | Standing, non-expiring, or continuously renewed. |
| **Existing access interactions** | No SoD/privilege chain. | Related permissions needing review. | Can escalate/impersonate; unresolved conflicts. |
| **Operational uncertainty** | Attributes, owner, target, and revocation all verified. | Minor monitoring limits with mitigations. | Unclear mapping/revocation/telemetry; unverifiable post-grant. |

Intermediate 1–3–5 values can be defined per policy; the table sketches tiers. Signals like **security incidents**, **identity risk**, or **SoD hard denials** warrant **dedicated priority gates/rules** rather than simply being summed into a score.

### 8.2 Illustrative Scoring Example (Instructional)

Suppose a request seeks production Finance read-only access, narrow tenant, 24 hours, zero SoD conflict, yet lacks proof of immediate revocability:

~~~text
Action power                = 1
Resource impact             = 5
Scope                       = 1
Duration                    = 1
Existing access interaction = 1
Operational uncertainty     = 5
Illustrative total          = 14 / 30
~~~

Suppose the organization defines:

| Illustrative Total | Routing Label | Next Step |
| --- | --- | --- |
| 6–10 | `LOW` | Policy checks and minimal approval if eligible. |
| 11–16 | `MEDIUM` | Business/resource owner approval, narrow scope if possible. |
| 17–23 | `HIGH` | Owner and security/SoD review, compensating controls. |
| 24–30 | `CRITICAL` | Special workflow, evaluate alternatives, or `DENY`. |

At 14 points, the illustrative request routes as **MEDIUM**, yet **is not automatically safe to grant**. Inability to revoke can act as a **hard blocker** if data policy mandates immediate revocation. A `HIGH`/`CRITICAL` score on a single critical factor (e.g., signing keys) can also force escalation despite a low total.

### Limitations of Summing Scores

- A 1–5 scale is **ordinal**; adding numbers does not yield an objective loss probability.
- Factors correlate: global admin already implies wide scope and high impact; summing may double-count.
- Scores can be gamed if requesters self-declare classification or duration.
- Rare high-consequence privileges must not be "averaged down" by benign factors.
- Scores never replace **accountable risk owner approval**, security reviews, or policy enforcement.

**Operational recommendation:** store **component factors, hard-gate outcomes, rationale, data confidence, and model version** alongside the risk label so reviewers can explain decisions.

## 9. Inherent Risk, Controls, and Residual Risk Across the Workflow

Before granting, evaluate the **baseline** proposal and scope-reduction options:

| Option | Inherent Exposure | Applicable Controls | Residual Concern |
| --- | --- | --- | --- |
| Standing global admin | Very high, affects many resources. | Replace with narrow JIT role, approval, PAM, step-up. | Must verify JIT expiry and zero lingering admin tokens/sessions. |
| Export all customers | Large data exposure risk. | Export only an approved subset, masking, audit, short window. | Post-export files still require data-policy governance. |
| Read production secrets | Workload compromise if secret leaks. | Switch to workload federation, path-scoped reads, block downloads. | Must assess privileges over secret-dependent systems. |
| Approve payments | Financial and fraud risk. | SoD, value limits, maker–checker, step-up. | Must prevent self-approval and commit-time races. |
| Data analyst read | Resource scope may be wide. | Tenant/classification ABAC, views restricted to needed data. | Alternate APIs or batch exports might bypass controls. |

### Do Not Reduce Risk Only on Paper

If a ticket states **"JIT 1 hour"** yet SCIM grants a non-expiring local role with no revocation automation, effective duration is **standing**. Post-control risk drops only if:

1. That control is designed and approved.
2. The connector/target genuinely supports enforcing it.
3. An explicit **revocation/expiry** mechanism exists.
4. **Readback or effective access tests** verify it.
5. Control failure triggers alerts, owners, and remediation.

**Assess residual risk based on proven controls**, not wishlists written in tickets.

## 10. Approval Matrix: Who Decides Request Risk?

Strong routing depends on **access type, data, context, and conflicts**, not merely org charts or score thresholds.

| Request Type | Participants | Minimum Conditions/Controls |
| --- | --- | --- |
| **Policy-approved role baseline** | Rule-based IGA workflow and entitlement owner. | Valid Joiner, exact milestone, zero SoD; automated audit. |
| **Project-scoped internal read-only** | Manager + application/data owner per policy. | Project membership, tenant scope, expiry, and readback. |
| **Sensitive data or broad export** | Data owner, business risk owner, and security/privacy if needed. | Clear purpose, minimal scope, masking, audit, storage/export limits. |
| **Payment approval** | Business process owner, SoD controller; security if high risk. | Maker–checker, limits, step-up, and transaction authorization. |
| **Privileged production access** | System owner, security/PAM owner; dual control if required. | JIT, TTL, strong auth, session monitoring, and revocation. |
| **Global IAM / signing key access** | Highest policy-designated authority, independent oversight. | Evaluate alternatives, strict limits, and post-use verification. |
| **Partner/contractor access** | Sponsor, data owner, IAM/third-party risk owner. | Contract scope, tenant, expiration date, trust, and deprovisioning. |
| **Service/workload credentials** | Workload owner, platform/security per scope. | Dedicated principal, audience/scope, secret rotation, or workload identity. |

### Separating Responsibilities to Prevent Self-Approval

- **Requester** states need and context; never self-declares all risks accepted.
- **Beneficiary** receives access; a manager may submit on their behalf.
- **Manager/sponsor** confirms business need; does not independently decide data classification or high-risk security privileges without authority.
- **Data/application owner** confirms resource/data scope and usage rules.
- **Security/SoD reviewer** vets technical risks, conflicts, and controls.
- **Provisioner** executes approved decisions without expanding entitlements.
- **Verifier/auditor** validates effectiveness and evidence with risk-appropriate independence.

**Note:** not every request requires six signatures. Routes should be strong yet automated for **low-risk, standardized requests with complete data**, backed by strict policies and audits.

## 11. Decisions: ALLOW, REDUCE, STEP_UP, REVIEW, DENY

Risk assessment adds value when producing **concrete actions**, not just red/amber/green tags:

| Decision | Meaning | Example |
| --- | --- | --- |
| **APPROVE** | Request qualifies and holds proper approvals. | Job-based baseline role after verified Joiner. |
| **REDUCE_SCOPE** | Narrow action/resource/tenant before approval. | Replace global read with single-project read. |
| **TIME_BOUND** | Cap TTL and auto-revoke, preferring JIT. | Admin active only during the change window. |
| **STEP_UP** | Require stronger authentication/assurance. | PAM activation of production rights needs phishing-resistant MFA. |
| **REQUIRE_REVIEW** | Route to business/data/security/SoD owner. | Sensitive data export or unclear owner. |
| **REQUEST_INFO** | Missing business reason, classification, or target mapping. | Reject "need full access" tickets lacking justification. |
| **DENY/BLOCK** | Disallowed due to invalid state or unacceptable risk. | Leaver, insufficient trust, banned SoD, wrong tenant. |
| **EXCEPTION_FLOW** | Policy-permitted special procedure. | Emergency access logged, approved, and expiring. |

### Requests Can Change After Review

If the data owner approves only **read-only Tenant A for 24 hours** instead of **read/write all tenants for 90 days**, generate a **version/snapshot of the approved entitlement**. The connector must receive only the **approved scope**, never the original unedited form content.

**Any material change** to beneficiary, entitlement, tenant, duration, or purpose post-approval must **re-evaluate risk and approval routing**—never reuse prior signatures for altered requests.

## 12. Break-Glass and Emergency Access

During active incidents, access may be required outside normal cycles. **Break-glass does not mean "disable all checks,"** but rather a workflow with emergency-adapted controls:

1. Identify the emergency, incident/change ID, and rationale.
2. Verify requester/beneficiary identity via policy-approved methods; use independent emergency access if the primary IdP is down.
3. Limit access to what is needed for service recovery and the shortest reasonable duration.
4. Record **actor, target, `startAt`, `expectedEnd`, actions**, and sessions where possible.
5. Enforce dual control or post-incident approval if emergency rules permit skipping pre-approval.
6. Revoke/rotate related credentials post-use and confirm zero residual access.
7. Conduct post-incident review checking for abuse or scope creep.

**Never turn emergency flows into routine shortcuts** for poorly planned requests. Measure break-glass rate and duration, investigating repeated usage lacking valid incidents.

## 13. Risk in Renewals, Elevations, and Bulk Requests

Risk increases not only from new entitlements, but also from changes in **duration, scope, or combinations**:

| Request Pattern | What Must Be Re-Evaluated |
| --- | --- |
| **Renewal** | Still needed? User/contract active? How was it used and does owner remain? |
| **Scope expansion** | Impact of expanding single-project access to tenant-wide? |
| **Privilege escalation** | Reader → Admin role; can it grant/revoke/impersonate? |
| **Delegation** | Can the delegate re-delegate permissions onward? |
| **Bulk request** | Does combining items create SoD/privilege chains or span multiple tenants? |
| **Regrant** | Why is access previously revoked via Mover/Leaver/incident being re-requested? |
| **Emergency activation** | Valid incident, TTL, owner, and logging present? |
| **Break-glass renewal** | Why does emergency access persist beyond the response window? |

### Do Not Evaluate Interacting Entitlements in Isolation

Suppose a single request asks for three permissions: **`pipeline.write`**, **`secret.read`**, and **`deployment.approve`**. Individually each might score `MEDIUM` in some contexts, yet together one subject can alter pipelines, read credentials, and deploy production changes. Risk assessment must inspect **effective access post-grant**, capability chains, and escalation paths.

For bulk requests, apply these principles:

1. Compute **per-entitlement risk** where appropriate.
2. Assess **combined risk** and SoD across the full set, including existing permissions.
3. Never approve an entire batch just because most items are low-risk.
4. Separate and individually handle failing items, or reject the batch per contract.
5. Audit which items received `APPROVE`/`REJECT`/`REDUCE`, not a single status for the whole ticket.

### Renewal Is Not a Default Right

Renewal requests must use **current role, current HR status, business justification, and current risk**. If an employee has Moved, an old Sales manager approval does not justify keeping Sales access. Prevent endless renewal chains that turn JIT into standing privilege.

## 14. Connecting Risk Assessment With IdP, SSO, SCIM, and RBAC/ABAC

Authorization is secure only when the **right identity receives the right access at the right place**.

~~~mermaid
flowchart LR
    HR["HRIS / Sponsor<br/>JML status"] --> IGA["IGA: Access request<br/>Risk + approval"]
    IDP["IdP / SSO / Directory"] --> IGA
    POL["RBAC/ABAC Policy<br/>SoD + entitlement catalog"] --> IGA
    IGA -->|"Approved delta"| CONN["SCIM / API / Cloud IAM / PAM"]
    CONN --> APP["Target account / role"]
    APP --> PEP["App/API PEP<br/>Effective access"]
    IGA -->|"Verification request"| PEP
    PEP --> AUD["Evidence / Audit / SIEM"]
    IGA --> AUD
~~~

### IdP/SSO: Authentication Does Not Grant Access

A user authenticated via MFA over OIDC or SAML may still hold **zero permissions** in a target app. When a request demands high assurance, evaluate **`auth_time`, auth method, and context** per the trust contract. Never treat an SSO login from hours ago as a fresh **step-up**.

### SCIM: Provisioning May Miss Alternate Access Paths

SCIM typically handles Users and Groups on target systems, yet apps may maintain **local roles, ACLs, API keys, or sessions** outside SCIM. Request risk must factor in revocability/verifiability, especially for production or sensitive data.

### RBAC/ABAC: Approved Roles Can Still Be Overly Broad

Roles can carry wildcard permissions while ABAC constrains by tenant, department, classification, and time. Before granting, check:

- Which actual **actions** the role permits, including inherited rights.
- Which **resource scopes** open, and whether cross-tenant access occurs.
- Whether conditions rely on trusted, sufficiently fresh attribute sources.
- Whether direct ACLs, inherited grants, or other groups widen scope.
- Whether **runtime policies** block stale sessions and tokens upon Mover/Leaver.

**A role approved by name does not guarantee least privilege if its definition shifted.** Store the approved **version/entitlement definition** and re-evaluate upon material catalog changes.

## 15. Token, Session, and Residual Access Risks

Granting new access is easier to observe than **revoking**. Risk assessment must examine whether the system can block effective access after expiration.

| Access Path | Commonly Missed Gap | Control to Consider |
| --- | --- | --- |
| **IdP SSO session** | User gains new privilege yet old session lacks step-up. | Reauthentication/step-up and context checks. |
| **SP local session** | Leaver disabled at IdP yet SaaS session cookie remains. | Session revocation, SLO if supported, TTL, and API checks. |
| **OAuth access token** | Self-contained JWT remains unexpired with old scopes/roles. | Short TTL, live-state checks, denylist/introspection per design. |
| **OAuth refresh token** | Client keeps minting new access tokens from old grant. | Revoke grant/refresh tokens when access ends. |
| **Stale SAML assertion** | SP creates session then skips re-checking permissions. | Session policy, account status, and PEP authorization. |
| **Local API key / PAT** | Outside IdP/SCIM inventory. | Inventory, owner, revoke/rotate on Mover/Leaver. |
| **Delegated ACL/share link** | Independent of main group membership. | Direct grant readback, expiry, and resource-level probes. |
| **Workload credential** | Long-lived secret/key potentially known by departed staff. | Workload identity, rotation, owner transfer, and vault checks. |

### "Ticket TTL" Does Not Guarantee Target TTL

Before approving temporary access, determine:

1. Does the connector set a real **`expiresAt`** on the target?
2. If the target lacks native TTL, which automation revokes it?
3. If the revocation job fails, what are the alerts and fallback?
4. Post-revocation, does **readback** prove the role/ACL is gone?
5. How long can old access tokens/sessions remain usable?
6. Are there unmanaged alternate APIs or local accounts?

A 30-minute TTL narrows the **intended window**, yet risk stays high if access lingers for hours via tokens or local sessions. When reporting residual risk, state **revocation capability and verified latency** instead of assuming instant expiration.

## 16. Risk Assessment for Service Accounts, Client Credentials, and Workloads

Machine-to-machine requests require a different model from employees. Never create fake user accounts with shared passwords for cron jobs just to simplify approvals.

### Required Attributes

| Workload Attribute | Risk Question |
| --- | --- |
| **`workloadId` and provenance** | Is the service identity bound to a trusted runtime/cluster/repo? |
| **`ownerTeam` / business owner** | Who is accountable if the service changes, leaks keys, or retires? |
| **environment / namespace** | Could a staging principal impact production? |
| **audience / resource** | Is the token restricted to its target API or multi-purpose? |
| **scope / permission** | Are read/write/admin constrained by data/tenant? |
| **credential model** | Managed identity, federation, mTLS, private key, or long-lived secret? |
| **rotation/revocation** | Can keys be rotated or revoked without unexpected outages? |
| **deployment lifecycle** | When the workload decommissions, do permissions auto-remove with readback? |
| **human control** | Who can assume/impersonate the principal or edit trust policies? |

### Example: Service Account Risk Rising From Combined Access

Service **`invoice-sync`** already holds **`read` invoice API**. It now requests **`vault.secrets.read` across all production** for "easier configuration."

Assessment:

- Which secrets does it **need**? Can **workload identity** directly fetch short-lived credentials?
- Does that vault path hold **other systems' keys**, expanding blast radius beyond `invoice-sync`?
- If credentials leak, which workloads could an attacker mint tokens for?
- Is the principal scoped to the right environment with a confirmed owner?
- Can access narrow to one path with read-only, TTL, and rotation?

The right outcome is usually **`REDUCE_SCOPE` or redesign** prior to approval, never vault-wide access simply because the service is legitimate.

### When the Owner Leaves

When an owner becomes a Leaver, do not blindly delete active business workloads. **Transfer ownership, revoke the departed person's vault/repo/trust access, evaluate secret rotation, inspect scopes, and update risk records.**

## 17. Request Risk Adapts Over Time, Not Only at Submission

A request's risk can shift across states:

- At submission, employee was `ACTIVE`; at provisioning, `LEAVER`.
- At approval, entitlement was read-only; pre-provisioning, an admin changed the role to read/write.
- At risk assessment, staging environment; at grant creation, production target mistakenly picked.
- At approval, no SoD conflict; later the user received a conflicting role.
- At JIT activation, device became non-compliant or account compromise alert fired.
- At renewal, the contractor's contract had already ended.

### Re-Evaluation Checkpoints

| Stage | What to Re-Check |
| --- | --- |
| **Submit** | Identity, purpose, target, entitlement, required fields. |
| **Assessment** | SoD, existing access, resource impact, controls, score/rationale. |
| **Approval** | Unchanged snapshot, rightful approver authority, valid JML state. |
| **Provision** | Approved entitlement digest, `subjectId`/tenant, `effectiveAt`, role version, live policy. |
| **Activation** | MFA/step-up, device/session context, expiry, zero security holds. |
| **Renewal** | Business need, usage, owner, SoD, currently effective access, residual risk. |
| **Expiration/Revoke** | Grant actually removed; tokens/sessions/ACLs gone within SLA. |

For sensitive access, **refuse provisioning** if the approved snapshot mismatches the current request. Re-evaluate and re-approve whenever entitlement, scope, duration, or target changes.

### Time-of-Check to Time-of-Use

If the system checks SoD at 10:00 and provisions at 10:05, another permission could land in between. Use **pre-commit reconciliation**, transactions/locks, or optimistic version checks per architecture so race conditions never grant conflicting access.

## 18. Preventing Approval Hijacking, Request Tampering, and Escalation

The access-request workflow is itself a privileged resource: attackers may attempt to **swap beneficiary, entitlement, target, or approver**.

Threats to prevent:

1. **Self-approval:** requester or beneficiary confirming a privilege disallowed for self-approval.
2. **Approver substitution:** regular user changing `approverId` to a colluding account or bot.
3. **Post-approval tampering:** changing scope from Tenant A to wildcard after approval.
4. **Stale approval replay:** reusing an old approval for a new target/role/version.
5. **Duplicate provisioning:** retries creating two grants or retaining access after cancellation.
6. **Approval race:** Leaver event colliding with approval and provisioning.
7. **Privilege via group nesting:** requesting "report-reader" containing a nested group carrying admin entitlements.
8. **Catalog drift:** approved role's permissions expanding before connector execution.
9. **Requester masquerading:** submitting via a manager's account without verified sponsor authority.
10. **Audit tampering:** provisioner editing/deleting history to hide grants.

### Defensive Patterns

- Server generates request IDs and **immutable approved snapshots** binding beneficiary, target, entitlement, scope, duration, owner, and policy version.
- Approval is an authorized decision **on that exact snapshot**, not just a ticket ID string.
- Backend verifies **approver role** at approval time, never trusting client-sent `approverId`.
- Use **idempotency keys, expected revisions**, and lifecycle checks immediately before provisioning.
- Configure **append-only/protected audit trails**, separation of duties, and alerts for sensitive changes.
- Implement cancellation/rollback/compensating revocation for partial grants or connector failures.

**Approval security is not enforced by hiding the "Approve" button**; approval APIs must enforce subject–action–resource–context authorization and block out-of-scope updates.

## 19. Request State Machine: From Proposal to Revocation

A single **APPROVED** state cannot convey risk and live effective status.

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: Validate request
    SUBMITTED --> RISK_ASSESSMENT: Trusted data ready
    RISK_ASSESSMENT --> NEEDS_INFORMATION: Missing evidence
    NEEDS_INFORMATION --> RISK_ASSESSMENT: Resubmit
    RISK_ASSESSMENT --> DENIED: Hard policy / rejection
    RISK_ASSESSMENT --> AWAITING_APPROVAL: Policy route
    AWAITING_APPROVAL --> DENIED: Reviewer rejects
    AWAITING_APPROVAL --> APPROVED: All required approvals
    APPROVED --> PROVISIONING: Recheck identity and approved snapshot
    PROVISIONING --> ACTIVE: Readback + activation verified
    PROVISIONING --> REMEDIATION: Provisioning partial/failed
    REMEDIATION --> PROVISIONING: Retry after reconciliation
    ACTIVE --> EXPIRING: validUntil approaches
    EXPIRING --> REVOKING: Expiry/no renewal
    ACTIVE --> REVOKING: Leaver/cancel/compromise
    REVOKING --> REVOKED: Verified denial/removed grant
    REVOKING --> REMEDIATION: Target residual access
    DENIED --> [*]
    REVOKED --> [*]
~~~

States may vary by tool; core semantics:

| State | Meaning | Do Not Infer |
| --- | --- | --- |
| **SUBMITTED** | Request meets minimum completeness. | Access granted or low risk. |
| **RISK_ASSESSMENT** | Evaluating policy, identity, impact, and SoD. | Ready to approve. |
| **AWAITING_APPROVAL** | Needs authorized human decision. | All grant prerequisites met. |
| **APPROVED** | Decision recorded for a specific scope/version. | Connector provisioned successfully. |
| **PROVISIONING** | Creating/updating entitlement at target. | Access accurately effective or free of side effects. |
| **ACTIVE** | Target scope verified per policy. | Infinite duration; valid only within window. |
| **REVOKING** | Revocation requested. | Access unusable. |
| **REVOKED** | Mandatory targets verified clear of access. | All out-of-scope apps are clean too. |
| **REMEDIATION** | Discrepancy, partial grant/revoke, or verification gap. | Ticket can close as succeeded. |

For multi-entitlement requests, give each item **its own state**; when one item fails or is denied, include a **rollback/revocation plan** for already-provisioned items to avoid partial risky combinations.

## 20. Java Pseudocode: Assessment With Hard Gates and Approved Snapshots

The Java snippet below is **pseudocode** illustrating **separating policy gates from scoring** and pre-provisioning revalidation. It is not an IAM vendor SDK; interfaces depend on the target platform.

~~~java
// Pseudocode: data must come from trusted sources;
// never trust role, tenant, or workforceStatus in HTTP bodies.
RiskAssessment assessAccessRequest(AccessRequest request) {
    TrustedIdentity beneficiary = identityRegistry
        .resolveByStableId(request.beneficiaryId());
    TrustedTarget target = entitlementCatalog
        .resolve(request.targetId(), request.entitlementId());
    WorkforceState workforce = hrRepository.current(beneficiary.id());
    EffectiveAccess existingAccess = entitlementResolver
        .currentEffectiveAccess(beneficiary, target.environment());
    ApprovedPurpose purpose = businessWorkflow
        .validatePurpose(request.purposeRef(), beneficiary);

    HardGateResult gates = accessPolicy.checkMandatoryConstraints(
        beneficiary,
        workforce,
        target,
        existingAccess,
        request.validity(),
        purpose
    );
    if (!gates.passed()) {
        audit.recordDecision(request.id(), "BLOCKED", gates.safeReasonCodes());
        return RiskAssessment.blocked(gates.safeReasonCodes());
    }

    RiskFactors factors = riskModel.extractVerifiedFactors(
        beneficiary,
        target,
        existingAccess,
        request.validity(),
        purpose
    );
    if (factors.hasUnresolvedRequiredInputs()) {
        return RiskAssessment.needsReview("risk_inputs_unverified");
    }

    // Score only aids classification; policy may force escalation
    // on critical factors or conflicts even when total score is low.
    RiskLabel label = riskModel.classify(factors);
    ApprovalRoute route = approvalPolicy.requiredRoute(
        label, factors, target, request.requestType()
    );

    // Freeze scope for approval to prevent post-approval entitlement swaps.
    ApprovedCandidateSnapshot snapshot = snapshotService.freeze(
        request.id(),
        beneficiary.id(),
        target,
        request.validity(),
        factors,
        purpose
    );
    return RiskAssessment.awaitingApproval(label, route, snapshot.id());
}
~~~

### Provisioning Path Must Re-Check

~~~java
// Pseudocode: provision only the approved decision,
// never modified payloads from the original request.
ProvisionResult provisionApprovedAccess(String requestId) {
    ApprovedSnapshot approved = approvalStore.requireApprovedSnapshot(requestId);

    if (!approvalStore.allRequiredSignaturesValid(approved)
            || approved.isExpired()
            || !approved.matchesCurrentRequestRevision()) {
        throw new AccessRequestRejectedException("approval_invalid_or_stale");
    }

    WorkforceState workforce = hrRepository.current(approved.beneficiaryId());
    EffectiveAccess currentAccess = entitlementResolver
        .currentEffectiveAccess(approved.beneficiaryId(), approved.environment());
    if (!lifecyclePolicy.isEligible(workforce, approved.validity())
            || !sodPolicy.permits(currentAccess, approved.entitlement())
            || !policyVersionGuard.isStillCompatible(approved)) {
        throw new AccessRequestRejectedException("risk_changed_reassess");
    }

    // Requires idempotency and concurrency checks at the implementation layer.
    ProvisionJob job = connector.applyExactlyApprovedScope(
        approved, approved.idempotencyKey()
    );

    // API success is only one step, not proof of accurate permissions.
    VerifiedTargetAccess observed = verifier.readAndProbeTarget(job);
    if (!observed.matchesApprovedScopeAndExpiry(approved)) {
        remediationQueue.open(requestId, observed.safeDifference());
        return ProvisionResult.partial("verification_required");
    }
    audit.recordGrantVerified(requestId, approved.id(), observed.evidenceRef());
    return ProvisionResult.verified();
}
~~~

### Real-World Implementation Boundaries

- **Concurrency:** SoD checks and role changes must not race outside policy.
- **Audit integrity:** log only safe reason codes and references; never log access tokens, secrets, or sensitive financial content.
- **Idempotency:** retries must not double-grant or turn expired approvals into new grants.
- **Target failure:** partial grants require reconciliation or rollback per workflow.
- **Scope verification:** read back exact user/tenant/role rather than verifying via mutable/recyclable emails.
- **Revocation:** needs a dedicated flow through **verified DENY**, not merely setting `EXPIRED` in IGA.

## 21. Risk Rules as Testable Policies

Some rules should be expressed as **testable guardrails**. Illustrative policy model:

~~~yaml
policyId: access-request-risk-v4
hardConstraints:
  requireTrustedIdentity: true
  requireEligibleLifecycleState: true
  denyUnapprovedSodConflicts: true
  denyUnapprovedCrossTenantGrants: true
  denyMissingOwnerForPrivilegedWorkload: true
riskFactorSource:
  subjectState: HRIS
  resourceSensitivity: DATA_CATALOG
  entitlementDefinition: IAM_ENTITLEMENT_CATALOG
  effectiveAccess: TARGET_RECONCILIATION
  verificationCoverage: TARGET_CONNECTOR_CAPABILITY
decisions:
  baselineLowRisk:
    allowedRoute: POLICY_APPROVAL
    requireProvisioningReadback: true
  highRisk:
    requireApprovers: [BUSINESS_OWNER, SECURITY_REVIEWER]
    preferTimeBoundAccess: true
    requireStepUpAtActivation: true
  criticalRisk:
    requireExplicitRiskAcceptance: true
    requireIndependentApproval: true
    failClosedIfRevocationCannotBeVerified: true
whenRequiredDataMissing: NEEDS_REVIEW
~~~

This example is not standard syntax for OPA, XACML, or any IGA vendor. When implementing policy, put **exception scopes, override rules, policy versions**, and risk ownership under change control.

### Unit Tests for Guardrails

| Input | Expected Outcome |
| --- | --- |
| Leaver requests read-only role. | `BLOCK` despite low score. |
| ACTIVE user requests another tenant lacking trust/approval. | `BLOCK` or route to authorized workflow. |
| `PaymentCreator` requests `PaymentApprover`, banned by SoD. | `BLOCK` until conflict resolved. |
| Production admin for 1 hour, valid owner. | Route to privileged/JIT flow; never auto-approve on short TTL. |
| Unowned workload requests full vault read. | `BLOCK`/require owner and narrow scope. |
| Sensitive resource missing classification. | `NEEDS_REVIEW`; never default to `LOW`. |
| Approved permission yet role catalog expands scope. | Reassess/re-approve pre-provisioning. |
| SCIM applied yet local role exceeds approved scope. | Not `VERIFIED`, remediate. |

Every rule needs a corresponding **positive control** proving legitimate access still succeeds. A system denying every request lowers grant counts, not IAM effectiveness.

## 22. Auditing, Metrics, and Risk Detection Signals

An access request should emit an evidence chain from **submission → assessment → approval → provisioning → usage → expiration/revocation**.

| Event | Safe Metadata to Log | Question Answered |
| --- | --- | --- |
| **Submitted** | Request ID, requester, beneficiary ref, target, timestamps, version. | Who requested access for whom? |
| **Assessed** | Risk model version, factors, hard-gate results, unknowns. | Why was the request assigned that risk tier? |
| **Approval** | Approver ref, authority, scope/version, decision, timestamp. | Who held authority to accept the grant? |
| **Provisioning** | Connector, target user ID, entitlement, result, idempotency key. | Which permissions were created where? |
| **Verification** | Target/PEP refs, desired-vs-observed, `verifiedAt`, safe evidence. | Was exact scope granted with zero extras? |
| **Activation** | PAM/JIT activation ref, TTL, step-up assurance, context. | Did the recipient satisfy activation prerequisites? |
| **Usage** | Subject/service, action, resource class, allowed/denied, time. | Was access used beyond purpose or policy? |
| **Expiration/Revoke** | `effectiveAt`, `requestedAt`, `appliedAt`, `verifiedDenyAt`, exceptions. | When did access end across all targets? |

**Never log access/refresh tokens, passwords, private keys, OTPs, session cookies, or secret values** in tickets, risk factors, or audit events. Some risk attributes constitute sensitive HR data requiring minimization, role-based log access, and clear retention.

### Useful KPIs

- **High/Critical request share:** portion of high-risk requests by entitlement/target; do not confuse score shifts from model updates with actual risk spikes.
- **Hard-gate violation count:** requests blocked for lifecycle, SoD, tenant, or missing owner.
- **Unknown-data share:** requests missing evidence on key factors, requiring review.
- **Risk-reduction rate:** share of requests narrowed in scope, converted to JIT, or redesigned post-assessment.
- **Overprivileged grant rate:** actual grants broader than approved snapshots.
- **Approval segregation compliance:** share of approvals complying with authority/SoD.
- **Time to approve by risk tier:** wait times by risk to locate bottlenecks without pressuring high-risk auto-approvals.
- **Provisioning verification coverage:** share of targets/entitlements with readback or PEP evidence.
- **Time-bound expiration compliance:** share of expired rights genuinely revoked within SLA.
- **Post-Leaver residual access:** requests/grants still permitting access post-Leaver.
- **Repeated emergency grants:** signal to improve baselines or catch break-glass abuse.

### Avoid Optimizing the Wrong KPIs

"Faster approvals" does not mean safer if risk rises; "more rejections" does not mean better least privilege if business stalls; "lower average score" may come from changing models or dropping risky targets from scope. Report **policy version, coverage, false-denies, and open findings** alongside metrics.

## 23. Practical Scenario: Mover Requests Payment Approval Privileges

### Context

Employee **Ngan** moves from Sales to Finance. HRIS recorded Mover with `effectiveAt` on Nov 23. IGA plans to remove Sales rights and grant Finance baselines per the new role.

Ngan submits a request:

~~~yaml
requestId: ar-demo-024
requesterRef: ngan-test
beneficiaryRef: ngan-test
requestType: TEMPORARY_GRANT
target: finance-payment-prod
tenant: tenant-vn
requestedRole: PAYMENT_APPROVER
requestedScope: all-invoices
requestedDurationDays: 90
reason: Support period-end reconciliation
~~~

All illustrative values are structured for learning and contain no real identities or permissions.

### Step 1 — Verify Identity and Lifecycle

The risk engine verifies **subject ID from HRIS/IdP**, current `ACTIVE` status, and Mover `effectiveAt` rather than trusting the request body's department. Comparing against source systems, IGA detects Ngan still holds a direct **`PAYMENT_CREATOR`** entitlement from a prior project.

**Outcome:** resolve SoD prior to granting Payment Approver; never rely on scores alone.

### Step 2 — Assess Risk of Original Request

| Factor | Observation |
| --- | --- |
| Action power | Approve payments — sensitive business privilege. |
| Resource impact | Production financial transactions. |
| Scope | All invoices in tenant VN, uncapped value limits. |
| Duration | 90 days, excessive for the stated reconciliation period. |
| Existing access | Holds `PAYMENT_CREATOR`, causing SoD conflict. |
| Uncertainty | Unclear ability to revoke local sessions/approval roles on target. |

**Hard policy gate FAILS due to SoD**; therefore **do not grant**, even if a scoring formula yields `MEDIUM`.

### Step 3 — Propose Risk-Reducing Scope

The business owner refines the need:

- Remove obsolete `PAYMENT_CREATOR`; verify Finance API returns **DENY**.
- Grant **`PAYMENT_APPROVER`** solely for invoices below an approved limit.
- **24-hour** duration, activated via PAM/JIT or supported time-bound workflow.
- Require **step-up** before activation if defined by policy.
- Require approvals from **Finance process owner** and SoD checker, plus security reviewer if required by model/target.
- API must enforce **`requesterId != approverId`** and `PENDING` status at commit time.

### Step 4 — Risk Reassessment and Approval

After removing conflicts and narrowing scope, the risk engine re-scores **using trusted attributes and the new entitlement version**, logging before/after risks and rationale. Unresolved residual items—such as **old token revocability**—must be surfaced to reviewers.

Approval applies solely to **the role, tenant, threshold, and 24 hours frozen in the approved snapshot**. If the requester changes 24 hours back to 90 days post-approval, require fresh assessment and approval.

### Step 5 — Provision With Verification

SCIM/API/PAM connector applies access to the exact target account with request ID/idempotency key. Once the target responds, the system:

1. Reads back **actual role** and expiration.
2. Probes a qualifying payment below limit not created by Ngan: `ALLOW`.
3. Probes a payment created by Ngan herself: `DENY` per SoD.
4. Probes a payment above limit: `DENY`.
5. Probes another tenant: `DENY`.
6. Records evidence, policy version, and approver IDs.

If the target API cannot enforce value limits, **do not provision as approved** unless an equivalent verified enforcement control exists; never write narrow scope on a ticket while granting broad access in the backend.

### Step 6 — Expiration and Revocation

At 24 hours, the workflow revokes access, terminates related sessions as supported, and verifies **approvals are no longer permitted by the API**. Mark the ticket **REVOKED/VERIFIED** only once mandatory target evidence passes; if local roles or sessions still allow approvals, status must be `REMEDIATION`.

**Conclusion:** risk scoring succeeds when it transforms an initial proposal into a smaller, controlled, verifiable request. The right decision **is not necessarily denying every sensitive privilege**, but granting valid access with **proper scope, approval, duration, and enforcement**.

## 24. Second Scenario: Service Account API Access Request

### Context

Staging app **`data-sync`** requests access to call the production Finance API with scope **`invoice.read`**. The service principal uses an aging **static client secret** with an unclear owner team, intending to test integration before production cutover.

### Assessment

- **Cross-environment:** staging tokens/credentials must not gain production access.
- **Owner:** unclear who owns credentials and grants; lacks governance.
- **Target sensitivity:** production Finance API may hold sensitive data.
- **Scope:** `invoice.read` sounds small, yet blast radius is huge if the RS skips tenant checks.
- **Credential model:** long-lived secrets raise leak risk and hinder revocation.
- **Lifecycle:** service is scheduled for decommission post-testing; needs expiration and deprovisioning.

### Appropriate Decision

**`REQUEST_INFO` or `BLOCK`** until owner, trust, and purpose are clear. Risk-reduction steps:

1. Create a **dedicated production workload identity** with a valid owner and tight trust binding.
2. Use sandbox/test data if production is unnecessary.
3. If production is mandatory, grant **narrow resource/tenant** rights, Finance API audience, TTL, and IP/workload provenance controls.
4. Avoid hardcoded secrets; prefer managed/workload federation or platform-protected/rotated credentials.
5. Obtain API owner and security/platform approvals per policy.
6. Post-deployment, test valid scope and cross-tenant `DENY`; post-decommission, verify old tokens/credentials no longer work.

**A valid client is not automatically eligible for every API.** Machine-to-machine request risk binds tightly to workload identity, credential lifecycle, and effective scope.

## 25. Request Risk Test Matrix

Run these tests **with authorized test identities and test resources**, never submitting requests that alter production privileges outside test scope.

| ID | Scenario | Expected Outcome |
| --- | --- | --- |
| Q01 | Valid Joiner requests baseline role on effective date. | Follows route and granted post-approval/rule checks. |
| Q02 | Pre-hire requests production admin prior to start date. | `BLOCK`/`DEFER` until eligible. |
| Q03 | Leaver holds `APPROVED` ticket pre-departure yet unprovisioned. | Revalidate and `BLOCK`. |
| Q04 | Mover requests new access while old role causes SoD conflict. | Blocked until conflict resolved. |
| Q05 | Short-term single-tenant read-only role requested. | Classified per policy; never auto-`LOW` if data impact is high. |
| Q06 | Requester tags Global Admin "low risk" in request body. | Server uses catalog/trusted risk factors, ignoring client label. |
| Q07 | Requester is not beneficiary and lacks sponsor authority. | Denied or requires valid sponsor. |
| Q08 | Requester self-approves own privileged grant. | Self-approval blocked per SoD. |
| Q09 | Client alters `approverId` in request body. | API rejects unauthorized approver. |
| Q10 | Request changes Tenant A to B post-approval. | Reassess and re-approve; never provision new scope. |
| Q11 | Request edits TTL 24h to 90d post-approval. | Approved snapshot mismatch; blocked. |
| Q12 | Role catalog adds permissions after approval. | Drift detected; reassessment required. |
| Q13 | Bulk request includes one SoD-prohibited role. | Prohibited role denied; batch handled per contract. |
| Q14 | Two valid individual permissions combine into privilege escalation. | Incremental risk detected; escalated review. |
| Q15 | Data classification missing or untrusted. | `NEEDS_REVIEW`/safe `BLOCK`; never default `LOW`. |
| Q16 | Account `ACTIVE` yet under security hold. | Blocked per policy; score cannot offset. |
| Q17 | Cross-tenant request lacking trust contract. | `DENY`/route to partner workflow. |
| Q18 | Request only needs one secret path yet asks for entire vault. | Suggest `REDUCE_SCOPE` or `DENY`. |
| Q19 | JIT role expired yet target still returns `ALLOW`. | Not `VERIFIED`; create incident/remediation. |
| Q20 | SCIM returns success yet local role exceeds approval. | Drift detected; do not close `ACTIVE`. |
| Q21 | Old OAuth JWT still permits action post-grant expiry. | Assess residual risk and block within SLA. |
| Q22 | PAM step-up fails before activation. | Privilege not activated. |
| Q23 | Privileged request has manager approval yet lacks mandatory data/security owner. | Not fully `APPROVED`. |
| Q24 | Request owner no longer active at provisioning time. | Revalidate; do not execute stale approval. |
| Q25 | Unowned service principal requests production access. | `BLOCK`/require owner. |
| Q26 | Staging workload requests production API with wrong audience. | Deny trust/audience; do not open scope. |
| Q27 | Old client secret rotated yet old credential still gets tokens. | `FAIL` revocation verification. |
| Q28 | Grant expired; revocation job retries multiple times. | Idempotent; final state stays `REVOKED`, zero re-grant. |
| Q29 | Stale Mover event arrives after Leaver. | Does not reactivate account/permissions. |
| Q30 | Approval and Leaver occur concurrently. | Transaction/revision guard prevents policy-violating grant. |
| Q31 | PDP or PIP fails while assessing sensitive request. | Never auto-`APPROVE`; classify error and fail safe. |
| Q32 | Total risk score is low yet one hard constraint FAILS. | `BLOCK`; score never overrides policy. |
| Q33 | Request `DENIED` yet connector still created grant. | Unauthorized grant detected; revoke and audit. |
| Q34 | Expired grant revoked yet SP local session retains access. | Not `REVOKED VERIFIED`; remediate. |
| Q35 | User granted right role yet wrong tenant/resource. | Not `ACTIVE`; fix mapping and re-verify. |
| Q36 | User requests rarely used role with valid DR runbook/owner. | Evaluate JIT/eligibility; do not auto-reject solely as dormant. |
| Q37 | Review API returns 503 instead of policy decision. | Do not count as `PASS DENY`; identify outage. |
| Q38 | Reviewer calls `APPROVE` without API checking reviewer role. | Security test detects BFLA; block. |
| Q39 | Temporary access renewed repeatedly without re-review. | Require live need/SoD/risk assessment. |
| Q40 | Service account owner leaves while workload remains valid. | Transfer owner, revoke personal access, inspect credentials; no blind deletion. |

### Tests Must Verify Both Decisions and Side Effects

For `DENY` requests, confirm **zero unauthorized grants, roles, groups, ACLs, tokens, or provisioning events** were created. For `APPROVE` requests, confirm only the **approved delta** was applied. An HTTP 200/204 from a connector indicates one step completed, not actual scope/expiry.

### Positive Control

Before marking a negative test `PASS`, confirm a legitimate request on the same endpoint/tenant still succeeds. If a down target returns 503, never mistake that for working authorization or risk gates.

## 26. Checklist for Productionizing Risk-Aware Access Requests

1. **Request schema:** explicit requester, beneficiary, stable ID, action, target, tenant, scope, purpose, and TTL.
2. **Trusted sources:** validated HRIS/IdP/IGA, catalogs, data classifications, SoD, and resource mappings.
3. **Hard constraints:** lifecycle, tenant, SoD, approval authority, data policy, and owners checked before scoring.
4. **Risk model version:** transparent factors, weights, thresholds, unknown handling, and escalation policies.
5. **Inherent/residual risk:** documents which controls are actually applied and what risk remains.
6. **Approval matrix:** manager/business/data/security per entitlement; blocks self-approval.
7. **Least privilege:** narrowest access serving the purpose; never grant wildcards when safer options exist.
8. **Time-bound access:** JIT/TTL/auto-expire with **verifiable revocation**, not just ticket expiration dates.
9. **Immutable approved scope:** entitlement digest, target, tenant, duration, and version bound to approval.
10. **Lifecycle revalidation:** verify JML/SoD/target state immediately before provisioning and high-risk activation.
11. **Secure provisioning:** idempotency, concurrency guards, partial-failure handling, and approved deltas.
12. **Readback/PEP verification:** look past connector responses; test actual entitlements and action-level access.
13. **Token/session coverage:** local sessions, OAuth grants, access tokens, SAML/OIDC sessions, and PATs in scope.
14. **Service/workload:** owner, trust, scopes, environment, secret rotation, and decommission.
15. **Emergency route:** time-bound break-glass with justification, auditing, and post-incident review.
16. **Exceptions:** authorized risk acceptance with scope, owner, expiry, and compensating controls.
17. **Monitoring:** alerts on anomalies, repeated renewals, hard-gate violations, and residual access.
18. **Metrics:** risk-tier approvals, unknown-data, scope reductions, overgrants, revocation latency, and coverage.
19. **Privacy:** avoid excessive HR data collection/logging; never store tokens, passwords, or secrets in tickets.
20. **Evidence & sign-off:** mark `VERIFIED` only once grants/revocations match exact scope, time, and mandatory targets.

For **Critical/High** privileges, explicitly define handling when targets lack effective-access or revocation verification. Never claim least privilege based solely on unverified manual promises.

## 27. Self-Check Questions

**Question 1.** How does access request risk differ from identity risk?

**Answer:** Request risk evaluates impact/exposure of **granting a specific privilege** to a subject in context. Identity risk evaluates trust or compromise signals of an identity/session. Low identity risk does not automatically make a dangerous permission valid.

**Question 2.** Why can't Global Admin be approved just because the total score is MEDIUM?

**Answer:** Scores aid routing; they do not replace hard policies, senior privileged approvals, or blast-radius reviews. High-impact privileges require dedicated escalation/prohibition rules.

**Question 3.** A Mover holds `PaymentCreator` and requests `PaymentApprover`. What is the main risk?

**Answer:** An SoD conflict enabling them to create and approve their own transactions. Check **effective access post-grant**, remove conflicting rights, or enforce business controls beforehand.

**Question 4.** Can extending temporary access granted last year auto-approve using the old approval?

**Answer:** Not by default. Re-verify purpose, owner, JML state, SoD, role/version, scope, and duration. Approvals must bind to the current request snapshot.

**Question 5.** If a grant has `expiresAt` in one hour, is access guaranteed revoked at exactly one hour?

**Answer:** No. The target might lack native TTL, connector revocation can fail, or old tokens/sessions may persist. Readback and PEP denial within SLA are needed.

**Question 6.** Why can an access request be riskier than the sum of its individual entitlements?

**Answer:** Combined permissions can enable privilege escalation, impersonation, or SoD conflicts even when each item alone looks benign.

**Question 7.** For a service principal lacking an individual manager, who should approve?

**Answer:** Workload/application owner, business/API owner, and platform/security reviewers per policy—with clear accountability for scope, environment, credentials, and decommission.

**Question 8.** A target's data classification is missing. Can we treat it as low-sensitivity to avoid delaying approval?

**Answer:** No. Missing mandatory factors require `REQUEST_INFO`, `NEEDS_REVIEW`, or fail-safe handling per policy—never assume `LOW` without trusted data.

**Question 9.** An approver clicks `APPROVE`, then the requester edits read-only to admin. What must the system do?

**Answer:** Reject provisioning due to snapshot mismatch; re-assess risk and obtain fresh approval for the changed entitlement/target/scope.

**Question 10.** SCIM returned success and the IdP removed the role; can the revocation ticket close?

**Answer:** Not necessarily. Inspect local roles, ACLs, sessions/API keys, access tokens, and live target access within SLA.

**Question 11.** Is break-glass exempt from all risk assessment and auditing?

**Answer:** No. Emergency paths may adjust approval routing or use post-review per policy, yet still require verification, scope, duration, monitoring, revocation, and auditing.

**Question 12.** Why re-verify JML state right before provisioning if it was checked at submission?

**Answer:** Subject status, existing rights, and policies can shift in between. Re-checking blocks stale tickets/late approvals from re-granting to Leavers or creating new SoD conflicts.

**Question 13.** Does risk acceptance mean a request must definitely be granted?

**Answer:** No. Acceptance requires proper authority, scope, and policy eligibility; hard prohibitions or targets incapable of safe enforcement can still result in `DENY`.

**Question 14.** What evidence proves a request was handled properly?

**Answer:** Request/scope/version, trusted JML state, risk factors and hard gates, valid approvals, approved snapshot, target provisioning/readback, PEP allow/deny probes, duration, revocation results, timestamps, owners, and credential-free audit logs.

---

**Key Takeaways:** **Access request risk is the risk of granting a specific permission in a specific context**, not merely a number or the requester's login state. Secure IAM workflows must **enforce hard constraints, compute effective access and SoD, evaluate scope/resource/duration, route approvals to rightful owners, prioritize least privilege/JIT, protect approved snapshots, and verify grants/revocations at enforcement points**. Whenever **Joiner–Mover–Leaver** alters status, re-evaluate risk and eligibility so **residual access** never opens.
