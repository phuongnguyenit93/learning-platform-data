# Distinguishing Inbound Adapters from Outbound Adapters by Interaction Direction

## 1. The Problem: Both Are Adapters, Yet They Stand on Opposite Sides of the Use Case

Suppose learners enroll in courses through an API. The system receives an HTTP request, checks enrollment eligibility, reads remaining seats from PostgreSQL, records an enrollment, and returns a result. Afterward, another process may handle an enrollment event to send a notification.

The components connecting the application to HTTP, PostgreSQL, and the message broker are often all called **adapters**. Yet they do not play the same role:

- **Inbound adapter** (*driving/primary adapter*): receives an external signal and **initiates an interaction with a use case** through an input boundary.
- **Outbound adapter** (*driven/secondary adapter*): **fulfills a need of a use case** through an output port by talking to a database, external system, or other infrastructure mechanism.

This lesson belongs to the **Interface Adapter** chapter in the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE** module. The goal of the module is to apply Clean Architecture to separate business policy from user interfaces, databases, and frameworks according to the **Dependency Rule**; thereby designing entities, use cases, boundaries, adapters, composition roots, and dependency tests to refactor systems so they are easier to change.

After this lesson, learners will be able to:

1. Classify inbound vs. outbound based on **who initiates the interaction and who provides the capability**, rather than technology names.
2. Distinguish **data direction**, **runtime call direction**, and **source code dependency direction**.
3. Design input ports, output ports, and neutral DTOs for use cases.
4. Write HTTP controllers, message consumers, and PostgreSQL adapters without letting HTTP/SQL leak into business policy.
5. Wire adapters together at the composition root.
6. Test adapters, transactions, authorization, and the Dependency Rule with tests at the right level.
7. Recognize easily confused cases: HTTP responses, webhooks, scheduled jobs, event producers, presenters, SDK clients, and queue consumers.

> **The most important classification question:** Does this component **call into the application to request execution of a use case**, or is it **called by the application to perform a capability that the use case needs**?

## 2. The Big Picture: Primary/Secondary and Inside/Outside

In a Ports and Adapters organization, business policy sits at the center. Web frameworks, command-line interfaces, database drivers, mail providers, and message brokers are external details.

```mermaid
flowchart LR
    User["Learner"]
    Scheduler["Scheduler"]
    Http["HTTP Controller\nInbound adapter"]
    Job["Job Handler\nInbound adapter"]
    Input["Application Input Port"]
    UC["RegisterForCourse\nUse case"]
    Domain["Domain Policy / Entity"]
    RepoPort["RegistrationTransaction\nOutput port"]
    Pg["PostgreSQL Adapter\nOutbound adapter"]
    Db[("PostgreSQL")]

    User -->|"HTTP request"| Http
    Scheduler -->|"trigger"| Job
    Http -->|"execute(command)"| Input
    Job -->|"execute(command)"| Input
    Input --> UC
    UC --> Domain
    UC -->|"calls port"| RepoPort
    RepoPort -.->|"injected implementation"| Pg
    Pg -->|"SQL"| Db
```

**This diagram illustrates runtime interaction flow**, not an `import` graph. An inbound adapter brings an action from outside into the use case; an outbound adapter provides an external operation the use case needs to achieve its goal. A port is a **contract**, not a separate process or service by default.

In **source code**, the controller may import the application's input port, and the PostgreSQL adapter imports the output port to implement it. However, **the application does not import the controller or the PostgreSQL adapter**. This dependency inversion is the heart of the Dependency Rule.

### 2.1. Systematic Comparison Table

| Criterion | Inbound adapter | Outbound adapter |
| --- | --- | --- |
| Common names | **Driving**, **Primary** | **Driven**, **Secondary** |
| Who starts the interaction? | External actor, event, scheduler, caller | Use case/application needing a capability |
| Role | Translates external stimulus into a use case call | Implements an output port to support a use case |
| Related port | **Input boundary/input port** | **Output port** defined by the inside |
| Specific inputs | HTTP request, CLI args, message envelope, webhook payload | SQL row, SDK request/response, email API, file object |
| Output to inside | Neutral command/query DTO | Facts or outcomes defined by output port |
| Examples | REST controller, CLI command, queue consumer, cron handler | SQL repository, REST client, file storage gateway, event publisher |
| Risks if written poorly | Passing `Request` into use case, skipping authentication | Returning `AxiosResponse`/ORM models to use case, leaking SDK |
| Key tests | Parsing, authentication, mapping, calling the right use case | Port contract, mapping, DB/SDK errors, transactions |
| Technology swap | Replace Express with Fastify | Replace PostgreSQL driver or email provider |

**The same technology can play both roles.** An HTTP controller receiving requests is inbound; an HTTP client calling a vendor API is outbound. A message consumer pulling events from a queue to trigger a use case is inbound; an event publisher sending events to a broker via an output port is outbound.

### 2.2. Do Not Equate "Primary" with "More Important"

"Primary" refers solely to **interaction position**: the outside drives the use case. "Secondary" refers to a capability used by the use case. It does **not** mean the database is less important or needs less correctness protection.

A transaction adapter can determine whether concurrency constraints are upheld; a bug there can be far worse than a JSON formatting bug. The names only help structure dependencies and divide responsibilities.

## 3. Three Different Directions: The Most Common Source of Confusion

In Clean Architecture, three kinds of "direction" must be kept distinct:

1. **Interaction direction:** who proactively initiates the use case, and which capabilities the use case needs to invoke.
2. **Data flow direction:** where requests, commands, domain facts, results, and responses travel.
3. **Source dependency direction:** which package/module **imports** types or implementations from which package/module.

### 3.1. Runtime Calls Can Go from Inside to Outside

A use case calls:

```ts
const enrollment = await repository.save(command);
```

At runtime, `repository` is an injected adapter object whose code may execute SQL. Yet the use case only imports the `EnrollmentRepository` interface located in the application layer; it **does not need to know** the `SqlEnrollmentRepository` class.

```mermaid
flowchart TB
    subgraph Source["Source code dependencies (import arrows)"]
        Http["HTTP adapter"] --> Application["Application: use case + ports"]
        Sql["SQL adapter"] --> Application
        Application --> Domain["Domain"]
        Sql --> Domain
        Bootstrap["Composition root"] --> Http
        Bootstrap --> Sql
        Bootstrap --> Application
    end
```

What is **absent** is the edge `Application → Sql`. That is what the Dependency Rule governs.

### 3.2. Inverting Dependencies Does Not Invert Runtime Calls

Suppose at runtime:

```text
HTTP Controller → RegisterForCourse → EnrollmentRepository port
                                      → SqlEnrollmentRepository → DB
```

In source code:

```text
HTTP Controller imports Application Input Port
RegisterForCourse imports Application Output Port + Domain
SqlEnrollmentRepository imports Application Output Port
Composition Root imports concrete implementations to wire them
```

The use case **controls the demand** for persistence capability while having **no source code dependency** on the implementation of that capability. This is the spirit of the **Dependency Inversion Principle**.

### 3.3. Response Flow Does Not Turn Inbound into Outbound

An HTTP controller receives `POST /enrollments` and invokes a use case; afterward, it returns a JSON response to the client. **It remains an inbound adapter** for that interaction. The fact that data flows **outward** via the response does not make the controller an outbound adapter.

Conversely, an outbound HTTP client receives a vendor's JSON response and brings it into the application; the fact that it **brings data inward** does not make it an inbound adapter. Classify by **role in the interaction** and **the port being served**, not by whether a payload is moving inward or outward.

## 4. Input Ports and Output Ports: Who Owns the Contract?

### 4.1. Input Port Describes the Use Case Callers Can Request

An input port (input boundary) is the contract published by the application side: "To perform course registration, call `execute()` with this command and receive these outcomes."

```ts
// application/inputs/RegisterForCourseInput.ts
export type RegisterForCourseCommand = Readonly<{
  learnerId: string;
  courseId: string;
}>;

export type RegisterForCourseResult =
  | Readonly<{ kind: "created"; enrollmentId: string }>
  | Readonly<{ kind: "already_registered"; enrollmentId: string }>
  | Readonly<{ kind: "course_not_found" }>
  | Readonly<{ kind: "course_unavailable" }>
  | Readonly<{ kind: "course_full" }>;

export interface RegisterForCourseInput {
  execute(input: RegisterForCourseCommand):
    Promise<RegisterForCourseResult>;
}
```

The input command uses **business language** and contains no `Express.Request`, `Response`, SQL models, tokens, cookies, or framework state. `learnerId` must come from an **authenticated principal**, not from an arbitrary field in a JSON body.

A use case class implements this interface; **multiple inbound adapters can call the same input port** without duplicating business rules.

### 4.2. Output Port Describes Capabilities Required by the Use Case

Output ports are designed from the **needs of the inside**:

```ts
// application/ports/RegistrationTransaction.ts
import type { RegistrationSnapshot } from "../../domain/RegistrationPolicy";

export interface RegistrationSession {
  readSnapshot(
    learnerId: string,
    courseId: string
  ): Promise<RegistrationSnapshot | null>;

  insertActive(input: Readonly<{
    enrollmentId: string;
    learnerId: string;
    courseId: string;
    registeredAtEpochMs: number;
  }>): Promise<void>;
}

export interface RegistrationTransaction {
  // Snapshot and write must be protected within the same consistency scope.
  withLockedCourse<T>(
    courseId: string,
    run: (session: RegistrationSession) => Promise<T>
  ): Promise<T>;
}

export interface Clock {
  nowEpochMs(): number;
}

export interface EnrollmentIdSource {
  generate(): string;
}
```

Here, `RegistrationTransaction` contains no `pg.Pool` or `Prisma.TransactionClient`. Different adapters can implement the same contract as long as they uphold the required **transaction/locking semantics**.

**Not every port is a database interface.** `Clock` and `EnrollmentIdSource` are also output ports/capabilities when a use case wants to avoid calling infrastructure globals or non-deterministic sources during testing.

### 4.3. Whose Port Is Defined Where?

Typically:

- **Input ports** are owned by the application/use-case layer because they express capabilities the application provides.
- **Output ports** are owned by the application (or domain when the domain truly needs an abstraction) because they express what the policy needs.
- **Inbound adapters** import input ports and call them.
- **Outbound adapters** import output ports and implement them.
- **The composition root** knows both ports and concrete implementations in order to wire them.

If an SDK library defines an interface and the use case imports that SDK interface directly, the application **does not truly own the port**. Switching SDKs could force the use case to change. Ports should be contracts controlled by the inside.

## 5. Choosing a Running Use Case: Course Registration

We build a **course registration** feature with explicit illustrative rules:

- Learners must be authenticated and may only register under their own identity.
- The course must exist, be published, be open for registration, and not yet have started.
- The number of `ACTIVE` enrollments must not exceed `capacity`.
- If the learner already has an `ACTIVE` enrollment in the course, a repeated request returns `already_registered` without consuming another seat.
- A new registration is assigned an `enrollmentId` and registration timestamp.
- Two concurrent requests competing for the last seat must not both succeed.
- If storage/transaction fails, success must not be reported.

In this example, Course and Enrollment tables live in the **same transactional system**, enabling consistency via a database transaction. If Course belonged to another service, a dedicated distributed design would be required rather than assuming a PostgreSQL transaction can lock an external API's data.

### 5.1. Multiple Callers, One Policy

```mermaid
flowchart LR
    Browser["Browser / Mobile"]
    AdminCli["Operations CLI"]
    InboundHttp["HTTP inbound"]
    InboundCli["CLI inbound"]
    Command["RegisterForCourse Input"]
    UC["Use Case"]
    Domain["RegistrationPolicy"]
    OutPort["RegistrationTransaction Port"]
    PgAdapter["PostgreSQL outbound"]
    DB[("Database")]

    Browser --> InboundHttp
    AdminCli --> InboundCli
    InboundHttp --> Command
    InboundCli --> Command
    Command --> UC
    UC --> Domain
    UC --> OutPort
    OutPort -.-> PgAdapter
    PgAdapter --> DB
```

This is a **runtime role diagram**. The fact that a CLI calls the same use case does not mean the CLI can bypass authentication/authorization: each inbound adapter must establish an appropriate **trusted actor context**, and the use case must enforce application-level authorization checks.

## 6. Domain Policy: Unaware of Who Calls or Where Data Is Stored

A pure domain rule forms the common core shared across all inbound adapters.

```ts
// domain/RegistrationPolicy.ts
export type RegistrationSnapshot = Readonly<{
  existingActiveEnrollmentId: string | null;
  published: boolean;
  registrationOpen: boolean;
  startsAtEpochMs: number;
  capacity: number;
  activeCount: number;
}>;

export type RegistrationDecision =
  | Readonly<{ kind: "already_registered"; enrollmentId: string }>
  | Readonly<{ kind: "course_unavailable" }>
  | Readonly<{ kind: "course_full" }>
  | Readonly<{ kind: "allowed" }>;

export class RegistrationPolicy {
  evaluate(
    facts: RegistrationSnapshot,
    nowEpochMs: number
  ): RegistrationDecision {
    if (!Number.isSafeInteger(facts.startsAtEpochMs) ||
        !Number.isSafeInteger(facts.capacity) ||
        !Number.isSafeInteger(facts.activeCount) ||
        facts.capacity < 0 ||
        facts.activeCount < 0 ||
        facts.activeCount > facts.capacity) {
      throw new Error("INVALID_REGISTRATION_SNAPSHOT");
    }

    if (facts.existingActiveEnrollmentId !== null) {
      return {
        kind: "already_registered",
        enrollmentId: facts.existingActiveEnrollmentId
      };
    }

    if (!Number.isSafeInteger(nowEpochMs)) {
      throw new Error("INVALID_CLOCK_VALUE");
    }

    if (!facts.published ||
        !facts.registrationOpen ||
        nowEpochMs >= facts.startsAtEpochMs) {
      return { kind: "course_unavailable" };
    }

    if (facts.activeCount >= facts.capacity) {
      return { kind: "course_full" };
    }

    return { kind: "allowed" };
  }
}
```

**Policy in this example:** if an enrollment is already ACTIVE, return `already_registered` even if the course later closed; prior to that, basic snapshot validity is still checked. If business rules differ, they should be explicitly agreed upon; adapters should not decide error precedence on their own.

Domain policy **does not itself**:

- Parse HTTP bodies or return HTTP status codes.
- Call PostgreSQL, Redis, or vendor APIs.
- Open transactions, hold locks, or retry queries.
- Generate IDs/timestamps from infrastructure libraries.
- Send emails or publish events.

It merely expresses a business decision based on neutral facts. **Pure domain policy does not replace real transaction mechanisms**, because `activeCount` can change between read and write unless the adapter protects the boundary.

## 7. Application Use Case: Coordinating Input and Output Ports

```ts
// application/usecases/RegisterForCourse.ts
import { RegistrationPolicy } from "../../domain/RegistrationPolicy";
import type { RegisterForCourseCommand, RegisterForCourseInput,
  RegisterForCourseResult } from "../inputs/RegisterForCourseInput";
import type { RegistrationTransaction, Clock,
  EnrollmentIdSource } from "../ports/RegistrationTransaction";

export class RegisterForCourse implements RegisterForCourseInput {
  constructor(
    private readonly transactions: RegistrationTransaction,
    private readonly policy: RegistrationPolicy,
    private readonly clock: Clock,
    private readonly ids: EnrollmentIdSource
  ) {}

  async execute(
    input: RegisterForCourseCommand
  ): Promise<RegisterForCourseResult> {
    if (typeof input.learnerId !== "string" ||
        !input.learnerId.trim() ||
        typeof input.courseId !== "string" ||
        !input.courseId.trim()) {
      throw new Error("INVALID_REGISTER_COMMAND");
    }

    return this.transactions.withLockedCourse(
      input.courseId,
      async (session): Promise<RegisterForCourseResult> => {
        const snapshot = await session.readSnapshot(
          input.learnerId, input.courseId
        );

        if (snapshot === null) {
          return { kind: "course_not_found" };
        }

        const nowEpochMs = this.clock.nowEpochMs();
        const decision = this.policy.evaluate(snapshot, nowEpochMs);

        switch (decision.kind) {
          case "already_registered":
            return decision;
          case "course_unavailable":
            return decision;
          case "course_full":
            return decision;
          case "allowed": {
            const enrollmentId = this.ids.generate();
            await session.insertActive({
              enrollmentId,
              learnerId: input.learnerId,
              courseId: input.courseId,
              registeredAtEpochMs: nowEpochMs
            });
            return { kind: "created", enrollmentId };
          }
        }
      }
    );
  }
}
```

This code contains four notable decisions:

1. **The inbound adapter calls `execute()`**, yet the use case does not know whether the caller is HTTP or CLI.
2. The use case **calls the output port** to obtain the snapshot and insert the enrollment, yet does not know whether the implementation is PostgreSQL or another adapter.
3. Decision logic resides in **RegistrationPolicy**, independent of frameworks.
4. `withLockedCourse()` must hold a consistent lock/snapshot **until commit succeeds**; if commit fails, the Promise must reject rather than returning `created`.

`nowEpochMs` is read **once inside the transaction callback** and used for both condition evaluation and enrollment timestamping. This avoids two places in the same command observing different clock readings.

**Design note:** the timestamp used in policy must still be sufficiently close to commit time per business requirements; when contention occurs right on a boundary timestamp, specify whether the check applies at receipt time, lock acquisition time, or commit time. For this example, locking it **after entering the transaction and acquiring the lock** suffices for illustration.

## 8. First Inbound Adapter: HTTP Controller

The HTTP controller receives the request, authenticates/parses input, builds the command, calls the input port, and maps the result to a response. It **does not decide** quotas, registration eligibility, or database type.

### 8.1. Specific Responsibilities

- Read route/body/query per the public contract.
- Extract principal from token-authenticated middleware.
- Validate input shape and limits: types, lengths, formats.
- Map HTTP field names to the application command.
- Call `RegisterForCourseInput.execute()`.
- Present the outcome as status/JSON per the API contract.
- Handle technical errors safely without exposing stack traces, SQL, or credentials.

### 8.2. Illustrative HTTP Adapter Code

```ts
// adapters/http/RegisterRoute.ts
import type {
  RegisterForCourseInput,
  RegisterForCourseResult
} from "../../application/inputs/RegisterForCourseInput";

type HttpRequest = {
  params: { courseId?: unknown };
  principal?: { subject?: unknown };
};

type HttpResponse = {
  status(code: number): {
    json(body: unknown): void;
  };
};

function parseCourseId(value: unknown): string | null {
  if (typeof value !== "string") return null;
  const normalized = value.trim();
  return /^[a-z0-9][a-z0-9-]{1,63}$/.test(normalized)
    ? normalized
    : null;
}

function parseLearnerId(value: unknown): string | null {
  if (typeof value !== "string") return null;
  const normalized = value.trim();
  return normalized.length > 0 && normalized.length <= 120
    ? normalized
    : null;
}

function present(
  result: RegisterForCourseResult,
  res: HttpResponse
): void {
  switch (result.kind) {
    case "created":
      res.status(201).json({
        outcome: "created",
        enrollment_id: result.enrollmentId
      });
      return;
    case "already_registered":
      res.status(200).json({
        outcome: "already_registered",
        enrollment_id: result.enrollmentId
      });
      return;
    case "course_not_found":
      res.status(404).json({ error: "COURSE_NOT_FOUND" });
      return;
    case "course_unavailable":
      res.status(409).json({ error: "COURSE_UNAVAILABLE" });
      return;
    case "course_full":
      res.status(409).json({ error: "COURSE_FULL" });
      return;
  }
}

export function registerRoute(useCase: RegisterForCourseInput) {
  return async (req: HttpRequest, res: HttpResponse): Promise<void> => {
    // Middleware must verify token before attaching principal.
    if (!req.principal) {
      res.status(401).json({ error: "UNAUTHENTICATED" });
      return;
    }

    const learnerId = parseLearnerId(req.principal.subject);
    const courseId = parseCourseId(req.params.courseId);

    if (!learnerId) {
      res.status(401).json({ error: "UNAUTHENTICATED" });
      return;
    }
    if (!courseId) {
      res.status(400).json({ error: "INVALID_COURSE_ID" });
      return;
    }

    try {
      const result = await useCase.execute({ learnerId, courseId });
      present(result, res);
    } catch {
      // 500 is an illustrative fallback; real apps classify errors safely.
      res.status(500).json({ error: "INTERNAL_ERROR" });
    }
  };
}
```

This is an adapter **receiving an interaction from the outside**, even though it ultimately writes JSON back to the client. The `HttpRequest/HttpResponse` types are illustrative framework shapes; a real implementation must map the framework's actual Request/Response and have a consistent error handler.

**Never** take `learnerId` from `req.body.learnerId` just because the client sent that field. The identity used in the command must come from an **authenticated source**, and the use case must still enforce corresponding business authorization.

### 8.3. Mass Assignment and Excess Data

Suppose a client sends:

```json
{
  "learnerId": "another-learner",
  "courseId": "clean-101",
  "status": "ACTIVE",
  "capacity": 100000,
  "isAdmin": true
}
```

If the controller passes the entire `req.body` into the use case or ORM, the client could influence disallowed properties. The inbound adapter must **select the exact fields** per the API contract, while the domain/use case determines policy-governed values.

Deciding whether to **reject unknown fields** or **ignore them** is part of the API contract; what is forbidden is direct mass assignment from untrusted data.

## 9. Second Set of Inbound Adapters: CLI, Cron, and Message Consumer

### 9.1. A CLI Is Still an Inbound Adapter

An internal command-line tool can call the same use case:

```ts
// adapters/cli/RegisterCommand.ts — illustrative form
import type {
  RegisterForCourseInput
} from "../../application/inputs/RegisterForCourseInput";

export async function runCliRegistration(
  args: Readonly<{ courseId: string; authenticatedLearnerId: string }>,
  useCase: RegisterForCourseInput
): Promise<string> {
  const result = await useCase.execute({
    learnerId: args.authenticatedLearnerId,
    courseId: args.courseId
  });

  return result.kind === "created"
    ? "Registered: " + result.enrollmentId
    : result.kind;
}
```

This code assumes the CLI already has an authentication/authorization mechanism establishing `authenticatedLearnerId`. If an operations staff member registers on behalf of a learner, the use case needs an appropriate command and authorization policy; you **cannot** accept any arbitrary ID via a CLI flag and treat it as trusted.

The CLI is **inbound** because it triggers an interaction into the application. It does not become outbound merely because it runs on the server or uses a terminal.

### 9.2. Scheduled Jobs Are Also Inbound

A scheduler invokes a handler to trigger a "Close Expired Registrations" use case. The handler translates the schedule trigger, trusted configuration, and system context into a command, then calls the input port. Reading the **wall-clock time** through a `Clock` output port inside the use case does not change the cron handler's role.

One program can contain all of:

- **Inbound adapter:** `CloseExpiredCoursesJob`, triggered by the scheduler.
- **Outbound adapter:** `SystemClock`, returning the current timestamp per the `Clock` port.
- **Outbound adapter:** repository loading the courses that need processing.

### 9.3. Queue Consumer Is Inbound, Event Publisher Is Outbound

Consider a system processing registration commands via a queue:

```mermaid
flowchart LR
    Client["External service"]
    Broker[("Message broker")]
    Consumer["RegisterConsumer\nInbound adapter"]
    Input["RegisterForCourse Input"]
    UC["Use case"]
    EventPort["EnrollmentEvents Output Port"]
    Publisher["BrokerPublisher\nOutbound adapter"]

    Client -->|"send command"| Broker
    Broker -->|"deliver"| Consumer
    Consumer -->|"execute"| Input
    Input --> UC
    UC --> EventPort
    EventPort -.-> Publisher
    Publisher -->|"publish event"| Broker
```

Even with the **same broker**, the two adapters play different roles:

- Consumer **receives messages to call the input port**: inbound.
- Publisher **implements an output port required by the use case/workflow**: outbound.

A message consumer typically must handle deserialization, schema/version validation, source verification (when applicable), deduplication, retry/dead-letter handling, and **ACK only once the processing outcome is committed** per contract. Never assume a message is delivered exactly once.

### 9.4. An Incoming Event Is Not Necessarily an Unconditional Execution Command

An event like `CoursePublished` is a **fact that happened**, not a command authorizing any recipient to modify any enrollment. An inbound event adapter may choose a responsive use case, yet the use case still checks business conditions and idempotency. If events from external systems are untrusted or replayed, adapters/ports must verify and bound their effects.

## 10. First Outbound Adapter: PostgreSQL Transaction Adapter

The use case calls `RegistrationTransaction` to read facts and write enrollments. A PostgreSQL adapter implements the port using SQL/driver APIs. That makes it **outbound**, even though SQL results often carry data passed **back** to the use case.

### 10.1. What Is the Adapter Responsible For?

- Converting output port inputs into SQL statements/ORM calls.
- Opening, committing, and rolling back transactions at the right boundaries.
- Synchronizing the locking scope so `capacity` is never exceeded.
- Creating records per contract and enforcing necessary unique constraints.
- Mapping DB rows into domain `RegistrationSnapshot` values.
- Translating driver errors into defined infrastructure errors; never reporting `course_full` for every exception.
- Keeping `pg.Client`, transaction handles, and ORM proxies out of the domain/use cases.

### 10.2. An Illustrative Transaction Model

These types are **internal to the adapter**, not in the application layer:

```ts
// adapters/postgres/PostgresRegistrationTransaction.ts
import type {
  RegistrationSession,
  RegistrationTransaction
} from "../../application/ports/RegistrationTransaction";
import type {
  RegistrationSnapshot
} from "../../domain/RegistrationPolicy";

// Illustrative driver abstraction; not a guaranteed "pg" API.
type QueryResult<R> = { rows: R[]; rowCount: number };

interface SqlTransaction {
  query<R>(sql: string, params: readonly unknown[]):
    Promise<QueryResult<R>>;
}

interface TransactionRunner {
  // Resolves only after commit has succeeded.
  // If callback throws or commit fails, rolls back and rejects.
  runInTransaction<T>(
    operation: (tx: SqlTransaction) => Promise<T>
  ): Promise<T>;
}

type CourseRow = {
  published: boolean;
  registration_open: boolean;
  starts_at_epoch_ms: number;
  capacity: number;
};

class SqlRegistrationSession implements RegistrationSession {
  constructor(private readonly tx: SqlTransaction) {}

  async readSnapshot(
    learnerId: string,
    courseId: string
  ): Promise<RegistrationSnapshot | null> {
    const courses = await this.tx.query<CourseRow>(
      "SELECT published, registration_open, starts_at_epoch_ms, capacity " +
      "FROM courses WHERE id = $1",
      [courseId]
    );
    const course = courses.rows[0];
    if (!course) return null;

    const existing = await this.tx.query<{ id: string }>(
      "SELECT id FROM enrollments WHERE course_id = $1 " +
      "AND learner_id = $2 AND status = 'ACTIVE'",
      [courseId, learnerId]
    );
    const active = await this.tx.query<{ count: string }>(
      "SELECT COUNT(*)::text AS count FROM enrollments " +
      "WHERE course_id = $1 AND status = 'ACTIVE'",
      [courseId]
    );

    const activeCount = Number(active.rows[0]?.count);
    if (!Number.isSafeInteger(activeCount) ||
        !Number.isSafeInteger(course.capacity) ||
        !Number.isSafeInteger(course.starts_at_epoch_ms)) {
      throw new Error("INVALID_PERSISTENCE_DATA");
    }

    return {
      existingActiveEnrollmentId: existing.rows[0]?.id ?? null,
      published: course.published,
      registrationOpen: course.registration_open,
      startsAtEpochMs: course.starts_at_epoch_ms,
      capacity: course.capacity,
      activeCount
    };
  }

  async insertActive(input: {
    enrollmentId: string;
    learnerId: string;
    courseId: string;
    registeredAtEpochMs: number;
  }): Promise<void> {
    await this.tx.query(
      "INSERT INTO enrollments " +
      "(id, learner_id, course_id, status, registered_at_epoch_ms) " +
      "VALUES ($1, $2, $3, 'ACTIVE', $4)",
      [
        input.enrollmentId,
        input.learnerId,
        input.courseId,
        input.registeredAtEpochMs
      ]
    );
  }
}

export class PostgresRegistrationTransaction
  implements RegistrationTransaction {
  constructor(private readonly runner: TransactionRunner) {}

  withLockedCourse<T>(
    courseId: string,
    operation: (session: RegistrationSession) => Promise<T>
  ): Promise<T> {
    return this.runner.runInTransaction(async (tx) => {
      // A course row serves as a shared "lock point" for all quota-affecting writes.
      await tx.query(
        "SELECT id FROM courses WHERE id = $1 FOR UPDATE",
        [courseId]
      );
      return operation(new SqlRegistrationSession(tx));
    });
  }
}
```

**Limits and mandatory conditions:**

1. `SqlTransaction` and `TransactionRunner` are **illustrative** abstractions that must be implemented with a real driver. Verify that `runInTransaction()` never resolves before commit.
2. `SELECT ... FOR UPDATE` on the Course row works only if **every write path** affecting seat counts, changing capacity, or opening/closing registration follows the same locking and transaction discipline.
3. An appropriate UNIQUE constraint must prevent two `ACTIVE` enrollments for the same learner–course pair; a PostgreSQL partial unique index may be suitable if the product retains historical `CANCELLED` records.
4. If the course does not exist, `SELECT ... FOR UPDATE` locks no rows; `readSnapshot()` subsequently returns `null`. Real implementations must account for concurrent course creation/deletion if in product scope.
5. `starts_at_epoch_ms` is assumed to be an integer in milliseconds. The database column may be `timestamptz`; the adapter must convert timezones/units accurately.
6. When there is a **per-learner quota across multiple courses**, locking only by Course is **insufficient**: you must also protect the learner scope or apply a corresponding consistency strategy.
7. If the caller times out after DB commit, the transaction state may already be persisted; query/idempotency mechanisms are needed to prevent unintended duplicate behavior.

This code illustrates dependency direction and responsibility; it is not a complete production solution for every isolation level and schema.

### 10.3. Mapping Is the Outbound Adapter's Responsibility

```text
SQL row:
  registration_open, starts_at_epoch_ms,
  capacity, COUNT(*), id of existing enrollment
                  ↓
Domain RegistrationSnapshot:
  registrationOpen, startsAtEpochMs,
  capacity, activeCount, existingActiveEnrollmentId
```

Application/domain contracts do not need to see `COUNT(*)`, `FOR UPDATE`, column names, connection pools, or SQLSTATE errors. If the schema changes, the adapter is responsible for translating so the use case still sees the same meaning.

Do not write `return prisma.course.findUnique(...);` in an output port when the result is an ORM object with lazy relationships or tracking state. Reconstructing pure domain entities or mapping to neutral DTOs is the appropriate choice depending on use case needs.

## 11. Second Outbound Adapter: Client Calling an External Service

Some features must fetch information from a third-party system, such as a course catalog service. Because **the use case asks the application to call** an external API, this client is an **outbound adapter**, even though it uses HTTP.

### 11.1. Output Port in Application Language

```ts
// application/ports/CourseCatalog.ts
export type CourseVisibility =
  | Readonly<{ kind: "available"; courseId: string }>
  | Readonly<{ kind: "not_available" }>
  | Readonly<{ kind: "not_found" }>;

export interface CourseCatalog {
  getVisibility(courseId: string): Promise<CourseVisibility>;
}
```

Do not return `AxiosResponse`, `HttpResponseMessage`, or vendor enums. The port expresses **the information the application needs to make a decision**.

### 11.2. Adapter Preventing Vendor Structure Leakage

```ts
// adapters/vendor/RemoteCourseCatalog.ts
import type {
  CourseCatalog, CourseVisibility
} from "../../application/ports/CourseCatalog";

type VendorCourseDto = {
  course_ref: string;
  release_state: "PUBLIC" | "DRAFT";
};

interface VendorClient {
  getCourse(id: string): Promise<VendorCourseDto | null>;
}

export class RemoteCourseCatalog implements CourseCatalog {
  constructor(private readonly client: VendorClient) {}

  async getVisibility(courseId: string): Promise<CourseVisibility> {
    const dto = await this.client.getCourse(courseId);
    if (dto === null) return { kind: "not_found" };

    if (dto.course_ref !== courseId) {
      throw new Error("VENDOR_ID_MISMATCH");
    }
    if (dto.release_state === "PUBLIC") {
      return { kind: "available", courseId: dto.course_ref };
    }
    if (dto.release_state === "DRAFT") {
      return { kind: "not_available" };
    }

    throw new Error("UNKNOWN_VENDOR_STATUS");
  }
}
```

**Runtime validation** of third-party responses is a responsibility that must be added in real implementations; TypeScript type annotations do not verify that JSON from the network is valid. Timeouts, HTTP 429/503, and schema errors are **not** equivalent to "course is unpublished." They must be classified as technical errors or unknown states per an agreed contract.

If a real system uses a vendor API to decide seat allocation while enrollments live in an internal DB, **no simple PostgreSQL transaction can lock remote vendor data**. In that case, versioning/snapshots, reservations, or explicit distributed coordination are required; an adapter cannot hide consistency risks merely by renaming fields.

### 11.3. Anti-Corruption Layer in Context

When the outside speaks a different language from the domain, an **anti-corruption adapter/layer** converts concepts like `release_state` and `course_ref` into concepts the application understands. This can live directly in a small class or in a dedicated mapping module when contracts are complex.

Do not create a layer that merely copies every vendor field into a differently named DTO and lets the application continue inspecting vendor enums; that does not genuinely protect the boundary.

## 12. Message Publishers, Mail Gateways, and Side-Effect Timing

Outbound adapters can also send emails, write files, publish domain events, or call payment providers. **All** of them are triggered by use case/workflow needs through output ports.

Port example:

```ts
// application/ports/EnrollmentEvents.ts
export type EnrollmentRegistered = Readonly<{
  eventId: string;
  enrollmentId: string;
  learnerId: string;
  courseId: string;
  occurredAtIso: string;
}>;

export interface EnrollmentEventOutbox {
  appendInCurrentTransaction(event: EnrollmentRegistered):
    Promise<void>;
}
```

If business rules require "whenever an enrollment is recorded, an event must exist for downstream processing," you can write an **outbox record in the same transaction** as the enrollment. A relay/publisher then reads the outbox and publishes to the broker.

Avoid:

```ts
// FRAGILE IF SYNCHRONIZATION IS REQUIRED:
await database.saveEnrollment(enrollment); // might commit
await messageBroker.publish(event);        // might crash before publishing
```

If the process crashes between the two lines, the enrollment may exist with no notification event. A transactional outbox narrows that failure window, though it **does not guarantee exactly-once delivery**; consumers must still be idempotent.

In the example design in sections 7 and 10, we **did not require event publishing**. The outbox port here is an **extension when business requirements demand it**, not a mandatory step for every use case to qualify as "Clean Architecture."

## 13. Presenter: A Special Case to Distinguish

Some Clean Architecture models use an **output boundary** so the use case notifies a **presenter** of results; other models have the input port return a result directly, letting the controller/presenter format the response. Both can uphold the Dependency Rule as long as contract types belong inside and the presenter does not force the core to depend on a framework.

### 13.1. Direct Result-Return Model

```text
Controller (inbound)
  → RegisterForCourse Input
      → Result DTO
  → Presenter/response formatting
  → HTTP response
```

In this approach, the presenter is often part of the inbound HTTP adapter or an outer presentation adapter.

### 13.2. Presenter Output-Boundary Model

```ts
// application/ports/RegisterOutput.ts
export type RegisterOutputData =
  | { kind: "created"; enrollmentId: string }
  | { kind: "rejected"; reason: string };

export interface RegisterOutputBoundary {
  present(data: RegisterOutputData): void;
}
```

The use case can call the output boundary, and an outer presenter implements it. Then the presenter is an **outer implementation of the output boundary**. However, this is the **presentation boundary for an inbound interaction's result**, and should not be mechanically equated with an **outbound integration adapter** for databases, queues, or vendor HTTP APIs.

What matters is clearly explaining **your project's terminology**. There is no value in debating whether a presenter is "strictly inbound" or "strictly outbound" while ignoring contracts, import directions, and translation duties. In this lesson, **outbound adapter** primarily refers to adapters implementing **supporting capabilities required by the use case** (persistence, external APIs, publishers, clocks). Presenters are analyzed separately because they relate to output boundaries in one style of Clean Architecture organization.

## 14. Webhooks: External HTTP Calling into the Application Is Still Inbound

Many people say "A webhook is outbound because an external system sends data to us." From the reference frame **of the application being designed**, that conclusion is wrong.

Suppose a payment provider calls:

```http
POST /webhooks/payments
Content-Type: application/json
X-Signature: <signature>

{
  "event_id": "evt-450",
  "type": "PaymentSucceeded",
  "payment_ref": "pay-100"
}
```

The webhook controller is an **inbound adapter** because it:

1. Receives a signal from the provider.
2. Verifies signatures/timestamps against replay per the provider's contract.
3. Parses and validates the event schema.
4. Maps the event to an input command/use case such as `ConfirmPayment`.
5. Calls the application input port and returns protocol-appropriate ACK/NACK.

During execution, the use case may call an **outbound adapter** to reconcile payment status via the vendor's API. Thus, **the same provider** can appear in both an inbound webhook and an outbound API client.

**Note:** Merely receiving a "success" webhook does not automatically permit activating all learning access. The domain/use case must check payment ID, owning entity, current state, idempotency, and transactions before changing business state.

## 15. A System Hosting Multiple Roles in One Process

A package, service, or library is not forced to serve only one role across all contexts.

For example, a single process may contain:

- REST API receiving enrollments: **inbound HTTP adapter**.
- Worker consuming `EnrollmentRechecked` events: **inbound queue consumer**.
- JDBC/PostgreSQL client storing enrollments: **outbound persistence adapter**.
- Redis client querying cache via an output port: **outbound cache adapter**.
- HTTP client fetching course catalog: **outbound vendor adapter**.
- SMTP client sending notifications: **outbound mail adapter**.
- Admin CLI accepting commands: **inbound CLI adapter**.

Classify **by responsibility and interaction**, not by `infrastructure` package name or deployment unit.

### 15.1. Are Redis and Caching Outbound?

If a use case calls an abstraction like `CourseReadCache.get(courseId)`, the Redis adapter implementing that capability is an **outbound adapter**.

If caching happens at a reverse proxy in front of an HTTP controller, it is **not necessarily an output port** invoked by a use case; it is a deployment/gateway detail. Calling everything touching Redis an "outbound adapter" without checking who drives the interaction strips the classification of meaning.

### 15.2. What About ORM Callbacks/Hooks?

A callback invoked by an ORM when writing data is **not automatically an inbound business adapter**. If it only runs adapter persistence lifecycle logic, it is an outbound persistence detail. If an external event/trigger truly **initiates an intentional use case**, an appropriate inbound handler may exist, though you should clarify boundaries and avoid placing business policy inside hard-to-test ORM hooks.

### 15.3. Are "Adapters Inside Application" Valid?

A small mapping inside the application layer (between two neutral structures under shared ownership) does not become an **outer interface adapter** merely by having `Adapter` in its name. Architectural placement is determined by **dependencies, responsibilities, and contracts**, not class name suffixes.

## 16. Composition Root: Wiring Both Sides Without Leaking Dependencies

Implementation selection happens at the composition root, in the outermost layer.

```ts
// bootstrap/main.ts — illustrative wiring, requires concrete adapters
const transactions: RegistrationTransaction =
  new PostgresRegistrationTransaction(transactionRunner);

const clock: Clock = new SystemClock();
const ids: EnrollmentIdSource = new UuidEnrollmentIdSource();

const registerForCourse: RegisterForCourseInput =
  new RegisterForCourse(
    transactions,
    new RegistrationPolicy(),
    clock,
    ids
  );

// Two inbound adapters can use the same use case instance.
httpServer.post(
  "/courses/:courseId/enrollments",
  registerRoute(registerForCourse)
);

const cli = (args: CommandArgs) =>
  runCliRegistration(args, registerForCourse);
```

`httpServer`, `transactionRunner`, `CommandArgs`, and the concrete adapters are outer-layer configuration pieces; the snippet illustrates **wiring relationships**, not a standalone runnable program.

A production bootstrap must manage database pool lifecycles, connection shutdown, timeouts, cancellation, configuration, and logging. Those responsibilities must not be scattered into domain policy just because they are initialized at startup.

### 16.1. A DI Framework Is Not the Center of Architecture

You can use a dependency-injection framework, plain constructor injection, or factories. Clean Architecture does not mandate a specific DI library. What matters is:

- **The core declares its needs** via ports.
- **Adapters implement those needs** and depend on the ports.
- **Bootstrap wires implementations** without the core knowing concrete classes.

Do not place a global service locator inside a use case to look up the PostgreSQL repository on its own, as that merely **hides dependencies** rather than transparently inverting them.

## 17. Anti-Patterns: Confusing Direction or Leaking Technology

### 17.1. Use Case Accepting Express Request

```ts
// WRONG: domain/application coupled to inbound framework.
import type { Request } from "express";

class RegisterForCourse {
  execute(request: Request): Promise<unknown> {
    // ...
    throw new Error("Not implemented");
  }
}
```

Replace with a neutral command. This allows HTTP, CLI, and queue consumers to invoke the same use case, with each inbound adapter handling its own parsing/validation.

### 17.2. Use Case Importing a PostgreSQL Implementation

```ts
// WRONG: application imports concrete outer adapter.
import { PostgresRegistrationTransaction }
  from "../../adapters/postgres/PostgresRegistrationTransaction";

class RegisterForCourse {
  private readonly tx = new PostgresRegistrationTransaction(/* ... */);
}
```

Replace with the `RegistrationTransaction` port and inject at bootstrap.

### 17.3. Output Port Returning ORM Rows or SDK Responses

```ts
// WRONG: contract is owned by persistence SDK.
import type { Prisma } from "@prisma/client";
interface EnrollmentReader {
  find(id: string): Promise<Prisma.EnrollmentGetPayload<{}>>;
}
```

Replace with pure domain entities or read DTOs defined by the application. The adapter maps external schemas to that contract.

### 17.4. Controller Containing Policy

```ts
// WRONG: business conditions tied directly to HTTP.
if (course.activeCount >= course.capacity) {
  res.status(409).json({ error: "COURSE_FULL" });
}
await prisma.enrollment.create(...);
```

This code also risks a race condition because check and write are separate. The use case/domain must decide policy, while the output adapter holds the consistency boundary.

### 17.5. "Adapter" That Is Just a Pass-Through Without Semantic Translation

If a class simply calls `return next.execute(request)` passing raw `Express.Request` or vendor DTOs without guarding the boundary, calling it an "adapter" does not solve coupling. An adapter adds value when it **translates contracts** and keeps technical details outside.

### 17.6. Using SDK-Owned Interfaces as Ports

`interface PaymentGateway extends StripeClient</BT>` or `interface CourseRepository extends PrismaClient</BT>` signals that inner contracts depend on the outside. Ports should focus on **capabilities needed by the use case**, not inherit an entire vendor API.

## 18. How Are Errors, Retries, and Responsibilities Divided?

| Situation | Relevant adapter/port | Reasonable handling |
| --- | --- | --- |
| Malformed HTTP body / invalid ID format | Inbound HTTP | Reject input, do not invoke use case |
| Missing principal or invalid webhook signature | Inbound HTTP/webhook | Reject before creating command |
| Course is closed | Domain/use case | Return business outcome `course_unavailable` |
| Course is full | Domain/use case + transaction | Return `course_full` and do not increment enrollments |
| Database connection lost | Outbound DB adapter | Report infrastructure error, do not convert to "full" |
| Transaction commit failed | Outbound DB adapter/UoW | Roll back/reject, do not return `created` |
| Vendor API timeout | Outbound HTTP client | Controlled timeout/retry policy; do not fake `not_found` |
| Duplicate queue message | Inbound consumer + use case/idempotency store | Handle idempotently, do not apply side effects twice |
| Event publish interrupted | Outbound event adapter/outbox | Persist event reliably, relay retries |
| Client timeout after commit | Inbound API + application idempotency | Allow status query or retry with stable key |

**Do not let adapters invent business decisions**: for example, a DB adapter must not return `course_unavailable` just because the database timed out. Conversely, domain policy has no reason to know about HTTP 503 or provider retry counts. Error classification belongs at the respective boundary.

### 18.1. Retries Are Semantic

Retrying a SELECT differs from retrying an INSERT or a payment gateway call:

- For safe reads, controlled retries after transient failures may be appropriate.
- For writes, check **idempotency keys**, unique constraints, or post-timeout status verification mechanisms.
- When retrying inside a transaction, know whether the transaction rolled back or committed.
- For message processing, do not ACK until important writes are committed; design dead-letter queues and alerts.

A generic retry wrapper cannot safely "fix" every error by blindly re-invoking the use case.

## 19. Testing Adapters with the Right Focus

### 19.1. Inbound Adapter: Verify Translation and Correct Input Port Calls

The goal of testing an HTTP controller is not to re-run every capacity rule inside the controller. Use a fake input port to prove:

- The parser extracts `courseId` accurately.
- `learnerId` comes from the authenticated principal.
- Raw requests or extra fields are not passed down to the application.
- Missing auth returns 401; invalid `courseId` returns 400.
- The `created` outcome is presented as the expected response.
- Unexpected errors do not leak SQL text, stack traces, or tokens.

```ts
// Pseudocode test of HTTP adapter with a fake Input Port
const received: RegisterForCourseCommand[] = [];

const fakeUseCase: RegisterForCourseInput = {
  execute: async (command) => {
    received.push(command);
    return { kind: "created", enrollmentId: "enr-100" };
  }
};

// Call registerRoute(fakeUseCase) with fake HTTP request/response.
// Expected:
// received.length === 1
// received[0] === { learnerId: "learner-42", courseId: "clean-101" }
// status === 201
// response contains only outcome and enrollment_id.
```

Principal tests rely on the assumption that middleware already verified the token; additionally, integration tests must confirm the middleware actually rejects invalid or expired tokens. Manually attaching a fake principal in a unit test **does not prove** production security.

### 19.2. Use Case: Fake Output Ports to Isolate Policy

```ts
const inserted: string[] = [];

const fakeTransaction: RegistrationTransaction = {
  withLockedCourse: async (_courseId, run) => {
    const session: RegistrationSession = {
      readSnapshot: async () => ({
        existingActiveEnrollmentId: null,
        published: true,
        registrationOpen: true,
        startsAtEpochMs: 200,
        capacity: 10,
        activeCount: 9
      }),
      insertActive: async (record) => {
        inserted.push(record.enrollmentId);
      }
    };
    return run(session);
  }
};

const useCase = new RegisterForCourse(
  fakeTransaction,
  new RegistrationPolicy(),
  { nowEpochMs: () => 100 },
  { generate: () => "enr-test-1" }
);

const result = await useCase.execute({
  learnerId: "learner-42",
  courseId: "clean-101"
});

console.assert(result.kind === "created");
console.assert(inserted.length === 1);
```

This fake only proves **the use case orchestrates correctly given the input and port contract**. It uses no real DB lock, so it **does not** prove two concurrent requests cannot exceed capacity.

### 19.3. Outbound Adapter: Contract/Integration Tests Against Real Infrastructure

| Test | Adapter type | What must be proven |
| --- | --- | --- |
| Uses transactions properly and resolves only after commit | PostgreSQL | Never reports success before commit |
| Two users competing for the last seat | PostgreSQL | Capacity not exceeded, at most one insert |
| Re-submitting same learner/course | PostgreSQL | Never two ACTIVE enrollments |
| Commit failure | PostgreSQL | Rolls back and returns infrastructure error |
| DB row with invalid timestamp or count | PostgreSQL mapper | Never constructs invalid domain snapshot |
| Vendor returns `PUBLIC/DRAFT` | HTTP vendor adapter | Maps to correct port outcomes |
| Vendor timeout/enum change | HTTP vendor adapter | Never returns fake business rejection |
| Invalid webhook signature | Inbound webhook | Does not invoke use case |
| Consumer receives duplicate event | Inbound queue + idempotency | Does not apply duplicate side effects |
| Event relay restarts between publish/ack | Outbound publisher + outbox | Replays/deduplicates without losing events |

### 19.4. Checking Imports Against the Dependency Rule

CI rules might state:

```text
domain/**         → must not import application/**, adapters/**, bootstrap/**
application/**    → imports domain/** and its own ports;
                    must not import adapters/**, HTTP/SQL/ORM SDKs
adapters/**       → imports application ports, domain types as needed
bootstrap/**      → knows implementations and frameworks for wiring
```

Check path aliases, barrel exports, circular dependencies, and **`import type`**; although TypeScript erases types at runtime, they remain **source code** dependencies. Passing unit tests and successful compilation **do not automatically prove** import directions are correct.

## 20. When Should You Add an Adapter, and When Should You Keep It Simple?

There is no rule that "every I/O call must have its own class and interface":

| Need | Just-enough design |
| --- | --- |
| One small endpoint, one DB, few rules | Thin controller + use case + one repository/transaction port, SQL adapter |
| Multiple HTTP/mobile/CLI clients | Separate inbound adapters, shared input port |
| Swapping HTTP frameworks | Swap inbound adapter + bootstrap, keep use case |
| Replacing PostgreSQL with another tech | Swap outbound adapter, contract tests ensure same semantics |
| Complex vendor API, changing enums and errors | Outbound anti-corruption adapter, tested mapper |
| Event-driven workflow | Inbound consumer, outbound publisher/outbox, clear idempotency |
| Heavy read reporting | Outbound read query/projection via port; don't force every read through aggregates |
| No need to swap mapper and only renaming one field | Keep small mapping inside adapter, avoid pass-through class chains |

**An interface has value when it describes a contract needed by a use case**, not because every concrete class needs a matching interface name. A small system can use function adapters instead of classes if responsibilities remain clear and the Dependency Rule holds.

## 21. Workflow for Classifying an Unclear Component

When encountering a class like `PaymentAdapter`, `EventHandler`, or `RemoteClient` in code review, do not classify by name. Ask in order:

1. **Who actively initiates this interaction?** An external actor/event/timer, or an already-running use case?
2. **Does this component call an application input port or implement an output port?**
3. **What data is being translated?** Transport envelope → command, or output port args → SQL/vendor request?
4. **If this component were removed, could the use case still express the policy?** If not, business logic may be in the wrong place.
5. **Do source dependencies point inward toward or outward from the core?** Does the use case import a concrete adapter?
6. **Where do security and consistency policies live?** Inbound authenticates input, core checks business rules, outbound enforces I/O/transactions.
7. **Is one component carrying two responsibilities?** If it both receives webhooks and calls vendor APIs, consider splitting the inbound webhook adapter from the outbound vendor adapter for clearer testing and ownership.

### Quick Check Questions

- "An HTTP client receives JSON from a provider." → **Outbound** if called by a use case via a port.
- "An HTTP server receives a POST from a learner." → **Inbound** if the controller calls a use case.
- "A Kafka consumer receives a new event and builds a command." → **Inbound**.
- "A use case asks a publisher to emit a domain event." → **Outbound**.
- "An HTTP controller returns a 201 response." → Still part of the **inbound interaction**.
- "A scheduler invokes a report-aggregation use case." → **Inbound handler**.
- "A read-side repository queries PostgreSQL." → **Outbound** if implementing an output port.
- "A webhook provider calls into an endpoint." → **Inbound** for the receiving application.
- "A presenter implements an output boundary." → **Outer presenter** of the input interaction; define project terminology clearly rather than mechanically labeling it a database/queue adapter.

## 22. Practice Exercises

### Exercise 1 — Classify by Interaction Direction

Classify and explain each component:

1. `CourseRestController` receiving `POST /courses/:id/enrollments`.
2. `PostgresRegistrationRepository` implementing an output port.
3. `EnrollmentCommandConsumer` receiving commands from RabbitMQ.
4. `SendGridEmailSender` called by a use case.
5. `StripeWebhookHandler` verifying an event then calling a use case.
6. `StripeApiClient` used by a use case to reconcile payments.
7. `SystemClock` implementing the `Clock` port.
8. `ReportSchedulerHandler` triggering a use case on a schedule.

Explain why you cannot classify solely by the words HTTP, queue, database, or "data going in/out."

### Exercise 2 — Draw Two Diagrams for the Same Workflow

For the `RegisterForCourse` feature, draw:

- **Runtime flow:** browser → controller → input port → use case → output port → SQL adapter → DB, then response back to browser.
- **Source dependencies:** controller → application; SQL adapter → application; application → domain; composition root → implementations.

Analyze why **calling out to a SQL adapter at runtime** does not permit the application to `import PostgresRegistrationTransaction`.

### Exercise 3 — Fix an Inbound Adapter Containing Business Logic

An Express controller checks seat availability with `SELECT COUNT(*)` and then runs `INSERT` directly. Separate the rule into a domain policy, the transaction into an output port, and the controller into an adapter converting JSON → command and result → HTTP. Identify one race condition that requires an integration test.

### Exercise 4 — Fix an Outbound Port Coupled to an SDK

A port currently returns `Promise<AxiosResponse<VendorCourseDto>>`. Redesign the port to return `CourseVisibility` and an adapter to map vendor fields. How should timeouts and new enum values be handled so they are not falsely reported as "course closed"?

### Exercise 5 — Consumer or Publisher?

An application receives `EnrollmentCreated` from Kafka, records learning statistics, and publishes `LearningStatsUpdated`. Identify the inbound consumer, input use case, output port, outbound database adapter, and outbound publisher. If the message arrives twice, where should idempotency be placed?

### Exercise 6 — Webhooks, Security, and Replay

A payment provider sends a success webhook twice with the same `eventId`. Identify the adapter checking the signature, the input command, the use case checking payment status, the outbound adapter saving the outcome, and how to prevent recording the payment twice.

### Exercise 7 — Composition Root

Write composition root pseudocode with `RegisterForCourseInput`, `RegistrationTransaction`, `Clock`, and `EnrollmentIdSource`. Then swap inbound HTTP for a CLI without modifying the use case, and swap the SQL adapter for a fake to run unit tests.

### Exercise 8 — Presenter and Output Boundary

Compare two approaches:
1. `execute()` returns `RegisterForCourseResult` for the controller/presenter to format.
2. The use case calls `RegisterOutputBoundary.present()` and an outer presenter implements it.

Which preserves the Dependency Rule? Why should you not classify a presenter solely because it "sends data outward"?

### Quick Quiz Questions

1. **What does an inbound adapter receive?** External stimuli/interactions, then invokes an input port.
2. **What does an outbound adapter provide?** An implementation of a capability/output port requested by the inside.
3. **Does returning an HTTP response turn a controller into an outbound adapter?** No.
4. **Can an HTTP client calling a vendor be outbound?** Yes, when a use case calls it via an output port.
5. **Can the same broker have both inbound and outbound adapters?** Yes: consumer and publisher.
6. **Does a use case calling a concrete SQL adapter at runtime violate the Dependency Rule?** No, if use case source code depends only on inner abstractions and the implementation is injected.
7. **Is every output port a repository?** No: clocks, ID generators, files, mail, external services, and outboxes can all be ports.
8. **Can a controller stay thin yet concurrency still be broken?** Yes; the DB adapter must enforce the transaction contract, not just rename classes.
9. **Must one adapter correspond to one process?** No; an adapter is an architectural role, not a deployment unit.
10. **Is a presenter an outbound DB adapter?** No; it is an output-presentation component of an interaction, and output boundaries must be distinguished from integration ports.

## 23. End-of-Lesson Checklist

- **Interaction direction identified?** Does the adapter call a use case input or get called by the use case via an output port?
- **Input port owned by application?** Neutral commands/results with clear business meaning.
- **Output port owned by the inside?** Does not return SQL rows/SDK responses or accept concrete connection handles.
- **Source code follows Dependency Rule?** Inbound/outbound adapters import the inside; core does not import concrete adapters.
- **Business policy not scattered into adapters?** Controllers do not check quotas and SQL adapters do not set pricing policies.
- **Data validated in the right places?** Inbound parses/authenticates, domain enforces rules, outbound maps/validates I/O.
- **HTTP response not confused with outbound adapters?** Classified by who initiates the use case.
- **Errors preserve semantics?** Timeouts differ from "not found"; commit failures differ from "created."
- **Transaction contract protected?** Concurrency, uniqueness, idempotency, and rollback covered by integration tests.
- **Composition root transparent?** Concrete implementations chosen only at the outermost layer.
- **Each responsibility tested?** Inbound mapping/auth, domain/use-case unit tests, outbound adapter integration tests, architecture import checks.
- **No unnecessary intermediary layers?** Each port/adapter has a clear reason to change and concrete capability to protect.

**Conclusion:** An **inbound adapter** is the path through which an actor, message, or schedule **brings a request into a use case**; an **outbound adapter** is the path through which a use case **uses an external capability** via a port to read, write, or integrate. Classify by **interaction role**, not by data-arrow direction or technology name. Both kinds of adapters sit outside business policy; the Dependency Rule requires **source code to depend inward toward the core**, even when runtime calls flow outward from core to adapter. Mastering these three directions helps you design boundaries, composition roots, and tests with clear responsibilities without tying the domain to HTTP, SQL, or frameworks.
