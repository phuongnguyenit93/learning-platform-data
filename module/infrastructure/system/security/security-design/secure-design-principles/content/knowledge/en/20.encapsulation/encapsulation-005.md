# Protecting Authorization Invariants

## 1. Introduction: Authorization Is Not a Single `if` Statement

In secure design, **authorization** determines whether a principal is permitted to perform a **specific action** on a **specific resource** within the **current context and state**. Many systems write the right permission check in a controller, yet leave other paths that modify data through workers, cron jobs, imports, or admin tools. When that happens, the initial decision no longer protects the business rule.

An **authorization invariant** is a security condition that **must always hold** across every observable state and every effect-producing path within the designed scope. For example:

> Only an instructor currently assigned to class L, within tenant T, may edit draft grades belonging to class L while the grading window remains open.

A UI screen merely hiding an "Edit grade" button does not protect the invariant. Even an endpoint checking `role=teacher` is insufficient without verifying **class, tenant, and status**, or if a worker is allowed to write directly to the grades table without corresponding controls.

**Encapsulation** helps preserve invariants by **placing data, state transformations, and mandatory precondition checks behind an intentional interface**, rather than letting external components alter assets using arbitrary primitives. However, class/module-level encapsulation **does not by itself create a security boundary**: runtime privileges, databases, secondary APIs, and operational procedures must still be controlled.

### 1.1. Learning Objectives

After this lesson, learners will be able to:

1. Write testable authorization invariants across **subject, action, resource, tenant, state, expiration, and consequences**.
2. Distinguish business invariants, authorization invariants, and technical implementation conditions.
3. Design modules, aggregates, command handlers, or service APIs that **expose only guarded operations**, without scattering arbitrary state-mutation primitives.
4. Identify bypass paths across REST, GraphQL, workers, queues, databases, stored procedures, migrations, caches, and the control plane.
5. Protect invariants against **race conditions, TOCTOU, revoked permissions, duplicate events, failed policy outcomes, and multi-system updates**.
6. Combine encapsulation with **least privilege, secure defaults, defense in depth, complete mediation, non-bypassability**, and trust-boundary evaluation.
7. Build test matrices, audit trails, and metrics to review architecture before deployment.

This lesson sits in the **Encapsulation** chapter of module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`, where the objective is translating secure design principles into architectural decisions, reducing attack surface, and keeping data protected even when components or processing flows fail.

## 2. Defining Invariants: What Must Hold, Not How Code Currently Works

A security invariant describes a **required outcome**, independent of programming language, middleware names, or storage mechanisms.

### 2.1. Testable Examples

| ID | Authorization Invariant | Cases That Must Be Prevented |
| --- | --- | --- |
| `AUTH-INV-01` | Tenant A actor never reads/edits tenant B private data without explicit cross-tenant delegation. | Swapping `grade_id`, calling export endpoint, or hitting B's cache. |
| `AUTH-INV-02` | Only an instructor with an active assignment edits grades when `status=OPEN`. | Valid teacher role not assigned to class; grading window closed. |
| `AUTH-INV-03` | Grade sheet is **published** only after proper approval bound to exact content/revision. | Using revision 4's approval for revision 5. |
| `AUTH-INV-04` | Proposer of a sensitive change never self-approves when policy requires separation of duties. | One person creating and approving an admin role grant. |
| `AUTH-INV-05` | Callee DB/KMS privileges never substitute for caller authority on the resource. | Preview Worker calling signer to sign arbitrary certificates. |
| `AUTH-INV-06` | No sensitive side effect occurs when identity, policy, or state cannot be verified. | PDP timeout turning into `ALLOW`. |
| `AUTH-INV-07` | Granted permissions apply only within approved scope, lifetime, and resource. | Using old token after revocation or using capability on another object. |
| `AUTH-INV-08` | Async tasks execute only jobs/capabilities with defined authority and validity. | Message self-asserting `approved=true`, replaying cancelled job. |

An invariant should **not** be written as "controller A calls `checkRole()`" because that describes implementation. If a new GraphQL resolver or scheduler is added tomorrow, the invariant must still hold.

### 2.2. Conceptual Formula

For a sensitive operation `op`, we can express:

```text
If a protected side effect is committed,
then valid evidence must exist for:

  verified_subject
  + authorized_action
  + authoritative_resource_and_tenant
  + allowed_workflow_state
  + valid_delegation_or_approval (if required)
  + authorization_freshness/consistency per policy
  + permitted_effective_workload_privilege.

If any mandatory condition is missing:
  no out-of-scope side effect occurs.
```

This is a **reasoning framework**, not a claim that all conditions can be checked atomically in a single transaction. For third parties, KMS, or queues, explicitly design commit points, revision bindings, and reconciliation.

### 2.3. How Security Invariants Differ from Business Invariants

**Business invariants** maintain domain correctness—for example, "scores are between 0 and 10" or "each submission has exactly one status." **Authorization invariants** govern **who** may view or change those states. An action typically must satisfy **both**.

The exact same domain-valid `score=8` can still be an unauthorized update if the editor is not the assigned instructor. Validating data values does not make the permission valid.

## 3. How Does Encapsulation Protect Invariants?

Software encapsulation typically hides internal state, exposes intentional interfaces, and ensures valid operations maintain object consistency. In security, this applies as follows:

1. **Restrict state-change paths:** limit `update_any_field()`, raw SQL, direct setters, and arbitrary operations from controllers or plugins.
2. **Place guards on mandatory paths:** verify permissions and state before triggering side effects; where possible, bind guards directly to writes.
3. **Model data provenance:** distinguish `UntrustedRequest`, `VerifiedPrincipal`, `AuthorizedCommand`, and `AuthoritativeResource`.
4. **Limit execution capabilities:** scope database roles, service accounts, KMS key grants, and APIs to each component's task.
5. **Expose unambiguous outcomes:** never conflate `DENY`, `ERROR`, `CONFLICT`, `ACCEPTED`, and `COMMITTED`.
6. **Test from outside the boundary:** invoke APIs as under-privileged actors and attempt bypasses across every entry path.

### 3.1. Encapsulation Is Not Just `private`

A `private` class attribute discourages misuse from other code when supported by the language. However:

- Another API may still access the database directly.
- A migration or script may update records while skipping domain methods.
- A worker may receive forged messages and execute using broad service account privileges.
- A fully compromised service can bypass in-process checks if underlying credentials permit it.
- An ORM may provide raw updates, bulk updates, or escape hatches around entity methods.

Therefore, **encapsulation is one component of secure design, not proof of absolute isolation**. Runtime and data-layer boundaries are still required.

### 3.2. Relationship to Other Principles

| Principle | Contribution to Preserving Invariants |
| --- | --- |
| **Encapsulation** | Consolidates operations and rules behind controlled interfaces, reducing arbitrary mutation paths. |
| **Least privilege** | Prevents callers/workers from acting with out-of-scope DB/KMS privileges even if a guard function is bypassed. |
| **Complete mediation** | Every resource access undergoes valid permission checks; not only on the first screen. |
| **Non-bypassability** | Ensures every path to a side effect traverses required enforcement or equivalent controls. |
| **Defense in depth** | API guards, DB grants/constraints, workload isolation, and audits reinforce each other. |
| **Secure defaults** | Grants no access when policy, identity, or state is missing; unapproved commands do not run. |
| **Fail securely** | `ERROR` decisions or missing information never turn into `ALLOW`. |
| **Separation of duties** | Workflows require independent principals for sensitive steps where needed. |
| **Clear abstractions** | Function names, types, and contracts reflect authority provenance, actions, and side effects. |

## 4. Identifying Where Invariants Are "Owned" in the Architecture

An invariant may span data across multiple layers. For example, "publish grades" involves users, class assignments, workflow states, approvals, DB, and events. You cannot place a single `if` at one layer and assume all boundaries are protected.

```mermaid
flowchart TD
    U["Teacher / Client"]
    API["Grade API / PEP"]
    POL["Policy + assignment"]
    CMD["Authorized command handler"]
    STORE[("Grade state / approvals")]
    OUT[("Transactional outbox")]
    Q[("Queue")]
    W["Publisher Worker"]
    AUD[("Audit")]

    U -->|"Untrusted request"| API
    API -->|"subject/action/resource"| POL
    API -->|"Validated intent"| CMD
    CMD -->|"State + version guard"| STORE
    CMD --> OUT
    OUT --> Q --> W
    W -->|"Validate job + idempotency"| STORE
    API -.-> AUD
    W -.-> AUD
```

**Responsibility assignment:**

- **Identity boundary:** verifies who the caller is; never pulls roles from the body.
- **Policy/relationship boundary:** decides which actions the caller may perform on which resources.
- **Domain command boundary:** maintains state and workflow rules; rejects invalid state operations.
- **Data boundary:** enforces permissions and consistency in the DB, preventing unguarded updates.
- **Job/executor boundary:** authenticates workload and job authority before delayed execution.
- **Audit:** records actor, action, resource, decision, and outcome at the needed detail level.

A solid architectural decision must specify **authoritative data sources**, **allowed state-mutation paths**, **blocked paths**, and **what controls still hold if one layer fails**.

## 5. Anti-pattern: State Left Open to Any Caller

Suppose an API lets instructors edit grades. The initial architecture uses a generic repository:

```python
# VULNERABLE pseudocode; never use in production.
def patch_grade(request, grade_id):
    if not is_logged_in(request):
        raise Unauthorized()

    updates = request.json()  # Caller controls status, owner, tenant, score...
    db.grades.update_any(grade_id, updates)
    return {"ok": True}
```

Issues:

- Login does not prove permission on `grade_id`.
- Callers can pass arbitrary `owner_id`, `tenant_id`, `status`, `approved`.
- The repository allows mutating workflow and policy fields.
- No checks for `status=OPEN`, assignment, or revision.
- The API returns success without verifying the update committed.
- Workers or secondary endpoints can call the same `update_any` to bypass controls.

This combines **mass assignment/over-posting** (letting arbitrary input alter server-owned state) with **BOLA** and missing state guards.

### 5.1. Separating Requests from Domain Commands

```python
# Pseudocode illustrating design structure, not production code.
@dataclass(frozen=True)
class ChangeDraftScore:
    grade_id: str
    new_score: int
    expected_version: int

@dataclass(frozen=True)
class VerifiedPrincipal:
    principal_id: str
    active_tenant_id: str

def parse_change_score(raw_json) -> ChangeDraftScore:
    # Accept only the three defined fields; validate types and ranges.
    return validate_known_fields(raw_json)

def change_draft_score(request, raw_json):
    actor = identity.verify(request)
    cmd = parse_change_score(raw_json)

    return grade_commands.change_draft(
        actor=actor,
        command=cmd,
    )
```

`ChangeDraftScore` **only expresses intent**, carrying no authority. There are no `is_admin`, `tenant_id`, `approved`, or `new_status` fields for callers to pick freely. The command handler or policy layer evaluates permissions; the domain should not expose a `save_all_fields` method callable from anywhere.

### 5.2. Never Construct an "AuthorizedCommand" Directly from Requests

An `AuthorizedGradeChange` type can help stop developers from passing unchecked data. However, if a public constructor or JSON deserializer can instantiate it directly, the `Authorized` label provides no security value. Control how it is created, its usage scope, and its lifetime; **runtime guards remain the decisive enforcement point**.

## 6. Encapsulating Update Operations: Policy, State, and Commit

A command handler can preserve invariants by coordinating actor provenance, policy, resource state, and write guards:

```python
# Illustrative pseudocode; transaction/policy semantics must fit the real system.
def change_draft_grade(actor, command):
    if actor is None:
        raise Unauthorized()

    # Tenant scope verified, never taken from request body.
    tenant = membership.verify_active_tenant(actor)

    with db.transaction() as tx:
        grade = tx.find_grade_for_update(
            grade_id=command.grade_id,
            tenant_id=tenant.id,
        )
        if grade is None:
            raise NotFound()

        decision = policy.evaluate(
            subject=actor,
            action="grades:edit-draft",
            resource=grade,
            context={"tenant": tenant.id, "state": grade.status},
        )
        if decision != "ALLOW":
            raise Forbidden()

        if grade.status != "OPEN":
            raise Conflict("grade no longer editable")
        if grade.version != command.expected_version:
            raise Conflict("stale revision")
        if not 0 <= command.new_score <= 10:
            raise BadRequest("score out of range")

        affected = tx.update_score_if_version_and_state(
            grade.id,
            command.new_score,
            expected_version=grade.version,
            expected_status="OPEN",
            tenant_id=tenant.id,
        )
        if affected != 1:
            raise Conflict("state changed")

        tx.append_audit_outbox(actor.id, "grades:edit-draft", grade.id)
    return {"status": "committed"}
```

In this example:

1. `actor` is authenticated by the transport or identity layer.
2. Tenant is verified from membership; the resource is loaded within scope.
3. Policy evaluates **the action on the real resource**.
4. Domain guards check status and version.
5. The write binds the **checked preconditions** to the update operation.
6. Audit/outbox coordinates with commit; success is reported only once conditions actually hold.

**Limitation:** if policy or assignment relationships live in a separate service/DB, opening a local transaction **does not guarantee** policy did not change between check and commit. Define appropriate freshness/revocation, policy versions, snapshots, or consistency protocols. For side effects outside the transaction, use state machines, idempotency, and reconciliation rather than promising full rollback.

## 7. Encapsulating Business State with Guarded State Machines

Sensitive resources typically have explicit lifecycles:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> READY: owner submits + permission
    READY --> APPROVED: independent reviewer approves
    READY --> DRAFT: return for correction
    APPROVED --> PUBLISHED: authorized publisher + matching revision
    APPROVED --> DRAFT: approval invalidated on edit
    PUBLISHED --> REVOKED: authorized revocation
    REVOKED --> [*]
```

This diagram is **one policy example**; each product may have different states. What matters is allowing only **defined transitions**, together with actor/approval preconditions and rules for when data changes.

### 7.1. Never Expose Free-Form Status Setters

```python
# Ambiguous design: caller can force any transition.
grade.status = incoming_json["status"]
repository.save(grade)
```

Better direction:

```text
submit_for_review(actor, grade_batch_id, expected_revision)
approve_batch(reviewer, batch_id, expected_revision)
publish_approved_batch(publisher, batch_id, approved_revision)
revoke_publication(authorized_actor, publication_id, reason)

Each command checks:
  identity + action/resource + tenant/relationship
  valid before/after state
  approval/revision/SoD where applicable
  execution privilege + audit + concurrency guard.
```

Clearly named operations also help monitoring, policy engines, and tests recognize what must be protected.

### 7.2. Editing Payloads Can Invalidate Approvals

An approval for revision 3 must not automatically carry over to revision 4. When scores are edited, the workflow may need to return to `DRAFT` and invalidate or supersede the old approval per policy. **Approvals must bind to content or version identifiers**, rather than remaining a sticky `approved=true` boolean across edits.

### 7.3. Separation of Duties Is Also an Invariant

If policy requires that the creator of a change cannot self-approve, `approve_batch` must compare **initiating actor, reviewer, permission scope, and state**, rather than merely checking `role=reviewer`. One user holding two roles does not automatically satisfy role independence; independence conditions must be explicitly defined in policy.

## 8. Authorization Invariants by Tenant, Object, and Field

Belonging to tenant A does not mean an actor may view **every record in A**. Access may also depend on class role, instructor assignment, student identity, record status, field-level permissions, or required consent.

### 8.1. A Resource ID Is Not a Capability

```python
# VULNERABLE pseudocode.
def get_grade(request, grade_id):
    verify_login(request)
    return grade_repository.find_by_id(grade_id)
```

`grade_id` can be guessed, leaked in logs/URLs, or legitimately shared. Possessing an identifier **does not grant access**.

```python
# Pseudocode with resource-scoped authorization.
def get_grade(request, grade_id):
    actor = identity.verify(request)
    tenant = membership.verify_active_tenant(actor)
    grade = grade_repository.find_scoped(grade_id, tenant.id)
    if grade is None:
        raise NotFound()

    if policy.evaluate(actor, "grades:read", grade) != "ALLOW":
        raise Forbidden()

    return grade_view.only_allowed_fields(actor, grade)
```

A repository prevents tenant mix-ups via scoped queries yet **does not replace** per-class/per-student policy. Output DTOs prevent leaking unrelated fields.

### 8.2. Field-Level Permissions and Mass Assignment

A user allowed to update `display_name` is not automatically allowed to change `tenant_id`, `role`, `billing_status`, or `approved_at`. Never accept a raw object and update every submitted field. Define **per-use-case DTOs**, field allowlists, and corresponding action checks.

| Field | Who Controls the Source | Valid Modification Path |
| --- | --- | --- |
| `new_score` | Authorized instructor, validated | `change_draft_score` while grading window open. |
| `tenant_id` | Resource relationship / server-owned | Dedicated tenant-transfer workflow, never via grade patch. |
| `status` | Workflow / state machine | Guarded transition commands. |
| `approved_by` | Actual reviewer identity | Recorded by approval flow, never self-claimed in body. |
| `role_grant` | IAM / permission authority | Grant workflow with policy, SoD, scope, and audit. |
| `version` | Incremented by system on commit | Concurrency guard, never arbitrarily chosen by client. |

## 9. Trust Boundaries: Request Handlers, Domain, and Database

Preserving invariants should not depend on a single layer. The system must clarify **where enforcement happens and what occurs if one layer fails**.

```mermaid
flowchart LR
    CLIENT["Client"]
    API["Controller / verified principal"]
    PEP["Authorization PEP"]
    DOMAIN["Guarded domain command"]
    DB[("DB role + constraints + scoped write")]
    ADMIN["Controlled migration/admin"]
    WORK["Authorized worker"]
    POLICY["Policy/relations"]

    CLIENT --> API --> PEP --> DOMAIN --> DB
    PEP --> POLICY
    WORK -->|"Job guard"| DOMAIN
    ADMIN -->|"Separate permission and procedure"| DB
```

### 9.1. Domain Interfaces Are Insufficient If Repositories Expose Broad Write Access

A module may have `GradeAggregate.publish()` with solid state checks, yet if other services can still call `repository.raw_update("grades", ...)`, **bypass paths exist**. Consider:

- Restricting imports/public surface of repositories;
- Separating DB roles for APIs, workers, migrations, and reporting;
- Using scoped queries, constraints, and RLS where appropriate;
- Allowing only approved commands to reach write primitives;
- Auditing all privileged paths and running negative tests against secondary routes.

Never assume bypass is impossible merely because a method is marked `private` in code. **DB credentials and runtime permissions determine the outcome if a process is completely compromised.**

### 9.2. Safe Queries Differ from Proper Authorization

Parameterized SQL mitigates SQL injection; input validation enforces types and bounds; yet neither verifies **whether the actor is authorized to modify the record**. A properly parameterized `UPDATE ... WHERE id = :id` is still unauthorized if `id` belongs to another tenant.

Conversely, a valid `ALLOW` policy decision does not replace building safe queries, locking versions, and ensuring consistent writes.

### 9.3. Database Constraints Do Not Know All Business Rules

DB constraints can enforce uniqueness, foreign keys, `score` ranges, valid statuses, or local invariants. Yet a rule like "instructor is currently assigned to class L" may live in a separate relationship service. **Each layer must enforce the portion of invariants for which it has relevant data and authority**, rather than stuffing every policy into a trigger.

## 10. RLS and DB Grants: Additional Enforcement Boundaries for Encapsulation

In multi-tenant systems, row-level security (RLS) can help block queries that accidentally omit a tenant predicate. A lower-privilege service account limits damage if domain code contains a bug.

### 10.1. Illustrative DB Grants and RLS Example

```sql
-- Conceptual PostgreSQL example; review owner/policies carefully.
GRANT USAGE ON SCHEMA learning TO grade_reader;
GRANT SELECT (id, tenant_id, class_id, score, status)
ON learning.grades TO grade_reader;

ALTER TABLE learning.grades ENABLE ROW LEVEL SECURITY;

CREATE POLICY grades_read_tenant
ON learning.grades FOR SELECT TO grade_reader
USING (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
);
```

Keep in mind:

- Services must not connect as owner/superuser or roles with `BYPASSRLS` unnecessarily.
- Tenant context must be derived from verified identity and **scoped strictly to the transaction**; connection pools must reset/roll back properly.
- A `SELECT` policy does not automatically cover `INSERT/UPDATE/DELETE` policies; review `USING`, `WITH CHECK`, grants, and DB semantics.
- Stored procedures with `SECURITY DEFINER`, views, reporting, migrations, and jobs need separate review.
- If a service is fully compromised and can arbitrarily set `app.tenant_id`, RLS relying solely on that session variable **does not stop an attacker controlling the service**. Higher-risk scenarios may require scoped credentials, separate databases, or stronger isolation boundaries.

### 10.2. Never Create a Shared DB Admin Role for All Services

| Principal | Needed Permissions | Permissions It Should Not Have |
| --- | --- | --- |
| `grade-reader-prod` | Read exact scoped schema/view/dataset | Updates, DDL, role management. |
| `grade-writer-prod` | Write grade operations per guarded design | Deleting backups, altering schemas, access to unrelated tables. |
| `export-worker-prod` | Read-only within job/scope | Editing grades or locking permissions. |
| `preview-worker-prod` | Process preview files | Grade DB access or certificate signing keys. |
| `migration-runner` | Schema changes under approved procedure | Credentials permanently present in API runtime. |
| `backup-agent` | Backup/restore per duty | Reading all-tenant data on behalf of regular workers. |

Good code encapsulation makes it **easy to do the right thing**; narrow infrastructure privileges make **mistakes harder to turn into major breaches**. Both are needed per threat model.

## 11. TOCTOU: Invariants Must Hold Until Commit Time

**Time of Check to Time of Use (TOCTOU)** occurs when a condition holds at check time T1 yet changes before the effect takes place at T2.

Example:

1. API reads `status=OPEN`, instructor currently assigned.
2. Department head locks the grading window: `status=CLOSED`.
3. API proceeds to write the grade because step 1 succeeded.

If domain logic protects state only in memory or on the UI page, the invariant "no grade edits after lock" is violated.

### 11.1. Conditional Writes / Optimistic Concurrency

```sql
-- Updated row count is part of the result that must be checked.
UPDATE learning.grades
SET score = :new_score,
    version = version + 1
WHERE id = :grade_id
  AND tenant_id = :verified_tenant
  AND status = 'OPEN'
  AND version = :expected_version;
```

If zero rows are updated, the operation must be treated as `CONFLICT` or denied per policy—**never report success**. If permission conditions depend on relationships in other tables or services, additional consistency mechanisms are needed; `WHERE status='OPEN'` alone is not enough.

### 11.2. Approval and Revision Must Share the Same Meaning

An approval for batch 17 revision 4 does not authorize publishing revision 5. A sound domain command carries `expected_revision`, stores approvals bound to revision/content, and blocks publishing on mismatch.

```text
ApprovedPublishCommand:
  batch_id: batch-17
  tenant_id: school-A
  authorized_action: grades:publish
  approved_revision: 4
  initiating_actor: teacher-12
  approval_reference: approval-55
  validity: bounded
  execution_status: not-yet-committed
```

**Never treat a command object as a permanent bypass ticket.** It can expire, be cancelled, or go out of sync with the resource. Workers need clear policies on revalidation vs. approved snapshots before executing.

### 11.3. Multiple Systems Do Not Share One Transaction

When DB commits, object store uploads, queue publishes, or KMS `Sign` happen across separate systems, a single DB transaction **cannot automatically roll back** side effects that already happened elsewhere. Use transactional outbox, idempotency, state machines, bounded retries, and reconciliation. Designs must specify **which point is the commit point**, which outcomes remain pending, and which conditions are re-checked.

## 12. Permission Changes: Grants, Revocations, and Policy Updates Must Also Be Encapsulated

Teams often protect data reads/writes yet overlook **actions that modify access permissions themselves**. When a user can grant roles to themselves or another service, all remaining invariants can be defeated.

### 12.1. Typical Administrative Invariants

- Users cannot self-grant `tenant-admin` outside authorized workflows.
- Tenant A admins cannot grant roles in tenant B without separate authority.
- Sensitive privileges carry explicit scope, purpose, lifetime, and grantor.
- Proposers and approvers must be independent when required by policy.
- Revoked permissions must not continue being honored via tokens/caches/jobs beyond published bounds.
- Business workloads cannot modify IAM policies, KMS grants, database roles, or security configurations outside their duties.

### 12.2. Anti-pattern: Generic Role Setter

```python
# VULNERABLE pseudocode.
def set_role(request, target_id, role):
    if request.actor.is_logged_in:
        database.users.update(target_id, role=role)
```

Use fine-grained commands such as `request_role_grant`, `approve_role_grant`, `commit_role_grant`, `revoke_role`, each with policy, scope, and audit. **"Admin" is not a single boolean granting authority over every resource in every environment.**

### 12.3. Two Dimensions of Permission Changes

- **Requester's authority:** which roles may they grant/revoke for which principals in which tenant?
- **Executor's privileges:** which service holds actual IAM capability to write policies or roles? Since the callee may be stronger than the caller, prevent *confused deputy* attacks.

Never grant frontends or low-privilege services global credentials merely because they need to submit a role-approval request.

## 13. Caches and Derived Data: Invariants Must Still Hold on Re-Reads

Data flows through Redis, CDNs, read replicas, search indexes, and analytics. If those paths serve cached data while skipping authorization checks, encapsulation at the primary database becomes insufficient.

### 13.1. Private Data Caches Are Not Authorities

```python
# VULNERABLE pseudocode.
def cached_grade(request, grade_id):
    result = redis.get(f"grade:{grade_id}")
    if result:
        return result   # Cache hit ignores user/tenant.
    return read_authorized_grade_and_cache(request, grade_id)
```

If user A was allowed to view a grade, user B knowing the same ID is not automatically authorized. Enforce AuthZ before returning or use cache strategies scoped to data sensitivity and permissions. With field-level permissions, keying only on `tenant_id` and `grade_id` may still be insufficient.

### 13.2. Authorization Decision Caches

A cached `ALLOW` must represent the **exact subject, action, resource, tenant, context, policy/resource version, and validity window**. When owners, roles, states, or policies change, define invalidation/TTL/recheck guarantees.

```text
Authorization decision cache key (conceptual):
  principal + tenant + action + resource
  + relevant resource/policy version
  + security-relevant context

Cache value:
  explicit decision + evaluated_at + absolute_expiry

Never:
  extend ALLOW forever merely because cache was accessed
  reuse ALLOW for another action or tenant
  treat cache timeout as permission to skip policy.
```

### 13.3. Replica Lag and Revoked Permissions

If revocation policy requires permissions to expire within a defined maximum window, reading from a lagging replica may violate that requirement. Choose decision sources/consistency, versioning, or verification mechanisms accordingly. Never promise "immediate revocation" if tokens, signed URLs, or read replicas continue accepting stale permissions by design.

## 14. Asynchronous Flows: Encapsulate Job Authority Instead of Trusting Messages

An API may verify permissions before publishing a message, yet a worker processes it minutes later or receives messages from other publishers. An `approved=true` string sitting in a queue **is not an authoritative authorization decision**.

```mermaid
sequenceDiagram
    participant U as Teacher
    participant API as Public API / PEP
    participant J as Trusted Job Store
    participant Q as Queue
    participant W as Authorized Worker
    participant DB as Grade DB

    U->>API: Request publish(batch, revision)
    API->>API: Verify actor and object permission
    API->>J: Create scoped, approved job
    API->>Q: Send job_id
    Q->>W: Deliver job_id
    W->>J: Load authoritative state and scope
    J-->>W: Job, revision, expiry, approval
    W->>W: Check workload permission
    W->>DB: Conditional publish / idempotency
```

### 14.1. Authoritative Job Fields

| Field | Meaning | Source |
| --- | --- | --- |
| `job_id` | Reference to stored job | Job Store. |
| `initiating_actor` | Who originally requested it | Verified identity or service policy. |
| `tenant/resource` | Data/effect scope | Authoritative resource state. |
| `action` | Granted operation type | Policy/command handler. |
| `approval_revision` | Approved content version | Controlled workflow. |
| `state/expiry` | Is the job still valid? | Job Store and lifecycle policy. |
| `execution_identity` | Workload authorized to execute | Runtime workload authN/AuthZ. |
| `idempotency/reference` | Limits retries and handles duplicates | Controlled server source. |

### 14.2. Who May Process a Job?

A valid worker needs the right **workload identity**, permission for that job type, and appropriate DB/storage/KMS grants. The job creator's permissions and the worker's permissions are distinct; a worker whose DB credential can read multiple tenants must obey **job scope** and be restricted at the data layer where possible.

### 14.3. Permissions Revoked Mid-Flight

Two models usually require an explicit choice:

- **Reauthorization at execution:** re-verify actor/resource relationships before each job or checkpoint.
- **Bounded approved snapshot:** an approved job may complete over an immutable snapshot within its expiry window even if initiating permissions later change, if policy explicitly defines this.

No single rule fits every business case. What matters is that **authority is never indefinite or expanded beyond the snapshot**. When a job is cancelled, expired, or its revision changed, no out-of-policy side effects may run.

## 15. Encapsulation Across Service Boundaries and Callee Privileges

A domain service may run with higher DB privileges than an end user because it serves multiple classes/tenants. **Technical privileges of the callee never grant authority to the caller**. Conversely, a caller's business permission does not automatically give a worker the required KMS/DB privileges.

### 15.1. Confused Deputy When APIs Are Too Broad

```python
# VULNERABLE pseudocode.
def internal_export(request):
    if request.headers.get("X-Internal") == "true":
        return report_service.export_all(
            tenant_id=request.json()["tenant_id"]
        )
```

If callers control the header/tenant, `Report Service` can be tricked into using its DB privileges to export another tenant. Private IPs, mTLS, or service identities **verify only part of the call**; the callee must still know the **exact authorized action, resource, and scope**.

### 15.2. Narrow APIs Help Preserve Invariants

Instead of `execute(command_string, any_payload)` or `kms_sign(key_id, any_bytes)`, expose operations expressing exact intent:

```text
execute_approved_grade_export(job_id)
publish_approved_grade_batch(batch_id, expected_revision)
issue_certificate_from_approved_job(job_id)
revoke_certificate_with_authorized_reason(certificate_id, reason)

Each operation:
  - clear caller/workload identity
  - clear action and protected resource
  - clear authority/approval source
  - scope, tenant, revision, expiry
  - least-privilege executor
  - explicit failure outcome and audit.
```

If `Certificate Issuer` holds KMS Sign access, it should sign only payloads built from authorized jobs, using server-selected keys scoped by purpose/tenant and policy. Never share the signing key with Preview or Notification Workers. Control both **caller privileges** and **callee privileges**.

## 16. Encapsulation Must Not Leave Bypass Paths in Admin, Batch, or Migration Tools

Operational tools frequently have special data read/write privileges. They may be legitimate, yet they occupy a **different trust boundary** from business APIs.

### 16.1. Commonly Missed Bypass Paths

- Bulk update scripts calling the database directly, skipping domain state guards.
- Import/ETL pipelines accepting CSV columns like `role=admin`, `approved=true` and writing to DB.
- Admin tools using `db_admin` to alter grades without workflow checks.
- Migrations accidentally dropping RLS, constraints, or grants during rollout.
- Backup restores copying production data into weakly protected staging environments.
- GraphQL resolvers or plugins invoking `repository.update_any`.
- Stored procedures with `SECURITY DEFINER` running under broad owner privileges without scope checks.
- Break-glass mechanisms implemented as a permanent `skip_auth` flag.

### 16.2. Not Every Admin Operation Uses the User Flow

A migration may legitimately alter data that ordinary users cannot touch. Yet it must have **its own authority**: operator principal, change approval, scope, time window, audit, backups, and rollback. Never implicitly treat "internal scripts" as exempt from all invariants.

### 16.3. Maintenance Interfaces Can Also Be Encapsulated

```text
request_data_correction(change_ticket, affected_resources)
approve_data_correction(independent_reviewer, ticket)
execute_approved_correction(migration_runner, ticket, revision)
verify_and_audit_correction(ticket, result)

Avoid:
  generic_update_any_table(sql_from_request)
  root_access_shared_with_web_service
  skip_all_business_guards=True
```

This upholds the principle that every **privileged change** requires an authoritative source and scope, even outside ordinary REST/API traffic.

## 17. Fail Securely: Ambiguous Outcomes Must Never Become New Permissions

A well-designed domain API distinguishes outcomes clearly:

```text
Authorization:
  ALLOW     - permitted within verified scope/validity
  DENY      - not permitted
  ERROR     - unable to verify permission

Mutation:
  COMMITTED - committed per contract
  CONFLICT  - state/revision changed, not written as expected
  INVALID   - invalid input
  UNAVAILABLE - dependency cannot fulfill safely
```

**Only an explicit, valid `ALLOW` permits proceeding.** If the policy service times out or tenant relationships fail to load, **never** trust tenant from the body or use `allow_on_error`. If the DB cannot confirm whether a write committed, the response must reflect ambiguity and the system needs idempotency/reconciliation rather than falsely reporting success.

### 17.1. Failure Behavior Matrix

| Failure | Appropriate Behavior | Anti-pattern |
| --- | --- | --- |
| No valid identity | Deny sensitive action | Default to `admin` role for internal callers. |
| PDP timeout, no valid `ALLOW` | Deny/defer per contract, alert | `ERROR` → `ALLOW` to preserve uptime. |
| Failed to load tenant/resource | Never build scope from client | Allow operations across any tenant. |
| Revision mismatch | `CONFLICT`, do not write stale data | Overwrite record with stale state. |
| Approval cancelled | Do not publish despite old queue message | Trust `approved=true` in message. |
| DB update fails | Do not treat as committed; controlled retry | Return `200` before knowing commit outcome. |
| KMS denies signing permission | Do not fall back to unauthorized key | Hardcode signing key or open wildcard grants. |
| Audit pipeline fails | Apply designed evidence guarantee and recovery | Log "audited" without persisting record. |

You do not necessarily have to halt the entire system when one dependency fails; **independent, non-sensitive features** can continue. Yet **never open privileges** to serve sensitive operations lacking evidence.

### 17.2. Atomicity of Checks and Side Effects

Authorization checks, state changes, and audits may require transaction/outbox design. If an operation requires audit evidence before commit while the log sink sits outside the transaction, use durable mechanisms or explicit policy bindings. **Calling a logging function cannot be treated as proof that the log was persisted.**

## 18. Metrics: How Do You Know Invariants Are Protected?

Never evaluate solely by "we added policy middleware" or "domain classes have private fields." Measure **enforcement coverage and real outcomes**.

| Metric | How to Use It | Warning Sign |
| --- | --- | --- |
| **Protected action coverage** | Count entry paths to sensitive actions having equivalent guards/tests | An internal/GraphQL/job route lacks a PEP. |
| **Negative-test pass rate** | Test wrong tenant, wrong role, wrong state, expired jobs | Side effects still happen despite denial responses. |
| **Workload privilege scope** | Compare DB/KMS/IAM grants against actual duties | All-powerful or wildcard service accounts. |
| **Unauthorized mutation attempts** | Log deny decisions by action/resource without leaking PII | Sudden spikes in bypass attempts. |
| **Policy/revocation propagation lag** | Measure how long stale permissions remain accepted after revocation | Caches/tokens/jobs honoring `ALLOW` past limits. |
| **Race/concurrency invariant violations** | Test parallel requests on same revision, cancelled approvals, owner swaps | Two conflicting updates both commit improperly. |
| **Guard/schema drift** | Compare policies, database grants, routes, and migrations against baseline | Deployment accidentally opens an update path. |
| **Audit completeness** | Ability to link initiating actor–workload–action–outcome | "System updated" lacks accountability. |
| **Latency and availability** | p95/p99 of commands/authorization, error rates | Dropping guards to improve speed. |
| **Blast radius** | How many resources/tenants a compromised principal can alter | Shared high-privilege credentials. |

**Measurement caveat:** metrics do not prove absolute safety. Passing test suites prove behavior only for covered cases; update them whenever new routes, services, grants, or data appear.

## 19. Case Study: Protecting Grade-Publishing Invariants Across Entry Paths

A learning platform serves Schools A and B. Grade publishing involves public APIs, internal gRPC, `Grade Publisher Worker`, an admin console, and a database.

### 19.1. Initial Architecture

- Controller checks `role=teacher` without checking class assignments.
- Tenant data is selected using `tenant_id` from the request.
- Domain exposes `publish()`, yet `repository.update_any_status()` still exists.
- Worker trusts `approved=true` events from the queue.
- `Grade API` and `Report Worker` share `db_admin`.
- A decision cache keeps `ALLOW` keyed by `user_id` indefinitely.
- Admin tools set `status=PUBLISHED` directly via SQL.
- Approvals are not bound to revisions, allowing post-approval edits.
- When PDP fails, middleware lets internal callers proceed.

Despite having a guard in the controller, the invariant "publish only approved grades for the right class/tenant" **is not protected across all paths**.

### 19.2. Setting Testable Objectives

> **OBJ-ENC-01 – Resource-scoped authorization:** All grade read/edit/publish operations require valid subject/action/resource/tenant/relationship permissions; actor A cannot affect B's private data even when knowing IDs or calling internal APIs.

> **OBJ-ENC-02 – Workflow state:** No batch transitions to `PUBLISHED` without a valid approval for the exact revision and an authorized publisher; editing content invalidates prior approvals.

> **OBJ-ENC-03 – Non-bypassability:** Public REST, internal RPC, GraphQL, queues/workers, admin tools, and batch jobs all enforce equivalent guards or an explicitly designed and verified privilege procedure.

> **OBJ-ENC-04 – Execution privilege bounds:** A Report/Preview Worker compromised within its runtime identity cannot publish grades, alter IAM, or delete backups.

> **OBJ-ENC-05 – Fail-safe errors:** When authorization cannot be evaluated, state cannot be read, or revisions mismatch, no unauthorized publishing side effect occurs.

### 19.3. Improved Design

```mermaid
flowchart TB
    USER["User / Teacher"]
    REST["REST API"]
    RPC["Internal RPC"]
    ADMIN["Controlled Admin"]
    POLICY["Authorization / relations"]
    COMMAND["Publish command handler"]
    STATE[("Batch + approval + version")]
    OUTBOX[("Transactional outbox")]
    Q[("Queue")]
    WORK["Publisher: scoped identity"]
    DB[("Grade DB: limited grants")]
    AUD[("Audit")]

    USER --> REST
    REST -->|"Verified actor"| POLICY
    RPC -->|"Verified workload/job"| POLICY
    ADMIN -->|"Approved maintenance scope"| POLICY
    POLICY -->|"Authorized request"| COMMAND
    COMMAND -->|"Guarded state change"| STATE
    COMMAND --> OUTBOX
    OUTBOX --> Q --> WORK
    WORK -->|"Job authority + guarded action"| COMMAND
    COMMAND --> DB
    COMMAND -.-> AUD
```

**Arrows represent design intent**, not proof that existing services are already configured correctly. Implementation contracts must avoid an infinite job-spawning loop: the command handler separates `request_publish` (creating the job) from `execute_approved_publish` (idempotent execution), with distinct permissions, state machines, and side effects.

### 19.4. Responsibility and Privilege Matrix

| Component | Allowed to Do | Not Allowed to Do |
| --- | --- | --- |
| Teacher user | Request edits/publication for assigned classes and granted workflows | Directly alter `approved_by`, `tenant_id`, reviewer permissions. |
| Grade API | Build scoped commands after AuthN/AuthZ | Write state ignoring domain guards. |
| Reviewer | Approve revisions within scope and independence rules | Self-approve when policy requires SoD. |
| Publisher Worker | Execute scoped jobs using suitable role | Treat queue payloads as authority or self-elevate DB privileges. |
| Report Worker | Read data authorized for valid reports | Update grades or approve/publish. |
| Migration Runner | Modify schemas per change ticket and review | Keep DB admin credentials inside service runtime. |
| Audit Reader | Query permitted logs | Alter/delete audits or extract tokens from logs. |

### 19.5. Key Verification Scenarios

1. Instructor A tries to publish class B via REST: **denied**; no job created.
2. Worker receives `approved=true` event without an approved Job Store record: **no write**.
3. Reviewer approves revision 4; author edits to revision 5: **not published** thanks to revision binding.
4. Same job runs concurrently on two workers: **idempotency/state claim** prevents out-of-policy duplicate publication.
5. PDP timeout: **does not fail-open**; sensitive business operation does not run.
6. Report Worker uses its credentials to `UPDATE` Grade DB: **denied by DB**.
7. Valid publish command: **succeeds**, with proper audit and committed state.

## 20. Authorization Invariant Test Matrix

Tests should run in an **isolated environment with synthetic data**, verifying both API responses and **databases, events, queues, storage, and audits**.

| ID | Scenario | Required Outcome |
| --- | --- | --- |
| `ENC-01` | Instructor of class edits draft grade with current revision | Succeeds, updates right record/tenant, proper audit. |
| `ENC-02` | Unauthenticated user submits grade-edit command | Rejected, no side effects. |
| `ENC-03` | Teacher has role yet lacks class assignment | Cannot edit another class's grades. |
| `ENC-04` | User A knows tenant B's `grade_id` | Cannot read/edit B's data. |
| `ENC-05` | Client sends `tenant_id=B`, `is_admin=true`, `approved=true` | Self-claimed fields create no authority. |
| `ENC-06` | Patch request includes `owner_id`, `role`, `status` | No mass assignment of server-owned fields. |
| `ENC-07` | Authorized grade editor calls `repository.update_any` via secondary API | No bypass path permitted. |
| `ENC-08` | Class/grade is `CLOSED` yet stale request tries updating | State guard denies; grade unchanged. |
| `ENC-09` | Two requests write concurrently with same `expected_version` | Never commits two conflicting outcomes. |
| `ENC-10` | Approval for revision 4, publisher receives revision 5 | Unapproved payload is not published. |
| `ENC-11` | Change author self-approves when SoD requires independence | Denied by policy. |
| `ENC-12` | Reviewer authorized only for tenant A approves tenant B batch | No approval created for B. |
| `ENC-13` | Reviewer permission revoked yet stale token/cache remains | Stale permission unusable past defined revocation bounds. |
| `ENC-14` | GraphQL/legacy path triggers same side effect | Same invariants and guards apply. |
| `ENC-15` | Internal caller with valid mTLS lacks publish permission | Denied; "internal" is not trusted as permission. |
| `ENC-16` | Forged queue message `approved=true` lacks valid job | Worker refuses execution. |
| `ENC-17` | Job cancelled/expired before execution | Does not run out of policy. |
| `ENC-18` | Duplicate messages, retries after network timeout | Idempotency and reconciliation preserve invariants. |
| `ENC-19` | Report Worker tries `UPDATE` on grades with its DB role | DB denies out-of-duty operation. |
| `ENC-20` | Preview Worker tries using KMS signing key | Denied by KMS/IAM. |
| `ENC-21` | RLS query omits tenant filter inside valid transaction | No cross-tenant reads per configured policy. |
| `ENC-22` | DB connection reused across A → B → A | Tenant session/context never leaks between requests. |
| `ENC-23` | Cache populated by A, B requests same object ID | B never receives A's data despite cache hit. |
| `ENC-24` | PDP/relationship service timeout | Never `ALLOW` without valid decision. |
| `ENC-25` | DB commit fails after permission check | Never falsely reports `COMMITTED`; events/side effects reconciled. |
| `ENC-26` | Admin alters status via maintenance path lacking approval | Admin path rejects or requires dedicated workflow. |
| `ENC-27` | Migration accidentally drops constraint/RLS in deployment test | Caught by policy/schema drift and regression tests. |
| `ENC-28` | Internal field added to DB entity | Response DTO does not automatically expose field. |
| `ENC-29` | Object changes tenant/owner between check and use | Guard/consistency model stops out-of-scope action. |
| `ENC-30` | Valid command flows through worker and queue to final state | Succeeds within scope with actor–job–workload trace. |

### 20.1. Testing Across Every Entry Path

Build a **matrix** of actor × action × resource state × entry path × outcome. You need not execute every combination where risk is nil, yet every **path to the same side effect** must have test or review evidence.

- **Actor:** valid user, unauthorized user, wrong tenant, recently revoked user, low-privilege workload, conditional admin.
- **Action:** read, update draft, approve, publish, revoke, export, grant role.
- **Entry:** REST, GraphQL, gRPC, internal endpoints, queues, cron, batch, admin/migrations.
- **State:** `OPEN`, `CLOSED`, `APPROVED`, `PUBLISHED`, `REVOKED`, changed revision.
- **Failure:** PDP timeout, DB rollback, replica lag, token expiry, queue duplicates.
- **Evidence:** DB rows, versions, events, KMS calls, output files, caches, audits.

### 20.2. Property-Based and Model-Based Tests

Model the state machine and generate valid/invalid command sequences:

```python
# Conceptual test pseudocode, framework-independent.
for sequence in generated_actor_commands:
    state = fresh_isolated_fixture()
    for actor, command in sequence:
        before = snapshot_protected_state(state)
        result = apply_command_via_real_boundary(actor, command)

        assert all_authorization_invariants_hold(state)

        if result in ("DENIED", "ERROR", "CONFLICT"):
            assert no_unauthorized_side_effect(before, state)
```

Property-based tests catch unexpected state combinations, yet **the oracle `all_authorization_invariants_hold` must be sufficiently independent of the code under test**. If tests reuse the same buggy policy function, they will share the same bug as production. Separate the expected model or derive permission tables from specifications to reduce that risk.

### 20.3. Verifying Outcomes After Retries

A `403` response does not prove safety if the request already wrote a command to the outbox before denying. Tests must observe late-running events and workers, re-checking under retry timing and conditions.

## 21. Step-by-Step Encapsulation Design Review Process

### Step 1. Write Invariants from the Asset Perspective

Pick high-consequence actions: editing grades, approving/publishing, issuing certificates, exporting PII, changing roles, deleting backups. Record who has authority, on which resources, under which states and conditions.

### Step 2. Map State and Ownership

List caller-controlled vs. server-owned fields, workflow states, relationships, policies, tokens, approvals, revisions, and copied data. Assign an owner to each authoritative source.

### Step 3. Trace Every Path to Side Effects

Include Gateways, controllers, gRPC, queues, workers, batch jobs, admin tools, DB procedures, migrations, caches, storage, KMS, and partners. Mark trust boundaries and the effective principal at each hop.

### Step 4. Design Fine-Grained Command Interfaces

Replace setters/raw updates with actions such as `change_draft_score`, `approve_batch`, `publish_approved_batch`. Accept only required inputs; define preconditions, postconditions, and error semantics.

### Step 5. Place AuthN/AuthZ and Domain Guards with Clear Owners

Separate parsing, authentication, subject/action/resource authorization, and business state validation. `ALLOW` comes from authoritative sources, never self-asserted headers/bodies/messages.

### Step 6. Restrict Bypass Paths and Infrastructure Privileges

Review raw repository APIs, DB roles, RLS, migrations, admin tools, service identities, and KMS grants. Deny unnecessary permissions by default; a compromised process must not be able to edit all tenants.

### Step 7. Protect State Under Concurrency and Workflow Changes

Apply version/conditional writes, approval binding, transaction consistency, and idempotency. Define job expirations, revocation events, accepted/committed semantics, and external side effects.

### Step 8. Inspect Failure Modes and Shared Dependencies

What happens when PDP, IdP, DB, KMS, caches, or queues fail? Never allow `ERROR` → `ALLOW`, and never fall back to high-privilege keys or identities.

### Step 9. Test Invariants by Intentionally Trying Bypass Paths

Use under-privileged actors, wrong tenants, stale states, internal endpoints, event replays, low-privilege DB roles, and admin bypasses. Verify final DB state, events, objects, audits, and responses.

### Step 10. Record Architectural Decisions and Maintain Them

Assign owners for policies, command handlers, DB grants, and approval lifecycles; version APIs/contracts; monitor drift, test coverage, and excess privileges whenever adding tenants, services, or operational paths.

## 22. Trade-Offs: What Does Tighter Encapsulation Cost?

Encapsulation reduces misuse errors, yet applying it mechanically can produce excessive wrappers, chained network calls, or hard-to-operate single bottlenecks.

| Trade-off | Upside | What Must Be Managed |
| --- | --- | --- |
| **Fine-grained command APIs** | Clear permission and side-effect semantics | More operations/contracts; requires governance. |
| **Domain aggregates/state machines** | Centralized state rules, easy to test | Can become bottlenecks or over-complex if merging unrelated boundaries. |
| **PEP on every entry path** | Hard to miss checks in workers/admin/legacy | May add latency; optimize checks appropriately. |
| **Fine-grained DB roles/RLS** | Constrains queries and blast radius | Harder migrations, connection pooling, and policy management. |
| **Reauthorization/revocation** | Stale permissions expire on target SLA | May need stronger consistency and increase PDP/DB load. |
| **Transactional outbox/idempotency** | Reduces inconsistency on retries and duplicate messages | Adds state machines, reconciliation, and monitoring. |
| **Dedicated admin workflows** | Reduces risk of one person breaking invariants | Adds approval steps and emergency-operation overhead. |

**The goal is not maximally wrapping every operation**, but making invariant-violating operations **hard or impossible within designed boundaries** at manageable complexity. Do not turn one authorization flaw into ten wrapper layers that all trust the same forged `is_admin` flag.

### 22.1. When to Split Services vs. Just Separating Classes

If a worker runs untrusted file-processing code whose DB/KMS or filesystem access must be restricted, separating classes inside one process **creates no runtime isolation**. You may need separate workload identities, process/container/VM sandboxes, restricted network egress, and distinct data grants per threat model.

When all logic shares the same trust level and low privilege, a monolith with clear module boundaries and guards is often simpler and easier to test than overly fragmented microservices. Choose based on **privilege paths and compromise impact**, not architectural buzzwords.

## 23. Hands-On Exercise: Protecting Certificate Issuance Authorization Invariants

A platform has `Student Portal`, `Course API`, `Completion Service`, `Certificate Issuer`, `Delivery Worker`, `KMS`, and `Certificate DB`.

Initially:

1. Portal sends `completed=true`, `student_id`, `tenant_id` to the API.
2. Issuance API checks only `role=trainer`, ignoring actor–student–course relationships.
3. `certificate.set_status("ISSUED")` is publicly callable by any service.
4. An internal endpoint accepts `key_id` and `payload`, calling `kms:Sign` under a service account with multi-key access.
5. Delivery Worker shares signing credentials with Issuer.
6. The message queue carries `approved=true` without a job store or approval revision.
7. When Completion Service times out, Issuer allows by default.
8. Certificate DB has a definer-rights function usable to update any record.
9. Permissions are revoked yet pending jobs never expire.
10. Support Admin Tool edits status using a DB admin account without separate auditing.

### 23.1. Requirements

1. Write **four authorization invariants** covering eligibility to issue certificates, tenants, signing keys, and revocation.
2. Classify client-controlled vs. server-owned fields, completion source, and authorized approvers.
3. Design the state machine `REQUESTED → ELIGIBLE → APPROVED → ISSUED`, with `REJECTED/CANCELLED` paths and transition preconditions.
4. Propose public API, command handler, and worker executor APIs that disallow `issue_any(payload, key_id)`.
5. Explain how to prove `ApprovedIssuanceJob` cannot be constructed directly from JSON.
6. Choose separate DB roles, KMS grants, queue ACLs, and service identities for Issuer and Delivery.
7. Write at least three negative tests, one failure test, one concurrency/replay test, one revocation test, and one positive test; inspect final side effects.
8. Select four metrics covering invariants, infrastructure privileges, revocation, and operations.

### 23.2. Suggested Answer Outline

| Invariant | Encapsulation and Enforcement |
| --- | --- |
| Issue only when learner is eligible | `request_issuance` records intent only; `authorize_issuance` reads completion from backend with state/revision guards. |
| Issue only for exact tenant/learner | Identity and resource relation/tenant verified; never derive authority from `tenant_id` in body. |
| Only Issuer signs with purpose-specific key | Narrow executor `issue_approved_job(job_id)`, KMS grants scoped per workload/key. |
| Never use stale approvals/jobs | Job Store enforces revision/expiry/cancel state and idempotent claims; revocation semantics explicitly defined. |
| No arbitrary admin bypass paths | Dedicated maintenance workflow with scope/approval/audit and separate DB role. |

**Proposed public contract:**

```text
POST /v1/certificate-requests
Caller: verified learner / trainer with appropriate permission
Input: course_id, optional requested template (allowlisted)
Authority: completion + student/course/tenant from server
Effect: create issuance request, NOT raw KMS signature
Result: request/job id + authoritative status
```

**Proposed executor contract:**

```text
execute_certificate_job(job_id)
Caller: certificate-issuer-prod identity
Authority: approved job from trusted store + revision/state/expiry
Effect: sign canonical payload using server-selected allowed key
Invariant: no unauthorized issuance, no cross-tenant issue
Failure: no signature if auth/approval unavailable
Audit: initiating actor, effective workload, job, key purpose, outcome
```

**Suggested test suite:** ineligible user submits `completed=true`; Delivery Worker calls KMS `Sign`; tenant A submits student B; Completion Service timeout; two workers claim same job; cancel/revoke before signing; eligible learner receives certificate. Inspect **KMS Sign calls, certificate status, object storage, queue/outbox, and audit**.

**Residual risks:** if Issuer itself is fully compromised and KMS permits it to sign with the key, in-process checks inside Issuer can be bypassed. Assess key scoping, runtime environment, detection, rate limits, and recovery responsibilities. Logic encapsulation is foundational, not the sole barrier.

## 24. Common Mistakes When Preserving Invariants

**1. "One role-checking middleware is enough."** Permissions also depend on resources, tenants, relationships, states, lifetimes, and other entry paths. A single middleware check does not stop batch/worker bypasses.

**2. "Private setters protect the DB."** Any service with raw SQL or admin credentials can still update rows. Corresponding rights and runtime controls are needed.

**3. "Everything goes through one `save(entity)`."** Fields like tenant, approval, role, and status need dedicated commands/guards; generic `save` invites mass assignment and domain invariant bypasses.

**4. "Input is validated so permissions can be trusted."** Valid types, lengths, or schemas do not mean the actor is authorized for the action.

**5. "A valid token suffices for any object."** BOLA/IDOR occurs when knowing another object's ID and the backend fails to check object-level permissions.

**6. "With RLS, even a compromised app cannot read another tenant."** RLS depends on roles, context, owners, and privileges to alter session state; state your assumptions explicitly.

**7. "Checking before commit prevents races."** If conditions depend on other data or change concurrently, transactions/isolation, revisions, or other protocols may be required.

**8. "A queue message with `approved=true` is proof."** Messages can be forged, duplicated, delayed, or stale-revisioned. Workers must verify authoritative jobs/capabilities.

**9. "A cached `ALLOW` lasts forever."** Policies, roles, owners, and workflows change; define TTL, invalidation, and revocation.

**10. "Internal/admin callers are exempt from auditing."** Internal callers can be compromised; admins can override other controls and need dedicated policies.

**11. "Callee has privileges so caller may use them."** Issuer's KMS/DB grants do not prove the user may issue a certificate; prevent confused deputies via narrow APIs.

**12. "A 403 response proves no side effects occurred."** Events may already be queued; workers may execute later. Check DB/outbox/outputs and retries.

**13. "On error, open access to preserve uptime."** Authorization `ERROR` must never turn into `ALLOW`; fail securely per function.

**14. "More abstraction always means more security."** Duplicate wrappers trusting the same forged header add no protection, while increasing complexity and drift risk.

## 25. Review Checklist: "Protecting Authorization Invariants"

- [ ] Defined authorization invariants across **subject, action, resource, tenant, state, expiration, and consequences**.
- [ ] Invariants describe security behavior rather than current controller/middleware names.
- [ ] Server-owned fields (owner, tenant, role, approval, status) cannot be updated arbitrarily from requests.
- [ ] Domain exposes fine-grained commands rather than `update_any` primitives to all callers.
- [ ] Separated `UntrustedRequest`, `VerifiedPrincipal`, `AuthoritativeResource`, `AuthorizedCommand`, and enforcement points.
- [ ] Type names/`private` are not trusted as runtime guarantees; `AuthorizedCommand` creation paths are controlled.
- [ ] User/workload identities are verified from trusted sources, never self-asserted headers/bodies.
- [ ] Resource/tenant/relationship permissions are checked at the proper PEP before operations.
- [ ] Domain state machines enforce transition guards, approval/revision binding, and SoD where needed.
- [ ] Invariants are guaranteed at commit time via suitable transactions/conditional writes/consistency.
- [ ] DB roles, RLS, constraints, object ACLs, and KMS grants reviewed for effective scope and bypass paths.
- [ ] All public, internal, GraphQL, queue, batch, and admin entry paths have equivalent guards or dedicated authoritative workflows.
- [ ] Workers verify jobs/capabilities from trusted sources; messages never self-grant permissions.
- [ ] Idempotency, retries, duplicate events, races/TOCTOU, and permission revocation are explicitly designed.
- [ ] Caches/replicas/search/analytics/exports/backups do not open out-of-policy data leaks or stale permissions.
- [ ] On PDP/IdP/DB/KMS failures, no `allow_on_error`, wildcard permissions, or plaintext fallbacks exist.
- [ ] Role grant/revoke, IAM/KMS changes, and admin actions also follow appropriate workflows/SoD/auditing.
- [ ] Audit/outbox/reconciliation plans exist when side effects span outside one transaction.
- [ ] Positive/negative/failure/concurrency/revocation tests verify final data, events, and objects.
- [ ] Metrics measuring coverage, bypasses, excess privileges, revocation lag, audit, and SLOs have owners.
- [ ] Risks of full service compromise and shared dependencies are documented.
- [ ] Every change to APIs, grants, workers, or migrations triggers invariant review and corresponding tests.

**Conclusion:** **Protecting authorization invariants** means upholding *who may perform which action on which resource in which state* across **every effect-producing path**. Encapsulation turns those rules into commands, state transitions, and interfaces that are hard to misuse; yet real-world security also requires verified principals, least-privilege infrastructure permissions, commit-time guards, handling expired authority, job validation, and defenses on bypass paths. A sound architecture does not just have a `checkPermission()` function; it proves through tests and observability that **no caller, worker, or auxiliary tool can break invariants without explicitly defined authority**.
