# Separating Binding, Parsing, and Format Validation from Business Decisions

## 1. Why Should Controllers Be Thin?

In Clean Architecture, **a controller is an inbound interface adapter**: it receives an external protocol such as HTTP, CLI, or a message, converts that data into an input the use case understands, calls the input port, and maps the result back to the protocol. The controller is not the place to decide whether a request is valid according to business policies.

An HTTP request can contain path parameters, query strings, headers, a JSON body, and authenticated user information. These values typically arrive as strings or untrusted data. Before passing anything into a use case, the adapter must perform:

- **Binding:** extracting the right data from each protocol location and assembling it into an input command.
- **Parsing:** converting external representations into data types the application can work with.
- **Structural/format validation:** confirming required fields, types, formats, and limits specified by the request contract.

These steps differ from **business decisions** such as whether a course is open for enrollment, whether a learner is eligible, whether seats remain, or whether the learner has already registered. Those decisions must be protected in the domain/use case so that every invocation channel obeys the exact same rules.

If a controller parses JSON, queries the database, checks permissions, and computes business eligibility all at once, the application becomes coupled to HTTP and prone to multiple divergent implementations of the same policy. A CLI command or message consumer could accidentally bypass conditions checked only in the controller.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **binding, parsing, format validation, domain invariant checks, and business decisions**.
2. Design a controller as an inbound adapter depending on an input port/use case rather than an ORM or infrastructure service.
3. Convert requests into protocol-neutral commands, taking identity from a trusted principal.
4. Map business outcomes and errors to HTTP responses without leaking HTTP status codes into the core.
5. Test controllers, use cases, and business rules at their respective layers.

## 2. Distinguishing Types of Checks

The word “validation” is often overloaded for very different tasks. Without categorizing them, a controller easily turns into the dumping ground for every condition in the application.

| Type of Work | Question Answered | Examples | Appropriate Location |
| --- | --- | --- | --- |
| **Binding** | Where does the data live in the protocol? | Read `courseId` from path, `startDate` from JSON, `learnerId` from principal | Inbound adapter/controller |
| **Parsing** | Which type should the representation become? | ISO string to `LocalDate`, numeric string to money type | Adapter and/or Value Object factory |
| **Structural/format check** | Does the request match the published schema and format? | Body is an object, `startDate` matches `YYYY-MM-DD`, required field non-empty | Inbound adapter/schema validator |
| **Domain invariant** | Can this value validly exist in the domain? | Real calendar date, non-negative money, completed modules not exceeding total | Value Object/entity/domain |
| **Business decision** | Is the action permitted under current policy? | Course published, within enrollment window, seats available, learner not yet enrolled | Use case/domain service/entity |
| **Storage/concurrency constraint** | Could concurrent operations break an invariant? | Prevent duplicate enrollments for same learner/course; never exceed capacity | Transaction, unique constraint, atomic update in adapter; requested by use case via port |

Clear boundaries do not mean only one layer is ever allowed to check a piece of data. A controller can reject malformed strings early; **the core must still protect its own invariants**, because a use case may be invoked from a CLI, worker, or test without going through HTTP.

### 2.1. Classification Example

Given the endpoint:

~~~http
POST /courses/CLEAN-101/enrollments
Content-Type: application/json

{
  "startDate": "2026-12-15"
}
~~~

- `CLEAN-101` is bound from the path and verified to be non-empty.
- `startDate` is bound from the body and checked to be an ISO-date-shaped string.
- The date value is parsed into a valid `LocalDate`; `2026-02-30` is not a real calendar date.
- Whether the course is open for enrollment on that date is a **business decision**.
- Whether seats remain, the learner already registered, or the learner is authorized to enroll are also **business decisions**.
- Two concurrent requests racing for the last seat must be handled by the database/adapter with atomic guarantees; an `if` statement inside a controller cannot solve concurrency races.

## 3. The Controller as an Inbound Adapter Under the Dependency Rule

~~~mermaid
flowchart LR
  Client["HTTP client"] --> Framework["HTTP framework / body parser"]
  Framework --> Controller["EnrollmentController<br/>binding + parsing"]
  Controller -->|"RegisterEnrollmentCommand"| Port["RegisterEnrollmentInputPort<br/>interface in application"]
  UseCase["RegisterEnrollmentUseCase"] -. "implements" .-> Port
  UseCase --> Domain["Course / LocalDate<br/>business policy"]
  UseCase --> Gateway["CourseReader / EnrollmentRegistrar<br/>outbound ports"]
  Adapter["Persistence adapters"] -. "implements" .-> Gateway
  Adapter --> DB[("Database")]
  Bootstrap["Composition root"] --> Controller
  Bootstrap --> UseCase
  Bootstrap --> Adapter
~~~

**Runtime call direction:** the framework calls the controller; the controller calls the input port; the use case calls domain policies and outbound ports. **Source code dependency direction:** the controller imports application types/ports; persistence adapters import ports owned by the core; the core never imports controllers, frameworks, or adapters.

A controller may know about HTTP status codes, request headers, JSON schemas, and how to read a principal. A use case should not know `Request`, `Response`, `HttpStatus`, framework annotations, or route names.

### What Controllers Should Do

- Read route parameters, queries, headers, and bodies according to the endpoint contract.
- Handle JSON parse errors, content type, body size, or request schema issues at the protocol layer.
- Parse data and convert it into neutral types such as commands or Value Objects.
- Obtain actor/tenant from a trusted authentication context.
- Invoke the input port once according to the request semantics.
- Translate application outputs or errors into status codes, headers, and response bodies.

### What Controllers Should Not Decide

- Whether a course has been published.
- Whether the enrollment window has opened or closed.
- Whether a learner is permitted to register for this course.
- Whether remaining capacity allows another enrollment.
- Whether a learner already holds an active enrollment.
- How tuition, entitlements, quotas, or minimum scores are computed.

These conditions must apply consistently across **all entry points** to the use case, not just HTTP.

## 4. Running Example: Registering for a Course

A learning platform provides an enrollment capability. Illustrative policies:

1. The course must have status `published`.
2. The requested date must fall within the enrollment window, inclusive of both endpoints.
3. A learner may not register twice for the same course.
4. Enrollment must not exceed the course capacity.
5. Learner identity comes from the authenticated principal, never from a client-supplied body field.

Endpoint:

~~~http
POST /courses/{courseId}/enrollments
~~~

Request body:

~~~json
{
  "startDate": "2026-12-15"
}
~~~

If `startDate` is omitted, the use case uses today's date via a **Clock port** so behavior remains deterministically testable. Rules checking whether the date falls within the enrollment window live in the domain/use case. The controller only ensures input data has a valid shape and type before forwarding it.

## 5. Core: Value Objects and Use Case Contracts

### 5.1. `LocalDate` Protects Date Values

Calendar dates should not be passed around everywhere as arbitrary strings. A small Value Object can enforce both format and real calendar validity:

Illustrative file **src/core/domain/local-date.ts**:

~~~ts
export class InvalidLocalDateError extends Error {
  constructor() {
    super("INVALID_LOCAL_DATE");
  }
}

export class LocalDate {
  private constructor(readonly iso: string) {}

  static fromIso(value: string): LocalDate {
    const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
    if (!match) throw new InvalidLocalDateError();

    const year = Number(match[1]);
    const month = Number(match[2]);
    const day = Number(match[3]);
    const leap =
      year % 400 === 0 || (year % 4 === 0 && year % 100 !== 0);
    const daysInMonth = [
      31, leap ? 29 : 28, 31, 30, 31, 30,
      31, 31, 30, 31, 30, 31,
    ];

    if (
      year < 1 ||
      month < 1 ||
      month > 12 ||
      day < 1 ||
      day > daysInMonth[month - 1]
    ) {
      throw new InvalidLocalDateError();
    }
    return new LocalDate(value);
  }

  isBefore(other: LocalDate): boolean {
    return this.iso < other.iso;
  }

  isAfter(other: LocalDate): boolean {
    return this.iso > other.iso;
  }

  toString(): string {
    return this.iso;
  }
}
~~~

With the fixed `YYYY-MM-DD` format and validated values, lexicographical string comparison matches chronological order. Do not use this shortcut for datetime strings with timezones or non-normalized formats.

**Boundary of responsibility:** the controller may check that a request field is a string shaped like `YYYY-MM-DD`; the `LocalDate.fromIso` factory protects calendar validity on the domain side. If a CLI or message consumer calls the use case, it must likewise construct a valid `LocalDate` before sending the command.

### 5.2. Course and Enrollment Window Policy

Illustrative file **src/core/domain/course-registration-policy.ts**:

~~~ts
import type { LocalDate } from "./local-date";

export type Course = Readonly<{
  id: string;
  status: "draft" | "published";
  enrollmentOpensOn: LocalDate;
  enrollmentClosesOn: LocalDate;
}>;

export type RegistrationDecision =
  | { kind: "allowed" }
  | { kind: "rejected"; reason: "COURSE_NOT_PUBLISHED" }
  | { kind: "rejected"; reason: "OUTSIDE_ENROLLMENT_WINDOW" };

export function decideRegistrationWindow(
  course: Course,
  requestedDate: LocalDate,
): RegistrationDecision {
  if (course.status !== "published") {
    return { kind: "rejected", reason: "COURSE_NOT_PUBLISHED" };
  }
  if (
    requestedDate.isBefore(course.enrollmentOpensOn) ||
    requestedDate.isAfter(course.enrollmentClosesOn)
  ) {
    return {
      kind: "rejected",
      reason: "OUTSIDE_ENROLLMENT_WINDOW",
    };
  }
  return { kind: "allowed" };
}
~~~

Deciding `published` status and enrollment dates is a **domain policy**. The controller does not need to load the course or inspect open/close dates to decide on its own. Fetching the `Course` is done by the use case through a port.

### 5.3. Input Port and Outbound Ports

Illustrative file **src/core/application/register-enrollment.ts**:

~~~ts
import type { LocalDate } from "../domain/local-date";
import type { Course } from "../domain/course-registration-policy";

export type RegisterEnrollmentCommand = Readonly<{
  courseId: string;
  learnerId: string;
  requestedStartDate: LocalDate | null;
}>;

export type RegisterEnrollmentResult =
  | { kind: "registered"; enrollmentId: string }
  | { kind: "course_not_found" }
  | { kind: "course_not_published" }
  | { kind: "outside_enrollment_window" }
  | { kind: "already_registered" }
  | { kind: "course_full" };

// Input port: the controller calls this contract.
export interface RegisterEnrollmentInputPort {
  execute(
    command: RegisterEnrollmentCommand,
  ): Promise<RegisterEnrollmentResult>;
}

// Outbound port: the use case needs to read course data.
export interface CourseReader {
  findById(courseId: string): Promise<Course | null>;
}

export interface Clock {
  today(): LocalDate;
}

// Contract must enforce capacity and uniqueness atomically.
export interface EnrollmentRegistrar {
  registerIfSeatAvailable(input: {
    courseId: string;
    learnerId: string;
    requestedStartDate: LocalDate;
  }): Promise<
    | { kind: "created"; enrollmentId: string }
    | { kind: "already_registered" }
    | { kind: "course_full" }
  >;
}
~~~

Types in the command and result belong to application, not HTTP. `learnerId` is retrieved by the controller from the authenticated principal. `EnrollmentRegistrar` carries a critical guarantee: **creating the enrollment and reserving a seat must be performed atomically**. An adapter executing two separate writes without a transaction/constraint fails to satisfy this contract.

### 5.4. Use Case Executes Business Decisions

Continuation of **src/core/application/register-enrollment.ts**:

~~~ts
import { decideRegistrationWindow } from
  "../domain/course-registration-policy";

export class RegisterEnrollment implements RegisterEnrollmentInputPort {
  constructor(
    private readonly courses: CourseReader,
    private readonly registrar: EnrollmentRegistrar,
    private readonly clock: Clock,
  ) {}

  async execute(
    command: RegisterEnrollmentCommand,
  ): Promise<RegisterEnrollmentResult> {
    const course = await this.courses.findById(command.courseId);
    if (!course) return { kind: "course_not_found" };

    const requestedDate = command.requestedStartDate ?? this.clock.today();
    const decision = decideRegistrationWindow(course, requestedDate);
    if (decision.kind === "rejected") {
      if (decision.reason === "OUTSIDE_ENROLLMENT_WINDOW") {
        return { kind: "outside_enrollment_window" };
      }
      return { kind: "course_not_published" };
    }

    const result = await this.registrar.registerIfSeatAvailable({
      courseId: course.id,
      learnerId: command.learnerId,
      requestedStartDate: requestedDate,
    });
    if (result.kind === "created") {
      return {
        kind: "registered",
        enrollmentId: result.enrollmentId,
      };
    }
    return result;
  }
}
~~~

The use case executes in the exact sequence:

1. Read the course via `CourseReader`.
2. Choose the requested date or obtain today's date via `Clock`.
3. Call the domain policy to check publication status and enrollment window.
4. Call the registration port with atomic guarantees for capacity and duplicates.
5. Return an application result, unaware of HTTP status codes.

If registration eligibility also depends on learner permissions, payment status, or prerequisites, the use case/domain service must receive the relevant facts and verify them. **Do not add those checks to the controller simply because the request arrives over HTTP.**

### 5.5. Protecting Capacity Under Concurrent Requests

The `registerIfSeatAvailable` contract must be implemented using a transaction or equivalent atomic update. One relational database approach follows this idea:

~~~sql
BEGIN;

-- Only increment seat count if seats remain at write time.
UPDATE courses
SET confirmed_count = confirmed_count + 1
WHERE id = :course_id
  AND confirmed_count < capacity;

-- If no row was updated, check whether the learner
-- already registered or the course is full; exit without creating enrollment.

INSERT INTO enrollments(enrollment_id, course_id, learner_id, start_date)
VALUES (:enrollment_id, :course_id, :learner_id, :start_date);

COMMIT;
~~~

This is **pseudo-SQL** illustrating atomicity, not a complete script for every database. The adapter must roll back if the insert fails, enforce a unique constraint on the course/learner pair if duplicate registration is disallowed, and distinguish `duplicate` from `full`. When two requests race for the last seat, only one transaction succeeds in incrementing the count.

If the `published` state, enrollment window, or other conditions can change concurrently with seat reservation, the adapter must also check a version or re-verify those conditions inside the same transaction. The simplified snippet above focuses only on **capacity and uniqueness**; do not assume an earlier `Course` read is automatically protected against concurrent mutations.

## 6. Controller: Binding, Parsing, and Command Translation

The example uses framework-neutral request types to focus on adapter responsibilities. Express, Fastify, or another framework can convert real requests into this structure.

### 6.1. Defining Request and Parse Results

Illustrative file **src/adapters/http/enrollment-controller.ts**:

~~~ts
import { LocalDate, InvalidLocalDateError } from
  "../../core/domain/local-date";
import type {
  RegisterEnrollmentCommand,
  RegisterEnrollmentInputPort,
  RegisterEnrollmentResult,
} from "../../core/application/register-enrollment";

export type HttpRequest = Readonly<{
  params: Readonly<{ courseId?: unknown }>;
  body: unknown;
  // Set by authentication middleware.
  principal?: Readonly<{ learnerId: string }>;
}>;

export type HttpResponse = Readonly<{
  status: number;
  body: unknown;
}>;

type ParseRequestResult =
  | { kind: "ok"; command: RegisterEnrollmentCommand }
  | { kind: "invalid"; response: HttpResponse };

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null &&
    !Array.isArray(value);
}
~~~

The Controller imports `LocalDate` to construct a valid domain value and imports the input port to call the use case. It **does not import the `Course` entity implementation, repository adapters, or HTTP frameworks**.

### 6.2. Binding and Structural Request Validation

Continuation of **src/adapters/http/enrollment-controller.ts**:

~~~ts
function parseEnrollmentRequest(req: HttpRequest): ParseRequestResult {
  const learnerId = req.principal?.learnerId.trim();
  if (!learnerId) {
    return {
      kind: "invalid",
      response: { status: 401, body: { error: "UNAUTHENTICATED" } },
    };
  }

  // Binding: courseId comes from the route parameter.
  if (typeof req.params.courseId !== "string") {
    return {
      kind: "invalid",
      response: { status: 400, body: { error: "MISSING_COURSE_ID" } },
    };
  }
  const courseId = req.params.courseId.trim();
  if (!courseId) {
    return {
      kind: "invalid",
      response: { status: 400, body: { error: "MISSING_COURSE_ID" } },
    };
  }

  // Framework body parser has parsed JSON before the handler runs.
  const body = req.body === undefined ? {} : req.body;
  if (!isRecord(body)) {
    return {
      kind: "invalid",
      response: { status: 400, body: { error: "INVALID_BODY" } },
    };
  }

  // Binding and type validation for the startDate field.
  const rawStartDate = body.startDate;
  if (rawStartDate !== undefined && typeof rawStartDate !== "string") {
    return {
      kind: "invalid",
      response: { status: 400, body: { error: "INVALID_START_DATE" } },
    };
  }

  let requestedStartDate: LocalDate | null = null;
  if (typeof rawStartDate === "string") {
    // Check request format before constructing the Value Object.
    if (!/^\d{4}-\d{2}-\d{2}$/.test(rawStartDate)) {
      return {
        kind: "invalid",
        response: { status: 400, body: { error: "INVALID_START_DATE" } },
      };
    }
    try {
      requestedStartDate = LocalDate.fromIso(rawStartDate);
    } catch (error) {
      if (error instanceof InvalidLocalDateError) {
        return {
          kind: "invalid",
          response: { status: 400, body: { error: "INVALID_START_DATE" } },
        };
      }
      throw error;
    }
  }

  return {
    kind: "ok",
    command: {
      courseId,
      learnerId,
      requestedStartDate,
    },
  };
}
~~~

Several key points:

- **Do not accept `learnerId` from the body.** Identity must come from authentication middleware or an equivalent trusted mechanism. Even if the client sends that field, the controller must never use it to replace the principal.
- The body parser handles JSON syntax. Malformed JSON, oversized bodies, or invalid content types are usually handled by middleware/framework prior to the controller; the adapter must map those failures to appropriate responses.
- `startDate` is optional. When absent, the command keeps `null` so the use case picks a date from the Clock port.
- The regex only checks **string shape**. The Value Object factory verifies real calendar dates, rejecting e.g. `2026-02-30`.
- The controller does not check whether the course is published, within the enrollment window, or has open seats. Those checks require data and domain policy.

### 6.3. Mapping Use Case Outcomes to HTTP

Continuation of **src/adapters/http/enrollment-controller.ts**:

~~~ts
function resultToHttp(
  result: RegisterEnrollmentResult,
): HttpResponse {
  switch (result.kind) {
    case "registered":
      return {
        status: 201,
        body: { enrollment_id: result.enrollmentId, status: "registered" },
      };
    case "course_not_found":
      return { status: 404, body: { error: "COURSE_NOT_FOUND" } };
    case "course_not_published":
      return { status: 409, body: { error: "COURSE_NOT_PUBLISHED" } };
    case "outside_enrollment_window":
      return { status: 409, body: { error: "OUTSIDE_ENROLLMENT_WINDOW" } };
    case "already_registered":
      return { status: 409, body: { error: "ALREADY_REGISTERED" } };
    case "course_full":
      return { status: 409, body: { error: "COURSE_FULL" } };
    default: {
      const exhaustive: never = result;
      return exhaustive;
    }
  }
}

export class EnrollmentController {
  constructor(private readonly useCase: RegisterEnrollmentInputPort) {}

  async handle(req: HttpRequest): Promise<HttpResponse> {
    const parsed = parseEnrollmentRequest(req);
    if (parsed.kind === "invalid") return parsed.response;

    const result = await this.useCase.execute(parsed.command);
    return resultToHttp(result);
  }
}
~~~

These HTTP codes are **choices of the illustrative API contract**, not mandatory business codes. This example uses 409 for conflicts with current course/enrollment state; another API might choose 422 for some cases. The core only returns `course_full`, `already_registered`, or `outside_enrollment_window`.

The controller must not catch every exception and return 400. Database timeouts, connection drops, or unexpected errors must flow to an **exception handler at the HTTP boundary**, where they can be logged with a correlation ID and return a safe 5xx. Turning every failure into a request error masks operational incidents.

## 7. What Should Not Go into a Controller?

### 7.1. Do Not Query Repositories to Make Business Decisions

~~~ts
// Anti-pattern: controller uses ORM and makes business decisions directly.
async function badController(req: any, res: any) {
  const course = await prisma.course.findUnique({
    where: { id: req.params.courseId },
  });
  if (!course || course.status !== "published") {
    return res.status(404).json({ error: "COURSE_NOT_FOUND" });
  }
  if (course.confirmedCount >= course.capacity) {
    return res.status(409).json({ error: "COURSE_FULL" });
  }
  // Continues creating enrollment and sending response right here...
}
~~~

Problems:

- The controller depends on the ORM and database schema.
- The `published` and capacity policies exist only in the HTTP path; CLI/workers can bypass them.
- Checking capacity and then inserting is a **race condition**: two requests can both read the last seat and both be accepted.
- Tests require a real database even when the goal is only to verify business rules.

### 7.2. Do Not Turn Validation into a Single Mixed Condition List

~~~ts
// Naming something "validate" hides which layer the condition belongs to.
if (body.startDate && body.startDate < course.enrollmentOpensOn) {
  return res.status(400).json({ error: "INVALID_START_DATE" });
}
~~~

This snippet compares the requested date against course data and makes a decision based on the **enrollment window**. That is a business rule, not format validation. The controller can verify the date string has the right format; the use case/domain decides whether that date is allowed for registration.

### 7.3. Do Not Use Transport DTOs as Core Input Models

~~~ts
// Avoid letting the core know about the HTTP framework.
import type { Request } from "express";

export class RegisterEnrollment {
  async execute(request: Request) {
    const courseId = request.params.courseId;
    // ...
  }
}
~~~

The use case should accept `RegisterEnrollmentCommand` with the required fields. When switching from Express to Fastify, CLI, or a message consumer, only the adapter changes; application policies stay intact.

## 8. Binding, Parsing, and Validation Across Frameworks

Frameworks offer convenient mechanisms, but we must distinguish **tools** from **architectural boundaries**.

| Technology | Common Mechanism | How to Keep the Controller Focused on Its Role |
| --- | --- | --- |
| Express | `req.params`, `req.query`, `req.body`, middleware | Convert into a pure command; never pass `req` into the use case |
| Fastify | JSON schema, route schema, `request.params/body` | Use schemas for structure/format; invoke input port after parsing |
| NestJS | DTO classes, `ValidationPipe`, decorators | DTO is a transport contract; map to an application command |
| Spring MVC | `@PathVariable`, `@RequestBody`, Bean Validation | Controller converts request DTO to command; keep JPA entities out of core |
| ASP.NET Core | Model binding, validation attributes, request DTO | Separate API request models from domain/application models |

For example in NestJS, `@IsDateString()` can check ISO formatting on the request. However, whether the date falls within the enrollment window and the course is published remains a business decision. Annotations do not automatically turn a controller DTO into a domain entity.

### 8.1. Validation Schemas Are an Input Gate, Not the Sole Source of Truth

A schema validator can verify:

- Required fields, optional fields, and data types.
- String length limits and numeric representation ranges.
- Protocol enums, patterns, and nested structures.
- Body size, array item counts, and request limits.

Yet the core must still guard critical invariants itself. For example, a CLI might invoke the use case directly without passing through a JSON schema; an old message might carry invalid data; another adapter might contain a mapping bug. **Never assume that just because a request passed through a controller, every domain state is valid.**

## 9. Identity Verification and Business Permission Decisions

Authentication and authorization are related but not synonymous:

- **Authentication:** verifies who is sending the request. Can be performed by middleware, an API gateway, or a security adapter.
- **Principal binding:** extracts `learnerId`, `tenantId`, or actor context from the trusted authentication outcome.
- **Authorization/policy:** decides whether the actor is allowed to perform the action on a specific resource. Rules protecting business integrity must be checked in application/domain using trusted context.

For instance, middleware verifies a valid user session and produces `principal.learnerId`. The controller places that ID into the command. The use case or domain policy must still ensure learners only enroll within their permitted scope, or that administrators hold the right authority when enrolling on behalf of others.

**Do not read actor ID from the body in place of the principal.** If an endpoint allows administrators to act on behalf of learners, that must be an explicitly modeled use case/permission with separate actor and subject and appropriate audit logging.

## 10. Layered Error Handling

Errors should be classified so the controller does not have to guess every case:

| Situation | Primary Detection Layer | Example HTTP Response |
| --- | --- | --- |
| Invalid JSON | Body parser/middleware | 400 |
| Missing `courseId` or wrong `startDate` type | Controller/schema validator | 400 |
| Non-existent calendar date | Value Object/domain parser | 400 per API contract |
| Missing valid principal | Authentication middleware/adapter | 401 |
| Course does not exist | Use case via repository port | 404 |
| Course not published | Domain/use case | 409 |
| Outside enrollment window | Domain/use case | 409 or 422 per API contract |
| Learner already registered | Use case via port result | 409 |
| No seats remaining | Use case receiving atomic registrar result | 409 |
| Database timeout | Infrastructure adapter | Controlled 5xx |
| Unexpected programming error | Global exception handler | 500, with logging and correlation ID |

Never include internal details such as SQL, connection strings, stack traces, or tokens in responses. Public error codes should be stable and documented; detailed debugging messages belong in access-controlled logs.

### 10.1. Business Rejections Need Not Be Exceptions

Expected outcomes such as `course_full` or `already_registered` can be represented as a **discriminated union** as shown in the example. Infrastructure failures or corrupted data states may use exceptions or dedicated error types depending on conventions. The key is distinguishing:

- Predictable business outcomes.
- Invalid requests per the protocol contract.
- Technical failures preventing system completion.

If the use case returns `course_not_found`, the controller can map it to 404. If the database times out, it must never pretend by returning 404.

## 11. Testing Controllers and Use Cases Separately

### 11.1. Testing Binding/Parsing and Not Calling the Use Case on Invalid Requests

Illustrative file **test/enrollment-controller.test.ts** using Vitest:

~~~ts
import { describe, expect, it, vi } from "vitest";
import {
  EnrollmentController,
  type HttpRequest,
} from "../src/adapters/http/enrollment-controller";
import type {
  RegisterEnrollmentInputPort,
} from "../src/core/application/register-enrollment";

function makeRequest(overrides: Partial<HttpRequest> = {}): HttpRequest {
  return {
    params: { courseId: "CLEAN-101" },
    body: { startDate: "2026-12-15" },
    principal: { learnerId: "learner-7" },
    ...overrides,
  };
}

describe("EnrollmentController", () => {
  it("binds path, body, and principal into command", async () => {
    const execute = vi.fn(async () => ({
      kind: "registered" as const,
      enrollmentId: "enr-1",
    }));
    const useCase: RegisterEnrollmentInputPort = { execute };
    const controller = new EnrollmentController(useCase);

    const response = await controller.handle(makeRequest());

    expect(execute).toHaveBeenCalledWith({
      courseId: "CLEAN-101",
      learnerId: "learner-7",
      requestedStartDate: expect.objectContaining({
        iso: "2026-12-15",
      }),
    });
    expect(response).toEqual({
      status: 201,
      body: { enrollment_id: "enr-1", status: "registered" },
    });
  });

  it("rejects malformed date format before calling use case", async () => {
    const execute = vi.fn();
    const controller = new EnrollmentController({ execute });

    const response = await controller.handle(makeRequest({
      body: { startDate: "15/12/2026" },
    }));

    expect(response).toEqual({
      status: 400,
      body: { error: "INVALID_START_DATE" },
    });
    expect(execute).not.toHaveBeenCalled();
  });

  it("rejects non-existent calendar date", async () => {
    const execute = vi.fn();
    const controller = new EnrollmentController({ execute });

    const response = await controller.handle(makeRequest({
      body: { startDate: "2026-02-30" },
    }));

    expect(response).toMatchObject({
      status: 400,
      body: { error: "INVALID_START_DATE" },
    });
    expect(execute).not.toHaveBeenCalled();
  });

  it("ignores client-sent learnerId in body", async () => {
    const execute = vi.fn(async () => ({
      kind: "registered" as const,
      enrollmentId: "enr-1",
    }));
    const controller = new EnrollmentController({ execute });

    await controller.handle(makeRequest({
      body: {
        startDate: "2026-12-15",
        learnerId: "victim-learner",
      },
    }));

    expect(execute).toHaveBeenCalledWith(
      expect.objectContaining({ learnerId: "learner-7" }),
    );
  });

  it("maps course_full outcome to HTTP 409", async () => {
    const useCase: RegisterEnrollmentInputPort = {
      async execute() {
        return { kind: "course_full" };
      },
    };
    const response = await new EnrollmentController(useCase)
      .handle(makeRequest());

    expect(response).toEqual({
      status: 409,
      body: { error: "COURSE_FULL" },
    });
  });
});
~~~

These tests focus on the controller as an adapter: **reading from the right sources, rejecting structurally invalid requests, not calling the use case on parse failure, and mapping outputs**. They do not test the database or enrollment window rules.

### 11.2. Testing Use Case/Domain with Fake Ports

Use cases should be tested without constructing HTTP requests. The example below verifies that an unpublished course is rejected before requesting a seat reservation:

~~~ts
import { expect, it, vi } from "vitest";
import { LocalDate } from "../src/core/domain/local-date";
import { RegisterEnrollment } from
  "../src/core/application/register-enrollment";

it("rejects unpublished course without reserving a seat", async () => {
  const opens = LocalDate.fromIso("2026-12-01");
  const closes = LocalDate.fromIso("2026-12-31");
  const registrar = {
    registerIfSeatAvailable: vi.fn(),
  };
  const useCase = new RegisterEnrollment(
    {
      async findById() {
        return {
          id: "CLEAN-101",
          status: "draft" as const,
          enrollmentOpensOn: opens,
          enrollmentClosesOn: closes,
        };
      },
    },
    registrar,
    { today: () => LocalDate.fromIso("2026-12-15") },
  );

  const result = await useCase.execute({
    courseId: "CLEAN-101",
    learnerId: "learner-7",
    requestedStartDate: null,
  });

  expect(result).toEqual({ kind: "course_not_published" });
  expect(registrar.registerIfSeatAvailable).not.toHaveBeenCalled();
});

it("does not call registrar when date is outside enrollment window", async () => {
  const registrar = { registerIfSeatAvailable: vi.fn() };
  const useCase = new RegisterEnrollment(
    {
      async findById() {
        return {
          id: "CLEAN-101",
          status: "published" as const,
          enrollmentOpensOn: LocalDate.fromIso("2026-12-01"),
          enrollmentClosesOn: LocalDate.fromIso("2026-12-20"),
        };
      },
    },
    registrar,
    { today: () => LocalDate.fromIso("2026-12-15") },
  );

  const result = await useCase.execute({
    courseId: "CLEAN-101",
    learnerId: "learner-7",
    requestedStartDate: LocalDate.fromIso("2026-12-21"),
  });

  expect(result).toEqual({ kind: "outside_enrollment_window" });
  expect(registrar.registerIfSeatAvailable).not.toHaveBeenCalled();
});
~~~

Use case tests verify **business decisions** and port call ordering. To verify correctness when multiple requests race for the last seat, you need integration tests against a real database/adapter with two concurrent transactions; sequential fakes cannot prove atomicity.

### 11.3. Additional Tests

| Layer | Cases That Should Be Tested |
| --- | --- |
| Request parser/controller | Missing path, array/null body, wrong types, malformed date, missing principal, oversized body |
| Value Object | Leap years, month ends, non-existent dates, non-standard formats |
| Domain/use case | Draft course, outside window, not found, unauthorized actor, invalid state data |
| Outbound adapter | Unique constraint, conditional update, transaction rollback, DB errors |
| Integration/concurrency | Two requests racing for the last seat, duplicate requests, two requests for same learner/course |
| HTTP contract | Status, JSON fields, error codes, no leaked stack traces or internal data |

## 12. Common Mistakes When Controllers Take on Too Much Responsibility

| Symptom | Consequence | Fix |
| --- | --- | --- |
| Controller queries ORM and decides eligibility | Business rules enforced only via HTTP | Move decisions to use case/domain; access data via ports |
| Controller accepts `learnerId` from body | Client can impersonate someone else | Read actor from authenticated principal |
| Controller passes raw `Request` to use case | Core depends on framework | Create a protocol-neutral command |
| Date regex used instead of full validation | Well-shaped string represents a non-existent date | Parse into a Value Object that validates calendar dates |
| Controller checks capacity then inserts separately | Race condition; capacity can be exceeded | Port uses transaction/atomic update and unique constraint |
| All errors caught and returned as 400 | DB/server outages mistaken for bad requests | Classify errors; use a global exception handler |
| Controller calculates price, discounts, or benefits | Rules duplicated across HTTP, CLI, and workers | Move to domain service/use case |
| Controller instantiates repositories/clients directly | Composition root scattered | Inject input port; bootstrap wires implementations |
| Same DTO used for JSON and domain entity | Exposes internal fields; schema changes force core changes | Adapter mappers and clear output/input models |
| Controller has too many business branches | Hard to test and hard to reuse use case | Keep controller focused on input translation and orchestration |

## 13. Process for Designing a New Controller

When building a new endpoint, follow this sequence:

1. **Read the protocol contract:** route, query, headers, body, response, error codes, sizes, and request limits.
2. **List data sources:** which field comes from path, which from body, which principal supplies actor/tenant; never trust client-asserted identity data.
3. **Define schema and parsing:** required/optional types, date/money/ID formats, null semantics, string and array bounds.
4. **Create a neutral input command:** containing only the facts the use case needs, without framework objects.
5. **Place business decisions in the core:** course status, permissions, windows, quotas, conditions, and invariants.
6. **Design outbound ports if I/O is needed:** repositories, gateways, or atomic registrars; state contract guarantees clearly.
7. **Map outcomes and errors:** application results to HTTP responses; never let HTTP status codes flow inward into the domain.
8. **Test each layer:** parser/controller, domain/use case, adapter contracts, and integration/concurrency per risk.
9. **Wire in the composition root:** framework route invokes controller; controller receives input port; use case receives outbound ports.

### Review Checklist

- Does the controller know only protocol details and input/output models?
- Is every input bound from the right source?
- Is any field trusted from the body when it should come from the principal?
- Does parsing check types and formats before calling the use case?
- Do Value Objects/domain protect invariants if the use case is called from another channel?
- Are business conditions duplicated in the controller?
- Is there any race condition between checking and writing data?
- Are request errors, business rejections, and infrastructure errors distinguished?
- Does the core import any framework or concrete adapter?
- Are there tests confirming the controller skips the use case on bad requests and the use case has no HTTP dependency?

## 14. Practice Questions

1. A request has a well-formed `courseId`, but the course is in `draft` status. Is this a parsing error or a business decision? Why?
2. If `startDate` is the string `2026-02-30`, how should the controller handle it? Why is regex checking alone insufficient?
3. Why should a controller not read `learnerId` from the request body in an enrollment endpoint?
4. An endpoint checks `confirmedCount < capacity` and then calls insert. Why can this condition still fail when two requests run concurrently?
5. If the database times out, should the endpoint return 404 or `COURSE_NOT_FOUND`?
6. When moving an endpoint from HTTP to a message consumer, which rules must continue to be enforced?

**Hints:** (1) business decision belonging to domain/use case; (2) parse via Value Object validating calendar dates; (3) prevent impersonation, read actor from trusted principal; (4) two requests can both read the last seat, requiring atomic update/transaction/constraint; (5) no, timeout is an infrastructure error; (6) all publication, enrollment window, permission, duplication, and capacity policies must remain enforced by the use case/domain.

## 15. Conclusion

A Controller in Clean Architecture is an **inbound adapter**, responsible for binding, parsing, structural/format validation, and translating data into an input command. It obtains the actor from a trusted authentication context, invokes the input port, and translates application outcomes into protocol responses. The Controller does not own decisions on whether a course is open for enrollment, whether a learner has permission, whether seats remain, or whether a registration already exists.

When **input validation** is cleanly separated from **domain invariants and business decisions**, the same use case can be invoked from HTTP, CLI, or workers while obeying a single set of rules. Adapters can change with frameworks and protocols; entities, use cases, boundaries, and policies in the inner rings stay independent, easy to test, and easy to refactor under the Dependency Rule.
