# Designing Parameters and Outcomes Around Business Meaning Instead of Infrastructure APIs

## 1. Why Boundary Contracts Determine Architectural Quality

Suppose a learning platform has a course enrollment feature. Today, learners submit requests over HTTP; tomorrow, the operations team wants to support a CLI, a mobile app, or an automated background job. If the use case directly accepts `Express.Request`, uses `PrismaClient` to save, and returns `Express.Response`, the enrollment policy becomes locked to a specific communication channel and technology stack.

An alternative design has the use case receive the **enrollment intent**:

- Who is making the request?
- Which learner wants to enroll in which course?
- Which business outcomes must be reported: newly created, already exists, unauthorized, course closed, or data changed concurrently?

Meanwhile, the outer layers handle receiving JSON, querying SQL tables, calling external APIs, or translating outcomes into HTTP status codes.

That is the purpose of **Input Ports and Output Ports** in Clean Architecture: creating **contracts that express the needs of the inner layers**, rather than letting outer infrastructure dictate how the core thinks about the business.

This lesson belongs to the **Input and Output Ports** chapter in the module on applying Clean Architecture to separate policy from UI, databases, and frameworks via the **Dependency Rule**. Specific goals:

1. Distinguish input ports, outbound/output ports, and output boundaries/presenters.
2. Design requests/commands and results around business actions, facts, and states.
3. Prevent HTTP, ORM, SQL, SDK, or broker types from leaking into use-case contracts.
4. Place interfaces on the consumer side so source-code dependencies point inward.
5. Turn errors, authorization, timing, and concurrency into testable contracts.
6. Build HTTP, persistence, and presenter adapters based on those contracts.

This lesson uses TypeScript for illustration. Class names, data types, and enrollment rules are **examples**, not assumed to be the universal policy of every learning platform.

## 2. Clarifying Terminology: Multiple Ways "Output Port" Is Used

Across Clean Architecture, Hexagonal Architecture, and Ports and Adapters literature, terminology varies. Establish consistent usage before drawing diagrams.

### 2.1. Input Port (Inbound Port)

An **input port** is an application-side contract exposed for outer actors to **request execution of a use case**. It describes a business-meaningful operation, its inputs, and its result type.

~~~typescript
export interface SubmitEnrollmentInputPort {
  execute(command: SubmitEnrollmentCommand): Promise<SubmitEnrollmentResult>;
}
~~~

An HTTP controller, CLI adapter, or message handler is an **input adapter**: it translates data from an external protocol into a `SubmitEnrollmentCommand` and invokes the use case.

It is not mandatory to create a separate input interface for every use case. In a small TypeScript application, a `SubmitEnrollment` class with an `execute` method can already be a sufficiently clear input contract; an interface becomes useful when publishing module APIs, swapping implementations, or enforcing consistent boundary testing.

### 2.2. Output Port as "Outbound Port"

In Ports and Adapters, **output port** usually refers to a contract the use case uses to **request a capability from the outside world**: finding a course, recording an enrollment, reading the clock, calling a payment service.

~~~typescript
export interface EnrollmentRegistrar {
  registerOnce(input: RegisterEnrollment): Promise<RegisterOutcome>;
}
~~~

The use case **owns the need**, and the database adapter **implements** the contract. This is dependency inversion: the core does not import `PrismaClient`, `PostgresEnrollmentRegistrar`, or SQL syntax.

### 2.3. Output Boundary as "Result Presentation Port"

In Clean Architecture's interactor–presenter model, an **output boundary** is an interface called by the use case to **pass a response model to a presenter**. The presenter turns the result into a view model, HTTP response, or CLI output.

~~~typescript
export interface SubmitEnrollmentOutputBoundary {
  present(result: SubmitEnrollmentResult): void;
}
~~~

This is **one way to organize presentation flow**, not a mandatory condition for a use case to follow Clean Architecture. Another completely valid design is having `execute()` **return a pure result**, and then having the input adapter invoke a presenter to map that result to the protocol.

**Terminology conclusion:** in this lesson, we explicitly say **inbound input port**, **outbound gateway port**, and **presentation output boundary** when distinction is needed. Never assume every interface named `OutputPort` carries the same responsibility.

| Concept | Who calls it? | What does it express? | Related adapter |
| --- | --- | --- | --- |
| Input port | Controller, CLI, job | "Please perform business goal X" | Inbound adapter |
| Outbound gateway port | Use case | "I need to read/write/invoke capability Y" | Persistence/API adapter |
| Presentation output boundary | Use case (in presenter variant) | "Please present outcome Z" | Presenter/output adapter |
| Directly returned result | Use case returns to caller | "The action produced business outcome Z" | Caller/presenter converts |

The diagram below illustrates how **the application owns the contracts** while adapters handle specific technologies. Solid arrows show high-level interaction/dependency; dashed arrows indicate adapters implementing interfaces.

~~~mermaid
flowchart LR
    IN["HTTP / CLI<br/>Inbound adapter"] -->|"command"| UC["SubmitEnrollment<br/>Input port / Use case"]
    UC -->|"policy"| DOMAIN["Domain model / Policy"]
    UC -->|"calls capability"| OUT["EnrollmentRegistrar<br/>Outbound port"]
    ADAPTER["Persistence adapter"] -.->|"implements"| OUT
    ADAPTER --> DB[("Database")]
    UC -->|"application result"| PRES["Presenter / Output boundary"]
    PRES --> UI["HTTP / CLI response"]
~~~

Note: in the result-returning variant, the presenter receives the result on the caller side; in the output-boundary variant, the use case invokes the presenter through an application-owned interface. Both keep the domain independent of UI and database.

## 3. Contracts Should Stick to Business Language

Compare these two interfaces:

~~~typescript
// Avoid: contract mixes technology with business logic.
interface EnrollmentProcess {
  process(request: Express.Request): Promise<Prisma.Enrollment>;
}

// Prefer: contract expresses the intent and outcomes of a use case.
interface SubmitEnrollmentInputPort {
  execute(command: SubmitEnrollmentCommand): Promise<SubmitEnrollmentResult>;
}
~~~

The first interface forces the use case to know about Express and the ORM. Changing the UI or database can force changing the contract even when enrollment policy stays identical. The second interface neither knows whether the request arrived via HTTP or CLI nor leaks database records.

A good contract answers four questions:

1. **Intent:** what does the actor want to do? E.g., `SubmitEnrollment` instead of `processRow`.
2. **Facts:** what minimal business data is required? E.g., learner, course, authenticated actor.
3. **Guarantees:** what does a successful operation mean? E.g., a new enrollment was created, or an enrollment already exists per policy.
4. **Outcome branches:** why might it be rejected? E.g., unauthorized, course not open, version conflict.

Do not confuse **domain naming** with verbose naming: `insertRow` is still database terminology even if its parameter is `courseId`. Conversely, `registerOnce` states a **business guarantee of deduplication**, whether implemented via SQL, NoSQL, or an API.

## 4. Start from Scenarios Rather Than Method Signatures

Suppose the illustrative policy for `SubmitEnrollment` is:

- An authenticated learner can only self-enroll their own account in the self-service flow.
- The course must exist, be published, and still accept enrollments.
- Each learner–course pair has at most one enrollment under current policy.
- If the course changes during processing, do not silently write based on stale state.
- Failure to send a notification email must not roll back a successfully persisted enrollment.

From these rules, identify **inputs** and **outputs**:

| Business question | Required field/contract | What not to substitute |
| --- | --- | --- |
| Who is requesting? | `actorId` from authentication mechanism | Entire `Request`, or self-reported `userId` from body |
| Which learner? | `studentId`, meaningful and validated | `req.params.id` |
| Which course? | `courseId` or `CourseId` value object | ORM record of Course |
| Did this action complete? | `created`, `already-enrolled` | Meaningless boolean `true` |
| Why was it rejected? | `not-authorized`, `course-not-open` | HTTP 403/409 inside the domain |
| Could data contention occur? | `conflict` with business reason | Raw database driver exception |

Define **observable outcomes** before choosing a return type. If users need to know whether they were "just enrolled or already enrolled", `{ ok: true }` cannot distinguish new creation from an already-existing record.

## 5. Designing Input Models Around Business Intent

### 5.1. One Command for One Goal

~~~typescript
// application/enrollment/contracts.ts
export type SubmitEnrollmentCommand = Readonly<{
  actorId: string;
  studentId: string;
  courseId: string;
}>;
~~~

A small input type does not mean "underpowered". It captures **the minimum facts the use case genuinely needs**, independent of `Headers`, `Cookies`, `HttpContext`, SQL connections, or tracing spans.

The source of `actorId` is the **trusted authentication context** from the inbound adapter. The use case still performs **authorization** per policy: never assume that just because the controller authenticated the user, the learner is allowed to act on any `studentId`.

### 5.2. Optional Fields Must Carry Explicit Meaning

If the system needs safe retries, you can add a field like `submissionKey` or `idempotencyKey`. First, answer:

- Who generates the key and what is its uniqueness scope?
- How long is the key valid?
- What happens if the same key is sent again with a different payload?
- How does an enrollment already existing by **business rule** differ from replaying **the same request**?

Never add `idempotencyKey?: string` and assume the database or broker automatically provides idempotency. It is a **contract with semantics** that must be explicitly implemented by the use case/adapter.

### 5.3. Do Not Use the Raw API Request as the Input Model

~~~typescript
// Anti-pattern: use case coupled to Express and HTTP structure.
async function execute(req: Express.Request) {
  const studentId = req.body.studentId;
  const courseId = req.params.courseId;
  const actorId = req.user?.id;
  // ...
}
~~~

With this design, a background job wanting to enroll would have to fake an Express object. That signals the contract is on the wrong side of the boundary.

Instead, the inbound adapter translates the protocol into a command. When switching from `POST /courses/:id/enrollments` to GraphQL, the use case stays untouched if business semantics stay the same.

### 5.4. Using Value Objects in the Right Place

If `CourseId` and `StudentId` have their own invariants, the input port can accept value objects constructed from validated data. Or the use case can accept plain strings and construct value objects internally.

Both choices can make sense:

- **Command accepts plain primitives:** convenient for multiple entry points, though the use case must validate domain rules before use.
- **Command accepts domain value objects:** compiler helps prevent swapping student IDs and course IDs, though adapters must construct valid values.

Either way, never treat `as CourseId` on raw JSON as runtime validation. Value objects must be constructed via factories/constructors that enforce invariants.

## 6. Avoid Technical DTOs and "All-Purpose Action" DTOs

A single type merging multiple goals often creates nonsensical combinations:

~~~typescript
// Anti-pattern: input mixes unrelated behaviors.
type EnrollmentAction = {
  action: "submit" | "approve" | "reject" | "cancel";
  courseId?: string;
  studentId?: string;
  enrollmentId?: string;
  approvedBy?: string;
  rejectReason?: string;
  cancelReason?: string;
};
~~~

Callers could send `action: "approve"` without `enrollmentId` while passing `cancelReason`. The use case then needs huge branching, authorization, and validation logic that is no longer clear from the signature.

Dedicated commands are easier to verify:

~~~typescript
type SubmitEnrollmentCommand = Readonly<{
  actorId: string;
  studentId: string;
  courseId: string;
}>;

type ApproveEnrollmentCommand = Readonly<{
  actorId: string;
  enrollmentId: string;
}>;

type CancelEnrollmentCommand = Readonly<{
  actorId: string;
  enrollmentId: string;
  reason: string;
}>;
~~~

There is no rigid rule that every HTTP endpoint gets one command. Separation stems from **intent, permissions, preconditions, and outcome states** of the business domain.

### Technical DTOs Belong in Adapters

| Data type | Appropriate home | Should it enter the input port? |
| --- | --- | --- |
| `Express.Request`, `FastifyRequest` | HTTP adapter | No |
| Public-schema GraphQL resolver args | GraphQL adapter | Map to command |
| `Prisma.EnrollmentCreateInput` | Persistence adapter | No |
| `SQLTransaction`, `DbConnection` | Adapter/technical unit of work | No |
| `SubmitEnrollmentCommand` | Application/input port | Yes |
| `CourseId` value object | Domain/application | Possible |
| Authenticated `actorId` | Command/application | Yes, from a trusted source |
| `correlationId` | Boundary/observability | Include only if the use case genuinely needs it, not by default |

Stuffing a giant `context` object containing request, logger, database client, and config into a command merely **hides dependencies** rather than removing them.

## 7. Designing Result Models to Express All Meaningful Outcomes

Returning a boolean from `execute` is usually too impoverished:

~~~typescript
async execute(command: SubmitEnrollmentCommand): Promise<boolean> {
  // Could false mean: course not found, unauthorized,
  // course closed, or write conflict?
  return false;
}
~~~

When a workflow has multiple outcomes, a TypeScript **discriminated union** makes results explicit and lets the compiler check branches:

~~~typescript
// application/enrollment/contracts.ts
export type SubmitEnrollmentResult =
  | { kind: "created"; enrollmentId: string }
  | { kind: "already-enrolled"; enrollmentId: string }
  | { kind: "course-not-found" }
  | { kind: "not-authorized" }
  | {
      kind: "course-not-open";
      reason: "NOT_PUBLISHED" | "DEADLINE_PASSED";
    }
  | {
      kind: "conflict";
      reason: "COURSE_CHANGED";
    };

export interface SubmitEnrollmentInputPort {
  execute(command: SubmitEnrollmentCommand): Promise<SubmitEnrollmentResult>;
}
~~~

With this result:

- `created` states **a new enrollment was successfully persisted**.
- `already-enrolled` states **a record already existed under policy**, and nothing new was created.
- `course-not-found` means there is no target course to process.
- `not-authorized` means the actor lacks permission.
- `course-not-open` distinguishes unpublished courses from past deadlines.
- `conflict` indicates the evaluation is no longer valid against the data version at write time.

There are no HTTP status codes, ORM exceptions, provider JSON bodies, or `AxiosResponse` objects. This is **an application outcome in business terms**; the presenter decides how to render it.

### 7.1. Valid Outcomes Differ from System Failures

An enrollment disallowed because a course is unpublished can be an **expected business outcome**, not necessarily an exception in the application layer. By contrast, losing the database connection or hitting a programming bug is generally not a business outcome.

One practical convention:

| Category | Example | Where to express? |
| --- | --- | --- |
| Success | `created`, `already-enrolled` | Result |
| Policy rejection | `course-not-open`, `not-authorized` | Result or meaningful domain error |
| Expected conflict | `conflict` | Result |
| Malformed raw input | Body not an object, wrong ID type | Validation in adapter/factory |
| Infrastructure unavailable | Connection timeout, broker error | Categorized adapter/application error; never turn into "course closed" |
| Programming bug | Unexpected null, assertion failure | Monitored exception; never swallow into boolean |

There is no mandatory dogma that "every failure must return Result" or "every failure must throw". What matters is **intentional classification** and keeping technology outside the boundary.

### 7.2. Exhaustive Mapping for Results

~~~typescript
function assertNever(value: never): never {
  throw new Error("UNHANDLED_RESULT: " + String(value));
}

function summarize(result: SubmitEnrollmentResult): string {
  switch (result.kind) {
    case "created":
      return "Created enrollment " + result.enrollmentId;
    case "already-enrolled":
      return "Enrollment already exists";
    case "course-not-found":
      return "Course not found";
    case "not-authorized":
      return "Not authorized";
    case "course-not-open":
      return "Course is not accepting enrollments";
    case "conflict":
      return "Data has changed";
    default:
      return assertNever(result);
  }
}
~~~

The code shown here illustrates an exhaustive `switch`; actual UI strings belong in the presenter. When adding a new result variant and forgetting to update the `switch`, TypeScript flags the missing branch if types are declared accurately and not cast to `any`.

## 8. Port Signatures Should Reflect Guarantees, Not Just Parameters

Examine two outbound ports:

~~~typescript
// Ambiguous: save what, and what if it duplicates?
interface GenericRepository {
  save(data: Record<string, unknown>): Promise<boolean>;
}

// Clear use-case requirement.
interface EnrollmentRegistrar {
  registerOnce(input: {
    studentId: string;
    courseId: string;
    expectedCourseRevision: number;
  }): Promise<
    | { kind: "created"; enrollmentId: string }
    | { kind: "already-enrolled"; enrollmentId: string }
    | { kind: "course-changed" }
  >;
}
~~~

In the second interface:

- `registerOnce` expresses that the write must prevent duplicate creation.
- `expectedCourseRevision` expresses that the use case refuses to write against stale Course data.
- The result states precisely whether the enrollment was created, already existed, or the course changed.
- There are no SQL transactions, table names, `INSERT ... ON CONFLICT`, or vendor SDKs.

What is described must **be enforced and tested by the adapter**. Naming a method `registerOnce` does not magically create atomicity. If Course and Enrollment live in separate services without a shared transaction, the version check also needs a real consistency mechanism rather than merely comparing a number read earlier.

### What Data Should Be Returned After a Write?

Do not return the entire database record by default. For `SubmitEnrollment`, callers need `enrollmentId` and the outcome kind—not `created_at`, `internal_version`, foreign keys, ORM metadata, or unrelated audit columns.

If the business needs an effective date or current status for display, add **business-meaningful properties** to the result. The goal is **enough data to take the next step**, not returning everything just because the database happens to have it.

## 9. Designing Outbound Ports Around the Consumer's Needs

Suppose `SubmitEnrollment` needs to:

1. Read the course.
2. Obtain the system timestamp.
3. Persist the enrollment with consistency guarantees.

Ports can be defined in the application layer:

~~~typescript
// application/enrollment/ports.ts
export type CourseForEnrollment = Readonly<{
  id: string;
  publicationStatus: "DRAFT" | "PUBLISHED" | "ARCHIVED";
  enrollmentClosesAtMs: number;
  revision: number;
}>;

export interface CourseCatalog {
  findForEnrollment(courseId: string):
    Promise<CourseForEnrollment | null>;
}

export interface Clock {
  nowMs(): number;
}

export type RegisterEnrollment = Readonly<{
  studentId: string;
  courseId: string;
  expectedCourseRevision: number;
}>;

export type RegisterOutcome =
  | { kind: "created"; enrollmentId: string }
  | { kind: "already-enrolled"; enrollmentId: string }
  | { kind: "course-changed" };

export interface EnrollmentRegistrar {
  registerOnce(input: RegisterEnrollment): Promise<RegisterOutcome>;
}
~~~

The contract `CourseCatalog.findForEnrollment` **is not** `prisma.course.findUnique(args)`, even if the outer adapter uses Prisma to implement it. It returns a minimal snapshot required by the use case and domain policy.

Naming it `CourseForEnrollment` communicates intent. In a full domain design, the snapshot can be replaced with a `Course` entity/value object, though materializing a massive aggregate is not required when the use case needs only a few facts. What matters is **never returning a raw ORM model as the application's stable contract**.

### 9.1. Where Should Ports Live?

For outbound ports, place the interface where **the capability is needed**: in the application/use-case layer or the appropriate inner domain layer. Adapters in outer layers import and implement the port. This is Dependency Inversion applied to the Dependency Rule.

- Application → `CourseCatalog` interface: valid.
- `PostgresCourseCatalog` → `CourseCatalog` interface: valid.
- Application → concrete `PostgresCourseCatalog` class: invalid if keeping dependencies pointed inward.
- Domain → `PrismaClient`: invalid for isolating policy from infrastructure.

Do not place all interfaces in an `infrastructure/interfaces` package and force application to import it. Regardless of calling them "interfaces", **ownership location and import direction** still determine dependency direction.

### 9.2. Interfaces Are Typically Narrow Needs, Not SDK Mirrors

A single adapter can implement multiple narrow ports belonging to different use cases. There is no need for a `GenericRepository<T>` with `findAll`, `deleteWhere`, and `transaction` if the use case does not need those operations.

A narrow contract like `findForEnrollment` lets you swap implementations without affecting features outside enrollment's scope.

### 9.3. `Promise` Does Not Mean "Infrastructure Dependency"

A use case can use `Promise` to await asynchronous data because that is a TypeScript execution primitive, not equivalent to passing `AxiosResponse`. The port still models domain data and errors.

Nevertheless, network calls also involve timeouts, uncertain states, and retries. These guarantees must be specified in the contract or adapter rather than hidden behind a generic `Promise<boolean>`.

## 10. Domain Policy Between Input and Output

Ports do not replace the domain. Application orchestrates; domain evaluates rules.

~~~typescript
// domain/enrollment-policy.ts
export type Availability =
  | { kind: "open" }
  | {
      kind: "closed";
      reason: "NOT_PUBLISHED" | "DEADLINE_PASSED";
    };

export function evaluateEnrollmentAvailability(
  course: Readonly<{
    publicationStatus: "DRAFT" | "PUBLISHED" | "ARCHIVED";
    enrollmentClosesAtMs: number;
  }>,
  nowMs: number
): Availability {
  if (!Number.isSafeInteger(nowMs)) {
    throw new Error("INVALID_TIME");
  }
  if (course.publicationStatus !== "PUBLISHED") {
    return { kind: "closed", reason: "NOT_PUBLISHED" };
  }
  return nowMs <= course.enrollmentClosesAtMs
    ? { kind: "open" }
    : { kind: "closed", reason: "DEADLINE_PASSED" };
}
~~~

**Dependency Rule point:** the domain file does not import the application's `CourseForEnrollment` type. It accepts facts via an independent structural type declared directly in its signature; the application passes data obtained from the port into the domain function. Dependency direction thus runs from application into domain, not the reverse.

The sample policy specifies "enrollment is still allowed exactly at the deadline timestamp". If the product requires otherwise, adjust the guard per business decision; never let comparison operators arise from SQL or HTTP quirks.

**Design note:** an instructional article should not contain bad imports right in sample code, as readers may copy it verbatim. In real code, the domain file contains only domain functions and domain types. Policy input can be a domain value object `CourseEnrollmentPolicyFacts`; the use case maps the port snapshot into that type.

## 11. Complete Use-Case Example Following Input and Output Semantics

With the contracts above, the use case knows nothing about HTTP, SQL, or browsers.

~~~typescript
// application/enrollment/submit-enrollment.ts
import {
  CourseCatalog,
  Clock,
  EnrollmentRegistrar
} from "./ports";
import {
  evaluateEnrollmentAvailability
} from "../../domain/enrollment-policy";
import type {
  SubmitEnrollmentCommand,
  SubmitEnrollmentResult,
  SubmitEnrollmentInputPort
} from "./contracts";

export class SubmitEnrollment implements SubmitEnrollmentInputPort {
  constructor(
    private readonly courses: CourseCatalog,
    private readonly registrar: EnrollmentRegistrar,
    private readonly clock: Clock
  ) {}

  async execute(
    command: SubmitEnrollmentCommand
  ): Promise<SubmitEnrollmentResult> {
    if (
      !command.actorId.trim() ||
      !command.studentId.trim() ||
      !command.courseId.trim()
    ) {
      throw new Error("INVALID_INPUT");
    }

    // Self-service flow policy: self-enrollment only.
    if (command.actorId !== command.studentId) {
      return { kind: "not-authorized" };
    }

    const course = await this.courses.findForEnrollment(command.courseId);
    if (!course) {
      return { kind: "course-not-found" };
    }

    const availability = evaluateEnrollmentAvailability(
      course,
      this.clock.nowMs()
    );

    if (availability.kind === "closed") {
      return {
        kind: "course-not-open",
        reason: availability.reason
      };
    }

    const written = await this.registrar.registerOnce({
      studentId: command.studentId,
      courseId: course.id,
      expectedCourseRevision: course.revision
    });

    switch (written.kind) {
      case "created":
        return {
          kind: "created",
          enrollmentId: written.enrollmentId
        };
      case "already-enrolled":
        return {
          kind: "already-enrolled",
          enrollmentId: written.enrollmentId
        };
      case "course-changed":
        return { kind: "conflict", reason: "COURSE_CHANGED" };
    }
  }
}
~~~

In this code:

- Input `SubmitEnrollmentCommand` carries **business intent**, not an HTTP request.
- Domain policy evaluates course availability based on **facts** and the supplied timestamp.
- Outbound `CourseCatalog` and `EnrollmentRegistrar` express application needs.
- Result `SubmitEnrollmentResult` expresses **outcomes in business terms**, not HTTP status codes.
- Application imports no database implementations or frameworks.

**Trust boundary warning:** `actorId` must be populated by the inbound authentication adapter from a verified session/token, never taken arbitrarily from the request body. If multiple adapters exist, all must uphold this same trust principle.

**Consistency warning:** returning `created` is accurate only if the adapter actually persisted the record successfully. A `registerOnce` port must enforce course revision and unique constraints consistently. If a course can close as time passes, checking `clock.nowMs()` only before persisting **does not guarantee** the course was "still open at commit time". Pin down the effective decision timestamp and enforce corresponding guarantees at the boundary.

### Distinguishing "Input Errors" from "Business Outcomes"

The example throws `Error("INVALID_INPUT")` when the command lacks IDs. That is one way to express precondition checks, though it can be replaced with a result `kind: "invalid-input"` to avoid using exceptions for expected validation errors. What matters is that the controller **can translate errors into protocol responses**, never letting raw exceptions reach the client.

If multiple use cases accept the same IDs, use `StudentId`/`CourseId` value objects to unify invariants. Do not let each adapter invent its own regex.

## 12. HTTP Adapter: Translate Protocol, Never Rewrite Policy

An HTTP endpoint handles concerns the input port knows nothing about: JSON bodies, authentication, paths, status codes, and response schemas.

### 12.1. Parse `unknown` Data Before Constructing a Command

~~~typescript
// adapters/http/submit-enrollment-controller.ts
import type {
  SubmitEnrollmentInputPort,
  SubmitEnrollmentCommand,
  SubmitEnrollmentResult
} from "../../application/enrollment/contracts";

type AuthenticatedRequest = {
  body: unknown;
  authenticatedUserId: string | null;
};

type HttpReply = Readonly<{
  status: number;
  body: Record<string, unknown>;
}>;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null &&
    !Array.isArray(value);
}

function parseBody(raw: unknown):
  | { ok: true; studentId: string; courseId: string }
  | { ok: false } {
  if (!isRecord(raw)) return { ok: false };
  if (
    typeof raw.studentId !== "string" ||
    !raw.studentId.trim() ||
    typeof raw.courseId !== "string" ||
    !raw.courseId.trim()
  ) {
    return { ok: false };
  }
  return {
    ok: true,
    studentId: raw.studentId,
    courseId: raw.courseId
  };
}
~~~

A real project can use a schema validation library in the controller; this snippet demonstrates **runtime type checking** instead of casting `body as SomeType` and assuming validity. Authentication is performed by framework/middleware before setting `authenticatedUserId`.

### 12.2. Presenter Maps Result to HTTP

~~~typescript
// adapters/http/submit-enrollment-controller.ts (continued)
function present(result: SubmitEnrollmentResult): HttpReply {
  switch (result.kind) {
    case "created":
      return {
        status: 201,
        body: {
          outcome: "created",
          enrollmentId: result.enrollmentId
        }
      };

    case "already-enrolled":
      return {
        status: 200,
        body: {
          outcome: "already-enrolled",
          enrollmentId: result.enrollmentId
        }
      };

    case "course-not-found":
      return {
        status: 404,
        body: { code: "COURSE_NOT_FOUND" }
      };

    case "not-authorized":
      return {
        status: 403,
        body: { code: "NOT_AUTHORIZED" }
      };

    case "course-not-open":
      return {
        status: 409,
        body: {
          code: "COURSE_NOT_OPEN",
          reason: result.reason
        }
      };

    case "conflict":
      return {
        status: 409,
        body: { code: "COURSE_CHANGED" }
      };
  }
}
~~~

HTTP statuses and body formats appear only in the **HTTP adapter**. Codes 200, 201, 403, 404, 409 are **illustrative protocol choices**, not domain rules. An API might require hiding existence when unauthorized, or choose 422 for certain invalid conditions.

### 12.3. Connecting the Adapter to the Input Port

~~~typescript
export async function postEnrollment(
  req: AuthenticatedRequest,
  useCase: SubmitEnrollmentInputPort
): Promise<HttpReply> {
  if (!req.authenticatedUserId) {
    return {
      status: 401,
      body: { code: "UNAUTHENTICATED" }
    };
  }

  const parsed = parseBody(req.body);
  if (!parsed.ok) {
    return {
      status: 400,
      body: { code: "INVALID_REQUEST" }
    };
  }

  const command: SubmitEnrollmentCommand = {
    actorId: req.authenticatedUserId,
    studentId: parsed.studentId,
    courseId: parsed.courseId
  };

  const result = await useCase.execute(command);
  return present(result);
}
~~~

This minimal code omits exception mapping for domain `INVALID_INPUT` (though the adapter already rejects some invalid inputs) or infrastructure failures. In a complete application, a **boundary error handler** is needed to map expected errors to proper HTTP responses, log with correlation IDs, and avoid leaking sensitive details. Database errors must never be reported as `COURSE_NOT_OPEN`.

## 13. Other Adapters Can Reuse the Same Input Port

A CLI can use the same `SubmitEnrollmentInputPort` without constructing a fake HTTP request:

~~~typescript
// adapters/cli/submit-enrollment-command.ts
import type {
  SubmitEnrollmentInputPort,
  SubmitEnrollmentResult
} from "../../application/enrollment/contracts";

export async function runSubmitEnrollmentCli(
  args: {
    authenticatedUserId: string;
    studentId: string;
    courseId: string;
  },
  useCase: SubmitEnrollmentInputPort
): Promise<string> {
  const result: SubmitEnrollmentResult = await useCase.execute({
    actorId: args.authenticatedUserId,
    studentId: args.studentId,
    courseId: args.courseId
  });

  if (result.kind === "created") {
    return "Enrollment created: " + result.enrollmentId;
  }
  if (result.kind === "already-enrolled") {
    return "Enrollment already exists: " + result.enrollmentId;
  }
  return "Unable to enroll: " + result.kind;
}
~~~

In practice, the CLI must obtain identity from a trusted login/authorization context just like HTTP; only the command input source and output formatting change—never bypass authorization checks.

A background job may have a **different business scenario** (e.g., enrolling on behalf of a learner); in that case, do not invoke `SubmitEnrollment` with a fake actor or bypass guards. Define a dedicated use case or appropriate authorization policy for system actors.

## 14. Output Boundary / Presenter: Two Valid Approaches

### Approach A — Use Case Returns a Pure Result

~~~typescript
const result = await submitEnrollment.execute(command);
const reply = httpPresenter.present(result);
~~~

Advantage: the use case is straightforward to call from HTTP, CLI, jobs, and tests. The presenter can be a function or class in the adapter. This is the approach used in the examples above.

### Approach B — Use Case Invokes an Output Boundary

~~~typescript
// application
export interface EnrollmentPresenterPort {
  present(result: SubmitEnrollmentResult): void;
}

export class SubmitEnrollmentWithPresenter {
  constructor(
    private readonly useCase: SubmitEnrollmentInputPort,
    private readonly output: EnrollmentPresenterPort
  ) {}

  async execute(command: SubmitEnrollmentCommand): Promise<void> {
    const result = await this.useCase.execute(command);
    this.output.present(result);
  }
}
~~~

Here, `EnrollmentPresenterPort` is an inner interface, while concrete HTTP/CLI presenters live in outer layers. This snippet is a **presentation coordinator** wrapping the existing use case; in the original interactor–presenter design, the interactor itself invokes the output boundary directly instead of adding a wrapper.

**Do not use both approaches simultaneously just to "follow the pattern"**. Pick the one matching your project architecture and keep contracts clean: the use case must never import `Express.Response` or call framework APIs to render output.

### Who Owns Formatting?

| Data | Appropriate owner |
| --- | --- |
| `created` / `course-not-open` | Application result |
| `enrollmentId` | Business fact in application result |
| HTTP 201 / 409 | HTTP presenter/adapter |
| JSON fields `error_code`, `message` | Public API contract/presenter |
| Localized user message strings | Presenter/localization |
| CLI exit codes | CLI adapter |
| HTML/React view model | Presenter/view layer |
| SQL queries and ORM models | Persistence adapter |

Presentation responsibilities can be complex, but that does not turn them into domain policy. "Course is closed" is a business fact; "display a yellow banner with text X" is a UI decision.

## 15. Database Ports: Map to Semantics, Never Expose SQL

An adapter can implement `EnrollmentRegistrar` using PostgreSQL, MySQL, or a remote service. None of those details belong in the use case's signature.

~~~typescript
// adapters/persistence/postgres-enrollment-registrar.ts
import type {
  EnrollmentRegistrar,
  RegisterEnrollment,
  RegisterOutcome
} from "../../application/enrollment/ports";

export interface EnrollmentSqlGateway {
  // Adapter-internal API. Does not enter application.
  registerWithExpectedCourseRevision(
    input: RegisterEnrollment
  ): Promise<RegisterOutcome>;
}

export class PostgresEnrollmentRegistrar implements EnrollmentRegistrar {
  constructor(private readonly sql: EnrollmentSqlGateway) {}

  registerOnce(input: RegisterEnrollment): Promise<RegisterOutcome> {
    return this.sql.registerWithExpectedCourseRevision(input);
  }
}
~~~

This is an **adapter sketch**, not a full SQL implementation. `EnrollmentSqlGateway` lives completely in the outer layer; when switching databases, replace or rewrite this component. The use case sees only `EnrollmentRegistrar`.

### Guarantees the Adapter Must Fulfill

Suppose Course and Enrollment live in the same transactional database:

~~~text
BEGIN TRANSACTION
  - Verify Course revision and enrollment conditions per agreed
    policy (appropriate reads/locks/conditional updates).
  - Create Enrollment if absent for the student/course pair.
  - If already present: determine already-enrolled outcome.
  - If Course revision mismatches: return course-changed.
COMMIT

RETURN RegisterOutcome
~~~

This is only **pseudocode**. A unique constraint on the business key pair or equivalent mechanism is required to prevent race conditions between concurrent requests. Isolation levels, lock ordering, and conflict classification must be designed for the real database.

If policy allows re-enrolling after cancellation, a `UNIQUE(student_id, course_id)` constraint could be wrong. Confirm policy first, then define the contract and constraints accordingly.

**Bottom line:** SQL can change substantially while `created`, `already-enrolled`, and `course-changed` preserve their exact meaning for the application.

## 16. Handling External Errors Without Distorting Business Outcomes

Some errors cannot be turned directly into "ineligible":

- Database disconnects before writing.
- Write succeeds, but response is lost to a timeout.
- Broker accepts message, but consumer has not processed it yet.
- Remote service returns schema-invalid data.
- Database detects a deadlock and aborts the transaction.

These are **boundary/infrastructure characteristics** and must be categorized explicitly:

| Situation | Use-case perspective | How to handle |
| --- | --- | --- |
| Course not published | Business disallows enrollment | `course-not-open` |
| Course not found | Target entity does not exist | `course-not-found` |
| Two requests contend on revision | Write cannot apply on stale snapshot | `conflict` |
| Driver times out before write status is known | Outcome **may be uncertain** | Retry with idempotency / status query; do not guess `created` or `failed` |
| Database unavailable | Infrastructure cannot fulfill request | Explicit technical error, monitored and mapped appropriately |
| Adapter data fails to parse | Data contract violation | Report data/migration error; never disguise as `course-not-found` |

**Never write** `catch { return {kind:"course-not-open"} }` to swallow all errors. That causes the system to misreport policy when an infrastructure outage occurred.

A port contract can add normalized technical error types if the use case has specific retry/compensation strategies. Never put `PostgresErrorCode` or `AxiosError` directly into inner result types.

## 17. Concurrency and Idempotency Are Part of Semantics

Two concurrent requests can both observe "no existing enrollment" and both insert if the adapter only does:

~~~text
IF NOT EXISTS enrollment(studentId, courseId):
  INSERT enrollment
~~~

Two separate steps are unsafe under concurrency. The `registerOnce` port should have **atomic semantics**, enforced by the adapter using appropriate transactions/constraints.

### 17.1. Business Uniqueness Differs from Idempotency Keys

- **Business uniqueness:** in this model, no two enrollments exist for the same learner–course pair.
- **Request idempotency:** resending the same command with the same key causes no duplicate side effects and returns an outcome consistent with retry policy.

For example, if a learner can enroll multiple times across different terms, the business key might need `offeringId` or `attemptId`; keying only on `studentId + courseId` would wrongly reject valid enrollments.

An API using idempotency keys must define **scope, TTL, payload mismatch handling, and stored result states**. Simply having a "database unique index" is not a complete solution for every workflow retry.

### 17.2. Transactions and Time

The use case checks `course.enrollmentClosesAtMs >= nowMs` before calling the port. If the deadline passes between check and commit, an "accepted at commit time" rule could be violated.

Clarify the **decision timestamp**:

- If evaluated at **request receipt time**: capture a trusted timestamp and state the rule clearly.
- If evaluated at **commit/reservation time**: the adapter must enforce the final condition inside the transaction or equivalent operation.
- If using a queue: define whether enqueue time or consumer processing time governs validity.

Do not move `Date.now()` into the domain to dodge designing a time contract. Make the chosen timestamp an explicit fact or port requirement.

### 17.3. Asynchronous Acceptance Is Not Completion

If enrolling triggers sending an email, the application can write `EnrollmentCreated` into an outbox in the same transaction and have a worker publish the event post-commit. Yet `publish succeeded` only means the broker accepted the message; **never assume** the consumer already sent the email.

`created` in this example guarantees only that **the enrollment was persisted**, not that the email was received. If the contract changes to "enrollment request queued", the outcome must change meaning, e.g., `accepted-for-processing` with a tracking job ID.

## 18. Testing Input Ports, Output Ports, and Presenters

### 18.1. Unit-Testing the Input Port with Fake Gateways

~~~typescript
// tests/submit-enrollment.test.ts
import { strict as assert } from "node:assert";
import { SubmitEnrollment } from "../application/enrollment/submit-enrollment";
import type {
  CourseCatalog,
  EnrollmentRegistrar
} from "../application/enrollment/ports";

const calls: string[] = [];

const catalog: CourseCatalog = {
  async findForEnrollment(courseId) {
    calls.push("read-course");
    return {
      id: courseId,
      publicationStatus: "PUBLISHED",
      enrollmentClosesAtMs: 2000,
      revision: 3
    };
  }
};

const registrar: EnrollmentRegistrar = {
  async registerOnce(input) {
    calls.push("register");
    assert.deepEqual(input, {
      studentId: "student-7",
      courseId: "course-9",
      expectedCourseRevision: 3
    });
    return { kind: "created", enrollmentId: "enr-42" };
  }
};

const useCase = new SubmitEnrollment(
  catalog,
  registrar,
  { nowMs: () => 1000 }
);

const outcome = await useCase.execute({
  actorId: "student-7",
  studentId: "student-7",
  courseId: "course-9"
});

assert.deepEqual(outcome, {
  kind: "created",
  enrollmentId: "enr-42"
});
assert.deepEqual(calls, ["read-course", "register"]);
~~~

This test starts no HTTP server and no real database. It proves:

1. Input is a business-meaningful command.
2. The use case reads the Course and writes only when domain policy permits.
3. The register port receives required fields—never ORM or request objects.
4. Output is a clear, explicit result.

### 18.2. Testing Rejection Without Calling Write Ports

~~~typescript
const blockedUseCase = new SubmitEnrollment(
  {
    async findForEnrollment(courseId) {
      return {
        id: courseId,
        publicationStatus: "DRAFT" as const,
        enrollmentClosesAtMs: 2000,
        revision: 2
      };
    }
  },
  {
    async registerOnce() {
      throw new Error("Must not register a draft course");
    }
  },
  { nowMs: () => 1000 }
);

const blocked = await blockedUseCase.execute({
  actorId: "student-7",
  studentId: "student-7",
  courseId: "course-9"
});

assert.deepEqual(blocked, {
  kind: "course-not-open",
  reason: "NOT_PUBLISHED"
});
~~~

Having the fake outbound port **throw if called** verifies that the use case never writes an enrollment when the course is unpublished.

### 18.3. Contract Tests for Persistence Adapters

Fake ports do not prove the database executes `registerOnce` properly. Integration tests against a real database are required:

| Case | Expectation |
| --- | --- |
| First-time enrollment | `created` and exactly one record exists |
| Repeated enrollment per policy | `already-enrolled`, no extra row |
| Two concurrent creations | Only one record exists, results conform to contract |
| Course revision changes before commit | `course-changed`, does not write against stale data |
| Transaction rolled back | No partial record remains |
| Infrastructure failure after write before response | Mechanism exists to determine state and retry safely |

If another adapter such as `InMemoryEnrollmentRegistrar` or an API implementation is used, both must uphold **the same port semantics**. Never rely solely on TypeScript `implements`, because the compiler cannot prove atomicity or idempotency.

### 18.4. Testing Presenters/HTTP Adapters

~~~typescript
import { strict as assert } from "node:assert";

assert.deepEqual(
  present({ kind: "created", enrollmentId: "enr-42" }),
  {
    status: 201,
    body: {
      outcome: "created",
      enrollmentId: "enr-42"
    }
  }
);

assert.deepEqual(
  present({
    kind: "course-not-open",
    reason: "DEADLINE_PASSED"
  }),
  {
    status: 409,
    body: {
      code: "COURSE_NOT_OPEN",
      reason: "DEADLINE_PASSED"
    }
  }
);
~~~

This snippet assumes `present` is exported from the corresponding HTTP adapter module. It tests **translating application semantics to protocol**, not domain policy.

### 18.5. Architecture Tests

An architectural rule should forbid:

~~~text
domain/        -> express, prisma, axios, postgres driver
application/   -> controllers, adapter implementations, framework request
~~~

And allow:

~~~text
adapters/      -> application contracts / domain model
bootstrap/     -> adapters + application classes
application/   -> domain + owned ports
~~~

Architecture tests can use lint/import-graph rules depending on project tooling. **The goal** is catching Dependency Rule violations before manual code review, not enforcing a single folder layout.

## 19. Swapping UI or Database: Stress-Testing Contract Durability

A vital practice is asking counterfactual questions:

### If Switching REST to GraphQL

- A new HTTP/GraphQL adapter translates protocol input into `SubmitEnrollmentCommand`.
- A new presenter translates `SubmitEnrollmentResult` into the GraphQL schema.
- The use case and domain policy **need no changes** if business behavior stays unchanged.

### If Switching PostgreSQL to MongoDB

- Write a MongoDB adapter implementing `CourseCatalog` and `EnrollmentRegistrar`.
- Prove via integration tests that `registerOnce` still prevents duplicates, checks revisions, and returns identical outcomes.
- The use case **needs no knowledge** of which transactions, unique indexes, or commands the adapter uses.

### If Switching Email Sending to a Message Broker

- The "enrollment created" guarantee still rests on successful business persistence.
- Post-enrollment work can flow through an outbox and consumer.
- Never silently change `created` to mean "request enqueued" if the use case has not committed the enrollment.

### When **Must** Contracts Change?

When business policy genuinely changes—for example, enrollment now requires a guardian, multiple cohorts exist, or upfront payment is required before activation—inputs/results and ports may need to change. Clean Architecture aims to **isolate technological change**, not freeze meaningful business evolution.

## 20. Anti-Pattern and Improvement Table

| Problematic design | Consequence | Replace with |
| --- | --- | --- |
| Input port accepts `Express.Request` | Use case coupled to HTTP | Business-oriented command/DTO |
| Input port accepts `Prisma.EnrollmentCreateInput` | Contract dictated by ORM schema | Independent value objects and input models |
| Command has `action` and dozens of optional fields | Creates invalid combinations and unclear permissions | Dedicated commands per business goal |
| Use case accepts `userId` from body and assumes authenticated | Clients can impersonate others | Actor from trust boundary; use case enforces authorization |
| Output returns `Response` or `AxiosResponse` | Application depends on framework/SDK | Result with business discriminator |
| Output returns `boolean` for multiple reasons | Caller cannot tell retry vs. reject vs. error | Discriminated union/result with semantic codes |
| Gateway port has only `save(data: any)` | Impossible to read persistence guarantees | `registerOnce` and explicit outcomes |
| Port returns raw ORM record | Database schema leaks into use case | Minimal DTO/domain snapshot |
| Domain imports types from application | Dependency Rule reversed | Independent domain types; application maps |
| Adapter reports `created` immediately upon enqueue | Misreports completion status | Separate `accepted`/`queued`/`created` |
| Treating `implements` as transaction proof | Race conditions go unverified | Adapter integration/contract tests |
| Using `catch { return course-not-found }` for all errors | Disguises system outages as business rejections | Separate expected outcomes from infrastructure errors |
| Confusing `Promise` with messaging or infrastructure | Misunderstands interaction model | Distinguish async runtime from message/broker semantics |
| Creating interfaces for every pure helper | Extra classes protecting no boundary | Direct functions/methods where suitable |
| Editing domain to follow public response schema changes | Reversed dependency direction | Presenter mapping and API versioning |
| Packing `logger`, `db`, `res` into one `context` | Hides infrastructure dependencies | Minimal input; dedicated ports per need |

## 21. Input/Output Port Design Checklist

Before finalizing a use case, check:

1. **Intent:** do input port/command names accurately describe the business goal?
2. **Minimality:** does the command contain only the facts truly required?
3. **Trust source:** are actor and permissions verified at the boundary and inside application per policy?
4. **Formatting:** are HTTP/GraphQL/CLI requests mapped into commands rather than leaking through?
5. **Value types:** are value objects used when facts carry units, invariants, or distinct meaning?
6. **Outcomes:** are success/rejection/conflict branches named clearly and exhaustively?
7. **Errors:** are invalid input, disallowed business actions, infrastructure failures, and programming bugs separated?
8. **Output:** is the result independent of HTTP status codes, SQL rows, ORM models, and framework exceptions?
9. **Outbound ports:** do method names express business guarantees instead of mirroring CRUD/SDKs?
10. **Source dependency:** are interfaces owned by the consumer and implemented inward by adapters?
11. **Concurrency:** are constraints requiring atomicity stated in contracts and genuinely enforced?
12. **Timing:** is the validity decision timestamp explicitly defined?
13. **Idempotency:** is business-key deduplication distinguished from request-key replay?
14. **Presentation:** do controllers/presenters handle HTTP/CLI/UI without forcing domain to understand protocols?
15. **Testing:** are there unit tests for commands/results, contract tests for adapters, presenter tests, and import-direction checks?
16. **Changeability:** if DB/framework changes, can the use-case contract remain unchanged while business rules stay the same?

Not every application needs every port as a separate class or interface. **Boundaries are protected by contracts, semantics, and dependency direction**, not file counts.

## 22. Practice Scenarios and Hints

### Scenario 1 — Use Case Accepts Raw Request

A method is declared as:

~~~typescript
execute(req: Express.Request): Promise<Express.Response>
~~~

Propose an HTTP-independent signature.

**Hint:** `execute(command: SubmitEnrollmentCommand): Promise<SubmitEnrollmentResult>`. The controller extracts IDs and actor from verified auth and valid body; the presenter converts the result to HTTP status.

### Scenario 2 — Ambiguous `false` Return Value

`approveEnrollment(id)` returns `false` for not found, unauthorized, no longer pending, or database timeout.

**Hint:** Separate `not-found`, `not-authorized`, `invalid-transition`, and `conflict` into meaningful outcomes. Report infrastructure errors on a distinct error channel rather than turning them into "rejected".

### Scenario 3 — Port Exposes ORM

The application declares `save(data: Prisma.EnrollmentCreateInput): Promise<Prisma.Enrollment>`.

**Hint:** Use `registerOnce({ studentId, courseId, ... }): Promise<RegisterOutcome>` and keep Prisma types entirely inside the adapter. Specify uniqueness and conflict semantics explicitly.

### Scenario 4 — Authentication vs. Authorization

The logged-in user is `student-7` while the body sends `studentId: "student-8"`. The controller only checks token validity and forwards the body.

**Hint:** The controller passes `actorId` from the verified identity. The use case enforces `actorId === studentId` for self-service flows, or uses an explicit verified delegation policy when acting on behalf of others.

### Scenario 5 — Two Adapters for One Input Port

Both CLI and HTTP call `SubmitEnrollment`. The CLI prints localized text while HTTP returns JSON conforming to a schema.

**Hint:** Share the common command/result in application, and let two presenters handle formatting. Never put `HttpReply` into the input port just because HTTP came first.

### Scenario 6 — Lost Response After Commit

The database created the Enrollment, but the network dropped before the controller received the outcome. The user retries the request.

**Hint:** Have contract-compliant uniqueness/idempotency mechanisms and a way to query or determine the persisted outcome. Never assume a timeout means failure; never blindly return `created` when uncertain.

### Scenario 7 — New Field in Response

The UI wants to display the enrollment deadline and course title. Should the entire `Prisma.Course` be added to `SubmitEnrollmentResult`?

**Hint:** If the use case must commit to returning those two business facts, add the minimal meaningful values to the result or provide a separate query. The presenter maps them into the response schema; never return ORM records.

### Scenario 8 — Output Port vs. Presenter

The team debates whether "output port" means repository or presenter. Who is right?

**Hint:** Both usages exist across Ports and Adapters / Clean Architecture variants. Use explicit names like `outbound gateway port` and `presentation output boundary`, then pick a clear orchestration model instead of arguing over labels.

### Scenario 9 — Swapped Database While Tests Stay Green

The PostgreSQL adapter used a unique constraint; the new adapter merely does `checkExists` then `insert`. All unit tests with fakes PASS.

**Hint:** Fake tests do not prove concurrency safety. Write contract/integration tests exercising `registerOnce` semantics with parallel requests against the real adapter.

### Scenario 10 — Overlooked Time Semantics

The use case checks the course is open at 09:59:59, but the write transaction commits at 10:00:01, past the deadline. The API still returns `created`.

**Hint:** Decide the governing business timestamp (request accepted vs. commit), then enforce the necessary guarantees in the port/transaction—do not merely tweak a comparison operator in the domain.

## 23. Summary

**Good Input and Output Ports describe "what the system must do, with what data, and with what guaranteed outcomes" in business language.** Input ports need not know Express or GraphQL; outbound gateway ports need not know SQL or Prisma; presentation output boundaries need not pull HTTP status codes into the domain.

When designing parameters and results, prioritize **use-case intent**, minimal data with explicit invariants, outcomes expressing success/rejection/conflict, and testable consistency guarantees. Adapters handle protocol translation, boundary validation, persistence, retries, and presentation formatting.

This is how the **Dependency Rule** becomes practical: the core defines meaning, and the outside implements mechanisms. Consequently, swapping UIs, databases, or frameworks does not force the team to rewrite course enrollment policy when the business itself has not changed.
