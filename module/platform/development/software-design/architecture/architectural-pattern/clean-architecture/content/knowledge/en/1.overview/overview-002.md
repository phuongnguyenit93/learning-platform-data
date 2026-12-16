# Business Policy and Technical Details in a Software System

In a software system, there are decisions that describe **what the system must do from a business perspective**, and there are decisions that describe **which technologies the system uses to carry it out**. Distinguishing between these two kinds of decisions is the foundation of **Clean Architecture**: keeping business policy on the inside, placing the UI, databases, and frameworks on the outside, and enforcing source-code dependencies to obey the **Dependency Rule** (the inward dependency rule).

After this lesson, learners can:

- Identify business policies, domain-level rules, and application-level workflows.
- Distinguish policy from implementation details such as HTTP, ORM, SQL, libraries, and third-party services.
- Explain why policy must be independent of I/O mechanisms, persistence, and frameworks.
- Design entities/domain services, use cases, boundaries (ports), adapters, and a composition root in a concrete example.
- Determine where each type of rule should be tested and recognize cases that are commonly misclassified.

## 1. Two Types of Decisions Coexisting in Software

Suppose a store has a requirement: *Orders from 1,000,000 VND receive a 10% discount on item value, capped at 100,000 VND*. This is a **business policy**: it determines the amount the customer must pay, regardless of whether the customer buys on the website, via a mobile app, or at the counter.

To implement this policy, the development team also has to decide whether to use REST or GraphQL, PostgreSQL or MySQL, which ORM, which framework, and how to display the result. These are **technical details**. They can be very important for performance, reliability, security, and operations, yet they do not define the discount rule itself.

If the pricing code lives inside an HTTP controller or SQL queries tied to a specific framework, adding a sales channel or switching storage technology may force the team to edit the same rule in multiple places. If the rule is expressed as an independent component, multiple channels can share a single policy and test it without starting a server or a database.

**Core principle:** decisions that may change due to business requirements should be expressed using business language and structure; decisions that may change due to technology choices should be isolated at appropriate system boundaries.

## 2. What Is a Business Policy?

A **business policy** is the set of rules, constraints, and decisions that guide how the system handles situations within a specific domain. It typically answers questions such as:

- What conditions permit or prevent an action?
- How is a value calculated?
- Which states are valid, and which state transitions are forbidden?
- What information must be kept consistent?
- Which steps must a business workflow execute, and in what order?

For example: "Do not allow canceling an order already handed over to the shipping carrier", "Do not grant a credit limit exceeding the allowed risk level", and "Employees may only approve expenses within their authority" are all policies. They can be added, modified, or given exceptions over time.

In Clean Architecture, two levels of policy can be distinguished:

| Level | Responsibility | Examples |
| --- | --- | --- |
| **Domain business policy (entity / domain)** | Rules, calculations, and invariants with core meaning, relatively stable within the domain. | How discounts are calculated, order state transition conditions, non-negative balance rule. |
| **Application policy (use case)** | Orchestrates a specific user or system goal: accepts input, calls the domain, interacts with boundaries, and produces output. | "Place order": fetch trusted product prices, calculate total, persist order, and return order ID. |

A use case **is also part of the system's policy**. It is not merely a pass-through layer calling a repository: the use case decides *how the workflow must unfold* and *what conditions must be satisfied* to accomplish a goal. Conversely, an entity or domain service should not know which screen triggered the workflow.

### Invariants and workflows

An **invariant** is a condition that must always hold true across valid states of a business object—for instance, purchase quantity must be a positive integer. An **application workflow** defines the sequence of actions—for instance, check catalog → price order → save order.

Not every rule needs an `Entity` class. A pure calculation can live in a function or domain service. A workflow spanning multiple objects and communication ports usually belongs in a use case. Choose an organization that expresses the rule accurately rather than creating classes out of habit.

## 3. What Are Technical Details?

**Technical details (implementation details / mechanisms)** are the choices that enable the system to realize policies and communicate with the outside world.

| Concern | Policy to protect | Changeable implementation detail |
| --- | --- | --- |
| Receiving requests | Under what conditions a user is allowed to place an order | REST endpoint, GraphQL resolver, CLI, message consumer |
| Persistence | What data a valid order holds and must persist long-term | PostgreSQL, MongoDB, ORM, table schema, SQL |
| Payment | When to charge, when to refund, and success criteria | Payment provider API, webhooks, HTTP client |
| Authentication & authorization | Who has permission to perform which action | JWT, OAuth, cookies, middleware, identity provider |
| Notifications | Which business events need to notify whom | Email, SMS, message broker, HTML templates |
| Time | Payment deadlines or accepted time windows | System clock, date/time library, time service |

A requirement can involve both sides. For instance, *"only managers may refund amounts over 5 million VND"* is a business rule; *"reading the manager role from a JWT claim signed by the identity provider"* is the mechanism for obtaining information to enforce that rule.

"Details" should not be misunderstood as "unimportant." Database outages, data leaks, or duplicate transactions can cause severe damage. Treating them as details with respect to **architectural dependencies** simply means concrete libraries and technologies should not dictate the structure of business rules.

## 4. The Boundary Between Both Sides Under the Dependency Rule

In Clean Architecture, **source-code** dependencies point from outer rings toward inner rings. A core component does not need to import controllers, ORMs, databases, or third-party SDKs to execute its rules.

~~~mermaid
flowchart TB
    subgraph O["Outer rings: UI and infrastructure"]
        H["HTTP adapter"]
        S["SQL adapter"]
        C["Composition root"]
    end
    subgraph A["Application: application policy"]
        U["Use case: PlaceOrder"]
        P["Ports: ProductCatalog, OrderStore"]
    end
    subgraph D["Domain: core policy"]
        E["priceOrder / pricing rules"]
    end
    H --> U
    U --> P
    U --> E
    S -. "implements" .-> P
    C --> H
    C --> S
    C --> U
~~~

The arrows indicate **source-code dependencies**, not execution order. At runtime, the use case may call a method on `OrderStore`, and that call is dispatched to the SQL adapter instance. Yet it is the SQL adapter class that imports or implements the `OrderStore` interface defined by the application; the use case never imports the SQL adapter. That is **dependency inversion**.

Three elements maintain this boundary:

1. **Boundary / port**: an interface describing the inside's needs in business terms, such as `OrderStore.create(order)` or `ProductCatalog.getPrices(ids)`.
2. **Adapter**: translates between concrete mechanisms (HTTP, SQL, SDKs) and the data and behavior required by the port, or vice versa.
3. **Composition root**: the assembly point in the outer ring that instantiates objects, configures concrete adapters, and injects them into use cases.

Inward arrows also govern **data types**. If a use case directly accepts an `HttpRequest`, returns an `HttpResponse`, or accepts a `PrismaClient`, then the inside already depends on outer-ring definitions, even if those classes reside in folders named `domain` or `application`.

## 5. End-to-End Example: Creating an Order with a Discount Policy

Assume a sales system has the following rules:

1. The customer submits a list of products and quantities. An order must have at least one line; each line's quantity is a positive integer.
2. Unit prices are looked up from the server-side catalog; prices sent by the browser are not trusted.
3. An item subtotal of **1,000,000 VND or more** receives a **10%** discount, capped at **100,000 VND**. Shipping fees and taxes are excluded from this example.
4. Monetary amounts are calculated in **integer VND**; the discount result is rounded down to the nearest whole VND.
5. Once created successfully, the order is saved with the unit prices and amounts calculated at creation time.

These are hypothetical rules for a learning scenario, not universal rules across all e-commerce systems.

### 5.1. Domain: pricing without knowing HTTP or SQL

~~~ts
// domain/order-pricing.ts
export type PricedLine = Readonly<{
  productId: string;
  quantity: number;
  unitPriceVnd: number;
}>;

export type OrderAmount = Readonly<{
  subtotalVnd: number;
  discountVnd: number;
  totalVnd: number;
}>;

export function priceOrder(lines: readonly PricedLine[]): OrderAmount {
  if (lines.length === 0) {
    throw new Error("Order must contain at least one product");
  }

  const subtotalVnd = lines.reduce((sum, line) => {
    if (
      !Number.isSafeInteger(line.quantity) ||
      line.quantity <= 0 ||
      !Number.isSafeInteger(line.unitPriceVnd) ||
      line.unitPriceVnd < 0
    ) {
      throw new Error("Invalid product quantity or price");
    }

    const lineTotal = line.quantity * line.unitPriceVnd;
    const nextSubtotal = sum + lineTotal;
    if (!Number.isSafeInteger(nextSubtotal)) {
      throw new Error("Order value exceeds safe integer limit");
    }
    return nextSubtotal;
  }, 0);

  const discountVnd =
    subtotalVnd >= 1_000_000
      ? Math.min(Math.floor(subtotalVnd / 10), 100_000)
      : 0;

  return {
    subtotalVnd,
    discountVnd,
    totalVnd: subtotalVnd - discountVnd,
  };
}
~~~

The `priceOrder` function uses only input data and business rules. It does not know whether data came from HTTP, a mobile app, a CSV file, or a batch job. Nor does it open a database connection. Consequently, changing the discount threshold only requires reviewing the policy and its corresponding tests.

In a real system, money might be modeled with a value object or minor-unit integer (such as `bigint` when necessary), explicitly specifying currency, rounding, tax, promotion precedence, and price-lock timing. For this simple integer-VND example, `Number.isSafeInteger` prevents calculations from exceeding JavaScript's safe integer range.

### 5.2. Application: orchestrating the use case through ports

A port is a contract needed by the use case, not a mirror of an ORM API.

~~~ts
// application/ports.ts
import type { OrderAmount, PricedLine } from "../domain/order-pricing";

export interface ProductCatalog {
  getPrices(productIds: readonly string[]): Promise<ReadonlyMap<string, number>>;
}

export type OrderDraft = Readonly<{
  customerId: string;
  lines: readonly PricedLine[];
  amount: OrderAmount;
}>;

export interface OrderStore {
  create(order: OrderDraft): Promise<string>;
}
~~~

~~~ts
// application/place-order.ts
import { priceOrder } from "../domain/order-pricing";
import type { OrderStore, ProductCatalog } from "./ports";

export type PlaceOrderInput = Readonly<{
  customerId: string;
  items: readonly { productId: string; quantity: number }[];
}>;

export class PlaceOrder {
  constructor(
    private readonly catalog: ProductCatalog,
    private readonly orders: OrderStore,
  ) {}

  async execute(input: PlaceOrderInput) {
    if (!input.customerId) {
      throw new Error("Customer is required");
    }

    const prices = await this.catalog.getPrices(
      input.items.map((item) => item.productId),
    );
    const lines = input.items.map((item) => {
      const unitPriceVnd = prices.get(item.productId);
      if (unitPriceVnd === undefined) {
        throw new Error("Product does not exist in catalog");
      }
      return { ...item, unitPriceVnd };
    });

    const amount = priceOrder(lines);
    const orderId = await this.orders.create({
      customerId: input.customerId,
      lines,
      amount,
    });

    return { orderId, totalVnd: amount.totalVnd };
  }
}
~~~

`PlaceOrder` owns the application policy: fetch trusted prices, apply the pricing policy, persist the order, return the result. It depends only on the domain and two ports. Storage technology and request ingestion mechanisms are chosen in the outer ring.

This example focuses on dependency boundaries. A real system needs appropriate additional constraints, such as verifying order placement permissions, checking whether products are still active for sale, preventing duplicate orders, controlling inventory, and handling concurrency when prices change. Those requirements must be designed into corresponding policies or consistency mechanisms rather than inferred solely from this example.

### 5.3. Adapters: connecting with UI and databases

An HTTP adapter receives and validates request shape, extracts the authenticated identity from the framework context, invokes the use case, and turns the result into an HTTP status code. It **does not** recalculate the discount itself:

~~~ts
// infrastructure/http/order-route.ts (illustrative code)
router.post("/orders", async (req, res, next) => {
  try {
    const output = await placeOrder.execute({
      customerId: req.auth.userId,
      items: req.body.items,
    });
    res.status(201).json(output);
  } catch (error) {
    next(error);
  }
});
~~~

Here it is assumed that middleware has already authenticated `req.auth` and the adapter validates the structure of `req.body`. Translating business errors, validation errors, and database errors into appropriate HTTP statuses also belongs to the outer communication layer.

A SQL adapter implements `OrderStore`, converting business data into persistence operations:

~~~ts
// infrastructure/sql/sql-order-store.ts (illustrative code)
import type { OrderDraft, OrderStore } from "../../application/ports";

export class SqlOrderStore implements OrderStore {
  constructor(private readonly db: Database) {}

  async create(order: OrderDraft): Promise<string> {
    return this.db.transaction(async (tx) => {
      const orderId = await tx.insertOrder({
        customerId: order.customerId,
        ...order.amount,
      });
      for (const line of order.lines) {
        await tx.insertOrderLine(orderId, line);
      }
      return orderId;
    });
  }
}
~~~

`Database` and `tx.insertOrder` above are illustrative infrastructure APIs, not the standard API of any specific ORM. The product catalog adapter will likewise implement `ProductCatalog`. What matters is that **adapters depend on inner contracts**, while the use case never needs to know table names or SQL library method names.

The composition root sits at application startup:

~~~ts
// infrastructure/bootstrap.ts (illustrative code)
const database = createDatabase(config.databaseUrl);
const catalog = new SqlProductCatalog(database);
const orders = new SqlOrderStore(database);
const placeOrder = new PlaceOrder(catalog, orders);
const router = createOrderRouter(placeOrder);

startHttpServer(router);
~~~

The composition root knows both the inside and the outside in order to wire them together. This does not violate the Dependency Rule, because it lives in the outer ring and does not force the domain or use cases to reference technical mechanisms.

## 6. Testing Policies Independently of Technology

Once separated, a rule can be tested like an ordinary data transformation:

~~~ts
// domain/order-pricing.test.ts
import { strict as assert } from "node:assert";
import { priceOrder } from "./order-pricing";

const result = priceOrder([
  { productId: "book", quantity: 2, unitPriceVnd: 600_000 },
]);

assert.deepEqual(result, {
  subtotalVnd: 1_200_000,
  discountVnd: 100_000, // 10% = 120,000, capped at maximum
  totalVnd: 1_100_000,
});

assert.equal(
  priceOrder([{ productId: "pen", quantity: 2, unitPriceVnd: 400_000 }])
    .discountVnd,
  0,
);
~~~

The use case can be tested with a **fake adapter** or stub implementing the exact port, with no database needed:

~~~ts
// application/place-order.test.ts (abridged)
import { strict as assert } from "node:assert";
import { PlaceOrder } from "./place-order";
import type { OrderDraft, OrderStore, ProductCatalog } from "./ports";

const catalog: ProductCatalog = {
  async getPrices() {
    return new Map([["book", 600_000]]);
  },
};

const saved: OrderDraft[] = [];
const orders: OrderStore = {
  async create(order) {
    saved.push(order);
    return "order-123";
  },
};

const output = await new PlaceOrder(catalog, orders).execute({
  customerId: "customer-1",
  items: [{ productId: "book", quantity: 2 }],
});

assert.equal(output.totalVnd, 1_100_000);
assert.equal(output.orderId, "order-123");
assert.equal(saved[0]?.amount.discountVnd, 100_000);
~~~

Worthwhile tests to add include the exact 1,000,000 VND threshold, one VND below the threshold, zero or negative quantity, negative price, missing catalog items, and storage failures. Separate integration tests will verify that the SQL adapter saves the locked-in prices accurately, transactions work, and the HTTP adapter translates errors correctly. Unit tests prove the rules and use-case behavior; integration tests prove the mechanisms actually connect properly.

## 7. What Happens When Requirements Change?

| Change | Primary area to inspect | Area kept independent |
| --- | --- | --- |
| Discount changes to 8%, capped at 150,000 VND | `priceOrder` rule and domain tests | HTTP framework, SQL configuration |
| Add a mobile-app ordering channel | Inbound adapter for the new mobile/API channel | Discount rule, place-order use case |
| Migrate from SQL to another storage service | `OrderStore` adapter and integration tests | Use case and domain, if contract still fits |
| Add an approval workflow for high-value orders | Use case and related policies | Unrelated pricing logic |
| Switch identity provider | Authentication adapter, identity/permission mapping | Business rules deciding who may place/cancel orders |

Good separation **limits the blast radius of change**; it does not guarantee every change touches only a single file. When the business alters data structures, port contracts, transactions, or output views, related components may need to change together. The objective is to preserve dependency direction and keep reasons to change in the right places.

## 8. Commonly Confused Cases

**1. "Data lives in the database, so rules must be written in SQL."** Data may be stored in SQL, yet order policies do not necessarily belong in SQL. `UNIQUE` constraints, foreign keys, and transactions are tools for protecting data integrity; they can complement business rules in the domain/use case. A stored procedure should not become the sole definition of pricing rules if multiple other channels also need them.

**2. "Using ports for every function is Clean Architecture."** Ports are valuable at boundaries where mechanisms must be swapped or dependencies isolated—such as data stores, email, clocks, or payment gateways. Wrapping every pure calculation in an interface raises comprehension and maintenance costs without commensurate benefit.

**3. "All rules go into entities."** Pricing rules or order invariants belong in the domain; orchestrating price lookup, persisting the order, or sending post-order notifications belongs in the use case. Policy exists at multiple levels. Stuffing an entire workflow into an entity forces the domain to know about external operations it should not know.

**4. "Data flows from the use case out to SQL, so source code must depend on SQL."** **Runtime call direction** is not identical to **source-code import direction**. The use case calls a port; the SQL adapter implements the port; the composition root wires both sides. That is the core value of dependency inversion.

**5. "Security, transactions, and performance are just details, so skip them."** Security and consistency are essential requirements. However, "preventing users from viewing other users' orders" is an authorization policy, while reading a token from a header is a mechanism. Likewise, "never creating an order twice on double-clicks" is a behavioral requirement; locks, idempotency keys, and transactions are mechanisms that enforce it.

**6. "Splitting folders is enough, as long as folders are named right."** An `application/PlaceOrder` class that directly imports `PrismaClient` still depends on the ORM. Folder names are no substitute for checking actual dependency directions.

**7. "Moving adapters outside automatically solves consistency."** If a use case both writes to the database and calls a payment service or publishes an event, port boundaries alone do not ensure both operations are atomic or recoverable if one fails. You must decide the consistency policy first, then pick transactions, outbox, idempotency, sagas, or compensating mechanisms as appropriate.

## 9. How to Classify a Decision During Design

When encountering a new requirement, answer in order:

1. **Origin of the decision:** does a domain expert change this condition, or does the engineering team change the implementation tool?
2. **Meaning across channels:** if the website were replaced by mobile, CLI, or a batch job, would the rule still hold?
3. **Meaning across infrastructure:** if the database, framework, or API provider changed, would the rule still hold?
4. **Data boundary:** what business data does the inside need to know, and is it accidentally accepting HTTP, ORM, or SDK types?
5. **Testing:** can critical rules be verified solely via inputs and outputs without booting infrastructure?

For instance, "VIP customers get free shipping when meeting the minimum purchase" is a policy; using Redis to store VIP tiers is a technical choice. The use case may need a `CustomerTierPort` to fetch the tier, while the free-shipping rule itself must be expressed inside the appropriate policy layer.

Not every project requires the same degree of layering. For a small program, one domain module and one use case may suffice. Add boundaries when there is a dependency needing isolation or changeability with real practical value, and keep contracts narrow enough to reflect the use case's actual needs.

## 10. Self-Check

**Scenario A:** The system allows canceling an order if it has not yet been handed to the carrier; the operations team wants to replace PostgreSQL with another database system. Where does the cancellation rule live? Which parts should change?

<details>
<summary>Suggested answer</summary>

The order-cancellation condition is a domain policy (typically represented in order state/behavior). The cancel-order use case loads the order, checks permissions, applies the rule, and persists the result through a port. When switching databases, the storage adapter and its integration tests change; the cancellation policy does not need to depend on the new database.

</details>

**Scenario B:** A framework provides an authorization decorator `@Roles("admin")`. The team wants to use this decorator directly inside an entity. What is the problem?

<details>
<summary>Suggested answer</summary>

The entity would become aware of the framework and risk coupling authorization rules to how the framework represents roles. An adapter or outer communication layer can authenticate and translate credentials into an identity/permission representation the inside understands; the policy permitting the action should be enforced in the appropriate domain/use case.

</details>

**Scenario C:** A use case already depends on `PaymentPort`; switching payment providers requires no edits to the use case. Can we conclude the system handles duplicate-payment errors or failures after charging properly?

<details>
<summary>Suggested answer</summary>

Not yet. A port only reduces coupling to the SDK and provider. You still need to define payment policies, idempotency requirements, transaction states, and recovery mechanisms (e.g., persisting state, webhooks, safe retries, outbox/saga where appropriate), and test failure and concurrency scenarios.

</details>

## Conclusion

In Clean Architecture, **business policies** express the conditions, calculations, invariants, and workflows that deliver value for the system; **technical details** provide the means to ingest requests, persist data, invoke services, and operate the software. Entities/domain services hold core rules, use cases orchestrate application goals, ports describe needs at boundaries, adapters implement them using concrete technologies, and the composition root wires everything together.

The most important criterion for evaluating separation lies not in the number of layers or folder names, but in **source-code dependency direction** and **the ability to test and modify policies independently of technology**.
