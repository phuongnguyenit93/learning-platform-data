# Expressing Multi-Variant Business Strategies with an Appropriate Contract

An e-commerce system may apply **different service fees** for STANDARD, GOLD, and PARTNER customers. Today STANDARD fees are calculated as a percentage with a minimum floor; GOLD enjoys a maximum cap; and PARTNER pays a flat fee. Tomorrow the business might add a new customer tier or change one group's policy. If classification conditions and formulas are scattered across controllers, repositories, or multiple use cases, the same transaction could be charged differently depending on the entry channel.

**Domain services** help express domain business decisions that do not naturally belong to a single entity. When there are multiple **variants of the same decision**, we can define a **strategy contract**: variants take inputs with the same meaning, return outputs under the same contract, and are substituted at a deliberate selection point. This applies the spirit of the **Strategy Pattern** in the domain model, rather than demanding every formula become its own class.

In **Clean Architecture**, the contract and strategy implementations carrying business rules belong to the inner ring. Use cases orchestrate application goals, ports express external read/write needs, adapters handle HTTP, databases, or SDKs, and the composition root wires components together. The **Dependency Rule** keeps the domain independent of frameworks and storage technologies.

This lesson belongs to the **Domain Services** chapter. After completing it, you will be able to:

- Recognize multi-variant business strategies and distinguish them from technical mechanisms.
- Design an interface for variants based on shared **semantics, input preconditions, outputs, errors, and invariants**.
- Separate **variant algorithms** from **variant selection rules** and from use case orchestration.
- Apply polymorphism through a STANDARD/GOLD/PARTNER fee calculation example with TypeScript and Value Objects.
- Test individual strategies, shared contract tests, and variant selection.
- Account for policy versioning, external data, concurrency, consistency, and the cost of abstraction.

## 1. When Does a Rule Become a Multi-Variant Strategy?

Suppose the product team describes:

> When a customer places an order, the system charges a service fee. STANDARD pays 3% of the subtotal with a minimum of 2,000 VND. GOLD pays 2% with a maximum of 30,000 VND. PARTNER pays a fixed fee of 1,500 VND. All fees are in whole VND; percentage portions are rounded down.

This is **one type of decision**—calculating an order's service fee—with **three ways to execute it**. Those ways differ in algorithm, accept the same subtotal value, return a fee amount, and can be swapped if selection rules switch to another group.

If implemented as one large function:

~~~ts
function serviceFee(tier: string, subtotal: number): number {
  if (tier === "STANDARD") {
    return Math.max(Math.floor(subtotal * 0.03), 2_000);
  }
  if (tier === "GOLD") {
    return Math.min(Math.floor(subtotal * 0.02), 30_000);
  }
  if (tier === "PARTNER") {
    return 1_500;
  }
  return 0; // Dangerous: unknown customer tiers get charged 0 unintentionally.
}
~~~

This function highlights two problems: primitives do not clarify units or precision, and unsupported customer types silently receive a zero fee. As policies grow more complex, every variant edit touches a tangled `if/else` block that is hard to test and prone to cross-impact.

Even so, **having three branches does not automatically mandate the Strategy Pattern**. If rules are short, stable, and always change together, a pure function with a clear `switch`, exhaustiveness check, and thorough tests may suffice. Split into strategies when variants have **independent algorithms/scopes of change**, need separate configuration or testing, or when the number of variants makes a central function hard to maintain.

### 1.1. Three Parts Often Mixed Together

| Decision | Core question | Appropriate component |
| --- | --- | --- |
| **Selecting the variant** | Which policy applies to this customer? Who decides? | Domain policy/selector if the selection condition is a business rule. |
| **Executing the strategy** | Given the same inputs, what is this variant's fee formula? | A domain service/strategy implementing a shared contract. |
| **Business orchestration** | When to fetch customer tier, compute subtotal, pick policy, save order? | Use case/application service. |

On the outside sits **fetching data and persisting results**: adapters query the customer tier from storage, map data, and save the finalized fee. Adapters should never invent formulas or silently switch policies.

## 2. Distinguishing Business Strategies from Technical Strategies

Having multiple implementations does not automatically make something a **domain strategy**.

| Variant | Nature of change | Typically appropriate location |
| --- | --- | --- |
| Fee of 3% min 2,000 VND for STANDARD, 2% max 30,000 VND for GOLD. | Business policy varying by customer segment. | Domain service and policy selector. |
| Calculating credit scores using business-approved risk models. | Business decision needing clear output contracts and versioning. | Domain policy or domain service with normalized facts. |
| Allocating inventory by FIFO versus nearest expiration date. | Allocation algorithm with business meaning. | Domain service/aggregate policy depending on invariants. |
| Persisting orders to PostgreSQL versus another database. | Storage mechanism. | Output port in application, persistence adapters outside. |
| Sending emails through two SMTP/API providers. | Integration mechanism. | Notification port and adapter; not a domain fee strategy. |
| Returning responses as REST JSON versus GraphQL. | Interface protocol. | Input/output adapters. |

A **domain service** expresses business logic in domain terms; an **output port** expresses the use case's need for external resources. Both can be interfaces, yet they must not be conflated because their **reasons to change and dependency directions** differ.

### 2.1. Roles of Entity, Value Object, Domain Service, and Use Case

- **Value Object** `MoneyVnd` protects non-negative amounts, VND units, arithmetic, and rounding.
- **Entity** `Order` holds identity, line items, status, and invariants when locking in fees.
- **Domain service/strategy** determines the fee amount under STANDARD/GOLD/PARTNER rules.
- **Policy selector** chooses a strategy based on a trusted customer tier; that is a policy if tier dictates calculation.
- **Use case** fetches data through ports, creates the order, calls the policy, persists, and returns the result.
- **Adapter** maps requests, SQL records, or external service outputs.
- **Composition root** instantiates and supplies concrete strategies as well as adapters.

Do not turn a natural `Order` invariant like “cannot confirm an empty order” into a strategy merely because it is an `if` check. Conversely, do not force `Order` to know all customer plan variants if that pricing policy has a lifecycle independent of orders.

## 3. Start with a Semantic Contract, Not an Interface

An interface with a short signature is not automatically the **right contract**. Two implementations sharing `calculate(number): number` can still contradict each other in meaning if one expects pre-tax prices while the other expects totals including shipping, or one rounds up while the other rounds down.

Before writing the interface, agree on the following:

| Contract element | Specification for the service fee problem |
| --- | --- |
| **Purpose** | Calculate the service fee for an unplaced order according to the selected variant. |
| **Input** | Merchandise `subtotal` in whole VND; excludes service fee, shipping, and tax. |
| **Preconditions** | `subtotal > 0`; tier comes from a trusted business source. |
| **Output** | A non-negative `MoneyVnd` fee; contains no HTTP response, SQL record, or SDK type. |
| **Rounding** | Percentage-based variants all round **down to whole VND**. |
| **Side effects** | Pure calculation; no writes, no network calls, no mutation of input entities. |
| **Expected errors** | Invalid subtotal or unsupported tier must be rejected deliberately. |
| **Result stability** | Given the same inputs and **same rule version**, returns the same fee. |
| **Scope** | Service fee only; does not compute tax, item discounts, or shipping fees. |

**Never invent an unspecified invariant**: for example, the service fee is **not necessarily smaller than the subtotal**. For STANDARD, a 1,000 VND order still incurs the 2,000 VND minimum fee under this illustrative policy. If the business disallows that, add a capping rule and tests; never silently alter the formula inside an adapter.

### 3.1. The Contract Must Fit Every Variant

One strategy can substitute for another at the same call site when:

1. **Input semantics stay constant:** every variant receives *subtotal* in the same unit and at the same commitment point.
2. **Output semantics stay constant:** every variant returns *service fee*, never total payable.
3. **No hidden extra preconditions:** PARTNER cannot suddenly require the controller to pass a custom HTTP header to calculate fees.
4. **Shared guarantees hold:** non-negative money, no side effects, no framework leakage.
5. **Consistent errors:** unsupported customer types are rejected at the selection point, not silently turned into a zero fee.

This is the practical side of the **Liskov Substitution Principle**: TypeScript signature compatibility is not enough—implementations must obey the **behavioral contract**. Numeric fee results can differ per policy; that is the whole reason multiple variants exist.

### 3.2. Size the Interface to the Client

In this example, the use case needs a single action: calculating the fee. The contract:

~~~ts
export interface ServiceFeeStrategy {
  calculate(subtotal: MoneyVnd): MoneyVnd;
}
~~~

is expressive enough. Do not add `exportCsv`, `sendInvoice`, or `loadCustomerFromDb` just because they also relate to orders. The **Interface Segregation Principle** advises that each client depend on a focused contract with no extraneous methods.

If strategies genuinely need domain data such as product category, region, or effective time, introduce an immutable `FeeContext` with explicit field names and semantics. Never pass `HttpRequest`, `PrismaClient`, or a catch-all “context” bag of dependencies just to avoid defining proper data.

## 4. Business Example: Three Fee Calculation Variants

The rules below are **learning assumptions**, not standard rates of any particular company:

| Tier | Fee | Rounding and limits |
| --- | --- | --- |
| `STANDARD` | 3% of subtotal | Round down to VND, minimum 2,000 VND. |
| `GOLD` | 2% of subtotal | Round down to VND, maximum 30,000 VND. |
| `PARTNER` | Fixed 1,500 VND | Independent of order value. |

Verification examples:

| Subtotal | STANDARD | GOLD | PARTNER |
| ---: | ---: | ---: | ---: |
| 1,000 VND | 2,000 VND | 20 VND | 1,500 VND |
| 100,000 VND | 3,000 VND | 2,000 VND | 1,500 VND |
| 2,000,000 VND | 60,000 VND | 30,000 VND | 1,500 VND |

Total payable in this example is **subtotal + service fee**, excluding tax/shipping. Differences across rows reflect **algorithms**, without changing the interface's semantics.

## 5. Implementing the Value Object and Strategy Contract

The example targets TypeScript **ES2020 or newer** for `bigint`. The domain has no dependency on Express, ORMs, or email libraries.

### 5.1. MoneyVnd Protects Monetary Operations

~~~ts
// domain/money-vnd.ts
export class MoneyVnd {
  private constructor(private readonly value: bigint) {
    Object.freeze(this);
  }

  static of(value: bigint): MoneyVnd {
    if (typeof value !== "bigint" || value < 0n) {
      throw new Error("Amount must be a non-negative bigint");
    }
    return new MoneyVnd(value);
  }

  static zero(): MoneyVnd {
    return MoneyVnd.of(0n);
  }

  isZero(): boolean {
    return this.value === 0n;
  }

  add(other: MoneyVnd): MoneyVnd {
    return MoneyVnd.of(this.value + other.value);
  }

  percentFloor(basisPoints: number): MoneyVnd {
    if (!Number.isSafeInteger(basisPoints) ||
        basisPoints < 0 || basisPoints > 10_000) {
      throw new Error("Basis points must be between 0 and 10,000");
    }
    return MoneyVnd.of(this.value * BigInt(basisPoints) / 10_000n);
  }

  min(other: MoneyVnd): MoneyVnd {
    return this.value <= other.value ? this : other;
  }

  max(other: MoneyVnd): MoneyVnd {
    return this.value >= other.value ? this : other;
  }

  lessThan(other: MoneyVnd): boolean {
    return this.value < other.value;
  }

  equals(other: MoneyVnd): boolean {
    return this.value === other.value;
  }

  toVndString(): string {
    return this.value.toString();
  }
}
~~~

A **basis point (bps)** is one ten-thousandth of a whole: 300 bps = 3%, 200 bps = 2%. `percentFloor` uses integer multiplication/division and rounds down, preventing strategies from inventing three inconsistent rounding methods.

`MoneyVnd` is a Value Object: compared by value and returning new objects from operations. `bigint` does not solve every currency problem: database column limits, multiple currencies, taxes, FX conversion, and other rounding rules still need dedicated design.

### 5.2. Strategy Contract and Implementations

~~~ts
// domain/service-fee-strategy.ts
import { MoneyVnd } from "./money-vnd";

/**
 * subtotal: positive whole VND, excluding fees, taxes, and shipping.
 * Result: non-negative service fee; pure calculation, no I/O.
 */
export interface ServiceFeeStrategy {
  calculate(subtotal: MoneyVnd): MoneyVnd;
}

export class StandardFeeStrategy implements ServiceFeeStrategy {
  calculate(subtotal: MoneyVnd): MoneyVnd {
    const percentage = subtotal.percentFloor(300); // 3%
    return percentage.max(MoneyVnd.of(2_000n));
  }
}

export class GoldFeeStrategy implements ServiceFeeStrategy {
  calculate(subtotal: MoneyVnd): MoneyVnd {
    const percentage = subtotal.percentFloor(200); // 2%
    return percentage.min(MoneyVnd.of(30_000n));
  }
}

export class PartnerFeeStrategy implements ServiceFeeStrategy {
  calculate(_subtotal: MoneyVnd): MoneyVnd {
    return MoneyVnd.of(1_500n);
  }
}
~~~

Three classes implement the same contract with different algorithms. Each class:

- Accepts only a **Value Object** with explicit units.
- Needs no tier branching because it **has already been selected** by another component.
- Reads no HTTP requests, calls no database, and produces no side effects.
- Can be unit-tested individually and also run through a **shared contract test suite**.

The code still needs one guard for `subtotal > 0`. This can live in a `FeeBasis` Value Object or in the policy selector/calculator through which all calls pass. Here we pick the second option to keep the example concise and ensure the check appears only once.

### 5.3. Separating Strategy Selection from Formulas

The rule “which tier uses which policy” is **also business logic**. Never let an HTTP controller pick `new GoldFeeStrategy()` from a user-supplied field.

~~~ts
// domain/service-fee-policies.ts
import { MoneyVnd } from "./money-vnd";
import type { ServiceFeeStrategy } from "./service-fee-strategy";

export type CustomerTier = "STANDARD" | "GOLD" | "PARTNER";

export type FeeDecision = Readonly<{
  tier: CustomerTier;
  fee: MoneyVnd;
  ruleVersion: string;
}>;

export class UnsupportedCustomerTier extends Error {}
export class InvalidFeeBasis extends Error {}

export class ServiceFeePolicies {
  // Bump version whenever formulas or selection rules change.
  private readonly ruleVersion = "service-fee-v1";

  constructor(
    private readonly strategies:
      Readonly<Record<CustomerTier, ServiceFeeStrategy>>,
  ) {}

  calculate(tier: CustomerTier, subtotal: MoneyVnd): FeeDecision {
    if (subtotal.isZero()) {
      throw new InvalidFeeBasis("Subtotal must be greater than 0");
    }

    const strategy = this.strategies[tier];
    if (!strategy) {
      // Guard against untrusted data bypassing static type checks.
      throw new UnsupportedCustomerTier("Unsupported tier");
    }

    return {
      tier,
      fee: strategy.calculate(subtotal),
      ruleVersion: this.ruleVersion,
    };
  }
}
~~~

**Centralized selection point:** `ServiceFeePolicies` receives the tier and invokes the matching strategy. The use case only knows “for this customer, calculate the service fee under the active policy”; it does not repeat `switch(tier)` across features.

TypeScript's `Record<CustomerTier, ServiceFeeStrategy>` ensures the composition root declares every known tier at compile time. The runtime check `if (!strategy)` is still required when data from JSON or SQL can be malformed, incomplete, or stale.

`ruleVersion` is a **rule version identifier** for explanation and reconciliation; in a real system, a consistent versioning/release process is required. Do not rely solely on a package version or current date as business evidence if algorithm updates can roll out asynchronously.

### 5.4. Strategy Relationship Diagram

~~~mermaid
classDiagram
    class ServiceFeeStrategy {
      <<interface>>
      +calculate(MoneyVnd) MoneyVnd
    }
    class StandardFeeStrategy
    class GoldFeeStrategy
    class PartnerFeeStrategy
    class ServiceFeePolicies {
      +calculate(CustomerTier, MoneyVnd) FeeDecision
    }
    class MoneyVnd

    ServiceFeeStrategy <|.. StandardFeeStrategy
    ServiceFeeStrategy <|.. GoldFeeStrategy
    ServiceFeeStrategy <|.. PartnerFeeStrategy
    ServiceFeePolicies --> ServiceFeeStrategy : selects by tier
    ServiceFeeStrategy --> MoneyVnd : uses domain value
~~~

Strategy is the **way algorithms are organized**; `ServiceFeePolicies` is the **selection rule**. When adding a new tier, the business team must decide how it is selected and verify all variants still honor the shared contract.

## 6. Entities Protect State; Use Cases Apply Policies

Domain services do not replace the entire domain model. `Order` still has identity, line items, status, and invariants such as “only place draft orders with items” or “do not overwrite finalized fees twice.” The entity does not need to know how STANDARD/GOLD/PARTNER compute fees.

### 6.1. Entity Contains No Tier-Specific Algorithms

~~~ts
// domain/order.ts
import { MoneyVnd } from "./money-vnd";

export class InvalidOrder extends Error {}

export class Order {
  private statusValue: "DRAFT" | "PLACED" = "DRAFT";
  private readonly lines: Array<{
    sku: string;
    quantity: number;
    unitPrice: MoneyVnd;
  }> = [];
  private feeValue: MoneyVnd | null = null;
  private feeRuleVersion: string | null = null;

  constructor(
    public readonly id: string,
    public readonly customerId: string,
  ) {
    if (!id?.trim() || !customerId?.trim()) {
      throw new InvalidOrder("Missing order ID or customer ID");
    }
  }

  addLine(sku: string, quantity: number, price: MoneyVnd): void {
    if (this.statusValue !== "DRAFT" ||
        !sku?.trim() ||
        !Number.isSafeInteger(quantity) || quantity <= 0) {
      throw new InvalidOrder("Invalid line item");
    }
    this.lines.push({ sku, quantity, unitPrice: price });
  }

  subtotal(): MoneyVnd {
    return this.lines.reduce(
      (sum, line) =>
        sum.add(MoneyVnd.of(BigInt(line.quantity) *
                            BigInt(line.unitPrice.toVndString()))),
      MoneyVnd.zero(),
    );
  }

  place(fee: MoneyVnd, ruleVersion: string): void {
    if (this.statusValue !== "DRAFT" ||
        this.lines.length === 0 ||
        this.subtotal().isZero() ||
        !ruleVersion.trim()) {
      throw new InvalidOrder("Cannot place an invalid order");
    }
    this.feeValue = fee;
    this.feeRuleVersion = ruleVersion;
    this.statusValue = "PLACED";
  }

  get status(): "DRAFT" | "PLACED" {
    return this.statusValue;
  }

  get fee(): MoneyVnd {
    if (this.feeValue === null) {
      throw new InvalidOrder("Order does not have a finalized fee yet");
    }
    return this.feeValue;
  }

  get ruleVersion(): string {
    if (this.feeRuleVersion === null) {
      throw new InvalidOrder("Order does not have a fee version yet");
    }
    return this.feeRuleVersion;
  }

  total(): MoneyVnd {
    return this.subtotal().add(this.fee);
  }
}
~~~

In this lesson, line-item multiplication is written directly with `bigint` to avoid rounding errors. In a real project, add `MoneyVnd.multiply(Quantity)` and a `Quantity` Value Object to keep both multiplication and quantity validity inside the domain.

`Order.place` receives the fee amount and rule version, **without knowing customer tier**. The use case must ensure the passed-in fee was computed using the proper strategy; the entity protects its lifecycle and the minimum fields needed for persistence and reconciliation.

### 6.2. Use Case Orchestrates Data and Ports

~~~ts
// application/ports.ts
import { MoneyVnd } from "../domain/money-vnd";
import { Order } from "../domain/order";
import type { CustomerTier } from "../domain/service-fee-policies";

export type CustomerProfile = Readonly<{
  id: string;
  tier: CustomerTier;
  canOrder: boolean;
}>;

export interface CustomerReader {
  findById(customerId: string): Promise<CustomerProfile | null>;
}

export interface CatalogReader {
  getPrices(
    skus: readonly string[],
  ): Promise<ReadonlyMap<string, MoneyVnd>>;
}

export interface OrderWriter {
  save(order: Order): Promise<void>;
}

export interface OrderIdGenerator {
  next(): string;
}
~~~

These ports describe **application needs**. Outer SQL/HTTP adapters implement them and handle data mapping and transactions. No `PrismaClient`, `Express.Request`, or JSON response exists in the domain strategies.

~~~ts
// application/place-order.ts
import { Order, InvalidOrder } from "../domain/order";
import { ServiceFeePolicies } from "../domain/service-fee-policies";
import type {
  CustomerReader, CatalogReader, OrderWriter, OrderIdGenerator,
} from "./ports";

export type PlaceOrderInput = Readonly<{
  authenticatedCustomerId: string;
  items: readonly { sku: string; quantity: number }[];
}>;

export type PlaceOrderOutput = Readonly<{
  orderId: string;
  subtotalVnd: string;
  serviceFeeVnd: string;
  totalVnd: string;
  feeRuleVersion: string;
}>;

export class PlaceOrder {
  constructor(
    private readonly customers: CustomerReader,
    private readonly catalog: CatalogReader,
    private readonly orders: OrderWriter,
    private readonly ids: OrderIdGenerator,
    private readonly feePolicies: ServiceFeePolicies,
  ) {}

  async execute(input: PlaceOrderInput): Promise<PlaceOrderOutput> {
    if (!input.authenticatedCustomerId?.trim() ||
        !Array.isArray(input.items) || input.items.length === 0) {
      throw new InvalidOrder("Missing customer or line items");
    }

    const customer = await this.customers.findById(
      input.authenticatedCustomerId,
    );
    if (customer === null || !customer.canOrder) {
      throw new InvalidOrder("Customer is not eligible to place orders");
    }

    const prices = await this.catalog.getPrices(
      input.items.map((item) => item.sku),
    );
    const order = new Order(this.ids.next(), customer.id);
    for (const item of input.items) {
      const price = prices.get(item.sku);
      if (price === undefined) {
        throw new InvalidOrder("Product price not found");
      }
      order.addLine(item.sku, item.quantity, price);
    }

    const subtotal = order.subtotal();
    const decision = this.feePolicies.calculate(customer.tier, subtotal);
    order.place(decision.fee, decision.ruleVersion);
    await this.orders.save(order);

    return {
      orderId: order.id,
      subtotalVnd: subtotal.toVndString(),
      serviceFeeVnd: decision.fee.toVndString(),
      totalVnd: order.total().toVndString(),
      feeRuleVersion: decision.ruleVersion,
    };
  }
}
~~~

The use case decides only the **sequence: load data → create order → select/compute fee → place order → save → return result**. It does not write the three fee formulas itself. Input `authenticatedCustomerId` must originate from a trusted authentication mechanism in the adapter, **never taken directly from a browser-supplied `customerId` field**.

This example does not yet handle inventory, taxes, payment, price locks, or fee recalculation if confirmation time differs from placement time. Those requirements must be specified separately before production use.

### 6.3. Composition Root Wires Strategies

~~~ts
// infrastructure/bootstrap.ts (illustrative code)
const feePolicies = new ServiceFeePolicies({
  STANDARD: new StandardFeeStrategy(),
  GOLD: new GoldFeeStrategy(),
  PARTNER: new PartnerFeeStrategy(),
});

const placeOrder = new PlaceOrder(
  new SqlCustomerReader(database),
  new SqlCatalogReader(database),
  new SqlOrderWriter(database),
  new UuidOrderIdGenerator(),
  feePolicies,
);

registerOrderRoutes(placeOrder);
~~~

The composition root can know domain and infrastructure classes because it sits in the outer ring responsible for assembly. **Binding tiers to strategies must obey business rules**; merely listing instantiations in bootstrap does not make the mapping a meaningless technical detail. In systems with dynamic policy configuration, control who can edit configuration and when changes take effect.

~~~mermaid
flowchart TB
  subgraph INF["Outer ring: controller, database, bootstrap"]
    HTTP["HTTP Adapter"]
    SQL["SQL Customer/Catalog/Order Adapters"]
    ROOT["Composition Root"]
  end
  subgraph APP["Application"]
    UC["PlaceOrder Use Case"]
    PORT["CustomerReader / CatalogReader / OrderWriter"]
  end
  subgraph DOMAIN["Domain"]
    ORDER["Order Entity"]
    SELECT["ServiceFeePolicies"]
    STRATEGY["ServiceFeeStrategy"]
    VARIANTS["Standard / Gold / Partner Strategies"]
    MONEY["MoneyVnd"]
  end
  HTTP --> UC
  UC --> PORT
  UC --> ORDER
  UC --> SELECT
  SELECT --> STRATEGY
  VARIANTS -. "implement" .-> STRATEGY
  VARIANTS --> MONEY
  SQL -. "implement" .-> PORT
  ROOT --> UC
  ROOT --> SQL
  ROOT --> VARIANTS
~~~

Arrows depict **source code dependencies**. At runtime, calls to `OrderWriter.save` go to the SQL adapter; yet application depends only on **its own ports**, importing no SQL adapter. Domain fee strategies do not depend on HTTP or databases.

## 7. Selecting Variants: Contracts, Timing, and Data Sources

A right algorithm can still be misused if the system selects the wrong variant. Explicitly document the **selection rules**:

| Question | Required decision |
| --- | --- |
| **Where does tier selection data come from?** | From a verified customer profile via port, never from a client-submitted field. |
| **When is selection performed?** | In this example: right when the use case places the order; never recompute old fees on every view. |
| **Who owns the tier → strategy mapping?** | Domain/business policy; composition root supplies approved implementations. |
| **How are unknown tiers handled?** | Reject explicitly; never default to 0 or silently fall back to STANDARD. |
| **What if tier changes concurrently with ordering?** | Define a snapshot-at-placement policy and matching consistency guarantees. |
| **When formulas are updated?** | Record version or effective timestamp; placed orders retain old fees and versions for reconciliation. |

### 7.1. Avoid Scattered Selection Logic

Poor design:

~~~ts
// web controller:
const strategy = user.tier === "GOLD" ? new GoldFeeStrategy() : new StandardFeeStrategy();

// another batch job:
const strategy = user.tier === "PARTNER" ? new PartnerFeeStrategy() : new GoldFeeStrategy();
~~~

Two entry points selected differently for the same customer type. You need a single **source of truth** for selection. Trusted data flows through a port, the selector can be unit-tested independently, and use cases never invent ad-hoc “fallbacks.”

### 7.2. Changing Policy Versions Does Not Mean Rewriting Finalized Fees

If order `ORD-100` was charged 2,000 VND under `service-fee-v1`, and later the STANDARD formula changes, redisplaying the order must not recompute its fee with `v2`. Persist the **finalized value** and **rule version or source**; retroactive adjustments must be explicitly named, authorized, and audited operations.

When multiple application instances run concurrently with different versions, the system also needs **effective timestamps**, routing strategies, or versioned configuration data. Simply saving a string `"v1"` without deployment/verification discipline is not enough to guarantee consistent calculations everywhere.

### 7.3. What If Variants Need External Data?

For example, fees depend on exchange rates, time windows, or delivery zones. A domain policy can receive `ExchangeRate`, `TimeWindow`, or `DeliveryZone` as **normalized inputs**, rather than calling `fetch()` or reading the system clock directly.

The use case or an appropriate collaborator calls output ports such as `ExchangeRateProvider` or `Clock` to load data. Adapters implement HTTP, database, or system time access. Once data is ready, domain strategies compute purely and can be tested deterministically.

A domain service may need an abstraction in certain DDD models, yet **that never justifies importing SDKs into the domain**. Separating data retrieval from calculation usually clarifies commit timing and integration error handling.

## 8. Preserving Contracts as Variant Count Grows

A good interface is not the shortest possible one at any cost, but a contract that does not hide differences that force clients to write per-variant special cases.

### 8.1. Adding a New Variant

Suppose we add an `ENTERPRISE` tier with a new fee policy:

1. Verify whether the **shared contract still holds**: input is subtotal, output is service fee?
2. If it still holds, create `EnterpriseFeeStrategy`, add the tier, and update the exhaustively checked mapping.
3. Run the **shared contract tests** plus tests specific to the new formula.
4. Check customer data sources, tier migrations, and effective timestamps.
5. Update rule versions or reconciliation documentation per process.
6. Check whether other use cases need the same calculation; avoid bypass paths.

If the new tier requires **credit risk checks, multiple surcharges, an async external call, and an approval decision**, `calculate(subtotal)` is probably no longer the right abstraction for all variants. Never force a strategy to return `null` or hide I/O inside one implementation just to preserve an interface in name only.

### 8.2. Design Options by Complexity

| Situation | Suitable design option | What to avoid |
| --- | --- | --- |
| 2–3 tiny variants that always change together. | One pure function with an exhaustive `switch` and test table. | Creating many classes/DI bindings with no payoff. |
| Multiple variants with independent formulas and separate change drivers. | `ServiceFeeStrategy` with dedicated implementations. | Duplicating a large `if/else` across multiple use cases. |
| Variants share one formula and differ only in rates and caps. | One strategy accepting an **approved** configuration Value Object, or a policy with a rule table. | Copy-pasting classes to change constants without version control. |
| Need to coordinate multiple promotion policies. | A coordinating policy with explicit priority/stacking rules. | Letting each strategy call other strategies uncontrollably. |
| Policies change frequently via admin configuration. | Rule/config model with schema, versioning, validation, and test scenarios. | Evaluating arbitrary expressions via `eval` or skipping invariant checks. |
| The varying part is only the database/email provider. | Output ports with infrastructure adapters. | Pushing I/O mechanisms into domain strategies. |

**Parameterized strategies** and **multiple classes** are not mutually exclusive extremes. When differences are purely data, configuration can be simpler; when differences involve algorithms and invariants, distinct implementations make contracts clearer.

### 8.3. Combining Multiple Strategies and Application Order

A system might allow *member discounts*, *promo codes*, *fee waivers*, and *rebates* simultaneously. Never assume every policy can be added arbitrarily:

- Taking 10% off then subtracting 20,000 VND can differ from subtracting 20,000 VND then taking 10% off.
- One promo code may apply only when **no** other promotion is present.
- Total discounts may have an overall cap or cannot exceed order value.
- Some programs have priority order or apply only the single best benefit.

That is a separate **combination policy** with its own inputs, outputs, and tests. Using the Strategy Pattern for individual formulas does not by itself resolve combination order or invariant protection. Entities or domain policies must preserve meaningful overall guarantees.

## 9. Contract Testing and Variant Testing

Strategy design pays off only when every implementation can be verified for **both its own rule and the shared promise**.

### 9.1. Rule Test Matrix

| Case | STANDARD | GOLD | PARTNER |
| --- | --- | --- | --- |
| Subtotal 1,000 VND | 2,000 | 20 | 1,500 |
| Subtotal 100,000 VND | 3,000 | 2,000 | 1,500 |
| Subtotal 2,000,000 VND | 60,000 | 30,000 | 1,500 |
| Subtotal 101 VND | 2,000 | 2 (floor of 2.02) | 1,500 |
| Subtotal equals 0 | **Rejected at selector** | **Rejected** | **Rejected** |
| Unsupported tier | **Named error** | — | — |

Separate **selection policy tests** (selector and shared preconditions) from **formula tests** (each strategy). Do not test only round numbers; include rounding boundaries, floors, caps, and edge cases.

### 9.2. Unit Testing Variants and Policy Selection

~~~ts
// domain/service-fee-policies.test.ts (illustrative)
import { strict as assert } from "node:assert";
import { MoneyVnd } from "./money-vnd";
import {
  StandardFeeStrategy, GoldFeeStrategy, PartnerFeeStrategy,
} from "./service-fee-strategy";
import {
  ServiceFeePolicies, InvalidFeeBasis, UnsupportedCustomerTier,
} from "./service-fee-policies";

const policies = new ServiceFeePolicies({
  STANDARD: new StandardFeeStrategy(),
  GOLD: new GoldFeeStrategy(),
  PARTNER: new PartnerFeeStrategy(),
});

const feeOf = (
  tier: "STANDARD" | "GOLD" | "PARTNER",
  subtotal: bigint,
) => policies.calculate(tier, MoneyVnd.of(subtotal)).fee.toVndString();

assert.equal(feeOf("STANDARD", 1_000n), "2000");
assert.equal(feeOf("STANDARD", 100_000n), "3000");
assert.equal(feeOf("GOLD", 101n), "2");
assert.equal(feeOf("GOLD", 2_000_000n), "30000");
assert.equal(feeOf("PARTNER", 2_000_000n), "1500");

assert.throws(
  () => policies.calculate("GOLD", MoneyVnd.zero()),
  InvalidFeeBasis,
);
assert.throws(
  () => policies.calculate(
    "UNKNOWN" as "STANDARD",
    MoneyVnd.of(10_000n),
  ),
  UnsupportedCustomerTier,
);
~~~

Testing an unknown customer tier is vital because data coming from a database or external system might not match the union type declared in TypeScript. **Type checkers do not replace validation at trust boundaries**.

### 9.3. Shared Contract Test for Every Implementation

~~~ts
import type { ServiceFeeStrategy } from "./service-fee-strategy";

const allStrategies: readonly ServiceFeeStrategy[] = [
  new StandardFeeStrategy(),
  new GoldFeeStrategy(),
  new PartnerFeeStrategy(),
];

for (const strategy of allStrategies) {
  const subtotal = MoneyVnd.of(101n);
  const first = strategy.calculate(subtotal);
  const second = strategy.calculate(subtotal);

  assert.equal(first.equals(second), true); // Determinism
  assert.equal(first.lessThan(MoneyVnd.zero()), false); // Non-negative
  assert.equal(subtotal.toVndString(), "101"); // Input unchanged
}
~~~

This contract test **does not** assert that fee is always less than subtotal, because STANDARD and PARTNER policies can have minimum or fixed fees exceeding a tiny order. Shared contracts include only guarantees that **genuinely hold for all variants**.

Because `MoneyVnd` prevents constructing negative values, the non-negative check here illustrates a shared property. In a real application, contract tests can verify serialized outputs or more meaningful domain properties.

### 9.4. Use Case Tests and Integration Tests

| Layer | What needs proof | Means |
| --- | --- | --- |
| Domain/strategy | Formulas, caps, rounding, no side effects. | Direct unit tests. |
| Domain/selector | Right tier picks right strategy; unknown tier rejected; shared inputs validated. | Unit tests with fake or real strategy implementations. |
| Use case | Reads tier from trusted profile, prices from catalog, locks fee, persists before returning success. | Fake `CustomerReader`, `CatalogReader`, `OrderWriter`. |
| Persistence adapter | Persists exact fee, rule version, and subtotal; no loss of `bigint` digits. | Database integration tests. |
| HTTP adapter | Never accepts tier/prices from untrusted fields; errors mapped accurately. | API/adapter tests. |
| Architecture | Domain imports no Express/ORM; application imports no concrete adapters. | Static architecture tests/linting. |

Illustrative use case test on save:

~~~ts
// Illustrative code assuming classes and imports above exist.
const saved: Order[] = [];
const useCase = new PlaceOrder(
  {
    async findById(id) {
      return { id, tier: "GOLD", canOrder: true };
    },
  },
  {
    async getPrices() {
      return new Map([["book", MoneyVnd.of(1_000_000n)]]);
    },
  },
  {
    async save(order) {
      saved.push(order);
    },
  },
  { next: () => "order-42" },
  policies,
);

const result = await useCase.execute({
  authenticatedCustomerId: "customer-1",
  items: [{ sku: "book", quantity: 2 }],
});

assert.deepEqual(result, {
  orderId: "order-42",
  subtotalVnd: "2000000",
  serviceFeeVnd: "30000",
  totalVnd: "2030000",
  feeRuleVersion: "service-fee-v1",
});
assert.equal(saved.length, 1);
assert.equal(saved[0].status, "PLACED");
~~~

A fake `OrderWriter` only verifies that the use case **calls and respects the contract**. It does not prove that the real adapter handles transactions, persists versions accurately, or handles concurrent requests safely; separate integration tests are required.

## 10. Common Design Mistakes

### 10.1. Shared Interface with Different Semantics

One strategy returning the fee amount while another returns the total payable breaks the contract even if both share `calculate(MoneyVnd): MoneyVnd`. Rename or split the contract, standardize input/output meanings, and test **behavior**, not just signatures.

### 10.2. Using Strategy Classes for Every Simple Branch

Creating 30 classes differing only by one constant that all change together in each config update makes the system harder to read. Consider a rule table or a strategy taking validated configuration data. **Design should serve real variation**.

### 10.3. Letting Controllers Select Strategies from Client-Supplied Data

If a caller submits `tier: "PARTNER"` to pay a lower fee, that is a business vulnerability. Customer tier must come from a trusted source; the use case/selector decides the policy.

### 10.4. Strategies Accessing ORMs or Sending HTTP Requests

A `GoldFeeStrategy` querying a database for customers or calling an SDK for exchange rates couples the algorithm to technology and makes unit testing harder. Move I/O behind ports and pass normalized facts into the domain. Never turn a domain strategy into an adapter in disguise.

### 10.5. Unapproved Fallbacks

Defaulting to STANDARD or zero fee when a tier is unrecognized can cause revenue loss and mask data corruption. Use a fallback only when the business **explicitly defined it as a rule**, with clear tests and boundaries.

### 10.6. One Policy Version for Everything Without Saving Finalized Results

If a new version is used to recalculate historical orders, reports or refunds will be wrong. Store the applied fee and necessary policy version/source; retroactive changes require audited use cases.

### 10.7. Variants Requiring Secret Extra Parameters

For example, `PartnerFeeStrategy` needs `partnerContractId`, yet the interface only passes subtotal and the implementation silently reads an environment variable. That indicates a **broken contract**. If contract ID is mandatory business data, include it in an explicit context or create a separate boundary if it is no longer the same kind of decision.

### 10.8. Confusing Strategy Definition with Selection Definition

GOLD's 2%-with-cap algorithm is one rule; who qualifies as GOLD, when a tier is active, and tier precedence when a customer has multiple perks are different rules. Both halves need appropriate owners and tests.

### 10.9. Testing Only Strategies, Ignoring Persistence and Concurrency

Two requests may read an older customer tier and apply a policy inconsistent with the required commitment moment. When a fee must align with a specific price/tier state, application must capture a snapshot or require consistency, and adapters must implement proper transactions/concurrency. Strategy unit tests alone do not prove that.

## 11. Refactoring from a Large `if/else` to a Strategy Contract

For a use case that already has many fee branches, proceed step by step:

1. **Extract rules into a decision table:** tiers, formulas, thresholds, caps, rounding, and applicability conditions.
2. **Assign owners:** what is an entity invariant, what is a variant policy, and what is orchestration or I/O.
3. **Write characterization tests for existing behavior:** covering boundaries and values confirmed by the business.
4. **Normalize domain data:** use `MoneyVnd` for amounts and a finite tier type; stop passing ambiguous `number` values inside.
5. **Define the shared contract:** preconditions, output, errors, purity guarantees, and versioning needs.
6. **Split algorithms into strategies:** preserve formula semantics and test each variant.
7. **Centralize selection in a selector:** prevent controllers/other use cases from inventing separate branches.
8. **Wire at the composition root:** provide all implementations and adapters.
9. **Run unit, contract, and integration tests:** verify finalized amounts, serialization, version info, and error cases.
10. **Delete the old calculation path after verification:** avoid two formulas running in parallel.

If refactoring coincides with a policy change (such as raising STANDARD fees), separate the business-change commit or documentation from code reorganization. **Refactoring** preserves agreed behavior, whereas rule changes need separate approval and testing.

## 12. Practice Exercises

### Exercise A — Picking the Right Contract for Shipping Fees

A system has standard, express, and international shipping. Fees depend on weight, delivery zone, and time window; international shipping also depends on customs info.

**Task:** determine whether `calculate(subtotal: MoneyVnd)` still fits and redesign the input.

**Hint:** No. You may need a `ShippingQuoteContext` containing `Weight`, `DeliveryZone`, `ServiceLevel`, and required business data. If international shipping needs completely different inputs/postconditions, a separate contract may be appropriate; avoid `any` or hidden data. Fetch rate tables via ports with technology in adapters.

### Exercise B — Adding the ENTERPRISE Tier

ENTERPRISE pays 1% of subtotal, capped at 10,000 VND. Describe the required changes.

**Hint:** Create `EnterpriseFeeStrategy` implementing `ServiceFeeStrategy`, extend `CustomerTier` and the mapping in the selector/composition root, bump rule version, migrate/validate data, add unit tests for 1% and the cap plus shared contract tests. `PlaceOrder` does not need `if (tier === "ENTERPRISE")` if the contract stays intact.

### Exercise C — Should Everything Go Into the Value Object?

A GOLD member has a max fee cap of 30,000 VND. Should `tier === "GOLD"` logic live inside `MoneyVnd`?

**Hint:** No. `MoneyVnd` owns monetary operations and rounding; it has no reason to know customer segments. The domain strategy owns GOLD's formula, and the selector owns tier selection. This keeps the Value Object from accumulating multiple reasons to change.

### Exercise D — Fallback on Unknown Tier

The database returns `tier = "VIP_NEW"` before the application has implemented a policy for it. A developer proposes defaulting to 0 fee so orders keep flowing.

**Hint:** This is a business decision and financial risk. Never invent a fallback. Boundaries should reject with an appropriate error code or apply an **approved** fallback policy, monitor the anomaly, and include tests for unsupported tiers.

### Exercise E — Policy Changes During Order Placement

A customer is upgraded from STANDARD to GOLD between when the use case reads their profile and when the transaction saves the order. What must be specified?

**Hint:** Define when tier takes effect, which price/policy version is locked, how audit trails are stored, and concurrency protection. You can persist tier snapshot + rule version on the order alongside optimistic locking or an appropriate transaction. Pure strategies do not solve transactions by themselves.

### Exercise F — Testing Substitutability

An `ExperimentalFeeStrategy` returns `total = subtotal + fee` instead of `fee` alone, even though the return type is `MoneyVnd`. Does it obey the interface?

**Hint:** Syntactically in TypeScript yes, yet it **violates the semantic contract**. Clients expect the fee and may add it to the subtotal a second time. Fix the strategy, write contract tests expressing semantics, and do not equate signature compatibility with behavioral substitutability.

## 13. Domain Strategy Review Checklist

- [ ] Each variant represents the **same kind of business decision**, without mixing I/O or protocols.
- [ ] The contract clearly defines inputs, units, application timing, outputs, errors, and shared invariants.
- [ ] Implementations require no hidden preconditions and never return values with altered meaning.
- [ ] Strategy selection logic is centralized and based on trusted data.
- [ ] Value Objects protect arithmetic; entities protect state; strategies protect variant formulas.
- [ ] Use cases orchestrate and communicate through ports without duplicating formula branches.
- [ ] Domain imports no HTTP, ORM, SDK, or infrastructure modules.
- [ ] There are no unapproved fallbacks outside confirmed business rules.
- [ ] Rounding rules, thresholds, caps, and very small/large amounts are tested.
- [ ] Both shared contract tests and per-strategy tests exist.
- [ ] If policies are versioned, finalized decisions store reconciliation metadata.
- [ ] If consistency spans multiple records or systems, dedicated transaction/concurrency requirements exist.
- [ ] Rule tables, parameterized policies, or pure functions were considered if the Strategy Pattern adds excessive classes.
- [ ] Composition root wires all variants and adapters; application does not depend on concrete storage classes.

## Conclusion

Expressing multi-variant business strategies goes beyond creating an interface and three `calculate()` classes. An **appropriate contract** must specify input/output semantics, invariants, errors, rounding, side effects, and substitutability across implementations. Separate **variant selection** from **variant algorithms**, and store versions and finalized results when the business requires traceability.

In Clean Architecture, domain services hold fee policies, Value Objects protect monetary arithmetic, entities protect state, use cases orchestrate through ports, adapters handle I/O, and the composition root wires everything together. Thanks to the **Dependency Rule**, the business can add or change a policy for any customer segment without rewriting controllers, database adapters, or core domain operations.
