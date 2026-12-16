# Placing Mappers and Translators on the Side That Knows Both Models

One of the most important boundaries in **Clean Architecture** is the boundary between **models owned by business policy** and **models owned by user interfaces, databases, or external systems**. Those models may talk about the same course, payment, or enrollment, yet they do not necessarily share field names, statuses, measurement units, or semantics.

When converting from one model to another, the design question is not just "how do we write a `map()` function?", but also **"Where must the conversion function live so source code still depends in the right direction?"**

**Principle of this lesson:** place mappers or translators on the **side permitted to know both the source model and the target model**. Across many Clean Architecture boundaries, that is the **outer interface adapter**: controllers know Request DTOs and Use Case Inputs; persistence adapters know database rows and Entities; third-party integrations know provider responses and application ports. Never force Entities or Use Cases to import types belonging to databases, HTTP frameworks, or SDKs.

This lesson belongs to the **Interface Adapter** chapter of the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE` module. The module focuses on applying Clean Architecture under the **Dependency Rule**, separating business policy from UI, databases, and frameworks, and designing Entities, Use Cases, boundaries, adapters, composition roots, and dependency tests for safer refactoring when technologies change.

**After this lesson, learners will be able to** identify the owner of each model, distinguish mappers from translators, choose where boundary conversions belong, manage semantic differences, and test so outer-layer changes do not leak into domain policy.

## 1. The Problem: Models Describing the Same Concept Are Not Equivalent

Suppose a learning platform needs to answer: "Is this course still open for enrollment?"

At least four data representations may exist in the system:

| Model | Owned by | Illustrative data | Reason to change |
| --- | --- | --- | --- |
| **HTTP Request DTO** | HTTP input adapter | `{ courseId: "course-42" }` | Endpoint, query/body, API version changes |
| **Use Case Input** | Application | `{ courseId: "course-42" }` | Task requirement changes |
| **SQL Row** | Persistence adapter | `{ course_id, lifecycle_state, seat_limit, registered_count }` | Schema, ORM, or database changes |
| **Course Entity** | Domain | `Course(id, status, seatLimit, registeredCount)` + behavior | Invariants and business language changes |
| **Use Case Output / HTTP Response** | Application / output adapter | Availability status, seats remaining | Application result or presentation contract changes |

Although `course_id` and `courseId` hold the same value in this example, they **do not share the same owner**. The SQL field serves storage; the input serves intent; the Entity guards validity; the response serves API consumers.

If the Domain Entity knows SQL's `lifecycle_state` column, renaming a column can force changes to domain code. If a Use Case knows `Express.Request` or `Prisma.CourseRow`, it depends on a layer that may change more frequently and has nothing directly to do with policy.

**Mappers/translators are boundary conversion mechanisms that let each side keep its own contract**, not merely cosmetics for renaming variables.

## 2. How Do Mappers and Translators Differ?

In practice, many projects call both `mapper`. Still, making this relative distinction helps identify which conversions risk distorting business rules.

### Mapper: Converting Structure or Representation

A **Mapper** usually converts one model into another once semantic equivalence is established:

- `course_id` → `courseId`.
- `created_at_epoch_ms` → `createdAtEpochMs`.
- SQL row → Entity constructor or factory.
- Use Case Output → JSON response containing only publishable fields.

Minimal example:

~~~typescript
type CourseRow = { course_id: string; title: string };
type CourseSummary = { courseId: string; title: string };

function toCourseSummary(row: CourseRow): CourseSummary {
  return {
    courseId: row.course_id,
    title: row.title
  };
}
~~~

This conversion is mainly about **structure and field names**. Even so, mappers must still watch for missing values, wrong types, or sensitive fields; no mapper is unconditionally trivial.

### Translator: Translating Semantics Between Two Models

A **Translator** (semantic translator) must understand the meaning on both sides:

- A provider returns `"awaiting_review"`; the application expects `"PENDING"`.
- A legacy SQL schema stores `0` for "unlimited"; the domain uses `null` for that value.
- Another system represents money as a decimal string; the domain uses integer minor units or `Money`.
- Both systems use the word "active," yet one means **account still enabled** while the other means **paid**.

A translator must not guess meaning by string matching or blind enum casting. It needs **verified semantic contracts, policies for unrecognized cases, and tests**.

| Aspect | Mapper | Translator |
| --- | --- | --- |
| Primary focus | Shape and representation | Semantics across two systems or contexts |
| Example | `row.course_id` → `course.id` | `"live"` in legacy schema → domain status `PUBLISHED`, if defined accurately |
| Main risk | Dropped fields, wrong types, timezone bugs | Misinterpreting statuses, units, or rules |
| Typical location | Controllers, presenters, persistence adapters | Integration adapters, anti-corruption layers, versioned persistence mappers |
| Testing focus | Shapes, fields, appropriate round-trips | Semantic branches, new statuses, incompatibilities |

Class names do not decide nature. A `toDomain()` function may perform both mapping and translation. What matters is making its **responsibilities and knowledge limits** explicit.

## 3. Placement Rule: Depend Inward Toward Policy

In Clean Architecture, the Dependency Rule requires source code in outer layers to depend on inner contracts/policies, **never the reverse**.

~~~mermaid
flowchart TB
    subgraph OUTER["Outer Ring: Interface Adapters / Infrastructure"]
        HTTP["HTTP Controller<br/>Request DTO + Response DTO"]
        SQL["SQL Adapter<br/>CourseRow + SQL Mapper"]
        EXT["Provider Adapter<br/>External DTO + Translator"]
    end

    subgraph INNER["Inner Ring"]
        APP["Application<br/>Input / Output / Ports / Use Case"]
        DOMAIN["Domain<br/>Entity / Value Object / Policy"]
    end

    HTTP --> APP
    SQL --> APP
    SQL --> DOMAIN
    EXT --> APP
    APP --> DOMAIN
~~~

Arrows depict **source code dependencies**, not that data must flow one way only. During request handling, data travels from HTTP into Domain and back out; **that does not justify importing outer-layer types inward**.

### Only the Side Knowing Both Models Can Convert

For an HTTP controller:

- It knows Request DTOs owned by the HTTP adapter.
- It is permitted to import `GetCourseAvailabilityInput` owned by the application.
- Therefore, **the controller or a mapper in the HTTP adapter** is the right place to convert Request DTO → Use Case Input.

For a SQL adapter:

- It knows `CourseRow` and ORM/database types.
- It is permitted to import the `Course` Entity and `CourseReader` output port.
- Therefore, the **persistence adapter** is the right place to convert Row → Domain Model.

**Never place mappings on the side that only knows one model.** Entities must not learn about HTTP DTOs just to host a mapper; Use Cases should not learn about SQL Rows just to "avoid writing an adapter."

## 4. Matrix for Choosing Mapper/Translator Placement

| Conversion | Preferred location | Why |
| --- | --- | --- |
| HTTP body/query/path → Use Case Input | **HTTP input adapter** | Only the adapter knows HTTP syntax and application input types |
| Authenticated principal → actor ID in input | **Input adapter**, paired with inner authz policy | Identity must come from an authenticated source |
| Use Case Output → HTTP/GraphQL response | **Presenter/output adapter** | API format/version belongs to the outer channel |
| Database Row/ORM model → Entity/VO | **Persistence adapter** | Rows and DB schemas belong to infrastructure |
| Entity/VO → Database Row/ORM model | **Persistence adapter** | Domain does not know how it is stored |
| Provider API response → application port result | **Integration adapter / translator** | Must know both provider DTOs and use case contracts |
| Application command → provider SDK request | **Integration adapter / translator** | Must translate units, IDs, and enums per external API |
| Message/event DTO → Use Case Input | **Message consumer adapter** | Incoming events follow external protocols |
| Use Case Output → Outbound Domain Event payload | **Output adapter/event publisher** if payload belongs to external system | Keeps broker schemas out of domain imports |
| Entity → Pure Use Case Output | **Use Case or inner presenter**, depending on contract | Both types belong inside; no ORM/HTTP needed |
| Internal Value Object → Internal Value Object | **Domain**, when it is a domain operation/policy | Do not push domain logic outward merely because it's named "map" |

**Important exception:** there is no rule saying *every* mapper must live in an interface adapter. If both models are owned by application/domain, constructing output in a Use Case or using a domain factory is appropriate. The rule is **never introduce reverse imports or couple policy to external mechanisms**.

## 5. Running Example: Checking Course Enrollment Availability

We will implement this flow:

1. HTTP receives `courseId` from outside.
2. Controller parses into a Request DTO, then constructs Use Case Input.
3. Use Case calls the `CourseReader` port.
4. SQL adapter reads the row; a mapper creates the `Course` Entity.
5. Entity returns the decision "available, full, or not open."
6. Use Case builds the Output Model.
7. HTTP presenter converts the Output Model into a Response DTO.

To focus on mappers, this example **only reads availability** rather than performing enrollment. That does not imply an "available" reading remains valid when a user later clicks enroll; write operations still need transactions/constraints to guarantee consistency.

~~~mermaid
sequenceDiagram
    participant Client
    participant H as HTTP Controller
    participant UC as GetCourseAvailability
    participant P as CourseReader port
    participant DB as SQL Adapter
    participant E as Course Entity

    Client->>H: GET courseId
    H->>H: Parse Request DTO → Input
    H->>UC: execute(input)
    UC->>P: findById(courseId)
    P->>DB: Runtime dispatch via port
    DB->>DB: SQL Row → Domain (mapper)
    DB-->>P: Course
    P-->>UC: Course
    UC->>E: availability()
    E-->>UC: Domain decision
    UC-->>H: Output model
    H->>H: Output → HTTP Response DTO
    H-->>Client: JSON
~~~

In this diagram, `Course Entity` is an object returned by the SQL adapter; there is no separate networked Entity service. `CourseReader port` is defined by the application, and the SQL adapter is its implementation.

## 6. Domain Model: Unaware of JSON, SQL, or Providers

First, the domain enforces invariants and expresses state in business terms.

~~~typescript
// domain/Course.ts
export type CourseStatus = "DRAFT" | "PUBLISHED" | "ARCHIVED";

export type CourseAvailability = Readonly<{
  kind: "AVAILABLE" | "FULL" | "NOT_OPEN";
  seatsRemaining: number | null;
}>;

export class Course {
  constructor(
    readonly id: string,
    readonly status: CourseStatus,
    readonly seatLimit: number | null,
    readonly enrolledCount: number
  ) {
    if (!id.trim()) throw new Error("INVALID_COURSE_ID");

    if (!["DRAFT", "PUBLISHED", "ARCHIVED"].includes(status)) {
      throw new Error("INVALID_COURSE_STATUS");
    }

    if (!Number.isSafeInteger(enrolledCount) || enrolledCount < 0) {
      throw new Error("INVALID_ENROLLED_COUNT");
    }

    if (seatLimit !== null &&
        (!Number.isSafeInteger(seatLimit) ||
         seatLimit <= 0 ||
         enrolledCount > seatLimit)) {
      throw new Error("INVALID_SEAT_LIMIT");
    }
  }

  availability(): CourseAvailability {
    if (this.status !== "PUBLISHED") {
      return { kind: "NOT_OPEN", seatsRemaining: null };
    }

    if (this.seatLimit === null) {
      return { kind: "AVAILABLE", seatsRemaining: null };
    }

    const remaining = this.seatLimit - this.enrolledCount;

    return remaining === 0
      ? { kind: "FULL", seatsRemaining: 0 }
      : { kind: "AVAILABLE", seatsRemaining: remaining };
  }
}
~~~

Illustrative rules:

- Only `PUBLISHED` accepts enrollments.
- `seatLimit: null` means no seat cap is set.
- `enrolledCount` is non-negative and must not exceed a set limit.
- `NOT_OPEN` makes no promise about remaining seats since the course is not open for enrollment.

These decisions **belong to the domain**, not the SQL mapper. If the rule "ARCHIVED courses cannot accept enrollments" changes, the domain can change without modifying HTTP response field mapping.

Note: the constructor accepts typed domain data. TypeScript does not verify objects coming from JSON/DB at runtime; adapters must parse/validate before calling the constructor, while the constructor keeps invariants as the final line of defense.

## 7. Application Contract: Output Port, Input, and Output Models

The application describes the operation via contracts independent of HTTP and databases.

~~~typescript
// application/GetCourseAvailability.ts
import { Course } from "../domain/Course";

export type GetCourseAvailabilityInput = Readonly<{
  courseId: string;
}>;

export interface CourseReader {
  findById(courseId: string): Promise<Course | null>;
}

export type GetCourseAvailabilityOutput = Readonly<{
  courseId: string;
  availability: "AVAILABLE" | "FULL" | "NOT_OPEN";
  seatsRemaining: number | null;
}>;

export type GetCourseAvailabilityResult =
  | Readonly<{
      kind: "SUCCESS";
      output: GetCourseAvailabilityOutput;
    }>
  | Readonly<{
      kind: "NOT_FOUND";
    }>;

export class GetCourseAvailability {
  constructor(private readonly courses: CourseReader) {}

  async execute(
    input: GetCourseAvailabilityInput
  ): Promise<GetCourseAvailabilityResult> {
    const course = await this.courses.findById(input.courseId);

    if (!course) {
      return { kind: "NOT_FOUND" };
    }

    const decision = course.availability();

    return {
      kind: "SUCCESS",
      output: {
        courseId: course.id,
        availability: decision.kind,
        seatsRemaining: decision.seatsRemaining
      }
    };
  }
}
~~~

The Use Case creates output from domain information because both `Course` and this output are **inner concepts**. This is not the place to handle SQL column names, JSON formats, or odd provider enums.

In a real system, `courseId` input can be wrapped in a `CourseId` Value Object and checked at the boundary. For a public read-only Use Case, actor identity may be unnecessary; if the data is restricted to paying learners, the input needs an appropriate authorization context.

## 8. Mapper at the HTTP Input Adapter

The HTTP adapter knows the request shape of the channel it serves, so it is responsible for **reading untrusted data, validating syntax, and creating Use Case Input**.

~~~typescript
// adapters/http/CourseAvailabilityRequestMapper.ts
import {
  GetCourseAvailabilityInput
} from "../../application/GetCourseAvailability";

export class InvalidCourseRequest extends Error {
  constructor() {
    super("INVALID_COURSE_REQUEST");
  }
}

export type CourseAvailabilityRequestDto = Readonly<{
  courseId: string;
}>;

export function parseCourseAvailabilityRequest(
  raw: unknown
): CourseAvailabilityRequestDto {
  if (raw === null || typeof raw !== "object" ||
      Array.isArray(raw)) {
    throw new InvalidCourseRequest();
  }

  const value = raw as Record<string, unknown>;
  const id = value.courseId;

  if (typeof id !== "string" ||
      id.trim().length === 0 ||
      id.length > 100) {
    throw new InvalidCourseRequest();
  }

  return { courseId: id.trim() };
}

export function toUseCaseInput(
  dto: CourseAvailabilityRequestDto
): GetCourseAvailabilityInput {
  return { courseId: dto.courseId };
}
~~~

The example separates two steps:

1. `unknown → Request DTO`: validates the actual shape of the incoming request.
2. `Request DTO → Use Case Input`: converts HTTP syntax into the application contract.

Here they differ by very little, so simple projects may merge the two steps. **What must stay intact** is that the mapper belongs to the HTTP adapter, never forcing the Use Case to know `req.params`, `req.query`, or framework `Request` types.

When adding a CLI adapter, the CLI parses command-line flags into the exact same `GetCourseAvailabilityInput` without touching the Use Case.

### Mapping Must Not Discard Verified Identity

For Use Cases requiring login, the adapter pulls `actorId` from the principal created by authentication middleware. **Never take actor IDs from a client-supplied body** if the contract forbids it. Placing a mapper outside does not permit bypassing authorization policy inside the application.

## 9. Mapper at the Persistence Adapter: SQL Row → Entity

The persistence adapter knows both the DB schema and the domain Entity. It is the right side to translate column names and storage conventions into domain values.

Suppose the current schema uses:

| Database column | Value | Domain meaning |
| --- | --- | --- |
| `course_id` | `"course-42"` | `Course.id` |
| `lifecycle_state` | `"draft"` | `DRAFT` |
| `lifecycle_state` | `"live"` | `PUBLISHED` |
| `lifecycle_state` | `"retired"` | `ARCHIVED` |
| `seat_limit` | `NULL` | Unlimited |
| `registered_count` | Non-negative integer | Number of enrolled learners |

**These status mappings are illustrative conventions confirmed for this example**, not universal equivalents. In another system, `live` might mean "listed on site" before registration actually opens; translators must follow real contracts.

~~~typescript
// adapters/persistence/courseRowMapper.ts
import { Course, CourseStatus } from "../../domain/Course";

export type SqlCourseRow = Readonly<{
  course_id: string;
  lifecycle_state: string;
  seat_limit: number | null;
  registered_count: number;
}>;

export class PersistenceContractError extends Error {
  constructor(readonly code: string) {
    super(code);
  }
}

function translateLifecycle(state: string): CourseStatus {
  switch (state) {
    case "draft": return "DRAFT";
    case "live": return "PUBLISHED";
    case "retired": return "ARCHIVED";
    default:
      throw new PersistenceContractError("UNKNOWN_COURSE_LIFECYCLE");
  }
}

export function rowToCourse(row: SqlCourseRow): Course {
  if (typeof row.course_id !== "string" ||
      typeof row.lifecycle_state !== "string") {
    throw new PersistenceContractError("INVALID_COURSE_ROW");
  }

  if (!Number.isSafeInteger(row.registered_count) ||
      (row.seat_limit !== null &&
       !Number.isSafeInteger(row.seat_limit))) {
    throw new PersistenceContractError("INVALID_COURSE_ROW");
  }

  return new Course(
    row.course_id,
    translateLifecycle(row.lifecycle_state),
    row.seat_limit,
    row.registered_count
  );
}
~~~

This mapper knows both `SqlCourseRow` and `Course`. The domain knows **CourseStatus**, not the schema's `draft/live/retired` strings.

If `lifecycle_state` becomes `publication_state` or if the DB changes lowercase enums to numeric codes, the mapper changes locally **without forcing Use Case and Domain edits merely because storage format changed**.

### Why Not Return ORM Objects to the Use Case?

ORM rows can carry decorators, proxies, lazy-loading sessions, transaction tokens, or technical fields. Returning them directly through `CourseReader` implicitly couples the application to DB structure. Reading a property might even fire unexpected queries. Adapters should return **valid Entities or data matching the port contract**, never passing ORM objects straight inside by default.

## 10. Persistence Adapter Implements Port Without Pulling SQL into the Core

~~~typescript
// adapters/persistence/SqlCourseReader.ts
import { CourseReader } from "../../application/GetCourseAvailability";
import { Course } from "../../domain/Course";
import {
  SqlCourseRow, rowToCourse
} from "./courseRowMapper";

interface SqlClient {
  oneOrNone<T>(
    statement: string,
    values: readonly unknown[]
  ): Promise<T | null>;
}

export class SqlCourseReader implements CourseReader {
  constructor(private readonly db: SqlClient) {}

  async findById(courseId: string): Promise<Course | null> {
    const row = await this.db.oneOrNone<SqlCourseRow>(
      `SELECT course_id, lifecycle_state, seat_limit, registered_count
       FROM courses
       WHERE course_id = $1`,
      [courseId]
    );

    if (row === null) return null;
    return rowToCourse(row);
  }
}
~~~

`SqlClient` is an illustrative abstraction owned by the adapter, not an API of a concrete SQL library. Queries use parameter `$1` rather than interpolating HTTP IDs into SQL strings. The mapper knows nothing about HTTP controllers; the reader does not force the domain to import SQL.

**Technical note on TypeScript:** the generic annotation `oneOrNone<SqlCourseRow>` is a compile-time assumption, not runtime verification of what the DB actually returned. For sources with schema-drift risk, the adapter needs runtime decoding before or inside the mapper—such as a schema validator or checking each field from `unknown`.

A persisted data error must not be arbitrarily converted into "not found" or "course not open" so the Use Case keeps running normally. Raise a clear contract error, observe it, and handle migrations properly.

### Write-Side Mapping

When a Use Case asks to save a Course, the persistence adapter can convert domain state into columns:

~~~typescript
// adapters/persistence/courseWriteMapper.ts
import { Course } from "../../domain/Course";

export type SqlCourseWrite = Readonly<{
  course_id: string;
  lifecycle_state: "draft" | "live" | "retired";
  seat_limit: number | null;
  registered_count: number;
}>;

function assertNever(_state: never): never {
  throw new Error("UNSUPPORTED_COURSE_STATUS");
}

function toSqlLifecycle(
  status: Course["status"]
): SqlCourseWrite["lifecycle_state"] {
  switch (status) {
    case "DRAFT": return "draft";
    case "PUBLISHED": return "live";
    case "ARCHIVED": return "retired";
    default: return assertNever(status);
  }
}

export function courseToRow(course: Course): SqlCourseWrite {
  return {
    course_id: course.id,
    lifecycle_state: toSqlLifecycle(course.status),
    seat_limit: course.seatLimit,
    registered_count: course.enrolledCount
  };
}
~~~

Write-side mapping also belongs to the adapter: **Entities do not have `toPrismaModel()` or `toSqlRow()` methods just for ORM convenience**.

`toSqlLifecycle()` enumerates every state and uses `assertNever()` for compile-time exhaustiveness checking: if `CourseStatus` gains a new value not yet handled by the mapper, TypeScript flags an error instead of silently falling back to `retired`. At runtime, an unexpected value bypassing type checks also fails loudly instead of mapping into fake valid data.

## 11. Mapper at the Output Adapter: Output Model → Response DTO

Use Case Output belongs to the application; HTTP client representation belongs to the output adapter/presenter.

~~~typescript
// adapters/http/CourseAvailabilityResponseMapper.ts
import {
  GetCourseAvailabilityOutput
} from "../../application/GetCourseAvailability";

export type AvailabilityHttpResponseDto = Readonly<{
  courseId: string;
  canEnroll: boolean;
  availabilityCode: "OPEN" | "FULL" | "CLOSED";
  seatsRemaining: number | null;
}>;

export function toHttpResponse(
  output: GetCourseAvailabilityOutput
): AvailabilityHttpResponseDto {
  const code: AvailabilityHttpResponseDto["availabilityCode"] =
    output.availability === "AVAILABLE" ? "OPEN" :
    output.availability === "FULL" ? "FULL" :
    "CLOSED";

  return {
    courseId: output.courseId,
    canEnroll: output.availability === "AVAILABLE",
    availabilityCode: code,
    seatsRemaining: output.seatsRemaining
  };
}
~~~

The illustrative HTTP response uses `OPEN/FULL/CLOSED` per the public contract, while the application uses `AVAILABLE/FULL/NOT_OPEN`. That translation lives in the HTTP adapter because **the Use Case does not need to know public enum names or response versions**.

Computing `canEnroll` as a derived boolean carries API meaning. If "AVAILABLE" also requires checking permissions, tuition, or per-learner limits, do not return `true` solely from capacity; the contract must specify whether this reflects **general availability** or a **specific actor's enrollment eligibility**.

### Controller Coordinating the Mappers

~~~typescript
// adapters/http/CourseAvailabilityController.ts
import {
  GetCourseAvailability
} from "../../application/GetCourseAvailability";
import {
  parseCourseAvailabilityRequest,
  toUseCaseInput,
  InvalidCourseRequest
} from "./CourseAvailabilityRequestMapper";
import { toHttpResponse } from "./CourseAvailabilityResponseMapper";

type HttpRequest = Readonly<{ params: unknown }>;
type HttpResult = Readonly<{ status: number; body: unknown }>;

export class CourseAvailabilityController {
  constructor(private readonly useCase: GetCourseAvailability) {}

  async handle(req: HttpRequest): Promise<HttpResult> {
    let input;

    try {
      const dto = parseCourseAvailabilityRequest(req.params);
      input = toUseCaseInput(dto);
    } catch (error) {
      if (error instanceof InvalidCourseRequest) {
        return { status: 400, body: { code: "INVALID_COURSE_REQUEST" } };
      }
      throw error;
    }

    const result = await this.useCase.execute(input);

    if (result.kind === "NOT_FOUND") {
      return { status: 404, body: { code: "COURSE_NOT_FOUND" } };
    }

    return {
      status: 200,
      body: toHttpResponse(result.output)
    };
  }
}
~~~

The controller knows HTTP statuses, input/output mappers, and the Use Case; the Use Case **does not know HTTP responses**. Never catch every error to return `404`: database errors or incompatible persisted data are operational failures, distinct from a missing resource.

## 12. Translator at the Integration Adapter: Preventing Third-Party Contract Leaks

SQL is not the only place needing mappers. Payment services, CRMs, external LMSs, or message brokers also have their own data types and states.

Suppose a Use Case needs to know whether a payment is **confirmed, pending, or declined**. The application must not import Payment SDK types:

~~~typescript
// ANTI-PATTERN: application coupled to provider.
interface BadPaymentReader {
  retrieve(id: string): Promise<ExternalSdk.TransactionResponse>;
}
~~~

Instead, the application owns a port matching its needs:

~~~typescript
// application/ports/PaymentSettlementReader.ts
export type SettlementObservation =
  | Readonly<{ kind: "CONFIRMED"; externalReference: string }>
  | Readonly<{ kind: "PENDING"; externalReference: string }>
  | Readonly<{ kind: "DECLINED"; externalReference: string }>;

export interface PaymentSettlementReader {
  inspect(paymentId: string): Promise<SettlementObservation>;
}
~~~

The adapter knows both the provider and the application contract, so it performs the translation:

~~~typescript
// adapters/payment/PaymentProviderTranslator.ts
import {
  SettlementObservation
} from "../../application/ports/PaymentSettlementReader";

export type ProviderPaymentDto = Readonly<{
  transaction_id: string;
  state: string;
}>;

export class UnsupportedProviderState extends Error {
  constructor() {
    super("UNSUPPORTED_PROVIDER_PAYMENT_STATE");
  }
}

export function translatePaymentState(
  provider: ProviderPaymentDto
): SettlementObservation {
  if (!provider.transaction_id.trim()) {
    throw new Error("INVALID_PROVIDER_PAYMENT_REFERENCE");
  }

  switch (provider.state) {
    case "complete":
      return {
        kind: "CONFIRMED",
        externalReference: provider.transaction_id
      };
    case "awaiting_review":
      return {
        kind: "PENDING",
        externalReference: provider.transaction_id
      };
    case "rejected":
      return {
        kind: "DECLINED",
        externalReference: provider.transaction_id
      };
    default:
      throw new UnsupportedProviderState();
  }
}
~~~

Statuses `complete/awaiting_review/rejected` are **hypothetical protocol values for this example**. Only map `complete → CONFIRMED` if documentation and business teams confirm "complete" means the exact outcome the Use Case needs. In real payment systems, `authorized`, `captured`, and `settled` can differ significantly.

For a new status like `manual_review_extended`, **do not** blindly map it to `CONFIRMED` or `DECLINED`. Provide an "unrecognized" path or dedicated integration error, monitor it, and reconcile. If the business needs to preserve unknown statuses, the port can add a controlled `UNKNOWN` state—an intentional contract change, not a reflex to catch exceptions and press on.

### Adapter Calling the Provider

~~~typescript
// adapters/payment/ProviderPaymentReader.ts
import {
  PaymentSettlementReader,
  SettlementObservation
} from "../../application/ports/PaymentSettlementReader";
import {
  ProviderPaymentDto,
  translatePaymentState
} from "./PaymentProviderTranslator";

interface ProviderClient {
  getPayment(reference: string): Promise<ProviderPaymentDto>;
}

interface PaymentReferenceLookup {
  getProviderReference(paymentId: string): Promise<string>;
}

export class ProviderPaymentReader implements PaymentSettlementReader {
  constructor(
    private readonly client: ProviderClient,
    private readonly references: PaymentReferenceLookup
  ) {}

  async inspect(paymentId: string): Promise<SettlementObservation> {
    const providerReference =
      await this.references.getProviderReference(paymentId);

    const dto = await this.client.getPayment(providerReference);
    return translatePaymentState(dto);
  }
}
~~~

The Use Case passes the **application's payment ID**, and the adapter resolves the provider reference and returns a business outcome. This illustrates an **Anti-Corruption Layer**: keeping another system's language and states from bleeding into the core.

## 13. When Does an Anti-Corruption Layer Deserve Its Own Submodule?

A small mapper in a controller suffices when only renaming fields. When an external system has **distinct concepts, lifecycles, and rules**, translation becomes a substantial cluster of responsibilities:

- Each provider has different statuses, retry rules, and error codes.
- One external object may correspond to multiple domain objects.
- Currencies, timezones, schema versions, or IDs require reconciliation.
- One logical operation may require multiple provider calls to complete.
- Must handle cases where a producer sends a newer version the consumer does not yet recognize.

In such cases, the adapter can house a **translator/anti-corruption submodule** containing parsers, validation, semantic mapping, error mapping, and contract tests. Avoid stuffing everything into one giant `mapData()` function.

~~~mermaid
flowchart LR
    UC["Use Case"] --> PORT["PaymentSettlementReader port"]
    AD["Provider Adapter"] --> PORT
    AD --> REF["Reference Mapper"]
    AD --> TRANS["Status Translator"]
    AD --> ERR["Provider Error Translator"]
    AD --> SDK["Provider SDK / API"]
~~~

**Anti-corruption** does not mean blocking all external data. It is the layer ensuring the inside **never has to adopt provider concepts as domain concepts**. File layout can be simple or structured depending on the degree of divergence.

## 14. Handling Enums, Nulls, Time, and Money When Translating

Hard-to-spot bugs usually lie not in field names, but in **values that look equivalent yet mean different things**.

### Enums: Do Not Cast Blindly

~~~typescript
// ANTI-PATTERN
const status = row.lifecycle_state as CourseStatus;
~~~

`as CourseStatus` only reassures TypeScript at compile time without checking runtime data. If the DB holds `"live_pending"`, the Entity could receive an unsupported status. Use a translator with explicit branches and test unrecognized values.

### Null, Absent, and Default

- SQL `NULL` may mean "unlimited seats"; JSON `null` may mean "clear limit"; those two **correspond only if the contract states so**.
- An **omitted** field in a PATCH request usually means "leave unchanged," unlike `null` or an empty string.
- Avoid `value || default` when `false` or `0` is valid data.
- Never pull legacy schema defaults into the domain without explicit migration rules.

### Time: Instants Differ from Local Dates

An external API might return `"2026-12-10T09:00:00+07:00"`; the application may use UTC epoch milliseconds or a time Value Object. The adapter must parse timezones explicitly and reject malformed strings.

Never convert timestamps using methods tied to the server's local timezone when the contract specifies a global instant. If the data is a **calendar study date** (date only, no timezone), do not force everything into timestamps either.

### Money and Measurement Units

A provider might send amounts as decimal strings while the domain uses `Money` in integer minor units. Translators must know currency and rounding rules. Never perform arbitrary binary floating-point math on money, and never assume every currency has two decimal places.

The same principle applies to storage sizes (bytes/KiB), lengths (meters/centimeters), and durations (seconds/milliseconds). **Units are part of the contract**, not just comments.

### Mappings Are Not Always Invertible

- Response DTOs may drop internal fields to avoid leaking data.
- DB schemas may collapse distinct states into one column.
- Providers may return only generic codes instead of granular reasons.

Therefore, do not assume `toDomain(toExternal(x)) === x` for every model. State explicitly **which fields are preserved, which are omitted, and what must round-trip**.

## 15. Do Not Confuse Mapping with Validation and Domain Policy

Three responsibilities may appear side by side at a boundary, yet should remain distinct.

| Responsibility | Question | Example |
| --- | --- | --- |
| **Protocol parsing / validation** | Does the data match the external format? | JSON body is an object, `courseId` is a string |
| **Mapping / translation** | Which target concept does this representation correspond to? | `"live"` from DB → `PUBLISHED` |
| **Domain invariant / policy** | Is this value/action valid in the business domain? | `enrolledCount ≤ seatLimit`; unpublished course blocks enrollment |

A mapper can call domain factories to enforce invariants, yet **must not duplicate all domain rules inside every mapper**. For example, the SQL mapper translates `NULL → null`, while `Course` checks that the seat limit is not smaller than the number of enrolled learners.

Conversely, the domain must not depend on the database to understand what `"live"` means in a SQL column; the translator keeps that detail on the outside.

### Translation Errors Must Carry Proper Semantics

An API client sending a malformed body should receive a validation error such as HTTP 400. However, a corrupted persisted database row **must not be reported to users as if they entered bad input**. A provider returning an unsupported enum is also a contract/integration problem, not necessarily "payment declined."

Categories to distinguish:

- `InvalidRequestBody`: HTTP source failed structural checks.
- `PersistenceContractError`: row disagrees with published schema/mapping.
- `UnsupportedProviderState`: provider contract changed or diverged.
- `DomainInvariantViolation`: converted values fail domain constraints.

Outer adapters handle logging, retries, alerts, and protocol status mapping. The domain must not import HTTP/SQL SDK errors.

## 16. One Use Case, Many Adapters: Do Not Build an "Omniscient" Mapper

Suppose the same course-availability Use Case is invoked from:

1. HTTP GET, extracting `courseId` from path.
2. CLI `course availability --id course-42`.
3. Message consumer receiving `CourseAvailabilityRequested`.

Each adapter parses differently yet produces `GetCourseAvailabilityInput`. Do not build a `GlobalInputMapper` accepting `HttpRequest | CliArgs | MessagePayload` and importing every protocol library into the application.

~~~mermaid
flowchart LR
    HTTP["HTTP mapper"] --> IN["GetCourseAvailabilityInput"]
    CLI["CLI mapper"] --> IN
    MSG["Message mapper"] --> IN
    IN --> UC["GetCourseAvailability"]
    UC --> OUT["GetCourseAvailabilityOutput"]
    OUT --> JSON["HTTP presenter"]
    OUT --> TEXT["CLI formatter"]
~~~

The **Interface Segregation Principle** applies here too: each adapter should know only the models, inputs, and outputs it actually uses.

If two outer mappers share similar logic, share a **pure helper** in a common layer permitted to know those types, or extract truly domain-owned rules into a Value Object. Never create an inner shared module that forces itself to import HTTP requests/SQL rows just to save a few duplicate lines.

## 17. Organizing Source Code and Translator Placement

An illustrative layout:

~~~text
src/
  domain/
    Course.ts
  application/
    GetCourseAvailability.ts
    ports/
      PaymentSettlementReader.ts
  adapters/
    http/
      CourseAvailabilityController.ts
      CourseAvailabilityRequestMapper.ts
      CourseAvailabilityResponseMapper.ts
    persistence/
      SqlCourseReader.ts
      courseRowMapper.ts
      courseWriteMapper.ts
    payment/
      ProviderPaymentReader.ts
      PaymentProviderTranslator.ts
  main/
    compositionRoot.ts
~~~

Projects do not need a separate file for every single mapping function. **Placement by ownership matters more than folder layout.**

Import rules:

- `domain/Course.ts` imports nothing from `adapters/` or `main/`.
- `application/GetCourseAvailability.ts` imports domain and port declarations; never `SqlCourseRow` or `HttpRequest`.
- `adapters/persistence/courseRowMapper.ts` imports domain and knows the DB schema.
- `adapters/http/CourseAvailabilityResponseMapper.ts` imports application output and knows the API contract.
- `adapters/payment/PaymentProviderTranslator.ts` imports application ports and provider DTOs.
- `main/compositionRoot.ts` imports concrete implementations and wires them.

The composition root can look like:

~~~typescript
// main/compositionRoot.ts — illustrative wiring pseudocode
const db = createSqlClient(configuration.database);

const reader = new SqlCourseReader(db);
const useCase = new GetCourseAvailability(reader);
const controller = new CourseAvailabilityController(useCase);

registerGetCourseAvailabilityRoute(httpRouter, controller);
~~~

Undefined setup functions in this snippet represent illustrative framework details. Instantiating objects in the composition root does not make application code dependent on SQL.

## 18. Testing Mappers and Translators Independently

One benefit of placing conversions properly is testing **boundary semantics** without booting the whole system.

### 18.1. Valid SQL Row Produces the Expected Course

~~~typescript
// tests/courseRowMapper.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import {
  rowToCourse,
  PersistenceContractError
} from "../adapters/persistence/courseRowMapper";

test("live row translates to Course PUBLISHED", () => {
  const course = rowToCourse({
    course_id: "course-42",
    lifecycle_state: "live",
    seat_limit: 30,
    registered_count: 12
  });

  assert.equal(course.status, "PUBLISHED");
  assert.deepEqual(course.availability(), {
    kind: "AVAILABLE",
    seatsRemaining: 18
  });
});

test("row with unknown enum must not default to DRAFT", () => {
  assert.throws(
    () => rowToCourse({
      course_id: "course-42",
      lifecycle_state: "under_review",
      seat_limit: null,
      registered_count: 0
    }),
    PersistenceContractError
  );
});
~~~

This test protects schema semantic translation. Real DB adapter tests remain necessary to verify queries, column names, and runtime driver types.

### 18.2. HTTP Input Rejects Wrong Types

~~~typescript
// tests/CourseAvailabilityRequestMapper.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import {
  parseCourseAvailabilityRequest,
  toUseCaseInput
} from "../adapters/http/CourseAvailabilityRequestMapper";

test("HTTP input parses and converts to use case input", () => {
  const dto = parseCourseAvailabilityRequest({
    courseId: " course-42 "
  });

  assert.deepEqual(toUseCaseInput(dto), { courseId: "course-42" });
});

test("does not coerce numeric courseId into string outside contract", () => {
  assert.throws(
    () => parseCourseAvailabilityRequest({ courseId: 42 }),
    /INVALID_COURSE_REQUEST/
  );
});
~~~

### 18.3. HTTP Output Does Not Leak Unnecessary Domain Fields

~~~typescript
// tests/CourseAvailabilityResponseMapper.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import {
  toHttpResponse
} from "../adapters/http/CourseAvailabilityResponseMapper";

test("FULL output becomes contract-compliant HTTP response", () => {
  assert.deepEqual(toHttpResponse({
    courseId: "course-42",
    availability: "FULL",
    seatsRemaining: 0
  }), {
    courseId: "course-42",
    canEnroll: false,
    availabilityCode: "FULL",
    seatsRemaining: 0
  });
});
~~~

Do not test "mapper receives object A and returns identical object A" when the two models have different contracts. Tests should assert **meaningful conversions, publishable fields, and behavior on anomalous data**.

### 18.4. Provider Translator Handles New Statuses Explicitly

~~~typescript
// tests/PaymentProviderTranslator.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import {
  translatePaymentState,
  UnsupportedProviderState
} from "../adapters/payment/PaymentProviderTranslator";

test("provider awaiting_review maps to PENDING", () => {
  const result = translatePaymentState({
    transaction_id: "provider-ref-1",
    state: "awaiting_review"
  });

  assert.deepEqual(result, {
    kind: "PENDING",
    externalReference: "provider-ref-1"
  });
});

test("new provider status must not become CONFIRMED", () => {
  assert.throws(
    () => translatePaymentState({
      transaction_id: "provider-ref-2",
      state: "manual_review_extended"
    }),
    UnsupportedProviderState
  );
});
~~~

Translator unit tests do not prove the live provider always emits those statuses. **Contract/integration tests** against a sandbox or fixtures updated from the provider's contract are needed to detect external changes.

## 19. Verifying the Dependency Rule with Import Rules

A misplaced mapper can introduce reverse dependencies that regular business tests do not notice. Therefore, use **architecture tests/lint rules** to check import direction.

Conceptual rules example:

~~~text
domain/
  ALLOW -> domain/
  FORBID -> application/, adapters/, frameworks/, main/

application/
  ALLOW -> application/, domain/
  FORBID -> adapters/, frameworks/, main/

adapters/
  ALLOW -> domain/, application/, adapter-local types

main/
  ALLOW -> application/, domain/, adapters/, frameworks/
~~~

Specific linter configurations depend on project and tooling, and can be enforced via ESLint import restrictions, dependency-cruiser, ArchUnit, or equivalent tools. What must be protected is that **the domain never imports `SqlCourseRow` or `EnrollHttpRequestDto`**.

Beyond unit tests, useful test levels include:

| Test level | Verifies |
| --- | --- |
| **Mapper unit test** | Fields map accurately, null/enum/boundary handling |
| **Translator unit test** | Semantic choices, unknown values, intentional data omissions |
| **Adapter integration test** | Types returned by real driver/SDK, query and serialization behavior |
| **Use Case unit test with fake ports** | Policies run without DB/HTTP |
| **Consumer contract test** | Clients still understand responses across API version changes |
| **Architecture test** | No imports from the core pointing outward |

When a database or provider upgrades versions, integration/contract tests usually catch issues earlier than running the TypeScript compiler alone.

## 20. Refactoring Legacy Code: Moving Mappers to the Right Side

A long-lived monolith may have Entities containing `fromRequest()`, `toPrismaRow()`, and `toJson()`:

~~~typescript
// ANTI-PATTERN
class Course {
  static fromHttpRequest(request: Express.Request) { /* ... */ }
  static fromPrismaRow(row: Prisma.CourseGetPayload<{}>) { /* ... */ }
  toApiResponse() { /* ... */ }
}
~~~

`Course` has been forced to know both HTTP and Prisma. When the API or ORM changes, the domain must be edited even though course rules did not change.

Step-by-step refactoring path:

1. **Identify both models at each boundary**: `HttpRequest → UseCaseInput`, `SqlRow → Course`, `UseCaseOutput → ResponseDto`.
2. **Confirm model ownership**: request/response belong to API, row belongs to persistence, input/output belong to application, invariants belong to domain.
3. **Write characterization tests capturing old behavior**: especially enums, nulls, timezones, money, sensitive fields, and legacy records.
4. **Move HTTP parsing out to controllers/mappers**: keep Use Cases receiving plain inputs.
5. **Move SQL mapping out to persistence adapters**: the domain receives converted values and guards invariants.
6. **Move presentation mapping out to output adapters**: do not return raw Entities from controllers.
7. **Create dedicated translators for providers with divergent semantics**, safely handling unknown statuses.
8. **Update the composition root and imports**, adding architecture tests so wrong dependency directions do not return.
9. **Preserve compatibility through migrations/contract tests** when changing schemas, APIs, or business modules.

You do not need to replace the entire ORM or split the app into microservices just to fix boundaries. **Moving a single mapper to the right side** can cut coupling dramatically if it eliminates reverse imports.

### Do Not Create a "Magic" Mapper or Core Shared Mapper Class

A `GlobalMapper` importing HTTP DTOs, ORM Rows, payment SDKs, Entities, and ViewModels to "map everything" often turns into a massive dependency hub. The more channels and schemas evolve, the harder it becomes to test and change independently.

A better solution is usually **small mappers per boundary and per reason to change**, placed in the adapter owning the external data. Extract shared functions only when there is genuinely **shared semantics and ownership**.

## 21. Common Design Mistakes

| Symptom | Consequence | Adjustment |
| --- | --- | --- |
| Entity has `toSqlRow()`/`fromHttpBody()` | Domain depends on schema and protocol | Move mappers to persistence/HTTP adapters |
| Use Case imports ORM model | Changing ORM impacts application | Port returns inner Entity/DTO |
| Application returns `Express.Response` | Policy tied to HTTP | Plain Use Case Output, formatted by HTTP presenter |
| Casting `as CourseStatus` from DB row | Unknown enums slip into domain | Translator validates at runtime and raises contract error |
| Catching all provider errors as `DECLINED` | Incorrect payment status | Distinguish unknown/technical failures |
| `Object.assign(entity, request.body)` | Mass assignment, bypasses invariants | Allowlisted input mapping, named Entity methods |
| Recklessly using `value || default` | Loses `false`/`0`, alters PATCH meaning | Check absent/null/falsy per contract |
| Sharing one DTO for API and DB due to identical fields | Schema/API coupling and data leaks | Separate ownership, map at boundaries |
| Timezone-less timestamp strings | Wrong instants across environments | Explicitly parse instants/local dates and offsets |
| Converting money with unruled floats | Precision/unit loss | Value Objects/decimal/minor units with contracts |
| Adding provider enums straight to domain | Domain led by external vendor | Anti-corruption translator, intentional semantics |
| Creating 1-to-1 mappers for every class without a boundary | Overengineering | Split only where responsibilities or change reasons diverge |

**There is no rule that "a mapper must always be a class."** A pure function, a factory, or an adapter method can all be valid. The central question is **which side is allowed to know both types** and who protects semantics.

## 22. Design and Review Checklist

- [ ] Source model and target model clearly identified before writing a mapper.
- [ ] Owner of each model known: domain, application, API, database, or provider.
- [ ] Mapper placed on the side **permitted to depend on both models**.
- [ ] No reverse imports from Entities/Use Cases to HTTP, ORM, or provider SDKs.
- [ ] Mapping performs only authorized conversions; never invents new policies silently.
- [ ] Translators convert **semantics**, not merely field names or enum casts.
- [ ] Missing fields, `null`, `false`, `0`, unknown enums, and legacy data handled where relevant.
- [ ] Domain factories/Entities enforce invariants after converting external data.
- [ ] Response DTOs expose only fields consumers are allowed to see.
- [ ] Never `Object.assign()` raw input directly onto Entities.
- [ ] Money units, timezones, precision, ID formats, and schema versions clearly defined.
- [ ] Incompatibilities never disguised as successes.
- [ ] Unit tests exist for mappers/translators, plus integration/contract tests when external systems change.
- [ ] Composition root wires concrete adapters, never the Use Case.
- [ ] Architecture tests catch reverse imports during future refactorings.

## 23. Applied Exercises

**Scenario A.** `Course` has a `toPrisma()` method returning an object with ORM column names and enums. Why is this risky, and where should it move?

*Hint:* The domain must know the ORM and schema. Move it to the persistence adapter, which already knows both the Entity and storage representations.

**Scenario B.** An HTTP controller has `GetCourseAvailabilityOutput` and needs to convert it into JSON with `availabilityCode: "OPEN"`. Should this conversion live in the Use Case or the HTTP presenter?

*Hint:* HTTP presenter/response mapper, because the `OPEN` code is part of the public API contract in this example; the Use Case produces transport-independent application outcomes.

**Scenario C.** A payment provider adds a `"risk_review"` status not yet supported by the translator. Should it be treated as `DECLINED` so the system doesn't error?

*Answer:* No. That could cause wrong rejections or refunds. Represent an unverified status/contract error, monitor it, and confirm its meaning before mapping.

**Scenario D.** A SQL Row uses `seat_limit = NULL` for "unlimited." The domain uses `seatLimit: number | null` with the same meaning. Should the Entity import the Row type to reuse `NULL`?

*Answer:* No. The mapper in the persistence adapter converts Row to Domain. Both using `null` in TypeScript does not mean they share ownership.

**Scenario E.** A Use Case needs to convert a `Course` Entity into an Output Model containing only course ID and availability status. Must that conversion move to an outer adapter?

*Answer:* No. Both Entity and Output Model belong inside; the Use Case can construct the output. Only conversion into concrete JSON/GraphQL/CLI formats belongs in each channel's adapter.

**Scenario F.** A function in `application/sharedMapper.ts` imports `Stripe.Transaction` and returns `PaymentState`. What violates the Dependency Rule?

*Answer:* The application knows a provider SDK. Place the translator inside the payment integration adapter implementing an inner-owned output port.

**Scenario G.** A DB mapper reads a row with `registered_count = -1` yet returns a normal Course to "avoid crashing the API." Is this appropriate?

*Answer:* No. That data violates invariants. Detect and handle via error/migration or quarantine; never construct invalid Entity states or alter business data without policy.

**Scenario H.** HTTP, CLI, and message channels all build the same Use Case Input. Should all channels depend on the HTTP Request DTO to avoid duplicate mappers?

*Answer:* No. Each adapter converts its own data into application input. If logic is shared, share pure helpers unrelated to HTTP or extract truly domain rules.

**Scenario I.** A mapper converts `"2026-12-10"` via `new Date("2026-12-10")`. What must be determined first?

*Hint:* Is this a calendar date or a UTC instant? Is there a timezone? If it is a local calendar study date, do not automatically turn it into an instant just because JavaScript has `Date`.

## 24. Summary

**Placing mappers and translators on the side that knows both models** is a direct practice of the **Dependency Rule**:

- **HTTP input adapters** know Request DTOs and Use Case Inputs, so they translate requests into application intent there.
- **Persistence adapters** know database rows/ORM models and Entities/ports, so read/write mappings belong there.
- **Integration adapters** know SDK/provider DTOs and application contracts, so semantic translators belong there—forming an Anti-Corruption Layer when differences are substantial.
- **Output adapters/presenters** know Use Case Outputs and channel responses, handling formatting, versioning, and publishable data.
- **Use Cases/Domain** can still convert **internal** data they own without pushing every mapping to outer adapters.
- **Mappers** handle structure; **translators** must preserve semantics, especially with enums, nulls, time, money, and external data.
- **Testing mappers, translators, and import direction** protects boundaries against schema/API/SDK changes.

Before writing a conversion function, ask: **"Who owns the source model, who owns the target model, and where should this function live so inner source code never has to know outer details?"** That answer is the starting point for keeping an adapter true to its change-isolation role.
