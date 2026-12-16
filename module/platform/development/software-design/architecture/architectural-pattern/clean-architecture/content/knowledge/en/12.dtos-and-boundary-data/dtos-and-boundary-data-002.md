# Passing Only Necessary Data Across Boundaries and Avoiding Outer-Layer Structures

## 1. Lesson goal: boundaries carry data, not technology

A learner clicks **Register for Course**. The HTTP controller may receive a request containing headers, cookies, query strings, connection metadata, middleware state, tokens, and a body. Yet the **Register for Course** use case only needs to know who the authenticated learner is, which course they are registering for, and the business facts required to make a decision.

If you pass the raw HTTP `Request` object into the use case, registration policy becomes coupled to the framework. If you pass a raw ORM entity from the database through the use case and return it directly as JSON, the system can leak persistence state, private data, and schema details to a public interface.

This is why we must **pass only necessary data across boundaries** (*boundary data minimization*) and **avoid structures coupled to outer layers**.

This lesson belongs to the **DTOs and Boundary Data** chapter of the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE** module. The module scope covers applying Clean Architecture to separate business policies from UI, databases, and frameworks according to the **Dependency Rule**; designing entities, use cases, boundaries, adapters, composition roots, and dependency tests to keep systems adaptable.

After this lesson, you will be able to:

1. Identify data boundaries between transport, application, domain, persistence, and external systems.
2. Design **input commands**, **output results**, **read DTOs**, and **output ports** tailored strictly to inner-layer needs.
3. Prevent HTTP, ORM, SDK, DB row types, and framework exceptions from leaking into entities/use cases.
4. Separate format conversion, input validation, authorization checks, and Value Object creation by responsibility.
5. Recognize **over-posting/mass assignment**, **over-fetching**, sensitive data leaks, and overly broad DTOs.
6. Verify data contracts, import rules, and transactional correctness with appropriate tests.
7. Know when to add a dedicated mapper and when a concise inline conversion inside an adapter suffices.

> **Core principle:** Data crossing a boundary must serve a **specific contract needed by the consumer**, not mirror every field present in a request, database table, or SDK payload.

## 2. What is a “boundary” in Clean Architecture?

A **boundary** is a border of responsibility or dependency between components. When crossing a boundary, data must be expressed in the **language and contract of the receiving side**, without forcing the receiver to depend on how the sender is implemented.

Typical boundaries:

| Boundary | Outer side typically has | Inner side should receive | What must not cross |
| --- | --- | --- | --- |
| HTTP controller → application input | `Request`, headers, query, body, session, principal | Neutral command/query DTO | Express/Fastify objects, `Response`, cookies, raw access tokens |
| Application → domain | Validated command, business facts | Entity/Value Object, domain policy input | HTTP status codes, JSON field names, ORM metadata |
| Application → output port | Data to persist/query, operation intent | Contract owned by the use case | `PrismaClient`, `DbConnection`, framework SQL ASTs |
| Persistence adapter → application/domain | Row, ORM model, transaction handle | Entity/domain value or port-defined read DTO | Lazy-loaded proxies, tracking state, raw DB exceptions |
| Third-party adapter → application | Vendor DTO, response code, token | Stable value/result defined by the port | `AxiosResponse`, vendor enums, raw third-party JSON |
| Application output → presenter | Neutral result/response model | Channel-specific HTTP/GraphQL/CLI output | SQL/ORM objects or internal secrets |

**A boundary does not have to be an inter-process boundary.** A use case and an adapter may run inside the same process, yet source-code dependency direction must still be preserved.

```mermaid
flowchart LR
  Client["HTTP Client"]
  In["Inbound HTTP adapter"]
  App["Application: input port + use case"]
  Domain["Domain: entity/policy"]
  Out["Outbound adapter"]
  DB[("Database")]

  Client -->|"JSON request"| In
  In -->|"Command DTO"| App
  App -->|"Value Objects / policy facts"| Domain
  App -->|"Output port contract"| Out
  Out -->|"Driver + DB row"| DB
  App -->|"Result DTO"| In
  In -->|"JSON response"| Client
```

The arrows above depict **runtime data flow and call flow**, not the source-code import graph. At runtime, the application calls the adapter through a port; in **source code**, the adapter imports abstractions owned by the application.

### 2.1. “Crossing a boundary” is not the same as “serializing over a network”

Within a single process, passing `{ learnerId, courseId }` is a function call. Over HTTP or a message broker, data must be serialized, versioned, and validated. Both require explicit contracts, though their **operational cost and trust guarantees differ**.

Clean Architecture's job is to manage **dependency direction and policy ownership**, not to require JSON, queues, or separate DTO classes at every boundary.

## 3. What is a DTO, and how does it differ from Entity, Value Object, and ORM Model?

A **DTO (Data Transfer Object)** is a structure that transfers data across a boundary or between two responsibilities. A DTO typically holds only the needed fields, carries no full business behavior, and holds no connection/transaction handles.

| Type | Role | Example | Key point to remember |
| --- | --- | --- | --- |
| **HTTP Request DTO** | Transport contract received from client | `{ course_id: string }` | Untrusted data, tied to API version |
| **Application Command DTO** | Intent to invoke a use case | `{ learnerId, courseId }` | May combine data from an authenticated principal |
| **Application Result DTO** | Business outcome of a use case | `{ kind: "created", enrollmentId }` | Contains no HTTP status or ORM model |
| **Read DTO / Projection** | Display data required for a query | `{ courseTitle, status, registeredAtIso }` | May not need to reconstruct a domain aggregate |
| **Domain Entity** | Identity, lifecycle, invariants | `Enrollment.cancel()` | Not a DTO; contains behavior and business rules |
| **Value Object** | Pure value and invariants | `EnrollmentId`, `Money` | Suitable in inner layers when semantically appropriate |
| **ORM/Persistence Model** | DB mapping, relations, tracking | `EnrollmentRow` or Prisma model | Belongs to infrastructure, not a public API |

Having identical fields **does not mean two objects share the same contract**. `course_id` in JSON, `courseId` in a command, and column `course_id` in SQL might hold the same value today yet be **owned by three different sides**.

The goal is not to force 5 DTO classes for 5 layers. They can be small object literals/readonly types mapped directly inside an adapter. Split them only when an independent contract or reason to change needs protection.

## 4. The rule of “passing only what the receiver needs”

To determine what data crosses a boundary, ask:

- **What decision must the receiver make?** A registration use case needs which learner, which course, and status/seat availability facts; it does not need `user-agent` or a response object.
- **Where does each value come from, and is it trusted?** `learnerId` comes from the authenticated principal; `courseId` comes from the route/body and must be validated.
- **Who owns the field name and format?** `course_id` belongs to API transport; the application may use `courseId`.
- **Does this field over-expose data?** A learner's query does not need another user's email, payment token, or internal notes.
- **Does this field tie us to an implementation?** Exporting `status: Prisma.Enums.Status` pulls the ORM inward.
- **When the API or DB changes, what must be edited?** Renaming a transport field should not touch the use case; changing SQL schema should not touch the entity.

### 4.1. Data matrix for a course registration

Assume the learner is logged in and sends a request:

```http
POST /courses/clean-101/enrollments
Authorization: Bearer <token>
Content-Type: application/json

{}
```

With this contract, the course ID is in the route and learner identity comes from the principal. Each boundary needs only:

| Step | Minimum data | Must not pass |
| --- | --- | --- |
| HTTP → controller | Route `courseId`, authenticated principal, request info for validation | Database connection, entire user profile |
| Controller → use case | `learnerId`, `courseId` | Bearer token, cookies, IP, `req`, `res` |
| Use case → domain policy | Course status, timestamp, remaining seats, existing enrollment | Raw DB row, vendor JSON, ORM transaction |
| Use case → write port | ID and required write payload; consistency boundary requirement | Entire HTTP request or response JSON |
| Use case → controller | `created/already_registered/unavailable/full` + ID when needed | Entity with internal fields, SQL error, stack trace |
| Query → learner | Course code, title, status, registration timestamp | Other users' PII, undisclosed internal pricing, tokens |

This is a **design pattern**, not a rigid rule that every use case must carry these exact fields. If policy adds tenant scoping, tuition, or waitlists, the contract must evolve deliberately rather than “trimming fields” until semantics are lost.

### 4.2. Three benefits of passing minimal data

1. **Reduced coupling:** the use case remains unaware of fields that exist solely because of the framework.
2. **Reduced risk:** fewer sensitive fields and fewer inputs can be misused.
3. **Improved readability:** a signature like `execute({ learnerId, courseId })` expresses intent far better than `execute(req)`.

However, “minimal” does not mean omitting essential facts. You cannot evaluate capacity with only `courseId` if you lack consistent quota facts; those facts must be retrieved via an appropriate port.

## 5. Flawed design: letting HTTP/ORM types enter the use case

### 5.1. Anti-pattern: use case accepts a raw HTTP Request

```ts
// WRONG: application depends on Express and transport details.
import type { Request, Response } from "express";
import { PrismaClient } from "@prisma/client";

export class RegisterCourse {
  constructor(private readonly prisma: PrismaClient) {}

  async execute(req: Request, res: Response): Promise<void> {
    const learnerId = req.body.learnerId;
    const courseId = req.params.courseId;

    await this.prisma.enrollment.create({
      data: { learnerId, courseId, status: "ACTIVE" }
    });
    res.status(201).json({ ok: true });
  }
}
```

Problems:

- Application imports Express/Prisma, **violating the Dependency Rule**.
- `learnerId` is supplied by the client, enabling identity spoofing.
- No checks for open course, seat availability, duplicate registration, or transactions.
- HTTP status codes and DB APIs are tightly bound to the use case; hard to invoke from a CLI/queue.
- Prone to leaking raw driver errors/stack traces or exposing schema details.

If you split this into three methods `handle()`, `service()`, and `repository()` while still passing raw `req` through all three, the architecture **still lacks a real boundary**.

### 5.2. Anti-pattern: returning an entire ORM entity externally

```ts
// WRONG: database fields accidentally become the public API.
const enrollment = await prisma.enrollment.findUnique({
  where: { id: enrollmentId },
  include: { learner: true, course: true }
});

return res.json(enrollment);
```

If `learner` contains an email, account lock status, support notes, or internal fields, the JSON response can leak data beyond what is needed. Changing ORM `include` relations silently changes the API even without any product decision.

**Fix:** select only needed fields or map to an allowlisted response DTO; verify viewer authorization for the record; never let DB schema define the API directly.

### 5.3. Anti-pattern: output port returns an SDK response

```ts
// WRONG: application abstraction depends on an external SDK.
import type { AxiosResponse } from "axios";

export interface CourseCatalogPort {
  fetchCourse(id: string): Promise<AxiosResponse<VendorCourseDto>>;
}
```

A port like this forces the use case to understand `response.data`, status codes, and vendor DTOs. Replacing Axios or the provider may force application changes.

A good port describes the **business capability needed**:

```ts
// GOOD: contract owned by the application.
export interface CourseAvailability {
  getEnrollmentStatus(courseId: string):
    Promise<"OPEN" | "CLOSED" | "NOT_FOUND">;
}
```

If infrastructure failures need distinction, the adapter **throws a standardized error** (or returns an explicitly defined error result), rather than turning a timeout into `"CLOSED"`. The port must provide enough semantics for the use case to act correctly rather than oversimplifying away critical states.

## 6. Designing the course registration flow from the inside out

We will use a relatively small scenario with complete boundaries:

- Learner `learner-42` is authenticated.
- Course `clean-101` must be published, open for registration, and before its start time.
- There cannot be more than `capacity` ACTIVE enrollments.
- A learner who is already ACTIVE in the same course is considered already registered; no second row is created.
- Competing requests must not exceed the quota.
- The HTTP controller does not enforce business rules on its own.

In this example, **course registration state is stored within the same transactional system**. If the course resides in an external service, a local transaction cannot guarantee an atomic lock across two services; a different consistency design is required.

### 6.1. Separating Domain Policy from transport data

```ts
// src/domain/RegistrationPolicy.ts
export type RegistrationFacts = Readonly<{
  existingActiveEnrollmentId: string | null;
  published: boolean;
  registrationOpen: boolean;
  startsAtEpochMs: number;
  capacity: number;
  activeCount: number;
}>;

export type RegistrationDecision =
  | Readonly<{ kind: "already_registered"; enrollmentId: string }>
  | Readonly<{ kind: "unavailable" }>
  | Readonly<{ kind: "full" }>
  | Readonly<{ kind: "allowed" }>;

export class RegistrationPolicy {
  assess(
    facts: RegistrationFacts,
    nowEpochMs: number
  ): RegistrationDecision {
    if (facts.existingActiveEnrollmentId !== null) {
      return {
        kind: "already_registered",
        enrollmentId: facts.existingActiveEnrollmentId
      };
    }

    if (!Number.isSafeInteger(nowEpochMs) ||
        !Number.isSafeInteger(facts.startsAtEpochMs) ||
        !Number.isSafeInteger(facts.capacity) ||
        !Number.isSafeInteger(facts.activeCount) ||
        facts.capacity < 0 || facts.activeCount < 0 ||
        facts.activeCount > facts.capacity) {
      throw new Error("INVALID_REGISTRATION_FACTS");
    }

    if (!facts.published || !facts.registrationOpen ||
        nowEpochMs >= facts.startsAtEpochMs) {
      return { kind: "unavailable" };
    }

    if (facts.activeCount >= facts.capacity) {
      return { kind: "full" };
    }

    return { kind: "allowed" };
  }
}
```

`RegistrationFacts` contains only **the facts the policy needs**. No raw JSON, IP addresses, Prisma models, or HTTP codes. `startsAtEpochMs` is a timestamp normalized from a trusted source. A production system also needs to validate configured timestamps and handle malformed data right at the adapter/domain boundary.

Checking duplicate registration before closed-course conditions is an **illustrative product assumption** of this example: retrying an ACTIVE enrollment returns `already_registered`. If the product prefers hiding course state or not revealing records, confirm the desired behavior.

### 6.2. Input DTO as an application contract

```ts
// src/application/RegisterEnrollment.ts
export type RegisterEnrollmentCommand = Readonly<{
  learnerId: string;
  courseId: string;
}>;

export type RegisterEnrollmentResult =
  | Readonly<{ kind: "created"; enrollmentId: string }>
  | Readonly<{ kind: "already_registered"; enrollmentId: string }>
  | Readonly<{ kind: "course_not_found" }>
  | Readonly<{ kind: "unavailable" }>
  | Readonly<{ kind: "full" }>;

export interface RegisterEnrollmentInputPort {
  execute(command: RegisterEnrollmentCommand):
    Promise<RegisterEnrollmentResult>;
}
```

Here **the command contains exactly two fields** meaningful to the use case. Do not pass a client-specified `status: "ACTIVE"`: initial status is determined by business policy. Do not pass client-supplied `price` or `capacity`: those must come from trusted sources.

If multiple channels such as HTTP, message consumers, and CLI call the use case, each adapter translates its incoming data into **the same neutral command**.

### 6.3. Output port defining minimal transactional data

```ts
// src/application/ports.ts
import type { RegistrationFacts } from "../domain/RegistrationPolicy";

export interface RegistrationSession {
  // Only the facts needed to evaluate policy; do not return a Course ORM model.
  getRegistrationFacts(
    learnerId: string,
    courseId: string
  ): Promise<RegistrationFacts | null>;

  createActive(input: Readonly<{
    enrollmentId: string;
    learnerId: string;
    courseId: string;
    registeredAtEpochMs: number;
  }>): Promise<void>;
}

export interface RegistrationTransaction {
  // Protects consistency of course quota and related write paths.
  withCourseBoundary<T>(
    courseId: string,
    operation: (session: RegistrationSession) => Promise<T>
  ): Promise<T>;
}

export interface Clock {
  nowEpochMs(): number;
}

export interface EnrollmentIdGenerator {
  generate(): string;
}
```

Purpose of the output port:

- The application only knows **which facts to read and what outcome to write**.
- The PostgreSQL/ORM adapter may read extra technical columns to run queries, yet **returns only the values required by the port**.
- The port does not pass connection objects, transaction objects, or driver configs into the application.
- `withCourseBoundary` must ensure commit succeeds before resolving; if commit fails, the Promise rejects.

Preventing race conditions on the last seat belongs to the port's **consistency contract**. If a system also enforces per-learner limits across multiple courses, locking solely by course is insufficient; the boundary must be broadened accordingly.

### 6.4. Use case orchestrates without knowing technology

```ts
// src/application/RegisterEnrollment.ts (implementation)
import { RegistrationPolicy } from "../domain/RegistrationPolicy";
import type {
  Clock,
  EnrollmentIdGenerator,
  RegistrationTransaction
} from "./ports";

export class RegisterEnrollment implements RegisterEnrollmentInputPort {
  constructor(
    private readonly tx: RegistrationTransaction,
    private readonly policy: RegistrationPolicy,
    private readonly clock: Clock,
    private readonly ids: EnrollmentIdGenerator
  ) {}

  async execute(
    command: RegisterEnrollmentCommand
  ): Promise<RegisterEnrollmentResult> {
    if (!command.learnerId.trim() || !command.courseId.trim()) {
      throw new Error("INVALID_ENROLLMENT_COMMAND");
    }

    return this.tx.withCourseBoundary(
      command.courseId,
      async (session): Promise<RegisterEnrollmentResult> => {
        const facts = await session.getRegistrationFacts(
          command.learnerId,
          command.courseId
        );
        if (facts === null) return { kind: "course_not_found" };

        const nowEpochMs = this.clock.nowEpochMs();
        const decision = this.policy.assess(facts, nowEpochMs);

        switch (decision.kind) {
          case "already_registered":
            return decision;
          case "unavailable":
          case "full":
            return decision;
          case "allowed": {
            const id = this.ids.generate();
            await session.createActive({
              enrollmentId: id,
              learnerId: command.learnerId,
              courseId: command.courseId,
              registeredAtEpochMs: nowEpochMs
            });
            return { kind: "created", enrollmentId: id };
          }
        }
      }
    );
  }
}
```

The `execute(command)` signature expresses a business goal. It neither accepts an `any` body nor returns an Express `Response`. The snippets are shown split within the same file for readability; a real project can organize interfaces and classes across multiple files.

**Important note on facts:** `RegistrationFacts` can be loaded inside a transaction and protected against concurrent modification. Passing a small object into a domain policy **does not by itself guarantee atomicity**; correctness depends on the implementation of `RegistrationTransaction` and all related writers.

## 7. Inbound adapter: from HTTP request to trusted command

Data crossing the inbound boundary needs **two distinct validation layers**:

1. **Transport validation:** types, formats, sizes, encoding, and valid fields.
2. **Business validation/authorization in application/domain:** who is permitted to act, whether the course is open, whether seats remain.

Simple HTTP adapter example:

```ts
// src/adapters/http/registerRoute.ts
import type { RegisterEnrollmentInputPort } from "../../application/RegisterEnrollment";

type HttpRequest = {
  params: { courseId?: unknown };
  principal?: { subject?: unknown };
};

type HttpResponse = {
  status(code: number): { json(body: unknown): void };
};

function parseNonBlankString(value: unknown, field: string): string {
  if (typeof value !== "string" ||
      value.trim().length === 0 ||
      value.length > 120) {
    throw new Error("INVALID_" + field);
  }
  return value.trim();
}

export function makeRegisterRoute(useCase: RegisterEnrollmentInputPort) {
  return async (req: HttpRequest, res: HttpResponse): Promise<void> => {
    if (!req.principal) {
      res.status(401).json({ error: "UNAUTHENTICATED" });
      return;
    }

    let learnerId: string;
    let courseId: string;

    try {
      learnerId = parseNonBlankString(req.principal.subject, "PRINCIPAL");
      courseId = parseNonBlankString(req.params.courseId, "COURSE_ID");
    } catch {
      res.status(400).json({ error: "INVALID_INPUT" });
      return;
    }

    try {
      const result = await useCase.execute({ learnerId, courseId });

      switch (result.kind) {
        case "created":
          res.status(201).json({ enrollment_id: result.enrollmentId });
          return;
        case "already_registered":
          res.status(200).json({
            enrollment_id: result.enrollmentId,
            outcome: result.kind
          });
          return;
        case "course_not_found":
          res.status(404).json({ error: "COURSE_NOT_FOUND" });
          return;
        case "unavailable":
        case "full":
          res.status(409).json({ error: result.kind });
          return;
      }
    } catch {
      // Minimal example: do not return raw DB errors or stack traces.
      res.status(500).json({ error: "INTERNAL_ERROR" });
    }
  };
}
```

This code **illustrates shape and responsibility**. Middleware must verify the token before populating `principal`, and in practice a missing or invalid principal should be handled consistently (typically 401 rather than 400). Transaction failures can map to 503/500 depending on system policy; never log tokens or sensitive data.

**Crucial:** `principal.subject` is not a client-submitted body field. If the request acts on behalf of an organization/tenant, the application must also carry a trusted tenant scope and the port must enforce it accordingly.

### 7.1. Preventing mass assignment

For example, a client sends extra fields:

```json
{
  "course_id": "clean-101",
  "learner_id": "another-user",
  "status": "ACTIVE",
  "is_admin": true,
  "discount_percent": 100
}
```

Never write:

```ts
// WRONG: the request body is spread directly into a model or command.
await repository.create({ ...req.body });
```

If the API accepts `course_id` in the body, explicitly allowlist the expected field:

```ts
const body = parseEnrollmentBody(req.body);
const command = {
  learnerId: authenticatedPrincipal.subject,
  courseId: body.course_id
};
```

Fields such as `learner_id`, `status`, `is_admin`, and `discount_percent` are **rejected or ignored under an explicit contract**, never forwarded to persistence. Rejecting unknown fields is often helpful for catching broken client contracts; establish a consistent rule when supporting extensibility/versioning.

## 8. Domain data is not HTTP data

### 8.1. Creating Value Objects where semantics live

`courseId` from the route is an unvalidated string; the domain can represent it with a `CourseId` VO:

```ts
// src/domain/CourseId.ts
export class CourseId {
  private constructor(readonly value: string) {
    Object.freeze(this);
  }

  static from(raw: string): CourseId {
    const normalized = raw.trim();
    if (!/^[a-z0-9][a-z0-9-]{1,63}$/.test(normalized)) {
      throw new Error("INVALID_COURSE_ID");
    }
    return new CourseId(normalized);
  }

  equals(other: CourseId): boolean {
    return this.value === other.value;
  }
}
```

When the use case needs to validate a domain ID, it can call `CourseId.from(command.courseId)` and work with the value object. Do not let the HTTP controller decide every domain invariant; the controller only checks input shape while the domain protects semantics.

In the earlier use case example, we used `string` to keep the snippet uncluttered. That is a choice of **model granularity**, not a rejection of Value Objects. As a module grows, using `CourseId` in commands/ports or instantiating it inside the use case can strengthen contracts while still obeying the Dependency Rule.

### 8.2. Do not use ORM entities as Domain Entities

Code like:

```ts
// WRONG if domain policy depends on ORM metadata.
export class Enrollment extends BaseEntity {
  @Column()
  status!: string;

  @ManyToOne(() => CourseOrmEntity)
  course!: CourseOrmEntity;
}
```

pushes ORM and lazy-relation knowledge into the domain. In Clean Architecture, keep the domain entity independent:

```ts
// src/domain/Enrollment.ts
export type EnrollmentStatus = "ACTIVE" | "CANCELLED";

export class Enrollment {
  private constructor(
    readonly id: string,
    readonly learnerId: string,
    readonly courseId: string,
    private currentStatus: EnrollmentStatus
  ) {}

  static createActive(
    id: string,
    learnerId: string,
    courseId: string
  ): Enrollment {
    if (!id.trim() || !learnerId.trim() || !courseId.trim()) {
      throw new Error("INVALID_ENROLLMENT");
    }
    return new Enrollment(id, learnerId, courseId, "ACTIVE");
  }

  get status(): EnrollmentStatus {
    return this.currentStatus;
  }

  cancel(): void {
    if (this.currentStatus !== "ACTIVE") {
      throw new Error("ENROLLMENT_NOT_ACTIVE");
    }
    this.currentStatus = "CANCELLED";
  }
}
```

The persistence adapter can map an entity to a row or reconstitute an entity from a row using an appropriate factory/domain method. The domain does not need to know about auto-increment PKs, decorators, or drivers.

**A DTO named “Entity” does not make it a domain entity**. Check whether it holds identity/lifecycle/invariants and whether it imports an ORM.

## 9. Outbound adapter: from neutral port to stored data

The application port exposes `getRegistrationFacts()`. The SQL adapter can use joins, subqueries, locks, and numerous technical columns, yet **must not return the entire raw row to the use case**.

Illustrative example:

```ts
// src/adapters/postgres/registrationMapper.ts
import type { RegistrationFacts } from "../../domain/RegistrationPolicy";

type RegistrationDbRow = {
  published_flag: boolean;
  registration_open_flag: boolean;
  starts_at_epoch_ms: number;
  max_seats: number;
  active_enrollment_count: number;
  existing_active_enrollment_id: string | null;
  // The DB may have many extra technical fields that never enter facts.
};

export function toRegistrationFacts(
  row: RegistrationDbRow
): RegistrationFacts {
  if (!Number.isSafeInteger(row.starts_at_epoch_ms) ||
      !Number.isSafeInteger(row.max_seats) ||
      !Number.isSafeInteger(row.active_enrollment_count)) {
    throw new Error("INVALID_PERSISTENCE_DATA");
  }

  return {
    existingActiveEnrollmentId: row.existing_active_enrollment_id,
    published: row.published_flag,
    registrationOpen: row.registration_open_flag,
    startsAtEpochMs: row.starts_at_epoch_ms,
    capacity: row.max_seats,
    activeCount: row.active_enrollment_count
  };
}
```

Here `RegistrationDbRow` is an **adapter-internal type**, never exported as an application contract. `toRegistrationFacts()` is a small but valuable conversion: it produces neutral domain facts and catches invalid data types arriving from infrastructure.

In production, PostgreSQL `BIGINT` values may be returned as strings by the driver; you cannot blindly cast to `number` and skip `Number.isSafeInteger`. Timestamps must be normalized to a consistent timezone and checked for milliseconds vs. seconds units.

### 9.1. Query only the columns needed

An illustrative SQL read projection:

```sql
SELECT
  e.id,
  e.course_id,
  c.title AS course_title,
  e.status,
  e.registered_at
FROM enrollments e
JOIN courses c ON c.id = e.course_id
WHERE e.id = $1
  AND e.learner_id = $2;
```

It avoids `SELECT *`, does not load the learner relation, and skips payment/notes columns unused by the read DTO. **Database-level projection reduces I/O**; mapping down from an overly wide row in code only hides excess data after it has already been fetched.

Keep authorization aligned with the query: `WHERE learner_id = $2` acts as a persistence safeguard; the use case and inbound adapter must still verify the authenticated principal.

### 9.2. Beware ORM state and lazy loading

An ORM model may:

- Have properties/proxies that trigger queries on access.
- Hold a connection/transaction context or change-tracking state.
- Depend on how the ORM serializes `Date`, `Decimal`, or enums.
- Contain circular references or data outside the read DTO's scope.

Passing it through the application or storing it in cache as an immutable DTO is dangerous. The mapper should **materialize only the required plain values** inside the adapter and make explicit when queries execute.

### 9.3. What if a port needs a Domain Entity?

Passing an entity through an output port is not always forbidden. For a write use case that invokes domain behavior, a repository port in application/domain can legitimately return a **pure domain entity**, reconstituted from DB rows by the adapter.

What must be avoided is returning a **framework ORM entity** and forcing inner layers to understand persistence tracking. Distinguish a **domain object** from a **persistence object** by dependencies and responsibilities, not merely by the name `Enrollment`.

## 10. Output DTO and Presenter: never expose internal state

Use case output:

```ts
type RegisterEnrollmentResult =
  | { kind: "created"; enrollmentId: string }
  | { kind: "already_registered"; enrollmentId: string }
  | { kind: "course_not_found" }
  | { kind: "unavailable" }
  | { kind: "full" };
```

contains no HTTP codes. An HTTP presenter can map it as follows:

| Application outcome | Illustrative API response | Allowed disclosure |
| --- | --- | --- |
| `created` | HTTP 201 + `enrollment_id` | The learner's own new enrollment ID |
| `already_registered` | HTTP 200 + `enrollment_id` | The learner's own existing enrollment ID |
| `course_not_found` | HTTP 404 + error code | Do not disclose internal/hidden courses |
| `unavailable` | HTTP 409 + error code | Generic rejection state |
| `full` | HTTP 409 + error code | Course full status, if permitted by product |
| Infrastructure exception | Generic HTTP 500/503 + correlation ID | Never return SQL text, stack traces, tokens, or connection strings |

Mapping to 200/201/404/409 is an **illustrative API contract**, not a mandatory rule of Clean Architecture. When supporting multiple protocols, a CLI adapter can print a message and a message consumer can ack/nack under its own policy, while the **use case result DTO remains unchanged**.

### 10.1. Protecting sensitive data on error paths too

Success responses are not the only place fields must be restricted; errors can also leak:

```json
{
  "error": "SQLSTATE 23505",
  "statement": "INSERT INTO enrollments ...",
  "connection_string": "postgres://...",
  "request_headers": {
    "authorization": "Bearer ..."
  }
}
```

Data like this **must never be returned to the client**. Adapters/presenters emit stable contract errors; logging systems may retain necessary technical diagnostics while stripping or protecting secrets and unnecessary identifiers.

Do not dump an entire raw request body or SDK response into logs just to debug one field. **Minimization also applies to logging, tracing, events, caches, and queue payloads**.

## 11. Read DTOs should be designed around viewer needs

A `GET /my-enrollments/{id}` feature needs to display:

- Enrollment ID.
- Course title.
- Status.
- Registration timestamp.

There is no need to load a full entity with a `cancel()` method or the entire learner table.

```ts
// src/application/queries/GetMyEnrollment.ts
export type GetMyEnrollmentQuery = Readonly<{
  viewerLearnerId: string;
  enrollmentId: string;
}>;

export type MyEnrollmentView = Readonly<{
  enrollmentId: string;
  courseTitle: string;
  status: "ACTIVE" | "CANCELLED";
  registeredAtIso: string;
}>;

export interface MyEnrollmentReader {
  findForLearner(
    query: GetMyEnrollmentQuery
  ): Promise<MyEnrollmentView | null>;
}

export class GetMyEnrollment {
  constructor(private readonly reader: MyEnrollmentReader) {}

  async execute(
    query: GetMyEnrollmentQuery
  ): Promise<MyEnrollmentView | null> {
    if (!query.viewerLearnerId.trim() ||
        !query.enrollmentId.trim()) {
      throw new Error("INVALID_QUERY");
    }
    return this.reader.findForLearner(query);
  }
}
```

The Read DTO holds only the **four fields** required by the example screen. No owner details, payment tokens, or other users' profiles.

**Never filter only on the frontend.** The read adapter must enforce a trusted authorization scope (for example `WHERE enrollment_id = ? AND learner_id = ?`) or an equivalent mechanism so users cannot read others' enrollments by guessing IDs.

### 11.1. Projections can bypass entities on read-only paths

For display-only queries, a read adapter can run a SQL projection and instantiate `MyEnrollmentView` directly. There is no need to construct a full `Enrollment` domain entity only to copy fields out into a DTO when no domain invariants or behaviors are involved.

This eliminates **unnecessary mapping** while staying faithful to Clean Architecture: the application owns the read port/DTO and the adapter implements the SQL details.

### 11.2. List queries: limiting volume is also limiting data

If a read API returns every enrollment of a learner along with complete course details, the payload can grow unnecessarily large. Design pagination, filters, and field selection according to actual needs.

Example:

```ts
export type ListMyEnrollmentsQuery = Readonly<{
  viewerLearnerId: string;
  status?: "ACTIVE" | "CANCELLED";
  limit: number;         // e.g. 1..50
  cursor?: string;
}>;

export type Page<T> = Readonly<{
  items: ReadonlyArray<T>;
  nextCursor: string | null;
}>;
```

Cursors require stable ordering and scope validation so one user cannot reuse another user's cursor. `limit` must be bounded in the application/adapter. For large datasets, selecting needed columns with proper indexes is far more efficient than copying full entities through multiple mappers.

## 12. Third-party adapters: preventing vendor DTO leaks

Suppose the platform calls an external course catalog service to check registration status. The vendor response contains many fields:

```json
{
  "course_ref": "clean-101",
  "display_label": "Clean Architecture",
  "registration_phase": "OPEN",
  "vendor_flags": ["featured", "beta"],
  "internal_pricing_rules": {},
  "provider_version": "v8"
}
```

The use case only needs a slice of semantics. Port:

```ts
// application/ports/CourseCatalog.ts
export type CourseRegistrationSummary = Readonly<{
  courseId: string;
  enrollmentOpen: boolean;
}>;

export interface CourseCatalog {
  getRegistrationSummary(
    courseId: string
  ): Promise<CourseRegistrationSummary | null>;
}
```

Adapter translating the concrete payload:

```ts
// adapters/vendor/VendorCourseCatalog.ts
import type {
  CourseCatalog,
  CourseRegistrationSummary
} from "../../application/ports/CourseCatalog";

type VendorCourse = {
  course_ref: string;
  registration_phase: "OPEN" | "CLOSED";
};

type VendorClient = {
  getCourse(courseId: string): Promise<VendorCourse | null>;
};

export class VendorCourseCatalog implements CourseCatalog {
  constructor(private readonly client: VendorClient) {}

  async getRegistrationSummary(
    courseId: string
  ): Promise<CourseRegistrationSummary | null> {
    const vendor = await this.client.getCourse(courseId);
    if (vendor === null) return null;

    if (vendor.course_ref !== courseId) {
      throw new Error("VENDOR_COURSE_ID_MISMATCH");
    }

    return {
      courseId: vendor.course_ref,
      enrollmentOpen: vendor.registration_phase === "OPEN"
    };
  }
}
```

Production responses require runtime validation. Timeouts, 429, or 503 are **vendor access failures**, and must not be disguised as `enrollmentOpen = false`. If the vendor introduces a new status enum value, the adapter must detect and handle/flag it rather than silently defaulting every unknown value to CLOSED.

An **Anti-Corruption Layer (ACL)** in DDD performs a similar role: translating vendor language/models into internal domain language. It can be a single adapter or a group of adapters/mappers; you do not need to split into microservices to gain its benefits.

### 12.1. Distributed boundaries do not guarantee local transactions

No mapping function turns an HTTP vendor call into a DB read locked within the same transaction. If course state comes from an external service while enrollment is stored in a local DB, consistency policies for when the vendor state changes must be designed explicitly: snapshots/versions, reservations, sagas, or delegating enforcement to the data owner.

**Minimal DTOs reduce coupling; they do not solve distributed consistency on their own.**

## 13. Source-code dependency direction: who can import whom?

An illustrative TypeScript layout:

```text
src/
├── domain/
│   ├── Enrollment.ts
│   ├── CourseId.ts
│   └── RegistrationPolicy.ts
├── application/
│   ├── RegisterEnrollment.ts
│   ├── ports.ts
│   └── queries/GetMyEnrollment.ts
├── adapters/
│   ├── http/registerRoute.ts
│   ├── postgres/RegistrationTransactionAdapter.ts
│   ├── postgres/registrationMapper.ts
│   └── vendor/VendorCourseCatalog.ts
└── bootstrap/main.ts
```

Proper dependency graph:

```mermaid
flowchart TB
    Domain["Domain: Enrollment, CourseId, RegistrationPolicy"]
    App["Application: commands, queries, input/output ports"]
    Http["Inbound HTTP adapter"]
    Pg["PostgreSQL adapter"]
    Vendor["Vendor SDK adapter"]
    Root["Composition root"]

    App -->|"import"| Domain
    Http -->|"import"| App
    Pg -->|"import"| App
    Pg -->|"import"| Domain
    Vendor -->|"import"| App
    Root -->|"wiring"| App
    Root -->|"wiring"| Http
    Root -->|"wiring"| Pg
    Root -->|"wiring"| Vendor
```

There are no edges `App → Pg`, `App → Http`, or `Domain → Vendor`. The use case can invoke an adapter at runtime through an injected object without **importing its implementation**.

### 13.1. The Composition Root holds technology knowledge

```ts
// bootstrap/main.ts — wiring pseudocode
const tx: RegistrationTransaction =
  new PostgresRegistrationTransaction(pgPool);

const registration: RegisterEnrollmentInputPort =
  new RegisterEnrollment(
    tx,
    new RegistrationPolicy(),
    new SystemClock(),
    new UuidEnrollmentIdGenerator()
  );

httpServer.post(
  "/courses/:courseId/enrollments",
  makeRegisterRoute(registration)
);
```

In this snippet, `pgPool`, `httpServer`, `PostgresRegistrationTransaction`, `SystemClock`, and the ID generator are concrete instances/implementations initialized during actual bootstrap. They are not dependencies the domain/use case needs to know about.

If you swap Express for Fastify or PostgreSQL for another implementation while keeping the port semantics intact, most edits remain confined to adapters and bootstrap. That is the **practical litmus test** for good boundary data.

## 14. Passing minimal data does not mean every DTO only has primitives

Clean Architecture often recommends that data crossing outer boundaries into the core be simple structures; however, “simple” should be understood as **free of outer-layer dependencies and technological behavior**.

Appropriate types depending on the boundary:

- **Primitive/readonly DTOs:** `string`, `number`, `boolean`, finite arrays/records with clear meaning.
- **Domain Value Objects:** `CourseId`, `Money` when needed by the application contract and free of technology dependencies.
- **Pure domain entities:** a repository port may return an entity when the use case needs to invoke its behavior.
- **Result unions:** clearly named business outcomes.
- **Read projections:** return just enough fields for display, avoiding full entity loads when unnecessary.

Unsuitable to pull across inner boundaries:

- HTTP `Request/Response`, GraphQL framework context, HTTP status codes.
- ORM tracked entities, `PrismaClient`, `EntityManager`, `DbConnection`.
- SDK responses with `headers`, `retryCount`, `rawRequest`, and vendor errors.
- Uncontracted file handles/streams, network sockets, or transaction contexts.
- `any`/`unknown` objects left undecoded at the receiver and pushed deep into the domain.

### 14.1. When streaming or large datasets are required

If a use case exports a report of millions of enrollments, passing a massive array through multiple mappers can exhaust memory. The port can provide a **neutral iterator/stream abstraction** or a paginated read projection; the adapter handles the specific DB/CSV connection.

Consider resource cleanup, cancellation, backpressure, and timeouts. Do not pass `pg.Cursor` or `Express.Response` directly into the domain just to avoid a copy. Optimizations must keep resource ownership and lifetimes explicit.

## 15. Semantic conversions: time, money, null, enums

A good mapper does more than rename fields. It preserves **units, meaning, and valid ranges**.

### 15.1. Time

| Boundary | Illustrative representation | Checks needed |
| --- | --- | --- |
| HTTP | ISO 8601 with timezone | Is timezone present? Invalid date? |
| Application/domain | Epoch milliseconds or `Instant` VO | Compare in the same unit, independent of server timezone |
| SQL | `timestamptz` | Does the driver return a `Date` or string? |
| Output | UTC ISO string | Stable public format |

Never compare `"2026-12-10"` against a timestamp in an implicit timezone and assume the comparison is sound. For rules like “register before start time,” defining the timestamp unit and boundary conditions is part of the domain.

### 15.2. Currency

| Boundary | Illustrative representation | Risk |
| --- | --- | --- |
| HTTP | `price_minor_units`, `currency` | Client forging price/discount |
| Domain | `Money(amountMinorUnits, currency)` | Unit mismatch or adding mismatched currencies |
| SQL | `BIGINT`, `currency_code` | Precision loss when casting > MAX_SAFE_INTEGER |
| Output | Amount and unit per API contract | Confusing VND, USD, cents |

For large amounts or fractional units, use `bigint` or a decimal library with an explicit serialization policy. Never pass ORM-specific `Decimal` objects across every layer solely for convenience.

### 15.3. Null, optional, and enums

- Distinguish **does not exist**, **unknown**, **pending**, and **not permitted to view**.
- `null` may carry explicit contract meaning; `undefined` may represent an omitted transport field. Do not merge all of them into a single missing value without consulting business semantics.
- Database/SDK enums can grow; adapters need a strategy for new values rather than type-casting into a union and bypassing validation.
- If an API uses `PATCH`, distinguishing “field omitted” from “field set to null to clear” is mandatory to avoid erroneous updates.

Example union type:

```ts
type CourseLookup =
  | { kind: "found"; courseId: string }
  | { kind: "not_found" }
  | { kind: "forbidden" };
```

This clarifies meaningful outcomes instead of returning an SDK object with `statusCode` and `data?: any` for the use case to guess.

## 16. Where to place mappers, and how many are enough?

A clean design:

```text
HTTP JSON
  → (validate/parse in HTTP adapter)
  → Application Command
  → (create VO / domain policy if needed)
  → Domain facts / Entity
  → (mapping in persistence adapter)
  → DB row
  → (mapping in persistence/read adapter)
  → Application Result or Read DTO
  → (presenter in HTTP adapter)
  → JSON response
```

**Not every arrow needs its own mapper class.** When only a clear line or two is needed, write it inline inside the controller or adapter.

Add a dedicated mapper when:

- The format is complex and reused across multiple operations with shared ownership.
- Careful conversion rules are required for money/dates/enums/nullability.
- Multiple public API versions or vendor schemas exist.
- Critical contract tests target the transformation itself.
- An adapter will evolve independently of application/domain and needs a clear seam.

Avoid dedicated mappers when:

- They merely copy objects with identical fields across three consecutive layers.
- There is no independent owner or reason to change.
- Mapping forces the domain to import SQL schemas for reuse.
- You create `RequestDTO → InputDTO → DomainDTO → BusinessDTO` doing nothing beyond renaming.

### 16.1. Evaluating by cost of change

Suppose the API renames `course_id` to `courseCode`. With good boundaries, only the inbound adapter and API contract tests change; the use case still receives `courseId`. If the SQL column `course_id` is renamed to `course_ref`, only the mapper/query adapter and integration tests need updates.

When a simple technical change forces edits to domain policy, that is a clear sign **outer details have breached the boundary**.

### 16.2. Do not let “minimal” erase business semantics

A port `CourseAvailability.isOpen(id): boolean` may look minimal yet be far too impoverished if the use case must distinguish:

- Course does not exist.
- Course is not published yet.
- Course is closed.
- Course starts in the future and is not open yet.
- Network error/timeout.

If those states lead to **different handling paths**, the port must carry sufficient semantics. Do not reduce field count by **collapsing distinct meanings**.

## 17. Versioning boundaries and change compatibility

### 17.1. Public APIs can evolve independently of use cases

Suppose API v1 accepts:

```json
{ "course_id": "clean-101" }
```

API v2 accepts:

```json
{ "courseCode": "clean-101", "source": "mobile" }
```

Both v1 and v2 adapters can map to:

```ts
type RegisterEnrollmentCommand = Readonly<{
  learnerId: string;
  courseId: string;
}>;
```

If `source` is solely for UI analytics, do not push it into the domain command by default. Record it at an appropriate observability boundary with privacy in mind. If `source` genuinely governs discount policy, validate that requirement and pass the trusted fact into the application.

### 17.2. Schema compatibility and legacy data

Adding an optional response field may be tolerated by clients but still belongs in the version contract; renaming or changing field semantics typically causes breaking changes. For events and queue payloads, producers and consumers often run different versions concurrently. Clarify:

- Which fields are required, and what are valid defaults?
- Can unknown enums/fields be tolerated?
- When changing DB schemas, can the mapper handle both formats during migration?
- Can old events be replayed into a new read model?
- Which owner/tenant owns the data, and is it permitted to cross the boundary?

**Stable contracts are the primary benefit** of not exposing raw ORM/vendor DTOs externally: outer-layer changes do not automatically force client or use-case updates.

## 18. Testing boundary data at multiple levels

### 18.1. Unit testing use cases with fake ports

```ts
// Assuming RegistrationPolicy, RegisterEnrollment, and port types
// are imported from the earlier examples.
const saved: Array<{
  enrollmentId: string;
  learnerId: string;
  courseId: string;
}> = [];

const fakeSession: RegistrationSession = {
  getRegistrationFacts: async () => ({
    existingActiveEnrollmentId: null,
    published: true,
    registrationOpen: true,
    startsAtEpochMs: 200,
    capacity: 2,
    activeCount: 1
  }),
  createActive: async (entry) => { saved.push(entry); }
};

const fakeTx: RegistrationTransaction = {
  withCourseBoundary: async (_courseId, work) => work(fakeSession)
};

const useCase = new RegisterEnrollment(
  fakeTx,
  new RegistrationPolicy(),
  { nowEpochMs: () => 100 },
  { generate: () => "enr-100" }
);

const result = await useCase.execute({
  learnerId: "learner-42",
  courseId: "clean-101"
});

console.assert(result.kind === "created");
console.assert(saved.length === 1);
console.assert(saved[0].learnerId === "learner-42");
```

This test requires no HTTP server or ORM because the use case accepts only **neutral DTOs and ports**. Add tests for closed course, full course, already registered, and commit failure. **Fakes do not prove atomicity under contention**; real DB integration tests are required for quota enforcement.

### 18.2. Testing that controllers reject forged input

Scenarios to verify:

| Scenario | Expectation |
| --- | --- |
| No authenticated principal | Return 401, do not call use case |
| Route `courseId` missing/wrong type | Return input error, do not call use case |
| Client sends someone else's `learner_id` | Ignored; command always uses principal |
| Client sends `status: ACTIVE` | Cannot select state via mass assignment |
| Use case returns `created` | Response contains only required IDs, no domain entity leak |
| Adapter throws SQL error | Never return SQL text, stack trace, or connection string |

To test this, write a fake `RegisterEnrollmentInputPort` that records the command and asserts exact **fields** passed; verify the response contains only allowlisted keys. When using a body instead of route params, ensure the parser handles unknown fields according to the API contract.

### 18.3. Persistence mapping contract tests

- Driver-returned timestamps in SQL rows must normalize to the exact expected unit.
- If `capacity` or `activeCount` is negative/non-integer → throw a data error, never treat the course as full.
- The adapter supplies only port-defined fields, never returning an ORM proxy or transaction handle.
- When two requests compete for the last seat, the DB preserves the invariant `activeCount ≤ capacity`.
- When commit fails, the port does not resolve as success.
- Lookups by ID always enforce owner/tenant scope.

### 18.4. Enforcing architecture via import rules

```text
domain/**          must not import application/**, adapters/**,
                   express, fastify, prisma, pg, vendor SDKs
application/**     imports domain/** and its own ports;
                   must not import adapters/**, HTTP/SQL/ORM frameworks
adapters/**        imports application ports and domain types as needed
bootstrap/**       imports concrete implementations for wiring
```

Use lint/import rules and dependency graphs in CI. TypeScript `import type` is still a **source-code dependency** even though erased from runtime JavaScript. Watch out for path aliases, barrel re-exports, and generated ORM types.

### 18.5. Verifying that sensitive data truly never leaks

A snapshot test of public JSON is insufficient if data can leak through other channels. Inspect:

- Both success and error HTTP responses.
- Structured logs/traces, request captures, and telemetry attributes.
- Event/message payloads and cache entries.
- CSV exports, analytics, and audit reports.
- Formatted SDK errors surfaced into messages.
- Debug endpoints and default-serialized objects.

Record only fields **matching the purpose and access permissions**; minimize holding secrets in memory/logs when unnecessary.

## 19. Common misconceptions and anti-patterns

| Assumption/Design | Why it is flawed or risky | Better alternative |
| --- | --- | --- |
| “Having a DTO class guarantees Clean Architecture.” | The DTO might import ORM/HTTP or carry excessive unused data. | Check ownership, fields, and dependency direction. |
| Use case accepts `Express.Request`. | Framework leaks into application. | Map into a neutral command/query DTO. |
| Use case returns `Prisma.EnrollmentGetPayload`. | DB schema, relations, and tracking state leak outward. | Return result/read DTO or pure domain entity per port. |
| Writing `req.body` directly into a DB row. | Mass assignment, identity spoofing, client-chosen state. | Allowlist fields, derive identity from principal, decide state via policy. |
| Returning entire DB rows because “the frontend will pick fields.” | Data leaks and schema coupling. | Projections/presenters returning only permitted fields. |
| Port uses `AxiosResponse<VendorDto>`. | Application becomes locked to the SDK and vendor schema. | Adapter maps into neutral business types. |
| Validating DTOs only with TypeScript interfaces. | TypeScript types disappear at runtime; JSON can still be malformed. | Runtime parsers/validators at outer boundaries. |
| Mapper turns vendor timeout errors into `false`. | Business logic confuses “closed” with “unknown/unavailable.” | Separate technical failures from business outcomes. |
| Creating 5 mappers copying identical fields needlessly. | Higher cost of field changes, harder to read. | Keep small mappings inline in adapters; split only with clear justification. |
| Reading `SELECT *` then mapping away 90% of fields. | DB/I/O still fetches unnecessary data. | Query projections selecting only needed columns. |
| Using an eventual read model to enforce write quotas. | Data can be stale and race. | Write-side consistency boundary against the authoritative source. |
| Passing an ORM transaction handle into a domain service. | Inner layers depend on infrastructure. | Application-owned UoW/session abstraction. |
| “Simple” data needs no authorization. | Even a two-field DTO can expose private data. | Scope permissions by resource, tenant, and principal. |
| Every DTO must have its own interface and mapper. | Overengineering without adding real responsibility. | Minimize based on genuine independent reasons to change. |

## 20. Practice exercises

### Exercise 1 — Shrinking the command

An HTTP endpoint request has 18 fields: `headers`, `cookies`, `remoteIp`, `userAgent`, `requestId`, `learnerId`, `courseId`, `status`, `discount`, `createdAt`, and other metadata. Design a minimal command for the course registration use case. Specify which fields come from the principal, which from input, and which are determined by domain/adapters.

### Exercise 2 — Fixing inverted dependencies

A `RegisterEnrollment` use case currently imports `PrismaClient` and returns `Promise<Prisma.Enrollment>`. Propose an input port, output port, result union, and mapper. Sketch the import graph before and after the fix.

### Exercise 3 — Preventing leaks on a read API

The `enrollments` table has `learner_email`, `payment_token`, `internal_notes`, `course_title`, `status`, and `registered_at`. The learner's screen needs only course title, status, and registration date. Write a read DTO and SQL projection returning only the required data; specify the `WHERE` condition for the authenticated user.

### Exercise 4 — Separating transport vs. business validation

One client sends `course_id: 42` instead of a string; another sends a well-formatted course ID for a closed course. In each case, which layer should reject it? Which outcome is an input error and which is a business rejection? Why should the domain not return HTTP 400/409 codes?

### Exercise 5 — Testing timestamp mapping

The SQL driver returns `starts_at` as a `Date`, JSON responses use an ISO UTC string, and the use case uses epoch milliseconds. Describe the mapper/validator across all three boundaries, write a test with a timezone-offset timestamp, and explain the bug if seconds are used instead of milliseconds.

### Exercise 6 — Minimal without losing semantics

Port `isCourseOpen(id): boolean` currently returns `false` for closed courses, nonexistent courses, and vendor timeouts. Redesign the result or error contract so the use case handles each properly without importing HTTP/SDK responses.

### Exercise 7 — Designing for a renamed API v2 field

V1 accepts `course_id`, v2 accepts `courseCode`. Identify which files/contracts need to change, which stay untouched, and when both adapters should coexist. If v2 adds `source`, list the questions to ask before adding that field to the domain command.

### Exercise 8 — Atomicity does not live inside the DTO

Two learners submit valid commands for the last remaining seat. Even though the command contains only `learnerId` and `courseId`, what else is needed in the output port and adapter to avoid exceeding capacity? Propose an integration test against a real DB.

### Self-check questions

1. **Is a DTO synonymous with a domain entity?** No; a DTO transfers data, while an entity has identity/lifecycle/invariants.
2. **Must every layer have its own DTO class?** No; split when protecting an independent contract or semantics.
3. **Should a use case accept an HTTP Request directly?** Avoid it; that couples the core to an outer framework.
4. **Can Domain Value Objects cross an application port?** Yes, when they belong to inner layers and fit the contract.
5. **What are the risks of returning a raw ORM model through an API?** Field leaks, schema coupling, lazy-loading/serialization issues, and security bugs.
6. **Is casting input to a TypeScript type sufficient to validate JSON?** No; runtime parsing/validation is required.
7. **Which field determines enrollment ownership?** The value from the authenticated principal, not a client-editable body field.
8. **Is a port returning a boolean always “minimal and good”?** No, if it strips away necessary result or error semantics.
9. **Does mapping to plain DTOs automatically guarantee concurrency safety?** No; it requires consistency contracts and DB integration tests.
10. **If the SQL schema changes, must the use case always change?** No, provided ports/adapters absorb the difference and business meaning stays intact.

## 21. Review checklist for boundary data

- **Clear use case goal?** Command/query passes only the facts needed to decide.
- **Trusted data sources?** Identity, tenant, pricing, and privileges are never freely chosen by the client.
- **Neutral inner types?** No `HttpRequest`, `PrismaClient`, DB rows, SDK responses, or vendor-specific exceptions.
- **Semantically complete contracts?** Network errors are not disguised as “course closed,” and distinct states are not collapsed.
- **Transport vs. business validation separated?** JSON shape at adapters; invariants/policies in domain/use cases.
- **Allowlisted outputs?** Never return full ORM entities or raw third-party payloads.
- **Authorization enforced?** Queries filter by owner/tenant; responses/logs/events do not disclose excessive data.
- **Mapping on the right side?** JSON/HTTP in controllers/presenters; DB rows/SDKs in outbound adapters.
- **Unit-safe conversions?** Timestamps, currency, enums, and null/optional states have explicit contracts.
- **Transactions enforced?** Ports carry adequate semantics and adapters guard against concurrency; small DTOs do not replace atomicity.
- **No overengineering?** Every added mapper/DTO exists for an independent reason.
- **Comprehensive tests?** Unit tests for use cases, contract mappings, API security/privacy, concurrency integration, and dependency import rules.
- **Are technology changes isolated from the core?** Try swapping transport/ORM/schema mentally to see what must change.

**Conclusion:** Data crossing boundaries in Clean Architecture should form a **just-sufficient contract with business meaning and zero dependence on outer technology**. The controller turns untrusted requests into commands; the use case takes required inputs and coordinates domain policies; output ports describe data/transactional capabilities; adapters translate SQL/SDK details; presenters publish only the results intended for the consumer. Doing so lowers coupling, curtails data leaks, and upholds the **Dependency Rule** without duplicating DTOs or mapper classes unnecessarily.
