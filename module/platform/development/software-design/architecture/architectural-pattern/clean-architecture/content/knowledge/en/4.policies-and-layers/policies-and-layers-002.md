# Responsibilities and Stability of the Domain Layer

## 1. Why is the domain layer the part to protect?

A learning platform may start with a web interface, store data in PostgreSQL, and use an HTTP framework. Later, the engineering team may add a mobile app, swap frameworks, move part of the data to another service, or introduce an event queue. Those changes primarily concern **how the system operates technically**.

Meanwhile, rules such as "a course only accepts enrollments once published," "a certificate cannot be issued until all conditions are met," or "a learner cannot enroll in the same course twice" describe **what the product must guarantee**. They remain meaningful even if you remove the current UI, database, and framework.

In **Clean Architecture**, the code representing such concepts, behaviors, and rules is placed in the **domain layer**. The domain layer is closest to the core of the design: it must express policies in the language of the problem and must not depend on replaceable technical mechanisms.

This lesson belongs to the **Policies and Layers** chapter and focuses on two questions:

1. **Responsibilities:** What should the domain layer decide, and what should belong to application/use cases or adapters?
2. **Stability:** Why is the domain generally stable against technology changes, and when does the domain itself need to change?

After this lesson, learners will be able to classify a rule into the right layer, build independent entities and domain policies, design sensible dependency boundaries, and test policies without starting frameworks or databases.

## 2. Where does the domain layer sit in Clean Architecture?

Clean Architecture is often depicted with four concentric circles: **Entities**, **Use Cases**, **Interface Adapters**, and **Frameworks & Drivers**. In common interpretations, entities and domain policies belong to the **domain**; use cases belong to **application**; controllers, presenters, and repository implementations belong to adapters; database drivers and web frameworks sit in the outer ring.

~~~mermaid
flowchart LR
    F["Frameworks & Drivers<br/>HTTP, database driver, UI"] --> A["Interface Adapters<br/>Controller, presenter, persistence adapter"]
    A --> U["Use Cases / Application<br/>Application workflows, ports"]
    U --> D["Domain / Entities<br/>Concepts, invariants, policies"]
~~~

Arrows in the diagram express **source-code dependency direction** from outside to inside. The domain does not import controllers, ORMs, repository adapters, or use cases. Use cases may import domain types and rules; adapters may import both application contracts and domain types to perform translations.

The term "domain layer" frequently appears in layered architecture and Domain-Driven Design (DDD). Do not assume Clean Architecture mandates a single package literally named `domain` or requires adopting all tactical DDD patterns. What matters is role and dependency direction: **domain policies sit inside, integration details sit outside**.

### What is the domain responsible for?

The domain layer models:

- **Business concepts:** courses, enrollments, lessons, learning progress, certificates.
- **Valid states and lifecycles:** draft course → published → archived; pending enrollment → approved or rejected.
- **Invariants:** conditions that must hold for every valid object or business state.
- **Rules and decision logic:** whether enrollment is allowed right now, whether certificate eligibility is met, whether a state transition is permitted.
- **Domain-meaningful behaviors:** `publish()`, `closeEnrollment()`, `markCompleted()` rather than generic field-setter methods.
- **Domain-meaningful outcomes or errors:** `CourseNotPublished`, `EnrollmentDeadlinePassed`, `AlreadyCertified`.

Building blocks that can express these responsibilities include entities, value objects, domain services, and domain policies. They can be expressed as classes, pure functions, or immutable data types; **domain does not mean a collection of classes stuffed with getters and setters**.

### What should the domain NOT be responsible for?

The domain layer generally should not know:

- Whether a request comes from REST, GraphQL, CLI, or a queue; or what HTTP status code to return.
- Whether the database is PostgreSQL or MongoDB; what tables are named; or what annotations/decorators an ORM expects.
- Dependency initialization mechanisms, environment configuration, or framework module names.
- JSON response formatting, screen layout, or message localization.
- How to send emails, interact with message brokers, retry network calls, or emit technical logs.

A behavior that uses data from a database **can still be a domain policy**. The key is separating where the rule is decided from where I/O happens: the application loads required data through a port, the domain applies policy on the provided data, and the adapter performs the I/O.

## 3. Identifying entities, value objects, domain policies, and domain services

The domain layer is not just "database tables turned into classes." Common building blocks carry different responsibilities:

| Building block | Characteristics | Example in a learning platform |
| --- | --- | --- |
| **Entity** | Has identity, state, and its own behavior; protects the object's invariants. | `Course` has a course ID, publication state, and enrollment-opening rules. |
| **Value Object** | Identified primarily by value; ideally immutable and self-validating. | `CourseId`, `EnrollmentWindow`, `ProgressPercent`. |
| **Domain Policy** | Expresses a domain decision/rule, potentially using one or more facts. | `CertificationEligibilityPolicy` evaluates certificate eligibility. |
| **Domain Service** | Business behavior that does not naturally belong to a single entity or value object. | Computing credit transfer eligibility between two curricula, if the rule genuinely coordinates multiple concepts. |
| **Domain Event** *(when needed)* | Records that a business-meaningful event has occurred. | `CoursePublished` or `EnrollmentApproved`. |

Not every project needs every kind of building block. For example, a small rule can live in a method on `Course`; do not create a `CoursePolicyServiceManager` just to forward that method call.

### Invariants differ from format validation

Suppose an API receives `studentId` and `courseId`:

- "`courseId` must be a string matching the API format" is **input contract validation**, typically handled by the inbound adapter.
- "A course code must be valid to construct a `CourseId` object" can be a **value object invariant**.
- "Only published courses can accept enrollments" is a **business rule**, belonging to the domain.
- "Return HTTP 409 when enrollment is not allowed" is a **protocol presentation decision**, belonging to the controller/presenter.

A condition may be checked at multiple boundaries for different purposes: the controller validates input for fast feedback, while the domain must still protect invariants that cannot be bypassed when the system adds a CLI or background job.

## 4. Separating domain and application/use case responsibilities

Both areas sit on the inside, use business terminology, and tend to evolve as the product evolves. However, they answer two different kinds of questions:

- **Domain:** "Which rules must hold?"; "Is a state or transition valid?"
- **Application / Use Case:** "To fulfill this goal, which steps must run, in what order, and which ports must be called?"

For example, the **Enroll in course** use case may:

1. Validate input data at the application command level.
2. Ask a port to find the course.
3. Call the entity to determine whether the course allows enrollment at the given timestamp.
4. Ask a port to save the enrollment if it does not already exist.
5. Return `enrolled` or `already-enrolled` to the caller.

The rule "only published courses before the deadline accept enrollments" belongs to the domain. The sequence "find → check → save → return result" belongs to the use case. Executing the `INSERT` statement belongs to the persistence adapter.

| Question / task | Typical location | Rationale |
| --- | --- | --- |
| Can a closed course accept enrollments? | Domain | Technology-independent policy. |
| Find the course and run the policy before saving? | Application/use case | Orchestrates the user's goal. |
| Under what contract does the use case read a course? | Inner port, usually in application | The consumer defines the need; the adapter implements it. |
| Which SQL query finds the course? | Persistence adapter | Database-dependent detail. |
| Should an error return HTTP 404 or 409? | HTTP adapter/presenter | Protocol response representation policy. |
| Where does the current time come from? | Application via a `Clock` port or passed timestamp | Domain policy receives time data, avoiding coupling to a real clock. |
| Which adapter gets wired into the use case? | Composition root | Wires dependencies in the outer layer. |

**Subtle point:** A domain policy needing data from multiple entities does not have to access repositories itself. The use case can gather the facts and pass them into the policy. If a specialized domain model needs a domain-level port, that port must remain an inner contract and must never import infrastructure. Where a port lives is a design decision based on who actually consumes it.

## 5. Domain "stability" means stability along the axis of change

"A stable domain" does not mean the domain is immutable, has the fewest file edits, always runs faster, or is bug-free. Stability here means **rarely being forced to change due to reasons unrelated to business policy**.

Suppose the system undergoes four changes:

| Change | Expected parts to change | Does the domain need to change? |
| --- | --- | --- |
| Switch HTTP framework or route names | Inbound adapter, bootstrap | **Usually no**, if use case goals and contracts stay the same. |
| Migrate storage to another database | Outbound adapter, persistence mapping, composition root | **Usually no**, if behavioral guarantees promised by the port are preserved. |
| Add a mobile app calling the same business logic | New inbound adapter/presenter | **Usually no**, if no new rules arise. |
| Only courses that are published, before deadline, and owner-approved allow enrollment | Domain and possibly application/tests | **Yes**, because the actual policy changed. |

When policy changes, we **want** to edit the domain because it owns the business truth. Keeping the domain stable does not mean freezing rules by pushing them into controllers, config files, or SQL. Doing so merely hides business volatility elsewhere and makes the system harder to understand.

### Why should the core have fewer dependencies?

In software design, the more components depend on a given component, the wider the blast radius when it changes. Central policies are often reused across multiple use cases. Therefore, they need clean interfaces, focused responsibilities, and minimal coupling to fast-changing technologies.

~~~mermaid
flowchart TD
    Web["HTTP Adapter"] --> App["Use Case"]
    CLI["CLI Adapter"] --> App
    App --> Domain["Domain Policy"]
    Pg["PostgreSQL Adapter"] -.-> Port["Persistence Port"]
    App --> Port
~~~

The diagram above simply illustrates that the domain is used indirectly by multiple channels and use cases. When inspecting source code, keep the rule in mind: **outer components depend on inner ones**; the use case may require a port, and the adapter implements the port. The use-case–port edge represents using a contract, not a bidirectional dependency cycle.

### Stability does not mean zero dependencies

The domain may depend on:

- The programming language and appropriate standard libraries.
- Other data types, value objects, and domain policies in the same inner region.
- Pure, stable libraries, if the benefit is clear and they do not pull in frameworks or infrastructure.

What must be controlled is **the direction and nature of dependencies**. A domain class importing an ORM, a web framework, or an email-sending service is trading away the core's independence. Conversely, a use case importing `Course` or `EnrollmentPolicy` complies with the Dependency Rule.

## 6. End-to-end example: course enrollment policy

Consider the rules of a learning platform:

1. Only courses in the **PUBLISHED** state accept enrollments.
2. Enrollments are accepted up to and including the deadline; after the deadline, they are rejected.
3. A learner can have only one enrollment per course.
4. The API can return errors corresponding to the business reason.

Let us assign responsibilities before writing code:

- Domain decides the **published** and **before-deadline** conditions.
- Application orchestrates finding the course, obtaining the check timestamp, requesting persistence, and returning the result.
- Persistence adapter guarantees the **save-if-absent** operation per the contract, even when two requests arrive concurrently.
- HTTP adapter validates request shape and maps business errors to responses.
- Composition root wires real adapters into the use case.

### 6.1. Domain entity enforces its own rules

~~~typescript
// domain/course.ts
export type CourseState = "DRAFT" | "PUBLISHED" | "ARCHIVED";

export type EnrollmentRuleCode =
  | "COURSE_NOT_PUBLISHED"
  | "ENROLLMENT_DEADLINE_PASSED";

export class EnrollmentRuleViolation extends Error {
  constructor(public readonly code: EnrollmentRuleCode) {
    super(code);
    this.name = "EnrollmentRuleViolation";
  }
}

export class Course {
  constructor(
    public readonly id: string,
    public readonly state: CourseState,
    private readonly enrollmentDeadlineMs: number
  ) {
    if (!id.trim() || !Number.isFinite(enrollmentDeadlineMs)) {
      throw new Error("INVALID_COURSE");
    }
  }

  ensureEnrollmentAllowedAt(nowMs: number): void {
    if (!Number.isFinite(nowMs)) {
      throw new Error("INVALID_TIME");
    }

    if (this.state !== "PUBLISHED") {
      throw new EnrollmentRuleViolation("COURSE_NOT_PUBLISHED");
    }

    // Convention: enrollment is still allowed at the exact deadline timestamp.
    if (nowMs > this.enrollmentDeadlineMs) {
      throw new EnrollmentRuleViolation("ENROLLMENT_DEADLINE_PASSED");
    }
  }
}
~~~

The snippet uses only input data and language primitives; it does not import Express, Prisma, or PostgreSQL. Timestamps use **Unix timestamps in milliseconds** for consistent comparison; user timezone inputs or calendar rendering belong at the communication boundary.

The rule's meaning is clear in the name `ensureEnrollmentAllowedAt`. If policy later allows a one-day grace period, this is the right place to change. If the database changes, this method still has no reason to change.

**Why pass `nowMs` into the method?** Because the domain needs **a point in time to make a decision**, not knowledge of whether time came from the server clock, a user device, or an external service. This enables testing exact "before / at / after deadline" boundaries without depending on the real clock.

### 6.2. Use case coordinates rather than deciding for the domain

~~~typescript
// application/enroll-student.ts
import { Course } from "../domain/course";

export interface CourseCatalog {
  findById(courseId: string): Promise<Course | null>;
}

export interface EnrollmentStore {
  saveIfAbsent(
    studentId: string,
    courseId: string
  ): Promise<"created" | "exists">;
}

export interface Clock {
  nowMs(): number;
}

export type EnrollStudentInput = {
  studentId: string;
  courseId: string;
};

export type EnrollStudentResult = {
  status: "enrolled" | "already-enrolled";
};

export class EnrollStudent {
  constructor(
    private readonly courses: CourseCatalog,
    private readonly enrollments: EnrollmentStore,
    private readonly clock: Clock
  ) {}

  async execute(input: EnrollStudentInput): Promise<EnrollStudentResult> {
    if (!input.studentId.trim() || !input.courseId.trim()) {
      throw new Error("INVALID_ENROLLMENT_INPUT");
    }

    const course = await this.courses.findById(input.courseId);
    if (!course) {
      throw new Error("COURSE_NOT_FOUND");
    }

    course.ensureEnrollmentAllowedAt(this.clock.nowMs());

    const outcome = await this.enrollments.saveIfAbsent(
      input.studentId,
      course.id
    );

    return {
      status: outcome === "created" ? "enrolled" : "already-enrolled"
    };
  }
}
~~~

`EnrollStudent` imports `Course`, but does not import `PostgresCourseCatalog` or `PostgresEnrollmentStore`. It defines ports according to application needs:

- `CourseCatalog` reads the information needed for the decision.
- `EnrollmentStore` requests persisting an enrollment with an explicit outcome.
- `Clock` provides the check timestamp in a way that can be substituted during testing.

`EnrollmentStore.saveIfAbsent` is designed with the semantics "create an enrollment if not yet present." This contract is more meaningful than a vague API like `save(entity)` because it expresses the business outcome and the requirement to preserve uniqueness.

### 6.3. Adapter performs I/O without owning policy

~~~typescript
// adapters/persistence/postgres-enrollment-store.ts
import { EnrollmentStore } from "../../application/enroll-student";

type SqlDatabase = {
  query(
    sql: string,
    params: readonly unknown[]
  ): Promise<{ rowCount: number | null }>;
};

export class PostgresEnrollmentStore implements EnrollmentStore {
  constructor(private readonly database: SqlDatabase) {}

  async saveIfAbsent(
    studentId: string,
    courseId: string
  ): Promise<"created" | "exists"> {
    const result = await this.database.query(
      "INSERT INTO enrollments (student_id, course_id) " +
        "VALUES ($1, $2) " +
        "ON CONFLICT (student_id, course_id) DO NOTHING",
      [studentId, courseId]
    );

    return result.rowCount === 1 ? "created" : "exists";
  }
}
~~~

The example assumes the `enrollments` table has a unique constraint on `(student_id, course_id)`. The adapter **must** implement the atomicity of `saveIfAbsent`. Simply checking `exists` and then running `insert` in two separate queries can create duplicates under concurrent requests.

Enrollment uniqueness is a **business rule**; the unique constraint and `INSERT ... ON CONFLICT` are **technical mechanisms enforcing that rule** at the storage boundary. Having protective logic in the database does not mean all business logic should move into SQL. Conversely, writing a rule only in the domain without ensuring write-time consistency is insufficient for invariants spanning concurrent requests.

**Note on state contention:** The example separates "check whether the course allows enrollment" from "save the enrollment." If a course could be closed between those two steps, a production system must define at what point the invariant must hold and consider transactions, locking, conditional writes, or a broader atomic persistence contract. Transaction coordination can sit in an application port and be implemented in an adapter; the decision "closed means no new enrollments" still belongs to domain policy.

### 6.4. HTTP adapter and composition root belong to the outer ring

The HTTP controller receives the request body, validates types, and builds `EnrollStudentInput`. When the domain throws `EnrollmentRuleViolation`, the controller/presenter can map it:

| Inner outcome | Example HTTP representation |
| --- | --- |
| `status: "enrolled"` | `201 Created`, JSON with enrollment status. |
| `status: "already-enrolled"` | `200 OK` or protocol choice matching API conventions. |
| `COURSE_NOT_FOUND` | `404 Not Found`. |
| `COURSE_NOT_PUBLISHED` or `ENROLLMENT_DEADLINE_PASSED` | `409 Conflict` or the API's agreed error convention. |

The same business error can be displayed as a Vietnamese message on the web or logged as the outcome of a background job. The domain carries only **error meaning**, not HTTP statuses or UI copy.

The composition root is responsible for wiring:

~~~typescript
// bootstrap/composition-root.ts (sketch)
const database = createDatabaseConnection(settings);
const courses = new PostgresCourseCatalog(database);
const enrollments = new PostgresEnrollmentStore(database);
const clock = new SystemClock();

const enrollStudent = new EnrollStudent(courses, enrollments, clock);
const controller = new EnrollmentHttpController(enrollStudent);
~~~

Components such as `PostgresCourseCatalog`, `SystemClock`, and `EnrollmentHttpController` are adapters to be implemented separately. The snippet illustrates the wiring point, not a runnable standalone file. The outer composition root is allowed to know both implementations and contracts; the domain is not.

## 7. Dependency direction and execution direction are two different things

At runtime, a use case may call a storage port, and an adapter executes a query. From the execution sequence perspective, data "goes outward" to the database. Yet the Dependency Rule governs **who source code knows about and imports**, not the direction of runtime calls.

~~~mermaid
flowchart LR
    A["HTTP Controller"] -->|"calls"| U["EnrollStudent"]
    U -->|"uses"| D["Course (Domain)"]
    U -->|"calls interface"| P["EnrollmentStore (Port)"]
    I["PostgresEnrollmentStore"] -.->|"implements"| P
    I -->|"query"| DB[("PostgreSQL")]
~~~

The adapter depends on the port because the adapter must know the interface it implements. The use case only depends on a port placed on the inside. The domain does not depend on adapters or application persistence ports if the policy itself only needs data passed in.

A warning sign worth checking: `domain/course.ts` importing `PrismaClient`; `ensureEnrollmentAllowedAt` fetching the course record itself; or `Course` extending an ORM entity base class. In those cases, the implementation couples policy and storage together.

**Remediation direction:** separate persistence models from domain models, convert in the adapter, let the application orchestrate loading data, and let the domain decide on validly constructed objects.

## 8. What makes a domain "unstable"?

Not every system with a `domain/` directory has a stable core. Two distinct sources of change must be separated:

### 8.1. Volatility driven by business policy

For example, the product adds tiered tuition fees, requires pre-enrollment approval, or changes certificate eligibility rules. These are **the right reasons** for the domain to evolve.

When rules grow too large, conflict, or change frequently, the domain can be split into bounded contexts or small policy groups with clear responsibilities. The goal is not to make the domain "frozen," but to make each change have a **predictable blast radius**.

### 8.2. Volatility leaked from infrastructure

Examples:

- Renaming a database column forces changes to `Course` methods.
- Migrating from Express to NestJS forces input type changes in the domain.
- A new ORM version forces decorator edits on business entities.
- Changing mobile app response formatting forces adding display fields to the domain.

These edits indicate that the boundary between policy and technical details is leaking. Changing an adapter can still be substantial work, but it should not force the domain to change just to satisfy a framework's API signature.

### 8.3. "Stability" is not an excuse to create piles of abstractions

Not every class needs its own interface, DTO, mapper, and factory. If every small pure operation passes through multiple forwarding layers, the code becomes harder to read and change.

Boundaries should generally be introduced only when there is:

1. A clear difference in **responsibility** or **reason to change**.
2. An outward-facing dependency that needs to be inverted, such as a database, email, clock, or payment system.
3. A contract valuable for multiple consumers or for testing.

The goal is to limit change propagation, not to maximize directory depth.

## 9. Testing reveals whether the domain is truly independent

A pure domain can be tested without opening an HTTP port, connecting to a database, or booting a dependency injection container.

### 9.1. Testing rules inside an entity

~~~typescript
// tests/course.test.ts (Node assert, standalone example)
import { strict as assert } from "node:assert";
import { Course, EnrollmentRuleViolation } from "../domain/course";

const deadline = Date.parse("2026-12-31T23:59:59.000Z");
const published = new Course("course-42", "PUBLISHED", deadline);
const draft = new Course("course-42", "DRAFT", deadline);

// Before and at the exact deadline are both accepted.
assert.doesNotThrow(() => published.ensureEnrollmentAllowedAt(deadline - 1));
assert.doesNotThrow(() => published.ensureEnrollmentAllowedAt(deadline));

// Past the deadline is rejected with a domain error.
assert.throws(
  () => published.ensureEnrollmentAllowedAt(deadline + 1),
  (error: unknown) =>
    error instanceof EnrollmentRuleViolation &&
    error.code === "ENROLLMENT_DEADLINE_PASSED"
);

// A draft course is rejected even before the deadline.
assert.throws(
  () => draft.ensureEnrollmentAllowedAt(deadline - 1),
  (error: unknown) =>
    error instanceof EnrollmentRuleViolation &&
    error.code === "COURSE_NOT_PUBLISHED"
);
~~~

This test proves a useful property: the domain applies policy from supplied data and returns deterministic errors. There is no mock framework or database because the domain depends on none of them.

### 9.2. Testing a use case with fake ports

~~~typescript
// tests/enroll-student.test.ts (illustrative)
import { strict as assert } from "node:assert";
import { Course, EnrollmentRuleViolation } from "../domain/course";
import { EnrollStudent } from "../application/enroll-student";

let writes = 0;
const useCase = new EnrollStudent(
  {
    async findById() {
      return new Course("course-42", "DRAFT", 5000);
    }
  },
  {
    async saveIfAbsent() {
      writes += 1;
      return "created";
    }
  },
  { nowMs: () => 1000 }
);

await assert.rejects(
  useCase.execute({ studentId: "student-17", courseId: "course-42" }),
  (error: unknown) =>
    error instanceof EnrollmentRuleViolation &&
    error.code === "COURSE_NOT_PUBLISHED"
);

assert.equal(writes, 0); // Do not write when the domain rejects enrollment.
~~~

Use case tests can verify orchestration order and business errors without hitting infrastructure. However, **this test does not prove the adapter persists data correctly**: integration tests against a real database are still needed to verify unique constraints, atomicity, and concurrency handling.

### 9.3. Testing dependency direction

Import checkers or lint rules can enforce the following constraints:

~~~text
domain        -> domain or approved pure libraries
application   -> application, domain
adapters      -> application, domain, framework/driver
bootstrap     -> application, domain, adapters, framework/driver
~~~

With this organization, **application can define ports** and adapters implement them. There are no imports from `domain` into `application` or `adapters`, and no imports from `application` into implementations inside `adapters`. Exact rules can vary by project architecture, but the Dependency Rule should always be verified against the **actual dependency graph**, rather than relying on folder names.

## 10. Common mistakes when partitioning layers

| Sign | Why is it a problem? | How to fix |
| --- | --- | --- |
| `Course` contains a `saveToDatabase()` method | Entity depends on persistence and is hard to test in isolation. | Entity holds policy only; application requests persistence via a port. |
| Controller checks published state and enrollment deadline itself | Rules are easily duplicated across REST, CLI, and background jobs. | Move decisions into the domain; controller only translates inputs/errors. |
| Use case writes raw SQL because "it's business logic" | Mixes application workflow with storage details. | Define a port for the need, let the adapter execute the query. |
| Creating entities by extending an ORM base class | Domain is tied to the framework's lifecycle and API. | Use an independent domain model; map records in the adapter. |
| Using DTOs with only getters/setters while all rules sit in a generic `CourseService` | Domain model lacks behavior and rules are hard to locate. | Place invariants in appropriate entities, value objects, or domain policies. |
| Domain calls `Date.now()` in every time-sensitive method | Test results depend on execution time; boundary conditions are hard to reproduce. | Pass time into the domain; use case obtains time via a port if needed. |
| Changing enrollment rules by configuring the HTTP controller | Policy becomes inconsistent across channels. | Put policy parameters in domain models/policies, loaded via application orchestration. |
| Believing a unit test with a fake repository guarantees safety under concurrent requests | Check and write logic can race in the real database. | Add integration tests and consistency mechanisms in adapters/transactions. |
| Creating many interfaces with no realistic alternative implementation | Abstractions add unnecessary complexity. | Only abstract at boundaries with clear reasons to change or test. |

A handy rule of thumb: **the domain decides "is it allowed?"; the use case decides "in what workflow?"; the adapter decides "how to connect and represent using a given technology?"**

## 11. Guide to designing a domain stable enough for change

When implementing a new feature, you can follow this sequence:

1. **Write rules in business language.** For example: "draft courses do not accept enrollments" rather than "return status 409 if `published = false`."
2. **Identify the object responsible for protecting the rule.** Ask whether the rule belongs to an entity, a value object, or a policy coordinating multiple concepts.
3. **Clarify required inputs for the decision.** For example, `Course` needs its state and deadline, plus the current timestamp provided by the caller.
4. **Write the domain without I/O dependencies.** Do not use HTTP objects, ORM entities, or database drivers in domain signatures.
5. **Create a use case for the user's goal.** The use case prepares data, applies policies, and orchestrates ports.
6. **Define ports on the consumer side.** Ports should express guaranteed behavior, such as `saveIfAbsent`, rather than thinly wrapping a framework API.
7. **Write adapters and the composition root in the outer ring.** Adapters handle data mapping; the composition root wires appropriate implementations.
8. **Test by boundary.** Unit tests for domain policies; use case tests for orchestration; integration tests for adapter contracts and consistency; import checks to prevent inverted dependencies.

When a change request arrives, ask: "is this a change in **policy** or a change in **mechanism**?" The answer points directly to the area to modify and bounds impact on the rest of the system.

## 12. Practice scenarios

### Scenario A — Switching from REST to event processing

An application currently receives enrollment requests over HTTP, and later needs to support enrollment via a message queue. What should be added and what can remain unchanged?

**Hint:** Add an inbound adapter for messages; reuse `EnrollStudent` and domain policies if the behavior and contract are the same. Update the composition root's wiring. Do not move the "course is published" condition into the message handler.

### Scenario B — New rule: learners must complete an orientation module

Before enrolling in an advanced course, a learner must finish the orientation module. Should this condition be written inside the repository?

**Hint:** This is a business policy. The application can fetch progress data via a port and pass the facts to a domain policy for evaluation. The adapter only supplies data; it does not own the decision.

### Scenario C — Two concurrent enrollment requests

Two concurrent requests pass the domain check and both try to create an enrollment for the same learner and course. If the code only checks `exists` and then runs `insert`, what is the risk?

**Hint:** Both may see no record yet and insert together. An atomic persistence contract, unique constraint, or appropriate transaction is required. The uniqueness rule remains a business rule; infrastructure must uphold the consistency guarantee.

### Scenario D — Changing error display language

The application switches the message "Course not published" to English. Does `EnrollmentRuleViolation` need to be edited?

**Hint:** No, if the domain returns language-independent **business error codes**. The presenter/controller maps error codes to each channel's messages and protocol.

### Scenario E — Domain changes frequently due to product experiments

A product is experimenting with enrollment rules every week. Should all rules be pushed into the controller so the domain changes less often?

**Hint:** No. It is completely reasonable for the domain to change when policies change. Break policies into small units by reason to change, write behavioral tests, and keep clean boundaries so changes stay safe.

## 13. Key takeaways

The domain layer is responsible for representing **business concepts, invariants, and decisions**. It is not a mirror of the database schema and not a dumping ground for every step of an HTTP request. Application/use cases orchestrate user goals; adapters and frameworks handle interactions with the outside world; the composition root wires dependencies.

**Domain stability is the ability to keep policies independent of technical changes**, not a promise that policies never change. When business rules change, the domain should change clearly; when UI, databases, or frameworks change, the Dependency Rule and well-placed boundaries limit unnecessary edits to the core.
