# Representing Commands and Queries; Applying CQRS When Benefits Are Clear

## 1. Goal: Separating State-Changing Intent from Data-Reading Needs

In a learning platform, learners can **enroll in a course**, **cancel an enrollment**, **view an enrollment's status**, and **list courses they are enrolled in**. All of these operations may be exposed through an HTTP API, yet they do not share the same purpose:

- A **command** expresses intent asking the system to perform a business state change: enroll, cancel, update status. It can succeed, be rejected by business rules, or fail due to infrastructure.
- A **query** requests information and must not intentionally mutate the business state it inspects: view an enrollment, search active courses, check progress.

Separating these two operation types clarifies **use case** design, input/output boundaries, ports, and tests. However, moving from distinguishing commands and queries to adopting **CQRS (Command Query Responsibility Segregation)** is a further architectural step that needs concrete justification.

This lesson belongs to the **Use Cases** chapter of the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE` module. The module focuses on applying Clean Architecture to separate business policies from UI, databases, and frameworks under the **Dependency Rule**; learners design entities, use cases, boundaries, adapters, composition roots, and dependency tests so systems become safer and easier to change.

After this lesson, you will be able to:

1. Express commands and queries with business-meaningful data contracts.
2. Distinguish the operation-level **CQS** principle from the model-level **CQRS** architectural pattern.
3. Design invariant-enforcing command handlers and purpose-built query handlers returning read DTOs.
4. Start with a simple shared model and evolve toward logical CQRS or a separate read store only when warranted.
5. Reason about consistency, idempotency, authorization, outbox, latency, and operational costs.
6. Test both use case behavior and dependency boundaries as well as real transactions.

> **Design rule of thumb:** Distinguishing commands and queries is a helpful way to clarify responsibilities right from the start. **Separate databases, event buses, and microservices are not mandatory prerequisites for CQRS**—nor should they be the default starting point.

## 2. Clarifying Terminology: CQS, CQRS, and Clean Architecture

### 2.1. CQS: Distinguishing Mutating Behavior from Observing Behavior

**Command–Query Separation (CQS)** is an operation-level design principle: an operation should have the primary purpose of either **changing state** or **returning information**, avoiding mixing both in ways that surprise callers.

Example:

```ts
interface CourseEnrollment {
  // Command: changes state.
  cancel(): void;

  // Query: only observes state.
  getStatus(): "ACTIVE" | "CANCELLED";
}
```

Conversely, a method named `getEnrollmentStatus()` that silently creates an enrollment, extends a deadline, or increments participation count is suspicious behavior: the caller believes they are **only reading**.

Strict CQS is sometimes interpreted as commands returning `void` and queries having zero side effects. In real applications, however, a command handler commonly returns **an identifier, acceptance status, or business outcome** so the caller knows what happened. That **does not invalidate** the value of separating command and query intent. What matters is not turning commands into arbitrary queries and never letting queries secretly alter business policy state.

Recording observability logs or metrics on a query is a common technical side effect; it differs from a query intentionally mutating an entity. If there is a **legal/compliance access audit** requirement, define explicit audit responsibilities and guarantees rather than abusing a GET request to hide business mutations.

### 2.2. CQRS: Separating Write-Model and Read-Model Responsibilities

**Command Query Responsibility Segregation (CQRS)** is an architectural pattern that separates how **writes/state changes** and **reads/presentations** are handled. The two sides may:

- Use **different handlers and DTOs while sharing the same database**.
- Use a **rich, invariant-enforcing domain write model** alongside a query-optimized **read projection**, still on the same database.
- Use **separate write and read stores** synchronized via events, typically with latency.

Not every system with `CreateCourse()` and `GetCourse()` is a complex CQRS deployment. The meaningful essence of CQRS is allowing **the two sides to have distinct models and optimization strategies** rather than forcing a single model to serve every operation.

### 2.3. How CQRS Differs from Related Concepts

| Concept | What It Solves | Does Not Require by Default |
| --- | --- | --- |
| **CQS** | Clarifies observing vs. mutating operations | Separate database or service |
| **CQRS** | Separates read and write responsibilities/models | Event sourcing, message brokers, microservices |
| **Event sourcing** | Persists event streams as source of truth to rebuild state | Every CQRS app to adopt it |
| **Outbox pattern** | Reliably emits events in the same transaction as data writes | Every query to be asynchronous |
| **Event-driven architecture** | Components react to events | Read models to live in a different DB |
| **Clean Architecture** | Controls source dependency direction and protects policy | Splitting command/query into two deployables |

**CQRS and Event Sourcing work well together, yet remain independent.** A CQRS system can store current state in ordinary SQL tables. Conversely, an event-sourced system can serve certain queries with integrated read models without necessarily splitting into separate physical services.

### 2.4. Command/Query Is About Intent, Not Just HTTP Verbs

`POST /enrollments` typically triggers a command; `GET /my-enrollments` typically triggers a query. Yet classification does **not rely solely** on `POST` vs. `GET`:

- GraphQL separates query and mutation, yet each mutation still must be designed around business intent.
- A message consumer can process a `RegisterLearner` command without touching HTTP.
- An HTTP POST might simply execute a complex search due to large filter payloads; semantically it is still a **query**.
- A GET must never quietly trigger `MarkCourseCompleted` just because a user opened a page.

In HTTP design, GET must stay **safe** in protocol terms: it must not intentionally mutate state for which the user is accountable. Marking "viewed," recording completion, or incrementing download counts with business significance deserve explicit commands rather than being hidden inside queries.

## 3. Running Example: Enrolling in and Viewing Course Status

A platform provides these goals:

| Use Case Code | Actor's Goal | Operation Type |
| --- | --- | --- |
| **UC-01 RegisterForCourse** | Learner requests enrollment in an open course with available seats | **Command** |
| **UC-02 CancelEnrollment** | Learner cancels an active enrollment before start time | **Command** |
| **UC-03 GetMyEnrollment** | Learner views one of their own enrollments | **Query** |
| **UC-04 ListMyEnrollments** | Learner lists their enrollments with status filtering | **Query** |

Assumed rules **for this lesson** (not universal across all platforms):

1. A course has `published`, `registrationOpen`, `startsAt`, and `capacity`.
2. A learner can enroll only when the course is published, open, and `now < startsAt`.
3. Count of `ACTIVE` enrollments for a course must not exceed `capacity`.
4. If the learner already has an `ACTIVE` enrollment for the same course, the outcome is `already_registered` without creating a second record.
5. A learner can cancel their enrollment while it is `ACTIVE` and before `startsAt`.
6. Queries only expose data the authenticated principal is authorized to view.
7. Enrolling and cancelling must protect invariants under concurrent requests.

Payments, promotions, email notifications, and waitlists are omitted here. Those workflows can introduce separate commands/use cases and ports **when explicitly required**.

### 3.1. Two Perspectives on the Same Enrollment

**Write perspective (write model):** the domain needs identity, status, and state-transition rules; the use case must ensure capacity is never exceeded.

**Read perspective (read model):** the UI wants to display enrollment ID, course title, status, registration timestamp, and perhaps pagination cursors. It does not need an entity with `cancel()`, a connection handle, or ORM metadata just to render a list.

```mermaid
flowchart LR
    Actor["Learner"]
    Register["RegisterForCourse Command"]
    Cancel["CancelEnrollment Command"]
    Writer["Write side: domain + transaction port"]
    ReadOne["GetMyEnrollment Query"]
    ReadMany["ListMyEnrollments Query"]
    Reader["Read side: projection/DTO"]
    Db[("Shared Database")]

    Actor --> Register --> Writer
    Actor --> Cancel --> Writer
    Writer --> Db
    Actor --> ReadOne --> Reader
    Actor --> ReadMany --> Reader
    Reader --> Db
```

The diagram illustrates **two usage flows** running inside the same application and sharing one database. Arrows represent runtime interaction flows, **not source-code imports**.

## 4. Naming and Representing Commands

A command should express **business intent** with sufficient authenticated context, rather than requesting a generic CRUD update.

Good examples:

- `RegisterForCourse`, `CancelEnrollment`, `ApproveCoursePublication`.
- `ChangeLearnerEmail` when changing email has invariants, address verification, and auditing.

Examples that obscure policy:

- `SaveRecord`, `PatchEntity`, `UpdateTable`.
- `ExecuteSQL` or `SetStatus("ACTIVE")` open to arbitrary callers.

### 4.1. Command Contract in Application

```ts
// src/application/commands/RegisterForCourse.ts
export type RegisterForCourseCommand = Readonly<{
  learnerId: string;   // From authenticated principal
  courseId: string;    // From validated input parameter
}>;

export type RegisterForCourseResult =
  | Readonly<{ kind: "created"; enrollmentId: string }>
  | Readonly<{ kind: "already_registered"; enrollmentId: string }>
  | Readonly<{ kind: "course_not_found" }>
  | Readonly<{ kind: "course_unavailable" }>
  | Readonly<{ kind: "course_full" }>;

export interface RegisterForCourseInputPort {
  execute(command: RegisterForCourseCommand):
    Promise<RegisterForCourseResult>;
}
```

The contract contains no `HttpRequest`, `PrismaClient`, `Express.Response`, or SQL statements. The command result is a **business-meaningful outcome**, not an entire screen's display data.

If a timeout, DB disconnect, or commit failure occurs, the use case must not pretend to return `course_full`. Technical failures need a **separate error contract** (standardized exception or error result) so the inbound adapter can choose an appropriate response.

### 4.2. Why Can a Command Return enrollmentId?

In real systems, the client needs the identifier of the created resource to navigate and issue follow-up queries. Returning `enrollmentId` or `kind` is feedback from the write operation; it does not turn the command into an arbitrary search query.

When a command is queued asynchronously, it may return `accepted` with a `commandId` or receipt ID; **accepted** differs from **committed**. The API must distinguish these two states rather than returning `created` immediately upon enqueuing.

### 4.3. Valid Command Input Does Not Mean Every Client Property Is Trusted

Distinguish between:

```json
{
  "course_id": "clean-101"
}
```

and the command:

```ts
const command: RegisterForCourseCommand = {
  learnerId: principal.subject,
  courseId: parsedBody.course_id
};
```

`principal.subject` is extracted by the inbound adapter from an **authenticated** session/token; never accept an arbitrary `learnerId` claimed by the client to enroll on someone else's behalf.

Application still enforces authorization appropriate to the use case. Just because the controller parsed the JSON body does not mean every business value is valid; domain and use case enforce rules such as course state, capacity, and duplicate checks.

## 5. Naming and Representing Queries

A query should state **what information is requested** and **whose visibility scope applies**, without forcing callers to know table schemas.

Examples:

- `GetMyEnrollment` by ID, with owner check.
- `ListMyEnrollments` by status with pagination.
- `SearchPublishedCourses` with search criteria.

Never have queries named `GetAndActivateEnrollment` or `FindAndIncrementSeats`, because they mix observation with mutation.

### 5.1. Query Contract and Minimal Read DTO

```ts
// src/application/queries/GetMyEnrollment.ts
export type GetMyEnrollmentQuery = Readonly<{
  viewerLearnerId: string;  // From authenticated principal
  enrollmentId: string;
}>;

// Display DTO, not an ORM entity or domain aggregate.
export type MyEnrollmentView = Readonly<{
  enrollmentId: string;
  courseId: string;
  courseTitle: string;
  status: "ACTIVE" | "CANCELLED";
  registeredAtIso: string;
}>;

export interface EnrollmentReadStore {
  findForLearner(
    enrollmentId: string,
    viewerLearnerId: string
  ): Promise<MyEnrollmentView | null>;
}

export interface GetMyEnrollmentInputPort {
  execute(query: GetMyEnrollmentQuery):
    Promise<MyEnrollmentView | null>;
}

export class GetMyEnrollment implements GetMyEnrollmentInputPort {
  constructor(private readonly reader: EnrollmentReadStore) {}

  async execute(
    query: GetMyEnrollmentQuery
  ): Promise<MyEnrollmentView | null> {
    if (!query.viewerLearnerId.trim() || !query.enrollmentId.trim()) {
      throw new Error("INVALID_QUERY");
    }

    return this.reader.findForLearner(
      query.enrollmentId,
      query.viewerLearnerId
    );
  }
}
```

Key point: `viewerLearnerId` represents an **authenticated** identity. The query read store must filter by both `enrollmentId` and `viewerLearnerId` (or an equivalent authorization policy) so another learner's data is never returned. Here we choose to return `null` for both nonexistent records and unauthorized records; this helps prevent resource existence enumeration. The system must define and apply this policy consistently.

Read DTOs do not have to pass through domain entities if they are simply display projections. Domain policies remain protected on the **write side**; the read side must never use this shortcut to secretly mutate state.

### 5.2. Filtered and Paginated List Queries

```ts
// src/application/queries/ListMyEnrollments.ts
import type { MyEnrollmentView } from "./GetMyEnrollment";

export type EnrollmentFilter = "ALL" | "ACTIVE" | "CANCELLED";

export type ListMyEnrollmentsQuery = Readonly<{
  viewerLearnerId: string;
  status: EnrollmentFilter;
  pageSize: number;            // e.g., bounded 1..50
  afterId?: string;            // validated cursor
}>;

export type EnrollmentPage = Readonly<{
  items: ReadonlyArray<MyEnrollmentView>;
  nextCursor: string | null;
}>;

export interface EnrollmentListReader {
  listForLearner(query: ListMyEnrollmentsQuery):
    Promise<EnrollmentPage>;
}

export class ListMyEnrollments {
  constructor(private readonly reader: EnrollmentListReader) {}

  async execute(query: ListMyEnrollmentsQuery): Promise<EnrollmentPage> {
    if (!query.viewerLearnerId.trim() ||
        !Number.isSafeInteger(query.pageSize) ||
        query.pageSize < 1 || query.pageSize > 50 ||
        !["ALL", "ACTIVE", "CANCELLED"].includes(query.status)) {
      throw new Error("INVALID_QUERY");
    }
    return this.reader.listForLearner(query);
  }
}
```

**Pagination is more than passing an offset integer.** When items can be inserted or deleted while the user pages through results, a cursor with a stable sort order is often more suitable. A cursor containing only an ID is shown here; production requires an explicit sort key (e.g., `registeredAt DESC, enrollmentId DESC`), cursor encoding/validation, scope enforcement, and rules for handling changes between pages.

Queries should always enforce a **page size cap** to avoid accidentally loading millions of rows, and filter by access permissions before returning data.

## 6. Minimal Model: Separating Use Cases Without Separating Databases

When an application is small, having separate commands and queries **does not require** adding two storage engines, two services, or a message broker.

A codebase structure might start like this:

```text
src/
├── domain/
│   └── EnrollmentPolicy.ts
├── application/
│   ├── commands/
│   │   └── RegisterForCourse.ts
│   ├── queries/
│   │   ├── GetMyEnrollment.ts
│   │   └── ListMyEnrollments.ts
│   └── ports/
│       └── RegistrationUnitOfWork.ts
├── adapters/
│   ├── http/
│   │   └── enrollmentsRoutes.ts
│   └── postgres/
│       ├── PostgresRegistrationUnitOfWork.ts
│       └── PostgresEnrollmentReader.ts
└── bootstrap/
    └── main.ts
```

Looking at the **Dependency Rule**:

```mermaid
flowchart TB
    Domain["Domain: EnrollmentPolicy"]
    Write["Application: RegisterForCourse + write port"]
    Read["Application: GetMyEnrollment/ListMyEnrollments + read ports"]
    Inbound["HTTP adapters"]
    DbWrite["Postgres write adapter"]
    DbRead["Postgres read adapter"]
    Root["Composition root"]

    Write --> Domain
    Inbound --> Write
    Inbound --> Read
    DbWrite --> Write
    DbWrite --> Domain
    DbRead --> Read
    Root --> Inbound
    Root --> Write
    Root --> Read
    Root --> DbWrite
    Root --> DbRead
```

Arrows indicate **source-code dependencies**. Read and write adapters can share the same connection pool and database. The read side does not need to import entities if queries only use neutral projections; the write adapter may use domain models for mapping and persistence.

**Two separate packages/domains are not mandatory** just because you have two handlers. Separation at the responsibility level is plenty for an early stage.

## 7. Write Side: Using Policy, Transactions, and Ports

### 7.1. Domain Policy Evaluating Business Conditions

```ts
// src/domain/EnrollmentPolicy.ts
export type RegistrationFacts = Readonly<{
  existingActiveId: string | null;
  coursePublished: boolean;
  registrationOpen: boolean;
  nowMs: number;
  courseStartsAtMs: number;
  capacity: number;
  activeCount: number;
}>;

export type RegistrationDecision =
  | Readonly<{ kind: "already_registered"; enrollmentId: string }>
  | Readonly<{ kind: "course_unavailable" }>
  | Readonly<{ kind: "course_full" }>
  | Readonly<{ kind: "allowed" }>;

export class EnrollmentPolicy {
  decide(facts: RegistrationFacts): RegistrationDecision {
    // If already enrolled, retries do not consume another seat.
    if (facts.existingActiveId) {
      return {
        kind: "already_registered",
        enrollmentId: facts.existingActiveId
      };
    }

    if (!Number.isSafeInteger(facts.nowMs) ||
        !Number.isSafeInteger(facts.courseStartsAtMs) ||
        !Number.isSafeInteger(facts.capacity) ||
        !Number.isSafeInteger(facts.activeCount) ||
        facts.capacity < 0 ||
        facts.activeCount < 0 ||
        facts.activeCount > facts.capacity) {
      // Invalid data is an error, not a business rejection.
      throw new Error("INVALID_REGISTRATION_FACTS");
    }

    if (!facts.coursePublished || !facts.registrationOpen ||
        facts.nowMs >= facts.courseStartsAtMs) {
      return { kind: "course_unavailable" };
    }

    if (facts.activeCount >= facts.capacity) {
      return { kind: "course_full" };
    }

    return { kind: "allowed" };
  }
}
```

The policy computes its decision purely from facts, **without querying PostgreSQL**. In production, clock/snapshot facts must still be validated even when an active enrollment exists; here the retry branch runs before capacity checks because desired business behavior does not reject repeated requests. If DB data is corrupted, adapters and observability must detect it rather than treating the policy as the sole validator.

### 7.2. Output Port for the Consistent Transaction Scope

For a course with `capacity = 1`, two learners submitting commands concurrently would both observe `activeCount = 0` on unprotected reads and both INSERT. Therefore, checking seat availability and inserting the enrollment must sit within **one consistency boundary**.

```ts
// src/application/ports/RegistrationUnitOfWork.ts
import type { RegistrationFacts } from "../../domain/EnrollmentPolicy";

export interface RegistrationSession {
  loadFacts(
    learnerId: string,
    courseId: string,
    nowMs: number
  ): Promise<RegistrationFacts | null>;

  createActiveEnrollment(input: {
    enrollmentId: string;
    learnerId: string;
    courseId: string;
    registeredAtMs: number;
  }): Promise<void>;
}

export interface RegistrationUnitOfWork {
  withCourseLock<T>(
    courseId: string,
    operation: (session: RegistrationSession) => Promise<T>
  ): Promise<T>;
}

export interface Clock {
  nowMs(): number;
}

export interface EnrollmentIdSource {
  next(): string;
}
```

The `withCourseLock` contract requires the adapter to:

- Lock or serialize accurately on the **course scope** inside a transaction before reading enrollment counts.
- Hold consistency until commit; if commit fails, reject the Promise rather than returning success.
- Ensure any other write paths touching `capacity`, `registrationOpen`, and enrollments obey the same discipline.
- Enforce a unique constraint or equivalent to prevent duplicate `ACTIVE` `(learnerId, courseId)` pairs; if cancellation followed by re-enrollment is allowed, design identity and uniqueness rules accordingly.

This is a **semantic contract**. A PostgreSQL adapter can use transactions with locking or conditional updates, but **must never** run an unprotected `SELECT` outside a transaction and claim safety.

If you later add a **per-learner enrollment cap across courses**, locking only the course is insufficient; expand synchronization scope (e.g., locking course + learner in a consistent order, or an approach enforcing that rule atomically).

### 7.3. Command Handler Coordinating Domain and Ports

```ts
// src/application/commands/RegisterForCourse.ts
import { EnrollmentPolicy } from "../../domain/EnrollmentPolicy";
import type {
  Clock, EnrollmentIdSource, RegistrationUnitOfWork
} from "../ports/RegistrationUnitOfWork";

export type RegisterForCourseCommand = Readonly<{
  learnerId: string;
  courseId: string;
}>;

export type RegisterForCourseResult =
  | { kind: "created"; enrollmentId: string }
  | { kind: "already_registered"; enrollmentId: string }
  | { kind: "course_not_found" }
  | { kind: "course_unavailable" }
  | { kind: "course_full" };

export class RegisterForCourse {
  constructor(
    private readonly uow: RegistrationUnitOfWork,
    private readonly policy: EnrollmentPolicy,
    private readonly clock: Clock,
    private readonly ids: EnrollmentIdSource
  ) {}

  async execute(
    cmd: RegisterForCourseCommand
  ): Promise<RegisterForCourseResult> {
    if (!cmd.learnerId.trim() || !cmd.courseId.trim()) {
      throw new Error("INVALID_REGISTER_COMMAND");
    }

    return this.uow.withCourseLock(
      cmd.courseId,
      async (tx): Promise<RegisterForCourseResult> => {
        const nowMs = this.clock.nowMs();
        const facts = await tx.loadFacts(
          cmd.learnerId, cmd.courseId, nowMs
        );

        if (facts === null) return { kind: "course_not_found" };

        const decision = this.policy.decide(facts);

        switch (decision.kind) {
          case "already_registered":
            return decision;
          case "course_unavailable":
            return decision;
          case "course_full":
            return decision;
          case "allowed": {
            const enrollmentId = this.ids.next();
            await tx.createActiveEnrollment({
              enrollmentId,
              learnerId: cmd.learnerId,
              courseId: cmd.courseId,
              registeredAtMs: nowMs
            });
            return { kind: "created", enrollmentId };
          }
        }
      }
    );
  }
}
```

This code intentionally **imports no** PostgreSQL client, HTTP framework, or concrete adapter. It only knows the domain policy and ports **owned by application**.

Notice how `switch` over a discriminated union keeps outcome coverage explicit; when adding a new rule, update the result union, presenter, and tests accordingly.

**Commit semantics:** `withCourseLock()` must return only after commit succeeds. If the transaction fails during commit, the adapter must reject. If the network drops after commit before the client receives the response, the transaction may already have committed; that requires idempotency/reconciliation and cannot be inferred from a client timeout alone.

### 7.4. When Does a Command Need an Idempotency Key?

`already_registered` handles repeated requests while an `ACTIVE` enrollment exists. Yet it does not cover every retry case:

- A cancel command succeeded and the client sends it again.
- A price-adjustment command could apply multiple times.
- Cancelling and re-enrolling causes an old retried request to execute at the wrong moment.
- A network timeout leaves the client unsure whether the transaction committed.

When repeating a command could produce a **different effect from the first run**, you need an explicit idempotency mechanism: an `idempotencyKey` scoped to actor/operation, recorded outcome or command receipt, unique constraints, and retention/TTL rules. **Keys must never replace authorization and invariant checks.**

## 8. Read Side: Building Projections Instead of Loading Full Aggregates

### 8.1. Queries Optimized for Display Needs

Suppose a query needs to return:

```json
{
  "enrollment_id": "enr-100",
  "course_id": "clean-101",
  "course_title": "Clean Architecture Fundamentals",
  "status": "ACTIVE",
  "registered_at": "2026-12-10T09:30:00.000Z"
}
```

There is no reason to force a read handler to load the full `Course` aggregate with all rules, instantiate an `Enrollment` entity, and map through multiple layers just to display a few fields.

The read adapter can SELECT the needed columns, JOIN the catalog table, and map into a neutral `MyEnrollmentView`. That is a **purpose-built read model**, even when sharing the same database with the write side.

### 8.2. Query Adapter Returning Only Data Within Viewer Scope

```ts
// src/adapters/postgres/PostgresEnrollmentReader.ts
import type {
  EnrollmentReadStore, MyEnrollmentView
} from "../../application/queries/GetMyEnrollment";

type QueryClient = {
  query(
    sql: string,
    values: ReadonlyArray<string>
  ): Promise<{ rows: Array<{
    enrollment_id: string;
    course_id: string;
    course_title: string;
    status: "ACTIVE" | "CANCELLED";
    registered_at_iso: string;
  }> }>;
};

export class PostgresEnrollmentReader implements EnrollmentReadStore {
  constructor(private readonly db: QueryClient) {}

  async findForLearner(
    enrollmentId: string,
    viewerLearnerId: string
  ): Promise<MyEnrollmentView | null> {
    const result = await this.db.query(
      "SELECT e.id AS enrollment_id, e.course_id, " +
      "c.title AS course_title, e.status, " +
      "e.registered_at_iso " +
      "FROM enrollments e JOIN courses c ON c.id = e.course_id " +
      "WHERE e.id = $1 AND e.learner_id = $2",
      [enrollmentId, viewerLearnerId]
    );

    const row = result.rows[0];
    if (!row) return null;

    return {
      enrollmentId: row.enrollment_id,
      courseId: row.course_id,
      courseTitle: row.course_title,
      status: row.status,
      registeredAtIso: row.registered_at_iso
    };
  }
}
```

`QueryClient` and `registered_at_iso` are **illustrative adapter abstractions/assumptions**; real PostgreSQL usually stores `timestamp with time zone`, and drivers may return `Date` objects or strings depending on configuration. The adapter must normalize UTC ISO formatting, validate enums/DTOs, and handle DB errors. Do not copy this snippet verbatim into production schemas without confirming real column types.

The SQL enforces `e.learner_id = $2` right at the source. Hiding a "view someone else's enrollment" button on the frontend **does not replace** backend authorization.

The read model can include display data like `courseTitle` that the write entity does not need to carry; that is a practical benefit of logical CQRS.

### 8.3. Queries Must Not Assume Immediate Freshness Across All Topologies

With the **same database** querying the primary after transaction commit, you can get read-after-write consistency as supported by the DB. If queries read from a replica or an asynchronous projection, results may lag.

Thus consistency is determined by **how the read store is implemented**, not by naming a class `QueryHandler`. Even when CQRS is only a class-level separation, document whether reads hit the primary or a replica.

## 9. HTTP Adapters and the Composition Root Connecting Both Sides

### 9.1. Command Controllers and Query Controllers Have Distinct Responsibilities

**For commands**:

```ts
// adapters/http/registerRoute.ts — illustrative
function registerRoute(handler: RegisterForCourseInputPort) {
  return async (req: HttpRequest, res: HttpResponse) => {
    try {
      const courseId = parseCourseId(req.params.courseId);
      const learnerId = authenticatedPrincipal(req).subject;

      const outcome = await handler.execute({ learnerId, courseId });

      switch (outcome.kind) {
        case "created":
          return res.status(201).json({
            enrollment_id: outcome.enrollmentId
          });
        case "already_registered":
          return res.status(200).json({
            enrollment_id: outcome.enrollmentId,
            outcome: outcome.kind
          });
        case "course_not_found":
          return res.status(404).json({ error: outcome.kind });
        case "course_unavailable":
        case "course_full":
          return res.status(409).json({ error: outcome.kind });
      }
    } catch (error) {
      const view = mapUnexpectedOrValidationError(error);
      return res.status(view.status).json(view.body);
    }
  };
}
```

In this snippet, `HttpRequest`, `HttpResponse`, `parseCourseId`, `authenticatedPrincipal`, and error mapping helpers are **HTTP adapter components**, abbreviated to highlight responsibilities. Concrete HTTP code imports the input port from application; the command handler imports none of these.

Status codes 201/200/404/409 are **illustrative API conventions**. If policy dictates hiding unpublished courses, the presenter can map `course_unavailable` differently; that is an API contract and security decision to align on.

**For queries**:

```ts
// adapters/http/getEnrollmentRoute.ts — illustrative
function getEnrollmentRoute(handler: GetMyEnrollmentInputPort) {
  return async (req: HttpRequest, res: HttpResponse) => {
    const viewerLearnerId = authenticatedPrincipal(req).subject;
    const enrollmentId = parseEnrollmentId(req.params.id);

    const view = await handler.execute({
      viewerLearnerId,
      enrollmentId
    });

    if (!view) return res.status(404).json({ error: "NOT_FOUND" });

    return res.status(200).json({
      enrollment_id: view.enrollmentId,
      course_id: view.courseId,
      course_title: view.courseTitle,
      status: view.status,
      registered_at: view.registeredAtIso
    });
  };
}
```

A production app needs shared error middleware/handlers for queries too. The key point is that query handlers **return read DTOs**, controllers **format responses**, and neither side calls `cancel()` or `save()` while reading.

### 9.2. The Composition Root Knows Implementations; Use Cases Do Not

```ts
// bootstrap/main.ts — illustrative wiring
const writer: RegistrationUnitOfWork =
  new PostgresRegistrationUnitOfWork(pgPool);

const reader: EnrollmentReadStore =
  new PostgresEnrollmentReader(pgPool);

const registration = new RegisterForCourse(
  writer,
  new EnrollmentPolicy(),
  new SystemClock(),
  new UuidEnrollmentIdSource()
);

const getMyEnrollment = new GetMyEnrollment(reader);

httpServer.post(
  "/courses/:courseId/enrollments",
  registerRoute(registration)
);
httpServer.get(
  "/enrollments/:id",
  getEnrollmentRoute(getMyEnrollment)
);
```

`pgPool`, `httpServer`, and concrete adapters in this snippet are objects initialized at bootstrap (not a standalone runnable program). Both ports can still share **the same PostgreSQL database**. Domain policy stays on the inside and imports no repository implementations.

If the read side later moves to Redis/Elasticsearch or a projection table, the composition root swaps the `EnrollmentReadStore` implementation **without** changing `GetMyEnrollment`'s signature, provided data semantics, permissions, and consistency contracts remain intact.

## 10. From Separating Handlers to Levels of CQRS

CQRS can be adopted incrementally rather than as an all-or-nothing toggle.

### Level 0 — Simple CRUD or Single Application Model

A small app with an `EnrollmentService` handling both writes and reads, one repository, and one DB. As long as responsibilities are clear, domain imports no adapters, use cases have tests, and reads hide no side effects, this can be an **appropriate starting point**.

### Level 1 — Separate Command and Query Handlers, Still Sharing Database

Split `RegisterForCourse` and `GetMyEnrollment` with separate input DTOs against the same base tables. This is lightweight **logical separation** that makes permission auditing and operation-level testing cleaner.

### Level 2 — Dedicated Read Models in the Same Storage Engine

The command side operates on entities/aggregates and transactions; the query side uses SQL projections, JOINs, views, or dedicated reporting tables. Both share PostgreSQL and can update projections synchronously in the same transaction.

### Level 3 — Separate Write Store and Read Store, Updated Asynchronously

One service commits transactions to the source of truth and emits events; consumers update read models optimized for search or reporting. The system has synchronization lag and must handle replay, duplicates, versions, and failures. This design is **valuable when real requirements demand it**, while substantially increasing operational cost.

| Criterion | Level 0: Shared Model | Levels 1–2: Logical/Model Split in Same DB | Level 3: Separate Read Store |
| --- | --- | --- | --- |
| Initial complexity | Low | Moderate | High |
| Read/write transactions | Usually same DB | Can share DB and commit together | Usually separate transactions |
| Data freshness | Follows DB query | Follows DB query/view; can be immediate | Often eventual consistency |
| Variety of read projections | Can grow gradually | Good, clear responsibility | Very flexible |
| Independent read/write scaling | Constrained by infrastructure | Constrained by shared DB; replicas possible | More flexible, higher ops cost |
| Schemas and migrations | Relatively simple | Adds projections/DTOs | Adds event schemas, replay, monitoring |
| When to consider | Few rules, similar read/write shapes | Queries/reports diverge from write model | Heavy read load, dedicated search, clear event integration |

**There is no mandatory "maturity ladder" from 0 to 3.** A large application might use Level 2 for most features and Level 3 only for search/reporting; a small application might comfortably stay at Level 0–1 forever.

## 11. Separate Read Stores: Consistency Is Part of the Contract

Suppose a new requirement asks to search millions of enrollments across many filters, full-text search course titles, and provide autocomplete. The team may adopt a dedicated search-optimized read store.

```mermaid
flowchart LR
    Client["Client"]
    CommandApi["Command API / Use case"]
    WriteDb[("Write DB + Outbox")]
    Relay["Outbox relay"]
    Bus["Message broker"]
    Projector["Projection consumer"]
    ReadDb[("Read store")]
    QueryApi["Query API / Use case"]

    Client -->|"RegisterForCourse"| CommandApi
    CommandApi -->|"transaction"| WriteDb
    WriteDb --> Relay
    Relay --> Bus
    Bus --> Projector
    Projector --> ReadDb
    Client -->|"Get/List/Search"| QueryApi
    QueryApi --> ReadDb
```

In this architecture, the write database is the **source of truth for write transactions**. The read store is a **projection** of data tailored for reading.

### 11.1. Why Is an Outbox Needed?

If a command handler:

1. Commits the enrollment to the database.
2. Publishes an event directly to the message broker.

then the process can crash **after step 1 and before step 2**, leaving the read store unaware the enrollment was created. If you reverse the order and publish before committing the DB, the read store may observe an event whose write transaction later rolled back.

A **transactional outbox** inserts the event record inside the same transaction as the enrollment change:

```text
BEGIN
  INSERT / UPDATE enrollment
  INSERT outbox_event(event_id, aggregate_id, version, payload)
COMMIT

After commit:
  relay reads outbox
  publishes message
  consumer updates read projection
```

This improves reliability between DB and broker, yet **does not guarantee system-wide exactly-once delivery**. The relay can re-publish an event after a crash; consumers must be idempotent.

### 11.2. Projectors Handling Duplicates and Out-of-Order Events

An event might look like:

```json
{
  "event_id": "evt-204",
  "type": "EnrollmentCreated",
  "aggregate_id": "enr-100",
  "version": 1,
  "occurred_at": "2026-12-10T09:30:00.000Z",
  "payload": {
    "learner_id": "learner-42",
    "course_id": "clean-101",
    "status": "ACTIVE"
  }
}
```

Consumers should:

- Check whether `event_id` has already been processed; skip duplicates per contract.
- Use `aggregate_id` and `version` so older events never overwrite newer projections.
- Handle missing/out-of-order events with replay, retries, or monitored dead-letter parking.
- ACK only after both projection updates and processed-event markers commit safely.
- Avoid treating a missing or malformed event as "no enrollment exists."

Pseudocode illustration:

```ts
async function applyEnrollmentEvent(event: EnrollmentEvent): Promise<void> {
  await readStore.transaction(async (tx) => {
    if (await tx.wasProcessed(event.eventId)) return;

    const currentVersion =
      await tx.currentVersion(event.aggregateId);

    if (currentVersion !== null &&
        event.version <= currentVersion) {
      await tx.markProcessed(event.eventId);
      return;
    }

    if (currentVersion !== null &&
        event.version !== currentVersion + 1) {
      throw new Error("EVENT_VERSION_GAP");
    }

    await tx.upsertProjection(event);
    await tx.markProcessed(event.eventId);
  });
}
```

This pseudocode depicts a read-side transaction and assumes initialization handles the first event. Production requires handling initial/recovery events, missing projections, lost events or schema evolution, aggregate-level locking, and event replay paths; a single version comparison alone cannot guarantee full consistency.

### 11.3. Eventual Consistency and User Experience

This sequence can happen:

1. Command commits an enrollment at 09:30:00.
2. Client receives `201 Created, enrollmentId = enr-100`.
3. Client immediately issues a query.
4. Read store has not received the event yet → query returns `null` or stale status.
5. A few seconds later, the read projection catches up.

This is **eventual consistency**, not a bug in the query handler if the system contract permits propagation delay. However, if UX promises "see your enrollment immediately," the architecture must satisfy that expectation.

Options include:

- Returning a **sufficient receipt/outcome** from the command for the confirmation screen without needing an immediate follow-up query.
- Allowing newly created enrollment lookups to query the **primary/write model** during a controlled transition window.
- Using **read-your-writes** via version/token so the client waits until the read projection reaches the required version or shows an explicit `processing` state.
- Updating read models **synchronously in the same DB transaction** if there is no compelling reason to separate stores.
- If polling, using bounded backoff/timeouts and honest UI status; never pretend stale data is up to date.

**Specify acceptable staleness** per query type. Enrollment access and remaining seat counts affect user entitlements and therefore often demand stronger consistency than analytics dashboards.

### 11.4. When Synchronization Risks Breaking

Monitor these signals:

- Projection lag in **wall-clock time** and **event version/offset**.
- Pending queue depth, retry counts, dead-letter volume, and duplicate rate.
- Transformation errors during event schema changes.
- Ability to rebuild the read store from the source of truth.
- Producer/consumer compatibility during rolling version deploys.

These are **real operational costs** of CQRS with a separate read store. Splitting stores without verification, recovery, and drift detection can make a system less reliable than the original design.

## 12. CQRS Does Not Automatically Solve Write-Side Consistency

CQRS separates read and write models; it **does not replace** transactions, locking, and business rules.

Last-seat contention example:

```mermaid
sequenceDiagram
    autonumber
    actor A as Learner A
    actor B as Learner B
    participant W as RegisterForCourse
    participant T as Write DB Transaction

    A->>W: Enroll command
    B->>W: Enroll command
    W->>T: Enroll A with seat lock
    T-->>W: A created, committed
    W->>T: Enroll B; re-check seat count
    T-->>W: B course_full
    W-->>A: created
    W-->>B: course_full
```

The diagram shows **one valid completion order**, not a claim that A always wins. Transactions, unique constraints, and conditional updates determine valid outcomes under contention.

A read projection might still show "one seat left" when the course is already full. **Commands must rely on write-side transactions**, never trusting an `availableSeats` field in a read store as an atomic decision source.

If the read store is eventually consistent, displayed seat counts must be treated as **advisory at read time**, while enrollment success is determined by the command side. Communicate this clearly to users in high-contention scenarios.

## 13. Choose CQRS by Change Pressures and Costs, Not Slogans

### 13.1. Signals That CQRS May Pay Off

| Signal | Why CQRS Can Help | Level Worth Considering |
| --- | --- | --- |
| Write model has rich invariants; reads need only a few fields | Avoids loading heavy aggregates for display screens | Independent query projection on same DB |
| Many queries/reports need JOINs, filters, searches unlike write schema | Read model optimized per use case | Read SQL/views/materialized projections |
| Read traffic vastly exceeds writes with distinct load patterns | Tune indexes, caches, replicas/read stores independently | CQRS Level 2 or 3 based on measurements |
| Mobile, admin, analytics UIs need very different display shapes | Tailored DTOs and projections per need | Multiple query handlers/read models |
| Many external consumers react to domain events | Outbox + event projections reduce coupling | CQRS Level 3 if eventual consistency fits |
| Read permissions differ from write permissions and need clear audits | Separate control points and tests | Separate command/query handlers on same DB |
| Need recovery, replay, or rebuilding reports | Event-driven projections help | Only with explicit event/version strategy |

### 13.2. When CQRS Is Probably Not Worth It

- Small CRUD apps where read/write schemas match closely and rules are simple.
- Simple reporting needs where sharing a transaction with writes is advantageous.
- No measured performance bottleneck; adding a message broker purely on speculation.
- Team lacks practices for event schema management, retries, idempotency, and monitoring.
- Product requires **immediate read-your-writes**, yet the proposed design is eventually consistent.
- Operating multiple DBs/services just to serve a small endpoint.
- Adding excessive `Handler → Mediator → Dispatcher → Bus → Consumer` layers with no distinct axis of change.

**Choose the simplest option that meets requirements.** You can have clearly separated command and query classes without labeling the whole architecture "full CQRS."

### 13.3. Decision Matrix

| Evaluation Question | If "Yes" | If "No" |
| --- | --- | --- |
| Do write rules and display shapes differ significantly? | Splitting read DTOs/projections pays off | A shared model may suffice |
| Have read queries shown heavy load or complex query bottlenecks? | Consider projections/indexes/read store | No need to split DBs yet |
| Is reliable event publishing/integration required? | Consider outbox and projectors | Avoid an event bus just to rename methods |
| Can reads tolerate propagation lag? | Async read store is viable | Prefer same DB or synchronous updates |
| Can you version, replay, monitor, and handle duplicates? | Level 3 can run sustainably | Stay at Levels 1–2 |
| Does domain have strong invariants under concurrency? | Write side needs consistency boundaries | Still verify transactions for simple writes |
| Are module boundaries and access rules already clear? | Splitting handlers is safer | Lock down business rules/auth before splitting systems |

## 14. Testing: Two Sides and Two Kinds of Guarantees

### 14.1. Domain / Write Policy Unit Tests

```ts
// Assuming EnrollmentPolicy and types imported from above.
const policy = new EnrollmentPolicy();

const eligible = policy.decide({
  existingActiveId: null,
  coursePublished: true,
  registrationOpen: true,
  nowMs: 100,
  courseStartsAtMs: 200,
  capacity: 2,
  activeCount: 1
});
console.assert(eligible.kind === "allowed");

const full = policy.decide({
  existingActiveId: null,
  coursePublished: true,
  registrationOpen: true,
  nowMs: 100,
  courseStartsAtMs: 200,
  capacity: 2,
  activeCount: 2
});
console.assert(full.kind === "course_full");

const duplicate = policy.decide({
  existingActiveId: "enr-100",
  coursePublished: true,
  registrationOpen: false,
  nowMs: 200,
  courseStartsAtMs: 200,
  capacity: 2,
  activeCount: 2
});
console.assert(duplicate.kind === "already_registered");
```

These tests verify **priority rules** and business conditions. Add tests for `now = startsAt`, unpublished courses, invalid `activeCount > capacity`, and zero-capacity courses.

### 14.2. Command Handler Unit Tests with a Fake Transaction

```ts
import type {
  RegistrationUnitOfWork, RegistrationSession
} from "../src/application/ports/RegistrationUnitOfWork";
import { RegisterForCourse } from "../src/application/commands/RegisterForCourse";
import { EnrollmentPolicy } from "../src/domain/EnrollmentPolicy";

const inserted: string[] = [];

const session: RegistrationSession = {
  loadFacts: async () => ({
    existingActiveId: null,
    coursePublished: true,
    registrationOpen: true,
    nowMs: 100,
    courseStartsAtMs: 200,
    capacity: 2,
    activeCount: 1
  }),
  createActiveEnrollment: async (data) => {
    inserted.push(data.enrollmentId);
  }
};

const uow: RegistrationUnitOfWork = {
  withCourseLock: async (_courseId, work) => work(session)
};

const handler = new RegisterForCourse(
  uow,
  new EnrollmentPolicy(),
  { nowMs: () => 100 },
  { next: () => "enr-test-1" }
);

const result = await handler.execute({
  learnerId: "learner-42",
  courseId: "clean-101"
});

console.assert(result.kind === "created");
console.assert(inserted.length === 1);
```

Fakes test how the command handler calls policies and ports without needing a DB. However, **fakes do not lock real transactions**; they do not prove the system prevents overbooking under concurrency.

### 14.3. Query Handler and Authorization Unit Tests

```ts
import { GetMyEnrollment } from "../src/application/queries/GetMyEnrollment";
import type { EnrollmentReadStore } from "../src/application/queries/GetMyEnrollment";

const store: EnrollmentReadStore = {
  findForLearner: async (id, viewerId) => {
    if (id !== "enr-100" || viewerId !== "learner-42") return null;
    return {
      enrollmentId: "enr-100",
      courseId: "clean-101",
      courseTitle: "Clean Architecture Fundamentals",
      status: "ACTIVE",
      registeredAtIso: "2026-12-10T09:30:00.000Z"
    };
  }
};

const query = new GetMyEnrollment(store);

console.assert(
  (await query.execute({
    viewerLearnerId: "learner-42",
    enrollmentId: "enr-100"
  }))?.status === "ACTIVE"
);

console.assert(
  await query.execute({
    viewerLearnerId: "learner-other",
    enrollmentId: "enr-100"
  }) === null
);
```

Test authorization on the **backend**, not just that the frontend hides a button. For read adapters using joins, caches, or search indexes, test access scoping inside the real implementation because a single `WHERE` clause bug can leak data.

### 14.4. Integration / Contract Tests

| Scope | Key Scenario | Required Evidence |
| --- | --- | --- |
| Write adapter | Two learners race for the last seat | Never exceeds capacity |
| Write adapter | Resubmitting same learner/course | Never creates two `ACTIVE` enrollments |
| Write adapter | Commit failure | Never reports `created`; no partial data |
| Query adapter | Returns only enrollments owned by viewer | Never returns others' records even if ID is guessed |
| Query adapter | JOIN / timestamp formatting | Returns accurate DTO and UTC ISO per contract |
| List query | Cursor, pageSize, filters | No duplicates/omissions from sort-key bugs under test conditions |
| Async projection | Duplicate event | Does not double-apply updates |
| Async projection | Out-of-order / missing version event | Does not overwrite newer state; retries/recovers cleanly |
| Read-your-writes | Query immediately after command | Behavior matches promised consistency level |
| Architecture | Application/domain import rules | No dependencies on concrete adapters |

One **especially vital** test covers failure after commit before response: re-run the command with the proper key and verify no duplicate side effects occur. Idempotency cannot be assumed from HTTP methods or from using an event bus.

### 14.5. Enforcing the Dependency Rule in CI

Example boundary rules:

```text
domain/**          must not import application/**, adapters/**, bootstrap/**
application/**     may import domain/**;
                   must not import adapters/**, database drivers, HTTP frameworks
adapters/**        import application ports and domain types as needed
bootstrap/**       instantiate adapters and inject them into command/query handlers
```

Do not assume `import type` does not count as a dependency: it is still a **source-code dependency** even if erased at runtime. Check path aliases, barrel exports, and package cycles as well.

## 15. Common Mistakes

| Mistake | Why It Is Wrong | How to Fix |
| --- | --- | --- |
| "Having commands/queries means we must use Kafka and two DBs." | That is one heavy CQRS topology, not the definition. | Start by splitting handlers/DTOs; distribute only when justified by measured benefits. |
| "Every GET is a query so it needs no auth check." | Queries can return sensitive data. | Enforce authorization in application and read-adapter scoping. |
| "Returning an ID from POST violates CQRS." | Commands need outcome/receipt feedback; that does not make them search queries. | Return minimal outcome/ID, not large display payloads. |
| "Read models can decide the final seat." | Projections can lag and are not locked in the write transaction. | Enforce invariants at the write-side consistency boundary. |
| "Eventual consistency means data is sometimes wrong and we ignore it." | Requires explicit lag contracts, idempotency, retries, observability, and UX. | Design consistency per query need. |
| "Publishing events right after commit is enough." | A crash between commit and publish loses changes for the read store. | Use a transactional outbox or equivalent reliable mechanism. |
| "Brokers guarantee exactly-once for all side effects." | Deliveries, replays, and consumer side effects can repeat. | Make consumers idempotent with versioning and projection transactions. |
| "Read DTOs must always be domain entities." | Simple reads do not need full aggregate reconstitution. | Use neutral read-side projections tailored to query needs. |
| "Any big query requires splitting a microservice." | SQL indexing, projections, caching, or pagination may suffice. | Profile first; try simpler solutions before distributing. |
| "More Mediator/Dispatcher layers means cleaner code." | Pass-through layers add cognitive overhead. | Introduce abstractions only when they protect real contracts. |
| "Import linting alone prevents data loss." | The Dependency Rule does not replace transactions and concurrency tests. | Combine domain/transaction tests with architecture checks. |
| "Queries don't change state so skip logging/metrics." | Observability is still vital, especially with async read stores. | Maintain appropriate technical logging and auditing. |

## 16. Roadmap for Refactoring from CRUD to Right-Sized CQRS

Suppose an existing project has an `EnrollmentService` class that writes, reads, and returns ORM entities, plus an HTTP controller running SQL directly.

**Step 1 — List actor goals.** Explicitly identify `RegisterForCourse`, `CancelEnrollment`, `GetMyEnrollment`, and `ListMyEnrollments`. Document rules, permissions, and postconditions.

**Step 2 — Extract write policy.** Move checks for course status, deadlines, capacity, and uniqueness into appropriate domain/application layers; add unit tests and concurrent integration tests.

**Step 3 — Define neutral command/query DTOs.** Keep `HttpRequest` and ORM models out of inner layers. Command results return outcomes; query results return display data.

**Step 4 — Separate input ports and output ports.** Application owns the contracts it needs; HTTP and SQL adapters depend on them.

**Step 5 — Separate read query logic.** Use appropriate SELECTs/projections, avoiding aggregate instantiation for display-only queries while enforcing access checks.

**Step 6 — Keep a single database at first if appropriate.** Measure query latency, DB load, change scope, and test time. Do not add a message broker just because folders were reorganized.

**Step 7 — If read needs truly diverge, introduce dedicated projections.** Consider views, indexes, replicas, or projection tables first; clarify read-after-write and authorization rules.

**Step 8 — Add outbox/async read stores only after designing the full lifecycle.** Prepare event schemas/versions, retries/replays, idempotency, monitoring, migrations, and recovery plans.

**Step 9 — Verify the Dependency Rule and operational contracts.** Command/query handlers import no concrete adapters; no `created` result before commit; read side honors consistency contracts.

The goal of refactoring is to **reduce cascading reasons to change** and **clarify business meaning**, not to maximize package count or queue count.

## 17. Practice Exercises

### Exercise 1 — Classify Operations

Given these operations:

1. Learner views a list of completed courses.
2. Instructor marks a learner as having completed a lesson.
3. Learner opens a page and the system automatically marks it completed.
4. Admin searches learners by course and status.
5. Learner clicks "Cancel enrollment."
6. System computes a leaderboard for display without storing new results.

Classify each as command or query, and explain why item 3 should be split into a **page query** and a **record-completion command** if policy genuinely requires tracking completion.

### Exercise 2 — Design Command/Query Contracts

Write `CancelEnrollmentCommand` and `GetMyEnrollmentQuery` with trusted IDs, result unions, and required DTOs. Explain why a command result should not return a full ORM entity and why the read model does not need a `cancel()` method.

### Exercise 3 — Choose a CQRS Level

An app has 6 CRUD screens, 1,000 daily users, all queries well within latency targets, a 3-person team, and requires writes to appear immediately on reads. Recommend an initial organization level and state what evidence would justify moving to a separate read store.

### Exercise 4 — Spot Eventual Consistency Issues

A client receives `201 Created`, immediately calls GET against the read store, and receives 404. Give at least three solutions suited to different consistency contracts. Which is best if enrollment access rights must take effect immediately upon commit?

### Exercise 5 — Verify Write-Side Concurrency

A course has capacity 20 with 19 `ACTIVE` enrollments. Two learners enroll concurrently. Design an integration test running against a real database; identify lock scope, unique constraints, and post-transaction assertions.

### Exercise 6 — Outbox and Idempotency

Describe what happens if the relay publishes an event and crashes before marking the outbox row processed. What must the consumer store so replay causes no duplicates? If an incoming event has a version lower than the read model's version, how should it be handled?

### Exercise 7 — Read-Side Authorization

An API `GET /enrollments/:id` accepts any ID. Write a read-side query scoping ownership from the authenticated principal, and explain the difference between `404` and `403` under a policy that avoids disclosing resource existence.

### Exercise 8 — Draw Architecture Diagrams

Draw two separate diagrams for `RegisterForCourse` and `GetMyEnrollment`:

- **Source dependency diagram:** application → domain/ports, adapters → application, bootstrap → implementations.
- **Runtime flow diagram:** controller → command/query handler → concrete adapter via port → database.

Explain why a handler calling an adapter at runtime **does not** permit the handler to import the concrete PostgreSQL repository.

### Self-Check Questions

1. **Is CQS the same as CQRS?** No. CQS concerns individual operation purpose; CQRS separates read and write responsibilities/models.
2. **Do you need two databases to apply CQRS?** No. Handlers and models can be separated while sharing one DB.
3. **Does CQRS require Event Sourcing?** No. The two patterns can combine, yet are independent.
4. **May a command return a newly created ID?** Yes, it is a useful outcome/receipt and does not turn the command into an arbitrary query.
5. **May a query auto-create an enrollment if none exists?** Not if that is a hidden business side effect, which violates query semantics.
6. **Must a Read DTO always be a domain entity?** No; it can be a projection shaped for read needs.
7. **Does an async read store always reflect the latest write immediately?** No; you must define eventual consistency or a read-your-writes strategy.
8. **Does CQRS guarantee capacity is never exceeded?** No. Write-side transactions, locks, or atomic operations are still required.
9. **Does an outbox guarantee consumers receive an event only once?** No. Consumers still must be idempotent.
10. **When should you increase CQRS level?** When model divergence, read load, search/integration needs, and operational readiness justify the extra cost.

## 18. Review Checklist for a Command/Query Design

- **Is intent clear?** Commands express state-changing intent; queries express data to read.
- **Are contracts neutral?** No HTTP/SQL/ORM objects leak into domain or application.
- **Is write policy in the right place?** Domain/use case, with transactions/ports protecting invariants.
- **Are command outcomes accurate?** `accepted` differs from `committed`; infrastructure outages never become fake business rejections.
- **Is access controlled?** Trusted principal, resource scope, queries never leak unauthorized data.
- **Do Read DTOs serve the right consumer?** Minimal projections with bounded pagination/filtering.
- **Is data freshness documented?** Same DB, replica, or async projection; UX matches promised consistency.
- **If events exist, is delivery reliable?** Outbox or equivalent, with retries, replays, versioning, and idempotency.
- **Are tests at the right levels?** Domain and handler unit tests; DB concurrency/integration tests; query authorization; projection recovery.
- **Is the Dependency Rule enforced in CI?** Core imports no concrete adapters; composition root selects implementations.
- **Are CQRS benefits clear?** Driven by real change pressures, load, search needs, and ops capacity—not technology preference.

**Conclusion:** Representing **commands** and **queries** separately makes use cases clearer in intent, contracts, and testability. **CQRS** can start very lightly with separate handlers and read DTOs sharing one database; introduce separate read models, read stores, or event pipelines only when divergence between write rules and read needs brings real value. Regardless of level, Clean Architecture still requires the **Dependency Rule**, proper authorization, consistent write-side invariants, and an explicit contract for data freshness.
