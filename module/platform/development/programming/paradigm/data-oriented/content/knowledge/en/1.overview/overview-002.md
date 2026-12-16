# Schema Evolution, Data Sharing, and High-Volume Processing

> **Context:** This lesson belongs to the **Overview** chapter of the **DATA_ORIENTED_PROGRAMMING** module. We examine why changes in a data model, sharing data across multiple components, and processing large record volumes often lead to maintenance or performance costs—and identify when data-oriented thinking helps.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish three categories of problems: **data model evolution**, **state sharing and control**, and **large-scale data processing**.
2. Define data contract boundaries, input validation rules, and migration strategies between model versions.
3. Explain why observable data, explicit transformations, and limiting shared mutable state reduce coupling between components.
4. Compare **Array of Structures (AoS)** and **Structure of Arrays (SoA)** memory organizations; relate memory locality to caches, batch processing, and SIMD.
5. Recognize the role, applicability conditions, and limitations of **Entity–Component–System (ECS)** along with trade-offs among understandability, flexibility, and performance.

## 1. One System, Three Growth Pressures

Consider a **hypothetical ordering system**. The first version only needs to store an order ID, total amount, and paid status. As the product grows, the system must:

- Add multiple currencies, partial payments, and refund states.
- Simultaneously serve an API, an admin dashboard, a shipping service, and analytics reports.
- Process millions of historical transaction rows, reconcile data, and build scheduled reports.

Initially, a single `Order` object with its own properties and methods can be very easy to use. Difficulty arises when **the data structure, the data consumers, and the kinds of operations on the data all change**.

| Pressure | Practical Question | Design Warning Sign |
|---|---|---|
| **Model evolution** | Can an old record still be read when a new field appears? | Code depends on many implicit fields; changing one property triggers unpredictable cascading edits. |
| **Data sharing** | Who may modify an order, when, and which version do others see? | Multiple components hold references to the same mutable object, making it hard to trace where bugs originate. |
| **High-volume processing** | Which fields does each computation pass actually need, and how much data must be read? | The program repeatedly loads/deserializes full objects despite using only a few fields; runtime and memory grow uncontrollably. |

The three problems are related but **not identical**. Data immutability can make sharing safer without automatically making reports faster. Contiguous memory layout can speed up a loop without solving an API contract change. Therefore, techniques must be chosen according to each specific root cause.

### What Is Data-Centered Thinking?

In **Data-Oriented Programming (DOP)**, data is represented with explicit structures carrying minimal hidden behavior. Operations are described as functions or processing steps that take input data and produce observable, testable outputs.

In **Data-Oriented Design (DOD)**, questions about data go further into **access patterns and memory layout**: which fields are frequently read together, how the processor traverses the data, and which layout minimizes cache/memory overhead.

The two viewpoints share common ground but should not be treated as completely synonymous: DOP emphasizes data structure and explicit processing; DOD typically focuses heavily on access paths and performance. A program can combine both without abandoning all object-oriented or other architectural patterns.

## 2. The Model Evolution Problem: Today's Data Differs from Yesterday's

### 2.1. A New Field Can Change the Meaning of Old Data

Suppose the first version has the structure:

```json
{
  "id": "O-102",
  "totalCents": 125000,
  "paid": true
}
```

The new version needs to distinguish payment status and currency:

```json
{
  "schemaVersion": 2,
  "id": "O-102",
  "totalCents": 125000,
  "currency": "VND",
  "paymentStatus": "paid"
}
```

In the example above, `totalCents` is defined as the **smallest currency unit** under the system's contract; the field name is illustrative and must align with how each currency is stored. Assigning `currency = "VND"` to old records **is only valid if all version 1 records actually used VND**. If multiple currencies existed earlier without being recorded, the currency cannot be accurately inferred from the record alone.

Simply adding a field to a class or type interface is not enough. The system must answer: how is a record without `currency` handled, when is the data converted, and which code still expects the `paid` field?

### 2.2. Turning Data Contracts into Something Readable and Verifiable

The following TypeScript example explicitly models both versions and normalizes them into a single read model:

```typescript
type OrderV1 = Readonly<{
  id: string;
  totalCents: number;
  paid: boolean;
}>;

type PaymentStatus = "pending" | "paid";

type OrderV2 = Readonly<{
  schemaVersion: 2;
  id: string;
  totalCents: number;
  currency: "VND";
  paymentStatus: PaymentStatus;
}>;

function normalizeOrder(order: OrderV1 | OrderV2): OrderV2 {
  if ("schemaVersion" in order && order.schemaVersion === 2) {
    return order;
  }

  // Domain condition: all V1 orders use VND.
  return {
    schemaVersion: 2,
    id: order.id,
    totalCents: order.totalCents,
    currency: "VND",
    paymentStatus: order.paid ? "paid" : "pending",
  };
}
```

`normalizeOrder` does not mutate the input record; for legacy data, it returns a new record in the canonical structure. This lets downstream steps work solely with `OrderV2`.

**Limitations to remember:** TypeScript types only check source code during development. JSON coming over the network, from a file, or from a database still must be **validated at runtime** before casting to `OrderV1` or `OrderV2`. A real system also needs to validate non-empty order IDs, valid statuses, monetary amounts within allowed bounds, required fields, and supported versions. In particular, TypeScript's `Readonly` applies only at the type level and provides shallow protection; it does not freeze objects at runtime.

### 2.3. Introducing a New Version Safely

A safe migration path usually proceeds as follows:

1. **Define the contract:** meaning of each field, units of measurement, allowed values, rules for missing fields, and invariants to preserve.
2. **Accept old data at the boundary:** read V1, validate it, and convert it to canonical V2 before running business logic.
3. **Write new data in V2:** once relevant components can read V2, stop producing new data in the legacy format.
4. **Migrate backlogged data if needed:** execute in batches that can be verified, paused, and resumed; log error traces and records that cannot be automatically converted.
5. **Retire V1 support in a controlled manner:** only after related consumers and data stores no longer depend on V1.

This is a variation of the **expand read capability → migrate → contract legacy support** strategy. Not every system needs to rewrite all historical data; sometimes normalizing on read is sufficient. If the data involves finances, changing a field's semantics requires clear auditing rules and must never guess values.

### 2.4. What Data Modeling Alone Cannot Solve

An explicit model **does not automatically** guarantee compatibility across services. For example, a component might still fail to recognize a `refunded` status even if the new schema allows it. You still need versioned contracts, compatibility tests, rules for handling unknown fields, and a way to communicate changes to consumers.

Once data is distributed across multiple services or users, **incremental upgradability** is often more important than getting every part onto a "perfect" structure at once.

## 3. The Data Sharing Problem: Who Holds Write Authority?

### 3.1. Shared References Obscure Mutation Flows

Consider a JavaScript example:

```javascript
const order = { id: "O-102", paymentStatus: "pending" };
const forReport = order;
const forShipping = order;

forShipping.paymentStatus = "paid";

console.log(forReport.paymentStatus); // "paid"
```

Both `forReport` and `forShipping` point to the **same object**. The report can observe a value changed outside its own processing step. In a large system, this kind of mutation can come from callbacks, caches, asynchronous tasks, or another module.

The issue is not that all mutation is bad. The issue is that **write authority, timing of mutation, and impact of mutation are not visible through function interfaces**.

### 3.2. Expressing Operations as Data Transformations

One approach is to have a function take the current state and return a new state:

```typescript
function withPaymentStatus(
  order: OrderV2,
  nextStatus: PaymentStatus
): OrderV2 {
  if (order.paymentStatus === nextStatus) {
    return order;
  }
  return { ...order, paymentStatus: nextStatus };
}

const before: OrderV2 = {
  schemaVersion: 2,
  id: "O-102",
  totalCents: 125000,
  currency: "VND",
  paymentStatus: "pending",
};

const after = withPaymentStatus(before, "paid");
// before.paymentStatus is still "pending".
// after.paymentStatus is "paid".
```

The function above **does not mutate `before`**. It is easy to test because given the same input and target status, the result is predictable. Returning the original object when nothing changes avoids unnecessary copies.

An architecture often separates three responsibility groups:

| Group | Examples | Why Separate |
|---|---|---|
| **Data ingestion** | Read JSON, validate schema, fetch order from store | External data can be incomplete or invalid; this is where contract violations are caught. |
| **Business logic** | Calculate totals, change state, determine shipping eligibility | Can be tested with sample data without network or database access. |
| **External side effects** | Persist records, emit events, call payment gateway | Easier to manage errors, retries, transactions, and audit logs. |

This separation does not require every function to be pure. Programs still need reads/writes and side effects; the goal is to make **where side effects occur explicit**.

### 3.3. What Does Data Immutability Help With—and What Doesn't It?

- **Helps reason per version:** a task holding an old snapshot will not be unexpectedly mutated by a transformation producing a new snapshot.
- **Helps share across execution flows:** immutable data can be read in multiple places without locks just to protect reads.
- **Helps traceability:** inputs, business decisions, and outputs of each transformation step can be recorded.
- **Has costs:** creating deep copies can consume memory; consider *structural sharing* (versions sharing references to unchanged sub-parts) or controlled mutation in an isolated region.

However, **object immutability does not solve concurrent write conflicts**. Two requests can both read `revision = 5`, both compute a new record, and overwrite each other's results. The database still needs transactions, locks, or version checks on write (optimistic concurrency control).

Example of conditional update logic:

```text
Read order O-102 at revision = 5
    ↓
Compute new state from snapshot revision = 5
    ↓
Write ONLY IF current revision still = 5
    ├─ Success: store revision = 6
    └─ Conflict: re-read and handle per business rules
```

If data is transmitted **across processes or over the network**, you must also account for serialization, access permissions, network latency, duplicate events, delivery ordering, and synchronization mechanisms. DOP clarifies the inputs and outputs of these steps, but it does not replace distributed systems guarantees.

### 3.4. Share Contracts Instead of Exposing the Full Internal Model

A shipping service may only need `orderId`, `recipient`, and `deliveryAddress`; reporting may only need `orderId`, `totalCents`, `currency`, and `paymentStatus`. Passing the entire order object everywhere can expose unrelated data and create coupling to internal fields.

You can define **tailored views** (projections) with dedicated contracts per interface. When the core model changes, only the mappings to each contract need review; other components do not need to know the entire internal structure.

## 4. The High-Volume Problem: How Does Data Flow Through the CPU?

### 4.1. "Lots of Data" Does Not Automatically Mean a CPU Bottleneck

Suppose a system receives **5 million events per day**. On average that is about **58 events per second**, though actual load may spike by hour; event count alone is not enough to conclude that CPU loops are the bottleneck. You need to determine whether the system is slow due to queries, network, JSON decoding, object allocations, garbage collection (GC), algorithms, or memory access.

Before optimizing data layout, ask:

1. **Are we processing only the minimum necessary data?** For example, filtering in the database, selecting only needed columns, and paginating/streaming.
2. **Is the algorithm appropriate?** A quadratic join cannot be "saved" merely by good cache behavior.
3. **Where is time actually spent?** Measure per-step duration, peak memory, throughput, p95/p99 latency, and allocation profiles.
4. **In what pattern is the data read?** Sequentially reading a few fields differs from repeatedly traversing objects with many pointer indirections.

DOD is especially useful for the last question.

### 4.2. AoS: Each Entity Holds All Attributes

Suppose a simulation has many bodies with coordinates, velocities, and an active flag:

```typescript
type Particle = {
  x: number;
  y: number;
  vx: number;
  vy: number;
  active: boolean;
};

const particles: Particle[] = [
  { x: 0, y: 0, vx: 2, vy: 0, active: true },
  { x: 5, y: 1, vx: 1, vy: 3, active: false },
];

function updateParticles(dt: number): void {
  for (const p of particles) {
    if (!p.active) continue;
    p.x += p.vx * dt;
    p.y += p.vy * dt;
  }
}
```

This represents **Array of Structures (AoS)** in terms of data organization: a list of records, each carrying multiple fields. It is very natural when you frequently read or update **all attributes of an individual entity**.

In JavaScript/TypeScript, an array of objects as in this example does not guarantee that records lie contiguously like a C/C++ `struct`; the engine manages them in its own way. Therefore, you cannot use an AoS diagram to claim exact physical memory layout for JavaScript objects.

### 4.3. SoA: Each Attribute Has Its Own Sequence

If the loop only needs coordinates, velocities, and active flags, you can switch to a columnar organization:

```typescript
const x = new Float64Array([0, 5]);
const y = new Float64Array([0, 1]);
const vx = new Float64Array([2, 1]);
const vy = new Float64Array([0, 3]);
const active = new Uint8Array([1, 0]);

function updatePositions(dt: number): void {
  const count = x.length;
  if (
    y.length !== count ||
    vx.length !== count ||
    vy.length !== count ||
    active.length !== count
  ) {
    throw new Error("Các mảng thành phần phải cùng độ dài");
  }

  for (let i = 0; i < count; i++) {
    if (active[i] === 0) continue;
    x[i] += vx[i] * dt;
    y[i] += vy[i] * dt;
  }
}
```

This is **Structure of Arrays (SoA)**: values of the same attribute are placed in separate arrays. `Float64Array` stores 64-bit numbers contiguously in each array's buffer; `Uint8Array` uses one byte per active flag. Choosing `Float64Array` in this example preserves numeric precision consistent with JavaScript's standard `number` type; switching to `Float32Array` reduces size but changes precision and may alter results.

Conceptual diagram:

```text
AoS (by record):
[P0: x,y,vx,vy,active] [P1: x,y,vx,vy,active] ...

SoA (by column):
x      [x0] [x1] [x2] [x3] ...
y      [y0] [y1] [y2] [y3] ...
vx     [v0] [v1] [v2] [v3] ...
active [a0] [a1] [a2] [a3] ...
```

| Criterion | AoS | SoA |
|---|---|---|
| Accessing a whole entity | Convenient, data stays together per record | Must read multiple arrays at the same index |
| Scanning one or a few attributes across many entities | May pull in unused fields and reference overhead | Opportunity for sequential reads over contiguous memory |
| Adding/removing an entity | Usually easy to represent as a single record | Must keep component arrays index-synchronized |
| Potential for SIMD and batch access | Depends on language and actual layout | Usually more favorable for columnar computation |
| Ease of per-object business logic | Typically intuitive | Requires an accessor layer or component management system |

**Data locality** means the program uses data located close together in memory or reuses recently accessed data, making the CPU cache more effective. A sequential SoA loop can reduce the number of unrelated bytes read. Actual gains still depend on CPU model, dataset size, runtime optimizations, and the cost of accessing auxiliary arrays.

### 4.4. Estimating Memory Size to Understand Trade-Offs

If you store **one million entities**, each with four 64-bit numbers (`x`, `y`, `vx`, `vy`), then the **four numeric columns** alone in SoA occupy roughly:

```text
1,000,000 × 4 fields × 8 bytes = 32,000,000 bytes
≈ 32 MB (decimal)
```

Adding an `active` flag as a `Uint8Array` adds about **1 MB** of raw data. This is only the numeric buffer size, **excluding** array wrapper objects, alignment/padding, metadata, and system overhead. One million JavaScript objects typically incur extra management overhead, though there is no fixed ratio between the two representations; you must measure in the real environment.

SoA is not always faster. When operations regularly need **all attributes of an item**, or when the dataset fits comfortably in cache, the complexity of managing multiple arrays may not justify the performance trade-off.

### 4.5. Batch Processing, Streaming, and SIMD

**Batch processing** groups multiple records to apply the same kind of operation, reducing repeated overhead from function calls, I/O access, or setup. **Streaming** reads data incrementally when datasets exceed memory or when low latency is required. The two techniques are often combined using bounded-size batches.

Example report aggregation flow, in pseudocode:

```text
for each batch from readOrdersInBatches(20_000):
    validOrders = validateAndNormalize(batch)
    partialTotals = summarizeByCurrencyAndStatus(validOrders)
    persistPartialResultIdempotently(partialTotals)
```

In production implementations, batch aggregation must handle **duplicate events**, mid-batch failures, result consistency, and transaction boundaries. When batching by time, you must also agree on whether to use event occurrence time or ingestion time. The batch size of 20,000 in the example is purely illustrative and must be measured and tuned.

**SIMD (Single Instruction, Multiple Data)** allows a single instruction to process multiple data elements simultaneously when supported by the architecture and compiler/runtime. Contiguous numeric arrays, uniform operations, and minimal branching create favorable conditions for vectorization. However, **writing SoA does not guarantee the machine will emit SIMD instructions**. JavaScript, WebAssembly, C/C++, and numerical libraries differ in support and optimization conditions; only profiling or inspecting disassembly/compiler output can confirm it.

## 5. ECS: When Data and Behavior Are Grouped by Components

**Entity–Component–System (ECS)** is a popular architecture in simulations, games, and some systems processing large numbers of entities with varying attribute sets:

- **Entity:** identifies an entity, usually an ID.
- **Component:** data for a single aspect, such as `Position`, `Velocity`, or `Health`.
- **System:** a processing step operating on entities that have the required components.

For example, `MovementSystem` only needs `Position` and `Velocity`. It does not need to load display configuration, transaction history, or every other attribute of the same entity.

```text
Entity 17 ─┬─ Position {x, y}
           ├─ Velocity {vx, vy}
           └─ Sprite   {assetId}

Entity 18 ─┬─ Position {x, y}
           └─ Health   {hp}

MovementSystem:
  select entities with Position + Velocity
  → update Position using Velocity and dt
```

An ECS can use **archetypes** (grouping entities with the same component set) or **sparse sets** (structures mapping entities to component slots) for fast queries. The chosen storage layout strongly affects performance, data movement when adding/removing components, and code complexity.

ECS clearly illustrates the principle of **processing based on the data the system needs**, yet it is not the default answer for all software. For business applications with few objects and complex state workflows, explicit DTOs combined with transformation functions may be easier to maintain. For systems with hundreds of thousands of entities updated uniformly every frame, ECS and SoA layouts may offer greater benefits.

## 6. Putting the Three Problems Together into a Manageable Order Architecture

Returning to the hypothetical ordering system, we can split the data flow into steps:

```mermaid
flowchart TD
    A["API / Events / Stored Data"] --> B["Validate Contracts & Normalize Versions"]
    B --> C["Canonical Order Model"]
    C --> D["Business Logic Functions"]
    D --> E["Write with Version Check / Transaction"]
    E --> F["Emit Events or Update Read Models"]
    C --> G["Project Fields Needed for Analytics"]
    G --> H["Read in Batches / Streams"]
    H --> I["Aggregate and Persist Results"]
```

Notice the two different sets of requirements:

- **Transactional path:** prioritizes state correctness, contract validation, domain events, preventing lost updates, and response latency.
- **Analytical path:** prioritizes scanning only needed fields, early filtering, batch computation, appropriate storage organization, and fault recovery on large volumes.

Both paths can share **semantically consistent data definitions**, without necessarily sharing the **same physical layout in memory or storage**. For example, the transactional service stores order records, while the analytics system stores data in columns to scan `totalCents` and `currency` efficiently.

### Example: Same Data, Two Operations with Different Needs

On the transactional path:

```typescript
function canShip(order: OrderV2): boolean {
  return order.paymentStatus === "paid";
}
```

`canShip` checks one business condition, though a real system may also need inventory availability, cancellation state, and anti-fraud rules. All such conditions must be expressed explicitly in the relevant contract; this example should not be assumed to be a complete shipping rule.

On the analytical path:

```typescript
function totalPaidCents(orders: readonly OrderV2[]): number {
  let total = 0;

  for (const order of orders) {
    if (order.paymentStatus === "paid") {
      total += order.totalCents;
    }
  }

  return total;
}
```

This function accesses only two fields per order. To compute over very large datasets, we can prepare **two corresponding columns** for sequential reading instead of holding full objects. However, totals exceeding JavaScript's safe integer limit (`Number.MAX_SAFE_INTEGER`) require another representation, such as `bigint` or an appropriate decimal type. Also, the example sums only orders in the same currency; with multiple currencies, you must **group separately or convert using a defined exchange rate and timestamp**—never add values in different units directly.

The core takeaway is that **data contracts preserve correctness, while the data organization for each processing step can differ**.

## 7. Choose Techniques Based on Bottlenecks, Not Trends

| Observed Situation | Approach to Consider | What to Verify |
|---|---|---|
| API changes fields and services keep breaking | Explicit schemas, input validation, versioning, migration functions | Compatibility with legacy data, consumers, default rules |
| One module mutates an object and another sees unexpected values | Transformations returning new data, restricted write access, snapshots | Copying cost and write synchronization rules |
| Two requests update the same record and lose changes | Transactions, revision checks, conflict handling | Atomicity and retry/idempotency strategy |
| Processing millions of records spikes memory | Streaming, batching, pruning loaded columns, bounded concurrency | Peak memory, backpressure, failure recovery |
| Compute loop scans a few fields of many entities | SoA, typed arrays, sequential access, consider SIMD | CPU/cache profile, numerical precision, conversion overhead |
| Very large entity set with changing attribute combinations | ECS or suitable component-and-system model | Cost of adding/removing components, queries, and complexity |
| Most time is spent in network or database queries | Query optimization, indexes, I/O, batching | End-to-end latency and actual per-step duration |

A **small, measurable improvement path** is usually more effective than rewriting the entire architecture:

1. **Document the contracts and invariants** of a problematic data flow.
2. **Isolate one transformation** from I/O operations to make behavior easier to test.
3. **Measure with representative data:** p50/p95 latency, throughput, CPU, GC, memory usage, and result accuracy.
4. **Change data layout only in hot spots** if metrics show memory access or allocation is the bottleneck.
5. **Compare before and after**, including code complexity, extensibility, and data conversion cost.

There is no single best representation for every need. Record-oriented storage suits per-order operations; columnar storage suits certain analytical scans; immutable structures suit versioned sharing; controlled in-place buffers can suit high-performance loops.

## 8. Common Misconceptions

**"DOP means you can never mutate data."** False. The essential point is making the scope and impact of mutations explicit and bounded. The SoA loop with typed arrays above mutates arrays in place to avoid continuous allocations; you must ensure that memory region has a clear owner and update timing.

**"Turning classes into plain objects/JSON makes a system data-oriented."** Insufficient. If JSON carries unvalidated fields, functions implicitly depend on structure, and any place mutates data freely, the same old issues remain.

**"Readonly means the program is completely protected from mutation."** False. `Readonly` in TypeScript only provides static, shallow type checks. For nested structures, you need ownership contracts, appropriate copying, or runtime immutability tools if required.

**"SoA is always faster than AoS."** False. Performance depends on access patterns, data size, physical storage, conversion costs, compiler/runtime behavior, and hardware.

**"Immutable data is enough to prevent race conditions."** False. Two immutable snapshots can still generate two competing updates at the storage layer. You must control writes and change ordering.

**"ECS is mandatory for Data-Oriented Programming."** False. ECS is only one application architecture among many; most improvements in data contracts and transformations do not require ECS.

## 9. Practice Exercises

### Exercise 1: Model Migration

A legacy service stores `{ id, amount, paid }`. The new version wants `{ id, amountMinor, currency, paymentStatus }`. Can every legacy record be converted automatically to the new format?

**Hint:** Not yet enough information to conclude. You need to know what unit `amount` is in, how many currencies existed, and what states `paid = false` might cover. Only after confirming those rules can you design a semantics-preserving conversion function; uninferable data must follow business policy rather than guessing defaults.

### Exercise 2: Contention Under Sharing

Two processes both read stock quantity as 10. Process A sells 2 items, and Process B sells 3 items. Both use an immutable function to produce a new stock record and write it to the database. Is the final stock guaranteed to be 5?

**Hint:** No. If both base their calculation on 10 and overwrite each other, the final result could be 7 or 8. You need transactions, atomic updates, or version checks to detect conflicts, then reapply the stock deduction rule against the new state.

### Exercise 3: Choosing Data Layout

A system has one million entities with 20 attributes each. Every frame, the program updates two coordinates from two velocities for all active entities. What optimization direction should be tested?

**Hint:** Once profiling confirms the loop is genuinely the bottleneck, try storing `x`, `y`, `vx`, `vy`, and the active flag as separate component arrays, updating sequentially and comparing performance. Check data conversion cost, index maintenance, numerical accuracy, and branching. There is no need to convert all 20 attributes to SoA just to optimize this calculation.

## 10. Key Takeaways

Data-centered thinking starts from **knowing what data means, who is allowed to change it, and which parts of the data the program actually accesses**. For model evolution, the answer is explicit contracts and version transitions. For data sharing, the answer is ownership control, observable transformations, and safe write mechanisms. For high data volumes, the answer comes from profiling, algorithm selection, organizing data for access patterns, and optimizing only where bottlenecks exist.

DOP, DOD, AoS, SoA, batching, SIMD, and ECS are complementary tools. Their value shows up in **correctness, maintainability, and measured results** within a concrete context—not in piling on as many buzzwords as possible.
