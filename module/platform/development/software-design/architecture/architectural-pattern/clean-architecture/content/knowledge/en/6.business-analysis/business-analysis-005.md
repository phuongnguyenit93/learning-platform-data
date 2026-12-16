# Classifying Rules Across Entities, Domain Services, and Use Cases

When translating business requirements into source code, a crucial decision is: **should this rule live in an entity, a domain service, or a use case?** All three can hold business logic, yet they protect different kinds of decisions. Placed in the wrong layer, entities degenerate into data structures devoid of behavior, domain services turn into "catch-all buckets," and use cases bloat from mixing business calculations with database and framework control.

In **Clean Architecture**, the goal is not merely splitting code into directories. **Business policies** must remain independent of UI, databases, and frameworks under the **Dependency Rule**. Entities represent objects together with their invariants; domain services represent domain decisions lacking a single natural entity owner; use cases organize an application goal, collaborating with domain components through boundaries and ports. Adapters and the composition root handle technology, never overriding inner-layer policies.

This lesson belongs to the **Business Analysis** chapter and shows how to place rules accurately through classification questions, responsibility tables, code examples, tests, and tricky edge cases.

After this lesson, you will be able to:

- Distinguish **object invariants**, **multi-concept domain decisions**, and **application workflows**.
- Explain when to favor an entity, when to use a domain service, and when to keep logic in a use case.
- Build a rule classification table noting rationale, required data, and confirming tests.
- Design an ordering flow using entities, domain services, output ports, use cases, and adapters without leaking HTTP or ORM into the core.
- Recognize and refactor "fat controllers," "anemic domain models," "god services," and duplicated policy logic.

## 1. Reading Requirements as Concrete Decisions

Suppose an online store has these requirements:

> Active customers can place orders. Each order line must have a positive integer quantity. Product prices come from the store catalog. GOLD customers receive a 10% discount when subtotal reaches 500,000 VND, capped at 100,000 VND. The order is saved before reporting placement success.

This is not a single rule. There are at least five distinct decisions:

1. **Order invariant:** each line quantity must be a positive integer.
2. **Customer status:** suspended customers cannot place orders.
3. **Pricing policy:** discount eligibility and formula depend on customer tier and subtotal.
4. **Application policy:** fetch trusted prices, compute discount, confirm order, then persist.
5. **Technical mechanism:** controller reads the request; adapter queries products and writes data to the database.

If all of these are stuffed into one `placeOrder()` function inside a controller, it becomes hard to tell what must stay intact when changing UI channels versus what may change when swapping technologies. **Rule classification begins by decomposing requirement statements into testable propositions** before selecting classes or folders.

## 2. Three Ownership Levels for Business Logic

| Component | Core Question | What It Owns | Examples |
| --- | --- | --- | --- |
| **Entity / Value Object** | "What must always be true for this object or value?" | State, behavior, and invariants of a single domain concept. | `Order.addLine()` rejects non-positive quantities; `Order.confirm()` forbids confirming an empty order; `Customer.ensureActive()`. |
| **Domain Service** | "Does this business decision span multiple objects/concepts and belong naturally to none?" | A pure domain calculation, policy, or operation with clear ubiquitous language. | `DiscountPolicy.calculate(order, customer)` based on order subtotal and customer tier. |
| **Use Case / Application Service** | "To fulfill the user's goal, which steps must the system invoke, and in what order?" | Application orchestration, fetching data via ports, transactions, authorization, outcomes. | `PlaceOrder.execute()` loads customer and product prices, builds order, invokes discount policy, and persists. |

These three levels **do not form mutually exclusive silos**. One large business decision may require:

- An entity protecting an intrinsic invariant.
- A domain service computing a policy across multiple objects.
- A use case enforcing the proper sequence to apply that policy.
- An adapter enforcing persistence or concurrency controls so the result holds at runtime.

What matters is that each **policy meaning** has one clear owner, even if supplementary guards exist at boundaries or in the database.

## 3. When Does a Rule Belong in an Entity?

An **Entity** has continuous identity over time (e.g., order `ORD-42`) and is typically responsible for keeping its own state valid. A **Value Object** has no independent identity and usually guards value validity, such as `Money`, `EmailAddress`, or `DateRange`. When the question is "can this object or value exist in that state?", consider placing the rule here.

### 3.1. Rules with a Natural Subject

Examples:

- An `Order` cannot contain a line with quantity 0.
- An `Order` cannot have its item list edited after confirmation, if business policy forbids it.
- An `Account` cannot withdraw beyond available balance (in systems with that rule).
- A `ReservationPeriod` requires end time after start time.

The rule's phrasing typically reads **"an order must...", "an account may not...", "a period always..."**. Any caller manipulating the object must obey it.

### 3.2. Behavior Must Protect State, Not Just Store Data

An entity with only getters and setters for every field—leaving all checks in controllers—easily turns into an **anemic domain model**. For example, if both a controller and a batch job can run `order.status = "CONFIRMED"` without passing through guarded behavior, different entry points can bypass the same invariant.

A clearer design:

~~~ts
class Order {
  private status: "DRAFT" | "CONFIRMED" = "DRAFT";
  private readonly lines: { quantity: number }[] = [];

  addLine(quantity: number): void {
    if (this.status !== "DRAFT") {
      throw new Error("Cannot modify a confirmed order");
    }
    if (!Number.isSafeInteger(quantity) || quantity <= 0) {
      throw new Error("Quantity must be a positive integer");
    }
    this.lines.push({ quantity });
  }

  confirm(): void {
    if (this.status !== "DRAFT" || this.lines.length === 0) {
      throw new Error("Cannot confirm an invalid order");
    }
    this.status = "CONFIRMED";
  }
}
~~~

This is condensed to illustrate behavior. When a system includes currencies, item prices, refunds, or order amendments, the entity needs additional state modeling and invariants accordingly.

### 3.3. An Entity Can Interact with Other Data

Do not infer that **"a rule taking two parameters must be a domain service."** An entity can accept a value object, parameter, or domain object as input to its own method, as long as it naturally owns the resulting state transition.

For example, `order.applyDiscount(discountAmount)` can check that the discount is non-negative and does not exceed the order subtotal. That is an `Order` invariant, even if the discount amount was computed earlier by a domain service.

If a rule spans multiple **aggregates** (clusters of objects with separate consistency boundaries), assess whether one entity genuinely owns the overall decision or is being overloaded with system-wide coordination.

## 4. When Does a Rule Belong in a Domain Service?

A **Domain Service** is a domain-model concept representing a business policy or operation that no single entity or value object naturally owns. It carries **domain language**, not technical mechanism names.

A domain service is usually appropriate when:

- The decision depends on data from **multiple entities/value objects** or a domain dataset.
- Assigning the rule to one entity would force it to know too much about another object's domain.
- The rule is a standalone calculation or policy named after a real business concept.
- Multiple use cases may invoke the same policy, though **reuse alone is not a mandatory requirement**.

Examples:

- `DiscountPolicy` computes a discount from an order and customer tier.
- `TransferFeePolicy` computes a fee from source account, destination account, and transaction type.
- `LoanEligibilityPolicy` determines borrowing eligibility from member, book copy, and active loan count.
- `ExchangeRateConversion` applies currency conversion rules given an exchange rate and rounding policy.

### 4.1. Domain Services Should Focus on Business Decisions

An ideal domain service is easy to test via inputs and outputs, knows nothing about HTTP, and invokes no infrastructure SDKs. **"Stateless"** is a common trait, though not the sole definition. A domain service may depend on domain-level abstractions when the problem genuinely warrants it, but never pull ORMs or framework APIs directly into the domain.

For example:

~~~ts
type CustomerTier = "STANDARD" | "GOLD";

class DiscountPolicy {
  calculate(subtotalVnd: number, tier: CustomerTier): number {
    if (tier !== "GOLD" || subtotalVnd < 500_000) return 0;
    return Math.min(Math.floor(subtotalVnd / 10), 100_000);
  }
}
~~~

Assumed rule: GOLD customers get 10% off when subtotal reaches 500,000 VND, capped at 100,000 VND. `DiscountPolicy` does not query the database to fetch customers or products: **the use case supplies the needed facts; the domain service makes the decision**.

In a larger system, the service might accept `Order` and `Customer` rather than primitives if that makes the policy clearer. In all cases, the algorithm must specify currency units and rounding rules. This example uses non-negative integer VND; complex multi-currency systems should use a `Money` value object and proper precision numeric types.

### 4.2. A Domain Service Is Not a "Dumping Ground for Leftover Logic"

A class named `CommonDomainService` with methods `sendEmail`, `saveOrder`, `validateRequest`, and `calculateDiscount` bundles unrelated reasons to change.

A domain service does not mean:

- Any class whose name ends in `Service`.
- A use case placed inside the `domain` folder.
- A wrapper calling a repository and returning raw data unchanged.
- Somewhere to strip all behavior out of entities until only properties remain.

Name services after **the rule they own**, such as `DiscountPolicy`, `LateFeeCalculator`, or `LoanEligibilityPolicy`. If you cannot state a service's responsibility in one clear business sentence, revisit its boundary.

## 5. When Does a Rule Belong in a Use Case?

A **Use Case** (also called an *application service* or *interactor*) represents a specific goal of a system actor: place an order, cancel an order, borrow a book, approve an expense, issue an invoice.

A use case typically:

1. Receives an **input DTO** translated from an inbound channel; obtains a trusted identity or context.
2. Checks access permissions or application-level preconditions.
3. Fetches required entities and data through **output ports**.
4. Invokes entity behaviors and domain services to apply policies.
5. Coordinates persistence, transactions, notifications, or events under a consistent contract.
6. Returns an **output DTO** or meaningful error to outer adapters.

**Use cases also contain policies**—specifically **application rules**: which operations are permitted in which context, what step ordering is mandatory, and when to complete or abort the workflow. Therefore, do not treat a use case as a class forbidden from having `if` statements.

### 5.1. Orchestration Does Not Mean Passive Forwarding

Order placement example:

~~~text
Receive trusted customer ID and requested items
  -> Load customer
  -> Check permission / customer eligibility
  -> Obtain current trusted product prices
  -> Build Order and validate its invariants
  -> Calculate discount using domain policy
  -> Confirm order
  -> Persist using OrderStore port
  -> Return order ID and payable amount
~~~

**Ordering is an application policy**: never use browser-supplied prices to compute totals; never report success before persisting the order as promised. Yet the use case should not embed discount formulas or SQL queries, because those have different reasons to change.

### 5.2. Authorization and Transactions Often Span Two Layers

- **Authentication:** adapters inspect tokens/cookies/certificates and produce verified caller identity. Never trust a self-reported `customerId` in the request body.
- **Authorization:** use cases or domain policies decide whether the caller may act on the target object. Intrinsic entity invariants continue to be enforced by the entity.
- **Transactional consistency:** the use case declares which operations must succeed together; ports and adapters implement transactions, locks, or outboxes.

For instance, "do not sell beyond available stock" is a business requirement; keeping quantities non-negative belongs in the domain, while preventing overselling under concurrent requests typically requires atomic adapter operations. Having an entity check an invariant **does not by itself guarantee** database concurrency safety.

## 6. Decision Tree for Classifying a Rule

You can trace from a requirement to its owner in sequence:

~~~mermaid
flowchart TD
    A["A rule or action to classify"] --> B{"Is it a protocol, persistence, SDK, or wiring mechanism?"}
    B -->|"Yes"| OUT["Adapter / framework / composition root"]
    B -->|"No"| C{"Does it guard an invariant or natural behavior of an entity/value object?"}
    C -->|"Yes"| E["Entity / Value Object"]
    C -->|"No"| D{"Is it a domain decision with no single natural entity owner?"}
    D -->|"Yes"| DS["Domain Service / Domain Policy"]
    D -->|"No"| U{"Does it coordinate goal, permissions, step order, I/O, or transactions of a use case?"}
    U -->|"Yes"| UC["Use Case / Application Service"]
    U -->|"Unclear"| R["Decompose the requirement statement, identify actor and reason to change"]
~~~

This diagram is a **questioning guide**, not an infallible classification algorithm for every domain. A single requirement item may mix both business rules and technical mechanisms. Split it into atomic decisions before assigning owners.

### 6.1. Five Questions to Verify a Placement Decision

1. **Subject of the rule:** are we saying "an order must..." or "to place an order, the application must..."?
2. **Data needed:** only one object's state, facts from multiple domain concepts, or external data fetched via ports?
3. **Reason to change:** does a domain expert change a formula, a product team change step order, or engineering change the database?
4. **Scope of truth:** must the rule hold for every operation on the entity, or only within one specific use case?
5. **Independent testability:** can the decision be unit-tested on the entity/domain service without starting a framework? Can the use case be tested with fake ports?

If two options look equally reasonable, favor keeping **invariants close to the data they protect**, expressing **business decisions in domain language**, and minimizing coupling across boundaries. There is no rigid rule demanding "two entities always force a domain service" or "calling a repository forces a use case" regardless of context.

## 7. Building a Classification Table Before Writing Code

For the ordering use case at the start of the lesson, we can build this table:

| ID | Rule / Decision | Proposed Owner | Rationale | Key Test |
| --- | --- | --- | --- | --- |
| R1 | Line item quantity must be a positive integer. | **Order entity** (or `OrderLine` value object). | Order data invariant; every creation/edit path must uphold it. | Adding quantity 0, negative, or fractional is rejected. |
| R2 | No lines may be added after order confirmation. | **Order entity**. | State transition and mutability rule. | Calling `addLine` after confirmation fails. |
| R3 | Only non-empty orders may be confirmed. | **Order entity**. | Lifecycle invariant. | `confirm()` on an empty order fails. |
| R4 | Suspended customers may not place orders. | **Customer entity** guards status; **use case** invokes check in order flow. | Customer state policy applied within the ordering goal. | `SUSPENDED` customer is rejected without saving order. |
| R5 | GOLD gets 10% off at subtotal ≥ 500,000 VND, max 100,000 VND. | **DiscountPolicy domain service**. | Depends on both order and customer tier; naturally belongs to neither alone. | Below threshold, at threshold, hitting cap. |
| R6 | Discount cannot be negative or exceed subtotal. | **Order entity**. | Order monetary invariant regardless of where discount came from. | `confirm(discount)` with invalid amount fails. |
| R7 | Fetch current prices from trusted catalog. | **PlaceOrder use case** decides source; **ProductCatalog port** states the need. | Application coordination and I/O boundary. | Ignores client-sent prices; handles missing product prices. |
| R8 | Prices and items queried via database/HTTP. | **Catalog adapter**. | Concrete integration mechanism, not pricing policy. | Adapter integration/contract tests. |
| R9 | Load customer, build order, apply policies, save, return result. | **PlaceOrder use case**. | Step ordering of the application goal. | Fake ports verify call order and result. |
| R10 | Persist order durably with locked-in prices and discount. | **Use case** states commitment; **OrderStore port/adapter** implements. | Business commitment vs. storage mechanism. | Integration tests verify transaction and persisted values. |
| R11 | Receive token and verify customer identity. | **Input/auth adapter**. | Protocol and identity mechanism. | Invalid token does not invoke use case. |
| R12 | Map business errors to HTTP statuses and JSON. | **HTTP adapter/presenter**. | Protocol concern; use case must stay HTTP-agnostic. | Maps 400/403/409 per API contract. |

**How to read R4 and R10:** a row may state both the **meaning owner** and **where it is invoked or enforced**. That does not mean duplicating the same condition independently across layers. For instance, `Customer` owns what `SUSPENDED` means; `PlaceOrder` invokes that check because placing an order involves a customer.

This is a business-analysis classification table, not a task-assignment sheet. For large systems, you can add columns for "stakeholder requesting changes," "required inputs," "data via ports," and "concurrency risks."

## 8. End-to-End TypeScript Example

The snippets below depict **one cohesive design** across layers; class names and signatures fit together into a TypeScript project. The example intentionally avoids picking a concrete HTTP framework or ORM to keep focus on the Dependency Rule.

Scoping assumptions: currency uses integer VND; an order's subtotal does not exceed 10 billion VND in this example; product inventory is not checked at placement; GOLD discount applies to item subtotal before tax and shipping; payment processing is out of scope. Real e-commerce systems must add those omitted rules.

### 8.1. Entities Hold Invariants and Subject-Owned Behavior

~~~ts
// domain/order.ts
export type OrderLine = Readonly<{
  productId: string;
  quantity: number;
  unitPriceVnd: number;
}>;

export class InvalidOrder extends Error {}

export class Order {
  private state: "DRAFT" | "CONFIRMED" = "DRAFT";
  private readonly items: OrderLine[] = [];
  private discount = 0;

  constructor(
    public readonly id: string,
    public readonly customerId: string,
  ) {
    if (!id.trim() || !customerId.trim()) {
      throw new InvalidOrder("Missing order or customer identifier");
    }
  }

  addLine(productId: string, quantity: number, unitPriceVnd: number): void {
    if (this.state !== "DRAFT") {
      throw new InvalidOrder("Cannot modify a confirmed order");
    }
    if (!productId.trim() ||
        !Number.isSafeInteger(quantity) || quantity <= 0 ||
        !Number.isSafeInteger(unitPriceVnd) || unitPriceVnd < 0) {
      throw new InvalidOrder("Invalid order line");
    }

    const nextSubtotal = this.subtotalVnd + quantity * unitPriceVnd;
    if (!Number.isSafeInteger(nextSubtotal) ||
        nextSubtotal > 10_000_000_000) {
      throw new InvalidOrder("Order value exceeds supported limit");
    }
    this.items.push({ productId, quantity, unitPriceVnd });
  }

  get subtotalVnd(): number {
    return this.items.reduce(
      (sum, item) => sum + item.quantity * item.unitPriceVnd,
      0,
    );
  }

  get totalVnd(): number {
    return this.subtotalVnd - this.discount;
  }

  get discountVnd(): number {
    return this.discount;
  }

  get status(): "DRAFT" | "CONFIRMED" {
    return this.state;
  }

  get lines(): readonly OrderLine[] {
    return this.items.map((item) => ({ ...item }));
  }

  confirm(discountVnd: number): void {
    if (this.state !== "DRAFT" || this.items.length === 0) {
      throw new InvalidOrder("Only non-empty draft orders can be confirmed");
    }
    if (!Number.isSafeInteger(discountVnd) ||
        discountVnd < 0 ||
        discountVnd > this.subtotalVnd) {
      throw new InvalidOrder("Invalid discount amount");
    }
    this.discount = discountVnd;
    this.state = "CONFIRMED";
  }
}
~~~

Note: `Order` **does not know whether the customer is GOLD or STANDARD**, nor does it know how product prices are looked up in the database. It protects rules that always hold for itself: valid line items, immutable after confirmation, non-negative discount not exceeding subtotal.

To avoid floating-point errors, complex monetary systems should use a `Money` value object, the smallest currency unit, and explicitly bounded integers. The 10-billion cap here keeps `Number` arithmetic within safe bounds.

### 8.2. Customer Entity Owns Its Own State

~~~ts
// domain/customer.ts
export type CustomerTier = "STANDARD" | "GOLD";

export class CustomerSuspended extends Error {}

export class Customer {
  constructor(
    public readonly id: string,
    public readonly tier: CustomerTier,
    private readonly state: "ACTIVE" | "SUSPENDED",
  ) {}

  ensureCanOrder(): void {
    if (this.state !== "ACTIVE") {
      throw new CustomerSuspended("Customer is not permitted to place orders");
    }
  }
}
~~~

The customer owns its status and membership tier. `Customer.ensureCanOrder()` expresses the customer-level policy; the use case chooses when to run the check. If suspension in a specific system only had meaning inside ordering, a domain policy or use case check could be chosen instead, provided controllers never interpret status independently.

### 8.3. Domain Service Decides a Policy Spanning Two Entities

~~~ts
// domain/discount-policy.ts
import { Order } from "./order";
import { Customer } from "./customer";

export class DiscountPolicy {
  calculate(order: Order, customer: Customer): number {
    if (customer.tier !== "GOLD" || order.subtotalVnd < 500_000) {
      return 0;
    }
    return Math.min(Math.floor(order.subtotalVnd / 10), 100_000);
  }
}
~~~

The discount rule requires **order** and **customer tier** facts, yet needs no SQL or HTTP request. It does not fetch data on behalf of the use case, save orders, or return HTTP responses.

This formula could live inside `Order` if the real domain established that promotional pricing always belongs to `Order` with customer tier passed in as input. Using a domain service here illustrates a **pricing policy connecting two concepts that may evolve independently**. The deciding criteria are *who owns the rule's meaning* and *what facts it needs*, not class counts.

### 8.4. Application Defines Ports for What It Needs

~~~ts
// application/ports.ts
import { Customer } from "../domain/customer";
import { Order } from "../domain/order";

export interface CustomerReader {
  findById(id: string): Promise<Customer | null>;
}

export interface ProductCatalog {
  getPrices(
    ids: readonly string[],
  ): Promise<ReadonlyMap<string, number>>;
}

export interface OrderWriter {
  save(order: Order): Promise<void>;
}

export interface OrderIdGenerator {
  next(): string;
}
~~~

The use case **owns its communication needs**, expressed through `CustomerReader`, `ProductCatalog`, `OrderWriter`, and `OrderIdGenerator`. Outer SQL adapters or HTTP client adapters implement them. Ports should express required actions in business language rather than mirroring ORM APIs.

### 8.5. Use Case Orchestrates Without Recomputing Domain Formulas

~~~ts
// application/place-order.ts
import { CustomerSuspended } from "../domain/customer";
import { DiscountPolicy } from "../domain/discount-policy";
import { Order, InvalidOrder } from "../domain/order";
import type {
  CustomerReader, ProductCatalog, OrderWriter, OrderIdGenerator,
} from "./ports";

export type PlaceOrderInput = Readonly<{
  actor: Readonly<{ customerId: string }>;
  lines: readonly { productId: string; quantity: number }[];
}>;

export type PlaceOrderOutput = Readonly<{
  orderId: string;
  totalVnd: number;
  discountVnd: number;
}>;

export class CustomerNotFound extends Error {}
export class ProductNotFound extends Error {}

export class PlaceOrder {
  constructor(
    private readonly customers: CustomerReader,
    private readonly catalog: ProductCatalog,
    private readonly orders: OrderWriter,
    private readonly ids: OrderIdGenerator,
    private readonly discounts: DiscountPolicy,
  ) {}

  async execute(input: PlaceOrderInput): Promise<PlaceOrderOutput> {
    if (!input.actor?.customerId?.trim() ||
        !Array.isArray(input.lines) || input.lines.length === 0) {
      throw new InvalidOrder("Missing customer or line items");
    }

    const customer = await this.customers.findById(input.actor.customerId);
    if (customer === null) throw new CustomerNotFound();
    customer.ensureCanOrder();

    const prices = await this.catalog.getPrices(
      input.lines.map((line) => line.productId),
    );
    const order = new Order(this.ids.next(), customer.id);

    for (const item of input.lines) {
      const unitPriceVnd = prices.get(item.productId);
      if (unitPriceVnd === undefined) throw new ProductNotFound();
      order.addLine(item.productId, item.quantity, unitPriceVnd);
    }

    const discountVnd = this.discounts.calculate(order, customer);
    order.confirm(discountVnd);
    await this.orders.save(order);

    return {
      orderId: order.id,
      totalVnd: order.totalVnd,
      discountVnd: order.discountVnd,
    };
  }
}
~~~

**Logic classification in this example:**

- `PlaceOrder` decides the **sequence**: load customer, fetch prices, build order, and save. That is application policy.
- `Customer.ensureCanOrder()` guards customer state; `Order.addLine()` and `Order.confirm()` guard order state. Those are entity rules.
- `DiscountPolicy.calculate()` decides the discount across order and customer. That is a domain service.
- Ports state which capabilities the use case needs, containing no SQL or HTTP.

Raw input checks such as JSON structure, payload length, field names, and token verification belong in input adapters. `actor.customerId` here must originate from a **trusted authentication context**, never taken directly from a user-submitted `customerId` body field. The use case still checks essential preconditions so it is not wholly reliant on one specific controller.

### 8.6. Adapters and Composition Root Keep Details on the Outside

An HTTP controller can translate an authenticated request into `PlaceOrderInput`:

~~~ts
// infrastructure/http/order-route.ts (illustrative)
router.post("/orders", async (request, response, next) => {
  try {
    const output = await placeOrder.execute({
      actor: { customerId: request.auth.customerId },
      lines: request.body.lines,
    });
    response.status(201).json(output);
  } catch (error) {
    next(error);
  }
});
~~~

This snippet assumes middleware has already authenticated `request.auth` and performed basic request validation. An error handler maps application/domain errors to appropriate HTTP statuses. The controller neither calculates discounts nor decides customer eligibility.

The persistence adapter can wrap order header and line inserts inside a database transaction:

~~~ts
// infrastructure/sql/sql-order-writer.ts (illustrative)
import type { OrderWriter } from "../../application/ports";
import type { Order } from "../../domain/order";

export class SqlOrderWriter implements OrderWriter {
  constructor(private readonly db: Database) {}

  async save(order: Order): Promise<void> {
    await this.db.transaction(async (tx) => {
      await tx.insertOrder({
        id: order.id,
        customerId: order.customerId,
        status: order.status,
        subtotalVnd: order.subtotalVnd,
        discountVnd: order.discountVnd,
        totalVnd: order.totalVnd,
      });
      for (const line of order.lines) {
        await tx.insertOrderLine(order.id, line);
      }
    });
  }
}
~~~

`Database`, `tx.insertOrder`, and `tx.insertOrderLine` are illustrative APIs, not standard methods of any specific ORM. The adapter implements the write **mechanism** and data mapping; the application requires a **commitment** that the order is persisted before returning success. If the transaction fails, the adapter must never silently report success.

The composition root sits in the outer ring:

~~~ts
// infrastructure/bootstrap.ts (illustrative)
const db = connectDatabase(config.databaseUrl);
const placeOrder = new PlaceOrder(
  new SqlCustomerReader(db),
  new SqlProductCatalog(db),
  new SqlOrderWriter(db),
  new UuidOrderIdGenerator(),
  new DiscountPolicy(),
);
registerOrderRoute(placeOrder);
~~~

The composition root is permitted to reference both inner interfaces and outer adapters to wire them together; domain and use cases never import the composition root. That is the dependency direction required by Clean Architecture.

~~~mermaid
flowchart TB
    subgraph INF["Frameworks and Interface Adapters"]
        HTTP["HTTP Controller"]
        SQL["SQL Customer/Catalog/Order Adapters"]
        CR["Composition Root"]
    end
    subgraph APP["Application"]
        UC["PlaceOrder Use Case"]
        PORT["CustomerReader / ProductCatalog / OrderWriter"]
    end
    subgraph DOM["Domain"]
        ORDER["Order Entity"]
        CUSTOMER["Customer Entity"]
        DP["DiscountPolicy Domain Service"]
    end
    HTTP --> UC
    UC --> PORT
    UC --> ORDER
    UC --> CUSTOMER
    UC --> DP
    DP --> ORDER
    DP --> CUSTOMER
    SQL -. "implements" .-> PORT
    CR --> HTTP
    CR --> SQL
    CR --> UC
~~~

The diagram depicts **source-code dependency direction**, not runtime call order. When `PlaceOrder` invokes `OrderWriter.save()`, the concrete SQL instance executes in the outer ring, yet the adapter's types depend on the application's port, never vice versa.

## 9. Testing Each Kind of Rule at the Right Boundary

A major benefit of accurate classification is knowing **which tests must exist and what needs to be faked**.

| Logic Kind | Preferred Test | Needs Real DB/Framework? | Examples |
| --- | --- | --- | --- |
| Entity / value object | Unit tests for invariants and state transitions. | No. | Reject quantity 0; forbid edits after confirmation. |
| Domain service | Unit tests for decision tables and edge cases. | No, if service is pure. | GOLD at 500,000 threshold; above threshold; hitting cap. |
| Use case | Unit tests for orchestration with fake ports and outcome branches. | No. | Suspended customer does not save; fetches catalog prices; builds and saves order. |
| Output adapter | Integration/contract tests against real infrastructure. | Yes, when testing real implementations. | Writes header/lines in one transaction; mapping preserves locked prices. |
| HTTP adapter | Tests for request mapping, auth, and returned status/errors. | Use framework test harness or appropriate integration tests. | Malformed body, missing token, 201 result, mapped error codes. |
| Architecture | Static import/module dependency rules. | No infrastructure needed with static analysis tools. | Domain does not import ORM; application does not import controller. |

### 9.1. Unit Testing Entities and Domain Services

~~~ts
// Illustrative code assuming classes and node:assert/strict are imported.
const order = new Order("order-1", "customer-1");
assert.throws(() => order.addLine("book", 0, 300_000), InvalidOrder);

order.addLine("book", 2, 300_000);
const gold = new Customer("customer-1", "GOLD", "ACTIVE");
const policy = new DiscountPolicy();

assert.equal(order.subtotalVnd, 600_000);
assert.equal(policy.calculate(order, gold), 60_000);

order.confirm(60_000);
assert.equal(order.totalVnd, 540_000);
assert.throws(() => order.addLine("pen", 1, 10_000), InvalidOrder);

const standard = new Customer("customer-2", "STANDARD", "ACTIVE");
assert.equal(policy.calculate(order, standard), 0);
~~~

Include boundary tests at **499,999**, **500,000**, and the subtotal where the discount hits the **100,000** cap. Each test should express a business statement, such as "GOLD below threshold receives no discount" or "discount does not exceed cap."

### 9.2. Unit Testing Use Cases with Fake Ports

~~~ts
const savedOrders: Order[] = [];
const useCase = new PlaceOrder(
  {
    async findById(id) {
      return new Customer(id, "GOLD", "ACTIVE");
    },
  },
  {
    async getPrices() {
      return new Map([["book", 600_000]]);
    },
  },
  {
    async save(order) {
      savedOrders.push(order);
    },
  },
  { next: () => "order-42" },
  new DiscountPolicy(),
);

const result = await useCase.execute({
  actor: { customerId: "customer-1" },
  lines: [{ productId: "book", quantity: 2 }],
});

assert.deepEqual(result, {
  orderId: "order-42",
  totalVnd: 1_100_000,
  discountVnd: 100_000,
});
assert.equal(savedOrders.length, 1);
assert.equal(savedOrders[0].status, "CONFIRMED");
~~~

Fake ports prove only that the use case uses the contracts properly; they **do not prove the SQL adapter runs inside a transaction**. Separate integration tests must verify that a failure writing a single line rolls back the entire order, values persist accurately, and concurrent states behave as required.

### 9.3. Testing for "Logic in the Wrong Layer"

Alongside behavioral tests, you can add architecture tests or lint/module rules:

- `domain/**` does not import `application/**`, `infrastructure/**`, `express`, `prisma`, or specific frameworks.
- `application/**` imports only domain and appropriate abstractions; never imports SQL adapters.
- Adapters implement ports defined by the inner layers.
- The composition root is permitted to know adapters and use cases to wire them.

Code placed inside `domain` that imports an ORM still violates the separation intent. Conversely, a pure calculation domain service can be implemented as a plain function rather than a forced class, provided dependencies point inward and responsibilities stay clear.

## 10. Tricky Classification Cases

### 10.1. Rule: "A customer cannot place more than 5 orders per day"

This is a **business policy**, yet it requires facts about multiple orders or customer history. Several reasonable designs exist:

- If `Customer` or an aggregate **already owns** a daily order counter with strong consistency, the entity itself can enforce the limit.
- If data across multiple orders lies outside a single aggregate, a `DailyOrderLimitPolicy` in the domain can take the count of orders already placed today and determine eligibility.
- `PlaceOrder` fetches the count via a port and calls the policy before saving; the adapter provides whatever atomic mechanism is needed under concurrent requests.

Do not let a domain service import `PrismaClient` directly to count orders simply because it "needs data." The domain service holds the **limit rule**; the application or a properly designed domain abstraction supplies the required facts.

**Concurrency warning:** reading a count and checking it in the application still lets two parallel requests exceed the limit. Ensure atomicity in the write mechanism—such as locking/transactions or a conditional update; policy unit tests never replace concurrency integration tests.

### 10.2. Rule: "Users may only cancel their own orders"

This is typically **object-level authorization**. The use case knows both the actor and target resource, so it can check ownership or invoke a shared domain policy. `Order` retains its state rule: "shipped orders cannot be cancelled."

JWT verification middleware belongs in adapters. Never leave the sole ownership check inside an HTTP controller, because CLI tools or background workers could bypass it.

### 10.3. Rule: "Shipping fee depends on address, weight, and carrier"

Split into two parts:

1. **Fee calculation policy** belongs in a domain service if the formula is internal business policy based on weight, delivery zone, and service tier.
2. **Fetching a quote from an external carrier** is I/O via a port and adapter. The use case calls the port, converts the response into domain data, and applies policy if needed.

If the shipping fee is determined wholly by the carrier's API, the domain may only hold rules for selecting and accepting a quote; do not duplicate formulas your system does not own.

### 10.4. Rule: "Must log when an order is confirmed"

Distinguish:

- **Business audit:** "every confirmation must record proof of who performed it, when, and with what outcome" can be a business and consistency requirement coordinated by the use case.
- **Technical telemetry:** traces, metrics, and operational logs handled by adapters/infrastructure.

The domain may produce an `OrderConfirmed` domain event if helpful, yet publishing messages to a broker or persisting to an outbox requires coordination with the use case and adapters. An in-memory domain event alone does not guarantee safe delivery.

### 10.5. Rule: "Orders must be paid before warehouse dispatch"

States like "order paid" and "order eligible for dispatch" can be domain invariants/policies. However, **calling a payment gateway, awaiting a webhook, updating the order, and sending a dispatch command** is an application workflow, often spanning multiple use cases or a long-running process.

When spanning multiple services and points in time, explicitly define states, idempotency, retries, and compensation mechanisms. Never cram a multi-step network workflow into an entity merely because it carries business meaning.

## 11. Smells Indicating Logic Is in the Wrong Layer

| Smell | Consequence | Remediation |
| --- | --- | --- |
| Controller computes discount formulas or checks core states. | Adding a new channel risks duplicating or missing policies. | Move invariants to entities; multi-object policies to domain services; controller only handles transport. |
| Entities only have getters/setters while all rules sit in use cases. | Invalid states can be created from alternative entry points. | Move state-protecting behaviors into entities/value objects. |
| Domain services know HTTP responses, ORMs, or transaction APIs. | Swapping frameworks/databases forces domain changes. | Move I/O to use cases/ports; adapters implement mechanisms. |
| Use cases contain hundreds of lines of pure business calculations. | Rules are hard to reuse and unit-test; use case has multiple reasons to change. | Extract subject entities or domain policies; keep only orchestration in use case. |
| Repositories silently decide discounts, cancellation rights, or limits unknown to the core. | Database becomes an opaque policy owner. | Move policy meaning to domain/application; keep DB constraints for extra protection. |
| Different screens validate the same invariant differently. | Inconsistent policies across channels. | Establish a single source of truth in domain and call it through use cases. |
| Creating an interface for every pure function "to follow Clean Architecture." | Excessive empty boilerplate, hard-to-follow flow. | Use ports at boundaries where dependencies need inverting; pure domain functions do not need artificial mocking. |
| One `DomainService` holds every method in the system. | High coupling and unclear rule ownership. | Split by cohesive policy in ubiquitous language; apply SRP/ISP. |

## 12. Refactoring Workflow from Tangled Code

Suppose a controller currently contains:

~~~ts
// Legacy code (illustrating the problem)
const customer = await db.customers.findById(req.user.id);
if (customer.status !== "ACTIVE") throw new Error("Forbidden");
const subtotal = req.body.lines.reduce(
  (sum, line) => sum + line.quantity * line.price,
  0,
);
const discount =
  customer.tier === "GOLD" && subtotal >= 500_000
    ? Math.min(Math.floor(subtotal / 10), 100_000)
    : 0;
await db.orders.insert({ subtotal, discount });
res.status(201).json({ total: subtotal - discount });
~~~

This snippet has two glaring flaws: **prices are taken from untrusted input** and **business policies are coupled to the controller and ORM**. To refactor safely:

1. **Document expected behavior:** confirm pricing policy, customer status, discount thresholds, failure cases, and when success may be reported.
2. **Split clauses and build an owner table:** order invariants in `Order`; customer status in `Customer`; discount in `DiscountPolicy`; orchestration in `PlaceOrder`; SQL and HTTP in adapters.
3. **Write tests for pure rules:** boundary cases for quantities, status, and discounts—without starting a server.
4. **Introduce the domain model first:** build entities and domain services; replace arbitrary field edits with meaningful method calls.
5. **Define ports and move orchestration to the use case:** catalog supplies trusted prices; use case never sees the ORM.
6. **Turn database and HTTP into adapters:** verify mappings, transactions, and transport errors with integration tests.
7. **Delete the legacy path once the new flow is verified:** avoid maintaining two competing discount formulas.
8. **Verify dependencies:** no outward imports from domain/application to frameworks; confirm the same use case can be invoked from a second channel.

If the legacy flow involves payments, inventory, or multiple external calls, design the use case's consistency guarantees before splitting functions. Moving a function into another class **does not automatically fix** race conditions, duplicate payments, or cross-system failures.

## 13. Rule Classification Review Checklist

- [ ] Every business statement is broken into verifiable decisions.
- [ ] Entity/value-object invariants sit alongside the state they protect.
- [ ] Entities know nothing about requests, responses, databases, ORMs, or frameworks.
- [ ] Domain services express a clear business policy rather than becoming I/O or "leftover logic" buckets.
- [ ] Use cases clearly express goals, step ordering, preconditions, ports, and outcomes.
- [ ] Use cases invoke entity/domain-service behaviors instead of duplicating formulas or invariants.
- [ ] External values are fetched and normalized via adapters/ports; unverified client input is never trusted.
- [ ] Rules spanning multiple aggregates have appropriate consistency/concurrency designs.
- [ ] Domain and application depend on inner abstractions; adapters depend on those contracts.
- [ ] Entity/domain-service unit tests, fake-port use-case tests, and adapter integration tests all exist.
- [ ] Each policy has one source of truth; supplementary checks at boundaries/database never contradict it.
- [ ] Class boundaries stem from genuine responsibilities, not folder names or line counts.

## 14. Self-Assessment Exercises

**Exercise 1 — Identify Owners.** For an e-wallet, classify these requirements: transfer amount must be positive; cannot transfer beyond available balance; user must be authenticated; transfer fee depends on source account type and destination bank; transaction must be saved before returning success.

**Hint:** Valid amount belongs to `Money`/`TransferAmount`; balance protection belongs to `Wallet` entity/aggregate or domain policy depending on the model; authentication belongs to the input adapter; multi-object fee can be a domain service; step order and persistence commitment belong to the use case/port.

**Exercise 2 — Rule Involving Two Objects.** Should the policy "do not book a meeting room if attendee count exceeds room capacity" live in an entity or a domain service?

**Hint:** If capacity and attendee count are passed to `Room.canHost(attendeeCount)`, it can remain natural behavior on `Room`. If the problem selects across multiple rooms, guest priorities, equipment, and complex constraints, a `RoomAllocationPolicy` domain service may fit better. Parameter count alone does not dictate ownership.

**Exercise 3 — Detecting Misplaced Layers.** A `DiscountService` calls an ORM to load the customer, reads the HTTP request body, calculates the discount, saves the order, and builds a JSON response. Split it properly.

**Hint:** Adapter extracts request and identity; use case fetches customer/catalog via ports and orchestrates; domain service holds the formula; entity protects order invariants; SQL adapter persists via port; presenter builds JSON.

**Exercise 4 — Data Contention.** A use case checks "warehouse has 1 item left," then inserts an order. Two concurrent requests both read stock = 1 and succeed. Is an entity unit test ensuring non-negative stock enough?

**Hint:** No. Checking non-negative stock belongs to the domain, yet guaranteeing *no overselling under contention* requires atomic allocation/transactions or locking. The application must require that guarantee via a port, and adapter integration tests must verify enforcement.

**Exercise 5 — Debating Two Designs.** Team A wants `DiscountPolicy.calculate()` inside `Order`; Team B wants a domain service. Can both be valid?

**Hint:** Yes. Consider which responsibilities domain experts recognize, which data and dependencies are needed, whether `Order` should know about customer/campaign variations, change frequency, and invariant preservation. There is no fixed optimal class count. Prefer the model that reads clearly and minimizes unrelated reasons to change.

## Conclusion

Classifying rules across entities, domain services, and use cases is a **policy ownership decision**, not a mechanical exercise in moving code into three folders. **Entities and value objects protect natural state and invariants**; **domain services express domain policies without a single natural owner**; **use cases organize goals and coordinate collaborators**. Output ports and adapters isolate technical mechanisms, while the composition root wires components together.

Whenever a rule is hard to classify, split it into small decisions, ask who owns the reason to change, identify what facts are genuinely needed, find where it can be tested independently, and re-verify the **Dependency Rule**. Doing so gives the business a clear single source of truth and lets the system swap UI, databases, or frameworks without rewriting core policies.
