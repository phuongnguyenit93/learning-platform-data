# Repository as a Domain-Object Access Abstraction and Gateway as an Interaction Port

A key goal of **Clean Architecture** is to let Entities and Use Cases express business logic without knowing whether data is stored in PostgreSQL, MongoDB, files, memory, or a remote system. Similarly, a Use Case needs to inspect content, process payments, or send notifications without necessarily knowing the provider's SDK name or how to make its HTTP calls.

Two types of abstractions commonly used to achieve this goal are **Repository** and **Gateway**.

- **Repository** provides a way to access, reconstitute, and persist **domain objects or aggregates** as if the application were working with an in-memory collection of business objects.
- **Gateway** provides an interaction port to **an external capability or system**, such as content moderation, payment processing, sending notifications, or fetching exchange rates, and returns results that the consumer understands.

In some literature, "gateway" is a general name for any outward-facing interface, so a repository can also be considered **a specialized kind of gateway for persisting domain objects**. This lesson uses a practical distinction: **Repository focuses on persistence of the domain model; Gateway focuses on interacting with external capabilities**. Do not treat these as two immutable categories, and do not judge an architecture solely by class name suffixes.

This lesson belongs to the **Repositories and Gateways** chapter of the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE` module. Following the module's objective, learners apply Clean Architecture to separate business policy from the UI, database, and frameworks under the **Dependency Rule**; design Entities, Use Cases, boundaries, adapters, composition roots, and dependency tests so the system is easier to change.

**After this lesson, learners will be able to:** recognize the difference between a Repository and a Gateway; design ports based on Use Case needs; allocate ownership of interfaces and implementations; build adapters that map data; and evaluate consistency, errors, side effects, testability, along with common anti-patterns.

## 1. The Problem: Use Cases Being Pulled Toward Infrastructure Details

Suppose an administrator wants to **publish a course**. Before publishing, the system must verify that the Course has enough lessons and is approved by a moderation service; then save the new state.

A version lacking boundaries might look like this:

~~~typescript
// ANTI-EXAMPLE: Use Case coupled to ORM and HTTP provider.
class PublishCourse {
  constructor(
    private readonly prisma: PrismaClient,
    private readonly moderationHttp: ThirdPartyModerationClient
  ) {}

  async execute(courseId: string) {
    const row = await this.prisma.course.findUnique({
      where: { id: courseId },
      include: { lessons: true }
    });

    if (!row || row.lessons.length === 0) {
      return { failed: true };
    }

    const review = await this.moderationHttp.post("/review", {
      external_course_key: row.id,
      body_text: row.title
    });

    if (review.data.status === "approved") {
      await this.prisma.course.update({
        where: { id: courseId },
        data: { publication_state: "live" }
      });
    }
  }
}
~~~

The problems go beyond length:

1. The Use Case knows ORM types, the `include` relation, and the column name `publication_state`.
2. The Use Case knows the `/review` endpoint and the provider's `approved` status.
3. The rule "a course must have lessons" is checked on a row instead of being protected by a domain object with behavior.
4. Provider or database errors may be mixed into the business outcome "not published".
5. Switching ORMs or providers will require modifying the business orchestration class.
6. Writing unit tests for the Use Case is difficult if you must build mocks for detailed ORM and SDK APIs.
7. Two concurrent requests may both pass the check and then update without protecting against version conflicts.

**Core problem:** The Use Case is working directly with *how other systems operate*, instead of communicating through the *capabilities and domain objects that it itself needs*.

## 2. What Is a Repository?

**Repository** is an abstraction for **accessing domain objects by identity or domain-meaningful criteria**, and then persisting changes to those objects. It gives the Use Case the impression of interacting with objects in a business collection, rather than with SQL statements, document collections, or ORM models.

Example:

~~~typescript
export interface CourseRepository {
  findById(courseId: string): Promise<LoadedCourse | null>;

  save(
    course: Course,
    expectedVersion: number
  ): Promise<"SAVED" | "VERSION_CONFLICT">;
}
~~~

The interface describes **what the Use Case needs**:

- Fetch a Course by identifier.
- Save a new version, provided the state has not been changed concurrently.

It does **not** expose:

- The `courses` table, column names, or `JOIN` operations.
- `Prisma.CourseGetPayload`, `EntityManager`, or a MongoDB collection.
- Connection strings, drivers, isolation levels, or caching mechanisms.
- HTTP requests, JSON responses, or an SDK.

### Repositories Are Usually Attached to an Aggregate Root

In DDD modeling, a Repository is usually designed for an **Aggregate Root**, such as `Course` managing lessons and publication state. It helps load and persist a consistent unit.

It is not necessary to create a separate Repository for **every table** or every data class. For example, if `Lesson` is a child Entity inside the `Course` aggregate and should only be modified through `Course`, creating a public `LessonRepository` that allows callers to modify `Lesson` independently can break `Course` invariants.

**A Repository is not a prettier-named copy of an ORM.** It serves a domain abstraction, with clear boundaries of change and consistency contracts.

## 3. What Is a Gateway?

**Gateway** is an abstraction for **interacting with an external capability or system** in the language that the Use Case needs. It can read information, request actions, or return results from another system.

Example:

~~~typescript
export type ContentReviewDecision =
  | "APPROVED"
  | "REJECTED"
  | "MANUAL_REVIEW";

export interface ContentReviewGateway {
  checkForPublication(
    material: CourseReviewMaterial
  ): Promise<ContentReviewDecision>;
}
~~~

The Use Case only cares about **"is the content approved for publication?"**. It does not need to know:

- The URL `https://provider.example/review`.
- The field name `external_course_key`.
- The provider's status codes `"allow"`, `"block"`, `"human_queue"`.
- Tokens, circuit breakers, retries, rate limits, or the HTTP client.
- How the provider implements its moderation algorithm.

A Gateway can represent payments, email sending, user recognition, external search, shipping fee calculation, clocks, message brokers, or other services. Not every Gateway has side effects: the content-checking Gateway in the example is designed as a **query/evaluation port**, even though a real provider might log or charge for the call.

### Repository and Gateway Concepts Can Overlap

A `CustomerRepository` might be implemented using the API of an external CRM system; in that case, the repository still returns domain objects even though the implementation uses HTTP. Conversely, a `FraudScoreGateway` might be implemented using an internal table. **Classify by contract and consumer need, not solely by protocol or server location.**

## 4. Comparing Repository and Gateway

| Aspect | Repository | Gateway |
| --- | --- | --- |
| **Primary question** | "How do I fetch/persist this domain object?" | "How do I request this external capability?" |
| **Port semantics** | Collection of Aggregates/Entities, identity, persistence | Capability/task, request/response meaningful to the Use Case |
| **Example** | `CourseRepository.findById(id)` | `ContentReviewGateway.checkForPublication(data)` |
| **Common results** | Aggregate, version, saved/conflict status | Moderation decision, payment outcome, accepted notification |
| **Common implementations** | SQL/ORM/NoSQL/file/in-memory adapter | REST/SOAP/gRPC/SDK/queue/legacy adapter |
| **Failure modes** | Not found, conflict, storage error | Business rejection, timeout, unknown status, integration error |
| **Consistency boundary** | Aggregate and transaction on write | A call or cross-system workflow |
| **Most common mistakes** | Returning ORM models or overly broad CRUD | Leaking provider DTOs/exceptions into the Use Case |
| **Testing** | Contract tests with storage implementation; concurrent update tests | Contract/translator tests with provider; retry/idempotency if applicable |

More important than the name is what they share: **both can be Output Ports defined by the inner layers, with implementations belonging to outer adapters**.

## 5. Dependency Rule and Port Ownership

In Clean Architecture, **source code dependencies must point inward toward inner policies**. Application is allowed to use Domain; adapters are allowed to import Application/Domain to implement contracts. Domain and Use Cases must not import ORMs or provider SDKs.

~~~mermaid
flowchart TB
    HTTP["HTTP / CLI Controller<br/>Input Adapter"] --> UC["PublishCourse<br/>Use Case"]
    UC --> ENTITY["Course<br/>Domain Entity"]
    UC --> REPO["CourseRepository<br/>Output Port"]
    UC --> GATE["ContentReviewGateway<br/>Output Port"]
    DB["SQL CourseRepository Adapter"] --> REPO
    DB --> ENTITY
    PROVIDER["Moderation Provider Adapter"] --> GATE
    MAIN["Composition Root"] --> UC
    MAIN --> DB
    MAIN --> PROVIDER
~~~

*Arrows represent source-code dependencies.* At runtime, a call to `repository.findById()` dispatches to the SQL adapter; this does **not** create an import from the Use Case to the SQL adapter.

### Who Defines the Interface?

A practical and usually sound choice:

- **Repository interface** belongs to Domain or Application, depending on the model and consumers. If it is a foundational abstraction for accessing an aggregate, some projects place it in Domain. If only one Use Case needs a specific operation, Application can own a narrow interface.
- **Gateway interface** usually belongs to Application when it expresses a capability the Use Case needs, such as `ContentReviewGateway`. A pure domain policy can receive domain data provided by a Gateway without knowing the provider.
- **Implementation** belongs to adapter/infrastructure and imports the inner interface.
- **Composition root** knows both the Use Case and concrete implementations to wire them together.

Do not apply a mechanical rule like "repositories must live in Domain, gateways must live in Application". The criteria are **who uses the contract, which policy it protects, and whether the import direction is correct**.

## 6. Designing Ports Around Consumer Needs, Not Provider APIs

A good port is a **consumer-owned contract**: the consumer decides the language and operations required.

Do not design a Gateway by copying an SDK:

~~~typescript
// ANTI-EXAMPLE: bringing the provider's raw API into Application.
interface BadModerationGateway {
  post(path: string, body: unknown): Promise<ProviderHttpResponse>;
  get(path: string): Promise<ProviderHttpResponse>;
  configureApiKey(key: string): void;
}
~~~

The Use Case still has to know routes, payloads, tokens, and response formats. Such a class merely hides the name of the HTTP client without inverting semantic dependencies.

Better:

~~~typescript
export interface ContentReviewGateway {
  checkForPublication(
    material: CourseReviewMaterial
  ): Promise<ContentReviewDecision>;
}
~~~

Similarly, a Repository should not drag the entire ORM into the interface:

~~~typescript
// ANTI-EXAMPLE: overly broad port exposing technology types.
interface GenericRepository<T> {
  findMany(options: Prisma.FindManyArgs): Promise<T[]>;
  executeRaw(query: string): Promise<unknown[]>;
  include(relation: string): GenericRepository<T>;
  save(t: T): Promise<void>;
}
~~~

If the Use Case only needs to fetch a Course by ID and save it with a version, a narrow interface is easier to understand and has fewer reasons to change.

## 7. Entity in the Example: Course Protects Its Own Publishability

Suppose the business has the following rules:

1. Only a Course still in `DRAFT` status can transition to `PUBLISHED`.
2. A Course must have at least one valid lesson.
3. An `APPROVED` moderation decision is a prerequisite to complete publication.
4. Callers must not directly overwrite the status field to bypass rules.

TypeScript example:

~~~typescript
// domain/Course.ts
export type CourseStatus = "DRAFT" | "PUBLISHED" | "ARCHIVED";
export type ContentReviewDecision =
  | "APPROVED"
  | "REJECTED"
  | "MANUAL_REVIEW";

export type PublicationReadiness =
  | "READY"
  | "NOT_DRAFT"
  | "NO_LESSONS";

export type CourseSnapshot = Readonly<{
  id: string;
  title: string;
  status: CourseStatus;
  lessonIds: readonly string[];
}>;

export type CourseReviewMaterial = Readonly<{
  courseId: string;
  title: string;
  lessonIds: readonly string[];
}>;

export class Course {
  #status: CourseStatus;
  readonly #lessonIds: readonly string[];

  constructor(
    readonly id: string,
    readonly title: string,
    status: CourseStatus,
    lessonIds: readonly string[]
  ) {
    if (!id.trim() || !title.trim()) {
      throw new Error("INVALID_COURSE_ID_OR_TITLE");
    }
    if (!["DRAFT", "PUBLISHED", "ARCHIVED"].includes(status)) {
      throw new Error("INVALID_COURSE_STATUS");
    }
    if (lessonIds.some(id => !id.trim()) ||
        new Set(lessonIds).size !== lessonIds.length) {
      throw new Error("INVALID_LESSON_IDS");
    }
    if (status === "PUBLISHED" && lessonIds.length === 0) {
      throw new Error("PUBLISHED_COURSE_WITHOUT_LESSONS");
    }

    this.#status = status;
    this.#lessonIds = Object.freeze([...lessonIds]);
  }

  publicationReadiness(): PublicationReadiness {
    if (this.#status !== "DRAFT") return "NOT_DRAFT";
    if (this.#lessonIds.length === 0) return "NO_LESSONS";
    return "READY";
  }

  materialForReview(): CourseReviewMaterial {
    return Object.freeze({
      courseId: this.id,
      title: this.title,
      lessonIds: Object.freeze([...this.#lessonIds])
    });
  }

  publish(review: ContentReviewDecision): void {
    if (this.publicationReadiness() !== "READY") {
      throw new Error("COURSE_NOT_READY_FOR_PUBLICATION");
    }
    if (review !== "APPROVED") {
      throw new Error("COURSE_REVIEW_NOT_APPROVED");
    }
    this.#status = "PUBLISHED";
  }

  snapshot(): CourseSnapshot {
    return Object.freeze({
      id: this.id,
      title: this.title,
      status: this.#status,
      lessonIds: Object.freeze([...this.#lessonIds])
    });
  }
}
~~~

**Placing responsibilities in the right place:**

- `Course` owns its status and lesson collection, so it checks `DRAFT` status and non-empty lessons.
- `Course` only accepts transitioning to `PUBLISHED` when provided an approved decision.
- The Entity does not call the HTTP provider itself, hold API keys, or know about the ORM.
- `CourseReviewMaterial` is domain data needed for the moderation policy, not the provider's JSON request.
- At the application step, the Use Case must obtain the result from a trusted Gateway; the Entity cannot verify which provider an `"APPROVED"` value came from solely via its type.

**Limitation of the illustrative model:** external moderation might rely on the full content of lessons rather than just a list of IDs. In a real system, the port would accept a snapshot or documents to review according to a translated provider contract, while also considering data privacy.

## 8. Repository Port: Loading the Aggregate with Version and Conditional Saving

The Repository defined by the inner layer:

~~~typescript
// application/ports/CourseRepository.ts
import { Course } from "../../domain/Course";

export type LoadedCourse = Readonly<{
  course: Course;
  version: number;
}>;

export type SaveCourseOutcome =
  | "SAVED"
  | "VERSION_CONFLICT";

export interface CourseRepository {
  findById(courseId: string): Promise<LoadedCourse | null>;

  save(
    course: Course,
    expectedVersion: number
  ): Promise<SaveCourseOutcome>;
}
~~~

Why is `version` needed? Because two administrators might load the Course at the same time while its status is still `DRAFT`. If one request has already updated it, the other request must not silently overwrite the stale snapshot.

`VERSION_CONFLICT` is a meaningful outcome for the Use Case. It does not force the Use Case to know whether the database uses row locks, conditional updates, or optimistic locking.

**Contract notes:** `findById()` returns `null` when not found, never a fabricated empty Course. `save()` must enforce `expectedVersion` at write time. If the record is deleted between read and write, the adapter must also define whether to return conflict or a dedicated outcome; it must never pretend `SAVED`.

## 9. Gateway Port: Content Moderation in Application Language

~~~typescript
// application/ports/ContentReviewGateway.ts
import {
  ContentReviewDecision,
  CourseReviewMaterial
} from "../../domain/Course";

export interface ContentReviewGateway {
  checkForPublication(
    material: CourseReviewMaterial
  ): Promise<ContentReviewDecision>;
}
~~~

Because the port uses inner types, the Gateway implementation must **translate** provider requests/responses into the application's language.

- `APPROVED`: the provider approved according to the verified contract.
- `REJECTED`: content was rejected under moderation policy.
- `MANUAL_REVIEW`: requires manual evaluation; must not be inferred as approved.

**Connection errors or unrecognized response statuses must not be automatically turned into `REJECTED`**. Those are system errors or undetermined outcomes, distinct from a negative moderation conclusion. The Use Case can choose to return an "unable to process" status or let an error boundary coordinate retries.

## 10. Use Case Using Both Repository and Gateway

The Use Case to publish a Course needs a Repository to access the aggregate and a Gateway to request content evaluation. A sensible sequence is:

1. Validate input.
2. Load the Course via the Repository.
3. Check the Entity's readiness before calling the external service.
4. Call the Gateway only when the Course meets preliminary conditions.
5. If the provider does not approve, stop before any write operation.
6. If approved, ask the Entity to transition state.
7. Save via the Repository with the version that was read; handle conflicts.
8. Return an application result, not an SDK response.

~~~typescript
// application/PublishCourse.ts
import { CourseRepository } from "./ports/CourseRepository";
import { ContentReviewGateway } from "./ports/ContentReviewGateway";

export type PublishCourseInput = Readonly<{
  courseId: string;
}>;

export type PublishCourseResult =
  | Readonly<{ kind: "PUBLISHED" }>
  | Readonly<{
      kind: "REJECTED";
      reason:
        | "INVALID_INPUT"
        | "COURSE_NOT_FOUND"
        | "COURSE_NOT_DRAFT"
        | "COURSE_HAS_NO_LESSONS"
        | "CONTENT_REJECTED"
        | "MANUAL_REVIEW"
        | "VERSION_CONFLICT";
    }>;

export class PublishCourse {
  constructor(
    private readonly courses: CourseRepository,
    private readonly review: ContentReviewGateway
  ) {}

  async execute(input: PublishCourseInput): Promise<PublishCourseResult> {
    if (!input.courseId.trim()) {
      return { kind: "REJECTED", reason: "INVALID_INPUT" };
    }

    const loaded = await this.courses.findById(input.courseId);
    if (!loaded) {
      return { kind: "REJECTED", reason: "COURSE_NOT_FOUND" };
    }

    const course = loaded.course;
    const readiness = course.publicationReadiness();

    if (readiness === "NOT_DRAFT") {
      return { kind: "REJECTED", reason: "COURSE_NOT_DRAFT" };
    }
    if (readiness === "NO_LESSONS") {
      return { kind: "REJECTED", reason: "COURSE_HAS_NO_LESSONS" };
    }

    const decision = await this.review.checkForPublication(
      course.materialForReview()
    );

    if (decision === "REJECTED") {
      return { kind: "REJECTED", reason: "CONTENT_REJECTED" };
    }
    if (decision === "MANUAL_REVIEW") {
      return { kind: "REJECTED", reason: "MANUAL_REVIEW" };
    }

    course.publish(decision);

    const saved = await this.courses.save(course, loaded.version);
    if (saved === "VERSION_CONFLICT") {
      return { kind: "REJECTED", reason: "VERSION_CONFLICT" };
    }

    return { kind: "PUBLISHED" };
  }
}
~~~

**Observation:** The Use Case knows `CourseRepository`, `ContentReviewGateway`, and Domain types, but knows nothing about SQL, HTTP, SDKs, or any specific moderation provider.

The example intentionally omits a complete authorization solution. A real course-publishing endpoint must authenticate the actor and check publishing permissions according to application policy before acting; it must not rely on the client self-declaring permissions. Another important point: if the moderation provider changes its decision after the check time, the application must define an appropriate publishing policy and evaluation version storage.

### Each Step Can Fail in Different Ways

| Step | Expected result | On failure |
| --- | --- | --- |
| `findById` | Course + version or null | Null -> `COURSE_NOT_FOUND`; connection errors are technical failures |
| `publicationReadiness` | READY/NOT_DRAFT/NO_LESSONS | Reject early without calling Gateway or save |
| `checkForPublication` | APPROVED/REJECTED/MANUAL_REVIEW | REJECTED/REVIEW are business outcomes; timeouts are integration errors |
| `course.publish` | State change in memory | Domain invariants must hold |
| `save(expectedVersion)` | SAVED/VERSION_CONFLICT | Conflict is meaningful to the app; uncertain commit errors need separate handling |

After `course.publish()`, the state **in memory** has changed before `save()`. If saving fails, the object has not been durably committed; the Use Case must not return `PUBLISHED`. For operations spanning multiple places or emitting events, appropriate transaction/outbox/idempotency mechanisms are required; do not assume the database automatically rolls back external side effects.

## 11. Persistence Adapter Mapping from SQL Row to Entity

The Repository implementation knows both the database schema and the Domain Entity, so **the mapper lives in the persistence adapter**.

Suppose Course is stored in a table with the following columns:

| SQL column | Domain | Example convention |
| --- | --- | --- |
| `course_id` | `Course.id` | ID string |
| `title` | `Course.title` | Title |
| `publication_state` | `CourseStatus` | `draft/published/archived` |
| `lesson_ids` | List of lesson IDs | Valid JSON array |
| `version` | Concurrency metadata | Non-negative integer |

~~~typescript
// adapters/persistence/CourseRowMapper.ts
import {
  Course, CourseStatus, CourseSnapshot
} from "../../domain/Course";

export type CourseRow = Readonly<{
  course_id: string;
  title: string;
  publication_state: string;
  lesson_ids: unknown;
  version: number;
}>;

export class InvalidCourseRow extends Error {
  constructor() {
    super("INVALID_PERSISTED_COURSE");
  }
}

function toDomainStatus(raw: string): CourseStatus {
  switch (raw) {
    case "draft": return "DRAFT";
    case "published": return "PUBLISHED";
    case "archived": return "ARCHIVED";
    default: throw new InvalidCourseRow();
  }
}

export function rowToCourse(row: CourseRow): Course {
  if (typeof row.course_id !== "string" ||
      typeof row.title !== "string" ||
      typeof row.publication_state !== "string" ||
      !Number.isSafeInteger(row.version) ||
      row.version < 0 ||
      !Array.isArray(row.lesson_ids) ||
      !row.lesson_ids.every(id => typeof id === "string")) {
    throw new InvalidCourseRow();
  }

  return new Course(
    row.course_id,
    row.title,
    toDomainStatus(row.publication_state),
    row.lesson_ids
  );
}

function neverStatus(_status: never): never {
  throw new InvalidCourseRow();
}

export function statusToRow(
  status: CourseSnapshot["status"]
): "draft" | "published" | "archived" {
  switch (status) {
    case "DRAFT": return "draft";
    case "PUBLISHED": return "published";
    case "ARCHIVED": return "archived";
    default: return neverStatus(status);
  }
}
~~~

**Why not put `CourseRow` in Domain?** Because column names and JSONB formats are storage mechanisms. A database schema change should not mean the business definition of Course has to change.

In real code, `row.lesson_ids` should be decoded from untrusted runtime data; if a driver returns a JSON string instead of an array, the adapter must parse it according to the driver's contract. The `Course` constructor continues to check empty IDs, duplicates, and invariants regardless of whether the row went through the mapper.

## 12. SQL Repository Implementation and Optimistic Concurrency

~~~typescript
// adapters/persistence/SqlCourseRepository.ts
import {
  CourseRepository,
  LoadedCourse,
  SaveCourseOutcome
} from "../../application/ports/CourseRepository";
import { Course } from "../../domain/Course";
import {
  CourseRow, rowToCourse, statusToRow
} from "./CourseRowMapper";

interface DatabaseClient {
  oneOrNone<T>(
    statement: string,
    values: readonly unknown[]
  ): Promise<T | null>;

  execute(
    statement: string,
    values: readonly unknown[]
  ): Promise<{ rowCount: number }>;
}

export class SqlCourseRepository implements CourseRepository {
  constructor(private readonly db: DatabaseClient) {}

  async findById(courseId: string): Promise<LoadedCourse | null> {
    const row = await this.db.oneOrNone<CourseRow>(
      "SELECT course_id, title, publication_state, " +
      "lesson_ids, version FROM courses WHERE course_id = $1",
      [courseId]
    );

    if (!row) return null;
    return {
      course: rowToCourse(row),
      version: row.version
    };
  }

  async save(
    course: Course,
    expectedVersion: number
  ): Promise<SaveCourseOutcome> {
    const value = course.snapshot();

    const result = await this.db.execute(
      "UPDATE courses " +
      "SET title = $2, publication_state = $3, lesson_ids = $4::jsonb, " +
      "version = version + 1 " +
      "WHERE course_id = $1 AND version = $5",
      [
        value.id,
        value.title,
        statusToRow(value.status),
        JSON.stringify(value.lessonIds),
        expectedVersion
      ]
    );

    return result.rowCount === 1
      ? "SAVED"
      : "VERSION_CONFLICT";
  }
}
~~~

In the example, `save()` is a conditional update; if the record does not exist or the version differs, no rows are updated. The port convention merges these cases into `VERSION_CONFLICT` after a Course has been loaded; a system that needs to distinguish "deleted" from "conflicted" should add a separate outcome or an appropriately guarded verification step.

Important technical details:

- Queries use **parameters** instead of concatenating IDs into SQL strings.
- `rowToCourse()` converts the schema to an Entity; it never returns an ORM model or DB row to the Use Case.
- `statusToRow()` enumerates all statuses with an exhaustive `never` check; new enum values cannot silently fall through to archived.
- `version = version + 1 WHERE version = expectedVersion` prevents overwriting stale snapshots under normal contention.
- The illustrative SQL assumes `lesson_ids` is a JSONB array and `DatabaseClient` returns `rowCount`. Actual syntax depends on the database/driver.

**Not every repository only needs a single UPDATE.** If an aggregate is persisted across multiple tables, a transaction is needed to protect the consistency of the entire aggregate. Other operations such as publishing and writing an outbox event may require a Unit of Work/transaction port to commit together.

### Version Conflicts Do Not Automatically Solve Every Race

When two requests both load version 8, the first saves as version 9, and the second receives `VERSION_CONFLICT`. That is a signal to reload and reconcile; **do not blindly auto-retry every Use Case**, because the external provider may have already been called and domain rules must be re-evaluated.

## 13. Gateway Adapter Translating Provider DTOs into Domain Outcomes

Suppose a moderation provider has its own response format:

~~~json
{
  "review_id": "rev-704",
  "decision": "allow"
}
~~~

In the example, the provider has three codes:

| Provider decision | Port decision | Confirmed assumed meaning |
| --- | --- | --- |
| `allow` | `APPROVED` | Allow publication |
| `block` | `REJECTED` | Content failed review |
| `human_queue` | `MANUAL_REVIEW` | Pending manual review |

**Do not assume a real provider uses these exact codes.** The adapter must be based on the actual contract and monitor external version changes.

~~~typescript
// adapters/moderation/ReviewProviderTranslator.ts
import {
  ContentReviewDecision,
  CourseReviewMaterial
} from "../../domain/Course";

export type ReviewProviderRequest = Readonly<{
  external_course_key: string;
  text_to_review: string;
  lesson_identifiers: readonly string[];
}>;

export function toProviderRequest(
  material: CourseReviewMaterial
): ReviewProviderRequest {
  return {
    external_course_key: material.courseId,
    text_to_review: material.title,
    lesson_identifiers: material.lessonIds
  };
}

export class ProviderContractError extends Error {
  constructor() {
    super("UNSUPPORTED_MODERATION_PROVIDER_RESPONSE");
  }
}

export function fromProviderResponse(
  value: unknown
): ContentReviewDecision {
  if (value === null || typeof value !== "object" ||
      Array.isArray(value)) {
    throw new ProviderContractError();
  }

  const dto = value as Record<string, unknown>;
  if (typeof dto.review_id !== "string" ||
      !dto.review_id.trim()) {
    throw new ProviderContractError();
  }

  switch (dto.decision) {
    case "allow": return "APPROVED";
    case "block": return "REJECTED";
    case "human_queue": return "MANUAL_REVIEW";
    default: throw new ProviderContractError();
  }
}
~~~

The translator guarantees **results meaningful to the application**, without passing `ProviderHttpResponse` or ambiguous statuses into the Use Case.

### Concrete HTTP/SDK Calling Adapter

~~~typescript
// adapters/moderation/HttpContentReviewGateway.ts
import {
  ContentReviewGateway
} from "../../application/ports/ContentReviewGateway";
import {
  ContentReviewDecision,
  CourseReviewMaterial
} from "../../domain/Course";
import {
  ReviewProviderRequest,
  toProviderRequest,
  fromProviderResponse
} from "./ReviewProviderTranslator";

interface ReviewProviderClient {
  review(
    input: ReviewProviderRequest
  ): Promise<unknown>;
}

export class HttpContentReviewGateway implements ContentReviewGateway {
  constructor(private readonly client: ReviewProviderClient) {}

  async checkForPublication(
    material: CourseReviewMaterial
  ): Promise<ContentReviewDecision> {
    const externalRequest = toProviderRequest(material);
    const response = await this.client.review(externalRequest);
    return fromProviderResponse(response);
  }
}
~~~

Like the Repository, **the outer Gateway implementation knows both the inner contract and the outer protocol/provider**. The Use Case does not import `ReviewProviderClient`.

Network errors can be wrapped by the adapter into `ReviewGatewayUnavailable` or kept as an appropriate technical error; they should not be automatically turned into `REJECTED`. If the provider caches review results by content version, the port should express the **snapshot/version** requirement so a decision for an older document version is not reused for a modified Course.

## 14. Composition Root Wiring Adapters Together

Once ports and implementations are defined, the outermost layer is responsible for creating objects and wiring them together:

~~~typescript
// main/compositionRoot.ts — illustrative code
import { PublishCourse } from "../application/PublishCourse";
import { SqlCourseRepository } from "../adapters/persistence/SqlCourseRepository";
import { HttpContentReviewGateway } from "../adapters/moderation/HttpContentReviewGateway";

// Factories are startup details, not domain code.
const sqlClient = createDatabaseClient(configuration.database);
const providerClient = createReviewProviderClient(configuration.moderation);

const courses = new SqlCourseRepository(sqlClient);
const review = new HttpContentReviewGateway(providerClient);

const publishCourse = new PublishCourse(courses, review);
registerPublishRoute(httpRouter, publishCourse);
~~~

`createDatabaseClient`, `createReviewProviderClient`, `registerPublishRoute`, and `configuration` are placeholders for real bootstrap logic, not standalone runnable TypeScript definitions.

**The Composition Root is allowed to know details** to configure Dependency Injection. Having a constructor dependency does not force the application to depend on a specific technology.

You can swap `SqlCourseRepository` with a file/in-memory implementation or `HttpContentReviewGateway` with a sandbox gateway for testing without modifying the Use Case code.

## 15. Repository Does Not Mean Every Query Must Load an Aggregate

A common mistake is designing a Repository with dozens of methods to serve every reporting screen:

~~~typescript
interface OvergrownCourseRepository {
  findById(id: string): Promise<Course | null>;
  listHomePageCards(): Promise<Course[]>;
  listTopTenCoursesWithTeachers(): Promise<Course[]>;
  exportMonthlyRevenue(): Promise<Course[]>;
  getDashboards(): Promise<Course[]>;
  // ...many queries that do not need the full aggregate
}
~~~

A course listing page usually only needs ID, title, short description, price, and learner count. Loading an aggregate with all lessons, relations, invariants, and version just to render a card can incur unnecessary cost.

When appropriate, define a separate **query/read port**:

~~~typescript
// application/queries/CourseCatalogReader.ts
export type CourseCard = Readonly<{
  courseId: string;
  title: string;
  enrolledCount: number;
}>;

export interface CourseCatalogReader {
  listPublished(
    offset: number,
    limit: number
  ): Promise<ReadonlyArray<CourseCard>>;
}
~~~

The difference:

- `CourseRepository` serves **loading/persisting aggregates** to enforce policies and protect invariants.
- `CourseCatalogReader` serves **projections optimized for reading**.

This is a form of separating queries from update operations; **full CQRS**, event sourcing, or two databases are not required. The read adapter can run SQL projections against the same database.

### Choose by Purpose, Not by Table Name

A revenue statistics API might need `RevenueReportReader` returning aggregated figures; forcing it into `CourseRepository.getRevenue()` dilutes business boundaries. Conversely, a Use Case that modifies a Course needs a real aggregate, and must not update a reporting table DTO directly while bypassing invariants.

## 16. Transactions and Aggregate Boundaries

A Repository abstraction does not mean the database automatically makes every operation atomic. You must define the **unit of consistency**.

For example, saving a Course whose lessons span multiple tables:

~~~text
BEGIN TRANSACTION
  UPDATE courses SET status = ...
  UPDATE course_lessons SET ...
  INSERT INTO domain_event_outbox ...
COMMIT
~~~

If this is a single business operation, it may need to commit together. A Repository implementation can ensure a transaction for saving its own aggregate; if multiple repositories or an outbox participate, a **Unit of Work / Transaction Boundary** expressed by the inner layer and implemented by an adapter may be needed.

Do not pass `Prisma.TransactionClient`, `SQLConnection`, or `DbContext` into the Use Case just so it can call `begin/commit`. Define **the atomic capability the Use Case needs**, for example:

~~~typescript
export interface CoursePublicationCommitter {
  // An atomic business operation:
  // save Course if version matches and write event to outbox.
  commitPublishedCourse(
    course: Course,
    expectedVersion: number,
    event: CoursePublished
  ): Promise<"SAVED" | "VERSION_CONFLICT">;
}
~~~

This is a **specialized port for a transaction/workflow**, not a replacement for every Repository. The Use Case can use it when Course and event must be synchronized, rather than trying to span an SQL transaction across the moderation API.

**Caution:** there is no shared transaction between the database and the HTTP provider in the example. Reviewing content externally and then saving the Course can fail to save after the provider has already recorded a review. If the provider has significant side effects, idempotency and a reconciliation strategy are required; do not assume a DB rollback cancels the provider call.

## 17. Gateways with Side Effects: Timeouts, Idempotency, and Outbox

A Gateway may only read or may request side effects. These two kinds require different contracts.

**Read/evaluation Gateway:** `ContentReviewGateway.checkForPublication()` returns a review decision. It can still time out or return an unrecognized status.

**Gateway with side effects:** `PaymentGateway.capture()`, `EmailGateway.sendConfirmation()`, `SearchIndexGateway.upsert()`, and `MessagePublisher.publish()` can cause external changes.

If a Use Case does:

~~~typescript
await paymentGateway.capture(paymentId, amount);
await orderRepository.save(order);
~~~

and `save()` fails, the payment **may have already been captured**. Reversing the order creates the case where the Order is saved but charging fails.

Such operations require explicit design:

- Stable **idempotency key** for the same intent on retry.
- `SUCCEEDED/DECLINED/PENDING/UNKNOWN` outcomes reflecting real semantics; do not collapse every exception into `DECLINED`.
- **Outbox** when notifications/events must be emitted after a durable commit.
- **Saga/compensation** when multiple systems have states that cannot roll back together.
- Retry limits, backoff, timeouts, and reconciliation by request ID.
- Do not promise "exactly once" merely because a queue exists; consumers/providers need proper deduplication mechanisms.

Example payment gateway aligned with business needs:

~~~typescript
export type CaptureResult =
  | Readonly<{ kind: "CAPTURED"; providerReference: string }>
  | Readonly<{ kind: "DECLINED"; reason: "INSUFFICIENT_FUNDS" | "OTHER" }>
  | Readonly<{ kind: "PENDING"; providerReference: string }>;

export interface PaymentCaptureGateway {
  capture(input: Readonly<{
    paymentId: string;
    idempotencyKey: string;
    amountMinor: number;
    currency: "VND" | "USD";
  }>): Promise<CaptureResult>;
}
~~~

The port only describes **outcomes the Use Case must distinguish**, without mirroring the entire SDK. A timeout after the call may represent an unknown outcome, requiring a status lookup at the provider by idempotency key rather than blindly issuing a new capture.

## 18. Naming and Method Design

Use names that express **domain objects** or **required capabilities**.

| Good need-driven name | Name signaling technology coupling | Reason |
| --- | --- | --- |
| `CourseRepository.findById(id)` | `CourseDao.selectByPrimaryKey(id)` in application | Repository speaks in terms of aggregates |
| `CourseRepository.save(course, version)` | `updateCourseTable(row)` in Use Case | Row details belong to the adapter |
| `ContentReviewGateway.checkForPublication(material)` | `postReviewJson(url, body)` | Domain language, not HTTP |
| `PaymentCaptureGateway.capture(command)` | `stripe.charges.create(params)` | Not tied to a vendor |
| `CourseCatalogReader.listPublished(page)` | `db.executeRawSql(query)` | Query port aligned with reading intent |
| `NotificationGateway.sendEnrollmentConfirmed(event)` | `smtp.sendMail(rawMessage)` | Use Case does not know SMTP protocol |

It is not that `DAO` is always wrong or `Repository` is always right. A DAO inside infrastructure can be appropriate if it is an internal adapter API. The mistake happens when **policy code is forced to know the vocabulary or specific types of the storage mechanism**.

### Interface Segregation for Ports

If a Use Case only needs `findById`, it should not be forced to receive a 40-method interface with unrelated dependencies. Narrow ports make it easier to:

- Test with fakes.
- Swap implementations per capability.
- Limit cascading changes.
- Spot when a Use Case is pulling in too many responsibilities beyond its goal.

However, splitting into hundreds of single-method interfaces is not automatically better. Maintain **cohesion by business capability** and a navigable structure.

## 19. Caching, Performance, and N+1 Must Not Leak Implementation

A Repository hides storage technology, but it does not eliminate performance issues:

- A Use Case loading each Lesson inside a loop can cause N+1 queries.
- Loading an entire large aggregate just to read a course title wastes time and memory.
- Caching fast-changing data without an invalidation policy can return stale state.
- Long transactions spanning external operations can hold resource locks unnecessarily.
- Unbounded Gateway retries can amplify load and trigger duplicate side effects.

Appropriate approaches:

1. Design query methods around **intended usage** (such as batch loading or projections) without putting SQL into the signature.
2. Use dedicated query/read ports for reports or large lists.
3. State expected consistency clearly: strong for invariant-protecting writes, eventual for read models when acceptable.
4. Keep caching, pagination, timeouts, and batching inside the adapter or in inner contracts when they affect result semantics.
5. Measure with integration/performance tests instead of building a generic Repository stuffed with ORM options.

**Dependency Inversion does not mean hiding all performance concerns.** A Use Case can express "need to batch-read 100 courses" or "need the latest snapshot"; the port expresses that need without revealing the execution tool.

## 20. Testing Use Cases with Fake Repositories and Fake Gateways

Separating Repository and Gateway allows testing **decision flows** without PostgreSQL or an HTTP provider.

### 20.1. Reusable Fixture Across Tests

~~~typescript
// tests/PublishCourse.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import { Course } from "../domain/Course";
import { PublishCourse } from "../application/PublishCourse";
import {
  CourseRepository
} from "../application/ports/CourseRepository";
import {
  ContentReviewGateway
} from "../application/ports/ContentReviewGateway";

function fixture(
  course: Course | null,
  reviewDecision: "APPROVED" | "REJECTED" | "MANUAL_REVIEW"
) {
  const calls: string[] = [];
  const repository: CourseRepository = {
    findById: async () => {
      calls.push("find");
      return course === null ? null : { course, version: 7 };
    },
    save: async () => {
      calls.push("save");
      return "SAVED";
    }
  };

  const review: ContentReviewGateway = {
    checkForPublication: async () => {
      calls.push("review");
      return reviewDecision;
    }
  };

  return {
    useCase: new PublishCourse(repository, review),
    calls
  };
}
~~~

### 20.2. Do Not Call Gateway or Write When Course Is Not Ready

~~~typescript
test("course without lessons stops before moderation I/O", async () => {
  const course = new Course("c1", "Architecture", "DRAFT", []);
  const { useCase, calls } = fixture(course, "APPROVED");

  const result = await useCase.execute({ courseId: "c1" });

  assert.deepEqual(result, {
    kind: "REJECTED",
    reason: "COURSE_HAS_NO_LESSONS"
  });
  assert.deepEqual(calls, ["find"]);
});
~~~

The test proves the Use Case checks Domain readiness before calling the provider, avoiding unnecessary calls or moderation charges.

### 20.3. Gateway Rejects: Absolutely Do Not Save

~~~typescript
test("rejected review does not save Course", async () => {
  const course = new Course(
    "c1", "Architecture", "DRAFT", ["lesson-1"]
  );
  const { useCase, calls } = fixture(course, "REJECTED");

  const result = await useCase.execute({ courseId: "c1" });

  assert.deepEqual(result, {
    kind: "REJECTED",
    reason: "CONTENT_REJECTED"
  });
  assert.deepEqual(calls, ["find", "review"]);
  assert.equal(course.snapshot().status, "DRAFT");
});
~~~

### 20.4. Success: Read, Moderate, Save in the Right Order

~~~typescript
test("only APPROVED review saves PUBLISHED Course", async () => {
  const course = new Course(
    "c1", "Architecture", "DRAFT", ["lesson-1"]
  );
  const { useCase, calls } = fixture(course, "APPROVED");

  const result = await useCase.execute({ courseId: "c1" });

  assert.deepEqual(result, { kind: "PUBLISHED" });
  assert.deepEqual(calls, ["find", "review", "save"]);
  assert.equal(course.snapshot().status, "PUBLISHED");
});
~~~

Here the fake Repository does not simulate a real commit. The test verifies orchestration; it does **not** prove that SQL transactions or version conflicts are handled correctly in production.

### 20.5. Version Conflict: Do Not Report Success

~~~typescript
test("version conflict is returned clearly even after passing review", async () => {
  const course = new Course(
    "c1", "Architecture", "DRAFT", ["lesson-1"]
  );

  const repository: CourseRepository = {
    findById: async () => ({ course, version: 7 }),
    save: async () => "VERSION_CONFLICT"
  };

  const review: ContentReviewGateway = {
    checkForPublication: async () => "APPROVED"
  };

  const result = await new PublishCourse(
    repository, review
  ).execute({ courseId: "c1" });

  assert.deepEqual(result, {
    kind: "REJECTED",
    reason: "VERSION_CONFLICT"
  });
});
~~~

An important note: the `course` object in the fake still holds `PUBLISHED` state after `publish()`, yet **that does not prove durable data was written**. On a conflict, do not treat that object as a committed snapshot; reload the aggregate from the Repository before continuing.

## 21. Integration and Contract Tests for Implementations

Use Case unit tests with fakes only verify application behavior. Other tests are needed for each adapter.

### Repository Integration Tests

Verify against a test database or transaction fixture:

- Valid rows map to the right `Course`, including status and lesson list.
- Invalid rows are rejected; never fabricate a Course with an invalid state.
- `save(course, expectedVersion)` updates only if the version matches.
- Two requests using the same version: at most one succeeds.
- When an aggregate spans multiple tables, all changes commit or roll back consistently.
- Important unique constraints and foreign keys are enforced on write.
- New enum/JSON/schema mappings do not corrupt legacy data.

A behavioral contract test template:

~~~typescript
async function assertRepositoryVersionContract(
  repository: CourseRepository,
  seededId: string
) {
  const first = await repository.findById(seededId);
  const second = await repository.findById(seededId);

  assert.ok(first);
  assert.ok(second);

  first.course.publish("APPROVED");
  assert.equal(
    await repository.save(first.course, first.version),
    "SAVED"
  );

  second.course.publish("APPROVED");
  assert.equal(
    await repository.save(second.course, second.version),
    "VERSION_CONFLICT"
  );
}
~~~

*Test assumptions:* the Course has been seeded in `DRAFT` with at least one lesson, and the test runs in an isolated storage environment. Never run this function ad hoc against production.

### Gateway Contract/Integration Tests

Verify:

- The adapter maps all three provider-defined decisions.
- Unknown statuses or malformed JSON **never** turn into `APPROVED`.
- Timeouts/network errors are handled according to contract; never merged with `REJECTED`.
- Payloads sent to the provider have the right units/format and respect data privacy.
- Idempotency/retries when the provider has side effects use stable request keys.
- New provider contracts are verified with fixtures/sandboxes as appropriate.

~~~typescript
// tests/ReviewProviderTranslator.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import {
  fromProviderResponse,
  ProviderContractError
} from "../adapters/moderation/ReviewProviderTranslator";

test("allow code is translated to APPROVED", () => {
  assert.equal(
    fromProviderResponse({
      review_id: "rev-1",
      decision: "allow"
    }),
    "APPROVED"
  );
});

test("unknown code must not be interpreted as APPROVED", () => {
  assert.throws(
    () => fromProviderResponse({
      review_id: "rev-2",
      decision: "maybe"
    }),
    ProviderContractError
  );
});
~~~

### Architecture Tests

Prevent wrong-direction imports:

~~~text
domain/
  allowed: domain/
  forbidden: application/, adapters/, orm/, http/, sdk/

application/
  allowed: application/, domain/
  forbidden: adapters/, orm/, http/, sdk/

adapters/
  allowed: application/, domain/, adapter-local dependencies

main/
  allowed: application/, domain/, adapters/, frameworks/
~~~

You can use linters or dependency-checking tools suitable for your stack. Naming a file `Repository` does not automatically prove the import direction is correct.

## 22. Common Misconceptions and Anti-Patterns

| Design smell | Why it is dangerous | Fix direction |
| --- | --- | --- |
| Entity directly calls SQL or SDK | Domain coupled to infrastructure, violates Dependency Rule | Call through Use Case and appropriate port |
| Use Case receives `PrismaClient` | Workflow locked to ORM | Receive a narrow Repository abstraction |
| Repository returns raw ORM row | Leaks database schema, proxies/lazy loading | Mapper in persistence adapter, return inner Entity/contract |
| Generic Repository has every filter/include/raw SQL | Port mirrors ORM instead of business logic | Split aggregate repo and need-based query port |
| Repository allows modifying child Entity outside Aggregate Root | Breaks aggregate boundary invariants | Persist/modify via root or redesign aggregate |
| Gateway is just an HTTP wrapper `post(url, body)` | Use Case still knows provider contract | Define methods by domain capability |
| Gateway returns raw SDK response | Leaks provider-dependent enums/exceptions | Translator/anti-corruption adapter |
| Provider timeout mapped to business rejection | Reports wrong status, triggers bad retries | Distinguish unknown outcome from rejection |
| Return `null` on DB error | Confuses not found with unreachable | Typed errors/explicit error outcomes |
| Save without protecting concurrent updates | Lost updates, overwritten states | Expected version/appropriate transaction |
| Send email before committing Course | Success notification sent even if DB fails | Outbox or post-commit workflow |
| Port placed in infrastructure and imported by application | Wrong dependency direction | Interface owned by consumer, implemented by adapter |
| Creating a Repository for every table | Fragments aggregates, couples to schema | Repositories by aggregate/required operation |
| Every read must return a full aggregate | N+1 and heavy graph loading | Query/read ports returning projections |
| Overly simple fake repository assumed to prove transactions | Tests miss races/constraints | Integration and concurrency tests |

## 23. Repository/Gateway Design Checklist

Before completing a Use Case that depends on external data, check:

- [ ] Can explain **which domain object the Repository works with**, usually by Aggregate Root.
- [ ] Can explain **which capability the Gateway provides** that the Use Case needs.
- [ ] Interfaces are defined in inner layers according to consumer needs, not mirroring SDK/ORM.
- [ ] Use Case does not import SQL rows, HTTP responses, provider DTOs, or framework concrete types.
- [ ] Adapters translate external data into types and outcomes meaningful to the Use Case.
- [ ] `findById` distinguishes not found from storage errors; `save` has a clear result/contract.
- [ ] Domain Entity still protects invariants and does not expose arbitrary public state mutation.
- [ ] Transactions/aggregates/versions are defined according to consistency requirements.
- [ ] Technical errors, rejections, and unknown outcomes are not mixed together.
- [ ] For Gateways with side effects, idempotency, retries, and outbox/compensation are addressed.
- [ ] Query ports/projections exist if screens do not need the entire aggregate.
- [ ] Mappers prevent new provider enums from entering the domain as fake valid values.
- [ ] Fake tests exist for Use Cases and integration/contract tests exist for critical adapters.
- [ ] Composition root wires implementations; core code never instantiates ORM/SDK directly.
- [ ] Architecture tests or lint rules block wrong-direction imports.

## 24. Applied Scenarios

**A.** A Use Case needs to load a Course by ID, call `course.publish()`, and then save. Which interface is more appropriate: `CourseRepository` or `HttpGateway.post(url, body)`?

*Answer:* `CourseRepository`, because the Use Case needs to access and persist an aggregate without knowing URLs or storage details.

**B.** The system must call a moderation service returning `{ "decision": "human_queue" }`. Should the Use Case import the provider DTO and parse it itself?

*Answer:* No. The Gateway adapter should translate it to `MANUAL_REVIEW` per contract so the Use Case only sees a meaningful decision. If the provider changes statuses, the adapter must detect it explicitly.

**C.** Can a Repository implementation use the HTTP API of a CRM system?

*Answer:* Yes. A Repository is identified by **the domain-object abstraction**, not by whether its implementation uses SQL or HTTP. However, you must consider consistency, identity, and the contract of the remote data source.

**D.** A `CourseRepository` has 50 dashboard statistics methods, many returning full `Course` Aggregates. Should it be split?

*Hint:* Review responsibilities. Read-only queries can move into `CourseCatalogReader` or report query ports returning projections; the Repository keeps the set of operations needed for the aggregate.

**E.** Two requests load Course version 3 and both publish. One saves successfully, the second gets a conflict. Should you automatically retry the provider review part with a new request ID?

*Answer:* Not by default. You need to reload, check whether the Course is already published, determine whether the review applies to the new snapshot, and only retry according to the provider's contract/idempotency rules.

**F.** A Use Case instantiates `new PrismaClient()` in its constructor, but all its methods return Domain objects. Does this follow the Dependency Rule?

*Answer:* No. The Use Case still depends on the concrete ORM. Move the implementation out to an adapter/composition root and inject an inner interface.

**G.** A payment Gateway times out on a capture request. Should you return `DECLINED` and let the client pay again?

*Answer:* No. The capture might have succeeded. You need a status-lookup/idempotency mechanism and an appropriate undetermined outcome; never create a new transaction unconditionally.

**H.** If `CourseRepository.save()` has committed but sending the email fails, should you return "course not published"?

*Answer:* No, if the Course data has committed. Separate the durable publication result from notification delivery status; use an outbox/worker and appropriate retries.

**I.** Must the `CourseRepository` interface reside in `domain/` rather than `application/`?

*Answer:* No. Multiple valid layouts exist. What matters is that the interface is owned by the inner layer according to policy needs, and outer adapters depend on that interface.

**J.** A screen needs 20 `CourseCard` items, but the Repository always loads the Lessons, Enrollments, and Payments for every Course. How can this be improved?

*Answer:* Consider a read/query port with projections, pagination/batching, and tailored queries. Do not force every read requirement to load the full Aggregate.

## 25. Conclusion

**Repository** and **Gateway** both help invert dependencies, though they emphasize different responsibilities:

- **Repository** provides an abstraction for **accessing/persisting domain objects**, usually tied to an Aggregate Root and Entity lifecycle consistency needs.
- **Gateway** provides an abstraction for **interacting with external capabilities/systems**, returning results in the language the Use Case needs.
- **Both interfaces** should be owned by the inner layers according to consumer needs; implementations belong in persistence/integration adapters and are wired in the composition root.
- **Repository implementations** convert ORM/SQL rows into Entities and safeguard mappings, versions, transactions, and unique constraints per contract.
- **Gateway implementations** convert provider DTOs/enums/errors into business outcomes, controlling timeouts, retries, and idempotency when needed.
- **Query/read ports** can return projections to avoid using aggregates for every screen.
- **Testing** separates Use Case orchestration from adapter correctness while protecting the Dependency Rule with import rules.

Before creating an interface, ask yourself: **"Does the Use Case need a collection of domain objects that can be accessed/persisted, or does it need a capability from an external system?"** Answering that question clearly—and letting the consumer own the contract—ensures Repositories and Gateways genuinely isolate change rather than merely renaming an ORM or SDK.
