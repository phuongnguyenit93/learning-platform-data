# Representing Not Found, Conflict, and Access Errors Without Leaking Driver Exceptions

A customer updates the shipping address after an order is placed but before it is packed. The application must distinguish at least three cases: **the order does not exist or is not visible**, **someone else modified the order since the customer read it**, and **the caller lacks permission to perform the operation**. Additionally, the database may drop its connection, the driver may report missing table permissions, or it may return a lock/contention error code.

These situations **do not share the same meaning**. Yet a hastily written repository often throws `QueryFailedError`, `PrismaClientKnownRequestError`, or an SDK exception straight to the controller. The controller then parses SQL messages for substrings like `"duplicate"`, `"permission denied"`, or `"not found"` to decide HTTP 404, 403, or 409. When swapping drivers, error messages and exception classes change; returning raw errors to clients can also expose table names, SQL statements, connection details, or third-party metadata.

In **Clean Architecture**, entities and use cases own **business semantics**; repository/gateway ports defined by the inner ring describe required **outcomes and guarantees**; outer adapters translate driver/SDK error codes into **stable contracts**. Input adapters decide how errors are represented over HTTP, CLI, or workers. The **Dependency Rule** forbids application from importing ORM, SQL driver, SDK, or HTTP framework exceptions.

This lesson belongs to the **Repositories and Gateways** chapter of the Clean Architecture module, addressing the question: **How do you represent "not found", "conflict", and "access errors" while preserving information security, accurate semantics, and technology substitutability?**

After this lesson, you will be able to:

- Distinguish **expected outcomes** of an operation from **abnormal infrastructure failures**.
- Recognize differences among `NOT_FOUND`, `FORBIDDEN`, `VERSION_CONFLICT`, `NOT_EDITABLE`, and **database/SDK service-account access errors**.
- Design output ports using **discriminated unions**, named errors, and clear **postconditions**, without exporting driver exception types across boundaries.
- Write SQL adapters checking affected row counts, updating conditionally by `version`, and **accurately translating documented error codes**.
- Classify external gateway failures such as resource absent, provider conflict, expired integration tokens, and timeouts without equating them to user errors.
- Design HTTP/CLI/worker mappings with retry rules, idempotency, and hiding unauthorized resources.
- Write unit tests, adapter contract tests, and integration tests that prove **port meaning** rather than merely matching signatures.

## 1. Why Must Driver Exceptions Not Pass Into the Inner Ring?

Example:

~~~ts
// Wrong: application depends on driver and technical error messages.
import { QueryFailedError } from "typeorm";

class ChangeShippingAddress {
  async execute(input: ChangeAddressInput) {
    try {
      await dataSource.getRepository(OrderRow).update(
        { id: input.orderId },
        { shipping_address: input.address },
      );
    } catch (error) {
      if (error instanceof QueryFailedError) {
        return { httpStatus: 409, detail: error.message };
      }
      throw error;
    }
  }
}
~~~

This code mixes at least three responsibilities:

1. **Application policy:** which orders may be edited, which actors are authorized, how stale versions are handled.
2. **Persistence mechanism:** ORM, table, update statement, and driver exceptions.
3. **Presentation/transport:** HTTP status and client message.

A query error might stem from a dropped connection, missing table privileges, a deadlock, a bad schema, or a unique constraint. You cannot conclude every failure is `409 Conflict`. Changing ORMs, databases, or adding a CLI forces modifying the use case even when business rules have not changed.

Moreover, exposing `error.message` over HTTP can leak constraint names, schemas, rejected values, SQL text, or internal service names. **Never treat driver/SDK error messages as end-user display messages.**

### 1.1. Boundaries to Maintain

~~~mermaid
flowchart TB
  subgraph OUT["Outer ring: protocols and infrastructure"]
    HTTP["HTTP / CLI / Worker Adapter"]
    SQL["SQL Repository Adapter"]
    SDK["External Gateway Adapter"]
    ROOT["Composition Root"]
  end
  subgraph APP["Application"]
    IB["ChangeAddressInputBoundary"]
    UC["ChangeShippingAddress Use Case"]
    RP["ShippingAddressRepository Port"]
    GP["External Gateway Port"]
    DTO["Result / Error Contracts"]
  end
  subgraph DOM["Domain"]
    ORDER["Order Entity / Address Policy"]
  end

  HTTP --> IB
  UC -. "implements" .-> IB
  UC --> ORDER
  UC --> RP
  UC --> DTO
  SQL -. "implements" .-> RP
  SDK -. "implements" .-> GP
  ROOT --> UC
  ROOT --> SQL
  ROOT --> SDK
  ROOT --> HTTP
~~~

Arrows indicate **source-code dependencies / contract implementation relationships**. At runtime, the use case calls a repository port and the SQL adapter executes I/O, yet the use case **never imports the concrete SQL adapter**. The gateway illustrates another capability that must also translate vendor errors before returning to the inner ring.

### 1.2. A Port Is Not a Mirror of the Driver API

Do not define:

~~~ts
interface OrderRepository {
  query(sql: string, params: unknown[]): Promise<DriverQueryResult>;
}
~~~

This is merely a thin driver wrapper placed in the wrong layer. A good port states **what the use case needs**:

~~~ts
interface ShippingAddressRepository {
  findInTenant(id: string, tenantId: string):
    Promise<LoadedOrder | null>;

  updateAddressIfVersion(change: AddressChange):
    Promise<"UPDATED" | "CONFLICT">;
}
~~~

The signature states a tenant-scoped load and a conditional update. SQL/NoSQL/in-memory adapters can implement the same contract as long as they uphold **the same semantics**.

## 2. Classify Errors by Meaning, Not Exception Class Name

A helpful taxonomy:

~~~text
An application operation
  ├─ Expected business outcomes
  │   ├─ NOT_FOUND: not found within caller's visible scope
  │   ├─ FORBIDDEN: actor lacks permission for the use case
  │   ├─ NOT_EDITABLE: domain state forbids modification
  │   └─ VERSION_CONFLICT: data changed; must reload
  └─ Dependency/infrastructure incidents
      ├─ UNAVAILABLE: connection drop, transient timeout
      ├─ MISCONFIGURED: DB/SDK account lacks privileges or bad credentials
      ├─ CORRUPT_DATA: row/protocol violates contract
      └─ UNEXPECTED: unknown driver failure or programming bug
~~~

**Expected outcomes** do not have to be successes; `NOT_FOUND` and `CONFLICT` are normal branches that must be handled. **Infrastructure errors** must not be disguised as "does not exist" or "user lacks permission".

| Situation | Owner of meaning | Recommended contract | Pass raw exception to client? |
| --- | --- | --- | --- |
| ID does not exist in queried tenant. | Repository port + application. | `null` or `NOT_FOUND`. | No. |
| Actor lacks `order:change-address` permission. | Use case / authorization policy. | `FORBIDDEN`. | No. |
| ID exists but belongs to someone else. | Use case / data-access policy. | Usually masked as `NOT_FOUND` to prevent enumeration; policy-dependent. | No. |
| Order already packed. | Entity / domain. | `NOT_EDITABLE`. | No. |
| Version changed between read and write. | Defined by port, enforced by adapter. | `CONFLICT` -> `VERSION_CONFLICT`. | No. |
| DB rejects `SELECT` because service account lacks privileges. | Infrastructure configuration. | `StoreMisconfigured` / internal fault. | **Never return user 403.** |
| DB drops connection or times out. | Infrastructure. | `StoreUnavailable` / controlled retryable failure. | No. |
| Stored row has unknown status, invalid money, or invalid version. | Adapter mapping / domain rehydration. | `CorruptStoredOrder`. | No. |
| Carrier SDK reports invalid API key. | Gateway / integration configuration. | `GatewayMisconfigured` / internal fault. | **Never return user 403.** |

The phrase "access error" has **two easily confused meanings**:

1. **Actor is unauthorized to use a business capability**: `FORBIDDEN` in application (or domain authorization policy).
2. **Service/database/SDK is unauthorized to access infrastructure**: configuration/credentials failure in the adapter, requiring operational alerting and fixes.

Both may contain the words "permission denied", yet **they must never be merged**, because an end user cannot fix a service account's permissions.

## 3. Three Principles for Choosing Outcome Representations

### 3.1. Use Result Types for Expected Branches

When a lookup may find no record, `Promise<Entity | null>` is usually clear enough. When a write may face contention, use a union:

~~~ts
type SaveOutcome =
  | Readonly<{ kind: "SAVED"; newVersion: number }>
  | Readonly<{ kind: "CONFLICT" }>;
~~~

This lets TypeScript force callers to handle every meaningful branch without `try/catch` string matching on messages.

### 3.2. Use Named Errors for Infrastructure Incidents Propagating Upward

A connection drop is not a "business outcome" of editing an address. You can throw a **technology-neutral error type** such as `StoreUnavailable`, translated from the driver by the adapter. Application can explicitly convert **handleable** error types into `DEPENDENCY_UNAVAILABLE`, leaving unknown faults for the outermost error boundary.

Projects are not required to use exceptions for infrastructure errors. A system using `Result<T, E>` across all paths is equally valid. What matters is **consistent definition and enforcement**, never letting driver `Error & { sqlState: ... }` leak through the port.

### 3.3. Define Postconditions and Provenance

| Contract | What the caller is allowed to trust |
| --- | --- |
| `findInTenant` returns `null`. | No matching record *within tenant scope*; does not assert the ID exists nowhere globally. |
| `updateAddressIfVersion` returns `UPDATED`. | Update matching exact record/tenant/version/status committed per contract. |
| `updateAddressIfVersion` returns `CONFLICT`. | No update was committed for this request; state may have changed. |
| Adapter throws `StoreUnavailable`. | Does not assert uncommitted; may be an unknown outcome if timeout occurred after commit. |
| Adapter throws `StoreMisconfigured`. | Service privilege/config issue; never implies business actor is forbidden. |

**Matching signatures alone are not enough.** A fake returning `UPDATED` before committing or an SQL adapter catching all exceptions as `CONFLICT` violates **the contract's meaning**.

## 4. Designing the Running Scenario: Changing Shipping Address

To focus on error boundaries, we adopt **pedagogical assumptions**:

1. An order belongs to a `tenantId` and a `customerId`; customers may only edit their own orders.
2. The actor must be authenticated, possess `order:change-shipping-address` permission, and match the tenant.
3. Only `PLACED` orders not yet packed may change addresses. `PACKED`, `SHIPPED`, and `CANCELLED` forbid edits.
4. Addresses consist of `countryCode = "VN"`, `provinceCode`, and non-empty `line1`. This is a sample structure, not a real-world address validation specification.
5. The client sends `expectedVersion` from a previous read. If the record changed, the operation must return `VERSION_CONFLICT` rather than overwriting newer intent.
6. Every write path touching the same order uses an atomically incremented version.
7. No carrier calls, no payment capture, and no emails are sent in this use case.
8. Returned error states **must never contain SQL text, constraint names, connection strings, or SDK responses**.

A real system might support changing addresses during packing via a separate approval workflow, or support international addresses; change domain policy deliberately rather than hacking SQL controllers to bypass invariants.

### 4.1. Exit Paths of the Use Case

| Condition | Application outcome | Recommended action |
| --- | --- | --- |
| Malformed ID/address/version. | `INVALID_INPUT` | User fixes input; do not retry same payload. |
| Authenticated actor lacks capability permission. | `FORBIDDEN` | Grant proper permissions; do not call repository. |
| Not found in tenant, or wrong owner. | `NOT_FOUND` | Do not disclose resources owned by others. |
| Order status is not `PLACED`. | `NOT_EDITABLE` | Do not write; explain reason per UI policy. |
| Client version older than stored record. | `VERSION_CONFLICT` | Reload and ask user to re-confirm changes. |
| Version matches, DB updates and commits. | `UPDATED` + new version. | Display success. |
| DB connection drop or transient failure. | `DEPENDENCY_UNAVAILABLE` or named infra error. | Bounded retry or return 503. |
| Bad DB credentials / corrupt row. | Named internal error; masked by outer handler. | Alert operations; do not blame user. |

### 4.2. Why Require `expectedVersion` from the Client?

Using only the version read from the repository inside the use case prevents **a race between the use case's read and write**, but does not protect against **stale UI intent** if someone else edited the order *before* the use case read it. Therefore, input includes `expectedVersion` from the user's earlier view.

The use case compares the client version with the current version **before mutating the entity**; the SQL adapter still enforces the version atomically **at write time**. The two checks protect two different windows.

## 5. Domain: Separating Invariants from Database Error Codes

A small entity can protect state and address data:

~~~ts
// domain/order.ts
export type OrderStatus =
  | "PLACED" | "PACKED" | "SHIPPED" | "CANCELLED";

export type ShippingAddress = Readonly<{
  countryCode: "VN";
  provinceCode: string;
  line1: string;
}>;

export type OrderSnapshot = Readonly<{
  id: string;
  tenantId: string;
  customerId: string;
  status: OrderStatus;
  shippingAddress: ShippingAddress;
}>;

export class InvalidOrder extends Error {}
export class AddressNotEditable extends Error {}

function normalizedAddress(input: ShippingAddress): ShippingAddress {
  if (!input ||
      input.countryCode !== "VN" ||
      typeof input.provinceCode !== "string" ||
      !/^[0-9A-Za-z-]{2,20}$/.test(input.provinceCode) ||
      typeof input.line1 !== "string" ||
      !input.line1.trim() || input.line1.trim().length > 200) {
    throw new InvalidOrder("Invalid shipping address");
  }
  return Object.freeze({
    countryCode: "VN",
    provinceCode: input.provinceCode,
    line1: input.line1.trim(),
  });
}

export class Order {
  private constructor(
    public readonly id: string,
    public readonly tenantId: string,
    public readonly customerId: string,
    private state: OrderStatus,
    private address: ShippingAddress,
  ) {}

  static restore(snapshot: OrderSnapshot): Order {
    const nonempty = (v: unknown): v is string =>
      typeof v === "string" && v.trim().length > 0;
    const validStatuses: readonly OrderStatus[] =
      ["PLACED", "PACKED", "SHIPPED", "CANCELLED"];

    if (!snapshot ||
        !nonempty(snapshot.id) ||
        !nonempty(snapshot.tenantId) ||
        !nonempty(snapshot.customerId) ||
        !validStatuses.includes(snapshot.status)) {
      throw new InvalidOrder("Invalid order snapshot");
    }
    return new Order(
      snapshot.id, snapshot.tenantId, snapshot.customerId,
      snapshot.status, normalizedAddress(snapshot.shippingAddress),
    );
  }

  get status(): OrderStatus {
    return this.state;
  }

  get shippingAddress(): ShippingAddress {
    return this.address;
  }

  changeShippingAddress(next: ShippingAddress): void {
    if (this.state !== "PLACED") throw new AddressNotEditable();
    this.address = normalizedAddress(next);
  }
}
~~~

**Note on domain logic:** `Order.changeShippingAddress()` does not ask "did the driver throw 23505?". It only knows order status and invariants. `AddressNotEditable` is an expected **domain error**, not a persistence exception. Application maps it to `NOT_EDITABLE`.

In TypeScript, `Readonly` only restricts mutation at compile time; `normalizedAddress` creates a new object and shallow `Object.freeze` suffices for these three primitive fields. For addresses containing nested objects/arrays, perform deliberate copying.

## 6. Application: Protocol-Independent Input/Output DTOs

~~~ts
// application/change-shipping-address-contract.ts
import type { ShippingAddress } from "../domain/order";

export type VerifiedActor = Readonly<{
  tenantId: string;
  customerId: string;
  permissions: readonly string[];
}>;

export type ChangeShippingAddressInput = Readonly<{
  orderId: string;
  expectedVersion: number;
  nextAddress: ShippingAddress;
  actor: VerifiedActor;
}>;

export type ChangeShippingAddressResult =
  | Readonly<{
      ok: true;
      orderId: string;
      outcome: "UPDATED";
      newVersion: number;
    }>
  | Readonly<{
      ok: false;
      code:
        | "INVALID_INPUT"
        | "FORBIDDEN"
        | "NOT_FOUND"
        | "NOT_EDITABLE"
        | "VERSION_CONFLICT"
        | "DEPENDENCY_UNAVAILABLE";
    }>;

export interface ChangeShippingAddressInputBoundary {
  execute(input: ChangeShippingAddressInput):
    Promise<ChangeShippingAddressResult>;
}
~~~

`VerifiedActor` is a **trusted-source contract**. HTTP/CLI adapters must authenticate the actor via middleware/SSO/authorized service identity. Clients **must never self-declare** `permissions` or `tenantId` in the body and be trusted directly.

### 6.1. Application Errors Are Not HTTP Status Codes

`FORBIDDEN` does not mean the use case returns `res.status(403)`; it is an application-level code. An HTTP adapter may map it to 403, a CLI to an exit code, and a worker to dead-letter/config alerts. Application never imports frameworks to decide transport details.

### 6.2. Do Not Catch Every Domain Exception as 400

An invalid address from input must become `INVALID_INPUT`; a corrupted stored snapshot read by the ORM adapter must not silently become "user entered an invalid address". Distinguish errors originating from **caller data** from errors in **existing persisted records**. Placing parsing/validation properly separates error provenance.

## 7. Repository Port: Small, Clear Commitments, No Driver Leakage

~~~ts
// application/shipping-address-repository.ts
import type { Order, ShippingAddress } from "../domain/order";

export type LoadedOrder = Readonly<{
  order: Order;
  version: number;
}>;

export type AddressChange = Readonly<{
  orderId: string;
  tenantId: string;
  customerId: string;
  expectedVersion: number;
  address: ShippingAddress;
}>;

export type AddressWriteOutcome =
  | Readonly<{ kind: "UPDATED"; newVersion: number }>
  | Readonly<{ kind: "CONFLICT" }>;

export interface ShippingAddressRepository {
  // Never reads records outside tenant. Not found in tenant => null.
  findInTenant(
    orderId: string,
    tenantId: string,
  ): Promise<LoadedOrder | null>;

  // Updates only matching order/tenant/customer/status/version, atomically.
  // UPDATED is returned only after update is committed successfully.
  // CONFLICT guarantees this request committed no update.
  updateAddressIfVersion(
    change: AddressChange,
  ): Promise<AddressWriteOutcome>;
}

// Application-owned abstractions, containing NO driver exceptions.
export class StoreUnavailable extends Error {
  constructor() {
    super("Data store temporarily unavailable");
  }
}

export class StoreMisconfigured extends Error {
  constructor() {
    super("Data store is not configured properly");
  }
}

export class CorruptStoredOrder extends Error {
  constructor() {
    super("Stored order data is invalid");
  }
}

export class UnexpectedStoreFailure extends Error {
  constructor() {
    super("Unclassified storage failure");
  }
}
~~~

**Four guarantees to uphold in the contract:**

1. `findInTenant` never claims "ID does not exist anywhere in the system"; only within the queried tenant. If a row exists yet mapping fails, **throw an error**, never return `null`.
2. `updateAddressIfVersion` updates only when the record still matches **tenant, customer, status, and version**; never overwrite newer records.
3. `UPDATED` must mean **committed**, not "SQL statement sent and queued".
4. `StoreMisconfigured` is an infrastructure account privilege error; use case/HTTP **must never** interpret it as the actor's `FORBIDDEN`.

### 7.1. Why Not Use a Generic `save(order)`?

`save(order): Promise<void>` fails to clarify:

- Does it check version?
- Does it scope by tenant and customer?
- Does it prevent writing after the order becomes `PACKED`?
- Does it commit before resolving?
- What happens when it cannot write?

A port tailored to `ChangeShippingAddress` named `updateAddressIfVersion` makes those concrete postconditions explicit. Not every repository method needs a long name, but **critical guarantees must never vanish behind a vague CRUD interface**.

## 8. Interactor Classifies Business Outcomes and Specific Dependency Failures

~~~ts
// application/change-shipping-address.ts
import {
  AddressNotEditable, InvalidOrder,
} from "../domain/order";
import type {
  ChangeShippingAddressInput,
  ChangeShippingAddressResult,
  ChangeShippingAddressInputBoundary,
} from "./change-shipping-address-contract";
import {
  StoreUnavailable,
  type ShippingAddressRepository,
} from "./shipping-address-repository";

export class ChangeShippingAddress
  implements ChangeShippingAddressInputBoundary {

  constructor(
    private readonly orders: ShippingAddressRepository,
  ) {}

  async execute(
    input: ChangeShippingAddressInput,
  ): Promise<ChangeShippingAddressResult> {
    if (!input ||
        typeof input.orderId !== "string" || !input.orderId.trim() ||
        !Number.isSafeInteger(input.expectedVersion) ||
        (input.expectedVersion < 0 ||
         input.expectedVersion >= Number.MAX_SAFE_INTEGER) ||
        !input.actor ||
        typeof input.actor.tenantId !== "string" ||
        !input.actor.tenantId.trim() ||
        typeof input.actor.customerId !== "string" ||
        !input.actor.customerId.trim() ||
        !Array.isArray(input.actor.permissions)) {
      return { ok: false, code: "INVALID_INPUT" };
    }

    if (!input.actor.permissions.includes("order:change-shipping-address")) {
      return { ok: false, code: "FORBIDDEN" };
    }

    // Validate caller data BEFORE calling DB, without dropping domain guards.
    if (!input.nextAddress ||
        input.nextAddress.countryCode !== "VN" ||
        typeof input.nextAddress.provinceCode !== "string" ||
        !/^[0-9A-Za-z-]{2,20}$/.test(input.nextAddress.provinceCode) ||
        typeof input.nextAddress.line1 !== "string" ||
        !input.nextAddress.line1.trim() ||
        input.nextAddress.line1.trim().length > 200) {
      return { ok: false, code: "INVALID_INPUT" };
    }

    try {
      const loaded = await this.orders.findInTenant(
        input.orderId, input.actor.tenantId,
      );

      if (loaded === null ||
          loaded.order.tenantId !== input.actor.tenantId ||
          loaded.order.customerId !== input.actor.customerId) {
        // Mask out-of-scope objects to avoid disclosing existence.
        return { ok: false, code: "NOT_FOUND" };
      }

      if (loaded.version !== input.expectedVersion) {
        return { ok: false, code: "VERSION_CONFLICT" };
      }

      try {
        loaded.order.changeShippingAddress(input.nextAddress);
      } catch (error) {
        if (error instanceof AddressNotEditable) {
          return { ok: false, code: "NOT_EDITABLE" };
        }
        // InvalidOrder here is an unexpected invariant bug
        // because input was validated; do not hide programming errors.
        throw error;
      }

      const write = await this.orders.updateAddressIfVersion({
        orderId: loaded.order.id,
        tenantId: loaded.order.tenantId,
        customerId: loaded.order.customerId,
        expectedVersion: loaded.version,
        address: loaded.order.shippingAddress,
      });
      if (write.kind === "CONFLICT") {
        return { ok: false, code: "VERSION_CONFLICT" };
      }
      return {
        ok: true,
        orderId: loaded.order.id,
        outcome: "UPDATED",
        newVersion: write.newVersion,
      };
    } catch (error) {
      if (error instanceof StoreUnavailable) {
        return { ok: false, code: "DEPENDENCY_UNAVAILABLE" };
      }
      // StoreMisconfigured, CorruptStoredOrder, UnexpectedStoreFailure:
      // outer error boundary handles; NEVER fake into FORBIDDEN/NOT_FOUND.
      throw error;
    }
  }
}
~~~

**Why doesn't the use case catch all errors?** Invalid database credentials, row corruption, or mapping bugs are not business outcomes of a customer changing an address. Collapsing everything into `INVALID_INPUT`/`NOT_FOUND` hides operational incidents, blinds monitoring, and reports false causes.

### 8.1. Do Not Forget Check Ordering

Designed flow:

1. Validate shape and actor.
2. Check permission to invoke the use case.
3. Validate caller address data.
4. Load record within tenant.
5. Check owner, then client version.
6. Ask domain to change address by status.
7. Write atomically with tenant/owner/version/status.
8. Return outcome only after the adapter commits.

In real systems, check ordering and error codes may need adjustment to avoid resource disclosure, especially with multiple roles. Here we choose **not to disclose existence of others' orders** and only report `NOT_EDITABLE` after verifying ownership.

### 8.2. Permission Checks Do Not Replace SQL Predicates

An adversary must not modify someone else's order, yet mapping bugs or concurrent requests can still happen. `updateAddressIfVersion` must enforce `tenant_id` and `customer_id` predicates in SQL rather than using `id` alone; domain/application protect rules, while the database adapter protects atomicity and write-time access limits.

## 9. SQL Adapter: Translating Rows and Exceptions at the Right Boundary

SQL drivers may return rows typed as `unknown`, timestamps as `Date`, versions as numbers or strings, or throw vendor-coded errors. The adapter is responsible for validating representations and converting them into domain `Order` instances, **never returning raw rows or ORM proxies**.

### 9.1. Driver Interface Exists Strictly Inside Infrastructure

~~~ts
// infrastructure/sql/sql-shipping-address-repository.ts
import { Order, InvalidOrder } from "../../domain/order";
import type { ShippingAddress } from "../../domain/order";
import type { OrderStatus } from "../../domain/order";
import type {
  ShippingAddressRepository,
  LoadedOrder, AddressChange, AddressWriteOutcome,
} from "../../application/shipping-address-repository";
import {
  StoreUnavailable, StoreMisconfigured,
  CorruptStoredOrder, UnexpectedStoreFailure,
} from "../../application/shipping-address-repository";

type SqlOrderRow = Readonly<{
  id: unknown;
  tenant_id: unknown;
  customer_id: unknown;
  status: unknown;
  country_code: unknown;
  province_code: unknown;
  address_line_1: unknown;
  version: unknown;
}>;

// Adapter-private abstraction; application NEVER sees SqlDriver.
interface SqlDriver {
  findOrderInTenant(
    id: string, tenantId: string,
  ): Promise<SqlOrderRow | null>;
  updateAddressAtomically(
    change: AddressChange,
  ): Promise<0 | 1>; // 1 => COMMIT succeeded.
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null && !Array.isArray(value);
}

function driverCode(error: unknown): string | null {
  if (!isRecord(error)) return null;
  return typeof error.code === "string" ? error.code : null;
}

function translateDbFailure(error: unknown): Error {
  // Example for PostgreSQL SQLSTATE; do not apply blindly to all drivers.
  const code = driverCode(error);
  if (code === "08001" || code === "08006" ||
      code === "57P01" || code === "40001" ||
      code === "40P01") {
    return new StoreUnavailable();
  }
  if (code === "42501" || code === "28P01") {
    return new StoreMisconfigured();
  }
  return new UnexpectedStoreFailure();
}

function textValue(value: unknown): string {
  if (typeof value !== "string" || !value.trim()) {
    throw new CorruptStoredOrder();
  }
  return value;
}

function orderStatus(value: unknown): OrderStatus {
  if (value !== "PLACED" && value !== "PACKED" &&
      value !== "SHIPPED" && value !== "CANCELLED") {
    throw new CorruptStoredOrder();
  }
  return value;
}

function countryCode(value: unknown): "VN" {
  if (value !== "VN") throw new CorruptStoredOrder();
  return value;
}

function mapRow(row: SqlOrderRow): LoadedOrder {
  if (typeof row.version !== "number" ||
      !Number.isSafeInteger(row.version) ||
      row.version < 0 || row.version >= Number.MAX_SAFE_INTEGER) {
    throw new CorruptStoredOrder();
  }
  const address: ShippingAddress = {
    countryCode: countryCode(row.country_code),
    provinceCode: textValue(row.province_code),
    line1: textValue(row.address_line_1),
  };

  try {
    return {
      order: Order.restore({
        id: textValue(row.id),
        tenantId: textValue(row.tenant_id),
        customerId: textValue(row.customer_id),
        status: orderStatus(row.status),
        shippingAddress: address,
      }),
      version: row.version,
    };
  } catch (error) {
    if (error instanceof InvalidOrder) throw new CorruptStoredOrder();
    throw error;
  }
}

export class SqlShippingAddressRepository
  implements ShippingAddressRepository {

  constructor(private readonly db: SqlDriver) {}

  async findInTenant(
    orderId: string, tenantId: string,
  ): Promise<LoadedOrder | null> {
    let row: SqlOrderRow | null;
    try {
      row = await this.db.findOrderInTenant(orderId, tenantId);
    } catch (error) {
      throw translateDbFailure(error);
    }
    // null = not found in tenant; invalid row = corrupt data.
    return row === null ? null : mapRow(row);
  }

  async updateAddressIfVersion(
    change: AddressChange,
  ): Promise<AddressWriteOutcome> {
    let affected: 0 | 1;
    try {
      affected = await this.db.updateAddressAtomically(change);
    } catch (error) {
      throw translateDbFailure(error);
    }
    if (affected === 1) {
      return { kind: "UPDATED", newVersion: change.expectedVersion + 1 };
    }
    if (affected === 0) return { kind: "CONFLICT" };
    throw new UnexpectedStoreFailure();
  }
}
~~~

**Note:** `orderStatus()` and `countryCode()` check values **at runtime**, avoiding `as` type casts to validate external data. `Order.restore()` checks invariants a second time; if persisted data is still invalid, the adapter converts the domain error into `CorruptStoredOrder`.

`translateDbFailure()` here uses a small assumed set of codes for **PostgreSQL**; an ORM might wrap SQLSTATE in `error.original.code`, and another DBMS uses different codes. Adapters must follow **the real driver API**, not copy this table across every library. Neither `PrismaError` nor `PgError` ever appears in application interfaces.

### 9.2. Why Catch I/O and Mapping Separately?

Calling `db.findOrderInTenant()` can fail due to network or permissions. `mapRow()` can fail due to corrupted data. Catching both and returning `null` hides both failures behind "not found".

The design above catches and translates **driver exceptions** only around each I/O call. Afterward, it parses data separately and throws `CorruptStoredOrder` if the entity cannot be restored.

### 9.3. Do Not Rely on Message Matching as the Primary Mechanism

~~~ts
// Wrong: messages can change by locale/version/driver.
if (String(error).includes("permission denied")) {
  return { kind: "FORBIDDEN" };
}
if (String(error).includes("duplicate key")) {
  return { kind: "CONFLICT" };
}
~~~

Documented status codes, explicit constraint names, and operation semantics are far better signals. For **unrecognized codes**, never guess `CONFLICT`; throw a non-leaking application/infrastructure error, log internally with redaction, and monitor.

## 10. Conditional Updates: Not Found and Conflict Are Not Synonymous

Suppose the `orders` table stores `id`, `tenant_id`, `customer_id`, `status`, `version`, and address columns. An illustrative update statement:

~~~sql
UPDATE orders
SET country_code = :countryCode,
    province_code = :provinceCode,
    address_line_1 = :line1,
    version = version + 1
WHERE id = :orderId
  AND tenant_id = :tenantId
  AND customer_id = :customerId
  AND status = 'PLACED'
  AND version = :expectedVersion;
~~~

**Port precondition:** the driver must return the updated row count only after the transaction commits successfully, as supported by the database. If using explicit transactions, `updateAddressAtomically` must never resolve as `1` before committing.

| SQL outcome | Port meaning | Why |
| --- | --- | --- |
| One row updated and committed. | `UPDATED`. | Record still matched tenant, owner, status, and version. |
| Zero rows matched. | `CONFLICT` on a write path after a load. | Row may have changed version/status or been deleted; do not guess details from row count. |
| Connection/timeout error. | `StoreUnavailable`. | Uncertain whether command committed; needs evaluation on retry. |
| Driver reports missing table permission. | `StoreMisconfigured`. | This is the application account's DB permission, not the actor's. |
| More than 1 row updated. | Contract violation error. | ID predicate must uniquely identify one record. |

### 10.1. Two Distinct Version Checks

Suppose:

1. The user reads order version `7` and prepares a new address.
2. Someone else updates the order to version `8`.
3. The user submits `expectedVersion = 7`.
4. The use case loads version `8` and returns `VERSION_CONFLICT` immediately without mutating domain state.

Or:

1. The use case loads version `7`, matching the client's `7`.
2. A worker updates the order to `8` right before the write.
3. SQL `WHERE version = 7` matches nothing; adapter returns `CONFLICT`.
4. The use case returns `VERSION_CONFLICT`, never claiming "updated".

The two mechanisms complement each other: the check in the use case catches **stale client intent**, while the SQL predicate guards against **write-time races**.

### 10.2. Why Not Automatically Map Every `0 affected rows` to `NOT_FOUND`?

`0` can happen because the order was packed, version changed, owner/tenant differed, or the record was deleted. After a successful load, the safest and most consistent default is usually **`CONFLICT`**, letting the caller reload. If the product wants to distinguish `NOT_FOUND` after deletion, perform a **tenant/authorization-scoped re-read** while recognizing state can keep changing between queries.

Do not loosen `WHERE` clauses just to "guarantee `UPDATE` hits a row": doing so can bypass authorization or overwrite newer states.

### 10.3. Success Does Not Mean Merely Issuing the Statement

If the driver reports `rowsAffected = 1` yet the transaction rolls back afterward, the repository **must never** return `UPDATED`. Wait for commit. Conversely, if commit succeeds yet the connection drops before the client receives ACK, the caller may observe `StoreUnavailable` even though data changed.

This is why retries must account for **uncertainty** rather than claiming "network error means not persisted". For an address change, you can re-read order/version to reconcile; for financial impacts or external events, idempotency keys and transactions/outboxes are required.

## 11. Mapping Database Error Codes: Do Not Lump Everything Into `CONFLICT`

An adapter can rely on error codes **published and documented by the driver**, yet each code only carries meaning in **the context of the operation**. Example PostgreSQL SQLSTATE codes:

| Example code | Common technical meaning | Handling in adapter |
| --- | --- | --- |
| `23505` | Unique constraint violation. | Map to business conflict only when **the exact known constraint** matches an operation requiring that uniqueness. |
| `23503` | Foreign key violation. | Never treat blindly as `NOT_FOUND`; may be an integrity fault or a meaningful conflict if defined by contract. |
| `40001` | Serialization failure. | Transaction contention issue; may do bounded retry of the **entire transaction** when safe. |
| `40P01` | Deadlock detected. | Retry with backoff if operation permits; never disguise as stale client version. |
| `08001`, `08006` | Connection setup/drop error. | `StoreUnavailable`; requires assessing uncertain commit state. |
| `42501` | Insufficient privilege of DB connection. | `StoreMisconfigured`/fault; **never return actor `FORBIDDEN`**. |
| `28P01` | DB authentication failure. | `StoreMisconfigured`; alert on configuration/credentials. |
| Unknown code | Insufficient data to infer business meaning. | `UnexpectedStoreFailure`; controlled internal logging. |

**This table is an example**, not a universal contract for all databases. ORMs may wrap error codes in library-specific types; SQL Server, MySQL, or NoSQL systems have different codes and semantics. Adapters must be tested against **the actual driver and version**.

### 11.1. Unique Constraint Violation Is Not Automatically the Same Conflict

Suppose a use case generates an external reference code constrained by unique `orders_external_reference_key`. When `23505` occurs:

~~~ts
function classifyUniqueViolation(
  code: string,
  constraint: string | null,
): "REFERENCE_TAKEN" | "UNEXPECTED" {
  if (code === "23505" &&
      constraint === "orders_external_reference_key") {
    return "REFERENCE_TAKEN";
  }
  return "UNEXPECTED";
}
~~~

`REFERENCE_TAKEN` can belong to the contract of **the reference-issuing use case** because it is meaningful to the caller. However, a `23505` from an audit/outbox table constraint or an unrelated technical index **must never be mapped** to "duplicate reference code". It is an internal bug needing investigation.

**Never expose constraint names in public APIs**: table/index names are schema details. Constraint comparisons belong strictly inside adapters.

### 11.2. Should Serialization Failures Be Retried Inside the Repository?

Only when the adapter owns **the entire transaction to re-run** and its steps can safely repeat. If a transaction includes random ID generation, network event emission, or non-idempotent side effects, retrying a partial call can corrupt results.

Application can define a retry policy for `StoreUnavailable` or a finer-grained transient error type. It requires:

- Maximum attempts, backoff, and jitter.
- Overall request deadline/timeout.
- Cancellation when the client disconnects if appropriate.
- Idempotency conditions and post-uncertainty reconciliation strategy.
- Metrics distinguishing retry successes, exhausted retries, and configuration errors.

Never retry `StoreMisconfigured` merely because it is "also an exception": bad permissions or credentials will not fix themselves a few milliseconds later.

## 12. External Gateways: Same Principles, Different Semantics from SQL

Not only SQL repositories fail. **Gateways** calling partner APIs, payment providers, or carrier SDKs must also separate **provider codes** from **application semantics**.

Standalone example: a use case checks whether a delivery region is supported by a carrier. Application only needs:

~~~ts
// application/carrier-serviceability-port.ts
export type ServiceabilityRequest = Readonly<{
  provinceCode: string;
  service: "STANDARD" | "EXPRESS";
}>;

export type Serviceability =
  | Readonly<{ kind: "SUPPORTED" }>
  | Readonly<{ kind: "UNSUPPORTED" }>;

export interface CarrierServiceabilityGateway {
  check(input: ServiceabilityRequest): Promise<Serviceability>;
}

export class CarrierUnavailable extends Error {}
export class CarrierMisconfigured extends Error {}
export class InvalidCarrierReply extends Error {}
~~~

Application needs to know whether the carrier **supports/does not support** the service; it does not need HTTP statuses, raw JSON, SDK error classes, or vendor headers. The port does not promise booking slots, buying shipping labels, or guaranteeing capacity at checkout time.

### 12.1. Every Provider Code Must Be Interpreted Per Documentation

Suppose the partner API is **specifically defined for this example** as follows:

| Provider response | Assumed vendor semantics | Gateway translation |
| --- | --- | --- |
| HTTP 200 + `available: true`. | Service supported. | `SUPPORTED`. |
| HTTP 200 + `available: false`. | Service unsupported. | `UNSUPPORTED`. |
| HTTP 404 + `code: "AREA_UNSUPPORTED"`. | Partner explicitly documents this code for unsupported areas. | `UNSUPPORTED`. |
| HTTP 404 with unexpected body. | Unclear whether bad URL, missing endpoint, or unsupported area. | `InvalidCarrierReply` or config fault; **never guess**. |
| HTTP 409 + `code: "CAPACITY_CHANGED"`. | Availability is changing. | Explicitly designed app branch/error; never pretend `UNSUPPORTED`. |
| HTTP 401/403. | API key/service account rejected by partner. | `CarrierMisconfigured`, **never customer `FORBIDDEN`**. |
| HTTP 429/503, timeout. | Rate limited or service temporarily unavailable. | `CarrierUnavailable`; bounded retry. |
| Malformed JSON types or unexpected currency. | Data violates protocol. | `InvalidCarrierReply`; monitor integration. |

**A provider's HTTP 404 is not automatically HTTP 404 for our customer.** It can only become `UNSUPPORTED` when the vendor API genuinely defines that meaning. Likewise, vendor `409` might mean "quote expired", "partner quota", or "reservation conflict", not necessarily a stale client version.

### 12.2. Example Adapter Translating Vendor Responses

~~~ts
// infrastructure/carrier/carrier-serviceability-adapter.ts
import type {
  CarrierServiceabilityGateway,
  ServiceabilityRequest, Serviceability,
} from "../../application/carrier-serviceability-port";
import {
  CarrierUnavailable, CarrierMisconfigured, InvalidCarrierReply,
} from "../../application/carrier-serviceability-port";

// Assumed API; external response types stay inside infrastructure.
type VendorReply = Readonly<{
  statusCode: number;
  body: unknown;
}>;
interface VendorClient {
  checkArea(input: {
    province_code: string;
    service_code: "STD" | "EXP";
  }): Promise<VendorReply>;
}

function objectBody(value: unknown): Record<string, unknown> {
  if (value === null || typeof value !== "object" ||
      Array.isArray(value)) {
    throw new InvalidCarrierReply("Response structure violates contract");
  }
  return value as Record<string, unknown>;
}

export class CarrierServiceabilityAdapter
  implements CarrierServiceabilityGateway {

  constructor(private readonly vendor: VendorClient) {}

  async check(input: ServiceabilityRequest):
    Promise<Serviceability> {
    if (!input ||
        typeof input.provinceCode !== "string" ||
        !input.provinceCode.trim() ||
        (input.service !== "STANDARD" && input.service !== "EXPRESS")) {
      throw new TypeError("Invalid carrier port request");
    }
    const serviceCode = input.service === "EXPRESS" ? "EXP" : "STD";
    let reply: VendorReply;

    try {
      reply = await this.vendor.checkArea({
        province_code: input.provinceCode,
        service_code: serviceCode,
      });
    } catch {
      // In production, distinguish credential/config and timeouts from
      // SDK exceptions; never pass raw exceptions to application.
      throw new CarrierUnavailable("Carrier temporarily unreachable");
    }

    if (!reply || !Number.isInteger(reply.statusCode)) {
      throw new InvalidCarrierReply("Invalid carrier status");
    }
    if (reply.statusCode === 401 || reply.statusCode === 403) {
      throw new CarrierMisconfigured("Invalid integration credentials");
    }
    if (reply.statusCode === 429 || reply.statusCode === 503) {
      throw new CarrierUnavailable("Carrier temporarily unavailable");
    }

    const body = objectBody(reply.body);
    if (reply.statusCode === 200) {
      if (body.available === true) return { kind: "SUPPORTED" };
      if (body.available === false) return { kind: "UNSUPPORTED" };
      throw new InvalidCarrierReply("Missing valid available flag");
    }
    if (reply.statusCode === 404 &&
        body.code === "AREA_UNSUPPORTED") {
      return { kind: "UNSUPPORTED" };
    }
    // 409 or 404 without matching code needs an explicit contract;
    // do not infer into business conflict.
    throw new InvalidCarrierReply("Unsupported carrier status");
  }
}
~~~

This is an **assumed partner schema** for this lesson. Real adapters must check versioning, SDK error codes, input formats, retry limits, timeouts, and error bodies against official vendor documentation. Notice the example does not treat every SDK exception as a credential fault: only observed 401/403 responses are classified that way; network errors in `catch` are simplified to unavailable.

### 12.3. Do Not Let the SDK Dictate Product Error Language

Never return `vendorReply.body.message` directly to customers: it may be in another language, contain internal IDs, endpoint paths, reference numbers, or system descriptions. The gateway should convert it into internal codes, application decides outcomes, and presenters choose messages in the viewer's language.

## 13. HTTP Adapter: Mapping Application Codes, Not Decoding Drivers

The controller receives parsed HTTP input, an actor from authentication middleware, and a `ChangeShippingAddressInputBoundary`. It knows nothing about SQLSTATE or ORM exception classes.

~~~ts
// infrastructure/http/change-address-route.ts (illustrative)
import type { ShippingAddress } from "../../domain/order";
import type {
  ChangeShippingAddressInputBoundary,
} from "../../application/change-shipping-address-contract";

function isAddress(value: unknown): value is ShippingAddress {
  if (!value || typeof value !== "object" ||
      Array.isArray(value)) return false;
  const a = value as Record<string, unknown>;
  return a.countryCode === "VN" &&
    typeof a.provinceCode === "string" &&
    typeof a.line1 === "string";
}

export function registerChangeAddressRoute(
  router: Router,
  useCase: ChangeShippingAddressInputBoundary,
): void {
  router.put(
    "/orders/:orderId/shipping-address",
    requireVerifiedCustomer,
    async (req, res, next) => {
      try {
        const body: unknown = req.body;
        if (!body || typeof body !== "object" ||
            Array.isArray(body)) {
          res.status(400).json({ code: "INVALID_INPUT" });
          return;
        }
        const input = body as Record<string, unknown>;
        if (!isAddress(input.nextAddress) ||
            typeof input.expectedVersion !== "number") {
          res.status(400).json({ code: "INVALID_INPUT" });
          return;
        }

        const result = await useCase.execute({
          orderId: req.params.orderId,
          expectedVersion: input.expectedVersion,
          nextAddress: input.nextAddress,
          actor: {
            tenantId: req.auth.tenantId,
            customerId: req.auth.customerId,
            permissions: req.auth.permissions,
          },
        });

        if (result.ok) {
          res.status(200).json({
            orderId: result.orderId,
            outcome: result.outcome,
            version: result.newVersion,
          });
          return;
        }

        const statusByCode = {
          INVALID_INPUT: 400,
          FORBIDDEN: 403,
          NOT_FOUND: 404,
          NOT_EDITABLE: 409,
          VERSION_CONFLICT: 409,
          DEPENDENCY_UNAVAILABLE: 503,
        } as const;

        res.status(statusByCode[result.code]).json({
          code: result.code,
          requestId: req.requestId, // ID assigned by middleware, no PII.
        });
      } catch (error) {
        // StoreMisconfigured/CorruptStoredOrder/UnexpectedStoreFailure:
        // Error handler logs internally with controls and returns generic message.
        next(error);
      }
    },
  );
}
~~~

`Router`, `requireVerifiedCustomer`, `req.auth`, and `req.requestId` are assumed HTTP framework/middleware components. Only **shape checks** run in the adapter; application/domain still validate invariants. HTTP must never accept `req.body.tenantId` or `req.body.permissions` as permission sources.

### 13.1. Distinguishing User Messages from Error Codes

A presenter can translate:

| Application code | Example HTTP status | Friendly message (en) |
| --- | --- | --- |
| `INVALID_INPUT` | 400 | "Submitted address or version is invalid." |
| `FORBIDDEN` | 403 | "You do not have permission to perform this action." |
| `NOT_FOUND` | 404 | "Matching order was not found." |
| `NOT_EDITABLE` | 409 | "This order has passed the stage where the address can be changed." |
| `VERSION_CONFLICT` | 409 | "The order has changed. Please reload and review the details." |
| `DEPENDENCY_UNAVAILABLE` | 503 | "The service is temporarily unable to process the request." |

These messages contain no SQLSTATE, table names, constraints, DB addresses, tokens, or raw SDK contents. HTTP statuses can change per published API contract; **application codes and meanings** must remain consistently defined.

### 13.2. Error Handler for Unexpected Failures

The outer error handler should:

1. Record a **correlation/request ID** for tracing.
2. Classify `StoreMisconfigured` and `CorruptStoredOrder` into appropriate alerting incidents.
3. Log safely with redaction; never put credentials or sensitive query parameters into responses.
4. Return a generic machine-readable error, e.g., HTTP 500 with `code: "INTERNAL_ERROR"`; truly transient unavailability may use 503.
5. Never catch unexpected exceptions into 403, 404, or 409 just because the message contains similar words.

There is no requirement for application to define a union of **every possible programming bug**. Abnormal cases must be observed and investigated, never masked behind a "success-shaped error".

## 14. CLI and Workers: Same Semantics, Different Reactions

A use case can be invoked from an admin CLI or background job, not just HTTP.

| Result | HTTP | CLI | Worker |
| --- | --- | --- | --- |
| `UPDATED` | 200, with new version. | Exit 0, report success. | ACK job. |
| `NOT_FOUND` | 404 or masked policy. | Report ID absent within permission scope. | May ACK stale job depending on goal. |
| `FORBIDDEN` | 403. | Report invalid permission. | Report identity config error; usually do not retry blindly. |
| `NOT_EDITABLE` | 409. | Report non-editable state. | ACK/DLQ per task requirement; never bypass invariant. |
| `VERSION_CONFLICT` | 409, ask to reload. | Reload and ask user to confirm. | Bounded re-read/re-evaluate; never overwrite. |
| `DEPENDENCY_UNAVAILABLE` | 503, consider `Retry-After`. | Transient failure exit code. | Retry with backoff, cap, and idempotency. |
| `StoreMisconfigured` or unexpected exception. | Internal error masked. | Alert ops; do not print raw credentials. | Alert/DLQ properly; never retry infinitely. |

In a CLI environment, exit codes are tool conventions, not natural business codes. Workers must understand **delivery semantics**: jobs may arrive multiple times, services may crash after commit, and waiting to retry does not mean state remained unchanged.

### 14.1. `CONFLICT` Does Not Mean "Retry Immediately with the Same Data"

If a customer edits an address based on version `7` while the order became version `8`, retrying with `expectedVersion = 7` forever will keep conflicting. You must **reload data**, compare changes, and possibly obtain fresh user confirmation.

Background tasks may have separate merge/idempotency policies, yet must never silently swap input to the newer version if doing so loses user intent or permissions.

### 14.2. Timeout After Commit Is an Uncertain Outcome

A retry when the client does not know whether the first command committed must distinguish:

- Re-reading shows the target address and incremented version: the target state may be considered reached, provided semantics are verified and no duplicate side effects occurred.
- Re-reading shows a different address: handle conflict or ask the user to re-confirm.
- Unable to re-read: return unavailable and continue monitoring/reconciliation.

For operations emitting events or charging payments, comparing a few fields is insufficient; use idempotency keys, outboxes, or transactions suited to business commitments.

## 15. Security: Do Not Leak Existence, Infrastructure, or Personal Data

### 15.1. `NOT_FOUND` May Be an Intentional Mask

An actor queries `ORDER-B` belonging to someone else. The use case returns `NOT_FOUND`, identical to a completely non-existent ID, rather than "order exists but you may not view it". This mitigates **resource enumeration** and avoids revealing ownership relationships.

Conversely, an authenticated actor lacking general capability permission `order:change-shipping-address` can receive `FORBIDDEN` before the repository is even called. This is an **intentional policy distinction**: lacking a capability differs from a resource outside view scope.

There is no mandatory rule forcing every API to pick 404 over 403 in all cases. The choice depends on the permission model, audit needs, and resource-disclosure risks. What matters is **defining and testing it**, never letting SQL messages decide accidentally.

### 15.2. Defense in Depth for Tenants

- HTTP adapter gets tenant/actor from authenticated source, not self-declared body fields.
- Use case checks tenant and owner on the loaded entity.
- Repository includes a tenant filter right in `SELECT`.
- SQL `UPDATE` checks tenant/customer/version/status at write time.
- If the database uses row-level security (RLS), those policies can complement this, provided service-account privileges and adapter contracts are understood.

RLS may cause queries to see no rows or reject queries per policy. A DB error `42501` on **the connection account** must never be arbitrarily turned into "this customer lacks permission"; when RLS has specific semantics, design the adapter and contract consistently.

### 15.3. Raw Exceptions Can Leak More Than SQL Text

Content that must never appear in public responses or uncontrolled logs:

- Connection URIs, hostnames/database names, usernames, and schemas.
- SQL text/parameters containing addresses, emails, tokens, or PII.
- Constraint/index names reflecting database design.
- Raw provider requests/responses, API keys, or external reference codes.
- Stack traces, file paths, and detailed framework/driver versions.

Maintain **stable application error codes**, correlation IDs, and internal logs with proper redaction/retention. If retaining the original `cause` for debugging, keep it strictly in trusted observability systems, never serializing exception objects to clients.

### 15.4. Logging Must Not Create a New Leak Path

Instead of:

~~~ts
// Avoid logging raw objects containing SQL params and PII.
logger.error({ error, input, orderRow });
~~~

Prefer:

~~~ts
// Illustrative code: carries request ID and failure-class code without leaking payload.
logger.error({
  requestId: trustedRequestId,
  component: "SqlShippingAddressRepository",
  failureCode: "STORE_UNAVAILABLE",
  operation: "updateAddressIfVersion",
});
~~~

If the organization needs further diagnostics, use redaction/allowlists and log access controls. Never log full shipping addresses or query parameters by default.

## 16. Testing Domain and Use Cases Without a Database

At the domain level, verify state transitions:

~~~ts
// domain/order.test.ts — sketched with node:assert
import { strict as assert } from "node:assert";
import { Order, AddressNotEditable } from "./order";

const base = {
  id: "ORD-7",
  tenantId: "TENANT-1",
  customerId: "CUSTOMER-1",
  shippingAddress: {
    countryCode: "VN" as const,
    provinceCode: "79",
    line1: "Old address",
  },
};

const placed = Order.restore({ ...base, status: "PLACED" });
placed.changeShippingAddress({
  countryCode: "VN", provinceCode: "79", line1: "New address",
});
assert.equal(placed.shippingAddress.line1, "New address");

const packed = Order.restore({ ...base, status: "PACKED" });
assert.throws(() => packed.changeShippingAddress({
  countryCode: "VN", provinceCode: "79", line1: "New address",
}), AddressNotEditable);
assert.equal(packed.shippingAddress.line1, "Old address");
~~~

Domain tests know nothing about 404, 409, SQLSTATE, Prisma, or PostgreSQL. None of those alter the validity of state transitions.

### 16.1. Fake Repository for the Use Case

~~~ts
// application/change-shipping-address.test.ts (illustrative)
import { strict as assert } from "node:assert";
import { Order } from "../domain/order";
import { ChangeShippingAddress } from "./change-shipping-address";
import type {
  ShippingAddressRepository,
} from "./shipping-address-repository";

const actor = {
  tenantId: "TENANT-1",
  customerId: "CUSTOMER-1",
  permissions: ["order:change-shipping-address"],
} as const;

const nextAddress = {
  countryCode: "VN" as const,
  provinceCode: "79",
  line1: "New address",
};

function makeRepo(
  version: number,
  writeResult: "UPDATED" | "CONFLICT",
) {
  let reads = 0;
  let writes = 0;
  const repo: ShippingAddressRepository = {
    async findInTenant() {
      reads++;
      return {
        order: Order.restore({
          id: "ORD-7", tenantId: "TENANT-1",
          customerId: "CUSTOMER-1",
          status: "PLACED",
          shippingAddress: {
            countryCode: "VN", provinceCode: "79",
            line1: "Old address",
          },
        }),
        version,
      };
    },
    async updateAddressIfVersion(change) {
      writes++;
      assert.equal(change.expectedVersion, version);
      return writeResult === "UPDATED"
        ? { kind: "UPDATED", newVersion: version + 1 }
        : { kind: "CONFLICT" };
    },
  };
  return {
    repo,
    counters: () => ({ reads, writes }),
  };
}

const ok = makeRepo(7, "UPDATED");
const updated = await new ChangeShippingAddress(ok.repo).execute({
  orderId: "ORD-7", expectedVersion: 7,
  actor, nextAddress,
});
assert.deepEqual(updated, {
  ok: true, orderId: "ORD-7",
  outcome: "UPDATED", newVersion: 8,
});
assert.deepEqual(ok.counters(), { reads: 1, writes: 1 });

const stale = makeRepo(8, "UPDATED");
const conflict = await new ChangeShippingAddress(stale.repo).execute({
  orderId: "ORD-7", expectedVersion: 7,
  actor, nextAddress,
});
assert.deepEqual(conflict, { ok: false, code: "VERSION_CONFLICT" });
assert.deepEqual(stale.counters(), { reads: 1, writes: 0 });

const forbidden = makeRepo(7, "UPDATED");
const denied = await new ChangeShippingAddress(forbidden.repo).execute({
  orderId: "ORD-7", expectedVersion: 7, nextAddress,
  actor: { ...actor, permissions: [] },
});
assert.deepEqual(denied, { ok: false, code: "FORBIDDEN" });
assert.deepEqual(forbidden.counters(), { reads: 0, writes: 0 });
~~~

The test proves the use case **does not write on stale versions or missing permissions**, yet fakes do not execute SQL transactions. Never conclude optimistic locking is safe solely because unit tests pass.

### 16.2. Application Scenario Matrix

| Condition | Expectation | Key observation |
| --- | --- | --- |
| Empty ID, negative/non-integer version, bad address. | `INVALID_INPUT`. | Repository not queried. |
| Actor lacks permission. | `FORBIDDEN`. | Repository not queried. |
| Repository returns `null`. | `NOT_FOUND`. | No write. |
| Repository returns order of wrong owner/tenant. | `NOT_FOUND`. | Does not disclose existence, no write. |
| Order `PACKED`. | `NOT_EDITABLE`. | Domain rejects, no write. |
| Client version differs from loaded version. | `VERSION_CONFLICT`. | Write not called. |
| Write returns `CONFLICT`. | `VERSION_CONFLICT`. | Never reports success. |
| Write returns `UPDATED`. | Success result / new version. | Assumes port has committed. |
| Repository throws `StoreUnavailable`. | `DEPENDENCY_UNAVAILABLE`. | Never disguised as 404/403. |
| Repository throws `StoreMisconfigured`. | Handled by outer error boundary. | Never returns customer `FORBIDDEN`. |
| Repository throws `CorruptStoredOrder`. | Handled by outer error boundary. | Never disguised as `NOT_FOUND`. |

### 16.3. Thorough Tests Do Not Assert Status Alone

A helpful unit test also verifies:

- Whether output ports were called or skipped when unauthorized.
- `AddressChange` payload is passed accurately without old values.
- `newVersion` is returned only when committed.
- Error codes contain no raw driver messages.
- No domain mutations occur when input data is invalid.
- Outcomes do not leak `tenantId`/`customerId` beyond published fields.

## 17. Adapter Contract Tests: Verifying Port Promises with Fake Drivers and Real DBs

### 17.1. Testing the SQLSTATE Classifier

A fake driver can throw an object with a defined `code`:

~~~ts
// infrastructure/sql/sql-shipping-address-repository.test.ts
import { strict as assert } from "node:assert";
import { SqlShippingAddressRepository } from
  "./sql-shipping-address-repository";
import {
  StoreUnavailable, StoreMisconfigured, UnexpectedStoreFailure,
} from "../../application/shipping-address-repository";

const failWith = (code: string) => ({
  async findOrderInTenant(): Promise<null> {
    throw { code, detail: "Raw content must not leak" };
  },
  async updateAddressAtomically(): Promise<0> {
    return 0;
  },
});

await assert.rejects(
  new SqlShippingAddressRepository(failWith("08006"))
    .findInTenant("ORD-7", "TENANT-1"),
  StoreUnavailable,
);

await assert.rejects(
  new SqlShippingAddressRepository(failWith("42501"))
    .findInTenant("ORD-7", "TENANT-1"),
  StoreMisconfigured,
);

await assert.rejects(
  new SqlShippingAddressRepository(failWith("UNKNOWN"))
    .findInTenant("ORD-7", "TENANT-1"),
  UnexpectedStoreFailure,
);
~~~

This test only proves **the translator when the driver returns the assumed error shape**. It does not prove the real driver always puts SQLSTATE in `error.code`. Add tests with the real ORM/driver, ideally in a controlled database environment.

### 17.2. Testing the Stored Data Mapper

| Driver return value | Expectation |
| --- | --- |
| `null`. | Repository returns `null`; does not throw. |
| Valid row version `7`. | Returns restored `Order` and `version=7`. |
| Row `status="UNKNOWN"`. | Throws `CorruptStoredOrder`. |
| Row `version="7"` when contract expects number. | Throws `CorruptStoredOrder` or adapter parses per defined convention. |
| Address row missing `province_code`. | Throws `CorruptStoredOrder`. |
| Driver returns `42501`. | Throws `StoreMisconfigured`, never `FORBIDDEN`. |

Never catch corrupted data into `null`: doing so removes the signal to repair data and misleads customers into thinking orders do not exist.

### 17.3. Optimistic Concurrency Integration Tests

With a real database:

1. Create a `PLACED` order at version `7`.
2. Have two transactions/requests both read version `7`.
3. Both invoke conditional update with version `7`.
4. Confirm **only one** transaction updates and commits; the other receives `CONFLICT` or a serialization failure handled per contract.
5. Re-read and confirm version `8` and the winner's address.
6. Transition the order to `PACKED` via another write path; confirm the address update cannot overwrite it.

Tests must also confirm the same `id` in another tenant is not updated when tenant mismatches. If the schema allows duplicate IDs across tenants, design primary/unique keys accordingly.

### 17.4. Testing Commits and Uncertain States

Do not test `rowsAffected = 1` alone. Test:

- Driver reports one row affected yet transaction rolls back -> **must not return `UPDATED`**.
- Connection dies before commit -> unavailable, never conclude persisted.
- Commit succeeds yet client loses ACK -> verify safe reconciliation/retry code.
- Unexpected unique constraint violated -> never blindly map to version conflict.
- SQL adapter returns more than one row -> adapter error, never report update succeeded.

### 17.5. Contract Tests for Gateway SDK

Fake responses:

~~~ts
const vendor200 = {
  async checkArea() {
    return { statusCode: 200, body: { available: true } };
  },
};
const vendor403 = {
  async checkArea() {
    return { statusCode: 403, body: { code: "INVALID_API_KEY" } };
  },
};
~~~

Adapter tests must check 200 -> `SUPPORTED`, 404 + `AREA_UNSUPPORTED` -> `UNSUPPORTED`, 403 -> `CarrierMisconfigured`, 429/503 -> `CarrierUnavailable`, malformed JSON -> `InvalidCarrierReply`. If the real SDK schema differs from the assumed types, contract tests against an integration sandbox catch it before domain logic is impacted.

## 18. Anti-Patterns to Avoid

### 18.1. Repository Throws Raw Infrastructure Errors

~~~ts
// Wrong: use case must import concrete driver error class.
throw new PrismaClientKnownRequestError(...);
~~~

Replace with **driver-independent** outcomes or application/infrastructure errors declared by the port.

### 18.2. `catch (error) { return null; }`

~~~ts
// Wrong: dropped DB connection is treated as missing record.
try {
  return await db.find(id);
} catch {
  return null;
}
~~~

Return `null` only when **the query executed properly and confirmed no matching record in scope**. Connection, credential, and data-corruption errors need their own paths.

### 18.3. `catch (error) { return CONFLICT; }`

Not every write-time exception is a conflict. Timeouts can happen after commit; bad credentials are not stale versions; missing schema columns are not contention bugs. Return `CONFLICT` only when update predicates fail to match or an **explicitly contract-defined** conflict signal occurs.

### 18.4. Translating `42501` into HTTP 403 for Users

An application account lacking `UPDATE orders` permission does not prove the customer lacks permission. Returning 403 can reject every customer until service credentials are fixed with zero monitoring alerts. This is an **operational fault** needing outer handling/alerting.

### 18.5. Inferring Order Deletion from `0 rows`

`0` can stem from version, tenant, owner, or status. For updates after a successful load, `CONFLICT` is often the truer contract. Distinguishing deletion requires an additional query **and** permission check; never leak another user's resource details.

### 18.6. Dropping Raw Exceptions Into Output DTOs

~~~ts
// Wrong: JSON serialization may leak SQL text, metadata, and PII.
return { ok: false, error: driverError };
~~~

Output DTOs should carry stable error codes and safe permitted metadata such as `requestId`; diagnostic logging is a separate responsibility.

### 18.7. Generic CRUD Without Consistency Guarantees

`update(id, data)` obscures tenant, version, status, and commit requirements. Even if a generic repository is used in infrastructure, application ports must state exact **semantics** the use case depends on.

### 18.8. Retrying Every Error or Every Conflict

Retrying bad credentials adds load and alerts without fixing the root cause. Retrying `VERSION_CONFLICT` with a stale version can loop forever. Retrying non-idempotent operations with side effects can duplicate impacts. Define policies per **operation safety and error type**.

### 18.9. Swapping ORMs Forces Error-Code Changes Across Application

If dozens of use cases check `P2002`, `P2025`, or `sqlState`, driver exceptions have become part of the application API. Introduce an **adapter translation boundary** turning technology codes into inner-owned port semantics.

### 18.10. Letting Gateway SDKs Decide Product Policy

A partner API returning `409 CAPACITY_CHANGED` does not automatically share the same meaning as an internal order's `VERSION_CONFLICT`. The application must explicitly specify when to requote, switch providers, or reject; the gateway only translates responses per defined semantics.

## 19. Workflow for Refactoring a Repository That Leaks Driver Errors

Suppose legacy code looks like:

~~~ts
// Legacy code: use case knows SQL and HTTP.
async function updateAddress(req: Express.Request, res: Express.Response) {
  try {
    await prisma.order.update({
      where: { id: req.params.id },
      data: { address: req.body.address },
    });
    res.status(200).json({ ok: true });
  } catch (error) {
    res.status(409).json({ error: String(error) });
  }
}
~~~

Refactor step by step:

1. **Document current contract and risks:** who can edit, valid states, tenants, versions, errors, and leaked data.
2. **Specify outcomes:** `INVALID_INPUT`, `FORBIDDEN`, `NOT_FOUND`, `NOT_EDITABLE`, `VERSION_CONFLICT`, `DEPENDENCY_UNAVAILABLE`, and internal faults.
3. **Extract entity/domain policy:** `Order.changeShippingAddress` checks only invariants, importing no ORM.
4. **Define input/output DTOs:** trusted actor, client `expectedVersion`, address; result union free of HTTP status codes.
5. **Define application-owned output ports:** `findInTenant`, `updateAddressIfVersion` with explicit postconditions.
6. **Write the SQL adapter:** map rows/exceptions, never return ORM proxies, and avoid arbitrary message matching.
7. **Add optimistic concurrency:** check client version and atomic SQL `WHERE tenant/owner/status/version`.
8. **Classify infrastructure errors:** unavailable, misconfigured, corrupt, unexpected; never disguise as business permissions.
9. **Slim down the controller:** parse HTTP, extract verified actor, call input boundary, map results to HTTP.
10. **Separate logging/monitoring:** correlation IDs and safe error codes, redaction, no leaked SQL/SDK responses.
11. **Write layered tests:** domain, fake use cases, fake-driver adapter, SQL concurrency integration, gateway contract.
12. **Exercise race/commit failures:** 0 rows, deadlocks, rollbacks, unknown commit outcomes, and stale client intent.
13. **Migrate route by route / channel by channel:** avoid keeping old controller logic alongside new use case policies.
14. **Verify the Dependency Rule:** application/domain import no driver exceptions, ORMs, SDKs, or HTTP frameworks.

### 19.1. Refactoring Does Not Mean Changing Business Errors

If the product previously returned 404 when a user could not see another user's order, do not accidentally turn it into 403 and disclose resources simply because a new mapper has an `ACCESS_DENIED` label. If changing policy deliberately, document the API contract, security impact, and tests.

### 19.2. Verify Observability Before Releasing

Misclassified failures cost customers recovery options or blind operations teams to alerts:

- 503 fits temporarily unavailable dependencies.
- 500 or internal alerts fit broken credentials/schemas.
- 409 fits known business/version conflicts.
- 404 hides resources not found within permission scope.
- 403 fits business capabilities an actor lacks.

These are **example mappings**; API contracts may use Problem Details, gRPC statuses, or different codes. What stays constant is **never treating driver exceptions as business truth**.

## 20. Practice Exercises

### Exercise A — Distinguishing Two Kinds of "Permission Denied"

Customer A has address-edit permission yet the database reports SQLSTATE `42501`; on another turn, customer B lacks `order:change-shipping-address`.

**Task:** which layer owns each case, and what should be returned to HTTP and operations?

**Hint:** `42501` is a DB connection privilege fault; the adapter translates it into `StoreMisconfigured` so the outer handler returns a generic internal message and alerts; customer B gets `FORBIDDEN` from the use case, which HTTP may map to 403. Never use the same 403 for both.

### Exercise B — `NOT_FOUND` or `CONFLICT`?

The use case loaded order version `7` successfully. Before writing, a worker transitions the order to `PACKED` and increments version to `8`. `UPDATE WHERE status='PLACED' AND version=7` affects 0 rows.

**Task:** what should the adapter return? Why should it not conclude the order does not exist?

**Hint:** `CONFLICT`, because write predicates no longer match. The row may still exist with updated status/version. The use case returns `VERSION_CONFLICT`; reloading reveals `PACKED` and handles it per policy.

### Exercise C — Stale Client Intent

A customer loads order version `4`; someone else updates it to `5`. When the customer submits a new address, the use case loads version `5`, writes with that same version `5`, and returns success.

**Task:** what is still missing even though SQL used optimistic locking?

**Hint:** The client must send `expectedVersion=4`; the use case compares it against loaded version `5` and returns `VERSION_CONFLICT`. SQL CAS using only the freshly read version does not protect intent formed on stale UI data.

### Exercise D — SQL Unique Violation

A reference-issuing use case gets error `23505` from index `orders_external_reference_key`; another time `23505` comes from an audit table constraint.

**Task:** can `REFERENCE_TAKEN` be returned for both?

**Hint:** No. Map only when constraint and operation match the reference-creation contract. Other unique violations may be internal bugs. Never expose constraint names in responses.

### Exercise E — Carrier API Returns 403

The carrier SDK returns `403 INVALID_API_KEY` even though the user is authenticated and permitted to check delivery regions.

**Task:** why not return user `FORBIDDEN`?

**Hint:** This is an integration service credential fault; the gateway translates it to `CarrierMisconfigured`/internal fault for operations to handle. Users cannot issue new API keys for the application.

### Exercise F — Not Disclosing Another Tenant's Resources

A customer in `TENANT-A` sends an order ID that exists only in `TENANT-B`. A developer wants to return `FORBIDDEN` because "the ID exists but belongs to the wrong tenant".

**Task:** propose a safe repository contract and mapping.

**Hint:** `findInTenant(id, TENANT-A)` returns `null`; the use case returns `NOT_FOUND` for the current tenant scope. If choosing to distinguish 403, publish an explicit policy and assess enumeration risks; never use driver exceptions to infer that.

### Exercise G — Lost ACK After Commit

The DB updated the address to version `9` and then the connection dropped before the adapter received the response. The client gets `DEPENDENCY_UNAVAILABLE` and wants to auto-resend.

**Task:** state at least two risks and a reconciliation approach.

**Hint:** The outcome is uncertain; retrying may conflict due to stale version or duplicate side effects in more complex operations. Perform an authorized re-read, verify address/version, and add idempotency keys/outbox if external side effects exist.

### Exercise H — Do Fake Tests Prove SQL Is Safe?

Use case unit tests use a fake returning `{ kind:"UPDATED", newVersion:8 }`, while the real adapter runs `UPDATE orders SET address=... WHERE id=:id`.

**Task:** identify the violated port promises and tests to add.

**Hint:** Missing tenant/owner/status/version CAS and the commitment to return `UPDATED` only after commit. Add adapter contract/integration tests with two competing transactions, cross-tenant orders, `PACKED` status, and rollbacks.

### Exercise I — Catching Errors by Message

A developer writes `if (error.message.includes("duplicate")) return CONFLICT`. After changing locale/driver, the message changes even though the error category is identical.

**Task:** what is a more durable fix?

**Hint:** Extract a translator inside the adapter using official error codes and known constraint names for matching operations, tested against the driver/ORM. Unknown codes are unexpected, never guessed.

### Exercise J — Choosing Retry Policies for Three Failures

Three failures occur consecutively: `VERSION_CONFLICT` with a stale `expectedVersion`, `StoreUnavailable` due to a deadlock, and `StoreMisconfigured` due to bad credentials.

**Task:** which cases can retry, and what conditions must be added?

**Hint:** Conflicts require reloading/re-evaluating intent, never retrying the same payload infinitely. Deadlocks can have bounded retries of the entire transaction if safe/idempotent. Bad credentials should not continuously retry; fix configuration and alert.

## 21. Review Checklist for Repository/Gateway Error Boundaries

- [ ] Output ports live in application and import no ORM/SQL/SDK exceptions.
- [ ] `NOT_FOUND` carries meaning within a **defined access scope**, making no global claims.
- [ ] Missing actor capability permissions are decided in application/authorization policy.
- [ ] DB/SDK credential or privilege faults are **never** mapped to actor `FORBIDDEN`.
- [ ] Conflicts have clear meaning: stale client version, optimistic concurrency, or known business constraint.
- [ ] Corrupted stored records are never masked as `NOT_FOUND`.
- [ ] Never catch all exceptions and return `null`, `false`, `CONFLICT`, or `INVALID_INPUT`.
- [ ] Adapters translate only documented error codes/constraints within the right operation context.
- [ ] Unrecognized driver error codes are never guessed as business outcomes.
- [ ] Port outcomes use clear types/discriminated unions; abnormal failures use technology-neutral types.
- [ ] `UPDATED`/`SAVED` means committed successfully; never returned before commit.
- [ ] `CONFLICT` guarantees the current operation did not succeed per contract.
- [ ] SQL updates include tenant, owner, status, and version predicates when required by business logic.
- [ ] Every write path touching the same aggregate updates version consistently.
- [ ] Inputs carry `expectedVersion` from the UI when stale client intent must be guarded.
- [ ] Provider/SDK HTTP statuses never directly dictate public HTTP statuses.
- [ ] Post-commit timeouts and retry idempotency/reconciliation are addressed.
- [ ] Controllers map only application codes, never parsing SQLSTATE or exception messages.
- [ ] Error presenters/responses contain no SQL text, stack traces, raw SDK bodies, tokens, schemas, or PII.
- [ ] Logging/tracing uses correlation IDs, redaction, and appropriate access controls.
- [ ] Domain/use case unit tests use fake ports with no DB/SDK setup.
- [ ] Adapter contract tests cover null, conflict, permissions, unavailable, corruption, and unknown codes.
- [ ] SQL integration tests cover CAS, rollbacks, races, and tenant isolation.
- [ ] SDK contract tests verify vendor codes against the agreed schema.
- [ ] Dependency Rule is enforced: inner rings import no concrete adapters or frameworks.

## Conclusion

**Not found, conflict, and access errors are not three different names for one exception.** `NOT_FOUND` is a lookup result within a permission scope, `VERSION_CONFLICT` is an anti-overwrite guarantee when data changes, and `FORBIDDEN` is an application authorization decision. Meanwhile, missing DB privileges, bad SDK credentials, dropped connections, and corrupted stored data are **infrastructure or integration incidents** that cannot be blamed on users.

In Clean Architecture, **repository/gateway ports** declare capabilities and postconditions meaningful to use cases; **adapters** execute SQL/APIs and translate technical error codes; **entities** guard invariants; **use cases** decide application outcomes; **HTTP/CLI/worker adapters** choose presentation, reactions, and retries; and the **composition root** wires them together under the Dependency Rule.

When error contracts are designed clearly, switching ORMs or carriers does not require changing policies, tests can verify each layer independently, and users never see SQLSTATE, stack traces, or internal details. More importantly, the system distinguishes **conflicts needing a reload**, **permissions needing verification**, **temporarily faulty services**, and **configuration incidents needing remediation**, instead of accidentally corrupting business logic or leaking data through a driver exception.
