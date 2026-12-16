# What Is Data-Oriented Programming and How Does Data Stay Central?

## Learning Objectives

After this lesson, you will be able to:

1. Explain **Data-Oriented Programming (DOP)** and why data is placed at the center of software design.
2. Distinguish **explicit data modeling** from **data layout for efficient processing**; understand the intersection between Data-Oriented Programming and Data-Oriented Design.
3. Structure a processing flow of **input → contract validation → data transformation → external side effects**, while controlling state mutation.
4. Recognize when organizing data with **records, columnar arrays, batch processing, ECS, or SIMD** is helpful, and when you need to measure before optimizing.

## 1. Ask Questions About Data Before Choosing Classes or Functions

Suppose an application receives an order, calculates the total amount, applies a discount, persists the result, and sends a notification. You could start with classes such as `Order`, `OrderService`, `DiscountManager`, or with a list of functions. However, before deciding on code structure, there are more fundamental questions:

- **What is the data?** An order has an ID, product line items, quantities, and unit prices.
- **When is the data valid?** The order ID is non-empty; quantity is a positive integer; unit price is non-negative; money is represented consistently in a single unit.
- **How does the data change?** Adding an item produces a new order state; calculating totals produces derived values.
- **Who is allowed to mutate the data?** The pricing logic only reads; the persistence layer performs writes; data from outside the system must be validated before use.
- **What pattern is the data read in?** Calculating the total only needs quantities and unit prices; rendering an invoice also needs product names and details.

**Data-oriented programming** starts from those questions: clarifying the shape, meaning, constraints, flow, and usage of data, and then choosing appropriate operations and program organization.

> "Data stays central" does not mean all logic must live in the database, all variables must be public, or a program cannot have classes. It means **the data model and how data is processed are the basis for making design decisions**.

## 2. Two Perspectives Commonly Called "Data-Oriented"

Terminology in technical literature is not always used completely consistently. Within the scope of this lesson, it is important to recognize two related perspectives with different areas of emphasis:

| Perspective | Core Question | Common Techniques | Goal |
|---|---|---|---|
| **Data-Oriented Programming (DOP)**, focused on organizing logic around data | How is data represented, validated, transformed, and passed through the system? | Well-structured records, data contracts, transformation functions, immutable data where appropriate, separating pure logic from I/O | Easy to understand, easy to test, easy to exchange between parts of the system |
| **Data-Oriented Design (DOD)**, focused on organizing computation around data | Which fields does the processor read, in what order, and at what memory cost? | Data locality, columnar arrays (SoA), batch processing, ECS, SIMD, memory/cache profiling | Better utilization of data paths and performance at high volume |

The two perspectives are **not synonymous**: a pure function transforming JSON does not necessarily have an optimal memory layout; a loop processing contiguous arrays may intentionally mutate in place instead of creating immutable copies. What they share is **not treating data merely as details hidden inside objects**, but directly studying the structure, rules, and access patterns of the data.

For example, an ordering system may use immutable records and pure pricing functions to avoid state bugs. Conversely, a simulation of millions of particles may store positions and velocities in contiguous numeric arrays and update them in place on each frame. Both stem from concrete data-processing requirements.

## 3. How Does Data Stay Central in Software Design?

### 3.1. Data Shape and Meaning Must Be Explicitly Described

A record is not just a collection of fields. It also has **semantics and invariants**:

| Component | Example in an Order | Questions to Clarify |
|---|---|---|
| Identity | `id: "DH-1042"` | Within what scope is the ID unique? Can it be modified? |
| Structure | `lines: OrderLine[]` | What fields does each line contain? Can the list be empty? |
| Constraints | `quantity > 0` | Which values are rejected immediately upon receipt? |
| Units | `unitPriceCents: 12500` | What is the currency unit? What are the rounding rules? |
| Derived values | `subtotalCents` | Does it need to be stored, or can it be computed from the line items? |
| Lifecycle | Draft order → paid | Which state transitions are valid, and who may perform them? |

Accurate field names, units, and validation rules help reduce bugs such as confusing major currency units with minor units, using strings for quantities, or calculating prices from unvalidated data.

### 3.2. Data Flow Should Be Visible

A simple pipeline can be described as follows:

```mermaid
flowchart LR
    A["External Input<br/>JSON / API / Form"] --> B["Validate & Normalize<br/>Schema / Invariants"]
    B --> C["Domain Data<br/>Explicit Structure"]
    C --> D["Transformation / Calculation Functions"]
    D --> E["New Result"]
    E --> F["Side-Effect Boundary<br/>DB / Network / Notifications"]
```

Each step has a specific responsibility. External input is **untrusted** until validated; computation uses validated data; database writes or network calls are grouped at a boundary where errors and retries can be tracked.

Most real systems still require state and I/O. The key is recognizing the **boundary** between input data, transformations, and external side effects.

### 3.3. Data Can Have Multiple Uses

The same order record can be priced, displayed on screen, logged in a controlled way, or exported to reports. These operations often **read the same data differently**. When data is modeled independently of an object carrying too many responsibilities, writing additional transformations is usually simpler.

However, **this does not mean exposing all data for arbitrary mutation everywhere**. You still need state ownership, input validation, business authorization, and a single place responsible for writes.

## 4. TypeScript Example: Explicit Data and Transformation Functions

Let us build a small part of a quoting workflow. Each line item contains a product SKU, quantity, and unit price expressed in the **smallest currency unit** (`Cents` is used here as an example, not a convention for every currency). The order and the quote result are records; pricing logic lives in a separate function.

```typescript
type OrderLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceCents: number;
}>;

type Order = Readonly<{
  id: string;
  lines: ReadonlyArray<OrderLine>;
}>;

type Quote = Readonly<{
  subtotalCents: number;
  discountCents: number;
  totalCents: number;
}>;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null &&
    !Array.isArray(value);
}

// Reject invalid data at the input boundary.
// Also copy only allowed fields into the internal model.
function parseOrder(raw: unknown): Order {
  if (!isRecord(raw) ||
      typeof raw.id !== "string" ||
      raw.id.trim() === "" ||
      !Array.isArray(raw.lines)) {
    throw new Error("Đơn hàng không hợp lệ");
  }

  const lines: OrderLine[] = raw.lines.map((item: unknown) => {
    if (!isRecord(item) ||
        typeof item.sku !== "string" ||
        item.sku.trim() === "" ||
        typeof item.quantity !== "number" ||
        !Number.isSafeInteger(item.quantity) ||
        item.quantity <= 0 ||
        typeof item.unitPriceCents !== "number" ||
        !Number.isSafeInteger(item.unitPriceCents) ||
        item.unitPriceCents < 0) {
      throw new Error("Dòng hàng không hợp lệ");
    }

    return {
      sku: item.sku,
      quantity: item.quantity,
      unitPriceCents: item.unitPriceCents
    };
  });

  return { id: raw.id, lines };
}

// Quote calculation function does not mutate the order and performs no I/O.
// 1 basis point = 0.01%; 1000 basis points = 10%.
function quoteOrder(order: Order, discountBps: number): Quote {
  if (!Number.isInteger(discountBps) ||
      discountBps < 0 || discountBps > 10_000) {
    throw new Error("Mức giảm giá không hợp lệ");
  }

  const subtotalCents = order.lines.reduce(
    (sum, line) => sum + line.quantity * line.unitPriceCents, 0
  );
  if (!Number.isSafeInteger(subtotalCents)) {
    throw new RangeError("Tổng tiền vượt giới hạn số nguyên an toàn");
  }

  // This example rounds once on the order subtotal.
  const discountCents = Math.round(subtotalCents * discountBps / 10_000);

  return {
    subtotalCents,
    discountCents,
    totalCents: subtotalCents - discountCents
  };
}

// Modify the order by creating a new record.
function withAddedLine(order: Order, line: OrderLine): Order {
  return { ...order, lines: [...order.lines, { ...line }] };
}

const raw: unknown = {
  id: "DH-1042",
  lines: [
    { sku: "BOOK", quantity: 2, unitPriceCents: 12500 },
    { sku: "PEN", quantity: 3, unitPriceCents: 2500 }
  ]
};

const order = parseOrder(raw);
const firstQuote = quoteOrder(order, 1000);
// { subtotalCents: 32500, discountCents: 3250, totalCents: 29250 }

const updatedOrder = withAddedLine(order, {
  sku: "ERASER", quantity: 1, unitPriceCents: 3500
});
const nextQuote = quoteOrder(updatedOrder, 1000);
// { subtotalCents: 36000, discountCents: 3600, totalCents: 32400 }

// firstQuote and order still retain their original values.
```

There are four characteristics to observe:

1. **The model is meaningful data.** `Order`, `OrderLine`, and `Quote` describe the information to be exchanged; it is not mandatory to have an object bundling both data and all behaviors.
2. **Validate before processing.** `parseOrder` accepts type `unknown`, verifies the basic conditions, and creates a new record. TypeScript only checks types at compile time; a JSON value from the network still requires validation **at runtime**.
3. **Computation is separated from I/O.** Given the same `order` and `discountBps`, `quoteOrder` returns the same result, does not overwrite its inputs, and sends no network requests. This is a pure function that is easy to test.
4. **Changes are represented explicitly.** `withAddedLine` returns a new state; the caller can compare the old order and the new order, or undo by keeping the previous version.

**Limitations to understand accurately:** `Readonly` and `ReadonlyArray` primarily protect at the TypeScript type level; they do not automatically freeze data in JavaScript at runtime. `withAddedLine` assumes the new line item is already valid from the calling layer; external inputs must go through validation. The example uses `number` and order-level rounding for ease of learning; a real payment system needs currency policies, value bounds, rounding rules, overflow handling, and potentially big integers or an exact decimal library.

### 4.1. Does This Approach Eliminate Object-Oriented Programming?

No. A good object-oriented design can also guarantee immutability, use value objects, restrict side effects, and keep methods easy to test. The difference is the **starting point**: when prioritizing data, we proactively ask what fields an operation needs and what result it produces before deciding whether to package them into a class, module, or function.

For example, a database connection object needs to manage resources and lifecycle; using a class can make sense. By contrast, a quote calculation is a transformation over data; expressing it as a pure function often makes responsibilities easier to see. Both approaches can coexist within the same application.

## 5. Data Contracts and Mutable State

### Data Contracts: More Than Type Declarations

A **data contract** describes the conditions agreed upon by the producer and consumer of data. At a minimum, it should specify:

- **Structure and types:** required fields, optional fields, lists, enums.
- **Invariants and semantics:** value bounds, units, relationships between fields, duplication rules.
- **Error rules:** reject the record, return an error message, or apply permitted normalization.
- **Ownership and versioning:** who creates/modifies the data, how schemas evolve, and how compatibility is maintained.
- **Trust boundaries:** whether data from an API, file, queue, or database needs to be re-validated.

For instance, `quantity: number` is not meaningful enough. `quantity` must be a **positive integer**, `unitPriceCents` must be **non-negative**, and monetary amounts must share a consistent unit. A syntactically valid record can still violate business rules, such as ordering a discontinued product; such rules require additional data or validation checks.

**Practical rule:** validate strictly at ingestion boundaries; afterward, internal functions can rely on the established types and invariants. When data crosses a new trust boundary, consider re-validating.

### Reducing Shared Mutable State Without Rejecting Every Assignment

If multiple components share ownership of an object and mutate it over time, the outcome can depend on **call order**. When a bug appears, readers must trace back who modified which field. One way to reduce complexity is to express change as:

```text
oldState + command -> newState
```

For example, "current order" is an input value; "add line item" produces a new value. **Persisting the new version** to the database is still a side effect, but it lives in a clearly designated step.

Immutability is not free: copying a large array on every update can cost memory and time. For large datasets or frequent updates, you can use structural sharing, batch updates, or **allow mutation within a clearly owned scope**. What must be avoided most is implicit, hard-to-control state mutation.

### Separating Computation from External Side Effects

Example business flow:

```text
HTTP request
  -> parse/validate
  -> calculateQuote(order, rule)
  -> persistQuote(quote)      // write to database
  -> publishQuoteEvent(...)   // emit event
  -> HTTP response
```

`calculateQuote` can be tested solely with input data and expected output. Steps that write data, call the network, or publish events need additional testing for I/O errors, consistency, idempotency, and retryability. Separating them clarifies **failure modes** and **error handling**.

## 6. When Data-Centric Thinking Leads to Memory Design

At the business level, the main question is *what the data represents*. At the performance level, we must also ask *which data the computation reads, and in what order*.

Suppose a simulation has one million particles. Each particle has coordinates `x, y` and velocities `vx, vy`. On each frame, the program updates:

\[
x_{\mathrm{new}} = x_{\mathrm{old}} + v_x \Delta t,\qquad
y_{\mathrm{new}} = y_{\mathrm{old}} + v_y \Delta t.
\]

### 6.1. Array of Structures (AoS) and Structure of Arrays (SoA)

**AoS — array of records** (illustrated by logical structure):

```text
[
  {x: 1, y: 2, vx: 0.1, vy: 0.2},
  {x: 3, y: 4, vx: 0.2, vy: 0.1},
  {x: 5, y: 6, vx: 0.0, vy: 0.3}
]
```

**SoA — a group of arrays by field**:

```text
x:  [1,   3,   5  ]
y:  [2,   4,   6  ]
vx: [0.1, 0.2, 0.0]
vy: [0.2, 0.1, 0.3]
```

A visual view:

```mermaid
flowchart TB
    subgraph A["AoS: per entity"]
      direction LR
      A1["Particle 1<br/>x y vx vy"] --- A2["Particle 2<br/>x y vx vy"] --- A3["Particle 3<br/>x y vx vy"]
    end
    subgraph B["SoA: per attribute"]
      direction TB
      B1["x: x1 x2 x3 …"]
      B2["y: y1 y2 y3 …"]
      B3["vx: vx1 vx2 vx3 …"]
      B4["vy: vy1 vy2 vy3 …"]
    end
```

| Characteristic | AoS | SoA |
|---|---|---|
| Logical organization | Attributes of one entity reside in the same record | Values of the same attribute reside in one array |
| Well-suited for | Reading many fields of each individual entity | Scanning a few fields across very many entities |
| Potential advantages | Intuitive, convenient for per-entity processing | Enables sequential access, better cache/bandwidth utilization in certain workloads |
| Costs and trade-offs | Scanning one field may pull in unneeded data | Managing multiple arrays, index synchronization, can be awkward for per-entity operations |

In JavaScript, **an array of objects does not necessarily lie contiguously in memory like an array of structs in C/C++**. Therefore, the AoS diagram above only illustrates logical organization; actual performance depends on the engine and data types. By contrast, `Float32Array` provides contiguous numeric storage, better suited when you want control over columnar layout.

### 6.2. Example: Columnar Update Using Typed Arrays

```typescript
type ParticleColumns = {
  x: Float32Array;
  y: Float32Array;
  vx: Float32Array;
  vy: Float32Array;
};

function advanceParticles(data: ParticleColumns, dt: number): void {
  const n = data.x.length;
  if (data.y.length !== n ||
      data.vx.length !== n ||
      data.vy.length !== n) {
    throw new Error("Các cột phải có cùng số phần tử");
  }

  for (let i = 0; i < n; i++) {
    data.x[i] += data.vx[i] * dt;
    data.y[i] += data.vy[i] * dt;
  }
}

const particles: ParticleColumns = {
  x: new Float32Array([1, 3]),
  y: new Float32Array([2, 4]),
  vx: new Float32Array([0.5, 1]),
  vy: new Float32Array([0, -0.5])
};

advanceParticles(particles, 2);
// x = [2, 5]; y = [2, 3]
```

The function intentionally **mutates in place** to avoid creating many copies every frame. This does not contradict the goal of reducing hard-to-control mutable state: the arrays have a clear owner, the update algorithm is centralized in one system, and arbitrary objects are not expected to modify them on their own.

Note that `Float32Array` has 32-bit floating-point precision; arithmetic may incur rounding. This representation should not be used for exact monetary calculations. SoA is also **not automatically faster** in every program: memory allocation, access overhead, runtime optimizations, and the fraction of data actually read all affect the outcome.

### 6.3. Data Locality, Batch Processing, ECS, and SIMD

**Data locality**: CPUs and memory subsystems generally perform better when accessing nearby memory regions, especially when loops iterate sequentially. If an operation only needs `x` and `vx`, reading these two columns contiguously can be more effective than traversing many objects packed with unused fields. Locality applies to both space (nearby addresses) and time (data reused soon).

**Batch processing**: grouping many elements together and applying the same transformation. Instead of each entity invoking its own handler with repeated dispatch overhead, the program iterates over a dataset in a loop. This can reduce dispatch overhead and make memory access patterns easier to analyze.

**Entity–Component–System (ECS)**: an architectural pattern common in games and simulations, consisting of:

- **Entity:** an identifier for an entity.
- **Component:** structured data, such as `Position`, `Velocity`, `Health`.
- **System:** operations running over entities that possess the matching components.

For instance, `MovementSystem` selects entities having both `Position` and `Velocity` and updates position from velocity. Data can be grouped by component or by entity archetype for efficient iteration. ECS is **not synonymous** with requiring every component to use columnar arrays, and using ECS does not guarantee performance gains: storage layout, queries, adding/removing components, and access patterns all matter.

**SIMD (Single Instruction, Multiple Data)**: a single instruction processing multiple independent data elements at once, typically via CPU vector registers or related mechanisms. Contiguous data structures and repetitive arithmetic can facilitate vectorization, but **SIMD does not appear automatically just from using SoA**. Whether it is leveraged depends on the language, compiler, runtime, hardware, and specific implementation.

These techniques focus on the **path of data through memory and computation**. They are most valuable when data volume is substantial and measurements show that CPU, cache, or memory bandwidth is the bottleneck.

## 7. Combining Understandability with Performance: Two Different Scopes

A system can apply **mostly immutable data at business boundaries** and **controlled in-place updates in performance-critical loops**.

| Scope | Usually Appropriate Priorities | Examples |
|---|---|---|
| API and business data | Clear contracts, input validation, observable changes | `parseOrder`, `quoteOrder` |
| Stream processing, ETL, analytics | Verifiable transformations, batch processing, reducing unnecessary copies | Filtering and aggregating one million transactions |
| Games, simulations, numerical computing | Planned memory access, minimal allocations, owned mutation | `advanceParticles` |
| Integration and persistence | Isolating I/O, errors, transactions, and write ownership | Persisting quotes, publishing events |

There is no rule that "all data must be immutable" or "everything must be SoA." Choose a solution based on **correctness requirements, memory limits, speed, and maintenance complexity**. If performance is the reason for changing layout, measure on a realistic workload.

## 8. Workflow for Designing a Feature

1. **List the data and its lifecycle.** Where does the data come from, who owns it, who consumes it, when does it change, and when does it expire?
2. **Define the model and invariants.** Choose clear field names, standardize units, and define valid states.
3. **Establish trust boundaries.** Validate, normalize, and strip disallowed fields at the input; handle errors transparently.
4. **Separate transformations from side effects.** Identify computations that can be written as functions taking data and returning results; move DB writes/network calls to dedicated boundaries.
5. **Decide on mutability rules.** Use immutable data where ease of reasoning matters; allow in-place updates within clearly owned scopes when beneficial.
6. **Observe access patterns.** For compute-heavy parts, examine which fields are read together, data scale, memory allocations, and iteration patterns.
7. **Measure before changing structure.** Use representative benchmarks and profilers before switching from AoS to SoA, adopting ECS, or optimizing for vectorization. Re-measure after changes and verify correctness.

### When Should You Lean Strongly into This Approach?

This approach is particularly useful for systems ingesting data from multiple sources, multi-step business workflows, batch analytics problems, games/simulations, or services requiring reproducible test outcomes. Benefits can include **an understandable model**, **consistent data exchange**, **fewer shared-state bugs**, or **better performance** in measured hot spots.

### Common Trade-Offs

- **Excessive copying:** continuously creating new records and arrays can cost CPU and memory.
- **Overly "open" models:** lacking validation layers and ownership can allow invalid modifications to data.
- **SoA complexity:** columns must stay index-aligned and be added/removed consistently; per-entity operations can become awkward.
- **ECS beyond actual needs:** the cost of designing queries and component lifecycles can outweigh benefits for small projects.
- **Premature optimization:** complex data layouts based solely on guesswork easily hurt maintainability without improving performance.

Data-centric thinking is a **way of asking questions and making decisions**, not a checklist of techniques you are forced to use all at once.

## 9. Self-Check Exercises

**Scenario A — E-commerce application:** A single function directly mutates a shopping cart, calculates discounts, writes to the database, and sends an email. Propose steps to separate: receiving input, validating, computing, updating state, and performing I/O. Indicate which step can be a pure function and which steps require external error handling.

**Scenario B — Log analysis:** You have ten million records, each with 30 fields, but your calculation only needs `timestamp` and `durationMs`. What advantages could reading only those two columns contiguously provide? What conversion or memory costs must be considered?

**Scenario C — Simulation:** A system needs to update the positions of hundreds of thousands of entities every frame. What should you measure before deciding to use SoA/ECS/SIMD? Consider update time, allocation count, access patterns, and numerical accuracy.

**Reference Hints:**

- For A, subtotal/discount calculation should take a valid order and return a quote; persisting data, calling external services, and sending notifications are side-effect boundaries requiring separate error handling.
- For B, reading fewer fields and accessing sequentially can reduce the amount of data loaded; you must account for the cost of building columns, data conversion, extra memory, and actual query characteristics.
- For C, measure before and after on representative data, check numerical results, frame times, and component-management overhead; do not conclude one architecture is faster based purely on a technique's name.

## 10. Key Takeaways

- **Start from data:** accurately describe structure, units, invariants, lifecycle, and usage patterns.
- **Make the processing flow explicit:** validate input, transform data, and isolate external side effects.
- **Control mutation:** favor transparent changes; in-place updates remain valid within clearly owned boundaries.
- **Design for access patterns:** locality, SoA, batching, ECS, and SIMD are conditional choices that must be backed by measurements.
- **Balance goals:** correctness, readability, and performance can be optimized at different layers of the same system.

The core mindset is: **understand the data first, design the transformations next, and optimize storage/access layout only when there is a concrete technical reason**.
