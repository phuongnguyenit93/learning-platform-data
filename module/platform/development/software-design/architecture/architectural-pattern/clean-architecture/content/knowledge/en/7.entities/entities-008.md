# Keeping Entities Independent of HTTP, Databases, and Framework Lifecycles

## 1. Lesson Objectives

In Clean Architecture, an **Entity** represents identity, state, and core business rules that must remain true regardless of whether users interact via the web, a mobile app, or a background job. An Entity should not have to change whenever the team switches HTTP frameworks, ORM libraries, database engines, or runtime object-creation/destruction strategies.

For example, a course enrollment may transition from **pending** to **confirmed** only if it is in a valid state. That rule holds whether requests arrive via Express, NestJS, or a message queue, and regardless of whether enrollments are stored with Prisma, TypeORM, or raw SQL.

This lesson answers five core questions:

1. How do we distinguish a **Domain Entity** from HTTP DTOs, ORM models, and framework-managed objects?
2. Where do we draw boundaries so Entity code never imports UI, database, or framework modules?
3. How do we design Entity constructors/factories, behaviors, and invariants without relying on lifecycle hooks?
4. How do mappers, repository ports, use cases, and the composition root collaborate to persist and load Entities?
5. How do we test and verify dependencies to prove Entities are genuinely independent?

Within our learning-platform context, we will use **confirming a course enrollment** to design an Entity in pure TypeScript and connect it to HTTP and Prisma through outer layers.

## 2. Distinguishing Objects That Share the Name "Entity"

In technical docs and libraries, the word *entity* carries several meanings. This ambiguity is a common root cause of ORM-coupled designs.

| Object Kind | Responsibility | Example | Belongs in Domain? |
| --- | --- | --- | --- |
| **Domain Entity** | Holds identity, state, and business rules across operations | Enrollment: pending, confirmed; cannot confirm twice | Yes |
| **Value Object** | Value defined by its contents; may hold validation and behavior | `CourseId`, `Money`, `DateRange` | Yes, when domain-meaningful |
| **HTTP request/response DTO** | Data shape exchanged across a protocol boundary | JSON with `enrollmentId`, HTTP status 200 | No; belongs to inbound adapter/presenter |
| **ORM entity / database record** | Reflects column mappings, relations, keys, and ORM mechanics | Prisma `Enrollment` model, TypeORM `@Entity` class | No; belongs to persistence adapter |
| **Framework-managed object** | Objects instantiated by DI containers, request scopes, or runtime lifecycles | Controllers, providers, sessions, `EntityManager` | No; belongs to outer layers |

A **Domain Entity** may share identifiers and field names with a database record. That overlap does not require them to be the same class. The domain cares about **business meaning**, while the ORM cares about **loading and storing**; adapters map between the two models when needed.

An Entity also differs from a Use Case: an Entity enforces business conditions of **a concept or consistency boundary**; a Use Case orchestrates steps toward an application goal—such as finding an enrollment, confirming it, and requesting persistence.

## 3. Applying the Dependency Rule to Entities

The **Dependency Rule** requires source-code dependencies to point inward toward more stable policies. In a layered architecture, technologies such as web frameworks and ORMs sit on the outside, while Entities sit inside.

In the diagram below, **A → B means source file A may import or reference B**. This is a source-code dependency graph, not runtime call order.

~~~mermaid
flowchart TB
  subgraph OUT["Frameworks & Drivers"]
    BOOT["Composition Root"]
    EXPRESS["Express"]
    PRISMA["Prisma / Database"]
  end
  subgraph ADAPTER["Interface Adapters"]
    HTTP["ConfirmEnrollment HTTP Controller"]
    DB["PrismaEnrollmentRepository"]
  end
  subgraph APP["Application / Use Cases"]
    UC["ConfirmEnrollment"]
    PORT["EnrollmentRepository port"]
    CLOCK["Clock port"]
  end
  subgraph DOMAIN["Domain / Entities"]
    E["Enrollment Entity"]
    ERROR["DomainError"]
  end
  BOOT --> HTTP
  BOOT --> DB
  BOOT --> UC
  HTTP --> EXPRESS
  HTTP --> UC
  DB --> PRISMA
  DB --> PORT
  DB --> E
  UC --> PORT
  UC --> CLOCK
  UC --> E
  E --> ERROR
~~~

To confirm an enrollment, the Use Case **calls** a method on the repository port while the injected runtime object is the Prisma adapter. That does not mean the Use Case or Entity imports concrete Prisma classes. Runtime call direction and source-code dependency direction are distinct; **Dependency Inversion** lets inner layers define contracts while outer layers implement them.

A properly bounded Entity:

- **May know:** value objects, domain errors, other domain policies in the same layer, basic data types, and pure libraries with no infrastructure coupling.
- **Should not know:** Express `Request`/`Response`, HTTP status codes, API JSON schemas, ORM models, database connections, `EntityManager`, external SDKs, controllers, DI containers, or framework-specific lifecycle hooks.
- **May receive as data:** timestamps, already-interpreted auth state, validated values, or results from external services formatted as domain data. It does not need to know how those inputs were fetched.

Independence does not mean an Entity **cannot use any library**. A pure utility library can fit if it never couples the Domain to frameworks or external protocols. Library choices still merit evaluation for stability and changeability, yet the key rule is never letting infrastructure details dictate the domain model.

## 4. Three Forms of Coupling to Eliminate

### 4.1. Entities Depending on HTTP

Bad example:

~~~ts
// domain/enrollment.ts — VIOLATING example
import type { Request, Response } from "express";

export class Enrollment {
  confirm(req: Request, res: Response): void {
    if (req.body.status !== "PENDING") {
      res.status(409).json({ error: "INVALID_TRANSITION" });
      return;
    }
    res.status(200).json({ status: "CONFIRMED" });
  }
}
~~~

This class knows Express request structure, picks HTTP status codes, and formats JSON. Moving to a CLI or message consumer forces building fake HTTP requests or rewriting confirmation logic.

**Correct boundary:**

- The HTTP controller parses paths, headers, and request bodies; validates formats, authenticates at the boundary, and translates into plain inputs.
- The Use Case finds the Entity and invokes business behavior.
- The Entity returns new state or throws a **Domain Error** with a business-meaningful code.
- The controller/presenter maps application results or errors to HTTP statuses and JSON; a CLI adapter maps them to text output.

HTTP 409, 404, and 200 are protocol representations of outcomes. "Cannot confirm an already-confirmed enrollment" is a **business rule**. Those two belong in separate places.

### 4.2. Entities Depending on Databases or ORMs

Bad example:

~~~ts
// domain/enrollment.ts — VIOLATING example
import { PrismaClient } from "@prisma/client";

export class Enrollment {
  constructor(private readonly prisma: PrismaClient) {}

  async confirm(id: string) {
    const row = await this.prisma.enrollment.findUnique({ where: { id } });
    if (!row) return null;
    return this.prisma.enrollment.update({
      where: { id },
      data: { status: "CONFIRMED" },
    });
  }
}
~~~

Here the Entity enforces policy while querying tables directly. Testing confirmation rules requires a `PrismaClient` or complex mocks; swapping the ORM risks breaking domain code. Another common error is passing Prisma models or TypeORM classes directly into Domain methods, coupling Entities to ORM-owned types.

**Correct boundary:** Application defines a repository port tailored to use-case needs; the persistence adapter implements the port and translates ORM records to Domain Entities. The Entity itself does not need to know table column names, foreign keys, or transaction APIs.

Not every field resembling a column is a bad dependency: a Domain Entity can legitimately have **id, status, createdAt** when they carry business meaning. Improper coupling comes from using ORM-mandated types, annotations, methods, or lifecycles.

### 4.3. Entities Depending on Framework Lifecycles

Frameworks may manage objects by **request scope**, **singleton**, **transaction scope**, **session**, or callbacks like **onInit**, **beforeSave**, and **onDestroy**. If business rules execute only inside such technical callbacks, Entity behavior changes whenever instantiated outside the framework.

Error-prone example:

~~~ts
// VIOLATING example: business rules hidden inside a persistence hook
@Entity()
export class EnrollmentRecord {
  @Column()
  status!: string;

  @BeforeUpdate()
  ensureAllowedTransition() {
    // Runs only when the ORM fires this lifecycle hook.
  }
}
~~~

This snippet is illustrative rather than representing every ORM's exact syntax. The flaw is that **rules are enforced only when flowing through one specific storage mechanism**. Direct SQL edits, bulk updates skipping hooks, plain-object unit tests, or framework swaps can all bypass invariants.

An Entity may have a **business lifecycle** such as "pending → confirmed → cancelled." That lifecycle must be expressed via explicit methods, states, and rules inside the Domain. It is completely distinct from the **technical lifecycle** of an HTTP request, ORM session, or DI container.

**Practical rule:** An Entity never opens transactions, acquires database connections, resolves request-scoped services, registers framework handlers, makes HTTP calls, or relies on container callbacks to become valid. The composition root and outer adapters manage creating and closing those technical resources.

## 5. Designing a Pure TypeScript Domain Entity

Assume these enrollment rules:

1. Each `Enrollment` has a unique ID, student ID, course ID, and creation timestamp.
2. When created, `Enrollment` starts in **PENDING** status.
3. Only a `PENDING` `Enrollment` may be confirmed.
4. Once confirmed, it must carry a confirmation timestamp no earlier than its creation timestamp.
5. An already-confirmed `Enrollment` cannot be confirmed a second time.

These rules belong to the Domain; they mention neither HTTP, ORMs, nor framework object lifecycles. The code below uses a factory for creation, a `restore` method for rehydrating persisted state, and a business method returning a new `Enrollment`.

### 5.1. Entity Implementation

~~~ts
// src/domain/enrollment.ts
export type EnrollmentStatus = "PENDING" | "CONFIRMED";

export type EnrollmentSnapshot = Readonly<{
  id: string;
  studentId: string;
  courseId: string;
  status: EnrollmentStatus;
  createdAt: string;     // ISO-8601 UTC
  confirmedAt: string | null;
}>;

export class EnrollmentDomainError extends Error {
  constructor(
    public readonly code: "INVALID_ENROLLMENT" | "INVALID_TRANSITION",
  ) {
    super(code);
    this.name = "EnrollmentDomainError";
  }
}

function isoTime(value: Date): string {
  if (!(value instanceof Date) || Number.isNaN(value.getTime())) {
    throw new EnrollmentDomainError("INVALID_ENROLLMENT");
  }
  return value.toISOString();
}

function isCanonicalIsoTime(value: unknown): value is string {
  if (typeof value !== "string") return false;
  const parsed = new Date(value);
  return !Number.isNaN(parsed.getTime()) &&
    parsed.toISOString() === value;
}

function nonBlank(value: unknown): value is string {
  return typeof value === "string" && value.trim().length > 0;
}

export class Enrollment {
  private constructor(private readonly data: EnrollmentSnapshot) {}

  static create(
    id: string,
    studentId: string,
    courseId: string,
    now: Date,
  ): Enrollment {
    return Enrollment.restore({
      id,
      studentId,
      courseId,
      status: "PENDING",
      createdAt: isoTime(now),
      confirmedAt: null,
    });
  }

  static restore(snapshot: EnrollmentSnapshot): Enrollment {
    if (
      !nonBlank(snapshot.id) ||
      !nonBlank(snapshot.studentId) ||
      !nonBlank(snapshot.courseId) ||
      !isCanonicalIsoTime(snapshot.createdAt)
    ) {
      throw new EnrollmentDomainError("INVALID_ENROLLMENT");
    }

    if (snapshot.status === "PENDING") {
      if (snapshot.confirmedAt !== null) {
        throw new EnrollmentDomainError("INVALID_ENROLLMENT");
      }
    } else if (snapshot.status === "CONFIRMED") {
      if (
        !isCanonicalIsoTime(snapshot.confirmedAt) ||
        snapshot.confirmedAt < snapshot.createdAt
      ) {
        throw new EnrollmentDomainError("INVALID_ENROLLMENT");
      }
    } else {
      throw new EnrollmentDomainError("INVALID_ENROLLMENT");
    }

    return new Enrollment({ ...snapshot });
  }

  confirm(now: Date): Enrollment {
    if (this.data.status !== "PENDING") {
      throw new EnrollmentDomainError("INVALID_TRANSITION");
    }

    return Enrollment.restore({
      ...this.data,
      status: "CONFIRMED",
      confirmedAt: isoTime(now),
    });
  }

  get id(): string {
    return this.data.id;
  }

  get status(): EnrollmentStatus {
    return this.data.status;
  }

  snapshot(): EnrollmentSnapshot {
    return { ...this.data };
  }
}
~~~

**Why is this design independent?**

- The Entity uses only TypeScript and plain data types, importing no Express, Prisma, containers, or external SDKs.
- Factory **create** and **restore** both enforce valid state structure. Loading from a database does not exempt records from Domain rules.
- **confirm** guards the state transition without issuing SQL queries or returning HTTP responses.
- Timestamps are **passed in**, avoiding any need for the Entity to know requests, clock services, or framework lifecycle hooks.
- State is encapsulated in a private object. Mutations return a fresh instance; `snapshot()` returns a copy, preventing external mutation outside Domain behaviors.

The example uses canonical ISO timestamps to keep snapshots simple, though another design could use a time Value Object. The core point is not strings vs. `Date`s, but that **the Entity owns invariants and knows nothing about how time is fetched or data is persisted**.

Only two statuses are shown here. Adding cancellation, refunds, seat reservations, or deadlines requires adding appropriate policies and behaviors—never sneak in transitions by letting adapters update `status` directly.

### 5.2. `create` and `restore` Have Different Responsibilities

**Create** starts a new Entity under current business policies. It must establish a valid initial state.

**Restore (rehydration)** reconstructs an Entity from persisted data. `restore` must ensure state structure violates none of the invariants the rest of the application relies on. If legacy rows are malformed or missing data, adapters or migrations must handle them under an explicit strategy—never silently tweak values just to pass validation.

Consider policy evolution as well: historical records valid under an earlier version might fail newer rules. Systems need migration plans, versioning, or legacy-state interpretation rules rather than stripping invariant checks out of `restore`.

## 6. Use Cases Own Workflows, Entities Own Invariants

The **ConfirmEnrollment** Use Case must look up the Enrollment, call confirmation behavior, and persist the new state. Accessing the database is a *need* of the use case, not something the Entity performs itself.

### 6.1. Declaring Ports in the Application Layer

~~~ts
// src/application/ports.ts
import type { Enrollment } from "../domain/enrollment";

export interface EnrollmentRepository {
  findById(id: string): Promise<Enrollment | null>;
  save(enrollment: Enrollment): Promise<void>;
}

export interface Clock {
  now(): Date;
}
~~~

Ports define capabilities in business terms. They return no Prisma models, database connections, or transaction objects. The **Clock** port makes time controllable in tests; composition-root wiring can pass the system clock in production.

### 6.2. Use Case Orchestrating Behavior

~~~ts
// src/application/confirm-enrollment.ts
import type { EnrollmentRepository, Clock } from "./ports";

export class EnrollmentNotFoundError extends Error {
  constructor() {
    super("ENROLLMENT_NOT_FOUND");
  }
}

export class ConfirmEnrollment {
  constructor(
    private readonly enrollments: EnrollmentRepository,
    private readonly clock: Clock,
  ) {}

  async execute(input: { enrollmentId: string }) {
    const enrollment = await this.enrollments.findById(input.enrollmentId);
    if (!enrollment) throw new EnrollmentNotFoundError();

    const confirmed = enrollment.confirm(this.clock.now());
    await this.enrollments.save(confirmed);

    return {
      enrollmentId: confirmed.id,
      status: confirmed.status,
    };
  }
}
~~~

The Use Case decides **operation ordering** and application output. The Entity decides **whether the state transition is allowed**. Neither contains HTTP status codes or SQL queries.

This abbreviated example assumes caller identity and authorization were checked at an appropriate boundary. Production systems must enforce confirmation permissions, validate inputs, and handle storage errors per specification.

## 7. Adapters Translate from HTTP and Databases

### 7.1. HTTP Controller Only Translates Data

~~~ts
// src/adapters/http/confirm-enrollment-handler.ts
import type { Request, Response, NextFunction } from "express";
import type { ConfirmEnrollment } from "../../application/confirm-enrollment";

export function confirmEnrollmentHandler(useCase: ConfirmEnrollment) {
  return async (req: Request, res: Response, next: NextFunction) => {
    try {
      const result = await useCase.execute({
        enrollmentId: req.params.id,
      });
      res.status(200).json(result);
    } catch (error) {
      next(error);
    }
  };
}
~~~

The controller knows Express, yet the Entity knows nothing about the controller. HTTP error middleware can map **ENROLLMENT_NOT_FOUND** to HTTP 404 or **INVALID_TRANSITION** to HTTP 409. For a CLI adapter, those same two error codes become text messages. Protocol decisions stay out of the Domain.

### 7.2. Prisma Adapter Maps Records to Entities

Assume the Prisma schema defines an **enrollment** model with fields **id**, **studentId**, **courseId**, **status**, **createdAt**, and **confirmedAt**. The adapter converts ORM data types into Domain snapshots; raw records never enter the Use Case directly.

~~~ts
// src/adapters/db/prisma-enrollment-repository.ts
import type { PrismaClient } from "@prisma/client";
import { Enrollment } from "../../domain/enrollment";
import type { EnrollmentStatus } from "../../domain/enrollment";
import type { EnrollmentRepository } from "../../application/ports";

export class PrismaEnrollmentRepository implements EnrollmentRepository {
  constructor(private readonly db: PrismaClient) {}

  async findById(id: string): Promise<Enrollment | null> {
    const row = await this.db.enrollment.findUnique({ where: { id } });
    if (!row) return null;

    if (row.status !== "PENDING" && row.status !== "CONFIRMED") {
      throw new Error("UNSUPPORTED_PERSISTED_STATUS");
    }

    const status: EnrollmentStatus = row.status;
    return Enrollment.restore({
      id: row.id,
      studentId: row.studentId,
      courseId: row.courseId,
      status,
      createdAt: row.createdAt.toISOString(),
      confirmedAt: row.confirmedAt?.toISOString() ?? null,
    });
  }

  async save(enrollment: Enrollment): Promise<void> {
    const data = enrollment.snapshot();
    await this.db.enrollment.update({
      where: { id: data.id },
      data: {
        status: data.status,
        confirmedAt: data.confirmedAt === null
          ? null
          : new Date(data.confirmedAt),
      },
    });
  }
}
~~~

The adapter knows the Prisma schema, database `Date` types, column names, and update mechanics; the Entity knows only business policies. Switching from Prisma to a raw-SQL repository requires changing only the adapter and wiring **when application contracts stay intact**.

**Important limitation of this example:** The `find → confirm → save` sequence above does not prevent two concurrent requests from confirming simultaneously. In production, the repository needs optimistic concurrency (a version column or conditional status check), appropriate locking/transactions, or an atomic update; on conflict, the adapter translates the technical failure into a well-defined application outcome/error. The domain protects rules on one in-memory object; the database protects consistency guarantees across concurrent operations.

Additionally, this example repository implements **loading and updating** an existing `Enrollment`. Creating new enrollments may have its own use case and repository method; avoid cramming every operation into one catch-all `save` method if that obscures contracts.

### 7.3. Composition Root Manages Technical Lifecycles

~~~ts
// src/bootstrap/main.ts (wiring illustration)
const prisma = new PrismaClient();
const repository = new PrismaEnrollmentRepository(prisma);
const useCase = new ConfirmEnrollment(repository, {
  now: () => new Date(),
});

app.post(
  "/enrollments/:id/confirm",
  confirmEnrollmentHandler(useCase),
);

// On application shutdown, bootstrap closes the Prisma connection.
~~~

This abbreviated snippet omits imports, app setup, and error middleware to highlight wiring. The **Composition root** knows both implementations and abstractions, managing scopes, connections, configuration, and shutdown. The Entity remains a plain business object: no request scopes, container tokens, startup/shutdown callbacks, or service locators.

## 8. Testing to Prove Independence

Practical proof of independence is testing the Entity by instantiating it in memory—without booting Express, creating a `PrismaClient`, mocking HTTP requests, or relying on ORM lifecycles.

### 8.1. Unit Testing Entity Invariants

~~~ts
import { describe, expect, it } from "vitest";
import {
  Enrollment,
  EnrollmentDomainError,
} from "../src/domain/enrollment";

describe("Enrollment", () => {
  it("confirms only a pending enrollment", () => {
    const created = Enrollment.create(
      "enr-1", "student-1", "course-1",
      new Date("2026-01-01T10:00:00.000Z"),
    );

    const confirmed = created.confirm(
      new Date("2026-01-02T10:00:00.000Z"),
    );

    expect(created.status).toBe("PENDING");
    expect(confirmed.status).toBe("CONFIRMED");
    expect(confirmed.snapshot().confirmedAt).toBe(
      "2026-01-02T10:00:00.000Z",
    );
    expect(() => confirmed.confirm(new Date())).toThrow(
      EnrollmentDomainError,
    );
  });

  it("rejects inconsistent persisted data", () => {
    expect(() => Enrollment.restore({
      id: "enr-2",
      studentId: "student-1",
      courseId: "course-1",
      status: "CONFIRMED",
      createdAt: "2026-01-01T10:00:00.000Z",
      confirmedAt: null,
    })).toThrow(EnrollmentDomainError);
  });
});
~~~

These tests verify rules directly when invoking the Entity. If state protection lived solely in an ORM **beforeUpdate** hook, unit tests would fail to observe proper behavior without the ORM. Testing is straightforward because the Domain pulls in zero external dependencies.

### 8.2. Unit Testing Use Cases with Fake Ports

~~~ts
import { it, expect } from "vitest";
import { Enrollment } from "../src/domain/enrollment";
import { ConfirmEnrollment } from "../src/application/confirm-enrollment";

it("confirms enrollment via fake repository and fixed clock", async () => {
  const records = new Map<string, Enrollment>();
  records.set(
    "enr-1",
    Enrollment.create(
      "enr-1", "student-1", "course-1",
      new Date("2026-01-01T10:00:00.000Z"),
    ),
  );

  const useCase = new ConfirmEnrollment(
    {
      findById: async (id) => records.get(id) ?? null,
      save: async (value) => { records.set(value.id, value); },
    },
    { now: () => new Date("2026-01-02T10:00:00.000Z") },
  );

  const result = await useCase.execute({ enrollmentId: "enr-1" });
  expect(result.status).toBe("CONFIRMED");
  expect(records.get("enr-1")?.status).toBe("CONFIRMED");
});
~~~

Fake ports prove the Use Case does not need to know which repository runs in production. Still, **unit tests do not prove an adapter satisfies its contract**. Integration tests against a real database or controlled environment must verify:

- Mappers restore Entities accurately and catch invalid data.
- Adapters handle missing records, schema changes, and failed transactions.
- Two concurrent confirmation calls do not overwrite state in violation of policy.
- Framework/ORM errors are classified and translated at the proper boundary.

## 9. Refactoring Away from Active Record or ORM Entities

Existing systems often have ORM classes that hold data, execute queries, and contain business methods all together. Separating the Domain should proceed flow by flow while preserving user-facing behavior.

**Before separation:**

~~~text
HTTP Controller
  -> ORM Enrollment model
       -> load from DB
       -> mutate status
       -> beforeUpdate lifecycle hook
       -> save to DB
~~~

**After separation:**

~~~text
HTTP Controller -> ConfirmEnrollment Use Case
                        |                 ^
                        v                 |
                  Enrollment Domain       |
                        ^                 |
                        |                 |
                EnrollmentRepository port
                        ^
                        |
               Prisma Repository Adapter -> ORM / Database
~~~

The diagram shows the collaboration paths; to check the Dependency Rule, distinguish runtime calls from imports: Domain code imports no adapter or ORM modules, while adapters reference ports and Entities.

Suggested refactoring sequence:

1. **Inventory invariants** currently scattered across controllers, models, hooks, and stored procedures; confirm policy owners and impact of violations.
2. **Write tests covering existing behavior** for main flows, especially invalid states and concurrent requests.
3. **Create a pure Domain Entity**, moving rules into factories or business methods; define explicitly how legacy data is restored.
4. **Place repository ports in Application**, stating contracts including consistency guarantees where needed.
5. **Build mappers/adapters** translating ORM rows to Domain Entities and back.
6. **Move orchestration into Use Cases**, passing `Clock` or normalized technical inputs across boundaries.
7. **Centralize wiring in the composition root** while keeping HTTP/ORM lifecycles on the outside.
8. **Run unit and integration tests**, and re-verify import graphs, transactions, idempotency, and historical data.

You do not have to delete ORM models right away. ORM models remain useful structures inside adapters; what to avoid is treating them as Domain classes or exposing them to Use Cases.

## 10. Common Misconceptions

| Claim | Distinction to Make |
| --- | --- |
| "Entities must not have an `id` because IDs come from the database." | Entities can carry **business identity**; avoid depending on DB ID-generation mechanics or ORM metadata. |
| "Changing an ORM import to `import type` makes it independent." | A type reference still introduces source-code/compile-time coupling. |
| "DTOs are enough; no Entity is needed." | DTOs transport data; Entities protect identity, state, and invariants. Simple CRUD cases may not need complex Domain Entities. |
| "An ORM entity with business methods is a Domain Entity." | If the class imports annotations/drivers or depends on ORM hooks, it remains coupled to outer layers. |
| "Never pass a `Date` into an Entity." | Time can be passed as a business value; avoid letting Entities look up clocks, containers, or frameworks themselves. |
| "Using a repository port prevents every race condition." | Ports clarify contracts; adapters and databases must enforce transactions, locking, and concurrency control. |
| "Any callback inside an Entity is a violation." | Pure Domain callbacks or functions can be fine; the problem is coupling to framework/ORM lifecycles and APIs. |
| "Having zero framework dependencies means the Entity runs identically everywhere." | Source independence does not automatically resolve runtime differences, storage semantics, or deployment constraints. |

### When Should You Separate Domain Entities from Persistence Models?

Separation is especially valuable when the domain has **invariants, state transitions, multiple access channels, multiple storage mechanisms, or multiple data sources**. For tiny CRUD flows, a simpler model with thin mapping works well; avoid adding layers merely to populate folder names. Even with a minimalist setup, protect dependency direction: whenever business policy appears, it must be testable independently of frameworks.

## 11. Checklist for Reviewing an Entity

When reviewing a class called an Entity, check each item:

- [ ] The class has clear business identity or behavior, rather than mirroring a database table alone.
- [ ] State and transition rules live inside the Domain and are directly testable.
- [ ] Domain imports no HTTP `Request`/`Response`, ORM entities, database clients, SDKs, or framework containers.
- [ ] Entity never returns HTTP statuses, JSON responses, or transport-specific messages.
- [ ] Entity needs no `onInit`, `beforeSave`, `afterLoad`, or technical callbacks to uphold invariants.
- [ ] Timestamps, identifiers, and external facts are passed in as appropriate values/contracts.
- [ ] Factories and `restore` prevent constructing objects in self-contradictory states.
- [ ] Mapping among ORM records, HTTP DTOs, and Domain objects occurs inside adapters.
- [ ] Use Cases coordinate through ports; the composition root manages implementations and technical resources.
- [ ] Entity unit tests run without databases/frameworks, paired with integration tests for persistence/concurrency.

## 12. Practice Exercise

A team has an `Enrollment` class using ORM decorators, containing a `status` field, a `confirm(req, res)` method, and a `beforeUpdate` callback rejecting a second confirmation. The class also calls an HTTP library directly to fetch learner status from an external service.

**Tasks:**

1. List every dependency on HTTP, the ORM, framework lifecycles, and external services. Draw the source-code dependency graph before refactoring.
2. Identify which conditions are **Enrollment invariants** and which steps are **Use Case orchestration**.
3. Design a pure Domain Entity with `confirm` behavior and Domain errors; pass no `Request`, `Response`, `PrismaClient`, or SDKs into the Entity.
4. Propose a repository port, a student-status port, and `Clock` (if needed) in Application, along with corresponding adapters.
5. Describe how to handle an invalid persisted status during `restore`, two concurrent confirmation calls, and a profile API timeout.
6. Write in-memory Entity unit tests; specify which tests must run at the integration layer.

**Comparison Hint:** "Cannot confirm an already-confirmed enrollment" belongs in the Domain. HTTP 409 is how the HTTP adapter represents that error. ORM callbacks may assist persistence, yet must never be the sole guardian of business rules. The Use Case decides when to query the student service; adapters handle protocols, timeouts, and response mapping. The composition root wires them together without exposing frameworks to the Entity.

## 13. Summary

Keeping Entities independent is a design decision yielding long-term adaptability: **business rules are protected by the Domain model itself**, while HTTP, persistence, dependency injection, and framework lifecycles remain in outer layers. An Entity has a **business lifecycle** defined by policy, without being forced to live inside the technical lifecycle of a request, ORM session, or container.

Put this into practice by writing Entities with clear invariants, expressing data needs via repository ports, translating with adapters, managing resources in the composition root, and testing the Domain without frameworks. That is how applying the Dependency Rule keeps the system's most stable policies insulated from changes in UIs, databases, or runtime libraries.
