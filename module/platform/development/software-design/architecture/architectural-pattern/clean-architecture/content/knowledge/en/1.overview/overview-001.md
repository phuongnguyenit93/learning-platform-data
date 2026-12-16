# Goals of Clean Architecture and the Changeability Problems It Solves

## 1. Why Is Changeability an Architectural Problem?

Software is constantly modified: the business changes fee calculation rules, the product adds sales channels, the operations team migrates databases, or the engineering team upgrades frameworks. The challenge is not only **implementing new features**, but also **changing a requirement without having to modify numerous unrelated components**.

Consider a sales system with the requirement:

> Orders from 500,000 VND receive free shipping. Orders below this threshold incur a fee of 25,000 VND in inner-city areas and 40,000 VND in suburban areas.

In the first version, the developer puts the fee formula directly inside an HTTP controller; the controller reads data via an ORM and returns JSON. This approach can be fast when the system is small. However, when a mobile app is added, the fee calculation must be invoked from another flow. When switching the ORM, the code containing the business formula easily gets pulled into the edits. When running tests, verifying a simple fee rule requires starting a web server or setting up a database.

A dependency chain like the following makes changes spread easily:

```text
HTTP controller
    ├── understands framework request/response
    ├── queries directly via ORM
    └── computes the shipping fee rule itself
```

The core issue is that **business decisions are mixed with technical mechanisms**. The framework, database, and HTTP protocol have different lifecycles of change than the fee calculation rules. When they live in the same component, a change on one side easily breaks the other.

### After this lesson, learners can

- Explain the goals of Clean Architecture from the perspective of **cost and blast radius of change**.
- Distinguish business policy from implementation mechanisms such as HTTP, ORMs, and database management systems.
- Read the Dependency Rule and understand why outer-layer source code depends on inner layers.
- Identify benefits, limitations, adoption costs, and signs indicating when boundaries should be separated in a real system.

## 2. What Does Clean Architecture Aim For?

**Clean Architecture** is a way of organizing dependencies in software to keep the system's core policies independent of volatile implementation choices. Its practical goal is to **reduce the cost of modification and testing as business or infrastructure needs evolve**.

In this architecture module, Clean Architecture is applied to separate **business policy** from **UI, databases, and frameworks** according to the **Dependency Rule**, through entities, use cases, boundaries, adapters, a composition root, and dependency tests. This overview lesson focuses on *why* that separation matters; detailed techniques are illustrated just enough to show the problem-solving mechanism.

Key goals:

1. **Protect business rules.** The free-shipping condition does not need to know about Express, Spring, React, PostgreSQL, or database table names.
2. **Isolate the impact of change.** Changing the UI or storage technology mainly affects the corresponding adapter; modifying the fee calculation mainly affects the domain/use case and its related tests.
3. **Invert dependencies where necessary.** The use case defines what it needs from the outside as a contract (interface/port); an external adapter implements that contract.
4. **Keep business tests fast and clear.** A rule or use case can be verified with in-memory data without a real browser, HTTP server, or database.
5. **Defer technical decisions that can be deferred.** The team can still choose the framework, storage technology, or presentation mechanism once requirements become clearer, provided the boundaries have been appropriately designed.

Clean Architecture **does not promise that every change is cheap**. When business policy genuinely changes, the domain and use cases still need updates. If a database change alters consistency guarantees or querying capabilities, the application design may also need adjustment. Architecture helps *manage* the consequences of change; it does not eliminate all dependencies in a system.

## 3. Changeability Problems Solved

| Problem in tightly coupled design | Common symptom | How Clean Architecture helps |
| --- | --- | --- |
| Rules live in UI/controller | Adding a REST API or background job requires copying the formula elsewhere | Place policies in domain/use cases; multiple entry points share one business flow |
| Business logic depends directly on ORM/SQL | Changing schema or storage drags calculation classes into edits | Put data read/write contracts on the inside, implemented by adapters on the outside |
| Rules are locked to an external provider | Switching payment gateways forces edits to order-processing code | Use case calls a payment port; each provider has its own adapter |
| Testing requires spinning up the whole system | A small calculation needs an HTTP server, container, and database | Test entities/use cases in isolation, replacing ports with fakes/stubs |
| Component has multiple reasons to change | One class changes when UI, data, *or* policy changes | Separate responsibilities and establish clear dependency boundaries |
| Technology choices leak across the codebase | Framework APIs appear in every layer | Confine framework APIs to adapters and the composition root |

### 3.1. One change, many places to edit

Suppose the free-shipping threshold needs to change from 500,000 to 650,000 VND. If the rule is duplicated across the web controller, background worker, and mobile backend, every place must be edited. The system can easily end up with two different fee calculation results.

When **a policy has a single clear source of execution**, different adapters all go through the same domain/use case. Policy changes have one place to be made and one place to be tested. That does not automatically solve synchronization across multiple independent services; separate services still require contract versioning and deployment coordination.

### 3.2. Technology changes shake business logic

Suppose a use case directly accepts a `Prisma.Order` or `JpaRepository` type. That makes storage tools part of the business contract. When upgrading the ORM or changing the schema, changes can ripple into the use case even though business rules have not changed.

With a port such as `OrderReader.findById(id)` returning business data, the use case only cares about **the ability to look up an order**. PostgreSQL, an external API, or test fake data can fulfill that capability via different adapters. Naturally, the contract must reflect real needs; overly generic abstractions hide important capabilities of the storage system.

### 3.3. Slow and hard-to-diagnose tests

When rules sit inside a controller with HTTP and database dependencies, a failing test might be caused by server configuration, database connectivity, or the formula itself. Extracting rules into pure functions enables fast edge-case verification; testing use cases with fakes verifies the business flow; integration tests for adapters verify that SQL, HTTP, and real configuration work.

The desired outcome is that **failures are localized to the right layer**, and the team does not have to use expensive integration tests for every business decision branch.

## 4. The Dependency Rule: The Principle Keeping Boundaries Intact

A common way to present Clean Architecture uses four conceptual rings, from inside out:

1. **Entities / Domain:** core business entities and rules, such as shipping fee conditions.
2. **Use Cases / Application:** orchestrates a user goal, such as getting a shipping quote for an order.
3. **Interface Adapters:** converts data and calls between the application and controllers, presenters, persistence adapters, or external services.
4. **Frameworks & Drivers:** concrete technologies such as the web framework, database management system, UI, devices, or SDKs.

**Dependency Rule:** *source-code dependencies point inward*. Code in an inner ring must not know the names or specific data types of an outer ring. Outer layers may import inner layers to use their policies.

```mermaid
flowchart TB
    subgraph Outside["Frameworks & Drivers / Interface Adapters"]
      Controller["HTTP Controller"]
      SqlAdapter["SQL OrderReader Adapter"]
    end
    subgraph Application["Use Cases / Application"]
      UseCase["GetShippingQuote"]
      Port["OrderReader (port)"]
    end
    subgraph Domain["Entities / Domain"]
      Policy["shippingFee(Order)"]
    end
    Controller -->|"calls"| UseCase
    UseCase -->|"uses"| Port
    UseCase -->|"uses"| Policy
    SqlAdapter -.->|"implements / imports"| Port
```

The arrows in the diagram represent **source-code dependencies and contract-implementation relationships**, not the full runtime call sequence. When the use case executes, calls through `OrderReader` are still dispatched to the `SqlOrderReader` object in the outer layer. This is possible because the use case only sees an **interface owned by the inside**; the application startup component supplies the concrete implementation.

**Source-code dependencies** and **runtime flow of control** therefore do not always point in the same direction. This is the key point of Dependency Inversion:

```text
Source-code dependencies:
  HTTP Controller ──> Use Case ──> OrderReader interface
  SQL Adapter ───────────────────> OrderReader interface

Runtime call flow:
  HTTP Controller ──> Use Case ──> (via interface) SQL Adapter ──> Database
```

### Boundaries do not equate to multiple services

A monolith application can follow Clean Architecture when its packages/modules are cleanly separated and imports obey the dependency direction. There is no need to split into microservices, create one project per layer, or enforce a fixed number of rings. Names and layer counts can vary across projects; what must be preserved is that **important policies are isolated from technical details that have independent lifecycles of change**.

## 5. Example: Moving the Shipping Fee Rule Out of HTTP and the Database

Assume a company has a REST API returning the shipping fee by order ID. The database stores the subtotal and delivery zone. If the calculation is placed in the controller, adding a new sales channel or switching databases makes reuse difficult. We divide it into small responsibilities:

| Component | Responsibility | What can it know? |
| --- | --- | --- |
| `Order` and `shippingFee` (domain) | Express order data and fee calculation policy | Order values and business rules |
| `GetShippingQuote` (use case) | Fetch order and calculate quote | Domain, `OrderReader` contract |
| `OrderReader` (port) | State the use case's order-reading need | `Order` type, no SQL/ORM mentioned |
| `PostgresOrderReader` (adapter) | Translate stored data into `Order` | SQL driver/ORM and port |
| HTTP controller (adapter) | Read input, invoke use case, return response | Framework and use case |
| Composition root | Instantiate adapters, wire them into use cases | Concrete implementations and configuration |

### 5.1. Domain independent of frameworks

```typescript
// domain/shipping.ts
export type Order = Readonly<{
  id: string;
  subtotalVnd: number;
  destination: "noi-thanh" | "ngoai-thanh";
}>;

export function shippingFee(order: Order): number {
  if (!Number.isSafeInteger(order.subtotalVnd) || order.subtotalVnd < 0) {
    throw new Error("Invalid order subtotal");
  }

  if (order.subtotalVnd >= 500_000) return 0;
  return order.destination === "noi-thanh" ? 25_000 : 40_000;
}
```

This function takes business data and returns a result; it imports no HTTP, framework, or database packages. Using integer VND avoids floating-point representation errors for this example. For currencies with fractional units, an appropriate money model (such as minor units or decimal) is required, and incoming data must be validated at external boundaries.

### 5.2. Use case depends only on contracts it needs

```typescript
// application/get-shipping-quote.ts
import { shippingFee, type Order } from "../domain/shipping";

export interface OrderReader {
  findById(id: string): Promise<Order | null>;
}

export class GetShippingQuote {
  constructor(private readonly orders: OrderReader) {}

  async execute(orderId: string): Promise<{ feeVnd: number }> {
    const order = await this.orders.findById(orderId);
    if (order === null) throw new Error("Order not found");
    return { feeVnd: shippingFee(order) };
  }
}
```

`GetShippingQuote` does not know whether the order is read from PostgreSQL, another service, or fake data. The `OrderReader` contract is defined on the application side by the needs of the use case. If a real implementation adds authorization rules, data-access limits, or typed error handling, the use case and adapters need to express those responsibilities clearly; this example is intentionally kept simple to focus on dependency direction.

### 5.3. Adapters and composition root wire the outside

The PostgreSQL adapter implements `OrderReader`, uses a driver or ORM to fetch the record, and maps it to `Order`. The controller only passes the order ID from the request to `GetShippingQuote.execute` and maps the result or error to an HTTP response. In the **composition root** (usually at application startup), we assemble the components:

```typescript
// Wiring example, omitting imports and framework configuration
const orderReader = new PostgresOrderReader(databaseClient);
const quoteShipping = new GetShippingQuote(orderReader);
const controller = new ShippingController(quoteShipping);
router.get("/orders/:id/shipping", controller.handle);
```

This snippet illustrates how dependencies are wired, not a standalone runnable example: the adapter, router, and client classes are application components to be implemented. Wiring at the composition root allows replacing `PostgresOrderReader` with another adapter **without modifying `GetShippingQuote`** as long as the contract still fits.

### 5.4. Testing rules and use cases without a database

```typescript
// Testing example using the test environment's assert API
import { strict as assert } from "node:assert";
import { shippingFee } from "./domain/shipping";
import { GetShippingQuote } from "./application/get-shipping-quote";

assert.equal(
  shippingFee({
    id: "A1", subtotalVnd: 500_000, destination: "ngoai-thanh"
  }),
  0
);

const useCase = new GetShippingQuote({
  findById: async () => ({
    id: "A2", subtotalVnd: 200_000, destination: "noi-thanh"
  })
});
assert.deepEqual(await useCase.execute("A2"), { feeVnd: 25_000 });
```

For comprehensive testing, the team should add cases such as 499,999 VND, suburban orders, non-existent orders, and invalid subtotals. Alongside pure tests, **real adapters still need integration tests** to verify column mappings, queries, transactions, and database connections. Separating boundaries does not make integration testing unnecessary.

### 5.5. When requirements change, what gets edited?

| New requirement | Area typically edited | Area typically unchanged |
| --- | --- | --- |
| Raise free-shipping threshold to 650,000 VND | Domain policy and policy tests | HTTP controller, storage adapter |
| Add a CLI interface sharing the quote logic | Add CLI adapter and wiring | Domain, use case, database adapter |
| Replace PostgreSQL with another data source having equivalent capability | Add/replace `OrderReader` adapter and integration tests | Domain and use case |
| Switch from REST to GraphQL | Inbound adapter and wiring | Policy and use case |
| Add promotions depending on customer profile | Domain/use case, possibly extend data-reading port | Unrelated adapters, depending on contract |

The word "typically" in the table above is intentional: if a change affects contracts, data consistency, or system-wide rules, multiple layers changing together is reasonable. The goal is not to force every change into a single file; the goal is that **the scope of edits corresponds accurately to the nature of the requirement**.

## 6. What Signs Measure Changeability?

Clean Architecture cannot be proven merely with concentric-circle diagrams. We must look at actual code changes:

- **Blast radius:** does changing the ORM force edits to domain/use cases? Does changing a free-shipping condition force edits to the HTTP controller?
- **Import direction:** do domain/application packages import `express`, `spring-web`, `prisma`, `typeorm`, or framework request/response types?
- **Testability:** can calculations and use cases run with fake/in-memory ports without a real database?
- **Substitutability:** can a new adapter satisfy an existing contract without making the use case aware of the provider's name?
- **Understandability and modifiability:** when reading a business requirement, can developers find the policy in one clear location?

These questions can be brought into code reviews and automated architecture checks. For example, lint/module-boundary rules can forbid imports from `infrastructure` or `web` into `domain` and `application`. Dependency checks combined with change-scenario tests help evaluate whether the architecture truly supports changeability or is merely organized into neat folders.

## 7. Misconceptions and Trade-offs in Adoption

**Misconception 1: "Clean Architecture requires four layers and many interfaces for every class."** The four rings are a mental model about levels of policy versus detail. There is no need to create interfaces for pure functions or stable components with a single usage. A port is useful when it expresses a use case's need across a boundary requiring isolation.

**Misconception 2: "Application must never call out to a database or external system."** It can certainly do so at runtime, through a port. The rule to protect is **not importing technical dependencies into policy code**.

**Misconception 3: "Changing a database or framework never touches business logic."** A new technology may not satisfy the queries, transactions, consistency guarantees, or latency the use case requires. In that case, the contract or even the business flow may need redesigning. Architecture simply creates boundaries so issues are visible and handled deliberately.

**Misconception 4: "More layers always mean easier maintenance."** Too many wrappers, mappings, and one-to-one interfaces increase the number of files to read, obscure execution flow, and make simple changes slow. Layering adds value when each boundary prevents a category of change from spreading or makes policy clearer.

### When do benefits typically outweigh costs?

Clean Architecture is especially useful when the business domain has many important rules, multiple inputs/outputs, a long lifespan, strict testing needs, or potential changes in providers and technologies. For a short script or simple CRUD, a lightweight separated design is usually enough; you can start with pure domain functions, a use case with clear responsibilities, and only add ports at boundaries with real needs.

Furthermore, Clean Architecture does not replace distributed design, information security, transactional consistency, error handling, observability, or performance. These concerns must still be designed and tested explicitly.

## 8. How to Evolve Incrementally from a Tightly Coupled Design to Clean Architecture

For an active project, a full rewrite is unnecessary:

1. **Pick the most painful change.** For example, every time shipping fees change, three controllers have to be edited.
2. **Capture current behavior.** Add tests covering the free-shipping threshold, delivery zones, and invalid data to prevent regressions during extraction.
3. **Extract policy into pure code.** Move the fee formula into the domain, using business data types.
4. **Introduce an orchestrating use case.** The use case invokes the policy and defines what data needs to be read or written.
5. **Design ports around the use case's needs.** For example, `OrderReader.findById`; avoid leaking raw ORM APIs inward.
6. **Write adapters and wire at the composition root.** Separate HTTP, SQL, and SDK handling from the policy layer.
7. **Re-verify the scope of edits.** Test scenarios such as changing the formula or swapping an adapter, run the necessary unit and integration tests, and block imports crossing boundaries in the wrong direction.

Only introduce additional boundaries when you observe benefits in testability, code comprehension, or substitutability. A successful refactoring step must **preserve external behavior** while making the internal structure easier to change.

## 9. Self-Check

**Scenario A:** A controller currently validates HTTP, calculates discounts, and executes SQL directly. The company wants to add a nightly job applying the same discount policy. Identify what should live in the domain/use case, what belongs in adapters, and the benefit for the new job.

*Hint:* the discount policy needs a single source of execution; the controller and job are two inbound adapters calling the same use case. Read/write data through ports where technical isolation is needed.

**Scenario B:** The team created `OrderRepository`, but the interface directly returns a `Prisma.OrderGetPayload` object. Which dependency has not been isolated?

*Hint:* the ORM type still leaks across the boundary into the application layer. Convert the data into a business type or an inward-owned contract type, and map it inside the adapter.

**Self-assessment question:** If next week the HTTP API is replaced with another interface while shipping rules stay unchanged, which files should ideally remain untouched? If the answer is "all domain code and the core of the use cases," you have grasped Clean Architecture's changeability goal.

## 10. Key Takeaways

Clean Architecture organizes dependencies so that **volatile components such as UI, databases, and frameworks do not dictate business policies**. Entities and use cases sit at the center; ports express what they need; adapters handle communication with the outside world; the composition root assembles everything. Obeying the Dependency Rule, testing along boundaries, and observing the blast radius of changes are how architectural goals turn into practical benefits.
