# Letting an Adapter Implement a Port Without the Use Case Knowing the Implementation Class

## 1. Problem: The Use Case Needs Infrastructure Without Depending on Infrastructure

In **Clean Architecture**, the **Dependency Rule** requires source-code dependency direction to go from outer layers to inner layers. A use case may **need to persist data**, **query external services**, or **send notifications** while remaining independent of PostgreSQL, HTTP clients, and frameworks.

This lesson belongs to the **Dependency Rule** chapter of the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE` module. The overarching goal of the module is to separate business policies from UI, databases, and frameworks by designing entities, use cases, boundaries, adapters, and composition roots, while testing dependency direction so system changes have minimal impact on business policies.

The central question is: **How can an adapter implement a capability required by a use case without the use case importing, instantiating, or knowing the name of that adapter?**

Example of an unsuitable design:

```ts
// application/EnrollLearner.ts — example VIOLATING the Dependency Rule
import { PgEnrollmentStore } from "../infrastructure/PgEnrollmentStore";
import { HttpCourseAvailability } from "../infrastructure/HttpCourseAvailability";

export class EnrollLearner {
  private readonly store = new PgEnrollmentStore(/* ... */);
  private readonly courses = new HttpCourseAvailability(/* ... */);

  async execute(learnerId: string, courseId: string) {
    // Both business logic and technology choices live here.
    // ...
  }
}
```

Even though the folder is named `application`, the code above depends directly on `infrastructure`. Replacing PostgreSQL, changing the HTTP client, or using fakes in unit tests all require modifying the use case.

The solution is **inverting dependencies with ports**:

1. The use case describes **what it needs** via an interface/port inside the inner layer.
2. An adapter in the outer layer **implements that contract** to talk to specific technologies.
3. The composition root at the application boundary **selects the implementation and passes it into the use case**.
4. The use case works against the port; at runtime, calls are dispatched to the wired adapter.

> **Principle to remember:** Which object **calls** which object at runtime does not determine source-code dependency direction. The use case calls a port and the adapter executes the call, yet **the adapter's source code depends on the port owned by application**, not the other way around.

## 2. Example Context: Enrolling a Learner in a Course

Suppose an online learning platform has the following business requirements:

- A learner submits `learnerId` and `courseId` to enroll in a course.
- The system determines whether the course is currently open for enrollment.
- If the course is open, the system records an enrollment with status `ENROLLED`.
- If the enrollment request duplicates a learner/course pair, return `already_exists` without creating a second record.
- Enrollment data is stored in PostgreSQL; enrollment availability is fetched from the course catalog service over HTTP.

This example is scoped to **one use case**; needs such as learner authentication, tuition, seat limits, or event emission can be added with separate rules and ports.

The use case must know the business concepts `Enrollment`, `EnrollmentStore`, and `CourseAvailability`, yet **does not need to know** `PgEnrollmentStore`, `HttpCourseAvailability`, SQL table names, service URLs, or the HTTP framework.

### Map of Layers and Dependency Directions

```mermaid
flowchart BT
  Domain["Domain: Enrollment"]
  App["Application: EnrollLearner"]
  Port["Application Ports: EnrollmentStore, CourseAvailability"]
  Http["Inbound Adapter: HTTP Controller"]
  Pg["Outbound Adapter: PgEnrollmentStore"]
  Course["Outbound Adapter: HttpCourseAvailability"]
  Root["Composition Root"]

  App --> Domain
  App --> Port
  Port --> Domain
  Http --> App
  Pg --> Port
  Pg --> Domain
  Course --> Port
  Root --> App
  Root --> Http
  Root --> Pg
  Root --> Course
```

**Arrows in the diagram represent source-code import/type-reference relationships.** There are no arrows from `App` or `Port` to `Pg`, `Course`, `Http`, or `Root`.

A possible file structure:

```text
src/
├── domain/
│   └── Enrollment.ts
├── application/
│   ├── ports.ts
│   └── EnrollLearner.ts
├── adapters/
│   └── http/
│       └── enrollController.ts
├── infrastructure/
│   ├── PgEnrollmentStore.ts
│   └── HttpCourseAvailability.ts
└── bootstrap/
    └── main.ts
```

Folder names are merely an organizational convention. **The real rule lies in the dependency graph**: a folder named `domain` that imports an ORM still violates the layering intent.

## 3. Step 1 — Entity Holds Business Invariants and Knows No Ports

```ts
// src/domain/Enrollment.ts
export class InvalidEnrollment extends Error {}

export class Enrollment {
  private constructor(
    readonly learnerId: string,
    readonly courseId: string,
    readonly status: "ENROLLED"
  ) {}

  static create(learnerId: string, courseId: string): Enrollment {
    if (!learnerId.trim() || !courseId.trim()) {
      throw new InvalidEnrollment("MISSING_LEARNER_OR_COURSE");
    }
    return new Enrollment(learnerId, courseId, "ENROLLED");
  }
}
```

`Enrollment` holds the data and simple invariant of an enrollment. It does not import repositories, HTTP clients, frameworks, or a database layer. Deciding **whether a course is open for enrollment** requires an external source of information, so that lookup is orchestrated in the use case through a port.

In this example, `Enrollment.create` accepts strings already type-validated and normalized by the input adapter. The `trim()` check guards the non-empty invariant; a real system might need value objects for learner ID, course ID, and richer rules.

## 4. Step 2 — Define Output Ports on the Application Side

```ts
// src/application/ports.ts
import type { Enrollment } from "../domain/Enrollment";

export type InsertOutcome = "created" | "already_exists";

// The use case needs to save an enrollment, without knowing SQL.
export interface EnrollmentStore {
  addIfAbsent(enrollment: Enrollment): Promise<InsertOutcome>;
}

// The use case needs to know if the course is open for enrollment,
// without knowing whether the catalog service uses REST or a cache.
export interface CourseAvailability {
  isOpenForEnrollment(courseId: string): Promise<boolean>;
}
```

The two interfaces above are called **output ports** or **driven ports**: the use case actively invokes them to perform work requiring external resources.

Why do ports live in `application`?

- **Contracts reflect business requirements**: `addIfAbsent` and `isOpenForEnrollment` are actions the application wants to perform.
- **Application owns the abstractions**: source code in `application` is permitted to import `domain` and its own ports.
- **Adapters carry out the details**: PostgreSQL or an HTTP client implements the abstraction using its respective technology.
- **No technical leaks**: ports do not return `SqlRow`, `AxiosResponse`, `HttpResponse`, or driver-specific exceptions.

### Why Use `addIfAbsent` Instead of `exists` Then `save`?

If two concurrent requests both see `exists() == false`, and then both call `save()`, two duplicate enrollments can appear. The `addIfAbsent` contract demands a **write operation that guarantees no duplicates**. The PostgreSQL adapter can enforce that using a unique constraint and `ON CONFLICT`.

The crucial point is that **the use case states a business-meaningful capability**, while how atomicity is guaranteed belongs to the adapter and storage engine. The port does not force the application to pick SQL syntax.

### What Should Not Go Into a Port?

```ts
// DO NOT: contract exposes technology to inner layer
interface BadEnrollmentStore {
  insertWithPrisma(tx: PrismaTransaction, row: EnrollmentDbRow): Promise<SqlResult>;
}

// PREFER: contract describes required behavior
interface EnrollmentStore {
  addIfAbsent(enrollment: Enrollment): Promise<InsertOutcome>;
}
```

A port should also not become a giant interface just because a database supports many CRUD operations. Design from **use case needs**, avoiding forcing every adapter to implement unused methods.

## 5. Step 3 — Use Case Receives Ports Only Through Constructor

```ts
// src/application/EnrollLearner.ts
import { Enrollment } from "../domain/Enrollment";
import type { CourseAvailability, EnrollmentStore } from "./ports";

export type EnrollCommand = Readonly<{
  learnerId: string;
  courseId: string;
}>;

export type EnrollResult = Readonly<{
  learnerId: string;
  courseId: string;
  status: "ENROLLED";
  outcome: "created" | "already_exists";
}>;

export class CourseNotOpen extends Error {
  constructor() {
    super("COURSE_NOT_OPEN");
  }
}

// Input port: controllers, CLI, or message consumers call into this.
export interface EnrollLearnerInputPort {
  execute(command: EnrollCommand): Promise<EnrollResult>;
}

export class EnrollLearner implements EnrollLearnerInputPort {
  constructor(
    private readonly courses: CourseAvailability,
    private readonly enrollments: EnrollmentStore
  ) {}

  async execute(command: EnrollCommand): Promise<EnrollResult> {
    const enrollment = Enrollment.create(
      command.learnerId,
      command.courseId
    );

    const open = await this.courses.isOpenForEnrollment(
      enrollment.courseId
    );
    if (!open) throw new CourseNotOpen();

    const outcome = await this.enrollments.addIfAbsent(enrollment);

    return {
      learnerId: enrollment.learnerId,
      courseId: enrollment.courseId,
      status: enrollment.status,
      outcome
    };
  }
}
```

Notice **all imports** of the use case: only `domain/Enrollment` and `application/ports`. It imports no adapter name whatsoever.

The constructor has two interface parameters. Whoever constructs `EnrollLearner` must provide objects implementing both contracts; this is **constructor injection**. The use case does not call `new PgEnrollmentStore()`, access a global singleton, or require a DI container to look up dependencies itself.

Policy flow:

1. Construct the entity to validate enrollment data.
2. Ask the `CourseAvailability` port whether the course is open for enrollment.
3. If closed, throw the business error `CourseNotOpen`.
4. If open, ask the `EnrollmentStore` port to record the enrollment if absent.
5. Return a transport-neutral result: `created` or `already_exists`.

The **input port** (`EnrollLearnerInputPort`) is the contract inbound adapters use to call the use case. **Output ports** (`CourseAvailability`, `EnrollmentStore`) are contracts the use case uses to call outward. All three can live in application, differing in **who calls whom**.

## 6. Step 4 — Outer Adapters Implement the Right Ports

### 6.1. SQL Adapter Implements `EnrollmentStore`

```ts
// src/infrastructure/PgEnrollmentStore.ts
import type { Enrollment } from "../domain/Enrollment";
import type { EnrollmentStore, InsertOutcome } from "../application/ports";

// Simplified interface for SQL client inside the adapter.
// Real projects can use an appropriate PostgreSQL driver.
type PgClient = {
  query(
    statement: string,
    parameters: ReadonlyArray<string>
  ): Promise<{ rows: Array<{ learner_id: string }> }>;
};

export class PgEnrollmentStore implements EnrollmentStore {
  constructor(private readonly client: PgClient) {}

  async addIfAbsent(enrollment: Enrollment): Promise<InsertOutcome> {
    const result = await this.client.query(
      "INSERT INTO enrollments (learner_id, course_id, status) " +
      "VALUES ($1, $2, $3) " +
      "ON CONFLICT (learner_id, course_id) DO NOTHING " +
      "RETURNING learner_id",
      [enrollment.learnerId, enrollment.courseId, enrollment.status]
    );

    return result.rows.length === 1 ? "created" : "already_exists";
  }
}
```

Assume PostgreSQL already has an appropriate unique constraint:

```sql
CREATE TABLE enrollments (
  learner_id TEXT NOT NULL,
  course_id TEXT NOT NULL,
  status TEXT NOT NULL,
  CONSTRAINT unique_enrollment UNIQUE (learner_id, course_id)
);
```

Now `ON CONFLICT ... DO NOTHING` is backed by the unique constraint, preventing two concurrent requests from creating two records. The adapter translates PostgreSQL-specific output into application's `InsertOutcome`.

**Import direction:** `PgEnrollmentStore → EnrollmentStore` and `PgEnrollmentStore → Enrollment`. There is no `EnrollLearner → PgEnrollmentStore`.

`implements EnrollmentStore` lets TypeScript verify the adapter matches the interface shape. However, the `implements` keyword **does not perform dependency injection itself** and does not guarantee import directions are kept right. In TypeScript, interfaces are erased at runtime; real objects still have to be created and passed in at the wiring point.

### 6.2. HTTP Adapter Implements `CourseAvailability`

```ts
// src/infrastructure/HttpCourseAvailability.ts
import type { CourseAvailability } from "../application/ports";

// Catalog system DTO, appearing only inside the adapter.
type CourseApiDto = {
  id: string;
  enrollment_status: "OPEN" | "CLOSED";
};

type CourseApiClient = {
  fetchCourse(id: string): Promise<CourseApiDto | null>;
};

export class HttpCourseAvailability implements CourseAvailability {
  constructor(private readonly client: CourseApiClient) {}

  async isOpenForEnrollment(courseId: string): Promise<boolean> {
    const dto = await this.client.fetchCourse(courseId);
    return dto !== null &&
      dto.id === courseId &&
      dto.enrollment_status === "OPEN";
  }
}
```

The adapter maps the external API's `enrollment_status` to the `boolean` the use case needs. When the data source changes to Redis or the REST API renames fields, the adapter is edited or replaced; `EnrollLearner` and `CourseAvailability` can keep the same contract if semantics stay unchanged.

**Distinguish business rejection from technical errors:** The abbreviated example assumes `fetchCourse` returns `null` for a non-existent course and throws on timeout/network failure. A real adapter must validate the DTO; it must never accidentally turn a timeout into `false`, because the use case would falsely report that the course is closed for enrollment. Normalize infrastructure errors into appropriate boundary errors so the interface handles them safely.

## 7. Step 5 — Composition Root Selects Implementations and Wires Layers

```ts
// src/bootstrap/main.ts — code illustrating wiring
import { EnrollLearner } from "../application/EnrollLearner";
import type { EnrollLearnerInputPort } from "../application/EnrollLearner";
import type { CourseAvailability, EnrollmentStore } from "../application/ports";
import { PgEnrollmentStore } from "../infrastructure/PgEnrollmentStore";
import { HttpCourseAvailability } from "../infrastructure/HttpCourseAvailability";
import { makeEnrollmentHandler } from "../adapters/http/enrollController";

// pgClient, courseApiClient, and app are initialized at bootstrap.
const enrollmentStore: EnrollmentStore = new PgEnrollmentStore(pgClient);
const courseAvailability: CourseAvailability =
  new HttpCourseAvailability(courseApiClient);

const enrollLearner: EnrollLearnerInputPort =
  new EnrollLearner(courseAvailability, enrollmentStore);

app.post("/enrollments", makeEnrollmentHandler(enrollLearner));
```

The composition root is where code **is allowed to know concrete implementations** because it is responsible for configuring the application. Swapping the SQL adapter for another store only requires changing the binding, provided the new adapter preserves `EnrollmentStore` semantics:

```ts
// Swap implementation at composition root:
const enrollmentStore: EnrollmentStore =
  new RemoteEnrollmentStore(remoteEnrollmentClient);

// EnrollLearner still receives only EnrollmentStore.
const useCase = new EnrollLearner(courseAvailability, enrollmentStore);
```

`RemoteEnrollmentStore` here is a **hypothetical name to illustrate swapping adapters**, not an existing class in the snippet.

With a DI container, the principle remains the same: **register bindings in the bootstrap layer**, such as binding a runtime `EnrollmentStore` token to the PostgreSQL class. Because TypeScript interfaces disappear after transpilation, containers often need runtime tokens like `Symbol` or abstract classes; framework tokens and decorators should not spread into domain/application if framework independence is the goal.

### Role of the Inbound HTTP Controller

The controller converts an HTTP request into an application command and converts the result into an HTTP response:

```ts
// src/adapters/http/enrollController.ts — adapter-level illustration
import type { EnrollLearnerInputPort } from "../../application/EnrollLearner";

export function makeEnrollmentHandler(useCase: EnrollLearnerInputPort) {
  return async (req: HttpRequest, res: HttpResponse) => {
    try {
      const command = parseEnrollmentRequest(req); // validate + authenticate
      const result = await useCase.execute(command);
      res.status(result.outcome === "created" ? 201 : 200).json({
        learner_id: result.learnerId,
        course_id: result.courseId,
        status: result.status,
        outcome: result.outcome
      });
    } catch (error) {
      const response = mapEnrollmentErrorToHttp(error);
      res.status(response.statusCode).json(response.body);
    }
  };
}
```

`HttpRequest`, `HttpResponse`, `parseEnrollmentRequest`, and `mapEnrollmentErrorToHttp` represent code belonging to the HTTP adapter; they are not imported in the use case. For instance, `CourseNotOpen` can map to `422 Unprocessable Content`, malformed input to `400 Bad Request`, and temporary service outage to `503 Service Unavailable`.

If the interface switches from REST to CLI, gRPC, or a message queue, the inbound adapter changes how it parses and presents, while the input port can stay the same.

## 8. Two Easily Confused Diagrams: Source Dependencies vs. Runtime Calls

**Source code (compile time):**

```mermaid
flowchart LR
    UC["EnrollLearner"]
    P["EnrollmentStore (interface)"]
    PG["PgEnrollmentStore"]
    BOOT["Composition Root"]

    UC -->|"import type"| P
    PG -->|"implements / import type"| P
    BOOT -->|"new / wiring"| UC
    BOOT -->|"new / wiring"| PG
```

The diagram above has no `EnrollLearner → PgEnrollmentStore` edge. The port is the meeting point between the use case and the implementation; **the adapter's dependency points toward the abstraction**.

**Execution flow (runtime):**

```mermaid
sequenceDiagram
    autonumber
    actor Learner as Learner
    participant H as HTTP Controller
    participant UC as EnrollLearner
    participant CA as HttpCourseAvailability
    participant DB as PgEnrollmentStore
    Learner->>H: POST /enrollments
    H->>UC: execute(command)
    UC->>CA: isOpenForEnrollment(courseId)
    CA-->>UC: true
    UC->>DB: addIfAbsent(enrollment)
    DB-->>UC: created
    UC-->>H: EnrollResult
    H-->>Learner: 201 Created
```

Even though at runtime `UC` calls objects that are `HttpCourseAvailability` or `PgEnrollmentStore`, **variables and parameters in UC code are declared with interface types**. Concrete objects were passed in earlier from bootstrap.

When `already_exists` is returned, the SQL adapter creates no new row; the controller may return `200 OK`. This is an example API convention, not a fixed requirement of Clean Architecture.

### Ownership Comparison Table

| Component | Allowed to know | Should not know |
| --- | --- | --- |
| `Enrollment` (domain) | Enrollment invariants, business states | SQL, HTTP, repositories, DI container |
| `EnrollLearner` (application) | Entities, commands/results, ports | Concrete PostgreSQL/HTTP adapters, drivers |
| `EnrollmentStore` (application port) | Save behavior and `created/already_exists` outcomes | Tables, transaction objects, ORM DTOs |
| `PgEnrollmentStore` (outbound adapter) | Port, entity, SQL driver, and storage schema | Policy decision on open enrollment |
| `HttpCourseAvailability` (outbound adapter) | Port, catalog API, DTO mapping | Full use case orchestration flow |
| `HTTP controller` (inbound adapter) | Input port, request/response, and error mapping | SQL queries, external service SDKs |
| `Composition root` | All classes needing instantiation and wiring | Arbitrary new business rules placed in bootstrap |

## 9. Testing Use Cases with Fakes and Adapters with Real Infrastructure

### 9.1. Unit Tests: Use Fakes Satisfying Ports Without a Database

```ts
import { strict as assert } from "node:assert";
import type { CourseAvailability, EnrollmentStore } from "../src/application/ports";
import { EnrollLearner } from "../src/application/EnrollLearner";
import type { Enrollment } from "../src/domain/Enrollment";

const saved: Enrollment[] = [];
const courses: CourseAvailability = {
  isOpenForEnrollment: async (courseId) => courseId === "clean-101"
};
const enrollments: EnrollmentStore = {
  addIfAbsent: async (enrollment) => {
    saved.push(enrollment);
    return "created";
  }
};

const useCase = new EnrollLearner(courses, enrollments);
const result = await useCase.execute({
  learnerId: "learner-42",
  courseId: "clean-101"
});

assert.equal(result.outcome, "created");
assert.equal(result.status, "ENROLLED");
assert.equal(saved.length, 1);
assert.equal(saved[0].courseId, "clean-101");
```

This test exercises the use case **purely with abstractions**, needing neither PostgreSQL nor an HTTP server. Additional cases to test:

- Closed course → `CourseNotOpen`, `addIfAbsent` is never called.
- Repository returns `already_exists` → result reflects duplicate without reporting newly created.
- Empty learner or course ID → entity rejects; no write operation occurs.
- Port throws a technical error → use case does not pretend to return `created`.

There is no need to write a fake class for every test: object literals satisfying the interface suffice. This is also a benefit of **structural typing** in TypeScript.

### 9.2. Integration/Contract Tests: Does the Adapter Keep the Port's Promise?

Unit tests do not prove that PostgreSQL enforces uniqueness under two concurrent requests. Test the adapter against a database configured like production:

1. Call `addIfAbsent` for an enrollment → `created`, exactly one row.
2. Call again with the same `(learnerId, courseId)` pair → `already_exists`, still only one row.
3. Issue two concurrent operations → at most one reports `created`, exactly one row.
4. SQL connection errors are surfaced as errors, not silently mapped to `already_exists`.

Similarly, test the HTTP catalog adapter against a mock server: DTO returning `enrollment_status = OPEN` → `true`; `CLOSED` → `false`; network errors are not mistaken for closed status.

### 9.3. Architecture Tests: Block Wrong-Way Imports

TypeScript only checks whether an adapter has all the port's methods; it **does not prevent** someone from adding an import like this:

```ts
// Wrong even though it compiles:
import { PgEnrollmentStore } from "../infrastructure/PgEnrollmentStore";
```

Set dependency rules in CI using an import-enforcement tool (e.g., ESLint import restrictions or dependency-cruiser). Relationships to block:

| Source | Forbidden to import from |
| --- | --- |
| `src/domain/**` | `src/application/**`, `src/adapters/**`, `src/infrastructure/**`, `src/bootstrap/**` |
| `src/application/**` | `src/adapters/**`, `src/infrastructure/**`, `src/bootstrap/**` |
| `src/adapters/**` | Bootstrap/composition-root modules |

Check **path aliases, re-exports via barrel files, and runtime imports** as well; inspecting only relative imports by eye will miss indirect violations. `import type` also represents a type dependency in source code so it must point the right way, even without a runtime import.

## 10. Traps When "There Is Already an Interface" Yet Dependencies Still Point Wrong

| Sign | Why it is still a problem | How to fix |
| --- | --- | --- |
| Port lives in `infrastructure` and application imports the port from there | Inner layer depends outward on outer package even though it only imports an interface | Place port under use case's ownership in application, or core package with inward-only dependencies |
| Use case accepts `EnrollmentStore` yet calls `new PgEnrollmentStore()` inside | Constructor injection is merely ceremonial; use case still picks the implementation | Remove concrete instantiation from use case; wire at composition root |
| Port returns `Prisma.Model` or `AxiosResponse` | Abstraction is polluted by technology DTOs/SDKs | Define neutral entities, value objects, or DTOs and map in adapter |
| Use case calls service locator `container.get("pgStore")` | Use case depends on config/initialization mechanism and has hidden dependencies | Inject dependencies explicitly |
| Framework DI decorators leak into entities and application | Inner layer is tied to framework right at class declaration | Register bindings via bootstrap or use an adapter declaring tokens |
| Adapter merely wraps an SQL method while letting the use case pass SQL strings | Use case still chooses technology and data structure | Express business behavior in port names and neutral parameters |
| One shared interface contains dozens of unrelated CRUD operations | Application becomes coupled to persistence layer needs | Design small interfaces tailored to each use case's needed behaviors |
| Fake tests pass yet database creates duplicate records | Contract is not atomically fulfilled by adapter | Add unique constraint, atomic operation, and integration tests |

Note: **not every interface is a useful port**. An interface merely renamed from `PostgresRepository` to `IRepository` that still contains `transaction`, `tableName`, or `rawQuery` may still fail to establish a business boundary.

## 11. Changing Requirements to Self-Verify Boundaries

Try the following three scenarios:

**Scenario A — Replace PostgreSQL with a remote storage API.** Write `RemoteEnrollmentStore implements EnrollmentStore`, ensuring `addIfAbsent` preserves the semantics of never creating duplicate records even under concurrent requests. At the composition root, swap the old binding for the new implementation. If you have to edit `EnrollLearner` just because of how the API is called, re-examine the port.

**Scenario B — Course catalog moves from HTTP to a cache.** Write `CachedCourseAvailability implements CourseAvailability`. Check cache freshness policy: if stale data makes a closed course still appear open, that is a port/adapter semantic issue to handle explicitly, not merely swapping an import package.

**Scenario C — Business adds a 30-learner cap per course.** This is a real policy change; the use case/port may need a new design, such as `SeatReservation` with an atomic reservation operation, rather than fetching a count and checking via race-prone read-before-write. **Clean Architecture does not promise that inner layers will never need edits**: it isolates technical reasons for change, while valid business rule changes may modify inner layers.

## 12. Exercises and Self-Check Questions

1. **Fix wrong-way import.** Given `EnrollLearner` currently importing `PrismaClient` and calling `prisma.enrollment.create`, identify the appropriate port, where to declare it, which adapter class to create, and where to pass the dependency into the use case.
2. **Draw two separate diagrams.** One runtime diagram showing `EnrollLearner → EnrollmentStore.addIfAbsent → PostgreSQL`; one source-code dependency diagram showing `EnrollLearner → EnrollmentStore ← PgEnrollmentStore`. Explain the meaning of arrows in each diagram.
3. **Check port semantics.** Why is returning `already_exists` on an SQL timeout wrong even if it does not crash the system? Design appropriate error handling.
4. **Check race conditions.** Why are separate `exists()` then `insert()` checks insufficient to avoid duplicates under two concurrent requests? Point out the responsibilities of database constraints and adapters.
5. **Evaluate framework replacement.** If removing a DI framework currently in use, list which files must be edited. If entities and use cases must be edited solely due to framework decorators, what refactoring makes sense?

### Guiding Answers

- **Who owns the port?** Whoever defines the need—namely application/use case. Outer adapters implement the port.
- **Which layer may import concrete adapters?** The composition root and appropriate outer configuration layers; the use case does not import concrete adapters.
- **Does `implements` perform injection automatically?** No. It only checks the contract at compile time; the composition root still needs to instantiate and pass the object.
- **Does changing the SQL driver require editing the use case?** No, if behavior and port contracts stay intact. If business logic changes, inner layers may need updates.
- **Should we test only with fakes?** No. Fakes test the use case; contract/integration tests verify that real implementations fulfill port semantics accurately, especially uniqueness and transactions.
- **How to prove the Dependency Rule is intact?** Combine inspecting import diagrams, enforcing import limits via architecture tests, and running standalone tests without booting frameworks/infrastructure.

**Conclusion:** To let an adapter implement a port without the use case knowing the implementation class, let **application own the interface and data contracts**, let **the adapter import and implement the interface**, and then let **the composition root select the concrete implementation to inject**. This is how the Dependency Rule is applied in source code even when runtime calls flow from the use case to databases or external services.
