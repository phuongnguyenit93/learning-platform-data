# Distinguishing Data-Oriented Programming from Data-Oriented Design

Within the **Overview** topic of **Data-Oriented Programming (DOP)**, the two terms *Data-Oriented Programming* and *Data-Oriented Design (DOD)* are easily used interchangeably. They share a common starting point: **putting data and how data is used at the center of design decisions**. However, the two terms typically direct attention to different questions:

- **Data-Oriented Programming:** How do we represent data clearly, control state changes, and organize transformations so a program is easy to understand, test, and extend?
- **Data-Oriented Design:** Where does data live in memory, in what pattern is it accessed, and how should it be reorganized for efficient processing on real hardware?

These are **two combinable perspectives**, not mutually exclusive schools of thought. A single system can apply DOP at business boundaries and DOD in large, performance-sensitive data-processing paths.

## 1. Data-Oriented Programming: Designing Programs Around Data

DOP emphasizes describing **what data is** and **which functions transform data**. Rather than attaching every behavior to objects with hidden state, you can use records, lists, maps, or plain data structures paired with separate processing functions.

Common principles in a DOP style focused on simplicity and maintainability:

1. **Separate data from processing code:** data can be read, passed, validated, and transformed without calling methods on itself.
2. **Represent data contracts explicitly:** define required fields, data types, validity rules, and compatibility rules at system boundaries. Contracts can be expressed with static types, schemas, or runtime checks.
3. **Limit shared mutable state:** favor transformations producing new results when that makes reasoning and testing easier. Not every part of a program has to be immutable.
4. **Use representations suited to the need:** general-purpose structures like records, lists, and maps make serialization and integration easy; specialized data types remain useful when enforcing invariants and domain semantics.

In some literature—notably Yehonathan Sharvit's approach—**DOP** is described more specifically through four principles: separating code from data, representing data with generic data structures, keeping data immutable, and separating data schema from data representation. Here, the term is used in a **broad sense of program organization**, since usage across the community is not completely uniform.

### Example: Updating an Entity's Position

```ts
type Position = Readonly<{ x: number; y: number }>;
type Velocity = Readonly<{ x: number; y: number }>;

type Actor = Readonly<{
  id: string;
  position: Position;
  velocity: Velocity;
}>;

function move(actor: Actor, deltaSeconds: number): Actor {
  return {
    ...actor,
    position: {
      x: actor.position.x + actor.velocity.x * deltaSeconds,
      y: actor.position.y + actor.velocity.y * deltaSeconds,
    },
  };
}

const actors: Actor[] = [
  { id: "a-1", position: { x: 10, y: 20 }, velocity: { x: 2, y: -1 } },
];
const nextActors = actors.map((actor) => move(actor, 0.016));
```

In the example above:

- **Data contracts** reside in the `Actor`, `Position`, and `Velocity` types.
- `move` takes input data and returns output data; the result does not depend on global state.
- Input records are not mutated; testing only needs sample inputs and expected outputs.
- `map` allocates a new array and `move` allocates new objects, so this style is **not inherently optimal for memory or speed** if updating millions of entities every frame.

The strength of this example is **transformation clarity**. It does not yet answer how `x`, `y`, and `velocity` are laid out in memory.

## 2. Data-Oriented Design: Designing Around Data Access Patterns

DOD starts from **workload volume and how the CPU accesses data**. This mindset is common in game engines, simulations, graphics, signal processing, real-time systems, and large-scale compute tasks.

Typical DOD questions are:

- Which fields does each loop actually read and write?
- Is data usually processed **one record at a time** or **in bulk across a few fields**?
- Are elements used together located near one another in memory to improve **locality** and cache efficiency?
- Can we reduce pointer indirection, allocations, garbage generation, and skip unneeded data?
- Can the work be split into uniform batches favorable to vectorization or **SIMD** (*Single Instruction, Multiple Data*)?

DOD is not tied to a single data structure. **Array of Structures (AoS)**, **Structure of Arrays (SoA)**, batch-packed chunks, and **Entity Component System (ECS)** are techniques that may fit depending on access patterns.

### How Do AoS and SoA Differ?

Suppose you need to update the positions of many entities:

```text
AoS (Array of Structures):
[
  { x, y, vx, vy, name, color },
  { x, y, vx, vy, name, color },
  { x, y, vx, vy, name, color },
  ...
]

SoA (Structure of Arrays):
x:     [x0,  x1,  x2,  ...]
y:     [y0,  y1,  y2,  ...]
vx:    [vx0, vx1, vx2, ...]
vy:    [vy0, vy1, vy2, ...]
name:  [...]
color: [...]
```

If the loop only needs `x`, `y`, `vx`, `vy`, an SoA layout can allow sequential reads of needed data while avoiding pulling in rarely used fields. Conversely, if tasks regularly need **all information about a single entity**, AoS or a hybrid layout may fit better. Real-world outcomes still depend on language, runtime, hardware, and data size.

### Example: Batch Update with Typed Arrays

```ts
type MotionBuffers = {
  x: Float32Array;
  y: Float32Array;
  vx: Float32Array;
  vy: Float32Array;
};

function advance(buffers: MotionBuffers, deltaSeconds: number): void {
  const { x, y, vx, vy } = buffers;
  if (x.length !== y.length || x.length !== vx.length || x.length !== vy.length) {
    throw new Error("Các mảng thành phần phải có cùng số phần tử");
  }

  for (let i = 0; i < x.length; i++) {
    x[i] += vx[i] * deltaSeconds;
    y[i] += vy[i] * deltaSeconds;
  }
}

const count = 100_000;
const motion: MotionBuffers = {
  x: new Float32Array(count),
  y: new Float32Array(count),
  vx: new Float32Array(count),
  vy: new Float32Array(count),
};

// After populating initial values in the arrays:
advance(motion, 0.016);
```

Here, numeric values for each component reside in contiguous arrays; the loop mutates pre-allocated buffers directly without allocating new objects per element. In return, the developer must ensure **the same index represents the same entity**, array lengths remain consistent, and buffer ownership rules are clear.

**Note:** this example uses `Float32Array` for data layout; it **does not prove JavaScript automatically executes SIMD**. Whether SIMD is actually used depends on the compiler/JIT, platform, and optimized machine code. Nor is SoA guaranteed to always outperform AoS; you must benchmark on the concrete workload.

## 3. Direct Comparison

| Aspect | Data-Oriented Programming (DOP) | Data-Oriented Design (DOD) |
|---|---|---|
| Core question | How should data be represented and transformed for clarity and control? | How should data be laid out and accessed for efficient processing? |
| Focus | Contracts, transformations, state, component boundaries | Memory layout, cache locality, access patterns, throughput |
| Thinking unit | Record, collection, schema, handler function | Buffer, component array, chunk, processing batch |
| Common techniques | Separating data/functions, immutable data where appropriate, pure functions, schema validation | AoS/SoA, hot/cold data splitting, batching, ECS, vectorization/SIMD |
| Data mutation | Typically limits shared mutation for easier reasoning | May mutate in place under control to avoid allocations and copies |
| Success metrics | Readability, testability, clear contracts, fewer state bugs | Latency, throughput, cache misses, allocations, memory footprint |
| Risks if applied mechanically | Excessive data copying; overly generic structures losing domain invariants | Higher complexity; index/buffer coupling; premature optimization hurting maintainability |

The notable intersection is **separating data from processing**. In DOP, this primarily keeps data flows transparent; in DOD, it also paves the way for reorganizing data around actual computations. Yet DOD can use mutation and specialized storage, while DOP can use immutable objects and generic structures. The two goals should not be conflated.

## 4. Where Do ECS, Batch Processing, and SIMD Fit In?

**ECS (Entity Component System)** is often associated with DOD, though it is not a mandatory requirement of DOD. In ECS:

- **Entity** represents identity, typically an ID.
- **Component** stores data such as `Position`, `Velocity`, `Health`.
- **System** processes groups of entities carrying the required components.

A `MovementSystem` can query entities with `Position` and `Velocity` and update them in batch. If component data is stored in contiguous blocks aligned with query patterns, the system can achieve better memory locality. However, **merely naming classes `Entity`, `Component`, and `System` does not guarantee DOD performance**; layout and access patterns are what matter.

**Batching** groups many similar operations to reduce call overhead, context switches, or per-element processing costs. **SIMD** lets a single instruction perform the same arithmetic on multiple values; utilizing it effectively depends on homogeneous data, branching conditions, alignment, and compiler/hardware support. Batching and contiguous data can *enable* SIMD, but they are not automatically synonymous with SIMD.

For example, updating positions of 100,000 entities is a workload well suited to considering DOD. By contrast, checking authorization on an HTTP request with many business rules and failure cases usually benefits first from DOP's explicit contracts and transformations.

## 5. Can DOP and DOD Be Used in the Same System?

Yes. Imagine a service receiving motion telemetry from devices and computing statistics over millions of points:

1. **At the system boundary (DOP-leaning):** receive JSON, validate schema, normalize units, and convert into strongly typed data records. Validation/normalization functions are written to be easy to test with minimal side effects.
2. **In the compute core (DOD-leaning):** place numeric fields needed for processing into columnar buffers and run batch filters or aggregations. Buffers can be mutated in a controlled way inside the compute core.
3. **At the output (DOP-leaning):** convert results into a clearly structured data format, verify the output contract, and return to the caller.

```mermaid
flowchart LR
    A["Input Data"] --> B["Contract Validation, Normalization<br/>DOP"]
    B --> C["Field Buffers, Batch Processing<br/>DOD"]
    C --> D["Explicitly Structured Result<br/>DOP"]
```

Thus, **immutability at boundaries** and **controlled in-place updates inside an isolated compute region** can coexist. What matters is stating clearly who owns the data, who may modify it, and under what contract results are emitted.

## 6. Choosing the Right Starting Point

| Situation | Reasonable Starting Point | Reason |
|---|---|---|
| Business API with many rules, hard to test | DOP | Needs transparency of inputs, outputs, and side effects |
| Data sync across services, evolving schemas | DOP | Contracts and data conversion are the primary risks |
| Game/simulation updating hundreds of thousands of entities per frame | DOD, combined with clear DOP contracts | Memory access and allocation counts can dominate performance |
| Time-series analytics, image processing, or batch sensor data | DOD | Repetitive math on uniform blocks can benefit from locality and vectorization |
| Small application with no identified performance bottleneck | DOP first; measure then optimize with DOD if needed | Keeps design clear and avoids paying complexity costs without evidence |

If considering changing data layout to optimize, **measure a baseline before modifying**: processing time, percentile latency, throughput, memory/allocations, and (if tools support it) cache misses. Then test on an actually hot code path, compare on identical input data, verify correctness, and re-measure. An SoA or ECS design is only worthwhile when real-world improvements justify maintenance overhead.

## 7. Common Confusions

**"DOP is just another name for DOD."** Incorrect. Both prioritize data, yet one generally emphasizes logic organization and contracts while the other emphasizes layout and efficient execution. Usage of the terms can vary across authors.

**"DOP forces you to use maps/JSON and forbids specialized types."** No. Generic structures help with serialization and transformation, but domain types and invariant checks still have an important role. The goal is meaningful data, not erasing all type constraints.

**"DOP is always immutable while DOD always mutates data."** These are design tendencies, not rigid laws. In DOP, controlled local mutation can be sensible; in DOD, read-only buffers or newly allocated outputs can still be chosen depending on the problem.

**"Simply using ECS or SoA makes a program fast."** No. ECS can carry query and component-management overhead; SoA can hurt when full-record reads are frequent. You must analyze access patterns and measure.

**"DOP/DOD always opposes OOP."** Not necessarily. An object-oriented program can still use explicit data contracts and batch algorithms. What merits scrutiny is whether the current structure hides data flow or causes inefficient memory access, rather than the paradigm label alone.

## 8. Self-Check Questions

**Scenario A:** A shipping-fee calculator produces wrong numbers because defaults, rounding, and state mutations are scattered across several objects. What should take priority?

> **Hint:** DOP. Explicitly define input schemas, validation rules, fee functions, and result data; write tests verifying each transformation. There is no evidence yet that memory layout is the problem.

**Scenario B:** A loop updating positions of 500,000 particles per frame spends most of its time reading/writing numeric fields and allocating objects. What should be examined?

> **Hint:** DOD. Profile, consider storing `x`, `y`, `vx`, `vy` in contiguous arrays, process in batches, and reduce allocations; re-verify output accuracy. Do not default to ECS if a few numeric arrays already suffice.

**Scenario C:** A system enforces strict schemas at its API while mutating `Float32Array` buffers in place during computation. Is there a contradiction?

> **Hint:** No. The interface layer can prioritize DOP-style contracts and controllable state, while the compute stage prioritizes DOD-style access patterns. Buffer ownership and mutation scope should be clearly documented.

## Conclusion

**Data-Oriented Programming** helps answer *"How are data and transformations described and controlled?"*; **Data-Oriented Design** helps answer *"How is data stored and processed to utilize compute resources?"* Understanding both enables informed choices between **easy-to-reason code** and **performance**, rather than trading one off unconsciously. Clarify contracts first, understand real access patterns, and optimize data layout only when backed by relevant measurements.
