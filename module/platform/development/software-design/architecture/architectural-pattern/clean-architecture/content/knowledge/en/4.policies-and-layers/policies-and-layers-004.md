# Responsibilities of the Interface Adapter Layer: Data and Protocol Translation

## 1. Why does Clean Architecture need an interface adapter layer?

In Clean Architecture, **business policies** sit in inner circles such as entities and use cases, whereas web frameworks, databases, SDKs, and external systems are details in the outer circle. The **Dependency Rule** stipulates that outer source code may depend on inner layers, while inner source code must know nothing about outer details.

The challenge is that real-world data flows across diverse protocols and formats: JSON over HTTP, relational rows in SQL, messages from a broker, ORM-generated objects, or third-party payloads. The **interface adapter layer** is responsible for **translating data and protocols between those external worlds and the models used by business policies**.

For example, an HTTP controller reads route parameters and authenticated identity to construct an input command for a use case. A persistence adapter maps the database's `learner_id` column to the entity's `learnerId` property. In the reverse direction, a presenter converts a use case output into JSON or a screen-ready ViewModel.

After this lesson, learners will be able to:

- Identify work belonging to **interface adapters** and distinguish it from entities, use cases, and frameworks/drivers.
- Design transformations across **HTTP request/response**, **use case input/output**, **business entities/DTOs**, and **storage records**.
- Uphold the Dependency Rule through input boundaries, output boundaries, and outbound ports owned by the core.
- Handle validation, errors, sensitive data, and protocol evolution without leaking business rules into controllers or ORMs.
- Test mappers/adapters and business policies separately at the right boundaries.

## 2. Position and responsibilities of interface adapters

In a typical Clean Architecture layering:

| Layer | Primary question | Example responsibilities |
| --- | --- | --- |
| **Entities / domain policies** | What must always be true in the business? | Course completion criteria, state invariants, score calculations |
| **Use cases / application policies** | Through what steps does a business task proceed? | Read data via ports, apply policies, save, produce output |
| **Interface adapters** | How is data converted between external systems and use case models? | HTTP controllers, presenters, SQL repository adapters, gateway adapters |
| **Frameworks & drivers** | What technology executes request intake, storage, and messaging? | HTTP server, database driver, ORM, SDK, message broker |

The adapter layer generally has two groups:

1. **Inbound adapters** bring external requests into the core: REST/GraphQL controllers, CLI handlers, message consumers, job handlers. They parse incoming protocols, validate structure, build an **input command**, and invoke the use case.
2. **Outbound adapters** fulfill outward needs defined by the core: database repositories, REST clients, email gateways, event publishers. They implement core **ports** and translate between domain types and external data/SDK types.

Additionally, a **presenter** is a specialized adapter that converts business output into a ViewModel or response for a specific interface. Not every application needs a separate presenter class; a controller may map simple output DTOs directly.

~~~mermaid
flowchart LR
    Client["HTTP / CLI / Message"] --> Inbound["Inbound adapter<br/>Controller / Consumer"]
    Inbound -->|"Input command"| UC["Use case<br/>Application policy"]
    UC -->|"Entity / Domain policy"| Domain["Entity"]
    UC -->|"Calls via port"| Port["Outbound port<br/>Interface in core"]
    DBAdapter["Outbound adapter<br/>Repository / Gateway"] -.->|"implements port"| Port
    DBAdapter <--> Driver["DB / SDK / Broker"]
    UC -->|"Output DTO"| Presenter["Presenter / Response mapper"]
    Presenter --> Client
~~~

In the diagram, arrows pointing to the port represent **source-level contracts**. At runtime, the use case invokes methods on the adapter injected through the port. This allows bidirectional data flow while core code imports no HTTP framework, ORM, or SDK.

### Adapters are translators, not policy decision-makers

An adapter can know **how** to read `req.params.id`, parse JSON, query the `completions` table, and rename columns. Yet the rule "final score must be at least 80/100 to confirm completion" must reside in an entity/domain policy or use case.

A helpful litmus test: if you switch from HTTP to CLI or from PostgreSQL to another database, **should the business policy have to change?** If yes, the data translation boundary has likely not been separated properly.

## 3. Four common types of translation

| Boundary | Adapter input | Adapter output | What must NOT leak across |
| --- | --- | --- | --- |
| **Inbound request → input command** | Route params, query, JSON body, authenticated actor info | DTO/command understood by the use case | Express `Request`, irrelevant HTTP headers |
| **Output DTO → response/ViewModel** | Result or error from the use case | HTTP status, JSON, GraphQL fields, CLI text | Re-deciding business conditions |
| **Database row ↔ entity/application model** | Column types, DB enums, `snake_case`, nulls, driver-specific types | Entity or model agreed with the core | ORM models, `ResultSet`, `PrismaPromise` |
| **Core port ↔ external service** | Calls phrased in business language | API request/response, topic/event, third-party error codes | URLs, tokens, SDK retry policies in port signatures |

Translation can include field renaming, type parsing, unit conversion, date/time normalization, enforcing required fields, separating display fields from domain data, or error mapping. However, **do not sneak a business acceptance/rejection rule into a mapper**.

Specifically:

- **Structural validation** such as missing path parameters, malformed JSON, or unparseable values typically happens in the inbound adapter. If a constraint is mandatory across all callers, the use case/domain should also protect critical invariants.
- **Business validation** such as minimum scores, allowed states, limits, and ownership permissions belong to policy. The adapter only maps the outcome to a protocol response.
- **Authentication** verifies identity at the interface/infrastructure boundary; **resource- or business-level authorization** must be enforced where full policy context exists. Never trust a client-declared `learnerId` in a body when an authenticated principal is available.

## 4. End-to-end example: confirming course completion

Suppose a learning platform exposes an endpoint:

~~~http
POST /completions/cmp-17/confirm
Authorization: Bearer <access-token>
~~~

The system has a progress record containing ID, learner, final score, and state. The rule is that **only the learner who owns the record** may confirm completion; the record must be in the `in_progress` state, and the score must be an integer from 0 to 100 and **at least 80**. When valid, the state is saved as `completed`.

Over HTTP, success returns JSON using `snake_case`:

~~~json
{
  "completion_id": "cmp-17",
  "status": "completed"
}
~~~

In the database, the table may use columns `id`, `learner_id`, `final_score`, `state`. Yet the use case knows only the `Completion` model with properties `id`, `learnerId`, `score`, `state`. The naming and format differences are the adapter's responsibility.

### 4.1. Core: domain policy and use case unaware of protocols

Illustrative file **src/core/confirm-completion.ts**:

~~~ts
export type Completion = Readonly<{
  id: string;
  learnerId: string;
  score: number;
  state: "in_progress" | "completed";
}>;

export type ConfirmCommand = Readonly<{
  completionId: string;
  actorLearnerId: string;
}>;

export type ConfirmOutput = Readonly<{
  completionId: string;
  state: "completed";
}>;

export class UseCaseError extends Error {
  constructor(public readonly code: string) {
    super(code);
  }
}

// Domain policy: input data -> next state; performs no I/O.
export function confirmByPolicy(
  completion: Completion,
  actorLearnerId: string,
): Completion {
  if (completion.learnerId !== actorLearnerId) {
    throw new UseCaseError("NOT_OWNER");
  }
  if (completion.state !== "in_progress") {
    throw new UseCaseError("INVALID_STATE");
  }
  if (!Number.isInteger(completion.score) ||
      completion.score < 0 || completion.score > 100) {
    throw new UseCaseError("INVALID_SCORE");
  }
  if (completion.score < 80) {
    throw new UseCaseError("SCORE_TOO_LOW");
  }

  return { ...completion, state: "completed" };
}

// Interface owned by the core: outer adapters implement it.
export interface CompletionRepository {
  getById(id: string): Promise<Completion | null>;
  save(completion: Completion): Promise<void>;
}

export class ConfirmCompletion {
  constructor(private readonly completions: CompletionRepository) {}

  async execute(command: ConfirmCommand): Promise<ConfirmOutput> {
    const completion = await this.completions.getById(
      command.completionId,
    );
    if (!completion) {
      throw new UseCaseError("NOT_FOUND");
    }

    const changed = confirmByPolicy(
      completion,
      command.actorLearnerId,
    );
    await this.completions.save(changed);

    return { completionId: changed.id, state: changed.state };
  }
}
~~~

The core contains no `req`, `res`, SQL, JSON, or driver types. **ConfirmCommand** expresses the intent "confirm this record with the actor's identity." **ConfirmOutput** expresses the business outcome with no HTTP codes. `CompletionRepository` is an outbound port defined by the core; it states only that the use case needs to read and save a `Completion`.

### 4.2. Inbound adapter: HTTP controller converts request to command

Illustrative file **src/adapters/http/confirm-completion-controller.ts**:

~~~ts
import {
  ConfirmCompletion,
  UseCaseError,
} from "../../core/confirm-completion";

// Protocol data shape lives entirely in the adapter.
type HttpRequest = Readonly<{
  params: Readonly<{ id?: string }>;
  // Provided by trusted authentication middleware.
  principal?: Readonly<{ learnerId: string }>;
}>;

type HttpResponse = Readonly<{
  status: number;
  body: Record<string, string>;
}>;

function mapBusinessError(code: string): HttpResponse {
  switch (code) {
    case "NOT_FOUND":
      return { status: 404, body: { error: "COMPLETION_NOT_FOUND" } };
    case "NOT_OWNER":
      return { status: 403, body: { error: "FORBIDDEN" } };
    case "INVALID_STATE":
    case "SCORE_TOO_LOW":
      return { status: 409, body: { error: code } };
    case "INVALID_SCORE":
      return { status: 422, body: { error: code } };
    default:
      return { status: 500, body: { error: "INTERNAL_ERROR" } };
  }
}

export class ConfirmCompletionHttpController {
  constructor(private readonly useCase: ConfirmCompletion) {}

  async handle(request: HttpRequest): Promise<HttpResponse> {
    if (!request.principal?.learnerId) {
      return { status: 401, body: { error: "UNAUTHENTICATED" } };
    }

    const completionId = request.params.id?.trim();
    if (!completionId) {
      return { status: 400, body: { error: "MISSING_COMPLETION_ID" } };
    }

    try {
      const output = await this.useCase.execute({
        completionId,
        actorLearnerId: request.principal.learnerId,
      });
      return {
        status: 200,
        body: {
          completion_id: output.completionId,
          status: output.state,
        },
      };
    } catch (error) {
      if (error instanceof UseCaseError) {
        return mapBusinessError(error.code);
      }
      // Technical errors must be logged at an appropriate boundary,
      // without exposing SQL details or stack traces to callers.
      return { status: 500, body: { error: "INTERNAL_ERROR" } };
    }
  }
}
~~~

The controller performs only the work of a **translator**:

1. Reads input from the HTTP protocol and validates minimal structure.
2. Takes identity from authenticated middleware; does not pull a self-declared `actorLearnerId` from the request body.
3. Builds `ConfirmCommand` and invokes the use case.
4. Converts `ConfirmOutput` into JSON with `completion_id`, and maps business errors into appropriate HTTP status codes.

**Do not place** `score >= 80` inside the controller. A CLI command or message consumer must obey the same rule; if it lived in the HTTP adapter, other entry points could bypass it.

This controller is framework-neutral for illustration. With Express, Fastify, or Spring, a thin handler receives the framework's request, maps it to `HttpRequest`, and writes `HttpResponse` back to the protocol. In multi-tenant systems, combine principal and tenant context provided by authentication; data access policies must be enforced in the core and/or safe queries rather than relying solely on an HTTP check.

### 4.3. Outbound adapter: converting SQL records to entities

Illustrative file **src/adapters/persistence/sql-completion-repository.ts**:

~~~ts
import type {
  Completion,
  CompletionRepository,
} from "../../core/confirm-completion";

type CompletionRow = Readonly<{
  id: string;
  learner_id: string;
  final_score: number;
  state: string;
}>;

// Minimal API for illustration; real drivers have their own APIs.
export interface SqlClient {
  queryOne(
    sql: string,
    params: readonly unknown[],
  ): Promise<CompletionRow | null>;
  execute(sql: string, params: readonly unknown[]): Promise<void>;
}

function toDomain(row: CompletionRow): Completion {
  if (row.state !== "in_progress" && row.state !== "completed") {
    throw new Error("UNSUPPORTED_DB_STATE");
  }
  return {
    id: row.id,
    learnerId: row.learner_id,
    score: row.final_score,
    state: row.state,
  };
}

export class SqlCompletionRepository implements CompletionRepository {
  constructor(private readonly db: SqlClient) {}

  async getById(id: string): Promise<Completion | null> {
    const row = await this.db.queryOne(
      "SELECT id, learner_id, final_score, state " +
        "FROM completions WHERE id = ?",
      [id],
    );
    return row ? toDomain(row) : null;
  }

  async save(completion: Completion): Promise<void> {
    await this.db.execute(
      "UPDATE completions SET state = ? WHERE id = ?",
      [completion.state, completion.id],
    );
  }
}
~~~

Here, `SqlCompletionRepository` knows SQL syntax, table names, and column names, yet returns only **Completion** to the use case. Every reference to `CompletionRepository` points **from the adapter into the core**. `toDomain` rejects unknown state values rather than silently treating any other value as `in_progress`.

**Example limitations:** Placeholder syntax `?` depends on the driver; PostgreSQL may require `$1`, `$2`. The example uses a hypothetical `SqlClient` without connection management, transactions, access control, or database error handling. A production version also needs a **conditional update** strategy (`WHERE state = 'in_progress'` and checking affected row count or version) if concurrent requests are possible; `getById` followed by `save` alone risks state races. Port contracts must expand to match real business guarantees.

### 4.4. Composition root wires adapters into the use case

Illustrative file **src/bootstrap/main.ts**:

~~~ts
// Pseudocode: sqlClient and httpRouter are initialized by the outer layer.
const repository = new SqlCompletionRepository(sqlClient);
const useCase = new ConfirmCompletion(repository);
const controller = new ConfirmCompletionHttpController(useCase);

httpRouter.post("/completions/:id/confirm", async (req, res) => {
  // req.principal comes from authentication middleware.
  const result = await controller.handle({
    params: { id: req.params.id },
    principal: req.principal,
  });

  res.status(result.status).json(result.body);
});
~~~

The **composition root** is permitted to know the controller, repository, and use case to assemble the dependency graph. The core still imports only its own types and interfaces. `SqlCompletionRepository` can be swapped for another storage adapter without changing the completion confirmation rules.

## 5. Input/output translation: where does each decision belong?

Consider an HTTP request containing `/completions/cmp-17/confirm`. Several distinct checks may arise:

| Condition | Appropriate location | Rationale |
| --- | --- | --- |
| URL `:id` parameter is missing or blank | Inbound adapter | Request shape error |
| Token is invalid or fails authentication | Auth middleware / interface layer | Protocol identity verification |
| Actor is not the record owner | Domain/use case with full business data | Must protect HTTP, CLI, and background tasks |
| `finalScore < 80` | Domain policy | Course completion rule |
| State does not match database enum | Outbound adapter during mapping | Schema/data-source compatibility error |
| Deciding to return HTTP `409` for `SCORE_TOO_LOW` | Presenter / HTTP adapter | Error-to-protocol mapping policy |
| Renaming `completionId` to `completion_id` | Presenter / HTTP adapter | Client-facing response formatting |

**Practical issue:** if the input also carries a client-sent `score` field, the controller may parse it as a valid number, yet the use case must still determine whether the client **is authorized to supply a score**. In this example, the score is read from the repository; the user cannot override their score in a confirmation request.

### 5.1. DTOs should remain stable according to each side's needs

You do not necessarily have to reuse one type across HTTP, database, and domain. Each contract serves a different reason to change:

~~~text
HTTP request            Input command          Domain entity
URL :id         -->     completionId   -->     Completion.id
auth principal  -->     actorLearnerId -->     Completion.learnerId

Database row            Domain entity           Output DTO       HTTP JSON
learner_id      -->     learnerId
final_score     -->     score
state           -->     state        -->        state       -->   status
id              -->     id           -->        completionId--> completion_id
~~~

An entity should not carry JSON annotations, SQL column names, or HTTP status types just to convenience an adapter. Conversely, do not invent extra DTOs for every trivial assignment in a small project when both sides share a clear contract. The goal is to **prevent fast-changing outer details from polluting more stable inner policies**.

### 5.2. Data translation must preserve semantics

Seemingly simple conversions can distort business meaning:

- **Money:** if an API sends money as a decimal string, convert to the smallest integer unit or an appropriate decimal type; never compute sensitive money with unchecked floating-point `number` arithmetic.
- **Time:** make timezones, business calendars, and deadline meanings explicit. Converting timezone-aware `timestamp` values to `Date` or local dates must be defined consistently.
- **State:** map enums explicitly with validation; an unfamiliar state in the DB must never silently turn into a benign default state.
- **Empty values:** distinguish omitted fields, `null`, empty strings, and default values. Do not interpret them identically unless the contract specifies so.
- **Identifiers:** public IDs, internal IDs, and tenant scopes may differ; adapters must handle them safely without silently dropping access filters.
- **Normalization:** parse strings/numbers/emails at the boundary; however, policies for uniqueness, permissions, and validity must still be enforced reliably.

For incoming data from external systems, mappers should fail loudly when data cannot be translated reliably. Silently dropping fields or mis-casting types hides compatibility bugs that become harder to diagnose as the system grows.

## 6. Error and protocol mapping

A use case may return a value or throw an error carrying a business code. The adapter decides **how to present** that code in a specific protocol:

| Situation | Core representation | HTTP adapter | CLI / message adapter |
| --- | --- | --- | --- |
| Not found | `NOT_FOUND` | 404 | Not-found message / failure result |
| Ineligible for completion | `SCORE_TOO_LOW` | 409 (per example contract) | Corresponding business message |
| No permission on record | `NOT_OWNER` | 403 or 404 depending on anti-enumeration policy | Reject operation |
| Invalid domain data | `INVALID_SCORE` | 422 | Report invalid data |
| DB timeout or connection loss | Technical error / infra error contract | 500/503 with controlled logging | Retry / dead-letter per resilience policy |

**HTTP status codes are HTTP contract decisions**, not mandatory names for business rules. Different services may choose different mappings; what matters is consistency and documentation for clients.

Never return raw SQL errors, stack traces, secrets, or SDK exceptions directly to users. Adapters may translate expected infrastructure errors into intentional application errors; unrecognized errors must be logged/traced according to operational policy. Avoid `catch` blocks that pretend success, as that conceals failed persistence or delivery.

## 7. Testing interface adapters at the right boundaries

Separating layers lets you apply distinct test styles rather than spinning up an HTTP server and real database for every rule:

1. **Domain/use-case tests with fake ports:** verify score conditions, ownership, state transitions, and save calls. No server or SQL needed.
2. **Inbound adapter tests:** mock/stub the use case to verify request parsing, command construction, and output/error mapping to HTTP status and JSON.
3. **Outbound adapter mapping tests:** use a fake SQL client or driver stub to verify column translation, null handling, and query parameters.
4. **Integration/contract tests:** run the adapter against a realistic database/SDK to verify queries, schemas, transactions, and external protocols.
5. **End-to-end tests:** verify the full path from client to storage when integration confidence is required.

Example **unit test** for the use case using Vitest:

~~~ts
import { describe, expect, it } from "vitest";
import {
  ConfirmCompletion,
  type Completion,
  type CompletionRepository,
} from "../src/core/confirm-completion";

const starting: Completion = {
  id: "cmp-17",
  learnerId: "learner-9",
  score: 85,
  state: "in_progress",
};

class FakeRepository implements CompletionRepository {
  saved: Completion | null = null;

  constructor(private readonly current: Completion | null) {}

  async getById(id: string): Promise<Completion | null> {
    return this.current?.id === id ? { ...this.current } : null;
  }

  async save(completion: Completion): Promise<void> {
    this.saved = { ...completion };
  }
}

describe("ConfirmCompletion", () => {
  it("confirms and saves when eligible", async () => {
    const repo = new FakeRepository(starting);
    const useCase = new ConfirmCompletion(repo);

    await expect(useCase.execute({
      completionId: "cmp-17",
      actorLearnerId: "learner-9",
    })).resolves.toEqual({
      completionId: "cmp-17",
      state: "completed",
    });
    expect(repo.saved?.state).toBe("completed");
  });

  it("does not save if score is below threshold", async () => {
    const repo = new FakeRepository({ ...starting, score: 79 });
    const useCase = new ConfirmCompletion(repo);

    await expect(useCase.execute({
      completionId: "cmp-17",
      actorLearnerId: "learner-9",
    })).rejects.toThrow("SCORE_TOO_LOW");
    expect(repo.saved).toBeNull();
  });

  it("forbids another user from confirming", async () => {
    const repo = new FakeRepository(starting);
    const useCase = new ConfirmCompletion(repo);

    await expect(useCase.execute({
      completionId: "cmp-17",
      actorLearnerId: "learner-other",
    })).rejects.toThrow("NOT_OWNER");
    expect(repo.saved).toBeNull();
  });
});
~~~

Example **mapping test** for the outbound adapter without a real database:

~~~ts
import { expect, it } from "vitest";
import {
  SqlCompletionRepository,
  type SqlClient,
} from "../src/adapters/persistence/sql-completion-repository";

it("maps snake_case row to core entity", async () => {
  const db: SqlClient = {
    async queryOne(_sql, params) {
      expect(params).toEqual(["cmp-17"]);
      return {
        id: "cmp-17",
        learner_id: "learner-9",
        final_score: 85,
        state: "in_progress",
      };
    },
    async execute() {
      throw new Error("Do not call execute in read test");
    },
  };
  const repo = new SqlCompletionRepository(db);

  await expect(repo.getById("cmp-17")).resolves.toEqual({
    id: "cmp-17",
    learnerId: "learner-9",
    score: 85,
    state: "in_progress",
  });
});
~~~

Both examples use Vitest and assume an appropriately configured TypeScript project; the corresponding test files can be run with `npx vitest run`. Use case unit tests protect **policies**; mapping tests protect **translation contracts**. Neither proves SQL syntax or transactions against a real database, so integration tests remain necessary.

Edge cases worth adding for adapters: missing required fields, unknown enums, invalid numeric types, wrong timezones on dates, database errors, incomplete responses, HTTP error codes drifting from contract, and sensitive fields accidentally appearing in JSON.

## 8. Common mistakes when designing adapters

### 8.1. Letting the controller become a use case

A controller checking `score >= 80`, calling the ORM directly, and updating state itself indicates business logic sitting in the outer ring. If a CLI or message consumer is added later, new entry points risk bypassing or duplicating the rule. Keep controllers in the role of **translating input/output**, while business validity decisions belong to the core.

### 8.2. Coupling entities to framework data types

For example, `Completion` containing `Express.Request`, `Prisma.CompletionGetPayload`, or framework-specific serialization annotations. The entity then suffers churn whenever the framework or ORM changes. Convert those types into domain types inside the adapter before crossing the boundary.

### 8.3. Using one "universal DTO" for HTTP, database, and domain

Each side serves a different purpose: the public API needs compatibility, the database needs storage efficiency, and the domain needs invariant protection. Sharing one object means adding a database column can alter public JSON or expose internal fields. Intentionally map contracts that genuinely differ.

### 8.4. Translating data while dropping semantics

For instance, turning `null` into 0, stripping timezones from timestamps, silently coercing an unknown enum to `pending`, or imprecisely parsing money. Mappers need explicit rules and edge-case tests. Unconvertible cases should be rejected cleanly.

### 8.5. Core interfaces that merely mirror an ORM API

A port named `findUnique(args: PrismaArgs)` still ties the core to ORM types. Ports must express **the use case's needs**, such as `getById(id)` or `save(completion)`, while the adapter translates to the tool's syntax.

### 8.6. Assuming an adapter alone solves data consistency

Adapters decouple dependencies, but they do not automatically guarantee atomic updates, locking, idempotency, or delivery semantics. When multiple requests confirm the same record concurrently, transactions and conditional updates must be specified. When transferring data across systems, consider transaction boundaries, outboxes, retries, and duplicate message handling according to business requirements.

## 9. Design and refactoring checklist

When reviewing a controller, presenter, or repository adapter, ask yourself:

- **Does every import point in the right direction?** The core imports no frameworks, SQL drivers, SDKs, or adapter classes; adapters may import core interfaces/entities.
- **Are there business decisions inside the adapter?** Any score, state, permission, or fee condition that other channels must also enforce should move to the appropriate policy.
- **Are input commands and output DTOs protocol-neutral?** No framework request/response objects or external-library-only types.
- **Are mappings explicit and tested?** Especially field names, enums, nulls, numbers, timestamps, units, and sensitive data.
- **Do errors preserve meaning?** Do not leak infrastructure exceptions to clients, do not swallow errors, and keep stable mappings per protocol contract.
- **Does the composition root handle dependency wiring?** Use cases receive ports via constructors rather than instantiating database clients.
- **Are integration risks tested separately?** Real queries, schemas, race conditions, timeouts, and transactions need adapter/system-level tests.

A safe refactoring sequence is: identify **business rules** inside controllers/ORMs → extract into entities/use cases → declare ports for core needs → write mappers and outer adapters → wire in the composition root → test business logic, mapping, and integration at their respective boundaries.

## 10. Applied questions

1. A new REST API needs to rename a response field from `completion_id` to `id`. Should you edit the entity, use case, or HTTP adapter? Why?
2. The system replaces PostgreSQL with another storage service. Which components must be rewritten for `ConfirmCompletion` to behave identically?
3. If the HTTP controller rejects records with a score below 80, while a message consumer calls the use case directly, what risk arises?
4. Why can placing a repository interface inside the `infrastructure` package still violate the Dependency Rule?
5. An adapter converts any unknown database state into `in_progress`. What could go wrong, and what test catches it?

**Hints:** (1) The HTTP adapter, because it is a JSON contract difference; (2) the outbound adapter and composition root, as long as the port preserves semantics; (3) the policy can be bypassed; (4) the core still depends on outer source code if it imports that interface; (5) invalid states get masked, requiring mapping/contract tests and explicit error handling.

## 11. Conclusion

In Clean Architecture, **interface adapters act as translators between external protocols/formats and internal policies**. Inbound adapters build input commands from HTTP, CLI, or messages; outbound adapters implement core-owned ports to talk to databases and services; presenters transform business outputs into interface-appropriate representations.

When translation responsibilities are placed properly, entities and use cases remain unaware of web frameworks, ORMs, database schemas, or SDK details. The **Dependency Rule** is preserved, business rules can be tested independently, and infrastructure changes stay concentrated in adapters and the composition root. Design quality also depends on preserving data semantics, security boundaries, and consistency guarantees throughout translation.
