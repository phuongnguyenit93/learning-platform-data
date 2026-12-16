# Sizing Use Cases and Splitting Them by Meaningful Responsibilities

## 1. The Problem: How Big Should a Use Case Be?

In a learning platform, learners can **submit course enrollments**, administrators can **approve** them, learners can **cancel** them, and the system can **issue certificates** once requirements are met. A common implementation puts everything into an `EnrollmentService` class containing every step from input validation, database reads, rule evaluation, state persistence, and event emission to sending emails.

At the opposite extreme is a system with dozens of classes such as `ValidateStudentInputUseCase`, `LoadCourseUseCase`, `CheckPublishedUseCase`, and `CreateEnrollmentRowUseCase`. Each class performs a tiny technical step without fulfilling a complete business goal. To understand "enrolling in a course," a reader must trace a long chain of interdependent use cases.

**Both extremes obscure architectural intent.** Clean Architecture does not measure use case size by line count, class count, table count, or endpoint count. A use case is responsible for **orchestrating one meaningful application goal for an actor**, using the domain to enforce policies and using ports to interact with the outside world.

This lesson belongs to the **Use Cases** chapter and focuses on choosing **granularity** and **responsibility boundaries**. After this lesson, learners will be able to:

1. Identify a use case by goal, actor, outcome, and policy rather than HTTP method names.
2. Recognize signs that a use case is too coarse or too fine-grained.
3. Separate domain policies, internal steps, and use cases with independent outcomes.
4. Choose boundaries aligned with authorization, transactions, errors, idempotency, and asynchronous processing.
5. Design use cases pointing inward toward the domain, define inner ports, and wire adapters through a composition root.
6. Test each use case without having to start a UI, database, or framework.

The running example is a learning platform's course enrollment workflow. The stated rules are **illustrative assumptions** that must be confirmed with domain stakeholders in a real implementation.

## 2. A Use Case Is an Application Goal, Not a Technical Trick

A use case answers the question:

> **Which actor asks the system to achieve what business outcome, under what conditions, and how is that outcome verified?**

Examples:

- `SubmitEnrollment` — a learner requests enrollment in a course.
- `ApproveEnrollment` — an authorized manager approves a pending enrollment.
- `CancelEnrollment` — a learner or manager cancels an enrollment per policy.
- `IssueCertificate` — the system issues a certificate once the learner meets requirements.

These names evoke **domain verbs and affected business objects**. They help readers understand what the system does, even if the web framework or database changes.

A use case is typically responsible for:

- Receiving input data in a protocol-independent shape, with a trusted actor/context.
- Determining which facts are needed and fetching them via **ports**.
- Applying domain policies via entities, value objects, or domain services.
- Coordinating execution order and interacting with storage/integration ports.
- Determining explicit application outcomes: success, rejection, conflict, or not found.
- Establishing the consistency boundary required by the business goal, together with adapters and their execution mechanisms.

A use case **should not** write raw SQL, construct HTTP responses, take framework request objects, or swallow all domain logic just because it "controls the flow."

### 2.1. Do Not Confuse Use Cases with Endpoints

One business action may be triggered from REST, GraphQL, CLI, or a background job. For example, both HTTP `POST /enrollments` and an admin CLI can invoke `SubmitEnrollment` if they genuinely share the same policy and outcome.

Conversely, an endpoint like `POST /courses/:id/actions` might handle multiple distinct actions. Do not force them all into one use case just because they share a URL path.

Likewise, not every HTTP GET must map to a heavy use case class: a simple read query can use a lightweight query handler or application boundary. What matters is **goal and responsibility**, not URL shape.

### 2.2. Do Not Confuse Use Cases with Entities or Domain Services

| Component | Primary Question | Example |
| --- | --- | --- |
| **Entity / Value Object** | Which business states and values are valid? | `Course.ensureAcceptingAt(nowMs)`, `Enrollment.approve()` |
| **Domain Service / Policy** | Which business rules hold given these facts? | `evaluateEnrollmentEligibility(facts)` |
| **Use Case / Application** | Which steps fulfill the user's goal? | `SubmitEnrollment.execute(input)` |
| **Port** | What external capability and contract does the core require? | `EnrollmentRegistrar.registerOnce(...)` |
| **Adapter** | How is specific I/O or protocol handled? | `PostgresEnrollmentRegistrar`, `EnrollmentHttpController` |
| **Composition Root** | Which concrete implementation binds to each port at startup? | Instantiating use case with PostgreSQL adapter and clock |

If you only need to evaluate an expression on data already in memory, you rarely need a new use case: consider a domain method or pure function. If you need a complete action with inputs, outputs, authorization, and business side effects, that is a use case candidate.

## 3. "Size" Has Multiple Dimensions Beyond Line Count

Two use cases can both be 80 lines long yet have completely different responsibility footprints. When deciding granularity, evaluate multiple dimensions:

| Dimension | Guiding Question | Signal to Consider Splitting |
| --- | --- | --- |
| **Goal** | Is there one primary business outcome? | There are two goals that can complete independently |
| **Actor & permissions** | Who requests it, and what permissions are checked? | One flow is learner-driven; another is admin-only |
| **Trigger** | Which event or command initiates each action? | One part runs on demand; another runs on schedule/events |
| **Lifecycle** | Do the actions happen in different stages? | Submitting today vs. approving days later |
| **Outcome** | How is success defined? | "Enrolled" differs from "Certificate issued" |
| **Consistency** | Which changes must succeed together? | Two steps need separate transactions or eventual consistency |
| **Rate of rule change** | Do policies change for different reasons? | Cancellation policy and certificate policy evolve independently |
| **Failures & retries** | Should one part fail without rolling back another? | Email failure must not undo a committed enrollment |
| **Observability** | Do tasks need independent status tracking? | Notification delivery needs separate monitoring/retries |
| **Reusability** | Do multiple goals share a decision rule or an entire workflow? | Share a domain policy rather than chaining use cases |

**Do not use line count as a hard rule** such as "every use case under 100 lines." A use case with one clear goal that coordinates several ports can still be cohesive. Conversely, a 30-line class coordinating two unrelated workflows is already poorly scoped.

## 4. Sketch the Contract Before Creating Classes

A practical technique is writing a concise **use case card**.

~~~text
Name: SubmitEnrollment
Primary actor: Authenticated learner
Trigger: Request to enroll in a course
Goal: Obtain a valid enrollment (or confirm one already exists)
Preconditions: Valid actor; course exists
Policy: Course accepts enrollments; product limits/conditions met
Required facts: Course, actor, current timestamp, existing enrollment state
Outcomes: created | already-exists | rejected | conflict
Primary side effect: Persist enrollment once without duplicates
Consistency contract: Prevent duplicates under concurrent requests
Post-completion: May emit event to trigger email
Exceptions: NotFound, NotAuthorized, NotOpen, ConcurrentChange
~~~

This card reveals boundaries immediately: the outcome "enrollment created" is independent of email delivery succeeding, whereas duplicate prevention is an intrinsic requirement of the enrollment operation itself.

A good use case does not have to contain every answer inside a single class. It **owns orchestration** and states the contract; pure rules live in the domain, while I/O mechanics live in adapters.

### Observable Outcomes Matter More Than Class Names

If `CheckEnrollmentEligibility` only returns a boolean for `SubmitEnrollment` to inspect and discard, it almost certainly belongs in a **domain policy**. However, if a learner has an independent goal to **preview eligibility requirements before enrolling**, a query use case `PreviewEnrollmentEligibility` adds real value: it has an actor, an explainable output, and no write side effects.

The same domain calculation can be shared, yet **previewing** never replaces re-verifying conditions during the **actual enrollment write** because underlying data and time can change in between.

## 5. Signs of an Oversized or Undersized Use Case

### 5.1. Oversized Use Case

A `LearningManagementUseCase` class with methods:

~~~typescript
class LearningManagementUseCase {
  async registerStudent(/* ... */) { /* ... */ }
  async approveRegistration(/* ... */) { /* ... */ }
  async cancelRegistration(/* ... */) { /* ... */ }
  async gradeExam(/* ... */) { /* ... */ }
  async issueCertificate(/* ... */) { /* ... */ }
  async sendNewsletter(/* ... */) { /* ... */ }
}
~~~

This class has many reasons to change: cancellation policies, grading logic, approval authority, notification channels, and certificate rules. Actors and success states differ. If the class also shares one giant transaction or dependency set, unrelated workflows become coupled.

Typical symptoms:

- Many branches like `if (action === "approve") ... else if (action === "cancel")`.
- A constructor taking numerous dependencies where each method uses only a subset.
- Every rule change touches and requires re-testing the same "hub" class.
- Permissions, errors, and retries across distinct goals get tangled together.
- A post-transaction task causes the primary action to report failure.
- "Success" cannot be explained in a single business sentence.

### 5.2. Undersized Use Case

One enrollment flow broken into:

~~~text
ValidateStudentInputUseCase
  -> FindCourseUseCase
  -> CheckCoursePublishedUseCase
  -> CheckCourseDeadlineUseCase
  -> InsertEnrollmentUseCase
  -> BuildEnrollmentResponseUseCase
~~~

Those names are **steps of a single goal**, not six independent goals. Creating a use case per step causes:

- Long call graphs that are hard to trace and obscure who owns the transaction.
- Duplicated or forgotten authorization checks between steps.
- Difficulty ensuring the whole workflow operates on a consistent data snapshot.
- Proliferating abstractions and DTOs purely for forwarding data.
- Lower-level "use cases" reused out of context without proper guards.

Instead, keep one orchestrating `SubmitEnrollment` and factor internal pieces into **private helpers**, **domain policies**, **value objects**, or **ports** based on responsibility.

### 5.3. A Quick Litmus Test

If you can say "the user has completed **X**" after calling a component, and **X** has its own success/failure criteria, it is a use case candidate. If you can only say "read a table," "validated a field," or "mapped a DTO," that is usually an implementation step inside another use case.

This is a heuristic, not an absolute law. An administrative job like **reconciling enrollments** can be a valid goal for a system actor even when no human clicks a button.

## 6. Discovering Boundaries via Scenarios and Lifecycle

For the course enrollment process, list intents over time:

| Intent / Scenario | Actor | Primary Outcome | Separate Use Case? |
| --- | --- | --- | --- |
| Submit enrollment | Learner | Enrollment created or confirmed existing | **Yes — SubmitEnrollment** |
| View enrollment status | Learner | Display data returned | **Separate query handler/application query when valuable** |
| Approve pending enrollment | Manager | `PENDING → ACTIVE` | **Yes — ApproveEnrollment** |
| Reject enrollment | Manager | `PENDING → REJECTED` | **Yes — RejectEnrollment** if it has distinct rules/outcomes |
| Cancel enrollment | Learner / Manager | Enrollment validly cancelled | **Yes — CancelEnrollment** |
| Evaluate progress and complete | Learner / System | `ACTIVE → COMPLETED` | **Yes — CompleteEnrollment** |
| Evaluate "is course published?" | Domain | True/false decision | **No — domain method/policy** |
| Write enrollment row to DB | Persistence adapter | Record persisted | **No — port implementation** |
| Send confirmation email after enrollment | Consumer / Job | Email sent or queued | **Not necessarily in enrollment use case**; separate task/handler |
| Issue certificate | Learner / System | Certificate issued per policy | **Yes — IssueCertificate** |

This table shows that **use case boundaries do not match database table boundaries**. Multiple use cases can touch the same `Enrollment` entity, yet be triggered by different intents and governed by different lifecycle rules.

### Authority and Timing Are Two Strong Split Signals

- **SubmitEnrollment** is executed immediately by the learner; created/existing feedback must be immediate and clear.
- **ApproveEnrollment** is executed later by an authorized party; it may happen days after submission.
- **CompleteEnrollment** is triggered by the system or learner once progress thresholds are met.

Merging all three into one generic "process enrollment" command hides permissions, preconditions, and validity windows. Splitting by intent lets each use case express one clear application policy.

## 7. A Decision Flow for Granularity

When proposing to split a piece of code into a new use case, follow this decision tree:

~~~mermaid
flowchart TD
    S["A group of behaviors inside a use case"] --> Q1{"Has its own business goal<br/>with an observable outcome?"}
    Q1 -->|"No"| Q2{"Is it a domain rule<br/>on facts already loaded?"}
    Q2 -->|"Yes"| D["Entity method / Domain policy"]
    Q2 -->|"No"| H["Internal helper, mapping, or Port/Adapter"]
    Q1 -->|"Yes"| Q3{"Has independent actor, timing,<br/>permissions, or outcome?"}
    Q3 -->|"Yes"| N["Consider a separate use case"]
    Q3 -->|"Unclear"| Q4{"Must both parts share one consistency<br/>boundary to fulfill the goal?"}
    Q4 -->|"Yes"| U["Keep one orchestrating use case;<br/>extract internal components"]
    Q4 -->|"No"| N
    N --> V["Verify contract, transaction,<br/>retries, and testability"]
    U --> V
    D --> V
    H --> V
~~~

**Extracting code into a class does not mean extracting a new use case.** Many helpers and domain services can coexist inside one use case. Conversely, two use cases can share a domain policy without calling each other.

### Ask About "Outcome Ownership"

Suppose a manager must **approve** an enrollment and then the system sends a notification. If the email fails, should the manager's approval be cancelled? Usually no. That indicates approval is complete once state is saved, whereas notification has its own failure/retry lifecycle.

By contrast, if an operation updates remaining seat capacity and creates an enrollment, and **both must succeed or neither should exist**, they belong in the same transactional contract of the enrollment use case, even if the implementation spans multiple internal steps.

## 8. A Sample Architecture Before Looking at Code

~~~mermaid
flowchart LR
    W["Web / CLI Adapter"] --> S["SubmitEnrollment<br/>Use Case"]
    A["Admin Adapter"] --> P["ApproveEnrollment<br/>Use Case"]
    S --> C["Course<br/>Domain Entity"]
    P --> E["Enrollment<br/>Domain Entity"]
    S --> RC["CourseCatalog<br/>Port"]
    S --> RW["EnrollmentRegistrar<br/>Port"]
    P --> RP["EnrollmentRepository<br/>Port"]
    P --> RA["CourseApprovalAccess<br/>Port"]
    AC["Persistence Adapter"] -.-> RC
    AW["Registration Adapter"] -.-> RW
    AP["Persistence Adapter"] -.-> RP
    AA["Authorization Adapter"] -.-> RA
~~~

Arrows from adapters to ports denote **source dependencies** of implementations on interfaces. `SubmitEnrollment` and `ApproveEnrollment` differ in goals and permissions, yet both rely on inner entities/domain logic.

The composition root instantiates concrete adapters and injects them into use case constructors. The domain imports neither frameworks, ORMs, nor application use cases. When swapping databases, typically only adapters and bootstrap code change, leaving enrollment policies untouched.

## 9. Domain Example: Placing Rules on the Right Owner

To stay focused on use case sizing, we use two simple entities: `Course` protects open-registration conditions; `Enrollment` protects approval transitions. Error types below use domain codes, not HTTP statuses.

~~~typescript
// domain/rules.ts
export class DomainRuleError extends Error {
  constructor(public readonly code: string) {
    super(code);
    this.name = "DomainRuleError";
  }
}

export class Course {
  constructor(
    public readonly id: string,
    private readonly status: "DRAFT" | "PUBLISHED" | "ARCHIVED",
    private readonly enrollmentClosesAtMs: number
  ) {
    if (!id.trim() || !Number.isSafeInteger(enrollmentClosesAtMs)) {
      throw new DomainRuleError("INVALID_COURSE");
    }
  }

  ensureAcceptingEnrollmentAt(nowMs: number): void {
    if (!Number.isSafeInteger(nowMs)) {
      throw new DomainRuleError("INVALID_TIME");
    }
    if (this.status !== "PUBLISHED") {
      throw new DomainRuleError("COURSE_NOT_PUBLISHED");
    }
    // In this example: enrolling at the exact deadline instant is still allowed.
    if (nowMs > this.enrollmentClosesAtMs) {
      throw new DomainRuleError("ENROLLMENT_CLOSED");
    }
  }
}

export class Enrollment {
  private constructor(
    public readonly id: string,
    public readonly studentId: string,
    public readonly courseId: string,
    private currentStatus: "PENDING" | "ACTIVE" | "CANCELLED" | "REJECTED"
  ) {}

  static restore(data: {
    id: string;
    studentId: string;
    courseId: string;
    status: "PENDING" | "ACTIVE" | "CANCELLED" | "REJECTED";
  }): Enrollment {
    if (!data.id.trim() || !data.studentId.trim() || !data.courseId.trim()) {
      throw new DomainRuleError("INVALID_ENROLLMENT");
    }
    if (!["PENDING", "ACTIVE", "CANCELLED", "REJECTED"]
          .includes(data.status)) {
      throw new DomainRuleError("INVALID_ENROLLMENT_STATUS");
    }
    return new Enrollment(
      data.id, data.studentId, data.courseId, data.status
    );
  }

  get status() {
    return this.currentStatus;
  }

  approve(): void {
    if (this.currentStatus !== "PENDING") {
      throw new DomainRuleError("APPROVAL_NOT_ALLOWED");
    }
    this.currentStatus = "ACTIVE";
  }
}
~~~

This example is intentionally compact. In a real project, factories/`restore` must validate **runtime data coming from adapters** rather than blindly trusting TypeScript types; entities may also carry versions, approver IDs, and timestamps per confirmed policy.

The methods `ensureAcceptingEnrollmentAt` and `approve` are **domain behaviors**, not separate `CheckCourseOpenUseCase` or `ChangeEnrollmentStatusUseCase` classes. They lack independent actors or application outcomes; they serve larger use cases.

## 10. First Use Case: SubmitEnrollment

### 10.1. Contract Independent of HTTP and Databases

Suppose product rules specify:

- Learners may enroll only for **themselves** through this self-service flow.
- The course must be published and within its enrollment window.
- Each learner–course pair has at most one enrollment record.
- If the course is concurrently updated, writes must not rely on a stale version without re-evaluating policy.

The use case uses three ports: reading the Course, reading time, and persisting the enrollment atomically.

~~~typescript
// application/submit-enrollment.ts
import { Course } from "../domain/rules";

export interface CourseCatalog {
  getById(courseId: string): Promise<
    { course: Course; revision: number } | null
  >;
}

export interface Clock {
  nowMs(): number;
}

export type RegistrationOutcome =
  | { kind: "created"; enrollmentId: string }
  | { kind: "already-exists"; enrollmentId: string }
  | { kind: "course-changed" };

export interface EnrollmentRegistrar {
  // Adapter contract:
  // 1. Do not create duplicate records for a student/course pair.
  // 2. Write only if the checked Course version still matches.
  // 3. Both conditions must be enforced atomically at persistence time.
  registerOnce(input: {
    studentId: string;
    courseId: string;
    expectedCourseRevision: number;
  }): Promise<RegistrationOutcome>;
}

export type SubmitEnrollmentInput = {
  actorId: string;    // Supplied by auth boundary, never trust HTTP body.
  studentId: string;
  courseId: string;
};

export type SubmitEnrollmentResult =
  | { status: "created"; enrollmentId: string }
  | { status: "already-exists"; enrollmentId: string }
  | { status: "not-found" }
  | { status: "not-authorized" }
  | { status: "conflict" };

export class SubmitEnrollment {
  constructor(
    private readonly courses: CourseCatalog,
    private readonly registrar: EnrollmentRegistrar,
    private readonly clock: Clock
  ) {}

  async execute(
    input: SubmitEnrollmentInput
  ): Promise<SubmitEnrollmentResult> {
    if (
      !input.actorId.trim() ||
      !input.studentId.trim() ||
      !input.courseId.trim()
    ) {
      throw new Error("INVALID_INPUT");
    }

    if (input.actorId !== input.studentId) {
      return { status: "not-authorized" };
    }

    const courseRecord = await this.courses.getById(input.courseId);
    if (!courseRecord) {
      return { status: "not-found" };
    }

    courseRecord.course.ensureAcceptingEnrollmentAt(
      this.clock.nowMs()
    );

    const saved = await this.registrar.registerOnce({
      studentId: input.studentId,
      courseId: courseRecord.course.id,
      expectedCourseRevision: courseRecord.revision
    });

    if (saved.kind === "course-changed") {
      return { status: "conflict" };
    }

    return {
      status: saved.kind === "created" ? "created" : "already-exists",
      enrollmentId: saved.enrollmentId
    };
  }
}
~~~

A use case like this has multiple steps, yet all steps serve **one business outcome**: an enrollment is created, confirmed already existing, or explicitly rejected. There is no need to split each step into a sub-use-case.

**Authorization note:** `actorId` in the example must come from a trusted authentication context, never freely from client-supplied JSON. If the system supports delegates or admins enrolling on someone's behalf, that is a distinct policy requiring explicit inputs and authorization rules.

### 10.2. Who Is Responsible at Each Step?

| Operation | Responsible Component | Why? |
| --- | --- | --- |
| Convert JSON into valid input, extract verified identity | Inbound adapter | Concerns HTTP and authentication |
| Compare actor against target student | Use case / authorization policy | Authority to perform the action |
| Load Course | Application via `CourseCatalog` | Gather facts for decision |
| Check course published and deadline not passed | Domain `Course` | Infrastructure-independent domain rule |
| Request unique write / reject stale version | Application via `EnrollmentRegistrar` | Consistency contract of the goal |
| SQL, unique constraints, transactions | Adapter/database | Mechanism fulfilling the contract |
| Return HTTP 201, 200, 403, 404, or 409 | Controller/presenter | Translate application outcome to protocol |

**Never equate "a port declares atomicity" with "atomicity is guaranteed."** The adapter must implement it and integration tests must prove it. If Course and Enrollment live in separate services, a local database transaction cannot enforce cross-service revision checks; rethink consistency boundaries or design a distributed workflow.

**Time rules:** the example checks the deadline at `clock.nowMs()` prior to saving. That corresponds to "valid at evaluation time." If business requires the course to still be open **at commit time**, the adapter/port must also enforce time within the transaction or apply an appropriate final check. Adding a version column alone does not solve elapsed time.

## 11. Second Use Case: ApproveEnrollment

Approval differs from submission in **actor**, **timing**, **starting state**, and **outcome**. Thus it is a separate use case, even though both operate on the `Enrollment` entity.

~~~typescript
// application/approve-enrollment.ts
import { Enrollment } from "../domain/rules";

export interface EnrollmentRepository {
  load(id: string): Promise<
    { entity: Enrollment; version: number } | null
  >;

  saveIfVersionMatches(
    entity: Enrollment,
    expectedVersion: number
  ): Promise<"saved" | "conflict">;
}

export interface CourseApprovalAccess {
  canApprove(
    actorId: string,
    courseId: string
  ): Promise<boolean>;
}

export type ApproveEnrollmentResult =
  | { status: "approved" }
  | { status: "not-found" }
  | { status: "not-authorized" }
  | { status: "conflict" };

export class ApproveEnrollment {
  constructor(
    private readonly enrollments: EnrollmentRepository,
    private readonly access: CourseApprovalAccess
  ) {}

  async execute(input: {
    enrollmentId: string;
    actorId: string;
  }): Promise<ApproveEnrollmentResult> {
    if (!input.enrollmentId.trim() || !input.actorId.trim()) {
      throw new Error("INVALID_INPUT");
    }

    const record = await this.enrollments.load(input.enrollmentId);
    if (!record) {
      return { status: "not-found" };
    }

    const allowed = await this.access.canApprove(
      input.actorId, record.entity.courseId
    );
    if (!allowed) {
      return { status: "not-authorized" };
    }

    record.entity.approve(); // State guard belongs to domain.

    const saved = await this.enrollments.saveIfVersionMatches(
      record.entity, record.version
    );

    return saved === "saved"
      ? { status: "approved" }
      : { status: "conflict" };
  }
}
~~~

If the entity is not `PENDING`, `approve()` throws `DomainRuleError("APPROVAL_NOT_ALLOWED")`. The inbound adapter/presenter translates the error into an appropriate protocol response. The use case never throws framework-specific `HttpException`s.

### Why Not Call SubmitEnrollment and Then Flip Status?

Because `ApproveEnrollment` is not a variant of creating an enrollment. It operates on an existing entity, requires different permissions, runs at a different point in time, and uses a version-checked save contract. Calling `SubmitEnrollment` would distort intent and risk unintended side effects.

### Concurrency Between Approval and Cancellation

Two requests can load the same `PENDING` record:

~~~text
T1: Admin A loads PENDING, version 8.
T2: Learner B loads PENDING, version 8.
T3: A calls approve() -> ACTIVE in memory.
T4: B calls cancel() -> CANCELLED in memory.
T5: A calls saveIfVersionMatches(version=8) -> saved, version 9.
T6: B calls saveIfVersionMatches(version=8) -> conflict.
~~~

Optimistic concurrency ensures both operations cannot **succeed against the stale version**. If you want to retry the cancellation request, you must **reload and re-evaluate guards against the new version**, not just bump the version number in SQL.

Thus two use cases can share ports or entities without sharing the same workflow.

## 12. When Is a Helper or Domain Policy All You Need?

Do not split a block into a use case merely because it is long. Classify by **meaning**.

### 12.1. Internal Helper for Readability

~~~typescript
class SubmitEnrollment {
  // ... injected ports ...

  private requireValidInput(input: SubmitEnrollmentInput): void {
    if (!input.studentId.trim() || !input.courseId.trim()) {
      throw new Error("INVALID_INPUT");
    }
  }

  // execute() calls helper and continues a single business goal.
}
~~~

`requireValidInput` is a step inside `SubmitEnrollment`, not an independent use case. When logic concerns only one class and has no public contract, a private method is enough.

### 12.2. Domain Policy for a Reusable Decision

~~~typescript
type EligibilityFacts = Readonly<{
  coursePublished: boolean;
  requiredLessonsComplete: boolean;
  enrollmentOpen: boolean;
}>;

type EligibilityDecision = Readonly<{
  allowed: boolean;
  reasons: readonly string[];
}>;

function evaluateEnrollmentEligibility(
  facts: EligibilityFacts
): EligibilityDecision {
  const reasons: string[] = [];

  if (!facts.coursePublished) reasons.push("COURSE_NOT_PUBLISHED");
  if (!facts.requiredLessonsComplete) reasons.push("PREREQUISITES_INCOMPLETE");
  if (!facts.enrollmentOpen) reasons.push("ENROLLMENT_CLOSED");

  return { allowed: reasons.length === 0, reasons };
}
~~~

This is a **pure domain function** given valid facts and no hidden state. Both the submission use case and a preview use case can call the same policy without calling each other.

**Do not push every check into a generic `ValidationUseCase`**. If a rule ties directly to an entity, keep it on the entity. If a decision combines multiple facts without I/O, a domain policy is the natural choice.

### 12.3. Port for an External Capability

`EnrollmentRegistrar.registerOnce(...)` is a **persistence contract**, not a `SaveEnrollmentUseCase`. A port tells adapters what behavior must be guaranteed; it does not invent a new business goal.

### 12.4. A Genuine Use Case Candidate: Previewing Eligibility

If learners have a screen to proactively check "What do I need to qualify for enrollment?", you can introduce `PreviewEnrollmentEligibility`. It is a **query use case** with dedicated explanatory output and no write side effects, still sharing the domain policy with `SubmitEnrollment`.

However, preview results hold only at the evaluated snapshot/timestamp. The write use case must re-evaluate conditions rather than blindly trusting an earlier preview result.

## 13. Transaction Boundaries Matter More Than Method Length

When splitting use cases, ask **which parts must succeed or fail together**.

### Example: Enrollment and Seat Reservation

If a course has a 30-seat cap and policy states **an enrollment is accepted only if a seat is reserved**, then two effects:

1. Creating the enrollment.
2. Decrementing remaining seats or incrementing reserved seats.

must be coordinated so capacity is never exceeded, even under concurrent requests. **Splitting them into two separate sequential use cases** does not create a consistency guarantee.

An application port can express an atomic operation aligned with business need:

~~~typescript
export type SeatReservationOutcome =
  | { kind: "enrolled"; enrollmentId: string }
  | { kind: "already-enrolled"; enrollmentId: string }
  | { kind: "course-full" }
  | { kind: "conflict" };

export interface EnrollmentWithSeatReservation {
  reserveAndEnroll(input: {
    courseId: string;
    studentId: string;
    expectedCourseRevision: number;
  }): Promise<SeatReservationOutcome>;
}
~~~

The port mentions neither SQL nor MongoDB. The adapter is responsible for implementing exact semantics via constraints, conditional updates, or appropriate transactions. **Never treat a method name as proof of atomicity**: integration tests with concurrent requests are required.

If seat reservation lives in a different service, a local SQL transaction in the enrollment service will not suffice. You must re-evaluate consistency boundaries or model a `PENDING_RESERVATION` state and compensation workflow per confirmed policy.

### One Use Case Does Not Necessarily Equal One Transaction

A use case might run several queries before writing, or coordinate long-running work across multiple commit points. Conversely, multiple application actions might be grouped inside one transaction owned by an application coordinator. **Do not equate use case count with transaction count.**

The principle to uphold: **meaningful goals, success commitments, and consistency boundaries** must be explicitly stated; splitting classes must never quietly break those guarantees.

## 14. Post-Transaction Work: Split by Lifecycle and Failure Modes

Suppose successful enrollment must send a confirmation email and update learner analytics. Neither task needs to finish before the learner receives confirmation that they are enrolled.

A tightly coupled design:

~~~typescript
async function submitEnrollmentWithEmail(input: Input) {
  const result = await createEnrollment(input);
  await emailClient.sendConfirmation(input.studentId);
  await analyticsClient.trackEnrollment(input.courseId);
  return result;
}
~~~

If email or analytics fails, the HTTP request may return an error even though the database already saved the enrollment. The user retries, increasing load or causing duplicate side effects.

Depending on reliability requirements, a better design is:

~~~mermaid
sequenceDiagram
    actor Student as Learner
    participant Controller as Controller
    participant Submit as SubmitEnrollment
    participant DB as Database + Outbox
    participant Relay as Outbox Relay
    participant Broker as Message Broker
    participant Email as Email Consumer

    Student->>Controller: Request enrollment
    Controller->>Submit: execute(input)
    Submit->>DB: commit enrollment + outbox event
    DB-->>Submit: created
    Submit-->>Controller: created
    Controller-->>Student: Enrollment result
    Relay->>DB: Read unpublished events
    Relay->>Broker: Publish EnrollmentCreated
    Broker-->>Email: Delivery (may duplicate)
    Email->>Email: Deduplicate + send email
~~~

Here:

- `SubmitEnrollment` owns the outcome **enrollment committed**.
- `EnrollmentCreated` announces a domain fact that already happened.
- The email consumer/notification handler has its own job, retries, and monitoring.
- A transactional outbox records the intent to publish in the same transaction as the enrollment, preventing event loss between commit and publish.
- Messages can be delivered more than once; consumers must handle idempotency where needed.

**Separating asynchronous handling does not mean every consumer is a user-facing use case.** A notification handler can be an application handler for a background task. If a background job has its own goal, permissions, and outcome—such as `GenerateMonthlyLearningReport`—it can be modeled as a use case for a system actor.

### Only Return Outcomes Actually Achieved

If the UI says "email sent" the moment a message is queued, that is semantically wrong. Distinguish `accepted`, `queued`, `sent`, and `failed` according to the real contract. Splitting use cases clarifies lifecycles, but does not replace explicit state tracking.

## 15. One Use Case Calling Another: When Does It Make Sense?

A new requirement may appear: "enroll in multiple courses in a learning path." You might think of `EnrollStudentInLearningPath` calling `SubmitEnrollment` multiple times.

There is no absolute ban on one use case calling another. However, examine:

1. **Authorization:** does the lower-level use case check permissions suited to internal invocation?
2. **Transactions:** should each enrollment commit separately, or must the entire path be atomic?
3. **Side effects:** could events/emails fire before the whole path succeeds?
4. **Idempotency:** will retrying the path create duplicate enrollments or notifications?
5. **Error contract:** if the third course fails, do the first two stay enrolled?
6. **Circular dependencies:** are use cases starting to call back and forth or know each other's internals?

If the goal "enroll in learning path" must be **all-or-nothing atomic**, calling `SubmitEnrollment` three times (each committing separately) may be wrong. A dedicated orchestration with its own consistency contract—using shared domain policies and appropriate ports—is better.

If the goal is **performing independent enrollments while allowing partial success**, an application workflow calling multiple commands/handlers can work, provided result semantics are clear. Prefer sharing business logic via **domain services** and sharing mechanics via **ports** rather than coupling use cases unnecessarily.

### A Pragmatic Rule

**Reusing a rule differs from reusing an entire workflow.** If two use cases simply share the check "course is published," extract a domain policy/method. If they genuinely share the exact same application workflow and postconditions, an appropriate coordinator may make sense. Never create a "sub-use-case" merely to avoid repeating two lines of `if`.

## 16. Organize by Reasons to Change, Not by Tables or CRUD

A database-driven folder layout might look like:

~~~text
services/
  EnrollmentService.ts
  CourseService.ts
  UserService.ts
repositories/
  EnrollmentRepository.ts
  CourseRepository.ts
~~~

This is not automatically wrong, but if `EnrollmentService` holds many unrelated workflows, it hides the actions the system actually supports.

Organizing by feature/use case makes intent clearer:

~~~text
src/
  domain/
    course/
      Course.ts
      EnrollmentPolicy.ts
    enrollment/
      Enrollment.ts
      EnrollmentStatus.ts

  application/
    enrollment/
      SubmitEnrollment.ts
      ApproveEnrollment.ts
      CancelEnrollment.ts
      PreviewEnrollmentEligibility.ts
      ports/
        CourseCatalog.ts
        EnrollmentRepository.ts
        EnrollmentRegistrar.ts
    certificates/
      IssueCertificate.ts

  adapters/
    http/
      EnrollmentController.ts
      CertificateController.ts
    persistence/
      PostgresCourseCatalog.ts
      PostgresEnrollmentRepository.ts
      PostgresEnrollmentRegistrar.ts

  bootstrap/
    compositionRoot.ts
~~~

This is one viable layout, **not a mandatory directory structure** of Clean Architecture. Large projects can group everything by feature slice while still keeping the Dependency Rule intact within each feature.

### Why Not Split Purely by CRUD?

`CreateEnrollment`, `UpdateEnrollment`, and `DeleteEnrollment` can be helpful names in a simple CRUD app. But when the domain has approval, cancellation, and completion rules, a generic `UpdateEnrollment(input)` accepting an arbitrary `status` easily bypasses guards and permissions.

`ApproveEnrollment` states **the intent and policy applied**. It also lets you test a concrete business behavior instead of testing endless combinations of partial field updates.

## 17. Use Case Granularity and Input/Output Contracts

Inputs and outputs are **application boundaries**, not clones of framework requests/responses. Each use case needs only the fields required for its goal.

### 17.1. Avoid Overloaded Shared DTOs

~~~typescript
// Prone to mixing goals:
type EnrollmentActionRequest = {
  action: "submit" | "approve" | "cancel" | "complete";
  studentId?: string;
  courseId?: string;
  enrollmentId?: string;
  approvedBy?: string;
  cancelReason?: string;
  completionEvidenceId?: string;
};
~~~

Such a DTO permits invalid combinations: `action = "approve"` with `cancelReason` set, or a missing `enrollmentId`. Controllers end up with tangled validation branches, and the use case becomes a giant switch statement.

Focused inputs are much clearer:

~~~typescript
type SubmitEnrollmentInput = Readonly<{
  actorId: string;
  studentId: string;
  courseId: string;
}>;

type ApproveEnrollmentInput = Readonly<{
  actorId: string;
  enrollmentId: string;
}>;

type CancelEnrollmentInput = Readonly<{
  actorId: string;
  enrollmentId: string;
  reason: string;
}>;
~~~

If a value carries its own invariants, use `StudentId`, `CourseId`, or `CancellationReason` value objects. However, do not wrap every string in a class when it has no distinct semantics or rules.

### 17.2. Outcomes Reflect Use Case Commitments

For example:

| Use Case | Success Outcomes | Rejection / Conflict Outcomes |
| --- | --- | --- |
| `SubmitEnrollment` | `created`, `already-exists` | `not-authorized`, `not-found`, `conflict`, domain errors |
| `ApproveEnrollment` | `approved` | `not-authorized`, `not-found`, `conflict`, `APPROVAL_NOT_ALLOWED` |
| `CancelEnrollment` | `cancelled` | `CANCELLATION_NOT_ALLOWED`, `conflict` |
| `IssueCertificate` | `issued`, `already-issued` | `requirements-not-met`, `conflict` |

Controllers/presenters can map these outcomes to HTTP 201, 200, 403, 404, or 409 per API conventions. Domain and application never need to depend on `Request`, `Response`, or `HttpException`.

### 17.3. Do Not Swallow Important Errors

When splitting use cases, never collapse all failures into `false`. "Not eligible," "not found," "unauthorized," "concurrent conflict," and "database unavailable" are distinct situations. Explicit contracts help callers react properly, especially for retries.

## 18. Testing to Confirm Use Case Boundaries Are Sound

A use case with a focused goal is easy to test using **fake ports**. Tests need neither an HTTP server nor PostgreSQL to verify orchestration sequence and business responses.

### 18.1. Unit Test for SubmitEnrollment

~~~typescript
import { strict as assert } from "node:assert";
import { Course } from "../domain/rules";
import {
  CourseCatalog,
  EnrollmentRegistrar,
  SubmitEnrollment
} from "../application/submit-enrollment";

const calls: string[] = [];

const courses: CourseCatalog = {
  async getById(courseId) {
    calls.push("get-course");
    return {
      course: new Course(courseId, "PUBLISHED", 3000),
      revision: 7
    };
  }
};

const registrar: EnrollmentRegistrar = {
  async registerOnce(input) {
    calls.push("register");
    assert.equal(input.expectedCourseRevision, 7);
    return { kind: "created", enrollmentId: "enr-9" };
  }
};

const useCase = new SubmitEnrollment(
  courses,
  registrar,
  { nowMs: () => 2000 }
);

const result = await useCase.execute({
  actorId: "student-1",
  studentId: "student-1",
  courseId: "course-9"
});

assert.deepEqual(result, {
  status: "created",
  enrollmentId: "enr-9"
});
assert.deepEqual(calls, ["get-course", "register"]);
~~~

The test focuses on the goal **submitting an enrollment**, without checking SQL or HTTP status codes. Another test can supply a `DRAFT` Course to confirm the domain rejects it and `registrar.registerOnce` is never called.

### 18.2. Unit Test for ApproveEnrollment

~~~typescript
import { strict as assert } from "node:assert";
import { Enrollment } from "../domain/rules";
import {
  ApproveEnrollment
} from "../application/approve-enrollment";

let saved = false;

const approve = new ApproveEnrollment(
  {
    async load() {
      return {
        entity: Enrollment.restore({
          id: "enr-9",
          studentId: "student-1",
          courseId: "course-9",
          status: "PENDING"
        }),
        version: 3
      };
    },
    async saveIfVersionMatches(entity, expectedVersion) {
      assert.equal(expectedVersion, 3);
      assert.equal(entity.status, "ACTIVE");
      saved = true;
      return "saved";
    }
  },
  {
    async canApprove(actorId, courseId) {
      return actorId === "manager-1" && courseId === "course-9";
    }
  }
);

const outcome = await approve.execute({
  actorId: "manager-1",
  enrollmentId: "enr-9"
});

assert.deepEqual(outcome, { status: "approved" });
assert.equal(saved, true);
~~~

Add tests for unauthorized callers, cancelled enrollments, and version conflicts. Those tests demonstrate the independence of approval rules from the enrollment creation flow.

### 18.3. Integration and Architecture Tests Are Still Needed

| What Must Be Proven | Test Type |
| --- | --- |
| Domain only permits `PENDING → ACTIVE` | Unit test on `Enrollment` |
| Submit does not persist when Course is unpublished | Use case unit test + fake ports |
| Unauthorized actor cannot approve | Use case test |
| Two concurrent enrollments do not create duplicates | Integration test with real DB/constraints |
| Saving with stale version returns `conflict` | Adapter integration/contract test |
| Enrollment and outbox commit/roll back together | Transaction integration test |
| Adapters do not violate port contracts | Contract test |
| Domain/application import no adapters/ORMs | Architecture test / import lint |
| HTTP mapping produces expected status and schema | Controller/integration test |

Never expect a unit test with fake ports to prove database atomicity. Each boundary needs the right kind of test.

## 19. Process for Refactoring an Oversized Use Case

Suppose a project currently has `EnrollmentService.process(action, payload)` doing everything. You can refactor incrementally without breaking policy:

1. **List real goals.** Enumerate Submit, Approve, Cancel, Complete with their actors and outcomes. Do not start by creating empty files.
2. **Specify current behavior.** Document state transitions, permissions, errors, side effects, and user-expected outcomes.
3. **Identify consistency boundaries.** Which changes must commit together, and which can happen post-transaction?
4. **Extract domain rules from controllers/ORM.** Move invariants into entities and multi-fact calculations into pure policies.
5. **Create consumer-owned ports.** Name them by need such as `registerOnce` and `saveIfVersionMatches`; do not copy every ORM method.
6. **Define dedicated inputs/outputs.** Each use case accepts only the facts relevant to its goal.
7. **Extract one use case first.** For example, extract Submit to `SubmitEnrollment` while keeping the old endpoint delegating via an adapter.
8. **Write behavioral and failure tests.** Cover duplicates, closed courses, unauthorized callers, and concurrent requests.
9. **Isolate post-transaction side effects.** Extract email/analytics where requirements allow; use an outbox when reliability requires it.
10. **Continue splitting independent goals.** Approve, Cancel, Complete—without creating a use case for every `if` statement or lookup.
11. **Verify dependency direction and composition root.** Domain and application import no frameworks or persistence implementations.
12. **Compare against acceptance criteria.** Ensure refactoring preserves confirmed business rules rather than silently changing permissions or states.

A good refactor may **increase file count** while **reducing the reasons each use case must change**. Success is measured not by how many new classes were created, but by the ability to modify one specific policy without touching unrelated goals.

## 20. Review Checklist: Is a Use Case the Right Size?

When reviewing a pull request, answer these questions:

- **Name:** Can the goal be stated with one domain verb and object?
- **Actor:** Who triggers it? Does actor/context come from an authenticated source?
- **Start/end:** What does "success" mean, and when is the outcome confirmed?
- **Single responsibility:** Does the class bundle independent actions with different permissions, timing, or lifecycles?
- **Granularity:** Is any "use case" merely a technical step or single-field check?
- **Domain:** Are rules placed in the right entity/value object/domain policy?
- **Ports:** Does the use case avoid importing SQL, ORMs, HTTP clients, or adapter implementations?
- **Consistency:** What must be atomic, and what can be eventually consistent?
- **Concurrency:** Are stale data, resource limits, and duplicates protected under concurrent requests?
- **Retries:** Does the action have clear idempotency semantics or risk duplicate side effects?
- **Post-transaction:** Can email, reporting, or analytics cause the primary action to fail unexpectedly?
- **Inputs/outputs:** Do DTOs describe the goal without unrelated optional fields?
- **Errors:** Does it separate rule violations, unauthorized callers, missing records, conflicts, and infrastructure outages?
- **Testing:** Do unit tests read like use case behavior? Do integration tests verify key adapter contracts?
- **Dependency direction:** Does it comply with the Dependency Rule if you swap frameworks or databases?

Use this checklist to spot design issues, not as a mechanical rule like "over 5 dependencies means you must split." Always evaluate **business reasons** and real boundaries.

## 21. Practice Scenarios

### Scenario A — Enrolling and Sending Email

A learner enrolls successfully, but the email service is unreachable. Should `SubmitEnrollment` return a failure and roll back the enrollment?

**Hint:** If the business defines completion as committing the enrollment, email is a post-transaction side effect; an email outage should not undo the enrollment. Use an outbox and retrying consumer per reliability requirements.

### Scenario B — Eligibility Checks as Standalone Use Cases

`SubmitEnrollment` calls `CheckCoursePublishedUseCase` and `CheckEnrollmentDeadlineUseCase`. Both classes take a Course and timestamp and return a boolean, with no distinct actor or application outcome.

**Hint:** Consider merging them into `Course.ensureAcceptingEnrollmentAt(nowMs)` or a pure domain policy. Keep `SubmitEnrollment` orchestrating the enrollment.

### Scenario C — Approve and Reject in One Class

A class `ReviewEnrollment` takes `decision: "approve" | "reject"`. Both use the same actor, permissions, starting state, and transaction; they differ in target status and rejection reason. Must they be split?

**Hint:** Not necessarily. It can be one goal ("record review decision") if the business views it as a single unified action with a clean contract. If rules, outputs, permissions, or lifecycles diverge, separate `ApproveEnrollment` and `RejectEnrollment` will be easier to maintain. Judge by **reasons to change**, not mechanically by verb count.

### Scenario D — Enrolling in Three Courses on a Learning Path

New requirement: when a learner enrolls in a three-course path, the system must confirm success only if seats are reserved in all three. Should it call `SubmitEnrollment` three times independently and return success?

**Hint:** Not if each call commits separately. You need a path-level use case/workflow with an atomic contract or an explicit pending/compensation state; design depends on whether courses share a store or span multiple services.

### Scenario E — Auto-Approval

Some courses require no manager review; enrollments are accepted automatically. Should we delete `ApproveEnrollment` and move all rules into `SubmitEnrollment`?

**Hint:** Treat this as course review policy. `SubmitEnrollment` can conclude in the policy-appropriate status, or an automated application workflow can handle it if lifecycles differ. Never invoke an admin use case with a fake actor to bypass authorization; reuse domain policies and decide status according to business meaning.

### Scenario F — Update-All-Attributes Endpoint

An API `PATCH /enrollments/:id` lets callers send any field, including `status`. The team uses a single `UpdateEnrollmentUseCase`. What problems can arise?

**Hint:** Callers can bypass state-transition policies, blur permissions, muddy audits, and obscure errors. Split into **meaningful commands** like approve/cancel/complete, or at minimum strictly constrain editable fields per state.

### Scenario G — Reusing Code Between Two Use Cases

`PreviewEnrollmentEligibility` and `SubmitEnrollment` both check course conditions, except one returns a list of reasons and the other writes an enrollment. Should Preview call Submit in `dryRun` mode?

**Hint:** Usually no: `dryRun` on a write use case complicates contracts and side-effect safety. Share a **pure domain policy**, letting Preview and Submit manage their own orchestration, facts, and consistency; Submit must verify conditions appropriately at write time.

### Scenario H — A Use Case Over 200 Lines

An `IssueCertificate` use case is 230 lines long yet has one clear goal, with sections for loading facts, evaluating policy, saving the certificate, writing outbox rows, and mapping results. Must it be split into two use cases?

**Hint:** No. Refactor cohesive blocks into policies, helpers, and adapters/ports; split into another use case only if an **independent application goal** with a genuinely separate contract emerges.

## 22. Summary

**A use case should be large enough to complete one meaningful business goal, yet focused enough not to carry multiple independent goals.** The primary measure is not line count or endpoint count, but actors, conditions, outcomes, lifecycle, permissions, reasons to change, and consistency guarantees.

In Clean Architecture, use cases orchestrate; entities/value objects/domain policies enforce rules; ports declare I/O needs; adapters implement concrete mechanics; the composition root wires them together. When a step is merely a pure check or internal step, use an appropriate inner construct rather than turning it into a "micro use case." When an action has its own outcome and timing, consider splitting it with explicit boundaries.

This design keeps **business policies independent of UI, databases, and frameworks**, making systems easier to evolve while preserving authorization, transactions, safe retry behavior, and data integrity.
