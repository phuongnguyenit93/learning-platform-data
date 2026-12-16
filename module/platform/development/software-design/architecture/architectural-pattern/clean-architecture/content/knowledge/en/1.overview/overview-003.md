# The Concentric Circles Model and the Meaning of Distance from the Business Core

## 1. Why Is Clean Architecture Drawn as Circles?

A software system must typically address two groups of concerns at the same time:

- **Business policies:** which conditions permit enrolling in a course, when an order is valid, how fees are calculated, authorization rules, which state transitions are allowed.
- **Technical mechanisms:** receiving HTTP requests, rendering UI, querying PostgreSQL, calling external APIs, writing logs, or running inside a particular framework.

The two groups change at different rhythms. A course-enrollment rule can outlive multiple redesigns of the UI, framework, or database. If that rule is mixed directly into a controller, SQL query, or framework callback, every technical change risks forcing edits and re-testing of business logic.

**Clean Architecture** represents these boundaries as concentric circles. The closer to the center, the more the code expresses policies the product must enforce. The farther outward, the more the code ties to how the system communicates and executes those policies. The overarching rule is the **Dependency Rule: source-code dependencies point inward**, toward policies.

Lesson objectives:

1. Identify the roles of the four regions in the Clean Architecture diagram.
2. Explain how distance from the business core reflects types of responsibility and levels of coupling.
3. Distinguish runtime call direction from source-code dependency direction.
4. Apply the Dependency Rule through entities, use cases, boundaries, adapters, and a composition root.
5. Recognize cases of incorrect layering or over-layering.

## 2. Reading the Model from the Outside In

The diagram below **flattens the circles into a row** to make dependency direction easy to read. In the original Clean Architecture diagram, the four regions are concentric; Entities sit at the very center, and Frameworks & Drivers sit on the outermost ring.

~~~mermaid
flowchart LR
    F["Ring 4<br/>Frameworks & Drivers<br/>HTTP server, UI framework, DB driver"]
    A["Ring 3<br/>Interface Adapters<br/>Controller, Presenter, Gateway"]
    U["Ring 2<br/>Use Cases<br/>Orchestrating application workflows"]
    E["Ring 1 — Core<br/>Entities<br/>Business rules"]

    F -->|"depends on"| A
    A -->|"depends on"| U
    U -->|"depends on"| E
~~~

Each arrow illustrates an **allowed dependency direction**. In real implementations, an outer region may reference a deeper inner region directly without passing through every intermediate ring. What is forbidden is for inner-ring code to know details of outer rings.

| Region | Key question | Example in a learning platform | Things the core should not be forced to know |
| --- | --- | --- | --- |
| **1. Entities — Enterprise Business Rules** | What always holds true in the business model? | A course with closed enrollment cannot accept new enrollments; an enrollment has valid learner and course IDs. | HTTP, ORM, table names, UI libraries. |
| **2. Use Cases — Application Business Rules** | Through what steps is a user goal fulfilled? | Look up course, verify conditions, save enrollment, return result. | HTTP routes, SQL statements, Express/NestJS response types. |
| **3. Interface Adapters** | How is data entering/exiting use cases converted? | Controller turns request into input; presenter builds response; repository adapter implements data-store port. | Must not make core business decisions on behalf of Entities/Use Cases. |
| **4. Frameworks & Drivers** | With what technologies does the system run and communicate? | Web server, PostgreSQL driver, ORM library, UI framework, queue client. | Should not own course-enrollment policies. |

The names of the four regions describe **architectural roles**; they do not require a project to have exactly four folders, four packages, or four intermediate layers. A small application can be organized with fewer files, provided dependencies remain controlled.

### Ring 1 — Entities: relatively independent business policies

Entities represent domain concepts and invariants. For example, a course has an open/closed enrollment status. The rule "a closed course cannot accept new enrollments" can exist independently of the web page or database type.

Here, *entity* is meant in the Clean Architecture sense, not synonymous with an **ORM entity** mapped to a table by a framework. An object carrying ORM decorators, calling the database itself, or inheriting from a framework base class carries technical details; it should not be assumed by default to be a core entity.

An entity can often hold both data and behavior rather than being only a property bag. Yet not every rule has to be forced into a class: value objects, domain services, or pure functions can still belong in the core when they express domain policies.

### Ring 2 — Use Cases: application-goal policies

A use case answers "when a learner wants to enroll in a course, what does the system do?" It orchestrates the steps: loading course information, using domain rules to validate, requesting persistence of the enrollment, and producing an application result.

A use case may need to read/write data, send notifications, or get the current time, yet it should depend only on **ports/interfaces** describing those needs. It does not need to know whether a port is backed by PostgreSQL, Redis, or an API.

Both Entities and Use Cases belong on the inside, though their scope differs: entity rules are generally domain rules reusable across multiple workflows; use-case rules belong to a specific application interaction.

### Ring 3 — Interface Adapters: translating between two worlds

Controllers interpret inbound HTTP, CLI, or message-queue data and invoke use cases. Presenters transform use-case results into structures suitable for the interface. Gateways/repository adapters translate port read/write requests into concrete calls to services or databases.

An adapter may know both **external formats** and **internal data types** because its job is converting between the two sides. Conversely, a use case should not accept a raw framework request object or return an ORM model directly.

### Ring 4 — Frameworks & Drivers: tools and runtime mechanisms

This is where HTTP servers, database drivers, UI frameworks, event systems, deployment tooling, and configuration live. They are technically critical, yet to business policies they are **replaceable details**.

"Keeping frameworks on the outside" does not mean avoiding frameworks; it means business authority resides on the inside. The framework provides entry points and wires components together, while course-enrollment rules do not depend on the framework to exist.

## 3. What Does "Distance from the Business Core" Actually Mean?

Distance in the diagram means **distance in responsibility and dependency**, not folder depth, lines of code, execution time, or number of function calls.

Moving from the outside inward:

- **Technology specificity decreases:** on the outside are SQL queries and HTTP statuses; near the core are "course," "learner," and "eligible to enroll."
- **Policy ownership increases:** the inside decides business behavior; the outside translates and executes requests via tools.
- **Need to know external details decreases:** entities do not import routers, database drivers, or UI; use cases only need the contracts they consume.
- **Substitutability of external mechanisms increases:** new adapters can be written to expose the same use case over a REST API, CLI, or background job.

Consider three changes:

| Change | Region primarily affected | Meaning of distance |
| --- | --- | --- |
| Switch from REST to consuming queue events | Frameworks & Drivers, inbound adapter | How input arrives changes; the enrollment policy is invoked as before if the input contract holds. |
| Replace PostgreSQL with another storage service | Gateway adapter and wiring configuration | The use case keeps the same enrollment-store interface; swap the outer implementation. |
| Disallow enrollment when the course is closed | Entity/domain policy, possibly use case and tests | This is a **genuine business change**, so there is a legitimate reason to edit an inner ring. |

**Do not interpret this as "the farther inside, the less it ever changes."** Business policies still change when the product evolves. The central point is that changes from frameworks, UI, or infrastructure must not automatically ripple into the core. Similarly, not every class inside a `domain` folder automatically conforms to the architecture: inspect its actual imports and responsibilities.

## 4. The Dependency Rule and Data Flow

The Dependency Rule states: **source code in an inner ring must not reference names, types, or modules belonging to an outer ring**. An entity does not import an ORM model. A use case does not import a database adapter or HTTP controller.

This easily causes confusion when a use case needs to persist data: at runtime, the use case clearly has to "call down to the database." Yet **runtime flow of control** differs from **source-time / compile-time dependencies**.

~~~mermaid
flowchart TB
    C["HTTP Controller<br/>(inbound adapter)"]
    UC["EnrollStudent<br/>(use case)"]
    P["EnrollmentStore<br/>(port owned by use case)"]
    R["PgEnrollmentStore<br/>(outbound adapter)"]
    DB[("PostgreSQL")]

    C -->|"calls execute"| UC
    UC -->|"calls interface"| P
    R -.->|"implements / depends on"| P
    R -->|"sends SQL"| DB
~~~

In the diagram, the line from the use case to the port is an invocation through an interface; the concrete adapter **depends on the port** in order to implement it. The outer composition root chooses which adapter is plugged into the use case.

Distinguish the two views:

1. **Runtime flow:** controller receives request → use case runs → persistence port dispatches call to adapter → database returns result.
2. **Source-code dependency direction:** controller imports use case; use case declares/uses inner-ring ports; adapter imports ports and business types. There is no import from the use case to the adapter or database driver.

The mechanism that turns an outbound call requirement into an inward dependency is called **Dependency Inversion**. It lets policy define the contract and makes infrastructure conform to that contract.

### What crosses the boundary?

A good boundary has inputs/outputs designed for business purposes: learner ID, course ID, and an outcome like "created" or "exists." These structures can be plain objects, pure DTOs, or value objects.

Avoid passing raw **HTTP requests/responses**, **ORM records**, **SQL transaction objects**, or framework-bound exceptions into entities/use cases. Adapters are responsible for converting them. If localized messages must be presented, the controller/presenter can map **business error codes** to appropriate statuses, messages, and formats.

## 5. End-to-End Example: Enrolling in a Course

Suppose a platform has these requirements:

- Only open courses accept enrollments.
- Each learner–course pair has at most one enrollment record.
- The API returns an outcome of "enrolled" or "already-enrolled."
- The system currently uses HTTP and PostgreSQL, though these may change later.

The following TypeScript example focuses on **architectural boundaries**. Some parts such as the router, database pool, and import declarations are simplified to highlight responsibilities.

### Step 1 — Entities hold domain rules

~~~typescript
// domain/entities.ts
export class Course {
  constructor(
    public readonly id: string,
    private readonly enrollmentOpen: boolean
  ) {}

  ensureEnrollmentAllowed(): void {
    if (!this.enrollmentOpen) {
      throw new Error("ENROLLMENT_CLOSED");
    }
  }
}

export class Enrollment {
  constructor(
    public readonly studentId: string,
    public readonly courseId: string
  ) {
    if (!studentId.trim() || !courseId.trim()) {
      throw new Error("INVALID_ENROLLMENT");
    }
  }
}
~~~

**Course** enforces the policy "only open courses may be enrolled in"; **Enrollment** protects the minimal data of an enrollment. They do not know whether the result is sent over HTTP or stored in which table.

### Step 2 — The use case defines the ports it needs

~~~typescript
// application/enroll-student.ts
import { Course, Enrollment } from "../domain/entities";

// Outbound ports live in the application ring, independent of PostgreSQL.
export interface CourseLookup {
  findById(courseId: string): Promise<Course | null>;
}

export interface EnrollmentStore {
  saveIfAbsent(enrollment: Enrollment): Promise<"created" | "exists">;
}

export type EnrollInput = {
  studentId: string;
  courseId: string;
};

export type EnrollResult = {
  outcome: "enrolled" | "already-enrolled";
};

export class EnrollStudent {
  constructor(
    private readonly courses: CourseLookup,
    private readonly enrollments: EnrollmentStore
  ) {}

  async execute(input: EnrollInput): Promise<EnrollResult> {
    const course = await this.courses.findById(input.courseId);
    if (!course) throw new Error("COURSE_NOT_FOUND");

    course.ensureEnrollmentAllowed();

    const enrollment = new Enrollment(input.studentId, input.courseId);
    const outcome = await this.enrollments.saveIfAbsent(enrollment);

    return {
      outcome: outcome === "created" ? "enrolled" : "already-enrolled"
    };
  }
}
~~~

**EnrollStudent** decides the order and meaning of the steps. How courses are looked up and enrollments saved sits behind two ports: **CourseLookup** and **EnrollmentStore**. If the application moves to another database type, the use case does not need to import additional libraries.

Choosing **saveIfAbsent** instead of separate "check existence" then "insert" calls is also a notable contract decision. Two concurrent requests could both observe "not yet present"; an atomic save operation lets the adapter guarantee no duplicate records are created. A unique constraint in the database is an enforcement measure consistent with this policy.

### Step 3 — Adapters turn ports into infrastructure operations

~~~typescript
// adapters/persistence/pg-enrollment-store.ts
import { Enrollment } from "../../domain/entities";
import { EnrollmentStore } from "../../application/enroll-student";

type Database = {
  query(
    sql: string,
    values: readonly unknown[]
  ): Promise<{ rowCount: number | null }>;
};

export class PgEnrollmentStore implements EnrollmentStore {
  constructor(private readonly database: Database) {}

  async saveIfAbsent(enrollment: Enrollment): Promise<"created" | "exists"> {
    const result = await this.database.query(
      "INSERT INTO enrollments (student_id, course_id) " +
        "VALUES ($1, $2) " +
        "ON CONFLICT (student_id, course_id) DO NOTHING",
      [enrollment.studentId, enrollment.courseId]
    );

    return result.rowCount === 1 ? "created" : "exists";
  }
}
~~~

This snippet uses PostgreSQL syntax and assumes the table has **UNIQUE(student_id, course_id)**. The adapter is responsible for knowing the SQL statement, driver, and result mapping. It imports the **EnrollmentStore** interface defined in the inner ring; **EnrollStudent** never imports **PgEnrollmentStore**.

Another adapter could use an external API or in-memory storage during tests, as long as it upholds the **saveIfAbsent** contract. In a production system, storage error handling, transactions when multiple records must update together, and synchronization of course-status checks under concurrent updates should be added.

### Step 4 — The controller turns HTTP into an application call

~~~typescript
// adapters/http/enrollment-controller.ts
import { EnrollStudent } from "../../application/enroll-student";

type HttpRequest = { body: Record<string, unknown> };
type HttpResponse = {
  status: number;
  body: Record<string, unknown>;
};

export class EnrollmentController {
  constructor(private readonly enrollStudent: EnrollStudent) {}

  async handle(request: HttpRequest): Promise<HttpResponse> {
    const { studentId, courseId } = request.body;

    if (
      typeof studentId !== "string" ||
      typeof courseId !== "string" ||
      !studentId.trim() ||
      !courseId.trim()
    ) {
      return { status: 400, body: { error: "INVALID_INPUT" } };
    }

    try {
      const result = await this.enrollStudent.execute({ studentId, courseId });
      return {
        status: result.outcome === "enrolled" ? 201 : 200,
        body: { status: result.outcome }
      };
    } catch (error) {
      if (error instanceof Error && error.message === "COURSE_NOT_FOUND") {
        return { status: 404, body: { error: "COURSE_NOT_FOUND" } };
      }
      if (error instanceof Error && error.message === "ENROLLMENT_CLOSED") {
        return { status: 409, body: { error: "ENROLLMENT_CLOSED" } };
      }
      throw error;
    }
  }
}
~~~

Validating input shape and choosing HTTP statuses are the adapter's job. The rule "closed courses cannot be enrolled in" still belongs to the entity. In a real product, error strings can be replaced with structured business error types; the boundary principle remains unchanged.

### Step 5 — The composition root wires the components together

~~~typescript
// bootstrap.ts (sketch of composition root in the outer ring)
const database = createPostgresConnection(configuration);
const courseLookup = new PgCourseLookup(database);
const enrollmentStore = new PgEnrollmentStore(database);

const enrollStudent = new EnrollStudent(courseLookup, enrollmentStore);
const controller = new EnrollmentController(enrollStudent);

httpRouter.post("/enrollments", async (req, res) => {
  const response = await controller.handle({ body: req.body });
  res.status(response.status).json(response.body);
});
~~~

The **composition root** is where instances are created and real dependencies wired. The sketch assumes **PgCourseLookup**, **createPostgresConnection**, **httpRouter**, and **configuration** are defined in the outer layer. This is illustrative wiring code, not a standalone runnable program.

Note: the composition root is allowed to know both adapters and use cases to construct the dependency graph. Importing many classes there **does not violate the Dependency Rule**, because it sits at the outer boundary.

### At runtime, what happens?

~~~mermaid
sequenceDiagram
    participant Web as HTTP / Controller
    participant UC as EnrollStudent
    participant Domain as Course
    participant Lookup as CourseLookup (port)
    participant Store as EnrollmentStore (port)
    participant DB as PostgreSQL adapter / DB

    Web->>UC: execute(studentId, courseId)
    UC->>Lookup: findById(courseId)
    Lookup-->>UC: Course | null
    UC->>Domain: ensureEnrollmentAllowed()
    Domain-->>UC: valid or business error
    UC->>Store: saveIfAbsent(Enrollment)
    Store->>DB: INSERT ... ON CONFLICT
    DB-->>Store: created / exists
    Store-->>UC: created / exists
    UC-->>Web: enrolled / already-enrolled
~~~

The sequence diagram shows the **runtime call order**; concrete adapters sit behind the ports to carry out the work. One must not infer from the sequence arrows that the use case's source code is allowed to import PostgreSQL.

## 6. How Far Do Requirement Changes Propagate?

Consider three follow-up requirements in the same system:

**Scenario A — Add a command-line interface for administrators.** Create a CLI adapter to read arguments and invoke **EnrollStudent**. The CLI can format output as text; the use case, entities, and persistence ports can remain unchanged.

**Scenario B — Migrate to MongoDB.** Write **MongoEnrollmentStore** and **MongoCourseLookup** implementing the existing ports; update the composition root. Equivalent semantics must be ensured, especially atomicity of **saveIfAbsent** and uniqueness; changing technology names alone does not guarantee equivalent behavior.

**Scenario C — Allow enrollment only from 8:00 to 17:00 in a configured time zone.** This is a business rule, so the inner policy and its tests must be updated. If the current time is needed, the use case/domain accepts time as input or defines a **Clock** port; an outer adapter provides the real clock. Do not read system time directly in a place that business tests need to control.

Distance from the center therefore narrows down the question: **"Is what changed a policy, or the mechanism executing that policy?"** If it is a mechanism, inspect the outer rings first. If it is a business rule, update the inner rings and have adapters continue honoring the new contract.

## 7. Common Violations of the Dependency Rule

| Symptom | Why is the boundary wrong? | How to address |
| --- | --- | --- |
| Use case instantiates an ORM client and queries directly. | Application policy is tied to the library and database schema. | Define ports around use-case needs; move queries into adapters. |
| Entity contains ORM decorators and network-calling methods. | Domain model requires a framework to be loaded or tested. | Use an independent domain entity; map to persistence models in the adapter. |
| Controller decides whether a course is open for enrollment. | A single policy is scattered per input channel; CLI/jobs may miss it. | Move the rule into the appropriate entity/domain or use case. |
| Use case receives the raw Express/NestJS request object. | The application contract changes with the transport framework. | Convert the request to a plain input DTO right inside the controller. |
| Use case returns an ORM model for the UI to consume. | Database structure leaks into responses and the UI. | Return an output DTO or application type; presenter maps it to JSON. |
| Repository interface lives in the infrastructure package and the use case imports from there. | The interface name looks abstract, yet dependency direction still points outward. | Place the port in the inner region that consumes it; outer adapters implement it. |
| Adding services, interfaces, and mappers for every tiny function even with no boundary to protect. | Adds indirection layers, making code harder to read and change without meaningfully reducing coupling. | Create abstractions only at boundaries with clear changeability/testability needs. |

A quick check is reading **import** statements: does the `domain` folder import framework packages? Does `application` import adapters, ORMs, or HTTP? Those can signal violations even when the architecture diagram looks clean.

## 8. Tests Proving the Core Is Decoupled

The use case in the example can be tested using in-memory implementations of the ports, without starting an HTTP server or PostgreSQL:

~~~typescript
// conceptual test: requires only ports and domain objects
import { strict as assert } from "node:assert";
import { Course } from "../domain/entities";
import {
  EnrollStudent,
  CourseLookup,
  EnrollmentStore
} from "../application/enroll-student";

const courses: CourseLookup = {
  async findById(id) {
    return new Course(id, true);
  }
};

const enrollments: EnrollmentStore = {
  async saveIfAbsent() {
    return "created";
  }
};

const useCase = new EnrollStudent(courses, enrollments);
const result = await useCase.execute({
  studentId: "student-17",
  courseId: "course-42"
});

assert.deepEqual(result, { outcome: "enrolled" });
~~~

To make testing more valuable, cases should be added for non-existent courses, closed courses, existing enrollments, and adapter handling of concurrent requests. Unit tests only verify use-case logic; **integration tests** against a real database are still needed to verify the unique constraint and the atomicity of the save statement.

For larger projects, dependency rules can also be checked automatically via lint/import checks: **domain does not import application or adapters; application does not import adapters or frameworks; adapters are allowed to import inner-ring contracts**. Directory structures may vary, but checks must follow actual dependency direction.

## 9. Separating Responsibilities When Designing a New Feature

When receiving a new requirement, ask yourself in turn:

1. **Does this rule still hold even if HTTP, the database, and the UI are removed?** If yes, it likely belongs in an entity/domain.
2. **Is this a sequence of steps to achieve a user goal?** If yes, treat it as a use case.
3. **Is this translating data between an external party and an internal contract?** If yes, treat it as an adapter.
4. **Does it need to know SQL, routers, drivers, frameworks, or startup configuration?** If yes, place those details in the outer rings.
5. **Does the use case need an external service?** Let the inner region describe a port in business terms, and supply the implementation on the outside.
6. **Can unit tests run for the rule without starting the framework or database?** If not, review dependencies or boundaries.

Not every system needs to materialize all four circles in code. The goal is for **the business core to express its own policies**, use cases to organize application behavior, and adapters/frameworks to change with controlled impact.

## 10. Self-Check

**Question 1.** If class **EnrollStudent** directly imports **PgEnrollmentStore** yet only calls one method declared in an interface, is the Dependency Rule satisfied?

**Hint:** No. Even with an interface, the use case still depends on an outer-ring class name. The use case should accept an inner-ring port via its constructor.

**Question 2.** When moving from web to a mobile app, must all use cases be rewritten?

**Hint:** Not necessarily. You can add adapters/controllers and presenters for the new channel; use cases change only if application requirements or business contracts genuinely change.

**Question 3.** Does placing every file in a folder named **domain** make a system conform to Clean Architecture?

**Hint:** No. You must inspect the actual contents, import statements, where ports are defined, and actual dependency directions.

**Question 4.** A **saveIfAbsent** call requires atomicity—is there a contradiction when the domain does not know the database?

**Hint:** No. The port specifies the outcome/behavior to guarantee; the adapter uses technical mechanisms—such as a unique constraint and appropriate insert statement—to fulfill that contract.

### Key Takeaways

**The four circles tell you where to place responsibilities; the Dependency Rule tells you dependency direction.** The closer to the core, the more components must be expressed in business concepts and policies rather than technology details. When an external mechanism changes, the goal is to keep unrelated policies stable; when business rules change, we edit the exact place that owns those policies.
