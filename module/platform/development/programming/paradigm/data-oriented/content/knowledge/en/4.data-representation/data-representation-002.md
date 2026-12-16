# Statically Typed Data and Generic Data Structures

In **Data Oriented Programming (DOP)**, we start by asking: what shape does the data have, which operations are allowed, and which fields does the program actually read or write? Static typing helps describe the data contract so many errors are caught before execution. Generic data structures help organize and process datasets without forcing logic to be tied to a specific object class. When memory layout is also considered, these two tools help select representations suited to the workload.

This lesson belongs to the **Data Representation** chapter. The focus is on distinguishing *type contracts* from *actual data layout*, using general-purpose and generic data structures, and choosing representations when batch processing, better memory locality, or SIMD/ECS are needed.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain what static typing checks and why runtime data validation is still required.
- Choose between record/struct, union types, arrays, lists, sets, and lookup tables based on how data is accessed.
- Write generic functions that process structured input data while keeping algorithms decoupled from domain models.
- Distinguish **Array of Structures (AoS)** from **Structure of Arrays (SoA)** and recognize situations where each is beneficial.
- Design a processing pipeline where data invariants, mutation boundaries, and conversion costs are explicit.

## 2. Static Typing Describes Contracts, Not Memory Layout

**Static typing** is a mechanism that checks type compatibility based on information available before the program runs. Depending on the language, types may be explicitly declared or inferred. For instance, if a function expects an integer but the caller passes a string, the type checker can catch the error early.

TypeScript example for a learning event:

~~~typescript
type LearningEvent = Readonly<{
  learnerId: string;
  courseId: string;
  secondsSpent: number;
  outcome: "started" | "completed";
}>;

const event: LearningEvent = {
  learnerId: "L01",
  courseId: "C02",
  secondsSpent: 180,
  outcome: "completed",
};

// Type error during TypeScript checking:
// const wrong: LearningEvent = { ...event, outcome: "unknown" };
~~~

The contract above helps the compiler verify the presence and types of fields. `outcome` only accepts the two declared labels, making handling branches easier to cover completely. `Readonly` helps restrict property mutation *through type-checked references*.

However, three limitations must be distinguished:

1. **Static types do not automatically validate external data.** JSON from APIs, files, databases, or user input still needs runtime checks. Declaring `LearningEvent` does not turn arbitrary JSON data into a valid event.
2. **Static types cannot always express every business rule.** `secondsSpent: number` does not by itself prove the value is finite, non-negative, or within expected bounds.
3. **Static typing does not mean data is laid out contiguously in RAM.** TypeScript erases type information when compiling to JavaScript; how a JavaScript engine stores objects depends on the runtime. Other languages such as Rust, Go, Java, or C# have different layout and execution rules.

Therefore, two separate questions must be asked: **"Which data is valid?"** and **"Where does data live, and in what order is it accessed?"** The first question concerns types and validation; the second concerns data structures and performance.

### 2.1. Using Union Types to Represent Valid States

When an outcome can succeed or fail, the model below represents both possibilities clearly:

~~~typescript
type Result<T, E> =
  | { readonly ok: true; readonly value: T }
  | { readonly ok: false; readonly error: E };

function parseCourseId(raw: string): Result<string, string> {
  const normalized = raw.trim();
  if (normalized.length === 0) {
    return { ok: false, error: "Mã khóa học không được rỗng" };
  }
  return { ok: true, value: normalized };
}

const result = parseCourseId(" C02 ");
if (result.ok) {
  console.log(result.value); // "C02"
} else {
  console.error(result.error);
}
~~~

The discriminant field `ok` allows TypeScript to narrow the type in each branch. Compared to a record having both `value?` and `error?`, a union type prevents accidentally creating a state that has "both a result and an error." This is how types are used to represent *meaningful possibilities* of data.

## 3. "Generic Data Structures" Has Two Layers of Meaning

This concept is often used in two complementary senses:

- **General-purpose reusable structures:** arrays, lists, stacks, queues, sets, maps, trees, hash tables, etc. Each organizes storage and access in a specific way.
- **Type-parameterized structures (generics):** `Array<T>`, `Set<T>`, `Map<K, V>`, or `Result<T, E>`. One algorithm or structure works across multiple element types while preserving type checking.

| Structure | Suitable Situation | Considerations |
| --- | --- | --- |
| Record / struct | A record with fixed fields, such as a learning attempt | Convenient for reading the whole record; if scanning only one field across very many records, columnar layout may be better |
| Sequential array / slice / list | Ordered traversal, batch processing, index access | Middle insertion/deletion is usually costly; memory representation depends on language and element type |
| `Map<K, V>` / hash table | Looking up metrics by key such as `courseId` | Incurs key/memory overhead; exact ordering and complexity depend on structure and implementation |
| `Set<T>` | Membership checks or ID deduplication | Does not track occurrence counts automatically; must ensure consistent key equality semantics |
| Queue / stack | FIFO queue or LIFO processing | Fits push/pop at the appropriate ends; poorly suited for arbitrary search |
| Tagged union | Multiple variants passing through a single pipeline | Every branch must be handled properly, especially when adding new variants |
| Typed numeric array, e.g., `Float32Array` | Scanning or computing over dense numeric sequences | Watch numeric precision, sizing, and index synchronization |

No single structure is "best" for every task. For example, a list of records is easy for displaying individual events, whereas a map keyed by `courseId` helps query aggregated totals afterward. Input, intermediate, and output structures do not have to be identical.

## 4. Generics Keep Algorithms Independent of Domain Data

Instead of writing one counting function for learning events and another for transactions, we can pass in a key-extraction rule:

~~~typescript
function countBy<T, K>(
  rows: readonly T[],
  keyOf: (row: T) => K,
  include: (row: T) => boolean = () => true
): ReadonlyMap<K, number> {
  const counts = new Map<K, number>();

  for (const row of rows) {
    if (!include(row)) continue;
    const key = keyOf(row);
    counts.set(key, (counts.get(key) ?? 0) + 1);
  }

  return counts;
}

const events: readonly LearningEvent[] = [
  { learnerId: "L01", courseId: "C02", secondsSpent: 180, outcome: "completed" },
  { learnerId: "L02", courseId: "C02", secondsSpent: 240, outcome: "started" },
  { learnerId: "L03", courseId: "C03", secondsSpent: 300, outcome: "completed" },
];

const completions = countBy(
  events,
  (event) => event.courseId,
  (event) => event.outcome === "completed"
);

console.log(completions.get("C02")); // 1
console.log(completions.get("C03")); // 1
~~~

Here:

- `T` represents the record type, and `K` represents the key type. TypeScript infers these types from the arguments.
- `keyOf` and `include` supply the problem policy; `countBy` only executes the traversal and counting algorithm.
- A `Map` can be updated *locally inside the function*. The caller receives a `ReadonlyMap` type, so the interface does not invite consumers to mutate the result. This is a clear mutation boundary, even though `ReadonlyMap` is only checked at TypeScript compile time.
- The loop computes directly without allocating intermediate arrays like chaining `filter(...).map(...)`. This advantage matters when data is large; for small data, prefer the most readable expression.

Generics do not guarantee an algorithm is correct or faster. They help **express a general rule once** and keep input/output types consistent. If a generic function needs a tangle of complex constraints or constant dynamic type checks, consider a simpler specialized API.

## 5. Protecting Boundaries: From Untyped Data to Valid Data

Data coming from the network usually has type `unknown` until validated:

~~~typescript
function isLearningEvent(input: unknown): input is LearningEvent {
  if (typeof input !== "object" || input === null) return false;

  const row = input as Record<string, unknown>;
  return (
    typeof row.learnerId === "string" &&
    row.learnerId.length > 0 &&
    typeof row.courseId === "string" &&
    row.courseId.length > 0 &&
    typeof row.secondsSpent === "number" &&
    Number.isFinite(row.secondsSpent) &&
    row.secondsSpent >= 0 &&
    (row.outcome === "started" || row.outcome === "completed")
  );
}

const incoming: unknown = JSON.parse(
  '{"learnerId":"L01","courseId":"C02","secondsSpent":180,"outcome":"completed"}'
);

if (!isLearningEvent(incoming)) {
  throw new Error("Dữ liệu sự kiện không hợp lệ");
}

// After the check, incoming is narrowed to LearningEvent.
const counts = countBy([incoming], (event) => event.courseId);
~~~

The function above is an example checking the fields used by the problem, not a complete validator: it does not validate maximum length, ID format, integer-ness of seconds spent, or disallow unknown fields. In a production system, add rules according to the API contract and business requirements.

A clear data representation pipeline looks like this:

~~~text
External source (unknown)
        |
        v
  Validate + normalize
        |
        v
 Record with clear contract
        |
        v
 Transform / filter / aggregate
        |
        v
 Purpose-built output data
~~~

If important rules like "non-negative", "unique ID", or "value within allowed list" are not guaranteed by the type system, validate them at the appropriate boundary. Static typing and runtime validation **complement each other**.

## 6. Row-Oriented (AoS) and Columnar (SoA) Layouts

The next two representations share the same logical meaning: each element has position `x, y` and velocity `vx, vy`. The difference lies in how fields are grouped when stored and traversed.

### 6.1. Array of Structures: Records Side by Side

~~~typescript
type Particle = {
  x: number;
  y: number;
  vx: number;
  vy: number;
};

const particles: Particle[] = [
  { x: 0, y: 4, vx: 1, vy: 0 },
  { x: 2, y: 8, vx: 3, vy: -1 },
];
~~~

*Conceptual* diagram:

~~~text
[AoS]
  element 0: [ x0 | y0 | vx0 | vy0 ]
  element 1: [ x1 | y1 | vx1 | vy1 ]
  element 2: [ x2 | y2 | vx2 | vy2 ]
~~~

AoS fits when the program needs to read multiple attributes **of the same record**: rendering an object's details, serializing an event, or checking cross-field rules. Record syntax also stays close to domain language. However, for JavaScript object arrays, the diagram above **does not guarantee** that fields sit contiguously like a fixed-layout struct in memory.

### 6.2. Structure of Arrays: Same Fields Side by Side

~~~typescript
type ParticleColumns = Readonly<{
  x: Float32Array;
  y: Float32Array;
  vx: Float32Array;
  vy: Float32Array;
}>;

const columns: ParticleColumns = {
  x: new Float32Array([0, 2]),
  y: new Float32Array([4, 8]),
  vx: new Float32Array([1, 3]),
  vy: new Float32Array([0, -1]),
};
~~~

Diagram:

~~~text
[SoA]
  x : [ x0 | x1 | x2 | ... ]
  y : [ y0 | y1 | y2 | ... ]
  vx: [ vx0| vx1| vx2| ... ]
  vy: [ vy0| vy1| vy2| ... ]
        ^     ^     ^
       matching element index
~~~

`Float32Array` stores each element as a 32-bit floating-point number in a contiguous numeric buffer; each element takes 4 bytes. As a result, when an algorithm repeatedly reads `x` and `vx` across many elements, it can scan the required columns without touching other fields. Batch processing can leverage better memory locality, depending on the program and runtime.

The downside: columns must have the **same element count**, index `i` across every column must refer to the exact same entity, and adding or removing an entity must update all related columns in sync.

### 6.3. A Column-Oriented Processing System

~~~typescript
function advance(p: ParticleColumns, dt: number): void {
  const n = p.x.length;

  if (p.y.length !== n || p.vx.length !== n || p.vy.length !== n) {
    throw new Error("Các cột phải có cùng độ dài");
  }
  if (!Number.isFinite(dt) || dt < 0) {
    throw new Error("Bước thời gian không hợp lệ");
  }

  for (let i = 0; i < n; i++) {
    p.x[i] += p.vx[i] * dt;
    p.y[i] += p.vy[i] * dt;
  }
}

advance(columns, 0.5);
console.log(columns.x[0]); // 0.5
console.log(columns.y[1]); // 7.5
~~~

The `advance` function separates processing from data declaration. Mutation is confined to the passed-in columns; there is no need for a "Particle" object with an individual per-element update method. This is an example of **data-oriented thinking**, not a rule that DOP must always use mutable data.

Note: `Float32Array` has limited precision; repeated additions can accumulate rounding error. Do not use it by default for currency or other calculations requiring exact precision. Depending on needs, choose `Float64Array`, range-checked integers, or a specialized representation.

## 7. Comparison by Practical Access Pattern

| Primary Need | Representation Usually Worth Trying First | Why |
| --- | --- | --- |
| View/edit an entire learning event | Record and array of records (logically AoS) | Keeps related fields together as an understandable unit |
| Count events by `courseId` | Input event array; `Map<courseId, count>` for output | Single pass, aggregated by key |
| Check whether a learner has seen a lesson | `Set<lessonId>` | Clearly expresses membership-checking intent |
| Apply the same calculation to very many numeric values | Columnar numeric arrays; `Float32Array`/`Float64Array` if appropriate | Sequential scan of needed data, reducing access to unused fields |
| Guarantee only two outcome states exist | Tagged union, such as `Result<T, E>` | Clearly separates valid variants |
| Process a small dataset with flexible changes | Plain records/arrays | Prioritize simplicity before optimizing structure |

**SoA is not automatically faster than AoS.** When an operation reads almost every field of each record, AoS may be more suitable. SoA adds overhead for building columns, synchronized updates, reconstructing records, and converting to API formats. That overhead can outweigh any speedup when datasets are small or rarely scanned.

### Algorithmic Cost and Memory Cost Are Two Separate Axes

A hash table can provide efficient average lookup, but each element typically goes through key-management structures and buckets. An array may require `O(n)` linear search, yet sequential scanning is often friendly to CPU caches. For small `n`, scanning an array can sometimes be faster than querying a map; for large `n` with many lookups, a map is usually worth considering.

Similarly, two algorithms with `O(n)` complexity can still have different runtimes due to allocation count, conditional branches, record size, locality, or runtime optimizations. Big-O notation cannot replace measurement on real workloads.

## 8. Connection to ECS, Batch Processing, and SIMD

**Entity–Component–System (ECS)** is an organization commonly found in simulations or games:

- **Entity** is the entity identifier.
- **Component** is data such as `Position`, `Velocity`, `Health`.
- **System** is the processing logic running on entities that have the required components.

For instance, `MovementSystem` reads `Position` and `Velocity` to update positions. An ECS implementation may group components into columns or cluster entities sharing the same component set for dense access. **ECS does not force every system to use SoA**, and should only be introduced when separating data from processing systems solves a real problem.

**Batch processing** applies the same operation to many elements in one pass. For example, the `advance` loop updates elements sequentially. Benefits can come from reduced function-call overhead, fewer allocations, and sequential data access.

**SIMD** (Single Instruction, Multiple Data) is the hardware or runtime ability to process multiple values with one suitable instruction. Homogeneous, contiguous numeric arrays help create conditions for vectorization, though they do not guarantee the compiler or JavaScript engine will emit SIMD automatically. Data types, branches, loop-carried dependencies, and the execution environment all matter. Always measure on the actual deployment platform before claiming performance gains.

In DOP, ECS, batching, and SIMD are **options chosen by need**, not mandatory goals for every data application.

## 9. Design Understandable Data Flows Before Optimizing

For example, a learning progress analytics service can be designed in clear steps:

1. **Ingest data:** read events from an API or file as `unknown`.
2. **Validate and normalize:** validate IDs, learning outcomes, durations; discard or report invalid records per the published policy.
3. **Select processing representation:** small reports can use an array of `LearningEvent`; very large analytics can split out the fields that need scanning.
4. **Compute:** use functions that accept data and return results, such as `countBy`; keep mutable state narrowly scoped.
5. **Emit output contract:** keyed count maps, summary records, or JSON for consumers.

A key criterion is **separating domain representation from representation optimized for operations**. `LearningEvent` expresses what the data means; `Map<string, number>` expresses how counts are stored; `Float32Array` expresses how numeric sequences are stored. You do not have to force all three roles into a single object type.

When converting from AoS to SoA, track these invariants:

- Columns have the same row count and consistent index mapping.
- Do not silently drop IDs or relationships between records.
- Define explicit rules for missing data (`null`, status codes, bitmaps, etc.) rather than inferring from `0`.
- Know who owns each data region and which functions are permitted to mutate it.
- Measure conversion, allocation, and output serialization costs as well, not just the compute loop.

## 10. Common Misconceptions and Mistakes

**Misconception 1: "Having static types means data is always valid."** False. The type checker does not guarantee JSON payloads or rules like non-negative duration. Validate at the boundary.

**Misconception 2: "Generic means data is stored optimally."** False. `Array<T>` or `Map<K, V>` expresses element types and usage API; storage, placement, or allocation are separate decisions of the structure and runtime.

**Misconception 3: "Immutability means no local variables are allowed."** False. You can keep the input/output interface immutable while using a local counter or mutable map inside the function. What needs control is observable side effects and shared data.

**Misconception 4: "`readonly` in TypeScript freezes objects at runtime."** False. It is a static constraint and normally shallow. To prevent runtime mutation, use appropriate mechanisms such as copying, encapsulation, or `Object.freeze` (which is also shallow unless applied recursively).

**Misconception 5: "Using SoA/SIMD is always faster."** False. If data is small, entire records must be read, or frequent back-and-forth conversions are needed, a simpler representation can be better. SIMD also does not appear automatically just by using typed arrays.

## 11. Applied Exercise

**Context:** A learning platform stores one million events containing `learnerId`, `courseId`, `outcome`, and `secondsSpent`. The system needs to (a) display details of individual events, (b) count `completed` events per course, and (c) compute total duration multiple times per day.

Decide:

1. Which structure should receive and validate incoming events?
2. Which general-purpose structure can be used for report (b)?
3. When is it worth trying to split `secondsSpent` into a numeric array?
4. Which metrics should be measured before changing representation?

**Solution Hints:**

- Receive data at the boundary as `unknown`, validate it, then map it to a strongly typed `LearningEvent`. Use records for (a) because readers need fields of the same event together.
- Use a single-pass accumulation into `Map<string, number>` for (b). The generic `countBy` function can be reused with the predicate `outcome === "completed"`.
- For (c), if aggregation runs repeatedly and only reads numeric fields, a separate numeric column (with consistent row mapping or grouping/IDs) can be tried. Account for conversion cost from records to columns and data preservation. Having one million events is **not enough on its own** to conclude SoA is optimal.
- Measure end-to-end duration, percentile latency if relevant, allocation count, peak memory, and conversion overhead on realistically distributed data. Verify numeric accuracy as well, especially if choosing `Float32Array`.

## 12. Self-Check

1. Why does `type User = { age: number }` not guarantee `age >= 0` when reading JSON?
2. How do `Map<K, V>` and `Array<T>` differ in typical access patterns?
3. How do generics solve algorithm reuse, and why do they not determine layout on their own?
4. For an algorithm that only scans `x` and `vx` across many entities, when can SoA be beneficial?
5. How does local mutation inside an aggregation function differ from shared state mutated in many places?
6. Why should you benchmark the entire data flow rather than only a single loop?

**Key Takeaway:** Static typing expresses contracts and eliminates a class of errors early; general-purpose/generic data structures enable operation reuse and appropriate access patterns. DOP connects them through the mindset of **validating at boundaries, choosing representations for actual operations, separating processing from data, and keeping mutation controlled**. Optimize memory layout, ECS, batching, or SIMD only when workloads and measurements demonstrate a benefit.
