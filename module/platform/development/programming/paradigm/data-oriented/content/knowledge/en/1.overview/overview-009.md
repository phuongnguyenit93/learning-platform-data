# Benefits, Costs, Limits of Applicability, and Learning Progression

## 1. Goal and Scope

**Data Oriented Programming (DOP)** places data at the center of design: explicitly describing data and its contracts, separating processing from storage structures where possible, and controlling state mutations. For performance-sensitive systems, the data-oriented perspective extends into **in-memory data layout**, access locality, batch processing, Entity Component System (ECS), and SIMD.

This lesson helps you:

1. Identify verifiable benefits of the data-oriented approach.
2. Anticipate costs of design, migration, operation, and memory optimization.
3. Know when to adopt fully, adopt partially, or hold off.
4. Build a learning sequence from correctness and data contracts to measurement-driven performance optimization.

Within the `DATA_ORIENTED_PROGRAMMING` module, distinguish two focuses often grouped under "data-oriented":

| Focus | Design Question | Common Techniques | Success Criteria |
|---|---|---|---|
| **DOP at the modeling and business level** | What shape does data have, which transformations are allowed, and where does state change? | Explicit contracts/schemas, data-processing functions, simple data representations, limiting mutation, isolating I/O | Understandable, easy to test, easy to verify and evolve |
| **Data-Oriented Design at execution level (DOD)** | Which fields does the system read/write, in what order, and how frequently? | Array of Structures (AoS), Structure of Arrays (SoA), cache locality, ECS, batch processing, SIMD | Latency, throughput, memory, and hardware cost improved by measurement |

Both focuses complement each other yet are **not synonymous**. A pure business function can operate on ordinary records without SoA; conversely, a high-performance SoA loop can use controlled in-place updates rather than full immutability. Correctness and data contracts must always be established before optimizing representation.

## 2. Why Should Data Be the Starting Point?

When behavior is scattered across many objects holding hidden state, answering "which input data produced this result?" may require tracing numerous calls and side effects. The data-oriented approach brings key elements to the surface:

```text
Input (data + contract)
           |
           v
   Validate conditions
           |
           v
 Transform / calculate
           |
           v
Output (data + contract)
           |
           v
  I/O and state storage
```

This is a **mental organization model**, not a rule that every handler must have exactly five steps. For instance, in an ordering system, a total-calculation function can take order data and return an amount, while fetching the order from the database and saving the result sit at separate boundaries.

### Example: Confirming an Order via Explicit Transformations

```typescript
type Item = Readonly<{
  sku: string;
  quantity: number;
  unitPriceCents: number;
}>;

type Order = Readonly<{
  id: string;
  version: number;
  status: "draft" | "confirmed";
  items: readonly Item[];
}>;

// Pure calculation: same valid input -> same output.
function totalCents(order: Order): number {
  return order.items.reduce(
    (sum, item) => sum + item.quantity * item.unitPriceCents,
    0
  );
}

// Returns a new value; does not mutate the received order.
function confirm(order: Order): Order {
  if (order.status !== "draft") {
    throw new Error("Đơn hàng không ở trạng thái nháp");
  }
  return {
    ...order,
    status: "confirmed",
    version: order.version + 1,
  };
}

interface OrderRepository {
  get(id: string): Promise<Order>;
  saveIfVersionMatches(
    next: Order,
    expectedVersion: number
  ): Promise<void>;
}

// I/O is centralized at the application boundary.
async function confirmAndSave(
  id: string,
  repository: OrderRepository
): Promise<number> {
  const current = await repository.get(id);
  const next = confirm(current);
  await repository.saveIfVersionMatches(next, current.version);
  return totalCents(next);
}
```

`totalCents` and `confirm` can be tested independently with fixed inputs without starting a database. `saveIfVersionMatches` must perform the version check and update **atomically** to prevent overwrites when two tasks confirm the same order concurrently. Concurrency control comes from proper storage protocols, not automatically from using immutable data.

The example is simplified to illustrate boundaries. In production, inputs must be validated: quantity is a positive integer, unit price and totals are represented accurately in the smallest unit (e.g., cents), version is valid, and totals do not exceed JavaScript's safe integer limit. `Readonly` in TypeScript checks primarily at **compile time**, not automatically freezing every object at runtime.

## 3. Benefits and the Conditions Required for Them to Appear

| Benefit | Mechanism Creating the Benefit | Observable Evidence |
|---|---|---|
| **Understandability and traceability** | Inputs, outputs, transformation rules, and side effects are explicit | Others can locate data validation and state persistence without tracing many objects |
| **Testability** | Processing functions have minimal environment coupling; same inputs give same outputs | Unit tests need no network, real clock, or database; edge cases are easy to construct |
| **Control over state mutation** | Favors producing new values or isolating mutation regions at clear boundaries | Fewer bugs where one function accidentally mutates data used by another |
| **Ease of exchange and integration** | Data has clear contracts, easy serialization, selective logging, and API transport | Readable contracts with validation and versioning strategies |
| **Transformation reuse** | Business rules depend on public data shapes rather than class-private state | Logic reused across APIs, batch jobs, and test harnesses |
| **Favorable for controlled parallelism** | Independent transformations can be partitioned with little shared write state | Tasks do not contend on the same records; combined outcomes stay accurate |
| **Performance optimization potential** | Frequently used fields placed close together; less scattered access and bulk processing | Measured improvements in throughput/latency or reduced cache misses, allocations, memory |

**Benefits are conditional consequences.** For example, dumping every attribute into a schemaless key–value map may cut class count yet increase data bugs. Likewise, switching from AoS to SoA is not automatically faster: if every operation needs all attributes of a record, AoS may perform better.

### Three Different Perspectives When Evaluating

- **Correctness:** do transformations preserve business invariants? Do contracts catch invalid data at boundaries?
- **Maintainability:** do requirement changes force edits across many parts of the system? Do tests stay simple?
- **Performance:** on representative datasets and hardware, do CPU time, allocation count, memory footprint, and real latency improve?

Do not let one metric stand in for all three. Easily testable code is not necessarily faster; code that wins a microbenchmark does not necessarily reduce end-to-end system latency.

## 4. Costs and Trade-Offs to Anticipate

### 4.1. Cost of Data Representation and Contracts

Data types, schemas, boundary validation, and versioning policies add upfront work. When a field's semantics change, you must audit legacy readers/writers, backward-compatibility rules, and long-lived stored records. Yet this also surfaces integration costs that are otherwise hidden in code.

Using overly generic representations like `Record<string, unknown>` everywhere makes initial edits seem fast, only to lose type hints and push errors to runtime. Choose structures that are both simple **and** sufficiently strict: use dedicated types/schemas at critical boundaries, and dynamic maps only where data is genuinely flexible.

### 4.2. Cost of Copying and Lifecycle Management

If every transformation copies an entire dataset of `n` elements, memory and time overhead can grow at `O(n)` per copy. Under repeated execution, allocations and garbage-collection pressure can become substantial. Mitigations include:

- Copy only what changed; use structural sharing or persistent data structures when appropriate.
- Batch transformations to avoid allocating many short-lived intermediate objects on hot paths.
- Allow in-place update regions with clearly defined ownership when profiling proves it necessary.

**Limiting mutation** is a complexity-management tool, not a mandate to blindly copy every element.

### 4.3. Cost of Optimizing Memory Layout

Moving from general-purpose objects to columnar arrays, contiguous buffers, or ECS typically requires:

- Redesigning how elements are added, deleted, searched, and linked; managing stable indices or identifiers.
- Writing conversion layers at inputs/outputs; handling sparse data, optional fields, and versioning.
- Keeping arrays synchronized; ensuring all columns correspond to the exact same entity.
- Extra debugging effort because data is no longer inspected as a single self-contained object.

These costs are usually worthwhile only when the code processes enough data and runs frequently enough.

### 4.4. Organizational and Migration Costs

Teams must align on data naming conventions, inter-module contracts, state ownership rules, and performance measurement methods. Rewriting an entire working system risks regressions, storage migrations, and running two coexisting models. A practical strategy is migrating **one well-bounded data flow**, testing, and measuring before expanding.

| Cost/Risk | Common Situation | Mitigation |
|---|---|---|
| Conversion boilerplate across layers | API, domain, and storage models share nearly identical semantics | Convert only at boundaries where contracts truly differ; avoid pointless duplicate DTOs |
| Large copies and allocations | High-frequency immutable transforms on large datasets | Structural sharing, batching, bounded mutation regions |
| Column index drift | SoA/ECS adds, deletes, or sorts out of sync | Encapsulate operations behind a consistent API; assert index and length invariants |
| Version compatibility headaches | Long-lived events, APIs, or stored records change schema | Validation, versioning, migrations, legacy-data tests |
| Optimizing the wrong bottleneck | Tuning CPU layout while latency is dominated by network or DB | Profile the system first, re-measure after each change |
| Unreadable premature abstraction | Generic processing layers or ECS for a small problem | Start with concrete structures and functions; generalize only upon repeated need |

## 5. Limits of Applicability: Picking the Right Parts of the Approach

### 5.1. Well-Suited Situations

**Business-level DOP** shines when data crosses multiple boundaries—APIs, queues, storage engines, batch jobs—or when transformation rules need isolated testing. Examples: order validation, pricing, config file processing, data normalization, event handling, and state synchronization.

**Memory-level DOD** merits consideration when a system repeatedly scans large datasets accessing a regular subset of fields—such as simulations, graphics, game engines, signal processing, columnar analytics, or high-throughput stream processors. Results depend on workload characteristics, language, runtime, and hardware.

### 5.2. Situations Calling for Selective Adoption

| Context | Priority Direction | Why |
|---|---|---|
| Small CRUD service, simple logic | Clear types and validation; modest I/O separation | Maintainability matters more than elaborate architecture |
| Service bound by DB queries or network latency | Reduce query count, tune indexes, caching, protocols | Rearranging RAM layout may barely affect end-to-end time |
| UI with rich events and interactive state | Explicit state updates; apply immutability where it adds value | Stateful objects or framework reactivity may still be needed |
| Real-time processor, strict allocation limits | Control memory lifecycle, ownership, and mutation regions | Frequent immutable copies can raise jitter or latency |
| Simulating hundreds of thousands of entities updated together | Profile, then test SoA, batching, or ECS if component queries fit | Data is processed by attribute groups rather than isolated objects |
| Sparse data, complex links, per-record updates | Compare maps, indexes, graphs, AoS, or hybrids | Pure SoA can make random access and relation updates expensive |

There is no need to replace every class with data records or force every system into ECS. Objects can continue representing resources, devices, connections, and complex-lifecycle boundaries. Immutable data and deliberate mutable buffers can coexist if ownership contracts are explicit.

### 5.3. Critical Technical Boundaries

1. **Immutability does not automatically solve distributed contention.** Two processes can derive two valid values from the same old version. You still need transactions, compare-and-swap, locks, or conflict protocols depending on the case.
2. **Schemas do not replace runtime validation.** Static types, JSON payloads, legacy records, and external messages carry different trust levels.
3. **Memory locality does not guarantee speedups.** Cache behavior, access strides, alignment, vectorization, and compiler/runtime optimizations all influence outcomes.
4. **SIMD and parallelism are conditional.** They require suitable data, low inter-element dependency, and coordination overhead smaller than the work saved.
5. **ECS is an architecture with overhead.** It pays off when many entities share uniform component sets and systems; it is not automatically better than object models.
6. **Simplicity is contextual.** A layout ideal for columnar computation can be awkward for an API reading full records; different layers may need different representations.

## 6. From Data Model to Memory Layout

Consider updating positions of many elements from velocity. Two common representations:

**Array of Structures (AoS):** each element keeps its fields logically together.

```typescript
type Particle = { x: number; y: number; vx: number; vy: number };
const particles: Particle[] = [
  { x: 0, y: 0, vx: 1, vy: 2 },
  { x: 5, y: 4, vx: -1, vy: 0 },
];

for (const p of particles) {
  p.x += p.vx;
  p.y += p.vy;
}
```

**Structure of Arrays (SoA):** data is split into columns for the same set of elements.

```typescript
const x = new Float32Array([0, 5]);
const y = new Float32Array([0, 4]);
const vx = new Float32Array([1, -1]);
const vy = new Float32Array([2, 0]);

for (let i = 0; i < x.length; i++) {
  x[i] += vx[i];
  y[i] += vy[i];
}
```

With SoA, if you only process `x` and `vx`, the program can read two contiguous columns without loading unrelated fields; this **can** favor caching and vectorization. Yet SoA also adds the burden of preserving the "`i`-th element" relationship across arrays, and if an operation always needs all fields of each element, the difference may be small or reversed.

This example also highlights a key trade-off: updating arrays directly in place can be appropriate inside an isolated hot path. Outside that region, the system can still use validated inputs and explicit output APIs. In JavaScript/TypeScript, `Float32Array` has 32-bit precision, unlike regular `number`; verify numerical tolerances and precision requirements before changing representation.

### Where Do ECS, Batching, and SIMD Stand?

- **Batch processing:** grouping items undergoing the same operation, cutting function-call or context-switch overhead while favoring sequential access.
- **ECS:** separating entity identity, component data, and processing systems; useful when systems must quickly iterate over entities possessing specific component combinations.
- **SIMD:** executing one operation across multiple elements per instruction at the machine level; depends on tooling, data, and actual vectorizability.

A sensible sequence is **identify operations → measure bottlenecks → choose layout → batch process → evaluate ECS/SIMD**. You do not need to learn or apply all of them at once.

## 7. Learning Progression

The learning journey should move from **correct data models** to **measurement**, and only then to hardware-oriented layout optimizations. Each stage has a concrete deliverable to verify progress.

| Stage | Core Topic | Practice Exercise and Passing Signal |
|---|---|---|
| **1. Identify data and state** | Distinguish input data, stored state, processing, and side effects | Diagram a feature's data flow; pinpoint where DB, file, and network I/O occur |
| **2. Design contracts** | Data structures, constraints, missing values, errors, schemas, boundary validation | Define `Order`/`Item`; write test cases for negative quantities, invalid statuses, missing fields |
| **3. Separate data from processing** | Pure functions, explicit inputs/outputs, reducing reliance on globals | Extract total calculation and order confirmation from I/O classes; test in isolation |
| **4. Manage state changes** | Immutable values, selective copying, ownership, controlled mutation regions | Prove functions do not mutate inputs; mark where in-place updates are justified |
| **5. Data crossing boundaries** | Serialization, APIs, persistence, schema evolution, versioning, backward compatibility | Read legacy-version data, convert to the new format, and verify outputs |
| **6. Transformations on datasets** | Map, filter, reduce, queries, batch processing; complexity evaluation | Build a transformation pipeline with tests and baseline time/memory metrics |
| **7. Understand execution models** | Cache, locality, allocations, GC, AoS/SoA, contiguous data types | Compare two layouts on equivalent workloads; record results with context |
| **8. Conditional advanced techniques** | ECS, SIMD, concurrency, data partitioning; measuring and weighing trade-offs | Pick a measured bottleneck, prototype optimization, and verify correctness afterward |

These stages are a **priority order**, not rigid prerequisites before starting any project. For example, a game engine developer may study memory layout earlier, while still needing solid grounding in data meaning, correctness, and measurement methodology.

### Three Progressive Practice Exercises

**Exercise A — Isolate business logic:** build a function taking a shopping cart and a discount policy that returns pricing totals without touching the DB. Write tests for empty carts, invalid quantities, rounding rules, and consistent results across calls. **Passing:** inputs/outputs and business invariants are clearly expressed.

**Exercise B — Schema evolution:** suppose v1 records have only `totalCents`, while v2 splits `subtotalCents` and `discountCents`. Design a legacy reader, valid default rules, v2 writer, and compatibility tests. **Passing:** legacy data still reads accurately without losing business meaning.

**Exercise C — Measure memory layout:** update positions of a large set of elements using both AoS and SoA approaches. Use identical inputs and algorithms, check numerical error, and run multiple iterations after warm-up. Record at least latency, throughput, allocations/memory; also test reading a single field versus all fields. **Passing:** conclusions cite the measured workload and metrics—including keeping AoS if SoA performs no better.

## 8. Decision Process for Real Projects

Before each architectural change, answer in order:

1. **What is the real problem?** Hard to test, fragile business changes, hard-to-trace state, or insufficient processing speed?
2. **Where are the data and invariants?** Which values must be valid; who owns write rights; what I/O or concurrency exists?
3. **What is the smallest intervention?** Can you start with one pure function, one boundary schema, one batch job, or one isolated hot loop?
4. **What are the acceptance criteria?** E.g., regression count, test-writing effort, p95 latency, throughput, allocation count, or peak memory. Establish a baseline before changing code.
5. **Are the trade-offs acceptable?** Compare added complexity, conversion costs, readability, accuracy, and new measurements.

If the goal is **maintainability**, prioritize clear contracts and processing boundaries. If the goal is **performance**, measure whether CPU, memory, I/O, or synchronization dominates cost; adopt layout changes, batching, or SIMD only with supporting evidence. In both cases, roll out incrementally and keep a behavioral test suite to compare before and after.

### How to Measure Without Fooling Yourself

- Use data representative of production scale, distribution, and access patterns; results on 100 items rarely predict one million items.
- Compare options producing the **same outputs**; check floating-point error when switching from `number` to `Float32Array`.
- Avoid counting test-data generation cost in one approach's timing while excluding it from the other.
- Measure across multiple runs, inspect distributions and runtime warm-up; record hardware, runtime, inputs, and methodology.
- Evaluate **end-to-end**: a faster loop helps little if total time is spent waiting on network or database I/O.

## 9. Common Misconceptions

| Common Claim | More Accurate Understanding |
|---|---|
| "DOP means never using classes." | The focus is transparent data representation and processing. Classes remain useful for boundaries, resources, and specific lifecycles. |
| "All data must be immutable." | Immutability reduces shared-state bugs; controlled mutation may be needed for high-performance algorithms or constrained hardware. |
| "Using JSON/maps means we are data-oriented." | Data also needs contracts, validation rules, clear transformations, and evolution policies. |
| "SoA, ECS, or SIMD always speeds things up." | Effectiveness depends on workload, access patterns, runtime, and hardware; measure after verifying correctness. |
| "More data abstraction layers are always better." | A simple, well-named structure with a clear contract is usually easier to understand than excessive adapters and generics. |
| "Every module must convert at once." | Incremental adoption along specific data flows or measured bottlenecks is much easier to control. |

## 10. Self-Assessment Checklist

Before considering a part of a system effectively data-oriented, check:

- [ ] Data shapes, valid states, and transition rules are clearly documented.
- [ ] Untrusted data sources are validated at appropriate boundaries.
- [ ] Core calculation rules can be tested without requiring I/O startup.
- [ ] Who may modify data and when persistence happens are clearly defined.
- [ ] Write contention and data versioning have handling mechanisms if the domain requires them.
- [ ] Layout or processing changes are backed by clear rationale and relevant measurements.
- [ ] Realized benefits outweigh maintenance, integration, and conversion costs.

**Conclusion:** Data-oriented thinking first helps us **see contracts, transformation flows, and state mutation rights**. When performance matters, the same habit of observing data opens the door to choosing layouts, locality, batching, and SIMD. Learn and apply in sequence: **understand data → get correctness right → separate processing → control mutation → measure reality → target optimizations**.
