# Responsibilities of the Infrastructure Layer: Providing Technical Mechanisms

In Clean Architecture, the **infrastructure layer** is responsible for providing concrete mechanisms through which the application interacts with the outside world: persisting data, sending network requests, publishing messages, reading files, supplying time, logging, loading configuration, and working with SDKs or frameworks. This is where decisions such as using PostgreSQL, Redis, Kafka, or a payment provider are realized in code.

The essential point is distinguishing **business policy** from **execution mechanism**:

- **Policy** answers *what the system must decide, when, and by what rules*; it typically lives in entities and use cases.
- **Technical mechanism** answers *how to execute storage, communication, resource access, or integration using a concrete technology*; it is typically provided by infrastructure.
- **Boundary/port** is the contract allowing a use case to request a technical capability without depending directly on an implementation.
- **Composition root** selects real implementations and wires objects together at application startup.

This lesson in the **Policies and Layers** section explains the responsibilities, limits, interfaces, and testing strategies for the infrastructure layer, enabling you to apply the **Dependency Rule** properly so the system remains easier to evolve.

## 1. Where does Infrastructure sit in Clean Architecture?

Clean Architecture typically describes concentric rings from inside out: **Entities → Use Cases → Interface Adapters → Frameworks & Drivers**. In practical project layouts, the term `infrastructure` usually refers to technical mechanism implementations in the outer rings—especially persistence, messaging, filesystems, and service integrations.

Do not treat `infrastructure` as a mandatory ring name or a catch-all bucket for *everything* outside the domain. For instance, HTTP controllers are commonly grouped under **input adapters**, while server configuration and database drivers sit in the framework/driver layer; folder structures vary across projects. What must be preserved is **the direction of source-code dependencies**.

```mermaid
flowchart TB
    subgraph Inside["Inner policies"]
        Domain["Order entity (domain)"]
        UseCase["CreateOrder use case (application)"]
        Port["OrderWriter port (application)"]
        ClockPort["Clock port (application)"]
        UseCase --> Domain
        UseCase --> Port
        UseCase --> ClockPort
    end
    subgraph Outside["Outer adapters and mechanisms"]
        Http["HTTP input adapter"]
        Store["PostgresOrderWriter"]
        Clock["SystemClock"]
        Driver["SQL driver"]
        Database[("PostgreSQL")]
        Http --> UseCase
        Store --> Port
        Store --> Domain
        Clock --> ClockPort
        Store --> Driver
        Driver --> Database
    end
    Root["Composition root / bootstrap"] --> Http
    Root --> UseCase
    Root --> Store
    Root --> Clock
```

**Arrows denote source-code dependencies**, except the edge from driver to database, which is a runtime resource usage relationship. The diagram places both kinds side-by-side to show the big picture; when auditing imports in code, inspect only the edges between code modules.

For example, `CreateOrder` knows the `OrderWriter` interface but does not know the `PostgresOrderWriter` class. The SQL adapter knows and implements `OrderWriter`. When the use case calls `writer.save(order)`, the runtime instance is `PostgresOrderWriter`, yet the use case's source code still depends **inward**. That is the practical meaning of **Dependency Inversion**.

## 2. Technical mechanisms commonly provided by infrastructure

| Mechanism group | What infrastructure does | Where policy should stay |
| --- | --- | --- |
| **Persistence**: SQL, NoSQL, object storage | Create connections, run queries, map rows/documents, manage drivers, handle transactions per contract | Decide which objects to persist, business invariants, when state transitions are allowed |
| **External services and SDKs** | Send HTTP/gRPC requests, sign requests, serialize payloads, translate responses, manage timeouts | Decide when payment is needed, send requests, or reject an operation |
| **Messaging and background jobs** | Publish/consume messages, choose brokers, handle event formats, acknowledge delivery, store outbox if needed | Event meaning, emission conditions, ordering, and consistency required by the use case |
| **Files and binary data** | Read/write files, upload to S3 or blob storage, manage paths, convert formats | Rules on which documents are accepted, who has access, and when to store |
| **Time, IDs, randomness** | Provide system clock, UUID generator, or appropriate entropy sources | Expiration rules, valid identifier rules, time-dependent business behavior |
| **Caching and access optimization** | Perform cache get/set, technical TTLs, indexing, connection pooling, batch I/O | Acceptable data freshness, conditions requiring reads from the primary source |
| **Observability and operations** | Logs, traces, metrics, health checks, telemetry exporters | Business event semantics, domain decision thresholds where applicable |
| **Technical security** | Manage secrets, TLS clients, storage encryption, verify signatures or tokens at boundaries | Authorization decisions, approval conditions, and permitted action rules |

This table shows a **division of responsibilities**, not a mandate that every project build every adapter kind. An application that does not use a message broker does not need a port/publisher just to "fill out the layers."

### 2.1. Persistence: storage is an implementation detail, not a policy decision-maker

Infrastructure may:

1. Implement `save(order)` with SQL `INSERT` or NoSQL write commands.
2. Map between `Order` and rows in the `orders` table.
3. Coordinate transactions and translate technical errors into agreed outcomes/errors per contract.
4. Manage connections, migrations, indexes, and DBMS-specific query characteristics.

Domain or application must decide whether an order is valid, who can cancel it, and state transition conditions. For example, enforcing "shipped orders cannot change shipping address" is a **policy** and should not live solely inside `PostgresOrderWriter`.

The database can still use `CHECK`, `UNIQUE`, foreign keys, and transactions to **protect integrity at the storage level**. Such constraints reinforce policies rather than replacing rules expressed where business readers can understand and test them independently.

### 2.2. External system integration: isolating vendor language

Payment, email, or shipping adapters may handle:

- Translating internal requests into the vendor's proprietary API format.
- Managing authentication, tokens, HTTP status codes, timeouts, and rate limits.
- Mapping responses and technical errors into outcomes accepted by the application contract.
- Performing retries, circuit breaking, or idempotency handling suited to the task's semantics.

The use case decides **when** to call the payment gateway, **how much** to charge, and **which outcome** leads to which business state. Adapters should never unilaterally apply a discount, alter amounts, or decide whether a customer qualifies for a refund.

### 2.3. Shared mechanisms do not imply global business policies

Logging, metrics, configuration, and caching often serve many use cases. They can be implemented as shared libraries, middleware, or shared adapters. However, reuse of a mechanism across modules does not make it a domain policy.

For example, **logging a request** is technical activity; **recording a legally significant financial ledger entry** may be domain logic requiring its own model and guarantees. Likewise, verifying a JWT signature is technical, whereas deciding whether a specific employee may approve a specific refund depends on application authorization rules.

## 3. Ports are the boundary between use case needs and implementations

The infrastructure layer typically **implements output ports** defined on the inside. A port is not an arbitrary mirror of an SDK's operations. It describes the exact capability that policies require.

For example, application can define an output port (excerpted from the full example in Section 4):

```typescript
// application/orders/ports.ts
import type { Order } from "../../domain/Order";

export interface OrderWriter {
  save(order: Order): Promise<void>;
}
```

This port states: "The application needs to save an Order." It does not prescribe SQL, a database client, tables, or an ORM. Infrastructure provides `PostgresOrderWriter implements OrderWriter`, converts `Order` into a parameterized `INSERT`, and calls the driver. The full source code and composition root are shown in Section 4.

**Do not pass technical types across the application boundary.** Signatures like `save(order: PrismaOrderModel)`, `find(id): Promise<SqlRow>`, or `execute(query: KnexQueryBuilder)` expose storage technology to the core and make swapping adapters difficult. Contracts must also specify semantics: create vs. overwrite, duplicate ID detection, and what counts as success.

### Who owns the interface?

In many cases, the use case is the party **requiring** the behavior, so application owns `OrderWriter`. For a contract representing a core domain need, it can live in the domain. The non-negotiable rule is that **adapters depend on inner contracts**, never the reverse.

```text
CORRECT:
application/CreateOrder ──> application/OrderWriter
infrastructure/PostgresOrderWriter ──> application/OrderWriter

WRONG:
application/CreateOrder ──> infrastructure/PostgresOrderWriter
application/CreateOrder ──> infrastructure/PrismaRepositoryInterface
```

Putting the word `Interface` in a name is not enough; verify **which module owns the interface and what types it exposes**.

## 4. End-to-end example: creating an order and saving to PostgreSQL

The simple example below shows how a use case requests persistence without knowing SQL. Assumed rules: order ID must not be blank, and total amount (in the smallest currency unit) must be a positive safe integer.

### 4.1. Domain defines the policy

```typescript
// domain/Order.ts
export class Order {
  private constructor(
    public readonly id: string,
    public readonly totalCents: number,
    public readonly createdAt: Date
  ) {}

  static create(
    input: { id: string; totalCents: number },
    createdAt: Date
  ): Order {
    if (!input.id.trim()) {
      throw new Error("ORDER_ID_REQUIRED");
    }
    if (!Number.isSafeInteger(input.totalCents) || input.totalCents <= 0) {
      throw new Error("INVALID_ORDER_TOTAL");
    }
    return new Order(
      input.id.trim(),
      input.totalCents,
      new Date(createdAt.getTime())
    );
  }
}
```

`Order` imports no database client, HTTP library, runtime environment, or DI framework. `createdAt` is supplied externally rather than reading the system clock directly inside the entity, making tests predictable.

### 4.2. Application knows only the capabilities it needs

```typescript
// application/orders/ports.ts
import type { Order } from "../../domain/Order";

export interface OrderWriter {
  save(order: Order): Promise<void>;
}

export interface Clock {
  now(): Date;
}
```

```typescript
// application/orders/CreateOrder.ts
import { Order } from "../../domain/Order";
import type { OrderWriter, Clock } from "./ports";

export class CreateOrder {
  constructor(
    private readonly orders: OrderWriter,
    private readonly clock: Clock
  ) {}

  async execute(input: {
    id: string;
    totalCents: number;
  }): Promise<{ id: string }> {
    const order = Order.create(input, this.clock.now());
    await this.orders.save(order);
    return { id: order.id };
  }
}
```

The use case **decides to create a valid order and request saving it**; it does not decide how to open database connections, assemble SQL, or handle network packets. The Dependency Rule holds because `CreateOrder` imports only the domain and application ports.

### 4.3. Infrastructure provides implementations

```typescript
// infrastructure/persistence/PostgresOrderWriter.ts
import type { OrderWriter } from "../../application/orders/ports";
import type { Order } from "../../domain/Order";

// Can be implemented using a concrete PostgreSQL driver.
export interface SqlExecutor {
  execute(sql: string, values: readonly unknown[]): Promise<void>;
}

export class PostgresOrderWriter implements OrderWriter {
  constructor(private readonly client: SqlExecutor) {}

  async save(order: Order): Promise<void> {
    await this.client.execute(
      "INSERT INTO orders (id, total_cents, created_at) VALUES ($1, $2, $3)",
      [order.id, order.totalCents, order.createdAt]
    );
  }
}
```

```typescript
// infrastructure/time/SystemClock.ts
import type { Clock } from "../../application/orders/ports";

export class SystemClock implements Clock {
  now(): Date {
    return new Date();
  }
}
```

SQL and system time are **mechanisms**. Swapping PostgreSQL for another suitable adapter or using a fake clock in tests requires no policy changes. SQL statements, data-type mappings, and connection management are tested in the infrastructure layer.

### 4.4. Composition root connects the layers

```typescript
// bootstrap/createOrderUseCase.ts (wiring illustration)
import { CreateOrder } from "../application/orders/CreateOrder";
import { PostgresOrderWriter } from "../infrastructure/persistence/PostgresOrderWriter";
import { SystemClock } from "../infrastructure/time/SystemClock";
import type { SqlExecutor } from "../infrastructure/persistence/PostgresOrderWriter";

export function createOrderUseCase(client: SqlExecutor): CreateOrder {
  const orders = new PostgresOrderWriter(client);
  const clock = new SystemClock();
  return new CreateOrder(orders, clock);
}
```

Startup code is responsible for creating the real `client` with proper connection settings, secrets, and lifecycle before passing it into the factory. The composition root may know both use cases and adapters; **use cases never import the composition root**.

Runtime call flow and source dependency flow point in different directions:

```mermaid
sequenceDiagram
    participant H as HTTP input adapter
    participant U as CreateOrder
    participant P as PostgresOrderWriter
    participant D as PostgreSQL
    H->>U: execute(input)
    U->>U: Order.create(...) + enforce rules
    U->>P: save(order) via OrderWriter
    P->>D: parameterized INSERT
    D-->>P: result
    P-->>U: complete
    U-->>H: { id }
```

At runtime, calls flow **from use case out to adapter**. Yet imports and type references are `CreateOrder → OrderWriter` and `PostgresOrderWriter → OrderWriter`. That is dependency inversion at the boundary—there is no contradiction between the two diagrams.

### 4.5. How far does infrastructure responsibility extend in the example?

| Change or scenario | Primary place | Rationale |
| --- | --- | --- |
| Total must be positive | `Order` | Business invariant |
| Where creation timestamp is obtained | `SystemClock` | Time-providing mechanism |
| When to create an order and request saving | `CreateOrder` | Use case orchestration |
| SQL `INSERT`, table name, and column types | `PostgresOrderWriter` | Persistence detail |
| Choosing PostgreSQL or an in-memory adapter | Composition root | Runtime implementation configuration |
| How duplicate order ID is reported | Application contract + adapter error mapping | Policy needs stable meaning; adapter catches technical constraint errors |
| DB connection drops mid-operation | Adapter and operational layer; use case handles outcome per contract | Retries, timeouts, and response decisions must be coordinated |
| Adding max-total rule per customer tier | Domain/application | Do not bury business policy inside SQL statements |

## 5. Error handling, transactions, and reliability at the infrastructure boundary

Simply writing `implements OrderWriter` is not enough for a maintainable system. Ports also need clear agreement on **operation semantics**.

### 5.1. Classifying errors to prevent framework leakage

Database outputs may include duplicate-key codes, timeouts, lost connections, or deadlocks. Infrastructure should translate them into errors or outcomes matching the contract understood inside.

For example, application may define `OrderAlreadyExists` as a business case the use case distinguishes. The adapter catches PostgreSQL's unique constraint error and maps it to `OrderAlreadyExists` once verified to be the order-ID collision. Other infrastructure errors can be represented as transient or unavailable errors so the application can react sensibly.

**Do not catch all errors and return "order created" or turn every error into "order already exists."** Doing so loses diagnostic information and causes incorrect behavior. Conversely, application must not depend directly on `PrismaClientKnownRequestError` or driver-specific error codes. Preserve enough cause for logging/investigation without leaking sensitive details through the API.

### 5.2. Transactions: technical mechanism realizing atomicity requirements

If a use case requires "saving the order and reserving inventory must **succeed together or fail together**," that atomicity requirement is **business/application semantics**. Infrastructure implements the corresponding transaction using a DB transaction, unit-of-work adapter, or environment-appropriate mechanism.

Do not let the use case import `BEGIN TRANSACTION` or pass `PrismaTransactionClient` through entities. Instead, design a port/boundary expressing the required atomic scope. An adapter can expose a single transactional operation when the use case needs one cohesive action.

If two operations span **multiple systems** (e.g., a database and a payment API), a DB transaction does not automatically make both atomic. When needed, design outboxes, idempotency, bounded retries, compensating workflows, or asynchronous handling. This architectural decision ties together **business consistency goals** and **real infrastructure capabilities**.

### 5.3. Timeouts, retries, and idempotency must not alter business meaning

- **Timeouts** on HTTP clients, DB drivers, or brokers are technical mechanisms; the use case may need to distinguish transient failures from definite failures.
- **Retries** are safe for reads or idempotent writes, but dangerous if a resend creates duplicate charges or orders.
- **Idempotency keys** can be built and stored in infrastructure, yet the requirement "repeating the same command must produce the same business effect" must be defined at the application level.
- **Circuit breakers and rate limiters** protect resources, while considering which failure behavior is acceptable to the use case.

Infrastructure should never arbitrarily retry every operation indefinitely or assume external systems always respond instantly.

## 6. Mapping, configuration, and boundaries that blur easily

### 6.1. Translating between business models and technical models

A database row might look like:

```json
{
  "order_id": "ORD-42",
  "total_cents": 9500,
  "created_at": "2026-12-01T12:00:00.000Z"
}
```

The domain may use `Order` with fields `id`, `totalCents`, `createdAt` and its own invariants. The adapter is the right place to map between the two representations. **Do not force the domain to add ORM annotations merely so a driver knows column names or serialization metadata.**

Sometimes reporting queries need only minimal DTOs rather than behavior-rich entities. A dedicated **read port / read model** can be designed for the use case and backed by optimized queries. Clean Architecture does not require every query to route through the same entity or a generic repository.

### 6.2. Configuration and secrets belong to startup/infrastructure

Database URLs, credentials, API keys, pool sizes, endpoints, and certificates are implementation details. They are normally read from environment/config managers/secret stores at bootstrap or in infrastructure.

Domain and use cases do not need to know `process.env.DB_URL` or vendor secret names. For parameters that genuinely drive **policy** (such as an approval threshold), application should receive configuration already interpreted as business-meaningful values or contracts—not scatter environment variable reads across use cases.

### 6.3. Security and observability should be partitioned by meaning

- Infrastructure can verify TLS, message signatures, network-boundary tokens, encrypt stored data, and emit telemetry.
- Application decides authorization to execute a use case: "may this user modify this order?"
- Domain enforces business invariants whether requests arrive via web, batch job, or message consumer.
- Both adapters and use cases can emit events at their appropriate levels, without letting logs/metrics alter business decisions or leak sensitive data.

### 6.4. Infrastructure code still requires clean design

"Infrastructure is a detail" **does not mean infrastructure is unimportant**. Adapters can contain complex technical logic: pagination, batch updates, deadlock retries, schema mapping, cache invalidation, or network error handling. These require serious testing, performance measurement, and operations.

What to avoid is **infecting adapters with business policies**. Test a piece of logic with the question: if PostgreSQL were replaced with another technology while keeping the business unchanged, would this logic still have to remain intact? If yes, it likely belongs inside; if it relates only to SQL syntax or connections, it belongs in infrastructure. This is a heuristic, not a substitute for analyzing responsibilities case by case.

## 7. Misplaced design patterns and how to fix them

| Symptom | Problem | Fix |
| --- | --- | --- |
| `CreateOrder` directly imports `PrismaClient` | Application depends on external technology | Define an application port and move queries into an adapter |
| `PostgresOrderWriter` decides pricing, promotions, or refund eligibility | Business logic locked into the database implementation | Move decisions to domain/use case; adapter executes operations only |
| Port returns ORM entities or accepts HTTP requests | Framework types leak across the boundary | Use inner entities/DTOs/contracts; map inside the adapter |
| Every class has a matching interface even with no variation boundary | Higher reading and maintenance cost with little gain | Create ports where they protect policy or enable substitution/testing |
| Every database error becomes one generic business error | Loss of diagnostic clarity and wrong reactions | Design an error taxonomy; map conditionally and preserve technical cause in logs |
| Calling DB then broker sequentially and treating it as one transaction | DB write can succeed while message publish fails | Clarify consistency needs; consider outbox and asynchronous processing |
| Infinite retries on payment commands | Risk of duplicate side effects and prolonged incidents | Specify idempotency, retry budgets, and uncertain-outcome handling |
| Each use case creates connections or reads environment variables | Scattered infrastructure dependencies, hard to test or reconfigure | Manage lifetime and wiring in the composition root |
| Testing use cases with mocks only, skipping adapter integration tests | SQL, mappings, serialization, or migrations can be broken | Test real adapters against appropriate technical dependencies |
| Changing databases forces editing all entities and use cases | Boundary leaks technical details | Audit port types, mappings, imports, and contract semantics |

## 8. Testing infrastructure responsibilities

Layer separation yields two test categories with distinct goals.

### 8.1. Policy unit tests: replacing infrastructure with fakes

```typescript
// tests/CreateOrder.test.ts (illustrative with Vitest)
import { expect, it } from "vitest";
import { CreateOrder } from "../application/orders/CreateOrder";
import type { OrderWriter, Clock } from "../application/orders/ports";
import type { Order } from "../domain/Order";

class FakeWriter implements OrderWriter {
  readonly saved: Order[] = [];
  async save(order: Order): Promise<void> {
    this.saved.push(order);
  }
}

class FixedClock implements Clock {
  now(): Date {
    return new Date("2026-12-01T00:00:00.000Z");
  }
}

it("saves a valid order without PostgreSQL", async () => {
  const writer = new FakeWriter();
  const useCase = new CreateOrder(writer, new FixedClock());

  const result = await useCase.execute({
    id: "ORD-42",
    totalCents: 9500
  });

  expect(result.id).toBe("ORD-42");
  expect(writer.saved).toHaveLength(1);
  expect(writer.saved[0].createdAt.toISOString())
    .toBe("2026-12-01T00:00:00.000Z");
});
```

Fakes implement **the exact ports owned by application**. Unit tests verify rules and orchestration without running a database; cases for blank order IDs and invalid totals can be added to confirm `save()` is not called.

### 8.2. Integration tests for real mechanisms

Worthwhile checks for `PostgresOrderWriter`:

1. Run `save()` against an appropriate PostgreSQL instance and verify rows are stored in the right columns, types, and timezones.
2. Verify unique constraints, network failures, timeouts, and how the adapter maps errors onto the contract.
3. Verify transactions, rollbacks, queries, and compatible migrations—not merely asserting that a mocked `execute()` was invoked.
4. For messaging: verify serialization, schema compatibility, acknowledgments, and retry/idempotency.
5. For external services: verify HTTP/status/error mapping contracts using a sandbox, reliable stub, or appropriate contract tests.

Use case unit tests **do not replace integration tests** for adapters; adapter integration tests do not replace business rule testing. Combining test layers isolates failures cleanly and keeps tests independent of unrelated components.

### 8.3. Enforcing the Dependency Rule at the source-code level

Rules can be enforced in code reviews or via architecture analysis tools:

- `domain` imports no `application`, `infrastructure`, adapters, or frameworks.
- `application` imports no drivers, ORMs, external SDKs, or concrete implementations.
- `infrastructure` may import inner ports and technical libraries.
- Composition root may import both adapters and use cases to wire dependencies.
- DTOs/ports do not expose external technology types if policies must remain independent of them.

Rules should check **types, base classes, decorators, and transitive imports**. Clean folder names with broken import boundaries are still wrong dependencies.

## 9. Incremental adoption in a tightly coupled system

Suppose a controller queries SQL directly, checks order conditions, and sends email. You can improve it step by step:

1. **Identify policies:** extract invariants and processing conditions into entities or use cases; write tests capturing current behavior before restructuring.
2. **Identify needed external behaviors:** e.g., `OrderReader`, `OrderWriter`, `NotificationSender`, and `Clock`; create ports only for real needs.
3. **Define inner contracts:** method names, inputs/outputs, and error meanings must serve the use case rather than copying ORM/SDK APIs.
4. **Move mechanisms into adapters:** gather SQL, connection config, mapping, and SMTP/API clients into the corresponding infrastructure parts.
5. **Wire in the composition root:** instantiate adapters, manage lifetimes, and inject implementations; remove database client instantiation from use cases.
6. **Test both sides of boundaries:** unit tests with fake ports; integration tests for SQL, HTTP, and messaging; error and transaction cases.
7. **Measure results after real changes:** inspect which modules and tests are affected when swapping an adapter or adding an input channel. Expand abstractions only when the benefit is clear.

There is no need to migrate an entire legacy system in one shot. Start with a high-rule, frequently changing **vertical slice**, then reuse the structure where genuinely needed.

## 10. Responsibility identification exercise

For an order management system, identify the best place for each requirement:

| Requirement | Primary location |
| --- | --- |
| Completed orders cannot revert to "draft" | Domain/entity |
| When user confirms valid order, run order creation use case | Application/use case |
| Convert `Order` to a row and run parameterized `INSERT` | Infrastructure/persistence adapter |
| Automatically attach trace ID to HTTP requests and call tracing SDK | Appropriate infrastructure/middleware |
| Select PostgreSQL implementation for production environment | Composition root/bootstrap |
| Check whether customer belongs to a free-shipping tier | Domain/application |
| Read shipping provider API key from secret store | Infrastructure/bootstrap |
| Prevent duplicate notifications when broker redelivers a message | Application idempotency requirement + infrastructure handling mechanism |
| Decide after how long an order is considered overdue | Domain/application; `Clock` provides real time |
| Test whether `OrderWriter` maps PostgreSQL duplicate-key errors properly | Adapter integration test |

### Self-check questions

1. Why can `CreateOrder` trigger an `INSERT` at runtime without importing the PostgreSQL driver?
2. If `OrderWriter` takes a `PrismaOrderModel` parameter, which boundary is leaking? What type should replace it?
3. Who decides whether a customer receives a refund? Who sends the HTTP request to the payment provider?
4. If a use case persists data and then publishes an event, and publishing fails, can a DB transaction alone solve it? Name an additional mechanism.
5. Why is a fake `OrderWriter` sufficient for certain unit tests yet unable to prove the adapter's SQL query is correct?
6. When replacing Redis with another cache, which components should change? When must data freshness rules still be evaluated in application?

## 11. Conclusion

**Infrastructure provides mechanisms; domain and application hold policies.** Infrastructure turns capabilities requested by use cases into concrete database, network, message broker, filesystem, or operational service calls. Use cases define *what must happen and by what rules*; ports express those needs without tying to technology; adapters *implement* ports; the composition root chooses adapters at runtime.

Separating responsibilities this way **does not eliminate technical complexity**: transactions, error handling, latency, security, and consistency still require design and testing. Clean Architecture's value lies in keeping those volatile details at proper boundaries, obeying the Dependency Rule, and allowing frameworks, databases, or integrations to change with minimal disruption to business policies.
