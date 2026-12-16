# Entities Hold Only Data While Controllers or Services Own Every Rule

## 1. Signs of an Anemic Domain Model

An entity may consist solely of properties and getters/setters, while a controller or application service performs all checks and state changes. This organization is commonly called an **Anemic Domain Model**: the domain object carries data but does not protect its own behavior and invariants.

For example, the rule for publishing a course is: only a course in the `draft` state may be published. If every controller checks the status on its own before updating, a new call path such as a background job or CLI can easily forget that condition. Rules become scattered, duplicated, and prone to inconsistency.

In Clean Architecture, behavior belongs in the right place:

- **Entity/value object:** protects the object's own invariants and state transitions.
- **Domain service/policy:** handles domain rules that require coordinating multiple entities/value objects and do not naturally belong to a single object.
- **Application use case:** orchestrates the workflow, loads data through ports, invokes domain behavior, and persists the result.
- **Controller:** translates HTTP input into application input and maps the result into an HTTP response.

The goal is not to push every line of code into the entity. The goal is for a business rule to have one clear owner and always be enforced whether the action arrives via HTTP, a queue, or a CLI.

### Learning Objectives

After this lesson, learners will be able to:

1. Identify data-only entities and controllers/services holding all the rules.
2. Distinguish between entity invariants, domain policies, and use case workflows.
3. Move rules out of controllers into clearly named domain behaviors.
4. Keep application services in an orchestration role through ports.
5. Write unit tests protecting rules and use case tests verifying no persistence occurs upon rejection.
6. Recognize simple CRUD cases that do not need to be forced into a rich domain model.

## 2. Inspecting Source Code to Spot the Problem

Anemic entity:

~~~ts
// course.ts
export class Course {
  constructor(
    public id: string,
    public title: string,
    public status: "draft" | "published" | "closed",
  ) {}
}
~~~

Controller containing rules:

~~~ts
// course-controller.ts — problematic example
async function publishCourse(courseId: string) {
  const course = await repository.findById(courseId);
  if (!course) return { status: 404 };

  if (course.status !== "draft") {
    return { status: 409 };
  }

  course.status = "published";
  await repository.save(course);
  return { status: 200 };
}
~~~

At first glance, the code is short and works. Problems appear when another endpoint, a worker, or an administrative command also needs to publish a course. If each place checks `status` on its own, the rules gradually diverge. If a service just calls a setter, it can change the status from `closed` to `published` without passing the condition.

Common signs:

- The entity only has a constructor and getters/setters, with no business behavior.
- The controller contains many `if/else` branches for status, permissions, limits, or business validity.
- Multiple services duplicate the same condition before mutating data.
- Any caller can set the status directly.
- Unit tests have to spin up a controller or mock multiple repositories just to verify a single invariant.

Not every entity with few methods is wrong. A read model or pure data record can be reasonable. You need to evaluate the complexity and importance of the business rules rather than judging by method count alone.

## 3. Assigning Responsibilities to the Right Layer

| Rule or responsibility | Appropriate place | Example |
| --- | --- | --- |
| A course can only be published from draft | Entity | `Course.publish()` |
| Title must not be empty | Value object or entity | `CourseTitle.create()` |
| Learner must complete prerequisites | Domain service/policy if facts from multiple entities must be coordinated | `EnrollmentPolicy` |
| Find course, call domain behavior, save changes | Application use case | `PublishCourse.execute()` |
| Validate ID syntax, read HTTP body, return status code | Inbound adapter/controller | `PublishCourseController` |
| Execute SQL or call an external API | Outbound adapter | `SqlCourseRepository` |

A helpful rule of thumb:

- If the question is **"is this object allowed to transition to this state?"**, look at the entity.
- If the question is **"do multiple domain objects/facts satisfy a shared policy?"**, look at a domain service.
- If the question is **"which steps must be invoked to fulfill the actor's request?"**, that is a use case.
- If the question is **"HTTP 409 or 404?"**, that is a controller/presentation adapter.

## 4. Moving Invariants Back to the Entity

An entity should expose behaviors named in the domain language. Do not allow callers to directly mutate critical state.

~~~ts
// src/domain/course.ts
export type CourseStatus = "draft" | "published" | "closed";

export type PublishOutcome =
  | { kind: "published" }
  | { kind: "invalid_state"; currentStatus: CourseStatus }
  | { kind: "title_required" };

export class Course {
  private constructor(
    readonly id: string,
    private currentTitle: string,
    private currentStatus: CourseStatus,
  ) {}

  static reconstitute(
    id: string,
    title: string,
    status: CourseStatus,
  ): Course {
    return new Course(id, title, status);
  }

  get title(): string {
    return this.currentTitle;
  }

  get status(): CourseStatus {
    return this.currentStatus;
  }

  publish(): PublishOutcome {
    if (this.currentStatus !== "draft") {
      return {
        kind: "invalid_state",
        currentStatus: this.currentStatus,
      };
    }

    if (!this.currentTitle.trim()) {
      return { kind: "title_required" };
    }

    this.currentStatus = "published";
    return { kind: "published" };
  }

  close(): void {
    if (this.currentStatus !== "published") {
      throw new Error("ONLY_PUBLISHED_COURSE_CAN_CLOSE");
    }
    this.currentStatus = "closed";
  }
}
~~~

Here:

- State is kept in private fields.
- Callers cannot assign `status` directly via a public property.
- `publish()` checks the conditions and updates the state itself when valid.
- Rejection outcomes are strongly typed so the use case can translate them into an appropriate result.
- The entity has no knowledge of HTTP, databases, loggers, or frameworks.

A factory/`reconstitute` method is the path for recreating an entity from stored data. Input data must still be validated at the boundary, and important invariants must be protected in the domain. If the system has multiple ways to create a course, design appropriate business factories instead of letting every caller construct arbitrary states.

## 5. Rules Coordinating Multiple Objects Belong in a Domain Service

You should not cram every rule into a single entity. For example, enrollment needs to inspect the course, the learner's completion history, and the prerequisite policy. This can be modeled as a domain policy:

~~~ts
// src/domain/enrollment-policy.ts
export type EnrollmentFacts = Readonly<{
  courseStatus: "draft" | "published" | "closed";
  requiredCourseIds: readonly string[];
  completedCourseIds: readonly string[];
}>;

export type EnrollmentDecision =
  | { kind: "allowed" }
  | { kind: "course_not_open" }
  | { kind: "prerequisites_missing"; courseIds: readonly string[] };

export class EnrollmentPolicy {
  evaluate(facts: EnrollmentFacts): EnrollmentDecision {
    if (facts.courseStatus !== "published") {
      return { kind: "course_not_open" };
    }

    const completed = new Set(facts.completedCourseIds);
    const missing = facts.requiredCourseIds.filter(
      id => !completed.has(id),
    );

    if (missing.length > 0) {
      return { kind: "prerequisites_missing", courseIds: missing };
    }
    return { kind: "allowed" };
  }
}
~~~

This policy is pure: it receives already-loaded facts and returns a decision without querying any repository itself. The application use case is responsible for loading the required facts and then invoking the policy. If a rule is truly an invariant of a single entity, there is no need to extract it into a domain service just to add more classes.

## 6. Application Services Orchestrate, They Do Not Own Invariants

The application use case executes the workflow:

1. Find the course via the repository port.
2. Return `not_found` if it does not exist.
3. Call the `publish()` behavior on the entity.
4. Translate the domain outcome into a use case result.
5. Save the entity if the state transition succeeded.

~~~ts
// src/application/ports/course-repository.ts
import type { Course } from "../../domain/course";

export interface CourseRepository {
  findById(id: string): Promise<Course | null>;
  save(course: Course): Promise<void>;
}
~~~

~~~ts
// src/application/publish-course.ts
import type { CourseRepository } from "./ports/course-repository";

export type PublishCourseResult =
  | { kind: "published" }
  | { kind: "not_found" }
  | { kind: "invalid_state" }
  | { kind: "title_required" };

export class PublishCourse {
  constructor(private readonly courses: CourseRepository) {}

  async execute(courseId: string): Promise<PublishCourseResult> {
    const course = await this.courses.findById(courseId);
    if (!course) return { kind: "not_found" };

    const outcome = course.publish();
    if (outcome.kind === "invalid_state") {
      return { kind: "invalid_state" };
    }
    if (outcome.kind === "title_required") {
      return outcome;
    }

    await this.courses.save(course);
    return { kind: "published" };
  }
}
~~~

The use case does not check `status` itself and assign fields. It calls the entity and reacts to the outcome. The repository is a port owned by the application layer; the SQL adapter implements that port in the outer ring.

## 7. Controllers Handle Protocol Only

The controller accepts input, invokes the use case, and maps the outcome to HTTP:

~~~ts
// src/adapters/http/publish-course-controller.ts
import type { PublishCourse } from "../../application/publish-course";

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
        return { status: 409, body: { code: "COURSE_NOT_PUBLISHABLE" } };
      case "title_required":
        return { status: 422, body: { code: "COURSE_TITLE_REQUIRED" } };
    }
  }
}
~~~

The controller does not decide whether a course can be published. It does not access the repository, mutate the entity, or duplicate domain conditions. If a CLI or message handler is added later, they also call the same use case and receive the same domain decision.

## 8. Testing Rules Where They Are Owned

### 8.1. Entity Test

~~~ts
import { describe, expect, it } from "vitest";
import { Course } from "../src/domain/course";

describe("Course.publish", () => {
  it("publishes a draft course with a valid title", () => {
    const course = Course.reconstitute(
      "CLEAN-101",
      "Clean Architecture",
      "draft",
    );

    expect(course.publish()).toEqual({ kind: "published" });
    expect(course.status).toBe("published");
  });

  it("does not publish a closed course", () => {
    const course = Course.reconstitute(
      "CLEAN-101",
      "Clean Architecture",
      "closed",
    );

    expect(course.publish()).toEqual({
      kind: "invalid_state",
      currentStatus: "closed",
    });
    expect(course.status).toBe("closed");
  });

  it("does not publish a course without a title", () => {
    const course = Course.reconstitute("CLEAN-101", "  ", "draft");

    expect(course.publish()).toEqual({ kind: "title_required" });
    expect(course.status).toBe("draft");
  });
});
~~~

This is the most important test for the invariant: it requires no repository, HTTP server, or framework.

### 8.2. Domain Policy Test

~~~ts
import { describe, expect, it } from "vitest";
import { EnrollmentPolicy } from "../src/domain/enrollment-policy";

describe("EnrollmentPolicy", () => {
  const policy = new EnrollmentPolicy();

  it("allows enrollment when course is open and all prerequisites are completed", () => {
    expect(policy.evaluate({
      courseStatus: "published",
      requiredCourseIds: ["FOUNDATION", "BASICS"],
      completedCourseIds: ["FOUNDATION", "BASICS"],
    })).toEqual({ kind: "allowed" });
  });

  it("returns the exact missing prerequisite courses", () => {
    expect(policy.evaluate({
      courseStatus: "published",
      requiredCourseIds: ["FOUNDATION", "BASICS"],
      completedCourseIds: ["FOUNDATION"],
    })).toEqual({
      kind: "prerequisites_missing",
      courseIds: ["BASICS"],
    });
  });
});
~~~

Policy tests use small, meaningful facts. Do not mock a database because the policy owns no I/O.

### 8.3. Use Case Test

~~~ts
import { describe, expect, it, vi } from "vitest";
import { Course } from "../src/domain/course";
import { PublishCourse } from "../src/application/publish-course";

describe("PublishCourse use case", () => {
  it("saves the entity after the domain allows publishing", async () => {
    const course = Course.reconstitute(
      "CLEAN-101",
      "Clean Architecture",
      "draft",
    );
    const save = vi.fn(async () => {});
    const useCase = new PublishCourse({
      async findById() { return course; },
      save,
    });

    await expect(useCase.execute("CLEAN-101"))
      .resolves.toEqual({ kind: "published" });
    expect(save).toHaveBeenCalledWith(course);
  });

  it("does not save when the entity rejects the state transition", async () => {
    const course = Course.reconstitute(
      "CLEAN-101",
      "Clean Architecture",
      "closed",
    );
    const save = vi.fn(async () => {});
    const useCase = new PublishCourse({
      async findById() { return course; },
      save,
    });

    await expect(useCase.execute("CLEAN-101"))
      .resolves.toEqual({ kind: "invalid_state" });
    expect(save).not.toHaveBeenCalled();
  });

  it("does not save when the entity requires a title", async () => {
    const course = Course.reconstitute("CLEAN-101", "  ", "draft");
    const save = vi.fn(async () => {});
    const useCase = new PublishCourse({
      async findById() { return course; },
      save,
    });

    await expect(useCase.execute("CLEAN-101"))
      .resolves.toEqual({ kind: "title_required" });
    expect(save).not.toHaveBeenCalled();
  });

  it("does not call save when the course does not exist", async () => {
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

The use case test verifies orchestration through the port. It does not need to know whether the adapter uses PostgreSQL, a document database, or an in-memory fake.

## 9. Do Not Mechanically Move Every Rule into the Entity

A "fat controller" should not be replaced with a "fat entity." Distinguish carefully:

- Rules protecting the state of a single object belong to that entity.
- Rules coordinating multiple objects belong to a domain service/policy.
- Multi-step workflows and I/O belong to an application use case.
- Formatting rules, authentication protocols, and HTTP status codes belong to adapters.

For example, checking whether a learner has completed prerequisite courses requires facts from both the learner and the course. Putting all data queries into the `Course` entity would make the entity depend on persistence. Instead, the use case loads the facts through ports and calls `EnrollmentPolicy`.

An anemic model can also be an acceptable choice for:

- Simple CRUD with few invariants and no complex state-transition behavior.
- Read models/projections serving queries only.
- DTOs or persistence records that do not represent a domain entity.

Do not create artificial methods like `getName()`/`setName()` just to make an entity look "behavior-rich." Add meaningful behaviors that protect real rules.

## 10. Symptoms and Refactoring Approaches

| Symptom | Common cause | Solution |
| --- | --- | --- |
| Controller has many business-state branches | Protocol and policy are mixed | Move invariants into the entity/domain policy |
| Multiple services assign the same `status` field directly | Entity does not protect state transitions | Add business methods, restrict setters |
| The same condition appears across multiple endpoints | Rules are scattered | Consolidate into a single domain behavior/policy |
| Entity calls a repository or HTTP client | Domain is pulled outward | Load facts in the use case and pass them into the domain |
| Application service contains all domain calculations | Domain behavior is placed in the wrong layer | Move pure calculations to entity/value object/policy |
| Every operation is simple CRUD yet still has many abstractions | Over-engineering | Keep the model simple according to actual needs |

Refactoring process:

1. Find a rule that is duplicated or at risk of being bypassed.
2. Write tests describing current behavior and rejection cases.
3. Determine whether the rule belongs to one entity or multiple objects.
4. Create a method/policy named in the business language.
5. Update controllers/use cases to call that behavior.
6. Remove duplicated conditions and unnecessary public setters.
7. Run unit, application, and adapter tests to verify boundaries.

### Review Checklist

- Does the entity protect key invariants and state transitions?
- Does the controller still contain business conditions?
- Does the domain service genuinely handle cross-object rules?
- Does the application use case orchestrate via ports instead of setting state directly?
- Do entities/domain policies avoid calling databases, HTTP, or frameworks?
- Are rejection outcomes typed and mapped in the presentation layer?
- Do domain tests run without infrastructure?
- Do use case tests prove no save occurs when the domain rejects?
- Is the model kept simple where only CRUD/read projections are needed?

## 11. Practice Exercises

**Scenario A — Multiple publish endpoints:** Both the HTTP controller and the admin service check `status` before setting `published`. Move the rule into the domain and write tests to ensure every caller gets the same outcome.

**Scenario B — Prerequisite rule:** `Course` needs to know whether a learner has completed prior courses before enrolling. Decide which part belongs to the entity, which part belongs to `EnrollmentPolicy`, and which facts are loaded by the use case.

**Scenario C — Simple CRUD:** A lookup table has only a code and a name, with no invariants or workflows. Should you create a rich entity with many methods? Explain based on business complexity.

**Hints:** (A) create `Course.publish()` returning a typed outcome; (B) use case loads course/learner facts, policy evaluates, entity protects its own invariants; (C) a simple data model can be appropriate—no need for abstractions just to make the architecture look elaborate.

## 12. Conclusion

Entities holding only data while controllers or services hold every rule is a sign that domain behavior is scattered. When invariants are protected in the entity and coordination rules are placed in a domain policy, every caller can invoke the same behavior without having to remember the conditions on its own.

The application use case remains responsible for orchestration via ports; the controller only translates protocol and outcomes. Testing entities/policies independently along with use case persistence tests confirms rules live in the right place while avoiding forcing every CRUD model into a rich domain model.
