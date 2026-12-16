# Data Ownership and Where Update Responsibility Lives

In **Data-Oriented Programming (DOP)**, data is represented with clear structures, while processing operations are organized into steps with concrete inputs, outputs, and contracts. When multiple parts of a system read the same data, the key question is not just "where is the data placed?", but also **"who has the authority to decide a change is valid and where is that change executed?"**.

This lesson belongs to the **Separating Data and Processing** topic. We will distinguish read access, update-proposal rights, and authoritative write rights; design a single place responsible for updating data; and examine how to apply this principle in business applications, concurrency, and performance-focused systems such as ECS and batch processing.

## 1. Learning Objectives

After this lesson, you will be able to:

- Identify the **source of truth** and **write owner** for a dataset.
- Distinguish write ownership from data reference rights, memory ownership, and physical storage location.
- Design a **change request → invariant check → update → publish result** flow where business logic can be tested independently.
- Explain why designating a single writer is insufficient without atomic transactions, version checks, or concurrency coordination.
- Apply the same mindset to immutable data at the business level and buffers updated in place in high-performance processing.

## 2. What Does "Owning Data" Actually Mean?

Suppose the cart, warehouse, and shipping systems all need to know remaining stock. All three may **read** the quantity, yet not all three should **write** directly to that quantity.

In this lesson, the **write owner** is the component responsible for the rules deciding whether data may change, how it changes, and when a change becomes official. The owner can be a module, a service, a system in a game, or a stage in a pipeline; it does not have to be an object with methods that mutate itself.

| Concept | Question to answer | Example |
| --- | --- | --- |
| **Source of truth** | When two copies differ, which one is authoritative? | Inventory record managed by the Inventory service. |
| **Write owner** | Who checks invariants and approves changes? | Inventory's command-processing flow. |
| **Readers** | Who may view snapshots or projections? | Product page, reports, shopping cart. |
| **Change requesters** | Who sends change intents without writing directly? | Order requesting stock reservation for a purchase. |
| **Storage location** | Where is data physically stored? | SQL table, file, memory, ECS buffer. |

Avoid conflating different meanings of *ownership*:

- In application design, **write ownership** refers to authority over enforcing update rules.
- In languages like Rust, **memory ownership/borrowing** describes value lifetimes, references, and memory access permissions; that mechanism can help, yet does not by itself choose the right business owner.
- In distributed systems, "a single owner" means **one authoritative write-decision path** at a time or per data partition, not necessarily only one running process.

**Practical principle:** Many places may read and submit proposals; every critical invariant needs one boundary responsible for deciding writes.

## 3. Why Updating from Multiple Places Causes Bugs

Consider an item with 10 physical units on hand and 4 units reserved for unshipped orders. The quantity available to sell is:

~~~text
available = onHand - reserved = 10 - 4 = 6
~~~

Suppose Order increments **reserved** directly, Warehouse decrements **onHand** directly, and an admin page edits both fields. Each snippet might look sensible in isolation, yet there is no shared place enforcing the invariants:

~~~text
onHand >= 0
reserved >= 0
reserved <= onHand
an order may only reserve or release its own recorded quantity
~~~

Two concurrent requests both read **available = 6** and both reserve 4 units. If checks only happen before writing, both could be approved, leaving total reserved at 12 out of 10 units. Another bug is processing an order cancellation twice, subtracting the reserved quantity repeatedly.

These bugs stem from distinct root causes that should be separated:

1. **Unclear authority:** components apply inconsistent rules on their own.
2. **Unclear data boundaries:** modifying one field while missing related fields.
3. **Unclear ordering or atomicity:** operations individually valid on a stale snapshot become invalid together.
4. **Unclear request identity:** retries or duplicate deliveries execute the same action multiple times.

Merely switching to immutable data structures does not solve all four issues. Immutability prevents accidental mutation of shared values, whereas **write ownership and atomic write mechanisms** determine whether the system maintains correctness.

## 4. Designing the Update Boundary

In the inventory example, we designate one **Inventory owner** responsible for on-hand stock, per-order reservations, and stock transitions. Other components send **commands**, such as Reserve, Release, Receive, or Ship.

~~~mermaid
flowchart LR
    O[Order: request stock reservation] -->|Reserve| I[Inventory owner]
    W[Warehouse: receive and ship stock] -->|Receive / Ship| I
    I -->|Read, validate, atomic write| S[(Source of truth)]
    I -->|Events after successful write| P[Read model / Reports]
    P -->|Display data| U[UI]
~~~

A change goes through these steps:

1. **Input:** the caller sends an intent with relevant identifiers, e.g., "reserve 4 units of SKU-A for order ORD-9."
2. **Read authoritative state:** load current stock and active reservations.
3. **Decision:** a processing function verifies valid quantities, checks against duplicate reservations for the order, and confirms sufficient stock.
4. **Conditional write:** persist all related state under an appropriate atomic boundary; reject if data changed mid-processing.
5. **Publish:** after the write succeeds, reading components can update their copies or derived data.

The key point is **separating decisions from side effects**: one function takes state and a command and returns a new result or error; an orchestration layer reads, writes, handles conflicts, and emits events.

### Who Owns Each Kind of Data?

| Data | Write owner | What can other places do? |
| --- | --- | --- |
| Physical on-hand stock, per-order reserved stock | Inventory | Send reserve, release, receive, or ship commands; read projections. |
| Payment status | Payment | Receive payment requests; emit outcomes. Inventory does not mutate payment directly. |
| Order status | Order | Listen to outcomes from Payment and Inventory and transition order state by Order's rules. |
| Displayed "available to sell" count | Projection / derived query | Computed from approved data; does not authorize reservations. |

**Source of truth** does not mean "every system has only one database." Each domain can own its data and invariants. When a workflow spans multiple domains, coordinate via command outcomes, events, or compensating flows instead of letting one service directly edit another service's tables.

## 5. TypeScript Example: Explicit Data, Pure Decisions

For easy verification, each Inventory state below represents **one SKU**. Reserved quantities are stored by **order ID**, making it clear which reservation gets released or shipped.

Data contract:

~~~typescript
type Inventory = Readonly<{
  sku: string;
  onHand: number;
  reservations: Readonly<Record<string, number>>; // orderId -> reserved qty
  version: number;
}>;

type Command =
  | { type: "Receive"; qty: number }
  | { type: "Reserve"; orderId: string; qty: number }
  | { type: "Release"; orderId: string }
  | { type: "Ship"; orderId: string };

type Result =
  | { ok: true; next: Inventory }
  | { ok: false; reason: string };

function applyInventoryCommand(
  current: Inventory,
  command: Command
): Result {
  const reserved = Object.values(current.reservations)
    .reduce((sum, qty) => sum + qty, 0);

  if (command.type === "Receive") {
    if (!Number.isSafeInteger(command.qty) || command.qty <= 0) {
      return { ok: false, reason: "Receive quantity must be a positive integer" };
    }
    const onHand = current.onHand + command.qty;
    if (!Number.isSafeInteger(onHand)) {
      return { ok: false, reason: "Quantity exceeds safe integer range" };
    }
    return {
      ok: true,
      next: { ...current, onHand, version: current.version + 1 }
    };
  }

  if (command.orderId.trim() === "") {
    return { ok: false, reason: "Missing order ID" };
  }

  if (command.type === "Reserve") {
    if (!Number.isSafeInteger(command.qty) || command.qty <= 0) {
      return { ok: false, reason: "Reserve quantity must be a positive integer" };
    }
    if (Object.prototype.hasOwnProperty.call(
      current.reservations, command.orderId
    )) {
      return { ok: false, reason: "Order already has a reservation" };
    }
    if (current.onHand - reserved < command.qty) {
      return { ok: false, reason: "Insufficient stock to reserve" };
    }
    return {
      ok: true,
      next: {
        ...current,
        reservations: {
          ...current.reservations,
          [command.orderId]: command.qty
        },
        version: current.version + 1
      }
    };
  }

  if (!Object.prototype.hasOwnProperty.call(
    current.reservations, command.orderId
  )) {
    return { ok: false, reason: "Reservation not found for order" };
  }

  const held = current.reservations[command.orderId];
  const reservations = { ...current.reservations };
  delete reservations[command.orderId];

  if (command.type === "Release") {
    return {
      ok: true,
      next: { ...current, reservations, version: current.version + 1 }
    };
  }

  // Ship: only deduct the quantity reserved for this specific order.
  return {
    ok: true,
    next: {
      ...current,
      onHand: current.onHand - held,
      reservations,
      version: current.version + 1
    }
  };
}
~~~

Given valid input state, the function preserves the invariants: on-hand stock is non-negative, total reserved never exceeds on-hand stock, and an order cannot hold two reservations for the same SKU. The old state is not mutated; a new state is produced only when the command is valid. Here **Readonly** expresses the contract and enables TypeScript static checks, yet does not freeze data at runtime; callers must still avoid sharing references with mutating code and must validate data read from external sources.

Usage example:

~~~typescript
const before: Inventory = {
  sku: "SKU-A",
  onHand: 10,
  reservations: { "ORD-1": 4 },
  version: 7
};

const result = applyInventoryCommand(before, {
  type: "Reserve",
  orderId: "ORD-9",
  qty: 5
});

if (result.ok) {
  // New record: onHand = 10, total reserved = 9, available = 1.
  console.log(result.next.version); // 8
}
console.log(before.version); // Still 7
~~~

If ORD-9 requests reserving 7 instead of 5, the function returns an error because only 6 unreserved units remain. If ORD-1 sends Release twice, the first removes the reservation accurately and the second is rejected instead of silently subtracting twice. Depending on the API contract, a real system might treat a duplicate Release as an **idempotent** success; what matters is defining it consistently and never corrupting data.

**Deliberate limitations of the example:** the function assumes the input record is already validated, version numbers stay within supported bounds, and it handles one SKU at a time. Production apps must validate stored state, handle reservation quantity adjustments/cancellations, multi-SKU orders, and reservation expiration rules. Do not treat this snippet as a complete inventory service.

## 6. Pure Functions Do Not Guarantee Concurrency Safety

Suppose two requests simultaneously read version 7 and both produce their own valid next state. If the two results overwrite each other, one update can be lost (*lost update*). Logical ownership must therefore be paired with an **atomic storage boundary**.

A common approach is version-conditioned writes (*optimistic concurrency control*):

~~~typescript
interface InventoryStore {
  load(sku: string): Promise<Inventory>;
  compareAndSet(
    sku: string,
    expectedVersion: number,
    next: Inventory
  ): Promise<boolean>;
}

async function handleCommand(
  store: InventoryStore,
  sku: string,
  command: Command
): Promise<Result> {
  const before = await store.load(sku);
  const decision = applyInventoryCommand(before, command);
  if (!decision.ok) return decision;

  // compareAndSet must be a conditional, atomic operation in storage.
  const saved = await store.compareAndSet(
    sku, before.version, decision.next
  );
  if (!saved) {
    return { ok: false, reason: "VERSION_CONFLICT" };
  }
  return decision;
}
~~~

Example: request A saves first from version 7 to 8; request B attempts to save conditioned on version still being 7 and is rejected. B must reload the new state, re-run the decision against fresh data, and may receive "insufficient stock." **You cannot simply replay the write from the stale state.**

In production environments, also pay attention to:

- **Transactions and invariant units:** if an invariant spans multiple records, the atomic operation must cover all involved records or the workflow must be redesigned. For multi-SKU orders, writing each SKU independently does not guarantee reserving the whole order or nothing.
- **Duplicate requests:** use command IDs/idempotency keys and record processed outcomes to avoid executing Receive, Ship, or payments twice when clients retry after disconnects.
- **Events after writes:** emit events only for committed updates. When needing guaranteed co-persistence of data and events, consider the *transactional outbox* pattern.
- **Stale reads:** a projection or cache may lag behind the source of truth. Never rely on displayed numbers there to approve a reservation command.
- **Partitioning:** multiple workers can process independent SKUs, yet commands affecting the same SKU must still coordinate through the same consistency mechanism.

Hence, "a single place responsible for updates" is a rule about **decision authority**. Locks, transactions, versions, queues, or schedules are the mechanisms enforcing that rule in each environment.

## 7. Ownership in High-Performance Data Processing

DOP also cares about **memory layout**, **access locality**, **batch processing**, and **SIMD** potential. Here, making immutable copies of millions of elements every frame can be expensive. Write ownership remains useful, though the boundary can be a **processing phase** or an **ECS system** rather than a business service.

For example, a game has arrays of entity positions and velocities:

~~~typescript
function integratePosition(
  posX: Float32Array,
  posY: Float32Array,
  velX: Float32Array,
  velY: Float32Array,
  dt: number
): void {
  const size = posX.length;
  if (!Number.isFinite(dt) ||
      posY.length !== size ||
      velX.length !== size ||
      velY.length !== size) {
    throw new Error("Invalid buffers or time step");
  }

  // In this phase, MovementSystem holds exclusive write rights to posX/posY.
  for (let i = 0; i < size; i++) {
    posX[i] += velX[i] * dt;
    posY[i] += velY[i] * dt;
  }
}
~~~

The example uses a **Structure of Arrays (SoA)** layout: values of the same attribute reside in contiguous arrays. When iterating over many entities to update positions, this layout *can* benefit memory locality, vectorization, or batching compared to touching scattered objects. Actual gains depend on the workload, data size, platform, and compiler/JIT; **you cannot assume using Float32Array automatically enables SIMD or is always faster**.

Within an update phase:

- **MovementSystem** is the authoritative writer to position buffers; other systems only read or submit change requests.
- **PhysicsSystem** may write positions in a different phase if the schedule explicitly specifies ordering and dependencies; no two systems write concurrently without synchronization.
- **RenderSystem** reads positions after the update phase completes, or reads a separate snapshot buffer (*double buffering*) when running concurrently.

If two systems must modify the same data column, specify ordering, partition non-overlapping write ranges, or batch change commands into a single processing step. Assigning write rights **by data field, partition, and phase** protects correctness while retaining the benefits of in-place updates.

| Context | Reasonable ownership boundary | Common update strategy |
| --- | --- | --- |
| Business application | Module/service protecting invariants | Pure decision function + transactional write. |
| Data pipeline | Transformation step owns its own outputs | Read-only inputs; create new outputs or transfer buffer ownership. |
| ECS/game loop | Systems and phases own specific writable columns | In-place batch updates; scheduler prevents conflicting access. |
| Parallel processing | Worker owns an independent partition | Write to private partitions then merge by rules. |

**Separating data and processing does not mean all data is always immutable.** What must be preserved is **clearly scoped mutation rights**, deterministic processing order, and testable data contracts.

## 8. Identifying the Right Owner During Design

A practical approach is to start from **invariants** rather than class names or database table locations:

1. **List data and invariants.** For example: reserved quantity never exceeds on-hand stock; an order cannot ship before payment.
2. **Find where sufficient information exists to decide.** Which place can check the invariant without relying on laggy copies?
3. **Scope the atomic update unit.** Which fields must change together? Can it be partitioned by SKU, account, or entity?
4. **Design intent-based APIs.** Prefer Reserve(orderId, qty) over setReserved(value), because commands express what needs doing and let the owner enforce rules.
5. **Define read contracts.** Which copy is authoritative, which is display-only, and what staleness is acceptable?
6. **Choose concurrency mechanisms from reality.** Transactions/compare-and-set for persistent storage; schedulers/locks/partitioning for shared buffers.
7. **Measure before optimizing.** If copying or scattered access causes bottlenecks, consider batching, SoA, or in-place writes within safe boundaries.

### Design Smells Worth Reviewing

| Smell | Potential consequence | How to adjust |
| --- | --- | --- |
| Two modules both update the same business field | Scattered rules, hard-to-catch bugs | Route via commands to one authoritative owner. |
| A "read" function returns nested mutable objects | Silent mutations, hard to trace origin | Return snapshots, read-only data, or safe copies. |
| Owner is just a class exposing value setters | Still allows invalid states | Enforce invariant checks inside business-meaningful operations. |
| Owner becomes a "mega-module" handling everything | High coupling, resource contention | Split by invariants, domains, partitions, or phases. |
| UI/cache decides whether resources suffice for a write | Approvals based on stale data | Re-check at the source of truth on commit. |
| Queue has one consumer but non-atomic operations | Lost updates on crash/retry/leader failover | Add transactions, idempotency, and recovery mechanisms. |
| Multiple ECS systems write the same buffer without clear scheduling | Data races or order-dependent results | Declare read/write permissions, order phases, or partition ranges. |

## 9. Self-Check Scenarios

**Scenario A — account credit limit.** The UI shows a user has 500 remaining credit. Two spend requests of 400 arrive almost simultaneously. Who has authority to approve? **Hint:** the UI only displays; the component owning balance/limit must validate and update inside an atomic boundary. Two requests reading the same stale snapshot must not both pass the check and write.

**Scenario B — leaderboard.** The Game service records match outcomes, and the leaderboard builds from result events. If the leaderboard lags by 2 seconds, should it modify match outcomes to match displayed scores? **No.** The leaderboard is derived data and must resync from the authoritative result source; authority to modify match outcomes belongs to the owner of match-recording rules.

**Scenario C — ECS.** Both MovementSystem and CollisionSystem modify the same entity's position. Must one of them be forbidden? **No.** MovementSystem can integrate position first, followed by CollisionSystem adjusting position afterward, under an explicit execution schedule. What must be avoided is uncoordinated overlapping writes to the same data region in the same phase.

## 10. Key Takeaways

- **Write ownership is the responsibility for protecting invariants**, not merely where data sits or who holds a memory reference.
- **Reads can be shared widely; writes need a clear decision path.** Other components send commands or events; the owner validates and approves.
- **Pure processing functions express rules**, while transactions, versioning, and idempotency enforce those rules safely under concurrency and retries.
- **DOP allows multiple update strategies:** immutable state in business logic or batched in-place updates in ECS, provided write permissions, inputs/outputs, and execution order are explicit.

**Closing question:** For every mutable data field, can you point out *the source of truth, who holds decision authority, which invariants must be protected, and how writes are made atomic*? If not, your system's data ownership boundaries are still blurry.
