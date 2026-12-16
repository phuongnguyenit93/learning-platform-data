# Verifying Results and Benchmarking Before Keeping a Loop Optimization

> **Chapter:** Loops and SIMD  
> **Module:** DATA_ORIENTED_PROGRAMMING — exploring data-oriented programming thinking: making contracts explicit, minimizing mutable state, and separating processing from data models. This lesson uses measurements and result verification to evaluate loops, data layouts, and SIMD on realistic workloads.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why a shorter loop or one with fewer operations is not automatically faster.
2. Specify input, output, error tolerance, and edge-case contracts before optimizing.
3. Use a **reference implementation** as an oracle to verify optimized variants.
4. Distinguish exact equivalence from arithmetic equivalence within tolerance; recognize effects of addition order, numeric types, and SIMD.
5. Choose representative workloads, measure baselines, and profile to pinpoint real hot code.
6. Design benchmarks with warm-up, multiple samples, checksums, percentile statistics, and noise control.
7. Compare loop transformations such as fusion, fission, unrolling, access reordering, and batch processing.
8. Evaluate typed arrays and SIMD without guessing speed from syntax or operation counts.
9. Spot flawed benchmarks caused by tiny inputs, unobserved outputs, JIT, GC, cache effects, or mismatched semantics.
10. Decide whether to keep, revise, or discard an optimization based on correctness, end-to-end gains, stability, and maintenance cost.

## 2. Loop Optimization Starts with a Measurable Question

Suppose a simulation has one million particles and updates positions from velocities every frame:

\[
x_i' = x_i + v_{x,i}\Delta t
\]

\[
y_i' = y_i + v_{y,i}\Delta t
\]

A simple version:

```ts
type Particle = {
  x: number;
  y: number;
  vx: number;
  vy: number;
};

function integrateAoS(
  particles: Particle[],
  dt: number
): void {
  for (let i = 0; i < particles.length; i++) {
    const p = particles[i];
    p.x += p.vx * dt;
    p.y += p.vy * dt;
  }
}
```

An SoA version using numeric columns:

```ts
type ParticleColumns = {
  x: Float32Array;
  y: Float32Array;
  vx: Float32Array;
  vy: Float32Array;
};

function integrateSoA(
  data: ParticleColumns,
  count: number,
  dt: number
): void {
  for (let i = 0; i < count; i++) {
    data.x[i] += data.vx[i] * dt;
    data.y[i] += data.vy[i] * dt;
  }
}
```

The second version looks favorable for columnar access, yet you cannot conclude it is faster without measuring. The two also differ in numeric precision because objects hold JavaScript `number` (binary64), whereas `Float32Array` rounds on each write.

To answer "is it faster?", verify:

- Do both versions perform the same computation and semantics?
- Do they run on identical input data and element counts?
- Are outputs verified and consumed?
- Was data-conversion cost measured separately?
- Are runtime, CPU, data size, and warm-up state identical?
- Is the gain stable across runs and large enough to justify added complexity?

**An optimization has value only when it both preserves the contract and improves the target workload.**

## 3. Write the Contract Before Writing Benchmarks

Before changing a loop, define valid inputs and expected math. This separates legitimate optimizations from code that runs fast only by silently dropping hard cases.

### 3.1. Input and Output Contract

Example sum-of-squares function:

\[
S = \sum_{i=0}^{N-1} x_i^2
\]

A contract can specify:

| Property | Rule |
| --- | --- |
| Input | Array of finite numbers |
| Element count | `N` may equal 0 |
| Output | Sum of squares |
| Numeric type | JavaScript `number` |
| Negative values | Valid since squares are non-negative |
| NaN / Infinity | Reject upfront, or specify propagation clearly |
| Error margin | Compare via absolute and relative tolerances if addition order changes |
| Immutability | Function does not mutate the input array |

If a variant processes only `N - 1` elements, drops `NaN`, or skips trailing elements to align with SIMD lanes, it no longer satisfies the same contract.

### 3.2. Contract for Loops on Typed Arrays

For SoA, clarify:

- Columns have the same active element count.
- `count` is the active count to process, not necessarily equal to capacity.
- `count` is a safe integer within every column's length.
- Whether two columns may share an `ArrayBuffer` or overlap memory.
- Whether the function mutates in place or returns new buffers.
- Whether `NaN`, infinity, and overflow are accepted.
- If one element fails, whether the entire batch remains untouched or partial updates are permitted.

Range-check example:

```ts
function validateColumns(
  data: ParticleColumns,
  count: number
): void {
  if (
    !Number.isSafeInteger(count) ||
    count < 0 ||
    count > data.x.length ||
    count > data.y.length ||
    count > data.vx.length ||
    count > data.vy.length
  ) {
    throw new RangeError("Invalid element count or capacity");
  }

  if (
    data.x.length !== data.y.length ||
    data.x.length !== data.vx.length ||
    data.x.length !== data.vy.length
  ) {
    throw new Error("Columns must share equal capacity");
  }
}
```

This checks only shape and bounds. If data arrives from files or network, decoders must still validate content and domain invariants.

### 3.3. Separating Preconditions from Measured Compute Work

Validation belongs on the real execution path when every request must validate inputs. Yet when benchmarking the compute loop alone, pre-validate data so validation doesn't skew loop timings.

Report separately:

1. Parse and validation time.
2. Pack or layout-conversion time.
3. Loop compute time.
4. Result-checking time.
5. Serialization or commit time.
6. Total end-to-end time.

Never strip validation out of production solely to flatter benchmarks. Layered benchmarks clarify where costs live; end-to-end benchmarks tell what users actually experience.

## 4. Reference Implementation: The Verification Oracle

A reference implementation prioritizes clarity, readability, and direct fidelity to the specification. It need not be the fastest version.

Example:

```ts
function sumSquaresReference(
  values: readonly number[]
): number {
  let sum = 0;

  for (let i = 0; i < values.length; i++) {
    const value = values[i];

    if (!Number.isFinite(value)) {
      throw new RangeError("Inputs must be finite");
    }

    sum += value * value;
  }

  return sum;
}
```

The reference implementation acts as an **oracle** for optimized variants, yet it also needs checking against independent examples or mathematical properties. If both reference and optimized versions misunderstand the contract identically, differential testing will not catch the bug.

### 4.1. Independent Verification Examples

For input `[3, 4]`, sum of squares must equal:

\[
3^2 + 4^2 = 25
\]

For an empty array, the sum by definition is 0. For single element `-2`, the result is 4. Tiny examples verify meaning before running large datasets.

### 4.2. A Reference Is Not Automatically "Exact" for Floats

Binary floats carry representation error. A sequential reference can differ slightly from a tree or vector-lane sum.

Hence the contract must specify:

- Is bit-for-bit equality required?
- Or is staying within absolute/relative tolerances sufficient?
- Must results match across runs, CPUs, or runtimes?
- Is strict determinism needed for replays, lockstep, or network sync?

Where strict determinism is mandatory, changing addition order may be forbidden even for tiny differences.

## 5. Verifying Results Before Measuring Speed

Never run benchmarks and trust timings blindly. Every variant must pass correctness gates first.

### 5.1. Comparing Integers or Exact Results

If contracts use integer arithmetic within non-overflow bounds, exact comparison applies:

```ts
function assertEqualNumber(
  expected: number,
  actual: number
): void {
  if (!Object.is(expected, actual)) {
    throw new Error(
      "Results differ: expected=" + expected +
      ", actual=" + actual
    );
  }
}
```

`Object.is` distinguishes cases where `===` differs, such as `NaN` and `-0` vs `+0`. Choose comparisons matching the contract; never apply `Object.is` blindly to every calculation.

### 5.2. Absolute Tolerance and Relative Tolerance

For floats, use:

\[
|a-b| \le \varepsilon_{\mathrm{abs}}
+ \varepsilon_{\mathrm{rel}}\max(|a|, |b|)
\]

- `ε_abs` handles results near 0.
- `ε_rel` scales across orders of magnitude.
- Both thresholds must reflect domain ranges and requirements, never widened arbitrarily just to make tests pass.

```ts
function assertClose(
  expected: number,
  actual: number,
  absoluteTolerance: number,
  relativeTolerance: number
): void {
  if (
    !Number.isFinite(expected) ||
    !Number.isFinite(actual)
  ) {
    if (Object.is(expected, actual)) return;
    throw new Error("Non-finite or non-equivalent result");
  }

  const difference = Math.abs(expected - actual);
  const limit =
    absoluteTolerance +
    relativeTolerance *
      Math.max(Math.abs(expected), Math.abs(actual));

  if (difference > limit) {
    throw new Error(
      "Error " + difference + " exceeds limit " + limit
    );
  }
}
```

Never use tolerances to mask logic bugs. If discrepancies exceed expectations or grow with array size, investigate dropped elements, type overflow, wrong units, or update-order bugs.

### 5.3. Checking the Entire Output

For array-updating functions, check every element and verify unmodifiable state remained intact:

```ts
function assertArraysClose(
  expected: Float32Array,
  actual: Float32Array,
  tolerance: number
): void {
  if (expected.length !== actual.length) {
    throw new Error("Result lengths differ");
  }

  for (let i = 0; i < expected.length; i++) {
    const a = expected[i];
    const b = actual[i];

    if (
      a === undefined ||
      b === undefined ||
      !Number.isFinite(a) ||
      !Number.isFinite(b) ||
      Math.abs(a - b) > tolerance
    ) {
      throw new Error("Wrong result at index " + i);
    }
  }
}
```

If contracts permit `NaN` or infinity, update checks to handle them explicitly. This example intentionally requires finite results.

### 5.4. Verifying Inputs Were Not Mutated

If a function claims to be pure or read-only on inputs, snapshot inputs before calling:

```ts
const before = values.slice();

const result = optimizedFunction(values);

if (!values.every((value, index) => value === before[index])) {
  throw new Error("Function mutated input outside contract");
}
```

For typed arrays, `slice()` copies data. `subarray()` creates a view over the same backing memory and cannot serve as a mutation-check snapshot.

## 6. Edge Cases That Must Be Tested

An optimized loop can pass on typical large datasets yet fail at buffer boundaries.

| Case | What to verify |
| --- | --- |
| `N = 0` | Never reads index 0, returns proper identity value |
| `N = 1` | Processes single element |
| `N` smaller than SIMD lane count | Never reads out of bounds |
| `N` divisible by lane count | Main loop finishes cleanly, no extra iterations |
| `N` not divisible by lane count | Tail loop handles remainder |
| `N` equals capacity | Stays within memory bounds |
| `count < capacity` | Never mutates inactive trailing padding |
| Negative numbers | Handled per contract |
| `NaN` / Infinity | Rejected or propagated per rules |
| Extreme large/small numbers | No uncontracted overflow/underflow |
| Empty or mismatched-length buffers | Rejected by validation |
| Overlapping views | Clear aliasing rules enforced |
| Duplicate or skewed inputs | Output stays independent of uncontracted order |
| Mutating inputs between runs | Every benchmark variant receives identical snapshots |

### 6.1. Tail Loops in Lane-Wise Processing

If a SIMD op handles 4 elements per pass and input has 10 elements, the main loop covers 8 and the final 2 must be handled separately or via a valid mask.

```text
N = 10, vector width = 4

SIMD loop:
  [0 1 2 3]
  [4 5 6 7]

Tail:
  [8 9]
```

Never read two dummy trailing elements without valid owned padding. When padding exists, define padding values and verify they never affect outputs.

## 7. Floating-Point Operation Order Can Change Results

Machine floats do not obey every algebraic law of real numbers.

For instance, due to rounding:

\[
(a+b)+c \ne a+(b+c)
\]

```ts
const a = 1e16;
const b = -1e16;
const c = 1;

console.log((a + b) + c); // 1
console.log(a + (b + c)); // 0 in binary64
```

Thus loop unrolling, multi-accumulator reductions, or SIMD can alter addition order.

### 7.1. Multiple Accumulators

Sequential loop:

```ts
function sumSequential(values: Float64Array): number {
  let sum = 0;
  for (let i = 0; i < values.length; i++) {
    sum += values[i];
  }
  return sum;
}
```

Four-accumulator variant:

```ts
function sumFourAccumulators(values: Float64Array): number {
  let s0 = 0;
  let s1 = 0;
  let s2 = 0;
  let s3 = 0;

  let i = 0;
  const limit = values.length - (values.length % 4);

  for (; i < limit; i += 4) {
    s0 += values[i];
    s1 += values[i + 1];
    s2 += values[i + 2];
    s3 += values[i + 3];
  }

  let sum = (s0 + s1) + (s2 + s3);

  for (; i < values.length; i++) {
    sum += values[i];
  }

  return sum;
}
```

This breaks sequential dependency chains and creates optimization opportunities for the compiler. Yet outputs can differ from `sumSequential` due to regrouped additions. Check against defined tolerances and benchmark on target runtimes.

### 7.2. When Changing Order Is Forbidden

Workloads requiring strict determinism:

- Simulation replays or lockstep multiplayer.
- Financial math requiring specific rounding rules.
- Bit-pattern-dependent hashes or checksums.
- Exact client–server result matching.
- Compensated error-cancellation algorithms with fixed ordering.

In those cases, keep algorithms and optimizations that preserve exact contracted order. Never change evaluation order just because a benchmark is faster.

### 7.3. Kahan Summation Does Not Fit Every Contract

Kahan summation can reduce accumulated drift:

```ts
function sumKahan(values: readonly number[]): number {
  let sum = 0;
  let compensation = 0;

  for (const value of values) {
    const adjusted = value - compensation;
    const next = sum + adjusted;
    compensation = (next - sum) - adjusted;
    sum = next;
  }

  return sum;
}
```

This is a different algorithm in both results and cost. Switching from sequential sum to Kahan requires deciding whether the goal is accuracy, speed, or reproducibility. Measure it as a distinct variant rather than calling it a strictly equivalent optimization.

## 8. Profiling Before Editing Loops

Microbenchmarks answer narrow questions. Profiling reveals which parts of the real application actually spend time.

### 8.1. CPU Profiling

A CPU profiler reveals:

- Which functions consume the most CPU time.
- Which call paths invoke hot functions.
- Which loops actually run often.
- Time spent in parsing, encoding, decoding, allocation, or garbage collection.
- Whether hot paths shift after warm-up.

Self time measures time inside a function itself; total/inclusive time includes callees. A tiny helper can have high total time simply because it is called constantly.

### 8.2. Memory Profiling

A loop may look fast initially yet allocate heavily, triggering GC pauses later. Watch:

- Objects/buffers allocated per pass.
- Peak memory usage.
- GC frequency and pause duration.
- Whether temporary buffers stay retained long-term.
- Whether snapshots or clones dominate runtime.

### 8.3. Never Optimize by Gut Feeling

Rules of thumb like "`for` always beats `map`," "`while` beats `for`," or "unrolling is always faster" are not universal laws. Engines optimize loop forms differently; across workloads, outcomes can invert.

Profile first, locate hotspots, and form concrete measurable hypotheses.

## 9. Designing Meaningful Benchmarks

A useful benchmark answers a concrete question, such as:

> For 1 million Float32 elements on our deployed Node.js version, does updating X/Y in SoA cut p50 and p95 compute time over the baseline while staying within published tolerances?

Clearer questions reduce the risk of comparing apples to oranges.

### 9.1. Preparing Data Outside the Measured Region

When measuring a compute loop, build inputs beforehand:

```ts
function createInput(count: number): Float64Array {
  const values = new Float64Array(count);

  for (let i = 0; i < count; i++) {
    values[i] = (i % 1000) * 0.25 - 80;
  }

  return values;
}
```

Do not allocate a million objects inside each measured pass if the goal is measuring addition. Conversely, if production always parses JSON and creates objects, maintain a separate end-to-end benchmark covering those steps.

### 9.2. Warm-Up

JavaScript engines compile and optimize hot code after repeated calls. The very first run does not represent steady state.

Warm-up must:

- Run the same function with representative data and types.
- Run enough rounds for timings to stabilize relatively.
- Avoid feeding differing types that push the JIT down different paths.
- Exclude warm-up timings from steady-state samples.
- Note whether real usage calls the function only a few times—in which case cold-start matters too.

No single warm-up iteration count fits every engine.

### 9.3. Taking Multiple Samples

A simple measurement pattern using `performance.now()`:

```ts
type Sample = {
  elapsedMs: number;
  checksum: number;
};

function measureOnce(
  run: () => number,
  rounds: number
): Sample {
  let checksum = 0;
  const start = performance.now();

  for (let i = 0; i < rounds; i++) {
    checksum += run();
  }

  return {
    elapsedMs: performance.now() - start,
    checksum
  };
}
```

`checksum` keeps results observable in the program. It doesn't block all compiler optimizations across every engine, yet helps avoid dead-code benchmarks that discard results.

Collect multiple independent samples rather than cranking up `rounds` until one lucky number appears.

### 9.4. Median and Percentiles

Timings suffer noise from OS schedulers, GC, or background tasks. Medians resist outlier spikes better than means, while p95 exposes the slow tail.

```ts
function percentile(
  sorted: readonly number[],
  p: number
): number {
  if (
    sorted.length === 0 ||
    !Number.isFinite(p) ||
    p < 0 ||
    p > 1
  ) {
    throw new RangeError("Invalid data or percentile");
  }

  const index = Math.ceil(p * sorted.length) - 1;
  return sorted[Math.max(0, index)];
}

function summarize(samples: readonly number[]) {
  if (samples.length === 0) {
    throw new RangeError("No samples");
  }

  const sorted = [...samples].sort((a, b) => a - b);
  const middle = Math.floor(sorted.length / 2);
  const median = sorted.length % 2 === 0
    ? (sorted[middle - 1] + sorted[middle]) / 2
    : sorted[middle];

  return {
    min: sorted[0],
    median,
    p95: percentile(sorted, 0.95),
    max: sorted[sorted.length - 1]
  };
}
```

With small sample counts, p95 has coarse resolution. Record sample counts and never treat one microbenchmark percentile as a production latency SLA.

### 9.5. A More Complete Benchmark Harness

```ts
type BenchmarkCase = {
  name: string;
  run: () => number;
};

function benchmark(
  testCase: BenchmarkCase,
  warmupRounds = 20,
  sampleCount = 30,
  roundsPerSample = 5
) {
  if (
    !Number.isSafeInteger(warmupRounds) ||
    warmupRounds < 0 ||
    !Number.isSafeInteger(sampleCount) ||
    sampleCount < 1 ||
    !Number.isSafeInteger(roundsPerSample) ||
    roundsPerSample < 1
  ) {
    throw new RangeError("Invalid benchmark configuration");
  }

  let checksum = 0;

  for (let i = 0; i < warmupRounds; i++) {
    checksum += testCase.run();
  }

  const samples: number[] = [];

  for (let sample = 0; sample < sampleCount; sample++) {
    const start = performance.now();

    for (let round = 0; round < roundsPerSample; round++) {
      checksum += testCase.run();
    }

    samples.push(
      (performance.now() - start) / roundsPerSample
    );
  }

  return {
    name: testCase.name,
    ...summarize(samples),
    samples: samples.length,
    checksum
  };
}
```

This harness is a learning scaffold. Production benchmarks should also log runtime version, hardware, input sizes, data state, warm-up protocol, test order, and git commit. Verify checksums/correctness before trusting timings.

`run` should execute a repeatable workload. If it mutates inputs, each pass sees altered state; reset inputs via a clear protocol and decide explicitly whether resets sit inside or outside the timer. On older Node.js without global `performance`, import the clock from `node:perf_hooks`; in browsers, `performance.now()` is the appropriate monotonic clock.

### 9.6. Avoid Self-Deceiving Benchmarks

Do not:

- Measure once and draw conclusions.
- Compare two variants on different inputs.
- Construct data in one variant without counting equivalent prep in the other.
- Run competing benchmarks concurrently on shared CPUs.
- Log inside the timed loop.
- Change dataset sizes across samples unrecorded.
- Measure only cache-hot runs when production accesses cold data.
- Ignore GC or temporary allocations.
- Cherry-pick one favorable run and discard the rest.

## 10. Workload Types and Dataset Sizes

A variant can win at 1,000 elements and lose at 10 million. Measure across scales.

| Size | Target insight |
| --- | --- |
| Very small | Call overhead, branching, setup cost |
| Small/medium | Cache-resident working sets |
| Large | Memory bandwidth and cache misses |
| Very large / chunked | Peak memory, throughput, coordination |
| Skewed data | Branch prediction and value distributions |
| Real data | Closest match to production behavior |

### 10.1. Synthetic vs. Real Data

Synthetic data ensures reproducibility and exercises edge cases. Real data captures true distributions, null rates, string lengths, cardinality, and locality.

Use both:

- Fixed synthetic fixtures for tests and comparisons.
- Anonymized snapshots or representative datasets authorized for benchmarking.
- Never dump sensitive production data into logs merely to reproduce performance.

### 10.2. Hot Cache vs. Cold Cache

Repeating one small array keeps it warm in cache. That matches production only when production reuses the same working set.

If production scans huge datasets or jumps randomly, cache-hot small-array benchmarks exaggerate gains. Simulate realistic access patterns.

## 11. Loop Fusion: Merging Loops

Two independent loops:

```ts
function transformSeparate(
  input: Float64Array,
  output: Float64Array
): void {
  for (let i = 0; i < input.length; i++) {
    output[i] = input[i] * 2;
  }

  for (let i = 0; i < output.length; i++) {
    output[i] = output[i] + 1;
  }
}
```

Can be fused:

```ts
function transformFused(
  input: Float64Array,
  output: Float64Array
): void {
  for (let i = 0; i < input.length; i++) {
    output[i] = input[i] * 2 + 1;
  }
}
```

### 11.1. Potential Benefits

- Eliminates one array traversal pass.
- Cuts intermediate reads/writes.
- Reduces temporary memory needs.
- Improves cache retention.

### 11.2. Correctness Preconditions

Both loops must have compatible ordering and data dependencies. If the second loop reads only element-wise outputs of the first, per-index fusion stays valid when elements are independent. If the first updates a region where the second reads neighbors, or order-sensitive side effects occur, fusion changes semantics.

Also check aliasing: `input` and `output` may share a buffer or overlapping views. Early writes in one form can alter values another loop hadn't read yet.

### 11.3. Fusion Is Not Always Better

Combining many operations into one loop increases live variables, register pressure, branches, and per-iteration complexity. If operations touch different working sets or don't always run together, fission can win.

## 12. Loop Fission: Splitting a Loop

A loop doing two jobs:

```ts
for (let i = 0; i < count; i++) {
  positions[i] += velocities[i] * dt;
  totals[i] += weights[i] * factors[i];
}
```

Can split into two passes:

```ts
for (let i = 0; i < count; i++) {
  positions[i] += velocities[i] * dt;
}

for (let i = 0; i < count; i++) {
  totals[i] += weights[i] * factors[i];
}
```

Fission reduces simultaneous active columns per loop, lets systems run on separate workers or chunks, lets unused passes be skipped, and can lower register pressure in some compilers.

However, it increases traversal count and may read/write shared columns multiple times. Keep fission only when workloads and benchmarks show real gains.

## 13. Loop Unrolling: Expanding Multiple Iterations

Standard loop:

```ts
function addScalar(
  input: Float64Array,
  output: Float64Array,
  scalar: number
): void {
  for (let i = 0; i < input.length; i++) {
    output[i] = input[i] + scalar;
  }
}
```

Unrolled by 4:

```ts
function addScalarUnrolled(
  input: Float64Array,
  output: Float64Array,
  scalar: number
): void {
  const length = input.length;
  let i = 0;
  const limit = length - (length % 4);

  for (; i < limit; i += 4) {
    output[i] = input[i] + scalar;
    output[i + 1] = input[i + 1] + scalar;
    output[i + 2] = input[i + 2] + scalar;
    output[i + 3] = input[i + 3] + scalar;
  }

  for (; i < length; i++) {
    output[i] = input[i] + scalar;
  }
}
```

### 13.1. Why Can It Be Faster?

Unrolling cuts loop-condition checks and exposes independent operations. It can also help compilers spot vectorization opportunities in some languages/runtimes.

### 13.2. Why Can It Be Slower?

- Larger code size increases instruction cache pressure.
- JITs may already auto-unroll or vectorize.
- More work per iteration raises register pressure.
- Tail handling adds complexity.
- Unroll factor mismatches workload or architecture.

Never assume unrolling by 4, 8, or 16 is optimal. Benchmark variants and test tails for every `N % factor`.

## 14. Loop-Invariant Code Motion and Precomputation

Loop-constant expressions can be hoisted out:

```ts
function scalePrepared(
  values: Float64Array,
  degrees: number
): void {
  const factor = Math.PI / 180 * degrees;

  for (let i = 0; i < values.length; i++) {
    values[i] *= factor;
  }
}
```

Compilers/JITs often hoist invariants automatically. Writing it explicitly improves clarity, yet should not be assumed to change speed by itself.

Verify the expression is truly invariant. If it calls property getters, mutable globals, or side-effecting functions, hoisting alters behavior.

## 15. Reordering Accesses and Data Layouts

For multidimensional data or matrices, loop nesting order affects locality.

Example *row-major* matrix:

```ts
function sumRowMajor(
  matrix: Float64Array,
  rows: number,
  cols: number
): number {
  let sum = 0;

  for (let row = 0; row < rows; row++) {
    const base = row * cols;

    for (let col = 0; col < cols; col++) {
      sum += matrix[base + col];
    }
  }

  return sum;
}
```

Column-major traversal order:

```ts
function sumColumnMajorOrder(
  matrix: Float64Array,
  rows: number,
  cols: number
): number {
  let sum = 0;

  for (let col = 0; col < cols; col++) {
    for (let row = 0; row < rows; row++) {
      sum += matrix[row * cols + col];
    }
  }

  return sum;
}
```

Both compute the same mathematical sum, yet addition order differs and floating-point bits can shift slightly. In a row-major flat array, outer-row / inner-column accesses contiguous elements; outer-column strides by `cols` between reads.

Never reorder loops when data dependencies or ordered side effects exist. For floats, re-check tolerances after reordering.

## 16. Branching, Early Exits, and Masks

Conditional loop:

```ts
function sumPositive(values: Float64Array): number {
  let sum = 0;

  for (let i = 0; i < values.length; i++) {
    if (values[i] > 0) {
      sum += values[i];
    }
  }

  return sum;
}
```

Can be written as an arithmetic mask:

```ts
function sumPositiveMask(values: Float64Array): number {
  let sum = 0;

  for (let i = 0; i < values.length; i++) {
    const value = values[i];
    const mask = Number(value > 0);
    sum += value * mask;
  }

  return sum;
}
```

The two differ on `NaN`, signed zero, non-finite inputs, or propagation semantics. For `NaN`, `value > 0` is false so the first skips it; the masked version evaluates `NaN * 0`, which remains `NaN`. Hence the two functions are **not equivalent** across all `Float64Array` inputs.

This shows why you cannot blindly swap a branch for a mask simply because it looks "branchless." If contracts guarantee finite inputs, both may agree arithmetically within that domain, yet still need benchmarking.

### 16.1. Early Exit

When searching for the first match, stopping early saves huge work:

```ts
function findFirstNegative(values: Float64Array): number {
  for (let i = 0; i < values.length; i++) {
    if (values[i] < 0) return i;
  }

  return -1;
}
```

Scanning the whole array might vectorize better, yet performs much more work when matches typically appear early. Benchmarks must reflect realistic match positions.

## 17. Typed Arrays and Conversion Costs

Typed arrays offer fixed-width elements and contiguous backing buffers. They help SoA and numeric workloads, yet do not automatically beat regular arrays on every loop.

Distinguish:

- **Compute-only benchmark:** inputs already sit in the target layout.
- **Pack + compute:** includes conversion from DTOs/objects.
- **End-to-end:** parse, validate, pack, compute, decode/serialize, and commit.

If production parses JSON for one computation, SoA conversion can cost more than loop savings. If a snapshot serves hundreds of system passes, packing amortizes across passes.

### 17.1. Numeric Types Affect Results

`Float32Array` rounds to binary32 on every store. `Float64Array` stores binary64. Comparing Float32 against a JavaScript `number` object baseline requires tolerances and explicit error contracts.

For integers, `Uint8Array`/`Uint16Array` have narrow bounds. Out-of-range writes wrap/truncate instead of throwing. Validate before writing if overflow is forbidden.

### 17.2. Buffer Aliasing

Two typed-array views can share one `ArrayBuffer`. Overlapping regions allow loop writes to corrupt values another part hasn't read yet.

Before using in-place transforms, specify:

- May input and output be the exact same view?
- Is partial overlap allowed?
- If so, which traversal direction must be used?
- Is a temporary buffer needed to preserve semantics?

Never assume two typed-array parameters point to disjoint memory.

## 18. SIMD: Measuring Both Vector Kernels and Integration Overhead

SIMD (*Single Instruction, Multiple Data*) processes multiple same-typed lanes in one operation. It fits independent numeric math like addition, multiplication, min/max, or transforms over contiguous arrays.

In JavaScript, typed arrays do not guarantee SIMD. Some engines vectorize simple loops; explicit SIMD typically requires WebAssembly SIMD or a supporting runtime/library.

### 18.1. Lane Model

```text
Scalar:
  out[0] = a[0] + b[0]
  out[1] = a[1] + b[1]
  out[2] = a[2] + b[2]
  out[3] = a[3] + b[3]

SIMD width 4:
  out[0..3] = a[0..3] + b[0..3]
```

This is a conceptual model; actual instructions, lane widths, and vector types depend on platform.

### 18.2. Tail Handling

With vector width 4 and `N=10`, two vector passes cover 8 elements, leaving 2 elements. Use a scalar tail or valid mask if supported.

Never read past the buffer just because the last lanes are unfilled.

### 18.3. Numerical Semantics

SIMD reductions can group lanes differently from sequential loops. If bitwise determinism is required, pin reduction trees and compiler/runtime flags. Test not only nice random inputs, but also huge magnitude gaps, negatives, zeros, subnormals, NaN, and infinity per contract.

### 18.4. Integration Overhead

SIMD benchmarks must include:

- Copying data into linear memory/modules if needed.
- Initializing or calling WebAssembly modules.
- JS–WebAssembly boundary call costs.
- Number of kernel invocations.
- Tail handling.
- Copying results back to JS if needed.
- Cold-start compile/instantiate costs when applications incur them.

Running kernels repeatedly on millions of elements amortizes setup. Processing 20 elements per request can lose to boundary overhead.

## 19. An AoS/SoA Benchmark with Result Verification

We can construct a deterministic fixture, clone data for each variant, run the same computation, and verify outputs before measuring.

### 19.1. Building the Fixture

```ts
type Particle = {
  x: number;
  y: number;
  vx: number;
  vy: number;
};

type ParticleSoA = {
  x: Float32Array;
  y: Float32Array;
  vx: Float32Array;
  vy: Float32Array;
};

function makeParticles(count: number): Particle[] {
  return Array.from({ length: count }, (_, i) => ({
    x: (i % 997) * 0.1,
    y: (i % 991) * 0.2,
    vx: ((i % 17) - 8) * 0.01,
    vy: ((i % 13) - 6) * 0.02
  }));
}

function toSoA(rows: readonly Particle[]): ParticleSoA {
  const n = rows.length;
  const result: ParticleSoA = {
    x: new Float32Array(n),
    y: new Float32Array(n),
    vx: new Float32Array(n),
    vy: new Float32Array(n)
  };

  for (let i = 0; i < n; i++) {
    const row = rows[i];
    result.x[i] = row.x;
    result.y[i] = row.y;
    result.vx[i] = row.vx;
    result.vy[i] = row.vy;
  }

  return result;
}
```

This fixture is deterministic and repeatable from indices. It is only one fixture; add production-representative data and edge cases too.

### 19.2. Cloning Before Each Run

```ts
function cloneAoS(rows: readonly Particle[]): Particle[] {
  return rows.map((row) => ({ ...row }));
}

function cloneSoA(data: ParticleSoA): ParticleSoA {
  return {
    x: data.x.slice(),
    y: data.y.slice(),
    vx: data.vx.slice(),
    vy: data.vy.slice()
  };
}
```

When measuring compute-only, clone outside the timed region. When production clones/copies every time, build a separate end-to-end benchmark including that work.

### 19.3. Same Update Logic

```ts
function stepAoS(rows: Particle[], dt: number): void {
  for (let i = 0; i < rows.length; i++) {
    const p = rows[i];
    p.x += p.vx * dt;
    p.y += p.vy * dt;
  }
}

function stepSoA(
  data: ParticleSoA,
  dt: number
): void {
  // Assumes columns are validated and share equal length.
  for (let i = 0; i < data.x.length; i++) {
    data.x[i] += data.vx[i] * dt;
    data.y[i] += data.vy[i] * dt;
  }
}
```

Outputs can differ because SoA uses Float32 while AoS uses `number`. To test exact Float32 semantics, round the baseline to Float32 at writes as well; to measure precision drift vs. binary64, check within chosen tolerances.

### 19.4. Verifying State Equivalence

```ts
function compareAoSToSoA(
  rows: readonly Particle[],
  data: ParticleSoA,
  tolerance: number
): void {
  if (
    rows.length !== data.x.length ||
    rows.length !== data.y.length ||
    rows.length !== data.vx.length ||
    rows.length !== data.vy.length
  ) {
    throw new Error("Layout sizes do not match");
  }

  for (let i = 0; i < rows.length; i++) {
    const row = rows[i];

    if (
      Math.abs(row.x - data.x[i]) > tolerance ||
      Math.abs(row.y - data.y[i]) > tolerance ||
      Math.abs(row.vx - data.vx[i]) > tolerance ||
      Math.abs(row.vy - data.vy[i]) > tolerance
    ) {
      throw new Error("Mismatch at particle " + i);
    }
  }
}
```

This assumes finite numbers. If inputs allow NaN/infinity, define explicit comparison rules. Across multi-step simulations, rounding drift accumulates; tests must match real step counts.

## 20. Interpreting Benchmark Results

Suppose an illustrative benchmark produces:

| Variant | p50 per pass (ms) | p95 (ms) | Verification |
| --- | ---: | ---: | --- |
| Baseline AoS | 4.8 | 5.6 | Pass |
| SoA compute-only | 3.5 | 4.1 | Pass within tolerance |
| SoA incl. pack/unpack | 5.2 | 6.4 | Pass within tolerance |
| SIMD kernel-only | 2.4 | 3.0 | Pass within tolerance |
| SIMD end-to-end | 4.9 | 6.1 | Pass within tolerance |

These numbers are **purely hypothetical illustrations**, not real measurements or runtime predictions.

Interpretation:

- SoA cuts loop time yet loses when packing/unpacking on every call.
- SIMD kernels run very fast yet boundary and copy costs erase end-to-end gains.
- p95 can regress even when p50 improves; check latency budgets.
- Any variant exceeding error contracts is rejected regardless of speed.
- Gains smaller than run-to-run noise lack proof to ship.

### 20.1. Computing Speedup and Percentage Improvement

Given baseline time `T_base` and variant time `T_new`:

\[
\text{speedup} = \frac{T_{\mathrm{base}}}{T_{\mathrm{new}}}
\]

\[
\text{improvement} =
\frac{T_{\mathrm{base}} - T_{\mathrm{new}}}
{T_{\mathrm{base}}} \times 100\%
\]

Example: baseline 5 ms, variant 4 ms:

- Speedup = 1.25×.
- Time reduced by 20%.

Never say "25% faster" when citing a 1.25× speedup; the two metrics use different denominators.

### 20.2. Relative Improvement Does Not Tell the Whole Story

Saving 1 ms matters under tight frame budgets, yet is negligible in nightly batch jobs. Relate gains to real latency budgets, throughput, energy, cloud spend, or CPU utilization.

## 21. Noise, Run Ordering, and Reproducibility

Benchmarks are affected by:

- CPU frequency scaling and thermal throttling.
- Background processes and OS schedulers.
- Unexpected GC or allocations.
- JIT compilation/deoptimization.
- Cache state.
- Memory pressure and paging.
- Runtime/OS/browser versions.
- Variant execution order.

### 21.1. Alternating Execution Order

Always running A before B exposes B to different cache/JIT/thermal states. Alternate order per batch or interleave A/B sequentially—never in parallel where they contend for CPU.

### 21.2. Recording Metadata

A benchmark report should record:

```json
{
  "runtime": "Actual Node.js version",
  "platform": "Actual OS/architecture",
  "commit": "Measured revision",
  "inputCount": 1000000,
  "warmupRounds": 20,
  "sampleCount": 30,
  "roundsPerSample": 5,
  "correctness": "PASS",
  "metric": "median and p95"
}
```

This schema is illustrative. Replace placeholders with actual measured metadata in real reports so placeholders are never mistaken for verified facts.

### 21.3. Avoid Cross-Environment Comparisons

Never compare a battery-powered laptop run against a plugged-in desktop, or different Node.js versions, and attribute differences to algorithms alone. Control environments or repeat on production-like machines.

## 22. Criteria to Keep, Revise, or Discard an Optimization

Keep a variant only when it clears all bars:

| Criterion | Keep when... | Do not keep when... |
| --- | --- | --- |
| Correctness | Passes tests and all contract edge cases | Diverges or skips edge cases |
| Error margin | Within domain-approved tolerances | Tolerances loosened just to pass tests |
| Performance | Repeatable, meaningful gain on target workloads | Within noise or wins only microbenchmarks |
| End-to-end | Gains survive pack/unpack and integration | Auxiliary costs erase kernel gains |
| Memory | Peak/retention stay within budget | Excessive allocation/GC or peak memory spikes |
| Complexity | Explainable, testable, maintainable | Adds risk and debugging cost for tiny gain |
| Compatibility | Supported reliably on target platforms | Works only on unguaranteed hardware/configs |
| Observability | Reproducible benchmarks and regression guards exist | Unverified claims after changes |

### 22.1. Define Thresholds Upfront

Before benchmarking, set concrete targets, e.g.:

- Cut median compute time by at least 10% on 1M-element workloads.
- p95 degrades by at most 5%.
- Outputs stay within 1e-5 absolute and 1e-6 relative tolerance.
- Peak memory stays within budget.
- End-to-end time improves, not just the kernel.

Thresholds must come from application requirements—never treat these example numbers as universal standards.

### 22.2. Keeping Optimizations for Non-Speed Reasons

Some changes improve readability or reduce allocations even with unchanged runtime. Keep them for those reasons, documenting the true goal—simplicity, lower memory, or less GC—without claiming unmeasured speedups.

### 22.3. Delete Failed Experiments

If an optimization violates contracts, fails to improve real workloads, or creates unjustified maintenance burden, delete the experimental code and keep the understandable baseline. Avoid leaving untested variant branches behind.

## 23. Regression Benchmarks in CI

CI benchmarks can catch regressions, yet shared runners are noisy. Separate:

- **Correctness tests:** run frequently, must be rock-solid.
- **Performance smoke tests:** wide thresholds catching catastrophic regressions.
- **Dedicated benchmarks:** controlled machines tracking percentiles and history.
- **Production telemetry:** verifying gains on real traffic.

### 23.1. Never Tie Correctness Tests to Wall-Clock Speed

Never write unit tests asserting "must finish under 1 ms" on shared CI. CPU load and virtualization vary timings. Correctness tests verify outputs and invariants.

### 23.2. Baseline Regression Thresholds

Alert when median or p95 shifts beyond a set ratio across multiple runs. Store history per hardware/runtime and collect multiple samples to avoid false alarms.

### 23.3. Measure After Integration

A microbenchmark may prove a loop is faster while the integrated app stays slow due to serialization, buffer copies, GC, downstream cache misses, contention, or init time.

Performance regression guards should cover critical module- or application-level paths.

## 24. Common Benchmarking and Optimization Pitfalls

| Pitfall | Consequence | Prevention |
| --- | --- | --- |
| Comparing time without checking results | Optimization drops data or alters semantics | Correctness gate before benchmarking |
| Single-sample runs | Noise produces false conclusions | Warm-up and multiple samples |
| Unobserved results | Benchmark skips actual work | Checksum/consume outputs and verify |
| Tiny inputs | Measures overhead, not production | Test multiple dataset scales |
| Always cache-hot inputs | Exaggerates locality | Include large working sets |
| Comparing AoS vs. SoA with mismatched precision | Different arithmetic semantics | Align precision or check tolerances |
| Omitting pack/unpack | Hides conversion cost | Measure compute-only and end-to-end |
| Unrolling without tails | Drops trailing elements or reads OOB | Test every remainder mod unroll factor |
| SIMD without tail handling | Data corruption or OOB | Scalar tail or valid mask |
| Branchless masking with NaN | Alters propagation | Validate input domains |
| Reordering additions | Rounding drift or lost determinism | Explicit arithmetic contracts |
| Checking p50 only | Ignores tail latency | Track p95/p99 per SLAs |
| Always running A before B | Order/JIT/cache bias | Alternate order and repeat independently |
| Logging inside timed loops | Measures I/O instead of compute | Remove logs from timed regions |
| Optimizing based on syntax myths | Unverified engine assumptions | Profile and benchmark target runtime |
| Keeping stale optimization branches | Raises maintenance cost | Delete non-beneficial variants |

## 25. Practice Exercises

### Exercise 1 — Contract Before Benchmark

A function computes the mean of a `Float32Array`. Describe behavior for empty arrays, NaN, Infinity, and intermediate sum overflow. Pick policies and write matching tests.

### Exercise 2 — Reference and Optimized

Write two sum-of-squares functions: one sequential loop and one unrolled with 4 accumulators. Compare across lengths 0 through 17. Explain why every remainder modulo 4 must be tested.

### Exercise 3 — Addition Order Error

For `a=1e16`, `b=-1e16`, `c=1`, compare `(a+b)+c` against `a+(b+c)`. Explain why reduction transformations can alter results.

### Exercise 4 — Branch vs. Mask

Compare summing positives using `if` vs. multiplying by a 0/1 mask. Craft a NaN input showing why they differ, and state what contract makes the replacement valid.

### Exercise 5 — Loop Fusion

Given two passes: normalize values, then apply a scaling factor. Write the fused version. Specify aliasing and side-effect preconditions for equivalence.

### Exercise 6 — Benchmark Harness

Write a harness with warm-up, 20 samples of 5 rounds each, returning median/p95. Add a checksum and explain why results must be consumed.

### Exercise 7 — Cache and Data Sizes

Design benchmarks for 1,000, 100,000, and 10,000,000 elements. What question does each size answer? Why can repeated small-array benchmarks misrepresent large workloads?

### Exercise 8 — SIMD Tail

A kernel uses 8 lanes on 1,003 elements. How many elements run in full vectors and how many remain in the tail? Propose safe tail handling.

### Exercise 9 — Measuring End-to-End

A pipeline receives JSON, parses, packs SoA, runs a SIMD kernel, and serializes results. Break down measurement stages and explain why kernel-only timing cannot decide alone.

### Exercise 10 — Deciding to Keep an Optimization

A variant is 18% faster in a microbenchmark yet only 1% faster end-to-end, regresses p95 by 7%, and adds complexity. Keep, revise, or discard? State what product conditions could change your decision.

### Exercise 11 — Regression Benchmarks

Design how to store benchmark metadata and alert on CI regressions. Distinguish correctness gates, performance smoke tests, and controlled-machine benchmarks.

<details>
<summary>Answer hints</summary>

**Exercise 1.** Decide whether empty arrays return 0 or throw; reject or propagate NaN/Infinity; intermediate sums can overflow even when elements are finite. Under a strict contract, validate inputs and verify finite outputs. Test each case separately.

**Exercise 2.** Main loop covers `floor(N/4)*4` elements, tail covers the rest. Testing `N=0..17` covers all residues 0,1,2,3 and multiple full passes. Compare within tolerances if addition order changed.

**Exercise 3.** Binary64 rounds intermediate steps; `(a+b)+c` yields 1 while `a+(b+c)` yields 0 here. Grouped reductions can change order and results.

**Exercise 4.** For NaN, `NaN > 0` is false so the branch skips adding; yet `NaN * 0` stays NaN. Masking is valid only if contracts exclude NaN and values stay in validated domains.

**Exercise 5.** Fusion computes both steps per element in one pass. Ensure no consumer reads the intermediate array, no order-dependent side effects sit between passes, and no aliasing lets early writes corrupt unread inputs.

**Exercise 6.** Run warm-up first, time multiple rounds per sample with `performance.now()`, store per-round durations, sort samples for median/p95, and fold outputs into checksum. Checksums prevent dead-code elimination.

**Exercise 7.** 1k exposes small overhead; 100k reflects mid-size working sets; 10M exposes memory bandwidth and large working sets. Small arrays stay cache-resident across runs, misrepresenting large datasets.

**Exercise 8.** 1,003 = 125 × 8 + 3. Process 1,000 elements via vectors, leaving 3 for a scalar tail or safely bounded mask; never read past buffer bounds.

**Exercise 9.** Measure parse, validate, pack, kernel init/call, compute, copy/decode, serialize, and end-to-end total. Boundary/copy costs can erase kernel gains.

**Exercise 10.** If end-to-end latency is the goal, a 7% p95 regression with 1% median gain favors revising or discarding; weigh product budgets, stability, and whether that microbenchmark truly bottlenecks production. Never keep solely for an 18% microbenchmark number.

**Exercise 11.** Store commit, runtime, OS/CPU, input size/distribution, warm-up, sample count, checksum, and correctness status. Run CI correctness always; smoke tests with wide bounds; precise benchmarks on controlled machines against same-environment baselines.

</details>

## 26. Pre-Commit Checklist for Loop Optimizations

### Contracts and Correctness

- [ ] Inputs, outputs, mutation, numeric bounds, and edge cases are documented.
- [ ] Readable reference implementation exists.
- [ ] Oracle or independent examples validate the reference.
- [ ] Full outputs compared, not just a checksum.
- [ ] Absolute/relative tolerances match business rules.
- [ ] NaN, Infinity, signed zero, overflow, and underflow policies are clear.
- [ ] Tails, lengths 0/1, and remainders mod vector/unroll factor are tested.
- [ ] Aliasing and overlapping memory contracts are explicit.

### Benchmarking and Profiling

- [ ] Hotspot confirmed via profiler or telemetry.
- [ ] Benchmark data and environment reflect real workloads.
- [ ] Warm-up isolated from steady-state samples.
- [ ] Sufficient samples with median/p95 statistics.
- [ ] Outputs consumed and correctness verified.
- [ ] Logging, parsing, and unwanted allocations excluded from compute measurements.
- [ ] Multiple dataset sizes and distributions measured.
- [ ] Pack/unpack and end-to-end paths measured.
- [ ] Runtime, hardware, commit, and input metadata recorded.

### Engineering Decision

- [ ] Gain exceeds noise and matters to product budgets.
- [ ] p95/p99 latency and peak memory meet targets.
- [ ] SIMD handles tails safely and preserves semantics.
- [ ] Added complexity is justified clearly.
- [ ] Regression tests/benchmarks protect gains.
- [ ] Unbeneficial experimental variants removed.

## 27. Glossary and Conclusion

- **Reference implementation:** clear implementation used as the behavioral baseline.
- **Oracle:** independent source verifying expected outputs.
- **Correctness gate:** verification step required before comparing speeds.
- **Absolute tolerance:** fixed absolute error threshold.
- **Relative tolerance:** error threshold scaled by result magnitude.
- **Warm-up:** preparatory runs bringing runtimes/JITs toward steady state.
- **Microbenchmark:** measurement of a small isolated code segment.
- **End-to-end benchmark:** measurement of the full application path.
- **CPU profiling:** analyzing CPU time by function and call path.
- **Loop fusion:** merging multiple loops into one.
- **Loop fission:** splitting one loop into multiple loops.
- **Loop unrolling:** executing multiple iterations per loop body pass.
- **Loop-invariant code motion:** hoisting unchanging computations outside a loop.
- **Branchless code:** expressing selection/conditions without explicit branches; not automatically faster or equivalent.
- **Tail loop:** remainder elements insufficient for a full vector/unroll group.
- **SIMD:** one instruction processing multiple same-typed data lanes.
- **JIT:** dynamic compilation at runtime.
- **GC:** garbage collection reclaiming unreferenced memory.
- **Cache locality:** how closely data is accessed in space or time.
- **Aliasing:** multiple references/views pointing to overlapping memory.
- **Determinism:** repeatable outputs given identical inputs and contracts.

**Conclusion:** Loop optimization is a hypothesis requiring proof. First establish contracts, build a reference implementation, and verify all outputs—including floating-point error, edge cases, and SIMD tails. Then profile to locate hotspots, benchmark with warm-up and multiple samples, and measure both kernels and end-to-end pipelines. Keep fusion, unrolling, SoA, or SIMD only when gains are stable, meaningful for real workloads, preserve correctness, and justify maintenance costs. When measurements fail to prove a benefit, the simpler, easier-to-verify version is the better choice.
