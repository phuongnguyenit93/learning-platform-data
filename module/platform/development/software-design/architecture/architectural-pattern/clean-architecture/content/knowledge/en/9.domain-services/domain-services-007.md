# Avoiding Giant Domain Services and Avoiding Stripping All Behavior Out of Entities

In Clean Architecture, a **Domain Service** is where you place a business policy that **does not naturally belong to a specific Entity or Value Object**, yet is still a policy of the domain. Domain Services help models express decisions spanning multiple business concepts without forcing one Entity to know too much about other Entities.

Two common extremes occur: a **giant Domain Service** absorbing every rule from course creation to enrollment and billing; or **anemic Entities** holding only raw data while all conditions are moved into services. Both erode responsibility boundaries and raise the cost of change.

This lesson belongs to the **Domain Services** chapter of module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. The module's overall goal is applying the **Dependency Rule** to separate business policies from UI, databases, and frameworks; designing Entities, Use Cases, boundaries, adapters, composition roots, and dependency tests to refactor systems toward easier change.

**Specific objective:** learn how to place behavior according to policy ownership, build focused Domain Services, distinguish them from Application Services/Use Cases, and spot signs of anemic domain models.

## 1. What a Domain Service Is and Is Not

A Domain Service represents a **domain capability or decision** with no single reasonable owning domain object. It typically:

- Is named in **business language**, such as `EnrollmentEligibilityPolicy` or `TuitionDiscountPolicy`.
- Accepts Entities, Value Objects, or domain facts and returns a meaningful **domain decision/result**.
- Knows nothing about HTTP, ORMs, SQL, UI, or server startup.
- Can be pure and stateless; this is a convenient choice for many policies, not a mandatory requirement for every Domain Service.
- Does not turn into an orchestrator for an entire user goal or a dumping ground for CRUD operations.

In Clean Architecture, Domain Service code belongs to **inner policies**. Application code may invoke it, while outer adapters execute technical details through ports. **Not every class ending in `Service` is a Domain Service.**

| Component | Primary responsibility | Example |
| --- | --- | --- |
| **Entity** | Protects invariants and state belonging to itself | `Course.openEnrollment()`, `Learner.suspend()` |
| **Value Object** | Protects meaning, values, and operations of an immutable concept | `Money.add()`, `DateRange.overlaps()` |
| **Domain Service** | Enforces a domain policy needing data or rules from multiple concepts, belonging to no single Entity | `EnrollmentEligibilityPolicy.assess(learner, course)` |
| **Application Service / Use Case** | Orchestrates a user goal: loads data, invokes policies, persists or emits events via ports | `EnrollLearner.execute(command)` |
| **Adapter/Infrastructure** | Translates data, queries DBs, calls SDKs/APIs, maps protocol errors | `PostgresEnrollmentRegistrar`, HTTP controller |

A Domain Service can be small, even a single method. **Class length is not the criterion**—its **reason for existing and responsibility boundary** are.

## 2. Two Extremes: God Domain Service and Anemic Domain Model

### 2.1. God Domain Service: Everything in One Place

~~~typescript
// Anti-example: too many reasons to change in a single class.
class LearningDomainService {
  createCourse(data: unknown) { /* ... */ }
  renameCourse(courseId: string, title: string) { /* ... */ }
  enrollLearner(learnerId: string, courseId: string) { /* ... */ }
  calculateTuition(courseId: string) { /* ... */ }
  refundPayment(paymentId: string) { /* ... */ }
  publishCourse(courseId: string) { /* ... */ }
  sendWelcomeEmail(learnerId: string) { /* ... */ }
  exportAttendanceCsv(courseId: string) { /* ... */ }
}
~~~

This class may have to change when course naming rules change, curriculum rules change, payment providers change, or CSV formats change. Unrelated reasons to change are mixed together in one spot.

Common consequences:

- One class accumulates numerous dependencies on repositories, providers, clocks, emailers, and mappers.
- Unit-testing a single policy requires faking many unrelated capabilities.
- Editing one task easily breaks other behaviors; merge conflicts increase when multiple developers edit it.
- Method names fail to clarify consistency boundaries of individual Entities.
- The Domain Service risks becoming a **“God Object”**: simultaneously policy, application, and infrastructure.

Note: **many lines of code do not automatically make a God Service** if they express a single complex yet cohesive business algorithm. What matters is the count of **independent responsibilities and reasons to change**, not merely method count.

### 2.2. Anemic Domain Model: Entities Reduced to Data Bags

~~~typescript
// Anti-example: Entity does not protect its own state.
class Course {
  constructor(
    public id: string,
    public status: "DRAFT" | "PUBLISHED",
    public lessons: string[]
  ) {}
}

class CourseDomainService {
  publish(course: Course): void {
    if (course.lessons.length === 0) {
      throw new Error("EMPTY_COURSE");
    }
    course.status = "PUBLISHED";
  }
}

const course = new Course("course-1", "DRAFT", []);
course.status = "PUBLISHED"; // Check can be bypassed.
~~~

The service has a `publish` method, yet the Entity exposes all its state publicly. Other code can mutate state without going through the policy. An **Anemic Domain Model** leaves the model devoid of behavior right where invariants could be enforced.

A well-designed Entity **owns** its own state-transition rules:

~~~typescript
// domain/Course.ts — better approach
export class Course {
  #published = false;
  #lessons: string[] = [];

  constructor(readonly id: string) {
    if (!id.trim()) throw new Error("INVALID_COURSE_ID");
  }

  addLesson(lessonId: string): void {
    if (!lessonId.trim()) throw new Error("INVALID_LESSON_ID");
    if (this.#lessons.includes(lessonId)) {
      throw new Error("DUPLICATE_LESSON");
    }
    this.#lessons.push(lessonId);
  }

  publish(): void {
    if (this.#lessons.length === 0) {
      throw new Error("EMPTY_COURSE");
    }
    this.#published = true;
  }

  isPublished(): boolean {
    return this.#published;
  }
}
~~~

The rule “cannot publish an empty course” belongs to `Course`'s state, so `Course` enforces it itself. There is no need to create `CoursePublishingDomainService` just to put an `if` check before setting a field on `Course`.

## 3. Rules for Deciding Where Behavior Belongs

Ask **“Who owns the data and invariant that this behavior protects?”** before asking which Service class to create.

| Question | Matching signal | Preferred location |
| --- | --- | --- |
| Does the behavior only need one Entity's state and mutate that state? | Changing course status, adding a lesson, cancelling enrollment | **Entity method** |
| Is it a pure operation on a value producing a new valid value? | Adding money, computing overlap of two intervals | **Value Object** |
| Is it a domain decision combining multiple Entities/VOs without a single owner? | Checking enrollment eligibility from learner level and course prerequisites | **Domain Service/Policy** |
| Does it load repositories, execute multi-step application flow, authorize, commit transactions? | Finding Learner and Course and requesting registration | **Use Case** |
| Does it depend on protocols or technologies? | Parsing requests, running SQL, sending email via SDK | **Adapter** |

Three quick tests:

1. **Would an Entity's correctness break if this operation were bypassed?** If yes, favor placing the check inside the Entity or Aggregate Root.
2. **If a single Entity owned this behavior, would it be forced to understand another independent Entity or external system?** If yes, consider a Domain Service for the cross-cutting policy.
3. **Is this code making a business decision or merely orchestrating loading/saving data?** Domain decisions can belong in a Domain Service; application sequencing belongs in a Use Case.

Do not default to “whenever two Entity parameters appear, create a Domain Service.” Sometimes an Entity reasonably takes a Value Object or necessary data and validates its own invariant. A Domain Service should exist because there is a **meaningful independent policy**, not because of parameter count.

## 4. Running Example: Deciding Whether a Learner Is Eligible to Enroll

Suppose a learning platform has these rules:

- **Course** manages its open/closed registration status and prerequisite course list.
- **Learner** manages its suspended status and completed courses.
- A learner may enroll in a course only when: not suspended, the course is open, learner level meets the minimum requirement, and all prerequisite courses are completed.

The final rule combines **information from two objects with independent lifecycles**. It can be expressed with a clearly named Domain Service: `EnrollmentEligibilityPolicy`.

~~~mermaid
flowchart TD
    UC["EnrollLearner Use Case"] --> P["EnrollmentEligibilityPolicy<br/>Domain Service"]
    P --> L["Learner Entity<br/>suspension, level, completed courses"]
    P --> C["Course Entity<br/>open status, prerequisites"]
    UC --> R["EnrollmentRegistrar port"]
    SQL["Persistence Adapter"] --> R
~~~

In the diagram, the Use Case calls the policy to obtain a **business decision**, then uses a port to request registration. The Domain Service does not need to know whether courses are loaded from PostgreSQL or another API.

### 4.1. Entities Retain Behaviors Belonging to Them

~~~typescript
// domain/Models.ts
export type LearningLevel = "BASIC" | "INTERMEDIATE" | "ADVANCED";

const LEVEL_RANK: Readonly<Record<LearningLevel, number>> = {
  BASIC: 1,
  INTERMEDIATE: 2,
  ADVANCED: 3
};

export class Learner {
  #suspended = false;
  readonly #completedCourseIds: Set<string>;

  constructor(
    readonly id: string,
    readonly level: LearningLevel,
    completedCourseIds: readonly string[] = []
  ) {
    if (!id.trim()) throw new Error("INVALID_LEARNER_ID");
    this.#completedCourseIds = new Set(completedCourseIds);
  }

  suspend(): void {
    this.#suspended = true;
  }

  reactivate(): void {
    this.#suspended = false;
  }

  canParticipate(): boolean {
    return !this.#suspended;
  }

  meetsMinimumLevel(required: LearningLevel): boolean {
    return LEVEL_RANK[this.level] >= LEVEL_RANK[required];
  }

  hasCompleted(courseId: string): boolean {
    return this.#completedCourseIds.has(courseId);
  }

  recordCompletion(courseId: string): void {
    if (!courseId.trim()) throw new Error("INVALID_COURSE_ID");
    this.#completedCourseIds.add(courseId);
  }
}

export class Course {
  #enrollmentOpen = false;
  readonly #prerequisiteIds: readonly string[];

  constructor(
    readonly id: string,
    readonly minimumLevel: LearningLevel,
    prerequisiteIds: readonly string[] = []
  ) {
    if (!id.trim()) throw new Error("INVALID_COURSE_ID");

    const unique = new Set(prerequisiteIds);
    if (unique.size !== prerequisiteIds.length ||
        unique.has(id) ||
        prerequisiteIds.some(item => !item.trim())) {
      throw new Error("INVALID_PREREQUISITES");
    }
    this.#prerequisiteIds = Object.freeze([...prerequisiteIds]);
  }

  openEnrollment(): void {
    this.#enrollmentOpen = true;
  }

  closeEnrollment(): void {
    this.#enrollmentOpen = false;
  }

  isEnrollmentOpen(): boolean {
    return this.#enrollmentOpen;
  }

  prerequisiteIds(): readonly string[] {
    return this.#prerequisiteIds;
  }
}
~~~

**Behaviors placed in the right home:**

- `Learner` knows whether it is suspended or meets a level requirement.
- `Course` knows whether it is open for enrollment and guards prerequisites against duplicates.
- Services cannot arbitrarily mutate `course.enrollmentOpen = true` or `learner.suspended = false` because that would bypass Entity state control.
- The prerequisite collection is copied and frozen; callers cannot mutate the passed-in array to alter `Course`.

Rules in this example are simplified for lesson scope. In reality, “completed” may come from a separate learning-progress aggregate; in that case `Learner` need not hold the entire collection, and the policy can take an appropriate snapshot or domain facts.

### 4.2. Domain Service Holds the Cross-Concept Decision

~~~typescript
// domain/EnrollmentEligibilityPolicy.ts
import { Course, Learner } from "./Models";

export type EligibilityDecision =
  | Readonly<{ kind: "ALLOWED" }>
  | Readonly<{
      kind: "DENIED";
      reason:
        | "LEARNER_SUSPENDED"
        | "COURSE_CLOSED"
        | "LEVEL_TOO_LOW"
        | "PREREQUISITES_MISSING";
      missingCourseIds?: readonly string[];
    }>;

export class EnrollmentEligibilityPolicy {
  assess(learner: Learner, course: Course): EligibilityDecision {
    if (!learner.canParticipate()) {
      return { kind: "DENIED", reason: "LEARNER_SUSPENDED" };
    }

    if (!course.isEnrollmentOpen()) {
      return { kind: "DENIED", reason: "COURSE_CLOSED" };
    }

    if (!learner.meetsMinimumLevel(course.minimumLevel)) {
      return { kind: "DENIED", reason: "LEVEL_TOO_LOW" };
    }

    const missing = course.prerequisiteIds().filter(
      id => !learner.hasCompleted(id)
    );

    if (missing.length > 0) {
      return {
        kind: "DENIED",
        reason: "PREREQUISITES_MISSING",
        missingCourseIds: Object.freeze(missing)
      };
    }

    return { kind: "ALLOWED" };
  }
}
~~~

The policy has **one clear responsibility**: issuing an enrollment eligibility decision. It does not load `Learner` or `Course` from a database, choose HTTP status codes, insert an `Enrollment`, or send emails.

This Domain Service mainly calls existing Entity behaviors; combining them and establishing rejection reason priority is the policy spanning `Learner` and `Course`. If a future rule states “learners holding an approved equivalent certificate are exempt from prerequisites,” this policy can be extended cleanly without turning it into a storehouse for all learning-management operations.

**Note:** In systems with permissions or time-varying requirements, `ALLOWED` is the check result **on the state that was read**. It does not itself reserve capacity or prevent concurrent requests; storage mechanisms and transactions must enforce those invariants at write time.

## 5. Application Use Case Still Orchestrates Data and Side Effects

A common responsibility mistake is letting a Domain Service query the DB, insert the Enrollment, and send notifications. Those belong to the **Use Case and adapters through output ports**.

~~~typescript
// application/EnrollLearner.ts
import { Course, Learner } from "../domain/Models";
import {
  EnrollmentEligibilityPolicy
} from "../domain/EnrollmentEligibilityPolicy";

export interface LearnerReader {
  findById(id: string): Promise<Learner | null>;
}

export interface CourseReader {
  findById(id: string): Promise<Course | null>;
}

export interface EnrollmentRegistrar {
  register(
    learnerId: string,
    courseId: string
  ): Promise<"CREATED" | "ALREADY_EXISTS" | "COURSE_FULL">;
}

export type EnrollCommand = Readonly<{
  learnerId: string;
  courseId: string;
}>;

export type EnrollResult =
  | Readonly<{ status: "REGISTERED" }>
  | Readonly<{
      status: "REJECTED";
      reason:
        | "INVALID_INPUT"
        | "LEARNER_NOT_FOUND"
        | "COURSE_NOT_FOUND"
        | "ALREADY_EXISTS"
        | "COURSE_FULL"
        | "LEARNER_SUSPENDED"
        | "COURSE_CLOSED"
        | "LEVEL_TOO_LOW"
        | "PREREQUISITES_MISSING";
      missingCourseIds?: readonly string[];
    }>;

export class EnrollLearner {
  constructor(
    private readonly learners: LearnerReader,
    private readonly courses: CourseReader,
    private readonly registrations: EnrollmentRegistrar,
    private readonly policy: EnrollmentEligibilityPolicy
  ) {}

  async execute(command: EnrollCommand): Promise<EnrollResult> {
    if (!command.learnerId.trim() || !command.courseId.trim()) {
      return { status: "REJECTED", reason: "INVALID_INPUT" };
    }

    const learner = await this.learners.findById(command.learnerId);
    if (!learner) {
      return { status: "REJECTED", reason: "LEARNER_NOT_FOUND" };
    }

    const course = await this.courses.findById(command.courseId);
    if (!course) {
      return { status: "REJECTED", reason: "COURSE_NOT_FOUND" };
    }

    const decision = this.policy.assess(learner, course);
    if (decision.kind === "DENIED") {
      return {
        status: "REJECTED",
        reason: decision.reason,
        missingCourseIds: decision.missingCourseIds
      };
    }

    const write = await this.registrations.register(learner.id, course.id);
    if (write !== "CREATED") {
      return { status: "REJECTED", reason: write };
    }

    return { status: "REGISTERED" };
  }
}
~~~

This separation clearly expresses:

- **Use Case**: receives command, validates input, loads Entities, calls policy, and requests persistence.
- **Domain Service**: makes the business eligibility decision based on two Entities.
- **Entities**: protect their own state and intrinsic rules.
- **Output port**: `EnrollmentRegistrar` describes a persistence request with business outcomes, without exposing SQL or ORM.
- **Adapter**: performs lookups/writes in concrete technologies.
- **Composition root**: creates implementations and injects them into the Use Case.

If the Use Case moves to a CLI or message consumer, the policy needs no change. If PostgreSQL is replaced with another database, the policy and Entities need no changes merely because driver names changed.

### Dependency Direction and Call Flow

~~~mermaid
flowchart LR
    HTTP["HTTP Controller<br/>Outer adapter"] --> UC["EnrollLearner<br/>Use Case"]
    UC --> P["EnrollmentEligibilityPolicy<br/>Domain Service"]
    P --> E["Course / Learner<br/>Entities"]
    UC --> R["EnrollmentRegistrar<br/>Output port in application"]
    SQL["SQL Adapter"] --> R
    MAIN["Composition Root"] --> UC
    MAIN --> SQL
~~~

Arrows in this diagram represent **source code dependencies**. At runtime, the Use Case calls `EnrollmentRegistrar`, and the adapter executes SQL on the outside thanks to Dependency Inversion. **Domain imports neither application, SQL, frameworks, nor the composition root.**

## 6. A Domain Service Should Own One Clearly Named Domain Capability

If a Service has methods that do not share one business meaning, check whether independent policies are being lumped together.

For example, a class containing `assessEnrollmentEligibility()`, `calculatePromotion()`, `refundTuition()`, and `sendCertificate()` has at least four distinct reasons to change. It can be split by policy:

~~~text
domain/
  enrollment/
    EnrollmentEligibilityPolicy.ts
  tuition/
    TuitionDiscountPolicy.ts
  certification/
    CertificationEligibilityPolicy.ts
application/
  EnrollLearner.ts
  RequestRefund.ts
  IssueCertificate.ts
adapters/
  persistence/
  notification/
  payments/
~~~

This is an **illustration of naming and separation**, not a mandatory directory layout. If a policy is simple enough to belong on an Entity/VO, do not create a separate service just to fill out a folder tree.

A good Domain Service typically exhibits **high cohesion**: all behaviors and dependencies serve one domain capability. Changing tuition discount rules should not require modifying the enrollment eligibility policy.

### Few Dependencies and Only Essential Ones

The pure Domain Service in this example has no constructor because it only needs the passed-in Entities. If a policy genuinely needs a clock, exchange rate, or specialized calculation, it can use an **appropriate inner-owned abstraction**, though you should verify whether that requirement truly belongs to the domain or to application workflow.

Avoid turning constructors into long lists of repositories, email clients, queue publishers, ORM transactions, and logging SDKs. Such dependencies usually signal a service doing Use Case or adapter work.

## 7. Do Not Strip Behavior Out of Entities Just for “Reuse”

A common argument is: “Putting all logic into Domain Services makes it easier to reuse than Entity methods.” That approach can destroy encapsulation.

Example lacking protection:

~~~typescript
class Enrollment {
  constructor(
    public status: "ACTIVE" | "CANCELLED"
  ) {}
}

class EnrollmentRules {
  cancel(enrollment: Enrollment): void {
    if (enrollment.status === "CANCELLED") {
      throw new Error("ALREADY_CANCELLED");
    }
    enrollment.status = "CANCELLED";
  }
}

// Any caller can bypass the service:
const enrollment = new Enrollment("ACTIVE");
enrollment.status = "CANCELLED";
~~~

Replace with an Entity owning its lifecycle:

~~~typescript
// domain/Enrollment.ts
export class Enrollment {
  #status: "ACTIVE" | "CANCELLED" = "ACTIVE";

  cancel(): void {
    if (this.#status === "CANCELLED") {
      throw new Error("ALREADY_CANCELLED");
    }
    this.#status = "CANCELLED";
  }

  currentStatus(): "ACTIVE" | "CANCELLED" {
    return this.#status;
  }
}
~~~

The invariant “cannot cancel twice” is tied directly to `Enrollment`'s state. Multiple Use Cases can invoke the Entity directly without going through a generic service. That is **reuse at the proper owner**.

A similar example: `Money.add(other)` is an operation on the money Value Object—there is no need for `MoneyDomainService.add(a, b)` merely to forward the call. Behavior belonging to a value itself belongs on the VO when semantics fit.

## 8. When Is a Domain Service Genuinely Needed?

Situations suggesting a Domain Service:

| Situation | Why it may be justified |
| --- | --- |
| Evaluating enrollment eligibility using Learner and Course | No single Entity owns all facts/rules |
| Computing discounts from membership plans and course tuition | A policy combining multiple domain models/conditions |
| Seat allocation rules across independent candidates | Domain algorithm decoupled from a single Entity's lifecycle |
| Ranking score calculation using multiple domain metrics | A domain decision with clear formulas and strategies |

Situations **not yet needing a Domain Service**:

| Situation | Better home |
| --- | --- |
| Course transitions state once it has at least one lesson | `Course.publish()` |
| Cancelling an ACTIVE Enrollment | `Enrollment.cancel()` |
| Adding two Money amounts with the same currency | `Money.add()` |
| Finding Learner via repository, calling policy, and saving Enrollment | `EnrollLearner` Use Case |
| Mapping `COURSE_CLOSED` error to HTTP 409 | HTTP adapter/presenter |
| Calling an email SDK and retrying per technical config | Notification adapter/worker |

In complex cases, policy placement can vary across projects. Decide based on **invariants, ownership, testability, and reasons to change**, rather than making a rule that everything involving multiple classes must go into a Service.

## 9. Should a Domain Service Call Repositories?

This topic has variations across DDD and Clean Architecture styles.

Some models allow a Domain Service to depend on a **domain-owned repository abstraction** if a policy cannot compute without looking up domain information. However, that design makes testing and reasoning about policies harder, and easily tempts Domain Services into orchestration and I/O.

In this lesson, the simpler and more testable default is:

1. **Use Case** fetches required Entities/snapshots via ports.
2. **Domain Service** receives them as inputs and computes the decision.
3. **Use Case** requests persistence/side effects via ports.

Clear role separation:

~~~typescript
// Intended style: policy does not load data itself.
const learner = await learners.findById(command.learnerId);
const course = await courses.findById(command.courseId);

if (!learner || !course) {
  // Use Case decides the "not found" outcome.
} else {
  const decision = eligibilityPolicy.assess(learner, course);
  // Use Case uses decision to decide the next write step.
}
~~~

If a policy needs extensive data and loading becomes a performance issue, switch to an appropriate projection/snapshot or consider a query abstraction. **Unchanging rule:** Domain Services never depend directly on SQL clients, ORM models, HTTP requests, or infrastructure packages.

Do not treat “services must always be stateless” as a rigid law; domain services holding strategies or immutable domain configuration can still make sense. However, **entity lifecycle state** should never be hidden inside a singleton domain service mutated across multiple Use Cases.

## 10. Maintaining Correctness Across Multiple Aggregates and Concurrent Contention

The Domain Service in this example inspects `Learner` and `Course` at the moment they were loaded. That is a **policy decision over a snapshot**; it does not replace consistency mechanisms under concurrent updates.

For instance, two requests concurrently enroll in a course with one seat left:

1. Both see Course is open.
2. Both receive `ALLOWED` from the policy.
3. If the write adapter does not check capacity atomically, both enrollments could exceed the limit.

The Use Case must require a **port with explicit write semantics**, such as `register()` returning `COURSE_FULL` or `ALREADY_EXISTS`. The adapter implements unique constraints, transactions, locks, or optimistic concurrency as required.

The **policy** “do not enroll when full” can live in an Entity/domain policy; the **atomic enforcement mechanism** lives in the repository/adapter. In multi-aggregate systems, be careful with transactions, outbox/events, idempotency, and state changing between check and write.

SQL pseudocode clarifying the atomic requirement:

~~~sql
-- Illustrative example of a contention-control operation.
-- Exact syntax/transaction depends on schema and database.
BEGIN;

SELECT capacity, enrolled_count
FROM courses
WHERE id = :courseId
FOR UPDATE;

-- Check remaining seats and uniqueness within the same transaction.
-- Only if seats remain: INSERT enrollment and update counter.

COMMIT;
~~~

Simply calling `exists()` then `insert()` in two separate calls without proper constraints creates a race condition.

Never force a Domain Service to take `Prisma.TransactionClient` or know `SELECT ... FOR UPDATE`. If application must define transaction scope, it can use an inner port/Unit of Work while adapters handle concrete technical mechanisms.

## 11. Testing at the Right Layer of Responsibility

A hallmark of a well-designed Domain Service is being able to test policies **without spinning up servers, repositories, or databases**.

### 11.1. Testing Policy with Real Entities

~~~typescript
// tests/EnrollmentEligibilityPolicy.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import { Course, Learner } from "../domain/Models";
import { EnrollmentEligibilityPolicy } from "../domain/EnrollmentEligibilityPolicy";

const policy = new EnrollmentEligibilityPolicy();

test("eligible when learner meets prerequisites", () => {
  const learner = new Learner("learner-1", "ADVANCED", ["course-basic"]);
  const course = new Course("course-arch", "INTERMEDIATE", ["course-basic"]);
  course.openEnrollment();

  assert.deepEqual(policy.assess(learner, course), {
    kind: "ALLOWED"
  });
});

test("missing prerequisites returns the specific list", () => {
  const learner = new Learner("learner-1", "ADVANCED");
  const course = new Course(
    "course-arch",
    "INTERMEDIATE",
    ["course-basic", "course-design"]
  );
  course.openEnrollment();

  assert.deepEqual(policy.assess(learner, course), {
    kind: "DENIED",
    reason: "PREREQUISITES_MISSING",
    missingCourseIds: ["course-basic", "course-design"]
  });
});

test("suspended learner cannot enroll", () => {
  const learner = new Learner("learner-1", "ADVANCED");
  learner.suspend();

  const course = new Course("course-arch", "BASIC");
  course.openEnrollment();

  assert.deepEqual(policy.assess(learner, course), {
    kind: "DENIED",
    reason: "LEARNER_SUSPENDED"
  });
});
~~~

These tests focus on **business decisions**, mocking no queries because the policy performs no I/O. Cases can be expanded for closed courses, low levels, exemption rules, and rejection priority order.

### 11.2. Testing Entity Self-Protection of State

~~~typescript
test("Course does not publish without lessons", () => {
  // This example uses the illustrative Course version from section 2.2.
  const course = new Course("course-1");
  assert.throws(() => course.publish(), /EMPTY_COURSE/);

  course.addLesson("lesson-1");
  course.publish();
  assert.equal(course.isPublished(), true);
});
~~~

**Note on code examples:** this test uses `Course` from Section 2.2, whereas tests in Section 11.1 use `Course` from the enrollment model in Section 4. These are **two independent variants illustrating responsibilities**, not snippets intended to be pasted into a single file to run together.

### 11.3. Testing Use Cases with Fake Ports

~~~typescript
// tests/EnrollLearner.test.ts — tests dedicated to the application layer
import test from "node:test";
import assert from "node:assert/strict";
import { Course, Learner } from "../domain/Models";
import { EnrollmentEligibilityPolicy } from "../domain/EnrollmentEligibilityPolicy";
import { EnrollLearner } from "../application/EnrollLearner";

test("Use Case does not call write when policy denies", async () => {
  const learner = new Learner("learner-1", "BASIC");
  const course = new Course("course-arch", "ADVANCED");
  course.openEnrollment();

  let writeCount = 0;
  const useCase = new EnrollLearner(
    { findById: async () => learner },
    { findById: async () => course },
    {
      register: async () => {
        writeCount++;
        return "CREATED";
      }
    },
    new EnrollmentEligibilityPolicy()
  );

  const result = await useCase.execute({
    learnerId: learner.id,
    courseId: course.id
  });

  assert.deepEqual(result, {
    status: "REJECTED",
    reason: "LEVEL_TOO_LOW",
    missingCourseIds: undefined
  });
  assert.equal(writeCount, 0);
});
~~~

The Use Case test proves **orchestration stops before write I/O** when the policy rejects. It does not prove the `register()` adapter actually handles concurrent contention; that requires integration tests with a real database or equivalent test environment.

| Test level | What to protect |
| --- | --- |
| **Entity unit tests** | Intrinsic invariants, rejecting invalid state transitions |
| **Domain Service unit tests** | Cross-Entity/VO rules, decision branches, and boundary values |
| **Use Case unit tests** | Load/check/write ordering, result and error handling, skipping write on policy denial |
| **Adapter integration tests** | Mapping, transactions, uniqueness, concurrent write handling |
| **Architecture tests** | Import checks ensuring domain does not depend on application, adapters, ORM, or frameworks |

## 12. Technique for Refactoring a God Domain Service

Suppose existing code has a long `LearningService` that calls the ORM, runs checks, and mutates states. Instead of splitting classes by arbitrary line count, analyze responsibilities:

**Step 1 — List reasons to change.** For example: course publishing rules, enrollment eligibility, discount calculation, sending notifications, and formatting responses.

**Step 2 — Move intrinsic invariants back to Entities.** E.g., `Course.publish()` checks that the course has lessons; `Enrollment.cancel()` protects state transitions.

**Step 3 — Move value operations to VOs.** E.g., `Money.add()`, `Money.subtract()` guard currency units and amounts.

**Step 4 — Identify genuine cross-Entity policies.** E.g., `EnrollmentEligibilityPolicy.assess(learner, course)`. Name after the domain decision, not `CommonBusinessService`.

**Step 5 — Move orchestration to Use Cases.** Use Cases load objects via repository ports, invoke Entities/policies, persist through ports, and return application results.

**Step 6 — Push I/O into adapters.** HTTP, SQL, ORM, email SDKs, schedulers, and queues live outside; the composition root performs wiring.

**Step 7 — Protect results with tests.** Write tests for invariants, policies, and orchestration; add integration tests for transactions/race conditions.

Before refactoring:

~~~text
LearningService
  ├─ loads course from ORM
  ├─ checks published, lessons, learner
  ├─ calculates tuition/discount
  ├─ inserts enrollment
  ├─ sends email
  └─ returns JSON + HTTP status
~~~

After refactoring:

~~~mermaid
flowchart TB
    CTRL["HTTP Controller"] --> UC["EnrollLearner Use Case"]
    UC --> L["Learner Entity"]
    UC --> C["Course Entity"]
    UC --> POLICY["EnrollmentEligibilityPolicy"]
    POLICY --> L
    POLICY --> C
    UC --> PORT["EnrollmentRegistrar port"]
    SQL["SQL Adapter"] --> PORT
    UC --> NOTIF["Notification port"]
    EMAIL["Email Adapter"] --> NOTIF
~~~

The diagram shows conceptual dependency directions; domain decisions sit in Entities/policies, orchestration sits in Use Cases, and mechanisms sit in adapters. If asynchronous emails require an outbox/workflow, include them in the appropriate design rather than putting email APIs inside a Domain Service.

## 13. Design Smells Worth Reviewing

| Design smell | Impact | How to review |
| --- | --- | --- |
| A `DomainService` has many unrelated methods | Multiple reasons to change, hard to test | Split by domain capability/policy; return behaviors to Entities/VOs |
| Service directly mutates public `entity.status` or `entity.items` | Bypasses Entity invariants | Encapsulate state and expose named behaviors |
| Entities only have getters/setters; all checks live in services | Anemic model, scattered rules | Place invariants belonging to an Entity inside that Entity |
| Domain Service creates ORM clients or returns HTTP responses | Violates Dependency Rule and responsibilities | Move I/O to ports/adapters, protocol mapping to controllers |
| A service merely forwards `course.publish()` | Extra class with no policy of its own | Call Entity behavior directly from the Use Case |
| Service knows courses, payments, CSVs, and emails | God Service, coupling across contexts | Split policies, Use Cases, and adapters by goal |
| Domain Service takes many repositories mainly doing `find/save` | Likely doing application orchestration | Let Use Case load/save and pass Entities/snapshots to policies where appropriate |
| Same conditional check duplicated across Use Cases | Inconsistent rules | Move into shared Entity or domain policy |
| Every behavior taking two parameters is extracted into a service | Over-abstraction | Assess true ownership and invariants |
| Service holds global state instead of storing it in Entities | Hard to manage lifecycles, race conditions | Move state into appropriate aggregates or storage |

Do not apply this table as an absolute dogma. In some projects, a domain service with several methods still makes sense if they all serve a single cohesive domain algorithm. Read **meaning and reasons to change**, rather than merely counting dependencies.

## 14. Checklist When Designing a Domain Service

- [ ] Domain Service has a name expressing **a business decision or capability**.
- [ ] There is a clear reason why the behavior **does not belong to a single Entity/VO**.
- [ ] Entity-specific invariants are still protected by Entities/Aggregate Roots.
- [ ] Domain Service does not merely delegate straight to a single Entity method.
- [ ] Every method and dependency of the service serves the same responsibility.
- [ ] Service never returns HTTP responses, database rows, or SDK objects.
- [ ] Service never imports frameworks, ORMs, controllers, or the composition root.
- [ ] Code loading/saving data and orchestrating goal steps lives in an appropriate Use Case.
- [ ] Policy outcomes are expressed as domain-meaningful decisions/errors.
- [ ] Concurrency, transaction, and idempotency assumptions are specified at write boundaries.
- [ ] Unit tests cover Entities, domain policies, and Use Cases; integration tests cover critical adapters.

This checklist helps uncover issues; it is not mandatory for every policy to have its own class when a pure function or Entity method already expresses the meaning clearly.

## 15. Applied Scenarios

**A.** When renaming a course, rules require a non-empty title and forbid renaming already-published courses. Where should this go?

*Hint:* `Course.rename()` fits because the conditions tie to `Course`'s state and behavior. A `CourseTitle` Value Object can guard title value rules if needed.

**B.** A policy checks whether a learner may sit an exam based on learner status, attended sessions, and per-course requirements. Must everything be placed inside `Learner`?

*Hint:* If the decision coordinates multiple independent models and no single Entity owns all of it, an `ExamEligibilityPolicy` Domain Service can fit. Local checks remain in Entities/VOs.

**C.** A Domain Service has `createCourse()`, `enroll()`, `refund()`, and `sendCertificateEmail()`. Each method is only ten lines long. Should they stay together since the file is short?

*Answer:* Shortness does not determine cohesion. They have different goals and reasons to change; review Entity, policy, Use Case, and adapter placement for each behavior.

**D.** The Use Case already loaded `Learner` and `Course` from repositories. The Domain Service receives them and returns `ALLOWED` or `DENIED`. Should the service query repositories again?

*Answer:* No, if the provided data suffices for the decision. A pure policy is easy to test and avoids redundant I/O.

**E.** We only need to transition `Enrollment` status from ACTIVE to CANCELLED. Should we create `CancellationDomainService`?

*Hint:* If this is `Enrollment`'s own invariant and state transition, prefer `Enrollment.cancel()`. The Use Case handles finding and saving.

**F.** Two requests are both allowed by the policy to enroll even though the course has only one seat left. Was the Domain Service wrong?

*Answer:* The policy can be right on the snapshot it read yet fail to guarantee atomicity. You need write contracts and appropriate transactions/constraints to prevent concurrent updates. If capacity is a strict business rule, express it in the domain and re-check or enforce it at write time.

**G.** A Domain Service has a complex scoring algorithm spanning hundreds of lines, taking only VOs and returning a result. Is it a God Service because it is long?

*Answer:* Not necessarily. If every part serves one clear domain formula, dependencies are focused, and it is independently testable, length alone does not make it wrong. Helpers/strategies can improve readability without splitting into services lacking distinct responsibilities.

## 16. Key Takeaways

- **Entities** own state and rules changing their own state; **Value Objects** own operations and valid values.
- **Domain Services** house domain policies that have no single Entity/VO as their natural owner.
- **Application Use Cases** orchestrate user goals, fetch data, invoke policies, and request side effects through ports.
- **God Domain Services** mix multiple responsibilities and reasons to change; **Anemic Domain Models** expose raw data and push invariants out into services.
- The **Dependency Rule** requires domain code to remain independent of frameworks, HTTP, and databases; adapters implement inner ports and the composition root wires everything.
- **Policy evaluation time** does not automatically guarantee consistency under multiple requests; transactions, uniqueness, and concurrency mechanisms are required.
- **Testing** aligns with layers of responsibility: Entity invariants, policy decisions, Use Case orchestration, and adapter integration.

One question strong enough to guide most design decisions is: **“Does this rule belong to the state of one object, to the value of one concept, or is it genuinely a policy combining multiple independent concepts?”** Answering that avoids both giant services and behavior-stripped Entities.
