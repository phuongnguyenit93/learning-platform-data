# Independence from UI, Databases, Frameworks, and External Services

## 1. Why Does Clean Architecture Require Independence?

In a system, the UI can move from web to mobile, the database can switch from PostgreSQL to another solution, frameworks can upgrade versions, and external service providers can change APIs. Those decisions typically fluctuate faster than **business policies**: who is allowed to enroll in a course, when an order is valid, how payable amounts are calculated, and conditions for approving a request.

**Clean Architecture** structures a system so that the part holding business policies does not have to change merely because external execution technologies change. This is a direct consequence of the **Dependency Rule**:

> Source-code dependencies must point inward, toward components containing more stable policies. Inner components must not know the names, data types, APIs, or implementation details of outer components.

Independence here means **design and source-code dependency independence**; it does not mean the application can run without a UI, data store, or infrastructure. The system still needs those technologies at deployment time; they are simply connected in outer layers through clear **boundaries**.

This lesson's goal is to explain how to separate **entities, use cases, boundaries, adapters, and a composition root** so that the UI, storage, framework, or integrated services can be replaced without rewriting business rules, as well as how to test and detect misdirected dependencies.

## 2. Boundaries and Dependency Direction

A common layering breakdown:

| Region | Main responsibility | Example in a learning platform |
| --- | --- | --- |
| **Entities / Domain** | Express domain concepts, invariants, and core business rules | `Course`, `Enrollment`, conditions allowing course enrollment |
| **Use Cases / Application** | Orchestrate a business goal; define needed ports | `EnrollStudent`, `CourseRepository`, `StudentDirectory` |
| **Interface Adapters** | Convert between external data and application models; implement ports | HTTP controller, Prisma repository, student API adapter |
| **Frameworks & Drivers** | Concrete runtime technologies | Express, PostgreSQL, Prisma, HTTP client, deployment configuration |

The diagram below shows **source-code dependency direction** (an arrow `A → B` means code in A is allowed to reference or import B):

```mermaid
flowchart TB
    subgraph OUT["Outer layer: frameworks and adapters"]
      UI["Express HTTP Controller"]
      DB["Prisma Enrollment Repository"]
      EXT["HTTP Student Directory Adapter"]
      ROOT["Composition Root"]
    end
    subgraph APP["Application"]
      UC["EnrollStudent Use Case"]
      PORT["Repository / Directory Ports"]
    end
    subgraph DOM["Domain"]
      ENTITY["Course / Enrollment / Business Rules"]
    end
    UI --> UC
    DB --> PORT
    EXT --> PORT
    ROOT --> UI
    ROOT --> DB
    ROOT --> EXT
    ROOT --> UC
    UC --> PORT
    UC --> ENTITY
    PORT --> ENTITY
```

At runtime, `EnrollStudent` can **call** `repository.save()`. However, the `EnrollStudent` class depends only on the `EnrollmentRepository` **interface** residing in Application, while the concrete Prisma class depends back on that interface. Thus, **runtime call direction** and **source-code dependency direction** do not necessarily coincide. This mechanism is called *Dependency Inversion*.

A good boundary has three characteristics:

1. The inside decides **what must be done and by which rules**; the outside decides **with which technology to do it**.
2. Data crossing the boundary uses types owned by the inside or simple types (strings, numbers, plain objects), carrying no external `Request` objects, ORM entities, or SDK responses.
3. The outer layer can be replaced or tested separately without causing business rules to be rewritten.

## 3. Four Important Forms of Independence

### 3.1. Independence from the UI

A use case **does not know** whether the user interacts via a button, web form, CLI command, mobile app, or scheduled job. All callers pass requests through an **input boundary** (e.g., `execute(input)`) and receive output data via an **output boundary** (a result object or an output port).

For example, the action "enroll a student in a course" can start from `POST /enrollments`, a mobile app screen, or an administrator command. The condition "the course must be open" lives in the Domain, not inside the **Enroll** button's callback. The HTTP controller merely reads and validates input shape, calls the use case, and turns the result into an HTTP response. If switching to a CLI, we replace the inbound adapter and result presentation; the use case stays intact.

A sign of violation is a use case returning `Response`, `JSX.Element`, HTTP status codes, or dialog prompts. Those details belong to UI/transport. A shared DTO can serve multiple interfaces while each presenter decides how to render it.

### 3.2. Independence from the database

Business logic needs to **read a course**, **check if an enrollment exists**, and **save an enrollment**; it does not need to know SQL tables, queries, ORMs, or the database type. Application defines repository ports in business terms; outer layers implement them with PostgreSQL, MongoDB, or another data source.

Do not let `PrismaClient`, SQL queries, or ORM entities leak into Domain or Use Cases. Adapters translate between storage records and entities. Replacing a database may still require changes to migrations, queries, transaction mechanisms, and performance tuning; **independence does not mean changing databases effortlessly**.

### 3.3. Independence from frameworks

Frameworks such as Express, NestJS, or Spring handle receiving requests, lifecycle management, routing, technical-level authentication, and infrastructure configuration. Domain and Use Cases should remain plain language objects rather than classes forced to inherit from framework `Controller`, `Repository`, or `Service` base classes.

Annotations, middleware, dependency injection containers, and framework configurations stay in adapters or the **composition root**. Consequently, swapping the router, upgrading the framework version, or running a use case from another process mainly affects outer layers. You can use a framework's DI container to wire components, as long as business code does not have to import framework tokens or decorators.

### 3.4. Independence from external services

Identity, payment, email delivery, or student-status check services are often managed by other teams or third-party providers. A use case should not know endpoints, access tokens, error formats, or return types from that service's SDK. Instead, the inside defines an **outbound port** tailored to business needs, such as `StudentDirectory.isActive(studentId)`.

The adapter translates that request into HTTP/SDK calls and normalizes the result into a `boolean` or a model the application understands. When a partner switches from REST to gRPC, or we switch to another provider, only the adapter and wiring need changing **if the required business behavior stays the same**. Timeouts, retries, circuit breakers, authentication, and provider error formatting belong at the integration boundary; the use case must still specify what to do when partner data is unavailable.

## 4. End-to-End Example: Enrolling a Student in a Course

Suppose a learning platform has these requirements:

- A student may enroll only when the course is **open** and the student account is **active**.
- A student cannot enroll twice in the same course.
- After enrolling, the system records the enrollment timestamp and returns the course ID, student ID, and that timestamp.

Course and enrollment data reside in a database; account status comes from an independent student service. Requests are triggered over HTTP but may also be invoked from a CLI.

Place the components into the following reference directory layout:

```text
src/
  domain/
    course.ts                         # Entity and business invariants
  application/
    enrollment-ports.ts               # Inner-owned abstractions
    enroll-student.ts                 # Use case
  adapters/
    inbound/http/enroll-controller.ts # HTTP -> input DTO
    outbound/db/prisma-repositories.ts
    outbound/http/student-directory.ts
  bootstrap/
    server.ts                         # Composition root
```

### 4.1. Entity protects business rules

```ts
// src/domain/course.ts
export type Enrollment = Readonly<{
  courseId: string;
  studentId: string;
  enrolledAt: Date;
}>;

export type EnrollmentRuleCode = "COURSE_CLOSED" | "STUDENT_INACTIVE";

export class EnrollmentRuleError extends Error {
  constructor(public readonly code: EnrollmentRuleCode) {
    super(code);
  }
}

export class Course {
  constructor(
    public readonly id: string,
    public readonly registrationOpen: boolean,
  ) {}

  enroll(studentId: string, studentActive: boolean, now: Date): Enrollment {
    if (!this.registrationOpen) {
      throw new EnrollmentRuleError("COURSE_CLOSED");
    }
    if (!studentActive) {
      throw new EnrollmentRuleError("STUDENT_INACTIVE");
    }
    return { courseId: this.id, studentId, enrolledAt: now };
  }
}
```

`Course` validates enrollment conditions without importing web libraries, ORMs, or HTTP SDKs. It receives the **fact** `studentActive` from outside; it does not call the student API itself. This is how a rule can still use data obtained from an external system without depending on the data-fetching technology.

### 4.2. Application defines ports and orchestrates the use case

```ts
// src/application/enrollment-ports.ts
import type { Course, Enrollment } from "../domain/course";

export interface CourseRepository {
  findById(courseId: string): Promise<Course | null>;
}

export interface EnrollmentRepository {
  exists(studentId: string, courseId: string): Promise<boolean>;
  save(enrollment: Enrollment): Promise<void>;
}

export interface StudentDirectory {
  isActive(studentId: string): Promise<boolean>;
}

export interface Clock {
  now(): Date;
}
```

```ts
// src/application/enroll-student.ts
import type { Course } from "../domain/course";
import type {
  CourseRepository, EnrollmentRepository, StudentDirectory, Clock,
} from "./enrollment-ports";

export type EnrollmentRequestCode =
  | "INVALID_INPUT" | "COURSE_NOT_FOUND" | "ALREADY_ENROLLED";

export class EnrollmentRequestError extends Error {
  constructor(public readonly code: EnrollmentRequestCode) {
    super(code);
  }
}

export type EnrollStudentInput = { studentId: string; courseId: string };
export type EnrollStudentOutput = {
  studentId: string;
  courseId: string;
  enrolledAt: string;
};

export class EnrollStudent {
  constructor(
    private readonly courses: CourseRepository,
    private readonly enrollments: EnrollmentRepository,
    private readonly students: StudentDirectory,
    private readonly clock: Clock,
  ) {}

  async execute(input: EnrollStudentInput): Promise<EnrollStudentOutput> {
    if (
      typeof input.studentId !== "string" || !input.studentId.trim() ||
      typeof input.courseId !== "string" || !input.courseId.trim()
    ) {
      throw new EnrollmentRequestError("INVALID_INPUT");
    }

    const course: Course | null = await this.courses.findById(input.courseId);
    if (!course) throw new EnrollmentRequestError("COURSE_NOT_FOUND");

    if (await this.enrollments.exists(input.studentId, input.courseId)) {
      throw new EnrollmentRequestError("ALREADY_ENROLLED");
    }

    const studentActive = await this.students.isActive(input.studentId);
    const enrollment = course.enroll(input.studentId, studentActive, this.clock.now());
    await this.enrollments.save(enrollment);

    return {
      studentId: enrollment.studentId,
      courseId: enrollment.courseId,
      enrolledAt: enrollment.enrolledAt.toISOString(),
    };
  }
}
```

Here, `EnrollStudent` depends on four **ports** defined by Application, along with the entity in Domain. The code contains no `fetch`, SQL statements, `Request` objects, or SDK calls. Deciding whether an enrollment request is valid happens inside, while fetching and persisting data are delegated to adapters.

Note: checking `exists()` then calling `save()` does not prevent duplicate enrollments when **two requests run concurrently**. A production implementation needs a unique constraint such as `(student_id, course_id)`, and the adapter must translate constraint-violation errors into the corresponding application error. If a use case is more complex, a transaction/Unit of Work port may be needed to protect atomicity. The rule stays owned by the application, while ensuring consistency is coordinated with infrastructure.

### 4.3. Database adapters implement ports

Simple example with Prisma; `course` and `enrollment` are models defined in the Prisma schema, where `enrollment` has a composite unique key on `studentId` and `courseId`:

```ts
// src/adapters/outbound/db/prisma-repositories.ts
import type { PrismaClient } from "@prisma/client";
import { Course } from "../../../domain/course";
import type { Enrollment } from "../../../domain/course";
import type {
  CourseRepository, EnrollmentRepository,
} from "../../../application/enrollment-ports";

export class PrismaCourseRepository implements CourseRepository {
  constructor(private readonly prisma: PrismaClient) {}

  async findById(courseId: string): Promise<Course | null> {
    const row = await this.prisma.course.findUnique({ where: { id: courseId } });
    return row ? new Course(row.id, row.registrationOpen) : null;
  }
}

export class PrismaEnrollmentRepository implements EnrollmentRepository {
  constructor(private readonly prisma: PrismaClient) {}

  async exists(studentId: string, courseId: string): Promise<boolean> {
    const row = await this.prisma.enrollment.findUnique({
      where: { studentId_courseId: { studentId, courseId } },
    });
    return row !== null;
  }

  async save(enrollment: Enrollment): Promise<void> {
    await this.prisma.enrollment.create({
      data: {
        studentId: enrollment.studentId,
        courseId: enrollment.courseId,
        enrolledAt: enrollment.enrolledAt,
      },
    });
    // In production: map unique-constraint errors to ALREADY_ENROLLED.
  }
}
```

The adapter knows Prisma and persistence structures. Domain and Application know neither. If switching to another database driver, we re-implement `CourseRepository` and `EnrollmentRepository`, and handle transactions and storage errors appropriately for the new technology.

### 4.4. External service adapter hides API and SDK details

```ts
// src/adapters/outbound/http/student-directory.ts
import type { StudentDirectory } from "../../../application/enrollment-ports";

export class HttpStudentDirectory implements StudentDirectory {
  constructor(
    private readonly baseUrl: string,
    private readonly http: typeof fetch,
  ) {}

  async isActive(studentId: string): Promise<boolean> {
    const response = await this.http(
      `${this.baseUrl}/students/${encodeURIComponent(studentId)}/status`,
    );
    if (!response.ok) throw new Error("STUDENT_DIRECTORY_UNAVAILABLE");

    const body: unknown = await response.json();
    if (
      typeof body !== "object" || body === null ||
      !("active" in body) || typeof body.active !== "boolean"
    ) {
      throw new Error("STUDENT_DIRECTORY_INVALID_RESPONSE");
    }
    return body.active;
  }
}
```

`active` is external data, validated by the adapter and normalized to the `boolean` contract. API paths, `fetch`, timeouts, authentication, and retry policies stay in the outer layer. A new gRPC service or SDK only requires another adapter implementing `StudentDirectory`.

Distinguish two states clearly: **inactive account** is a business fact (`false`) that Domain can use to reject enrollment; **unresponsive service / malformed response** is an integration failure and must not silently become `false`. In a real product, timeouts, bounded retry policies, and deliberate error mapping should exist so users are not misled into thinking their accounts are locked.

### 4.5. Inbound adapter and composition root

The HTTP controller converts the Express request into an input DTO, calls the use case, and maps the result back to HTTP. The snippet below illustrates the core; error-handling middleware maps application error codes to HTTP statuses, while integration errors are logged and return an appropriate response.

```ts
// src/adapters/inbound/http/enroll-controller.ts
import type { Request, Response, NextFunction } from "express";
import type { EnrollStudent } from "../../../application/enroll-student";

export function enrollController(useCase: EnrollStudent) {
  return async (req: Request, res: Response, next: NextFunction) => {
    if (
      typeof req.body?.studentId !== "string" ||
      typeof req.body?.courseId !== "string"
    ) {
      res.status(400).json({ code: "INVALID_INPUT" });
      return;
    }

    try {
      const result = await useCase.execute({
        studentId: req.body.studentId,
        courseId: req.body.courseId,
      });
      res.status(201).json(result);
    } catch (error) {
      next(error);
    }
  };
}
```

Only the **composition root** knows concrete implementations and wires them together. Abridged example (omitting imports and middleware to highlight assembly):

```ts
// src/bootstrap/server.ts (illustrative initialization snippet)
const prisma = new PrismaClient();
const studentApi = process.env.STUDENT_API_URL;
if (!studentApi) throw new Error("Missing STUDENT_API_URL");

const useCase = new EnrollStudent(
  new PrismaCourseRepository(prisma),
  new PrismaEnrollmentRepository(prisma),
  new HttpStudentDirectory(studentApi, fetch),
  { now: () => new Date() },
);

app.post("/enrollments", enrollController(useCase));
```

The example shows **dependency injection**: the use case object receives components fulfilling its interfaces rather than instantiating `PrismaClient` or `HttpStudentDirectory` itself. Dependency injection is **how dependencies are supplied**; Dependency Inversion is **the design rule for dependency direction**. The two concepts support each other but are not synonymous.

If replacing Express with Fastify, write a new controller and update the route registration in the composition root. If migrating to another database, write new repository adapters. If the partner changes protocols, write a new `StudentDirectory` adapter. In all three cases, `Course` and `EnrollStudent` do not need to know the new technology names.

## 5. Tests Proving Independence

A meaningful test instantiates the use case with simple **fakes** without starting a web server, connecting to a database, or calling the student service. The example below uses Vitest syntax; the testing library appears only in test code.

```ts
import { describe, expect, it } from "vitest";
import { Course } from "../src/domain/course";
import { EnrollStudent } from "../src/application/enroll-student";
import type { Enrollment } from "../src/domain/course";

describe("EnrollStudent", () => {
  it("enrolls an active student into an open course", async () => {
    const saved: Enrollment[] = [];
    const fixedTime = new Date("2026-01-15T10:00:00.000Z");

    const useCase = new EnrollStudent(
      { findById: async () => new Course("course-1", true) },
      {
        exists: async () => false,
        save: async (value) => { saved.push(value); },
      },
      { isActive: async () => true },
      { now: () => fixedTime },
    );

    const output = await useCase.execute({
      courseId: "course-1", studentId: "student-1",
    });

    expect(output).toEqual({
      courseId: "course-1",
      studentId: "student-1",
      enrolledAt: "2026-01-15T10:00:00.000Z",
    });
    expect(saved[0]?.courseId).toBe("course-1");
  });
});
```

Business test cases should be added for: closed course, inactive account, non-existent course, duplicate enrollment, and invalid input. Separate **adapter** tests verify ORM record → Domain mapping, unique-constraint errors, API authentication, error responses, and timeouts. **Integration** tests use real databases/services or controlled environments to verify transactions, contracts, and concurrent execution conditions.

A use case passing with fakes is good evidence of source-code independence, yet **does not prove adapters implement contracts properly**. Therefore, unit and integration tests complement each other.

## 6. Recognizing and Fixing Dependency Rule Violations

| Sign in code | Problem | How to fix |
| --- | --- | --- |
| `EnrollStudent` imports `PrismaClient` or runs SQL directly | Use case is coupled to storage details | Declare repository ports in Application; implement in DB adapters |
| `Course` accepts `Express.Request` or returns `Response` | Domain is coupled to UI/HTTP | Pass pure business values and return business results or errors |
| Use case calls `fetch('https://provider/...')` itself | Business logic is coupled to external endpoints and protocols | Create an outbound port around business needs; keep HTTP client in adapter |
| Open-course check lives in controller | Switching UI risks omitting the rule | Move the check to Entity or Use Case depending on rule scope |
| Domain accepts `Prisma.Course` or SDK DTOs | External data types cross the boundary | Use mappers in adapters to produce inner-owned entities/DTOs |
| Application imports `adapters/*` modules | Dependency arrow points outward | Move implementation selection to the composition root |
| Business interface lives in a driver/SDK-only package | Core must import an outer package to use its own port | Place abstractions in Domain/Application depending on who needs them |

Import rules can be enforced with ESLint boundaries, dependency-cruiser, or an equivalent dependency-analysis tool. Example policies to protect:

```text
domain       -> no imports from application, adapters, bootstrap, frameworks
application  -> may import domain; no imports from adapters, bootstrap, ORM/HTTP SDKs
adapters     -> may import application/domain and infrastructure libraries
bootstrap    -> may assemble all layers
```

Beyond automated checks, during pull request reviews ask: "If we change provider or framework tomorrow, do we have to edit the class containing business rules?" If yes, revisit boundary placement. Even so, do not create pointless interfaces for every class: abstract only at **real boundaries with external dependencies or variations needing testing/substitution**.

## 7. Scope of Independence and Practical Trade-offs

| Change | Typically must change | Ideally stays unchanged |
| --- | --- | --- |
| Web → mobile/CLI | Inbound adapter, presenter, auth/display mechanisms | Entities, use cases, outbound ports |
| PostgreSQL → another storage system | Repository adapter, schema/migrations, transactions, ops | Validation rules and business storage contracts |
| Express → another web framework | Routes/controllers, middleware, composition root | Use cases, domain models |
| Student REST API → SDK/gRPC | `StudentDirectory` adapter, configuration, technical error handling | `isActive()` contract and student-status evaluation rules |

Important limitations to keep in mind:

- **Business requirement changes require changing the core.** If the enrollment rule changes from "active account only" to "also check tuition status," the use case and possibly entities/ports need updating. Clean Architecture does not guarantee business rules never change.
- **Consistency and transactions cannot be ignored.** Multi-step writes must define transaction boundaries, idempotency, and race-condition guards. When emitting events or sending emails after writes, consider outbox/eventual consistency to avoid lost notifications or half-completed actions.
- **Runtime dependencies still exist.** If the DB or external service is unreachable, the feature can still fail; independence enables swapping/mocking connections and controlling failure impact, not eliminating failures.
- **An adapter may need to understand both sides of a boundary.** For example, the Prisma adapter knows both `Enrollment` and database models. That is expected because the adapter translates between them, as long as the inside does not depend back on the adapter.
- **Not every small system needs many packages.** You can start with folders and simple import rules, splitting into packages/processes only when genuinely needed. Value lies in dependency direction, not in layer or file counts.

## 8. How to Apply When Refactoring an Existing System

A safe path is picking **one business flow with a clear start and finish**, such as course enrollment:

1. **Identify policy:** list the business conditions and decisions that must remain unchanged when swapping UI/DB/providers.
2. **Extract entities and use cases:** move rules out of controllers, ORM callbacks, and SDK wrappers; describe inputs/outputs using application-owned data.
3. **Define ports:** specify what the use case needs to read, write, or query in business terms. Place ports on the inside and implement adapters on the outside.
4. **Wire at the composition root:** inject concrete implementations via constructors/factories; keep technology configuration, secrets, and lifecycles in outer layers.
5. **Verify before and after changes:** run unit tests with fakes, integration tests for adapters, inspect the dependency graph, and try swapping an adapter to confirm the boundary genuinely works.

**Definition of done:** a Domain or Use Case class can be imported and tested without starting Express, creating a Prisma client, or calling the student API; repository/service adapters can be swapped with fakes without modifying a single line in the use case; source code contains no dependencies pointing from inner layers to outer layers.

## 9. Self-Check

1. A controller checks "course is open" before calling `EnrollStudent`. Why is this design prone to bugs when adding a CLI or another API?
2. The use case calls `StudentDirectory.isActive()`, while `HttpStudentDirectory` implements that interface. How do **runtime call direction** and **source-code dependency direction** differ?
3. If switching from PostgreSQL to MongoDB forces edits inside the use case to use a Mongo-specific query, which boundary has been violated?
4. Why are `exists()` then `save()` insufficient to prevent duplicate enrollments when concurrent requests arrive? How does this problem relate to ports and adapters?
5. When the student-status service times out, why should `isActive()` not default to `false`? At which layer should this case be represented and handled?

**Key takeaway:** Clean Architecture protects business policies by letting **Domain and Use Cases own rules and required abstractions**; the UI, databases, frameworks, and external services participate solely through adapters wired to the core at the composition root. The **Dependency Rule** is the primary standard for telling whether that independence is real in source code or merely folder naming.
