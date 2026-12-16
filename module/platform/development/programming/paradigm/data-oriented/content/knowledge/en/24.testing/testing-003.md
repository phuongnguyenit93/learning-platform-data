# Property-Based Testing and Data Generation

When migrating a system from a list of objects to data columns, from a sequential loop to multiple workers, or from an old storage model to a new ECS layout, the key question is not merely **"does this example pass?"**. The broader question is: **"for every valid input permitted by the contract, which properties must still hold?"**.

An example-based test can confirm that three records convert to SoA and read back with the exact values. Yet real bugs may only appear when the collection is empty, has a single element, has many duplicate IDs, an entity is removed via swap-remove, numbers are negative, data is reordered, or two processing steps finish in a different order. **Property-based testing (PBT)** addresses part of this problem by **describing laws that must hold**, **generating many inputs**, and **shrinking counterexamples** when a law is violated.

This lesson belongs to the **Testing** chapter of the **DATA_ORIENTED_PROGRAMMING** module. Following the module's orientation, we put data contracts first, reduce uncontrolled mutable state, separate processing from representation shape, and then consider locality, ECS, batching, and SIMD based on measurements. PBT is especially useful for proving that **representation optimizations or execution-order changes do not accidentally change data semantics**. Even so, PBT **is not formal proof**: a few thousand random cases are not equivalent to exhaustively checking the entire input space.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **example-based testing**, PBT, fuzzing, property checking, and formal verification.
2. Turn a data contract into **invariants**, round-trip properties, algebraic laws, metamorphic relations, and reference models.
3. Design **generators** that both produce valid data and deliberately test contract violations.
4. Explain **seed, replay, shrinking, distribution, preconditions**, and why a good generator matters as much as assertions.
5. Write a deterministic data generator and minimal TypeScript test runner for self-practice.
6. Test **AoS ↔ SoA**, row permutations, column updates, index range splitting, and keyed aggregation.
7. Use **state-machine/model-based testing** for insert/remove/lookup structures with shifting indices.
8. Test serialization, IDs, null/missing values, floating-point errors, batch runs, and concurrency.
9. Evaluate **meaningful coverage** rather than looking only at generated case counts or a pass rate.
10. Save minimal counterexamples and add regression tests after fixing bugs.

## 2. From One Example to a Property

Example-based testing describes points in the input space:

~~~typescript
// Single example, readable but does not cover many situations.
const values = [2, 5, 9];
const result = values.map(x => x * 2);
if (JSON.stringify(result) !== JSON.stringify([4, 10, 18])) {
  throw new Error("Wrong result");
}
~~~

A property speaks about **a set of inputs**:

> For any safe-integer array generated within the specified domain, doubling each element **does not change the length**, and the element at position `i` must equal twice the input element at `i`, provided the result stays within the safe integer domain.

~~~text
Example:
  input = [2, 5, 9]       → output = [4, 10, 18]

Property:
  for all xs in valid domain:
      len(mapDouble(xs)) = len(xs)
      for all i: out[i] = 2 * xs[i]
~~~

The shift is not about replacing three elements with three thousand elements. We have moved from **one memorized result** to **a law verifiable across many datasets**.

### How Does PBT Work?

~~~mermaid
flowchart TD
    A["Contract and properties"] --> B["Generator creates inputs"]
    B --> C["Run system under test"]
    C --> D{"Does property hold?"}
    D -->|Yes| E["Continue cases / collect distribution stats"]
    D -->|No or exception| F["Save seed + case"]
    F --> G["Shrinker finds smaller counterexample"]
    G --> H["Regression test and bug fix"]
    E --> I["Result after chosen number of trials"]
~~~

**Random generation does not replace defining expected behavior.** The generator produces situations; the property/oracle decides right from wrong. If an assertion only checks "did not throw an exception", the test can miss dropped IDs or swapping two columns.

## 3. Five Sources of Properties in Data-Oriented Design

| Source | Question | Example |
| --- | --- | --- |
| **Invariant** | What must always remain true? | Every SoA column has the same row count; IDs are unique. |
| **Round-trip** | Does converting back and forth preserve meaning? | `decode(encode(snapshot)) ≡ snapshot`. |
| **Algebraic law** | How do two transformations relate? | Filtering by `A AND B` equals filtering A then filtering B, when predicates are pure. |
| **Metamorphic relation** | If input changes in a controlled way, how must output change? | Row permutation does not change per-ID totals. |
| **Reference/differential model** | Does the optimized version match an independent, simpler, more trusted model? | Sparse set compared against `Map<id,value>`. |

In addition, **state-machine testing** describes command sequences and invariants after **each step**, instead of checking only the final result. This is a vital tool for ECS, caches, collections, and data with ownership.

## 4. Define the Input Domain Before Generating

A good property always has an **applicability domain**. For example:

\[
\forall x\in D,\quad P(x).
\]

If `D` is "all JavaScript numbers", then `NaN`, `Infinity`, `-0`, values outside safe integers, and unexpected values can appear. If the system only accepts **finite coordinates** and **positive 32-bit integer IDs**, state that explicitly:

~~~text
id: integer in [1, 2^31 - 1]
x: finite binary64
vx: finite binary64
No two elements share the same id.
~~~

**Two different test groups:**

- **Valid input generation:** every generated input satisfies the contract; the system must handle it correctly.
- **Invalid input generation:** deliberately constructs specific errors; boundary validators must reject in a controlled manner.

Do not generate arbitrary data and discard 99.99% of cases with an `assume(valid(x))` condition. Such tests are slow and make it hard to tell whether important data regions were ever reached.

### Constructing Valid Data by Structure

To generate a list of unique IDs, a good approach is creating `[1,2,...,n]` and **shuffling**, rather than generating random IDs one by one and constantly discarding duplicates. To generate valid dates, construct from a controlled instant rather than concatenating random date strings and hoping the parser accepts them.

## 5. A Generator Is Not Just a Function Calling `Math.random()`

A quality generator needs to demonstrate:

1. **Valid data types and domains**: never accidentally generate nonsensical states.
2. **Distribution**: do not only produce "average" values.
3. **Boundary cases**: empty, singleton, chunk size ±1, small/large values.
4. **Field correlations**: `entityId` aligned across columns; `end ≥ begin`; version tied to schema.
5. **Reproducibility**: same seed and configuration produce the same case sequence in the same implementation.
6. **Generation cost**: do not allocate millions of objects per test when only hunting logic bugs.
7. **Shrinkability**: generated data should have a way to simplify down to an understandable counterexample.

### Distribution Does Not Need to Be Strictly Uniform

For testing, we sometimes **intentionally bias** toward bug-prone cases:

~~~text
Array sizes:
  0, 1, 2, 31, 32, 33, 63, 64, 65, large sizes

Values:
  0, -1, 1, valid min/max, random values

Key distributions:
  all identical, all distinct, one hot key, near-uniform
~~~

For data proven to have a narrow domain, distributions concentrated near boundaries are often more useful than generating random floats scattered across the entire floating-point universe.

## 6. Seed: Reproducing the Exact Failing Test Run

To reproduce a counterexample, record at least:

- Generator **seed**.
- **Generator code / test framework version**, since generation algorithms can change.
- **Case index or replay path** if the runner reuses the same PRNG state across cases.
- **The shrunk counterexample value** as a fixture/regression test.
- Parameters such as trial count, size bounds, and runtime configuration.

Two machines using the same seed but **different generators or runtime versions** do not automatically produce the exact same dataset. Therefore **saving the minimal counterexample directly** remains more important than saving only the seed.

### Pseudorandom Is Not Cryptographic Random

In this lesson, we use a small PRNG for deterministic tests. It is **unsuitable for generating tokens, secret keys, or security IDs**. The distribution quality of a test generator must be observed, not inferred from the word "random".

## 7. TypeScript: A Deterministic PRNG for Practice

The code snippets in sections 7–19 can be placed sequentially into **one file `property-demo.ts`**. The examples use TypeScript with no external test library dependencies. They illustrate the principles; a dedicated PBT library typically offers richer generators, shrinking, and coverage reporting.

~~~typescript
class Rng {
  private state: number;

  constructor(seed: number) {
    if (!Number.isSafeInteger(seed)) {
      throw new Error("Seed must be a safe integer");
    }
    // Xorshift32 must not be initialized with state 0.
    this.state = (seed >>> 0) || 0x9e3779b9;
  }

  nextU32(): number {
    let x = this.state;
    x ^= x << 13;
    x ^= x >>> 17;
    x ^= x << 5;
    this.state = x >>> 0;
    return this.state;
  }

  int(min: number, max: number): number {
    if (!Number.isSafeInteger(min) ||
        !Number.isSafeInteger(max) ||
        min > max || max - min + 1 > 1_000_000) {
      throw new Error("Invalid or oversized integer range");
    }
    const width = max - min + 1;
    return min + (this.nextU32() % width);
  }

  shuffle<T>(values: readonly T[]): T[] {
    const out = [...values];
    for (let i = out.length - 1; i > 0; i--) {
      const j = this.int(0, i);
      [out[i], out[j]] = [out[j], out[i]];
    }
    return out;
  }
}

const rngExample = new Rng(12345);
console.log(rngExample.int(0, 10)); // Deterministic given code + seed.
~~~

**Limitation:** computing `nextU32() % width` can introduce **modulo bias** when `width` does not divide `2^32`. This demo does not rely on a perfectly uniform distribution to prove probabilities; a dedicated framework should use proper sampling and provide generator statistics. `xorshift32` is also not a cryptographic PRNG.

Do not use `Math.random()` in properties needing replay unless seed control is available; standard `Math.random()` exposes no controllable seed in the standard API.

## 8. TypeScript: Minimal Test Runner and How to Read Results

We write a runner that checks many cases, stops on a failing case, and tries **shrinking** if provided. A property returns `true` when it holds; returning `false` or throwing an exception counts as a failure.

~~~typescript
type Generator<T> = (rng: Rng) => T;
type Property<T> = (value: T) => boolean;
type Shrinker<T> = (value: T) => readonly T[];

function violates<T>(property: Property<T>, value: T): boolean {
  try {
    return property(value) !== true;
  } catch {
    return true;
  }
}

function assertProperty<T>(
  name: string,
  seed: number,
  trials: number,
  generate: Generator<T>,
  property: Property<T>,
  shrink?: Shrinker<T>
): void {
  if (!Number.isSafeInteger(trials) || trials < 1) {
    throw new Error("trials must be positive");
  }
  const rng = new Rng(seed);

  for (let trial = 0; trial < trials; trial++) {
    const value = generate(rng);
    if (!violates(property, value)) continue;

    let counterexample = value;
    if (shrink !== undefined) {
      // Greedy shrinking only, not global minimum search.
      for (let attempt = 0; attempt < 200; attempt++) {
        const smaller = shrink(counterexample)
          .find(x => violates(property, x));
        if (smaller === undefined) break;
        counterexample = smaller;
      }
    }
    throw new Error(
      name + " FAILED; seed=" + seed +
      "; trial=" + trial +
      "; counterexample=" + JSON.stringify(counterexample)
    );
  }
  console.log(name + ": PASS, trials=" + trials);
}
~~~

**Limitations of the educational runner:**

- It does not report the original exception details if the property throws; a real framework should preserve the stack trace and shrink path.
- `JSON.stringify` does not faithfully represent `BigInt`, `NaN`, `Infinity`, `-0`, typed arrays sharing buffers, or cyclic graphs; real fixtures need a suitable serializer.
- Shrinking is capped at 200 steps, picking the first candidate that still fails; it does not guarantee a strict global minimum.
- Does not support coverage classification, parallel runs, asynchronous properties, or timeouts.
- Seed and run are reproducible **only if generator code and call order stay unchanged**.

**Note:** a failing property can be a **software bug**, a **bug in the test oracle**, or **a generator violating a precondition**. Do not immediately patch the algorithm under test before classifying the root cause.

## 9. Shrinking: Finding Small Bugs Instead of Staring at 10,000 Elements

A counterexample with 600 events across 17 command types is hard to investigate. If it can be shrunk to:

~~~text
insert(id=7)
remove(id=7)
insert(id=9)
~~~

the bug is usually much clearer. **Shrinking** tries to find a **simpler input that still causes the property to fail**.

### Shrinking Strategy for Arrays

~~~typescript
function shrinkArrayChunks<T>(
  values: readonly T[]
): readonly (readonly T[])[] {
  if (values.length === 0) return [];
  const candidates: T[][] = [];

  let chunkSize = Math.ceil(values.length / 2);
  while (chunkSize >= 1) {
    for (let start = 0; start < values.length; start += chunkSize) {
      const end = Math.min(values.length, start + chunkSize);
      const candidate = [
        ...values.slice(0, start),
        ...values.slice(end)
      ];
      if (candidate.length < values.length) {
        candidates.push(candidate);
      }
    }
    chunkSize = Math.floor(chunkSize / 2);
  }
  return candidates;
}
~~~

This function tries **removing contiguous slices**. It does not alter individual element values; a better shrinker can also shrink numbers toward 0, shorten strings, drop fields, and simplify operations.

**Mandatory requirement:** the shrinker must stay within the data domain the property intends to test. When testing a world with unique IDs, shrinking by deleting elements preserves uniqueness; arbitrarily changing an ID could create duplicates and turn an algorithm bug into a generator bug.

## 10. Case Study: Converting AoS to SoA

We must preserve identity and values across conversion:

~~~text
AoS:
  [{id: 2, x: 1.5, vx: 0.5},
   {id: 1, x: 4.0, vx: -1}]

SoA:
  ids = [2, 1]
  x   = [1.5, 4.0]
  vx  = [0.5, -1.0]
~~~

Key properties:

1. All columns have the **same length**.
2. Each row consists of fields belonging to the **same ID**.
3. All IDs are valid and **unique**.
4. Reading back from SoA yields the **exact values** of each record.
5. Synchronously reordering rows does not change state **by ID**.
6. Pure computations on AoS and SoA are equivalent over the published numeric domain.

## 11. TypeScript Code: Two Representations and Validator

~~~typescript
type Particle = Readonly<{
  id: number;
  x: number;
  vx: number;
}>;

type Columns = Readonly<{
  ids: Int32Array;
  x: Float64Array;
  vx: Float64Array;
}>;

function checkParticle(p: Particle): void {
  if (!Number.isSafeInteger(p.id) ||
      p.id <= 0 || p.id > 0x7fffffff ||
      !Number.isFinite(p.x) ||
      !Number.isFinite(p.vx)) {
    throw new Error("Particle has invalid ID or number");
  }
}

function toColumns(rows: readonly Particle[]): Columns {
  const ids = new Int32Array(rows.length);
  const x = new Float64Array(rows.length);
  const vx = new Float64Array(rows.length);
  const seen = new Set<number>();

  for (let i = 0; i < rows.length; i++) {
    const row = rows[i];
    checkParticle(row);
    if (seen.has(row.id)) throw new Error("Duplicate ID");
    seen.add(row.id);

    ids[i] = row.id;
    x[i] = row.x;
    vx[i] = row.vx;
  }
  return { ids, x, vx };
}

function toRows(cols: Columns): Particle[] {
  const n = cols.ids.length;
  if (cols.x.length !== n || cols.vx.length !== n) {
    throw new Error("Column row counts do not match");
  }

  const rows: Particle[] = [];
  const seen = new Set<number>();
  for (let i = 0; i < n; i++) {
    const row = {
      id: cols.ids[i],
      x: cols.x[i],
      vx: cols.vx[i]
    };
    checkParticle(row);
    if (seen.has(row.id)) throw new Error("Duplicate ID");
    seen.add(row.id);
    rows.push(row);
  }
  return rows;
}
~~~

`Int32Array` is used here only because the ID contract specifies positive integers **not exceeding `2^31−1`**. If business IDs are UUIDs or 64-bit integers, switching to `Int32Array` can lose identity; choose an appropriate representation rather than narrowing types to "optimize".

In TypeScript, `Readonly<Columns>` only prevents reassigning **field references** at the type level. The typed arrays themselves can still be written; concurrent safety requires runtime ownership/snapshots.

## 12. Structural Generator for Valid Data

We generate small counts, unique IDs, and numbers with exact binary representation using multiples of `1/4`:

~~~typescript
function genParticles(rng: Rng): readonly Particle[] {
  const n = rng.int(0, 35);
  const ids = rng.shuffle(
    Array.from({ length: n }, (_, i) => i + 1)
  );
  return ids.map(id => ({
    id,
    x: rng.int(-1000, 1000) / 4,
    vx: rng.int(-100, 100) / 4
  }));
}

function sameRows(
  a: readonly Particle[],
  b: readonly Particle[]
): boolean {
  return a.length === b.length &&
    a.every((p, i) =>
      p.id === b[i].id &&
      Object.is(p.x, b[i].x) &&
      Object.is(p.vx, b[i].vx)
    );
}

assertProperty(
  "AoS -> SoA -> AoS preserves order and values",
  0x12345678,
  800,
  genParticles,
  rows => sameRows(rows, toRows(toColumns(rows))),
  shrinkArrayChunks
);
~~~

This is a **round-trip property**. It is stronger than a fixed case, yet still limited: if `toColumns` and `toRows` share two compensating bugs, the round-trip **can still pass**. Add per-ID laws, an independent model, or golden examples.

### Does Shrinking Help If a Bug Involves High IDs?

`shrinkArrayChunks` only deletes rows. If a bug only happens when IDs are very large, shortening the list does not reduce ID magnitudes; a specialized shrinker should also try reducing IDs **while preserving uniqueness**. Thus shrinker design must reflect valid structure and domains.

## 13. Invariance Under Row Permutation

In DOP and ECS, physical rows may shift due to sorting or swap-removal. Yet if **all columns are permuted together**, state by ID must stay identical.

~~~typescript
function canonicalById(rows: readonly Particle[]): string {
  return JSON.stringify(
    [...rows]
      .sort((a, b) => a.id - b.id)
      .map(p => [p.id, p.x, p.vx])
  );
}

assertProperty(
  "Physical order does not change state by ID",
  0x2468ace,
  600,
  genParticles,
  rows => {
    const reordered = [...rows].reverse();
    const left = toRows(toColumns(rows));
    const right = toRows(toColumns(reordered));
    return canonicalById(left) === canonicalById(right);
  },
  shrinkArrayChunks
);
~~~

**Why does `canonicalById` work here?** The generator produces finite multiples of 1/4 and avoids values with meaningful representation differences like `NaN` or float payload bits. `JSON.stringify` is not suitable as a general canonical equality check for arbitrary floating-point values or `BigInt`.

### Permutation Requires Conditions

"Permuting input does not change the result" holds for **a state set keyed by ID** or a suitable commutative aggregation. It **does not hold** for ordered event streams; for example, `Spawn → Damage → Despawn` cannot arbitrarily be reversed into `Despawn → Spawn → Damage`.

## 14. Processing Equivalence Across Representations

A motion kernel:

\[
x'_i=x_i+v_{x,i}\Delta t.
\]

We implement one version on records and one on columns:

~~~typescript
function evolveRows(
  rows: readonly Particle[],
  dt: number
): readonly Particle[] {
  if (!Number.isFinite(dt)) throw new Error("dt is not finite");
  return rows.map(p => ({
    id: p.id,
    x: p.x + p.vx * dt,
    vx: p.vx
  }));
}

function evolveColumns(
  source: Columns,
  dt: number
): Columns {
  if (!Number.isFinite(dt)) throw new Error("dt is not finite");
  const x = new Float64Array(source.x.length);
  for (let i = 0; i < x.length; i++) {
    x[i] = source.x[i] + source.vx[i] * dt;
  }
  return {
    ids: source.ids.slice(),
    x,
    vx: source.vx.slice()
  };
}

type MotionCase = Readonly<{
  rows: readonly Particle[];
  dt: number;
}>;

function genMotionCase(rng: Rng): MotionCase {
  return {
    rows: genParticles(rng),
    dt: rng.int(-8, 8) / 4
  };
}

assertProperty(
  "AoS and SoA kernel results are equivalent",
  0x31415926,
  1000,
  genMotionCase,
  ({ rows, dt }) => {
    const expected = evolveRows(rows, dt);
    const actual = toRows(evolveColumns(toColumns(rows), dt));
    return sameRows(expected, actual);
  },
  example => shrinkArrayChunks(example.rows)
    .map(rows => ({ rows, dt: example.dt }))
);
~~~

In this example, both kernels use the same arithmetic expression and the same binary64 type, so we can compare with `Object.is` on finite values in the generator's domain. If one kernel switches to `float32`, uses SIMD with a different reduction order, or uses different fused operations, **bitwise equality may no longer be the right contract**; define acceptable error bounds before changing assertions.

### Do Not Confuse "Two Implementations Match" with "Result Is Correct"

If both versions forget to multiply by `dt`, equivalence tests still pass. Therefore add examples with known answers, e.g., `x=2, vx=3, dt=0.5 → x'=3.5`, or an independent reference model.

## 15. Metamorphic Testing: No Need to Know Every Output Upfront

Sometimes there is no fast oracle to compute the exact answer for a huge input, yet we know **the relationship between runs**.

For example, with pure filters:

\[
\operatorname{filter}_{A\land B}(X)
=\operatorname{filter}_B(\operatorname{filter}_A(X)).
\]

In TypeScript:

~~~typescript
function filterNonnegativeAndEven(
  values: readonly number[]
): number[] {
  return values.filter(x => x >= 0 && x % 2 === 0);
}

function filterInTwoSteps(
  values: readonly number[]
): number[] {
  return values.filter(x => x >= 0)
    .filter(x => x % 2 === 0);
}

assertProperty(
  "Combining two pure predicates preserves results",
  0xabcdef,
  700,
  rng => Array.from(
    { length: rng.int(0, 100) },
    () => rng.int(-100, 100)
  ),
  xs =>
    JSON.stringify(filterNonnegativeAndEven(xs)) ===
    JSON.stringify(filterInTwoSteps(xs)),
  shrinkArrayChunks
);
~~~

**Precondition:** predicates have no side effects, do not mutate input values, and do not depend on call count. If a predicate updates a global variable, logs, or throws on certain inputs, pushing filters across stages can alter observable behavior.

### Some Useful Metamorphic Relations

| Operation | Relation | Condition |
| --- | --- | --- |
| Sort | `sort(sort(xs)) = sort(xs)` | Deterministic, consistent comparator. |
| Filter | `filter(P, filter(P, xs)) = filter(P, xs)` | Pure, time-independent predicate. |
| Normalize ID | `normalize(normalize(x)) = normalize(x)` | Normalization is idempotent per contract. |
| Encode/decode | `decode(encode(x)) ≡ x` | Value domain supported by format. |
| Group sum | Permuting rows does not change sum. | Aggregation is order-independent in chosen domain. |
| Split batch | Merging batch results equals single-pass processing. | Merge is accurate with no drops/duplicates. |
| Reorder SoA | State by persistent ID stays unchanged. | All columns permuted synchronously. |

**Caution with floats:** floating-point addition is not strictly associative under all groupings, so "sum invariant under any permutation" holds only **approximately** or within proven domains.

## 16. Generating Data for Index Range Splitting Tests

When multiple workers receive half-open ranges `[begin,end)`, key invariants are:

1. `0 ≤ begin < end ≤ N` for each non-empty range.
2. Ranges **do not overlap**.
3. The union of ranges covers **exactly `0..N−1`**.
4. If load balancing is desired, longest and shortest lengths differ by at most 1.
5. For `N=0`, the result can be an empty range list, needing zero workers.

~~~typescript
type Range = Readonly<{ begin: number; end: number }>;

function splitRanges(n: number, requestedWorkers: number): Range[] {
  if (!Number.isSafeInteger(n) || n < 0 ||
      !Number.isSafeInteger(requestedWorkers) ||
      requestedWorkers < 1) {
    throw new Error("Invalid range-splitting parameters");
  }
  if (n === 0) return [];
  const k = Math.min(n, requestedWorkers);
  const base = Math.floor(n / k);
  const remainder = n % k;
  const ranges: Range[] = [];
  let cursor = 0;
  for (let worker = 0; worker < k; worker++) {
    const size = base + (worker < remainder ? 1 : 0);
    ranges.push({ begin: cursor, end: cursor + size });
    cursor += size;
  }
  return ranges;
}

function rangesCoverExactly(n: number, ranges: readonly Range[]): boolean {
  const seen = new Uint8Array(n);
  for (const { begin, end } of ranges) {
    if (!Number.isSafeInteger(begin) ||
        !Number.isSafeInteger(end) ||
        begin < 0 || end > n || begin >= end) return false;
    for (let i = begin; i < end; i++) {
      if (seen[i] !== 0) return false;
      seen[i] = 1;
    }
  }
  return seen.every(value => value === 1);
}

assertProperty(
  "Range splitting has no gaps and no duplicate indices",
  0x11223344,
  1200,
  rng => ({ n: rng.int(0, 500), workers: rng.int(1, 32) }),
  ({ n, workers }) => {
    const ranges = splitRanges(n, workers);
    if (!rangesCoverExactly(n, ranges)) return false;
    if (ranges.length === 0) return n === 0;
    const sizes = ranges.map(r => r.end - r.begin);
    return Math.max(...sizes) - Math.min(...sizes) <= 1;
  }
);
~~~

This tests the **partitioning contract** without running real threads. When dispatching to workers, you must still test **matching results to original indices, worker errors, commits, and ownership**.

### A Stronger Property About Results

For **small integer** arrays, the sequential sum must equal the sum of each range's local sum, provided neither overflows. Do not use exact float sum equality when changing addition order:

\[
\sum_{i=0}^{N-1}a_i
=\sum_{j=0}^{k-1}\sum_{i=b_j}^{e_j-1}a_i
\]

in exact integer arithmetic. This property can also catch **an index processed twice or skipped**.

## 17. Generating Operation Sequences for Mutable Data Structures

Not every bug appears right after building a structure and reading it. Many bugs appear only after a **sequence of operations**:

~~~text
put(A, 5)
put(B, 8)
remove(A)
put(C, 3)
remove(B)
put(A, 7)
~~~

An ECS sparse-set/dense-store uses **swap-remove** for fast deletion. After deleting A, the last entity's row may move. If `id → row` is not updated, subsequent lookups return wrong values.

### Simple Reference Model

A `Map<id,value>` serves as an oracle because `put/get/remove` semantics are clearer than a complex dense structure. This is **model-based testing**: generate operations, apply them to both the model and implementation, and compare after every step.

## 18. TypeScript: Dense Store with Swap-Remove

~~~typescript
class DenseStore {
  private ids: number[] = [];
  private values: number[] = [];
  private rowById = new Map<number, number>();

  put(id: number, value: number): void {
    if (!Number.isSafeInteger(id) || id <= 0 ||
        !Number.isSafeInteger(value)) {
      throw new Error("Invalid input");
    }
    const row = this.rowById.get(id);
    if (row !== undefined) {
      this.values[row] = value;
      return;
    }
    this.rowById.set(id, this.ids.length);
    this.ids.push(id);
    this.values.push(value);
  }

  get(id: number): number | undefined {
    const row = this.rowById.get(id);
    return row === undefined ? undefined : this.values[row];
  }

  remove(id: number): boolean {
    const row = this.rowById.get(id);
    if (row === undefined) return false;

    const last = this.ids.length - 1;
    if (row !== last) {
      const movedId = this.ids[last];
      this.ids[row] = movedId;
      this.values[row] = this.values[last];
      this.rowById.set(movedId, row);
    }

    this.ids.pop();
    this.values.pop();
    this.rowById.delete(id);
    return true;
  }

  get size(): number {
    return this.ids.length;
  }

  checkInternal(): void {
    if (this.ids.length !== this.values.length ||
        this.rowById.size !== this.ids.length) {
      throw new Error("Row/index counts out of sync");
    }
    for (let row = 0; row < this.ids.length; row++) {
      if (this.rowById.get(this.ids[row]) !== row) {
        throw new Error("Mapping id -> row out of sync");
      }
    }
  }
}
~~~

This is a **single-threaded, synchronous** model. It illustrates row identity without generation handles, component lifecycles, concurrent access, or snapshot isolation as in a full ECS.

## 19. Generating Operations and Comparing Against the Reference Model

~~~typescript
type Operation =
  | Readonly<{ kind: "put"; id: number; value: number }>
  | Readonly<{ kind: "remove"; id: number }>;

function genOperations(rng: Rng): readonly Operation[] {
  const n = rng.int(0, 120);
  const ops: Operation[] = [];
  for (let i = 0; i < n; i++) {
    const id = rng.int(1, 12); // Intentionally reuse keys to hit update/delete.
    if (rng.int(0, 3) === 0) {
      ops.push({ kind: "remove", id });
    } else {
      ops.push({ kind: "put", id, value: rng.int(-50, 50) });
    }
  }
  return ops;
}

function storeMatchesModel(ops: readonly Operation[]): boolean {
  const model = new Map<number, number>();
  const store = new DenseStore();

  for (const op of ops) {
    if (op.kind === "put") {
      model.set(op.id, op.value);
      store.put(op.id, op.value);
    } else {
      const expectedRemoved = model.delete(op.id);
      const actualRemoved = store.remove(op.id);
      if (expectedRemoved !== actualRemoved) return false;
    }

    store.checkInternal();
    if (store.size !== model.size) return false;
    for (let id = 1; id <= 12; id++) {
      if (store.get(id) !== model.get(id)) return false;
    }
  }
  return true;
}

assertProperty(
  "Swap-remove and lookup match reference model",
  0x3456789,
  1000,
  genOperations,
  storeMatchesModel,
  shrinkArrayChunks
);
~~~

**Why is the ID range only 1–12?** The test intentionally creates **business-level key collisions**: updating the same ID, removing then reinserting, removing nonexistent IDs, repeatedly removing first/last elements. If IDs were drawn randomly from billions of values, repeating the same ID within 120 operations would be very unlikely; the test would rarely exercise tricky logic.

### When Can the Model Become Wrong?

If the production contract distinguishes entity generations and stale handles, `Map<id,value>` is no longer enough to verify stale handles. Then the model must track **generation and existence state**, along with deletion/slot-reuse rules. PBT is only as strong as the semantic model provided.

## 20. Testing Serialization and Layout Conversions

A common requirement:

\[
\operatorname{decode}(\operatorname{encode}(S))\equiv S.
\]

The symbol `≡` means **semantic equivalence**, not necessarily identical bytes or identical physical row order.

For example, a durable snapshot can sort by persistent ID:

~~~typescript
type WireV1 = Readonly<{
  schemaVersion: 1;
  entities: readonly Particle[];
}>;

function encodeSnapshot(rows: readonly Particle[]): string {
  // toColumns/toRows validate IDs and values before encoding.
  const verified = toRows(toColumns(rows));
  const wire: WireV1 = {
    schemaVersion: 1,
    entities: [...verified].sort((a, b) => a.id - b.id)
  };
  return JSON.stringify(wire);
}

function decodeSnapshot(text: string): Particle[] {
  const raw: unknown = JSON.parse(text);
  if (typeof raw !== "object" || raw === null ||
      Array.isArray(raw)) {
    throw new Error("Snapshot is not an object");
  }
  const root = raw as Record<string, unknown>;
  if (root.schemaVersion !== 1 || !Array.isArray(root.entities) ||
      root.entities.length > 10_000) {
    throw new Error("Unsupported schema or row count");
  }
  const rows = root.entities.map((value: unknown) => {
    if (typeof value !== "object" ||
        value === null || Array.isArray(value)) {
      throw new Error("Invalid entity");
    }
    const o = value as Record<string, unknown>;
    if (typeof o.id !== "number" ||
        typeof o.x !== "number" ||
        typeof o.vx !== "number") {
      throw new Error("Wrong entity field types");
    }
    const row: Particle = { id: o.id, x: o.x, vx: o.vx };
    checkParticle(row);
    return row;
  });
  return toRows(toColumns(rows)); // Also checks duplicate IDs.
}

assertProperty(
  "Snapshot round-trip preserves state by ID",
  0x55667788,
  650,
  genParticles,
  rows => {
    const restored = decodeSnapshot(encodeSnapshot(rows));
    return canonicalById(restored) === canonicalById(rows);
  },
  shrinkArrayChunks
);
~~~

**Limitation:** the illustrative decoder caps **entity count**, yet in a real system you must enforce **byte, depth, and parsing resource limits before accepting untrusted input**. It is not a serialization library with a complete threat model.

### Additional Properties

- **Layout independence:** permuting rows before encoding must produce the same canonical snapshot.
- **Schema rejection:** unsupported versions must be rejected.
- **No silent coercion:** string `"3"` must not silently become number `3` if disallowed by schema.
- **Uniqueness:** duplicate IDs must be rejected even if the JSON is syntactically valid.
- **Stable meaning:** units, timezones, and null semantics must be preserved across versions.
- **Migration properties:** validated V1 files migrated to V2 must keep shared fields and only add domain-meaningful defaults.

**Do not only test `JSON.stringify(JSON.parse(text))`** and conclude domain round-trip works. Pass data through the **actual system adapters and validation**.

## 21. Testing the Invalid Data Domain

A valid generator only proves behavior on the generated valid domain. Boundary decoders must also reject:

~~~text
id = 0, -1, fractional, too large
x = NaN, Infinity, -Infinity
vx = NaN
two records with the same id
missing column, mismatched array lengths
unknown schemaVersion, truncated JSON
string value instead of number
~~~

Example rejection test:

~~~typescript
function rejects(work: () => unknown): boolean {
  try {
    work();
    return false;
  } catch {
    return true;
  }
}

const invalidParticles: unknown[] = [
  { id: 0, x: 1, vx: 1 },
  { id: -1, x: 1, vx: 1 },
  { id: 1.5, x: 1, vx: 1 },
  { id: 1, x: Number.NaN, vx: 1 },
  { id: 1, x: Number.POSITIVE_INFINITY, vx: 1 },
  { id: 1, x: "1", vx: 1 }
];

for (const item of invalidParticles) {
  if (!rejects(() => toColumns([item as Particle]))) {
    throw new Error("Boundary accepted invalid data");
  }
}

if (!rejects(() => toColumns([
    { id: 7, x: 1, vx: 1 },
    { id: 7, x: 2, vx: 2 }
  ]))) {
  throw new Error("Must reject duplicate IDs");
}
~~~

**TypeScript warning:** `as Particle` only casts for the compiler; it **does not change runtime values**. Invalid tests intentionally use type assertions to feed malformed data to runtime validators. Application code should not use such assertions to bypass schema checks.

### Generating Errors by Category

A more effective strategy than plain "random JSON":

1. Generate a valid object.
2. Pick exactly one constraint to break.
3. Mutate one field or operation into a named error.
4. Verify the decoder reports an error, and the error leaves committed state unchanged.

For example, create duplicate IDs from a valid list by copying an ID; insert non-finite numbers in a position field; or truncate bytes of a snapshot file at a random offset.

This is called **mutation-based invalid input generation**; distinguish it from **mutation testing**, where we deliberately inject faults into the **implementation** to see if the test suite catches them.

## 22. Generators Must Not Miss Rare-Case Distributions

Suppose an operation only fails when:

~~~text
chunk size = 64
N = 65
65th element has negative velocity
system handles tail incorrectly
~~~

If the generator always picks `N` in 0–20, running the property a million times still **cannot uncover the bug**. Increasing trials without widening the generated domain is futile.

A combined strategy:

| Group | Prioritized Values |
| --- | --- |
| Sizes | 0, 1, 2, 31, 32, 33, 63, 64, 65, 127, 128, 129. |
| Numeric values | 0, ±1, valid min/max, values very close to bounds. |
| Key frequency | Unique, one hot key, many repeated IDs, removed-then-reinserted keys. |
| Optional data | All present, all absent, null vs. missing distinguished. |
| Partitioning | 1 worker, more workers than elements, odd counts, uneven heavy tasks. |
| Buffer sizes | 0, exact cap, cap−1, cap+1, oversized elements. |
| Completion order | Sequential, reversed, slow worker, retries, and cancellations. |

**Tagging and counting** cases per group shows whether the generator actually hits what you care about. 10,000 cases can sound impressive while all being "10-element arrays of positive numbers".

## 23. Preconditions and Avoiding "Vacuous Pass" Tests

Consider a property:

~~~text
If the array has at least 2 elements and contains a negative value,
algorithm X must preserve sum Y.
~~~

If the generator produces 99.9% empty or all-positive arrays, a test executing:

~~~typescript
if (xs.length < 2 || !xs.some(x => x < 0)) {
  return true; // Skip case.
}
~~~

can report PASS while **hardly ever checking the real property**.

Solutions:

- **Directly generate** cases with at least two elements and one negative value.
- Use `assume/precondition` with discard-rate statistics and a cap on discards.
- Split a property into smaller properties with dedicated generation domains.
- Monitor distribution to ensure no severe skew.

**Do not relax validation** just to raise accepted case counts: if the domain has constraints, the generator must honor them.

## 24. Testing Keyed Data and Aggregations

A common business task is summing by customer/ID. With small integers:

\[
\operatorname{sumByKey}(\operatorname{permute}(E))
=\operatorname{sumByKey}(E)
\]

as a map of totals by key, since input order does not alter integer arithmetic sums when there is no overflow.

~~~typescript
type Event = Readonly<{ key: string; amount: number }>;

function sumByKey(events: readonly Event[]): Map<string, number> {
  const result = new Map<string, number>();
  for (const e of events) {
    const next = (result.get(e.key) ?? 0) + e.amount;
    if (!Number.isSafeInteger(next)) {
      throw new Error("Total exceeds safe integer range");
    }
    result.set(e.key, next);
  }
  return result;
}

function normalizedTotals(m: ReadonlyMap<string, number>): string {
  return JSON.stringify(
    [...m.entries()].sort(([a], [b]) =>
      a < b ? -1 : a > b ? 1 : 0
    )
  );
}

function genEvents(rng: Rng): readonly Event[] {
  const n = rng.int(0, 100);
  return Array.from({ length: n }, () => ({
    key: "customer-" + rng.int(1, 8),
    amount: rng.int(-100, 100)
  }));
}

assertProperty(
  "Keyed integer aggregation is order-independent",
  0x10203040,
  700,
  genEvents,
  events =>
    normalizedTotals(sumByKey(events)) ===
    normalizedTotals(sumByKey([...events].reverse())),
  shrinkArrayChunks
);
~~~

**Precondition:** this aggregation is range-checked integer addition; amounts/quantities in some domains may forbid negatives. For events with side effects, computing balances with **per-step non-negative guards** is order-dependent; then the permutation property **does not hold** and should not be used.

### Batch/Partition Relations

When processing an event list in multiple batches, the per-key sum after **merging all partial maps** must equal the sequential total if data is partitioned **completely and without duplicates**. Bugs to look for:

- An event dropped at a chunk boundary.
- An event counted twice on retry.
- Hash partitioning routing the same key to multiple owners and merging wrongly.
- Using completion order as business log order.

## 25. Floating-Point: "Equality" Requires a Contract Definition

In IEEE 754, floating-point addition is not strictly associative:

~~~text
(1e16 + -1e16) + 1 = 1
(1e16 + 1) + -1e16 = 0
~~~

Thus if you split a `SUM` across workers and merge in a different order, a property demanding **bitwise equality for all floats** can fail even though the algorithm is valid within a **tolerance-allowing** domain.

### Three Comparison Levels

1. **Exact/bitwise:** use when required by contract, such as safe integers or a binary64 round-trip without type conversion.
2. **Absolute error:** suitable when values are near 0 and an error budget exists.
3. **Relative + absolute error:** suitable across wide value ranges, with rules for very small values.

~~~typescript
function nearlyEqual(
  a: number,
  b: number,
  absTol: number,
  relTol: number
): boolean {
  if (!Number.isFinite(a) || !Number.isFinite(b) ||
      absTol < 0 || relTol < 0 ||
      !Number.isFinite(absTol) || !Number.isFinite(relTol)) {
    return false;
  }
  const error = Math.abs(a - b);
  return error <= Math.max(
    absTol,
    relTol * Math.max(Math.abs(a), Math.abs(b))
  );
}
~~~

Do not pick `absTol=1e-6` or `relTol=1e-5` as magic constants for every app. Base them on **units of measurement, step count, value domain, algorithm, and consequences of large error**. For money or IDs, typically use exact integers/decimals instead of tolerances.

### `NaN`, `Infinity`, and `-0`

- If the domain **forbids** `NaN`/`Infinity`, validators must reject them; valid properties do not generate them, and invalid properties must test them.
- `Number.NaN === Number.NaN` is false. Do not use arbitrary comparators when representation checks are needed.
- `Object.is(-0, 0)` is false, whereas `-0 === 0` is true. If signed zero matters, serializers and equality checks must preserve that explicitly.
- `Float32Array` can round binary64 values; round-trips must compare under the **error contract**, not assume exactness.

## 26. Testing Ownership and Mutation Isolation

A common promise of an adapter:

> `toColumns(rows)` allocates new buffers; mutating the resulting buffers **must not alter the original records**.

We can test:

~~~typescript
assertProperty(
  "Adapter does not alias source",
  0x6789abcd,
  600,
  genParticles,
  rows => {
    const before = rows.map(p => ({ ...p }));
    const cols = toColumns(rows);
    if (cols.x.length > 0) {
      cols.x[0] = cols.x[0] + 1000;
    }
    return sameRows(rows, before);
  },
  shrinkArrayChunks
);
~~~

This test catches aliasing if an adapter returns a view shared with a mutable source of matching representation. However, **it does not prove thread safety**: if multiple workers use `SharedArrayBuffer`, a real ownership and synchronization model is needed; single-threaded mutation isolation is not enough.

### Snapshots and Old Data

Another property: take snapshot `S0`, apply an update to produce `S1`, then verify `S0` values **remain unchanged** if the API promises immutable snapshots. With ECS, structural changes must not cause iterators or handles from an old snapshot to accidentally point to a different entity.

If an API documents in-place mutation as valid, properties must switch to **write-ownership rules** rather than assuming every old version still exists.

## 27. Concurrency: Which Properties Still Hold Under Schedule Changes?

A row-independent operation can run in many orders; if each worker **writes only to its own output region** and merges by original index, the result should not depend on completion order.

~~~text
Input [0..99]
  → Worker A [0..40)
  → Worker B [40..80)
  → Worker C [80..100)

Completion order:
  B, C, A  or  A, B, C

Merge by [begin,end), not by finish timestamp.
~~~

### Properties Worth Testing

1. **Coverage:** every index receives exactly one result.
2. **No overlap:** no two workers write to the same region if the contract requires a single writer.
3. **Order-independent merge:** when partial results carry original positions, shuffling return order does not change output.
4. **Version check:** results from a stale snapshot must not overwrite newer state when versioned.
5. **Retry safety:** retrying the same task ID does not duplicate side effects when idempotency is promised.
6. **Cancellation cleanup:** permits/buffers are returned when a task is actually cancelled.
7. **Backpressure bounds:** queued items and bytes do not exceed defined limits.

### Do Not Use `Promise.all` as Proof of Parallel CPU Execution

`Promise.all` coordinates multiple Promises, but **does not automatically create multiple CPU threads** for a synchronous compute function. To test race conditions, use a harness that actually exercises workers/threads/processes or a scheduler capable of creating interleavings, paired with suitable instrumentation.

Single-threaded PBT only tests **logical models of schedules**. Data races on shared memory also depend on runtime, memory model, atomic operations, and real execution timing.

## 28. Determinism, Schedule Generation, and Linearizability

For a concurrent stateful system, distinguish:

- **Deterministic replay:** same snapshot, log/seed, and defined schedule/ordering yields the same final state.
- **Serializability:** a set of concurrent transactions has the effect of some permitted sequential order.
- **Linearizability:** each operation appears to take effect atomically at some point between invocation and response, respecting real-time order.
- **Eventual consistency:** replicas eventually converge under specified network, retry, and protocol assumptions.

Not every application needs all of them. An approximate read cache has a different contract than a money-transfer system.

### Generating Operation Schedules

Example simulating valid schedules for two clients:

~~~text
Client A: write(A,1) → read(A)
Client B: write(B,2) → read(B)
~~~

Schedules can interleave, yet must preserve **per-client order**. A generator should not reorder `read(A)` before `write(A,1)` if that cannot happen under the contract.

When a counterexample appears, the shrinker must shorten **valid schedules**, never creating a schedule that violates happens-before constraints from the start.

### Can Linearizability Be Checked with PBT?

You can generate many schedules, record invocation/response histories, and run a checker against a **sequential model**. Yet never call a homegrown "randomly shuffle operations" test a proof of linearizability. The checker must respect real-time constraints and operation semantics.

## 29. Properties for Caches, Buffer Pools, and Memory Bounds

For a budgeted cache, typical invariants:

\[
0\le\text{usedBytes}\le\text{maxBytes},
\quad
0\le\text{entryCount}\le\text{maxEntries}.
\]

After each random `put/get/remove/evict` operation:

- Counters equal the **sum of weights of retained entries** per the published calculation.
- No entry is double-counted when updating an existing key.
- Oversized entries are rejected per policy.
- `get` never returns data that has already been evicted.
- A borrowed buffer is never handed to two borrowers simultaneously.
- Double-release is rejected or handled per protocol without making counters negative.
- If `get` updates LRU order, subsequent evictions must reflect access order.

### Logical Memory Differs from RSS

The property `usedBytes <= maxBytes` only proves a **logical payload counter** according to the cache's accounting. It does not prove the process RSS stays below `maxBytes`; there are object headers, map entries, allocators, scratch buffers, JIT, and other systems.

PBT is useful for testing **logical bounds**; load/stress testing and profiling are required to verify **real memory bounds and latency**.

## 30. PBT and Differential Testing for DOP Optimizations

A pragmatic workflow when refactoring an algorithm:

~~~mermaid
flowchart LR
    A["Generate valid data"] --> B["Clear reference implementation"]
    A --> C["Candidate AoS / SoA / SIMD / ECS"]
    B --> D["Normalize per contract"]
    C --> E["Normalize per contract"]
    D --> F{"Compare semantic results"}
    E --> F
    F -->|Different| G["Shrink + regression"]
    F -->|Equal| H["Dedicated benchmark"]
~~~

The **reference implementation** prioritizes simplicity and clarity, not speed. The candidate may organize data in batches, SoA, vectorization, or multithreaded optimizations.

### Avoiding the "Same Bug on Both Branches" Trap

If reference and candidate both call the same buggy money-calculation helper, they can both return the same wrong answer. Combine:

- **Golden examples** with expected outputs determined independently by contract.
- **Invariants** independent of implementation.
- **Metamorphic properties** such as idempotence or reorder invariance in suitable domains.
- **State-machine models** with simple representations.
- **Differential comparison** between two processing paths.

Never treat any single technique as an absolute oracle.

## 31. Good Properties Can Fail Because of Bad Assertions

Some dangerous assertions:

| Bad Assertion | Problem | Better Version |
| --- | --- | --- |
| `result.length > 0` for all inputs | Valid empty sets produce empty results. | Define size relationships clearly. |
| All float sums exactly equal | Addition order alters rounding. | Tolerance/exact algorithm per domain. |
| Reversing a log leaves state unchanged | Events usually have business order. | Only test operations proven commutative. |
| `JSON.stringify(a) === JSON.stringify(b)` | Key/row ordering, `NaN`, `BigInt`, signed zero. | Compare domain values or specified canonicalization. |
| After `remove`, old row indices remain stable | Swap-remove is allowed to shift positions. | Check ID → value and updated mappings. |
| No exception means correct | Records may be silently dropped/duplicated. | Check coverage, identity, totals, and invariants. |
| Property passes 1,000 times means right for all inputs | Input space is usually infinite. | Track domain/coverage, regressions, reviews, and other checks. |

A property must **be able to fail** when the implementation is replaced with a deliberately broken one. If replacing the function under test with a stub returning an empty array still passes the property, the oracle is too weak.

## 32. Mutation Testing: Checking Sensitivity of the Property Suite

**Mutation testing** deliberately modifies the implementation, for instance:

~~~text
Correct loop:   i < end
Mutant:         i <= end

Correct filter: amount >= threshold
Mutant:         amount > threshold

Correct swap-remove: update rowById[movedId]
Mutant:              omit mapping update
~~~

A good property suite should **detect** observable mutants. If it fails to detect one, ask:

- Did the generator ever hit `end`, an element at the threshold, or delete a non-last row?
- Did assertions check values/IDs after the operation, or only check that it didn't crash?
- Did another piece of code fix up or mask the bug?
- Does the mutant actually alter behavior within the promised domain?

Mutation testing does not replace PBT; it measures **the test suite's sensitivity to specific mistakes**.

## 33. Measuring Generator Coverage

The number `trials=10.000` tells how many cases ran, **not their distribution**. Tag categories to track:

~~~text
Input size:
  empty       5%
  singleton  10%
  small      40%
  chunk edge 30%
  large      15%

ID distribution:
  unique    45%
  hot key   30%
  reused    25%
~~~

These percentages are **target design examples**, not measurements from the generator in section 12. To know real ratios, record statistics from generated cases.

### Observable Metrics

- Frequency of empty, singleton, and multi-element arrays.
- Percentage of cases hitting batch/chunk boundaries.
- Rate of duplicate keys, deleting nonexistent IDs, updating the same ID.
- Cases over/at/under capacity.
- Invalid cases by error type.
- Input size percentiles and processing time.
- Discarded preconditions and shrink success rates.

**Code coverage** (branch/line coverage) is useful yet insufficient; 100% branch coverage can still miss a data combination that misaligns IDs across two columns.

## 34. Optimizing Property Suite Runtime Without Weakening Tests

PBT can be slow if each case has millions of elements or hits real storage. A sound strategy is layering:

1. **Fast unit properties:** small arrays, single-threaded, thousands of cases, run on every commit.
2. **State-machine properties:** hundreds of operation sequences, deep shrinking, run frequently.
3. **Integration properties:** real database/files/workers, fewer trials and controlled datasets.
4. **Stress/soak:** high load, production-like distributions and runtime metrics, run on an appropriate schedule.
5. **Regression fixtures:** past counterexamples always run in regular builds.

### Larger Size Is Not Always More Valuable

An off-by-one bug at chunk boundary 64 is usually caught with **65 elements**, not one million. A test with 5 million elements slows CI and is hard to shrink, while adding little new information.

Conversely, fragmentation, OOM, GC, false sharing, and contention often surface only under large/multithreaded loads; small-scale PBT does not replace benchmarks and stress tests.

### Controlling Test Side Effects

Generators need **limits on bytes, element counts, depth, and time**, especially when fuzzing untrusted inputs. Never let a junk case allocate gigabytes or hang an unresolved Promise in CI.

## 35. Workflow for Handling a Counterexample

When a test reports:

~~~text
Swap-remove model FAILED
seed=..., trial=...
counterexample=[
  {"kind":"put","id":2,"value":9},
  {"kind":"put","id":7,"value":4},
  {"kind":"remove","id":2},
  {"kind":"put","id":7,"value":8}
]
~~~

Recommended workflow:

1. **Replay verbatim** using the exact seed, trial, and code version.
2. **Read the shrunk counterexample**, distinguishing generator/oracle/implementation bugs.
3. **Diagnose the broken invariant**: which ID points to the wrong row, which counter went negative, which snapshot mutated?
4. Create a **fixed regression test** using the minimal counterexample.
5. Fix the algorithm, keeping the property and regression intact.
6. Re-run properties with **old and new seeds** to avoid overfitting to one case.
7. If intentionally changing the contract, update spec and tests together; never silently weaken assertions.

**Do not delete seeds or bump timeouts just to turn CI green** without knowing the failure mode. An intermittent failure could be a race, time dependence, shared resource, or non-deterministic generator; collect proper evidence first.

## 36. Practice Exercises

### Exercise 1 — From Example to Property

A function `reverse(xs)` returns a reversed array. Write at least two properties and state the mutation condition.

**Hints/answers:**

- `reverse(reverse(xs))` equals `xs` in order and values.
- `reverse(xs).length = xs.length`.
- If the API promises not to mutate input, take a snapshot/copy to verify `xs` is unchanged after the call.

Note: two reverses with compensating bugs can still pass; add fixed examples and compare first/last elements when non-empty.

### Exercise 2 — Unique ID Generator

Build a generator for 0–100 entities with unique positive integer IDs and positions in [-100,100], with deliberate rates for empty and singleton cases.

**Guidance:** Pick `n` first, generate IDs from a unique range and shuffle; generate coordinates within domain. Do not pick random IDs and discard most runs due to collisions.

### Exercise 3 — Minimal Counterexample for Partitioning

A range-splitting function returns `[0,3)` and `[2,5)`. Which property fails?

**Answer:** **No overlap**: index 2 is assigned to both ranges. With a short enough input, the shrinker should find the smallest set/ranges still causing duplication.

### Exercise 4 — Swap-Remove

In `DenseStore.remove`, deliberately delete the line updating `rowById.set(movedId, row)`. Run the model-based property and describe a failing operation sequence.

**Guidance:** Put A then B, remove A when A is not the last row. B moves to A's row, yet B's map entry still points to the old row.

### Exercise 5 — SoA and Misaligned IDs

A sort function sorts only `ids[]` and forgets to permute `x[]/vx[]`. Which property catches it, and which might miss it?

**Guidance:** A property comparing **state by ID** catches it. Properties only checking equal column lengths or finite values may pass.

### Exercise 6 — Round-Trip Through `float32`

A serializer stores `float64` coordinates into `float32`. Should you require `decode(encode(x)) === x` for all finite floats?

**Answer:** No, because rounding occurs. Require a published domain/error bound; still test `NaN/Infinity` per policy and values near overflow/underflow.

### Exercise 7 — Event Log Permutation

A log contains `Spawn(A)`, `Damage(A,10)`, `Despawn(A)`. Can you use the property "every log permutation produces the same final state"?

**Answer:** No. Order determines which commands are valid or which side effects happen. Use permutation relations only for genuinely independent/commutative operations.

### Exercise 8 — Deliberate Invalid Data Generation

Write a generator for valid `Position{x,y}` records and then introduce a single defect per case: missing `x`, `x=NaN`, `y="2"`, or an extra field disallowed by schema.

**Guidance:** Tag each fault type. The reader must reject **if the schema specifies rejecting unknown fields**; if the schema ignores unknown fields, the fourth case is not invalid and the property must reflect the contract.

### Exercise 9 — Spotting a Weak Property

A PBT test writes only:

~~~typescript
assertProperty(
  "sort works",
  42,
  1000,
  rng => Array.from(
    { length: rng.int(0, 50) },
    () => rng.int(-10, 10)
  ),
  xs => xs.slice().sort((a, b) => a - b).length === xs.length
);
~~~

**Question:** What does it miss?

**Answer:** Does not check ascending order, does not check **multiset preservation**, does not check input immutability; even a sort returning an array of the same length filled with zeros would pass.

### Exercise 10 — Business-Aware Shrinking

A bug occurs when two events share `accountId` and `withdraw → deposit` makes the balance temporarily negative. Why can't a shrinker freely delete or reorder all events?

**Guidance:** It must preserve generator constraints and event history semantics; it can shorten event counts or reduce amounts, without creating nonsensical histories or invalidly changing the check outcome.

### Exercise 11 — Cache Logical Cap

A cache has `maxPayloadBytes=100` and updates entry A from 30 to 90 bytes while B is 20 bytes. What properties must be checked?

**Guidance:** After update/eviction, total weight of retained entries does not exceed 100 and equals the counter; A is not counted twice. Eviction/admission policy must be defined so expected results are exact.

### Exercise 12 — Top-K and Tie-Breaking

A system outputs the top 5 customers by total spending, where multiple customers have equal totals. Propose a generator and property to detect unstable Top-K results when input order changes.

**Guidance:** Deliberately generate many **ties**; compare results by descending total then ascending ID. Permute inputs and split batches rather than relying on Map order or completion timing.

### Exercise 13 — Floating-Point Policy

Two implementations sum `[1e16, 1, -1e16]` in different orders. What property suits a **bitwise reproducible** requirement? What if only bounded error is required?

**Guidance:** For bitwise reproducibility, specify the exact reduction order/algorithm and test exactness. For bounded error, use a comparator and proper error budget; never use arbitrary tolerances to hide large bugs.

### Exercise 14 — Coverage vs. Trial Count

A generator creates 100,000 arrays, all of length 1 to 10. The problem has chunk size 64. Can you claim chunk boundaries have been tested?

**Answer:** No. Deliberately generate sizes 63, 64, 65, 127, 128, 129 and track ratios. High trial counts do not replace good generation domain design.

### Exercise 15 — Correctness on Filtered Data

A pipeline runs `filter(status === paid)` before checking duplicate IDs. Compared to checking duplicate IDs across all input before filtering, what outcomes can differ?

**Guidance:** Bad data in unpaid records can be skipped. The two pipelines can produce **different validation behavior** even when paid totals match. Clarify the contract: is source data already trusted, or must all inputs be validated?

## 37. Checklist for Designing a Valuable PBT Suite

1. **Is the spec/contract clear?** Define ID domains, arithmetic, ordering, nulls, ownership, and errors.
2. **Are multiple property types included?** Invariants, round-trip, metamorphic, model, and examples.
3. **Does the generator stay in domain?** Should valid and invalid tests be separated?
4. **Is the distribution intentional?** Empty, singleton, chunk edges, hot keys, state changes?
5. **Are seeds and case indices recorded?** Are there generator-independent reproduction fixtures?
6. **Does the shrinker preserve validity?** Does it simplify operations, numbers, and graphs without breaking preconditions?
7. **Is the oracle sufficiently independent?** Could two implementations share the same bug?
8. **Are properties too weak?** Does "doesn't crash" allow dropped/duplicated data?
9. **Does arithmetic match the contract?** Int overflow, float rounding, NaN, signed zero?
10. **Are all columns and IDs checked?** Could sort/swap-remove/compaction misalign mappings?
11. **Are operation sequences tested?** Put/update/remove/reinsert, eviction, retry, and cancellation?
12. **Are test resources bounded?** Size, bytes, timeouts, worker counts, and OOM guards?
13. **Is generator coverage collected?** Do trials actually hit hard branches?
14. **Are regressions saved for past bugs?** Do not rely solely on seeds or random runs.
15. **Is performance measured separately?** Passing properties do not imply fast speed, low RAM, or race-freedom.

## 38. Summary

- **PBT starts from data properties**, not merely generating lots of random examples. Generators, properties, and shrinkers have three distinct responsibilities.
- **Strong properties** combine invariants, round-trips, algebraic laws, metamorphic relations, and reference models; do not merely ask whether the program throws an exception.
- **Contract-driven generation** makes testing effective. Valid data must truly be valid; invalid data must have clear fault categories and expected rejections.
- **Seeds, replay, and shrinking** turn elusive failures into small, understandable counterexamples savable as regression fixtures.
- **DOP has especially important properties:** keeping persistent IDs right across layout changes, aligning columns per row, physical permutations preserving meaning, batch splits neither dropping nor duplicating, and optimized results matching a simple model.
- **ECS and mutable structures need state-machine tests:** many bugs surface only after sequences of insert, update, swap-remove, delete, and reinsert.
- **Arithmetic and ordering are part of the contract:** float reductions, event logs, concurrency, and side effects cannot be arbitrarily assumed commutative.
- **Do not equate correctness with performance:** PBT verifies rules across tested cases; benchmarks, profiling, stress tests, and concurrency testing evaluate RAM, throughput, races, and latency.

**Closing question:** When changing from AoS to SoA/ECS or splitting a loop across batches/workers, can you identify **which invariants must hold, which generator produces edge cases, which oracle is independent of the optimized code, how to shrink counterexamples, and how to replay failures**?
