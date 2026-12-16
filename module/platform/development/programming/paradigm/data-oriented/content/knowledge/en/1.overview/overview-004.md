# Foundational Terminology: Model, Schema, Transformation, and Data Layout

> **Chapter:** Overview  
> **Scope:** Data Oriented Programming (DOP) — data-centric programming.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **data model**, **schema**, **data transformation**, and **data layout**.
2. Explain why clearly defining data shape and meaning reduces reliance on mutable state, separates processing from data, and clarifies contracts between components.
3. Design a testable pipeline of receive data → validate → normalize → transform → emit output.
4. Recognize when organizing data by records, columns, or components affects **memory locality**, **batch processing**, and SIMD.
5. Choose designs appropriately based on understandability, correctness, contract stability, and measured performance.

## 2. The Big Picture: Four Terms Answering Four Questions

In Data Oriented Programming, we describe data explicitly, build operations over that data, and restrict where state may be modified. When performance is a key requirement, we also examine how data resides in memory so the CPU can access it efficiently.

| Term | Core Question | Order Example |
|---|---|---|
| **Model** | **Which entities, concepts, and relationships** must the system represent? | An order has an order ID and line items; each line has a product SKU, quantity, and unit price. |
| **Schema** | What **shape, types, and constraints** must accepted data satisfy? | `quantity` is an integer of 1 or more; `orderId` is a non-empty string. |
| **Transformation** | From valid inputs, **how do we derive new data**? | Compute total item quantity and total order amount. |
| **Data layout** | **Where and in what order** is data organized and accessed in memory/storage? | Line items stored as individual records, or quantities and unit prices stored in two separate contiguous arrays. |

These four concepts are related but not interchangeable:

- **Model** reflects domain understanding. It answers "what exists" and "what has meaning."
- **Schema** concretizes a model's contract for an integration point or data version; it answers "what form is accepted."
- **Transformation** expresses computational behavior on data; it answers "how outputs are derived."
- **Layout** expresses physical organization or access structure; it answers "how the machine reads, writes, and moves data."

A single business model can have multiple schemas depending on context (API, events, database); a single schema can be stored in multiple layouts; a single transformation can keep its meaning intact while its physical implementation changes.

### 2.1. Two Commonly Confused Focuses

The phrase "data-centric" often appears in two related threads of discussion:

- **Data Oriented Programming (DOP)** emphasizes explicit data, clear contracts, observable data structures, independent transformations, and controlled state management.
- **Data-Oriented Design (DOD)** in systems optimization emphasizes shaping data around access patterns, memory locality, bandwidth limits, batch processing, and vectorization potential.

Both approaches can complement each other. However, **not every DOP program needs ECS, SIMD, or columnar storage**; nor does every memory optimization make a business model easier to understand. This lesson provides the vocabulary to evaluate both clarity and performance.

## 3. Data Model: Express Meaning Before Choosing Structures

A **data model** is the set of concepts, attributes, relationships, and rules a program uses to represent part of the real world or a problem domain. A model can be presented via diagrams, documentation, data types, or record structures.

Suppose a sales system needs to calculate an order's pre-discount subtotal. We define a minimal model:

- An **order** has an `orderId` and at least one **line item**.
- Each line item has `sku` (product code), `quantity`, and `unitPriceVnd` (unit price in Vietnamese dong).
- `quantity` is a positive integer; `unitPriceVnd` is a non-negative integer.
- The pre-discount subtotal equals the sum of `quantity × unitPriceVnd` across all line items.

Example data:

```json
{
  "orderId": "DH-102",
  "lines": [
    { "sku": "BUT-01", "quantity": 2, "unitPriceVnd": 15000 },
    { "sku": "SO-02", "quantity": 1, "unitPriceVnd": 20000 }
  ]
}
```

From this model, total product count is `2 + 1 = 3`, and total amount is `2 × 15,000 + 1 × 20,000 = 50,000 VND`. Two distinct quantities have different meanings: **line count** is 2, while **total item count** is 3.

### 3.1. Three Layers to Distinguish

| Layer | Content | Example |
|---|---|---|
| **Conceptual model** | Business language, technology-agnostic | "An order has line items; each line has quantity and unit price." |
| **Logical model** | Fields, types, and relationships used in software | `Order { orderId, lines: OrderLine[] }` |
| **Physical representation** | How data is stored and accessed in a concrete system | JSON over HTTP; relational tables; arrays of structs; contiguous columns. |

Do not inject details like "64-byte cache lines" into the business definition of an order. Conversely, do not assume the business diagram directly dictates the optimal structure for a compute loop.

### 3.2. Invariants Are Part of the Model

An **invariant** is a condition that must always hold true at a defined stage in the data pipeline. For example:

- After validation, `quantity` must be an integer greater than or equal to 1.
- After normalization, all unit prices share the same VND unit, without mixing USD or strings like `"15k"`.
- The total amount must not exceed the integer range that the chosen representation can store accurately.

You must state **from where an invariant takes effect**. Data just received over the network is not guaranteed valid; only data that has passed validation can be trusted by downstream transformations. Drawing this boundary avoids forcing every function to re-handle all malformed-data cases.

## 4. Schema: Turning Expectations into a Verifiable Contract

A **data schema** describes the structure and verifiable constraints of a dataset: field names, types, required fields, element counts, value domains, cross-field relationships, and sometimes versioning rules.

The following JSON Schema example applies to the sample order (based on draft 2020-12):

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": ["orderId", "lines"],
  "properties": {
    "orderId": { "type": "string", "minLength": 1 },
    "lines": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": ["sku", "quantity", "unitPriceVnd"],
        "properties": {
          "sku": { "type": "string", "minLength": 1 },
          "quantity": { "type": "integer", "minimum": 1 },
          "unitPriceVnd": { "type": "integer", "minimum": 0 }
        }
      }
    }
  }
}
```

The schema above states that `quantity` cannot be negative or `1.5`, and that each line must contain all three fields. However, it **does not explain all business semantics on its own**: it does not specify whether prices include tax, when unit prices are locked, who owns access to the data, or rounding rules when discounts apply. Those require supplementary contract documentation and business rules.

### 4.1. Static Types Do Not Equal Runtime Validation

In TypeScript, we can describe the same shape:

```ts
type OrderLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;

type Order = Readonly<{
  orderId: string;
  lines: ReadonlyArray<OrderLine>;
}>;
```

However:

- TypeScript's `number` includes floating-point numbers, `NaN`, and `Infinity`; the type **does not guarantee** the value is a non-negative integer.
- `Readonly` and `ReadonlyArray` prevent many accidental assignments during type checking, but **do not freeze data at runtime**.
- A value received from `JSON.parse`, an API, or a database still needs validation at the trust boundary; merely casting with `as Order` does not make it valid.

Therefore, the safe pipeline is **accept `unknown` → validate/decode against schema → return a value with clear invariants → only then invoke processing functions**. Either schema validation libraries or hand-written validators can serve this role; the choice depends on the environment and requirements.

### 4.2. Schemas Are Also Evolution Contracts

When changing a schema, distinguish:

- **Adding an optional field:** sometimes backward compatible if readers ignore unknown fields. With `additionalProperties: false`, readers using the old schema will reject the new field; a compatibility plan is needed.
- **Renaming fields or changing units:** typically requires mapping or data migration.
- **Tightening constraints:** can turn previously valid legacy data into invalid records.
- **Changing meaning without changing shape:** prone to silent bugs, such as switching `unitPriceVnd` from "tax-exclusive" to "tax-inclusive."

When communicating over APIs or events, publish contract versions, allowed defaults, and legacy conversion strategies. **Being able to parse the same structure does not guarantee two systems interpret it the same way.**

## 5. Data Transformation: Expressing Processing via Inputs and Outputs

A **transformation** is an operation that takes input data and produces output according to defined rules. Examples: filtering valid orders, normalizing product codes, computing totals, grouping by SKU, or converting record data into columnar form.

A **pure transformation** has two key properties:

1. Given the same inputs, it produces the same outputs under its stated assumptions.
2. It causes no observable side effects such as writing files, making network requests, or mutating objects outside the function.

TypeScript example, assuming `Order` has already been validated:

```ts
type OrderSummary = Readonly<{
  orderId: string;
  itemCount: number;
  totalVnd: number;
}>;

function summarizeOrder(order: Order): OrderSummary {
  const totals = order.lines.reduce(
    (acc, line) => {
      const amount = line.quantity * line.unitPriceVnd;
      const itemCount = acc.itemCount + line.quantity;
      const totalVnd = acc.totalVnd + amount;

      if (
        !Number.isSafeInteger(amount) ||
        !Number.isSafeInteger(itemCount) ||
        !Number.isSafeInteger(totalVnd)
      ) {
        throw new RangeError("Gia tri vuot gioi han so nguyen an toan");
      }

      return { itemCount, totalVnd };
    },
    { itemCount: 0, totalVnd: 0 }
  );

  return { orderId: order.orderId, ...totals };
}
```

With sample data:

```ts
const order: Order = {
  orderId: "DH-102",
  lines: [
    { sku: "BUT-01", quantity: 2, unitPriceVnd: 15000 },
    { sku: "SO-02", quantity: 1, unitPriceVnd: 20000 }
  ]
};

console.log(summarizeOrder(order));
// { orderId: "DH-102", itemCount: 3, totalVnd: 50000 }
```

Notable characteristics:

- The function receives all dependencies via parameters; it does not read a "current order" from global variables.
- The output is a new value; the function does not mutate `order` or its line items.
- The name `itemCount` distinguishes total units from line-item count.
- Checking `Number.isSafeInteger` prevents monetary totals from exceeding JavaScript `number`'s exact integer range. Input validation must still ensure `quantity` and `unitPriceVnd` are valid before calling.
- The snippet illustrates **pre-discount subtotal**; it does not yet represent tax, shipping fees, refunds, or other currency rules.

### 5.1. Pipelines Clarify Responsibilities

```mermaid
flowchart LR
    A["JSON / External Source"] --> B["Parse and Validate"]
    B --> C["Valid Model"]
    C --> D["Normalize"]
    D --> E["Transform / Compute"]
    E --> F["Result"]
    F --> G["Persist to Storage / Return API"]
```

Each stage has its own contract:

| Stage | Input | Output or Responsibility |
|---|---|---|
| Parse | JSON string | Untrusted value; may fail syntax parsing |
| Validate | Untrusted value | Object conforming to schema or diagnosable error |
| Normalize | Valid object | Canonical standardized values: codes, units, formats |
| Transform | Canonical value | Computed results, groupings, filters, or mappings |
| I/O | Result | Save, send, display; this is where side effects occur |

For example, an API expects `unitPriceVnd` as an integer, but a legacy feed sends the string `"15000"`. You should not silently treat them identically in every calculation. If business rules allow it, **convert explicitly during normalization**, document the rule, and keep downstream processing using a single representation.

### 5.2. Distinguish Purity from Immutability

- **Purity** describes the input–output relationship and side effects of a **function**.
- **Immutability** describes whether **a value can be modified after creation**.
- **Statelessness** describes whether **a component retains state across invocations**.

A system can have pure transformations alongside a layer that stores order state. Conversely, a function with no parameters that reads a global variable is impure even if it never modifies that variable. In high-performance systems, you can mutate an internal buffer in a controlled manner while preserving **explicit data interfaces and clear side-effect boundaries**.

## 6. Data Layout: From Logical Structure to Memory Access Behavior

**Data layout** refers to how values are arranged in memory or storage: whether fields of the same record sit next to each other or each field resides in its own region, alignment, element size, sequential ordering, and access pattern.

The order model above suits exchanging individual orders as JSON records. Now suppose a simulation must update the positions of millions of particles every frame. Each particle has `x`, `y`, `vx`, `vy` (coordinates and velocities). When iterating across all `x` and `vx` values, physical layout can noticeably impact performance.

### 6.1. AoS: Array of Structures

Illustrated with C structs to show physical layout:

```c
typedef struct {
    float x;
    float y;
    float vx;
    float vy;
} Particle;

Particle particles[1000];
```

A single particle's values generally sit adjacent in the `particles` array. With four 4-byte `float` fields and no padding, each record occupies 16 bytes. If operations regularly need **all four fields of a particle together**, this layout can be advantageous.

### 6.2. SoA: Structure of Arrays

```c
typedef struct {
    float x[1000];
    float y[1000];
    float vx[1000];
    float vy[1000];
} Particles;
```

All `x` values live in one contiguous array, and similarly for `y`, `vx`, and `vy`. When a loop reads only `x` and `vx`, the program can reduce the amount of unrelated field data brought into cache. SoA also commonly pairs well with batch loops and can help compilers vectorize, **though it does not automatically guarantee faster execution**.

In JavaScript/TypeScript, one way to write SoA with explicit contiguous numeric storage is using typed arrays:

```ts
const x = new Float32Array([0, 10, 20]);
const vx = new Float32Array([1, -2, 0.5]);

function advanceX(
  positions: Float32Array,
  velocities: Float32Array,
  deltaSeconds: number
): void {
  if (positions.length !== velocities.length) {
    throw new Error("Hai mang phai cung kich thuoc");
  }

  for (let i = 0; i < positions.length; i++) {
    positions[i] += velocities[i] * deltaSeconds;
  }
}

advanceX(x, vx, 2);
// x is approximately [2, 6, 21]
```

Here, `advanceX` **intentionally updates the `positions` array in place**. This is a reasonable example of controlled mutation inside a *hot loop* when buffer ownership and update timing are clearly defined. When preserving the old state is needed, you can use separate input/output buffers (*double buffering*) or allocate a new result array.

Note: an array of **plain JavaScript objects** looks like AoS syntactically, yet does not guarantee objects sit contiguously in memory like a C `struct` array. You should not infer physical memory layout directly from syntactic shape managed by a JavaScript engine.

### 6.3. Comparing by Access Pattern

| Layout | Idea | Best Suited When | Common Trade-Offs |
|---|---|---|---|
| **AoS** | Each element contains its related fields | Frequently processing all fields of each element | Reading only a few fields may load unused data |
| **SoA** | Each field lives in its own array | Scanning a subset of fields across many elements, vectorization | Accessing one "object" jumps across arrays; index management is more complex |
| **AoSoA** | Split data into small blocks; within each block, fields are arrays | Balancing per-block locality with vector processing | Indexing code, tail handling, and tuning block size add complexity |
| **Row / columnar in storage** | Group data by record vs. by attribute | Single-record transactions vs. analytical column scans | Write, compression, query, and update costs vary by engine |

**There is no universal optimal layout for every task.** Choose a layout based on actual operations: which fields are read, in what order, element count, update frequency, and data conversion cost.

### 6.4. Memory Locality

Two common forms:

- **Spatial locality:** the program reads nearby addresses. Scanning a contiguous array can leverage data blocks already fetched into cache.
- **Temporal locality:** the program reuses recent data; that data is likely still in cache.

CPUs typically transfer data between RAM and cache in chunks (*cache lines*) rather than fetching arbitrary individual fields. For example, cache lines are **commonly** 64 bytes on many modern processors, though this depends on architecture. If a loop needs only `x` from each 16-byte record, AoS interleaves unused `y`, `vx`, `vy` data; SoA can pack `x` values more densely. Final effectiveness still depends on cache behavior, compiler, particle count, data placement, and other operations.

**Data layout is an access-pattern decision**, not a rule that "SoA is always better than AoS."

## 7. How Do ECS, Batch Processing, and SIMD Relate to the Four Concepts?

### 7.1. ECS: Entity–Component–System

**ECS** is an organizational style widely used in simulations and games:

- **Entity:** identifier for an object in the simulation world, typically an ID.
- **Component:** a group of data representing one aspect, such as `Position`, `Velocity`, `Health`.
- **System:** processing logic operating over entities possessing the needed components, e.g., a movement system reading `Position` and `Velocity`.

Conceptual example:

```text
Entity 42
 ├─ Position { x: 10, y: 2 }
 └─ Velocity { vx: 3, vy: -1 }

MovementSystem:
  For each entity with Position and Velocity:
    position += velocity * deltaTime
```

In ECS, **components are data** and **systems are processing**. This separation makes processing flows explicit and allows implementations to store components in clusters or arrays for bulk iteration.

However, ECS is not synonymous with SoA: ECS has multiple storage strategies, such as *archetype*, *sparse set*, or hybrids. Costs of creating/destroying entities, adding/removing components, querying component sets, and linking data also impact performance. ECS is useful when the processing pattern genuinely fits that structure; a small CRUD app does not need ECS just to "follow DOP."

### 7.2. Batch Processing

Instead of repeating dispatch overhead per record, a program can group elements sharing the same rules and process them in one pass:

```text
Data for 100,000 particles
        |
        v
Filter particles needing update
        |
        v
Sequentially scan Position / Velocity arrays
        |
        v
Write results as a batch
```

Batch processing can reduce function call overhead, locking, data transfer, context switching, or I/O requests depending on the system. However, oversized batches can increase latency, consume excessive RAM, and complicate per-item error handling. **Batch size is a parameter to measure**, with no single universal number.

### 7.3. SIMD: Single Instruction, Multiple Data

**SIMD** is a mechanism where a single instruction operates on multiple homogeneous data elements in one step, such as adding multiple pairs of floats. Loops updating independent elements with uniform structure generally create favorable conditions for vectorization.

To leverage SIMD effectively, typically consider:

- Contiguous data, uniform format, and predictable access.
- Computations independent across elements or arranged to avoid hazardous dependencies.
- Branches and random access patterns not erasing most of the benefit.
- Capabilities of the CPU, compiler, runtime environment, and how code is compiled.

**SoA does not automatically generate SIMD**, and writing a `for` loop does not guarantee vectorization. You must inspect build output, profiling tools, and benchmarks. In JavaScript, typed arrays express uniform numeric data, yet actual optimization depends on the engine and platform.

## 8. End-to-End Example: One Meaning, Multiple Representations

Suppose a system must serve two needs simultaneously:

1. **Order API:** needs to send/receive individual orders, prioritizing clear contracts, readable data, and diagnosability.
2. **Aggregating millions of line items:** mainly scans `quantity` and `unitPriceVnd` to compute totals, prioritizing throughput and batch processing.

**The business model stays the same:** a line item has quantity and unit price, and line total equals the product of the two values.

At the API boundary, we use record-shaped JSON and the schema from Section 4. In the analytics stage, we can convert **a validated batch** into columnar form:

```text
Record-shaped source              Representation for an analytics batch

[{sku:"A", qty:2, price:15000},    quantity   = [2, 1, 4, ...]
 {sku:"B", qty:1, price:20000}, -> unitPrice = [15000, 20000, 9000, ...]
 {sku:"C", qty:4, price:9000}]
```

In the diagram above, `qty` and `price` are shorthand labels; the official API contract still uses `quantity` and `unitPriceVnd`. The total-amount transformation can be expressed as:

```text
totalVnd = sum(quantity[i] * unitPrice[i])  for all i in batch
```

With a columnar design, you must specify and verify that the two arrays have **equal length**, identical line ordering, and identical units. If converting to a narrower numeric representation, check for overflow and precision loss. Do not convert currency to `Float32Array` merely for speed: 32-bit floats cannot represent all large VND integers accurately. Use safe integers suited to the domain range, 64-bit integers, or an appropriate decimal representation.

The core lesson here is **separating semantic contracts from task-specific storage formats**: one model can be represented in multiple ways without altering business outcomes, provided invariants are preserved.

## 9. Common Mistakes and How to Spot Them

| Misconception | Consequence | Remedy |
|---|---|---|
| "Having `type Order` means API data is already valid." | Runtime data can still have wrong types, missing fields, or out-of-range values | Validate untrusted input against a schema; return trusted types only after validation |
| "The schema is the entire business model." | Fails to capture currency meaning, timing, rules, or complex relationships | Document semantics, invariants, and business rules alongside the schema |
| "Using `map` or `reduce` means DOP." | Functions can still read/write global state, depend on time, or perform I/O | Inspect inputs, outputs, side effects, and data ownership |
| "Immutable data means memory can never be mutated." | Unnecessary copying of huge arrays, rising allocations | Prefer clear interfaces; allow buffer updates inside owned scopes with defined lifecycles |
| "SoA or ECS is always faster." | Added complexity without improving the actual workload | Measure real access patterns; include conversion, query, and update costs |
| "Changing layout never affects correctness." | Index drift across arrays, dropped items, unit mismatches, overflow | Verify invariants during conversion; compare outputs of both representations on identical data |
| "SIMD is an algorithm." | Expecting speedups when work has dependencies or heavy branching | Distinguish algorithms, data representations, and hardware execution mechanisms |

## 10. Choosing a Design in Real Projects

Start by answering a sequence of questions:

1. **What is the meaning?** Define concepts, measurement units, relationships, and model invariants; align terminology with domain stakeholders.
2. **Where does data come from and who trusts it?** Publish schemas for APIs, files, events, or databases; validate at boundaries.
3. **How is data transformed?** Write functions taking explicit inputs and returning explicit values; isolate I/O and state sources from core calculations when feasible.
4. **How does the program access data?** Observe fields read, dataset size, loops, access frequency, and updates.
5. **Does current performance meet requirements?** Use representative datasets, measure time and allocations, profile CPU/cache when tools allow; optimize only real bottlenecks.
6. **Does changing layout increase cost elsewhere?** Account for AoS/SoA conversion cost, data synchronization, schema migration, indexing bugs, debugging difficulty, and long-term complexity.

Two pragmatic principles:

- **Design for correctness first:** a faster wrong calculation has no value. Establish clear contract boundaries and verify with tests that assert expected outputs.
- **Optimize for actual access patterns:** only move to SoA, AoSoA, ECS, or SIMD when backed by a concrete performance hypothesis and measurements; keep the business model readable at necessary boundaries.

### 10.1. Metrics to Evaluate Together

For high-volume transformations, besides execution time, consider memory allocations, cache utilization, high-percentile latency (when responsiveness matters), numerical stability, conversion overhead, and maintainability. Two implementations with the same `O(n)` algorithmic complexity can still differ substantially in constant factors due to layout, allocations, or access patterns.

## 11. Self-Check Exercises

**Exercise 1 — Classify the terminology.** Assign each of the following four statements to "model," "schema," "transformation," or "layout":

- (a) "Each sensor has an identifier and multiple time-stamped measurement records."
- (b) "Temperature values must be finite numbers, and timestamps must match the published format."
- (c) "Compute the average temperature of the remaining valid records."
- (d) "Store all temperatures in a contiguous typed array."

**Exercise 2 — Identify validation boundaries.** An API sends `{ "quantity": "2", "unitPriceVnd": 15000 }`. According to the schema in Section 4, is this payload valid? If you want to support numeric strings from a legacy version, where should that be handled?

**Exercise 3 — Invariants of columnar representation.** You convert 100,000 line items from a list of records into two arrays for quantities and unit prices. State at least three conditions that must be verified so the total calculation remains unchanged.

**Exercise 4 — Choosing a layout.** Task A renders full details of each particle (`x, y, vx, vy`). Task B scans one million particles to update only `x` using `vx`. Would AoS or SoA be worth considering for each task? What additional evidence is needed before claiming one is faster?

<details>
<summary>Answer Hints</summary>

- **Exercise 1:** (a) model; (b) schema; (c) transformation; (d) layout.
- **Exercise 2:** Not valid yet, because `quantity` is a string instead of an integer. If legacy format support is required, perform validated conversion at the ingestion boundary or an explicit normalization step; do not coerce implicitly inside every business function.
- **Exercise 3:** Both arrays have the same length; element indices correspond to the exact same line item; values and units are unchanged; all numbers stay within safe representation bounds; calculation/rounding rules remain identical.
- **Exercise 4:** AoS may be favorable for A, while SoA is worth testing for B. You need measurements with realistic volume, real CPU/runtime, update frequency, and conversion overhead.

</details>

## 12. Summary of Concepts and Terminology

- **Data model:** concepts, relationships, and meaning of data in a problem domain.
- **Schema:** contract defining structure, types, and constraints of data at a boundary.
- **Invariant:** condition that must hold true during a defined stage of the data lifecycle.
- **Transformation:** rule converting inputs into outputs; may be pure or have side effects.
- **Immutability:** not modifying values after creation; distinct from function purity.
- **Data layout:** arrangement of values in memory/storage tailored to specific access patterns.
- **AoS / SoA / AoSoA:** ways of grouping fields by record, by column, or by block.
- **Memory locality:** degree of nearby access in space or time.
- **ECS — Entity–Component–System:** separating identity, component data, and processing systems.
- **Batch processing:** processing multiple homogeneous items in a single pass.
- **SIMD — Single Instruction, Multiple Data:** an execution mechanism allowing one operation to act on multiple data elements simultaneously.

When reading or designing a data-oriented system, sequentially determine **what data means**, **what makes it valid**, **how it is transformed**, and **how it sits in memory**. Those four questions form the foundation for balancing understandable design, testability, and performance.
