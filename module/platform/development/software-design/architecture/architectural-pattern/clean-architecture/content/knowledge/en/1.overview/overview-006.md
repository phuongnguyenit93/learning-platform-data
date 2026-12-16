# Testing Business Logic Without Starting Infrastructure

## 1. Purpose and Significance

A key benefit of **Clean Architecture** is the ability to verify business decisions **without starting a web server, connecting to a database, initializing a message broker, or booting an entire framework**. This is a direct result of the **Dependency Rule**: inner-ring code containing business policy does not depend on outer-ring technical details.

After this lesson, learners can:

- Distinguish testing business rules from testing how the system communicates with infrastructure.
- Design entities, use cases, and interfaces (*ports/boundaries*) so databases, system clocks, and external services can be swapped with test doubles.
- Write unit tests for pure policies and use-case tests with fakes, verifying both outputs and effects on persistence ports.
- Identify risks that must still be verified with integration tests and end-to-end tests.

Infrastructure-independent testability does not mean every piece of software can be fully verified by unit tests alone. It means **the part deciding business correctness can be tested quickly, deterministically, and with minimal environmental dependencies**.

## 2. Why Coupling Business Logic to Infrastructure Makes Testing Difficult

Suppose coupon application logic is written directly inside an HTTP controller:

~~~ts
// Example illustrating a hard-to-test organization
async function applyCouponHttp(req: any, res: any) {
  const order = await orm.order.findUnique({
    where: { id: req.body.orderId },
  });
  const coupon = await orm.coupon.findUnique({
    where: { code: req.body.couponCode },
  });

  if (order.status !== "draft") {
    return res.status(409).json({ error: "ORDER_NOT_DRAFT" });
  }
  if (new Date() > new Date(coupon.validUntil)) {
    return res.status(409).json({ error: "COUPON_EXPIRED" });
  }

  const discount = Math.floor(order.subtotalVnd * coupon.percent / 100);
  await orm.order.update({
    where: { id: order.id },
    data: { discountVnd: discount },
  });
  return res.json({ payableVnd: order.subtotalVnd - discount });
}
~~~

This snippet bundles multiple responsibilities into one place: reading HTTP, running ORM queries, reading wall-clock time, enforcing business conditions, updating the database, and building an HTTP response. A test for the rule "paid orders cannot receive discounts" may have to set up request/response objects, ORM mocks, and database records. Framework or schema changes also easily break business tests.

Beyond dependency issues, the example omits missing-record checks, duplicate coupon application, and expiration-date representation rules. We will use a design with clear responsibilities to isolate these decisions.

## 3. How Clean Architecture Creates Test Boundaries

A helpful breakdown:

| Component | Responsibility | Typical testing approach |
| --- | --- | --- |
| **Entity / domain policy** | Protects business state and invariants, calculates from inputs | Direct unit tests, no I/O |
| **Use case / application service** | Orchestrates an action: reads data via ports, applies policy, saves result, returns output | Use-case tests with injected fakes or stubs |
| **Input/output boundary (port)** | Declares what the use case needs, in business terms | Replaced by fakes in use-case tests; contract verified at adapter layer |
| **Interface adapter** | Converts HTTP, SQL, messages, or external data into forms the core understands | Integration/contract tests for the adapter |
| **Composition root** | Wires real implementations into use cases at application startup | Configuration or smoke tests where needed |

The diagram below depicts **source-code dependency direction**. Controllers and adapters know about the core; the core knows only interfaces defined by the core itself.

~~~mermaid
flowchart TB
    Controller["HTTP controller<br/>(interface adapter)"] --> UseCase["ApplyCoupon<br/>(use case)"]
    UseCase --> Policy["applyCouponPolicy<br/>(domain policy)"]
    UseCase --> Ports["Orders, Coupons, BusinessClock<br/>(core-owned ports)"]
    DbAdapter["SQL/ORM adapter"] -. "implements" .-> Ports
    ClockAdapter["System clock adapter"] -. "implements" .-> Ports
    Root["Composition root"] --> Controller
    Root --> DbAdapter
    Root --> ClockAdapter
~~~

At **runtime**, the use case invokes methods on concrete repository instances. Yet in **source code**, the use case references interfaces owned by the inner ring; outer adapters implement those interfaces. This is *Dependency Inversion* upholding the Dependency Rule.

Do not place ORM data types, HTTP request objects, SQL connections, or environment-variable reads into domain/use-case signatures. Those details are converted at adapter boundaries.

## 4. End-to-End Example: Applying a Coupon to an Order

### 4.1. Define rules and inputs

Suppose a course-selling system enforces these rules:

1. Only orders in **draft** status may receive a coupon.
2. Each order can have at most **one coupon** applied.
3. The coupon must exist and not be expired, evaluated by **business date**.
4. Discount percentage is an integer from 1 to 100; discount amount is rounded down to whole VND.
5. When valid, the order is saved; the use case returns the discount amount and payable amount.

We model **Order** and **Coupon** with simple domain data, place state transitions into a domain policy, and place loading/saving into the use case. To keep the example focused on test boundaries, the domain policy is written as a pure function rather than an entity class with methods; either choice can fit Clean Architecture.

### 4.2. Core code imports no framework or ORM

Illustrative file **src/core/apply-coupon.ts**:

~~~ts
export type Order = Readonly<{
  id: string;
  status: "draft" | "paid";
  subtotalVnd: number;
  discountVnd: number;
  appliedCouponCode: string | null;
}>;

export type Coupon = Readonly<{
  code: string;
  percent: number;
  validUntil: string; // Normalized date YYYY-MM-DD
}>;

export class BusinessRuleViolation extends Error {
  constructor(public readonly code: string) {
    super(code);
  }
}

// Domain policy: accepts data, returns new data, performs no I/O.
export function applyCouponPolicy(
  order: Order,
  coupon: Coupon,
): Order {
  if (order.status !== "draft") {
    throw new BusinessRuleViolation("ORDER_NOT_DRAFT");
  }
  if (order.appliedCouponCode !== null) {
    throw new BusinessRuleViolation("COUPON_ALREADY_APPLIED");
  }
  if (!Number.isSafeInteger(order.subtotalVnd) || order.subtotalVnd <= 0) {
    throw new BusinessRuleViolation("INVALID_SUBTOTAL");
  }
  if (!Number.isInteger(coupon.percent) ||
      coupon.percent < 1 || coupon.percent > 100) {
    throw new BusinessRuleViolation("INVALID_DISCOUNT_RATE");
  }

  // Multiply and divide using integers; result never exceeds safe subtotal.
  const discountVnd = Number(
    (BigInt(order.subtotalVnd) * BigInt(coupon.percent)) / 100n,
  );

  return {
    ...order,
    discountVnd,
    appliedCouponCode: coupon.code,
  };
}

// Output ports: core owns the contract; outer adapters implement them.
export interface Orders {
  findById(id: string): Promise<Order | null>;
  save(order: Order): Promise<void>;
}

export interface Coupons {
  findByCode(code: string): Promise<Coupon | null>;
}

export interface BusinessClock {
  todayISO(): string; // YYYY-MM-DD in the agreed business time zone
}

export class ApplyCoupon {
  constructor(
    private readonly orders: Orders,
    private readonly coupons: Coupons,
    private readonly clock: BusinessClock,
  ) {}

  async execute(command: {
    orderId: string;
    couponCode: string;
  }): Promise<{ discountVnd: number; payableVnd: number }> {
    const order = await this.orders.findById(command.orderId);
    if (!order) {
      throw new BusinessRuleViolation("ORDER_NOT_FOUND");
    }

    const coupon = await this.coupons.findByCode(command.couponCode);
    if (!coupon) {
      throw new BusinessRuleViolation("COUPON_NOT_FOUND");
    }

    // Expiration date itself is considered still valid.
    if (coupon.validUntil < this.clock.todayISO()) {
      throw new BusinessRuleViolation("COUPON_EXPIRED");
    }

    const changed = applyCouponPolicy(order, coupon);
    await this.orders.save(changed);

    return {
      discountVnd: changed.discountVnd,
      payableVnd: changed.subtotalVnd - changed.discountVnd,
    };
  }
}
~~~

In this example:

- The **domain policy** handles state invariants and calculations; it can be called directly like an ordinary function.
- The **use case** checks existence, date validity, orchestrates ports, and persists data.
- **Orders, Coupons, and BusinessClock** are core-owned interfaces. They require no PostgreSQL, Prisma, Express, or DI container.
- **Input commands** and **outputs** hold only application data. The controller decides how to map business errors to HTTP 400/404/409; core code knows nothing about HTTP statuses.

Date formatting must be normalized consistently as YYYY-MM-DD in a defined business time zone; lexicographical string comparison then yields accurate date order. In a real product, adapters normalize date inputs, while monetary policy must specify units, rounding, taxes, and numeric representation clearly.

### 4.3. Testing the use case completely in memory

Illustrative file **test/apply-coupon.test.ts** uses Vitest. The test runner is only the test-execution tool; **no web server, database, or dependency injection container is started**.

~~~ts
import { describe, expect, it } from "vitest";
import {
  ApplyCoupon,
  applyCouponPolicy,
  type BusinessClock,
  type Coupon,
  type Coupons,
  type Order,
  type Orders,
} from "../src/core/apply-coupon";

const originalOrder: Order = {
  id: "order-1",
  status: "draft",
  subtotalVnd: 200_000,
  discountVnd: 0,
  appliedCouponCode: null,
};

const welcomeCoupon: Coupon = {
  code: "WELCOME10",
  percent: 10,
  validUntil: "2026-12-31",
};

class FakeOrders implements Orders {
  private readonly rows = new Map<string, Order>();
  saveCalls = 0;

  constructor(...initial: Order[]) {
    for (const order of initial) this.rows.set(order.id, { ...order });
  }

  async findById(id: string): Promise<Order | null> {
    const stored = this.rows.get(id);
    return stored ? { ...stored } : null;
  }

  async save(order: Order): Promise<void> {
    this.rows.set(order.id, { ...order });
    this.saveCalls += 1;
  }

  snapshot(id: string): Order | null {
    const stored = this.rows.get(id);
    return stored ? { ...stored } : null;
  }
}

function fixture(options: {
  order?: Order;
  coupon?: Coupon | null;
  today?: string;
} = {}) {
  const orders = new FakeOrders(options.order ?? originalOrder);
  const coupon = options.coupon === undefined
    ? welcomeCoupon : options.coupon;

  const coupons: Coupons = {
    async findByCode(code) {
      return coupon && coupon.code === code ? { ...coupon } : null;
    },
  };
  const clock: BusinessClock = {
    todayISO: () => options.today ?? "2026-12-10",
  };

  return {
    orders,
    useCase: new ApplyCoupon(orders, coupons, clock),
  };
}

const command = {
  orderId: "order-1",
  couponCode: "WELCOME10",
};

describe("ApplyCoupon", () => {
  it("applies a valid coupon and saves the discounted order", async () => {
    const { orders, useCase } = fixture();

    await expect(useCase.execute(command)).resolves.toEqual({
      discountVnd: 20_000,
      payableVnd: 180_000,
    });
    expect(orders.snapshot("order-1")).toMatchObject({
      discountVnd: 20_000,
      appliedCouponCode: "WELCOME10",
    });
    expect(orders.saveCalls).toBe(1);
  });

  it("rejects a paid order without saving", async () => {
    const { orders, useCase } = fixture({
      order: { ...originalOrder, status: "paid" },
    });

    await expect(useCase.execute(command))
      .rejects.toThrow("ORDER_NOT_DRAFT");
    expect(orders.saveCalls).toBe(0);
  });

  it("rejects an expired coupon using test-controlled date", async () => {
    const { orders, useCase } = fixture({ today: "2027-01-01" });

    await expect(useCase.execute(command))
      .rejects.toThrow("COUPON_EXPIRED");
    expect(orders.saveCalls).toBe(0);
  });

  it("rejects applying a coupon a second time", async () => {
    const { orders, useCase } = fixture({
      order: { ...originalOrder, appliedCouponCode: "OLD10" },
    });

    await expect(useCase.execute(command))
      .rejects.toThrow("COUPON_ALREADY_APPLIED");
    expect(orders.saveCalls).toBe(0);
  });

  it("rejects a non-existent coupon", async () => {
    const { orders, useCase } = fixture({ coupon: null });

    await expect(useCase.execute(command))
      .rejects.toThrow("COUPON_NOT_FOUND");
    expect(orders.saveCalls).toBe(0);
  });
});

describe("applyCouponPolicy", () => {
  it("does not mutate the input order", () => {
    const changed = applyCouponPolicy(originalOrder, welcomeCoupon);

    expect(changed.discountVnd).toBe(20_000);
    expect(originalOrder.discountVnd).toBe(0);
    expect(originalOrder.appliedCouponCode).toBeNull();
  });
});
~~~

To run this example standalone, configure a TypeScript project targeting ES2020 or higher (due to `BigInt`), install Vitest, and run **npx vitest run test/apply-coupon.test.ts**. This illustrative code is independent of any specific application framework.

**Why are these tests valuable?**

- `FakeOrders` stores state in a `Map` and copies data on read/save. This lets tests catch a forgotten `save` call rather than accidentally observing an object mutated through a shared reference.
- Fake `Coupons` specifies exactly which codes exist; `BusinessClock` fixes the date. Tests never flake due to CI machine time or shared environment data.
- Tests assert **output**, **persisted state**, and **not saving on rejection**. These are observable behaviors defined by the use-case contract.
- When changing the ORM, database engine, or HTTP framework, these tests should continue passing unchanged as long as core policies and contracts remain intact.

Edge cases worth adding include: non-existent order, expiration date equal to today, percentages 1 and 100, tiny subtotals where discount rounds to 0, invalid monetary inputs, and errors thrown by the persistence port. In particular, an expiration date equal to today must **be accepted** under the stated rule.

## 5. Wiring Infrastructure at the Composition Root

When running the real application, system initialization selects concrete implementations for the core interfaces:

~~~ts
// Pseudocode at composition root (adapters are defined in outer layers)
const useCase = new ApplyCoupon(
  new PostgresOrders(dbPool),
  new PostgresCoupons(dbPool),
  new VietnamBusinessClock(),
);

const controller = new ApplyCouponHttpController(useCase);
httpRouter.post("/orders/apply-coupon", controller.handle);
~~~

The controller converts the request into a command, invokes the use case, and maps output or errors to a response. PostgreSQL adapters map records to `Order`/`Coupon` and implement port methods; the clock adapter supplies the business date. **Most infrastructure wiring happens solely in the composition root and adapters**, so business tests never have to traverse them.

This is also how to refactor a system whose logic currently lives in controllers:

1. Extract state-decision rules and calculations into independent domain policies/entities.
2. Move business workflows into use cases accepting commands and returning HTTP-independent outputs.
3. Declare ports around **use-case needs**; let adapters implement queries and persistence.
4. Move adapter instantiation and dependency wiring into the composition root.
5. Write tests for rules and use cases before optimizing or changing infrastructure.

There is no need to create interfaces for every pure function. Interfaces are valuable at boundaries with side effects or volatility such as repositories, payment systems, clocks, ID generators, and email providers.

## 6. Which Test Layer Verifies What?

**Not starting infrastructure** is the right choice for *rule and orchestration* tests. However, it does not prove adapters work properly with real infrastructure.

| Test type | Runs real infrastructure? | Examples of what to prove |
| --- | --- | --- |
| **Domain unit test** | No | Coupons cannot apply to paid orders; calculations and rounding are exact |
| **Use-case test with fakes** | No | Expired coupons are rejected; valid orders are saved via `Orders`; `save` is not called on error |
| **Adapter integration/contract test** | May need a test database or service | `PostgresOrders` maps data accurately, saves durably, queries return expected errors |
| **API/consumer contract test** | Varies; may use a test server | HTTP controller translates commands, errors, and responses per the API contract |
| **End-to-end test** | Typically yes | A real user applies a coupon through the UI/API and reads the updated order |

Certain issues **cannot be verified with fakes alone**:

- **Transactions and concurrency**: two concurrent requests can read the same order state and both apply a coupon; preserving invariants requires transactions, locking, or atomic conditional updates in the adapter/database.
- **Contract drift**: an adapter might omit saving `appliedCouponCode`, return the wrong date format, or handle `null` differently than the fake.
- **I/O failures**: timeouts, retries, network errors, database disconnects, and uncertain write outcomes need testing at appropriate boundaries.
- **System wiring**: the composition root might wire the wrong implementation even when the use case itself is correct.

For multi-record operations requiring atomicity, add a port such as `UnitOfWork` or design conditional save operations matching business semantics. Do not assume calling two separate repository methods automatically executes within a single transaction.

## 7. Distinguishing Fakes, Stubs, Mocks, and Behavioral Testing

- **Stub** returns predetermined data, such as `Coupons` returning a non-expired coupon.
- **Fake** has a simplified yet working implementation, such as `FakeOrders` storing entries in a `Map`.
- **Mock/spy** records important calls, useful when the contract requires side effects such as "must not save on error."

Do not replicate an entire ORM's behavior inside a fake or write expectations for every internal call the business logic does not care about. A resilient test prioritizes **business outcomes, state changes, and observable boundary effects**, allowing algorithms to be refactored without rewriting tests.

For example, asserting `saveCalls` equals 0 on error paths is meaningful because it guarantees "the order is not overwritten when the coupon is invalid." By contrast, asserting whether the repository was read before or after the clock usually binds tests to implementation details unless that order is part of the business contract.

## 8. Signs of Hard-to-Test Design and How to Improve

| Sign | Impact | How to improve |
| --- | --- | --- |
| Use case calls `new Date()`, random IDs, or reads environment variables itself | Tests cannot control time, IDs, or configuration | Inject `Clock`, `IdGenerator`, or normalized config via constructor |
| Entity or use case imports ORM, cloud SDKs, or web frameworks | Unit tests must load external dependencies | Invert dependencies through core-owned ports; move SDK code to adapters |
| Controller holds most business rules | Tests are tightly coupled to HTTP and error mapping | Extract entities/domain policies and use cases; keep controllers thin |
| Tests share a single database for every case | Slow, prone to data interference and run-order flakiness | Test business logic with fakes; reserve the database for integration tests |
| Deep multi-layer mocking enforcing exact internal calls | Code restructuring breaks tests even when behavior is right | Assert meaningful outputs, state, and effects at boundaries |
| Core depends on a runtime DI container | Hard to instantiate use cases standalone | Use plain constructors; leave wiring to the composition root |

### Self-check list

- Can domain policies be invoked with input data alone, without opening connections or building HTTP requests?
- Can use cases be instantiated with small fakes inside a test?
- Can time, IDs, and external data be controlled so identical inputs yield identical outputs?
- When switching databases or frameworks, do business policy tests remain intact?
- Are adapters and properties such as transactions, data mapping, and real connectivity tested at an appropriate separate level?

## 9. Conclusion

Clean Architecture improves testability by placing **business rules in inner rings** and forcing external details to depend on **boundaries defined by those inner rings**. Domain policies can be verified as pure functions; use cases can be instantiated with fake repositories and deterministic clocks. We verify core decisions rapidly without starting an HTTP server, database, or application framework.

True value comes from **assigning responsibilities correctly**: isolated business tests catch policy errors, while adapter and end-to-end tests verify interactions with real infrastructure. Together, these two groups keep a system both easy to change and reliable.
