# Encapsulating Business Operations Instead of Passing Primitives Across the System

In a sales system, values like `100000`, `2`, `0.1`, or `"VND"` might respectively mean *product price*, *quantity*, *discount rate*, and *currency*. Yet to the compiler, they are often just `number` or `string`. When these values flow through numerous controllers, use cases, and repositories without explicit business semantics, adding amounts in the wrong currency, computing rates under the wrong convention, or passing a negative quantity can slip all the way into storage.

**Value Objects** solve this problem by encapsulating **the value, validity rules, and business-meaningful operations** into a dedicated data type. Instead of passing prices and discount rates as `number` across the system, we can use `MoneyVnd`, `Quantity`, and `DiscountRate`; instead of duplicating discount formulas across controllers or use cases, we define calculations and rounding rules directly on the objects responsible for them.

This is a key technique in **Clean Architecture**: business policies live in the inner ring, while UI, databases, and frameworks reside in the outer rings. Value Objects let entities and use cases express intent in domain language; adapters convert primitive data from HTTP/SQL/SDKs into these types. This approach supports the **Dependency Rule**, independent testing, and swapping technologies without rewriting core operations.

This lesson belongs to the **Value Object** chapter. After this lesson, learners will be able to:

- Recognize **primitive obsession**: using `string`/`number`/`boolean` for concepts with their own rules.
- Distinguish Value Objects from entities, DTOs, enums, technical wrappers, and domain services.
- Design Value Objects that are **valid upon creation, immutable, and compared by value**, with operations reflecting business rules.
- Model VND money, quantities, and discount rates with consistent rounding rules.
- Pass Value Objects through entities, domain policies, use cases, and ports; map them to JSON/databases at the right boundary.
- Write unit tests for invariants, operations, and edge cases, and organize refactoring away from scattered primitives.

## 1. How Does Primitive Obsession Cause Bugs?

**Primitive obsession** is a design smell where concepts with different semantics are all represented by primitive types, causing validation rules and operations to scatter.

Consider this function:

~~~ts
function calculateTotal(
  price: number,
  quantity: number,
  discount: number,
): number {
  return price * quantity * (1 - discount);
}
~~~

The snippet looks concise, yet leaves many things unspecified:

- Is `price` in VND or USD? Does the price already include tax?
- Can `quantity` be 0, negative, or fractional?
- Is `discount` represented as `0.1`, `10`, or `1000` basis points to mean 10%?
- When the result has a fractional part, do we round down, up, or to the nearest integer?
- Could `price * quantity` exceed JavaScript's safe integer limit?
- If `quantity` is accidentally passed to the `price` parameter, can TypeScript catch it?

For example, `calculateTotal(100_000, 2, 10)` yields a negative number because the caller used `10` to mean 10%. This is not a syntax error; it is a **semantic bug** caused by an overly weak type contract.

Another part of the codebase might compute:

~~~ts
const payable = Math.round(subtotal * 0.9);
~~~

While elsewhere someone uses `Math.floor(subtotal * 0.9)` or subtracts a maximum discount cap. Two places both describe “10% off” yet can produce different results on fractional amounts or cap conditions.

Value Objects cannot automatically fix every business bug, but they **centralize where rules and operations are defined**, while making many type mix-ups far harder to commit.

## 2. Characteristics of a Value Object

A Value Object typically has these characteristics:

| Characteristic | Meaning | Example |
| --- | --- | --- |
| **Has domain semantics** | Name and behavior explain what the value represents. | `Quantity.of(2)`, `MoneyVnd.of(100_000n)`. |
| **Has no separate business identity** | Two objects with the same meaningful attributes are considered equal. | Two `100_000 VND` amounts have the same value even if created at different times. |
| **Immutable** | Does not mutate created state; operations produce new results. | `money.add(fee)` returns a new `MoneyVnd`. |
| **Self-validating** | Cannot successfully construct an object with data violating its own rules. | `Quantity.of(-3)` is rejected. |
| **Encapsulates behavior** | Provides meaningful operations, comparisons, and conversions. | `subtotal.percentFloor(rate)`. |
| **Technology-independent** | Knows nothing about HTTP requests, ORMs, SQL, or UI libraries. | `MoneyVnd` needs no database connection to add two amounts. |

### 2.1. Value Equality vs. Identity Equality

Two `MoneyVnd.of(50_000n)` objects may be two different instances while carrying the **same value**. In JavaScript, `first === second` compares references and typically returns `false`; to express domain semantics, a method like `first.equals(second)` is required.

Conversely, an **entity** such as `Order` has identity `orderId`. Two `Order` objects with the same total amount can still be two distinct orders. An order's identity and lifecycle are not inferred from containing identical values.

### 2.2. Immutability Is More Than `readonly`

In TypeScript, `readonly` primarily guards property reassignment at compile time. If a Value Object holds a mutable array or object, callers can still alter internal data through references unless properly copied or frozen.

Example:

~~~ts
type UnsafeAddress = Readonly<{
  lines: string[];
}>;

const lines = ["12 Tran Phu"];
const address: UnsafeAddress = { lines };
lines.push("Floor 2"); // Still mutates the array referenced by address.
~~~

For structured data, a Value Object should **copy defensively**, use immutable child Value Objects, or apply appropriate immutability techniques. For inherently immutable primitives like `bigint`, encapsulation is simpler.

### 2.3. A Value Object Does Not Have to Be a Class

You can use immutable records, validating factory functions, branded types, or a class depending on the language and project scale. What matters is that **creation constraints and business operations cannot be bypassed** through any public usage path.

For instance, a type alias `type Price = number` improves readability but **does not prevent accidentally passing** any arbitrary integer where a price is expected. A class or branded type with a controlled constructor offers stronger protection.

## 3. Identifying Concepts Worth Turning into Value Objects

Not every `number` or `string` needs a new class. Prioritize Value Objects when a value has:

1. **Its own validity rules:** positive quantity, email matching an accepted format, a time interval whose end is after its start.
2. **Rule-governed operations:** adding/subtracting money, computing percentages, adding business days, comparing intervals.
3. **Easily confused units or semantics:** VND vs. USD, kilometers vs. meters, 10% rate vs. the number `10`.
4. **Rules reused across multiple places:** the same value must be constructed from APIs, CSVs, databases, or batch jobs.
5. **Significant consequences when wrong:** money, taxes, limits, contract durations, balances, interest rates.

| Initial Data | Value Object Candidate | Rules That Can Be Encapsulated |
| --- | --- | --- |
| `price: number` | `MoneyVnd` or `UnitPrice` | Non-negative, VND unit, exact addition/subtraction/rounding. |
| `quantity: number` | `Quantity` | Positive integer, multiplying money by quantity. |
| `discount: number` | `DiscountRate` | Basis-points unit normalization, allowed range. |
| `startAt, endAt: Date` | `TimeInterval` | Start before end, overlap checks. |
| `currencyCode: string` | `CurrencyCode` | System-supported currency codes, intentional conversions. |
| `email: string` | `EmailAddress` | Normalization and appropriate length/format checks; does not claim the email exists. |
| `latitude, longitude: number` | `Coordinates` | Coordinate values within valid bounds. |

If a field is simply a free-form descriptive string with no invariants or special behavior, keeping it as `string` can be sensible. **Creating lots of empty Value Objects just to wrap primitives** lengthens code without improving policy.

## 4. Designing Business Operations Before Writing Code

Suppose the sales system uses **integer VND**, with these illustrative rules:

- Unit prices and line subtotals are non-negative.
- Line-item quantities are positive integers.
- Discount rates are expressed in **basis points**: 10% = 1,000 bps; 100% = 10,000 bps.
- When a discount produces a fraction of a VND, round **down** to whole VND.
- GOLD customers get 10% off if the order subtotal reaches 500,000 VND, capped at 100,000 VND.
- Shipping fees, taxes, refunds, and currency exchange are outside the example's scope.

**Note:** these are educational rules for one specific domain. Taxes, refunds, multi-currency pricing, or rates above 100% may require different Value Objects and policies.

### 4.1. Contract Table for Three Value Objects

| Value Object | Valid Construction | Public Operations | Behavior on Violation |
| --- | --- | --- | --- |
| `Quantity` | Safe integer, greater than 0. | `equals`, accessor for serialization. | Rejects negative numbers, 0, decimals, `NaN`, `Infinity`. |
| `DiscountRate` | Integer basis points from 0 to 10,000. | `equals`, accessor for basis points. | Rejects below 0, above 100%, decimals. |
| `MoneyVnd` | Non-negative whole VND, stored as `bigint`. | `add`, `subtract`, `multiply`, `percentFloor`, `min`, `lessThan`, `equals`. | Rejects negatives and subtraction yielding negative results. |

From this table, we can name operations to express intent clearly:

~~~ts
const quantity = Quantity.of(2);
const unitPrice = MoneyVnd.of(300_000n);
const rate = DiscountRate.ofBasisPoints(1_000); // 10%

const subtotal = unitPrice.multiply(quantity);
const discount = subtotal.percentFloor(rate);
const total = subtotal.subtract(discount);
~~~

The calculation logic does not need to know whether the TypeScript runtime serves HTTP or runs a background job. The operations enforce units and validity right at the call site.

## 5. TypeScript Example: Value Objects with Operations and Immutability

The snippets below target **ES2020** or higher in TypeScript to support `bigint`. Definitions in `domain/value-objects` live in the inner ring and import no infrastructure.

### 5.1. Quantity: Positive Integer Quantity

~~~ts
// domain/value-objects/quantity.ts
export class Quantity {
  private constructor(private readonly count: number) {
    Object.freeze(this);
  }

  static of(value: number): Quantity {
    if (!Number.isSafeInteger(value) || value <= 0) {
      throw new Error("Quantity must be a positive safe integer");
    }
    return new Quantity(value);
  }

  toNumber(): number {
    return this.count;
  }

  equals(other: Quantity): boolean {
    return this.count === other.count;
  }
}
~~~

A quantity of `2.5` or `-1` cannot be validly used merely because it has type `number`. Every caller must go through `Quantity.of()`. If the business permits fractional quantities (such as 1.25 kg), a different type like `Weight` or `MeasuredQuantity` is needed—do not loosen `Quantity` until it loses meaning.

### 5.2. DiscountRate: Removing Ambiguity Between 10, 0.1, and 1000

~~~ts
// domain/value-objects/discount-rate.ts
export class DiscountRate {
  private constructor(private readonly bps: number) {
    Object.freeze(this);
  }

  static ofBasisPoints(value: number): DiscountRate {
    if (!Number.isSafeInteger(value) || value < 0 || value > 10_000) {
      throw new Error("Discount rate must be between 0% and 100%");
    }
    return new DiscountRate(value);
  }

  toBasisPoints(): number {
    return this.bps;
  }

  equals(other: DiscountRate): boolean {
    return this.bps === other.bps;
  }
}
~~~

The `ofBasisPoints` API immediately clarifies the parameter's unit. There is no ambiguous method like `DiscountRate.of(10)` where a caller might assume `10` means 10%. If a percentage-based API is desired, add `ofWholePercent(10)` with explicit conversion and validation rules.

### 5.3. MoneyVnd: Whole Money with Safe Operations

~~~ts
// domain/value-objects/money-vnd.ts
import { Quantity } from "./quantity";
import { DiscountRate } from "./discount-rate";

export class MoneyVnd {
  private constructor(private readonly amountVnd: bigint) {
    Object.freeze(this);
  }

  static of(value: bigint): MoneyVnd {
    if (typeof value !== "bigint" || value < 0n) {
      throw new Error("VND amount must be a non-negative bigint");
    }
    return new MoneyVnd(value);
  }

  static fromVndString(value: string): MoneyVnd {
    // Contract: unsigned integer string, no whitespace, no decimal part.
    if (typeof value !== "string" || !/^(0|[1-9][0-9]*)$/.test(value)) {
      throw new Error("VND amount must be a non-negative integer string");
    }
    return MoneyVnd.of(BigInt(value));
  }

  static zero(): MoneyVnd {
    return MoneyVnd.of(0n);
  }

  add(other: MoneyVnd): MoneyVnd {
    return MoneyVnd.of(this.amountVnd + other.amountVnd);
  }

  subtract(other: MoneyVnd): MoneyVnd {
    if (other.amountVnd > this.amountVnd) {
      throw new Error("Cannot subtract into a negative amount");
    }
    return MoneyVnd.of(this.amountVnd - other.amountVnd);
  }

  multiply(quantity: Quantity): MoneyVnd {
    return MoneyVnd.of(this.amountVnd * BigInt(quantity.toNumber()));
  }

  percentFloor(rate: DiscountRate): MoneyVnd {
    const basisPoints = BigInt(rate.toBasisPoints());
    // Non-negative integer division: always floors to whole VND.
    return MoneyVnd.of(this.amountVnd * basisPoints / 10_000n);
  }

  min(other: MoneyVnd): MoneyVnd {
    return this.amountVnd <= other.amountVnd ? this : other;
  }

  lessThan(other: MoneyVnd): boolean {
    return this.amountVnd < other.amountVnd;
  }

  equals(other: MoneyVnd): boolean {
    return this.amountVnd === other.amountVnd;
  }

  toVndString(): string {
    return this.amountVnd.toString();
  }
}
~~~

Key properties of the example:

- **No floating point for money:** `bigint` stores whole VND and multiplies/divides using integer arithmetic; no errors from floating-point representation of `0.1`.
- **No mixing currencies:** `MoneyVnd` represents VND. For USD, a distinct type or explicit currency field is needed; never add two different currencies without an intentional conversion.
- **Subtraction preserves invariants:** amounts are non-negative, so `subtract` rejects negative outcomes. Domains for refunds, receivables, or negative adjustments need types with appropriate semantics rather than misusing this Value Object.
- **Every operation returns a new object:** the original `subtotal` remains untouched after `subtotal.subtract(discount)`.
- **Explicit rounding boundary:** `percentFloor` uses integer division by 10,000 bps and floors. For taxes or currencies with different minor units, rounding rules may differ.
- **Value comparison:** `MoneyVnd.of(100n).equals(MoneyVnd.of(100n))` is `true` even across two separate instances.

In TypeScript, `private` prevents property access from normal TypeScript code at compile time; it is not a security boundary against arbitrary JavaScript. `Object.freeze(this)` in the example guards the object against property reassignment at runtime; the internal `bigint` data type is inherently immutable. Do not treat a Value Object as a defense against malicious input in place of validation at trust boundaries.

### 5.4. Simple Operations Yielding Meaningful Results

~~~ts
const quantity = Quantity.of(3);
const unitPrice = MoneyVnd.of(199_999n);
const subtotal = unitPrice.multiply(quantity); // 599,997 VND
const rate = DiscountRate.ofBasisPoints(1_000); // 10%
const discount = subtotal.percentFloor(rate);   // 59,999 VND (floored)
const payable = subtotal.subtract(discount);    // 539,998 VND

console.log(payable.toVndString()); // "539998"
~~~

This is easier to review than a single expression like `Math.floor(price * quantity * (1 - 0.1))`, because units, validity, and rounding rules are explicitly named. A reader does not need to memorize what each `number` parameter stands for.

### 5.5. Operations Must Obey an Intentional Contract

| Operation | Precondition | Postcondition |
| --- | --- | --- |
| `Quantity.of(q)` | `q` is a safe integer and `q > 0`. | Returns a valid quantity or throws. |
| `DiscountRate.ofBasisPoints(r)` | `0 <= r <= 10000` and `r` is an integer. | Rate lies within 0–100%. |
| `MoneyVnd.add(x)` | Both sides are valid `MoneyVnd`. | Returns non-negative sum without mutating operands. |
| `MoneyVnd.subtract(x)` | `x` is no greater than the current amount. | Returns non-negative difference or throws. |
| `MoneyVnd.multiply(q)` | `q` is a valid `Quantity`. | Returns line subtotal for that quantity. |
| `MoneyVnd.percentFloor(r)` | `r` is a valid `DiscountRate`. | Returns discounted amount floored to whole VND. |
| `MoneyVnd.equals(x)` | Both are `MoneyVnd`. | Compares **monetary value**, not reference. |

Most rules about **how to add, subtract, multiply, round, and preserve units** live inside Value Objects. Decisions like **who gets a discount, when it applies, and what the maximum cap is** belong to a higher-level business policy; that may be a domain service or an entity depending on the domain.

## 6. Entities Use Value Objects to Protect Invariants

An entity differs from a Value Object in that it has **identity**, a **lifecycle**, and can change state through business behaviors. Yet the entity does not need to rewrite money math or positive-integer quantity checks when Value Objects already handle them.

Example of an `Order` entity with draft and confirmed states:

~~~ts
// domain/order.ts
import { MoneyVnd } from "./value-objects/money-vnd";
import { Quantity } from "./value-objects/quantity";

export type OrderLine = Readonly<{
  productId: string;
  quantity: Quantity;
  unitPrice: MoneyVnd;
}>;

export class Order {
  private state: "DRAFT" | "CONFIRMED" = "DRAFT";
  private readonly items: OrderLine[] = [];
  private discount: MoneyVnd = MoneyVnd.zero();

  constructor(
    public readonly id: string,
    public readonly customerId: string,
  ) {
    if (!id?.trim() || !customerId?.trim()) {
      throw new Error("Missing order or customer identifier");
    }
  }

  addLine(productId: string, quantity: Quantity, price: MoneyVnd): void {
    if (this.state !== "DRAFT") {
      throw new Error("Cannot modify a confirmed order");
    }
    if (!productId?.trim()) {
      throw new Error("Missing product code");
    }
    this.items.push({ productId, quantity, unitPrice: price });
  }

  subtotal(): MoneyVnd {
    return this.items.reduce(
      (sum, line) => sum.add(line.unitPrice.multiply(line.quantity)),
      MoneyVnd.zero(),
    );
  }

  confirm(discount: MoneyVnd): void {
    if (this.state !== "DRAFT" || this.items.length === 0) {
      throw new Error("Only non-empty draft orders can be confirmed");
    }
    if (this.subtotal().lessThan(discount)) {
      throw new Error("Discount cannot exceed subtotal");
    }
    this.discount = discount;
    this.state = "CONFIRMED";
  }

  total(): MoneyVnd {
    return this.subtotal().subtract(this.discount);
  }

  get status(): "DRAFT" | "CONFIRMED" {
    return this.state;
  }

  get lines(): readonly OrderLine[] {
    // Array is copied; inner Quantity/MoneyVnd are immutable Value Objects.
    return this.items.map((line) => ({ ...line }));
  }

  get discountVnd(): MoneyVnd {
    return this.discount;
  }
}
~~~

The code above illustrates **separation of responsibilities**:

- `Quantity` is responsible for positive quantities.
- `MoneyVnd` is responsible for non-negative money and exact multiplication/addition/subtraction.
- `Order` protects state, prevents adding lines after confirmation, and prevents discounting past the subtotal.
- A separate policy decides the appropriate discount amount for a customer.
- The use case fetches product prices from a trusted source, builds the order, evaluates the policy, and requests persistence.

In a real system, `Order` might also need duplicate-SKU rules, total amount caps, inventory checks, taxes, returns, and concurrency handling. Value Objects help partition conditions, but do not solve the entire order lifecycle on their own.

## 7. Distinguishing Value Object Operations from Domain Policies and Use Cases

**Value Objects** answer “how do two amounts add together?”, “is this rate valid?”, “do these intervals overlap?”. **Domain services** answer policy questions that no single entity naturally owns: “given this customer tier and subtotal, how much discount applies?”. **Use cases** answer “to place an order, what steps must the system run and through what contracts does it talk to external components?”.

### 7.1. Domain Service Evaluates Policy Using Value Object Operations

~~~ts
// domain/gold-discount-policy.ts
import { MoneyVnd } from "./value-objects/money-vnd";
import { DiscountRate } from "./value-objects/discount-rate";

export type CustomerTier = "STANDARD" | "GOLD";

export class GoldDiscountPolicy {
  private readonly threshold = MoneyVnd.of(500_000n);
  private readonly cap = MoneyVnd.of(100_000n);
  private readonly goldRate = DiscountRate.ofBasisPoints(1_000);

  calculate(subtotal: MoneyVnd, tier: CustomerTier): MoneyVnd {
    if (tier !== "GOLD" || subtotal.lessThan(this.threshold)) {
      return MoneyVnd.zero();
    }
    return subtotal.percentFloor(this.goldRate).min(this.cap);
  }
}
~~~

The GOLD tier policy is kept in one place. If the discount threshold or cap changes, we update `GoldDiscountPolicy` and test the policy. **There is no need to change how `MoneyVnd` adds, multiplies, or rounds**, unless the business changes those arithmetic rules themselves.

### 7.2. Use Cases Do Not Accept Browser-Submitted Prices

A use case may receive an input DTO containing raw data at the application boundary; it creates Value Objects as early as appropriate and passes those domain types down to entities and domain services. Accepting an input DTO with `quantity: number` **does not mean letting primitives keep flowing through every layer**.

~~~ts
// application/ports.ts
import { MoneyVnd } from "../domain/value-objects/money-vnd";
import { Order } from "../domain/order";
import type { CustomerTier } from "../domain/gold-discount-policy";

export type CustomerInfo = Readonly<{
  id: string;
  tier: CustomerTier;
  canOrder: boolean;
}>;

export interface CustomerReader {
  findById(id: string): Promise<CustomerInfo | null>;
}

export interface ProductCatalog {
  getUnitPrices(
    productIds: readonly string[],
  ): Promise<ReadonlyMap<string, MoneyVnd>>;
}

export interface OrderWriter {
  save(order: Order): Promise<void>;
}

export interface OrderIdGenerator {
  next(): string;
}
~~~

~~~ts
// application/place-order.ts
import { MoneyVnd } from "../domain/value-objects/money-vnd";
import { Quantity } from "../domain/value-objects/quantity";
import { GoldDiscountPolicy } from "../domain/gold-discount-policy";
import { Order } from "../domain/order";
import type {
  CustomerReader, ProductCatalog, OrderWriter, OrderIdGenerator,
} from "./ports";

export type PlaceOrderInput = Readonly<{
  authenticatedCustomerId: string;
  items: readonly { productId: string; quantity: number }[];
}>;

export type PlaceOrderOutput = Readonly<{
  orderId: string;
  totalVnd: string;
  discountVnd: string;
}>;

export class PlaceOrder {
  constructor(
    private readonly customers: CustomerReader,
    private readonly catalog: ProductCatalog,
    private readonly orders: OrderWriter,
    private readonly ids: OrderIdGenerator,
    private readonly discountPolicy: GoldDiscountPolicy,
  ) {}

  async execute(input: PlaceOrderInput): Promise<PlaceOrderOutput> {
    if (!input.authenticatedCustomerId?.trim() ||
        !Array.isArray(input.items) || input.items.length === 0) {
      throw new Error("Missing customer or order items");
    }

    const requested = input.items.map((item) => ({
      productId: item.productId,
      quantity: Quantity.of(item.quantity),
    }));
    const customer = await this.customers.findById(
      input.authenticatedCustomerId,
    );
    if (customer === null || !customer.canOrder) {
      throw new Error("Customer is not eligible to place an order");
    }

    const prices = await this.catalog.getUnitPrices(
      requested.map((item) => item.productId),
    );
    const order = new Order(this.ids.next(), customer.id);

    for (const item of requested) {
      const price: MoneyVnd | undefined = prices.get(item.productId);
      if (price === undefined) {
        throw new Error("Valid product price not found");
      }
      order.addLine(item.productId, item.quantity, price);
    }

    const discount = this.discountPolicy.calculate(
      order.subtotal(), customer.tier,
    );
    order.confirm(discount);
    await this.orders.save(order);

    return {
      orderId: order.id,
      totalVnd: order.total().toVndString(),
      discountVnd: order.discountVnd.toVndString(),
    };
  }
}
~~~

This snippet is a learning scenario: customer eligibility could be owned by a `Customer` entity in a fuller model; error reporting and concurrent price changes must be designed per real system contracts. The key observation is that `Quantity`, `MoneyVnd`, and `DiscountRate` **are used inside the business domain**, rather than letting critical calculations drift into controllers or SQL adapters.

**`authenticatedCustomerId` must be produced by the authentication adapter**, never taken directly from a client-supplied `customerId` field. The use case coordinates policy, while token verification belongs to the outer ring.

### 7.3. Dependency Map

~~~mermaid
flowchart TB
    subgraph INF["Outer ring: UI and infrastructure"]
        HTTP["HTTP Adapter"]
        SQL["SQL/External Catalog Adapters"]
        ROOT["Composition Root"]
    end
    subgraph APP["Application"]
        UC["PlaceOrder Use Case"]
        PORT["CustomerReader / ProductCatalog / OrderWriter"]
    end
    subgraph DOM["Domain"]
        ORDER["Order Entity"]
        POLICY["GoldDiscountPolicy"]
        VO["MoneyVnd / Quantity / DiscountRate"]
    end
    HTTP --> UC
    UC --> PORT
    UC --> ORDER
    UC --> POLICY
    ORDER --> VO
    POLICY --> VO
    SQL -. "implements" .-> PORT
    ROOT --> HTTP
    ROOT --> SQL
    ROOT --> UC
~~~

Arrows indicate **source code dependencies**. At runtime, `PlaceOrder` may invoke `OrderWriter.save()` implemented by the SQL adapter, yet the SQL adapter class must depend on the port owned by the application; the application does not import `SqlOrderWriter`. Entities, domain policies, and Value Objects must likewise never import ORMs or HTTP frameworks.

## 8. Crossing Boundaries: Where Should Primitives Be Converted?

In real-world environments, HTTP, JSON, SQL, and external APIs still use primitive strings and numbers. The goal is not to erase every primitive, but to **keep them at appropriate communication boundaries**, converting them into meaningful values before policy execution.

### 8.1. HTTP Input Adapter

~~~ts
// infrastructure/http/place-order-route.ts (illustrative code)
router.post("/orders", async (request, response, next) => {
  try {
    // Assumes middleware has already authenticated and validated request shape.
    const result = await placeOrder.execute({
      authenticatedCustomerId: request.auth.customerId,
      items: request.body.items,
    });
    response.status(201).json(result);
  } catch (error) {
    next(error);
  }
});
~~~

The adapter must validate JSON shape, payload size, required fields, and authentication permissions; the application/domain retains checks that must never be skipped across other entry channels.

### 8.2. Databases and JSON Do Not Understand Value Objects Automatically

`bigint` is not supported by `JSON.stringify` by default. Therefore:

~~~ts
const price = MoneyVnd.of(123_456_789_012_345n);

const dto = {
  amountVnd: price.toVndString(),
};

JSON.stringify(dto);
// {"amountVnd":"123456789012345"}
~~~

**Integer strings** preserve every digit accurately. An API may specify `amountVnd` as a string or as a number within a safe range; choose and document the contract clearly, rather than blindly converting a large `bigint` to `number` and risking precision loss.

In the persistence adapter, values can map to a `BIGINT` or `NUMERIC/DECIMAL` column with appropriate bounds and precision. Mapping rules are the adapter's responsibility:

~~~ts
// infrastructure/sql/mappers.ts (illustrative code)
import { MoneyVnd } from "../../domain/value-objects/money-vnd";

export function moneyFromDb(raw: string): MoneyVnd {
  return MoneyVnd.fromVndString(raw);
}

export function moneyToDb(money: MoneyVnd): string {
  return money.toVndString();
}
~~~

This snippet assumes the driver returns an unsigned integer string. If the driver returns `NUMERIC` as `"100000.00"` or a custom object type, the adapter must normalize **accurately, checking any fractional part**, before calling the factory; never silently round in the storage layer.

### 8.3. Benefits When Changing Technologies

| Change | Components Usually Needing Edits | Components Preserved if Policy Is Unchanged |
| --- | --- | --- |
| Switch REST to GraphQL/CLI | Input/output adapters, protocol schemas. | `MoneyVnd`, `Quantity`, entities, discount policies. |
| Change SQL database | Repository adapters, mappers, and integration tests. | Money arithmetic in the domain. |
| Replace JSON number with integer money string | DTOs, converters, and client contracts. | Addition, multiplication, and rounding in `MoneyVnd`. |
| Raise GOLD threshold to 700,000 VND | `GoldDiscountPolicy` and policy tests. | Money and quantity Value Objects. |
| Add USD and exchange-rate rules | Money/rate models, conversion policy, rate data adapter. | Rules unrelated to foreign currency. |

The **Composition root** wires use cases to concrete adapters. It can know about infrastructure and ports, but should not become the place where prices are computed or discounts are decided.

## 9. Testing Value Objects for Invariants and Algebraic Properties

Ideally, Value Objects can be tested without starting a web server or connecting to a database. Beyond standard example tests, verify **properties that must always hold** for operations.

### 9.1. Test Matrix

| Test Category | Cases | Expected Outcome |
| --- | --- | --- |
| Construct `Quantity` | `1`, `2`, `0`, `-1`, `2.5`, `NaN`, `Infinity`. | Only positive safe integers are accepted. |
| Construct `DiscountRate` | `0`, `1_000`, `10_000`, `-1`, `10_001`, decimals. | Only integer bps in [0, 10,000]. |
| Construct `MoneyVnd` | `0n`, `100n`, `-1n`, and strings `"001"`, `"12.5"`. | Only well-formed non-negative whole VND. |
| Value equality | Two `MoneyVnd` holding the same VND amount. | `equals` is true, even across different references. |
| Addition/subtraction | `a.add(b)`, `a.subtract(b)`, subtracting more than current amount. | Accurate result; negative subtraction rejected; operands unchanged. |
| Multiply by quantity | `100_000 VND × 3`. | `300_000 VND`, without floating point. |
| Rate rounding | 10% of `19 VND`. | `1 VND` when flooring. |
| Discount cap | GOLD order totaling 1,200,000 VND. | 100,000 VND discount, not 120,000. |
| Threshold | 499,999 VND and 500,000 VND. | 0 below threshold; 10% applied at threshold. |
| Adapter boundary | Large amounts serialized to JSON and read from DB. | No lost digits or unit drift. |

### 9.2. Creation, Comparison, and Rounding Tests

~~~ts
// domain/value-objects/value-objects.test.ts (illustrative)
import { strict as assert } from "node:assert";
import { MoneyVnd } from "./money-vnd";
import { Quantity } from "./quantity";
import { DiscountRate } from "./discount-rate";

assert.throws(() => Quantity.of(0));
assert.throws(() => Quantity.of(2.5));
assert.throws(() => DiscountRate.ofBasisPoints(10_001));
assert.throws(() => MoneyVnd.of(-1n));
assert.throws(() => MoneyVnd.fromVndString("001"));

const a = MoneyVnd.of(50_000n);
const b = MoneyVnd.fromVndString("50000");

assert.equal(a === b, false); // Two instances with different references.
assert.equal(a.equals(b), true); // Same business value.

const total = a.multiply(Quantity.of(3));
assert.equal(total.toVndString(), "150000");
assert.equal(a.toVndString(), "50000"); // Does not mutate original value.

const tenPercent = DiscountRate.ofBasisPoints(1_000);
assert.equal(
  MoneyVnd.of(19n).percentFloor(tenPercent).toVndString(),
  "1",
);
assert.throws(() => MoneyVnd.of(5n).subtract(MoneyVnd.of(6n)));
~~~

### 9.3. Policy Tests with Thresholds and Caps

~~~ts
// domain/gold-discount-policy.test.ts (illustrative)
import { strict as assert } from "node:assert";
import { GoldDiscountPolicy } from "./gold-discount-policy";
import { MoneyVnd } from "./value-objects/money-vnd";

const policy = new GoldDiscountPolicy();
const discount = (vnd: bigint, tier: "STANDARD" | "GOLD") =>
  policy.calculate(MoneyVnd.of(vnd), tier).toVndString();

assert.equal(discount(499_999n, "GOLD"), "0");
assert.equal(discount(500_000n, "GOLD"), "50000");
assert.equal(discount(1_200_000n, "GOLD"), "100000");
assert.equal(discount(1_200_000n, "STANDARD"), "0");
~~~

Here, core operations belong to Value Objects, while discount threshold, customer tier, and cap belong to the domain service. The two test suites have **independent reasons to change**.

### 9.4. Testing Invariant Properties

You can write property-based tests for properties such as:

- For all non-negative `a` and `b`, `a.add(b)` is non-negative; `a` and `b` are never mutated.
- Same-unit addition is commutative and associative within integer ranges not bounded by storage: `a + b = b + a` and `(a + b) + c = a + (b + c)`.
- If `a >= b`, then `a.subtract(b).add(b).equals(a)` is true.
- For `rate` in [0, 10,000 bps], the discount from `percentFloor(rate)` never exceeds the original amount.
- Serialization `MoneyVnd.of(v).toVndString()` and `MoneyVnd.fromVndString(...)` round-trips back to the exact same value.

These properties are far more valuable than merely duplicating implementation lines into tests. However, Value Object unit tests do not verify that the SQL adapter stores precision accurately; that requires **integration tests against a real database**.

## 10. Common Design Mistakes

### 10.1. Only Aliasing `number` Without Adding Protection

~~~ts
type Money = number;
type Quantity = number;

function calculate(price: Money, count: Quantity): Money {
  return price * count;
}
~~~

The alias helps code readability, yet the compiler still permits passing any `number` into both slots. When wrong units or out-of-range values create risk, stronger types and factories are required.

### 10.2. Value Objects with Public Setters

A `Money` class with `setAmount(-10)` or allowing `currency` mutation after creation breaks its immutability promise. Let operations **return new objects**; on entities, use domain behaviors to update the reference to a new Value Object.

### 10.3. Putting Money Calculations in Controllers or Repositories

If a controller computes discounts and a repository also rounds amounts, policies can diverge across REST, batch jobs, and CLIs. Domain Value Objects own money arithmetic; domain policies own applicability rules; adapters solely map data and perform I/O.

### 10.4. Using Floating-Point `number` for All Monetary Amounts

JavaScript cannot represent all decimal fractions exactly: `0.1 + 0.2` does not strictly equal `0.3` in standard numeric comparison. Never use floating point without an explicit rounding strategy to decide collectible amounts. Use **integer minor units**, `bigint`, or a decimal library isolated in the domain as required by the system.

### 10.5. Mixing Different Currencies

`MoneyVnd.of(100_000n).add(moneyUsd)` makes no sense without currency conversion. Use currency-specific types or a general Value Object carrying `currency` and verifying compatibility on addition/subtraction; exchange rates and rate timestamps belong to a separate conversion policy.

### 10.6. Assigning One Operation to Every Rounding Policy

Rounding for interest, taxes, fees, discounts, and currency conversions can follow different rules. Do not hard-code a “one-size-fits-all” `round()` without requirements. This example intentionally uses `percentFloor` so the method name states the exact rule.

### 10.7. Turning Value Objects into Data-Access Services

`MoneyVnd.loadExchangeRate()` or `EmailAddress.sendVerificationMail()` couples Value Objects to I/O. When external data is needed, the use case calls a port to fetch it and passes the values into domain policies/Value Objects for computation.

### 10.8. Using Value Objects in Place of Entities with Identity

Two orders with the same line items and total are not the same order. Do not compare entities by all attributes and ignore `orderId`. Conversely, two `MoneyVnd` instances with the same VND value should be equal regardless of where they were created.

### 10.9. Too Many Wrappers Without Rules

Creating a class for every `name`, `description`, or `note` field when there are no meaningful validations or operations makes code verbose. Use Value Objects when **domain language and invariants** need modeling—not to hit a class-count quota.

### 10.10. Ignoring Legacy Data and Compatibility

When migrating a `price` field from `number` to `MoneyVnd`, the database or API may contain negative prices, decimals, comma-formatted strings, or large numbers. Adapters need a migration strategy, error reporting, or historical data validation. Never silently force invalid records past constructors just to “make it run.”

## 11. Step-by-Step Refactoring from Primitives to Value Objects

Suppose an application currently calculates totals across multiple controllers:

~~~ts
const subtotal = request.body.items.reduce(
  (sum, line) => sum + line.price * line.quantity,
  0,
);
const discount = Math.floor(subtotal * 0.1);
const total = subtotal - discount;
~~~

The old flow has at least two risks: client-submitted prices may be untrusted, and the 10% discount may omit thresholds/caps. A controlled refactoring workflow:

1. **Catalog the true semantics of primitives:** which currency is price in, can quantity be decimal, how is discount represented, and how does rounding work?
2. **Identify duplicated policies:** where prices come from, GOLD eligibility, thresholds, caps, ordering permissions, and persistence success criteria.
3. **Create small Value Objects first:** `Quantity`, `DiscountRate`, `MoneyVnd` with factories, immutability, and edge-case unit tests.
4. **Replace formulas with named operations:** `multiply`, `percentFloor`, `subtract`, plus a domain policy for thresholds/caps.
5. **Introduce Value Objects into entities/use cases:** input adapters still parse JSON, the application creates VOs early, and the domain stops passing unsemantic primitives.
6. **Separate price lookup and order persistence behind ports:** prices must come from a trusted catalog; SQL/HTTP adapters handle mapping.
7. **Design data compatibility:** normalize API/database schemas where needed; ensure no digits are lost when serializing money.
8. **Verify end-to-end and delete old formulas:** compare valid before/after behaviors, handle intentional business changes, and avoid two sources of truth.
9. **Add architecture tests if the system warrants it:** domain imports no frameworks/ORMs, and adapters depend on inner interfaces.

You do not have to rewrite the entire domain at once. Starting with the highest-risk or most volatile flow, gradually move operations into Value Objects and update callers use case by use case.

## 12. Practice Exercises

### Exercise A — Detecting Unit Mix-Ups

A distance function takes `distance: number` and `speed: number`. Sometimes `distance` is in kilometers, sometimes in meters, while `speed` is always sent in km/h.

**Requirement:** propose appropriate Value Objects and corresponding operations.

**Hint:** `DistanceKm`, `SpeedKmPerHour`, and `DurationHours`, or measurement Value Objects with explicit units. Define `distance.divideBy(speed)` returning the appropriate duration. If converting kilometers to meters is needed, write an explicit conversion method; avoid multiplying/dividing raw unitless numbers.

### Exercise B — Designing Multi-Currency Amounts

An application receives two amounts: 100,000 VND and 10 USD. A developer writes `amount1 + amount2` because both are numbers.

**Requirement:** describe the Value Object and rules needed for addition to make sense.

**Hint:** money must carry its currency or use distinct VND/USD types. Addition is only valid within the same currency. Conversion requires an exchange rate, timestamp, rate source, and rounding rule; this should be coordinated by a use case/domain policy using data from a rate port, rather than fetching rates inside `Money`.

### Exercise C — Discount Rounding

For 3 items at a unit price of 199,999 VND, a GOLD customer gets 10% off without hitting the cap.

**Requirement:** use `MoneyVnd`, `Quantity`, and `DiscountRate` to calculate the subtotal, discount, and payable total.

**Hint:** `subtotal = 199999 × 3 = 599997 VND`; discount `floor(599997 × 1000 / 10000) = 59999 VND`; payable `539998 VND`. Verify that operations do not mutate the initial values.

### Exercise D — Choosing Value Object vs. Entity

Two shipping addresses have identical contents but were entered in two separate orders. Two orders containing identical addresses also have the same total amount.

**Requirement:** when do you compare by value, and when by identity?

**Hint:** `ShippingAddress` can be a Value Object if the system only cares about the address content. Two addresses with the same fields normalized under defined rules are equal. `Order` is an entity: two orders with different `orderId`s remain distinct even when all contained data matches.

### Exercise E — JSON and Database Boundaries

The system sends `9_007_199_254_740_993 VND` from the domain out to JSON. A developer converts `bigint` to `number` to call `JSON.stringify`.

**Requirement:** identify the risk and propose how to serialize it.

**Hint:** this value exceeds `Number.MAX_SAFE_INTEGER`; converting to `number` can lose precision. Use an integer string from `toVndString()` in the output DTO and parse it back via a validating factory. Integration tests confirm round-tripping through the database/API remains exact.

### Exercise F — Assigning Responsibilities in Clean Architecture

An invoicing use case needs to multiply `Quantity` by `UnitPrice`, apply `TaxRate`, save the invoice, and send an email.

**Requirement:** classify who should own money multiplication, tax rules, orchestration, and mail delivery mechanics.

**Hint:** multiplication/rounding belongs to the appropriate Value Objects; tax application rules belong to an entity/domain policy; the use case decides the sequence and commits results; output ports express persistence/notification needs; adapters implement SQL/email; the composition root wires dependencies. If post-save email delivery must not be lost, consider an outbox/idempotency pattern rather than calling email directly from a Value Object.

## 13. Value Object Review Checklist

- [ ] Type names describe a **business domain concept**, not merely a primitive name.
- [ ] Factories/constructors reject invalid values, including boundary cases.
- [ ] Internal data cannot be mutated via setters or aliasing; operations return new results.
- [ ] **Value-based** equality is explicitly defined rather than accidentally relying on reference equality.
- [ ] Operations are named semantically; units, rounding rules, and value ranges are clearly documented.
- [ ] Monetary amounts avoid precision loss; strategies exist for currencies, negative values, large numbers, and serialization.
- [ ] Value Objects do not query databases, make HTTP calls, send emails, or read framework state.
- [ ] Entities hold their invariants/lifecycle; domain policies hold discount/tax rules; use cases orchestrate.
- [ ] DTOs have clear contracts, and adapters map data across boundaries without losing meaning.
- [ ] Unit tests cover invalid inputs, operations, equality, immutability, and rounding boundaries.
- [ ] Integration tests confirm the database and protocols preserve values during storage/transmission.
- [ ] No wrappers are created for primitives lacking distinct meaning or rules.
- [ ] Source code dependencies of domain/application still point inward per the Dependency Rule.

## Conclusion

Value Objects transform scattered primitive values into **business concepts with explicit contracts**. They help catch bugs early, encapsulate operations, protect invariants, and eliminate duplicated formulas in controllers, use cases, or repositories. In the sales example, `MoneyVnd` owns money and exact arithmetic, `Quantity` enforces positive counts, `DiscountRate` defines rates, and `GoldDiscountPolicy` decides when a discount applies.

In **Clean Architecture**, primitives still have a place in protocols and databases, but should be intentionally converted at boundaries. Entities use Value Objects to keep state valid; use cases coordinate policies through ports; adapters handle technical details and the composition root wires them together. As a result, the system can swap its UI, database, or framework without rewriting core business calculations.
