# Distinguishing Runtime Call Direction from Compile-Time Dependency Direction

In Clean Architecture, the **Dependency Rule** requires source-code dependencies to point **inward**, toward business policies. A commonly confusing situation is: at runtime, a use case has to call a database adapter to persist data; so why do we say the database adapter depends on the use case or an inner port?

The answer lies in separating **runtime call direction** from **source-code/compile-time dependency direction**. These two directions can differ without contradiction. Understanding this distinction helps learners properly design entities, use cases, boundaries, adapters, and composition roots; and verify whether business logic is truly independent of UI, databases, and frameworks.

## 1. Two Different Questions

| Perspective | Question to answer | Basis for determination |
| --- | --- | --- |
| **Runtime call direction** | When a request is processed, which object or component actually invokes a method on which object next? | Call stack, sequence diagram, tracing, objects wired at startup |
| **Compile-time dependency direction** | Which names, types, interfaces, or libraries must component A's source code know to compile/type-check? | `import`, parameter types, return types, inheritance, interfaces, annotations, cross-module references |
| **Data flow direction** | Where do parameters, results, and messages travel? | Input/output, events, DTOs, data streams; can go both ways |

These three perspectives do not have to coincide. **Calling a concrete object at runtime does not mean the source code issuing the call must reference that object's concrete class.**

In Java or C#, source-code dependencies appear explicitly through types referenced during compilation. In TypeScript, `import type` and interface names also represent source-code/type-checking dependencies, even though interfaces may be erased from JavaScript after compilation. For dynamic languages, the same principle still examines **what the source code needs to know**, even without a strict static compile step.

## 2. What Does the Dependency Rule Actually Prescribe?

A system can be divided by responsibility:

- **Entity / domain policy**: stable business rules and invariants, independent of communication protocols and storage.
- **Use case / application policy**: orchestrates application behavior and defines required input/output contracts.
- **Interface adapter**: converts data between the outside world and inner contracts; e.g., HTTP controller, database adapter, message consumer.
- **Framework and driver**: web framework, ORM, database driver, UI system, or specific SDK.
- **Composition root**: the point where objects are instantiated and implementations are wired to contracts required by the inside.

**Rule:** source code in an inner circle must not depend on names, types, or specific implementation details of an outer circle. Source code in an outer circle is allowed to know and use contracts in an inner circle.

For example, a use case can declare that it needs `OrderWriter.save(order)`. It does not need to know `SqlOrderAdapter`, `PrismaClient`, or which SQL table will be used. The storage adapter must know and implement the `OrderWriter` contract defined by the application layer.

The diagram below depicts **source-code dependencies**, not execution order:

```mermaid
flowchart LR
    direction LR
    H["HTTP adapter"] --> U["CreateOrder use case"]
    U --> P["OrderWriter port (application)"]
    U --> E["Order entity (domain)"]
    S["SQL adapter (infrastructure)"] --> P
    S --> E
    R["Composition root (outermost)"] --> H
    R --> U
    R --> S
    style P stroke-width:3px
```

Both the use case and the SQL adapter point to the `OrderWriter` contract. This is the crux of **Dependency Inversion**: the contract is placed and owned by the policy side, while the technical side depends on that contract.

## 3. At Runtime: Calls Go to the Concrete Adapter

Suppose a user sends an HTTP request to create an order. The composition root has wired a `SqlOrderAdapter` into the use case. When the request arrives, actual calls may proceed as follows:

```mermaid
sequenceDiagram
    participant HTTP as HTTP adapter
    participant UC as CreateOrder use case
    participant SQL as SqlOrderAdapter
    participant DB as Database
    HTTP->>UC: execute(command)
    UC->>UC: Order.create(...) / check rules
    UC->>SQL: save(order) via OrderWriter
    SQL->>DB: INSERT order
    DB-->>SQL: write result
    SQL-->>UC: completed
    UC-->>HTTP: use case result
```

In the execution diagram, the call from `CreateOrder` goes **outward**, to the `SqlOrderAdapter` instance. That is normal: the business policy needs to request an I/O operation to complete the use case.

Yet when compiling `CreateOrder`, the source code only needs to know **`OrderWriter`**, not the adapter class. Therefore:

- **Runtime:** `CreateOrder instance → SqlOrderAdapter instance → Database`.
- **Source dependency:** `CreateOrder → OrderWriter` and `SqlOrderAdapter → OrderWriter`.
- **Result:** the use case does not have to import the database, even though at runtime it triggers the persistence operation.

**Do not use arrow direction in a sequence diagram to infer architectural dependency direction.** A sequence diagram shows runtime behavior; a dependency diagram shows which component knows and needs the source code of which component.

## 4. TypeScript Example: Inverting Dependencies with Port and Adapter

Consider an order-creation use case. To keep focus on the Dependency Rule, the example uses a simple rule: order ID must not be empty and total amount must be positive. Each code block below corresponds to **one file** in the project.

### 4.1. Entity in Domain

```typescript
// domain/Order.ts
export class Order {
  private constructor(
    public readonly id: string,
    public readonly total: number
  ) {}

  static create(id: string, total: number): Order {
    if (id.trim().length === 0) {
      throw new Error("Order ID must not be empty");
    }

    if (!Number.isFinite(total) || total <= 0) {
      throw new Error("Order total must be positive");
    }

    return new Order(id, total);
  }
}
```

`Order` does not import controllers, ORMs, HTTP, or application ports. Business rules can be tested in isolation.

### 4.2. Output Port Owned by Application

```typescript
// application/orders/OrderWriter.ts
import type { Order } from "../../domain/Order";

export interface OrderWriter {
  save(order: Order): Promise<void>;
}
```

This is **the contract the application needs**, not an API dictated by the SQL adapter. Changing adapters is not a reason to change the contract if business needs stay the same.

### 4.3. Use Case Knows Only the Contract

```typescript
// application/orders/CreateOrder.ts
import { Order } from "../../domain/Order";
import type { OrderWriter } from "./OrderWriter";

export class CreateOrder {
  constructor(private readonly writer: OrderWriter) {}

  async execute(input: {
    orderId: string;
    total: number;
  }): Promise<void> {
    const order = Order.create(input.orderId, input.total);
    await this.writer.save(order);
  }
}
```

The statement `this.writer.save(order)` actually runs when handling a request. However, the type checker only needs the `OrderWriter` declaration. There is no `import SqlOrderAdapter` in the use case. **A runtime call pointing toward infrastructure does not create an infrastructure dependency in the use case's source code.**

### 4.4. Adapter in Infrastructure Implements the Port

```typescript
// infrastructure/persistence/SqlOrderAdapter.ts
import type { OrderWriter } from "../../application/orders/OrderWriter";
import type { Order } from "../../domain/Order";

type SqlConnection = {
  execute(statement: string, params: readonly unknown[]): Promise<void>;
};

export class SqlOrderAdapter implements OrderWriter {
  constructor(private readonly connection: SqlConnection) {}

  async save(order: Order): Promise<void> {
    await this.connection.execute(
      "INSERT INTO orders (id, total) VALUES ($1, $2)",
      [order.id, order.total]
    );
  }
}
```

The adapter is allowed to know `OrderWriter` and `Order` on the inside, while knowing SQL/driver on the outside. Writing `implements OrderWriter` creates an **adapter → port** dependency, compliant with the Dependency Rule.

In a real project, `SqlConnection` can be wrapped by an adapter for the database library in use; the `$1` placeholder syntax here only illustrates PostgreSQL-style parameterized queries.

### 4.5. Input Adapter and Composition Root

```typescript
// adapters/http/CreateOrderHttpAdapter.ts
import { CreateOrder } from "../../application/orders/CreateOrder";

export class CreateOrderHttpAdapter {
  constructor(private readonly useCase: CreateOrder) {}

  async handle(request: {
    orderId: string;
    total: number;
  }): Promise<{ status: number }> {
    await this.useCase.execute(request);
    return { status: 201 };
  }
}
```

```typescript
// composition-root.ts (illustrating wiring)
import { CreateOrder } from "./application/orders/CreateOrder";
import { SqlOrderAdapter } from "./infrastructure/persistence/SqlOrderAdapter";
import { CreateOrderHttpAdapter } from "./adapters/http/CreateOrderHttpAdapter";

// connection is created from application config and database driver.
const orderWriter = new SqlOrderAdapter(connection);
const createOrder = new CreateOrder(orderWriter);
const endpoint = new CreateOrderHttpAdapter(createOrder);
```

The `composition-root.ts` snippet illustrates dependency wiring, assuming `connection` was created at application startup. This is not a complete HTTP server startup example. The composition root is allowed to import both the use case and adapters to decide which implementation is used at runtime; **the use case must not import the composition root in reverse**.

When calling `new CreateOrder(orderWriter)`, the `SqlOrderAdapter` instance is passed to a parameter typed `OrderWriter`. When `save()` is called, runtime dispatch routes the call to the method of the attached adapter. We can swap the adapter for an in-memory version without editing the use case.

**Distinction to keep in mind:** Dependency Injection is how dependencies are **supplied** when constructing objects. Dependency Inversion is the decision of **where contracts are placed and which way source code depends**. Using a DI container while letting a use case import a concrete ORM class still violates the Dependency Rule.

## 5. Comparing Two Ways to Organize the Same Persistence Requirement

### Tightly Coupled Approach: Both Calls and Dependencies Go Outward

```typescript
// application/orders/CreateOrder.ts -- UNSUITABLE example
import { PrismaClient } from "@prisma/client";

export class CreateOrder {
  constructor(private readonly prisma: PrismaClient) {}

  async execute(input: { orderId: string; total: number }) {
    // Even if placed in application/, the code still knows PrismaClient.
    await this.prisma.order.create({
      data: { id: input.orderId, total: input.total }
    });
  }
}
```

This use case has a source-code dependency on the `PrismaClient` type and the `prisma.order.create` API structure. Changing the ORM or running tests without Prisma will directly affect the application. Moving the file into an `application` folder **does not fix the dependency direction**.

### Inverted Approach: Runtime Still Calls Outward, Source Code Points Inward

```text
Runtime:
HTTP adapter -> CreateOrder -> SqlOrderAdapter -> Database

Source-code dependency:
HTTP adapter    -> CreateOrder
CreateOrder     -> OrderWriter (application)
SqlOrderAdapter -> OrderWriter (application)
CreateOrder     -> Order (domain)
```

When replacing `SqlOrderAdapter` with `InMemoryOrderAdapter` or a remote API adapter, the composition root swaps the object passed into `CreateOrder`; the rules in `Order` and the use case source code stay unchanged **as long as the contract and business semantics do not change**.

| Question | Tightly coupled to ORM | Via port owned by use case |
| --- | --- | --- |
| Does the use case invoke persistence at runtime? | Yes | Yes |
| Does the use case know the specific storage library? | Yes | No |
| Can the adapter be swapped at the composition root? | Difficult, because the use case knows the concrete type | Yes, if the new implementation obeys the port |
| Can policies be tested with a fake adapter? | Usually requires mocking infrastructure classes or running a DB | Can use a fake satisfying the interface |
| Are integration tests with a real DB still needed? | Yes | Still yes |

**The Dependency Rule protects source-code dependency direction, rather than denying every interaction between business logic and infrastructure.**

## 6. Why Must the Interface Live on the Inside?

Consider placing `OrderWriter` inside the `infrastructure` module:

```text
application/CreateOrder
  └─ import infrastructure/OrderWriter
                           └─ SQL implementation
```

Even though the use case only references an interface, it still imports **an interface belonging to infrastructure**. Application code knows the outer module and is not truly independent of it. This is a contract-placement error, often masked by seeing `Interface` or `Port` in the class name.

The right approach is to let **the party needing the behavior** (the use case) own the abstraction:

```text
application/
  orders/
    CreateOrder
    OrderWriter        <-- inner contract

infrastructure/
  persistence/
    SqlOrderAdapter    --> implements OrderWriter
```

Then the adapter depends on the contract serving business logic. An internal driver change does not force application to change its imports. Ports should express business needs like `save(order)` or `findEligibleOrders(...)` rather than exposing an SQL query builder, a specific transaction handle, or ORM entity structures.

**It is not necessary to create a port for every class.** A pure function performing a calculation in domain can be called directly. Ports are especially valuable at boundaries where a use case needs infrastructure-provided behavior (storage, time, notifications, payments) or where swapping implementations / testing independently is meaningful.

## 7. Scenarios Where Arrows Are Easily Misread

### 7.1. Callbacks and Events Running Counter to Initial Call Order

When a use case registers a callback with an event source, the event source may invoke the callback later. Runtime call direction changes over time, yet source-code dependency direction is still determined by **the data types and modules each side needs to know**. A callback or event interface defined by application can let an adapter report outcomes without forcing application to import a specific event bus.

### 7.2. Framework Actively Calling the Controller

Web frameworks usually receive the request first and then call an adapter handler. Runtime may follow `framework → controller → use case`. That does not mean entities must import the framework. The controller can use the framework in the outer circle, while the use case receives plain input data and returns a result free of framework-specific types.

### 7.3. Dependency Injection Container Instantiating All Objects

A container may make many constructor and resolver calls at startup. Object creation direction does not decide the Dependency Rule. The deciding factor is whether the use case references the container, a service locator, or framework-specific annotations/types in its code. Having the composition root use a framework or container to wire adapters is fine, as long as that dependency does not leak into core policies.

### 7.4. `import type` Emits No JavaScript at Runtime

In TypeScript, `import type { OrderWriter }` may disappear from compiled JavaScript. It still represents a **source-code dependency**: application needs that name and contract for type checking. Conversely, an object can be passed via constructor and invoked at runtime without application importing its constructor's class.

### 7.5. A Library Not Imported Directly Still Leaking into the API

For instance, a use case does not call `PrismaClient` yet its port requires returning `PrismaOrderRecord`, or an entity carries ORM decorators and extends a framework base class. In that case, external technology still leaks into the inner model. You must inspect **data types in method signatures** as well, not just obvious `import` lines.

### 7.6. Data Dependency Does Not Equal Source-Code Dependency

A use case may pass an `Order` to an adapter and receive an asynchronous result. Data travels outward from the use case; that does not prove the use case imports the adapter. Likewise, database results enter application through a port without forcing application to know ORM record types. The adapter is responsible for conversion.

### 7.7. Do Not Confuse Source Dependency with Operational Dependency

A use case that does not import a database driver still **needs a working database** in a given production flow if there is no fallback path. The Dependency Rule reduces **coupling at the source-code/policy level**; it does not automatically eliminate operational constraints, transaction requirements, networking, latency, or external service availability.

## 8. Tests Confirming Independence at the Right Boundary

Because the use case accepts `OrderWriter`, we can replace the SQL adapter with an in-memory implementation in unit tests:

```typescript
// tests/CreateOrder.test.ts (illustrated with Vitest)
import { describe, it, expect } from "vitest";
import { CreateOrder } from "../application/orders/CreateOrder";
import type { OrderWriter } from "../application/orders/OrderWriter";
import type { Order } from "../domain/Order";

class FakeOrderWriter implements OrderWriter {
  readonly saved: Order[] = [];

  async save(order: Order): Promise<void> {
    this.saved.push(order);
  }
}

describe("CreateOrder", () => {
  it("saves valid order through port", async () => {
    const fake = new FakeOrderWriter();
    const useCase = new CreateOrder(fake);

    await useCase.execute({ orderId: "A-001", total: 120 });

    expect(fake.saved).toHaveLength(1);
    expect(fake.saved[0].id).toBe("A-001");
  });

  it("rejects invalid total", async () => {
    const fake = new FakeOrderWriter();
    const useCase = new CreateOrder(fake);

    await expect(
      useCase.execute({ orderId: "A-002", total: 0 })
    ).rejects.toThrow("Order total must be positive");

    expect(fake.saved).toHaveLength(0);
  });
});
```

These tests need neither a database connection nor an HTTP server, because they test **use case rules and orchestration**. However, they do not verify SQL statements, mappings, database constraints, or transactions. You must have **integration tests** for `SqlOrderAdapter` against an appropriate database, and optionally add end-to-end tests for the path from HTTP to storage.

A good design indicator is that **unit tests can instantiate the use case with fake ports without booting the framework**. This is a useful indicator, though not sufficient on its own to confirm every dependency obeys the architecture.

## 9. Checking Dependency Direction in Reviews and CI

You can verify step by step, especially when refactoring legacy systems:

1. **Draw two separate diagrams.** One sequence diagram for execution flow and one dependency graph for `import`/type references. Clearly label what relationship each arrow represents.
2. **Identify which layer policies belong to.** Entities and use cases must not depend on HTTP, ORM, SQL drivers, web frameworks, or specific SDKs.
3. **Find actual dependencies.** Scan `import`, `extends`, `implements`, constructor parameters, method signatures, decorators/annotations, factories, and type aliases. Check indirect dependencies via DTOs or base classes as well.
4. **Check port ownership.** When a use case needs external behavior, the contract lives in application (or domain if it is genuinely a domain contract), and the adapter depends on that contract.
5. **Inspect where wiring happens.** The composition root is where adapters are chosen, database/clients are connected, and use cases are instantiated. Application code does not pull dependencies from a global container.
6. **Add architectural tests when scale warrants it.** Static analysis/lint rules or boundary tests can forbid application from importing infrastructure and domain from importing application/frameworks. Configure appropriately for the language and actual module layout.
7. **Verify with behavioral tests.** Unit-test policies independently of infrastructure, integration-test real adapters, and add some user-journey tests.

Example expected import rules in a modular project:

| Source module | May depend on | Should not depend on |
| --- | --- | --- |
| `domain` | Standard library and necessary domain code | `application`, `adapters`, `infrastructure`, ORM, web framework |
| `application` | `domain`, contracts owned by application | `infrastructure`, HTTP adapter, database driver, UI framework |
| `adapters/http` | Inner contracts/use cases, required HTTP libraries | SQL details of storage adapters unless directly assigned that responsibility |
| `infrastructure/persistence` | Application/domain ports and database driver | API/controller or UI details |
| `composition root` | Components that need to be wired together | Must not allow application/domain to import back into the composition root |

This table is a **typical implementation convention**, not a mandatory folder-naming rule. In another codebase, modules may be organized by feature rather than horizontal folders; dependency direction still needs to be preserved.

## 10. Misconceptions and Corrections

| Misconception | Why is it wrong? | Correct understanding |
| --- | --- | --- |
| "The use case calls the repository, so the use case must depend on the SQL adapter." | Inferring source code from runtime call. | The use case calls through a port; the adapter depends on the port. |
| "Having an interface automatically satisfies the Dependency Rule." | The interface might live in infrastructure or leak framework types. | Check which layer owns the interface and what types it contains. |
| "Simply using a DI framework inverts dependencies." | The container may inject concrete types directly into the core. | Inversion happens when the core depends on an abstraction owned by the inside. |
| "A sequence diagram with outward arrows is a violation." | A sequence diagram is not a dependency graph. | Evaluate `import`, types, and referenced APIs. |
| "`import type` is erased on build, so it does not count as a dependency." | Type checking still needs declarations from another module. | Count it as a source-code dependency when evaluating the Dependency Rule. |
| "Having a port guarantees swapping databases with zero changes." | Capabilities, transactions, and storage semantics can differ. | Ports reduce coupling, but compatibility must be verified. |
| "Not creating a port is always wrong." | Not every internal interaction needs dependency inversion. | Use abstractions where there is a genuine boundary and need. |

## 11. Exercise on Analyzing Arrow Direction

Given three modules: `PaymentUseCase` (application), `PaymentGateway` (port in application), and `StripePaymentAdapter` (infrastructure). The composition root instantiates the adapter and passes it into the use case.

**Scenario A:** `PaymentUseCase.execute()` calls `gateway.charge(amount)`; the runtime instance is `StripePaymentAdapter`.

- Runtime: `PaymentUseCase → StripePaymentAdapter`.
- Source-code dependency: `PaymentUseCase → PaymentGateway`, `StripePaymentAdapter → PaymentGateway`.
- Conclusion: outward runtime direction does not violate the Dependency Rule if the use case knows no Stripe class/SDK.

**Scenario B:** the port declares `charge(input: StripeChargeRequest): Promise<StripeChargeResponse>` and imports types from the Stripe SDK.

- Runtime remains the same as A.
- Source-code dependency of the application port goes out to the Stripe SDK.
- Conclusion: **boundary violation** at the contract. Use request/result types expressing application needs; the adapter converts to SDK types.

**Scenario C:** controller calls `PaymentUseCase`; the use case emits an event through an `EventPublisher` port, and a Kafka adapter sends the message.

- Runtime: controller → use case → Kafka adapter → broker.
- Source-code dependency: use case → `EventPublisher` (application), Kafka adapter → `EventPublisher`, controller → use case.
- Conclusion: the same principle applies across multiple output boundaries, not just databases.

### Self-Check Questions

1. In the order-creation example, why can `CreateOrder` call `SqlOrderAdapter.save()` at runtime without importing `SqlOrderAdapter`?
2. If `OrderWriter` is moved from `application` to `infrastructure` without changing its methods, which dependency direction changes?
3. Why is the composition root allowed to import both ports/use cases and adapters? Why should adapter selection not be placed inside the use case?
4. Is `import type` in TypeScript a source-code dependency, even though it produces no JavaScript import at runtime?
5. How can you prove a use case is independently testable, and what do unit tests with a fake repository fail to prove?
6. When a sequence diagram and a dependency graph have arrows pointing in opposite directions, what should you investigate before concluding there is a Dependency Rule violation?

## 12. Conclusion

The key point of Clean Architecture is that **dependency direction in source code** must point toward business policies; there is no requirement that every runtime call go inward. A use case can still execute storage operations, send notifications, or invoke payment gateways in the outer circle, as long as it only knows **contracts owned by the inner circle**. Outer adapters implement those contracts, and the composition root provides implementations at runtime.

When analyzing an architecture, always ask two questions in parallel: **"At runtime, who calls whom?"** and **"When writing/compiling code, who must know whose types or modules?"**. This distinction is the foundation for placing entities, use cases, boundaries, and adapters according to their responsibilities, spotting reverse dependencies, and refactoring systems to be easier to change and test.
