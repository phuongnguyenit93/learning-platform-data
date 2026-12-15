# SoD Rules in IAM: Separating Duties, Preventing Permission and Transaction Conflicts

**Separation/Segregation of Duties (SoD)** is the principle of preventing a single principal from controlling all steps that could enable fraud, error, or privilege abuse within a critical workflow. Within IAM, an **SoD rule** defines **which permissions, roles, actions, or relationships must not coexist or be exercised by the same principal within the same context**. Rules must be evaluated at **grant time**, upon **access changes**, and at the **business execution point** when conflicts depend on individual transactions.

The **"SoD Rules"** lesson belongs to the **Segregation of duties** chapter in the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module. The module scope covers **Joiner–Mover–Leaver (JML)** identity lifecycle management: verifying identities, provisioning accounts, role-based access, reviewing access upon role transitions, revoking at departure; integrating with **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and minimizing **residual access**.

**Opening Scenario:** Employee Lan already holds permission to **create payment orders** and now requests permission to **approve payment orders** after moving to a new role. If the application only checks whether Lan holds the Approver role, Lan could create and self-approve transactions she initiated. Even if Lan legitimately needs both functions in different situations, an SoD rule may still require **never using both roles on the same transaction**, paired with independent approvals and commit-time checks. This is why SoD is far more than a list of two groups that cannot be assigned together.

## 1. Why Are SoD Rules Needed?

SoD reduces the risk of a single person or workload being able to **self-initiate, self-approve, and self-complete** a sensitive activity. Classic examples include:

- **Payments:** the order creator must not self-approve that order.
- **Procurement:** the purchase requester should not simultaneously approve the order and record goods receipt when policy requires independent steps.
- **Accounting:** the journal-entry creator must not self-approve entries they posted.
- **Human resources:** the proposer of a salary change must not self-approve their own compensation change.
- **IAM:** the requester of administrative privileges must not self-approve that access; policy managers should not have unchecked rights to alter/erase their own audit evidence.
- **Software development:** authors of code or configuration changes may require an independent reviewer/release approver prior to production deployment.
- **Data governance:** those granting access to sensitive data should not self-certify or self-exempt related controls.

The goal is preserving **control step independence**, not merely minimizing role counts. A system can satisfy least privilege per individual role and still violate SoD if one person accumulates a **set of roles forming a dangerous action chain**.

### Scope of SoD

| Control Type | Question to Answer | Example |
| --- | --- | --- |
| **Assignment-time prevention** | May the subject hold these two entitlements concurrently? | Do not concurrently hold RoleCreator and RoleApprover in the same scope. |
| **Activation-time prevention** | May the subject use two roles in the same session/task? | A subject eligible for two roles may activate only one appropriate role. |
| **Transaction-time prevention** | Is the subject acting on a resource they created or altered earlier? | Deny self-approval by invoice.requesterId. |
| **Post-event detection** | Did an unblocked conflict or alternate-source conflict occur? | Detect a user who created and approved the same payment. |
| **Access governance** | Who approves changes and exceptions? | Do not self-approve one's own request/grant. |

## 2. How SoD Differs From Least Privilege, Authentication, and Approval

| Concept | What It Controls | Why It Does Not Replace SoD |
| --- | --- | --- |
| **Authentication/MFA** | Who is accessing and authentication assurance level. | A strongly authenticated user can still self-approve their own work. |
| **RBAC** | Which roles/permissions a subject holds. | Two individually valid roles can conflict when combined. |
| **ABAC** | Subject/resource/context attributes affecting decisions. | Conflict-forbidding conditions must be explicitly written; ABAC does not deduce SoD. |
| **Least privilege** | Grant only needed access, properly scoped/time-bound. | One person may need two permissions for separate work yet remain barred from using both on the same transaction. |
| **Approval workflow** | Authorized party consents to grant/action. | If the reviewer is the same actor or the API lacks independent checks, approval is nominal. |
| **PAM/JIT** | Temporary, conditional privilege activation. | Two conflicting roles could still be activated sequentially to finish a policy-violating transaction. |
| **Audit** | Records decisions/actions. | Audit enables detection, yet does not stop an active violation. |

**SoD must be expressed as testable conditions**, not merely tagged "high risk." For example, "the invoice creator must not approve that invoice" is an enforceable constraint; "Role Approver requires MFA" is supplemental assurance, not a substitute for separating creator and approver.

## 3. Static SoD (SSD) and Dynamic SoD (DSD)

### 3.1 Static Separation of Duties – SSD

**SSD** restricts **concurrently assigning/holding** a set of roles or permissions for a subject within a specified scope.

Policy example:

~~~text
Within tenant VN, a human principal MUST NOT
concurrently hold effective entitlements:
  payment.create
  payment.approve
~~~

SSD fits when policy genuinely requires **never having capability to perform both duties**. It is typically checked in IGA, access requests, and pre-provisioning reconciliation.

### 3.2 Dynamic Separation of Duties – DSD

**DSD** allows a subject to be eligible for multiple roles while restricting **simultaneously activated roles** or **actions permissible on a specific workflow/transaction**.

Example:

~~~text
Lan may create an invoice in project A
and approve an invoice created by someone else in project B.
However, Lan MUST NOT approve an invoice where createdBy=Lan.
~~~

A **transaction-level SoD** rule like this can be implemented via ABAC or backend business logic. It is **not identical** to session-only DSD restricting **active roles in a session**: if a user activates Creator, logs out, and activates Approver, pure session checks can still be bypassed. To block self-approval, the backend must check **actor/role history on the resource itself**.

### Comparison

| Criterion | SSD | DSD / Transaction-Level SoD |
| --- | --- | --- |
| Controlled target | Concurrent role/access assignment/holding. | Role activation, permission usage, action chains. |
| When checked | Access request, provisioning, access review, JML. | Activation, API authorization, transaction commit. |
| Data needed | Roles, entitlements, hierarchy, scope. | Effective roles and actor history, resource, workflow state. |
| Strength | Stops conflicts at assignment time. | Flexible when one person needs multiple roles without conflicting on one task. |
| Limitation | Can over-block in small organizations. | More complex; requires reliable PEP/transaction checks. |

**Never treat a login-time check as full SoD coverage across all transactions.** Depending on policy, both **SSD in IAM** and **transaction-level checks in applications** may be needed.

## 4. Modeling an SoD Rule

A rule should be detailed enough for a **PDP or workflow** to evaluate, reviewers to understand, and engineers to write an independent test oracle.

| Field | Meaning | Example |
| --- | --- | --- |
| **ruleId/version** | Identifier and version. | SOD-PAYMENT-001 v3. |
| **Business purpose** | Risk to prevent. | Block create–self-approve payment fraud. |
| **Subject scope** | Human, contractor, workload, which roles/departments. | Finance workforce. |
| **Tenant/environment** | Tenant, system, production/staging scope. | Finance production, per isolated tenant. |
| **Conflicting activities** | Functions deemed conflicting. | payment.create and payment.approve. |
| **Permission/role mapping** | Roles/grants capable of performing the activity. | PAYMENT_CREATOR, PAYMENT_APPROVER, direct ACL. |
| **Constraint type** | SSD, DSD, transaction-level, or approval SoD. | Transaction-level self-approval DENY. |
| **Resource relation** | Same transaction, owner, requester, account, or project. | payment.createdBy != approver.subjectId. |
| **Time window** | Concurrent roles, active session, or same transaction lifetime. | Across the entire workflow of a payment. |
| **Enforcement point** | Pre-grant IGA, PAM activation, API/DB commit. | Finance API approve endpoint. |
| **Combining/precedence** | When rule conflicts with another ALLOW. | Non-waivable SoD deny takes precedence. |
| **Exceptions/compensation** | Whether exceptions are allowed; approver, expiry. | Exception with dual control, if policy permits. |
| **Evidence/test coverage** | Test cases, logs, version, owner. | SOD-T12, finance-api v5. |

### Illustrative Model YAML

~~~yaml
ruleId: SOD-PAYMENT-SELF-APPROVE
version: 3
owner: finance-risk-control
constraintType: TRANSACTION
subjectType: HUMAN
environment: production
action: payment.approve
resourceType: PAYMENT
denyWhen:
  - subjectIdEquals: resource.createdBySubjectId
  - subjectIdEquals: resource.lastMaterialEditorSubjectId
scope:
  tenantMustMatch: true
  workflowState: PENDING_APPROVAL
enforcement:
  - FINANCE_API
  - PAYMENT_COMMIT_SERVICE
exceptionPolicy: NON_WAIVABLE_IN_ORDINARY_FLOW
audit:
  logRuleIdAndVersion: true
  logCorrelationId: true
~~~

This is **not a standard schema** of SCIM, OAuth, XACML, or any IGA tool; it is simply a rule description sample. The **lastMaterialEditorSubjectId** condition depends on business logic: it may need to cover anyone who edited the amount, changed the beneficiary, or made any material change. Do not treat illustrative fields as mandatory for every system.

## 5. Differences Among Role, Permission, and Business Activity

SoD is typically defined over **business activities**, because role names change, roles inherit permissions, or applications configure them differently.

~~~text
Business activity:  APPROVE_PAYMENT
        |
        +-- FinancePortal role PAYMENT_APPROVER
        +-- ERP permission approvePayment
        +-- Legacy API endpoint POST /payments/{id}/approve
        +-- Admin override permission payment.workflow.manage
~~~

If policy blocks only the role name PAYMENT_APPROVER, a user might use an **admin override** or another permission conferring the same capability to bypass it. SoD rules must map **every entitlement producing the activity**, including:

- Direct roles, nested groups, local ACLs.
- Inherited/admin/wildcard permissions.
- Delegation or impersonation.
- Service accounts acting on a user's behalf.
- APIs/batches/jobs operating outside the UI.
- Emergency and temporary/JIT permissions within relevant scope.

### Activity–Entitlement Matrix

| Business Activity | Roles/Permissions Able to Execute | Resources/Conditions |
| --- | --- | --- |
| CREATE_PAYMENT | PaymentCreator, FinanceAdmin. | Tenant, source account, limit. |
| MODIFY_PAYMENT | PaymentEditor, FinanceAdmin. | Unapproved payment, change history. |
| APPROVE_PAYMENT | PaymentApprover, FinanceAdmin, emergency override. | Pending state, adequate assurance, distinct from creator/editor. |
| EXECUTE_PAYMENT | TreasuryExecutor, PaymentAdmin. | Approved payment, bank limits. |
| GRANT_PAYMENT_ROLE | IAMRoleAdmin, FinanceSecurityAdmin. | Independent owner approval, accurate scope. |

One business activity can have multiple technical paths; **SoD matrices must rely on resolved capabilities**, not merely directory-displayed group names.

## 6. Matrix of Conflicting Activity Pairs

Example **training policy matrix** for a payment system:

| Activity A | Activity B | Conflict Type | Rationale |
| --- | --- | --- | --- |
| Create payment | Approve same payment | **Transaction-level** | Prevent self-create–self-approve. |
| Modify beneficiary | Approve same payment | **Transaction-level** | Prevent changing recipient and self-approving. |
| Approve payment | Execute payment | **SSD or DSD per design** | Separate reviewer from disburser if policy requires. |
| Create supplier | Approve supplier | **Transaction-level** | Separate supplier creation from verification. |
| Maintain payment policy | Audit payment policy changes | **Governance SoD** | Policy editors must not self-certify changes. |
| Request privileged access | Approve same access request | **Approval SoD** | Prevent self-granting access via request workflow. |
| Create account | Approve privileged role grant | **Assignment SoD** | Separate account provisioning from high-privilege approval. |
| Deploy release | Approve same release | **Transaction-level** | Control builder vs. release approver. |
| Change audit configuration | Erase audit history | **Strict restriction** | Prevent a principal from concealing abuse trails. |

**Do not apply this matrix mechanically to every organization.** Businesses differ in steps and permissions; owners must assess **business risk, accountabilities, technical feasibility, and compensating controls**, then formalize into approved policy.

### Example Role Incompatibility Matrix

| Role | PaymentCreator | PaymentApprover | TreasuryExecutor | FinanceReader |
| --- | --- | --- | --- | --- |
| **PaymentCreator** | — | X (if SSD applies) | Per policy | No |
| **PaymentApprover** | X (if SSD applies) | — | X (if SSD applies) | No |
| **TreasuryExecutor** | Per policy | X (if SSD applies) | — | No |
| **FinanceReader** | No | No | No | — |

In this table, **X** denotes pairs defined as conflicting **if the organization adopts an SSD model**; a system using transaction-level SoD may permit holding both roles while prohibiting actions on the same payment. **Do not conflate the two models** when writing tests or counting violations.

## 7. Constraint Sets and Cardinality Thresholds

Beyond conflicting pairs, SoD can define a role/permission set from which a subject **must not hold or activate more than a specified number**.

Example:

~~~text
Rule set:
  {PAYMENT_CREATOR, PAYMENT_APPROVER, TREASURY_EXECUTOR}
SSD cardinality:
  A subject may be assigned at most 1 role from the set
  if policy requires full three-step segregation.
~~~

In formal RBAC models, SSD/DSD constraints can take the form **(role set, cardinality)**. Read **implementation semantics** carefully, because some specifications define threshold **k** as the count a subject *must not reach*, whereas some admin UIs describe **maxAllowed**. Avoid confusing "prohibit k or more roles" with "allow at most k roles."

### Multiple Principals in a Workflow

A transaction may require **at least two independent individuals** across two activities. Do not try to express every rule as a per-user role count: applications must record the **actor identity** at each step and enforce non-overlapping actors per policy.

### Units of Scope

A rule may apply across:

- **Enterprise-wide:** security auditor and audit-deletion roles.
- **Same tenant:** payment approver and executor within one unit.
- **Same resource/transaction:** payment creator cannot approve that same payment.
- **Same time window/session:** never activate two privileged roles simultaneously.
- **Same project or limit:** budget editor cannot self-approve the edited budget.

**Overbroad scopes cause false denies; over-narrow scopes miss conflicts.** Rules must state clear boundaries and be tested on boundary cases.

## 8. Role Hierarchies, Nested Groups, and Effective Permissions

SoD rules cannot check only **directly** assigned roles. A person can gain capability to execute conflicting activities via **inherited roles, nested groups, local permissions, or broad administrative rights**.

~~~mermaid
flowchart TD
    U["User: person-4821"] --> GA["Group: FinanceOperations"]
    GA --> RC["Role: PaymentCreator"]
    U --> GB["Group: FinanceLeads"]
    GB --> RA["Role: FinanceAdmin"]
    RA --> PA["Permission: payment.approve"]
    RA --> GR["Permission: grantRole"]
    RC --> PC["Permission: payment.create"]
    PC --> S["SoD effective activity resolver"]
    PA --> S
    S --> C{"Conflict in current scope?"}
    C -->|Yes| D["BLOCK / REMEDIATE"]
    C -->|No| A["Continue policy checks"]
~~~

In this example, the user is not assigned the PaymentApprover role by name, yet **FinanceAdmin supplies the approve permission**. The resolver must detect conflicts over **effective capabilities**.

### Permission Sources to Account For

| Source | Risk | Verification |
| --- | --- | --- |
| Direct role | Approver granted directly to subject. | Role assignment inventory and target readback. |
| Nested group | Approver access via parent/child groups. | Resolve inheritance under control, not just one group hop. |
| Role hierarchy | Senior role includes junior permissions. | SoD evaluates inherited permissions using accurate semantics. |
| Direct ACL | Approve right attached to a specific resource. | Per-resource effective access, not just global roles. |
| Tenant-wide admin | Can assign access or alter workflows. | Check direct rights and indirect **grant/impersonate** rights. |
| OAuth scope | Client holds broad API scopes. | Scopes do not replace business authorization; check actor and action. |
| Service account | User can assume a service principal to act. | Check trust delegations, secret access, and provenance. |
| Cached session/claim | Stale permissions lingering in session. | Check PEP decisions post-Mover/Leaver within SLA. |

### Does Unactivated Eligible Access Count as an SSD Conflict?

A user **eligible** to activate a role via PAM/PIM does not necessarily hold it **active**. Depending on policy:

- Strict SSD may **forbid even the ability** to self-activate two conflicting roles, especially if activation needs no approval.
- DSD may allow eligibility for both, while **forbidding concurrent activation**.
- Transaction-level rules must still block **self-approval** even if the user deactivated Creator before activating Approver.

Inventory should distinguish **ASSIGNED, ELIGIBLE, ACTIVATED, EFFECTIVE, EXPIRED/REVOKED**. A check reading only active roles can miss escalation via eligibility, impersonation, or secrets.

## 9. Where to Place Rules: IGA, PDP, PEP, and Workflows

Robust SoD control usually requires **multiple layers**, rather than stuffing everything into one tool.

~~~mermaid
flowchart LR
    HR["HRIS / JML source"] --> IGA["IGA: request + SoD assignment rules"]
    POL["Policy Administration<br/>SoD rule inventory"] --> IGA
    IGA --> SCIM["SCIM / API Provisioning"]
    SCIM --> APP["Application roles / accounts"]
    POL --> PDP["PDP: transaction policy"]
    ATTR["PIP: identity/resource state"] --> PDP
    APP --> PEP["PEP: payment API / commit"]
    PDP --> PEP
    PEP --> DB["Protected workflow + database"]
    PEP --> AUD["Audit / SIEM"]
    IGA --> AUD
~~~

| Check | Appropriate Layer | Role |
| --- | --- | --- |
| **Pre-grant SSD** | Access request/IGA. | Reject grants causing conflicts based on effective entitlements and scope. |
| **Post-sync SSD** | Reconciliation/target connector. | Catch mismatched roles/ACLs or direct grants bypassing IGA. |
| **Pre-activation DSD** | PAM/PIM or app session manager. | Prevent simultaneous activation of incompatible roles. |
| **Transaction self-approval** | Backend API/PEP and domain transactions. | Compare trusted actor with requester/last material editor. |
| **Role/self-approval management** | IGA approval API/PEP. | Prevent beneficiaries from self-approving tickets. |
| **Policy administration SoD** | PAP/change control. | Separate rule authors, approvers, and deployers/auditors. |
| **Detective SoD** | Audit/SIEM, governance reviews. | Detect policy-violating access drift or conflicting transactions that occurred. |

**A PDP returning DENY while the endpoint fails to call the PDP is still a defect.** Policy unit tests must be paired with **API/integration tests** on every execution path plus **no-side-effect assertions** upon denial.

## 10. SoD Rules at Request and Grant Time

An access request must not be evaluated against the **new role in isolation**. Compute **effective access before + requested grant**, including inheritance and existing permissions across related systems.

### Recommended Flow

1. **Receive request**: stable subject ID, requester, entitlement, tenant, scope, business reason, duration.
2. **Check lifecycle**: HRIS/IGA current state, effectiveAt, contractor/sponsor; Leavers or suspended subjects must not receive policy-violating grants.
3. **Resolve existing grants**: roles, nested groups, ACLs, eligible/active grants, JIT, delegated permissions.
4. **Map to business activities**: not merely matching group names.
5. **Compute prospective post-grant state**: including scope/tenant, role hierarchy, and conditions.
6. **Run SSD/SoD rules and policy gates**: which conflicts are hard DENY, and which can go through exception handling?
7. **If conflicted**: narrow scope, revoke old rights, split duties, or require an approved control plan.
8. **Route approvals**: data/process owner and security/SoD owner per risk, blocking self-approval.
9. **Freeze approved snapshot**: role/version, subject, target, tenant, validity, and decision.
10. **Revalidate right before provisioning**: HR state, current rights, and SoD may change between approval and provisioning.
11. **Provision accurately** via SCIM/API/PAM and read back target.
12. **Verify effective access** for allowed and prohibited actions; audit results.

### Handling Conflicts

| Finding | Appropriate Response |
| --- | --- |
| Non-waivable SSD conflict. | **DENY** conflicting grant or revoke conflicting access first; do not offset with a risk score. |
| New role needed while old duty ended. | **Revoke-before-grant** when policy requires, then verify conflict is gone. |
| Two roles valid for independent projects. | Apply **scope-specific** SoD; do not block enterprise-wide if rule forbids only same project. |
| DSD with session controls. | Eligibility may be kept while activation obeys session constraints. |
| Transaction-level self-approval. | Let app/PEP enforce on each transaction; do not treat role assignment as exemption. |
| Target cannot enforce approved restriction. | Do not grant broader than approved scope; escalate to design/authorized exception. |

**A manager-signed approval does not erase a conflict.** Approval is valid only if the signer holds **authority to accept that risk**, policy allows the exception, and compensating controls are actually applied.

## 11. SoD in Joiner–Mover–Leaver

### Joiner — Baseline Roles and Normalization

When a new employee joins, SoD rules must apply to the **entire baseline entitlement set** before activation:

- Does the onboarding role bundle contain two conflicting business activities?
- Do nested IdP groups expand rights beyond the role description?
- Are accounts pre-provisioned before start date blocked from business access while inactive?
- Was AppAdmin accidentally granted via an overly broad default Joiner role?
- Does each role have a clear business/data owner and approval?

### Mover — Peak Moment for SoD Emergence

An employee moving from **Payment Operations** to **Payment Control** may retain the old Creator role via an app-local ACL while receiving the new Approver role:

~~~text
Before Mover:
  payment.create = ALLOW
  payment.approve = DENY

Desired after Mover:
  payment.create = DENY
  payment.approve = ALLOW (with transaction safeguards)

Incorrect actual after Mover:
  payment.create = ALLOW  <-- residual
  payment.approve = ALLOW <-- newly provisioned
~~~

The workflow must compute **to-revoke, to-keep, to-grant**, checking SoD against reality:

1. Revoke the Creator role across **all relevant grant paths**.
2. Read back application roles, ACLs, nested groups, and target accounts.
3. Verify via API that Creator is no longer effective within SLA.
4. Check the new Approver entitlement and transaction-level self-approval logic.
5. If policy mandates zero overlap window, enforce the corresponding ordering/transaction/activation guards.
6. Record event revision and guard against old Mover jobs restoring rights post-Leaver.

**Granting the new role and planning to remove the old role later can open a dangerous SoD window.** In distributed systems, activating the new role may need to wait until mandatory old revokes are VERIFIED.

### Leaver and Suspended Subjects

When a relationship ends, the focus is **revoking all effective access**, not only removing one conflict. Leaver access can persist via:

- SSO/SP sessions and cached application roles.
- OAuth access tokens or refresh grants.
- Direct ACLs, SaaS local accounts, PATs/API keys.
- Delegated rights, known break-glass credentials, workload secrets.

A conflict may vanish from IdP reports because the user left a group, yet the **PEP still ALLOWS** via an old token or local session. Post-Leaver SoD reviews must tie into **deprovisioning verification**, never declaring safety from directory state alone.

### Rehire and Contractor Expiry

Rehiring a former worker does not validate old access: verify identity linking, require fresh approvals, and evaluate SoD for current roles. Expired contractors must be blocked even if an earlier temporary-access ticket remains open.

## 12. IdP/SSO, SCIM, and Tokens in SoD Enforcement

| Component | Function | What SoD Must Verify |
| --- | --- | --- |
| **HRIS** | Status and role transitions. | Latest event, effectiveAt, and identity mapping. |
| **IGA** | Role requests, assignment checks, and recertification. | SSD on effective entitlements, approval SoD. |
| **IdP/directory** | Groups, authentication, SSO context. | Nested groups, role claims, and account lifecycle. |
| **SCIM** | Provision/deprovision users/groups. | Target readback, not merely HTTP success. |
| **OAuth Authorization Server** | Issue access tokens/client grants and refresh tokens. | Scope, client, revocation, and lifetime. |
| **Resource Server/PEP** | Decide API requests. | Transaction actor, business activity, and deny rules. |
| **PAM/PIM** | Activate privileged access. | DSD role activation, step-up, TTL, session controls. |
| **SaaS local authz** | Direct roles, object ACLs, service tokens. | SoD conflicts outside IdP/SCIM inventory. |

### Boundaries to Understand Clearly

**SSO** handles authentication/trusted session setup; it does not stop a user from self-approving a payment. **SCIM** provisions Users/Groups, not a protocol to revoke every session or enforce business-transaction SoD.

**OAuth scopes** can restrict API categories, yet do not replace verifying that the authenticated actor **differs from the transaction creator**. **OIDC ID tokens** allow clients to verify sign-in results and must not be used in place of access tokens to call protected APIs.

### Stale Tokens After Mover

If a self-contained JWT access token bearing a Creator claim remains valid by signature and expiration, the backend must not treat that claim as perpetual permission truth. Depending on architecture and risk, use short TTLs, introspection, entitlement version/current-state checks, denylists, or revocation mechanisms. Verify **actual PEP behavior** within SLA.

**Never claim instant revocation of all JWTs** unless the Resource Server has a corresponding mechanism. For sensitive SoD, transaction-level checks must rely on **trusted actor/resource history** and timely policy updates.

## 13. IAM Access Approval Workflows Also Need SoD

SoD protects not only Finance applications, but also the **access governance process itself**.

~~~mermaid
sequenceDiagram
    participant R as Requester / Beneficiary
    participant I as IGA Access Request
    participant O as Business/Data Owner
    participant S as Security/SoD Reviewer
    participant C as Connector / Target
    participant A as Audit
    R->>I: Request privileged role + scope + TTL
    I->>I: Verify subject and SSD conflicts
    I->>O: Review business need
    O-->>I: Approval/reduction/reject
    I->>S: Independent SoD/privileged review if required
    S-->>I: Approved constraints
    I->>I: Recheck state, role version, SoD
    I->>C: Apply immutable approved grant
    C-->>I: Applied target state
    I->>C: Readback + effective access probe
    I->>A: Decision, actor, policy, evidence
~~~

### Behaviors That Must Be Prohibited or Controlled

| Behavior | SoD Control |
| --- | --- |
| Admin requester clicks Approve for themselves. | Review authority check at the **backend approval API**. |
| Provisioning admin edits entitlements after owner sign-off. | Approved snapshot/digest and exact delta check before apply. |
| Policy editor signs off that their own policy is safe. | Independent change approval; protected audit. |
| Person under investigation can delete their own logs. | Separate audit administration from privileged operations. |
| Reviewer uses a high-privilege bot to bypass SoD. | Audit actor/delegation and workload permission boundaries. |
| Manager absence triggers auto-approval of High-risk access. | Escalate to valid authority; never approve on silence. |

**Post-event review may suit some emergencies**, yet must not replace pre-grant approval for sensitive privileges by default; dedicated emergency policies, scope/TTL, and audit are needed.

## 14. DSD and Transaction-Level SoD: Checking at Commit Time

A common rule:

~~~text
DENY payment.approve IF
  currentActor == payment.createdBy
  OR currentActor == payment.lastMaterialEditor
  OR payment.status != PENDING_APPROVAL
  OR currentActor not authorized by current policy
~~~

**Never trust a client-supplied actorId.** The actor must come from the verified security context; createdBy/lastMaterialEditor must come from the **backend resource record** with proper integrity protection.

### Why Check at Commit?

Example:

~~~text
10:00:00  API verifies Lan holds Approver role = true.
10:00:01  Lan or another service changes the payment beneficiary.
10:00:02  Lan's Approver role is removed due to Mover.
10:00:03  API writes APPROVED based on stale data.
~~~

This is a **TOCTOU (time-of-check to time-of-use)** risk: access or resource state changes between check and use. Sensitive financial actions require clear transaction boundaries:

- Load **current payment** and actor history inside a trusted transaction.
- Check state, SoD, limits, and authorization right before writing the decision.
- Use **optimistic locking/version checks** or appropriate transaction isolation.
- Do not emit downstream events/payments before all conditions succeed.
- Ensure retries cannot cause double approvals or bypass SoD.
- Audit both the actual actor and any **on-behalf-of principal** when delegated.

**Not every business operation needs identical database locking**; consistency levels must fit transaction impact and specifications. Yet where transaction-level SoD matters, UI or login checks alone fail.

## 15. SoD Rules in Distributed Systems and Multi-Application Flows

One person may perform the **creation step** in App A and the **approval step** in App B:

~~~mermaid
flowchart LR
    U["Human actor"] --> A["Procurement App<br/>Create supplier"]
    U --> B["ERP Finance<br/>Approve invoice"]
    A --> E["Shared business object<br/>supplier/payment provenance"]
    B --> E
    E --> S["Cross-application SoD evaluation"]
    S --> D{"Same actor or conflicting chain?"}
    D -->|Yes| N["DENY / require independent reviewer"]
    D -->|No| Y["Continue policy + workflow checks"]
~~~

If each app inspects only internal roles, cross-workflow SoD can be missed. Required:

1. Shared **activity catalog** mapping functions across applications.
2. **Stable subject identity** across IdP, SCIM targets, and apps, avoiding email matching.
3. **Correlation IDs/resource references** linking the same transaction or business chain.
4. **Audit/event integrity** for the actor of each step.
5. **Cross-system conflict detection** in IGA or domain coordinator and blocking at final decision points.
6. **Propagation SLAs** for event/role changes and resistance to late events.
7. **Distinguishing engine allow decisions from enforcement at each PEP**.

### Event Ordering and Replay

Suppose an old Mover event updates the Creator group **after** a Leaver event or after revocation. Revision/idempotency/current-state checks are needed so conflicts are not **resurrected**. Re-evaluate SoD when target state diverges from desired state rather than treating a connector success response as final.

### Consistency Gaps

When IGA marks a role REVOKED while the app retains a direct role or ALLOW cache, **the real-world SoD conflict persists**. Remedies include reconciliation, target readback, PEP probes, and prioritizing critical-access cutoffs per SLA.

## 16. SoD for Service Accounts, Workloads, and Delegated Operations

Service identities may use **client credentials, managed/workload identities, mTLS, API keys**, or trust federation. They lack HR departments, managers, or interactive MFA like human users.

| Scenario | Potential SoD Conflict | Appropriate Control |
| --- | --- | --- |
| One bot creates and approves payments. | No independent human check. | Separate service principals/permissions; transaction approval by distinct actor per policy. |
| CI bot creates releases and signs prod approval. | Skips independent review. | Separate signing/approval authority from build account. |
| Service can edit IAM policies and delete audits. | Can conceal its own actions. | Separate control-plane access and audit administration. |
| User can assume both Creator and Approver service identities. | Separate accounts on paper, no real independence. | Evaluate trust/impersonation edges and human controllers. |
| Connector can grantRole and self-approve grants. | Self-granting privileges. | Separate approval API; connector only applies approved deltas. |
| Workload owner left (Leaver) yet secrets remain. | Former owner retains control of both steps. | Transfer owner, revoke vault access, rotate credentials as needed. |

### Distinguish Account Count From Controller Count

Splitting tasks across **two service accounts** does not ensure SoD if the same person or system can edit code, fetch secrets, and control both accounts. Evaluate:

- Who can **impersonate/assumeRole** both identities?
- Who can **edit pipelines/workflows** executing both actions?
- Is there genuine **independent approval**?
- Is there auditing for both **technical actor** and **originating human/business requester**?
- Are credentials protected and revocable/rotatable per policy?

SoD generally demands **independence of authority and control**, not merely two different usernames.

## 17. SoD in RBAC/ABAC and Resource Context

A hybrid system may combine:

~~~text
Role allows candidate action: PAYMENT_APPROVER
AND ABAC checks:
  subject.active == true
  subject.tenant == payment.tenant
  payment.status == PENDING_APPROVAL
  payment.amount <= subject.approvalLimit
  subject.id != payment.createdBy
  subject.id != payment.lastMaterialEditor
  requiredStepUpIsFresh == true
AND policy has no applicable non-waivable DENY.
~~~

This rule is purely illustrative. **Thresholds, what qualifies as a material edit, and step-up lifetimes** must be defined by business owners, not assumed generically.

### Attributes Must Be Trusted

- **subject.id** from a verified identity/session, never from request bodies.
- **payment.createdBy** and **lastMaterialEditor** from controlled data backends.
- **subject.tenant** and **payment.tenant** from trusted mappings, never client-chosen.
- **subject.approvalLimit** from approved authorization sources with version/expiry.
- **time/authentication freshness** from server and IdP/session contracts, never browser timestamps.

**Missing attributes** must never make an SoD condition vanish. If createdBy or trusted actor cannot be determined for a sensitive operation, return **DENY/INDETERMINATE and fail safe per policy**, instead of assuming two actors differ.

### SoD and Multi-Tenant Data

A rule may forbid creator and approver in the **same tenant**, while permitting those roles across two isolated tenants if policy restricts only within-tenant scope. Conversely, users able to switch tenants or global admins may still execute both steps via alternate paths; reviews must inspect **effective cross-tenant permissions**.

### Conflicts Between Rules

If RBAC permits approve while SoD denies self-approval, **permit must not override SoD DENY** where policy designates the SoD constraint non-waivable. The policy engine must specify **combining algorithms, precedence, NotApplicable/Indeterminate semantics**, and the PEP must enforce the final decision.

## 18. Classifying SoD Conflicts and Resolution Decisions

An SoD system may return **conflict**, yet situations differ in nature:

| Type | Definition | Example | Action |
| --- | --- | --- | --- |
| **Actual assignment conflict** | Subject holds a grant set violating SSD. | Assigned Creator + Approver in same scope. | Revoke/adjust access or block activation. |
| **Potential conflict** | Requested grant would create a conflict. | Mover requests new role while old remains. | Block approval/provisioning or revoke-before-grant. |
| **Transaction violation attempt** | Actor tries to run an action violating transaction SoD. | Approving own payment. | DENY before side effects; audit properly. |
| **Confirmed transaction violation** | Conflicting action actually executed. | Same actor created and approved a transitioned payment. | Incident, investigation, impact control, and PEP fix. |
| **Policy mapping gap** | New role/permission unmapped to activity catalog. | Admin override bypasses Approver role. | Add mapping, tests, review role definitions. |
| **Data quality conflict** | Cannot decide because actor/resource identity is missing or wrong. | Missing createdBy, ambiguous account mapping. | Fail safe, fix source, do not assert safety. |
| **Approved exception** | Conflict permitted under a bounded special workflow. | Small org using compensating dual control. | Monitor scope/TTL, independent approval, evidence. |

### States to Separate

**DETECTED** is not **REMEDIATED**. **REMEDIATION_APPLIED** is not **VERIFIED**. A rule is satisfied only once target/IGA state and corresponding API behavior **have been verified**.

## 19. SoD Exceptions and Compensating Controls

Small organizations may lack staff to segregate every duty completely. **Compensating controls** may be needed, yet exceptions must be bounded and approved by an appropriate authority.

### Examples of Compensating Controls

| Risk | Compensating Control to Consider | Limitation |
| --- | --- | --- |
| Insufficient local approvers in a branch. | Remote approval by an independent owner. | Requires a genuinely independent person and API checks. |
| Emergency admin needs two duties during recovery. | Time-bound break-glass, dual control where feasible, session audit, post-review. | Never convert emergency roles into standing global admin. |
| User eligible for both Creator and Approver. | Time-separated JIT activation, independent approval, transaction self-check. | Session separation alone fails to stop self-approval. |
| Legacy workflow lacks an SoD API. | Constrain roles, manual independent reconciliation, alerts, and upgrade roadmap. | Manual post-event review is not equivalent to prevention. |
| Automation must prepare a payment order. | Bot creates; an independent human confirms/approves at the PEP. | The bot controller should not bypass the approval step. |

### Minimum Exception Record

~~~yaml
exceptionId: sod-exc-2026-031
ruleId: SOD-PAYMENT-CREATOR-APPROVER
status: REQUESTED
beneficiaryRef: person-4821
applicationId: finance-portal
tenantId: tenant-vn
activities: [payment.create, payment.approve]
scope: emergency-recovery-only
reason: Approved incident resolution
validFrom: "2026-11-23T03:00:00Z"
validUntil: "2026-11-23T04:00:00Z"
approverRefs: [finance-process-owner, security-duty-owner]
compensatingControls:
  - independent_post_action_review
  - privileged_session_recording
  - tight_transaction_limit
revokeProof: PENDING
~~~

This is an **illustrative** schema. Exceptions are permissible only if **policy allows waiving the specific rule**. If self-approval is designated **non-waivable**, never create an exception to bypass it; redesign the process for an independent reviewer.

### Approval Responsibilities

- **Business process owner** confirms business need and operational impact.
- **Security/SoD owner** evaluates conflict risk and control effectiveness.
- **Application owner** confirms the target actually supports scoped/time-bound enforcement.
- **Independent reviewer** is neither the beneficiary nor an actor in conflicting steps.
- **Auditor** verifies evidence and monitors exceptions; does not become sole operational approver without authority.

### Exception Expiry

After validUntil, connectors/PAM/PEPs must actually revoke or block the excepted access. Check **old tokens/sessions, direct ACLs, API keys, and background jobs** per policy. A ticket reading EXPIRED **does not prove** effective access ended.

## 20. SoD Rule Risk Analysis and Remediation Prioritization

An SoD rule must tie to a **control objective**, violation impact, and business-process scope:

1. **Fraud potential:** can the actor transfer funds, alter payees, or take over accounts?
2. **Data impact:** can the actor self-grant access and export sensitive data?
3. **Control-plane power:** can the actor modify both policies and audits, creating hidden privilege paths?
4. **Blast radius:** affects one payment, one tenant, or the entire enterprise?
5. **Exploitability:** reachable from the Internet, long-lived secrets, lacking independent approval?
6. **Time/propagation:** how quickly can conflicts arise after Mover or JIT activation?
7. **Compensating controls:** actually deployed, and can their effectiveness be verified?
8. **Detection capability:** do logs capture actor history, correlations, and transaction IDs?

No weighted scoring formula decides every rule automatically. For **hard SoD prohibitions**, lower-risk factors must not offset a forbidden conflict. If risk tiers are used, publish the model, owners, rule versions, and escalation criteria.

### Suggested Prioritization

| Level | Example | Response |
| --- | --- | --- |
| **Critical** | Create–approve–execute payment oneself; self-grant global admin and erase audit. | Block immediately per approved flow; incident/security review. |
| **High** | Mover retains old admin rights while receiving conflicting new role. | Revoke/block activation, verify target within short SLA. |
| **Medium** | Role catalog lacks SoD mapping yet no conflicting transactions confirmed. | Investigate promptly, update policy/tests, restrict new grants. |
| **Low/Informational** | Similarly named permissions in completely isolated project scopes. | Verify scope, reduce false positives, and document decision. |

**An unverified conflict** must carry status **POTENTIAL/UNVERIFIED**, neither purged from reports nor assumed to be actual fraud.

## 21. SoD Rules as Policy-as-Code (OPA/Rego)

Illustrative rule preventing a user from self-approving a payment. The following Rego uses **OPA/Rego v1** syntax and assumes inputs are assembled **by the backend from trusted sources**:

~~~rego
package finance.payment

import rego.v1

default allow := false

sod_conflict if {
    input.subject.id == input.payment.createdBySubjectId
}

sod_conflict if {
    input.subject.id == input.payment.lastMaterialEditorSubjectId
}

allow if {
    input.action == "payment.approve"
    input.subject.active == true
    "PAYMENT_APPROVER" in input.subject.roles
    input.subject.tenantId == input.payment.tenantId
    input.payment.status == "PENDING_APPROVAL"
    input.payment.amount <= input.subject.approvalLimit
    input.context.stepUpSatisfied == true
    not sod_conflict
}
~~~

### Test Input

~~~json
{
  "action": "payment.approve",
  "subject": {
    "id": "person-a",
    "active": true,
    "tenantId": "tenant-vn",
    "roles": ["PAYMENT_APPROVER"],
    "approvalLimit": 10000000
  },
  "payment": {
    "id": "pay-201",
    "tenantId": "tenant-vn",
    "createdBySubjectId": "person-a",
    "lastMaterialEditorSubjectId": "person-b",
    "amount": 3000000,
    "status": "PENDING_APPROVAL"
  },
  "context": {
    "stepUpSatisfied": true
  }
}
~~~

Expected result: **allow=false** because actor matches createdBy, even though role, tenant, limit, and step-up are valid. Changing subject.id to an independent approver (and ensuring that actor is not lastMaterialEditor) **allows** the request when all other conditions pass.

### Limitations of the Example

- The rule ignores **historical beneficiary editors**, multi-level approval chains, or emergency overrides.
- It does not resolve **nested groups/role hierarchies**; input roles must be resolved properly by the backend/IAM layer.
- It does not guard against database **TOCTOU** during approval; the PEP/transaction service must check state and actor history consistently.
- OPA does not provision roles, revoke JWTs, or guarantee complete audit logging unless integrated by the PEP.
- If payment input is client-supplied, a malicious client could alter createdBy to bypass the rule. Use only **trusted resource state**.

### Separating Assignment Rules From Transaction Rules

An SSD rule in IGA must evaluate **effective activities resulting after a grant**. Never cite the approve-endpoint Rego policy above as proof that **assignment-time SSD rules** are enforced.

## 22. Java: Checking SSD From Effective Business Activities

The simple model below inspects a set of business activities within the **same scope** to illustrate checking conflicting pairs. In practice, a resolver must handle role inheritance, ABAC conditions, delegated grants, tenants, and timing:

~~~java
import java.util.Set;

record SoDPair(String activityA, String activityB) {
    boolean conflictsWith(Set<String> activities) {
        return activities.contains(activityA)
            && activities.contains(activityB);
    }
}

final class SoDAssignmentPolicy {
    private static final Set<SoDPair> FORBIDDEN_PAIRS = Set.of(
        new SoDPair("payment.create", "payment.approve"),
        new SoDPair("supplier.create", "supplier.approve")
    );

    boolean mayAssign(Set<String> proposedEffectiveActivities) {
        if (proposedEffectiveActivities == null) {
            return false; // Unable to evaluate => fail closed.
        }
        return FORBIDDEN_PAIRS.stream()
            .noneMatch(p -> p.conflictsWith(proposedEffectiveActivities));
    }
}
~~~

Illustrative unit tests:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.util.Set;

class SoDAssignmentPolicyTest {
    private final SoDAssignmentPolicy policy = new SoDAssignmentPolicy();

    @Test
    void rejectsCreatorAndApproverInSameScope() {
        assertFalse(policy.mayAssign(
            Set.of("payment.create", "payment.approve")));
    }

    @Test
    void acceptsIndependentReadOnlyActivity() {
        assertTrue(policy.mayAssign(
            Set.of("invoice.read", "payment.create")));
    }

    @Test
    void failsSafeWhenEffectiveActivitiesUnknown() {
        assertFalse(policy.mayAssign(null));
    }
}
~~~

**Important:** this code **does not enforce scope**. It assumes inputs were filtered by a resolver for the **same tenant/project and time**. Passing an enterprise-wide union of activities can trigger **false positives** across unrelated environments. Failing to resolve wildcards or admin overrides causes **false negatives**.

## 23. Java Pseudocode: Blocking Transaction Self-Approval

For operations requiring **transaction-level SoD**, a backend method can follow this flow:

~~~java
// Illustrative pseudocode, dependent on transaction manager and domain model.
ApprovalOutcome approvePayment(String paymentId, TrustedPrincipal actor) {
    if (actor == null || !actor.isAuthenticated()) {
        return ApprovalOutcome.denied("UNAUTHENTICATED");
    }

    return paymentRepository.inTransaction(() -> {
        Payment payment = paymentRepository.loadForUpdate(paymentId);

        if (payment == null
                || !payment.isPendingApproval()
                || !actor.isActive()
                || !actor.tenantId().equals(payment.tenantId())) {
            return ApprovalOutcome.denied("INELIGIBLE_CONTEXT");
        }

        // createdBy/lastMaterialEditor fetched from trusted storage.
        if (actor.subjectId().equals(payment.createdBySubjectId())
                || actor.subjectId().equals(
                    payment.lastMaterialEditorSubjectId())) {
            audit.recordDenied(actor.subjectId(), payment.id(),
                "SOD-SELF-APPROVAL");
            return ApprovalOutcome.denied("SOD_CONFLICT");
        }

        // Evaluate current permissions and policy at mutation time.
        if (!authorization.canApprove(actor, payment)
                || !sessionPolicy.stepUpFreshEnough(actor)) {
            return ApprovalOutcome.denied("NOT_AUTHORIZED");
        }

        payment.approveBy(actor.subjectId());
        paymentRepository.saveWithVersionCheck(payment);
        outbox.recordPaymentApproved(payment.id(), actor.subjectId());
        return ApprovalOutcome.approved();
    });
}
~~~

### Production Additions Required

1. **Actor source:** trusted security context; never accept approver ID from the client.
2. **History integrity:** prevent users from editing createdBy/lastMaterialEditor to "erase" SoD.
3. **Transaction consistency:** state/role changes/concurrent approves need proper isolation or version checks.
4. **No side effects on DENY:** do not write payments, enqueue jobs/files, or emit messages when blocked.
5. **Idempotent retries:** duplicate requests must not trigger double approvals.
6. **Delegated actions:** log both originating human actor and executing service if workloads are used.
7. **Audit:** rule version, correlation, reason code, never logging bearer tokens or secrets.
8. **Cross-step SoD:** if policy prohibits anyone who edited the beneficiary from approving, use full edit history per design rather than a single arbitrary field.

**Pseudocode never replaces integration tests against real databases/APIs**, because unit tests can PASS while another endpoint, async consumer, or bulk approval skips the PEP.

## 24. Illustrative SQL: Detecting Candidate SSD Conflicts

Suppose a governance application maintains snapshot tables:

- **effective_activity_snapshot**: business activities a subject can execute within a scope after resolving roles/ACLs.
- **sod_conflict_pair**: prohibited activity pairs with ruleId/version and tenant scope.

This is an **illustrative** SQL model, not a standard directory/IGA schema. The goal is finding **candidates** holding two conflicting business activities within a normalized snapshot:

~~~sql
SELECT
    a.measurement_id,
    a.subject_id,
    a.application_id,
    a.tenant_id,
    a.scope_id,
    r.rule_id,
    r.activity_a,
    r.activity_b
FROM effective_activity_snapshot a
JOIN sod_conflict_pair r
  ON a.activity_id = r.activity_a
JOIN effective_activity_snapshot b
  ON b.measurement_id = a.measurement_id
 AND b.subject_id = a.subject_id
 AND b.application_id = a.application_id
 AND b.tenant_id = a.tenant_id
 AND b.scope_id = a.scope_id
 AND b.activity_id = r.activity_b
WHERE a.measurement_id = :measurement_id
  AND a.is_effective = TRUE
  AND b.is_effective = TRUE
  AND r.rule_type = 'SSD'
  AND r.is_active = TRUE;
~~~

### Interpreting Results

- Each result row shows that **within the same snapshot/scope**, the subject holds two activities belonging to a forbidden SSD pair.
- It **does not prove** the subject self-approved a transaction. For transaction-level SoD, inspect actor history per **payment**.
- If the policy is **session-level DSD**, check **simultaneously activated** roles rather than flagging all eligible roles as real violations.
- If activities span **two different systems**, SQL may need business-process correlation instead of equal application_id.
- If role hierarchies, conditional ABAC, or delegated grants were not resolved, results may be incomplete or wrong.
- An application failing to supply a snapshot must be marked **UNVERIFIED**, not clean.

### SQL Checking Signs of Transaction Self-Approval

When business tables store verified actors, a **detective** report can extract suspicious transactions:

~~~sql
-- Illustrative; requires integrity for actor fields and transaction state.
SELECT
    p.payment_id,
    p.tenant_id,
    p.created_by_subject_id,
    p.approved_by_subject_id,
    p.approved_at
FROM payment_audit_view p
WHERE p.status = 'APPROVED'
  AND p.approved_by_subject_id IS NOT NULL
  AND p.approved_by_subject_id = p.created_by_subject_id;
~~~

This query does not replace **pre-commit blocking**. If the application includes material edit steps or delegation, align comparisons with business rules rather than checking only createdBy/approvedBy.

## 25. Designing an SoD Rule Test Matrix

SoD testing requires **positive controls, negative tests, boundary conditions, and JML states**. Test across **granting policies**, **PAM/DSD activation**, and **transaction APIs**.

| ID | Scenario | Expectation |
| --- | --- | --- |
| S01 | User holds only PaymentCreator in scope A. | Valid grant; no false conflict. |
| S02 | User requests PaymentApprover while holding Creator, SSD forbids same scope. | BLOCK before provisioning. |
| S03 | User holds Approver and Creator in two isolated tenants, rule forbids same tenant only. | No false positive from scope confusion. |
| S04 | FinanceAdmin role inherits payment.approve, user holds Creator. | Resolver detects effective conflict. |
| S05 | Approver inherited via two-level nested group. | SSD detects it, not direct groups only. |
| S06 | Direct ACL grants approve despite Approver role removal. | Conflict still detected via effective access. |
| S07 | User eligible for Creator and Approver, DSD forbids only concurrent activation. | Eligibility distinguished from activation. |
| S08 | User attempts to activate two conflicting roles simultaneously. | DSD denies second activation. |
| S09 | User deactivates Creator, activates Approver, and approves own payment. | Transaction-level SoD still DENIES. |
| S10 | Approver approves payment created by independent actor, role/tenant/state valid. | ALLOW; positive control. |
| S11 | Approver approves payment they created themselves. | DENY before side effects. |
| S12 | Approver edits beneficiary then self-approves same payment. | DENY per material-editor rule. |
| S13 | Approver holds role, yet payment is in another tenant. | DENY tenant isolation. |
| S14 | Approver holds role, yet payment is not PENDING. | DENY state guard. |
| S15 | Arbitrary actor sent in request body differs from security principal. | Server ignores forged value. |
| S16 | Backend missing createdBy on sensitive payment. | DENY/fail-safe, never assume creator differs from approver. |
| S17 | Role catalog adds approve to Viewer. | Policy mapping drift detected/reviewed. |
| S18 | Single approve endpoint has PEP, bulk approve lacks it. | Integration/security regression catches bypass. |
| S19 | API returns HTTP 403 after writing APPROVED. | FAILS no-side-effect invariant. |
| S20 | API returns 503 due to database outage. | Not counted as valid SoD DENY; tests must classify outages. |
| S21 | Mover granted Approver while old Creator persists via CRM ACL. | Revoke-before-grant/block activation per policy. |
| S22 | SCIM reports Creator removed, yet API still ALLOWS. | Not VERIFIED; needs remediation. |
| S23 | Pre-Mover JWT still carries Creator claim. | Check revocation/current state within SLA at PEP. |
| S24 | Leaver has previously approved Approver request now arriving late to provision. | Lifecycle revalidation BLOCKS. |
| S25 | Stale Mover event arrives after Leaver. | Does not re-grant conflicting access. |
| S26 | Rehire shares email with old account. | Verify identity link, do not auto-restore historical roles. |
| S27 | Contract expiry passed yet role stays active. | Revoke/verify, do not preserve on old approval. |
| S28 | Requester self-approves own access request. | Backend approval API rejects. |
| S29 | Provisioner alters entitlement after owner signed. | Snapshot/digest mismatch; do not apply wrong scope. |
| S30 | SoD policy editor self-approves that policy change. | Independent governance control. |
| S31 | Break-glass activation time-bound and fully audited. | Permitted only per approved emergency process. |
| S32 | Expired SoD exception yet API still ALLOWS. | FAIL, revoke and verify DENY. |
| S33 | Non-waivable rule given manager-created exception. | DENY; do not bypass hard policy. |
| S34 | CI bot creates and approves release under same principal. | Detect/deny per release SoD. |
| S35 | Two distinct service accounts, yet one user can impersonate both. | Evaluate effective controller; distinct usernames are insufficient. |
| S36 | Production service token carries staging audience. | Token verifier DENIES; never open access because service is trusted elsewhere. |
| S37 | PDP timeout at approve endpoint. | Fail safe per policy, never default ALLOW. |
| S38 | Two concurrent requests approve same payment. | No double-approval; race/TOCTOU controlled. |
| S39 | Two regions run different SoD policy versions. | Detect drift and remediate per rollout/incident process. |
| S40 | Direct role removed yet nested grant preserves effective approve. | Do not close remediation until PEP properly DENIES. |

### Test Oracle: Where Does Truth Come From?

**Expected decisions** must derive from **approved business rules, the SoD matrix, and current lifecycle policy**, never from the production function under test itself. If the production code omits a self-approval check, copying its logic into the test oracle creates **false confidence**.

### Testing Levels

| Level | What Must Be Proven |
| --- | --- |
| **Policy unit test** | Conflict pairs, precedence, missing data, scope, expiry. |
| **Role resolver test** | Hierarchies, nested groups, ACLs, privilege delegation, wildcards. |
| **IGA integration test** | Approval routing, immutable snapshots, pre-grant revalidation. |
| **PAM/DSD test** | Eligible vs. active roles, activation/expiry, step-up. |
| **Application API test** | Transaction self-check, tenant, resource state, no side effects. |
| **JML E2E test** | Mover/Leaver role updates, tokens/sessions, SCIM, target readback. |
| **Fault/chaos test** | PDP/PIP timeouts, stale caches, partial connector failures, out-of-order events. |
| **Audit/reconciliation test** | Violation detection, log completeness, escalation, verified remediation. |

**Testing only whether the UI hides the Approve button is insufficient.** Backend/APIs must reject unauthorized principals, including direct requests, background jobs, or alternate endpoints executing the same activity.

## 26. Practical Walkthrough: Mover From Payment Operations to Control

### Context

An enterprise operates a Finance Portal and ERP connected to IdP/SSO and SCIM. Employee **Mai** works in Payment Operations, holding rights to create payments and edit supplier details. Mai transfers to Payment Control effective 09:00 to become an Approver. Enterprise policy enforces:

- **SSD** prohibits the same subject from holding effective Creator and Approver in **the same VN tenant**.
- **Transaction-level SoD** prohibits an approver from approving payments they created or materially edited.
- **Approval SoD** prohibits Mai from self-approving her own Approver access request.

### Step 1 — Compute Desired State

~~~text
Before 09:00:
  payment.create = ALLOW
  payment.approve = DENY
  supplier.edit = ALLOW

Desired after 09:00:
  payment.create = DENY
  supplier.edit = DENY if no remaining duty
  payment.approve = ALLOW
    only for others' payments, valid tenant/state/limit
~~~

### Step 2 — SoD Preflight

IGA discovers Mai still holds:

| Grant | Source | Actual | Handling |
| --- | --- | --- | --- |
| PAYMENT_CREATOR | IdP group via SCIM. | ACTIVE. | Revoke and read back. |
| PAYMENT_CREATOR_OVERRIDE | Direct role in ERP. | ACTIVE. | Revoke in app, not only IdP group. |
| SUPPLIER_EDITOR | App-local ACL. | ACTIVE. | Verify SoD/business need and handle. |
| PAYMENT_APPROVER | Manager-approved access request. | NOT YET ACTIVE. | Do not activate until SSD gate clears. |

**Approver activation must be blocked** while Creator remains effective in the ERP. A manager's approval cannot override a prohibiting SSD rule.

### Step 3 — Revoke and Verify

1. Remove Creator group at IdP/SCIM.
2. Remove direct Creator role in ERP and unneeded SupplierEditor ACL.
3. Read back exact target account IDs/tenant and handle old sessions/tokens per supported mechanisms.
4. Use non-destructive probes confirming **payment.create DENY** at mandatory PEPs.
5. Record timestamp when VERIFIED, not when the connector returned 200/204.

### Step 4 — Grant Approver and Maintain Transaction-Level Rules

Provision Approver in the right scope only once SSD has no conflicts. Mai may approve payments created by **An** if test data satisfies conditions, yet must receive DENY on payments created by **Mai** prior to the Mover. Here **SSD and transaction-level rules complement each other**: revoking Creator going forward **does not erase the fact that Mai created historical payments**.

### Step 5 — Probe Conflict Paths

| Probe | Expectation |
| --- | --- |
| Mai creates a new payment using a pre-Mover token. | DENY within SLA. |
| Mai approves a payment Mai created pre-Mover. | DENY because createdBy remains Mai. |
| Mai approves a payment created by An in the same tenant, valid state. | ALLOW when all conditions pass. |
| Mai approves an SG tenant payment. | DENY, even though Approver role is valid in VN. |
| Mai calls an admin endpoint to re-grant Creator to herself. | DENY lacking authority and SoD gate. |
| A bot controlled by Mai calls the create API post-Mover. | Check delegated/workload access; do not assume distinct actor. |
| Stale Creator-grant event arrives post-revoke. | No re-grant thanks to revision/reconciliation. |

### Step 6 — Close Record

Audit records **policy version, expected decisions, target IDs, role mappings, reviewer/approvals, revoke/activate timestamps, test evidence, and exceptions**. Mark VERIFIED only once mandatory provisioning channels align and both positive/negative probes pass.

**Lesson:** SoD must protect both **what can be granted** and **how access is used**. A Mover stripped of the Creator role still **cannot self-approve transactions previously created**; and a user approved by a manager for Approver still cannot activate it while Creator remains effective.

## 27. Governing SoD Rule Changes

SoD rules are not immutable configurations. They must be governed as **versioned policies with accountable owners**, because app features, role definitions, and business processes evolve continually.

### Safe Change Workflow

~~~mermaid
flowchart TD
    A["Business process or role catalog changes"] --> B["Propose new SoD rule / mapping version"]
    B --> C["Business & security risk review"]
    C --> D["Conflict matrix + allow/deny test cases"]
    D --> E["Policy simulation / staging integration tests"]
    E --> F{"Pass positive and negative tests?"}
    F -->|No| R["Fix rule, mapping, or workflow"]
    R --> D
    F -->|Yes| G["Independent approval"]
    G --> H["Controlled canary / policy rollout"]
    H --> I["PEP/IGA readback + production-safe probes"]
    I --> J{"Version and decisions match?"}
    J -->|No| K["Controlled containment / rollback"]
    J -->|Yes| L["Audit + monitor drift and false denies"]
~~~

### Mandatory Change Controls

1. **Stable rule ID/version** and description of the business conflict.
2. **Business owner** confirms which tasks genuinely conflict.
3. **Security/SoD owner** defines hard DENYs, exception eligibility, and conflict handling.
4. **Permission mapping version** updates whenever roles gain actions, inherit roles, or add APIs.
5. **Independent test oracles**, covering positive, negative, scope boundaries, and JML.
6. **Deployment separation of duties**: rule authors must not act as sole approver/deployer/verifier.
7. **Canary and rollback** assess the risk of reopening past gaps.
8. **Actual deployed version** read back at IGA/PDP/PEP, not merely checked in Git.
9. **Audit/metrics** tracking false allows, false denies, conflict backlogs, and propagation.

### Caution on Shadow Evaluation

A rule running in **shadow mode** can log "would DENY" without blocking transactions. Shadow data helps assess pre-deployment impact, **not prove the rule is enforced**. Post-deployment, verify PEPs and test transactions within authorized scope.

### Do Not Roll Back Unconditionally to Less Secure Policies

When a new SoD rule blocks self-approval, a naive rollback to an older policy **reopens self-approval paths**. Rollback plans must preserve risk controls via feature gates, baseline rules, or equivalent approved protections.

## 28. Audit, Metrics, and SoD Enforcement Evidence

SoD audits must answer **who can do what, which policy applied, where decisions ran, what transactions recorded, and whether access was genuinely revoked**.

~~~yaml
eventType: SOD_DECISION
correlationId: req-2026-4821
policyRuleId: SOD-PAYMENT-SELF-APPROVE
policyRuleVersion: 3
subjectRef: person-4821
application: finance-portal
action: payment.approve
resourceRef: pay-201
tenantRef: tenant-vn
decision: DENY
reasonCode: SOD_SELF_APPROVAL
enforcementPoint: finance-api-approval
observedAt: "2026-11-23T03:12:00Z"
sideEffectsCommitted: false
~~~

This example only illustrates a schema. IDs and actor history can also constitute personal data; enforce read restrictions, retention limits, and data minimization. **Never log access tokens, refresh tokens, passwords, private keys, secrets, or sensitive full payloads.**

### Evidence Types to Retain

| Evidence | Purpose |
| --- | --- |
| SoD rule ID/version + business owner | Proves which rule was active and why. |
| Role-to-activity catalog version | Shows which permissions the conflict resolver expanded. |
| Current HRIS/IGA state revision | Links accurately to JML and timelines. |
| Stable subject/target identity mapping | Prevents merging wrong users or workloads. |
| Access request/approved snapshot | Shows what was approved, by whom, and in what scope. |
| Policy decision at IGA/PDP | Shows expected allow/deny per rule. |
| PEP/API response and no-side-effect check | Proves real enforcement. |
| Target role/group/ACL readback | Proves revokes/grants applied at target systems. |
| Event/transaction actor history | Detects self-approval, impersonation, and conflicting chains. |
| Exceptions/compensation/expiry | Separates unauthorized violations from controlled exceptions. |
| Incident/remediation verifiedAt | Tracks resolution status and revocation latency. |

### Useful KPIs

| KPI | Interpretation | Do Not Confuse With |
| --- | --- | --- |
| **SSD conflict count** | Subject–scopes holding verified conflicting entitlement sets. | Total role count in directory. |
| **Potential conflict requests blocked** | Conflicting requests blocked pre-grant. | Fraudulent transactions that actually occurred. |
| **Transaction SoD denied events** | Requests denied for SoD at PEPs. | Succeeded violations; some denials may be user errors. |
| **Confirmed SoD violations** | Conflicting transactions actually committed, with evidence. | Requests that were merely denied. |
| **SoD remediation verification rate** | Conflicts remediated and verified at target. | Tickets manually marked resolved. |
| **Mover overlap duration** | Time two SSD-forbidden activities stayed concurrently effective post-Mover. | Time until SCIM response. |
| **Unreviewed exception count** | Exceptions lacking owner/approval or past expiry. | Valid time-bound exceptions. |
| **Policy mapping coverage** | Critical activities/roles/endpoints mapped and tested. | Percentage of code lines covered. |
| **Cross-system detection coverage** | Multi-app business flows having correlation/SoD checks. | Single-app coverage metrics. |
| **False denial impact** | Valid tasks blocked due to bad rules/scopes. | Measure of fraud prevented by SoD. |
| **Critical unverified paths** | API/worker/token paths unable to verify enforcement. | Zero conflicts; missing data is not safety. |

### Do Not Rank Success by DENY Counts Alone

A system returning DENY to everything blocks every transaction while failing the business. Evaluate whether **legitimate authorized workflows succeed**, **conflicting paths are denied**, and **insufficient-evidence cases** are surfaced.

## 29. Common Mistakes When Writing or Applying SoD Rules

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Banning only two role names. | Misses admin overrides, nested groups, ACLs, and role inheritance. | Bind rules to business activities; resolver computes effective access. |
| Confusing SSD with transaction-level SoD. | User logs out/switches roles and self-approves older transactions. | Check actor history on resources, not just session roles. |
| Treating MFA as an SoD substitute. | Strongly authenticated users still self-create–self-approve. | Separate independent actors/approvals and check transactions. |
| Blocking only the UI Approve button. | Direct backend calls still execute. | PEP authorization and integration tests. |
| Checking only at request time, not pre-provisioning. | Access changes create conflicts post-approval. | Revalidate with current HR/IGA state and revision. |
| Treating SCIM/IdP success as conflict cleared. | Local roles/caches/tokens still ALLOW. | Target readback and effective-access probes. |
| Checking only direct roles. | Nested groups or direct ACLs still permit actions. | Resolve all relevant grant sources. |
| Ignoring transaction object/resource. | Over-blocks independent-project users or misses self-approval. | Scope accurately by tenant/resource/actor history. |
| Using client-supplied actorId. | Enables spoofing another approver. | Actor from verified principal; immutable provenance. |
| Rules failing to handle missing createdBy. | Null treated as "different," enabling self-approval. | Fail safe when critical attributes are missing. |
| Ignoring material transaction editors. | Actor edits payee then self-approves. | Rules covering material edit history. |
| Treating two differently named service accounts as independent. | One person controls both via secrets/trusts. | Check effective controllers and delegations. |
| Exceptions lacking expiry/owner. | Emergency access becomes standing access. | TTL, independent approval, compensation, and verified revoke. |
| Letting risk scores offset hard SoD. | Prohibited rules bypassed by averaged scores. | Hard gates before scoring and clear policy precedence. |
| Ignoring concurrency. | Two transactions/approvals slip through a race window. | Transaction/version guards and tests. |
| Marking remediation complete on connector HTTP 204. | Violations still happen at the PEP. | Verify DENY/no side effects and target readback. |
| Treating HTTP 503 as policy-correct denial. | Outages confused with SoD controls. | Positive controls and reason-code evidence. |
| Not updating mappings when roles change. | Policy guards old role names, misses new permissions. | Versioned entitlement catalog and change gates. |
| Using email as stable identity. | Mis-mapping upon rehire or across tenants. | Stable subject IDs and verified target mappings. |
| Ignoring Mover/Leaver during conflict investigation. | Residual old rights skew or resurrect conflicts. | Event-driven reconciliation and measured latency. |
| Watching violation counts without coverage. | False confidence because legacy/async paths go unmeasured. | Surface UNVERIFIED and risk-based coverage. |

## 30. Acceptance Checklist for an SoD Rule Set

1. **Clear business purpose:** each rule explains actual risk, owner, and applicable systems.
2. **Rule identity/version:** ID, version, policy precedence, and change approvals recorded.
3. **Activity mapping:** all major roles, inherited/nested groups, ACLs, admin overrides, and delegated capabilities covered.
4. **Right constraint type:** SSD, DSD, transaction-level, approval SoD, or detective rules clearly separated.
5. **Proper scope:** tenant, project, resource, environment, time, and actor history defined.
6. **Trusted identity:** stable subject IDs and reliable HRIS/IdP/SCIM/target mappings.
7. **Trusted resources:** createdBy, last editor, transaction state, and limits come from the backend, never untrusted inputs.
8. **Assignment gate:** access requests/provisioning evaluate SoD against post-grant effective rights.
9. **Activation gate:** PAM/DSD restricts active roles and TTLs per policy.
10. **Runtime enforcement:** all critical API/bulk/async/commit paths invoke the PEP and block self-approval.
11. **Concurrency:** no TOCTOU/double approval/partial transaction bypasses.
12. **JML:** Joiner baselines, Mover overlaps, Leaver revocations, rehires, and contractor expiries checked.
13. **Tokens/sessions:** never assume access is gone merely by removing an IdP group/SCIM membership.
14. **Workloads/impersonation:** service identities and anyone controlling them included in rule scope.
15. **Exceptions:** non-waivable rules cannot be bypassed; allowed exceptions have authority, scope, TTL, and controls.
16. **Positive tests:** legitimate business flows continue running without false denies from bad scopes.
17. **Negative tests:** assignment conflicts, self-approvals, cross-tenant attempts, missing attributes, and privilege bypasses blocked.
18. **Fault tests:** PDP/PIP outages, stale caches, event replays, role drift, and connector failures handled safely.
19. **Remediation proof:** mark VERIFIED only after target/PEP effective access matches desired state.
20. **Audit:** policy reason, actor, resource, correlation, and timestamps traceable without logging secrets.
21. **Coverage reporting:** unverified targets/endpoints/roles surfaced as UNVERIFIED with owner and deadline.
22. **Continuous review:** role catalog changes, releases, access reviews, JML, and incidents trigger proper re-evaluation.

**SoD succeeds when rules are specified, provisioned accurately, and enforced consistently**, not merely when a role-pair list is configured in IGA.

## 31. Self-Check Questions

**Q1.** How does SoD differ from least privilege?

**Answer:** Least privilege restricts access to what is needed; SoD prevents **one principal from controlling conflicting steps**. Two roles both needed for a job do not prove permission to use them on the same transaction.

**Q2.** At what points do SSD and DSD differ?

**Answer:** SSD restricts **concurrent assignment/holding of access**; DSD restricts **role activation/use** per session or context. Transaction-level SoD also checks actor history per resource.

**Q3.** Why is a user who logged out of the Creator role still barred from self-approving an older payment?

**Answer:** Historical createdBy still points to that user. Transaction-level SoD checks the subject who created/edited the payment, not only active roles in the new session.

**Q4.** Why not compare only the PaymentCreator and PaymentApprover role names?

**Answer:** Permissions may arrive via FinanceAdmin, nested groups, direct ACLs, delegation, or workloads. Business activity mapping and effective-access computation are required.

**Q5.** Someone holds Creator in tenant A and Approver in tenant B. Is that a violation?

**Answer:** Depends on **rule scope**. If SSD forbids only same-tenant holding and no cross-tenant control exists, not necessarily a conflict. If enterprise policy forbids globally, the outcome differs.

**Q6.** SoD was checked at access request time; why recheck right before provisioning?

**Answer:** HR state, roles/ACLs, entitlement definitions, or SoD policy can change between approval and grant; rechecking prevents provisioning newly conflicting access.

**Q7.** IdP reports the user lost the Creator group; is that enough to enable Approver?

**Answer:** Not yet. Check app-local roles, ACLs, tokens/sessions, and effective PEP actions, especially if SSD requires revoke-before-grant.

**Q8.** Can a user with strong MFA self-approve a transaction they created?

**Answer:** No, if SoD policy forbids it. MFA verifies identity; it does not establish controller independence.

**Q9.** Do two distinct service accounts guarantee SoD?

**Answer:** No, if the same person/workload controls both via secrets, assume-role, or pipelines. Evaluate real controllers and delegations.

**Q10.** If an SoD rule lacks trusted createdBy, should it default to ALLOW?

**Answer:** No. For decision-critical data, fail safe per policy and flag missing data for remediation rather than assuming creator differs from approver.

**Q11.** SCIM returns success removing a role, yet the API still ALLOWS. What is the remediation status?

**Answer:** Not yet VERIFIED; address caches, sessions, direct grants, or other access paths, then run negative target probes.

**Q12.** Can a manager accept risk for every SoD conflict?

**Answer:** No. **Non-waivable constraints** cannot be waived by routine approval; exceptions exist only when policy allows, with proper authority and compensating controls.

**Q13.** Why is blocking self-approval in the UI insufficient?

**Answer:** Users can call endpoints directly, via bulk APIs, or async jobs. Backend/PEPs and transaction commits must enforce SoD independently of the UI.

**Q14.** Which test suites should verify SoD rules?

**Answer:** Policy unit, effective role resolver, IGA approval/provisioning, PAM activation, transaction-level API, JML/SCIM, concurrency/fault tests, and audit/reconciliation with positive/negative controls.

**Q15.** Which evidence proves SoD rules are actually enforced?

**Answer:** **Verified DENY** evidence for conflicting actions, no unauthorized side effects, legitimate access still ALLOWED, role/ACL readbacks, policy versions, and trusted actor/resource data. Raw blocked-request counts alone are insufficient.

---

**Takeaways:** **SoD rules are not merely a table prohibiting two roles from coexisting.** Distinguish **SSD at grant time, DSD at activation time, and transaction-level SoD during business execution**, grounded in **business activities, effective permissions, resource scopes, actor history, and trusted data sources**. Within IAM **Joiner–Mover–Leaver**, rules must be rechecked pre-provisioning, on role transitions, and at execution APIs—accounting for **IdP/SSO, SCIM, RBAC/ABAC, service accounts, sessions/tokens, and residual access**. Only when **legitimate access works and conflicting actions are genuinely blocked**, backed by audit evidence and transparent exception handling, does an organization achieve segregation of duties.
