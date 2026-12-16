# Evaluating Compatibility with Vertical Slice and Feature-Oriented Architecture

## 1. Two Perspectives Answering Different Questions

Clean Architecture organizes **dependency direction**: domain and application do not depend on databases, frameworks, or UIs. Vertical slice and feature-oriented architecture organize **source code by business capability or user flow**: components serving the same feature are placed close together.

Therefore, the two approaches can work together:

- Clean Architecture answers which module is allowed to know about which module, and which side owns abstractions.
- Vertical slice answers where the code for a business change lives, what parts it comprises, and how they evolve together.

For example, the publish-course feature has an entity, use case, repository port, SQL adapter, and HTTP controller. We can group them in a `PublishCourse` feature while keeping dependency direction pointing toward the domain. Organizing by feature does not mean the controller is allowed to call SQL directly or the entity is allowed to import a framework.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish layer-based organization from feature/vertical-slice organization.
2. Evaluate how to combine vertical slices with the Dependency Rule.
3. Design a feature with its own domain, use case, ports, and adapters.
4. Define a public API so features communicate without reaching into implementations.
5. Test feature behavior and dependency boundaries.
6. Recognize when to share domain policies and when to keep logic local within a slice.

## 2. Layered Folders vs. Feature Folders

A layer-centric structure often looks like:

~~~text
src/
  domain/
  application/
  adapters/
    http/
    persistence/
  bootstrap/
~~~

As the number of use cases grows, a small change may require hunting for files across many directories. A feature-based structure groups related parts together:

~~~text
src/
  features/
    publish-course/
      domain/
      application/
        ports/
      adapters/
        http/
        persistence/
      public/
    enroll-learner/
      domain/
      application/
        ports/
      adapters/
      public/
  platform/
    http/
    persistence/
  bootstrap/
~~~

Both structures can comply with Clean Architecture. What enforces it is not folder names, but the dependency graph:

| Component | Allowed to Depend On | Should Not Depend On |
| --- | --- | --- |
| Domain inside a feature | Domain types/value objects of the same feature; a controlled shared kernel | Application, HTTP, ORM, database client |
| Application inside a feature | Domain and ports needed by application | Concrete adapters, frameworks, other features via internal files |
| Feature adapters | Ports, domain types, and technical libraries | Private implementations of other features |
| Bootstrap | Public APIs/use cases and concrete adapters | No outward restriction since this is the composition root |

Vertical slice groups code along business lines; Clean Architecture keeps dependency rings inside the slice. Each feature does not need to duplicate all four layers if the use case is simple, yet every dependency must still point toward the appropriate abstraction.

## 3. A Vertical-Slice Feature Still Has an Inward-Pointing Core

Example of the `PublishCourse` feature:

~~~text
src/features/publish-course/
  domain/
    course.ts
  application/
    publish-course.ts
    ports/
      course-repository.ts
  adapters/
    http/
      publish-course-controller.ts
    persistence/
      sql-course-repository.ts
  public/
    index.ts
~~~

### 3.1. Domain Holding Invariants

~~~ts
// features/publish-course/domain/course.ts
export type CourseStatus = "draft" | "published" | "closed";

export type PublishOutcome =
  | { kind: "published" }
  | { kind: "invalid_state" };

export class Course {
  private constructor(
    readonly id: string,
    private currentStatus: CourseStatus,
  ) {}

  static reconstitute(id: string, status: CourseStatus): Course {
    return new Course(id, status);
  }

  get status(): CourseStatus {
    return this.currentStatus;
  }

  publish(): PublishOutcome {
    if (this.currentStatus !== "draft") {
      return { kind: "invalid_state" };
    }
    this.currentStatus = "published";
    return { kind: "published" };
  }
}
~~~

The entity knows only its status and the publishing rule. It knows nothing about HTTP routes, database rows, or controllers.

### 3.2. Application Owning Ports and Use Case

~~~ts
// features/publish-course/application/ports/course-repository.ts
import type { Course } from "../../domain/course";

export interface CourseRepository {
  findById(id: string): Promise<Course | null>;
  save(course: Course): Promise<void>;
}
~~~

~~~ts
// features/publish-course/application/publish-course.ts
import type { CourseRepository } from "./ports/course-repository";

export type PublishCourseResult =
  | { kind: "published" }
  | { kind: "not_found" }
  | { kind: "invalid_state" };

export class PublishCourse {
  constructor(private readonly courses: CourseRepository) {}

  async execute(courseId: string): Promise<PublishCourseResult> {
    const course = await this.courses.findById(courseId);
    if (!course) return { kind: "not_found" };

    const outcome = course.publish();
    if (outcome.kind === "invalid_state") {
      return outcome;
    }

    await this.courses.save(course);
    return { kind: "published" };
  }
}
~~~

The port is placed close to the use case because the use case needs the capability to read/save courses. When switching from SQL to a document database, the use case and domain do not need to import the new implementation.

### 3.3. Adapters Live in the Feature Yet Remain in the Outer Ring

~~~ts
// features/publish-course/adapters/persistence/sql-course-repository.ts
import { Course } from "../../domain/course";
import type { CourseRepository } from
  "../../application/ports/course-repository";

export interface SqlClient {
  query<T>(
    sql: string,
    parameters: readonly unknown[],
  ): Promise<{ rows: T[] }>;
}

type CourseRow = {
  id: string;
  status: "draft" | "published" | "closed";
};

export class SqlCourseRepository implements CourseRepository {
  constructor(private readonly db: SqlClient) {}

  async findById(id: string): Promise<Course | null> {
    const result = await this.db.query<CourseRow>(
      "SELECT id, status FROM courses WHERE id = $1",
      [id],
    );
    const row = result.rows[0];
    return row ? Course.reconstitute(row.id, row.status) : null;
  }

  async save(course: Course): Promise<void> {
    await this.db.query(
      "UPDATE courses SET status = $1 WHERE id = $2",
      [course.status, course.id],
    );
  }
}
~~~

The adapter is placed inside the slice so developers can easily locate the feature's persistence. Even so, it still depends on the inner port. Putting two files close together does not alter dependency direction.

## 4. Public APIs Prevent Features from Depending on Private Implementations

Feature-oriented architecture risks introducing cross-module imports like:

~~~ts
// Avoid: another feature accessing private implementation.
import { SqlCourseRepository } from
  "../publish-course/adapters/persistence/sql-course-repository";
~~~

The `EnrollLearner` feature should not know how `PublishCourse` persists data. If it needs to react after a course is published, both features can communicate through a public contract or event:

~~~ts
// features/publish-course/public/index.ts
export type CoursePublished = Readonly<{
  eventId: string;
  courseId: string;
  occurredAt: string;
}>;

export type PublishCourseNotification = (
  event: CoursePublished,
) => Promise<void>;
~~~

In a real system, integration events are often placed in a stable `contracts/events` module if shared by many features. Consumers depend on the public schema, without importing the producer's internal entities or repositories.

Do not turn the public API into a barrel file exporting every file. Expose only the use cases, command/query contracts, or events that other modules genuinely need. Keeping everything else private allows a feature to be refactored without forcing changes in other features.

## 5. Composition Root Wiring the Slice Parts

The composition root is permitted to know concrete adapters and use cases:

~~~ts
// bootstrap/create-publish-course.ts
import { PublishCourse } from
  "../features/publish-course/application/publish-course";
import { SqlCourseRepository } from
  "../features/publish-course/adapters/persistence/sql-course-repository";
import type { SqlClient } from
  "../features/publish-course/adapters/persistence/sql-course-repository";

export function createPublishCourse(db: SqlClient): PublishCourse {
  const repository = new SqlCourseRepository(db);
  return new PublishCourse(repository);
}
~~~

The HTTP adapter receives the use case via constructor or is created from the composition root. It translates requests into inputs and maps outcomes into HTTP responses:

~~~ts
// features/publish-course/adapters/http/publish-course-controller.ts
import type { PublishCourse } from
  "../../application/publish-course";

export class PublishCourseController {
  constructor(private readonly publishCourse: PublishCourse) {}

  async handle(courseId: string) {
    const result = await this.publishCourse.execute(courseId);
    switch (result.kind) {
      case "published":
        return { status: 200, body: { status: "published" } };
      case "not_found":
        return { status: 404, body: { code: "COURSE_NOT_FOUND" } };
      case "invalid_state":
        return { status: 409, body: { code: "COURSE_NOT_DRAFT" } };
    }
  }
}
~~~

Vertical slice does not mean everything must live in one file or that controllers hold all the logic. It groups components serving a single capability while preserving clear boundaries.

## 6. Testing by Feature and by Boundary

### 6.1. Domain Test

~~~ts
import { describe, expect, it } from "vitest";
import { Course } from
  "../src/features/publish-course/domain/course";

describe("PublishCourse domain behavior", () => {
  it("transitions a draft course to published", () => {
    const course = Course.reconstitute("CLEAN-101", "draft");

    expect(course.publish()).toEqual({ kind: "published" });
    expect(course.status).toBe("published");
  });

  it("rejects non-draft status", () => {
    const course = Course.reconstitute("CLEAN-101", "closed");

    expect(course.publish()).toEqual({ kind: "invalid_state" });
    expect(course.status).toBe("closed");
  });
});
~~~

Domain tests do not care whether features are packaged by vertical slice or by layer.

### 6.2. Use Case Test with Fake Port

~~~ts
import { describe, expect, it, vi } from "vitest";
import { Course } from
  "../src/features/publish-course/domain/course";
import { PublishCourse } from
  "../src/features/publish-course/application/publish-course";

describe("PublishCourse use case", () => {
  it("saves changes when domain allows publishing", async () => {
    const course = Course.reconstitute("CLEAN-101", "draft");
    const save = vi.fn(async () => {});
    const useCase = new PublishCourse({
      async findById() { return course; },
      save,
    });

    await expect(useCase.execute("CLEAN-101"))
      .resolves.toEqual({ kind: "published" });
    expect(save).toHaveBeenCalledWith(course);
  });

  it("does not save when course does not exist", async () => {
    const save = vi.fn(async () => {});
    const useCase = new PublishCourse({
      async findById() { return null; },
      save,
    });

    await expect(useCase.execute("MISSING"))
      .resolves.toEqual({ kind: "not_found" });
    expect(save).not.toHaveBeenCalled();
  });
});
~~~

The fake replaces only the output port, not the domain entity. The test verifies that the use case orchestrates properly without booting SQL or an HTTP server.

### 6.3. Adapter and Feature Integration Tests

The SQL adapter needs separate integration tests for mapping, queries, transactions, and constraints. The HTTP adapter needs tests for status/body mapping. An end-to-end test can verify that a request passes through the controller, use case, and repository wired together.

These tests should not be lumped into one massive suite. Domain/application unit tests run fast; adapter integration tests verify technology details; end-to-end tests verify a few critical flows through the composition root.

## 7. Controlling Dependencies Between Features

As the number of features grows, a new problem emerges: cross-feature dependencies:

~~~text
publish-course/
  domain/
  application/
  adapters/
  public/

enroll-learner/
  domain/
  application/
  adapters/
  public/
~~~

Rules to apply:

- One feature must not import private domain/application/adapter files of another feature.
- Inter-feature interaction goes through public use case contracts, published application ports, or integration events.
- Do not create a shared module holding everything just to avoid cross-imports; a shared kernel must be small and have clear ownership.
- If two features need the same domain invariant, consider placing the policy/value object into a domain module with clear ownership instead of duplicating rules.
- Do not let a shared module become a global framework bucket or service locator.

This can be enforced via package boundaries, ESLint import restrictions, Nx module boundaries, or dependency-cruiser. In a monorepo, tagging by feature scope and layer type restricts a feature to depend only on itself and permitted shared contracts.

Example matrix:

| Source | Allowed Targets |
| --- | --- |
| publish-course/domain | The feature's own domain; stable shared kernel |
| publish-course/application | The feature's own domain/application ports; shared kernel |
| publish-course/adapters | The feature's own application/domain; required public contracts |
| enroll-learner/* | Public API/events of publish-course, never private files |
| bootstrap | Public entry points and concrete adapters of features |

Architecture tests should run in CI to catch cross-feature imports and outward-pointing imports. Folder conventions alone cannot prevent an accidental bad import.

## 8. When Do Vertical Slices Combine Well with Clean Architecture?

| Context | Appropriate Combination |
| --- | --- |
| Many independent capabilities, teams organized by feature | Group domain/use cases/adapters by feature, enforce boundaries with public APIs |
| A feature with complex workflows and multiple adapters | Keep internal layers inside the slice so dependency direction stays clear |
| Multiple features sharing a domain policy | Place policy in a domain/shared kernel with ownership; slices call that abstraction |
| Simple CRUD with few rules | Compact slice may only need a handler and persistence boundary; avoid empty layers |
| Multiple features needing the same workflow | Consider a shared application capability instead of copy-pasting or importing private implementations |

Vertical slices do not require every feature to have its own entity, repository, or database table. Nor does Clean Architecture require every use case to have every layer type. Create a boundary when it protects a rule, an independent axis of change, or a replaceable dependency.

## 9. Signs of Misaligned Combination

| Sign | Risk | Adjustment |
| --- | --- | --- |
| Feature folders just group files, anything imports anything | No real boundaries | Define public APIs and dependency constraints |
| Each slice copies shared entities/policies | Business rules drift apart | Establish domain ownership and shared invariants |
| Feature imports another feature's SQL adapter | Implementation coupling, hard to change | Communicate via public contracts or events |
| Creating a repository/use case/interface for every trivial action | Too many abstractions with no value | Only create boundaries when justified |
| Controller contains both policy and SQL | Slice collapses into one layer | Separate domain behavior, use case, and persistence adapter |
| Shared kernel contains every utility | Shared module becomes a new monolith | Limit shared code by domain ownership |
| Tests check only individual features in isolation | Misses wiring and inter-feature communication | Add contract/integration tests at public boundaries |

## 10. Process for Designing a Vertical Slice with the Dependency Rule

1. Name the feature after the capability or user outcome to achieve.
2. Identify the domain invariants owned by the feature.
3. Write the use case and the ports the use case needs.
4. Place adapters on the outside, inside the same feature if that clarifies ownership.
5. Expose a minimal public contract for other consumers.
6. Use the composition root to wire implementations.
7. Write unit tests for domain/use cases, integration tests for adapters, and architecture tests for dependency boundaries.
8. Monitor cross-imports; move interactions to public contracts or events when needed.

### Review Checklist

- Does folder organization reflect capabilities rather than technology alone?
- Do domain/application inside the slice uphold the Dependency Rule?
- Are ports defined on the side needing the abstraction?
- Do adapters avoid depending on private implementations of other features?
- Is the public API small and stable?
- Does the shared kernel have clear ownership and scope?
- Is the composition root where concrete dependencies are assembled?
- Do unit, integration, and architecture tests check each boundary properly?
- Are unnecessary layers/interfaces created just to fill a diagram avoided?

## 11. Practice Exercises

**Scenario A — Two features needing course info:** `EnrollLearner` needs to know whether a course is published. Choose between importing the internal `Course` entity, calling a public query contract, or consuming an integration event; explain the trade-offs.

**Scenario B — Changing a slice's database:** `PublishCourse` migrates from SQL to a document database. Which components can remain unchanged if port semantics stay the same?

**Scenario C — Shared policy:** Both `PublishCourse` and `EnrollLearner` need a tenant ownership rule. Determine where the policy lives and how both slices depend on it without duplicating invariants.

**Hints:** (A) prefer a public query contract when synchronous current state is needed; use events when the consumer builds an eventually consistent read model; avoid importing private entities; (B) replace the persistence adapter and composition-root wiring, keeping use case/domain/ports intact; (C) place the invariant in an owned domain module/shared kernel and have both features depend on the stable abstraction.

## 12. Conclusion

Vertical slice and feature-oriented architecture are compatible with Clean Architecture because they address two orthogonal dimensions: one organizes code by capability, while the other keeps dependencies pointing toward the core. A feature can house its own domain, use cases, ports, and adapters while still honoring the Dependency Rule.

To combine them effectively, keep public APIs small, prevent features from importing another feature's private implementations, place shared policies according to domain ownership, and wire everything in the composition root. Testing domain/use cases, adapters, and module boundaries keeps the feature-based structure easy to evolve without weakening the business core.
