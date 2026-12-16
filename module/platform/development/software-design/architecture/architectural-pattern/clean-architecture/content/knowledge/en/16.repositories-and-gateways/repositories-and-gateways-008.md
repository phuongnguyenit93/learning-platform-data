# Avoiding Overly Broad Generic Repositories and Copying the Entire ORM API

**Repositories** let Use Cases access and persist domain objects without knowing SQL, ORMs, or table layouts. However, merely creating an interface named `IRepository<T>` does not achieve Dependency Inversion. If that interface exposes the ORM's entire `where`, `include`, `orderBy`, `transaction`, and `executeRaw`, the core still has to speak the storage technology's language—the technology has just been renamed.

This lesson examines two related design smells:

1. **Overly broad Generic Repository:** a "one-size-fits-all Entity" CRUD contract bloats into dozens of methods or options that most Use Cases never need.
2. **ORM API leakage:** a Repository copies nearly the entire API of Prisma, TypeORM, Hibernate, Entity Framework, or another query builder; switching databases/ORMs still forces modifying Application.

The destination is not "banning generics", but **designing abstractions tailored to needs and business invariants**. For state-mutating commands, Repositories usually center on **Aggregate Roots**; for list queries or reports, a **read/query port** returning projections can fit better. SQL/ORM, mappers, technical transactions, and query optimizations remain inside adapters.

This lesson belongs to the **Repositories and Gateways** chapter in the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE` module. Following the module's objective, learners apply Clean Architecture to separate business policy from the UI, database, and frameworks under the **Dependency Rule**; design Entities, Use Cases, boundaries, adapters, composition roots, and dependency tests to refactor toward an easier-to-change system.

**Learning objectives:** spot overly general abstractions, recognize signs of ORM mirroring, design narrow ports per Use Case, preserve Aggregate invariants, separate read/write needs, determine where transactions belong, and test both contracts and dependency direction.

## 1. An "Abstract" Interface Can Still Leak the ORM

Consider a training platform with Use Cases: publish course, change title, cancel enrollment, review lesson, and display course catalog.

The development team wants to avoid importing the ORM directly, so they create:

~~~typescript
// ANTI-EXAMPLE: not a good port for application.
interface UniversalRepository<T> {
  findMany(options: {
    where?: unknown;
    include?: unknown;
    orderBy?: unknown;
    skip?: number;
    take?: number;
  }): Promise<T[]>;

  findFirst(options: unknown): Promise<T | null>;
  create(data: Partial<T>): Promise<T>;
  update(where: unknown, data: Partial<T>): Promise<T>;
  upsert(options: unknown): Promise<T>;
  deleteMany(where: unknown): Promise<number>;
  executeRaw(sql: string, params: unknown[]): Promise<unknown>;
  transaction<R>(work: (tx: unknown) => Promise<R>): Promise<R>;
}
~~~

This class is named "Repository", yet Use Cases still have to build `where/include/orderBy`, decide when to use `skip/take`, pass `Partial<T>`, and understand ORM transaction concepts.

**Consequence:** when the ORM changes filter or eager-loading syntax, many Use Cases break. When an Aggregate has rules forbidding arbitrary status edits, `update(where, Partial<T>)` opens a backdoor bypassing the Domain Entity.

An abstraction has value only when it **hides details outside the consumer's responsibility** while preserving the guarantees the consumer actually needs.

## 2. Distinguishing Three Issues: Generics, CRUD, and ORM Leakage

These three phenomena often appear together, yet they are not identical.

| Phenomenon | Meaning | Is it always wrong? |
| --- | --- | --- |
| **Generic repository** | Uses generic types to express common operations across multiple object types | No; can be reasonable if the contract is narrow and genuinely shares semantics |
| **CRUD repository** | Defines create/read/update/delete operations | No; fits some simple data-centric applications |
| **Copying ORM API** | Exposes queries, lazy loading, transaction tokens, or ORM types in core ports | Usually a boundary-violation smell in Clean Architecture |
| **Aggregate-oriented Repository** | Focuses on accessing and saving an Aggregate Root with clear invariants/concurrency | Usually helpful for behavior-rich domains |
| **Query/read port** | Returns DTOs/projections tailored to a specific reading goal | Appropriate when full Aggregates do not need loading |

A `Repository<T>` with only `getById(id)` and `save(entity)` can suffice for a small app. Trouble starts when trying to force **every query style and every business mutation** through the same set of methods, or when outer-layer types pierce the interface.

### Generics Do Not Automatically Create Meaningful Reuse

Two Repositories both having `findById()` do not necessarily share the same contract. For example:

- `CourseRepository.findById()` needs to reconstitute the full Course Aggregate and version to check publishability.
- `EnrollmentRepository.findById()` may need scoping to the owning learner and status.
- `PaymentRepository.findById()` may have different security rules, sensitive data handling, consistency, and error-recovery needs.

If a generic abstraction hides those differences, "code reuse" can degrade correctness. **Good reuse is reusing matching semantics**, not merely sharing method names.

## 3. How Copying the Entire ORM API Creates Fake Dependency Inversion

Look at an interface defined in `application/ports` whose parameters use Prisma types:

~~~typescript
// ANTI-EXAMPLE: application imports ORM-owned types.
import type { Prisma } from "@prisma/client";

export interface CourseRepository {
  findMany(
    args: Prisma.CourseFindManyArgs
  ): Promise<Prisma.CourseGetPayload<Prisma.CourseDefaultArgs>[]>;

  update(
    args: Prisma.CourseUpdateArgs
  ): Promise<unknown>;
}
~~~

Even though the implementation is injected via constructor, **application source code still depends on the ORM package**. Changing a decorator, relation schema, or technical enum can ripple straight into Use Cases.

Another form imports no ORM types yet copies the exact concept:

~~~typescript
// STILL SUSPECT: no Prisma import, yet mirrors its API.
interface CourseRepository {
  findMany(args: {
    select?: Record<string, boolean>;
    include?: Record<string, boolean>;
    where?: Record<string, unknown>;
    orderBy?: Record<string, "asc" | "desc">;
  }): Promise<unknown[]>;
}
~~~

Type names changed, yet the consumer still **builds queries the ORM's way**. This is *semantic leakage*: conceptual coupling remains even without direct imports.

**Litmus test:** if swapping Prisma for plain SQL, MongoDB, or an external service forces rewriting lots of `where/include` in Use Cases, the port does not isolate technology effectively.

## 4. Dependency Rule: Who May Know Which Models and APIs?

~~~mermaid
flowchart TB
    UI["HTTP / CLI Controller"] --> UC["Use Case"]
    UC --> ENT["Course Aggregate<br/>Domain"]
    UC --> PORT["CourseRepository port<br/>Application"]
    UC --> READ["CourseCatalogReader port<br/>Application"]
    SQL["SQL / ORM Adapter"] --> PORT
    SQL --> ENT
    QUERY["Catalog Query Adapter"] --> READ
    ROOT["Composition Root"] --> UC
    ROOT --> SQL
    ROOT --> QUERY
~~~

Arrows represent **source-code dependencies**. When a Use Case calls `CourseRepository.save()`, the implementation may run SQL at runtime; this does not permit the Use Case to import `PrismaClient`.

Role division:

- **Domain:** holds Entities, Value Objects, invariants, and behaviors like `Course.publish()`.
- **Application:** holds Use Cases and need-driven ports (e.g., `findOwnedById`, `saveIfVersionMatches`).
- **Persistence adapter:** knows tables, ORMs, schemas, technical transactions, and row <-> Aggregate mappers.
- **Read adapter:** optimizes projections and list queries per read contract.
- **Composition root:** instantiates adapters and injects implementations into Use Cases.
- **HTTP adapter:** converts requests to inputs, outputs to responses; never edits Course directly.

Every Repository interface does not have to live in an `application` directory. Some DDD models place Repository abstractions near Aggregates in `domain`. What matters is that **the interface belongs to the policy side using it and contains no adapter technology types**.

## 5. Starting from Use Cases Instead of Database Tables

Before designing interfaces, describe **the job the user wants to accomplish**.

Example two goals:

**Use Case A — Publish a course owned by an administrator.**

- Receives `courseId` and authenticated `actorId`.
- Loads the Course with all data needed to check readiness.
- Entity guarantees Course is `DRAFT` and has at least one lesson.
- Saves new state without overwriting if version changed.

**Use Case B — Discover published courses.**

- Receives keyword, category, result limit, and cursor.
- Returns card list: ID, title, level, without loading every Lesson.
- Paginates stably and excludes unpublished courses.

Both Use Cases talk about "Course", yet **they should not share the same data and consistency requirements**.

| Goal | Data needed | Suitable port |
| --- | --- | --- |
| Publish course | `Course` Aggregate, version, conditional save | `CourseRepository` |
| Course catalog | Card projection, product-level filters | `CourseCatalogReader` |
| Revenue statistics | Period-aggregated figures | `RevenueReportReader` |
| Moderation history | Review events/snapshots | `CourseReviewHistoryReader` or matching port |

**Do not turn all four goals into four `findMany({ where, include })` calls on a generic Repository.** Names and contracts should reflect application needs.

## 6. Designing a Repository for an Aggregate Root

In our example, `Course` is the **Aggregate Root** managing publication status and lesson IDs. Any Use Case wanting to change status must go through `Course` behavior.

Narrow port:

~~~typescript
// application/ports/CourseRepository.ts
import { Course } from "../../domain/Course";

export type LoadedCourse = Readonly<{
  course: Course;
  version: number;
}>;

export type SaveCourseResult = "SAVED" | "VERSION_CONFLICT";

export interface CourseRepository {
  findOwnedById(
    courseId: string,
    ownerId: string
  ): Promise<LoadedCourse | null>;

  saveIfVersionMatches(
    course: Course,
    expectedVersion: number
  ): Promise<SaveCourseResult>;
}
~~~

Reasons for each method:

- `findOwnedById()` expresses **owner-scoped access**: the Use Case can return an outcome without disclosing whether someone else's Course exists.
- Returning `Course` instead of a row lets the Use Case invoke domain behavior.
- Returning `version` protects write concurrency.
- `saveIfVersionMatches()` states a **required guarantee**, not a transaction-manager API.

The port has no `include`, `where`, `orderBy`, `prismaTransaction`, or `updateMany`. That is not an arbitrary restriction: the Use Case does not need those concepts to achieve its goal.

### Access Control Still Needs Inner Policies

The `ownerId` parameter in the port does not replace authorization. The Use Case must decide **which actions an actor is permitted to perform** using a trusted identity source; the adapter ensures queries never accidentally read or write wrong resources.

For example, allowing system administrators to publish others' courses requires **an explicit authorization policy**, not merely substituting `ownerId` with `"*"` in the input.

## 7. `Course` Entity Guards Its Own Publication

~~~typescript
// domain/Course.ts
export type CourseStatus = "DRAFT" | "PUBLISHED";

export type CourseSnapshot = Readonly<{
  id: string;
  ownerId: string;
  title: string;
  status: CourseStatus;
  lessonIds: readonly string[];
}>;

export type PublicationReadiness =
  | "READY"
  | "ALREADY_PUBLISHED"
  | "NO_LESSONS";

export class Course {
  #status: CourseStatus;
  readonly #lessonIds: readonly string[];

  constructor(
    readonly id: string,
    readonly ownerId: string,
    readonly title: string,
    status: CourseStatus,
    lessonIds: readonly string[]
  ) {
    if (![id, ownerId, title].every(
      value => typeof value === "string" && value.trim().length > 0
    )) {
      throw new Error("INVALID_COURSE_DATA");
    }

    if (status !== "DRAFT" && status !== "PUBLISHED") {
      throw new Error("INVALID_COURSE_STATUS");
    }

    if (lessonIds.some(id => !id.trim()) ||
        new Set(lessonIds).size !== lessonIds.length ||
        (status === "PUBLISHED" && lessonIds.length === 0)) {
      throw new Error("INVALID_COURSE_LESSONS");
    }

    this.#status = status;
    this.#lessonIds = Object.freeze([...lessonIds]);
  }

  publicationReadiness(): PublicationReadiness {
    if (this.#status !== "DRAFT") return "ALREADY_PUBLISHED";
    if (this.#lessonIds.length === 0) return "NO_LESSONS";
    return "READY";
  }

  publish(): void {
    if (this.publicationReadiness() !== "READY") {
      throw new Error("COURSE_NOT_READY_TO_PUBLISH");
    }
    this.#status = "PUBLISHED";
  }

  snapshot(): CourseSnapshot {
    return Object.freeze({
      id: this.id,
      ownerId: this.ownerId,
      title: this.title,
      status: this.#status,
      lessonIds: Object.freeze([...this.#lessonIds])
    });
  }
}
~~~

Key observations:

- `Course.publish()` is domain behavior, not `repository.update({status:"PUBLISHED"})`.
- Lesson IDs are copied and frozen so they cannot be mutated via aliases.
- Constructor guards restored state; invalid database records cannot sneak through unchecked.
- Columns like `publication_state`, `version`, or ORM details never appear in Domain.
- `snapshot` is readable domain data, not a schema-bound row ready for direct persistence.

**Example limitations:** a real system might need richer course statuses, pre-publication moderation, domain events, and full lesson data. Expanding those policies never requires `Course` to import an ORM.

## 8. Use Case Uses Exactly the Two Methods It Needs

~~~typescript
// application/PublishCourse.ts
import { CourseRepository } from "./ports/CourseRepository";

export type PublishCourseInput = Readonly<{
  courseId: string;
  actorId: string;
}>;

export type PublishCourseResult =
  | Readonly<{ kind: "PUBLISHED"; courseId: string }>
  | Readonly<{
      kind: "REJECTED";
      reason:
        | "INVALID_INPUT"
        | "NOT_FOUND_OR_FORBIDDEN"
        | "ALREADY_PUBLISHED"
        | "NO_LESSONS"
        | "VERSION_CONFLICT";
    }>;

export class PublishCourse {
  constructor(private readonly courses: CourseRepository) {}

  async execute(
    input: PublishCourseInput
  ): Promise<PublishCourseResult> {
    if (![input.courseId, input.actorId].every(
      value => typeof value === "string" && value.trim().length > 0
    )) {
      return { kind: "REJECTED", reason: "INVALID_INPUT" };
    }

    const loaded = await this.courses.findOwnedById(
      input.courseId,
      input.actorId
    );

    if (!loaded) {
      return { kind: "REJECTED", reason: "NOT_FOUND_OR_FORBIDDEN" };
    }

    const readiness = loaded.course.publicationReadiness();

    if (readiness === "ALREADY_PUBLISHED") {
      return { kind: "REJECTED", reason: "ALREADY_PUBLISHED" };
    }

    if (readiness === "NO_LESSONS") {
      return { kind: "REJECTED", reason: "NO_LESSONS" };
    }

    // Never overwrite status directly using Partial<Course>.
    loaded.course.publish();

    const saved = await this.courses.saveIfVersionMatches(
      loaded.course,
      loaded.version
    );

    if (saved === "VERSION_CONFLICT") {
      return { kind: "REJECTED", reason: "VERSION_CONFLICT" };
    }

    return { kind: "PUBLISHED", courseId: loaded.course.id };
  }
}
~~~

This Use Case contains no `where`, `include`, or `transaction.$queryRaw`. Readers immediately see the flow: **validate input -> load scoped Aggregate -> consult domain -> transition state via domain behavior -> request versioned save**.

A `saveIfVersionMatches()` call can fail due to infrastructure faults, timeouts, or uncertain commit outcomes. Such errors must **not** be unconditionally converted into `VERSION_CONFLICT`. This is a foundational contract example; if the API needs safe retries after connection loss, add idempotency/result lookup per requirements.

### Authorization in the Example

The code assumes `actorId` comes from an authenticated principal and only owners may publish. If the business includes editor/admin roles, the Use Case must use an appropriate authorization policy; never allow clients to pass any arbitrary `actorId`.

## 9. Persistence Adapter Knows ORM or SQL; Domain Does Not

The Repository implementation is allowed to know **schemas, SQL, ORM APIs, and Domain Models**, because it sits in the outer ring.

A DB interface inside the adapter may itself use generics to reduce technical boilerplate:

~~~typescript
// adapters/persistence/SqlExecutor.ts
export interface SqlExecutor {
  oneOrNone<T>(
    statement: string,
    parameters: readonly unknown[]
  ): Promise<T | null>;

  execute(
    statement: string,
    parameters: readonly unknown[]
  ): Promise<{ rowCount: number }>;
}
~~~

**This is a generic at the technical layer**, never injected directly into the Use Case. The SQL adapter uses it to implement a domain-meaningful port. If switching query runners later, changes remain mostly inside the adapter.

### Mapper: Row -> Aggregate

~~~typescript
// adapters/persistence/courseRowMapper.ts
import { Course, CourseStatus } from "../../domain/Course";

export type CourseRow = Readonly<{
  course_id: string;
  owner_id: string;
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

function toDomainStatus(value: string): CourseStatus {
  switch (value) {
    case "draft": return "DRAFT";
    case "published": return "PUBLISHED";
    default: throw new InvalidCourseRow();
  }
}

export function toCourse(row: CourseRow): Course {
  if (!Number.isSafeInteger(row.version) || row.version < 0 ||
      typeof row.course_id !== "string" ||
      typeof row.owner_id !== "string" ||
      typeof row.title !== "string" ||
      typeof row.publication_state !== "string" ||
      !Array.isArray(row.lesson_ids) ||
      !row.lesson_ids.every(id => typeof id === "string")) {
    throw new InvalidCourseRow();
  }

  return new Course(
    row.course_id,
    row.owner_id,
    row.title,
    toDomainStatus(row.publication_state),
    row.lesson_ids
  );
}

function assertNever(_status: never): never {
  throw new Error("UNMAPPED_COURSE_STATUS");
}

export function toStoredStatus(
  status: CourseStatus
): "draft" | "published" {
  switch (status) {
    case "DRAFT": return "draft";
    case "PUBLISHED": return "published";
    default: return assertNever(status);
  }
}
~~~

If the SQL driver returns JSONB as a string instead of an array, the adapter must decode it per the real driver contract. Declaring `oneOrNone<CourseRow>()` does not validate runtime types; projects facing schema drift risks should use a decoder from `unknown` or a validator in the adapter.

**Rule to preserve:** Domain Entities know nothing of `publication_state`, `lesson_ids`, `rowCount`, or how the DB stores JSONB. The mapper decides how persisted data transforms into the domain model.

## 10. Implementing the Repository with Version Checks and Parameterized Queries

~~~typescript
// adapters/persistence/SqlCourseRepository.ts
import {
  CourseRepository,
  LoadedCourse,
  SaveCourseResult
} from "../../application/ports/CourseRepository";
import { Course } from "../../domain/Course";
import { SqlExecutor } from "./SqlExecutor";
import {
  CourseRow, toCourse, toStoredStatus
} from "./courseRowMapper";

export class SqlCourseRepository implements CourseRepository {
  constructor(private readonly sql: SqlExecutor) {}

  async findOwnedById(
    courseId: string,
    ownerId: string
  ): Promise<LoadedCourse | null> {
    const row = await this.sql.oneOrNone<CourseRow>(
      "SELECT course_id, owner_id, title, publication_state, " +
      "lesson_ids, version " +
      "FROM courses " +
      "WHERE course_id = $1 AND owner_id = $2",
      [courseId, ownerId]
    );

    if (!row) return null;

    return {
      course: toCourse(row),
      version: row.version
    };
  }

  async saveIfVersionMatches(
    course: Course,
    expectedVersion: number
  ): Promise<SaveCourseResult> {
    const value = course.snapshot();

    const write = await this.sql.execute(
      "UPDATE courses " +
      "SET publication_state = $3, version = version + 1 " +
      "WHERE course_id = $1 AND owner_id = $2 " +
      "AND version = $4",
      [
        value.id,
        value.ownerId,
        toStoredStatus(value.status),
        expectedVersion
      ]
    );

    return write.rowCount === 1
      ? "SAVED"
      : "VERSION_CONFLICT";
  }
}
~~~

This illustrative SQL assumes a schema `courses(course_id, owner_id, title, publication_state, lesson_ids, version)` and a driver supporting `$1` placeholders and `rowCount`. SQL uses bound parameters rather than interpolating user data.

**Guarantee of `save` in the example:** updates status and version only when `course_id + owner_id + expectedVersion` match. If another request changed the version, the outcome is conflict. If the record was deleted between load and save, the outcome is also folded into conflict under this contract; to distinguish them, update the contract deliberately.

### Why Can the SQL Adapter Be "Broader" Than the Port?

The adapter may use Query Builders, batch operations, locks, transactions, logging, and internal retries to fulfill the contract. **It is the right place to know technology.** You do not need to hide the ORM from the entire project; just prevent its API from leaking into policy layers.

### Transactions and Multi-Table Aggregates

If the Course Aggregate has Lessons in a separate table and publishing must also write an outbox event, the adapter or a `CoursePublicationCommitter` may need an atomic transaction. This example only updates Course status; it does not implicitly prove multi-table aggregate persistence is atomic.

When a write guarantee cannot be upheld under a contract, change the port design or implementation—never return `"SAVED"` simply because one of several SQL statements succeeded.

## 11. Query/Read Ports: Do Not Force Every Screen to Load Aggregates

The published course listing is a **read goal**. It does not need to reconstitute `Course` with all Lessons just to render 20 course cards.

A fitting port:

~~~typescript
// application/queries/CourseCatalogReader.ts
export type PublishedCourseQuery = Readonly<{
  keyword?: string;
  categoryId?: string;
  limit: number;
  cursor?: string;
}>;

export type CourseCard = Readonly<{
  courseId: string;
  title: string;
  level: "BASIC" | "INTERMEDIATE" | "ADVANCED";
}>;

export type CourseCardPage = Readonly<{
  items: ReadonlyArray<CourseCard>;
  nextCursor: string | null;
}>;

export interface CourseCatalogReader {
  listPublished(
    query: PublishedCourseQuery
  ): Promise<CourseCardPage>;
}
~~~

The port expresses **searching published courses by keyword and category**, saying nothing about `Prisma.CourseWhereInput`, `include: { lessons:true }`, or SQL syntax.

`CourseCard` is a read projection: it **has no `publish()` method** and must not be passed into a write Use Case to mutate status. Write invariants still belong to the `Course` Aggregate.

### "Separating Reads and Writes" Does Not Require Complex CQRS Architecture

A single database can feed both `CourseRepository` and `CourseCatalogReader`. Separating ports merely ensures **different responsibilities and data needs do not bloat a single interface**.

If a small project only needs a few simple queries, there is no obligation to build a CQRS system with an event bus or separate read database. Do not replace one large generic repository with hundreds of empty classes lacking independent reasons to change.

## 12. Express Filters, Sorts, and Pagination in Product Language

A common temptation is exposing the ORM's entire filter syntax:

~~~typescript
// ANTI-EXAMPLE: UI and Use Case must learn ORM syntax.
await courseRepository.findMany({
  where: {
    publication_state: "published",
    OR: [{ title: { contains: keyword } }]
  },
  include: { lessons: true },
  orderBy: [{ published_at: "desc" }, { course_id: "desc" }]
});
~~~

Better, the Use Case calls:

~~~typescript
const page = await courseCatalog.listPublished({
  keyword: normalizedKeyword,
  categoryId,
  limit: 20,
  cursor
});
~~~

Translating `PublishedCourseQuery` into an SQL/ORM query belongs to the read adapter. The adapter can swap search strategies (full-text, indexing, trigram, external search service) while the port retains the meaning "find published courses".

### Constrain Filters to Avoid "All-Powerful" Ports

Instead of:

~~~typescript
interface Filter {
  field: string;
  operator: string;
  value: unknown;
}

interface GenericSearch {
  search(filters: Filter[], include: string[], sort: unknown): Promise<unknown[]>;
}
~~~

use the properties the product actually supports: `keyword`, `categoryId`, `level`, `limit`. Unconstrained filters with arbitrary column names and operators risk schema leakage, query errors, unpredictable costs, or security issues.

**Design only as much flexibility as needed.** An advanced search application may require its own query DSL; if so, own that DSL in product language with bounded operations rather than copying the ORM's `where`.

### Cursors and Result Ordering

- Use a deterministic sort key (e.g., `publishedAt DESC, courseId DESC`) with a tie-breaker.
- Cursors should be opaque tokens by contract; consumers never need to know internal column values.
- Adapters are responsible for parsing/validating and mapping cursors into query predicates.
- `limit` should have sensible bounds; never allow clients to arbitrarily request millions of records.
- Under concurrent data updates, pagination can repeat or skip rows; if snapshot consistency is mandatory, design it explicitly.

Never default to ORM `skip/take` or offset pagination as the application contract. Offset may suffice for small datasets; cursor/keyset may fit better for large or rapidly changing datasets.

## 13. The "Include Relation" Problem and Aggregate Boundaries

A generic repository often has options like:

~~~typescript
// ANTI-EXAMPLE: inner layer decides ORM eager-loading relations.
const course = await repo.findById(id, {
  include: {
    lessons: true,
    owner: true,
    enrollments: {
      include: { payments: true }
    }
  }
});
~~~

If the Use Case must know relations and table names to ensure a valid `Course`, the abstraction has leaked.

Instead, the Repository contract should define **a complete `Course` Aggregate for the behaviors it supports**. The adapter may choose joins, multiple queries inside a transaction, eager loading, or snapshots, yet the result must satisfy invariants.

However, **not every related object belongs to the same Aggregate**:

- `Lesson` may be a child Entity inside the `Course` Aggregate if `Course` owns the related invariants.
- Each learner's `Enrollment` can be a separate Aggregate, linked only by Course ID.
- `Payment` typically has its own lifecycle and consistency rules, not needing to load inside `Course`.

Do not design Aggregates by following the entire foreign-key graph. That produces oversized aggregates and heavy repositories.

### N+1 Queries Are Not a Reason to Leak ORM APIs

If an adapter loads each `Lesson` individually and causes N+1 queries, the solution is **optimizing the implementation** or adding a **meaningful batch/projection port**. There is no need to expose `includeRelations: string[]` to every Use Case.

Reading a valid Aggregate, reading course card lists, and reading aggregated reports are **three distinct cases**; giving them separate contracts makes performance easier to tune.

## 14. Forbid `Partial<Entity>` Updates That Bypass Domain Behavior

One of the most dangerous generic repository APIs in invariant-driven domains is:

~~~typescript
// ANTI-EXAMPLE
await genericRepo.update(courseId, {
  status: "PUBLISHED"
});
~~~

If Domain states "a Course can only be published when it has lessons", this snippet can mutate the status column directly without calling `Course.publish()`.

A subtler form:

~~~typescript
// ANTI-EXAMPLE: request body applied directly onto Entity.
const data = request.body as Partial<Course>;
await repository.update(input.courseId, data);
~~~

Risks include:

- **Mass assignment:** clients change `ownerId`, `status`, or internal fields.
- **Invariant bypass:** skips named Aggregate methods.
- **Lost updates:** overwrites unrelated fields with stale snapshots.
- **Hard-to-verify outcomes:** the Use Case cannot clearly express which state transition occurred.

For Use Cases with business rules, prefer:

~~~typescript
const loaded = await courses.findOwnedById(courseId, actorId);
if (!loaded) return { kind: "REJECTED", reason: "NOT_FOUND_OR_FORBIDDEN" };

loaded.course.publish();

const result = await courses.saveIfVersionMatches(
  loaded.course,
  loaded.version
);
~~~

**Intentional exceptions:** technical batch operations like migrations, maintenance, or bulk imports may run set-based SQL directly inside infrastructure under proper operational policies. That does not mean ordinary Use Cases are allowed to bypass Entities to tweak arbitrary columns.

## 15. Handle Errors by Contract, Not by ORM Exceptions

A Use Case needs to know **the meaning** of an outcome, not ORM exception names.

| Case | Meaning to Use Case | Must not leak |
| --- | --- | --- |
| Course not found in actor scope | `null` / `NOT_FOUND_OR_FORBIDDEN` | `P2025`, SQL `NO_DATA_FOUND` |
| Version changed on save | `VERSION_CONFLICT` | Driver-specific row lock exceptions |
| Course lacks Lessons | `NO_LESSONS` from Domain | ORM constraint/message |
| Database unreachable | Infrastructure/transient error handled at boundary | Connection strings, sensitive stack traces |
| Timeout after sending commit | **Outcome may be undetermined** | Never arbitrarily claim "not saved" |
| Persisted row violates invariant | Persistence data/contract error | Never fabricate a valid empty Course |

**Do not** write:

~~~typescript
// ANTI-EXAMPLE: collapsing connection errors and not found.
try {
  return await orm.course.findUnique({ where: { id } });
} catch {
  return null;
}
~~~

"Cannot access data" does not mean "object does not exist". A good adapter distinguishes not found, conflicts, data-translation failures, and technical faults.

Never let a port return raw ORM exceptions or a long error union named after provider error codes. When a Use Case genuinely needs to decide retries or conflicts, define outcomes with **stable semantics** and translate them in the adapter.

## 16. Unit of Work and Transactions: Avoid Leaking `Prisma.TransactionClient`

A common anti-pattern:

~~~typescript
// ANTI-EXAMPLE: Use Case knows how to open ORM transactions.
await prisma.$transaction(async tx => {
  const row = await tx.course.findUnique(/* ... */);
  await tx.course.update(/* ... */);
  await tx.outboxEvent.create(/* ... */);
});
~~~

If this transaction logic sits directly inside the Use Case, policy code is forced to know the ORM, schema, and how transactions are created.

There are several reasonable designs depending on the goal:

**Option A — Repository guarantees transactions within Aggregate scope.** If only one `Course` needs updating, the Repository implementation can atomically commit `Course`'s tables.

**Option B — Port for one atomic business operation.** If publishing a Course must write an outbox event in the same transaction, define a contract:

~~~typescript
// application/ports/CoursePublicationCommitter.ts
import { Course } from "../../domain/Course";

export type CoursePublishedEvent = Readonly<{
  eventId: string;
  courseId: string;
  occurredAtEpochMs: number;
}>;

export interface CoursePublicationCommitter {
  commitPublishedCourse(
    course: Course,
    expectedVersion: number,
    event: CoursePublishedEvent
  ): Promise<"SAVED" | "VERSION_CONFLICT">;
}
~~~

The adapter executes **`UPDATE Course + INSERT Outbox`** in one transaction; the Use Case simply requests the atomic capability. This example is an **alternative/evolved design** to `saveIfVersionMatches()`, and both do not necessarily need to coexist.

**Option C — Unit of Work abstraction.** When multiple Aggregates or operations require an explicit transaction boundary, a Unit of Work interface can reside in Application. However, never copy the ORM's entire transaction API into it.

### Never Unthinkingly Pull HTTP Providers Into SQL Transactions

A database transaction cannot roll back an email or a payment already executed on an external provider. If a Use Case involves Gateways with side effects, use outboxes, idempotency, sagas/compensation, or proper state models; a generic Repository does not solve this distributed problem.

## 17. When Is a Generic Repository Still Reasonable?

**There is no rule banning generics.** Generics are helpful when a small abstraction genuinely protects a shared need:

~~~typescript
// Technical example used INSIDE the persistence adapter.
interface RowStore<Row, Key> {
  load(key: Key): Promise<Row | null>;
  write(key: Key, row: Row): Promise<void>;
}
~~~

If `RowStore` is used strictly within infrastructure, it can help share retrieval, logging, batching, or standard formatting code without **pulling this API into Application**.

A shared inner interface can also make sense in simple CRUD domains:

~~~typescript
interface ReadOnlyRepository<Entity, Id> {
  findById(id: Id): Promise<Entity | null>;
}
~~~

Still, ask yourself:

- Do the Entities share the same identity and access-control mechanisms?
- Does returning the whole Entity guarantee valid data per Aggregate?
- Do these queries share the same consistency requirements?
- Is scoping by actor/tenant or status needed?
- When every Repository demands a different method, is the generic base becoming an artificial layer?

**The most dangerous constraint** is not the `<T>` brackets; it is an abstraction requiring the Use Case to know *how to query/persist* instead of *what goal to achieve*.

### Outer Generics and Inner Specialized Ports Can Coexist

~~~mermaid
flowchart LR
    UC["PublishCourse Use Case"] --> P["CourseRepository port<br/>in domain semantics"]
    A["SqlCourseRepository adapter"] --> P
    A --> G["Generic SQL helper<br/>adapter-internal"]
    G --> DB[("Database")]
~~~

This is often a healthy balance: **technical reuse in adapters**, **specialized contracts at policy boundaries**.

## 18. Gateways Should Not Copy the Entire SDK API Either

This lesson focuses on Repositories, yet the same design smell happens with Gateways.

~~~typescript
// ANTI-EXAMPLE: Gateway merely renames an HTTP client.
interface PaymentGateway {
  request(
    method: "GET" | "POST",
    url: string,
    body?: unknown
  ): Promise<ProviderResponse>;
}
~~~

The Use Case still knows routes, payloads, and provider statuses. A good Gateway typically states meaningful operations such as:

~~~typescript
type CaptureOutcome =
  | Readonly<{ kind: "CAPTURED"; reference: string }>
  | Readonly<{ kind: "DECLINED"; reason: string }>
  | Readonly<{ kind: "PENDING"; reference: string }>;

interface PaymentCaptureGateway {
  capture(input: Readonly<{
    paymentId: string;
    idempotencyKey: string;
    amountMinor: number;
    currency: "VND" | "USD";
  }>): Promise<CaptureOutcome>;
}
~~~

The adapter converts provider outcomes into `CaptureOutcome`, never passing SDK responses into Application. For timeouts where capture status is unknown, contracts/workflows must handle uncertain outcomes and safe retries rather than folding timeouts into `DECLINED`.

**Repositories are abstractions for accessing domain objects; Gateways are interaction ports for external capabilities.** Both should follow consumer needs rather than copying implementation-tool APIs.

## 19. Testing Use Cases with Small Fake Repositories

A narrow port keeps tests fast, readable, and independent of PostgreSQL or ORMs.

### Fixture

~~~typescript
// tests/PublishCourse.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import { Course } from "../domain/Course";
import { PublishCourse } from "../application/PublishCourse";
import {
  CourseRepository, SaveCourseResult
} from "../application/ports/CourseRepository";

function fixture(
  course: Course | null,
  saveOutcome: SaveCourseResult = "SAVED"
) {
  const calls: string[] = [];

  const repository: CourseRepository = {
    findOwnedById: async () => {
      calls.push("find");
      return course ? { course, version: 11 } : null;
    },
    saveIfVersionMatches: async () => {
      calls.push("save");
      return saveOutcome;
    }
  };

  return {
    useCase: new PublishCourse(repository),
    calls
  };
}
~~~

### Input Validation: Port Must Not Be Called

~~~typescript
test("empty input does not access repository", async () => {
  const course = new Course(
    "course-1", "owner-1", "Clean Architecture",
    "DRAFT", ["lesson-1"]
  );
  const { useCase, calls } = fixture(course);

  const result = await useCase.execute({
    courseId: "",
    actorId: "owner-1"
  });

  assert.deepEqual(result, {
    kind: "REJECTED",
    reason: "INVALID_INPUT"
  });
  assert.deepEqual(calls, []);
});
~~~

### Ineligible Course: Do Not Save

~~~typescript
test("course without lessons does not save", async () => {
  const course = new Course(
    "course-1", "owner-1", "Clean Architecture",
    "DRAFT", []
  );
  const { useCase, calls } = fixture(course);

  const result = await useCase.execute({
    courseId: "course-1",
    actorId: "owner-1"
  });

  assert.deepEqual(result, {
    kind: "REJECTED",
    reason: "NO_LESSONS"
  });
  assert.deepEqual(calls, ["find"]);
  assert.equal(course.snapshot().status, "DRAFT");
});
~~~

### Success: Entity Changes State Before Save

~~~typescript
test("only eligible course saves as published", async () => {
  const course = new Course(
    "course-1", "owner-1", "Clean Architecture",
    "DRAFT", ["lesson-1"]
  );
  const { useCase, calls } = fixture(course);

  const result = await useCase.execute({
    courseId: "course-1",
    actorId: "owner-1"
  });

  assert.deepEqual(result, {
    kind: "PUBLISHED",
    courseId: "course-1"
  });
  assert.deepEqual(calls, ["find", "save"]);
  assert.equal(course.snapshot().status, "PUBLISHED");
});
~~~

### Version Conflict: Do Not Report Publication Success

~~~typescript
test("version conflict is returned clearly", async () => {
  const course = new Course(
    "course-1", "owner-1", "Clean Architecture",
    "DRAFT", ["lesson-1"]
  );
  const { useCase, calls } = fixture(course, "VERSION_CONFLICT");

  const result = await useCase.execute({
    courseId: "course-1",
    actorId: "owner-1"
  });

  assert.deepEqual(result, {
    kind: "REJECTED",
    reason: "VERSION_CONFLICT"
  });
  assert.deepEqual(calls, ["find", "save"]);
});
~~~

**Limitation of fake tests:** the `Course` object mutated in memory before the fake `save` returned conflict; that does not mean the database changed. After a conflict, discard the stale snapshot and reload the Aggregate before proceeding. Fake tests prove **the Use Case calls the right ports and handles outcomes**, not that the SQL adapter genuinely prevents lost updates.

## 20. Contract Tests for Repositories and Database Integration Tests

A Repository's most critical guarantees live in its implementation: reconstituting valid Aggregates, scoped persistence, and concurrency.

A contract test (illustrative TypeScript):

~~~typescript
// tests/contracts/CourseRepositoryContract.ts
import assert from "node:assert/strict";
import { CourseRepository } from "../../application/ports/CourseRepository";

export async function verifyPublishVersionContract(
  repository: CourseRepository,
  seededCourseId: string,
  ownerId: string
): Promise<void> {
  const first = await repository.findOwnedById(seededCourseId, ownerId);
  const second = await repository.findOwnedById(seededCourseId, ownerId);

  assert.ok(first);
  assert.ok(second);

  first.course.publish();
  assert.equal(
    await repository.saveIfVersionMatches(first.course, first.version),
    "SAVED"
  );

  second.course.publish();
  assert.equal(
    await repository.saveIfVersionMatches(second.course, second.version),
    "VERSION_CONFLICT"
  );
}
~~~

**Preconditions:** test data seeds the Course in `DRAFT` with at least one Lesson, untouched by other processes, and each `findOwnedById` must reconstitute an independent Aggregate. Run against an isolated database and clean up after tests. Add real concurrency tests rather than only executing two sequential saves.

### Necessary Integration Tests

| Test case | Expected outcome |
| --- | --- |
| Valid row -> `Course` | Status, owner, lessons, and version restored accurately |
| Row with bad enum/duplicate lesson | Adapter reports contract error; never creates invalid Entity |
| Two requests with same `expectedVersion` | Both cannot succeed on the same version |
| Actor is not owner | Cannot read/save another person's Course |
| Database connection drops | Never disguised as `null`/`NOT_FOUND` |
| Aggregate spans multiple tables | Commits/rolls back all Aggregate changes together |
| Column schema changes | Adapter mapper/SQL changes; Use Case unchanged if semantics hold |
| Card listing with filters | Never returns `DRAFT` Courses; pagination/sort obey contract |
| Row deleted between load and save | Outcome per contract, never reports `SAVED` |

A unit test mocking `sql.execute()` to return `rowCount=1` **does not prove** real transactions work. Verifying against a real DB is especially critical for concurrency, unique constraints, and isolation.

## 21. Architecture Tests: Blocking ORM Leaks at the Import Level

A clean port on paper can be broken by one new import during a refactor. Maintain dependency-checking rules:

~~~text
domain/
  ALLOW: domain/
  FORBID: application/, adapters/, orm/, http/, main/

application/
  ALLOW: application/, domain/
  FORBID: adapters/, orm/, prisma/, http/, main/

adapters/persistence/
  ALLOW: application/, domain/, ORM, SQL helper

adapters/http/
  ALLOW: application/, HTTP framework

main/
  ALLOW: application/, domain/, adapters/, framework
~~~

Examples of imports to forbid:

~~~typescript
// Imports that MUST NOT appear in domain/application:
import { PrismaClient } from "@prisma/client";
import { EntityManager } from "typeorm";
import { Request } from "express";
import { SqlCourseRepository } from "../adapters/persistence/SqlCourseRepository";
~~~

You can use `dependency-cruiser`, ESLint import restrictions, ArchUnit, or a dependency checker suitable for your language.

**Import checks alone are not enough:** even an interface importing no ORM can still replicate `where/include` syntax. Therefore, review **contract semantics**, not only the dependency graph.

## 22. Refactoring a Bloated Generic Repository

You do not need to replace everything at once. Proceed starting with the highest-risk Use Case.

**Step 1 — Inventory the methods Use Cases actually call.** Find `findMany({ include... })`, `update({ data: Partial<T> })`, `rawQuery()`, and `transaction(tx => ...)` inside application.

**Step 2 — Categorize goals.** Which are invariant-enforcing Aggregate mutations? Which are read projections? Which are reports? Which are cross-system workflows?

**Step 3 — Define a narrow port by need.** E.g., `CourseRepository.findOwnedById()` and `saveIfVersionMatches()` for `PublishCourse`. Never carry all ORM query options over to the new port.

**Step 4 — Move state rules into Entities.** E.g., `Course.publish()` replaces `repository.update(id, {status:"PUBLISHED"})`.

**Step 5 — Have the existing adapter implement the new port.** The adapter can keep using the generic repository or ORM internally; **the Use Case no longer knows its API**. This reduces migration risk.

**Step 6 — Extract read/query ports.** Course cards, filters, pagination, and reports do not force loading Aggregates.

**Step 7 — Add behavioral and contract tests.** Fake tests for Use Cases, integration tests for versions/transactions, architecture tests for imports.

**Step 8 — Migrate remaining callers incrementally.** Delete inner generic APIs only after necessary flows have migrated and compatibility is verified.

~~~mermaid
flowchart TD
    OLD["UniversalRepository<T><br/>where/include/update/transaction/raw"]
      --> INVENTORY["Identify real Use Case needs"]
    INVENTORY --> WRITE["CourseRepository<br/>Aggregate + version"]
    INVENTORY --> READ["CourseCatalogReader<br/>Projection + filter"]
    WRITE --> ADAPTER["Persistence adapter<br/>may use internal generic helper"]
    READ --> ADAPTER
    ADAPTER --> ORM["ORM / SQL"]
    WRITE --> TEST["Unit + contract + architecture tests"]
    READ --> TEST
~~~

The focus of refactoring is **inverting ownership and contract semantics**, not merely renaming folders or moving every method into subclasses of the same generic base.

## 23. Evaluating When to Add a Repository Method

A decision checklist:

1. **Which Use Case needs it?** Name the concrete user goal.
2. **Is it Aggregate access or a read projection?** If a projection, consider a read port.
3. **Why can the Entity/Value Object not enforce invariants after retrieval?** If callers edit rows directly, revisit the domain model.
4. **Does the method name reflect business language or ORM?** `findOwnedById` is clearer than `findFirst({where})` in this example.
5. **Are results and errors meaningful enough?** Distinguish `null`, conflicts, and technical faults.
6. **Which consistency guarantee is needed?** Snapshot, optimistic version, transaction, or eventual consistency?
7. **Does it leak schemas/drivers/SDKs?** If so, move details into adapters.
8. **Are semantics genuinely shared across multiple Aggregates?** If not, do not force them into a generic interface.
9. **Are arbitrary pagination/sort/filters needed?** Define contracts around product features rather than opening unlimited SQL/ORM options.
10. **Are there tests proving technology-independent contracts?** Fake tests and adapter contract tests must complement each other.

### Design Selection Table

| Scenario | Usually fitting choice | Reason |
| --- | --- | --- |
| One Use Case mutates `Course` status | Narrow `CourseRepository` + Entity methods | Invariants and optimistic concurrency |
| Multiple screens read `Course` lists | `CourseCatalogReader` returning projections | Avoids full Aggregates |
| Technical ETL/migrations | Generic SQL/ORM helpers in infrastructure | Mechanism reuse without coupling domain |
| Very simple admin CRUD app | Small Generic Repository may suffice | Few rules, little variation in consistency |
| Reports using complex queries | Dedicated report/query port | Serves reporting goals without bloating Aggregate Repositories |
| Taking Payment from provider | Application-capability Gateway | Does not mirror SDK |
| Multiple Aggregates must commit atomically | Deliberate Transaction/Unit of Work abstraction | Avoids passing ORM transaction objects to Use Cases |
| Truly advanced search | Product-semantic DSL/query port | Extensible without leaking DB query ASTs |

## 24. Anti-Patterns to Spot in Code Reviews

| Smell | Consequence | Adjustment |
| --- | --- | --- |
| Every Entity gets a 40-method CRUD `IRepository<T>` | Bloated interfaces, heavy test mocks | Narrow contracts per Aggregate/goal |
| Use Case uses `Prisma.WhereInput` | Direct ORM dependency | Translate filters into product requirements |
| Port takes arbitrary `include/select/orderBy` | Leaks relation structure and schema | Dedicated query ports/projections |
| `update(Partial<T>)` from HTTP body | Mass assignment, bypassed invariants | Entity methods + versioned save |
| Repository returns ORM models/lazy proxies | Couples to session, schema, hidden queries | Mapper in adapter, return Aggregate |
| Repository hides all errors as `null` | Confuses not-found with outages | Meaningful error contracts |
| Unpaginated `getAll()` method | Overload and missing bounds | Paginated/filtered contracts |
| Every query loads full Aggregate graph | N+1 and memory pressure | Read projections/batching |
| Port accepts ORM `transactionManager` | Wrong dependency direction | Inner atomic operation/Unit of Work |
| Repository `save` lacks concurrency contract | Lost updates | Appropriate version/lock/transaction |
| Generic helper moved into Domain for "reuse" | Domain knows storage mechanics | Keep helpers in infrastructure |
| Overloading one port for writes, dashboards, reports | Multiple reasons to change | Separate Aggregate Repository and read/report ports |
| Every method split into a logic-less class | Overengineering | Group by cohesion and consumers |
| Gateway copies raw SDK | Changing providers breaks Use Cases | Adapter translates to business outcomes |

**Do not judge something "bad" solely by the word `Generic`.** Critique a design when the abstraction fails to protect necessary boundaries or hinders understanding, testing, and changing policy.

## 25. Applied Exercises

**A.** An interface in application defines `findMany(options: Prisma.CourseFindManyArgs)`. Where is the primary violation?

*Answer:* Application depends on ORM types and must know outer-layer query syntax; the Dependency Rule is violated. Turn the query into a business-goal-oriented port.

**B.** The team changes `Prisma.CourseFindManyArgs` to `SearchArgs = { where, include, orderBy }` and stops importing Prisma. Is the problem solved?

*Answer:* Not necessarily. Direct imports may be gone, yet **ORM semantics** still leak. Re-evaluate consumer responsibilities and design filter/query contracts in product terms.

**C.** A course-publishing Use Case calls `repo.update(courseId, {status:"PUBLISHED"})`. Why should this be reviewed?

*Answer:* Field-level updates can bypass `Course.publish()` and status/lesson invariants, risking mass assignment or lost updates. Load the Aggregate, invoke domain behavior, and save with concurrency guards.

**D.** A listing of 100 course cards needs only ID, title, and level. Should you load 100 `Course` Aggregates with all lessons?

*Hint:* Usually no. Use a read/query port returning projections with pagination/batching instead of routing read paths through the aggregate Repository.

**E.** A simple admin CRUD app has negligible domain behavior. Must you create 10 specialized Repositories instead of one small generic abstraction?

*Answer:* No. A small generic abstraction can suffice if contracts remain consistent, technology-free, and cost-effective to maintain. Never create classes just for pattern names.

**F.** Two requests load version 4; the first saves version 5. The second still calls save with version 4. What should the Repository do?

*Answer:* Following the example, return `VERSION_CONFLICT` without overwriting. Do not retry unconditionally, because invariants and workflow side effects must be re-evaluated.

**G.** An ORM query for a screen takes 2 seconds due to N+1. Should you add `include: string[]` to every Repository port so consumers can optimize?

*Hint:* Not necessarily. Optimize the adapter, batching, or define projection/batch ports per need. Avoid pushing ORM relation decisions into application.

**H.** `RowStore<Row, Key>` is used solely inside infrastructure to reuse queries. Is this an anti-pattern?

*Answer:* No. Technical generic helpers inside adapters can be useful without coupling the core to the ORM.

**I.** An adapter returns `null` on a database timeout, causing the API to say "course not found". Is this right?

*Answer:* No. A timeout is an infrastructure fault, not not-found. Distinguish error types and handle them at appropriate boundaries.

**J.** A Use Case needs to update `Course` and write an outbox event in the same transaction. Should `Prisma.TransactionClient` be passed straight into the Use Case?

*Answer:* No. Define an inner atomic commit port or Unit of Work abstraction, with the adapter executing the SQL transaction; the Use Case still knows only business meaning.

**K.** A payment Gateway exposes `post(path, body)` instead of `capture(paymentId, amount, idempotencyKey)`. How is this problem similar to an overly broad generic Repository?

*Answer:* The port mirrors infrastructure/SDK APIs, forcing the Use Case to know provider details. Define capabilities around consumer goals and translate in the adapter.

## 26. Summary

**Avoiding overly broad generic repositories** does not mean deleting all generics. What matters is keeping **inner contracts small, meaningful, and ORM-independent**:

- Repositories serve loading/saving Aggregates with required guarantees such as identity, version, and transactions.
- Never copy `findMany(where/include/select/orderBy)`, `executeRaw`, or `Prisma.TransactionClient` into application.
- For list reads, search, and reporting, use **query/read ports** returning projections when full Aggregates are unnecessary.
- Let Entities enforce their own invariants; never use `update(Partial<Entity>)` from requests to mutate business state.
- Keep SQL, ORM, mappers, lazy loading, batching, caching, and technical optimizations inside persistence adapters.
- Generic helpers **inside infrastructure** can be helpful, and small generic interfaces can fit simple CRUD domains.
- Use Cases need meaningful outcomes: distinguishing not found, version conflicts, and infrastructure errors.
- Use fake unit tests, repository contract tests, integration/concurrency tests, and architecture tests to guard both behavior and the Dependency Rule.
- When multiple systems carry side effects, apply proper transactions/outbox/idempotency; generic repositories do not automatically solve distributed consistency.

Before adding a method to a Repository, ask: **"What business capability does the Use Case truly need, and if we swapped out the entire ORM tomorrow, would this contract still express that exact need?"** If the answer depends on `where/include` field names or driver transaction types, the abstraction needs redesigning.
