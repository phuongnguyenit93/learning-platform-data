# Cohesion, Coupling, and Their Impact on Module Boundaries

## 1. Why Do Cohesion and Coupling Determine Boundary Quality?

Suppose a retail system has a `CheckoutController` class that receives HTTP requests, calculates totals, looks up customer tiers in the database, applies promotions, creates orders, and sends emails. When the discount policy changes, developers must edit code in the HTTP layer; when PostgreSQL is replaced with another data source, the same class changes again; when adding a CLI interface, pricing logic risks being duplicated.

The problem is not the class name or line count. Responsibilities that change for **different reasons** are placed together in one spot, while business policies know too much about external technology. Two concepts help analyze this situation:

- **Cohesion:** how closely the elements inside a module relate to the same purpose, rule, or reason to change.
- **Coupling:** which details, contracts, and behaviors of another module a module needs to know or rely upon in order to operate.

The typical design goal is **high cohesion, controlled coupling**. In Clean Architecture, that goal accompanies the **Dependency Rule**: source-code dependencies must point from outer layers inward toward inner policies. The desired result is that entities and use cases can exist, be tested, and evolve without being tied to a specific UI, database, or framework.

> **Terminology scope:** In this lesson, a *module* is a unit with relatively clear responsibilities and dependency interfaces, which may be realized as a package, library, or group of classes. A module does not necessarily correspond to a microservice, directory, or deployment unit. A *module boundary* is where we decide what belongs inside and what communicates through a public contract.

## 2. Cohesion: What Should Live Together?

A module has high cohesion when its elements work together to fulfill a business capability or maintain related invariants. For example, `Cart` validating positive item quantities, calculating subtotals, and protecting cart rules has higher cohesion than a `CommonService` class that calculates promotions, sends emails, and formats HTTP responses.

### 2.1. Identifying by Responsibility and Reason to Change

Consider three actors driving change:

1. The business team changes the discount rule for GOLD customers.
2. The infrastructure team migrates customer tier data from SQL to an API.
3. The product team exposes a GraphQL API alongside REST.

If one module is edited in all three scenarios, it likely holds multiple independent responsibilities. A more cohesive design keeps the discount rule in a **domain policy**, orchestrates fetching the customer tier and calculating prices in a **use case**, and delegates SQL/API access and REST/GraphQL handling to **adapters**.

Not every method in the same module has to look alike. Cohesion is unity of *purpose and invariants*, not duplication of syntax, data types, or method names.

### 2.2. Common Levels of Cohesion

| Indicator | Example | Impact on boundaries |
| --- | --- | --- |
| **Coincidental or by technical label** | `Utils` containing discounts, date conversion, email sending | No shared reason to change; hard to tell what the module owns. |
| **By workflow** | A use case reading customer tier, applying policy, and returning a quote | Can be appropriate because steps serve one concrete usage outcome. |
| **By data/invariants** | `Cart` managing line items and subtotal rules | Clear business alignment; easy to locate where validity is protected. |
| **By business capability/policy** | `DiscountPolicy` defining discount rates by customer tier | Policy-related changes have one central location. |

These levels are thinking tools, not a rigid rubric. In particular, a use case coordinating multiple actions can still be very cohesive if they jointly serve one actor's goal. Conversely, grouping all database-access classes into one huge module merely because they all use SQL typically creates low business cohesion.

### 2.3. Cohesion Also Has Limits

An oversized module can contain multiple reasons to change. However, splitting every function into its own package or creating an interface for every class also scatters tightly related rules. Sensible boundaries keep invariants that must change together close to each other and separate parts with different change lifecycles.

For example, you should not extract `quantity > 0` into a remote service if it is a fundamental invariant of `Cart`. That split pushes validity maintenance away from the data owner and creates unnecessary dependencies.

## 3. Coupling: What Do Modules Know About Each Other?

Two modules are coupled when one relies on another module's contract, data types, behavior, call order, or state. Coupling is not automatically a bug: `PriceCart` must use `Cart` and `DiscountPolicy` to carry out pricing policy. What matters is **what it depends on, in which direction, and how costly changes to that contract are**.

### 3.1. Forms of Coupling Worth Watching

| Dependency form | Example | How to handle |
| --- | --- | --- |
| **Via explicit data/contracts** | Use case accepts `PriceCartInput` containing only customer ID and line items | Usually acceptable when the contract is small, stable, and business-meaningful. |
| **Via overly broad data structures (stamp coupling)** | Discount policy accepts full `HttpRequest` or ORM model just to read `tier` | Pass only the needed business information; map at the boundary. |
| **Via control flags (control coupling)** | `processOrder(order, useSql, sendEmail, isRest)` | Move technology and channel choices to adapters/composition root; split behaviors if needed. |
| **Via shared state** | Multiple modules read and mutate a global `currentDiscount` variable | Establish clear state ownership; pass data or call via contracts. |
| **Via ordering/timing** | Module A works only if B called `initialize()` first, with no contract expressing it | Make lifecycle and state explicit; configure in composition root or use explicit workflows. |
| **Via internal details** | Domain calls ORM directly, accesses SQL tables, or knows HTTP response structure | Hide infrastructure details behind ports; keep domain models independent. |

These are risk indicators, not an absolute ranking. A small contract that changes every day can still force two teams to coordinate constantly. Conversely, an explicit dependency on a stable domain policy can be the right choice.

### 3.2. Three Easily Overlooked Kinds of Coupling

**Source-code dependencies.** `import`, parameter types, interfaces, inheritance, and direct calls determine which code must compile with which code. This is the focus of the Dependency Rule.

**Runtime dependencies.** A use case may call an SQL adapter through an interface. At runtime, the call flows from the use case to SQL; at the source-code level, the adapter `import`s the interface owned by the application layer. These two directions **do not need to match**.

**Data and operational coupling.** Two services that never import each other's code are still tightly coupled if they write to the same table, rely on an unversioned event format, or require simultaneous deployment. Splitting a monolith into microservices does not automatically eliminate this coupling.

Therefore, counting `import` statements tells only part of the coupling story. You must also observe model leakage, transaction boundaries, contract release practices, and how often files must be edited together.

## 4. When Cohesion and Coupling Shape Module Boundaries

A good boundary has two complementary properties:

1. **Internal cohesion:** rules, invariants, or orchestration steps serving the same goal are placed close together.
2. **Intentional external contract:** the module exposes only what other parties need; implementation details, intermediate state, and technology are hidden behind the contract.

Consider the pricing capability:

| Decision | Appropriate owner | Reason |
| --- | --- | --- |
| Valid line items, how to sum subtotal | Domain entity/value object | Core business invariants and calculation. |
| How much discount a GOLD customer gets | Domain policy `DiscountPolicy` | Changes with business decisions, independent of HTTP/SQL. |
| Fetch customer tier then compute price quote | Use case `PriceCart` | Sequence fulfilling a specific usage need. |
| Read customer tier from SQL, map record | Outbound adapter | Infrastructure detail, replaceable. |
| Parse JSON request, validate shape, return HTTP status | Inbound HTTP adapter | External communication protocol. |
| Choose adapters and wire concrete dependencies | Composition root | Configuration at system boundary, allowed to know concrete implementations. |

### 4.1. Not Just a Binary Choice of "Merge" vs. "Split"

You can keep `Cart`, `DiscountPolicy`, and `PriceCart` in the same deployment unit while still maintaining clear **domain → application → adapters** boundaries. Conversely, you can split them into separate packages while letting `DiscountPolicy` accept `PrismaClient`, leaving the database dependency intact.

Architectural boundaries are **dependency rules and ownership**, not merely folder structures.

### 4.2. The Clean Architecture Dependency Rule

The diagram below shows **source-code dependency direction**:

```mermaid
flowchart LR
    HTTP["HTTP adapter"] --> APP["Application / Use case<br/>PriceCart + CustomerTierReader"]
    SQL["SQL adapter"] --> APP
    APP --> DOMAIN["Domain<br/>Cart + DiscountPolicy"]
    ROOT["Composition root"] --> HTTP
    ROOT --> SQL
    ROOT --> APP
    ROOT --> DOMAIN
```

- **Domain** does not import application, HTTP, SQL, or frameworks.
- **Application** uses domain and defines the *ports* needed by use cases. It does not import concrete adapters.
- **Inbound adapters** convert external data into use case input.
- **Outbound adapters** implement application-layer ports and translate infrastructure data into business concepts.
- **Composition root** references concrete implementations to assemble objects at application startup.

At runtime, `PriceCart` can invoke `SqlCustomerTierReader` through `CustomerTierReader`. That still obeys the Dependency Rule because the use case knows only the internal contract; the adapter depends back on that contract. This is **dependency inversion**: the policy layer defines what capability it needs, and the infrastructure layer provides that capability.

## 5. TypeScript Example: From Low-Cohesion Module to Clear Boundaries

Simple requirement: accept a cart and customer ID; if the customer tier is `GOLD`, apply a 10% discount on the subtotal, whereas `STANDARD` gets no discount. Output includes subtotal, discount, and total payable. We intentionally omit taxes, shipping fees, and payments to focus on boundaries.

### 5.1. Initial Design: Policies Coupled to Framework and Database

```ts
// Intentionally simplified example to highlight architectural issues
class PricingController {
  constructor(private readonly prisma: PrismaClient) {}

  async post(req: Request, res: Response) {
    const customer = await this.prisma.customer.findUnique({
      where: { id: req.body.customerId }
    });

    const subtotalVnd = req.body.items.reduce(
      (sum: number, item: any) => sum + item.unitPriceVnd * item.quantity,
      0
    );
    const discountVnd =
      customer?.tier === "GOLD" ? Math.floor(subtotalVnd / 10) : 0;

    res.json({
      subtotalVnd,
      discountVnd,
      totalVnd: subtotalVnd - discountVnd
    });
  }
}
```

A single method holds at least three responsibilities: handling HTTP, querying SQL via an ORM, and applying pricing policy. The current code depends directly on `Request`, `Response`, `PrismaClient`, and the `customer` record shape. A test for the GOLD rule must carry or mock elements unrelated to that rule. The code also lacks input validation and handling for a nonexistent customer.

### 5.2. Domain: Keeping Invariants and Policies Together

```ts
// domain/pricing.ts
export type CustomerTier = "STANDARD" | "GOLD";

export type CartItem = Readonly<{
  unitPriceVnd: number;
  quantity: number;
}>;

export class Cart {
  constructor(private readonly items: readonly CartItem[]) {
    if (
      items.length === 0 ||
      items.some(
        (item) =>
          !Number.isSafeInteger(item.unitPriceVnd) ||
          item.unitPriceVnd < 0 ||
          !Number.isSafeInteger(item.quantity) ||
          item.quantity <= 0
      )
    ) {
      throw new Error("Invalid cart");
    }
  }

  subtotalVnd(): number {
    const amount = this.items.reduce(
      (sum, item) => sum + item.unitPriceVnd * item.quantity,
      0
    );
    if (!Number.isSafeInteger(amount)) {
      throw new Error("Amount out of range");
    }
    return amount;
  }
}

export class DiscountPolicy {
  discountVnd(subtotalVnd: number, tier: CustomerTier): number {
    return tier === "GOLD" ? Math.floor(subtotalVnd / 10) : 0;
  }
}
```

`Cart` owns line-item validity rules and subtotal calculation. `DiscountPolicy` owns the 10% rule. Neither contains API route names, table names, ORM libraries, or HTTP statuses. They have high cohesion around their respective business rules.

The example uses **integer VND** to avoid binary floating-point rounding errors on fractional money; real applications need to specify currency units, rounding rules, taxes, amount limits, and overflow protection according to business requirements.

### 5.3. Application: Use Case and Outbound Port

```ts
// application/price-cart.ts
import {
  Cart,
  DiscountPolicy,
  type CartItem,
  type CustomerTier
} from "../domain/pricing";

export interface CustomerTierReader {
  getTier(customerId: string): Promise<CustomerTier>;
}

export type PriceCartInput = Readonly<{
  customerId: string;
  items: readonly CartItem[];
}>;

export type PriceCartOutput = Readonly<{
  subtotalVnd: number;
  discountVnd: number;
  totalVnd: number;
}>;

export class PriceCart {
  constructor(
    private readonly tiers: CustomerTierReader,
    private readonly discounts: DiscountPolicy
  ) {}

  async execute(input: PriceCartInput): Promise<PriceCartOutput> {
    const subtotalVnd = new Cart(input.items).subtotalVnd();
    const tier = await this.tiers.getTier(input.customerId);
    const discountVnd = this.discounts.discountVnd(subtotalVnd, tier);

    return {
      subtotalVnd,
      discountVnd,
      totalVnd: subtotalVnd - discountVnd
    };
  }
}
```

The use case is cohesive around one goal: **quoting a cart price for a customer**. It needs to read the customer's tier, without needing to know whether that tier lives in an SQL table, a REST API, or memory. The `CustomerTierReader` port is a contract **owned by application**; its method returns `CustomerTier` in domain language, not an ORM entity.

This port describes the capability the use case actually needs. A `GenericRepository<T>` providing dozens of CRUD methods that the use case never uses makes the contract broader, harder to change, and harder to test.

### 5.4. Infrastructure: Adapter Mapping External Details

```ts
// infrastructure/sql-customer-tier-reader.ts
import { type CustomerTier } from "../domain/pricing";
import { type CustomerTierReader } from "../application/price-cart";

type TierRow = { tier: string } | null;
type CustomerDatabase = {
  findTierByCustomerId(customerId: string): Promise<TierRow>;
};

export class SqlCustomerTierReader implements CustomerTierReader {
  constructor(private readonly db: CustomerDatabase) {}

  async getTier(customerId: string): Promise<CustomerTier> {
    const row = await this.db.findTierByCustomerId(customerId);
    if (row === null) {
      throw new Error("Customer not found");
    }
    if (row.tier !== "STANDARD" && row.tier !== "GOLD") {
      throw new Error("Unknown customer tier");
    }
    return row.tier;
  }
}
```

The adapter translates infrastructure records into a valid domain concept. Error handling can be refined with application/domain error types and mapped to HTTP statuses in the inbound adapter; the example focuses solely on dependency direction. Inner layers do not import `CustomerDatabase`.

At the **composition root**, the program initializes the concrete data source and wires the objects:

```ts
// bootstrap/main.ts (illustrative dependency wiring)
const tierReader = new SqlCustomerTierReader(customerDb);
const priceCart = new PriceCart(tierReader, new DiscountPolicy());
const controller = new PriceCartHttpController(priceCart);
```

Here `PriceCartHttpController` represents an inbound adapter performing validation and HTTP mapping; it does not reside in domain/application. The `customerDb` variable and HTTP controller class are created or defined in the actual application configuration.

The **runtime call direction** may be `HTTP controller → PriceCart → CustomerTierReader → SQL adapter`. The **source-code dependency direction** is `HTTP adapter → application ← SQL adapter` and `application → domain`. This distinction is the core point of the Dependency Rule.

### 5.5. Testing the Use Case Without a Database

```ts
// test/price-cart.test.ts
import { strict as assert } from "node:assert";
import { test } from "node:test";
import {
  PriceCart,
  type CustomerTierReader
} from "../application/price-cart";
import { DiscountPolicy } from "../domain/pricing";

test("GOLD receives 10% off subtotal", async () => {
  const fakeTiers: CustomerTierReader = {
    getTier: async () => "GOLD"
  };

  const useCase = new PriceCart(fakeTiers, new DiscountPolicy());
  const quote = await useCase.execute({
    customerId: "customer-1",
    items: [{ unitPriceVnd: 100_000, quantity: 2 }]
  });

  assert.deepEqual(quote, {
    subtotalVnd: 200_000,
    discountVnd: 20_000,
    totalVnd: 180_000
  });
});
```

The test verifies business results using an in-memory fake port. It does not need an SQL connection, running HTTP server, or mocking an entire framework. Besides use case tests, adapters (row mapping, data errors) and inbound adapters (JSON validation, HTTP status) should be tested separately. These tests verify different contracts and do not replace each other.

## 6. How Far Will a Change Propagate?

Boundaries are only useful if they reduce the code area needing modification when changes occur. With the structure above:

| Scenario | Expected place to change | Does the core need to know external details? |
| --- | --- | --- |
| GOLD gets 15% instead of 10% | `DiscountPolicy` and corresponding rule tests | No. |
| Switch from SQL to API for reading customer tier | New outbound adapter and configuration in composition root | No, if the port still satisfies the semantics. |
| Add GraphQL to view price quotes | GraphQL inbound adapter | No, if the use case retains the same business input/output. |
| Add birthday discount rule | Domain policy, possibly input or port if extra data is needed | Possibly: this is a new business requirement, so updating the contract is reasonable. |
| Change SQL column format for customer tier | SQL adapter, mapping, and integration tests | No, if the meaning of `CustomerTier` does not change. |

Low coupling does not mean "a change never crosses a boundary". When a new requirement genuinely changes use case capabilities or data needed by the domain, we **should update the contract** intentionally. The goal is to prevent purely technical changes from leaking into business rules and prevent business changes from forcing edits to unrelated parts.

## 7. How to Find Boundaries When Designing or Refactoring

### Step 1. List behaviors and invariants, do not start from folder names

Write them as business statements: "Cart has no negative quantities", "GOLD customers get the current discount policy", "Users can obtain a price quote". Identify what data must stay valid at all times and which code is responsible for protecting it.

### Step 2. Group parts that change for the same reason

Review change history and talk with business owners: what tends to change together, who decides changes, what has its own release cycle? Put pricing rules in the pricing business module; do not put them in the HTTP module just because HTTP receives the request first.

### Step 3. Sketch actual dependency edges

Mark `import`s, data types passed across boundaries, shared tables, event contracts, and execution-order assumptions. If you see an edge `domain → ORM` or `use case → web framework`, look for ways to push that detail outward via suitable adapters and ports.

### Step 4. Define contracts from the inside's needs

The use case needs "read customer tier", not "access the customers table". Place the interface in the layer that owns the need and design inputs/outputs using business types. Pass only the needed data across the boundary; avoid passing raw `Request`, `Prisma.User`, or a giant `Context`.

### Step 5. Place wiring in the composition root and lock dependency direction

Assemble concrete adapters in the outer ring. In CI, you can use import rules or dependency graph analyzers to forbid edges like `domain → infrastructure`, `application → presentation`, and cycles between modules. Simply organizing folders in concentric rings without controlling imports is not enough.

### Step 6. Test with hypothetical changes and tests

Ask yourself: "If we switch databases tomorrow, how many places change?", "If we change the discount formula, do we need to run HTTP?", "If we add a new delivery channel, do we have to copy the policy?" Try writing domain/use case tests with fake ports. If you cannot do so without booting the entire system, current boundaries may be too coupled to the outside.

## 8. Anti-Examples and Trade-offs to Recognize

### 8.1. Putting everything of the same technical kind into one module

A `services` package containing pricing, notifications, and report exports is usually cohesive in name only. If features have different owners and reasons to change, consider boundaries by **business capability** (pricing, notification, reporting) combined with Clean Architecture rings inside each capability.

### 8.2. Splitting too finely so communication becomes "chatty"

If every small price calculation has to call a remote service, latency, retries, network errors, and data consistency become operational coupling. Code-level module boundaries may be sufficient; there is no requirement to turn every cohesive module into a microservice.

### 8.3. Interfaces appearing in the wrong place

If application imports an interface defined by `infrastructure/sql`, replacing SQL can force application to change imports. Ports serving a use case's needs should be owned by the inner layer; adapters in the outer ring implement that contract.

### 8.4. "No mutual imports" yet sharing a database

Two modules updating `orders.status` without a clear owner have high data coupling, even with independent code. Changing schema or state transition rules can force simultaneous releases. Determine which module owns the data/invariants and communicate via APIs, events, or appropriate coordination mechanisms. Events are also contracts requiring versioning and consistency management.

### 8.5. Overusing abstractions

An interface does not automatically create loose coupling. A 30-method interface mirroring SQL details still pulls policy into SQL thinking; a meaningless `IUtilsService` does not separate responsibilities. Abstractions are useful when they reflect **stable needs** of the inside and allow the outside to change independently.

### 8.6. Ignoring transactions and consistency

Separating use cases, repositories, and event publishers is a code design step, not something that makes a distributed transaction atomic. When boundaries cross processes or databases, explicitly design transactions, idempotency, retries, outbox, or compensation mechanisms as required. Avoid drawing deployment boundaries based solely on class diagrams.

## 9. Measuring and Checking Boundary Quality

No single metric proves high cohesion or low coupling. You can combine:

| Signal | Proper use | Limitation |
| --- | --- | --- |
| **Files frequently changing together (co-change)** | Inspect commit/PR history to find co-changing responsibilities or ripple-causing boundaries | Can be noisy due to large refactors, formatting, and commit habits. |
| **Import graph and dependency cycles** | Verify the Dependency Rule, detect domain importing adapters or circular dependencies | Does not catch all coupling via databases, runtime, or event contracts. |
| **LCOM (Lack of Cohesion of Methods)** | Suggests classes whose methods rarely share state | Depends on formula variant and OO style; does not fully reflect business cohesion. |
| **Package Ca and Ce** | `Ca` is incoming external dependencies; `Ce` is outgoing dependencies. Helps examine dependency stability | Numbers do not tell whether a dependency points in the right business direction. |
| **Independent testability** | Test entities/use cases without booting UI, SQL server, or framework | Does not replace integration tests and real operational testing. |

One reference metric is **instability**:

\[
I = \frac{C_e}{C_a + C_e}
\]

with `C_a + C_e > 0`. Values near 0 indicate a package has many incoming dependencies relative to outgoing ones; values near 1 indicate many outgoing dependencies relative to incoming ones. This is purely a package graph metric. **Do not try to minimize `I` for every module**: outer adapters may need to depend on many things, while inner policies should typically have few outgoing dependencies. If `C_a + C_e = 0`, the formula is undefined.

A practical boundary review should prioritize these questions: does the module have one easily stated responsibility; who owns the invariants; do technical changes leak into policies; can the use case be tested independently; are contracts expressed in business concepts and kept small; are circular dependencies and shared data controlled?

## 10. Applied Exercise

Consider a course enrollment system with an `EnrollmentService` class doing six things:

1. Check whether the student completed the prerequisite course.
2. Call the ORM to read learning results.
3. Calculate enrollment eligibility based on subscription plan policy.
4. Write the enrollment record.
5. Build email content and send it via SMTP.
6. Return HTTP status and JSON response.

**Task:** Propose module boundaries for the enrollment domain following Clean Architecture. Point out at least two low-cohesion spots and three couplings to address; identify the ports owned by application; describe source-code dependency direction and a test that runs without SQL/SMTP.

**One reference solution:**

- Domain keeps `EnrollmentEligibilityPolicy` for prerequisite and subscription rules; if invariants live on an enrollment entity, that entity guards valid state transitions.
- Application defines `EnrollStudent` to coordinate reading progress, checking eligibility, and saving results; ports can be `LearningProgressReader`, `EnrollmentRepository`, and `EnrollmentNotificationPort`. Keep only ports the use case truly needs.
- ORM data-access adapters implement the reader/repository; an SMTP adapter implements the notification port; an HTTP adapter turns requests into inputs and results/errors into responses.
- Composition root wires adapters; application imports domain, adapters import application ports, domain imports neither ORM, SMTP, nor HTTP.
- Test `EnrollStudent` with fake reader/repository verifying that a student missing prerequisites is rejected and no enrollment is saved. Test SQL and SMTP adapters separately.

An additional decision is whether sending email after enrollment must succeed within the transaction or can be asynchronous. If high reliability is required, an outbox/event design and retry mechanism fit better than assuming SQL write and SMTP send form an atomic transaction.

## 11. Takeaways for Evaluating Design

- **High cohesion:** modules own rules and behaviors serving the same purpose, with a clear reason to change.
- **Controlled coupling:** necessary dependencies cross small, meaningful contracts; fast-changing details sit at the edge.
- **Dependency Rule:** policy source code does not depend on UI, database, or frameworks; adapters point toward ports owned by inner layers.
- **Boundaries verified by change:** swapping databases, input channels, or business policies should affect the parts matching that reason to change.
- **Avoid extreme optimization:** more abstractions, packages, or services do not inherently produce better architecture; what matters is invariant ownership, dependency direction, and coordination cost of changes.

When deciding which module owns a responsibility, ask: **"Who owns this rule, for what reason does it change, and which module will have to know details of which other module?"** Answering those three questions consistently leads to more durable boundaries in Clean Architecture.