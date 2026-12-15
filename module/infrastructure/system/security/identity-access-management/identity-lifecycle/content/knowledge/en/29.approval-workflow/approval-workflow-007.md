# Separation of Duties in Approval Workflows: Separating Accountability When Approving IAM Access

An employee submits a request for production administrative privileges, then uses their own manager account to approve it. Another administrator might create a fake employee account, approve permissions, and provision access to that account themselves. In a payment system, one person both creates a vendor and approves payment transactions for that very vendor. These scenarios share one flaw: **an individual or interest group can control all the steps meant to check one another**.

**Separation of duties (SoD)** is a security and internal control principle preventing any single subject from initiating, approving, completing, and concealing an entire sensitive activity on their own. Within the **approval workflow** of an **Identity and Access Management (IAM)** system, SoD prevents **self-approval, over-authority grants, conflicting permission combinations, and bypassing independent review**.

This lesson belongs to the **Approval workflow** chapter, topic **Separation of duties**, in module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`. The module focuses on the **Joiner–Mover–Leaver (JML)** identity lifecycle: verification, account creation and access provisioning, role changes, reviews, and revocation; while connecting **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and minimizing residual access**.

After this lesson, learners will be able to:

- Distinguish **procedural SoD**, **Static SoD (SSD)**, **Dynamic SoD (DSD)**, and **four-eyes/maker-checker** mechanisms.
- Accurately identify roles: **requester, beneficiary, sponsor, manager, resource owner, approver, executor, and auditor**, even when one person holds multiple accounts.
- Model **conflicting-permission matrices**, evaluate **effective entitlements**, and detect self-approval or conflicts of interest.
- Design multi-step approval flows, **controlled delegation, decision-time re-evaluation, and execution controls**.
- Apply SoD across **Joiner, Mover, Leaver**, manager changes, **PAM/JIT**, break-glass, and service accounts.
- Trace decisions across **HRIS/IGA/IdP/SSO/SCIM/applications**, monitor provisioning errors, and verify effective permissions.

## 1. What Problem Does SoD Solve in IAM Approvals?

A typical approval workflow may consist of:

1. User or system creates an **access request**.
2. Manager confirms the **business need**.
3. Application/data owner confirms the **access scope**.
4. IAM/Security checks **eligibility, SoD, and risk**.
5. Connector executes **grant/revoke** on the target system.
6. System reads back permissions and stores **audit evidence**.

If one person can control all steps, the organization cannot guarantee independent scrutiny. SoD sets **boundaries among the proposer, approver, executor, and reconciler**, matched to risk level.

### 1.1. Primary Objectives

| Objective | Meaning in IAM | Example |
| --- | --- | --- |
| **Prevent self-granting** | Beneficiaries cannot legitimize their own requests. | Admins do not self-approve their own admin roles. |
| **Prevent conflicting permission sets** | Do not let one person control two incompatible business steps. | Creating a vendor and approving payments to that same vendor. |
| **Protect the approval flow** | Approvers must be independent, authorized, and use fresh data. | Data owners approve sensitive data access. |
| **Restrict executors** | Connector operator rights must not become self-approval rights. | Service principals execute approved requests only. |
| **Traceability and exception detection** | Can prove who proposed, who decided, who executed. | Audits distinguish actor from beneficiary. |
| **Reduce residual privileges** | JML changes must re-evaluate old permissions and approvals. | Movers drop permissions from prior departments. |

**SoD does not replace least privilege.** Someone with few rights who holds two conflicting permissions still poses risk; conversely, splitting duties between two people where each holds tenant-wide admin is not a minimal design either.

## 2. Distinguishing SoD, Four-Eyes, Dual Control, and Approval

| Concept | Mechanism | Key point to watch |
| --- | --- | --- |
| **Separation of duties** | Separates conflicting duties or permissions per policy. | Can apply to assignments, sessions, and transactions. |
| **Four-eyes / maker-checker** | One person executes/proposes; another independent person checks or approves. | Two accounts belonging to one person **are not** two independent pairs of eyes. |
| **Dual control** | A sensitive action requires participation of at least two authorized actors. | May require two approvals/conditions prior to action. |
| **Multi-level approval** | Request passes through multiple tiers or owners. | Multiple steps do not ensure independence if one person approves every step. |
| **Least privilege** | Each principal gets only necessary rights within valid scope/duration. | Must combine with SoD to limit permission combinations. |
| **Access review** | Reviews whether existing access remains needed and valid. | Does not inspect only initial approval tickets. |
| **PAM/JIT** | Privileges activated by time/session or task. | Eligible activation rights also require SoD and review. |

**Do not equate the number of "Approve" clicks with independence.** If the requester creates the request, uses a secondary account to approve, and a third account to execute, the entire workflow may still be controlled by one person.

## 3. Three Key Types of SoD

### 3.1. Static Separation of Duties (SSD)

**SSD** restricts **assigning conflicting roles/permissions to the same subject**, regardless of whether they are used simultaneously.

Example policy:

~~~text
CONFLICT:
    role("vendor-creator")
    AND role("vendor-payment-approver")
    WITHIN same financial scope

=> Do not grant the second role while the first role remains active.
~~~

In some models, a conflict applies **only within the same data/unit scope**. Someone creating vendors in Company A and approving payments in Company B may be evaluated differently by policy than someone holding both rights in the same company. Model scope explicitly rather than comparing role names alone.

### 3.2. Dynamic Separation of Duties (DSD)

**DSD** may allow one person to **be eligible for multiple roles**, while restricting **which roles can be activated or used simultaneously** within a session, task, or transaction.

For example, an employee is trained for two duties and authorized to cover two different shifts, yet cannot both **create** and **approve** the same payment. The system must check **transaction ID, prior step actor, active permissions, and policy conditions at operation time**.

**Not every application supports DSD at the session layer.** If an app only uses static RBAC groups, enforce controls in the workflow or transactional authorization; assigning two groups alone does not create dynamic SoD.

### 3.3. Procedural SoD – Separating Duties in the Process

Beyond SSD/DSD, the approval workflow must prevent one person from performing conflicting stages:

~~~text
maker      = initiator of the change
checker    = independent reviewer / approver
executor   = person or system applying the change
verifier   = party verifying target state

Requirements:
    checker must not be maker/beneficiary
    checker must hold valid authority
    executor executes only currently valid APPROVED decisions
    verifier must not rely solely on executor's self-attestation
~~~

For example: a helpdesk operator can enter request details, yet should not self-approve **MFA resets** or **granting admin roles** to themselves or any account they control.

### 3.4. Comparison

| Pattern | What problem it prevents | Where enforced |
| --- | --- | --- |
| **SSD** | Simultaneously holding conflicting rights. | IGA/RBAC assignment engine. |
| **DSD** | Using/activating conflicting rights within the same session/transaction. | Session manager, application, transaction engine. |
| **Procedural SoD** | Self-proposing, self-approving, and self-executing sensitive changes. | Workflow engine, approval policy, audit. |
| **Independent verification** | Workflow claiming access was revoked/granted without evidence. | Reconciliation, target provider state checks. |

High-risk systems typically require **combining multiple layers**, rather than picking one layer to replace all others.

## 4. Actors in an Approval Workflow

| Workflow role | Responsibility | Relationship to check |
| --- | --- | --- |
| **Requester** | Person or system initiating the request. | Are they requesting access for themselves? |
| **Beneficiary / target subject** | Subject receiving or losing access. | Who are they at the Person/Engagement level, not just account? |
| **Sponsor / manager** | Confirms relationship and business need. | Are they still the valid manager at approval time? |
| **Application owner** | Accountable for application permissions. | Do they hold authority over that specific role and environment? |
| **Data/resource owner** | Evaluates accessed data scope. | Do they actually own the requested resource/tenant? |
| **Security/SoD reviewer** | Evaluates conflicts, risk, and added controls. | Are they independent and not benefiting themselves? |
| **Approver** | Makes the decision accepted by the workflow. | Do they have authority and no improper delegation? |
| **Executor / provisioner** | Performs grant/revoke on the target system. | Executes strictly the approved request and scope. |
| **Verifier / reconciler** | Reads back target state and compares expected/actual. | Is evidence independent of the request? |
| **Auditor** | Reviews controls and evidence. | Must not substitute for business approval roles. |

One person may hold multiple **non-conflicting** responsibilities; SoD does not mandate a separate employee for every role. However, conflicting duty pairs must be defined and enforced by policy.

### 4.1. Actor Differs from Beneficiary

For example, a manager submits a request for a new hire:

~~~text
Requester:     manager-A
Beneficiary:   employee-B
Approver:      data-owner-C
Executor:      scim-connector-D (service principal)
Verifier:      reconciliation-service-E
~~~

**Requester = Manager** is not automatically an SoD violation. **Approver = Beneficiary** on a sensitive request likely is. Clearly distinguish **who performs the action**, **who receives access**, **who benefits**, and **who holds authority**.

### 4.2. One Person with Multiple Accounts

Example:

~~~text
PersonID: P-1042
    ├── user account: an@example.test
    ├── privileged account: an-admin@example.test
    └── secondary account: an-breakfix@example.test
~~~

If the regular account submits the request and the same Person's admin account approves, the system must recognize **the same subject**, refusing to accept them simply because account IDs differ.

For service accounts, identify the **owner/workload** and who controls the principal. One person controlling both a requester bot and an auto-approval rule can likewise create a substantive conflict.

## 5. Trust Boundaries: Decisions Must Not Rely on Self-Asserted Fields

An insecure workflow might accept a payload:

~~~json
{
  "requesterId": "employee-1042",
  "approverId": "data-owner-2088",
  "role": "production-admin",
  "approved": true
}
~~~

If the API trusts client-supplied `approved=true` or `approverId`, SoD exists only in the UI. **The server must authenticate the actor, resolve valid reviewers from authoritative sources, and record approval decisions through protected endpoints**.

Fields to bind:

- **Authenticated actor:** principal authenticated by IdP/API, linked to exact subject/tenant.
- **Beneficiary identity:** target human or workload resolved by durable ID.
- **Requested entitlement:** exact catalog role/permission, scope, and timeframe.
- **Approval authority:** determined from policy and current owners, never arbitrarily picked by the requester.
- **Decision evidence:** real approver, timestamp, request version, and approved action.
- **Execution authorization:** connector uses only valid decisions for the exact target/version.
- **Final verification:** actual application state, not merely workflow status.

**A valid JWT or SAML assertion verifies login details per issuer and validation rules**; it does not prove that person is allowed to approve **that specific request** if approver rights changed.

## 6. Workflow Model with SoD and Checkpoints

~~~mermaid
flowchart TD
    A["JML Source / User access request"] --> B["Authenticate actor + resolve beneficiary<br/>Person/Engagement/Workload"]
    B --> C["Look up role catalog, scope,<br/>risk tier, and SoD policy"]
    C --> D{"Eligibility / SSD<br/>valid?"}
    D -->|"No"| X["Reject or exception review"]
    D -->|"Yes"| E["Resolve authorized approver<br/>no self-approval"]
    E --> F["Business / data-owner approval<br/>ordered and independent"]
    F --> G{"Approvals sufficient?"}
    G -->|"No"| X
    G -->|"Yes"| H["Revalidate policy, subject,<br/>effectiveAt, and request version"]
    H --> I{"Still valid?"}
    I -->|"No"| X
    I -->|"Yes"| J["Provision / revoke via<br/>IdP, SCIM, PAM, app API"]
    J --> K["Readback and check<br/>effective access"]
    K --> L{"Verified?"}
    L -->|"No"| M["Exception with owner,<br/>risk, deadline"]
    M --> K
    L -->|"Yes"| N["Audit + review / expiry schedule"]
~~~

**The diagram illustrates a logical flow**, without forcing every request to have identical step counts. Baseline permissions pre-approved by policy may use **prior policy approval**, whereas special permissions require separate owner and security reviews.

### 6.1. SoD Checkpoints Do Not Occur Only at Request Start

A request valid when opened may become invalid by approval or execution time:

- Manager changed.
- Beneficiary underwent Mover/Leaver.
- Reviewer transferred roles or got locked.
- Role permission set expanded.
- A conflicting role was granted while the request sat pending.
- Resource scope or data classification changed.

Therefore check **at request creation, at critical decision points, and right before provisioning**; high-risk permissions may need additional usage-time checks.

## 7. Designing an SoD Matrix for Conflicting Permissions

### 7.1. From Business Operations to Technical Permissions

An SoD matrix must map **business activities** to **actual roles/permissions**:

| Business domain | Permission A | Permission B | Potential conflict |
| --- | --- | --- | --- |
| **Procure-to-pay** | Create or edit vendors. | Approve payments to vendors. | Creating fake payees and paying oneself. |
| **Payroll** | Edit payroll bank details. | Approve payroll runs. | Redirecting funds without independent checks. |
| **Identity administration** | Create users / reset authenticators. | Self-assign admin or approve grants. | Creating unauthorized identities/access paths. |
| **CI/CD production** | Modify source / pipeline artifacts. | Bypass release gates or approve deployment. | Pushing unreviewed code to production. |
| **Secrets management** | Read/rotate secrets. | Edit access policy or delete audits. | Stealing credentials and hiding trails. |
| **Data governance** | Lower data classification. | Self-approve data export access. | Bypassing data security limits. |

Two permissions appearing together need not always be banned. Define **resource scope, tenant, environment, transaction value, beneficiary relationships, and compensating controls**. Policies are approved by authorized owners.

### 7.2. Rule Model

A rule may include:

~~~yaml
# Illustrative internal policy, not a standard IAM YAML spec.
conflictId: SOD-PAYMENT-001
description: "Cannot both create vendors and approve disbursements in the same scope"
type: STATIC_AND_TRANSACTIONAL
permissionA: vendor.create
permissionB: payment.approve
scopeMatch:
  - tenantId
  - businessUnitId
subjectMatch: canonicalPersonId
condition:
  sameVendorOrTransaction: true
severity: CRITICAL
decision: DENY_OR_INDEPENDENT_EXCEPTION
ownerTeam: finance-controls
policyVersion: 5
~~~

Values are **design examples**, not immediately executable rules. For transactional SoD, inspect history for **the same transaction/vendor**, not just role assignment. If exceptions are allowed, require independent approval, time limits, and detection mechanisms.

### 7.3. Conflict Matrices Must Be Governed Like Policy

Each rule needs:

- **Business rationale**, risk owner, and severity.
- **Canonical permission/role IDs**, scope conditions.
- **SSD/DSD/procedural type** and enforcement points.
- **Exception policy**, authorized approver, validity window.
- **Version, effective date, and review cadence**.
- **Impact on existing assignments** when roles or policies change.

Never allow technical teams to arbitrarily delete conflict rules just to clear provisioning tickets.

## 8. Computing Effective Entitlements Before Checking SoD

**Direct roles** do not always represent actual permissions:

~~~text
Employee A
  ├── Role: finance-reader
  ├── Directory Group: operations-support
  │      └── Nested Group: privileged-approvers
  ├── SaaS direct grant: payment-approver
  ├── Cloud role: permission to assign roles
  └── JIT eligibility: activate production-admin
~~~

Inspecting only `Role = finance-reader` misses **payment approval rights**, inherited admin rights, or the ability to self-activate admin.

### 8.1. Permission Sources to Evaluate

| Source | Mechanism | SoD risk |
| --- | --- | --- |
| **RBAC direct role** | Direct role assignment. | Explicit conflicting rights. |
| **Role hierarchy** | Inherited permissions from parent/child roles. | Indirect conflicts invisible in direct roles. |
| **Nested/dynamic groups** | Indirect group membership or attribute-computed groups. | Permissions emerging via group/attribute structure. |
| **ABAC** | Access by department, scope, resource, and time. | Conflict may exist solely on the same resource. |
| **Local app role** | Assigned directly inside SaaS/DB. | Outside IdP group visibility. |
| **PAM/JIT eligibility** | Ability to activate privileged roles. | Reviewers must see eligible rights, not just active sessions. |
| **Delegation** | Someone else delegates approval rights. | Beneficiary might gain authority to approve own requests. |
| **Credential/secret access** | Reading PATs, keys, or stronger account passwords. | Ability to impersonate others, bypassing human SoD. |

### 8.2. Privilege Escalation Paths

A principal might lack an admin role today yet hold rights to **edit role mappings, alter approval policies, mint API tokens, or assume roles**. Those are escalation paths requiring analysis—never assume safety just because the role name lacks the word "admin."

When evaluating SoD, understand **effective execution rights, activation conditions, and delegation/granting capabilities** within system boundaries. Permission tests must run in authorized environments, avoiding destructive self-tests.

## 9. Selecting the Right Reviewer at the Right Time

### 9.1. Separating Business-Need Confirmers from Permission Owners

A manager usually knows which duties an employee has, while **application/data owners** understand which permissions a role grants. For sensitive roles, workflows may require:

1. **Manager/sponsor approval:** confirms business need.
2. **Application/data owner approval:** confirms role, scope, and resource.
3. **Security/IGA policy:** checks SoD, data sensitivity, and privilege conditions.

Sometimes baseline roles can be granted via **pre-approved birthright policies**, rather than routing individual requests to many reviewers. Yet automation still requires catalogs, owners, and review schedules.

### 9.2. Verifying Real Authority

Reviewers must:

- Hold a **trusted subject ID**, active account, and appropriate authentication conditions.
- Not be the **beneficiary/requester** or a principal controlled by the beneficiary when rules forbid.
- Hold authority over the **specific application, role, tenant, and resource scope**.
- Not hold a **conflict of interest** per policy.
- Be resolved from **current management/owner structures** at decision time.
- Never use shared credentials that obscure who actually approved.

**A notification email labeled "manager" is not proof of approval authority.** Verify reporting sources, owner catalogs, and authorization at the decision endpoint.

## 10. Preventing Self-Approval Across Identity Tiers

A naive rule:

~~~text
if approver.accountId == beneficiary.accountId:
    reject
~~~

**Is insufficient** because the same person can hold multiple accounts, including privileged accounts and accounts across different IdPs.

Compare at the appropriate level:

~~~text
beneficiaryPerson = resolveCanonicalPerson(beneficiaryAccount)
requesterPerson   = resolveCanonicalPerson(requesterAccount)
approverPerson    = resolveCanonicalPerson(approverAccount)

if approverPerson == beneficiaryPerson:
    DENY self-approval

if approverPerson == requesterPerson AND policy.requiresDifferentMakerChecker:
    DENY maker-checker conflict
~~~

This is **illustrative pseudocode**, not account-access guidance. When `Person`/`Engagement` resolution is uncertain, route to verification instead of assuming two distinct account IDs belong to two independent people.

### 10.1. Proxies, Delegation, and Account Owners

A manager might delegate approvals to a subordinate. If that subordinate requests access and simultaneously becomes a delegate able to approve that very request, SoD breaks even if the system logs the source as "manager delegated."

Store **delegator, delegate, authorization source, permission scope, validity period, and each actual action taken by the delegate**, then evaluate SoD on **the decision executor** and **the potential beneficiary**.

### 10.2. Shared Accounts

With shared admin accounts, systems struggle to prove which individual clicked Approve unless sessions/checkouts bind to **named identities**. Avoid using shared accounts as reviewers for sensitive changes; if operationally unavoidable, enforce dedicated identification/controls and risk-acceptance policies.

## 11. Delegation, Absent Approvers, and Escalation

Real operations encounter managers on leave, departed data owners, unresponsive approvers, or breached SLAs. **Missing an approver must never turn into "auto-approve"** for sensitive permissions.

### 11.1. Valid Delegation

| Delegation attribute | What must be recorded |
| --- | --- |
| **delegatorId** | Who holds original authority? |
| **delegateId** | Who is the authorized delegate? |
| **approvalScope** | Which request types, apps, roles, and tenants are permitted. |
| **effectiveAt / expiresAt** | From when until when? |
| **reason / approvalRef** | Rationale and authorization evidence. |
| **canRedelegate** | Is sub-delegation permitted under policy? |
| **sodConstraints** | Under what conditions is the delegate disallowed from deciding? |
| **revocationPolicy** | When delegator/employee undergoes Mover/Leaver, does authority persist? |

### 11.2. Safe Escalation

When overdue:

1. Send reminders without altering approval state.
2. Check whether the current approver still holds authority.
3. Select an alternate reviewer per **approved delegation/escalation matrix**, never chosen by the requester.
4. Recheck self-approval, reporting relationship, and SoD for the escalation target.
5. For high-risk permissions, require an equivalent authority tier instead of skipping steps.
6. Audit the reroute and rationale.

**An overdue SLA is an operational issue, not implicit proof that the request is approved**.

## 12. Role Catalog and Attributes Used in Decisions

A request must reference a role/permission in a **governed catalog**, including:

| Attribute | Purpose |
| --- | --- |
| **roleId / permissionSet** | Know exact functions and effective permissions. |
| **roleOwner / dataOwner** | Determine who holds approval authority. |
| **scope** | Tenant, resource, project, environment. |
| **riskTier** | Determine approval route and step-up. |
| **eligibility** | Worker type, department, contract, owner, and status. |
| **sodRules** | Role and workflow conflicts. |
| **approvalPolicy** | Who approves, order, independent count. |
| **maxDuration** | Maximum allowed access duration. |
| **provisioningMapping** | SCIM Group, app API, IdP group, or PAM entitlement. |
| **version / effectiveAt** | Track role permission edits and effective timestamps. |

**At approval time, it must be clear which permissions the role grants**. If a role definition changes after request creation, approving against a stale snapshot could authorize broader rights than the reviewer intended.

### 12.1. Role Definition Changes

Suppose `finance-reader` originally allowed only viewing reports, and was later modified to add bulk data export. Existing assignments could silently gain expanded permissions without a new request.

Require:

- Change control over permission-to-role assignments.
- Impact analysis on existing holders and related SoD rules.
- Authorized reviewers/owners to approve modifications.
- Role versioning and recertification triggers upon major changes.
- Policy update mechanisms and post-deployment target checks.

## 13. Data Conditions: HRIS, IdP, IGA, Owner, and Effective Time

SoD decisions rely on data across multiple systems. Distinguish:

| Data | Common authoritative source | Risk |
| --- | --- | --- |
| **Person/Engagement/workerType** | HRIS/contract and identity proofing. | Identity collisions, rehires, ineligible accounts. |
| **Department, manager** | Designated HRIS/org master. | Stale approval routes post-Mover. |
| **Role eligibility** | IGA and role catalog policies. | Transferred employees still eligible via stale cache. |
| **Application/data owner** | Business catalog with designated owners. | Requests approved by someone no longer managing the resource. |
| **Current assignments** | IGA + directory + app/cloud/PAM actuals. | SSD missing direct/nested entitlements. |
| **Approval delegation** | Workflow/delegation registry. | Delegate approving out-of-scope or expired. |
| **Session authentication** | IdP/MFA/session authority. | Shared/expired sessions granting improper approvals. |
| **Resource scope/classification** | Data/resource governance. | Approving rights on wrong tenant or sensitive data. |

**The source supplying an attribute is not necessarily the source owning it**. An IdP claim for department might have synced from HRIS yesterday; a validly signed token does not prove the department is still accurate today.

### 13.1. Timing in Approval Workflows

| Timestamp | Meaning |
| --- | --- |
| **requestedAt** | When the request was created. |
| **reviewStartedAt** | When the reviewer was assigned and received data. |
| **decisionAt** | When approval/rejection was confirmed. |
| **effectiveAt** | When access is permitted to take business effect. |
| **expiresAt** | When access must expire or be re-approved. |
| **sourceVersionAtDecision** | JML/role data version used by the approver. |
| **provisionedAt** | When the target system recorded the command. |
| **verifiedAt** | When actual permissions were read back and verified. |

**Do not conflate `requestedAt` with `effectiveAt`**. Users may request permissions prior to their start date, yet actual activation must rely on authoritative sources and role rules.

## 14. Joiner: SoD in Identity Creation and Initial Provisioning

### 14.1. Risk of Creating Profiles and Self-Granting Access

An operator might create users in the directory. If they also hold rights to self-approve admin roles and provision access, they could create a hard-to-detect identity and abuse it.

In Joiner, separate:

1. **HRIS/HR or sponsor** confirms the person and employment relationship.
2. **IAM/IGA** runs deduplication and identity proofing, creating the canonical subject.
3. **Role catalog/policy** governs automatic birthright roles.
4. **Independent owner** approves sensitive permissions beyond baseline.
5. **Connector** provisions access only from verified decisions.
6. **Reconciliation** verifies actuals and flags out-of-workflow permissions.

### 14.2. Preboarding

If start date is Dec 01, accounts may be pre-provisioned earlier. That does not mean admin roles are usable upon account creation. **`activationAt`, approval, and eligibility** must be checked separately. If preboarding requires accessing onboarding materials, use a dedicated narrow-scoped role.

### 14.3. Does Birthright Need Approval?

Baseline access may be auto-granted based on policies pre-approved by owners/Security. This is **policy-level approval**, not "uncontrolled access." Sensitive roles or conflicting rights still require **specific request flows and SoD evaluation**.

## 15. Mover: Changing Manager, Department, and Approval Paths

Mover creates two simultaneous changes:

- **Beneficiary access:** old roles may lose validity; new roles need approval.
- **Approval route:** manager, data owner, project sponsor, or reviewer may change.

### 15.1. Example: Manager Changes While Request Is Pending

~~~text
09:00  An submits request for data-export.
09:02  Workflow identifies old manager M1.
10:00  HRIS records An transferring departments; new manager M2, effective 10:00.
10:15  M1 opens email and clicks Approve via old link.
~~~

If the workflow trusts only **`managerId` captured at 09:02**, the request can be approved by someone **no longer holding authority**.

Proper policy handling:

1. Check the effective timestamp of the manager change from HRIS.
2. Recheck whether M1 still holds authority to approve at **10:15**.
3. If not, invalidate the old approval link/token, reroute to the right approver, or require re-approval.
4. Revalidate eligibility and resource scope since the department may also have changed.
5. Never auto-approve or skip approval just because manager sync lagged.
6. Record the reroute reason and source data version.

### 15.2. New Grants Must Pair with Old Revocations

Role-based SoD can shift after Mover:

| State | Before Mover | After Mover |
| --- | --- | --- |
| **Job role** | `vendor-creator` | `payment-approver` |
| **Access to revoke** | Unchanged | Old `vendor-creator` (if no longer valid). |
| **New role** | Not granted | `payment-approver` after SoD review. |
| **Risk** | Single function | Both roles active if connector only adds without removing. |

**Granting `payment-approver` without revoking `vendor-creator` can create an SSD conflict**. Mover workflows must inspect all **expected vs. actual entitlements**, including app-local grants, nested groups, and old tokens/sessions.

## 16. Leaver: Revocation and Blocking Old Workflows from Re-Granting

### 16.1. Leaver Requires Immediate Action per Policy

When HRIS/contract confirms engagement termination, IAM must:

1. Block pending requests seeking to grant access to the ended engagement.
2. Revoke roles, groups, direct grants, and still-valid approvals lacking continuing need.
3. Disable IdP/directory accounts, local accounts, and target permissions via SCIM/API.
4. Revoke sessions/tokens, PATs/API keys, and non-SSO credentials as supported.
5. Reassign reviewer/delegation/owner duties to currently authorized personnel.
6. Read back target state; track unrevoked exceptions.

**Never wait for periodic access review cycles** to clean up a Leaver's access once termination is effective.

### 16.2. Old Retries Can Break SoD and Lifecycle

~~~text
10:00  Mover request approved to grant new role.
10:02  SCIM connector times out; uncertain whether command applied.
10:05  HRIS emits immediately effective Leaver.
10:06  IAM starts revoking permissions.
10:10  Worker retries grant from old Mover request.
~~~

If the worker **skips rechecking sources and request version**, it may re-grant access to a departed employee. Require **idempotency, `sourceVersion`/`effectiveAt`, current authoritative state, and reconciliation** before re-running grants.

### 16.3. Reviewers Can Also Be Leavers

When an approver leaves the organization, their pending requests and delegations must be reassigned/locked per policy. **Never keep a Leaver reviewer's account active solely to clear a queue**.

## 17. Rehire, Contractors, and Multiple Engagements

Someone may return under a **new engagement**, or transition from Contractor to Employee. SoD must resolve the **right Person** without reusing all roles/approvals from the prior engagement.

### 17.1. Rehire Scenarios

- Matching email does not suffice to prove identical person; verify authoritative links.
- Once confirmed as the same Person, the **new engagement** must still evaluate current eligibility, roles, and SoD.
- Never auto-restore previously revoked approvals, privileged roles, or credentials.
- Inventory any leftover secondary accounts from prior tenure to prevent conflicting combinations.

### 17.2. Contractors and Sponsors

A Contractor may require an internal sponsor to approve permissions. **Sponsors do not automatically hold authority across all applications**, and must not self-approve requests involving conflicts of interest under policy. Role expirations should align with **contract end dates** and review schedules.

## 18. SoD with PAM, JIT, Privileged Access, and Break-Glass

### 18.1. JIT Does Not Automatically Solve SoD

**Just-in-Time (JIT)** shortens active privilege windows, yet does not stop self-approval if a user can both request and approve elevation.

A sound JIT workflow may require:

1. Strong authentication/step-up per risk.
2. Specific ticket or task justification.
3. Checking **eligible roles** against current job and lifecycle.
4. Independent approvers for high-risk privileges when policy requires.
5. Checking SSD/DSD and session/transaction conflicts.
6. Activating roles solely within approved **scope, duration, and environment**.
7. Session monitoring and audit logging.
8. Revoking roles/sessions upon expiry or Leaver/incident.

### 18.2. PAM Reviewers and Vault Access

An operator permitted to **read secrets from a vault** may execute actions under another principal. Thus, SoD inspection must look beyond named account roles to include **credential retrieval, secret management, privileged session launch, and PAM policy modification rights**.

### 18.3. Break-Glass

Emergencies may require a **break-glass** process to preserve recovery capability when normal workflows are down.

Essential elements:

- Pre-defined usage scenarios and emergency authorities.
- Protected principals/credentials with clear accountability.
- Logging/alerts upon use, paired with independent **post-event review**.
- Time bounds and post-remediation revocation.
- Never use break-glass to bypass SoD for routine requests.

**Emergency exceptions are dedicated control paths**, never disabling SoD entirely without audit.

## 19. Service Accounts, Workloads, and Automated Approvals

SoD applies beyond Employees. A **service principal** may:

- Receive requests via API.
- Create or modify entitlements.
- Run SCIM connectors.
- Grant cloud roles, issue tokens, or manage secrets.

If the same principal can **create requests, mark them approved, and provision arbitrary roles**, that constitutes a severe functional conflict.

### 19.1. Designing Separation of Duties

| Component | Minimum privilege | What it should NOT hold |
| --- | --- | --- |
| **Request service** | Creates requests and records verified actor/beneficiary. | Setting `APPROVED` status on sensitive requests itself. |
| **Policy/approval service** | Checks eligibility, SoD, reviewer authority, records decisions. | Unnecessary direct permission to alter all roles across all apps. |
| **Provisioning connector** | Executes exact approved operation/tenant. | Issuing new approval decisions. |
| **Reconciliation service** | Reads back entitlements and flags drift. | Modifying policies or hiding discrepancies out of process. |
| **Audit/log service** | Stores integrity-protected evidence. | Letting executors arbitrarily alter/delete logs. |

**Technical service separation is insufficient if all services share one omnipotent token**. Segregate identities/credentials, API scopes, environments, secret management, and policy modification rights.

### 19.2. Workload Owners

Service accounts require **`ownerTeam`, `workloadId`, purpose, credential lifecycle, permission scope, and `reviewAt`**. When a human Employee owner leaves, transfer accountability, review shared credentials, and never leave a departed person's account active just to keep connectors running.

### 19.3. Policy-Based Approval

Low-risk changes may be **auto-approved** if they satisfy approved rules verified independently:

~~~text
AUTO_APPROVE only if:
    role belongs to approved birthright catalog
    AND subject engagement ACTIVE
    AND role has no SoD conflict
    AND scope within policy
    AND effectiveAt valid
    AND identity/attribute sources trusted
~~~

Policy automation is not a "fake approver." Require **owners approving policies, versioning, guardrails, and auditing**. Requests falling outside rules must escalate to reviewers or be rejected—never silently loosen rules.

## 20. Approval API, IdP/SSO, and Session Controls

An approver may authenticate via **OIDC/SAML SSO**. Protocols verify identity, yet workflows must still enforce **authorization**:

- Tokens/assertions match expected issuer, audience, signature, expiry, and constraints.
- Callback actor maps to the exact **`subjectId`** and tenant.
- **`approve`** permission applies strictly to assigned request/role/resource scopes.
- Reviewer has not undergone Mover/Leaver and delegation has not expired.
- Approval decisions may require **step-up MFA** for high risk.
- Stale approval URLs must not serve as permanent approval rights.

### 20.1. Avoid Deciding on Stale Tokens/Claims

An IdP token might carry `manager=true` issued before the approver transferred departments. A valid signature does not keep stale claims accurate. For sensitive requests, workflows must check **current manager/resource owner authority** from designated sources.

### 20.2. Binding Decisions to Specific Requests

Approval evidence should bind:

~~~json
{
  "requestId": "access-req-8402",
  "requestVersion": 4,
  "beneficiarySubjectId": "person-1042",
  "targetTenantId": "tenant-a",
  "targetApplicationId": "finance-portal",
  "roleId": "finance-report-exporter",
  "scope": "business-unit-3",
  "expiresAt": "2026-12-31T17:00:00+07:00",
  "decision": "APPROVED",
  "approverSubjectId": "person-2088",
  "decisionAt": "2026-12-01T02:00:00Z",
  "policyVersion": "approval-policy-v7"
}
~~~

The JSON schema above **illustrates internal events**, not a self-securing token. Enforce server-side checks, authority, integrity, expiry, scope, and request state. Never trust a client sending `APPROVED` directly to provisioning APIs.

## 21. SCIM and Post-Approval Verification Points

**SCIM** typically provides User/Group provisioning for applications. An SoD-checked approval decision may add a user to a group, edit attributes, or disable an account.

~~~text
IGA request -> approved SoD-aware decision
   -> connector (SCIM PATCH / Group membership)
   -> provider response
   -> readback User/Group
   -> inspect application role / authorization
   -> VERIFIED or EXCEPTION
~~~

### 21.1. SCIM Is Not a Self-Approval Gate

SCIM defines User/Group operations and **does not replace an approval workflow's SoD policies**. A connector holding a valid bearer token does not mean every PATCH request was approved by the right people for the right rights.

### 21.2. Technical Errors Must Not Drop SoD Checks

| Error | Unsafe reaction | Proper reaction |
| --- | --- | --- |
| **401/403** | Switching to a tenant-wide admin token for convenience. | Check connector credentials/scope and rights per policy. |
| **409 uniqueness** | Deleting existing user and recreating to grant. | Correlate subject and mapping prior to linking. |
| **412 version conflict** | Dropping `If-Match`, forcing overwrite. | Re-read version and compute delta against current state. |
| **429/5xx** | Retrying grants infinitely, skipping verification. | Backoff, retry caps, read back prior state first. |
| **Timeout unknown** | Assuming request failed and blindly re-running. | Query provider state, idempotency, and request version. |
| **Group updated** | Closing ticket immediately. | Check local roles, inherited access, sessions, and actual rights. |

If high-risk permissions fail to revoke on schedule, open an **incident/exception** and evaluate mitigations. Never mark status "completed" just because an intermediary returned 200.

## 22. Consistency, TOCTOU, and Race Conditions

**Time of check to time of use (TOCTOU)** occurs when conditions verified earlier change before use or execution.

### 22.1. Shifting SoD Scenario

~~~text
09:00  A requests payment-approver; currently lacks vendor-creator.
09:01  SoD precheck PASSES.
09:05  Via another request, A receives vendor-creator.
09:10  Manager approves payment-approver.
09:12  Connector assigns payment-approver using stale precheck result.
~~~

Without re-evaluation, A holds **two conflicting permissions** even though the 09:01 check passed.

### 22.2. Race Mitigation Mechanisms

1. **Request versioning** and concurrency-controlled approval states.
2. **Re-evaluating entitlements/SoD right before executing grants**.
3. Using **transactions/locks/optimistic concurrency** where possible to prevent concurrent requests from both slipping past checks.
4. When targets lack cross-app transactions, apply **reconciliation and compensating actions**.
5. Checking current HR/manager sources rather than stale snapshots.
6. Enforcing **idempotency keys** to prevent duplicate retries and out-of-order effects.
7. Recording explicit **`checkedAt`, `approvedAt`, `executedAt`, `verifiedAt`**.

Never rely on a single **SoD check at form submission** while ignoring state shifts during review and execution.

### 22.3. Two Independent Requests Combining into a Conflict

Someone might request Role A and Role B in separate workflows. If each checks before the other is provisioned, both may be approved. Require **atomic/serialized policy decisions or re-evaluation at the execution boundary**, depending on infrastructure, to avoid conflict gaps.

## 23. Exceptions, Compensating Controls, and Risk Acceptance

In small organizations or incident response, ideal human separation may be temporarily impossible. That **does not make SoD optional**; it requires risk-based exception policies.

### 23.1. What a Valid Exception Needs

| Field | Content |
| --- | --- |
| **exceptionId / conflictId** | Which rule is receiving an exception? |
| **businessJustification** | Why is the exception necessary without lower-risk alternatives? |
| **affectedSubject/resource** | Impacted person, tenant, role, transaction. |
| **riskAssessment** | Fraud, data, operational impact, and abuse potential. |
| **approverIndependent** | Who holds authority to accept the exception without benefiting? |
| **compensatingControls** | Monitoring, post-transaction reviews, scope/time limits, dual logs. |
| **effectiveAt / expiresAt** | Until when does the exception exist? |
| **owner / remediationPlan** | Who fixes the root cause and when? |
| **auditEvidence** | Decision and tracking proof. |

### 23.2. Example: Small Operations Team

One staff member must temporarily cover approvals during an emergency shift. If the SoD rule allows an exception, apply:

- Narrow scope to one system or transaction group.
- Limit duration to the shift.
- Require independent supervisor pre-approval or post-review depending on risk.
- Log all transactions and alert on usage.
- Prohibit anyone from approving their own exception.
- Revoke immediately when the primary approver returns.

**Compensating controls do not automatically equal full SoD**; evaluate real risk reduction and document residual risk.

## 24. Approval Workflows and Separation of Duties in Cloud, APIs, and CI/CD

### 24.1. Cloud/IAM

A developer permitted to edit **IAM policies** and create credentials can grant themselves admin access without holding a direct Owner role. Therefore:

- Separate roles for **proposing policies**, **approving policies**, and **deploying policies** when risk demands.
- Review `iam:PassRole`, assume-role, user/key creation, and trust/policy edits per platform semantics.
- Never restrict SoD checks to role names; evaluate escalation paths.
- Use JIT/approvals and logging for sensitive control-plane changes.

### 24.2. CI/CD

Risk arises if the same person can both:

1. Modify source code.
2. Disable tests/security gates.
3. Approve releases.
4. Deploy to production.

Workflows may require **independent code review**, branch protection, signed artifacts, and separate deploy approvals. However, separate "Merge" and "Deploy" buttons fail if the same principal can perform both when policy forbids.

### 24.3. API/Data Governance

Applications must check **exact actual actions and resource scope**, never trusting client-supplied `action=read` on an endpoint exporting or deleting data. For ABAC, sources for `departmentId`, `resourceClassification`, and owner must be verified; requesters must not relabel resources and self-approve access under the new label.

## 25. Runbook for Investigating SoD Violations

### Step 1 – Identify the Signal

Violations may look like:

- Beneficiary self-approved their own access.
- One person holds two SSD-conflicting roles.
- One person executed two steps on the same transaction forbidden by DSD/procedural SoD.
- Approver authority expired due to Mover/Leaver yet was still used.
- Connector granted access without a valid approval.
- Logs show approval and execution performed by a shared account untraceable to an individual.

### Step 2 – Verify Identity, Scope, and Policy

Resolve **requester, beneficiary, approver, executor** to subject IDs/engagements and owners/workloads within the right tenant. Look up **the policy version at decision time**, role catalog, and effective permissions.

Never conclude from matching `displayName` or email alone, nor assume safety solely because account IDs differ.

### Step 3 – Assess Actions Already Taken

An SoD violation might be an **unused conflicting assignment**, or active transactions/sessions may have run. Distinguish:

1. Was the permission **ASSIGNED**?
2. Was the permission **ACTIVATED**?
3. Was the conflicting action **EXECUTED**?
4. Did outcomes impact data/finances/configuration?
5. Are there credentials, sessions, or direct grants outside the workflow?

### Step 4 – Mitigate by Risk

If unauthorized provisioning is active, follow incident response or authorized remediation: restrict roles, block transaction execution, pause approval routes, preserve evidence, and engage owners/Security.

**Never immediately delete logs, tickets, or accounts under investigation merely to clear alerts.** Remediation must be both safe and evidence-preserving per policy.

### Step 5 – Fix Systemic Root Causes

Inspect SSD/DSD rules, identity linking, approval routing, delegated authority, concurrency, role hierarchies, and local grants. If caused by **stale sources**, fix the HRIS/IGA pipeline. If caused by **connector bypass**, segregate service principals and authorization.

### Step 6 – Verify and Report

Read back target permissions, verify the approval flow rejects self-approval and conflicts, and check event ordering. Document owners, timelines, impact, exceptions, outcomes, and any uninspectable access paths.

## 26. Pseudocode for SoD Checks in Approval Workflows

~~~text
submitAccessRequest(actor, beneficiary, role, scope, duration):
    requester = resolveTrustedSubject(actor)
    target = resolveTrustedBeneficiary(beneficiary)
    request = createImmutableVersionedRequest(
        requester, target, role, scope, duration
    )
    policy = loadCurrentApprovalPolicy(role, scope)

    if not isEligible(target, policy):
        return DENY

    if wouldCreateStaticConflict(
        target, role, scope, readEffectiveAssignments(target)
    ):
        return DENY_OR_INDEPENDENT_EXCEPTION_REVIEW

    approvers = resolveAuthorizedIndependentApprovers(
        request, authoritativeManagerAndOwnerSources()
    )
    return PENDING_APPROVAL(request, approvers)

approveRequest(authenticatedActor, requestId, decision):
    request = loadCurrentVersionOfRequest(requestId)
    approver = resolveTrustedSubject(authenticatedActor)

    if not hasCurrentApprovalAuthority(approver, request):
        return DENY
    if isSelfApprovalOrConflictOfInterest(approver, request):
        return DENY
    if requestIsStaleOrBeneficiaryIneligible(request):
        return RESTART_OR_REEVALUATE

    persistDecisionWithActorPolicyVersionAndTime(
        approver, request, decision
    )
    if independentApprovalsComplete(request):
        enqueueConditionalProvisioning(request)

executeApprovedGrant(job):
    latest = reloadAuthoritativeIdentityAndRoleState(job.beneficiary)
    if not requestApprovalAndEligibilityStillValid(job, latest):
        return CANCEL_OR_REEVALUATE
    if conflictsWithCurrentEffectiveAccess(job, latest):
        return DENY_OR_EXCEPTION
    response = executeMinimalAuthorizedChange(job)
    actual = readBackTargetAndEffectiveAccess(job)
    if actual matches expected:
        markVerifiedWithAudit(response, actual)
    else:
        openTrackedExceptionWithOwnerAndMitigation(job)
~~~

Pseudocode illustrates **control logic** only, not production-ready code. Real systems must address concurrency/transaction boundaries, role/policy versioning, multiple approval sources, idempotent retries, expirations, request signatures, and providers lacking atomic updates.

### 26.1. Do Not Trust an "Approved" Boolean

Provisioning paths should never rely solely on `approved=true`. Verify **request ID, authorized approvers, request version, role/scope, expiry, JML status, and all mandatory approvals**. If any critical factor cannot be verified, do not auto-grant access.

## 27. Audit Trail and SoD Evidence

A decision must explain **initiator, beneficiary, actual approver, rationale, permission, policy, and final state**.

| Audit attribute | Why needed |
| --- | --- |
| **requestId / eventId / traceId** | Correlates workflow to provisioning commands and applications. |
| **requestVersion / policyVersion** | Proves exact data/rules approved. |
| **requesterSubjectId** | Who submitted the request? |
| **beneficiarySubjectId / engagementId** | Who received access and is their relationship still valid? |
| **approverSubjectId / delegationRef** | Who actually decided and under any delegation? |
| **roleId / permissionSet / scope** | Which exact permission and resource? |
| **sodRuleIds / sodOutcome** | Which rules were evaluated and with what outcome? |
| **requestedAt / approvedAt / effectiveAt / expiresAt** | Business timeline milestones. |
| **executorPrincipalId / providerRequestId** | Which connector executed? |
| **targetSystem / targetAccountId** | Which target received the change? |
| **provisioningResult / verifiedAt** | Is there a target outcome and verification evidence? |
| **exceptionId / riskOwner / dueAt** | Non-compliant cases under tracking. |

Illustrative internal log **containing no credentials**:

~~~json
{
  "eventType": "IAM_ACCESS_APPROVAL",
  "eventId": "iga-approval-20261201-102",
  "traceId": "trace-access-8402",
  "requestId": "access-req-8402",
  "requestVersion": 4,
  "requesterSubjectId": "person-1042",
  "beneficiarySubjectId": "person-1042",
  "beneficiaryEngagementId": "EMP-5812",
  "approverSubjectId": "person-2088",
  "roleId": "finance-report-exporter",
  "targetSystem": "finance-portal",
  "scope": "business-unit-3",
  "policyVersion": "approval-policy-v7",
  "sodRuleIds": ["SOD-SELF-APPROVAL-001", "SOD-FINANCE-003"],
  "sodOutcome": "PASSED",
  "decision": "APPROVED",
  "decisionAt": "2026-12-01T02:00:00Z",
  "provisioningState": "PENDING"
}
~~~

This is an **illustrative schema**, not a SCIM response or standard audit format. `provisioningState=PENDING` means **access has not yet been proven granted**, even with valid approval. Also store separate provisioning and readback events.

### 27.1. Security and Privacy

Never log passwords, OTPs, raw SAML responses, access/refresh tokens, private keys, session cookies, or full HRIS records in audits/tickets. Store reference IDs, timestamps, versions, reason codes, and necessary metadata; enforce access control, integrity protection, retention, and export controls.

### 27.2. Audits Must Separate Three Truths

1. **Approval decision:** who approved, and with valid authority?
2. **Provisioning action:** what did the connector send and the provider reply?
3. **Effective access:** does the user/workload actually have or lack access at the resource?

These three truths can diverge due to connector bugs, nested groups, direct roles, or stale sessions/tokens.

## 28. Case Study: Vendor Creation vs. Payment Approval Conflict

**Hypothetical context:** employee An handles creating vendor profiles, holding `vendor-creator` in Unit A. An is nominated to approve payments in the same unit due to staffing shortages.

### 28.1. If Approved Solely by Manager

1. Manager confirms An needs to help with payments.
2. Role `payment-approver` is granted without checking SSD.
3. An holds both vendor-creation and payment-approval permissions.
4. The organization creates a path to invent a payee and approve disbursements to it.

### 28.2. SoD-Aware Design

| Step | Control |
| --- | --- |
| Receive request | Resolve exact Person/Engagement, role, tenant, and Unit A. |
| Evaluate current permissions | Detect An already holds `vendor-creator` directly or indirectly. |
| SSD | Identify conflict within the same business unit. |
| Decision | Reject new role, or require **revoking old role first** if duties shifted. |
| If exception needed | Only authorized owner, time/scope limits, and compensating controls. |
| Provision | Execute grant/revoke provided state remains valid. |
| Reconciliation | Verify actual permissions do not allow both conflicting operations simultaneously. |

### 28.3. During Mover

If An transfers entirely to payment approval, the workflow must **revoke `vendor-creator` beforehand or within a change plan ensuring no unpermitted conflict window**. Simply adding `payment-approver` and waiting for a periodic review to drop the old role is insufficient.

## 29. Case Study: IAM Administrator Self-Approving Special Privileges

**Hypothetical context:** a helpdesk operator has permission to create Users in the IdP and uses a secondary admin account. They submit a request for `identity-policy-admin` for themselves.

Risk points:

- Requester account differs from approver account, yet belongs to the same Person.
- Role `identity-policy-admin` can alter grant policies or MFA.
- Operator can partially edit approval routing.
- Connector grants roles based on a client-sent `approved` flag.

### 29.1. Proper Separation

1. **Identity linking** recognizes requester and secondary approver as the same subject.
2. Workflow **denies self-approval** based on Person/Engagement.
3. Approval authority comes from the Security/Identity Governance owner, not the request form.
4. Role catalog marks high risk tier; requires SoD/step-up/expiry or JIT checks.
5. Executor uses a separate principal scoped strictly to permitted role updates.
6. Role state is read back at IdP/PAM and active sessions checked.
7. Audits log both accounts and the canonical subject to detect secondary-account bypasses.

**Lesson:** having multiple accounts and steps creates no real independence if one person controls them all.

## 30. Case Study: Mover Changes Manager While Approval Is Pending

**Hypothetical context:** Binh works in Sales and requests report-export permissions. At submission, manager is Mai. Binh later transfers to Finance under manager Ha before Mai approves.

| Hypothetical time | Event | Decision to check |
| --- | --- | --- |
| **08:00** | Binh creates export request scoped to Sales. | Request binds to current department/role/manager. |
| **09:00** | Manager Mai assigned approval. | Mai held authority at assignment time. |
| **10:00** | HRIS emits immediate Mover: Finance, manager Ha. | Sales scope and old manager may no longer fit. |
| **10:10** | Mai clicks Approve from old link. | Revalidate current authority; do not auto-accept. |
| **10:11** | Workflow rejects stale decision, demands re-evaluation. | Record reason and HRIS version. |
| **10:20** | Binh submits or updates request for Finance duties. | Role/owner/scope/SoD checked afresh. |
| **10:30** | Ha and appropriate data owner approve per policy. | Authorized actors, no conflict of interest. |
| **10:35** | Connector provisions and system reconciles. | No residual Sales rights or unintended local grants. |

**Lesson:** SoD workflows depend on **authority at decision time**, not merely who was assigned when the ticket opened. Mover can invalidate both **old approvals** and **old target permissions**.

## 31. Metrics for Measuring SoD and Approval Workflow Quality

| Metric | Suggested measurement | Risk reflected |
| --- | --- | --- |
| **Self-approval attempts blocked** | Blocked attempts to approve for same Person/beneficiary. | Self-approval attempts or misconfiguration. |
| **SoD conflict detection coverage** | Conflicting roles/entitlements covered by engine ÷ all in-scope permission types. | Policy completeness. |
| **SSD violations open** | Subjects currently holding unresolved conflicting rights. | Privilege creep and fraud risk. |
| **DSD/procedural SoD exceptions** | Session/transaction violations with owners and decisions. | Missing enforcement in business execution. |
| **Independent reviewer coverage** | High-risk requests with valid independent reviewers ÷ total in-scope. | Maker-checker quality. |
| **Reviewer authority drift** | Requests using stale owners/managers at decision time. | Mover and delegation risks. |
| **Approval revalidation success** | Decisions still valid at execution ÷ total executed. | TOCTOU resilience. |
| **Time to revoke conflict** | From conflict detection to verified revocation. | Exposure window. |
| **Provisioning verification rate** | Grant/Revoke decisions with accurate readback ÷ total required. | Avoids fake ticket completions. |
| **Exceptions overdue** | Overdue SoD exceptions lacking owners or compensating controls. | Risk debt. |
| **JML approval hygiene** | Joiner/Mover/Leaver updates to routes/roles completed on time. | Stale reviewers or post-Leaver grants. |
| **Credential/automation bypass findings** | Direct API/service-principal paths bypassing workflow. | Over-privileged executors/secrets. |
| **Audit linkage completeness** | Request → approval → SoD check → provider → readback linkable. | Traceability and accountability. |

Never use **completed approval count** alone as a quality KPI. A fast workflow permitting self-approval or skipping SoD at execution can increase overall risk.

### 31.1. Metric Scope

Explicitly state **applications, tenants, roles, principal types, timeframe, observable data, and out-of-workflow grant paths**. Never claim "0 SoD violations" if you inspected only IdP groups while ignoring app-local roles, cloud IAM, or PAM.

## 32. Common Implementation Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| **Checking self-approval by account ID** | Same Person uses two accounts to self-approve. | Compare canonical subject/Person and control links. |
| **Letting requester enter arbitrary approvers** | Picking compliant friends or secondary accounts. | Resolve reviewers from authoritative owner/manager policies. |
| **Trusting client-sent `approved` field** | Approval API bypass. | Server-side decisions bound to request/version and actor. |
| **Checking SSD only at request creation** | Conflicting permissions appear before execution. | Revalidation and concurrency control. |
| **Ignoring nested groups/local roles** | Missing effective conflicts. | Inventory and effective entitlement reconciliation. |
| **Multiple steps approved by same person** | Fake four-eyes. | Verify independence by Person/authority. |
| **Escalation auto-approving on timeout** | High-risk access granted due to absent reviewer. | Escalate to authorized alternate; never auto-approve. |
| **Treating MFA success as approve authorization** | Authenticated user lacks approval authority. | Enforce authorization on the decision endpoint. |
| **Changing manager without updating pending approvals** | Old manager approves obsolete requests. | Route revalidation per JML. |
| **Granting new Mover role while keeping old role** | Conflicting permission combination. | Grant/revoke delta and inspect effective roles. |
| **Disabling only IdP on Leaver** | Sessions, tokens, or local rights stay active. | Multi-target deprovisioning and verification. |
| **Retrying old grants post-Leaver** | Re-granting access to departed staff. | Source state/version check prior to execution. |
| **Connector holds self-approval permissions** | Service principal bypasses SoD arbitrarily. | Separate decision/provisioning with least privilege. |
| **Exceptions without expiry** | SoD conflicts persist indefinitely. | Exceptions with owner/approval/TTL and review. |
| **Closing tickets on SCIM 200/204** | Local roles or sessions may remain wrong. | Readback and check effective access. |
| **Logging raw tokens/passwords for debugging** | Credential leakage, opening new attack paths. | Log traces/references; redact secrets. |

## 33. Separation of Duties Design and Operations Checklist

1. Are **SoD, SSD, DSD, procedural SoD, four-eyes, and dual control** clearly distinguished?
2. Are conflicting pairs among **requester, beneficiary, approver, executor, verifier** defined?
3. Is self-approval checked against **canonical Person/subject**, rather than email or account ID alone?
4. For workloads/service accounts, are **owners and principal-control rights** identified?
5. Is there a reliable catalog of **roles/permissions/risk tiers, scope, role owners, and approval policies**?
6. Does the SSD/DSD matrix specify **same tenant, business unit, resource, or transaction** where needed?
7. Are **effective entitlements** computed across direct roles, nested/dynamic groups, hierarchies, local grants, and PAM eligibility?
8. Are permissions to **edit policies, grant roles, assume roles, and manage credentials** treated as escalation paths?
9. Do reviewers hold **exact authority** over role/resource/tenant without benefiting against policy?
10. Are approval APIs protected from forged `approved=true` requests and client-asserted approvers?
11. Are **step-up MFA/JIT/PAM** enforced appropriately for high-risk requests and access?
12. Do delegations carry scope/TTL/owner/revocation, disallowing delegates from approving their own requests?
13. When reviewers are absent, does escalation route to an independent authorized person rather than auto-approving?
14. In **Joiner**, are identity verification, baseline provisioning, and privileged approvals separated?
15. In **Mover**, are managers/reviewers updated, pending requests revalidated, and **old permissions revoked**?
16. In **Leaver**, are pending requests cancelled, roles/privileges revoked, and old reviewer accounts disabled?
17. In rehire, is the **new engagement** evaluated without auto-restoring old approvals/roles?
18. Is SoD re-evaluated **at request, decision, and pre-provisioning** to block TOCTOU?
19. Are concurrency, duplicate events, retries, expired decisions, and stale request versions handled?
20. Do SCIM/API connectors hold **least privilege** and lack rights to alter approval status themselves?
21. Are **approved, provisioned, and verified** separated, with actuals checked at applications/APIs?
22. Are non-SSO tokens/sessions/credentials handled when access is revoked?
23. Do exceptions/break-glass require **independent owners, rationale, risk, compensating controls, expiry, and post-review**?
24. Are request/decision/SoD/execution/verification audits recorded with **IDs, versions, and timestamps** without leaking secrets?
25. Are KPIs tracked for **self-approval blocked, SoD conflicts, authority drift, revoke latency, exception aging, and verification coverage**?
26. When scope cannot be fully inspected, are **visibility gaps and residual risks** disclosed instead of claiming total safety?

**Takeaway:** **Separation of duties in approval workflows guarantees no single subject or interest group can self-initiate, self-approve, self-grant, and self-legitimize sensitive permissions**. SoD must evaluate at the **Person/Engagement level and over effective permissions**, combining **SSD, DSD, maker-checker, independent reviewers, role catalogs, SoD matrices, and time-of-action revalidation**. In **Joiner–Mover–Leaver**, changes to subjects, managers, or permissions can invalidate prior approvals; systems must revoke obsolete access, stop stale retries from re-granting, and **reconcile actual state across IdP, SSO, SCIM, PAM, RBAC/ABAC, and applications**. An approval workflow's value lies not in Approve click counts, but in **rightfully authorized grants, prevented conflicts, and trustworthy audit evidence**.
