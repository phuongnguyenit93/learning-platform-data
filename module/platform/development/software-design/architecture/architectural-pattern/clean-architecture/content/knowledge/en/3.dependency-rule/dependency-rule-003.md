# Forms of Dependency via Import, Data Types, Inheritance, Annotations, and Configuration

## 1. Why Look Beyond `import` Statements?

In **Clean Architecture**, the *Dependency Rule* requires source-code dependencies to point **from outer circles to inner circles**. Entities contain core business rules; use cases orchestrate business workflows and define required boundaries/ports; controllers, presenters, database adapters, and frameworks live in the outer circles. An inner layer must not have to know classes, data types, or technical mechanisms belonging only to outer circles.

This rule allows swapping HTTP for a message queue, swapping PostgreSQL for another store, or swapping frameworks without modifying business policies. However, simply searching for `import` in source code is not enough: dependencies also appear in function signatures, parent classes, annotations/decorators, and object instantiation configuration.

After this lesson, learners can:

- Identify five forms of dependency: **imports, data types, inheritance, annotations, and configuration**.
- Determine **who knows whom** at compile/source-definition time, distinct from **who calls whom** when the program runs.
- Place interfaces/ports on the right side of a boundary, convert data in adapters, and wire implementations in the composition root.
- Inspect direct, indirect, and hidden dependencies before refactoring.

### Direction of Dependencies

Suppose an order-creation feature has a `CreateOrder` use case using a repository. A compliant design has the following **source-code dependency** diagram:

```mermaid
flowchart TB
    subgraph Inner["Inner circles"]
      D["Domain: Order"]
      U["Application: CreateOrder + OrderRepository port"]
      U --> D
    end
    subgraph Outer["Outer circles"]
      H["HTTP Controller"]
      A["PostgreSQL Adapter"]
      R["Composition Root"]
    end
    H --> U
    A --> U
    A --> D
    R --> H
    R --> A
    R --> U
```

`OrderRepository` is the contract the **use case needs**, so it is declared in application (or in an inner circle suited to the design). `PostgreSQL Adapter` implements that contract and depends on it. The composition root sits in the outermost circle and is allowed to know both implementations and interfaces to wire them together.

At **runtime**, `CreateOrder` still calls `repository.save(...)`, meaning there is a call from the use case to the adapter object. This does not reverse the source-code dependency arrow: the use case only knows `OrderRepository`, not `PgOrderRepository`. This is the core difference between **control flow** and **dependency direction**.

## 2. Identification Table for the Five Forms of Dependency

| Form | Common signs | Actual dependency | How to handle violations |
| --- | --- | --- | --- |
| **Direct import** | `import { PrismaClient } from "@prisma/client"` inside use case | Use case knows the database library | Define repository port in application; only adapter imports ORM/client |
| **Data types** | Parameter is `Express.Request`, return value is `Prisma.Order` | Business signature is tied to HTTP/ORM, even with `import type` | Use commands, results, entities/value objects owned by inner circle; map in adapter |
| **Inheritance/implementation** | `class Order extends Model` or `class CreateOrder extends FrameworkService` | Business class is bound by external parent class/contract | Separate business model; let outer class `implements` inner port |
| **Annotations/decorators** | `@Entity()`, `@Injectable()`, `@Controller()` on entity/use case | Inner code must know framework metadata, library, or lifecycle mechanisms | Keep technical metadata in adapter; instantiate objects at composition root |
| **Configuration and wiring** | `process.env`, DI container, class name strings, service locator in use case | Business policy knows how to instantiate or retrieve dependencies | Read config, choose implementation, and inject at composition root |

A single line of code can carry **multiple forms of dependency at once**. For example, `class Order extends BaseEntity` both requires importing `BaseEntity` and inherits the ORM's API and lifecycle. Conversely, an import from an adapter to an entity is usually **in the right direction**. The deciding criterion is not how many imports exist, but **which circle the referenced definition belongs to**.

## 3. Dependency via `import`: The Most Visible Form

Bad example: application instantiates a database client itself to execute the use case.

```ts
// application/CreateOrder.ts — VIOLATION
import { PrismaClient } from "@prisma/client";

export class CreateOrder {
  private readonly db = new PrismaClient();

  async execute(input: { id: string }) {
    await this.db.order.create({ data: { id: input.id } });
  }
}
```

Here the use case must know the ORM, database schema, and how to construct the client. Switching storage technology leads to modifying the use case, and testing business logic may require a database or complex framework mocking.

Separate it using a port owned by the inner circle:

```ts
// application/ports/OrderRepository.ts
import type { Order } from "../../domain/Order";

export interface OrderRepository {
  save(order: Order): Promise<void>;
}

// application/CreateOrder.ts
import type { OrderRepository } from "./ports/OrderRepository";

export class CreateOrder {
  constructor(private readonly repository: OrderRepository) {}
  // The use case works with repository, without creating PrismaClient.
}
```

An outer adapter imports `OrderRepository` and implements `save`. If the use case still imports the adapter's implementation, declaring an interface provides no boundary protection.

**Note:** importing a platform module or utility library is not automatically wrong; check whether that API makes the inner circle depend on outer-circle policies/mechanisms. A `type` import in TypeScript generates no JavaScript import at runtime, yet **is still a source-code-level dependency**.

## 4. Dependency via Data Types: Leaking Through Function Signatures

The Dependency Rule is also violated if a framework is not invoked directly yet its data types are used in business APIs:

```ts
// application/SubmitOrder.ts — VIOLATION
import type { Request } from "express";
import type { Prisma } from "@prisma/client";

export async function submitOrder(
  req: Request,
): Promise<Prisma.OrderGetPayload<{}>> {
  // ...
  throw new Error("Example of externally dependent signature");
}
```

When Express or the ORM changes its types, the use case may have to change with it. Transport/persistence types often drag in details unrelated to business logic such as HTTP headers, database cursors, record states, or serialization rules.

Use types spoken in business language, then **convert at the boundary**:

```ts
// application/commands/SubmitOrderCommand.ts
export type SubmitOrderCommand = Readonly<{
  customerId: string;
  lines: ReadonlyArray<{ sku: string; quantity: number }>;
}>;

export type SubmitOrderResult = Readonly<{ orderId: string }>;

// adapters/http/SubmitOrderController.ts — illustration
// const command: SubmitOrderCommand = {
//   customerId: req.body.customerId,
//   lines: req.body.lines,
// };
// const result = await useCase.execute(command);
// res.status(201).json(result);
```

The controller is responsible for validating input shape, mapping from request to command, and turning result into an HTTP response. The database adapter maps between record/ORM models and business entities/value objects. Both sides may know inner-circle types; the inner circle does not need to know either adapter's types.

Pay special attention to subtler cases:

- `import type { Row } from "../infra/db"` inside application still makes application depend on infrastructure.
- A business interface returning `Observable<HttpResponse>` or `PrismaPromise<T>` still exposes library APIs, even if the interface name sounds neutral.
- Generics, inherited types, types inferred from SDK functions (`ReturnType<typeof sdkCall>`), and forwarded `export type` can all transmit dependencies across boundaries.
- Two layers using objects with the same shape does not mean they must **share** a single transport/ORM type. When contracts have different lifecycles, map explicitly.

There is no need to create DTOs for every primitive value; create a boundary model when it shields business logic from changes in external data sources or APIs.

## 5. Dependency via Inheritance and Class Contracts

Inheritance creates tight dependency: a subclass must understand the parent class's API, initialization rules, and sometimes its lifecycle.

```ts
// domain/Order.ts — VIOLATION
import { BaseEntity, Entity, PrimaryColumn } from "typeorm";

@Entity()
export class Order extends BaseEntity {
  @PrimaryColumn()
  id!: string;
}
```

`Order` is now simultaneously a business entity and an active-record model. Operations on `Order` can involve ORM metadata, queries, and lifecycle. Changes in TypeORM leak into domain.

How to separate:

```ts
// domain/Order.ts — independent of ORM
export class Order {
  constructor(
    readonly id: string,
    readonly customerId: string,
  ) {
    if (!id || !customerId) throw new Error("Invalid order data");
  }
}

// adapters/db/OrderRow.ts — storage model in outer circle
import { Entity, PrimaryColumn, Column } from "typeorm";

@Entity("orders")
export class OrderRow {
  @PrimaryColumn()
  id!: string;

  @Column()
  customerId!: string;
}

// Adapter maps Order <-> OrderRow when reading/writing data.
```

Conversely, **an adapter implementing an interface defined inside** is a dependency in the right direction:

```ts
// adapters/db/SqlOrderRepository.ts
import type { OrderRepository } from "../../application/ports/OrderRepository";
import type { Order } from "../../domain/Order";

export class SqlOrderRepository implements OrderRepository {
  constructor(
    private readonly store: {
      saveOrder(id: string, customerId: string): Promise<void>;
    },
  ) {}

  async save(order: Order): Promise<void> {
    await this.store.saveOrder(order.id, order.customerId);
  }
}
```

In Java/C#/Kotlin, the same principle applies to `extends`, `implements`, generic bounds, and base classes. In TypeScript, `implements` is mainly checked at compile time, yet the dependency direction of signatures still needs evaluation. Inheriting from an abstraction **owned by the inner circle** can be appropriate; inheriting from an outer-circle framework inside domain/use cases is not.

## 6. Dependency via Annotations, Decorators, and Metadata

Decorators/annotations often look declarative, yet can be a direct link to a library controlling persistence, HTTP routing, or dependency injection:

```ts
// application/CreateOrder.ts — needs consideration if framework is outer circle
import { Injectable } from "@nestjs/common";

@Injectable()
export class CreateOrder {
  // ...
}
```

When using NestJS's `@Injectable()`, the use case must know NestJS; when using an ORM's `@Entity()` in domain, domain must know how the ORM scans and processes metadata. This is a **source-code dependency** even if no method call is made to the decorator in business code.

A cleaner separation keeps `CreateOrder` as a plain TypeScript class, while the composition root or outer wiring module creates the instance and registers it with the framework. For instance, a NestJS module can provide `CreateOrder` via a factory provider; the use case needs no NestJS annotation. The `@Controller()` decorator can still stay on the controller class in the outer circle.

**Not every annotation is wrong.** Purely business metadata that imports no outer framework and ties business code to no technical runtime can be valid. Check who defines the annotation, what effects it has, and which parts of the system must change when technology changes.

## 7. Dependency via Configuration and Instantiation Mechanisms

Dependencies can be **hidden in wiring**, even when a use case does not directly import an implementation. Signs include reading environment variables to select a database, calling a global container/service locator, looking up class names from strings, or relying on framework XML/YAML/decorator scanning inside business code.

```ts
// application/CreateOrder.ts — VIOLATION
const storage = process.env.STORAGE_DRIVER;

// if (storage === "postgres") return new PgOrderRepository(...);
// else return new InMemoryOrderRepository();
```

The use case is deciding **which technology to use**, instead of stating **what capability it needs**. Switching to a message queue or another storage service risks changing the use case code.

Move environment decisions out to the composition root:

```ts
// bootstrap.ts — outer circle
const pool = new Pool({ connectionString: process.env.DATABASE_URL });
const repository = new PgOrderRepository(pool);
const useCase = new CreateOrder(repository, randomUUID);
```

The outer circle can read `.env`, dependency-injection containers, config files, secrets, or feature flags to build implementations. The inner circle only receives interfaces and **well-named business values** needed for its decisions. For example, if a maximum purchase limit is a business policy, pass a `PurchasePolicy`/`maxItemsPerOrder` via constructor or input; do not let domain read `process.env.MAX_ITEMS` itself.

A configuration file in infrastructure **mentioning** a use case's name does not necessarily violate the Dependency Rule: outer-circle wiring is permitted to know the inner circle. A violation occurs when the inner circle must know container formats, framework tokens, or implementation identities in order to work.

## 8. End-to-End Example: Creating an Order Without HTTP and PostgreSQL Dependencies

The following snippets illustrate each layer's role. They omit request validation, transactions, and HTTP error handling to focus on dependency direction.

**Entity in domain:**

```ts
// src/domain/Order.ts
export type OrderLine = Readonly<{ sku: string; quantity: number }>;

export class Order {
  constructor(
    readonly id: string,
    readonly lines: ReadonlyArray<OrderLine>,
  ) {
    if (lines.length === 0 || lines.some((x) => !x.sku || x.quantity <= 0)) {
      throw new Error("Invalid order");
    }
  }
}
```

**Port and use case in application:**

```ts
// src/application/CreateOrder.ts
import { Order, type OrderLine } from "../domain/Order";

export interface OrderRepository {
  save(order: Order): Promise<void>;
}

export class CreateOrder {
  constructor(
    private readonly repository: OrderRepository,
    private readonly newId: () => string,
  ) {}

  async execute(lines: ReadonlyArray<OrderLine>): Promise<string> {
    const order = new Order(this.newId(), lines);
    await this.repository.save(order);
    return order.id;
  }
}
```

**PostgreSQL adapter depends inward on the application port:**

```ts
// src/adapters/postgres/PgOrderRepository.ts
import type { Pool } from "pg";
import type { Order } from "../../domain/Order";
import type { OrderRepository } from "../../application/CreateOrder";

export class PgOrderRepository implements OrderRepository {
  constructor(private readonly pool: Pool) {}

  async save(order: Order): Promise<void> {
    await this.pool.query(
      "INSERT INTO orders (id, lines_json) VALUES ($1, $2)",
      [order.id, JSON.stringify(order.lines)],
    );
  }
}
```

In this example, the `orders` table has columns `id` and `lines_json`; storing JSON only illustrates the adapter and imposes no database design constraint on the entity.

**HTTP adapter converts request to business input:**

```ts
// src/adapters/http/OrderHandler.ts
import type { Request, Response } from "express";
import type { CreateOrder } from "../../application/CreateOrder";

export const orderHandler = (useCase: CreateOrder) =>
  async (req: Request, res: Response) => {
    // In practice, validate and normalize req.body before calling the use case.
    const id = await useCase.execute(req.body.lines);
    res.status(201).json({ id });
  };
```

**Composition root constructs and wires objects:**

```ts
// src/bootstrap.ts
import express from "express";
import { Pool } from "pg";
import { randomUUID } from "node:crypto";
import { CreateOrder } from "./application/CreateOrder";
import { PgOrderRepository } from "./adapters/postgres/PgOrderRepository";
import { orderHandler } from "./adapters/http/OrderHandler";

const pool = new Pool({ connectionString: process.env.DATABASE_URL });
const repository = new PgOrderRepository(pool);
const useCase = new CreateOrder(repository, randomUUID);

const app = express();
app.use(express.json());
app.post("/orders", orderHandler(useCase));
```

Check reference directions in the example:

1. `domain/Order.ts` imports neither application, HTTP, PostgreSQL, nor frameworks.
2. `application/CreateOrder.ts` imports only `domain/Order.ts`; the `OrderRepository` interface belongs to application.
3. Both adapters import application/domain and are allowed to import Express or `pg`.
4. `bootstrap.ts` in the outer circle imports all needed components to build the object graph.
5. When replacing PostgreSQL with another adapter, update wiring in bootstrap; order-creation logic and the port do not need to change.

## 9. How to Detect Invalid Dependencies in a Codebase

Before editing code, draw a layer diagram and clearly identify **the owner of each type/contract**. Then inspect via these steps:

1. **Imports and re-exports:** inspect `import`, `require`, dynamic imports, and barrel files (`index.ts`) to detect direct/indirect paths from domain or application out to adapters/frameworks.
2. **Public signatures:** read parameters, return types, `extends`, `implements`, generics, events/payloads, and exceptions; look for HTTP, ORM, SDK, or persistence types entering the inner circle.
3. **Decorators and metadata:** inspect annotations on entities/use cases, the libraries providing them, and any auto-scanning/initialization mechanisms they require.
4. **Configuration and object instantiation:** look for `process.env`, containers/service locators, implementation-selecting factories, string tokens, and module registrations inside the inner circle.
5. **Dependency graph:** inspect **transitive** paths (A → B → C), cycles, and folder/module import boundary rules; tools like ESLint boundary rules or dependency-cruiser can run in CI.
6. **Swap an adapter in tests:** try replacing the real repository with an in-memory fake and running the use case without a web server or database.

Example unit test directly on the port:

```ts
import { strict as assert } from "node:assert";
import { CreateOrder, type OrderRepository } from "../src/application/CreateOrder";
import type { Order } from "../src/domain/Order";

const saved: Order[] = [];
const fakeRepository: OrderRepository = {
  async save(order) { saved.push(order); },
};

const useCase = new CreateOrder(fakeRepository, () => "order-001");
const id = await useCase.execute([{ sku: "SKU-A", quantity: 2 }]);

assert.equal(id, "order-001");
assert.equal(saved[0].lines[0].sku, "SKU-A");
```

The test shows `CreateOrder` needs no database to execute business logic. It **does not replace** static architecture checks: a use case can still mistakenly import a framework even when tests with fakes pass. Combine behavioral tests, reviews, and dependency rules in CI.

### Self-Check Questions During Review

- If Express is replaced by another protocol, which files must change? Must use cases/entities change?
- If the ORM changes, do any ORM types remain in function signatures in application/domain?
- Is the interface implemented by an adapter defined in the inner circle or inside the adapter itself?
- Do domain/use cases depend on framework parent classes, decorators, or service locators?
- Is deployment configuration read in the composition root or driving branching logic inside the use case?
- Can the use case be executed with a fake adapter and plain data without booting the framework?

## 10. Practice Exercise

Consider the following class:

```ts
import { Injectable } from "@nestjs/common";
import { PrismaClient, type Order } from "@prisma/client";

@Injectable()
export class CancelOrder {
  private db = new PrismaClient();

  async execute(id: string): Promise<Order> {
    return this.db.order.update({
      where: { id },
      data: { status: "CANCELLED" },
    });
  }
}
```

**Task:** identify at least four dependencies on the outer circle, then sketch a pure-business `CancelOrder`, repository port, Prisma adapter, and instantiation point.

**Suggested solution:** (1) importing `@nestjs/common`; (2) `@Injectable` decorator; (3) importing and instantiating `PrismaClient`; (4) ORM return type `Order`; (5) update command structure and persistence status string inside the use case. Create an `Order` entity with a `cancel()` behavior to check business conditions; define `OrderRepository` with `findById`/`save` in application; let the Prisma adapter map records to/from entities; return an application-owned `CancelOrderResult`; wire the adapter into the use case at the composition root. Ensure valid order cancellation is decided by the entity/use case rather than delegated to an `UPDATE` statement.

## Key Takeaways

**The Dependency Rule applies to every way source code knows about the outer circle, not only `import`.** Type-only imports, parameter types, inheritance, decorators, and implementation selection in configuration are all worth checking. The way to keep architecture flexible is to place business logic and ports in the inner circle, make adapters depend on them, map data at boundaries, and do wiring in the composition root. Then runtime call paths can go outward to infrastructure, while source-code dependency direction still points toward business policies.
