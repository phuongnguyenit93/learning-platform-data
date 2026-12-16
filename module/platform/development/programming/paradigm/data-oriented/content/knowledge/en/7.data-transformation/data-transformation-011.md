# Separating Pure Transformations from Write Operations

In **Data Oriented Programming (DOP)**, data is represented as clearly structured values, and data operations are described as independent transformations. A vital boundary separates **computing what the next data state should be** from **executing side effects**, such as writing to a database, sending messages, updating files, or calling external services.

A pure transformation accepts explicit inputs and returns explicit outputs. Identical inputs yield identical outputs; the function does not silently read or mutate external state, and does not modify data owned by the caller. Write operations can fail, be retried, run concurrently with other requests, or succeed only partially if not protected by transactions. Separating these two concerns lets us test business rules independently while placing persistence where sufficient context exists to enforce consistency.

This lesson belongs to the **Data Transformation** chapter. We use an inventory reservation example to see how a business decision can be computed up front into a new state and planned events, and then persisted inside a transaction. The same principle applies to updating learning progress, payments, order processing, and batch pipelines.

## 1. Distinguishing Pure Transformations from Write Operations

Two questions must be answered separately:

- **Transformation:** Given the current data and this request, what is the next valid outcome?
- **Write operation:** How do we persist that outcome consistently in the running system?

For example, when reserving 3 units of `BOOK-01`, the transformation computes stock dropping from `10` to `7` and creates a `stock.reserved` event. Actually updating the inventory table and inserting the event into an outbox is the write operation.

| Aspect | Pure Transformation | Write Operation |
|---|---|---|
| Inputs | Explicitly passed values, parameters, and policies | Repositories/transactions, current stored state, auth context, or external systems |
| Outputs | New values, rejection outcomes, or planned events | Storage results, I/O error codes, transaction status |
| Side effects | None | Yes: modifies durable data or external systems |
| Repeatability | Same inputs yield same output | Can cause duplicate writes or conflicts if uncontrolled |
| Testing | Typically needs only sample data and output assertions | Needs tests for transactions, write failures, retries, and concurrency |

A function that reads from a database is not pure either: its output depends on external state and query timing. Therefore, I/O boundaries generally cover reads, writes, system clocks, random numbers, and message dispatch. This lesson focuses on writes, though the same dependency-separation principle applies to reads.

## 2. Inventory Reservation Example

Suppose the system has inventory rows:

```json
[
  { "sku": "BOOK-01", "availableUnits": 10 },
  { "sku": "PEN-02", "availableUnits": 25 }
]
```

A customer sends a reservation request for 3 copies of `BOOK-01` and 2 pens of `PEN-02`. If inputs are valid and stock is sufficient, the desired business outcome is:

```json
{
  "nextStock": [
    { "sku": "BOOK-01", "availableUnits": 7 },
    { "sku": "PEN-02", "availableUnits": 23 }
  ],
  "events": [
    { "eventType": "stock.reserved", "sku": "BOOK-01", "quantity": 3 },
    { "eventType": "stock.reserved", "sku": "PEN-02", "quantity": 2 }
  ]
}
```

This is strictly the **computed decision**. No stock has been deducted in the database and no messages have been sent. Keeping this boundary explicit prevents confusing "computed the desired state" with "successfully persisted that state."

## 3. Writing the Pure Transformation

First, define the data structures and outcomes. The TypeScript example below assumes inputs have already been decoded from external sources; the function still validates core invariants so results remain deterministic when called directly.

```ts
type StockRow = Readonly<{
  sku: string;
  availableUnits: number;
}>;

type ReservationLine = Readonly<{
  sku: string;
  quantity: number;
}>;

type ReserveCommand = Readonly<{
  reservationId: string;
  orderId: string;
  requestedAtIso: string;
  lines: readonly ReservationLine[];
}>;

type StockReservedEvent = Readonly<{
  eventId: string;
  eventType: "stock.reserved";
  reservationId: string;
  orderId: string;
  sku: string;
  quantity: number;
  occurredAtIso: string;
}>;

type ReserveDecision =
  | Readonly<{
      ok: true;
      nextStock: readonly StockRow[];
      events: readonly StockReservedEvent[];
    }>
  | Readonly<{
      ok: false;
      reason:
        | "EMPTY_LINES"
        | "INVALID_COMMAND"
        | "INVALID_STOCK"
        | "DUPLICATE_STOCK_SKU"
        | "UNKNOWN_SKU"
        | "INSUFFICIENT_STOCK";
      sku?: string;
    }>;

function reserveStock(
  stock: readonly StockRow[],
  command: ReserveCommand
): ReserveDecision {
  if (!command.reservationId.trim() || !command.orderId.trim() ||
      !command.requestedAtIso.trim()) {
    return { ok: false, reason: "INVALID_COMMAND" };
  }
  if (command.lines.length === 0) {
    return { ok: false, reason: "EMPTY_LINES" };
  }

  const requested = new Map<string, number>();
  for (const line of command.lines) {
    if (!line.sku.trim() || !Number.isSafeInteger(line.quantity) ||
        line.quantity <= 0) {
      return { ok: false, reason: "INVALID_COMMAND", sku: line.sku };
    }
    const combined = (requested.get(line.sku) ?? 0) + line.quantity;
    if (!Number.isSafeInteger(combined)) {
      return { ok: false, reason: "INVALID_COMMAND", sku: line.sku };
    }
    requested.set(line.sku, combined);
  }

  const availableBySku = new Map<string, number>();
  for (const row of stock) {
    if (!row.sku.trim() || !Number.isSafeInteger(row.availableUnits) ||
        row.availableUnits < 0) {
      return { ok: false, reason: "INVALID_STOCK", sku: row.sku };
    }
    if (availableBySku.has(row.sku)) {
      return { ok: false, reason: "DUPLICATE_STOCK_SKU", sku: row.sku };
    }
    availableBySku.set(row.sku, row.availableUnits);
  }

  for (const [sku, quantity] of requested) {
    const available = availableBySku.get(sku);
    if (available === undefined) {
      return { ok: false, reason: "UNKNOWN_SKU", sku };
    }
    if (available < quantity) {
      return { ok: false, reason: "INSUFFICIENT_STOCK", sku };
    }
  }

  const nextStock = stock.map(row => {
    const quantity = requested.get(row.sku);
    return quantity === undefined
      ? row
      : { ...row, availableUnits: row.availableUnits - quantity };
  });

  const events = [...requested.entries()].map(([sku, quantity]) => ({
    eventId: `${command.reservationId}:${sku}`,
    eventType: "stock.reserved" as const,
    reservationId: command.reservationId,
    orderId: command.orderId,
    sku,
    quantity,
    occurredAtIso: command.requestedAtIso
  }));

  return { ok: true, nextStock, events };
}
```

This function uses only its input values and local structures. It runs no SQL, does not mutate `stock`, never calls `Date.now()`, and generates no random IDs. Event IDs and timestamps derive directly from passed-in values, so identical inputs always yield the exact same decision.

Notable details:

- Reservation lines sharing a SKU have their **quantities summed first**. Otherwise, two lines for the same SKU might each see enough stock individually while their sum exceeds availability.
- The function checks every SKU and stock level **before** building `nextStock`. If any SKU lacks stock, the entire request is rejected with no partial updates.
- `map()` creates a new array; unchanged rows can reuse references since the types are read-only. Updated rows become new objects.
- `requestedAtIso` is passed in to avoid depending on a global clock. Format validation for timestamps belongs in the input-contract validation step.

In production applications, event IDs require a stable uniqueness scheme backed by storage constraints. Concatenating `reservationId:sku` is illustrative only; if identifiers can contain delimiters or one reservation can emit multiple event types per SKU, use an unambiguous encoding/ID rule.

## 4. Testing Results Without a Database

Because `reserveStock()` is pure, we can test decisions with plain sample data:

```ts
const stock: readonly StockRow[] = [
  { sku: "BOOK-01", availableUnits: 10 },
  { sku: "PEN-02", availableUnits: 25 }
];

const command: ReserveCommand = {
  reservationId: "RES-1001",
  orderId: "ORD-2042",
  requestedAtIso: "2026-12-13T02:00:00Z",
  lines: [
    { sku: "BOOK-01", quantity: 3 },
    { sku: "PEN-02", quantity: 2 }
  ]
};

const decision = reserveStock(stock, command);

if (decision.ok) {
  console.log(decision.nextStock);
  // [{ sku: "BOOK-01", availableUnits: 7 },
  //  { sku: "PEN-02", availableUnits: 23 }]
  console.log(decision.events.length); // 2
}

console.log(stock[0].availableUnits); // 10: input unchanged
```

Cases to test include:

| Scenario | Expected Result |
|---|---|
| Sufficient stock | Returns updated stock state and planned events. |
| Unknown SKU | Rejects with `UNKNOWN_SKU`; no partial updates returned. |
| Stock lower than requested quantity | Rejects with `INSUFFICIENT_STOCK`. |
| Quantity 0, negative, or non-safe-integer | Rejects input. |
| Two lines with the same SKU | Sums quantities and checks total before deducting. |
| Empty line list | Rejects with `EMPTY_LINES`. |
| Input stock has duplicate SKU | Rejects due to ambiguous source state. |
| Called twice with identical inputs | Identical decision and output data; no duplicate writes since function performs no writes. |

Returning identical results on two calls **does not prove external write operations are idempotent**. It only shows computation is deterministic. If both calls reach a write repository, external storage can still create duplicate records without anti-duplication constraints.

## 5. Placing Write Operations in the Orchestration Layer

Once a pure decision is computed, an orchestration layer loads current data, calls the transformation function, and requests persistence. We can sketch the flow in TypeScript pseudocode:

```ts
interface ReservationTransaction {
  findReservation(reservationId: string): Promise<unknown | null>;
  loadStockForUpdate(skus: readonly string[]): Promise<readonly StockRow[]>;
  updateStock(rows: readonly StockRow[]): Promise<void>;
  insertReservation(command: ReserveCommand): Promise<void>;
  insertOutbox(events: readonly StockReservedEvent[]): Promise<void>;
}

interface ReservationStore {
  transaction<T>(
    work: (tx: ReservationTransaction) => Promise<T>
  ): Promise<T>;
}

async function handleReservation(
  command: ReserveCommand,
  store: ReservationStore
): Promise<ReserveDecision | { ok: true; replayed: true }> {
  return store.transaction(async tx => {
    const existing = await tx.findReservation(command.reservationId);
    if (existing !== null) {
      return { ok: true, replayed: true };
    }

    const requestedSkus = [...new Set(command.lines.map(line => line.sku))];
    const currentStock = await tx.loadStockForUpdate(requestedSkus);
    const decision = reserveStock(currentStock, command);

    if (!decision.ok) {
      return decision;
    }

    await tx.updateStock(decision.nextStock);
    await tx.insertReservation(command);
    await tx.insertOutbox(decision.events);
    return decision;
  });
}
```

This is a **boundary sketch**, not a complete adapter for a specific DBMS. `loadStockForUpdate()` represents reading inventory rows with appropriate locking or concurrency control; `transaction()` must ensure writes either all succeed together or roll back together.

Role of each step:

1. **Read current state:** repository data is a snapshot as of query time. The pure function cannot know whether that snapshot remains current at write time.
2. **Compute decision:** `reserveStock()` returns success or a rejection reason without writing anything.
3. **Persist new state:** update stock and insert the reservation record in the same transaction to prevent half-written state.
4. **Write outbox:** store planned events in the same transaction as business changes. A separate process reads the outbox and dispatches events after commit.

This separation enables testing stock-deduction rules without spinning up a database, while keeping transactional guarantees where they can actually be enforced.

## 6. Why Not Write Directly Inside the Transformation Function?

Imagine a function that both computes new quantities and directly calls `repository.updateStock()`:

```ts
// Design example that is hard to test and has hidden dependencies:
async function reserveStockAndSave(command: ReserveCommand) {
  const stock = await database.loadStock();
  // compute, mutate state...
  await database.updateStock(stock);
  await messageBus.publish({ type: "stock.reserved" });
}
```

This function depends on global `database` and `messageBus`, so outcomes are not determined solely by parameters. If the SQL write succeeds while message publishing fails, the system ends up half-complete. On retry, it can deduct inventory a second time. To test the calculation, tests must mock multiple services and simulate I/O failures.

Separating pure functions from write operations brings concrete benefits:

- **Independent rule testing:** pass sample data into the function and inspect the new state.
- **Reusable calculation:** APIs, background jobs, and simulators can share the exact same business rule.
- **Explicit side effects:** the orchestration layer's signature reveals its repository and transaction dependencies.
- **Layered error handling:** insufficient stock is a business outcome; dropped connections are I/O errors. The two should not be conflated into one generic error.
- **Controlled retries:** idempotency keys, transactions, and outboxes can be designed without coupling pure transformations to infrastructure details.

Not every piece of logic has to be a pure function. A layer may coordinate state or protect an aggregate's invariants; what matters is knowing clearly which operations compute state changes and where those changes are persisted durably.

## 7. Transactions, Concurrency, and Stale Data

A pure decision is accurate **only for the input data it received**. For example, when read, `BOOK-01` has 5 copies; two concurrent requests each want 4 copies. Both pure calculations against the 5-copy snapshot succeed. If both write `availableUnits = 1` without locking or version checks, one stock deduction is lost.

This is a **concurrent update race (race condition / lost update)**. Pure functions cannot solve it because they do not own shared persistent state. The storage layer must enforce an appropriate mechanism, such as:

- Row locking inside a transaction (e.g., `SELECT ... FOR UPDATE` where supported).
- Conditional updates: `UPDATE stock SET available = available - :q WHERE sku = :sku AND available >= :q`, then checking affected row count.
- Optimistic version control (`version`): write only if the read version is still current; on conflict, re-read and recompute.
- Database constraints guaranteeing stock cannot go negative, complementing application logic.

Illustrative SQL conditional update:

```sql
UPDATE stock
SET available_units = available_units - :quantity
WHERE sku = :sku
  AND available_units >= :quantity;
```

The application must inspect the updated row count. If `0`, either the SKU does not exist or stock changed/is insufficient; distinguish causes by re-reading within the transaction or returning an appropriate error. Conditional updates must be combined with inserting the reservation and related rows inside the same transaction.

When a transaction fails due to conflict, re-read state and **recompute** with the pure function. Never take `nextStock` computed from a stale snapshot and blindly retry writing it in a loop.

## 8. Idempotency and Publishing Events After Persistence

A write operation may be invoked multiple times due to timeouts, lost responses, or queue retries. A client unsure whether a transaction committed may resend the exact same request. Without duplicate protection, one reservation request could be executed twice.

An **idempotency key** is a stable identifier for a logical request, such as `reservationId`. A robust design typically needs:

1. A uniqueness constraint where reservation records or processing keys are stored.
2. When the same key arrives with the same payload, return the previously saved result instead of re-executing business logic.
3. When the same key arrives with a different payload, reject as a conflict; never reuse a key for a new request.
4. Specify whether saved outcomes cover both accepted and rejected responses, per API contract.

In the pseudocode above, `findReservation()` only illustrates intent. Under concurrency, **checking before writing is not enough**: two processes can both observe no existing record. You need a database uniqueness constraint / idempotency lock and conflict handling that reads the already-created outcome. Exact mechanics depend on the DBMS and result storage design.

### Why Is an Outbox Needed?

Suppose stock updates and the database commit succeed, but publishing `stock.reserved` fails due to a network drop. If the event lived only in memory, inventory deducted stock while shipping never learned about the reservation.

The **transactional outbox** pattern avoids this dual-write gap by persisting business updates and outbox records in the **exact same database transaction**. After commit, a separate worker reads the outbox, publishes messages, and marks them sent. The dispatcher can still send duplicates if it crashes after publishing but before marking sent; therefore downstream consumers generally need idempotent handling by `eventId`. An outbox provides at-least-once delivery under proper design—it does not by itself turn the whole system into "exactly once."

```mermaid
flowchart TD
    C[Reserve command] --> O[Orchestration / transaction]
    O --> R[Read stock with appropriate lock]
    R --> F[Pure fn computes nextStock + events]
    F -->|Reject| X[Rollback / return reason]
    F -->|Accept| U[Update stock]
    U --> B[Save reservation + outbox]
    B --> K[Commit transaction]
    K --> P[Outbox dispatcher]
    P --> M[Message broker]
    M --> S[Idempotent consumer service]
```

## 9. Batch Processing and Bulk Updates

For large batches, the exact same separation applies. A pure step takes a batch of records and returns transformed results; orchestration controls chunking, transaction boundaries, and bulk writes.

```ts
type ProgressRow = Readonly<{
  learnerId: string;
  lessonId: string;
  secondsSpent: number;
}>;

type ProgressSummary = Readonly<{
  learnerId: string;
  totalSeconds: number;
}>;

function summarizeProgress(
  rows: readonly ProgressRow[]
): readonly ProgressSummary[] {
  const totals = new Map<string, number>();
  for (const row of rows) {
    totals.set(
      row.learnerId,
      (totals.get(row.learnerId) ?? 0) + row.secondsSpent
    );
  }
  return [...totals.entries()].map(([learnerId, totalSeconds]) => ({
    learnerId,
    totalSeconds
  }));
}
```

`summarizeProgress` reads no files and updates no tables; it only produces summary results. A background worker can execute:

```text
1. Read a batch of data (e.g. by key range or time window).
2. Validate/normalize source data.
3. Call summarizeProgress(batch).
4. Persist results via upsert or batch transaction.
5. Save checkpoint after commit so recovery can resume on failure.
```

If writing fails, the batch can retry based on keys and checkpoints. Ensure aggregation semantics are well-defined if a record spans batches or a batch re-runs. Keyed `upsert` and transactional checkpoints prevent double-counting results; exact details depend on the data model.

At very large scale, arrays can be organized column-wise (SoA), scanned sequentially for memory locality, or vectorized with SIMD for suitable arithmetic. Those optimizations belong in the **transformation or data representation** layer. Commits, locks, retries, and checkpoints stay in the orchestration/storage layer. Keeping the boundary clean lets you swap memory layouts without altering write consistency policies.

## 10. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| A pure function is simply one without `async`. | An `async` function can still be deterministic and side-effect-free, whereas purity depends on state access and mutation, not syntax. A synchronous function touching globals and mutating arguments is impure. |
| Returning `nextStock` means stock was updated. | It is only a planned value. Persistence is confirmed only after the transaction commits. |
| Using `Readonly` guarantees absolute immutability. | TypeScript `Readonly` is a compile-time check; it does not freeze objects at runtime or block other mutable aliases. |
| Calling a pure function twice makes writes idempotent. | Repeated computation causes no side effects; the write adapter still needs deduplication keys and uniqueness constraints. |
| Writing to DB then publishing a message immediately is enough. | Messages can be lost between commit and publish; transactional outbox records event intent inside the same transaction. |
| Transactions automatically guarantee everything runs once. | Database transactions do not span message brokers or external APIs by default; use outboxes and idempotent consumers. |
| Pure functions eliminate error handling. | Transformations still return typed rejection results; write layers still handle timeouts, deadlocks, conflicts, and network failures. |

## 11. Workflow for Applying This in a Feature

When implementing a state-changing operation, follow this sequence:

1. **Describe the input contract:** IDs, types, units, required fields, and constraints. Validate untrusted inputs at the ingestion boundary.
2. **Identify required current state:** load state via repository; specify how to protect data from concurrent writes.
3. **Write the pure transformation:** accept current state and command, return decision, new state, or rejection reason. Pass timestamps, IDs, and policies as parameters when they affect outputs.
4. **Test the transformation:** happy paths, invalid data, boundary quantities, duplicate-key lines, empty inputs, and input immutability.
5. **Write the orchestration layer:** wire the pure function inside the read/compute/write flow; never report success before commit.
6. **Protect writes:** use transactions, unique constraints, conditional updates, or optimistic versioning as needed.
7. **Handle retries and events:** add idempotency keys, outboxes, and idempotent consumers for async communication.
8. **Measure performance:** for batch workloads, optimize transformations and memory layout after measuring; preserve contracts and write consistency.

### Self-Check Exercise

A grading system needs to finalize a student's course grade and emit a `grade.finalized` event to the certificate service. Answer:

1. Which inputs should the pure function receive to compute the final grade and check pass criteria?
2. Why do calling `Date.now()` and querying repositories inside the grading function reduce determinism? How should timestamps and policy data be supplied?
3. If persisting the grade succeeds but sending the event fails, how does a transactional outbox help?
4. If the client resends the same request after a timeout, what idempotency key and constraints prevent duplicate records or events?
5. If two concurrent processes update the same student, what transaction or version-control mechanism is needed?

**Key Takeaway:** Pure transformations decide **what the next data should be**; write operations handle **how to persist that decision consistently**. Separating the two responsibilities keeps business rules easy to test and reuse, while transactions, idempotency, retries, and outboxes live at boundaries equipped to protect shared state.
