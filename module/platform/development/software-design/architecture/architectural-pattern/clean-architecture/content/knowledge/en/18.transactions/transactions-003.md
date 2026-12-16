# Implementing a Unit of Work or Transaction Port When the Application Needs Transaction Control

A customer has placed an order containing three products. When the customer requests **reserving stock**, the system must ensure that sufficient quantities of the products are reserved, the order status transitions to **RESERVED**, and an **OrderStockReserved** event record is persisted so fulfillment work can proceed. If reserving the first item succeeds but the second item is out of stock, no partially reserved stock may remain. If updating the order status succeeds without saving the event, downstream workers may never know the order is ready.

This is a **transaction boundary** problem: a group of changes must **commit together or roll back together**. Writing `BEGIN`/`COMMIT` directly inside the use case might solve it immediately, yet couples application policy to SQL drivers and connections. Conversely, letting each repository open its own transaction leaves multiple writes **outside the same transaction**, even if every repository has a `save()` method.

In **Clean Architecture**, the use case knows **the consistency goal to achieve** and when changes must be grouped atomically. Application can define a **Unit of Work (UoW)** or **transaction port** to express that requirement via a technology-independent contract. The persistence adapter implements the transaction using connections, a transaction manager, SQL/ORM, locks, and isolation mechanisms. The **Dependency Rule** ensures entities and use cases never import `Prisma.TransactionClient`, `EntityManager`, `Connection`, or driver exceptions.

This lesson belongs to the **Transactions** chapter of the Clean Architecture module: applying the Dependency Rule to separate business policy from UI, databases, and frameworks; designing entities, use cases, boundaries, adapters, and composition roots; and testing dependency correctness.

After this lesson, you can:

- Explain **atomicity**, **consistency**, **isolation**, **durability**, and ACID limits within a single database.
- Distinguish a **single-repository** transaction from a transaction spanning **an application goal** requiring multiple changes.
- Choose between an **atomic operation port**, a **Unit of Work callback port**, and adapter-side transaction management.
- Design an application-owned UoW with repositories **bound to the same transaction** without exposing drivers.
- Understand the key rule: callback **resolving lets the UoW commit**, callback **throwing triggers rollback**; avoid returning `Result.failure` after writing.
- Build a use case reserving inventory + updating an order + writing a **transactional outbox** in one transaction.
- Handle contention, versions, conditional updates, deadlocks, timeouts, indeterminate commit outcomes, and idempotency.
- Write unit, contract, concurrency, and integration tests proving real rollbacks rather than merely mocking `begin`/`commit`.

## 1. The Problem Starts from a Use Case, Not a `BEGIN` Statement

Suppose `ReserveOrderStock` needs to:

1. Verify the actor is authorized to reserve stock for an order in their tenant.
2. Load the order and its line items.
3. Confirm the order is still in a reservable state.
4. Reserve inventory per SKU.
5. Mark the order reserved if the version still matches.
6. Write an outbox event so workers continue the fulfillment workflow.
7. Return **RESERVED** only after all database changes have committed.

If step 4 modifies inventory for three SKUs and step 5 fails, the system must **undo the inventory changes**. If step 6 fails, both inventory and order status must roll back. If step 7 returns success before commit, the API may report "reserved" even if the database later rolls back.

### 1.1. Three Common Ways to Organize This

| Approach | When Can It Be Right? | Risk |
| --- | --- | --- |
| Each repository opens/commits its own transaction. | A single standalone operation needing no coordination with other writes. | When multiple repositories participate in one use case, there is no shared atomicity. |
| Use case calls the ORM's `db.transaction(...)` directly. | May be quick in prototypes; not ideal for the Dependency Rule. | Application imports concrete ORM; hard to fake/test/swap drivers. |
| Use case calls `UnitOfWork.run(tx => ...)` through a port. | When application needs control over the **atomic scope** across multiple capabilities. | Must design commit/rollback, scope, and errors clearly; never use as a "SQL escape hatch." |

**Transactions are not an end in themselves.** They are a mechanism protecting an **invariant across multiple changes**. Before creating an abstraction, write down clearly what must happen together and what cannot live inside one database transaction.

### 1.2. Understanding ACID Properties Properly

| Property | Practical Meaning in This Lesson | What Is Not Automatically Guaranteed |
| --- | --- | --- |
| **Atomicity** | Reserving SKU A, SKU B, updating order status, and inserting outbox commit together or roll back together. | Sending email/HTTP to another system does not automatically roll back with the DB. |
| **Consistency** | Constraints and application rules preserve valid state before and after the transaction. | The database does not know all business invariants unless code/schema express them. |
| **Isolation** | Concurrent transactions do not observe intermediate states per chosen isolation level. | Not every isolation level prevents every race; check each invariant. |
| **Durability** | After the DB confirms commit success, changes are persisted per DB guarantees. | That the client always receives the ACK; the network can drop right after commit. |

ACID belongs to **a specific storage engine and transaction scope**, and does not automatically extend to brokers, payment providers, or independent services.

## 2. Distinguishing Unit of Work, Transaction Port, and Atomic Operation Port

A **Unit of Work** groups changes belonging to **one unit of work** and coordinates consistent commit/rollback. In many ORMs, a UoW also tracks mutated entities and flushes once. In Clean Architecture, what matters is the **atomic contract**, not mimicking an ORM's change-tracker API.

### 2.1. Atomic Operation Port: Small Contract with Business Meaning

If a use case needs exactly **one atomic action**, you can define:

~~~ts
// Application-owned output port.
export interface OrderReservationGateway {
  reserveOrderAndStock(
    command: ReserveOrderCommand,
  ): Promise<
    | { kind: "RESERVED"; newVersion: number }
    | { kind: "INSUFFICIENT_STOCK" }
    | { kind: "CONFLICT" }
  >;
}
~~~

The adapter implements the transaction **inside one method**. Advantage: the use case does not have to orchestrate multiple repositories. Drawback: the method can pull all business orchestration into the persistence adapter if extended without discipline.

**Use when:** the specific operation can be fully described by a single port where the adapter only provides **technical guarantees**; policies are already decided by domain/application. Never stuff pricing rules, permissions, or workflow decisions into one stored procedure and call it Clean Architecture.

### 2.2. Unit of Work Callback Port: Application Owns the Transaction Scope

~~~ts
// Application-owned port.
export interface ReservationUnitOfWork {
  run<T>(
    work: (scope: ReservationTxScope) => Promise<T>,
  ): Promise<T>;
}
~~~

Inside the callback, application uses **scoped repository/gateway ports** to read, apply domain policy, and write. The adapter maintains one database transaction for all operations called inside the callback. `run()` resolves **only after commit succeeds**, and rejects when the callback throws or commit fails.

**Use when:** the use case must combine multiple repositories where intermediate results influence subsequent decisions, or must keep outbox/ledger/state consistent and that coordination should not be buried in a single SQL method.

### 2.3. A "Transaction Port" Does Not Have to Expose `begin()`/`commit()`/`rollback()`

An interface like:

~~~ts
interface LeakyTransactionPort {
  begin(): Promise<void>;
  commit(): Promise<void>;
  rollback(): Promise<void>;
}
~~~

does not express **which repositories share the transaction**, who owns the connection, or who cleans up on exceptions. It can force `try/catch/finally` everywhere in use cases, making it easy to forget rollback or return success before commit.

A callback `run(work)` is usually safer because the adapter **owns the lifecycle**:

- Open transaction.
- Create scoped ports bound to the exact connection.
- Invoke callback and await completion.
- Commit if callback resolves and no other rollback rule triggers.
- Roll back if callback throws.
- Release connection in `finally`.

A direct `begin`/`commit` API **can be valid** when specifically warranted, yet requires tight lifecycle contracts and guards so sessions never leak and open transactions never stay dangling.

## 3. Dependency Boundaries and Call Flow

~~~mermaid
flowchart TB
  subgraph OUT["Outer Ring: Infrastructure"]
    HTTP["HTTP / Worker Adapter"]
    SQLUOW["SqlReservationUnitOfWork"]
    REPOS["SQL scoped repositories"]
    DB["DB connection / transaction"]
    ROOT["Composition Root"]
  end
  subgraph APP["Application"]
    IB["ReserveOrderStockInputBoundary"]
    UC["ReserveOrderStock Interactor"]
    UOW["ReservationUnitOfWork Port"]
    TX["ReservationTxScope Ports"]
  end
  subgraph DOMAIN["Domain"]
    ORDER["Order Entity"]
    POLICY["Reservation invariants"]
  end

  HTTP --> IB
  UC -. "implements" .-> IB
  UC --> UOW
  UC --> TX
  UC --> ORDER
  UC --> POLICY
  SQLUOW -. "implements" .-> UOW
  REPOS -. "implements" .-> TX
  SQLUOW --> REPOS
  REPOS --> DB
  ROOT --> UC
  ROOT --> SQLUOW
  ROOT --> HTTP
~~~

The diagram depicts **source-code dependencies and implementation relationships**, not every runtime call. When `ReserveOrderStock` calls `uow.run(...)`, execution enters `SqlReservationUnitOfWork` injected by the composition root, yet the use case **does not import the concrete SQL UoW**.

### 3.1. Responsibilities by Layer

| Component | What Does It Own? | Must Never Do |
| --- | --- | --- |
| **Entity/domain** | Valid state transitions, quantities, reservation invariants. | Import SQL transactions/ORMs or send events over the network. |
| **Use case** | Authorization, business sequence, scope of changes needing atomicity. | Run `BEGIN`/`COMMIT`, pick driver-specific isolation, or open connections. |
| **UoW port** | Commitment that callback commits/rolls back as one transaction and scope exposes needed capabilities. | Return `PrismaTransactionClient`/`EntityManager` to inner rings. |
| **Scoped repository ports** | Read/write capabilities with clear postconditions, e.g., version CAS and conditional stock hold. | Let each repository commit on its own within the same use case. |
| **SQL UoW adapter** | Transaction lifetime, connection pinning, isolation, rollback, and cleanup. | Decide on its own who may reserve stock or which state is valid. |
| **HTTP adapter** | Receive request, verified actor, map result to status/response. | Accept client SQL connections or trust self-declared `tenantId`. |
| **Composition root** | Instantiate driver, UoW adapter, interactor, routes. | Put DB credentials/config into entities or application DTOs. |

### 3.2. UoW Does Not Mean All Data Access Must Go Through a Transaction

A simple read-only query can use `OrderOverviewReader` without an explicit transaction. A use case reading multiple tables requiring a consistent snapshot can use a dedicated **read-only transaction**. An independent write can use an atomic repository method; reserve UoW for actions where **application genuinely needs commit-boundary control**.

Creating a `UnitOfWork` for every `findById()` query just to add layers is over-engineering.

## 4. Transaction Contract: Four Questions to Answer

Before writing the implementation, define:

1. **Scope:** Which changes participate in **the same transaction**? (Inventory, order status, outbox in one database.)
2. **Commit:** When `run()` resolves, is it guaranteed the transaction **committed successfully**? (In this lesson: yes.)
3. **Rollback:** If the callback throws, is it guaranteed **no writes in the transaction committed**? (In this lesson: yes, provided rollback succeeds; on severe infrastructure failures, classify indeterminate states.)
4. **Isolation:** Concurrent updates may occur; which invariants must the transaction and conditional updates protect?

### 4.1. Returning an Error Result Does Not Auto-Rollback

Consider an adapter with this contract:

~~~ts
async run<T>(work: (tx: TxScope) => Promise<T>): Promise<T> {
  await begin();
  try {
    const result = await work(txScope);
    await commit(); // Callback resolves => commit.
    return result;
  } catch (error) {
    await rollback();
    throw error;
  }
}
~~~

If the callback does:

~~~ts
return uow.run(async (tx) => {
  await tx.inventory.reserveAvailable("SKU-A", 2);
  const ok = await tx.inventory.reserveAvailable("SKU-B", 3);
  if (!ok) return { ok: false, code: "INSUFFICIENT_STOCK" };
  return { ok: true };
});
~~~

then the callback **resolves normally** with `{ok:false}`, and the UoW may **commit the `SKU-A` reservation**. This is a common trap when combining the **Result pattern** with transaction callbacks.

Proper approaches:

- Check all conditions **before any writes** (if feasible without introducing races), then return errors.
- Once any write has occurred, **throw a strongly typed abort signal**, letting the UoW roll back; catch outside `run()` and map to an application result.
- Design the UoW to understand an explicit **`Result`/`Abort`**: the adapter commits only when the callback returns `Commit(value)`, and rolls back on `Abort(value)`. This requires explicit contracts and tests; **never assume** any `{ok:false}` object triggers rollback.

**Golden rule:** `run()` must return success only after commit. **Never catch and swallow an exception inside the callback after writing**, inadvertently allowing the transaction to commit.

### 4.2. Business Abort Exceptions Differ from Driver Exceptions

In this lesson, `AbortReservation` is an internal application signal requesting rollback when insufficient stock or an optimistic conflict is detected **after writes started**. It is not a `SqlError`. Once the UoW rolls back and rethrows, the use case catches this signal **outside the callback** and returns `INSUFFICIENT_STOCK` or `CONFLICT`.

Unknown driver errors and commit failures must be translated by the adapter into technology-neutral exceptions and never blindly turned into `INSUFFICIENT_STOCK`.

## 5. Running Example: Reserving Stock and Emitting Events After Commit

These are **teaching assumptions**, not rules of a specific commerce platform:

1. Each order has `id`, `tenantId`, `customerId`, `status`, `version` (in persistence), and a list of line items with `sku` and positive integer `quantity`.
2. Illustrative statuses: `PLACED`, `RESERVED`, `CANCELLED`. Only `PLACED` can transition to `RESERVED`.
3. An order has at least one line; each SKU appears **at most once after normalization** so corrupted input never double-reserves.
4. Only the customer owning the order, in their tenant, with permission `order:reserve-stock` may run the use case.
5. Inventory tracks `on_hand` and `reserved` by `(tenantId, sku)`; reserving `quantity` is valid only when `on_hand - reserved >= quantity`.
6. Reserving inventory, updating order status, and inserting `OrderStockReserved` into the outbox must occur in **the same database transaction**.
7. When one SKU is short, **no SKU is reserved** and order status remains unchanged.
8. When the order is already `RESERVED`, calling again returns `ALREADY_RESERVED` without creating a new outbox row.
9. If another request updates order/version concurrently, the operation must be rejected/rolled back; never overwrite newer data.
10. An outbox worker dispatches events after commit; delivery is typically at-least-once, never assumed exactly once.

### 5.1. State Transition Table

| Initial State | `reserve()` Request | Outcome | Emit New Event? |
| --- | --- | --- | --- |
| `PLACED`, all SKUs in stock. | Valid. | `RESERVED` after commit. | Yes, exactly one outbox row in transaction. |
| `PLACED`, SKU short. | Insufficient stock. | Remains `PLACED`; roll back all writes. | No. |
| `RESERVED`. | Repeated call. | `ALREADY_RESERVED`; no writes. | No. |
| `CANCELLED`. | Invalid. | `NOT_RESERVABLE`; no writes. | No. |
| Order belongs to another actor/tenant. | Not visible. | `NOT_FOUND` per example policy. | No. |
| Another transaction changed version. | Conflict. | `CONFLICT`; roll back. | No. |

**Reserving inventory does not mean payment or warehouse dispatch.** Real businesses with payments, expirations, split fulfillment, or multi-location warehouses require dedicated policies and sagas.

## 6. Domain Entity: Rules Know Nothing About Transaction Managers

~~~ts
// domain/order.ts
export type OrderState = "PLACED" | "RESERVED" | "CANCELLED";
export type OrderLine = Readonly<{
  sku: string;
  quantity: number;
}>;

export type OrderSnapshot = Readonly<{
  id: string;
  tenantId: string;
  customerId: string;
  status: OrderState;
  lines: readonly OrderLine[];
}>;

export class InvalidOrder extends Error {}
export class OrderNotReservable extends Error {}

export class Order {
  private constructor(
    public readonly id: string,
    public readonly tenantId: string,
    public readonly customerId: string,
    private state: OrderState,
    private readonly savedLines: readonly OrderLine[],
  ) {}

  static restore(snapshot: OrderSnapshot): Order {
    const validText = (s: unknown): s is string =>
      typeof s === "string" && s.trim().length > 0;
    if (!snapshot ||
        !validText(snapshot.id) ||
        !validText(snapshot.tenantId) ||
        !validText(snapshot.customerId) ||
        !["PLACED", "RESERVED", "CANCELLED"].includes(snapshot.status) ||
        !Array.isArray(snapshot.lines) || snapshot.lines.length === 0) {
      throw new InvalidOrder("Invalid order snapshot");
    }

    const seen = new Set<string>();
    const lines: OrderLine[] = [];
    for (const line of snapshot.lines) {
      if (!line || !validText(line.sku) ||
          !Number.isSafeInteger(line.quantity) ||
          line.quantity <= 0 || seen.has(line.sku)) {
        throw new InvalidOrder("Invalid order line or duplicate SKU");
      }
      seen.add(line.sku);
      lines.push(Object.freeze({
        sku: line.sku, quantity: line.quantity,
      }));
    }
    return new Order(
      snapshot.id,
      snapshot.tenantId,
      snapshot.customerId,
      snapshot.status,
      Object.freeze(lines),
    );
  }

  get status(): OrderState {
    return this.state;
  }
  get lines(): readonly OrderLine[] {
    return this.savedLines;
  }

  reserve(): void {
    if (this.state !== "PLACED") {
      throw new OrderNotReservable();
    }
    this.state = "RESERVED";
  }
}
~~~

The entity knows **when status may transition**, yet **does not open a transaction** or execute `UPDATE inventory`. In this example, inventory levels are guarded by a simple domain rule and a **SQL conditional update** to prevent overselling. A domain service `InventoryPolicy` can encapsulate more complex rules (hold limits, warehouse quotas, channel priorities) without accessing the DB itself.

### 6.1. Why Shouldn't an Entity Call `save()` Itself?

An entity calling a repository or `commit()` couples itself to persistence technology and makes coordination with outbox and inventory awkward. `reserve()` mutates only **in-memory state**; the use case asks the adapter to persist it alongside related changes.

Each `Order` instance is restored separately per operation; never share one mutable singleton entity across multiple transactions.

## 7. Application Contracts: Output Result, Scoped Ports, and UoW

### 7.1. Input Boundary / Result

~~~ts
// application/reserve-stock-contract.ts
export type VerifiedActor = Readonly<{
  tenantId: string;
  customerId: string;
  permissions: readonly string[];
}>;

export type ReserveOrderStockInput = Readonly<{
  orderId: string;
  actor: VerifiedActor;
}>;

export type ReserveOrderStockResult =
  | Readonly<{
      ok: true;
      orderId: string;
      outcome: "RESERVED" | "ALREADY_RESERVED";
    }>
  | Readonly<{
      ok: false;
      code:
        | "INVALID_INPUT"
        | "FORBIDDEN"
        | "NOT_FOUND"
        | "NOT_RESERVABLE"
        | "INSUFFICIENT_STOCK"
        | "CONFLICT"
        | "DEPENDENCY_UNAVAILABLE";
    }>;

export interface ReserveOrderStockInputBoundary {
  execute(input: ReserveOrderStockInput):
    Promise<ReserveOrderStockResult>;
}
~~~

### 7.2. Ports Participating in One Transaction

~~~ts
// application/reservation-unit-of-work.ts
import type { Order } from "../domain/order";

export type LoadedOrder = Readonly<{
  order: Order;
  version: number;
}>;

export interface TxOrderRepository {
  findInTenant(
    orderId: string,
    tenantId: string,
  ): Promise<LoadedOrder | null>;

  // Conditional update checking tenant/owner/status/version.
  // true only when the write statement matches exactly one row.
  markReservedIfVersion(args: {
    orderId: string;
    tenantId: string;
    customerId: string;
    expectedVersion: number;
  }): Promise<boolean>;
}

export interface TxInventoryRepository {
  // Atomic UPDATE: returns false if SKU missing or insufficient stock.
  reserveAvailable(args: {
    tenantId: string;
    sku: string;
    quantity: number;
  }): Promise<boolean>;
}

export type OrderStockReservedEvent = Readonly<{
  eventId: string;
  type: "OrderStockReserved";
  tenantId: string;
  orderId: string;
  actorId: string;
  occurredAtEpochMs: number;
}>;

export interface TxOutboxWriter {
  append(event: OrderStockReservedEvent): Promise<void>;
}

export interface ReservationTxScope {
  readonly orders: TxOrderRepository;
  readonly inventory: TxInventoryRepository;
  readonly outbox: TxOutboxWriter;
}

export interface ReservationUnitOfWork {
  /**
   * All ports in scope share the same transaction.
   * Callback resolves => commit; throws => rollback.
   * run() resolves only after commit succeeds.
   * Do not use scope after callback completes.
   */
  run<T>(
    work: (scope: ReservationTxScope) => Promise<T>,
  ): Promise<T>;
}

export interface Clock {
  nowEpochMs(): number;
}
export interface EventIdGenerator {
  next(): string;
}

export class ReservationStoreUnavailable extends Error {}
export class ReservationTransientAbort extends Error {}
export class ReservationStoreMisconfigured extends Error {}
export class CorruptReservationData extends Error {}
export class ReservationCommitUnknown extends Error {}
~~~

**Design property:** `ReservationTxScope` exposes no `query(sql)`, `client`, `save(any)`, or provider API. Ports are named after capabilities. They are implemented by scoped SQL adapters yet **declared in application**.

`Clock` and `EventIdGenerator` are small ports giving unit tests deterministic values. They need no SQL transaction. When retrying an entire transaction, consider generating the event ID **once per logical command** to avoid creating multiple IDs for the same intent, and design dedicated idempotency where appropriate.

### 7.3. Commit Ownership Belongs to the UoW, Not Scoped Repositories

`TxOrderRepository.markReservedIfVersion()` states only that **the write statement matched inside the transaction**, not yet claiming durable persistence in the database. **Only `ReservationUnitOfWork.run()` commits to success after commit.** That is why the scoped method returns a `boolean` for matched rows, while the final `RESERVED` result is delivered only when `run()` resolves.

Never let a scoped repository call `COMMIT` on its own, as subsequent calls could no longer roll everything back.

## 8. Interactor: UoW Callback + Typed Abort for Rollback

### 8.1. Abort Signal Belongs Strictly to Application

~~~ts
// application/reserve-order-stock.ts
import { OrderNotReservable } from "../domain/order";
import type {
  ReserveOrderStockInput,
  ReserveOrderStockResult,
  ReserveOrderStockInputBoundary,
} from "./reserve-stock-contract";
import {
  ReservationStoreUnavailable,
  ReservationTransientAbort,
  type ReservationUnitOfWork,
  type Clock, type EventIdGenerator,
} from "./reservation-unit-of-work";

type AbortCode = "INSUFFICIENT_STOCK" | "CONFLICT";

class AbortReservation extends Error {
  constructor(public readonly code: AbortCode) {
    super(code);
  }
}

export class ReserveOrderStock
  implements ReserveOrderStockInputBoundary {

  constructor(
    private readonly unitOfWork: ReservationUnitOfWork,
    private readonly clock: Clock,
    private readonly eventIds: EventIdGenerator,
  ) {}

  async execute(
    input: ReserveOrderStockInput,
  ): Promise<ReserveOrderStockResult> {
    if (!input ||
        typeof input.orderId !== "string" ||
        !input.orderId.trim() ||
        !input.actor ||
        typeof input.actor.tenantId !== "string" ||
        !input.actor.tenantId.trim() ||
        typeof input.actor.customerId !== "string" ||
        !input.actor.customerId.trim() ||
        !Array.isArray(input.actor.permissions)) {
      return { ok: false, code: "INVALID_INPUT" };
    }
    if (!input.actor.permissions.includes("order:reserve-stock")) {
      return { ok: false, code: "FORBIDDEN" };
    }

    // Generated once per logical invocation, not per SQL retry.
    const eventId = this.eventIds.next();
    const now = this.clock.nowEpochMs();

    try {
      return await this.unitOfWork.run(async (tx) => {
        const loaded = await tx.orders.findInTenant(
          input.orderId, input.actor.tenantId,
        );
        if (loaded === null ||
            loaded.order.tenantId !== input.actor.tenantId ||
            loaded.order.customerId !== input.actor.customerId) {
          return { ok: false, code: "NOT_FOUND" } as const;
        }

        if (loaded.order.status === "RESERVED") {
          return {
            ok: true,
            orderId: loaded.order.id,
            outcome: "ALREADY_RESERVED",
          } as const;
        }

        try {
          loaded.order.reserve();
        } catch (error) {
          if (error instanceof OrderNotReservable) {
            return { ok: false, code: "NOT_RESERVABLE" } as const;
          }
          throw error;
        }

        // After the first line, writes may have occurred. From here on,
        // any logic failure needing rollback MUST THROW, never return {ok:false}.
        for (const line of loaded.order.lines) {
          const reserved = await tx.inventory.reserveAvailable({
            tenantId: loaded.order.tenantId,
            sku: line.sku,
            quantity: line.quantity,
          });
          if (!reserved) {
            throw new AbortReservation("INSUFFICIENT_STOCK");
          }
        }

        const updated = await tx.orders.markReservedIfVersion({
          orderId: loaded.order.id,
          tenantId: loaded.order.tenantId,
          customerId: loaded.order.customerId,
          expectedVersion: loaded.version,
        });
        if (!updated) {
          throw new AbortReservation("CONFLICT");
        }

        await tx.outbox.append({
          eventId,
          type: "OrderStockReserved",
          tenantId: loaded.order.tenantId,
          orderId: loaded.order.id,
          actorId: input.actor.customerId,
          occurredAtEpochMs: now,
        });

        // Do not promise success yet when callback resolves:
        // UoW adapter must finish committing before run() resolves.
        return {
          ok: true,
          orderId: loaded.order.id,
          outcome: "RESERVED",
        } as const;
      });
    } catch (error) {
      // Catch OUTSIDE run() => UoW already handled rollback before rethrowing.
      if (error instanceof AbortReservation) {
        return { ok: false, code: error.code };
      }
      if (error instanceof ReservationStoreUnavailable) {
        return { ok: false, code: "DEPENDENCY_UNAVAILABLE" };
      }
      if (error instanceof ReservationTransientAbort) {
        // A retry decorator may have exhausted attempts.
        return { ok: false, code: "DEPENDENCY_UNAVAILABLE" };
      }
      // Misconfigured, corrupt, or unknown commit:
      // outer error boundary handles; never blindly map to NOT_FOUND.
      throw error;
    }
  }
}
~~~

### 8.2. Read the Placement of `return` and `throw` Carefully

| Branch | Any Writes Before Branch? | How Callback Exits | UoW Outcome |
| --- | --- | --- | --- |
| Order not found / wrong owner. | No. | `return NOT_FOUND`. | Safe to commit empty read-only transaction. |
| Order already `RESERVED`. | No. | `return ALREADY_RESERVED`. | Commits with no writes. |
| Order `CANCELLED`. | No. | `return NOT_RESERVABLE`. | Commits with no writes. |
| First SKU short before any successful update. | Maybe not, yet don't rely on it. | `throw AbortReservation`. | Rollback. |
| Third SKU short after two SKUs reserved. | Yes. | `throw AbortReservation`. | Rolls back the two prior changes. |
| Order version changed after read. | May have reserved some SKUs. | `throw AbortReservation("CONFLICT")`. | Rolls back inventory. |
| Outbox insert fails. | Yes. | Exception escapes callback. | Rolls back inventory + order. |
| Callback returns `RESERVED` and commit succeeds. | Yes. | Resolves, UoW commits. | Success. |
| Commit fails after callback resolves. | Yes. | `run()` rejects. | Never returns `RESERVED`; classifies state. |

**Easy-to-miss detail:** an entity mutated in memory before UoW rollback does not mean the database wrote it. Never let that scoped entity **escape and be reused** after an abort, as it still holds `status="RESERVED"` in RAM. The use case returns pure data results, never entity references.

### 8.3. Event ID Does Not Replace an Idempotency Key

`eventId` is created once per `execute()` invocation. If a request is resent after a timeout, that may be a **new `execute()` call** with a different `eventId`. Checking `RESERVED` state prevents creating a new outbox row once the prior call committed, yet is not a general idempotency protocol for all workflows.

For external operations that charge money or place holds, you need a stable idempotency key per **business intent**, typically tied to actor and operation and stored/reconciled transactionally. The outbox may emit the same event multiple times on worker retries, so consumers must handle **at-least-once delivery**.

## 9. SQL Transaction Adapter: One Session, One Commit, One Scope

The example below uses a **hypothetical driver interface** to make structure explicit without tying to a specific ORM. A real implementation can use a PostgreSQL transaction client, TypeORM `QueryRunner`, Prisma interactive transactions, or an equivalent transaction API **entirely in the outer ring**.

### 9.1. Driver Abstraction Lives in Infrastructure

~~~ts
// infrastructure/sql/sql-transaction-host.ts
export type SqlQueryResult<T> = Readonly<{
  rows: readonly T[];
  rowCount: number; // Normalized by driver adapter.
}>;

export interface SqlTxSession {
  query<T>(
    sql: string,
    params: readonly unknown[],
  ): Promise<SqlQueryResult<T>>;
}

export interface SqlTransactionHost {
  /**
   * Host opens transaction, provides session pinned to same connection,
   * awaits callback, COMMITs on resolve, ROLLBACKs on throw.
   * Promise resolves only after COMMIT succeeds.
   * Driver errors are normalized to SqlDriverFailure.
   */
  withTransaction<T>(
    work: (session: SqlTxSession) => Promise<T>,
  ): Promise<T>;
}

export class SqlDriverFailure extends Error {
  constructor(
    readonly code: string | null,
    readonly phase:
      | "begin"
      | "statement"
      | "commit"
      | "rollback",
    readonly outcomeUnknown: boolean,
  ) {
    super("SQL driver error"); // Contains no raw SQL or PII.
  }
}
~~~

**This is not yet executable `BEGIN`/`COMMIT` code:** `SqlTransactionHost` is an infrastructure wrapper that must be implemented and tested against the real driver. The contract states the callback uses one session/connection, commits after callback, rolls back on throw, and cleans up. Never assume every ORM performs these exact steps just because a method is named `transaction`.

### 9.2. A UoW Adapter Constructs Scoped Repositories Sharing the Session

~~~ts
// infrastructure/sql/sql-reservation-unit-of-work.ts
import type {
  ReservationUnitOfWork, ReservationTxScope,
} from "../../application/reservation-unit-of-work";
import {
  ReservationStoreUnavailable,
  ReservationTransientAbort,
  ReservationStoreMisconfigured,
  ReservationCommitUnknown,
} from "../../application/reservation-unit-of-work";
import {
  SqlDriverFailure, type SqlTransactionHost,
} from "./sql-transaction-host";
import { SqlTxOrderRepository } from "./sql-tx-order-repository";
import { SqlTxInventoryRepository } from "./sql-tx-inventory-repository";
import { SqlTxOutboxWriter } from "./sql-tx-outbox-writer";

function classifyDriverFailure(error: unknown): Error {
  if (!(error instanceof SqlDriverFailure)) {
    // Includes application AbortReservation and programming errors:
    // pass straight through; do not disguise as a database failure.
    return error instanceof Error ? error : new Error("Unknown error");
  }

  if ((error.phase === "commit" || error.phase === "rollback") &&
      error.outcomeUnknown) {
    return new ReservationCommitUnknown();
  }
  if (error.code === "42501" || error.code === "28P01") {
    return new ReservationStoreMisconfigured();
  }
  if (error.code === "40001" || error.code === "40P01") {
    return new ReservationTransientAbort();
  }
  // Illustrative subset of PostgreSQL SQLSTATE codes.
  if (error.code === "08001" ||
      error.code === "08006" ||
      error.code === "57P01") {
    return new ReservationStoreUnavailable();
  }
  // Unknown error code: outer handler must preserve observability;
  // never guess insufficient stock or version conflict.
  return new Error("Storage transaction failure");
}

export class SqlReservationUnitOfWork
  implements ReservationUnitOfWork {
  constructor(private readonly host: SqlTransactionHost) {}

  async run<T>(
    work: (scope: ReservationTxScope) => Promise<T>,
  ): Promise<T> {
    try {
      return await this.host.withTransaction(async (session) => {
        let active = true;
        const requireActive = () => {
          if (!active) {
            throw new Error("Transaction scope has ended");
          }
        };

        const scope: ReservationTxScope = {
          orders: new SqlTxOrderRepository(session, requireActive),
          inventory: new SqlTxInventoryRepository(session, requireActive),
          outbox: new SqlTxOutboxWriter(session, requireActive),
        };

        try {
          return await work(scope);
        } finally {
          active = false; // Do not use scope after callback.
        }
      });
    } catch (error) {
      throw classifyDriverFailure(error);
    }
  }
}
~~~

`SqlTxOrderRepository`, `SqlTxInventoryRepository`, and `SqlTxOutboxWriter` are described in the next section. They receive **the exact single `session`** created by the UoW. No repository pulls from another connection pool and commits outside the scope.

**Why catch outside `withTransaction`?** The host has already rolled back if the callback threw, or attempted commit if the callback resolved. The outer catch only **translates driver errors**. If the error is application `AbortReservation`, the adapter must let it pass through untouched so application can map it after rollback.

**Important note on commit failures:** in some DBs, a serialization failure reported at `COMMIT` confirms the transaction did not commit; a **network error losing the ACK** at `COMMIT` time can leave the state unknown. Hence `outcomeUnknown` must be classified by the driver wrapper based on its evidence—**never classify every commit error as "not committed."**

### 9.3. Never Share One Connection Across Concurrent Requests

Each `run()` must acquire an **independent** transaction/session from the pool. A singleton `SqlReservationUnitOfWork` can be safe if it holds only a **stateless/thread-safe host**; never store `this.currentSession` where requests overwrite it. Sessions are provisioned **inside each invocation's callback** and released after commit/rollback.

If an implementation uses `AsyncLocalStorage`/ambient transactions, review context propagation, async callbacks, background tasks, and nested scopes carefully. "Implicit session passing" can feel convenient, yet hides which repositories participate in the transaction and makes out-of-scope operations harder to catch.

## 10. Scoped Repositories: Atomic Statements in the Right Place

In the PostgreSQL example, all operations use **the same `SqlTxSession`**. SQL statements live inside adapters and never leak into the UoW port.

### 10.1. Reading Order + Lines in the Same Session

~~~ts
// infrastructure/sql/sql-tx-order-repository.ts
import { Order, InvalidOrder } from "../../domain/order";
import type {
  TxOrderRepository, LoadedOrder,
} from "../../application/reservation-unit-of-work";
import type { SqlTxSession } from "./sql-transaction-host";
import {
  CorruptReservationData,
} from "../../application/reservation-unit-of-work";

type RawOrder = {
  id: unknown;
  tenant_id: unknown;
  customer_id: unknown;
  status: unknown;
  version: unknown;
};
type RawLine = { sku: unknown; quantity: unknown };

function asText(value: unknown): string {
  if (typeof value !== "string" || !value.trim()) {
    throw new CorruptReservationData();
  }
  return value;
}

function asSafeInt(value: unknown): number {
  // Some PostgreSQL drivers return BIGINT as a string.
  if (typeof value === "string" &&
      /^(0|[1-9]\d*)$/.test(value)) {
    const n = BigInt(value);
    if (n > BigInt(Number.MAX_SAFE_INTEGER)) {
      throw new CorruptReservationData();
    }
    return Number(n);
  }
  if (typeof value !== "number" ||
      !Number.isSafeInteger(value) || value < 0) {
    throw new CorruptReservationData();
  }
  return value;
}

export class SqlTxOrderRepository implements TxOrderRepository {
  constructor(
    private readonly sql: SqlTxSession,
    private readonly requireActive: () => void,
  ) {}

  async findInTenant(
    orderId: string, tenantId: string,
  ): Promise<LoadedOrder | null> {
    this.requireActive();
    const header = await this.sql.query<RawOrder>(
      "SELECT id, tenant_id, customer_id, status, version " +
      "FROM orders WHERE id = $1 AND tenant_id = $2",
      [orderId, tenantId],
    );
    if (header.rows.length === 0) return null;
    if (header.rows.length !== 1) throw new CorruptReservationData();
    const row = header.rows[0];
    const id = asText(row.id);
    const ownerTenant = asText(row.tenant_id);

    const lines = await this.sql.query<RawLine>(
      "SELECT sku, quantity FROM order_lines " +
      "WHERE order_id = $1 AND tenant_id = $2 ORDER BY sku",
      [id, ownerTenant],
    );
    try {
      const order = Order.restore({
        id,
        tenantId: ownerTenant,
        customerId: asText(row.customer_id),
        status: row.status as "PLACED", // Domain validates at runtime.
        lines: lines.rows.map((line) => ({
          sku: asText(line.sku),
          quantity: asSafeInt(line.quantity),
        })),
      });
      const version = asSafeInt(row.version);
      if (version >= Number.MAX_SAFE_INTEGER) {
        throw new CorruptReservationData();
      }
      return { order, version };
    } catch (error) {
      if (error instanceof InvalidOrder) throw new CorruptReservationData();
      throw error;
    }
  }

  async markReservedIfVersion(args: {
    orderId: string;
    tenantId: string;
    customerId: string;
    expectedVersion: number;
  }): Promise<boolean> {
    this.requireActive();
    const result = await this.sql.query<never>(
      "UPDATE orders SET status = 'RESERVED', " +
      "version = version + 1 " +
      "WHERE id = $1 AND tenant_id = $2 AND customer_id = $3 " +
      "AND status = 'PLACED' AND version = $4",
      [
        args.orderId, args.tenantId,
        args.customerId, args.expectedVersion,
      ],
    );
    if (result.rowCount !== 0 && result.rowCount !== 1) {
      throw new CorruptReservationData();
    }
    return result.rowCount === 1; // Not yet committed.
  }
}
~~~

**Adapter note:** `row.status as "PLACED"` is a type assertion, not runtime validation. `Order.restore` still validates the enum; on failure it throws `InvalidOrder`, which the adapter translates to `CorruptReservationData`. You can replace the assertion with a `parseOrderState` parser in the adapter for clearer semantics. Never use type assertions to blindly trust driver data.

**Avoid N+1 line queries** across many orders: the current use case loads **one order**, so one header query + one lines query is bounded. If batch-reserving hundreds of orders, design a batching port matching the need instead of looping one query per order inside a long transaction.

### 10.2. Reserving Inventory with Conditional `UPDATE`

~~~ts
// infrastructure/sql/sql-tx-inventory-repository.ts
import type {
  TxInventoryRepository,
} from "../../application/reservation-unit-of-work";
import type { SqlTxSession } from "./sql-transaction-host";
import {
  CorruptReservationData,
} from "../../application/reservation-unit-of-work";

export class SqlTxInventoryRepository
  implements TxInventoryRepository {
  constructor(
    private readonly sql: SqlTxSession,
    private readonly requireActive: () => void,
  ) {}

  async reserveAvailable(args: {
    tenantId: string;
    sku: string;
    quantity: number;
  }): Promise<boolean> {
    this.requireActive();
    if (!Number.isSafeInteger(args.quantity) ||
        args.quantity <= 0) {
      throw new TypeError("Invalid quantity");
    }
    const result = await this.sql.query<never>(
      "UPDATE inventory " +
      "SET reserved = reserved + $3 " +
      "WHERE tenant_id = $1 AND sku = $2 " +
      "AND on_hand - reserved >= $3",
      [args.tenantId, args.sku, args.quantity],
    );
    if (result.rowCount !== 0 && result.rowCount !== 1) {
      throw new CorruptReservationData();
    }
    return result.rowCount === 1;
  }
}
~~~

`UPDATE ... WHERE on_hand - reserved >= quantity` evaluates the condition at **database write time**, rather than splitting into `SELECT available` followed by an unconditional `UPDATE`. Under PostgreSQL with proper locking and transaction semantics, competing transactions on the same inventory row cannot oversell available stock if all write paths follow the same constraints and conditional updates.

**Real-design check:** enforce `on_hand >= 0`, `reserved >= 0`, `reserved <= on_hand` in the database and ensure all inventory-adjustment paths protect the invariant too. If quantities support fractional units or exceed `Number.MAX_SAFE_INTEGER`, use an appropriate Value Object/decimal instead of assuming `number` is always exact.

### 10.3. Writing to the Transactional Outbox

~~~ts
// infrastructure/sql/sql-tx-outbox-writer.ts
import type {
  TxOutboxWriter, OrderStockReservedEvent,
} from "../../application/reservation-unit-of-work";
import type { SqlTxSession } from "./sql-transaction-host";
import {
  CorruptReservationData,
} from "../../application/reservation-unit-of-work";

export class SqlTxOutboxWriter implements TxOutboxWriter {
  constructor(
    private readonly sql: SqlTxSession,
    private readonly requireActive: () => void,
  ) {}

  async append(event: OrderStockReservedEvent): Promise<void> {
    this.requireActive();
    if (!event.eventId.trim() ||
        !event.orderId.trim() ||
        !event.tenantId.trim() ||
        !event.actorId.trim() ||
        !Number.isSafeInteger(event.occurredAtEpochMs)) {
      throw new TypeError("Invalid outbox event");
    }
    const result = await this.sql.query<never>(
      "INSERT INTO outbox " +
      "(event_id, tenant_id, event_type, payload_json) " +
      "VALUES ($1, $2, $3, $4)",
      [
        event.eventId,
        event.tenantId,
        event.type,
        JSON.stringify(event),
      ],
    );
    if (result.rowCount !== 1) {
      throw new CorruptReservationData();
    }
  }
}
~~~

**There are no calls to Kafka, email, or carrier SDKs in these three scoped repositories.** The UoW guarantees atomicity **only across order, inventory, and outbox rows** in the same database. A separate worker delivers events after commit and handles retries/dedup for delivery.

### 10.4. Why Must Repositories Share the Same Connection?

If `SqlTxOrderRepository` opens transaction A, `SqlTxInventoryRepository` uses autocommit B, and `SqlTxOutboxWriter` uses transaction C, the three **share no atomicity**. Naming `UnitOfWork` in application cannot fix this configuration bug. An integration test forcing outbox failure after inventory updated must prove **everything** rolls back, even across three separate repositories.

## 11. Schema and Database Constraints Supporting Transactions

A minimal PostgreSQL schema, **illustrative only**:

~~~sql
CREATE TABLE orders (
    tenant_id TEXT NOT NULL,
    id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (
        status IN ('PLACED', 'RESERVED', 'CANCELLED')
    ),
    version BIGINT NOT NULL DEFAULT 0 CHECK (version >= 0),
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE order_lines (
    tenant_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    sku TEXT NOT NULL,
    quantity BIGINT NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (tenant_id, order_id, sku),
    FOREIGN KEY (tenant_id, order_id)
        REFERENCES orders(tenant_id, id)
);

CREATE TABLE inventory (
    tenant_id TEXT NOT NULL,
    sku TEXT NOT NULL,
    on_hand BIGINT NOT NULL CHECK (on_hand >= 0),
    reserved BIGINT NOT NULL CHECK (
        reserved >= 0 AND reserved <= on_hand
    ),
    PRIMARY KEY (tenant_id, sku)
);

CREATE TABLE outbox (
    event_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    event_type TEXT NOT NULL,
    payload_json JSONB NOT NULL,
    published_at TIMESTAMPTZ NULL
);
~~~

Columns, types, and keys are examples only. Real products also need created/updated timestamps, correlation IDs, actor audit fields, retention, partitioning, outbox statuses, security, and business-appropriate foreign keys.

### 11.1. Constraints Do Not Replace Domain Policy

`CHECK(reserved <= on_hand)` guards a data invariant right inside the DB; `Order.reserve()` decides which state transitions are valid. They complement each other. SQL constraints throw errors if another code path bypasses the domain, yet **never turn the database into the sole place making business decisions**.

### 11.2. Controlling Lock Order to Reduce Deadlocks

Two concurrent orders reserving the same SKUs in opposite order can deadlock:

~~~text
Tx A: locks SKU-X → waits for SKU-Y
Tx B: locks SKU-Y → waits for SKU-X
~~~

One way to reduce the risk is reserving SKUs in **the same deterministic order** across all transactions. In the interactor, replace the loop with:

~~~ts
const sortedLines = [...loaded.order.lines].sort(
  (a, b) => a.sku < b.sku ? -1 : a.sku > b.sku ? 1 : 0,
);
for (const line of sortedLines) {
  const reserved = await tx.inventory.reserveAvailable({
    tenantId: loaded.order.tenantId,
    sku: line.sku,
    quantity: line.quantity,
  });
  if (!reserved) {
    throw new AbortReservation("INSUFFICIENT_STOCK");
  }
}
~~~

This ordering uses explicit code-unit SKU comparison and can be aligned with database/collation ordering if needed. **Consistent sorting reduces deadlocks without guaranteeing complete elimination** because indexes, foreign keys, triggers, and other transactions still exist.

### 11.3. Short Transactions, Never Hold Locks Across External I/O

Perform only necessary DB operations inside a transaction. Never do this:

~~~ts
await uow.run(async (tx) => {
  await tx.inventory.reserveAvailable(...);
  await paymentSdk.chargeCard(...); // External HTTP, does not roll back with DB.
  await sendEmail(...);             // Does not roll back when DB rolls back.
});
~~~

Network calls prolong locks, increase timeout risk, and break atomic commitments. Replace them with a **transactional outbox**, or a **saga / process manager** when multiple services must coordinate; design compensation and idempotency per domain rules.

## 12. Isolation, Locking, and Concurrency Control

### 12.1. Isolation Levels Are Not "Turn On `SERIALIZABLE` and Done"

| Isolation (Overview) | What Helps | Caveats to Watch |
| --- | --- | --- |
| **READ COMMITTED** | Each statement sees committed data; common with relatively low contention. | Two `SELECT`s can see different snapshots; naive read-check-write races easily. |
| **REPEATABLE READ** | Useful when multiple reads need a stable snapshot within one transaction. | Behavior and serialization-conflict detection vary by DB; never assume it stops every business anomaly on every engine. |
| **SERIALIZABLE** | Stronger guarantee of serial equivalence when properly supported by the engine. | May require retrying aborted transactions; higher contention/cost; never replaces idempotency or external integration. |

Isolation level names **do not guarantee identical behavior across all DBMSs**. Choose based on invariants and your actual driver's mechanics. For example, relying on **conditional `UPDATE`** for inventory and **optimistic versioning** for orders protects both contention points right at write time, while the transaction keeps changes across tables atomic.

### 12.2. Stock-Then-Write Checks Are Not Enough

Wrong:

~~~sql
SELECT on_hand, reserved
FROM inventory
WHERE tenant_id = :tenantId AND sku = :sku;

-- If client sees available >= quantity, run unconditional UPDATE:
UPDATE inventory
SET reserved = reserved + :quantity
WHERE tenant_id = :tenantId AND sku = :sku;
~~~

Two transactions can both read the stale available count and both increment `reserved`. If DB constraints protect it, one statement fails; without constraints, inventory goes negative. A sounder approach uses a **conditional `UPDATE`** on the same row checking affected row count, or a locking strategy proven suitable.

### 12.3. Optimistic Versioning Guards Order State

This statement:

~~~sql
UPDATE orders
SET status = 'RESERVED', version = version + 1
WHERE tenant_id = :tenantId
  AND id = :orderId
  AND customer_id = :customerId
  AND status = 'PLACED'
  AND version = :expectedVersion;
~~~

must affect **exactly one row** to count as a match. If someone else moved the order to `CANCELLED` or bumped `version`, it returns `false`; the interactor **throws `AbortReservation("CONFLICT")`** so all SKUs reserved in the transaction roll back.

**Every write path modifying the same order must increment `version` consistently.** A job updating status without incrementing `version` breaks optimistic concurrency commitments.

### 12.4. When to Use `SELECT ... FOR UPDATE`?

When you must read-decide-modify several rows across steps that cannot be expressed cleanly via conditional `UPDATE`, lock rows:

~~~sql
SELECT id, status, version
FROM orders
WHERE tenant_id = :tenantId AND id = :orderId
FOR UPDATE;
~~~

Locks must sit inside the transaction in a stable order. They do not lock the whole system or unrelated tables, and can increase wait times. Choosing optimistic vs. pessimistic locking depends on contention, invariant enforcement, and DB mechanics; **never conflate the two**.

## 13. Failures, Rollbacks, and Indeterminate Commit Outcomes

### 13.1. Distinguishing Three Outcomes

| Event | Safe Conclusion | Handling |
| --- | --- | --- |
| Callback throws `AbortReservation` and DB rollback is confirmed. | No writes in the transaction committed. | Map to `INSUFFICIENT_STOCK` or `CONFLICT`. |
| DB reports serialization abort and confirms transaction was aborted. | Transaction did not commit. | May retry **the entire transaction** per policy, not just one query. |
| Connection drops while sending `COMMIT` with no ACK received. | **Uncertain** whether DB committed or not. | `ReservationCommitUnknown`, reconcile via state/idempotency; never claim certain rollback. |

**Never classify every timeout as "rolled back."** If the server committed while the client lost the response, blind retries can produce duplicate events or side effects in other workflows.

### 13.2. Which Errors Should Become Business Results?

- `AbortReservation("INSUFFICIENT_STOCK")`: known business case and rollback finished → result.
- `AbortReservation("CONFLICT")`: optimistic conflict after partial writes → result.
- `ReservationStoreUnavailable`: use case may return `DEPENDENCY_UNAVAILABLE` if API policy allows; do not claim commit definitely did not happen in every case.
- `ReservationTransientAbort`: transaction confirmed uncommitted due to serialization/deadlock; may retry the full callback within bounds before returning `DEPENDENCY_UNAVAILABLE`.
- `ReservationStoreMisconfigured`: service credentials/schema issue → outer error handler/monitoring; never disguise as customer `FORBIDDEN`.
- `CorruptReservationData`: DB data violates contract → internal fault; never return `NOT_FOUND`.
- `ReservationCommitUnknown`: do not report success, yet **also do not conclude business failure**; route to reconciliation.

### 13.3. Should `run()` Be Retried Automatically?

A retry policy can fit deadlocks or serialization aborts confirmed **uncommitted**. However, retrying the entire callback will:

- Reload entities.
- Recompute conditions.
- Re-invoke scoped repositories.
- Add load and lock contention.

Ensure the callback performs no network calls, mutates no global state, leaks no entity references outside the transaction, and produces no non-rollbackable external effects. Cap attempt counts, use backoff and deadlines. Avoid retrying `INSUFFICIENT_STOCK`/`NOT_RESERVABLE` or bad credentials. For **commit unknown** errors, never auto-retry as if rollback were certain; use reconciliation/idempotency instead.

### 13.4. Failed Rollbacks Must Be Recorded

If the callback throws `AbortReservation` yet the connection drops during rollback, the adapter may not know whether the transaction actually terminated. The transaction host must classify errors per driver/connection, log safely, and clean up; never return `INSUFFICIENT_STOCK` claiming a stronger rollback guarantee than evidence supports.

A good wrapper distinguishes **callback exceptions**, **SQL statement failures**, **commit failures**, and **rollback failures**. It must never accidentally swallow the original callback error or use a catch-all turning everything into `CONFLICT`.

## 14. What Does Transactional Outbox Solve—and What Doesn't It Solve?

Suppose the interactor does:

~~~ts
await tx.orders.markReservedIfVersion(...);
await emailGateway.sendReservationNotice(...);
~~~

The email can be sent even if the DB rolls back; or the DB commits and sending email fails. No SQL transaction automatically rolls back an already-sent email.

**Transactional outbox** splits this into:

~~~mermaid
sequenceDiagram
  participant API as Input Adapter
  participant UC as ReserveOrderStock
  participant UOW as ReservationUnitOfWork
  participant DB as SQL DB
  participant WORKER as Outbox Worker
  participant BROKER as Message Broker
  API->>UC: execute(input)
  UC->>UOW: run(callback)
  UOW->>DB: BEGIN
  UOW->>DB: UPDATE inventory
  UOW->>DB: UPDATE orders
  UOW->>DB: INSERT outbox
  UOW->>DB: COMMIT
  DB-->>UOW: commit confirmed
  UOW-->>UC: result
  UC-->>API: RESERVED
  WORKER->>DB: read committed outbox
  WORKER->>BROKER: publish(event)
  BROKER-->>WORKER: ACK
  WORKER->>DB: mark outbox delivered
~~~

The diagram shows **runtime flow**, not import direction. The outbox worker sees only committed rows. It can crash **after publishing but before marking delivered**, thus redelivering the same event. Consumers must deduplicate by `eventId` or process idempotently.

### 14.1. Outbox Commits to Persisting Intent, Not Exactly-Once Delivery

| Guarantee | Does Outbox Help? | Notes |
| --- | --- | --- |
| Order state and event to deliver are saved in the same tx. | Yes, if outbox shares the DB transaction. | No events emitted for uncommitted state. |
| Worker never sees uncommitted outbox rows. | Per DB isolation. | Worker reads only committed rows. |
| Broker is guaranteed to receive exactly once. | **Not guaranteed automatically.** | Lost ACKs/crashes can lead to duplicates. |
| Consumer executes side effect exactly once. | **Not guaranteed automatically.** | Requires idempotency/unique constraints/dedup. |
| An HTTP request to payment provider rolls back with DB. | **No.** | Needs saga/compensation or dedicated protocol. |

If you must reserve stock and charge payment in another service, the order DB's transaction solves only **local atomicity**. A saga defines steps, timeouts, and compensating actions, yet **compensation is not like ACID rollback**: it is a new business action that can fail and must be monitored.

## 15. Implementing a Transaction Host with Connection Pinning

To see `withTransaction()` concretely, inspect a hypothetical wrapper for a driver shaped like `pg.Pool`. The code uses only infrastructure interfaces; **never bring these types into application**.

### 15.1. Host Performing `BEGIN`, Callback, `COMMIT`, or `ROLLBACK`

~~~ts
// infrastructure/sql/pg-like-transaction-host.ts
import type {
  SqlTransactionHost, SqlTxSession, SqlQueryResult,
} from "./sql-transaction-host";
import { SqlDriverFailure } from "./sql-transaction-host";

type RawDbResult<T> = Readonly<{
  rows: readonly T[];
  rowCount: number | null;
}>;
interface PgLikeClient {
  query<T = never>(
    sql: string, params?: readonly unknown[],
  ): Promise<RawDbResult<T>>;
  release(): void;
}
interface PgLikePool {
  connect(): Promise<PgLikeClient>;
}

function sqlState(error: unknown): string | null {
  if (!error || typeof error !== "object") return null;
  const code = (error as { code?: unknown }).code;
  return typeof code === "string" ? code : null;
}

function definiteCommitAbort(code: string | null): boolean {
  // PostgreSQL example: serialization failure / deadlock abort.
  return code === "40001" || code === "40P01";
}

export class PgLikeTransactionHost implements SqlTransactionHost {
  constructor(private readonly pool: PgLikePool) {}

  async withTransaction<T>(
    work: (session: SqlTxSession) => Promise<T>,
  ): Promise<T> {
    let client: PgLikeClient;
    try {
      client = await this.pool.connect();
    } catch (error) {
      throw new SqlDriverFailure(sqlState(error), "begin", false);
    }

    try {
      try {
        await client.query("BEGIN");
      } catch (error) {
        throw new SqlDriverFailure(sqlState(error), "begin", false);
      }

      const session: SqlTxSession = {
        async query<R>(
          sql: string, params: readonly unknown[],
        ): Promise<SqlQueryResult<R>> {
          try {
            const result = await client.query<R>(sql, params);
            if (result.rowCount === null) {
              throw new Error("Driver omitted row count");
            }
            return {
              rows: result.rows,
              rowCount: result.rowCount,
            };
          } catch (error) {
            throw error instanceof SqlDriverFailure
              ? error
              : new SqlDriverFailure(
                  sqlState(error), "statement", false,
                );
          }
        },
      };

      let value: T;
      try {
        value = await work(session);
      } catch (original) {
        try {
          await client.query("ROLLBACK");
        } catch (rollbackError) {
          // Do not return business error as though rollback were certain.
          throw new SqlDriverFailure(
            sqlState(rollbackError), "rollback", true,
          );
        }
        throw original; // Preserve AbortReservation / driver failure.
      }

      try {
        await client.query("COMMIT");
        return value; // Succeed ONLY AFTER COMMIT.
      } catch (commitError) {
        const code = sqlState(commitError);
        throw new SqlDriverFailure(
          code, "commit", !definiteCommitAbort(code),
        );
      }
    } finally {
      client.release();
    }
  }
}
~~~

**What this illustrative code demonstrates:**

- One `pool.connect()` call acquires a dedicated connection; all scoped queries execute through that `client`.
- Callback throws → host sends `ROLLBACK`, then forwards the original exception if rollback is confirmed.
- Callback resolves → host sends `COMMIT`, **awaits `COMMIT` success**, and only then returns `value`.
- `finally` releases the connection even when exceptions occur.
- When `COMMIT` returns an error that proves the transaction aborted, the wrapper records a confirmed abort; when connection drops without an ACK, it marks `outcomeUnknown=true` so application does not assume rollback.

This is a **teaching wrapper** and does not handle every edge case of a real PostgreSQL driver (releasing broken connections back to pool, protocol errors, cancellations, timeouts, whether to send `ROLLBACK` after a failed `COMMIT`, connection health checks, instrumentation). Never copy verbatim into production without verifying driver contracts and integration tests.

### 15.2. Distinguishing Rollback Errors from Commit Errors

An error inside the callback **before `COMMIT`** with a database-confirmed `ROLLBACK` usually lets us conclude the transaction did not commit. However, an ambiguous error **while sending `COMMIT`** cannot be turned into "rolled back" merely by issuing `ROLLBACK` afterward—the server may already have executed `COMMIT` while the ACK was lost. The system must **reconcile**.

Even after the connection is released, the adapter's `SqlDriverFailure` remains purely a **technical error code**; application sees `ReservationCommitUnknown` or a technology-neutral fault, never `pg.DatabaseError`.

### 15.3. Never Mask an Unrelated Error as a Driver Failure

`SqlTxSession.query` in the illustration classifies only errors originating from `client.query`. Domain checks and `AbortReservation` inside the callback are not turned into SQL errors. With a real driver, separate query failures from mapping failures clearly: **row corruption is not a lost connection**, and application exceptions are not SQLSTATE codes.

## 16. UoW Lifecycle: Scope, Nested Transactions, and Async Tasks

### 16.1. Never Use Scope After `run` Ends

Wrong:

~~~ts
let leaked: ReservationTxScope | undefined;

await unitOfWork.run(async (tx) => {
  leaked = tx;
  return "OK";
});

// Attempting to access a committed/closed session:
await leaked!.inventory.reserveAvailable({
  tenantId: "T-1", sku: "SKU-A", quantity: 1,
});
~~~

`ReservationTxScope` is valid only inside the callback. The adapter example includes `requireActive()` to catch some misuse. However, a simple flag cannot catch every operation kicked off **before the callback resolves without being awaited**.

### 16.2. Never Spawn Fire-and-Forget Work Inside a Transaction

Wrong:

~~~ts
await unitOfWork.run(async (tx) => {
  // Unawaited promise; callback may resolve and COMMIT prematurely.
  void tx.outbox.append(event);
  return "DONE";
});
~~~

A transaction manager cannot guarantee participation/rollback for an unawaited promise. Callers **must await all I/O** belonging to the transaction:

~~~ts
await unitOfWork.run(async (tx) => {
  await tx.outbox.append(event);
  return "DONE";
});
~~~

Do not automatically reach for `Promise.all` across multiple writes on **one connection**: many drivers/transaction clients do not support concurrent commands on one session as expected, and lock/rollback ordering becomes unpredictable. Sequential awaits are usually better when steps depend on earlier ones.

### 16.3. A Singleton UoW Is Safe Only If It Holds No Current Session

A singleton `SqlReservationUnitOfWork` holding only a stateless `SqlTransactionHost` or pool can be safe. Conversely:

~~~ts
class UnsafeSingletonUnitOfWork {
  private currentSession: SqlTxSession | null = null;
  // Request A and B can overwrite this field.
}
~~~

If scoped repositories read `currentSession` from a singleton field, A's query can run inside B's transaction. That breaks isolation of both data and commit/rollback, much like a presenter sharing `lastViewModel`.

Creating a session per `run` and passing it **explicitly through scoped repository constructors** eliminates that risk.

### 16.4. Nested Transactions and Savepoints

A use case may call a sub-service that calls `unitOfWork.run()` itself. This situation **is non-trivial**:

- If the inner UoW opens a new transaction on another connection, it **commits independently**; outer rollback cannot undo it.
- If they share one transaction, an inner `COMMIT` must not commit the whole transaction before outer work finishes.
- If using **`SAVEPOINT`**, rolling back the inner section has different semantics from an independent transaction and requires driver/DB support.

Viable strategies:

1. **Forbid nested UoWs** inside the same workflow; sub-services accept `ReservationTxScope` or scoped ports passed from the outer use case.
2. Provide an **ambient transaction scope** with guards and explicit ownership; harder under complex async control flows.
3. Define explicit savepoint semantics if partial rollback of a sub-operation is genuinely needed.

In this lesson, we choose **one outer UoW** owned by `ReserveOrderStock`; pure business helpers and scoped repositories **never open new transactions**.

### 16.5. Transaction Timeouts and Request Cancellation

An HTTP client disconnecting does not mean the database rolled back. When using `AbortSignal` or deadlines, the adapter must know at which phases the driver supports cancellation; once `COMMIT` is sent, the client no longer waiting does not prove the operation failed.

Systems must specify max deadlines, connection pool acquisition timeouts, lock timeouts, and how to interpret success/unknown errors. Never shove `req.signal` or HTTP client objects into the domain; pass a **deadline/cancellation abstraction** if the use case genuinely needs a stopping policy.

## 17. UoW and Retries: Reuse the Same Logical Command Without Mixing Side Effects

### 17.1. Retrying at the Full-Transaction Level

When `SqlReservationUnitOfWork` hits `40001` (serialization failure confirming transaction abort), retrying **a single `UPDATE`** is usually insufficient. The transaction aborted; reload data and rerun the callback in a fresh transaction.

A retry decorator can wrap the UoW:

~~~ts
// Conceptual code; never apply to unknown commits.
class RetryableUnitOfWork implements ReservationUnitOfWork {
  constructor(
    private readonly inner: ReservationUnitOfWork,
    private readonly maxAttempts: number,
  ) {}

  async run<T>(
    work: (scope: ReservationTxScope) => Promise<T>,
  ): Promise<T> {
    for (let attempt = 1; attempt <= this.maxAttempts; attempt++) {
      try {
        return await this.inner.run(work);
      } catch (error) {
        if (!(error instanceof ReservationTransientAbort) ||
            attempt === this.maxAttempts) {
          throw error;
        }
        // Backoff + jitter + deadline belong in a real implementation.
      }
    }
    throw new Error("Unreachable branch");
  }
}
~~~

`ReservationTransientAbort` is a technology-neutral error type on the application port; the SQL adapter raises it **only when there is proof the transaction aborted**, never mapping `ReservationCommitUnknown` to it. This snippet illustrates only the retry boundary—not a production implementation—since it omits backoff, deadlines, and cancellation policies.

**Key question:** can the callback safely run multiple times? Harmless logs might duplicate; sending emails, charging cards, or mutating globals can cause harm. In this example, DB writes roll back together, `eventId` is generated **before `run()`**, and no external SDKs are called inside the callback.

### 17.2. Retrying `CONFLICT` Differs from Retrying Transient Aborts

`CONFLICT` from an optimistic version mismatch after the order changed is a business outcome needing **reload and intent re-evaluation**, not a transient database error. Never blindly retry with the old snapshot to "force success."

`INSUFFICIENT_STOCK` is also not a signal for the transaction manager to retry 100 times. If the product supports backorders, that is a **different business workflow** (waiting for restock, reservation timeouts, queues), not infinite technical retries.

### 17.3. Idempotency When Commit Outcome Is Unknown

Suppose the database committed yet connection dropped while returning the ACK. The client calls `ReserveOrderStock` again:

- If it reads the order as `RESERVED` with valid authorization, the use case returns `ALREADY_RESERVED` without creating a new outbox event.
- If it sees `PLACED`, rerunning may be considered per contract and inventory state.
- If it cannot re-read, maintain **unknown** status, notify appropriately, and reconcile operationally.

This is **order-state-based** idempotency in a one-way example. For resource-creation or payment APIs, reading state alone is usually insufficient; store an **`operationId`/idempotency key** alongside the outcome with uniqueness enforced, including response replay.

## 18. When One Transaction Cannot Span Every Component

### 18.1. Multiple Databases in One Workflow

An order in database A and a loyalty-points account in database B do not automatically share a transaction just because both repositories sit in `ReservationTxScope`. If two connections/DBs lack a distributed transaction protocol with explicit guarantees, a local UoW **cannot promise all-or-nothing**.

Options:

- Redesign ownership so changes truly requiring atomicity live in one database/aggregate boundary where feasible.
- Use **outbox + event-driven workflows**, eventual consistency, and idempotent consumers.
- Use a **saga / process manager** with persisted step states, timeouts, and compensation.
- Use distributed transactions / 2PC only when technology and requirements genuinely accept their complexity, availability, and operational costs.

Never chain two sequential local transactions and name the class `DistributedUnitOfWork`, because failing between commits still leaves partial state.

### 18.2. Integrating an External Payment Gateway

For example, placing an order that charges a card via a payment SDK:

~~~text
Local DB transaction: save order + outbox "PaymentRequested"
        ↓ after COMMIT
Worker/process manager: call payment provider with idempotency key
        ↓
Local DB transaction: save payment outcome + update order + outbox
~~~

This is a **multi-step, eventual-consistency** process, not a single ACID transaction spanning two services. Define policies for holding stock when payment fails, times out, or webhooks arrive twice, plus compensation/release mechanisms.

### 18.3. A Saga Is Not a System-Wide Rollback Command

A compensation such as **release reservation** is a new business operation that can fail if inventory changed. Therefore, a saga must store state, retry, deduplicate, enforce time limits, alert, and support reconciliation. Application/domain must define what compensation means; adapters only execute DB/SDK calls.

## 19. Comparing Implementation Approaches in Practice

| Criterion | Atomic Operation Port | UoW Callback Port | Ambient Transaction / `AsyncLocalStorage` |
| --- | --- | --- | --- |
| Use case controls multi-repo scope. | Limited; pre-packaged operation. | **Explicit and direct.** | Possible, though scope is often hidden. |
| Application knows concrete driver. | No, if port is clean. | No, if scope uses interfaces only. | Not necessarily, yet easy to leak tx context APIs. |
| Ease of unit-testing callback logic. | Needs meaningful fake operations. | Good with fake UoW and scoped ports. | Harder to trace implicit context. |
| Connection lifecycle. | Adapter owns. | UoW adapter owns. | Context manager/DI owns; needs careful control. |
| Avoiding accidental nested transactions. | Good if operation is self-contained. | Needs outer-owner convention. | Harder if inner services start their own tx. |
| Risk of business logic slipping into SQL adapter. | Higher if operation grows overly broad. | Lower since interactor orchestrates explicitly. | Depends on coding style; easy to hide coupling. |
| Best suited for | Single atomic SQL-tuned operation. | Multiple scoped capabilities committing together. | Large frameworks with reliable, well-tested tx contexts. |

**There is no rule that "every use case must have a UoW class."** The best choice is the smallest port that fully expresses the business commitment and keeps dependency direction clean. When a use case needs only one `UPDATE ... WHERE version=?`, an atomic repository method suffices; when coordinating order, inventory, and outbox, a callback UoW makes the boundary explicit.

## 20. Unit Testing Domain and Application: Rollback Needs a Transaction-Aware Fake

A mock merely checking `uow.run` was called **is not enough**. For the branch where a SKU runs out after earlier writes, the fake UoW should **stage changes**: commit the copy if the callback resolves, discard it if it throws. This is a small simulator for testing the interactor, not a substitute for database transactions.

### 20.1. Unit Test the Entity First

~~~ts
// domain/order.test.ts (illustrated with node:assert)
import { strict as assert } from "node:assert";
import { Order, OrderNotReservable, InvalidOrder } from "./order";

const snapshot = {
  id: "ORDER-7",
  tenantId: "TENANT-1",
  customerId: "CUSTOMER-1",
  status: "PLACED" as const,
  lines: [
    { sku: "SKU-A", quantity: 2 },
    { sku: "SKU-B", quantity: 3 },
  ],
};

const order = Order.restore(snapshot);
order.reserve();
assert.equal(order.status, "RESERVED");
assert.throws(() => order.reserve(), OrderNotReservable);

const cancelled = Order.restore({
  ...snapshot, status: "CANCELLED",
});
assert.throws(() => cancelled.reserve(), OrderNotReservable);
assert.equal(cancelled.status, "CANCELLED");

assert.throws(() => Order.restore({
  ...snapshot,
  lines: [
    { sku: "SKU-A", quantity: 2 },
    { sku: "SKU-A", quantity: 3 },
  ],
}), InvalidOrder);
~~~

Domain tests start no database, transaction manager, or message broker. Quota/limit bugs in domain logic must be caught here, not solely in SQL integration tests.

### 20.2. Fake UoW with Staged Commit and Rollback

~~~ts
// application/reserve-order-stock.test.ts
import { strict as assert } from "node:assert";
import { Order, type OrderState } from "../domain/order";
import { ReserveOrderStock } from "./reserve-order-stock";
import type {
  ReservationUnitOfWork, ReservationTxScope,
  OrderStockReservedEvent,
} from "./reservation-unit-of-work";

type FakeState = {
  status: OrderState;
  version: number;
  reserved: Record<string, number>;
  outbox: OrderStockReservedEvent[];
};

class InMemoryReservationUow implements ReservationUnitOfWork {
  state: FakeState = {
    status: "PLACED",
    version: 7,
    reserved: { "SKU-A": 0, "SKU-B": 0 },
    outbox: [],
  };
  onHandB = 10;
  forceConflict = false;
  failOutbox = false;
  commits = 0;
  rollbacks = 0;

  async run<T>(
    work: (scope: ReservationTxScope) => Promise<T>,
  ): Promise<T> {
    // Staging: one shared draft across all scoped ports.
    const draft: FakeState = {
      status: this.state.status,
      version: this.state.version,
      reserved: { ...this.state.reserved },
      outbox: [...this.state.outbox],
    };
    const self = this;
    const scope: ReservationTxScope = {
      orders: {
        async findInTenant(id, tenantId) {
          if (id !== "ORDER-7" || tenantId !== "TENANT-1") {
            return null;
          }
          return {
            order: Order.restore({
              id: "ORDER-7",
              tenantId: "TENANT-1",
              customerId: "CUSTOMER-1",
              status: draft.status,
              lines: [
                { sku: "SKU-A", quantity: 2 },
                { sku: "SKU-B", quantity: 3 },
              ],
            }),
            version: draft.version,
          };
        },
        async markReservedIfVersion(args) {
          if (self.forceConflict ||
              args.tenantId !== "TENANT-1" ||
              args.customerId !== "CUSTOMER-1" ||
              args.orderId !== "ORDER-7" ||
              draft.status !== "PLACED" ||
              args.expectedVersion !== draft.version) {
            return false;
          }
          draft.status = "RESERVED";
          draft.version += 1;
          return true;
        },
      },
      inventory: {
        async reserveAvailable(args) {
          if (args.tenantId !== "TENANT-1") return false;
          const onHand = args.sku === "SKU-A" ? 10 :
            args.sku === "SKU-B" ? self.onHandB : 0;
          const current = draft.reserved[args.sku] ?? 0;
          if (onHand - current < args.quantity) return false;
          draft.reserved[args.sku] = current + args.quantity;
          return true;
        },
      },
      outbox: {
        async append(event) {
          if (self.failOutbox) throw new Error("Injected outbox fault");
          draft.outbox.push(event);
        },
      },
    };

    try {
      const result = await work(scope);
      this.state = draft; // Fake COMMIT after callback.
      this.commits++;
      return result;
    } catch (error) {
      this.rollbacks++; // Discard draft => fake ROLLBACK.
      throw error;
    }
  }
}

const actor = {
  tenantId: "TENANT-1",
  customerId: "CUSTOMER-1",
  permissions: ["order:reserve-stock"],
};
const request = { orderId: "ORDER-7", actor };
const clock = { nowEpochMs: () => 20_000 };
const ids = { next: () => "EVENT-7" };
~~~

**This fake assumes sequential single-process execution**, does not lock across processes, lacks SQL isolation, cannot crash, and cannot reproduce lost commit ACKs. It suffices for unit testing **interactor branch selection and rollback requests**, yet only real DB integration tests prove actual atomicity.

### 20.3. When Second SKU Is Short, First SKU Must Roll Back

~~~ts
// Same test file, reusing helpers/variables from section 20.2.
const insufficient = new InMemoryReservationUow();
insufficient.onHandB = 2; // SKU-B needs 3.

const result = await new ReserveOrderStock(
  insufficient, clock, ids,
).execute(request);

assert.deepEqual(result, {
  ok: false,
  code: "INSUFFICIENT_STOCK",
});
assert.equal(insufficient.state.status, "PLACED");
assert.equal(insufficient.state.version, 7);
assert.deepEqual(insufficient.state.reserved, {
  "SKU-A": 0,
  "SKU-B": 0,
});
assert.equal(insufficient.state.outbox.length, 0);
assert.equal(insufficient.rollbacks, 1);
assert.equal(insufficient.commits, 0);
~~~

If the interactor wrongly did `return {ok:false}` after reserving SKU-A, the fake would **commit the draft** and the zero-reserved assertion would fail. That is a very specific regression test for the **Result-pattern-does-not-auto-rollback** trap.

### 20.4. When Outbox Fails, No Stock May Remain Held or Order Changed

~~~ts
const failure = new InMemoryReservationUow();
failure.failOutbox = true;

await assert.rejects(
  new ReserveOrderStock(failure, clock, ids).execute(request),
  /Injected outbox fault/,
);

assert.equal(failure.state.status, "PLACED");
assert.equal(failure.state.version, 7);
assert.equal(failure.state.reserved["SKU-A"], 0);
assert.equal(failure.state.reserved["SKU-B"], 0);
assert.equal(failure.state.outbox.length, 0);
assert.equal(failure.rollbacks, 1);
~~~

The test injects an outbox error at the end of the callback and verifies **no partial write survives** in the fake. It **does not prove** the real SQL transaction rolled back; integration tests must trigger a real outbox error (e.g., constraint/trigger/test double driver) and re-read all tables.

### 20.5. Successful Commit and Replay Create No Duplicate Events

~~~ts
const success = new InMemoryReservationUow();
const useCase = new ReserveOrderStock(success, clock, ids);

assert.deepEqual(await useCase.execute(request), {
  ok: true,
  orderId: "ORDER-7",
  outcome: "RESERVED",
});
assert.equal(success.state.status, "RESERVED");
assert.equal(success.state.version, 8);
assert.deepEqual(success.state.reserved, {
  "SKU-A": 2,
  "SKU-B": 3,
});
assert.equal(success.state.outbox.length, 1);

assert.deepEqual(await useCase.execute(request), {
  ok: true,
  orderId: "ORDER-7",
  outcome: "ALREADY_RESERVED",
});
assert.equal(success.state.outbox.length, 1);
assert.deepEqual(success.state.reserved, {
  "SKU-A": 2,
  "SKU-B": 3,
});
~~~

In a real application, repeated requests still go through authentication, authorization, and a real UoW. `ALREADY_RESERVED` avoids double reservation after **a saved commit**; if a workflow needs request-ID idempotency, add a contract storing outcomes by operation key.

### 20.6. Conflict After Some Holds Must Also Roll Back

~~~ts
const conflictUow = new InMemoryReservationUow();
conflictUow.forceConflict = true;

assert.deepEqual(
  await new ReserveOrderStock(
    conflictUow, clock, ids,
  ).execute(request),
  { ok: false, code: "CONFLICT" },
);
assert.deepEqual(conflictUow.state.reserved, {
  "SKU-A": 0, "SKU-B": 0,
});
assert.equal(conflictUow.state.outbox.length, 0);
assert.equal(conflictUow.rollbacks, 1);
~~~

For an unauthorized actor, assert the UoW **is never called**, and for an order in another tenant return `NOT_FOUND`. Use fakes with counters to verify **no writes happen before authorization checks**.

## 21. Adapter Contract and Integration Tests: Proving Real Transactions

A fake UoW can "roll back" merely by dropping a copy. That does not prove concrete PostgreSQL repositories share a connection, SQL locking works, or real `COMMIT` waits properly. Hence tests against a database matching the deployment environment are needed.

### 21.1. Minimum Test Matrix

| Scenario | What Must Be Proven | Test Type |
| --- | --- | --- |
| SKU A sufficient, SKU B short. | Neither A nor B reserved increases, order stays `PLACED`, outbox empty. | Use case fake + DB integration. |
| Order version changes between read and write. | Stock rolls back, outbox not written. | Concurrency integration. |
| Outbox insert violates constraint. | Transaction rolls back order + inventory. | DB integration. |
| SQL adapter callback returns success yet `COMMIT` fails. | `run()` does not resolve success. | Transaction host integration / fault injection. |
| SQL statement fails while callback throws. | `ROLLBACK` called; original error not swallowed. | Adapter test. |
| DB permission error. | `ReservationStoreMisconfigured`, not `FORBIDDEN`. | Error mapping + conditional integration. |
| Callback throws `AbortReservation`. | UoW rolls back then rethrows **that exact signal**. | Adapter contract test. |
| Session used after callback. | Guard rejects or driver errors clearly. | Adapter lifecycle test. |
| Two requests reserve same low-stock SKU. | No oversell; at most permitted orders commit. | Concurrency DB integration. |
| Two requests reserve same order. | At most one `PLACED→RESERVED` transition; never two matching outbox events. | Concurrency DB integration. |
| Worker delivers outbox event twice. | Consumer dedups / idempotent by `eventId`. | Worker contract / integration. |
| Lost ACK right at `COMMIT`. | Does not assume rollback; reconciliation path exists. | Controlled fault-injection / chaos test. |

### 21.2. Integration Test Rolling Back Across Three Tables

With a dedicated test database:

1. Insert order `PLACED` version 7 with two line items.
2. Insert inventory with sufficient SKU-A and insufficient SKU-B.
3. Run `ReserveOrderStock.execute()`.
4. Assert result `INSUFFICIENT_STOCK`.
5. Using **a fresh connection**, read `inventory.reserved`, `orders.status/version`, and `outbox`.
6. Verify `reserved` is still 0, order is still `PLACED`/version 7, and no outbox event exists.

**Why read with a fresh connection?** To prove the **committed/rolled-back state visible outside the transaction**, rather than reading stale session/staging data.

### 21.3. Injecting an Outbox Error After Inventory and Order Updated

Use a constraint or test-only adapter fault injection so `INSERT outbox` fails. Expectation:

~~~text
BEGIN
UPDATE inventory SKU-A       -- affects 1 row, uncommitted
UPDATE inventory SKU-B       -- affects 1 row, uncommitted
UPDATE orders                -- affects 1 row, uncommitted
INSERT outbox                -- FAIL
ROLLBACK                     -- all changes discarded
~~~

Re-read all tables from another connection. If any repository used autocommit outside the transaction, the test will catch modified `reserved` or `status` despite outbox failing.

### 21.4. Concurrency Testing with Barriers Instead of Lucky Sleeps

Suppose only 3 units of SKU-X are available and two independent orders each request 2 units. Using two separate connections/transactions concurrently:

1. T1 and T2 start from the same stock state.
2. T1 reserves SKU-X via conditional `UPDATE` without committing yet.
3. T2 tries reserving SKU-X on another connection; depending on DB/isolation, T2 blocks, hits a serialization abort, or returns 0 rows after T1 commits.
4. T1 commits successfully; T2 must not commit a reservation pushing `reserved > on_hand`.
5. Inspect `RESERVED` order count, inventory, outbox, and versions.

Use barriers, driver hooks, or testcontainers for deterministic scheduling; never rely on `sleep(10)` to order execution. Under `SERIALIZABLE`, tests must accept abort/retry error types per contract, yet **never allow overselling or partial state**.

### 21.5. Testing Unknown `COMMIT` Cannot Be Faked with Arbitrary `throw`

If a fake `run` throws before `COMMIT`, that models a known rollback/failure; it **does not resemble** losing an ACK after server `COMMIT`. A real fault test must simulate connection loss right at `COMMIT`, or test the SQL wrapper with `outcomeUnknown=true`, verifying the outer handler/reconciliation **does not assert rollback**.

When real network fault injection is unavailable, state test limitations honestly. Never use fake unit tests to claim the system proved exactly-once or full distributed fault recovery.

### 21.6. Architecture Tests Guarding the Dependency Rule

Static constraints to verify:

- `domain` imports no `infrastructure`, ORM, SQL transaction client, HTTP, or message broker.
- `application` imports only `domain` and inner-ring ports/contracts.
- `SqlReservationUnitOfWork` depends on the `ReservationUnitOfWork` interface, **not vice versa**.
- HTTP adapter sees only `ReserveOrderStockInputBoundary`; no `PrismaClient`/`pg.Pool` in handlers.
- `OrderStockReservedEvent` is contract data, not a Kafka SDK message.
- No circular imports `application → sql-adapter → application concrete implementation`; the composition root wires both sides.

Static import tests do not prove rollback or isolation, yet prevent infrastructure logic from drifting into use cases across refactors.

## 22. Common Design Mistakes When Applying Unit of Work

### 22.1. Creating a Transaction per Repository Call

~~~ts
await inventoryRepo.reserve(...); // Commits tx 1 on its own.
await orderRepo.markReserved(...); // Commits tx 2 on its own.
await outboxRepo.append(...);      // Commits tx 3 on its own.
~~~

No joint atomicity. Move all three into **the same transaction scope** or an appropriate atomic operation port.

### 22.2. Use Case Importing the ORM's Transaction Client

~~~ts
import type { Prisma } from "@prisma/client";
type AppTx = Prisma.TransactionClient; // Wrong dependency direction.
~~~

Renaming the file holding the type to `application/ports.ts` is not enough; the port still depends on Prisma. Declare application-owned capabilities, and let the Prisma adapter translate.

### 22.3. Returning `ok:false` After Writes Have Occurred

~~~ts
return uow.run(async (tx) => {
  await tx.inventory.reserveAvailable(...);
  return { ok: false, code: "OUT_OF_STOCK" };
});
~~~

If the callback resolves, the UoW may commit. **Throw abort** after partial writes, or use an explicit `Abort`/`Commit` protocol supported by the UoW.

### 22.4. Catching Exceptions Inside the Callback and Continuing

~~~ts
return uow.run(async (tx) => {
  try {
    await tx.outbox.append(event);
  } catch (error) {
    logger.warn("Ignoring outbox error");
  }
  return { ok: true };
});
~~~

If outbox is a required part of the transaction, swallowing the error and committing state without an event breaks the commitment. Logging is fine, yet the error must trigger rollback or an equivalent safeguard—never accidentally become "partial success."

### 22.5. Opening a Transaction and Sending HTTP/Payment/Email

External I/O in a transaction extends locks, fails to roll back with the DB, and risks side effects before commit is known. Use outbox/sagas or redraw boundaries.

### 22.6. Using a Singleton `currentSession` Field

Request A's session can be overwritten by B; rollbacks/commits can hit the wrong connection. Use per-invocation local sessions/transactions and pass sessions explicitly to scoped repositories.

### 22.7. Nested Transaction "Committing Separately" Inside an Outer UoW

An inner DB transaction on a different connection can commit even when the outer transaction rolls back. Define an explicit outer transaction owner and forbid helpers from opening new transactions when joint atomicity is required.

### 22.8. Fake UoW Performing No Rollback

A fake that merely calls the callback and writes straight to a shared map gives false confidence about the contract. Unit tests should simulate staging and rollback or assert operations; DB integration tests remain mandatory to prove real behavior.

### 22.9. Treating Deadlocks / Serialization Aborts as Customer Version Conflicts

Deadlocks stem from database lock scheduling, not necessarily from a client sending a stale version. You can perform bounded retries of **the entire transaction** when abort is confirmed, rather than automatically returning `CONFLICT` asking users to refresh the UI.

### 22.10. Reading Timeout Errors as "Unwritten"

A lost ACK on `COMMIT` does not prove rollback. Return `ReservationCommitUnknown` or equivalent and use proper idempotency/reconciliation, never re-emitting non-rollbackable side effects.

### 22.11. Letting Scoped Repositories Return Live Entities After Commit

Entities/ORM proxies still attached to a closed transaction can lazy-load or be mutated outside boundaries. Return immutable application DTOs, or confine entities to the transaction; never leak sessions/query builders to views/controllers.

### 22.12. Turning Every SQL Exception into One Business Code

`StoreMisconfigured` is not actor `FORBIDDEN`; `CorruptReservationData` is not `NOT_FOUND`; SQL constraint/serialization failures must be classified by context, never by fragile message parsing.

### 22.13. Using `SERIALIZABLE` to Replace All Domain Invariants

Strong isolation does not define who may reserve stock, which statuses are valid, idempotency, outboxes, or authorization. Domain/use cases still own policies, while SQL guards write-time races.

### 22.14. Promising "Exactly Once" Merely Because an Outbox Exists

An outbox stores **the intent to emit events** in the same DB transaction. Workers can publish duplicates after crashes; consumers still need idempotent processing or dedup per contract. Never equate DB atomicity with broker delivery.

## 23. Roadmap for Refactoring Scattered Transactions into an Explicit UoW

Suppose legacy code looks like:

~~~ts
// Wrong: three repositories commit independently, then send email directly.
async function reserveOrder(orderId: string) {
  await inventoryService.reserveLines(orderId);
  await orderRepository.setReserved(orderId);
  await emailClient.sendReserved(orderId);
  return { ok: true };
}
~~~

Refactor in order:

1. **Identify invariants to uphold:** stock, order state, and outbox must commit/roll back together; email/fulfillment are post-commit side effects.
2. **Document current behavior and failure modes:** third SKU short, version conflict, DB failure, outbox failure, cross-tenant actor, retried requests.
3. **Write a test reproducing partial success:** reserve SKU-A then fail SKU-B; order/outbox must stay unchanged.
4. **Extract policy into domain:** `Order.reserve()` and stock rules; stop letting service adapters decide states.
5. **Define input boundary / DTOs:** actor from trusted source, `orderId`, HTTP/SQL-neutral result codes.
6. **Design scoped output ports:** `TxOrderRepository`, `TxInventoryRepository`, `TxOutboxWriter` with clear postconditions.
7. **Choose atomic port vs. UoW callback:** based on how many capabilities the use case coordinates and needed transaction control.
8. **Implement UoW adapter sharing one session:** wrapper manages transaction begin/commit/rollback and cleanup; no singleton session fields.
9. **Replace SQL read-check-write with conditional `UPDATE`/locking:** protect available stock and order version.
10. **Add outbox inside the same transaction:** never touch the network before commit.
11. **Fix control flow:** `return` before writes is safe; rolling back after writes requires `throw` or an explicit abort protocol.
12. **Classify driver failures:** transient abort, unavailable, misconfigured, corrupt, and unknown commit.
13. **Test layer by layer:** domain units, staged fake UoW use case tests, SQL adapter contracts, DB rollback/concurrency.
14. **Inspect runtime behavior:** isolation level, pool lifetime, lock times, timeouts, query plans, commit ACKs.
15. **Shrink controllers:** call only the input boundary and map results; never touch transaction clients directly.
16. **Delete old paths:** leave no route reserving outside the UoW or sending email directly.
17. **Set up observability/reconciliation:** request IDs, event IDs, rollback counts, transient aborts, commit unknowns, and outbox lag—without logging PII.

### 23.1. Recording the Architectural Decision

A short ADR might read:

~~~text
Decision: ReserveOrderStock uses ReservationUnitOfWork.run(callback).
Atomic scope: inventory rows + order status/version + outbox row.
Port owner: application; SQL implementation: infrastructure.
Commit semantics: run resolves only after database COMMIT confirmed.
Abort semantics: callback throws => rollback; result failure returned
                 after earlier write is forbidden by convention.
Concurrency: conditional stock UPDATE, order version CAS.
External actions: worker consumes outbox after commit.
Retry: confirmed serialization/deadlock abort only, bounded.
Unknown COMMIT: special fault; reconcile, do not blindly retry.
Validation: fake staged UoW + real database integration tests.
Alternative considered: one atomic SQL operation port.
~~~

The ADR captures **technical commitments and rationale for the abstraction**, preventing future ORM swaps or accidental autocommit repositories from eroding atomicity.

## 24. Hands-On Exercises

### Exercise A — Choosing UoW vs. Atomic Repository Method

Use case 1 only updates a profile's email with `UPDATE profiles WHERE id = ... AND version = ...`. Use case 2 reserves stock across 3 SKUs, changes order state, and writes an outbox row.

**Prompt:** for each use case, choose the least complex output port that still fulfills all commitments.

**Hint:** the single profile update can use one atomic repository method. Multi-repository stock reservation plus outbox fits a UoW callback or a genuinely comprehensive atomic operation port, keeping transaction clients out of the use case.

### Exercise B — Distinguishing `return` Failure from `throw` Abort

Inside `uow.run()`, the callback called `reserveAvailable(SKU-A)` successfully. Calling `reserveAvailable(SKU-B)` returned `false`. A developer wrote `return { ok:false, code:"INSUFFICIENT_STOCK" }`.

**Prompt:** what can happen and how do you fix it?

**Hint:** because the callback resolves, the UoW will commit the `SKU-A` reservation. After writing, throw `AbortReservation` so the UoW rolls back; catch **outside `run()`** and map to a result, or use a transaction API with an explicit `Abort` protocol.

### Exercise C — Three Repositories, Three Connections

`OrdersRepository` uses a transaction on connection A; `InventoryRepository` borrows autocommit connection B from the pool; `OutboxWriter` writes on connection C.

**Prompt:** why is the `UnitOfWork.run()` interface not enough, and which test catches it?

**Hint:** interface names do not merge transactions. All three scoped adapters must share **the same session/connection**. Force outbox insert to fail after stock/order updates, then query all tables from another connection; zero changes may remain committed.

### Exercise D — Optimistic Locking and Overselling

Two customers both reserve two units of `SKU-A` when only three remain. Both transactions read `available=3` and then run unconditional `reserved = reserved + 2`.

**Prompt:** identify the race and propose protective SQL.

**Hint:** use `UPDATE inventory SET reserved=reserved+:q WHERE ... AND on_hand-reserved>=:q` with row-count checks and proper transaction semantics, plus check constraints. At most one request may commit if the combined total exceeds stock.

### Exercise E — Outbox Fails After Order Changed

Inventory and order updates succeed inside the transaction, yet `INSERT outbox` violates a unique constraint.

**Prompt:** expected status/order, inventory, and outbox after handling?

**Hint:** callback throws, entire transaction rolls back. Order returns to `PLACED`, `reserved` returns to prior value, no new event exists. Never catch the error and return `RESERVED`.

### Exercise F — Email Inside a Transaction

A developer proposes:

~~~ts
await uow.run(async (tx) => {
  await tx.orders.markReservedIfVersion(...);
  await emailClient.send(...);
  await tx.outbox.append(...);
});
~~~

**Prompt:** state two risks and propose an alternative design.

**Hint:** email cannot roll back if the DB rolls back; network calls prolong locks/transactions. Replace with outbox in the same DB transaction and post-commit worker with retries/dedup.

### Exercise G — Nested Transaction in a Sub-Service

Interactor A opens a UoW and calls service B. B opens a new connection, writes a ledger entry, and commits; then A throws and rolls back.

**Prompt:** why is the ledger entry still present and how do you fix it?

**Hint:** B's transaction is independent, so outer rollback does not undo it. Make A the owner and pass scoped ports to B, or design an atomic operation inside the same DB UoW. If two separate services are involved, consider sagas/outbox instead of promising local ACID.

### Exercise H — Serialization Failure vs. Timeout at `COMMIT`

Two failures: (1) DB explicitly returns `40001` confirming the transaction aborted; (2) connection drops after sending `COMMIT` without an ACK.

**Prompt:** when can you retry the full transaction, and when must you reconcile first?

**Hint:** case (1) can use bounded retries if the callback is safe and budget remains. Case (2) has an unknown commit outcome; use idempotency/re-reads/reconciliation rather than assuming certain rollback.

### Exercise I — Fake Tests Do Not Prove Real Rollback

Unit tests using an in-memory staging fake pass with `rollbacks=1` and unchanged stock. The real SQL adapter calls `inventoryRepo.reserve` with autocommit.

**Prompt:** which test is missing?

**Hint:** a real DB integration test injecting failure after some writes and reading back from a fresh connection. Verify transaction/session identity and that order, inventory, and outbox all roll back together.

### Exercise J — Request Cancelled After Database Committed

The HTTP client closes the connection while the service is sending `COMMIT`. The server still commits, yet the response never reaches the client. The client resends the operation.

**Prompt:** propose safe behavior for `ReserveOrderStock` and note the solution's limits.

**Hint:** the retry reads the order as `RESERVED` and returns `ALREADY_RESERVED` without reserving again or emitting a new event. More complex workflows need a durable `operationId`/idempotency key; never assume every disconnected request rolled back.

### Exercise K — Using `SERIALIZABLE` for Everything

A team wants to set the highest isolation level on every query, skipping versions, inventory checks, and retry testing.

**Prompt:** critique this proposal.

**Hint:** `SERIALIZABLE` increases contention and serialization aborts without replacing domain policy, authorization, conditional updates, outbox, or idempotency. Choose isolation per invariant, measure on a real DB, and implement retry handling for confirmed aborts.

### Exercise L — Wrong Dependency Direction

A use case defines:

~~~ts
import type { Prisma } from "@prisma/client";

export interface ReservationUnitOfWork {
  run<T>(fn: (db: Prisma.TransactionClient) => Promise<T>): Promise<T>;
}
~~~

**Prompt:** fix the signature to obey the Dependency Rule.

**Hint:** Application defines `ReservationTxScope` containing `TxOrderRepository`, `TxInventoryRepository`, and `TxOutboxWriter`; UoW exposes `run<T>(work:(scope:ReservationTxScope)=>Promise<T>):Promise<T>`. The Prisma adapter implements the scope in the outer ring.

### Exercise M — Controlling Rollback via Typed Outcomes

A team dislikes throwing exceptions for business rollbacks; they design `run()` taking a callback returning `{kind:"COMMIT",value}` or `{kind:"ABORT",value}`.

**Prompt:** what must the UoW contract guarantee, and which tests matter?

**Hint:** `ABORT` must roll back before returning the value; `COMMIT` returns value only after commit succeeds; driver exceptions always roll back/classify properly; scope must not be used after completion. Unit/adapter/integration tests prove both branches, especially `ABORT` after partial writes.

### Exercise N — Storage Split Across Two Databases

Orders live in DB-A, inventory in DB-B, message broker in service C. The team puts all three in a `GlobalUnitOfWork` class calling three APIs sequentially.

**Prompt:** identify the false commitment and propose alternatives.

**Hint:** one local UoW cannot grant atomicity across DB-A, DB-B, and a broker. Define ownership, sagas/outbox/eventual consistency, or a real distributed transaction protocol if supported and truly warranted. Each step needs proper idempotency and compensation.

## 25. Review Checklist for Unit of Work and Transaction Ports

- [ ] Business goal clearly identifies **which changes must commit/roll back together**.
- [ ] Transactions are not opened merely for pattern conformity; concrete atomicity or snapshot need exists.
- [ ] Application owns `ReservationUnitOfWork` and scoped port interfaces; imports no SQL/ORM.
- [ ] Domain entities know nothing about connections, transaction clients, HTTP, or brokers.
- [ ] `run()` specifies clearly: callback resolves ⇒ commit, callback throws ⇒ rollback.
- [ ] `run()` resolves **only after `COMMIT` is confirmed**, never returning success pre-commit.
- [ ] UoW adapter uses **the same connection/session** across all scoped repositories of one invocation.
- [ ] No repository auto-commits outside the transaction when the workflow needs joint atomicity.
- [ ] Scoped ports expose only application capabilities, never generic SQL query builders or ORM sessions.
- [ ] Errors after partial writes use **throw `Abort`** or an explicit abort protocol to roll back.
- [ ] Exceptions requiring rollback are never caught and swallowed inside the callback.
- [ ] Mutable entities or transaction scopes are never retained after the callback completes.
- [ ] No unawaited fire-and-forget I/O inside a transaction.
- [ ] Singleton UoWs never store `currentSession` or current actor in shared mutable state.
- [ ] Rules exist for nested UoWs, preventing unintended independent inner commits.
- [ ] Transactions have explicit deadlines/timeouts and cleanup; never hold locks waiting on network or UI.
- [ ] Inventory data is guarded by conditional `UPDATE`/locking, never blind `SELECT` then `UPDATE`.
- [ ] Order status and version are checked in the atomic SQL write statement.
- [ ] All paths mutating the aggregate update `version` consistently.
- [ ] SKUs are locked in a consistent order if helpful for reducing deadlocks.
- [ ] Database constraints guard negative values and `reserved`/`onHand` invariants per schema.
- [ ] Outbox shares the database transaction rather than sending directly to brokers/email.
- [ ] Workers/consumers support at-least-once delivery and dedup/idempotency.
- [ ] Local transactions never promise rollback of HTTP/payment/external services.
- [ ] Sagas/process managers/compensation exist when multiple resource managers share no transaction.
- [ ] Errors classify **confirmed transient aborts**, unavailable, misconfigured, corruption, and **unknown commit**.
- [ ] Business conflicts/insufficient stock are not retried infinitely; confirmed aborts retry within deadlines/backoff.
- [ ] `COMMIT` failures missing ACKs are never assumed rolled back; reconciliation exists.
- [ ] Tenant/actor authorization is checked in application and scoped in queries/updates.
- [ ] HTTP adapters never accept transaction clients, never return raw driver errors or sensitive data.
- [ ] Domain unit tests verify state transitions and invariants independently of the database.
- [ ] Use case fake UoW tests prove post-write failures cause **rollback**, not merely returning a result.
- [ ] Adapter tests verify rollback/commit semantics without swallowing original exceptions.
- [ ] DB integration tests inject outbox/stock failures after prior writes and verify all three tables roll back.
- [ ] Concurrency tests with barriers / 2 connections verify no oversell and no duplicate outbox rows.
- [ ] Commit-unknown and retry/idempotency behavior is tested as far as feasible without promising unproven exactly-once.
- [ ] Architecture/static tests enforce the Dependency Rule and keep concrete wiring in the composition root.
- [ ] Observability includes correlation IDs and rollback/abort/unknown metrics without logging SQL params/PII carelessly.
- [ ] An ADR or contract document states isolation, transaction scope, limitations, and alternatives.

## Conclusion

**A Unit of Work or transaction port is not just another name for `BEGIN`/`COMMIT`.** Its value in Clean Architecture is allowing application to **express required consistency boundaries**, while persistence adapters handle connections, locks, isolation, commits, rollbacks, and driver errors per the Dependency Rule.

With `ReserveOrderStock`, the domain decides only whether the order can move to `RESERVED`; the interactor checks the actor, coordinates repositories, and requests one transaction spanning inventory, order status, and outbox; `SqlReservationUnitOfWork` provisions scoped ports on one connection and returns success **only after commit**. If the final SKU runs short, an optimistic conflict occurs, or outbox fails, all changes must roll back—**returning `ok:false` after partial writes does not do this automatically**.

A trustworthy design must also address **indeterminate commit errors, idempotency, transaction isolation, and external side effects**. Fake UoWs help test business flows, yet only integration tests against a real DB prove the atomic commitment. Choose just enough abstraction, keep ORMs and transaction managers out of entities and use cases, and never promise ACID across systems that do not share a transaction. That is how you control transactions while keeping your **business core technology-independent, testable, and easy to change**.
