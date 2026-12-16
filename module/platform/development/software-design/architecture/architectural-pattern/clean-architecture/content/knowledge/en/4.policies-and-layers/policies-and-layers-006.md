# Distinguishing Logical Layers, Source Modules, and Deployment Units

## 1. Lesson goal

In Clean Architecture, learners often see the circles `Entities → Use Cases → Interface Adapters → Frameworks & Drivers`, then look at a repository full of directories or a Kubernetes diagram with many services. Those three organizational forms **do not answer the same question**:

- **Logical layer:** where do policies and responsibilities belong, and in which direction are source dependencies permitted?
- **Source module:** into what units is code split for development, compilation, API control, and import verification?
- **Deployment unit:** at what granularity is software packaged, released, run, scaled, and rolled back independently?

This lesson belongs to the **Policies and Layers** chapter of the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE` module. The module scope is applying Clean Architecture to separate business policies from UI, databases, and frameworks according to the **Dependency Rule**; designing entities, use cases, boundaries, adapters, composition roots, and dependency tests to refactor systems for easier change.

After this lesson, you should be able to **draw and explain three different diagrams for the same system**; show whether reorganizing folders, extracting packages, or splitting containers actually improves architectural boundaries; and propose code organization and deployment structures suited to real needs.

> **Core thesis:** One logical layer can span multiple modules; one module can be packaged into multiple deployment units; and a single deployment unit commonly contains code from **multiple logical layers**. There is no rule saying "each layer equals one library or one microservice."

## 2. Three concepts along three distinct axes

| Criterion | Logical layer | Source module | Deployment unit |
| --- | --- | --- | --- |
| Primary question | **What policy is this code responsible for?** | **How is code organized and how do parts depend on each other?** | **What gets released and operated independently?** |
| Typical units | Domain/entity, application/use case, interface adapter, infrastructure | Package, library, project, assembly, TypeScript/Java/Kotlin/.NET module | Backend app, worker process, service, container image, serverless function |
| Boundary | Responsibility rules and **Dependency Rule** | Imports, exports, build dependencies, public APIs, cycle checks | Build/release pipeline, process, network, resources, config, lifecycle |
| How to verify | Inspect policy flow and dependency graph | Inspect imports, package references, build rules, dependency tests | Inspect build artifacts, manifests, runtime topology, deploy pipelines |
| Primary driver of change | Changing business policies and responsibilities | Refactoring structure or separating code contracts | Splitting/merging processes, changing scaling and release cadence |
| Does NOT guarantee | Cleanly separated packages | Every module maps to a "clean" layer | Compliance with Clean Architecture or mutual module independence |

**Logical layer** is a conceptual model. A `Ticket` entity can live inside a shared module alongside other classes without changing its domain responsibility.

**Source module** is a code boundary. A `domain/` folder may just be file arrangement; a `@company/ticket-domain` package with explicit exports, versioning, and import constraints creates a firmer fence. However, a module can also be a file-level language module; specify the granularity when designing.

**Deployment unit** is an operational boundary. For example, `support-api` can be released as one image running multiple replicas. **Image/artifact** describes what is released; **running replica/process/container** is an instance of that artifact. The two are related, not identical. Another worker built and released independently can be a separate deployment unit even if it reuses the same domain package.

In this lesson, "source module" refers to an application code organization unit; **not** the learning content module coded `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`.

## 3. Logical layers: classifying by responsibility and dependency direction

Clean Architecture prioritizes **policy stability**: core logic depends minimally on volatile technologies like HTTP frameworks, ORMs, storage engines, or queue clients.

### 3.1. Common layers

| Logical layer | Responsibility | Example in a support platform |
| --- | --- | --- |
| **Domain / Entities** | Business concepts and invariants reusable across use cases | `Ticket`: ticket must have a valid subject; initial status when opened is `OPEN` |
| **Application / Use Cases** | Orchestrate a user goal, transactions, application policies, and ports | `CreateTicket`: create ticket then request persistence |
| **Input/Output Boundaries** | Data and operation contracts entering/leaving a use case | `CreateTicketInput`, `TicketRepository`, command/result DTOs |
| **Interface Adapters** | Translate data between inner contracts and external systems | HTTP controller, presenter, SQL mapper |
| **Frameworks & Drivers / Infrastructure** | Specifics of HTTP servers, DB drivers, cloud SDKs, concrete libraries | Express/Fastify, PostgreSQL client, SMTP, message broker |
| **Composition Root** | Configure, instantiate, and wire concrete implementations to ports | `main.ts`, dependency injection bindings at startup |

Naming, layer count, and adapter placement vary across references; **source dependency direction and policy responsibility** are the decisive criteria.

```mermaid
flowchart BT
    Domain["Domain: Ticket, business invariants"]
    Application["Application: CreateTicket, ports"]
    Inbound["HTTP Controller / Presenter"]
    Outbound["PostgreSQL Repository Adapter"]
    Bootstrap["Composition Root"]

    Application -->|"depends on"| Domain
    Inbound -->|"depends on"| Application
    Outbound -->|"depends on"| Application
    Outbound -->|"references entity"| Domain
    Bootstrap -->|"wires"| Application
    Bootstrap -->|"wires"| Inbound
    Bootstrap -->|"wires"| Outbound
```

Arrow direction expresses **source-code dependencies**, not request processing order. Typically:

- Domain imports neither application, HTTP, nor database.
- Application may import domain and **owns the ports** it requires.
- Adapters import inner contracts and implement them.
- Composition root sits on the outside and is allowed to know implementations to wire them.

### 3.2. "Layers" do not have to be network tiers or server tiers

In traditional three-tier architecture, "presentation–business–data" was sometimes interpreted as three blocks running on different machines. In Clean Architecture, **layers** refer primarily to **dependency and policy rules**, with no requirement for each layer to run in its own process or service.

For instance, domain, application, HTTP adapter, and SQL adapter can all compile into a single backend application. That application still follows Clean Architecture if the code is organized in the right direction with enforceable boundaries.

Conversely, a project with three containers—`api`, `business`, `database`—is not automatically "clean": if the business service is tightly coupled to the SQL schema and passes ORM models across APIs, splitting containers does not fix policy leakage.

## 4. Source modules: units for organizing and enforcing boundaries

Logical layers tell you **where responsibilities should sit**; source modules turn those responsibilities into maintainable, checkable code structure.

### 4.1. One way to split modules by feature

For the **create support ticket** example, we could choose these packages:

```text
workspace/
├── packages/
│   ├── ticket-domain/                # Entities, value objects
│   ├── ticket-application/           # Use case + ports
│   ├── ticket-http-adapter/          # Controller / presenter
│   ├── ticket-sql-adapter/           # SQL repository implementation
│   └── notification-application/     # Notification use cases (if any)
└── apps/
    ├── support-api/                  # Composition root for HTTP API
    └── notification-worker/          # Composition root for worker
```

This is an **illustrative design diagram**, not an implication that these packages or apps already exist in the repository.

A valid package dependency graph could look like:

```mermaid
flowchart TB
    Core["ticket-domain"]
    UC["ticket-application"]
    HTTP["ticket-http-adapter"]
    SQL["ticket-sql-adapter"]
    API["support-api"]

    UC --> Core
    HTTP --> UC
    SQL --> UC
    SQL --> Core
    API --> HTTP
    API --> SQL
    API --> UC
```

The `ticket-application` package can declare `ticket-domain` as a dependency, yet **must not declare `ticket-sql-adapter` as a dependency**. `ticket-sql-adapter` depends back on ports in `ticket-application`. That protects the Dependency Rule at the module level.

### 4.2. One layer can span multiple modules

You do not need a single package named `domain` holding every entity in the company. In a large system, the domain may consist of `ticket-domain`, `billing-domain`, `catalog-domain`, and so on. These packages all fulfill the **domain logical role**, yet have distinct owners, versions, and reasons to change.

Likewise, a ticket use case can reside in `ticket-application` while a notification use case resides in `notification-application`. Classes in the same logical layer **do not have to reside in the same module**.

### 4.3. Can one module contain multiple logical layers?

Technically, **yes**. A small application can have a single source package containing `domain/Ticket.ts`, `application/CreateTicket.ts`, and `adapters/SqlTicketRepository.ts`. They still carry distinct logical responsibilities.

However, folders alone **do not prevent inverted imports**. When boundaries need stricter enforcement, use separate projects/packages, import rules, and CI architecture checks. Choosing module granularity should balance developer count, independent rate of change, and package management overhead; over-splitting creates unnecessary friction.

Two common layouts exist:

- **By layer:** `domain/`, `application/`, `adapters/`. Makes Clean Architecture circles easy to spot in small apps.
- **By feature / vertical slice:** `tickets/{domain,application,adapters}`, `notifications/{...}`. Keeps code that changes together close when the system spans multiple business areas.

Both can obey the Dependency Rule. What matters is permitted imports, not "which layout has more folders."

## 5. Deployment units: what runs, scales, and releases independently?

Deployment units answer operational questions: **what can we build and release separately; where does it run and how does it communicate?**

In practice this could be:

- A backend built into an artifact and run across multiple processes/replicas.
- A service running in a container or container group with its own release lifecycle.
- A worker consuming a message queue with its own build pipeline and version.
- A serverless function deployed with independent code and configuration.

Databases, message brokers, and cloud services are usually **separately deployed/managed infrastructure resources**; they appear on deployment diagrams, but should not be mistaken for domain/application code layers.

### 5.1. Option A: Modular monolith

Suppose the entire ticket-creation API, rule evaluation, and PostgreSQL access are packaged in one `support-api` application.

```mermaid
flowchart LR
    User["User"]
    subgraph Deploy["Deployment unit: support-api"]
      In["HTTP Adapter"]
      App["CreateTicket Use Case"]
      Dom["Ticket Entity"]
      Repo["SQL Repository Adapter"]
      In --> App
      App --> Dom
      App --> Repo
    end
    Db[("PostgreSQL")]
    User -->|"HTTPS"| In
    Repo -->|"SQL protocol"| Db
```

Arrows **in this diagram depict runtime call paths**, unlike the source dependency graph drawn earlier. Even though runtime execution flows from use case to repository adapter, application source imports only the **port**.

The `support-api` unit contains code from multiple layers. PostgreSQL runs separately from the application, yet that operational separation does not turn the repository port into a "database layer service."

**Practical benefit:** you can start with one deployable, maintain domain/application/adapter boundaries in source, keep testing relatively simple, and avoid unnecessary inter-process communication overhead.

### 5.2. Option B: Extracting notification worker into its own deployable

Later, the team wants to send a confirmation email when a ticket is saved successfully. One approach is writing a **notification-requested event** to an outbox in the same transaction that saves the ticket; a worker picks up the event and sends the email.

```mermaid
flowchart LR
    User["User"] -->|"HTTPS"| API["Deployable: support-api"]
    API -->|"transaction saving ticket and outbox"| DB[("PostgreSQL + Outbox")]
    DB -->|"read/publish event"| Broker["Event relay / Message broker"]
    Broker -->|"event"| Worker["Deployable: notification-worker"]
    Worker -->|"SMTP / provider API"| Email["Email service"]
```

In this diagram:

- `support-api` and `notification-worker` can have **different** release pipelines and replica counts.
- Both deployables can reuse a domain package or event contract; reusing source **does not mean** they run in the same process.
- Communication over a broker/HTTP is a **runtime boundary and protocol contract**, quite different from an in-memory method call.
- A worker can still have its own **use cases, inbound adapters, outbound adapters, and composition root**.

This example only illustrates placement possibilities. Implementing an outbox properly requires saving the ticket and outbox record in one transaction; relays can redeliver events, so the worker must handle **idempotency** or deduplication. Never assume splitting a service automatically grants exactly-once delivery.

Deciding to add email notifications is a **business requirement change**; moving the worker from in-process to a separately deployed process (preserving contracts and guarantees) is a **deployment topology change**.

### 5.3. The same layer or module can appear in multiple deployables

| Code piece | Logical role | Source module (example) | Deployable containing code |
| --- | --- | --- | --- |
| `Ticket` | Domain/entity | `ticket-domain` | `support-api`; can be reused in worker if genuinely needed |
| `CreateTicket` | Application/use case | `ticket-application` | `support-api` |
| `CreateTicketController` | Inbound adapter | `ticket-http-adapter` | `support-api` |
| `PostgresTicketRepository` | Outbound adapter | `ticket-sql-adapter` | `support-api` |
| `SendAcknowledgement` | Application/use case | `notification-application` | `notification-worker` |
| `SmtpEmailSender` | Outbound adapter | `notification-smtp-adapter` | `notification-worker` |

**A 1-to-1 mapping is not required.** One source module can be linked/packaged into two applications; one deployable can include multiple source modules; and multiple distinct modules can belong to the same logical layer.

Reusing an entity package across services also carries trade-offs: versions and schema changes can couple teams' release schedules. When services need to evolve independently, distinguish **internal domain models** from **network data contracts**, avoiding deep sharing of entities and persistence schemas.

## 6. One business flow, three kinds of boundaries in code

To see this clearly, examine `POST /tickets` with a sample payload:

```http
POST /tickets
Content-Type: application/json

{
  "subject": "Cannot open lesson content",
  "description": "Learner gets an error when opening the video."
}
```

Assume the system reads `requesterId` from an authenticated session, rather than accepting an arbitrary client-supplied string as user identity.

### 6.1. Domain entity: pure business rules

```ts
// packages/ticket-domain/Ticket.ts
export class InvalidTicket extends Error {}

export class Ticket {
  private constructor(
    readonly id: string,
    readonly requesterId: string,
    readonly subject: string,
    readonly description: string,
    readonly status: "OPEN"
  ) {}

  static open(
    id: string,
    requesterId: string,
    subject: string,
    description: string
  ): Ticket {
    const title = subject.trim();
    if (!id.trim() || !requesterId.trim() ||
        title.length === 0 || title.length > 120 ||
        description.trim().length === 0) {
      throw new InvalidTicket("INVALID_TICKET");
    }

    return new Ticket(id, requesterId, title, description.trim(), "OPEN");
  }
}
```

`Ticket` imports no Express, Prisma, HTTP request, connection pool, or DI container. This class belongs to the **domain layer**, regardless of whether it is packaged standalone or built together with the API.

### 6.2. Application: ports and use case define what must happen

```ts
// packages/ticket-application/ports.ts
import type { Ticket } from "../ticket-domain/Ticket";

export interface TicketRepository {
  save(ticket: Ticket): Promise<void>;
}

export interface TicketIdGenerator {
  nextId(): string;
}
```

```ts
// packages/ticket-application/CreateTicket.ts
import { Ticket } from "../ticket-domain/Ticket";
import type { TicketRepository, TicketIdGenerator } from "./ports";

export type CreateTicketCommand = Readonly<{
  requesterId: string;
  subject: string;
  description: string;
}>;

export type CreateTicketResult = Readonly<{
  ticketId: string;
  status: "OPEN";
}>;

export interface CreateTicketInput {
  execute(command: CreateTicketCommand): Promise<CreateTicketResult>;
}

export class CreateTicket implements CreateTicketInput {
  constructor(
    private readonly tickets: TicketRepository,
    private readonly ids: TicketIdGenerator
  ) {}

  async execute(command: CreateTicketCommand): Promise<CreateTicketResult> {
    const ticket = Ticket.open(
      this.ids.nextId(),
      command.requesterId,
      command.subject,
      command.description
    );

    await this.tickets.save(ticket);
    return { ticketId: ticket.id, status: ticket.status };
  }
}
```

This is an **application logical layer responsibility**: orchestrating entity creation and persistence. On the **source module axis**, `ticket-application` depends only on `ticket-domain` and its own ports. On the **deployment axis**, the use case can run inside a single backend or in a separate service if the team has valid operational reasons.

### 6.3. Adapters: implement a port and translate technologies

```ts
// packages/ticket-sql-adapter/PostgresTicketRepository.ts
import type { Ticket } from "../ticket-domain/Ticket";
import type { TicketRepository } from "../ticket-application/ports";

type DbClient = {
  insert(table: string, row: Record<string, string>): Promise<void>;
};

export class PostgresTicketRepository implements TicketRepository {
  constructor(private readonly db: DbClient) {}

  async save(ticket: Ticket): Promise<void> {
    await this.db.insert("support_tickets", {
      id: ticket.id,
      requester_id: ticket.requesterId,
      subject: ticket.subject,
      description: ticket.description,
      status: ticket.status
    });
  }
}
```

`DbClient` is an illustrative SQL client interface in the adapter layer; this is **not specific PostgreSQL driver syntax**. In a real implementation, the adapter handles mapping, transactions, and appropriate infrastructure error translation. Entities and use cases know nothing of the `support_tickets` table or `requester_id` column.

In the HTTP adapter (minimal example):

```ts
// packages/ticket-http-adapter/createTicketRoute.ts
import type { CreateTicketInput } from "../ticket-application/CreateTicket";

export function createTicketRoute(useCase: CreateTicketInput) {
  return async (req: HttpRequest, res: HttpResponse) => {
    try {
      const command = parseAndValidateCreateTicket(req);
      // command.requesterId comes from authenticated principal
      const result = await useCase.execute(command);
      res.status(201).json({
        ticket_id: result.ticketId,
        status: result.status
      });
    } catch (error) {
      const response = mapTicketErrorToHttp(error);
      res.status(response.statusCode).json(response.body);
    }
  };
}
```

`HttpRequest`, `HttpResponse`, `parseAndValidateCreateTicket`, and `mapTicketErrorToHttp` are protocol-adapter components whose implementations are omitted to focus on responsibilities. They never enter entity types or port signatures. For malformed commands, the controller returns `400`; for `InvalidTicket`, it may return `422`; database errors must be mapped appropriately without leaking SQL or stack traces to clients.

### 6.4. Composition root: where deployable wiring is decided

```ts
// apps/support-api/main.ts — bootstrap example
import { CreateTicket } from "../../packages/ticket-application/CreateTicket";
import type { CreateTicketInput } from "../../packages/ticket-application/CreateTicket";
import type { TicketRepository } from "../../packages/ticket-application/ports";
import { PostgresTicketRepository } from "../../packages/ticket-sql-adapter/PostgresTicketRepository";
import { createTicketRoute } from "../../packages/ticket-http-adapter/createTicketRoute";

// db, server, generateUuid are initialized at bootstrap.
const repository: TicketRepository = new PostgresTicketRepository(db);
const useCase: CreateTicketInput = new CreateTicket(repository, {
  nextId: () => generateUuid()
});

server.post("/tickets", createTicketRoute(useCase));
```

Import paths are illustrative; in a real monorepo, packages can be imported via package names and `exports` instead of relative paths.

**The composition root knows concrete implementations**, because it sits at the outer boundary and is tasked with wiring. Switching from one SQL driver to another typically impacts only the adapter/bootstrap as long as the port preserves semantics.

### 6.5. Distinguishing three types of change

| Change | Primary axis of change | Expected impacted parts |
| --- | --- | --- |
| "Tickets cannot be created without a subject" | **Logical policy** | Domain, domain unit tests |
| "Creating a ticket must assign an agent by priority" | **Use case / policy** | Application, potentially new ports and adapters |
| "Extract `ticket-domain` into its own npm package" | **Source module** | Import paths, package references, build and CI |
| "Swap PostgreSQL for another storage engine" | **Technology adapter** | Outbound adapter, bootstrap, and contract tests |
| "Run 4 API replicas instead of 2" | **Deployment / operations** | Deployment config, resources; no logic edits needed |
| "Move email worker to an independently deployed service" | **Deployment**, potentially affecting communication design | Bootstrap, runtime topology, message adapters, delivery semantics |
| "Replace an in-process call with HTTP between two services" | **Runtime boundary and protocol** | Remote client adapter, server adapter, contract, timeout/retry/idempotency |

Notably, **changing deployment topology can force code changes at communication boundaries**. You cannot just "tweak Docker Compose" when moving from an in-process call to RPC: serialization, authentication, timeouts, contract versioning, and network failures must be handled. Clean Architecture concentrates those changes at adapters and boundaries, but does not erase distribution costs.

## 7. How to tell apart two diagrams people often mix up

### 7.1. Source-code dependency graph

```mermaid
flowchart LR
    Usecase["CreateTicket"]
    Port["TicketRepository (port)"]
    PgAdapter["PostgresTicketRepository"]
    Init["main.ts (composition root)"]

    Usecase -->|"import type"| Port
    PgAdapter -->|"implements / import type"| Port
    Init -->|"instantiates"| Usecase
    Init -->|"instantiates"| PgAdapter
```

**There is no `CreateTicket → PostgresTicketRepository` edge** in the import graph. Runtime execution can invoke the adapter via polymorphism, yet the Dependency Rule holds: the adapter depends inward on application's abstraction.

### 7.2. Runtime call diagram

```mermaid
sequenceDiagram
    autonumber
    actor User as Learner
    participant HTTP as HTTP Controller
    participant UC as CreateTicket
    participant Entity as Ticket
    participant DBAdapter as PostgresTicketRepository
    participant DB as PostgreSQL

    User->>HTTP: POST /tickets
    HTTP->>UC: execute(command)
    UC->>Entity: Ticket.open(...)
    Entity-->>UC: Valid Ticket
    UC->>DBAdapter: TicketRepository.save(ticket)
    DBAdapter->>DB: INSERT
    DB-->>DBAdapter: Success
    DBAdapter-->>UC: Promise<void> resolved
    UC-->>HTTP: CreateTicketResult
    HTTP-->>User: 201 + ticket_id
```

Here arrows depict **runtime calls and responses**, not `import` statements. Controller, use case, and repository adapter can all run **inside the same process** of `support-api`. The adapter → PostgreSQL arrow crosses the DB protocol because the DB is an external process; that does not require splitting the use case from the controller into a separate service.

### 7.3. Packaging-into-deployable diagram

```mermaid
flowchart LR
    subgraph Source["Source modules"]
      TD["ticket-domain"]
      TA["ticket-application"]
      TH["ticket-http-adapter"]
      TS["ticket-sql-adapter"]
    end
    subgraph Runtime["Deployed artifact"]
      AP["support-api"]
    end
    TD -.->|"packaged into"| AP
    TA -.->|"packaged into"| AP
    TH -.->|"packaged into"| AP
    TS -.->|"packaged into"| AP
```

Dashed arrows here mean **packaged into artifact**, not imports or HTTP calls. Whenever reading a diagram, **check the arrow legend** before concluding whether an architecture obeys the Dependency Rule.

## 8. Modular monolith vs. microservices: related yet distinct criteria

| Criterion | Modular monolith | Microservices |
| --- | --- | --- |
| Source organization | Multiple modules with clear boundaries | Each service typically has internal modules; monorepos are also possible |
| Primary deployables | Usually one deployable for the main application | Multiple independently releasable deployables |
| Inter-part communication | Mostly in-process calls, optionally in-process events | HTTP/gRPC/messages, serialization, and network failures |
| Data / transactions | Can share database transactions if design allows | Cross-service workflows require coordination, events, and consistency strategies |
| Operations | Relatively simple build/release/observability | Must manage service discovery, observability, retries, protocol security, and version compatibility |
| Clean Architecture | Fully applicable | Must be applied **inside each service** to keep policies infrastructure-independent |
| Risks | Modules gradually entangle if wrong imports aren't blocked | Premature distribution adds latency, API/schema coupling, and operational overhead |

Microservices are **not the next layer** of Clean Architecture. A microservice can have its own entities, use cases, adapters, infrastructure, and composition root. A modular monolith can equally maintain clean layers and meet system requirements.

A goal more important than service count is **independent change**. If two teams must deploy multiple services together due to a shared DB model, having many deployables has not delivered true autonomy. Conversely, a monolith with strong source boundaries sometimes maintains steadier development velocity than tightly coupled services.

### When should you consider splitting deployables?

Consider it when concrete requirements arise, such as:

- One capability needs markedly different **resource scaling** under load (e.g., bulk email sending vs. fast HTTP handling).
- Parts with low coupling require **independent release/rollback**.
- Fault isolation or distinct runtime requirements are needed (e.g., CPU-heavy work in a worker).
- Teams have clear business ownership, explicit communication contracts, and operational capacity.
- Network cost, data consistency, version compatibility, and observability have been accounted for.

These are **deployment design** criteria, not rules automatically triggered by entity or use-case count.

## 9. Common misconceptions

| Misconception | Why it is wrong | Proper assessment |
| --- | --- | --- |
| "The four Clean Architecture circles are four microservices." | Circles represent policy levels and dependencies; microservices are runtime/release boundaries. | One service can contain all four kinds of responsibility. |
| "Every folder is a layer, so the code is already clean." | Folders do not block inverted imports, hidden coupling, or DTO leakage. | Inspect the dependency graph, import rules, and responsibilities. |
| "A class named Repository belongs to the domain." | Repository implementations are typically adapters, while ports belong to application/domain by need. | Distinguish who owns the interface from where the implementation lives. |
| "Moving the DB to its own container makes business logic DB-independent." | Domain/application can still contain SQL or ORM dependencies. | Try swapping the storage adapter without editing business rules. |
| "Sharing libraries between services always increases independence." | Shared packages can lock versions or leak domain models across the network. | Share stable contracts intentionally; avoid casually sharing internal implementations. |
| "Service-to-service HTTP calls automatically invert dependencies." | The use case might still import an HTTP SDK and know external URLs and JSON. | Put the port in application; keep the HTTP client in an outbound adapter. |
| "One layer cannot contain multiple modules." | Layer and module are two different axes of classification. | Multiple feature-based domain/application packages are completely valid. |
| "One package cannot be used in two services." | A source package can be bundled into multiple artifacts. | Evaluate release/version coupling and contract compatibility. |
| "Composition root is also domain because it instantiates entities." | Composition root is an outer mechanism deciding wiring. | Domain does not depend on DI config or frameworks. |

## 10. Verifying along each axis

To avoid judging architecture by folder names or deployment diagrams alone, verify each axis separately.

### 10.1. Testing logical policies

- Unit test `Ticket.open`: reject blank subject, reject over 120 chars, create valid ticket with `OPEN` status.
- Unit test `CreateTicket` with fake `TicketRepository` and fake `TicketIdGenerator`: save a valid ticket; if the repository throws, do not report success.
- None of these tests require an HTTP server or PostgreSQL.

A concise example:

```ts
const written: Ticket[] = [];
const fakeRepo: TicketRepository = {
  save: async (ticket) => { written.push(ticket); }
};
const fakeIds: TicketIdGenerator = {
  nextId: () => "ticket-001"
};

const result = await new CreateTicket(fakeRepo, fakeIds).execute({
  requesterId: "learner-42",
  subject: "Cannot open content",
  description: "Video page shows an error."
});

// Expected: result.ticketId === "ticket-001"
// Expected: result.status === "OPEN"
// Expected: written.length === 1
```

### 10.2. Checking source module boundaries

Use linters, dependency graphs, or package constraint tools in CI to block inverted imports:

| From module | Allowed dependencies in example | Dependencies to block |
| --- | --- | --- |
| `ticket-domain` | Pure business code and truly neutral shared libraries | `ticket-application`, HTTP adapter, SQL adapter, bootstrap |
| `ticket-application` | `ticket-domain`, application-owned ports | SQL drivers, Express/Fastify, `PostgresTicketRepository` |
| `ticket-http-adapter` | Input ports and application DTOs | Bootstrap, direct ORM control |
| `ticket-sql-adapter` | Output ports, domain, SQL drivers | Bootstrap, HTTP controllers |
| `support-api` bootstrap | Application, adapters, frameworks | Do not apply inner-layer restrictions here since this is the wiring point |

Check direct imports, path aliases, barrel re-exports, and dependency cycles. In TypeScript, `import type` still creates a declaration/source-level dependency even though it is erased at runtime.

### 10.3. Checking deployment units

- List which artifacts are built and released **independently**; distinguish artifacts from replica counts.
- Verify which processes consume CPU/memory, which connections cross the network, and who owns each data resource.
- Verify service contracts over HTTP/messages, timeouts, retries, logs/traces, and version compatibility.
- If a worker is split out, test duplicate deliveries, worker restarts, and temporary broker outages.
- Verify rollback paths when one service deploys a new schema/event version while another has not updated yet.

Do not use domain unit tests to conclude the system handles failover, nor count containers to conclude imports obey the Dependency Rule. **Each axis needs its own evidence.**

## 11. Practice exercises: drawing three diagrams for one system

### Exercise 1 — Classification

Given four items: `Ticket.open`, `ticket-application`, `support-api`, `PostgreSQL`. State which axis each belongs to and why an item can be discussed on multiple axes. Hint: `Ticket.open` is domain logic; `ticket-application` is a source package containing use cases; `support-api` is a deployable; PostgreSQL is an out-of-process runtime resource.

### Exercise 2 — Identifying inverted dependencies

What does the following snippet violate?

```ts
// packages/ticket-application/CreateTicket.ts
import { PostgresTicketRepository } from "../ticket-sql-adapter/PostgresTicketRepository";

const repo = new PostgresTicketRepository(db);
```

Design a `TicketRepository` port, move instantiation to the composition root, and redraw the import graph. Does moving `ticket-sql-adapter` into a separate container automatically fix this import violation? Why or why not?

### Exercise 3 — Extracting a notification worker

Initially emails are processed inside the API process. Describe what **actually** has to change when moving email sending to an independent `notification-worker`: bootstrap, message adapters, outbox/relay, inter-component authentication, and deduplication. Which parts of the `Ticket` entity can stay unchanged? For the new requirement "send email only when ticket creation succeeds," explain the consistency constraint to protect.

### Exercise 4 — Choosing module granularity

A two-developer team building a backend with three use cases wants to create 20 packages and eight microservices to "follow Clean Architecture." Propose a leaner starting point and state the conditions under which splitting further brings real value.

### Exercise 5 — Quick-check questions

1. **Can a single-deployable app follow Clean Architecture?** Yes: multiple logical layers and source modules can live in one deployable.
2. **Does splitting code into many npm packages automatically create microservices?** No: packages are code units; microservices have separate runtime/release lifecycles and communication contracts.
3. **Can two services import the same domain package?** Technically yes; weigh version coupling and business model ownership.
4. **Does a use case calling a repository at runtime violate the Dependency Rule?** No, provided the use case source depends on an inner port implemented by an adapter injected at bootstrap.
5. **Switching PostgreSQL to MongoDB changes which layer?** Primarily infrastructure adapters and bootstrap. If repository consistency/contracts must change, the application may be affected and require design review.
6. **Does a deployable containing multiple layers lack separation of concerns?** No. Layering separates responsibilities and dependencies; splitting deployables is a release/operational decision.

## 12. Decision checklist for system design

When evaluating a new feature, answer in sequence:

1. **Where does the policy belong?** Durable rules in entities/domain; request orchestration in application; protocol/driver mapping in adapters.
2. **Which source module owns the contract?** Place ports and neutral DTOs on the use case side that needs them; restrict external imports into inner layers.
3. **How are boundaries enforced?** Use package exports/project references, CI import rules, and isolated tests.
4. **How many deployables are needed?** Start from genuine release/scaling/isolation requirements; weigh network, state, observability, and rollback costs.
5. **Where is each change tested?** Domain/use-case unit tests for policy; integration/contract tests for adapters; deployment and failure tests for runtime.
6. **Are arrows being confused?** Label every diagram explicitly as import dependency, runtime call, data flow, or packaging relationship.

**Conclusion:** Logical layers describe **responsibilities and the Dependency Rule**; source modules describe **code, import, and build boundaries**; deployment units describe **release, process, and operational boundaries**. The three axes relate to one another without a 1-to-1 mapping. Understanding the distinction keeps business policies independent of frameworks and databases, informs manageable module structures, and ensures distribution is adopted only when operational benefits are clear.
