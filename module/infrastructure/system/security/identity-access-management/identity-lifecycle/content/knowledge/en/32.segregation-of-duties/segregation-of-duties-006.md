# SoD Exceptions in IAM: Approval, Compensating Controls, and Revoking Conflicting Access

## 1. What Is an SoD Exception?

**Segregation of Duties (SoD)** is the principle of preventing a single principal from executing end-to-end sensitive steps that should receive independent oversight. The objective is not merely restricting access, but **reducing the ability to self-approve, alter outcomes, conceal misconduct, or bypass a business control layer**.

An **SoD exception** occurs when an organization **considers permitting a combination of permissions or duties that conflict under normal SoD rules**, backed by a demonstrated business justification and an **authorized risk-acceptance decision**, accompanied by **explicit compensating controls, scope, and time limits**.

For instance, Finance requires that whoever **creates a vendor** must not **approve payments to that vendor**. A small enterprise lacking staff may briefly need one employee to perform both duties. That creates an **SoD conflict**; to proceed, the organization must decide whether **independent per-transaction verification** sufficiently reduces risk. You cannot simply attach an "exception" label and let that person create and self-approve all payments.

Core principle:

> **An SoD exception is not an exemption from all controls.** It is a risk-governance decision with an owner, conditions, time bound, enforcement evidence, and an exit plan.

Across the **Joiner–Mover–Leaver (JML)** **Identity and Access Management (IAM)** lifecycle, exceptions can arise during newcomer provisioning, temporary dual-hatting, job handovers, or emergency incident recovery. Exception management must connect **HRIS, IAM/IGA, IdP/SSO, SCIM, RBAC/ABAC/PBAC, workload identities, audit, and account reconciliation** to prevent conflicts from lasting indefinitely.

## 2. Why Does SoD Need Exceptions Rather Than Blanket Denials?

Ideally, conflicting duties belong to distinct principals. Operational constraints sometimes intervene:

- Small teams lack enough staff to split every business step.
- An employee temporarily holds **approved dual duties** during a project handover.
- The primary owner is on leave, requiring a defined backup.
- Incident recovery procedures demand rapid actions in production.
- Legacy systems have coarse roles unable to separate permissions by duty.
- Special scenarios require one person to both operate and verify integrity of specific outcomes.

**Need alone does not create entitlement.** Before using an exception, check whether better options exist—assigning an independent person, redesigning workflows, narrower roles, **Just-in-Time (JIT)**, **Privileged Access Management (PAM)**, or transaction-level SoD controls.

Exceptions may be necessary yet always introduce **residual risk**. Not every conflict may receive an exception: internal policies, contractual duties, or applicable regulations may designate certain duty pairs **non-waivable**. This lesson does not assume every SoD rule can be overridden.

## 3. Distinguishing SoD Violations, SoD Exceptions, and Compensating Controls

| Concept | Meaning | Example |
| --- | --- | --- |
| **SoD rule** | Approved segregation-of-duties rule | A payment creator must not self-approve that payment |
| **SoD conflict** | Two permissions or duties that can conflict | One person holds CreatePayment and ApprovePayment |
| **SoD violation** | Prohibited condition actually occurs or access breaches policy | User self-approves a transaction they created against policy |
| **SoD exception request** | Proposal to handle a conflict outside normal rules | Requesting one-month dual coverage |
| **Approved SoD exception** | Exception accepted by an authorized party with conditions | Allowed to hold both roles, provided transactions receive independent review |
| **Compensating control** | Alternate/mitigating control reducing risk | Independent reviewer checks transactions prior to disbursement |
| **Residual risk** | Risk remaining after controls are applied | Collusion or control failure remains possible |
| **Unauthorized override** | Bypassing rules without valid basis | Self-editing policy to grant admin rights |

**A detected conflict is not necessarily an actual transaction violation.** Holding both roles may violate **static SoD** even before using access; under **dynamic SoD**, holding both may be allowed provided **two conflicting steps are never executed on the same transaction**.

**An approved exception does not prove compensating controls are operating.** Verification in workflows/PDP/PEP and control evidence are needed, not merely an approval ticket.

## 4. Static SoD and Dynamic SoD: Where Do Exceptions Apply?

| Model | Rule | Example | Implication for Exceptions |
| --- | --- | --- | --- |
| **Static Separation of Duties (SSD)** | Must not concurrently hold conflicting role combinations in defined scope | One user must not hold UserCreator and PrivilegeApprover in the same tenant | Check whether roles can split, alternate by schedule, narrow scope, or permit an allowed exception |
| **Dynamic Separation of Duties (DSD)** | May hold roles, yet must not activate/use concurrently under conditions or on the same transaction | An employee can create and approve, yet must not approve vouchers they created | Enforce at action execution time and by transaction context |
| **Workflow/four-eyes control** | An action requires an independent verification step | Changing payment limits requires second-person confirmation | Exception must state who verifies, when, and with what evidence |
| **Conflict-of-interest policy** | Interested parties must not decide their own matters | Subject must not approve an admin request for themselves | Cannot shift the approve button to the same identity via another account |

**Static conflicts** examine **holdable permission sets**. **Dynamic conflicts** depend on **who acted earlier, on which object, under which relationship**, so checking IdP group membership alone is usually insufficient.

For example, **CREATE_INVOICE** and **APPROVE_INVOICE** might sit on one account while DSD policy forbids **approve(invoice)** whenever **invoice.createdBy == subject**. That control binds to the **transaction object**; an exception in the role catalog must not disable that logic without risk approval and proper substitute controls.

## 5. Examples of SoD Conflicts in IAM and Business Operations

| Permission A | Permission B | Combined Risk | Typical Control |
| --- | --- | --- | --- |
| CreateVendor | ApproveVendorPayment | Create payee and self-disburse funds | Two distinct people or independent transaction approval |
| CreateInvoice | ApproveInvoice | Self-create and self-approve invoices | Enforce creator != approver |
| CreateIdentity | GrantPrivilegedRole | Create identity and self-grant admin | Separate provisioning and privileged approvals |
| RequestPrivilegedAccess | ApprovePrivilegedAccess | Self-approval | Independent approver per policy |
| DevelopCode | ApproveCodeAndDeploy | Skip change checks | Independent code review, deployment gates |
| ManageSecrets | AlterAuditLogs | Use credentials then erase trails | Separate access and immutable/independent logs |
| ChangeFinancialLimits | AuthorizeTransactions | Raise own limits and transact | Additional approval, caps, and post-review |
| ModifyIAMPolicy | DisableSecurityDetection | Open access and suppress alerts | PAM/JIT, scope limits, independent audit |

This list is purely illustrative. An SoD conflict requires a **rule ID, control objective, tenant/resource scope, conditions, and authoritative source**. Never use a global role name like Admin to assume every combination conflicts identically.

**Permission combinations may conflict only within the same tenant or resource.** An invoice creator in org-a does not automatically violate an invoice approval rule in org-b when the two scopes are fully isolated and policy sets no cross-org restriction.

## 6. Conflicting Permission Pairs Differ From Excess Privileges

**Least Privilege** asks whether each permission is necessary. **SoD** asks whether **combining permissions or execution steps** creates an opportunity to bypass independent oversight.

An employee might genuinely need both **ManageInventory** and **ApprovePurchase** for two valid tasks, yet the combination stays risky if they can **place orders, alter inventory, and approve the same transaction**. Conversely, an **OrganizationAdministrator** role alone can be overly broad for a duty even without conflicting against another role.

When reviewing an exception:

1. Determine **effective permissions**, not solely role names.
2. Analyze **risk paths**: which steps can be performed on which resources?
3. Check **static, dynamic, workflow SoD**, and indirect permissions.
4. Compare against **least privilege** to verify whether both are truly needed.
5. Consider exceptions only for conflicts **genuinely unavoidable via better design**.

An exception request is not a license to **tack on unneeded permissions**. Separate **basis for granting the entitlement** from **basis for accepting the SoD conflict** as two traceable decisions.

## 7. Prerequisites Before Proposing an Exception

A request should demonstrate:

- **Specific business need**: task, deliverable, timing, and impact if unperformed.
- **Verified identity**: verified beneficiary, requester, employment relationship, or workloadId.
- **Explicit scope**: roles/permissions, actions, application, resources, tenant, and environment.
- **Identified conflict**: SoD rule ID and the two or more conflicting access paths.
- **Alternatives considered**: reassigning to others, narrower permissions, JIT/PAM, workflow adjustments.
- **Risks and compensating controls**: conditions reducing abuse probability or enabling detection.
- **Owner and independent approvers**: accountable access owner and authorized risk acceptor.
- **End date**: endAt or termination condition tied to the project/incident.
- **Revocation plan** and **verification method** at target systems.

If a requester omits resources or asks for **indefinite all-tenant Admin** "just in case," evidence is insufficient to evaluate a sound exception. Narrow the request or deny per policy.

## 8. End-to-End SoD Exception Handling Process

~~~mermaid
flowchart TD
    A["Access request / Recertification / Conflict detected"] --> B["Identity correlation and SoD rule matching"]
    B --> C{"Real conflict within scope?"}
    C -->|"No / ambiguous data"| D["Fix data or investigate; do not auto-grant"]
    C -->|"Yes"| E["Evaluate non-exception options"]
    E --> F{"Eliminate conflict via narrower scope?"}
    F -->|"Yes"| G["Select non-conflicting role/relation/scope"]
    F -->|"No"| H["Assess risk and compensating controls"]
    H --> I{"Rule permits exceptions?"}
    I -->|"Non-waivable"| J["REJECT / redesign process"]
    I -->|"Conditionally allowed"| K["Independent approval, scope, expiry, and owner"]
    K --> L{"Approved?"}
    L -->|"No / timeout"| J
    L -->|"Yes"| M["Revalidate JML + role + policy pre-grant"]
    M --> N["Provision/Activate exception per policy"]
    N --> O["PEP/workflow enforces compensating controls"]
    O --> P["Monitoring, audit, review, and incident response"]
    P --> Q["Expiry / Mover / Leaver / emergency revoke"]
    Q --> R["Revoke grant and exception, target readback"]
    R --> S{"Properly scoped Deny verified?"}
    S -->|"Yes"| T["VERIFIED_CLOSED"]
    S -->|"No/UNKNOWN"| U["BLOCKED/UNVERIFIED, owner and SLA"]
    U --> R
~~~

The workflow does not finish at **Approve**. For risky permissions, verify that **compensating controls actually run** and **access terminates on time**. When rejected, APIs/connectors must never silently provision the role via an alternate branch.

## 9. Separating Requester, Beneficiary, and Approver

| Role | Responsibility | Must Not Assume |
| --- | --- | --- |
| **Requester** | Propose exception and supply justification | Self-approving their own request |
| **Beneficiary** | Person/workload receiving access or action capability | Self-accepting risk without authority |
| **Line manager/sponsor** | Confirm job duties and subject need | Replacing data/resource owners for every approval |
| **Resource/business owner** | Assess impact and approve within resource scope | Waiving hard security controls |
| **Risk/security/IGA owner** | Inspect SoD, residual risk, and exception authority | Granting arbitrary access outside governance |
| **Control owner** | Design/verify compensating controls | Documenting controls without operating them |
| **Provisioning actor** | Apply approved decisions accurately | Altering role/scope/expiry beyond approval |
| **Independent monitor/auditor** | Monitor, inspect evidence, and assess impact | Serving as sole creator and verifier of access |

A manager may submit a request for an employee, or a service owner for a workload. **Requester is not always beneficiary**, and approvers must never be derived from the requester's email domain.

**Independent approval** must be checked against real identities, not merely display accounts. A person must not bypass self-approval controls by signing into a secondary account sharing the same person identity.

## 10. Exception Approval Authority Differs From Standard Access Approval

For ordinary roles, a resource owner may approve access needs. **Accepting an SoD conflict**, however, is an additional risk decision. Organizations may require:

1. **Business owner** confirming no reasonable alternative exists.
2. **Resource/data owner** evaluating resources and scope.
3. **Security/IAM governance** verifying the rule permits exceptions and validates compensating controls.
4. **Risk owner** authorized to accept residual risk within defined thresholds.
5. For sensitive transactions, **an independent reviewer** enforcing controls at the transaction level.

Not every request requires exactly five steps; routing must be defined in **policy and risk tiers**. What matters is **never letting conflicted parties self-accept their own risk**, and never treating routine manager approval as an SoD waiver.

If an authorized reviewer **times out, leaves (Leaver), or loses approver roles**, the system must **escalate/reassign properly** or hold **PENDING/BLOCKED**, never treating silence as consent.

## 11. When Exceptions Should Be Denied

Exceptions should be denied or sent for redesign when:

- Policy/regulation designates the rule **non-waivable**.
- No valid duty basis exists or risk is unacceptable.
- Feasible duty-separation options exist without unreasonable impact.
- Requested access is broader than the task or lacks tenant/resource bounds.
- No **accountable owner** or valid independent approver exists.
- Identity/account mapping cannot be resolved reliably.
- No sufficiently effective compensating control covers the primary risk path.
- Expiry or revocation plan is missing where policy requires bounds.
- Beneficiary is a Leaver or lacks an active sponsor relationship.
- The exception asks to disable logging, hide audits, or self-approve without independent checks.

**Unverifiable privileges at target systems** represent a risk factor that must never be masked by an "APPROVED" tag ignoring observability gaps.

## 12. What Is a Compensating Control?

A **compensating control** is a mechanism applied when standard segregation of duties cannot be implemented directly, designed to **prevent, limit, or promptly detect** the behavior SoD aims to stop.

For example, if the same person enters data and submits expense approvals, a compensating control might require **another person to independently check supporting documents, amounts, and payees before payment execution**.

Control categories:

| Category | Example | Limitation |
| --- | --- | --- |
| **Preventive** | API blocks users from approving transactions they created | Must be enforced server-side on the same object |
| **Detective** | Daily transaction reconciliation by an independent reviewer | Does not stop immediate transactions; requires incident SLAs |
| **Corrective** | Revert erroneous changes, revoke credentials, investigate | Some impacts may be irreversible |
| **Limiting** | Value caps, project scopes, short TTLs, JIT activation | Reduces blast radius without eliminating all risk |
| **Oversight** | Session recording, owner alerts, post-reviews | Must protect logs from alteration/deletion by monitored actors |

**Post-event detection is not automatically equivalent to prevention.** For irreversible transactions or sensitive data, logging and month-end review may be insufficient to accept risk.

## 13. Designing Compensating Controls That Meet SoD Objectives

A solid compensating control specifies:

1. **Control objective:** which risk is mitigated? E.g., prevent self-disbursement.
2. **Control owner:** who operates it, free of conflict of interest with the beneficiary?
3. **Trigger and population:** which transactions/resources are checked, ensuring batch/API paths are not missed?
4. **Frequency and timing:** before decisions take effect or after, and acceptable latency?
5. **Independence:** the verifier is never the actor who initiated the controlled action.
6. **Evidence:** logs, signatures/approvals, case IDs, immutable events, reconciliation outcomes.
7. **Failure handling:** when the control fails to run, does the system block or raise an incident per risk policy?
8. **Testing:** are negative tests run proving the control cannot be bypassed?
9. **Sunset:** how does the control terminate or adjust upon exception expiry?

For instance, if a control requires **daily review of all transactions created by the exception holder**, prove the system does not miss transactions coming via **APIs, bulk imports, batch jobs, or mobile interfaces**.

Never claim "logging enabled" as sufficient control when the exception holder can also **delete or edit logs**, or when nobody is assigned to review them.

## 14. Role-Level vs. Transaction-Level SoD Exceptions

Policy may allow a **role-assignment exception** while still **enforcing transaction-level SoD**.

Example:

~~~text
Subject: accountant-482
Roles:
    InvoiceCreator
    InvoiceApprover

Approved role-level exception:
    May hold both roles from Dec 1 to Dec 15
    Applies only to org-a, cost-center C7

Transaction-level rule:
    invoice.createdBy != currentApprover.identityId
    invoice.organizationId == currentApprover.authorizedOrganizationId
    invoice.amount <= approvedLimit

Decision:
    Despite holding both roles, may not self-approve invoices created by self.
~~~

This carries far lower risk than an exception allowing **one person to complete every step alone**. If business truly requires **the same person executing both steps on the same transaction**, that represents a higher risk tier needing stronger approvals and compensating controls—or may simply be prohibited.

**Role permissions do not prove runtime compliance with SoD.** Track actor history, transactions, and PEP/workflow decisions.

## 15. Business Example: Creating and Approving Vendors

A company enforces:

| Step | Role | Principal to Segregate |
| --- | --- | --- |
| Create vendor profile | VendorCreator | Person A |
| Verify vendor info | VendorVerifier | Person B |
| Approve payment | PaymentApprover | Person C or independent person per policy |

If staffing drops during peak week and the company wants A to hold VendorVerifier as well, determine:

- May A **self-verify profiles created by A**?
- If not, does the workflow enforce **creator != verifier**?
- If A only verifies others' profiles, the role conflict may be solved via **dynamic SoD** rather than transaction waivers.
- If self-verification is unavoidable, is there an **independent third party checking before payment** alongside amount or vendor caps?
- Does the exception specify **time window, resource list, and owner**?

Exception scenarios should favor **transaction-object constraints**. Never use "granted both roles, therefore permitted all steps" as control evidence.

## 16. SoD Exceptions in IAM Administration: Who Creates Accounts, Who Grants Admin?

A classic conflicting combination:

| Role | Capability |
| --- | --- |
| **IdentityProvisioner** | Create and update accounts |
| **PrivilegedAccessApprover** | Approve privileged role grants |
| **RoleGrantOperator** | Execute approved grants |
| **AuditLogAdministrator** | Configure/inspect certain logs |

If one person can **create accounts, self-approve admin grants, and erase trails**, they can establish unmanaged access paths. An IAM operations exception must:

1. Separate **request intent** from **access approval** and **provisioning commands**.
2. Restrict roles, target tenants, and duration when dual-hatting is unavoidable.
3. **Forbid self-approval** in workflows by verified person identity.
4. Maintain **independent audit** immutable to the operator.
5. Verify **approved grants match applied roles/scopes/expiries**.
6. Monitor accounts/groups created during the exception window.
7. Revoke temporary roles and relevant sessions/tokens, then reconcile.

**A secondary account or service account must not mask one natural person controlling the whole chain.** Inspect owners and actors at every step, not just distinct usernames.

## 17. Risk Assessment Before Approving Exceptions

Not all conflicts carry identical severity. Dimensions to assess:

| Dimension | Question |
| --- | --- |
| **Business impact** | If work halts without an exception, what is the loss? |
| **Fraud/abuse opportunity** | Can the subject initiate and finish a sensitive transaction alone? |
| **Resource sensitivity** | Are data/resources production, financial, or personal data? |
| **Privilege breadth** | Is action/resource scope one project or enterprise-wide? |
| **Duration** | One shift, two weeks, or unbounded? |
| **Number of affected users** | One subject or an entire group? |
| **Detection quality** | Do independent controls catch all action paths? |
| **Reversibility** | Can a change or payment order be reversed? |
| **Compensating strength** | Preventive controls or solely post-facto review? |
| **Residual risk appetite** | Who holds authority to accept remaining risk? |

### Illustrative Risk Statement

~~~text
Risk:
    Employee can create and approve the same transaction,
    leading to bypassing independent checks.

Likelihood drivers:
    Conflicting permission set, standing access, incomplete monitoring.

Impact drivers:
    Transaction limits, fund transfer capability, exposed data.

Proposed controls:
    Block self-approval in backend; second person confirms before release;
    restrict cost-center and amount; shift-scoped JIT; independent audit.

Residual risk:
    Assessed/accepted by authorized risk owner;
    never assumed zero merely by adding controls.
~~~

No single scoring formula fits every enterprise. **Risk scores** help prioritize reviews; they never replace authorized sign-off or non-waivable hard denies.

## 18. Scope and Duration: Keep Exceptions as Narrow as Possible

An exception should specify at least:

~~~text
subject            = iam-482
employmentRelation = emp-org-a-01
ruleId             = SOD-AP-007
conflictingRoles   = [InvoiceCreator, InvoiceApprover]
targetSystem       = finance-saas
targetTenant       = org-a
resourceScope      = cost-center-C7
actions            = [CREATE_INVOICE, APPROVE_OTHER_USER_INVOICE]
effectiveFrom      = 2026-12-01T09:00:00+07:00
effectiveUntil     = 2026-12-15T18:00:00+07:00
condition          = actor != creator of the same invoice
controlOwner       = independent-finance-controller
~~~

This is illustrative data, not a formal rule-engine syntax. The condition **actor != creator** must rely on **stable identity IDs** and trusted transaction records, never display names or emails.

If an exception covers one batch, restrict it to that **batch, repository, project, environment, or specific transaction**. If needed only during an incident, use **JIT activation** with automatic expiration. Never grant **indefinite global admin** for configuration convenience.

**Time-bound grants fail if the API keeps honoring issued tokens past expiresAt.** Enforce revocation/rechecks matched to resource servers and required cutoffs.

## 19. Approval Decisions: Access Approval Differs From Exception Approval

When someone requests two conflicting roles, at least **two distinct questions** arise:

1. Is there valid justification for each role under **least privilege**?
2. Is accepting **the risk of combining both roles** permitted under supplemental controls?

A manager may approve duty needs yet lack authority to accept SoD risk. A resource owner may authorize resource access yet need security/risk owner sign-off for certain exceptions.

Example:

| Approval | Purpose | Evidence |
| --- | --- | --- |
| Access approval | Should the role be granted for the duty and scope? | Business justification, target, duration |
| SoD exception approval | Is the conflict accepted and under which conditions? | Rule, residual risk, compensating controls |
| Control owner acceptance | Are compensating controls feasible and operational? | Procedure, verifier, frequency, test |
| Privileged/PAM approval | May the sensitive role activate at a specific time? | Incident/ticket, JIT window, auth assurance |

**APPROVED_SOD_EXCEPTION does not mean the role is provisioned.** IAM/IGA must still verify entitlements, identities, tenants, and approvals at provisioning time.

## 20. Data Inside an SoD Exception Record

A record should clarify **who may do what, why, who accepted the risk, and when it expires**.

~~~json
{
  "exceptionId": "sod-ex-2026-019",
  "ruleId": "SOD-AP-007",
  "ruleVersion": "v5",
  "requesterIdentityId": "iam-manager-17",
  "beneficiaryIdentityId": "iam-482",
  "employmentRelationId": "emp-org-a-01",
  "identityType": "EMPLOYEE",
  "targetSystem": "finance-saas",
  "tenantId": "org-a",
  "resourceScope": "cost-center-C7",
  "conflictingEntitlements": [
    "InvoiceCreator",
    "InvoiceApprover"
  ],
  "exceptionReason": "Temporary staffing gap",
  "compensatingControlIds": [
    "INVOICE_CREATOR_NOT_APPROVER",
    "INDEPENDENT_PRE_RELEASE_CHECK"
  ],
  "riskRating": "HIGH",
  "residualRiskDecision": "ACCEPTED_WITH_CONDITIONS",
  "riskOwnerRef": "finance-risk-owner",
  "approvedByRefs": [
    "finance-resource-owner",
    "security-sod-approver"
  ],
  "validFrom": "2026-12-01T09:00:00+07:00",
  "validUntil": "2026-12-15T18:00:00+07:00",
  "status": "APPROVED_NOT_ACTIVATED",
  "verifiedEffectiveAccess": "UNKNOWN"
}
~~~

This is an **illustrative schema**, not SCIM/OIDC or a regulatory standard. **ruleVersion, beneficiary, tenant, scope, controls, approvers, and expiry** must be tightly bound. If a role or SoD rule changes content post-approval, re-evaluate rather than applying an old exception to broader permissions.

Never store passwords, OAuth tokens, client secrets, or private keys in exception records.

## 21. Exception Lifecycle State Machine

~~~mermaid
stateDiagram-v2
    [*] --> DETECTED_CONFLICT
    DETECTED_CONFLICT --> REQUESTED: Exception justification provided
    DETECTED_CONFLICT --> RESOLVED_WITHOUT_EXCEPTION: Scope narrowed / roles split
    REQUESTED --> RISK_REVIEW
    RISK_REVIEW --> REJECTED: Prohibited by rule or unacceptable risk
    RISK_REVIEW --> NEEDS_INFO: Missing justification/controls
    NEEDS_INFO --> RISK_REVIEW: Information updated
    RISK_REVIEW --> APPROVED_NOT_ACTIVATED: Independent approvals complete
    APPROVED_NOT_ACTIVATED --> ACTIVE_CONTROLLED: Revalidate and activate
    APPROVED_NOT_ACTIVATED --> CANCELLED: Lost eligibility or canceled
    ACTIVE_CONTROLLED --> SUSPENDED: Control failure or incident
    SUSPENDED --> ACTIVE_CONTROLLED: Valid reactivation approval
    ACTIVE_CONTROLLED --> EXPIRING: Approaching deadline
    EXPIRING --> REVOKING: Expired/not renewed
    ACTIVE_CONTROLLED --> REVOKING: Mover/Leaver or emergency revoke
    SUSPENDED --> REVOKING: Revocation requested
    REVOKING --> UNVERIFIED: Revoke sent, insufficient readback
    UNVERIFIED --> VERIFIED_CLOSED: Access and exception verified blocked
    UNVERIFIED --> BLOCKED: Target retains access or connector error
    BLOCKED --> UNVERIFIED: Remediated and retried
    REJECTED --> [*]
    CANCELLED --> [*]
    RESOLVED_WITHOUT_EXCEPTION --> [*]
    VERIFIED_CLOSED --> [*]
~~~

**Expiring an exception does not mean every member role must be deleted** if another role remains independently approved. Revoke **the conflicting access or combination granted under the exception**, while preserving valid non-conflicting access.

**Closing a ticket is not proof access is gone.** **UNVERIFIED/BLOCKED** states need an owner and deadline when connectors or targets fail to confirm.

## 22. Managing Exceptions in the Joiner Lifecycle

At Joiner, organizations compute **birthright access** from job, department, or organization. Careless role mappings can automatically grant **conflicting permission sets** upon onboarding.

Safe flow:

1. **HRIS/sponsor source** verifies person, employment, start date, and job.
2. **IAM/IGA** creates or links identity and computes target access.
3. **SoD engine** checks conflicts **pre-grant**, including inherited roles and direct target permissions.
4. For conflicts, try **narrower roles** or splitting duties.
5. If an exception is truly needed, obtain **approvals and compensating controls** prior to activation.
6. **IdP/SCIM/API provisioning** grants only within approved scope.
7. **PDP/PEP/workflows** enforce dynamic SoD and active conditions.
8. Read back roles/ACLs and test **allowed/denied** paths.

**New hires may have accounts created prior to start date, yet must not receive conflicting access early**, absent a separate, validly scoped onboarding policy. Never use SoD exceptions to mask defective baseline roles.

## 23. Managing Exceptions in the Mover Lifecycle

**Mover** transitions frequently cause **privilege accumulation**: prior project/team rights remain while new access is granted.

Example: employee Ha transitions from **InvoiceCreator** to **InvoiceApprover**:

| Permission | Before Mover | Desired After Mover | Risk |
| --- | --- | --- | --- |
| InvoiceCreator | Held | Revoke if no longer needed | Could still create invoices |
| InvoiceApprover | Not held | Grant after approval | Could self-approve same transactions |
| Direct invoice-create ACL | Held in SaaS | Inspect/remove | SoD conflict persists despite group removal |
| OAuth write PAT | Possibly present | Inspect tokens and grants | Residual access outside IdP |

If a **one-week** handover requires both roles, an exception may be proposed, provided it:

- Specifies **duration, scope, roles, and covered transactions**.
- Enforces **dynamic SoD** so Ha cannot self-approve created invoices, if policy requires.
- Assigns an independent reviewer for sensitive operations.
- Revokes **InvoiceCreator and related paths** post-handover.
- Reconciles effective access at the API, not merely IdP groups.

**An SoD exception approved in an old role does not automatically follow an employee into a new role.** Material shifts in duties, tenants, or risk context require re-evaluating eligibility and exception scope.

## 24. Leaver: Terminating Relationships Must Leave No Residual Exceptions

When **Leaver** takes effect from an authoritative source, access and exceptions tied to that relationship must end per cutoff policy. Never wait for periodic recertification campaigns.

Steps:

1. Map exact **employmentRelationId** to exceptions and roles/grants.
2. Close or cancel **pending exception requests** for the ended relationship.
3. Block stale approval callbacks or job retries from **re-granting roles**.
4. Revoke roles, groups, direct ACLs, ownerships, sessions, PATs/API keys, and OAuth grants per system.
5. Even when IdP accounts are disabled, inspect **SaaS local accounts/tokens/standalone sessions**.
6. Read back targets, evaluate **effective access**, and record evidence.

**SCIM deactivation does not ensure issued JWT access tokens expire immediately.** APIs checking only signatures and exp may honor tokens until expiry absent denylists, introspection, security epochs, or policy rechecks. For sensitive conflicting access, actual cutoff latency must meet security requirements.

If a person retains a valid contract in **org-b** after leaving **org-a**, revoke only org-a exceptions/roles. Do not automatically delete org-b access approved independently.

## 25. Workloads/Service Accounts and SoD Exceptions

**Service accounts, service principals, CI/CD jobs, and workload identities** can also create SoD conflicts:

- A pipeline can **build, approve, and deploy** production without independent verification.
- A bot can **create transactions** and **confirm transactions**.
- A service principal can **grant IAM roles** and **modify logs/monitoring**.
- Automation can manage **secrets** while modifying incident-detection settings.

| Workload Attribute | What to Verify |
| --- | --- |
| **serviceId/issuer** | Which workload actually calls the API? |
| **ownerTeam/sponsor** | Who is accountable, and are they still active? |
| **deployment/environment** | Dev, staging, or production? |
| **source repository/pipeline** | Who can edit code/configs controlling the workload? |
| **permittedActions/resources** | Do role/credential scopes fit the task? |
| **approval chain** | Does an independent party review sensitive changes? |
| **credential lifecycle** | Are secrets, certificates, federations, and tokens bounded/rotated? |
| **SoD control** | Are build, review, deploy, and audit separated where needed? |

If a workload temporarily needs dual steps during an incident, bind the exception to **serviceId, deployment version, environment, and task/incident**, with an **authorized owner** and proper logging.

**Never have an employee tap MFA push to blanket-approve machine-to-machine calls.** Workloads need machine authentication, least privilege, environment policies, and change-approval controls; one human tap does not legitimize all subsequent automated actions.

## 26. Emergency Access and Break-Glass: Special Cases

**Break-glass** is an emergency access procedure when ordinary mechanisms cannot meet recovery or safety needs. It may intersect SoD yet **is not equivalent to routine SoD exceptions**.

A break-glass path should be **designed, approved, and tested in advance**, with:

- Explicit incident activation criteria.
- Managed identities/accounts/credentials.
- Minimal possible scope and duration.
- Emergency signal/incident ticket and accountable responder.
- Independent audit and near-real-time alerting.
- Post-event review by someone who did not execute the actions.
- Revocation of sessions/credentials/roles and root-cause review.

Where a **non-waivable hard SoD rule** applies, break-glass does not automatically authorize violating it. Depending on obligations, an alternate emergency workflow preserving independent controls on irreversible transactions may be required.

**Avoid paths where "supplying any incidentId grants everything."** Client-submitted incidentIds are mere references and must be verified against trusted incident/approval systems.

## 27. IdP/SSO/MFA: Strong Authentication Does Not Solve SoD

**IdP/SSO** verifies subjects and issues authentication assertions. **MFA/phishing-resistant authentication** lowers impersonation risk, yet does not stop an **authentically verified person** from self-approving their own work.

| Condition | What It Protects | What It Does Not Automatically Protect |
| --- | --- | --- |
| Successful IdP login | Identity/sign-in via trust | Does not prove conflicting roles are valid |
| Strong MFA | Raises session assurance | Does not prove SoD independence |
| SaaS SSO | Shared authentication outcome | Does not revoke direct ACLs or PATs |
| IdP group update | Changes one permission path | Does not prove sessions/JWTs/local roles changed |
| Reauthentication/step-up | Re-verifies subject on sensitive actions | Does not replace second-person approval |

An SoD exception for an **IAM admin role** may require phishing-resistant MFA and fresh sessions, yet still demands **independent approval and duty-limiting controls**.

In OIDC, claims like **acr, amr, and auth_time** help only when applications and IdPs agree on semantics. Never assume an arbitrary amr string satisfies step-up rules.

## 28. How RBAC, ABAC, and PBAC Enforce Exceptions

**RBAC** manages roles and inheritance; **ABAC** adds attribute conditions across subject/resource/action/environment; **PBAC (Policy-Based Access Control)** organizes policies evaluated by a **PDP** and enforced by a **PEP**.

An SoD exception need not grant a super-admin role. You can preserve business roles while adding authorization conditions:

~~~text
ALLOW APPROVE_INVOICE(invoice) IF
    subject.hasRole("InvoiceApprover", invoice.organizationId)
    AND subject.employmentStatus == ACTIVE
    AND subject.organizationId == invoice.organizationId
    AND invoice.createdByIdentityId != subject.identityId
    AND invoice.amount <= subject.approvedLimit
    AND noPriorityDeny

OTHERWISE DENY
~~~

If the company lets the user hold InvoiceCreator as well, **creator != approver** remains enforced at the transaction layer. This **dynamic SoD** is far stronger than hiding the Approve button in the UI for invoices the user created.

For an exception modifying SoD conditions, policy should verify:

~~~text
exception = trustedExceptionStore.findActive(
    subjectId,
    conflictRuleId,
    tenantId,
    resourceScope,
    evaluationTime
)

if exception.valid
   AND exception.approvalsVerified
   AND exception.compensatingControlsOperational
   AND exception.residualRiskAccepted:
       evaluateOnlyExplicitlyAllowedExceptionPath()
else:
       enforceNormalSoDRule()
~~~

This is **pseudocode**, not XACML, OPA/Rego, or Spring Security syntax. **Having an exception record is insufficient to Permit**; subject, scope, expiry, policy, and compensating-control status must all align.

## 29. Never Trust Client-Declared Scopes or Roles

Example HTTP request:

~~~http
POST /api/org-a/invoices/inv-77/approve HTTP/1.1
Host: finance.example.invalid
Authorization: Bearer ACCESS_TOKEN_PLACEHOLDER
X-SOD-Exception: sod-ex-2026-019
X-Role: FinanceAdmin
~~~

**Headers X-SOD-Exception and X-Role are never proof of authority.** Clients can forge them freely. The API/PEP must:

1. Verify token/session issuer, audience, expiry, scope, and revocation status.
2. Resolve **stable identity**, ignoring userIds in request bodies.
3. Load **invoice metadata, createdBy, and organization** from a trusted backend.
4. Query exceptions from an authoritative store, verifying status/version/time/scope.
5. Enforce SoD rules, workflow obligations, and compensating controls.
6. Block on policy Deny, NotApplicable, or inability to verify mandatory conditions.
7. Log decisions and enforcement with correlation IDs, never logging tokens.

**OIDC ID tokens are not API access tokens.** OAuth scope **invoices:approve** constrains only token/client scope and never waives transaction-level SoD.

## 30. Combining Permissions, Role Hierarchies, and Indirect SoD Conflicts

Someone may lack two officially named conflicting roles yet acquire access via:

- Nested groups or role inheritance.
- **Direct ACLs** outside the IdP.
- Resource ownership management.
- OAuth tokens/PATs carrying equivalent scopes.
- Cloud IAM permissions to **self-assign roles, impersonate, or act as service principals**.
- Permissions editing policies/workflows to bypass SoD.
- Workloads controlled by the same person executing step two.

Example:

~~~text
User roles:
    DataEntryOperator
    ProjectSupport

Nested role:
    ProjectSupport -> FinanceApprover

Direct SaaS ACL:
    InvoiceEditor

Effective:
    CREATE_INVOICE + APPROVE_INVOICE + EDIT_INVOICE
~~~

Checking only directly assigned role names **misses the conflict**. The SoD engine or review process must compute **effective permissions and actor capabilities**, including relevant delegation/impersonation paths.

Even then, **practical executability** depends on explicit denies, ABAC, resource scope, and workflow gates. A wildcard role is a strong risk signal without automatically proving every action is ALLOWED.

## 31. Distinguishing Valid vs. Invalid SoD Exceptions

Distinguish clearly:

| Scenario | Classification |
| --- | --- |
| Conflict has valid exception approval, operational controls, unexpired | **APPROVED_CONTROLLED_EXCEPTION** |
| Conflict has approval yet controls are non-operational | **CONTROL_FAILURE / SUSPEND_REVIEW** |
| Conflict has an expired exception | **EXPIRED_EXCEPTION / REMEDIATION_REQUIRED** |
| Real role conflict exists with no exception visible | **UNAPPROVED_CONFLICT** or investigate data sources |
| Similar role names only, disjoint resource scopes | **POSSIBLE_FALSE_POSITIVE**, verify effective access |
| Uncertain identity/account mapping | **UNVERIFIED_IDENTITY_LINK** |
| Target cannot expose ACLs/tokens or PEP decisions | **UNVERIFIED_EFFECTIVE_ACCESS** |
| Exception issued for org-a used in org-b | **OUT_OF_SCOPE_EXCEPTION** |
| Exception once valid, yet beneficiary moved/left | **REVALIDATION_REQUIRED / REVOKE** |

**An approved exception does not erase the existence of risk.** Dashboards should separate conflicts **managed via conditional exceptions** from conflicts **completely eliminated**.

Never treat **no usage logs found** as proof of no conflict. Unused or rarely used access still poses fraud or escalation exposure.

## 32. Managing Exception Expiry, Renewal, and Recertification

SoD exceptions should carry **expiresAt**, review cycles, and termination triggers. Review intervals depend on risk tier; no single 30/60/90-day period suits every enterprise.

Before renewing:

1. Does the **business need** still exist? Has the project or shift ended?
2. Did **roles or SoD rules** change version or scope?
3. Are **reviewers/owners** still authorized and independent?
4. Did **compensating controls** execute with proof of effectiveness?
5. Were there **transaction SoD violations**, incidents, or open investigations?
6. Can **narrower roles or JIT** replace the exception?
7. Were scope, new duration, and residual risk re-approved?

**Never auto-renew on approver silence or recertification timeout.** Expired exceptions lacking fresh approval must follow safe revocation policies, never defaulting to ongoing Permit.

For exceptions provisioned across multiple targets, **revoke at targets and read back**, rather than only flipping exception status from ACTIVE to EXPIRED.

## 33. Principles When Compensating Controls Fail

Suppose an exception lets an operator process transactions provided an **independent reviewer inspects before disbursement**. If the review system breaks:

- Never auto-allow transactions just because "an exception exists."
- PEP/workflows must enforce **fail-closed or an approved fallback path**, especially for irreversible operations.
- Distinguish **policy DENY** from **INDETERMINATE/ERROR due to missing control evidence**.
- Alert the control owner and log an incident.
- If policy permits a fallback, it must preserve **approved equivalent independence and evidence**, never one person confirming twice.

Example:

~~~text
Control status:
    INDEPENDENT_PRE_RELEASE_CHECK = UNAVAILABLE

Decision:
    Do not release payment under the SoD exception.
    Mark operation BLOCKED/CONTROL_UNAVAILABLE.
    Route to approved alternative control or incident process.
~~~

**Having logs is not a valid compensating control when nobody monitors them and no exception-handling process exists.**

## 34. Audit: What Evidence Must Exceptions Retain?

An audit log must answer:

- Which SoD rule conflicted, **which version**, and which scope?
- Who requested, who was the beneficiary, and which account/workload executed?
- Why couldn't it be solved by separating duties or narrowing roles?
- Who approved **access entitlement**, and who accepted **residual risk**?
- What compensating controls applied, who operated them, and where is evidence?
- When was the exception activated, when did it expire, and was it altered mid-flight?
- Which real transactions fell under the exception, and did dynamic SoD hold?
- Were any incidents/control failures/break-glass uses linked?
- Upon revocation, **was access genuinely blocked at target systems**?

Example audit metadata JSON:

~~~json
{
  "eventId": "sod-audit-2026-0081",
  "exceptionId": "sod-ex-2026-019",
  "ruleId": "SOD-AP-007",
  "ruleVersion": "v5",
  "identityRef": "iam-482",
  "employmentRef": "emp-org-a-01",
  "targetSystem": "finance-saas",
  "tenantId": "org-a",
  "resourceScope": "cost-center-C7",
  "eventType": "EXCEPTION_ACTIVATED",
  "approvedByRefs": [
    "finance-resource-owner",
    "security-sod-approver"
  ],
  "compensatingControlStatus": "VERIFIED_ACTIVE",
  "policyVersion": "sod-policy-v12",
  "effectiveFrom": "2026-12-01T09:00:00+07:00",
  "effectiveUntil": "2026-12-15T18:00:00+07:00",
  "enforcementState": "CONDITIONAL",
  "occurredAt": "2026-12-01T09:00:01+07:00",
  "correlationId": "exception-task-119"
}
~~~

This is an **illustrative schema**, not a vendor standard format. Never log **bearer tokens, refresh tokens, passwords, private keys, OTP seeds, or full HR records**. Protect sensitive audit trails with read controls and tamper protection.

**Approval logs and enforcement logs are distinct types of evidence.** An approved exception does not mean APIs enforced controls properly at execution time.

## 35. Pseudocode for Exception Activation Decisions

This is business pseudocode, not a direct API of any specific IGA or policy engine:

~~~text
activateSoDException(exceptionId, actor, now):
    ex = exceptionStore.loadWithVersion(exceptionId)

    if ex.status != APPROVED_NOT_ACTIVATED:
        return CONFLICT_STALE_EXCEPTION

    if now < ex.validFrom or now >= ex.validUntil:
        return OUTSIDE_APPROVED_WINDOW

    if not verifyApproverChain(ex.approvals, ex.rule, ex.scope):
        return MISSING_VALID_APPROVAL

    if ex.rule.prohibitsAnyException:
        return HARD_DENY

    identity = resolveTrustedSubject(ex.beneficiaryIdentityId)
    if identity.isUnverified:
        return BLOCKED_IDENTITY_LINK

    relation = getCurrentRelation(identity, ex.employmentRelationId)
    if not relation.isActiveFor(ex.tenantId, now):
        return INELIGIBLE

    currentRule = loadCurrentSoDRule(ex.ruleId)
    if currentRule.versionRequiresReapproval(ex.ruleVersion):
        return REVALIDATION_REQUIRED

    controls = evaluateRequiredCompensatingControls(ex)
    if not controls.areOperationalAndIndependent:
        return CONTROL_UNAVAILABLE_NO_GRANT

    if not entitlementApprovalStillValid(ex):
        return MISSING_ACCESS_APPROVAL

    markActivationAuthorizedAtomically(ex, expectedVersion=ex.version)
    enqueueIdempotentScopedGrant(ex)
    audit("EXCEPTION_ACTIVATION_AUTHORIZED", ex, actor)
    return ACTIVATION_PENDING_TARGET_VERIFICATION
~~~

**The function only marks activation as authorized**, without claiming target access exists yet. Provisioning outcomes and runtime rights require **readback/verification**. In asynchronous systems, guard against worker retries or stale events re-granting roles after exception expiry.

## 36. Pseudocode for Enforcing Dynamic SoD at Transactions

~~~text
approveInvoice(actorSession, invoiceId, exceptionReference):
    actor = requireVerifiedIdentity(actorSession)
    invoice = invoiceRepository.loadAuthoritative(invoiceId)

    requireValidAccessTokenAndScopeIfApplicable(actorSession, "invoice:approve")
    requireRole(actor, "InvoiceApprover", invoice.organizationId)

    if invoice.createdByIdentityId == actor.identityId:
        return DENY_SELF_APPROVAL

    if not actor.hasCurrentAuthorizedRelation(invoice.organizationId):
        return DENY_TENANT_OR_EMPLOYMENT

    if actor.hasStaticRoleConflict:
        ex = loadTrustedActiveException(actor, exceptionReference)
        if not ex.matches(invoice.organizationId, invoice.costCenter, now()):
            return DENY_SOD_CONFLICT
        if not requiredControlsAreOperational(ex, invoice):
            return DENY_CONTROL_UNAVAILABLE

    if violatesOtherPolicy(actor, invoice):
        return DENY

    return executeApprovalAtomicallyWithAudit(invoice, actor)
~~~

This is a **conservative** example: even with a role-grant exception, **self-approval remains denied**. If a special policy mandates otherwise, design clear independent controls; never substitute **exceptionReference != null** for real checks.

Transaction operations carry **Time-of-Check-to-Time-of-Use (TOCTOU)** risk: the invoice may change creator, org, amount, or state between check and approval. Use **transactions/locking/version checks** or equivalent consistency mechanisms so decisions reflect applied data.

## 37. Late Approvals, Versioning, and Race Conditions

Multiple events can affect an exception concurrently:

~~~text
09:00  User requests exception for Atlas access
09:02  Risk owner Approves
09:03  HRIS emits Mover Atlas -> Nova
09:04  Role-grant job receives delayed approval event
09:05  Atlas-revocation job is also running
09:06  Without revalidation, Atlas role can be re-granted
~~~

Controls:

1. Store **exceptionId, version, grantId, sourceEventId, and effectiveAt**.
2. **Atomic state transitions/optimistic locking** prevent contradictory APPROVED and EXPIRED states.
3. Before granting, every worker verifies **current employment/assignment, approvals, rule version, and deadline**.
4. Use **idempotency keys** so retries never duplicate grants or extend expiry.
5. On connector timeouts, **read back target before retrying**, never assuming commands failed to apply.
6. On Leaver/emergency revokes, prioritize revocation state per policy and **prevent older events from overwriting**.
7. If exception scope/role/controls change, **re-review deltas** before applying.

**An approval valid when issued is not automatically valid at grant time** if business grounds shifted.

## 38. Reconciliation: Proving Exceptions Truly Terminated

Upon reaching **validUntil**, perform:

| Step | Goal |
| --- | --- |
| **Stop new activation** | Prevent new sessions/access under the expired exception |
| **Revoke scoped grant** | Remove roles/groups/ACLs granted under the exception |
| **Invalidate decision cache** | Prevent Permits from stale policy/PIP snapshots |
| **Handle tokens/sessions** | Cut off access tokens/PATs/sessions per each app's capability |
| **Read back target** | Confirm actual grants, direct roles, groups, ACLs |
| **Test effective access** | Prohibited actions must DENY in scope |
| **Preserve other legitimate access** | Do not accidentally delete unrelated non-conflicting roles |
| **Audit and close** | Retain evidence and VERIFIED_CLOSED state |

A **REVOKE** decision is only **revocation intent**. SCIM Update/PATCH success shows the connector/Service Provider processed the request per contract, **not that local roles, JWTs, or PATs lost validity**.

If target access cannot be checked because APIs lack read capability or monitors lack access, status should remain **UNVERIFIED**, with an owner, deadline, and proportionate mitigation.

## 39. Detecting Exception Violations in Operations

Key monitoring signals:

| Signal | Meaning | Action |
| --- | --- | --- |
| System permits self-approval | Dynamic SoD bypass | Security investigation, block faulty path |
| Conflicting roles exist without exception | Unapproved conflict | Check mappings and revoke per risk |
| Exception ACTIVE past validUntil | Residual exception | Urgent revoke/reconciliation per risk tier |
| Compensating control lacks execution logs | May not be operating | Check coverage; do not assume controls work |
| Reviewer matches beneficiary | Approval SoD broken | Check stable identity, fix approval routing |
| org-a exception used in org-b | Cross-tenant misuse | Enforce PEP tenant/resource checks |
| Stale access token still Permits post-revoke | Stale authorization | Token/session/cache remediation |
| Workload changes owner while exception keeps old owner | Governance drift | Reassign, revalidate risk approval |
| Beneficiary edits audit logs | Control independence failure | Protect logs and monitor permissions |
| Rule version changes without exception re-review | Policy drift | Require renewed authorization |

**Zero alerts does not prove zero violations**, especially when transaction data is incomplete or secondary APIs skip logging. Measure endpoint/control coverage and decision explainability.

## 40. KPIs for an SoD Exception Program

| KPI | Target | Notes |
| --- | --- | --- |
| **Open SoD conflicts** | Count of unresolved conflicts | Categorize by severity and source |
| **Approved controlled exceptions** | Count of active conditional exceptions | Never equate to zero risk |
| **Expired exceptions still effective** | Conflicting access persisting past expiry | Distinguish pending vs verified removal |
| **Exceptions without owner** | Detect missing accountability | Update when owners change roles |
| **Compensating control failure rate** | Assess control operational health | Record coverage and test frequency |
| **Self-approval blocked rate** | Ability to block SoD-violating approvals | High blocks do not automatically equal high fraud |
| **Time to verified revocation** | Speed of blocking access post-expiry/Mover/Leaver | Measure from target effective access |
| **Standing vs JIT exception usage** | Extent of time-bounding privileges | Do not degrade availability uncontrollably |
| **Cross-tenant conflict exposure** | Risk of crossing legal entity boundaries | Based on actual permissions, not role names alone |
| **Unverified exception ratio** | Completeness of evidence | UNKNOWN differs from safe |
| **Recurring exception rate** | Spot root role/process design flaws | Recommend long-term remediation |
| **Independent review completion** | Post-hoc review by an independent reviewer | Not mere checkbox counting |

No single KPI threshold fits every organization. A drop in exception counts does not prove stronger security if the workflow **hides conflicts or stops collecting effective permissions**.

## 41. SoD Exception Test Suite

| Test | Scenario | Expected Result |
| --- | --- | --- |
| T01 | User lacks business role, holds exception | Do not auto-grant role |
| T02 | Two conflicting roles, no exception | Deny/hold per policy |
| T03 | Exception has full approvals, right tenant, unexpired | Permit strictly within approved limits |
| T04 | Beneficiary self-approves exception | Blocked when violating SoD |
| T05 | Invoice creator self-approves same invoice | DENY per dynamic SoD |
| T06 | Holder of both roles approves another's invoice | May ALLOW if conditions and exception hold |
| T07 | Compensating control times out | Do not auto-allow risky path |
| T08 | org-a exception used on org-b resource | DENY |
| T09 | Scoped to cost-center C7, requests C8 | DENY |
| T10 | Exception expired, stale token still claims role | Block per revocation policy |
| T11 | User moves (Mover) to another project | Revalidate/revoke old exception |
| T12 | User leaves (Leaver) that employment | Cancel pending exceptions and revoke |
| T13 | Person holds another valid employment in org-b | Do not erroneously delete org-b access |
| T14 | Workload owner leaves | Reassign owner and review secrets/grants |
| T15 | Inherited role creates conflict invisible in direct roles | Detector catches effective conflict |
| T16 | Late approval callback arrives post-EXPIRED | Do not reactivate exception |
| T17 | Provisioning retry executes twice | Idempotent; never extends duration |
| T18 | Target SCIM returns success while ACL still ALLOWS | Not VERIFIED_CLOSED |
| T19 | Reviewer lacks authority for classification | Cannot approve risk |
| T20 | Control audit exists only in UI, API bypassed | Caught by integration test |
| T21 | Rule version materially alters permissions | Re-review before using old exception |
| T22 | SoD rule is non-waivable | Hard deny despite requester/manager approval |

**Policy unit tests never replace API/PEP integration tests.** A rule can be sound while batch, export, or service-to-service endpoints skip the decision engine, creating bypasses. Use authorized test data and verify both **ALLOW** and **DENY** paths.

## 42. Practical Scenario: Month-End Close Staffing-Gap Exception

**Context:** **org-a** accounting must process month-end invoices for **cost-center C7**. Employee An holds **InvoiceCreator**. The **InvoiceApprover** will be on leave for one week, so the manager requests adding Approver for An from **Dec 1 to Dec 7**.

Active SoD rule:

~~~text
SOD-AP-007:
    One identity must not create and self-approve
    the same invoice within the same organization.

Review for static role conflict:
    If holding InvoiceCreator and InvoiceApprover,
    policy requires a controlled exception.
~~~

### Step 1 — Identify Conflict and Alternatives

IAM computes An's **effective access** in SaaS, not solely IdP groups. It detects An already holds CREATE and requests APPROVE. Finance looks for a backup reviewer; none is available for that shift, so they propose a **time-bound role-level exception**, while preserving **invoice-level dynamic SoD**.

### Step 2 — Assess and Approve

The resource owner confirms need for cost-center C7. Risk/security owners confirm the rule allows conditional exceptions. Compensating controls require:

- Role usable only in **org-a / cost-center C7**.
- An **must not approve invoices created by An**.
- Invoices approved by An undergo **independent verification** above defined thresholds.
- Approver role operates within the **approved window** under monitoring.
- Role cannot edit SoD policies or log permissions.

### Step 3 — Provision and Enforce

IAM/IGA logs the exception and rechecks ACTIVE employment, resource scope, approvals, and risk decision. SCIM/APIs provision the role per product mapping; the resource server enforces PDP/PEP checks on creatorId, organizationId, and control status.

### Step 4 — Test

| Scenario | Expected |
| --- | --- |
| An creates invoice in C7 | ALLOW if valid CREATE access |
| An self-approves invoice An created | **DENY** |
| An approves invoice created by someone else in C7, controls active | ALLOW when all conditions pass |
| An approves invoice in C8 | **DENY** |
| An uses exception in org-b | **DENY** |
| Independent control unavailable | Block sensitive step |
| On Dec 8, Approver role still usable | **Not permitted**; must be revoked and verified |

### Step 5 — Expiry and Reconciliation

At end date, prevent new activations, revoke the exception-granted Approver role, handle sessions/tokens/cached policies, and probe APIs. An's **InvoiceCreator** role can remain if valid independent duties persist. Never delete the entire account or all roles merely because an exception expired.

### Variant: An Transfers Departments Mid-Window

If HRIS confirms An **Moves** to Nova on Dec 4, IAM must re-evaluate exception need immediately as of the effective date. Approval through Dec 7 does not permit keeping the role once An leaves C7 duties.

## 43. Self-Check Questions

**Q1: Is an SoD exception permission to turn off SoD controls?**

**Answer:** No. It is a conditional risk-acceptance decision normally paired with compensating controls, scope, expiry, owner, and audit. Some rules allow no exceptions.

**Q2: If An holds both Creator and Approver yet is barred from self-approving her own invoices, which form of SoD is the organization relying on?**

**Answer:** Transaction-level dynamic SoD, potentially combined with a role-level exception if static conflicts require separate review.

**Q3: Is a manager approving the Approver role enough to accept an SoD exception?**

**Answer:** Not necessarily. Depending on policy, resource owners and risk/security owners must approve risk and compensating controls.

**Q4: If an exception is approved yet the API lets An approve her own invoice, does the control pass?**

**Answer:** No. That is an enforcement or workflow control defect requiring blocking/investigation.

**Q5: If an exception expires and SCIM removes the group while a PAT can still execute actions, is it complete?**

**Answer:** No. Evaluate effective access across all related paths and retain an unverified status if evidence is missing.

**Q6: Can a service account request an SoD exception?**

**Answer:** Yes per policy with serviceId, owner, purpose, scope, and independent controls; never allow machines to self-create–self-approve solely because no human signs in.

**Q7: Why cannot an org-a exception be used in org-b?**

**Answer:** Because approvals, resource owners, risks, and employment relationships were assessed for org-a; rights never silently propagate across organizations.

**Q8: Can an exception auto-renew if a reviewer forgets to respond?**

**Answer:** No. Expiry must follow revocation/blocking policy; renewal requires revalidation and valid new approval.

## 44. SoD Exception Management Checklist

| Question | Required Evidence or Control |
| --- | --- |
| Does the SoD rule have clear ID and version? | RuleId, static/dynamic scope, policy owner |
| Does the rule allow exceptions? | Hard-deny list and waiver conditions |
| Is business need demonstrated? | Business justification, incident/project/task |
| Were non-exception alternatives assessed? | Duty split, narrow roles, JIT, alternate approvers |
| Is the beneficiary verified accurately? | Stable identity, person/employment/account mapping |
| Are requester/approver/beneficiary separated? | Independent approvals and approval SoD |
| Do roles/entitlements actually conflict? | Effective permissions, hierarchies, direct ACLs |
| Are tenants and resources bounded? | App, org, project, cost-center, actions |
| Are duration and effective dates defined? | validFrom, validUntil, timezone/effectiveAt |
| Are access and risk approvals sufficient? | Resource owner, risk/security authority per tier |
| Do compensating controls have owners? | Control objective, trigger, independent reviewer |
| Are compensating controls actually operational? | Tests, evidence, control-failure handling |
| Are static and dynamic SoD distinguished? | Role assignment vs. transaction-level enforcement |
| Is same-transaction self-approval prevented? | Backend comparison by stable actor/creator ID |
| Are admin/secret permissions bounded? | Least privilege, PAM/JIT, MFA assurance |
| Are cross-tenant/batch/API paths monitored? | PEP checks and integration tests |
| Are Joiner default toxic combos blocked? | Pre-provisioning SoD checks |
| Do Movers re-evaluate exceptions? | New expected access, revoke old access |
| Do Leavers void exceptions and pending jobs? | Source version, effective cutoff, token/session revoke |
| Do workloads have dedicated owners and policies? | serviceId, environment, secret lifecycle |
| Are stale callbacks/events blocked? | State/version, idempotency, revalidation |
| Are recertification and renewal explicit? | Review cadence, new approval, no auto-renew |
| Is post-revocation access read back? | Assigned/effective rights at target |
| Are audit and metrics tracked? | Decisions, control evidence, expiry, exception status |
| Is missing evidence handled? | UNKNOWN/UNVERIFIED, owner and deadline |

## 45. Summary

**SoD exceptions** are a conditional risk-governance mechanism when **normal segregation of duties cannot be fully applied** for a valid business need. They do not erase the underlying conflict, do not authorize policy-violating self-approval, and do not replace **least privilege, static/dynamic SoD, independent approvals, or transaction-level controls**. Valid exceptions require **narrow scope, clear expiry, authorized risk acceptance, enforced compensating controls, and audit evidence**.

Across the **Joiner–Mover–Leaver** model, **HRIS/sponsor sources** confirm employment; **IAM/IGA** computes target access, checks SoD, and governs exceptions; **IdP/SSO/MFA** authenticates subjects; **SCIM/APIs** provision or revoke groups/roles; **RBAC/ABAC/PBAC with PDP/PEP** enforces effective access by role, attribute, action, resource, and context. **Service/workload identities** require dedicated owners and conflict controls. Organizations manage exceptions reliably only when **grant decisions and risk acceptance are separated, access is monitored throughout its lifetime, and revocation is genuinely verified at target systems**—curbing **residual access** without stalling legitimate business work.
