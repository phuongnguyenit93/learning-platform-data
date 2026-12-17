# Restricting Accessors and Mutators

## 1. A Public Setter Can Bypass an Entire Approval Workflow

A learning platform stores grades using a `GradeRecord` object. Initially, the system exposes an interface for instructors: only the assigned instructor may edit a grade while the class is unlocked. To make code easier to reuse, a developer adds the following methods:

```ts
grade.getScore();
grade.setScore(100);
grade.setApproved(true);
grade.setTenantId("school-b");
```

The main controller still checks permissions. However, a report-export worker, a CSV import endpoint, or a sync script can call `setApproved(true)` and `setTenantId(...)` directly without going through the approval workflow. As a result, security-critical state is changed through operations that are **syntactically valid but semantically unauthorized**.

The problem is not just method naming. When an object exposes overly broad accessors (read methods) or mutators (write methods), it can inadvertently grant **access to sensitive data** or **authority to alter protected state** to components that should not hold those capabilities.

**Encapsulation** hides internal details and exposes operations with explicit contracts. **Restricting accessors and mutators** means exposing only truly necessary read/write capabilities, at an appropriate level of granularity, to preserve **security invariants**, shrink the attack surface, and make unauthorized modification paths difficult to form.

This lesson belongs to the **Encapsulation** chapter of module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. Its content aligns with **least privilege, secure defaults, defense in depth, fail-secure error handling**, identifying trust boundaries, and evaluating architecture before deployment.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **accessors**, **mutators**, **business commands**, and **data query interfaces**.
2. Recognize risks of exposing generic getters/setters, mutable objects, collections, or secrets by reference.
3. Design minimal public interfaces using **controlled snapshots/DTOs** and meaningful state-transition operations.
4. Distinguish object invariants from **actor–action–resource authorization** and runtime controls.
5. Apply update field allowlists, optimistic concurrency, and DB-level checks to mitigate mass assignment, TOCTOU, and out-of-scope writes.
6. Build test cases proving accessor/mutator paths neither leak data nor permit unauthorized state changes.

## 2. What Are Accessors and Mutators?

An **accessor** is a method or property used to **read state**—for example, `getScore()`, `getOwner()`, `getDetails()`. A **mutator** is a method or property that allows **changing state**—for example, `setScore()`, `setStatus()`, `addMember()`.

In languages with property syntax, a getter/setter can look like ordinary field access:

```ts
const score = record.score; // May invoke a getter.
record.score = 95;          // May invoke a setter.
```

In security architecture, what matters is not the words `get` or `set`, but the **capability exposed to callers**.

| Capability | Example | Security Question |
| --- | --- | --- |
| Read a single field | `getScore()` | Who may learn this field and in what context? |
| Read entire internal state | `getRawRecord()` | Does it expose secrets, owner, tenant, or unnecessary data? |
| Read a collection | `getStudents()` | Can the caller mutate elements or the collection via reference? |
| Modify an arbitrary field | `setStatus("APPROVED")` | Does it bypass state-transition rules or approval authority? |
| Execute a command | `approveGrade(approval)` | Are permissions and invariants verified at the right boundary? |
| Scoped query | `listVisibleGrades(scope)` | Where does the scope originate, and does it bind actor/tenant? |

A **getter can be a sensitive data-read path**; a **setter can be a privileged action path**. Both must be reviewed as parts of the interaction surface.

## 3. What Security Benefits Does Encapsulation Provide?

### 3.1. Protecting Object Invariants

An **invariant** is a condition that must hold across all valid states. For example:

- Scores must fall within the configured grading scale.
- Locked records cannot be modified through ordinary edit operations.
- A record's `tenantId` cannot be changed arbitrarily via a setter.
- An unapproved report cannot jump directly to `PUBLISHED`.
- Secrets must never appear as plaintext in public DTOs.

If any caller can invoke `setStatus` or `setTenantId`, invariants are easily bypassed.

### 3.2. Reducing Privileges Expressed Through APIs

A module that only displays grades should not be handed `setScore` or `getAdminDbConnection`. Narrow interfaces ensure callers exercise only needed capabilities.

### 3.3. Making Policies Easier to Verify

Rather than 15 independent setters, operations like `submitGradeChange`, `approveGradeCorrection`, and `publishResult` express **intent and business preconditions** clearly. Reviewers and tests can verify each transition.

### 3.4. Limiting Leaks Through Object References

Returning internal arrays, maps, or objects can give callers a way to mutate state without calling official mutators. Good encapsulation returns copies or suitably protected read-only views.

### 3.5. Creating Clear Enforcement Points

Use-case authorization policies, domain state rules, and DB data privileges can coordinate through a small interface rather than letting every module mutate fields directly.

**Important limitation:** Class/module-level encapsulation **does not by itself create a sandbox or security boundary between principals**. If the whole process runs with admin DB credentials, private fields in one class will not stop code in the same process from calling an admin adapter elsewhere. Combine encapsulation with authorization, IAM/DB grants, and isolation where appropriate.

## 4. First Rule: Do Not Expose "Everything" Just for Convenience

Anti-pattern:

```ts
class UserAccount {
  public id = "";
  public tenantId = "";
  public role = "student";
  public status = "ACTIVE";
  public passwordHash = "";

  getAllData() {
    return this; // Returns the mutable reference itself.
  }

  setProperty(name: string, value: unknown) {
    (this as any)[name] = value;
  }
}
```

Here callers can:

- Read `passwordHash` even when only `displayName` is needed.
- Change `role`, `status`, or `tenantId` outside business workflows.
- Use `setProperty` to add unintended fields.
- Retain the reference and keep mutating the object after another layer "finished checking."

### Design Direction

- Never expose full entities or persistence models to components needing only a subset of fields.
- Avoid generic field-name setters.
- Make `role`, `tenantId`, approval state, and security metadata **attributes managed by authoritative workflows**.
- Provide **task-specific operations**, such as `changeDisplayName` completely distinct from `assignRole`.
- For reads, use projections/DTOs returning only permitted fields.

**A setter with fewer parameters is not automatically safer than one with many.** What matters are the preconditions under which a caller may exercise that capability and whether it preserves invariants.

## 5. Choose Read Interfaces by Purpose, Not by Table Structure

An internal `getUser()` API returning 40 fields may be reused by the UI, an email worker, and an analytics service. If a new column containing sensitive information is later added to the entity, legacy callers may begin seeing it without any permission review.

### Separating Queries by Purpose

| Caller | Data Needed | Data That Should Be Excluded |
| --- | --- | --- |
| Student viewing profile | Display name, public class, own permitted account info | Credentials, keys, other administrative fields |
| Instructor viewing class | Names, submissions, authorized results | Other classes/tenants, login tokens |
| Notification worker | Recipient address and minimal message content | Full gradebook or passwords |
| Export worker | Approved report fields scoped to job | Score-editing permissions, secrets, other tenants' data |
| Audit service | Action, actor, object ID, required metadata | Payloads containing unnecessary PII or secrets |

### Allowlisted Public DTOs

```ts
type StudentProfileView = Readonly<{
  id: string;
  displayName: string;
  className: string;
}>;

function toStudentProfileView(
  student: TrustedStudentRecord
): StudentProfileView {
  return {
    id: student.id,
    displayName: student.displayName,
    className: student.className
  };
}
```

The benefit is that when the persistence model adds `internalNotes` or `credentialState`, new fields **do not automatically appear** in responses. Avoid spreading `{...dbRecord}` into sensitive public objects.

**Note:** DTOs restrict only returned fields. Before building a DTO, the server must still verify **the caller is authorized to view that object**; `toStudentProfileView()` is not an authentication/authorization check.

## 6. Accessors Returning Mutable References: A Hidden Mutator Path

This is a key pitfall when learning encapsulation.

```ts
// ANTI-PATTERN.
class CourseRoster {
  private students: string[] = [];

  getStudents(): string[] {
    return this.students; // Returns the internal array itself.
  }
}

const roster = new CourseRoster();
const external = roster.getStudents();
external.push("unauthorized-student");
```

The caller **mutated state** without calling `addStudent()`. Any validation, quota, or audit placed inside `addStudent()` was bypassed.

### Returning Copies or Snapshots

```ts
class CourseRoster {
  #students: string[] = [];

  listStudentIds(): readonly string[] {
    return [...this.#students];
  }

  addStudentId(id: string): void {
    if (this.#students.includes(id)) return;
    this.#students.push(id);
  }
}
```

Here the getter returns a **new array** typed as `readonly`. Modifying the copy will not alter the internal array.

### Shallow Copies Are Not Enough for Nested Objects

```ts
// ANTI-PATTERN: clones the array yet keeps references to each object.
getStudents(): readonly Student[] {
  return [...this.students];
}
```

If `Student` holds a mutable `profile.status`, callers can still mutate nested elements. Use read-only projections of immutable primitives, proper deep copies, or protected value objects.

TypeScript `Readonly<T>` and `readonly` provide **compile-time checks**, and do not prevent runtime mutation in JavaScript or via casts. `Object.freeze()` is shallow by default and does not replace safe copying or authorization.

## 7. Even "Read-Only" Accessors Can Cause Side Effects

Not every getter is pure. For example:

```ts
getSecretPreview(): string {
  audit.log("secret_read", this.secret);
  return this.secret.slice(0, 20);
}
```

This getter both **exposes data** in its return value and risks **logging the secret**. Other getters might refresh tokens, make network calls, lazy-load data, or mutate caches—giving "reads" unexpected side effects.

### Questions to Ask When Reviewing Accessors

1. Does the return value include secrets, identifiers, permissions, or internal state?
2. Does it expose object references, collections, callbacks, or high-privilege handles?
3. Is the caller authorized to see this data **for this specific object and moment**?
4. Does the getter perform I/O, write logs, refresh credentials, or load additional data?
5. If invoked 1,000 times, could it trigger heavy queries or resource exhaustion?
6. Is the result cached or shared across another tenant?
7. If data is unpublished, could the getter accidentally offer a preview path?

**Naming an accessor `peek()` or `view()` does not make it safe.** In applications handling sensitive data, read access is a capability needing protection just like write access.

## 8. Mutators Should Describe Business Actions Instead of Field Assignment

Consider submission statuses:

```text
DRAFT -> SUBMITTED -> REVIEWED -> PUBLISHED
                  \-> REJECTED
```

Exposing `setStatus(anyString)` allows callers to jump directly from `DRAFT` to `PUBLISHED`, skipping submission and review.

### Designing Semantically Meaningful Commands

```ts
type SubmissionState =
  | "DRAFT" | "SUBMITTED" | "REVIEWED" | "PUBLISHED" | "REJECTED";

class Submission {
  #state: SubmissionState = "DRAFT";

  get state(): SubmissionState {
    return this.#state;
  }

  submit(): void {
    if (this.#state !== "DRAFT") throw new Error("INVALID_TRANSITION");
    this.#state = "SUBMITTED";
  }

  markReviewed(): void {
    if (this.#state !== "SUBMITTED") throw new Error("INVALID_TRANSITION");
    this.#state = "REVIEWED";
  }

  publish(): void {
    if (this.#state !== "REVIEWED") throw new Error("INVALID_TRANSITION");
    this.#state = "PUBLISHED";
  }
}
```

**Important note:** these methods preserve only **state-transition invariants** within the object. They **do not authorize the actor**: who is allowed to call `markReviewed()` or `publish()` must still be verified by a business layer with trusted identity and data, or via corresponding capabilities/contracts.

### Why Commands Beat Arbitrary Setters

- Method names convey intent.
- Contracts define preconditions and postconditions.
- Invalid states are blocked centrally.
- Events, audits, and concurrency controls attach cleanly.
- Callers cannot invent arbitrary transition paths.

## 9. State Machines Make Mutator Limits Concrete

For data with sensitive state, define a state-transition table before coding:

| Current State | Command | Next State | Required Conditions |
| --- | --- | --- | --- |
| `DRAFT` | `submit` | `SUBMITTED` | Valid submission owner, assignment still open |
| `SUBMITTED` | `markReviewed` | `REVIEWED` | Authorized grader, data validly processed |
| `REVIEWED` | `publish` | `PUBLISHED` | Policy approval, complete results |
| `SUBMITTED` | `reject` | `REJECTED` | Authorized rejector, valid reason |
| `PUBLISHED` | `editScore` | Unchanged | Reject ordinary edit paths |
| `REJECTED` | `publish` | Unchanged | No direct transition path |

Real designs may include edits, cancellations, or republication; all must be **explicitly defined**. If an exception like `reopenPublishedResult` exists, it should be a dedicated command with its own authority and audit—not a `force=true` flag open to any caller.

### Two Groups of Conditions

**Domain invariant:** `PUBLISHED` state cannot revert to `DRAFT` via ordinary paths. **Authorization:** is user A allowed to invoke `publish` on submission B?

Encapsulation excels at the first group; the second typically requires relationship data, principals, and context in services/use cases. A clean model avoids cramming both into a setter with 20 arbitrary parameters.

## 10. Where Are Trust Boundaries for Getters and Setters?

```mermaid
flowchart LR
    USER["Untrusted client / API caller"] --> API["HTTP adapter: authn + schema"]
    API --> USE["Use case: fixed action and PEP"]
    USE --> PDP["PDP: actor/action/resource/context"]
    PDP --> REL[("Assignments, permissions, state")]
    USE --> DOMAIN["Aggregate: commands preserving invariants"]
    DOMAIN --> REPO["Repository: conditional writes"]
    REPO --> DB[("DB scoped by tenant and workload privileges")]
    DOMAIN --> VIEW["Projection: DTO allowlist"]
    VIEW --> API
    USER -.->|"No direct field control"| DB
    API -.->|"Never fetch raw admin entity"| DB
```

In this flow:

- **Clients** submit requests and schema-compliant data only; they never dictate roles, tenants, or approval states.
- **API/use cases** verify subject, resource, action, and business conditions.
- **Domain objects** constrain valid state transitions.
- **Repository/DB** prevent out-of-scope writes, protecting against concurrency or upper-layer bugs.
- **Projections** return only permitted fields in responses.

This combines **encapsulation, least privilege, complete mediation, and defense in depth**. Private fields in a class cannot protect the entire chain if controllers still query an admin DB directly.

## 11. Mass Assignment: When HTTP Requests Become Bulk Mutators

A common mistake is copying every body field directly into an entity:

```ts
// ANTI-PATTERN.
const account = await accountRepository.get(req.params.id);
Object.assign(account, req.body);
await accountRepository.save(account);
```

A client can send:

```json
{
  "displayName": "User A",
  "role": "tenant-admin",
  "tenantId": "school-b",
  "isApproved": true,
  "accountState": "ACTIVE"
}
```

The frontend may display only `displayName`, yet the HTTP body is not constrained by UI fields. Someone calling the API directly can attempt to alter security attributes.

### Using Separate Command DTOs per Use Case

```ts
const UpdateProfileBody = z.object({
  displayName: z.string().trim().min(1).max(120),
  preferredLanguage: z.enum(["vi", "en"])
}).strict();

async function updateOwnProfile(req: Request, res: Response) {
  const actor = req.principal; // Verified in server middleware.
  if (!actor) return res.sendStatus(401);

  const parsed = UpdateProfileBody.safeParse(req.body);
  if (!parsed.success) return res.sendStatus(400);

  return profileUseCase.updateOwnProfile(actor, parsed.data);
}
```

Only permitted fields enter the use case. `role`, `tenantId`, or `isApproved` require **separate administrative actions and permissions**, not the profile-update endpoint.

**Schema validation does not replace authorization.** `actor.id` and the target resource must still be authorized, and the parser must bound body size/depth to prevent resource abuse.

## 12. Read and Write Interfaces Should Carry Different Capabilities

A shared repository exposing:

```ts
interface AdminRepository {
  findEverything(): Promise<unknown[]>;
  updateAnything(id: string, patch: Record<string, unknown>): Promise<void>;
  deleteEverything(): Promise<void>;
}
```

grants far too much capability to callers that only need to read a few records.

### Splitting Interfaces by Responsibility

```ts
interface StudentGradeReader {
  getPublishedOwnGrades(input: {
    studentId: string;
    tenantId: string;
  }): Promise<readonly PublishedGradeView[]>;
}

interface AuthorizedGradeWriter {
  updateScoreIfVersionMatches(input: {
    gradeId: string;
    courseId: string;
    tenantId: string;
    expectedVersion: number;
    nextScore: number;
  }): Promise<"UPDATED" | "CONFLICT" | "NOT_FOUND">;
}
```

**Mandatory condition:** `tenantId` and `studentId` must not come blindly from clients and be treated as authorization. Narrow interfaces express scope, yet DB adapters must still be called through use cases with a PEP or verified capabilities.

### CQRS and Separation of Duties

Separating read and write models or separating approval from execution clarifies capabilities. However, **CQRS is not mandatory** for secure encapsulation. Solution scale depends on security goals and acceptable complexity.

## 13. TypeScript Example: Aggregate Exposing Only Permitted Operations

The following model illustrates state preservation; **it is not production-ready code**.

```ts
type GradeState = "DRAFT" | "REVIEWED" | "PUBLISHED";

type StoredGrade = Readonly<{
  id: string;
  tenantId: string;
  courseId: string;
  score: number;
  state: GradeState;
  version: number;
}>;

type GradePublicSnapshot = Readonly<{
  id: string;
  score: number;
  state: GradeState;
}>;

class GradeAggregate {
  #id: string;
  #tenantId: string;
  #courseId: string;
  #score: number;
  #state: GradeState;
  #version: number;

  private constructor(row: StoredGrade) {
    this.#id = row.id;
    this.#tenantId = row.tenantId;
    this.#courseId = row.courseId;
    this.#score = row.score;
    this.#state = row.state;
    this.#version = row.version;
  }

  // Only trusted repository/hydration paths should call this factory.
  // If exposed inside a module, boundaries must control access.
  static fromStored(row: StoredGrade): GradeAggregate {
    if (!Number.isFinite(row.score) ||
        row.score < 0 || row.score > 100 ||
        row.version < 0) {
      throw new Error("INVALID_STORED_GRADE");
    }
    return new GradeAggregate(row);
  }

  get id(): string {
    return this.#id;
  }

  snapshotForAuthorizedViewer(): GradePublicSnapshot {
    return {
      id: this.#id,
      score: this.#score,
      state: this.#state
    };
  }

  proposeScoreChange(nextScore: number): {
    gradeId: string;
    tenantId: string;
    courseId: string;
    score: number;
    expectedVersion: number;
  } {
    if (this.#state === "PUBLISHED") {
      throw new Error("GRADE_LOCKED");
    }
    if (!Number.isFinite(nextScore) || nextScore < 0 || nextScore > 100) {
      throw new Error("INVALID_SCORE");
    }

    // Returns a conditional write plan rather than mutating DB immediately.
    return {
      gradeId: this.#id,
      tenantId: this.#tenantId,
      courseId: this.#courseId,
      score: nextScore,
      expectedVersion: this.#version
    };
  }
}
```

### Positive Design Points

1. No `setTenantId`, `setState`, `getRawRecord`, or `getDbConnection`.
2. `#private` enforces JavaScript runtime private fields, preventing ordinary external property access.
3. Snapshots expose only fields designed for authorized callers, hiding internal fields.
4. Commands check state and grading scale, returning a write plan with `expectedVersion` for storage re-verification.

### Crucial Limitations

- The name `snapshotForAuthorizedViewer` **does not verify the viewer itself**. The use case must authenticate and authorize **before calling it**. Any unauthorized caller holding an instance can invoke public methods.
- The `fromStored` factory is still a public static method in this example. Comments saying "repository only" are not runtime enforcement; module architecture and privilege layers must govern who instantiates/uses instances and ensure inputs are authoritative.
- `#private` prevents normal syntactic field access in JS runtime, yet provides no boundary against malicious code running under the same process privileges against DB data. TypeScript `private` (without `#`) is primarily a compile-time constraint.
- The snapshot contains only primitives so there are no nested mutable references here; complex objects need proper copying/projection.
- `proposeScoreChange` **does not prove the actor is allowed to edit grades**; the use case must enforce that.
- `expectedVersion` protects atomic DB checks, not permission revocations occurring in a separate policy system.

## 14. PEP Must Enforce Permissions Before Calling Mutators

Access control typically requires information an entity lacks: actor, assignments, tenant membership, policy version, delegations, and timestamps.

A use case with a clear contract:

```text
Authenticated actor
      ↓
Fetch Grade scoped to valid tenant/resource
      ↓
authorize(actor, "grades.edit", grade, context)
      ↓ ALLOW only
Aggregate.proposeScoreChange(nextScore)
      ↓
DB conditional UPDATE + authorization/consistency contract
      ↓
Audit and response
```

### Use-Case Pseudocode

```ts
type Decision = "ALLOW" | "DENY" | "UNAVAILABLE";

async function changeGradeScore(
  actor: TrustedPrincipal,
  input: { gradeId: string; score: number }
): Promise<{ status: number }> {
  const row = await gradesRepo.findWithinTenant(
    actor.tenantId, input.gradeId
  );
  if (!row) return { status: 404 };

  const decision: Decision = await policy.evaluate({
    subjectId: actor.id,
    action: "grades.edit",
    resourceId: row.id,
    tenantId: row.tenantId,
    courseId: row.courseId
  });

  if (decision === "DENY") return { status: 403 };
  if (decision !== "ALLOW") return { status: 503 };

  const aggregate = GradeAggregate.fromStored(row);
  const command = aggregate.proposeScoreChange(input.score);
  const result = await gradesRepo.updateScoreIfVersionMatches(command);

  return { status: result === "UPDATED" ? 204 : 409 };
}
```

Here, `TrustedPrincipal`, repositories, and the PDP are example abstractions; real implementations must handle DB/PDP exceptions, bound inputs, verify policy status, and return errors per contract.

**Never let API callers pass `decision: "ALLOW"` or `actor.isAdmin=true` to gain access.** Decisions must come from an authoritative system, never client or self-asserted messages.

## 15. Getters/Setters Do Not Solve TOCTOU and Write Contention

**TOCTOU (time-of-check to time-of-use)** happens when a condition holds at check time yet changes before the operation takes effect.

Example:

```text
t1: Use case loads Grade in DRAFT state, version=7
t2: Policy permits instructor edit -> ALLOW
t3: Another worker publishes Grade to PUBLISHED, version=8
t4: First use case writes new score based on version=7 snapshot
```

If setters or repositories only check state at t1, a published record can be overwritten improperly.

### Atomic Checks in the Database

Illustrative conditional update:

```sql
UPDATE grades
SET score = :next_score,
    version = version + 1
WHERE id = :grade_id
  AND tenant_id = :tenant_id
  AND course_id = :course_id
  AND state <> 'PUBLISHED'
  AND version = :expected_version;
```

If zero rows are updated, treat the result as a conflict/not found per contract and re-evaluate—**never automatically retry by dropping conditions**.

**Limitation:** optimistic concurrency on `grade.version` is not enough if an actor's course assignment is revoked in a separate authority source without incrementing this version. The system must define permission freshness requirements and coordinate permission checks with writes, via shared transactions or verified decision/version tokens.

### When Multiple Users Edit Concurrently

Depending on business rules, choose optimistic locking, transactions, serializable consistency, event versioning, idempotency, or approval workflows. Not every design needs the same tool; the goal is **never writing under invalidated conditions**.

## 16. Encapsulation and Data Privileges: Class Boundaries Are Not DB Boundaries

If code in the same process can call:

```ts
await adminDb.query("UPDATE grades SET ...");
```

then even though `GradeAggregate` lacks dangerous setters, another component can bypass the object and mutate the DB directly.

### Defense in Depth

| Layer | Control | Role |
| --- | --- | --- |
| Domain | No generic mutators; preserves state invariants | Prevents improper edits along expected code paths |
| Use case/PEP | Checks actor/action/resource | Stops unauthorized callers from entering sensitive flows |
| Data adapter | Scoped and versioned operations | Reduces unconditioned updates |
| DB/IAM | Narrow DB roles, RLS/grants per design | Limits effective privileges if a bypass occurs |
| Runtime | Workload identity, secrets, network | Stops a faulty service from spreading to other services |
| Audit/monitoring | Change evidence and alerts | Supports detection, traceability, and response |

**Principle:** encapsulation protects from within code architecture; least privilege and isolation protect when code or runtime environments deviate from intended architecture.

## 17. Mutators for Roles, Permissions, and Sensitive State

Fields like `role`, `tenantId`, `isApproved`, `isSuspended`, and `ownerId` should never have unconditional public setters.

### Replace Setters with Authoritative Use Cases

```text
Instead of:
  user.setRole("admin")

Design:
  AssignRoleUseCase.request(
    actor,
    targetUser,
    targetRole,
    scope,
    justification
  )
```

The use case must verify:

- Is the caller authorized to grant that role within that tenant/resource scope?
- Is the requested role in the grantable set?
- Is independent approval or separation of duties required?
- Is the caller attempting to self-grant out-of-scope privileges?
- Are revocation or expiration policies required?
- Is the change audited as required?

The entity may expose an internal command like `applyApprovedRoleAssignment()`, provided access to it is restricted by an appropriate boundary. **Never collapse an entire authorization workflow into a setter accepting `approved=true` from clients**.

## 18. Serialization, ORMs, and Reflection Can Bypass Encapsulation

Private state in code does not guarantee every load/save mechanism always goes through domain commands.

### Paths to Inspect

1. **Direct ORM updates:** `repository.update(id, req.body)` may write columns without calling setters or invariants.
2. **Deserialization:** JSON objects must not become entities carrying privileges or approved status solely from self-asserted fields.
3. **Reflection/serializers:** depending on language/framework, serializers may read or output fields not meant to be public.
4. **Bulk updates/migrations:** data scripts or import jobs can skip domain hooks.
5. **Caches/hydration:** rehydrated state may no longer be valid under current policy.
6. **Event replay:** old or out-of-order events can reconstruct invariant-breaking state if reducers lack checks.

### Protection Approaches

- Separate request DTOs, domain aggregates, and persistence models.
- Allow updates only via field allowlists and commands; never spread whole request bodies.
- Validate on hydration as well as on state transitions.
- Apply suitable DB constraints: types, ranges, uniqueness, foreign keys, optimistic locking, or RLS when required.
- Treat imports/migrations as privileged paths with owners, audits, and tests.
- Inspect serializer outputs using controlled snapshot tests to catch newly exposed sensitive fields.

Encapsulation must be evaluated **across every actual read/write path**, not just the public methods developers remember to call.

## 19. Secrets, Tokens, and Key Handles: Fewer Accessors Are Safer

A `getApiSecret()` getter returning a raw secret allows any caller holding an instance to read or log it. In most cases it is safer to provide the **capability to perform a specific operation** rather than returning the secret.

### Comparing Interfaces

```ts
// ANTI-PATTERN.
const key = service.getSigningPrivateKey();
const token = externalSigner.sign(key, payload);
```

```ts
// Design direction: operation-bound capability, never returns raw key.
interface TokenSigner {
  signApprovedToken(input: VerifiedTokenClaims): Promise<SignedToken>;
}
```

However, `signApprovedToken` is not automatically safe if callers can construct `VerifiedTokenClaims` with arbitrary privileges. The signing module needs a contract verifying claims, audience, issuer, lifetime, and caller authority; workload identities must only invoke appropriate operations.

### Principles for Secrets

- Never return plaintext secrets in public DTOs, logs, or exceptions.
- Restrict secret reads or KMS calls by workload and purpose.
- Avoid reusing one key for every purpose when key separation reduces risk.
- Never let callers pick `algorithm=none`, arbitrary `keyId`, or privileged claims.
- Design rotation, revocation, and observability for sensitive operations.

**Note:** non-exportable keys in KMS can still be abused via `Sign`/`Decrypt` if IAM allows overly broad invocation. Restricting accessors must be paired with API limits and effective permissions.

## 20. "Get Entire Object" and Private Data Read Permissions

Setters are not the only hazard. An API such as:

```ts
getEverythingAboutStudent(studentId): Promise<RawStudentRow>
```

can become a major source of data leaks when reused for emails, dashboards, reports, and logging.

### Projection-Based Accessors

```text
StudentProfileService:
  getVisibleProfile(actor, studentId)

GradeQueryService:
  listPublishedGradesForStudent(actor, studentId)

TeacherDashboardService:
  listCourseGradesForAssignedTeacher(actor, courseId)

AuditViewService:
  getAuditMetadataForAuthorizedOperator(actor, eventId)
```

Each query defines its action/resource, scope, and permitted fields. **Never treat data legitimately read for one purpose as license to reuse it for every other purpose.**

For example, a notification worker needing only name and email should not receive full transcripts, keys, and approval history. This applies **least privilege to data**.

## 21. Access to Collections, Iterators, and Callbacks

Beyond direct getters, iterator, callback, or data-structure reference APIs can accidentally open permissions:

```ts
// ANTI-PATTERN.
getMutableGradeMap(): Map<string, Grade> {
  return this.gradeMap;
}

forEachGrade(callback: (grade: Grade) => void): void {
  this.gradeMap.forEach(callback); // Callback sees the same mutable objects.
}
```

A callback may retain an internal reference after the permission check finishes. As data changes over time, the retained reference may continue exposing values the caller is no longer authorized to see.

### Improvements

- Return field- and scope-restricted snapshots/projections.
- For large sets, use paginated queries or iterators enforcing permissions at appropriate checkpoints.
- Never pass mutable references to untrusted callbacks.
- Bound element counts, execution time, and export sizes.
- Prevent lazy loading from silently pulling extra fields or cross-tenant records.
- When permissions change, define policies for previously issued snapshots/capabilities.

**No in-process API is a sandbox.** If callbacks run in the same process, evaluate code trust and never treat TypeScript `readonly` as an adversarial isolation barrier.

## 22. Fail-Secure Behavior in Accessors and Mutators

Error-handling paths frequently turn getters/setters into privilege-opening mechanisms:

| Incident | Anti-pattern | Desired Design Behavior |
| --- | --- | --- |
| Failed to load tenant relation | `getAllGrades()` to retry | Never drop scope/tenant on error |
| PDP timeout | Allow setter because `isInternal=true` | Never execute sensitive operations without a decision |
| State version mismatch | Drop version check to force update | Report conflict/retry per safe contract |
| Failed to read secret | Fall back to shared admin secret | Never self-expand capabilities |
| Failed to save private report | Return raw data directly in response | Never bypass data permissions to salvage an operation |
| Missing field on deserialization | Default `approved=true` | Secure defaults; validate schema and state |
| Object does not exist | Create object with client-supplied `tenantId` | Never synthesize forged authoritative resources |
| Stale permission cache | Getter serves sensitive results indefinitely | Enforce freshness and revocation policies |

**Distinguish `DENY` from `UNAVAILABLE`** so callers and operations understand the cause, yet neither may be treated as `ALLOW` for sensitive tasks.

## 23. Testing Accessor and Mutator Boundaries

### 23.1. Unit Tests for Invariants

- Grade-edit commands fail when state is `PUBLISHED`.
- Out-of-range or non-finite scores are rejected.
- Out-of-order state transitions are rejected.
- Snapshots share no mutable references with aggregates.
- Hydration from invalid data behaves per contract.

### 23.2. Contract Tests for Public APIs

- DTOs do not automatically expose new fields added to persistence models.
- No generic setters or raw repositories appear in caller-facing interfaces.
- Sensitive actions have dedicated use cases/commands.
- No arbitrary `skipAuth`, `isInternal`, or `forceApprove` flags exist.

### 23.3. Boundary Integration Tests

- Client-submitted `role`/`tenantId`/`approved` fields are rejected or ignored per contract.
- Unassigned users cannot edit or export another class's data.
- Workers read/write only resources within their granted job/tenant.
- Rejected requests create no jobs, DB writes, or artifacts.

### 23.4. Concurrency and Failure Tests

- Records whose version changed between check and use are not overwritten improperly.
- Permissions revoked before commit are handled per contract.
- PDP/DB/storage failures never trigger admin fallbacks.
- Replayed events/messages do not re-trigger disallowed state transitions.

## 24. Verification Matrix

| ID | Scenario | Expected Result | Evidence |
| --- | --- | --- | --- |
| E-01 | Accessor for student A's profile | Returns only permitted fields | Response/DTO snapshot |
| E-02 | New secret field added to DB model | DTO does not leak secret | Serialization regression test |
| E-03 | Caller mutates array returned by getter | Aggregate remains unchanged | Before/after snapshots |
| E-04 | Caller mutates child object in list | Aggregate remains unchanged | Deep/reference isolation test |
| E-05 | Attempt setting `tenantId` via update body | Tenant does not change | DB before/after |
| E-06 | Student calls `approveGrade` via API | Denied | Authz + DB state |
| E-07 | Assigned instructor edits `OPEN` grade | Allowed per policy | Correct DB record and audit |
| E-08 | Instructor edits `PUBLISHED` grade | Denied | State unchanged |
| E-09 | Negative score, >100, or `NaN` submitted | Denied | No side effects |
| E-10 | Read-only caller attempts update | No privilege escalation | 403/404 + DB unchanged |
| E-11 | Tenant A teacher edits real tenant B grade | No cross-tenant change | Two-tenant fixture |
| E-12 | PDP timeout during grade edit | No update occurs | Fault injection |
| E-13 | Version changes before save | Stale update rejected | CAS result/conflict |
| E-14 | CSV import worker sends `approved=true` | Does not self-approve | Job + domain state |
| E-15 | Query report using another user's `reportId` | Content not returned | Download PEP |
| E-16 | Admin code attempts out-of-scope secret getter | Restricted by API/IAM | Runtime identity test |
| E-17 | Private storage save error | File never made public | Object storage state |
| E-18 | Legacy/batch API calls raw update | Blocked or path removed | Integration/DB grant test |

**Do not infer PASS from bogus failures:** a nonexistent tenant B ID or a stopped DB can cause a request to fail without proving controls work. Always run positive baselines on real resources.

## 25. Jest/Vitest Example: Preventing State Leaks via Getters

This is **test pseudocode**; `createFixture` helpers and domain objects must be implemented for the actual system.

```ts
describe("Encapsulation: accessors and mutators", () => {
  it("does not leak references to internal lists", () => {
    const roster = createRosterFixture(["student-a", "student-b"]);
    const snapshot = roster.listStudentIds();

    // Test via JS/cast to simulate callers mutating despite TS readonly.
    (snapshot as string[]).push("student-unauthorized");

    expect(roster.listStudentIds()).toEqual(["student-a", "student-b"]);
  });

  it("cannot move a PUBLISHED grade back to editable state", () => {
    const aggregate = createPublishedGradeFixture();
    expect(() => aggregate.proposeScoreChange(99))
      .toThrow("GRADE_LOCKED");
  });

  it("rejects security fields on the profile endpoint", async () => {
    const fx = await createFixture();
    const before = await fx.accounts.get(fx.studentA.id);

    const res = await fx.requestAs(fx.studentA)
      .patch("/api/profile")
      .send({
        displayName: "New name",
        role: "tenant-admin",
        tenantId: fx.tenantB.id,
        isApproved: true
      });

    // With .strict() in schema example: returns 400.
    expect(res.status).toBe(400);
    const after = await fx.accounts.get(fx.studentA.id);
    expect(after.role).toBe(before.role);
    expect(after.tenantId).toBe(before.tenantId);
    expect(after.isApproved).toBe(before.isApproved);
  });

  it("does not update grade when actor lacks permission", async () => {
    const fx = await createFixture();
    const before = await fx.grades.snapshot(fx.gradeB);

    const res = await fx.updateGradeAs(fx.teacherA, fx.gradeB, 97);

    expect([403, 404]).toContain(res.status);
    expect(await fx.grades.snapshot(fx.gradeB)).toEqual(before);
  });
});
```

### Reading Results Correctly

- Array getter tests prove only that the returned array is not the internal reference in that fixture; also test nested objects.
- `GRADE_LOCKED` tests prove aggregate invariants, **not** that other endpoints avoid direct DB updates.
- Profile update tests must verify the request reached the intended handler rather than failing due to an expired session.
- Cross-tenant tests require tenant B data to exist, with a baseline confirming authorized users can actually access it.
- For jobs/queues, wait for completion or confirm rejection before comparing side effects.

## 26. Case Study: Gradebook Approval Flow Bypassed Through Setters

### Context

Platform workflow: instructors edit grades in `DRAFT`, department chairs review to `REVIEWED`, and authorized publishers move them to `PUBLISHED`. Once published, grade edits require a dedicated correction workflow.

Initial design:

```ts
class Grade {
  setScore(score: number) { this.score = score; }
  setStatus(status: string) { this.status = status; }
  setApproved(value: boolean) { this.approved = value; }
  getRawData() { return this; }
}
```

`ImportCsvWorker` is permitted to import scores from spreadsheets. The worker loops over each `Grade`, calls `setScore`, and calls `setApproved(true)` to "save a step." Import privileges thus accidentally become approval authority.

### Problems to Identify

| Risk | Failure Path | Impact |
| --- | --- | --- |
| R-01 | Public `setApproved(true)` | Unauthorized approval |
| R-02 | `setStatus("PUBLISHED")` | Bypassed state chain |
| R-03 | `getRawData()` returns reference | Callers mutate state bypassing methods |
| R-04 | Entity accepts raw JSON | Mass assignment of roles/statuses |
| R-05 | Worker uses broad DB role | Bypasses domain and updates directly |
| R-06 | Writes ignore version checks | Overwrites newer state changes |
| R-07 | Endpoint returns raw `Grade` | Exposes unpublished fields or internal metadata |
| R-08 | Policy failures | Falls back via `isInternal` flag |

### Redesign

1. **Entity/aggregate:** remove generic setters; constrain commands by state and invariants.
2. **Use cases:** `ImportDraftScores`, `ReviewGrade`, `PublishGrade`, `CorrectPublishedGrade` with explicit actions and permissions.
3. **DTOs:** separate `ImportDraftScoresBody`, `GradeReadView`, `ApprovalRequest` by purpose; never auto-copy all fields.
4. **Worker:** allowed only to import draft scores for its assigned tenant/job; lacks approval or publish privileges.
5. **Repository:** conditional updates keyed by tenant/course/state/version.
6. **DB/IAM:** effective worker privileges cannot directly modify approval status.
7. **Audit:** record requester, action, resource, before/after state, and version per compliance needs.
8. **Tests:** negative tests across setters/domain, APIs, workers, and DB.

### New Approval Flow

```mermaid
sequenceDiagram
    participant T as Instructor/Import worker
    participant U as Use case + PEP
    participant P as PDP
    participant G as Grade aggregate
    participant R as Conditional repository
    participant D as Grade DB
    T->>U: Request changeScore for grade X
    U->>P: Permission grades.edit on grade X?
    P-->>U: ALLOW / DENY / UNAVAILABLE
    alt ALLOW
        U->>G: Propose score change
        G-->>U: Return valid command + expectedVersion only
        U->>R: Conditional update by tenant/state/version
        R->>D: Conditional UPDATE
        D-->>R: Updated or conflict
        R-->>U: Outcome
    else DENY or indeterminate
        U-->>T: Deny; no write
    end
```

### Risk → Control → Verification

| Risk | Control | Required Test |
| --- | --- | --- |
| R-01 | Dedicated approval action, verified actor | Import worker cannot approve via any path |
| R-02 | State-transition commands | Direct `DRAFT → PUBLISHED` rejected |
| R-03 | No mutable references returned | Mutating snapshot leaves aggregate unchanged |
| R-04 | Strict input DTOs and allowlists | `approved`/`tenantId` rejected or never applied |
| R-05 | Per-workload DB grants/IAM | Import identity cannot modify approved statuses |
| R-06 | Conditional updates/transactions | Version conflicts never write stale state |
| R-07 | Per-reader DTO projections | Responses contain no internal fields |
| R-08 | Fail-secure on PDP errors | No sensitive fields updated |

### Trade-Offs and Residual Risks

The new design introduces more commands, DTOs, and tests; importers must handle conflict states rather than always overwriting. However, editing, approval, and publishing capabilities are now cleanly separated.

Residual risks: administrative scripts with genuinely high DB privileges can bypass code layers; misconfigured policies or permissions revoked mid-transaction; import loads causing contention. Separate admin privileges, govern migrations, define consistency policies, enforce quotas, and verify runtime behavior.

## 27. Pre-Implementation Design Workflow

1. **List assets:** which fields are sensitive, and which states carry high consequences?
2. **List callers:** HTTP, workers, batch jobs, admins, webhooks, internal libraries.
3. **Classify accessors:** what data may be viewed, by whom, through which projection?
4. **Classify mutators:** which actions may mutate state, under which conditions and actors?
5. **Write invariants:** score ranges, tenant boundaries, states, versions, and publishing rules.
6. **Eliminate excess interfaces:** raw entities, generic setters, mutating collection getters, admin DB handles.
7. **Identify trust boundaries:** where is client-supplied data verified?
8. **Design PEP/PDP:** who is authorized to run each command on each resource?
9. **Design data enforcement:** scoped repositories, DB grants/RLS, transactions, and concurrency.
10. **Set failure policies:** without `ALLOW`, trigger no sensitive side effects.
11. **Design DTOs/serialization:** every response exposes only needed fields.
12. **Build tests:** invariants, negative access, reference leaks, mass assignment, races, fault injection.
13. **Verify deployment:** real adapters, workload identities, migrations, DB/storage privileges.
14. **Evaluate trade-offs:** more interfaces, yet fewer bypass paths and lower security review cost.

### Abbreviated ADR Sample

```text
Decision ID: ENC-004
Topic: Restrict accessors/mutators of Grade and UserAccount.

Assets:
  Student grades, approval status, tenant, roles, and secrets.

Threat:
  Low-privilege callers use generic setters or mutable references
  to modify data, bypassing policy and workflow.

Decision:
  - Do not expose arbitrary setStatus/setTenantId/setRole.
  - Use business commands preserving state invariants.
  - Accessors return scoped projections/snapshots.
  - Actor/action/resource verified before mutators.
  - Repositories write with tenant/state/version conditions.
  - Restrict IAM/DB grants per workload.

Failure:
  PDP failures, version conflicts, or invalid data
  must never produce unauthorized side effects.

Verification:
  Invariant/reference-isolation unit tests;
  DTO contract tests; cross-tenant/mass-assignment integration tests;
  fault/TOCTOU tests; runtime permission checks.

Trade-offs:
  More methods/DTOs, added validation steps, and conflict handling.

Residual risks:
  DB admin bypass, policy drift, permissions revoked mid-flow.

Owner:
  Backend + Security + gradebook business owner.
```

## 28. Common Pitfalls and Misconceptions

**"Getters are read-only so they carry no security risk."** They can expose sensitive data, return mutable references, perform I/O, or become out-of-scope exfiltration paths.

**"If fields are private, authorization is unnecessary."** Private class fields do not authenticate actors or protect DBs, APIs, queues, and other workloads.

**"Returning `Readonly<T>` makes data immutable."** TypeScript `readonly` checks primarily at compile time; nested objects and runtime behavior still need proper copying/immutability design.

**"Copying arrays with spread is enough."** Element objects can still be internal references; deep copies or projections are needed for nested mutable state.

**"A setter validating scores 0–100 is safe."** It does not verify who may edit, which tenant, whether the class is locked, or whether grades are already published.

**"A generic `setStatus` is easy to reuse."** It obscures workflows and permits unintended state transitions.

**"An interface named `AuthorizedGradeWriter` guarantees authorization."** Identity, resource, and permissions must be verified at use time; interface names have no runtime enforcement.

**"DTOs should return every field for frontend convenience."** Data models may gain sensitive secrets/metadata that older callers inadvertently start seeing.

**"The ORM will call setters so domain invariants always hold."** Bulk updates, reflection, deserialization, or raw SQL can bypass domain methods depending on the framework.

**"Checking on the object prevents races."** State or relationships can change before commit; conditional updates and appropriate consistency are required.

**"All internal callers are trusted."** Workers, queues, and internal modules can still carry untrusted data or suffer compromise.

**"Reducing method count is enough to reduce attack surface."** One `executeAnything()` method is broader than multiple tightly scoped methods; what matters is the capabilities granted.

## 29. Practice Exercise: Narrowing the Grade Interface

A `Grade` class exposes these methods:

```ts
getRawRecord()
getMutableComments()
setScore(score)
setTenantId(tenant)
setApproved(approved)
setPublished(published)
setOwnerId(ownerId)
```

Callers include the HTTP API, CSV import worker, reporting, instructors, students, and admin tools. Workflow states are `DRAFT → REVIEWED → PUBLISHED`; students may view only published grades, instructors edit draft scores in assigned classes, and authorized approvers publish.

### Requirements

1. Identify **at least six risks** of the current interface.
2. Propose separate read APIs for students, instructors, and reporting; list allowed fields.
3. Propose **four commands** replacing generic setters and specify state transitions.
4. Identify boundaries where actor–action–resource and tenant scope must be checked.
5. Write **two positive tests**, **eight negative/fault tests**, and one mutable-reference protection test.
6. Explain how to handle write contention and the role of DB/IAM outside the class.

### Reference Solution Hints

**Risks:** `getRawRecord` leaks fields; comments getter returns mutable reference; `setTenantId` crosses tenants; `setApproved` or `setPublished` skips approval; `setScore` alters locked records; `setOwnerId` hijacks ownership; bulk imports can invoke setters bypassing permissions; raw entity responses leak metadata.

**Proposed accessors:** `getOwnPublishedGradeView`, `getTeacherCourseGradeView`, `getExportGradeProjection`, each passing through a PEP and returning allowlisted DTOs without exposing raw entities or internal references.

**Commands:** `changeDraftScore`, `submitForReview`, `approveReview`, `publishReviewedGrade`. Each enforces state invariants and runs through authorized use cases; post-publication corrections use a separate workflow.

**Positive tests:** assigned instructor edits valid `DRAFT` record; student views own `PUBLISHED` record. **Negative/fault tests:** unassigned instructor; different tenant; editing `PUBLISHED`; out-of-range score; request containing `tenantId`/`approved`; import worker trying to publish; PDP timeout; version conflict; response/download leaking fields; script using inappropriate DB role.

**Reference test:** mutating the array or elements in a snapshot returned from the getter leaves internal collections unchanged. **DB/consistency:** conditional updates checking state/version/tenant without dropping conditions on retry; workload-scoped DB/IAM privileges; if permissions depend on an external source, design decision freshness at commit time.

## 30. Accessor and Mutator Review Checklist

- [ ] Listed sensitive fields, state invariants, and actual callers?
- [ ] Public accessors have clear purposes and return only permitted fields?
- [ ] Are there any unnecessary paths returning raw entities, secrets, tokens, or DB handles?
- [ ] Do array/map/object getters return internal mutable references?
- [ ] For nested objects, do copies/projections eliminate mutable reference leaks?
- [ ] Are `Readonly<T>` or compile-time `private` modifiers mistaken for runtime boundaries?
- [ ] Do getters perform unexpected I/O, logging, lazy loading, or side effects?
- [ ] Can public mutators alter sensitive fields outside workflows?
- [ ] Avoided generic `setProperty`, `setStatus`, and unchecked `force` flags?
- [ ] Are valid state transitions and preconditions explicitly represented?
- [ ] Are domain invariants checked before generating write operations?
- [ ] Are actor/action/resource/tenant verified at the PEP rather than taken from the body?
- [ ] Are permission roles/relationships distinguished from valid object state?
- [ ] Are request/response DTOs allowlisted per use case?
- [ ] Can ORMs, bulk updates, deserialization, event replay, or admin scripts bypass domain logic?
- [ ] Do repositories restrict read/write scopes and enforce tenant conditions?
- [ ] Do DB grants/RLS/IAM/storage limit effective privileges of each workload?
- [ ] Are version conflicts, TOCTOU, and permission revocations handled per policy?
- [ ] When PDP/DB/storage fail, does the system remain fail-secure without broad fallback permissions?
- [ ] Do unit tests cover invalid transitions, ranges, hydration, and reference leaks?
- [ ] Do integration tests cover mass assignment, cross-tenant access, legacy APIs, and queues?
- [ ] Do negative tests verify before/after DB/job/queue/file state and side effects?
- [ ] Are ADRs, owners, exception permissions, trade-offs, and residual risks documented?

## 31. Key Takeaways

**Restricting accessors and mutators** is a direct application of encapsulation in secure design: never expose data or state-mutation capabilities simply for caller convenience. Accessors should return **exact permitted projections/snapshots**, without leaking secrets or mutable references. Mutators should be **semantically meaningful business commands** preserving invariants and valid state transitions, rather than free-form setters for `role`, `tenantId`, `status`, or `approved`. Yet private class fields and `readonly` types do not enforce access control alone; **PEPs must verify actor–action–resource–context**, while DB/IAM, transactions, and version checks constrain bypass paths and concurrency bugs. Only when read access, write access, and side effects are verified at every boundary does the system genuinely reduce attack surface and enforce least privilege in practice.
