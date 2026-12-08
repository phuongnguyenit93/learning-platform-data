# Separation of Concerns, Information Hiding, and Dependency Management

A program may run properly today yet become very hard to modify tomorrow. When a minor change to a business rule forces programmers to modify the user interface, database queries, and notification logic alike, the problem usually lies in the **boundaries between components**.

Three foundational ideas help control this situation:

- **Separation of concerns:** dividing a system into parts responsible for distinct concerns, so each change has a relatively clear place to be handled.
- **Information hiding:** publishing only what outsiders need to know; keeping implementation decisions likely to change behind a stable interface.
- **Dependency management:** controlling which components must know about and call which others, especially the direction of dependencies between business rules and specific technologies.

These three principles reinforce one another: **separation of concerns** identifies boundaries, **information hiding** makes those boundaries meaningful, and **dependency management** keeps boundaries from breaking as the system grows. These are fundamental concepts in computer science and software design, from a small program to a multi-service system.

## 1. Why does software structure affect the cost of change?

Consider an e-commerce application with an order-creation feature. Upon receiving a user request, the program must validate data, calculate the total amount, save the order, and return a result over HTTP. If all of this lives inside one function, that function may look short in the first version, but gradually becomes the edit target for many unrelated kinds of changes:

| New requirement | Piece of knowledge that actually needs changing |
| --- | --- |
| Change input JSON or HTTP response code | HTTP communication |
| Add a discount rule | Pricing policy |
| Migrate from SQLite to PostgreSQL | Data storage |
| Change how order IDs are generated | Identifier generation |
| Add order-creation permission checks | Authorization rules and business execution layer |

If every requirement forces edits to the same block of code, concerns are tangled together. Common consequences include difficulty testing individual rules in isolation, higher risk of cascading bugs, and difficulty for multiple people to work independently.

Two properties help evaluate structure:

- **Cohesion:** how closely related the functions inside a component are to the same purpose. A high-cohesion component is usually easy to name, explain, and modify.
- **Coupling:** how many details of other components a component knows or relies on. The deeper the coupling into implementation details, the more widely changes tend to propagate.

The design goal is usually **high cohesion and controlled coupling**, not eliminating all connections. Components must interact to produce system behavior.

## 2. Separation of concerns: putting each decision in the right place

### 2.1. What is a responsibility?

A *responsibility* is a reason a component is accountable for doing work or a legitimate reason why it needs to change. For example:

- The HTTP controller converts network requests into suitable input data and converts results into responses.
- The use case service orchestrates the order creation workflow.
- The pricing policy determines how line totals are calculated.
- The order repository stores and retrieves orders.
- The email sender component handles communication with the email provider.

**Separation of concerns (SoC)** is the broad principle: each concern has a relatively independent place in the design. The **Single Responsibility Principle (SRP)** applies this idea at the class or module level: there should be one closely related group of reasons to change, rather than bundling responsibilities governed by independent requirement groups.

A class can have multiple methods and still fulfill a single responsibility. Conversely, a 15-line function can still mix multiple responsibilities.

### 2.2. Example: a controller doing too much

The TypeScript snippet below is an example *intentionally poorly designed*; `db` is a hypothetical database query object:

```ts
async function createOrderHttp(request: HttpRequest) {
  const lines = request.body.lines;

  if (!Array.isArray(lines) || lines.length === 0) {
    return { status: 400, body: { error: "Empty order" } };
  }

  const totalVnd = lines.reduce(
    (sum: number, line: OrderLine) =>
      sum + line.quantity * line.unitPriceVnd,
    0
  );

  const orderId = generateOrderId();
  await db.query(
    "INSERT INTO orders (id, total_vnd) VALUES (?, ?)",
    [orderId, totalVnd]
  );

  return { status: 201, body: { orderId, totalVnd } };
}
```

The function simultaneously knows about HTTP, input data structure, pricing logic, ID generation, and SQL. These details do not always change together.

A clearer organization places the controller at the HTTP boundary, the use case handler at the application layer, pricing rules in a policy component, and SQL code in a persistence adapter.

### 2.3. Separate by concern, not merely by line count

Turning one long function into five small functions **does not necessarily** create good boundaries. If those five functions still share a mutable internal data structure or all call SQL directly, they remain tightly coupled.

When choosing where to split, ask:

1. **What can change independently?** Example: promotional formulas and storage technology.
2. **Who needs to know that decision?** The HTTP controller does not need to know how database tables are named.
3. **What are the minimal inputs and outputs?** A pricing policy can take valid order lines and return a total amount.
4. **Are there invariants to protect?** A paid order must not arbitrarily revert to draft state.
5. **Does splitting make program flow easier to follow?** Too many intermediate layers also carry a cost.

### 2.4. Levels of separating concerns

| Level | Example boundary | Problem solved |
| --- | --- | --- |
| Function | `calculateTotal` and `validateOrder` | Keeps each transformation clearly purposed |
| Class or module | `PricingPolicy` and `OrderRepository` | Isolates pricing rules from storage |
| Package or directory | `orders/domain`, `orders/application`, `orders/infrastructure` | Expresses dependency direction and code ownership |
| Process or service | Order service and notification service | Separates deployment and operations when genuinely needed |

There is no rule that every concern must become a microservice. In many cases, separating into modules of **a single application** is simpler and more reliable.

## 3. Information hiding: protecting boundaries against change

### 3.1. What should be hidden?

*Information hiding* is the idea of designing modules around **decisions likely to change** and hiding them from module users. Decisions that typically need hiding include:

- Specific table structures and SQL queries.
- Sorting, searching, and discount calculation algorithms.
- Internal data structures: arrays, hash maps, queues.
- How caching, network retries, or pagination are managed.
- Details of a third-party library or external service.

Outside the module, only the necessary **contract** should be visible: which operations are supported, valid inputs, results, errors, and behavioral commitments.

**Encapsulation** is the mechanism of grouping state and behavior into a unit while controlling access visibility, such as `private` in TypeScript/Java. **Information hiding** is the broader design goal: hiding decisions so other components do not become dependent on them. Having `private` fields while still returning mutable internal structures leaves the boundary weak.

### 3.2. Example: protecting an inventory invariant

Suppose stock quantity must never be negative. If any piece of code can directly mutate an inventory map, this invariant is easily broken.

```ts
class Inventory {
  private readonly available = new Map<string, number>();

  addStock(sku: string, quantity: number): void {
    if (!Number.isSafeInteger(quantity) || quantity <= 0) {
      throw new Error("Quantity must be positive");
    }
    this.available.set(
      sku,
      (this.available.get(sku) ?? 0) + quantity
    );
  }

  reserve(sku: string, quantity: number): void {
    if (!Number.isSafeInteger(quantity) || quantity <= 0) {
      throw new Error("Invalid quantity");
    }

    const current = this.available.get(sku) ?? 0;
    if (current < quantity) {
      throw new Error("Insufficient stock");
    }
    this.available.set(sku, current - quantity);
  }

  getAvailable(sku: string): number {
    return this.available.get(sku) ?? 0;
  }
}
```

Consumers only call `reserve`, `addStock`, or `getAvailable`. They do not need to know whether stock is held in a `Map`, a database, or another structure.

This example illustrates an invariant **within a single object and a single execution thread**. For multiple concurrent order requests, atomic mechanisms at the storage layer—such as transactions, locks, or conditional updates—are needed. Using `private` alone does not prevent two processes from overselling remaining stock.

### 3.3. Public interfaces should be small and business-meaningful

Compare two interfaces for an order store:

```ts
// Exposes storage decisions to callers:
interface LeakyOrderStore {
  runSql(query: string, params: unknown[]): Promise<unknown>;
}

// Expresses capabilities callers actually need:
interface OrderRepository {
  save(order: Order): Promise<void>;
  findById(id: string): Promise<Order | null>;
}
```

In the first version, any caller can write SQL and is impacted when the database or table schema changes. In the second version, changes stay inside the `OrderRepository` implementation as long as the contract holds.

Do not make contracts overly broad. If a use case only needs `save`, a dedicated write interface can be separated. However, splitting interfaces into dozens of tiny fragments solely for formal criteria can make code harder to trace.

**A stable interface is stable in meaning**, not just in name. Changing from "tax-inclusive total" to "tax-exclusive total" can break the contract even when data types and function signatures stay unchanged.

### 3.4. Do not let internal data leak out

A module can accidentally leak information even without exposing SQL methods. For example, returning a direct reference to a mutable array or object lets callers alter state without passing through validation. Copies, compile-time read-only types, immutable value objects, or domain methods can be used to restrict mutation rights.

Note: TypeScript's `readonly` is primarily a compile-time type-system constraint; it does not automatically create deep immutability at runtime.

## 4. Dependency management: who must know whom?

### 4.1. Dependency is a necessary relationship with a cost

Component A depends on B if A must know about B to compile, build, or run properly. There are multiple forms of dependency:

- **Source-code dependency:** A imports classes, functions, or types from B.
- **Runtime dependency:** A needs an object, database, or network service to complete an operation.
- **Data dependency:** A relies on the structure or meaning of data provided by B.
- **Ordering dependency:** A only works if B has already initialized or executed a prior step.

Not all dependencies are bad. The issue is **depending on the right level of abstraction and in a controllable direction**.

For business applications, core rules usually change due to business requirements; HTTP libraries, SQL drivers, or email providers change due to technology. Letting business rules depend directly on each technology forces the core to be edited for external choices.

### 4.2. Dependency Inversion Principle

The Dependency Inversion Principle (DIP) has two main ideas:

1. High-level policy modules should not depend directly on low-level implementation modules; both should depend on appropriate abstractions.
2. Abstractions should not be dictated by implementation details; implementation details should conform to abstract contracts.

For example, `PlaceOrder` knows only `OrderRepository`; the `SqlOrderRepository` class implements that contract using SQL.

```mermaid
flowchart TD
    HTTP["HTTP Controller"] --> UC["PlaceOrder (use case)"]
    UC --> PRICE["PricingPolicy (contract)"]
    UC --> REPO["OrderRepository (contract)"]
    RULE["StandardPricing (implementation)"] -. "implements" .-> PRICE
    SQL["SqlOrderRepository (implementation)"] -. "implements" .-> REPO
    SQL --> DB[("Database")]
```

Solid arrows represent components using a contract; dashed arrows represent components implementing a contract. Although at runtime `PlaceOrder` uses a concrete SQL repository, the business code does not need to import that SQL class. The application startup location (composition root) is responsible for wiring them together.

### 4.3. Dependency injection is not synonymous with DIP

**Dependency injection (DI)** is the technique of supplying dependencies from the outside, typically through a constructor, rather than letting an object instantiate its own dependencies inside its code.

```ts
// Hard-coded dependency on a concrete implementation:
class TightOrderService {
  private readonly repo = new SqlOrderRepository(/* ... */);
}

// Dependencies passed in from outside:
class PlaceOrder {
  constructor(
    private readonly repo: OrderRepository,
    private readonly pricing: PricingPolicy,
    private readonly ids: IdGenerator
  ) {}
}
```

DI makes it easy to swap objects in tests and when configuring the application. DIP answers a deeper question: **in which direction should source code depend, and on contracts defined by whom?** You can use DI and still have tight coupling if constructor parameters are concrete driver classes. Conversely, you do not necessarily need a DI framework to practice DIP; passing arguments manually is sufficient in many applications.

### 4.4. Avoid circular dependencies

If the `orders` module imports `payments` and `payments` also imports `orders` back, modifying, testing, and initializing them can become difficult to control.

```text
Circular dependency:
orders ---> payments
   ^           |
   |-----------|

After reviewing responsibilities:
checkout ---> orders
    |
    +---------> payments
```

A higher-level orchestrating module (`checkout`) can call two independent capabilities. Another approach is emitting events or defining a contract in an appropriate place. Which option to choose depends on synchronization needs, consistency, and acceptable complexity. Do not introduce a message queue solely to resolve a code dependency cycle when shifting responsibilities is enough.

## 5. Running example: designing order creation

The following example uses TypeScript and integer Vietnamese Dong (`VND`) amounts for easy inspection. The code snippets illustrate **the core of the use case**; the HTTP layer, fetching prices from the product catalog, identifier generation, and database connection are wired at the edges of the application.

### 5.1. Defining contracts at the business boundary

```ts
type OrderLine = {
  sku: string;
  quantity: number;
  unitPriceVnd: number;
};

type Order = {
  id: string;
  lines: readonly OrderLine[];
  totalVnd: number;
};

interface PricingPolicy {
  totalVnd(lines: readonly OrderLine[]): number;
}

interface OrderRepository {
  save(order: Order): Promise<void>;
}

interface IdGenerator {
  nextId(): string;
}
```

`PricingPolicy` states *need to calculate total*; `OrderRepository` states *need to save an order*; `IdGenerator` states *need to get an order ID*. They do not force the use case to know discount algorithms, SQL table names, or how UUIDs are generated.

In a real system, `unitPriceVnd` must be retrieved server-side from a trusted pricing source. **Do not trust prices sent by the browser**, because users can alter request payloads. This is a trust-boundary requirement alongside code organization requirements.

### 5.2. The use case orchestrates only necessary behavior

```ts
class PlaceOrder {
  constructor(
    private readonly repo: OrderRepository,
    private readonly pricing: PricingPolicy,
    private readonly ids: IdGenerator
  ) {}

  async execute(lines: readonly OrderLine[]) {
    if (lines.length === 0) {
      throw new Error("Order must have at least one line");
    }

    for (const line of lines) {
      if (
        line.sku.trim() === "" ||
        !Number.isSafeInteger(line.quantity) ||
        line.quantity <= 0 ||
        !Number.isSafeInteger(line.unitPriceVnd) ||
        line.unitPriceVnd < 0
      ) {
        throw new Error("Invalid order line");
      }
    }

    const totalVnd = this.pricing.totalVnd(lines);
    if (!Number.isSafeInteger(totalVnd) || totalVnd < 0) {
      throw new Error("Invalid total");
    }

    const order: Order = {
      id: this.ids.nextId(),
      lines: lines.map((line) => ({ ...line })),
      totalVnd
    };

    await this.repo.save(order);
    return { orderId: order.id, totalVnd: order.totalVnd };
  }
}
```

Here:

- `PlaceOrder` decides the **sequence** of creating an order, checking preconditions, and saving the result.
- `PricingPolicy` is responsible for **how pricing is calculated**.
- `OrderRepository` is responsible for **how orders are saved**.
- `IdGenerator` is responsible for **how IDs are generated**.
- The HTTP controller, if present, only converts data and errors at the communication boundary.

Copying the order lines avoids holding references to input objects that could be mutated externally. For more complex data, consider immutable value objects or appropriate copying mechanisms.

### 5.3. Concrete implementations can be swapped without editing the use case

```ts
class StandardPricing implements PricingPolicy {
  totalVnd(lines: readonly OrderLine[]): number {
    return lines.reduce(
      (sum, line) => sum + line.quantity * line.unitPriceVnd,
      0
    );
  }
}

class InMemoryOrderRepository implements OrderRepository {
  private readonly orders = new Map<string, Order>();

  async save(order: Order): Promise<void> {
    this.orders.set(order.id, {
      ...order,
      lines: order.lines.map((line) => ({ ...line }))
    });
  }

  async findById(id: string): Promise<Order | undefined> {
    const order = this.orders.get(id);
    return order
      ? { ...order, lines: order.lines.map((line) => ({ ...line })) }
      : undefined;
  }
}

class SequentialIds implements IdGenerator {
  private next = 1;

  nextId(): string {
    return "ORD-" + this.next++;
  }
}

// Composition root: where implementations are wired together at startup.
const repo = new InMemoryOrderRepository();
const service = new PlaceOrder(
  repo,
  new StandardPricing(),
  new SequentialIds()
);
```

`InMemoryOrderRepository` is suitable for examples or testing, and **has no durability after the process exits**. In a real product, it can be replaced with `SqlOrderRepository` implementing the same contract, handling transactions and appropriate storage errors. `SequentialIds` is also purely illustrative; multi-process identifiers must guarantee uniqueness according to system requirements.

An intentional design limitation: the example separates the save operation via a contract, but does not yet address duplicate-ID prevention, concurrent inventory updates, payment, or distributed transactions. Those concerns require dedicated mechanisms at the data layer and within the business workflow.

### 5.4. Testing policy independently

Because the use case receives its dependencies via its constructor, it can be tested without running an HTTP server or a real database:

```ts
let savedOrder: Order | undefined;

const fakeRepo: OrderRepository = {
  async save(order) {
    savedOrder = order;
  }
};

const fixedPricing: PricingPolicy = {
  totalVnd() {
    return 125_000;
  }
};

const fixedIds: IdGenerator = {
  nextId() {
    return "ORD-TEST";
  }
};

const useCase = new PlaceOrder(fakeRepo, fixedPricing, fixedIds);
const result = await useCase.execute([
  { sku: "BOOK-01", quantity: 1, unitPriceVnd: 125_000 }
]);

console.assert(result.orderId === "ORD-TEST");
console.assert(result.totalVnd === 125_000);
console.assert(savedOrder?.id === "ORD-TEST");
```

This is an illustrative test for the success path; invalid input scenarios and data-save failure cases need to be added. `console.assert` only prints diagnostics when a condition fails, so in real projects use a test runner with assertions that throw errors and report results clearly. At the same time, **integration tests** against real SQL storage are required to confirm that the implementation obeys the contract; using fakes alone cannot detect discrepancies in transactions, schemas, or unique constraints.

## 6. What happens when requirements change?

A good design shows its value most clearly when changes arrive:

| Change | Expected edit location | Components minimally affected |
| --- | --- | --- |
| Add a discount promotion | `PricingPolicy` implementation or related policy | HTTP, order repository |
| Switch databases | `OrderRepository` implementation and configuration | Use case, pricing policy |
| Change REST response format | Controller / DTO mapper | Pricing policy, order repository |
| Change ID generation scheme | `IdGenerator` implementation | Use case, pricing policy |
| Change order authorization rules | Authorization policy and policy call site | SQL driver, ID generation mechanism |

These rows are **design goals**, not absolute guarantees. If a business change genuinely alters the meaning of a contract, needing to update multiple components is reasonable. Do not keep an old interface unchanged at all costs if it becomes inaccurate or misleading.

## 7. Complex dependencies still need dedicated handling

### 7.1. Transactions and side effects

Splitting into modules does not automatically guarantee atomicity. If a use case writes an order to the database, calls a payment gateway, and sends an email, situations can occur where payment is collected yet saving the order fails, or the email is sent and then the database transaction rolls back.

It is important to distinguish:

- Changes within the same database can be placed in an appropriate **transaction**.
- Side effects to other services require designing **idempotency**, retry handling, durable events, or a **transactional outbox** mechanism depending on requirements.
- When consistency across multiple long-running steps is needed, compensating workflows like **sagas** can be used, accompanied by explicit states and error handling.

Module boundaries identify who owns each decision. Consistency mechanisms are what protect data when multiple components participate.

### 7.2. Cross-cutting concerns

Logging, metrics, authentication, and access control often appear across many parts of a system. It is not necessary to copy every handling snippet into every use case:

- Middleware or adapters are suitable for common tasks at the HTTP boundary, such as reading tokens or recording processing latency.
- Rules about **who is permitted to perform which business action** should be enforced at an appropriate trusted boundary, typically at the application or business domain layer, so they are not bypassed when an entry point other than HTTP exists.
- Metrics and loggers should have clear interfaces, avoiding coupling core logic to a specific observability library.

### 7.3. Contract stability

Merely using an interface does not automatically isolate changes. If the `OrderRepository` interface directly takes a `SqlRow`, the use case still depends on the storage model. If an API returns unnecessary internal fields, callers will gradually rely on them, making field removal difficult.

Treat an interface as a promise about **behavior**, **data**, and **errors**. When modifying it, check contract consumers and run compatibility tests.

## 8. Common mistakes and how to adjust

| Mistake | Why it is harmful | How to adjust |
| --- | --- | --- |
| One class handles HTTP, pricing, SQL, and sending email | Multiple reasons to change are concentrated together | Separate adapters, use cases, policies, and integrators |
| Splitting into dozens of classes that only forward one method | Increases files to read without adding useful boundaries | Create classes only when there is a responsibility or decision to isolate |
| Overusing interfaces for every class | Increases navigation, naming, and configuration overhead | Use abstractions where substitution is needed or to protect a boundary |
| Allowing callers to directly mutate an object's state | Easily breaks invariants | Provide methods expressing business operations |
| Bringing SQL, HTTP requests, or framework objects into business core | Couples core logic to technology | Convert to appropriate data types at boundaries |
| Two modules import each other | Hard to change, initialize, and test | Review orchestration responsibilities or extract shared contracts |
| Testing everything only through HTTP + database | Slow, hard to pinpoint where errors occur | Combine unit tests for policies with integration tests at boundaries |
| Turning every feature into a microservice | Increases network, operational, and consistency costs | Start with clear modules; split processes when practical reasons exist |

Sometimes the simplest design is just two functions in the same file. Boundaries are a tool to manage change, not a goal to maximize the count of classes or interfaces.

## 9. Practical workflow when designing or refactoring code

**Step 1 – List behaviors and likely changes.** For the order example: input validation, pricing, data persistence, payment orchestration, response formatting. Mark which behaviors belong to the same policy.

**Step 2 – Identify stable parts and volatile parts.** The rule "an order must have at least one line item" differs from the decision "store using PostgreSQL." The core should know only the technical capabilities it needs.

**Step 3 – Define contracts from the consumer's perspective.** Instead of designing an SQL class and forcing all callers to conform, ask what operations the use case needs: `save(order)`, `findById(id)`, or `reserveStock(sku, quantity)`.

**Step 4 – Choose dependency direction.** Business rules call contracts; adapters implement contracts. The application startup location wires concrete implementations to use cases.

**Step 5 – Protect invariants and data.** Do not expose internal state structures if outsiders do not need them. Check both mutating objects via references and concurrent updates across multiple processes.

**Step 6 – Test by boundary.** Test pricing policies in isolation, test use cases with fakes, and test real persistence with integration tests. Use failure scenarios to verify contracts.

**Step 7 – Evaluate after a real change.** If changing a pricing policy still requires editing multiple HTTP or SQL classes, review where responsibilities live or which data types are leaking. If you have to trace through too many pass-through layers, consider merging them.

## 10. Practice exercises

**Exercise 1 – Find mixed concerns.** A `registerUser` function validates email, hashes the password, executes SQL, sends a welcome email, and returns an HTTP status code. Group the responsibilities and point out which group changes when switching email providers.

*Hint:* input validation and account rules belong to application/domain, storage belongs to repository, sending email belongs to an adapter, and responses belong to HTTP. Switching providers should primarily affect the email adapter along with its configuration and corresponding integration tests.

**Exercise 2 – Find leaked details.** A `CustomerRepository` interface has a `runSql(text: string)` method, and all business services write their own queries. What happens if a table is renamed? Propose two methods with business-level intent.

*Hint:* renaming a table can ripple across many services. Methods like `findById(id)` and `save(customer)` keep SQL behind the contract.

**Exercise 3 – Adjust dependency direction.** `OrderService` directly instantiates `PostgresOrderRepository` in its constructor. Change the design so a fake repository can be used in tests. Why does merely moving the `new` statement into another method inside `OrderService` fail to fully resolve the coupling?

*Hint:* pass `OrderRepository` through the constructor and wire `PostgresOrderRepository` at application startup. If `OrderService` still imports the PostgreSQL class, high-level policy still knows about technology details.

## 11. Core takeaways

When reviewing a module, ask yourself three questions:

1. **Responsibility:** what kinds of requirements cause this module to change?
2. **Information:** what internal decisions are leaking through the API or returned data?
3. **Dependencies:** if a library, algorithm, or database is replaced, how many other modules must be modified?

A good structure does not completely eliminate multi-file edits. It ensures common changes happen in the **right places**, keeps invariants protected, and helps developers understand the system through small, meaningful contracts. That is the foundation for continuing to study object-oriented design, layered architecture, software testing, distributed systems, and long-term maintainability.
