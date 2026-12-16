# Separating State-Changing Commands from Read Queries

## Lesson Objectives

In the **Data APIs** chapter of **Data Oriented Programming**, separating *data models* from *processing functions* is still not enough if an API both returns information and silently mutates state. When that happens, callers struggle to know whether a read operation is safe to repeat, cache, use for reporting, or run concurrently with other tasks.

A design that is easy to reason about clearly separates:

- **Command:** expresses an intent asking the system to **change state**, which may be accepted or rejected under business rules.
- **Query:** requests to **observe state or computed results**, without altering business state merely because someone read it.

This mindset is commonly called **Command–Query Separation (CQS)**. When applied at the architectural level with separate read and write models, it can become **Command Query Responsibility Segregation (CQRS)**. Separating two functions does not automatically require two databases, event queues, or event sourcing.

After this lesson, you will be able to:

1. Design command/query contracts for a concrete data domain rather than building "do-everything" APIs.
2. Write commands containing **identifier, intent, change payload, and expected version**; validate commands at system boundaries.
3. Write state-transition functions returning **new data**, separated from read functions and query projections.
4. Handle stale snapshot reads, concurrent writes, duplicate request retries, and read-model sync lag.
5. Weigh benefits and costs of separating read/write representations for memory locality, batch processing, ECS, or vectorizable numeric calculations.

## 1. The Command–Query Boundary Is an Effects Contract

Consider an order feature. Users need to open an order, increase a product's quantity, and confirm order submission.

| Need | Operation Type | Contract Guarantee |
| --- | --- | --- |
| View order O-501 | Query | Return observable data; never silently change quantities or order status |
| View total amount | Query | Compute from a defined order version without mutating line items |
| Change line L-1 quantity to 4 | Command | Verify permissions, order status, quantity, and version before writing |
| Submit order for processing | Command | Transition only from valid states; every transition must be recorded |
| View submitted orders | Query | Return list matching filter criteria and published freshness policy |

A query does not mean **the entire infrastructure produces zero side effects**: the server may still write access logs, increment observability counters, or populate internal caches. What matters is that **queries must not silently alter the business state the user is asking about**. Likewise, view counters or poorly specified access-history updates should not change the outcomes of subsequent queries.

Commands and queries also differ from events:

- **Command:** *"Change line L-1 quantity to 4."* It expresses **intent**, which can be rejected.
- **Event:** *"Line L-1 quantity changed from 2 to 4 at version 2."* It describes **a fact that has occurred** under a defined contract.
- **Query:** *"What is the current quantity of line L-1?"* It asks for observable data.

Never send an event as if it were a command awaiting approval. Similarly, read functions must not unilaterally trigger a new state transition.

### An Error-Prone API

```ts
// Do not mix querying and business state mutation like this:
type MutableOrder = { status: "draft" | "submitted" };

function getOrderAndMarkSubmitted(order: MutableOrder): MutableOrder {
  order.status = "submitted"; // Side effect unpredictable from the "get..." name
  return order;
}
```

If a screen merely wants to load data for display and calls this function, the order can change status unexpectedly. Every re-read, cache miss, retry, or page reload becomes dangerous. Proper naming is only step one; you must **remove write authority from query paths**.

## 2. Modeling Business Data with Clear Contracts

We use a small order to trace all transformations. Prices in the example are integers in **VND**, and the order total is the sum of `quantity × unitPriceVnd` across lines. This is an illustrative order-value metric excluding tax, discounts, shipping, or refunds.

```ts
type OrderStatus = "draft" | "submitted" | "cancelled";

type OrderLine = Readonly<{
  lineId: string;
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;

type Order = Readonly<{
  id: string;
  customerId: string;
  status: OrderStatus;
  version: number;
  lines: readonly OrderLine[];
}>;

const orderV1: Order = {
  id: "O-501",
  customerId: "C-01",
  status: "draft",
  version: 1,
  lines: [
    { lineId: "L-1", sku: "P-01", quantity: 2, unitPriceVnd: 150_000 },
    { lineId: "L-2", sku: "P-02", quantity: 1, unitPriceVnd: 80_000 },
  ],
};
```

**Business invariants** for the example:

- `id` and `lineId` are stable identifiers; `lineId` values within the same order are unique.
- `quantity` is a safe positive integer; `unitPriceVnd` is a safe non-negative integer.
- `version` is a positive integer that increments when an update command is accepted.
- Only orders in `draft` status may change quantities or be submitted.
- Changing quantity keeps the locked price on the line; it does not re-fetch prices from the product catalog.
- Total amount and every multiplication/sum must stay within JavaScript's `Number.isSafeInteger` range.

When receiving data from an API or DB, **validate** these conditions. `Readonly` declarations are only a TypeScript type contract; they neither validate JSON nor freeze JavaScript objects at runtime.

### Pure Data-Processing Function

```ts
function totalVnd(order: Order): number {
  let total = 0;

  for (const line of order.lines) {
    if (
      !Number.isSafeInteger(line.quantity) || line.quantity <= 0 ||
      !Number.isSafeInteger(line.unitPriceVnd) || line.unitPriceVnd < 0
    ) {
      throw new Error("Invalid order line");
    }

    const lineAmount = line.quantity * line.unitPriceVnd;
    if (!Number.isSafeInteger(lineAmount)) {
      throw new Error("Line amount exceeds safe integer range");
    }

    total += lineAmount;
    if (!Number.isSafeInteger(total)) {
      throw new Error("Order total exceeds safe integer range");
    }
  }

  return total;
}

console.log(totalVnd(orderV1)); // 380000
```

`totalVnd` computes solely from its input. Given the same valid, unmodified `Order`, it returns the same value. It can be called from queries, command validators, or reports without storing redundant state inside the order object.

## 3. Commands Express Intent, Not Direct Object Writes

A command should state **what to do**, **which record it targets**, and **which version it is based on**. We define two commands:

```ts
type ChangeLineQuantity = Readonly<{
  type: "ChangeLineQuantity";
  commandId: string;
  orderId: string;
  expectedVersion: number;
  lineId: string;
  quantity: number;
}>;

type SubmitOrder = Readonly<{
  type: "SubmitOrder";
  commandId: string;
  orderId: string;
  expectedVersion: number;
}>;

type OrderCommand = ChangeLineQuantity | SubmitOrder;

const changeCommand: ChangeLineQuantity = {
  type: "ChangeLineQuantity",
  commandId: "REQ-001",
  orderId: "O-501",
  expectedVersion: 1,
  lineId: "L-1",
  quantity: 4,
};
```

Using a **discriminated union** on `type` lets handlers know precisely which command is requested. `commandId` identifies the request for infrastructure-level retry/idempotency handling; it does not imply every command is automatically safe to replay blindly.

`expectedVersion` expresses the intent "accept this command only if the order is still at the version I read". If a command arrives after another update, the system should report a conflict and ask the caller to fetch the newer version instead of overwriting blindly.

**Avoid designing commands like `UpdateOrder(order: Order)` that let clients send whole objects and swap them straight into storage.** That makes it hard to control writable fields, risks losing concurrent updates, and accidentally opens fields like `version`, `customerId`, or locked prices to modification.

## 4. Separating Business Decisions from Storage Actions

A **pure state-transition function** takes the current snapshot and a valid command, and returns a new snapshot. It can reject the command with an error, yet never mutates input objects or accesses the network or database.

```ts
function nextVersion(current: number): number {
  if (!Number.isSafeInteger(current) || current < 1) {
    throw new Error("Invalid current version");
  }

  const next = current + 1;
  if (!Number.isSafeInteger(next)) {
    throw new Error("Version exceeds safe range");
  }
  return next;
}

function evolveOrder(current: Order, command: OrderCommand): Order {
  if (command.orderId !== current.id) {
    throw new Error("Command does not belong to this order");
  }
  if (
    !Number.isSafeInteger(command.expectedVersion) ||
    command.expectedVersion !== current.version
  ) {
    throw new Error("Order version conflict");
  }

  if (command.type === "ChangeLineQuantity") {
    if (current.status !== "draft") {
      throw new Error("Only draft orders can be edited");
    }
    if (
      !Number.isSafeInteger(command.quantity) ||
      command.quantity <= 0
    ) {
      throw new Error("Quantity must be a safe positive integer");
    }

    let found = false;
    const nextLines = current.lines.map((line) => {
      if (line.lineId !== command.lineId) return line;
      found = true;
      return { ...line, quantity: command.quantity };
    });

    if (!found) throw new Error("Line item not found");

    const updated: Order = {
      ...current,
      lines: nextLines,
      version: nextVersion(current.version),
    };
    totalVnd(updated); // Verify total on the new version.
    return updated;
  }

  if (command.type === "SubmitOrder") {
    if (current.status !== "draft") {
      throw new Error("Only draft orders can be submitted");
    }
    if (current.lines.length === 0) {
      throw new Error("Cannot submit an order with no lines");
    }

    totalVnd(current);
    return {
      ...current,
      status: "submitted",
      version: nextVersion(current.version),
    };
  }

  // If another command type is added later, TypeScript enforces exhaustiveness.
  const neverCommand: never = command;
  throw new Error("Unsupported command: " + String(neverCommand));
}
```

Two noteworthy points:

1. In the `ChangeLineQuantity` branch, the function creates **a new lines array and a new object for the modified line**; unchanged lines are reused by reference. This structural sharing is safe when shared objects are genuinely never mutated by any writer.
2. The `SubmitOrder` branch returns a new order object with updated `status` and `version`. Because it does not alter `lines`, the lines array can be reused when immutability contracts are honored.

**Distinguish two concepts:** `evolveOrder` checks the version on the supplied snapshot, yet does not guarantee **atomic** updates in a real database. To prevent lost updates across processes, version checking and writing must happen in one properly guarded storage operation (see Section 8).

### Trial Flow

```ts
const orderV2 = evolveOrder(orderV1, changeCommand);

console.log(totalVnd(orderV1)); // 380000, unchanged
console.log(totalVnd(orderV2)); // 680000
console.log(orderV1.version);   // 1
console.log(orderV2.version);   // 2

const submitCommand: SubmitOrder = {
  type: "SubmitOrder",
  commandId: "REQ-002",
  orderId: "O-501",
  expectedVersion: 2,
};

const orderV3 = evolveOrder(orderV2, submitCommand);

console.log(orderV3.status);  // "submitted"
console.log(orderV3.version); // 3
console.log(orderV2.status);  // "draft", intact
```

Multiple versions can coexist so readers that grabbed an older snapshot can finish their work. For "latest" display behavior, the system must define when readers switch to newer versions.

## 5. Queries Return Read Representations, Not Write Authority

Not every reader needs the full `Order` structure. A detail page needs line items, whereas an order list needs only order ID, status, and total amount. We can define two **read DTOs** (*Data Transfer Objects*):

```ts
type OrderDetail = Readonly<{
  id: string;
  customerId: string;
  status: OrderStatus;
  version: number;
  lines: readonly OrderLine[];
  totalVnd: number;
}>;

type OrderSummary = Readonly<{
  id: string;
  status: OrderStatus;
  version: number;
  totalVnd: number;
}>;

function getOrderDetail(order: Order): OrderDetail {
  return {
    id: order.id,
    customerId: order.customerId,
    status: order.status,
    version: order.version,
    // Do not hand out raw source array references to untrusted callers.
    lines: order.lines.map((line) => ({ ...line })),
    totalVnd: totalVnd(order),
  };
}

function getOrderSummary(order: Order): OrderSummary {
  return {
    id: order.id,
    status: order.status,
    version: order.version,
    totalVnd: totalVnd(order),
  };
}

console.log(getOrderSummary(orderV1));
// { id: "O-501", status: "draft", version: 1, totalVnd: 380000 }

console.log(getOrderSummary(orderV3));
// { id: "O-501", status: "submitted", version: 3, totalVnd: 680000 }
```

`getOrderDetail` copies the array and each line object because the example assumes DTOs may cross a boundary where receivers are untrusted or runtime-mutable. For JSON APIs, serialization already creates an independent representation; when passing objects directly in-process, watch for reference aliasing. If all parties honor immutability contracts, safe sharing can be chosen instead of copying on every read.

`Readonly` assists only type checking; it **does not** guarantee DTOs cannot be mutated at runtime. Observable immutability comes from ownership policies, appropriate copying, freezing where suitable, or serialization boundaries.

A query should have these properties:

- **Does not change business state** of the order it reads.
- **Has an explicit output:** which fields are returned, whether sensitive data is masked, what units and filters apply.
- **Has a freshness policy:** whether it returns the latest version from the source or allows a slightly lagging read model.
- **Checks read permissions** independently of authority to submit state-changing commands.
- **Does not require clients to know storage layouts:** queries can return DTOs rather than exposing `Map`, buffers, or internal SoA columns.

## 6. Combining Commands and Queries at the Application Boundary

In a single-process learning example, a private `Map` can serve as state storage. Read functions call projections; write functions validate commands and update the record in the store.

```ts
const orderStore = new Map<string, Order>([
  [orderV1.id, orderV1],
]);

function queryDetail(orderId: string): OrderDetail {
  const current = orderStore.get(orderId);
  if (!current) throw new Error("Order not found");
  return getOrderDetail(current);
}

function executeCommand(
  command: OrderCommand
): Readonly<{ orderId: string; version: number }> {
  const current = orderStore.get(command.orderId);
  if (!current) throw new Error("Order not found");

  const next = evolveOrder(current, command);
  orderStore.set(command.orderId, next);

  return { orderId: next.id, version: next.version };
}

const detailBefore = queryDetail("O-501");
const result = executeCommand(changeCommand);
const detailAfter = queryDetail("O-501");

console.log(detailBefore.totalVnd); // 380000
console.log(result.version);        // 2
console.log(detailAfter.totalVnd);  // 680000
```

This is an **in-memory storage adapter for illustration**: `executeCommand` uses `Map.set` because the store is **designated with write authority**, while `evolveOrder` and the query functions stay decoupled. Mutating a module-owned `Map` internally does not conflict with the goal of curbing uncontrolled mutable state.

The example lacks persistence, user authentication, authorization, durable `commandId` logs, and multi-process concurrency. In particular, it is **not a multi-server transaction pattern**; never copy it verbatim to handle real orders under write contention.

A data flow can be illustrated as:

```mermaid
flowchart LR
    A["API receives request"] --> B{"Command or Query?"}
    B -->|Command| C["Validate data and write permission"]
    C --> D["Compute new state"]
    D --> E["Conditional write to authoritative source"]
    B -->|Query| F["Read snapshot / read model"]
    F --> G["Project to DTO"]
    G --> H["Return data to client"]
    E --> I["Return command outcome"]
```

In a real application, command orchestration may handle authentication, transactions, event emission, and idempotency checks. Business computation should still keep clear inputs/outputs for independent testing.

## 7. Validating External Commands: TypeScript Does Not Replace Validation

A JSON request from the network must be treated as `unknown`. Casting `payload as ChangeLineQuantity` only alters compiler assumptions; it does not make data safe at runtime.

```ts
function isRecord(value: unknown): value is Record<string, unknown> {
  return (
    value !== null &&
    typeof value === "object" &&
    !Array.isArray(value)
  );
}

function nonEmptyId(value: unknown, field: string): string {
  if (typeof value !== "string") {
    throw new Error(field + ": must be a string");
  }
  const id = value.trim();
  if (!/^[A-Za-z0-9-]{1,60}$/.test(id)) {
    throw new Error(field + ": invalid identifier");
  }
  return id;
}

function parseChangeQuantity(input: unknown): ChangeLineQuantity {
  if (!isRecord(input) || input.type !== "ChangeLineQuantity") {
    throw new Error("Invalid command type");
  }

  if (
    typeof input.expectedVersion !== "number" ||
    !Number.isSafeInteger(input.expectedVersion) ||
    input.expectedVersion < 1
  ) {
    throw new Error("Invalid expectedVersion");
  }

  if (
    typeof input.quantity !== "number" ||
    !Number.isSafeInteger(input.quantity) ||
    input.quantity <= 0
  ) {
    throw new Error("quantity must be a safe positive integer");
  }

  return {
    type: "ChangeLineQuantity",
    commandId: nonEmptyId(input.commandId, "commandId"),
    orderId: nonEmptyId(input.orderId, "orderId"),
    expectedVersion: input.expectedVersion,
    lineId: nonEmptyId(input.lineId, "lineId"),
    quantity: input.quantity,
  };
}
```

This function illustrates validating **request shape**. It does not prove the caller owns the order, check action permissions, verify the order exists, or replace invariants checked by `evolveOrder` and storage.

Separately specify:

- **Authentication:** who is the caller?
- **Authorization:** is the caller allowed to view or modify **this specific order**?
- **Validation:** does the request match structural, value-range, and business rules?
- **Concurrency control:** does the order's state still match the version the caller relied upon?
- **Persistence:** how are writes executed and confirmed?

In particular, `customerId` or edit authority should never be trusted simply because the client claimed it in the request body. Authorization must rely on authenticated identity and authoritative data sources.

## 8. Concurrent Writes, Retries, and Idempotency

### 8.1. Version Checks Must Be Atomic with Writes

Suppose users A and B both read `version = 1`. A sends a command changing quantity to 4; B sends a command changing it to 5.

If the system merely runs "read → check version → compute → write" as unprotected steps, two processes can both pass the check and overwrite each other. This is a **lost update** bug.

One storage-layer protection is **optimistic concurrency control**:

```sql
-- Illustrates the idea; not the full schema storing order lines.
UPDATE orders
SET version = 2
WHERE id = 'O-501' AND version = 1;

-- Must verify exactly 1 row was updated.
-- Line-item changes and the version increment must reside
-- within the same transaction or an appropriate atomic operation.
```

If 0 rows are updated, either the order does not exist or the version changed; the system must distinguish these and return a meaningful error. In practice, use parameterized queries, enforce authorization, and apply related updates **within a guaranteed transaction boundary**.

`evolveOrder` remains valuable: it models business policy and produces the next state from a snapshot. Yet the **repository** is where conditional checking/writing is enforced against the authoritative data source.

### 8.2. `expectedVersion` Differs from `commandId`

A client may send a command that the server processes successfully, only for the connection to drop before the client receives the response. The client resends the same command with `expectedVersion = 1`; meanwhile the order is already at version 2. Using version alone would report a conflict even though the original command succeeded.

`commandId` or an idempotency key helps recognize **a retransmission of the same request**. Real designs typically need to:

1. Define the key's uniqueness scope (e.g., caller + endpoint + `commandId`).
2. Store a payload fingerprint and the key's processing outcome.
3. Reject **reusing the same key with a different payload**.
4. When receiving the same key and same payload again, return the recorded outcome instead of executing the command a second time.
5. Record the idempotency result **in the same transaction** as the business update when strong guarantees are required.

An in-memory `Set` can demonstrate deduplication, but is insufficient for multi-server deployments, restarts, or concurrent in-flight requests. Moreover, **business-outcome idempotency** does not mean logs or HTTP handling never run twice.

### 8.3. Commands Do Not Always Succeed

A command can be rejected due to a stale version, disallowed state, invalid data, or missing permissions. Design explicit outcomes instead of "silently ignoring":

| Situation | Appropriate application response |
| --- | --- |
| Request data violates contract | Validation error identifying offending fields |
| No permission to edit order | Authorization error (subject to resource-hiding policy) |
| Order does not exist | Not-found error |
| `expectedVersion` is stale | Conflict error; instruct caller to fetch latest version |
| Order is `submitted` when editing quantity | State-transition violation error |
| Command persisted successfully | Return order ID and new version, or job status if asynchronous |

Not every error is `500`; specific HTTP status codes must align with the system's public API contract.

## 9. Do You Need a Separate Read Model Under CQRS?

**CQS** can be applied inside a single module over the same database tables. **Architectural CQRS** can extend into separate read and write models/paths. Choose stronger separation only when warranted:

- The write path needs to protect business invariants and manage contention.
- The read path has diverse query patterns needing dedicated indexes or derived data.
- Read traffic significantly exceeds write traffic, justifying dedicated read models.
- Certain screens tolerate data lagging by a few seconds to reduce primary-source read load.
- The team has the capacity to monitor lag, handle duplicate events, rebuild projections, and reconcile discrepancies.

For example, after an order-submission command, a read model can be built asynchronously:

```mermaid
flowchart TD
    A["SubmitOrder command"] --> B["Write to authoritative source"]
    B --> C["Durable event / outbox"]
    C --> D["Projector"]
    D --> E["OrderSummary table or cache"]
    F["GetOrderSummary query"] --> E
```

This introduces **data freshness** concerns: the command has succeeded at the source, yet queries reading the projection may still see the old version. The API must decide and publish its behavior, such as:

- Return `version = 3` after the command, allowing clients to wait until the projection reaches at least version 3.
- Support **read-your-writes** by reading directly from the authoritative source when just-made edits must be visible.
- Accept **eventual consistency** with bounded lag and indicators showing data is syncing.
- Return a fixed snapshot for tasks requiring cross-field consistency within a report.

**Separating commands and queries does not automatically create eventual consistency.** When sharing one database and transactional consistency boundaries, a post-commit query immediately sees the new state. Eventual consistency typically arises when intentionally introducing asynchronous projections or caches.

Also remember: **CQRS is not synonymous with event sourcing**. A system can store current state in a regular database, with or without events synchronizing read models. Event sourcing is a separate choice with its own costs and constraints.

## 10. Mapping Command/Query Contracts to HTTP APIs

This mindset maps cleanly onto HTTP/REST without turning HTTP verbs into the sole definition of commands and queries.

| Illustrative Endpoint | Meaning | Rule |
| --- | --- | --- |
| `GET /orders/O-501` | Query for details | Does not alter business state |
| `GET /orders/O-501/summary` | Query for total | Never mutates order; explicit version/freshness |
| `PATCH /orders/O-501/lines/L-1` | Command setting quantity | Checks permissions, `quantity`, version |
| `POST /orders/O-501/submission` | Command submitting order | Checks state transition, retries, idempotency |

Example payload for changing quantity:

```json
{
  "type": "ChangeLineQuantity",
  "commandId": "REQ-001",
  "orderId": "O-501",
  "lineId": "L-1",
  "quantity": 4,
  "expectedVersion": 1
}
```

Example response after successful write:

```json
{
  "orderId": "O-501",
  "version": 2
}
```

In HTTP, queries using `GET` should respect the method's **safe** semantics: clients and proxies can repeat or prefetch them without causing business mutations. `PATCH` and `POST` are not safe by default when replayed; setting a quantity to a fixed value may be semantically idempotent, yet still requires version-conflict and retry handling.

You can use the `If-Match` header with an ETag/version instead of `expectedVersion` in the body if aligned with the HTTP contract. Explicitly define error policies (such as `409 Conflict`, `412 Precondition Failed`, `422 Unprocessable Content`), caching, authentication, and authorization rather than treating these snippets as production-complete.

## 11. Connection to Data Oriented Programming and Performance

Separating commands from queries creates **independent optimization room** without breaking business contracts:

### Write Path: Clear Invariants, Clear Ownership

An order-update command typically modifies a few fields while checking many business rules. Modeling with `Order`, `OrderLine`, and `evolveOrder` makes logic readable, testable, and explicit about which writer may alter data.

A program can use mutable state **inside storage or a workspace exclusively owned by a task**. What to avoid is readers arbitrarily holding shared references and mutating state outside commands.

### Read Path: Representations Tailored to Access Patterns

A detail view wants a complete order, so a nested object makes sense. A report scanning millions of lines to sum totals can benefit from a columnar representation:

```ts
type QuantityPriceColumns = Readonly<{
  quantities: Float64Array;
  pricesVnd: Float64Array;
}>;

function sumLineAmounts(columns: QuantityPriceColumns): number {
  if (columns.quantities.length !== columns.pricesVnd.length) {
    throw new Error("Both columns must have the same length");
  }

  let total = 0;
  for (let i = 0; i < columns.quantities.length; i++) {
    const amount = columns.quantities[i]! * columns.pricesVnd[i]!;
    if (!Number.isSafeInteger(amount)) {
      throw new Error("Line amount exceeds safe integer range");
    }
    total += amount;
    if (!Number.isSafeInteger(total)) {
      throw new Error("Total exceeds safe integer range");
    }
  }

  return total;
}

const columns: QuantityPriceColumns = {
  quantities: new Float64Array([2, 1]),
  pricesVnd: new Float64Array([150_000, 80_000]),
};
console.log(sumLineAmounts(columns)); // 380000
```

This is the **Structure of Arrays (SoA)** layout, where elements at the same index across both columns belong to the same line. **Array of Structures (AoS)** is handier for viewing full individual records. To use SoA safely, keep column alignment intact, ensure data is already validated, and decide how projections refresh when commands change quantities.

Contiguous numeric arrays can improve **memory locality** on scan-heavy read paths, suited to **batch processing**. Some engines and platforms can exploit **SIMD** for arithmetic over many numeric elements; merely declaring a `TypedArray` does not guarantee SIMD execution. Converting from AoS to SoA also costs time and memory; measure **total cost of projection building + read frequency + write synchronization**.

In **ECS (Entity–Component–System)** for games or simulations, one system may process commands to update components while another builds read representations for a renderer or dashboard. The shared theme is assigning write ownership, making dependencies explicit, and organizing data by access pattern; do not force an order model into ECS merely because you use CQS.

**Separating commands and queries does not mean separating physical storage.** For small and medium applications, a single database with two cleanly separated API flows already brings value. Clarify contracts first, and add complex infrastructure only when measurements and consistency requirements justify it.

## 12. Verifying by Behavior Rather Than Function Names

An API named `getOrder` is not truly a query if it mutates state inside. Conversely, a command can return `version` or a snapshot for the caller's next step without losing its command nature.

Test matrix:

| Scenario | Behavior to verify |
| --- | --- |
| Call `getOrderDetail(orderV1)` twice | Identical results; `orderV1` unchanged |
| `ChangeLineQuantity` to `4` on v1 | Produces v2, total 680,000 VND; v1 stays 380,000 VND |
| Submit valid v2 order | Produces v3 with `status = submitted` |
| Edit an already submitted order | Rejected; record unchanged |
| Command expects version 1 when source is at version 2 | Rejected, or returns recorded result if duplicate idempotency key |
| `quantity = 0`, negative, decimal, or non-number | Rejected |
| `lineId` absent from order | Rejected; no update produced |
| Client lacks permission to edit order | No update regardless of valid payload |
| Resend exact command after lost network response | Change not applied a second time |
| Two writers race on the same version | At most one write accepted per transaction/concurrency control |
| Read projection lags behind source | API obeys published freshness policy |
| AoS and SoA computed from same snapshot | Yield identical results with aligned columns |

Example testing pure domain logic without a database:

```ts
const before = getOrderSummary(orderV1);
const afterChange = evolveOrder(orderV1, changeCommand);
const after = getOrderSummary(afterChange);

if (before.totalVnd !== 380000) {
  throw new Error("Incorrect initial total");
}
if (after.totalVnd !== 680000 || after.version !== 2) {
  throw new Error("Incorrect post-command values");
}
if (getOrderSummary(orderV1).totalVnd !== 380000) {
  throw new Error("Command mutated its input");
}

try {
  evolveOrder(afterChange, changeCommand); // expectedVersion = 1 is stale
  throw new Error("Should have rejected stale version");
} catch (error) {
  if (!(error instanceof Error) ||
      error.message !== "Order version conflict") {
    throw error;
  }
}
```

These test pure functions; they **do not** replace integration tests for transactions, idempotency, authorization, events, and potentially stale read models. Add tests at the actual boundaries where those guarantees are enforced.

## 13. Practice Exercises

**Exercise 1 – Identifying commands and queries.** Classify `listOrders`, `getOrderTotal`, `setLineQuantity`, `submitOrder`, `createExportJob`, and `markNotificationRead`. For the last two, explain why names that sound like "reading" or "exporting" do not make them queries if they create jobs or mutate state.

**Exercise 2 – Designing a command contract.** Write a `CancelOrder` command with `commandId`, `orderId`, `expectedVersion`, and `reason`. Decide which states may be cancelled and write a state-transition function that does not mutate its input. How should a duplicate cancellation request be handled?

**Exercise 3 – Preventing lost updates.** Two users both read version 5 and submit different commands. Explain why in-memory checks on each server are insufficient, how to use conditional updates/transactions, and what response the losing writer receives.

**Exercise 4 – Designing queries for two screens.** A list screen needs only `id`, `status`, `totalVnd`; a detail screen needs line items too. Define two DTOs and explain why returning all source data to every client is unnecessary.

**Exercise 5 – Read-model consistency.** After submitting an order returns `version = 3`, a cached query still returns `version = 2`. Choose a policy for an order-confirmation page versus a reporting dashboard; propose how to report and track versions.

**Exercise 6 – Memory layout.** Across 100,000 order lines, test AoS and SoA representations to compute totals. Separately measure conversion time, a single scan, and 100 scans; verify identical results and explain the roles of buffer ownership, mutable data, and SIMD.

## Key Takeaways

**A command expresses an intent to change data, while a query expresses a request to read data.** Separating these responsibilities lets APIs clarify who may write, when state transitions are valid, which version is targeted, and what readers observe. Commands can be applied via immutable state-transition functions and persisted with controlled transactions; queries can project the same data into DTOs or separately optimized read models. CQS does not require two databases, event sourcing, or ECS. Start with verifiable contracts, then consider projections, batching, SoA, and SIMD based on access patterns, consistency requirements, and real measurements.
