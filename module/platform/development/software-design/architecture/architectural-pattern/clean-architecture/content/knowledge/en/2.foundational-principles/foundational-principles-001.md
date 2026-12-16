# Separation of Concerns and Dividing Responsibilities by Reason to Change

## Learning Objectives

After this lesson, learners can:

1. Explain **Separation of Concerns (SoC)** and identify different concerns within the same functional flow.
2. Divide responsibilities by **reasons that cause code to change**, rather than only by technology type or number of functions.
3. Relate SoC to the **Single Responsibility Principle (SRP)** and the **Dependency Rule** in Clean Architecture.
4. Design boundaries between **entity/domain policy**, **use case**, **boundary (port)**, **adapter**, and **composition root**.
5. Evaluate a design by the scope of impact when business requirements, UI, database, or framework change.

## 1. What Is Separation of Concerns?

**Separation of Concerns** is the principle of organizing software so that concerns with different natures and drivers of change are handled in locations with clear boundaries. A *concern* can be a pricing rule, an order placement sequence, how HTTP errors are represented, how an order is saved, or how a framework is configured.

Imagine the **place order** feature of an online store. When a customer sends a request, the system may have to:

- Validate data sent over HTTP and convert it into application input.
- Apply discount rules based on order value.
- Orchestrate order creation and persistence.
- Convert the order into SQL statements or ORM operations.
- Return status codes and JSON format according to the API contract.

All of these serve the same user action, but **do not share the same reason to change**. The business team can modify the discount rate without requiring changes to the HTTP protocol. The operations team can switch storage technology without changing how prices are calculated. This is the basis for placing responsibility boundaries.

SoC **does not mean** creating as many classes or files as possible. If two pieces of code enforce the same business rule, splitting them into two files while still forcing simultaneous edits may not produce a useful boundary. The goal is to **reduce the propagation of change** and keep each part's responsibility easy to understand.

## 2. Dividing by Reason to Change

The key design question is not "is this a data-processing function or an API-calling function?", but rather:

> **Who or what can cause this rule to change, and which part of the system should be responsible for that change?**

In an application applying Clean Architecture, we can distinguish as follows:

| Concern | Example reason to change | Primary place of responsibility |
| --- | --- | --- |
| **Domain rules** | Discount policy changes from 5% to 7% | Entity, value object, or domain service |
| **Application workflow** | Add an inventory check step before saving the order | Use case |
| **Communication contract** | API changes field names, error format, or HTTP status codes | Controller, presenter, transport DTO in interface adapter |
| **Data persistence** | Change schema, SQL, ORM, database | Persistence adapter |
| **External integration** | Replace email service, payment gateway | Adapter implementing an application port |
| **System initialization** | Replace DI container, connection config, runtime | Composition root / bootstrap |

This is **division by responsibility**, not a formula of one concern equals one class. For example, a pricing policy may require multiple value objects and domain services; what matters is that those components converge on a unified business purpose.

### SoC and the Single Responsibility Principle (SRP)

The two principles are related but operate at different levels:

- **SoC** aims at isolating concerns across the entire system: business logic, orchestration, communication, persistence, operations.
- **SRP** helps decide the boundary of a module/class: it should be responsible to **one group of actors or one cohesive reason to change**, rather than just "doing one small thing".

For example, a class that simultaneously calculates discounts according to the sales department's policy, formats JSON according to the API team's contract, and writes SQL according to the data team's schema has **multiple independent reasons to change**. This is a signal to separate responsibilities.

Conversely, a use case that both invokes a pricing policy and saves an order via a repository port can still have the single responsibility of **orchestrating order placement**. Having multiple operations or many lines of code does not automatically violate SRP.

## 3. How Does SoC Become an Architectural Boundary?

In Clean Architecture, SoC is made concrete through the distinction between **policy** (the rules and decisions of the system) and **mechanism** (I/O mechanisms and technical implementation).

- **Entity and domain policy:** describe concepts, invariants, and business rules that have meaning independent of APIs, databases, or frameworks.
- **Use case / application policy:** organize an application goal, manage the sequence of steps, and invoke needed capabilities through boundaries.
- **Boundary / port:** contracts defined on the inside for external capabilities that the use case needs (for example, saving an order). A port describes **what the application needs**, without dictating SQL, REST, or SDK implementations.
- **Interface adapter:** converts between outer and inner models; controllers receive requests, presenters create responses, repository adapters perform persistence.
- **Composition root:** wires implementations, configures dependency injection, and initializes the application at the edge of the system.

~~~mermaid
flowchart TB
    subgraph Outer["Outside — implementation details"]
        HTTP["HTTP controller"]
        SQL["SQL repository adapter"]
        ROOT["Composition root"]
    end
    subgraph Inner["Inside — policies and contracts"]
        UC["PlaceOrder use case + OrderRepository port"]
        DOMAIN["Order / pricing policy"]
    end
    HTTP --> UC
    SQL -->|implements port| UC
    UC --> DOMAIN
    ROOT --> HTTP
    ROOT --> SQL
    ROOT --> UC
~~~

**Dependency Rule:** source code dependencies point from the outside inward. A use case may know the domain and the ports defined by the use case itself; a use case does not need to know the controller, ORM, or concrete SQL class. Adapters depend on the core's contracts to implement them. The composition root is the only place that needs to know concrete classes in order to wire them together.

Distinguish two kinds of direction:

1. **Runtime execution flow:** a request goes from the HTTP controller into the use case; the use case calls the repository; the repository accesses the database.
2. **Source code dependency direction:** the SQL repository **imports and implements** the repository interface defined on the inside. The use case does not import the SQL class. Calling the repository at runtime does not invert the Dependency Rule.

To keep the boundary effective, data types in the domain/use case must also not secretly depend on types provided by a framework or ORM, such as an HTTP request, ORM entity, or concrete database query.

## 4. Running Example: Separating an Order Placement Flow

Suppose the rule is: orders with a subtotal of **1,000,000 VND or more receive a 5% discount**, with the discount rounded down to the nearest VND. The API receives a list of items, creates the order, and returns the post-discount total.

### 4.1. Design with Mixed Responsibilities

~~~typescript
// Example illustrating an endpoint with mixed concerns.
app.post("/orders", async (req, res) => {
  const lines = req.body.lines;
  const subtotal = lines.reduce(
    (sum, line) => sum + line.unitPriceVnd * line.quantity, 0
  );
  const totalVnd = subtotal >= 1_000_000
    ? subtotal - Math.floor(subtotal * 5 / 100)
    : subtotal;

  await prisma.order.create({
    data: {
      id: req.body.orderId,
      linesJson: JSON.stringify(lines),
      totalVnd
    }
  });
  res.status(201).json({ orderId: req.body.orderId, totalVnd });
});
~~~

This snippet is only meant to point out separation issues, not a safe or complete implementation. A single handler is deciding **discounts**, **persistence schema**, and **HTTP response**. When the discount rule changes, the developer must enter the communication layer; when the ORM/schema changes, they must edit the very handler containing business logic. It is hard to test the pricing policy without tying it to HTTP or mocking the ORM.

### 4.2. Domain Holds Pricing Rules

~~~typescript
// domain/Order.ts
export type OrderLine = Readonly<{
  sku: string;
  unitPriceVnd: number;
  quantity: number;
}>;

export type Order = Readonly<{
  id: string;
  lines: readonly OrderLine[];
  totalVnd: number;
}>;

export function calculateTotalVnd(lines: readonly OrderLine[]): number {
  if (lines.length === 0) throw new Error("Order must have items");

  const subtotal = lines.reduce((sum, line) => {
    if (!line.sku.trim()
        || !Number.isSafeInteger(line.unitPriceVnd)
        || line.unitPriceVnd < 0
        || !Number.isSafeInteger(line.quantity)
        || line.quantity < 1) {
      throw new Error("Invalid order line");
    }
    return sum + line.unitPriceVnd * line.quantity;
  }, 0);

  if (!Number.isSafeInteger(subtotal)) {
    throw new Error("Total amount exceeds representation limit");
  }

  const discount = subtotal >= 1_000_000
    ? Math.floor(subtotal * 5 / 100)
    : 0;
  return subtotal - discount;
}
~~~

Pricing rules and input invariants live in the domain, without using HTTP, ORM, or frameworks. Monetary amounts use **integer VND** for illustration; in a real system, a **Money** value object, precision/maximum value bounds, and a business-approved rounding rule can be used. The discount condition should be tested at the thresholds of 999,999 and 1,000,000 VND.

### 4.3. Use Case Orchestrates Through a Port

~~~typescript
// application/PlaceOrder.ts
import {
  calculateTotalVnd, type Order, type OrderLine
} from "../domain/Order";

export interface OrderRepository {
  save(order: Order): Promise<void>;
}

export type PlaceOrderInput = Readonly<{
  orderId: string;
  lines: readonly OrderLine[];
}>;

export class PlaceOrder {
  constructor(private readonly orders: OrderRepository) {}

  async execute(input: PlaceOrderInput) {
    if (!input.orderId.trim()) throw new Error("Missing order ID");

    const totalVnd = calculateTotalVnd(input.lines);
    const order: Order = {
      id: input.orderId,
      lines: input.lines,
      totalVnd
    };
    await this.orders.save(order);
    return { orderId: order.id, totalVnd: order.totalVnd };
  }
}
~~~

The use case knows **an Order needs to be saved**, but does not know whether it is saved in SQL, a JSON document, or an external service. The **OrderRepository** interface is an *output port*, owned by the application side. The example takes the order ID from input to focus on boundaries; in a real product, the ID generation strategy can be represented by a separate port.

If the business requires checking inventory, verifying ordering permissions, or emitting an event after saving, we evaluate whether they are **domain policies**, **use case sequences**, or **infrastructure mechanisms** and place them at the right boundary; do not default to stuffing everything into the controller.

### 4.4. Adapters Handle Communication and Persistence Mechanics

~~~typescript
// adapters/persistence/SqlOrderRepository.ts
import { type Order } from "../../domain/Order";
import { type OrderRepository } from "../../application/PlaceOrder";

type SqlClient = {
  execute(sql: string, params: readonly unknown[]): Promise<void>;
};

export class SqlOrderRepository implements OrderRepository {
  constructor(private readonly db: SqlClient) {}

  async save(order: Order): Promise<void> {
    await this.db.execute(
      "INSERT INTO orders (id, lines_json, total_vnd) VALUES (?, ?, ?)",
      [order.id, JSON.stringify(order.lines), order.totalVnd]
    );
  }
}
~~~

Here **SQL, column names, and JSON serialization** stay completely inside the adapter. The schema is illustrative only; a real system may use an order-lines table, transactions, and appropriate data constraints. When changing ORMs or databases, this class can change without forcing edits to the discount formula or use case.

~~~typescript
// adapters/http/CreateOrderHandler.ts
import {
  PlaceOrder, type PlaceOrderInput
} from "../../application/PlaceOrder";

export async function handleCreateOrder(
  request: { body: PlaceOrderInput },
  placeOrder: PlaceOrder
) {
  const receipt = await placeOrder.execute(request.body);
  return { statusCode: 201, body: receipt };
}
~~~

In this simplified example, the body **has already been parsed and structurally validated by the adapter** before calling the handler. In a real application, the adapter must validate untrusted JSON data, map the transport DTO to the use case input, and translate errors into appropriate HTTP status codes. TypeScript type annotations alone do not replace runtime validation. The domain still validates business invariants so they hold when the use case is invoked from a CLI, message consumer, or test.

At the **composition root**, the application creates the SQL client, instantiates **SqlOrderRepository**, passes it into **PlaceOrder**, and binds the use case to the HTTP handler. If a CLI or message consumer is added later, they can reuse the same use case without pulling HTTP into the core.

### 4.5. Testing Dependencies and Behavior

A use case test can replace the real repository with a small fake:

~~~typescript
import assert from "node:assert/strict";
import { PlaceOrder, type OrderRepository } from "./application/PlaceOrder";
import { type Order } from "./domain/Order";

const saved: Order[] = [];
const fakeRepo: OrderRepository = {
  async save(order) { saved.push(order); }
};

const result = await new PlaceOrder(fakeRepo).execute({
  orderId: "ORD-001",
  lines: [{ sku: "SKU-A", unitPriceVnd: 600_000, quantity: 2 }]
});

assert.equal(result.totalVnd, 1_140_000);
assert.equal(saved.length, 1);
assert.equal(saved[0].totalVnd, 1_140_000);
~~~

This test verifies the total calculation rule combined with saving the order, without starting an HTTP server or SQL connection. Add **dedicated unit tests for the domain** (discount thresholds, negative numbers, zero quantity, numeric overflow) and **integration tests for adapters** (schema mapping, persistence, transactions). A dependency test can forbid imports from domain/application packages to framework, database, and adapter packages.

## 5. Change Impact Matrix

Good design does not guarantee every requirement changes only a single file; it aims for changes to be **concentrated in the right area of responsibility**, with an appropriate testing scope.

| New requirement | Expected place to change | Places that should not be forced to change for that reason |
| --- | --- | --- |
| Discount rate from 5% to 7% | Domain policy and policy tests | HTTP controller, SQL adapter |
| Must check inventory before saving | Use case, required port, and adapter implementing the port | HTTP representation, discount formula if unrelated |
| Switch from HTTP to message consumer | Add inbound adapter and bootstrap | Domain policy, use case |
| Change schema or swap ORM | Persistence adapter and integration tests | Domain policy, use case |
| API needs new error codes and response | Inbound/outbound adapter or presenter | Pricing calculation rules |

The matrix also helps detect wrong boundaries. If changing a JSON response forces modifying the domain, an HTTP DTO may have leaked into the core. If switching from PostgreSQL to another storage forces modifying the use case because it uses ORM query objects, the output port is **leaking infrastructure details**.

## 6. Commonly Confused Boundaries

### Data validation: controller or domain?

Both, but with **different responsibilities**. The adapter is responsible for structure and protocol: whether JSON parses, whether fields have the right types, whether the request format is violated. The domain is responsible for business invariants: no empty orders, quantity must be positive, total amount is valid. The use case can check conditions of the application flow itself, such as whether the user is allowed to perform the operation at this time.

### Where do authorization, transactions, and logging belong?

- **Token, cookie, session authentication:** communication/security details at the edge. **Rules on who may approve an order** can be an application/domain policy if tied to business rules.
- **Transactions:** the consistency requirement belongs to the use case, but how to open/commit/rollback a transaction is an implementation detail, typically orchestrated via a port or mechanism at the composition root. Do not let the domain import the ORM's transaction manager.
- **Logging, metrics, tracing:** *cross-cutting* concerns that can be implemented via middleware, decorators, or adapters; there is no need to duplicate logging code into every entity.
- **Post-order notifications:** the use case decides **when to notify**, the output port states the needed capability; the adapter decides **which service sends it**. For delivery guarantees, design an outbox/transaction and retry handling.

SoC does not mean every concern must be isolated in absolute terms. A real behavior often requires multiple parts to collaborate. Boundary quality lies in **clear contracts and consistent dependency direction**.

### Don't Create "Layers" Just to Have Layers

Warning signs worth reviewing:

1. **Fat controller:** handles pricing policy, business authorization, and SQL queries in one place.
2. **ORM-dependent use case:** accepts/returns ORM entities, uses sessions/query builders inside application.
3. **Framework-aware domain:** entities use HTTP decorators or inherit framework base classes just to be persisted.
4. **All-purpose service class:** one service handles every reason to change for business logic, API, email, and database.
5. **Ceremonial abstraction:** every method has multiple meaningless pass-through layers, yet changing one rule still touches every layer simultaneously.
6. **Overly generic port:** an interface passing raw SQL queries or IQueryable objects out from the use case, leaving the core coupled to database specifics.

You do not need an interface for every class. A port has value when it protects a change boundary or serves real replaceability, testability, and orchestration needs.

## 7. How to Refactor a Feature with Mixed Concerns

For an existing endpoint, you can proceed in order:

1. **List the reasons to change:** business rules, orchestration, API contract, persistence, external integrations; mark the code sections and responsible teams.
2. **Capture current behavior with tests:** prioritize critical business scenarios, boundary conditions, and errors; this lets you extract code without accidentally changing policy.
3. **Extract pure business logic:** move formulas, invariants, and business decisions into infrastructure-free entities/value objects/domain services.
4. **Create use case and ports as needed:** the use case expresses the workflow; ports have methods in business language such as **save(order)** instead of leaking SQL.
5. **Move technical mechanics into adapters:** HTTP parsing/response, SQL/ORM mapping, third-party services; wire them at the composition root.
6. **Re-check import direction and change impact:** simulate changing a rule, a schema, and a transport to see which files actually must change; run the corresponding unit and integration tests.

It is not necessary to refactor the entire application at once. You can pick one important use case, establish clear boundaries, and expand as needs arise.

## 8. Design Self-Check

Consider a refund approval system:

- Policy: full refund only within 7 days of payment.
- Workflow: inspect the order, apply policy, request the payment gateway to refund, update status.
- Mechanics: receive HTTP request, call payment gateway SDK, write SQL record, return JSON.

Try to determine: **(a)** where the "7-day" rule should live; **(b)** which ports the use case needs; **(c)** who implements the payment gateway port; **(d)** what must change if switching from HTTP to queue processing; **(e)** how to test the day-7 case without calling the real payment gateway?

A reasonable division: the "7-day" rule lives in a domain policy with an explicitly passed timestamp for testability; the use case orchestrates the refund and depends on ports such as **RefundGateway** and **RefundRepository**; adapters implement the SDK calls and persistence. The inbound adapter can swap HTTP for a consumer, while domain and use case remain unchanged if business contracts do not change. Tests use a fixed timestamp and fake gateway/repository to verify decisions at the 7-day boundary.

## Key Takeaways

**Separation of Concerns in Clean Architecture starts from reasons to change.** What must be protected long-term — domain rules and application goals — should sit on the inside. What changes easily with technology — HTTP, SQL, ORM, SDK, framework — is adapted at the edge through boundaries. The **Dependency Rule** keeps inner policies independent of implementation details, ensuring each change is primarily handled and tested right where it belongs.