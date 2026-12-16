# Four Responsibility Groups: Entity, Use Case, Interface Adapter, and Framework

In **Clean Architecture**, a system is organized around **business policies**, while the UI, databases, and frameworks are changeable mechanisms. The four responsibility groups—**Entity**, **Use Case**, **Interface Adapter**, and **Frameworks & Drivers**—help determine which code may know about which other code, where data conversions belong, and how to swap technologies without rewriting business logic.

This lesson belongs to the **Overview** chapter of module SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE. The module's goal is applying the **Dependency Rule** to separate business policies from UI, databases, and frameworks, and knowing how to design entities, use cases, boundaries, adapters, a composition root, and dependency tests to refactor systems toward greater changeability.

## 1. The Four Groups Viewed from Inside Out

~~~mermaid
flowchart TB
    F["Frameworks & Drivers<br/>HTTP framework, ORM, DB, UI, message broker"]
    A["Interface Adapters<br/>Controller, Presenter, Gateway/Repository implementation"]
    U["Use Cases<br/>Application workflows, input/output boundary, ports"]
    E["Entities<br/>Core business concepts and rules"]
    F -->|"source-code dependency"| A
    A -->|"source-code dependency"| U
    U -->|"source-code dependency"| E
~~~

**Arrows represent source-code dependency direction**, not the execution order of a request. The central principle:

> **Dependency Rule:** Source code in an outer ring may depend on inner rings; source code in an inner ring must not know the names, data types, APIs, or implementation details of outer rings.

| Group | Question the group answers | Example in a learning platform | Should not be responsible for |
| --- | --- | --- | --- |
| **Entity** | "What business rules hold true across all ways of using the system?" | A closed course cannot be enrolled in. | Receiving HTTP requests, calling ORMs, deciding HTTP status codes. |
| **Use Case** | "In what sequence does the application fulfill a user's goal?" | Look up course, check duplicate enrollment, create enrollment. | Writing SQL statements, using framework request/response objects. |
| **Interface Adapter** | "How is external data translated into internal language and back?" | Controller turns JSON into input; gateway turns data rows into Entities. | Setting business rules on behalf of Entities/Use Cases. |
| **Frameworks & Drivers** | "How does the system connect with real-world technologies and devices?" | HTTP server, PostgreSQL, ORM, UI framework, system scheduler. | Defining enrollment rules or orchestrating the whole workflow. |

The "four groups" are **responsibility groups**, not required to correspond one-to-one with four folders, four packages, or four separate services. A small application can have fewer classes; what must be preserved are boundaries and dependency directions.

## 2. Entity: Core Business Rules

An **Entity** represents domain concepts together with business invariants that must hold over time, independent of access channels or database types. An Entity can be an object with identity and lifecycle, or a domain model containing behavior; in Clean Architecture, the emphasis is on **enterprise-wide business rules**, not a specific class naming convention.

Examples in an online learning system:

- **Course** knows whether the course is open for enrollment.
- **Enrollment** represents an enrollment record with learner, course, and creation timestamp.
- The rule "a closed course cannot be enrolled in" belongs to the domain regardless of whether the action arrives from web, mobile, or an event queue.

~~~typescript
// domain/entities.ts — no HTTP, ORM, or framework imports
export class Course {
  constructor(
    readonly id: string,
    readonly isOpenForEnrollment: boolean
  ) {
    if (!id.trim()) throw new Error("INVALID_COURSE_ID");
  }

  assertCanEnroll(): void {
    if (!this.isOpenForEnrollment) {
      throw new Error("COURSE_CLOSED");
    }
  }
}

export class Enrollment {
  private constructor(
    readonly learnerId: string,
    readonly courseId: string,
    readonly createdAt: Date
  ) {}

  static create(learnerId: string, courseId: string, now: Date): Enrollment {
    if (!learnerId.trim() || !courseId.trim()) {
      throw new Error("INVALID_ENROLLMENT");
    }
    return new Enrollment(learnerId, courseId, new Date(now.getTime()));
  }
}
~~~

This Entity does not know which SQL column stores "closed," which URL the request came through, or who clicked the enroll button. In a production project, typed business errors can be defined instead of string messages for safer error handling.

**Easy-to-confuse distinction:** A class carrying ORM decorators like `@Entity()` and `@Column()` is not necessarily a **business Entity** in Clean Architecture. If that class changes whenever tables or the framework change, it may be an outer **persistence model**. Adapters are responsible for mapping between persistence models and business Entities when needed.

## 3. Use Case: Application Policy and Orchestration

A **Use Case** describes an executable goal, such as "Enroll learner in course." It coordinates Entities, checks workflow preconditions, and interacts with the outside world through **boundaries/ports** (interfaces) without calling concrete technologies directly.

In the enrollment example, the Use Case must:

1. Accept learner ID and course ID via a simple input.
2. Look up the course; fail if it does not exist.
3. Ask the Entity to verify enrollment eligibility.
4. Check that the learner is not already enrolled in this course.
5. Create and persist the enrollment; return a stable result to the caller.

~~~typescript
// application/enroll-learner.ts
import { Course, Enrollment } from "../domain/entities";

// Output-facing ports: the inside defines what it needs.
export interface CourseReader {
  findById(courseId: string): Promise<Course | null>;
}

export interface EnrollmentRepository {
  exists(learnerId: string, courseId: string): Promise<boolean>;
  insert(enrollment: Enrollment): Promise<void>;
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

export class EnrollLearner {
  constructor(
    private readonly courses: CourseReader,
    private readonly enrollments: EnrollmentRepository,
    private readonly clock: Clock
  ) {}

  async execute(input: EnrollInput): Promise<EnrollOutput> {
    if (!input.learnerId.trim() || !input.courseId.trim()) {
      throw new Error("INVALID_INPUT");
    }

    const course = await this.courses.findById(input.courseId);
    if (!course) throw new Error("COURSE_NOT_FOUND");
    course.assertCanEnroll();

    const alreadyEnrolled = await this.enrollments.exists(
      input.learnerId,
      input.courseId
    );
    if (alreadyEnrolled) throw new Error("ALREADY_ENROLLED");

    const enrollment = Enrollment.create(
      input.learnerId,
      course.id,
      this.clock.now()
    );
    await this.enrollments.insert(enrollment);

    return {
      learnerId: enrollment.learnerId,
      courseId: enrollment.courseId,
      enrolledAt: enrollment.createdAt.toISOString()
    };
  }
}
~~~

Three details stand out:

- **Input/Output DTOs** contain only data the Use Case needs or returns, not `Request`, `Response`, ORM models, or platform-specific display information.
- **CourseReader**, **EnrollmentRepository**, and **Clock** are **output ports** belonging to application policy: the Use Case states "I need to look up a course and save an enrollment," unaware of whether PostgreSQL, MongoDB, or an external service fulfills it.
- **Dependency Injection** via the constructor allows replacing port implementations with fakes during testing. An **input port** (interface for `execute`) and **output boundary/presenter** can be added when presentation logic needs further separation. Not every Use Case needs all of these interfaces.

**Separating rules:** "A closed course cannot be enrolled in" is a Course invariant and belongs in the Entity. "To enroll, first find the course and check for duplicate enrollment" is a sequence specific to the enrollment task and belongs in the Use Case. A rule shared across multiple Use Cases can be moved to an appropriate Entity or domain service; avoid duplicating it across controllers.

## 4. Interface Adapter: Converting at the Boundary

An **Interface Adapter** converts data and invocations between external models and internal models. Common roles include:

- **Controller**: reads/validates structural shape of HTTP, CLI, or message data; calls the input boundary/Use Case.
- **Presenter**: converts Use Case output into view models, formatting money, dates, messages, or JSON according to presentation channel needs.
- **Gateway / Repository implementation**: implements output ports; maps data rows, external API DTOs, or storage documents to Entities and back.

Example of an HTTP controller relatively independent of a specific framework:

~~~typescript
// adapters/enroll-http-controller.ts
import { EnrollLearner } from "../application/enroll-learner";

type HttpRequest = { body: unknown };
type HttpResponse = { status: number; body: unknown };

export class EnrollHttpController {
  constructor(private readonly enrollLearner: EnrollLearner) {}

  async handle(request: HttpRequest): Promise<HttpResponse> {
    const body = request.body;
    if (body === null || typeof body !== "object") {
      return { status: 400, body: { code: "INVALID_BODY" } };
    }

    const data = body as Record<string, unknown>;
    if (
      typeof data.learnerId !== "string" ||
      typeof data.courseId !== "string"
    ) {
      return { status: 400, body: { code: "INVALID_BODY" } };
    }

    try {
      const result = await this.enrollLearner.execute({
        learnerId: data.learnerId,
        courseId: data.courseId
      });
      return { status: 201, body: result };
    } catch (error) {
      if (error instanceof Error) {
        switch (error.message) {
          case "INVALID_INPUT":
            return { status: 400, body: { code: "INVALID_INPUT" } };
          case "COURSE_NOT_FOUND":
            return { status: 404, body: { code: "COURSE_NOT_FOUND" } };
          case "COURSE_CLOSED":
          case "ALREADY_ENROLLED":
            return { status: 409, body: { code: error.message } };
        }
      }
      // Do not expose stack traces or infrastructure error details to clients.
      return { status: 500, body: { code: "INTERNAL_ERROR" } };
    }
  }
}
~~~

Here HTTP status codes **appear only in the adapter**. If there is a command-line application or a message-broker consumer, they can invoke the same Use Case and map errors to a different representation.

A persistence adapter may look like this:

~~~typescript
// adapters/postgres-course-reader.ts — simplified to emphasize mapping
import { Course } from "../domain/entities";
import { CourseReader } from "../application/enroll-learner";

type CourseRow = { id: string; is_open_for_enrollment: boolean };
type DbClient = {
  query(
    sql: string,
    params: readonly unknown[]
  ): Promise<{ rows: CourseRow[] }>;
};

export class PostgresCourseReader implements CourseReader {
  constructor(private readonly db: DbClient) {}

  async findById(courseId: string): Promise<Course | null> {
    const result = await this.db.query(
      "SELECT id, is_open_for_enrollment FROM courses WHERE id = $1",
      [courseId]
    );
    const row = result.rows[0];
    return row
      ? new Course(row.id, row.is_open_for_enrollment)
      : null;
  }
}
~~~

`DbClient` here is a minimal interface illustrating the adapter; in real implementation, the adapter uses the actual API and return types of the data-access library. The Use Case only sees `CourseReader`, never `SELECT`, table names, or the driver.

**Boundaries are more than renaming variables.** An adapter can handle structural data validation, parameter parsing, error-code mapping, result serialization, and optimizing database communication. Yet business decisions such as "who may enroll" must reside inside, even when the controller receives the raw input.

## 5. Frameworks & Drivers: Mechanisms on the Outside

The outermost group includes HTTP frameworks, web UIs, ORMs, database drivers, file systems, message brokers, and infrastructure integrations. These are **implementation details** used to run business policies.

At the **composition root** (application assembly point), code instantiates concrete objects and wires dependencies together. Example **TypeScript pseudocode**:

~~~typescript
// main.ts — composition root (pseudocode, adapter names depend on the project)
const db = createPostgresClient(config.databaseUrl);
const courses = new PostgresCourseReader(db);
const enrollments = new PostgresEnrollmentRepository(db);
const clock = { now: () => new Date() };

const useCase = new EnrollLearner(courses, enrollments, clock);
const controller = new EnrollHttpController(useCase);

const http = createHttpServer();
http.post("/enrollments", async (req, res) => {
  const response = await controller.handle({ body: req.body });
  res.status(response.status).json(response.body);
});
http.listen(config.port);
~~~

Functions like `createPostgresClient`, `createHttpServer`, and `PostgresEnrollmentRepository` are infrastructure pieces implemented per the actual stack; this snippet illustrates the **dependency wiring point**, not a complete runnable program. The composition root is allowed to know many classes in order to assemble them. Entities and Use Cases must not import the composition root.

Switching from REST to a message-processing job typically requires a new inbound adapter and re-wiring in the composition root. Switching PostgreSQL to another database typically requires new gateways and new infrastructure configuration. If the enrollment policy remains unchanged, Entities and Use Cases do not change because of framework names or SQL queries.

## 6. Two Different Directions: Source-Code Dependencies and Execution Flow

A common question: **The Use Case calls the repository, so why do we say the repository depends on the Use Case?**

- **At compile time:** `EnrollLearner` imports the `EnrollmentRepository` **interface** defined by the application layer; the adapter `PostgresEnrollmentRepository` imports that interface to `implements` it. Hence, adapter code depends on an inner contract.
- **At runtime:** The Use Case calls `insert` through the interface; the actual object is the adapter, and the adapter calls the database. A single runtime call can travel outward without reversing source-code dependencies.

~~~mermaid
sequenceDiagram
    participant Client as HTTP Client
    participant C as Controller (Adapter)
    participant U as EnrollLearner (Use Case)
    participant R as Repository (Adapter)
    participant DB as PostgreSQL (Driver)
    Client->>C: POST /enrollments
    C->>U: execute(EnrollInput)
    U->>R: findById / exists / insert via ports
    R->>DB: SQL, transaction
    DB-->>R: rows / result
    R-->>U: Entity / domain data
    U-->>C: EnrollOutput
    C-->>Client: HTTP 201 + JSON
~~~

The sequence diagram combines multiple ports into one repository for brevity; the code example has separate `CourseReader` and `EnrollmentRepository`. The **Dependency Inversion** principle lets runtime execution cross boundaries in both directions while static dependencies continue pointing inward.

**Protecting the boundary:** Do not put types like `Express.Request`, `PrismaClient`, `AxiosResponse`, HTML components, or driver-specific errors into Entity/Use Case signatures. If such types appear inside, outer technical changes can leak into policies.

## 7. Testing by Responsibility

The core can be tested without starting an HTTP server or connecting to PostgreSQL. With dependency injection, fakes implement ports using test data:

~~~typescript
// test/enroll-learner.test.ts — test example using node:test
import test from "node:test";
import assert from "node:assert/strict";
import { Course, Enrollment } from "../domain/entities";
import { EnrollLearner } from "../application/enroll-learner";

test("enroll in an open course", async () => {
  const saved: Enrollment[] = [];
  const useCase = new EnrollLearner(
    { findById: async (id) => new Course(id, true) },
    {
      exists: async () => false,
      insert: async (enrollment) => { saved.push(enrollment); }
    },
    { now: () => new Date("2026-01-01T00:00:00.000Z") }
  );

  const output = await useCase.execute({
    learnerId: "learner-1",
    courseId: "course-1"
  });

  assert.equal(output.courseId, "course-1");
  assert.equal(output.enrolledAt, "2026-01-01T00:00:00.000Z");
  assert.equal(saved.length, 1);
});

test("closed course does not create an enrollment", async () => {
  let inserted = false;
  const useCase = new EnrollLearner(
    { findById: async (id) => new Course(id, false) },
    {
      exists: async () => false,
      insert: async () => { inserted = true; }
    },
    { now: () => new Date("2026-01-01T00:00:00.000Z") }
  );

  await assert.rejects(
    useCase.execute({ learnerId: "learner-1", courseId: "course-1" }),
    /COURSE_CLOSED/
  );
  assert.equal(inserted, false);
});
~~~

| Testing scope | What to verify | Infrastructure dependency? |
| --- | --- | --- |
| **Entity unit test** | Rule "closed course blocks enrollment"; invalid data. | No. |
| **Use Case unit test** | Condition ordering; no save on failure; returned output; duplicate-enrollment branch. | No, uses fake ports. |
| **Adapter test** | JSON/HTTP ↔ input/output; database rows ↔ Entity; error mapping. | May use stubs or a test DB. |
| **Integration/end-to-end test** | Wiring, SQL queries, transactions, constraints, real endpoints. | Yes; select key cases. |

**Concurrency note:** The `exists` followed by `insert` steps in the simple example have a **race condition**: two concurrent requests can both observe "not yet enrolled." A real system needs a **unique constraint** on `(learner_id, course_id)` in the database, along with mapping constraint violations to the appropriate business error; if multiple related writes exist, a transaction is needed. This illustrates the difference between a **business decision** (no duplicate enrollment) and a **consistency-enforcement mechanism** (constraint/transaction).

## 8. How to Classify Responsibilities When Designing or Refactoring

When inspecting a piece of code, ask yourself:

1. **If HTTP changed to CLI or a message consumer, would this code still hold?** If not, it usually belongs in an adapter or framework.
2. **If PostgreSQL changed to another storage system, would this code still hold?** If not, it usually belongs in a gateway, adapter, or driver.
3. **If the sequence for fulfilling a user goal changed, which code must change?** The Use Case controls workflow; Entities change when business invariants change.
4. **Does the inside import types from the outside?** If so, introduce a boundary/port or DTO to invert the dependency.
5. **Is this code reused across multiple channels/use cases?** If it is a stable domain rule, consider placing it in an Entity or appropriate domain service.

Examples of detection and remediation:

| Design smell | Root cause | How to fix |
| --- | --- | --- |
| Controller parses JSON, runs SQL, and decides enrollment conditions itself. | Mixing three responsibility groups in one place. | Move workflow to Use Case; business rules to Entity; SQL to gateway. |
| Use Case directly accepts `Express.Request`. | Depending on an outer-ring framework structure. | Accept a plain `EnrollInput` type; let the controller convert. |
| Entity has ORM decorators and calls `save()` directly. | Business model coupled to persistence mechanism. | Separate business model from persistence model when coupling hinders change/testing. |
| Use Case calls `new PrismaClient()`. | The inside chooses the storage mechanism itself. | Declare an output port; inject implementation at the composition root. |
| Repository interface lives in the database package and Use Case imports that package. | Contract is owned by an outer layer. | Move the port into the appropriate application/domain layer; adapter depends inward on the port. |

Not every application needs a large number of interfaces. For simple cases, create a boundary when it protects a changeable dependency, aids testing, or clarifies a contract. **The purpose is managing cost of change**, not maximizing class count.

## 9. Self-Check

**Scenario A:** The team migrates the API from Express to Fastify while enrollment policies stay the same. What are the main areas that change?

*Hint:* HTTP server initialization and framework mapping in the outer layer; adapters may need integration adjustments. Entities and Use Cases keep using the existing DTOs and ports.

**Scenario B:** A new policy states "A course only accepts enrollments while seats remain," and multiple people can register simultaneously. Where do responsibilities belong?

*Hint:* The "seats remaining" rule belongs in the domain, while the Use Case orchestrates checking and enrolling. Gateways along with appropriate transactions/locks/constraints must protect correctness under concurrent updates; checking in memory alone is insufficient.

**Scenario C:** The UI wants to display "01/01/2026" instead of ISO 8601. What should be edited?

*Hint:* The presenter or adapter handles date formatting. Do not modify Entities or Use Cases merely for one channel's display convention.

**Scenario D:** The SQL repository implements `CourseReader`, while `CourseReader` is defined in the application package. Does the call flowing into the database violate the Dependency Rule?

*Answer:* No. At runtime, calls may go out to the database; the rule only requires **source-code dependencies** to point inward through interfaces owned by inner layers.

## 10. Key Takeaways

- **Entities** hold enduring business rules and domain invariants.
- **Use Cases** express an application goal, orchestrate Entities, and request external services through ports.
- **Interface Adapters** convert data and protocols and implement ports to connect the outside with the inside.
- **Frameworks & Drivers** carry out technical mechanisms; the **composition root** wires implementations together.
- The **Dependency Rule** governs source-code import/dependency direction; runtime call flow can go outward via dependency inversion.
- When changing UI, databases, or frameworks, the goal is to **keep business policies stable** and edit only the affected boundaries.

A design meets its goal when readers can point clearly to: "Where does the rule live?", "Which interface does the Use Case call?", "Which adapter converts data?", "Who wires the parts together?", and "Which files will be affected if an external technology changes?"
