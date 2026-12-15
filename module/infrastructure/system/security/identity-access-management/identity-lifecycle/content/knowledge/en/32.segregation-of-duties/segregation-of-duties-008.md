# SoD Exception Approval: Conditional Risk Acceptance and Timely Revocation in IAM

**SoD exception approval** (*Segregation of Duties exception approval*) is the governance mechanism for handling a **segregation-of-duties conflict** that an organization **cannot immediately eliminate through role design, staffing assignments, or normal workflows**, yet still has a valid business rationale to evaluate. Exceptions can be accepted only when **policy permits**, with an **authorized accountable owner**, an assessment of **residual risk**, explicit **scope, duration, and compensating controls**, plus **monitoring, reassessment, and termination mechanisms**.

For example, in a small operations team, an engineer may temporarily need to both edit configurations and execute an emergency deployment. Where standard policy mandates that change author and release approver be **two independent individuals**, granting both permissions to the same engineer creates an SoD conflict. A message saying "manager approved" is insufficient for a valid exception. The organization may need to designate an **independent approver from another team**, scope access to **one service, one incident, one short JIT session**, require log review, and automatically revoke afterward. If applicable rules **strictly prohibit the same individual from executing both steps**, **no internal exception may waive that requirement**; an alternate approach must be designed.

This lesson belongs to the **Segregation of duties** chapter in the **Identity and Access Management (IAM) — Identity Lifecycle** module under the **Joiner–Mover–Leaver (JML)** model. Content connects **HRIS, IdP, SSO, SCIM, RBAC/ABAC, service accounts, PAM/JIT, auditing, and reducing residual access**. The emphasis goes beyond "who signed the exception" to **where the exception applies, which conditions remain valid, whether effective access exceeds scope, and whether expired access is truly blocked**.

> **Principle:** **An SoD exception is a bounded risk decision**, not an "ignore SoD checks" button across applications. An approved exception **does not grant access by itself**, does not replace authentication/authorization at resources, does not legitimize breaches of mandatory regulations, and **must not outlive its business basis**.

## 1. What Does SoD Protect?

**Segregation of Duties (SoD)** aims to stop a principal from being able to **complete an entire sensitive action chain alone** without independent verification. SoD curbs fraud, undetected errors, unreviewed system changes, and evidence concealment.

Examples of duty pairs that may conflict depending on policy:

| Duty A | Duty B | Risk to Evaluate |
| --- | --- | --- |
| Create payment request | Approve that same payment request | Self-create and self-approve disbursements. |
| Create vendor | Modify bank account and disburse to vendor | Unauthorized fund transfers. |
| Modify production source code | Self-approve deploying that change | Bypass independent review. |
| Assign admin roles | Approve own admin access request | Self-escalation of privileges. |
| Manage accounts | Delete/alter audit logs of that management | Conceal actions taken. |
| Create audit records | Self-confirm audit completion | Destroys reconciliation independence. |
| Modify security policy config | Self-accept exception for that change | Disables controls without independent review. |

**Not every pair in this table is forbidden in every environment.** Define the **process, data objects, sensitivity level, and SoD matrix approved by policy owners**. Viewing reports and renaming display labels may not need separation, whereas creating and approving **the same payment** is typically a core control.

### 1.1. How Does SoD Differ From Least Privilege?

- **Least privilege** asks: "**How much access** does the principal need for their exact duty?"
- **SoD** asks: "Does the principal hold or exercise a **combination of permissions/responsibilities** creating a conflict?"
- **Approval workflow** asks: "Who holds **authority to decide** on this request and risk?"
- **Audit/reconciliation** asks: "Were those conditions and decisions **actually applied** at target systems?"

Someone holding just **two permissions** capable of creating and self-approving transactions still breaches SoD. Conversely, someone holding numerous read-only permissions may create zero SoD conflicts while still needing least-privilege review.

### 1.2. Exceptions Differ From Changing Baseline Policy

An **exception** allows one specific case to deviate from baseline **within exception-policy bounds**. A **policy change** alters the conflict matrix or rules across many identities/resources. Never issue exceptions to hundreds of users to work around outdated policy; if exceptions become routine, reassess the **SoD model and job design** through an independent policy-change process.

## 2. Static SoD, Dynamic SoD, and Transaction-Level SoD

To approve exceptions accurately, first identify **which control is conflicting**.

| Mechanism | Control Question | Example |
| --- | --- | --- |
| **Static SoD (SSD)** | May the user simultaneously **be assigned/authorized** conflicting roles? | Never concurrently assign `PaymentCreator` and `PaymentApprover` per policy. |
| **Dynamic SoD (DSD)** | May the user **concurrently activate** conflicting roles in the same session/context? | Both roles may exist, yet must not be active together. |
| **Transaction-level SoD** | May the subject perform step B on the **same transaction where they did step A**? | An invoice creator must not approve that same invoice. |
| **Workflow/approval SoD** | Are requester, approver, and access implementer independent as required? | Beneficiaries do not self-approve their own SoD exceptions. |
| **Administrative SoD** | Can role/SoD-policy admins drop controls and erase logs? | Separate policy editing from audit/exception approval rights. |

### 2.1. SSD Checks More Than Directly Assigned Roles

~~~text
FinanceSuperUser >= PaymentCreator
FinanceSuperUser >= PaymentApprover

User assignments:
  person-2048 -> FinanceSuperUser
~~~

A check asking only "are `PaymentCreator` and `PaymentApprover` directly assigned?" misses conflicts **via a senior role**. Compute **role hierarchy closure, multiple inheritance, direct grants, and effective permissions**. Do this before requesting an exception; if the role graph is wrong, the right fix may be **fixing role design** rather than approving an exception.

### 2.2. DSD Is Insufficient When One Senior Role Contains Both Permissions

Suppose policy forbids activating two conflicting roles in one session, yet a single senior role inherits both permissions. Restricting active role names alone will not block the user from performing both operations. Evaluate the **actual inheritance/activation semantics of the authorization engine** and place controls where actions execute.

### 2.3. Transaction-Level SoD Usually Lives in the Application

In payments:

~~~text
allowApprove(payment, subject) =
    subject.hasPermission("payment:approve")
    AND subject.accountActive
    AND payment.status == "PENDING_APPROVAL"
    AND payment.createdByIdentityId != subject.identityId
    AND payment.tenantId == subject.tenantId
~~~

This is **conceptual pseudocode**. `createdByIdentityId` must be recorded reliably by the system, never altered by the client. **An exception to hold both roles** does not automatically waive **creator != approver on the same transaction** if that is a mandatory constraint.

## 3. When Can an SoD Exception Be Considered?

Needing two roles does not automatically call for an exception. Evaluate **non-conflicting options** first.

| Scenario | What to Consider |
| --- | --- |
| Small team briefly lacks an independent approver. | Can an owner from another unit assist via remote approval or temporary delegated checker? |
| Production incident requires immediate action. | Are JIT/PAM, incident ticket, independent observer, and emergency workflows available? |
| Handover between two roles. | Can prior access revoke before granting new access, or narrow overlap to read-only? |
| Standard role bundles unneeded permissions. | Can roles be split/JEA applied, removing bad inheritance instead of an exception? |
| Workload must read and write across systems. | Can service identities/credentials be split per task? |
| Control workflow suffers slow approvals. | Can alternate approvers, properly authorized delegations, or workflow tuning help? |
| Regulatory/policy mandates two distinct people. | Never self-issue exceptions bypassing mandatory rules; use valid independent people/flows. |

### 3.1. Resolution Priority Order

1. **Eliminate conflict** by assigning someone else or splitting roles/permissions.
2. **Restrict actions and resources** so permissions no longer conflict in the same scope.
3. **Separate in time/sessions** if DSD and system semantics genuinely enforce separation.
4. **Use workflows with independent oversight** or proper dual-control mechanisms.
5. Only when residual risk still needs acceptance and **policy permits**, issue a **time-bound exception with compensating conditions and expiry**.

Never set a global exemption flag like `ignoreSoD=true` on an account merely for operational convenience.

### 3.2. Cases That Must Be Denied

**Do not approve** when:
- Request breaches mandatory regulatory/segregation rules the organization **lacks authority to waive**.
- Beneficiary, account, target, or conflicting permissions are unclear.
- Requester lacks a valid business need or is a Leaver.
- No authorized risk owner exists or the approver lacks policy-required independence.
- Sensitive access lacks time/scope bounds required by policy.
- No adequate compensating control covers residual risk.
- Monitoring, revocation, or usage verification is impossible.
- The practical effect is turning off authorization/monitoring system-wide.

**A manager's signature never turns a prohibited case into a permitted one.**

## 4. Who Is Accountable in Exception Approval?

### 4.1. Roles to Separate

| Principal | Responsibility | Must Not Assume |
| --- | --- | --- |
| **Requester** | Propose need, duties, duration, and alternatives assessed. | Authority to self-approve. |
| **Beneficiary** | Person/workload actually receiving or exercising conflicting rights. | Requester and beneficiary are always the same. |
| **Line manager / sponsor** | Confirm duties and employment relationship. | Authority to accept all data or system risks. |
| **Application/resource owner** | Confirm resources/actions/roles and operational impact. | Ability to waive Security's SoD policies. |
| **Risk/control owner** | Decide whether residual risk is acceptable within authority. | Authority to waive legal rules or self-approve own exceptions. |
| **Security/IGA/SoD governance** | Evaluate conflicts, compensating controls, enforcement, and policy compliance. | Substituting for business justification. |
| **Implementer/provisioner** | Grant access within approved scope and duration, with audit. | Altering approved scope independently. |
| **Independent monitor/reviewer** | Monitor, reconcile transactions, and report discrepancies. | Being the exception holder self-certifying compliance. |
| **Auditor** | Evaluate evidence and process compliance. | Routine daily operational approvals in every case. |

Functions may sit within the same team depending on enterprise size, **yet independence constraints** must hold wherever policy mandates them.

### 4.2. Person-Identity-Level No-Self-Approval

Two accounts `lan-user` and `lan-admin` may link to **the same IAM person identity**. If Lan is the beneficiary, `lan-admin` must not approve Lan's own exception when policy requires independence. Match **identity bindings**, not solely account names/emails.

### 4.3. Managers Are Not Automatically Risk Owners

A manager confirms an employee owns a project; yet risks to financial transactions, sensitive data, or control planes must be decided by **parties with matching authority**. An exception may require **business owner AND resource owner AND security/risk acceptance**; tier counts and veto rights depend on policy.

### 4.4. Modifying Exception Policies Is Also a Privilege

An administrator must not unilaterally:
- Edit conflict role lists.
- Remove required reviewers from routing.
- Extend `expiresAt` on an approved exception.
- Alter beneficiary/tenant/role post-approval.
- Mark `VERIFIED` before target readback.
- Delete exception creation/revocation logs.

These actions require access control, change review, logging, and risk-based segregation.

## 5. Exception Records Must Describe the Conflict Accurately

A solid request says more than "Need both roles to work."

| Attribute | Example and Meaning |
| --- | --- |
| `exceptionId` / `requestVersion` | Stable identifier and approved version. |
| `beneficiaryIdentityId` | IAM identity of benefiting person/workload. |
| `targetAccountId` | Link to exact account in target application. |
| `targetSystem` / `tenant` | Where the conflict resides and organizational scope. |
| `conflictRuleId` | Triggered SoD rule, owner, and policy version. |
| `conflictingPermissions` | Exact two/group permissions causing practical conflict. |
| `grantPaths` | Direct roles, inherited, groups, direct grants, PAM activations. |
| `businessPurpose` | Valid duty, change/incident, or requirement. |
| `alternativesConsidered` | Why permissions, people, or duties could not be split. |
| `requestedScope` | Resources/actions/transactions covered by exception. |
| `validFrom` / `validUntil` | Start and end timestamps, including timezone. |
| `riskRating` / `residualRisk` | Risk level before/after controls. |
| `compensatingControls` | Specific controls, owners, execution evidence. |
| `approverDecisions` | Who accepted risk, authority, timestamp, version. |
| `monitoringPlan` | Who checks, what is checked, cadence, alerts. |
| `revocationPlan` | How roles/activations/credentials/sessions are removed. |
| `verificationCriteria` | Criteria proving scoped usage and full expiry. |

### 5.1. Exception Scope Must Be Tight

Compare:

~~~text
Insufficient:
  User: Lan
  Reason: urgent work
  Permission: Admin
  End: unspecified
  Approver: Manager

More concrete:
  Beneficiary: person-2048
  Role conflict: deploy:execute AND deploy:approve
  Target: production / tenant-vn / service-catalog
  Incident: INC-2026-482
  Approved action: restart one service
  Valid from/until: 2026-12-02T10:00:00+07:00
                    2026-12-02T10:45:00+07:00
  Independent checker: person-901
  Required monitoring: session + ticket + post-action review
  Revocation: PAM grant + target session/token check
~~~

This is **illustrative data**, not a mandate that every product have identical fields. Even the "more concrete" version is **permitted only** if it meets enterprise SoD policy and omits no mandatory controls.

### 5.2. Distinguish Role-Assignment Exceptions From Transaction Exceptions

Approving a user to **hold both roles** within scope/time does not automatically permit **self-approving every transaction**. Record the exact exception type:
- Assignment-level/SSD exception.
- Activation-level/DSD exception.
- Transaction-level exception (where permitted by policy).
- Policy/procedure exception with independent oversight.

Enforcement must honor the exact type; never use a generic `exceptionApproved=true` flag to bypass every layer.

## 6. Risk Analysis Before Granting an Exception

An assessment should present **inherent risk** and **residual risk** after compensating controls.

### 6.1. Key Questions

1. Can the subject self-create, self-approve, self-execute, or self-conceal actions?
2. Does the conflict impact data, money, IAM control planes, production, or audit trails?
3. Which indirect escalation paths might expand actual scope beyond the request?
4. If credentials/sessions are compromised, what is the worst-case damage?
5. How long is the exception needed, and can it be split into shorter sessions?
6. Are compensating controls **preventive** or merely **detective post-facto**?
7. Are monitors independent, capable, and notified promptly?
8. If owners are absent or monitoring fails, how is access handled?
9. Do legal/contractual obligations forbid waiving this rule?
10. How will you prove the exception **terminated** and cannot auto-reprovision?

### 6.2. Illustrative Qualitative Matrix

| Condition | Potentially High Risk | Lowering Potential |
| --- | --- | --- |
| Scope | Enterprise-wide, multi-tenant, all transactions. | Single resource, single transaction, single service. |
| Permission | Admin grants, disbursements, audit edits. | Read-only, narrow restarts, bounded actions. |
| Duration | Indefinite access. | 30–60 min JIT, enforced expiry. |
| Controller | Beneficiary self-approves or self-reviews logs. | Independent reviewer, dual control. |
| Monitorability | Logs editable/deletable by exception holder. | Centralized tamper-resistant logs, independent alerts. |
| Credentials/sessions | Long-lived keys, unmanaged local admins. | Short-lived credentials and brokered sessions. |
| Policy | Ownerless conflict, unclear risk. | Explicit rule, approved route, monitoring plan. |

No universal risk-scoring formula works for every enterprise. **Authorized decision-makers must sign off on residual risk** per internal scales and thresholds rather than accepting a requester-filled "LOW" label.

### 6.3. Checking Role Hierarchy Impact

~~~text
Role A: FinanceSuperUser
  inherits PaymentCreator
  inherits PaymentApprover

Direct assignments:
  person-2048 -> FinanceSuperUser

Effective conflict:
  payment:create
  payment:approve
~~~

If a senior role triggers conflicts for hundreds of users, **do not issue hundreds of exceptions** as the default remedy. Evaluate fixing the **role hierarchy** or splitting assignments at the source, with impact analysis across all affected users.

## 7. Compensating Controls: Controls Are Not Promises

A **compensating control** is an alternate/supplemental control reducing risk when standard SoD cannot be applied as-is within a permitted exception. It requires **design, owner, cadence, enforcement, and operational evidence**.

| Control | Type | Value | Limitation |
| --- | --- | --- | --- |
| **Dual authorization** | Preventive | Requires second person approval before sensitive action. | Must actually be enforced, not just ticket text. |
| **Transaction-level maker–checker** | Preventive | Blocks self-approving transactions created by the same actor. | Does not prevent holding both roles if SSD forbids. |
| **JIT/PAM time-bound elevation** | Preventive / exposure reduction | Shrinks how long privileges remain usable. | Tokens/sessions may outlive expiry. |
| **JEA/scoped permission** | Preventive | Permits exact actions/resources only. | Must test indirect escalation paths. |
| **Independent daily reconciliation** | Detective | Detects anomalous transactions/grants. | Detects post-facto; hard to stop damage already done. |
| **Real-time alerting** | Detective / response | Alerts on conflicting actions and incidents. | Requires responders, SLAs, and trusted logs. |
| **Immutable/separate audit logs** | Detective/evidence | Prevents beneficiary from hiding trails. | Logs alone do not block operations. |
| **Approval per transaction** | Preventive | Controls individual payments or releases. | Owner must be verified and hold authority. |
| **Limits/quotas** | Preventive | Caps permitted value or operation volume. | Does not block every split-transaction fraud. |
| **Periodic access recertification** | Detective/governance | Catches lingering exceptions or drift. | Does not replace runtime checks on sensitive transactions. |

### 7.1. Controls Must Be Independent of the Conflicted Holder

If Lan holds rights both to alter transactions and delete logs, asking Lan to **review logs at day's end and self-sign** is not an independent compensating control. Another person/system with authority, trusted log access, and **immunity from Lan editing/silencing** is required.

### 7.2. Detective Controls May Not Suffice to Accept Risk

**Session recording, alerting, or 24-hour post-audit** aids detection and forensics, yet **cannot undo** completed wire transfers or leaked secrets. For irreversible outcomes or mandatory SoD rules, **preventive independent approval** before execution—or **denying the exception**—may be necessary.

### 7.3. Compensating Controls Must Be Verifiable

Define for each control:
- **Owner:** who operates/receives alerts.
- **Trigger:** which events or conditions fire it.
- **Action:** what happens on anomalies.
- **Latency/SLA:** response time frame.
- **Evidence:** logs/tickets/signatures and outcomes.
- **Failure behavior:** if the control breaks, how operations block or downgrade privileges.
- **Review:** who assesses effectiveness and when.

Never approve based on a line reading "Monitored by someone" lacking assignments and operational proof.

## 8. Risk-Based Routing for Exception Approvals

SoD exception approvals generally demand **greater independence than routine access approvals**. Example workflow:

~~~mermaid
flowchart TD
    R["Requester describes conflict, purpose, scope, expiry"] --> V["IAM/IGA verifies identity + grant paths"]
    V --> ALT{"Way to eliminate SoD conflict?"}
    ALT -->|Yes| FIX["Redesign role/process; no exception needed"]
    ALT -->|No| RISK["Risk + residual-risk assessment"]
    RISK --> LEGAL{"Policy/regulation allows exception?"}
    LEGAL -->|No| DENY["REJECTED + valid alternative"]
    LEGAL -->|Yes| CTRL["Define compensating controls + owners"]
    CTRL --> BUS["Business/resource owner approval"]
    BUS --> SEC["Independent security/SoD risk approval"]
    SEC --> DEC{"All mandatory decisions valid?"}
    DEC -->|No| DENY
    DEC -->|Yes| CURRENT["Revalidate JML, SoD, scope, control readiness"]
    CURRENT --> ACT["Activate/provision scoped grant"]
    ACT --> MON["Monitor usage + audit"]
    MON --> EXP["Expiry/revoke + reconcile"]
    EXP --> CLOSE["VERIFIED_CLOSED"]
~~~

This is a **template**, not a universal mandatory route. Policies may add Data owners, compliance, risk committees, or delegated emergency approvers. **A mandatory approval cannot be replaced by a majority vote from other groups.**

### 8.1. Individual Approver Decisions

| Decision | Meaning | Action |
| --- | --- | --- |
| **APPROVE_WITH_CONDITIONS** | Approves exact specified scope/time and controls. | Activate only once controls are ready. |
| **REJECT** | Risk unacceptable or authority lacking. | Deny exception; propose alternatives. |
| **REQUEST_CHANGES** | Narrow roles/scope or add verifiers. | Create new request version and re-approve as required. |
| **NEEDS_EVIDENCE** | Missing data on grant paths, assignments, or monitoring. | Do not assume approved. |
| **ESCALATE** | Needs higher-authority risk owner/committee. | Follow proper routing without bypasses. |

### 8.2. No Self-Approval via Alternate Accounts

If a requester/beneficiary also holds an admin account or Security role, enforce a **distinct-person requirement** per policy. Match `personId`/identity bindings across all accounts rather than treating separate accounts of one person as multiple independent decisions.

### 8.3. Delegation, Absence, and Timeouts

- Alternate approvers must **hold authority for that SoD conflict type and resource**.
- Delegations carry time/scope bounds; you cannot delegate higher risk authority than the delegator possesses.
- Timeouts trigger reminders/escalations/expiry, **never auto-approving** sensitive conflicting access.
- In emergencies, use a **dedicated controlled emergency/break-glass policy**, not timeouts as a workaround.

## 9. Request Versioning and Re-Approval Upon Changes

Approvals bind solely to a **specific request snapshot**.

~~~text
V1:
  user = person-2048
  conflict = deploy:execute + deploy:approve
  scope = one service, tenant-vn
  duration = 45 minutes
  controls = independent release checker

APPROVED V1

V2:
  scope = all production clusters
  duration = 90 days
  controls = no independent checker

Invalid:
  Using APPROVED V1 to activate V2.
~~~

Changing **beneficiary, resource, role/permission, duration, risk rating, compensating controls, approvers, or impactful policy version** requires **revalidation and re-approval** per policy. Bind decisions to `requestVersion` and an integrity-protected hash/snapshot.

### 9.1. Policy Changes While Pending

If the enterprise tightens an SoD rule so a conflict becomes more severe, pending requests must follow an approved **transition policy**: re-route or block pre-grant rather than mechanically relying on old evaluations. Active access may also require **re-evaluation** when a rule becomes mandatory.

### 9.2. Never Extend Exceptions by Editing Database Dates

Extending `validUntil` must be a **new decision/renewal** with business justification and risk review. Editing dates directly on grants without advancing request version or approval is a bypass.

## 10. Duration, JIT, and Scope Bounds for Exceptions

Exceptions should state clear **validFrom**, **validUntil**, **purpose**, and **scope**. For sensitive privileges, prefer short windows or ticket-driven activation.

~~~text
exceptionIsValidAt(now) =
    now >= validFrom
    AND now < validUntil
    AND approvedScopeMatchesRequest
    AND mandatoryCompensatingControlsActive
    AND beneficiaryStillEligible
~~~

A **half-open** interval expires the exception precisely at `validUntil`. Systems must use **normalized instants**, handling timezones/DST/effective dates. Recording timestamps does not make apps drop tokens/sessions automatically; pair with runtime enforcement or revocation.

### 10.1. JIT Differs From Standing Role Exceptions

A user may retain approved **eligibility** to *request* access, while still needing **activation approval** before every session. That shrinks the risk window. Where SoD conflicts are barred at **assignment-level SSD**, JIT alone may not suffice: verify how far policy permits eligibility/activation.

### 10.2. Resource and Action Restrictions

If the task is restarting one service, never grant tenant-wide `GlobalAdmin` when `service:restart` on that exact resource works. Pair narrow RBAC roles with ABAC conditions:
- Tenant/resource ID.
- Active incident/change ticket.
- Exact exception/role holder.
- Step-up MFA or workload trust.
- Session duration and device posture where appropriate.
- Verified independent control setup.

### 10.3. Periodic Renewal and Review

A "short-term" exception renewed 20 consecutive times has become a disguised **standing privilege**. Establish:
- Renewal caps or heightened review checkpoints per policy.
- Root-cause analysis explaining why the exception persists.
- Owner accountability for eliminating the root cause.
- Explicit decisions on whether to continue or redesign workflows.

## 11. Computing Real Conflicts: RBAC, ABAC, and Indirect Access

### 11.1. Direct Roles Are Not Total Access

Grant sources may include:
- IAM-assigned business roles.
- Application technical roles.
- Senior–junior role hierarchies.
- Nested/dynamic groups.
- Direct/resource-based grants.
- Delegation/JIT/PAM eligibility.
- Local admin accounts, service account impersonation.
- Scopes/claims inside unexpired access tokens.

Exceptions must rest on **effective permissions** within exact scope, not merely two UI-listed role names.

### 11.2. SoD Graphs and Multiple Inheritance

~~~mermaid
flowchart TD
    S["FinanceSuperUser"] --> C["PaymentCreator"]
    S --> A["PaymentApprover"]
    C --> PC["payment:create"]
    A --> PA["payment:approve"]
    PC --> X["Conflict rule FIN-SOD-01"]
    PA --> X
~~~

One assignment `FinanceSuperUser` gives the user both permissions via inheritance. If policy forbids that pair, fix the role or secure a valid exception **at the right level/conflict type**, rather than skipping checks because direct assignments lack both names.

### 11.3. ABAC Bounds Conflicts by Resource

Suppose a user holds `payment:create` in **tenant-vn** and `payment:approve` solely in **tenant-sg**. Despite identical names, disjoint scopes might **not conflict in the same scope**, depending on the SoD matrix. Conversely, holding create and approve in the same tenant/transaction preserves risk.

~~~text
conflictExists =
    hasPermission(subject, "payment:create", scopeA)
    AND hasPermission(subject, "payment:approve", scopeB)
    AND scopesOverlap(scopeA, scopeB)
    AND conflictRuleAppliesTo(subject, resource, context)
~~~

This is a **conceptual model**, not engine syntax. Account for tenant, resource, transaction, time, active roles, and policy-specific constraints; never judge SoD by string equality of permission names alone.

### 11.4. Exceptions Do Not Automatically Alter Deny Policies

If an application PEP enforces a mandatory `createdBy != approver` rule, an IGA exception record **does not automatically turn that rule off**. Supporting policy-allowed exceptions requires explicit **integration/decision logic**, audited and honoring mandatory protections. Never directly edit transaction databases or client claims to "slip past" a PEP.

## 12. Integrating IdP, SSO, SCIM, PAM, and Enforcement

~~~mermaid
flowchart TD
    HR["HRIS / JML authoritative events"] --> IAM["IAM/IGA: identity + desired access"]
    IAM --> EX["SoD engine + exception registry"]
    EX --> ROUTE["Independent approval / risk acceptance"]
    ROUTE --> READY["Control readiness + JML revalidation"]
    READY --> PROV["SCIM / target API / PAM JIT"]
    PROV --> IDP["IdP groups, SSO and MFA"]
    PROV --> APP["Target roles, resource policies"]
    IDP --> APP
    APP --> PEP["RBAC/ABAC policy enforcement"]
    PEP --> MON["Monitoring + audit + reconciliation"]
    MON --> EX
~~~

| Layer | What It Can Do | What It Does Not Automatically Prove |
| --- | --- | --- |
| **HRIS/IAM** | Identity, assignments, JML, owners, desired permissions. | Target actually provisioned/removed right access. |
| **IGA/SoD engine** | Detect conflicts, record exception approvals and conditions. | Application PEP enforces exception within exact scope. |
| **IdP/SSO** | Identity authentication, MFA/claims, and sessions. | SoD conflict was resolved. |
| **SCIM** | Provision Users/Groups per provider capability. | All SoD rules, local roles/credentials are synced. |
| **RBAC** | Organize roles/permissions and hierarchies. | Data/resource scopes are bounded automatically. |
| **ABAC/PDP/PEP** | Evaluate and enforce runtime conditions when integrated. | Excess entitlements elsewhere were revoked. |
| **PAM/JIT** | Bound privileged activations and credentials/sessions. | Direct admin paths outside PAM are gone. |
| **Audit/reconciliation** | Spot unenforced conditions or residual access. | Logs themselves substitute for preventive controls. |

### 12.1. SCIM Lacks a Universal Standard "SoD Exception"

**SCIM 2.0** defines User/Group models and provisioning operations, yet **defines no universal interface across systems to toggle SoD exceptions, risk acceptances, or compensating controls**. Exception registries usually live in IGA/GRC/PAM or applications depending on architecture.

A connector may assign a group via SCIM successfully while the application still denies execution due to runtime SoD rules. That may be **policy-correct** if the exception does not apply at the app. Never equate "grant provisioned" with "exception usable."

### 12.2. SSO and Tokens Supply Context, Not Exception Consent

An access token carrying roles/scopes issued at T0 can remain valid after an exception expires at T1. Resource servers need session/token lifetime policies, revocation/introspection, or runtime authorization to enforce deadlines. **Successful MFA verifies a session**, not risk-owner approval of an SoD conflict.

## 13. Joiner: Exceptions Should Never Be Baseline

During **Joiner**, employees/contractors verify identities and receive baseline roles per HRIS/assignments and policy. Needing an SoD exception on day one signals a design review:
- Do standard roles bundle too many permissions?
- Does business role mapping let newcomers both create and approve transactions?
- Was the newcomer truly appointed to both duties?
- Can resources/actions be split or another approver chosen?
- Are pre-start or temporary onboarding needs turning on access early?

**Never build a "Joiner package" auto-granting SoD exceptions to everyone holding a job title.** Approved exceptions must specify beneficiary, owner, dates, scope, and reviews.

### 13.1. Small-Branch Technician Case

A small branch has one IT operator setting up workstations and managing local accounts. If policy forbids the same person from **creating and approving accounts**, use a **remote independent approver** from central IT while keeping the operator on execution. That is usually far better than an exception allowing self-approval.

### 13.2. Start Dates and Exception Timing

Exceptions must not take effect before the newcomer is authorized to work and accounts are verified/bound to the right person. Accounts may be staged early, yet SoD exceptions are never grounds to open production admin roles ahead of valid dates.

## 14. Mover: Where Exceptions Easily Turn Into Accumulated Access

**Movers** change departments, roles, functions, or projects. During transitions, employees can **retain old roles** while **receiving new roles**, generating SoD conflicts.

### 14.1. Conflict-Aware Mover Workflow

~~~mermaid
flowchart TD
    HR["HRIS Mover event + effectiveAt"] --> DES["Compute KEEP / REMOVE / GRANT"]
    DES --> SOD["Analyze effective permissions + SoD"]
    SOD --> C{"Conflict?"}
    C -->|No| APPLY["Provision approved roles, revoke old roles"]
    C -->|Yes| ALT["Try revoking old or redesigning roles first"]
    ALT --> E{"Needs permitted temporary exception?"}
    E -->|No| APPLY
    E -->|Yes| RISK["Risk owner approval + compensating controls"]
    RISK --> APPLY
    APPLY --> CHECK["Target entitlement/session readback"]
    CHECK --> CLOSE["Verify no stale access"]
~~~

This diagram shows valid paths; if an exception is Rejected or ineligible, **block the conflicting new grant** rather than proceeding straight to APPLY.

### 14.2. Never Use Exceptions to Dodge Revoking Old Access

For instance, Lan transfers from `PaymentCreator` to `PaymentApprover`. Once payment-creation duties end, **revoke `PaymentCreator` before/as the new role activates**. Never request a 90-day exception simply because deprovisioning is slow.

A valid handover might justify a **7-day read-only role** on old data rather than retaining payment-creation rights. Analyze exact needed actions before accepting a conflict.

### 14.3. Exceptions Lose Basis When Mover Context Shifts

If an exception was tied to an Operations assignment, Moving to Finance must trigger **re-evaluation** even if `validUntil` is far off. New duration does not preserve old exceptions; immediate revocation, re-approval in new scope, or non-conflicting alternatives may be needed.

### 14.4. Multiple Valid Concurrent Assignments

An employee may legitimately support two projects concurrently. That is not inherently wrong; yet **action/resource overlaps**, tenant differences, effective dates, and SoD rules must be checked. Never rely solely on `department` to skip separate approved assignments or assume permissions across projects merge unboundedly.

## 15. Leaver: Exceptions Must Terminate With the Lifecycle

Once HRIS/contractor sources confirm an effective **Leaver**, access tied to ordinary employment must be cut off per policy, including previously excepted access.

Verify:
1. IdP/account state and new SSO sign-ins.
2. Exception-authorized roles/groups/direct grants.
3. PAM eligibility and JIT activations.
4. Local/privileged accounts.
5. Access/refresh tokens, PATs, API keys, SSH keys/certificates.
6. Application sessions and delegated approvals.
7. Exception registry status and scheduled jobs able to re-grant access.
8. Target readback/effective access.
9. Owner/remediation if immediate blocking fails.

**Do not wait for exception approvers to "authorize revocation" once Leaver ends policy grounds for access.** Preserving historical data or transferring ownership is separate from letting a departed user keep logging in.

### 15.1. Rehire Does Not Resurrect Old Exceptions

Rehires may reconnect to historical identities/accounts per policy, yet require **fresh reviews of role assignments and SoD** for current duties. `EXCEPTION_EXPIRED` or `REVOKED` from prior terms must never flip automatically back to `ACTIVE`.

## 16. Service Accounts, Workload Identities, and SoD Exceptions

**Non-human identities**—service accounts, service principals, pipelines, batch jobs—operate machine-to-machine with lifecycles distinct from HR JML. A workload may read source data and write outputs; evaluate **permission and action risk** rather than mechanically applying human roles.

### 16.1. Deployment Pipeline Example

A CI/CD pipeline holds permissions to:
- Build and push artifacts.
- Create release candidates.
- Deploy to production.
- Modify release approval policies.

The highest risk may lie in **altering artifacts and bypassing approvals simultaneously**. Instead of an exception for one omnipotent bot:
- Use **separate identities/tokens** for build and deploy.
- Protect release artifacts with proper provenance/signatures.
- Require independent approval before production.
- Bar the pipeline from editing its own policies.
- Grant deploy access strictly to target environments and approved artifacts.
- Use short-lived workload credentials.
- Audit code revisions, change tickets, and approving actors.

### 16.2. When Does a Workload Service Account Need an Exception?

If a legacy job cannot split accounts or lacks fine-grained platform permissions, consider a **time-bound, owned temporary exception** paired with:
- Network/resource scoping and command allowlists where feasible.
- Vaulted/rotated credentials and tight secret access limits.
- Transaction monitoring, anomaly detection, and independent review.
- A deadline to replace with cleaner architecture.
- Never using exceptions to waive all target SoD checks by default.

### 16.3. Human Owner Leaves

When an owning engineer Moves or Leaves:
- Revoke **personal** access to CI/CD, secret managers, and IAM.
- Hand over **workload owner team**.
- Assess credentials the user could read or copy.
- Rotate/revoke credentials per risk.
- Re-evaluate SoD exceptions and service purpose.
- Avoid deleting active workloads still needed by business, while never leaving owners blank.

**Workload exceptions must bind to services/resources and owners**, not solely a lapsed employee ID.

## 17. Emergencies, Break-Glass, and SoD

Severe incidents may leave no independent approver immediately available. Yet **emergencies do not automatically waive all rules**.

A pre-approved emergency workflow can:
- Specify eligible incident categories.
- Use managed backup accounts or capabilities.
- Constrain tenant/resource/action and duration.
- Require emergency-appropriate MFA/credential controls.
- Alert risk/security owners and record sessions.
- Assign someone else for **prompt post-review** per policy.
- Revoke/rotate post-incident and record incident/exception IDs.
- Assess whether the trigger was valid, whether unauthorized actions occurred, and whether controls need updates.

### 17.1. Break-Glass Differs From Routine Exceptions

- **Routine SoD exceptions**: pre-assessed/approved, proactively paired with controls and deadlines.
- **Break-glass**: fallback when critical operational paths fail; requires dedicated recovery design, monitoring, and post-use review.
- **Neither category** exempts mandatory statutory/policy controls merely by carrying the word "emergency."

**Never design:** "If the Security approver fails to reply within 15 minutes, auto-enable GlobalAdmin." That is **fail-open** for sensitive access, not a compensating control.

## 18. Process for Issuing and Verifying Exceptions in Target Systems

### 18.1. Separate Four Milestones

| Milestone | Meaning | Pitfall to Avoid |
| --- | --- | --- |
| **APPROVED** | Risk owner/mandatory approvers consented for exact scope/version. | Assuming access is already provisioned. |
| **CONTROLS_READY** | Compensating controls configured and verified. | Writing "monitored" without recipients/logs. |
| **ACTIVE/PROVISIONED** | Target grants usability within exact scope. | Granting broad admin role instead of requested narrow scope. |
| **VERIFIED_CLOSED** | Exception ended and target retains no out-of-policy access paths. | Only flipping `status=EXPIRED` in the exception registry. |

### 18.2. Step-by-Step Execution Flow

1. Read the approved exception snapshot and check signatures/authority.
2. Revalidate **identity, JML state, target account, resource/tenant, scope, and current SoD rule**.
3. Verify compensating controls are **operational** and monitored.
4. Ensure granted roles do not exceed exception scope, accounting for inherited/direct rights.
5. Provision/activate via authoritative source: IAM, IdP, SCIM, app API, or PAM.
6. Read back target roles/groups/grants, runtime policies, and session scopes.
7. Enable monitoring/alerts and log decisions/verification.
8. Upon expiry/Mover/Leaver or incident close: **deactivate/revoke**.
9. Check tokens/sessions/local credentials and remaining grant paths.
10. Run safe negative tests or gather target evidence proving conflicting actions are unusable.
11. If access persists, mark `REMEDIATION_REQUIRED` with owner/SLA; never close verified.

### 18.3. Never Grant Broader Than the Exception

An exception for `service:restart` on `cluster-vn-2` does not allow connectors to assign `ClusterAdmin` across all clusters for convenience. If the target lacks a narrow role, **reassess residual risk and approvals**; never pretend mappings are equivalent.

### 18.4. Multiple Grant Paths

Revoking JIT activation fails if the user retains direct grants or local admins. When the goal is **revoking all conflicting access**, check every path—while never deleting unrelated **validly approved access** outside exception scope without proper process.

## 19. State Machine and Exception Lifecycle

Exceptions need states independent of target entitlement states.

| Conceptual State | Meaning | Condition |
| --- | --- | --- |
| `DRAFT` | Not yet submitted. | Creates no grant/waiver. |
| `PENDING_ASSESSMENT` | Checking conflicts, alternatives, and risk. | Not approved. |
| `PENDING_APPROVAL` | Awaiting authorized sign-off. | Do not activate. |
| `REJECTED` | Denied. | No exception rights. |
| `APPROVED_CONDITIONAL` | Valid approval yet controls not ready. | Not yet usable. |
| `READY_FOR_ACTIVATION` | Controls and eligibility verified. | Activatable within window. |
| `ACTIVE` | Exception active within exact scope/time. | Continuous monitoring. |
| `SUSPENDED` | Paused due to control failure/incident. | Runtime must block appropriately. |
| `EXPIRED` | Reached expiration time. | Needs revoke/readback; not Verified by default. |
| `REVOKING` | Removing exception access. | Not closed. |
| `PENDING_RECONCILIATION` | Awaiting target evidence. | Not closed. |
| `VERIFIED_CLOSED` | Verified zero privileges remain outside desired state. | Has audit evidence. |
| `REMEDIATION_REQUIRED` | Discrepancy/violation needs handling. | Has owner, containment, and SLA. |
| `SUPERSEDED` | Replaced by a valid newer decision. | Block stale jobs from activating. |

**This is an illustrative model**, not a standard SCIM/IGA enum.

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_ASSESSMENT
    PENDING_ASSESSMENT --> PENDING_APPROVAL
    PENDING_APPROVAL --> REJECTED
    PENDING_APPROVAL --> APPROVED_CONDITIONAL
    APPROVED_CONDITIONAL --> READY_FOR_ACTIVATION: controls verified + identity eligible
    READY_FOR_ACTIVATION --> ACTIVE: grant applied + readback
    ACTIVE --> SUSPENDED: control failure / risk alert
    ACTIVE --> EXPIRED: end time
    SUSPENDED --> REVOKING
    EXPIRED --> REVOKING
    REVOKING --> PENDING_RECONCILIATION
    PENDING_RECONCILIATION --> VERIFIED_CLOSED: effective rights removed
    PENDING_RECONCILIATION --> REMEDIATION_REQUIRED: residual access
    REMEDIATION_REQUIRED --> REVOKING: correction
    VERIFIED_CLOSED --> [*]
~~~

### 19.1. Invariants

- Never enter **ACTIVE** lacking mandatory approvals or operational controls.
- Old-version approvals never expand new-version scope/duration.
- Leaver beneficiaries cannot retain ordinary employment exceptions.
- Past `validUntil`, never continue Permitting via stale tokens/sessions.
- Reject/Cancel never spawns new grants.
- Exception beneficiaries never self-certify compliance when policy requires independent reviewers.
- Exceptions never replace required transaction-level independent approvals.
- Never mark `VERIFIED_CLOSED` before target revocation criteria pass.

## 20. Decision and Validation Pseudocode

### 20.1. Pre-Activation Check

~~~text
function mayActivateSoDException(request, approvedException, now):
    identity = resolveAuthoritativeIdentity(request.beneficiary)
    target = resolveTrustedTargetAccountAndScope(request)

    if not identity.active or identity.lifecycleIsLeaver(now):
        return DENY

    if approvedException.requestVersion != request.version:
        return DENY

    if not approvedException.includes(request.action, target.resource, target.tenant):
        return DENY

    if now < approvedException.validFrom or now >= approvedException.validUntil:
        return DENY

    if not approvedException.hasAllMandatoryIndependentApprovals:
        return DENY

    if approvedException.isProhibitedByMandatoryPolicy:
        return DENY

    if not compensatingControlsAreVerifiedActive(approvedException):
        return DENY

    actualConflict = evaluateEffectivePermissionsAndSoD(identity, target)
    if not actualConflict.isCoveredByExactException(approvedException):
        return DENY

    return PERMIT_SCOPED_ACTIVATION
~~~

Pseudocode does not apply directly to any single product; real systems must address **race conditions, audit events, policy versions, synchronized clocks, attribute freshness, and target authorization**. An approved exception never makes a PEP return Permit unless the app integrates properly.

### 20.2. Per-Request Control

~~~text
function authorizeSensitiveAction(subject, action, resource, context):
    if not baselineIdentityAndRolePolicyAllows(subject, action, resource):
        return DENY

    conflict = evaluateCurrentSoD(subject, action, resource, context)

    if not conflict.exists:
        return evaluateRemainingABACAndTransactionConstraints()

    exception = findActiveExceptionBoundTo(
        subject.identityId, action, resource, conflict.ruleId, context.now
    )

    if exception missing or exception.controlsNotSatisfied:
        return DENY

    if conflict.ruleIsNonWaivable:
        return DENY

    return evaluateRemainingABACAndTransactionConstraints()
~~~

This is an **illustrative flow**, not defining semantics for every SoD engine. Specifically, **never skip absolute bans, tenant isolation, mandatory transaction SoD, or MFA** simply because an exception exists.

### 20.3. Why Grant-Time Checks Alone Are Insufficient

Within 45 minutes:
- Users can experience Mover/Leaver transitions.
- Compensating controls or approvers can become disabled.
- Incidents may close early.
- Resource scopes can shift.
- JIT/sessions/tokens may outlive expectations.

Request-time checks or risk-proportionate session/permission revocation are therefore required.

## 21. Concurrency, Idempotency, and Stale Data

Exceptions span multiple systems: GRC/IGA, IdP, PAM, SCIM, apps, and audit collectors. They do not update in one atomic transaction.

| Race Condition | Risk | Control |
| --- | --- | --- |
| Risk owner Approves just as HRIS emits Leaver. | Activates grant for departed person. | Revalidate lifecycle right before activation/PEP. |
| Two approvers sign simultaneously. | Two workers both provision. | Atomic finalization, idempotency keys. |
| Request scope modified post-approval. | Grants broader rights than approved. | Snapshot version/hash and re-approval. |
| `validUntil` passed while queue holds activate job. | Grant appears after expiry. | Check deadline at worker runtime; cancel stale jobs. |
| Role hierarchy shifts while exception is active. | Conflict expands to new permissions. | Policy/version monitoring and impact re-evaluation. |
| SCIM PATCH times out yet target updated group. | Retries cause duplicate/wrong grants. | Read back actual state and idempotent sync. |
| PAM deactivates while old token remains. | Effective privilege persists. | Revocation/session checks and negative tests. |
| Compensating control stops running. | Risk goes unmitigated. | Alert and `SUSPEND`/contain per policy. |
| Dynamic group auto-re-grants role. | Revoked access reappears. | Fix authoritative group rule/attributes. |

### 21.1. Paper Deadlines Are Not Real Enforcement

An exception carrying an expiration timestamp that the application **never reads** and without revoke events is not enforced time-boundedly. Prove **targets actually block actions** upon expiry.

### 21.2. State Transitions Must Resist Replay

- Use `exceptionId + version + target + action` as idempotency identifiers.
- Workers check current state and approval snapshots.
- Never execute `APPROVED` from a `SUPERSEDED` decision.
- On API timeouts, read back before retrying.
- Enforce retry budgets, dead-letter queues/remediation owners.
- Never close exceptions without adequate target evidence.

## 22. Audit, Monitoring, and Reconciliation

### 22.1. What an Audit Record Should Answer

1. Which SoD conflict rule applied?
2. Which identities/accounts held conflicting rights and via which grant paths?
3. Which business purpose, scope, duration, and alternatives were evaluated?
4. Which risk owner and Security/SoD reviewers consented?
5. What residual risk was accepted and what controls applied?
6. Who provisioned and how did targets respond?
7. Which permissions were used, on which transactions/resources?
8. What did the independent monitor inspect?
9. When did the exception expire/revoke, and how were sessions/tokens handled?
10. Do actual effective permissions and policy enforcement match desired state?

### 22.2. Illustrative Exception Record JSON

~~~json
{
  "exceptionId": "SOD-EX-2026-014",
  "requestVersion": 2,
  "beneficiary": {
    "identityId": "person-2048",
    "targetAccountRef": "production-user-88"
  },
  "target": {
    "system": "production-platform",
    "tenant": "tenant-vn",
    "resource": "cluster-vn-2/service-catalog"
  },
  "conflict": {
    "ruleId": "OPS-SOD-07",
    "permissions": ["deploy:execute", "deploy:approve"],
    "detectionSource": "IGA_EFFECTIVE_PERMISSION_ANALYSIS"
  },
  "approval": {
    "businessOwnerRef": "person-320",
    "riskOwnerRef": "person-901",
    "securityReviewerRef": "person-902",
    "decision": "APPROVED_WITH_CONTROLS",
    "policyVersion": "sod-policy-v9"
  },
  "scope": {
    "actions": ["service:restart"],
    "incidentRef": "INC-2026-482",
    "validFrom": "2026-12-02T10:00:00+07:00",
    "validUntil": "2026-12-02T10:45:00+07:00"
  },
  "compensatingControls": [
    {
      "type": "INDEPENDENT_APPROVAL",
      "ownerRef": "person-901",
      "state": "VERIFIED"
    },
    {
      "type": "SESSION_MONITORING",
      "ownerRef": "security-operations",
      "state": "VERIFIED"
    }
  ],
  "execution": {
    "source": "pam-jit",
    "activationRef": "pam-activation-440",
    "status": "ACTIVE"
  },
  "verification": {
    "status": "PENDING_EXPIRY_RECONCILIATION"
  }
}
~~~

**Internal illustrative JSON, not a standard SCIM/OIDC/IGA schema.** Never let an `APPROVED_WITH_CONTROLS` record activate target rights without enforcement/monitoring. Never log passwords, OTPs, private keys, full access tokens, transaction secrets, or unnecessary PII.

### 22.3. Separating Approval, Execution, and Verification

| Evidence Tier | What It Shows | What It Does Not Prove |
| --- | --- | --- |
| **Approval evidence** | Actors, authority, risk acceptance, scope, policy version. | Target enabled the exact action/resource. |
| **Control readiness evidence** | Independent checker, alerts/monitoring, JIT settings. | Controls work properly in all situations. |
| **Execution evidence** | PAM activation or SCIM/API response. | Out-of-scope tokens/sessions and access are blocked. |
| **Usage evidence** | Action/transaction/session logs. | Every action has been reviewed. |
| **Closure evidence** | Readbacks, negative tests, or target authz evidence. | Other legitimate access outside scope remains intact. |

### 22.4. Do Not Expose Full Sensitive Policy Internals to Clients

Users may see "Exception request denied" and a ticket ID. Authorized reviewers see risk/control details. Never return full HR profiles, security thresholds, SoD detection rules, or system-exposing details in public responses.

## 23. SoD Exception KPIs and Alerts

| Metric | Reference Definition | Interpretation Caveat |
| --- | --- | --- |
| **Active SoD exceptions** | Unexpired exceptions per policy, by risk class. | Do not count APPROVED records alone. |
| **Standing high-risk exceptions** | Sensitive exceptions renewed or continuously active. | "Only one record" can cover an entire tenant. |
| **Exceptions without controls** | Exceptions lacking owned/evidenced compensating controls. | Control descriptions do not prove operation. |
| **Overdue exceptions** | Past expiry while target permissions/sessions remain unverified revoked. | DB expiry alone misses residual access. |
| **Renewal frequency** | Renewals per rule/beneficiary. | Repeated renewals signal role-design failure. |
| **Independent approval violations** | Self-approvals/authority conflicts caught. | Two accounts of one person are not two reviewers. |
| **Control failures during active grants** | Instances where monitoring/dual control dropped out. | Exceptions are not safe by default. |
| **Actual SoD violation incidents** | Real conflicting actions detected. | Look beyond assigned roles alone. |
| **Revocation latency** | From deadline/JML cutoff until target effective access ends. | Never measure to ticket closure. |
| **Exception re-grants** | Conflicting access reappearing post-revoke. | May reflect dynamic groups or stale workflows. |
| **Workload exception owner coverage** | Non-human exceptions with active service owners. | Human owner departure does not cancel job need. |
| **Compensating-control effectiveness** | Controls executed, verified, and anomalies resolved per SLA. | Populated logs do not mean reviewers read them. |

No universal exception threshold fits every organization. Tier limits by **permission impact, data sensitivity, scope, duration, likelihood, and risk-governance policy**.

### 23.1. Alerts to Trigger

- Expired exception where grants/tokens/sessions still permit actions.
- An approver equals the beneficiary or shares the same person identity.
- Exception scope or roles expanded post-approval without re-approval.
- SoD rule changes introducing new conflicts outside old exception bounds.
- Compensating control drops signals/logs or its owner leaves (Leaver).
- JIT/PAM roles outlast deadlines or get reactivated by old jobs.
- Exception holder transfers departments yet remains active.
- Workload with an exception loses owner or business purpose.
- Revoked access is re-granted by dynamic groups/automation.
- Actions executed under an exception lack independent review.

## 24. Case Study A — Small Finance Team

**Context:** A branch has one accountant preparing vouchers while the usual approver is away. The system has `PaymentCreator` and `PaymentApprover` roles; policy forbids one person from **creating and self-approving the same payment**.

### 24.1. Dangerous Approach

Assign both roles and disable the maker–checker rule for the entire user for 30 days. That lets them create and approve any payment without independent review. **Invalid if transaction SoD is mandatory**; even if not strictly banned, residual risk is extremely high.

### 24.2. Preferred Approach

- The accountant continues **creating vouchers**.
- Designate an **authorized remote approver** in another unit to approve.
- Route approval tasks through an authenticated, audited workflow.
- Enforce value/tenant caps and creator ≠ approver checks.
- If temporary access to another technical role is needed, request an exception solely for that **narrow operational role/path**, never disabling the transaction checker.

### 24.3. If Policy Permits Role-Assignment Exceptions

Where holding both roles cannot be avoided yet an **independent final approver** exists:
- Request a branch-scoped, time-bound SSD exception.
- Risk/control owners assess and approve.
- The application **still enforces transaction maker–checker checks**.
- Increase monitoring and independent daily reconciliation.
- At expiry, revoke excess roles and check actual permissions.

**Lesson:** An **assignment-level** exception is never a **transaction-level** exception, and post-transaction audit never equates to pre-transaction independent approval when policy mandates prevention.

## 25. Case Study B — DevOps Production Recovery

**Context:** An engineer can edit configurations, while production releases require someone else's approval. During an incident, the usual checker is unavailable.

### 25.1. Conflict Identification

- Action A: `config:change`.
- Action B: `release:approve` or `deployment:execute`.
- Resource: one specific production service.
- Duration: 45-minute incident window.
- Affected users: service customers, high sensitivity.

### 25.2. Controlled Approach

1. Use an **approved** rollback-capable runbook/pipeline.
2. Assign an **independent observer** via on-call escalation, if available.
3. Scope JIT to `service:restart` or the minimal action required for recovery.
4. Bind incident ID, change diff, environment, and MFA/session requirements.
5. Capture independent logs, alerts, and post-incident review.
6. When the incident closes or validUntil arrives, revoke permissions and sessions/tokens.
7. Reconcile grants outside PAM to eliminate residual access.

If policy permits zero exceptions for release approval, use an **emergency change with an independent authorized party** or another rule-compliant path—never disable branch protection/logging to ship faster.

### 25.3. Never Leave Exceptions Behind Post-Emergency

Once the incident closes, JIT access need not last until shift end if policy ties expiry to the ticket. Revoke and verify **out-of-scope/out-of-window actions are blocked**.

## 26. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating "Manager Approved" as waiving all SoD. | Skips risk owners/independent controls. | Route and authorize by conflict/risk. |
| Requester sets `risk=LOW` themselves. | Downgrades controls easily. | Compute risk from authoritative policies/catalogs. |
| Beneficiary uses second admin account to self-approve. | Hidden self-approval. | Person-level identity binding. |
| Approving indefinite exceptions. | Standing SoD violations. | Expiration, owners, renewal reviews. |
| Granting full admin role when one action suffices. | Out-of-scope permissions. | JEA/JIT and RBAC/ABAC resource controls. |
| Turning off SoD tenant-wide for one user's task. | Exposes all other users. | Bind exceptions to identity/action/resource/time. |
| Writing "monitor logs" with no reviewer. | Unoperated detective control. | Owner, schedule, evidence, failure response. |
| Substituting post-event logs for pre-transaction approval. | Damaging transactions already complete. | Preventive independent approval or denial. |
| Ignoring role hierarchies. | Misses indirect conflicts. | Effective permission closure. |
| Checking IdP groups only, missing app direct grants. | Targets keep conflicting access. | Target grant-path reconciliation. |
| Treating SCIM PATCH success as exception ended. | Tokens/PAM sessions/local accounts remain. | Session/token and effective-access verification. |
| Exceptions stay active after Mover/Leaver. | Ungrounded residual access. | Event-driven revalidation/revocation. |
| `validUntil` passes without target revocation. | Expired "on paper only." | Enforced expiry and readback. |
| Renewing by editing date field. | Bypasses independent approval. | New version/re-approval/decision history. |
| Workload owner leaves while bot lacks steward. | Orphaned exceptions and secret exposure. | Owner handover, credential review. |
| Auto-approving when approvers fail to respond. | Fail-open for privileges. | Governed escalation/alternates/break-glass. |
| Disabling MFA/logging in emergencies. | Loss of control and accountability. | Independent narrow emergency policies. |
| Closing tickets when registry reads `EXPIRED`. | Actual access persists. | Target revocation + verification evidence. |
| Assuming every SoD conflict is internally waivable. | Breaches mandatory constraints. | Check non-waivable rules and deny if needed. |
| Deleting workload accounts when human owner leaves. | Operational outage. | Revoke personal access, hand over, review workload scope. |

## 27. Checklist for Designing and Operating SoD Exceptions

### 27.1. Pre-Approval

- [ ] Verify beneficiary, IAM identity, target accounts, and tenant.
- [ ] SoD rule has ID/version, owner, and clear semantics: SSD, DSD, transaction, or administrative.
- [ ] Analyze **effective permissions** across role hierarchies, groups, direct grants, JIT, and scopes.
- [ ] Confirm clearly **whether waivable under policy/law**.
- [ ] Evaluate splitting people, splitting duties, fixing roles, or JEA.
- [ ] Confirm business need and HR/JML data remain current.
- [ ] Record risk rating, residual risk, and authorized risk owner.
- [ ] Exception specifies minimal **action/resource/tenant/time** and purpose/ticket.
- [ ] Compensating controls classify preventive/detective, with owners, evidence, and failure behavior.
- [ ] Approvers are independent; no self-approval via alternate accounts.
- [ ] Request snapshot and policy version are explicit; material edits require re-approval.

### 27.2. At Execution

- [ ] Revalidate account state, JML, role conflicts, and approval version.
- [ ] Controls are active and monitoring has recipients.
- [ ] Provision/activate via source of authority without exceeding scope.
- [ ] IdP/SSO/MFA and target RBAC/ABAC enforcement match semantics.
- [ ] SCIM used strictly within target capability; do not assume native SoD exception schemas.
- [ ] PAM/JIT/credentials/sessions bounded to approved duration.
- [ ] Target readback shows exact roles/actions/resources granted.
- [ ] Audit covers requester, approver, executor, and independent reviewer.
- [ ] Races/timeouts/retries cannot duplicate grants or activate superseded requests.

### 27.3. At Expiry, Mover, or Leaver

- [ ] At `validUntil` or loss of business basis, revoke immediately without waiting for quarterly reviews.
- [ ] Remove scoped roles/groups/direct grants and PAM eligibility/activations.
- [ ] Check local accounts, sessions, access/refresh tokens, PATs/API keys/SSH credentials.
- [ ] Reconcile effective permissions, ABAC conditions, and indirect paths.
- [ ] Safe negative tests or target evidence prove conflicting actions are blocked.
- [ ] If access still works, set `REMEDIATION_REQUIRED` with owner and SLA.
- [ ] For workloads, inspect owner/credential lifecycles separately; do not kill valid services blindly.
- [ ] Mark `VERIFIED_CLOSED` only once closure evidence passes criteria.
- [ ] Renewals require new decisions/versions rather than direct expiration edits.

## 28. Practice Exercises

### 28.1. Exercise A — SSD and Role Hierarchies

User Lan holds only `FinanceSuperUser`, yet that role inherits `PaymentCreator` and `PaymentApprover`. The SoD engine scans only direct roles and misses the conflict. Describe how to compute permission closure and decide whether to **fix role design** or evaluate an exception.

### 28.2. Exercise B — Exceptions Do Not Break Maker–Checker

Someone received an approved exception to hold `PaymentCreator` and `PaymentApprover`. They create a payout and try to self-approve it. Explain why an assignment exception does not authorize that transaction, and propose independent approval checks.

### 28.3. Exercise C — Approval Timeout

The Security reviewer fails to respond after 60 minutes. A developer proposes self-approving due to an urgent incident. Design an escalation/alternate-approver or emergency flow preserving SoD, and explain fail-open risks.

### 28.4. Exercise D — Stale Token Past Expiry

A JIT exception for `service:restart` expired at 10:45, yet an access token still calls the API at 11:00. Why does an `EXPIRED` record fail `VERIFIED_CLOSED`? Which PEP/session/token/readback steps are needed?

### 28.5. Exercise E — Mover Holding Two Duties

Lan transfers from Operations to Finance and is assigned to support Operations for 7 more days. Design **narrow roles, scopes, expiry, SoD review, and target verification** instead of retaining `OpsGlobalAdmin` for 90 days.

### 28.6. Exercise F — Leaver With Unexpired Exception

HRIS confirms Leaver on Dec 5, yet an exception has `validUntil=Dec 31`. Which systems must trigger revocation? Why must `validUntil` never override lifecycle events, and which access paths must be checked?

### 28.7. Exercise G — Self-Approving Workload Pipeline

A pipeline builds, approves releases, and deploys to production. The owner claims "bots aren't people, so SoD doesn't apply." Analyze the conflict and design separate identities, approval authority, and credential scopes.

### 28.8. Exercise H — Logging-Only Compensating Control

An exception permits self-approving payments and requires "end-of-day log review." Who must review logs? What happens if funds are unrecoverable? When must the exception be denied or preventive independent approval mandated?

### 28.9. Exercise I — Scope Changed Post-Approval

The risk owner approves a 45-minute exception on `cluster-vn-2`. Afterwards an operator edits scope to `all-clusters` in the UI. Which request fields must be versioned and why must prior approvals be invalidated/reassessed?

### 28.10. Exercise J — Measuring Exception Register Quality

A dashboard reports 100% of requests decided, yet 15 expired exceptions keep active tokens, 8 lack control owners, and 3 were self-signed by beneficiaries using admin accounts. Can this be called 100% compliance? Propose KPIs for **approval quality, control readiness, expiry/revocation, independence, and residual access**.

**Key Takeaway:** **SoD exception approval** is not a shortcut to turn off segregation controls for fast provisioning. Exceptions are valid only when **law/policy permits**, backed by **business need, independent risk owner, minimal scope/time, enforced compensating controls, and execution evidence**; distinguish SSD, DSD, transaction-level, and administrative SoD. In IAM **Joiner–Mover–Leaver**, exceptions must connect with **IdP/SSO, SCIM, RBAC/ABAC, PAM/JIT, credential/session management, audit, and reconciliation**. Only when **conflicting access is unusable outside permitted bounds**, backed by **target readback and verification**, is an exception genuinely closed.
