# Compensating Controls in Segregation of Duties and IAM Lifecycle Management

## Learning Objectives

After this lesson, you will be able to:

1. Explain **compensating controls** when **Segregation of Duties (SoD)** conflicts arise, clarifying why they **do not equal eliminating the conflict**.
2. Distinguish **preventive, detective, and corrective controls**, standard duty-separation designs, and exception cases accepting residual risk.
3. Identify **Static SoD (SSoD)** and **Dynamic/transactional SoD (DSoD)** conflicts stemming from **RBAC roles, permissions, nested groups, ABAC policies, direct grants, privileged accounts, and service accounts**.
4. Design a compensating-control package with **narrow scope, valid rationale, independent owner, time limits, evidence, alert thresholds, SLAs, and termination conditions**.
5. Analyze **dual control, maker–checker, independent approvals, JIT/PAM, transaction limits, immutable logging, post-reviews, and reconciliation**.
6. Integrate compensating controls into the **Joiner–Mover–Leaver (JML)** lifecycle and **HRIS, IAM/IGA, IdP, SSO, SCIM, RBAC/ABAC, PAM** ecosystems to prevent residual access.
7. Handle exceptions when reviewers lose authority, events arrive late, tokens carry stale claims, apps lack enforcement mechanisms, or compensating controls fail.
8. Write illustrative policies, design audits, and create tests proving **compensating controls genuinely reduce risk** rather than existing only on paper.

## 1. What Are Compensating Controls?

**Segregation of Duties (SoD)** is the principle of separating conflicting duties or permissions so a single principal cannot execute an entire sensitive action chain without independent oversight.

For example, in a payment workflow, an organization wants **whoever creates a payment request not to self-approve it**. If an employee concurrently holds `payment.create` and `payment.approve`, the organization must determine whether that person can self-create and self-approve funds.

A **compensating control** is an alternate or supplemental control deployed when **the desired full SoD control cannot be implemented**, aiming to reduce risks arising from one person or principal holding conflicting permissions.

For instance, a small branch has only one accounting clerk handling payment requests. Instead of letting them self-approve unconditionally, the organization requires:

- Payments above a threshold are approved by an independent person at headquarters.
- The clerk cannot modify verified payee details themselves.
- Every transaction is logged with integrity protection and reconciled against bank statements.
- Another reviewer performs daily reconciliation and receives anomaly alerts.
- Excepted permissions carry scope, thresholds, and expiry, reviewed before renewal.

These controls **reduce** risk; they do not make the conflict disappear.

> **Principle:** Prioritize eliminating conflicts via duty separation and least privilege. Use compensating controls only with clear justification, protection proportional to risk, demonstrable effectiveness, accountable owners, and an exception exit plan.

### 1.1. Standard SoD Controls vs. Compensating Controls

| Aspect | Standard SoD Control | Compensating Control |
|---|---|---|
| Objective | Prevent one principal from holding or concurrently using conflicting rights | Reduce risk when duties cannot be fully separated |
| Primary mechanism | Separate roles, approvals, actors, or transaction guards | Dual review, transaction caps, PAM/JIT, alerts, reconciliation |
| Permission conflict | Eliminated or blocked from use per rule | May persist within exception bounds |
| Accountability | Per role owner and SoD policy | Requires risk owner, control owner, independent reviewer |
| Duration | Applied continuously as baseline control | Usually time-bound, requiring reassessment |
| Evidence | Assignment/authorization DENY or business controls | Proves both design and **actual operational execution** |
| Remaining risk | Depends on bypass paths and implementation bugs | Must be assessed, accepted, and tracked separately |

**A "Risk accepted" record cannot be called a compensating control** unless concrete controls exist to reduce the likelihood or impact of improper actions.

### 1.2. Why Does SoD Matter Across the Identity Lifecycle?

Identity lifecycles shift continuously:

- **Joiner:** new permissions are provisioned by job; newcomers might accidentally receive roles bundling create and approve.
- **Mover:** old rights go unrevoked, combining with new rights into conflicting sets.
- **Leaver:** old roles and credentials remain active, defeating duty separation.
- **Rehire:** roles or exceptions from prior employment are reactivated improperly.
- **Workload lifecycle:** a bot, pipeline, or service account accumulates access beyond operational needs.

SoD controls and compensating controls must attach to **grant, change, usage, and revocation points**, not merely a periodic role spreadsheet.

## 2. Types of SoD Conflicts to Understand Before Compensating

### 2.1. Static SoD (SSoD)

**Static SoD** restricts **concurrently assigning** conflicting roles or permissions.

For example, policy prohibits one identity from holding both:

```text
Role A: PaymentCreator
  permissions: payment.create, payment.update

Role B: PaymentApprover
  permissions: payment.approve
```

If the user already holds Role A, IAM/IGA must block or route for review when Role B is requested under the rule.

Comparing only **role names**, however, misses conflicts when equivalent permissions come from a third role, nested group, direct grant, or separate admin account of the same identity.

### 2.2. Dynamic SoD (DSoD)

**Dynamic SoD** restricts **concurrently activating or exercising** conflicting roles/permissions in a specific context.

For example, one person may hold both `payment.create` and `payment.approve` across shifts, yet **must not create and approve the same payment**.

This is a **transaction- or resource-level** control that cannot be replaced by checking "two roles not active in the same session" if the application does not support session role activation.

### 2.3. Real Permission Conflicts Extend Beyond RBAC

| Access Grant Path | Example Risk |
|---|---|
| Direct role | User assigned both Creator and Approver |
| Role hierarchy | Manager role inherits both create and approve |
| Nested directory group | Higher-level group members receive admin rights |
| Direct SaaS permission | Approve permission granted by app owner outside IGA |
| ABAC policy | Overbroad scope condition enables self-approval |
| IAM administrator | Can create accounts and self-assign high roles |
| API key/PAT | Legacy credential retains scope for sensitive ops |
| PAM eligible role | User can self-activate conflicting role |
| Service account | One pipeline both edits code and ships to production |
| Delegated approval | Subject uses delegation to self-approve |

**Compute effective permissions from every source**, not merely two primary IdP groups.

### 2.4. SoD and Least Privilege Are Related Yet Distinct

Someone with minimal permissions—yet holding the exact conflicting pair—still poses major risk. Conversely, segregating duties may stop self-approval while an `ExportAllData` role still breaches least privilege.

Sound design combines:

1. Least action/resource/scope/time privileges.
2. Preventing one principal from bypassing independent steps.
3. Enforcing conditions at runtime.
4. Monitoring and investigating whenever exceptions remain.

## 3. When Should Compensating Controls Be Considered?

Consider them when **duty separation is infeasible** or standard solutions take time to implement, such as:

- Small units lacking local independent staff.
- Legacy applications unable to separate create and approve permissions.
- SaaS systems offering only coarse roles without transaction-level SoD.
- Incident recovery windows requiring on-call staff to cover multiple tasks.
- Brief system transition phases prior to role refactoring.
- Technical operational workloads needing combined access where platforms lack fine-grained delegation.

**Invalid excuses:** "Duty separation is inconvenient," "Grant admin for speed," "Reviewers usually just click Keep," "Nobody checks anyway," or "We have MFA so SoD isn't needed."

### 3.1. Three-Step Selection Order

1. **Eliminate:** can permissions be split, independent approvers assigned, workflows changed, or APIs restricted?
2. **Mitigate:** if not eliminable yet, can scope be narrowed, deadlines set, dual control/JIT required, or self-approval transactions blocked?
3. **Governed compensation:** pick strong detective and response controls covering residual risk; attach risk acceptance, SLAs, and evidence.

Never jump straight to **risk acceptance** before trying lower-risk permission reductions.

### 3.2. When Exceptions Must Not Be Accepted

Some conflicts create risk exceeding organizational tolerance or breach mandatory policy/standards. Never grant access citing "we have logs."

Instead:

- Deny or halt the transaction.
- Split roles/actors.
- Design a controlled alternate workflow.
- Escalate to authorized leadership and consult compliance where needed.
- Never claim "equivalent to SoD" if controls fail to achieve the objective.

Examples in this lesson are **educational models** and do not replace industry regulations, laws, or enterprise risk appetite.

## 4. Risk Assessment Before Deciding on Compensation

An assessment must answer **what harm can happen without segregation** and **how proposed controls reduce that risk**.

### 4.1. Factors to Analyze

| Factor | Example |
|---|---|
| Asset/process | Payments, payroll, production deployment, IAM administration |
| Conflicting capability | `vendor.create` + `payment.approve` |
| Threat scenario | Creating a fictitious payee and self-disbursing funds |
| Impact | Financial loss, data exposure, production alteration |
| Likelihood | Exploitability, transaction frequency, exposure surface |
| Existing preventive controls | Scope, approval, MFA, token audience |
| Existing detective controls | Independent reconciliation, alerts, audit |
| Detection delay | Time from transaction to anomaly detection |
| Response delay | Time from detection to blocking/isolation |
| Reversibility | Whether transactions can be reversed |
| Control independence | Can the conflicted access holder alter/disable the control? |
| Residual risk | Risk remaining after compensation |
| Risk owner | Authority accepting bounded risk |

### 4.2. Payment Scenario Example

```text
Conflict:
  vendor.create + payment.approve

Scenario:
  Holder of both permissions creates a fictitious vendor
  and approves a payout to that vendor.

Proposed controls:
  - New vendors require independent verification.
  - Payments to newly created vendors mandate dual approval.
  - Actions restricted to legal entity A.
  - Payout thresholds and exception duration capped.
  - Daily independent reviewer reconciles new vendors and payouts.
  - Alert if vendor creator matches payment approver.

Residual risk:
  Issues could still occur before reconciliation, so assess
  thresholds and prevention before funds leave the system.
```

A report stating merely "daily audit will catch it" is inadequate if funds transfer irreversibly before the first audit.

### 4.3. Illustrative Risk Matrix

| Conflict | Loss Potential | Appropriate Handling Model |
|---|---|---|
| Create and self-approve payment | Financial, fraud | Transaction-level maker–checker, caps, reconciliation |
| Create user and self-assign admin | Privilege escalation | Independent approval, role allowlists, dual control, PAM |
| Deploy code and bypass CI checks | Supply-chain compromise | Protected branches, signed builds, release gates |
| Create vendor and edit bank account | Payment fraud | Out-of-band verification, 2-person approval, change alerts |
| Edit logs and self-audit logs | Concealing actions | Independent audit sink, immutable retention, SoD |
| Manage secrets and self-approve secret requests | System compromise | Independent secret access approval, JIT, monitoring |
| Generate reports and self-certify accuracy | Inaccurate reporting | Independent source reconciliation, alternate reviewer |
| Self-edit SoD policy and self-grant access | Control bypass | Policy change control, four-eyes, alerting |

Choose controls matching **actual risk chains**; never apply a blanket "Compensating control exists" checkbox to every case.

## 5. Three Layers of Compensating Controls

### 5.1. Preventive Controls: Reduce Opportunity Before Action

Examples:

- **Maker–checker** at transaction steps.
- Independent approval for privileged grants.
- Restricting roles/permissions by resource, tenant, and time.
- Requiring JIT/PAM or session proxies.
- Capping monetary amounts, record counts, and target objects.
- Dual control when editing payees, account recovery, or IAM policies.
- Blocking self-approval based on identity and resource provenance.

Prevention is usually superior to detection for **irreversible** actions.

### 5.2. Detective Controls: Spot Overreach

Examples:

- Integrity-protected audit trails.
- Real-time alerts when creator equals approver.
- Detecting unapproved permission changes.
- Financial discrepancy reports, bank reconciliations.
- Independent review of privileged sessions.
- Correlation across requests, actions, role elevations, and HR sources.
- Reconciliation between desired and actual entitlements.

**Prove logs/alerts are actively reviewed and acted upon**, not merely that a dashboard exists.

### 5.3. Corrective Controls: Limit Damage Post-Detection

Examples:

- Suspend transactions pending verification.
- Revoke roles, PAM sessions, tokens/API keys.
- Freeze accounts upon compromise.
- Reverse or roll back transactions where business processes permit.
- Escalate incidents to security/finance owners.
- Narrow policies, fix role hierarchies and connector mappings.
- Review other permissions sharing the same root cause.
- Retain evidence and update the risk register.

All three layers usually combine. A detector lacking responders or timely blocking capability **cannot compensate** for underlying risk.

### 5.4. Risk-to-Control Comparison Table

| Risk Scenario | Preventive | Detective | Corrective |
|---|---|---|---|
| Self-approve payment | Check `createdBy != approver` | Alert on matching principal | Hold/reverse per policy |
| Self-grant admin | Dual approval and role scope | Immutable role-change logs | Revoke admin, rotate credentials |
| Unreviewed deploy | Protected pipeline/release gate | Audit build provenance | Rollback, incident review |
| Unauthorized export | Scope/limit, MFA step-up | Export analytics and alerts | Revoke access, data incident |
| Leaver uses old token | Account guard/introspection | Runtime logs post-effective Leaver | Invalidate sessions/tokens |
| Service account self-approves | Separate principals/credentials | Detect cross-service actions | Rotate credentials, disable action |

## 6. Maker–Checker and Dual Control

**Maker–checker** separates the initiator/data-entry actor (**maker**) from the reviewer/approver (**checker**). This is typically a **direct preventive control**, serving either as standard SoD design or compensation for assignment-level role overlap.

### 6.1. Transaction-Level Checks

A payment workflow must verify:

1. Which transaction did the maker create?
2. Does the checker have a distinct identity from the maker?
3. Does the checker hold the role and scope permitting approval?
4. Are shared accounts, delegated identities, or shared credentials involved?
5. Did amount, vendor, or critical fields change after the checker reviewed?
6. Can the approver mutate transaction state to bypass the gate?
7. Are approval deadlines and security context still valid?

```text
DENY approval WHEN
    payment.createdByIdentityId == actor.identityId

AND require:
    actor has payment.approve
    actor allowed tenant/branch scope includes payment
    payment.currentState == PENDING_APPROVAL
    approval references exact immutable payment version
```

This is explanatory pseudocode: **allow conditions must be evaluated together**, not a lone ID comparison. If aliases or secondary accounts exist, resolve them to the same stable identity.

### 6.2. Dual Control Is More Than "Two Button Clicks"

Two distinct accounts can belong to one person. One person may also hold delegation from checker to maker, causing indirect self-approval.

Check that:

- Both actors differ in **identity**, not just username.
- No shared service principal steers both steps.
- No delegation violates SoD.
- Records cannot change post-check without requiring re-approval.
- Approvals are recorded from authenticated sources.
- Critical operations commit only once all gates pass.

### 6.3. Four-Eyes Principle

**Four-eyes** requires sensitive actions to be reviewed/authorized by two parties per policy. When applied to IAM administrative privileges, each party must possess appropriate authority and independence.

Not every operation needs four eyes; for high-consequence actions, independent pre-commit approval is generally far stronger than post-change review after irreversible effects.

## 7. Transaction Limits and Permission Scoping

Useful compensation shrinks the **blast radius** when users must hold conflicting capabilities.

### 7.1. Applicable Limits

- Cumulative daily/shift transaction value.
- Per-payment or per-approval thresholds.
- Allowlisted, verified vendors/beneficiaries.
- Specific tenants, branches, projects, or accounts operable by the principal.
- Action restrictions: read-only, create-only, no bulk/export.
- Exported record quotas and risk-based rate limiting.
- Approved hours and shifts.
- PAM/JIT resource allowlists.
- Step-up authentication requirements above thresholds.

Thresholds must be approved by **business/risk owners**; no universal monetary cap or duration suits every enterprise.

### 7.2. Preventing Split-Transaction Threshold Bypass

If transactions above a cap require dual approval, an attacker may split one large amount into multiple smaller transactions.

Monitor:

- Cumulative thresholds by identity, vendor, business entity, and time window.
- Clustered transfers to the same beneficiary.
- Vendor creation/modification shortly before payments.
- Replay or split-transaction indicators.
- Limits tracked by account and **same identity** to prevent alias evasion.

Transaction controls must examine business flows, not solely a static per-call limit at one endpoint.

### 7.3. Example Threshold Table (Illustrative Only)

| Scenario | Guard | Reviewer/Alert |
|---|---|---|
| Small in-scope payment | Require permission + no self-approval | Daily independent reconciliation |
| Payment above risk threshold | Independent pre-approval | Real-time alert |
| Payment to new vendor | Out-of-band vendor verification | Finance control owner |
| Bank account modification | Dual authorization + change freeze | Immediate alert, audit |
| Sensitive data export | Scope + MFA + export quota | Data owner monitoring |
| JIT production operation | Resource allowlist + TTL | PAM recording/review |

Never equate "below threshold" with "SoD unneeded" if policy mandates segregation across all transactions.

## 8. Privileged Access Management, JIT, and JEA

Elevated privileges may be unavoidable during emergency support, yet **duration, scope, and out-of-band use** should be minimized.

### 8.1. Just-in-Time (JIT)

**JIT** activates privileges only when work requires them, typically within an approved window.

A production SoD exception may require:

- An open incident/change ticket.
- Operator authenticated with strong MFA.
- Independent approver or valid emergency policy.
- Specific role/scope for a service or cluster.
- Explicit `validFrom` and `validUntil`.
- PAM session control and audit.
- Early revocation on Mover/Leaver or security hold.
- Post-action review.

Short duration **does not replace blocking self-approval** when harm takes seconds.

### 8.2. Just-Enough Access (JEA)

**JEA** focuses on **just-enough** permissions. An operator may receive `service.restart` on one service instead of `cluster.admin` across every cluster.

JIT and JEA work together. `GlobalAdmin` granted for 20 minutes can still impact the entire organization in 20 minutes.

### 8.3. PAM Does Not Automatically Close Every Access Path

PAM may restrict sessions through a proxy while accounts retain:

- Personal SSH keys.
- Issued cloud tokens.
- App-local admin passwords.
- Personal access tokens.
- Independent SSO sessions.
- Local service accounts with equivalent roles.

Reconcile **every permission execution path**, rather than closing only a PAM session.

### 8.4. Break-Glass

Break-glass may bypass parts of routine approvals in predefined emergencies, yet is **never an unbounded exception**.

A scenario requires:

1. Pre-approved emergency criteria.
2. Activator's identity and rationale.
3. Scope, duration, and needed permissions.
4. Independent monitoring and activation alerts.
5. Post-review by an authorized party.
6. Proper credential revocation/rotation.
7. Documentation of residual risk and exceptions.
8. Never using break-glass routinely to dodge SoD.

## 9. Independent Review and Detective Controls

### 9.1. Reviewers Must Be Independent of Monitored Actors

A "daily transaction review" control is worthless if **the creator/approver of transactions is also the sole person confirming the review**.

Independence can be designed via:

- Reviewers belonging to a different team/reporting line than operators.
- Reviewers unable to modify/delete source logs.
- Authorized business owners or finance controllers.
- Security operations holding read-only audit access.
- SoD over assigning reviewers and closing exceptions themselves.

Reviewers need **sufficient context** to spot anomalies—never just a summary email showing total transaction counts.

### 9.2. Reviews Must Prove Real Action

Evidence should include:

- List of transactions/permissions inspected.
- Timestamps and data scope.
- Reviewer identity and authority.
- Specific fields reconciled.
- Anomaly/no-anomaly findings.
- Cases/incidents opened when issues arose.
- Investigation SLAs and closure dates with evidence.
- Confirmation reviewers did not self-review their own transactions.

A configured dashboard that nobody reads **does not prove detective controls work**.

### 9.3. Risk-Based Frequency

For irreversible fund transfers, month-end reviews arrive far too late. For lower-sensitivity, reversible changes, daily/weekly reviews may suffice per policy.

Define:

```text
Detection SLA: maximum delay before detection?
Acknowledgement SLA: who acknowledges alerts and by when?
Response SLA: how fast must access/actions be blocked or fixed?
Evidence SLA: when must investigation records be finalized?
Escalation: if the owner fails to respond, who receives escalation?
```

These SLAs must stem from risk and operational capacity, not arbitrary numbers chosen just to "pass certification."

## 10. Logging, Integrity, and Accountable Monitoring

### 10.1. Events to Capture

For conflicting transactions or access, logs can include:

```text
SOD_CONFLICT_DETECTED
COMPENSATING_CONTROL_EXCEPTION_REQUESTED
RISK_ASSESSMENT_COMPLETED
EXCEPTION_APPROVED
JIT_ROLE_ACTIVATED
PRIVILEGED_ACTION_ATTEMPTED
MAKER_CHECKER_CONTROL_EVALUATED
TRANSACTION_APPROVED_OR_DENIED
INDEPENDENT_REVIEW_COMPLETED
CONTROL_TEST_FAILED
EXCEPTION_EXPIRED
ROLE_OR_ENTITLEMENT_REVOKED
EFFECTIVE_ACCESS_VERIFIED
INCIDENT_ESCALATED
```

Every event requires source, correlation, and exact actor; never emit synthetic "reviewed" events without a real reviewer.

### 10.2. Append-Only and Tamper Detection

Practices include:

- Audit sinks isolated from monitored systems.
- Append-only or retention-locked storage where appropriate.
- Hashes/hash chains, MACs, or signatures within a trust model.
- Synchronized timestamps and event sequence numbers.
- Alerts if a log source goes silent or develops gaps.
- SoD separating system administration from audit administration.
- Read controls based on data classification.

**Hashing a log does not prove completeness or truthfulness of the original input.** If operators can disable logging beforehand, add source-loss detection or independent verification.

### 10.3. Never Log Credentials

Avoid logging passwords, session cookies, private keys, access/refresh tokens, OTPs, or recovery codes. Log **token references, principal IDs, role IDs, resource IDs, and request IDs** per data minimization and privacy policies.

Evidence must support investigations without expanding secret-exposure surfaces.

## 11. SoD Exception Packages Must Be Structured

A compensating exception must be **identified, approved, tested, monitored, and terminated**, not merely a flag `approved=true`.

### 11.1. Recommended Metadata

| Field | Meaning |
|---|---|
| `exceptionId` | Exception identifier |
| `identityId` / `accountId` | Related subject and account |
| `conflictRuleId` | Conflicting SoD rule |
| `conflictingPermissions` | Actual capabilities causing conflict |
| `targetApplication/tenant` | System and tenant |
| `resourceScope` | Resources covered by the exception |
| `businessJustification` | Why duties cannot be separated |
| `alternativesConsidered` | Standard options evaluated |
| `riskRatingBefore/After` | Inherent vs. residual risk assessment |
| `controlIds` | Specific compensating controls |
| `controlOwner` | Party accountable for operating controls |
| `independentReviewer` | Party reviewing outcomes |
| `riskAcceptingAuthority` | Authority accepting residual risk |
| `validFrom/validUntil` | Exception window |
| `reviewDueAt` | Reassessment deadline |
| `approvalPolicyVersion` | Policy version |
| `status` | Pending, active, expired, revoked, exception |
| `evidenceReferences` | Logs, approvals, control tests, readbacks |
| `terminationCriteria` | Conditions mandating exception termination |

### 11.2. Internal JSON Example

```json
{
  "exceptionId": "SOD-EXC-2026-0192",
  "identityId": "IDN-4207",
  "targetApplication": "FINANCE_PAYMENTS",
  "tenantId": "corp-vn",
  "conflictRuleId": "SOD-PAYMENT-MAKER-APPROVER",
  "conflictingPermissions": [
    "payment.create",
    "payment.approve"
  ],
  "businessJustification": "Temporary shift coverage during branch staffing gap",
  "resourceScope": {
    "branchIds": ["BRANCH-A"]
  },
  "alternativesConsidered": [
    "Remote central checker",
    "Split role assignments"
  ],
  "controlIds": [
    "CTRL-TRANSACTION-DUAL-APPROVAL",
    "CTRL-DAILY-INDEPENDENT-RECONCILIATION",
    "CTRL-JIT-EXPIRY"
  ],
  "riskOwner": "FINANCE-CONTROLLER",
  "controlOwner": "FINANCE-OPERATIONS",
  "independentReviewer": "INTERNAL-CONTROL",
  "validFrom": "2026-12-03T02:00:00Z",
  "validUntil": "2026-12-10T02:00:00Z",
  "reviewDueAt": "2026-12-08T02:00:00Z",
  "approvalPolicyVersion": "sod-exception-v5",
  "status": "PENDING_CONTROL_VERIFICATION"
}
```

This is an **illustrative schema**, not an SoD, SCIM, or vendor API standard. Roles/IDs must link to organizational catalogs and workflows.

### 11.3. Compensating Controls Must Have Tests and Owners

```text
CTRL-TRANSACTION-DUAL-APPROVAL
  Type: Preventive
  Owner: Finance platform owner
  Test: Maker cannot approve own payment
  Evidence: Backend decision + transaction event

CTRL-DAILY-INDEPENDENT-RECONCILIATION
  Type: Detective
  Owner: Finance controller
  Test: Independent reviewer checks all exception transactions
  Evidence: Review record + anomaly cases

CTRL-JIT-EXPIRY
  Type: Preventive/corrective
  Owner: IAM/PAM operations
  Test: Role no longer usable after validUntil or Leaver
  Evidence: PAM state + target readback + runtime DENY
```

A control having only a name—without **who runs it, when it runs, and how to prove it**—is not a reliable control.

## 12. Exception Approval Workflow

```mermaid
flowchart TD
    A["SoD conflict detected"]
    B["Resolve identity, effective permissions, scope"]
    C{"Eliminate via duty split / least privilege?"}
    D["Eliminate conflict: fix roles/assignments/policy"]
    E["Assess risk and alternate controls"]
    F{"Residual risk within acceptable level?"}
    G["Deny exception / redesign workflow"]
    H["Design preventive + detective + corrective controls"]
    I["Verify owners, independent reviewers, control tests"]
    J{"Control evidence ready?"}
    K["Risk owner approval and time bound"]
    L["Activate minimal exception, monitor continuously"]
    M["Periodic review / JML event / expiry"]
    N{"Conditions ended or control failed?"}
    O["Revoke / suspend / handle incident"]
    P["Reconcile and close with evidence"]
    A --> B
    B --> C
    C -->|"Yes"| D
    C -->|"No"| E
    E --> F
    F -->|"No"| G
    F -->|"Yes"| H
    H --> I
    I --> J
    J -->|"No"| G
    J -->|"Yes"| K
    K --> L
    L --> M
    M --> N
    N -->|"Yes"| O
    N -->|"No, still valid"| L
    O --> P
    D --> P
```

### 12.1. Approval Responsibilities

A workflow can distribute roles:

1. **Requester/beneficiary:** states business need.
2. **Business owner:** confirms whether duty separation is feasible.
3. **IAM/IGA owner:** computes effective permissions and conflicts.
4. **Application owner:** verifies enforcement supports the controls.
5. **Security/risk owner:** evaluates compensating controls and residual risk.
6. **Independent approver:** approves when policy requires.
7. **Control owner:** executes and evidences controls.
8. **Auditor:** assesses afterward; never edits evidence.

Exception beneficiaries must not serve as the **sole acceptor of residual risk** where policy requires independence.

### 12.2. Exception Decisions Differ From Access Approvals

An approved SoD exception **does not automatically grant roles/permissions**. It only permits a **special access-evaluation path** within approved bounds. Granting access still requires:

- Valid identity/account.
- Request/entitlement approval where needed.
- Compliant MFA/risk/SoD policies.
- Scope and time bounds.
- Provisioning/readback.
- Runtime enforcement.

Likewise, an approved access request **does not automatically legitimize an SoD conflict** without a valid exception.

### 12.3. No Silent Renewals

Renewing an exception requires re-evaluating:

- Does the genuine need persist?
- Did the user Move or change roles?
- Can duties now be separated rather than compensated?
- Are independent controls still working well?
- Have anomalies or incidents occurred?
- Did residual risk change?
- Have duration caps/cumulative exposure limits been exceeded?

Never copy `validUntil` to a future date automatically when an approver is silent.

## 13. SoD Exception State Machine

```mermaid
stateDiagram-v2
    [*] --> DETECTED
    DETECTED --> ASSESSING
    ASSESSING --> REJECTED: Insufficient justification
    ASSESSING --> REMEDIATED: Duties separated
    ASSESSING --> PENDING_APPROVAL: Compensating plan exists
    PENDING_APPROVAL --> REJECTED: Risk owner rejects
    PENDING_APPROVAL --> CONTROL_VALIDATION: Approved in principle
    CONTROL_VALIDATION --> ACTIVE: Control tests + policy pass
    CONTROL_VALIDATION --> SUSPENDED: Controls not operational
    ACTIVE --> REVIEW_DUE: Review due
    REVIEW_DUE --> ACTIVE: Revalidated + approved
    ACTIVE --> SUSPENDED: Control fail / risk hold
    ACTIVE --> REVOKE_PENDING: Expiry / Mover / Leaver
    SUSPENDED --> REVOKE_PENDING: Cannot restore safely
    REVOKE_PENDING --> REVOKED_VERIFIED: Revoke + readback
    REVOKE_PENDING --> EXCEPTION_OPEN: Target revoke failed
    EXCEPTION_OPEN --> REVOKED_VERIFIED: Remediation verified
    REJECTED --> [*]
    REMEDIATED --> [*]
    REVOKED_VERIFIED --> [*]
```

This is an illustrative workflow diagram. Distinguish **exception approved**, **control deployed**, **entitlement active**, **control monitoring active**, and **revocation verified**.

### 13.1. When a Control Fails: How to Respond?

If a dual-approval service fails or an independent review misses its deadline, enforce a fail-safe policy:

- For high-risk actions: block, suspend, or route to independent pre-commit review.
- For in-flight transactions: safely hold/queue where possible.
- Open an incident or exception with severity, owner, and SLA.
- Never skip checks and permit actions because "the control is temporarily unavailable."
- Never silently keep an exception ACTIVE while its controls are non-operational.

"Compensating" means **substituting controls**, not dropping controls upon failure.

## 14. RBAC/ABAC and Runtime Conflict Blocking

### 14.1. Role Assignments Do Not Capture Full Transaction Context

One person holding Creator and Approver across two disjoint scopes need not have a practical conflict if scopes never overlap and policy guarantees isolation.

Conversely, holding a single role `FinanceSupervisor` may bundle both permissions via role hierarchy.

Analyze:

```text
Assigned roles + inherited roles
    → Candidate permissions
    → Direct entitlements / ACLs
    → Resource/tenant scope
    → Time-bound grants
    → Exception and SoD rules
    → Effective permissions at request time
```

### 14.2. ABAC Supports Transactional SoD

ABAC can evaluate:

- `subject.identityId`.
- `subject.lifecycleState`.
- `subject.accountState`.
- `subject.allowedTenantIds`.
- `resource.createdByIdentityId`.
- `resource.approvedByIdentityId`.
- `action`.
- `environment.trustedTime`.
- `activeExceptionId`, scope, and control status.
- `authenticationAssurance`.

Illustrative rule:

```text
function canApprovePayment(actor, payment, context):
    require actor.lifecycleState == ACTIVE
    require actor.accountState == ENABLED
    require actor.effectivePermissions has payment.approve
    require actor.tenantScope includes payment.tenantId
    require payment.state == PENDING_APPROVAL
    require actor.identityId != payment.createdByIdentityId
    require context.authenticationAssuranceMeetsPolicy
    return PERMIT
```

If business policy **requires creator != approver**, never insert `if exception active then ignore createdBy check` unless an **approved, enforced substitute control** achieves the equivalent objective. Even less should a client-sent `exception=true` field grant access.

### 14.3. Decisions Under Compensating Controls

A conceptual model for legacy setups lacking full segregation:

```text
Normal decision:
  Permit only when user has permission and no SoD conflict.

Exceptional decision:
  Permit only when:
    conflict has an approved exception in current scope
    AND exception still active and risk approval current
    AND mandatory compensating controls are operational
    AND transaction-specific independent gate passes
    AND account/lifecycle/tenant/role/time guards pass.

Otherwise:
  Deny / hold / review, never default Permit.
```

Keep clear: a **detective-only** post-action control may be **insufficient** for irreversible operations. Not every conflict can be compensated by "permit then log."

## 15. Java Backend Example: Self-Approval and Exception Guards

The following is **Java-oriented pseudocode**; service and method names are illustrative, not directly compilable Spring Security APIs.

```java
@Transactional
public PaymentResult approvePayment(
        long paymentId, AuthenticatedPrincipal actor) {

    Payment payment = paymentRepository.findForUpdate(paymentId)
        .orElseThrow(NotFoundException::new);

    iamGuard.requireIdentityActive(actor.identityId());
    iamGuard.requireTargetAccountEnabled(actor.accountId());
    authorization.requirePermission(actor, "payment.approve");
    authorization.requireTenantAndBranchScope(actor, payment);
    authorization.requireFreshAuthentication(actor, "PAYMENT_APPROVAL");

    if (payment.createdByIdentityId().equals(actor.identityId())) {
        // Normally makers cannot self-approve.
        // Exception proceeds only if policy includes an independent gate.
        ExceptionDecision exception =
            sodExceptionService.evaluatePaymentException(actor, payment);

        if (!exception.isApprovedAndInScopeAndOperational()) {
            throw new AccessDeniedException("SoD conflict");
        }

        independentGate.requireSecondAuthorizedIdentityApproval(
            payment.id(), payment.version(), exception.id()
        );
    }

    paymentPolicy.requirePendingAndUnchanged(payment);
    auditService.recordRequiredApprovalDecision(actor, payment);
    return paymentService.commitApprovedPayment(payment, actor);
}
```

### 15.1. Mandatory Requirements Beyond Pseudocode

- `@Transactional` works only when the framework genuinely wraps transactions and callers enter through the right proxy/path.
- Locking/optimistic versioning must prevent **TOCTOU** between check and commit.
- Independent approvals must reference **the exact transaction version**, not merely the payment ID.
- Mandatory audit obligations must participate via appropriate transactions/outbox patterns so commits never succeed without evidence.
- Every API/batch/message consumer executing payments must enforce **the same guards**.
- Service principals holding commit rights must not arbitrarily bypass decisions.
- IdP/MFA proofs do not prove entitlement or scope.
- An exception with ACTIVE status in a database does not prove **controls are operational**.

### 15.2. Separating PEP, PDP, and System of Record

Components may be organized as:

- **PEP:** backend API/service enforcing decisions.
- **PDP:** policy engine returning Permit/Deny/Indeterminate across subject/action/resource/context.
- **PIP:** provides identity lifecycle, grants, exception state, transaction owner, risk.
- **PAP:** manages policies, approval workflows, versions, and owners.

Depending on platform, roles may coexist in one service. **What matters is trusted attribute sources and zero enforcement bypass paths.**

## 16. IAM/IGA, IdP, SSO, Directory, and SCIM

### 16.1. IAM/IGA Governs Conflicts and Exceptions

IGA can:

1. Collect identity/account/entitlement inventory.
2. Compute effective permissions and conflict rules.
3. Block access requests violating SoD.
4. Route exceptions to business/risk owners.
5. Track policy versions, scopes, expiries, and controls.
6. Provision roles/groups when eligible.
7. Reconcile target grants.
8. Detect Mover/Leaver events invalidating exceptions.
9. Report audits and remediation.

Not every IGA system can enforce transactional SoD inside application APIs. When IGA manages only assignments, **backends must still enforce per-transaction rules**.

### 16.2. IdP and SSO

IdPs provide authentication, MFA, and group/app assignments. SSO via SAML/OIDC conveys authentication results and claims, yet:

- Successful sign-in does not mean SoD is satisfied.
- Tokens can hold stale role/group snapshots after a Mover.
- Apps may retain sessions after an IdP account is disabled.
- MFA strengthens confidence in the principal without separating two conflicting duties.
- Removing a directory group does not guarantee removing app-local roles or tokens.

For conflicting privileges, backends need **fresh authorization or revocation** proportional to risk.

### 16.3. SCIM

SCIM 2.0 manages `User` and `Group` objects at targets where supported. It can add/remove memberships or deactivate accounts, yet **defines no universal SoD or compensating-control semantics across SaaS apps**.

Example: IGA removes a User from the approvers Group via SCIM:

```http
PATCH /scim/v2/Groups/scim-group-208 HTTP/1.1
Host: provisioning.example.org
Authorization: Bearer <redacted>
Content-Type: application/scim+json

{
  "schemas": [
    "urn:ietf:params:scim:api:messages:2.0:PatchOp"
  ],
  "Operations": [
    {
      "op": "remove",
      "path": "members[value eq \"scim-user-4207\"]"
    }
  ]
}
```

This is illustrative; verify Group ID, User ID at the **target SCIM server**, tenant, PATCH permissions, and readback. **HTTP 2xx does not guarantee the app deleted all permissions, sessions, or tokens.**

### 16.4. Nested Groups, Direct Grants, and App-Local Roles

Someone may lose a directory group yet retain `payment.approve` directly inside the app. SoD reconciliation must gather **actual entitlements** from both directories and app-specific APIs, not solely IGA desired state.

When targets lack sufficient inventory APIs, reports must call out **coverage gaps**, never assuming zero conflicts.

## 17. Compensating Controls in Joiner–Mover–Leaver

### 17.1. Joiner: Never Grant Exceptions as Birthright

Baseline job permissions may be auto-assigned when eligible. However, **SoD exceptions must never become birthright** simply by job title or department.

For newcomers:

- Verify identity and account correlation.
- Define roles/permissions from least privilege.
- Run pre-grant SoD checks.
- On conflict, remove or route a dedicated exception.
- Block sensitive permission use until approvals/controls are ready.
- Record effective date, owner, scope, and expiry.

### 17.2. Mover: Halt Exceptions When Conditions Change

Example: An transfers from Sales to Finance:

```text
Before Mover:
  sales.customer.update
  sales.discount.approve (temporary exception)

After Mover:
  finance.invoice.read
  finance.payment.approve

Hazard:
  Unrevoked old Sales role + new Finance role
  creates out-of-function customer/payment manipulation paths.
```

Mover workflows must recompute desired roles, catch conflicts from old and new access, **invalidate exceptions no longer matching scope/unit**, and revoke app-local grants.

Never use an old manager's exception approval to legitimize new roles in another unit.

### 17.3. Leaver: All Departed User Exceptions Lose Access Basis

When Leaver takes effect:

1. Disable accounts per policy.
2. SoD exceptions must stop granting access or sustaining sessions.
3. Block pending JIT/approvals and scheduled activations.
4. Revoke roles/groups/entitlements.
5. Check tokens/sessions/API keys, privileged accounts, and direct grants.
6. Reconcile actual target state.
7. Open an incident/exception if blocking cannot be verified.

**A risk owner's exception valid through next month cannot let a Leaver continue using access.**

### 17.4. Rehire and Engagement Epoch

When an identity is rehired, bind access grants to the **current engagement/lifecycle version**. Never restore prior exceptions merely because email or identity ID matches.

### 17.5. Contractors and Guests

Contractors may need exceptions for shifts or staffing gaps, yet exception deadlines must never automatically exceed **contract end dates/sponsor authority**.

For federated guests, successful authentication by a partner IdP does not prove the enterprise sponsor still approves internal business privileges.

## 18. Service Accounts and Workload Identities

**Non-human identities (NHIs)** such as bots, CI/CD runners, microservices, and scheduled jobs can hold conflicting permissions or be abused to bypass human SoD.

### 18.1. Pipeline Scenario

A CI/CD service principal might both:

- Edit source or build artifacts.
- Sign/approve releases.
- Deploy to production.
- Modify audit trails.

If its credential leaks, an attacker can alter code and deploy straight to production, bypassing human review.

Mitigations:

- Separate build and deploy principals where feasible.
- Protected branches, code-owner reviews, artifact provenance, and release gates.
- Audience/action/resource-scoped tokens with short TTLs.
- Workload federation or managed identities over static secrets where suitable.
- Policies verifying **approved artifacts**, not only the deployer role.
- Independent auditing and rollback/incident playbooks.
- Clear owner teams and service lifecycles.

**A short-lived token does not cure unbounded entitlements** if the workload can mint fresh tokens with identical rights.

### 18.2. Confused Deputy

A privileged workload may be tricked by a lower-privileged client into acting on its behalf. PEPs must identify **end-user actor**, **service principal**, and whether the action is validly delegated within scope.

Never allow an operator lacking `payment.approve` to invoke a bot holding approve rights without passing equivalent policy checks.

### 18.3. When a Service Account Owner Leaves (Leaver)

Distinguish:

- **Human Leaver:** revoke personal credentials/permissions.
- **Workload still needed:** transfer ownership, inspect scope and secret exposure.
- **Workload unneeded:** decommission and revoke per plan.
- **Credentials shared with the departing person:** rotate/invalidate per risk.

Do not blindly delete essential service principals just because their creator left; equally, never leave orphaned accounts without owners or controls.

## 19. Time-Bound Controls and Operational State

### 19.1. Exceptions Valid Within a Time Window

Illustrative model:

```text
Exception is eligible only if:
  validFrom <= trustedNow < validUntil
  identity lifecycle is ACTIVE
  account is ENABLED
  entitlement and scope still match approved exception
  compensating controls are OPERATIONAL
  risk/approval is not revoked
```

Use UTC or offset-aware ISO 8601 and **trusted server time**, never client-supplied timestamps.

### 19.2. Exception Expiry Differs From Token Expiry

Example:

```text
14:00  Production-role exception becomes active.
14:05  JWT issued carrying this role, exp=16:00.
14:30  Exception validUntil.
14:40  Backend trusts JWT alone without checking current grants/exceptions.
```

If the API still Permits at 14:40, **residual access** exists. Implement runtime current-state checks, introspection/revocation, session invalidation, or PAM leases where appropriate.

### 19.3. Scheduled Revokes Alone Are Insufficient for High Privileges

A group-removal job may lag due to 429s, queue backlogs, or connector downtime. For high-impact access, pair scheduled cleanup with **time-bound runtime guards** or proxy/session enforcement.

If immediate revocation is impossible, declare **maximum latency, risks, extra compensating measures, and the exception owner**.

### 19.4. Control Health Is an Authorization Attribute

An SoD exception may be unexpired while the **independent reviewer is away**, the log sink failed, or the dual-approval service stopped.

When a mandatory control stops operating, enforce **SUSPENDED/REVIEW_REQUIRED/DENY** per risk policy rather than continuing to use the exception by default.

## 20. Auditing and Operational Evidence

### 20.1. Two Separate Evidence Categories

1. **Governance evidence:** conflict, rationale, alternatives, owner/risk acceptance, policy, duration.
2. **Operational evidence:** controls actually running, blocked/reviewed transactions, logs/alerts, remediation, target readbacks.

A signed PDF exception form proves governance intent, yet **does not prove the system enforced dual approval**.

### 20.2. Example Audit Event

```json
{
  "eventType": "SOD_COMPENSATING_CONTROL_EVALUATED",
  "exceptionId": "SOD-EXC-2026-0192",
  "conflictRuleId": "SOD-PAYMENT-MAKER-APPROVER",
  "identityId": "IDN-4207",
  "targetAccountId": "PAY-U-882",
  "tenantId": "corp-vn",
  "action": "payment.approve",
  "resourceReference": "PAY-7401",
  "resourceVersion": 8,
  "policyVersion": "sod-exception-v5",
  "lifecycleSourceVersion": 93,
  "controls": {
    "independentApproval": "PASS",
    "scopeAndLimit": "PASS",
    "jitWindow": "PASS",
    "auditSink": "HEALTHY"
  },
  "decision": "PERMIT",
  "pepEnforcement": "TRANSACTION_COMMITTED",
  "independentReviewerIdentityId": "IDN-REVIEW-042",
  "correlationId": "IAM-SOD-73018"
}
```

This is an illustrative schema, not a standard format of XACML, SCIM, or any product.

### 20.3. Verification Levels

| Status | What Is Proven |
|---|---|
| `EXCEPTION_REQUESTED` | Exception was requested |
| `RISK_ASSESSED` | Risk analyzed and accountable party identified |
| `APPROVED` | Risk owner/approver consented |
| `CONTROL_CONFIGURED` | Controls configured |
| `CONTROL_TESTED` | Tests passed within specified scope |
| `CONTROL_OPERATIONAL_VERIFIED` | Controls actively running with evidence |
| `ENTITLEMENT_ACTIVATED` | Target received scoped access |
| `TRANSACTION_GUARD_VERIFIED` | Transactions properly blocked/allowed |
| `REVOKE_REQUESTED` | Revocation requested |
| `TARGET_REVOKED_VERIFIED` | Target readback proves removal |
| `EFFECTIVE_ACCESS_DENIED` | API/PAM/session no longer permits access |
| `EXCEPTION_OPEN` | Discrepancy exists, insufficient evidence |

Never substitute `APPROVED` for `CONTROL_OPERATIONAL_VERIFIED` or `EFFECTIVE_ACCESS_DENIED`.

### 20.4. Audit and Privacy

Evidence can contain sensitive transaction and personnel details. Enforce read controls, retention, data minimization, and integrity; never log passwords, tokens, API keys, session cookies, or private keys.

An independent reviewer needs enough data to spot anomalies without necessarily viewing unrelated PII.

## 21. Reconciliation and Detecting Residual SoD

**Desired access** derives from lifecycle, role policies, approvals, valid exceptions, and approved scopes. **Actual access** must be read from directories, PAM, apps, and direct grants.

### 21.1. Comparing Desired With Actual

| Desired / Policy | Actual | Classification | Handling |
|---|---|---|---|
| SoD conflict forbidden | User holds both rights and can self-approve | **Unmitigated conflict** | Block, revoke, or deploy real controls |
| Valid exception in scope A | App role covers whole tenant | **Overprivileged** | Narrow scope or reject exception |
| Exception expired | Group/role still present | **Expired exception active** | Revoke, read back |
| User is Leaver | Admin session still active | **Residual access** | Invalidate/disable, incident |
| Control requires independent review | No review records exist | **Compensating control failure** | Suspend/escalate |
| Role removed | Stale token still Permits | **Stale authorization** | Token/session/PDP handling |
| SoD rule accurate in IGA | App has direct grant breaking rule | **Governance drift** | Reconciliation and revoke |
| Maker/checker require distinct identities | Two accounts of one identity approved | **Self-approval bypass** | Block/investigate |
| Workload needs read-only | Service holds admin | **Workload excess permission** | Fix policy/rotate credentials |
| Connector errors, actual unclear | Cannot verify | **Unknown** | Open exception; do not assume safety |

### 21.2. Access With Multiple Grant Sources

A user may get `payment.approve` from Role A and direct app grant B. Removing Role A does not revoke effective access if B remains.

Track **grant provenance**, role hierarchies, account mappings, and scopes. Never mark an SoD conflict resolved solely because one group membership was removed.

### 21.3. Event and Version Management

If HR emits Mover/Leaver and queues deliver an old event, IAM must not re-add revoked access.

Pseudocode:

```text
function reconcileSodException(exceptionId):
    exception = loadCurrentException(exceptionId)
    identity = loadCurrentAuthoritativeLifecycle(exception.identityId)
    actual = readCompleteTargetEntitlements(exception.target)

    if actual is UNKNOWN:
        openDataQualityException()
        return

    if identity.status != ACTIVE:
        enforceRevocation(exception, actual)
        verifyEffectiveAccessDenied()
        return

    conflict = calculateEffectiveConflict(identity, actual)
    controls = verifyRequiredControlOperationalState(exception)

    if not exception.isCurrent or not controls.allMandatoryPass:
        enforceRevocationOrTransactionHold(exception, actual)
        return

    if conflict.scopeExceedsApprovedException:
        holdAndEscalate("SCOPE_VIOLATION")
        return

    documentResidualRiskAndReadback()
```

This is pseudocode. Real implementations need concurrency guards, idempotency, and handling for multi-grant sources.

## 22. Operations Organization and RACI

Compensating controls cannot run solely on promises from the person holding conflicting permissions.

| Activity | Primary Owner | Collaborators |
|---|---|---|
| Identify conflicts | IAM/IGA policy owner | App/data owner, security |
| Assess business necessity | Process/business owner | Manager/sponsor |
| Assess residual risk | Risk/security owner | Process owner, compliance |
| Approve exception | Policy-authorized party | Independent SoD reviewer |
| Implement technical controls | Application/IAM/PAM owner | Engineering/operations |
| Test effectiveness | Technical owner + independent reviewer | QA/security |
| Monitor alerts/reconciliation | Control owner/SOC/finance control | App owner |
| Handle incidents | Security + business owner | IAM, target owner |
| Terminate/renew exceptions | Risk owner and access owner | IAM/IGA |
| Audit evidence assessment | Independent audit/compliance | Evidence-providing owners |

This is a suggested split; actual RACIs must specify who is **Responsible, Accountable, Consulted, and Informed** for each process rather than assigning everything to a generic "IT" role.

### 22.1. Checking Control-Owner Independence

If the person holding conflicting permissions can also:

- Disable alerts.
- Overwrite audit logs.
- Self-close incidents.
- Self-approve exceptions.
- Alter policies/reviewers.
- Raise check thresholds too high.

Then controls lack independence. Segregate policy/log administration and monitoring, or add robust independent oversight.

## 23. Metrics and Alerting

### 23.1. Metrics to Track

| Metric | Meaning |
|---|---|
| **Open SoD conflict count** | Remaining conflicts by risk class |
| **Compensated conflict coverage** | Conflicts backed by evidenced operational controls |
| **Unmitigated conflict count** | Conflicts lacking sufficient handling |
| **Exception duration P50/P95** | How long exceptions stay active |
| **Overdue exception count** | Expired exceptions still active |
| **Residual risk acceptance coverage** | Exceptions having authorized risk owners and acceptances |
| **Control test pass rate** | Proportion of control tests passing |
| **Independent review SLA** | Compliance rate of post-transaction reviews |
| **Alert acknowledgement/response latency** | Detection and response lag |
| **Maker–checker bypass attempts** | Blocked self-approvals or bypasses |
| **JML SoD recalc latency** | Time from Mover until access/exceptions update |
| **Expired-but-effective grant count** | Grants still usable post-expiry |
| **SoD recurrence rate** | Conflicts recurring due to bad provisioning or policies |
| **Privilege accumulation count** | Conflicts created by combined old and new access |
| **Unowned exception count** | Exceptions lacking a current owner |
| **Target reconciliation drift count** | Actual vs. approved scope mismatches |
| **Audit evidence completeness** | Completeness across decisions, control runs, and readbacks |

Define denominators, data sources, scopes, timestamps, and verification methods. "0 conflicts" can stem from incomplete inventory rather than strong governance.

### 23.2. High-Priority Alerts

- User self-grants a role and self-approves an admin request.
- Payment created and approved by one identity.
- Dual-approval control disabled while exception stays ACTIVE.
- Independent reviewer misses SLA on high-risk transactions.
- App role broader than exception scope.
- Tokens/JIT sessions remain usable past exception expiry.
- Mover/Leaver user retains conflicting roles.
- An admin alters an SoD rule and immediately grants themselves access.
- A service account can modify source and deploy without gates.
- Audit source stops emitting events or shows integrity mismatches.
- Break-glass used repeatedly for routine needs.
- Conflicted permission holder simultaneously manages evidence/controls.
- Exceptions renew repeatedly without genuine review.

Alerts require severity, owner, SLA, and runbooks. Never assume every conflict is fraud, yet never dismiss risk because "no incident ever happened before."

## 24. Common Mistakes

| Mistake | Why Dangerous | Fix |
|---|---|---|
| Treating MFA as compensation for self-approval | Strong auth does not separate duties | Independent transaction approval |
| Treating logs alone as sufficient | Unreviewed logs stop no harm | Independent reviewers, SLAs, response plans |
| Non-expiring exceptions | Conflicting access persists forever | TTL, revalidation, and auto-revoke |
| Access broader than exception scope | Expands blast radius | Enforce resource/tenant scope |
| Risk owner equals beneficiary | Lacks independence | Dedicated authority and SoD policies |
| Not testing controls in the backend | UI can be bypassed | Test APIs/services/batches |
| Checking only direct roles | Misses nested/direct grants | Effective-permission inventory |
| Removing groups while leaving old tokens | Residual access | Session/token/runtime guards |
| Ignoring Mover/Leaver | Exceptions from old jobs stay live | Fresh lifecycle checks + versioning |
| Control fails yet exception stays active | No real compensation remains | Fail-safe suspend/hold |
| One-click exception renewals | Skips re-assessing risk/alternatives | New approvals and control re-tests |
| Reviewers auditing their own work | Lacks independent detection | Independent owners and protected logs |
| Ignoring multi-tenancy | Tenant A access used in tenant B | Tenant-bound grants/evaluation |
| Conflating request with grant | Marked approved before controls exist | Stage-by-stage evidence |
| Measuring review completion without remediation | Residual access remains | Target readbacks and runtime checks |

## 25. Testing Compensating Controls

### 25.1. Core Test Matrix

| Scenario | Expected Outcome |
|---|---|
| User holds only `payment.create` | Cannot self-approve |
| User holds both roles without exception | Deny per SoD |
| User has valid exception, lacks independent reviewer | Dual-control transaction does not commit |
| User has valid exception and independent approval | Permit if all other guards pass |
| Two accounts of one identity create/approve | Treated as self-approval |
| Payment modified after checker approval | Approval must be re-evaluated by version |
| Reviewer lacks authority | Deny |
| Exception just passed `validUntil` | No longer Permits |
| User leaves (Leaver) before expiry | Revoke/block early |
| Mover removes eligibility | Cannot use old exception |
| Stale SSO token carries conflicting role | Runtime guard denies per policy |
| Control monitoring fails | Fail safe, hold/escalate per risk |
| Payment split into multiple small entries | Check aggregate risk and flag |
| New vendor + anomalous payment | Dual control/alert triggers |
| Scoped to BRANCH-A yet requests BRANCH-B | Deny |
| App-local direct grant bypasses IGA role | Reconciliation detects it |
| Nested group supplies unexpected admin | Effective conflict detected |
| Workload holds both build and deploy | Independent release gate enforces |
| Reviewer self-closes alert on own transaction | Blocked or escalated |
| SCIM connector times out on revoke | Readback, idempotent retry, exception |
| Stale Joiner event arrives post-Leaver | Does not reactivate roles |
| JIT token stays unexpired after exception expiry | Token/session/runtime revokes or denies |
| Exception approved while control test fails | No activation |
| Break-glass used outside emergencies | Alert and deny per policy |
| Audit log drops events | Health monitoring/gap detection |
| Rehire had prior-term exception | Not automatically restored |

### 25.2. Positive and Negative Tests

**Positive tests** confirm workflows still allow legitimate work once approvals, independent controls, and all guards are met.

**Negative tests** must intentionally exercise self-approval, scope mismatches, improper delegated authority, stale tokens, expired exceptions, missing attributes, late events, and control outages. Testing only "admin works" misses SoD defects.

### 25.3. Fault Testing

A safe fault-injection exercise in a test environment:

1. Issue a sample narrow-scope exception.
2. Prove dual approval blocks self-approvals.
3. Simulate an unavailable log sink.
4. Verify defined fail-safe policy behavior.
5. Simulate an unresponsive reviewer missing deadlines.
6. Verify escalation without auto-Keep.
7. Simulate HR Leaver while the role is active.
8. Verify caches/sessions/tokens and real permissions.
9. Simulate connector timeout following revoke.
10. Read back and accurately record `VERIFIED` or `EXCEPTION_OPEN`.

Never execute real financial transactions or alter production logs to run tests.

## 26. Practical Scenario: Small Branch Wants to Keep Create and Approve Access

**Context:** Branch A has only one finance employee, Minh. Due to staffing shortages, Minh must create payment requests and handle urgent approvals. The legacy system has `PaymentCreator` and `PaymentApprover` roles without backend creator-denial checks.

The company proposes a 14-day SoD exception combining dual review from HQ, payment caps, logging, and reconciliation. Meanwhile, the following occur:

```text
Day 01:
  Minh requests both roles for 14 days.
  Branch manager approves business need.
  No risk-owner approval yet, but IAM already assigns groups.

Day 02:
  Engineering enables financial log forwarding.
  No alert configured for same identity creating and approving.

Day 03:
  Minh creates vendor V-019 and payment P-771.
  System lets Minh approve because it checks only role membership.

Day 04:
  HQ reviewer goes on leave; daily reconciliation does not run.
  Exception still shows ACTIVE.

Day 05:
  HR emits Mover: Minh transfers from Finance to Sales,
  effective same day.
  Old SSO token still carries PaymentApprover role.

Day 06:
  IAM removes directory group yet app-local permission
  and old session remain.

Day 07:
  Campaign reports "SoD reviewed = 100%" because manager clicked Keep.

Day 14:
  Exception expires; scheduled revoke hits connector 429 error.
  API still accepts old token on one endpoint.
```

### 26.1. Analysis Questions

1. Why was manager approval of business need insufficient for the exception?
2. Which conflicts exist and what is the worst impact?
3. Should an independent checker cover all payments or only a subset?
4. Which controls must run **before** funds leave the system?
5. Why is enabling logging alone insufficient compensation?
6. Does reviewer leave invalidate the control?
7. Upon Day 05 HR Mover, how should the exception be handled?
8. Why does removing the directory group fail to prove access revocation?
9. Can a Keep decision in recertification override Leaver/Mover decisions?
10. When the connector returns 429, what prevents a residual-access window?
11. If Minh uses two separate personal accounts to create and approve, is that independent?
12. Which evidence is required to close the SoD case safely?

### 26.2. Solution Approach

**Step 1 — Detect and classify risk.** Both `payment.create` and `payment.approve` let Minh transfer funds alone. Creating/editing vendors escalates fraud risk. Assess impact, reversibility, and detection time.

**Step 2 — Prioritize duty separation.** If HQ can approve remotely, that can eliminate transaction-level self-approval. The system must stop Minh from approving his own payments; role-assignment exceptions must never disable transaction guards.

**Step 3 — Complete compensating package.** Where legacy blocks splitting roles, design pre-commit independent gates, transaction limits, independent vendor checks, tamper-resistant audits, alerts, and SLA-backed reviews. Risk owners must approve residual risk and expiry. Never grant conflicting roles before approvals and control tests succeed.

**Step 4 — Real operational monitoring.** An active log sink does not prove someone reads logs. When a reviewer goes on leave, enforce a valid backup reviewer or suspend/risk-hold per policy rather than silently staying ACTIVE.

**Step 5 — Revalidate JML.** Day 05 Mover ends Finance eligibility, so exceptions and roles must revoke at effective time—do not wait until Day 14. Remaining app-local roles and SSO tokens after group removal are residual access requiring cleanup.

**Step 6 — Block stale authorization.** Backends/PDPs must verify current lifecycle and exceptions rather than trusting token signatures alone. Where immediate revocation is unsupported, reduce exposure, document limits, and assign an exception owner.

**Step 7 — Handle 429s.** Use bounded backoff retries, read back actual state, and stop stale callbacks from re-granting. Open an incident if high-risk access stays effective past expiry.

**Step 8 — Evidence and closure.** Log conflict rules, alternatives, risk acceptance, control tests, decisions, target roles, token/session handling, independent reviews, inspected transactions, Mover events, and runtime readbacks. Close only when relevant layers are verified or unhandled gaps are explicitly documented.

### 26.3. True/False Exercises

1. "A compensating control reduces risk when desired SoD cannot be fully enforced."
2. "Someone with strong MFA may self-approve any transaction they created."
3. "An SoD exception should specify owner, scope, expiry, and residual risk acceptance."
4. "A logged event that nobody reviews proves detective controls operate sufficiently."
5. "Maker–checker can be a strong preventive control when enforced pre-commit."
6. "Two accounts belonging to the same identity are definitely two independent individuals."
7. "RBAC role assignments alone may not show resource-level conflicts under DSoD."
8. "A senior role can inherit conflicting permissions."
9. "Nested groups and direct app grants can create conflicts outside IGA inventory."
10. "An ACTIVE exception can override a Leaver lifecycle event."
11. "JIT reduces standing privilege without automatically eliminating SoD."
12. "SCIM User/Group standardizes maker–checker controls across every app."
13. "An unexpired IdP token can hold a role removed after Mover."
14. "Removing an IdP group proves all app-local tokens were revoked."
15. "An independent reviewer needs authority and must not edit their own evidence in ways undermining independence."
16. "Detective compensation after an irreversible transaction may be insufficient."
17. "An exception valid today may need early termination upon Mover."
18. "Rehires may reuse all SoD exceptions from prior employment."
19. "A strongly privileged service principal can become a confused deputy."
20. "Closing a PAM session proves all SSH keys/API tokens outside PAM are gone."
21. "Exception approval and role provisioning are two distinct types of evidence."
22. "Control failures must be monitored and exhibit fail-safe behavior."
23. "Risk acceptance alone replaces deploying concrete controls."
24. "Exception scope and duration must be enforced in the backend, not solely the portal."
25. "Completion can be reported before target readback simply because a connector returned HTTP 2xx."
26. "SoD exceptions require negative tests and operational evidence."

**Answers:** 1 True; 2 False; 3 True; 4 False; 5 True; 6 False; 7 True; 8 True; 9 True; 10 False; 11 True; 12 False; 13 True; 14 False; 15 True; 16 True; 17 True; 18 False; 19 True; 20 False; 21 True; 22 True; 23 False; 24 True; 25 False; 26 True.

## 27. Operating Checklist for an SoD Exception

### Before Allowing

- [ ] Identify exact identity, account, tenant, and entitlements.
- [ ] Compute effective permissions across direct/inherited grants.
- [ ] Define conflicts by action, resource, and business workflow.
- [ ] Consider separating duties or fixing roles first.
- [ ] Document threat scenarios, impact, and residual risk.
- [ ] Record business justification and accountable party.
- [ ] Obtain authorized risk approval, independent where required.
- [ ] Specify concrete controls: preventive, detective, corrective.
- [ ] Verify controls actually operate.
- [ ] Bound actions, resources, tenants, amounts, and duration.
- [ ] Enforce JML event/version guards.
- [ ] Plan audit, review, expiry, and revocation.

### While Active

- [ ] User/account remains ACTIVE per trusted source.
- [ ] Exception is unexpired and neither superseded nor revoked.
- [ ] MFA/PAM/JIT meets required levels.
- [ ] Transaction guards enforce maker–checker and SoD.
- [ ] Control health stays green; log sink loses no events.
- [ ] Independent reviewer processes alerts within SLA.
- [ ] No out-of-exception direct grants appear.
- [ ] Monitor changes to roles, policies, owners, and tenants.

### Upon Termination or Incident

- [ ] Block permission usage at API/PAM when conditions end.
- [ ] Remove roles/groups/entitlements per grant provenance.
- [ ] Handle related tokens/sessions/API keys/credentials.
- [ ] Read back target state and effective authorization.
- [ ] Log exceptions if target verification is incomplete.
- [ ] Retain approval/control/reconciliation evidence.
- [ ] Review root causes and opportunities to eliminate the exception later.

## 28. Principles to Remember

1. **Prioritize genuine SoD enforcement before using compensating controls.** Exceptions are never a license to over-grant access.
2. **Compensating controls must reduce specific risks**, backed by owner, scope, time window, residual-risk acceptance, and operational evidence.
3. **Preventive, detective, and corrective controls should combine**; for irreversible actions, post-review alone can be inadequate.
4. **Maker–checker/dual control must verify identities and transaction versions**, not merely usernames or two clicks.
5. **JIT/PAM and JEA reduce access duration/scope**, yet do not automatically replace transaction SoD.
6. **RBAC, ABAC, nested groups, direct grants, and secondary accounts can all create conflicting rights**; compute effective permissions.
7. **IdP/SSO authenticates, SCIM syncs Users/Groups, IAM/IGA governs grants**, while applications must enforce business rules at runtime.
8. **Joiners must not receive exceptions as birthright; Movers must reassess exceptions; Leavers must block remaining access.**
9. **Service accounts/workloads also need SoD and dedicated owners**, preventing privileged bots from bypassing human controls.
10. **Compensation is trustworthy only while controls stay operational**, with alerts, independent reviewers, SLAs, and fail-safe failure handling.
11. **Approval, control deployment, target grants, and effective authorization are separate layers**, each requiring readback and auditing.
12. **Expiries, token/session revocation, and event versioning are essential to curb residual access**, not group-removal schedules alone.
13. **Reconciling actual vs. desired access exposes expired exceptions, direct grants, and lingering app permissions.**
14. **Never renew blindly or report remediation complete without evidence.** Gaps require owners, deadlines, and remediation.
15. **The ultimate objective is access used by the right principal, action, resource, time, and context**, while limiting opportunities to complete harmful action chains alone.

Properly applying **Compensating Controls** within **Segregation of Duties** lets organizations keep running where staffing limits or legacy gaps prevent full separation, while controlling risk through independent, testable, traceable mechanisms. Paired with HRIS, IAM/IGA, IdP, SSO, SCIM, RBAC/ABAC, PAM, and the **Joiner–Mover–Leaver** lifecycle, enterprises curb privilege accumulation, block policy-violating self-approvals, and catch **residual access** before impacts spread.
