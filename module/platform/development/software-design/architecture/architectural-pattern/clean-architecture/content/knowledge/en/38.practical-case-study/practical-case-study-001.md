# Designing an Ordering System from Business Requirements to a Dependency Diagram

## 1. Start from Requirements, Not from a Framework

Suppose we need to build an ordering feature for an online store. A customer selects products and quantities, and the system calculates the total based on current prices, reserves inventory, creates an order, and initiates payment.

The design goal is to keep the ordering policy independent of the HTTP framework, database, and payment provider. Clean Architecture helps define entities, use cases, ports, adapters, and the composition root; we will move from requirements to a dependency graph and then test the boundaries.

### Business Requirements

| ID | Requirement | Expected Outcome |
| --- | --- | --- |
| R1 | Customer submits a list of products and quantities | Server validates products and quantities |
| R2 | Prices are provided by the catalog system | Never trust prices or totals sent by the client |
| R3 | An order must have at least one line; quantity is a positive integer | Invalid data is rejected |
| R4 | All lines in an order use the same currency | Total amount has a consistent unit |
| R5 | Sufficient inventory must be reserved before confirming order creation | If stock is insufficient, no order is created |
| R6 | Product price and name are captured as a snapshot at order placement time | Order history does not change when the catalog is updated |
| R7 | A new order starts in `pending_payment` status | Only transitions to `confirmed` after payment succeeds |
| R8 | Client retries must not create multiple orders for the same request | Use an idempotency key and unique constraint |
| R9 | The system emits an `OrderPlaced` event after saving the order | Payment consumer processes asynchronously |

### Scope Assumptions

- The example uses a single database for orders, inventory reservation, and outbox so they can be committed within the same transaction.
- The payment provider is an external system and does not participate in the database transaction.
- Monetary amounts are stored in the currency's smallest unit (e.g., VND dong or USD cents), without using floating point.
- Tax, shipping, coupon, and refund policies are not in the first slice; they can be added later as separate policies/use cases.

These assumptions must be confirmed with the business before production implementation. They determine what a transaction can guarantee and what requires a distributed workflow.

## 2. Turn Requirements into Use Cases and Acceptance Criteria

The primary use case is **Place Order**. The actor is an authenticated customer. The input contains the customer ID from the security context, a list of product IDs/quantities, and an idempotency key. The client must not decide prices, payment status, or tenant/customer identity.

Happy path:

1. Check whether the idempotency key has already been used.
2. Fetch sellable product information from the catalog.
3. Create the order with a snapshot of name, unit price, quantity, and currency.
4. Within a transaction: reserve inventory, save the order, and write the outbox event.
5. Return the order ID along with `pending_payment` status.
6. A worker reads the outbox and initiates payment using the order's idempotency key.

Acceptance criteria:

- Any product does not exist or is not sellable → reject, do not reserve inventory.
- Quantity is 0, negative, or non-integer → reject.
- Insufficient inventory → no order and no `OrderPlaced` event.
- Success → order, reservation, and outbox record commit together.
- Same customer + idempotency key resubmitted → return the already created order, do not create a new one.
- Payment succeeds → order transitions from `pending_payment` to `confirmed`.
- Payment fails → order transitions to `payment_failed` and the reservation is released by the workflow.

## 3. Identify the Domain Model and Invariants

Core domain concepts:

- **Order:** the order, having a status and total amount.
- **OrderLine:** snapshot of the product, unit price, and quantity at placement time.
- **InventoryReservation:** the stock quantity reserved for an order.
- **OrderPlaced:** event notifying that an order has been created and is ready for payment processing.
- **Payment:** processing outcome with the payment provider.

Important invariants:

1. An `Order` has at least one `OrderLine`.
2. Quantity is a positive integer.
3. Unit price is a non-negative integer in minor units.
4. All lines share the same currency.
5. Total amount equals the sum of line totals, computed with integer arithmetic.
6. A new `Order` has status `pending_payment`.
7. Only a `pending_payment` order can transition to `confirmed` or `payment_failed`.
8. Product price and name are snapshotted; order history does not re-read the catalog.

Entity example:

~~~ts
// src/domain/order.ts
export type OrderStatus =
  | "pending_payment"
  | "confirmed"
  | "payment_failed";

export type OrderLineInput = Readonly<{
  productId: string;
  productName: string;
  unitPriceMinor: number;
  quantity: number;
  currency: string;
}>;

export type OrderLine = OrderLineInput & Readonly<{
  lineTotalMinor: number;
}>;

export class Order {
  private constructor(
    readonly id: string,
    readonly customerId: string,
    readonly idempotencyKey: string,
    readonly lines: readonly OrderLine[],
    readonly totalMinor: number,
    readonly currency: string,
    readonly createdAt: string,
    private currentStatus: OrderStatus,
  ) {}

  static place(input: {
    id: string;
    customerId: string;
    idempotencyKey: string;
    lines: readonly OrderLineInput[];
    createdAt: string;
  }): Order {
    if (input.lines.length === 0) {
      throw new Error("ORDER_REQUIRES_LINES");
    }

    const currency = input.lines[0].currency;
    if (!currency.trim()) {
      throw new Error("INVALID_CURRENCY");
    }
    const seenProducts = new Set<string>();
    let totalMinor = 0;

    const lines = input.lines.map(line => {
      if (!Number.isSafeInteger(line.quantity) || line.quantity <= 0) {
        throw new Error("INVALID_QUANTITY");
      }
      if (
        !Number.isSafeInteger(line.unitPriceMinor) ||
        line.unitPriceMinor < 0
      ) {
        throw new Error("INVALID_UNIT_PRICE");
      }
      if (line.currency !== currency) {
        throw new Error("MIXED_CURRENCY");
      }
      if (seenProducts.has(line.productId)) {
        throw new Error("DUPLICATE_PRODUCT_LINE");
      }
      seenProducts.add(line.productId);

      const lineTotalMinor = line.unitPriceMinor * line.quantity;
      if (!Number.isSafeInteger(lineTotalMinor)) {
        throw new Error("LINE_TOTAL_OVERFLOW");
      }
      totalMinor += lineTotalMinor;
      if (!Number.isSafeInteger(totalMinor)) {
        throw new Error("ORDER_TOTAL_OVERFLOW");
      }
      return { ...line, lineTotalMinor };
    });

    return new Order(
      input.id,
      input.customerId,
      input.idempotencyKey,
      lines,
      totalMinor,
      currency,
      input.createdAt,
      "pending_payment",
    );
  }

  get status(): OrderStatus {
    return this.currentStatus;
  }

  markConfirmed(): void {
    if (this.currentStatus !== "pending_payment") {
      throw new Error("ORDER_NOT_PENDING_PAYMENT");
    }
    this.currentStatus = "confirmed";
  }

  markPaymentFailed(): void {
    if (this.currentStatus !== "pending_payment") {
      throw new Error("ORDER_NOT_PENDING_PAYMENT");
    }
    this.currentStatus = "payment_failed";
  }
}
~~~

The entity computes the total from server-fetched prices and holds the snapshot. It knows nothing about catalog APIs, SQL, payment providers, or HTTP requests. The `place` factory creates a valid initial state; subsequent transitions are guarded by methods.

## 4. Define the Ports Needed by the Use Case

The application layer owns the abstractions because `PlaceOrder` needs these capabilities:

~~~ts
// src/application/ports/order-ports.ts
import type { Order } from "../../domain/order";

export type ProductSnapshot = Readonly<{
  id: string;
  name: string;
  unitPriceMinor: number;
  currency: string;
  sellable: boolean;
}>;

export type ReservationItem = Readonly<{
  productId: string;
  quantity: number;
}>;

export type OrderPlacedEvent = Readonly<{
  eventId: string;
  eventType: "OrderPlaced";
  orderId: string;
  customerId: string;
  totalMinor: number;
  currency: string;
  occurredAt: string;
}>;

export interface ProductCatalog {
  findForCheckout(productIds: readonly string[]): Promise<readonly ProductSnapshot[]>;
}

export interface Inventory {
  reserve(
    reservationId: string,
    items: readonly ReservationItem[],
  ): Promise<"reserved" | "unavailable">;
  release(reservationId: string): Promise<void>;
}

export interface OrderRepository {
  findById(id: string): Promise<Order | null>;
  findByIdempotencyKey(
    customerId: string,
    key: string,
  ): Promise<Order | null>;
  save(order: Order): Promise<void>;
}

// Adapter maps unique constraint violation to a stable application error.
export class IdempotencyConflictError extends Error {
  constructor() {
    super("IDEMPOTENCY_KEY_CONFLICT");
  }
}

export interface Outbox {
  append(event: OrderPlacedEvent): Promise<void>;
}

export interface UnitOfWork {
  execute<T>(work: () => Promise<T>): Promise<T>;
}

export interface IdGenerator {
  next(): string;
}

export interface Clock {
  now(): Date;
}

export interface PaymentGateway {
  authorize(input: {
    orderId: string;
    amountMinor: number;
    currency: string;
    idempotencyKey: string;
  }): Promise<"authorized" | "declined">;
}
~~~

`ProductCatalog` provides only the data needed for checkout; `Inventory` reserves stock; `OrderRepository` persists the aggregate; `Outbox` writes events; `UnitOfWork` coordinates the transaction. The ports do not import a SQL driver or provider SDK.

## 5. Write the PlaceOrder Use Case

The use case checks idempotency, fetches product snapshots, creates the entity, and coordinates the transaction:

~~~ts
// src/application/place-order.ts
import { Order } from "../domain/order";
import { IdempotencyConflictError } from "./ports/order-ports";
import type {
  Clock,
  IdGenerator,
  Inventory,
  OrderRepository,
  Outbox,
  ProductCatalog,
  UnitOfWork,
} from "./ports/order-ports";

export type PlaceOrderResult =
  | { kind: "placed"; orderId: string; totalMinor: number; currency: string }
  | { kind: "already_placed"; orderId: string }
  | { kind: "invalid_request" }
  | { kind: "invalid_product" }
  | { kind: "invalid_currency" }
  | { kind: "out_of_stock" };

export class PlaceOrder {
  constructor(
    private readonly catalog: ProductCatalog,
    private readonly inventory: Inventory,
    private readonly orders: OrderRepository,
    private readonly outbox: Outbox,
    private readonly unitOfWork: UnitOfWork,
    private readonly ids: IdGenerator,
    private readonly clock: Clock,
  ) {}

  async execute(input: {
    customerId: string;
    idempotencyKey: string;
    items: readonly { productId: string; quantity: number }[];
  }): Promise<PlaceOrderResult> {
    if (
      !input.customerId.trim() ||
      !input.idempotencyKey.trim() ||
      input.items.length === 0 ||
      input.items.some(item =>
        !item.productId.trim() ||
        !Number.isSafeInteger(item.quantity) ||
        item.quantity <= 0
      ) ||
      new Set(input.items.map(item => item.productId)).size !== input.items.length
    ) {
      return { kind: "invalid_request" };
    }

    const existing = await this.orders.findByIdempotencyKey(
      input.customerId,
      input.idempotencyKey,
    );
    if (existing) {
      return { kind: "already_placed", orderId: existing.id };
    }

    const productIds = [...new Set(input.items.map(item => item.productId))];
    const products = await this.catalog.findForCheckout(productIds);
    const byId = new Map(products.map(product => [product.id, product]));

    if (
      byId.size !== productIds.length ||
      input.items.some(item => {
        const product = byId.get(item.productId);
        return (
          !product ||
          !product.sellable ||
          !product.name.trim() ||
          !Number.isSafeInteger(product.unitPriceMinor) ||
          product.unitPriceMinor < 0
        );
      })
    ) {
      return { kind: "invalid_product" };
    }
    const currencies = new Set(
      input.items.map(item => byId.get(item.productId)!.currency),
    );
    if (currencies.size !== 1 || ![...currencies][0]?.trim()) {
      return { kind: "invalid_currency" };
    }

    const orderId = this.ids.next();
    const order = Order.place({
      id: orderId,
      customerId: input.customerId,
      idempotencyKey: input.idempotencyKey,
      createdAt: this.clock.now().toISOString(),
      lines: input.items.map(item => {
        const product = byId.get(item.productId)!;
        return {
          productId: product.id,
          productName: product.name,
          unitPriceMinor: product.unitPriceMinor,
          quantity: item.quantity,
          currency: product.currency,
        };
      }),
    });

    const event = {
      eventId: this.ids.next(),
      eventType: "OrderPlaced" as const,
      orderId,
      customerId: input.customerId,
      totalMinor: order.totalMinor,
      currency: order.currency,
      occurredAt: order.createdAt,
    };

    try {
      return await this.unitOfWork.execute<PlaceOrderResult>(async () => {
        const reservation = await this.inventory.reserve(
          order.id,
          order.lines.map(line => ({
            productId: line.productId,
            quantity: line.quantity,
          })),
        );
        if (reservation === "unavailable") {
          return { kind: "out_of_stock" };
        }

        await this.orders.save(order);
        await this.outbox.append(event);
        return {
          kind: "placed",
          orderId: order.id,
          totalMinor: order.totalMinor,
          currency: order.currency,
        };
      });
    } catch (error) {
      if (error instanceof IdempotencyConflictError) {
        const winner = await this.orders.findByIdempotencyKey(
          input.customerId,
          input.idempotencyKey,
        );
        if (winner) {
          return { kind: "already_placed", orderId: winner.id };
        }
      }
      throw error;
    }
  }
}
~~~

The use case does not accept prices from the client. If a product does not exist or is not sellable, no order is created. If inventory is insufficient, the use case does not save the order or outbox event. On success, the reservation, order, and outbox must share the same transaction under the database model assumed in this article.

### 5.1. Idempotency Requires Both an Application Check and a Constraint

Calling `findByIdempotencyKey` before creating an order handles normal retries. Two concurrent requests can still both read "not found". The database needs a unique constraint on `(customer_id, idempotency_key)`; the adapter maps the unique error to `IdempotencyConflictError`, the transaction rolls back the reservation and outbox, and then the use case reads back the winning order. Do not rely on the prior check to guarantee uniqueness. In a full implementation, store a request fingerprint alongside the idempotency key: the same key with a different payload must return a conflict, not silently return an order that does not match the new request. The code example omits the fingerprint to focus on the dependency flow.

### 5.2. Persistence Constraints Protect Concurrent Invariants

The schema needs a unique constraint for idempotency and a foreign key so order lines are never orphaned:

~~~sql
CREATE TABLE orders (
  id TEXT PRIMARY KEY,
  customer_id TEXT NOT NULL,
  idempotency_key TEXT NOT NULL,
  status TEXT NOT NULL,
  total_minor BIGINT NOT NULL CHECK (total_minor >= 0),
  currency TEXT NOT NULL,
  UNIQUE (customer_id, idempotency_key)
);

CREATE TABLE order_lines (
  order_id TEXT NOT NULL REFERENCES orders(id),
  product_id TEXT NOT NULL,
  product_name_snapshot TEXT NOT NULL,
  unit_price_minor BIGINT NOT NULL CHECK (unit_price_minor >= 0),
  quantity INTEGER NOT NULL CHECK (quantity > 0),
  line_total_minor BIGINT NOT NULL CHECK (line_total_minor >= 0),
  PRIMARY KEY (order_id, product_id)
);

CREATE TABLE outbox_events (
  event_id TEXT PRIMARY KEY,
  event_type TEXT NOT NULL,
  payload JSONB NOT NULL,
  occurred_at TIMESTAMPTZ NOT NULL,
  published_at TIMESTAMPTZ
);
~~~

For each SKU, the SQL adapter can reserve stock via a conditional update:

~~~sql
UPDATE inventory
SET available = available - $2
WHERE product_id = $1
  AND available >= $2;
~~~

The adapter must verify that each SKU updates exactly one row. If any row lacks sufficient stock, the entire reservation must be rolled back or reverted to a savepoint before returning `unavailable`; never leave a partial inventory reservation behind. When reserving multiple SKUs, process them in a consistent product ID order to reduce deadlock risk. Order, reservation, and outbox are committed in the same transaction.

This is mandatory semantics of the `Inventory.reserve` port: an `unavailable` result must leave no partial reservation behind. The SQL adapter can check/lock all SKUs before updating, or use a savepoint to undo partial updates. The outbox publisher only reads committed events; never send a message before the transaction completes.

## 6. Adapters and Composition Root

Concrete adapters implement the ports:

| Port | Example Adapter | Responsibility |
| --- | --- | --- |
| `ProductCatalog` | `SqlProductCatalog` or `HttpProductCatalog` | Fetch price/name snapshots and sellable status |
| `Inventory` | `SqlInventory` | Reserve stock quantities within the transaction |
| `OrderRepository` | `SqlOrderRepository` | Persist aggregate, look up idempotency key |
| `Outbox` | `SqlOutbox` | Write event in the same transaction |
| `UnitOfWork` | `SqlUnitOfWork` | Begin/commit/rollback transaction |
| `PaymentGateway` | `HttpPaymentGateway` | Call provider in worker after commit |
| `IdGenerator`/`Clock` | `UuidGenerator`/`SystemClock` | Provide IDs and timestamps |

The composition root is the single place that wires the implementations:

~~~ts
// src/bootstrap/create-place-order.ts
export function createPlaceOrder(pool: SqlPool) {
  const transactionContext = new SqlTransactionContext(pool);

  // Adapters share the transaction context to participate in the same transaction.
  const unitOfWork = new SqlUnitOfWork(transactionContext);
  const orders = new SqlOrderRepository(transactionContext);
  const inventory = new SqlInventory(transactionContext);
  const outbox = new SqlOutbox(transactionContext);
  const catalog = new SqlProductCatalog(pool);

  return new PlaceOrder(
    catalog,
    inventory,
    orders,
    outbox,
    unitOfWork,
    new UuidGenerator(),
    new SystemClock(),
  );
}
~~~

`SqlTransactionContext` is an infrastructure abstraction so adapters obtain the exact connection belonging to the current transaction. If each adapter opens its own connection, calling them inside the `UnitOfWork` callback will not guarantee atomicity. The catalog in this example is read before the transaction; if prices must be locked or re-verified at commit time, add a quote/version and check the version inside the transaction.

## 7. Dependency Diagram and Runtime Flow

### 7.1. Dependency Graph

~~~mermaid
flowchart TB
  subgraph Outer["Frameworks, drivers, and adapters"]
    HTTP["HTTP Controller"]
    SQL["SQL adapters"]
    OUTBOX["SQL outbox adapter"]
    MSG["Payment message handler"]
    PAY["Payment HTTP adapter"]
    ROOT["Composition root"]
  end
  subgraph Inner["Application and domain"]
    UC["PlaceOrder use case"]
    PORTS["Ports: Catalog, Inventory,<br/>OrderRepository, Outbox, UnitOfWork"]
    PAYMENTUC["ProcessPayment use case"]
    PAYMENTPORT["PaymentGateway port"]
    ENTITY["Order entity"]
  end
  HTTP --> UC
  UC --> PORTS
  UC --> ENTITY
  SQL --> PORTS
  OUTBOX --> PORTS
  MSG --> PAYMENTUC
  PAYMENTUC --> PORTS
  PAYMENTUC --> PAYMENTPORT
  PAY --> PAYMENTPORT
  ROOT --> HTTP
  ROOT --> SQL
  ROOT --> OUTBOX
  ROOT --> MSG
  ROOT --> PAY
  ROOT --> UC
  ROOT --> PAYMENTUC
~~~

Arrows represent source dependency direction: adapters depend on inner ports; use cases depend on ports and entities; the composition root knows the concrete implementations for wiring. The message handler is an inbound adapter calling `ProcessPayment`; the payment HTTP adapter implements the `PaymentGateway` port. The payment adapter must not be imported into the `Order` entity.

### 7.2. Runtime Flow

~~~mermaid
sequenceDiagram
  actor Customer
  participant API as HTTP adapter
  participant UC as PlaceOrder
  participant CAT as ProductCatalog
  participant INV as Inventory
  participant DB as UnitOfWork + SQL
  participant OB as Outbox publisher
  participant PAY as Payment worker
  Customer->>API: POST /orders
  API->>UC: execute(customer, items, idempotencyKey)
  UC->>CAT: findForCheckout(productIds)
  CAT-->>UC: Product snapshots
  UC->>DB: begin transaction
  UC->>INV: reserve(orderId, items)
  UC->>DB: save order + append outbox
  DB-->>UC: commit
  UC-->>API: placed(orderId)
  API-->>Customer: 202 pending_payment
  OB->>PAY: OrderPlaced
  PAY->>PAY: authorize payment (idempotency key)
~~~

The runtime diagram shows execution order; the dependency graph shows which modules may import which. Never use one diagram as a substitute for the other.

## 8. Payment Handling and Failure Boundary

A database transaction cannot be atomic with an external payment provider. Never hold a SQL transaction open while waiting on an HTTP payment API.

Recommended workflow:

1. `PlaceOrder` commits the `pending_payment` order, inventory reservation, and `OrderPlaced` outbox event.
2. The publisher delivers the event; it may retry, so the consumer must be idempotent by event ID/order ID.
3. The payment worker calls the provider with an order-stable idempotency key.
4. On success, the worker updates the order to `confirmed` and records a `PaymentAuthorized` event.
5. On failure, the worker updates the order to `payment_failed`, releases the reservation, and records a `PaymentFailed` event.
6. If the provider times out with an unknown outcome, the worker queries status using the idempotency key before retrying.

This is a **saga/workflow** with compensating steps, not a single distributed transaction. If inventory is a separate service/database, the reserve step also becomes a remote operation requiring a reservation token, timeout policy, retry, and compensating release. Never assume SQL rollback can undo side effects that already occurred in another system.

## 9. Testing at Each Boundary

### 9.1. Domain Test: Totals and Invariants

~~~ts
// test/order.test.ts
import { describe, expect, it } from "vitest";
import { Order } from "../src/domain/order";

describe("Order.place", () => {
  it("computes total from server-provided price snapshot", () => {
    const order = Order.place({
      id: "order-1",
      customerId: "customer-1",
      idempotencyKey: "checkout-1",
      createdAt: "2026-12-10T09:00:00.000Z",
      lines: [
        {
          productId: "book-1",
          productName: "Architecture Book",
          unitPriceMinor: 12000,
          quantity: 2,
          currency: "VND",
        },
      ],
    });

    expect(order.totalMinor).toBe(24000);
    expect(order.status).toBe("pending_payment");
    expect(order.lines[0].lineTotalMinor).toBe(24000);
  });

  it("rejects non-positive quantity", () => {
    expect(() => Order.place({
      id: "order-1",
      customerId: "customer-1",
      idempotencyKey: "checkout-1",
      createdAt: "2026-12-10T09:00:00.000Z",
      lines: [{
        productId: "book-1",
        productName: "Architecture Book",
        unitPriceMinor: 12000,
        quantity: 0,
        currency: "VND",
      }],
    })).toThrow("INVALID_QUANTITY");
  });

  it("rejects lines with mixed currencies", () => {
    expect(() => Order.place({
      id: "order-1",
      customerId: "customer-1",
      idempotencyKey: "checkout-1",
      createdAt: "2026-12-10T09:00:00.000Z",
      lines: [
        {
          productId: "book-1",
          productName: "Book",
          unitPriceMinor: 1000,
          quantity: 1,
          currency: "VND",
        },
        {
          productId: "course-1",
          productName: "Course",
          unitPriceMinor: 2000,
          quantity: 1,
          currency: "USD",
        },
      ],
    })).toThrow("MIXED_CURRENCY");
  });
});
~~~

### 9.2. Use Case Test: Out of Stock Does Not Create an Order

~~~ts
// test/place-order.test.ts
import { describe, expect, it, vi } from "vitest";
import { Order } from "../src/domain/order";
import { PlaceOrder } from "../src/application/place-order";

describe("PlaceOrder", () => {
  it("reserves stock, saves order, and appends OrderPlaced in the use case", async () => {
    const save = vi.fn(async () => {});
    const append = vi.fn(async () => {});
    const reserve = vi.fn(async () => "reserved" as const);
    const next = vi.fn()
      .mockReturnValueOnce("order-1")
      .mockReturnValueOnce("event-1");
    const useCase = new PlaceOrder(
      {
        async findForCheckout() {
          return [{
            id: "book-1",
            name: "Architecture Book",
            unitPriceMinor: 12000,
            currency: "VND",
            sellable: true,
          }];
        },
      },
      { reserve, async release() {} },
      {
        async findById() { return null; },
        async findByIdempotencyKey() { return null; },
        save,
      },
      { append },
      { async execute(work) { return work(); } },
      { next },
      { now: () => new Date("2026-12-10T09:00:00.000Z") },
    );

    await expect(useCase.execute({
      customerId: "customer-1",
      idempotencyKey: "checkout-1",
      items: [{ productId: "book-1", quantity: 2 }],
    })).resolves.toEqual({
      kind: "placed",
      orderId: "order-1",
      totalMinor: 24000,
      currency: "VND",
    });

    expect(reserve).toHaveBeenCalledWith("order-1", [
      { productId: "book-1", quantity: 2 },
    ]);
    expect(save).toHaveBeenCalledOnce();
    expect(append).toHaveBeenCalledWith(expect.objectContaining({
      eventId: "event-1",
      eventType: "OrderPlaced",
      orderId: "order-1",
      totalMinor: 24000,
      currency: "VND",
    }));
  });

  it("does not save order or outbox when inventory is insufficient", async () => {
    const save = vi.fn(async () => {});
    const append = vi.fn(async () => {});
    const reserve = vi.fn(async () => "unavailable" as const);
    const useCase = new PlaceOrder(
      {
        async findForCheckout() {
          return [{
            id: "book-1",
            name: "Architecture Book",
            unitPriceMinor: 12000,
            currency: "VND",
            sellable: true,
          }];
        },
      },
      { reserve, async release() {} },
      {
        async findById() { return null; },
        async findByIdempotencyKey() { return null; },
        save,
      },
      { append },
      { async execute(work) { return work(); } },
      { next: (() => {
        let count = 0;
        return () => count++ === 0 ? "order-generated" : "event-generated";
      })() },
      { now: () => new Date("2026-12-10T09:00:00.000Z") },
    );

    await expect(useCase.execute({
      customerId: "customer-1",
      idempotencyKey: "checkout-1",
      items: [{ productId: "book-1", quantity: 2 }],
    })).resolves.toEqual({ kind: "out_of_stock" });

    expect(reserve).toHaveBeenCalledOnce();
    expect(save).not.toHaveBeenCalled();
    expect(append).not.toHaveBeenCalled();
  });

  it("returns existing order when client retries with the same idempotency key", async () => {
    const existingOrder = Order.place({
      id: "order-existing",
      customerId: "customer-1",
      idempotencyKey: "checkout-1",
      createdAt: "2026-12-10T08:00:00.000Z",
      lines: [{
        productId: "book-1",
        productName: "Architecture Book",
        unitPriceMinor: 12000,
        quantity: 2,
        currency: "VND",
      }],
    });
    const save = vi.fn();
    const append = vi.fn();
    const useCase = new PlaceOrder(
      { async findForCheckout() { throw new Error("must not load catalog"); } },
      {
        async reserve() { throw new Error("must not reserve"); },
        async release() {},
      },
      {
        async findById() { return null; },
        async findByIdempotencyKey() {
          return existingOrder;
        },
        save,
      },
      { append },
      { async execute(work) { return work(); } },
      { next: () => "unused" },
      { now: () => new Date("2026-12-10T09:00:00.000Z") },
    );

    await expect(useCase.execute({
      customerId: "customer-1",
      idempotencyKey: "checkout-1",
      items: [{ productId: "book-1", quantity: 2 }],
    })).resolves.toEqual({
      kind: "already_placed",
      orderId: "order-existing",
    });
    expect(save).not.toHaveBeenCalled();
    expect(append).not.toHaveBeenCalled();
  });
});
~~~

The fake `UnitOfWork` in unit tests simply runs the callback. It does not prove real transaction rollback; atomicity must be verified with database integration tests.

### 9.3. Required Integration Tests

With a real test database, verify at minimum:

1. Successful reservation, order, and outbox commit together.
2. Insufficient inventory results in no order/outbox.
3. Outbox insert failure rolls back both the order and the reservation.
4. Two concurrent requests buying the last unit of stock: only one request succeeds.
5. Unique constraint prevents two orders for the same customer/idempotency key.
6. Consumer receiving the same `OrderPlaced` event again does not create two payments.

Conceptual concurrency test example:

~~~ts
it("only one checkout reserves the last unit of stock", async () => {
  await seedInventory({ productId: "book-1", available: 1 });

  const results = await Promise.all([
    app.placeOrder.execute(checkoutInput("customer-a", "key-a")),
    app.placeOrder.execute(checkoutInput("customer-b", "key-b")),
  ]);

  expect(results.filter(result => result.kind === "placed")).toHaveLength(1);
  expect(results.filter(result => result.kind === "out_of_stock")).toHaveLength(1);
  expect(await database.availableStock("book-1")).toBe(0);
});
~~~

This test must run against a real database/transaction adapter to verify atomic reservation; two mocks returning the same value do not prove concurrency safety.

## 10. Architectural Decision Table

| Decision | Rationale | Risk If Placed Wrongly |
| --- | --- | --- |
| `Order` computes total and guards state transitions | These are order invariants | Total or status modified arbitrarily |
| `PlaceOrder` coordinates catalog, inventory, order, and outbox | This is the actor's workflow | Controllers/other services duplicate logic |
| Ports live in application | Use case owns its capability needs | Core imports database SDK |
| SQL adapters implement repository/inventory/outbox | Persistence details stay in outer ring | Hard to swap database, hard to test |
| Composition root wires adapters | Concrete dependencies centralized in one place | Scattered wiring and coupling |
| Outbox shares the same transaction | No lost events once the order is committed | Order exists but payment workflow never triggers |
| Payment runs asynchronously | Provider does not sit inside SQL transaction | Holding locks too long or assuming cross-system atomicity |

## 11. Practical Implementation Sequence

1. Finalize acceptance criteria, order statuses, and pricing/inventory policies.
2. Write the domain model and unit tests for invariants.
3. Define `PlaceOrder` input/output and application ports.
4. Write the use case with fake adapters and test success/failure branches.
5. Design the schema, unique constraints, transactions, and outbox.
6. Implement SQL adapters and integration tests for atomicity/concurrency.
7. Implement the HTTP adapter and map results to status codes.
8. Wire dependencies in the composition root.
9. Add the outbox publisher, payment worker, retry, and idempotency.
10. Add architecture tests to protect dependency direction.

### Review Checklist

- Are business requirements and acceptance criteria testable?
- Are prices and customer identity sourced from trusted origins?
- Does `Order` enforce quantity, currency, total, and state transitions?
- Does the use case depend on ports rather than adapters?
- Do inventory/order/outbox share a transaction per the deployment assumption?
- Does idempotency have a unique constraint protecting against race conditions?
- Is the payment provider handled outside the database transaction?
- Are retry, idempotency, and compensation in place for the async workflow?
- Are there unit, use case, integration, and concurrency tests?
- Does the dependency graph point inward toward domain/application?

## 12. Applied Exercises

**Scenario A — Add discount codes:** A code has a usage limit and an expiration date. Identify what belongs in value objects/domain policies, what ports need to be added, and how to prevent two checkouts from both consuming the last use.

**Scenario B — Inventory as a separate service:** No longer sharing a database with `Order`. Describe the reservation token, timeouts, retries, and compensation when saving the order fails.

**Scenario C — Swap payment provider:** Point out which modules must change and which parts of domain/use case can remain unchanged.

**Hints:** (A) a policy evaluating coupon eligibility; a coupon repository/usage port and atomic reservation or constraint guarding the final use; (B) inventory reserve/release becomes a saga step with a token and idempotency; (C) replace the `PaymentGateway` adapter and composition-root wiring, keeping the `Order` domain and application workflow unchanged if the contract stays the same.

## 13. Conclusion

Designing an ordering system with Clean Architecture starts from requirements and invariants: `Order` protects totals and status; `PlaceOrder` coordinates catalog, inventory, repository, and outbox; ports belong to application; adapters implement SQL, HTTP, and message brokers; the composition root wires concrete implementations.

The dependency graph must point inward toward domain/application, while the runtime workflow must explicitly handle transactions, idempotency, retries, and side effects. Domain/use case tests verify rules; integration and concurrency tests verify that the database enforces invariants. When these boundaries are clear, you can swap the database or payment provider without rewriting ordering policy.
