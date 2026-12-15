# Separation of duties: segregating responsibilities in access control and security assurance

## Learning objectives

After this lesson, learners will be able to:

1. Explain **Separation of Duties (SoD)** and why a single person or identity should not execute an entire high-risk chain of actions end-to-end.
2. Distinguish SoD from **least privilege, role-based access control (RBAC), approval workflows, dual control, four-eyes principle, peer review**, and independent oversight.
3. Identify **conflicting privileges (toxic combinations)**, and design **static SoD** and **dynamic SoD** constraints suited to each workflow.
4. Locate SoD across **transaction create–approve–execute flows, privileged access provisioning, production changes, key management, and audit evidence**.
5. Design policies and technical enforcement for SoD in distributed applications, including **actor identity, approved content versioning, concurrency, delegation, and bypass paths**.
6. Combine **preventive, detective, corrective, and compensating** controls with clear accountability and authorized exception handling.
7. Verify **design effectiveness, implementation, and operating effectiveness** using tests, logs, access reviews, audit evidence, and retests; maintain continuous assurance as systems evolve.

In the **SECURITY_SECURITY_ASSURANCE** module, having login accounts, roles, and permissions is insufficient to prove a sensitive transaction or change is controlled. **Security assurance** aims to evaluate evidence showing a system satisfies security objectives, from risk assessment and requirements to security controls, testing, audits, and remediation. SoD is a core design principle limiting **privilege abuse, fraud, undetected errors, and self-concealment**.

## 1. What is separation of duties?

**Separation of duties (SoD)** is the principle of **dividing actions with conflicting interests or unacceptable risk** across different subjects or control mechanisms, preventing one subject from unilaterally completing an entire sensitive action chain without proper checks or approvals.

Example in a refund workflow:

1. An employee **creates a refund request** and enters the recipient.
2. An authorized reviewer **verifies and approves** the request.
3. An authorized system or team **executes** the approved instruction.
4. An appropriate person or team **reconciles** actual outcomes against approved content.

If one person can create a request, approve it, alter the recipient, execute payout, adjust ledgers, and delete logs without other controls, risk rises because **both wrongful execution and concealment lie inside one domain of control**.

SoD does not mean every operation requires two people. Organizations select **duties that genuinely must not be combined** based on assets, risk scenarios, impact, and mandatory requirements. A small application might use independent approval for transactions exceeding approved thresholds, while lower-risk actions run automatically under other criteria.

### 1.1. What objectives does SoD protect?

| Objective | Risk without segregation | Example |
|---|---|---|
| **Transaction integrity** | One individual unilaterally decides and executes a wrong transaction | Creating and approving a refund to one’s own account |
| **Proper authority** | Provisioner self-grants privileges to perform sensitive actions | IAM admin self-assigning payment approval roles |
| **Accountability** | Same subject can alter data and erase audit trails | Operator modifies transactions then deletes audit logs |
| **Software integrity** | Author approves and deploys changes without review | Developer modifies authz policy and self-releases |
| **Audit credibility** | Audited subject self-certifies compliance | Access provisioner closes their own access review |
| **Error reduction** | Missing critical check before irreversible impact | Mistyping a large amount and self-confirming |

What is protected are **business objectives and workflows**, not merely a list of roles. A system with distinct roles on paper can still violate SoD if one person holds conflicting roles simultaneously or can act via APIs, batch jobs, or alternate admin paths.

### 1.2. Distinguishing SoD from related concepts

| Concept | Core question | How does it differ from SoD? |
|---|---|---|
| **Authentication** | Who is the subject? | Valid identity does not state whether the subject may perform both steps |
| **Authorization** | Which action on which resource may the subject perform? | SoD adds constraints **across actions or subjects spanning multiple steps** |
| **Least privilege** | Does the subject hold only minimum needed rights? | Two individually justified permissions can still form a **toxic combination** |
| **RBAC** | Which role receives which permissions? | RBAC is an implementation mechanism; SoD constrains roles, permissions, or transactions |
| **ABAC/PBAC** | Which attributes/policies decide access? | Helps express SoD by actor, resource, state, and context |
| **Four-eyes principle** | Does a second person review or approve? | One way to implement certain SoD rules; does not replace constraints on other paths |
| **Dual control** | Must two subjects participate concurrently to complete an op? | Often stronger than a typical review step, depending on workflow |
| **Independent review** | Is the checker sufficiently independent of the performer? | Can be a post-event detective control, not necessarily preventive |
| **Defense in depth** | Are multiple protective layers present if one fails? | SoD is one element within a layered architecture |

**Key example:** User A holds `CREATE_REFUND` and `APPROVE_REFUND` in the role catalog. Even though each permission is needed for different duties, if one person **uses both on the same request**, SoD policy determines whether it must be denied.

## 2. Finding conflicting duties from risk scenarios

Never build a role-conflict table solely because role names “sound dangerous.” Start from **an action sequence that can cause harm** and ask: “Which subject could complete the whole sequence without hitting an independent checkpoint?”

### 2.1. Business chain analysis

Example refund flow:

```mermaid
flowchart LR
    A["Create request<br/>and input data"] --> B["Verify criteria<br/>and approve"]
    B --> C["Execute per<br/>approved snapshot"]
    C --> D["Reconcile outcomes<br/>with payment partner"]
    D --> E["Store evidence,<br/>handle discrepancies"]
```

Points to segregate may include:

- The **requester** must not self-approve **that exact instruction**.
- Anyone **altering beneficiary details** post-approval must not carry over old approval to the new content.
- The **payout operator** must not unilaterally delete or alter all payout evidence.
- The **reconciliation determiner** should not unilaterally alter all source data and declare reconciliation clean without checks.

The first segregation is a **per-transaction** constraint; segregating audit-log management roles may need **system-wide** enforcement. This is why one type of SoD cannot solve everything.

### 2.2. Toxic combinations

A **toxic combination** is a set of permissions, roles, or capabilities whose combination within one control domain produces an unacceptable risk scenario.

| Combination to examine | Risk scenario | Constraint or mitigation to assess |
|---|---|---|
| Create vendor + change bank account + approve payment | Divert funds to a fake account | Segregate master-data edits/approvals, verify changes, reconcile |
| Create refund request + approve same request | Self-issue invalid refund | Dynamic SoD by refund ID, independent approver |
| Edit payroll + approve payroll run | Self-modify salary payouts | Maker–checker, approve locked dataset snapshot |
| Create admin account + approve admin access | Self-escalate privileges | Independent approver, logging, and access reviews |
| Edit security code + bypass review + deploy to prod | Push unreviewed changes into production | Protected branches, review rules, release approvals, deploy identity |
| Execute transaction + modify or delete all related logs | Conceal impact | Segregate log permissions from business duties |
| Use encryption keys + edit KMS policy + delete key-use logs | Access data and hide key usage | Independent key governance, protected audit logs, policy reviews |
| Self-assess a control + self-approve exceptions on it | No independent challenge | Separate assessors from risk acceptors |

Not every combination is **absolutely prohibited**. Organizations must define **objects, impact thresholds, permission scopes, work models, durations, and authorities**, then record appropriate constraints or compensating measures. Never claim an illustrative rule is a universal legal mandate.

### 2.3. Designing a conflict matrix

A simple matrix for a refund system:

| Permission/duty | Create instruction | Approve instruction | Execute | Administer audit logs |
|---|---|---|---|---|
| **Create instruction** | — | **No self-approval on same instruction** | Per risk model | Should not hold log delete/edit rights |
| **Approve instruction** | No approving own created instruction | — | Per workflow and threshold | Should not hold log delete/edit rights |
| **Execute** | Per risk model | Per workflow | — | Should not self-delete execution evidence |
| **Administer audit logs** | Segregated per policy | Segregated per policy | Segregated per policy | — |

This matrix **does not replace per-transaction rules**. “No self-approval on the same instruction” does not mean someone with both roles cannot create one instruction for another to approve, or approve an instruction created by someone else. Rules depend on **static vs. dynamic SoD models**.

## 3. Static SoD and Dynamic SoD

### 3.1. Static Separation of Duties (SSoD)

**Static SoD** applies at **role assignment or privilege granting** time: one subject cannot simultaneously hold defined conflicting roles/privileges within the same scope.

Policy example: production access administrators cannot simultaneously hold **authority to approve exceptions for the exact permissions they grant**.

**Advantages:**

- Verifiable from role catalogs, IAM grants, and identity inventories.
- Rejects conflicts at provisioning time, reducing reliance on per-transaction workflows.
- Useful for broad-impact rights like KMS administration and log deletion.

**Limitations:**

- Can be overly rigid when one person needs both roles for **different transactions**.
- Must aggregate rights across systems/groups, including inherited rights and service accounts.
- Fails if one person uses multiple identities or gains rights outside audited role assignments.

### 3.2. Dynamic Separation of Duties (DSoD)

**Dynamic SoD** applies at **action execution** time: a subject may hold multiple roles, yet cannot perform **conflicting actions on the same transaction, object, or session**, per policy.

Example:

> A user authorized to create and approve refunds may create request A and approve request B created by someone else, yet **cannot approve request A created by themselves**.

Conditions are verified using **creator identity, approver identity, refund ID, and content version**, not just role lists.

**Advantages:** Flexible for small organizations or dynamic staffing; enforces exact checks on protected transactions.

**Limitations:** Must enforce **on trusted server/business paths** and preserve authorship data across steps; flawed checks are easily bypassed via batch jobs, v1 APIs, or admin tools.

### 3.3. Segregation by time and specific task

Some organizations enforce session or timeframe controls—such as disallowing activation of two conflicting roles within **the same session**, or requiring independent approval for critical changes within a period.

However, **separating sessions does not necessarily separate humans**. If an employee can log out and log back in with another account to approve an instruction they just created, the model must resolve **the same natural person or domain of accountability**, rather than merely comparing session IDs.

### 3.4. Choosing the right model by scenario

| Context | Often suitable model to consider | Reason |
|---|---|---|
| Log edit/delete rights and sensitive business rights | System- or admin-scoped Static SoD | One person could conceal multiple actions |
| Maker–checker for refunds | Transaction- and version-based Dynamic SoD | Prevents self-approval while keeping roles flexible |
| Privileged access provisioning | Static or dynamic plus independent approval | Prevents self-granting/self-approving during admin ops |
| Release review and approval | Bind change author against reviewer/approver | Avoids self-review/self-approval when required |
| Emergency accounts (*break-glass*) | Temporary access with independent checks and post-review | Must not silently bypass all controls |
| Very small teams lacking headcount | Risk-assessed compensating controls | Ideal segregation may be unfeasible yet risk must be governed |

## 4. SoD is more than two people clicking two buttons

Maker–checker fails if the second person **does not inspect the actual content**, or can be controlled by the first account.

### 4.1. Four requirements for a meaningful approval

1. **Identity and authority:** Approver is authenticated and authorized to approve **the exact transaction type, scope, value, and timing**.
2. **Independence per policy:** Approver is not prohibited from approving (e.g., creator of the same transaction, beneficiary, or self-granting admin).
3. **Approved content:** Approver sees and accepts **the exact data to be executed**, not merely a generic request ID.
4. **Evidence and immutability:** Actor, object, version, timestamp, and decision are traceable; material edits must invalidate prior approval or require re-approval.

Storing only `status = APPROVED` and then allowing `beneficiaryAccount` edits without invalidating approval may look compliant on paper yet **no longer protects the executed instruction**.

### 4.2. Approval invariants

A rule can be stated as:

```text
For transaction T and data version V:
  maker(T, V) != checker(T, V)
  checker(T, V) holds APPROVE permission for T at approval time
  approvedVersion(T) == executedVersion(T)
  approved sensitive content == content used for execution
```

This is an **illustrative pattern**, not a formula applied verbatim everywhere. In practice, define **maker identity**, which edits bump versions, valid delegations, approval expiry, and **emergency conditions**.

### 4.3. Weakness of UI-only checks

Hiding the “Approve” button when the user created the request **is insufficient**. Privileged users can call APIs directly, use mobile clients, legacy endpoints, background jobs, or admin tools. SoD rules must be enforced at **trusted server-side decision points**, and all side-effect-producing paths must share the same invariants.

## 5. Architecture and execution flow for SoD

Example refund system:

```mermaid
flowchart LR
    U["Maker / requester"] --> A["Refund API"]
    V["Checker / approver"] --> A
    A --> P["Policy enforcement<br/>authorization + SoD"]
    P --> D[("Refund database<br/>versioned approvals")]
    D --> Q["Outbox / queue"]
    Q --> W["Payment worker"]
    W --> X["Payout partner"]
    A --> L[("Audit store")]
    W --> L
    X --> R["Reconciliation"]
    R --> L
```

Checks belong at multiple **effect-producing points**:

| Point | What to protect | Verification criteria |
|---|---|---|
| **Create/submit** | Record accurate creator, data, and version | Server identifies actor; never blindly accept from request body |
| **Approve** | Approver has authority and independence | Checker differs from maker per policy; approval binds to snapshot |
| **Update after approval** | Content does not bypass approval | Sensitive edits invalidate approval or reject update |
| **Execute** | Execute only approved version | Worker reconciles state/version and idempotency |
| **Review/audit** | Cannot self-edit or erase all trails | Segregated log permissions, source and correlation IDs |
| **Reconcile** | Detect post-execution discrepancies | Compare actual results to approved snapshot, assigned owner |

Effective SoD typically combines **preventive controls at approval/execution** with **detection of privilege overrides, self-approvals, or post-approval edits**.

### 5.1. Preserving identity across systems

Questions to answer:

- One person holds multiple user IDs, emails, or admin accounts: how are they mapped to **the same subject** when SoD requires human separation?
- Service accounts executing on behalf of someone: how are **delegated actor, service identity, and approval source** recorded?
- Group approvers: is the **actual approver** logged, or only the group name?
- Do shared accounts make it impossible to prove **who acted**?
- Are permissions inherited across groups, IAM roles, or tenants omitted when computing toxic combinations?
- Post-change or revocation, are active tokens/sessions still allowed to approve under policy?

**Principle:** SoD decisions must rely on a **trusted, authenticated, traceable identifier**, never client-supplied actor fields. Where services execute automatically, decision owners must still be recorded with segregation at appropriate stages.

### 5.2. Avoiding race conditions and TOCTOU

SoD can break when checks and updates are non-atomic:

1. Two approval/edit requests arrive nearly simultaneously.
2. Server reads instruction state as approved or unmodified.
3. Mid-flight, another account changes the recipient or state.
4. Worker executes the new data under the old approval decision.

**TOCTOU (time-of-check to time-of-use)** is the gap between check time and use time. Designs need **optimistic locking on versions, transactions/CAS, immutable approval snapshots, idempotency keys, and worker re-verification**.

Even with API SoD, if a batch job can write directly to the database and set `APPROVED`, define **data-layer or operational controls** so that path cannot bypass the workflow.

### 5.3. Server-side handling pattern

The Java snippet below illustrates **policy logic only**, not a complete production implementation:

```java
record ApprovalRequest(
    String refundId,
    long expectedVersion,
    String approverId
) {}

void approveRefund(ApprovalRequest request, AuthenticatedPrincipal principal) {
    // Use identity supplied by auth layer; do not trust approverId from body.
    String actorId = principal.canonicalActorId();
    Refund refund = refundRepository.loadForUpdate(request.refundId());

    if (!authorization.canApprove(principal, refund)) {
        throw new AccessDeniedException("Not authorized");
    }
    if (refund.makerActorId().equals(actorId)) {
        throw new AccessDeniedException("Self-approval is forbidden");
    }
    if (refund.version() != request.expectedVersion()) {
        throw new ConflictException("Refund changed; review current version");
    }
    if (!refund.status().equals("PENDING_APPROVAL")) {
        throw new ConflictException("Invalid approval state");
    }

    // Update approval + snapshot within an appropriate transaction.
    refund.approve(actorId, refund.version(), refund.approvalRelevantDigest());
    refundRepository.saveWithVersionCheck(refund);
    audit.recordApprovalDecision(principal, refund);
}
```

**Additions needed for real implementation:**

- `canonicalActorId` must reflect rules separating **natural persons/control domains**, avoiding circumvention via alternate accounts of one person.
- `canApprove` must check **scope, tenant, amount limits, active privileges, and privilege conflicts**—not merely role names.
- Transaction locks or version checks must hold across the database and parallel write paths.
- Audit and state transitions must stay **consistent on failure**; consider outbox/transaction patterns.
- Workers must not trust `APPROVED` without checking **version/digest and payload to execute**, per design.
- Store and log sensitive data minimally; never log tokens or full bank details for auditing.
- Sample code does not solve **collusion**, impersonation, privileged bypasses, or legacy environments; these require dedicated controls.

### 5.4. Audit trails to capture

A proper approval event may record:

| Field | Purpose |
|---|---|
| `eventId` and `correlationId` | Trace from request to execution and reconciliation |
| `transactionId` / `version` | Identify exact transaction and evaluated version |
| `makerActorId` / `checkerActorId` | Prove two duties were segregated per policy |
| `rolesOrDecisionReference` | Basis of authority for re-verification |
| `approvalRelevantDigest` | Bind decision to approved data per design |
| `decision`, `occurredAt`, `outcome` | Who decided, when, and result |
| `policyVersion` and `serviceVersion` | Know which policy/deployment was active |
| `auditSource` / integrity metadata | Support evidence reliability assessment |

Avoid dumping full personal/sensitive contents into logs. **Protect source reliability**, read/edit/delete permissions, and reconcilability against managed primary records.

## 6. Building a verifiable SoD policy

An SoD policy does more than list prohibited role pairs. It should contain **ID, risk scenario, scope, rules, owners, verification methods, and exception paths**.

### 6.1. Structured policy template

The YAML below is a **teaching example**, not a standard format for a specific IAM engine or GRC tool:

```yaml
policy:
  id: SOD-REFUND-001
  title: Separation of duties for refund execution
  version: "1.0"
  environment: production
  policyOwnerRole: Security Governance Lead
  systemOwnerRole: Refund Service Owner
  riskOwnerRole: Payments Business Risk Owner
  reviewTriggers:
    - Change to approval or payment workflow
    - Change to role catalog or delegated approvals
    - Privileged access incident or audit finding

scope:
  systems:
    - refund-api
    - refund-database
    - payment-worker
    - manual-payout-process
  identityTypes:
    - workforce
    - service-account
    - privileged-admin
  assets:
    - approved-refund-instruction
    - payment-execution-authority
    - refund-audit-evidence

constraints:
  - id: SOD-REFUND-TRANSACTION-01
    type: dynamic
    rule: Maker cannot approve the same refund version
    matchOn:
      - canonical-human-identity
      - refund-id
      - approval-relevant-version
    enforcementPoints:
      - refund-approval-api
      - manual-approval-workflow
    expectedResponse: deny-and-audit

  - id: SOD-REFUND-CHANGE-02
    type: dynamic
    rule: Approval is invalidated after critical payment fields change
    protectedFields:
      - beneficiary
      - amount
      - currency
    enforcementPoints:
      - refund-update
      - payment-execution-worker
    expectedResponse: require-new-approval

  - id: SOD-REFUND-LOG-03
    type: static
    rule: Payout executors cannot unilaterally erase audit evidence
    conflictingCapabilities:
      - execute-payout
      - delete-protected-audit-records
    expectedResponse: block-conflicting-grant

verification:
  requiredTests:
    - SOD-SAME-ACTOR-REJECTED
    - SOD-DIFFERENT-ACTOR-AUTHORIZED
    - SOD-UPDATED-REFUND-REAPPROVAL
    - SOD-WORKER-STALE-APPROVAL-REJECTED
    - SOD-CROSS-IDENTITY-CONFLICT
    - SOD-AUDIT-ACCESS-SEGREGATION
  evidenceReferences:
    - TEST-SOD-REFUND-2026-11
    - ACCESS-REVIEW-REFUND-04

exceptionHandling:
  approvalRole: Authorized Risk Acceptance Authority
  requiredFields:
    - risk-scenario
    - scope
    - compensating-controls
    - expiry
    - remediation-owner
    - retest-plan
```

The `verification.requiredTests` and `evidenceReferences` values are **placeholders requiring real execution**. They do not prove any test or control has actually run.

### 6.2. From policy to control

| Clause | Control | Required evidence |
|---|---|---|
| Maker cannot approve own transaction | Server-side SoD authorization by transaction ID | Negative self-approval tests, rule/version, decision logs |
| Cannot approve altered data | Approval snapshot/version; execution re-verification | Post-approval field edit tests, optimistic locking, worker integration tests |
| Cannot grant conflicting rights simultaneously | IAM provisioning rules and access reviews | Conflicting-grant tests, IAM policies, entitlement snapshots |
| Log-edit rights separated from business ops | IAM/log store policies, admin action audits | Negative access tests, access reviews, retention config |
| Emergencies do not bypass unchecked | Break-glass workflow, bounded rights, monitoring, post-review | Activation records, approvals, event logs, closure reviews |
| SoD policy changes must be verified | Change approvals, policy-as-code, regression tests | PR/reviews, build digests, deployment IDs, and test results |

## 7. Preventive, detective, and corrective controls

SoD should sit within a **multi-layered control architecture**, not rely solely on quarterly access reviews.

| Control type | Example in SoD | Practical meaning |
|---|---|---|
| **Preventive** | Block conflicting role assignment; deny self-approval at API | Stop bad paths before actions take effect |
| **Detective** | Detect same canonical actor creating & approving; role conflicts; anomalous break-glass | Identify deviations, bypasses, or unblocked weaknesses |
| **Corrective** | Revoke conflicting roles, void bad approvals, fix transactions | Remediate state and contain impact |
| **Recovery** | Restore corrupted data per runbook and reconciliation | Restore capability and correctness per objectives |
| **Compensating** | External independent approval, enhanced reconciliation for a limited time | Reduce risk when ideal segregation is temporarily infeasible |

**Do not equate:** an alert stating “self-approval detected” fired after money moved does not prevent that payout. It may shorten detection time and stop subsequent payouts, yet effectiveness must be assessed against **specific risk milestones**.

### 7.1. Designing a detective use case for SoD

A detective control requirement may state:

> If the system observes the same canonical actor both creating and approving a transaction beyond permitted scope, it must emit an event containing transaction ID, policy version, and involved actors, routed to the owner within approved thresholds; audit-stream loss must trigger a separate alert.

**Sources:** approval logs, transaction states, IAM role grants, delegated identities, reconciliation, and manual paths.

**Limitations:** if the same individual creates via account A and approves via account B without cross-log identity mapping, detectors will miss it. If the same actor can delete logs, evidence protection controls are needed.

**Response:** triage test/legitimate scenarios, assess transaction state, temporarily restrict privileges or instruction flows per policy, log finding, remediate, and retest.

### 7.2. Access reviews for toxic combinations

An access review cycle must:

1. Gather a **complete account set** across IAM, apps, DB, cloud, CI/CD, vendors, service accounts, and break-glass rights in scope.
2. Aggregate **direct and inherited privileges** by canonical identity or accountability domain.
3. Check against the current conflict matrix, examining **scope and validity** of roles/permissions, not just names.
4. Verify active **exception decisions** match exact persons, systems, purposes, and conditions.
5. Assign remediation for invalid access; verify **post-revocation live state**.
6. Preserve source evidence, snapshot dates, decisions, authorities, changes, and open gaps.

Using only employee lists while omitting service accounts, automation, and vendors renders SoD coverage conclusions **incomplete**.

## 8. SoD in CI/CD, system administration, and data

### 8.1. Development → review → deploy

Risk scenario: a developer modifies authorization controls, skips tests, self-approves, and ships untested artifacts to production.

Example measures:

- Protected branches, review rules, and restricted bypass rights.
- Distinguish **change author**, **reviewer**, and **release approver/process**.
- Pipelines deploy only **artifacts bound to valid commits, builds, and approvals**.
- Govern permissions to edit CI/CD configs, runners, secrets, release gates, and artifact registries.
- Dedicated emergency/hotfix workflows with audit trails, limited scope, and mandatory risk-based post-reviews.

**Blind spot:** two source-control accounts do not guarantee two independent humans if one person controls both. A reviewer may approve code while manual release paths or re-registered keys allow bypass. Verify SoD **along production effect paths**, not solely on PRs.

### 8.2. IAM and KMS administration

Consider separating:

- Access requester and access approver.
- Access provisioner and independent provisioning reviewer.
- Decryption capability user and key policy administrator.
- Key user and key-usage log editor/deleter.
- Role catalog editor and high-impact change approver.

When absolute segregation is impossible, analyze **blast radius**, use temporary rights (*just-in-time*), time bounds, independent approval, monitoring, and post-use reviews.

### 8.3. Data and audit evidence

Business data edit rights combined with **audit evidence edit/delete** rights is a key combination to examine. To establish independent provability:

1. Store audit events in a repository with management rights appropriately separated from business operators.
2. Control administrative rights for retention, configuration, and deletion; audit those operations.
3. Preserve correlation IDs, actor IDs, policy versions, and reconciliation metadata.
4. Restrict read access to logs holding customer data; minimize and mask data.
5. Test detection of log-stream loss or unauthorized policy edits.

Segregating privileges **without verifying whether logged data is accurate and complete** remains insufficient. A system may lock down logs well yet miss edits coming from legacy APIs or batch jobs.

## 9. Exceptions, small organizations, and emergencies

### 9.1. When all duties cannot be separated

A small team may have only one person qualified to operate a legacy service. If an organization chooses not to enforce ideal SoD, it must **document the gap**, assess risk, and evaluate compensating controls—never label it “PASS.”

Risk-dependent options:

- Allow one person to perform parts of the task **within approved monetary, data, or scope caps**.
- Separate **approval decisions** to management or non-operating business teams.
- Establish **post-event independent reviews** and reconciliation from independent sources.
- Use **JIT access** with time limits, logging, and automatic revocation.
- Increase monitoring whenever emergency privileges are active.
- Set deadlines to upgrade processes or tooling for stronger SoD.

**Note:** compensating controls can reduce some risk yet do not automatically equal preventive SoD. Assess **residual risk** per organizational methodology.

### 9.2. Break-glass and incidents

During emergencies, one person may need broad privileges to restore service or prevent losses. Quality break-glass mechanisms require:

| Factor | Verification question |
|---|---|
| **Activation conditions** | When does an incident qualify? Who declares and logs it? |
| **Authentication and scope** | Who uses it, with identity proof and bounded scope? |
| **Duration** | Do privileges auto-expire or get revoked per procedure? |
| **Logging and alerts** | Are audits complete, reliably stored, and alerting accountable owners? |
| **Approval/post-review** | Pre-approval where feasible or independent post-use review per policy? |
| **Risk and remediation** | Did the event alter data/control states requiring reconciliation/retesting? |

If emergency workflows **skip prior approval**, justification, scope, and post-reviews must be enforced; never design “emergencies” into convenient permanent SoD bypasses.

### 9.3. Exception records

An SoD exception should document:

1. Rule/Control ID and **conflicting privilege combination or task chain** that cannot be separated.
2. Systems, assets, environments, objects, and duration covered.
3. Risk scenario, likelihood/impact, uncertainties, and **residual risk**.
4. Compensating controls, effectiveness measurements, and accountable owners.
5. **Authorized approver**, approval timestamp, and expiration date.
6. Remediation plan and action owner; exit criteria for the exception.
7. Reassessment triggers: incidents, permission changes, vendor shifts, higher transaction limits, or failing compensating controls.

An internal exception **cannot waive mandatory statutory or contractual obligations** unless the organization holds waiver authority.

## 10. Testing separation of duties

Separation of duties needs **clear test criteria** at both privilege configuration and **business behavior** levels.

### 10.1. Verification layers

| Layer | What to verify | Example evidence |
|---|---|---|
| **Design effectiveness** | Risk scenarios and toxic combinations mapped to proper rules | Threat models, role-conflict matrices, approval-state designs |
| **Implementation** | Rules truly exist across IAM/APIs/workers and critical paths | Policies/configs, code reviews, deployment IDs |
| **Operating effectiveness** | Conflicts blocked or detected/handled per criteria over the assessment period | Negative/positive tests, access reviews, approval/audit events, incidents/tickets |
| **Coverage** | Covers new/legacy APIs, batches, admin, service accounts, tenants, and required environments? | DFDs, endpoint inventories, source-of-truth entitlements, test scopes |
| **Evidence integrity** | Trails cannot be unilaterally altered/erased by the same subject undetected | Log access reviews, retention configs, permission-change tests, audit events |

**Never treat “self-approval returns 403” on one endpoint as system-wide SoD proof.** Background workers, batch imports, admin tools, or legacy approval APIs may remain open.

### 10.2. Gherkin test suite

```gherkin
Feature: Separation of duties for refund approval and execution

  Scenario: Maker cannot approve their own refund
    Given refund R100 was created by canonical actor A
    And R100 is pending approval
    And actor A has permission to request approvals
    When actor A attempts to approve R100
    Then the approval must be denied
    And R100 must remain unapproved
    And the denial must be auditable

  Scenario: Authorized independent checker approves unchanged refund
    Given refund R200 was created by canonical actor A
    And its version 3 contains approved-candidate payment details
    And actor B is an authorized independent approver for R200
    When actor B approves version 3
    Then approval must bind to version 3 and its payment details
    And approval evidence must identify actor B

  Scenario: A changed payment destination invalidates old approval
    Given refund R300 version 4 was approved by authorized actor B
    When a permitted update changes its beneficiary in version 5
    And the payment worker attempts execution using version 4 approval
    Then the worker must not execute the modified payment
    And reapproval of version 5 must be required

  Scenario: Separate accounts controlled by one person cannot self-approve
    Given account A1 and account A2 belong to the same canonical actor A
    And refund R400 was created using A1
    When A2 attempts approval under an applicable human-level SoD rule
    Then self-approval must be denied

  Scenario: Conflicting roles cannot be granted together
    Given account P1 already has a production payout execution capability
    When a request tries to grant P1 unreviewed audit-log deletion capability
    Then the grant must be denied or routed through the approved exception process
    And an audit record must identify the attempted conflict

  Scenario: Legitimate independent approval does not produce false alert
    Given refund R500 was created by actor A
    And a different authorized actor B approves the current version
    When R500 is executed according to the approved content
    Then no self-approval violation should be reported
```

Scenarios can run via integration/security tests using **synthetic data and test roles**. Never conduct unauthorized live-money tests in production. When testing in simulated environments, assurance conclusions must note **differences from production deployments**.

### 10.3. Matrix for less obvious test cases

| Case | Expected outcome per requirement | Why test? |
|---|---|---|
| Maker and checker share **same canonical actor** across two accounts | Blocked when policy applies to natural persons | Prevents secondary-account bypass |
| Maker differs from checker yet checker **lacks tenant/amount authority** | Blocked | SoD does not replace authorization |
| Approver **previously** held rights that were revoked | Enforce current permission/session state | Avoids relying on stale rights |
| Post-approval recipient edit via legacy API | Void approval/deny | Checks legacy path coverage |
| Concurrent approve and update requests | Never execute unapproved modified version | Tests race conditions |
| Worker receives duplicate message | Creates no extra payout effect | SoD does not replace idempotency |
| Approver edits own event logs | Edit/delete restricted or detected | Reduces concealment capability |
| User permissions stem from multiple IAM groups | Detect conflict after permission aggregation | Prevents missing inherited rights |
| Break-glass used outside criteria/expiry | Alerted, bounded, and post-reviewed per rules | Controls exception paths |
| Batch/manual paths bypassing approval API | Equivalent control or clear finding | Protects true system scope |

### 10.4. Verifying post-action state

Denied API calls must be verified to create **no state changes or side effects**: instruction does not become `APPROVED`, workers receive no payout task, outbox emits no execution event, and no partner transaction occurs.

Similarly, a `Revoke access completed` ticket must be verified against **actual IAM/policy state**, including inherited rights, active tokens per model, alternate access paths, and audit evidence.

## 11. Assurance evidence and audit

### 11.1. Traceability chain

```mermaid
flowchart TD
    O["Objective: only authorized<br/>transactions execute"] --> R["Risk scenario:<br/>self-create and self-approve"]
    R --> P["SoD policy / control ID<br/>and owner"]
    P --> I["Role/policy constraints,<br/>API and approval workflow"]
    I --> T["Test static/dynamic SoD,<br/>concurrency and bypass"]
    T --> E["Test reports, audit events,<br/>IAM/config and deploy records"]
    E --> D{"Sufficient evidence<br/>within scope?"}
    D -- "No" --> F["Finding / exception /<br/>remediation + retest"]
    F --> I
    D -- "Yes" --> A["Scoped assurance<br/>conclusion"]
    A --> M["Monitor privilege, workflow,<br/>and risk changes"]
    M --> R
```

### 11.2. Evidence per assertion

| Assertion | Design evidence | Implementation/operating evidence |
|---|---|---|
| Role conflicts properly defined | Role-conflict matrix, risk mapping, policy approvals | IAM rules/configs, dual-grant attempt test results |
| Transaction self-approval prevented | State machine, dynamic SoD specification | Negative tests, API/worker versions, approval events |
| Independent approver holds right authority | Role policies, delegation procedures | IAM entitlements, approval records, access reviews |
| Edits invalidate prior approval | Version/snapshot invariants, transaction design | Post-approval edit tests, DB states, worker integration |
| All execution paths are in scope | DFDs, endpoint/job/vendor inventories | API/batch/manual coverage tests, release/config records |
| Bypasses are detectable | Detection use cases and event schemas | Rule versions, synthetic alerts, triage tickets, health tests |
| Evidence protected from unauthorized erasure/edits | Logging policies, segregated log administration | Negative log access tests, IAM policies, retention evidence |
| Exceptions are governed | Risk acceptance rules, exception templates | Authorized decisions, expiry, reviews, and retests |

### 11.3. Claim–Argument–Evidence

Example scoped conclusion:

> **Claim:** In the production Refund API and Payment Worker of the specified release, creators cannot self-approve the same refund instruction and approvals become invalid after changes to sensitive payout fields.
>
> **Argument:** Identities are canonicalized from the auth layer; policy checks run on approval paths; approvals bind to data/versions; workers re-verify prior to payout; logs are permission-protected.
>
> **Evidence:** Approved policy and role matrix, code/config reviews, negative tests for self-approval and post-approval edits, concurrency/batch tests, audit events, deployment IDs, access reviews, and retest results.
>
> **Limitations:** If manual payouts or legacy batches remain untested, do not conclude SoD protects the entire system; track findings or alternate controls separately.

**“Duties segregated” claims must bind to scope**, not merely a tick on an entitlement sheet. Approval by “two different user IDs” is insufficient if one human controls both or executed data diverged from approved data.

### 11.4. Storing and protecting evidence

An evidence package should include:

- Risk/control/requirement IDs and active SoD policies.
- Systems, environments, releases, policy versions, and inspection periods.
- Role/permission inventories and **population completeness checks**.
- Test inputs, expected/actuals, negative/positive outcomes, bypass tests, and retry/concurrency results.
- Approval records linking maker, checker, object, version, decision, and time.
- Privilege-change logs, exceptions, access reviews, and remediation/retest tickets.
- Performers/assessors, scopes, reliability, and **untested portions**.

Never place real bank details, secrets, access tokens, or unnecessary personal data in reports; use test data and access-controlled references.

## 12. SoD roles and governance

### 12.1. Division of responsibilities

| Role | Responsibilities |
|---|---|
| **Business/process owner** | Identifies conflicting duties, transaction thresholds, and failure impacts |
| **System owner** | Identifies all applicable system paths, dependencies, and control states |
| **IAM/control owner** | Designs/operates privilege constraints, provisioning, conflict checks, and evidence |
| **Application/engineering owner** | Implements dynamic SoD, state/version checks, and regression tests |
| **Data owner** | Defines sensitive data, access rules, and copy handling |
| **Risk owner** | Manages related risks, selects treatments, escalates to authority when needed |
| **Security assurance / QA** | Verifies design, implementation, effectiveness, and evidence limits |
| **Internal audit** | Performs independent assessments within assigned scope |
| **Risk acceptance authority** | Approves exceptions and residual risks within delegated limits |
| **Action owner** | Remediates a specific deficiency and supplies results for retesting |

Risk owners do not automatically hold authority **to accept all risks**, and control owners should not routinely **self-assess and self-approve exceptions** for their own gaps.

### 12.2. Illustrative RACI

RACI: **R** = Responsible (executes); **A** = Accountable (final accountability); **C** = Consulted; **I** = Informed.

| Activity | Business/process owner | System owner | Control/engineering owner | Risk owner | Assurance |
|---|---|---|---|---|---|
| Identify conflicting duties | **A/R** | C | C | C | C |
| Design SoD policies and enforcement points | C | **A** | **R** | C | C |
| Implement/review permissions and workflows | I | **A** | **R** | I | C |
| Run system tests/evidence collection | C | **A** | **R** | I | C |
| Assess risk of unmet SoD | C | C | C | **A/R** | C |
| Independently evaluate effectiveness | I | C | C | I | **A/R** |

Matrix is illustrative only. Exception acceptances **exceeding the risk owner’s authority** must escalate to authorized leadership rather than collapsing into one role for convenience.

## 13. Comprehensive scenario: two accounts yet still self-approval

An e-commerce company operates a refund system. Policy states “creator and approver must be different.” The app stores `createdByUserId` and `approvedByUserId`; rules check only **two distinct user ID strings**.

During an assessment, assurance uncovers:

1. One employee uses a regular account to create an instruction and a second personal admin account to approve **the same instruction**.
2. On screen, the approver sees an amount and recipient, yet the worker executes **latest** database content after edits.
3. A batch job bypasses the approval API and sets `APPROVED` directly in the DB via a legacy ops path.
4. Audit logs forward to a central store, yet payout operators also hold permissions to delete app logs prior to forwarding.
5. Access review reports cover only **employees**, omitting service accounts and local DB accounts of batch jobs.

Dashboards still report “0 self-approval violations” because the two user IDs differed—showing **metrics failed to measure the actual risk scenario**.

### 13.1. Classifying flaws by layer

| Gap | Flaw type | Consequence |
|---|---|---|
| Same person using two accounts | Identity mapping / dynamic SoD | User-ID rule fails to enforce human segregation |
| Data editable post-approval | Approval binding / data integrity | Approver does not certify final executed payload |
| Batch writing directly to DB | Enforcement coverage / bypass | API SoD workflow misses alternate paths |
| Operator can delete logs | Audit evidence segregation | Evidence of sensitive actions may be lost |
| Service/DB accounts omitted | Population completeness | Cannot conclude static SoD is managed across full scope |

### 13.2. Redesigning controls

**Authentication and identity:** Resolve accounts to canonical actors when policy requires two independent **humans**. Never rely on self-reported user info or display names.

**Dynamic SoD:** Compare maker–checker on the exact transaction/version and approval-time authority. Support approved delegations with explicit scope and trails; never allow delegation to turn into accidental self-approval.

**Transaction immutability:** Approve a snapshot or digest of amount, recipient, and relevant data; meaningful edits force re-approval. Workers validate the approved snapshot prior to payout and handle retries safely.

**Static SoD:** Control combinations of log-admin and transaction rights; review combined IAM, local DB, service, and vendor accounts.

**Detective controls:** Detect self-approval by canonical actor, version mismatches, granted conflicting rights, log config changes, and reconcile actual outcomes.

**Assurance:** Retest UI, APIs, batch jobs, DB privileges, identity mapping, post-approval edits, concurrency, logs/audits, and emergency paths; link results to production deployments.

### 13.3. Conclusions before and after remediation

**Invalid conclusion:** “SoD passed because createdByUserId always differs from approvedByUserId.”

**Scoped conclusion:** “Current tests verify only distinct user IDs on tested API paths. Insufficient evidence of human-level SoD and approved transaction integrity; gaps exist in batch, log admin, and service accounts. Findings require owners, risk assessment, remediation, and retesting prior to reassessment.”

Post-fix, extend conclusions only to **verified roles, environments, processing paths, and conditions**. SoD cannot completely prevent **collusion between authorized individuals**, account takeovers, or bad input data; alerts, reconciliation, and investigative capability remain essential.

## 14. Operations and continuous assurance

SoD erodes when **permissions, architectures, and workflows** change without updating rules/conflict matrices.

### 14.1. Triggers requiring review

- Adding roles, IAM groups, new privileges, or **privileged service accounts**.
- Changing approval workflows, transaction thresholds, delegated approvals, or state machines.
- Adding APIs, background jobs, batches, imports/exports, direct DB access, or vendor integrations.
- Changing CI/CD, release gates, break-glass mechanisms, KMS, or log storage.
- Pentest/audit findings on authorization, over-privileging, missing logs, or self-approval.
- Fraud incidents, erroneous payouts, post-approval tampering, or privilege abuse.
- Expiring exceptions, failing compensating controls, or role-holder transitions.

### 14.2. Metrics to track

| Metric | Helpful insight | Easy misinterpretation |
|---|---|---|
| **Count/total toxic combinations** | Which subjects hold conflicting rights | Inventories omitting service/vendor/DB accounts undercount |
| **% of grants checked for SoD pre-provisioning** | Share of grant requests checked against rules | May miss manual grants outside IAM workflows |
| **% of transactions with independent checker proof** | Scope of per-transaction maker–checker | Two distinct user IDs do not prove two independent actors |
| **% of approvals bound to exact version** | Integrity between approval and execution | Logged versions can mislead if underlying data changes |
| **Self-approval attempts/violations** | Signals rules firing or bypassing | Few alerts may reflect missing telemetry |
| **Time to resolve role conflicts** | Degree of excess-privilege control | Closed tickets do not prove actual rights were revoked |
| **Active/overdue exceptions** | Unsegregated residual risk | Signed exceptions do not turn rules into PASS |
| **Evidence freshness and coverage** | Do tests still reflect production releases, environments, and paths? | Stale staging tests do not represent production |

Meaningful metrics state **denominator, scope, source, period, and limits**. “100% of transactions have two approvals” proves neither SoD unless both signatures belong to independent subjects and apply to **the exact dataset** executed.

### 14.3. Continuous assurance cycle

```mermaid
flowchart TD
    A["Assets/risk scenarios and<br/>sensitive business flows"] --> B["SoD policy, toxic combinations,<br/>owners and enforcement points"]
    B --> C["Implement IAM/API/worker,<br/>audits and compensating controls"]
    C --> D["Test static/dynamic SoD,<br/>bypasses and operating effectiveness"]
    D --> E{"In scope with<br/>sufficient evidence?"}
    E -- "No" --> F["Finding, assess residual risk,<br/>remediate and retest"]
    F --> C
    E -- "Yes" --> G["Scoped assurance<br/>conclusion"]
    G --> H["Monitor privileges, workflows,<br/>releases and incidents"]
    H --> A
```

## 15. Common mistakes

| Mistake | Why wrong? | Improvement |
|---|---|---|
| Treating two roles as two humans | One person may hold both or multiple accounts | Identity governance and static/dynamic SoD |
| Hiding Approve button in UI | APIs, jobs, or DB can bypass | Enforce server-side and on all effect paths |
| Comparing user IDs only | Misses multiple identities of one human | Canonical identities or suited control domains |
| Checking maker != checker without permissions | Another unauthorized user could still approve | Combine full authorization, tenant, and thresholds |
| Approving generic status, not content | Sensitive fields can change post-approval | Bind snapshot/version/digest; check at execution |
| Enforcing rigid Static SoD everywhere | Blocks valid work when conflict is per-transaction | Pick Dynamic SoD per risk scenario |
| Dynamic SoD on only one endpoint | Batches, legacy APIs, and admin tools bypass | Complete inventory and bypass testing |
| Two people sharing log-delete rights | Evidence can be wiped, hindering investigation | Separate evidence admin, enforce log integrity |
| Using employee list as full IAM population | Omits service accounts, vendors, and local DBs | Aggregate cross-source rights and check completeness |
| Marking “accepted” as “compliant” | Exceptions do not satisfy technical SoD criteria | Separate control status from risk decisions |
| Assuming SoD eliminates fraud | Does not stop all collusion/account takeovers | Pair with other controls and assess residual risk |
| Passing tests unlinked to releases | May test code/config unlike production | Store deployment IDs, configs, and retest post-change |
| Checking HTTP status codes only | Outbox/payout side effects may still occur | Verify DB state, queues, and partner calls |
| Leaving emergency rights unlogged | Break-glass turns into standing bypass | Time-bound workflow, logs, monitoring, post-review |

## 16. Practical exercises

### Exercise 1 — Identifying toxic combinations

A payroll platform has duties: entering hours, creating payroll runs, editing recipient bank accounts, approving payroll runs, sending bank instructions, reconciling, and administering audit logs.

**Prompt:** Select at least **four conflicting duty combinations**, explain corresponding risk scenarios, and specify which need **static SoD** versus **dynamic SoD**. Propose at least one detective control and one compensating control for a small team.

**Hint:** One person might be allowed to prepare this month’s payroll and approve a different run, yet should not self-approve **the exact payroll they prepared** when policy prohibits self-approval.

### Exercise 2 — Writing maker–checker controls

A refund API has states `DRAFT → SUBMITTED → APPROVED → PAID`. Users can edit beneficiaries in any state. The API checks `createdBy != approvedBy`, while the worker checks only status `APPROVED`.

**Prompt:** Identify **missing invariants** and describe policy/check flows at create, approve, update, and execute. Write two negative tests for **post-approval recipient change** and **concurrent update/approve**; specify evidence to collect.

**Hint:** Approved data must match executed data; worker checks matter critically alongside queues/retries.

### Exercise 3 — Reading a role-conflict matrix

The organization has roles: `REFUND_MAKER`, `REFUND_APPROVER`, `PAYMENT_EXECUTOR`, `LOG_ADMIN`, `IAM_ADMIN`. One admin account holds `PAYMENT_EXECUTOR` and `LOG_ADMIN`. Another user holds `REFUND_MAKER` and `REFUND_APPROVER` yet approves only instructions created by others.

**Prompt:** Analyze why the first combination may represent a concerning **static conflict**, whereas the second may be governed by **dynamic SoD**. Identify IAM/transaction/audit data needed to verify both; avoid premature conclusions without knowing applicable policies.

### Exercise 4 — Assessing a break-glass exception

An admin needs emergency production privilege changes to restore service, yet no second on-call reviewer exists during that shift. Post-incident, privileges remain active without activation logs.

**Prompt:** Distinguish **valid emergency need** from **control gaps**, proposing temporary access, monitoring, approval/post-review, revocation, and evidence. List criteria for authorized exception approval and reassessment triggers.

### Exercise 5 — Writing an evidence-based assurance conclusion

A report states “SoD PASS, because every approval record has two distinct user IDs.” However, multiple accounts exist, a batch job skips the approval API, and post-approval transaction edits remain untested.

**Prompt:** Write a concise **Claim–Argument–Evidence–Limitations**, naming at least **five additional tests or pieces of evidence** required prior to broader conclusions. Propose owners for fixing identity mapping, approval workflows, and batch checks.

### Exercise 6 — SoD controls in CI/CD

A developer can edit repositories, edit pipelines, approve PRs via an alternate account, and manually deploy images to production.

**Prompt:** Identify weaknesses of requiring merely “two user accounts approve.” Design protections from commit to artifact digest and deployment, plus checks for bypass privileges, emergency events, and audit-log integrity.

## 17. Separation of Duties review checklist

- **Objectives:** Are sensitive business flows, assets, and specific risk scenarios identified?
- **Conflicting duties:** Are capabilities to create, approve, execute, alter, and conceal outcomes identified?
- **Model:** Is static or dynamic SoD applied accurately per scope, transaction, and subject?
- **Identities:** Can one human circumvent controls using multiple accounts, delegations, or service identities?
- **Authority:** Does the checker have the right authority, tenant, threshold, and live validity at approval time?
- **Content:** Do approvals bind to versions/snapshots and invalidate upon critical field changes?
- **Execution paths:** Do rules cover UI, APIs, workers, batches, admin tools, vendors, and legacy paths?
- **Concurrency:** Are race conditions, error states, retries, idempotency, and TOCTOU tested?
- **Privilege combinations:** Does IAM check toxic combinations across direct/inherited rights and service accounts?
- **Evidence:** Do audit trails hold actor, decision, object/version, policy, outcome, and trusted origins?
- **Independence:** Can executors self-edit/delete evidence or self-approve exceptions?
- **Exceptions:** Do break-glass/compensating controls have scope, authority, expiry, monitoring, and retests?
- **Testing:** Are tests present for blocking self-approval, false positives, post-approval edits, dual accounts, bypasses, concurrency, and workers?
- **Assurance:** Can you trace risk → SoD policy → control owner → test/audit → evidence → finding → remediation/retest?
- **Continuous:** Do changes to roles, APIs, workflows, vendors, CI/CD, or incidents trigger reviews and policy updates?

**Key takeaway:** Separation of duties is not a formalistic “two signatures” requirement. It is **a way to prevent one subject from unilaterally completing a conflicting chain of privileges**, anchored in specific assets and risk scenarios. In **security assurance**, organizations should conclude SoD is effective only after proving **privileges and identities are controlled, approved content matches executed content, all sensitive paths are covered, evidence is trustworthy, and exceptions/weaknesses are continuously managed**.
