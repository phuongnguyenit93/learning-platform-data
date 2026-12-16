# Avoiding Service Locators, Global State, and Scattered Dependency Creation in the Core

## 1. Who Creates and Wires an Application's Dependencies?

In Clean Architecture, entities and use cases need capabilities such as reading courses, recording enrollments, getting the current time, or sending notifications. They should declare **the contracts they need** through constructors and ports. Concrete implementations such as SQL repositories, HTTP clients, loggers, clocks, or message publishers belong to outer rings.

So who creates those implementations and wires them into a runnable application? The answer is the **Composition Root**: the initialization point at the outermost edge of the application, which knows both use cases and adapters in order to build the object graph and inject dependencies into the right places.

If a use case calls `new SqlCourseRepository()` itself, the core already knows persistence details. If a use case calls `container.resolve("CourseRepository")`, it depends on a service locator. If everything reads `globalThis.services.courseRepository`, dependencies hide inside global state. All three approaches obscure dependency flow, complicate testing, and make swapping implementations hard.

The Composition Root centralizes assembly at startup/entry point so that:

- The core depends only on abstractions and business policies.
- Adapters depend on ports owned by the inside.
- An application can wire the same use case with SQL, in-memory adapters, or different services.
- Tests can pass fakes/mocks directly into constructors without booting the entire system.
- Lifecycles of connection pools, workers, request contexts, and resources can be managed cleanly.

### Learning Objectives

Upon completing this lesson, learners will be able to:

1. Explain the role of the Composition Root and its placement in Clean Architecture.
2. Distinguish **Dependency Injection** from **Service Locator** and understand why locators hide dependencies.
3. Identify global mutable state and scattered concrete dependency creation in the core.
4. Organize object graphs using constructor injection and outer-layer factories.
5. Choose appropriate lifecycles for singleton, request-scoped, and transient dependencies.
6. Initialize, validate configuration, handle startup errors, and release resources in a controlled way.
7. Test use cases in isolation and test composition graphs at integration boundaries.

## 2. The Composition Root in the Architecture

A **Composition Root** is a location (or group of modules with a clear entry point) responsible for instantiating implementations and wiring application dependencies. It typically lives in:

- `main.ts`, `server.ts`, or the bootstrap module of an HTTP application.
- The entry point of a CLI.
- The entry point of a background worker or message consumer.
- The bootstrap of a scheduled-job process.

It is permitted to know both concrete adapters and use cases because it sits in the **outermost ring**. Inner rings must never call back up to the composition root to ask for dependencies.

~~~mermaid
flowchart TB
  subgraph Outer["Outer layer / Composition Root"]
    Config["Load & validate config"]
    Pool["Database pool"]
    Sql["SQL repository adapters"]
    Clock["SystemClock"]
    Root["buildApplication()"]
    Config --> Root
    Pool --> Root
    Sql --> Root
    Clock --> Root
  end
  subgraph Inner["Application & Domain"]
    UC["RegisterEnrollment use case"]
    Ports["CourseReader / EnrollmentWriter / Clock ports"]
    Policy["Enrollment policy"]
    UC --> Ports
    UC --> Policy
  end
  Root --> UC
  Sql -. "implements" .-> Ports
  Clock -. "implements" .-> Ports
  Http["HTTP controller / route"] --> UC
~~~

The diagram shows **source-code dependency direction**: the composition root constructs and passes adapters into the use case; the use case knows only ports. At runtime, the controller calls the use case, the use case calls the interface, and the injected implementation fulfills that interface.

### 2.1. The Composition Root Is Not a New Business Layer

The Composition Root does not decide:

- Whether a learner is eligible to enroll.
- Whether a course is open or has remaining seats.
- How tuition, limits, or scores are calculated.
- Business retry rules or order statuses.

It decides **which implementations are used, which objects are created, which scopes apply, and how components are wired together**. Business policies remain in the domain/use cases.

## 3. How Do Dependency Injection and Service Locator Differ?

Both techniques can obtain an implementation of a dependency, yet they express relationships very differently.

### 3.1. Constructor Injection: Dependencies Are Explicit

~~~ts
interface CourseReader {
  findById(courseId: string): Promise<Course | null>;
}

class RegisterEnrollment {
  constructor(private readonly courses: CourseReader) {}

  async execute(command: RegisterCommand): Promise<Result> {
    const course = await this.courses.findById(command.courseId);
    // ...
  }
}
~~~

Looking at the constructor tells you immediately that the use case needs `CourseReader`. Compilers and tests can check this contract. The composition root creates the implementation and passes it in:

~~~ts
const courses = new SqlCourseReader(database);
const registerEnrollment = new RegisterEnrollment(courses);
~~~

### 3.2. Service Locator: Dependencies Are Hidden Behind a Lookup

~~~ts
class RegisterEnrollment {
  async execute(command: RegisterCommand): Promise<Result> {
    const courses = ServiceRegistry.resolve<CourseReader>("CourseReader");
    const course = await courses.findById(command.courseId);
    // ...
  }
}
~~~

The constructor gives no hint of what the use case needs. To discover dependencies, you must read the method body and know where the registry is configured. If a key is misspelled, an implementation is missing, or a scope is wrong, failures may surface only when that code branch runs.

A **Service Locator** is an object/registry that consumers call directly to look up implementations by key or type. A DI container may use an internal registry, yet whenever business code in a use case or domain queries the container directly, it is being used as a Service Locator.

### 3.3. Comparison Table

| Criterion | Constructor Injection | Service Locator |
| --- | --- | --- |
| Where are dependencies visible? | Constructor signature | Hidden inside method bodies / registry |
| When creating the object | Caller supplies dependencies | Consumer looks them up itself |
| Checking missing dependencies | Usually caught at wiring/initialization | Often caught only when resolved at runtime |
| Unit tests | Pass fakes directly | Must configure a registry or global container |
| Scope/lifecycle | Controlled by caller / composition root | Easily obscured by locator |
| Swapping implementations | Swap at the assembly point | May depend on keys, registrations, and runtime state |
| Readability | States required contracts explicitly | Must trace back to registry setup |

Not every registry is bad: a container can be helpful inside the **composition root** to manage large object graphs. Trouble begins when business code knows about the container and resolves dependencies itself.

## 4. Global State Turns Dependencies Implicit

Global state is data or services accessed from many places without being passed via constructor, parameters, or explicit context. Example:

~~~ts
// Pseudocode: avoid sharing a mutable module-level registry.
declare const database: CourseSqlClient;
export const appServices = {
  courseReader: new SqlCourseReader(database),
  clock: new SystemClock(),
};

class RegisterEnrollment {
  async execute(command: RegisterCommand) {
    const repository = appServices.courseReader;
    // ...
  }
}
~~~

Common problems:

- **Test interdependence:** one test mutating a global service can break other tests if not reset properly.
- **Hard to run in parallel:** two tests or two requests can overwrite shared state.
- **Hard to vary configuration:** applications with multiple tenants, databases, or test setups cannot cleanly pick dependencies per instance.
- **Unclear lifecycles:** impossible to tell who creates connections, who closes them, or when implementations swap.
- **Poor dependency visibility:** function signatures hide which services they actually use.

### 4.1. Not Every Shared Value Is Global Mutable State

An immutable constant like a default currency code or a readonly mapping table can be shared safely. A singleton connection pool managed by the composition root can also make sense. What to avoid is **consumers arbitrarily reaching into shared mutable state and swapping dependencies or mutating app state**.

For example, `process.env` can be read at bootstrap and parsed into an immutable `AppConfig`. Do not let every use case read environment variables itself; that couples them to the process runtime and makes configuration hard to verify.

## 5. Scattered Dependency Creation in the Core Breaks Dependency Direction

Another mistake needs neither a service locator nor globals:

~~~ts
// Avoid: core knows concrete implementations directly.
class RegisterEnrollment {
  async execute(command: RegisterCommand) {
    const db = new PrismaClient();
    const repository = new PrismaCourseRepository(db);
    const mailer = new SmtpMailer(process.env.SMTP_URL!);
    // ...
  }
}
~~~

Consequences:

- The use case imports ORM and SMTP adapters.
- Every call may open new connections/clients, leaking resources or inflating costs.
- Tests must boot a database or mock specific constructors.
- Persistence or mail providers cannot be swapped easily.
- Resource creation and release scatter, obscuring ownership.

**The core is allowed to instantiate objects belonging to its own domain** when constructing valid Value Objects or entities, such as `new Money(...)`. What must be avoided is the core instantiating **adapters/infrastructure** or picking concrete port implementations itself.

## 6. Walkthrough Example: Course Enrollment Application

We build an application containing:

- An HTTP controller receiving enrollment commands.
- A `RegisterEnrollment` use case coordinating rules.
- `CourseReader` reading courses.
- `EnrollmentWriter` saving enrollments.
- `Clock` supplying the current date.
- SQL adapters as outer infrastructure implementations.

Illustrative policies:

1. Enroll only in `published` courses.
2. Disallow enrollment if the course is closed.
3. Use the current date from the `Clock` port when the command omits a date.
4. A learner must not create duplicate enrollments in the same course.

The lesson's goal is not redesigning enrollment rules, but **wiring these components in the right places**.

### 6.1. Pure Domain Model and Policy

Illustrative file `src/core/domain/course.ts`:

~~~ts
export type Course = Readonly<{
  id: string;
  status: "draft" | "published" | "closed";
  title: string;
}>;

export type EnrollmentDecision =
  | { kind: "allowed" }
  | { kind: "rejected"; reason: "COURSE_NOT_OPEN" };

export function canEnroll(course: Course): EnrollmentDecision {
  if (course.status !== "published") {
    return { kind: "rejected", reason: "COURSE_NOT_OPEN" };
  }
  return { kind: "allowed" };
}
~~~

This is a pure business model—no imports of ORMs, frameworks, containers, or environment variables.

### 6.2. Application Ports and Use Case

Illustrative file `src/core/application/register-enrollment.ts`:

~~~ts
import type { Course } from "../domain/course";
import { canEnroll } from "../domain/course";

export interface CourseReader {
  findById(courseId: string): Promise<Course | null>;
}

export interface EnrollmentWriter {
  create(input: {
    courseId: string;
    learnerId: string;
    enrolledOn: string;
  }): Promise<"created" | "already_exists">;
}

export interface Clock {
  todayIso(): string;
}

export type RegisterCommand = Readonly<{
  courseId: string;
  learnerId: string;
  enrolledOn: string | null;
}>;

export type RegisterResult =
  | { kind: "registered" }
  | { kind: "course_not_found" }
  | { kind: "course_not_open" }
  | { kind: "already_registered" };

export class RegisterEnrollment {
  constructor(
    private readonly courses: CourseReader,
    private readonly enrollments: EnrollmentWriter,
    private readonly clock: Clock,
  ) {}

  async execute(command: RegisterCommand): Promise<RegisterResult> {
    const course = await this.courses.findById(command.courseId);
    if (!course) return { kind: "course_not_found" };

    const decision = canEnroll(course);
    if (decision.kind === "rejected") {
      return { kind: "course_not_open" };
    }

    const enrolledOn = command.enrolledOn ?? this.clock.todayIso();
    const result = await this.enrollments.create({
      courseId: course.id,
      learnerId: command.learnerId,
      enrolledOn,
    });
    return result === "created"
      ? { kind: "registered" }
      : { kind: "already_registered" };
  }
}
~~~

The use case declares three dependencies in its constructor. It knows nothing about `SqlCourseReader`, `PrismaClient`, `SystemClock`, or a DI container. If SQL is later swapped for an in-memory adapter, the use case signature stays unchanged.

Note: `EnrollmentWriter.create` must be protected by the adapter via a unique constraint or atomic operation to prevent concurrent duplicate inserts. The Composition Root does not enforce that invariant; it only wires an implementation honoring the contract.

## 7. Concrete Adapters Live in the Outer Ring

Illustrative adapter examples. The client types below are defined separately in infrastructure so core code never imports them.

### 7.1. SQL Repository Adapter

Illustrative file `src/adapters/sql-course-reader.ts`:

~~~ts
import type { CourseReader } from "../core/application/register-enrollment";
import type { Course } from "../core/domain/course";

type CourseRow = Readonly<{
  course_id: string;
  status_code: string;
  title: string;
}>;

export interface CourseSqlClient {
  findCourseRow(id: string): Promise<CourseRow | null>;
}

export class SqlCourseReader implements CourseReader {
  constructor(private readonly sql: CourseSqlClient) {}

  async findById(id: string): Promise<Course | null> {
    const row = await this.sql.findCourseRow(id);
    if (!row) return null;

    const statusMap: Record<string, Course["status"]> = {
      D: "draft",
      P: "published",
      C: "closed",
    };
    const status = statusMap[row.status_code];
    if (!status) throw new Error("UNKNOWN_COURSE_STATUS");

    return {
      id: row.course_id,
      status,
      title: row.title,
    };
  }
}
~~~

The adapter imports `CourseReader` and `Course` from the core and maps SQL rows into domain types. Source dependency points **inward from the adapter**. The core never imports the adapter.

### 7.2. Other Implementations

~~~ts
import type { Clock } from "../core/application/register-enrollment";

export class SystemClock implements Clock {
  todayIso(): string {
    return new Date().toISOString().slice(0, 10);
  }
}

export class FixedClock implements Clock {
  constructor(private readonly value: string) {}
  todayIso(): string {
    return this.value;
  }
}
~~~

`SystemClock` is the production implementation; `FixedClock` fits tests or workflows needing deterministic dates. Real systems must agree on a **business timezone** (UTC or the course's timezone) rather than assuming `toISOString()` always matches the desired local date.

## 8. The Composition Root Builds the Object Graph

Assume infrastructure provides:

- `DatabasePool`: manages connections and exposes `close()`.
- `SqlCourseReader`: course-reading adapter.
- `SqlEnrollmentWriter`: enrollment-writing adapter.
- `SystemClock`: production clock.
- `RegisterEnrollment`: use case.
- `EnrollmentHttpController`: HTTP adapter.

The composition root can be an explicit factory:

Illustrative file `src/bootstrap/build-application.ts`:

~~~ts
import { RegisterEnrollment } from "../core/application/register-enrollment";
import { SqlCourseReader } from "../adapters/sql-course-reader";
import { SqlEnrollmentWriter } from "../adapters/sql-enrollment-writer";
import { SystemClock } from "../adapters/system-clock";
import { EnrollmentHttpController } from "../adapters/http/enrollment-controller";
import type { AppConfig } from "./config";
import { DatabasePool } from "../infrastructure/database-pool";

export type Application = Readonly<{
  enrollmentController: EnrollmentHttpController;
  close(): Promise<void>;
}>;

export async function buildApplication(
  config: AppConfig,
): Promise<Application> {
  const database = await DatabasePool.connect(config.databaseUrl);

  try {
    const courseReader = new SqlCourseReader(database);
    const enrollmentWriter = new SqlEnrollmentWriter(database);
    const clock = new SystemClock();

    const registerEnrollment = new RegisterEnrollment(
      courseReader,
      enrollmentWriter,
      clock,
    );
    const enrollmentController = new EnrollmentHttpController(
      registerEnrollment,
    );

    return {
      enrollmentController,
      close: () => database.close(),
    };
  } catch (error) {
    await database.close();
    throw error;
  }
}
~~~

This is illustrative code assuming `DatabasePool.connect` and the adapters satisfy matching contracts. The key point is that **all concrete implementations are instantiated in the outer layer**, then passed into the use case via its constructor.

### 8.1. Application Startup Entry Point

Illustrative file `src/main.ts`:

~~~ts
import { loadConfig } from "./bootstrap/config";
import { buildApplication } from "./bootstrap/build-application";
import { startHttpServer } from "./adapters/http/server";

async function main(): Promise<void> {
  const config = loadConfig(process.env);
  const app = await buildApplication(config);
  let server: Awaited<ReturnType<typeof startHttpServer>>;
  try {
    server = await startHttpServer({
      port: config.port,
      enrollmentController: app.enrollmentController,
    });
  } catch (error) {
    // If HTTP server fails to start, do not leave the pool open.
    await app.close();
    throw error;
  }

  let shuttingDown = false;
  const shutdown = async () => {
    if (shuttingDown) return;
    shuttingDown = true;
    try {
      await server.close();
    } finally {
      await app.close();
    }
  };

  process.once("SIGTERM", () => void shutdown());
  process.once("SIGINT", () => void shutdown());
}

main().catch(error => {
  // Minimal bootstrap logger; never log secrets or credentials.
  console.error("APPLICATION_START_FAILED", error);
  process.exitCode = 1;
});
~~~

`main.ts` is the HTTP process entry point and also acts as a composition root. It reads configuration, builds the application, starts the server, and closes resources on shutdown. Larger apps can split `buildApplication` into smaller wiring modules for readability, while retaining one place ultimately responsible for the full graph.

### 8.2. Configuration Parsed Once at Bootstrap

Illustrative file `src/bootstrap/config.ts`:

~~~ts
export type AppConfig = Readonly<{
  port: number;
  databaseUrl: string;
}>;

export function loadConfig(
  env: Record<string, string | undefined>,
): AppConfig {
  const rawPort = env.PORT ?? "3000";
  const port = Number(rawPort);
  const databaseUrl = env.DATABASE_URL?.trim();

  if (!Number.isInteger(port) || port < 1 || port > 65535) {
    throw new Error("INVALID_PORT_CONFIGURATION");
  }
  if (!databaseUrl) {
    throw new Error("DATABASE_URL_REQUIRED");
  }

  return Object.freeze({ port, databaseUrl });
}
~~~

After this step, components receive `AppConfig` or needed config values via constructor. They never read `process.env` themselves. Secrets should come from an appropriate secret manager/runtime environment and must never be written to logs.

## 9. Object Graph: Instantiating the Right Dependencies and Controlling Lifecycles

The object graph depicts the application's runtime instances and dependency edges. Example:

~~~mermaid
flowchart TD
  Main["main.ts"]
  Main --> Config["AppConfig"]
  Main --> Builder["buildApplication()"]
  Builder --> DB["DatabasePool"]
  Builder --> CourseRepo["SqlCourseReader"]
  Builder --> EnrollRepo["SqlEnrollmentWriter"]
  Builder --> Clock["SystemClock"]
  CourseRepo --> DB
  EnrollRepo --> DB
  Builder --> UseCase["RegisterEnrollment"]
  UseCase --> CourseRepo
  UseCase --> EnrollRepo
  UseCase --> Clock
  Builder --> Controller["EnrollmentHttpController"]
  Controller --> UseCase
~~~

The graph is constructed once per process lifecycle (except for dependencies with shorter scopes). Inspecting the diagram answers:

- Who creates the database pool?
- Which repository uses which pool?
- Which clock does the use case receive?
- Which controller invokes which use case?
- At shutdown, who closes the pool?

### 9.1. Singleton, Request-Scoped, and Transient

| Scope | Lifecycle | Common examples | Risks to avoid |
| --- | --- | --- | --- |
| **Singleton / application-scoped** | One instance per process or app container | Database pool, HTTP client, immutable config, stateless service | Mutable request data, current user/tenant shared across requests |
| **Request-scoped** | One instance per request/message | Request context, correlation ID, transaction-scoped repository | Excess object creation; retaining context after request finishes |
| **Transient** | Created fresh per resolve or per consumer | Lightweight mappers, builders, stateless objects | Repeatedly opening heavy connections/clients |

There is no rule forcing every repository to be singleton or every use case to be transient. Choose based on state and resources:

- Connection pools normally live for the process; stateless repositories can share a pool.
- Transaction contexts must be tied to a specific transaction, never a mutable singleton.
- A stateless `SystemClock` can be shared.
- A presenter holding the current response needs per-request scope or must hold no state.

**Singleton does not mean thread-safe or safe for every request.** A shared service with a `currentLearnerId` field can mix up data between users.

### 9.2. Resource Management and Shutdown

The composition root is usually where closing ownership resides:

- Database pool: closed on process shutdown.
- HTTP server: stop accepting new requests and wait for in-flight requests within a grace period.
- Message consumer: stop accepting messages, finish/ACK per policy, then close connections.
- Background worker: stop polling, finish active work, or leave messages available for retry.

If initializing one adapter fails partway through, the composition root must close previously opened resources. That is why the factory can be `async` and must clean up when graph construction fails.

## 10. Multiple Entry Points Can Share the Core

A system often includes an HTTP server, a CLI, and a worker. Each process can have its **own composition root**, wiring the same use cases/ports with matching adapters.

~~~mermaid
flowchart TB
  Core["Application + Domain"]
  HttpRoot["HTTP composition root"]
  CliRoot["CLI composition root"]
  WorkerRoot["Worker composition root"]
  HttpRoot --> Core
  CliRoot --> Core
  WorkerRoot --> Core
  HttpRoot --> HttpAdapters["HTTP controller + SQL adapters"]
  CliRoot --> CliAdapters["CLI parser + SQL adapters"]
  WorkerRoot --> WorkerAdapters["Message consumer + SQL adapters"]
~~~

Examples:

- The HTTP controller reads `learnerId` from an authenticated principal.
- The CLI adapter obtains the actor from the command-line login session/permissions.
- The message consumer extracts the actor or service identity from a verified message.

All three build the same `RegisterCommand` and invoke the same use case. **Never duplicate business rules into each composition root**; differences lie only in translating inputs/outputs and choosing implementations.

## 11. Using a DI Container When Graphs Grow, While Keeping It Outside

A large application can have hundreds of services. Writing manual `new` calls in a single file can get long. A DI container helps register and manage object graphs:

~~~ts
// Pseudocode at bootstrap; API names depend on the DI library.
container.register("CourseReader", {
  useFactory: () => new SqlCourseReader(database),
});
container.register("EnrollmentWriter", {
  useFactory: () => new SqlEnrollmentWriter(database),
});
container.register("Clock", { useClass: SystemClock });
container.register("RegisterEnrollment", {
  useFactory: c => new RegisterEnrollment(
    c.resolve("CourseReader"),
    c.resolve("EnrollmentWriter"),
    c.resolve("Clock"),
  ),
});

// Resolve at the composition root, never inside the use case.
const useCase = container.resolve<RegisterEnrollment>("RegisterEnrollment");
~~~

The snippet above is illustrative; APIs and token declarations vary across libraries. Architectural rules:

1. Only the outer layer imports the container.
2. Use cases never accept the container in their constructors.
3. Never call `container.resolve` inside business methods.
4. Never register domain entities as global services when they represent per-operation objects.
5. Enable startup graph validation to catch missing bindings or dependency cycles early.

### 11.1. TypeScript Interfaces Do Not Exist at Runtime

TypeScript interfaces are erased during compilation. Hence a DI container relying on runtime tokens cannot always use `CourseReader` directly as a JavaScript token. You can use symbol/string tokens in the **composition module**, or pure factories with constructor injection. Technical tokens must never leak into the core.

~~~ts
// Tokens exist only in the outer layer.
export const TOKENS = {
  CourseReader: Symbol("CourseReader"),
  EnrollmentWriter: Symbol("EnrollmentWriter"),
  Clock: Symbol("Clock"),
} as const;
~~~

Never turn a token registry into a global service locator for business code. If a constructor needs `CourseReader`, pass its implementation directly.

## 12. Testing: The Core Needs No Knowledge of the Production Composition Root

### 12.1. Testing the Use Case with Fake Dependencies

Illustrative file `test/register-enrollment.test.ts` using Vitest:

~~~ts
import { describe, expect, it, vi } from "vitest";
import {
  RegisterEnrollment,
  type CourseReader,
  type EnrollmentWriter,
  type Clock,
} from "../src/core/application/register-enrollment";

const publishedCourse = {
  id: "CLEAN-101",
  status: "published" as const,
  title: "Clean Architecture",
};

describe("RegisterEnrollment", () => {
  it("registers through injected dependencies", async () => {
    const courses: CourseReader = {
      async findById(id) {
        return id === publishedCourse.id ? publishedCourse : null;
      },
    };
    const create = vi.fn(async () => "created" as const);
    const enrollments: EnrollmentWriter = { create };
    const clock: Clock = {
      todayIso: () => "2026-12-10",
    };

    const useCase = new RegisterEnrollment(courses, enrollments, clock);
    const result = await useCase.execute({
      courseId: "CLEAN-101",
      learnerId: "learner-7",
      enrolledOn: null,
    });

    expect(result).toEqual({ kind: "registered" });
    expect(create).toHaveBeenCalledWith({
      courseId: "CLEAN-101",
      learnerId: "learner-7",
      enrolledOn: "2026-12-10",
    });
  });

  it("does not enroll in an unpublished course", async () => {
    const create = vi.fn(async () => "created" as const);
    const useCase = new RegisterEnrollment(
      {
        async findById() {
          return {
            id: "CLEAN-101",
            status: "draft",
            title: "Draft course",
          };
        },
      },
      { create },
      { todayIso: () => "2026-12-10" },
    );

    const result = await useCase.execute({
      courseId: "CLEAN-101",
      learnerId: "learner-7",
      enrolledOn: null,
    });

    expect(result).toEqual({ kind: "course_not_open" });
    expect(create).not.toHaveBeenCalled();
  });
});
~~~

Tests pass fakes directly into the constructor—no global registry, container, or SQL needed. This is the primary payoff of explicit dependencies.

### 12.2. Testing the Composition Root at the Integration Level

The composition root still deserves appropriate tests:

- With test config and a test database, `buildApplication` constructs the graph.
- Controllers are wired to the right use cases.
- Repository adapters share the intended database pool/transaction context.
- Startup fails when required config is missing.
- If a second adapter fails to initialize, previously created adapters/resources are closed.
- Shutdown closes the server, pool, and workers in a safe order.

Do not mock every `new` call individually. Instead, test **meaningful wiring behavior**, such as a request traveling through the controller to the test database and returning the right result.

### 12.3. Tests Should Not Depend on Global State

~~~ts
// Avoid: tests having to reset a global registry.
beforeEach(() => {
  GlobalServices.reset();
  GlobalServices.register("Clock", new FixedClock("2026-12-10"));
});
~~~

When each test constructs the use case with its own fakes, tests can run in parallel without fighting over registry state. When testing the composition root itself, build a fresh graph via its factory using test config and test adapters.

## 13. Architectural Smells Requiring Refactoring

| Symptom | Problem | Fix |
| --- | --- | --- |
| Use case calls `container.resolve(...)` | Service Locator, hidden dependencies | Constructor injection; resolve at root |
| Entity/use case imports `PrismaClient` or `HttpClient` | Core depends on infrastructure | Define port in core; adapter implements it |
| Modules read `globalThis.services` | Global mutable dependency registry | Factory/constructor injection and explicit scopes |
| Every method calls `new Repository()` | Scattered dependency creation, hard lifecycle management | Instantiate once at composition root or outer-layer factory |
| Connection pool created inside controller | Resource lifetime accidentally tied to request | Process-scoped pool owned by root |
| Singleton holds `currentUser` or `currentResponse` | Request data can leak across users | Request-scoped object or pass context via parameters |
| Composition root contains business rules | Wiring and policy mixed | Move decisions back to use case/domain |
| Dependency cycle between services | Graph hard to initialize, circular coupling | Split ports, split use cases, or deliberate events/mediator |
| Tests must mock global modules before import | Core depends on module load-time state | Inject dependencies via constructor/factory |
| Multiple places read `process.env` | Scattered config, late failures | Parse and validate once at bootstrap |

## 14. Process for Designing a Composition Root

When adding a new application or entry point:

1. **List the exposed use cases** across HTTP, CLI, or workers.
2. **Read each use case's constructor** to identify required ports.
3. **Select concrete adapters** fitting the environment: SQL, in-memory, remote client, clock, logger.
4. **Assign lifecycles**: process singleton, request-scoped, or transient; who owns and closes resources?
5. **Parse/validate config at startup** into an immutable config object.
6. **Build the object graph in dependency order**, passing adapters into constructors/factories.
7. **Build inbound adapters** and wire routes/handlers to the right input ports.
8. **Verify the graph**: no missing bindings, no cycles, no concrete infrastructure imports in the core.
9. **Register shutdown/cleanup** for pools, servers, consumers, and workers.
10. **Test wiring** via integration tests and test use cases independently with fakes.

### Review Checklist

- Is there a clear entry point responsible for assembling the graph?
- Do use cases declare dependencies via explicit constructors or parameters?
- Does the core avoid service locators, globals, or instantiating concrete adapters itself?
- Is the composition root free of business logic?
- Are implementations injected into matching ports?
- Is config parsed once, with configuration errors surfacing at startup?
- Are scopes appropriate for connection pools, request contexts, and mutable services?
- Is cleanup handled on both startup failure and shutdown?
- Can HTTP, CLI, and workers share the same use case without copying policy?
- Can use-case tests run with fakes without resetting global state?

## 15. Applied Questions

1. A use case calls `container.resolve("PaymentGateway")` inside `execute()`. Why is this a Service Locator, and how do you convert it to constructor injection?
2. An application has a singleton database pool. Is that automatically wrong because it is a singleton? What conditions make it safe?
3. A repository has a mutable `currentTenantId` field and is shared across all requests. What is the risk, and where should tenant context be passed?
4. Why should `process.env.DATABASE_URL` be read and validated at bootstrap rather than inside repositories and use cases?
5. An application has both an HTTP API and a background worker. Do we need two separate versions of the use case? Which components can differ?
6. If the composition root initializes the database pool successfully, then fails to initialize the message consumer, which resources must be released?
7. When using a DI container, can a TypeScript interface serve directly as a runtime token? Why or why not?

**Hints:** (1) dependencies are hidden and the consumer performs lookups itself; pass the port via constructor; (2) pools usually suit process scope if the client manages concurrency and lifecycle; (3) tenant data can leak across requests; pass via command/context and keep repositories stateless; (4) fail fast and keep the core decoupled from the process environment; (5) share the use case while varying inbound adapters and composition roots; (6) close every resource already opened; (7) interfaces are erased at compile time, so use outer-layer tokens or explicit factories.

## 16. Conclusion

**The Composition Root centralizes creating and wiring dependencies**, usually at the entry point of an HTTP server, CLI, or worker. It is permitted to know concrete adapters, configuration, and lifecycles; entities and use cases know only ports and receive implementations through constructors. This organization preserves the Dependency Rule, makes swapping databases/frameworks straightforward, and lets the core be tested with fakes.

Service Locators, global mutable state, and scattered adapter instantiation inside the core hide dependencies, complicate lifecycle management, and couple tests together. A DI container can still help when graphs grow large, provided it stays strictly in the outer layer. Define each object's scope, validate configuration at startup, release resources on shutdown, and test wiring at integration boundaries—giving the application a transparent graph while keeping business policies independent of how the system starts.
