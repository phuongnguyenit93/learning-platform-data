# Reducing Intermediate State and Representation Conversions

> **Chapter:** Data-Driven Design  
> **Module:** DATA_ORIENTED_PROGRAMMING  
> **Focus:** Keep a data flow with clear contracts, avoid creating single-use copies/states, and convert representations only for reasons of semantics, trust boundaries, performance, or ownership.

An order-processing system may receive JSON, parse it into objects, convert to an entity class, map to another DTO, filter into a new array, map into a priced array, group into another collection, and serialize back to JSON. Each step in isolation may look valid. Yet combined, the program can:

- Allocate huge numbers of intermediate objects and buffers.
- Repeatedly scan the same large data regions, increasing cache traffic and garbage collector (GC) pressure.
- Cause data divergence when multiple copies of the same state exist.
- Force synchronization across multiple models of identity, units, and status.
- Make it hard to verify when a record was validated, computed, persisted, or published.
- Add unnecessary type conversion cost across JSON, objects, numeric arrays, rows/columns, binary encodings, and storage models.

The solution **is not deleting every intermediate variable**. A data-validation step, a snapshot for a transaction, an exclusively owned buffer, or a DTO protecting an API can be an **essential boundary worth keeping**. The goal is distinguishing **state with clear semantics and lifecycle** from **temporary data that exists only as an implementation artifact**.

In **Data-Oriented Programming (DOP)**, we describe data via explicit contracts, separate processing from the data model, and reduce hard-to-reason-about shared mutable state. When addressing performance, eliminating unnecessary conversions and copies also improves **memory locality** and supports batch processing, AoS/SoA layouts, ECS, and SIMD. Still, **correctness and data-ownership boundaries always come before saving a few allocations**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **data representation**, **business state**, and **intermediate computation state**.
2. Map a pipeline to spot representation conversions, data scans, object/buffer creations, and synchronization across copies.
3. Identify `map`, `filter`, `project`, and `reduce` steps that can be fused (*fusion*) or streamed (*streaming*) while preserving identical semantics.
4. Roughly estimate intermediate buffer sizes and logical read/write byte counts at the algorithmic level without mistaking them for measured DRAM bandwidth.
5. Write a TypeScript example processing a list of order lines from **validated input data**, accumulating results in a local workspace, and returning a contracted snapshot.
6. Recognize optimizations that become dangerous in the presence of side effects, event ordering, exceptions, numeric rounding, or concurrent state.
7. Explain when converting from JSON/DTO to typed arrays/SoA pays off and when converting back and forth erases the gains.
8. Design benchmarks and tests comparing multi-stage versions with intermediate-reduced versions, including peak memory and repeatability.

## 2. Three Kinds of "State" That Should Not Be Equated

In this topic, **state** can carry three different meanings.

| Kind | Example | Should We Keep It? |
| --- | --- | --- |
| **Business state** | Order awaiting payment, paid, shipped | Yes, if it is business truth that must be managed and audited |
| **Processing-contract state** | Unvalidated input → validated data; committed transaction | Yes, when this distinction protects invariants or determines the next step |
| **Implementation intermediate** | `filteredRows` array created solely for a one-off `map`; object just renaming fields then discarded | Can be removed if behavior is unchanged and needed observability is not lost |

Removing an intermediate array **does not mean** removing the `paid` status or skipping order-ownership checks. Conversely, adding a `ValidatedOrder` stage can make the architecture **safer**, even though one more box appears on a diagram.

### 2.1. Lifecycle Matters More Than Variable Count

Two local variables such as `sum` and `count` may be updated inside a loop, with nothing outside holding references, no I/O, and the final result published once. That is mutation with a **clear ownership scope**.

Conversely, an object labeled "immutable" yet copied across dozens of modules—each recomputing derived info on its own—can add cost and **semantically divergent state**.

Ask: *Who creates the data? Who may mutate it? Who can observe it? How long does it live? Which data is the source of truth?*

## 3. Map the Data Flow Before Optimizing

Suppose an API receives multiple validated orders, totals amounts for confirmed lines, and emits a summary table.

A pipeline might look like:

```text
Request JSON
  → parse
  → validate
  → Order objects
  → filteredRows[]
  → pricedRows[]
  → groupedTotals Map
  → summaryObjects[]
  → response DTO
  → JSON
```

This diagram does not yet tell which step is redundant. We need to mark **necessary boundaries** and **replaceable intermediates**:

```mermaid
flowchart TD
    A["Untrusted HTTP JSON"] --> B["Parse + contract validation"]
    B --> C["Validated lines"]
    C --> D["Filter: filteredRows[]"]
    D --> E["Compute: pricedRows[]"]
    E --> F["Group: totals Map"]
    F --> G["Project + sort DTO"]
    G --> H["Serialize JSON"]
    B -. "Trust boundary to preserve" .-> C
    C -. "Can fuse when operations are independent" .-> F
    F -. "Output snapshot needs clear contract" .-> G
```

Items to annotate on the map:

- **Sizes:** element count \(N\), bytes per element, and spare capacity.
- **Pass count:** how many records does each `map/filter/reduce/sort` traverse?
- **Copies:** which operations allocate new arrays/objects/buffers?
- **Representation conversions:** JSON → object → domain → column buffer → DTO—is each step needed?
- **Side effects:** which step calls DB, network, clock, emits events, or updates shared state?
- **Invariants:** which step verifies types, permissions, units, identities, and computability?
- **Materialization conditions:** do we need sorting, random access, replay, checkpointing, or durable persistence?

**Never optimize a pipeline before knowing which conversion actually costs time or creates risk.** A somewhat long parser step that prevents malicious data from entering the domain can be an entirely worthwhile cost.

## 4. Data Representations and Why Conversions Happen

An entity can appear in several forms:

| Boundary | Common Representation | Reason to Exist |
| --- | --- | --- |
| HTTP network | UTF-8 bytes holding JSON or binary format | Protocol and client compatibility |
| API boundary | Request DTO validated from `unknown` | Field allowlisting, size bounds, rejecting invalid data |
| Domain/application | Records with verified types and invariants | Clear business semantics and calculations |
| Numeric kernel | `Float32Array` / `Float64Array` / SoA | Memory locality, batching, SIMD when appropriate |
| Persistence | Row/document/event | Indexes, transactions, durable storage |
| Response boundary | Output DTO / canonical serialization | Permitted fields, numeric types, and API versioning |

Representation conversion can be **mandatory** or **purposeful**:

- JSON bytes to structured data is required to read payloads.
- `unknown` to `ValidatedCommand` protects the trust boundary.
- `bigint` to decimal string when sending JSON avoids losing integer precision.
- Domain record to **allowlist DTO** avoids leaking internal fields.
- Object list to SoA once can pay off when running many heavy numeric passes.

What to avoid is **stepping through multiple equivalent shapes simply because each layer prefers a different object name**, especially when every conversion copies the entire list without adding invariants or needed capabilities.

### 4.1. Representation Conversion Is Not Schema Change

Changing representation from an array of objects to typed arrays can preserve logical values. Changing from `totalMinor` to `totalMajor` alters **units**. Changing from case-sensitive IDs to uppercase IDs can alter **identity**. The latter two require business contracts, not merely memory optimization.

### 4.2. Copies Can Be Protective

A snapshot copied at the boundary isolates client/worker mutable data from the computation domain. **Removing copies** for "zero-copy" without defining ownership can let inputs change mid-run or outputs change after publication.

Therefore, prefer **cutting redundant conversions across already-trusted boundaries**, rather than eliminating all copies regardless of context.

## 5. A Simple Criterion: "Once Created, What Is It Used For?"

For each intermediate array or object, ask:

1. Is it used multiple times, randomly accessed, or required to retain a specific order?
2. Is it persisted, sent across a boundary, audited, or returned on error?
3. Does it represent a newly verified invariant?
4. Must it coexist with old data for transactions, concurrency, or rollback?
5. If removed, does it alter evaluation order, rounding, error conditions, retryability, or side-effect handling?
6. How many bytes does it occupy and does it live long enough to create cache/GC pressure?

If none of the six questions show value and it is iterated over strictly once to produce the next collection, **fusion or streaming may be appropriate**.

However, if that array feeds a `sort`, needs multiple passes, serves as a checkpoint, or forms a consistent snapshot, materializing it may be the right intention.

## 6. Transformations That Fuse Easily

A common function chain:

```typescript
const answer = records
  .filter(predicate)
  .map(project)
  .reduce(reducer, initialValue);
```

In many cases, it can be replaced with a single loop:

```typescript
let state = initialValue;

for (const record of records) {
  if (!predicate(record)) continue;
  state = reducer(state, project(record));
}

const answer = state;
```

This equivalence is valid only when:

- `predicate`, `project`, and `reducer` behave identically per contract on the same data.
- Nothing outside requires **observing the intermediate arrays of each step**.
- Side-effect order, exceptions, and mutations are accounted for.
- Switching from array methods to a loop does not accidentally alter `this`, callback index usage, or the underlying data source.
- The accumulator initializes properly and the loop preserves whatever ordering the operation requires.

**Potential benefits:** skips allocating the `filter` array and the `map` array/objects; reduces passes. **Trade-off:** fused code can become more complex and harder to unit-test rule by rule if merged without care.

A balanced approach is **keeping pure, well-named rule functions** while fusing only **execution over the data**.

## 7. Business Case Study: Aggregating Order Lines

Suppose a service processes data for **one authenticated tenant**, and the input dataset has already crossed the validation boundary.

Each order line has:

- `orderId`: order identifier within this tenant scope.
- `lineId`: unique line identifier within an order per source contract.
- `status`: `confirmed` or `cancelled`.
- `quantity`: safe positive integer.
- `unitPriceMinor`: non-negative `bigint` integer in the **smallest currency unit**.
- `currency`: fixed to `VND` in this example.

Requirement: **count only confirmed lines**, group by `orderId`, count lines, and sum amounts. Results must be sorted ascending by `orderId` so clients can compare or render deterministically.

### 7.1. Contracts and Data Types

```typescript
type OrderLine = Readonly<{
  orderId: string;
  lineId: string;
  status: "confirmed" | "cancelled";
  quantity: number;
  unitPriceMinor: bigint;
  currency: "VND";
}>;

type OrderTotal = Readonly<{
  orderId: string;
  lineCount: number;
  totalMinor: bigint;
  currency: "VND";
}>;

type Aggregate = {
  lineCount: number;
  totalMinor: bigint;
};

function compareIds(a: string, b: string): number {
  return a < b ? -1 : a > b ? 1 : 0;
}

function finishTotals(
  totals: ReadonlyMap<string, Aggregate>
): readonly OrderTotal[] {
  return [...totals].map(([orderId, value]) => ({
    orderId,
    lineCount: value.lineCount,
    totalMinor: value.totalMinor,
    currency: "VND" as const,
  })).sort((a, b) => compareIds(a.orderId, b.orderId));
}
```

**Assumption to state explicitly:** `OrderLine` is a type **produced by a trusted parser/validator**, not something to cast directly onto network `unknown` data. Before aggregation, the system must validate ID format, tenant scope, units, quantity, price validity, and duplicate-line policy.

TypeScript `Readonly` does not make objects immutable at runtime. Callers must avoid mutating inputs during computation or snapshot/transfer ownership before running.

### 7.2. Version Using Multiple Intermediates

```typescript
function totalsWithIntermediates(
  rows: readonly OrderLine[]
): readonly OrderTotal[] {
  const confirmed = rows.filter(
    (row) => row.status === "confirmed"
  );

  const priced = confirmed.map((row) => ({
    orderId: row.orderId,
    lineId: row.lineId,
    lineTotalMinor:
      row.unitPriceMinor * BigInt(row.quantity),
  }));

  const totals = new Map<string, Aggregate>();

  for (const row of priced) {
    const current = totals.get(row.orderId);

    if (current === undefined) {
      totals.set(row.orderId, {
        lineCount: 1,
        totalMinor: row.lineTotalMinor,
      });
    } else {
      current.lineCount++;
      current.totalMinor += row.lineTotalMinor;
    }
  }

  return finishTotals(totals);
}
```

Here there are three passes over the line set:

1. `filter` creates a new array of **references** to confirmed lines (without deep-copying objects).
2. `map` creates a new array plus `priced` objects.
3. `for...of` iterates `priced` to update the grouping map.

The `Map` holds **local** mutable state. At the output boundary, `finishTotals` builds fresh result objects and sorts them; the grouping table is never exposed outside.

This design is clear, easy to debug, and completely reasonable for a few hundred rows. When millions of rows flow through continuously, intermediate arrays/objects can increase allocation and GC pressure.

### 7.3. Single-Pass Fused Version

```typescript
function totalsFused(
  rows: readonly OrderLine[]
): readonly OrderTotal[] {
  const totals = new Map<string, Aggregate>();

  for (const row of rows) {
    if (row.status !== "confirmed") continue;

    const lineTotalMinor =
      row.unitPriceMinor * BigInt(row.quantity);

    const current = totals.get(row.orderId);

    if (current === undefined) {
      totals.set(row.orderId, {
        lineCount: 1,
        totalMinor: lineTotalMinor,
      });
    } else {
      current.lineCount++;
      current.totalMinor += lineTotalMinor;
    }
  }

  return finishTotals(totals);
}
```

**What changed:** neither `confirmed[]` nor `priced[]` is allocated. Each line passes through one loop; when eligible for the report, the amount is calculated and added straight into the grouping workspace.

**What stayed identical:**

- Counts only `confirmed` lines.
- Uses exact `bigint` multiplication/addition without converting to `number`.
- Records the exact count of confirmed lines per order.
- Outputs fresh objects sorted by `orderId`.
- Does not mutate `rows` or input line objects.
- Does not merge two lines merely for sharing an SKU; `lineId` remains a distinct source fact even though the output **shifts to the order-level report granularity**.

The grouping table remains a **necessary intermediate** for group-by unless source data has ordering/properties enabling another algorithm. "Reducing intermediate state" does not mean eliminating the accumulator itself.

## 8. Testing Semantic Equivalence Across Both Versions

```typescript
import { strict as assert } from "node:assert";

const rows: readonly OrderLine[] = [
  {
    orderId: "ORD-2",
    lineId: "L-1",
    status: "confirmed",
    quantity: 2,
    unitPriceMinor: 12500n,
    currency: "VND",
  },
  {
    orderId: "ORD-1",
    lineId: "L-1",
    status: "cancelled",
    quantity: 5,
    unitPriceMinor: 1000n,
    currency: "VND",
  },
  {
    orderId: "ORD-1",
    lineId: "L-2",
    status: "confirmed",
    quantity: 3,
    unitPriceMinor: 10000n,
    currency: "VND",
  },
  {
    orderId: "ORD-2",
    lineId: "L-2",
    status: "confirmed",
    quantity: 1,
    unitPriceMinor: 5000n,
    currency: "VND",
  },
];

const expected: readonly OrderTotal[] = [
  {
    orderId: "ORD-1",
    lineCount: 1,
    totalMinor: 30000n,
    currency: "VND",
  },
  {
    orderId: "ORD-2",
    lineCount: 2,
    totalMinor: 30000n,
    currency: "VND",
  },
];

assert.deepEqual(totalsWithIntermediates(rows), expected);
assert.deepEqual(totalsFused(rows), expected);

assert.deepEqual(
  totalsWithIntermediates(rows),
  totalsFused(rows)
);

assert.deepEqual(
  totalsFused([...rows].reverse()),
  expected
);
```

Permuting rows is valid to test here because **exact integer addition is order-independent**, and the output is sorted by a deterministic key. That does not mean every event stream or calculation can be reordered: transfer sequences, discount precedence, or floating-point sums may require strict order preservation.

### 8.1. Additional Properties Worth Testing

- Empty input returns an empty list.
- `cancelled` lines contribute nothing to totals or line counts.
- Each `orderId` appears at most once in the output.
- `totalMinor` is non-negative when inputs have valid prices/quantities.
- For the same validated line set, results are input-order-independent **only when business rules allow**.
- No input element is modified.
- Duplicate `lineId` entries must be blocked per source contract if each line should be counted once; fusion does not solve this automatically.
- When the same event is delivered multiple times over a queue, deduplication/idempotency is required at the proper boundary—do not assume `Map` deduplicates merely because it groups by `orderId`.

## 9. Before/After Conversions and Allocations Table

Given \(N\) validated lines and \(K\) `confirmed` lines, the multi-intermediate version typically holds:

| Structure | Multi-Step Version | Fused Version | Must It Outlive One Pass? |
| --- | --- | --- | --- |
| Input `rows` | Yes | Yes | Depends on source and ownership |
| `confirmed[]` | Roughly \(K\) refs | No | No in this example |
| `priced[]` | Roughly \(K\) new objects | No | No in this example |
| `totals Map` | Yes | Yes | Needed to group by order |
| `summary[]` | Yes | Yes | Is the result to publish |
| Output sort | Yes | Yes | Required by ordering contract |

In terms of algorithmic pass counts:

- Multi-step scans \(N\) items to filter, \(K\) items to price, and \(K\) items to group.
- Fused scans \(N\) items once to filter, price, and group simultaneously.
- Both must still build and sort outputs across distinct orders.

**Do not turn this table into an exact runtime formula.** JS engines have differing optimizations, object headers, GC, `Map` performance, and JIT behavior. On small datasets, readable three-step code may have negligible cost—or even run faster than a poorly written fused version.

### 9.1. The Largest Memory Cost May Sit Outside These Arrays

If each `OrderLine` is a JS object with many properties and the system loads all rows from the database into RAM, **materializing the input** may already allocate millions of objects. Fusion removes only two downstream layers; cutting peak memory significantly sometimes requires **streaming/batching reads from the source** instead of loading all `rows`.

Likewise, if the grouping map holds one million distinct `orderId`s, the `Map` itself remains large. Then consider database-level aggregation, partitioning, external sorting, or keyed processing so all groups need not stay in RAM at once.

## 10. At the Trust Boundary: Do Not Skip Validation to Save a Step

A client might send:

```json
{
  "orderId": "ORD-1",
  "status": "confirmed",
  "quantity": "2",
  "unitPriceMinor": "12500"
}
```

If code trusts `quantity` is a `number` via a TypeScript type assertion, the program can misbehave. A good pipeline **never drops validation from `unknown`** merely to have fewer stages.

A dedicated validator can:

1. Verify object shape and allowed fields.
2. Verify `status` is in the enum and `quantity` is a positive integer within bounds.
3. Verify `unitPriceMinor` is a valid decimal string and convert to `bigint`.
4. Verify identifiers, tenant scope, and related constraints per contract.
5. Return `OrderLine` only once all checks pass.

**Sensible optimization:** fuse data transformations **after inputs already satisfy a trusted contract**, never by feeding unvalidated data directly into pricing loops.

### 10.1. Type Conversions Can Be Semantically Important

`"12500"` in JSON represents a minor-unit monetary string. Converting to `12500n` for exact arithmetic is a **justified representation change**. Converting back to `"12500"` in the response is a **required serialization step** because `JSON.stringify` does not support `bigint` by default.

Never replace `bigint` with `number` just to avoid a conversion if values risk exceeding `Number.MAX_SAFE_INTEGER` or losing precision.

### 10.2. An Explicit DTO Adapter Is Clearer Than Returning Domain Objects

```typescript
type OrderTotalDto = Readonly<{
  orderId: string;
  lineCount: number;
  totalMinor: string;
  currency: "VND";
}>;

function toOrderTotalDto(
  value: OrderTotal
): OrderTotalDto {
  return {
    orderId: value.orderId,
    lineCount: value.lineCount,
    totalMinor: value.totalMinor.toString(10),
    currency: value.currency,
  };
}

const dtos = totalsFused(rows).map(toOrderTotalDto);
const json = JSON.stringify({ items: dtos });
```

This is a representation conversion **required at the API boundary**. It ensures amounts never lose precision and exposes only permitted fields. Do not drop projections to save one `map` at the risk of leaking internal data or breaking JSON contracts.

## 11. Numerical Case Study: Are Three Intermediate Buffers Really Needed?

Consider a three-step signal-processing pipeline:

\[
a_i=\operatorname{float32}(x_i\times gain)
\]

\[
b_i=\operatorname{float32}(a_i+bias)
\]

\[
out_i=\operatorname{float32}(\max(0,b_i)).
\]

This problem fits comparison well because elements are independent and all three operations execute in the exact same sequence per element.

### 11.1. Three-Pass Version

```typescript
function transformStages(
  input: Float32Array,
  gain: number,
  bias: number
): Float32Array {
  const n = input.length;
  const scaled = new Float32Array(n);
  const shifted = new Float32Array(n);
  const output = new Float32Array(n);

  for (let i = 0; i < n; i++) {
    scaled[i] = input[i] * gain;
  }

  for (let i = 0; i < n; i++) {
    shifted[i] = scaled[i] + bias;
  }

  for (let i = 0; i < n; i++) {
    output[i] = Math.max(0, shifted[i]);
  }

  return output;
}
```

The two buffers `scaled` and `shifted` are intermediate states used only by the immediate next step. If nothing outside observes them, we can try fusing.

### 11.2. Fused Version Preserving float32 Rounding Points

```typescript
function transformFused(
  input: Float32Array,
  gain: number,
  bias: number
): Float32Array {
  const output = new Float32Array(input.length);

  for (let i = 0; i < input.length; i++) {
    const scaled = Math.fround(input[i] * gain);
    const shifted = Math.fround(scaled + bias);
    output[i] = Math.max(0, shifted);
  }

  return output;
}
```

Why is `Math.fround` needed?

In the three-pass version, each write into a `Float32Array` **rounds the value to float32**. If the fused version kept intermediate calculations in `number` (using JavaScript's 64-bit binary float precision) and rounded only at the final output, results could differ. `Math.fround` reproduces **the two float32 storage boundaries** of the original pipeline.

This is an important lesson: a representation step that looks merely "temporary" can carry **rounding, clamping, or normalization semantics**. Dropping the buffer is fine, provided the required boundary effect is preserved.

### 11.3. Testing Special Values Too

```typescript
import { strict as assert } from "node:assert";

const input = new Float32Array([
  -10, -0, 0, 0.1, 1.5, 1000,
  NaN, Infinity, -Infinity,
]);

const stages = transformStages(input, 0.75, 0.25);
const fused = transformFused(input, 0.75, 0.25);

assert.equal(stages.length, fused.length);

for (let i = 0; i < stages.length; i++) {
  // Object.is distinguishes +0/-0 and treats NaN as equal to NaN.
  assert.ok(
    Object.is(stages[i], fused[i]),
    "Difference at index " + i
  );
}
```

This test catches subtle arithmetic semantic shifts. In production applications, you might choose to **reject `NaN`/`Infinity`** at the boundary instead of accepting them as normal data; using special values in tests is solely for analyzing conversion behavior.

## 12. Buffer and Traffic Cost Model

For \(N\) `float32` elements at 4 bytes each:

| Item | Three Passes | Fused |
| --- | --- | --- |
| Input buffer | \(4N\) bytes | \(4N\) bytes |
| `scaled` buffer | \(4N\) bytes | No |
| `shifted` buffer | \(4N\) bytes | No |
| Output buffer | \(4N\) bytes | \(4N\) bytes |
| Passes over data | 3 | 1 |
| Total logical read/write bytes across passes | Approx. \(24N\) bytes | Approx. \(8N\) bytes |
| Extra payload memory beyond input/output | \(8N\) bytes | 0 |

Explaining \(24N\):

1. Read input \(4N\), write `scaled` \(4N\).
2. Read `scaled` \(4N\), write `shifted` \(4N\).
3. Read `shifted` \(4N\), write output \(4N\).

Total \(6\times 4N=24N\) bytes of **logical accesses**. The fused version reads input and writes output: \(2\times 4N=8N\) bytes.

For \(N=1{,}000{,}000\), the two intermediate buffers use roughly **8 decimal MB of extra payload**. With much larger datasets or high request concurrency, the savings can be substantial.

**Do not treat \(24N\) and \(8N\) as guaranteed actual DRAM bytes transferred.** Buffers may stay in cache; write-allocate/write-back, prefetching, vectorization, and allocation strategies alter traffic at each tier. The table describes **code-level read/write work**, a clue to verify via profiling.

### 12.1. Peak Memory Differs from Total Bytes Allocated

Three buffers might not coexist at the same time in another design, or GC might reclaim them at different points. **Peak live memory** is the maximum bytes simultaneously retained, not total cumulative allocations over the program's lifetime.

The code in section 11 holds `scaled`, `shifted`, and `output` until the function returns, so all three buffer payloads can coexist. However, engine garbage collection and lifetime optimizations cannot be predicted precisely from TypeScript source alone.

## 13. Valid vs. Invalid Fusion Depends on Order and Side Effects

Consider the chain:

```typescript
const result = rows
  .filter(isEligible)
  .map(calculatePrice);
```

Rewritten as:

```typescript
const result = rows
  .map(calculatePrice)
  .filter(isEligible);
```

**Not equivalent in general.** Pricing in the second version runs even on rows meant to be excluded; it can throw exceptions, waste CPU, or trigger side effects. Moreover, `isEligible` in the two versions may be invoked on **different data types**.

Similarly, the following transformations usually **cannot be fused arbitrarily**:

- **Sort:** needs ordering relationships across elements; must materialize or use an appropriately pre-sorted algorithm/source.
- **Distinct/dedup:** requires a set of seen identifiers; cannot drop all state structures unless the source guarantees helpful properties.
- **Global average/normalization:** needs the sum or statistics of the entire set; may require two passes or retaining intermediate values.
- **Window/event time:** windows hold state and closing conditions; cannot be removed just to get a single loop.
- **Join:** needs an index/lookup structure or key-sorted sources.
- **Transaction/checkpoint:** commit/rollback boundaries have semantics independent of memory savings.
- **Audit:** if policy requires retaining a record of a validation step, removing it may violate audit requirements.

### 13.1. Pure Transformations and I/O

```typescript
// Example of what to avoid:
for (const row of rows) {
  const price = compute(row);
  await database.save(price);
  await email.sendConfirmation(row);
}
```

A loop with fewer intermediates **does not automatically make this workflow safe**. The DB save may succeed while email sending fails; retries may double-write or resend emails. Atomicity, idempotency, transaction/outbox, and decision order must be designed at the I/O boundary.

A cleaner organization:

```text
Validate data and permissions
    ↓
Compute decisions via pure functions / local workspace
    ↓
Verify result invariants
    ↓
Write transaction / outbox
    ↓
Dispatch side effects via retry/idempotency mechanisms
```

Here there are **multiple meaningful stages**, while redundant data copies *inside each stage* are avoided.

## 14. Streaming: No Need to Hold Entire Input in Memory

If a source provides millions of records, instead of loading everything into one array before processing, you can **consume incrementally**.

Concept:

```text
Data source (file/DB/queue)
  → decoder/validator
  → one valid record
  → filter + transform + aggregate
  → retain only required group/result state
```

An illustrative TypeScript async iterable:

```typescript
async function totalsFromStream(
  source: AsyncIterable<OrderLine>
): Promise<readonly OrderTotal[]> {
  const totals = new Map<string, Aggregate>();

  for await (const row of source) {
    if (row.status !== "confirmed") continue;

    const lineTotalMinor =
      row.unitPriceMinor * BigInt(row.quantity);

    const current = totals.get(row.orderId);

    if (current === undefined) {
      totals.set(row.orderId, {
        lineCount: 1,
        totalMinor: lineTotalMinor,
      });
    } else {
      current.lineCount++;
      current.totalMinor += lineTotalMinor;
    }
  }

  return finishTotals(totals);
}
```

The function avoids building an array of all `OrderLine`s merely to traverse them, **provided the source truly yields incrementally**. Still, the `Map` grows with the number of distinct `orderId`s. If nearly every line belongs to a separate order, aggregator memory can still be large.

### 14.1. Streaming Does Not Automatically Guarantee Small Memory

A source might buffer millions of records before returning an `AsyncIterable`. A decoder might materialize the whole file before yielding. A grouping table can grow large. Outputs requiring global sorting must either retain all results or use external sorting.

For end-to-end gains, control **data generation, layer buffers, backpressure, aggregation state volume, and output emission**.

### 14.2. When Can You Aggregate Without Holding Every Group?

If the source **is already sorted by `orderId`**, you can finish an order's total and emit it before reading the next order. Then grouping memory can stay near \(O(1)\), aside from a single-order buffer.

However, if the source is unsorted, never assume lines of the same order always appear adjacent. To reduce memory you can:

- Push group-by down to the database when appropriate.
- Externally sort by key and then stream.
- Hash-partition within bounded memory and merge results.
- Use streaming infrastructure with state stores and explicit time/window policies.

Each solution trades off I/O, latency, determinism, and data completeness.

## 15. Chunking and Backpressure: Controlled Peak Memory Reduction

**Chunking** splits input into blocks of bounded element count to manage buffers. Example:

```typescript
async function* toChunks<T>(
  source: AsyncIterable<T>,
  chunkSize: number
): AsyncGenerator<readonly T[]> {
  if (
    !Number.isSafeInteger(chunkSize) ||
    chunkSize < 1
  ) {
    throw new RangeError("Invalid chunkSize");
  }

  let chunk: T[] = [];

  for await (const item of source) {
    chunk.push(item);

    if (chunk.length >= chunkSize) {
      yield chunk;
      chunk = [];
    }
  }

  if (chunk.length > 0) {
    yield chunk;
  }
}
```

The function holds at most roughly `chunkSize` elements in **the buffer it creates**, hands off an array, and starts a new buffer. It does not deep-copy source objects.

Usage example:

```typescript
for await (const chunk of toChunks(source, 1000)) {
  // Process chunk before requesting the next chunk.
  await processChunk(chunk);
}
```

With a pull-based sequential consumer and a source respecting backpressure, this pattern limits in-flight chunks. However, **you cannot claim whole-pipeline memory is only 1000 elements**: the source, decoder, `processChunk`, and upstream/downstream queues may buffer separately.

### 15.1. Backpressure Is an End-to-End Contract

**Backpressure** means a slow consumer has a mechanism to slow the producer or bound waiting queues. If a source emits 100,000 events/s while a consumer handles 10,000, queues can grow endlessly.

Clarify:

- Queue bounds, batch sizes, and full-queue policies.
- Can the producer pause, retry, or shed load?
- Is data loss acceptable; what ordering must be preserved?
- Does a batch failure retry the whole batch and re-emit events?
- Can batches containing interdependent events execute in parallel?

Chunking addresses **unit of processing**; backpressure addresses **rate and queued volume**. The two concepts often pair together, yet do not replace each other.

## 16. Lazy Computation: Defers Work, Does Not Automatically Save Work

An **iterator/generator** can yield elements on demand instead of allocating all intermediate elements upfront.

```typescript
function* confirmedLines(
  rows: Iterable<OrderLine>
): Generator<OrderLine> {
  for (const row of rows) {
    if (row.status === "confirmed") {
      yield row;
    }
  }
}

function sumLineTotals(
  rows: Iterable<OrderLine>
): bigint {
  let total = 0n;

  for (const row of rows) {
    total += row.unitPriceMinor * BigInt(row.quantity);
  }

  return total;
}

const total = sumLineTotals(confirmedLines(rows));
```

Advantage: skips allocating `confirmed[]`. Trade-offs:

- Generators carry execution state and yield/next overhead.
- Iterating twice may recompute everything or fail because the source was consumed.
- If the source performs I/O or side effects, laziness shifts **execution timing** and failure conditions.
- A mutable source can change values between two passes.
- Iterators only avoid materialization; they do not automatically optimize physical layout or cache locality.

**Practical choice:** for hot kernels over millions of numeric elements, a direct loop over typed arrays can outperform layered iterators; for I/O-heavy streaming data, iterators can make control flow cleaner.

## 17. Zero-Copy, Views, and Aliasing: What Is the Cost of Saving a Copy?

Some APIs allow creating a **view** over the same data region instead of copying.

```typescript
const base = new Float32Array([10, 20, 30, 40, 50]);
const view = base.subarray(1, 4);
const copy = base.slice(1, 4);

view[0] = 999;

console.log(base[1]); // 999: view shares the buffer.
console.log(copy[0]); // 20: independent copy.
```

`subarray` avoids copying elements within the view range, yet **is not an independent snapshot**. Mutating `base` changes what `view` sees; mutating through `view` changes `base`.

`slice` allocates a new buffer with copied data, costing time and RAM while providing a clearer ownership boundary.

### 17.1. Zero-Copy Can Require Ownership Transfer

In some environments, an `ArrayBuffer` can be **transferred** from one worker to another. Once transferred per platform rules, the sender's buffer may be **detached**; the sender can no longer access that memory region as before. This cuts copies while clarifying ownership.

`SharedArrayBuffer` is a different case: multiple workers can access the same memory, requiring proper synchronization; it **does not automatically make data immutable or race-free**.

Never label every view "zero-copy safe." Always ask:

- Does anyone else still hold write permission to this region?
- What boundary establishes that the data is finalized?
- Can this memory be mutated or freed while a view still exists?
- Is an exact snapshot needed for rollback, audit, or response?

### 17.2. Shallow Copy vs. Deep Copy

`{ ...record }` copies only top-level properties; nested objects/arrays still share references. Likewise, `Array.from(records)` creates a new array without deep-cloning nested objects.

Do not describe those operations as creating full immutable snapshots unless nested values are already protected or intentionally shared.

## 18. One Canonical Representation per Phase, Not One Representation for the Whole System

A well-balanced design often chooses a **preferred representation per phase**:

```text
HTTP bytes / JSON
    ↓ parse + validate
Validated command/domain records
    ↓ server facts and business rules
Stable calculation inputs
    ↓ convert to numeric columns if worthwhile
Owned mutable workspace (SoA / AoS / ECS chunks)
    ↓ compute and verify invariants
Immutable/snapshot result
    ↓ project DTO allowlist + serialize
HTTP response
```

Conversions here sit at **meaningful boundaries**. Inside a large computation phase, avoid bouncing repeatedly between object ↔ array ↔ object.

### 18.1. Do Not Leak Memory Layout into APIs

The server might use:

```text
orderIds:  [ORD-1, ORD-2, ...]
totals:    [12000,  24000, ...]
statuses:  [1,      2, ...]
```

for columnar processing. Yet the API may need to return:

```json
{
  "items": [
    {
      "orderId": "ORD-1",
      "totalMinor": "12000",
      "currency": "VND",
      "status": "paid"
    }
  ]
}
```

This output is not a "redundant copy" if clients need an **exchange contract with explicit semantics, readable statuses, and proper read permissions**. Good optimization means **converting from internal layout to DTO once upon return**.

### 18.2. Do Not Use API DTOs as Computation Kernels When Unsuitable

If computing over millions of floats while every loop iteration reads JSON objects with string fields, converting values per element inside the hot loop costs CPU and hurts cache use.

Once you have a trusted source, you can convert **once** to typed arrays/SoA, run multiple numeric passes, and convert back to DTOs only at the response boundary. Initial conversion cost should be weighed against reuse count.

## 19. AoS, SoA, and ECS: Optimizing Both Layout and Lifecycle

Reducing representation conversions connects directly to **memory layout**.

| Layout | Advantage | Conversion / Sync Risk |
| --- | --- | --- |
| **AoS** | Fields of one record sit together | Column scans may load many unused fields |
| **SoA** | Contiguous scan of values in the same field | All columns must keep matching entity count/order on add/delete |
| **AoSoA** | Blocks of column strips, potentially SIMD-friendly | Tail block handling, more complex indexing |
| **Sparse set + dense values** | Fast active iteration and ID lookup | `ID → dense index` table must update on swap/compaction |
| **ECS archetype/chunk** | Groups entities by component set, processes per chunk | Adding/removing components may move entities across chunks |

### 19.1. A Derived Copy Can Be a Sound Choice

Suppose an ECS keeps `Position` and `Velocity` in a hot SoA region, while `displayName` and history live in a cold data store. Those are **two representations serving two needs**. There is no need to cram every field into one object and repeatedly split it apart every frame.

However, if you store one copy of `Position` in UI objects and another in numeric buffers simultaneously, you need a **source-of-truth rule**: who owns the latest data, when updates occur, and when UI snapshots are published?

Often a good option is:

- Update positions in an **explicitly owned numeric workspace**.
- Complete a frame or transaction.
- Build a **snapshot/projection** for the UI only when needed.
- Never allow the UI to mutate computation buffers directly unless a strict coordination contract exists.

### 19.2. Localizing Does Not Automatically Equal Reducing State

An SoA layout may contain more arrays than AoS. Yet those arrays are **one normalized representation**, not independent competing snapshots. Truly redundant state occurs when the same information sits in multiple places free to mutate independently without synchronization rules.

## 20. Sorting, Grouping, and Materialized Views: When Should Intermediates Stay?

Not every intermediate is an anti-pattern.

### 20.1. Sort

To sort an unordered list, a program typically must retain data, indices, or temporary buffers. External sorting helps when datasets are too large.

If results serve multiple consumers requiring stable ordering, a materialized sorted view can cut repeated sorting costs—provided **invalidation/refresh** rules exist when the source changes.

### 20.2. Group-by

A `Map` holding aggregates is necessary state when grouping interleaved keys from a source. It can be replaced by simpler streaming if the source **is already sorted by grouping key**, or by database aggregation.

Source guarantees determine whether groups can be emitted on the fly. Never claim \(O(1)\) memory if a group's keys can reappear at the end of the stream.

### 20.3. Materialized View

A precomputed and persisted aggregate can be an **intentional derived state** for fast reads. It adds sync and versioning obligations yet can be well worth it.

Specify:

- Which source data builds the view?
- Is the view updated synchronously or eventually consistent?
- Which calculation version/policy applies?
- On failure, can the view remain in a partial state?
- Do users tolerate update lag?

Reducing intermediate state does not forbid caches or materialized views; it means **every copy has an explicit purpose, owner, and consistency policy**.

## 21. Immutable at the Boundaries, Mutable in the Workspace

An organization fitting DOP:

```mermaid
flowchart LR
    A["Validated input snapshot"] --> B["Single-owner mutable workspace"]
    B --> C["Local compute, filter, merge, transform"]
    C --> D["Check postconditions"]
    D --> E["Package result for publication"]
    E --> F["Output snapshot/DTO"]
```

Properties:

- Nothing outside holds mutable references to the active workspace.
- Functions may use **internal** mutable counters, temporary buffers, `Map`s, or typed arrays.
- Results are published only after postconditions pass.
- If a step fails, the workspace can be discarded instead of leaking half-baked state.
- For real transactions, storage-layer transactions/rollbacks are still required, not just an in-RAM workspace.

### 21.1. Do Not Mistake Local Mutation for Atomicity

A function updating 100,000 elements in place might throw at element 80,000. At that point, the first 79,999 elements have changed, even under a single write owner.

If the contract requires **all-or-nothing**, you need to:

1. Compute into a separate result buffer, validate, and swap/return.
2. Or record a change/undo log sufficient to roll back.
3. Or rely on a transaction provided by the storage engine.
4. Or split into small commit units with explicitly published partial status.

A copied buffer in that case **is not pointless waste**, but a mechanism protecting consistency.

### 21.2. Pure APIs Do Not Require Creating Endless Copies

A module can expose a pure function like:

```typescript
type Summary = Readonly<{
  count: number;
  total: bigint;
}>;

function summarize(
  lines: readonly OrderLine[]
): Summary {
  let count = 0;
  let total = 0n;

  for (const line of lines) {
    if (line.status !== "confirmed") continue;
    count++;
    total +=
      line.unitPriceMinor * BigInt(line.quantity);
  }

  return { count, total };
}
```

The function uses two local mutable variables, yet **neither alters inputs nor produces externally observable side effects**. This aligns with data-oriented programming goals and is easy to test.

## 22. Measuring Impact: Total Time, Peak Memory, and Throughput

A fusion change may cut allocations without improving runtime if the bottleneck sits in the database or network. Conversely, a small change on a hot path can have large effects when executed millions of times.

### 22.1. Metrics to Measure

| Metric | Question |
| --- | --- |
| **End-to-end latency** | Is the whole task faster? |
| **Kernel throughput** | Do elements/s or useful bytes/s increase? |
| **Allocation count** | Are fewer arrays/objects/buffers created? |
| **Peak live/heap memory** | Does peak memory drop? |
| **GC pauses** | Does garbage collection pause time decrease? |
| **Cache misses/bandwidth** | Is unnecessary data traffic reduced? |
| **CPU instructions/cycles** | Did branching/typing overhead rise inside the fused loop? |
| **Correctness** | Are results, ordering, errors, and invariants preserved? |

### 22.2. A Microbenchmark Avoiding Data Generation Inside Each Trial

```typescript
function bench(
  label: string,
  run: () => readonly OrderTotal[],
  repetitions: number
): void {
  if (
    !Number.isSafeInteger(repetitions) ||
    repetitions < 1
  ) {
    throw new RangeError("Invalid repetitions");
  }

  let checksum = 0n;

  // Minimal warm-up, not yet enough for strict conclusions.
  for (let i = 0; i < 3; i++) {
    checksum += BigInt(run().length);
  }

  const start = performance.now();

  for (let i = 0; i < repetitions; i++) {
    const result = run();
    checksum += BigInt(result.length);
    checksum += result[0]?.totalMinor ?? 0n;
  }

  const elapsed = performance.now() - start;
  console.log({
    label,
    milliseconds: elapsed,
    checksum: checksum.toString(),
  });
}

bench(
  "intermediates",
  () => totalsWithIntermediates(rows),
  100
);

bench(
  "fused",
  () => totalsFused(rows),
  100
);
```

This is merely a **timing harness**; a four-row `rows` dataset is far too small to represent heavy workloads. For real measurements:

- Generate representative datasets **outside** the timed region without altering inputs between variants.
- Run multiple trials and alternate execution order to reduce cache/JIT bias.
- Record medians and dispersion, never a single run.
- Test few vs. many groups and varying `confirmed` ratios.
- Use runtime memory/profiler tools to measure allocations, heap, and GC.
- Verify results with independent tests, not just length checksums.
- Separate pure compute time from database reads, JSON conversion, and response sending.

### 22.3. Never Build an Entire Argument on One Number

If a fused version is 10% faster in a microbenchmark yet harder to maintain, the impact may be negligible for a job running a few times a day. If that change cuts peak memory enough to prevent out-of-memory crashes under concurrent load, that benefit can outweigh speed.

**Holistic evaluation:** correctness, operability, understandability, security, and performance on real workloads.

## 23. When Optimization Hurts Debugging: Keep Observability Without Duplicating All Data

Removing intermediate arrays can remove convenient places to set breakpoints or inspect state. You do not need to keep all intermediates just for debugging; cheaper observability exists:

- **Condition counters:** total input, valid, filtered out, grouped.
- **Error codes with path and code:** used when data is rejected at boundaries.
- **Stage metrics:** parse, validate, compute, serialize durations.
- **Request/correlation IDs:** link logs without dumping full payloads.
- **Bounded sampling:** store a few sanitized records when permitted.
- **Purposeful checkpoints:** only when business or recovery requires them.
- **Trace ID and policy version:** explain which rules produced an output.

### 23.1. Example Returning Both Results and Statistics

```typescript
type SummaryDiagnostics = Readonly<{
  inputLines: number;
  acceptedLines: number;
  distinctOrders: number;
}>;

type SummaryResult = Readonly<{
  totals: readonly OrderTotal[];
  diagnostics: SummaryDiagnostics;
}>;

function totalsWithDiagnostics(
  rows: readonly OrderLine[]
): SummaryResult {
  const totals = new Map<string, Aggregate>();
  let acceptedLines = 0;

  for (const row of rows) {
    if (row.status !== "confirmed") continue;

    acceptedLines++;
    const amount =
      row.unitPriceMinor * BigInt(row.quantity);
    const current = totals.get(row.orderId);

    if (!current) {
      totals.set(row.orderId, {
        lineCount: 1,
        totalMinor: amount,
      });
    } else {
      current.lineCount++;
      current.totalMinor += amount;
    }
  }

  return {
    totals: finishTotals(totals),
    diagnostics: {
      inputLines: rows.length,
      acceptedLines,
      distinctOrders: totals.size,
    },
  };
}
```

We can track counts across stages **without keeping `confirmed[]` and `priced[]`**.

Depending on the application, `diagnostics` can go to logs/metrics rather than public API responses. Never log financial data, tokens, PII, or sensitive payloads outside security policy.

## 24. Common Pitfalls

**"Fewer variables means less state."** No. Short-lived local variables can be safe; a global cache mutated from many places is the state that becomes hard to control.

**"Every intermediate array is wasteful."** No. Sorting, checkpointing, transaction snapshots, validation, and rollback may require materialization.

**"Fusion always preserves semantics."** No. Reordering filter/map, exception behavior, laziness, and numeric rounding can alter behavior.

**"Switching money to `number` for speed is fine."** No. Monetary values need exact units and precision; `bigint`/decimal may be mandated by contract.

**"Typed arrays are always immutable."** No. Their elements are typically mutable; `subarray` even shares backing memory with the source.

**"Zero-copy is always safer."** No. Zero-copy can leak writable aliases or expose mutations before consumption finishes.

**"No temporary arrays means no allocations."** No. `Map`s, result objects, generators, closures, wrappers, and serializers still allocate.

**"Streaming means O(1) memory."** No. Group-by state, source buffers, queues, and output sorts can still scale with record/key counts.

**"All transformations can run in a single pass."** No. Global normalization, sorting, joins, transactions, and dependent algorithms may require multiple passes or state.

**"Making each step a pure function always requires creating new arrays."** No. Pure rule functions can be called inside a fused loop; contract clarity does not mandate intermediate allocations.

**"SoA reduces copies so it is guaranteed faster."** SoA is a **data layout**, not an automatic reduction in materialization. Converting AoS ↔ SoA every frame can cost more than it saves.

**"Fusion removes the need for transactions."** No. Correctness when writing databases or calling external services requires dedicated transactions, idempotency, and recovery mechanisms.

**"Measuring throughput is enough to prove optimization success."** No. Peak memory, latency, GC, correctness, observability, and operations must also be verified.

## 25. Checklist Before Removing an Intermediate Step

| Question | What to Verify |
| --- | --- |
| **Meaning** | Is this intermediate business data, a validation result, or merely a temporary array? |
| **Boundary** | Does it block untrusted input, protect read permissions, or ensure a transaction? |
| **Ownership** | Who holds references and mutates data? Does dropping a copy create a writable alias? |
| **Identity** | Are ID mappings, tenant scope, and lineage lost during merging/filtering? |
| **Units** | Are numeric conversions, currency, timestamps, and rounding semantics preserved? |
| **Ordering** | Does filter/compute/sort/reduction order change outputs or errors? |
| **Determinism** | Are clocks, external state, randomness, event order, and reference data involved? |
| **Large data** | Can it stream/chunk? Does aggregation state grow unboundedly? |
| **Representation** | Are we converting AoS/SoA/DTO repeatedly without adding value? |
| **Reuse** | Is a copy/materialized view read repeatedly actually wasted cost? |
| **Errors** | If a step fails mid-way, does partial output leak or rollback become impossible? |
| **Measurement** | Have total time, allocations, GC, peak memory, and equivalent benchmarks been measured? |
| **Maintainability** | Does fusion keep rules clear and testable, or create one giant obscure function? |

If an array exists only to be iterated once right after creation, introduces no new contract, and is unobserved externally, it is a **good candidate** to eliminate. If it exists to protect invariants or ownership, keep it or replace it with an equivalent safeguard.

## 26. Practice Exercises

### Exercise 1: Find Removables Intermediates

A function contains:

```typescript
const active = users.filter((x) => x.active);
const ages = active.map((x) => x.age);
const sum = ages.reduce((s, x) => s + x, 0);
```

**Requirement:** Rewrite as a single loop; state conditions for equivalence and when the three-step version remains reasonable.

**Hint:** Iterate `users`, check `active`, and accumulate `age`. Assumes `users` stays stable during iteration, `age` is a valid number, and there are no side effects. For floats, preserve addition order to minimize rounding differences.

### Exercise 2: Keep or Drop the DTO?

The backend uses `OrderRecord` containing `orderId`, `totalMinor`, `customerId`, `internalRiskScore`, and `internalNote`. The API may return only order ID and total amount.

**Requirement:** Should `OrderRecord` be returned directly to avoid one projection? Design the DTO and explain currency units.

**Hint:** Keep an allowlist projection returning only permitted fields; `bigint` can serialize as a decimal string paired with a currency code. This is a semantic and security boundary.

### Exercise 3: Cost of Three float32 Buffers

For \(N=2{,}000{,}000\) `float32` numbers, a pipeline creates `scaled`, `shifted`, and `output` besides `input`.

**Requirement:** Calculate total payload of the two intermediate buffers to remove and logical read/write bytes under three-pass vs. fused models.

**Hint:** Each intermediate buffer is \(N\times 4=8\) MB; removing two saves 16 MB of payload. Three passes read/write \(24N=48\) MB; fused is roughly \(8N=16\) MB. These are not directly measured DRAM bytes.

### Exercise 4: Preserving float32 Rounding

Two passes write into `Float32Array`:

```typescript
tmp[i] = input[i] * gain;
out[i] = tmp[i] + bias;
```

**Requirement:** Write a single pass without creating `tmp` while preserving the rounding point introduced by storing into `tmp`.

**Hint:** Use `Math.fround(input[i] * gain)` before adding `bias` and writing to output.

### Exercise 5: Streaming Group-By Can Lose Groups

A stream contains:

```text
(orderId=A, amount=10)
(orderId=B, amount=20)
(orderId=A, amount=30)
```

**Requirement:** Explain why seeing `B` does not let you conclude group `A` is finished. Propose source conditions or techniques for bounded-memory grouping.

**Hint:** Requires a source sorted by `orderId`, or managing open groups via a Map/state store, external sort, or partitioning.

### Exercise 6: Aliasing from subarray

```typescript
const source = new Uint8Array([1, 2, 3, 4]);
const sliceView = source.subarray(1, 3);
sliceView[0] = 99;
```

**Requirement:** Predict `source` after the assignment; explain when `subarray` fits and when `slice` is needed.

**Hint:** `source[1]` becomes 99 because the view shares the buffer. If an independent snapshot with separate ownership is needed, use a copy.

### Exercise 7: Fusion Must Not Change Exception Semantics

A `map` step can throw on invalid values; `filter` excludes ineligible rows.

**Requirement:** Analyze differences between `filter().map()` and `map().filter()` regarding exceptions, computation counts, and call order.

**Hint:** Excluded rows never reach `map` in the filter-first version, yet can still throw errors in the map-first version.

### Exercise 8: Choosing a Representation for a Hot Kernel

An application stores particles as objects for UI editing, while physics runs 120 times/second across hundreds of thousands of particles.

**Requirement:** Propose an object → SoA/typed-array conversion boundary, a UI snapshot mechanism, and rules avoiding synchronization across two independent mutable copies.

**Hint:** Convert once at simulation start, treat numeric workspace as truth while running, and periodically project UI snapshots; all UI edits go through validated commands.

### Exercise 9: When Are Intermediate Snapshots Needed?

A batch job updates 100,000 records and encounters an error at record 80,000.

**Requirement:** Why can fusing everything into one mutable loop leak partial results? Propose a way to achieve all-or-nothing.

**Hint:** Use a separate result buffer then validate/commit, a rollback log, or storage-layer transactions. Never delete a snapshot just to save RAM when it enforces a contract.

### Exercise 10: Computing End-to-End Cost

A fused version cuts kernel time by 40%, yet the kernel accounts for only 5% of total request time while 95% is I/O.

**Requirement:** Estimate total time reduction assuming other parts stay constant, and state what else must be measured.

**Hint:** New time is \(0.95+0.05\times 0.6=0.98\) of old time, only about a **2%** reduction. Measure latency, GC, peak memory, and concurrent request load.

### Exercise 11: Failing to Maintain Backpressure

A producer receives 50,000 events/s while a consumer handles 10,000 events/s. The queue is unbounded.

**Requirement:** Calculate queue growth rate assuming zero loss, and propose an appropriate backpressure contract.

**Hint:** Queue grows by 40,000 events/s. Bound buffers, pause producer, scale consumers, or apply a well-defined load-shedding policy.

### Exercise 12: Evaluating a Materialized View

A dashboard continually reads daily revenue totals; recomputing from hundreds of millions of events takes a long time.

**Requirement:** Should a pre-aggregated view be persisted even though it introduces derived state? List accompanying contracts.

**Hint:** A view can fit if read speedup outweighs update cost; specify versioning, sync policy, acceptable lag, lineage, and duplicate-event handling.

## 27. Takeaways

**Reducing intermediate state and representation conversions means cutting data storage and movement that add no value**, not deleting every stage.

- **Preserve meaningful boundaries:** validation, authorization, domain invariants, transactions, ownership, and DTOs are system safeguards.
- **Eliminate redundant copies inside each phase:** a `filter → map → reduce` chain can fuse when semantics match, and massive datasets can stream/chunk.
- **Respect mandatory conversions:** JSON ↔ domain, `bigint` ↔ string, and float32 rounding carry explicit contracts.
- **Distinguish array count from truth count:** SoA has multiple columns yet remains one unified representation; two independently mutable copies are what diverge.
- **Keep mutable workspaces single-owner:** local counters and buffers compute fast without making external state hard to reason about; if atomicity is needed, add proper snapshots/commits.
- **Never optimize blindly:** fewer allocations do not guarantee lower total runtime; measure peak memory, cache/GC, throughput, and end-to-end latency.
- **Never trade away correctness:** business ordering, arithmetic precision, duplicate events, permissions, and determinism must be verified before and after optimization.

That is a core design principle of **DATA_ORIENTED_PROGRAMMING**: express data and contracts cleanly; organize processing so values are created, used, and published **at the exact moments needed**; and choose layouts, batching, ECS, or SIMD based on actual workloads. Done well, a program achieves **fewer hard-to-control states** and **lower allocation and data-movement overhead**, while remaining easy to test and maintain.
