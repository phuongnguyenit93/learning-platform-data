# Deciding Where to Map Between DTOs, Value Objects, Entities, and View Models

## 1. One feature, many shapes of data

In a learning platform, a student clicks **Enroll in Course**. Along the journey, the same business intent can appear in several shapes:

1. The browser sends JSON such as `{"courseId":"course-9"}`.
2. The HTTP controller identifies the logged-in student and constructs a **command** for the use case.
3. The use case converts raw IDs into **Value Objects**, looks up the course, and applies rules.
4. An **Entity** represents an enrollment with its own identity, state, and behavior.
5. The database adapter maps the entity into columns like `student_id`, `course_id`, `status_code`, `created_at`.
6. The use case returns a **response DTO** describing the enrollment outcome.
7. A presenter transforms that DTO into a **view model** tailored to the API, UI, or CLI.

Sending raw JSON straight to an ORM and returning that ORM object to the browser might save a few lines initially. Yet the UI becomes aware of column names, the domain becomes tied to storage layout, and table changes ripple into public contracts. Internal fields such as concurrency versions or audit metadata also risk leaking.

In **Clean Architecture**, data mapping is not merely renaming fields. It determines **who owns meaning, who checks validity, who is permitted to see which data, and how far technology changes propagate**.

This lesson belongs to the **DTOs and Boundary Data** chapter and focuses squarely on one question: **where should mapping between DTOs, Value Objects, entities, and view models take place?**

After this lesson, you will be able to:

- Distinguish wire DTOs, application commands/results, domain value objects/entities, persistence records, and view models.
- Place each mapping step in the proper inbound adapter, application boundary, persistence adapter, or presenter.
- Prevent HTTP, ORM, SDK, and UI types from inverting the Dependency Rule.
- Protect invariants, access permissions, sensitive fields, and consistency during conversion.
- Write targeted tests for mappers, use cases, presenters, and architectural boundaries.
- Refactor systems that currently pass raw entities or ORM records across multiple layers.

The enrollment rules used in examples are illustrative assumptions, not default policies for every learning platform.

## 2. Similar names, different responsibilities

A **DTO (Data Transfer Object)** is a data structure used to carry information across a boundary, typically without complex business behavior. Because “DTO” is used across several boundaries, always specify **whose DTO it is**.

| Data type | Goal | Example | Typical owner |
| --- | --- | --- | --- |
| **HTTP / wire request DTO** | Represent input per public protocol | JSON with `courseId` | Inbound adapter / API contract |
| **Application command / input DTO** | Represent a request to execute a use case | `SubmitEnrollmentCommand` | Application |
| **Value Object** | Represent a domain value with semantics and invariants | `CourseId`, `Money`, `EnrollmentWindow` | Domain |
| **Entity** | Represent an object with identity and lifecycle behavior | `Enrollment`, `Course` | Domain |
| **Persistence record / ORM model** | Represent how data is stored and queried | `enrollment_id`, `created_at`, `version` | Outbound persistence adapter |
| **Application response DTO** | Describe use-case outcome independent of channel | `EnrollmentReceipt`, `created`, `conflict` | Application |
| **View model / API response** | Provide exact data needed by UI or client | ISO `submittedAt`, `message` | Presenter / outbound presentation adapter |
| **Integration message DTO** | Communicate with other services per versioned schema | `EnrollmentCreatedV1` | Message adapter / integration contract |

Avoid treating a single `EnrollmentDto` type as the contract for every layer. Calling something a “DTO” does not automatically make it safe across domain, database, and UI boundaries.

### 2.1. A Value Object is not just a DTO with a constructor

A Value Object such as `CourseId` enforces creation constraints and value-based equality. Two `CourseId` instances with the same code represent the same domain value. It can expose methods like `equals()`, yet should know nothing about HTTP JSON or Prisma.

### 2.2. An Entity is not a database record

An `Enrollment` entity has identity, state, invariants, and behaviors like `approve()` or `cancel()`. A database `enrollments` row may share the name while carrying technical columns, lazy relations, and transaction management mechanisms. The two do not have to be the same class.

### 2.3. A View Model does not have to be the entire domain model

An “Enrollment Succeeded” screen may need only the enrollment ID, course title, submission date, and a message. It does not need all internal Enrollment fields, and certainly not concurrency-control or authentication fields.

## 3. Mapping flow and dependency direction diagram

~~~mermaid
flowchart LR
    HTTP["HTTP / CLI / Message<br/>Inbound Adapter"] -->|"parse + map"| CMD["Application<br/>Command DTO"]
    CMD --> UC["SubmitEnrollment<br/>Use Case"]
    UC -->|"create / use"| VO["Value Object<br/>CourseId, StudentId"]
    UC -->|"invoke behavior"| ENTITY["Domain Entity<br/>Course, Enrollment"]
    UC -->|"call interface"| PORT["Repository / Registrar<br/>Outbound Port"]
    DBAD["Persistence Adapter"] -.->|"implements"| PORT
    DBAD <-->|"map entity ↔ row"| DB[("Database / ORM")]
    UC -->|"result DTO"| RESULT["Application Result"]
    RESULT -->|"presenter map"| VIEW["View Model<br/>JSON / CLI / UI"]
~~~

**Data-flow arrows** do not always match **source-code dependency arrows**. Data returned from the database flows inward into the application, yet application code still **must not import** the PostgreSQL adapter. The adapter depends on an inner-ring interface.

Keep three rules of thumb in mind:

1. **Entering the system:** adapters understand protocols and convert into data meaningful to the use case.
2. **Inside the core:** application orchestrates; domain owns values, invariants, and business behavior.
3. **Leaving the system:** adapters and presenters convert meaningful application data into the format expected externally.

At every boundary, the side **closer to the technical data source** generally performs conversions to/from technical formats. Never force entities/domain code to know `req.body`, `@Column`, `JSON.stringify`, or HTTP status codes.

## 4. Decision table: where does mapping belong?

| Mapping step | Appropriate owner | Why? |
| --- | --- | --- |
| HTTP body → parsed data | **Inbound HTTP adapter** | Understands JSON, routes, HTTP schemas, and 400 errors |
| Authenticated identity → actor in command | **Inbound adapter**, use case checks permissions | Never trust a client-declared actor |
| Input DTO → Value Object | **Use case or boundary-adjacent adapter**, domain factory enforces invariants | Keeps domain validation centralized |
| Value Objects + facts → new entity | **Domain factory/entity** invoked by use case | Prevents creating entities in invalid states |
| Database row → entity | **Persistence mapper inside outbound adapter**, calling domain `restore`/factory | Keeps ORM/schema from leaking into domain |
| Entity → DB insert/update values | **Persistence mapper inside adapter** | Domain stays unaware of column names/transactions |
| Entity → application response DTO | **Application mapper/use case** | Selects business facts safe to publish |
| Application DTO → HTTP/API view model | **Presenter/HTTP adapter** | Chooses schema, date format, status codes, localization |
| Application DTO → CLI text | **CLI presenter** | Different channel presentation rules |
| Domain event → versioned message schema | **Message adapter / integration mapper** | Keeps broker schemas independent of domain |
| Query read model → view DTO | **Query adapter + presenter**, when no domain transition is needed | Avoids over-loading aggregates while still enforcing permissions |

**You do not always need a separate mapper class.** Converting three fields can live in a private helper function inside an adapter. Extract a dedicated mapper when there are complex branches, intricate schemas, legitimate reuse, or dedicated contract tests.

## 5. First rule: external data is untrusted

`type HttpEnrollBody = { courseId: string }` is a **static TypeScript description**. Data arriving from `JSON.parse()`, HTTP requests, or databases can still be `null`, a number, an empty string, or a malformed object.

Unsafe:

~~~typescript
type HttpEnrollBody = { courseId: string };

// Type cast only; performs zero runtime checking.
const body = JSON.parse(rawJson) as HttpEnrollBody;
const courseId = body.courseId.toLowerCase();
~~~

If the body is `{"courseId": 42}`, that code fails at runtime. Just because TypeScript allows a cast does not mean the runtime value is valid.

### 5.1. Distinguishing three validation layers

| Layer | What is checked? | Example |
| --- | --- | --- |
| **Transport / structural validation** | Is the body an object? Are field types valid? Are required schema fields present? | `courseId` must be a string |
| **Domain value validation** | Is the value semantically valid in the domain? | Course code matches `CourseId` rules |
| **Business authorization / policy** | Does the actor have permission, and does current state permit the action? | Student can only self-enroll; course is published |

Do not replace business conditions with a regex in the controller. Nor should you force the domain to accept an entire Express request just to validate an ID.

### 5.2. Normalize only when the domain permits it

For example, trimming and lowercasing a course code is valid only if IDs are confirmed **case-insensitive**. If IDs are case-sensitive, lowercasing silently alters identity. A mapper “helpfully cleaning up data” can introduce subtle business bugs.

**Principle:** adapters validate shape and protocol; value object factories guard value semantics; use cases/domain policies guard permissions and action rules.

## 6. Inbound mapper: HTTP request → application command

Suppose the API accepts:

~~~json
{
  "courseId": "course-9"
}
~~~

Never use a client-submitted `studentId` as the enrolling actor in a **student self-enrollment** flow. The actor must come from a token/session already verified by the inbound adapter.

### 6.1. Defining wire input and application command separately

~~~typescript
// application/enrollment/submit-contracts.ts
export type SubmitEnrollmentCommand = Readonly<{
  actorStudentId: string;
  courseId: string;
}>;

// adapters/http/enroll-http-types.ts
export type HttpEnrollBody = Readonly<{
  courseId: string;
}>;
~~~

The two types may have the same field count, yet they have **different trust sources and reasons to change**. A new API version could rename the field to `course_id` without requiring the inner command to change.

### 6.2. Runtime checks in the adapter

~~~typescript
// adapters/http/parse-enroll-body.ts
type ParsedBody =
  | { ok: true; value: { courseId: string } }
  | { ok: false; code: "INVALID_REQUEST" };

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null &&
    !Array.isArray(value);
}

export function parseEnrollBody(raw: unknown): ParsedBody {
  if (!isRecord(raw)) return { ok: false, code: "INVALID_REQUEST" };

  if (typeof raw.courseId !== "string" || raw.courseId.trim() === "") {
    return { ok: false, code: "INVALID_REQUEST" };
  }

  return {
    ok: true,
    value: { courseId: raw.courseId }
  };
}
~~~

The mapper does not check whether the Course exists or is open. That is business logic requiring domain facts, belonging in the use case and domain policy.

### 6.3. Attaching a trusted actor to the command

~~~typescript
// adapters/http/submit-enrollment-controller.ts
import type { SubmitEnrollmentCommand } from
  "../../application/enrollment/submit-contracts";

type RequestContext = Readonly<{
  body: unknown;
  authenticatedStudentId: string | null;
}>;

export function mapHttpToCommand(
  context: RequestContext
):
  | { ok: true; command: SubmitEnrollmentCommand }
  | { ok: false; code: "UNAUTHENTICATED" | "INVALID_REQUEST" } {
  if (!context.authenticatedStudentId) {
    return { ok: false, code: "UNAUTHENTICATED" };
  }

  const parsed = parseEnrollBody(context.body);
  if (!parsed.ok) return { ok: false, code: "INVALID_REQUEST" };

  return {
    ok: true,
    command: {
      actorStudentId: context.authenticatedStudentId,
      courseId: parsed.value.courseId
    }
  };
}
~~~

`authenticatedStudentId` is trustworthy only after middleware/adapters have verified the token and checked session validity. A type declaration cannot prove a string was actually authenticated. The use case may need further authorization policy if enrolling on behalf of others is supported.

**Mapping location:** the function above lives in the **HTTP adapter** because it touches details only the HTTP boundary knows: request body and authenticated identity.

## 7. Application command → Value Object

To the domain, `"course-9"` is not just an arbitrary string: it is a course identifier with its own rules. A value object rejects blank strings and invalid formats upon creation.

~~~typescript
// domain/identifiers.ts
export class InvalidIdentifier extends Error {
  constructor(public readonly code: string) {
    super(code);
  }
}

export class CourseId {
  private constructor(public readonly value: string) {
    if (!/^course-[a-z0-9]{1,24}$/.test(value)) {
      throw new InvalidIdentifier("INVALID_COURSE_ID");
    }
    Object.freeze(this);
  }

  static from(raw: unknown): CourseId {
    if (typeof raw !== "string") {
      throw new InvalidIdentifier("INVALID_COURSE_ID");
    }
    return new CourseId(raw);
  }

  equals(other: CourseId): boolean {
    return this.value === other.value;
  }
}

export class StudentId {
  private constructor(public readonly value: string) {
    if (!/^student-[a-z0-9]{1,24}$/.test(value)) {
      throw new InvalidIdentifier("INVALID_STUDENT_ID");
    }
    Object.freeze(this);
  }

  static from(raw: unknown): StudentId {
    if (typeof raw !== "string") {
      throw new InvalidIdentifier("INVALID_STUDENT_ID");
    }
    return new StudentId(raw);
  }

  equals(other: StudentId): boolean {
    return this.value === other.value;
  }
}
~~~

The format shown is an **illustrative domain convention**; real systems may use UUIDs or another scheme. Never infer regex patterns from database table names.

The use case can invoke:

~~~typescript
const studentId = StudentId.from(command.actorStudentId);
const courseId = CourseId.from(command.courseId);
~~~

From this point onward, domain and outbound ports deal with meaningful concepts rather than unverified strings.

### Factories belong to the domain; who calls them?

There are two common options:

**Option A — HTTP adapter creates Value Objects:** the controller parses JSON, calls `CourseId.from`, and puts `CourseId` into the command. The upside is the use case receives pre-validated domain values. The trade-off is every entry point must know how to build VOs, and the HTTP boundary must handle domain errors.

**Option B — Use case creates Value Objects:** the controller parses only structure, the command holds strings, and the use case calls the factory. The upside is all adapters share the exact same domain validation path. In this lesson, primary examples follow **Option B**.

Both options can obey the Dependency Rule because adapters and application are allowed to depend on domain. What is forbidden is letting domain import HTTP DTOs, request parsers, or ORMs.

## 8. Entity: never reconstitute by assigning fields arbitrarily

An enrollment has **identity** and a **lifecycle**. The entity must guard invariants both during initial creation and when rehydrating stored data.

~~~typescript
// domain/enrollment.ts
import { CourseId, StudentId } from "./identifiers";

export type EnrollmentStatus = "PENDING" | "ACTIVE" | "CANCELLED";

export type EnrollmentSnapshot = Readonly<{
  id: string;
  studentId: string;
  courseId: string;
  status: EnrollmentStatus;
  submittedAtMs: number;
}>;

export class EnrollmentRuleError extends Error {
  constructor(public readonly code: string) {
    super(code);
  }
}

function validInstant(value: unknown): value is number {
  return typeof value === "number" &&
    Number.isSafeInteger(value) &&
    value >= 0 &&
    value <= 8_640_000_000_000_000;
}

export class Enrollment {
  #status: EnrollmentStatus;

  private constructor(
    public readonly id: string,
    public readonly studentId: StudentId,
    public readonly courseId: CourseId,
    public readonly submittedAtMs: number,
    status: EnrollmentStatus
  ) {
    if (!/^enr-[a-z0-9]{1,32}$/.test(id)) {
      throw new EnrollmentRuleError("INVALID_ENROLLMENT_ID");
    }
    if (!validInstant(submittedAtMs)) {
      throw new EnrollmentRuleError("INVALID_SUBMITTED_AT");
    }
    if (!["PENDING", "ACTIVE", "CANCELLED"].includes(status)) {
      throw new EnrollmentRuleError("INVALID_STATUS");
    }
    this.#status = status;
    Object.freeze(this);
  }

  static submit(input: {
    id: string;
    studentId: StudentId;
    courseId: CourseId;
    submittedAtMs: number;
  }): Enrollment {
    return new Enrollment(
      input.id, input.studentId, input.courseId,
      input.submittedAtMs, "PENDING"
    );
  }

  static restore(snapshot: EnrollmentSnapshot): Enrollment {
    return new Enrollment(
      snapshot.id,
      StudentId.from(snapshot.studentId),
      CourseId.from(snapshot.courseId),
      snapshot.submittedAtMs,
      snapshot.status
    );
  }

  get status(): EnrollmentStatus {
    return this.#status;
  }

  approve(): void {
    if (this.#status !== "PENDING") {
      throw new EnrollmentRuleError("APPROVAL_NOT_ALLOWED");
    }
    this.#status = "ACTIVE";
  }

  toSnapshot(): EnrollmentSnapshot {
    return {
      id: this.id,
      studentId: this.studentId.value,
      courseId: this.courseId.value,
      status: this.#status,
      submittedAtMs: this.submittedAtMs
    };
  }
}
~~~

Key points:

- `submit()` creates new enrollments strictly in `PENDING` status.
- `restore()` passes through the invariant-checking constructor instead of letting an ORM populate private state directly.
- `approve()` enforces state-transition guards.
- `toSnapshot()` returns **plain data** for persistence mappers; it does not return an ORM object directly.
- `#status` is a runtime private field, and `Object.freeze(this)` prevents reassigning public identity fields while domain methods can still update private state legitimately.

**Illustrative limitation:** `restore(snapshot: EnrollmentSnapshot)` still requires input **parsed and type-checked at runtime** by the adapter. Casting JSON `as EnrollmentSnapshot` is insufficient. The constructor checks status, timestamp, and IDs, though real systems may enforce cross-field invariants as well.

### Why not pass the entity straight to the UI?

Entities contain methods, private fields, invariants, and possibly undisclosed internal data. Arbitrary serialization can drop methods, omit private fields, couple consumers to class layout, or expose too many facts. Creating an **application response DTO** and mapping it via a presenter keeps published data strictly controlled.

## 9. Persistence records differ from domain snapshots

A database may store a row like this:

~~~text
enrollments
------------
enrollment_id       = "enr-42"
student_id          = "student-7"
course_id           = "course-9"
status_code         = "PENDING"
submitted_at        = 2026-12-10T09:30:00.000Z
row_version         = 5
created_by_job      = NULL
~~~

This structure serves storage concerns:

- `snake_case` field names per database schema conventions.
- `submitted_at` is a timestamp returned by the driver as a `Date`.
- `row_version` supports optimistic concurrency.
- `created_by_job` is infrastructure/audit metadata.

The entity does not need a `row_version` field if version exists solely to guard writes. The application can receive version as repository metadata: `{ entity, version }`.

### 9.1. Mapper location: inside the persistence adapter

~~~mermaid
flowchart LR
    APP["Application<br/>EnrollmentRepository Port"] -->|"load / save"| AD["Persistence Adapter"]
    AD --> ROW["DB Row / ORM Model"]
    ROW -->|"map + validate"| SNAP["EnrollmentSnapshot"]
    SNAP -->|"Enrollment.restore"| ENT["Domain Enrollment"]
    ENT -->|"toSnapshot"| SNAP
    SNAP -->|"map columns"| ROW
~~~

**Do not place** `fromPrismaEnrollment()` inside the entity if doing so forces the domain to import Prisma types. Conversely, `PostgresEnrollmentMapper` inside the adapter is allowed to import `Enrollment` because dependencies point **from outside to inside**.

### 9.2. Read mapper: row → entity

~~~typescript
// adapters/persistence/enrollment-mapper.ts
import {
  Enrollment,
  EnrollmentStatus
} from "../../domain/enrollment";

type EnrollmentRow = Readonly<{
  enrollment_id: unknown;
  student_id: unknown;
  course_id: unknown;
  status_code: unknown;
  submitted_at: unknown;
  row_version: unknown;
}>;

function requiredString(value: unknown): string {
  if (typeof value !== "string") {
    throw new Error("INVALID_ENROLLMENT_ROW");
  }
  return value;
}

function parseStatus(value: unknown): EnrollmentStatus {
  if (
    value !== "PENDING" &&
    value !== "ACTIVE" &&
    value !== "CANCELLED"
  ) {
    throw new Error("INVALID_ENROLLMENT_ROW_STATUS");
  }
  return value;
}

function parseDate(value: unknown): number {
  if (!(value instanceof Date)) {
    throw new Error("INVALID_ENROLLMENT_ROW_TIME");
  }
  const ms = value.getTime();
  if (!Number.isSafeInteger(ms) || ms < 0) {
    throw new Error("INVALID_ENROLLMENT_ROW_TIME");
  }
  return ms;
}

export function enrollmentFromRow(
  row: EnrollmentRow
): { entity: Enrollment; version: number } {
  if (
    typeof row.row_version !== "number" ||
    !Number.isSafeInteger(row.row_version) ||
    row.row_version < 0
  ) {
    throw new Error("INVALID_ROW_VERSION");
  }

  const entity = Enrollment.restore({
    id: requiredString(row.enrollment_id),
    studentId: requiredString(row.student_id),
    courseId: requiredString(row.course_id),
    status: parseStatus(row.status_code),
    submittedAtMs: parseDate(row.submitted_at)
  });

  return { entity, version: row.row_version };
}
~~~

This is a **concrete adapter** assuming the driver returns timestamps as `Date`. Another driver might return ISO strings or numbers; only that adapter's mapper changes. The entity stays unaware of the difference.

If a DB record violates invariants, the mapper must raise a classified error for corrupt-data handling rather than fabricating a valid `studentId` or `status`. Database contents are not inherently more trustworthy than HTTP data.

### 9.3. Write mapper: entity → persistence values

~~~typescript
// adapters/persistence/enrollment-mapper.ts (continued)
export function enrollmentToInsertValues(entity: Enrollment) {
  const data = entity.toSnapshot();

  return {
    enrollment_id: data.id,
    student_id: data.studentId,
    course_id: data.courseId,
    status_code: data.status,
    submitted_at: new Date(data.submittedAtMs)
  };
}
~~~

The adapter handles converting milliseconds into `Date` and naming columns; the domain merely exposes a semantic snapshot. `row_version` is never arbitrarily supplied by the client; on updates, the adapter executes version checks per repository contract.

### 9.4. Do not turn mappers into business decision-makers

A mapper only translates representations and checks whether data can be reconstituted. It must not:

- Automatically flip `PENDING` to `ACTIVE` because of another column's value.
- Issue a certificate if progress hits 100%.
- Send an email after mapping an entity.
- “Repair” corrupt data by inventing required values.

Business decisions belong to entities/domain policies and use cases. Mappers simply enable them to operate cleanly.

## 10. Application commands, use cases, and ports

In Clean Architecture, a use case accepts a command, loads domain objects via a port, asks the domain to decide, and coordinates persistence via another port.

In this example, `Course` is an entity with a policy checking whether enrollment is open at a given time:

~~~typescript
// domain/course.ts
import { CourseId } from "./identifiers";

export type CourseStatus = "DRAFT" | "PUBLISHED" | "ARCHIVED";

export class Course {
  private constructor(
    public readonly id: CourseId,
    public readonly status: CourseStatus,
    public readonly closesAtMs: number
  ) {}

  static restore(raw: {
    id: string;
    status: CourseStatus;
    closesAtMs: number;
  }): Course {
    if (!["DRAFT", "PUBLISHED", "ARCHIVED"].includes(raw.status)) {
      throw new Error("INVALID_COURSE_STATUS");
    }
    if (!Number.isSafeInteger(raw.closesAtMs) || raw.closesAtMs < 0) {
      throw new Error("INVALID_COURSE_DEADLINE");
    }

    const course = new Course(
      CourseId.from(raw.id), raw.status, raw.closesAtMs
    );
    Object.freeze(course);
    return course;
  }

  availabilityAt(nowMs: number):
    | { kind: "open" }
    | { kind: "closed"; reason: "NOT_PUBLISHED" | "DEADLINE_PASSED" } {
    if (!Number.isSafeInteger(nowMs) || nowMs < 0) {
      throw new Error("INVALID_NOW");
    }
    if (this.status !== "PUBLISHED") {
      return { kind: "closed", reason: "NOT_PUBLISHED" };
    }
    if (nowMs > this.closesAtMs) {
      return { kind: "closed", reason: "DEADLINE_PASSED" };
    }
    return { kind: "open" };
  }
}
~~~

### 10.1. Application contracts

~~~typescript
// application/enrollment/submit-contracts.ts
import type { EnrollmentStatus } from "../../domain/enrollment";

export type SubmitEnrollmentCommand = Readonly<{
  actorStudentId: string;
  courseId: string;
}>;

export type EnrollmentReceipt = Readonly<{
  enrollmentId: string;
  courseId: string;
  status: EnrollmentStatus;
  submittedAtMs: number;
}>;

export type SubmitEnrollmentResult =
  | { kind: "created"; receipt: EnrollmentReceipt }
  | { kind: "already-enrolled"; receipt: EnrollmentReceipt }
  | { kind: "course-not-found" }
  | {
      kind: "course-unavailable";
      reason: "NOT_PUBLISHED" | "DEADLINE_PASSED";
    }
  | { kind: "conflict"; reason: "COURSE_CHANGED" };
~~~

`EnrollmentReceipt` is an **application output DTO**. It carries selected result data without an `approve()` method or a database record. Here the output DTO intentionally keeps `submittedAtMs` as a number; the presenter chooses the HTTP-appropriate ISO representation.

### 10.2. Ports shaped around application needs

~~~typescript
// application/enrollment/ports.ts
import type { Course } from "../../domain/course";
import type { CourseId } from "../../domain/identifiers";
import type { Enrollment } from "../../domain/enrollment";

export interface CourseReader {
  getById(id: CourseId): Promise<
    { course: Course; revision: number } | null
  >;
}

export interface Clock {
  nowMs(): number;
}

export interface EnrollmentIdSource {
  next(): string; // Adapter generates an ID matching domain rules.
}

export type RegistrationOutcome =
  | { kind: "created"; entity: Enrollment }
  | { kind: "already-enrolled"; entity: Enrollment }
  | { kind: "course-changed" };

export interface EnrollmentRegistrar {
  registerOnce(input: {
    entity: Enrollment;
    expectedCourseRevision: number;
  }): Promise<RegistrationOutcome>;
}
~~~

`registerOnce` must be implemented **atomically** by the adapter to enforce uniqueness and check the expected revision. Method names alone do not guarantee atomicity; integration tests are required.

`EnrollmentIdSource` is a port for ID generation because generating UUIDs/random IDs or fetching from an external generator is not an entity's intrinsic rule. Generating a new ID and then receiving `already-enrolled` is acceptable: the unused ID is discarded with no business side effects.

### 10.3. Application-owned mapper: entity → receipt

~~~typescript
// application/enrollment/receipt-mapper.ts
import type { Enrollment } from "../../domain/enrollment";
import type { EnrollmentReceipt } from "./submit-contracts";

export function toEnrollmentReceipt(
  entity: Enrollment
): EnrollmentReceipt {
  const snapshot = entity.toSnapshot();

  return {
    enrollmentId: snapshot.id,
    courseId: snapshot.courseId,
    status: snapshot.status,
    submittedAtMs: snapshot.submittedAtMs
  };
}
~~~

This is an **application → application result** mapper: it decides to publish precisely these four meaningful facts. It does not decide JSON field names, display timezones, HTTP status codes, or UI messages.

## 11. Use case example untouched by HTTP or ORM

~~~typescript
// application/enrollment/submit-enrollment.ts
import { CourseId, StudentId } from "../../domain/identifiers";
import { Enrollment } from "../../domain/enrollment";
import type {
  SubmitEnrollmentCommand,
  SubmitEnrollmentResult
} from "./submit-contracts";
import type {
  Clock, CourseReader, EnrollmentIdSource, EnrollmentRegistrar
} from "./ports";
import { toEnrollmentReceipt } from "./receipt-mapper";

export class SubmitEnrollment {
  constructor(
    private readonly courses: CourseReader,
    private readonly registrations: EnrollmentRegistrar,
    private readonly ids: EnrollmentIdSource,
    private readonly clock: Clock
  ) {}

  async execute(
    command: SubmitEnrollmentCommand
  ): Promise<SubmitEnrollmentResult> {
    // Factories reject invalid values regardless of which channel supplied the command.
    const studentId = StudentId.from(command.actorStudentId);
    const courseId = CourseId.from(command.courseId);

    const loaded = await this.courses.getById(courseId);
    if (!loaded) return { kind: "course-not-found" };

    const nowMs = this.clock.nowMs();
    const availability = loaded.course.availabilityAt(nowMs);

    if (availability.kind === "closed") {
      return {
        kind: "course-unavailable",
        reason: availability.reason
      };
    }

    const enrollment = Enrollment.submit({
      id: this.ids.next(),
      studentId,
      courseId,
      submittedAtMs: nowMs
    });

    const saved = await this.registrations.registerOnce({
      entity: enrollment,
      expectedCourseRevision: loaded.revision
    });

    switch (saved.kind) {
      case "created":
        return {
          kind: "created",
          receipt: toEnrollmentReceipt(saved.entity)
        };

      case "already-enrolled":
        return {
          kind: "already-enrolled",
          receipt: toEnrollmentReceipt(saved.entity)
        };

      case "course-changed":
        return {
          kind: "conflict",
          reason: "COURSE_CHANGED"
        };
    }
  }
}
~~~

Data flow inside the use case:

- **Input:** `SubmitEnrollmentCommand` is a plain command, not an Express request.
- **Values:** `StudentId` and `CourseId` are constructed via domain factories.
- **Decision:** `Course.availabilityAt(nowMs)` checks course availability policy.
- **Mutation:** `Enrollment.submit` creates a valid entity; `EnrollmentRegistrar` is asked to persist per contract.
- **Output:** `EnrollmentReceipt` holds the exact values needed for the business outcome.

There is no `PrismaClient`, `req.body`, `res.status`, or database mapper inside the use case.

### 11.1. Guarantees not provided by the code above alone

The illustrative example does not by itself guarantee that **the course is still open at commit time** if time elapses in between. If business rules require that guarantee, the port/adapter must re-check time or use an appropriate transaction/decision point.

`expectedCourseRevision` works only if the adapter actually checks revision atomically alongside creating the enrollment. If Course lives in another service, a local SQL transaction on Enrollment cannot solve cross-service race conditions.

### 11.2. Keep HTTP errors out of the domain

`StudentId.from(...)` can throw `InvalidIdentifier`; the controller/presenter translates it into an appropriate client error. Domain does not need a framework's `BadRequestException`. Database errors thrown by an adapter must likewise never be disguised as `course-unavailable`.

## 12. Application result → view model in the Presenter

Data returned to a UI needs specific formatting, field names, and sometimes localized text. That is the responsibility of the **presenter/output adapter**, not the domain.

### 12.1. Dedicated API view model

~~~typescript
// adapters/http/enrollment-response.ts
export type EnrollmentHttpView = Readonly<{
  enrollmentId: string;
  courseId: string;
  status: "pending" | "active" | "cancelled";
  submittedAt: string; // ISO 8601 UTC
}>;

export type HttpReply = Readonly<{
  status: number;
  body: Record<string, unknown>;
}>;

function toHttpStatus(
  status: "PENDING" | "ACTIVE" | "CANCELLED"
): EnrollmentHttpView["status"] {
  switch (status) {
    case "PENDING": return "pending";
    case "ACTIVE": return "active";
    case "CANCELLED": return "cancelled";
  }
}

function toHttpView(
  receipt: EnrollmentReceipt
): EnrollmentHttpView {
  return {
    enrollmentId: receipt.enrollmentId,
    courseId: receipt.courseId,
    status: toHttpStatus(receipt.status),
    submittedAt: new Date(receipt.submittedAtMs).toISOString()
  };
}
~~~

The application continues using `PENDING`, while the public API uses `pending`. If a future API version changes field names or formats, the presenter can change without touching entities.

`new Date(ms).toISOString()` is safe only when the domain guarantees the timestamp is finite and within JavaScript `Date`'s valid range. The `Enrollment` factory earlier enforces that constraint.

### 12.2. Presenter mapping outcomes to responses

~~~typescript
// adapters/http/enrollment-response.ts (continued)
import type {
  EnrollmentReceipt,
  SubmitEnrollmentResult
} from "../../application/enrollment/submit-contracts";

export function presentEnrollmentResult(
  result: SubmitEnrollmentResult
): HttpReply {
  switch (result.kind) {
    case "created":
      return {
        status: 201,
        body: {
          outcome: "created",
          enrollment: toHttpView(result.receipt)
        }
      };

    case "already-enrolled":
      return {
        status: 200,
        body: {
          outcome: "already-enrolled",
          enrollment: toHttpView(result.receipt)
        }
      };

    case "course-not-found":
      return {
        status: 404,
        body: { code: "COURSE_NOT_FOUND" }
      };

    case "course-unavailable":
      return {
        status: 409,
        body: {
          code: "COURSE_UNAVAILABLE",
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

**The codes 200/201/404/409 are HTTP adapter choices in this example**, not domain invariants. In multi-permission systems, distinguishing “does not exist” from “not allowed to view” can leak information; presenter/use case must follow confirmed disclosure policy.

### 12.3. View models serve display needs, not persistence

A web view model might include:

~~~typescript
type EnrollmentCardView = Readonly<{
  title: string;
  statusLabel: string;
  actionEnabled: boolean;
  dateLabel: string;
}>;
~~~

`statusLabel` and `dateLabel` may depend on locale; `actionEnabled` should only be a **display hint**. The server must still check permissions and state in the use case when receiving an actual command. Never let hiding an “Approve” button serve as the sole authorization control.

## 13. Wiring the controller: protocol outside, use case inside

~~~typescript
// adapters/http/enrollment-controller.ts (sketch)
import type { SubmitEnrollment } from
  "../../application/enrollment/submit-enrollment";

type HttpRequest = Readonly<{
  body: unknown;
  authenticatedStudentId: string | null;
}>;

export async function postEnrollment(
  req: HttpRequest,
  useCase: Pick<SubmitEnrollment, "execute">
): Promise<HttpReply> {
  if (!req.authenticatedStudentId) {
    return { status: 401, body: { code: "UNAUTHENTICATED" } };
  }

  const parsed = parseEnrollBody(req.body);
  if (!parsed.ok) {
    return { status: 400, body: { code: "INVALID_REQUEST" } };
  }

  const result = await useCase.execute({
    actorStudentId: req.authenticatedStudentId,
    courseId: parsed.value.courseId
  });

  return presentEnrollmentResult(result);
}
~~~

In a real project, import `parseEnrollBody`, `presentEnrollmentResult`, and `HttpReply` from their respective adapter modules; the snippet illustrates **mapping sequence**, not a self-contained file with every import.

Beyond the happy path, the controller/error handler must translate expected domain errors into meaningful responses and ensure infrastructure errors are logged appropriately. Avoid writing:

~~~typescript
try {
  // ...
} catch {
  return { status: 409, body: { code: "COURSE_CLOSED" } };
}
~~~

That pattern can falsely report “course closed” when the database times out or hits a bug. **Business rejection**, **invalid input**, and **infrastructure failure** are distinct categories.

## 14. End-to-end: who owns responsibility at each step?

~~~mermaid
sequenceDiagram
    actor Student as Student
    participant HTTP as HTTP Adapter
    participant UC as SubmitEnrollment
    participant Domain as Domain
    participant CR as CourseReader Port
    participant DB as Persistence Adapter
    participant ER as EnrollmentRegistrar Port
    participant Presenter as HTTP Presenter

    Student->>HTTP: POST JSON courseId
    HTTP->>HTTP: Parse body + get authenticated actor
    HTTP->>UC: SubmitEnrollmentCommand
    UC->>Domain: StudentId.from, CourseId.from
    UC->>CR: getById(CourseId)
    CR->>DB: Invoke implementation
    DB-->>CR: Course entity + revision
    CR-->>UC: Course + revision
    UC->>Domain: availabilityAt(nowMs)
    Domain-->>UC: open
    UC->>Domain: Enrollment.submit(...)
    UC->>ER: registerOnce(entity, expectedRevision)
    ER->>DB: Invoke implementation
    DB->>DB: Transaction + uniqueness/version
    DB-->>ER: created + Enrollment
    ER-->>UC: RegistrationOutcome
    UC->>UC: Entity -> EnrollmentReceipt
    UC-->>HTTP: SubmitEnrollmentResult
    HTTP->>Presenter: present(result)
    Presenter-->>HTTP: HTTP status + JSON view
    HTTP-->>Student: 201 / response
~~~

This is a conceptual interaction diagram: in practice, ports are interfaces, so calling a port implemented by an adapter does not necessarily introduce a separate runtime hop. The diagram highlights **contract ownership and mapping points**, not a mandatory distributed architecture.

## 15. How Input Ports and Output Ports relate to mappers

In Clean Architecture variants, the term output port can mean either:

- **Outbound gateway port:** an interface the use case calls to persist/read/invoke external services.
- **Presentation output boundary:** an interface the interactor calls to hand a response model to a presenter.

These two meanings are distinct, so name interfaces clearly during design.

### 15.1. Input port

~~~typescript
export interface SubmitEnrollmentInputPort {
  execute(command: SubmitEnrollmentCommand):
    Promise<SubmitEnrollmentResult>;
}
~~~

HTTP adapters and CLI adapters may call this interface. Commands/results belong to application, never Express types.

### 15.2. Outbound gateway port

~~~typescript
export interface EnrollmentRegistrar {
  registerOnce(input: {
    entity: Enrollment;
    expectedCourseRevision: number;
  }): Promise<RegistrationOutcome>;
}
~~~

The persistence adapter implements the interface. Entity ↔ row mapping lives inside the adapter, not in the port or domain.

### 15.3. Presentation output boundary

~~~typescript
export interface EnrollmentOutputBoundary {
  present(result: SubmitEnrollmentResult): void;
}
~~~

In the interactor–presenter pattern, the use case invokes an inner-layer output boundary; an outer presenter maps the result into a view model. Alternatively, `execute()` returns `SubmitEnrollmentResult` directly to the caller, and the caller invokes the presenter.

**Both approaches are valid.** Do not create a presenter interface merely to satisfy a diagram. Choose the pattern with clear responsibilities, proper dependency direction, and good testability.

## 16. When can queries map straight to read models?

A course listing screen may display 20 records with title, lesson count, and published flag. When no state transitions or entity invariants are involved, loading 20 full aggregates just to convert them to JSON can be wasteful.

A sound approach is a **read-model projection**:

~~~typescript
// application/course-queries.ts
export type CourseListItem = Readonly<{
  courseId: string;
  title: string;
  lessonsCount: number;
  isPublished: boolean;
}>;

export interface CourseListQuery {
  listVisibleTo(studentId: string): Promise<readonly CourseListItem[]>;
}
~~~

The query adapter can use a SQL projection:

~~~sql
SELECT
  c.course_id,
  c.title,
  COUNT(l.lesson_id) AS lessons_count,
  c.status = 'PUBLISHED' AS is_published
FROM courses c
LEFT JOIN lessons l ON l.course_id = c.course_id
GROUP BY c.course_id, c.title, c.status;
~~~

The SQL above **illustrates projection only** and does not yet enforce viewer authorization. In a real application, the adapter/query must enforce the **proper visibility policy**; never return all courses to everyone merely because a read query bypasses aggregates.

### Benefits and limits

- For **queries**, mapping row → application read DTO → view model may bypass domain entities when no domain behavior is needed.
- For **write commands**, never take a read DTO and write straight back to the database bypassing entity/domain invariants.
- Projections still need type parsing, null handling, authorization, and contract tests.
- If a query must evaluate intricate business decisions, it may still need domain policies or verified facts; “read-only” does not automatically exempt every rule.

Separating read models and write models cleanly like this is often called **lightweight CQRS**; it does not require event sourcing or two separate databases.

## 17. Nulls, missing fields, and PATCH: mapping semantics accurately

A common source of bugs is treating **missing field**, **null**, and **empty string** identically.

Suppose a UI allows updating a student's profile with a `displayName` field:

| HTTP input | *Possible* chosen meaning | Consequence if mapped wrongly |
| --- | --- | --- |
| Missing `displayName` | Keep current name unchanged | Accidentally sets null |
| `{"displayName": null}` | Clear name if policy permits | Mistaken for omitted field |
| `{"displayName": ""}` | Empty string, potentially rejected | Silently treated as clearing |
| `{"displayName": "Mai"}` | Set new name | Writes value |

**Exact semantics must be defined by the API and business rules**; this table is not a universal standard for every product.

An input type expressing PATCH semantics could look like:

~~~typescript
export type DisplayNameChange =
  | { kind: "unchanged" }
  | { kind: "clear" }
  | { kind: "set"; value: string };

export function parseDisplayNamePatch(
  body: unknown
): DisplayNameChange {
  if (
    typeof body !== "object" ||
    body === null ||
    Array.isArray(body)
  ) {
    throw new Error("INVALID_PATCH");
  }

  const raw = body as Record<string, unknown>;

  if (!Object.prototype.hasOwnProperty.call(raw, "displayName")) {
    return { kind: "unchanged" };
  }

  if (raw.displayName === null) return { kind: "clear" };

  if (
    typeof raw.displayName === "string" &&
    raw.displayName.trim().length > 0
  ) {
    return { kind: "set", value: raw.displayName };
  }

  throw new Error("INVALID_DISPLAY_NAME");
}
~~~

Deciding whether `clear` is allowed or rejected belongs to the use case/domain per profile policy. The mapper's job is **not losing input intent at the boundary**.

Never write `const name = body.displayName || existingName` when `""`, `null`, `0`, or other falsy values carry distinct contract meaning.

## 18. Mappers must respect units, time, and precision

### 18.1. Time

A system may use:

- HTTP responses: UTC ISO 8601 strings.
- Application DTOs: millisecond timestamps.
- Domain: an `EnrollmentWindow` value object or absolute instant.
- Database: `TIMESTAMPTZ`/`Date` per driver.

Never confuse **seconds** with **milliseconds**:

~~~typescript
const seconds = 1_800_000_000;
const milliseconds = seconds * 1000;

// Unit verified against contract before constructing Date.
const submittedAtIso = new Date(milliseconds).toISOString();
~~~

Never guess units by counting digits. Contracts must state units explicitly. If a user enters local date/time, the adapter needs the timezone; the domain should receive either an absolute instant or an explicitly typed calendar value.

### 18.2. Currency

Sending `100000` without stating VND, cents, or USD invites bugs. A `Money` value object can store integer minor units alongside a currency code. Presenters format per locale; persistence stores amount and currency separately.

~~~typescript
type TuitionDto = Readonly<{
  minorUnits: number;
  currency: "VND" | "USD";
}>;

// The HTTP presenter decides whether to format "100.000 ₫" or "$100.00".
~~~

Never let `parseFloat("100.000 ₫")` or ad-hoc rounding inside an entity determine business monetary amounts.

### 18.3. IDs

`StudentId` and `CourseId` may both be strings externally yet carry **distinct semantics**. VO factories prevent swapping inputs or mixing up foreign keys when calling ports. Renaming database columns must not alter ID content if domain identity has not changed.

### 18.4. Enums/statuses

An API might use `"pending"` while the domain uses `"PENDING"`. Map explicitly and **reject unknown values** at the entry gate instead of silently assigning a default status. When adding a new enum value, update mappers, presenters, schemas, and tests together.

## 19. Data security and preventing mass assignment

A common bug:

~~~typescript
// Unsafe: whatever the body contains goes straight into the write call.
await prisma.enrollment.create({ data: req.body });
~~~

A client can inject fields the API never intended to allow editing: `status`, `approvedBy`, `isAdmin`, `rowVersion`, or `createdAt`. That is the **mass assignment** risk.

Instead, the inbound mapper must **allowlist** valid fields, the command must carry only facts allowed by the use case, and entities must expose behaviors protecting invariants.

~~~typescript
const command = {
  actorStudentId: authenticatedStudentId,
  courseId: parsed.value.courseId
};
// Never take status, approvedBy, or id from the HTTP body.
~~~

On the response side, allowlist as well:

~~~typescript
const responseBody = {
  enrollmentId: receipt.enrollmentId,
  status: receipt.status
};
// Never serialize an entire entity or record holding internal info.
~~~

### Where are permissions checked?

- **Authentication adapter:** establishes the real actor from token/session.
- **Application/use case:** verifies the actor is authorized to perform the goal.
- **Domain:** guards state transitions, invariants, and domain-fact policies.
- **Query adapter:** filters data to the authorized visibility scope.
- **Presenter:** hides sensitive details and formats per public contract.

**Hiding a button in the UI is not security.** Even if a view model says `canApprove: false`, the server must still enforce authorization when receiving an approval command.

## 20. Evolving schemas: versioning and compatibility

Boundaries can evolve independently:

1. **API v1 → v2:** rename `courseId` to `course_id`, add new fields.
2. **Domain:** update enrollment policy or introduce a new status.
3. **Database:** rename columns, change data types, split tables.
4. **Messages:** introduce `EnrollmentCreatedV2` for consumers.
5. **UI:** change date formatting or localized status display.

If all layers share a single DTO class, a change on one side ripples everywhere.

### API version adapter example

~~~typescript
type EnrollV1 = { courseId: string };
type EnrollV2 = { course_id: string };

function v1ToCommand(body: EnrollV1, actorId: string) {
  return {
    actorStudentId: actorId,
    courseId: body.courseId
  };
}

function v2ToCommand(body: EnrollV2, actorId: string) {
  return {
    actorStudentId: actorId,
    courseId: body.course_id
  };
}
~~~

Both boundary mappers produce **one business command**. In production, runtime parsing/validation is still required before calling these functions.

### Database migrations

If `submitted_at` changes from string to a proper timestamp column, the adapter mapper and migration must update; domain keeps `submittedAtMs` if semantics stay the same. When legacy rows violate new invariants, establish an **explicit data migration/remediation plan** rather than patching values silently inside an entity getter.

### Message schema versioning

~~~json
{
  "eventType": "EnrollmentCreated",
  "schemaVersion": 1,
  "eventId": "evt-42",
  "data": {
    "enrollmentId": "enr-42",
    "studentId": "student-7",
    "courseId": "course-9"
  }
}
~~~

This is an **integration message DTO**, not the `Enrollment` entity. The message adapter owns schema and version. If an outbox is needed, emitting the event alongside the business transaction must be guaranteed by the adapter; consumers must handle duplicate deliveries.

Never assume a `v2` schema can immediately replace `v1` while consumers have not upgraded yet. Compatibility is part of the boundary contract.

## 21. Concurrency and transactions: mappers do not replace repositories

An entity and mapper can be completely bug-free while the system still fails when two concurrent requests create enrollments.

~~~text
Request A: finds no existing enrollment
Request B: finds no existing enrollment
Request A: insert succeeds
Request B: insert succeeds (if no constraint exists)
~~~

**Mappers only translate representations.** They cannot enforce “at most one enrollment per student–course pair.” The repository adapter/transaction must enforce atomic operations and proper constraints.

### 21.1. Expressing concurrency in ports

~~~typescript
type RegisterOutcome =
  | { kind: "created"; entity: Enrollment }
  | { kind: "already-enrolled"; entity: Enrollment }
  | { kind: "course-changed" };

interface EnrollmentRegistrar {
  registerOnce(input: {
    entity: Enrollment;
    expectedCourseRevision: number;
  }): Promise<RegisterOutcome>;
}
~~~

The use case only specifies the **contract**. The adapter can use unique constraints, conditional inserts, and optimistic locking. For state updates, the adapter can run `UPDATE ... WHERE version = expectedVersion`, returning a conflict outcome when zero rows match.

### 21.2. Business uniqueness vs. request idempotency

A unique key `(student_id, course_id)` works **only if the product forbids multiple enrollments for the same pair**. If re-enrollment across terms is permitted, you need `offeringId`/`attemptId` or an explicit “one active enrollment” constraint.

A request that times out after commit may be retried. Idempotency keys, business unique keys, and looking up prior outcomes are separate mechanisms; mappers should not arbitrarily assume every repeated request is valid or invalid.

### 21.3. Where should version metadata live?

If `row_version` exists solely to detect lost updates, the repository can return:

~~~typescript
type LoadedEnrollment = Readonly<{
  entity: Enrollment;
  version: number;
}>;
~~~

There is no need to place `version` on the domain entity unless it carries domain meaning. Adapters/ports define how version is used when saving.

**Separating data boundaries does not reduce consistency requirements**: sound domain policy and atomic commits are both indispensable.

## 22. Testing mappings at every boundary

A key strength of separating DTO/VO/entity/view model is writing tests **right where each failure mode happens**.

### 22.1. Testing HTTP input parsing

~~~typescript
import { strict as assert } from "node:assert";
import { parseEnrollBody } from "../adapters/http/parse-enroll-body";

assert.deepEqual(
  parseEnrollBody({ courseId: "course-9" }),
  { ok: true, value: { courseId: "course-9" } }
);

for (const bad of [
  null,
  [],
  {},
  { courseId: 9 },
  { courseId: "" }
]) {
  assert.deepEqual(
    parseEnrollBody(bad),
    { ok: false, code: "INVALID_REQUEST" }
  );
}
~~~

This test verifies **protocol shape** without pretending to verify whether the course exists.

### 22.2. Testing Value Objects

~~~typescript
import { CourseId, StudentId } from "../domain/identifiers";

const course = CourseId.from("course-9");
assert.equal(course.value, "course-9");
assert.equal(course.equals(CourseId.from("course-9")), true);

assert.throws(() => CourseId.from("student-9"));
assert.throws(() => StudentId.from("course-9"));
assert.throws(() => CourseId.from(null));
~~~

This test verifies **domain ID semantics**, needing neither HTTP server nor database.

### 22.3. Testing entity reconstitution from rows

~~~typescript
import { enrollmentFromRow } from
  "../adapters/persistence/enrollment-mapper";

const mapped = enrollmentFromRow({
  enrollment_id: "enr-42",
  student_id: "student-7",
  course_id: "course-9",
  status_code: "PENDING",
  submitted_at: new Date("2026-12-10T09:30:00.000Z"),
  row_version: 5
});

assert.equal(mapped.entity.status, "PENDING");
assert.equal(mapped.entity.courseId.value, "course-9");
assert.equal(mapped.version, 5);

assert.throws(() => enrollmentFromRow({
  enrollment_id: "enr-42",
  student_id: "student-7",
  course_id: "course-9",
  status_code: "UNKNOWN",
  submitted_at: new Date("2026-12-10T09:30:00.000Z"),
  row_version: 5
}));
~~~

This test checks that the adapter mapper **refuses unknown statuses**. You can also test `Invalid Date` timestamps, negative versions, bad IDs, and missing columns.

### 22.4. Testing the use case with fake ports

~~~typescript
import { Course } from "../domain/course";
import { SubmitEnrollment } from
  "../application/enrollment/submit-enrollment";

const calls: string[] = [];

const useCase = new SubmitEnrollment(
  {
    async getById(id) {
      calls.push("read-course");
      return {
        course: Course.restore({
          id: id.value,
          status: "PUBLISHED",
          closesAtMs: 2000
        }),
        revision: 8
      };
    }
  },
  {
    async registerOnce(input) {
      calls.push("register");
      assert.equal(input.expectedCourseRevision, 8);
      return {
        kind: "created",
        entity: input.entity
      };
    }
  },
  { next: () => "enr-42" },
  { nowMs: () => 1000 }
);

const outcome = await useCase.execute({
  actorStudentId: "student-7",
  courseId: "course-9"
});

assert.deepEqual(outcome, {
  kind: "created",
  receipt: {
    enrollmentId: "enr-42",
    courseId: "course-9",
    status: "PENDING",
    submittedAtMs: 1000
  }
});
assert.deepEqual(calls, ["read-course", "register"]);
~~~

This test proves **the use case orchestrates properly and returns an application DTO**, free of Express or Prisma. A separate test should verify that a `DRAFT` course does not call `registerOnce`.

### 22.5. Testing presenter mapping

~~~typescript
import { presentEnrollmentResult } from
  "../adapters/http/enrollment-response";

const response = presentEnrollmentResult({
  kind: "created",
  receipt: {
    enrollmentId: "enr-42",
    courseId: "course-9",
    status: "PENDING",
    submittedAtMs: 1000
  }
});

assert.deepEqual(response, {
  status: 201,
  body: {
    outcome: "created",
    enrollment: {
      enrollmentId: "enr-42",
      courseId: "course-9",
      status: "pending",
      submittedAt: "1970-01-01T00:00:01.000Z"
    }
  }
});
~~~

Presenter tests do not need to instantiate entities. They verify exact **API shape**, field names, status conversions, and timestamp formatting.

### 22.6. What requires testing with a real database?

| What must be proven | Test type |
| --- | --- |
| HTTP body parses accurately | Inbound mapper unit test |
| VOs reject malformed IDs | Domain unit test |
| Entity restore and guards work | Domain/mapper unit test |
| Use case calls ports in right order | Use case test with fakes |
| Presenter leaks no internal fields | Presenter snapshot/contract test |
| DB converter reads/writes timestamps and enums accurately | Adapter integration test |
| Unique constraint blocks concurrent duplicate inserts | Database concurrency integration test |
| Optimistic version check catches stale writes | Repository contract/integration test |
| Application/domain import no ORM/HTTP | Architecture test/import rule |
| Public API stays version-compatible | API contract test |

Fake ports do not verify database transactions. Conversely, an integration test verifying a successful insert does not prove the controller isn't leaking sensitive fields. Separating boundaries defines the exact scope of each test.

## 23. Common mapping anti-patterns

| Anti-pattern | Consequence | Better approach |
| --- | --- | --- |
| `req.body as DomainEntity` | Bypasses validation and guards | Parse request, command, domain factory |
| API directly accepts `Prisma.CreateInput` | Clients can inject internal fields | Intent-driven allowlist DTO |
| ORM model returned raw to frontend | Schema coupling and data leak risk | Application result + presenter view model |
| Entity imports `Express.Request` | Domain bound to protocol | HTTP adapter maps to command |
| Domain imports `Prisma.Enrollment` | Dependency Rule inverted | Persistence mapper in adapter |
| Controller directly flips `PENDING → ACTIVE` | Bypasses domain transition guard | Use case invokes `Enrollment.approve()` |
| Mapper sets `status = ACTIVE` from another field | Business logic hidden inside mapping | Named domain policy/behavior |
| Unconditionally turning `null` into `undefined` | Loses PATCH/clear semantics | Parse absent/null/value separately |
| Storing money in unitless floats | Monetary inaccuracies | Money VO + minor units + currency |
| Converting ISO dates without explicit timezone | Wrong enrollment cutoffs | Explicit time contract, presenter formatting |
| `save(entity)` returns `boolean` for all outcomes | Cannot tell duplicate, conflict, or failure apart | Port with meaningful result union |
| Using UI DTO as domain input | UI edits alter policy | Dedicated application command |
| Using read-model query to update DB | Easily bypasses entity invariants | Write commands via use case/domain |
| Ignoring unknown enums from DB | Corrupt data enters domain | Strict mapper + migration |
| Type-casting `as ValueObject` | Compiler trusts it without runtime validation | Runtime factory |
| Putting entire entity into event payload | Coupling and internal schema leaks | Versioned message DTO |
| Setting `req.user` from JSON body | Client spoofs actor | Identity from trust boundary |
| Mixing database transactions and domain policy inside mapper | Blurred, hard-to-test responsibilities | Mapper translates representation; adapter handles consistency |

**You do not necessarily have to eliminate every DTO with “overlapping fields.”** What matters is **contract ownership and independent reasons to change**. If two DTOs share three properties yet one belongs to API v1 and the other is an application command, keeping them separate can still stabilize the system.

## 24. How to refactor when a system passes one model across every layer

Suppose the existing flow looks like:

~~~text
Express Request
  -> Prisma Enrollment Model
  -> EnrollmentService.update(fields)
  -> Prisma save()
  -> JSON.stringify(prismaEnrollment)
~~~

Step-by-step refactoring plan:

1. **Map out data crossing every boundary.** Note where inputs originate, who consumes outputs, and which fields exist solely for DB/UI.
2. **Classify hidden rules.** ID formatting, state transitions, permissions, uniqueness, and technical errors are separate concerns.
3. **Create application commands/results first.** Define `SubmitEnrollmentCommand` and `SubmitEnrollmentResult` without framework imports.
4. **Add inbound mappers.** Parse body into commands with actor from auth; keep existing APIs working.
5. **Create Value Objects and entity factories.** Move invariant checks into the domain, removing public setters that bypass guards.
6. **Define application-side ports.** Declare `CourseReader`/`EnrollmentRegistrar` around business needs rather than copying ORM APIs.
7. **Extract persistence mappers.** Map row/ORM → entity via `restore`; entity → write values; keep transactions in adapters.
8. **Create receipts and presenters.** Return only business facts; format dates/statuses and HTTP codes in presenters.
9. **Add tests for each mapping step.** Cover invalid inputs, corrupt rows, permissions, non-disclosed fields, and real concurrency.
10. **Verify import directions.** Domain/application must not depend on adapters, ORMs, or HTTP frameworks.
11. **Preserve public compatibility.** Use versioned adapters or controlled migrations when changing APIs/schemas.
12. **Remove legacy paths after comparing behavior.** Never leave two write paths (direct ORM vs. domain use case) coexisting unintentionally.

The goal is not “more classes,” but ensuring **changing UI or database does not force policy rewrites**, and every entity creation/update path enforces invariants.

## 25. Practice exercises

### Exercise 1 — Placing a mapper in the right layer

A function `mapEnrollmentToHttpResponse(entity)` lives in `domain/enrollment.ts` and imports `Express.Response`.

**Task:** Point out the wrong dependency direction and propose the proper location.

**Hint:** Place it in the HTTP presenter/adapter. If an entity must be converted to a result DTO, do that in application; the presenter handles HTTP details.

### Exercise 2 — Unexpected DB value

The repository returns `status_code = "DONE"`, whereas domain only has `PENDING`, `ACTIVE`, `CANCELLED`.

**Hint:** The mapper must report an invalid status; never silently convert `DONE` to `ACTIVE` without a confirmed migration or compatibility rule.

### Exercise 3 — Separating commands and views

The frontend wants to add `statusLabel = "Pending approval"` and `canCancel = true` to the enrollment card. Should both be added to the entity?

**Hint:** `statusLabel` belongs to the view model/localization; `canCancel` is a UI hint derived from trusted permissions/state. Domain retains the real cancellation policy; the server re-checks on command receipt.

### Exercise 4 — Client-supplied student ID

The body contains `{"studentId":"student-8","courseId":"course-9"}`, while the authenticated token belongs to `student-7`.

**Hint:** For a self-service use case, ignore arbitrary `studentId` from the body. The adapter builds the command using the verified actor; the use case applies student policy or delegated-enrollment authorization.

### Exercise 5 — DTO for PATCH

The API specifies: omitted `displayName` means keep current; `null` means clear; non-blank string means update.

**Hint:** Use a union like `unchanged | clear | set(value)`, never `body.displayName || oldValue`.

### Exercise 6 — Currency conversion

The DB stores `fee_minor_units = 150000`, `currency = "VND"`. The presenter must format according to the user's locale.

**Hint:** The adapter maps columns into a Money VO; application preserves amount and currency; presenter formats. Never pass pre-formatted display strings as monetary values inside the domain.

### Exercise 7 — Querying without aggregates

A search page lists 50 courses and needs only title, lesson count, and status. Must you instantiate 50 `Course` entities?

**Hint:** Not if you are only displaying permission-filtered data without running domain behaviors. Use query projection → read DTO → view model. Write commands still enforce invariants.

### Exercise 8 — Concurrent data

Two requests create an enrollment simultaneously; entity ↔ row mappers are both correct, yet the database inserts two rows. Where is the bug?

**Hint:** Mappers are not responsible for uniqueness. The write port/adapter must guarantee atomic operations with constraints/transactions, backed by concurrency integration tests.

### Exercise 9 — API versioning

REST v1 returns `submittedAtMs`, while REST v2 returns ISO `submittedAt`. Must the entity change?

**Hint:** No, if domain semantics have not changed. Keep an application receipt with an explicit timestamp; two presenters/versioned adapters format per their contracts.

### Exercise 10 — Dependency inversion violation

`domain/Enrollment.ts` imports `application/SubmitEnrollmentDto` to construct an entity.

**Hint:** Domain is depending on an outer layer. Entity factories accept domain VOs/facts; application maps commands into domain facts before calling the factory.

## 26. Data boundary review checklist

Before merging a change with new DTOs or mappers, verify:

- **Data source:** Does this type belong to HTTP, messaging, application, domain, or persistence?
- **Owner:** Does the mapper sit on the side that knows the technical representation rather than inside business policy?
- **Dependency Rule:** Are there any imports from domain/application into adapters/ORMs/frameworks?
- **Semantics:** Even with identical field names, do units, timestamps, enums, or permission scopes differ?
- **Validation:** Is `unknown` data parsed at runtime at the entry gate?
- **Invariants:** Are entities/value objects constructed via factories/`restore` that enforce rules?
- **Authorization:** Does the actor come from an authenticated source? Does the use case check permissions?
- **Allowlists:** Does input allow only permitted edits, and does output disclose only required fields?
- **Null/PATCH:** Are absent, null, and provided values clearly distinguished?
- **Time/Money:** Are UTC/ISO, milliseconds/seconds, and minor units/currency explicitly contracted?
- **Concurrency:** Do adapters enforce transactions, uniqueness, or version checks as contracted?
- **Idempotency:** Are retries prevented from being misread as fresh creations or incomplete transactions?
- **Compatibility:** When APIs/messages/databases change, are mappings properly versioned/migrated?
- **Testing:** Are there unit tests for mappers, use cases, presenters; integration tests for repositories; architecture tests for imports?

You do not need a dedicated mapper class for every simple type conversion. Yet **every boundary crossing must have a clear owner responsible for preserving meaning**.

## 27. Takeaways

**DTOs transfer data across boundaries; Value Objects protect value semantics; entities protect identity and behavior; view models present data for consumer needs.** They may share similar fields without sharing the same responsibility.

In Clean Architecture:

- **Inbound adapters** parse protocols and map requests into application commands.
- **Use cases/application** convert commands into domain facts, coordinate entities/VOs via ports, and produce business-meaningful response DTOs.
- **Domain** owns invariants and behavior, free of HTTP/ORM imports.
- **Persistence adapters** map database records ↔ domain entities while upholding contractual transactions/constraints.
- **Presenters/output adapters** map application results into view models, HTTP/CLI formats, or integration schemas.

Placing mappings in the right positions lets you **swap UIs, databases, or frameworks without rewriting business policy**, while reducing corrupt data, lost semantics, information leaks, and bypassed domain invariants.
