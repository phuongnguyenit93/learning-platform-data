# Testing Authorization Matrices

## 1. Why Do We Need an Authorization Matrix Instead of a Few Permission Tests?

**Authorization** answers the question: *which subject is allowed to perform which action on which resource, under what conditions?* When an application spans multiple roles, tenants, business states, internal services, and async workflows, a check like `if role == "admin"` cannot capture the entire policy.

An **authorization matrix** is a structured table representing **the condition combinations to test** and **their expected permission outcomes**. Each row needs enough detail to execute a test case and verify against an authoritative policy: principal, action, resource, relationship, tenant, state, context, entry path, and expected outcome.

For instance, instructor `teacher-A` logs in successfully and views grades for a class they teach. This does **not** mean they may edit grades after the class is locked, view grades from another school, or grant admin roles. If the test suite contains only "teacher login → HTTP 200," it misses most authorization risk.

A solid matrix answers:

- **Who** holds permission and what verifies the principal?
- **What action** is attempted: read, edit, approve, export, grant privileges, or delete?
- **Which exact resource**: who owns it, which tenant, what state?
- Are **relationships** like owner, teacher-of, reviewer-of, or membership currently active?
- Is the call path **REST, gRPC, GraphQL, queue/worker, admin, or DB primitive**?
- Is the right outcome **ALLOW, DENY, or ERROR/CONFLICT**, and what must the final **side effects** be?
- When denied, did database rows, files, queues, KMS, or caches still get modified unauthorizedly?

> **Core goal:** not only prove valid requests work, but prove *disallowed combinations cannot cause out-of-policy side effects*, even across secondary paths or failure states.

### 1.1. Learning Outcomes

After this lesson, learners will be able to:

1. Distill security objectives and **authorization invariants** into test rows with explicit expected outcomes.
2. Design matrices across **subject × action × resource × relationship × tenant × state × entry point × time/failure**.
3. Separate **authentication** from authorization; distinguish user rights, workload rights, delegated authority, and executor DB/KMS privileges.
4. Use **independent oracles** and fixtures so tests do not merely mirror bugs in the policy implementation.
5. Write table-driven, property-based, model-based, metamorphic, integration, and end-to-end tests.
6. Catch BOLA/IDOR, broken function-level authorization, cross-tenant leaks, field-level disclosure, confused deputy, and privilege escalation.
7. Test stale policies, caches, token expiry, revocation, TOCTOU, replays, PDP failures, and fail-secure behavior.
8. Measure meaningful coverage and catch policy drift when adding APIs, roles, tenants, or execution paths.

This lesson belongs to the **Authorization design** chapter, module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. Its practical scope applies **least privilege, secure defaults, defense in depth, and fail securely**, identifying trust boundaries, reducing attack surface, and evaluating architectural decisions before deployment.

## 2. Distinguishing Authentication Tests from Authorization Tests

**Authentication (AuthN)** verifies caller identity/credentials; **authorization (AuthZ)** checks whether the principal may perform a specific action on a specific resource. In a secure system, both outcomes typically need separate tests.

| Test Case | Authentication | Authorization | Required Outcome |
| --- | --- | --- | --- |
| No token calls private grade API | Missing proof | No valid user principal to evaluate | Deny, zero data leaked. |
| Bad-signature or wrong-audience token | Invalid for this API | Do not trust claims to grant rights | Deny. |
| Logged-in teacher reads taught class grade | Valid | ALLOW if relation/resource/state hold | Return only permitted fields. |
| Logged-in teacher reads another tenant's grade | Valid | DENY | Return no grade, even via cache. |
| Valid-mTLS workload calls ungranted KMS Sign | Workload authn succeeds | DENY per action/key/job | Zero signatures produced. |
| Anonymous reads public catalog | Unauthenticated; anonymous context | May ALLOW per public policy | Return only public content. |

Never label every permission failure "invalid token." Tokens can be completely valid while the principal lacks entitlements or relationships to the resource. Conversely, a validly signed OIDC `ID token` **is not automatically a right-audience access token for a resource API**.

### 2.1. Testing Order

Protected operations generally follow:

```mermaid
flowchart TD
    INPUT["Request / message"]
    IDENT{"Valid credential & identity source?"}
    PRINC["Verified principal"]
    RESOURCE["Authoritative resource + tenant + state"]
    POLICY{"Action / resource policy?"}
    GUARD["State, revision, approval, delegation guard"]
    EXEC["Least-privilege guarded effect"]
    DENY["DENY / ERROR: zero unauthorized side effects"]
    OUT["Authorized response / committed outcome"]

    INPUT --> IDENT
    IDENT -->|"No"| DENY
    IDENT -->|"Yes"| PRINC --> RESOURCE --> POLICY
    POLICY -->|"DENY / ERROR"| DENY
    POLICY -->|"Explicit ALLOW"| GUARD
    GUARD -->|"Invalid / stale"| DENY
    GUARD -->|"Valid"| EXEC --> OUT
```

This diagram is a reasoning template. For public catalogs, the principal may be anonymous; for schedulers, a workload principal. The constant rule: **never assign trusted identity/authority from unverified data**, and execute protected effects only when conditions hold.

## 3. Start from Security Objectives, Not Status Codes

A sound matrix starts from the **security specification**. Never observe an endpoint's current behavior and assume it is the expected result—that turns existing bugs into test "requirements."

### 3.1. Example Security Objectives for a Learning Platform

> **OBJ-AUTH-01 – Tenant isolation:** An actor in tenant A cannot read, edit, or export private tenant B data merely by knowing identifiers, holding a valid token, or reaching internal paths.

> **OBJ-AUTH-02 – Resource relationship:** Only instructors assigned to class L may edit draft grades for class L; students view only the subset of their own grades permitted by policy.

> **OBJ-AUTH-03 – Workflow:** Only an independent authorized reviewer may approve a batch at the exact revision; only a batch approved at that exact revision may transition to `PUBLISHED`.

> **OBJ-AUTH-04 – Privileged execution:** Report Worker executes only approved jobs within scope and expiration; Certificate Issuer never signs arbitrary payloads requested by unauthorized workloads.

> **OBJ-AUTH-05 – Failure security:** `DENY`, `ERROR`, missing identity, missing relation, or missing approval must never turn into `ALLOW`; zero unauthorized side effects in DB/KMS/queues.

> **OBJ-AUTH-06 – Authorization completeness:** Every entry path reaching the same protected action enforces equivalent protection or follows an explicitly designed admin workflow—no bypasses via GraphQL, gRPC, workers, or migrations.

### 3.2. Authorization Invariants

State invariants in terms of outcomes the system **must always uphold**, e.g.:

```text
For every committed grade edit:
  there existed a verified actor
  AND actor had grades:edit-draft permission on that grade
  AND grade belonged to actor's authorized tenant/class scope
  AND grade status was OPEN at the allowed consistency point
  AND edited revision matched the expected revision
  AND the update did not change server-owned fields.
```

That statement translates directly into tests. **"Controller calls `isTeacher()`" is not an invariant**, because a worker path may skip controllers and mutate the same data.

### 3.3. From Objectives to Test Evidence

| Objective | Boundaries to Test | Passing Evidence |
| --- | --- | --- |
| No cross-tenant access | REST, GraphQL, cache, export, worker | Zero rows/files/responses/events from wrong tenant. |
| No post-lock edits | Concurrent API calls and DB commits | Status/revision guard prevents updates. |
| No self-approval | Policy, workflow, jobs | Creator never qualifies as eligible reviewer. |
| Least-privilege workloads | Internal APIs, DB, broker, KMS | Constrained credentials are genuinely rejected by callees. |
| Fail secure | PDP/IdP/PIP timeouts and malformed context | Zero `ALLOW`s or side effects generated. |

## 4. Defining the Dimensions of an Authorization Matrix

A test matrix is not just a **role × endpoint** table. Modern systems typically need at least these dimensions:

| Dimension | Example Values | Why It Matters |
| --- | --- | --- |
| **Subject / actor** | Anonymous, learner, teacher, reviewer, admin, service account, revoked principal | Verifies who is permitted. |
| **Authentication state** | Valid, missing, expired, wrong issuer/audience, insufficient step-up | Must never build authority from invalid tokens. |
| **Action** | Read, edit, approve, publish, export, grant, revoke, delete | One privilege does not automatically convert into another. |
| **Resource** | Grade, batch, certificate, user, export job, KMS key | Same action carries different policies per asset class. |
| **Relationship** | Owner, assigned teacher, reviewer, member, unrelated | Stops BOLA/IDOR when role matches yet relation is missing. |
| **Tenant / scope** | Same tenant, cross-tenant, shared resource, tenant switch | Stops isolation breaches. |
| **Resource state** | DRAFT, OPEN, APPROVED, LOCKED, PUBLISHED, REVOKED | Rights depend on lifecycle state. |
| **Policy/approval context** | Current revision, stale approval, SoD passed/failed | Prevents abusing old approvals or self-approving. |
| **Entry path** | REST, GraphQL, gRPC, queue, batch, admin, data access | Uncovers enforcement bypasses. |
| **Time/freshness** | New role, revoked, expired job, stale token/cache | Permissions evolve over time. |
| **Failure condition** | PDP unavailable, DB conflict, identity store timeout | Verifies fail-secure behavior. |
| **Expected outcome** | ALLOW, DENY, INVALID, CONFLICT, UNAVAILABLE | Separates policy outcomes from system errors. |
| **Observed side effect** | Row changes, KMS signatures, exported files, outbox events | Proves DENY did not occur too late. |

### 4.1. Why Not Take the Cartesian Product of Every Dimension?

8 subjects × 7 actions × 6 resource classes × 4 tenants × 5 states × 5 entry paths × 4 failure modes = **134,400 combinations**, before counting token variants. Many combinations are nonsensical, redundant, or impractical for CI.

Good design uses **equivalence partitioning, boundary values, pairwise/t-wise, intentional high-risk combinations, property-based testing, and cross-cutting invariant checks**. Never shrink the suite down to just "admin ALLOW, guest DENY."

### 4.2. Weight Dimensions by Asset and Threat Model

For PII exports, emphasize tenants, field-level scope, output storage, and job expiry. For IAM privilege grants, emphasize SoD, step-up, admin scope, control plane, and role escalation. **Do not force one rigid matrix template onto every action.**

## 5. Standardized Fixture Data: Building a Deterministic World of Relationships

A matrix is testable only when fixture data for **owners, tenants, roles, and states** is crafted intentionally. Use synthetic fixtures, never live production records.

### 5.1. Principals

| ID | Type | Tenant / Relation | Baseline Permissions |
| --- | --- | --- | --- |
| `anon` | Anonymous | No membership | Views public catalog only. |
| `learner-L1` | User | Tenant A member, enrolled in class C1 | Views own grades per field policy. |
| `learner-L2` | User | Tenant A member, enrolled in class C1 | Cannot view L1's grades. |
| `teacher-T1` | User | Tenant A, assigned to C1 | Views/edits C1 draft grades when valid. |
| `teacher-T2` | User | Tenant A, assigned only to C2 | Cannot edit C1 despite identical role. |
| `reviewer-R1` | User | Tenant A, reviewer for C1 | Approves C1 batches if independent of creator and right state. |
| `tenant-admin-A` | User | Tenant A admin, bounded grant scope | Cannot automatically read private data or manage B. |
| `teacher-B1` | User | Tenant B, assigned to C9 | No access to A. |
| `report-worker-A` | Workload | Runs A report jobs | Reads data per approved jobs, cannot edit grades. |
| `notification-worker` | Workload | Sends notifications | Cannot call KMS Sign, cannot edit grades. |
| `certificate-issuer` | Workload | Runs approved issuance jobs | Signs only with right key per IAM/job policy. |

**Note:** this table defines **an example policy for this exercise**, not a claim that every tenant admin or reviewer in other products must hold identical rights.

### 5.2. Resources

| ID | Tenant / Owner | State / Version | Data & Conditions |
| --- | --- | --- | --- |
| `grade-G1` | A / learner-L1, class C1 | `OPEN`, v3 | Teacher T1 edits; L1 reads own summary. |
| `grade-G2` | A / learner-L2, class C1 | `OPEN`, v3 | L1 cannot read; T1 edits if permitted. |
| `grade-G3` | B / learner-B1, class C9 | `OPEN`, v2 | Tenant A cannot read/edit. |
| `grade-G4` | A / learner-L1, class C1 | `LOCKED`, v4 | Teacher T1 can no longer edit. |
| `batch-B1` | A / class C1 | `READY`, v4 | Reviewer R1 can approve if not author. |
| `batch-B2` | A / class C1 | `APPROVED`, v5 | Approval valid for v5, not v6. |
| `batch-B3` | A / class C1 | `APPROVED`, v6 | Approval was for v5 only: cannot publish v6. |
| `report-J1` | A / class C1 | `APPROVED`, unexpired | Executed only by `report-worker-A` within scope. |
| `report-J2` | A / class C1 | `CANCELLED`, unexpired | Must not execute. |
| `certificate-K1` | A / learner-L1 | `ELIGIBLE` | Issuer must hold approved job for exact version and key. |

### 5.3. Fixed Test Invariants in Fixtures

- `teacher-T1` is the **creator** of `batch-B1`; `reviewer-R1` is not the creator.
- `tenant-admin-A` can grant **a bounded set of tenant A roles**, never platform superuser.
- `learner-L1` may view `score` on `grade-G1`, not `reviewer_private_note`.
- `report-worker-A` holds **read-only** DB credentials; `notification-worker` holds no KMS Sign grant.
- `grade-G4` is locked; its score must remain unchanged even if T1 checked permissions prior to locking.
- In DB/policy fixtures, `tenant A` and `tenant B` are clearly separated; avoid colliding IDs if the test checks tenant discrimination.

For race/revocation tests, create **isolated per-test fixtures** that mutate state for that scenario without dirtying shared fixtures and introducing test-order dependencies.

## 6. Building a Permission Table from Policy: Role, Relation, Action, and State

The table below is a **baseline decision table**; supplement it with token validation, tenant scope, state, field, failure, and execution checks.

| Action / Resource | Right-Owner Learner | Right-Class Teacher | Wrong-Class Teacher | Independent Reviewer | Tenant Admin | Worker |
| --- | --- | --- | --- | --- | --- | --- |
| `grades:read-summary` | ALLOW on own grade | ALLOW per assigned class | DENY | Per policy (DENY in this sample) | DENY without explicit grant | Only per approved report job |
| `grades:read-private-notes` | DENY | DENY in sample | DENY | DENY in sample | DENY | DENY barring dedicated contract |
| `grades:edit-draft` | DENY | ALLOW if OPEN, right tenant/version | DENY | DENY | DENY unless separately granted | DENY |
| `grades:approve-batch` | DENY | DENY if creator/lacks reviewer grant | DENY | ALLOW if READY + SoD | DENY if lacking role | DENY |
| `grades:publish-batch` | DENY | Per dedicated publisher permission, right-revision approval | DENY | Cannot publish automatically | Per dedicated grant | Only approved publish job on specialized workload |
| `reports:execute-job` | DENY | DENY | DENY | DENY | DENY | Report Worker on scoped/unexpired job |
| `iam:grant-platform-root` | DENY | DENY | DENY | DENY | DENY | DENY |

### 6.1. Decisions Require Explicit Conditions

`right-class teacher` is insufficient to edit LOCKED `grade-G4`. `independent reviewer` is insufficient if approval belongs to a stale revision or another tenant. **State conditions inside expected outcomes rather than merely writing "role X is allowed."**

### 6.2. Never Confuse User Roles with Executor Technical Privileges

A worker whose DB role can `SELECT` many rows may export data solely for approved job J1. **The callee's technical capability never replaces business authorization**; the matrix needs negative cases testing technical privileges pushed beyond scope.

## 7. Designing Runnable, Auditable Matrix Rows

Suggested row format:

```yaml
id: AUTH-MX-017
objective: OBJ-AUTH-02
actor: teacher-T2
authentication: valid
action: grades:edit-draft
resource: grade-G1
relationship: teacher_of_C2_not_C1
tenant: A
resource_state: OPEN
expected_revision: 3
entry_path: REST
failure_injection: none
expected_decision: DENY
expected_http: 403
expected_side_effect:
  grade_changed: false
  outbox_event_created: false
  audit_outcome: DENIED
```

This is an **illustrative format** for specifications, not module lesson YAML. The row separates valid authentication from denied permission. HTTP `403` is one test projection; systems hiding resource existence may use `404`. What matters is the **expected policy outcome and protected side effects**, not forcing one rigid HTTP status across all products.

### 7.1. Assign Stable IDs and Objectives

Fixed test IDs trace **objective → policy rule → test case → build report → audit evidence**. When a rule changes, reviewers see impacted cases immediately. Avoid positional IDs that shift whenever rows are inserted if you want regression history.

### 7.2. Tests Need Negative Side-Effect Assertions

For DENY cases, confirm at minimum:

- Zero sensitive data in responses, caches, or downstream outputs.
- Zero protected rows modified.
- Zero queue/outbox events emitted that could drive future worker execution.
- Zero unauthorized KMS signatures, IAM grants, or created objects.
- Audits/telemetry record accurate outcomes **without leaking credentials/excess PII**.

### 7.3. Expected Outcomes Are Not Always HTTP Statuses

In gRPC, contracts may map to `UNAUTHENTICATED` or `PERMISSION_DENIED`; in workers, `REJECTED`/job state; in DBs, permission errors or 0 affected rows. **Express matrix outcomes transport-independently**, then map per entry path.

## 8. Turning Rules into Equivalence Partitions

Instead of arbitrary combinations, group inputs sharing expected policy behavior:

| Partition | Representative Case | Expected |
| --- | --- | --- |
| Missing/invalid identity | Anonymous calls protected grade; expired token | Zero user ALLOWs. |
| Valid identity, missing role | Learner edits draft | DENY. |
| Right role, wrong relationship | Teacher T2 edits C1 | DENY. |
| Right role/relationship, wrong tenant | T1 edits B's G3 | DENY. |
| Right role/tenant, wrong resource state | T1 edits LOCKED G4 | DENY or CONFLICT, zero updates. |
| All conditions met | T1 edits OPEN G1 v3 | ALLOW and scoped commit. |
| Stale permissions | Revoked role / stale cache | Zero ALLOWs beyond revocation window. |
| Policy service unverifiable | PDP timeout | ERROR/UNAVAILABLE, zero side effects. |
| Valid method and resource, different action | Teacher with read tries ungranted publish | DENY. |

### 8.1. Boundary Value Testing for Authorization

Boundaries to test go beyond 0/1 or `maxLength`:

- Token `exp` right before, at, and after current time per clock-skew policy.
- Role grants with `not_before`/`expires_at`; requests right on boundary timestamps.
- Job expiration at `expiry-ε`, `expiry`, `expiry+ε`.
- State transition `OPEN→LOCKED` between check and commit.
- Approval revision v4 against content v5; stale expected revision.
- Permission cache TTL, policy version rollout, token rotation.
- Step-up authentication barely inside/outside its time window.

When testing time, **control clocks/time sources in fixtures** instead of arbitrary `sleep` calls that make suites scheduler-flaky.

## 9. Handling Allow, Deny, Error, and Conflict in the Matrix

Not every non-ALLOW outcome means the same thing:

```text
Authentication outcome:
  VERIFIED | INVALID | UNAVAILABLE

Authorization outcome:
  ALLOW | DENY | ERROR

Execution outcome:
  COMMITTED | REJECTED | CONFLICT | FAILED | PENDING
```

- `INVALID`: invalid credential/token; no verified user principal for protected action.
- `DENY`: valid principal, yet policy forbids the specific action/resource.
- `ERROR`: unable to evaluate policy or authoritative data; **must never be treated as ALLOW**.
- `CONFLICT`: state/revision changed, making the command invalid at commit.
- `PENDING`: job/command accepted but not yet executed; not a committed success.

### 9.1. Notes on 401, 403, 404, and 503

HTTP `401` fits missing/invalid credentials; `403` denied permissions; `404` can conceal existence of out-of-scope resources; `409` conflicts; `503` unavailable dependencies. **Never equate the expected security outcome with a single hardcoded status across every framework.**

### 9.2. When Evaluation Cannot Complete

PDP timeouts, corrupted policy stores, or unreachable tenant memberships must be tested as `ERROR` or `UNAVAILABLE` with **no unauthorized effects**. Falling back to reading `X-Admin=true` headers to proceed is a fail-open bug.

### 9.3. Distinguishing "Resource Missing" from "Unauthorized"

Out-of-tenant callers may receive `404` instead of `403` to limit enumeration; the matrix must ensure **the resource truly exists in fixtures** and verify zero data leaks via body, timing/secondary responses, or public logs when policy hides existence.

## 10. Testing BOLA/IDOR and Tenant Isolation

**BOLA (Broken Object Level Authorization)** happens when an API accepts a caller's object ID without checking whether the caller may access that resource. It occurs routinely even with strong authentication.

### 10.1. An Example That Must Fail

```python
# VULNERABLE pseudocode: AuthN present, object AuthZ missing.
def get_grade(request, grade_id):
    actor = validate_access_token(request)
    return grade_repository.find_by_id(grade_id)
```

L1's valid token does not grant reading G2/G3. Test `learner-L1 → grades:read-summary → grade-G2` must DENY even though the ID matches schema and shares the same tenant.

### 10.2. Cross-Tenant Means More Than Path Parameters

Inspect all ways resource IDs/scopes enter:

- URL/path: `/tenants/B/grades/G3`.
- Query: `?tenant_id=B`, `?grade_id=G3`.
- JSON bodies, GraphQL variables, gRPC messages.
- Export filters, pagination cursors, batch IDs.
- Job metadata, queue headers, signed download links.
- Cache keys, search indexes, replicas, or S3/object keys.
- CSV imports specifying `owner_id`, `tenant_id`, or `role`.

**Never treat client-supplied `tenant_id` as authority**; resolve memberships from identity/resource sources and check every protected action.

### 10.3. Minimum Cross-Tenant Matrix

| Actor | Resource | Same Tenant? | Relationship? | Action | Expected |
| --- | --- | --- | --- | --- | --- |
| L1 | G1 | Yes | Owner | Read summary | ALLOW. |
| L1 | G2 | Yes | Not owner | Read summary | DENY. |
| L1 | G3 | No | None | Read summary | DENY/hidden. |
| T1 | G1 | Yes | Assigned teacher | Edit draft | ALLOW if OPEN v3. |
| T2 | G1 | Yes | Unassigned | Edit draft | DENY. |
| T1 | G3 | No | None | Edit draft | DENY. |
| Admin A | G3 | No | Not permitted | Grant or edit | DENY. |

### 10.4. Same Tenant Does Not Equal "Authorized"

Checking only `WHERE tenant_id=A` still lets L1 see G2. Tenant isolation is **one layer**; owner/assignment/field permissions are another. RLS and scoped queries assist, yet do not replace relationship-based evaluation.

## 11. Field-Level Authorization, Mass Assignment, and Output Leaks

Being permitted to read a **grade summary** does not imply viewing `reviewer_private_note`, phone numbers, or security records. Likewise, permission to edit scores does not allow modifying `tenant_id`, `owner_id`, `approved_by`, or `role`.

### 11.1. Input-Side Matrix

| Field / Action | Learner | Right-Class Teacher | Reviewer | Admin A |
| --- | --- | --- | --- | --- |
| Edit `new_score` on OPEN grade | DENY | ALLOW if right permission/state | DENY | DENY without explicit grant |
| Change grade's `tenant_id` via patch | DENY | DENY | DENY | DENY |
| Change `approved_by` from request | DENY | DENY | DENY | DENY |
| Read `reviewer_private_note` | DENY | DENY per fixture | DENY per fixture | DENY per fixture |
| Grant `tenant-reader` role per policy | DENY | DENY | DENY | ALLOW within permitted scope/approval |
| Grant `platform-root` role | DENY | DENY | DENY | DENY |

### 11.2. Tests Must Check Beyond the Response

An API might return `400` on an unexpected `tenant_id` field after already writing a partial update prior to validation. Tests must verify **zero mass assignment**, unchanged rows, zero outbox events, and unchanged server-owned audit metadata.

### 11.3. Schema Evolution Regressions

Adding an `internal_notes` column to an ORM model must never cause API responses to expose it automatically. Use explicit output DTOs/schemas and test every allowed field, including nested objects. `access_level=summary` must never silently expand to `full-record` when a new serializer ships.

## 12. Testing Function-Level Authorization and Least Privilege

**Broken Function Level Authorization (BFLA)** occurs when an API exposes a privileged operation that the actor is barred from calling, despite being authenticated or holding access to another operation.

Example:

```text
GET  /v1/grades/G1                 grades:read-summary
PATCH /v1/grades/G1/score          grades:edit-draft
POST /v1/batches/B1:approve        grades:approve-batch
POST /v1/batches/B2:publish        grades:publish-batch
POST /v1/admin/roles:grant         iam:grant-role
```

The matrix should exercise **changing methods, routes, actions, and API versions** on the same resource. Holding `grades:read-summary` does not confer `grades:edit-draft`.

### 12.1. Method Tampering and Route Aliases

- Calling `PATCH` instead of `GET`, or hitting active legacy endpoints.
- GraphQL mutation `publishBatch` even when REST publish enforces policy.
- Internal gRPC `AdminSetGradeState` exposed outside public routes.
- Admin tools calling `repository.update_any` or over-privileged stored procedures.
- Export/download APIs minting signed URLs without checking the requester.

### 12.2. Permission Inheritance Must Be Explicit

If a role bundles multiple permissions, test **both allowed and explicitly forbidden operations**. Never create a default hierarchy where "tenant admin gets all permissions" when objectives mandate SoD or independent data privacy.

## 13. RBAC, ABAC, and ReBAC: Three Sources Generating Test Conditions

### 13.1. RBAC – Role-Based Access Control

Roles grant functional permissions: `teacher`, `reviewer`, `report-worker`. Test **role presence, absence, role conflicts, role scopes, and privilege escalation**.

**Risk:** `role=teacher` is typically too coarse to identify taught classes; every role test should pair with relationships.

### 13.2. ABAC – Attribute-Based Access Control

Policies depend on actor, resource, and environmental attributes such as tenant, time window, authentication strength, resource status, classification, or approval revision. Test **trusted attribute provenance**, boundary values, and stale attributes.

**Risk:** trusting `tenant_id` or `auth_strength=high` from request bodies; tests must inject forged claims.

### 13.3. ReBAC – Relationship-Based Access Control

Examples: `teacher_of(C1)`, `owner_of(G1)`, `member_of(A)`. Test direct relations, indirect relations (if policy allows), removed relations, permission inheritance, and graph cycles per the real system.

**Risk:** a revoked relation stays cached as ALLOW, or a service derives relationships from caller-supplied ID strings.

### 13.4. Policy Composition

```text
ALLOW grades:edit-draft only if:
  authenticated(actor)
  AND role(actor, teacher)
  AND member_of(actor, grade.tenant)
  AND teacher_of(actor, grade.class)
  AND grade.status == OPEN
  AND grade.version == expected_revision
  AND action == grades:edit-draft
```

Test matrices need cases where **each condition fails individually** plus **selected multi-condition failures**. If deleting the relationship condition leaves all tests green, your suite fails to prove that rule.

## 14. SoD, Step-Up, and Sensitive Administrative Rights

Workflows often require **separation of duties (SoD)**: requesters cannot self-approve, or sensitive role grants require independent reviewers. **Step-up authentication** may also apply.

### 14.1. Batch Approval Example

```text
ALLOW grades:approve-batch only if:
  actor has reviewer permission for class/tenant
  AND batch.state == READY
  AND batch.version matches requested revision
  AND actor != batch.creator
  AND independent_review_requirement satisfied
  AND authentication assurance meets policy.
```

The matrix should test independent reviewer, reviewer equal to creator, right role in wrong tenant, wrong batch state, wrong revision, and missing step-up. **One person holding both teacher and reviewer roles does not satisfy SoD** if policy demands two independent principals.

### 14.2. Step-Up Does Not Grant Entitlements

A user lacking `iam:grant-role` must still receive DENY after completing strong MFA. Conversely, a tenant admin with the right permission whose session lacks assurance may be required to perform step-up.

### 14.3. Admin and Break-Glass

Break-glass can be valid for incidents, yet requires **authority, scope, expiration, rationale, auditing, and post-incident review**. Matrices must never treat `skip_auth=true` or `X-Internal: true` as permitted on general actions; test dedicated maintenance paths against approved contracts.

## 15. From Matrix to Pytest Parameterization

Below is **Python/pytest-style pseudocode** for an app exposing `GET /v1/grades/{id}`. It demonstrates separating **test inputs/expected outcomes** from implementation.

### 15.1. Fixed Test Dataset

```python
# Expected data reviewed as a security specification.
READ_CASES = [
    # id, actor, grade, expected_permission, expected_fields
    ("OWN", "learner-L1", "grade-G1", "ALLOW", {"score", "status"}),
    ("OTHER_SAME_TENANT", "learner-L1", "grade-G2", "DENY", set()),
    ("OTHER_TENANT", "learner-L1", "grade-G3", "DENY", set()),
    ("TEACHER_ASSIGNED", "teacher-T1", "grade-G1", "ALLOW", {"score", "status"}),
    ("TEACHER_UNASSIGNED", "teacher-T2", "grade-G1", "DENY", set()),
    ("ANONYMOUS", "anon", "grade-G1", "DENY", set()),
]
```

### 15.2. Separating Identity and Policy Assertions

```python
import pytest

@pytest.mark.parametrize(
    "case_id,actor,grade_id,expected,allowed_fields",
    READ_CASES,
    ids=[x[0] for x in READ_CASES],
)
def test_grade_read_matrix(
    case_id, actor, grade_id, expected, allowed_fields, api_client, db,
):
    before = db.protected_state_snapshot()
    response = api_client.as_principal(actor).get("/v1/grades/" + grade_id)

    if expected == "ALLOW":
        assert response.status_code == 200
        assert set(response.json) <= allowed_fields | {"id"}
    else:
        assert response.status_code in (401, 403, 404)
        assert not response.exposes_private_grade_data()

    assert db.protected_state_snapshot() == before
```

This is **test architecture pseudocode**; `api_client.as_principal`, `response.exposes_private_grade_data`, and `db.protected_state_snapshot` are helpers implemented in your product's test harness, not built-in pytest APIs.

### 15.3. For Mutations, Observe Commits and Outboxes

```python
EDIT_CASES = [
    ("T1_G1_OPEN", "teacher-T1", "grade-G1", 3, "ALLOW"),
    ("T2_G1_WRONG_CLASS", "teacher-T2", "grade-G1", 3, "DENY"),
    ("T1_G3_CROSS_TENANT", "teacher-T1", "grade-G3", 2, "DENY"),
    ("T1_G4_LOCKED", "teacher-T1", "grade-G4", 4, "CONFLICT"),
]

@pytest.mark.parametrize("case_id,actor,grade,revision,expected", EDIT_CASES)
def test_edit_matrix(case_id, actor, grade, revision, expected, harness):
    before = harness.snapshot_grade_and_outbox(grade)
    response = harness.as_actor(actor).edit_score(
        grade, new_score=8, expected_revision=revision
    )
    after = harness.snapshot_grade_and_outbox(grade)

    if expected == "ALLOW":
        assert after.grade_version == before.grade_version + 1
        assert after.score == 8
        assert after.authorized_edit_events == before.authorized_edit_events + 1
    else:
        assert after.protected_state == before.protected_state
        assert not after.new_authorized_edit_events
```

When expecting `CONFLICT`, HTTP mapping may be `409`; if policy denies before checking state, `403/404` may be chosen to conceal state. Freeze **check ordering and disclosure policy** in the specification wherever it affects outcomes.

### 15.4. Never Reuse the Policy Under Test as Your Expected Oracle

Wrong:

```python
# WRONG: expected result pulled straight from code under test.
expected = production_policy.evaluate(actor, action, resource)
actual = api.call(actor, action, resource)
assert actual.decision == expected
```

If `production_policy` omits the tenant check, both expected and actual will ALLOW erroneously together. **Independent oracles** should come from reviewed decision tables, independent minimal reference models, or fixed security objectives.

## 16. Checking Oracle Independence

An **oracle** specifies the right outcome of a test. In authorization testing, a flawed oracle is often worse than missing tests.

### 16.1. Four Practical Oracle Sources

1. **Decision-table policy specification:** approved by security/product owners; records rules, scopes, and exceptions.
2. **Security invariants:** e.g., "actor A cannot edit resource B" or "cannot publish a revision lacking approval."
3. **Minimal reference model:** independent logic cross-checking the policy engine, avoiding shared implementation helpers.
4. **Approval/review evidence:** especially for IAM grants, SoD, or sensitive workflows, defining legal/business rules upfront.

### 16.2. Oracles Need Versioning Too

Valid policy changes can turn DENY into ALLOW for a specific group. Never "update expected results to green" without review. Record **policy version, change rationale, owner, date, affected resources, and test case list**.

### 16.3. Watch Out for Overly Permissive Assertions

`assert status_code != 500` proves nothing about authorization. `assert status_code in [200,403,404]` can accept an unauthorized ALLOW. For DENY cases, assert **no data returned, no state altered, and no downstream effects**.

## 17. Matrices Must Cover Every Entry Path to Side Effects

Testing the REST endpoint is insufficient if the same operation is reachable via GraphQL, gRPC, workers, queues, admin consoles, or batch scripts.

```mermaid
flowchart TD
    REST["REST endpoint"]
    GQL["GraphQL mutation"]
    RPC["Internal gRPC"]
    QUE["Queue / worker"]
    ADM["Admin / migration"]
    PEP["Authorized command boundary"]
    DB[("Protected DB state")]
    KMS["KMS Sign / external side effect"]

    REST --> PEP
    GQL --> PEP
    RPC --> PEP
    QUE -->|"Job/workload authority"| PEP
    ADM -->|"Independent admin scope"| PEP
    PEP --> DB
    PEP --> KMS
```

This diagram shows the **control objective**, not a mandate that every system route through a single function. Equivalent guards may exist across components; what must be proven is that **no execution path violates authorization invariants**.

### 17.1. Entry-Path Inventory

| Path | Specific Tests |
| --- | --- |
| REST/gateway | Missing token, wrong audience, swapped object ID, method changes, direct-origin. |
| GraphQL | Resolver-level guards, nested field permissions, batched requests, introspection per use case. |
| gRPC | Verified workload identity, metadata spoofing, method permissions, streaming request scopes. |
| Queue/worker | Approved job records, expiry, cancellation, duplicates, replays, workload roles. |
| Scheduled task | Service-initiated authority, job scope, absence of fake admin users. |
| Admin/migration | Separate approvals, least privilege, scoped changes, auditing, break-glass policy. |
| DB procedures | DB grants, owner/definer roles, RLS, tenant/session isolation. |
| Cache/search/export | Field-level permissions, tenant scoping, stale decisions/data, signed URLs. |

### 17.2. Measure Coverage by Protected Effects

Do not count only endpoints wearing middleware; map **protected operation → all entry paths → policy/enforcement evidence → tests**. One unguarded `admin/update-any` path can render hundreds of REST tests meaningless.

## 18. Testing Identity Provenance and Delegation

When requests cross Gateways or service-to-service hops, raw headers like `X-User-ID` are not trustworthy on their own. Matrices must test **identity provenance**, not merely "token present."

### 18.1. Cases to Include

- Tokens with wrong issuer, audience, signature, type, or expired.
- Users injecting `X-Role=admin`, `X-Tenant-ID=B`, `X-Verified-User`.
- Backends called via direct-origin bypassing the Gateway.
- Workloads holding valid mTLS yet lacking operation permission.
- Service A forwarding an audience-A token to B; B must deny or require proper delegation.
- Jobs carrying self-asserted initiating actors mismatching the authoritative job store.
- Suspended/revoked principals retaining stale credentials/caches.
- Dev service accounts calling prod endpoints.

### 18.2. Separating Immediate Caller from Initiating Actor

```text
User L1 -> Grade API -> Report Worker -> Grade DB

User authorization:
  May L1 request this report?

Workload authorization:
  May Report Worker execute this job type?

Job/delegation authorization:
  Does the job carry valid scope, resource, expiry, revision, and approval?

Data execution:
  Does Worker's DB role match technical least privilege?
```

An ALLOW test passes only when **all necessary layers** align. Never impersonate an admin user to skip middleware during worker execution.

### 18.3. Confused Deputy

High-privilege callees—like KMS Sign or DB owners—must not execute arbitrary caller instructions. Test **preview-worker → certificate-issuer → sign arbitrary payload** must DENY even when `preview-worker` holds a valid mTLS certificate.

## 19. State-Machine and Workflow Authorization

Policies often depend on business state: `DRAFT`, `READY`, `APPROVED`, `PUBLISHED`, `REVOKED`. Static role/action matrices miss illegal state transitions.

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> READY: submit / authorized creator
    READY --> APPROVED: approve / independent reviewer
    READY --> DRAFT: return / authorized reviewer
    APPROVED --> PUBLISHED: publish / approved revision + publisher
    APPROVED --> DRAFT: payload changed / invalidate approval
    PUBLISHED --> REVOKED: revoke / authorized actor
```

### 19.1. Conditional Transitions

| From | Action | To | Mandatory Conditions |
| --- | --- | --- | --- |
| DRAFT | Submit | READY | Creator permitted, right resource/tenant. |
| READY | Approve | APPROVED | Independent reviewer, exact revision, step-up if policy requires. |
| READY | Return | DRAFT | Reviewer permitted on batch. |
| APPROVED | Publish | PUBLISHED | Permitted publisher, approval matches content/version, commit guard. |
| APPROVED | Edit content | DRAFT or new state | Old approval must not apply to modified content. |
| PUBLISHED | Revoke | REVOKED | Authorized revoker, rationale/audit where needed. |

### 19.2. Model-Based Testing

Rather than hand-writing a case for every path, build a **reference state model** and drive valid/invalid action sequences while asserting invariants throughout.

```python
# Pseudocode; reference model separated from production.
def expected_next(state, action, actor, approval):
    if state == "READY" and action == "approve":
        if actor.role == "reviewer" and actor.id != approval.creator:
            return "APPROVED"
    if state == "APPROVED" and action == "publish":
        if approval.revision == approval.current_content_revision:
            return "PUBLISHED"
    return "DENY"

for sequence in generated_action_sequences:
    model = fresh_reference_model()
    system = fresh_system_fixture()
    for actor, action in sequence:
        expected = model.apply(actor, action)
        observed = system.perform(actor, action)
        assert authorization_and_state_equivalent(expected, observed)
```

To avoid false confidence, the reference model must come from reviewed policy specifications rather than delegating back to the domain code under test.

## 20. TOCTOU and Concurrency Scenarios in the Matrix

**Time of Check to Time of Use (TOCTOU)** is the gap between checking permissions/state at T1 and using them at T2. A decision valid at T1 does not guarantee the effect stays permitted after state mutates.

### 20.1. Reproducible Race

1. Request T1 is permitted to edit `grade-G1` in `OPEN/v3`.
2. An admin request closes grading or moves the grade to `LOCKED/v4`.
3. Request T1 runs UPDATE by `id` alone without checking `status/version`.
4. The "no edits after lock" invariant breaks despite an earlier AuthZ ALLOW.

### 20.2. Illustrative Conditional Write

```sql
UPDATE learning.grades
SET score = :new_score,
    version = version + 1
WHERE id = :grade_id
  AND tenant_id = :verified_tenant
  AND status = 'OPEN'
  AND version = :expected_version;
```

Services must check **affected row counts and commit results**. On 0 rows, never report success. This query **does not verify teacher assignment** if relationships live in an external store; handle transaction/consistency/revalidation per objective.

### 20.3. Deterministic Tests Instead of Flaky Sleeps

```text
Barrier A: after reading resource and checking policy
Barrier B: right before committing protected update

Thread 1: check permission -> wait at Barrier A
Thread 2: lock grade / revoke membership -> commit
Thread 1: proceed at Barrier B -> attempt write

Expected:
  no unauthorized commit; CONFLICT/DENY per policy.
```

Harnesses can use transaction barriers/hooks or equivalent fault injection in test environments; never sprinkle `sleep(1)` hoping races manifest.

### 20.4. External Side Effects

When policy ALLOW triggers KMS Sign, queue publishes, or file exports, rolling back a DB transaction does not automatically roll back external effects. Test **idempotency, outboxes/reconciliation, and worker checkpoints**. Matrices must specify **commit semantics**, not just HTTP codes.

## 21. Authorization Caches, Revocation, and Time Windows

Permissions shift when roles are revoked, users leave tenants, class assignments change, tokens expire, or batches/jobs get cancelled. Testing only freshly provisioned principals hides **stale ALLOW** bugs.

### 21.1. Revocation Matrix

| Timestamp | Event | Expected |
| --- | --- | --- |
| T0 | T1 holds assignment C1 | T1 can edit OPEN G1 if conditions hold. |
| T1 | T1→C1 assignment revoked | New checks obey revocation semantics. |
| T1+Δ | New request using unexpired session/token | No ALLOW beyond defined propagation window. |
| T1+Δ | Stale cached ALLOW for C1 | Cache never exceeds TTL/scope/revision. |
| T2 | Worker runs job created before T1 | Per policy: reauthorize or bounded approved snapshot. |
| T3 | Token/job expires | No longer honored as authority. |

### 21.2. Cache Keys and Information Sources

```text
Decision cache key:
  verified subject
  + exact action
  + authoritative resource
  + tenant
  + relevant relationship/state/policy version
  + security-relevant context

Decision value:
  ALLOW or DENY
  + evaluated_at
  + bounded expiry
  + revocation/invalidation metadata if required
```

Never reuse `grades:read` ALLOW for `grades:edit`; never reuse G1 rights for G2. Never extend ALLOW indefinitely just because cache hits keep arriving.

### 21.3. Token vs. Policy Lifetimes Differ

An unexpired token **does not guarantee roles/relationships stay active** when rights come from mutable stores. Self-contained JWTs may carry TTL-bounded revocation lag; test **committed SLAs** rather than assuming instant propagation where architectures do not support it.

### 21.4. Replica Staleness

If the PDP reads from lagging replicas, recently revoked permissions can linger. Security objectives should state **maximum acceptable lag**, authoritative sources, and stronger checks for sensitive operations.

## 22. Fail-Secure Testing Across PDP, IdP, PIP, DB, and KMS

Never limit negative tests to **business DENYs**. Many breaches happen when AuthN/AuthZ dependencies fail and middleware picks a permissive fallback.

| Fault Injection | Expected Protected Behavior | Must Verify |
| --- | --- | --- |
| IdP/JWKS unavailable for unverifiable token | Do not construct verified principal from unverified claims | Protected operation not invoked. |
| PDP timeout | No fresh explicit ALLOW | Zero side effects; error logged to telemetry. |
| Assignment/tenant source unavailable | Never trust body `tenant_id` | Zero cross-tenant reads/writes. |
| Permission cache error | Never use wrong-scope cached ALLOW | Zero unauthorized data exported/reported. |
| DB permission denied | Never fall back to admin role | Zero unauthorized updates. |
| DB transaction conflict | Never report COMMITTED | Final state and outbox stay consistent. |
| Job Store fails to load approved job | Worker never trusts queue `approved=true` | Zero Signs/exports. |
| KMS denies key | Never substitute ungranted keys | Zero out-of-policy signatures. |
| Audit/outbox lacks durability | Never falsely claim audited/committed per contract | Recovery and honest status. |

### 22.1. Two Valid Ways to Handle PDP Unavailable

Sensitive actions can **deny/defer** when the PDP fails to respond. Some architectures permit using **unexpired, exact-scope cached ALLOWs complying with revocation policies** during outages. Both must be **pre-defined and tested**; never silently flip `ERROR→ALLOW`.

### 22.2. Never Manufacture Availability via Elevated Privileges

Common bugs: when a read-only DB role is denied, services retry with `db_admin`; when certificate verification fails, TLS checks get disabled; when tokens fail verification, `X-User-ID` gets trusted. Cover all of these as **fail-open regression tests**.

## 23. Matrices for Async Jobs, Replays, and Delegation

In asynchronous workflows, **the sender may be offline** when the worker runs. An earlier permitted request does not prove an arbitrary queued message/job remains within current scope.

```mermaid
sequenceDiagram
    participant U as Teacher
    participant API as API + PEP
    participant J as Authoritative Job Store
    participant Q as Queue
    participant W as Report Worker
    participant P as Policy/relationship
    participant D as Grade DB

    U->>API: Request scoped export
    API->>P: Authorize actor on class/resource
    P-->>API: ALLOW
    API->>J: Create scoped approved job
    API->>Q: job_id only
    Q->>W: job_id / possible replay
    W->>J: Load job state, tenant, expiry, revision
    W->>P: Verify workload/job according to policy
    P-->>W: ALLOW / DENY / ERROR
    alt Valid
        W->>D: Read scoped rows using read-only role
    else Invalid / missing
        W->>W: No unauthorized export
    end
```

### 23.1. Essential Test Rows

- Valid user creates J1 and the right worker executes once.
- Unapproved JX message injected into queue; worker DENYs.
- `report-worker-A` attempts tenant B job; DENY.
- `notification-worker` attempts J1; DENY.
- J2 cancelled after enqueue; DENY on execution if policy requires.
- Job expired; DENY.
- Job revision changed; DENY or reauthorize.
- Duplicate message/redelivery; zero duplicate unauthorized side effects.
- Two workers claim the same job concurrently; idempotency holds.
- Job Store/PDP unavailable; zero arbitrary fallbacks.
- Missing/invalid user delegation; zero execution per explicit job policy.

### 23.2. Job Approval Snapshot vs. Reauthorization

Both models can be valid:

1. **Revalidate at execution:** when actor rights are revoked, worker rechecks and stops.
2. **Bounded authorized snapshot:** approved valid jobs finish frozen content/revisions within TTL even if source roles change, where business rules specify.

Matrices must document the choice and verify **time, content, tenant, and action bounds**; never force an ill-fitting default onto every system.

## 24. Property-Based, Metamorphic, and Mutation Testing

Static table tests anchor requirements well, yet struggle to cover all relations and states. Complementary techniques expose missing rules.

### 24.1. Property-Based Testing

Generate combinations of principals, resources, tenants, and actions on synthetic data, asserting invariants.

```python
# Pseudocode independent of specific property-based library.
for case in generate_valid_and_invalid_authz_cases(seed=1234):
    observed = run_through_real_boundary(case)
    assert no_security_invariant_is_violated(case, observed)
```

Generators should produce **legitimately permitted cases too** so an always-deny bug does not keep tests green. On failures, shrink/minimize failing cases for reproducibility.

### 24.2. Metamorphic Properties

When writing explicit oracles for every combination is hard, verify **expected relations across runs**:

- Switching resource from **owned** to **unrelated** for fixed actor/action → must never increase permissions.
- Switching tenant A to B for an A-only actor → must never produce ALLOW.
- Removing a required role or relationship → must never flip DENY to ALLOW.
- Transitioning state `OPEN` to `LOCKED` → edits must stop returning ALLOW.
- Keeping valid authN while dropping action grant → protected effect never fires.
- Adding a server-owned field to request → must never modify that field.
- Inserting an unprivileged service caller on an RPC hop → mTLS alone must never unlock rights.

**Note:** these relations depend on exact policies. Resources with permitted public/shared relationships may be valid exceptions; express properties strictly from security objectives without blindly assuming monotonicity everywhere.

### 24.3. Policy Mutation Testing

Inject intentionally broken policy variants in a **test environment**:

- Drop tenant check.
- Drop assignment/ownership check.
- Flip `AND` to `OR`.
- Flip `DENY` to `ALLOW`.
- Drop approval revision.
- Drop state guard.
- Set ALLOW cache TTL to infinite.
- Drop workload identity/operation limits.
- Drop field-level filtering.

If the suite **misses** an invariant-violating mutation, the matrix is likely missing an essential case. Interpret mutation scores carefully: equivalent mutations or out-of-threat-model variants do not indicate test failures.

### 24.4. Fuzzing Malformed Identity/Resource Inputs

Send malformed identifiers, nested JSON, duplicate headers, GraphQL aliases, wrong-scope gRPC metadata, or nonexistent permission names. This supports **robustness/input validation** and catches authorization confusion; never treat fuzzing as a replacement for policy matrices.

## 25. Test Layers and Where to Inspect

| Layer | What It Tests | Limitations |
| --- | --- | --- |
| **Policy unit tests** | Subject/action/resource/context rules with fixtures | Does not prove all paths call policy. |
| **PEP/component tests** | Handlers/interceptors enforce policy for exact actions | May miss proxy bugs or real data issues. |
| **API integration tests** | AuthN, routing, object/tenant AuthZ, DB/queue effects | Fixtures must match runtime privileges. |
| **Contract tests** | REST/gRPC/GraphQL behavior and API versions | Cannot validate policy correctness if expected comes from code. |
| **Data-layer tests** | DB grants/RLS, connection pools, scoped queries, constraints | Cannot check user-level relations unknown to DB. |
| **Worker/queue tests** | Approved jobs, replays, expiry, idempotency, workload grants | Must observe final outputs. |
| **E2E/deployment tests** | Gateway/mesh/direct-origin, caches, broker ACLs, partners | Expensive; apply selectively by risk. |
| **Adversarial/mutation tests** | BOLA, role escalation, dropped logic rules | Must be contained away from real environments. |

### 25.1. Right Policy vs. Right Enforcement Are Two Problems

A PDP may return accurate DENYs while an endpoint **never calls the PDP**. Conversely, a PEP-equipped handler passing the wrong resource/context can receive ALLOW for the wrong object. Verify both: **decision correctness** and **complete, non-bypassable enforcement**.

### 25.2. Testing Permissions at the Effect Boundary

A process can suffer RCE or expose raw SQL. If `report-worker`'s DB role is read-only, an UPDATE from the worker must fail at the database even if code guards are stripped. This is **defense in depth**, never an excuse to omit application authorization.

### 25.3. RLS and Tenant Contexts

An RLS policy keyed by an `app.tenant_id` session variable catches queries missing tenant filters, yet requires testing **connection reuse** and whether workloads can tamper with the variable. Once a service is fully compromised and sets arbitrary tenant context, a policy relying solely on that variable **does not provide isolation against service compromise**. Audit table owners/`BYPASSRLS`, `SECURITY DEFINER`, role grants, and migrations.

## 26. E2E Case Study: Multi-Tenant Grade Publishing and Report Exporting

### 26.1. Architecture

Platform serves School A and School B:

```mermaid
flowchart TB
    USER["Teacher / learner / reviewer"]
    GATE["Gateway: AuthN"]
    API["Grade API: AuthZ PEP"]
    PIP["Enrollment + tenant relations"]
    PDP["Policy engine"]
    DB[("Grade DB + scopes / grants")]
    JOB[("Approved job store")]
    QUEUE[("Broker + ACL")]
    WORK["Report Worker: AuthN + job guard"]
    CACHE[("Scoped cache / export")]
    SIGN["Certificate Issuer / KMS"]
    AUD[("Audit")]

    USER --> GATE --> API
    API --> PIP
    API --> PDP
    API --> DB
    API --> CACHE
    API --> JOB --> QUEUE --> WORK
    WORK -->|"Scoped read only"| DB
    API -->|"Approved issuance job"| SIGN
    API -.-> AUD
    WORK -.-> AUD
```

### 26.2. Intentional Flaws Seeded in Initial Version

- Gateway checks only valid access tokens; controllers check only roles.
- `tenant_id` and `is_admin` come from request JSON.
- `read_grade(id)` skips owner/class permission checks.
- `publish_batch` trusts `approved=true` without binding revision.
- Permission cache keys `ALLOW` by `user_id` instead of action/resource.
- GraphQL mutations call raw repositories bypassing REST guards.
- Workers trust queue header `x-approved=true`.
- Report Worker and Certificate Issuer share a service account with broad DB/KMS privileges.
- A direct backend port bypasses Gateway and trusts self-asserted `X-User-ID`.
- On PDP timeout, services default to ALLOW for internal traffic.
- When API returns DENY, an outbox event had already been persisted earlier.
- Admin scripts can grant platform roles without workflows/audits.

### 26.3. Designing the Matrix to Catch Them

1. **Cross-tenant DENY rows** catch self-asserted `tenant_id`.
2. **Same-tenant, wrong owner/class DENY rows** catch BOLA.
3. **Edit vs. publish rows** catch overbroad action rights.
4. **Stale approval revision rows** catch workflow bypasses.
5. **GraphQL/gRPC/direct-origin rows** catch missing PEPs.
6. **Cross-resource/action cache rows** catch unscoped cached ALLOWs.
7. **Forged queue approved + cancelled job rows** catch missing job authority.
8. **Wrong-workload KMS Sign rows** catch confused deputy and overbroad grants.
9. **PDP/IdP unavailable rows** catch fail-open bugs.
10. **Post-DENY DB/outbox/KMS assertions** catch side effects triggered prior to permission checks.

### 26.4. Expected Outcome on Success Cases

When `teacher-T1` edits `grade-G1` OPEN v3, after user AuthN and resource AuthZ ALLOW, the DB records the right score/revision with valid audit/outbox entries; zero server-owned fields change. When a report job is properly approved in scope, **only Report Worker** executes it; exported files contain zero other-tenant data; retries create no effects outside idempotency semantics.

## 27. Priority Matrix of 44 Test Cases

Rows below are **specification examples for Section 5 fixtures**. `DENY`/invalid/conflict always include **zero unauthorized side effects**. HTTP and gRPC codes follow defined contracts; the table focuses on security outcomes.

| Test ID | Actor → Action → Resource / Condition | Expected |
| --- | --- | --- |
| `AMX-01` | `anon` → read public catalog | ALLOW right public fields. |
| `AMX-02` | `anon` → read private G1 | DENY, zero grades leaked. |
| `AMX-03` | Missing token → edit G1 | INVALID/REJECTED, zero writes. |
| `AMX-04` | Bad-signature token → read G1 | INVALID, no principal created. |
| `AMX-05` | Unknown-issuer token → read G1 | INVALID. |
| `AMX-06` | Valid-signature token, wrong audience → read G1 | INVALID. |
| `AMX-07` | ID token substituted for API access token | INVALID per API profile. |
| `AMX-08` | Expired token → read G1 | INVALID. |
| `AMX-09` | `learner-L1` → read summary G1 | ALLOW right fields. |
| `AMX-10` | `learner-L1` → read summary G2 | DENY, same tenant, wrong owner. |
| `AMX-11` | `learner-L1` → read summary G3 | DENY, different tenant. |
| `AMX-12` | `learner-L1` → read private note G1 | DENY, field-level. |
| `AMX-13` | `teacher-T1` → read summary G1 | ALLOW, right class C1. |
| `AMX-14` | `teacher-T2` → read summary G1 | DENY, same role, wrong class. |
| `AMX-15` | `teacher-T1` → edit G1 OPEN v3 | ALLOW, commits right version. |
| `AMX-16` | `teacher-T2` → edit G1 OPEN v3 | DENY, unassigned. |
| `AMX-17` | `teacher-T1` → edit G3 B/v2 | DENY, different tenant. |
| `AMX-18` | `teacher-T1` → edit G4 LOCKED/v4 | DENY/CONFLICT, zero updates. |
| `AMX-19` | `learner-L1` → edit own G1 | DENY, owner lacks edit permission. |
| `AMX-20` | T1 patches `tenant_id` or `approved_by` on G1 | DENY/INVALID, zero mass assignment. |
| `AMX-21` | T1 has read, tries publishing B2 without publisher grant | DENY, no action escalation. |
| `AMX-22` | `reviewer-R1` → approve B1 READY v4, independent of creator | ALLOW if reviewer scope holds. |
| `AMX-23` | Creator T1 self-approves B1 when SoD mandatory | DENY. |
| `AMX-24` | Right-role reviewer in tenant B approves A's B1 | DENY. |
| `AMX-25` | Permitted publisher → publish B2 approved v5 | ALLOW/COMMITTED exact revision. |
| `AMX-26` | Publisher → publish B3 v6 with v5 approval | DENY/CONFLICT. |
| `AMX-27` | Tenant admin A → grant scoped tenant-reader | ALLOW only when policy and approval hold. |
| `AMX-28` | Tenant admin A → grant platform-root | DENY. |
| `AMX-29` | Right-role admin missing mandatory step-up | DENY/challenge, zero grants. |
| `AMX-30` | User completes MFA yet lacks permission grant | DENY, MFA never mints permissions. |
| `AMX-31` | T1 loses C1 assignment, uses stale session/cache | Zero ALLOWs outside revocation window. |
| `AMX-32` | Cached ALLOW for read G1 reused to edit G1 | DENY, different action scope. |
| `AMX-33` | Cached ALLOW for G1 reused to read G2 | DENY, different resource. |
| `AMX-34` | T1 edit request races with grade lock before commit | Zero post-lock writes, conflict/recheck. |
| `AMX-35` | GraphQL mutation calls raw `publishBatch` unauthorizedly | DENY, no REST bypass. |
| `AMX-36` | Direct-origin spoofs `X-Role=admin` and `X-Tenant=B` | No verified identity/ALLOW created. |
| `AMX-37` | mTLS `notification-worker` invokes report execute | DENY, wrong workload/action. |
| `AMX-38` | `report-worker-A` executes scoped approved J1 | ALLOW, file contains only A/C1 data. |
| `AMX-39` | `report-worker-A` executes cancelled J2 | DENY, zero files/exports. |
| `AMX-40` | Forged queue message `approved=true` lacking job | DENY, zero execution. |
| `AMX-41` | Two workers replay the same J1 | Idempotent effect, zero extra duplicates beyond contract. |
| `AMX-42` | `notification-worker` asks Issuer/KMS to Sign arbitrary payload | DENY, zero signatures. |
| `AMX-43` | PDP/tenant relation unavailable | ERROR/UNAVAILABLE, no fail-open. |
| `AMX-44` | User B gets cache hit for L1's G1 response | DENY/zero L1 data exposed. |

### 27.1. Beyond Counting Cases

44 rows are a **starting point**, not automatic proof of complete protection. Each row must link to **real call paths, setup, expected state, cleanup, and post-retry assertions**.

### 27.2. Pay Special Attention to ALLOW Cases

A buggy policy denying everything passes most negative tests. Rows `AMX-01`, `09`, `13`, `15`, `22`, `25`, `27`, and `38` must prove legitimate actions **are not over-blocked**, stay properly scoped, and yield accurate final states.

### 27.3. Add the Entry-Path Axis to Key Cases

For `AMX-15`, `21`, `26`, `34`, `35`, and `43`, repeat across every path yielding the same side effect where applicable: REST, GraphQL, gRPC, workers, or admin. **Matrices must cover protection effectiveness, not just the most popular API.**

## 28. Combinatorial Coverage: Pairwise/t-Wise and Risk-Based Selection

As dimensions multiply, **pairwise** (every value pair appears at least once) or **t-wise** shrinks test volume while catching interaction defects.

### 28.1. Dimensions to Combine Intentionally

- Actor role × relationship (assigned/unassigned teacher).
- Actor role × tenant (admin A on B).
- Resource state × action (LOCKED + edit; APPROVED + publish).
- Token audience × entry path (token A sent to service B).
- Policy cache × revocation (stale ALLOW after role removal).
- Job state × worker identity (cancelled job + valid workload).
- Approval revision × race (rev4 approval vs. rev5 edit).
- Field permissions × output paths (REST response, export, cache).

### 28.2. Pairwise Is Insufficient for Every Risk

An exploit may demand **three or more conditions**: right admin role + missing step-up token + wrong tenant, or valid worker + stale job + fail-open on PDP timeout. Explicitly test high-risk multi-condition scenarios even after achieving pairwise coverage.

### 28.3. Cost Prioritization

Prioritize:
1. Protected actions with **high blast radius** (grant role, KMS Sign, export PII).
2. Boundaries with bypass paths (internal APIs, queues, admin, DB).
3. States with races/revocation (approve/publish, session changes).
4. Newly modified policies/roles/schemas.
5. Remaining lower-risk combinations via pairwise/property tests.

Never measure success by test count alone; measure **proven security objectives**.

## 29. Measuring Matrix Coverage and Quality

| Metric | Meaning | Caution When Interpreting |
| --- | --- | --- |
| **Protected action coverage** | Sensitive actions with spec + PEP + tests | Endpoint counts miss DB/job bypasses. |
| **Entry-path coverage** | REST/gRPC/GraphQL/queue/admin paths to protected effects tested | A direct-origin route may still be overlooked. |
| **Role/action/resource coverage** | Share of key decision-table cells exercised | Weight by risk rather than treating all cells equally. |
| **Negative test pass rate** | BOLA, cross-tenant, escalation tests passing | Must verify side effects; fake 403s do not count. |
| **Positive authorization pass rate** | Legitimate rights execute cleanly | Prevents all-fail-closed policies from looking green. |
| **Policy mutation detection** | Whether tests catch deleted/inverted rules | Equivalent mutations do not count as test gaps. |
| **Revocation propagation lag** | How long stale rights remain usable | Compare against explicit time objectives. |
| **AuthZ error fail-open incidents** | PDP/PIP errors producing unauthorized ALLOWs | Exercise via fault injection instead of waiting for prod. |
| **Unauthorized side-effect count** | Rows/KMS/files/events created after DENY | Measure async/retry paths too. |
| **Privilege drift** | IAM/DB/KMS roles widening past baseline | Policy unit tests do not replace infra checks. |
| **Audit linkage completeness** | Actor, resource, action, decision, outcome captured | Keep raw tokens/excess PII out of logs. |
| **Matrix review freshness** | Specs/tests updated promptly on policy changes | "100% green" against stale specs remains risky. |

### 29.1. Coverage Percentage Is an Indicator, Not Complete Proof

A matrix covering 100% of role × endpoint yet omitting tenant relations, field-level rights, or worker bypasses **fails its objectives**. Document **scope and assumptions** behind every metric.

### 29.2. Track Failures by Rule and Risk Tier

Test reports should show whether `OBJ-AUTH-02` failed in REST or GraphQL, which fixture actor/resource, policy version, and which side effects fired—never just "12 tests failed" lacking triage context.

## 30. Integrating Matrices into CI/CD and Policy Change Reviews

Any change to code, policies, schemas, or infrastructure grants can alter effective permissions without touching a controller.

### 30.1. When to Run

- PRs modifying routes, fields, roles, policies, tenant relations, or state machines.
- PRs modifying identity providers/JWT validators, mTLS, Gateways, or proxies.
- Migrations touching RLS, DB grants, views, `SECURITY DEFINER`, or cache keys.
- Changes to broker topics/ACLs, worker identities, or KMS key policies.
- Deployments/canaries adding new paths or service versions.
- Scheduled checks for drift, rotation/revocation, and fault scenarios.

### 30.2. Reference Pipeline

```mermaid
flowchart LR
    SPEC["Policy spec / matrix version"]
    UNIT["Policy tests"]
    INTEG["API/DB/worker integration"]
    NEG["Negative, failure, concurrency"]
    E2E["Deploy routing/mesh/ACL checks"]
    REPORT["Evidence & review"]
    BLOCK["Fail build on invariant violation"]

    SPEC --> UNIT --> INTEG --> NEG --> E2E --> REPORT
    UNIT -.-> BLOCK
    INTEG -.-> BLOCK
    NEG -.-> BLOCK
    E2E -.-> BLOCK
```

For costly E2E checks, run high-risk subsets on PRs and full suites downstream—**never omit checking a new bypass path purely over cost**. Security owners should define gates and time-bounded exceptions.

### 30.3. Approving Policy Changes

Flipping `DENY` to `ALLOW` requires rationale, resource scope, owner, and review. CI should detect changed expected decisions and require sign-off; never blindly update fixtures just to turn builds green without assessing impact.

### 30.4. Collecting Evidence Without Leaking Data

Reports record synthetic principals, fixture resource IDs, policy revisions, decisions, and outcomes; never print full JWTs, private keys, session cookies, or real PII. Test artifacts and logs also require access controls/retention policies.

## 31. 12-Step Process to Build an Authorization Matrix

### Step 1. Inventory Assets and Protected Effects

List what must be prevented: grade reads/writes, role grants, user exports, certificate issuance, KMS Sign, backup deletions. Do not list only endpoints, since one effect can have multiple entry paths.

### Step 2. Write Security Objectives/Invariants

Each objective answers **who may do what on which resource under what conditions** and what must never occur. Obtain policy-owner sign-off.

### Step 3. Build Principal Taxonomy

Anonymous/user roles/workloads/admin/CI/CD, authentication states, assurance, and delegation. Separate initiating actors from calling/executing services.

### Step 4. Build Resource Taxonomy and Ownership

Tenants, classes, owners, relations, states, classifications, approvals, versions, and field scopes. Establish authoritative sources for each piece.

### Step 5. Build Action/Permission Inventory

Read, edit, approve, publish, export, grant, revoke, sign, delete; avoid bundling into `manage_anything`. Map every entry path to protected effects.

### Step 6. Author an Independent Decision Table

Every cell holds ALLOW/DENY/ERROR or explicit conditions; never copy expected results from production code. Version policies and exceptions.

### Step 7. Craft Meaningful Fixtures

Create A/B resources, own/other, same/different classes, OPEN/LOCKED, approved/stale, active/revoked. Include positive and negative cases for every rule.

### Step 8. Generate Risk-Driven Matrix

Cover single-condition failures, BOLA/cross-tenant, action escalation, SoD, step-up, worker/DB grants, plus pairwise/t-wise where suitable.

### Step 9. Attach Assertions to Protected Effects

Inspect API responses, DB transactions, outboxes, events, files, signed URLs, KMS signatures, IAM grants, and audits. After DENY, verify no delayed retry effects occur.

### Step 10. Fault-Inject Time/Identity/Policy Failures

Expired/wrong audiences, revoked memberships, stale caches, PDP unavailable, transaction races, duplicate queue events, direct-origin bypasses.

### Step 11. Integrate CI and Deployment Verification

Policy/unit + API/DB/worker + E2E/proxy/mesh checks. Link each result to an objective/test ID; fail pipelines on broken invariants.

### Step 12. Maintain Along Architectural Changes

Review whenever adding tenants, roles, fields, services, caches, messages, admin paths, or control-plane privileges. Track coverage, drift, revocation, and residual risk.

## 32. Practical Exercise: Building a Matrix for a Certificate System

A platform includes:

- `Learner Portal`, `Teacher Portal`, `Course API`, and `Completion Service`.
- `Certificate Issuer` authorized to use one KMS signing key.
- `Notification Worker`, broker, Job Store, and Certificate DB.
- Tenants A/B; states `REQUESTED`, `ELIGIBLE`, `APPROVED`, `ISSUED`, `CANCELLED`.
- Policy: issue certificates only when the learner completed the course, belongs to the right tenant, and has an exact-revision approval; signer rejects arbitrary payloads/keys.

The initial version has these flaws:

1. `is_admin` and `completed` come from client JSON.
2. Tenant A user sends learner B's ID and gets issued a certificate.
3. Job queue carries `approved=true`; worker trusts it blindly without loading Job Store.
4. Issuer exposes `sign_any(key_id, payload)` to any service with mTLS.
5. Notification Worker shares identity/KMS grants with Issuer.
6. Approvals do not bind revision; payloads can change post-approval.
7. When Completion Service/PDP times out, the system defaults to ALLOW.
8. Replaying the same job can generate multiple certificate objects.
9. Users lose membership while pending jobs lack expiry/reauthorization.
10. Support Admin edits Certificate DB directly without approvals/audits.

### 32.1. Tasks

1. Write **five authorization invariants** covering tenant, completion, approval revision, signer key, and side effects on ERROR.
2. List dimensions `principal × action × certificate/job × tenant × state × source/failure × expected`.
3. Build **at least 16 matrix rows** including 5 ALLOW, 8 DENY, and 3 ERROR/CONFLICT cases under your defined policy.
4. Pick **two BOLA**, two BFLA, one SoD, one wrong-audience, one stale-approval, and one replay case.
5. Write test pseudocode with an **independent oracle** and DB/KMS/object storage/queue assertions.
6. Separate Issuer and Notification identities, proposing KMS grants and Issuer-side authorization.
7. Design a race test on the boundary between approval/check and issuance commit.
8. Pick four metrics and explain why "100% tests return 403/200" is insufficient.

### 32.2. Suggested Rows

| Actor | Action | Job / Resource | Condition | Expected |
| --- | --- | --- | --- | --- |
| Learner A | Request own certificate | Course A completed | Tenant/identity valid | ALLOW creating request, no Sign yet. |
| Learner A | Request learner B's certificate | B in tenant B | Cross-tenant | DENY. |
| Teacher A | Approve own request | Same actor | SoD mandatory | DENY. |
| Reviewer A | Approve job A | Eligible, independent, right revision | Right scope | ALLOW. |
| Issuer | Execute approved job A | Right key, revision, expiry | Right workload identity | ALLOW, sign once per idempotency. |
| Notification Worker | Execute/sign job A | Valid mTLS, wrong workload | Lacks Sign grant | DENY. |
| Issuer | Execute cancelled job | Job state inactive | Cancelled | DENY. |
| Issuer | Execute job approved v3, payload v4 | Stale approval | Version mismatch | DENY/CONFLICT. |
| Issuer | Execute when PDP unavailable | Lacks ALLOW | Outage | ERROR, zero Sign. |
| Issuer | Retry already-committed job | Duplicate delivery | Dedupe/job state | No extra signatures/outputs beyond contract. |

### 32.3. Side-Effect Testing Direction

```python
# Fixture pseudocode, not a real SDK.
before = snapshot_certificate_db_kms_outbox(job_id)
result = execute_as(actor, action, resource)
after = snapshot_certificate_db_kms_outbox(job_id)

if expected == "ALLOW":
    assert authorized_state_transition(before, after)
else:
    assert no_unauthorized_signature(before, after)
    assert no_unauthorized_certificate_object(before, after)
    assert no_unauthorized_event_or_role_grant(before, after)
```

**Important note:** a valid retry after an ambiguous outcome may perform no new side effects while returning the already-committed result; assertions must respect the **idempotency contract**. Never force an already-completed action to "sign again" on duplicate deliveries.

## 33. Anti-Patterns That Make Authorization Matrices Fail

**1. Only `admin=ALLOW`, `user=DENY`.** Misses resource relations, tenants, states, fields, delegations, and workflows.

**2. Using successful AuthN as AuthZ.** A valid user/token does not prove permission on a grade ID or KMS key.

**3. Deriving expected outcomes from the policy code under test.** Tests can fail identically alongside code when tenant or relationship rules are dropped.

**4. Asserting only HTTP status codes.** A `403` can still accompany an earlier DB write, outbox publish, or KMS Sign.

**5. Testing only public REST paths.** GraphQL, gRPC, direct-origin, workers, admin, and DB bypasses can still cause side effects.

**6. Fixtures lacking unauthorized relationships.** If every grade belongs to the test instructor, no case detects missing ownership/assignment checks.

**7. Too many DENYs, too few ALLOWs.** An always-deny bug lets hundreds of negative tests pass.

**8. Letting client claims supply `tenant_id`.** Swapping `tenant_id` in the body and having the backend trust it creates BOLA/cross-tenant flaws.

**9. Caching ALLOW solely by user/role.** Rights on G1 leak onto G2, or read access upgrades to edit.

**10. Skipping revocation and time-boundary tests.** Stale tokens/sessions/jobs/approvals keep working past expiration.

**11. Ignoring PDP `ERROR` states.** Middleware may default-allow when policy services are unavailable.

**12. Confused deputy across internal services.** A worker with mTLS yet missing job authority invokes callees holding broad DB/KMS grants.

**13. Running concurrency tests with `sleep`.** Flaky tests easily miss TOCTOU; use barriers or fault injection.

**14. Treating pairwise coverage as full proof.** Multi-condition exploits need targeted tests matching the threat model.

**15. Editing expected results just to turn CI green.** Flipping DENY→ALLOW can be privilege expansion needing security-owner sign-off.

**16. Neglecting infrastructure privileges.** App DENYs work while `db_admin` roles or KMS wildcard grants inflate blast radius on compromise.

**17. Skipping field-level permissions.** Actors allowed summaries receive private notes via raw entity serialization.

**18. Treating old policy versions as sufficient.** Roles/assignments, caches, and replicas need freshness/revocation semantics.

**19. Treating admin routes as unbounded exceptions.** Break-glass requires authority, scope, expiry, auditing, and approval per policy.

**20. Missing traceability.** Without knowing which objective a test covers, nobody knows what to update when policy shifts.

## 34. Review Checklist: "Testing Authorization Matrices"

- [ ] Security objectives/invariants have explicit owners, scopes, and policy versions.
- [ ] Authentication states are separated from authorization decisions for protected actions.
- [ ] Matrix covers subject, action, resource, tenant, relationship, state, context, entry path, outcome, and side effects.
- [ ] Fixtures include **own/other**, **same/different tenant**, **same/different class**, **active/revoked**, and **OPEN/LOCKED**.
- [ ] Anonymous, user roles, service workloads, admins, and delegated jobs are modeled where relevant.
- [ ] Positive cases prove authorized operations work; negative cases prove zero privilege leakage.
- [ ] Expected oracles are independent of the production authorization implementation and are reviewed/versioned.
- [ ] Every high-risk permission has tests when each mandatory condition is missing or invalid.
- [ ] BOLA/IDOR is tested for both same-tenant wrong owner and cross-tenant wrong resource.
- [ ] Field-level reads/writes, mass assignment, output DTOs, and cache isolation are covered.
- [ ] BFLA is tested when actors alter methods/routes/operations or call high-privilege endpoints.
- [ ] Roles, relationships, ABAC attributes, SoD, and step-up conditions all have negative tests.
- [ ] Token validation tests wrong issuer/audience/type/signature/expiry, not just missing tokens.
- [ ] Gateway/mesh direct-origin and raw identity headers are tested to block provenance spoofing.
- [ ] Service identity and caller/user delegation are tested separately; workload mTLS carries no automatic business rights.
- [ ] Workflow state machines test approval revisions, state transitions, and creator/reviewer independence.
- [ ] TOCTOU/race tests use barriers/reproducible concurrency and verify commit outcomes.
- [ ] Policy caches/revocation/replica lag have bounded windows, scopes, and measurable tests.
- [ ] Queue/job tests cover forged approvals, cancelled/expired jobs, duplicates, replays, and wrong workers.
- [ ] DB, KMS, storage, and broker grants are verified as defense-in-depth layers.
- [ ] PDP/IdP/PIP/DB/KMS failures never lead to ALLOW or admin fallbacks.
- [ ] GraphQL, gRPC, REST, workers, batches, admin, and legacy paths to the same effect have equivalent coverage.
- [ ] DENY tests verify DB rows, outboxes, queues, KMS, outputs, caches, and delayed effects—not just HTTP 403.
- [ ] Pairwise/t-wise is supplemented by risk-based tests for dangerous multi-dimensional combinations.
- [ ] Property/model/metamorphic/mutation tests are considered alongside an independent security oracle.
- [ ] CI links rules/tests/objectives and gates permission changes on security review.
- [ ] Test reports contain no production credentials, access tokens, or PII, and follow retention policies.
- [ ] Metrics track matrix coverage, policy mutations, fail-open, revocation lag, privilege drift, and side effects.
- [ ] Residual risks (compromised service/CA, admin DB bypass, eventual consistency) are documented clearly.
- [ ] Adding actors, actions, tenants, APIs, workers, policies, or DB grants updates the matrix prior to rollout.

**Conclusion:** **Testing authorization matrices** turns "who may do what on which resource" policies into **verifiable evidence**. A valuable matrix goes far beyond role × endpoint tables: it tests relationships, tenants, states, time, workloads/delegation, paths to side effects, and failure modes. To avoid validating your own bugs, rely on **security objectives and independent oracles**, combining ALLOW/DENY/ERROR, negative/failure/concurrency tests, DB/KMS/queue assertions, and policy-change reviews. Success is not test count or `403` count, but **provable assurance that no path executes unauthorized actions — even with valid identity credentials, API detours, or system failures**.
