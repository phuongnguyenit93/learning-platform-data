# Intentional Denormalization and the Cost of Syncing Duplicated Data

## Goal and Context

In the **Data Relationships** chapter of **Data Oriented Programming**, the key question is not merely "should data be split across multiple tables or not," but **where each piece of information lives, where the authoritative value resides, and which read paths each copy serves**.

**Normalization** generally represents each business fact in its proper place, minimizing fields that must be updated simultaneously. **Denormalization** intentionally stores extra data that could be recomputed or fetched elsewhere to serve specific queries, latency targets, availability needs, or access patterns. It can be the right choice, provided the cost of synchronizing duplicated data is treated as a first-class part of the design.

Lesson objectives:

1. Distinguish **authoritative source data**, **read-serving copies**, **derived values**, and **historical events with independent meaning**.
2. Identify when duplicating data helps and when it increases divergence risk.
3. Design denormalized read models via transformation functions with explicit inputs/outputs that do not mutate source data.
4. Evaluate synchronization strategies: same-transaction updates, compute-on-read, cache invalidation, and asynchronous event updates.
5. Define contracts for **freshness**, **versioning**, **ownership**, and detecting stale derived data.
6. Relate logical denormalization to AoS/SoA, memory locality, ECS, batch processing, and SIMD without conflating the concepts.

> **Example scope:** we sum the value of orders with `status = "paid"` using an illustrative rule. Amounts are stored in Vietnamese Dong, excluding taxes, shipping, refunds, revenue recognition timing, and accounting rules. This is a technical metric for the lesson, not an official revenue formula.

## 1. Duplicated Data Can Carry Different Meanings

Never conclude two fields are "duplicate data" merely because their names or values happen to match at one moment.

Suppose product `P-01` currently has a list price of `170000` VND, while a paid order from last month stores `unitPriceVnd = 150000`. The two values **have different meanings**:

- **Current list price** is a property of the product catalog and can change.
- **Committed price at order placement** is a historical fact of the order line and must be preserved under the document contract.

Never drop the committed price from orders and recompute reports using current catalog prices. Recording the price at transaction time is a **necessary business snapshot**, not merely a redundant copy for speeding up queries.

Conversely, if an order only holds `customerId` while a list screen stores `customerDisplayName` to avoid looking up the customer name on every read, the customer name in the list is a **derived copy**. If the customer changes their name, that copy can become stale.

| Data | Meaning | Authoritative Source | Must Sync When Source Changes? |
| --- | --- | --- | --- |
| `Customer.displayName` | Current display name | Customer profile | Yes, for places showing the **current name** |
| `Order.customerId` | Order's customer reference | Order | Does not change merely because customer renames |
| `OrderCard.customerName` | Current name copied for display | Derived from `Customer.displayName` | Yes, per the read model's freshness policy |
| `OrderLine.unitPriceVnd` | Price committed for the order line | Order line | Does not change when catalog price changes |
| `OrderCard.totalVnd` | Order total computed from lines | Derived from `Order.lines` | Yes, if order lines are validly edited |
| `CustomerPaidSummary.paidTotalVnd` | Sum of `paid` orders for a customer | Derived from order collection | Yes, when related orders/payments change |

These two categories typically require different handling:

- **Point-in-time independent facts:** stored to preserve historical meaning even if a similarly named field exists elsewhere.
- **Copies or computed results:** regenerable from source; require refresh strategies, version checks, and sync failure handling.

## 2. Starting from a Source Representation with Clear Relationships

The source design can separate customer info from orders. Orders hold `customerId` to express the relationship; multiple orders can belong to one customer.

```text
Customer C-01: name "An"
    │
    ├──── Order O-101 (paid): 2 × 150.000 + 1 × 80.000
    │
    └──── Order O-103 (paid): 1 × 200.000

Customer C-02: name "Binh"
    │
    └──── Order O-102 (pending): 1 × 100.000
```

A TypeScript representation:

```ts
type Customer = Readonly<{
  id: string;
  displayName: string;
}>;

type OrderStatus = "pending" | "paid" | "cancelled";

type OrderLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;

type Order = Readonly<{
  id: string;
  customerId: string;
  status: OrderStatus;
  lines: readonly OrderLine[];
}>;

type SourceSnapshot = Readonly<{
  revision: number;
  customers: ReadonlyMap<string, Customer>;
  orders: readonly Order[];
}>;

const sourceV1: SourceSnapshot = {
  revision: 1,
  customers: new Map([
    ["C-01", { id: "C-01", displayName: "An" }],
    ["C-02", { id: "C-02", displayName: "Binh" }],
  ]),
  orders: [
    {
      id: "O-101", customerId: "C-01", status: "paid",
      lines: [
        { sku: "P-01", quantity: 2, unitPriceVnd: 150_000 },
        { sku: "P-02", quantity: 1, unitPriceVnd: 80_000 },
      ],
    },
    {
      id: "O-102", customerId: "C-02", status: "pending",
      lines: [
        { sku: "P-03", quantity: 1, unitPriceVnd: 100_000 },
      ],
    },
    {
      id: "O-103", customerId: "C-01", status: "paid",
      lines: [
        { sku: "P-04", quantity: 1, unitPriceVnd: 200_000 },
      ],
    },
  ],
};
```

In this example, `SourceSnapshot` represents **a consistently readable data version**. `revision` is a global version counter incremented whenever a business change is accepted. This is a convention of the example, not something TypeScript automatically provides or enforces.

A real system must check on ingestion:

- `customerId` in every order must reference an existing customer, or have a specific policy for deactivated customers.
- Customer and order `id`s are non-empty; order IDs are unique within the dataset.
- `quantity` is a positive safe integer; `unitPriceVnd` is a non-negative safe integer.
- Products and sums must also stay within `Number.isSafeInteger`.
- Readers must not directly mutate shared objects and `Map` instances.

`ReadonlyMap`, `readonly`, and `Readonly<T>` express intent at the TypeScript type level; they **do not** lock objects or memory at runtime. If a mutable alias remains writable, the "snapshot" can be mutated. Control ownership or make defensive copies across untrusted boundaries.

## 3. Creating Denormalized Read Models from Source Data

An order list page typically needs the order ID, customer name, status, and total amount. Fetching each customer and scanning every line on every page load can hit multiple sources or repeat calculations.

We can construct a **read model** `OrderCard` containing pre-joined and pre-computed fields:

```ts
type OrderCard = Readonly<{
  orderId: string;
  customerId: string;
  customerName: string;
  status: OrderStatus;
  totalVnd: number;
  sourceRevision: number;
}>;

function orderTotalVnd(order: Order): number {
  let total = 0;
  for (const line of order.lines) {
    if (!Number.isSafeInteger(line.quantity) || line.quantity <= 0 ||
        !Number.isSafeInteger(line.unitPriceVnd) || line.unitPriceVnd < 0) {
      throw new Error("Invalid order line");
    }

    const value = line.quantity * line.unitPriceVnd;
    if (!Number.isSafeInteger(value)) {
      throw new Error("Line value exceeds safe integer");
    }
    total += value;
    if (!Number.isSafeInteger(total)) {
      throw new Error("Order total exceeds safe integer");
    }
  }
  return total;
}

function buildOrderCards(snapshot: SourceSnapshot): readonly OrderCard[] {
  return snapshot.orders.map((order) => {
    const customer = snapshot.customers.get(order.customerId);
    if (!customer) {
      throw new Error("Customer not found: " + order.customerId);
    }
    return {
      orderId: order.id,
      customerId: customer.id,
      customerName: customer.displayName,
      status: order.status,
      totalVnd: orderTotalVnd(order),
      sourceRevision: snapshot.revision,
    };
  });
}

const cardsV1 = buildOrderCards(sourceV1);
console.log(cardsV1);
/*
[
  { orderId: "O-101", customerId: "C-01", customerName: "An",
    status: "paid", totalVnd: 380000, sourceRevision: 1 },
  { orderId: "O-102", customerId: "C-02", customerName: "Binh",
    status: "pending", totalVnd: 100000, sourceRevision: 1 },
  { orderId: "O-103", customerId: "C-01", customerName: "An",
    status: "paid", totalVnd: 200000, sourceRevision: 1 }
]
*/
```

Here `"An"` appears in both of C-01's `OrderCard`s. The name is no longer fetched from a single customer record on each list read. The total `380000` for O-101 is **derived** from the lines; if lines are validly edited, the read model must be recalculated.

`buildOrderCards` only reads `SourceSnapshot` and creates fresh objects. It performs no I/O and mutates neither `customers` nor `orders`. Separating transformations from the model allows reusing the same inputs for testing and regenerating read models when needed.

### Measurable Benefits and Accompanying Costs

**Read benefit:** screens read a single `OrderCard` already holding required data, avoiding customer joins and line summation on every query.

**Write and storage cost:** extra allocation/storage for `customerName`, `totalVnd`, and version metadata; when a customer renames or order lines change, derived records must update accordingly. Transforming once and reading many times makes sense; rebuilding everything per read may yield no benefit.

**Consistency risk:** a read record can show an old name after the source updates. To judge whether the system meets requirements, specify the **minimum freshness** users or workflows demand.

## 4. When the Source Changes: What Happens to Copies?

Suppose the customer data owner confirms renaming C-01 from `"An"` to `"An Nguyen"`. If a UI displays `cardsV1`, both rows still show `"An"`. This is not necessarily an immediate bug if the UI permits reading an older snapshot; it is a bug if the contract requires always showing the new name right after a successful update.

To illustrate an immutable transition, we create a new `SourceSnapshot`:

```ts
function renameCustomer(
  previous: SourceSnapshot,
  customerId: string,
  newDisplayName: string
): SourceSnapshot {
  const customer = previous.customers.get(customerId);
  if (!customer) throw new Error("Customer not found");

  const normalizedName = newDisplayName.trim();
  if (normalizedName.length === 0 || normalizedName.length > 80) {
    throw new Error("Invalid display name");
  }

  const nextRevision = previous.revision + 1;
  if (!Number.isSafeInteger(nextRevision)) {
    throw new Error("Revision is no longer a safe integer");
  }

  const nextCustomers = new Map(previous.customers);
  nextCustomers.set(customerId, {
    ...customer,
    displayName: normalizedName,
  });

  return { ...previous, revision: nextRevision, customers: nextCustomers };
}

const sourceV2 = renameCustomer(sourceV1, "C-01", "An Nguyen");
const cardsV2 = buildOrderCards(sourceV2);

console.log(cardsV1[0]?.customerName); // "An"
console.log(cardsV2[0]?.customerName); // "An Nguyen"
console.log(cardsV2[2]?.customerName); // "An Nguyen"
console.log(cardsV1[0]?.sourceRevision); // 1
console.log(cardsV2[0]?.sourceRevision); // 2
```

The update creates only a new `Map` and a new customer C-01 object; unchanged orders are reused under the non-mutation contract. Both `cardsV1` and `cardsV2` can coexist to serve readers on different versions. This illustrates **structural sharing** and **versioned data processing**.

If the read model is stored in an independent table/cache, renaming one customer may require refreshing many rows. Let `d` be the number of order cards carrying that customer's name:

- Refreshing **all** cards usually scans `n` orders even when only one customer changed.
- Refreshing **by customer** can locate affected cards via an index `customerId → orderIds`, though that index must be maintained when orders arrive or transfer customers (if allowed).
- If the current name is only needed when opening details, you can omit the name from cards and fetch it on demand, avoiding name duplication cost.

**Never mark `cardsV1` as fresh merely by bumping `sourceRevision`.** The revision proves which source was used to build the projection; relabeling without recomputing makes stale data masquerade as fresh.

### A Simple Dependency Graph

```mermaid
flowchart TD
    C["Customer C-01: displayName"] --> A["OrderCard O-101: customerName"]
    C --> B["OrderCard O-103: customerName"]
    O1["Order O-101: lines/status"] --> A
    O2["Order O-103: lines/status"] --> B
    O1 --> S["CustomerPaidSummary C-01"]
    O2 --> S
```

When `Customer.displayName` changes, both dependent cards must refresh, yet **`CustomerPaidSummary` does not necessarily change** because paid totals do not depend on names. That is why an accurate field-level dependency graph usually outperforms blanket invalidation everywhere.

## 5. Choosing a Sync Policy by Consistency Requirements

There are at least four common strategies. None is best for all cases.

| Strategy | How It Works | Strengths | Cost Paid |
| --- | --- | --- | --- |
| **Compute on read** | Fetch authoritative sources and join/compute on demand | Fresh relative to read source; few long-lived copies | Higher query time and read resources |
| **Update in same transaction** | Write source and read model atomically in one transaction | Post-commit, source and derived views are transactionally consistent | Slower writes, wider lock/tx scope, more updated rows |
| **Cache + invalidation** | Store read output; delete/mark stale on source change to recompute | Speeds up repeated reads | Stale window; recomputation races, invalidation bugs |
| **Asynchronous events** | Write source, then emit events to read-model builders | Scales read workloads independently; decouples write/read lifecycles | Convergence lag, duplicate/out-of-order handling, error recovery |

**Same-transaction updates** guarantee atomicity only if all records actually sit inside the same transaction boundary supported by the storage system. Writing one table and calling another service's API are **two separate operations**; they cannot be treated as one transaction merely because they sit inside one application function.

With **asynchronous events**, persist events reliably alongside source updates, such as via a transactional outbox when appropriate. If the source commits yet the event is lost before publishing, read models may never update. Conversely, if the event publishes first and the source rolls back, readers receive an event reflecting uncommitted state.

### Freshness Contracts Must Be Stated Explicitly

Instead of saying "caches update reasonably fast," pick a measurable commitment:

- **Transactional strong consistency:** after a successful commit, reads from appropriately consistent paths see committed state.
- **Session read-your-writes:** the user who just renamed sees the new name via a designed read path, either reading the source directly or updating a local cache.
- **Eventual consistency:** read models may temporarily lag but converge if events process successfully; monitor/bound lag and provide recovery procedures.
- **Versioned snapshot:** readers pin a specific revision, accepting non-latest data while requiring all fields to belong to one valid version.

For an aggregate dashboard lagging a few seconds, eventual consistency can be acceptable. For inventory checks, money transfers, or quota limits, relying on potentially stale copies for critical decisions risks errors; those decisions generally require checking at the authoritative source with proper coordination.

## 6. Preventing Duplicate, Out-of-Order, or Dropped Copy Updates

An event-driven read model must handle three fundamental problems:

1. **Duplicates:** messages can be delivered multiple times. Updates must be idempotent by event ID/version to avoid adding totals twice.
2. **Out-of-order delivery:** a newer-version event can arrive before an older one. Never let older updates overwrite newer results.
3. **Dropped events:** events may fail to arrive or handlers may crash. There must be a replay or full-rebuild path from source.

Example with a customer rename event:

```ts
type CustomerRenamed = Readonly<{
  customerId: string;
  customerVersion: number;
  newDisplayName: string;
}>;

type CustomerNameProjection = Readonly<{
  customerId: string;
  version: number;
  displayName: string;
}>;

// Assumes a reliable source snapshot exists prior to receiving events.
function applyRename(
  current: CustomerNameProjection,
  event: CustomerRenamed
): CustomerNameProjection {
  if (current.customerId !== event.customerId) {
    throw new Error("Event belongs to another customer");
  }
  if (!Number.isSafeInteger(event.customerVersion) ||
      event.customerVersion <= 0) {
    throw new Error("Invalid event version");
  }

  if (event.customerVersion <= current.version) {
    return current; // Event already processed or stale.
  }
  if (event.customerVersion !== current.version + 1) {
    throw new Error("Missing intermediate event; resync required");
  }

  const name = event.newDisplayName.trim();
  if (!name) throw new Error("Empty name");

  return {
    customerId: current.customerId,
    version: event.customerVersion,
    displayName: name,
  };
}

const p1: CustomerNameProjection = {
  customerId: "C-01", version: 1, displayName: "An",
};
const renameEvent: CustomerRenamed = {
  customerId: "C-01", customerVersion: 2, newDisplayName: "An Nguyen",
};
const p2 = applyRename(p1, renameEvent);

console.log(p2.displayName); // "An Nguyen"
console.log(applyRename(p2, renameEvent) === p2); // true
```

This pattern illustrates **a single-customer projection** with monotonically incrementing versions. `customerVersion` belongs to that specific customer and **must not be conflated** with the global `SourceSnapshot.revision` used earlier. Applying this across multiple `OrderCard`s requires finding all cards for that customer, applying versioned updates, and using conditional projection writes so concurrent workers do not overwrite each other.

If version 4 arrives while the projection sits at 2, the handler rejects rather than guessing version 3's name. Production systems need retry queues, fetching fresh snapshots from the source, or rebuilding projections. Where information can safely come from a current snapshot, another strategy is jumping straight to the latest version; that choice must also be an explicit contract.

### Never Accumulate Events Without Protection

Suppose an `OrderPaid` message is delivered twice. If the handler merely writes:

```ts
// Wrong if the same event is redelivered:
// summary.paidTotalVnd += event.amountVnd;
```

the total doubles. Store applied event IDs or version conditions, or **recompute from confirmed source orders**. For aggregations, define which events add, subtract, or adjust amounts on cancellations, refunds, or status transitions. You cannot simply keep adding numbers forever.

## 7. Evaluating Read Cost, Write Cost, and Update Amplification

To make grounded decisions, measure quantities tied to the real system:

- `R`: read count in a time window.
- `W`: source mutation count in the same window.
- `d`: average derived records updated per source change.
- `C_join`: average cost to read by joining/computing from source.
- `C_card`: average cost to read the materialized read model.
- `C_sync`: incremental cost to update derived records per write.
- Storage, memory, index maintenance, garbage collection, recovery, and incident blast radius.

An initial decision model:

```text
Read benefit (resource units) ≈ R × (C_join − C_card)
Incremental update cost       ≈ W × C_sync
Only consider durable denormalization when read gains sufficiently
outweigh update costs, storage, and consistency risks.
```

**Hypothetical illustration, not benchmark results:** in a day there are 20,000 reads and 200 updates. If a read model saves 4 ms of work per read on average, total savings are `20,000 × 4 = 80,000 ms` (80 seconds of **cumulative operation time**). If updating derived copies adds 30 ms per write on average, added cost is `200 × 30 = 6,000 ms` (6 cumulative seconds). These numbers only illustrate the math; they **do not** reflect concurrency contention, latency percentiles, operational engineering effort, storage footprint, or stale-data risk.

Specifically, `d` can explode write cost: renaming a customer with one million materialized order cards forces updating huge numbers of records if cards duplicate the name. For that case, keeping `customerId` and resolving the name from a cached customer lookup, or materializing only active orders, can be far wiser.

### Four Quantitative Questions

| Question | Signals Favoring Denormalization | Signals Favoring Source / Join-on-Read |
| --- | --- | --- |
| Read vs. write ratio? | Read-heavy, derived fields rarely change | Write-heavy or duplicated fields mutate often |
| Latency target? | Join/compute queries miss targets after reasonable tuning | Source queries already meet SLOs |
| Tolerance for stale data? | Explicit freshness policy and lag detection exist | Decisions require latest authoritative values |
| Operational complexity? | Capabilities exist for monitoring, rebuilds, and event replay | No recovery or consistency-verification tooling |

Do not judge solely by row or table counts. Index design, partitioning, query patterns, network, and caches also shape real cost.

## 8. Distinguishing Denormalization from Memory Layout Selection

**Logical denormalization** creates extra copies or derived data to serve usage patterns. **Memory layout** decides how fields and elements are arranged and accessed. The two decisions are related, not synonymous.

For example:

- `OrderCard` duplicating customer name and order total is **logical denormalization**.
- `OrderCard[]` as an array of objects is an **Array of Structures (AoS)** choice.
- Splitting `totalVnd` into a `Float64Array` and `isPaid` into a `Uint8Array` is a **Structure of Arrays (SoA)** projection.
- A **temporary** SoA created from a snapshot for a single processing pass may require no durable copy. If retained as an independent cache, however, it too needs a refresh strategy when source data changes.

```ts
type RevenueColumns = Readonly<{
  totalVnd: Float64Array;
  isPaid: Uint8Array;
  sourceRevision: number;
}>;

function toRevenueColumns(
  cards: readonly OrderCard[]
): RevenueColumns {
  if (cards.length === 0) {
    return {
      totalVnd: new Float64Array(),
      isPaid: new Uint8Array(),
      sourceRevision: 0, // 0 by convention means no source version.
    };
  }

  const revision = cards[0]!.sourceRevision;
  const totalVnd = new Float64Array(cards.length);
  const isPaid = new Uint8Array(cards.length);

  cards.forEach((card, i) => {
    if (card.sourceRevision !== revision) {
      throw new Error("Cannot mix source revisions");
    }
    totalVnd[i] = card.totalVnd;
    isPaid[i] = card.status === "paid" ? 1 : 0;
  });

  return { totalVnd, isPaid, sourceRevision: revision };
}

function sumPaidColumns(columns: RevenueColumns): number {
  if (columns.totalVnd.length !== columns.isPaid.length) {
    throw new Error("Columns are misaligned");
  }

  let total = 0;
  for (let i = 0; i < columns.totalVnd.length; i++) {
    if (columns.isPaid[i] !== 1) continue;
    total += columns.totalVnd[i]!;
    if (!Number.isSafeInteger(total)) {
      throw new Error("Total exceeds safe integer");
    }
  }
  return total;
}

console.log(sumPaidColumns(toRevenueColumns(cardsV1))); // 580000
```

In `toRevenueColumns`, flags `isPaid[i]` and `totalVnd[i]` must belong to the same card. Inserting, removing, or sorting one column without the other corrupts totals even though **every individual element value** looks valid.

The example uses `Float64Array` for currency because it represents all integers within JavaScript's safe integer range accurately; if totals exceed that bound, choose an appropriate numeric/decimal strategy. Placing a `TypedArray` inside a `Readonly` object does not make its contents immutable. Views via `subarray()` also share underlying buffers; manage write ownership carefully.

Contiguous columns can improve **memory locality** during repeated scans over few fields. **Batch** processing can split scans into chunks with local working buffers and results. **SIMD** can apply one operation across multiple numeric elements where supported; merely using `TypedArray` does not guarantee the JS engine emits SIMD instructions. Measure end-to-end time including column conversion, cache sync, and reads/writes.

In **ECS (Entity–Component–System)**, one component can be read by multiple systems while other systems produce derived data, such as `WorldTransform` from parent–child hierarchies and `LocalTransform`. Materializing `WorldTransform` for fast rendering requires dirty flags, update ordering, and handling hierarchy changes. This is the exact same derived-data sync problem placed in a game/simulation setting.

## 9. Designing for Failure and Rebuildability

Intentional denormalization requires a **recovery path**. If a read model corrupts or gets wiped, you must know how to reconstruct it from authoritative truth.

A typical process includes:

1. **Choose source and consistency point:** take a snapshot at a revision, transaction snapshot, or log checkpoint.
2. **Rebuild derived copies:** run deterministic transformations over validated source data.
3. **Catch up on in-flight changes:** replay events after the snapshot point without duplicate application.
4. **Reconcile:** compare record counts, IDs, monetary totals, versions, and business invariants.
5. **Publish atomically when possible:** switch readers to the complete projection; avoid mixed half-new, half-old reads.
6. **Monitor post-publish:** track lag, queued event backlog, and divergence rates between source and derived copies.

Not every system needs complex event machinery. With a few thousand orders and an infrequent report, recomputing from source is simpler and more reliable. At high volume, design enough granularity so rebuilds do not disrupt live service.

### Signals Worth Monitoring

| Signal | Meaning |
| --- | --- |
| `sourceRevision - projectedRevision` | Version lag when both share the same numbering system |
| Age of oldest unapplied event | Convergence latency of the read model |
| Retry counts and event application errors | Sync pipeline trouble |
| Records missing customer references | Source data or transformation relationship mismatch |
| Monetary discrepancy between source and projection | Potentially corrupted derived data |
| Time and memory needed to rebuild | Practical recoverability under real conditions |

Never compute `sourceRevision - projectedRevision` as missing-event count if each system uses a separate counter. When a projection builds from multiple sources, track **independent watermarks or versions per source** rather than packing all consistency into a poorly defined global number.

## 10. Common Design Mistakes

| Mistake | Example | Remediation |
| --- | --- | --- |
| No authoritative source | Customer name edited directly in both customer table and cards | Pick one source, designate writers |
| Confusing history with duplicated data | Using current catalog price for old orders | Preserve committed prices per business rules |
| Updating one place, forgetting others | Updating `Customer.displayName` while cards stay stale forever | Track dependencies and refresh policies |
| Unprotected cross-service double-writes | Source DB write succeeds, cache write fails | Use invalidation, outbox, or recovery workflows |
| Non-idempotent event handlers | `OrderPaid` adds to total twice | Dedupe, version checks, or recompute from source |
| Mixing versions in one report | Customer name at v2, order total at v1 without rules | Consistent snapshots or watermarks |
| Unverified rebuilds | New projection drops rows yet gets published | Reconcile IDs, counts, sums, and samples |
| Over-bloated derived records | Card duplicates full customer profile and unused metrics | Store only genuinely needed fields |
| Treating projections as authoritative | Using a lagging cache to decide stock availability | Check at the authoritative source |

## 11. Practice Exercises

**Exercise 1 – Identify what is duplicated data.** The product catalog has `currentPriceVnd`; an order line has committed `unitPriceVnd`; the order list has `customerName` and `totalVnd`. Classify these fields into historical facts, current data, and derived data. Which fields must update when catalog prices change or customers rename?

**Exercise 2 – Write a sync policy.** An admin screen needs the new customer name immediately after saving the profile. A summary report can lag up to several minutes. Propose read/update approaches and a freshness metric for each feature. Explain why the two features can use different strategies.

**Exercise 3 – Test with sample data.** Using `sourceV1` and `buildOrderCards`, verify O-101 has `totalVnd = 380000`, O-103 has `totalVnd = 200000`, and `paid` orders sum to **580000 VND**. After `renameCustomer`, verify C-01's cards all display `"An Nguyen"` at version 2 while `cardsV1` retains the old name. If O-101's lines change, which derived outputs must recompute?

**Exercise 4 – Out-of-order events.** Projection C-01 is at version 3. Event version 5 arrives before version 4, and then version 4 arrives twice. Design detection for the missing version, retry handling, and protection against stale events overwriting newer projections.

**Exercise 5 – Compute amplification cost.** A customer has 50,000 orders materialized into cards storing `customerName`. When the customer renames, estimate how many rows must update if rewriting all cards. Compare with keeping only `customerId` on cards and enriching names via a customer cache at read time. Name metrics needed to choose between them.

**Exercise 6 – Weigh SoA and correctness.** Build `totalVnd` and `isPaid` columns from cards and compare the sum with object iteration. Swap two elements in `totalVnd` alone to observe misalignment hazards. Define buffer write ownership, when to rebuild after source edits, and why SIMD speedups cannot fix broken data relationships.

## Key Takeaways

**Denormalization is an intentional trade-off: trading read cost for storage, update, and consistency-guarantee costs.** Identify authoritative truth, derived copies, and the lifecycle of each; state clearly who reads, who writes, which events stale data, how much read lag is acceptable, and how to rebuild on failure. Keeping transformations separate from the source model simplifies testing and read-model regeneration. When weighing caches, AoS/SoA, ECS, batching, or SIMD, verify **semantics remain unchanged and relationships stay valid** before treating benchmark gains as an improvement.
