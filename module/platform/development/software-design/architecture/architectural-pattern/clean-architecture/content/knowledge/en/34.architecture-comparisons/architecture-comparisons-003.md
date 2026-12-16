# Comparing Onion Architecture via Domain Core and Dependency Rings

## 1. Common Ground: Domain at the Center

**Onion Architecture** and **Clean Architecture** both place business policy at the core, while frameworks, databases, and interfaces sit in the outer rings. Source code in outer rings may depend on abstractions in inner rings; the reverse direction is restricted. This is how Dependency Inversion and the Dependency Rule are applied so business logic is minimally affected when technologies change.

Imagine a learning platform that needs to publish a course. The rule "only a course in draft status can be published" belongs to the domain. The use case orchestrates finding the course, invoking domain behavior, and saving changes. An HTTP controller receives requests; an SQL adapter persists data. Domain does not need to know whether the request came from Express or whether data is stored in PostgreSQL.

The two architectures share the same orientation, though their presentation and emphasis differ:

- Onion Architecture describes rings around the domain model, commonly distinguishing domain model, domain services, application services, and infrastructure.
- Clean Architecture more explicitly describes the groups Enterprise Business Rules, Application Business Rules, Interface Adapters, and Frameworks/Drivers, while emphasizing use cases and input/output boundaries.

Do not treat the two names as completely different diagrams or force every project to have the exact same number of rings. What must be preserved is dependency direction and the placement of business policy.

### Learning Objectives

After this lesson, learners will be able to:

1. Explain the domain core and dependency rings of Onion Architecture.
2. Map Onion rings to the groupings in Clean Architecture.
3. Determine where entities, domain services, use cases, ports, and adapters belong.
4. Read a dependency graph to detect outward-pointing dependencies.
5. Choose an appropriate organization without turning architecture into mechanical folder-placement rules.

## 2. Viewing Both Models Through Their Rings

Onion Architecture is typically described from the inside out:

1. **Domain Model:** entities and value objects holding state and core invariants.
2. **Domain Services:** rules belonging to the domain that do not naturally fit inside a single entity.
3. **Application Services:** orchestrate use cases, calling the domain and required abstractions.
4. **Infrastructure:** database, message broker, file system, web framework, and external services.

Clean Architecture typically uses four groups:

1. **Entities:** core business rules.
2. **Use Cases:** application rules and specific business flows.
3. **Interface Adapters:** controllers, presenters, gateways, and data conversion.
4. **Frameworks and Drivers:** databases, web frameworks, UI, devices, and external tools.

~~~mermaid
flowchart TB
  OUT["Infrastructure / Frameworks and Drivers<br/>Database, HTTP, message broker"]
  ADAPTER["Interface Adapters<br/>Controller, presenter, repository implementation"]
  APP["Application Services / Use Cases<br/>Orchestrate a business goal"]
  DOMAIN["Domain Model / Entities<br/>Core invariants and behavior"]
  OUT --> ADAPTER
  ADAPTER --> APP
  APP --> DOMAIN
  RULE["Source dependencies point toward the core"]
  RULE -.-> DOMAIN
~~~

The diagram places both terminologies side by side for comparison; it does not claim every Onion implementation must have a separate adapter layer. In both models, infrastructure can implement or call abstractions defined on the inside; source code dependency direction still points toward the core.

## 3. Comparison Table: Similarities Without One-to-One Name Equivalence

| Onion Architecture | Clean Architecture | Role |
| --- | --- | --- |
| Domain Model | Entities | Hold invariants and durable business behavior |
| Domain Services | Usually part of Entities/domain layer | Domain rules coordinating multiple objects |
| Application Services | Use Cases | Orchestrate an actor's goal |
| Interface/Infrastructure abstractions | Input/output ports, depending on organization | Define contracts across boundaries |
| Infrastructure | Interface Adapters and Frameworks/Drivers | Implement communication, persistence, and frameworks |

This is a conceptual mapping, not a one-to-one renaming:

- Onion Architecture typically emphasizes the domain model at the center and outer layers depending on inner layers.
- Clean Architecture cleanly separates **use cases** from entities and highlights controllers/presenters/gateways as interface adapters.
- Where repository interfaces sit can vary across Onion codebases. Under the Dependency Rule, abstractions must sit inward relative to implementations; a use case owns a port if the use case is the side requiring that capability.
- A domain service is not an application service. A domain service executes domain rules; an application service orchestrates workflows and boundaries.

## 4. The Same Example in Both Organizations

### 4.1. Domain Model Holding Invariants

File `src/domain/course.ts`:

~~~ts
export type CourseStatus = "draft" | "published" | "closed";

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

  publish(): "published" | "invalid_state" {
    if (this.currentStatus !== "draft") {
      return "invalid_state";
    }
    this.currentStatus = "published";
    return "published";
  }
}
~~~

The entity protects its invariants. It does not import an ORM model, HTTP request, logger, or database client. Both Onion and Clean Architecture place this kind of behavior in the domain core.

### 4.2. Application Service/Use Case Orchestrating

The port is placed in application because the use case needs to read and save courses:

~~~ts
// src/application/ports/course-repository.ts
import type { Course } from "../../domain/course";

export interface CourseRepository {
  findById(id: string): Promise<Course | null>;
  save(course: Course): Promise<void>;
}
~~~

Use case:

~~~ts
// src/application/publish-course.ts
import type { Course } from "../domain/course";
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

    if (course.publish() === "invalid_state") {
      return { kind: "invalid_state" };
    }

    await this.courses.save(course);
    return { kind: "published" };
  }
}
~~~

The domain returns a typed outcome for an expected rule-rejected state transition. Application translates that result into the use case's outcome; exceptions remain reserved for technical or unexpected situations.

### 4.3. Infrastructure Adapter Implementing the Port

~~~ts
// src/infrastructure/sql-course-repository.ts
import { Course } from "../domain/course";
import type { CourseRepository } from
  "../application/ports/course-repository";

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

The adapter knows SQL and how to reconstitute the entity. Application only knows `CourseRepository`. When replacing PostgreSQL with another persistence adapter, the use case does not need to import the new implementation.

### 4.4. Composition Root Assembling Implementations

~~~ts
// src/bootstrap/create-publish-course.ts
import { PublishCourse } from "../application/publish-course";
import { SqlCourseRepository } from
  "../infrastructure/sql-course-repository";
import type { SqlClient } from
  "../infrastructure/sql-course-repository";

export function createPublishCourse(db: SqlClient): PublishCourse {
  const repository = new SqlCourseRepository(db);
  return new PublishCourse(repository);
}
~~~

The composition root sits outside the core, so it is allowed to know concrete adapters and use cases. In a real project, the HTTP controller calls the use case constructed here; the controller does not instantiate the SQL repository itself.

## 5. Reading the Dependency Graph Instead of Just Looking at Folders

The Dependency Rule is about **import/source dependencies**, not runtime call order:

~~~mermaid
flowchart LR
  HTTP["HTTP Controller"] --> UC["PublishCourse use case"]
  SQL["SQL Repository"] --> PORT["CourseRepository port"]
  UC --> PORT
  UC --> ENTITY["Course entity"]
  SQL --> ENTITY
  ROOT["Composition root"] --> HTTP
  ROOT --> SQL
  ROOT --> UC
~~~

In the diagram, the SQL repository implements the port defined by application. The use case does not depend on the SQL repository. At runtime, the use case calls methods on the interface and the injected object is the SQL adapter; dependency inversion enables this runtime flow without reversing source dependencies.

Signs of violation:

- Entity imports `Request`, an ORM `Model`, or a cloud client.
- Application service imports `SqlCourseRepository` instead of the port.
- Controller calls the database adapter directly and executes business rules itself.
- Domain service calls an HTTP API to fetch data on its own.
- Domain/application needs to know the framework to instantiate dependencies.

## 6. Testing the Core Without Infrastructure

### 6.1. Domain Test

~~~ts
import { describe, expect, it } from "vitest";
import { Course } from "../src/domain/course";

describe("Course", () => {
  it("transitions draft to published", () => {
    const course = Course.reconstitute("CLEAN-101", "draft");

    expect(course.publish()).toBe("published");

    expect(course.status).toBe("published");
  });

  it("disallows publishing an already published course", () => {
    const course = Course.reconstitute("CLEAN-101", "published");

    expect(course.publish()).toBe("invalid_state");
    expect(course.status).toBe("published");
  });
});
~~~

Testing the entity requires no database or framework. It verifies the invariants at the center of both architectures.

### 6.2. Application Test with Fake Port

~~~ts
import { describe, expect, it, vi } from "vitest";
import { PublishCourse } from "../src/application/publish-course";
import { Course } from "../src/domain/course";

describe("PublishCourse", () => {
  it("saves entity when domain allows publishing", async () => {
    const course = Course.reconstitute("CLEAN-101", "draft");
    const save = vi.fn(async () => {});
    const useCase = new PublishCourse({
      async findById() { return course; },
      save,
    });

    await expect(useCase.execute("CLEAN-101"))
      .resolves.toEqual({ kind: "published" });

    expect(course.status).toBe("published");
    expect(save).toHaveBeenCalledWith(course);
  });

  it("does not save when course is not found", async () => {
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

The fake repository replaces infrastructure in the use case test. This shows that application depends on abstractions and can be tested independently of SQL.

### 6.3. Adapter Integration Test

The SQL adapter still needs its own integration test to verify:

- Rows are mapped accurately to entities and back.
- Queries use bound parameters.
- `save` updates the right record.
- Constraints, transactions, and migrations work.

You cannot conclude the SQL adapter is correct solely from domain/application unit tests. Likewise, an in-memory fake does not prove database transactions.

## 7. When Is Onion Phrasing Helpful, and When Is Clean Architecture Clearer?

| Context | How Onion Architecture Helps | How Clean Architecture Helps |
| --- | --- | --- |
| Domain with many invariants and complex rules | Keeps the domain model central, distinguishes domain services | Separates entities from specific use cases |
| Many actor workflows | Application services coordinate layers | Explicitly describes each use case and input/output boundaries |
| Multiple interface types | Keeps interfaces in outer rings | Explicitly identifies controllers, presenters, and gateways as interface adapters |
| Multiple databases/providers | Infrastructure depends on inner abstractions | Output ports and adapter implementations highlight substitution points |
| Team needs dependency control | Uses inner-ring/outer-ring rules | Uses the Dependency Rule and concrete boundaries to write architecture tests |

Neither architecture is automatically better just by its name. For a small app, one domain model, a few use cases, and an adapter may suffice. For systems with many workflows, teams, and integrations, naming boundaries clearly makes reviews and changes safer.

## 8. Common Misconceptions

| Misconception | What to Understand |
| --- | --- |
| Onion and Clean Architecture are completely identical | They share dependency direction but differ in presentation and emphasis |
| Every ring must be a separate project/folder | Folders are an organizational mechanism; true boundaries lie in dependencies and contracts |
| Infrastructure is always where repository interfaces are defined | Interfaces belong inward, where the need for that capability resides |
| Domain service and application service are the same | A domain service holds domain rules; an application service orchestrates use cases |
| Dependency inversion means runtime never calls the database | Runtime can still call an SQL adapter through an injected port |
| Using Onion means no ports/adapters are needed | Abstractions and adapters are still needed to swap technologies or isolate I/O |
| Passing unit tests proves the architecture is sound | Architecture tests are needed to check the dependency graph and integration tests for adapters |

## 9. How to Choose and Apply

1. Identify invariants and the domain model before splitting folders.
2. List the workflows/actors the application must support.
3. Define use cases and ports inward according to application needs.
4. Place HTTP, SQL, message brokers, and frameworks in the outer ring.
5. Use a composition root to inject implementations.
6. Test domain and use cases with unit tests; test adapters with integration/contract tests.
7. Add architecture tests to prevent outward-pointing imports.

### Review Checklist

- Is the domain model independent of frameworks and persistence?
- Do domain services contain domain rules rather than I/O?
- Do application services/use cases orchestrate rather than implementing SQL/HTTP themselves?
- Are ports defined inward relative to adapters?
- Do inbound and outbound adapters communicate through application boundaries?
- Is the composition root where implementations are assembled?
- Does the dependency graph point inward without cycles?
- Do domain/use case tests run without infrastructure?
- Do adapters have separate integration tests?

## 10. Practice Scenarios

**Scenario A — Replacing PostgreSQL with a document database:** Identify which files need to change and which stay the same if application depends only on `CourseRepository`.

**Scenario B — Domain service calling HTTP:** An `EnrollmentPolicy` calls a payment API to fetch transaction status. Analyze why this responsibility makes the domain core depend on infrastructure and propose an appropriate boundary.

**Scenario C — Comparing two diagrams:** Map Onion's Domain Model, Application Services, and Infrastructure to Clean Architecture's Entities, Use Cases, Interface Adapters, and Frameworks/Drivers. Name at least one point that does not map one-to-one.

**Hints:** (A) replace the SQL adapter and wiring; domain/use case/port remain unchanged if port semantics stay intact; (B) application calls a payment port, the adapter handles HTTP, and the policy evaluates only domain facts; (C) domain model aligns closely with entities, application services align with use cases, while infrastructure can span both interface adapters and frameworks/drivers.

## 11. Conclusion

Onion Architecture and Clean Architecture both protect the business core by pointing source dependencies inward. Onion emphasizes the domain model and dependency rings; Clean Architecture explicitly articulates entities, use cases, interface adapters, frameworks/drivers, and input/output boundaries.

When designing a system, align by actual responsibilities: invariants in domain, workflows in application, contracts in ports, and integrations in adapters. The architecture holds when use cases can be tested with fakes, adapters can be swapped via contracts, and the dependency graph prevents external details from leaking into the core.
