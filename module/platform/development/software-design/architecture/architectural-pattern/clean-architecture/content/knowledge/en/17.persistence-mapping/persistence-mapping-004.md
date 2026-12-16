# Handling Lazy Loading and Avoiding ORM Session Dependencies in Domain or Presenter

**Lazy loading** is a technique that defers loading related data until code actually accesses that data. In many ORMs, it is implemented using **proxies**, **persistent collections**, or properties capable of triggering queries. It can save queries when relationships go unused, yet it easily turns a seemingly pure property read into I/O coupled to an **ORM session**.

In Clean Architecture, the issue is not whether the ORM supports lazy loading. The problem arises when a **Domain Entity, Use Case, or Presenter has to know which session an object is attached to, whether that session is still open, or when a property will secretly run SQL**.

This lesson focuses on keeping lazy loading **inside the persistence adapter**; rehydrating domain objects with all necessary data and no proxies; using **read projections** for screens; preventing N+1 queries; and designing transactions, mappings, and tests at the right boundaries.

This lesson belongs to the **Persistence Mapping** chapter of module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. Following the module's goals, learners apply Clean Architecture to decouple Entities, Use Cases, boundaries, adapters, and composition roots from UI, database, and framework details under the **Dependency Rule**, making dependencies testable and systems easier to change.

**Learning objectives:** explain how lazy loading interacts with ORM sessions; recognize session leaks, N+1 queries, and serialization failures; distinguish Aggregate loading from read projections; design mappers and Repositories at proper boundaries; and test both functional correctness and hidden query issues.

## 1. How Does Lazy Loading Work?

Suppose a learning system has `courses` and `course_lessons` tables. One course has many lessons.

When querying a `Course`, an ORM can handle relationships using several strategies:

| Strategy | Meaning | When Useful | Main Risk |
| --- | --- | --- | --- |
| **Lazy loading** | Load only `Course` first; query `Lessons` when accessed | Flows that rarely use the relation | Hidden queries, N+1, session dependency |
| **Intentional eager loading** | Load relations needed for the task during the query | Use Case knows it needs `Lessons` to check invariants | Over-fetching, multi-row joins, hard pagination |
| **Explicit loading** | Adapter explicitly invokes relation queries at defined times | Want control over ordering and data size | Easy to forget or read inconsistently without snapshot |
| **Read projection** | Query directly into plain data matching exact screen fields | List pages, dashboards, reports | Not an Aggregate for write commands |

**Lazy loading is not inherently wrong.** It is an implementation decision in the persistence layer. Problems begin when a policy-layer class treats an ORM proxy as a pure domain object, or the UI accidentally touches a relationship and triggers database queries during rendering.

### What Is an ORM Session?

An ORM session (called session, persistence context, unit-of-work context, or entity manager depending on the technology) manages tracked objects, identity maps, dirty checking, and relationship loading. A lazy proxy may require that session to be **alive and in scope** to query unloaded data.

Do not assume "session" behaves identically across every library. For example:

- Some ORMs such as Hibernate have proxies/persistent collections that can query when a getter is invoked.
- TypeORM can configure lazy relations using promises in some models; accessing them can issue queries.
- Prisma typically uses explicit queries and `include/select` rather than automatic Hibernate-style lazy property proxies.

Therefore, **verify the exact behavior of the ORM in use**. The architectural principle remains the same: Use Cases and Presenters must not rely on hidden I/O triggered by returned objects.

## 2. Anti-Example: Presenter Reads a Lazy Relation After Session Closure

The following pseudocode illustrates an ORM style with lazy relations, not a universal API across all ORMs:

~~~typescript
// ANTI-EXAMPLE: TypeORM-style lazy relation pseudocode.
class CourseOrmEntity {
  id!: string;
  title!: string;
  lessons!: Promise<LessonOrmEntity[]>;
}

async function handleCourseRequest(courseId: string) {
  const course = await ormCourseRepository.findOneById(courseId);

  // The query session may end here.
  return renderCourseDetails(course);
}

async function renderCourseDetails(course: CourseOrmEntity) {
  const lessons = await course.lessons; // May trigger SQL.
  return {
    heading: course.title,
    lessonCount: lessons.length
  };
}
~~~

If the session has already closed, `await course.lessons` can fail with a *lazy initialization / session closed* error. If the session remains open, the Presenter can execute an unexpected query—and multiply queries by the number of courses rendered.

Even if the code succeeds in development, it still has boundary problems:

- The Presenter must know about ORM relationships and potentially await I/O.
- Rendering capability depends on session lifetime, a persistence detail.
- View Model tests must fake lazy relations or an ORM context.
- DB schema or ORM configuration changes can alter rendering outcomes.
- Query errors surface very late, in the presentation layer, making root causes hard to trace.

**Solution:** convert ORM objects into **Domain Entities or fully materialized DTOs/projections** before leaving the persistence adapter. The Presenter consumes only ready-to-use application data.

## 3. How Does a "Lazy Loading Leak" Violate the Dependency Rule?

The Dependency Rule requires **source code** dependencies to point inward toward policies. When Domain imports an ORM entity or Presenter requires an ORM session, outer-layer details have invaded places outside their responsibility.

~~~mermaid
flowchart LR
    HTTP["HTTP / UI Adapter"] --> UC["Use Case"]
    UC --> PORT["Repository / Query Port"]
    SQL["Persistence Adapter"] --> PORT
    SQL --> DOM["Domain Entity"]
    UC --> DOM
    UC --> OUT["Use Case Output"]
    PRES["Presenter"] --> OUT
    PRES --> VM["View Model"]
    SQL --> ORM["ORM Session / SQL / Proxy"]
~~~

In the diagram, **arrows represent source code dependencies**, not runtime execution order. The Use Case calls the port, and the adapter executes queries at runtime; however, Domain does not import proxies, ORM entities, or transaction managers.

A path that must not exist:

~~~mermaid
flowchart TD
    ORM["ORM Lazy Collection"] --> DOMAIN["Domain Entity holds proxy"]
    DOMAIN --> UC["Use Case"]
    UC --> P["Presenter accesses relation"]
    P --> S["Requires open session"]
~~~

Even if formal imports are "hidden" behind an interface, if a Domain Entity's behavior works only while a session remains open, the system still suffers from **runtime and semantic coupling**.

### Four Responsibility Boundaries

| Component | Should Know | Should Not Know |
| --- | --- | --- |
| **Domain Entity** | Identity, state, invariants, domain behavior | ORM session, lazy proxy, SQL, fetch strategy |
| **Use Case** | Application goal, Entity/projection, ports, outcomes | When ORM opens/closes, how lazy properties run queries |
| **Persistence Adapter** | Row/ORM object, mapper, query plan, session/transaction | HTML, CSS, UI labels |
| **Presenter** | Output Model, locale, formatting, View Model/Response DTO | ORM entity, lazy relation, SQL query, transaction |

**Simple litmus test:** if you disconnect the database immediately after the Repository/Query Port returns, can the Domain Entity and Presenter keep processing the returned data **without issuing any new queries**?

## 4. Why Is "Open Session in View" Not an Architectural Solution?

Some stacks offer a pattern commonly called **Open Session in View (OSIV)** or similar: keeping the ORM session open across part or all of request processing so the presentation layer can still load lazy relations.

This approach can avoid short-term session-closed errors. However, it **does not remove coupling**:

1. Views can generate uncontrolled SQL queries.
2. Connections/sessions are held open through response rendering and serialization.
3. N+1 queries can appear in templates or serializers.
4. When background jobs, GraphQL resolvers, or CLIs lack the same request lifecycle, failures return.
5. Some transactions have already committed or ended before the view loads more data; late queries may observe a different snapshot.
6. Presentation-layer tests may accidentally depend on an environment with OSIV enabled.

**Conclusion:** OSIV is an operational option in some frameworks, not a substitute for clean boundary design. "Turn off OSIV" need not be an isolated dogma in every project, but **application cores and Presenters should not require OSIV to function correctly**.

## 5. N+1 Queries: The Hidden Cost of Iterating Lists

A listing page displays 30 courses, each with its lesson count. If the ORM loads the course list in 1 query and runs 1 query per course to fetch lessons, the total can be:

\[
Q(N) = 1 + N
\]

With \(N = 30\), that is **31 queries** instead of a small, intentionally designed number of queries.

Anti-example:

~~~typescript
// Pseudocode for an ORM with lazy relations.
const courses = await ormCourseRepository.findMany();

const cards = [];
for (const course of courses) {
  const lessons = await course.lessons;
  cards.push({
    id: course.id,
    title: course.title,
    lessonCount: lessons.length
  });
}
~~~

This is N+1 even when everything runs inside a valid session. If a page has 300 courses, latency and database load can spike sharply.

**Fixing it does not mean "eager-load everything."** A card list needing only counts can use a SQL aggregate projection or batch query. If full `Lesson` lists are needed for 10 courses, the adapter can batch-load by ID set in 1–2 planned queries.

### Warning Signs to Watch

- Query counts scale roughly linearly with displayed items.
- Logs show dozens of identical SQL queries differing only by course ID.
- Latency rises as page size grows even though JSON payload size barely changes.
- Template/serializer layers take unusual time or show database calls.
- Tests with one `Course` always pass while production slows down with many courses.

Optimization means **reducing queries while keeping results accurate**, not blindly forcing every relation to `EAGER`.

## 6. Two Different Data Needs: Command Aggregate and Read Projection

To avoid lazy proxies in the core, separate **business write commands** from **presentation reads**.

| Task | What Is Needed? | Appropriate Contract |
| --- | --- | --- |
| Publish Course | `Course` Aggregate with state and data sufficient to verify invariants | `CourseRepository.findById()` returns materialized Entity + version |
| View Course page | ID, title, status, list of lesson titles/durations | `CourseOverviewReader.getPublished()` returns plain projection |
| Course catalog list | Card summary, count, pagination | `CourseCatalogReader.listPublished()` returns page projection |
| Progress report | Aggregated metrics across multiple Courses/Enrollments | Reporting/analytics read port |
| Edit Lesson in Course | Aggregate Root or Use Case/port per ownership | Repository loads consistent unit |

**Do not force every screen to load a full Aggregate.** Nor should a read projection be passed into a write Use Case to update columns directly while bypassing Entity invariants.

In this lesson we illustrate two independent data paths that both respect the Dependency Rule.

## 7. Domain Example: `Course` Protects Its Own Publication

Suppose the `Course` Aggregate manages a list of lesson identifiers, and publication rules are:

- Only a `DRAFT` course may be published.
- A course must contain at least one valid Lesson ID.
- The Lesson ID list must not contain duplicates.
- On publication, status changes through Entity behavior, never an arbitrary `UPDATE status` inside a Use Case.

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

    if (lessonIds.some(id =>
        typeof id !== "string" || id.trim().length === 0) ||
        new Set(lessonIds).size !== lessonIds.length) {
      throw new Error("INVALID_LESSON_IDS");
    }

    if (status === "PUBLISHED" && lessonIds.length === 0) {
      throw new Error("PUBLISHED_COURSE_WITHOUT_LESSONS");
    }

    this.#status = status;
    this.#lessonIds = Object.freeze([...lessonIds]);
  }

  publicationReadiness(): "READY" | "NOT_DRAFT" | "NO_LESSONS" {
    if (this.#status !== "DRAFT") return "NOT_DRAFT";
    if (this.#lessonIds.length === 0) return "NO_LESSONS";
    return "READY";
  }

  publish(): void {
    if (this.publicationReadiness() !== "READY") {
      throw new Error("COURSE_NOT_READY");
    }
    this.#status = "PUBLISHED";
  }

  lessonIds(): readonly string[] {
    return this.#lessonIds;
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

**Key point:** `lessonIds()` returns an **already-loaded immutable array**, not `Promise<LessonOrmEntity[]>`. Calling this method does not connect to the database and needs no session.

In a real system, if lessons are an independent Aggregate, `Course` might hold only references or the information needed for invariants. **Do not define Aggregate boundaries by following every foreign key.** Choosing a list of IDs here is an illustrative design assumption.

## 8. Repository Port Returns a Ready-to-Use Aggregate to the Use Case

~~~typescript
// application/ports/CourseRepository.ts
import { Course } from "../../domain/Course";

export type LoadedCourse = Readonly<{
  course: Course;
  version: number;
}>;

export interface CourseRepository {
  findById(courseId: string): Promise<LoadedCourse | null>;

  savePublished(
    course: Course,
    expectedVersion: number
  ): Promise<"SAVED" | "VERSION_CONFLICT">;
}
~~~

The real contract lies in its **meaning**, not just its TypeScript shape:

- `findById()` must return a valid `Course` containing sufficient Aggregate data to run publication behavior.
- No lazy/persistent proxy collections cross the boundary.
- No ORM session or transaction object needs to be passed onward by the caller.
- `savePublished()` enforces `expectedVersion` on write to prevent overwriting stale snapshots.
- Not found returns `null`; database errors or invalid persisted rows **must not** be disguised as `null`.

This design suits write Use Cases. For a read-only dashboard, this port can be too heavy; we will use a projection in a later section.

### The Trap of an Interface "Returning Entity That Contains a Proxy"

~~~typescript
// ANTI-EXAMPLE: Type says Course, but runtime is an ORM object.
async findById(id: string): Promise<Course> {
  return orm.findCourse(id) as unknown as Course;
}
~~~

Type casting does not strip proxies, enforce invariants, or turn an ORM object into a real Domain Entity. The Repository must **map, reconstitute, and validate** domain objects using factories or constructors.

## 9. Persistence Adapter Manages the Session and Materializes Data

To illustrate ORM independence, the adapter defines a technical interface that **exists only in the persistence layer**.

~~~typescript
// adapters/persistence/DbClient.ts
export interface ReadSession {
  oneOrNone(
    sql: string,
    params: readonly unknown[]
  ): Promise<unknown | null>;

  many(
    sql: string,
    params: readonly unknown[]
  ): Promise<readonly unknown[]>;
}

export interface DbClient {
  // Implementation guarantees an appropriate read snapshot.
  withReadSnapshot<T>(
    work: (session: ReadSession) => Promise<T>
  ): Promise<T>;

  execute(
    sql: string,
    params: readonly unknown[]
  ): Promise<{ affectedRows: number }>;
}
~~~

The name `ReadSession` here **belongs solely to the adapter**, not a Use Case port. Implementations can use an ORM, SQL driver, or query runner inside a read-only transaction.

### Mapper Returns Pure Domain Data

~~~typescript
// adapters/persistence/CourseMapper.ts
import { Course, CourseStatus } from "../../domain/Course";

type CourseRow = Readonly<{
  courseId: string;
  ownerId: string;
  title: string;
  status: CourseStatus;
  version: number;
}>;

function record(value: unknown): Record<string, unknown> {
  if (value === null || typeof value !== "object" ||
      Array.isArray(value)) {
    throw new Error("INVALID_PERSISTED_ROW");
  }
  return value as Record<string, unknown>;
}

export function parseCourseRow(raw: unknown): CourseRow {
  const row = record(raw);

  const status =
    row.publication_state === "draft" ? "DRAFT" :
    row.publication_state === "published" ? "PUBLISHED" :
    null;

  if (typeof row.course_id !== "string" ||
      typeof row.owner_id !== "string" ||
      typeof row.title !== "string" ||
      status === null ||
      typeof row.version !== "number" ||
      !Number.isSafeInteger(row.version) ||
      row.version < 0) {
    throw new Error("INVALID_PERSISTED_COURSE");
  }

  return {
    courseId: row.course_id,
    ownerId: row.owner_id,
    title: row.title,
    status,
    version: row.version
  };
}

export function parseLessonIds(
  rawRows: readonly unknown[]
): readonly string[] {
  return Object.freeze(rawRows.map(raw => {
    const row = record(raw);
    if (typeof row.lesson_id !== "string" ||
        row.lesson_id.trim().length === 0) {
      throw new Error("INVALID_PERSISTED_LESSON");
    }
    return row.lesson_id;
  }));
}

export function hydrateCourse(
  row: CourseRow,
  lessonIds: readonly string[]
): Course {
  return new Course(
    row.courseId,
    row.ownerId,
    row.title,
    row.status,
    lessonIds
  );
}
~~~

The mapper does not return `CourseOrmEntity`, `PersistentCollection`, lazy proxies, or session-holding closures. It instantiates a **real `Course` instance** and lets the constructor guard invariants.

Parsing from `unknown` matters: calling a generic `query<CourseRow>()` in an ORM/SQL helper does **not** verify runtime data. For legacy schemas, corrupt data, new enums, and unexpected nulls, the mapper must catch issues rather than casting and passing them into the core.

## 10. Repository Loads Relations Before Closing the Session

~~~typescript
// adapters/persistence/SqlCourseRepository.ts
import {
  CourseRepository,
  LoadedCourse
} from "../../application/ports/CourseRepository";
import { Course } from "../../domain/Course";
import { DbClient } from "./DbClient";
import {
  hydrateCourse,
  parseCourseRow,
  parseLessonIds
} from "./CourseMapper";

export class SqlCourseRepository implements CourseRepository {
  constructor(private readonly db: DbClient) {}

  async findById(courseId: string): Promise<LoadedCourse | null> {
    return this.db.withReadSnapshot(async session => {
      const rawCourse = await session.oneOrNone(
        "SELECT course_id, owner_id, title, " +
        "publication_state, version " +
        "FROM courses WHERE course_id = $1",
        [courseId]
      );
      if (rawCourse === null) return null;

      const row = parseCourseRow(rawCourse);

      // Intentionally load data required for invariants inside adapter.
      const rawLessons = await session.many(
        "SELECT lesson_id " +
        "FROM course_lessons " +
        "WHERE course_id = $1 ORDER BY position, lesson_id",
        [courseId]
      );

      const lessonIds = parseLessonIds(rawLessons);
      const course = hydrateCourse(row, lessonIds);

      // After returning, the ORM/SQL session is closed by the adapter.
      return { course, version: row.version };
    });
  }

  async savePublished(
    course: Course,
    expectedVersion: number
  ): Promise<"SAVED" | "VERSION_CONFLICT"> {
    const state = course.snapshot();
    if (state.status !== "PUBLISHED") {
      throw new Error("COURSE_NOT_PUBLISHED");
    }

    const outcome = await this.db.execute(
      "UPDATE courses SET publication_state = 'published', " +
      "version = version + 1 " +
      "WHERE course_id = $1 AND version = $2 " +
      "AND publication_state = 'draft'",
      [state.id, expectedVersion]
    );

    return outcome.affectedRows === 1
      ? "SAVED"
      : "VERSION_CONFLICT";
  }
}
~~~

**Core boundary:** both the Course row and Lesson IDs are loaded **inside** `withReadSnapshot()`. Once `findById()` resolves, the Use Case receives a Domain `Course` with sufficient data for `publish()`, not an object promising to query later.

In this example, `withReadSnapshot()` is a **technical adapter contract**; the implementation must ensure `Course` and `Lessons` are read consistently with business requirements. Merely sharing a connection without controlling isolation **does not automatically guarantee** the same snapshot. Depending on the database, use a repeatable-read snapshot, a fully materialized single query, or appropriate locking/version checks.

### Important Note on Consistency

If someone adds a `Lesson` or changes status after the read, the loaded version becomes stale. `savePublished()` is safe only under the assumption that **any change affecting `Course` invariants increments the same version**. If lesson writes occur in another table without bumping the Course version, an optimistic version check may miss critical changes.

This is not a flaw of lazy or eager loading; it is an **Aggregate consistency** design requirement. Tie mutations to the lesson collection to the Aggregate's version/transaction or an equivalent mechanism.

### Do Not Load All Data When Only a Single Decision Is Needed

If the publication invariant only requires "has at least one Lesson," you could design a small snapshot or a consistently maintained `lessonCount` field instead of loading thousands of Lesson IDs. The choice depends on Aggregate definition and other behaviors `Course` requires. Never let `findById()` return an incomplete Aggregate hoping a lazy getter will load the rest later.

## 11. Use Case Knows Neither Transactions Nor Lazy Relations

~~~typescript
// application/PublishCourse.ts
import {
  CourseRepository
} from "./ports/CourseRepository";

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

  async execute(input: Readonly<{
    courseId: string;
    actorId: string;
  }>): Promise<PublishCourseResult> {
    if (!input.courseId.trim() || !input.actorId.trim()) {
      return { kind: "REJECTED", reason: "INVALID_INPUT" };
    }

    const loaded = await this.courses.findById(input.courseId);
    if (!loaded ||
        loaded.course.snapshot().ownerId !== input.actorId) {
      // Example obscures whether another user's resource exists.
      return {
        kind: "REJECTED",
        reason: "NOT_FOUND_OR_FORBIDDEN"
      };
    }

    const readiness = loaded.course.publicationReadiness();
    if (readiness === "NOT_DRAFT") {
      return { kind: "REJECTED", reason: "ALREADY_PUBLISHED" };
    }
    if (readiness === "NO_LESSONS") {
      return { kind: "REJECTED", reason: "NO_LESSONS" };
    }

    loaded.course.publish();

    const save = await this.courses.savePublished(
      loaded.course,
      loaded.version
    );

    if (save === "VERSION_CONFLICT") {
      return { kind: "REJECTED", reason: "VERSION_CONFLICT" };
    }

    return { kind: "PUBLISHED", courseId: loaded.course.id };
  }
}
~~~

The Use Case never calls `session.initialize()`, `orm.loadRelation()`, `entityManager.refresh()`, or `transaction.commit()`. It uses only the Repository contract, Domain Entity, and application result.

**Production improvement note:** this example loads the Course by ID before checking the owner. If data must be protected strictly even before loading, define a port such as `findOwnedById(courseId, actorId)` so the adapter applies scoping directly in the query. Other authorization policies (admin/editor) still belong in Application/Domain rather than delegating everything to the ORM.

On a version conflict, the in-memory `Course` object has transitioned to `PUBLISHED`, which **does not prove the database saved it**. Do not reuse this object as committed state; read a fresh Aggregate before deciding next steps.

## 12. Dedicated Read Path: Return Projections Instead of ORM Entities

A public course details page may need:

- Course ID, title.
- List of lesson titles and durations.
- Total lesson count, total duration.
- Allowed display status.

There is no need to load the Domain `Course` Aggregate and let the Presenter traverse lazy relations. A **query port** returning a plain read model is a better fit.

~~~typescript
// application/queries/CourseOverviewReader.ts
export type LessonSummary = Readonly<{
  lessonId: string;
  title: string;
  durationSeconds: number;
}>;

export type CourseOverview = Readonly<{
  courseId: string;
  title: string;
  lessons: ReadonlyArray<LessonSummary>;
}>;

export interface CourseOverviewReader {
  getPublished(
    courseId: string
  ): Promise<CourseOverview | null>;
}
~~~

`CourseOverview` is an **application read model**; it has no `publish()`, `enroll()`, or lazy collections. Another screen may require a different projection.

**Security note:** a port named `getPublished()` states the condition of returning only published courses. If visibility also depends on actor permissions, the input/port must accept verified actor context and apply corresponding access filters.

## 13. Read Adapter Uses One Planned Query

We can fetch the Course along with its Lessons in a single `LEFT JOIN` query; the adapter groups result rows into a projection.

~~~typescript
// adapters/persistence/SqlCourseOverviewReader.ts
import {
  CourseOverview,
  CourseOverviewReader,
  LessonSummary
} from "../../application/queries/CourseOverviewReader";
import { DbClient } from "./DbClient";

type OverviewRow = Readonly<{
  courseId: string;
  courseTitle: string;
  lessonId: string | null;
  lessonTitle: string | null;
  durationSeconds: number | null;
}>;

function toOverviewRow(raw: unknown): OverviewRow {
  if (raw === null || typeof raw !== "object" ||
      Array.isArray(raw)) {
    throw new Error("INVALID_COURSE_OVERVIEW_ROW");
  }

  const row = raw as Record<string, unknown>;
  const hasLesson = row.lesson_id !== null;

  if (typeof row.course_id !== "string" ||
      typeof row.course_title !== "string" ||
      (hasLesson && (
        typeof row.lesson_id !== "string" ||
        typeof row.lesson_title !== "string" ||
        typeof row.duration_seconds !== "number" ||
        !Number.isSafeInteger(row.duration_seconds) ||
        row.duration_seconds < 0
      )) ||
      (!hasLesson && (
        row.lesson_title !== null ||
        row.duration_seconds !== null
      ))) {
    throw new Error("INVALID_COURSE_OVERVIEW_ROW");
  }

  return {
    courseId: row.course_id,
    courseTitle: row.course_title,
    lessonId: hasLesson ? row.lesson_id as string : null,
    lessonTitle: hasLesson ? row.lesson_title as string : null,
    durationSeconds:
      hasLesson ? row.duration_seconds as number : null
  };
}

export class SqlCourseOverviewReader implements CourseOverviewReader {
  constructor(private readonly db: DbClient) {}

  async getPublished(
    courseId: string
  ): Promise<CourseOverview | null> {
    return this.db.withReadSnapshot(async session => {
      const raw = await session.many(
        "SELECT c.course_id, c.title AS course_title, " +
        "l.lesson_id, l.title AS lesson_title, " +
        "l.duration_seconds " +
        "FROM courses c " +
        "LEFT JOIN course_lessons l ON l.course_id = c.course_id " +
        "WHERE c.course_id = $1 " +
        "AND c.publication_state = 'published' " +
        "ORDER BY l.position, l.lesson_id",
        [courseId]
      );

      const rows = raw.map(toOverviewRow);
      if (rows.length === 0) return null;

      const first = rows[0];
      const lessons: LessonSummary[] = rows.flatMap(row => {
        if (row.courseId !== first.courseId ||
            row.courseTitle !== first.courseTitle) {
          throw new Error("INCONSISTENT_COURSE_PROJECTION");
        }

        if (row.lessonId === null) return [];
        return [{
          lessonId: row.lessonId,
          title: row.lessonTitle as string,
          durationSeconds: row.durationSeconds as number
        }];
      });

      return Object.freeze({
        courseId: first.courseId,
        title: first.courseTitle,
        lessons: Object.freeze(lessons.map(
          item => Object.freeze(item)
        ))
      });
    });
  }
}
~~~

By the time `getPublished()` returns, every `LessonSummary` already exists in a plain array; **there is no promise of further queries when the Presenter iterates the list**.

**Illustrative schema assumption:** `course_lessons` has `lesson_id, title, duration_seconds, position`; the query returns aliases matching the code. For a published Course with no Lessons (due to corrupt legacy data), `LEFT JOIN` produces one row with null lesson fields, resulting in an empty array in the projection. You can turn that case into a data error if domain invariants mandate at least one Lesson; read projections should not quietly mask critical data corruption.

### When `JOIN` Is Not the Optimal Solution

A `LEFT JOIN` query is easy to understand, yet not always the best choice:

- A `Course` with multiple 1–N relations joined simultaneously can cause a **Cartesian explosion** (row multiplication).
- Paginating `Course` over joined results can truncate lessons or duplicate courses if rows are sliced before grouping.
- You may need **two planned queries**: fetch `Course` IDs for one page, then batch-load Lessons with `WHERE course_id IN (...)`.
- You may use SQL aggregates, pre-stored read models, or materialized views when real workloads require them.

**The criterion is bounded query count and accurate data**, not necessarily "one query at all costs."

## 14. Use Case Reads Projection and Presenter Renders Plain Data

~~~typescript
// application/GetCourseOverview.ts
import {
  CourseOverview,
  CourseOverviewReader
} from "./queries/CourseOverviewReader";

export type GetCourseOverviewResult =
  | Readonly<{ kind: "FOUND"; output: CourseOverview }>
  | Readonly<{ kind: "NOT_FOUND" }>
  | Readonly<{ kind: "INVALID_INPUT" }>;

export class GetCourseOverview {
  constructor(private readonly reader: CourseOverviewReader) {}

  async execute(
    input: Readonly<{ courseId: string }>
  ): Promise<GetCourseOverviewResult> {
    if (!input.courseId.trim()) {
      return { kind: "INVALID_INPUT" };
    }

    const overview = await this.reader.getPublished(input.courseId);
    return overview
      ? { kind: "FOUND", output: overview }
      : { kind: "NOT_FOUND" };
  }
}
~~~

The Presenter simply transforms already-loaded data into a View Model:

~~~typescript
// adapters/web/CourseOverviewPresenter.ts
import {
  CourseOverview
} from "../../application/queries/CourseOverviewReader";

export type CourseOverviewViewModel = Readonly<{
  heading: string;
  lessonCountText: string;
  totalDurationText: string;
  lessons: ReadonlyArray<Readonly<{
    id: string;
    title: string;
    durationText: string;
  }>>;
}>;

function minutesText(seconds: number): string {
  return Math.ceil(seconds / 60) + " minutes";
}

export function presentCourseOverview(
  output: CourseOverview
): CourseOverviewViewModel {
  const totalSeconds = output.lessons.reduce(
    (sum, lesson) => sum + lesson.durationSeconds,
    0
  );

  return {
    heading: output.title,
    lessonCountText: output.lessons.length + " lessons",
    totalDurationText: minutesText(totalSeconds),
    lessons: output.lessons.map(lesson => ({
      id: lesson.lessonId,
      title: lesson.title,
      durationText: minutesText(lesson.durationSeconds)
    }))
  };
}
~~~

Here:

- The Use Case does not import HTTP, UI frameworks, or SQL.
- The Presenter does not import ORMs, call `await lesson.load()`, or require a transaction.
- The View Model holds strings and display numbers; Domain knows nothing about "minutes" or locale.
- The rounding formula in the example is a display convention. If the product needs hours/minutes or another language, the Presenter changes without touching the Repository or Domain.

**Do not use a View Model for business decisions** such as issuing certificates or calculating tuition. It is presentation data, not an Aggregate.

## 15. Session Lifetime Belongs to the Adapter, Never Passed Across Ports

There are three common design patterns:

| Design | Outcome | Assessment |
| --- | --- | --- |
| Repository returns ORM proxy and keeps session open through Presenter | Relations can lazy-load during rendering | Leaked responsibility, hidden queries, N+1 |
| Repository returns ORM proxy while session closes | Fails easily when accessing unloaded relations | Missing data upon leaving boundary |
| Repository/Reader loads required data, maps to plain Entity/DTO, closes session | Core and Presenter need no ORM | **Preferred default** |

**Do not pass `Session` into a Use Case:**

~~~typescript
// ANTI-EXAMPLE
interface CourseRepository {
  findById(
    id: string,
    session: HibernateSession
  ): Promise<CourseOrmEntity>;
}
~~~

**Nor let a Domain Entity hold a loader callback:**

~~~typescript
// ANTI-EXAMPLE
class Course {
  constructor(
    readonly id: string,
    private readonly loadLessons: () => Promise<LessonOrmEntity[]>
  ) {}

  async lessons() {
    return this.loadLessons(); // Domain now knows I/O and ORM rows.
  }
}
~~~

A Domain Entity can have asynchronous behavior in other models, yet **relying on an ORM/SQL loader to uphold its own invariants** signals an unclear boundary.

### Can Pure Lazy Closures Be Used?

A thunk performing pure computation over already-loaded data is not equivalent to ORM lazy loading. If it performs no I/O, requires no session, and breaks no invariants, that is a different matter. The problem here is **hidden I/O and persistence state** sneaking into the Domain or Presenter.

## 16. Required Data Must Be Defined Before the Query Boundary

Do not "push the whole object graph" into memory to fix every lazy-loading failure. Instead, specify upfront **what each Use Case actually needs**.

For example:

| Use Case | Minimal Data | Appropriate Fetch Plan |
| --- | --- | --- |
| `PublishCourse` | Course status, owner, Lesson membership or count, version | Aggregate snapshot |
| `GetCourseOverview` | Title, Lesson title/duration | Read projection |
| `ListPublishedCourses` | ID, title, summary, `lessonCount`, cursor | Batched/card projection |
| `CalculateEnrollmentEligibility` | Course requirements and learner snapshot | Read Aggregates/snapshots per policy |
| `ExportCourseSyllabus` | Course, Lesson ordering, exportable content | Export read port with streaming/batching if large |

**Design ports around needs**, rather than adding `include: string[]` parameters to every Repository. If Application must know ORM relationship names, the technical boundary is still exposed.

Example port to avoid:

~~~typescript
// ANTI-EXAMPLE
interface CourseRepository {
  findById(
    courseId: string,
    include: string[],
    session: unknown
  ): Promise<unknown>;
}
~~~

Relation names, sessions, and untyped objects couple the Use Case to the ORM and make testing difficult.

A semantically clear port is better:

~~~typescript
interface CoursePublicationReader {
  getPublicationSnapshot(
    courseId: string
  ): Promise<PublicationSnapshot | null>;
}
~~~

or a complete Aggregate Repository if scope and cost are reasonable. **You do not need a new port for every SQL tweak**, but ensure ports genuinely reflect the caller's needed capability.

## 17. Loading Strategy: A Deliberate Decision in the Persistence Adapter

There are several ways to load data without letting proxies escape:

### 17.1. On-Demand Eager Fetch

The adapter knows `Lessons` are needed for a Use Case and configures the appropriate ORM fetch/join. While the mapper runs, it traverses all needed data **inside the session**, then builds pure Domain Entities or DTOs.

### 17.2. Explicit Load Within the Same Boundary

The adapter reads `Course`, then reads `Lessons` with an explicit SQL statement, then maps. `SqlCourseRepository.findById()` in Section 10 illustrates this option.

### 17.3. Batch Loading for Multiple Courses

The adapter fetches the list of Courses first, then queries Lessons for all Course IDs:

~~~sql
SELECT course_id, lesson_id, title, position
FROM course_lessons
WHERE course_id IN (:courseIds)
ORDER BY course_id, position, lesson_id;
~~~

The adapter groups rows into a map keyed by Course ID. This can cut `1+N` queries down to a bounded number of queries, while respecting parameter/batch-size limits of the database.

### 17.4. SQL Projection for Screens

Queries return only fields requested by the Use Case; no full Aggregate reconstitution, no lazy collections.

### 17.5. Aggregate Queries Instead of Loading Collections

If only the lesson count is needed, use `COUNT(*)` or a consistently updated read model:

~~~sql
SELECT c.course_id, c.title, COUNT(l.lesson_id) AS lesson_count
FROM courses c
LEFT JOIN course_lessons l ON l.course_id = c.course_id
WHERE c.publication_state = 'published'
GROUP BY c.course_id, c.title;
~~~

Choose a strategy based on data size, query plans, isolation, and consistency needs; **`EAGER` is not automatically better than `LAZY`**.

## 18. Eager Loading Pitfalls: Too Much Data and Row Multiplication

"Turning on eager for every relation" creates new issues:

- A Course has 100 Lessons, each Lesson has 20 Resources, and each Resource has 30 Events: deep joins can multiply row counts massively.
- ORM materialization must deduplicate thousands of rows into an object graph.
- Serialization may accidentally return unneeded or sensitive data.
- Pagination using `LIMIT/OFFSET` over joined rows can truncate Lessons or duplicate Courses.
- Read transactions or connections stay open longer than necessary.

### Process for Choosing a Fetch Plan

1. Identify the exact **data the Use Case uses**.
2. Determine whether it is an Aggregate protecting invariants or a read-only projection.
3. Choose one or a few well-planned queries, considering batching.
4. Materialize and strip ORM objects/proxies before returning.
5. Measure **query count, latency, rows scanned, memory** using realistic data volumes.
6. Test after the session has closed.
7. For paginated screens, **paginate `Course` IDs first**, then batch-load relations for that exact page.

Do not measure performance by query count alone. One giant query returning 100,000 rows can perform worse than three small, properly indexed queries.

## 19. Combining Read Snapshots, Transactions, and Optimistic Concurrency

Lazy loading and session lifetime are architectural and performance issues; yet when splitting reads, you must ensure results meet consistency requirements.

Example with two queries:

~~~text
T1: read Course (version=7, status=DRAFT)
T2: another actor adds/removes a Lesson and bumps version to 8
T3: read Lesson IDs (new set)
T4: construct Course pairing old status + new Lessons
~~~

Without snapshot isolation or proper version checks, an Aggregate can be reconstituted from **two different points in time**. Even without lazy proxies, data can still be wrong.

Approaches depending on requirements:

- Load via a single query having a consistent database snapshot.
- Use a read-only transaction with appropriate isolation; exact isolation level names and guarantees depend on the DB.
- Read version before/after and bounded-retry on change; this must be designed carefully against races and is not automatically sufficient for all cases.
- On write, enforce `expectedVersion`/optimistic concurrency to avoid updating on stale snapshots.
- Across multiple Aggregates, distinguish which invariants require strong consistency and which allow eventual consistency.

**Never** treat "sharing a connection" as a guarantee of sharing a snapshot. Nor hold a transaction open while a user views a UI just because the Presenter wants to lazy-load.

### Writes and Outbox

If publishing a Course must emit a `CoursePublished` event, the adapter can use a **transactional outbox** to write both state and event in one transaction. The Presenter knows nothing of that transaction. A simple Repository port can evolve into a guaranteed business-commit port without bringing `Prisma.TransactionClient` into Application.

## 20. Caching and Serialization Can Also Leak Proxies

ORM proxies do not appear only in Presenters:

- Serializing ORM objects directly to JSON.
- Putting ORM entities into distributed caches or web sessions.
- Placing ORM models inside event messages.
- Passing ORM objects to background jobs after a request.
- Sending objects across workers or threads.
- Keeping an entity alive across long-lived transactions.

These scenarios risk lazy-initialization errors, stale data, omitted fields, circular references, or serialization accidentally triggering I/O.

**Safety rule:** at boundaries, convert objects into **pure, explicit data with clear ownership and contract versioning**.

Example message payload:

~~~typescript
type CoursePublishedEvent = Readonly<{
  eventId: string;
  courseId: string;
  occurredAtEpochMs: number;
}>;

// Never put a raw CourseOrmEntity or lazy relation into an event.
~~~

Think separately about cached data becoming stale; detaching an ORM entity does not magically provide cache invalidation or consistency. Adapters own appropriate storage and versioning mechanisms.

## 21. Session-Independent Testing with Fake Repositories

### 21.1. Use Case Works with a Pure Domain Entity

~~~typescript
// tests/PublishCourse.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import { Course } from "../domain/Course";
import { PublishCourse } from "../application/PublishCourse";
import {
  CourseRepository
} from "../application/ports/CourseRepository";

test("Use Case publishes Course without an ORM session", async () => {
  const course = new Course(
    "course-1", "owner-1", "Clean Architecture",
    "DRAFT", ["lesson-1"]
  );

  const calls: string[] = [];
  const repository: CourseRepository = {
    findById: async () => {
      calls.push("find");
      return { course, version: 5 };
    },
    savePublished: async () => {
      calls.push("save");
      return "SAVED";
    }
  };

  const result = await new PublishCourse(repository).execute({
    courseId: "course-1",
    actorId: "owner-1"
  });

  assert.deepEqual(result, {
    kind: "PUBLISHED",
    courseId: "course-1"
  });
  assert.deepEqual(calls, ["find", "save"]);
  assert.deepEqual(course.lessonIds(), ["lesson-1"]);
});
~~~

This test proves the Use Case needs only the port and Domain Entity. It does **not** prove the real adapter detaches proxies properly; that belongs to adapter tests.

### 21.2. Rejecting Early When the Aggregate Lacks Data

~~~typescript
test("Empty Course does not issue a save", async () => {
  const course = new Course(
    "course-1", "owner-1", "Clean Architecture",
    "DRAFT", []
  );

  let writes = 0;
  const repository: CourseRepository = {
    findById: async () => ({ course, version: 5 }),
    savePublished: async () => {
      writes++;
      return "SAVED";
    }
  };

  const result = await new PublishCourse(repository).execute({
    courseId: "course-1",
    actorId: "owner-1"
  });

  assert.deepEqual(result, {
    kind: "REJECTED",
    reason: "NO_LESSONS"
  });
  assert.equal(writes, 0);
});
~~~

If the Repository returned an under-loaded `Course` and silently lazy-loaded on `publicationReadiness()`, pure-fake tests might miss the adapter bug. That is why the next test at the integration boundary is necessary.

## 22. Adapter Testing: Close the Session Before Using the Result

Key objective: **once the repository call finishes, no hidden queries must be required to use the returned Entity**.

### Fake Session Verifying Materialization

~~~typescript
// tests/SqlCourseRepository.test.ts (illustrative)
import test from "node:test";
import assert from "node:assert/strict";
import { DbClient } from "../adapters/persistence/DbClient";
import {
  SqlCourseRepository
} from "../adapters/persistence/SqlCourseRepository";

test("Repository materializes Lesson IDs before closing session", async () => {
  let sessionOpen = false;
  let queries = 0;

  const db: DbClient = {
    withReadSnapshot: async work => {
      sessionOpen = true;
      try {
        return await work({
          oneOrNone: async () => {
            assert.equal(sessionOpen, true);
            queries++;
            return {
              course_id: "course-1",
              owner_id: "owner-1",
              title: "Clean Architecture",
              publication_state: "draft",
              version: 5
            };
          },
          many: async () => {
            assert.equal(sessionOpen, true);
            queries++;
            return [{ lesson_id: "lesson-1" }];
          }
        });
      } finally {
        sessionOpen = false;
      }
    },
    execute: async () => ({ affectedRows: 1 })
  };

  const repository = new SqlCourseRepository(db);
  const loaded = await repository.findById("course-1");

  assert.ok(loaded);
  assert.equal(sessionOpen, false);
  assert.equal(queries, 2);

  // These calls require no DB or session.
  assert.equal(loaded.course.publicationReadiness(), "READY");
  assert.deepEqual(loaded.course.lessonIds(), ["lesson-1"]);
  assert.equal(queries, 2);
});
~~~

This test verifies the **example adapter design**: two queries run before `findById()` returns, leaving only a pure domain object afterward.

It does not replace an **integration test with a real ORM**, because fakes do not fully simulate proxies, identity maps, or lazy relations. With a lazy-loading ORM, add a test that seeds data, invokes the real repository, closes the session/request scope, and exercises every required Entity behavior.

### Testing Persisted Data Errors

~~~typescript
test("Repository does not turn invalid-status row into Course", async () => {
  const db: DbClient = {
    withReadSnapshot: async work => work({
      oneOrNone: async () => ({
        course_id: "course-1",
        owner_id: "owner-1",
        title: "Clean Architecture",
        publication_state: "unknown",
        version: 5
      }),
      many: async () => [{ lesson_id: "lesson-1" }]
    }),
    execute: async () => ({ affectedRows: 1 })
  };

  await assert.rejects(
    () => new SqlCourseRepository(db).findById("course-1"),
    /INVALID_PERSISTED_COURSE/
  );
});
~~~

An invalid row is a **persistence contract / data integrity error**, not a missing `Course`. Never swallow the exception and return `null`.

## 23. Testing the Presenter Without Any Path to the ORM

~~~typescript
// tests/CourseOverviewPresenter.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import {
  presentCourseOverview
} from "../adapters/web/CourseOverviewPresenter";

test("Presenter processes only plain projection", () => {
  const view = presentCourseOverview({
    courseId: "course-1",
    title: "Clean Architecture",
    lessons: [
      {
        lessonId: "lesson-1",
        title: "Dependency Rule",
        durationSeconds: 90
      },
      {
        lessonId: "lesson-2",
        title: "Use Case",
        durationSeconds: 150
      }
    ]
  });

  assert.equal(view.heading, "Clean Architecture");
  assert.equal(view.lessonCountText, "2 lessons");
  assert.equal(view.totalDurationText, "4 minutes");
  assert.deepEqual(
    view.lessons.map(item => item.durationText),
    ["2 minutes", "3 minutes"]
  );
});
~~~

No database, session, or ORM entity mocks are needed. The Presenter knows only the DTO published by Application and how to turn it into a View Model.

**Careful with durations:** individual lessons round 90 seconds up to 2 minutes and 150 seconds up to 3 minutes; the 240-second total displays as 4 minutes. The displayed total can differ from the sum of rounded rows. This is a presentation rule that must be documented explicitly, not a database bug.

## 24. Integration Tests: Catching N+1, Session Leaks, and Bad Fetch Plans

Unit tests are necessary but insufficient. Against a real ORM/DB, test these scenarios:

| Scenario | What to Verify |
| --- | --- |
| **Closed session** | No lazy-loading exceptions when using Domain Entities/DTOs returned from ports |
| **Multiple Courses** | Query count does not grow to `1+N` when rendering 10/50/100 Courses |
| **Course without Lessons** | DTO contains empty array or invariant error per contract |
| **Course with many Lessons** | No duplicates, missing items, or wrong ordering caused by joins |
| **Pagination** | Does not truncate Lessons or repeat Courses due to `LIMIT` on joined rows |
| **Concurrent update** | Read snapshot and `expectedVersion` handled consistently |
| **Corrupt row data** | Mapper rejects it without letting proxies or bad data into Domain |
| **Lazy properties in serializer** | Serialization issues no SQL outside the adapter |
| **Over-fetching** | Does not load unnecessary relationships or large fields |
| **Transaction/connection scope** | Does not hold sessions open beyond intended boundaries |

### Counting Queries Intentionally

Enable query logging/instrumentation in the adapter during integration tests. Compare query counts for `N=1` and `N=20` over the same data shape:

~~~text
Illustrative N+1 condition:
  N=1  -> 2 queries
  N=20 -> 21 queries

Batched/materialized querying:
  N=1  -> 2 queries
  N=20 -> 2–4 queries depending on batch/pagination strategy
~~~

Do not hardcode an exact query number as a universal pass criterion across drivers, caches, or configs. Tests should protect **bounded growth, absence of queries outside adapters, and data correctness**.

A concurrency test against a real database should create controlled contention (barriers, two transactions) rather than calling `sleep()` and hoping for a race.

## 25. Common Mistakes and Fixes

| Symptom | Why Dangerous | Fix |
| --- | --- | --- |
| Domain Entity extends ORM entity | Domain tied to lifecycle/annotations/proxies | Separate Domain Entity, mapper in adapter |
| Repository returns `CourseOrmEntity` pretending to be `Course` | Deceives invariants and types; lazy session leaks | Materialize true Domain Entity before returning |
| Presenter calls `await course.lessons` | SQL may run during render; session-closed failures | Return Use Case Output / View Model from plain projection |
| OSIV used to mask all lazy-loading errors | Hides coupling, N+1, long-held connections | Design fetch plans and mapping in adapter |
| `EAGER` on every relation | Over-fetching, join explosion, broken pagination | Fetch on demand, query projections/batches |
| Each item lazy-loads its collection | N+1 | Batch fetch, aggregate/query port |
| Use Case calls ORM `initialize()` | Tech dependency, wrong boundary | Adapter loads relations before returning |
| DTO contains a `loadLessons()` function | DTO still carries hidden I/O loader | Return materialized value arrays |
| Casting `as Course` on an ORM object | Only type-casts, builds no invariants | Domain constructor/factory + runtime validation |
| ORM session stored in singleton Presenter | Uncontrollable lifetime/contention | Pure Presenter and adapter-local session |
| Multi-step queries lacking proper snapshot | Aggregate assembled from different points in time | Explicit read transaction/consistency strategy |
| Not incrementing version when child relation changes | Optimistic lock misses updates | Aggregate version stays consistent across major changes |
| `JOIN` every relation then `LIMIT` | Cuts pages mid-child-rows | Paginate root IDs then batch-load relations |
| DB timeout returned as `null` | Wrong not-found semantics | Classify storage errors and outcomes |
| Serializing whole ORM graph | Data leaks, recursion, hidden queries | Purpose-built DTOs/outputs |

**Remember:** an ORM is just an outer-ring tool. There is no need to condemn lazy loading absolutely; define where it is **allowed to exist and terminate**.

## 26. Refactoring a System Dependent on ORM Sessions

A legacy system may return ORM Entities directly from repositories and let controllers serialize them:

~~~typescript
// ANTI-EXAMPLE: HTTP returns ORM object.
const course = await ormRepository.findOneById(courseId);
return res.json(course);
~~~

Step-by-step refactoring:

1. **Record actual behavior and queries.** Enable SQL logging, measure query counts, and spot endpoints hitting session-closed or N+1 errors.
2. **Identify what data each Use Case needs.** Separate write commands needing Aggregates from read queries needing projections.
3. **Define inner output ports.** E.g., `CourseRepository.findById` returns Domain `Course`; `CourseOverviewReader.getPublished` returns a plain DTO.
4. **Write mappers in persistence adapters.** Convert ORM rows into Domain Entities/VOs or DTOs; avoid returning proxies.
5. **Choose loading strategies intentionally.** Fetch required relations inside the adapter, batching across multiple roots.
6. **Keep sessions/transactions in adapters.** Never pass sessions, `EntityManager`, or ORM contexts into Use Cases or Presenters.
7. **Move Presenters to plain Output Models.** Do not load relations while formatting JSON/HTML.
8. **Add unit and integration tests.** Specifically test post-session closure, query counts, pagination, and concurrency.
9. **Gradually reduce reliance on OSIV if appropriate.** Change runtime configuration only once flows are verified.
10. **Enforce architecture rules** so domain/application never import ORMs or adapters.

~~~mermaid
flowchart TD
    OLD["ORM entity + lazy proxy leaks into controller"] --> STUDY["Identify behaviors and queries"]
    STUDY --> PATH{"What is the goal?"}
    PATH -- "Write command with invariants" --> AGG["Repository loads full Aggregate"]
    PATH -- "Screen / report" --> PROJ["Query port returns projection"]
    AGG --> MAP["Mapper in persistence adapter"]
    PROJ --> MAP
    MAP --> CLEAN["Pure Entity / Output<br/>needs no session"]
    CLEAN --> TEST["Test closed session, N+1, consistency"]
    TEST --> UI["Presenter never touches ORM"]
~~~

The goal of refactoring is not necessarily replacing the ORM or banning all lazy loading inside persistence. The goal is to **return query control to the layer that knows how to query, and provide stable data to the core and Presenters**.

## 27. Code Review Checklist

- [ ] Repository ports return **pure Domain Entities/Value Objects or read models**, never ORM proxies/rows.
- [ ] Sessions/transactions start and finish inside adapters; Use Cases never pass `EntityManager`.
- [ ] Domain Entities contain no `Promise<OrmRelation>`, lazy callbacks, or persistence-only decorators/annotations.
- [ ] Data needed for Aggregate invariants is fully loaded under a valid snapshot before the Repository returns.
- [ ] Presenters never invoke lazy properties, ORM services, or database queries.
- [ ] Dedicated read/query ports exist when screens only need projections.
- [ ] Whole object graphs are not eagerly loaded without intent.
- [ ] N+1 is observed via query logging/tests at realistic data scales.
- [ ] Pagination does not slice across joined child rows or duplicate roots.
- [ ] Mappers validate persisted data before reconstituting Domain Entities.
- [ ] Type casts are never used to treat ORM rows as Entities without invariant checks.
- [ ] Not-found, corrupt-data, and connection errors are separated.
- [ ] Consistency guarantees match multi-query reads and multi-table writes.
- [ ] Optimistic versions reflect significant changes within Aggregate scope.
- [ ] Serialization and caching never store or push ORM proxies to outer layers.
- [ ] Unit tests cover Domain/Use Case/Presenter, and integration tests cover real adapters.
- [ ] The Dependency Rule is enforced via import rules / architecture tests.

## 28. Applied Questions

**A.** A Presenter works when OSIV is enabled, yet fails with "session closed" when OSIV is disabled. Is this primarily an ORM bug or a boundary bug?

*Answer:* The ORM may be reporting a lifecycle error accurately, while designing the Presenter to need a lazy session is a **boundary issue**. Materialize data inside the persistence adapter and return pure output.

**B.** A 50-course listing page executes 51 SQL queries because it fetches Lessons inside a loop. Must the fix turn on `EAGER` for every relation?

*Answer:* No. You can use a count projection, batch query, bounded fetch join, or tailored adapter query. Choose based on required data and cost.

**C.** A Repository returns an object typed as `Course`, yet at runtime it is an ORM model cast via `as unknown as Course`. Does this satisfy Clean Architecture?

*Answer:* No. Casting neither strips ORM proxies/sessions nor establishes Entity behavior/invariants. Use a mapper/factory to instantiate a real Domain `Course`.

**D.** A Use Case needs only lesson titles and total duration. Should it load the full `Course` Aggregate including all lesson contents?

*Answer:* Usually not. A read port projection or aggregate query is more efficient and session-independent.

**E.** An ORM loads `Course` in query 1 and `Lessons` in query 2 over the same connection. Is a consistent snapshot guaranteed?

*Answer:* Not necessarily. Depending on isolation and database, data may change between queries. You need a read snapshot, version check, or another consistency mechanism per invariants.

**F.** A `Course` is fully materialized by the mapper and the session is closed, yet someone else updates the Course right afterward. Is the Entity still "correct"?

*Answer:* It is a valid domain snapshot as of read time, though **stale** relative to current database state. Writes require appropriate versioning/transactions; displays must decide freshness per requirements.

**G.** A screen paginates 10 Courses using `LEFT JOIN lessons LIMIT 10`. What can go wrong?

*Answer:* The limit applies to **joined rows**, not necessarily 10 Courses. It can truncate a Course's Lessons or return fewer Courses; paginate root IDs first and batch-load relations, or design an appropriate query.

**H.** A Presenter receives a DTO containing `loadLessons: () => Promise<Lesson[]>`. Since it imports no ORM, is it clean?

*Answer:* Not necessarily. The DTO still embeds a hidden I/O loader, coupling the Presenter to query lifetimes. For presentation data, returning a materialized array or an explicit paginated use case is better.

**I.** When a Course has no Lessons and is about to be published, should the Use Case call ORM `initialize(course.lessons)`?

*Answer:* No. The Repository contract must supply an Aggregate with enough data for the Domain to decide; the Use Case should never manipulate an ORM session.

**J.** A cache stores raw ORM Entities that are later consumed by a background worker. What are the risks?

*Answer:* Proxies can lose their session, serialization can alter data, lazy loading can issue unwanted queries, and cache entries go stale. Store versioned snapshots/DTOs with an explicit invalidation policy.

**K.** Use Case unit tests pass with a fake Repository, yet production hits N+1. What must be added?

*Answer:* Integration/performance tests for the persistence adapter against a real ORM/DB with varying Course counts, query instrumentation, and query-count/latency assertions.

**L.** If an ORM supports dynamic fetch graphs, should `include: string[]` be added to the application Repository interface so the Use Case picks relations?

*Answer:* Avoid by default. Ports should reflect data needed for business goals while fetch graphs stay in the adapter. If read needs truly diverge, split out meaningful projection/read ports or dedicated contracts.

## 29. Summary

**Lazy loading is a persistence technique; dependency on a lazy session should never become a property of Domain Entities, Use Cases, or Presenters.**

- **ORM sessions, proxies, and fetch strategies belong to the persistence adapter.** Data querying must complete or be explicitly bounded before results cross a port.
- **Repositories for write commands** should return Aggregates reconstituted with all data required to enforce invariants; never let Entities load DB relations themselves.
- **Query/read ports for screens** should return plain projections with exact needed fields, avoiding N+1 and keeping ORMs out of Presenters.
- **OSIV can hide session-closed errors without fixing coupling**; it can also let queries appear in templates and serializers.
- **Do not default to `EAGER` everywhere.** Pick loading strategies using real data, batching, aggregation, pagination, and intentional fetch plans.
- **Consistency still matters:** multi-query reads need appropriate snapshots/isolation; writes need versions/transactions matching invariants.
- **Testing must span boundaries:** unit tests for Domain/Use Case/Presenter, post-session-closure adapter integration tests, query-count/performance tests, and architecture tests.

Before letting any object leave a Repository, ask: **"Is all the data the consumer needs truly present already, or will accessing a property later secretly call the database and demand an open session?"** If a session is still required, the persistence boundary is not encapsulated cleanly enough.
