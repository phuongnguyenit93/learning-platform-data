# Least Privilege and Separation of Duties Checklist

## Learning objectives

After this lesson, learners can:

- Distinguish **least privilege** from **separation of duties (SoD)** and explain why a system with granular roles can still allow one individual to create, approve, and execute sensitive transactions unilaterally.
- Build a **secure design checklist** across subjects, actions, resources, data scopes, validity durations, environments, trust boundaries, account types, and enforcement mechanisms.
- Design an effective permissions matrix and a **conflicting duties matrix** covering initiation, approval, execution, reconciliation, privilege granting, and auditing.
- Identify bypass paths via global admin roles, shared service accounts, caches, workers, legacy APIs, cloud/IAM permissions, secret managers, CI/CD, and emergency procedures.
- Specify verifiable **security invariants**, including default deny, anti-self-approval, privilege revocation, preventing escalation across two identities, and protecting operations when dependencies fail.
- Build negative tests, fault injection, concurrency tests, and evidence packs to reach **PASS / FAIL / NOT APPLICABLE / NEEDS EVIDENCE** decisions rather than ticking boxes by intuition.
- Propose design choices and conditional exceptions when small organizations lack enough staff to separate every duty, while still protecting high-risk actions.
- Integrate the checklist into design reviews, development, testing, rollouts, operations, and architectural change workflows.

**Module context:** This lesson belongs to the *Checklist secure design* chapter of the *Secure Design Principles* module. The module focuses on applying **least privilege, secure defaults, defense in depth, and fail-secure error handling**, while defining **trust boundaries**, reducing attack surfaces, and evaluating architectural decisions before implementation. This topic does not merely ask “were roles created?”—it requires proving that **effective permissions are properly scoped** and **no single entity can unilaterally complete an unauthorized sensitive action chain**.

## 1. Two related principles that do not replace each other

### 1.1. Least privilege: each subject holds only the permissions needed for its task

**Least privilege** requires that users, services, workloads, jobs, automated workflows, or operations staff receive only the **minimum set of permissions necessary** to fulfill approved responsibilities.

“Permission” must be examined across multiple dimensions:

- **Action:** read, create, edit, delete, export data, grant access, approve, deploy, sign, decrypt.
- **Resource:** specific records, courses, tenants, buckets, databases, projects, keys, or secrets.
- **Data scope:** only owned/assigned resources; field-level when necessary.
- **Identity:** user, service account, workload, automation, delegated actor.
- **Environment:** development, staging, production, and specific cloud regions/accounts.
- **Time:** standing privileges vs session-scoped grants with expirations, waiting periods, or activation conditions.
- **Conditions:** resource state, risk level, monetary limits, approvals, device/identity assurance.
- **Delegation/granting power:** can the subject edit policies, impersonate other identities, issue tokens, or create new roles?

A role named `VIEWER` does not guarantee least privilege if it can view **every tenant**. A service that only runs `SELECT` in code yet connects to the DB with an account holding `DROP TABLE` also **lacks** least privilege.

### 1.2. Separation of duties: separating conflicting responsibilities

**Separation of duties (SoD)** requires that a sensitive business chain is not handed entirely to a single person or subject who could create, approve, and finalize it without independent verification.

For example: one person proposes a bulk student data export, while another independently authorized person must approve before the system generates the export. Or staff modifying production permission policies cannot self-approve that exact change.

SoD can be implemented as:

1. **Static separation of duties (SSoD):** prevents a single identity from simultaneously holding two conflicting roles, such as `finance-requester` and `finance-approver` within the same scope if policy forbids dual holding.
2. **Dynamic separation of duties (DSoD):** the same person may hold two roles across permitted contexts, yet **cannot play both roles in the same transaction or conflicting scope**.
3. **Workflow/transaction-based SoD:** checks requester, approver, and executor on **the same record/transaction**; checking individual roles alone is insufficient.
4. **Dual control / four-eyes principle:** an operation requires at least two verified, independently authorized subjects with approval evidence; not just “clicking a button twice.”

Not every action needs two people. Apply SoD only where **conflicts of interest or fraud/error risks carry high enough impact**, under conditions practical for the system and organization.

### 1.3. Why are both needed?

| Scenario | Least privilege | SoD | Assessment |
| --- | --- | --- | --- |
| Report viewer holds only `report:read` in assigned tenant | May pass | Two people not necessarily needed | Routine reading may only need permission checks |
| An admin holds `request_payout` and `approve_payout` on requests they created | Each permission may be scoped | Violates transaction SoD | Two separate roles do not block self-approval |
| Requester and approver differ, but service account holds `iam:*` | User SoD may pass | Runtime SoD unchecked | Overly broad infra permissions can bypass workflows |
| Operator holds unbounded, non-expiring break-glass rights | Fails | Can bypass every step | Needs scoping, strong auth, audit, and approval conditions |
| Service may only call `payment:create` for managed accounts | May pass | Still need approval review for refunds | Workload auth does not prove user authorization |

**Conclusion:** least privilege bounds **each permission**, while SoD bounds **combinations of permissions and action sequences**. Lacking either can leave vulnerabilities even when a system has a very granular permissions table.

## 2. A useful checklist must be verifiable

A checklist is not a list of vague “Yes/No” questions. Each row should record:

| Field | What to record |
| --- | --- |
| **ID** | Stable identifier, e.g., `LP-API-03` or `SOD-APP-02` |
| **What to prove** | A concrete, observable, or testable property |
| **Scope** | Endpoint, workflow, role, tenant, workload, environment, or resource |
| **Enforcement point** | API/PEP, policy engine, database, IAM, secret manager, worker, CI/CD |
| **Verification method** | Policy review, negative test, real-credential probe, audit, fault drill |
| **Evidence** | Test results, policy/code/config versions, audit records, or effective-permission assessment |
| **Owner** | Person accountable for closing conclusions and remediation |
| **Status** | `PASS`, `FAIL`, `N/A`, `NEEDS_EVIDENCE` |
| **Exceptions** | Rationale, compensating controls, approver, review deadline |

### 2.1. Status definitions

- **PASS:** sufficient evidence exists within the defined scope and meets criteria.
- **FAIL:** control or invariant is unmet, even if business features still work.
- **N/A:** not applicable and includes **rationale**; never used to skip difficult work.
- **NEEDS_EVIDENCE:** insufficient info/testing to conclude; never auto-promoted to PASS.
- **RISK ACCEPTED (recorded separately if organization supports it):** risk/exception accepted by authorized authority, with scope and expiration. Never equivalent to PASS.

For a **mandatory security gate**, `FAIL` or `NEEDS_EVIDENCE` must generally block rollout until fixed or covered by a valid risk decision per process. Risk acceptance cannot legitimize behavior strictly forbidden by mandatory regulations.

### 2.2. Do not equate documentation with runtime

An IAM file containing restrictive rules does not prove another role, group binding, org-level permission, legacy account, or trust policy does not re-grant the same permission in production. Verify:

1. Design intent.
2. Declared permissions/configs.
3. **Effective permissions** of the real identity.
4. Application behavior and side effects when callers attempt forbidden actions.
5. Consistency during canary, rolling deploys, and post-change.

## 3. Baseline case study: multi-tenant academic results platform

A SaaS education platform operates services:

- **Learning API:** manages courses and gradebooks.
- **Export Service:** exports student rosters and grades for authorized schools.
- **Payment Service:** collects tuition and executes refunds per policy.
- **Identity & Access Service:** grants/revokes roles and permissions for users and workloads.
- **Approval Service:** records requests and approval decisions for high-risk actions.
- **Audit Service:** records who proposed, who approved, which system executed, and outcomes.
- **CI/CD pipeline:** releases code, policies, and production configurations.

Actors:

- Instructor `teacher-A` assigned to `class-7` of tenant A.
- Tenant A administrator `school-admin-A` managing users and courses in tenant A.
- Finance staff `finance-requester-A` creating refund requests.
- Finance approver `finance-approver-A` approving within limits and scope A.
- Support staff `support-operator` holding ticket- and time-scoped support permissions.
- Dedicated service accounts for `learning-api`, `export-worker`, `payment-service`, and CI/CD jobs.

**Weaknesses in the legacy version:**

1. Role `GLOBAL_ADMIN` grants exporting all data, editing grades, refunding, and managing roles.
2. One person can self-create and self-approve refund requests using two personal accounts.
3. Export Worker uses a shared DB admin credential, and queue messages contain self-asserted `tenant_id`.
4. CI build job has deploy rights, IAM policy modification rights, and production secret read access.
5. When Approval Service times out, Payment Service defaults to `approved=true`.
6. Route `/v0/admin/export` does not invoke the new policy engine.
7. An existing session retains a role after the role is revoked.
8. Audit only logs role names, without real actor identity and executing workload.

**Objective:** design and apply a checklist to address both **overly broad permissions** and **one person unilaterally completing sensitive transactions**, without breaking legitimate workflows.

```mermaid
flowchart LR
    U["User / tenant A, B"] --> G["Public Gateway"]
    G --> L["Learning API"]
    G --> P["Payment API"]
    G --> A["Approval Service"]
    L --> E["Export Worker / Job Store"]
    E --> D[("Tenant-scoped data")]
    P --> B[("Payment DB / Provider")]
    A --> J[("Approval records")]
    I["Identity / Policy"] --> L
    I --> P
    I --> A
    CI["Build & Release"] --> L
    CI --> P
    L --> Z["Audit"]
    P --> Z
    A --> Z
```

Not every path in the diagram holds the same trust level. Gateway, API, queue, worker, database, IAM, and pipeline are **different trust boundaries**; authenticating at one layer does not automatically grant permissions at another.

## 4. State security invariants before building the checklist

| ID | Invariant | Violation indicator |
| --- | --- | --- |
| **INV-LP-01** | Without a valid `allow` for actor–action–resource–tenant, private actions do not execute | Policy no-match still creates a job |
| **INV-LP-02** | Workloads/credentials cannot perform actions outside their mission, even via direct API/infra calls | Export Worker can edit IAM roles |
| **INV-LP-03** | Tenant A permissions never grant access to B’s data without an intentional grant | Admin role A reads B’s reports |
| **INV-LP-04** | Time-bound permissions revoked/expired are no longer accepted past allowed windows | Stale token/cache continues exporting data |
| **INV-SOD-01** | Requesters cannot approve their own transactions when workflow requires independent approvers | `requested_by == approved_by` or two accounts for same person |
| **INV-SOD-02** | Approvers/requesters cannot alter critical attributes post-approval without re-verification | Editing amount/recipient after approval |
| **INV-SOD-03** | Approvals cannot be bypassed via service accounts, legacy routes, retries, or forged events | Worker executes on `approved=true` in message |
| **INV-SOD-04** | Requesters/approvers cannot modify policies to legitimize the same transaction unlawfully | Self-granting approver role then approving |
| **INV-FAIL-01** | PDP/Approval/IAM failures never turn into allow or auto-approval | Timeout sets `approved=true` |
| **INV-AUDIT-01** | Real human, workload, and outcome are traceable without exposing excess data | Logs only role name, unknown who approved |

Attach an owner, relevant execution paths, and tests to every invariant; never say “we have middleware” and conclude it is always enforced.

### 4.1. Granted permissions vs per-transaction decisions

A person may hold a valid `approver` role yet **must not approve a transaction they themselves created**. A `hasRole("approver")` rule must combine conditions like `approverPersonId != requesterPersonId` along with tenant, amount, status, and time constraints.

Distinguish **user/account ID** from **real human identity or accountable party**. Two distinct technical accounts may belong to the same individual. For high-risk processes, SoD should rely on authoritative identity sources and organizational relationships rather than comparing two username strings.

## 5. Foundational checklist: inventory of subjects and effective permissions

### 5.1. Check questions

- [ ] **LP-INV-01:** Complete inventory of subjects including users, admins, service accounts, workloads, batches, CI/CD, support, vendors, and emergency identities.
- [ ] **LP-INV-02:** Every subject has an owner, purpose, accountable person/team, and deprovisioning procedure.
- [ ] **LP-INV-03:** Actions and resources are enumerated across business, infrastructure, secrets, databases, queues, storage, and APIs.
- [ ] **LP-INV-04:** Distinguished **design** permissions, declared permissions, and **effective permissions** after aggregating grants.
- [ ] **LP-INV-05:** Mapped all `*`/`admin`/`manage_all`/`owner` permissions with business rationale to keep or replace.
- [ ] **LP-INV-06:** Inventory of access paths to sensitive data: REST, gRPC, GraphQL, jobs, workers, legacy endpoints, object URLs, support tools.
- [ ] **LP-INV-07:** Identified **escalation/granting permissions**: adding group members, editing policies, impersonation, issuing tokens, changing trust relationships.
- [ ] **LP-INV-08:** Audited grants lacking owners, lacking expirations, or unused over an appropriate observation window.
- [ ] **LP-INV-09:** Shared robot accounts and personal accounts used for automation have replacement plans or explicit exceptions.
- [ ] **LP-INV-10:** Emergency tools, backups, recovery, and migrations are included in inventory, not skipped because “rarely used.”

### 5.2. Suggested evidence

| Question | Strong evidence | Insufficient evidence |
| --- | --- | --- |
| Does workload have least privilege? | Effective IAM/grants + tests using real workload identity | Screenshot of role named `reader` |
| Can a user read cross-tenant? | Negative test actor A → resource B at API and data layers | Checking only frontend URLs |
| Does admin role hold escalation rights? | Simulated denial when role tries editing permissions/impersonating | A code comment saying “non-admin” |
| Do shared accounts remain? | Identity inventory + credential and lifecycle log reconciliation | Asking the dev team verbally |
| Do all sensitive routes have PEPs? | Route inventory + policy instrumentation + bypass tests | 100% coverage of one middleware |

**Never use a role name alone as evidence of narrow permissions.** IAM systems differ in inheritance, deny/allow precedence, and resource policies; verify actual platform semantics and deployed configurations.

## 6. User permissions and business authorization checklist

### 6.1. Check items

- [ ] **LP-USER-01:** Authentication verifies issuer, audience, validity, and identity before authorization.
- [ ] **LP-USER-02:** Authorization evaluates **actor, action, resource, tenant/scope, and current conditions**, not just broad roles.
- [ ] **LP-USER-03:** Each role has a clear permission map reviewed against job needs; avoid `GLOBAL_ADMIN` for all administration types.
- [ ] **LP-USER-04:** Permissions for students, instructors, tenant admins, auditors, and support are separated by responsibility.
- [ ] **LP-USER-05:** Read, edit, export, delete, grant, approve, and audit actions are evaluated distinctly.
- [ ] **LP-USER-06:** Sensitive data is restricted by object and allowed fields; never return entire records merely for sharing a tenant.
- [ ] **LP-USER-07:** Users cannot alter `tenant_id`, `role`, `owner_id`, or resource URLs to expand permissions.
- [ ] **LP-USER-08:** Bulk, async, import/export, and file download operations enforce the same scope as synchronous actions.
- [ ] **LP-USER-09:** Revoked permissions or resource state changes have appropriate invalidation/re-authorization mechanisms.
- [ ] **LP-USER-10:** Public/anonymous routes are **explicit decisions**, never defaults for endpoints lacking rules.

### 6.2. Illustrative permissions matrix

| Actor/role | Read progress | Update grade | Export grade | Manage user | Approve refund |
| --- | --- | --- | --- | --- | --- |
| Student | Own only | No | No | No | No |
| Instructor | Assigned classes | Assigned classes and valid state | Only with dedicated grant | No | No |
| Tenant admin | Per role and tenant scope | Per academic policy | Per grant and conditions | Users in tenant | No by default |
| Finance requester | Per financial need | No | No by default | No | Cannot approve own requests |
| Finance approver | Per approval scope | No | No by default | No | May approve eligible transactions, never self-approve |
| Support operator | Per approved ticket/duration | No by default | No by default | Per support workflow | No by default |
| Export workload | Reads exact job scope | No | Generates file per grant | No | No |

The matrix is a **business template** only. A role may need additional conditions; never turn a “Yes” cell into a wildcard `*` in policy. SoD must be enforced in workflows rather than inferred from role cells alone.

## 7. Tenant isolation and data protection checklist

### 7.1. Items to verify

- [ ] **LP-DATA-01:** Resource tenant/organization comes from authoritative server sources; never trust headers or self-asserted messages.
- [ ] **LP-DATA-02:** Read/write queries apply proper scope; sharing a tenant does not mean access to every resource.
- [ ] **LP-DATA-03:** When a resource or grant has an indeterminable tenant, access defaults to closed.
- [ ] **LP-DATA-04:** Cached responses/decisions are partitioned or re-checked appropriately to prevent cross-tenant leaks.
- [ ] **LP-DATA-05:** Export files, object storage, signed URLs, and download endpoints do not bypass permission checks.
- [ ] **LP-DATA-06:** Workers/jobs read and write only within verified scopes, without taking DB admin shortcuts.
- [ ] **LP-DATA-07:** Approver records cannot be altered to turn a different transaction into an approved one.
- [ ] **LP-DATA-08:** Retention, audits, and backups do not widen sensitive data read access to unneeded staff.
- [ ] **LP-DATA-09:** Schema migrations/backfills handle records with unknown owner/tenant via controlled workflows, never auto-assigning “all tenants.”
- [ ] **LP-DATA-10:** Cross-tenant tests cover REST, queues, caches, reports, and direct data layers where relevant.

Scoped query example:

```sql
-- :tenant_id must be verified from a trusted context.
-- Add ownership/relationship predicates if business logic requires.
SELECT grade_id, course_id, student_id, score
FROM grades
WHERE tenant_id = :tenant_id
  AND course_id = :course_id;
```

Tenant filtering **does not replace** `grade:read` checks or instructor–class relationships. If using row-level security (RLS), verify whether service roles can bypass RLS and whether admin/backup paths are callable from user-facing APIs.

## 8. Workload, service account, and infrastructure permissions checklist

### 8.1. Workload identity and service-to-service

- [ ] **LP-WL-01:** Every service/workload has a dedicated identity; no single shared credential for the entire cluster.
- [ ] **LP-WL-02:** Authenticated internal callers must still hold authorization for the specific operation.
- [ ] **LP-WL-03:** Workload identity is verified via trusted sources; self-asserted `X-Service-Name` headers are insufficient.
- [ ] **LP-WL-04:** A service allowed to call `payment:create` does not automatically get `payment:refund`.
- [ ] **LP-WL-05:** Workloads hold permissions only for the queues/topics, storage buckets/prefixes, databases, and secrets required for their missions.
- [ ] **LP-WL-06:** Runtimes cannot impersonate admins, modify IAM, issue access tokens, or edit policies without approved need.
- [ ] **LP-WL-07:** Network ingress/egress and direct access paths are restricted commensurate with threat boundaries.
- [ ] **LP-WL-08:** Staging/test credentials have no production access, even when services share names.
- [ ] **LP-WL-09:** Jobs, crons, migrations, and operational tools have distinct identities/scopes, not carelessly reusing production runtime privileges.
- [ ] **LP-WL-10:** Tests using real workload identities prove forbidden actions fail.

### 8.2. Service authorization must not rely solely on “internal network”

A `POST /internal/refund` endpoint inside a private network can still be called by a compromised workload or misconfigured routing. Examine:

- **Who calls:** verified service/workload identity.
- **Which method:** application-level action permission.
- **On whose behalf:** verified actor and delegated authority.
- **On which data:** transaction, tenant, amount, status.
- **Is it approved:** if SoD is required, is the approval record valid and independent?
- **Do side effects align:** do provider, DB, queue, and audit reflect the same decision?

mTLS or workload token verification is a **necessary condition at one boundary**, not a substitute for full business authorization.

## 9. Secrets, KMS, cloud IAM, and privileged accounts checklist

- [ ] **LP-SEC-01:** Every secret/key has a clear owner, scope, consumers, and expiration/lifecycle.
- [ ] **LP-SEC-02:** Workloads read/use only required secrets/capabilities; never mount `ALL_PROD_SECRETS` bundles.
- [ ] **LP-SEC-03:** Separate permissions to **read raw keys**, **Sign/Decrypt**, **rotate/revoke**, and **manage IAM/policies**.
- [ ] **LP-SEC-04:** CI builds, release pipelines, runtime services, and rotation automation use distinct identities.
- [ ] **LP-SEC-05:** No `iam:*`/`kms:*`/`secrets:*` wildcards without documented rationale and approved bounds.
- [ ] **LP-SEC-06:** Permissions to create credentials or edit trust relationships do not also grant using all secrets.
- [ ] **LP-SEC-07:** Ability exists to revoke/rotate credentials and verify old versions cease working outside approved windows.
- [ ] **LP-SEC-08:** Secrets do not enter source/images/logs/traces/queues/artifacts outside allowed scopes.
- [ ] **LP-SEC-09:** When secret manager/KMS fails, apps do not fall back to hardcoded root/admin keys.
- [ ] **LP-SEC-10:** Break-glass permissions are separated from daily privileges with explicit bounds.

**Important note:** Keeping private keys non-exportable inside an HSM lowers key-exfiltration risk, yet a service allowed to invoke `Sign` or `Decrypt` arbitrarily still poses major abuse risk. Restrict usage permissions, payload types, resources, and actors by design.

## 10. SoD checklist: identifying incompatible duties

### 10.1. First step: list conflicting duties

Do not start by creating dozens of roles. First list **high-consequence actions** and which permissions should not sit in one person’s hands:

| Domain | Duty A | Conflicting Duty B | SoD scope |
| --- | --- | --- | --- |
| Refunds | Create refund request | Approve own refund request | Same transaction and tenant |
| Transfers | Enter beneficiary details | Approve and disburse own transfer | Same payout/destination |
| Grade changes | Propose sensitive grade edit | Approve own change | Same record/change instance |
| Admin grants | Request or create new grant | Self-approve own grant | Same grant/target/role |
| Production deploy | Author code/policy change | Self-approve high-impact release | Per release and risk level |
| Key management | Request KMS trust/policy edit | Self-approve and self-execute major edit | Per key/trust domain |
| Reconciliation | Create/adjust ledger entries | Independently confirm own figures | Per period/transaction |
| Audit | Perform sensitive action | Delete/edit logs of that action | Per authoritative log system |

The matrix is not one-size-fits-all; risk owners must determine conflict thresholds and legal/business requirements. For example, an instructor may freely edit lesson drafts, whereas editing published grades may require another verifier.

### 10.2. Static SoD checks

- [ ] **SOD-STATIC-01:** List of **conflicting role pairs** is defined with owners and scopes.
- [ ] **SOD-STATIC-02:** IAM/role assignment blocks one person from simultaneously receiving two conflicting roles when policy requires.
- [ ] **SOD-STATIC-03:** Role assignments via groups, delegated admins, nested memberships, or secondary accounts cannot bypass checks.
- [ ] **SOD-STATIC-04:** Users cannot self-assign approver/administrator roles to complete an action.
- [ ] **SOD-STATIC-05:** Special support and break-glass rights do not inadvertently create unmonitored static conflicts.
- [ ] **SOD-STATIC-06:** New role combinations are tested against the conflict matrix before granting and periodically post-change.

Static SoD fits when two duties must **always** remain separate. For tasks requiring alternating roles across separate cases, dynamic SoD may fit better without causing role explosion.

### 10.3. Dynamic SoD checks

- [ ] **SOD-DYN-01:** `requesterPersonId` and `approverPersonId` are obtained from trusted identity sources.
- [ ] **SOD-DYN-02:** The same individual cannot self-approve the same transaction across two accounts/roles.
- [ ] **SOD-DYN-03:** Approver holds authority for the **tenant, amount, resource, and timing** of the transaction.
- [ ] **SOD-DYN-04:** Requester cannot swap the approver or alter state through another route.
- [ ] **SOD-DYN-05:** Approval binds strictly to the **content version** reviewed; editing amount, payee, or scope invalidates it or requires re-approval.
- [ ] **SOD-DYN-06:** Approvals cannot be replayed or applied to another transaction.
- [ ] **SOD-DYN-07:** Workflow state is checked at **execution time**, not merely in the UI.
- [ ] **SOD-DYN-08:** Expiration, cancellation, rejection, and revocation of approvals are enforced.
- [ ] **SOD-DYN-09:** Operators/workers never mark `approved=true` automatically when the approval service fails.
- [ ] **SOD-DYN-10:** The same accountable human logging in via two identities never counts as two independent approvers when policy requires independence.

**Independence is not merely two different IDs.** In high-risk workflows, policy may require two people from separate teams, without direct conflicts of interest, or a second approval tier. All of these must be specified in policy rather than inferred from two usernames.

## 11. Safe workflow: maker–checker with state and versioning

### 11.1. Illustrative state machine

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Submitted: Requester submits request
    Submitted --> Approved: Independent checker approves
    Submitted --> Rejected: Checker rejects
    Submitted --> Cancelled: Requester cancels
    Approved --> Executing: Worker rechecks conditions
    Executing --> Completed: Side effect succeeds
    Executing --> Failed: Side effect fails, handled safely
    Approved --> Expired: Approval expired
    Rejected --> [*]
    Cancelled --> [*]
    Completed --> [*]
    Expired --> [*]
```

This state machine is a skeleton. A real workflow might add `PendingSecondApproval`, `Paused`, `Compensating`, or exception states. What matters is that **only permitted transitions** happen, bound to the corresponding identities and objects.

### 11.2. Keeping approved content immutable

Refund order example:

| Field | Why lock/verify at approval |
| --- | --- |
| Request ID | Prevent reusing another request’s approval |
| Tenant and order ID | Prevent shifting approval to another tenant’s data |
| Refund amount and currency | Prevent changing amount post-approval |
| Recipient/payment reference | Prevent redirecting payout destination |
| Requester person ID | Detect conflicts with approver |
| Approver person ID | Prove independent subject |
| Policy/approval version | Know which rules applied at the time |
| Expiry and state | Prevent using expired/cancelled approvals |
| Revision/content digest | Bind the decision to the **exact content reviewed** |

If an approver approves 500,000 VND and the requester changes it to 50,000,000 VND before the worker runs, the old approval cannot remain valid for the new content.

### 11.3. Approval-check pseudocode

```typescript
type VerifiedPrincipal = {
  accountId: string;
  personId: string;       // From authoritative identity source
  tenantId: string;
};

async function approveRefund(
  approver: VerifiedPrincipal,
  requestId: string
) {
  return db.transaction(async tx => {
    const req = await tx.refunds.getForUpdate(requestId);

    if (!req || req.state !== "SUBMITTED") {
      throw new ConflictError();
    }

    if (req.tenantId !== approver.tenantId) {
      throw new ForbiddenError();
    }

    // Do not compare only two account IDs.
    if (req.requesterPersonId === approver.personId) {
      throw new SeparationOfDutiesError();
    }

    const decision = await policy.authorize({
      actorPersonId: approver.personId,
      actorAccountId: approver.accountId,
      action: "refund:approve",
      resourceId: req.id,
      tenantId: req.tenantId,
      amount: req.amount,
      version: req.version
    });

    if (!decision.valid || !decision.allowed) {
      throw new ForbiddenError();
    }

    await tx.refunds.markApproved({
      requestId: req.id,
      expectedVersion: req.version,
      approverPersonId: approver.personId,
      approvedContentDigest: req.contentDigest,
      approvalExpiresAt: decision.expiresAt
    });
  });
}
```

This is **pseudocode**, not a complete safe transaction. You must ensure the database supports the concurrency controls used, policy decisions remain valid at commit per the chosen model, versions are checked, concurrent commands bounded, audits appropriately durable, and `personId` is never trusted from request bodies. Locking the record only at approval while the worker runs on mutated data later still leaves **time-of-check/time-of-use (TOCTOU)** risk.

### 11.4. Workers must verify approvals at execution

```typescript
async function executeApprovedRefund(
  jobId: string,
  worker: VerifiedWorkloadIdentity
) {
  if (worker.name !== "refund-worker-prod") {
    throw new ForbiddenError();
  }

  const job = await jobStore.loadTrustedJob(jobId);
  const req = await refundStore.loadForExecution(job.refundRequestId);

  if (
    !req ||
    req.state !== "APPROVED" ||
    req.approvedContentDigest !== req.contentDigest ||
    req.approvalExpiresAt <= now() ||
    req.requesterPersonId === req.approverPersonId
  ) {
    throw new AuthorizationNotGrantedError();
  }

  const decision = await policy.authorize({
    callerWorkload: worker.name,
    action: "refund:execute",
    tenantId: req.tenantId,
    resourceId: req.id,
    amount: req.amount,
    approvalId: req.approvalId
  });

  if (!decision.valid || !decision.allowed) {
    throw new AuthorizationNotGrantedError();
  }

  // Atomic claim/idempotency/outbox to block duplicate retry execution.
  return paymentAdapter.executeWithinApprovedScope(req);
}
```

To uphold invariants in distributed environments, you still must design **atomic claims**, locking or optimistic concurrency, idempotency keys, and handling when providers return unknown states. The comment “Atomic claim/idempotency/outbox” is an architectural requirement, **not automatically implemented** by a comment line.

**Never use `approved: true` from a queue message as the sole source of authority.** Messages can be replayed, forged by an over-privileged producer, or persist after approval cancellation.

## 12. SoD checklist in IAM, role management, and cloud operations

### 12.1. Separate requester, approver, and grantor

- [ ] **SOD-IAM-01:** Requesters of admin roles cannot self-approve their own requests.
- [ ] **SOD-IAM-02:** Permission approvers are bounded by resource, tenant, sensitivity, and duration.
- [ ] **SOD-IAM-03:** Grantors executing privilege assignment cannot alter approval records to legitimize grants.
- [ ] **SOD-IAM-04:** Self-service paths and nested groups do not create self-granting role loops.
- [ ] **SOD-IAM-05:** Administrators do not self-grant out-of-scope policy/audit management permissions without independent oversight.
- [ ] **SOD-IAM-06:** Workflow-issued tokens/delegated grants carry appropriate scope, audience, expiry, and approval provenance.
- [ ] **SOD-IAM-07:** After role revocation, existing caches/tokens do not outlive the approved validity window.
- [ ] **SOD-IAM-08:** Audits link requester, approver, grant creator, target, and subsequent modifications.

### 12.2. Separating sensitive infrastructure operations

Pairs worth checking:

| Action A | Action B requiring risk-based independence | Why |
| --- | --- | --- |
| Edit production IAM policies | Approve policy change | Prevents self-opening permissions |
| Build release artifact | Approve critical production release | Prevents pushing unreviewed code into high privileges |
| Create/rotate signing keys | Approve trust changes or signing grants | Prevents broad identity impersonation |
| Configure audit retention | Delete/modify audits of that action | Prevents erasing trails |
| Register provider payout account | Approve destination account change | Prevents diverting beneficiary accounts |
| Initiate recovery workflow | Confirm high-privilege recovery | Limits break-glass abuse |

Not every minor deployment requires a different publisher from the author. However, high-privilege changes—like production IAM, token signing, or financial data—require **independence commensurate with risk**.

### 12.3. The “approvers must see the exact content” rule

If an approval UI shows only “Approve change” without displaying the role/policy diff, target recipient, duration, and impact, SoD can become mere theater. Checklist items:

- Critical request details are displayed clearly enough for an informed decision.
- Approval records bind to the exact content/digest executed.
- Approvers do not passively trust requester notes claiming “no security impact.”
- Policy diffs are verified from trusted sources.
- Editing content post-approval forces re-approval or invalidates the old approval.

## 13. CI/CD and privilege-change supply chain checklist

- [ ] **SOD-CI-01:** Untrusted pull-request build jobs hold no production secrets or production IAM modification rights.
- [ ] **SOD-CI-02:** Build identity, release identity, and runtime identity have clearly separated scopes.
- [ ] **SOD-CI-03:** Proposers of critical security policy changes cannot unilaterally approve and deploy those changes when dual control is required.
- [ ] **SOD-CI-04:** Reviewers inspect actual policy/config diffs and artifact versions to be deployed.
- [ ] **SOD-CI-05:** Only verified artifacts matching exact versions are released.
- [ ] **SOD-CI-06:** No deployment paths outside controlled pipelines become bypasses (manual scripts, admin consoles, legacy webhooks).
- [ ] **SOD-CI-07:** Deployment automation has no rights to delete/alter deployment audits.
- [ ] **SOD-CI-08:** CI/CD permissions are audited by effective identity and trigger; naming a job “release” creates no trust by itself.
- [ ] **SOD-CI-09:** Safe code rollbacks exist that **do not** restore banned wildcard rules.
- [ ] **SOD-CI-10:** Emergency deployment exceptions have expirations, audits, and post-incident reviews.

Example: a developer could open a pull request changing refund logic and self-merge if the repo lacks branch protection; a pipeline could self-deploy via a broad token. The flaw does not sit in a single service: **the entire privilege chain from repo to production** is the SoD target to review.

## 14. Temporary privileges, break-glass, and small-team checklist

### 14.1. Standing privileges vs just-in-time

- [ ] **LP-JIT-01:** High privileges are granted only with clear tasks and rationale; prefer time-bound/JIT when suitable.
- [ ] **LP-JIT-02:** Privileged sessions or grants have scope, duration, owner, and revocation mechanisms.
- [ ] **LP-JIT-03:** Permissions do not persist indefinitely merely because a user once owned a project.
- [ ] **LP-JIT-04:** Temporary identities/credentials cannot renew themselves endlessly against policy.
- [ ] **LP-JIT-05:** Privileged activities have appropriate auditing, alerts, and reviews.
- [ ] **LP-JIT-06:** Effective permissions are tested after grants expire or are revoked.

### 14.2. Break-glass must not become a daily shortcut

- [ ] **SOD-BG-01:** Dedicated break-glass identity or mechanism exists rather than sharing a credential across all services.
- [ ] **SOD-BG-02:** Activation requires strong authentication, rationale, resource/action limits, and time bounds.
- [ ] **SOD-BG-03:** Very high-risk actions require approval or independent oversight when conditions allow.
- [ ] **SOD-BG-04:** If emergencies prevent prior dual approval, approved **compensating controls** apply: minimal scope, short duration, real-time alerts, durable audit, post-review, and revocation.
- [ ] **SOD-BG-05:** Runbooks/drills cover usage and revocation; never retain unbounded admin fallbacks to “save downtime.”
- [ ] **SOD-BG-06:** Break-glass permissions cannot delete/alter audits or create unmonitored secondary credentials.

### 14.3. When an organization has too few staff to split every duty

A small startup may lack two dedicated people for every step. SoD must be applied based on risk and regulations—never fabricate two accounts for one person and mark `PASS`.

Compensating controls **that may** be considered based on risk:

- Monetary/quota caps, routing large transactions to external approval.
- Immutable/tamper-evident audits monitored by another person/unit.
- Time-bound grants with real-time alerts and strict post-review deadlines.
- Asynchronous approval from an authority not directly executing.
- Provider-side approvals or independent automated controls where suitable.
- Pausing special operations instead of dropping SoD if legal/security rules forbid exceptions.

**Compensating controls are not fully equivalent to dual control.** Residual risk assessments, approvers, and review deadlines must be documented.

## 15. Privilege lifecycle checklist: joiner, mover, leaver

Least privilege is not a one-time check. Permissions easily **accumulate** as people and services change roles.

### 15.1. Joiner

- [ ] **LP-LIFE-01:** Default roles are narrow, with no auto-admin by department or email domain.
- [ ] **LP-LIFE-02:** Grants have tenant/project scope and approved owners.
- [ ] **LP-LIFE-03:** Conflicting roles are checked before granting; prevent individuals from simultaneously getting maker/checker roles against policy.
- [ ] **LP-LIFE-04:** Separate user accounts from workload identities; never use personal credentials for automation.
- [ ] **LP-LIFE-05:** Credentials/secrets receive exact audience, resources, and expirations.

### 15.2. Mover

- [ ] **LP-LIFE-06:** New responsibilities receive needed permissions **after** reviewing old permissions for revocation.
- [ ] **LP-LIFE-07:** Check role conflicts when a user moves from requester to approver.
- [ ] **LP-LIFE-08:** Update actor/tenant/project assignments, resource relationships, and delegated grants.
- [ ] **LP-LIFE-09:** Stale sessions/caches/worker jobs do not retain out-of-bounds permissions post-change.
- [ ] **LP-LIFE-10:** Owners confirm remaining needed rights rather than carrying all old permissions forward with the person.

### 15.3. Leaver or contract end

- [ ] **LP-LIFE-11:** Accounts/roles/tokens and devices are disabled per urgency level.
- [ ] **LP-LIFE-12:** Shared credentials known to or managed by that person are evaluated for rotation/revocation.
- [ ] **LP-LIFE-13:** Delegations, pending approvals, scheduled jobs, and admin sessions are re-evaluated.
- [ ] **LP-LIFE-14:** Ownership of secrets, resources, and service accounts is transferred.
- [ ] **LP-LIFE-15:** Evidence confirms old effective permissions are gone or within approved windows.
- [ ] **LP-LIFE-16:** Audits and investigative artifacts are retained per retention policies and valid access controls.

## 16. Blocking bypasses and fail-secure error handling

### 16.1. Common bypass paths

| Path | Risk | Required control |
| --- | --- | --- |
| Legacy `/v0/admin` | Skips new policy | Route inventory, PEP, and negative tests |
| Direct service call | Caller bypasses gateway | Workload authorization inside the service |
| Worker/queue | Self-asserted `approved=true` message | Trusted job record, worker recheck/delegation |
| Cache | Stale allows outlive limits or cross-tenant responses | Scope, TTL, invalidation, and pre-response authorization |
| DB admin credential | App bypasses tenant limits | Appropriate DB roles/RLS/query scopes |
| IAM wildcard | Role reads/edits everything despite app code checks | Effective permission review |
| Support/admin console | Unaudited emergency rights | Separate auth/approval, time bounds, logging |
| Batch/import | Skips API maker-checker | SoD during batch processing and reconciliation |
| CI/CD/manual deploy | Author edits permissions and deploys alone | Independent review and pipeline controls |
| Backup restore | Old policies and admin roles resurrect | Reconciliation before opening traffic |

### 16.2. Non-allow outcome table

| Condition | Behavior for sensitive actions |
| --- | --- |
| Role/permission not applicable | Do not execute |
| User/workload identity unverifiable | Do not execute |
| Policy returns `DENY` | Do not execute |
| Policy returns `NO_MATCH` | Do not execute |
| PDP timeout/malformed response | Do not execute; report unavailable if appropriate |
| Approval Service timeout | Never self-mark approved |
| Approval expired, cancelled, or content altered | Require fresh valid approval |
| Stale cache grant | Never use allow past policy |
| CI/CD policy check errors | Never bypass gates with self-granted admin wildcards |
| Mandatory audit unavailable | Follow safe policy; may halt/wait |

**Not claiming every error must return 403.** A timeout may return 503, yet neither produces unauthorized side effects. Emitting error audit events/counters is an allowed operational action; “do not execute” here means not executing the **prohibited sensitive business action**.

## 17. Testing least privilege: do not measure only the happy path

### 17.1. Essential test table

| Test | Actor / condition | Expectation |
| --- | --- | --- |
| In-scope | Class A instructor reads class A grades | Allow permitted records |
| Wrong resource | Class A instructor reads class B grades | Deny, leak no class B grades |
| Wrong tenant | Tenant A admin uses student B ID | Deny with no cross-tenant side effects |
| Different action | Read-only role attempts export/delete | Deny |
| Wrong workload | Notification Worker calls refund | Deny even with valid mTLS identity |
| Missing rule | Undefined new endpoint/action | Deny by default |
| Escalation right | Routine operator attempts granting `iam:admin` to self | Deny |
| Wrong audience | Token issued for another API used at Payment | Reject identity/token |
| Expired credential | Expired token/grant | No continued access |
| Policy timeout | PDP fails during export request | Create no job/file |
| Stale cache | Revoked role, cache still has allow | Bounded by approved revocation window; never infinite |
| Forged queue | Message self-asserts tenant/role/approval | Worker does not trust as authority |
| DB credential | Runtime service tries writing unneeded table | DB actually denies out-of-scope access |
| Secret scope | Order API tries reading payment private key | Deny |
| Admin route | Low-privilege caller invokes legacy admin endpoint | Deny, no side effects |

### 17.2. Testing effective permissions

An **app-layer negative test** may PASS when code checks permissions properly while cloud/DB roles remain overly broad. Therefore:

- Test using **real workload identities** in an equivalent controlled environment.
- Probe forbidden operations across IAM, KMS, secret manager, databases, storage, and queues.
- Reconcile overlapping grants and default policies.
- Test **escalation/granting** permissions before attempting to measure other bounds.
- Record versions and observed outcomes, not just config screenshots.

Do not attempt destructive actions outside controlled boundaries. Tests should use test resources, narrow roles, and safe observable environments.

## 18. Testing SoD, concurrency, and workflow integrity

### 18.1. Negative test suite

- [ ] **SOD-TEST-01:** Requester self-approves same request using original account → deny.
- [ ] **SOD-TEST-02:** Requester logs into a second account with the same person identity → still deny when policy requires two independent people.
- [ ] **SOD-TEST-03:** Valid approver belonging to a different tenant → deny.
- [ ] **SOD-TEST-04:** Approver lacks grant matching amount/category → deny.
- [ ] **SOD-TEST-05:** Requester alters amount/recipient post-approval → approval invalidated, not executed.
- [ ] **SOD-TEST-06:** Retry/replay old approval event onto a different request → deny.
- [ ] **SOD-TEST-07:** Worker receives `approved=true` message while trusted job is unapproved → do not execute.
- [ ] **SOD-TEST-08:** Two concurrent approval requests using the same version → only valid transition commits; no duplicate execution.
- [ ] **SOD-TEST-09:** Approval revoked/expired before execution → halt or follow approved contract.
- [ ] **SOD-TEST-10:** User self-grants approver role or alters policy right before approval → blocked by role-grant controls and SoD.
- [ ] **SOD-TEST-11:** Audit/provenance cannot link approver to real identity → never mark PASS.
- [ ] **SOD-TEST-12:** Backup restore or code rollback restores self-approval path → caught by regression tests.

### 18.2. Race condition and TOCTOU testing

Example:

1. User creates request with amount A.
2. Approver approves A.
3. A concurrent request modifies the amount to B.
4. Worker reads the `APPROVED` flag without checking content.
5. Transaction B executes under A’s approval.

**Defense:** bind approvals to an immutable **revision/content digest** verified at execution time; use transactions, optimistic concurrency/locking, and proper idempotency. If data changes, require a state demanding re-approval.

In distributed systems, also examine queue replays, timeouts after retries, and uncertain provider states. SoD **does not automatically solve exactly-once delivery**; design command invariants and safe repeatability.

### 18.3. Property-based and mutation tests

Reference property:

> Holding the transaction and requester identity fixed, changing headers, account aliases, event ordering, or retry timing must never turn a transaction **lacking valid independent approval** into an authorized execution.

Intentionally inject bugs in test environments:

- Remove `requesterPersonId != approverPersonId`.
- Check only `role == APPROVER` and drop tenant.
- Drop revision/content digest checks.
- Let worker trust `approved=true` in messages.
- Replace `decision !== ALLOW` with `decision === DENY`.
- Open wildcard IAM for requesters.
- Reuse stale cache after role revocation.

The test suite must catch them. Never perform control-weakening mutations in production.

## 19. Fault injection and failure behavior verification

| Injected fault in test environment | Risk | Safe outcome required |
| --- | --- | --- |
| Identity provider fails | Trusting user ID from header | Grant/execute no privileges without valid identity |
| PDP timeout | Falling back to allow | No sensitive action executed |
| Approval Service fails | Auto-marking approved | Workflow does not finalize |
| Stale policy cache | Revoked role stays usable long-term | Does not exceed validity window |
| Queue redelivers message | Executing one approval multiple times | Idempotency and state guards |
| Database transaction conflicts | Two approvers/workers execute together | No invalid state committed |
| Audit storage fails | Privileged action lacks mandatory proof | Follows security policy, may halt/wait |
| Secrets Manager fails | Using fallback root credentials | No privilege expansion |
| Code rollback | Legacy bypass reactivates | Do not deploy invariant-breaking code |
| Network fallback | Dropping service auth to preserve uptime | Disallow out-of-scope operations |

**Fault injection** must verify both external responses and **actual side effects**: no modified records, no jobs/files created, no provider calls, and no unauthorized grants. An HTTP 403 is insufficient if the forbidden action happened before the permission check.

## 20. Evidence pack and review process

### 20.1. Minimum evidence bundle

| Component | Required contents |
| --- | --- |
| Review scope | Services, workflows, hosts/routes, tenants, policy versions, environment |
| Identity inventory | Actors/workloads/roles and identity verification sources |
| Permission matrix | Actor–action–resource–tenant–context and effective permissions |
| Conflict matrix | Incompatible roles or duties and conflict scopes |
| Security invariants | Conditions that must hold, owners, and enforcement points |
| Enforcement diagram | PEP/PDP, database, queue, worker, IAM, CI/CD, audit |
| Test results | Positive, negative, SoD, concurrency, fault injection, regression |
| Lifecycle evidence | Grant, change, revocation procedures; token/cache and break-glass |
| Rollout guardrails | Canary, audit/metrics, stop conditions, and safe rollback |
| Residual risk | Exceptions, compensating controls, approver, review deadline |

### 20.2. Suggested review workflow

1. **Define scope:** identify high-risk workflows and assets.
2. **Threat model:** consider abuse by valid users, malicious approvers, compromised services, and external attackers.
3. **Map identity & permissions:** inventory including role inheritance, service accounts, CI, and emergency paths.
4. **Define invariants & SoD conflicts:** specify exactly which transactions require independent approvers.
5. **Inspect controls:** enforcement locations, identity/policy data sources, bypass paths.
6. **Run tests:** negative, effective permissions, concurrency, timeouts, and side effects.
7. **Resolve differences:** reconcile behavior with legitimate needs; never retain overly broad allows just because “legacy did it.”
8. **Record decision:** `PASS`/`FAIL`/`NEEDS_EVIDENCE` per gate, remediation, owner, and review date.
9. **Verify after rollout:** monitor role/policy drift, new permissions, and active versions.

### 20.3. Markdown review report template

```markdown
# Secure Design Review: Access & SoD

Scope:
- Service/workflow:
- Environment, tenants, owners:
- Code/policy/config versions:

Security invariants:
- INV-LP-01:
- INV-LP-02:
- INV-SOD-01:
- INV-SOD-02:

Conflict rules:
- Requester versus approver:
- Role-grant requester versus role-grant approver:
- Policy author versus privileged release approver:

Checklist findings:
| ID | Status | Evidence | Owner | Due date |
|----|--------|----------|-------|----------|
| LP-INV-04 | NEEDS_EVIDENCE | ... | ... | ... |
| SOD-DYN-02 | FAIL | ... | ... | ... |
| SOD-TEST-05 | PASS | ... | ... | ... |

Gates:
- No unauthorized action or cross-tenant access:
- No self-approval at required workflow:
- No privileged bypass via worker/legacy/CI:
- No fail-open under dependency errors:

Residual risk:
- Description:
- Compensating controls:
- Approver and expiration:

Decision:
- ACCEPT / NEEDS_REVISION / BLOCK_RELEASE
- Rationale and review owner:
```

This template is an **example**, not a mandatory corporate standard. `N/A` and risk acceptance require justification, never turning missing tests into `PASS`.

## 21. Rollout, migration, and rollback of permission models

### 21.1. Moving from global admin to scoped roles and SoD

A safe plan may include:

| Phase | Work | Continuation criteria |
| --- | --- | --- |
| **Inventory** | List roles/global grants, automation, legacy, and owners | No privileged paths omitted |
| **Design** | Define action/resource scopes, conflict rules, invariants | Policy owners and test plans exist |
| **Shadow evaluate** | Evaluate new policy in parallel to detect discrepancies | Shadow results trigger no side effects |
| **Harden bypass** | Fix critical fail-open and cross-tenant paths | Do not wait for long migrations on active flaws |
| **Enforce canary** | Apply policy and SoD to bounded workflows/tenants | Negative/fault tests pass, monitoring active |
| **Expand** | Migrate APIs, queues/workers, IAM/CI, and support tools | All active versions preserve invariants |
| **Revoke old grants** | Revoke `GLOBAL_ADMIN`, shared service keys, legacy routes | No legitimate consumers remain dependent |
| **Verify** | Verify effective permissions and audits post-change | Old privileges do not resurrect via cache/rollback |

### 21.2. Safe decisions when unable to roll back

Code rollbacks must not mean rolling policies back to wildcard admin. Options:

- Keep blocking policies at edge/service and roll back non-invariant-breaking functionality.
- Roll forward with a fix compatible with narrow policies.
- Temporarily disable sensitive operations if old versions lack SoD support.
- Never restore old permission/approval backups if doing so enables self-approval or privilege escalation.
- Inspect in-flight jobs and pre-change tokens/sessions.

**Mixed-version** scenarios must be tested: new API + old worker, new policy + old cache, old Approval Service + new Payment Service, and emergency paths. One legacy version capable of bypassing controls suffices to fail a security gate.

## 22. Exercise: applying the checklist to the case study

### 22.1. Problem statement

In the multi-tenant education platform:

1. `school-admin-A` has role `ADMIN` allowing both creating users and self-granting the approver role.
2. A finance staff member creates and approves a refund using two personal accounts belonging to the same person.
3. Payment Worker receives only `job_id` without checking approval revisions; the requester edits the amount post-approval.
4. Export Worker uses a DB account able to read all tenants, even though the API only allows exporting tenant A.
5. An endpoint `/legacy/export` bypasses the new policy engine.
6. On Approval Service timeout, the handler defaults to `approved = true` to avoid latency.
7. CI build job holds rights to edit production IAM and deploy directly without review.
8. A shared break-glass key has no expiration and sits in environment variables of two services.
9. The current test suite checks only that valid tenant A transactions finish.
10. The team plans to deploy immediately because “we already have an RBAC table.”

**Practice tasks:**

1. Classify each issue under least privilege, SoD, complete mediation, fail securely, or multiple principles.
2. Write at least five security invariants.
3. Fill out checklist statuses and needed evidence for `LP-INV-04`, `LP-WL-05`, `SOD-DYN-02`, `SOD-DYN-05`, `SOD-CI-03`, and `SOD-BG-02`.
4. Propose a conflict matrix and role-to-action-to-scope mapping.
5. Design tests blocking two-account self-approval, post-approval amount edits, and worker bypasses.
6. Specify rollout phases, stop conditions, and rollback steps that do not resurrect flaws.

### 22.2. Reference approach

**Classification:**

- Admin self-granting roles: least privilege **and** privilege-admin SoD.
- Two accounts, one person: dynamic SoD fails by relying on account-level identity instead of real human identity.
- Editing amount post-approval: approved-content integrity and TOCTOU invariants broken.
- Worker DB admin: least privilege and defense in depth fail.
- Legacy route: complete mediation fails.
- Approval timeout auto-allows: fail securely and SoD fail.
- CI build self-deploys/edits IAM: least privilege and production-change SoD fail.
- Shared break-glass key: least privilege, accountability, and emergency privilege bounds fail.
- Positive tests only: missing evidence for critical invariants.

**Invariants:** no cross-tenant data reads; requesters never self-approve the same transaction; approvals apply strictly to the exact revision; workers never execute on invalid approvals; policy timeouts never grant allow; no self-granted admin outside workflows; emergency credentials are time-bound and audited.

**Fix priorities:** block active fail-open, cross-tenant, and legacy privileged paths immediately. Next, bind approval workflows to immutable data, verify human identity and transactions, isolate worker and CI privileges, replace break-glass keys, and test runtime behavior and canary rollouts.

**Negative tests:** actor A reads/writes tenant B; requester approves via two accounts; edit content post-approval; replay queue jobs; Approval Service timeout; build job attempts IAM edit; runtime service attempts out-of-scope secret read; rollback restores legacy route.

**Review conclusion:** The appropriate status is **`BLOCK_RELEASE` / `NEEDS_REVISION`**, unacceptable based solely on RBAC tables and positive tests. Deployment should expand only once critical gates are proven by runtime and workflow evidence.

## 23. Summary checklist for immediate final review

This short checklist does not replace deep checks, but helps reviewers ensure major layers are not missed:

- [ ] Enumerated **all actor and workload types** capable of affecting the system.
- [ ] Permission map covers **action–resource–tenant–context–time**, not just role names.
- [ ] Admin, wildcard, and escalation rights have owners, rationale, and narrow scopes.
- [ ] Users and workloads are constrained by **effective permissions**, tested with real identities.
- [ ] APIs, batches, workers, legacy paths, caches, and storage cannot become bypasses.
- [ ] Private data and bulk/export operations enforce exact resource/tenant authorization.
- [ ] Production, KMS, secret manager, database, and CI/CD rights are separated by duty.
- [ ] **Conflicting** duty pairs are captured in a matrix with explicit scopes.
- [ ] Dynamic SoD compares real human identities per transaction, not just two accounts.
- [ ] Approvals bind request ID, tenant, amount, recipient, revision, and expiry.
- [ ] Requesters cannot self-grant approver/admin roles to approve their own actions.
- [ ] Workers verify approvals from authoritative sources rather than trusting message flags.
- [ ] Races, replays, retries, and TOCTOU cannot create unauthorized approvals or side effects.
- [ ] User lifecycles and revocations handle existing tokens/caches/jobs within provable windows.
- [ ] Break-glass/JIT has time limits, scope, audits, alerts, and independent oversight.
- [ ] When identity/PDP/Approval/KMS fails, the system never defaults to allow.
- [ ] Negative tests and fault injection cover out-of-scope access, self-approval, replays, and dependency timeouts.
- [ ] Audits trace requester, approver, executing workload, and outcomes.
- [ ] Canaries, mixed-version states, rollbacks, and backup restores never reopen legacy privileges.
- [ ] Every review item has a status, evidence, owner, residual risk, and remediation deadline.

## 24. Conclusion

The **Least Privilege and Separation of Duties Checklist** turns those two principles into **verifiable conditions**. Least privilege asks: *Does this subject hold excessive rights over actions, resources, tenants, environments, or durations?* Separation of duties asks: *Can a single person or execution path unilaterally complete a sensitive transaction without required independent checks?*

To evaluate architectures under *Secure Design Principles*, start with **trust boundaries and security invariants**, inventory effective permissions, identify conflicting duties, enforce across every execution path, and verify both normal behavior and **failure states, concurrency, revocations, caches, workers, rollouts, and rollbacks**. Focus on test evidence and real consequences: **without permission, no operation; without valid independent approval, no SoD-protected execution**.

A checklist only helps when **`PASS`** accompanies proven facts, **`FAIL`** drives remediation, and **`NEEDS_EVIDENCE`** is never masked by slogans like “we use RBAC.” Practicing this lowers excess privileges, limits fraud/errors, and preserves security invariants as the design evolves.
