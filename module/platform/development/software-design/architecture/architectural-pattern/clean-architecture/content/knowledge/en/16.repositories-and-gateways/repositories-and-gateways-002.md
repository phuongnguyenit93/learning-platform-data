# Defining Contracts Around Use Case or Domain Needs Instead of Database Tables

In Clean Architecture, **Repositories** and **Gateways** are typically **output ports** needed by application or domain policies to interact with data, external services, and technical mechanisms. The key is not naming an interface `IRepository` or giving it all four CRUD methods. The key is: **what capability does the use case or domain need to achieve its business goal, and what guarantees must that capability uphold?**

Suppose a customer wants to **change the delivery address before an order is packed**. A design starting from the `orders` table might create `OrderTableRepository.update({ id, address_line1, status, ... })` and let the controller modify columns directly. The system looks compact when first written, but rules like "only editable before packing", "customers may only edit their own orders", and "do not overwrite concurrent changes" easily scatter across HTTP controllers, SQL queries, and services.

A design starting from the **`ChangeDeliveryAddress` use case** asks different questions: it needs to load an order object in a valid state, execute **the address-change behavior** on the domain model, and persist the change **with version control**. The repository contract might be `getById(orderId)` and `saveAddressIfVersionMatches(order, expectedVersion)`, without exposing how tables are stored. For listing orders on a screen, a separate **read/query port** can return a lighter projection without having to construct full aggregates. For a shipping-fee calculation service, a **gateway** can offer `quoteDelivery(...)` without revealing the carrier's SDK.

This lesson belongs to the **Repositories and Gateways** chapter of the Clean Architecture module, guiding how to derive contracts from **actor goals, domain rules, consistency conditions, and failure cases**. Learners apply the **Dependency Rule** to separate entities, use cases, output ports, persistence adapters, external-service gateways, and the composition root; thereby refactoring a database-coupled system into one that is easier to change and test.

## 1. Common Mistake: Designing Repositories by Looking at Tables

A common approach is to look at the schema first:

```text
orders
  id
  customer_id
  status
  address_line1
  city
  postal_code
  country_code
  version

order_items
  order_id
  product_id
  quantity
  price_cents

customers
  id
  display_name
```

And then create a generic interface:

```typescript
// Anti-example: exposes storage vocabulary
interface TableRepository<T> {
  findAll(where: Record<string, unknown>): Promise<T[]>;
  findById(id: string): Promise<T | null>;
  insert(row: T): Promise<void>;
  update(id: string, fields: Partial<T>): Promise<void>;
  delete(id: string): Promise<void>;
}
```

With `OrderRow`, the controller can call:

```typescript
await orderTable.update(orderId, {
  address_line1: req.body.address,
  status: "PACKING"
});
```

This snippet lets the caller both **change the address** and **alter the packing status**, describing no business intent whatsoever. It also grants inner code permission to update any column of the table without going through entity behavior and invariants.

The problem is not CRUD itself: many simple internal applications have legitimate CRUD. The problem arises when **the interface that policies depend on merely mirrors the schema instead of the outcomes the use case needs**.

| Table-driven design | Risk | Use-case/domain-driven design |
| --- | --- | --- |
| `update(table, id, fields)` | Caller can change status illegally | `order.changeDeliveryAddress()` followed by guarded persistence |
| `findAll({ where: ... })` | Leaks query language, hard to swap DB, hard to control access | `listForCustomer(customerId, page)` |
| `save(OrderOrmEntity)` | Domain depends on ORM, lazy loading, annotations | Port accepts domain aggregate or meaningful command |
| `deleteById()` | Fails to distinguish physical delete, cancel, or archive | `CancelOrder` or `ArchiveOrder` per policy |
| `getOrdersJoinCustomers()` | SQL query dictates contract shape | `OrderOverviewReader.listForCustomer()` |
| `getConnection()/transaction` | Use case controls DB mechanics | Port describes required **consistency boundary** |
| `PrismaWhereInput` as parameter | ORM schema becomes the application API | Filter/sort/pagination defined by application |

**Simply having `findById` or `save` is not "wrong Clean Architecture".** If the domain needs to load and save an aggregate, `getById(orderId)` and `save(order)` can be completely reasonable names. What matters is whether **their objects, semantics, and postconditions** come from inner needs.

## 2. Starting from the Actor's Goal, Not the Table Count

A practical method starts from a business statement:

> "A customer wants to change the delivery address of an order that has not entered packing; the system must confirm they own the order, the address has a valid format, and the change does not overwrite a newer order state."

From that, derive:

| Question | Answer for the example |
| --- | --- |
| Actor | Authenticated customer |
| Goal | Change delivery address |
| Use case | `ChangeDeliveryAddress` |
| Domain object | `Order` and value object `DeliveryAddress` |
| Preconditions | Order belongs to customer and is still in `PLACED` |
| Postconditions | New address is saved, order version increments |
| Concurrency risk | Warehouse starts packing at the same time customer changes address |
| Storage capability needed | Load order + version; save address **only when** version and status still qualify |
| Meaningful outcomes | Changed, unchanged due to identical address, not found/masked access, not allowed, version conflict |
| Operational failures to distinguish | Confirmed not committed, unverified commit outcome |

If a team only asks "what columns does the `orders` table have?", they will not uncover all of this information on their own.

### Sequence for Deriving Output Ports

1. **Name the use case after the goal:** `ChangeDeliveryAddress`.
2. **Write success and failure scenarios:** before packing, after packing, not owned, concurrent change.
3. **Identify domain behavior:** `Order.changeDeliveryAddress(newAddress)`.
4. **List information needed to read:** order, status, owning customer, current address, version.
5. **List side effects to write:** new address and version, in a conditional update.
6. **Define the port contract:** data, errors, consistency level, meaning of "save succeeded".
7. **Choose the adapter last:** SQL, document store, or external API must prove it satisfies the port.

This is **inside-out design**: policy defines the needs; the database is one way to supply them.

## 3. Repository, Gateway, and Query Port: Different in Meaning

These three terms are often used interchangeably; what matters is responsibility rather than class suffixes.

| Concept | Typical need | Example | Expected outcome |
| --- | --- | --- | --- |
| **Aggregate Repository** | Load/persist entities or aggregates to execute domain behavior | `OrderRepository.getById()`, `saveAddressIfVersionMatches()` | Domain state and consistency guarantees |
| **Read/query port** | Serve viewing/lookup goals without constructing full aggregates | `OrderOverviewReader.listForCustomer()` | Paginated projection/read model |
| **External gateway** | Communicate with a service providing capabilities outside internal business flow | `DeliveryQuoteGateway.quote()` | Price/availability translated into application contract |
| **Notification gateway** | Send notifications under an explicit contract | `DeliveryNotificationPort.enqueueAddressChanged()` | Clarity on whether queued, sent, or delivered |
| **Clock/ID generator port** | Provide non-deterministic mechanisms | `Clock.now()`, `IdGenerator.next()` | Technology-neutral data types |

A repository usually gives the impression of an "aggregate collection" in domain language; a gateway is broader and may call HTTP, queues, files, or external software. **You do not necessarily need one repository per table**, nor are you **forced to create a separate interface per use case**. Reasonable scope is determined by **meaningful behavioral contracts and genuine reuse**.

### 3.1. Aggregate Boundaries Do Not Equal Database Table Boundaries

An `Order` in the domain may contain a list of `OrderLine` items and a `DeliveryAddress`. When persisting, an adapter may use one `orders` table, multiple tables, a JSON document, or an event store. The port lets the use case work with **the order in a domain sense**, rather than returning three tables for the caller to assemble and decide state itself.

Conversely, a "last 100 orders" screen does not need to build 100 aggregates with full line items just to extract ID, total amount, and status. Using a **projection port** usually moves less data and couples less to aggregate structure.

### 3.2. A Gateway Is Not Necessarily a "Repository That Calls HTTP"

Suppose the business needs to estimate shipping fees. An interface like:

```typescript
export interface DeliveryQuoteGateway {
  quote(input: {
    destination: DeliveryAddress;
    totalWeightGrams: number;
  }): Promise<
    | { kind: "QUOTED"; amountMinorUnits: bigint; currency: string }
    | { kind: "DESTINATION_NOT_SUPPORTED" }
    | { kind: "QUOTE_UNAVAILABLE" }
  >;
}
```

This contract speaks about **the capability to obtain a quote**, not `POST /pricing/v2/estimate`, token headers, or partner SDK names. The outer adapter is responsible for translating carrier DTOs and errors into `QUOTED`/`DESTINATION_NOT_SUPPORTED`/`QUOTE_UNAVAILABLE`.

**Do not arbitrarily equate `QUOTE_UNAVAILABLE` with a fee of 0.** A business decision that needs a quote cannot treat a network error as free shipping. Any fallback pricing policy, if one exists, must be explicitly designed inside.

## 4. The Dependency Rule Decides Who Owns the Contract

```mermaid
flowchart LR
    HTTP["HTTP Controller"] --> Input["ChangeDeliveryAddress input boundary"]
    UC["ChangeDeliveryAddress use case"] --> Domain["Order / DeliveryAddress (domain)"]
    UC --> Port["OrderRepository output port"]
    UC --> Input
    SQL["SqlOrderRepository adapter"] --> Port
    SQL --> Domain
    SQL --> Driver["SQL driver / DB"]
    Root["Composition root"] --> HTTP
    Root --> UC
    Root --> SQL
```

The diagram shows **source-code dependencies** between blocks (aside from edges toward the driver indicating usage details in the outer ring):

- **Input boundary** belongs to application, used by the controller and implemented by the use case.
- **Output port** is defined by the inner layers according to their needs. The use case imports the port; the SQL adapter also imports the port to implement it.
- Domain `Order` does not import HTTP, ORM, SQL adapter, or `OrderRow`.
- **Composition root** knows concrete adapters to inject implementations via ports into the use case.

At runtime, the use case **calls methods** on the SQL adapter object passed into its constructor. At compile time, however, the use case **only knows the interface**, importing no SQL module. This is the difference between **runtime call flow** and **source-code dependency direction**.

If a domain service needs a repository directly as a domain dependency, the contract can be owned in an appropriate domain layer. If an application interactor is the only party needing read/write capability, placing the port in the application layer is a straightforward choice. **The rule is not "every repository interface must sit in one fixed folder", but that policy must not depend on outer implementations.**

### Example of Wrong Dependency Direction

```typescript
// application/ChangeDeliveryAddress.ts — DO NOT DO THIS
import { PrismaClient } from "@prisma/client";

class ChangeDeliveryAddress {
  constructor(private readonly prisma: PrismaClient) {}

  async execute(orderId: string, newAddress: string) {
    await this.prisma.orders.update({
      where: { id: orderId },
      data: { address_line1: newAddress }
    });
  }
}
```

This class cannot enforce the "only edit before packing" rule via an entity if it updates columns directly; validation logic and write mechanics are mixed into the use case. Changing the ORM or schema forces application code changes. **The fix is to clarify behavior and ports**, not to wrap `PrismaClient` in an interface with identical Prisma method names.

## 5. Example Business Specification: Changing Delivery Address

Set assumptions **for this lesson only**:

**R1.** A customer may only change the address of their own order; if not owned, the API may return the same result as "not found" to avoid revealing someone else's order.

**R2.** Only orders with status `PLACED` can change address. Once an order moves to `PACKING`, `SHIPPED`, or `CANCELLED`, the use case rejects it.

**R3.** An address has `line1`, `city`, and a two-letter country code; `postalCode` may be empty depending on local rules. The example only illustrates structural validation, **not real-world deliverability verification**.

**R4.** If the new address equals the current address, the use case returns `ADDRESS_UNCHANGED` and performs no new write. This applies only when the client-provided version still matches.

**R5.** The client sends **expectedVersion** obtained from a prior order view. If changes occurred between viewing and writing, do not silently overwrite; return `VERSION_CONFLICT`.

**R6.** On success, the address is updated and the version increments in one **atomic** write operation. When the use case returns `ADDRESS_CHANGED`, the commit has been verified.

**R7.** If the response is lost around commit time, the system **may not know** whether the change was persisted. An `OUTCOME_UNKNOWN` error differs from a `VERSION_CONFLICT` where no write occurred for the call in question.

Rules R1–R7 suffice to deduce what the repository must provide. **No data table is assumed as the starting premise of the design.**

### 5.1. Outcome Table from the Use Case Perspective

| Scenario | Application outcome | Is a new address written? |
| --- | --- | --- |
| Order missing or not owned by actor | `ORDER_NOT_FOUND` | No |
| Client sends stale version | `VERSION_CONFLICT` | Not by this call |
| Status is not `PLACED` | `ADDRESS_CHANGE_NOT_ALLOWED` | No |
| New address equals old and version matches | `ADDRESS_UNCHANGED` | No |
| Write succeeds with matching version | `ADDRESS_CHANGED` with new version | Yes, committed |
| Transaction rollback confirmed | `TEMPORARILY_UNAVAILABLE` | Not by this call |
| Connection lost after write request may have committed | `OUTCOME_UNKNOWN` | Cannot conclude yet |

**A subtle point:** after `OUTCOME_UNKNOWN`, reading back the new address **does not always prove** that this specific call committed if other users/flows could modify the same data. When proving **per-command outcomes** is required, design request IDs, idempotency, and an outcome ledger rather than relying solely on comparing addresses.

## 6. Domain Model: Address-Change Behavior, Not Column Updates

The TypeScript examples below separate files using comments. All code is **framework-independent instructional code**, not a complete production application.

### 6.1. Value Object `DeliveryAddress`

```typescript
// domain/orders/DeliveryAddress.ts
export type DeliveryAddressInput = Readonly<{
  line1: string;
  city: string;
  postalCode: string;
  countryCode: string;
}>;

export class InvalidDeliveryAddress extends Error {
  constructor() {
    super("INVALID_DELIVERY_ADDRESS");
    this.name = "InvalidDeliveryAddress";
  }
}

export class DeliveryAddress {
  private constructor(
    public readonly line1: string,
    public readonly city: string,
    public readonly postalCode: string,
    public readonly countryCode: string
  ) {}

  static create(input: DeliveryAddressInput): DeliveryAddress {
    if (typeof input?.line1 !== "string" ||
        typeof input?.city !== "string" ||
        typeof input?.postalCode !== "string" ||
        typeof input?.countryCode !== "string") {
      throw new InvalidDeliveryAddress();
    }

    const line1 = input.line1.trim();
    const city = input.city.trim();
    const postalCode = input.postalCode.trim();
    const countryCode = input.countryCode.trim().toUpperCase();

    if (!line1 || !city || !/^[A-Z]{2}$/.test(countryCode)) {
      throw new InvalidDeliveryAddress();
    }

    return new DeliveryAddress(
      line1, city, postalCode, countryCode
    );
  }

  equals(other: DeliveryAddress): boolean {
    return this.line1 === other.line1 &&
      this.city === other.city &&
      this.postalCode === other.postalCode &&
      this.countryCode === other.countryCode;
  }
}
```

This value object has no setters; changing an address creates a new value. Checking "two-letter country code" is only **structural validation**, not confirming a real country code or shipping coverage. If shipping-zone checks are needed, the use case can coordinate a domain policy with a dedicated output gateway.

### 6.2. Entity `Order` Holds the Address-Change Eligibility Rule

```typescript
// domain/orders/Order.ts
import {
  DeliveryAddress,
  type DeliveryAddressInput
} from "./DeliveryAddress";

export type OrderStatus =
  | "PLACED"
  | "PACKING"
  | "SHIPPED"
  | "CANCELLED";

export type OrderState = Readonly<{
  id: string;
  customerId: string;
  status: OrderStatus;
  address: DeliveryAddressInput;
}>;

export type AddressChangeOutcome =
  | "CHANGED"
  | "UNCHANGED"
  | "NOT_ALLOWED";

export class Order {
  private constructor(
    public readonly id: string,
    public readonly customerId: string,
    private currentStatus: OrderStatus,
    private currentAddress: DeliveryAddress
  ) {}

  static rehydrate(state: OrderState): Order {
    if (!state.id?.trim() || !state.customerId?.trim()) {
      throw new Error("INVALID_ORDER_IDENTIFIERS");
    }
    if (!["PLACED", "PACKING", "SHIPPED", "CANCELLED"]
          .includes(state.status)) {
      throw new Error("INVALID_ORDER_STATUS");
    }
    return new Order(
      state.id,
      state.customerId,
      state.status,
      DeliveryAddress.create(state.address)
    );
  }

  get status(): OrderStatus {
    return this.currentStatus;
  }

  get deliveryAddress(): DeliveryAddress {
    return this.currentAddress;
  }

  changeDeliveryAddress(
    next: DeliveryAddress
  ): AddressChangeOutcome {
    if (this.currentStatus !== "PLACED") {
      return "NOT_ALLOWED";
    }
    if (this.currentAddress.equals(next)) {
      return "UNCHANGED";
    }
    this.currentAddress = next;
    return "CHANGED";
  }

  toState(): OrderState {
    return {
      id: this.id,
      customerId: this.customerId,
      status: this.currentStatus,
      address: {
        line1: this.currentAddress.line1,
        city: this.currentAddress.city,
        postalCode: this.currentAddress.postalCode,
        countryCode: this.currentAddress.countryCode
      }
    };
  }
}
```

`changeDeliveryAddress()` checks the **order status invariant** and knows nothing about column `address_line1`, ORMs, or HTTP. `toState()` here is a **pure domain representation** for reconstitution/testing; it carries no `@Column` or `OrderRow`. Adapters can use accessors/`toState` for mapping, while the domain never imports the mapper.

Checking **customer ownership** can sit in the use case/authorization policy because it concerns the **calling actor**. The entity guards behavior within its own state. If the domain requires ownership as a direct invariant, that rule can also be placed in a domain policy; the key is **never leaving the rule accidentally in a controller or SQL query**.

## 7. Output Port: Expressing Needs from the Use Case

### 7.1. Repository Interface with Domain Semantics

```typescript
// application/orders/OrderRepository.ts
import type { Order } from "../../domain/orders/Order";

export type LoadedOrder = Readonly<{
  order: Order;
  version: number;
}>;

export type SaveAddressOutcome =
  | { kind: "SAVED"; newVersion: number }
  | { kind: "VERSION_CONFLICT" }
  | { kind: "ORDER_NOT_FOUND" };

export type OrderWriteFailureCode =
  | "NOT_COMMITTED"
  | "OUTCOME_UNKNOWN";

export class OrderWriteFailure extends Error {
  constructor(public readonly code: OrderWriteFailureCode) {
    super(code);
    this.name = "OrderWriteFailure";
  }
}

export interface OrderRepository {
  // Load aggregate and version for guarded updates.
  getById(orderId: string): Promise<LoadedOrder | null>;

  // SAVED: new address committed, version incremented by 1.
  // VERSION_CONFLICT: not written by this command; version or
  // status at write time no longer meets the condition.
  // ORDER_NOT_FOUND: no matching order at adapter check.
  saveAddressIfVersionMatches(input: {
    order: Order;
    expectedVersion: number;
  }): Promise<SaveAddressOutcome>;
}
```

Notable points:

- `getById` is **not forbidden**: the use case needs the aggregate by ID and version to execute behavior.
- `saveAddressIfVersionMatches` describes **the write guarantee**, not how `UPDATE orders SET...` works.
- `LoadedOrder.version` carries concurrency-control metadata at the application boundary. Another strategy keeps the version inside the aggregate, provided semantics remain clear.
- `SAVED` promises **committed**; `VERSION_CONFLICT` promises **not written by that call**; `OUTCOME_UNKNOWN` forbids drawing a conclusion.
- The interface uses only domain entities and application types. There is no `OrderOrmEntity`, `SQLException`, `Prisma.OrderWhereInput`, or `EntityManager`.

This port is designed around **a real need**. If multiple use cases load the aggregate, `getById` is a shared capability; if the business adds `CancelOrder`, evaluate whether to reuse `OrderRepository` with an appropriate persistence operation or add a port for the new requirement—**never add a method merely because the schema gained a column**.

### 7.2. Behavioral Contracts Must Be Documented in Prose

| Operation | Preconditions / inputs | Postconditions / failures |
| --- | --- | --- |
| `getById` | Order ID valid within application scope | Returns a validly rehydrated `Order` and version, or `null` if not found |
| `saveAddressIfVersionMatches` | Order passed through domain behavior, valid version | `SAVED` only when atomic update is committed; version incremented |
| Write when version changed | Another actor/flow modified the order | `VERSION_CONFLICT`, no overwrite |
| Write when already in `PACKING` | Current status no longer eligible | `VERSION_CONFLICT` or consistently defined rejection outcome; no write |
| Write finds no row | Order does not exist at check time | `ORDER_NOT_FOUND`, no write |
| Connection lost after sending command | Rollback/commit unproven | `OrderWriteFailure("OUTCOME_UNKNOWN")` |
| Rollback confirmed | Guaranteed not committed by this call | `OrderWriteFailure("NOT_COMMITTED")` |

This table **does not force the SQL adapter to use optimistic locking** with a specific syntax. It requires the adapter to prove the outcomes. A document DB with compare-and-swap can also satisfy it, provided all conditions hold.

**Never merge `VERSION_CONFLICT` and `OUTCOME_UNKNOWN`.** In the former, the write was definitely rejected; in the latter, the operation might have succeeded. Clients take different recovery actions.

## 8. Use Case: Composing Entity Behavior with Repository Contracts

```typescript
// application/orders/ChangeDeliveryAddress.ts
import {
  DeliveryAddress,
  InvalidDeliveryAddress,
  type DeliveryAddressInput
} from "../../domain/orders/DeliveryAddress";
import {
  type OrderRepository,
  OrderWriteFailure
} from "./OrderRepository";

export type ChangeDeliveryAddressCommand = Readonly<{
  orderId: string;
  actorCustomerId: string;
  expectedVersion: number;
  newAddress: DeliveryAddressInput;
}>;

export type ChangeDeliveryAddressResult =
  | { kind: "ADDRESS_CHANGED"; newVersion: number }
  | { kind: "ADDRESS_UNCHANGED"; version: number }
  | { kind: "ORDER_NOT_FOUND" }
  | { kind: "ADDRESS_CHANGE_NOT_ALLOWED" }
  | { kind: "INVALID_ADDRESS" }
  | { kind: "INVALID_INPUT" }
  | { kind: "VERSION_CONFLICT" }
  | { kind: "TEMPORARILY_UNAVAILABLE" }
  | { kind: "OUTCOME_UNKNOWN"; orderId: string };

export class ChangeDeliveryAddress {
  constructor(private readonly orders: OrderRepository) {}

  async execute(
    command: ChangeDeliveryAddressCommand
  ): Promise<ChangeDeliveryAddressResult> {
    if (!command.orderId?.trim() ||
        !command.actorCustomerId?.trim() ||
        !Number.isSafeInteger(command.expectedVersion) ||
        command.expectedVersion < 0) {
      return { kind: "INVALID_INPUT" };
    }

    let address: DeliveryAddress;
    try {
      address = DeliveryAddress.create(command.newAddress);
    } catch (error: unknown) {
      if (error instanceof InvalidDeliveryAddress) {
        return { kind: "INVALID_ADDRESS" };
      }
      throw error;
    }

    const loaded = await this.orders.getById(command.orderId);

    // Intentionally avoid disclosing existence of other customers' orders.
    if (!loaded || loaded.order.customerId !== command.actorCustomerId) {
      return { kind: "ORDER_NOT_FOUND" };
    }

    if (loaded.version !== command.expectedVersion) {
      return { kind: "VERSION_CONFLICT" };
    }

    const change = loaded.order.changeDeliveryAddress(address);
    if (change === "NOT_ALLOWED") {
      return { kind: "ADDRESS_CHANGE_NOT_ALLOWED" };
    }
    if (change === "UNCHANGED") {
      return {
        kind: "ADDRESS_UNCHANGED",
        version: loaded.version
      };
    }

    try {
      const saved = await this.orders.saveAddressIfVersionMatches({
        order: loaded.order,
        expectedVersion: loaded.version
      });

      switch (saved.kind) {
        case "SAVED":
          return {
            kind: "ADDRESS_CHANGED",
            newVersion: saved.newVersion
          };
        case "VERSION_CONFLICT":
          return { kind: "VERSION_CONFLICT" };
        case "ORDER_NOT_FOUND":
          return { kind: "ORDER_NOT_FOUND" };
      }
    } catch (error: unknown) {
      if (!(error instanceof OrderWriteFailure)) {
        throw error;
      }
      if (error.code === "NOT_COMMITTED") {
        return { kind: "TEMPORARILY_UNAVAILABLE" };
      }
      return {
        kind: "OUTCOME_UNKNOWN",
        orderId: command.orderId
      };
    }
  }
}
```

Here the use case:

- Validates basic input format and constructs a `DeliveryAddress`.
- Verifies ownership without exposing another customer's order.
- Uses the entity to enforce the `PLACED` state guard.
- Checks the client's version and preserves version protection in the **atomic write command**.
- Translates repository outcomes into application outcomes by **meaning**, knowing no SQLSTATE or HTTP status.
- Does not interpret a timeout as a guaranteed failure.

### Why Check the Version Twice?

The first check in the use case fails fast if the customer is acting on **a stale version** compared to the freshly loaded data. The second check is the adapter's **write-time condition**; between the two checks, a warehouse worker might transition the status from `PLACED` to `PACKING`.

```mermaid
sequenceDiagram
    actor Customer as Customer
    participant UC as ChangeDeliveryAddress
    participant Repo as OrderRepository
    participant Warehouse as Warehouse
    Customer->>UC: change address with expectedVersion=7
    UC->>Repo: getById(orderId)
    Repo-->>UC: Order(PLACED), version=7
    Warehouse->>Repo: update status PACKING, version=8
    UC->>Repo: saveAddressIfVersionMatches(expected=7)
    Repo-->>UC: VERSION_CONFLICT
    UC-->>Customer: VERSION_CONFLICT, no overwrite
```

The use case **cannot** replace a conditional update with an ordinary "`if(order.status === PLACED) await save(order)`": the status can change before `save`. The repository contract itself must declare that atomic condition.

### Practical Limitation of the `ADDRESS_UNCHANGED` Result

When the address is identical, the example returns `ADDRESS_UNCHANGED` without writing. Between reading and returning the response, another actor could still modify the order. If the product demands a **linearizable snapshot** on every response, a stronger consistency mechanism must be designed, such as an atomic conditional check in the repository. Do not claim `UNCHANGED` always reflects the latest state if the contract does not promise it.

## 9. SQL Adapter: Implements the Contract, Does Not Decide Policy for the Use Case

An implementation can map the domain to an `orders` table, yet **the schema never appears on the port**.

### 9.1. Rows and SQL Clients Belong Strictly to Infrastructure

```typescript
// adapters/sql/SqlOrderRepository.ts
import {
  Order,
  type OrderStatus
} from "../../domain/orders/Order";
import {
  type OrderRepository,
  type LoadedOrder,
  type SaveAddressOutcome,
  OrderWriteFailure
} from "../../application/orders/OrderRepository";

type DbOrderRow = {
  order_id: string;
  customer_id: string;
  state_code: string;
  address_line1: string;
  city: string;
  postal_code: string;
  country_code: string;
  version: number | string;
};

type VersionRow = { version: number | string };
type IdRow = { order_id: string };

export interface SqlClient {
  query<T>(
    statement: string,
    values: readonly unknown[]
  ): Promise<{ rows: T[] }>;
}

// These signal types are SQL driver/gateway-layer abstractions.
// Emit them only if real driver code can prove the condition.
export class SqlCommitUnknown extends Error {}
export class SqlRollbackConfirmed extends Error {}

function validVersion(raw: number | string): number {
  const version = Number(raw);
  if (!Number.isSafeInteger(version) || version < 0) {
    throw new Error("INVALID_STORED_ORDER_VERSION");
  }
  return version;
}

function toDomain(row: DbOrderRow): Order {
  return Order.rehydrate({
    id: row.order_id,
    customerId: row.customer_id,
    status: row.state_code as OrderStatus,
    address: {
      line1: row.address_line1,
      city: row.city,
      postalCode: row.postal_code,
      countryCode: row.country_code
    }
  });
}

export class SqlOrderRepository implements OrderRepository {
  constructor(private readonly db: SqlClient) {}

  async getById(orderId: string): Promise<LoadedOrder | null> {
    const result = await this.db.query<DbOrderRow>(
      `SELECT order_id, customer_id, state_code,
              address_line1, city, postal_code, country_code,
              version
         FROM orders
        WHERE order_id = $1`,
      [orderId]
    );

    const row = result.rows[0];
    return row
      ? { order: toDomain(row), version: validVersion(row.version) }
      : null;
  }

  async saveAddressIfVersionMatches(input: {
    order: Order;
    expectedVersion: number;
  }): Promise<SaveAddressOutcome> {
    const address = input.order.deliveryAddress;

    let result: { rows: VersionRow[] };
    try {
      result = await this.db.query<VersionRow>(
        `UPDATE orders
            SET address_line1 = $1,
                city = $2,
                postal_code = $3,
                country_code = $4,
                version = version + 1
          WHERE order_id = $5
            AND version = $6
            AND customer_id = $7
            AND state_code = 'PLACED'
        RETURNING version`,
        [
          address.line1,
          address.city,
          address.postalCode,
          address.countryCode,
          input.order.id,
          input.expectedVersion,
          input.order.customerId
        ]
      );
    } catch (error: unknown) {
      if (error instanceof SqlRollbackConfirmed) {
        throw new OrderWriteFailure("NOT_COMMITTED");
      }
      if (error instanceof SqlCommitUnknown) {
        throw new OrderWriteFailure("OUTCOME_UNKNOWN");
      }
      // Unclassified error: the error boundary must handle it separately.
      // Do not arbitrarily claim it was definitely not committed.
      throw error;
    }

    const updated = result.rows[0];
    if (updated) {
      return {
        kind: "SAVED",
        newVersion: validVersion(updated.version)
      };
    }

    // UPDATE returned 0 rows: no update was persisted.
    // The following query only helps choose an approximate response at read time.
    const present = await this.db.query<IdRow>(
      "SELECT order_id FROM orders WHERE order_id = $1",
      [input.order.id]
    );

    return present.rows.length
      ? { kind: "VERSION_CONFLICT" }
      : { kind: "ORDER_NOT_FOUND" };
  }
}
```

Here `UPDATE ... WHERE version = expectedVersion AND state_code = 'PLACED'` guarantees the address write cannot bypass a concurrent status change; adding the `customer_id` condition is an extra write-time safeguard. The SQL adapter **does not invent** the "only change when `PLACED`" rule; that rule is stated in the domain and port contract. The SQL predicate is **the concurrency-time invariant enforcement mechanism**.

### 9.2. Limitations That Must Be Stated for the SQL Example

1. `SqlClient` is an illustrative abstraction. A real driver must distinguish **confirmed rollback** from **commit unknown** before raising `SqlRollbackConfirmed`/`SqlCommitUnknown`. You cannot catch every generic exception and safely label it.
2. A standard PostgreSQL `UPDATE ... RETURNING` is an atomic operation. However, **if the application also updates an outbox, audit record, or multiple aggregates**, a transaction is needed to wrap all changes that must travel together.
3. The `SELECT` query after an `UPDATE` returns 0 rows only observes the state **at that query's point in time**. It does not form a single atomic snapshot across the UPDATE; the contract must accept this classification or require stronger transactions/isolation.
4. `Order.rehydrate()` may reject unfamiliar statuses or invalid addresses from the database. That is a **data/adapter fault**, which must not be converted into "order does not exist" or "customer entered an invalid address".
5. The code above lacks retries/metrics, driver configuration, transaction lifecycle, connection pooling, auditing, tenant boundaries, security, and migrations. **Do not use it verbatim as a production system.**

**Note on version:** all write paths affecting the status/address of the same order must follow the version-increment convention. If a warehouse job changes `state_code` without incrementing `version`, `state_code = 'PLACED'` still blocks transitions to `PACKING`, but other modifications could render lost-update protection incomplete.

## 10. A Read Port Should Return a Projection Tailored to the User's Question

Now consider another goal: **a customer wants to view a list of their 20 most recent orders** with status, amount, and delivery city. If only `OrderRepository.getById` and an aggregate-returning `findAll()` exist, the team might load all `order_items`, payments, and shipping events just to render a list.

A need-driven read/query port:

```typescript
// application/orders/OrderOverviewReader.ts
export type OrderOverview = Readonly<{
  orderId: string;
  status: "PLACED" | "PACKING" | "SHIPPED" | "CANCELLED";
  totalMinorUnits: string;
  currencyCode: string;
  deliveryCity: string;
  placedAtEpochMs: number;
}>;

export type OrderOverviewPage = Readonly<{
  items: readonly OrderOverview[];
  nextCursor: string | null;
}>;

export interface OrderOverviewReader {
  listForCustomer(input: {
    customerId: string;
    limit: number;
    cursor: string | null;
  }): Promise<OrderOverviewPage>;
}
```

The inner layer needs an order list **by customer**, without supplying `SELECT * FROM orders JOIN ...` or `where: Prisma.OrderWhereInput`. The SQL adapter can use indexes, projections, joins, or a separate read model. If switching from SQL to a search index, the contract remains intact provided **result semantics and consistency levels** remain appropriate.

### 10.1. Why Not Force Every Query Through the Aggregate Repository?

- Read-only queries do not necessarily need to construct `Order` along with all behaviors/invariants just to display a few fields.
- Bulk reading via aggregates can trigger **N+1 queries** or fetch large data volumes.
- Reporting and search have their own optimal models; lightweight CQRS is a useful choice when driven by real needs.
- Projection ports **must not be arbitrarily used for writes** because they do not enforce aggregate invariants.
- If using a read replica or an eventually consistent index, the contract must state **lag and potential staleness**.

There is no requirement to apply complex CQRS to every application. For simple CRUD, a single repository with read and write methods can still suffice. **Only separate a read port when it clarifies needs and brings concrete benefits.**

### 10.2. Pagination Contracts Must Not Depend on the ORM Either

If the application requires a maximum `limit` of 50, descending sort by `placedAt`, and a cursor, write those into the contract. Do not let the frontend pass arbitrary column names into `orderBy`. Cursors should have stable meaning and scope handled safely by the adapter; changes to indexes or databases must not force the use case to know the driver's token structure.

**Security:** both `getById` and `listForCustomer` must enforce proper access policies. `listForCustomer` receives the ID from a trusted context and the use case checks authorization; do not let the client freely substitute `customerId` to query another person's orders.

## 11. Naming Output Ports by Capability, Not by SQL or HTTP

Compare:

| Mechanism-oriented name | Name closer to inner needs | Explanation |
| --- | --- | --- |
| `OrdersTable.updateFields` | `OrderRepository.saveAddressIfVersionMatches` | Saves the exact change and guarantees concurrency |
| `Db.selectOrdersJoinItems` | `OrderOverviewReader.listForCustomer` | Returns data needed by the screen without exposing joins |
| `StripeClient.refund` | `RefundPayoutGateway.initiatePayout` | Distinguishes initiating a refund from completion |
| `HttpClient.postShippingRate` | `DeliveryQuoteGateway.quote` | Quoting capability, not tied to an endpoint |
| `Redis.setEmailSent` | `NotificationDeduplicationPort.markProcessed` | Deduplication goal, not tied to storage |
| `KafkaProducer.send` | `DomainEventPublisher.publish` | Event contract; delivery guarantees must be defined |
| `FileSystem.readConfigFile` | `PricingRulesSource.loadCurrentRules` | Contract for active rules instead of file location |

These names are only accurate when **actual semantics match**. If `initiatePayout` only enqueues a command, it must not return "money refunded". If `publish` only puts a message into a buffer, the contract cannot promise the event has been received by consumers.

### When Can a Port Method Simply Be Named `save`?

`save(order)` can be clear enough if:

- The port serves the **`Order` aggregate** and domain behavior has already been executed beforehand.
- The adapter defines optimistic concurrency/transaction conditions and how outcomes are determined.
- Which state is persisted and how version/identity work are explicit.
- There is no `save(anyRow)` API opening the door to arbitrary edits.
- The use case does not construct a partial ORM entity to "bypass" domain rules.

**Action names should be just specific enough, not maximally verbose.** If an entity aggregate has multiple use cases updating state through the same versioning mechanism, a standard `save(order, expectedVersion)` can be easier to maintain than dozens of `saveSpecificField...()` methods. The rule is **contracts derive from needs**, not that every method must embed the use case name.

## 12. Choosing Transaction Boundaries and Consistency from Invariants

Do not split business steps across multiple repository calls and hope the framework stitches the transaction together properly:

```typescript
// Incorrect example if two atomic operations are needed:
const stock = await inventoryRepository.getByProductId(productId);
if (stock.available >= quantity) {
  await inventoryRepository.decreaseAvailable(productId, quantity);
  await reservationRepository.insert(reservation);
}
```

Under concurrency, two requests can read the same inventory and both deduct from it, or the deduction succeeds while inserting the reservation fails. This is a **consistency boundary** problem, not merely how classes are divided.

Deliberate options:

1. **Single aggregate/repository transaction:** if the invariant belongs to the same aggregate and storage, place the operation requiring atomicity inside the appropriate repository/port.
2. **Application transaction boundary:** use a **framework-neutral** Unit of Work/transaction-runner port to coordinate multiple repositories in the same DB when genuinely necessary; do not pass a raw `EntityManager` into the use case.
3. **Domain service with a dedicated output port:** when an allocation rule requires an atomic decision, use `InventoryAllocationPort.tryAllocate(...)` with an explicit contract.
4. **Distributed operations:** if multiple services/DBs participate, describe workflows, idempotency, outbox/sagas, compensation, and asynchronous outcomes; a single interface cannot promise global atomicity.

Avoid pushing all policies into stored procedures "for easy atomicity". Some predicates may need write-time checks, but **meaning and limits** must originate from the domain/use case; the adapter implements the corresponding technical constraints.

### Define Guarantee Levels Before Choosing an Adapter

| Question | Example to record in the contract |
| --- | --- |
| When resolving `SAVED`, what has happened? | New address and version are committed |
| If the write conflicts, are there any side effects? | None written by that command |
| When failing before sending the query? | Can confirm not committed |
| When failing after sending `COMMIT`? | Possibly `OUTCOME_UNKNOWN` |
| Is a subsequent read guaranteed to see the latest? | Depends on read-your-writes/replica contract |
| Is retry safe? | Requires version, idempotency, and conflict policy |
| How are two concurrent requests handled? | One write wins; stale write must be rejected/reconciled |
| Are there side effects outside the DB? | Define outbox, delivery, and dedupe separately |

Do not write `throws Error` as the entire failure contract. A port can use a **result union** for expected outcomes, **typed failures** for operational incidents, and unexpected exceptions for bugs; it must be consistent and testable.

## 13. Testing Use Cases Independently of Database Tables

With a repository interface, application unit tests can use fakes. What matters is that the fake **accurately simulates the contract**, while recognizing it does not prove the production adapter has real transactions.

### 13.1. Fake Repository Using Snapshots and Version

```typescript
// tests/FakeOrderRepository.ts
import {
  Order,
  type OrderState
} from "../domain/orders/Order";
import type {
  OrderRepository,
  LoadedOrder,
  SaveAddressOutcome
} from "../application/orders/OrderRepository";

export class FakeOrderRepository implements OrderRepository {
  private state: OrderState | null;
  private version: number;

  constructor(state: OrderState | null, version = 0) {
    this.state = state;
    this.version = version;
  }

  async getById(orderId: string): Promise<LoadedOrder | null> {
    if (!this.state || this.state.id !== orderId) return null;
    return {
      order: Order.rehydrate(this.state),
      version: this.version
    };
  }

  async saveAddressIfVersionMatches(input: {
    order: Order;
    expectedVersion: number;
  }): Promise<SaveAddressOutcome> {
    if (!this.state || this.state.id !== input.order.id) {
      return { kind: "ORDER_NOT_FOUND" };
    }
    if (this.version !== input.expectedVersion ||
        this.state.status !== "PLACED" ||
        this.state.customerId !== input.order.customerId) {
      return { kind: "VERSION_CONFLICT" };
    }

    this.state = input.order.toState();
    this.version += 1;
    return { kind: "SAVED", newVersion: this.version };
  }

  current(): { state: OrderState | null; version: number } {
    return { state: this.state, version: this.version };
  }

  advanceToPacking(): void {
    if (!this.state) throw new Error("ORDER_NOT_FOUND");
    this.state = { ...this.state, status: "PACKING" };
    this.version += 1;
  }
}
```

The fake **does not expose raw table rows** to the use case; it stores domain state in tests. This reduces unit test coupling to ORM/schema. `advanceToPacking()` is a test helper simulating a state change prior to saving; it is not part of the application's public API.

### 13.2. Unit Tests Based on Business Outcomes

```typescript
// tests/ChangeDeliveryAddress.test.ts
import { describe, expect, it } from "vitest";
import { ChangeDeliveryAddress }
  from "../application/orders/ChangeDeliveryAddress";
import { FakeOrderRepository }
  from "./FakeOrderRepository";
import type { OrderState } from "../domain/orders/Order";

const initial: OrderState = {
  id: "O-17",
  customerId: "C-9",
  status: "PLACED",
  address: {
    line1: "10 Old Street",
    city: "Ha Noi",
    postalCode: "",
    countryCode: "VN"
  }
};

const next = {
  line1: "24 New Street",
  city: "Ha Noi",
  postalCode: "",
  countryCode: "VN"
};

describe("ChangeDeliveryAddress", () => {
  it("changes address and increments version when order is still PLACED", async () => {
    const fake = new FakeOrderRepository(initial, 3);
    const uc = new ChangeDeliveryAddress(fake);

    expect(await uc.execute({
      orderId: "O-17",
      actorCustomerId: "C-9",
      expectedVersion: 3,
      newAddress: next
    })).toEqual({
      kind: "ADDRESS_CHANGED",
      newVersion: 4
    });

    expect(fake.current().state?.address.line1)
      .toBe("24 New Street");
  });

  it("does not disclose orders belonging to other customers", async () => {
    const fake = new FakeOrderRepository(initial, 3);
    const uc = new ChangeDeliveryAddress(fake);

    expect(await uc.execute({
      orderId: "O-17",
      actorCustomerId: "C-OTHER",
      expectedVersion: 3,
      newAddress: next
    })).toEqual({ kind: "ORDER_NOT_FOUND" });

    expect(fake.current().version).toBe(3);
  });

  it("rejects stale version before writing", async () => {
    const fake = new FakeOrderRepository(initial, 4);
    const uc = new ChangeDeliveryAddress(fake);

    expect(await uc.execute({
      orderId: "O-17",
      actorCustomerId: "C-9",
      expectedVersion: 3,
      newAddress: next
    })).toEqual({ kind: "VERSION_CONFLICT" });
  });

  it("does not change address after warehouse starts packing", async () => {
    const fake = new FakeOrderRepository(
      { ...initial, status: "PACKING" },
      4
    );
    const uc = new ChangeDeliveryAddress(fake);

    expect(await uc.execute({
      orderId: "O-17",
      actorCustomerId: "C-9",
      expectedVersion: 4,
      newAddress: next
    })).toEqual({ kind: "ADDRESS_CHANGE_NOT_ALLOWED" });
  });

  it("identical address causes no write or version increment",
    async () => {
      const fake = new FakeOrderRepository(initial, 3);
      const uc = new ChangeDeliveryAddress(fake);

      expect(await uc.execute({
        orderId: "O-17",
        actorCustomerId: "C-9",
        expectedVersion: 3,
        newAddress: initial.address
      })).toEqual({
        kind: "ADDRESS_UNCHANGED",
        version: 3
      });

      expect(fake.current().version).toBe(3);
    }
  );
});
```

These tests express **business goals** and outcome variants, without asserting "which SQL `Prisma.update` was called with". When changing databases, use case tests remain intact.

### 13.3. Race Condition Verification Cannot Be Proven by Fakes Alone

Even if a fake returns `VERSION_CONFLICT` properly in sequential tests, it **does not prove** that PostgreSQL, MongoDB, or a new service adapter prevents lost updates when multiple processes run in parallel. Integration tests are required:

1. Seed a `PLACED` order at version 7.
2. Create two address-change requests both based on version 7.
3. Have them call the adapter across concurrent connections/workers.
4. Verify **only one** call returns `SAVED`; the other gets `VERSION_CONFLICT`.
5. Read the DB: address matches the winning call, version increased by **one**, with no silent overwrites.
6. Repeat while another process concurrently transitions the order to `PACKING`.
7. Test connection failures near `COMMIT` to ensure the adapter does not arbitrarily conclude rollback.

**Test against real infrastructure or equivalent isolation**, rather than relying solely on a fake in a single JavaScript event loop to conclude atomicity.

## 14. Contract Tests to Safely Swap Repository Adapters

When replacing `SqlOrderRepository` with a document-store adapter, matching the TypeScript interface is not enough. Build a **contract test suite** covering the scenarios the application relies on.

| Contract scenario | Mandatory observation |
| --- | --- |
| `getById` on a valid order | Returns valid domain aggregate and version |
| Non-existent order | `null` or specified outcome; does not throw ORM "not found" into core |
| Save address at matching version, status `PLACED` | `SAVED` only after commit, version +1 |
| Save with wrong version | `VERSION_CONFLICT` and address unchanged |
| Save after order enters `PACKING` | Address unchanged, returns appropriate conflict outcome |
| Two writers with same `expectedVersion` | At most one write succeeds |
| Read back immediately after write | Consistency level per contract, no unexpected stale read if read-your-writes is promised |
| Row data with invalid status/units | Clear data/adapter error, never constructs an invalid `Order` |
| Possible timeout after `COMMIT` | Does not claim "definitely not committed" when unknown |
| Confirmed transaction rollback | Never reports `SAVED`, no side effects |
| Reordering fields or renaming SQL columns | Domain/use case contracts need no changes |

### A Reusable Test Harness

```typescript
// tests/OrderRepository.contract.ts
import { describe, expect, it } from "vitest";
import {
  Order,
  type OrderState
} from "../domain/orders/Order";
import { DeliveryAddress }
  from "../domain/orders/DeliveryAddress";
import type { OrderRepository }
  from "../application/orders/OrderRepository";

type Fixture = {
  repo: OrderRepository;
  seed(state: OrderState, version: number): Promise<void>;
  readStoredAddress(orderId: string): Promise<string | null>;
  close(): Promise<void>;
};

export function verifyOrderRepositoryContract(
  makeFixture: () => Promise<Fixture>
): void {
  describe("OrderRepository contract", () => {
    it("writes address only when version still matches", async () => {
      const fx = await makeFixture();
      try {
        await fx.seed({
          id: "O-17",
          customerId: "C-9",
          status: "PLACED",
          address: {
            line1: "Old",
            city: "Ha Noi",
            postalCode: "",
            countryCode: "VN"
          }
        }, 7);

        const loaded = await fx.repo.getById("O-17");
        expect(loaded).not.toBeNull();

        const order = loaded!.order;
        order.changeDeliveryAddress(DeliveryAddress.create({
          line1: "New",
          city: "Ha Noi",
          postalCode: "",
          countryCode: "VN"
        }));

        expect(await fx.repo.saveAddressIfVersionMatches({
          order,
          expectedVersion: 7
        })).toEqual({ kind: "SAVED", newVersion: 8 });

        expect(await fx.repo.saveAddressIfVersionMatches({
          order,
          expectedVersion: 7
        })).toEqual({ kind: "VERSION_CONFLICT" });

        expect(await fx.readStoredAddress("O-17")).toBe("New");
      } finally {
        await fx.close();
      }
    });
  });
}
```

This is **one part** of the test suite. The fixture for `SqlOrderRepository` must use an isolated test database with safe cleanup; the document-store fixture must guarantee the same input state. This test does not replace fault injection, concurrency tests, or data migration testing.

### Measuring Performance and Consistency Contracts

Non-functional guarantees also matter when swapping adapters:

- Does `listForCustomer` bound record counts, sort deterministically, and support resumable cursors?
- Does `getById` read from primary or a lagging replica; what level of freshness is promised?
- Does a large aggregate silently load thousands of `OrderLine` rows on every address change?
- Do queries trigger N+1, full table scans, or hold locks too long?
- Does swapping adapters drop tracing/auditing, authorization policies, or tenant isolation?

You do not need to put specific p95 numbers into every interface, but **expectations that affect the use case** must be known and verified with appropriate metrics/contracts.

## 15. When to Create a Per-Use-Case Port vs. When to Share One

There is no mechanical formula like "one table = one repository", "one use case = one repository", or "every output port must be tiny".

### Split When

- Two capabilities have **different guarantees**: atomic aggregate writes vs. eventually consistent report reads.
- A group of methods serves a **partner API** with its own errors/timeouts, unrelated to aggregate persistence.
- The same name `save` carries two opposite semantics: "record a request" vs. "finalize a money transfer".
- An overly large interface forces use cases/mocks to know unused functions.
- Infrastructure or policy changes in one capability should not drag along another.

### Share When

- Multiple use cases load/persist the same aggregate under **the same invariants and transaction semantics**.
- Methods serve the same stable domain abstraction such as `OrderRepository`.
- Splitting further would only create pointless pass-through layers.
- System scope is small; the existing port is clear enough and well tested.

The **Interface Segregation Principle** suggests clients should not depend on methods they do not use. However, splitting every method into its own interface can fragment the system. Optimize for **needs and boundaries of change**, not file count.

## 16. Refactoring Workflow from Table-Coupled to Use-Case-Driven Repositories

Suppose a project currently has:

```typescript
class OrderDataService {
  async updateOrder(id: string, patch: Record<string, unknown>) {
    // directly calls ORM update
  }
  async listOrders(where: Record<string, unknown>) {
    // returns ORM entity
  }
}
```

A pragmatic roadmap:

1. **Pick one important behavior:** e.g., customer changes address; avoid refactoring the entire module at once.
2. **Record acceptance conditions:** status, owner, version, conflicts, and "changed" outcome.
3. **Move invariants into entity/domain policy:** `Order.changeDeliveryAddress()` contains no frameworks.
4. **Create the use case's input contract:** `ChangeDeliveryAddressCommand/Result` carrying business meaning.
5. **Extract output ports from needs:** `OrderRepository.getById` and `saveAddressIfVersionMatches`.
6. **Keep the existing ORM implementation underneath the adapter:** a mapper converts `OrderRow` to `Order`, then performs conditional writes.
7. **Wire at the composition root:** the use case receives only `OrderRepository`, never instantiating Prisma/SQL clients.
8. **Switch the controller to call the use case:** validate HTTP, get actor from principal, map results to 2xx/4xx/5xx.
9. **Write two-tier tests:** unit tests for the use case with fakes and contract/integration tests for the real adapter.
10. **Separate read models as needed:** only when `listOrders` should not return aggregates or has specific performance goals.
11. **Monitor and migrate incrementally:** retain deployment rollback capability; avoid old and new write paths violating version conventions.
12. **Remove dangerous generic update paths:** only after all callers go through their corresponding use cases/behaviors.

### Why You Do Not Need to Change the Database First

Policy and port organization can change **in source code** without forcing an immediate large schema migration. A new adapter can still use existing tables; it absorbs the mapping and constraints. Changing the database later becomes safer because the inner layers already have behavioral contracts and a test suite.

## 17. Anti-Patterns to Avoid

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| `GenericRepository<T>` exposing `where: any` to application | Policies coupled to query schema | Goal-oriented method names, dedicated filter types |
| Interface with `insertRow()`, `updateColumn()`, `deleteRow()` | Use case manipulates columns instead of domain behavior | Aggregate/capability-driven ports |
| Catching all SQL errors as `NOT_FOUND` | Loses distinction between business and infrastructure errors | Error taxonomy and neutral mapping |
| Returning `SAVED` when merely enqueuing a command | Promises an unconfirmed commit | Verify final outcome or change contract |
| Relying solely on in-memory `if(version === expected)` | Race condition between load and save | Conditional update/transaction/CAS in adapter |
| Every repository method returns an ORM entity | Domain suffers lazy loading/schema coupling | Map to aggregate/value object or read projection |
| Use case constructs SQL queries for every need | Dependency direction inverted | SQL lives inside the adapter |
| Cramming all business logic into stored procedures | Rules hard to test/migrate | Domain/use case owns semantics; DB reinforces invariants |
| One repository per table including join tables | Boundaries mismatch aggregates | Identify aggregates and use-case needs |
| One interface per method regardless of context | Pointless abstraction bloat | Split by client/guarantees, not mechanically |
| Using a read replica to check final write preconditions | Decisions based on stale state | Check at consistent write boundary |
| Letting clients pass arbitrary `customerId` directly | Can read/edit others' orders | Actor from trusted identity, authorization in application |
| Retrying after timeout with fresh payload/version unchecked | Can overwrite or duplicate side effects | Reconciliation, idempotency, or recovery mechanism |
| Testing only fakes and assuming production adapter matches | Misses isolation/commit bugs | Contract tests, concurrency tests, fault injection |
| Stuffing all partner endpoints into `OrderRepository` | Mixes persistence and external integration | Separate gateways per external capability |

## 18. Repository/Gateway Contract Design Checklist

| Question before coding | Sign of a good contract |
| --- | --- |
| Can you state the use case goal? | "Change address before packing", not "update orders" |
| What data actually needs to be read? | Right-sized aggregate or separate projection |
| What are the identities/domain values? | `Order`, `DeliveryAddress`, not `OrderRow` |
| Is the port owned by the inner layers? | Defined by use case/domain, implemented by outer adapter |
| Does it leak SDK/ORM/SQL types? | No; mappers handle that in the adapter |
| When save succeeds, what does it mean? | Commit and postconditions have been verified |
| Are concurrent conflicts protected? | Version/CAS/transaction guarantees at write time |
| Does it distinguish business errors, confirmed rollbacks, and unknown outcomes? | Distinct codes/results |
| What freshness and pagination do queries need? | Explicit read contract, not assuming newest |
| Are there notification/remote gateways? | Delivery/retry/idempotency scope clearly stated |
| Can SQL be swapped for another adapter? | Same contract suite passes on both |
| Are there too many unrelated methods? | Interface has cohesion around required capabilities |
| Are there too many micro-interfaces? | Each abstraction noticeably aids change/testing |
| Are security and tenant scope enforced? | Trusted actor ID, no leaking of others' data |

## 19. Applied Exercises

**Exercise A — From tables to use cases:** A team creates `ProductTableRepository` with `findAll`, `insert`, `update`, `delete`. The real business goal is "suspend product sales when defective stock is detected". Propose a use case, domain invariants, output ports, and outcomes. Why does `delete(productId)` usually fail to express the goal?

**Exercise B — Lost update:** A customer opens a page with order version 5, a warehouse worker moves the order to `PACKING` (version 6), and the customer clicks save address. Write the expected outcome of `ChangeDeliveryAddress` and the required SQL/CAS condition. Explain why checking `PLACED` in the application is not enough.

**Exercise C — Query port:** An order history screen needs order ID, total amount, status, and order date, without line items. Design `OrderHistoryReader.listForCustomer(...)` with explicit filters/pagination, without passing `PrismaWhereInput` into application.

**Exercise D — Gateway vs. repository:** A shipping-fee calculation use case calls a partner that may reply "region not supported" or "temporarily unavailable". Design `DeliveryQuoteGateway` and an error mapping. Why is "unavailable = 0 fee" dangerous?

**Exercise E — Swapping adapters:** `SqlOrderRepository` has optimistic locking and commit-before-success. A new document-store adapter only performs updates by ID without checking version. Write a contract test that the new adapter must fail and fix the design to comply.

**Exercise F — Transaction boundary:** A place-order use case needs to reserve inventory and write the order across two tables. Are two separate queries sufficient? Propose a transaction/port aligned with invariants and contrast the case of two separate databases.

**Exercise G — Unknown commit:** An adapter loses its connection after sending `COMMIT` for an address change. Why can it not automatically return `NOT_COMMITTED`? How should request IDs/an outcome ledger be added if retries with exactly-once side effects are desired?

**Exercise H — Controlled refactoring:** A system currently uses `OrderDataService.updateOrder(id, patch)` across 12 controllers. Plan how to migrate behavior by behavior to use cases and output ports, and write a checklist so no legacy write path forgets to increment version.

### Self-Check Questions

1. Why should a `Repository` not be designed solely from a list of tables?
2. Is `findById` an absolute anti-pattern? What determines it?
3. How does an aggregate repository differ from a query/read port?
4. Beyond JSON fields, what else must an external-service integration gateway translate?
5. Why can an ordinary `getById` followed by `save` cause lost updates?
6. Why must a port specify whether `SAVED` means committed or merely accepted for processing?
7. How does `VERSION_CONFLICT` differ from `OUTCOME_UNKNOWN`?
8. Does the runtime call direction from a use case to an SQL adapter violate the Dependency Rule?
9. When should interfaces be split small, and when should a single `OrderRepository` be shared?
10. Which tests use fakes to verify rules, and which tests prove atomicity under concurrency?
11. Why is using a read replica to decide a final update dangerous?
12. What must remain unchanged when switching from an SQL adapter to a document-store adapter?

## 20. Conclusion

**Repository and Gateway contracts should originate from what the use case or domain needs, not from the shape of existing database tables.** A well-designed repository lets the inner layers **load and persist aggregates according to policy**, specifying clear outcomes, errors, and consistency guarantees; a well-designed query port returns projections tailored to user questions; a well-designed gateway expresses integration capabilities without exposing SDKs, HTTP endpoints, or storage details.

When entities hold invariants, use cases coordinate goals, output ports describe capabilities, and adapters implement mechanics, the **Dependency Rule** is applied to real behavior rather than merely directory layouts. Contracts can be verified with fakes at the application level and contract/integration tests at the adapter level; consequently, databases, ORMs, or external services can be swapped **without silently altering business policy**.
