# Transaction Context in Context-Aware Authorization

## Learning Objectives

In an attribute-based access control (**ABAC**) system, merely knowing a user holds the `teacher`, `editor`, or `tenant_admin` role is insufficient to permit all corresponding operations. The decision also depends on the **specific transaction being requested**: which operation, on which record, for what purpose, with what impact, at which workflow stage, whether valid approval exists, and whether those details still hold when the system executes.

**Transaction context** is the set of facts about **a specific business operation and its processing state** used to evaluate and enforce authorization. It complements subject identity/roles and resource attributes, helping the system decide according to real-world circumstances rather than overly broad static permissions.

In the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module, this lesson connects **subject–action–resource–context**, RBAC, ABAC, object- and tenant-level permissions, server-side enforcement, policy management, auditing, and access-bug testing. The main example is **adjusting finalized grades** in a multi-tenant learning platform: an operation with major consequences requiring checks on the transaction, approval, and state at write time.

After this lesson, you can:

1. Explain transaction context and distinguish it from **request context**, **resource attributes**, **database transactions**, and **business workflows**.
2. Identify transaction attributes to consider: operation type, target binding, proposed values, impact level, purpose, state, deadlines, request source, approvals, and versions.
3. Design ABAC rules combining role, tenant, ownership, resource state, transaction context, and **separation of duties**.
4. Gather and verify context from trusted sources without using client-submitted claims as authorization proof.
5. Keep decisions valid until execution via transaction guards, concurrency checks, idempotency, and **fail closed** mechanisms.
6. Test altering transaction parameters, reusing another transaction's approval, delayed jobs, cross-tenant access, or state mutations after check time.

## 1. What Is Transaction Context?

A request can be modeled as:

```text
authorize(subject, action, resource, context) -> Permit | Deny

subject  : who is requesting, valid roles and membership
action   : business operation to execute
resource : specific target object affected
context  : additional conditions for making the decision
```

**Transaction context** is the part of context describing **this execution of the action**, potentially including proposed change details, related values, completed steps, and active guarantees. Transaction context values do not replace subject or resource; they enable more accurate policy decisions.

For example, instructor An holds the `teacher` role in tenant A and is authorized to grade course `course-42`. Two requests sharing the same subject, high-level action, and resource can require different outcomes:

| Case | Transaction Context | Illustrative Outcome |
| --- | --- | --- |
| Entering grades while grading period is open | Scores unfinalized, assigned instructor, routine grading operation | May `Permit` |
| Editing grades **after finalization** | Grades published, no change approval | `Deny` |
| Editing finalized grades with approved proposal | Right proposer, independent reviewer, unexpired approval matching grade value | May `Permit` |
| Trying to use approval for grade 8.5 to set grade 10 | Proposed value mismatches approval | `Deny` |
| Valid approval yet course belongs to another tenant | Tenant/resource mismatch | `Deny` |
| Approval revoked just as the system prepares to write | Transaction context no longer valid | Must not commit per policy |

These rules are **business examples for practicing authorization**, not universal regulations for every school. A product may have different grade-editing policies, yet whatever conditions are chosen must be clearly stated and reliably enforced.

## 2. Distinguishing Three Confused Meanings of “Transaction”

| Term | Meaning | Role in Authorization |
| --- | --- | --- |
| **Business transaction** | A complete business task, such as approving a refund or adjusting a grade | Defines action, affected data, executor, approver, and consequences |
| **Transaction context** | Attributes of *this execution* of a business transaction | ABAC inputs: state, values, justification, deadlines, approvals, versions |
| **Database transaction** | Storage mechanism grouping reads/writes with DB consistency/atomicity | Helps ensure permission conditions remain valid at commit; does not itself define who has permission |

A database transaction can commit with impeccable ACID semantics yet still be **unauthorized** if the application lets an unauthorized role alter grades. Conversely, a PDP can legitimately return `Permit` at check time, yet the subsequent write is **no longer valid** because an approval or role was revoked.

Therefore both are needed:

1. **ABAC/PDP:** determines whether the transaction is permitted under policy.
2. **PEP and transaction guards:** guarantee that only authorized changes actually persist and trigger side effects.

### Transaction Context Differs from Request Context

Request context typically carries technical processing info such as trace ID, HTTP method, route, session, or IP. Transaction context focuses on **the business meaning and state**, such as `gradeCorrectionId`, new grade value, approval, and validity window. They may reside in the same code object, yet **do not share the same trust provenance or semantics**.

For example, an `X-Request-Id` header helps tracing; it **does not** prove a teacher may edit grades. An `approvalId` in a body is a **reference** to an approval; the ID string itself does not prove that approval is valid.

## 3. What Belongs in Transaction Context?

Every attribute must have **clear meaning and trusted provenance**. There is no need to cram every fact into every decision.

| Attribute Group | Examples | Why Does It Affect Authorization? |
| --- | --- | --- |
| **Operation type** | `grade:correct_finalized`, `report:export`, `course:publish` | Operations differ in sensitivity and workflow |
| **Target binding** | `enrollmentId`, `courseId`, `tenantId`, version | Prevent using one object's approval or permission for another |
| **Proposed change** | Old/new grade, modified fields, exported row count | Assess impact and ensure match with what was approved |
| **Workflow state** | `draft`, `submitted`, `approved`, `executed`, `revoked` | Permit actions only in valid stages |
| **Approval evidence** | Independent approval, approver, scope, expiry | Prevent self-approval or repurposing approvals |
| **Time** | Server time, submission deadline, edit cutoff, approval TTL | Permissions may be valid only within a time window |
| **Purpose/justification** | Request reason, ticket ID, case ID | Supports controls and auditing; must be verified when required |
| **Channel & assurance** | Session with recent MFA, transaction origin, workload identity | Can elevate auth requirements for sensitive actions |
| **Risk/impact** | Object count, sensitive data, magnitude of change | Triggers approval conditions or operation limits |
| **Execution state** | Idempotency key, attempt, version, committed status | Prevents duplicate execution and stale decisions |

**Decision-making attributes and operational metadata can differ.** For example, a trace ID links logs; never grant access based on a trace ID existing. An idempotency key handles retries, yet **is not authorization evidence**.

## 4. Why Role and Resource Alone Are Insufficient

Suppose an instructor holds `grade:correct_finalized` by role in tenant A. That right may require extra conditions:

```text
Permit if:
  actor is the teacher assigned to the course
  AND enrollment belongs to actor's tenant
  AND grade is currently finalized
  AND correction request is valid and unexecuted
  AND edit content matches the approved proposal
  AND approver is authorized and independent from proposer
  AND approval is approved, unrevoked, and unexpired
  AND resource version has not changed beyond allowed bounds
Otherwise: Deny or safe error
```

A role only answers **who may participate in this category of operation**. Transaction context answers **whether the current execution satisfies the specific conditions**.

### Another Example: Tuition Refunds

A staff member may hold `refund:request`, yet refund amount, recipient account, approver, and payment state vary per transaction. An illustrative policy:

| Transaction | Context | Potentially Different Requirements |
| --- | --- | --- |
| Small refund via standard workflow | Payment belongs to tenant, refund does not exceed remaining refundable amount | Assigned handler has permission within limits |
| High-value refund | `amountMinorUnits` exceeds internal threshold | Requires approval or stronger MFA/role |
| Changing payout account | Alters beneficiary object | Separate action; never fold into “edit note” |
| Second refund | Original transaction already partially/fully refunded | Must check balance and state inside transaction |

Exact thresholds depend on product policy. When storing money, use **smallest integer minor units or exact decimals**, verifying currency and exchange rates from trusted sources; never compare unnormalized client-sent floats to make access decisions.

## 5. Transaction-Context Decisions Must Bind to the Exact Target

An approval may carry a valid signature yet still be **invalid for the transaction under evaluation**.

Suppose the system holds:

```text
Approval A-77:
  proposalId: correction-77
  tenantId: tenant-A
  enrollmentId: enrollment-42
  approvedGrade: 8.5
  baseVersion: 14
  requesterId: teacher-17
  approverId: academic-manager-9
  status: approved
  expiresAt: 2026-12-02T00:00:00Z
```

An attacker must not use `A-77` for:

- `enrollment-43` or resources in tenant B;
- new grade `10` instead of `8.5`;
- a different proposal with another `proposalId`;
- `enrollment-42` after its data moved from version 14 to version 15 when policy requires re-approval;
- an already-executed transaction or an expired/revoked approval.

**Binding is a core requirement.** Checking only `approval.status == approved` without binding the approval to actor, action, object, proposed change, and version is an authorization flaw.

### “Has a Reason” Differs from “Verified Reason”

A proposer might enter `reason="Discovered grading typo"`. The server can validate format, non-emptiness, and log it in audits. However, **a client-written reason string does not prove the event actually occurred**.

If policy requires verifying a legitimate justification, rely on review status from an authorized party, a verified ticket/case, or a trusted workflow. Never write `if (req.body.reason) return Permit` for high-privilege actions.

## 6. Transaction Context Varies Across Workflow Stages

The same proposal can pass through multiple stages; each step requires its own action and conditions.

```mermaid
flowchart TD
    A[Proposer creates correction] --> B[Submitted]
    B --> C{Authorized independent reviewer?}
    C -->|No| R[Rejected / Denied]
    C -->|Yes| D[Approved with scope, version, expiry]
    D --> E{Executor still authorized and context valid?}
    E -->|No| F[Expired / Revoked / Conflict]
    E -->|Yes| G[Execute with transaction guard]
    G --> H[Applied + write audit and outbox]
    H --> I[Prevent re-execution]
```

Actions may include:

| Business Step | Canonical Action | Context to Check |
| --- | --- | --- |
| Create proposal | `grade:propose_correction` | Actor assigned to course, record finalized, valid reason |
| Approve | `grade:approve_correction` | Authorized reviewer, **distinct from proposer**, proposal still submitted |
| Execute | `grade:correct_finalized` | Authorized actor, valid approval, matching content and version |
| Cancel proposal | `grade:cancel_correction` | Allowed requester/role, cancellable state |
| Revoke approval | `grade:revoke_approval` | Sufficiently privileged reviewer/admin, unexecuted per rules |
| Read history | `grade:read_correction_history` | Sensitive-data read permission and tenant/course scope |

Never lump all steps into a single `grade:update` action. **Being proposed does not mean approved; being approved does not mean arbitrary content may execute.**

### Separation of Duties (SoD)

Suppose policy mandates an independent reviewer:

```text
approverId != requesterId
AND approver was granted grade:approve_correction
AND approval binds to proposal/resource/tenant/value/version
```

Checking `approverId != requesterId` is meaningful only when **both people's IDs are authenticated**; never trust an `approverId` supplied by the proposer. The reviewer's role/authority must be verified **at the moment of performing the approval action**. Depending on risk, policy may require the reviewer's authority to still hold when the approval is consumed.

Senior roles in an RBAC hierarchy must not automatically bypass SoD rules. One person holding both roles is still forbidden from self-approving their own proposal when policy prohibits it.

## 7. Where Is Transaction Context Collected From?

A useful transaction context separates **proposed inputs** from **verified facts**.

| Attribute | Can Client Provide It? | Trusted Source for Decisions |
| --- | --- | --- |
| `enrollmentId`, `proposalId` | Yes, as reference identifiers | Backend verifies target object and relationships |
| New grade `proposedGrade` | Yes, as **proposed** value | Runtime validation and matching against authoritative approval |
| Edit reason `reason` | Yes, as requester's claim | Review/ticket if policy requires verification |
| `actorId`, role, membership | Must not self-attest | Authenticated session and IAM/membership |
| Enrollment's tenant | Must not self-attest | Resource repository/source of truth |
| Prior grade, status, version | Must not self-attest | Current backend record |
| `approval.status`, approver | Client specifies approval ID only | Authoritative approval service/workflow |
| Timestamps and lifetimes | Client may display only | Server clock, reliably stored expiry |
| MFA status | Must not self-attest | Verified authentication/session service |
| Risk level | Client never decides | Risk engine or governed backend rules |
| Policy version | Client cannot choose | Active PAP/PDP |
| Trace/correlation ID | May come from client, needs sanitization | Tracing only; never proves permission |

### Trust Boundary: Do Not Let Payloads “Poison” Context

Dangerous request:

```http
POST /api/grade-corrections/correction-77/apply
Content-Type: application/json

{
  "enrollmentId": "enrollment-42",
  "proposedGrade": 10,
  "tenantId": "tenant-A",
  "approverId": "academic-manager-9",
  "approved": true,
  "mfaVerified": true
}
```

Fields `approved`, `approverId`, `tenantId`, and `mfaVerified` in the body **are not evidence**. The backend should accept only legitimately permitted inputs, such as `proposalId` and the intended value after validation; then load the approval and enrollment from trusted sources.

**Attribute trust** demands verifying provenance, authority, integrity, validity period, scope, and binding. Signed data or data arriving over an internal network still needs appropriate semantics and authority.

## 8. PEP, PDP, PIP, and PAP in Sensitive Transactions

| Component | Responsibility for Transaction Context |
| --- | --- |
| **PEP — Policy Enforcement Point** | Fixes canonical action, routes through decision, guards write/download points, applies obligations |
| **PDP — Policy Decision Point** | Evaluates rules over subject–action–resource–transaction context |
| **PIP — Policy Information Point** | Supplies membership, resource state, approval, deadlines, and trusted attributes |
| **PAP — Policy Administration Point** | Manages rules, thresholds, SoD, versions, and policy approval workflows |

Conceptual flow:

```mermaid
sequenceDiagram
    participant U as Instructor
    participant P as API / PEP
    participant I as PIP: membership + approval + DB
    participant D as PDP
    participant S as Domain service / DB
    U->>P: Request executing correction-77
    P->>P: Authenticate and fix action
    P->>I: Load enrollment, proposal, approval, role
    I-->>P: Versioned trusted data
    P->>D: subject, action, resource, transaction context
    alt Valid Permit
        D-->>P: Permit + constraints
        P->>S: Commit with guard and idempotency
        S-->>P: Applied or Conflict/Denied
        P-->>U: Execution outcome
    else Deny or missing trusted data
        D-->>P: Deny / Indeterminate
        P-->>U: Denial or safe error
    end
```

The PDP can run in-process with the API or as a separate service. What matters is not microservice count, but that **accurate, current attributes are used in the right places** and **no execution path bypasses the PEP**.

## 9. TypeScript Example: Verified Data Model

We use an illustrative rule set:

- Executor is a `teacher` assigned to the course in the matching tenant.
- Enrollment has a finalized grade and remains within the illustrative adjustment window (48 hours).
- Proposal/approval is tightly bound to **requester, exact enrollment, tenant, new grade, and original version**.
- Independent reviewer, approval currently valid and unrevoked.
- Disallow writing if state changes prior to commit.

### 9.1. Types

```ts
type VerifiedActor = {
  userId: string;                 // From authenticated session.
  tenantId: string;               // Verified membership in this tenant.
  roles: ReadonlySet<"teacher" | "viewer" | "academic_manager">;
  assignedCourseIds: ReadonlySet<string>;
};

type Enrollment = {
  id: string;
  tenantId: string;
  courseId: string;
  studentId: string;
  grade: number;
  gradeState: "draft" | "finalized";
  finalizedAtMs: number;
  version: number;
};

type CorrectionApproval = {
  id: string;
  proposalId: string;
  enrollmentId: string;
  tenantId: string;
  requesterId: string;
  approverId: string;
  proposedGrade: number;
  baseEnrollmentVersion: number;
  status: "submitted" | "approved" | "revoked" | "applied";
  expiresAtMs: number;
  revision: number;
};

type VerifiedCorrectionContext = {
  kind: "grade:correct_finalized";
  tenantId: string;
  proposalId: string;
  proposedGrade: number;
  validatedReasonPresent: boolean;
  evaluatedAtMs: number;         // Server clock.
  approval: CorrectionApproval;   // Backend verified source and binding.
};

type Decision =
  | { effect: "Permit" }
  | { effect: "Deny"; reason: string };
```

Here `VerifiedCorrectionContext` is a **type/contract**. A type name does not guarantee trust; only authenticated layers, repositories, and verified resolvers may construct data with this meaning.

### 9.2. Resolver Building Trusted Context

```ts
// Repositories, context, and parse helpers are illustrative interfaces.
// Client input is treated strictly as a proposal, not evidence.
async function resolveCorrection(
  actor: VerifiedActor,
  proposalId: string,
  proposedGrade: number,
): Promise<{
  enrollment: Enrollment;
  context: VerifiedCorrectionContext;
} | null> {
  const proposal = await correctionRepository.findById(proposalId);
  if (!proposal) return null;

  const enrollment = await enrollmentRepository.findById(
    proposal.enrollmentId,
  );
  if (!enrollment) return null;

  // Binding prevents reusing proposal in another tenant or resource.
  if (
    proposal.tenantId !== enrollment.tenantId ||
    enrollment.tenantId !== actor.tenantId ||
    proposal.requesterId !== actor.userId
  ) {
    return null;
  }

  // Proposal must be immutable once submitted for review; never apply approval
  // to a different grade or changed resource version.
  if (
    proposal.proposedGrade !== proposedGrade ||
    proposal.baseEnrollmentVersion !== enrollment.version
  ) {
    return null;
  }

  const approval = await approvalRepository.findByProposalId(proposalId);
  if (!approval) return null;

  // Reject approvals not belonging to this proposal/resource/tenant.
  if (
    approval.proposalId !== proposalId ||
    approval.enrollmentId !== enrollment.id ||
    approval.tenantId !== enrollment.tenantId ||
    approval.requesterId !== proposal.requesterId ||
    approval.proposedGrade !== proposal.proposedGrade ||
    approval.baseEnrollmentVersion !== proposal.baseEnrollmentVersion
  ) {
    return null;
  }

  return {
    enrollment,
    context: {
      kind: "grade:correct_finalized",
      tenantId: enrollment.tenantId,
      proposalId,
      proposedGrade,              // Already checked by runtime validation.
      validatedReasonPresent: proposal.reason.trim().length > 0,
      evaluatedAtMs: Date.now(),
      approval,
    },
  };
}
```

The resolver assumes backend sources are **authoritative and write-protected**, and `approvalRepository` never returns client-modifiable values. On connection errors, callers of the resolver must distinguish technical faults from “not found” to return errors and audit properly. Never catch a PIP exception and synthesize an `approved` approval.

**Additional security design:** the resolver matches the proposal's grade/version against the request, enrollment, and approval. Real systems must protect proposals from edits after approval (immutable proposals or a hash of approved content) and check the proposal's lifecycle state. Never allow editing an approved proposal without cancelling/re-approving.

## 10. PDP: Evaluating Role, Resource, and Transaction Context

### 10.1. Code-Level Rules

```ts
const CORRECTION_WINDOW_MS = 48 * 60 * 60 * 1000;

function decideCorrection(
  actor: VerifiedActor,
  enrollment: Enrollment,
  ctx: VerifiedCorrectionContext,
): Decision {
  if (actor.tenantId !== enrollment.tenantId ||
      ctx.tenantId !== enrollment.tenantId) {
    return { effect: "Deny", reason: "WRONG_TENANT" };
  }

  if (!actor.roles.has("teacher") ||
      !actor.assignedCourseIds.has(enrollment.courseId)) {
    return { effect: "Deny", reason: "NOT_ASSIGNED_TEACHER" };
  }

  if (enrollment.gradeState !== "finalized") {
    return { effect: "Deny", reason: "INVALID_GRADE_STATE" };
  }

  const elapsedMs = ctx.evaluatedAtMs - enrollment.finalizedAtMs;
  if (elapsedMs < 0 || elapsedMs > CORRECTION_WINDOW_MS) {
    return { effect: "Deny", reason: "CORRECTION_WINDOW_CLOSED" };
  }

  if (!Number.isFinite(ctx.proposedGrade) ||
      ctx.proposedGrade < 0 || ctx.proposedGrade > 10 ||
      !ctx.validatedReasonPresent) {
    return { effect: "Deny", reason: "INVALID_CHANGE" };
  }

  const a = ctx.approval;
  if (a.status !== "approved" ||
      a.tenantId !== enrollment.tenantId ||
      a.enrollmentId !== enrollment.id ||
      a.proposalId !== ctx.proposalId ||
      a.requesterId !== actor.userId ||
      a.approverId === actor.userId ||
      a.proposedGrade !== ctx.proposedGrade ||
      a.baseEnrollmentVersion !== enrollment.version ||
      ctx.evaluatedAtMs >= a.expiresAtMs) {
    return { effect: "Deny", reason: "APPROVAL_NOT_APPLICABLE" };
  }

  return { effect: "Permit" };
}
```

`decideCorrection` is an **illustrative PDP**, performing no data loading or grade writes. Trusted-source checks reside in the resolver and approval-creation flow. `a.approverId !== actor.userId` only blocks ID-based *self-approval*; the system must ensure **the approver was authenticated and held `grade:approve_correction`** when issuing the approval, not merely storing an arbitrary `approverId` string.

The 48-hour limit and 0–10 grading scale are **exercise sample rules**, not universal education-sector standards. Time bounds, grade data types, and business exceptions must come from approved policies.

### 10.2. Why Are Both Approval and Version Needed?

Suppose an approval exists to change `enrollment-42` from 7.5 to 8.5 at version 14. If another teacher already updated it to 9 at version 15, applying the old approval without re-checking could **overwrite the newer decision**.

Binding `baseEnrollmentVersion` to the current version ensures the request must **be reconsidered** when underlying data changes. Likewise, the approval must bind to the **exact new grade value** so it cannot act as a blanket permission to “set any grade.”

## 11. PEP: Server-Side Enforcement and Write-Time Guards

The handler must never trust an `approved` flag from the request. It fixes action `grade:correct_finalized`, loads the actor with right-tenant membership, builds context from the backend, calls the PDP, and gates before writing.

```ts
// req/res, repo, parse, and audit interfaces are illustrative.
async function applyGradeCorrection(
  req: RequestContext,
  res: ResponseContext,
) {
  const actor = await principalService.requireVerifiedActor(
    req,
    req.trustedTenantContext.tenantId,
  );
  if (!actor) return res.sendStatus(401);

  const command = parseGradeCorrectionCommand(req.body);
  // Accept only proposalId and proposedGrade per schema.
  // Reject approved, approverId, tenantId, role from body.
  if (!command.ok) return res.sendStatus(400);

  let resolved;
  try {
    resolved = await resolveCorrection(
      actor,
      command.value.proposalId,
      command.value.proposedGrade,
    );
  } catch {
    await auditAuthzUnavailable(req, "CONTEXT_SOURCE_UNAVAILABLE");
    return res.sendStatus(503);
  }

  if (!resolved) return res.sendStatus(404);
  const { enrollment, context } = resolved;

  const decision = decideCorrection(actor, enrollment, context);
  if (decision.effect !== "Permit") {
    await auditAuthzDenied(req, "grade:correct_finalized", decision);
    return res.sendStatus(403);
  }

  // Mandatory contract: transaction/guard must re-verify:
  // - actor still has membership, role, and course assignment;
  // - proposal + approval still match tenant, resource, value,
  //   independent approver, expiry, and not revoked/consumed;
  // - enrollment has not changed version, state, or edit deadline;
  // - idempotency and states prevent double execution.
  const outcome = await gradeRepository.applyCorrectionWithGuards({
    actorId: actor.userId,
    tenantId: actor.tenantId,
    action: "grade:correct_finalized",
    enrollmentId: enrollment.id,
    proposalId: context.proposalId,
    approvalRevision: context.approval.revision,
    expectedEnrollmentVersion: enrollment.version,
    proposedGrade: context.proposedGrade,
    expectedApprovalId: context.approval.id,
  });

  if (outcome === "forbidden") return res.sendStatus(403);
  if (outcome === "conflict") return res.sendStatus(409);
  if (outcome !== "applied") return res.sendStatus(503);

  await auditCorrectionApplied(req, enrollment.id, context.proposalId);
  return res.sendStatus(204);
}
```

**Limitations of the example:** repository, parser, audit, and service functions are illustrative interfaces. Naming something `applyCorrectionWithGuards` and passing `approvalRevision` **does not magically make it safe**. The repository must implement these checks inside a transaction or equivalent consistency mechanism with well-defined guarantees. If approvals live in a separate database/service, design cross-system consistency (revisions/leases/atomic “consumed” states, or controlled commit workflows), rather than hoping a remote read stays true.

Another design can cleanly separate `propose`, `approve`, and `apply`; the principle remains constant: **every sensitive action must be checked along its own execution path**.

### Do Not Trust Frontend State

A UI may display “Approved” and enable an “Apply” button. That aids UX, **not server-side security**. A user can issue HTTP requests directly from a script with a different proposal/approval ID or altered `proposedGrade`.

## 12. TOCTOU: Transaction Context Changing Between Check and Commit

Example race condition:

```text
t0: Enrollment version 14, correction approved, teacher still authorized.
t1: PDP returns Permit for grade:correct_finalized.
t2: Admin revokes teacher or reviewer revokes approval.
t3: Another request updates enrollment to version 15.
t4: Original request attempts to write grade and emit GradeCorrected.
```

If the PEP only checks at `t1`, the decision may already be stale by `t4`. This is **time-of-check/time-of-use (TOCTOU)**.

Partial SQL guard on the resource:

```sql
UPDATE enrollments
SET grade = :approved_grade,
    version = version + 1
WHERE id = :enrollment_id
  AND tenant_id = :trusted_tenant_id
  AND grade_state = 'finalized'
  AND version = :approved_base_version;
```

This statement **does not check** approval, role, assignment, or deadlines. Those conditions must be enforced within the same consistency boundary at write time. For example, when sources share a database, use a transaction with appropriate locking/versioning and bind the approval record; across separate sources, establish explicit validity contracts.

### Three Essential Conditions at Commit Time

1. **Authorization remains valid:** actor, role, tenant, approval, and conditional facts have not been revoked/changed per validity rules.
2. **Business invariants remain valid:** resource in right state, amounts/grades within bounds, approval not used twice.
3. **Atomic/observable operation:** grade and proposal/approval state persist consistently; success events and audits are never emitted if the transaction fails to commit.

A `Permit` is not a guarantee the request will succeed. The transaction may fail due to optimistic locking, approval revocation, or changed business state; audits must record **Permit + Conflict/Denied**, never falsely recording Applied.

## 13. Idempotency, Retries, and Preventing Duplicate Execution

Sensitive business transactions are prone to duplication from timeouts, client retries, queue redeliveries, or lost responses. **Idempotency** ensures a single business operation does not execute twice unintentionally.

### Using Idempotency Keys Properly

Example:

```text
idempotencyKey = "correction-77:apply"
binding:
  actorId = teacher-17
  tenantId = tenant-A
  action = grade:correct_finalized
  proposalId = correction-77
  approvedInputDigest = hash(grade + resource + proposal version)
```

The backend records the outcome/transaction ID keyed by the key and its binding. If the same key arrives again with a **different payload**, reject it as a conflict or per contract—never treat it as a newly permitted application.

Notes:

- **Idempotency does not prove authorization.** An unauthorized caller cannot supply someone else's idempotency key to borrow permissions.
- On retry after permissions are revoked, do not re-run the operation; if returning prior status, that response must also obey transaction-viewing permissions.
- For workers, redelivery after commit must not emit duplicate events or apply the grade change twice.
- If policy requires single-use approvals, the `applied/consumed` state must transition atomically with the outcome.

A system may choose to “return the already-committed outcome” for valid retries, yet **never treat a retry as a fresh execution bypassing the PEP**.

## 14. Multi-Tenant, Multi-Object, and Bulk Transactions

A transaction context can span **multiple resources**. For instance, an instructor executes `grade:bulk_finalize` across 30 enrollments in a course. You cannot check role on only the first row and assume all rows qualify.

### Handling Batch/Bulk Operations

| Issue | Required Condition |
| --- | --- |
| One enrollment belongs to tenant B | Must not be modified under tenant A's rights |
| One enrollment locked, another still draft | Policy applies per object unless explicit bulk rules dictate otherwise |
| User not assigned to one course in the batch | Permissions from another course must not carry over |
| `gradePublished` field could change | Must evaluate the distinct action or granted bulk constraints |
| Partial batch failure | All-or-nothing vs per-item outcomes contract must be defined |
| Bulk updates may emit many events | Per-object audits/events or aggregate transaction with clear scope |

For all-or-nothing operations, commit only when **all** required conditions succeed. For per-item outcomes, evaluate each item independently and avoid leaking out-of-scope resource existence in responses.

### Tenant Context Must Stay Consistent End-to-End

```text
subject tenant: A
resource tenant: B
approval tenant: A
job payload tenant: A
```

Even though approval and job both state tenant A, the real resource belongs to B. **Never pick A by majority vote.** Authoritative resource tenant and membership/approval scope must agree, or the operation is denied.

When creating new resources, the target may be a **virtual resource/collection** rather than an existing record; creation rights must be determined on a trusted parent/tenant, and new owner/tenant fields must be server-assigned or verified.

## 15. Transaction Context in Workers and Internal Services

Background tasks can execute **long after the initial request was permitted**:

```text
09:00: An requests tenant A report export; policy Permits.
09:05: An's role is revoked.
09:10: Worker begins querying using a service account.
```

If the worker merely reads `isAuthorized=true` from a queue and exports all data, a highly privileged service becomes a **confused deputy**.

Choose and enforce one of these models:

1. **Re-evaluate when the worker runs:** verify actor, action, dataset, tenant, field list, and current permission status.
2. **Bounded delegation/capability:** valid issuer, bound to actor/action/resource/tenant/payload, clear TTL and revocation rules.
3. **Cancel tasks on permission changes:** if sensitive tasks must not run after revocation, the worker must halt or divert to investigation.
4. **Re-evaluate at download time:** generated files are separate resources; `report:download` does not automatically derive from `report:export`.

A worker's transaction context should reference **the proposal/transaction ID, delegated actor, tenant, approved dataset, and timestamp**. Never rely solely on a broad service credential or a boolean flag inside a message.

### Delegation Differs from “Running as Admin”

A service may need database privileges to perform work, yet those infrastructure rights must never be used to cross the requester's business boundaries. The worker must preserve **delegation provenance** and enforce exact scope when querying and generating output.

## 16. Risk Context and Step-Up: Supplementary Conditions, Not Shortcuts

Transactions can carry different risk levels depending on timing, device, channel, or blast radius. Policy can require:

- **Recent MFA/step-up** when exporting sensitive data or modifying many results at once.
- **Additional approval** when transaction value or scope exceeds internal thresholds.
- **Block or review** when the risk engine detects anomalies.
- **Channel restrictions** or managed device requirements for special actions.
- **Rate limits** when operation frequency exceeds allowed bounds.

These signals likewise require **attribute trust**:

| Signal | Source to Use | Untrusted Source |
| --- | --- | --- |
| Recent MFA | Verified session/IdP with completion timestamp | Client-sent `mfaVerified=true` |
| Device posture | Authoritative management/attestation system | User-Agent or device name |
| Source IP | Normalized trusted proxy chain/connection context | Arbitrary forwarded headers |
| Risk score | Versioned/contracted risk assessment service | Client-sent `risk=low` |
| Impact magnitude | Backend-normalized stats/values for the transaction | Relying solely on body-declared record counts |

**Low risk does not create new permissions.** Someone lacking `report:export` is still denied even on a trusted device with fresh MFA. Step-up raises assurance for an already-authorized action; **it does not replace RBAC/ABAC/object/tenant checks**.

Risk signals are imperfect; policies must specify how to handle unavailable, stale, or low-confidence signals, avoiding assuming “low risk” and opening access.

## 17. Fail Closed, Missing Data, and Context Errors

Transaction-based policies often depend on multiple sources. Common failures:

| Condition | Determinable Outcome | Safe Behavior |
| --- | --- | --- |
| Actor lacks required role | Explicit `Deny` | Do not execute |
| Approval belongs to another transaction | `Deny` | Do not use misbound approval |
| Approval expired/revoked | `Deny` | Do not execute |
| Unable to load approval due to timeout | Indeterminate | Halt, return appropriate service error |
| Unable to load resource status/version | Missing essential data | Never guess favorable state |
| Mandatory risk/MFA signal unavailable | Condition unproven | Do not bypass requirement |
| Policy engine `NotApplicable` or `Indeterminate` | No valid Permit | Never convert to Allow |
| Write guard/transaction fails | Prior Permit no longer sufficient | Do not commit or emit success event |

Anti-patterns:

```ts
// WRONG: PIP error turned into a valid approval.
const approval = await loadApproval(id)
  .catch(() => ({ status: "approved" }));

// WRONG: checking only exact Deny; undefined becomes Allow.
if (decision?.effect !== "Deny") {
  await applySensitiveTransaction();
}

// WRONG: trusting client result instead of workflow.
const isApproved = req.body.approved === true;
```

When context cannot be evaluated, respond with `503`; when evaluated and unauthorized, `403`; when concealing cross-tenant existence, `404`. **Fail closed is about never executing unauthorized operations**, not forcing every failure to use the same HTTP status.

## 18. Auditing: Separating Decisions from Actual Execution

A good audit record links **the business transaction, authorization data sources, PDP decision, and commit outcome**.

```json
{
  "timestamp": "2026-11-28T09:30:00Z",
  "actorId": "teacher-17",
  "tenantId": "tenant-A",
  "action": "grade:correct_finalized",
  "resourceType": "enrollment",
  "resourceId": "enrollment-42",
  "transactionId": "correction-77",
  "approvalId": "approval-77",
  "approvalRevision": 4,
  "resourceVersion": 14,
  "policyVersion": "grade-correction-v3",
  "authorizationDecision": "Permit",
  "executionOutcome": "Conflict",
  "reasonCode": "APPROVAL_REVOKED",
  "traceId": "req-abc123"
}
```

This is an example, not a standard schema. If the PDP permitted yet the transaction detected that the approval was revoked before write, record **Permit + Conflict/Denied**, never “grade edited.”

Record:

- Actor and approver using trusted identifiers.
- Canonical action and **object/tenant**.
- Transaction/proposal/approval IDs, versions, and key states.
- Policy version, decision, reason code, and execution outcome.
- Idempotency/retry metadata if needed, without logging secrets.
- Trace/correlation IDs linking API, worker, database, and outbox.

**Do not automatically dump old/new grades, personal details, access tokens, secrets, or full payloads** into general logs. When grade-change proof is required, use an audit store with strict access controls, integrity protection, and appropriate retention. If mandatory auditing is a policy **obligation**, ensure durable persistence before announcing success (e.g., transaction/outbox) or halt per policy.

## 19. Common Mistakes with Transaction Context

### 19.1. Checking Role Only, Ignoring Transaction Conditions

A teacher has `grade:correct_finalized`, so the API lets them edit any locked grade without approval. **Fix:** check workflow, approval, change content, tenant, state, and deadlines.

### 19.2. Trusting `approved=true` from Body or Queue

Clients/jobs can self-declare approval. **Fix:** fetch approval from the authoritative workflow source and verify bindings.

### 19.3. Binding Approval Only to Resource ID, Not Proposed Value

An approval to adjust to 8.5 is reused to write 10. **Fix:** bind approval to proposal, changed values/fields, version, and actor/action per policy.

### 19.4. Proposer Self-Approving

The API checks only that `approverId` is present without authenticating the reviewer or comparing against the requester. **Fix:** enforce SoD on the approval action and when consuming evidence.

### 19.5. Using Tenant A Roles in Tenant B

Actor holds teacher membership in A, while the correction belongs to B. **Fix:** verify actor, resource, proposal, and approval all match the right tenant.

### 19.6. Classifying “Small Transactions” from Client Numbers

Client sends `amount=0` to slip under a threshold while DB owes a different amount. **Fix:** normalize and compute affected amounts from authoritative business data using consistent currency/units.

### 19.7. Using Expired or Revoked Approvals

PDP/PEP use overly stale caches. **Fix:** versioning, TTLs, invalidation, and write-time guards.

### 19.8. One Approval, Multiple Writes

Retries or queue redeliveries create duplicate transactions. **Fix:** idempotency binding and atomic `consumed/applied` state updates.

### 19.9. PEP Placed Only at Workflow Start

Proposal-creation API checks permissions, while approve/apply APIs skip checks. **Fix:** every sensitive action needs its own PEP, including workers and internal RPCs.

### 19.10. Reporting Success Before Commit or Side Effects Running Before Checks

An event is published before the transaction guard notices the role was revoked. **Fix:** reliable transaction/outbox patterns; never announce Applied before commit.

### 19.11. Confusing Risk Context with Permission

Good MFA/risk score is used to waive missing business permissions. **Fix:** valid role/action/object/tenant must pass first; risk only adds conditions.

### 19.12. Skipping Denials on Part of a Batch

A batch is authorized off its first element and applied to all items. **Fix:** per-item or all-or-nothing policy checking every object's scope.

## 20. Conditional Transaction Testing Matrix

Assume the example policy from sections 9–11, with `correction-77` belonging to `enrollment-42` in tenant A.

| Subject | Transaction Context | Expected |
| --- | --- | --- |
| Assigned teacher in A | Finalized enrollment, valid approval, matching grade/version, within 48h | May `Permit` |
| Viewer in A | Valid context and approval yet lacks teacher role | `Deny` |
| Unassigned teacher in A | Different course | `Deny` |
| Teacher in A | Enrollment belongs to tenant B | `Deny` |
| Teacher in A | Approval belonging to a different enrollment | `Deny` |
| Teacher in A | Approval for 8.5, request sends 10 | `Deny` |
| Teacher in A | Approval self-approved by actor | `Deny` |
| Teacher in A | Approval revoked/expired | `Deny` |
| Teacher in A | Enrollment version changed | `Deny`/`Conflict` |
| Teacher in A | 48h window closed | `Deny` |
| Teacher in A | Approval PIP timeout | Do not execute; return appropriate service error |
| Teacher in A | Retry with same key after applied | Do not write a second time |
| Teacher in A | Retry with same key yet different payload | Conflict/reject, no write |
| Teacher in A | Role revoked between PDP and commit | Guard does not commit violating policy |
| Tenant A admin | Submits correction for tenant B | Cannot use A's role in B |
| Worker service account | Queue message `isAuthorized=true` without valid delegation | Never mutate data using service privileges |

### 20.1. PDP Unit Tests

```ts
const permit = decideCorrection(validTeacher, finalizedRecord, validCtx);
expect(permit.effect).toBe("Permit");

const changedGrade = {
  ...validCtx,
  proposedGrade: 10,
};
expect(
  decideCorrection(validTeacher, finalizedRecord, changedGrade).effect,
).toBe("Deny");

const selfApproved = {
  ...validCtx,
  approval: { ...validCtx.approval, approverId: validTeacher.userId },
};
expect(
  decideCorrection(validTeacher, finalizedRecord, selfApproved).effect,
).toBe("Deny");

const revoked = {
  ...validCtx,
  approval: { ...validCtx.approval, status: "revoked" as const },
};
expect(
  decideCorrection(validTeacher, finalizedRecord, revoked).effect,
).toBe("Deny");
```

Variables are **illustrative fixtures**; build fixtures covering all tenant, approval, resource, role, and timestamp attributes. PDP tests do not replace testing context loading and transaction guards.

### 20.2. Integration Tests with Fault Injection

```text
Given: Assigned teacher in tenant A, correction-77 approved
When:  Teacher calls POST /grade-corrections/correction-77/apply
Then:  server uses action grade:correct_finalized
And:   only the authorized enrollment, grade, and state change
And:   audit/outbox reflect Applied

Given: correction-77 approved only for grade 8.5
When:  client sends proposedGrade=10 and approved=true
Then:  backend distrusts approved flag in body
And:   denies because content mismatches approval
And:   enrollment remains unchanged

Given: PDP returned Permit at version 14
When:  approval is revoked before write time
Then:  transaction guard denies or reports conflict
And:   no GradeCorrected event is emitted

Given: a worker redelivers an already-processed message
When:  worker retries with the same idempotency key and payload
Then:  grade is not re-applied, no extra event emitted

Given: approval PIP is unresponsive
When:  API attempts to execute correction
Then:  no fake approval is created and policy is not bypassed
And:   no write occurs; audit logs context source error
```

**Tests must re-read the database and real side effects**, not merely assert HTTP status codes. Also inspect audits, message queues, export files, grade histories, and whether responses accidentally leak records from other tenants.

### 20.3. Concurrency and Multi-Service Testing

Include tests for:

1. Two concurrent requests using the same approval and version.
2. Reviewer revoking approval right as the executor commits.
3. Role/assignment removed between permission check and write.
4. One instance running an older policy while another runs a newer policy.
5. Stale membership/approval cache or misbound tenant/proposal cache.
6. Delayed job, expired token, worker using dedicated service credentials.
7. Database and approval service outside the same transaction: simulate disconnects and retry rules.
8. Permitted operation where mandatory audit/outbox fails.
9. Approval has matching ID yet mismatched value/version/actor.
10. GraphQL, RPC, batch, or admin-tool endpoints executing the same action enforce equivalent checks.

## 21. Practice Exercise

A multi-tenant learning platform provides:

- `grade:correct_finalized` to adjust finalized grades.
- `course:publish` to publish approved courses.
- `report:export` to generate statistics files scoped by tenant and granted columns.
- `membership:assign_role` for tenant admins to assign lower roles inside the tenant.

Tasks:

1. **Classify context:** tabulate subject, action, resource, transaction context, and trusted sources for all four operations.
2. **Define transaction:** choose the grade-adjustment action and write a `submitted → approved → applied` state machine including `rejected/revoked/expired`. Bind approvals to actor, tenant, object, value, and version.
3. **Design RBAC + ABAC policy:** who may propose, who may approve, who may execute, SoD rules, and time limits.
4. **Design PEP:** pick check points at the API, domain service, write transaction, and worker. How do you ensure publish/export cannot bypass permissions via secondary paths?
5. **Handle concurrency:** describe how to block when approval/role is revoked or resource state changes after the PDP returns Permit.
6. **Prevent replay:** design an idempotency key bound to actor, action, tenant, proposal, and payload; describe retry behavior once applied.
7. **Testing:** create at least eight cases covering wrong tenant, wrong approval, self-approval, mismatched grade, expiration, retries, PIP timeout, and TOCTOU.
8. **Auditing:** propose a log distinguishing authorization decision, transaction outcome, approval version, and policy version without over-exposing sensitive data.

**Self-assessment:** An instructor holds the teacher role and an approved correction for `enrollment-42` from 7.5 to 8.5; they alter the payload to grade 10 and the API still allows it because it checks only `approval.status == approved`. What is the flaw? **The approval is not bound to the approved transaction content and version**. PEP/PDP must verify full binding to actor, action, tenant, resource, proposed value, version, and expiration, and the transaction guard must re-verify before commit.

## Key Takeaways

**Transaction context encompasses the conditions of the specific business action execution**: state, proposed changes, values, approvals, participants, tenant scope, deadlines, risk, and versions. It helps ABAC decide **whether a user with a valid role is permitted to perform this specific transaction**, rather than granting unconditional role-wide access.

Attributes must originate from **authoritative sources**, match the right subject–action–resource–context, and be verified at the necessary time. The PDP renders decisions; the PEP must block without a valid `Permit`, constrain data, and re-verify critical conditions at write time. **SoD, approval binding, transaction guards, idempotency, fail closed, auditing, and concurrency testing** prevent privilege escalation, approval reuse, cross-tenant edits, and unauthorized actions when transaction state shifts.
