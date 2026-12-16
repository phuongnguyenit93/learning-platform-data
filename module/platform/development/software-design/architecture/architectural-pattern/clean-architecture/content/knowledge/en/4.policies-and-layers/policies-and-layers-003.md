# Responsibilities of the Application Layer: Orchestrating and Fulfilling User Goals

In Clean Architecture, the **application layer** is where **Use Cases** turn a user's goal into a concrete processing workflow. This layer coordinates domain objects, controls operation order, decides when to call external systems through **ports/boundaries**, and returns outcomes meaningful to the application.

This lesson belongs to the **Policies and Layers** chapter of the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE` module. The overall learning objective is to separate business policies from UI, databases, and frameworks via the **Dependency Rule**, while designing entities, use cases, boundaries, adapters, composition roots, and dependency tests so the system stays easy to evolve.

**Key takeaway:** The application layer is responsible for **fulfilling a goal**; the domain layer is responsible for **enforcing core business rules**; adapters and frameworks are responsible for **communication and execution mechanisms**.

## 1. Where does Application sit in Clean Architecture?

A simplified diagram:

~~~mermaid
flowchart TB
    F["Frameworks & Drivers<br/>HTTP, database, UI, queue"]
    A["Interface Adapters<br/>Controller, presenter, gateway"]
    U["Application / Use Cases<br/>Goal orchestration, input/output ports"]
    E["Entities / Domain<br/>Invariants and business policies"]
    F -->|"source dependency inward"| A
    A -->|"source dependency inward"| U
    U -->|"source dependency inward"| E
~~~

In standard Clean Architecture presentations, the application layer corresponds to **Use Cases**: a policy ring closer to the core than controllers and databases, yet closer to user tasks than Entities. Project folders may be named `application`, `usecases`, or `services`; **architectural position is defined by responsibility and dependency direction**, not folder names.

| Component | Primary question | Example on a learning platform |
| --- | --- | --- |
| **Domain/Entity** | "Which conditions must always hold?" | Closed courses cannot accept enrollments; suspended learners are ineligible |
| **Application/Use Case** | "To complete an enrollment request, which steps must run?" | Identify learner, find course, check rules, persist enrollment, return result |
| **Input adapter** | "How are HTTP/CLI/message requests translated into an application command?" | Convert JSON to `EnrollInput`; translate errors to HTTP status codes |
| **Output adapter** | "How do we talk to storage or external services?" | Query PostgreSQL; map rows to Entities; enforce uniqueness |
| **Composition root** | "Where are real implementations wired into the Use Case?" | Instantiate SQL adapters, clock, and `EnrollLearner` at startup |

Application is not another name for the entire "backend." Much of an API server belongs to frameworks and adapters, whereas application policies reside only in the Use Cases and the contracts they own.

## 2. What does "orchestration" mean?

**Orchestration** is organizing steps and dependencies to accomplish a goal, including handling unsuccessful outcomes.

For example, for the goal **"Enroll a learner in a course"**, a Use Case may:

1. Receive learner ID and course ID as plain input.
2. Check that the input has sufficient structure to run the workflow.
3. Ask a port to find the learner; report not found if missing.
4. Ask a port to find the course; report not found if missing.
5. Call Entity behaviors to check enrollment eligibility.
6. Create an enrollment record at a specific timestamp.
7. Ask a port to persist the enrollment in a duplicate-safe way.
8. Return an application-level result decoupled from HTTP or SQL.

~~~mermaid
flowchart TD
    I["EnrollInput<br/>learnerId, courseId"] --> V{"Valid input?"}
    V -- "No" --> E1["INVALID_INPUT"]
    V -- "Yes" --> L["Find learner"]
    L --> X{"Learner exists?"}
    X -- "No" --> E2["LEARNER_NOT_FOUND"]
    X -- "Yes" --> C["Find course"]
    C --> Y{"Course exists?"}
    Y -- "No" --> E3["COURSE_NOT_FOUND"]
    Y -- "Yes" --> P["Entity checks rules"]
    P --> Z{"Eligible?"}
    Z -- "No" --> E4["Domain rule error"]
    Z -- "Yes" --> S["Enroll via output port"]
    S --> D{"Already exists?"}
    D -- "Yes" --> E5["ALREADY_ENROLLED"]
    D -- "No" --> O["EnrollOutput"]
~~~

The diagram shows **runtime control flow**, not source-code dependency arrows. A Use Case may call "outward" through an interface; its source code still depends only on inner contracts.

### What the application decides

- **Sequence**: which step runs first, which condition blocks subsequent steps.
- **Goal**: an enrollment command must reach a success state or a meaningful error outcome.
- **Coordination**: which Entities to load, which ports to call, which results to combine.
- **Operation boundaries**: when a durable write, atomicity, or controlled retry mechanism is needed.
- **Contracts**: application inputs, outputs, and errors that adapters can translate.

### What the application should NOT decide

- Specific SQL statements, how connections are opened, database vendor, or ORM.
- URLs, HTTP status codes, headers, cookies, or UI component names.
- JSON serialization, screen layout, or localized display messages.
- Details of HTTP frameworks, message brokers, SMTP clients, or payment SDKs.

**Key distinction:** Application may decide "an enrollment needs to be saved," but must rely on an output port for an adapter to perform the save. Application may also decide "the operation must complete as a consistent unit," without knowing `BEGIN`/`COMMIT` syntax or an ORM's transaction type.

## 3. Dividing domain policies and application policies

Both groups contain **policies**; do not default every `if` statement to Use Cases, nor cram every workflow into Entities.

| Decision | Appropriate place | Why |
| --- | --- | --- |
| A closed course cannot accept more enrollments | **Course Entity / domain policy** | Rule about valid state of a course |
| A suspended learner is ineligible to participate | **Learner Entity / domain policy** | Rule tied to the learner concept |
| Enrolling requires looking up the learner then the course | **Use Case** | Sequencing of the enrollment goal |
| On success, return learner ID and course ID | **Use Case / output contract** | Output contract of the application task |
| `ALREADY_ENROLLED` is mapped to HTTP 409 | **HTTP adapter / presenter** | HTTP protocol convention |
| Enrollment is saved via `INSERT ... ON CONFLICT` | **Persistence adapter** | Mechanism ensuring database consistency |
| Reading enrollment timestamp from the system clock | **Clock adapter via port** | Time source is an external mechanism; Use Case decides when to use it |

When a rule is hard to classify, ask about its **reason to change**: if changing the user interaction sequence leaves the rule unchanged, it likely belongs in domain; if changing the task workflow leaves the Entity valid, it likely belongs in application.

### Do not turn Use Cases into dumping grounds for domain logic

Poor example:

~~~typescript
// Poor: each Use Case ends up re-expressing the closed-course rule.
if (course.status !== "OPEN") {
  throw new Error("COURSE_CLOSED");
}
~~~

If this rule is a course invariant used across channels, put `course.assertEnrollmentOpen()` on the Entity. The Use Case invokes that behavior at the appropriate point in the workflow.

## 4. Designing an enrollment Use Case

The example below uses TypeScript to illustrate the architecture. Classes are separated by role; TypeScript can be replaced with Java, C#, Kotlin, or another language while keeping the same principles.

### 4.1. Domain holds only domain data and domain rules

~~~typescript
// domain/Enrollment.ts
export type DomainViolationCode = "COURSE_CLOSED" | "LEARNER_SUSPENDED";

export class DomainViolation extends Error {
  constructor(readonly code: DomainViolationCode) {
    super(code);
    this.name = "DomainViolation";
  }
}

export class Course {
  constructor(
    readonly id: string,
    private readonly enrollmentOpen: boolean
  ) {}

  assertEnrollmentOpen(): void {
    if (!this.enrollmentOpen) {
      throw new DomainViolation("COURSE_CLOSED");
    }
  }
}

export class Learner {
  constructor(
    readonly id: string,
    private readonly active: boolean
  ) {}

  assertCanEnroll(): void {
    if (!this.active) {
      throw new DomainViolation("LEARNER_SUSPENDED");
    }
  }
}

export class Enrollment {
  private constructor(
    readonly learnerId: string,
    readonly courseId: string,
    readonly enrolledAt: Date
  ) {}

  static create(learnerId: string, courseId: string, now: Date): Enrollment {
    if (!learnerId.trim() || !courseId.trim()) {
      throw new Error("INVALID_ENROLLMENT_ID");
    }
    return new Enrollment(learnerId, courseId, new Date(now.getTime()));
  }
}
~~~

Entities have no dependencies on Use Cases, HTTP, ORMs, or databases. `Course` knows when enrollment is open; `Learner` knows when a learner is eligible; `Enrollment` holds the enrollment record data.

The example intentionally simplifies policies to focus on orchestration. Real systems may need conditions on schedules, permissions, prerequisites, and capacity caps; those conditions must still be placed according to their proper scope of responsibility.

### 4.2. Application owns inputs, outputs, errors, and output ports

~~~typescript
// application/EnrollLearner.ts
import { Course, Enrollment, Learner } from "../domain/Enrollment";

export interface LearnerReader {
  findById(learnerId: string): Promise<Learner | null>;
}

export interface CourseReader {
  findById(courseId: string): Promise<Course | null>;
}

export interface EnrollmentWriter {
  // Must be implemented so concurrent runs do not create duplicate enrollments.
  createIfAbsent(enrollment: Enrollment): Promise<"CREATED" | "EXISTS">;
}

export interface Clock {
  now(): Date;
}

export type EnrollInput = {
  learnerId: string;
  courseId: string;
};

export type EnrollOutput = {
  learnerId: string;
  courseId: string;
  enrolledAt: string;
};

export type EnrollmentUseCaseErrorCode =
  | "INVALID_INPUT"
  | "LEARNER_NOT_FOUND"
  | "COURSE_NOT_FOUND"
  | "ALREADY_ENROLLED";

export class EnrollmentUseCaseError extends Error {
  constructor(readonly code: EnrollmentUseCaseErrorCode) {
    super(code);
    this.name = "EnrollmentUseCaseError";
  }
}

export class EnrollLearner {
  constructor(
    private readonly learners: LearnerReader,
    private readonly courses: CourseReader,
    private readonly enrollments: EnrollmentWriter,
    private readonly clock: Clock
  ) {}

  async execute(input: EnrollInput): Promise<EnrollOutput> {
    if (!input.learnerId.trim() || !input.courseId.trim()) {
      throw new EnrollmentUseCaseError("INVALID_INPUT");
    }

    const learner = await this.learners.findById(input.learnerId);
    if (!learner) {
      throw new EnrollmentUseCaseError("LEARNER_NOT_FOUND");
    }

    const course = await this.courses.findById(input.courseId);
    if (!course) {
      throw new EnrollmentUseCaseError("COURSE_NOT_FOUND");
    }

    learner.assertCanEnroll();
    course.assertEnrollmentOpen();

    const enrollment = Enrollment.create(
      learner.id,
      course.id,
      this.clock.now()
    );

    const result = await this.enrollments.createIfAbsent(enrollment);
    if (result === "EXISTS") {
      throw new EnrollmentUseCaseError("ALREADY_ENROLLED");
    }

    return {
      learnerId: enrollment.learnerId,
      courseId: enrollment.courseId,
      enrolledAt: enrollment.enrolledAt.toISOString()
    };
  }
}
~~~

Here the Use Case orchestrates a clear execution path:

- **Input port** can be the `execute(input)` method of the Use Case class; when further decoupling is needed, an `EnrollLearnerInputBoundary` interface can be defined.
- **Output ports** are `LearnerReader`, `CourseReader`, `EnrollmentWriter`, and `Clock`, describing the capabilities needed from the outside.
- **Output DTO** `EnrollOutput` contains no Response objects or database rows.
- **Errors** carry stable application codes; adapters decide how to map them to HTTP, CLI, or messages.
- **Dependency Injection** via the constructor allows plugging in real adapters or test fakes.

**Why is `Clock` a port?** Calling `new Date()` directly inside a Use Case can be acceptable in a small app, but abstracting the time source enables deterministic testing and intentional substitution, especially for deadline-based rules.

## 5. Use Case "knows what needs to be done," adapter "knows how to do it"

The application code above declares `EnrollmentWriter.createIfAbsent()`. A PostgreSQL adapter can implement it using a unique constraint on `(learner_id, course_id)` combined with an atomic insert.

~~~typescript
// adapters/persistence/PostgresEnrollmentWriter.ts
import { Enrollment } from "../../domain/Enrollment";
import { EnrollmentWriter } from "../../application/EnrollLearner";

type QueryResult = { rowCount: number };

export interface SqlClient {
  query(
    sql: string,
    values: readonly unknown[]
  ): Promise<QueryResult>;
}

export class PostgresEnrollmentWriter implements EnrollmentWriter {
  constructor(private readonly db: SqlClient) {}

  async createIfAbsent(
    enrollment: Enrollment
  ): Promise<"CREATED" | "EXISTS"> {
    const result = await this.db.query(
      "INSERT INTO enrollments (learner_id, course_id, enrolled_at) " +
      "VALUES ($1, $2, $3) " +
      "ON CONFLICT (learner_id, course_id) DO NOTHING",
      [enrollment.learnerId, enrollment.courseId, enrollment.enrolledAt]
    );

    return result.rowCount === 1 ? "CREATED" : "EXISTS";
  }
}
~~~

**Important assumption of the example:** the `enrollments` table must have an appropriate unique constraint/index on `(learner_id, course_id)`; this adapter uses PostgreSQL syntax and an illustrative client type, not the full connection setup of a runnable app. The Use Case does not need to know the constraint, SQL query, or driver error codes.

Distinguish *application intent* from *technical mechanism*:

- Application requires **never creating two enrollments for the same learner and course** via the `createIfAbsent` contract.
- The persistence adapter guarantees that contract via a unique constraint and atomic write statement.
- When changing storage, the new adapter must preserve **the semantics of the port**, not merely implement the same method name.

If written as separate `exists()` then `insert()` calls, two concurrent requests could both see "not present" and create duplicates. Hence the contract in the example requires an atomic write guarantee.

## 6. Input boundary: receive intent, prevent HTTP leakage

The Use Case receives only `EnrollInput`. The HTTP controller translates the body into input and maps errors to responses.

~~~typescript
// adapters/http/EnrollController.ts
import {
  EnrollLearner,
  EnrollmentUseCaseError
} from "../../application/EnrollLearner";
import { DomainViolation } from "../../domain/Enrollment";

type HttpResponse = { status: number; body: unknown };

export class EnrollController {
  constructor(private readonly enrollLearner: EnrollLearner) {}

  async handle(body: unknown, authenticatedLearnerId: string): Promise<HttpResponse> {
    if (!body || typeof body !== "object") {
      return { status: 400, body: { code: "INVALID_BODY" } };
    }

    const data = body as Record<string, unknown>;
    if (typeof data.courseId !== "string") {
      return { status: 400, body: { code: "INVALID_BODY" } };
    }

    try {
      const output = await this.enrollLearner.execute({
        learnerId: authenticatedLearnerId,
        courseId: data.courseId
      });
      return { status: 201, body: output };
    } catch (error) {
      if (error instanceof EnrollmentUseCaseError ||
          error instanceof DomainViolation) {
        const code = error.code;
        const status =
          code === "LEARNER_NOT_FOUND" || code === "COURSE_NOT_FOUND" ? 404 :
          code === "INVALID_INPUT" ? 400 : 409;
        return { status, body: { code } };
      }

      // Unexpected errors should be logged at the outer boundary; do not leak details.
      return { status: 500, body: { code: "INTERNAL_ERROR" } };
    }
  }
}
~~~

**Note on identity:** The controller in the example receives `authenticatedLearnerId` from authentication already performed in an adapter/middleware, rather than trusting an arbitrary `learnerId` sent in the request body. If the task allows an administrator to enroll on another learner's behalf, the Use Case needs a corresponding input and authorization rule. Verifying tokens/cookies belongs on the outside; **deciding whether an action is permitted** must be expressed via appropriate application/domain policy.

Application error codes contain no HTTP status codes. Thus the same Use Case can be invoked by a CLI, message consumer, or REST API, with each adapter presenting results in its own way.

## 7. Composition root wires the execution components

The Use Case does not instantiate PostgreSQL clients, HTTP routers, or the system clock. Implementations are supplied from the **composition root** on the outside:

~~~typescript
// main/bootstrap.ts — pseudocode illustrating wiring
const connection = createPostgresConnection(config.databaseUrl);

const learners = new PostgresLearnerReader(connection);
const courses = new PostgresCourseReader(connection);
const enrollments = new PostgresEnrollmentWriter(connection);
const clock = { now: () => new Date() };

const useCase = new EnrollLearner(
  learners,
  courses,
  enrollments,
  clock
);

const controller = new EnrollController(useCase);
registerPostEnrollmentRoute(httpServer, controller);
~~~

Functions and adapters not defined in the snippet are **placeholders for real implementations**. The composition root is responsible for creating connections, instantiating adapters, binding ports to implementations, and registering entry points.

Dependency direction rule to preserve:

~~~mermaid
flowchart LR
    HTTP["HTTP Adapter"] --> UC["EnrollLearner<br/>Application"]
    SQL["PostgreSQL Adapter"] --> PORT["EnrollmentWriter<br/>Port in application"]
    UC --> PORT
    UC --> DOMAIN["Domain Entities"]
    SQL --> DOMAIN
    ROOT["Composition Root"] --> HTTP
    ROOT --> SQL
    ROOT --> UC
~~~

Arrows represent **source-code dependencies**; at runtime, `EnrollLearner` invokes port methods and the concrete implementation runs in the adapter. The Use Case **never imports back** into `PostgresEnrollmentWriter`, `EnrollController`, or `bootstrap`.

## 8. Transactions, consistency, and multi-step orchestration

Application does not handle only simple "read → check → write" flows. For operations involving multiple state changes, it must also define the **business boundary of a single execution**.

Extended example: a successful enrollment must **persist an Enrollment and an event to trigger a notification**. If saving the Enrollment succeeds while writing the event fails, the two parts become inconsistent. The Use Case should not import an ORM transaction object to solve that.

There are at least two ways to structure this according to task semantics:

1. **Atomic operation-level port:** `EnrollmentRegistration.register(enrollment, event)`; the implementation persists both the Enrollment and an outbox event in a single transaction. The Use Case states the intent; the adapter guarantees atomicity.
2. **Neutral Unit of Work / transaction boundary:** application defines an interface to execute a unit of work atomically; the adapter supplies the real transaction. Design it carefully so ORM connection or transaction types never leak into application.

When sending emails to external systems, a database transaction cannot automatically roll back an already-sent email. The **outbox pattern**, asynchronous events, and retry/idempotency mechanisms can be used where appropriate. Application expresses when an event must be emitted; adapters/infrastructure handle durable storage and delivery.

### Orchestration does not mean "doing everything yourself"

A Use Case can coordinate multiple ports:

~~~text
SubmitOrder Use Case
  ├─ Load cart (port)
  ├─ Domain: compute total and validate rules
  ├─ Check promotion eligibility (port)
  ├─ Reserve inventory (port)
  ├─ Persist order + outbox event (port)
  └─ Return SubmitOrderResult
~~~

If inventory or payment lives in remote systems, the workflow may require sagas, compensation, and per-step failure handling. Those mechanisms must be designed for real system characteristics rather than assuming "wrapping in a transaction" suffices. The invariant principle is that **the Use Case owns intent and coordination**, while ports/adapters implement the technical capabilities.

## 9. Validation, authorization, and errors in application

A practical separation prevents logic from leaking into controllers:

| Type of check / decision | Appropriate place | Example |
| --- | --- | --- |
| Incoming payload shape | Input adapter | JSON body is an object, `courseId` is a string |
| Minimum preconditions of the Use Case | Application | Both learner ID and course ID are present before querying |
| Domain invariants | Entity / domain service | Suspended learners cannot enroll |
| Permission to execute application goal | Application / domain via policy/port | Only the eligible learner or authorized staff may enroll |
| Token/session verification | Adapter / framework | Read Bearer token, verify signature |
| Protocol error mapping | Output adapter / presenter | `COURSE_NOT_FOUND` → HTTP 404 |

**Authorization should not exist solely as a UI check.** A Use Case serving multiple entry points must still enforce goal-meaningful permission checks; an independent policy or port can be injected when needed. At the same time, storage ports or database access may still require their own safeguards.

Distinguish **expected business/task errors** (ineligible, not found, duplicate) from **infrastructure errors** (database unreachable, timeout, external service unresponsive). A Use Case must not swallow all exceptions and return "success"; adapters must translate technical errors appropriately while logging and alerting without exposing sensitive details.

## 10. Testing orchestration independently of frameworks and databases

When application receives ports via its constructor, the workflow itself can be tested without starting an HTTP server or connecting to PostgreSQL.

### 10.1. Testing orchestration order and outcome

~~~typescript
// tests/EnrollLearner.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import { Course, Enrollment, Learner } from "../domain/Enrollment";
import { EnrollLearner } from "../application/EnrollLearner";

test("enrolls validly in the right order and returns result", async () => {
  const calls: string[] = [];
  let persisted: Enrollment | null = null;

  const useCase = new EnrollLearner(
    {
      findById: async (id) => {
        calls.push("load-learner");
        return new Learner(id, true);
      }
    },
    {
      findById: async (id) => {
        calls.push("load-course");
        return new Course(id, true);
      }
    },
    {
      createIfAbsent: async (enrollment) => {
        calls.push("save-enrollment");
        persisted = enrollment;
        return "CREATED";
      }
    },
    { now: () => new Date("2026-01-01T00:00:00.000Z") }
  );

  const output = await useCase.execute({
    learnerId: "learner-1",
    courseId: "course-1"
  });

  assert.deepEqual(calls, [
    "load-learner",
    "load-course",
    "save-enrollment"
  ]);
  assert.equal(output.enrolledAt, "2026-01-01T00:00:00.000Z");
  assert.equal(persisted !== null, true);
});
~~~

This is an **application unit test**: verifying the happy path, port call sequence, and returned DTO. The fake `Clock` makes time completely deterministic.

### 10.2. Testing workflow stops on policy violation

~~~typescript
test("does not write data when course is closed", async () => {
  let writeCalls = 0;
  const useCase = new EnrollLearner(
    { findById: async (id) => new Learner(id, true) },
    { findById: async (id) => new Course(id, false) },
    {
      createIfAbsent: async () => {
        writeCalls++;
        return "CREATED";
      }
    },
    { now: () => new Date("2026-01-01T00:00:00.000Z") }
  );

  await assert.rejects(
    useCase.execute({
      learnerId: "learner-1",
      courseId: "course-1"
    }),
    /COURSE_CLOSED/
  );
  assert.equal(writeCalls, 0);
});
~~~

Other cases to cover: learner not found, course not found, learner suspended, empty input, port returning `EXISTS`, and unexpected persistence errors.

### 10.3. What unit tests cannot prove

Unit tests with fake ports do not prove the real implementation of `createIfAbsent()` is atomic. **Integration tests** are needed to verify unique constraints, transactions, and behavior under concurrent requests. HTTP adapter tests are also needed to ensure application errors map accurately.

| Testing level | Target | Real infrastructure |
| --- | --- | --- |
| **Domain unit test** | Invariants of Course, Learner, Enrollment | None |
| **Application unit test** | Orchestration order, error branches, ports called/not called, output | None, uses fakes |
| **Adapter integration test** | Mapping, queries, unique constraints, timeouts, transactions | Usually a test database/service |
| **End-to-end test** | Wiring and full path from entry point to outcome | Yes, for selected critical scenarios |

A good boundary indicator: **running Use Case unit tests does not require booting an HTTP server or initializing an ORM**. This helps validate the architecture, while static import/dependency checks should still be run separately.

## 11. Common design smells

| Symptom | Problem | Fix |
| --- | --- | --- |
| Controller queries the database, checks business rules, and returns a response | Mixes transport, policy, and persistence | Move workflow to Use Case, domain rules to Entity, SQL to gateway |
| Use Case receives `Express.Request` or returns `Response` | Application is coupled to the framework | Use plain input/output DTOs; let adapters translate |
| Use Case calls `new PrismaClient()` | Infrastructure dependency inside the core | Define an output port and inject the adapter at the composition root |
| Use Case contains numerous Entity invariant checks | Domain rules are scattered | Move invariants into Entity/domain service behaviors |
| Use Case delegates everything to a vague `ServiceManager.run()` | Goal and sequence are obscured | Name the Use Case after the user goal; make main steps explicit |
| Use Case calls external email/API directly without retry/idempotency | Vulnerable to partial failure in multi-step flows | Design proper ports, outbox, or workflows |
| Repository interface lives only in the database folder, forcing application to import it | Inverted contract ownership | Move the required interface into application |
| Application has dozens of interfaces wrapping pure functions | Abstractions serve no meaningful boundary | Create ports when protecting dependencies or enabling testing and substitution |

**Do not force every Use Case to be a class**: functions, command handlers, or services work depending on language and scale. What must be protected is goal clarity, contract ownership, and the Dependency Rule.

## 12. Guide to refactoring a service with mixed responsibilities

Suppose `EnrollmentController` reads the request, calls the ORM, decides whether the course is open, saves, and returns HTTP responses:

~~~text
EnrollmentController
  ├─ read bearer token, parse JSON
  ├─ query learners, courses
  ├─ check learner and course state
  ├─ insert enrollment
  └─ return 201 / 404 / 409
~~~

You can split it in a safe sequence:

1. **Identify goal inputs/outputs**: "enroll a learner in a course" with `EnrollInput`, `EnrollOutput`, and expected errors.
2. **Extract domain policies**: course-open and learner-eligibility conditions become Entity behaviors.
3. **Extract workflow**: create `EnrollLearner.execute()` with clear step order and branches.
4. **Define output ports** for reading learners, reading courses, atomic persistence, and reading time.
5. **Keep HTTP code in the controller**, ORM/SQL in the persistence adapter, and data mapping at boundaries.
6. **Wire in the composition root**, never instantiating the ORM inside the Use Case.
7. **Test each boundary**: Domain/Application unit tests, persistence integration tests, and key API cases.
8. **Block reverse imports**: ensure application never imports adapters, frameworks, or ORM types directly or transitively.

Refactoring can proceed one Use Case at a time rather than rewriting the whole system at once. Locking down existing behavior with tests before moving responsibilities reduces the risk of regressions.

## 13. Practice questions

**Scenario 1:** A Use Case has the condition "if the course is closed, reject enrollment." Should that check live in the controller since the controller already has the course data?

*Hint:* This is a domain rule; put it in the Entity or appropriate domain policy and call it from the Use Case. The controller only handles request/result representation.

**Scenario 2:** The application migrates from REST to a message consumer. Which parts must change to enroll using the same workflow?

*Hint:* Write a new inbound adapter converting messages into `EnrollInput` and mapping outcomes to the protocol; the Use Case, Entities, and output ports can remain unchanged if business requirements have not changed.

**Scenario 3:** Enrollment results need to display `"01/01/2026"` instead of ISO 8601. Should the Use Case be modified?

*Hint:* Date formatting belongs to the presenter/adapter. The Use Case should return a stable timestamp value according to the application contract.

**Scenario 4:** The project saves `Enrollment` to the database, then sends an email via SMTP inside the SQL transaction. If SMTP fails, are both steps guaranteed to roll back?

*Hint:* A single database transaction cannot roll back an already-sent email. Consider outbox + worker, idempotency, and defining processing states according to requirements.

**Scenario 5:** Use Case unit tests with a fake repository all pass, yet two concurrent requests still create duplicate enrollments. Where does the responsibility lie?

*Hint:* Application needs a persistence contract with duplicate-prevention semantics and must handle its outcome; the adapter/database must guarantee atomicity via unique constraints or appropriate concurrency controls; integration tests verify this.

**Scenario 6:** The same Use Case must take the learner ID from the token for learners, while allowing admins to specify another ID. Where should this be designed?

*Hint:* The adapter authenticates and supplies a verified identity. The application models the actor/context and goal-level authorization rules; never trust a client-supplied field as the actor.

## 14. Summary

Application in Clean Architecture is where **a goal is turned into a controlled workflow**. It accepts meaningful input, calls Entities to enforce invariants, coordinates ports to read/write or interact externally, and returns task-focused outputs and errors.

To practice it well:

- **Put domain rules in Domain**, goal workflows in Use Cases, and transport/SQL in adapters.
- **Application owns its input/output contracts and the output ports** it needs; outer adapters implement the ports.
- **The Dependency Rule** keeps source dependencies pointing inward, even when runtime calls go outward through interfaces.
- **Atomicity and partial failures** must be clearly expressed in application contracts and realized with appropriate adapter mechanisms.
- **Test application with fake ports** to verify orchestration; run integration tests to verify storage mechanisms, uniqueness, and real wiring.

A well-designed Use Case clearly answers four questions: **"What does the user want to achieve?", "What are the main steps and business decisions?", "Which external capabilities does the application layer need?", and "If the UI or database changes, which policies actually need to change?"**
