# Distinguishing Read Projection Needs from Loading Domain Models for Mutation

## 1. One Piece of Data, Two Very Different Needs

In **Clean Architecture**, repositories and gateways are mechanisms for accessing data or external services through **ports owned by the policy side**. Adapters implement ports using SQL, ORMs, HTTP, or a specific technology. Thanks to the **Dependency Rule**, entities and use cases do not need to know where data is stored or fetched from.

However, not every operation that accesses data should **load a full entity/aggregate**. Consider two requirements on a learning platform:

1. **Browse course list:** display title, tuition fee, and remaining seats of published courses. The user does not mutate business state.
2. **Change course capacity:** a manager reduces seats from 30 to 25. The system must ensure capacity does not drop below already accepted enrollments and must not modify an archived course.

The first requirement typically needs a **read projection**: a data structure containing only the fields useful for the screen/query. The second requirement needs a **domain model** to execute behavior and enforce invariants before saving changes.

Using the same `load entity -> fetch all relations -> map to DTO` path for every listing screen can fetch excessive data and allocate unnecessary objects. Conversely, using a listing DTO containing only `capacity` and `acceptedCount` to update the database directly can bypass business rules or cause lost updates under concurrent operations.

**Central design question:** is this use case merely **observing a view of data**, or must it **make a state-changing decision protected by invariants**?

### Learning Objectives

After this lesson, learners will be able to:

- Distinguish **read projection**, **domain entity/aggregate**, **repository**, and **gateway port**.
- Choose return data types suited to query versus command needs.
- Design read/write port pairs in use-case vocabulary without leaking ORM or SQL.
- Understand why projections can be optimized with `SELECT`, `JOIN`, indexes, caches, and pagination, yet never replace aggregates on business updates.
- Protect mutations with domain invariants, transactions, unique constraints, and **optimistic concurrency**.
- Independently test domain rules, read mappers, and safe persistence under concurrent requests.

## 2. Foundational Concepts

| Concept | Goal | Typically contains | Must not assume |
| --- | --- | --- | --- |
| **Read projection / read model** | Return data tailored to one query's viewpoint | Display fields, aggregated counts, mapped statuses | Full aggregate behavior or invariants |
| **Domain entity** | Represent an object with identity and lifecycle | State, behavior, rules, and identifier | 1:1 match with SQL row or JSON response |
| **Aggregate** | Protect a group of invariants within a consistency boundary | Aggregate root and state needed for mutation checks | Multiple tables = one aggregate, or one aggregate = one table |
| **Aggregate repository** | Reconstitute and save domain objects by identity/transaction | `findById`, `save`, or semantic write operations | Must return ORM entities or support every reporting query |
| **Query/read gateway** | Supply optimized data for a read use case | `listPublished`, `findSummary`, `search` | Must reconstitute the entire domain model |
| **Other outbound gateway** | Use capabilities outside the application | Payment client, mail sender, pricing API | Defaults to a database repository |

A **Repository** is usually an abstraction simulating a collection of entities/aggregates by identity. A **Gateway** is a general term for an external capability the application needs; a specialized query port can also be called a read repository. Names matter far less than **contracts, ownership, and behavioral guarantees**.

### 2.1. Projection Does Not Mean "Unchecked Data"

Projections must still enforce request and result conditions: expose only published courses, return only data belonging to permitted tenants/users, never leak internal notes, and never convert large monetary amounts to floating-point numbers that lose precision. Just because a query is read-only **does not mean business or security policies vanish**.

The difference is that a projection **must not be used like an aggregate authorized to perform state transitions** when it lacks the facts and behavior protecting invariants.

## 3. How CQS, CQRS, and Clean Architecture Relate

**Command–Query Separation (CQS)** distinguishes state-mutating operations from observation operations:

- **Query** asks "what is the current state / list page?" and, by standard contract, causes no business mutations.
- **Command** requests "change capacity / enroll in course"; outcomes must obey invariants and be durably recorded safely.

**CQRS (Command Query Responsibility Segregation)** extends this idea to the model or component level: the read side and write side may use different structures. However, **using projections for queries and aggregates for commands does not force deploying two microservices or two databases**.

~~~mermaid
flowchart TB
  Client["HTTP / CLI"]
  Client --> Query["BrowseCourses use case<br/>read-only"]
  Client --> Command["ChangeCapacity use case<br/>business mutation"]

  subgraph Core["Application & Domain — inner ring"]
    Query --> ReadPort["PublishedCourseCards port"]
    Command --> WritePort["CourseOfferingRepository port"]
    Command --> Domain["CourseOffering aggregate"]
  end

  subgraph Outer["Interface adapters & infrastructure — outer ring"]
    ReadAdapter["SQL projection adapter"]
    WriteAdapter["SQL aggregate adapter"]
  end

  ReadAdapter -. "implements" .-> ReadPort
  WriteAdapter -. "implements" .-> WritePort
  ReadAdapter --> DB[("Same database is fine")]
  WriteAdapter --> DB
~~~

At runtime, the use case calls through the port to the adapter. At import level, **the adapter depends on the port in the inner ring**; `CourseOffering` never imports an ORM, framework, or SQL adapter.

When read volume grows, projections can be served from a replica, cache, or dedicated read database. That introduces requirements around **data freshness, event delivery, lag monitoring, and schema compatibility**; creating a DTO alone does not automatically create a distributed CQRS system.

## 4. Choosing the Path by Business Responsibility

| Question | Read projection | Load aggregate for mutation |
| --- | --- | --- |
| Goal | Quickly return data needed for display/aggregation | Make decisions and update valid state |
| Return type | Specialized DTO/query result | Entity/aggregate with domain behavior |
| Fields included | Only fields needed for the screen or report | All facts required to enforce related invariants |
| Where rules apply | Read use case + query predicates/access policies | Entity/domain service + use case/transaction |
| Common SQL techniques | `SELECT` with projections, filters, sorts, pagination, aggregation | Load by identity, locks/versions, conditional updates |
| Consistency | Can tolerate lag per requirements | Must be guaranteed at commit for invariants |
| Key tests | Mapping, filters, authorization, ordering, freshness, pagination | Invariants, rollbacks, optimistic locks, contention |
| Should the DTO be saved back? | **No**, if the DTO is only a read view | Use aggregate behavior and persist via appropriate port |

**Quick rule:** if you only need a list of `title + tuition + seatsRemaining`, do not load the entire enrollment history and aggregate graph. If you need to change `capacity`, do not rely solely on a list DTO; you need at least **course status, accepted count, and version**, plus every relevant invariant.

## 5. Running Example: Course Listing and Changing Capacity

Assume the product has these **illustrative** rules, not universal requirements for every platform:

1. A course has `courseId`, title, tuition in **integer VND**, and status `draft/published/archived`.
2. Only `published` courses appear on the public listing.
3. `0 <= acceptedCount <= capacity` must hold at commit points.
4. Capacity of an `archived` course cannot be modified.
5. New capacity must be a non-negative integer and **no smaller than accepted seats**.
6. Concurrent updates to a course must not overwrite each other; use **version** on the aggregate paired with database controls.

On the public screen:

~~~json
[
  {
    "course_id": "CLEAN-101",
    "title": "Clean Architecture",
    "fee_vnd": "500000",
    "seats_remaining": 8
  }
]
~~~

This screen does not need `status` because the query already filters published courses; it does not need `version`, `acceptedCount`, or all `Enrollment` entities. Conversely, the admin command:

~~~http
PATCH /admin/courses/CLEAN-101/capacity
Content-Type: application/json

{ "capacity": 25 }
~~~

must check **manager authorization**, **`CourseOffering` status**, **`acceptedCount`**, and **version/concurrency**. It must not use the listing API's output as the "source of truth" to write updates.

## 6. Query Side: Defining Projections in Application

Illustrative file **src/core/application/browse-courses.ts**:

~~~ts
// DTO serving only one read view, not a domain entity.
export type CourseCard = Readonly<{
  courseId: string;
  title: string;
  feeVnd: string;          // Integer VND string.
  seatsRemaining: number;
}>;

export type BrowseCoursesQuery = Readonly<{
  limit: number;
  afterCourseId: string | null;
}>;

// Outbound read port owned by the use case side.
export interface PublishedCourseCards {
  listPublished(
    query: BrowseCoursesQuery,
  ): Promise<readonly CourseCard[]>;
}

export class InvalidCourseQueryError extends Error {
  constructor(public readonly code: string) {
    super(code);
  }
}

export class BrowseCourses {
  constructor(private readonly cards: PublishedCourseCards) {}

  async execute(
    query: BrowseCoursesQuery,
  ): Promise<readonly CourseCard[]> {
    // Protect use case contract; controller can also validate
    // format at the HTTP boundary before calling here.
    if (
      !Number.isSafeInteger(query.limit) ||
      query.limit < 1 ||
      query.limit > 50
    ) {
      throw new InvalidCourseQueryError("INVALID_PAGE_SIZE");
    }
    if (
      query.afterCourseId !== null &&
      !query.afterCourseId.trim()
    ) {
      throw new InvalidCourseQueryError("INVALID_CURSOR");
    }
    return this.cards.listPublished(query);
  }
}
~~~

This is a purpose-driven read port: `listPublished` has a **contract to return only published courses**. It has no `save`, `delete`, or `getAggregate`.

**Points to note:**

- `CourseCard` is an application-boundary type, not an ORM-generated class.
- Money is represented as an integer string to avoid precision loss across protocols; inside the domain, monetary calculations can use `bigint`/Money Value Objects.
- `afterCourseId` lets the example use **keyset pagination** deterministically ordered by ID; the adapter must use bound query parameters, never SQL string concatenation.
- A limit of 50 items reduces the risk of huge responses. The cap should match product needs.
- If the app is multi-tenant or has per-user access control, the port must receive a trusted context and the adapter must enforce the corresponding filters; never read everything and merely hide rows in the UI.

### 6.1. SQL Adapter Selects Only Necessary Fields

Illustrative file **src/adapters/persistence/sql-published-course-cards.ts**:

~~~ts
import type {
  BrowseCoursesQuery,
  CourseCard,
  PublishedCourseCards,
} from "../../core/application/browse-courses";

// Row serving this query, not a full ORM entity.
type CourseCardRow = Readonly<{
  course_id: string;
  title: string;
  tuition_vnd_minor: string;
  seats_remaining: number;
}>;

export interface CourseCardSqlClient {
  selectPublishedCards(
    query: BrowseCoursesQuery,
  ): Promise<readonly CourseCardRow[]>;
}

function toCourseCard(row: CourseCardRow): CourseCard {
  if (!/^(0|[1-9][0-9]*)$/.test(row.tuition_vnd_minor)) {
    throw new Error("INVALID_COURSE_PRICE_ROW");
  }
  if (
    !Number.isSafeInteger(row.seats_remaining) ||
    row.seats_remaining < 0
  ) {
    throw new Error("INVALID_REMAINING_SEATS_ROW");
  }
  return {
    courseId: row.course_id,
    title: row.title,
    feeVnd: row.tuition_vnd_minor,
    seatsRemaining: row.seats_remaining,
  };
}

export class SqlPublishedCourseCards implements PublishedCourseCards {
  constructor(private readonly sql: CourseCardSqlClient) {}

  async listPublished(
    query: BrowseCoursesQuery,
  ): Promise<readonly CourseCard[]> {
    const rows = await this.sql.selectPublishedCards(query);
    return rows.map(toCourseCard);
  }
}
~~~

Conceptual SQL executed by `CourseCardSqlClient`:

~~~sql
SELECT
    c.course_id,
    c.title,
    c.tuition_vnd_minor,
    (c.capacity - c.accepted_count) AS seats_remaining
FROM course_offerings AS c
WHERE c.status_code = 'P'
  AND (:after_course_id IS NULL OR c.course_id > :after_course_id)
ORDER BY c.course_id ASC
LIMIT :limit;
~~~

This is **illustrative SQL**; `:param` bind syntax varies by driver. Proper indexes matching the filter and ordering—such as combining status and course ID—are needed; inspect query plans on real data rather than assuming any index is always optimal.

Key takeaway: SQL **does not need to load `CourseOffering` and all enrollments** to render four fields. It can compute `seats_remaining` at the data source or from an optimized read model. This mapping alone does not prevent overbooking; the seat count is strictly a **read-time snapshot**.

### 6.2. Projections Can Use JOINs or Aggregations

A listing page may need `course.title`, `instructor.displayName`, `enrollmentCount`, and `lastUpdated`. The query adapter can use **`JOIN`s**, SQL aggregations, or materialized views to serve that viewpoint without turning the entire relationship graph into **one gigantic domain aggregate**.

Not every query needs a brand-new DTO: if a stable output model already fits, reuse it. However, when an admin table and a learner screen have different fields and change cadences, **two specialized projections** are usually easier to maintain than one `CourseEverythingDto` packed with dozens of optional fields.

## 7. Command Side: Loading an Aggregate with Invariant-Guarding Behavior

When changing capacity, `seatsRemaining` in `CourseCard` is **insufficient**. We need `archived` status, `acceptedCount`, and a consistent `version` to prevent overwrites. An entity/aggregate is the right place to express these rules.

Illustrative file **src/core/domain/course-offering.ts**:

~~~ts
export type CourseStatus = "draft" | "published" | "archived";

export type CourseSnapshot = Readonly<{
  id: string;
  title: string;
  status: CourseStatus;
  capacity: number;
  acceptedCount: number;
  version: number;
}>;

export type CourseErrorCode =
  | "INVALID_COURSE_STATE"
  | "COURSE_ARCHIVED"
  | "INVALID_CAPACITY"
  | "CAPACITY_BELOW_ACCEPTED";

export class CourseDomainError extends Error {
  constructor(public readonly code: CourseErrorCode) {
    super(code);
  }
}

export class CourseOffering {
  private constructor(private readonly state: CourseSnapshot) {}

  static rehydrate(snapshot: CourseSnapshot): CourseOffering {
    if (
      !snapshot.id.trim() ||
      !["draft", "published", "archived"].includes(snapshot.status) ||
      !Number.isSafeInteger(snapshot.capacity) ||
      !Number.isSafeInteger(snapshot.acceptedCount) ||
      !Number.isSafeInteger(snapshot.version) ||
      snapshot.capacity < 0 ||
      snapshot.acceptedCount < 0 ||
      snapshot.acceptedCount > snapshot.capacity ||
      snapshot.version < 0
    ) {
      throw new CourseDomainError("INVALID_COURSE_STATE");
    }
    // Snapshot fields are primitives, so a shallow copy is safe.
    return new CourseOffering(Object.freeze({ ...snapshot }));
  }

  changeCapacity(newCapacity: number): CourseOffering {
    if (this.state.status === "archived") {
      throw new CourseDomainError("COURSE_ARCHIVED");
    }
    if (!Number.isSafeInteger(newCapacity) || newCapacity < 0) {
      throw new CourseDomainError("INVALID_CAPACITY");
    }
    if (newCapacity < this.state.acceptedCount) {
      throw new CourseDomainError("CAPACITY_BELOW_ACCEPTED");
    }

    // Produce a new aggregate instead of mutating the old snapshot.
    return CourseOffering.rehydrate({
      ...this.state,
      capacity: newCapacity,
    });
  }

  snapshot(): CourseSnapshot {
    return { ...this.state };
  }
}
~~~

### 7.1. Why Load More Than the Projection?

The rule `newCapacity >= acceptedCount` depends on **accepted seats**, not merely the remaining seats displayed on screen. The rule "cannot modify archived" depends on domain status. Keeping only a `CourseCard` with `courseId`, `title`, and `seatsRemaining` lacks the facts to protect both.

The aggregate does not necessarily need to load **every enrollment**: to protect this invariant, you can store an `acceptedCount` counter as part of consistent state managed at the source. What matters is having **the fields and guarantees needed for the behavior**, not every related table.

### 7.2. Do Not Use ORM `save` Instead of Business Behavior

~~~ts
// Boundary violation: updating field directly from request.
await prisma.courseOffering.update({
  where: { id: request.params.courseId },
  data: { capacity: request.body.capacity },
});
~~~

Unless other code checks `acceptedCount`, `archived` status, and concurrency, this update can break invariants. In a better design, the controller only binds/parses the request; the use case calls `changeCapacity` on the aggregate; the adapter executes a **conditional write**.

## 8. Repository Port for the Mutation Command

Illustrative file **src/core/application/change-course-capacity.ts**:

~~~ts
import {
  CourseDomainError,
  CourseOffering,
  type CourseErrorCode,
} from "../domain/course-offering";

export interface CourseOfferingRepository {
  findById(id: string): Promise<CourseOffering | null>;

  // Ensures a newer version is never overwritten.
  saveCapacityChange(
    offering: CourseOffering,
    expectedVersion: number,
  ): Promise<"saved" | "concurrent_change">;
}

export interface CourseManagerAccess {
  canManageCourse(actorId: string, courseId: string): Promise<boolean>;
}

export type ChangeCapacityCommand = Readonly<{
  courseId: string;
  actorId: string; // From trusted principal of input adapter.
  newCapacity: number;
}>;

export type ChangeCapacityResult =
  | { kind: "updated"; courseId: string; capacity: number }
  | { kind: "not_found" }
  | { kind: "forbidden" }
  | { kind: "invalid_command" }
  | { kind: "rejected"; reason: CourseErrorCode }
  | { kind: "conflict" };

export class ChangeCourseCapacity {
  constructor(
    private readonly offerings: CourseOfferingRepository,
    private readonly access: CourseManagerAccess,
  ) {}

  async execute(
    command: ChangeCapacityCommand,
  ): Promise<ChangeCapacityResult> {
    if (
      !command.courseId.trim() ||
      !command.actorId.trim() ||
      !Number.isSafeInteger(command.newCapacity)
    ) {
      return { kind: "invalid_command" };
    }

    const authorized = await this.access.canManageCourse(
      command.actorId,
      command.courseId,
    );
    if (!authorized) return { kind: "forbidden" };

    const original = await this.offerings.findById(command.courseId);
    if (!original) return { kind: "not_found" };

    let changed: CourseOffering;
    try {
      changed = original.changeCapacity(command.newCapacity);
    } catch (error) {
      if (error instanceof CourseDomainError) {
        return { kind: "rejected", reason: error.code };
      }
      throw error;
    }

    const saved = await this.offerings.saveCapacityChange(
      changed,
      original.snapshot().version,
    );
    if (saved === "concurrent_change") {
      return { kind: "conflict" };
    }
    return {
      kind: "updated",
      courseId: command.courseId,
      capacity: changed.snapshot().capacity,
    };
  }
}
~~~

In this example:

- **Use case** coordinates authorization checks, aggregate loading, and persistence.
- **Entity/aggregate** decides whether the new capacity is valid.
- **Repository port** declares the write requirement with `expectedVersion`; it never exposes `PrismaClient`, `EntityManager`, or column names.
- **Access port** hides authorization sources; `actorId` never comes from a self-declared body field.
- On concurrent conflicts, the use case returns `conflict`. The HTTP adapter can map it to **409**, while domain knows nothing of HTTP.

Here, **version increments at the database upon successful write**, rather than being mutated by the entity itself. What matters is that original version and write-time version **are compared atomically**.

**Guarantees do not arise automatically from the `saveCapacityChange` signature:** the adapter must implement it with an appropriate atomic update/transaction; mocked unit tests do not prove real database guarantees.

## 9. SQL Adapter: Reconstituting the Aggregate and Guarding Writes

Illustrative file **src/adapters/persistence/sql-course-offering-repository.ts**:

~~~ts
import {
  CourseOffering,
  type CourseStatus,
} from "../../core/domain/course-offering";
import type { CourseOfferingRepository } from
  "../../core/application/change-course-capacity";

type CourseOfferingRow = Readonly<{
  course_id: string;
  title: string;
  status_code: string; // D: draft, P: published, A: archived.
  capacity: number;
  accepted_count: number;
  revision: number;
}>;

export interface CourseOfferingSqlClient {
  selectOfferingById(id: string): Promise<CourseOfferingRow | null>;
  updateCapacityIfVersion(input: {
    courseId: string;
    newCapacity: number;
    expectedVersion: number;
  }): Promise<number>; // Number of affected rows.
}

function rowToOffering(row: CourseOfferingRow): CourseOffering {
  const statusMap: Record<string, CourseStatus> = {
    D: "draft",
    P: "published",
    A: "archived",
  };
  const status = statusMap[row.status_code];
  if (!status) {
    throw new Error("UNKNOWN_COURSE_STATUS_IN_DB");
  }
  return CourseOffering.rehydrate({
    id: row.course_id,
    title: row.title,
    status,
    capacity: row.capacity,
    acceptedCount: row.accepted_count,
    version: row.revision,
  });
}

export class SqlCourseOfferingRepository
  implements CourseOfferingRepository {
  constructor(private readonly sql: CourseOfferingSqlClient) {}

  async findById(id: string): Promise<CourseOffering | null> {
    const row = await this.sql.selectOfferingById(id);
    return row ? rowToOffering(row) : null;
  }

  async saveCapacityChange(
    offering: CourseOffering,
    expectedVersion: number,
  ): Promise<"saved" | "concurrent_change"> {
    const state = offering.snapshot();
    const affected = await this.sql.updateCapacityIfVersion({
      courseId: state.id,
      newCapacity: state.capacity,
      expectedVersion,
    });
    return affected === 1 ? "saved" : "concurrent_change";
  }
}
~~~

Corresponding SQL write concept:

~~~sql
UPDATE course_offerings
SET
    capacity = :new_capacity,
    revision = revision + 1
WHERE course_id = :course_id
  AND revision = :expected_version
  AND status_code <> 'A'
  AND accepted_count <= :new_capacity;
~~~

This is **pseudo-SQL**; parameter binding syntax, affected-row reporting, and driver behavior must be verified in integration tests. A conditional `UPDATE` is atomic with respect to the updated row under standard relational database guarantees.

If someone accepts another enrollment, the course becomes archived, or another admin changes capacity **between reading and writing**, the `WHERE` predicates reject the invalid write. In particular, **every write path updating `accepted_count` must also manage `revision` consistently**, otherwise optimistic locking fails to reflect all aggregate changes; the `accepted_count <= :new_capacity` predicate is also an essential defensive guard.

Database constraints should be added where appropriate:

~~~sql
-- Illustrative SQL form; syntax varies by DBMS.
CHECK (capacity >= 0),
CHECK (accepted_count >= 0),
CHECK (accepted_count <= capacity);
~~~

In a real system, accepting an enrollment may need the same transaction to increment `accepted_count`, create the enrollment, and write an outbox record. Add unique constraints preventing duplicate enrollments by business key. **The domain model and repository adapter must work together**; neither can be expected to solve every race bug alone.

### 9.1. Why Should a Projection Never Serve as Update Input?

Suppose `CourseCard` has `seatsRemaining: 8`. An admin sees 8 remaining seats and reduces capacity, while another learner is accepted in the meantime. If the admin computes `newCapacity` from the stale remaining count and sends an unversioned/unconstrained write command, the result can break invariants.

Projections typically **lack open/closed status, versions, invariant predicates, and an authoritative data source for commits**. Adding a few extra fields to a projection so it can `save` does not solve the design flaw; it only blurs the boundary between read views and domain behavior.

## 10. Technical Options for Projections

### 10.1. Querying Transactional Tables Directly

This is the simplest choice when source tables satisfy performance and consistency needs:

- Select exact columns, avoiding `SELECT *` and full entity graph loading.
- Use `WHERE` for published/tenant/access policies.
- Combine `ORDER BY` and pagination with stable contracts.
- Use indexes and query plans to verify actual bottlenecks.

Do not assume `SELECT DISTINCT`, multi-table `JOIN`s, or `GROUP BY` are inherently bad; they may be the right way to return a projection. What matters is measuring real load and not dragging reporting queries into a `CourseOffering.loadEverything()` method.

### 10.2. Projections via Views, Materialized Views, or Read Models

When read traffic grows, you can create **views**, materialized views, or separate read models:

~~~mermaid
flowchart LR
  Write["Write transaction"] --> DB[("Source database")]
  DB --> Outbox["Outbox / committed events"]
  Outbox --> Projector["Projection updater"]
  Projector --> ReadModel[("Read model / cache")]
  Query["BrowseCourses query"] --> ReadModel
~~~

Read models can be tuned for filters, sorts, and aggregations. However, data **may lag** behind the write source. You must define:

- Lag SLAs for listings and read permissions.
- Handling duplicate events, dropped connections, replays, and projection rebuilds.
- When screens are allowed to display lagging data.
- Which critical operations must read from the authoritative source.

For example, `seatsRemaining` on a listing is merely an advisory hint at read time. When a learner actually enrolls, **the write side** holds authority to decide seat availability via transactions/atomic conditions.

### 10.3. Projection Does Not Mean a New Database

You can use **the same database** with two interface/adapter pairs:

~~~text
BrowseCourses
    -> PublishedCourseCards (port)
    -> SqlPublishedCourseCards (adapter)
    -> SELECT columns needed for display

ChangeCourseCapacity
    -> CourseOfferingRepository (port)
    -> SqlCourseOfferingRepository (adapter)
    -> SELECT snapshot + versioned UPDATE
~~~

This already achieves separation between **read needs and mutation needs** at the design level. Only when clear operational, scaling, or ownership reasons exist should you consider adding a separate database or service.

## 11. Testing Both Data Paths

### 11.1. Unit Testing Queries: No Entity Instantiation Needed

Example using **Vitest**. Illustrative file **test/browse-courses.test.ts**:

~~~ts
import { describe, expect, it, vi } from "vitest";
import {
  BrowseCourses,
  type PublishedCourseCards,
} from "../src/core/application/browse-courses";

describe("BrowseCourses", () => {
  it("returns projection of published courses", async () => {
    const listPublished = vi.fn(async () => [{
      courseId: "CLEAN-101",
      title: "Clean Architecture",
      feeVnd: "500000",
      seatsRemaining: 8,
    }]);
    const port: PublishedCourseCards = { listPublished };

    const result = await new BrowseCourses(port).execute({
      limit: 20,
      afterCourseId: null,
    });

    expect(result).toEqual([{
      courseId: "CLEAN-101",
      title: "Clean Architecture",
      feeVnd: "500000",
      seatsRemaining: 8,
    }]);
    expect(listPublished).toHaveBeenCalledWith({
      limit: 20,
      afterCourseId: null,
    });
  });

  it("does not call adapter when page size is invalid", async () => {
    const listPublished = vi.fn();
    const query = new BrowseCourses({ listPublished });
    await expect(query.execute({
      limit: 500,
      afterCourseId: null,
    })).rejects.toThrow("INVALID_PAGE_SIZE");
    expect(listPublished).not.toHaveBeenCalled();
  });
});
~~~

This test proves **the use case accepts/returns the projection contract**. It does not prove SQL filters `status_code='P'` or paginates properly on real data. Those belong in adapter tests and integration tests.

### 11.2. Unit Testing Domain: No Database Needed

Illustrative file **test/course-offering.test.ts**:

~~~ts
import { describe, expect, it } from "vitest";
import { CourseOffering } from "../src/core/domain/course-offering";

const original = {
  id: "CLEAN-101",
  title: "Clean Architecture",
  status: "published" as const,
  capacity: 30,
  acceptedCount: 24,
  version: 7,
};

describe("CourseOffering", () => {
  it("allows reducing down to exact accepted count", () => {
    const current = CourseOffering.rehydrate(original);
    const changed = current.changeCapacity(24);

    expect(changed.snapshot().capacity).toBe(24);
    expect(current.snapshot().capacity).toBe(30);
  });

  it("forbids reducing below accepted count", () => {
    const current = CourseOffering.rehydrate(original);
    expect(() => current.changeCapacity(23))
      .toThrow("CAPACITY_BELOW_ACCEPTED");
  });

  it("forbids modifying archived course", () => {
    const archived = CourseOffering.rehydrate({
      ...original,
      status: "archived",
    });
    expect(() => archived.changeCapacity(40)).toThrow("COURSE_ARCHIVED");
  });

  it("rejects snapshot from adapter violating invariant", () => {
    expect(() => CourseOffering.rehydrate({
      ...original,
      acceptedCount: 31,
    })).toThrow("INVALID_COURSE_STATE");
  });
});
~~~

These tests prove **business invariants** and immutable aggregate creation on change. They do not prove the database holds locks or checks versions accurately.

### 11.3. Unit Testing Use Case: Fake Repository and Conflicts

Illustrative file **test/change-course-capacity.test.ts**:

~~~ts
import { describe, expect, it } from "vitest";
import { CourseOffering } from "../src/core/domain/course-offering";
import {
  ChangeCourseCapacity,
  type CourseOfferingRepository,
} from "../src/core/application/change-course-capacity";

const initial = CourseOffering.rehydrate({
  id: "CLEAN-101",
  title: "Clean Architecture",
  status: "published",
  capacity: 30,
  acceptedCount: 24,
  version: 7,
});

class FakeRepository implements CourseOfferingRepository {
  saved: CourseOffering | null = null;
  conflict = false;

  savedCapacity(): number | null {
    return this.saved?.snapshot().capacity ?? null;
  }

  async findById(id: string): Promise<CourseOffering | null> {
    return id === "CLEAN-101" ? initial : null;
  }

  async saveCapacityChange(
    offering: CourseOffering,
    _expectedVersion: number,
  ): Promise<"saved" | "concurrent_change"> {
    if (this.conflict) return "concurrent_change";
    this.saved = offering;
    return "saved";
  }
}

const command = {
  courseId: "CLEAN-101",
  actorId: "admin-9",
  newCapacity: 25,
};

describe("ChangeCourseCapacity", () => {
  it("uses aggregate to validate and requests save", async () => {
    const repository = new FakeRepository();
    const useCase = new ChangeCourseCapacity(
      repository,
      { canManageCourse: async () => true },
    );

    await expect(useCase.execute(command)).resolves.toEqual({
      kind: "updated",
      courseId: "CLEAN-101",
      capacity: 25,
    });
    expect(repository.savedCapacity()).toBe(25);
  });

  it("does not save when capacity is below acceptedCount", async () => {
    const repository = new FakeRepository();
    const useCase = new ChangeCourseCapacity(
      repository,
      { canManageCourse: async () => true },
    );

    await expect(useCase.execute({
      ...command,
      newCapacity: 23,
    })).resolves.toEqual({
      kind: "rejected",
      reason: "CAPACITY_BELOW_ACCEPTED",
    });
    expect(repository.saved).toBeNull();
  });

  it("reflects conflict when repository detects stale version", async () => {
    const repository = new FakeRepository();
    repository.conflict = true;
    const useCase = new ChangeCourseCapacity(
      repository,
      { canManageCourse: async () => true },
    );

    await expect(useCase.execute(command)).resolves.toEqual({
      kind: "conflict",
    });
    expect(repository.saved).toBeNull();
  });

  it("does not load or update when actor is unauthorized", async () => {
    const repository = new FakeRepository();
    const useCase = new ChangeCourseCapacity(
      repository,
      { canManageCourse: async () => false },
    );

    await expect(useCase.execute(command)).resolves.toEqual({
      kind: "forbidden",
    });
    expect(repository.saved).toBeNull();
  });
});
~~~

The fake here **does not simulate real optimistic locking**: it merely returns the desired outcome to test how the use case reacts. Never use this test in place of database contention testing.

### 11.4. Adapter and Integration Tests: Proving Real Guarantees

| Test group | What to verify |
| --- | --- |
| Projection adapter tests | SQL returns only published courses, right order/cursor, right seat counts, exact monetary values |
| Repository mapping tests | `status_code` maps accurately, valid versions/counts, corrupted rows rejected |
| Command integration tests | `UPDATE ... WHERE revision = expected` lets only one operation win |
| Concurrency tests | Two admins change capacity on same version; one succeeds, one gets conflict |
| Concurrency between enrollment and capacity | Learner claims seat while admin lowers capacity; never exceeds capacity |
| Security tests | Queries never leak draft or other-tenant courses; commands do not write when unauthorized |
| Read-model freshness tests | If using replicas/events, lag stays within contract and backlogs are monitored |

A critical integration scenario:

1. Seed `CLEAN-101` with `capacity=30`, `acceptedCount=24`, `revision=7`.
2. Have two transactions read revision 7 and request capacity changes simultaneously.
3. Only **one** write with `expectedVersion=7` succeeds; the record then has revision 8.
4. The other command must not silently overwrite; the adapter returns conflict.
5. Repeat alongside an enrollment-acceptance flow incrementing `acceptedCount`. Verify `acceptedCount <= capacity` always holds after commit.

To test isolation assumptions, you must use a real database/driver and multiple real connections. Pure unit tests cannot prove transactions or row locks in production.

## 12. Cost and Performance: Optimizing in the Right Place

### 12.1. Why Projections Are Usually Lighter

Suppose a page needs to display **20 courses**, three fields each for the UI. If the repository loads `Course` entities, `Enrollments` lists, tags, instructors, and lazy relations, you can run into:

- **N+1 queries** if each element loads relations individually.
- Unused data transferred from the database across the network.
- Unnecessary object allocations and multi-layer mapping.
- ORM tracking/hydration overhead for read-only objects.

Projections let SQL select only needed columns, aggregate inside the database, and return bounded rows. Still, **`JOIN`s and aggregations are not free**: queries can slow down without indexes or when sorting massive datasets.

### 12.2. Measure Instead of Guessing from Theory

Measure:

- Queries per request, `EXPLAIN` or query plans, database execution time.
- Payload sizes, allocated object counts, CPU/GC, and serialization overhead.
- Cache hit rates, data freshness, and cache invalidation errors.
- Endpoint p50/p95/p99 latency under realistic load and data volumes.

For a use case reading **one single course** that needs nearly all domain attributes for an internal report, reusing the repository may be good enough. Never introduce dozens of DTOs/mappers just because "every query must have its own read database".

## 13. Common Design Mistakes

### 13.1. Using a Projection as an Object to Save

~~~ts
// Avoid: DTO represents only a read view yet is used to write.
const card = await readPort.getCourseCard("CLEAN-101");
await db.course.update({
  where: { id: card.courseId },
  data: { capacity: card.seatsRemaining + 10 },
});
~~~

This code knows nothing of `acceptedCount`, `archived` status, `version`, or invariants. A projection has no authority to "validate" a mutation merely because it contains a few related fields.

### 13.2. Returning ORM Objects Directly Through a Port

~~~ts
// Avoid bringing database-adapter types into application:
interface BadCoursePort {
  findById(id: string): Promise<Prisma.CourseOfferingGetPayload<{
    include: { enrollments: true };
  }> | null>;
}
~~~

The port now depends on the schema and ORM library. Changing databases forces application changes. A better design uses **`CourseOffering`** for mutating use cases and **`CourseCard`** for read use cases.

### 13.3. Creating One `GenericRepository<T>` for Every Use Case

A generic interface with `findAll`, `updatePartial`, `queryRaw`, and `saveAny` erases semantics: any use case can mutate entities arbitrarily with no visible concurrency guarantees. Need-driven interfaces like `PublishedCourseCards` or `saveCapacityChange(..., expectedVersion)` are clearer and easier to test. A generic repository can still be useful **inside infrastructure**, but do not force the entire application to depend on it merely for convenience.

### 13.4. Confusing "CQRS" with Mandatory Microservices

Two distinct ports in the same process and database already separate read/write concerns. Splitting into two independent deployments pays off only when scaling, team autonomy, or latency benefits outweigh operational and distributed-consistency costs.

### 13.5. Trusting a Query Cache to Decide a Commit

A cache returning `seatsRemaining=1` does not guarantee a seat is still available moments later. Write transactions must verify the authoritative source. Never replace atomic conditional updates with read projections or caches.

### 13.6. Confusing "Load Full Aggregate" with "Load Everything"

An aggregate needs **enough state to protect invariants**, not every related table/relation. Loading millions of enrollments into memory just to count seats indicates you may need a consistent counter inside the aggregate or an appropriate conditional update strategy.

## 14. Decision Process for Choosing Projection vs. Aggregate

When designing a new endpoint or feature, follow these steps:

1. **State the use case goal:** display/search/aggregate, or perform a state transition?
2. **Identify invariants and permissions:** which data must be accurate at commit, which actor can read/write?
3. **Choose boundary data types:** `CourseCard` for queries, `CourseOffering` for behavior-enforcing commands.
4. **Declare ports on the consumer side:** never expose `Prisma`, raw SQL, or transport DTOs through core interfaces.
5. **Design mappers/adapters:** projections select exact fields; aggregate mappers rehydrate and reject corrupted data.
6. **Define concurrency guarantees:** version, row locks, atomic updates, transactions, and unique constraints matching invariants.
7. **Evaluate read-side freshness:** read from primary, replica, or cache; which screens tolerate lag?
8. **Test by layer:** policy unit tests, query mapping tests, read/write contracts, and contention integration tests.
9. **Measure performance and maintenance cost:** optimize or split further read models only with concrete need and evidence.

### Review Checklist

- Does the read port return only the fields the use case needs without leaking ORM or internal details?
- Do queries enforce authorization/tenant filters, pagination, and deterministic ordering?
- Can the read model lag? Do critical actions read from the authoritative source?
- Do write use cases invoke aggregate behavior rather than updating DTOs directly?
- Does the aggregate carry enough state to enforce invariants without loading wasteful data?
- Does repository `save` guard versions or transactions as required?
- Do all write paths touching the same aggregate update `revision` and obey invariants?
- Are there tests proving real concurrency rather than only fake repositories?
- Can the DB/ORM adapter be swapped without modifying core code?

## 15. Application Questions

1. A listing page showing 50 courses only displays title, tuition, and instructor. Do you need to load the full `CourseOffering` aggregate and every enrollment?
2. An admin lowers `capacity` from 30 to 25 when 24 learners are already accepted. Why is a `CourseCard` DTO insufficient to decide and persist this change?
3. Two admins both load revision 7 and submit different capacities. What must happen with proper optimistic locking?
4. Is `seatsRemaining=1` on a read replica enough to conclude a learner's enrollment will definitely succeed?
5. Why is `PublishedCourseCards` a valid port even though it does not load a domain entity?
6. When a system uses SQL query projections in the same database alongside an aggregate repository, must it be called a two-microservice CQRS architecture?
7. If an application port returns raw ORM types and controllers run `SELECT *`, how are the Dependency Rule and cost of change impacted?

**Hints:** (1) No, projections can `SELECT` exact fields; (2) invariants, status, `acceptedCount`, and version are needed; (3) only one write wins, stale revision write is rejected; (4) no, final decisions require atomic writes at the authoritative source; (5) the port serves a real use case need and is owned by core; (6) no, separating query/command is a modeling choice before a deployment choice; (7) core couples to the database, schema/ORM changes ripple widely, and unnecessary data easily leaks.

## 16. Conclusion

**Read projections** and **domain aggregates** solve two distinct problems. Projections return an exact view of data, optimize queries, and avoid loading unnecessary objects or relations. Aggregates hold **state and invariant-protecting behavior** when use cases must perform business mutations. Both can be accessed through **dedicated ports owned by application**, with SQL/ORM adapters in the outer ring under the Dependency Rule.

Sound choices do not come from slogans like "every query must go through an entity repository" or "CQRS requires two databases", but from **the operation's meaning, consistency guarantees, read/write cost, and modifiability**. Using projections to read, loading aggregates to make mutation decisions, and guarding commits with real concurrency control/transactions keeps a Clean Architecture system both easy to test and safe as it grows.
