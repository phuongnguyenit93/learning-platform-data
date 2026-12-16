# Avoiding Dead-Code Elimination and Constant Folding in Measurements

A loop that appears to run millions of iterations can measure near zero time. That does not necessarily prove the algorithm is ultra-fast: **the compiler can eliminate computations that produce no observable result or precompute expressions that depend only on constants**. If you use such numbers to decide on moving an application from AoS to SoA, chunking ECS data, or adopting SIMD, you may be choosing an architecture based on **work that vanished from the machine code**.

This lesson belongs to the **Performance Measurement** chapter of the **DATA_ORIENTED_PROGRAMMING** module. In this module, data-oriented thinking puts contracts first, minimizes uncontrolled mutable state, and separates processing from data models; memory layout, locality, ECS, batching, and SIMD techniques are evaluated through meaningful experiments. The focus here is **dead-code elimination (DCE)**, **constant folding**, related compiler/JIT optimizations, and designing measurements representative of real workloads.

Starting point: **compiler optimizations are not bugs to be disabled**. If work truly does not need to be done, removing it is right. A benchmark is wrong when we intend to measure necessary work yet hand the compiler a program whose result **has no impact on observable behavior**.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain **dead-code elimination**, **constant folding**, **constant propagation**, **loop-invariant code motion**, and how they affect benchmarks.
2. Distinguish **code that can be legitimately optimized** from **a measurement that accidentally altered the workload**.
3. Identify a computation's **observable output** and how to consume it at the appropriate scope.
4. Understand why `@Benchmark` return values, `Blackhole.consume`, `@State`, `@Param`, warm-up, and forks are useful in JMH.
5. Design Node.js benchmarks with runtime-generated inputs, result verification, multiple timing samples, and a read sink.
6. Use `benchmark::DoNotOptimize` and `benchmark::ClobberMemory` concepts appropriately in C++.
7. Distinguish **kernel-only benchmarks** from **end-to-end benchmarks** including layout conversion, allocation, I/O, or GC.
8. Verify AoS/SoA/ECS/batch/SIMD optimizations via **per-ID correctness**, not merely an aggregate checksum.
9. Choose representative inputs, working-set sizes, and branch distributions.
10. Analyze multiple result samples, prepare reproducibility details, and know when profilers or machine code inspection are needed.

## 2. A benchmark is an experiment on a work contract

A useful benchmark follows a structured flow:

~~~mermaid
flowchart TD
    A["Define work and unit of measurement"] --> B["Create input with clear domain and distribution"]
    B --> C["Verify correctness"]
    C --> D["Warm-up / prepare runtime"]
    D --> E["Run workload and collect timings"]
    E --> F["Results are consumed/observed"]
    F --> G["Multiple samples, statistics, and interpretation"]
    G --> H["Cross-check against end-to-end"]
~~~

**Defining one operation** comes before reading the clock. It may be a single value calculation, one scan of 65,536 elements, one batch of 4,096 entities, or one request from receipt to commit. If two versions have different operation counts, comparing per-call timings directly is meaningless.

| Component | Question |
| --- | --- |
| Input | Do data values vary across elements/cases? Do they resemble production? |
| Work | What must be read, computed, written, checked, and returned? |
| Observation | Do results reach a boundary that the compiler/runtime must preserve? |
| Timing scope | Are setup, conversion, allocation, encoding, or I/O inside or outside the timed region? |
| State | Does each measurement use the same snapshot or does state evolve? |
| Statistics | How many samples, forks/processes, and what is the variance? |
| Correctness | Is there an oracle checking every ID/field, not just a total? |

In DOP, distinguishing **correct data and correct results** is especially critical: a kernel that only computes a sum can be faster than a kernel updating full state, not because of a better layout—**the two computations do not perform the same work**.

## 3. Dead-code elimination: work with no consumer

**Dead-code elimination** is an optimization that removes computations whose results and side effects cannot affect observable behavior under the language model.

~~~cpp
// C++: counter-example, not a valid benchmark.
int transform(int x) {
    return x * x + 17;
}

void broken() {
    for (int i = 0; i < 1'000'000; ++i) {
        transform(7); // Return value discarded.
    }
}
~~~

With appropriate optimizations, the compiler can inline `transform`, detect the unused value, eliminate the multiplication, and even remove the entire loop. **Do not deduce one million computations in the binary from one million iterations in source code**.

Similar Java situation:

~~~java
static long transform(long x) {
    return x * x + 17;
}

static void broken() {
    for (int i = 0; i < 1_000_000; i++) {
        transform(7); // Not returned, stored, or consumed.
    }
}
~~~

The JIT can drop pure computations when results are unused; actual behavior depends on the JVM, profiling state, and surrounding code. **Do not claim every JVM or every build always deletes the code completely**—the issue is that the benchmark gives no basis to trust how much work was executed.

### Three reasons timings appear near zero

1. The computation was actually eliminated.
2. The compiler reduced the work into a cheaper equivalent expression.
3. The duration falls below the measurement's useful resolution, swamped by clock/runner overhead.

A timer by itself **does not prove which instructions executed**. If results look anomalous, re-examine observation, data, harness, and—when needed—compiled code.

## 4. Making results observable without changing the problem

For pure computations, the standard approach is to **return an input-dependent value** or pass results to a **sink consumed by the harness**:

~~~java
static long sumSquares(int[] data) {
    long sum = 0;
    for (int value : data) {
        sum += (long) value * value;
    }
    return sum;
}
~~~

If an appropriate harness uses the return value of `sumSquares`, the compiler cannot easily drop the entire reduction just because nobody reads it. Yet changing a method from `void` to `long` **does not protect the measurement** if the caller discards the return value.

### Do not log inside every iteration

A crude anti-DCE workaround is calling `System.out.println` or `console.log` per element. The benchmark then measures mostly **I/O and log locking/synchronization** rather than the kernel.

For an N-element reduction, typically:

1. Read data and accumulate into local variables inside the hot loop.
2. Return/consume **one result per kernel invocation**.
3. Verify correctness in a separate, untimed step.

If the product requirement **must emit every individual result**, an end-to-end benchmark must include that cost. There is no single sink right for every workload; **observation granularity is part of the work definition**.

## 5. Constant folding: even used results can be precomputed

**Constant folding** collapses an expression containing known values into an equivalent result at compile time or once the JIT has enough information.

~~~java
int answer = 2 * 3 * 7; // May be replaced with 42.
~~~

In a measurement:

~~~java
static int misleadingConstant() {
    int sum = 0;
    for (int i = 0; i < 1_000_000; i++) {
        sum += 2 * 3 * 7;
    }
    return sum;
}
~~~

Even though `sum` is returned, the compiler can still replace `2 * 3 * 7` with `42`, or transform the loop under valid rules. If the goal is measuring “one million multiplications on runtime values”, this is the wrong input.

**Do not blame the compiler.** If real business logic always needed `2×3×7`, precomputing it is sensible. The problem arises only when a benchmark intends to represent **millions of varying values** yet supplies the exact same constant-foldable expression.

### Constant propagation widens folding opportunities

~~~java
static long calculate(long x, long factor) {
    return x * factor + 5;
}

static long constantCase() {
    return calculate(7, 12);
}
~~~

If the compiler inlines `calculate`, it can know both arguments and simplify the computation. Moving the calculation into another function **does not prevent optimization**, especially when the runtime aggressively inlines small functions.

## 6. Loop-invariant code motion: no longer computed per iteration

**Loop-invariant code motion (LICM)** hoists computations independent of the loop index outside the loop when semantics are preserved.

~~~java
static double magnitude(double value) {
    return Math.sqrt(value * value + 1.0);
}

static double misleading(int n) {
    double sum = 0;
    for (int i = 0; i < n; i++) {
        double scale = magnitude(3.0); // Does not depend on i.
        sum += scale;
    }
    return sum;
}
~~~

You cannot assume every iteration executes a square root. The runtime can compute `scale` once, specialize, or simplify further.

If the real algorithm computes per element:

~~~java
static double magnitudeSum(double[] values) {
    double sum = 0;
    for (double value : values) {
        sum += Math.sqrt(value * value + 1.0);
    }
    return sum;
}
~~~

Now the work depends on the input. However, the benchmark **includes array reads**; if you only want to measure the latency of a single arithmetic operation, you must design a different experiment and disclose its overhead/data source.

### Hoisting outside the loop may be the right optimization

If the real product only needs one scale for an entire batch, computing `scale` once is good design. Do not try to force the compiler to recompute a million times just to produce “high operation count” numbers; measure **how the product actually uses data**.

## 7. Other related optimization mechanisms

| Mechanism | What it can do | Benchmark trap |
| --- | --- | --- |
| **Inlining** | Embeds callee body into the call site for joint optimization. | A fixed-argument call no longer matches a general call. |
| **Common subexpression elimination** | Reuses results of equivalent expressions. | Two expressions in source do not necessarily run twice. |
| **Strength reduction** | Uses cheaper operations preserving semantics. | Counting multiplications/divisions in source as real instructions. |
| **Loop unrolling** | Processes multiple iterations in one group. | Loop overhead does not scale linearly with iteration count. |
| **Auto-vectorization** | Combines multiple elements into SIMD instructions. | Fewer instructions do not mean code was deleted. |
| **Escape analysis** | Analyzes whether an object escapes scope. | Measuring “object allocation” when runtime does not actually allocate. |
| **Scalar replacement** | Replaces an object with scalar values when valid. | Extrapolating short-lived object cost to long-lived retained objects. |
| **Devirtualization** | Converts some virtual calls into direct/inlined calls. | Results depend on runtime type distribution. |

**General rule:** never read source line counts as physical operation counts. The compiler is allowed to transform code as long as language/runtime semantics are preserved.

## 8. Escape analysis: object-allocation benchmarks can also mislead

~~~java
record Point(double x, double y) {}

static double createThenRead(double x, double y) {
    Point p = new Point(x, y);
    return p.x() + p.y();
}
~~~

In suitable contexts, the JIT can prove `p` does not escape elsewhere and apply **scalar replacement**; the object may never appear as a full heap allocation.

**Two different questions exist:**

- Real software creates a short-lived value object and reads two fields: eliminating the allocation can be a legitimate benefit.
- Real software creates **one million objects retained in collections/caches**: you must measure heap occupancy, references, locality, GC, and object lifetimes.

Never generalize the first case into “Java objects cost zero memory”. Conversely, forcing every object into a global sink solely to make them escape can make the benchmark **stop resembling real code**.

## 9. Experiment boundaries: setup, measure, verify

~~~text
SETUP (outside kernel timing):
  - Generate inputs with varying values.
  - Check data contract and reference output.
  - Create needed state, warm up runtime.

MEASURE:
  - Run one clear unit of work.
  - Return/consume input-dependent results.
  - Do not log or read clocks per element.

VERIFY (outside timing):
  - Compare results against oracle.
  - Confirm IDs and ordering match contract.
  - Analyze multiple samples and memory metrics.
~~~

**Intentional exception:** if the application must decode, allocate, validate, convert, or serialize on every request, measure those steps in a **separate end-to-end benchmark**, rather than excluding them from all experiments.

### Why two measurements are needed

| Benchmark | Includes | Answers |
| --- | --- | --- |
| **Kernel-only** | Existing input, timing main computation/read/write. | Which layout or algorithm processes existing data faster? |
| **End-to-end** | Load, validate, convert layout, compute, emit output, allocation/GC. | Should this architecture be deployed in production? |

SoA may win kernel-only yet lose end-to-end if every request must **copy AoS → SoA → AoS**. That is a difference in workload, not a contradiction in data.

## 10. Choosing a sink at the right scope

A sink is a boundary so results are not treated as unused. For example:

~~~java
static double reduce(double[] values) {
    double sum = 0;
    for (double value : values) {
        sum += value * 1.25;
    }
    return sum;
}
~~~

If the harness consumes `reduce(values)`, that is an output at **kernel-invocation** granularity. By contrast, the following easily distort measurements:

- Writing a `volatile` field per element.
- Calling `System.out.println` per element.
- Allocating a new wrapper object for `double` on every iteration.
- Putting mutex/atomic operations inside a hot loop when the product does not need them.
- Computing an expensive hash just to “protect output” when the app does no such hashing.

Writing `sink = result` at the end can be cheaper than a per-element sink yet still carries its own semantics. On the JVM, **the JMH harness is usually more appropriate than a handwritten volatile field**.

## 11. JMH: dedicated tool for JVM microbenchmarks

**Java Microbenchmark Harness (JMH)** is built to avoid many pitfalls:

- `@Benchmark` defines the measured unit of work.
- Return values or `org.openjdk.jmh.infra.Blackhole` consume results.
- `@State` manages data used in the benchmark.
- `@Setup` and `@TearDown` control state lifecycle.
- `@Param` varies input sizes and values.
- `@Warmup`, `@Measurement`, `@Fork` separate execution phases.
- Modes such as throughput, average time, and sample time match different goals.

**JMH does not turn bad input into a valid workload.** A benchmark using `@Benchmark` and `Blackhole` can still suffer from constant folding, wrong scope, or unrealistic data distributions.

These examples assume the project includes **`jmh-core`** and the annotation processor **`jmh-generator-annprocess`** at compatible versions. Classes importing JMH cannot be compiled with plain JDK alone without the dependency/harness.

## 12. JMH: return values prevent discarding results

~~~java
import org.openjdk.jmh.annotations.Benchmark;

public class ReturnBench {
    static long compute(long x) {
        long r = x;
        for (int i = 0; i < 100; i++) {
            r = r * 31 + i;
        }
        return r;
    }

    @Benchmark
    public long measured() {
        return compute(17);
    }
}
~~~

In JMH, **a benchmark's return value is consumed by the harness**, reducing the risk that the whole calculation is dropped as unused.

However, the input `17` is still a **constant**. A benchmark measuring varying data must go beyond adding a return:

1. Generate realistic data at runtime.
2. Store it in `@State` with a clear lifecycle.
3. Read that data inside `@Benchmark`.
4. Verify results semantically and measure across multiple `@Param` values.

## 13. JMH: `Blackhole` protects outputs, not optimization locks

~~~java
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.infra.Blackhole;

public class BlackholeBench {
    static long compute(long x) {
        long r = x;
        for (int i = 0; i < 100; i++) {
            r = r * 31 + i;
        }
        return r;
    }

    @Benchmark
    public void measure(Blackhole blackhole) {
        long answer = compute(17);
        blackhole.consume(answer);
    }
}
~~~

`Blackhole.consume(answer)` ensures the result is used in a way the harness understands. It **does not force the CPU to keep every source-level multiplication intact**, nor does it turn `compute(17)` into random input. The compiler is still entitled to produce **an equivalent result with less work**.

### Return vs. Blackhole?

| Approach | When appropriate | Note |
| --- | --- | --- |
| Return a primitive/object from `@Benchmark` | Kernel has a single result to preserve. | Input must not be a fake constant placeholder. |
| `Blackhole.consume` at kernel end | Multiple outputs or existing `void`-returning structure. | Do not consume per element unnecessarily. |
| Real side effect | Real app writes state, I/O, atomics, commits. | Measure full workload and synchronization cost. |

Both consumption mechanisms have different overheads/optimization conditions; **do not compare a return-benchmark against a blackhole-benchmark and attribute the gap to the data**.

## 14. Full JMH example: runtime input arrays, warm-up, and forks

The example below measures **one invocation scanning the whole array and returning the sum**. Data is created outside timing, across varying sizes and `dt` values:

~~~java
import org.openjdk.jmh.annotations.*;
import java.util.SplittableRandom;
import java.util.concurrent.TimeUnit;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 4)
@Measurement(iterations = 6)
@Fork(2)
public class ArrayScanBench {

    @Param({"1024", "65536"})
    public int length;

    @Param({"0.016", "0.25"})
    public double dt;

    private double[] x;
    private double[] velocity;

    @Setup(Level.Trial)
    public void setup() {
        x = new double[length];
        velocity = new double[length];
        SplittableRandom random = new SplittableRandom(1234567L);
        for (int i = 0; i < length; i++) {
            x[i] = random.nextDouble(-1000.0, 1000.0);
            velocity[i] = random.nextDouble(-100.0, 100.0);
        }
    }

    @Benchmark
    public double integrateAndReduce() {
        double sum = 0.0;
        for (int i = 0; i < x.length; i++) {
            sum += x[i] + velocity[i] * dt;
        }
        return sum; // JMH consumes invocation output.
    }
}
~~~

### What this example gets right

- Arrays are populated **at runtime** using a PRNG with a fixed seed.
- Each invocation depends on array elements rather than computing `f(7)`.
- The sum is returned for JMH to consume.
- `@State(Scope.Thread)` separates state per thread under JMH rules.
- `@Param` tests multiple data sizes and `dt` values.
- Setup is excluded from per-kernel-call timings.
- Warm-up and forks help inspect different JIT states.
- Reporting unit is **microseconds/scan**, since one `@Benchmark` scans the whole array.

### What is not yet proven

This example **does not** tell how fast a real app runs when allocating arrays, converting AoS to SoA, building indexes, writing outputs, or serializing. It also does not verify data per ID and cannot conclude SIMD was definitely used.

**Runtime input does not disable all optimizations.** The JIT may still legally optimize preserving semantics; the goal is to avoid degenerate cases where inputs are all constants or outputs are discarded.

## 15. Warm-up and forks: conditions behind JVM numbers

The JVM may start with the interpreter or tiered compilation before optimizing hot code. Early invocations can include **class loading, JIT compilation, profiling, initialization, and page faults**.

~~~text
First invocation:
  warm caches? class loading? interpreter? compiler busy?

Later invocations:
  inlining, specialized code, loop optimizations...

Much later invocations:
  possible deopt/recompile, GC, thermal throttling...
~~~

**Warm-up is not merely dropping the first three samples.** Observe and choose measurement modes matching the goal. A one-shot CLI may need **cold-start end-to-end** benchmarks, not steady-state after millions of invocations.

### What do forks solve?

`@Fork` runs measurements in separate JVM processes per JMH configuration, reducing dependence on one process's state such as profile/type assumptions or heap layout. It **does not remove** OS scheduler noise, CPU temperature, turbo boost, memory contention, or background processes.

To compare two options, keep consistent:

1. Runtime/JDK/GC/heap limits.
2. Input sizes and distributions.
3. Warm-up, measurement, and fork counts.
4. Work unit and output semantics.
5. Multi-sample statistics and noise levels.

## 16. Do not measure setup if you only want to measure the kernel

An easy-to-confuse example:

~~~java
// Illustration of a DIFFERENT workload from kernel-only.
@Benchmark
public double prepareAndSum() {
    double[] values = new double[10_000];
    for (int i = 0; i < values.length; i++) {
        values[i] = Math.random();
    }
    double sum = 0;
    for (double value : values) sum += value;
    return sum;
}
~~~

This snippet combines **allocation + random generation + array writes + summation**, not just scanning an existing array. If that is indeed the per-request work, keep it in an end-to-end benchmark and name it accurately.

Another note: the JIT may optimize allocation depending on whether objects escape scope. **Do not infer actual heap bytes from the count of `new` statements in source code**.

## 17. Breaking down measured time by work unit

If JMH reports `t` microseconds for one call scanning `N` rows, nanoseconds per row is merely a conversion:

\[
\text{ns/row}=\frac{t\times 1000}{N}.
\]

In a **hypothetical example** scanning 10,000 rows in 20 microseconds:

\[
\frac{20\times1000}{10{,}000}=2\text{ ns/row}.
\]

This is an **amortized average time for throughput**, not meaning each row independently takes 2 ns; CPUs use pipelining, vectorization, prefetching, and concurrent memory accesses.

If option A processes 1,000 rows/call and B processes 10,000 rows/call, **never compare ns/invocation directly**. Normalize units and confirm both execute the same amount of work.

## 18. Checking correctness outside the timing region

A consumed result **does not imply a correct result**:

~~~text
AoS: x_new[id] = x[id] + vx[id] * dt
SoA: x_new[row] = x[row] + vx[row] * dt
~~~

If SoA accidentally permutes the `vx` column across wrong rows, the sum of all `x_new` can still be **identical** in ideal arithmetic:

\[
\sum_i(x_i+v_i\Delta t)
=\sum_i x_i+\Delta t\sum_i v_i.
\]

Addition does not distinguish the ordering of `v_i` in the total, yet individual entities receive the **wrong** positions. Therefore:

- Anti-DCE can consume a sum or result at the benchmark boundary.
- **Correctness** must compare **every value by persistent ID**, not just sums.
- Property-based tests should generate permutations/swap-removes/chunk changes and check against an independent model.
- Golden cases need known expected values, e.g., `x=2, vx=3, dt=0.5` yields `x_new=3.5`.

These are two **independent yet complementary** obligations: work must be observable, and results must be correct.

## 19. Node.js/V8: unused results and constant inputs

In JavaScript, wrapping a loop in `console.time`/`performance.now` does not guarantee all operations inside the loop still execute.

~~~javascript
function calculate(value) {
  return Math.sqrt(value * value + 17);
}

function suspicious() {
  for (let i = 0; i < 1_000_000; i++) {
    calculate(7); // Output unused; input constant.
  }
}
~~~

V8 **can** eliminate or specialize computations depending on JIT state. Do not assert this snippet is definitely deleted or definitely runs one million square roots in every Node.js version. What is certain is that **the benchmark design provides no basis to trust it measures one million calculations on varying inputs**.

### Different input per row

~~~javascript
function sumMagnitude(values) {
  let sum = 0;
  for (let i = 0; i < values.length; i++) {
    const value = values[i];
    sum += Math.sqrt(value * value + 17);
  }
  return sum;
}
~~~

If a harness genuinely consumes the return value of `sumMagnitude` and the array is populated at runtime, the measurement has a sounder basis. However, it **includes array reads** and locality effects; data that is too small may reside completely in cache, unlike a large stream.

### Do not generate random numbers inside the timed loop unless needed

~~~javascript
// If you only want to measure sqrt, this is a different benchmark:
for (let i = 0; i < n; i++) {
  sum += Math.sqrt(Math.random() + 17);
}
~~~

The cost of `Math.random()` becomes part of the workload. When the goal is a kernel processing existing data, **generate inputs before timing** and state the measurement boundary.

## 20. Node.js: runnable benchmark example

The example below uses only built-in APIs in modern Node.js. Save as `bench-layout.mjs` and run with `node bench-layout.mjs`. It compares:

- **AoS:** array of objects, each object having `x` and `vx`.
- **SoA:** two `Float64Array` typed arrays.

Both evaluate the exact same formula:

\[
S=\sum_{i=0}^{N-1}\left(x_i+v_i\Delta t\right).
\]

To limit DCE/folding distortion, inputs are populated by a deterministic PRNG **at runtime**, results depend on inputs and flow into a sink printed after timing. Both versions are also checked for equivalence before and after timing.

~~~javascript
// bench-layout.mjs
import { performance } from "node:perf_hooks";

const N = 200_000;
const DT = 0.125;
const WARMUP = 12;
const REPEATS = 5;
const ROUNDS = 9;

// PRNG solely for generating benchmark data, not for security.
let state = 0x13579bdf;
function nextU32() {
  state ^= state << 13;
  state ^= state >>> 17;
  state ^= state << 5;
  return state >>> 0;
}

const x = new Float64Array(N);
const vx = new Float64Array(N);
for (let i = 0; i < N; i++) {
  x[i] = ((nextU32() % 2001) - 1000) / 4;
  vx[i] = ((nextU32() % 201) - 100) / 8;
}

// AoS uses the exact same values as SoA; do not use two different datasets.
const rows = Array.from({ length: N }, (_, i) => ({
  x: x[i],
  vx: vx[i]
}));

function scanSoA() {
  let sum = 0;
  for (let i = 0; i < x.length; i++) {
    sum += x[i] + vx[i] * DT;
  }
  return sum;
}

function scanAoS() {
  let sum = 0;
  for (let i = 0; i < rows.length; i++) {
    const row = rows[i];
    sum += row.x + row.vx * DT;
  }
  return sum;
}

function assertClose(a, b) {
  const tolerance = 1e-12 * Math.max(
    1, Math.abs(a), Math.abs(b)
  );
  if (!Number.isFinite(a) || !Number.isFinite(b) ||
      Math.abs(a - b) > tolerance) {
    throw new Error("AoS and SoA are not equivalent");
  }
}

const expected = scanAoS();
assertClose(expected, scanSoA());

// Sink outside element loop; print after measuring.
let observedSink = 0;
function measureOne(fn) {
  const started = performance.now();
  for (let i = 0; i < REPEATS; i++) {
    observedSink += fn();
  }
  return (performance.now() - started) / REPEATS;
}

function median(samples) {
  const ordered = [...samples].sort((a, b) => a - b);
  return ordered[Math.floor(ordered.length / 2)];
}

// Separate warm-up for both paths.
for (let i = 0; i < WARMUP; i++) {
  assertClose(expected, scanAoS());
  assertClose(expected, scanSoA());
}

const aosSamples = [];
const soaSamples = [];

// Alternate measurement order by round to reduce fixed drift.
for (let round = 0; round < ROUNDS; round++) {
  if (round % 2 === 0) {
    aosSamples.push(measureOne(scanAoS));
    soaSamples.push(measureOne(scanSoA));
  } else {
    soaSamples.push(measureOne(scanSoA));
    aosSamples.push(measureOne(scanAoS));
  }
}

// Separate check, not slowing down timed invocations.
assertClose(expected, scanAoS());
assertClose(expected, scanSoA());

console.log("N:", N, "rows");
console.log("AoS median (ms/scan):", median(aosSamples));
console.log("SoA median (ms/scan):", median(soaSamples));
console.log("AoS samples:", aosSamples);
console.log("SoA samples:", soaSamples);
console.log("Observable sink:", observedSink);
~~~

### Interpreting the measurement accurately

1. One invocation of `scanAoS` or `scanSoA` scans **N rows**, not one row.
2. `performance.now()` is called only at multi-invocation boundaries; no per-element timer overhead.
3. Results are added to `observedSink` and printed at the end. Sink cost is **one addition per kernel invocation**, not per element.
4. AoS uses the exact values populated in SoA, avoiding comparison of two different input sets.
5. Data is generated at runtime and varies; this is **not a guarantee that the compiler performs no optimizations**.
6. Warm-up runs before sampling; JIT deoptimization, GC, or cache effects can still occur during measurement.
7. Alternating AoS/SoA order reduces **one kind of order bias** rather than eliminating all noise.
8. Both approaches use `Float64`/JavaScript `number` for the same expression; the example avoids mixing precision changes into layout differences.
9. The benchmark does not measure **creating AoS objects, allocating typed arrays, converting layouts, GC, or emitting outputs**.
10. Run across multiple processes, multiple sizes N, and multiple input distributions when drawing application-level conclusions.

**Methodological note:** two reductions returning the same sum can still pass even if ID/row mapping is broken in other algorithms. When comparing kernels that actually update individual entity positions, test per-ID detail; `assertClose(sumA,sumB)` only guards the oracle of this summation task.

## 21. Why an observable sink is not enough to prove correctness

Suppose for every row:

\[
x'_i=x_i+v_i\Delta t.
\]

If a candidate accidentally permutes `v_i` across entities, the sum `\sum_i x'_i` can still stay identical because:

\[
\sum_i x_i+\Delta t\sum_i v_i
\]

does not depend on permuting the velocity vector. Yet each individual entity receives the wrong velocity.

Therefore:

- **Anti-DCE:** consume a sum or representative result at the benchmark boundary.
- **Correctness checks:** compare every output by **stable ID** against a reference/model.
- **Layout checks:** physical row permutations must be applied synchronously across all columns; per-ID output comparisons must remain valid.
- **Numeric checks:** if the candidate uses float32 or a different reduction order, require an appropriate tolerance contract.

A benchmark can consume results properly while **the benchmarked algorithm is still wrong**. Conversely, a correct algorithm can be mis-measured when the compiler eliminates unconsumed code. Both layers of verification must go together.

## 22. C++ Google Benchmark: `DoNotOptimize` and `ClobberMemory`

In C++, Google Benchmark provides tools to consume outputs and establish observation boundaries:

~~~cpp
// Example requires Google Benchmark dependency and appropriate build setup.
#include <benchmark/benchmark.h>
#include <vector>
#include <cstdint>

static void BM_Sum(benchmark::State& state) {
    int n = static_cast<int>(state.range(0));
    std::vector<double> values(n);
    for (int i = 0; i < n; ++i) {
        values[i] = 0.25 * (i % 997);
    }

    for (auto _ : state) {
        double sum = 0.0;
        for (double value : values) {
            sum += value * 1.25;
        }
        benchmark::DoNotOptimize(sum);
    }
    state.SetItemsProcessed(
        state.iterations() * static_cast<int64_t>(n)
    );
}

BENCHMARK(BM_Sum)->Arg(1024)->Arg(65536);
BENCHMARK_MAIN();
~~~

`benchmark::DoNotOptimize(sum)` helps ensure **an observable `sum` value is produced at the benchmark boundary**. It is not a command forcing the machine to execute **every source-level operation verbatim**: constant folding, CSE, loop transformations, and vectorization can still occur if valid.

`benchmark::ClobberMemory()` is used when compiler memory-observation constraints are needed. **It does not flush CPU caches, is not a mutex, does not fix data races, and does not guarantee operations hit DRAM**. Inserting such barriers per element can make the workload stop resembling production.

### C++ also has undefined behavior issues

Compilers can optimize under the assumption that a C++ program contains no **undefined behavior**. Out-of-bounds access, invalid lifetimes, signed integer overflow, or data races render measurements meaningless. **DoNotOptimize cannot fix UB**; ensure valid inputs and implementations first.

## 23. Volatile/atomic: do not turn an arithmetic benchmark into a synchronization benchmark

Java example:

~~~java
private static volatile long sink;

static void badReduction(long[] values) {
    for (long value : values) {
        sink += value; // Volatile read/write per element.
    }
}
~~~

This **is no longer summing in a local variable**. Volatile cost, runtime memory barriers, cache-coherence, and access contention can dominate the measurement.

~~~java
static long ordinaryReduction(long[] values) {
    long sum = 0;
    for (long value : values) sum += value;
    return sum;
}
~~~

If the real product must perform atomic increments or update a shared counter per element, benchmark that. But **never add artificial synchronization just to stop the compiler from deleting an addition**.

**Caution:** `sink += value` on a `volatile` field in Java **is not a general atomic increment** across multiple threads; read, add, and write can interleave and lose updates. `volatile` does not replace `AtomicLong`/synchronization when atomicity is part of the algorithm's contract.

## 24. AoS and SoA: same work, same input, same output

The following comparison is **unfair**:

~~~text
AoS baseline:
  iterate entities, update positions, check collisions, write logs.

SoA candidate:
  only add position and velocity, return sum.
~~~

The candidate may be fast because it **dropped work**, not because of locality.

### Comparison criteria

| Criterion | Requirement |
| --- | --- |
| Data domain | Same entity count, IDs, coordinates, velocities, and units. |
| Numeric types | Same float32/float64 or clearly defined tolerance. |
| Operations | Same reads/writes and same filter conditions. |
| Results | Compare by persistent ID, not just row index/sum. |
| Measurement unit | One scan, one tick, or one clearly defined batch. |
| Ownership | Input snapshots, mutable state, and resets controlled. |
| Setup | Identical rules placing convert/allocate inside or outside the timed region. |
| Infrastructure | Same CPU/JIT/GC/OS/budget and worker count when applicable. |

**SoA keeps numeric columns contiguous**, yet is not always faster than AoS: if each operation needs almost every field of each record, AoS may be beneficial. If scanning only 2 out of 20 fields, SoA can reduce the working set. Benchmark the concrete case.

## 25. Cache, working set, and input size

A benchmark scanning 1,024 `double` values repeatedly may measure data **fitting entirely inside cache**, whereas a production system scanning tens of millions of numbers regularly streams bytes from RAM.

~~~text
N=1,024 elements, two double columns:
  1,024 × 2 × 8 = 16,384 bytes payload.

N=10,000,000 elements, two double columns:
  10,000,000 × 2 × 8 = 160,000,000 bytes payload.
~~~

These two workloads involve costs from:

- Cache hits/misses.
- Memory bandwidth.
- Spatial/temporal locality.
- Prefetching.
- Concurrency on buses/caches.
- NUMA placement and contention.

If a benchmark only loops over **the same small array**, subsequent passes usually hit warm cache. That is a valid workload when the app also reuses the same working set, but does not represent **continuously streaming fresh datasets**.

### Do not try to make caches cold with unrealistic behavior

One “trick” is inserting a loop scanning several hundred MB of other data to evict caches before each invocation. That creates a new workload and can distort CPU/memory conditions. If you need to evaluate cold-ish access, design streaming datasets/batches and document how the working set varies, rather than treating “flush cache with a loop” as the one true method.

## 26. SIMD and vectorization: real optimization differs from deleted code

Moving to SoA can enable the compiler to vectorize arithmetic over primitive arrays. When SIMD executes the same computation in fewer instructions, that is a **genuine gain**.

What to check:

1. All outputs must be preserved/observed per contract.
2. Inputs are sufficiently long and varying; **tail** cases not divisible by vector width are tested.
3. Same float precision/rounding if bitwise reproducibility is required.
4. No overlap/aliasing or dependencies invalidating the transformation.
5. Merging results across workers preserves all elements, without duplicates or omissions.
6. Costs of **packing, scattering, command buffers, and copying** are measured separately.
7. To claim SIMD was used, check machine code or compiler/vectorization diagnostics.

**Writing code in SoA does not automatically mean the CPU ran SIMD**, and fewer instructions do not mean the program suffered DCE. Distinguish between **valid optimizations doing the same work faster** and **optimizations eliminating unobserved work**.

## 27. Stateful benchmarks: input may change after each iteration

Consider an in-place update:

~~~java
for (int i = 0; i < x.length; i++) {
    x[i] += vx[i] * dt;
}
~~~

If the same `x` is updated thousands of times, over time the data **is no longer the initial snapshot**. Values can grow huge, trigger overflow/precision errors, or shift branch distributions elsewhere in the pipeline.

There are three options, answering different questions:

1. **Read-only kernel:** use immutable data and return a reduction result.
2. **Reset state** before each measurement via harness mechanisms; state whether reset is inside or outside timed scope.
3. **Multi-tick stateful workload:** intentionally let data evolve, measuring it as a realistic simulation with domain and version checks.

**Do not compare** A allocating fresh input every invocation against B reusing input and call the result “operation speed” without separating allocation costs.

### Benchmarks with write outputs must be observed

A kernel writing to an array differs from a read-only reduction:

~~~java
// Read-only:
sum += x[i] + vx[i] * dt;

// Update in place:
x[i] += vx[i] * dt;
~~~

Write costs, ownership, and cache coherence differ. If updates are never observed anywhere, the benchmark risks mis-scoped optimization; if to avoid DCE you add a full-array checksum on every invocation, the checksum may alter the measured workload. Choose **consumption/verification scope matching the work boundary**.

## 28. Concurrency: fast worker completion does not guarantee correct data

When splitting N elements across workers:

~~~text
Worker A: [0, 40)
Worker B: [40, 80)
Worker C: [80, 100)

Completion order might be B, C, A.
Outputs must be assembled by original index/ID, not completion time.
~~~

Beyond DCE/folding, measurements must verify:

- Every element is processed **exactly once**.
- No two workers write to the same output region if single-writer is required.
- Worker failures, timeouts, and retries do not drop or duplicate data.
- Outputs are consumed under the **right snapshot version**.
- Serialization/transfer/merge/lock costs are in the right scope.
- Queue wait and tail latency are accounted for when applicable.

In Node.js, `Promise.all` coordinates Promises but **does not turn a synchronous CPU function into multiple CPU threads**. To measure parallelism, use worker threads/processes or a genuinely multithreaded runtime—never cite creating multiple Promises as evidence of multi-core speedup.

**Floating-point note:** changing the merge order of partial sums can alter rounding. Define a tolerance policy or deterministic reduction; never loosen the oracle so far that dropped rows still pass.

## 29. Metrics to check beyond nanoseconds

A kernel that is 20% faster may fail to improve the application if it increases GC, copying, or peak memory. Choose metrics matching the question:

| Metric | What does it help explain? |
| --- | --- |
| Time/scan or ops/s | Throughput and unit work cost. |
| p50/p95/p99 latency | Latency and variability on real paths. |
| Allocation rate | How many bytes of objects/buffers are created over time? |
| Heap used/retained | Which objects are kept alive? |
| Peak RSS/container memory | Does the workload risk hitting system limits? |
| GC pause/CPU | Is performance affected by allocation and reclamation? |
| Bytes copied/encoded | Are AoS/SoA conversion and serialization expensive? |
| Cache misses/bandwidth | Where do locality gains actually come from? |
| Instructions/cycles | Did the compiler change CPU work density? |
| Branch misses | Do data and conditions make branches unpredictable? |
| Time in setup/convert | Is kernel-only skipping the main cost? |
| Output mismatch | Did optimization drop data or alter semantics? |

**Do not add metrics of different scopes to invent a fake “total memory”.** For example, in Node.js, `process.memoryUsage().arrayBuffers` is included within `external` under the corresponding metric mechanism; summing both double-counts it. Nor does `heapUsed` equal RSS.

### Do not substitute record count for byte traffic

Two kernels both scan N entities, yet one reads **two `float32` columns** while the other reads **20 fields with many object references**. Equal N does not mean equal data moving through caches/memory.

To compare DOP designs:

\[
B_{\text{payload}}=\sum_{\text{columns read/written}}
N\times\text{bytes/element},
\]

though this is only **nominal payload**. Cache lines, writes, alignment, page faults, index lookups, and allocators alter real traffic. For strong conclusions about bandwidth, use appropriate profilers/hardware counters.

## 30. Statistical analysis: medians, dispersion, and noise

Any single call can be affected by the scheduler, GC, JIT deoptimization, CPU temperature, turbo boost, or background processes.

**Hypothetical numbers**, solely for illustration:

| Sample | Candidate A (ms/scan) | Candidate B (ms/scan) |
| --- | ---: | ---: |
| 1 | 1.20 | 1.04 |
| 2 | 1.16 | 1.01 |
| 3 | 1.18 | 1.03 |
| 4 | 1.51 | 1.36 |
| 5 | 1.17 | 1.02 |

Sample 4 may reflect noise. **Do not arbitrarily delete unfavorable samples**; instead report:

- Median and full sample count/dispersion.
- Number of forks/processes or independent trials.
- Input distribution, N, numeric types, and time units.
- Runtime version, compiler flags, CPU, OS, and GC.
- Environmental changes or observed events.

A report using only **the fastest value** of each variant may just be picking two exceptional outliers. If the gap is small relative to fluctuation, the proper conclusion is **insufficient evidence for a stable distinction**, not forcing a winner.

### Speedup and percentage time saved

If A takes `T_A` and B takes `T_B` for the same work:

\[
\text{Speedup of B vs A}=\frac{T_A}{T_B}.
\]

Suppose `T_A=10ms` and `T_B=8ms`:

- Speedup = `10/8 = 1.25×`.
- Time reduction = `(10−8)/10 = 20%`.
- Ideal throughput for the same unit of work increases by `25%` if other conditions hold constant.

**Distinguish percentage time reduction from percentage throughput increase**, because the denominators differ.

## 31. Amdahl: a fast kernel does not guarantee a fast app

Suppose 20% of request time is in the kernel, while 80% is parsing, validation, I/O, conversion, and commit. If the kernel speeds up 4× while other parts remain unchanged, Amdahl's law gives:

\[
S_{\text{total}}
=\frac{1}{(1-0.2)+0.2/4}
=\frac{1}{0.85}\approx1.176.
\]

The total request is **only about 1.176× faster**, not 4×. If using SoA also requires converting layout per request, the net gain can be even smaller.

### Two complementary goals

**Kernel-only:** explains **why** a layout or algorithm has potential.

**End-to-end:** answers **whether it is worth deploying** once coordination, conversion, memory, and correctness costs are included.

A valid benchmark does not have to measure everything. What matters is **naming and interpreting the scope accurately**.

## 32. When should you inspect a profiler or compiled code?

You do not need to read assembly for every measurement. However, if you see:

- Time **near 0** for code that appears to do substantial work.
- A minor refactor producing **hundreds or thousands of times** speedup.
- Results shifting drastically just by changing `return` to `void`.
- A Java benchmark running unusually fast when objects do not escape.
- JMH or Node.js running far faster when all inputs are identical.
- SoA/SIMD yielding wrong results or inexplicable gaps.

then do the following:

1. Check whether outputs are genuinely consumed.
2. Replace constant inputs with runtime data having a clear distribution.
3. Verify golden cases and semantic equivalence.
4. Separate setup, conversion, and timed regions.
5. Re-warm/re-sample across multiple forks/processes.
6. Use a profiler for CPU, allocation, GC, or cache/bandwidth.
7. If instruction-level details are needed, inspect bytecode/JIT optimized code/assembly with runtime-compatible tools.

### Be careful when enabling instrumentation

Profilers and tracing add overhead, alter thread scheduling, or shift when the compiler/JIT optimizes. **Do not compare instrumented timings against uninstrumented timings and attribute the difference to the algorithm**. Use profilers for diagnostic questions, and separate benchmarks to confirm performance impact.

## 33. What does a reproducible benchmark report need?

~~~text
Goal:
  Compare Position/Velocity scan using AoS vs. SoA.

Unit:
  One scan of N rows, with output depending on every row.

Input:
  Small/medium/large N, multiple distributions, seed, numeric types, units.

Correctness:
  Golden examples + differential test + per-ID comparison.

Anti-DCE/folding:
  Inputs generated at runtime; results consumed;
  avoid fake constants and per-element logging.

Measurement boundary:
  Kernel-only; setup/conversion in a separate benchmark.

JIT and environment:
  Runtime, version, compiler options, warm-up, forks,
  GC, CPU, OS, memory limits.

Statistics:
  Multiple samples, median, variance, exact units.

End-to-end:
  Conversion, copying, allocation, GC, I/O, commit,
  latency and peak memory if part of the app.

Conclusion:
  Claims strictly bounded to the measured workloads.
~~~

Such a report has far more academic and engineering value than saying “SoA is 2× faster” with no inputs, results, tools, or scope.

## 34. Pitfalls to recognize immediately

| Symptom | Hypothesis to check | Action |
| --- | --- | --- |
| Near 0 ns/op | Output discarded; constant folding; clock too coarse. | Consume output, use runtime input, measure long enough, inspect machine code if needed. |
| Thousand-fold speedup | Two benchmarks do unequal work. | Compare semantics, fields read/written, and correctness. |
| Time jumps when adding logs | I/O dominates workload. | Move logging outside hot loop unless functional. |
| V8 fast on a single object shape | JIT specializes call site. | Test mixed types/shapes as in production. |
| Java shows zero allocation | Escape analysis/scalar replacement. | Check whether real objects escape/stay alive. |
| Benchmark allocates on one side only | Unequal setup. | Measure kernel and conversion/end-to-end separately. |
| Totals match but per-ID fails | Weak oracle; columns may be permuted. | Compare every entity by stable ID. |
| Benchmarked only at N=1,024 | Cache/loop overhead differs from large workloads. | Test multiple sizes and working sets. |
| Behavior drifts after many updates | State drift, overflow, deopt. | Reset or model stateful workload accurately. |
| Parallel benchmark drops tasks | Broken coverage/merge. | Property test `[begin,end)`, per-ID output, retries. |
| SoA wins kernel but app is slower | Pack/scatter/copy or GC outweighs gain. | Benchmark end-to-end, measure peak memory. |
| Results fluctuate wildly | JIT, GC, OS, thermal, other workloads. | Multiple forks/samples and report uncertainty. |
| Using `volatile` per iteration | Changed workload into memory barriers. | Consume one result at right level or use JMH. |
| Compiler vectorizes loop | Valid optimization, not necessarily a broken benchmark. | Verify output and document SIMD conditions. |

## 35. Practice exercises

### Exercise 1 — Identifying DCE

A C++ program calls `hash(1234)` one million times in a loop and discards every return value. Why is the measured time insufficient to prove one million hashes ran?

**Guidance:** The compiler can inline and delete pure computations, or reduce the loop under the as-if rule. Consumed outputs and problem-appropriate inputs are required.

### Exercise 2 — Return alone is not enough to prevent folding

Compare two benchmarks:

~~~text
A: r = f(7); discard r
B: r = f(7); return r to harness
~~~

**Question:** Does B guarantee measuring full computation when the real app calls `f(input[i])`?

**Answer:** No. B addresses part of DCE, yet `f(7)` can still be precomputed/specialized. Varying runtime data and an observation boundary are needed.

### Exercise 3 — Loop invariant

A loop runs `sqrt(3*3+1)` on every element even though it does not depend on the index. What is the measurement trying to time, and what might happen?

**Guidance:** The compiler can hoist the square root outside the loop or fold it as a constant. If the real problem needs `sqrt(x[i]*x[i]+1)`, supply per-row `x[i]`.

### Exercise 4 — Impact of logging

Someone adds `console.log(result)` for every element to “prevent code deletion” and sees runtime slow down 100×. What conclusion is valid?

**Answer:** The measurement injected heavy I/O into the hot loop; that difference cannot be taken as the arithmetic kernel's performance. Consume one invocation-level result if appropriate.

### Exercise 5 — JMH all-zero input

A JMH benchmark creates `new double[1000]` filled with zeros, sums the elements, and calls `Blackhole.consume` on the result. What risks remain?

**Guidance:** Unrepresentative data—compiler/JIT may exploit the simple case; only a single size/input regime. Populate arrays at runtime with varying values and measure multiple sizes.

### Exercise 6 — Measurement units

A `@Benchmark` scans 10,000 rows in 20 microseconds per invocation. Write the normalized nanoseconds per row.

**Answer:** `20×1000/10000 = 2 ns/row`. This is amortized throughput, not the isolated latency of a single row.

### Exercise 7 — Two implementations doing unequal work

The AoS baseline updates positions and checks collisions; the SoA candidate only returns the sum of positions. Can the time ratio be used as layout speedup?

**Answer:** No. Measure the same fields/algorithms/outputs, verify per ID, and run end-to-end benchmarks as needed.

### Exercise 8 — Equal sums despite wrong mapping

A candidate reorders `vx[]` while leaving `x[]` untouched. Why can the total checksum `sum(x[i]+vx[i]*dt)` still match the baseline?

**Guidance:** Summation can be invariant under permutations of the velocity column. Property-test **each entity's post-update value** by persistent ID.

### Exercise 9 — Mutating state

A benchmark runs `x[i] += vx[i]*dt` on the same array 100,000 times without resetting. What are two risks to results/conditions?

**Guidance:** State and numeric distribution shift, risking overflow/precision drift; each measurement no longer sees the same input. Reset per contract or treat as a multi-tick workload.

### Exercise 10 — Cache sizes

A kernel scans two `double` columns of 1,024 elements repeatedly. Can you extrapolate performance to a fresh batch of 10 million elements?

**Answer:** No. Working set, cache residency, and memory bandwidth differ; measure multiple sizes and reuse levels.

### Exercise 11 — Amdahl

A pipeline spends 30% of its time in the kernel; the kernel gets 2× faster. Compute ideal whole-pipeline speedup if everything else is unchanged.

**Answer:**

\[
S=\frac{1}{0.7+0.3/2}
=\frac{1}{0.85}\approx1.176.
\]

The whole pipeline is roughly 1.176× faster, not 2×.

### Exercise 12 — Cold-start vs. warm-up

A CLI runs once, yet the team benchmarks code after 100,000 warm-up calls and reports low times. Is this representative for CLI users?

**Answer:** No. Cold-start must include process launch, module/class loading, I/O, and un-JIT-optimized execution. Microbenchmarks can still be kept as separate diagnostics.

### Exercise 13 — Compiler barrier trap

Why does `benchmark::DoNotOptimize(sum)` not prove the CPU executed every source-level multiplication?

**Guidance:** It keeps `sum` observable, yet the compiler can still fold, hoist, CSE, or vectorize computations yielding an equivalent output.

### Exercise 14 — Multi-worker benchmark

A batch of 100,000 elements is split across 8 workers; a failed task is skipped, yet total time is lower than the sequential version. Is the measurement valid?

**Answer:** No if the job requires complete processing. Verify each index once, full per-ID output, retry/commit policy, and coordination cost.

### Exercise 15 — Difference smaller than noise

Two kernels have medians of 1.02 and 1.00 ms, while samples fluctuate from 0.8–1.4 ms. Is there enough evidence to claim the second kernel is definitely faster?

**Guidance:** Not yet. Add samples/forks, reduce noise, apply proper statistics, and assess practical effect size for the app.

### Exercise 16 — Oracle mutation testing

Intentionally change the SoA candidate to `x[i] + vx[i]`, dropping the multiplication by `dt`. Which tests catch the bug, and which might miss it?

**Guidance:** Golden cases with `dt≠1` and `vx≠0`, plus per-ID differential/property tests, catch it. Inputs with all `vx=0` or `dt=1` can miss it.

### Exercise 17 — Varying yet unrepresentative inputs

A benchmark generates uniform values in [-1,1], whereas production has 95% zeros and 5% extreme values. Which conclusions should not be generalized?

**Guidance:** Branch frequencies, compression, cache, arithmetic/precision, and specialization opportunities may differ. Build multiple input regimes and report per condition.

### Exercise 18 — Designing an optimization proposal

A team wants to convert each request from `List<Entity>` to SoA to run a faster SIMD kernel. Propose **two benchmarks** and one correctness test suite.

**Guidance:**

- Kernel-only benchmark on prepared AoS and SoA states.
- End-to-end benchmark covering AoS → SoA conversion, kernel, ID result mapping, and conversion/commit as required.
- Property-based tests for row counts, IDs, numeric domain, swap-remove, ordering, and result equivalence within chosen tolerance.

## 36. Anti-DCE and constant-folding checklist

1. **Clear goal?** How many elements does one invocation process and with what effects?
2. **Output consumed?** Return, Blackhole, or sink matching measurement granularity?
3. **Varying inputs?** Not just calling a function with repeated constants?
4. **Can compiler hoist?** Does the operation truly depend on each element?
5. **Any business work dropped?** Validation, collisions, commit, ID mapping?
6. **No fake I/O/volatile/atomics in loops?** Does the sink shift the bottleneck?
7. **Golden/reference properties pass?** Exact per ID, not just sums?
8. **Equivalent numeric types and units?** Contracted Float32/float64 and rounding?
9. **Appropriate warm-up/forks?** Measuring steady-state or cold-start?
10. **Inputs built in right scope?** Setup outside kernel, conversion measured separately end-to-end?
11. **Mutable state controlled?** Reset or intentionally evolving workload?
12. **Diverse sizes and data?** Chunk tails, cache regimes, branch skew, hot keys?
13. **Memory costs considered?** Allocation rate, GC, RSS peak, copied bytes?
14. **Concurrency semantics sound?** Worker ranges, ownership, retries, merges?
15. **Enough samples and environment info?** Not just the fastest run?
16. **Conclusions scoped properly?** Not substituting kernel-only for the whole application?

## 37. Summary

- **Dead-code elimination** can drop computations when outputs are unused. **Constant folding/propagation** can precompute constant results; **hoisting/CSE** can reduce evaluations even when outputs are used.
- **A sink at the right granularity** protects outputs without turning a kernel into an I/O or synchronization measurement. On the JVM, returning results from `@Benchmark` or calling `Blackhole.consume` in JMH is usually preferable to a handwritten `volatile` loop.
- **Having an output does not prevent constant evaluation.** Inputs must depend on runtime data with representative sizes and distributions; the JIT may still perform valid optimizations.
- **Correctness is independent of anti-DCE.** A sum checksum can pass even when values are swapped across entities; verify by ID, golden examples, and property tests.
- **AoS, SoA, ECS, batching, and SIMD** may only be compared when solving the same problem, with the same numeric types/units and read/write scope; valid compiler optimizations should not be defeated by artificial work.
- **Kernel-only and end-to-end complement each other.** Layout conversion, allocation, GC, copying, synchronization, and I/O can decide real-world net benefit.
- **Warm-up, forks/processes, multiple samples, and statistics** aid interpretation but cannot fix a semantically broken benchmark.
- **When seeing unexpected speedups**, inspect outputs, inputs, scope, semantic equivalence, and—when necessary—profilers/compiled code before publishing.

**Closing question:** When an SoA or SIMD version is reported much faster than AoS, can you show that **the results of every required computation remain observed, inputs were not folded to constants, both sides performed the same work, and full-pipeline costs were measured separately**?

