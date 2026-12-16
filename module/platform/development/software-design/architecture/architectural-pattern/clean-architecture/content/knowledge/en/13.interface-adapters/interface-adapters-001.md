# The Translation Role Between the Outside World and Application Contracts

In Clean Architecture, the **Interface Adapter** layer converts how the outside world **communicates and stores data** into how the application **expresses business policy**, and vice versa. This layer is neither where all business rules are decided, nor simply classes whose names end with `Controller`. Its core responsibility is to **protect application/domain contracts from protocol, presentation, and infrastructure details**.

For example, a client sends an HTTP `POST /offerings/O-17/enrollments` with an `Idempotency-Key` header. The HTTP framework provides the request, headers, principal, route parameters, and JSON body; meanwhile, the `RequestEnrollment` use case only needs to know **who wants to enroll in which course offering, with which request identifier**. An input adapter must translate between those two "languages." On the storage side, the use case needs the ability to "atomically accept an enrollment request and return a business outcome"; an output adapter translates that capability into a transaction, SQL queries, or commands sent to another service. On the response side, a presenter translates the use case result into an HTTP status and JSON—**without letting entities decide HTTP status codes**.

This lesson in the **Interface Adapter** chapter helps learners apply the Dependency Rule when designing entities, use cases, input/output boundaries, adapters, and the composition root. The focus is on the **translation role**: which information is translated, validated, and allowed across the boundary, and which information must stop at the boundary so business policy can be tested and changed independently of UI, databases, or frameworks.

## 1. Where Do Interface Adapters Sit and What Problem Do They Solve?

Consider an architecture with these parts:

```mermaid
flowchart LR
    User["Learner / CLI / Web"] --> Controller["HTTP Controller (input adapter)"]
    Controller --> Input["RequestEnrollment input boundary"]
    Input --> UseCase["RequestEnrollment use case"]
    UseCase --> Entity["Enrollment / domain policy"]
    UseCase --> Output["EnrollmentWritePort (output boundary)"]
    SQL["SqlEnrollmentAdapter (gateway)"] --> Output
    SQL --> Entity
    SQL --> Driver["SQL driver / ORM / database"]
    UseCase --> Result["Application result"]
    Result --> Presenter["HTTP Presenter (output formatting)"]
    Presenter --> User
    Root["Composition root"] --> Controller
    Root --> UseCase
    Root --> SQL
    Root --> Presenter
```

This diagram is a **conceptual diagram of responsibilities and data flow**, so some arrows represent calls or data rather than imports. Regarding **source code dependencies**:

- `application` and `domain` **do not import** `infrastructure`, the HTTP framework, ORM, database driver, or HTTP presenter.
- The controller references the **input boundary** owned by the application side; a use case implementation satisfies that contract.
- The SQL adapter references the **output port** and the domain model it needs to convert; the output port **does not reference back** to the SQL adapter.
- The outer presenter maps **application results/output data** into a view model/protocol format. If an output-boundary callback is used, the callback interface belongs inside, while the presenter is an outer implementation.
- The composition root in the outer circle is allowed to know both the use cases and the adapters in order to wire the system together.

The **runtime call direction** can be `useCase → repositoryAdapter`, while the **compile-time import direction** is `repositoryAdapter → outputPort` and `useCase → outputPort`. There is no contradiction: dependency inversion allows calling an implementation through an inner contract.

### 1.1. A Responsibility Allocation Table

| Component | What does it know? | What should it NOT decide? |
| --- | --- | --- |
| **Input adapter / controller** | HTTP/CLI/message, body/headers, boundary authentication, type conversion, input mapping | Enrollment eligibility rules, SQL queries, arbitrary domain state updates |
| **Input boundary** | Command or request model accepted by the application | `Express.Request`, controller annotations, HTTP status codes |
| **Use case / interactor** | Actor goal, orchestration order, permissions/policies, required output ports | Router details, SQL driver, ORM entities, serializers |
| **Domain entity/value object** | Identity, state, invariants, and domain behavior | Protocols, persistence context, user interface |
| **Output port** | Capabilities and outcomes needed by the use case; operational guarantees if any | `PrismaClient`, SQLSTATE, table/column names |
| **Gateway / persistence adapter** | SQL/ORM/external APIs and how to map to the output port | Arbitrarily changing business outcomes defined by the contract |
| **Presenter / view-model adapter** | How to represent responses for HTTP, UI, CLI, errors | "Approving" or transitioning domain state on its own just to have display data |
| **Composition root** | Instantiating and wiring implementations, framework configuration | Holding all business policy instead of use cases |

"Adapter" is a **role**, not necessarily a large object. A small controller together with a pure-function mapper can play the role of an input adapter; a gateway can use a dedicated mapper; a presenter can be a function converting an output model into a response. **There is no need to create a ceremonial class for every line of code**.

## 2. Translating Between Two Worlds: Technical and Business

A system has two sets of concepts that frequently get mixed together:

**The outside world:**

- `POST`, `GET`, routes, query strings, headers, cookies, status codes.
- JSON, timestamp strings, locales, serialization, camelCase/snake_case.
- Rows, foreign keys, database enums, joins, ORM proxies, pagination cursors.
- Kafka topics, integration event schemas, protobufs, partner SDKs, network errors.

**The application contract:**

- `RequestEnrollment`, `learnerId`, `offeringId`, `requestId`.
- `Enrollment`, `CourseOffering`, `PENDING`, `ALREADY_ENROLLED`.
- Input/output models suited to the use case, value objects, and business errors.
- Ports such as `EnrollmentWritePort.createPendingIfEligible(...)` with specified atomic postconditions.

The Interface Adapter **translates** between the two sets. A change such as renaming a JSON key from `offering_id` to `offeringId` should mainly affect the HTTP mapper; renaming the `enrollment_status` column to `state_code` should affect the persistence mapper; **neither should automatically force changes to `RequestEnrollment` behavior**.

### Flow for a Concrete Request

```mermaid
sequenceDiagram
    actor Learner as Learner
    participant HTTP as HTTP Controller
    participant UC as RequestEnrollment
    participant Port as EnrollmentWritePort
    participant SQL as SQL Adapter
    participant DB as Database
    participant Presenter as HTTP Presenter
    Learner->>HTTP: POST /offerings/O-17/enrollments
    Note over HTTP: Read auth principal, route, key
    HTTP->>UC: execute({ learnerId, offeringId, requestId })
    UC->>UC: Create entity / check rules within known scope
    UC->>Port: createPendingIfEligible(...)
    Note over Port,SQL: Port is the contract; adapter is the implementation
    Port->>SQL: Runtime call through interface
    SQL->>DB: Transaction / conditional update
    DB-->>SQL: Committed result
    SQL-->>UC: CREATED / ALREADY_ACTIVE / FULL / CLOSED
    UC-->>Presenter: Application result
    Presenter-->>HTTP: HTTP status + JSON response
    HTTP-->>Learner: Response
```

Here, converting **HTTP → command** and **application result → HTTP response** sits outside the application. Converting **port command → transaction** and **row → domain data** sits inside the persistence adapter. The use case retains the **business decisions** and orchestrates behavior.

## 3. Input Adapter: Bringing Information into the Application Without Dragging the Framework Along

An HTTP controller, CLI handler, or message consumer can act as an **input adapter**. Its work typically includes:

1. Reading and parsing the protocol: routes, JSON bodies, headers, message payloads.
2. Identifying the principal and trusted data from configured authentication/authorization middleware.
3. Checking **technical shape and limits**: required fields, encoding, integers, payload size, ID format.
4. Converting data into an **input model/command** defined by the application.
5. Calling the **input port** and passing the result to a presenter or response mapper.
6. Translating adapter/protocol errors into appropriate responses, logging, and tracing according to policy.

A controller should not turn into a second use case by comparing class capacity itself, checking cancellation rules, or emitting domain events. However, it can **reject malformed HTTP syntax** before calling the application: that is **protocol** validation, not a decision on "whether this person is eligible to enroll."

### 3.1. Three Easily Confused Validation Layers

| Check type | Example | Appropriate place |
| --- | --- | --- |
| **Protocol structure** | Missing route param, oversized JSON body, malformed key header | HTTP input adapter/middleware |
| **Input contract/application** | Whether `requestId` is required, valid requested quantity, whether actor is authorized for the use case | Input boundary/use case or appropriate application validator |
| **Domain invariants and rules** | Offering is closed, no duplicate active enrollment, capacity not exceeded | Domain policy/entity and write-time consistency mechanisms |

A rule may be checked **more than once to protect different boundaries**. For example, an adapter checks for a non-empty ID to return HTTP 400 early; the use case/domain also does not blindly trust that every caller comes through HTTP. Intentional duplicated validation is not duplicated business logic.

### 3.2. Identity: Never Trust Self-Declared Client Data

If the body accepts `learnerId: "L-999"`, a client could try to enroll on behalf of someone else. The controller must use the **authenticated identity** according to the application design, or the application must verify authorization against a trusted context. Never confuse "successfully parsed data" with "trusted data."

An input adapter can attach `learnerId` from the authenticated principal to the command and ignore self-declared values from the body. With multiple channels (HTTP, queue, batch), the **application contract** needs to specify which attributes are already authenticated and the corresponding verification mechanisms.

## 4. Output Adapter/Gateway: Translating a Business Need into a Concrete Mechanism

A use case should not ask to "execute SQL statement A with transaction isolation B." It should request a **capability and guarantee level**:

```typescript
export interface EnrollmentWritePort {
  createPendingIfEligible(input: {
    requestId: string;
    enrollment: Enrollment;
  }): Promise<EnrollmentWriteDecision>;
}
```

The port name above implies an **atomic** operation: verifying that the offering is valid and accepting the enrollment while ensuring capacity is not exceeded. The gateway may use:

- A PostgreSQL transaction with locks/conditional updates and unique constraints.
- An internal service with an API guaranteeing idempotency and a final decision.
- An in-memory implementation for unit tests that do not require a database.
- Another persistence technology, **provided** it upholds the exact contract.

The gateway translates **field names, status codes, data access mechanics, and driver errors**, but it must not arbitrarily weaken postconditions. For example, a SQL adapter returns `CREATED` **only after commit is confirmed**, whereas an HTTP adapter receiving only `202 Accepted` from an external service cannot treat that as "a seat has been reserved."

### 4.1. How Does a Gateway Differ from the Repository Pattern in Naming?

**Repository** describes working with a collection of entities/aggregates in domain semantics; **gateway** is a broader term for an adapter connecting to a database, external API, or another system. In Clean Architecture, an output adapter may be a repository implementation, an API client, an email gateway, or a file reader. What matters is not the `Repository` or `Gateway` suffix, but that:

- **The port belongs inside** and describes what needs to be done.
- **The adapter belongs outside** and chooses the mechanism to do it.
- **The use case depends on the port, not on a concrete adapter.**

If a `UserRepository` class contains ORM annotations and directly returns `UserJpaEntity`, its interface is not necessarily a **clean output port** even if the name looks right.

### 4.2. Where Do Mappers Live?

Mappers convert between:

- API/request DTOs and input models: **input adapter**;
- Application results and JSON/view models: **presenter/response adapter**;
- Database rows/ORM models and domain entities/value objects: **persistence adapter**;
- Partner APIs and domain language: **anti-corruption adapter** or integration mapping layer.

A mapper is a **technical function or class**. The domain should not import `OrderDto`, `EnrollmentRow`, or mapping configuration just to "reuse" a conversion.

## 5. Running Example: Course Offering Enrollment Request

Illustrative business assumptions:

- **R1:** Only an authenticated learner may request enrollment for themselves.
- **R2:** The course offering must exist and currently accept enrollments.
- **R3:** Active enrollments must not exceed the offering capacity.
- **R4:** A learner may have at most one active enrollment in the same offering.
- **R5:** An accepted request creates an `Enrollment` in `PENDING` status; **it does not mean official confirmation**.
- **R6:** `requestId` is used as an idempotency key within a defined scope; retries with the same key/same payload must not create an additional enrollment.
- **R7:** If a network failure occurs after sending commit, the adapter must not assert "not enrolled"; the commit status may be unverified.

These rules **serve as a learning example**, not a mandatory specification for every course platform. Real systems also involve tuition, cancellation windows, waitlists, and proxy-enrollment permissions, each of which must be specified separately.

### Each Side Has Its Own Language

| Outside world | Application/domain contract |
| --- | --- |
| `POST /offerings/:offeringId/enrollments` | `RequestEnrollment.execute(input)` |
| `Idempotency-Key` header | `requestId` |
| Auth principal in HTTP middleware | Trusted `learnerId` in command |
| JSON body / route string | Stably typed input model |
| `201 Created` and JSON `data.enrollmentId` | `ACCEPTED` + `enrollmentId` |
| `409 Conflict` | `ALREADY_ENROLLED`, `OFFERING_CLOSED`, or `OFFERING_FULL` |
| `course_offerings.id`, `status_code`, `reserved_count` | `offeringId`, domain state/conditions |
| SQLSTATE / ORM exception | Neutral persistence error or business decision |
| `enrollments.enrollment_id` | `Enrollment.id` |
| Database timestamp | Request timestamp per application contract |

There is no "mandatory one-to-one mapping" between HTTP status codes and outcomes: multiple business outcomes may share status 409 while differing in **error code and how the user handles them**. Conversely, a use case can be invoked from a CLI and return those exact same outcomes as distinct text/exit codes.

## 6. Domain and Application Contracts: Completely Unaware of HTTP/SQL

The following snippets use TypeScript to make import directions clear. Each block represents **a separate file**, not something pasted into a single file to build.

### 6.1. Entity Protecting Initial State and Identity

```typescript
// domain/enrollments/Enrollment.ts
export type EnrollmentStatus = "PENDING" | "CONFIRMED" | "CANCELLED";

export class Enrollment {
  private constructor(
    public readonly id: string,
    public readonly offeringId: string,
    public readonly learnerId: string,
    public readonly requestedAtEpochMs: number,
    private currentStatus: EnrollmentStatus
  ) {
    if (!id.trim() || !offeringId.trim() || !learnerId.trim()) {
      throw new Error("ENROLLMENT_IDENTIFIERS_REQUIRED");
    }
    if (!Number.isSafeInteger(requestedAtEpochMs) ||
        requestedAtEpochMs < 0) {
      throw new Error("INVALID_ENROLLMENT_TIME");
    }
  }

  static request(input: {
    id: string;
    offeringId: string;
    learnerId: string;
    requestedAtEpochMs: number;
  }): Enrollment {
    return new Enrollment(
      input.id,
      input.offeringId,
      input.learnerId,
      input.requestedAtEpochMs,
      "PENDING"
    );
  }

  // Used exclusively for reconstructing from storage; still requires validation.
  static rehydrate(input: {
    id: string;
    offeringId: string;
    learnerId: string;
    requestedAtEpochMs: number;
    status: EnrollmentStatus;
  }): Enrollment {
    if (!["PENDING", "CONFIRMED", "CANCELLED"].includes(input.status)) {
      throw new Error("INVALID_ENROLLMENT_STATUS");
    }
    return new Enrollment(
      input.id,
      input.offeringId,
      input.learnerId,
      input.requestedAtEpochMs,
      input.status
    );
  }

  get status(): EnrollmentStatus {
    return this.currentStatus;
  }

  confirm(): void {
    if (this.currentStatus !== "PENDING") {
      throw new Error("ONLY_PENDING_CAN_BE_CONFIRMED");
    }
    this.currentStatus = "CONFIRMED";
  }
}
```

The entity contains no `@Entity`, `Express.Request`, or `PrismaClient`. `requestedAtEpochMs` is an integer representing UTC milliseconds to avoid exposing a mutable `Date` on the object's public state. Time rules carrying distinct meaning can be modeled as dedicated value objects.

The `confirm()` method only guards internal state transitions; **it does not mean the `RequestEnrollment` use case is permitted to confirm immediately**. Capacity availability and contention among multiple learners must be guaranteed at the appropriate consistency boundary, not by relying on a single `Enrollment` object alone.

### 6.2. Input Port and Use Case Result

```typescript
// application/enrollments/RequestEnrollmentContract.ts
export type RequestEnrollmentInput = Readonly<{
  offeringId: string;
  learnerId: string;
  requestId: string;
}>;

export type RequestEnrollmentResult =
  | { kind: "ACCEPTED"; enrollmentId: string; status: "PENDING" }
  | { kind: "ALREADY_ENROLLED"; enrollmentId: string }
  | { kind: "OFFERING_NOT_FOUND" }
  | { kind: "OFFERING_CLOSED" }
  | { kind: "OFFERING_FULL" }
  | { kind: "IDEMPOTENCY_KEY_REUSED" }
  | { kind: "OUTCOME_UNKNOWN"; requestId: string };

export interface RequestEnrollmentInputPort {
  execute(input: RequestEnrollmentInput): Promise<RequestEnrollmentResult>;
}
```

This result type carries no HTTP status, column name, or ORM error code. It also **does not promise official confirmation**: `ACCEPTED` pairs with `PENDING` status. `OUTCOME_UNKNOWN` is reserved for cases where the write outcome could not be proven due to an operational failure, and must not be confused with `OFFERING_FULL`.

### 6.3. Output Port Expressing Necessary Guarantees

```typescript
// application/enrollments/EnrollmentWritePort.ts
import type { Enrollment }
  from "../../domain/enrollments/Enrollment";

export type EnrollmentWriteDecision =
  | { kind: "CREATED"; enrollmentId: string }
  | { kind: "ALREADY_ACTIVE"; enrollmentId: string }
  | { kind: "NOT_FOUND" }
  | { kind: "CLOSED" }
  | { kind: "FULL" }
  | { kind: "IDEMPOTENCY_KEY_REUSED" }
  | { kind: "OUTCOME_UNKNOWN" };

export interface EnrollmentWritePort {
  // Contract: atomic across capacity, duplicate enrollment, and requestId;
  // CREATED only after the transaction has committed/been verified.
  createPendingIfEligible(input: {
    requestId: string;
    enrollment: Enrollment;
  }): Promise<EnrollmentWriteDecision>;
}

export interface Clock {
  nowEpochMs(): number;
}

export interface EnrollmentIdGenerator {
  nextId(): string;
}
```

Read the name `createPendingIfEligible` as a **business capability**. It does not grant the SQL adapter license to invent what "eligible" means; rules R2–R6 are the **inner contract**. The adapter may choose the atomic checking mechanism using locks, constraints, and transactions. When eligibility rules grow more complex, domain policy/use cases must define the rules while the adapter enforces the corresponding write consistency guarantees.

### 6.4. Use Case Orchestrating and Preserving Semantics

```typescript
// application/enrollments/RequestEnrollment.ts
import { Enrollment } from "../../domain/enrollments/Enrollment";
import type {
  RequestEnrollmentInput,
  RequestEnrollmentInputPort,
  RequestEnrollmentResult
} from "./RequestEnrollmentContract";
import type {
  EnrollmentWritePort,
  Clock,
  EnrollmentIdGenerator
} from "./EnrollmentWritePort";

export class RequestEnrollment implements RequestEnrollmentInputPort {
  constructor(
    private readonly writer: EnrollmentWritePort,
    private readonly clock: Clock,
    private readonly ids: EnrollmentIdGenerator
  ) {}

  async execute(
    input: RequestEnrollmentInput
  ): Promise<RequestEnrollmentResult> {
    if (!input.offeringId.trim() ||
        !input.learnerId.trim() ||
        !input.requestId.trim()) {
      throw new Error("INVALID_ENROLLMENT_INPUT");
    }

    const enrollment = Enrollment.request({
      id: this.ids.nextId(),
      offeringId: input.offeringId,
      learnerId: input.learnerId,
      requestedAtEpochMs: this.clock.nowEpochMs()
    });

    const decision = await this.writer.createPendingIfEligible({
      requestId: input.requestId,
      enrollment
    });

    switch (decision.kind) {
      case "CREATED":
        return {
          kind: "ACCEPTED",
          enrollmentId: decision.enrollmentId,
          status: "PENDING"
        };
      case "ALREADY_ACTIVE":
        return {
          kind: "ALREADY_ENROLLED",
          enrollmentId: decision.enrollmentId
        };
      case "NOT_FOUND":
        return { kind: "OFFERING_NOT_FOUND" };
      case "CLOSED":
        return { kind: "OFFERING_CLOSED" };
      case "FULL":
        return { kind: "OFFERING_FULL" };
      case "IDEMPOTENCY_KEY_REUSED":
        return { kind: "IDEMPOTENCY_KEY_REUSED" };
      case "OUTCOME_UNKNOWN":
        return { kind: "OUTCOME_UNKNOWN", requestId: input.requestId };
    }
  }
}
```

Even though `RequestEnrollment` calls a SQL implementation at runtime, this class imports only domain and application interfaces. Another use case may later implement `ConfirmEnrollment` or `CancelEnrollment`; do not let a controller directly call `enrollment.confirm()` and write to the database.

**Illustrative scope limits:** the port must handle races between checking capacity, offering status, and insertion. If a real system has multi-tenant authentication, payment preconditions, or idempotency key cleanup policies, those must be clarified in the **application contract** and covered by corresponding tests. The code here is not a complete production enrollment system.

## 7. The HTTP Controller Is an Input Adapter, Not a Place for Policy

Instead of importing a specific framework into the example, we define minimal request/response types owned by the **HTTP adapter**. When deploying on Express, NestJS, Spring, or Fastify, the adapter itself reads the framework objects and constructs these types.

```typescript
// adapters/http/EnrollmentHttpTypes.ts
export type EnrollmentHttpRequest = {
  params: { offeringId?: string };
  headers: { "idempotency-key"?: string };
  principal: { learnerId: string } | null;
};

export type EnrollmentHttpResponse = {
  statusCode: number;
  body: unknown;
  headers?: Record<string, string>;
};
```

The `EnrollmentHttpRequest` and `EnrollmentHttpResponse` types belong to the **HTTP adapter world**. They must not appear in the constructor or methods of `Enrollment` or `RequestEnrollment`.

### 7.1. Controller Handling Syntax and Extracting Trusted Identity

```typescript
// adapters/http/RequestEnrollmentController.ts
import type { RequestEnrollmentInputPort }
  from "../../application/enrollments/RequestEnrollmentContract";
import type {
  EnrollmentHttpRequest,
  EnrollmentHttpResponse
} from "./EnrollmentHttpTypes";
import { EnrollmentHttpPresenter }
  from "./EnrollmentHttpPresenter";

export class RequestEnrollmentController {
  constructor(
    private readonly useCase: RequestEnrollmentInputPort,
    private readonly presenter: EnrollmentHttpPresenter
  ) {}

  async handle(
    request: EnrollmentHttpRequest
  ): Promise<EnrollmentHttpResponse> {
    if (!request.principal) {
      return {
        statusCode: 401,
        body: { error: { code: "UNAUTHENTICATED" } }
      };
    }

    const offeringId = request.params.offeringId?.trim();
    const requestId = request.headers["idempotency-key"]?.trim();

    if (!offeringId || !requestId) {
      return {
        statusCode: 400,
        body: { error: { code: "MISSING_REQUIRED_INPUT" } }
      };
    }

    const result = await this.useCase.execute({
      offeringId,
      requestId,
      learnerId: request.principal.learnerId
    });

    return this.presenter.present(result);
  }
}
```

Observations:

1. **HTTP-specific:** the controller knows about `401`, `400`, the `idempotency-key` header, and route params.
2. **Boundary-specific:** the controller passes `RequestEnrollmentInput` according to the application interface, without forwarding the raw `request` into the use case.
3. **Trusted identity:** `learnerId` comes from the authenticated principal, not freely from a JSON body.
4. **No SQL or arbitrary domain state:** the controller does not open transactions or mutate `Enrollment.status`.
5. **Does not decide offering seat availability:** that decision belongs to the use case/domain and output port under a consistency contract.

In a real application, authentication middleware supplies the principal, and the adapter also needs to validate ID/key formats, lengths, rate limits, correlation ID propagation, payload schema validation, and general exception mapping. **An input rejected at HTTP is not yet a rejection by business rules**.

## 8. Presenter Converts Use Case Results into View Models or Responses

A presenter can be a class, function, or object implementing an **output boundary**. Its job is to produce the desired presentation form: HTTP response, HTML view model, CLI text, GraphQL result, and so on.

HTTP presenter example:

```typescript
// adapters/http/EnrollmentHttpPresenter.ts
import type { RequestEnrollmentResult }
  from "../../application/enrollments/RequestEnrollmentContract";
import type { EnrollmentHttpResponse }
  from "./EnrollmentHttpTypes";

export class EnrollmentHttpPresenter {
  present(result: RequestEnrollmentResult): EnrollmentHttpResponse {
    switch (result.kind) {
      case "ACCEPTED":
        return {
          statusCode: 201,
          body: {
            data: {
              enrollmentId: result.enrollmentId,
              status: result.status
            }
          }
        };
      case "ALREADY_ENROLLED":
        return {
          statusCode: 200,
          body: {
            data: {
              enrollmentId: result.enrollmentId,
              alreadyEnrolled: true
            }
          }
        };
      case "OFFERING_NOT_FOUND":
        return {
          statusCode: 404,
          body: { error: { code: "OFFERING_NOT_FOUND" } }
        };
      case "OFFERING_CLOSED":
        return {
          statusCode: 409,
          body: { error: { code: "OFFERING_CLOSED" } }
        };
      case "OFFERING_FULL":
        return {
          statusCode: 409,
          body: { error: { code: "OFFERING_FULL" } }
        };
      case "IDEMPOTENCY_KEY_REUSED":
        return {
          statusCode: 409,
          body: { error: { code: "IDEMPOTENCY_KEY_REUSED" } }
        };
      case "OUTCOME_UNKNOWN":
        return {
          statusCode: 503,
          body: {
            error: {
              code: "OUTCOME_UNKNOWN",
              requestId: result.requestId,
              message: "Could not verify the outcome. Please check status or retry with the same request key."
            }
          }
        };
    }
  }
}
```

In this example, `OUTCOME_UNKNOWN` uses **HTTP 503 by illustrative convention**, while the body explicitly states that whether the transaction committed is unknown; the client must not switch to a new `requestId` when retrying. Another API system may choose a different status code if its official documentation preserves the exact meaning.

The presenter has no basis to turn `ACCEPTED` into `CONFIRMED` or `COMPLETED` just to make the UI look nicer. It only **faithfully expresses** the application outcome. Another UI layer can localize error codes into display language, but must not falsify business status.

### 8.1. Return Result Directly or Use an Output Boundary Interface?

Both styles are valid:

- **Return-result:** `RequestEnrollment.execute()` returns `RequestEnrollmentResult`; the HTTP adapter calls `EnrollmentHttpPresenter.present(result)`. Convenient for short request-response flows and unit testing via return values.
- **Output-boundary callback:** the use case calls `outputBoundary.present(outputData)` through an interface defined **on the inside**; the presenter implements that interface and builds the view model on the outside. Useful when changing output flow or organizing presenters in classic Clean Architecture style.

```typescript
// application/enrollments/EnrollmentOutputBoundary.ts
import type { RequestEnrollmentResult }
  from "./RequestEnrollmentContract";

export interface EnrollmentOutputBoundary {
  present(output: RequestEnrollmentResult): void;
}
```

If using a callback, do not put `EnrollmentHttpResponse` into `EnrollmentOutputBoundary`; the presenter adapter stores/forwards the view model or result through an appropriate outer mechanism. **Do not make the use case depend on an HTTP presenter while still claiming dependencies are inverted**.

In both approaches, the **application result is defined by the inside**, and every HTTP/CLI format depends on that result rather than forcing the result to depend on HTTP/CLI.

## 9. Persistence Adapter: Translating Output Ports into Transactions and Stored Data

Suppose the database uses columns `enrollment_id`, `offering_id`, `learner_id`, and `status_code`. These columns are **storage details** that can change independently of domain property names.

### 9.1. Mapper Converting Domain Entity to Row

```typescript
// adapters/persistence/EnrollmentRowMapper.ts
import type { Enrollment }
  from "../../domain/enrollments/Enrollment";

export type EnrollmentInsertRow = {
  enrollment_id: string;
  offering_id: string;
  learner_id: string;
  status_code: "PENDING";
  requested_at_epoch_ms: number;
};

export function toInsertRow(
  enrollment: Enrollment
): EnrollmentInsertRow {
  if (enrollment.status !== "PENDING") {
    throw new Error("ONLY_PENDING_ENROLLMENT_CAN_BE_INSERTED");
  }

  return {
    enrollment_id: enrollment.id,
    offering_id: enrollment.offeringId,
    learner_id: enrollment.learnerId,
    status_code: "PENDING",
    requested_at_epoch_ms: enrollment.requestedAtEpochMs
  };
}
```

**Import direction:** the mapper in `adapters/persistence` knows `domain/enrollments/Enrollment`, whereas the entity **does not know** `EnrollmentInsertRow`. The domain can change internal implementation methods without necessarily changing the SQL schema; the SQL schema can rename columns without forcing domain changes.

When an adapter reads data to reconstruct an entity, it can use `Enrollment.rehydrate(...)` after **validating storage data**, distinguishing corrupted data errors from business outcomes like `OFFERING_FULL`. Do not use unrestricted setters that can create invalid states just to populate fields.

### 9.2. SQL Gateway Behind Its Own Technical Contract

Rather than pretending to implement a full transaction in a few lines, we express how a **SQL gateway** supplies committed outcomes. The actual SQL/ORM transaction implementation depends on the system's driver, schema, isolation level, and constraints.

```typescript
// adapters/persistence/TransactionalEnrollmentGateway.ts
import type { EnrollmentInsertRow }
  from "./EnrollmentRowMapper";

export type DatabaseEnrollmentOutcome =
  | { code: "INSERTED"; enrollmentId: string }
  | { code: "EXISTS"; enrollmentId: string }
  | { code: "MISSING_OFFERING" }
  | { code: "OFFERING_NOT_OPEN" }
  | { code: "NO_CAPACITY" }
  | { code: "KEY_REUSED" }
  | { code: "COMMIT_UNCERTAIN" };

export interface TransactionalEnrollmentGateway {
  // Executes and records the idempotency outcome within the same transaction.
  // INSERTED is returned only after commit is confirmed.
  createPendingAtomically(input: {
    requestId: string;
    row: EnrollmentInsertRow;
  }): Promise<DatabaseEnrollmentOutcome>;
}
```

Here, `TransactionalEnrollmentGateway` is **not an application output port**. It is an abstraction belonging to the **persistence adapter**, implementable with a specific driver/ORM. It must not be imported into the application; if switching from PostgreSQL to another technology, this adapter/gateway layer changes, not `RequestEnrollment`.

### 9.3. Adapter Implementing the Output Port and Mapping Technical Errors

```typescript
// adapters/persistence/SqlEnrollmentWriteAdapter.ts
import type {
  EnrollmentWritePort,
  EnrollmentWriteDecision
} from "../../application/enrollments/EnrollmentWritePort";
import { toInsertRow } from "./EnrollmentRowMapper";
import type { TransactionalEnrollmentGateway }
  from "./TransactionalEnrollmentGateway";

export class SqlEnrollmentWriteAdapter implements EnrollmentWritePort {
  constructor(private readonly sql: TransactionalEnrollmentGateway) {}

  async createPendingIfEligible(input: Parameters<
    EnrollmentWritePort["createPendingIfEligible"]
  >[0]): Promise<EnrollmentWriteDecision> {
    const decision = await this.sql.createPendingAtomically({
      requestId: input.requestId,
      row: toInsertRow(input.enrollment)
    });

    switch (decision.code) {
      case "INSERTED":
        return {
          kind: "CREATED",
          enrollmentId: decision.enrollmentId
        };
      case "EXISTS":
        return {
          kind: "ALREADY_ACTIVE",
          enrollmentId: decision.enrollmentId
        };
      case "MISSING_OFFERING":
        return { kind: "NOT_FOUND" };
      case "OFFERING_NOT_OPEN":
        return { kind: "CLOSED" };
      case "NO_CAPACITY":
        return { kind: "FULL" };
      case "KEY_REUSED":
        return { kind: "IDEMPOTENCY_KEY_REUSED" };
      case "COMMIT_UNCERTAIN":
        return { kind: "OUTCOME_UNKNOWN" };
    }
  }
}
```

The adapter is responsible for **translating storage codes** (such as `NO_CAPACITY`) into **output port decisions** (`FULL`); the use case does not know database enums or columns. If the driver throws an unmodeled error, infrastructure must classify it or pass it through an error boundary per contract—**never treat every exception as `FULL`**.

Distinguish carefully:

- `COMMIT_UNCERTAIN`: **unknown whether the write succeeded**. Upon receiving this result, the input adapter should guide the client to look up status or retry with the same request ID.
- Confirmed rollback or command never sent: can be treated as a **definitely-not-written** error using the appropriate error mechanism, completely distinct from commit-unknown.
- Infrastructure unable to verify state: must not return `CREATED` just to reduce displayed errors.

### 9.4. An "Atomic" Port Is Not Magic

If the rule is "each learner may enroll once, and total seats must not exceed `capacity`," the SQL gateway must use appropriate **transactions/conditional updates, locks/constraints, and idempotency**. A rough outline:

```text
BEGIN TRANSACTION
  - Lock or identify requestId to prevent duplicate execution.
  - If an outcome already exists for the same requestId/payload: return the previous outcome.
  - If requestId was used for a different payload: KEY_REUSED.
  - Ensure the decision on the offering is serialized or atomic.
  - Check whether the learner already has an active enrollment, offering is open, and capacity remains.
  - Insert PENDING enrollment and update seat count within the transaction.
  - Record the final decision alongside requestId.
COMMIT
Only after confirming COMMIT, return INSERTED/EXISTS/...
```

This sequence is **illustrative pseudo-code**, not a complete implementation. One must specify outcome precedence, idempotency key scope, retention window, and behavior when reading from potentially lagging replicas. Another SQL adapter using a different locking strategy remains valid **if observable guarantees are unchanged**.

## 10. Composition Root Wires All Sides Without Pulling Dependencies into the Core

```typescript
// bootstrap/buildRequestEnrollmentController.ts
import { RequestEnrollment }
  from "../application/enrollments/RequestEnrollment";
import { RequestEnrollmentController }
  from "../adapters/http/RequestEnrollmentController";
import { EnrollmentHttpPresenter }
  from "../adapters/http/EnrollmentHttpPresenter";
import { SqlEnrollmentWriteAdapter }
  from "../adapters/persistence/SqlEnrollmentWriteAdapter";
import type { TransactionalEnrollmentGateway }
  from "../adapters/persistence/TransactionalEnrollmentGateway";
import type {
  Clock,
  EnrollmentIdGenerator
} from "../application/enrollments/EnrollmentWritePort";

export function buildRequestEnrollmentController(deps: {
  gateway: TransactionalEnrollmentGateway;
  clock: Clock;
  ids: EnrollmentIdGenerator;
}): RequestEnrollmentController {
  const writer = new SqlEnrollmentWriteAdapter(deps.gateway);
  const useCase = new RequestEnrollment(writer, deps.clock, deps.ids);
  const presenter = new EnrollmentHttpPresenter();

  return new RequestEnrollmentController(useCase, presenter);
}
```

The composition root is allowed to know `SqlEnrollmentWriteAdapter` and the controller. Business policy does **not** depend on the composition root. To swap the gateway or presenter, update wiring/tests in the outer layer without modifying how `Enrollment` checks invariants.

You can use a dependency injection framework or wire things manually. **A DI container is not the goal of Clean Architecture**; the goal is how dependencies are directed and kept out of the core.

## 11. Error Mapping: Do Not Turn ORM Exceptions into Fake Business Errors

Interface Adapters must reflect the **true semantics** of an error, not merely rename exceptions.

| External error source | What the adapter must analyze | Inner/outer output |
| --- | --- | --- |
| Request missing `Idempotency-Key` | Invalid HTTP input contract | HTTP 400, do not invoke use case |
| Unauthenticated | No trusted principal | HTTP 401 at input boundary |
| Offering does not exist | Confirmed business outcome | `OFFERING_NOT_FOUND` → presenter 404 |
| Offering is full | Atomically confirmed business outcome | `OFFERING_FULL` → presenter 409 |
| Duplicate active enrollment | Existing enrollment present | `ALREADY_ENROLLED` and existing ID |
| SQL unique constraint violation | Identify which constraint was violated and whether a race occurred | Map to the right outcome **after verification**, never return raw SQLSTATE |
| Database timeout **before sending command** | Is there evidence the operation never ran? | Transient error, retryable per contract |
| Connection lost **after sending commit** | Unknown whether transaction committed | `OUTCOME_UNKNOWN`, do not assert rollback |
| Storage row has invalid enum | Incompatible data/adapter | Integration/contract error |
| Unexpected driver exception | Cannot be safely classified | Neutral error boundary + logging, no secret leakage |

A SQL adapter may use ORM exception classes inside **its own code**, but those exception types must not appear in output ports or `RequestEnrollmentResult`. At the input adapter, an error handler is responsible for protecting internal details, providing stable error codes, and recording traces.

**Never assume HTTP 409 is always a business error or HTTP 500 always means rolled back:** HTTP status codes are mapping outputs, not proof of transaction state. If an external service uses inconsistent status codes, the adapter must rely on the **provider's contract** and verifiable facts.

## 12. How Does a Presenter Differ from a View, UI Component, and Framework?

A **presenter** converts application output into a structure suited for display; a **view** renders that structure using HTML, mobile UI, console output, or another technology. In a JSON-only API, the presenter may almost be the response mapper itself. For complex web UIs, the presenter can format amounts, dates, statuses, and permitted actions for a view model.

For example:

- Application returns `{ kind: "ACCEPTED", enrollmentId, status: "PENDING" }`.
- HTTP presenter returns `201` with JSON `{ data: { enrollmentId, status: "PENDING" } }`.
- CLI presenter may return text "Enrollment request received; ID: ...".
- Mobile presenter may build a dedicated view model showing a **pending** state rather than confirmed.

Presenting **currency amounts, dates/times, or error messages by locale** belongs to the display boundary. However, **rules for calculating tuition, evaluating refunds, or enrollment deadlines** cannot change simply because the locale changed.

### 12.1. Presenters Must Not Secretly Modify Policy

An anti-pattern is a presenter issuing extra database queries to judge "are seats still available," or displaying `CONFIRMED` on HTTP 201 even though the use case returned `PENDING`. When the UI needs new information, design an **output model/read use case** with an explicit contract, or a dedicated query, rather than embedding business logic in the presenter.

### 12.2. Can Presenters Share Common Helpers?

Yes, when the helper only performs **formatting/mapping** such as locale-based currency formatting, stripping non-public fields, or converting UTC to display timezones. There is no need to duplicate a formatter across every adapter. However, outer formatter modules **must not** be imported back into the domain if they contain protocol or framework dependencies.

## 13. External Integration Adapters and the Anti-Corruption Layer

When an application calls a partner API, the risk is not just HTTP coupling, but also **coupling to the partner's business vocabulary**.

For example, a provider returns:

```json
{
  "class_no": "EXT-17",
  "seat_flag": "Y",
  "enrolment_state": "W"
}
```

In the internal domain, `seat_flag="Y"` might correspond to "can accept requests," and `enrolment_state="W"` to "waiting/pending." However, actual meaning must be verified against partner documentation/contracts: "Y" might be a cached indicator rather than a guarantee that a seat will still exist at write time.

An **Anti-Corruption Layer (ACL)** at the integration adapter:

- Translates partner structures and terminology into **internal domain concepts**;
- Checks unknown enum values/formats instead of silently applying defaults;
- Maintains an error-code mapping table and result certainty levels;
- Prevents `ExternalEnrollmentDto` from leaking into entities/use cases;
- May combine multiple external API requests to fulfill an output port **if it still satisfies the committed guarantees**.

Example:

```typescript
// adapters/partner/OfferingAvailabilityMapper.ts
export type ExternalAvailabilityDto = {
  class_no: string;
  seat_flag: "Y" | "N";
};

export type OfferingAvailability = {
  offeringId: string;
  seatsAdvertisedAvailable: boolean;
};

export function toOfferingAvailability(
  dto: ExternalAvailabilityDto
): OfferingAvailability {
  if (!dto.class_no.trim() ||
      (dto.seat_flag !== "Y" && dto.seat_flag !== "N")) {
    throw new Error("INVALID_PARTNER_AVAILABILITY");
  }

  return {
    offeringId: dto.class_no,
    seatsAdvertisedAvailable: dto.seat_flag === "Y"
  };
}
```

The name `seatsAdvertisedAvailable` intentionally emphasizes that **this is partner-advertised data**, not proof that an atomic enrollment write will succeed. If the adapter cannot uphold the `createPendingIfEligible` contract, it must not claim to fully implement that port. You may need to **redesign** into a query capability port plus an asynchronous request-submission port with a use case tracking the result.

## 14. Testing Translation Boundaries

Rather than testing only use case business logic, test **every translation at the boundaries**. One way to structure tests:

| Test level | Target | Primary question |
| --- | --- | --- |
| **Controller unit test** | Fake input port, sample HTTP request | Does it extract ID from principal, parse headers/routes accurately, and reject syntax errors? |
| **Presenter unit test** | Sample application result | Are status codes, bodies, and error codes accurate without over-promising success? |
| **Mapper unit test** | Sample domain object or row/DTO | Are fields, enums, units, timezones, nullables, and unexpected data converted properly? |
| **Use case test** | Fake output port | Are orchestration policy and application results independent of HTTP/SQL? |
| **Adapter contract/integration test** | Real SQL/ORM/API | Does it satisfy output port consistency, idempotency, error handling, and transactions? |
| **Architecture test** | Module dependency graph | Are there any imports from domain/application into adapters/ORM/frameworks? |
| **E2E/API contract test** | Controller → use case → adapter → presenter | Do user goals, security, and responses match the contract? |

### 14.1. Testing the Controller with a Fake Input Port

```typescript
// tests/RequestEnrollmentController.test.ts
import { expect, it } from "vitest";
import { RequestEnrollmentController }
  from "../adapters/http/RequestEnrollmentController";
import { EnrollmentHttpPresenter }
  from "../adapters/http/EnrollmentHttpPresenter";
import type {
  RequestEnrollmentInput,
  RequestEnrollmentInputPort
} from "../application/enrollments/RequestEnrollmentContract";

it("uses learnerId from principal rather than caller input", async () => {
  let seen: RequestEnrollmentInput | undefined;

  const fake: RequestEnrollmentInputPort = {
    async execute(input) {
      seen = input;
      return {
        kind: "ACCEPTED",
        enrollmentId: "E-9",
        status: "PENDING"
      };
    }
  };

  const controller = new RequestEnrollmentController(
    fake, new EnrollmentHttpPresenter()
  );
  const result = await controller.handle({
    params: { offeringId: "O-17" },
    headers: { "idempotency-key": "REQ-17" },
    principal: { learnerId: "L-9" }
  });

  expect(seen).toEqual({
    offeringId: "O-17",
    learnerId: "L-9",
    requestId: "REQ-17"
  });
  expect(result.statusCode).toBe(201);
  expect(result.body).toEqual({
    data: { enrollmentId: "E-9", status: "PENDING" }
  });
});

it("does not call use case when unauthenticated", async () => {
  let invoked = false;

  const fake: RequestEnrollmentInputPort = {
    async execute() {
      invoked = true;
      return { kind: "OFFERING_FULL" };
    }
  };
  const controller = new RequestEnrollmentController(
    fake, new EnrollmentHttpPresenter()
  );

  const result = await controller.handle({
    params: { offeringId: "O-17" },
    headers: { "idempotency-key": "REQ-17" },
    principal: null
  });

  expect(result.statusCode).toBe(401);
  expect(invoked).toBe(false);
});
```

Controller tests do not need a database because they only verify **translation and access control at the boundary**. These tests also do not prove that real middleware authenticates tokens properly; integration/E2E tests are required to verify principal construction from valid tokens.

### 14.2. Testing the Presenter with Pure Results

```typescript
// tests/EnrollmentHttpPresenter.test.ts
import { expect, it } from "vitest";
import { EnrollmentHttpPresenter }
  from "../adapters/http/EnrollmentHttpPresenter";

it("distinguishes offering full from offering not found", () => {
  const presenter = new EnrollmentHttpPresenter();

  expect(presenter.present({ kind: "OFFERING_FULL" }))
    .toEqual({
      statusCode: 409,
      body: { error: { code: "OFFERING_FULL" } }
    });

  expect(presenter.present({ kind: "OFFERING_NOT_FOUND" }))
    .toEqual({
      statusCode: 404,
      body: { error: { code: "OFFERING_NOT_FOUND" } }
    });
});

it("does not assert success when outcome is unknown", () => {
  const response = new EnrollmentHttpPresenter().present({
    kind: "OUTCOME_UNKNOWN",
    requestId: "REQ-17"
  });

  expect(response.statusCode).toBe(503);
  expect(response.body).toMatchObject({
    error: {
      code: "OUTCOME_UNKNOWN",
      requestId: "REQ-17"
    }
  });
});
```

Presenter tests should verify that sensitive fields **are not leaked** in the body, error codes remain stable, and the client can reuse the request ID on retry.

### 14.3. Testing Mappers and the SQL Adapter Contract

A mapper test can look like:

```typescript
// tests/EnrollmentRowMapper.test.ts
import { expect, it } from "vitest";
import { Enrollment } from "../domain/enrollments/Enrollment";
import { toInsertRow }
  from "../adapters/persistence/EnrollmentRowMapper";

it("maps PENDING domain entity to storage structure", () => {
  const domain = Enrollment.request({
    id: "E-9",
    offeringId: "O-17",
    learnerId: "L-9",
    requestedAtEpochMs: 1780000000000
  });

  expect(toInsertRow(domain)).toEqual({
    enrollment_id: "E-9",
    offering_id: "O-17",
    learner_id: "L-9",
    status_code: "PENDING",
    requested_at_epoch_ms: 1780000000000
  });
});
```

However, mapper tests **cannot prove** that production SQL prevents duplicate enrollments under concurrency. Real SQL adapters require integration/contract tests: 20 requests competing for one seat, replaying the same request ID after restart, losing connection after COMMIT, unique constraint errors, read-back verification, and malformed row data. **Fakes cannot substitute for testing persistence-level guarantees**.

### 14.4. Architecture Tests Prevent Boundary Erosion

Rules can be checked with dependency linters, static analysis, or language-appropriate tooling:

```text
domain/**       MUST NOT import adapters/**, infrastructure/**, express, prisma...
application/**  MUST NOT import adapters/**, infrastructure/**, express, prisma...
adapters/http/**          MAY import application contracts
adapters/persistence/**   MAY import domain + application output ports
bootstrap/**              MAY import application + adapters
```

Folder separation **does not automatically enforce the Dependency Rule**: if `application/RequestEnrollment.ts` imports `SqlEnrollmentWriteAdapter` directly, the dependency direction is still wrong even if the folder names look standard.

## 15. Mapping Scenarios That Require Careful Thought

### 15.1. Nulls and Missing Data

An API may distinguish between **an omitted field**, `null`, and an empty string. The domain may treat them as three different states or reject all of them. A mapper should not arbitrarily turn `null` into `""`, because doing so can turn a data error into a seemingly valid value.

### 15.2. Units, Currencies, and Time

If a database stores `amount_cents` while the domain uses `Money`, the adapter must know the **minor unit for that currency**. Avoid converting to `double` and rounding without explicit rules. Timestamps like `2026-12-10T08:00:00+07:00` must be distinguished from a timezone-less `LocalDate`; mapping must not silently shift business deadlines.

### 15.3. Schema Versioning and Backward Compatibility

Older clients might send `courseId` while newer clients send `offeringId`; the system can support both at the adapter during a transition period, but should normalize to **a single unified domain concept**. Similarly, an older SQL schema might have `status_code="W"` while a newer schema uses `PENDING`. That is a mapping/compatibility concern, not a reason for the domain to retain every historical status code.

### 15.4. Pagination and Read Queries

Query output ports such as `ListEnrollmentSummaries` can return specialized read models. Adapters map pagination cursors, filters, and sorting from HTTP to the application contract; database adapters map them to appropriate queries and indexes. **Do not push raw Prisma query objects or MongoDB filters into use cases** just because it saves code initially.

### 15.5. Asynchrony and Eventual Consistency

If a broker only acknowledges "message received" while the use case expects "enrollment completed," the adapter does not satisfy the contract. You may need an **outbox, inbox/dedupe, polling, or a use case returning `ACCEPTED_FOR_PROCESSING`**. Differences in guarantee levels are **semantic changes**, not class-renaming changes.

### 15.6. Changing Frameworks

When switching from Express to Fastify/NestJS, HTTP request structures or DI adapters may change. If commands/results and entities remain unchanged, business policy can stay intact. When switching from PostgreSQL to a partner API, verify **output port guarantees** before considering the two implementations equivalent.

## 16. Common Architectural Mistakes in the Interface Adapter Layer

| Symptom | Consequence | Adjustment |
| --- | --- | --- |
| Controller computes seat eligibility, runs transactions, and sends emails | An HTTP route doubles as the use case; hard to reuse/test | Extract orchestration to use case, storage to port/adapter |
| Use case accepts `Express.Request` or `HttpServletRequest` | Couples policy to HTTP | Use framework-independent input models |
| Domain entity has `@Entity` or returns `PrismaModel` outward | Couples policy to ORM and schema | Separate persistence models/mappers when needed |
| Repository port throws raw `SQLException` | Application must know driver details to handle errors | Map to neutral errors/outcomes |
| Presenter queries SQL to decide status | Display layer can alter business interpretation | Use output models from use cases or dedicated read use cases |
| Mapping all adapter errors to HTTP 500 | Loses distinction between business errors, auth errors, and commit-unknown | Build an error taxonomy and tested presenter mappings |
| Mapping `202 Accepted` from partner to `COMPLETED` | Promises an unproven outcome | Keep processing/unknown status or revise contract |
| Controller trusts `learnerId` in request body | Users can impersonate others | Use trusted principal; enforce authorization checks |
| Mapper ignores unknown enums and defaults to `PENDING` | Corrupts data and hides migration bugs | Explicitly reject/log integration errors |
| Instantiating `new SqlAdapter()` directly inside use case | Violates dependency inversion | Wire implementations at the composition root |
| Adding an adapter just to wrap a one-line call with no translation | Adds useless boilerplate | Separate only where there is a clear responsibility boundary or test/swap need |
| Unit tests with fakes pass, real transactions untested | Race conditions or idempotency remain broken | Run integration/contract tests against appropriate infrastructure |
| All controllers share one `GenericSaveService` | Business intent obscured by CRUD | Design ports around use cases and needed capabilities |

## 17. Workflow for Designing an Interface Adapter from Requirements

A practical workflow for real-world projects:

1. **Lock down the business goal:** what does the actor want to achieve, and what postcondition confirms success? For example: "enrollment request accepted in `PENDING` state."
2. **Define input/output boundaries:** commands, results, errors, semantics, and data units; place no framework types here.
3. **Identify trusted data sources:** auth principal, request ID, canonical clock, reconciliation sources; distinguish user input from server-derived data.
4. **Place policy on the inside:** entities/value objects, domain policies, and orchestrating use cases; identify invariants and required consistency levels.
5. **Design output ports from needs:** operations and results with business names, plus commit, idempotency, and concurrency guarantees where needed.
6. **Write input adapters:** parse protocol, validate structure, construct commands, call input ports.
7. **Write presenters:** map output results to HTTP/CLI/view models without altering result semantics.
8. **Write gateways/mappers:** convert domain data to rows/API DTOs, fulfill port contracts via frameworks/drivers.
9. **Wire at the composition root:** choose implementations and configurations without importing outward dependencies into the application.
10. **Test each boundary:** unit tests for mapping, fake-port use case tests, real-adapter contract tests, architecture lint rules, and security E2E tests.
11. **Test hypothetical changes:** swap a route, schema, or framework and observe what must change. If domain policy has to change just because a protocol changed, re-examine the boundary.

### Decision Evaluation Matrix

| Question | If "yes" | Where to consider |
| --- | --- | --- |
| Does the information involve HTTP statuses, routes, cookies, or JSON? | Protocol detail | Input adapter / presenter |
| Does the information involve SQLSTATE, columns, transaction APIs, or ORM proxies? | Storage detail | Output adapter / gateway |
| Does the logic decide whether enrollment is allowed? | Business rule | Use case / domain policy |
| Does the logic only convert `snake_case` to `camelCase`? | Structural mapping | Adapter mapper |
| Does the logic determine currency units, date types, or partner enums? | Needs domain semantic alignment | Settle policy inside, map at adapter |
| Must the same behavior be invoked from both CLI and HTTP? | One use case, multiple input adapters | Share input port |
| Need to replace SQL with an API without changing the use case? | Multiple output adapters | Verify **guarantees**, not just method signatures |
| Need to instantiate implementations at runtime? | Wiring | Composition root |

## 18. Practice Exercises and Self-Check Questions

**Exercise A — Identify boundaries.** An `EnrollmentController` reads a JWT, queries `CourseOfferingJpaEntity`, calls `entityManager.persist`, calculates tuition, and returns `201`. Classify each operation into input adapter, use case/domain, output port, persistence adapter, and presenter. Propose suitable class/port names and import directions.

**Exercise B — Two-way mapping.** The API uses `learner_id`, `offering_id`, and `requested_at`; the domain uses `learnerId`, `offeringId`, `requestedAtEpochMs`; the DB uses `learner_fk`, `offering_fk`, and `created_epoch_ms`. Design mappers at the proper boundaries, and explain how to handle invalid dates and `null` fields.

**Exercise C — Security.** A client sends a `learnerId` in the body that differs from the authenticated principal. Which controller is allowed to pass which value to the input boundary? If staff should be able to enroll learners on their behalf, at which layer should permissions be expanded so the controller does not become the home of business rules?

**Exercise D — Faithful presenter.** The use case returns `{ kind: "ACCEPTED", status: "PENDING" }`, but the UI wants to display "Enrollment succeeded and confirmed." Explain why the presenter must not do this, and how the output contract should change if a subsequent confirmation step actually exists.

**Exercise E — Replacing persistence.** `SqlEnrollmentWriteAdapter` guarantees atomicity and replay by request ID. A partner API only returns `202 Accepted`. Explain why the new implementation is **not yet** a valid replacement, and propose how to verify the outcome or design a more honest contract.

**Exercise F — Boundary testing.** Write a unit test ensuring a missing `Idempotency-Key` does not invoke the use case, presenter tests for `OFFERING_FULL`/`OUTCOME_UNKNOWN`, and an integration test for 20 learners competing for one seat. State what fakes cannot prove.

**Exercise G — Translating partner terminology.** An external API uses `state="W"` or `"S"`. You do not yet have documentation confirming whether `S` means "confirmed" or "request submitted." May the adapter assume `S` maps to `CONFIRMED`? Explain how to handle unverified enums.

### Self-Check Questions

1. Why is sharing the same TypeScript interface not enough to prove two output adapters are safe substitutes?
2. Does a runtime call from a use case to a SQL adapter violate the Dependency Rule? Distinguish call direction from import direction.
3. What should a controller validate before calling an input port? Which rules belong in the application/domain?
4. How does a presenter differ from entity methods and views?
5. May a persistence mapper import a domain entity? May a domain entity import a mapper?
6. Why is `OUTCOME_UNKNOWN` different from `OFFERING_FULL`, and how should a presenter reflect that?
7. When does an integration adapter need an Anti-Corruption Layer, and does an ACL automatically guarantee atomicity?
8. If migrating from HTTP to CLI, which components should change and which should stay the same?
9. Why is the composition root allowed to know both adapters and use cases, whereas use cases must not instantiate adapters directly?
10. Which test proves JSON mapping is correct, and which test proves capacity is not exceeded under concurrency?

## 19. Conclusion

**The Interface Adapter is a two-way translation layer**: from HTTP, UI, CLI, or messages into input models the application understands; from application results into user-appropriate outputs; and from use case output ports into SQL, ORMs, partner APIs, or other infrastructure mechanisms. Controllers, presenters, gateways, and mappers can be organized differently, but all share the duty of **preserving semantic and dependency boundaries**.

A good adapter does more than rename data fields. It **preserves the preconditions, outcomes, errors, and guarantees required by the inner contract**; it does not invent business judgments, leak frameworks into the domain, or claim "succeeded" when the system only knows "accepted for processing." Combining input/output boundaries, the Dependency Rule, a composition root, and boundary-level testing allows a system to swap UIs, databases, or frameworks **while keeping business policy intact**.
