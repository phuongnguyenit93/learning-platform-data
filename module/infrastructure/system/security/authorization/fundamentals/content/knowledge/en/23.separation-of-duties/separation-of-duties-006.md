# Separating approval and execution: decoupling approval from execution in authorization

## Learning objectives

In a system with sensitive operations, someone who can **propose** a change should not automatically be allowed to **approve** that proposal. Even after approval, the **execution** operation is not a blanket permission for everyone or every piece of data. The system must verify the executor, the exact approved content, the target resource, the tenant, the timestamp, and the current state.

**Separation of Duties (SoD)** is the principle of **separating responsibilities** so a single subject cannot unilaterally complete an entire sensitive action chain when policy requires independent controls. The topic **"Separating approval and execution"** examines the boundary between **the approval decision** and **the permission to execute a change**: they are two separate actions with distinct principals, permissions, timestamps, and evidence.

This lesson belongs to the **Separation of duties** chapter in the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. Its content combines the **subject–action–resource–context** model, RBAC, ABAC, object/tenant-scoped permissions, server-side enforcement, policy management, auditing, and access-vulnerability testing.

After completing this lesson, you can:

1. Explain the differences between **requester/maker**, **approver/checker**, and **executor/doer**.
2. Distinguish **static SoD** (blocking conflicting role combinations) from **dynamic/transaction SoD** (blocking the same subject across steps of a single transaction).
3. Write policies separating `propose`, `approve`, and `execute` using specific canonical actions.
4. Bind approvals to **tenant, resource, action, participants, proposed content, version, and expiration**.
5. Enforce via PEP/PDP/PIP and transaction guards, rechecking conditions before commit.
6. Prevent self-approval, self-execution when forbidden by policy, approval replay, TOCTOU, stale caches, and confused deputies via workers.
7. Design a test matrix that does not rely solely on HTTP status codes, but also verifies **no unauthorized side effects**.

## 1. What does separating approval and execution mean?

Suppose a learning platform has a **finalized grade correction**. Published grades require a transparent change procedure:

```text
Step 1 — PROPOSE:
  Instructor An proposes changing a student's grade from 7.5 to 8.5.

Step 2 — APPROVE:
  Academic manager Binh reviews and approves that exact proposal.

Step 3 — EXECUTE:
  Operations staff Chi applies the approved change,
  after verifying current permissions and state.
```

This is an example of **three separate roles** (*maker–checker–executor*). However, not every organization needs three people for every operation.

| Model | Proposer | Approver | Executor | Level of separation |
| --- | --- | --- | --- | --- |
| **Two-person (maker–checker)** | An | Binh | An, after Binh approves | An cannot self-approve; An may execute if policy permits |
| **Three-person** | An | Binh | Chi | Forbids the same person from performing two/three duties in a transaction |
| **Quorum** | An | Binh and Chi | Separately authorized executor | Requires multiple independent approvers per vote count/conditions |
| **Conditional approval** | An | Binh | A delegated service within the proposal scope | Service must not exceed scope or run indefinitely |

**Key point:** "Separating approval and execution" does not necessarily mean always requiring three accounts. It means **the two actions and two permission checks must be semantically independent**; when policy requires the approver to **differ from** the executor, that identity constraint must be checked. When policy lets the maker execute after an independent checker approves, those conditions must be explicitly stated.

### Authentication does not replace authorization

A valid session only proves who is logged in. It does not prove that person holds `grade:approve_correction` or `grade:apply_correction`, let alone that an approval binds to the exact transaction.

## 2. Why shouldn't "approve and execute" be merged into one permission?

A common mistake:

```ts
// WRONG: having the admin role means both approving and writing the result.
if (user.isAdmin) {
  await approveProposal(proposalId);
  await applyGradeChange(proposalId);
}
```

Risks:

- **Self-approval:** the proposer creates their own approval evidence.
- **Lack of independent control:** one person holding both roles completes the entire transaction.
- **Wrong content binding:** the approval merely says "approved" while another value is substituted.
- **Wrong tenant/resource:** an approval from course A is applied to course B.
- **Executing with expired permissions:** role or approval was revoked before commit.
- **Service account abuse:** an executor service holds broader DB rights than the delegating user.
- **Undifferentiated audits:** a log entry `"approved=true"` hides who approved, who executed, and what change was applied.

Canonical actions should be explicitly separated:

```text
grade:propose_correction
grade:approve_correction
grade:reject_correction
grade:revoke_approval
grade:apply_correction
grade:read_correction_history
```

**Holding approve permission does not imply holding execute permission**, and vice versa. Someone with an execute role still needs a **valid approval for that specific transaction**.

## 3. Subject–action–resource–context at each step

A permission must be evaluated in the context of **the specific action execution**.

| Step | Subject | Action | Resource | Context to inspect |
| --- | --- | --- | --- | --- |
| Create proposal | Instructor An | `grade:propose_correction` | Enrollment/grade in course 42 | An is assigned, grade finalized, valid reason |
| Approve | Manager Binh | `grade:approve_correction` | Proposal P-77 and target enrollment | Binh has course/tenant permission, differs from maker, proposal still submitted |
| Execute | Operator Chi | `grade:apply_correction` | Proposal P-77, target enrollment | Chi has execute permission, differs from checker per policy, approval matches content/version/not expired |
| Revoke | Authorized person | `grade:revoke_approval` | Approval A-77 | Not yet applied, valid scope and revocation reason |
| View history | Auditor | `grade:read_correction_history` | Audit records | Tenant scope, sensitive data, and field permissions |

At each step, **a resource is not just an ID**: verify tenant, object relationships, state, owner/assignment, and ABAC conditions.

### An approval decision is not a permanent authorization decision

An approval is **workflow evidence** for an accepted change. Authorization is a **current decision** on whether an actor may execute an action given resource/context. Even a valid approval is insufficient if:

- The executor lacks `grade:apply_correction`.
- The executor is the approver under a policy prohibiting approve-and-execute by the same person.
- The proposal/grade changed relative to the approved content.
- The transaction moved tenants or the resource is no longer in scope.
- The approval was revoked/expired/consumed.
- Writing violates new invariants at commit time.

## 4. Static SoD and Dynamic SoD

**Static Separation of Duties (SSD)** restricts **combinations of roles** assigned to a principal. For example, a policy may forbid a user from simultaneously holding `payment_approver` and `payment_executor`.

**Dynamic Separation of Duties (DSD)** restricts **roles/actions activated or executed within the same session/transaction**. A user may hold both permissions for operational needs, yet must not approve and then execute **the same request** if policy forbids it.

| Form | Where checked? | Example | Key point |
| --- | --- | --- | --- |
| SSD — role assignment | IAM/PAP at role assignment | Do not grant both approver and executor to one account | Reduces risk at the root, though may hinder operations |
| DSD — role activation | At role/session activation | Prevent activating two conflicting roles in one session | Must know which role is actually active |
| Transaction-level SoD | PDP/PEP per proposal/approval | `approverId != executorId` for P-77 | Needs bindings and verified identities |
| Multi-party approval | Workflow/quorum | Two different approvers must consent | Do not count two sessions of one person |
| Policy-independent reviewer | Governance review | Reviewer is neither proposer nor beneficiary | May need conflict-of-interest checks |

**Do not look only at roles:** one person with two accounts, shared accounts, or incomplete identity mappings can break independence assumptions. If the system requires independence by **real human**, identity governance and rules against shared accounts are needed; comparing two user ID strings is only a minimal technical check.

### Not every action needs SSD

A small organization may allow one person to hold both maker and executor roles for operational continuity, while requiring **an independent checker per transaction**. Policies must reflect that choice; never set thresholds stricter or looser without business justification.

## 5. State machine of the propose–approve–execute workflow

An explicit stateful flow prevents "update status" endpoints from bypassing actions and approvals.

```mermaid
flowchart TD
    D[Draft] -->|submit| S[Submitted]
    S -->|reject| R[Rejected]
    S -->|approve within scope| A[Approved]
    S -->|withdraw| W[Withdrawn]
    A -->|revoke| V[Revoked]
    A -->|expiry| E[Expired]
    A -->|execute with guard| C[Applied]
    A -->|resource/policy conflict| K[Conflict / Needs re-review]
    K -->|new proposal| D
    C --> X[Audit + outbox, no replay]
```

A state machine is insufficient if users can arbitrarily send:

```http
PATCH /grade-corrections/P-77
{"status":"applied"}
```

and the repository persists it verbatim. Sensitive state transitions need **dedicated canonical actions** with PEPs; state transitions occur only inside protected domain services.

### Permission-based state transitions

| From | To | Action | Valid subject in example |
| --- | --- | --- | --- |
| Draft | Submitted | `grade:propose_correction` | Assigned maker |
| Submitted | Approved | `grade:approve_correction` | Independent, authorized checker |
| Submitted | Rejected | `grade:reject_correction` | Authorized checker |
| Approved | Revoked | `grade:revoke_approval` | Authorized revoker, before applied |
| Approved | Applied | `grade:apply_correction` | Authorized executor, approval and resource still valid |
| Applied | Applied a second time | Not a new state transition | Blocked by idempotency/consumed state |

## 6. Two "different person" rules must be stated explicitly

There are multiple identity pairs:

```text
requesterId   = who created the proposal
approverId    = who approved
executorId    = who applied the change
beneficiaryId = who benefits or is impacted
```

Commonly used conditions:

```text
approverId != requesterId
executorId != approverId
executorId != requesterId  // ONLY if policy requires three independent people
approverId != beneficiaryId // when policy treats this as a conflict of interest
```

**Do not turn business-dependent rules into universal defaults for every organization.** For example:

- Two-person maker–checker: `approverId != requesterId`, maker may execute.
- Three independent roles: every pair among `requester/approver/executor` differs.
- Refund operations: approver may also need to differ from **the payee**, even if not the maker.
- Policy administration: rule author should not self-approve/publish that rule when policy requires independent review.

In this lesson's primary example, we choose **three independent people** to illustrate a high-risk process. Other domains need tailored policies.

### "Different roles" does not prove "different people"

Two different roles can be assigned to the same user. Never write:

```ts
// Wrong: having two roles does not prove two independent people.
if (roles.has("approver") && roles.has("executor")) {
  return "safe_two_person_control";
}
```

You need the real participating person's ID, authentication provenance, relationship to the proposal, and permissions at each step.

## 7. Approvals must bind to a specific transaction

An approval is not a generic `approved=true` flag. Each approval needs sufficient data proving **what was approved**.

```text
Approval A-77:
  proposalId: P-77
  action: grade:apply_correction
  tenantId: tenant-A
  courseId: course-42
  enrollmentId: enrollment-19
  requesterId: teacher-An
  approverId: manager-Binh
  proposedGrade: 8.5
  baseEnrollmentVersion: 14
  proposalRevision: 3
  status: approved
  expiresAt: 2026-12-02T00:00:00Z
  policyVersion: grade-correction-v4
```

Requests that must be blocked:

| Attempt to apply approval A-77 | Why is it invalid? |
| --- | --- |
| Apply to `enrollment-20` | Wrong resource |
| Apply a new grade `10` | Wrong approved content |
| Apply in tenant B | Wrong tenant |
| Change action to `grade:delete` | Wrong action |
| Use after enrollment version became 15 | Underlying data changed |
| Use on another proposal that also proposes grade 8.5 | Wrong proposal |
| Approval already revoked or consumed | No longer valid |
| Checker is also executor when policy forbids | SoD violation at execution |
| Executor lacks `grade_operator` role | Lacks execute permission |

For multi-field changes, bind **the set of modified fields, before/after values, units, version, beneficiary**, or a canonical hash of the reviewed immutable payload. A hash only protects binding if the source proposal cannot be altered without authorization; **a hash alone does not prove authority**.

### "Having a reason" does not prove a valid reason

A client can submit `reason="Typo fix during entry"`. A reason string can serve as audit data, but never becomes legal/business proof on its own. If approval requires validating justification, an authorized reviewer/ticket/workflow is needed.

## 8. Tenant-scoped and object-scoped policies

An approval belonging to tenant A must never be used for a tenant B resource, even if the same user holds a high role in A.

```text
actor has grade_operator role in tenant-A
proposal belongs to tenant-A
approval belongs to tenant-A
actual enrollment belongs to tenant-B
=> DENY
```

The **authoritative tenant of the enrollment** must be fetched from the backend. `tenantId` in header/path/body is a request target, never a source of authority.

Checks must chain:

```text
proposal.tenantId == enrollment.tenantId
approval.tenantId == enrollment.tenantId
actor.membershipTenantId == enrollment.tenantId
proposal.enrollmentId == enrollment.id
approval.enrollmentId == enrollment.id
approval.proposalId == proposal.id
```

If genuine cross-tenant sharing exists, there must be an **explicit exception policy** specifying principal, scope, action, expiry, and permissions on both source and target sides, rather than skipping tenant comparisons.

### Resource ownership differs from approval authority

An instructor being a course owner does not mean they may approve grade corrections of their own course. Nor does a tenant admin role automatically allow viewing all grades or overriding SoD. Policy may require an **assigned academic manager for the course**, not merely a matching role name.

## 9. Multi-approver, quorum, and approval ordering

For high-risk operations, one checker may be insufficient. For example, bulk data deletion may need **two independent approvers**, or sequential approval by academic management followed by security.

| Approval model | Condition | Risk to block |
| --- | --- | --- |
| Single independent checker | One approver differing from maker | Self-approval |
| 2-of-3 quorum | Two distinct authorized approver IDs in eligible group | Counting two votes from one person |
| Ordered approvals | Department A approves before Department B | Skipping a required stage |
| Role-specific quorum | Needs at least one academic manager and one data steward | Two people in the same role fail requirement |
| Transaction-specific exception | Delegate authorized per case/ticket | Token/delegation used outside scope |

Quorum example:

```text
countDistinct(
  approvedReviewerIds with valid permissions,
  not maker or executor per policy,
  approval bound to exact proposal
) >= 2
```

Count by **distinct verified identities**, not by request submissions, approval rows, or roles. Votes must match **exact proposal content and version**; if the proposal changes, re-approval is required per policy.

Quorum can scale with impact, monetary value, or data classification; thresholds are approved by the organization, never taken from client input.

## 10. Trust sources: who issues approval evidence?

Separate **client-proposed data** from **server-certified evidence**.

| Attribute | Can client send? | Source of truth for decision |
| --- | --- | --- |
| `proposalId` | Yes, reference ID | Proposal store |
| `newGrade` | Yes, proposed data | Cross-check immutable proposal and approval |
| `approved` | Client may inject it | **Never trust**; approval workflow |
| `approverId` | Client may spoof it | Authenticated session at approval time, audit store |
| `executorId` | Client may self-declare | Trusted session/workload delegation |
| `tenantId` | Selector only | Resource store + membership |
| `courseId/enrollmentId` | Target IDs | DB and course–enrollment relation |
| `role/permission` | Never self-certified | IAM/PIP tenant membership |
| `approval.status/expiresAt` | No | Workflow store + server time |
| `approval.policyVersion` | No | PAP/trusted approval record |
| `mfaRecent` | No | Authentication/session provider |
| `resource.version` | Can serve as precondition | Authoritative DB |
| `transactionId/idempotencyKey` | Can serve as reference | Server validates binding and state |

Dangerous request example:

```http
POST /api/grade-corrections/P-77/apply
Content-Type: application/json

{
  "tenantId": "tenant-A",
  "approved": true,
  "approverId": "manager-Binh",
  "mfaVerified": true,
  "newGrade": 10
}
```

**Never** use these fields to validate the transaction. The server should accept only defined inputs (e.g., proposal ID and idempotency key), then load the proposal, approval, and resource from authoritative sources.

## 11. PIP, PDP, PEP, and PAP in the SoD chain

| Component | Role |
| --- | --- |
| **PIP — Policy Information Point** | Supplies subject membership, roles, course/enrollment, proposal, approval, state/time/version |
| **PDP — Policy Decision Point** | Decides for **each** propose/approve/execute action per policy |
| **PEP — Policy Enforcement Point** | Blocks actions without Permit at handler/service/worker/DB; enforces transaction guards |
| **PAP — Policy Administration Point** | Manages action catalog, conflicting roles, SoD rules, quorum, policy versions, and reviews |

Flow:

```mermaid
sequenceDiagram
    participant M as Maker An
    participant API as API / PEP
    participant PIP as PIP / Stores
    participant PDP as PDP
    participant C as Checker Binh
    participant E as Executor Chi
    participant DB as Transactional DB
    M->>API: Submit proposal P-77
    API->>PIP: Load course + maker permission
    PIP-->>API: Trusted data
    API->>PDP: authorize propose
    PDP-->>API: Permit/Deny
    API->>DB: Create Submitted if Permit
    C->>API: Approve P-77
    API->>PIP: Load current proposal + checker permissions
    API->>PDP: authorize approve + SoD
    PDP-->>API: Permit
    API->>DB: Approved evidence bound to payload/version
    E->>API: Execute P-77
    API->>PIP: Load actor, proposal, approval, enrollment
    API->>PDP: authorize execute + SoD
    PDP-->>API: Permit
    API->>DB: Transaction guard + atomic apply/consume/outbox
    DB-->>API: Applied or Conflict/Denied
```

The PDP may run in-process or as a separate service. Never treat a worker command as trusted solely because it comes from inside the network; **workload authentication, actor delegation, and scope** are still required.

## 12. Separating business approval from technical execution permission

Someone approving a proposal in the workflow produces **business approval evidence**. Yet whoever runs code/DB updates must hold **authorization to execute**.

Example:

```text
Checker has:
  grade:approve_correction
  lacks grade:apply_correction

Executor has:
  grade:apply_correction
  lacks grade:approve_correction

Worker service account has:
  infrastructure permissions to run jobs/write DB,
  but must verify executor delegation, tenant,
  exact proposal, and policy.
```

If a service account can perform any change without evidence, it becomes a **confused deputy**: a low-privilege principal manipulates a high-privilege service into doing something they are not allowed to do.

One design pattern is exposing only `applyApprovedCorrection(...)` from the domain service, which **self-guards security conditions**, rather than letting any caller invoke `updateGrade(...)` directly on the repository.

## 13. Data model: proposal, approval, and execution

Conceptual model:

```text
CorrectionProposal:
  id, tenantId, courseId, enrollmentId
  requesterId, proposedGrade, baseEnrollmentVersion
  status, revision, createdAt, immutablePayloadDigest

ApprovalEvidence:
  id, proposalId, tenantId, enrollmentId
  approverId, approvedGrade, approvedBaseVersion
  status, policyVersion, approvedAt, expiresAt, revision

Execution:
  id, proposalId, executorId, tenantId
  idempotencyKey, startedAt, completedAt, outcome
  appliedEnrollmentVersion, approvalRevision
```

Separating tables/objects avoids confusion:

- Proposal **proposes a change**.
- Approval **accepts the exact proposal per policy**.
- Execution **actually applies the change** and stores the outcome.

**Never use a single `approved: boolean` flag on enrollment to represent all evidence.** You must be able to trace who approved what, when, and under what permissions.

### Illustrative SQL schema

```sql
-- PostgreSQL-style pseudocode; not a complete migration.
CREATE TABLE grade_correction_proposals (
  tenant_id           TEXT NOT NULL,
  proposal_id         TEXT NOT NULL,
  course_id           TEXT NOT NULL,
  enrollment_id       TEXT NOT NULL,
  requester_id        TEXT NOT NULL,
  proposed_grade      NUMERIC(5,2) NOT NULL,
  base_grade_version  BIGINT NOT NULL,
  status              TEXT NOT NULL,
  revision            BIGINT NOT NULL,
  created_at          TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (tenant_id, proposal_id)
);

CREATE TABLE grade_correction_approvals (
  tenant_id           TEXT NOT NULL,
  approval_id         TEXT NOT NULL,
  proposal_id         TEXT NOT NULL,
  enrollment_id       TEXT NOT NULL,
  approver_id         TEXT NOT NULL,
  proposed_grade      NUMERIC(5,2) NOT NULL,
  base_grade_version  BIGINT NOT NULL,
  status              TEXT NOT NULL,
  approved_at         TIMESTAMPTZ NOT NULL,
  expires_at          TIMESTAMPTZ NOT NULL,
  revision            BIGINT NOT NULL,
  PRIMARY KEY (tenant_id, approval_id),
  FOREIGN KEY (tenant_id, proposal_id)
    REFERENCES grade_correction_proposals(tenant_id, proposal_id)
);
```

In a real design, add status enum constraints, tenant-scoped FKs from course/enrollment, immutable proposal semantics, role grants, indexes, idempotency keys, approval quorum, and audit/outbox. Never use a foreign key referencing only `proposal_id` while omitting `tenant_id`, as that could link data across tenants.

## 14. TypeScript: principal and transaction model

The next example uses a **three-independent-person** policy for modifying finalized grades. Do not apply it verbatim to workflows requiring only two people.

### 14.1. Data types

```ts
type Role =
  | "teacher"
  | "academic_manager"
  | "grade_operator";

type Actor = {
  userId: string;
  tenantId: string;                  // Verified active tenant membership.
  roles: ReadonlySet<Role>;
  assignedCourseIds: ReadonlySet<string>;
  membershipRevision: number;
};

type Enrollment = {
  id: string;
  tenantId: string;
  courseId: string;
  grade: number;
  gradeState: "draft" | "finalized";
  version: number;
};

type Proposal = {
  id: string;
  tenantId: string;
  courseId: string;
  enrollmentId: string;
  requesterId: string;
  proposedGrade: number;
  baseEnrollmentVersion: number;
  status: "submitted" | "approved" | "rejected" | "revoked" | "applied";
  revision: number;
};

type Approval = {
  id: string;
  proposalId: string;
  tenantId: string;
  enrollmentId: string;
  approverId: string;
  requesterId: string;
  approvedGrade: number;
  baseEnrollmentVersion: number;
  proposalRevision: number;
  status: "approved" | "revoked" | "consumed";
  expiresAtMs: number;
  revision: number;
  policyVersion: string;
};

type Decision =
  | { effect: "Permit" }
  | { effect: "Deny"; reason: string };

const POLICY_VERSION = "grade-correction-v4";
```

**Trust contract:** `Actor`, `Enrollment`, `Proposal`, and `Approval` in the PDP must be constructed from the session and trusted PIP/repositories. Simply typing a `req.body` object as `Approval` does not make it trustworthy.

### 14.2. Shared check helpers

```ts
function sameTransaction(
  proposal: Proposal,
  enrollment: Enrollment,
): boolean {
  return (
    proposal.tenantId === enrollment.tenantId &&
    proposal.courseId === enrollment.courseId &&
    proposal.enrollmentId === enrollment.id &&
    proposal.baseEnrollmentVersion === enrollment.version
  );
}

function validGrade(value: number): boolean {
  // 0-10 scale is just an illustrative lesson rule.
  return Number.isFinite(value) && value >= 0 && value <= 10;
}
```

These two functions handle only basic checks. If the system includes **currencies, multiple fields, or lists of objects**, canonical payload/binding and corresponding validation are required.

## 15. PDP for the approval action

A checker is authorized to approve when:

- Holding `academic_manager` **in the enrollment's tenant**.
- Assigned to the course scope under the example policy.
- **Not the requester**.
- Proposal is `submitted` and matches the enrollment/version.
- Proposed value is valid and workflow has not been revoked.
- Other conditions like expiry/MFA are applied per real policy.

```ts
function decideApprove(
  checker: Actor,
  proposal: Proposal,
  enrollment: Enrollment,
): Decision {
  if (
    checker.tenantId !== enrollment.tenantId ||
    !sameTransaction(proposal, enrollment)
  ) {
    return { effect: "Deny", reason: "WRONG_SCOPE" };
  }

  if (
    !checker.roles.has("academic_manager") ||
    !checker.assignedCourseIds.has(enrollment.courseId)
  ) {
    return { effect: "Deny", reason: "NOT_AUTHORIZED_CHECKER" };
  }

  if (proposal.status !== "submitted") {
    return { effect: "Deny", reason: "NOT_SUBMITTED" };
  }

  if (
    checker.userId === proposal.requesterId ||
    !validGrade(proposal.proposedGrade)
  ) {
    return { effect: "Deny", reason: "SOD_OR_INVALID_CHANGE" };
  }

  if (enrollment.gradeState !== "finalized") {
    return { effect: "Deny", reason: "NOT_FINALIZED" };
  }

  return { effect: "Permit" };
}
```

**Never trust `approverId` sent by the maker.** The checker ID must come from the authenticated principal calling the approve endpoint. Successfully storing an approval must bind to **the exact approved payload, revision, and policy version**, not merely update `proposal.status="approved"`.

## 16. PDP for the execution action

An executor is authorized to execute when:

1. Holding `grade_operator` and valid course assignment **in the resource's tenant**.
2. Under the three-person policy, executor differs from maker **and** checker.
3. Both proposal and approval remain valid.
4. Approval binds to the exact proposal/action/resource/tenant/grade/version.
5. Enrollment is currently finalized and unmodified by another transaction.
6. Approval is not expired, revoked, or consumed.
7. Applied policy version is verified and all mandatory obligations are met.

```ts
function decideExecute(
  executor: Actor,
  proposal: Proposal,
  enrollment: Enrollment,
  approval: Approval,
  nowMs: number,
): Decision {
  if (
    executor.tenantId !== enrollment.tenantId ||
    !sameTransaction(proposal, enrollment)
  ) {
    return { effect: "Deny", reason: "WRONG_TENANT_OR_RESOURCE" };
  }

  if (
    !executor.roles.has("grade_operator") ||
    !executor.assignedCourseIds.has(enrollment.courseId)
  ) {
    return { effect: "Deny", reason: "NOT_AUTHORIZED_EXECUTOR" };
  }

  if (
    executor.userId === proposal.requesterId ||
    executor.userId === approval.approverId ||
    proposal.requesterId === approval.approverId
  ) {
    return { effect: "Deny", reason: "SOD_VIOLATION" };
  }

  if (
    proposal.status !== "approved" ||
    approval.status !== "approved" ||
    enrollment.gradeState !== "finalized" ||
    !validGrade(proposal.proposedGrade)
  ) {
    return { effect: "Deny", reason: "INVALID_WORKFLOW_STATE" };
  }

  if (
    approval.proposalId !== proposal.id ||
    approval.tenantId !== proposal.tenantId ||
    approval.enrollmentId !== proposal.enrollmentId ||
    approval.requesterId !== proposal.requesterId ||
    approval.approvedGrade !== proposal.proposedGrade ||
    approval.baseEnrollmentVersion !== proposal.baseEnrollmentVersion ||
    approval.proposalRevision !== proposal.revision ||
    approval.policyVersion !== POLICY_VERSION ||
    nowMs >= approval.expiresAtMs
  ) {
    return { effect: "Deny", reason: "APPROVAL_NOT_APPLICABLE" };
  }

  return { effect: "Permit" };
}
```

This is an **illustrative PDP**, assuming policy version must equal `POLICY_VERSION`; a real product may evaluate against current policy or allow older approvals under approved migration rules. Never freeze all permissions indefinitely by making an issued approval valid forever.

**Note:** `proposal.revision` and `approval.proposalRevision` must reflect the payload version under review. If transitioning `submitted → approved` also increments a revision, the design must separate **content revision from state revision** so a freshly issued approval does not immediately invalidate itself. In this example, `proposal.revision` represents an **immutable content revision**, unchanged by workflow status updates.

### What if the maker is allowed to execute after approval?

In a two-person model, omit `executor.userId !== proposal.requesterId` while **keeping** checker ≠ requester and checker ≠ executor if policy demands. Never remove binding, tenant, or execution-permission checks.

## 17. Server PEP: never trust an "approved" flag from the request

Execution endpoint example:

```ts
async function applyApprovedGradeCorrection(
  req: RequestContext,
  res: ResponseContext,
) {
  const session = await authn.requireVerifiedSession(req);
  if (!session) return res.sendStatus(401);

  // Client supplies only proposal ID; backend determines action.
  const proposalId = parseIdentifier(req.params.proposalId);
  if (!proposalId) return res.sendStatus(400);

  let ctx: {
    executor: Actor;
    proposal: Proposal;
    enrollment: Enrollment;
    approval: Approval;
  } | null;

  try {
    // Resolver must load source-of-truth, bind tenant,
    // enrollment/course, active membership, proposal, and approval.
    ctx = await correctionContextResolver.loadForExecution(
      session,
      proposalId,
    );
  } catch {
    await auditAuthzUnavailable(req, "AUTHZ_SOURCE_UNAVAILABLE");
    return res.sendStatus(503);
  }

  if (!ctx) return res.sendStatus(404);

  const decision = decideExecute(
    ctx.executor,
    ctx.proposal,
    ctx.enrollment,
    ctx.approval,
    Date.now(),
  );

  if (decision.effect !== "Permit") {
    await auditAuthzDenied(req, "grade:apply_correction", decision.reason);
    return res.sendStatus(403);
  }

  const result = await correctionDomainService.applyWithGuards({
    executorId: ctx.executor.userId,
    tenantId: ctx.enrollment.tenantId,
    proposalId: ctx.proposal.id,
    approvalId: ctx.approval.id,
    expectedApprovalRevision: ctx.approval.revision,
    expectedProposalRevision: ctx.proposal.revision,
    expectedEnrollmentVersion: ctx.enrollment.version,
    expectedMembershipRevision: ctx.executor.membershipRevision,
    requiredAction: "grade:apply_correction",
  });

  if (result === "forbidden") return res.sendStatus(403);
  if (result === "conflict") return res.sendStatus(409);
  if (result !== "applied") return res.sendStatus(503);

  await auditApplied(req, "grade:apply_correction", proposalId);
  return res.sendStatus(204);
}
```

Repository functions, parsers, authn, audit, and HTTP types are **illustrative interfaces**. The name `applyWithGuards` and its version parameters **do not automatically enforce policy**. The implementation must re-check conditions under an appropriate transaction/consistency mechanism.

### The approve endpoint also needs its own PEP

`POST /proposals/P-77/approve` must authenticate the checker, call `decideApprove`, and persist the approval with locking/guards. An executor must not call approve merely because they hold execute permission. Likewise, a checker must not send an `apply` request if lacking permission and violating SoD.

## 18. Database transactions: ensuring Permit remains valid at commit

An authorization check valid at `t1` can become invalid at `t3`:

```text
t0: Proposal P-77 approved, checker Binh valid.
t1: PDP returns Permit for executor Chi.
t2: Approval is revoked or executor's role is revoked.
t3: Chi attempts to UPDATE enrollment and mark proposal applied.
```

Committing successfully at `t3` without re-verifying mandatory conditions is **TOCTOU — time-of-check/time-of-use**.

### Partial SQL guard

```sql
UPDATE enrollments
SET grade = :approved_grade,
    version = version + 1
WHERE id = :enrollment_id
  AND tenant_id = :trusted_tenant_id
  AND grade_state = 'finalized'
  AND version = :approved_base_version;
```

This query only protects tenant, resource status, and version. It **does not check** approval, actor role, SoD, proposal status, or whether the approval was already consumed.

### Atomic transaction flow — pseudocode

```text
BEGIN TRANSACTION
  LOCK proposal P-77 and approval A-77
  LOCK enrollment E-19

  Re-read current:
    - enrollment tenant/course/version/state
    - proposal content, status, revision
    - approval status/expiry/revision, binding
    - executor active membership + role/assignment (per consistency rule)
    - approver eligibility/revocation if policy requires

  Evaluate same action and SoD on trusted state.
  If not Permit: ROLLBACK (or fail safely).

  UPDATE enrollment.grade, enrollment.version
  UPDATE proposal.status = applied
  UPDATE approval.status = consumed
  INSERT immutable execution record
  INSERT audit/outbox event for successful commit
COMMIT
```

**Locking only the enrollment table is insufficient** if approvals or roles live in other systems. Across multiple services, a revision/lease strategy, *reserved/consuming* states, transaction/outbox, or bounded saga is needed to control validity. Never assume a read from a remote service reflects revocations at commit time.

### When permissions are revoked concurrently

Policies must define **revocation enforcement guarantees** (e.g., sensitive actions require checking current status at commit). Caches and JWTs must align with those guarantees; otherwise calling the PIP before the transaction may not suffice.

## 19. Approval replay, double execution, and idempotency

When a client times out, an execute request may be retried. Queues can also redeliver messages. Without controls, a single approval for one transaction could be consumed **multiple times**.

### Principles

- Proposal/approval transitions `approved → applied/consumed` **once**, per contract.
- Idempotency key must bind **tenant, action, proposal, executor/delegation, payload/version**.
- Retries with the same key and same payload must not create extra executions/events.
- Retries with the same key and a different payload must be rejected/conflicted.
- Users must not use another user's idempotency key to bypass permissions and view results.
- If the approval was revoked/expired, a retry must never treat idempotency as a Permit for a fresh execution.

```text
idempotency binding:
  tenantId = tenant-A
  action = grade:apply_correction
  proposalId = P-77
  executorId = Chi
  contentRevision = 3
  approvedGrade = 8.5
```

**Idempotency does not replace authorization.** It prevents duplicate execution, while still requiring checks for the right actor/action/resource and transaction status.

### Transactional outbox

Emit `GradeCorrected` only after the transaction commits validly. Never emit success events or emails right when the PDP returns Permit if the DB update might fail or roll back.

## 20. Workflow approvals must never be editable directly via fields

Bypass paths frequently arise through generic endpoints:

```http
PATCH /api/grade-corrections/P-77
Content-Type: application/json

{
  "status": "approved",
  "approverId": "manager-Binh",
  "applied": true
}
```

If the backend persists the raw body, an editor/maker can self-approve or apply a transaction without invoking dedicated actions.

**Remediation:**

1. Define separate commands for `submit`, `approve`, `reject`, `revoke`, and `execute`.
2. Each command selects its canonical action on the server.
3. Input validation uses allowlists, forbidding clients from specifying approver/role/status.
4. Place PEPs at handlers and sensitive domain services.
5. Write state transitions inside transactions with authorization guards.
6. Ensure GraphQL/RPC/workers have no direct path bypassing guards.

### BFLA, BOLA, and field-level issues can combine

- **BFLA:** Maker calls the approve endpoint without permission.
- **BOLA/IDOR:** Checker authorized for course 42 uses it on a proposal in course 99.
- **Field-level:** Client modifies `approval.status` or `approverId` via content PATCH.
- **Cross-tenant:** Actor with manager role in tenant A approves a tenant B proposal.
- **SoD:** Checker self-executes the same proposal despite holding operator role.
- **TOCTOU:** Approval is revoked after PDP but before commit.

## 21. Workers/queues: separating the executor service from the delegated human

In an asynchronous architecture:

```text
Checker Binh approves P-77.
API enqueues ApplyCorrection(P-77, approved=true).
Worker runs with a service account holding high DB privileges.
```

A queue message claiming `approved=true` **is not evidence**. The worker must verify message provenance, delegation, approval, and policy before writing.

| Component | Identity | What is permitted |
| --- | --- | --- |
| Maker | Instructor | Propose, cannot self-approve |
| Checker | Academic manager | Approve within scope, cannot self-execute in three-person policy |
| Executor | Staff holding `grade_operator` | Execute exact approved proposal |
| Worker | Workload identity | Perform infrastructure job within delegated scope, never unlimited business authority |

### Three ways to govern workers

1. **Re-evaluate when the worker runs:** verify current actor/tenant/action/approval.
2. **Bounded delegation/capability:** issued by a trusted system, binding actor/action/resource/tenant/payload/TTL and revocation rules.
3. **Cancel job when permissions/approvals change:** if the job has not run and conditions no longer hold.

A worker may be the executor **technically**, while the delegating human is the executor **business-wise**. Policy must specify which identities participate in SoD and audit both, so a shared service account never obscures accountability.

### What if the checker triggers the job directly?

If policy forbids the checker from executing, the checker cannot be allowed to call an "enqueue apply" endpoint that uses a service account to run immediately and treat it as different. Enqueuing a grade application must also verify **execution permission or valid delegation**.

## 22. Managing policies, roles, and separation constraints

Common roles:

| Role | Candidate permission | Restriction |
| --- | --- | --- |
| `teacher` | `grade:propose_correction` | Assigned enrollment/course |
| `academic_manager` | `grade:approve_correction` | Exact tenant/course, differs from maker |
| `grade_operator` | `grade:apply_correction` | Differs from checker/maker per example policy |
| `auditor` | `grade:read_correction_history` | Read logs in scope, never approve/execute |
| `tenant_admin` | `membership:manage_limited` | Does not include approve/execute by default |
| `policy_admin` | `policy:propose_change` | Policy publishing/review separated per governance rules |

Distinguish **assigned** roles from **roles exercised in a transaction**. A user with a senior role inheriting both approver and executor permissions can still be blocked by DSD from performing both steps on the same proposal.

### Policy changes also need SoD

Someone writing SoD rules might try **relaxing rules before approving**. Changing role mappings, role hierarchies, action catalogs, quorums, or policy combining therefore requires dedicated admin permissions, impact review, and potentially SoD on **publishing policies** themselves.

Example:

```text
policy:propose_change     -> security engineer
policy:approve_change     -> independent reviewer
policy:publish            -> authorized operator
```

Never let one person write a "self-approval allowed" rule, self-approve it, and self-publish it if governance policy forbids.

## 23. Fail closed and handling data-source failures

Workflows rely on multiple PIPs: membership, approvals, resources, and policy bundles. Systems easily fail open when dependencies time out.

| Scenario | Determinable outcome | Safe behavior |
| --- | --- | --- |
| Checker is the maker | Explicit Deny | Do not create approval |
| Executor is the checker when policy forbids | Explicit Deny | Do not apply |
| Approval belongs to another proposal/tenant/resource | Explicit Deny | Do not apply |
| Approval expired/revoked | Explicit Deny | Do not apply |
| Approval store timeout | Insufficient data | Do not apply, appropriate service error |
| Membership/role PIP unavailable | Cannot prove permissions | Never assume actor is admin |
| Resource version changed | Conflict/no longer matches proposal | Do not overwrite |
| PDP returns NotApplicable/Indeterminate | No valid Permit | Do not execute |
| Mandatory audit obligation cannot write | Obligation unmet | Halt or use durable write per policy |
| Stale approval/role cache | Current permission uncertain | Never treat stale cache as Allow |

Incorrect examples:

```ts
// WRONG: PIP fails -> assume approval exists by default.
const approval = await loadApproval(id).catch(() => ({
  status: "approved",
}));

// WRONG: only block exact Deny; undefined is treated as Allow.
if (decision?.effect !== "Deny") {
  await applyCorrection();
}

// WRONG: tenant A role used on tenant B proposal.
if (actor.rolesAcrossAllTenants.has("academic_manager")) {
  await approveProposal(proposalId);
}
```

**Fail closed** means zero unauthorized side effects without a trusted Permit; it does not require every error to return HTTP `403`. Invalid credentials may return 401, missing permissions 403, hidden objects 404, unavailable authz sources 503, and version conflicts 409 per contract.

## 24. Per-step auditing and audit evidence

Distinguish **decision** from **execution outcome**. A `Permit` issued at `t1` can result in `Conflict` if the approval is revoked at `t2`.

```json
{
  "timestamp": "2026-11-28T10:30:00Z",
  "tenantId": "tenant-A",
  "actorId": "operator-Chi",
  "workloadId": "grade-worker-1",
  "action": "grade:apply_correction",
  "proposalId": "P-77",
  "approvalId": "A-77",
  "enrollmentId": "enrollment-19",
  "requesterId": "teacher-An",
  "approverId": "manager-Binh",
  "executorId": "operator-Chi",
  "approvalRevision": 6,
  "resourceVersion": 14,
  "policyVersion": "grade-correction-v4",
  "authorizationDecision": "Permit",
  "executionOutcome": "Conflict",
  "reasonCode": "APPROVAL_REVOKED_BEFORE_COMMIT",
  "traceId": "req-c7f9"
}
```

This is an illustrative schema, not a universal standard. Audits can record:

- Actor performing each action and the delegating principal.
- Tenant, action, resource, and proposal/approval/transaction IDs.
- Role/membership scope and **policy version** applied.
- Approved content as a digest/revision or access-controlled record.
- Checker IDs/quorum when needed, approval status, and expiry.
- PDP decision, reason code, and commit outcome.
- Trails of revocations, retries, concurrency, and events/outbox.
- Never log tokens/secrets, or excessive personal/grade details in routine logs.

### Never use an `"approved=true"` log in place of evidence

A line `"approved=true"` does not answer **who approved**, **whether they were authorized**, **which transaction**, **what value**, **when it expires**, or **whether it was applied**. Approval evidence must have a trusted source and integrity.

## 25. Test matrix for separating approval and execution

Assume:

```text
tenant A / course-42 / enrollment-19 (grade finalized, version 14)
Proposal P-77:
  requester = An
  proposedGrade = 8.5
  status = approved
Approval A-77:
  approver = Binh
  target = P-77 / enrollment-19
  approvedGrade = 8.5
  baseEnrollmentVersion = 14
  status = approved, not expired

Roles:
  An   = teacher, assigned course-42
  Binh = academic_manager, assigned course-42
  Chi  = grade_operator, assigned course-42
  Dung = viewer
```

### 25.1. Policy matrix

| Subject | Action | Context | Expected |
| --- | --- | --- | --- |
| An | `grade:propose_correction` | Course 42 assigned, finalized | May Permit |
| An | `grade:approve_correction` | Proposal created by An | Deny |
| Binh | `grade:approve_correction` | P-77 submitted, differs from requester | May Permit |
| Chi | `grade:approve_correction` | Lacks manager role | Deny |
| Chi | `grade:apply_correction` | P-77 approved and valid | May Permit |
| Binh | `grade:apply_correction` | Binh is checker | Deny per three-person policy |
| An | `grade:apply_correction` | An is maker | Deny per three-person policy |
| Dung | `grade:apply_correction` | Valid approval but lacks role | Deny |
| Chi | `grade:apply_correction` | Approval for grade 8.5, request grade 10 | Deny |
| Chi | `grade:apply_correction` | Approval for another enrollment | Deny |
| Chi | `grade:apply_correction` | Resource in tenant B | Deny |
| Chi | `grade:apply_correction` | Enrollment version 15 | Deny/Conflict |
| Chi | `grade:apply_correction` | Approval revoked/expired/consumed | Deny |
| Chi | `grade:apply_correction` | PIP approval timeout | Do not execute |
| Worker | `grade:apply_correction` | Only message `approved=true` | Do not execute |
| Chi | Retry already applied | Same idempotency binding | No second write |
| Chi | Permit before reviewer revokes | Revoked before commit | Guard rejects/conflicts |

### 25.2. Unit tests for checker and executor

```ts
import { expect, it } from "vitest";

// Fixture simulated consistently with PIP/authentication.
const maker: Actor = {
  userId: "An",
  tenantId: "tenant-A",
  roles: new Set(["teacher"]),
  assignedCourseIds: new Set(["course-42"]),
  membershipRevision: 2,
};

const checker: Actor = {
  ...maker,
  userId: "Binh",
  roles: new Set(["academic_manager"]),
};

const executor: Actor = {
  ...maker,
  userId: "Chi",
  roles: new Set(["grade_operator"]),
};

const enrollment: Enrollment = {
  id: "enrollment-19",
  tenantId: "tenant-A",
  courseId: "course-42",
  grade: 7.5,
  gradeState: "finalized",
  version: 14,
};

const proposal: Proposal = {
  id: "P-77",
  tenantId: "tenant-A",
  courseId: "course-42",
  enrollmentId: "enrollment-19",
  requesterId: "An",
  proposedGrade: 8.5,
  baseEnrollmentVersion: 14,
  status: "approved",
  revision: 3, // content revision, not state revision
};

const approval: Approval = {
  id: "A-77",
  proposalId: "P-77",
  tenantId: "tenant-A",
  enrollmentId: "enrollment-19",
  approverId: "Binh",
  requesterId: "An",
  approvedGrade: 8.5,
  baseEnrollmentVersion: 14,
  proposalRevision: 3,
  status: "approved",
  expiresAtMs: Date.now() + 60_000,
  revision: 6,
  policyVersion: POLICY_VERSION,
};

it("checker is not allowed to execute own approval", () => {
  const checkerWithOperatorRole: Actor = {
    ...checker,
    roles: new Set(["academic_manager", "grade_operator"]),
  };

  expect(decideExecute(
    checkerWithOperatorRole, proposal,
    enrollment, approval, Date.now(),
  ).effect).toBe("Deny");
});

it("independent authorized executor may apply", () => {
  expect(decideExecute(
    executor, proposal, enrollment, approval, Date.now(),
  ).effect).toBe("Permit");
});

it("wrong approved grade must be denied", () => {
  const changedProposal: Proposal = {
    ...proposal, proposedGrade: 10,
  };
  expect(decideExecute(
    executor, changedProposal,
    enrollment, approval, Date.now(),
  ).effect).toBe("Deny");
});

it("stale resource version must be denied", () => {
  const newerRecord: Enrollment = {
    ...enrollment, version: 15,
  };
  expect(decideExecute(
    executor, proposal, newerRecord,
    approval, Date.now(),
  ).effect).toBe("Deny");
});

it("maker cannot approve own proposal", () => {
  const submitted: Proposal = {
    ...proposal, status: "submitted",
  };
  const makerWithManagerRole: Actor = {
    ...maker,
    roles: new Set(["teacher", "academic_manager"]),
  };

  expect(decideApprove(
    makerWithManagerRole, submitted, enrollment,
  ).effect).toBe("Deny");
});
```

**Limitations:** PDP tests on object fixtures do not prove the resolver pulls approvals from trusted sources or that transaction guards are implemented; integration tests and fault injection are still required.

### 25.3. Integration tests across API and database

```text
Given: An is maker of P-77, also holding academic_manager role
When:  An calls POST /proposals/P-77/approve
Then:  PEP denies self-approval
And:   proposal does not become approved, no ApprovalCreated

Given: Binh approves P-77 per policy
When:  Binh calls POST /proposals/P-77/approve
Then:  approval records exact subject/action/resource/value/version
And:   audit logs verified checker identity

Given: Binh is both checker and holds grade_operator role
When:  Binh calls POST /proposals/P-77/apply
Then:  DSD/transaction SoD denies
And:   grade/version unchanged, no GradeCorrected event

Given: Chi is independent operator, P-77 approved
When:  Chi executes exact content
Then:  grade updates once, approval consumed
And:   audit/outbox records Applied after commit

Given: Chi gets Permit but approval is revoked before DB write
When:  transaction guard rechecks approval
Then:  grade not updated, GradeCorrected not emitted

Given: worker receives approved=true job lacking delegation
When:  worker processes
Then:  does not use broad service privileges to bypass PDP/SoD
```

## 26. Testing concurrency, secondary APIs, and policy rollouts

### 26.1. Concurrency/TOCTOU

Use test barriers to reproduce this interleaving:

```text
Request A: PDP Permit -> [barrier] -> transaction apply
Request B:                  revoke approval
Expected:                             A does not commit against policy
```

Do not rely on `sleep(100)` to "hope" for a race. Tests should inspect enrollment version, approval/proposal status, outbox, and audit. When approvals/roles reside in another service, simulate network loss right before commit.

### 26.2. Bypasses across multiple entry points

| Entry point | What must be protected |
| --- | --- |
| REST approve/apply | Separate action, separate PEP |
| GraphQL `approveCorrection`/`applyCorrection` | Resolver never calls repository directly |
| WebSocket command | Role and SoD evaluated on each message |
| Internal RPC | Actor delegation and service rights, exact action |
| Delayed worker | Approval, policy, membership remain valid |
| Batch execution | Each proposal/resource has matching approval and scope |
| Admin CLI | Do not skip SoD merely because operator is staff |
| Legacy update endpoint | Cannot change `status=applied` via generic PATCH |

### 26.3. Policy changes and caches

When an SoD rule changes, can approvals from the old policy version still be used? Define a **migration/re-review policy**. Never let one instance use an old self-approval rule while another instance blocks it. Decision caches must bind subject, action, tenant, resource, proposal/version, approval/status, and policy version; never reuse a Permit for proposal P-77 on P-88.

### 26.4. No-side-effect testing

A negative test should compare:

- Enrollment grade/version before and after.
- Proposal/approval status/revision and consumption.
- Outbox `GradeCorrected`.
- Emitted queue jobs/files/emails.
- Roles/memberships if any permission change was attempted.
- Response leaking no cross-tenant data.
- Audit recording semantically accurate Deny/Conflict, never fake Applied.

## 27. Common implementation mistakes

### 27.1. Approver is also executor due to holding two roles

Role hierarchy or two independent roles are assigned to one user, and the backend only checks per-action permissions without DSD. **Fix:** check participant IDs **per proposal** and specific action.

### 27.2. Maker self-approves via an old endpoint

A `PATCH /proposals/:id` API lets users set `status=approved`. **Fix:** dedicated state transitions, PEP in domain service, input allowlist.

### 27.3. Reusing an approval for another transaction

Approval stores only `approved=true` or amount without tenant/resource/version. **Fix:** complete binding to proposal/action/payload/target, verified at execution.

### 27.4. Trusting client-supplied approver

Request body contains `approverId=manager`. **Fix:** ID comes from verified session at approval time and controlled approval store.

### 27.5. Counting two sessions as two approvers

Quorum accepts two approvals from one user. **Fix:** distinct verified identities and SoD.

### 27.6. Executing after approval revocation

PDP uses stale cache and DB lacks guard. **Fix:** versioning/revocation and commit-time checks.

### 27.7. Worker treats service account as valid executor for any transaction

Checker can enqueue a job that runs immediately even when policy forbids checker execution. **Fix:** protect enqueue and apply; worker verifies delegation/business executor.

### 27.8. Tenant A role approves tenant B resource

Backend checks account-wide `isAcademicManager`. **Fix:** membership/assignment scoped to resource's tenant.

### 27.9. Consumed approval re-executed on retry

Missing idempotency and atomic state transitions. **Fix:** consumed flag/version, unique execution, and consistent outbox.

### 27.10. Audit records success when PDP Permits but DB rolls back

Data did not change, yet log says Applied. **Fix:** distinguish decision from outcome, reliable transaction/outbox audit.

### 27.11. Proposal content edited after approval

Maker edits the new grade after approval and executor does not check. **Fix:** immutable payload/revision, re-review on content changes.

### 27.12. Policy change restores self-approval permission

PAP lets an active maker modify SoD rules and publish. **Fix:** independent policy governance, diff review, safe rollback/revocation.

## 28. Practice exercise

A multi-tenant education platform has three actor types: `teacher`, `academic_manager`, `grade_operator`. The actions are:

```text
grade:propose_correction
grade:approve_correction
grade:apply_correction
grade:revoke_approval
grade:read_correction_history
```

Test data:

```text
Tenant A:
  course-42, enrollment-19, finalized grade 7.5, version 14
  An: teacher assigned to course 42
  Binh: academic_manager assigned to course 42
  Chi: grade_operator assigned to course 42

Proposal P-77:
  An proposes changing 7.5 -> 8.5, version 14

Tenant B:
  course-99, enrollment-90, finalized grade 9.0
```

Complete the following:

1. **Draw the state machine** for proposal and approval, labeling the canonical action on each edge.
2. **Design SSD/DSD:** compare the two-person model with the three-person model, listing which IDs must differ and at which steps.
3. **Write policies** for approve and execute covering role/assignment, tenant, state, expiry, approval binding, version, and SoD.
4. **Design schemas** for proposal, approval, and execution; protect immutable payloads and cross-tenant relationships.
5. **Write PEP/PDP** decoupling approve from execute, never accepting `approverId` or `approved` as client evidence.
6. **Design transaction guards** against revoked approvals and enrollment version changes after Permit.
7. **Design the worker** for asynchronous execution; explain how the business executor's identity differs from the service identity.
8. **Compute quorum** if two checkers are required: prevent counting the same user twice, different-role policies, and still-valid approver conditions.
9. **Write a matrix of at least 12 tests:** self-approval, checker execute, maker execute under three-person model, wrong target/tenant/value/version approvals, expiry, replay, PDP timeout, batch, and TOCTOU.
10. **Design auditing** recording maker/checker/executor, permission sources, approval revision, policy version, authorization decision, and execution outcome.

### Self-assessment question

**Scenario:** An creates a grade correction proposal to 8.5, Binh approves that exact proposal, and then Binh calls the `apply` endpoint using an account holding both `academic_manager` and `grade_operator` roles. The backend only checks "has operator role" and `approval.status="approved"`, so it applies.

**Answer:** Under the chosen **three-independent-person model**, the system violated **dynamic SoD between approval and execution**. One person holding two roles does not permit using both capabilities on the same transaction. The PEP/PDP must compare `executorId != approverId` using verified identities, verify approval binding, and preserve conditions through commit. If the product intentionally uses a different two-person model, that rule must be explicitly defined rather than inferred from roles.

## Key takeaways

**Approval and execution are two independent authorization actions.** Approval certifies that **a specific change was accepted by an authorized person**; execution decides **who may apply that change in the current state**. SoD may forbid proposers from self-approving, forbid approvers from self-executing, or require multiple approvers depending on policy. Never assume three people are always mandatory; what matters is that **personnel and action rules are explicitly defined and verifiable**.

A secure design must have **separate canonical actions, verified identities, tenant- and object-scoped permissions, approval bindings with payload/version/expiry, PEP–PDP–PIP–PAP, transaction guards against TOCTOU, idempotency, fail-closed handling, and decision/outcome auditing**. Tests must prove **zero unauthorized updates, events, or jobs**—including via REST, GraphQL, workers, and internal paths—whenever a valid `Permit` is absent.
