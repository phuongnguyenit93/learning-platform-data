# Distinguishing Request DTOs, Use Case Input, Output Models, and Domain Models

In Clean Architecture, data can appear in multiple shapes even when referring to the same operation. A course enrollment request arriving over HTTP is **protocol data**; the command that a Use Case needs for processing is **application data**; the state and rules of learners, courses, and enrollments belong in the **domain model**; the result returned by a Use Case is the **output model**. When sent back to the client, the output may be further transformed into a **response DTO**.

These structures may share several overlapping fields, but they **do not inherently share the same responsibility, lifecycle, or reasons to change**. Confusing them typically leads to two problems: business logic becomes directly coupled to the API/framework, and internal data is unintentionally exposed externally.

This lesson belongs to the **DTOs and Boundary Data** chapter of the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE` module. The module's goal is to apply Clean Architecture to separate business policies from UI, databases, and frameworks according to the **Dependency Rule**; to design Entities, Use Cases, boundaries, adapters, composition roots, and dependency tests so that systems remain easy to change.

**Lesson objectives:** distinguish the four model types by *owner, semantics, dependency direction, and consumer*; know how to map them across boundaries without leaking sensitive information or pulling outer-layer types into the core.

## 1. Four concepts, four responsibilities

| Type | Who usually owns it? | What does it serve? | Example in enrollment |
| --- | --- | --- | --- |
| **Request DTO** | HTTP/message/CLI input adapter or protocol contract | Represents incoming data over a specific channel | JSON body containing `courseId` |
| **Use Case Input** | Application/Use Case | Describes the complete data the Use Case needs to fulfill its goal | Authenticated `learnerId` + `courseId` |
| **Domain Model** | Domain: Entity, Value Object, domain policy | Represents business rules, valid state, identity, and domain behavior | `Learner`, `Course`, `Enrollment` |
| **Use Case Output Model** | Application/Use Case | Returns a stable, meaningful result for the operation | `enrollmentId`, `courseId`, enrollment timestamp |
| **Response DTO** *(additional distinction)* | Output adapter/presenter or API contract | Represents the result according to the consuming protocol/channel | HTTP 201 with ISO 8601 `enrolledAt` |

**A Request DTO is not a Use Case Input**, even when they often share the same fields. A Request DTO is shaped by URL/body/header layout, API versioning, and serializers; a Use Case Input expresses an application goal that an HTTP controller, CLI, or message consumer can all supply.

**An Output Model is not a Domain Model**. An output model may be constructed from an Entity, but it should contain only the information intended for the next consuming step, rather than exporting a domain object with all of its internal state and methods.

**A Response DTO does not necessarily match the Output Model**. If the same Use Case serves both REST and CLI, each adapter can present the result differently without modifying application policy.

### Easily confused terms

- `DTO` stands for *Data Transfer Object*: a structure used to exchange data across a boundary. DTOs are typically simple and contain no business behavior.
- `Input Model` or `Input DTO` in Clean Architecture is sometimes the **Use Case Input** itself; the word “DTO” here **does not mean** an HTTP-layer object.
- `Output Model` or `Response Model` in Use Case literature usually refers to the **Use Case Output**; an “HTTP Response DTO” is a separate concept belonging to the adapter.
- `Domain Model` is not merely a data type: it encompasses Entities, Value Objects, and policies/behaviors that protect invariants.

## 2. Looking at the full path of data

Suppose we have an API:

~~~http
POST /enrollments
Authorization: Bearer <token>
Content-Type: application/json

{
  "courseId": "course-42"
}
~~~

The client **does not have the authority** to decide who performs the enrollment simply by self-declaring `learnerId` in the body. HTTP middleware authenticates the token and provides the verified identity to the controller.

Data flow:

~~~mermaid
flowchart TD
    CLIENT["Client / HTTP JSON"] --> REQ["HTTP Request DTO<br/>courseId"]
    AUTH["Authenticated principal<br/>trusted learnerId"] --> MAPIN["Input mapper"]
    REQ --> MAPIN
    MAPIN --> INPUT["EnrollLearnerInput<br/>learnerId + courseId"]
    INPUT --> UC["EnrollLearner Use Case"]
    UC --> DOMAIN["Domain model<br/>Learner, Course, Enrollment"]
    UC --> PORT["Output ports<br/>readers, writer"]
    ADAPTER["Persistence adapter<br/>SQL row ↔ Domain"] --> PORT
    UC --> OUT["EnrollLearnerOutput<br/>enrollmentId + timestamp"]
    OUT --> MAPOUT["Output mapper / Presenter"]
    MAPOUT --> RESP["HTTP Response DTO<br/>201 + ISO enrolledAt"]
~~~

This diagram illustrates the **processing flow and data mapping**. It does not mean that Domain depends back on HTTP blocks.

**Source-code** dependency direction to protect:

~~~mermaid
flowchart LR
    HTTP["HTTP adapters<br/>Request/Response DTO"] --> APP["Application<br/>Input/Output model, Use Case, ports"]
    APP --> DOMAIN["Domain<br/>Entity, Value Object"]
    DB["Database adapters<br/>Rows / SQL"] --> APP
    DB --> DOMAIN
    ROOT["Composition root"] --> HTTP
    ROOT --> DB
    ROOT --> APP
~~~

At runtime, a Use Case may invoke an output port so the adapter executes SQL. However, **application source code only imports inward contracts**, never an ORM client, router, or HTTP types.

## 3. Request DTO: the shape of data at the entry gate

A Request DTO describes the data a protocol delivers to the application. It can be influenced by:

- How HTTP splits data across body, path parameters, query parameters, and headers.
- Field naming conventions, date/time formats, string enums, and monetary amounts in JSON.
- API versioning and backward compatibility rules with older clients.
- Parsing/validation libraries and OpenAPI/JSON Schema standards.
- Validation rules and permissions for reading fields.

Example body for the enrollment API:

~~~typescript
// adapters/http/EnrollHttpRequestDto.ts
export type EnrollHttpRequestDto = Readonly<{
  courseId: string;
}>;

export class InvalidHttpBody extends Error {
  constructor() {
    super("INVALID_REQUEST_BODY");
  }
}

export function parseEnrollHttpBody(raw: unknown): EnrollHttpRequestDto {
  if (raw === null || typeof raw !== "object" || Array.isArray(raw)) {
    throw new InvalidHttpBody();
  }

  const value = raw as Record<string, unknown>;
  const courseId = value.courseId;

  if (typeof courseId !== "string" ||
      courseId.trim().length === 0 ||
      courseId.length > 100) {
    throw new InvalidHttpBody();
  }

  return { courseId: courseId.trim() };
}
~~~

This is **runtime data validation**; declaring `EnrollHttpRequestDto` in TypeScript **does not** prove that arbitrary JSON is valid. Avoid code like:

~~~typescript
// WRONG: type casting is not validation.
const requestDto = rawJson as EnrollHttpRequestDto;
~~~

The length check in the example is an illustrative boundary limit, not a universal course ID rule for every product. If a course code has its own domain rules, the Entity/Value Object must continue to enforce them.

### Data arriving from multiple locations

Suppose another API has the path `/courses/:courseId/enrollments` and an `Idempotency-Key` header. The controller may parse three sources: path, header, and identity from middleware. Yet the Use Case can still accept a single input containing the data with **application meaning**.

Do not force the Use Case to accept `HttpRequest` just because the initial values arrive from multiple places.

## 4. Use Case Input: a goal-oriented contract, not an HTTP-oriented one

Use Case Input answers: **“To accomplish this goal, what does the application need to know?”**

~~~typescript
// application/EnrollLearner.ts
export type EnrollLearnerInput = Readonly<{
  learnerId: string;
  courseId: string;
}>;
~~~

Compared to the Request DTO in section 3, this input adds `learnerId`. That is intentional: identity comes from an **authenticated source**, not from a body field that the user can arbitrarily alter.

A controller can construct the input as follows:

~~~typescript
const httpDto = parseEnrollHttpBody(request.body);

const input: EnrollLearnerInput = {
  learnerId: authenticatedPrincipal.learnerId,
  courseId: httpDto.courseId
};

const result = await useCase.execute(input);
~~~

**Do not equate client-supplied input data with actor identity.** If there is a Use Case for an administrator enrolling on behalf of a learner, the input needs to distinguish `actorId` and `targetLearnerId` along with an appropriate authorization policy.

### Why does input belong to the application layer?

If a CLI invokes:

~~~text
learning enroll --course course-42
~~~

The CLI adapter can obtain the Learner ID from the authenticated session and construct the exact same `EnrollLearnerInput`. A message consumer can build the same input from an event trusted under its contract. **There is no need to change the Use Case signature** merely because the transport differs.

Inputs typically have little or no behavior. Decisions such as “reject if the course is closed” belong to a domain policy/Entity; the Use Case coordinates the policy. An input should not be a mirror of an entire Entity with every updatable property.

## 5. Domain Model: data with identity, invariants, and behavior

The Domain Model is not responsible for mirroring how HTTP JSON or SQL rows are structured. It protects policies meaningful to the business, for example:

- A suspended learner is not eligible to enroll.
- A closed course does not accept new enrollments.
- An Enrollment has an identity, a learner–course association, and a valid creation timestamp.

Minimal example:

~~~typescript
// domain/Enrollment.ts
export class Learner {
  constructor(
    readonly id: string,
    private readonly active: boolean
  ) {
    if (!id.trim()) throw new Error("INVALID_LEARNER_ID");
  }

  canEnroll(): boolean {
    return this.active;
  }
}

export class Course {
  constructor(
    readonly id: string,
    private readonly enrollmentOpen: boolean
  ) {
    if (!id.trim()) throw new Error("INVALID_COURSE_ID");
  }

  isEnrollmentOpen(): boolean {
    return this.enrollmentOpen;
  }
}

export class Enrollment {
  constructor(
    readonly id: string,
    readonly learnerId: string,
    readonly courseId: string,
    readonly enrolledAtEpochMs: number
  ) {
    if (![id, learnerId, courseId].every(
      value => value.trim().length > 0
    )) {
      throw new Error("INVALID_ENROLLMENT_IDENTITY");
    }
    if (!Number.isSafeInteger(enrolledAtEpochMs) ||
        enrolledAtEpochMs < 0) {
      throw new Error("INVALID_ENROLLMENT_TIME");
    }
  }
}
~~~

The Entities in this example are trimmed down to illustrate domain data. A real system may add an Aggregate Root, Value Objects for IDs/timestamps, and state transition methods. What remains constant is that **domain code does not import Request DTOs, Response DTOs, ORM entities, or HTTP frameworks**.

### Domain Model is not synonymous with database model

An ORM model may contain:

- Schema foreign-key fields, technical columns, `version`, `deletedAt`.
- Decorators, proxies, lazy loading, and driver-specific types.
- Query-loaded relations.
- Fields used for durable storage rather than business concepts.

Conversely, an Entity may have behaviors that do not map directly to a single column. The adapter is responsible for translating between the two models when they need to be separated.

## 6. Use Case Output Model: results with application semantics

An Output Model describes **what the Use Case achieved and what data the consumer needs to know**. It does not need to contain every property of an Entity.

~~~typescript
// application/EnrollLearner.ts
export type EnrollLearnerOutput = Readonly<{
  enrollmentId: string;
  courseId: string;
  enrolledAtEpochMs: number;
}>;

export type EnrollLearnerRejection =
  | "INVALID_INPUT"
  | "LEARNER_NOT_FOUND"
  | "COURSE_NOT_FOUND"
  | "LEARNER_SUSPENDED"
  | "COURSE_CLOSED"
  | "ALREADY_ENROLLED";

export type EnrollLearnerResult =
  | Readonly<{ kind: "SUCCESS"; output: EnrollLearnerOutput }>
  | Readonly<{ kind: "REJECTED"; reason: EnrollLearnerRejection }>;
~~~

Here:

- `EnrollLearnerOutput` is the **success data**.
- `EnrollLearnerResult` is the **operation outcome**, encompassing both success and expected rejection branches.
- The HTTP adapter can choose `201 Created`, the CLI can print a text line, and a message consumer can emit a reply event. The application layer **contains no HTTP status codes**.
- `enrolledAtEpochMs` keeps the timestamp as a presentation-neutral value. The HTTP adapter can convert it to an ISO 8601 string; a UI screen can format it by locale.

**An output model is not a projection of the entire Entity.** For instance, `Learner` might carry a suspension status or personal details; returning the entire Learner just because the controller needs an enrollment ID would expose unnecessary information.

## 7. Complete Use Case example: accepting input, using domain, returning output

An enrollment Use Case typically needs to read Learner/Course, run domain checks, and persist an Enrollment. Below is an example focused on **contracts and mapping**, independent of HTTP/database.

~~~typescript
// application/EnrollLearnerUseCase.ts
import { Learner, Course, Enrollment } from "../domain/Enrollment";
import {
  EnrollLearnerInput,
  EnrollLearnerOutput,
  EnrollLearnerResult
} from "./EnrollLearner";

export interface LearnerReader {
  findById(id: string): Promise<Learner | null>;
}

export interface CourseReader {
  findById(id: string): Promise<Course | null>;
}

export interface EnrollmentWriter {
  // The adapter must prevent duplicate writes for a Learner/Course pair,
  // even when multiple requests arrive concurrently.
  createIfAbsent(
    enrollment: Enrollment
  ): Promise<"CREATED" | "ALREADY_ENROLLED">;
}

export interface EnrollmentIdGenerator {
  next(): string;
}

export interface Clock {
  nowEpochMs(): number;
}

export class EnrollLearnerUseCase {
  constructor(
    private readonly learners: LearnerReader,
    private readonly courses: CourseReader,
    private readonly enrollments: EnrollmentWriter,
    private readonly ids: EnrollmentIdGenerator,
    private readonly clock: Clock
  ) {}

  async execute(input: EnrollLearnerInput): Promise<EnrollLearnerResult> {
    if (!input.learnerId.trim() || !input.courseId.trim()) {
      return { kind: "REJECTED", reason: "INVALID_INPUT" };
    }

    const learner = await this.learners.findById(input.learnerId);
    if (!learner) {
      return { kind: "REJECTED", reason: "LEARNER_NOT_FOUND" };
    }
    if (!learner.canEnroll()) {
      return { kind: "REJECTED", reason: "LEARNER_SUSPENDED" };
    }

    const course = await this.courses.findById(input.courseId);
    if (!course) {
      return { kind: "REJECTED", reason: "COURSE_NOT_FOUND" };
    }
    if (!course.isEnrollmentOpen()) {
      return { kind: "REJECTED", reason: "COURSE_CLOSED" };
    }

    const enrollment = new Enrollment(
      this.ids.next(),
      learner.id,
      course.id,
      this.clock.nowEpochMs()
    );

    const write = await this.enrollments.createIfAbsent(enrollment);
    if (write === "ALREADY_ENROLLED") {
      return { kind: "REJECTED", reason: "ALREADY_ENROLLED" };
    }

    const output: EnrollLearnerOutput = {
      enrollmentId: enrollment.id,
      courseId: enrollment.courseId,
      enrolledAtEpochMs: enrollment.enrolledAtEpochMs
    };

    return { kind: "SUCCESS", output };
  }
}
~~~

Looking at the boundaries:

1. **Input** contains only the values needed for the goal; there is no `Request` or header.
2. **Domain objects** are returned by the readers, enabling the Use Case to invoke domain behaviors instead of querying rows and manually interpreting every field.
3. **Output port** `EnrollmentWriter` defines the storage action and business outcome; the adapter is responsible for preventing duplicates.
4. **Output model** is explicitly constructed from the success data without exposing the Entity.
5. **Error outcomes** are application codes, not HTTP codes or database-specific exceptions.

**Limitation of this example:** eligibility evaluation relies on a snapshot read before writing. If a Course has seat limits, concurrent status changes, or rules that can change in the interim, the adapter/transaction must re-verify invariants at commit time. This is a consistency requirement, **not a DTO responsibility**.

If retries after timeouts are needed, idempotency and uncertain commit outcomes must also be designed into the appropriate input/port/workflow. Do not assume `createIfAbsent` alone solves every system-wide retry issue.

## 8. Response DTO: transforming output into API contract data

The Use Case Output has `enrolledAtEpochMs`; the HTTP response wants an ISO 8601 string and may omit internal data.

~~~typescript
// adapters/http/EnrollHttpResponseDto.ts
import { EnrollLearnerOutput } from "../../application/EnrollLearner";

export type EnrollHttpResponseDto = Readonly<{
  enrollmentId: string;
  courseId: string;
  enrolledAt: string;
}>;

export function toHttpResponse(
  output: EnrollLearnerOutput
): EnrollHttpResponseDto {
  return {
    enrollmentId: output.enrollmentId,
    courseId: output.courseId,
    enrolledAt: new Date(output.enrolledAtEpochMs).toISOString()
  };
}
~~~

This is an **application output → HTTP response DTO** conversion. The ISO 8601 format here is an API contract choice. If a mobile app later needs Unix epoch timestamps, that adapter can use a different format without changing how Domain represents Enrollment.

For an application with only one channel where the output already matches the contract completely, a plain data type may intentionally be reused as the Response DTO. Splitting layers unnecessarily just to increase file count is a form of overengineering. However, **never place HTTP or ORM types inside the core just to save a single mapping step**.

## 9. HTTP Controller wiring the conversions together

A controller can coordinate request parsing, authenticated identity, the Use Case, and the presenter:

~~~typescript
// adapters/http/EnrollController.ts
import {
  EnrollLearnerUseCase
} from "../../application/EnrollLearnerUseCase";
import {
  parseEnrollHttpBody,
  InvalidHttpBody
} from "./EnrollHttpRequestDto";
import { toHttpResponse } from "./EnrollHttpResponseDto";

type AuthenticatedPrincipal = Readonly<{
  learnerId: string;
}>;

type HttpRequest = Readonly<{
  body: unknown;
  principal?: AuthenticatedPrincipal;
}>;

type HttpResponse = Readonly<{
  status: number;
  body: unknown;
}>;

export class EnrollController {
  constructor(private readonly useCase: EnrollLearnerUseCase) {}

  async handle(request: HttpRequest): Promise<HttpResponse> {
    // principal is assumed to be produced by trusted authentication middleware.
    if (!request.principal) {
      return { status: 401, body: { code: "UNAUTHENTICATED" } };
    }

    let dto;
    try {
      dto = parseEnrollHttpBody(request.body);
    } catch (error) {
      if (error instanceof InvalidHttpBody) {
        return { status: 400, body: { code: "INVALID_REQUEST_BODY" } };
      }
      throw error;
    }

    const result = await this.useCase.execute({
      learnerId: request.principal.learnerId,
      courseId: dto.courseId
    });

    if (result.kind === "SUCCESS") {
      return { status: 201, body: toHttpResponse(result.output) };
    }

    const status =
      result.reason === "INVALID_INPUT" ? 400 :
      result.reason === "LEARNER_NOT_FOUND" ||
      result.reason === "COURSE_NOT_FOUND" ? 404 : 409;

    return { status, body: { code: result.reason } };
  }
}
~~~

This is an illustrative controller independent of Express or NestJS. A concrete framework can adapt `HttpResponse` into its native response object. The `404` and `409` error mapping in the example is an **API convention**; anti-enumeration rules, authentication, or error identification in a real product may require a different mapping.

Crucial security point: the controller takes `learnerId` from `request.principal` produced by trusted middleware, **not from a `learnerId` field freely submitted by the client**. Even if the client includes that field, the parser only reads `courseId` and grants no ability for the caller to alter identity.

The Use Case should still enforce necessary authorization policies if the same Use Case is invoked from multiple entry points. Boundary mapping cannot replace authorization.

## 10. Do not pass raw domain models across boundaries

A shortcut that reduces code at high risk:

~~~typescript
// ANTI-PATTERN: returning a raw domain object or ORM object.
async function handle() {
  const enrollment = await repository.findEnrollment(...);
  return JSON.stringify(enrollment);
}
~~~

There are at least four problems:

- **Data leakage**: the domain or ORM object may contain personal data, internal flags, tokens, or moderation states.
- **Coupling**: adding or renaming a domain property can inadvertently alter the API response.
- **Unpredictable serialization**: private fields, circular references, lazy-loaded relations, getters, or Dates can produce unexpected JSON.
- **Loss of contract control**: consumers do not know which fields are guaranteed to exist, which types are stable, or which version is in use.

The solution is **intentional projection**:

~~~typescript
type EnrollmentSummaryOutput = Readonly<{
  enrollmentId: string;
  courseId: string;
  createdAtEpochMs: number;
}>;

function toEnrollmentSummary(enrollment: Enrollment): EnrollmentSummaryOutput {
  return {
    enrollmentId: enrollment.id,
    courseId: enrollment.courseId,
    createdAtEpochMs: enrollment.enrolledAtEpochMs
  };
}
~~~

Output contains only the necessary information, not a copy of every Entity field. A “flat DTO” is not automatically safe: you must explicitly evaluate which fields the actor is authorized to see.

## 11. A DTO is not a Value Object

Both DTOs and Value Objects can be small objects with few fields, yet their **roles differ**.

| Criterion | DTO | Value Object |
| --- | --- | --- |
| Purpose | Carry data across a boundary | Represent a meaningful domain value |
| Behavior | Usually contains no domain logic | May enforce invariants and domain operations |
| Equality | Not necessarily defined | Usually based on its constituent values |
| Validity rules | Reflects the channel/operation contract | Protects validity regardless of channel |
| Changes when | JSON/API/version or Use Case input-output changes | Value rules within the domain change |
| Example | `{ amountMinor, currency }` from JSON | `Money.ofMinorUnits(amount, currency)` |

Example of an API requiring a monetary amount:

~~~typescript
type TuitionHttpDto = {
  amountMinor: number;
  currency: string;
};

// Untrusted DTO data is parsed/validated
// before being converted into Money in the domain.
const money = Money.ofMinorUnits(dto.amountMinor, parsedCurrency);
~~~

Here `Money` is an illustrative VO, and `parsedCurrency` is a value validated against the domain's supported currency set. A DTO may have the exact same two fields, yet cannot replace rules like “non-negative amount, safe integer, valid currency”.

Similarly, an **ORM row** such as `{ tuition_minor_units, currency_code }` is not a Value Object either; the database adapter can map it into `Money`.

## 12. Validation: three distinct layers of responsibility

Good validation means **checking the right kind of condition in the right place**, rather than dumping all validation into a single layer.

| Check | Where does it belong? | Example |
| --- | --- | --- |
| **Protocol syntax** | HTTP/message adapter | Body is a JSON object, `courseId` is a string |
| **Sufficient data for the operation** | Use Case Input boundary / Use Case | Both learner ID and course ID are present to execute |
| **Access permissions** | Application/domain policy with trusted identity | Whether the actor is allowed to enroll on someone else's behalf |
| **Domain invariants** | Entity/Value Object/Domain Service | A closed Course does not accept enrollments |
| **Atomic write conditions** | Port contract + persistence adapter | Unique enrollment and capacity under concurrent requests |
| **Response conventions** | Presenter/output adapter | Mapping errors to HTTP status codes and bodies |

Domain invariants should not be checked only in the controller: a Use Case can be invoked from a CLI, message queue, or tests. Conversely, `Express.Request`, JSON Schema, or HTTP status codes should not be placed inside an Entity.

### Absent data, null, and empty string are not the same

Especially for partial update (`PATCH`) requests:

~~~json
{}
~~~

may mean **do not change the title**; whereas

~~~json
{"title": null}
~~~

may mean **clear the title**, or be rejected if the domain forbids an empty title; and

~~~json
{"title": ""}
~~~

may be an invalid string. If a mapper writes `title: dto.title || oldTitle`, it collapses distinct cases into one.

The Use Case input should express **change intent** explicitly, for example:

~~~typescript
type UpdateCourseTitleInput =
  | Readonly<{ courseId: string; changeTitle: false }>
  | Readonly<{ courseId: string; changeTitle: true; title: string }>;
~~~

A PATCH endpoint can use this union after distinguishing an absent field, `null`, or a string. That way, the Use Case does not need to know HTTP's “absent field in JSON” rule while still clearly understanding the business intent.

## 13. Rules for time, money, and evolving data types

A DTO should not accidentally introduce ambiguous policy. Common error-prone fields include:

- **Time**: ISO strings with timezone/offset, UTC instants, calendar dates without a timezone, and durations are distinct concepts.
- **Money**: integer minor units, decimal strings, and JSON floats are not equivalent; currency and rounding rules must be explicit.
- **IDs**: a client string may carry an external format, while the domain may use a normalized Value Object/ID.
- **Lists**: does the request send the full array, individual add/remove operations, or is element ordering significant?
- **Enums**: an older API client may not recognize new values; a versioning and fallback strategy is needed.

Example with enrollment timestamp:

~~~typescript
// Use Case Output: timestamp in milliseconds since Unix epoch.
type EnrollLearnerOutput = {
  enrollmentId: string;
  enrolledAtEpochMs: number;
};

// Response DTO: API presentation format.
type EnrollmentResponseDto = {
  enrollmentId: string;
  enrolledAt: string; // ISO 8601 in this example
};
~~~

When converting from output to response, the adapter is responsible for verifiable formatting; never format a Date using the server's implicit local locale.

For decimal values requiring high precision, do not assume `number` is always appropriate. You may need a `Money` VO and a mapper that accepts/emits decimal strings or minor-unit integers under an explicit contract.

## 14. Persistence adapters also have their own boundary data

A database has a storage model that does not necessarily resemble an Entity. An adapter can receive query results as rows and convert them into domain objects before returning them through a repository port.

~~~typescript
// adapters/persistence/SqlCourseReader.ts
import { Course } from "../../domain/Enrollment";
import { CourseReader } from "../../application/EnrollLearnerUseCase";

type CourseRow = {
  course_id: string;
  enrollment_open: boolean;
};

interface SqlClient {
  oneOrNone<T>(
    sql: string,
    parameters: readonly unknown[]
  ): Promise<T | null>;
}

export class SqlCourseReader implements CourseReader {
  constructor(private readonly db: SqlClient) {}

  async findById(courseId: string): Promise<Course | null> {
    const row = await this.db.oneOrNone<CourseRow>(
      "SELECT course_id, enrollment_open FROM courses WHERE course_id = $1",
      [courseId]
    );

    if (!row) return null;

    return new Course(row.course_id, row.enrollment_open);
  }
}
~~~

`SqlClient` is kept minimal to illustrate the adapter contract; real SQL and transactions depend on the database. The crucial dependency direction is:

- `SqlCourseReader` (outer) imports `CourseReader` (application) and `Course` (domain).
- `CourseReader` does not import `CourseRow`.
- `Course` does not import ORM entities or SQL types.

When the schema renames `enrollment_open` to `is_open`, the adapter can change without forcing Domain or Use Case to change merely because of a column name.

## 15. One Use Case, multiple adapters: keeping input/output stable

Suppose an enrollment operation has three entry points:

| Entry point | Initial request | Mapped to Use Case Input |
| --- | --- | --- |
| **HTTP REST** | JSON body and authenticated principal | Trusted `learnerId` + `courseId` |
| **Internal CLI** | `enroll --learner L --course C`, privileges from admin session | Input carrying appropriate actor/privilege context per application policy |
| **Message consumer** | Event from a trusted system | Source-verified, parsed, and field-mapped input |

Adapters may differ in DTO shape yet still invoke the same Use Case if the **goal and authorization policy are identical**. If the admin CLI is allowed to enroll on someone else's behalf while HTTP self-service is not, the input may need to distinguish actor and subject, or use two Use Cases with clearly designed policies.

When adding a new channel, ask yourself: **“Do we need to change the policy for achieving the goal, or only write an adapter to translate data?”** If only the invocation mechanism changes, the adapter is where the change belongs.

### When do you not need all four classes?

Separating by responsibility **does not mean** creating a class for every box in the diagram. In a small application, plain data types with identical structure and identical semantics can be intentionally reused.

Only split when there is a practical reason, such as:

- The API contract needs independent versioning from the Use Case.
- Identity/permissions are enriched from a trusted source.
- Output needs to redact sensitive fields, format dates, or convert units.
- The Use Case is invoked by multiple adapters with different conventions.
- A Domain Entity has behaviors/lifecycles quite different from the transferred data.

**Do not save a mapping step by letting the application import types defined by the controller or ORM.** When field names coincide but ownership differs, a small mapping function is usually a valuable boundary.

## 16. Security and data contract stability

Risks commonly emerge when conflating request/response DTOs with domain models:

### 16.1. Mass assignment (overwriting disallowed fields)

~~~typescript
// ANTI-PATTERN: client can send extra fields such as isAdmin, ownerId, status...
Object.assign(domainEntity, request.body);
~~~

Clients should not gain permission to modify every Entity property simply because those properties exist on the object. Use an allowlist and named domain methods such as `course.rename(title)` or `enrollment.cancel()`. Fields like `createdAt`, `approvedBy`, and `ownerId` are typically determined by the system or an authorized actor.

### 16.2. Leaking sensitive data via output

If the output uses the raw Learner object, the API might accidentally return private emails, lock status, billing details, or internal data. The Output Model must reflect **the exact purpose and access permissions**, not whichever fields are easiest to grab.

### 16.3. Coupling to API versions

An API might switch `course_id` to `courseId` or add version-specific fields. If Domain imports HTTP DTOs, format changes bleed into business policy. Placing mapping in the adapter ensures format changes do not automatically mutate Entities.

### 16.4. Data from external systems is not automatically trusted

A message consumer or repository row is also a boundary. Verify contracts, event signatures/sources, or persisted conditions when needed. An `as Course` cast does not turn a database row into a valid Entity; it must pass through a mapper/factory.

## 17. Testing conversions and boundaries

There are at least four test groups worth writing.

### 17.1. Parsing Request DTO: invalid data is rejected

~~~typescript
// tests/EnrollHttpRequestDto.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import {
  parseEnrollHttpBody
} from "../adapters/http/EnrollHttpRequestDto";

test("parser only extracts valid courseId", () => {
  const parsed = parseEnrollHttpBody({
    courseId: " course-42 ",
    learnerId: "forged-learner"
  });

  assert.deepEqual(parsed, { courseId: "course-42" });
});

test("parser rejects invalid data types", () => {
  assert.throws(
    () => parseEnrollHttpBody({ courseId: 42 }),
    /INVALID_REQUEST_BODY/
  );
});
~~~

The test confirms that a client-supplied `learnerId` field never enters the parsed Request DTO.

### 17.2. Use Case receives proper input and does not depend on HTTP

~~~typescript
// tests/EnrollLearnerUseCase.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import { Learner, Course } from "../domain/Enrollment";
import { EnrollLearnerUseCase } from "../application/EnrollLearnerUseCase";

test("Use Case returns plain output on successful enrollment", async () => {
  const useCase = new EnrollLearnerUseCase(
    { findById: async id => new Learner(id, true) },
    { findById: async id => new Course(id, true) },
    { createIfAbsent: async () => "CREATED" },
    { next: () => "enrollment-1" },
    { nowEpochMs: () => 1767225600000 }
  );

  const result = await useCase.execute({
    learnerId: "learner-1",
    courseId: "course-42"
  });

  assert.deepEqual(result, {
    kind: "SUCCESS",
    output: {
      enrollmentId: "enrollment-1",
      courseId: "course-42",
      enrolledAtEpochMs: 1767225600000
    }
  });
});
~~~

This test only requires fake ports; it boots neither an HTTP server nor a database. It protects the **Use Case Input/Output contract** and result semantics, without testing JSON mapping.

### 17.3. Presenter converts time types accurately

~~~typescript
// tests/EnrollHttpResponseDto.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import { toHttpResponse } from "../adapters/http/EnrollHttpResponseDto";

test("application output is formatted into response DTO", () => {
  const response = toHttpResponse({
    enrollmentId: "enrollment-1",
    courseId: "course-42",
    enrolledAtEpochMs: 1767225600000
  });

  assert.deepEqual(response, {
    enrollmentId: "enrollment-1",
    courseId: "course-42",
    enrolledAt: "2026-01-01T00:00:00.000Z"
  });
});
~~~

### 17.4. Integration test for the persistence adapter

Use a test database to verify:

- SQL rows are converted into valid `Course` instances.
- Non-domain fields (such as version/schema metadata) do not leak ORM types into the Use Case.
- Duplicate-enrollment prevention constraints hold even under concurrent requests.
- Schema changes are handled or clearly flagged by the mapper without producing invalid Entities.

In addition, **architecture tests** should block imports from domain/application into controllers, frameworks, and ORMs. Unit tests returning the right output can still miss coupling if source code imports the wrong types.

## 18. Workflow for designing boundary data in a project

When adding a new Use Case, you can follow these steps in order:

1. **Describe the user goal**, without starting from existing database tables or JSON payloads.
2. **Define the Use Case Input**: the required data, including actor/subject if authorization applies.
3. **Build the Domain Model**: Entities, Value Objects, and behaviors protecting invariants; keep them unaware of transport.
4. **Define the Use Case Output and errors**: what consumers must distinguish, without returning full domain state.
5. **Design Request DTOs** for each adapter: path/body/header/event shapes and parsing rules.
6. **Map trusted data into input**: authenticated identity must not be arbitrarily taken from the body.
7. **Create an output mapper/Response DTO** when formatting, visibility, or API versioning differs from application output.
8. **Define output ports and persistence mappers**: convert rows/SDK responses into inner types or meaningful data.
9. **Wire everything in the composition root**, so controllers and persistence adapters depend on inner contracts.
10. **Test each boundary**, especially runtime parsing, sensitive data, timestamps/money, and schema migrations.

### Review checklist

- [ ] Can the Use Case signature be read without knowing endpoints, HTTP headers, or ORMs?
- [ ] Are Request DTOs parsed from `unknown` data rather than merely type-cast?
- [ ] Do actor and permissions come from an authenticated source rather than client mass assignment?
- [ ] Does the Domain Model enforce invariants and behavior without containing framework DTOs?
- [ ] Does the Use Case Output contain only necessary information without returning live domain objects?
- [ ] Are business errors and infrastructure errors separated, with protocol error mapping in the adapter?
- [ ] Do timestamps, monetary amounts, enums, and null/absent fields have explicit contracts?
- [ ] Does the database adapter map rows to domain without returning ORM models through ports unintentionally?
- [ ] Can API versions evolve their representation without forcing domain changes?
- [ ] Do tests verify mapping, visibility, outcomes, and dependency direction?

## 19. Practice questions

**A.** An HTTP body sends `{ "courseId": "C1", "learnerId": "L2" }`; middleware authenticates user `L1`. For a self-enrollment Use Case, which `learnerId` goes into the input?

**Answer:** `L1` from the authenticated identity. Never trust `L2` self-declared by the client. If an admin is allowed to enroll on someone else's behalf, design a separate input/policy distinguishing actor and target learner.

**B.** A Request DTO and a Use Case Input have the exact same two fields. Is it mandatory to create two separate classes with their own constructors/mappers?

**Answer:** Not mandatory. If they share the same semantics, leak no protocol details, and require no independent versioning, a plain type can be intentionally reused. When reasons to change diverge, separating contracts protects the boundary.

**C.** A controller returns a `Course` Entity directly because the JSON serializer can handle it. What can go wrong?

**Answer:** Internal fields may leak, responses may change unintentionally when the domain evolves, lazy loading or unexpected serialization issues may occur, and the API becomes coupled to the Entity lifecycle. Define explicit output/response DTOs instead.

**D.** `UseCase.execute()` returns `{ httpStatus: 201, body: ... }`. Is there an issue with the dependency direction?

**Hint:** The Use Case contains HTTP concepts. It should return an application result; the HTTP adapter decides the status code and response structure.

**E.** A PATCH endpoint receives `{ "title": null }`. The mapper writes `title: dto.title || oldTitle`. Is this accurate?

**Answer:** No, if the business distinguishes omitting a field, clearing a field, and an empty string. You must define the semantics of each state and map them to the appropriate application intent.

**F.** The database renames column `enrollment_open` to `is_open`, while the domain still uses `Course.isEnrollmentOpen()`. Which parts usually need to change?

**Answer:** The persistence adapter and SQL mapper. Domain does not need to change simply because a column name changed.

**G.** Use Case output returns Epoch milliseconds, while mobile wants an ISO string. Where should the conversion happen?

**Answer:** In the output adapter/presenter for the mobile API. The Use Case should not depend on UI formatting rules when the result's meaning has not changed.

**H.** Is checking `amountMinor: number` in the Request DTO enough to guarantee a valid `Money` value?

**Answer:** Not yet. Safe integer checks, bounds, currency validation, and domain invariants must still be enforced in the appropriate Value Object/factory, alongside type checks in the adapter.

## 20. Summary

Clearly distinguishing boundary data models helps Clean Architecture **keep policy on the inside and communication formats on the outside**.

- **Request DTO**: data structured for an external channel, requiring runtime parsing/validation and influenced by protocol/API versions.
- **Use Case Input**: an application contract describing the data needed to fulfill a goal, free of `HttpRequest` or ORM types.
- **Domain Model**: Entities, Value Objects, and business behavior; maintains invariants, identity, and domain rules independent of frameworks.
- **Use Case Output Model**: success or error outcomes meaningful to the operation; does not expose entire Domain Entities by default.
- **Response DTO**: channel/API-specific presentation of the output, including date formatting, field names, and HTTP status codes decided by the adapter.
- **Mappers and adapters**: connect contracts together, enabling UI, database, or transport changes with minimal impact on policy code.
- **Boundary testing**: verifies untrusted input handling, access permissions, date/money types, response security, and dependency direction.

A useful design litmus test is: **“If we replace REST with a CLI, change the database schema, or bump the JSON API version, would the business model and Use Case logic be forced to change just because of data formatting?”** If the answer is “yes,” re-examine type ownership and the missing mappings at the boundary.
